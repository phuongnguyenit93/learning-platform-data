# Post-Fix Verification and Saving Reproducers for Prevention

## 1. Applying a Fix Does Not Mean the Incident Is Resolved

A Docker container kept restarting, an API returned HTTP 503, a worker could not write to a volume, or a Compose service could not connect to its database. After an operator edits one configuration line, `docker compose up -d` succeeds and reports the container as `Up`. Can we declare the incident fixed?

**Not enough evidence.** A running container merely shows the process has not exited at the moment of inspection. The application may still be unready for requests, fail again minutes later, lose data on recreation, or keep misconfiguration on another node.

A rigorous incident workflow must answer three **separate** questions:

1. **Was the fix actually applied in the right place?** Are the image, Compose config, Docker context, container recreation vs. restart, volume permissions, and live environment aligned with the intended change?
2. **Is the error gone and business behavior restored?** Are there active tests, acceptance criteria, stability observation, and confirmation of zero regressions outside the fix scope?
3. **Can the team recognize and reproduce the failure next time?** Do you have before/after records, a *minimal reproducible example*, regression tests, runbooks, and preventive controls?

For instance, setting `restart: always` keeps a crashing API restarting, yet **proves nothing about fixing the crash bug**. Increasing `stop_grace_period` can eliminate exit 137 at shutdown, yet cleanup completion still needs verification. Recreating an empty volume can turn a container healthy while erasing critical data.

```mermaid
flowchart TD
    A["Detect symptom"] --> B["Record baseline + hypothesis"]
    B --> C["Controlled reproduction"]
    C --> D["Apply one evidence-backed change"]
    D --> E{"Confirm fix applied?"}
    E -->|"No"| D
    E -->|"Yes"| F{"Behavior + invariants + stability met?"}
    F -->|"No"| B
    F -->|"Yes"| G["Record before/after evidence"]
    G --> H["Save minimal reproducer"]
    H --> I["Add regression test / alert / runbook"]
    I --> J["Close incident with clear owner and criteria"]
```

Within **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, this discipline ties directly to Docker Engine, images, runtime configuration, networking, volumes, BuildKit, Compose, security, and resources. The goal is not memorizing one more debug flag—it is **proving remediation results and turning incidents into testable engineering assets**.

## 2. Distinguishing Symptom, Root Cause, Fix, and Prevention

Every incident spans at least four layers:

| Layer | Question | Illustrative Example |
|---|---|---|
| **Symptom** | What failure do users or systems observe? | `GET /ready` returns `503`; healthcheck `unhealthy` |
| **Root cause** | What condition produced the failure? | Service ran with `APP_MODE=broken` instead of `ready` |
| **Direct fix** | What change restored operation? | Fixed environment variable in Compose, recreated container |
| **Prevention** | What prevents recurrence or detects it earlier? | Config validation, CI `/ready` smoke test, health alerts |

Root cause is not always clear at service restoration time. During emergencies, a **mitigation** may reduce impact first, provided records clearly state "impact mitigated, root cause investigation ongoing" rather than claiming full resolution.

### 2.1. A True Fix Must Change the Fault Condition

Consider an image hitting `exec format error` on ARM64. Repeatedly restarting the container cannot fix an architecture mismatch. The fix could be publishing a proper `linux/arm64` multi-platform image or scheduling onto compatible nodes—verified via manifest inspection, node architecture, and real smoke tests.

Likewise, a `/data` bind mount failing writes due to UID/GID mismatch should not be "fixed" by switching the app to root, running `chmod 777` on the host directory, or enabling `privileged`. Those mask symptoms by degrading security. A proper fix preserves least privilege and verifies ownership/modes/mounts.

### 2.2. Define Acceptance Criteria Before Clicking "Resolved"

Strong criteria are **observable** and repeatable:

- API returns expected statuses/payloads on both business and readiness endpoints.
- Container runs the exact new image digest/config on the intended Engine/context.
- No abnormal restart count increases within a defined observation window.
- Healthcheck reports `healthy` where configured—not merely `Up`.
- Workers pull and acknowledge jobs per contract without duplicate side effects.
- Volume data remains intact, readable/writable with intended permissions, and survives recreation if required.
- Networking and TLS succeed from **actual clients/peers**, not only the operator's laptop.
- Security boundaries, secret scope, and user/capability limits were not silently weakened.

Observation duration, request counts, and pass criteria must fit **actual SLOs and workloads**, not an arbitrary single successful `curl`.

## 3. Lock Down a Baseline Before Changing Anything

A baseline documents the *pre-fix* state: symptoms, environment, configuration, timestamps, and known constraints. Without one, after recreating containers or rotating logs, it becomes hard to tell "the fix worked" from "the issue vanished randomly".

### 3.1. First Identify the Right Engine and Project

```bash
# Read-only; run with the exact context and -f/-p flags used in deployment.
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker compose ps -a
docker compose config --services
```

Never assume service name `api` maps uniquely across an organization. Compose projects can reuse service names, and a Docker CLI may point to a remote host. Use **identical `-f` and `-p` flags** across baseline, fix, and verification steps.

### 3.2. Capture State That Disappears Upon Recreation

```bash
# Run against the exact project under inspection.
docker compose ps -a
docker compose logs --timestamps --tail=100 api
docker compose images
docker compose config
```

`docker compose config` outputs the merged/interpolated config and **can expose sensitive secrets/variables**. Never paste raw output into public tickets. Retain only relevant redacted fields.

Useful baseline fields: image reference/digest, container ID, created/started timestamps, exit code, restart count, health status, mount paths/modes, ports, effective user, network endpoints, resource limits, and pending Compose/Dockerfile changes.

### 3.3. Why Timestamps and Scope Matter

If `connection refused` logged at 10:15, checking DNS/connectivity at 10:25 after a redeploy does not prove what happened at 10:15. Separate:

- **Detection time** and first observed failure timestamp.
- **Fix start/completion timestamps**.
- **Verification window** and monitoring duration.
- **Host, container ID, and image digest** before and after.
- **Timezone** across logs, metrics, and incident tickets.

Prefer ISO 8601 timestamps with timezone offsets, such as `2026-11-30T10:15:00+07:00`, instead of vague notes like "this morning". Clock synchronization allows matching Docker events, reverse proxy logs, metrics, and CI runs.

## 4. Verify Across Multiple Layers, Beyond `docker ps`

| Verification Layer | Observed Signal | Mistake to Avoid |
|---|---|---|
| **Engine/context** | Connected to the right Docker Server host and version | Verifying on laptop instead of remote daemon |
| **Release identity** | Image reference, digest, platform, config version | Same tag pointing to different bytes |
| **Container lifecycle** | `running`, exit code, restart count | Equating running container with ready app |
| **Process/application** | Readiness, responses, worker jobs, transactions | Health probe checking only process PID |
| **Network/TLS** | DNS, ports, routing, TLS/auth from real clients | Container-local curl instead of load-balancer path |
| **Storage/data** | Mounts, owner/mode, data presence, cross-recreate durability | Creating an empty volume and losing old data |
| **Performance/resources** | CPU, RSS, OOM, latency, error rate | Fixing crashes only to trigger throttling |
| **Security/operability** | UID/GID, capabilities, secret scope, log pipeline | Granting full root/host access just to "make it work" |
| **Regression/observability** | Automated tests, alerts, runbooks, stability over time | Closing incident with zero recurrence detection |

### 4.1. Container Running Differs from Application Ready

`docker compose ps -a` shows container state. With healthchecks, Docker may report `starting`, `healthy`, or `unhealthy`. Still:

- Lacking a healthcheck does not mean the app is healthy.
- A shallow healthcheck can pass green even while database transactions fail.
- `unhealthy` does not make Docker Engine restart a container under `restart: always` alone.
- `docker compose up --wait` (on supporting Compose versions) waits for Compose running/healthy status, **not full business validation**.

Readiness/health must reflect real capability: web servers serving traffic, queue consumers processing jobs, databases reading/writing/committing safely where authorized. Never run destructive write probes against a production database without safe test design.

### 4.2. Inspect Actual Container Image and Config

```bash
# Retrieve actual container ID for the service; POSIX shell example.
docker compose ps -a -q api

# Replace CONTAINER_NAME with the actual ID; do not run with placeholder text.
docker inspect CONTAINER_NAME \
  --format 'Id={{.Id}} Image={{.Image}} Started={{.State.StartedAt}}'

docker inspect CONTAINER_NAME \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'

docker inspect CONTAINER_NAME \
  --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'
```

`.Image` is the local Engine image ID/config digest; it **does not always match the registry manifest/index digest**. When auditing release artifacts, compare `docker image inspect`/`RepoDigests`, registry metadata, and provenance per policy.

### 4.3. Read Health Status and Logs at the Right Moment

```bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api

# Only if the container exists and defines a healthcheck.
docker inspect CONTAINER_NAME \
  --format '{{json .State.Health}}'
```

`Health.Log` can include probe output containing sensitive strings; redact before sharing evidence. Recreating a container resets health history, so capture baselines beforehand or extract them from log collectors.

### 4.4. Test the Real Connection Path

An API may answer `200` on `127.0.0.1` **inside the container** yet fail from a reverse proxy or user device. Distinguish:

```text
Inside container: 127.0.0.1:8080
Peer container:   http://api:8080  (same Docker network)
Host published:   http://127.0.0.1:18080 (if bound to loopback)
External client:  real ingress/proxy/load-balancer endpoint
```

Test only authorized endpoints using proper TLS and authentication; never bind `0.0.0.0:8080` on a production host just for quick testing. With a remote Docker context, `127.0.0.1` on your laptop is not localhost on the Engine host.

### 4.5. Verify Data and Security Invariants Hold

After fixing a permission or volume bug, check **both what should succeed and what must stay denied**. For example, worker UID 10001 can write `/data/uploads`, yet must not write `/etc` or secret paths. Run write checks only against test data in a lab or via safe non-destructive checks per production runbooks.

Fixing a permission bug by replacing `cap_drop: [ALL]` with `privileged: true` introduces severe risk. A sound fix documents that security controls remain intact or records approved exceptions.

## 5. Evidence Matrix: Before → After → Verdict

A structured record template:

| Criterion | Before Fix | After Fix | PASS Condition |
|---|---|---|---|
| Compose config | `APP_MODE=broken` | `APP_MODE=ready` | Resolved config matches intended project |
| Container identity | Container A, old config | Container B, new config | Evidence of recreate when env/image changed |
| HTTP readiness | `GET /ready → 503` | `GET /ready → 200` | Expected response/status and latency within threshold |
| Docker health | `unhealthy` | `healthy` | Probe meaningful and steady |
| Logs | Repeating error | Clean boot; original error gone | Not merely filtered out |
| Restarts/OOM | Restarts or OOMs seen | Zero abnormal growth in window | Observed across sufficient duration |
| Data persistence | Existing data present | Data preserved intact | No data lost to a fresh volume |
| Security | Non-root UID; read-only mount | Privileges not broadened | Security invariants preserved |
| CI regression | Missing detection test | Fails when misconfigured, passes fixed | Reproduces fail-before/pass-after |

**Passing one row does not pass the matrix.** Moving `unhealthy → healthy` while wiping data or exposing unintended ports fails incident closure.

When claiming "errors stopped", specify sample size and observation duration. "Zero errors in the last 5 log lines" is weak compared to "500 requests executed with zero 5xx over 15 minutes, zero restart increments, and unchanged data checksums"—when tailored appropriately to the workload.

## 6. What Must a Minimal Reproducer Contain?

A good *reproducer* is not a full production clone of data and configs. It is the **smallest runnable example preserving the fault mechanism** so anyone can execute it without guessing hidden preconditions.

### 6.1. Six Core Elements

1. **Goal:** which exact failure is reproduced, and what defines PASS/FAIL?
2. **Preconditions:** Docker Engine/Compose versions, OS/architecture, image/digest, required networks/volumes.
3. **Minimal files:** `compose.yaml`, stripped-down Dockerfile/code, synthetic data or non-sensitive configs.
4. **Ordered steps:** commands to create, verify, fix, and clean up; exact `-f`, `-p`, and Docker context.
5. **Actual vs. expected output:** exit codes, HTTP statuses, logs, health, and before/after container/image identity.
6. **Scope and guardrails:** never run on production, potential data side effects, network/registry dependencies, isolated cleanup instructions.

If someone merely "gets an error vaguely like DNS failing" without separating CI host DNS from container-internal DNS, the reproducer lacks precision.

### 6.2. Shrink Step by Step Without Changing Multiple Conditions at Once

Suppose production has 8 services, 4 volumes, and a reverse proxy. Suspecting an env-driven readiness bug, first strip down to **one minimal HTTP service** and one `APP_MODE` variable.

```text
Production stack (many services)
       ↓ preserve the exact symptom
One service + healthcheck + env
       ↓ drop unnecessary dependencies
Two Compose files + minimal app
       ↓ verify: fails before, passes after
Stable and safe reproducer
```

Shrinking must **keep the triggering factor**. If a bug only manifests on a bind mount under SELinux enforcing, removing the mount or moving to Docker Desktop destroys the fault mechanism, leaving the reproducer unrepresentative.

### 6.3. Reproducers Must Never Contain Production Secrets

Before saving a reproducer into a repository or ticket:

- Replace passwords, tokens, private keys, TLS keys, and cloud credentials with dummy values.
- Replace customer data with synthetic fixtures; never commit raw production database dumps.
- Mask internal hostnames/IPs where policy requires; represent topology with generic labels.
- Never paste raw `docker inspect`/`docker compose config` containing sensitive `Env`, mount paths, or labels.
- Never mount the Docker socket or sensitive host paths just to "mimic production".
- If sensitive data ever entered logs/artifacts, follow incident disclosure rules and rotate/revoke exposed credentials.

**Minimizing means minimizing the fault mechanism, never minimizing security controls.**

## 7. Lab A — Reproducing a Running Yet Unready Application

This lab uses a tiny Python HTTP service, a public image, and Docker Compose. We inject an intentional fault: `APP_MODE=broken`, making `/ready` return HTTP 503 while the Python process stays alive and `/live` returns 200.

We then apply an override setting `APP_MODE=ready`, **recreate the container**, and prove the endpoint transitions to 200 alongside `healthy` status. This exercise uses no production databases, Docker socket mounts, or host privileges.

### 7.1. Environment Setup and Safety Boundaries

Prerequisites: Docker Engine running Linux containers with the Docker Compose plugin; permission to pull `python:3.13-alpine` if not cached locally. Use a fresh directory and project name `verify-fix-lab` **only if unused by others**. Host port `18080` must be free; if occupied, pick another port and adjust `curl` commands consistently.

```text
verify-fix-lab/
├── app.py
├── compose.yaml
└── compose.fixed.yaml
```

No custom image build is needed because the app uses Python's standard library mounted read-only. Commands below use POSIX shell syntax; on Windows PowerShell, invoke `curl.exe` instead of the `curl` alias for equivalent flags.

### 7.2. Create `app.py`

```python
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODE = os.environ.get("APP_MODE", "broken")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            code, message = 200, "live\n"
        elif self.path == "/ready":
            if MODE == "ready":
                code, message = 200, "ready\n"
            else:
                code, message = 503, "not ready\n"
        else:
            code, message = 404, "not found\n"

        payload = message.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
print("boot: APP_MODE=" + MODE, flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Two endpoints serve distinct purposes:

- `/live`: always returns `200` when the server processes requests, illustrating basic *liveness*.
- `/ready`: returns `200` only when `APP_MODE=ready`, otherwise `503`, illustrating *readiness*.

In real services, readiness may check DB/cache/queue connectivity and drain state, though healthchecks **must avoid risky side effects**. This lab uses a simple environment flag for deterministic reproduction.

### 7.3. Create `compose.yaml` — Intentional Misconfiguration

```yaml
name: verify-fix-lab

services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - type: bind
        source: ./app.py
        target: /app/app.py
        read_only: true
    environment:
      APP_MODE: "broken"
    ports:
      - "127.0.0.1:18080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).close()"
      interval: 4s
      timeout: 2s
      start_period: 3s
      retries: 2
    restart: "no"
```

`read_only: true` on the bind mount protects only the **source file**, without marking the entire container root filesystem read-only. `ports` binds strictly to host loopback to avoid exposing the demo externally. The healthcheck uses Python `urllib`: HTTP 503 raises an exception, exiting non-zero so Docker marks the container `unhealthy` after retries fail.

### 7.4. Create `compose.fixed.yaml` — Minimal Fix Override

```yaml
services:
  api:
    environment:
      APP_MODE: "ready"
```

This is an override file, not a standalone Compose stack. Passing `-f compose.yaml -f compose.fixed.yaml` in sequence merges the definitions so `APP_MODE` from the latter overrides the former.

**Keep the exact same project name** across versions for valid comparison. Commands below explicitly pass `-p verify-fix-lab` to prevent accidentally altering another project if run from a different path.

### 7.5. Preflight Before Creating Containers

```bash
docker context show
docker compose version
docker compose -p verify-fix-lab -f compose.yaml config
docker compose -p verify-fix-lab -f compose.yaml ps -a
```

Inspect resolved config after interpolation, verifying `APP_MODE: broken`, `app.py` mount path, and host port. Confirm no unrelated project/port collides before proceeding. `docker compose config` validates/normalizes YAML only; **it does not prove a running container matches it**.

### 7.6. Launch Broken Baseline and Capture State

```bash
docker compose -p verify-fix-lab -f compose.yaml up -d
docker compose -p verify-fix-lab -f compose.yaml ps -a
docker compose -p verify-fix-lab -f compose.yaml logs --tail=40 api

# On a host with local Engine / Docker Desktop port mapping:
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
```

Expected responses:

```text
GET /live  -> HTTP 200, body "live"
GET /ready -> HTTP 503, body "not ready"
```

Note that `curl -i` prints the HTTP status yet **does not automatically return a non-zero shell exit code on 503**. To fail CI on HTTP errors, pass `curl -f`/`--fail` or assert status explicitly. "Curl exited 0" does not prove the API is ready.

Healthchecks run periodically; right after `up`, status may read `health: starting`. After enough failed probes, Docker reports `unhealthy`:

```bash
docker compose -p verify-fix-lab -f compose.yaml ps -a
docker compose -p verify-fix-lab -f compose.yaml logs --timestamps --tail=50 api
```

If still `starting`, wait through the configured probe interval rather than assuming a few milliseconds suffice. Here the container stays `Up` while health reads `unhealthy`—precisely the symptom to prove.

### 7.7. Save Pre-Fix Evidence

```bash
# Read-only commands scoped strictly to the lab project.
docker compose -p verify-fix-lab -f compose.yaml ps -a -q api

# POSIX shell. Verify the command above returned a container ID first.
docker inspect "$(docker compose -p verify-fix-lab -f compose.yaml ps -a -q api)" \
  --format 'ID={{.Id}} Status={{.State.Status}} Image={{.Image}}'

docker inspect "$(docker compose -p verify-fix-lab -f compose.yaml ps -a -q api)" \
  --format 'Health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}'
```

Record the container ID, `APP_MODE=broken` in the **lab** config, HTTP `200/503`, and health status after probes settle. In production tickets, never attach raw `docker inspect` JSON because `Env` may hold secrets.

## 8. Lab B — Applying a Fix and Proving All Three Conditions

The lab fault has an established cause: `APP_MODE` is not `ready`. The fix is **updating the service environment configuration and recreating the container**, not re-running `curl` until luck gives 200.

### 8.1. Inspect the Logical Compose Diff

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml \
  -f compose.fixed.yaml \
  config
```

Before applying, confirm the merged config shows `APP_MODE: ready` while image, mounts, healthcheck, and host port remain unchanged. Redact any real secrets if adapting this for production.

### 8.2. Apply with `up -d`, Not Just `restart`

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml \
  -f compose.fixed.yaml \
  up -d
```

Detecting the service config change, Compose **recreates the container** with the new environment. Merely running `docker compose restart api` against the existing container **does not apply YAML `environment` edits**; restart just stops and starts the existing container.

Verify inside the running container:

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml ps -a

docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml exec -T api \
  python -c 'import os; print(os.environ.get("APP_MODE"))'
```

Output must print `ready`. Do not stop at reading YAML files; prove **the process inside the new container** received the fixed value.

### 8.3. Test Fixed Behavior

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready

# Exits non-zero if HTTP >= 400; suitable for smoke checks.
curl -fsS http://127.0.0.1:18080/ready
```

Expected results:

```text
GET /live  -> HTTP 200, body "live"
GET /ready -> HTTP 200, body "ready"
curl -fsS  -> exit code 0
```

Next monitor healthcheck status:

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml ps -a

docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml logs --timestamps --tail=60 api
```

Health transitions to `healthy` once probes succeed. If HTTP returns 200 yet health stays `unhealthy`, verify **which endpoint the healthcheck actually hits**, whether the probe tool exists in the image, and whether recreation succeeded. Never delete healthchecks to hide discrepancies.

### 8.4. Compare Before/After Container Identity

Compare the current ID against the ID recorded in Section 7.7:

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml ps -a -q api
```

The ID changes upon container recreation. **Never treat a changed ID as sole proof of success**: the API must still serve 200 with healthy logs and probes. Conversely, fixes not requiring recreation (such as updating an external network ACL) leave the container ID unchanged while still resolving the issue.

### 8.5. Verify No Other Requirements Regressed

Lab invariants to confirm:

- `/live` still returns HTTP 200.
- `/ready` returns HTTP 200 rather than 503.
- Host port stays bound strictly to loopback `127.0.0.1:18080`.
- Source file remains mounted read-only.
- No secrets, extra data volumes, or Docker socket access were added.
- Healthcheck reflects genuine readiness and stays healthy across the observation window.

This demonstrates **testing both the fix and invariants that must stay untouched**. In production, derive invariants from service contracts, security posture, and data integrity rules.

## 9. Lab C — Regression Testing in an Isolated Environment

A reproducer is truly valuable when it **fails if the bug returns and passes once the fix is reapplied**. Run fault-recreation steps strictly inside an isolated lab project; **never break production configs** to "verify a regression test".

### 9.1. Revert the Lab Back to the Faulty State

```bash
# Omit the override file: APP_MODE reverts to "broken".
docker compose -p verify-fix-lab -f compose.yaml up -d

curl -i http://127.0.0.1:18080/ready
```

Compose detects `APP_MODE` shifting from `ready` back to `broken` and recreates the container. `curl -i` should return 503—an **intended negative test**, not a live incident.

### 9.2. Reapply the Fix

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml up -d

curl -fsS http://127.0.0.1:18080/ready
```

Once fixed, the test passes again:

```text
Before fix: /ready = 503   → FAIL (reproduces fault)
After fix:  /ready = 200   → PASS (verifies fix)
Revert lab: /ready = 503   → FAIL (catches regression)
Re-fix:     /ready = 200   → PASS (confirms recovery)
```

In real systems, **not all root causes toggle via one env var**. Data races, OOMs, network partitions, and expired certificates require controlled environment simulation and careful evidence capture when reproduction is probabilistic.

### 9.3. Scoped Cleanup

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml down
```

This lab defines no data-bearing named volumes, so `-v` is unneeded. `down` removes project containers and networks per Compose semantics while leaving `app.py`, `compose.yaml`, and `compose.fixed.yaml` untouched on the host.

Never run `docker system prune` or delete images/containers belonging to other work as "exercise cleanup".

## 10. Summarizing the Lab as a Mini Incident Record

| Field | Lab Value |
|---|---|
| Scope | Project `verify-fix-lab`, service `api`, Linux container |
| Symptom | Process running; `/live` 200; `/ready` 503; health `unhealthy` after probes |
| Triggering mechanism | `APP_MODE=broken` at process startup |
| Hypothesis | Readiness depends on env value, independent of liveness |
| Fix | Compose override `APP_MODE=ready` + `up -d` recreate |
| Fix-applied evidence | `exec` reads `APP_MODE=ready`, updated container ID/config |
| Behavior evidence | `/ready` 200, `curl -fsS` exit 0, health `healthy` |
| Negative regression | Dropping override returns `/ready` to 503 in lab |
| Prevention | Config validation, readiness smoke test, CI fail on HTTP 503 |
| Cleanup | `docker compose down` scoped to the lab project |

**Do not equate this clean toggle with all production recoveries:** a wrong env var is an ideal teaching case. In production, also investigate how the bad variable entered deployment (config drift, templates, secret managers, pipeline overrides), rather than only patching one host.

## 11. Documenting Reproducers as Reusable Engineering Records

Never close an incident with a vague chat note saying "fixed now". Good records enable teammates to **re-run the test**, **understand why it broke**, and **know how regressions are caught**.

### 11.1. Incident Reproducer Template

```markdown
# INC-EXAMPLE: API running yet readiness returns HTTP 503

## Scope
- Service: api; Compose project: verify-fix-lab
- Environment: Linux container, Docker Engine + Compose plugin
- Impact: readiness fails; service receives no traffic
- Timestamp: record ISO 8601 timestamp with timezone on real runs

## Faulty Behavior
- GET /live: HTTP 200
- GET /ready: HTTP 503
- Docker health: unhealthy after probe retries

## Reproduction Steps
1. Open the directory containing app.py, compose.yaml, and compose.fixed.yaml.
2. Verify Docker context, port 18080 availability, and project name.
3. Start Compose with compose.yaml only.
4. Call /live and /ready; inspect logs and health.

## Confirmed Cause
- APP_MODE=broken was injected at container creation.
- Readiness requires APP_MODE=ready.

## Fix
- Apply compose.fixed.yaml overriding APP_MODE.
- Run docker compose up -d with both files to recreate.

## Verification Criteria
- APP_MODE=ready inside the new process.
- /live remains 200; /ready becomes 200.
- Health reports healthy; no known regressions introduced.

## Prevention
- Validate config in CI.
- Smoke-test /ready post-rollout.
- Retain negative regression test and runbook.

## Limitations
- Applicable only within an isolated lab project.
- Contains no database, production data, or live tokens.
```

This is a **documentation template**, not auto-generated incident output. In real projects, replace placeholders with redacted real evidence linked to exact tickets, PRs, and commits.

### 11.2. Always Capture Inputs, Actions, and Outputs

A useful reproducer follows a clear structure:

```text
Inputs:
  compose.yaml, override, app.py, image reference,
  Engine/Compose versions, platform, non-sensitive vars.

Action:
  Preflight → start broken → test fail → apply fix → test pass.

Outputs:
  HTTP codes, health, container/config identity, timestamps, and logs.

Cleanup:
  Clean only the lab project; leave unrelated resources intact.
```

If a test relies on host ports, DNS, or external volumes, list every precondition and check method. A reproducer depending on "machine A already had a file from last month" without instructions to generate it is not self-contained.

### 11.3. Distinguish Field Artifacts from Reproducers

| Artifact Type | Purpose | Appropriate Contents |
|---|---|---|
| **Evidence snapshot** | Prove failure state at incident time | Timestamps, redacted logs, targeted inspect fields, metrics |
| **Minimal reproducer** | Recreate fault mechanism in isolation | Minimal Dockerfile/Compose/code/synthetic data and steps |
| **Regression test** | Catch reintroduction automatically | Explicit exit-code assertions repeatable in CI |
| **Runbook** | Guide triage and recovery | Triggers, owners, checks, approved fixes, rollback |
| **Post-incident review** | Organizational learning and prevention | Timeline, root cause, contributing factors, action items |

A production outage involving random traffic or race conditions may resist full local replay. In those cases, **preserve both field evidence and a reproducer covering the core mechanism**, without falsely claiming total simulation.

## 12. Building a Safe, Consistent, Traceable Evidence Packet

### 12.1. What to Record

A solid evidence packet typically includes:

- Incident ID, environment, owner, and timezone-aware timestamps.
- Release references: image repository, digest, source commit, Compose/Git revision.
- Docker Engine/client versions, OS/architecture, Compose version.
- Before/after container/service snapshots: IDs, start times, exit/restart/health states.
- **Targeted and redacted** config excerpts: logging, mounts, networks, resource limits, image refs.
- Test commands, exit codes, HTTP statuses, and expected outcomes.
- Metrics across both the outage and stabilized periods.
- Applied changes: commit, PR, IaC diff, ticket approval, executor.
- Rollback test outcomes or rollback trigger criteria, where applicable.

Link every record via **incident ID, release digest, timestamps, and test run IDs** rather than dumping unlabeled screenshots.

### 12.2. Selective Read-Only Evidence Commands

```bash
# Run only on the right project/context; never auto-upload raw outputs.
docker context show
docker version
docker compose version
docker compose ps -a
docker compose images
docker compose logs --timestamps --tail=80 api
```

For an actual container:

```bash
docker inspect CONTAINER_NAME \
  --format 'ID={{.Id}} Image={{.Image}} Started={{.State.StartedAt}}'

docker inspect CONTAINER_NAME \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'

docker inspect CONTAINER_NAME \
  --format 'OOMKilled={{.State.OOMKilled}}'
```

Replace placeholders with verified targets; never run `inspect` on an empty ID after `down`. If an image was retagged or the local store only holds a config digest, cross-check registry digests rather than treating `.Image` as full release identity.

### 12.3. Redact Sensitive Data by Source, Not Just Searching "password"

| Source | Potential Exposure | Handling |
|---|---|---|
| `docker inspect` | `Env`, mounts, labels, internal registry paths | Extract specific fields instead of sharing full JSON |
| `docker compose config` | Environment vars, interpolated credentials | Sanitize or extract only non-sensitive diffs |
| `docker logs` | Authorization headers, tokens, customer PII | Redact before attaching to tickets |
| HTTP traces | Cookies, access tokens, query strings | Strip or replace with synthetic data |
| Network/TLS dumps | Hostnames, cert chains, org identifiers | Classify and restrict viewer access |
| Volume snapshots | App data, PII, DB credentials | Use dummy data in reproducers; govern prod snapshots separately |
| Build provenance/SBOM | Internal CI paths, repo URLs, build args | Assess sensitivity and sharing scope |

Never attach **real private keys, live tokens, or unredacted database dumps** into tickets or lab repositories. If an incident exposed credentials, rotate/revoke them per security policy rather than merely deleting evidence files.

### 12.4. Metadata on Evidence Integrity

Redacted logs no longer match the original raw bytes. You can store the **original copy under restricted access** alongside a redacted shareable copy, recording redaction actions, creation timestamps, and file checksums/signatures if audits require them.

Checksums detect tampering after storage, **yet do not prove logs originated from a trustworthy source**. Maintain access controls, provenance tracking, and chain-of-custody suited to incident severity.

### 12.5. Retention and Access Control Rules

Do not retain all logs forever. Align retention with incident severity, compliance/internal policies, and data protection rules. Records must support regression investigation without leaking sensitive production data into broad repositories.

## 13. Turning Verification Steps into CI Regression Tests

Lessons buried in a wiki are easily forgotten. Whenever a failure is machine-testable, turn its PASS condition into an **exit-code assertion** executed whenever relevant images, Compose files, or configs change.

### 13.1. Tests Must Fail When the Bug Is Present

In our lab, this fails when `/ready` returns 503:

```bash
curl -fsS http://127.0.0.1:18080/ready
```

Conversely, `curl -i` prints the response and exits 0 even on 503. Treating a zero exit from `curl -i` as CI PASS produces a **false positive**.

Useful assertion types:

- HTTP status, response schema, and latency within bounds.
- Process exit 0 for success cases or expected non-zero status for negative tests.
- Zero restart loops and healthy probe state.
- Preserved data/checksum/transaction invariants.
- Disallowed actions remain denied.

### 13.2. Example CI Script Validating the Fixed Config in Isolation

Assuming the three lab files from Section 7 exist:

```sh
#!/bin/sh
set -eu

# Run only on an authorized CI runner/test Engine.
# Confirm host port 18080 is not used by another concurrent job.
PROJECT=verify-fix-ci

cleanup() {
  docker compose -p "$PROJECT" \
    -f compose.yaml -f compose.fixed.yaml down
}
trap cleanup EXIT

docker compose -p "$PROJECT" \
  -f compose.yaml -f compose.fixed.yaml \
  config --quiet

# Requires a Compose version supporting --wait/--wait-timeout.
docker compose -p "$PROJECT" \
  -f compose.yaml -f compose.fixed.yaml \
  up -d --wait --wait-timeout 60

# Probe inside the container to avoid relying on remote daemon localhost.
docker compose -p "$PROJECT" \
  -f compose.yaml -f compose.fixed.yaml \
  exec -T api python -c \
  'import urllib.request; r=urllib.request.urlopen("http://127.0.0.1:8080/ready", timeout=3); assert r.status == 200; r.close()'
```

This script illustrates test logic; it requires a compatible runner, Docker/Compose versions, and image pull access. It **does not test the external reverse proxy/end-user path**; add end-to-end ingress checks if ingress posed part of the risk.

In CI runners running parallel jobs, **never share fixed host port 18080** on one daemon; use isolated runners/Engines or dynamic port allocation and query the assigned port. Unique project names isolate containers/networks, **not host ports**.

### 13.3. Should Negative Tests Run Directly in Production Deploy Pipelines?

Never deploy a broken config to production just to confirm a check catches it. Instead:

1. Run an isolated test suite on a dedicated lab/CI Engine using `APP_MODE=broken` to assert HTTP 503.
2. Run a separate suite with `APP_MODE=ready` to assert HTTP 200.
3. Promote to production only after gates pass.

Logic pattern for negative/positive pairs:

```text
Given: APP_MODE=broken
When:  GET /ready
Then:  HTTP status must equal 503

Given: APP_MODE=ready
When:  GET /ready
Then:  HTTP status must equal 200
```

This verifies that the **test oracle separates both states**. It does not replace business-contract, load, data-integrity, or failover tests where incidents involve those layers.

### 13.4. Avoiding Flaky Tests and Arbitrary Sleeps

Common causes of flaky CI tests:

- Guessing readiness with `sleep 2`.
- Using `curl -i` without asserting HTTP status.
- Pinning mutable tags whose bytes drift across runs.
- Colliding host ports or project names across parallel jobs.
- Unpinned Docker contexts/builders.
- Depending on uncontrolled external networks, DNS, registries, or services.
- Skipping cleanup when a script exits early.

Prefer **bounded health/readiness polling** with timeouts, diagnostic logging on timeout, and `trap`-based cleanup. Pin reviewed image digests for critical tests and address services via Compose DNS names rather than ephemeral container IPs.

### 13.5. Measuring Test Effectiveness

A regression test proves its worth when it:

1. **Failed** on the reproduced fault or equivalent broken fixture.
2. **Passed** on the fixed artifact/config.
3. Requires zero undocumented manual tweaks.
4. Runs reliably in CI with clear failure diagnostics.
5. Guards a durable behavioral contract rather than a brittle log-line match.

A test that only ever passes without once proving it **catches the target bug** provides weak assurance.

## 14. Post-Fix Verification Patterns for Common Docker Failure Groups

Pick **observables** matching the root mechanism. "Container is running" is too weak a signal for most complex outages.

### 14.1. Crash Loops or OOM Kills

**Symptom:** container cycles `exited → restarting`, exit code 137, or unexpected terminations.

Inspect:

```bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api

# With actual container ID:
docker inspect CONTAINER_NAME \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}'
```

**Verify after fix:**

- Crash/OOM trigger actually changed per hypothesis: memory leak, resource cap, signal handling, or config fault?
- Container runs with the updated image/resource limits?
- Restart count stays flat across a meaningful observation window?
- Workload recovers without pushing error rates, latency, or CPU throttling over threshold?
- Zero lost jobs, requests, or data?

Setting `restart: "no"` stops restart loops **without curing the crash**; the container merely stops after its first failure. Raising memory limits without diagnosing a leak likewise only delays the next crash.

Exit 137 indicates `SIGKILL`, which **does not automatically prove OOM**: exceeding `stop_grace_period` or manual kills also send `SIGKILL`. Correlate `OOMKilled`, memory metrics, Docker events, and host logs.

### 14.2. DNS, Networking, and Port Publishing Errors

**Symptom:** service A cannot reach B, or container-local curls work while host/proxy calls fail.

Trace each segment:

```text
Process A → DNS / service name → Docker network → B:port
Host client → published host port → container:port
External client → ingress/TLS → host/service route → container:port
```

**Verify after fix:**

1. Both services sit on the exact intended Docker network, not just matching names in YAML.
2. Process B listens on the right interface/port; binding `127.0.0.1` inside B rejects connections from A.
3. DNS/service discovery resolves **from inside container A**, not solely on the Docker host.
4. End-to-end TCP/TLS/auth succeed along the actual application path.
5. Database ports were not accidentally bound to `0.0.0.0` or firewall rules widened during testing.
6. Retest after container recreation/restart because container IPs can change.

In Compose, use service names on shared networks rather than hardcoded container IPs. A passing `ping` proves nothing about HTTP routes, TLS, certificates, or auth.

### 14.3. Bind Mount, Named Volume, and File Permission Errors

**Symptom:** `Permission denied`, missing data after recreate, or process unable to locate expected files.

Inspect:

```bash
docker volume ls
docker volume inspect VOLUME_NAME
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'

# When container is running and path exists:
docker exec CONTAINER_NAME id
docker exec CONTAINER_NAME ls -ldn /data
```

**Verify after fix:**

- Mount source/target point to intended paths on the right Docker Engine/context?
- Is it the original volume holding required data rather than a brand-new empty one?
- Do UID/GID, ACLs, read-only flags, mount drivers, and host LSM policies permit **exact** required operations?
- Are existing data or backups intact with expected checksums/counts/ownership?
- Does persistent data survive container recreation per runbook?
- Do paths that must stay non-writable remain restricted?

Never run `docker compose down -v` to "reset the volume" without verifying data ownership/retention. Many times, a container starting cleanly on a newly wiped volume is a **catastrophic data-loss regression**.

### 14.4. Image Pull, Architecture Mismatch, or Mutable Tag Drift

**Symptom:** `manifest unknown`, `unauthorized`, `x509`, `exec format error`, or identical tags behaving differently across nodes.

**Verify after fix:**

- Registry, repository, tag, and digest match the release record?
- Auth token scopes grant only required `pull` access, not admin privileges?
- Docker daemon and BuildKit builders trust legitimate CAs without disabling TLS verification?
- Platform manifests cover node architectures?
- Deployed image digest matches the tested, approved digest?
- Build provenance, signatures, and SBOMs verify per release policy?

Never swap to `latest` or add `insecure-registries` just to make a pull succeed. Pulling a different artifact that happens to start fails acceptance criteria.

### 14.5. Healthcheck or Service Readiness Errors

**Symptom:** container `Up` while Docker reports `unhealthy`, or green health while users hit errors.

**Verify after fix:**

- Probe executes inside the newly recreated container against the right command/path/port?
- `start_period`, `interval`, `timeout`, and `retries` match real startup times and CPU/memory caps?
- Readiness and liveness stay distinct: being alive does not prove dependency readiness.
- APIs/workers/DBs satisfy business checks beyond the probe itself?
- Probe introduces zero data mutations or dangerous side effects?
- Restart policies do not obscure hidden crash loops?

Changing a healthcheck from `/ready` to `/live` to turn status green destroys dependency monitoring. Evaluate every probe change against the service readiness contract.

### 14.6. BuildKit Cache or Stale Dockerfile Errors

**Symptom:** source edits compile yet running containers execute stale code; build cache or context dropped files.

**Verify after fix:**

- Build context and `.dockerignore` include all required inputs?
- `COPY` and multi-stage steps pull from the intended files/stages?
- New image digest/tag was published and the running container actually recreated with it?
- Rebuilds reproduce cleanly from pinned source/lockfiles/base images?
- Root cache-key or missing-input bugs were fixed rather than permanently disabling cache?

Using `--no-cache` during debugging is an **investigative step**; do not mandate cacheless production pipelines forever. Identify why cache invalidation missed inputs and test the built artifact.

### 14.7. Docker Daemon Settings Errors

**Symptom:** Engine fails to start after editing `daemon.json`, or logging/network defaults appear ignored.

**Verify after fix:**

- Edited config file matches the active host, Engine mode, and `--config-file` path?
- JSON syntax and `dockerd --validate` passed on a supporting Engine version?
- No conflicts exist between CLI daemon flags and `daemon.json`?
- `docker info` and the service manager reflect updated settings?
- **Newly created** containers pick up creation-time defaults?
- Existing workloads experienced no unexpected disruption, network shifts, or lost logs?

Never restart the Docker daemon in production merely to inspect a `docker info` change. Require a maintenance window, baseline, and rollback plan; many settings do not hot-reload.

## 15. Handling Hard-to-Reproduce Bugs: Races, Intermittent Faults, and Environment Sensitivity

Not every outage looks like `APP_MODE=broken`. Some strike only under heavy concurrency, on one specific node, with a certain kernel version, or during brief network jitter.

### 15.1. Reproduce the *Mechanism*, Not Just the Error String

Suppose an incident logged `context deadline exceeded`. Making an endpoint `sleep` forever reproduces that timeout string, yet **proves nothing** about whether production failed from DNS, TLS, firewall drops, pool exhaustion, CPU throttling, or downstream overload.

Document in the reproducer:

- Required conditions: concurrency, network delay, CPU/memory limits, image versions.
- Trigger: sequence of steps, timing, and load level.
- Observables: client vs. server symptoms and failing phase.
- Control comparison: re-run altering **only one variable**.
- Reproduction rate: e.g., fails 7/10 runs in test rather than claiming 100%.

Preserve event sequences, timestamps, and instrumentation for race conditions. Use **scoped, authorized fault injection** in dedicated sandboxes rather than throttling production traffic.

### 15.2. Make Tests Independent of Ephemeral IPs and Arbitrary Timings

Prefer:

- Docker Compose service names instead of container IPs.
- Approved immutable image digests instead of mutable tags.
- Synthetic test fixtures with recorded seeds/inputs.
- Bounded readiness/health polling rather than fixed `sleep` delays.
- Unique project names and isolated/dynamic ports for parallel CI runs.
- Project-scoped cleanup instead of Engine-wide `prune`.

**Repeatable** does not require identical PIDs, timestamps, or container IDs. A reproducer must reliably trigger the **behavioral fault contract**, normalizing or capturing random metadata.

### 15.3. Distinguish "Did Not Reproduce" from "Proven Fixed"

A 1-in-10,000 race cannot be declared fixed after 20 clean post-fix requests. Match verification rigor—load testing, telemetry, and observation windows—to the risk profile.

If a bug resists reproduction, honestly record **NOT REPRODUCED** alongside exact attempted conditions rather than treating a guess as confirmed fact. Keep the incident mitigated/monitored with enhanced telemetry and schedule follow-up reviews with owners.

## 16. End-to-End Fix–Verify–Prevent Workflow for Teams

| Phase | Actions | Exit Gate |
|---|---|---|
| **P0. Triaging** | Assess impact, severity, owner, deadline, and containment | Clear incident scope |
| **P1. Baseline** | Lock timestamps, Engine/context, versions, containers, logs, metrics | Sufficient pre-fix comparison data |
| **P2. Hypothesis** | State fault mechanism, falsification criteria, target signals | Beyond guessing from one error string |
| **P3. Reproduce** | Minimize conditions in sandbox; record actual/expected | Fault reproduced or limits documented honestly |
| **P4. Fix** | Apply minimal change, review impact, ensure backup/rollback | Fix deployed to target environment |
| **P5. Verify** | Validate behavior, release/config identity, data/security invariants | Acceptance criteria met |
| **P6. Observe** | Monitor under realistic load and risk window | Zero recurrence within bounds |
| **P7. Prevent** | Save MRE, regression tests, alerts, and runbook | Action items assigned to owners |
| **P8. Close** | Link evidence, rollback notes, outcomes, lessons learned | No unresolved critical blockers |

### 16.1. Change One Variable per Hypothesis Whenever Possible

Changing the image, DNS, memory cap, user, port, and healthcheck simultaneously makes it impossible to tell which fix worked. In sandboxes, adjust **one relevant variable** per hypothesis and check diffs. In production emergencies requiring multi-part recovery, explicitly **document the limit on root-cause certainty**.

### 16.2. Prepare Rollback Triggers in Advance

Define clear rollback triggers such as:

- Post-deploy error rate or latency exceeding approved thresholds.
- Ongoing container restarts or OOM kills.
- Unexpected data integrity anomalies or permission regressions.
- Green health probes paired with failing business smoke checks.
- Discovering the fix requires over-broad privileges.
- Release identity or image digest mismatches.
- Collateral failures in dependent services outside change scope.

Rolling back an image/config does not automatically reverse database schema or volume format migrations. Stateful upgrades need backward compatibility and verified backup/restore plans rather than simply running `docker compose up -d` on an old tag.

### 16.3. Never Close an Incident Solely Because "No Alerts Fired"

Alerts can be silenced, miscalibrated, starved of metrics, or broken alongside the monitoring agent. Verification demands **positive behavioral and data evidence** corroborated by healthy telemetry.

### 16.4. Approval Scope and Clear Ownership

Depending on org boundaries, someone authorized to edit Compose YAML may lack permission to touch firewalls, registry credentials, daemon configs, or volumes. Runbooks should specify:

- Who investigates and who deploys fixes?
- Who signs off that business behavior recovered?
- Who decides and executes rollbacks?
- Who archives evidence and adds regression tests/alerts?
- Who tracks post-incident follow-ups after closure?

Never treat reproduction/testing as justification to bypass access controls or expose private registries/production volumes broadly.

## 17. Troubleshooting When "The Fix Was Applied Yet Tests Still Fail"

| Symptom | Hypothesis | Check Next |
|---|---|---|
| YAML updated yet app sees old env | Container was only `restart`ed, not recreated | `docker compose config` + inspect/exec env on live container |
| `up -d` succeeded yet `/ready` stays 503 | Process runs, dependency/config still unready | `/ready`, logs, healthcheck, backend dependencies |
| `docker ps` shows `Up` yet health `unhealthy` | Periodic healthcheck failing | Inspect `Health.Log`, probe command/port, timings |
| Container curls 200 locally, host fails | Port binding, interface (`127.0.0.1`), or firewall | Compose ports, app bind address `0.0.0.0`, host path |
| Host succeeds, external users still get 502 | Ingress/TLS/upstream routing mismatch | Test real ingress route, proxy logs, upstream config |
| Same tag behaves differently on two nodes | Mutable tag drifted or different CPU arch | Registry digest/index, platform manifest, live config |
| New volume allows writes yet old data gone | Fix pointed to a fresh empty volume | Inspect mounts, exact volume name, backups, original data |
| Changing UID fixes writes yet leaks secrets | Fix broadened permissions overly widely | UID/GID, ACLs, read-only mounts, secret scope |
| Exit 137 keeps returning | OOM, `SIGKILL` at stop timeout, or external kill | `OOMKilled`, stop timing, metrics, kernel/daemon logs |
| Retry fixes a pull manually yet CI still fails | Runner-specific rate limits, CA trust, network, or tokens | Compare runner/builder context, logs, credentials |
| Image digest check fails | Store holds local ID differing from registry digest or wrong artifact | Compare `RepoDigests`, registry index/manifest, platform |
| Regression test flakes pass/fail | Port collision, race, fixed sleep, external service | Test isolation, bounded waits, fixtures, fail artifacts |
| Tests pass yet production still fails | MRE omitted real trigger or scope too narrow | Identify missing precondition, expand integration/load checks |
| Logs rotated, pre-fix evidence gone | Captured too late or short retention | Central logging, timestamped baseline, adequate retention |
| `docker compose logs` shows nothing | Different log driver, unbuffered/buffered stdout, wrong container | Inspect `LogConfig`, collector, verified container ID |
| Cannot reproduce real outage | Intermittent race or kernel/network/load skew | Log `NOT REPRODUCED`, enhance telemetry, diff environments |
| CI turns red right after adding test | Broken assertion, fixture, or missing platform | Confirm negative test fails for the right reason before fixing |
| Fixing one service breaks another | Shared volume/network/secret or rollout ordering | Inventory consumers, test neighbors, keep rollback ready |

### 17.1. When Health Remains `starting`

Do not declare failure within milliseconds of startup. Review `start_period`, `interval`, `timeout`, `retries`, and container logs. In CI scripts, use bounded polling or `docker compose up --wait --wait-timeout` where supported; never wait indefinitely.

### 17.2. When One Test Passes Yet Error Rates Stay High

A single successful request does not prove stability under concurrency. Inspect traffic mixes, latency percentiles, connection pools, DB saturation, CPU/memory, and network I/O. Test safely proportional to risk without pushing unapproved load onto production.

### 17.3. When Only Deleting Data Makes the Error Vanish

This is a **critical red flag**. While rare recovery procedures intentionally reset corrupted state under runbooks, `docker compose down -v`, wiping database directories, or `docker system prune` is never a generic Docker fix. Stop, confirm data ownership/backups/retention, and assess data-loss impact first.

## 18. Pre-Closure Verification Checklist

### 18.1. Fix Integrity

1. Confirmed exact **Docker context**, host, and Compose project/service affected?
2. Captured timestamped baseline of actual errors, image/config, and pre-fix state?
3. Clearly separated **symptom**, **hypothesis**, **confirmed root cause**, **mitigation**, and **fix**?
4. Defined observable acceptance criteria beyond "it starts"?
5. If container recreation was needed, ran `docker compose up -d` with exact override/project flags and verified the new container?
6. If images changed, verified approved digest, platform, and release commit?
7. If network/registry/TLS changed, tested from the **actual Engine/builder/consumer**?
8. If volumes/data changed, verified original data stayed intact with expected permissions?
9. If CPU/memory changed, observed behavior under realistic load rather than idle?
10. If daemon configs changed, verified config path, validation, maintenance window, and rollback?

### 18.2. Verification and Non-Regression

11. **Positive test** passes with clear exit codes?
12. **Negative test** or reproducer proved the target fault gets caught?
13. Meaningful health/readiness check passes beyond `docker ps` showing running?
14. Tested startup, restart/recreate, and shutdown paths when relevant?
15. Verified security invariants: UID, capabilities, TLS, secret scope, and mount modes?
16. Verified data integrity, backup/restore, or checksums where stateful data is involved?
17. Observed long enough to rule out restart loops or intermittent recurrences per threshold?
18. Compared before/after metrics and logs rather than reading a single trailing line?
19. Smoke-tested dependent services or consumers affected by the change?
20. Confirmed rollback triggers, tested recovery, and backup/migration compatibility?

### 18.3. Prevention and Handoff

21. Reproducer includes clear **files, versions, inputs, steps, expected/actual, and cleanup**?
22. Zero production secrets, customer data, Docker sockets, or dangerous host mounts inside the reproducer?
23. Converted PASS/FAIL assertions into CI regression checks where appropriate?
24. Pipeline retains diagnostic artifacts on failure and cleans up test resources cleanly?
25. Assigned clear owners for alerts, runbooks, config validation, and follow-up action items?
26. Evidence packet contains timestamps, image/config revisions, environment details, and redaction notes?
27. Recorded an honest **NOT REPRODUCED** or unconfirmed root-cause note where gaps remain?
28. Documented known fix boundaries/limitations without claiming absolute immunity?
29. Persisted changes into official configuration sources (Git/IaC/pipelines) to prevent manual drift?
30. Obtained owner/stakeholder confirmation that business behavior recovered?

Not every minor issue demands all 30 items separately; use this checklist to select **controls matching actual risk**. Critical production outages require stricter sign-offs and evidence rigor than dev labs.

## 19. Scenario Exercises and Self-Check Questions

### 19.1. Scenario 1 — API `Up` Yet Returning 503

You run `docker compose up -d` after updating `APP_MODE`, see the container `Up`, yet `curl /ready` still returns 503.

Ask yourself:

- Did you pass the exact `-f`/`-p` flags and Docker context?
- What does `docker compose config` show after merging?
- Was the container actually recreated with the new env or merely restarted?
- What does `docker compose exec` read for `APP_MODE` inside the live container?
- Is the healthcheck probing `/live` or `/ready`?

**Resolution approach:** cross-check merged config, live container env, HTTP response, and health logs. Never delete healthchecks or raise `restart` counts to mask a 503.

### 19.2. Scenario 2 — Volume Permission "Fixed" via Root

Worker UID 10001 cannot write `/data`. Someone switches the service to `user: "0:0"` and writes succeed.

**Resolution approach:** the symptom disappeared while breaking a security invariant. Inspect volume mounts, ownership/ACLs/user namespaces, and grant least-privilege access on the exact required path; confirm UID 10001 writes test data while remaining blocked from sensitive paths. Never treat running as root as a complete fix.

### 19.3. Scenario 3 — Restarts Resume Minutes Later

Raising the API memory limit keeps things stable for 10 minutes before OOM returns.

**Resolution approach:** baseline must track RSS/heap/CPU, OOM flags, workload profile, and time-to-failure. Regression tests must sustain realistic load/duration. Bumping memory is only a mitigation; investigate memory leaks or unbounded growth and monitor longer windows.

### 19.4. Scenario 4 — Same Tag, Different Binary Across Nodes

Node A (`amd64`) runs `app:stable` cleanly; Node B (`arm64`) fails.

**Resolution approach:** check registry tag/digest, image index/platform manifests, and Engine architecture. Never infer identical binaries from identical tags. Enforce multi-platform builds/tests, pin immutable release digests, and run smoke checks on real target platforms.

### 19.5. Knowledge Check Questions

1. Why doesn't `docker compose up -d` succeeding prove a bug is resolved?
2. How do symptom, root cause, mitigation, fix, and prevention differ?
3. How should acceptance criteria be phrased so others can re-verify independently?
4. Why lock down Docker context and project name before capturing a baseline?
5. Why are timestamps and image digests critical when comparing before/after logs?
6. How do `running`, `healthy`, and `ready` differ in meaning?
7. Why doesn't a `200` from `/live` prove the app handles business traffic?
8. Why doesn't `docker compose restart` guarantee new YAML environment variables apply?
9. In the lab, why can `curl -i /ready` exit 0 despite HTTP 503?
10. How do you make CI fail properly on HTTP 503?
11. Why doesn't matching image digests guarantee data/volumes are intact?
12. What must you verify when fixing `Permission denied` on a bind mount?
13. When is `docker compose down -v` a dangerous step?
14. Why shouldn't adding `restart: always` count as fixing an OOM?
15. Why can an image tagged `stable` differ across deployments?
16. Why doesn't curl succeeding from a laptop prove reverse-proxy/remote-Engine paths work?
17. What elements belong in a minimal reproducer?
18. What sensitive data must be redacted before sharing `docker inspect` or `docker compose config`?
19. How does an evidence snapshot differ from a regression test?
20. Why is a test passing on the fix without ever failing on the bug weak assurance?
21. Why avoid putting real production data into test fixtures?
22. What should replace flaky `sleep 2` waits in CI tests?
23. Why aren't unique Compose project names enough to prevent host port collisions in parallel CI?
24. How should you document an intermittent bug that could not be reproduced?
25. Why doesn't seeing `context deadline exceeded` twice prove the same root cause?
26. If a fix relaxes TLS or capabilities, what must happen before accepting it?
27. Why does a "successful" rollout still need post-deploy observation?
28. Does rolling back an image automatically roll back database schema changes?
29. Who should sign off that business behavior recovered?
30. What artifacts and tests preserve lessons so future incidents surface earlier?

### Answer Key Outline

- **Questions 1–5:** Docker CLI confirms container operations ran, not that business outcomes recovered. Baselines lock environment, timestamps, release identity, and hypotheses.
- **Questions 6–10:** Running process differs from Docker health and readiness. Environment edits require recreation. CI must assert HTTP status with exit codes such as `curl -fsS`.
- **Questions 11–16:** Images, volumes, permissions, restarts, and networking are distinct layers. Mutable tags, broad root permissions, or wiping volumes to hide errors risk major regressions.
- **Questions 17–21:** Reproducers bundle inputs, versions, steps, expected/actual, and cleanup; field snapshots require redaction. Strong tests prove fail-before/pass-after.
- **Questions 22–25:** Use bounded readiness waits, isolate host ports, record reproduction rates/conditions honestly, and avoid diagnosing solely from error strings.
- **Questions 26–30:** Security controls and data integrity are non-negotiable invariants. Observe long enough, plan stateful rollbacks carefully, and assign clear ownership for verification and prevention.

## 20. Conclusion: A Good Fix Is Both Provable and Reusable

Never close a Docker incident merely because "the container is Up". A trustworthy process **captures a baseline**, states a testable hypothesis, **applies changes cleanly to the right Engine/container**, verifies **application behavior, data, networking, resources, and security boundaries**, monitors over an appropriate window, and saves a **minimal reproducer, redacted evidence, and regression test**.

In the lab, `/live` stayed green while `/ready` failed red, showing why checking running state or liveness alone misses outages. By fixing `APP_MODE` via Compose override and recreating the container, we verified the fix via live env inspection, HTTP 200, Docker health, and negative regression testing. The exact same rigor applies to pull failures, networking, volumes, OOMs, BuildKit, and Docker Engine configs using appropriate observables.

Long-term engineering value comes from ensuring **the team never starts from zero if the bug returns**: they hold clear evidence, a runnable reproducer, automated CI detection, and an actionable runbook that restores service safely while preventing recurrence.
