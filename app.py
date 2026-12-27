import datetime as dt
import html
import unicodedata
from zoneinfo import ZoneInfo

import requests
import streamlit as st
from supabase import create_client

GRUPOS = {
    "Pentateuco": "Gênesis:50:GEN,Êxodo:40:EXO,Levítico:27:LEV,Números:36:NUM,Deuteronômio:34:DEU",
    "Livros históricos": "Josué:24:JOS,Juízes:21:JDG,Rute:4:RUT,1 Samuel:31:1SA,2 Samuel:24:2SA,1 Reis:22:1KI,2 Reis:25:2KI,1 Crônicas:29:1CH,2 Crônicas:36:2CH,Esdras:10:EZR,Neemias:13:NEH,Ester:10:EST",
    "Livros poéticos": "Jó:42:JOB,Salmos:150:PSA,Provérbios:31:PRO,Eclesiastes:12:ECC,Cântico dos Cânticos:8:SNG",
    "Profetas maiores": "Isaías:66:ISA,Jeremias:52:JER,Lamentações:5:LAM,Ezequiel:48:EZK,Daniel:12:DAN",
    "Profetas menores": "Oseias:14:HOS,Joel:3:JOL,Amós:9:AMO,Obadias:1:OBA,Jonas:4:JON,Miqueias:7:MIC,Naum:3:NAM,Habacuque:3:HAB,Sofonias:3:ZEP,Ageu:2:HAG,Zacarias:14:ZEC,Malaquias:4:MAL",
    "Evangelhos e Atos": "Mateus:28:MAT,Marcos:16:MRK,Lucas:24:LUK,João:21:JHN,Atos:28:ACT",
    "Cartas paulinas": "Romanos:16:ROM,1 Coríntios:16:1CO,2 Coríntios:13:2CO,Gálatas:6:GAL,Efésios:6:EPH,Filipenses:4:PHP,Colossenses:4:COL,1 Tessalonicenses:5:1TH,2 Tessalonicenses:3:2TH,1 Timóteo:6:1TI,2 Timóteo:4:2TI,Tito:3:TIT,Filemom:1:PHM",
    "Outras cartas e Apocalipse": "Hebreus:13:HEB,Tiago:5:JAS,1 Pedro:5:1PE,2 Pedro:3:2PE,1 João:5:1JN,2 João:1:2JN,3 João:1:3JN,Judas:1:JUD,Apocalipse:22:REV",
}
LIVROS = {}  # número (1-66) -> (nome, capítulos, sigla)
DO_GRUPO = {}
for grupo, lista in GRUPOS.items():
    for item in lista.split(","):
        nome, total, sigla = item.split(":")
        LIVROS[len(LIVROS) + 1] = (nome, int(total), sigla)
        DO_GRUPO.setdefault(grupo, []).append(len(LIVROS))
TOTAL = sum(t for _, t, _ in LIVROS.values())
CORES = {"amarelo": "🟡", "verde": "🟢", "azul": "🔵", "rosa": "🩷"}
# Estante: 4 prateleiras; cada seção é (rótulo, primeiro livro, último livro, cor da lombada).
ESTANTE = [  # cores simbólicas, escolhidas pelo tipo de escrita
    [("Pentateuco", 1, 5, "#47687f"), ("Históricos", 6, 17, "#7a4a24"), ("Poéticos", 18, 22, "#a87b0c")],
    [("Profetas maiores", 23, 27, "#54167f"), ("Profetas menores", 28, 39, "#9c74c4")],
    [("Evangelhos", 40, 43, "#7b1427"), ("Atos", 44, 44, "#d4570f"), ("Cartas de Paulo", 45, 57, "#1f5430")],
    [("Outras cartas", 58, 65, "#a4cc7e"), ("Profecia", 66, 66, "#fdf6dd")],
]
CLARAS = {"#a4cc7e", "#fdf6dd"}  # pedem letra escura
APELIDOS = {22: "Cânticos"}  # nomes que não cabem na lombada
# Desenho fixo em SVG: fica igual no computador e no celular, só muda a escala.
LARGURA, LIVRO_L, LIVRO_A, ANDAR = 460, 17, 108, 155
MOLDURA, FUNDO = 18, 12  # espessura da moldura e profundidade do nicho
TODA, ABA_LEITURA = "Toda a Bíblia", ":material/menu_book: Leitura"
SITUACOES = ["Todos", "Em andamento", "Não iniciados", "Concluídos"]
# Componente próprio: o desenho precisa avisar o app qual livro foi tocado.
ESTANTE_CLICAVEL = st.components.v2.component(
    "estante",
    html="<div></div>",
    css="g.livro{cursor:pointer} g.livro:hover,g.livro:focus-visible{filter:brightness(1.18);outline:none}",
    js="""export default ({ data, parentElement, setTriggerValue }) => {
      const caixa = parentElement.querySelector("div");
      caixa.innerHTML = data;
      const abrir = (e) => {
        const livro = e.target.closest("[data-livro]");
        if (livro) setTriggerValue("livro", Number(livro.dataset.livro));
      };
      caixa.onclick = abrir;
      caixa.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abrir(e); } };
    }""",
)


# Cores e serifa da identidade "Carrossel Pastor"; menu e ícones no estilo do app Bíblia da YouVersion.
ESTILO = """<style>
h1.capa{text-align:center;font:700 40px/1.2 Georgia,Gelasio,serif !important;padding:0 !important}
h1.capa::after, [data-testid="stHeading"] h3::after{content:"";display:block;width:64px;height:3px;background:#B99470;margin:10px auto 0}
[data-testid="stHeading"] h3{text-align:center}
[class*="st-key-verso"] *, [class*="st-key-f_texto"] textarea{font-family:Georgia,Gelasio,serif !important;font-size:1.1rem !important;font-style:italic}
.escritura{white-space:pre-wrap;font:1.15rem/1.8 Georgia,Gelasio,serif}
[data-testid="stBaseButton-pillsActive"]{background:#6B4A32 !important;border-color:#6B4A32 !important}
[data-testid="stBaseButton-pillsActive"] *{color:#F5F1E8 !important}
/* abas viram menu: lateral no computador, embaixo no celular */
[role="tablist"]{position:fixed !important;z-index:999990;left:0;top:0;bottom:0;width:92px;flex-direction:column !important;justify-content:flex-start;gap:10px !important;padding:72px 8px 0;background:#EFE7D8;border-right:1px solid #E6D5B8}
[role="tablist"] [role="tab"]{height:auto !important;padding:8px 0 !important;margin:0 !important;justify-content:center;border-radius:14px}
[role="tablist"] [role="tab"][aria-selected="true"]{background:#E6D5B8}
[role="tab"] p{display:flex;flex-direction:column;align-items:center;gap:3px;font-size:11px !important;font-weight:700;color:#1F1A17}
[role="tab"] p span{font-size:26px !important}
[role="tab"] > div:not([data-testid="stMarkdownContainer"]){display:none}
@media (max-width:800px){
  [role="tablist"]{top:auto;right:0;width:auto;flex-direction:row !important;border-right:0;border-top:1px solid #E6D5B8;padding:6px 22% 8px 6px}
  [role="tablist"] [role="tab"]{flex:1}
  [data-testid="stMainBlockContainer"]{padding-bottom:110px !important}
  h1.capa{font-size:32px !important}
}
@media (min-width:801px) and (max-width:950px){ [data-testid="stMainBlockContainer"]{padding-left:108px !important} }
</style>"""


def degrade(nome, cores, vertical=False):
    paradas = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in cores)
    return f'<linearGradient id="{nome}" x1="0" y1="0" x2="{0 if vertical else 1}" y2="{1 if vertical else 0}">{paradas}</linearGradient>'


def textura(nome, frequencia, forca):
    """Ruído fractal que só escurece: veios de madeira (esticado) ou grão de couro (fino)."""
    return (f'<filter id="{nome}" x="0" y="0" width="100%" height="100%">'
            f'<feTurbulence type="fractalNoise" baseFrequency="{frequencia}" numOctaves="4" seed="7"/>'
            f'<feColorMatrix values="0 0 0 0 .16  0 0 0 0 .08  0 0 0 0 .02  {forca} 0 0 0 {-forca * .42:g}"/>'
            '<feComposite in2="SourceGraphic" operator="in"/></filter>')


DEFS = ("<defs>"
        + degrade("frente", [(0, "#f3cd8e", 1), (.15, "#d9a35f", 1), (.75, "#b97c3c", 1), (1, "#6f431d", 1)], True)
        + degrade("tampo", [(0, "#7a4d24", 1), (1, "#e2b16d", 1)], True)
        + degrade("coluna", [(0, "#6f431d", 1), (.3, "#edc283", 1), (.65, "#c88f4c", 1), (1, "#6f431d", 1)])
        + degrade("fundo", [(0, "#4a2b14", 1), (.35, "#8d5d36", 1), (1, "#a9764a", 1)], True)
        + degrade("sombra", [(0, "#000", .6), (1, "#000", 0)], True)
        + degrade("contato", [(0, "#000", 0), (1, "#000", .45)], True)
        + degrade("volume", [(0, "#000", .55), (.12, "#000", .12), (.34, "#fff", .3), (.55, "#fff", .02), (.82, "#000", .15), (1, "#000", .55)])
        + textura("veio", "0.012 0.22", 2.4) + textura("veio_v", "0.22 0.012", 2.4) + textura("couro", "0.7", 1.7)
        + "</defs>")
CAMPOS = ("livro", "capitulo", "versiculos", "texto", "nota", "cor")

st.set_page_config(page_title="Leitura da Bíblia", page_icon=":material/menu_book:", layout="centered")


@st.cache_resource
def banco():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_SECRET_KEY"])


def todos(tabela, email, *ordem):
    """O Supabase devolve no máximo 1000 linhas por consulta."""
    linhas = []
    while True:
        q = banco().table(tabela).select("*").eq("email", email)
        for coluna in ordem:
            q = q.order(coluna, desc=True)
        parte = q.range(len(linhas), len(linhas) + 999).execute().data
        linhas += parte
        if len(parte) < 1000:
            return linhas


def data_br(iso):
    return dt.date.fromisoformat(iso).strftime("%d/%m/%Y")


def faixas(numeros):
    """[1, 2, 3, 5] -> "1-3, 5"."""
    blocos = []
    for n in sorted(numeros):
        if blocos and n == blocos[-1][1] + 1:
            blocos[-1][1] = n
        else:
            blocos.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in blocos)


def marcar(livro, email):
    lidos = st.session_state.lidos
    agora = set(st.session_state[f"livro{livro}"])
    antes = {c for l, c in lidos if l == livro}
    dia = st.session_state.dia.isoformat()
    tabela = banco().table("leituras")
    novos = sorted(agora - antes)
    if novos:
        tabela.upsert([{"email": email, "livro": livro, "capitulo": c, "lido_em": dia} for c in novos]).execute()
        lidos.update({(livro, c): dia for c in novos})
    for c in antes - agora:
        banco().table("leituras").delete().eq("email", email).eq("livro", livro).eq("capitulo", c).execute()
        st.toast(f"Desmarcado: {LIVROS[livro][0]} {c} (lido em {data_br(lidos.pop((livro, c)))})")


def concluidos(lidos):
    feitos = {n: 0 for n in LIVROS}
    for livro, _ in lidos:
        feitos[livro] += 1
    return feitos


def caixa(x, y, larg, alt, cor, extra=""):
    return f'<rect x="{x:g}" y="{y:g}" width="{larg:g}" height="{alt:g}" fill="{cor}" {extra}/>'


def madeira(x, y, larg, alt, cor, veio="veio"):
    return caixa(x, y, larg, alt, cor) + caixa(x, y, larg, alt, "#000", f'filter="url(#{veio})"')


def face(pontos, cor, extra=""):
    pontos = " ".join(f"{x:g},{y:g}" for x, y in pontos)
    return f'<polygon points="{pontos}" fill="{cor}" {extra}/>'


def peca(pontos, cor, veio="veio"):
    """Tábua com os cantos cortados em qualquer ângulo, com veios."""
    return face(pontos, cor) + face(pontos, "#000", f'filter="url(#{veio})"')


def lombada(n, x, base, feitos):
    nome, total, _ = LIVROS[n]
    lido = feitos[n] == total
    cor_grupo = next(c for p in ESTANTE for _, de, ate, c in p if de <= n <= ate)
    cor = cor_grupo if lido else "#d8c6a5"
    deitado = n == 66
    larg, alt = (100, 20) if deitado else (LIVRO_L - .6, LIVRO_A - (n * 7) % 5 * 2)  # alturas levemente diferentes
    y = base - alt
    cx, cy = x + larg / 2, y + alt / 2
    rotulo = APELIDOS.get(n, nome)
    aperta = f' textLength="{alt - 18}" lengthAdjust="spacingAndGlyphs"' if len(rotulo) > 14 else ""
    gira = "" if deitado else f' transform="rotate(-90 {cx:g} {cy:g})"'
    dica = f"{nome}: {feitos[n]} de {total} capítulos"
    svg = (f'<g class="{"livro lido" if lido else "livro"}" data-livro="{n}" tabindex="0" role="button" '
           f'aria-label="{dica}"><title>{dica}</title>')
    # sombra discreta ao lado e no apoio; o topo inclina para o centro (perspectiva de um ponto)
    svg += caixa(x + 1.5, y + 3, larg + 1.5, alt - 3, "#000", 'opacity=".22"')
    svg += caixa(x - 1, base - 4, larg + 3, 6, "url(#contato)")
    inclina = (LARGURA / 2 - cx) / (LARGURA / 2) * 3.5

    def topo(recuo, fundo):
        return [(x + recuo, y), (x + recuo + inclina, y - fundo), (x + larg - recuo + inclina, y - fundo), (x + larg - recuo, y)]

    svg += face(topo(0, 5), cor, 'stroke="#2a1708" stroke-width=".4"') + face(topo(1.4, 4), "#f4ead2")
    canto = 'rx="2.5"'
    # a cor do grupo sobe (ou avança, no livro deitado) conforme os capítulos lidos
    parte = max(feitos[n] / total, .04) if feitos[n] else 0
    cheio = (x, y, larg * parte, alt) if deitado else (x, base - alt * parte, larg, alt * parte)
    svg += caixa(x, y, larg, alt, "#d8c6a5", canto)
    if parte:
        svg += caixa(*cheio, cor_grupo, canto + ' class="cheio"')
        if n != 66:
            svg += caixa(*cheio, "#000", canto + ' filter="url(#couro)"')
    svg += caixa(x, y, larg, alt, "url(#volume)", canto + ' stroke="#1d0f05" stroke-width=".5"')
    if lido and not deitado:  # filetes dourados
        for fy in (y + 4, y + 7, base - 9, base - 6):
            svg += caixa(x + .5, fy, larg - 1, 1.1, "#5b4310" if cor_grupo in CLARAS else "#f1d183", 'opacity=".9"')
    def nome_na_lombada(tinta, contorno):
        return (f'<text x="{cx:g}" y="{cy:g}" fill="{tinta}" stroke="{contorno}" stroke-width="1.6" paint-order="stroke" '
                f'font-size="9.6" font-weight="700" text-anchor="middle" dominant-baseline="central"{gira}{aperta}>{rotulo}</text>')

    if n == 66 and parte:  # marfim com dourado, para se distinguir do livro ainda não lido
        cx0, cy0, cl, ca = cheio
        svg += caixa(cx0 + 1, cy0 + 1, cl - 2, ca - 2, "none", 'stroke="#c89b1d" stroke-width="2" rx="2"')
    svg += nome_na_lombada("#3d2a17", "#efe2c6")
    if parte:  # sobre a parte colorida, o nome fica claro
        svg += f'<clipPath id="c{n}">{caixa(*cheio, "#000")}</clipPath><g clip-path="url(#c{n})">{nome_na_lombada(*(("#241705", "none") if cor_grupo in CLARAS else ("#fff3d6", "#1d0f05")))}</g>'
    return svg + "</g>"


def estante(feitos):
    m, f, direita = MOLDURA, FUNDO, LARGURA - MOLDURA
    altura = m + ANDAR * len(ESTANTE) + m
    prontos = sum(feitos[n] == LIVROS[n][1] for n in LIVROS)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LARGURA} {altura}" role="group" '
           f'aria-label="Estante: {prontos} de 66 livros concluídos" '
           'style="display:block;width:100%;max-width:640px;margin:auto;font-family:Georgia,Gelasio,serif">') + DEFS
    for andar, secoes in enumerate(ESTANTE):
        alto = m + andar * ANDAR
        base = alto + 126  # onde os livros se apoiam
        atras, frente, teto = base - 7, base + 5, alto + 8
        # nicho: fundo, teto, paredes e piso se encontram nas mesmas quinas
        svg += madeira(m, alto, direita - m, frente - alto, "url(#fundo)", "veio_v")
        svg += face([(m, alto), (direita, alto), (direita - f, teto), (m + f, teto)], "#000", 'opacity=".5"')
        for borda, dentro in ((m, m + f), (direita, direita - f)):
            parede = [(borda, alto), (dentro, teto), (dentro, atras), (borda, frente)]
            svg += peca(parede, "#8a5a33", "veio_v") + face(parede, "#000", 'opacity=".22"')
        svg += caixa(m + f, teto, direita - m - 2 * f, 22, "url(#sombra)")
        svg += peca([(m, frente), (m + f, atras), (direita - f, atras), (direita, frente)], "url(#tampo)")
        svg += madeira(m, frente, direita - m, alto + ANDAR - frente, "url(#frente)")
        larguras = [100 if de == 66 else (ate - de + 1) * LIVRO_L for _, de, ate, _ in secoes]
        vao = (LARGURA - 2 * (m + f) - sum(larguras)) / (len(secoes) + 1)
        x = m + f + vao
        for (rotulo, de, ate, _), larg in zip(secoes, larguras):
            for i, n in enumerate(range(de, ate + 1)):
                svg += lombada(n, x + i * LIVRO_L, base, feitos)
            svg += (f'<text x="{x + larg / 2:g}" y="{base + 21:g}" fill="#241306" stroke="#f3cd8e" stroke-width="2" '
                    f'paint-order="stroke" font-size="10.5" font-weight="800" text-anchor="middle">{rotulo.upper()}</text>')
            x += larg + vao
    # moldura em meia-esquadria: quatro peças que se encontram a 45 graus
    w, h = LARGURA, altura
    svg += peca([(0, 0), (w, 0), (direita, m), (m, m)], "url(#frente)")
    svg += peca([(m, h - m), (direita, h - m), (w, h), (0, h)], "url(#frente)")
    svg += peca([(0, 0), (m, m), (m, h - m), (0, h)], "url(#coluna)", "veio_v")
    svg += peca([(w, 0), (w, h), (direita, h - m), (direita, m)], "url(#coluna)", "veio_v")
    for a, b in (((0, 0), (m, m)), ((w, 0), (direita, m)), ((0, h), (m, h - m)), ((w, h), (direita, h - m))):
        svg += f'<path d="M{a[0]} {a[1]}L{b[0]} {b[1]}" stroke="#4a2b14" stroke-width=".8"/>'
    svg += caixa(m, m, direita - m, h - 2 * m, "none", 'stroke="#4a2b14" stroke-width="1.2" pointer-events="none"')
    return svg + "</svg>"


def abrir_livro():
    s = st.session_state
    s.foco = s.estante.livro
    s.abas = ABA_LEITURA


def aba_estante():
    lidos = st.session_state.lidos
    feitos = concluidos(lidos)
    ESTANTE_CLICAVEL(data=estante(feitos), key="estante", on_livro_change=abrir_livro)
    prontos = sum(feitos[n] == LIVROS[n][1] for n in LIVROS)
    st.progress(len(lidos) / TOTAL, text=f"**{prontos}** de 66 livros · **{len(lidos)}** de {TOTAL} capítulos · **{100 * len(lidos) / TOTAL:.1f}%**")
    st.caption("Toque num livro para marcar os capítulos. A cor sobe conforme você lê.")
    with st.expander("Livros concluídos"):
        st.write(", ".join(LIVROS[n][0] for n in LIVROS if feitos[n] == LIVROS[n][1]) or "Nenhum ainda.")


def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))


def capitulos(livro, email):
    lidos = st.session_state.lidos
    nome, total, _ = LIVROS[livro]
    marcados = [c for c in range(1, total + 1) if (livro, c) in lidos]
    st.session_state[f"livro{livro}"] = marcados
    st.pills(f"**{nome}** ({len(marcados)}/{total})", range(1, total + 1), selection_mode="multi",
             key=f"livro{livro}", on_change=marcar, args=(livro, email))
    return len(marcados)


def ver_todos():
    st.session_state.foco = None


def lista_de_livros(email):
    s = st.session_state
    if livro := s.get("foco"):
        nome, total, _ = LIVROS[livro]
        st.button("Ver todos os livros", icon=":material/arrow_back:", on_click=ver_todos)
        st.subheader(nome)
        barra = st.empty()
        feitos = capitulos(livro, email)
        barra.progress(feitos / total, text=f"{feitos} de {total} capítulos · {100 * feitos / total:.0f}%")
        return
    busca = sem_acento(st.text_input("Procurar livro", placeholder="Ex.: João, Salmos", key="busca", icon=":material/search:").strip())
    a, b = st.columns(2)
    parte = a.selectbox("Parte da Bíblia", [TODA, *GRUPOS], key="grupo")
    situacao = b.selectbox("Situação", SITUACOES, key="situacao")
    feitos = concluidos(s.lidos)
    achou = False
    for grupo, livros in DO_GRUPO.items():
        if parte not in (TODA, grupo):
            continue
        visiveis = [
            n for n in livros
            if busca in sem_acento(LIVROS[n][0])
            and {"Todos": True, "Em andamento": 0 < feitos[n] < LIVROS[n][1],
                 "Não iniciados": feitos[n] == 0, "Concluídos": feitos[n] == LIVROS[n][1]}[situacao]
        ]
        if visiveis:
            achou = True
            st.subheader(grupo)
            for n in visiveis:
                capitulos(n, email)
    if not achou:
        st.info("Nenhum livro encontrado com esses filtros.")


def aba_leitura(email):
    lidos = st.session_state.lidos
    hoje = dt.datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    dia = st.date_input("Li no dia", value=hoje, max_value=hoje, format="DD/MM/YYYY", key="dia")
    resumo = st.empty()
    with st.expander("Diário de leitura"):
        dias = {}
        for (l, c), d in sorted(lidos.items()):
            dias.setdefault(d, {}).setdefault(l, []).append(c)
        for d in sorted(dias, reverse=True):
            st.markdown(f"**{data_br(d)}**  \n" + "  \n".join(f"{LIVROS[l][0]} {faixas(cs)}" for l, cs in dias[d].items()))
    lista_de_livros(email)
    resumo.metric("Capítulos no dia", sum(d == dia.isoformat() for d in lidos.values()))


def buscar_texto():
    s = st.session_state
    try:
        r = requests.get(f"https://bible-api.com/data/arc1911/{LIVROS[s.f_livro][2]}/{s.f_capitulo}", timeout=10)
        r.raise_for_status()
        versos = r.json()["verses"]
        partes = s.f_versiculos.replace(" ", "").split("-")
        if partes[0].isdigit():
            fim = int(partes[-1]) if partes[-1].isdigit() else int(partes[0])
            versos = [v for v in versos if int(partes[0]) <= v["verse"] <= fim]
        s.f_texto = " ".join(f"{v['verse']} {v['text'].strip()}" for v in versos)[:5000]
    except (requests.RequestException, KeyError, ValueError):
        st.toast("Texto indisponível. Digite ou cole o versículo.")


API_BIBLE = "https://rest.api.bible/v1"
PREFERIDAS = ["NAA", "NTLH", "NVI"]
# FUMS: contagem de leituras que os termos da API.Bible exigem de todo site.
FUMS = st.components.v2.component(
    "fums",
    html="<span></span>",
    js="""export default ({ data }) => {
      const contar = () => window.fums("trackView", data);
      if (window.fums) return contar();
      let s = document.getElementById("fums");
      if (!s) {
        s = document.createElement("script");
        s.id = "fums";
        s.src = "https://pkg.api.bible/fumsV3.min.js";
        document.head.append(s);
      }
      s.addEventListener("load", contar, { once: true });
    }""",
)


# Um dia de cache: os termos pedem atualização em até 30 dias e o plano grátis tem 5.000 chamadas por mês.
@st.cache_data(ttl=86400, max_entries=500, show_spinner="Carregando…")
def api_bible(caminho, **parametros):
    r = requests.get(API_BIBLE + caminho, params=parametros, timeout=15,
                     headers={"api-key": st.secrets["API_BIBLE_KEY"]})
    r.raise_for_status()  # erro não fica em cache
    return r.json()


def mover(passo):
    s = st.session_state
    livro, cap = s.b_livro, s.b_capitulo + passo
    if cap < 1:
        livro -= 1
        cap = LIVROS[livro][1]
    elif cap > LIVROS[livro][1]:
        livro, cap = livro + 1, 1
    s.b_livro, s.b_capitulo = livro, cap


def aba_biblia():
    if "API_BIBLE_KEY" not in st.secrets:
        st.info("Para ler o texto aqui, cadastre API_BIBLE_KEY em Settings > Secrets.")
        return
    try:
        versoes = api_bible("/bibles", language="por", **{"include-full-details": "true"})["data"]
        if not versoes:
            st.info("Sua chave ainda não tem nenhuma versão em português. Escolha as versões no painel da API.Bible.")
            return
        sigla = lambda v: v.get("abbreviationLocal") or v["abbreviation"]
        ordem = lambda v: PREFERIDAS.index(sigla(v)) if sigla(v) in PREFERIDAS else len(PREFERIDAS)
        por_id = {v["id"]: v for v in sorted(versoes, key=ordem)}
        versao = st.selectbox("Versão", list(por_id), key="b_versao",
                              format_func=lambda i: f"{sigla(por_id[i])} · {por_id[i].get('nameLocal') or por_id[i]['name']}")
        a, b = st.columns([2, 1])
        livro = a.selectbox("Livro", list(LIVROS), format_func=lambda n: LIVROS[n][0], key="b_livro")
        total = LIVROS[livro][1]
        if st.session_state.get("b_capitulo", 1) > total:
            st.session_state.b_capitulo = 1
        cap = b.selectbox("Capítulo", range(1, total + 1), key="b_capitulo")
        resposta = api_bible(f"/bibles/{versao}/chapters/{LIVROS[livro][2]}.{cap}",
                             **{"content-type": "text", "include-verse-numbers": "true", "include-titles": "true"})
        dados = resposta["data"]
        st.subheader(f"{LIVROS[livro][0]} {cap}")
        st.html(f'<div class="escritura">{html.escape(dados["content"].strip())}</div>')
        if token := resposta.get("meta", {}).get("fumsToken"):
            FUMS(data=token, key="fums")
        esq, dir_ = st.columns(2)
        esq.button("Anterior", icon=":material/chevron_left:", on_click=mover, args=(-1,),
                   disabled=livro == 1 and cap == 1, width="stretch")
        dir_.button("Próximo", icon=":material/chevron_right:", on_click=mover, args=(1,),
                    disabled=livro == 66 and cap == total, width="stretch")
        st.caption(f"{sigla(por_id[versao])} © {dados.get('copyright', '')}")
        st.markdown("Texto fornecido por [API.Bible](https://api.bible)")
        with st.expander("Direitos autorais"):
            st.text(por_id[versao].get("copyright") or dados.get("copyright", ""))
            st.markdown(por_id[versao].get("info") or "", unsafe_allow_html=False)
    except (requests.RequestException, KeyError, ValueError) as erro:
        codigo = getattr(getattr(erro, "response", None), "status_code", None)
        st.warning("A API.Bible recusou a chave ou a versão. Confira API_BIBLE_KEY e as versões no painel."
                   if codigo in (401, 403) else "Não foi possível carregar o texto agora. Tente de novo em instantes.")


def limpar():
    s = st.session_state
    s.editando = None
    s.f_livro, s.f_capitulo, s.f_cor = 1, 1, "amarelo"
    s.f_versiculos = s.f_texto = s.f_nota = ""


def salvar(email):
    s = st.session_state
    nome, total, _ = LIVROS[s.f_livro]
    if s.f_capitulo > total:
        st.toast(f"{nome} tem {total} capítulos.")
        return
    linha = {c: s[f"f_{c}"] for c in CAMPOS} | {"email": email}
    tabela = banco().table("anotacoes")
    if s.editando:
        tabela.update(linha).eq("id", s.editando).eq("email", email).execute()
    else:
        tabela.insert(linha).execute()
    s.notas = todos("anotacoes", email, "criado_em", "id")
    limpar()
    st.toast("Salvo.")


def editar(nota):
    st.session_state.editando = nota["id"]
    for c in CAMPOS:
        st.session_state[f"f_{c}"] = nota[c]


def apagar(nota, email):
    banco().table("anotacoes").delete().eq("id", nota["id"]).eq("email", email).execute()
    st.session_state.notas = [n for n in st.session_state.notas if n["id"] != nota["id"]]
    if st.session_state.editando == nota["id"]:
        limpar()


def aba_notas(email):
    a, b, c = st.columns([3, 1, 2])
    a.selectbox("Livro", list(LIVROS), format_func=lambda n: LIVROS[n][0], key="f_livro")
    b.number_input("Capítulo", 1, 150, key="f_capitulo")
    c.text_input("Versículos", placeholder="16 ou 1-3", max_chars=30, key="f_versiculos")
    st.button("Buscar texto", icon=":material/search:", on_click=buscar_texto)
    st.text_area("Texto do versículo ou destaque", max_chars=5000, key="f_texto")
    st.text_area("Minha anotação", max_chars=10000, key="f_nota")
    st.radio("Cor do destaque", list(CORES), format_func=lambda k: f"{CORES[k]} {k}", horizontal=True, key="f_cor")
    d, e = st.columns(2)
    d.button("Salvar", icon=":material/bookmark:", type="primary", on_click=salvar, args=(email,), width="stretch")
    e.button("Limpar", icon=":material/close:", on_click=limpar, width="stretch")

    filtro = st.text_input("Procurar nas anotações", icon=":material/search:").lower()
    for n in st.session_state.notas:
        titulo = f"{LIVROS[n['livro']][0]} {n['capitulo']}" + (f":{n['versiculos']}" if n["versiculos"] else "")
        if filtro not in f"{titulo} {n['texto']} {n['nota']}".lower():
            continue
        with st.container(border=True):
            st.markdown(f"{CORES[n['cor']]} **{titulo}**")
            if n["texto"]:
                with st.container(key=f"verso{n['id']}"):  # texto bíblico em serifa
                    st.text(n["texto"])
            if n["nota"]:
                st.text(n["nota"])
            x, y = st.columns(2)
            x.button("Editar", icon=":material/edit:", key=f"e{n['id']}", on_click=editar, args=(n,), width="stretch")
            with y.popover("Apagar", icon=":material/delete:", width="stretch"):
                st.button("Confirmar exclusão", key=f"a{n['id']}", on_click=apagar, args=(n, email))


st.html(ESTILO)
st.html('<h1 class="capa">Leitura da Bíblia</h1>')
def segredos_faltando():
    auth = ("redirect_uri", "cookie_secret", "client_id", "client_secret", "server_metadata_url")
    try:
        faltam = [k for k in ("SUPABASE_URL", "SUPABASE_SECRET_KEY") if k not in st.secrets]
        return faltam + [f"[auth] {k}" for k in auth if k not in st.secrets.get("auth", {})]
    except FileNotFoundError:  # nenhum segredo cadastrado
        return ["todos"]


if faltam := segredos_faltando():
    st.warning(f"O app ainda não foi configurado. Falta em Settings > Secrets: {', '.join(faltam)}.")
    st.stop()
if not st.user.is_logged_in:
    st.button("Entrar com Google", icon=":material/login:", type="primary", on_click=st.login)
    st.stop()
if not st.user.get("email_verified"):
    st.error("Sua conta Google não tem e-mail verificado.")
    st.button("Sair", on_click=st.logout)
    st.stop()

email = st.user.email.lower()
if st.session_state.get("dono") != email:
    st.session_state.lidos = {(r["livro"], r["capitulo"]): r["lido_em"] for r in todos("leituras", email, "livro", "capitulo")}
    st.session_state.notas = todos("anotacoes", email, "criado_em", "id")
    st.session_state.dono = email
    limpar()
# Mantém a posição na Bíblia mesmo quando outra aba está aberta.
for campo in ("b_versao", "b_livro", "b_capitulo"):
    if campo in st.session_state:
        st.session_state[campo] = st.session_state[campo]
# Mantém os valores do formulário mesmo quando a outra aba está aberta.
for campo in CAMPOS:
    st.session_state[f"f_{campo}"] = st.session_state[f"f_{campo}"]

inicio, biblia, leitura, notas = st.tabs([":material/home: Progresso", ":material/auto_stories: Bíblia", ABA_LEITURA, ":material/edit_note: Anotações"], key="abas", on_change="rerun")
with inicio:
    aba_estante()
    st.caption(email)
    st.button("Sair", icon=":material/logout:", on_click=st.logout)
with biblia:
    if biblia.open:  # só consulta a API com a aba aberta
        aba_biblia()
with leitura:
    aba_leitura(email)
with notas:
    aba_notas(email)
