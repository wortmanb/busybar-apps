# AGENTS.md

Instructions for coding agents working in this repository. Humans: the same rules are in
`CONTRIBUTING.md` and `docs/reference/development-rules.md`. The repo is lean on purpose: one fast
check, one pull request with one approval, no review loops beyond it.

elastic-netlab is a kernel for network-link observability demos on Elastic. An emulated network
(Mininet, a patched mininet-optical fork, or an analytic model on `tc netem`) produces real
telemetry, traps and traffic loss; Elastic detects, an Agent Builder agent localises, a human
approves, a workflow verifies. The kernel is `core/`; link media are plugins under `plugins/`.

## Layout

```text
core/elastic_netlab/        the Python package and the `elastic-netlab` CLI (typer; cli/main.py)
core/<area>/                each contract's spec files: adapter/ app/ plant/ plugin/ scenario/ studio/ cockpit/ sinks/ cli/
core/adapter/reference/test-medium/   the synthetic plugin; the kernel is certified against it
core/verification/          telemetry registry (Weaver), glossary, layer stack, policies
core/kibana/                rule, workflow, agent, tools, dashboard templates (medium-agnostic)
core/console/ core/studio/app/ core/viz/ core/cockpit/client/   TypeScript (npm workspaces, root package.json)
core/deploy/ core/collectors/   the Lima template, provisioning, the Elastic compose file, collector configs
plugins/link/<medium>/      a link plugin: manifest.yml, model.py, adapter/, kibana/, registry/, ingest/
plugins/app/<name>/         an app plugin: manifest.yml and its workload (C5 `kind: app`, C15)
plants/<plant>/             topology.yml, inventory.yml, scenarios/*.yml, an optional demo.yml
presentations/              the slide decks `demo` serves (a plant's demo.yml names them)
scripts/                    dev_check.py, dev_tools.py, denylist.py, dashboards/build.py, airgap/
examples/                   lab configs for maintainers and for the xcomm-theater plant
docs/                       Zensical site (mkdocs.yml); Diataxis: tutorials/ how-to/ reference/ explanation/
tests/                      pytest (offline); tests/e2e/ Playwright (needs a running lab)
```

## Setup

```sh
uv sync --extra ingest   # Python, with the ingest extra the tests use
npm ci                   # only for TypeScript work
pre-commit install       # optional: ruff, gitleaks, the denylist on each commit
```

## Workflow

1. **Commit small.** One change, one commit, a plain message saying what and why.
2. **`uv run elastic-netlab dev check` before you push.** It runs exactly what CI runs (ruff,
   ruff format, the fast and the slow tests under xdist, mypy, gitleaks, the denylist) in about two
   minutes. Fix what it reports; `--only <step>` reruns one step, `--list` shows them.
3. **Push a branch and open a pull request.** `main` takes a change only through a PR with one
   approving review, and refuses force-pushes and deletion: these are the Elastic organisation's
   rules, not this repository's. Open one PR per piece of work, not per commit. A repository admin
   can merge without the review; an agent never uses that bypass unasked.
4. **Before a demo, run `elastic-netlab demo --rehearse` on a lab** (the lab's owner, when asked; see below):
   it brings the lab up, resets it, plays `fiber-cut` once unattended and reports READY or NOT READY.
   `scenario play fiber-cut` is the same run with the approval left to a person.

CI (`.github/workflows/ci.yml`) is one check on every push to `main` and every PR, run as two
parallel legs (the slow tests in their own), plus a console job
(vitest + build) that runs only when TypeScript paths change; `nightly.yml` adds the docs build, the
TypeScript typecheck and lint, and a secret scan over every branch. CI is a signal, not a gate: nothing
is a required check. Its minutes are metered and can run out before the month does, and a branch with
no PR gets no run: `dev check` is the check you can count on.

Optional, never required: `uv run elastic-netlab dev check --full` adds the console tests and build
and the Studio e2e suite. `verify --tier bronze|silver|gold` and `verify --ingest <profile>` are on-demand tools
(`uv run elastic-netlab dev tools` installs the pinned collectors the ingest runs need); their
evidence (`conformance/last-*`) is written locally and is never committed. The one exception is a
release's redacted snapshot: `uv run elastic-netlab dev snapshot-evidence --release <r>` writes
`docs/verification/evidence/<r>/<plugin>/silver.json` for you to commit.

Agents work directly: make the change, run `dev check`, commit. No multi-agent review loops, no
release automation (a release is a tag the maintainer makes by hand,
`docs/how-to/maintain-the-repo.md`), no changelog entries for normal changes. Write an ADR
(`docs/explanation/decisions/`) only for a big decision (a new contract, a new architecture
boundary, a dependency with licence weight).

## Elastic safety (keep Elastic safe)

These stay whatever else gets leaner:

- **Private only.** This repository is private, and so is anything made from it. Never make a repo,
  docs site, bucket, VM port or demo URL public. `scripts/apply-github-settings.sh` refuses a
  repository that is not private and never changes visibility.
- **Hosting goes through Elastic's platforms.** Anything that runs beyond loopback on your own
  machine or the lab VM (a demo, a prototype, a docs site, an agent-built page) is hosted on Atrium
  or the Field Hosting Platform, behind Elastic sign-in. No open ports, no unauthenticated cloud
  services (Cloud Run "allow unauthenticated", website buckets), no public Pages, no home-made logins.
- **No secrets in git, argv or logs.** Keys, tokens, licences, `.elastic-env`, `./elastic-netlab.yaml`
  stay out of the tree (local 0600 files or the platform's secret store); gitleaks runs in `dev check`
  and CI over the whole history.
- **No customer or prospect names** anywhere: code, docs, test data, commit messages, PR text.
  `scripts/denylist.py` checks a list kept outside the repo (the `NETLAB_DENYLIST` secret in CI, an
  untracked `.denylist` locally); never add the names themselves to a tracked file.
- No real customer data in the tree: test data is synthetic.
- Unsure where something may live or run? Stop and ask the maintainer, who checks with the platform team.

## Hard rules

- **Types.** `core/elastic_netlab` is written to pass `mypy --strict` (`dev check` and CI run it);
  keep new code typed, but a mypy error is not a merge blocker.
- **Plugins import the kernel only through the SDK**, `elastic_netlab.sdk.<area>`
  (`docs/reference/sdk.md`); a test fails any other import.
- **No secrets in argv or logs.** Pass secrets on stdin, in a 0600 file, or in the environment;
  never format a password into a command line, a log line or an error message. Never commit a
  key, a licence file or `./elastic-netlab.yaml` (gitignored).
- **Never copy vendor YAML, YANG, MIBs or example configs into the repo.** Name the release you
  follow and fetch it. Only permissively licensed files (Apache-2.0, BSD, MIT) are vendored, each
  with a `NOTICE.md` entry and its licence file.
- **Read-only toward devices.** Ingest profiles, feeders and capture tools read; nothing writes
  configuration to a device.
- **Generated files are generated, never hand-edited.** `conformance/last-*` (local only, gitignored)
  is written by `verify --write` (and `last-agent.json` by `scenario score`, with each run's
  `agent-score.json` in its run directory), `docs/verification/evidence/<r>/` by `dev snapshot-evidence` (it masks
  addresses and refuses machine paths and denylist matches; a test holds every tracked snapshot to its
  claimed tier and a closed matrix), `core/targets/evidence/*.json` by `up --write-evidence`, a
  cross-validation `report.json` by its run script, `core/verification/policies/layers.generated.rego`
  by `dev gen-layers` (a test fails when it is stale), a dashboard's `.ndjson` by
  `scripts/dashboards/build.py` from the definition beside it. Generated docs pages (contract spec sections,
  `metrics.md`, `glossary.md`, `plugins.md`, `scenarios/index.md`, plugin `metrics-reference.md`)
  come from `elastic-netlab docs build`; commit them when you regenerate them.
- **The core never imports a plugin or names a medium.** No `if medium == "fiber"` under `core/`.
  Everything in `core/kibana` and `core/console` must work with `test-medium` alone.
- **Specs are documentation.** A key interface has a spec file (OpenAPI 3.1, JSON Schema 2020-12,
  the Weaver registry); change the spec with the code so they agree. Versions and the contract
  changelog move with a release, not with a commit; only a breaking change bumps its major at once
  (ADR-0022, amendment of 2026-11-10).
- **Every metric** has a unit, an epistemic tag and a standard clause; **every term** a glossary
  entry with a source; **every model equation** its citation and a golden test.
- **No hardcoded hosts, ports or paths** outside `elastic-netlab.yaml` and generated target files.
- **No customer names**: see Elastic safety above.
- **New dependencies must be permissive** (MIT, Apache, BSD, ISC) while the licence is under
  review (issue #9).
- **Docs with the change.** A change to behaviour, config, a wire format or the data model
  updates its docs page in the same commit.

## Don't touch a running lab unless asked

`elastic-netlab up`, `down`, `demo` (it runs `up` and resets the scenario; `demo --check` only reads, apart from
one warm-up question to the lab's agent when an LLM is connected and no run is playing),
`reset`, `verify --tier silver|gold` (they run an incident on the lab), `scenario play/reset/jump/pause/resume/stop`,
`content deploy`, `hardware fault`, `qos set` and `cockpit verb` change a VM or a live
cluster that may be someone's demo. Run them only when the user asks. `dev check` never needs a lab.

## How to add things

| To add | Steps | Guide | Fails silently if you skip it |
|---|---|---|---|
| A link plugin | start from `core/adapter/reference/test-medium/` (every file the guide names exists there); in `plugins/link/<medium>/` write `manifest.yml`, `model.py`, `schema/plant.json`, `registry/`, `glossary.yml`, goldens; add a plant under `plants/`; `verify --tier bronze --plugin <dir> --plant <plant>` | `docs/how-to/add-plugin.md` | `verify --tier bronze` without `--write` leaves no evidence, and `plugin validate` only WARNs when a claimed tier has none (`--strict` fails). A knob with no palette `defaults` is not silent: bronze fails it |
| A device ingest profile | `plugins/link/<medium>/ingest/<vendor>/<profile>/` with `profile.yml`, `collector.yaml`, `persona.py`; list it in the manifest's `ingest:`; `verify --plugin <p> --ingest <profile>` | `docs/how-to/add-ingest-profile.md` | a profile directory the manifest's `ingest:` does not list is never loaded: no error, no pipeline. `status: claimed` counts for no tier |
| A scenario | `plants/<plant>/scenarios/<id>.yml` (C13); `uv run elastic-netlab scenario validate <id>` (no lab needed); `docs build` adds it to the catalog | `docs/how-to/write-a-scenario.md` | without `docs build` the catalog page does not list it, and no test says so. `--unattended` does nothing for a scenario whose gate is `approve: operator`: the run warns and waits |
| A plant change | edit `plants/<plant>/topology.yml` or `inventory.yml`; `uv run elastic-netlab plant validate` | `docs/how-to/design-in-the-studio.md` | a running lab keeps the plant it was started with until `up` pushes the checkout (the Lima VM runs a copy) |
| A plant's demo (what `demo` opens and the slides it serves) | `plants/<plant>/demo.yml` (C1 `core/plant/demo.schema.json`): the scenario, the landing dashboard, the tabs and the decks under `presentations/`; `plant validate` checks it | `docs/reference/contracts/C1.md`, `presentations/README.md` | nothing known: `plant validate` checks it |
| An app (bring your own service) | copy `plugins/app/imagery/` (a process) or `plugins/app/otel-demo/` (containers); write `plugins/app/<name>/manifest.yml` (C5 2.1 `kind: app`): roles, each with a `command` or a digest-pinned `image`/`build`, `ports`, `health`, and an `otel` service name (required on the traffic role); bind it in a plant's `apps:` (`{id?, plugin, bind: {<role>: <node>}, params}`) and enable it in config `plugins.app`; each role gets `OTEL_*` pointing at the telemetry plane (C15); `verify --tier bronze --plugin <name>` | `docs/how-to/add-an-application.md` | an app the plant binds and the config's `plugins.app` does not enable runs nothing: `up` only warns, and it shows as a `problems` line on the control API's `GET /api/apps` |
| A dashboard, or a change to one | edit or add its definition beside the template (`core/kibana/dashboards/<name>.py`, `plugins/link/<medium>/kibana/dashboards/<name>.py`), then `uv run python scripts/dashboards/build.py <definition.py>` against a running lab; a plugin lists the `.ndjson` in its manifest's `kibana.dashboards` | `docs/reference/contracts/C6.md` | the `.ndjson` is what deploys: a definition edited without `build.py` changes nothing on a lab. The tests read the definition; for two fiber dashboards one also fails on a panel the `.ndjson` lacks, and none sees a query or a title that changed (a custom panel's template and query are compared, and no other panel's). A plugin's `.ndjson` the manifest's `kibana.dashboards` does not list is never deployed. A build on Kibana 9.6 rewrites every panel in 9.6's export form, which 9.5 was not tested to import: build on the oldest stack a lab runs, and on 9.6 build only the universal twins of the alert panels, with `build.py --universal` |
| A kernel collector or layer | a row in `core/verification/layers.yaml` (then `dev gen-layers`), an entry in `core/verification/collectors.yaml` and a `Collector` in `collectors/kernel.py` | `docs/reference/contracts/C12.md` | nothing known: a test fails when `layers.generated.rego` is stale |
| A plugin collector, workflow or incident step | C5 `collectors:`, `kibana.workflows`, `kibana.incident` (no core edit; `core/adapter/reference/test-extension/` is an example) | `docs/reference/contracts/C5.md` | not surveyed |
| A hardware source | a provider behind C16 `hw.*` (`elastic_netlab.hardware.Provider`; the simulator `hardware/sim.py` or Redfish `hardware/redfish.py`); the inventory picks the provider per device | `docs/reference/contracts/C16.md` | not surveyed |

The last column is what goes wrong with no error when a step is left out; "not surveyed" means
nobody has looked, not that nothing can.

`plant validate` and `scenario validate` print one `file:line: where: what` per problem and exit 1
on an error. The Studio (`elastic-netlab studio`) reloads files an agent edits and shows the same
problems.

## Not yet implemented

Named in a spec, a schema or an ADR, and not built. Do not write code or docs that assume them.

- **Plugin kinds `target`, `sink` and `plant`** (C5 `kind`): reserved names. The kernel loads `link`
  and `app` only.
- **Agent Builder skills from a plugin** (C5 `kibana.skills`): reserved; render refuses a manifest
  that declares one.
- **A plugin collector that runs in a node** (C12 `run.where: node`, ADR-0054 §2): `root` only.
- **The EC2 target's Terraform module** (C9 D4, `core/targets/ec2/`): accepted, not built.
- **An ingest profile with `status: claimed`** (fiber's `snmp-ncs2k`): specified, never run, and no
  tier counts it.
- **Scenario clock control** (C13): no speed control and no seek, because Kibana runs on wall time.
  A check cannot say "held throughout" or "not before": a `reading` check passes on its first good tick.
- **A lab that ships to a Serverless project** (`elastic.serverless`, ADR-0070): accepted, not built. The config schema has no such key, and `elastic.external: true` still means
  the adapter and the bridge only.
- **A dependency cooldown** (uv `exclude-newer`): not set. Setting it re-resolves the whole lock, so
  it needs its own reviewed dependency refresh (issue #129).

## Reading results

- Lab health: `uv run elastic-netlab status --json` (exit 0 up, 1 degraded, 2 stopped, 4 no lab).
- A scenario run: `uv run elastic-netlab scenario status --json`; the record is under
  `~/.elastic-netlab/<lab>/scenario-runs/<run_id>/` (`run.json`, `events.jsonl`, `journal.json`, `model.json`;
  `agent-score.json` after `scenario score`, which scores the agent against the scenario's `truth`).
- Tier evidence (local only): each plugin's `conformance/last-*.json` after `verify --write`; `docs build` renders it on `docs/verification/index.md` (gitignored), beside each release's committed snapshot.
  Every silver run's last record, never proof: `last-silver-attempt.json`, or for a `--switch` run
  `last-silver-switch-attempt.json`.

## Where the specs live

| Contract | Spec file(s) | Page |
|---|---|---|
| C1 plant | `core/plant/topology.schema.json`, `inventory.schema.json`, `demo.schema.json` | `docs/reference/contracts/C1.md` |
| C2 adapter | `core/adapter/openapi.yaml`, `dataplane.schema.json` | `C2.md` |
| C3 telemetry | `core/verification/registry/*.yaml` | `C3.md`, `docs/reference/metrics.md` |
| C4 model protocol | (Python protocol) | `C4.md` |
| C5 plugin manifest | `core/plugin/manifest.schema.json`, `palette.schema.json`, `realise.schema.json` | `C5.md` |
| C6 Kibana content | `core/kibana/params.default.yml` and templates; the index schemas `core/kibana/{names,impact,geo,faults,verdict,topology-evidence}.schema.json` | `C6.md` |
| C7 console contribution | `core/console/src/kit/contract.ts` | `C7.md` |
| C8 control API | `core/cockpit/openapi.yaml`, `admin.openapi.yaml` | `C8.md` |
| C9 target and lab config | `core/cli/config.schema.json` | `C9.md`, `docs/reference/config.md` |
| C10 sinks | `core/sinks/chat.openapi.yaml` | `C10.md` |
| C11 conformance | `core/elastic_netlab/conformance/` | `C11.md` |
| C12 verification | `core/verification/glossary.schema.json`, `collectors.schema.json`, `crossval-report.schema.json`, `policies/` | `C12.md` |
| C13 scenario | `core/scenario/scenario.schema.json` | `C13.md` |
| C14 Studio API | `core/studio/openapi.yaml`, `layout.schema.json` | `C14.md` |
| C15 app runtime | `core/app/env.schema.json`, `state.schema.json` | `C15.md` |
| C16 hardware telemetry | `core/verification/registry/hardware.yaml` (code: `core/elastic_netlab/hardware/`) | `C16.md` |

Spec history (informational): `docs/reference/contracts/changelog.md`. Design decisions are ADRs in `docs/explanation/decisions/`; cite the number when you change
behaviour one of them decided.

## Gotchas

- The Lima VM runs a copy of your checkout. `elastic-netlab up` pushes a checkout that changed since
  the last sync and restarts what it affects; `up --resync` forces the push even when nothing looks changed.
- A Lima lab is tied to the checkout that created it (the VM mounts it). In a second clone or a
  worktree per branch, `up` for the same lab refuses (`doctor` FAIL on `checkout`): give that
  checkout its own lab `name:`, or `elastic-netlab down` then `up` from it to re-point the mount.
- `docs build` regenerates pages; `docs check` (a strict site build) is a local tool, not a gate.
- `plugin validate` WARNs when a claimed tier has no passing evidence on this machine; `--strict`
  makes it fail. Gold still refuses silver from other code (ADR-0055).
- macOS has no `timeout`; wrap long runs in `caffeinate -i` so the Mac does not sleep. It does not stop
  clamshell sleep: closing the lid freezes every Lima VM, which reads as a telemetry gap in a live run.
- Never `pkill -f snmptrapd` (or any `pkill -f` over ssh): the pattern matches your own shell.
- `uv run` warns when `VIRTUAL_ENV` points at another project's venv; `unset VIRTUAL_ENV`.
- `pkill -f` inside `limactl shell -- bash -c '...'` kills that very shell (the pattern is in its own
  argv); stop a process by its pid.
- Each metric in `metrics-netlab.*` lands in its own document, so a `WHERE` on one metric leaves no value of another:
  a `STATS` over the rest reads null. Filter after the `STATS`, or read the metrics in separate queries.
- urllib capitalises header names (`Traceparent`): send W3C trace context with `http.client.putheader`
  or an OpenTelemetry SDK, never `urllib.request`.
- The telemetry plane (ADR-0053, `docs/explanation/architecture/telemetry-plane.md`) reserves
  `10.250.0.0/16`: `10.250.255.254` on `nltel0` is EDOT's OTLP address for every node, and `nlmgmt*` veths
  carry telemetry only (nftables drops the rest). Never route a plant address over `nlmgmt*`, never add
  one to an OVS bridge, and run one EDOT per lab (two collide on port 8888): merge new pipelines into the
  rendered `edot.yaml`.
- The elasticapm connector keeps its rollups in memory and flushes them once a minute: a check that reads
  `metrics-service_*.1m.otel-default` waits 70 s or more, or reads transaction events instead. The app
  data streams are shared by every lab: filter on `resource.attributes.service.namespace == <lab>`; the
  rollups carry no `service.namespace`, so filter them on `resource.attributes.deployment.environment`.
- Kibana 9.5's APM routes for OTel data are internal (`/internal/apm/services?documentType=transactionEvent&rollupInterval=none`,
  `/internal/apm/unified_traces/{traceId}/summary`, `/internal/apm/service-map`) and need
  `x-elastic-internal-origin: kibana`; `/internal/apm/traces/{id}` answers 404.
