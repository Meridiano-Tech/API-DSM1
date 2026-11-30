"""Confere os dados do Colab e os arquivos da interface servidos pelo Pages."""
import argparse
import json
import time
from hashlib import sha256
from urllib.error import URLError
from urllib.request import Request, urlopen
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __package__:
    from .build_pages import DADOS_PUBLICOS, PAGINAS
else:
    from src.scripts.build_pages import DADOS_PUBLICOS, PAGINAS


def digest_interface(conteudo):
    # O Git pode usar CRLF no checkout Windows e LF no runner de publicação.
    return sha256(conteudo.replace(b'\r\n', b'\n')).hexdigest()


def verificar(url, tentativas=6):
    if tentativas < 1:
        raise ValueError('Informe pelo menos uma tentativa.')
    manifesto = json.loads((ROOT / 'dados/run_manifest.json').read_text(encoding='utf-8'))
    pendentes = {f'dados/{nome}': manifesto['output_sha256'][nome] for nome in DADOS_PUBLICOS}
    # Mapeia caminhos locais (templates/ e static/) para as URLs publicadas na raiz do Pages
    for pagina in PAGINAS:
        arquivo = ROOT / "src"/ "templates" / pagina
        pendentes[pagina] = digest_interface(arquivo.read_bytes())

    for subpasta, extensao in [("css", "*.css"), ("js", "*.js")]:
        pasta_local = ROOT / "src" / "static" / subpasta
        for arquivo in pasta_local.rglob(extensao):
            chave_url = f"{subpasta}/{arquivo.relative_to(pasta_local).as_posix()}"
            pendentes[chave_url] = digest_interface(arquivo.read_bytes())
            
    for tentativa in range(tentativas):
        for nome, esperado in list(pendentes.items()):
            endereco = f"{url.rstrip('/')}/{nome}?versao={esperado}"
            req = Request(endereco, headers={'Cache-Control': 'no-cache'})
            try:
                with urlopen(req, timeout=15) as resposta:
                    conteudo = resposta.read()
            except (URLError, OSError) as erro:
                print(f'{nome}: {erro}', flush=True)
                continue
            obtido = sha256(conteudo).hexdigest() if nome.startswith('dados/') else digest_interface(conteudo)
            if obtido == esperado:
                del pendentes[nome]
        if not pendentes:
            print('Publicação conferida. Dados e interface correspondem à revisão esperada.')
            return
        print(f"Tentativa {tentativa + 1}/{tentativas}. Pendentes: {', '.join(pendentes)}", flush=True)
        if tentativa + 1 < tentativas:
            time.sleep(5)
    raise SystemExit('Arquivos indisponíveis ou divergentes: ' + ', '.join(pendentes))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url', help='URL raiz do site, incluindo o caminho do repositório')
    verificar(parser.parse_args().url)
