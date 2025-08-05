#!/usr/bin/env python3
"""
API EXCIA Simplificada - Versão 5.1 (Com JSON formatado)
Este script está preparado para ser implantado em serviços de nuvem como o Render.
"""

import os
import requests
import json
from flask import Flask, request, jsonify
from flask_cors import CORS

# Configuração da aplicação Flask
app = Flask(__name__)

# --- INÍCIO DA CORREÇÃO ---
# Estas duas linhas garantem que a saída JSON seja formatada e legível.
app.config['JSON_SORT_KEYS'] = False
app.config['JSONIFY_PRETTYPRINT_REGULAR'] = True
# --- FIM DA CORREÇÃO ---

# Para maior segurança no Render, considere mover a SECRET_KEY e o EXCIA_TOKEN
# para "Environment Variables" (Variáveis de Ambiente) no painel do Render.
app.config['SECRET_KEY'] = 'asdf#FGSgvasgf$5$WGT'
CORS(app)

# Configurações da API EXCIA
EXCIA_BASE_URL = "http://186.250.184.115:8080"
EXCIA_TOKEN = "9344871a4165e753595d4c7004ab07cb"

def extrair_numero_fatura_codigo_barras(codigo_barras ):
    """Extrai os 6 dígitos relevantes do número da fatura a partir de um código de barras de 44 dígitos."""
    try:
        if len(codigo_barras) >= 44:
            return codigo_barras[28:34]
        return None
    except Exception:
        return None

def make_excia_request(endpoint, params=None):
    """Função centralizada para fazer requisições à API EXCIA com tratamento de erros."""
    headers = {
        'Content-Type': 'application/json',
        'Token': EXCIA_TOKEN
    }
    try:
        url = f"{EXCIA_BASE_URL}{endpoint}"
        response = requests.get(url, headers=headers, params=params, timeout=30)
        
        if response.status_code == 200:
            if response.text.strip():
                try:
                    return {"success": True, "data": response.json()}
                except json.JSONDecodeError:
                    return {"success": False, "error": "Resposta inválida da API (JSON malformado)."}
            else:
                return {"success": True, "data": []} # Resposta vazia, mas bem-sucedida
        elif response.status_code == 400:
            return {"success": False, "error": "Dados não encontrados ou requisição inválida."}
        else:
            return {"success": False, "error": f"Erro na API EXCIA: {response.status_code}"}
            
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": f"Erro de conexão com a API EXCIA: {str(e)}"}

# --- FUNÇÃO PRINCIPAL OTIMIZADA ---
@app.route('/api/consultar_nota_fiscal/<numero_nfe>', methods=['GET'])
def consultar_nfe(numero_nfe):
    """
    Consulta uma NFe de forma otimizada, buscando primeiro o pedido e depois os detalhes da fatura.
    """
    # 1. Obter o número do pedido (pedcli) a partir do número da fatura
    fatura_pedido_result = make_excia_request("/FaturaPedidoLista", {"fatura": numero_nfe})
    
    if not fatura_pedido_result.get("success") or not isinstance(fatura_pedido_result.get("data"), list) or not fatura_pedido_result.get("data"):
        return jsonify({
            "success": False, 
            "message": "NFe (Fatura) não encontrada ou sem pedido associado.", 
            "data": None
        }), 404

    pedcli = fatura_pedido_result["data"][0].get("pedido")

    if not pedcli:
        return jsonify({
            "success": False, 
            "message": "Não foi possível encontrar o número do pedido (pedcli) para esta fatura.", 
            "data": None
        }), 404

    # 2. Obter a lista de itens do pedido e os dados do cliente
    pedido_result = make_excia_request("/BuscarPedido", {"numero": pedcli})
    
    if not pedido_result.get("success") or not isinstance(pedido_result.get("data"), list) or not pedido_result.get("data"):
        return jsonify({
            "success": False, 
            "message": f"Pedido {pedcli} não encontrado.", 
            "data": None
        }), 404
    
    pedido_data = pedido_result["data"][0]
    nome_cliente = pedido_data.get("nome", "Não informado")
    itens = pedido_data.get("itens", [])
    
    quantidade_produtos = 0
    if isinstance(itens, list):
        try:
            # Garante que a soma seja feita com números, tratando valores nulos ou malformados como 0
            quantidade_produtos = int(sum(float(item.get('faturado', 0) or 0) for item in itens))
        except (ValueError, TypeError):
            quantidade_produtos = 1 # Fallback

    if quantidade_produtos == 0:
        quantidade_produtos = 1 # Garante pelo menos 1 produto se a soma for zero

    # 3. Obter o valor total da fatura
    fatura_result = make_excia_request("/Fatura", {"fatura": numero_nfe})
    
    if not fatura_result.get("success") or not isinstance(fatura_result.get("data"), list) or not fatura_result.get("data"):
        return jsonify({
            "success": False, 
            "message": "NFe (Fatura) não encontrada ao buscar o valor total.", 
            "data": None
        }), 404

    fatura_data = fatura_result["data"][0]
    valor_total = float(fatura_data.get("valor", 0.0))

    # 4. Montar a resposta final
    response_data = {
        "kits": 0,
        "nome_cliente": nome_cliente.upper(),
        "pedido_id": int(pedcli) if str(pedcli).isdigit() else pedcli,
        "produtos": quantidade_produtos,
        "status": "sucesso",
        "valor_total": f"R$ {valor_total:.2f}".replace('.', ',')
    }
    
    return jsonify({
        "success": True,
        "data": response_data,
        "message": "Dados do pedido obtidos com sucesso."
    }), 200


# --- ROTAS ADICIONAIS ---

@app.route('/')
def home():
    return "<h1>API EXCIA Simplificada</h1><p>API está no ar. Use os endpoints corretos para consultar os dados.</p>"

@app.route('/pedido/<numero_pedido>')
def consultar_pedido(numero_pedido):
    return consultar_nfe(numero_pedido)

@app.route('/codigo_barras/<codigo_barras>')
def consultar_codigo_barras(codigo_barras):
    numero_fatura = extrair_numero_fatura_codigo_barras(codigo_barras)
    if numero_fatura:
        return consultar_nfe(numero_fatura)
    else:
        return jsonify({
            "success": False, "error": "Não foi possível extrair o número da fatura do código de barras.", "data": None
        }), 400

@app.route('/consultar', methods=['POST'])
def consultar_universal():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "Corpo da requisição deve ser um JSON válido."}), 400
        
    codigo = str(data.get('codigo', '')).strip()
    if not codigo:
        return jsonify({"success": False, "error": "Parâmetro 'codigo' é obrigatório."}), 400
    
    if len(codigo) > 30:
        return consultar_codigo_barras(codigo)
    else:
        return consultar_nfe(codigo)

@app.route('/status')
def status():
    return jsonify({"success": True, "message": "API está funcionando"}), 200

@app.errorhandler(404)
def not_found(error):
    return jsonify({"success": False, "error": "Endpoint não encontrado"}), 404

@app.errorhandler(500)
def internal_error(error):
    app.logger.error(f"Erro interno do servidor: {error}") # Log do erro para depuração
    return jsonify({"success": False, "error": "Ocorreu um erro interno no servidor."}), 500
