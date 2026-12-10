# Cuné FC — Dados de futebol

Repositório público de dados para o site [Cuné FC](https://cunefc.app).

## Como funciona

- O GitHub Actions executa a coleta automaticamente a cada 30 minutos e também pode ser iniciado manualmente.
- A coleta usa o projeto open source [sofascore_scraper](https://github.com/tunjayoff/sofascore_scraper), sem chave da PitchAPI.
- Os arquivos normalizados são publicados em `public/` e podem ser lidos pelo site via `raw.githubusercontent.com`.

## Arquivos publicados

- `public/events.json`: partidas e placares armazenados.
- `public/slices.json`: estatísticas, escalações e demais dados disponíveis por partida.
- `public/changes.json`: alterações de placar e eventos.
- `public/standings.json`: classificações disponíveis.

Cada arquivo contém `updated_at_utc`, `count` e `data`.

## Competições

A lista de buscas iniciais está em `config/competitions.json`. A automação procura as competições no SofaScore e segue os resultados identificados como futebol. Uma competição não encontrada com segurança é registrada no log e não interrompe as demais.

## Limitações importantes

- A coleta agendada não é um serviço em tempo real: os dados são atualizados quando o workflow termina.
- A cobertura depende das competições e temporadas disponibilizadas pelo SofaScore e dos limites/bloqueios do serviço.
- Este repositório publica dados; a troca do provedor no site Cuné FC é uma etapa separada, feita somente depois de validar os arquivos gerados.
- Não coloque tokens, senhas ou credenciais neste repositório.
