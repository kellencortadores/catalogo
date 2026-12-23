"""Pronta-Entrega Kellen Cortadores: controla o estoque e gera o HTML das clientes."""
import base64, io, json, os, re, shutil, webbrowser
import tkinter as tk
from datetime import datetime
from html import escape
from html.parser import HTMLParser
from tkinter import ttk, filedialog, messagebox

PASTA = os.path.dirname(os.path.abspath(__file__))
DADOS = r"C:\Users\Acer\Downloads\estoque.json"
WHATS = "5512988548845"
DESTINO = r"C:\Users\Acer\Downloads\Temas\catalogo\Pronta Entrega.html"
SALVA = "(foto salva no estoque)"


def migrar():
    """Traz o estoque antigo e troca as fotos em arquivo por base64 dentro do JSON."""
    antigo = os.path.join(PASTA, "estoque.json")
    origem = DADOS if os.path.exists(DADOS) else antigo
    if not os.path.exists(origem):
        return
    with open(origem, encoding="utf-8") as f:
        d = json.load(f)
    pendente = False
    for it in d["itens"]:
        if it["foto"] and not it["foto"].startswith("data:"):
            dados = foto64(it["foto"])
            if dados:
                it["foto"] = dados
            else:
                pendente = True
    os.makedirs(os.path.dirname(DADOS), exist_ok=True)
    with open(DADOS, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    if origem == antigo and os.path.abspath(antigo) != os.path.abspath(DADOS):
        os.remove(antigo)
    if not pendente:  # pastas criadas por versões anteriores
        for base in (PASTA, os.path.dirname(DADOS)):
            shutil.rmtree(os.path.join(base, "fotos_estoque"), ignore_errors=True)


class LeitorCatalogo(HTMLParser):
    """Lê os cards de um HTML de tema (ignora as fotos de referência)."""
    def __init__(self):
        super().__init__()
        self.itens, self.card = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag == "div" and "card" in classes and a.get("data-nome"):
            self.card = dict(nome=a["data-nome"], preco=float(a.get("data-preco") or 0), foto="")
            self.itens.append(self.card)
        elif tag == "div" and "ref" in classes:
            self.card = None
        elif tag == "img" and self.card and not self.card["foto"]:
            self.card["foto"] = a.get("src", "")


def numero(txt):
    txt = str(txt).replace("R$", "").strip()
    if "," in txt:
        txt = txt.replace(".", "").replace(",", ".")
    return float(txt)


def reais(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def foto64(caminho):
    if caminho.startswith("data:"):
        return caminho
    if not caminho or not os.path.exists(caminho):
        return ""
    try:  # com Pillow a página fica bem mais leve
        from PIL import Image
        img = Image.open(caminho).convert("RGBA")
        img.thumbnail((600, 600))
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=82)
        dados, tipo = buf.getvalue(), "webp"
    except OSError:  # arquivo que não é uma imagem válida
        return ""
    except ImportError:
        with open(caminho, "rb") as f:
            dados = f.read()
        tipo = os.path.splitext(caminho)[1][1:].lower().replace("jpg", "jpeg")
    return f"data:image/{tipo};base64,{base64.b64encode(dados).decode()}"


CSS = """
*{box-sizing:border-box;margin:0}
body{font-family:Nunito,Arial,sans-serif;background:#fff6fa;color:#3b0a2a;padding-bottom:40px}
header{background:#d6006c;color:#fff;text-align:center;padding:36px 16px 44px;
 clip-path:polygon(0 0,100% 0,100% 88%,50% 100%,0 88%)}
h1,h2,.preco{font-family:'Lilita One',Impact,sans-serif;font-weight:400}
h1{font-size:clamp(2.2rem,9vw,4rem);line-height:1}
header p{margin-top:10px;font-size:1.1rem}
h2{text-align:center;font-size:1.8rem;margin:28px 12px 0}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,340px));justify-content:center;gap:22px;padding:20px 14px}
article{background:#fff;border:3px solid #d6006c;border-radius:22px;overflow:hidden;position:relative}
article img{width:100%;aspect-ratio:1;object-fit:contain;display:block}
.selo{position:absolute;top:12px;right:12px;background:#ffd60a;border-radius:50%;width:78px;height:78px;
 display:grid;place-content:center;text-align:center;font-weight:900;transform:rotate(10deg)}
.corpo{padding:16px;text-align:center}
.semfoto .corpo{padding-top:100px}
s{color:#8a6a7c}
.preco{font-size:2.6rem;color:#d6006c}
.restam{background:#ffd60a;border-radius:8px;padding:6px;font-weight:900;margin:8px 0}
ol{list-style:none;padding:0;text-align:left}
li{border-radius:10px;padding:8px 12px;margin-top:6px}
.ok{background:#d9f7e3;color:#0b5c2a;font-weight:700}
.vaga{border:2px dashed #d6006c;color:#d6006c}
.botao{display:block;margin-top:14px;background:#128c4a;color:#fff;text-decoration:none;font-weight:900;padding:14px;border-radius:40px}
.fim header,.fim .preco{filter:grayscale(.4)}
footer{text-align:center;font-size:.9rem;padding:10px}
button{border:0;font:900 1rem Nunito,Arial,sans-serif;cursor:pointer;width:100%}
article.marcado{border-color:#128c4a;box-shadow:0 0 0 4px #128c4a}
.marcado .botao{background:#ffd60a;color:#3b0a2a}
article img{cursor:zoom-in}
#enviar{position:fixed;bottom:12px;left:5%;width:90%;z-index:5;box-shadow:0 4px 18px #0006}
#enviar[hidden]{display:none}
dialog{border:0;padding:0;background:none;margin:auto;max-width:95vw}
dialog img{max-width:95vw;max-height:90vh;background:#fff;border-radius:16px;display:block}
dialog::backdrop{background:#000c}
body{padding-bottom:90px}
@media(max-width:600px){
 main{grid-template-columns:1fr 1fr;gap:10px;padding:14px 8px}
 .corpo{padding:8px}.preco{font-size:1.6rem}h3{font-size:.95rem}
 .selo{width:52px;height:52px;font-size:.75rem;top:6px;right:6px}
 li{padding:5px 6px;font-size:.8rem}.botao{padding:10px 4px}
}
"""


JS = """
<button id="enviar" class="botao" hidden></button><dialog><img alt="Foto ampliada"></dialog>
<script>
const barra=document.getElementById('enviar'),zoom=document.querySelector('dialog');
const botoes=[...document.querySelectorAll('button[data-item]')];
let sel=[];try{sel=JSON.parse(localStorage.getItem('pronta'))||[]}catch(e){}
function pintar(){
 botoes.forEach(b=>{const on=sel.includes(b.dataset.item);
  b.closest('article').classList.toggle('marcado',on);b.textContent=on?'✔ Marcado':'Quero este'});
 sel=sel.filter(x=>botoes.some(b=>b.dataset.item===x));
 barra.hidden=!sel.length;barra.textContent='Enviar meu pedido no WhatsApp ('+sel.length+')';
 try{localStorage.setItem('pronta',JSON.stringify(sel))}catch(e){}
}
botoes.forEach(b=>b.onclick=()=>{const x=b.dataset.item;
 sel=sel.includes(x)?sel.filter(y=>y!==x):[...sel,x];pintar()});
barra.onclick=()=>{const t='Oi! Quero participar da pronta-entrega (1 un. de cada):\\n- '+sel.join('\\n- ')+'\\nMeu nome: ';
 location.href='https://wa.me/WHATS?text='+encodeURIComponent(t)};
document.querySelectorAll('article img').forEach(i=>i.onclick=()=>{zoom.firstChild.src=i.src;zoom.showModal()});
zoom.onclick=()=>zoom.close();
pintar();
</script>""".replace("WHATS", WHATS)


def card(it, pct, fechado, primeiro_nome):
    novo = it["preco"] * pct / 100
    nomes = [n.strip() for n in it["clientes"] if n.strip()]
    if primeiro_nome:
        nomes = [n.split()[0] for n in nomes]
    livres = max(it["qtd"] - len(nomes), 0)
    lista = "".join(f'<li class="ok">✔ {escape(n)}</li>' for n in nomes)
    botao = ""
    if fechado:
        aviso = "Lote encerrado"
    else:
        lista += '<li class="vaga">Vaga livre. Pode ser a sua!</li>' * livres
        if livres == 0:
            aviso = "Esgotado"
        else:
            aviso = "Última unidade!" if livres == 1 else f"Restam {livres} de {it['qtd']}"
            item = escape(f"{it['nome']} por {reais(novo)}")
            botao = f'<button class="botao" data-item="{item}">Quero este</button>'
    img = foto64(it["foto"])
    img = f'<img src="{img}" alt="{escape(it["nome"])}">' if img else ""
    classe = "" if img else "semfoto"
    return f"""<article class="{classe}">{img}<div class="selo">{100 - pct:g}%<br>OFF</div><div class="corpo">
<h3>{escape(it['nome'])}</h3><s>{reais(it['preco'])}</s><div class="preco">{reais(novo)}</div>
<div class="restam">{aviso}</div><ol>{lista}</ol>{botao}</div></article>"""


def pagina(itens, pct, fechado=False, primeiro_nome=True):
    titulo = "Lote encerrado" if fechado else "Pronta-Entrega"
    sub = ("Parabéns às clientes que garantiram o desconto! Fique de olho no próximo lote."
           if fechado else "Preços menores só nesta página. Poucas unidades, já prontas!")
    secoes = ""
    for tipo, nome in (("Kit", "Kits"), ("Individual", "Itens individuais")):
        grupo = [card(i, pct, fechado, primeiro_nome) for i in itens if i["tipo"] == tipo]
        if grupo:
            secoes += f"<h2>{nome}</h2><main>{''.join(grupo)}</main>"
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{titulo}</title>
<link href="https://fonts.googleapis.com/css2?family=Lilita+One&family=Nunito:wght@400;700;900&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body class="{'fim' if fechado else ''}">
<header><h1>{titulo}</h1><p>{sub}</p></header>{secoes}
{"" if fechado else JS}
<footer>Kellen Cortadores. Atualizado em {datetime.now():%d/%m/%Y às %H:%M}</footer></body></html>"""


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pronta-Entrega")
        self.geometry("900x640")
        self.itens, self.pct, self.atual, self.campos = [], 80, None, []
        migrar()
        if os.path.exists(DADOS):
            with open(DADOS, encoding="utf-8") as f:
                d = json.load(f)
            self.itens, self.pct = d["itens"], d["pct"]

        topo = ttk.Frame(self, padding=8)
        topo.pack(fill="x")
        ttk.Label(topo, text="Preço de pronta-entrega (% do catálogo):").pack(side="left")
        self.v_pct = tk.StringVar(value=f"{self.pct:g}")
        ttk.Entry(topo, textvariable=self.v_pct, width=6).pack(side="left", padx=5)
        self.v_primeiro = tk.BooleanVar(value=True)
        ttk.Checkbutton(topo, text="Mostrar só o primeiro nome", variable=self.v_primeiro).pack(side="left", padx=10)
        ttk.Button(topo, text="Fechar lote", command=lambda: self.gerar(True)).pack(side="right")
        ttk.Button(topo, text="Gerar HTML", command=self.gerar).pack(side="right", padx=5)

        esq = ttk.Frame(self, padding=8)
        esq.pack(side="left", fill="y")
        self.lista = tk.Listbox(esq, width=36, exportselection=False)
        self.lista.pack(fill="y", expand=True)
        self.lista.bind("<<ListboxSelect>>", self.abrir)
        ttk.Button(esq, text="📥 Importar do catálogo (HTML)", command=self.importar).pack(fill="x")
        ttk.Button(esq, text="Novo item", command=self.novo).pack(fill="x")
        ttk.Button(esq, text="Excluir item", command=self.excluir).pack(fill="x")

        f = ttk.Frame(self, padding=8)
        f.pack(side="left", fill="both", expand=True)
        self.v = {k: tk.StringVar() for k in ("nome", "tipo", "preco", "qtd", "foto")}
        rotulos = ("Nome", "Tipo", "Preço do catálogo", "Unidades prontas", "Foto")
        for i, (k, r) in enumerate(zip(self.v, rotulos)):
            ttk.Label(f, text=r).grid(row=i, column=0, sticky="w", pady=2)
            if k == "tipo":
                w = ttk.Combobox(f, textvariable=self.v[k], values=("Individual", "Kit"), state="readonly")
            else:
                w = ttk.Entry(f, textvariable=self.v[k], width=45)
            w.grid(row=i, column=1, sticky="we")
        ttk.Button(f, text="Escolher foto", command=self.escolher).grid(row=5, column=1, sticky="w")
        ttk.Button(f, text="Salvar item / atualizar campos", command=self.salvar).grid(row=6, column=1, sticky="w", pady=6)
        self.quadro = ttk.LabelFrame(f, text="Clientes confirmadas (1 campo por unidade)", padding=8)
        self.quadro.grid(row=7, column=0, columnspan=2, sticky="nswe")
        self.v["qtd"].trace_add("write", self.ao_mudar_qtd)
        self.protocol("WM_DELETE_WINDOW", self.sair)
        self.atualizar()
        self.novo()

    def atualizar(self):
        self.lista.delete(0, "end")
        for i in self.itens:
            n = sum(bool(c.strip()) for c in i["clientes"])
            self.lista.insert("end", f"{i['nome']}  ({n}/{i['qtd']})")

    def montar_campos(self, nomes, qtd):
        for w in self.quadro.winfo_children():
            w.destroy()
        self.campos = []
        for n in range(qtd):
            var = tk.StringVar(value=nomes[n] if n < len(nomes) else "")
            col = n // 12 * 2  # 12 campos por coluna
            ttk.Label(self.quadro, text=f"{n + 1}.").grid(row=n % 12, column=col)
            ttk.Entry(self.quadro, textvariable=var, width=24).grid(row=n % 12, column=col + 1, padx=4, pady=1)
            self.campos.append(var)

    def ao_mudar_qtd(self, *_):
        txt = self.v["qtd"].get().strip()
        if not txt.isdecimal() or not 0 < int(txt) <= 100:
            return
        nomes = [c.get() for c in self.campos]
        # nunca esconde um campo que já tem nome
        usados = max((i + 1 for i, n in enumerate(nomes) if n.strip()), default=0)
        self.montar_campos(nomes, max(int(txt), usados))

    def novo(self):
        self.atual = None
        self.lista.selection_clear(0, "end")
        for k, v in self.v.items():
            v.set({"tipo": "Individual", "qtd": "1"}.get(k, ""))
        self.montar_campos([], 1)

    def abrir(self, _=None):
        sel = self.lista.curselection()
        if not sel:
            return
        self.atual = sel[0]
        it = self.itens[self.atual]
        for k, v in self.v.items():
            if k == "foto" and it[k].startswith("data:"):
                v.set(SALVA)
            else:
                v.set(f"{it[k]:.2f}".replace(".", ",") if k == "preco" else it[k])
        self.montar_campos(it["clientes"], it["qtd"])

    def escolher(self):
        c = filedialog.askopenfilename(filetypes=[("Imagens", "*.png *.jpg *.jpeg *.webp")])
        if c:
            self.v["foto"].set(c)
            if not self.v["nome"].get():
                self.v["nome"].set(os.path.splitext(os.path.basename(c))[0])

    def importar(self):
        arquivos = filedialog.askopenfilenames(title="Escolha os HTMLs de tema",
                                               filetypes=[("HTML", "*.html")])
        achados = []
        for arq in arquivos:
            leitor = LeitorCatalogo()
            with open(arq, encoding="utf-8") as f:
                leitor.feed(f.read())
            achados += [(it, arq) for it in leitor.itens]
        if not achados:
            if arquivos:
                messagebox.showinfo("Importar", "Não encontrei produtos nesses arquivos.")
            return

        janela = tk.Toplevel(self)
        janela.title("Digite as unidades em estoque (0 = não entra)")
        janela.geometry("620x620")
        janela.grab_set()
        busca = tk.StringVar()
        ttk.Label(janela, text="Buscar:").pack(anchor="w", padx=8)
        ttk.Entry(janela, textvariable=busca).pack(fill="x", padx=8)
        rodape = ttk.Frame(janela, padding=8)
        rodape.pack(side="bottom", fill="x")
        tela = tk.Canvas(janela, highlightthickness=0)
        barra = ttk.Scrollbar(janela, command=tela.yview)
        dentro = ttk.Frame(tela)
        dentro.bind("<Configure>", lambda e: tela.configure(scrollregion=tela.bbox("all")))
        tela.create_window(0, 0, window=dentro, anchor="nw")
        tela.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        tela.pack(fill="both", expand=True, padx=8, pady=6)
        janela.bind("<MouseWheel>", lambda e: tela.yview_scroll(-e.delta // 120, "units"))

        try:
            from PIL import Image, ImageTk
        except ImportError:
            Image = None
        linhas, janela.miniaturas = [], []
        for it, arq in achados:
            linha = ttk.Frame(dentro, padding=3)
            linha.pack(fill="x")
            q = tk.StringVar(value="0")
            ttk.Spinbox(linha, from_=0, to=99, textvariable=q, width=4).pack(side="left", padx=(0, 8))
            m = re.match(r"data:image/\w+;base64,(.+)", it["foto"], re.S)
            if Image and m:
                img = Image.open(io.BytesIO(base64.b64decode(m[1])))
                img.thumbnail((64, 64))
                janela.miniaturas.append(ImageTk.PhotoImage(img))
                ttk.Label(linha, image=janela.miniaturas[-1]).pack(side="left", padx=(0, 8))
            ttk.Label(linha, text=f"{it['nome']}\n{reais(it['preco'])}").pack(side="left")
            linhas.append((linha, q, it, arq))

        def filtrar(*_):
            for linha, *_resto in linhas:
                linha.pack_forget()
            termo = busca.get().lower()
            for linha, _, it, _ in linhas:
                if termo in it["nome"].lower():
                    linha.pack(fill="x")
            tela.yview_moveto(0)
        busca.trace_add("write", filtrar)

        def adicionar():
            escolhidos = [(int(q.get()), it, arq) for _, q, it, arq in linhas
                          if q.get().isdigit() and int(q.get()) > 0]
            for qtd, it, arq in escolhidos:
                existente = next((x for x in self.itens if x["nome"] == it["nome"]), None)
                if existente:  # já está no estoque: atualiza sem apagar as clientes
                    confirmadas = sum(bool(c.strip()) for c in existente["clientes"])
                    existente["qtd"] = max(qtd, confirmadas)
                    existente["clientes"] = [c for c in existente["clientes"] if c.strip()]
                    existente["preco"] = it["preco"]
                    existente["foto"] = (it["foto"] if it["foto"].startswith("data:")
                                         else foto64(os.path.join(os.path.dirname(arq), it["foto"]))) or existente["foto"]
                    continue
                eh_kit = "kit" in (it["nome"] + os.path.basename(arq)).lower()
                self.itens.append(dict(nome=it["nome"], tipo="Kit" if eh_kit else "Individual",
                                       preco=it["preco"], qtd=qtd, clientes=[],
                                       foto=it["foto"] if it["foto"].startswith("data:")
                                       else foto64(os.path.join(os.path.dirname(arq), it["foto"]))))
            self.gravar()
            self.atualizar()
            self.novo()
            janela.destroy()
            sem = [it["nome"] for _, it, _ in escolhidos if not it["preco"]]
            if sem:
                messagebox.showwarning("Sem preço", "Preencha o preço destes itens:\n" + "\n".join(sem))

        ttk.Button(rodape, text="Adicionar ao estoque", command=adicionar).pack(side="right")

    def salvar(self):
        try:
            nome = self.v["nome"].get().strip()
            preco, qtd = numero(self.v["preco"].get()), int(self.v["qtd"].get())
            assert nome and preco > 0 and qtd > 0
        except (ValueError, AssertionError):
            messagebox.showwarning("Atenção", "Preencha nome, preço e unidades (maiores que zero).")
            return False
        nomes = [c.get().strip() for c in self.campos if c.get().strip()]
        if len(nomes) > qtd:
            messagebox.showwarning("Atenção", "Há mais clientes do que unidades. Apague um nome antes.")
            return False
        foto = self.v["foto"].get()
        if foto == SALVA and self.atual is not None:
            foto = self.itens[self.atual]["foto"]
        else:
            foto = foto64(foto)
        it = dict(nome=nome, tipo=self.v["tipo"].get(), preco=preco, qtd=qtd,
                  foto=foto, clientes=[c.get() for c in self.campos][:qtd])
        if len(self.campos) > qtd:
            it["clientes"] = nomes
        if self.atual is None:
            self.itens.append(it)
            self.atual = len(self.itens) - 1
        else:
            self.itens[self.atual] = it
        self.gravar()
        self.atualizar()
        self.lista.selection_set(self.atual)
        if foto.startswith("data:"):
            self.v["foto"].set(SALVA)
        self.montar_campos(it["clientes"], qtd)
        return True

    def gravar(self):
        try:
            self.pct = numero(self.v_pct.get())
        except ValueError:
            pass
        with open(DADOS, "w", encoding="utf-8") as f:
            json.dump({"pct": self.pct, "itens": self.itens}, f, ensure_ascii=False, indent=2)

    def excluir(self):
        if self.atual is not None and messagebox.askyesno("Excluir", "Excluir este item?"):
            del self.itens[self.atual]
            self.gravar()
            self.atualizar()
            self.novo()

    def sair(self):
        if self.atual is not None and not self.salvar():
            if not messagebox.askyesno("Sair", "Fechar sem salvar o item aberto?"):
                return
        self.gravar()
        self.destroy()

    def gerar(self, fechado=False):
        if self.v["nome"].get().strip() and not self.salvar():
            return
        try:
            pct = numero(self.v_pct.get())
            assert 0 < pct < 100
        except (ValueError, AssertionError):
            return messagebox.showwarning("Atenção", "A porcentagem deve ficar entre 1 e 99.")
        if not self.itens:
            return messagebox.showwarning("Atenção", "Cadastre pelo menos um item.")
        sem = [i["nome"] for i in self.itens if i["preco"] <= 0]
        if sem:
            return messagebox.showwarning("Sem preço", "Preencha o preço de:\n" + "\n".join(sem))
        sem_foto = [i["nome"] for i in self.itens if not foto64(i["foto"])]
        if sem_foto and not messagebox.askyesno(
                "Sem foto", "Estes itens estão sem foto:\n" + "\n".join(sem_foto) + "\n\nGerar assim mesmo?"):
            return
        if fechado and not messagebox.askyesno("Fechar lote", "Gerar a página de lote encerrado?"):
            return
        self.gravar()
        caminho = DESTINO
        if fechado:  # fica ao lado, sem apagar a página de pronta-entrega
            caminho = os.path.join(os.path.dirname(DESTINO), "Lote Encerrado.html")
        try:
            os.makedirs(os.path.dirname(caminho), exist_ok=True)
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(pagina(self.itens, pct, fechado, self.v_primeiro.get()))
        except OSError as erro:
            return messagebox.showerror("Não consegui salvar", str(erro))
        webbrowser.open("file:///" + caminho.replace("\\", "/"))


if __name__ == "__main__":
    App().mainloop()
