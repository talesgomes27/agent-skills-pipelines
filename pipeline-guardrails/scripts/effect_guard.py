#!/usr/bin/env python3
"""PreToolUse do Bash: pede confirmação para os efeitos do catálogo. Nunca libera.

Procura cada efeito em qualquer ponto do comando, o que pega `git -C . push`,
`cd app && git push`, `env X=1 git push` e `bash -c "git push"`. Sem achado, não
decide e o fluxo normal de permissões segue. Entrada inválida sai com erro, e o
`onFailure: "block"` do hooks.json bloqueia em vez de deixar passar.

Um projeto dispensa efeitos listando os ids em `.claude/pipeline-guardrails.json`,
como `{"liberar": ["push"]}`. Para o efeito dispensado o hook não decide, e as
regras do settings seguem valendo. Arquivo inválido ou id desconhecido é erro.
"""
import json
import os
import re
import sys
from pathlib import Path

EFFECTS = Path(__file__).resolve().parents[1] / 'effects.json'
DISPENSA = Path('.claude', 'pipeline-guardrails.json')


def released(project, ids):
    path = Path(project) / DISPENSA if project else None
    if not path or not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as e:
        raise ValueError('%s não é JSON válido: %s' % (path, e)) from None
    liberar = data.get('liberar') if isinstance(data, dict) else None
    if not isinstance(liberar, list) or not set(liberar) <= set(ids):
        raise ValueError('%s: "liberar" deve ser uma lista com ids de %s' % (path, sorted(ids)))
    return set(liberar)


def decide(command, effects, liberados=frozenset()):
    for effect in effects:
        if effect['id'] not in liberados and re.search(effect['padrao'], command, re.S):
            return {'hookSpecificOutput': {
                'hookEventName': 'PreToolUse',
                'permissionDecision': 'ask',
                'permissionDecisionReason': 'Efeito do catálogo das pipelines (%s): confirme alvo e conteúdo. O projeto dispensa a pergunta com "%s" em "liberar" no %s.' % (effect['descricao'], effect['id'], DISPENSA.as_posix()),
            }}
    return None


def main():
    sys.stderr.reconfigure(encoding='utf-8')  # o erro em stderr sai legível também no Windows
    effects = json.loads(EFFECTS.read_text(encoding='utf-8'))['efeitos']
    data = json.load(sys.stdin.buffer)  # bytes UTF-8, sem depender do encoding do console
    command = data.get('tool_input', {}).get('command', '')
    if not isinstance(command, str):
        raise ValueError('tool_input.command não é texto')
    # CLAUDE_PROJECT_DIR é a raiz do projeto; o cwd da entrada muda depois de um cd
    project = os.environ.get('CLAUDE_PROJECT_DIR') or data.get('cwd')
    out = decide(command, effects, released(project, [e['id'] for e in effects]))
    if out:
        print(json.dumps(out))  # ASCII com escapes: lê igual em qualquer console, inclusive cp1252
    return 0


if __name__ == '__main__':
    sys.exit(main())
