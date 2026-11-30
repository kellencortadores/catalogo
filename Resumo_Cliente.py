# -*- coding: utf-8 -*-
"""
Resumo da Cliente - Kellen Cortadores
Lê a pasta de uma cliente (C:\\Users\\Acer\\Desktop\\Clientes\\<nome>) e gera a imagem
"Itens separados para você" com foto, nome, tamanho e valor de cada item.

 - item de catálogo = atalho (.lnk) -> usa o PNG e o "R$xx.txt" da pasta do modelo/tamanho
 - item personalizado = pasta local -> usa o PNG e o "R$xx.txt" que estiverem dentro dela
   (se faltar algo, tenta o atalho que houver dentro da pasta)
 - pasta SEDEX / FRETE / PAC / Retirada = define o envio (não é item). Se tiver "R$xx.txt"
   dentro, o valor do envio é lido dela. Sem pasta de envio: "à combinar".
 - a imagem é salva dentro da própria pasta da cliente

Uso:  python Resumo_Cliente.py            (abre a janela e pede a pasta da cliente)
      python Resumo_Cliente.py "C:\\...\\Clientes\\Marina Tavares"
Precisa do Pillow:  pip install pillow
"""
import os
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ_CLIENTES = r"C:\Users\Acer\Desktop\Clientes"
A_COMBINAR = "A combinar"
# pastas da cliente que definem o envio (primeira palavra do nome, em minúsculas)
ENVIO_PASTAS = {"sedex": "SEDEX", "frete": "FRETE", "pac": "PAC (Correios)", "retirada": "Retirada"}

# cores iguais às do painel
ROXO, TEXTO, CINZA = "#6B2D5C", "#2A1F2D", "#6D6174"
CAIXA, LINHA, AMARELO = "#F6F2FA", "#E4DCEC", "#FFE9A8"
FUNDO, BRANCO = "#FBF9FD", "#FFFFFF"
GRAD_A, GRAD_B = "#5A2350", "#B8528C"          # gradiente (roxo -> rosa)


# ---------------------------------------------------------------- leitura da pasta
def fmt_brl(v):
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + s


def parse_preco(txt):
    m = re.search(r"R\$\s*([\d.]+(?:,\d{1,2})?)", txt)
    if not m:
        return None
    s = m.group(1)
    try:
        return float(s.replace(".", "").replace(",", ".")) if "," in s else float(s)
    except ValueError:
        return None


def resolver_atalhos(caminhos):
    """Resolve vários .lnk de uma vez (Windows, via PowerShell). Retorna {lnk: destino}."""
    if not caminhos or os.name != "nt":
        return {}
    lista = ",".join("'" + c.replace("'", "''") + "'" for c in caminhos)
    ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;$s=New-Object -ComObject WScript.Shell;"
          f"foreach($p in @({lista})){{try{{Write-Output ($p+'|'+$s.CreateShortcut($p).TargetPath)}}catch{{}}}}")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                           text=True, encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        return {}
    out = {}
    for linha in r.stdout.splitlines():
        if "|" in linha:
            a, b = linha.rsplit("|", 1)
            out[a.strip()] = b.strip()
    return out


def ler_pasta_item(pasta, nome):
    """Devolve (png, preco) encontrados dentro de uma pasta de modelo/tamanho."""
    png, preco = None, None
    try:
        arqs = sorted(os.listdir(pasta))
    except OSError:
        return None, None
    pngs = [a for a in arqs if a.lower().endswith(".png")]
    if pngs:
        igual = [a for a in pngs if os.path.splitext(a)[0].strip().lower() == nome.lower()]
        png = os.path.join(pasta, (igual or pngs)[0])
    for a in arqs:
        if a.lower().endswith(".txt"):
            preco = parse_preco(a)
            if preco is None:
                try:
                    with open(os.path.join(pasta, a), encoding="utf-8", errors="ignore") as f:
                        preco = parse_preco(f.read(200))
                except OSError:
                    pass
            if preco is not None:
                break
    return png, preco


def dividir_nome(nome):
    m = re.match(r"^(.*\S)\s+(\d+(?:[.,]\d+)?\s*cm)$", nome, re.I)
    return (m.group(1), re.sub(r"\s+", "", m.group(2))) if m else (nome, "")


def coletar_itens(pasta_cliente):
    """Devolve (itens, envio, valor_envio)."""
    entradas = []
    envio, valor_envio = A_COMBINAR, None
    for e in os.scandir(pasta_cliente):
        if e.name.startswith((".", "~")):
            continue
        partes = e.name.lower().split()
        if e.is_dir() and partes and partes[0] in ENVIO_PASTAS:
            envio = ENVIO_PASTAS[partes[0]]
            _, valor_envio = ler_pasta_item(e.path, e.name)   # lê R$xx.txt da pasta, se houver
            continue
        if e.is_dir() or e.name.lower().endswith(".lnk"):
            entradas.append(e)
    # prioridade 1: pastas locais (personalizados) no topo; prioridade 2: atalhos do catálogo;
    # em cada grupo, ordem de criação
    entradas.sort(key=lambda e: (0 if e.is_dir() else 1, e.stat().st_ctime, e.name.lower()))

    lnks = [e.path for e in entradas if e.name.lower().endswith(".lnk")]
    for e in entradas:
        if e.is_dir():
            lnks += [os.path.join(e.path, a) for a in os.listdir(e.path) if a.lower().endswith(".lnk")]
    destinos = resolver_atalhos(lnks)

    itens = []
    for e in entradas:
        if e.name.lower().endswith(".lnk"):
            nome = e.name[:-4]
            alvo = destinos.get(e.path, "")
            png, preco = ler_pasta_item(alvo, nome) if os.path.isdir(alvo) else (None, None)
        else:
            nome = e.name
            png, preco = ler_pasta_item(e.path, nome)
            if png is None or preco is None:        # ex.: pedido avulso de kit, com atalho dentro da pasta
                for a in os.listdir(e.path):
                    if a.lower().endswith(".lnk"):
                        alvo = destinos.get(os.path.join(e.path, a), "")
                        if os.path.isdir(alvo):
                            p2, v2 = ler_pasta_item(alvo, nome)
                            png, preco = png or p2, preco if preco is not None else v2
                        break
        base, tam = dividir_nome(nome)
        itens.append({"nome": base, "tamanho": tam, "preco": preco, "png": png, "usar": True,
                      "local": not e.name.lower().endswith(".lnk")})
    return itens, envio, valor_envio


# ---------------------------------------------------------------- desenho da imagem
# Fontes: Georgia (títulos elegantes) + Segoe UI (texto legível). Se faltarem, usa alternativas.
_FONTES = {
    "titulo":    [r"georgiab.ttf", "Georgia Bold.ttf", "DejaVuSerif-Bold.ttf"],
    "titulo_it": [r"georgiaz.ttf", "georgiai.ttf", "DejaVuSerif-Italic.ttf"],
    "corpo":     [r"segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"],
    "corpo_sb":  [r"seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "corpo_b":   [r"segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
}
_PASTAS_FONTES = ("", "C:\\Windows\\Fonts\\", "/usr/share/fonts/truetype/dejavu/", "/Library/Fonts/",
                  "/System/Library/Fonts/Supplemental/")


def _fonte(estilo, px):
    for c in _FONTES[estilo]:
        for base in _PASTAS_FONTES:
            try:
                return ImageFont.truetype(base + c, px)
            except OSError:
                pass
    return ImageFont.load_default()


def _cortar(d, t, fonte, maximo):
    if d.textlength(t, font=fonte) <= maximo:
        return t
    while len(t) > 1 and d.textlength(t + "…", font=fonte) > maximo:
        t = t[:-1]
    return t + "…"


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _gradiente(w, h, c1, c2):
    """Gradiente horizontal c1 -> c2 com leve inclinação (diagonal suave)."""
    a, b = _rgb(c1), _rgb(c2)
    g = Image.new("RGB", (w, h))
    gd = ImageDraw.Draw(g)
    for x in range(w + h // 3):
        t = min(1.0, x / max(1, w + h // 3 - 1))
        cor = tuple(int(p + (q - p) * t) for p, q in zip(a, b))
        gd.line([(x, 0), (x - h // 3, h)], fill=cor, width=2)
    return g


# ---------------------------------------------------------------- fundo "mesa de biscoitos"
ROSA_FUNDO = "#FFAACC"          # cor base do fundo (RGB ffaacc)
_PALETA_BISC = {
    "massa": (201, 138, 85), "massa_esc": (160, 102, 58), "glace": (255, 255, 255),
    "menta": (170, 224, 196), "amarelo": (255, 226, 140), "roxo": (184, 82, 140),
    "azul": (150, 210, 238), "vermelho": (232, 70, 96), "choc": (110, 62, 40),
}


def _sprite(tipo, lado, cor_extra):
    """Desenha um biscoito/enfeite em um quadrado transparente (lado x lado)."""
    import math
    t = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    c, u = lado / 2, lado / 100.0
    P = _PALETA_BISC
    massa, escura, glace = P["massa"] + (255,), P["massa_esc"] + (255,), P["glace"] + (255,)

    if tipo == "boneco":                                   # biscoito de gengibre
        for dx, dy, r in ((0, -27, 17),):
            d.ellipse([c - 17 * u, c - 44 * u, c + 17 * u, c - 10 * u], fill=massa, outline=escura, width=max(1, int(2 * u)))
        for (x1, y1, x2, y2) in ((-12, -4, -36, 8), (12, -4, 36, 8), (-8, 22, -20, 44), (8, 22, 20, 44)):
            d.line([c + x1 * u, c + y1 * u, c + x2 * u, c + y2 * u], fill=escura, width=int(17 * u))
            d.line([c + x1 * u, c + y1 * u, c + x2 * u, c + y2 * u], fill=massa, width=int(13 * u))
            d.ellipse([c + x2 * u - 6.5 * u, c + y2 * u - 6.5 * u, c + x2 * u + 6.5 * u, c + y2 * u + 6.5 * u], fill=massa)
        d.ellipse([c - 17 * u, c - 14 * u, c + 17 * u, c + 34 * u], fill=massa, outline=escura, width=max(1, int(2 * u)))
        d.ellipse([c - 15 * u, c - 42 * u, c + 15 * u, c - 12 * u], fill=massa)
        for ex in (-6, 6):
            d.ellipse([c + ex * u - 2.2 * u, c - 30 * u, c + ex * u + 2.2 * u, c - 25.8 * u], fill=P["choc"] + (255,))
        d.arc([c - 7 * u, c - 28 * u, c + 7 * u, c - 16 * u], 20, 160, fill=glace, width=max(1, int(2.2 * u)))
        for by in (4, 16):
            d.ellipse([c - 3 * u, c + by * u - 3 * u, c + 3 * u, c + by * u + 3 * u], fill=P["vermelho"] + (255,))
        for (x1, x2, y) in ((-34, -22, 6), (22, 34, 6)):                # glacê nos braços
            d.line([c + x1 * u, c + y * u + 3 * u, c + x2 * u, c + y * u - 3 * u], fill=glace, width=max(1, int(2.4 * u)))
    elif tipo == "redondo":                                # biscoito com glacê e granulado
        d.ellipse([c - 44 * u, c - 44 * u, c + 44 * u, c + 44 * u], fill=massa, outline=escura, width=max(1, int(2 * u)))
        d.ellipse([c - 36 * u, c - 36 * u, c + 36 * u, c + 36 * u], fill=cor_extra + (255,))
        import random
        rnd = random.Random(int(lado) + 7)
        cores = [glace, P["amarelo"] + (255,), P["menta"] + (255,), P["azul"] + (255,)]
        for _ in range(9):
            a, r = rnd.uniform(0, 6.28), rnd.uniform(4, 28)
            x, y = c + math.cos(a) * r * u, c + math.sin(a) * r * u
            l = 5 * u
            ang = rnd.uniform(0, 3.14)
            d.line([x - math.cos(ang) * l, y - math.sin(ang) * l, x + math.cos(ang) * l, y + math.sin(ang) * l],
                   fill=rnd.choice(cores), width=max(1, int(3 * u)))
    elif tipo == "gotas":                                  # cookie com gotas de chocolate
        d.ellipse([c - 44 * u, c - 44 * u, c + 44 * u, c + 44 * u], fill=(226, 170, 106, 255), outline=escura, width=max(1, int(2 * u)))
        for (x, y, r) in ((-18, -16, 7), (14, -22, 6), (22, 6, 7), (-8, 8, 6), (-26, 18, 5), (6, 28, 6), (-2, -4, 4)):
            d.ellipse([c + (x - r) * u, c + (y - r) * u, c + (x + r) * u, c + (y + r) * u], fill=P["choc"] + (255,))
    elif tipo == "estrela":
        pts = []
        for i in range(10):
            r = 46 if i % 2 == 0 else 22
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((c + math.cos(a) * r * u, c + math.sin(a) * r * u))
        d.polygon(pts, fill=massa, outline=escura)
        pts2 = [(c + (x - c) * 0.72, c + (y - c) * 0.72) for x, y in pts]
        d.polygon(pts2, fill=cor_extra + (255,))
        d.ellipse([c - 5 * u, c - 5 * u, c + 5 * u, c + 5 * u], fill=glace)
    elif tipo == "coracao":
        r = 21 * u
        d.ellipse([c - 40 * u, c - 38 * u, c - 40 * u + 2 * r + 2 * u, c - 38 * u + 2 * r + 2 * u], fill=cor_extra + (255,))
        d.ellipse([c + 40 * u - 2 * r - 2 * u, c - 38 * u, c + 40 * u, c - 38 * u + 2 * r + 2 * u], fill=cor_extra + (255,))
        d.polygon([(c - 40 * u + 2 * u, c - 17 * u), (c + 40 * u - 2 * u, c - 17 * u), (c, c + 44 * u)], fill=cor_extra + (255,))
        d.arc([c - 30 * u, c - 28 * u, c - 10 * u, c - 8 * u], 190, 270, fill=glace, width=max(1, int(3 * u)))
    elif tipo == "cortador":                               # forma de cortador (só contorno)
        pts = []
        for i in range(10):
            r = 46 if i % 2 == 0 else 24
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((c + math.cos(a) * r * u, c + math.sin(a) * r * u))
        d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=max(2, int(5 * u)), joint="curve")
    elif tipo == "granulado":
        import random
        rnd = random.Random(int(lado) + 3)
        cores = [P["amarelo"], P["menta"], P["azul"], P["roxo"], (255, 255, 255)]
        for _ in range(7):
            x, y, ang = rnd.uniform(15, 85) * u, rnd.uniform(15, 85) * u, rnd.uniform(0, 3.14)
            l = 8 * u
            d.line([x - math.cos(ang) * l, y - math.sin(ang) * l, x + math.cos(ang) * l, y + math.sin(ang) * l],
                   fill=rnd.choice(cores) + (255,), width=max(2, int(6 * u)), joint="curve")
    return t


def _fundo_biscoitos(W, H, S, HEAD, ocupados=(), seed=11):
    """Fundo rosa #FFAACC com biscoitos, estrelas, corações, granulado e gotas de glacê."""
    import math
    import random
    s = lambda v: int(round(v * S))
    base, topo = _rgb(ROSA_FUNDO), _rgb("#FFC8DF")
    img = Image.new("RGBA", (s(W), s(H)), base + (255,))
    # degradê suave: rosa #FFAACC no centro, mais claro no rodapé
    g = ImageDraw.Draw(img)
    for y in range(s(H)):
        t = max(0.0, (y / s(H) - 0.55) / 0.45)
        g.line([(0, y), (s(W), y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(base, topo)) + (255,))
    # bolinhas de poá (glacê) bem sutis
    poa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pd = ImageDraw.Draw(poa)
    for yy in range(0, H + 40, 44):
        for xx in range(-20 + (22 if (yy // 44) % 2 else 0), W + 40, 44):
            pd.ellipse([s(xx - 4), s(yy - 4), s(xx + 4), s(yy + 4)], fill=(255, 255, 255, 70))
    img.alpha_composite(poa)

    rnd = random.Random(seed)
    P = _PALETA_BISC
    tipos = [("boneco", None), ("redondo", P["menta"]), ("gotas", None), ("estrela", P["amarelo"]),
             ("coracao", P["roxo"]), ("redondo", P["azul"]), ("estrela", P["menta"]), ("coracao", P["vermelho"]),
             ("redondo", P["amarelo"]), ("boneco", None), ("cortador", None), ("granulado", None)]
    colocados = []
    tentativas = 0
    while tentativas < 4000 and len(colocados) < 40:
        tentativas += 1
        tam = rnd.choice([66, 76, 88, 98])
        x, y = rnd.uniform(0, W), rnd.uniform(HEAD + 6, H)
        m = tam * 0.28
        if any(a - m < x < c2 + m and b - m < y < d2 + m for a, b, c2, d2 in ocupados[-1:]) or \
           any(a - 4 < x < c2 + 4 and b - 4 < y < d2 + 4 for a, b, c2, d2 in ocupados):
            continue
        if all(math.hypot(x - a, y - b) > (tam + r) * 0.70 for a, b, r in colocados):
            colocados.append((x, y, tam))
    for k, (x, y, tam) in enumerate(colocados):
        tipo, cor = tipos[k % len(tipos)]
        spr = _sprite(tipo, s(tam), cor or (255, 255, 255))
        spr = spr.rotate(rnd.uniform(-35, 35), resample=Image.BICUBIC, expand=True)
        # sombrinha suave embaixo do biscoito
        sh = Image.new("RGBA", spr.size, (0, 0, 0, 0))
        sh.putalpha(spr.getchannel("A").point(lambda v: int(v * 0.22)))
        sh = sh.filter(ImageFilter.GaussianBlur(s(3)))
        pos = (s(x) - spr.width // 2, s(y) - spr.height // 2)
        img.alpha_composite(sh, (pos[0] + s(2), pos[1] + s(4)))
        img.alpha_composite(spr, pos)

    # gotas de glacê branco escorrendo logo abaixo do cabeçalho
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    x, rnd2 = -10, random.Random(5)
    gd.rectangle([0, s(HEAD - 44), s(W), s(HEAD - 14)], fill=(255, 255, 255, 255))
    while x < W + 30:
        larg = rnd2.randint(34, 64)
        fund = rnd2.randint(18, 44)
        gd.rounded_rectangle([s(x), s(HEAD - 20), s(x + larg), s(HEAD - 14 + fund)], radius=s(larg // 2), fill=(255, 255, 255, 255))
        x += larg + rnd2.randint(-4, 12)
    sg = gl.copy()
    sg.putalpha(gl.getchannel("A").point(lambda v: int(v * 0.16)))
    sg = sg.filter(ImageFilter.GaussianBlur(s(4)))
    img.alpha_composite(sg, (0, s(4)))
    img.alpha_composite(gl)
    return img


def desenhar(itens, envio=A_COMBINAR, valor_envio=None, cliente="", S=2):
    # locais (personalizados) no topo; atalhos do catálogo em segundo; a ordem manual vale dentro de cada grupo
    Li = sorted((i for i in itens if i["usar"]), key=lambda i: 0 if i.get("local") else 1)
    if envio in (A_COMBINAR, "Retirada"):
        valor_envio = None
    total_ok = bool(Li) and all(i["preco"] for i in Li) and (envio in (A_COMBINAR, "Retirada") or valor_envio is not None)

    W, P = 900, 64
    HEAD, CARD_H, GAP, FOTO = 160, 128, 16, 100
    Y0 = HEAD + 30
    y_envio = Y0 + len(Li) * (CARD_H + GAP) + 4
    y_total = y_envio + 76 + 18
    H = (y_total + 88 + 14 if total_ok else y_envio + 76) + 96

    S_ = S
    s = lambda v: int(round(v * S_))
    ocup = [(P, Y0 + n * (CARD_H + GAP), W - P, Y0 + n * (CARD_H + GAP) + CARD_H) for n in range(len(Li))]
    ocup.append((P, y_envio, W - P, y_envio + 76))
    if total_ok:
        ocup.append((P, y_total, W - P, y_total + 88))
    ocup.append((W / 2 - 290, H - 52 - 42, W / 2 + 290, H - 52 + 26))     # texto do rodapé
    img = _fundo_biscoitos(W, H, S_, HEAD, ocup)
    d = ImageDraw.Draw(img, "RGBA")
    F = lambda estilo, px: _fonte(estilo, px * S_)

    def texto(x, y, t, fonte, cor, ancora="l"):
        d.text((s(x), s(y)), t, font=fonte, fill=cor, anchor=ancora + "m")

    def sombra(x1, y1, x2, y2, raio, intensidade=34, blur=9, dy=5):
        m = s(blur * 3)
        cam = Image.new("RGBA", (s(x2 - x1) + 2 * m, s(y2 - y1) + 2 * m), (0, 0, 0, 0))
        ImageDraw.Draw(cam).rounded_rectangle([m, m + s(dy), m + s(x2 - x1), m + s(y2 - y1) + s(dy)],
                                              radius=s(raio), fill=_rgb(ROXO) + (intensidade,))
        cam = cam.filter(ImageFilter.GaussianBlur(s(blur)))
        img.alpha_composite(cam, (s(x1) - m, s(y1) - m))

    def cartao(x1, y1, x2, y2, raio=20, fundo="#FFFFFF", borda=LINHA):
        sombra(x1, y1, x2, y2, raio)
        d.rounded_rectangle([s(x1), s(y1), s(x2), s(y2)], radius=s(raio), fill=fundo, outline=borda, width=s(1.5))

    def pilula(x, y, t, fonte, fg, bg, ancora="l", pad_x=14, alt=34):
        w = d.textlength(t, font=fonte) / S_ + 2 * pad_x
        x1 = x if ancora == "l" else x - w
        d.rounded_rectangle([s(x1), s(y - alt / 2), s(x1 + w), s(y + alt / 2)], radius=s(alt / 2), fill=bg)
        texto(x1 + pad_x, y, t, fonte, fg)
        return w

    # ---- cabeçalho em gradiente, com cantos inferiores arredondados
    grad = _gradiente(s(W), s(HEAD), GRAD_A, GRAD_B)
    mascara = Image.new("L", (s(W), s(HEAD)), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, -s(40), s(W) - 1, s(HEAD) - 1], radius=s(40), fill=255)
    sombra(0, HEAD - 40, W, HEAD, 30, intensidade=60, blur=12, dy=8)
    img.paste(grad, (0, 0), mascara)
    # formas translúcidas decorativas
    deco = Image.new("RGBA", (s(W), s(HEAD)), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    dd.ellipse([s(W - 210), s(-90), s(W + 50), s(170)], fill=(255, 255, 255, 22))
    dd.ellipse([s(W - 330), s(40), s(W - 150), s(220)], fill=(255, 233, 168, 20))
    dd.ellipse([s(-60), s(100), s(150), s(260)], fill=(255, 255, 255, 14))
    deco_mask = Image.new("L", deco.size, 0)
    ImageDraw.Draw(deco_mask).rounded_rectangle([0, -s(40), s(W) - 1, s(HEAD) - 1], radius=s(40), fill=255)
    deco.putalpha(Image.composite(deco.getchannel("A"), Image.new("L", deco.size, 0), deco_mask))
    img.alpha_composite(deco, (0, 0))
    # fio dourado fino sob o título
    d.rounded_rectangle([s(P), s(98), s(P + 64), s(101)], radius=s(2), fill=AMARELO)
    texto(P, 58, "Kellen Cortadores", F("titulo", 46), "white")
    texto(P, 128, "Itens separados para você", F("corpo", 26), "#F6E8F8")
    if cliente:
        fc = F("titulo_it", 30)
        nome_c = _cortar(d, cliente, fc, s(W - 2 * P - 420))
        wc = d.textlength(nome_c, font=fc) / S_ + 52
        x1, y1 = W - P - wc, 60
        cam = Image.new("RGBA", img.size, (0, 0, 0, 0))      # pílula translúcida (mescla com o gradiente)
        ImageDraw.Draw(cam).rounded_rectangle([s(x1), s(y1 - 29), s(W - P), s(y1 + 29)], radius=s(29),
                                              fill=(255, 255, 255, 46), outline=(255, 255, 255, 150), width=s(1.5))
        img.alpha_composite(cam)
        texto(x1 + wc / 2, y1 - 1, nome_c, fc, "white", "m")

    # ---- itens
    for n, it in enumerate(Li):
        y = Y0 + n * (CARD_H + GAP)
        cartao(P, y, W - P, y + CARD_H)
        # moldura da foto
        fx, fy = P + 16, y + (CARD_H - FOTO) / 2
        d.rounded_rectangle([s(fx), s(fy), s(fx + FOTO), s(fy + FOTO)], radius=s(16), fill=CAIXA, outline=LINHA, width=s(1))
        if it["png"]:
            try:
                f = Image.open(it["png"]).convert("RGBA")
                lado = (FOTO - 14) * S_
                r = min(lado / f.width, lado / f.height)
                f = f.resize((max(1, int(f.width * r)), max(1, int(f.height * r))), Image.LANCZOS)
                img.alpha_composite(f, (s(fx) + (s(FOTO) - f.width) // 2, s(fy) + (s(FOTO) - f.height) // 2))
            except Exception:
                pass
        tx = fx + FOTO + 24
        preco = fmt_brl(it["preco"]) if it["preco"] else ""
        fp = F("titulo", 33)
        lp = d.textlength(preco, font=fp) / S_ + 24 if preco else 0
        fn = F("corpo_sb", 31)
        cy = y + CARD_H / 2
        texto(tx, cy - (16 if it["tamanho"] else 0), _cortar(d, it["nome"] or "Item", fn, s(W - P - 22 - tx - lp)), fn, TEXTO)
        if it["tamanho"]:
            pilula(tx, cy + 24, it["tamanho"], F("corpo", 22), ROXO, "#F0E4F7", alt=34)
        if preco:
            texto(W - P - 24, cy, preco, fp, ROXO, "r")

    # ---- envio
    cartao(P, y_envio, W - P, y_envio + 76)
    if envio == "Retirada":
        txt_envio = "Retirada (sem envio)"
    elif envio == A_COMBINAR:
        txt_envio = "Envio: à combinar"
    else:
        txt_envio = "Envio: " + envio
    texto(P + 26, y_envio + 38, txt_envio, F("corpo_sb", 28), TEXTO)
    if valor_envio:
        texto(W - P - 26, y_envio + 38, fmt_brl(valor_envio), F("titulo", 30), ROXO, "r")

    # ---- total em gradiente
    if total_ok:
        soma = sum(round(i["preco"] * 100) for i in Li) + round((valor_envio or 0) * 100)
        x1, y1, x2, y2 = P, y_total, W - P, y_total + 88
        sombra(x1, y1, x2, y2, 24, intensidade=70, blur=10, dy=6)
        g = _gradiente(s(x2 - x1), s(y2 - y1), GRAD_A, GRAD_B)
        m = Image.new("L", g.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, g.width - 1, g.height - 1], radius=s(24), fill=255)
        img.paste(g, (s(x1), s(y1)), m)
        rotulo = "Total (sem envio)" if envio == A_COMBINAR else ("Total" if envio == "Retirada" else "Total com envio")
        texto(x1 + 30, y1 + 44, rotulo, F("titulo", 32), "white")
        texto(x2 - 30, y1 + 44, fmt_brl(soma / 100), F("titulo", 40), AMARELO, "r")

    # ---- rodapé
    fy = H - 52
    d.line([(s(W / 2 - 150), s(fy - 30)), (s(W / 2 + 150), s(fy - 30))], fill=LINHA, width=s(2))
    d.ellipse([s(W / 2 - 5), s(fy - 35), s(W / 2 + 5), s(fy - 25)], fill=_rgb(GRAD_B) + (255,))
    texto(W / 2, fy, "Se estiver tudo certo, me avise para seguirmos!", F("titulo_it", 25), CINZA, "m")
    return img.convert("RGB")


def salvar(img, pasta_cliente):
    caminho = os.path.join(pasta_cliente, "Resumo - " + os.path.basename(pasta_cliente) + ".png")
    img.save(caminho)
    return caminho


def copiar_para_area_de_transferencia(caminho):
    if os.name != "nt":
        return False
    ps = ("Add-Type -AssemblyName System.Windows.Forms;Add-Type -AssemblyName System.Drawing;"
          f"[Windows.Forms.Clipboard]::SetImage([System.Drawing.Image]::FromFile('{caminho}'))")
    r = subprocess.run(["powershell", "-STA", "-NoProfile", "-Command", ps], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.returncode == 0


# ---------------------------------------------------------------- janela
FONTE, FONTE_TITULO = "Segoe UI", "Georgia"    # texto legível + títulos elegantes


def _mistura(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def abrir_janela(pasta_inicial=None):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    raiz = tk.Tk()
    raiz.title("Resumo da cliente - Kellen Cortadores")
    raiz.geometry("780x760")
    raiz.minsize(660, 540)
    raiz.configure(bg=FUNDO)
    estado = {"pasta": None, "itens": [], "linhas": [], "envio": A_COMBINAR}

    # ---- estilos
    st = ttk.Style(raiz)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    st.configure("Cartao.TCheckbutton", background=BRANCO)
    st.map("Cartao.TCheckbutton", background=[("active", BRANCO)],
           indicatorcolor=[("selected", ROXO), ("!selected", BRANCO)])
    st.configure("Cartao.TEntry", fieldbackground=BRANCO, foreground=TEXTO, bordercolor=LINHA,
                 lightcolor=LINHA, darkcolor=LINHA, padding=4)
    st.map("Cartao.TEntry", bordercolor=[("focus", ROXO)], lightcolor=[("focus", ROXO)],
           darkcolor=[("focus", ROXO)])
    st.configure("Elegante.Vertical.TScrollbar", troughcolor=BRANCO, background=LINHA, bordercolor=BRANCO,
                 lightcolor=LINHA, darkcolor=LINHA, arrowcolor=ROXO, relief="flat")

    # ---- cartão de cantos arredondados
    class Cartao(tk.Canvas):
        def __init__(self, pai, raio=14, pad=12, **kw):
            super().__init__(pai, bg=FUNDO, highlightthickness=0, bd=0, **kw)
            self.raio, self.pad = raio, pad
            self.interno = tk.Frame(self, bg=BRANCO)
            self._j = self.create_window(pad, pad, window=self.interno, anchor="nw")
            self.bind("<Configure>", self._redesenhar)

        def _redesenhar(self, ev):
            w, h, r = ev.width - 2, ev.height - 2, self.raio
            x1, y1 = 2, 2
            pts = [x1 + r, y1, x1 + r, y1, w - r, y1, w - r, y1, w, y1, w, y1 + r, w, y1 + r, w, h - r, w, h - r,
                   w, h, w - r, h, w - r, h, x1 + r, h, x1 + r, h, x1, h, x1, h - r, x1, h - r, x1, y1 + r,
                   x1, y1 + r, x1, y1]
            self.delete("fundo")
            self.create_polygon(pts, smooth=True, fill=BRANCO, outline=LINHA, width=1.5, tags="fundo")
            self.tag_lower("fundo")
            self.itemconfigure(self._j, width=max(1, ev.width - 2 * self.pad), height=max(1, ev.height - 2 * self.pad))

    # ---- cabeçalho com gradiente
    ALT_CAB = 96
    cab = tk.Canvas(raiz, height=ALT_CAB, highlightthickness=0, bd=0)
    cab.pack(fill="x")
    cab.create_text(30, 36, text="Kellen Cortadores", anchor="w", fill="white", font=(FONTE_TITULO, 22, "bold"))
    cab.create_text(32, 70, text="Resumo da cliente  ·  itens separados", anchor="w", fill="#EBD9F0",
                    font=(FONTE, 11))
    t_cliente = cab.create_text(0, 70, text="Nenhuma cliente selecionada", anchor="e", fill="white",
                                font=(FONTE_TITULO, 15, "italic"))
    btn_escolher = tk.Button(cab, text="Escolher cliente…", command=lambda: escolher(), bd=0, relief="flat",
                             bg=BRANCO, fg=ROXO, activebackground="#F3E8F8", activeforeground=ROXO,
                             font=(FONTE, 10, "bold"), padx=14, pady=4, cursor="hand2")
    j_btn = cab.create_window(0, 32, window=btn_escolher, anchor="e")

    def redesenhar_cab(_=None):
        w = max(cab.winfo_width(), 2)
        cab.delete("grad")
        for x in range(0, w, 4):
            cab.create_rectangle(x, 0, x + 4, ALT_CAB, fill=_mistura(GRAD_A, GRAD_B, x / (w - 1)),
                                 outline="", tags="grad")
        cab.tag_lower("grad")
        cab.coords(t_cliente, w - 28, 70)
        cab.coords(j_btn, w - 28, 32)

    cab.bind("<Configure>", redesenhar_cab)
    tk.Frame(raiz, bg=AMARELO, height=3).pack(fill="x")

    # ---- lista de itens (cartão com rolagem)
    corpo = tk.Frame(raiz, bg=FUNDO)
    corpo.pack(fill="both", expand=True, padx=18, pady=(14, 0))
    card_lista = Cartao(corpo)
    card_lista.pack(fill="both", expand=True)
    sc = tk.Canvas(card_lista.interno, bg=BRANCO, highlightthickness=0, bd=0)
    barra = ttk.Scrollbar(card_lista.interno, orient="vertical", command=sc.yview,
                          style="Elegante.Vertical.TScrollbar")
    sc.configure(yscrollcommand=barra.set)
    barra.pack(side="right", fill="y")
    sc.pack(side="left", fill="both", expand=True)
    lista = tk.Frame(sc, bg=BRANCO)
    j_lista = sc.create_window(0, 0, window=lista, anchor="nw")
    lista.bind("<Configure>", lambda e: sc.configure(scrollregion=sc.bbox("all")))
    sc.bind("<Configure>", lambda e: sc.itemconfigure(j_lista, width=e.width))

    def rolar(e):
        if lista.winfo_reqheight() > sc.winfo_height():
            sc.yview_scroll(int(-e.delta / 120), "units")

    raiz.bind_all("<MouseWheel>", rolar)

    # ---- rodapé: envio + botões
    rodape = tk.Frame(raiz, bg=FUNDO)
    rodape.pack(fill="x", padx=18, pady=14)
    card_envio = Cartao(rodape, height=84)
    card_envio.pack(fill="x")
    ci = card_envio.interno
    ci.columnconfigure(0, weight=1)
    v_envio = tk.StringVar(value="À combinar")
    v_valor = tk.StringVar()
    tk.Label(ci, text="ENVIO", font=(FONTE, 8, "bold"), fg=CINZA, bg=BRANCO).grid(row=0, column=0, sticky="w")
    tk.Label(ci, textvariable=v_envio, font=(FONTE, 12, "bold"), fg=TEXTO, bg=BRANCO).grid(row=1, column=0, sticky="w")
    tk.Label(ci, text="VALOR DO ENVIO", font=(FONTE, 8, "bold"), fg=CINZA, bg=BRANCO).grid(
        row=0, column=1, sticky="w", padx=(12, 0))
    fv = tk.Frame(ci, bg=BRANCO)
    fv.grid(row=1, column=1, sticky="w", padx=(12, 0))
    tk.Label(fv, text="R$", font=(FONTE, 11), fg=CINZA, bg=BRANCO).pack(side="left", padx=(0, 6))
    ttk.Entry(fv, textvariable=v_valor, width=10, style="Cartao.TEntry", justify="right").pack(side="left")

    barra_bt = tk.Frame(rodape, bg=FUNDO)
    barra_bt.pack(fill="x", pady=(12, 0))
    b_gerar = tk.Button(barra_bt, text="Gerar imagem", command=lambda: gerar(False), bd=0, relief="flat",
                        bg=ROXO, fg="white", activebackground="#58244B", activeforeground="white",
                        font=(FONTE, 11, "bold"), padx=20, pady=8, cursor="hand2")
    b_copiar = tk.Button(barra_bt, text="Gerar e copiar", command=lambda: gerar(True), relief="flat", bd=0,
                         bg=BRANCO, fg=ROXO, activebackground="#F3E8F8", activeforeground=ROXO,
                         highlightthickness=1, highlightbackground=ROXO, highlightcolor=ROXO,
                         font=(FONTE, 11, "bold"), padx=20, pady=8, cursor="hand2")
    b_gerar.pack(side="right")
    b_copiar.pack(side="right", padx=(0, 10))
    status = tk.Label(barra_bt, text="", bg=FUNDO, fg=CINZA, font=(FONTE, 9), anchor="w", justify="left",
                      wraplength=420)
    status.pack(side="left", fill="x", expand=True)

    # ---- lógica
    def desenhar_lista():
        for w in lista.winfo_children():
            w.destroy()
        estado["linhas"] = []
        for n, it in enumerate(estado["itens"]):
            fr = tk.Frame(lista, bg=BRANCO)
            fr.pack(fill="x", padx=10, pady=(6 if n == 0 else 0, 0))
            linha = tk.Frame(fr, bg=BRANCO)
            linha.pack(fill="x", pady=7)
            usar = tk.BooleanVar(value=it["usar"])
            preco = tk.StringVar(value=("%.2f" % it["preco"]).replace(".", ",") if it["preco"] else "")
            ttk.Entry(linha, textvariable=preco, width=9, style="Cartao.TEntry", justify="right").pack(
                side="right", padx=(6, 4))
            tk.Label(linha, text="R$", font=(FONTE, 10), fg=CINZA, bg=BRANCO).pack(side="right")
            ttk.Checkbutton(linha, variable=usar, style="Cartao.TCheckbutton").pack(side="left")
            for simb, d in (("▲", -1), ("▼", 1)):
                tk.Button(linha, text=simb, command=lambda n=n, d=d: mover(n, d), bd=0, relief="flat", bg=CAIXA,
                          fg=ROXO, activebackground=LINHA, activeforeground=ROXO, font=(FONTE, 8), width=2,
                          cursor="hand2").pack(side="left", padx=(0, 2))
            tk.Label(linha, text=it["nome"], font=(FONTE, 11, "bold"), fg=TEXTO, bg=BRANCO).pack(
                side="left", padx=(8, 0))
            if it["tamanho"]:
                tk.Label(linha, text=it["tamanho"], font=(FONTE, 10), fg=CINZA, bg=BRANCO).pack(
                    side="left", padx=(6, 0))
            txt, bgc, fgc = (("PERSONALIZADO", "#F0E4F7", ROXO) if it.get("local")
                             else ("CATÁLOGO", "#EFEFF3", CINZA))
            tk.Label(linha, text=txt, font=(FONTE, 7, "bold"), fg=fgc, bg=bgc, padx=6, pady=1).pack(
                side="left", padx=(10, 0))
            if not it["png"]:
                tk.Label(linha, text="sem foto", font=(FONTE, 9, "italic"), fg="#B45309", bg=BRANCO).pack(
                    side="left", padx=(8, 0))
            tk.Frame(fr, bg=LINHA, height=1).pack(fill="x")
            estado["linhas"].append((usar, preco))
        sc.yview_moveto(0)

    def ler_tela():
        for it, (usar, preco) in zip(estado["itens"], estado["linhas"]):
            it["usar"] = usar.get()
            p = parse_preco("R$" + preco.get().strip()) if preco.get().strip() else None
            it["preco"] = p

    def mover(n, d):
        ler_tela()
        m = n + d
        its = estado["itens"]
        # locais ficam sempre acima dos atalhos: só reordena dentro do próprio grupo
        if 0 <= m < len(its) and bool(its[n].get("local")) == bool(its[m].get("local")):
            estado["itens"][n], estado["itens"][m] = estado["itens"][m], estado["itens"][n]
            desenhar_lista()

    def carregar(pasta):
        estado["pasta"] = pasta
        nome = os.path.basename(pasta)
        cab.itemconfigure(t_cliente, text=nome if len(nome) <= 30 else nome[:29] + "…")
        try:
            estado["itens"], estado["envio"], valor = coletar_itens(pasta)
        except OSError as e:
            messagebox.showerror("Erro", str(e))
            return
        v_envio.set("À combinar (sem pasta de envio)" if estado["envio"] == A_COMBINAR else estado["envio"])
        v_valor.set(("%.2f" % valor).replace(".", ",") if valor else "")
        desenhar_lista()
        loc = sum(1 for i in estado["itens"] if i["local"])
        status.config(text="%d item(ns): %d personalizado(s) e %d do catálogo." % (
            len(estado["itens"]), loc, len(estado["itens"]) - loc))

    def escolher():
        p = filedialog.askdirectory(initialdir=RAIZ_CLIENTES if os.path.isdir(RAIZ_CLIENTES) else None,
                                    title="Pasta da cliente")
        if p:
            carregar(os.path.normpath(p))

    def gerar(copiar):
        if not estado["pasta"]:
            return
        ler_tela()
        if not any(i["usar"] for i in estado["itens"]):
            messagebox.showinfo("Resumo", "Marque ao menos um item.")
            return
        faltam = [i for i in estado["itens"] if i["usar"] and not i["preco"]]
        if faltam and not messagebox.askyesno("Sem valor", "Itens sem valor (o total não será mostrado):\n\n" +
                                              "\n".join("- " + i["nome"] for i in faltam) + "\n\nContinuar?"):
            return
        vv = parse_preco("R$" + v_valor.get().strip()) if v_valor.get().strip() else None
        img = desenhar(estado["itens"], estado["envio"], vv, os.path.basename(estado["pasta"]))
        caminho = salvar(img, estado["pasta"])
        if copiar and copiar_para_area_de_transferencia(caminho):
            status.config(text="✔ Imagem copiada. Cole na conversa (Ctrl+V). Salva em: " + caminho)
        else:
            status.config(text="✔ Imagem salva em: " + caminho)
            if os.name == "nt":
                subprocess.Popen(["explorer", "/select,", caminho])

    if pasta_inicial and os.path.isdir(pasta_inicial):
        carregar(os.path.normpath(pasta_inicial))
    else:
        raiz.after(200, escolher)
    raiz.mainloop()


if __name__ == "__main__":
    abrir_janela(sys.argv[1] if len(sys.argv) > 1 else None)
