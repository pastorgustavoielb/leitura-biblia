import datetime as dt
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
CORES = {"amarelo": "🟨", "verde": "🟩", "azul": "🟦", "rosa": "🟪"}
# Estante: 4 prateleiras; cada seção é (rótulo, primeiro livro, último livro, cor da lombada).
ESTANTE = [
    [("Pentateuco", 1, 5, "#6b3410"), ("Históricos", 6, 17, "#4a443c"), ("Poéticos", 18, 22, "#8c1c13")],
    [("Profetas maiores", 23, 27, "#17468f"), ("Profetas menores", 28, 39, "#17700f")],
    [("Evangelhos", 40, 43, "#8f2318"), ("Atos", 44, 44, "#5b14a8"), ("Cartas de Paulo", 45, 57, "#5c4d06")],
    [("Outras cartas", 58, 65, "#0d5470"), ("Profecia", 66, 66, "#a81f0a")],
]
CSS_ESTANTE = """<style>
.estante{background:#a9744a;border:10px solid #d9a35f;border-radius:6px;padding:0 6px}
.prateleira{display:flex;flex-wrap:wrap;justify-content:center;align-items:flex-end;gap:0 18px;padding-top:18px;border-bottom:10px solid #d9a35f}
.prateleira:last-child{border-bottom:0}
.secao{display:flex;flex-direction:column;align-items:center}
.livros{display:flex;align-items:flex-end;gap:1px}
.lombada{width:21px;height:132px;writing-mode:vertical-rl;transform:rotate(180deg);display:flex;align-items:center;justify-content:center;font:600 11px/1 sans-serif;white-space:nowrap;overflow:hidden;background:#efe6d8;color:#4a3a2c;border:1px solid #b9a78e;border-radius:2px}
.lombada.lido{color:#fff;border-color:#0006;box-shadow:inset 3px 0 5px #fff4,inset -3px 0 5px #0006}
.lombada.deitado{writing-mode:horizontal-tb;transform:none;width:110px;height:22px}
.rotulo{color:#fff;font:700 11px sans-serif;text-transform:uppercase;padding:5px 0;text-shadow:0 1px 2px #000}
</style>"""
CAMPOS = ("livro", "capitulo", "versiculos", "texto", "nota", "cor")

st.set_page_config(page_title="Leitura da Bíblia", page_icon="📖", layout="centered")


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


def estante(feitos):
    html = CSS_ESTANTE + '<div class="estante">'
    for prateleira in ESTANTE:
        html += '<div class="prateleira">'
        for rotulo, de, ate, cor in prateleira:
            html += '<div class="secao"><div class="livros">'
            for n in range(de, ate + 1):
                nome, total, _ = LIVROS[n]
                lido = feitos[n] == total
                classe = "lombada" + (" lido" if lido else "") + (" deitado" if n == 66 else "")
                estilo = f' style="background:{cor}"' if lido else ""
                dica = f"{nome}: {feitos[n]} de {total} capítulos"
                html += f'<div class="{classe}"{estilo} role="img" title="{dica}" aria-label="{dica}">{nome}</div>'
            html += f'</div><div class="rotulo">{rotulo}</div></div>'
        html += "</div>"
    return html + "</div>"


def aba_estante():
    lidos = st.session_state.lidos
    feitos = concluidos(lidos)
    a, b, c = st.columns(3)
    a.metric("Livros concluídos", f"{sum(feitos[n] == LIVROS[n][1] for n in LIVROS)} de {len(LIVROS)}")
    b.metric("Capítulos lidos", f"{len(lidos)} de {TOTAL}")
    c.metric("Progresso", f"{100 * len(lidos) / TOTAL:.1f}%")
    st.progress(len(lidos) / TOTAL)
    st.html(estante(feitos))
    st.caption("O livro ganha cor quando todos os capítulos são marcados.")


def aba_leitura(email):
    lidos = st.session_state.lidos
    hoje = dt.datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    dia = st.date_input("Li no dia", value=hoje, max_value=hoje, format="DD/MM/YYYY", key="dia")
    resumo = st.empty()
    grupo = st.selectbox("Parte da Bíblia", list(GRUPOS), key="grupo")
    for livro in DO_GRUPO[grupo]:
        nome, total, _ = LIVROS[livro]
        marcados = [c for c in range(1, total + 1) if (livro, c) in lidos]
        st.session_state[f"livro{livro}"] = marcados
        st.pills(f"**{nome}** ({len(marcados)}/{total})", range(1, total + 1), selection_mode="multi",
                 key=f"livro{livro}", on_change=marcar, args=(livro, email))
    resumo.metric("Capítulos no dia", sum(d == dia.isoformat() for d in lidos.values()))
    with st.expander("Diário de leitura"):
        dias = {}
        for (l, c), d in sorted(lidos.items()):
            dias.setdefault(d, []).append(f"{LIVROS[l][0]} {c}")
        for d in sorted(dias, reverse=True):
            st.text(f"{data_br(d)}: {', '.join(dias[d])}")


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
    st.button("Buscar texto", on_click=buscar_texto)
    st.text_area("Texto do versículo ou destaque", max_chars=5000, key="f_texto")
    st.text_area("Minha anotação", max_chars=10000, key="f_nota")
    st.radio("Cor do destaque", list(CORES), format_func=lambda k: f"{CORES[k]} {k}", horizontal=True, key="f_cor")
    d, e = st.columns(2)
    d.button("Salvar", type="primary", on_click=salvar, args=(email,), width="stretch")
    e.button("Limpar", on_click=limpar, width="stretch")

    filtro = st.text_input("Procurar nas anotações").lower()
    for n in st.session_state.notas:
        titulo = f"{LIVROS[n['livro']][0]} {n['capitulo']}" + (f":{n['versiculos']}" if n["versiculos"] else "")
        if filtro not in f"{titulo} {n['texto']} {n['nota']}".lower():
            continue
        with st.container(border=True):
            st.markdown(f"{CORES[n['cor']]} **{titulo}**")
            if n["texto"]:
                st.text(n["texto"])
            if n["nota"]:
                st.text(f"📝 {n['nota']}")
            x, y = st.columns(2)
            x.button("Editar", key=f"e{n['id']}", on_click=editar, args=(n,), width="stretch")
            with y.popover("Apagar", width="stretch"):
                st.button("Confirmar exclusão", key=f"a{n['id']}", on_click=apagar, args=(n, email))


st.title("📖 Leitura da Bíblia")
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
    st.button("Entrar com Google", type="primary", on_click=st.login)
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
# Mantém os valores do formulário mesmo quando a outra aba está aberta.
for campo in CAMPOS:
    st.session_state[f"f_{campo}"] = st.session_state[f"f_{campo}"]

st.sidebar.write(email)
st.sidebar.button("Sair", on_click=st.logout)
inicio, leitura, notas = st.tabs(["📚 Estante", "✅ Leitura", "✍️ Anotações"])
with inicio:
    aba_estante()
with leitura:
    aba_leitura(email)
with notas:
    aba_notas(email)
