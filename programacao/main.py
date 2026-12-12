
import flet as ft
import json
import os
import hashlib
import secrets
from datetime import datetime

# ARQUIVOS
ARQ_PRODUTOS = "produtos.json"
ARQ_USUARIOS = "usuarios.json"
ARQ_PEDIDOS = "pedidos.json"

# PRODUTOS INICIAIS
PRODUTOS_INICIAIS = [
    {"id": 1, "nome": "Camiseta Básica", "categoria": "Camisetas",
     "preco": 49.90, "descricao": "Camiseta de algodão confortável."},
    {"id": 2, "nome": "Calça Jeans", "categoria": "Calças",
     "preco": 119.90, "descricao": "Calça jeans moderna."},
    {"id": 3, "nome": "Moletom Premium", "categoria": "Moletons",
     "preco": 139.90, "descricao": "Moletom confortável e estiloso."},
    {"id": 4, "nome": "Vestido Casual", "categoria": "Vestidos",
     "preco": 89.90, "descricao": "Vestido ideal para o dia a dia."}
]


# ARMAZENAMENTO JSON
def carregar(arquivo, padrao):
    if not os.path.exists(arquivo):
        salvar(arquivo, padrao)
        return padrao.copy()

    try:
        with open(arquivo, "r", encoding="utf-8") as f:
            dados = json.load(f)
            return dados if isinstance(dados, list) else padrao.copy()
    except (json.JSONDecodeError, OSError):
        return padrao.copy()


def salvar(arquivo, dados):
    with open(arquivo, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=4, ensure_ascii=False)


# SEGURANÇA DAS SENHAS
def gerar_hash(senha, salt=None):
    salt = salt or secrets.token_hex(16)
    resultado = hashlib.pbkdf2_hmac(
        "sha256", senha.encode("utf-8"),
        salt.encode("utf-8"), 200000
    )
    return salt, resultado.hex()


def verificar_senha(senha, usuario):
    _, resultado = gerar_hash(senha, usuario["salt"])
    return secrets.compare_digest(resultado, usuario["senha_hash"])


# GERAR QR CODE FICTÍCIO

def gerar_qrcode(texto):
    tamanho = 21

    def padrao_finder(x, y, inicio_x, inicio_y):
        if inicio_x <= x < inicio_x + 7 and inicio_y <= y < inicio_y + 7:
            px = x - inicio_x
            py = y - inicio_y

            return (
                px in (0, 6)
                or py in (0, 6)
                or (2 <= px <= 4 and 2 <= py <= 4)
            )

        return None

    linhas = []

    for y in range(tamanho):
        celulas = []

        for x in range(tamanho):
            valor = padrao_finder(x, y, 0, 0)

            if valor is None:
                valor = padrao_finder(x, y, 14, 0)

            if valor is None:
                valor = padrao_finder(x, y, 0, 14)

            if valor is None:
                dado = hashlib.sha256(
                    f"{texto}-{x}-{y}".encode()
                ).digest()

                valor = dado[0] % 2 == 0

            celulas.append(
                ft.Container(
                    width=7,
                    height=7,
                    bgcolor="#111111" if valor else "#FFFFFF"
                )
            )

        linhas.append(
            ft.Row(controls=celulas, spacing=0)
        )

    return ft.Container(
        bgcolor="#FFFFFF",
        padding=10,
        content=ft.Column(
            controls=linhas,
            spacing=0
        )
    )

# APLICATIVO
def main(page: ft.Page):

    page.title = "GUSTAVO IMPORTS"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#F5F5F5"
    page.padding = 20
    page.window.full_screen = False
    page.window.maximized = True
    page.window.minimizable = True
    page.window.maximizable = True
    page.window.closable = True

    produtos = carregar(ARQ_PRODUTOS, PRODUTOS_INICIAIS)
    usuarios = carregar(ARQ_USUARIOS, [])
    pedidos = carregar(ARQ_PEDIDOS, [])

    carrinho = {}
    usuario = None
    tela = "inicio"
    mensagem = ""
    checkout_pendente = False
    pedido_atual = None
    imagem_pix = None

    # CAMPOS
    campo_nome = ft.TextField(label="Nome completo")
    campo_email = ft.TextField(label="E-mail")
    campo_senha = ft.TextField(
        label="Senha", password=True, can_reveal_password=True
    )
    login_email = ft.TextField(label="E-mail")
    login_senha = ft.TextField(
        label="Senha", password=True, can_reveal_password=True
    )
    pesquisa = ft.TextField(
        label="Pesquisar roupas",
        prefix_icon=ft.Icons.SEARCH,
        expand=True
    )

    # NAVEGAÇÃO
    def navegar(destino, aviso=""):
        nonlocal tela, mensagem
        tela = destino
        mensagem = aviso
        atualizar()

    # CARRINHO
    def quantidade():
        return sum(carrinho.values())

    def total():
        return sum(
            p["preco"] * carrinho.get(str(p["id"]), 0)
            for p in produtos
        )

    def adicionar(produto):
        chave = str(produto["id"])
        carrinho[chave] = carrinho.get(chave, 0) + 1
        navegar(tela, "Produto adicionado ao carrinho!")

    def remover(identificador):
        chave = str(identificador)
        if chave in carrinho:
            carrinho[chave] -= 1
            if carrinho[chave] <= 0:
                del carrinho[chave]
        atualizar()

    # CADASTRO DE CONTA
    def criar_conta(e):
        nonlocal usuario, checkout_pendente

        nome = (campo_nome.value or "").strip()
        email = (campo_email.value or "").strip().lower()
        senha = campo_senha.value or ""

        if not nome or not email or not senha:
            navegar("cadastro", "Preencha todos os campos!")
            return

        if "@" not in email or "." not in email.split("@")[-1]:
            navegar("cadastro", "Digite um e-mail válido!")
            return

        if len(senha) < 6:
            navegar("cadastro", "A senha deve ter pelo menos 6 caracteres!")
            return

        if any(u["email"] == email for u in usuarios):
            navegar("cadastro", "Este e-mail já está cadastrado!")
            return

        salt, senha_hash = gerar_hash(senha)

        usuario = {
            "nome": nome,
            "email": email,
            "salt": salt,
            "senha_hash": senha_hash
        }

        usuarios.append(usuario)
        salvar(ARQ_USUARIOS, usuarios)

        campo_nome.value = ""
        campo_email.value = ""
        campo_senha.value = ""

        destino = "pagamento" if checkout_pendente else "inicio"
        checkout_pendente = False

        navegar(destino, "Conta criada com sucesso!")

    # LOGIN
    def entrar(e):
        nonlocal usuario, checkout_pendente

        email = (login_email.value or "").strip().lower()
        senha = login_senha.value or ""

        encontrado = next(
            (u for u in usuarios if u.get("email") == email), None
        )

        if not encontrado:
            navegar("autenticacao", "E-mail ou senha incorretos!")
            return

        try:
            valido = verificar_senha(senha, encontrado)
        except (KeyError, TypeError):
            valido = False

        if not valido:
            navegar("autenticacao", "E-mail ou senha incorretos!")
            return

        usuario = encontrado
        login_email.value = ""
        login_senha.value = ""

        destino = "pagamento" if checkout_pendente else "inicio"
        checkout_pendente = False

        navegar(destino, f"Bem-vindo(a), {usuario['nome']}!")

    # SAIR
    def sair(e):
        nonlocal usuario, checkout_pendente
        usuario = None
        checkout_pendente = False
        navegar("inicio", "Você saiu da sua conta.")

    # FINALIZAR COMPRA
    def finalizar(e):
        nonlocal checkout_pendente

        if not carrinho:
            navegar("carrinho", "Seu carrinho está vazio!")
        elif usuario is None:
            checkout_pendente = True
            navegar("autenticacao", "Entre ou crie uma conta para continuar.")
        else:
            navegar("pagamento")

    # PREPARAR PEDIDO
    def preparar_pedido(metodo):
        itens = []

        for p in produtos:
            qtd = carrinho.get(str(p["id"]), 0)
            if qtd:
                itens.append({
                    "produto": p["nome"],
                    "quantidade": qtd,
                    "preco": p["preco"],
                    "subtotal": round(p["preco"] * qtd, 2)
                })

        numero = max(
            (p.get("numero", 0) for p in pedidos), default=0
        ) + 1

        return {
            "numero": numero,
            "cliente": usuario["nome"],
            "email": usuario["email"],
            "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "itens": itens,
            "total": round(total(), 2),
            "pagamento": metodo,
            "status": "Pagamento simulado"
        }

    # ESCOLHER PAGAMENTO
    def escolher_pagamento(metodo):
        nonlocal pedido_atual, imagem_pix

        if usuario is None:
            navegar("autenticacao", "Faça login para continuar!")
            return

        if not carrinho:
            navegar("carrinho", "Seu carrinho está vazio!")
            return

        pedido_atual = preparar_pedido(metodo)

        if metodo == "PIX":
            codigo = (
                f"STYLE-STORE-DEMO-NAO-PAGAVEL-"
                f"PEDIDO-{pedido_atual['numero']}-"
                f"VALOR-{pedido_atual['total']:.2f}"
            )
            imagem_pix = gerar_qrcode(codigo)
            navegar("pix")
        else:
            navegar("confirmar")

    # CONFIRMAR PEDIDO
    def confirmar_pedido(e):
        nonlocal pedido_atual, imagem_pix

        if usuario is None:
            navegar("autenticacao", "Faça login para continuar!")
            return

        if pedido_atual is None:
            navegar("pagamento", "Selecione uma forma de pagamento.")
            return

        numero = pedido_atual["numero"]
        pedidos.append(pedido_atual)
        salvar(ARQ_PEDIDOS, pedidos)

        pedido_atual = None
        imagem_pix = None
        carrinho.clear()

        navegar("sucesso", f"Pedido Nº {numero} registrado com sucesso!")

    # CABEÇALHO
    def cabecalho():
        botoes = [
            ft.TextButton(
                content="Início",
                icon=ft.Icons.HOME,
                on_click=lambda e: navegar("inicio")
            ),
            ft.TextButton(
                content=f"Carrinho ({quantidade()})",
                icon=ft.Icons.SHOPPING_CART,
                on_click=lambda e: navegar("carrinho")
            )
        ]

        if usuario:
            botoes.extend([
                ft.Text(
                    f"Olá, {usuario['nome']}",
                    color=ft.Colors.WHITE
                ),
                ft.TextButton(content="Sair", on_click=sair)
            ])
        else:
            botoes.append(
                ft.TextButton(
                    content="Entrar",
                    on_click=lambda e: navegar("autenticacao")
                )
            )

        return ft.Container(
            bgcolor="#172554",
            padding=15,
            border_radius=12,
            content=ft.Column([
                ft.Row(botoes, wrap=True),
                ft.Text(
                    "GUSTAVO IMPORTS | ESTILO EM PRIMEIRO LUGAR",
                    color="#CBD5E1"
                )
            ])
        )

    # CARTÃO DE PRODUTO
    def cartao_produto(p):
        return ft.Container(
            col={"xs": 12, "sm": 6, "md": 4, "lg": 3},
            content=ft.Card(
                content=ft.Container(
                    padding=15,
                    content=ft.Column([
                        ft.Container(
                            height=110,
                            bgcolor="#DBEAFE",
                            border_radius=10,
                            alignment=ft.Alignment.CENTER,
                            content=ft.Icon(
                                ft.Icons.CHECKROOM,
                                size=60,
                                color="#2563EB"
                            )
                        ),
                        ft.Text(
                            p["nome"],
                            size=18,
                            weight=ft.FontWeight.BOLD
                        ),
                        ft.Text(p["categoria"], color="#64748B"),
                        ft.Text(p["descricao"], max_lines=2),
                        ft.Text(
                            f"R$ {p['preco']:.2f}",
                            size=21,
                            weight=ft.FontWeight.BOLD,
                            color="#15803D"
                        ),
                        ft.Button(
                            content="Adicionar ao carrinho",
                            icon=ft.Icons.ADD_SHOPPING_CART,
                            on_click=lambda e, produto=p: adicionar(produto)
                        )
                    ])
                )
            )
        )

    # CARTÃO DE PAGAMENTO
    def cartao_pagamento(titulo, descricao, icone, metodo, cor):
        return ft.Container(
            width=220,
            padding=15,
            border_radius=12,
            bgcolor=ft.Colors.WHITE,
            border=ft.Border.all(1, "#D1D5DB"),
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=12,
                controls=[
                    ft.Icon(icone, size=42, color=cor),
                    ft.Text(
                        titulo,
                        size=19,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER
                    ),
                    ft.Text(
                        descricao,
                        size=13,
                        text_align=ft.TextAlign.CENTER,
                        color="#64748B"
                    ),
                    ft.Button(
                        content="Selecionar",
                        on_click=lambda e: escolher_pagamento(metodo),
                        width=180
                    )
                ]
            )
        )

    # ATUALIZAR INTERFACE
    def atualizar():
        page.controls.clear()
        conteudo = [cabecalho()]

        if mensagem:
            conteudo.append(
                ft.Text(
                    mensagem,
                    color="#15803D",
                    weight=ft.FontWeight.BOLD
                )
            )

        # INÍCIO
        if tela == "inicio":
            termo = (pesquisa.value or "").lower()

            encontrados = [
                p for p in produtos
                if termo in p["nome"].lower()
                or termo in p["categoria"].lower()
            ]

            conteudo.extend([
                ft.Text(
                    "GUSTAVO IMPORTS!",
                    size=27,
                    weight=ft.FontWeight.BOLD
                ),
                ft.Text(
                    "Encontre as melhores roupas para seu estilo.",
                    color="#64748B"
                ),
                ft.Text(
                    "Nossos produtos",
                    size=22,
                    weight=ft.FontWeight.BOLD
                ),
                pesquisa,
                ft.Button(
                    content="Pesquisar",
                    icon=ft.Icons.SEARCH,
                    on_click=lambda e: atualizar()
                )
            ])

            if encontrados:
                conteudo.append(
                    ft.ResponsiveRow(
                        controls=[cartao_produto(p) for p in encontrados],
                        spacing=12,
                        run_spacing=12
                    )
                )
            else:
                conteudo.append(ft.Text("Nenhum produto encontrado."))

        # CARRINHO
        elif tela == "carrinho":
            conteudo.extend([
                ft.Text("Meu carrinho", size=25, weight=ft.FontWeight.BOLD),
                ft.Divider()
            ])

            for p in produtos:
                qtd = carrinho.get(str(p["id"]), 0)

                if qtd:
                    conteudo.append(
                        ft.Card(
                            content=ft.Container(
                                padding=12,
                                content=ft.Row([
                                    ft.Column(
                                        expand=True,
                                        controls=[
                                            ft.Text(p["nome"], weight=ft.FontWeight.BOLD),
                                            ft.Text(f"Quantidade: {qtd}"),
                                            ft.Text(
                                                f"Subtotal: R$ {p['preco'] * qtd:.2f}"
                                            )
                                        ]
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.REMOVE_CIRCLE,
                                        on_click=lambda e, i=p["id"]: remover(i)
                                    )
                                ])
                            )
                        )
                    )

            if not carrinho:
                conteudo.append(ft.Text("Seu carrinho está vazio."))

            conteudo.extend([
                ft.Divider(),
                ft.Text(
                    f"TOTAL: R$ {total():.2f}",
                    size=24,
                    weight=ft.FontWeight.BOLD,
                    color="#15803D"
                ),
                ft.Button(
                    content="Finalizar pedido",
                    icon=ft.Icons.CHECK_CIRCLE,
                    on_click=finalizar
                ),
                ft.TextButton(
                    content="Continuar comprando",
                    on_click=lambda e: navegar("inicio")
                )
            ])

        # LOGIN
        elif tela == "autenticacao":
            conteudo.extend([
                ft.Text("Acessar minha conta", size=25, weight=ft.FontWeight.BOLD),
                login_email,
                login_senha,
                ft.Button(content="Entrar", icon=ft.Icons.LOGIN, on_click=entrar),
                ft.Divider(),
                ft.Text("Ainda não possui uma conta?"),
                ft.Button(
                    content="Criar conta",
                    icon=ft.Icons.PERSON_ADD,
                    on_click=lambda e: navegar("cadastro")
                ),
                ft.TextButton(
                    content="Voltar à loja",
                    on_click=lambda e: navegar("inicio")
                )
            ])

        # CADASTRO
        elif tela == "cadastro":
            conteudo.extend([
                ft.Text("Criar minha conta", size=25, weight=ft.FontWeight.BOLD),
                campo_nome,
                campo_email,
                campo_senha,
                ft.Button(
                    content="Cadastrar conta",
                    icon=ft.Icons.PERSON_ADD,
                    on_click=criar_conta
                ),
                ft.TextButton(
                    content="Já tenho uma conta",
                    on_click=lambda e: navegar("autenticacao")
                ),
                ft.TextButton(
                    content="Voltar à loja",
                    on_click=lambda e: navegar("inicio")
                )
            ])

        # PAGAMENTO
        elif tela == "pagamento":
            conteudo.extend([
                ft.Text("Finalizar pedido", size=25, weight=ft.FontWeight.BOLD),
                ft.Text(f"Cliente: {usuario['nome']}"),
                ft.Text(
                    f"Total: R$ {total():.2f}",
                    size=23,
                    weight=ft.FontWeight.BOLD,
                    color="#15803D"
                ),
                ft.Divider(),
                ft.Text(
                    "Escolha a forma de pagamento",
                    size=20,
                    weight=ft.FontWeight.BOLD,
                    text_align=ft.TextAlign.CENTER
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    wrap=True,
                    spacing=15,
                    run_spacing=15,
                    controls=[
                        cartao_pagamento(
                            "PIX",
                            "QR Code fictício para demonstração.",
                            ft.Icons.QR_CODE,
                            "PIX",
                            "#15803D"
                        ),
                        cartao_pagamento(
                            "Cartão",
                            "Pagamento simulado.",
                            ft.Icons.CREDIT_CARD,
                            "Cartão",
                            "#2563EB"
                        ),
                        cartao_pagamento(
                            "Dinheiro",
                            "Pagamento na entrega.",
                            ft.Icons.PAYMENTS,
                            "Dinheiro",
                            "#15803D"
                        )
                    ]
                ),
                ft.Text(
                    "Os pagamentos são apenas simulações.",
                    color="#64748B",
                    text_align=ft.TextAlign.CENTER
                ),
                ft.TextButton(
                    content="Voltar ao carrinho",
                    on_click=lambda e: navegar("carrinho")
                )
            ])

        # PIX
        elif tela == "pix":
            conteudo.extend([
                ft.Text("Pagamento via PIX", size=25, weight=ft.FontWeight.BOLD),
                ft.Text(
                    f"Valor: R$ {pedido_atual['total']:.2f}",
                    size=22,
                    weight=ft.FontWeight.BOLD
                ),
                ft.Container(
                alignment=ft.Alignment.CENTER,
                content=imagem_pix
                ),
                
                ft.Button(
                    content="Simular pagamento realizado",
                    icon=ft.Icons.CHECK_CIRCLE,
                    on_click=confirmar_pedido
                ),
                ft.TextButton(
                    content="Voltar",
                    on_click=lambda e: navegar("pagamento")
                )
            ])

        # CARTÃO OU DINHEIRO
        elif tela == "confirmar":
            conteudo.extend([
                ft.Text("Confirmar pedido", size=25, weight=ft.FontWeight.BOLD),
                ft.Text(f"Pagamento: {pedido_atual['pagamento']}"),
                ft.Text(
                    f"Total: R$ {pedido_atual['total']:.2f}",
                    size=23,
                    weight=ft.FontWeight.BOLD,
                    color="#15803D"
                ),
                ft.Text("Nenhuma cobrança real será realizada."),
                ft.Button(
                    content="Confirmar pedido",
                    icon=ft.Icons.CHECK_CIRCLE,
                    on_click=confirmar_pedido
                ),
                ft.TextButton(
                    content="Voltar",
                    on_click=lambda e: navegar("pagamento")
                )
            ])

        # SUCESSO
        elif tela == "sucesso":
            conteudo.extend([
                ft.Icon(ft.Icons.CHECK_CIRCLE, size=85, color="#15803D"),
                ft.Text(
                    "Pedido realizado com sucesso!",
                    size=25,
                    weight=ft.FontWeight.BOLD
                ),
                ft.Text(mensagem),
                ft.Button(
                    content="Voltar para a loja",
                    icon=ft.Icons.HOME,
                    on_click=lambda e: navegar("inicio")
                )
            ])

        page.add(
            ft.Column(
                expand=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=15,
                controls=conteudo
            )
        )
        page.update()

    atualizar()


if __name__ == "__main__":
    ft.run(main)