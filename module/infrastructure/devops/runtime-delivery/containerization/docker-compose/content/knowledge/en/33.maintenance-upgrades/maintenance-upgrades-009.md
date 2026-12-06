# Updating Operational Runbooks, Ownership, and Application Handover Processes

In the **Maintenance and Upgrades** chapter of module **DEVOPS_DOCKER_COMPOSE**, knowing how to write `compose.yaml` and run `docker compose up -d` is only half the job. The other half is **sustaining operability when the original deployer is unavailable**: the on-call engineer knows which services they own, targets the exact right Docker host/context and project, diagnoses via healthchecks/logs, protects volumes and secrets, knows when to page other owners, and transfers decision authority cleanly after an upgrade.

An operational runbook should never be a bare list of Docker commands stripped of context. It is the **interface between technical systems and people**: specifying scope, authority, verification steps, required evidence, and hard stop points requiring escalation. Nor does a solid handover end by sending a documentation link. Recipients must **verify procedures on an authorized environment**, understand data risks, and accept ownership through explicit acceptance criteria.

This lesson explains managing **versioned runbooks, primary/backup owners, responsibility matrices, on-call channels, escalation, changes/rollbacks, backups/restores, and handover records**. The lab uses Python HTTP + Redis AOF with services, networks, volumes, file-backed secrets, healthchecks, and a one-shot smoke test. Baseline steps run on a Docker Engine supporting Linux containers; dependency stop drills run strictly **against lab data**.

> **Scope note:** Team names, roles, timings, and version codes in this lesson are illustrative only and represent no real people or internal company policies. Fill real contacts, channels, and document URLs from **your organization's official directories**, and never publish personal phone numbers, tokens, passwords, or sensitive vault paths in broadly shared runbooks.

## 1. Objectives of a Strong Operational Runbook

An authorized operator who did not author the Compose file must be able to answer:

1. **What am I operating?** Business purpose, relevant SLAs/SLOs, entrypoint services, stateful services, and internal/external dependencies.
2. **Where does it live?** Docker context, host/Engine, Compose project, Git repository, base/override files, environment, and released image digests.
3. **What does healthy look like?** Health/readiness endpoints, container state, Redis/PostgreSQL connectivity, queue lag, error rates, latency, and business smoke checks.
4. **If it breaks, what may I do?** Low-impact diagnostic commands, isolation steps, escalation thresholds, and what I **must never do unilaterally**.
5. **If it must change, what is the process?** Maintenance windows, preflight, approvals, backups, testing, disruption expectations, rollback, and communication.
6. **How is data protected?** Named volumes, backup IDs, RTO/RPO, restore tests, migration compatibility, secret references.
7. **Who makes decisions?** Primary owner, backup owner, on-call, DB/platform/security owners, change approvers, and stakeholders to inform.
8. **How do I know the docs are current?** Version, review date, verifier, latest drill evidence, and update triggers post-change/post-incident.

**"We have a wiki" is not enough.** Documentation goes stale the moment a Compose project renames, port mappings move to an override, registries migrate, secret manager permissions shift, an on-call leaves, or a schema migration invalidates an old rollback.

### Three Assets to Manage Together

| Asset | Contents | Primary Audience |
|---|---|---|
| **Service card / inventory** | App summary, environment, owner roles, on-call channel, RTO/RPO, repository, Docker host/context, runbook link. | On-call, SRE/platform, change management. |
| **Operational runbook** | Commands and preconditions, baseline checks, incident triage, deploy, rollback, backup/restore, unsafe-action warnings. | Operators acting within granted permissions. |
| **Handover record** | Giver/receiver, scope, open changes, access checklist, drill results, residual risks, acceptance date/revision. | Outgoing/incoming owners, approvers, audits. |

Store **non-sensitive** portions in the repository alongside Compose files, linking to official ticketing/CMDB/on-call rosters. Never duplicate secrets or private contact details across uncontrolled runbook copies.

## 2. Owners Are Not Just Whoever Created the Container

A Compose project involves distinct ownership roles:

| Role | Typical Responsibilities | Should Not Automatically Be Equated With |
|---|---|---|
| **Service owner (accountable)** | Business correctness, risk tolerance, SLO/SLA, release/rollback decisions, prioritization. | Whoever ran `docker compose up` most recently. |
| **Technical owner / maintainer** | Code changes, image/Compose config reviews, integration tests, schema compatibility, release notes. | Root user on the Docker host. |
| **Platform/host owner** | Docker Engine, OS patches, disk/cgroup/network, registry access, host backups, daemon security, host runbooks. | Owner of application business logic. |
| **Data owner / DBA** | Database backup/restore, migrations, retention, data access, RPO, consistency checks. | Whoever happens to be on-call for the app at 2 a.m. |
| **Security/IAM owner** | Secret management, access grant/revocation, security incidents, certificates, audits. | Anyone who knows a production password. |
| **On-call primary/secondary** | Alert intake, triage, runbook-bounded recovery, escalation, shift handoff. | Authorized to alter schemas or delete data. |
| **Incident commander / change approver** | Cross-team coordination, approving risky actions, communications, closing incidents. | Anyone with an open root shell on the host. |

Small teams may wear multiple hats, yet **responsibilities and execution authority must be explicit**. On-call engineers should never guess who may run `down --volumes`, restore a database, or rotate encryption keys. Every high-risk action needs an **accountable authority** and a backup contact.

### Reference RACI Matrix

`R` = Responsible (executes), `A` = Accountable (final sign-off), `C` = Consulted, `I` = Informed.

| Activity | Service owner | Platform/host | Data owner | Security/IAM | On-call |
|---|---|---|---|---|---|
| Approve application release | **A** | C | C if touching schema | C if risk increases | R within approved window |
| Fix Engine, disk, host network | I | **A/R** | C if touching storage | C if altering permissions | R for permitted triage |
| Data backup/restore | C | R for storage if needed | **A/R** | C if data sensitive | I or R per runbook |
| Rotate production secret | C | C | C if DB credential | **A/R** | I and verify smoke |
| Handle and coordinate alerts | A for business impact | C | C on DB error | C on security incident | **R** for triage |
| Review runbook and accept handover | **A** | R/C for host | R/C for data | R/C for access | **R** for drills |

This is a **discussion template**, not a one-size-fits-all permissions scheme. Every row needs **one clear A owner**, especially where data loss or service outage is possible. Record real decisions in official governance systems rather than copying Markdown tables across places.

## 3. Structure of an Auditable Runbook

Instead of a long prose dump of personal tips, structure docs into stable sections:

1. **Document control header:** runbook ID/title, application, environment, revision, review date, owner role, reviewer, validity status.
2. **Service inventory and dependency map:** entrypoints, services, databases/caches/queues, external APIs, networks, ports, volumes, secrets.
3. **Deployment identity:** Docker context/host, project name, working directory, source commit, image digests, exact `-f`, `--env-file`, `--profile` flags.
4. **Access policy:** who reads logs, who can `exec`, who deploys/restores, temporary elevation channel, and auditing.
5. **Healthy baseline:** `ps`/`logs`/`port` commands, healthchecks, readiness, SLO metrics, smoke tests, acceptance thresholds.
6. **Symptom-based triage:** app down, dependency unhealthy, OOM, disk full, port conflicts, secret/registry failures.
7. **Standard operations:** status checks, log inspection, starting/config updates, controlled restarts, profile runs, cleanup.
8. **Release/rollback:** preflight, backups, maintenance window, config/app versions, health/smoke gates, data compatibility.
9. **Backup/restore:** data types, backup ID/retrieval path, point-in-time, RPO/RTO, restore authority, test verification.
10. **Escalation and communication:** severities, on-call channels, policy response SLAs, approvers, post-incident updates.
11. **Change history, known issues, and review cadence:** recent changes, open risks, drift notes, last rehearsed revision.

### Every Command Needs Preconditions and Verification

Writing only:

```bash
docker compose down
```

is insufficient. A solid runbook entry states:

- **When to use:** project scheduled for teardown within an approved window; serving no active traffic or un-checkpointed jobs.
- **Exact scope:** context, project name, `-f` set, `--env-file`, and active profiles.
- **Data impact:** standard `down` keeps named volumes while tearing down containers and networks; external dependencies remain separate.
- **Prohibitions:** never pass `--volumes`, delete volumes, or run `docker system prune` reflexively.
- **Post-command evidence:** `ps --all`, health/monitoring, upstream status, and ticket entry.
- **Stop/escalate triggers:** wrong context, unverified backups, gateway still receiving traffic, or failing metrics.

**A runbook must never turn a hazardous action into a context-free copy-paste one-liner.**

## 4. Identifying the Compose Stack: Preventing Wrong-Project Operations

A runbook must document **everything governing the Compose model and operational boundary**.

| Component | Example | Why Record It |
|---|---|---|
| Docker context | `docker context show` | CLI might target a remote Engine rather than your laptop. |
| Working directory | Repo directory checked out at release commit | Affects `--env-file` and relative paths. |
| Base file | `-f compose.yaml` | Defines core services/networks/volumes. |
| Override | `-f overlays/local.yaml` | Can open host ports, change images, mounts, policies. |
| Interpolation input | `--env-file ./env/lab.env` | Resolves variables such as `${HOST_PORT}`, `${RELEASE_ID}`. |
| Project name | `-p ops-handover-demo` | Scopes default containers/networks/named volumes. |
| Optional profiles | `--profile test` | Selects smoke/debug jobs; not a separate environment. |
| Artifacts | Image tags, digests, commits | Determines deployable/rollback versions. |
| External resources | External networks/volumes, registries, secret stores | Lifecycles may sit outside the Compose project. |

**`docker compose ps` and `docker compose -p other-project down` do not target the same resources.** Never infer project names from folder names if the runbook specifies `-p` explicitly. If files declare `name:` or environments set `COMPOSE_PROJECT_NAME`, know CLI/project precedence rules.

### Canonical Invocation Block

Write a canonical command **in exact order and reuse it identically**:

```bash
docker compose \
  --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet
```

From `config` through `up`, `ps`, `logs`, `exec`, `run`, and `down`, keep the exact `--env-file`, `-p`, and `-f` flags unless approved otherwise. Specifically, **interpolation resolves before services start**, and `-f` order controls merging and relative paths.

### Never Equate "Container Exists" with "Healthy Application"

- `running` proves only that the container process is alive.
- `healthy` proves the configured healthcheck passed at that check interval.
- `depends_on: condition: service_healthy` coordinates startup, **without healing dependencies that crash later**.
- `up -d` can recreate containers and cause brief unavailability; `--wait` (where supported) waits only for running/healthy state, **not guaranteeing zero downtime**.
- One HTTP 200 in logs does not prove all business flows work; use smoke/integration tests and metrics.

## 5. Lab Simulating Application Handover

The lab has two core services:

- **`cache`** runs Redis AOF with a healthcheck and named volume storing `lab:counter`.
- **`web`** is a Python HTTP API exposing `/live`, `/ready`, `/info`, `/counter`, and `/ops` requiring a demo token. It reaches Redis over the backend network.
- **`smoke`** is a one-shot test under profile `test`, verifying health/version **without mutating data**.
- **`secrets/ops_token.txt`** is granted only to `web`; never put its value in YAML, logs, or runbooks.
- A separate **override** publishes `web` only on Docker host loopback.

The goal is for **outgoing and incoming operators** to practice together: verifying Engine/project, spotting unhealthy services, running smoke checks, checking persistent data, seeing limits of restart/rollback, and completing an ownership record. No host Python installation is required since Python runs inside containers.

### 5.1. Directory Structure

```text
ops-handover-lab/
├── compose.yaml
├── overlays/
│   └── local.yaml
├── env/
│   └── lab.env
├── secrets/
│   └── ops_token.txt           # DO NOT commit, DO NOT put in runbooks
├── app/
│   └── server.py
└── RUNBOOK.md                  # template content in Section 9, created during lab
```

Lab shell commands assume **Bash on Linux/macOS/WSL2** with `openssl` and `curl`. In PowerShell, adjust token generation, env syntax, and loops accordingly. `curl` targets the **Docker host's** loopback; on remote Engines, connect through an authorized path rather than exposing production ports publicly.

### 5.2. Non-Sensitive Environment Variables

Create `env/lab.env`:

```dotenv
APP_ENV=handover-lab
RELEASE_ID=r1
HOST_PORT=8092
```

This feeds Compose CLI interpolation. It **is not a secret manager** and does not inject every variable into containers by default. All values here are non-secret demo strings; if a variable ever holds a password/token, reclassify the file immediately.

### 5.3. Isolated Lab Token, Never Printed to Logs

From the `ops-handover-lab` root:

```bash
mkdir -p secrets
umask 077
openssl rand -hex 32 > secrets/ops_token.txt
```

This secret exists solely to demonstrate that a runbook documents **how to request/recover secrets** rather than copying secret values. Never paste token files into tickets, chats, or Git repos; add `secrets/` to `.gitignore` if you initialize a Git repo. `.gitignore` does not remove previously tracked secrets.

On Docker Desktop or rootless Engines, file-backed secret permissions can differ from native Linux; ensure the container process can read it without granting overly broad host permissions. Never use real tokens from other environments in this lab.

### 5.4. Python API: `app/server.py`

```python
import hmac
import json
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
RELEASE_ID = os.environ.get("RELEASE_ID", "r1")
APP_ENV = os.environ.get("APP_ENV", "handover-lab")
TOKEN_PATH = os.environ.get("OPS_TOKEN_FILE", "/run/secrets/ops_token")

with open(TOKEN_PATH, encoding="utf-8") as secret_file:
    OPS_TOKEN = secret_file.read().strip()

if not OPS_TOKEN:
    raise SystemExit("Missing ops token")


def redis_command(*args):
    payload = f"*{len(args)}\r\n".encode("ascii")
    for item in args:
        encoded = str(item).encode("utf-8")
        payload += f"${len(encoded)}\r\n".encode("ascii")
        payload += encoded + b"\r\n"

    with socket.create_connection((REDIS_HOST, 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(payload)
        with conn.makefile("rb") as stream:
            reply = stream.readline().strip()

    if reply.startswith(b"+"):
        return reply[1:].decode("utf-8")
    if reply.startswith(b":"):
        return int(reply[1:])
    raise RuntimeError("Redis response error")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = self.path.split("?", 1)[0]

        if route == "/live":
            self.respond(200, {"process": "running"})
            return

        if route == "/ready":
            try:
                ok = redis_command("PING") == "PONG"
            except (OSError, RuntimeError):
                ok = False
            self.respond(200 if ok else 503, {"ready": ok})
            return

        if route == "/info":
            self.respond(
                200,
                {"release": RELEASE_ID, "environment": APP_ENV},
            )
            return

        if route == "/counter":
            try:
                count = redis_command("INCR", "lab:counter")
                self.respond(200, {"counter": count})
            except (OSError, RuntimeError):
                self.respond(503, {"error": "cache_unavailable"})
            return

        if route == "/ops":
            supplied = self.headers.get("X-Ops-Token", "")
            if not hmac.compare_digest(supplied, OPS_TOKEN):
                self.respond(403, {"error": "forbidden"})
                return
            self.respond(200, {"ops": True, "release": RELEASE_ID})
            return

        self.respond(404, {"error": "not_found"})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[web] signal={signum}; stopping", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print(f"[web] started release={RELEASE_ID}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

Runbook notes:

- `/live` confirms only that the HTTP process listens; **it does not check Redis**.
- `/ready` probes `cache:6379` and reflects dependency readiness; if Redis fails, `web` stays `running` while its healthcheck turns unhealthy.
- `/info` reports logical version **without exposing tokens**.
- `/counter` **writes data to Redis**. Never use write endpoints as repeated smoke tests against live data.
- `/ops` reads a header token and returns 403 if missing/wrong. This is a minimal auth example, **not an Internet-safe admin API**: it lacks TLS, per-user RBAC, rate limits, and detailed auditing.
- `SIGTERM` triggers cleaner shutdown, yet **does not guarantee finishing long requests** or zero downtime.
- Minimal RESP Redis calls are for illustration only; production workloads need proper client libraries, timeouts/retries/idempotency, and authentication.

### 5.5. `compose.yaml`

```yaml
name: ops-handover-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend_net
    labels:
      com.example.ops.owner-role: "data-operations"
      com.example.ops.runbook: "RUNBOOK.md"

  web:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "server.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      APP_ENV: ${APP_ENV:-handover-lab}
      RELEASE_ID: ${RELEASE_ID:-r1}
      OPS_TOKEN_FILE: /run/secrets/ops_token
    secrets:
      - ops_token
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s
    restart: unless-stopped
    networks:
      - web_net
      - backend_net
    labels:
      com.example.ops.owner-role: "application-operations"
      com.example.ops.runbook: "RUNBOOK.md"

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        for path in ("/ready", "/info"):
            with urllib.request.urlopen(
                "http://web:8000" + path, timeout=3
            ) as response:
                assert response.status == 200
                data = json.load(response)
            if path == "/ready":
                assert data["ready"] is True
            else:
                assert data["release"]
            print("SMOKE_OK", path, data)
    depends_on:
      web:
        condition: service_healthy
    networks:
      - web_net

networks:
  web_net:
  backend_net:
    internal: true

volumes:
  redis_data:

secrets:
  ops_token:
    file: ./secrets/ops_token.txt
```

**Note on ownership metadata:** Labels like `com.example.ops.owner-role` help **locate the right runbook**; they do not enforce RBAC, build on-call rotations, or prove incident permissions. Labels are readable via `config`/`inspect`. Never put personal phone numbers, bearer tokens, passwords, or private contact info into Docker labels.

In the lab, `web` joins `web_net` and `backend_net` to serve smoke checks and reach cache; `cache` sits strictly on backend. Redis publishes no host port 6379. `backend_net.internal: true` adds network isolation, not a substitute for Redis auth or app authorization.

**Data lifecycle:** Named volume `redis_data` persists AOF across recreates and standard `down`. It is not an independent backup and does not protect against host disk failure or volume deletion.

### 5.6. Override and Local Port

Create `overlays/local.yaml`:

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${HOST_PORT:-8092}:8000"
```

We **do not publish `web` in the base file**; the lab overlay attaches only a loopback port. Never expose demo configs or `/ops` onto the Internet. Production requires a proper ingress/gateway with TLS, authentication, auditing, network policies, and app-level authorization.

If your Docker context targets a remote host, `127.0.0.1` binds on the **host running the Engine**, not automatically on your CLI laptop. Runbooks must state where to test and authorized access paths.

## 6. Run and Capture Baseline for the Incoming Owner

All commands in this section run **from `ops-handover-lab` root**. The lab explicitly uses `-p ops-handover-demo` to avoid colliding with other Compose projects.

### 6.1. Preflight

```bash
docker context show
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet
```

Proceed only when YAML, secrets, and source files exist, Docker Engine supports Linux containers, and port 8092 is free. `config --quiet` **does not confirm the app is healthy**; it verifies only that the Compose model parses and interpolates cleanly.

### 6.2. Start Services and Inspect Status

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  up -d

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  ps --all
```

On a fresh project, `web` and `cache` start; `smoke` stays off unless profile `test` is enabled. Redis may need a few seconds to turn healthy while `web` reports starting.

Inspect bounded logs:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  logs --timestamps --tail=80 web cache
```

**Never dump full logs if sensitive data may exist**; check whether the app inadvertently logged tokens, queries, or user data before sharing.

### 6.3. Verify Ports and Endpoints

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  port web 8000

curl -i http://127.0.0.1:8092/live
curl -i http://127.0.0.1:8092/ready
curl -i http://127.0.0.1:8092/info
curl -i http://127.0.0.1:8092/ops
```

Expected healthy outputs:

| Check | Expected Result | What It Proves |
|---|---|---|
| `/live` | HTTP 200 | Web process accepts HTTP requests. |
| `/ready` | HTTP 200, `ready=true` | Web ↔ Redis `PING` succeeded at call time. |
| `/info` | `release=r1`, `environment=handover-lab` | Runtime version/config matches `env/lab.env`. |
| `/ops` without token | HTTP 403 | Ops endpoint refuses unauthenticated callers. |
| `docker compose port web 8000` | `127.0.0.1:8092` | Current port binding on the Docker host. |

If `RELEASE_ID` or `HOST_PORT` is exported in the shell, Compose prioritizes shell values over the env file. **Never treat expected tables as proof**—always verify `config` and live runtime.

### 6.4. One-Shot Smoke Test

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  --profile test run --rm smoke
```

Smoke verifies `/ready` and `/info` over Docker DNS `web:8000`, printing `SMOKE_OK` and exiting 0 on pass. It **does not increment the counter or need secrets**. Production should similarly maintain non-mutating smoke tests plus separate staging/CI business tests.

### 6.5. Verify Persistent Data with a Harmless Key

Lab only:

```bash
curl -i http://127.0.0.1:8092/counter

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  exec cache redis-cli GET lab:counter
```

The counter resides on Redis `redis_data`. If `RELEASE_ID` changes and `web` recreates, the counter is preserved. Runbooks must state **where persistent data lives** and which operations mutate data so recipients never run `down --volumes` as a troubleshooting step.

## 7. Operational Playbook: Document Commands, Evidence, and Stop Points

### 7.1. Standard Template for Every Procedure

Every runbook procedure should specify:

| Field | Required Details |
|---|---|
| **Purpose** | Which symptom it addresses; which services/data may be affected. |
| **Preconditions** | Context, project, account/role, change window, and backup status. |
| **Command** | Full Compose flags, no inline credentials; distinguish read-only vs. mutating. |
| **Impact** | Whether recreation, downtime, data writes, or container removal occur. |
| **Verification** | Health, smoke, metrics, logs, version, DB consistency. |
| **Stop/escalate** | Abnormal conditions, failure thresholds, who decides next. |
| **Recording** | Ticket, timestamps, artifacts, outcomes, operator/reviewer. |

For instance, `docker compose restart web` can **disrupt traffic** and **does not apply new YAML image/environment edits**. Never label it a "zero-impact config refresh".

### 7.2. Risk Classification of Commands

| Tier | Example Commands | Controls |
|---|---|---|
| **Model read** | `config --quiet`, `config` (when secret-free), `ps --all`, `port` | Safe for triage; never leak sensitive output. |
| **Runtime read** | `logs --tail=80`, targeted `docker inspect` | Logs/inspect can reveal metadata/secrets; restrict and filter. |
| **API read** | `GET /live`, `GET /ready`, `GET /info` | Follow permitted ingress paths; never assume localhost is your laptop. |
| **Potentially disruptive** | `up -d`, `restart`, `stop`, `start`, `down` | Change/incident runbook, notifications, impact observation. |
| **Data-mutating** | Migrations, Redis `SET/DEL`, `rm`, backup restores | Data owner approval, consistency checks, clear rollback. |
| **High destruction** | `down --volumes`, volume prune, system prune, DB cluster deletion | Never a "quick fix"; dedicated senior approval required. |
| **Access/privilege** | Docker socket, `privileged`, secret rotation, daemon permissions | Governed by IAM/security and audited; never paste tokens in tickets. |

**Note:** `docker compose config` can expose interpolated environment values; when secrets exist, extract only required sections or use `config --quiet`. `docker inspect` is never safe for unconditional public sharing.

## 8. Symptom-Driven Triage Runbook

A valuable runbook provides both **order of operations** and **stop conditions**, preventing knee-jerk "restart everything" before knowing the cause.

### 8.1. Web Unavailable

**Symptom:** request timeouts, 502/503 from gateway, or `/live` stops answering HTTP.

Procedure:

1. Confirm **Docker context, host, project**, and active incident/change status.
2. Run `ps --all` to see if `web` is restarting, exited, or recreating.
3. Read `logs --timestamps --tail=... web` for port-bind errors, missing files, unreadable secrets, or OOM.
4. Check `port web 8000` and gateway mappings, distinguishing Engine localhost from laptop.
5. If `web` is running, query `/live` and `/ready` to separate process failure from dependency failure.
6. Only after identifying cause and verifying authority, consider `up -d`/restart or rollback; **record disruption impact**.
7. Run smoke + metrics checks; if unmet within the defined timeout, **escalate** instead of retrying endlessly.

### 8.2. Web Running Yet Unhealthy

**Symptom:** `web` is running and `/live` returns 200, yet `/ready` returns 503.

In the lab, Redis is likely down. **`depends_on` waits only at startup; it does not keep dependencies healthy forever.** Check `cache` first:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  ps --all

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  logs --timestamps --tail=100 cache
```

If Redis has disk/AOF/permission or resource failures, **restarting `web` fixes nothing**. In production with critical data, contact the data owner before intervening in Redis persistence.

### 8.3. Dependency Failure Drill in the Lab Only

This is an **optional step strictly for the demo project**. Never stop `cache` on a project serving real users:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  stop cache
```

Check `/live` and `/ready`:

```bash
curl -i http://127.0.0.1:8092/live
curl -i http://127.0.0.1:8092/ready
```

In the lab, `/live` still returns 200 while `/ready` returns 503 because Redis disconnected. This demonstrates **process liveness differs from dependency readiness**. Recover lab cache:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  start cache
```

Wait for Redis healthy, re-call `/ready`, and run smoke. **Never assume `start` repairs a corrupted Redis AOF**; if logs report data corruption, escalate to the data owner per runbook.

### 8.4. Host Disk Full or Container OOM

Before running any cleanup command:

- Determine whether multiple Compose projects share the Engine.
- Check memory/cgroup limits, `docker stats --no-stream` (point-in-time snapshot), and OOM/disk logs.
- Check volume data, log rotation, image layers, and backing Docker filesystems.
- Check recent image pulls/builds and backup jobs competing for disk.
- If reclaiming space is needed, target **only safe, authorized objects**; never run `docker system prune -a` or `docker volume prune` on multi-app hosts without review.
- Afterward, monitor error rates, latency, Redis AOF, and health—not just container `running` state.

Host runbooks should link to the **platform owner's procedures** rather than instructing every on-call engineer to touch the Docker daemon filesystem.

### 8.5. Secret or Registry Access Failure

`permission denied` reading a secret file, `unauthorized` image pulls, or expired certificates require:

1. Identifying the affected service and exact source file/secret reference.
2. Checking permissions in the environment's IAM/secret manager **without printing secret values**.
3. Contacting security/platform owners if permissions are missing or rotation is needed.
4. When rotating a DB password, **update the credential inside the live DB** too, not only the Compose env/secret file.
5. Running smoke tests and consumer checks once updated.
6. Recording incident/change IDs and audit trails without attaching tokens/private keys.

## 9. Sample `RUNBOOK.md` Content for the Lab

Below is a **starter skeleton** for recipients to populate with real contacts from internal directories. For study, create `RUNBOOK.md` if desired; this does not require editing files outside the assigned STEP 4 task.

### 9.1. Identification Card

```markdown
# Runbook: ops-handover-demo

- Service: Python web + Redis (lab)
- Purpose: handover demo, zero customer data
- Environment: local lab, Linux containers
- Source of truth: reviewed repository/commit (fill when applied)
- Docker context: verify via docker context show
- Working directory: ops-handover-lab/
- Project: ops-handover-demo
- Files: compose.yaml + overlays/local.yaml
- CLI inputs: --env-file ./env/lab.env
- Normal profiles: none required; smoke uses --profile test
- Owner role: application-operations
- Backup owner role: platform-operations
- Data escalation: data-operations
- Secret owner role: security-iam
- On-call contacts: look up in protected on-call roster
- Last reviewed: [actual date and reviewer]
- Last restore drill: [actual drill ID and result]
- Image/version baseline: [actual digest/commit at deployment]
- Data policy: redis_data is demo data; never use in production
```

Bracketed fields are **placeholders to fill**, never pretend acceptance. Real projects must maintain **stable links to service cards**, on-call channels, and escalations. Never store personal phone numbers, passwords, or private URLs containing bearer tokens in public repositories.

### 9.2. Standard Command Block

```markdown
## Canonical Compose invocation

From ops-handover-lab/ on the right Docker context:

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet

Checks:
- ps --all: web and cache in expected state
- port web 8000: 127.0.0.1:8092 on Docker host
- GET /live: 200
- GET /ready: 200 when Redis ready
- GET /info: release matches expected build
- --profile test run --rm smoke: exit 0
- redis_data: persistent named volume, NEVER delete to fix errors
```

**Operational runbooks meant for direct execution should place every command in proper code fences** with operation labels and preconditions. The snippet above highlights content; Sections 6–8 provide full Bash commands.

### 9.3. Incidents and Escalation

```markdown
## Incident quick reference

P1 (per organizational policy): loss of core function / potential data loss
- Primary: active on-call per roster
- Commander/owner: coordinate per incident process
- Data owner: page BEFORE any restore/migration/data edit
- Security owner: page on suspected secret leak or unauthorized access
- Communication: post updates in approved incident channel
- Stop conditions: wrong project/context, unverified backup,
  schema version conflict, missing approver

P2/P3: consult actual severity policy; never guess SLAs

Never run unilaterally:
- docker compose down --volumes
- docker volume prune
- docker system prune -a
- broad chmod/chown or mounting Docker socket
- editing secrets in logs/tickets, restoring prod data unapproved
```

Severity tiers, response SLAs, and contact channels must come from **active policy**. Never copy examples like "P1 = 15 min" unless confirmed by your organization.

## 10. Post-Upgrade Handover: What Must Be Handed Over?

Suppose Team A upgrades image/app config from release `r1` to `r2` and Team B takes over on-call post-deploy. A quality handover includes **what changed** and **proof of system stability**—never just "deploy succeeded".

### Release Information

- Change/ticket ID, repo commit, before/after image digests, Docker Engine/context/project.
- Compose files and `-f` order, `--env-file` inputs, enabled profiles.
- Services recreated or restarted; start/end timestamps, observed downtime, port/network/volume changes.
- Schema migrations and compatibility with old/new apps.
- Secret/certificate/registry permission changes, without recording secret values.
- Backups and matching restore points; if data changed, who approved and how it was verified.
- Post-deploy smoke/integration tests, health, error rates, and latency.
- Any temporary alert silences/suppressions enabled and **when they must expire**.
- Rollback path: old image/config, schema/data constraints, and authorized decision-maker.
- Known issues, monitoring schedule, and resolution owners.

### Sample Handover Record

| Field | How to Fill |
|---|---|
| Change ID | `CHG-...` from ticketing system; never invent ticket numbers. |
| Outgoing owner | Official role/contact, timestamp, directory profile link. |
| Incoming owner | Primary/secondary on-call and ownership approver. |
| Scope | Services/projects/hosts/environments, plus explicit exclusions. |
| Release | Source commit, image digest, Compose config revision. |
| Impact | Observed downtime or none; never infer zero downtime solely from `up`. |
| Health/metrics | `ps`, smoke, SLO/error rate, timestamped data checks. |
| Backup/restore | Backup ID, restore point, latest drill, owner. |
| Secrets/permissions | Confirmed granted/revoked access; **never attach passwords**. |
| Open issues | Severity, owner, deadline, workaround, escalation trigger. |
| Rollback | Reviewed procedure, stop conditions, data compatibility. |
| Sign-off | Incoming operator verifies live and marks `ACCEPTED`/`BLOCKED` with reason. |

**Records must never misrepresent reality**: if data restore was never rehearsed, write "restore unverified" rather than "backups guaranteed"; if an image still uses a mutable tag, record that limitation. Such gaps may be blockers or time-bound accepted risks depending on severity.

## 11. Three-Stage Handover Process

### Stage A — Preparation by Outgoing Owner

1. **Cross-check service inventory** against live Compose/CMDB/on-call rosters.
2. **Freeze revisions** of reviewed runbooks, release manifests, and configs.
3. **List dependencies and data assets**: Redis/DB, volumes, external services, secret managers, registries, DNS/TLS.
4. **Provision IAM access** for incoming owners across the exact Docker hosts, pipelines, dashboards, log stores, and secret stores—never share accounts.
5. **Prepare incident scenarios** executable safely on lab/staging without risking data.
6. **Document open risks**: missing backup drills, unpinned tags, alert noise, unverified schema rollback.
7. **Confirm schedule and on-call routing**: primary and backup recipients formally assigned.

### Stage B — Incoming Owner Rehearses, Not Just Reads

1. Log in using **personal credentials** and verify least-privilege role access.
2. Run `docker context show`, locate project via `ps`, inspect model via `config --quiet`.
3. Check ports/health and execute one-shot smoke tests in an authorized environment.
4. Demonstrate distinguishing web process failures from Redis dependency failures.
5. Run a mild incident drill in an **isolated environment**; read logs independently and explain escalation.
6. Locate volume/data backup IDs, verify who holds restore authority, and state RPO/RTO limits.
7. Check secret references and access/rotation procedures **without needing production token values**.
8. Walk through the rollback decision tree: pure app bug vs. incompatible migration vs. data loss.
9. Flag questions, inaccurate steps, or gaps; outgoing owner updates the runbook via review.

### Stage C — Acceptance and Ownership Transfer

1. Incoming owner proves **baseline, triage, and escalation** against checklist.
2. Primary/backup owners updated in official sources (on-call schedule, service catalog, repo ownership, change approvals).
3. IAM revokes unneeded permissions of departing owners; **never retain shared accounts** for "easy handover".
4. Blockers resolved or risks formally accepted by authorized leadership with expiration dates.
5. Record `ACCEPTED`/`BLOCKED`, timestamps, runbook revision, signers, and evidence in ticketing.
6. Maintain a policy-defined transition overlap; never close handover until the new on-call successfully receives test alerts.

**Sending a runbook link is not a completed handover.** Being "shared on a dashboard" does not prove the recipient can deploy or roll back on the right host either.

## 12. Shift Handoff vs. Ownership Transfer

Two handover modes are often conflated:

| Type | Horizon | Focus |
|---|---|---|
| **Shift handoff** | Daily/weekly on-call rotation | Open alerts, ongoing incidents, active changes, pending wait times, current responders, backup/job status. |
| **Ownership transfer** | Changing owning team/service | Long-term accountability, IAM access, budgets/SLOs, architecture, source/registry, backlog, runbooks, DR, escalation, sign-off. |

### Minimum Shift Handoff Contents

- Which services are degraded, ticket/incident IDs, and timelines.
- What was checked, what was tried, and outcomes—preventing repeating risky actions.
- Silenced/suppressed alerts and their expiration timestamps.
- In-flight changes/backups/restores/migrations, next step, and **who is authorized to proceed**.
- Risks of waiting or restarting, remaining maintenance window.
- Confirmation that the incoming on-call acknowledged and has working dashboard access.

### Ownership Transfer: Never Forget Access and Data

- Transfer release approval authority, not just `docker ps` access.
- Ensure recipients hold role-scoped access to registries, secrets, backups, and observability.
- Confirm who pays for/operates hosts and who can upgrade Docker Engine.
- Re-verify RTO/RPO and restore procedures; `down/up` alone in a runbook never covers critical data.
- Clarify third-party data/responsibilities such as managed DBs and cloud load balancers.
- Hand off technical backlog: image updates, CVEs, capacity, log retention, dependency EOLs.
- Rotate or transfer robot credentials/service accounts per IAM policy; never pull secrets from a departing individual's personal account.

## 13. Releases and Rollbacks: Update the Runbook at Change Time

A configuration change is never just editing YAML. Changing `RELEASE_ID`, images, Docker Engine, ports, healthchecks, or secrets requires telling recipients **what changed** and **how to re-verify**.

### 13.1. Demonstrating a Release ID Change in the Lab

From `env/lab.env`:

```dotenv
APP_ENV=handover-lab
RELEASE_ID=r1
HOST_PORT=8092
```

After recording the `r1` baseline, update to:

```dotenv
APP_ENV=handover-lab
RELEASE_ID=r2
HOST_PORT=8092
```

Then run:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  up -d

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  --profile test run --rm smoke
```

`/info` returns `release=r2` once `web` recreates with the updated environment. **`docker compose up -d` can cause brief disruption while swapping containers**, even though smoke passes afterward. The lab changes only a **logical environment label**, not a real binary/image. Production releases require tested artifacts/digests, migration plans, and monitoring.

### 13.2. Update the Runbook After Changes

The implementer updates:

- `Last reviewed`, release ID/digest, Compose file order, and environment.
- Healthcheck/readiness paths, ports, or dependencies if changed.
- Outdated commands and stale screenshots.
- Known issues and real rollback constraints for `r2`.
- Backup/restore dependencies and secret access changes.
- Ownership contacts, on-call/escalation paths, without copying secret values.
- Smoke/integration/metrics evidence and release ticket links.
- Any new verification steps for the incoming on-call checklist.

**Never edit a runbook only on a local branch and declare handover done.** Review, merge, and publish it through official channels so on-call knows **which revision is canonical**.

### 13.3. Rolling Back `r2 → r1` Does Not Restore Data

Setting `RELEASE_ID=r1` and running `up -d` recreates `web` again. The Redis counter persists because `redis_data` was untouched. Yet if `r2` in production altered a database schema or message format, rolling back to `r1` **may be incompatible**. Runbooks must state:

- Can the older app read/write the new schema?
- Do we need expand–migrate–contract, roll-forward, or separate restore?
- Verified backup ID and RPO/RTO?
- When to pause new traffic or stop workers?
- Who approves a rollback that impacts data?

**Never use `docker compose down --volumes` as a rollback procedure.** It wipes named volume data without restoring the previous version's schema or records.

## 14. Secrets and Access in Handovers

Runbooks should document **references and workflows**:

| Question | Must Appear in Runbook | Must Never Appear in Docs |
|---|---|---|
| Which secrets are needed? | Reference name/ID, consuming service, owner role, how to request access. | Plaintext passwords/tokens/private keys. |
| When are secrets rotated? | Rotation schedule, incident triggers, dependency notifications. | Instructions to paste secrets into chat. |
| What if a secret is lost? | Recover original key or rotate depending on type/impact. | Assuming a freshly generated key decrypts old data. |
| Who may read it? | Least-privilege role and audited temporary access process. | Long-lived shared accounts. |
| What if access fails? | Ticket/IAM escalation, post-grant app checks. | Disabling auth or `chmod 777`. |

In the lab, the file-backed secret sits at `./secrets/ops_token.txt` and mounts at `/run/secrets/ops_token`. The host source file still requires protection; **Compose local secrets do not turn plaintext into an encrypted vault**. Outgoing owners must never email that file so "the new team won't have to request access".

For legacy data-encryption keys, you may need to restore **the exact original key/version** from secure escrow rather than blindly rotating and breaking decryption of old data. For database passwords, editing a secret file alone does not update an already-initialized DB account. These are **specialist escalation triggers**, not bugs cured by random restarts.

## 15. Persistent Data and Recovery Runbooks

### 15.1. Record RTO, RPO, and Backup Proof

- **RTO:** target time to restore service functionality.
- **RPO:** maximum acceptable data loss when recovering from a backup point.
- **Restore drill:** real recovery exercise on an isolated project/host with data-verification results.
- **Backup ID/location:** reference to a protected backup store; never paste dumps into runbooks.

With Redis AOF in the lab, `redis_data` preserves the counter across `web` recreates or standard `down`. Still, **a named volume is not a backup**: data remains vulnerable to host failures, disk errors, accidental volume deletion, or buggy app writes.

### 15.2. Backup Procedures Must Never Be Just "Zip the Folder"

When a project runs a real database:

1. Use a DB-consistent backup method (logical, physical, or coordinated snapshot).
2. Define encryption, separate failure-domain storage, retention, and key recovery.
3. Record backup ID/timestamp, owner, and checksum/restore verification steps.
4. Rehearse recovery in an isolated environment; validate schemas and business data.
5. Understand migration impacts and when write locks are needed.
6. Never attach customer data dumps to handover tickets.

**Never copy live PostgreSQL/Redis data directories while writing and assume they are restorable.** Consistency depends on DB mechanisms, WAL/AOF, checkpoints, and supported backup workflows.

### 15.3. When to Page the Data Owner

Escalate before:

- Editing live business Redis keys or DB tables directly.
- Running breaking migrations or data rollbacks.
- Restoring snapshots that discard writes newer than the backup point.
- Changing DB admin credentials or encryption keys.
- Running volume/storage deletion commands.
- Killing queues/workers holding uncheckpointed in-flight jobs.

**Having `docker exec` access does not authorize an on-call engineer to destroy data.** Runbooks must separate technical access from business/data approval authority.

## 16. Runbook Update Cadence and Source of Truth

A good runbook has both a **periodic review cadence** and **event-driven update triggers**. Rather than inventing a universal number of days for every project, tie cadence to service risk.

| Trigger | Sections Usually Requiring Updates | Who Must Verify |
|---|---|---|
| App/config release | Image digest, file order, env, health, smoke, rollback, known issues. | Technical owner + on-call. |
| Docker Engine/OS upgrade | Compatibility flags, network/volume permissions, CLI version, rootless/VM quirks. | Platform owner. |
| Data migration/backup policy | Schema, RTO/RPO, restore steps, backup ID, data access. | Data owner. |
| Secret rotation or IAM change | Vault references, service accounts, permissions, recovery steps. | Security/IAM owner. |
| P1/P2 incident or postmortem | Missing/wrong triage steps, alert routing, escalation, stop conditions. | Incident owner + service owner. |
| On-call/team change | Roster, primary/secondary, approval chain, access inventory. | Service owner + direct manager. |
| Network/port/DNS/TLS change | Routing, ingress, firewalls, endpoint tests, customer impact. | Platform/network + service owner. |
| Failed DR drill | Missing dependencies, restore gaps, actual RTO/RPO, workarounds. | Data/platform owners + approver. |

A **quarterly or per-major-release review** can serve as a baseline, yet immediate updates on breaking changes remain mandatory. A page marked "reviewed yesterday" means little if its commands haven't been exercised on the current Engine version.

### Recommended Revision Metadata

```text
Runbook ID       : OPS-HANDOVER-LAB
Revision         : v1.2 (example)
Repository commit: <approved reference>
Applies to       : Docker context + Compose project + release set
Owner role       : application-operations
Reviewer role    : platform-operations
Last reviewed    : <actual date>
Last exercised   : <actual drill ID>
Next review      : <policy-driven schedule>
Known limitations: <unresolved risks with owners>
```

Replace all placeholders with real values in use. Never mark "verified" without command, monitoring, or test evidence.

## 17. Handover Quality: Verify Live Operations Instead of File Existence

### 17.1. Recipient Acceptance Checklist

| Criterion | Required Evidence | Status |
|---|---|---|
| Right service/owner scope | Service card + on-call roster + project ID. | PASS/BLOCKED |
| Least-privilege access | Recipient independently accesses Engine, CI, dashboards, tickets per role. | PASS/BLOCKED |
| Reads effective model | Runs `config --quiet` and confirms exact `-f`/`--env-file`/`-p`. | PASS/BLOCKED |
| Identifies live runtime | Checks `ps --all`, `port`, healthchecks, and bounded logs. | PASS/BLOCKED |
| Runs smoke checks | One-shot test exits 0 on authorized lab/staging. | PASS/BLOCKED |
| Separates dependency faults | Explains `/live` vs. `/ready` and triages Redis. | PASS/BLOCKED |
| Locates data & backups | Named volumes, backup ID, restore owner, RTO/RPO. | PASS/BLOCKED |
| Understands secret lifecycle | Vault references, rotation/recovery, access & auditing. | PASS/BLOCKED |
| Understands rollback limits | Image/digest, schema/data compatibility, stop conditions. | PASS/BLOCKED |
| Knows escalation | Primary/secondary, severities, approvers, channels. | PASS/BLOCKED |
| Open issues owned | Backlog, deadlines, workarounds, time-bound risk acceptance. | PASS/BLOCKED |
| Acceptance recorded | Timestamp, revision, outgoing/incoming signers, approver. | ACCEPTED/BLOCKED |

### 17.2. Real Blockers Must Be Recorded Explicitly

Example:

```text
HANDOVER_STATUS=BLOCKED
SERVICE=ops-handover-demo
REASON=Backup exists, but restore drill not yet verified
OWNER_ROLE=data-operations
NEXT_ACTION=Run isolated restore drill with approved test data
EVIDENCE=Ticket link / drill result when completed
```

No need to name real individuals or fabricate tickets. A documented blocker with an owner and next action beats checking "PASS" under pressure to hand over quickly.

### 17.3. Transfer Permissions Only Through Official Channels

Outgoing owners must never copy SSH private keys or personal registry tokens to recipients. IAM/platform owners issue **individual identities, MFA/SSO, and least-privilege roles**, log the audit trail, and revoke obsolete permissions of departing staff per policy. For Docker daemon projects, remember host Docker control carries immense privilege—never grant it to people who only need to view metrics.

## 18. CI/CD: Keep Documentation Aligned with Release Pipelines

Several checks can be automated to catch runbook drift before deployment:

- **File presence:** runbook paths, Compose files, overrides, health/smoke scripts.
- **Model parsing:** `docker compose config --quiet` with the matching files, vars, and project.
- **Port/secret references:** verify no unintended admin/debug host ports open and no secret values appear in `environment`.
- **Version/owner labels:** verify service card and valid owner role; Docker labels are hints while governance systems remain canonical.
- **Image checks:** tags/digests satisfy policy; never rely on mutable tags for rollback.
- **Smoke run:** run inside an isolated CI project and check exit code.
- **Doc-change alerts:** if Compose/images/schemas change without runbook updates, ask reviewers to verify—never auto-approve accuracy solely because a doc commit exists.
- **Scheduled DR drills:** test restores in isolated environments and log results/gaps.

### Example CI Smoke Skeleton (Insufficient to Replace Handover)

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID_is_required}"
PROJECT="ops-ci-${CI_JOB_ID}"

compose() {
  docker compose \
    --env-file ./env/lab.env \
    -p "$PROJECT" \
    -f compose.yaml -f overlays/local.yaml \
    "$@"
}

cleanup() {
  result=$?
  compose --profile test ps --all || true
  compose --profile test logs --tail=80 --no-color web cache || true
  compose --profile test down || true
  exit "$result"
}
trap cleanup EXIT

test -f compose.yaml
test -f overlays/local.yaml
test -f app/server.py
test -f RUNBOOK.md
compose config --quiet
compose up -d
compose --profile test run --rm smoke
echo "CI_SMOKE_PASS"
```

**This is a skeleton, not a complete production pipeline.** Provision **isolated per-job test secrets** for `secrets/ops_token.txt` securely; never expose production tokens to untrusted PRs/forks. `RUNBOOK.md` in this check is created during Section 9 practice; if missing, `test -f RUNBOOK.md` intentionally fails as a gate.

Two CI jobs with different project names publishing the same host port `8092` will still collide, because project names do not namespace host ports. Real CI should **use a CI overlay that does not publish `web` ports** and point `smoke` internally at `web:8000`, or assign unique per-job ports instead of running concurrent jobs with the local overlay on one Engine.

**CI PASS never equals handover ACCEPTED**: pipelines cannot prove recipients understand escalation, hold restore permissions, or have walked through business procedures.

## 19. Common Handover Failure Modes

| Failure Mode | Why It Is Dangerous | Fix |
| --- | --- | --- |
| "Whoever made the container owns it" | They may have left the team or lack business decision authority. | Maintain an official service catalog and accountable/backup owners. |
| Runbook contains only `up`/`down` | Missing context, project, vars, volumes, data, verification, and stop conditions. | Add canonical flags, triage, backups, rollback, escalation. |
| Personal email placed in Docker owner label | Labels don't enforce RBAC and leak via `inspect`. | Use role IDs/protected directory lookups; keep PII out. |
| No secondary on-call | Alerts go unanswered when primary is unavailable. | Keep roster, backup owners, and escalation drills current. |
| Permissions shared via shared SSH keys | No individual audit trail; hard to revoke on turnover. | Issue individual IAM identities/roles with least privilege. |
| Checking only `up -d` exit 0 | Containers may not be ready or business APIs may fail. | Check health, smoke, metrics, and data. |
| Runbook lists stale port | Overrides/env changed while docs stayed old. | Cross-check `config` and live `port` on every release. |
| Deleting volumes to "reset errors" | Wipes Redis/PostgreSQL data. | Stop targeted service, verify backups and data owner. |
| Unapproved restore | Can lose newer writes or break RPO/schema. | Enforce data owner sign-off, DR runbook, and change approval. |
| Secret pasted in ticket/log | Token spreads through artifacts/chat channels. | Never print secrets; rotate/revoke and investigate per security process. |
| "Rolling back to old image is always safe" | New migrations or message formats can break compatibility. | Document compatibility and roll-forward/restore plans. |
| Runbook edited on local branch only | New on-call follows outdated revision. | Review, merge, publish, and link canonical source of truth. |
| Never rehearsed on target Engine | Flag/backend differences fail mid-incident. | Verify Engine/Compose versions and practice on matching staging. |
| Marked `ACCEPTED` without backup drill | Creates false confidence in data safety. | Mark `BLOCKED` or require formal time-bound risk acceptance. |
| Departing owner keeps access post-handover | Unauthorized access risk and broken alert routing. | Conduct IAM access review, revoke, and audit. |
| Ownership moved while alerts still page old team | Real incidents get missed. | Test alert routing end-to-end and verify first shifts post-transfer. |

## 20. Practice Exercises and Self-Check Questions

**Exercise 1 — Ownership roles.** Distinguish service owner, technical owner, platform owner, data owner, security owner, and on-call. Who holds authority to approve restoring production data?

**Exercise 2 — Runbook completeness.** Is a README containing only `docker compose up -d` and `down` sufficient for handover? List the missing details.

**Exercise 3 — Project identity.** Why must `docker context show`, `-p`, `-f`, `--env-file`, and working directory all appear together in a runbook? What is the risk if `down` uses different flags than `up`?

**Exercise 4 — Health vs. state.** Compare `running`, `healthy`, `/live`, and `/ready`. If Redis dies after `web` starts, does `depends_on` fix it automatically?

**Exercise 5 — Smoke tests.** Run `smoke` under profile `test` in the lab. Why shouldn't `/counter` be used as a continuous healthcheck endpoint?

**Exercise 6 — Data persistence.** Increment the lab counter then recreate `web`. Why does the counter survive? Does that mean you have a database backup?

**Exercise 7 — Owner labels.** Why is `com.example.ops.owner-role` useful for discovery yet unable to grant access or build on-call rotations? Why must passwords and phone numbers stay out of labels?

**Exercise 8 — Secret scoping.** Why does `web` get `ops_token` while `smoke` does not? Should an incoming operator receive the token value itself or instructions on requesting access/rotation?

**Exercise 9 — Incident triage.** `web` is `running` yet `/ready` returns 503. Propose the exact inspection order across services, logs, networks, Redis persistence, and escalation timing.

**Exercise 10 — Lab failure drill.** On the test project, stop `cache` then call `/live` and `/ready`. Why do they return different responses? How do you recover safely?

**Exercise 11 — High-risk commands.** Why must `down --volumes`, `docker volume prune`, or `docker system prune -a` never appear under "try first on errors"?

**Exercise 12 — Post-release handover.** When bumping `RELEASE_ID=r1` to `r2`, what evidence must the deployer hand over besides `up -d` returning 0?

**Exercise 13 — Rollback.** Why can rolling back to image `r1` fail if `r2` altered schemas or job payloads? Who must participate in that decision?

**Exercise 14 — RACI.** Draft a RACI for releases, backup/restore, secret rotation, and incident response. Who is the single accountable (`A`) owner for each row?

**Exercise 15 — Shift handoff.** An incident remains open at shift end with an alert silenced. What must the outgoing responder record so the next shift doesn't miss it?

**Exercise 16 — Ownership transfer.** A new team adopts an app. Beyond the runbook, what must change across IAM, rosters, repo ownership, dashboards, and change approvals?

**Exercise 17 — `BLOCKED`.** Backups exist, yet no restore drill has passed. Should you sign `ACCEPTED` unconditionally? Draft a blocker record with owner and next action.

**Exercise 18 — Docs as code.** When a Compose override changes a port or healthcheck, how much drift can CI detect automatically, and what still needs human review/rehearsal?

**Exercise 19 — Never share secrets.** An operator pastes `docker inspect`, a token file, and a database URL into handover chat. What risks arise and how should this be handled as a security incident?

**Exercise 20 — Runbook freshness.** Propose a review cadence and update triggers across Engine/OS upgrades, images, schemas, secrets, owners, and postmortems.

**Exercise 21 — CI port collision.** Two CI jobs with different `-p` names both publish `127.0.0.1:8092`. Why do they still collide, and how do you write a cleaner CI override?

**Exercise 22 — Practical sign-off.** Design a 30–60 minute handover session on lab/staging where the recipient demonstrates inspection, triage, stop conditions, and escalation.

**Exercise 23 — Backups and recovery.** Why is a named volume not a backup? How should a runbook document RTO, RPO, backup IDs, and restore drills?

**Exercise 24 — Risk evaluation.** A service owner pushes for a fast handover before the recipient has secret-manager access or knows who owns the database. Do you mark `ACCEPTED` or `BLOCKED`, and who may formally accept residual risk?

### Lab Cleanup After Handover Practice

In `ops-handover-lab`, reuse the exact flags that started the stack:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  --profile test down
```

Standard `down` stops/removes project containers and networks while **preserving named volume `redis_data`**. `secrets/ops_token.txt` stays on the host; manage and clean up test tokens per workspace policy. Never pass `down --volumes` just to shut down the lab if data inspection is still needed. If an environment uses external volumes/networks, document their separate lifecycles in the runbook.

## 21. Key Takeaways

- **A runbook is an operational product with owners, revisions, and verified evidence**, never a scattered list of Docker commands.
- **Service owners, platform owners, data owners, security owners, and on-call have distinct duties**; establish explicit accountable roles, primary/backup contacts, and escalation paths.
- **Compose identity must be exact:** context/host, project name, `-f` order, `--env-file`, profiles, images/digests, and external resources.
- **Running does not equal healthy; healthy does not equal business-correct.** Combine health, smoke tests, metrics, and data checks.
- **Handover is a practical acceptance test**: recipients verify access, triage, backup/rollback limits, and sign `ACCEPTED`/`BLOCKED` based on evidence.
- **Provision secrets via IAM/vaults, never chat or runbooks**; keep tokens, personal emails, and private keys out of Docker labels.
- **Named volumes are not backups**; data-destructive actions, migrations, and restores require data owners, RTO/RPO checks, and formal approvals.
- **After releases, incidents, or on-call changes, update and publish the runbook.** Never leave "reviewed" docs carrying stale commands, ports, or owners.
- **Never assume `docker compose up -d` is zero-downtime**; any service intervention needs defined scope, post-change verification, and a realistic rollback plan.
