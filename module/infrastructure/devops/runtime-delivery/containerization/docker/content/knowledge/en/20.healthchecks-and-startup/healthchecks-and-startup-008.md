# Slow startup, application warm-up, and conditions for accepting traffic

An API container just launched, `docker ps` already shows `Up`, and port 8080 is published—yet early users keep hitting HTTP 503. The application is still loading ML models, building connection pools, restoring caches, or loading config. Tens of seconds later, the exact same requests succeed. In another system, a container is marked `healthy` the moment its HTTP process starts listening even before the database connects; the reverse proxy sends traffic too early.

The question is not just "is the container running?" but **"has the application met all conditions to receive live traffic?"** Docker provides `HEALTHCHECK` to evaluate health from inside the container. However, that check must align with startup stages, and **a healthy status does not automatically gate or route traffic in every environment**.

This lesson belongs to the **Healthchecks and startup** chapter of the Docker module. It connects Docker Engine, Dockerfiles, BuildKit, Compose, resource limits, and multi-service deployments: defining readiness signals, tolerating cold starts, avoiding false healthies, preventing misguided restarts, and coordinating with traffic-routing components.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **process running**, **liveness**, **readiness**, and the **startup/warm-up** phase.
2. Explain `starting`, `healthy`, and `unhealthy` states and the limits of `docker ps`/`docker inspect` when evaluating applications.
3. Configure `HEALTHCHECK` with `--interval`, `--timeout`, `--start-period`, and `--retries`; know when `--start-interval` applies on supporting versions.
4. Design `/live` and `/ready` endpoints with appropriate HTTP status logic; explain why checking only a TCP port is insufficient.
5. Run an HTTP service that starts fast yet **simulates slow warm-up**, observing `503`, Docker health state, and the transition to `healthy`.
6. Use Compose `depends_on: condition: service_healthy` to coordinate dependent service **startup timing** without confusing it with ongoing traffic management.
7. Explain why published ports, restart policies, and Docker health status are distinct mechanisms.
8. Establish a diagnostic workflow for slow startups caused by migrations, caches, DNS, dependencies, CPU, memory, or image/runtime configuration.

## 1. Container "Up" does not mean the application is ready

Compare three real states of the same application:

| Observation | What does it prove? | What remains unproven? |
| --- | --- | --- |
| `docker ps` shows `Up` | Main container process has not exited | Does the API return valid results? Is the DB connected? |
| TCP port 8080 accepts connections | A listener accepts TCP at that address/port | Are handlers, caches, auth, schemas, or dependencies ready? |
| HTTP `GET /ready` returns 200 per defined contract | Application judges it meets request-serving criteria | Does not prove every business request will always succeed |
| Docker health status `healthy` | Configured healthcheck **passed recently** | Does Docker Engine block traffic or load-balance automatically? |
| Live request succeeds through gateway | One end-to-end path is working | Does not guarantee every node/replica or feature matches |

In Docker, a container can be **running yet `unhealthy`**. Conversely, a container without a healthcheck may still handle traffic fine; without a healthcheck defined, Docker has no standard internal signal to label it healthy or unhealthy.

### Typical startup phases

```mermaid
flowchart LR
    A["Container created"] --> B["Process starts"]
    B --> C["Open HTTP socket"]
    C --> D["Load config / connect DB"]
    D --> E["Initialize cache / load model"]
    E --> F["Application ready"]
    F --> G["Accept live traffic"]
```

Steps do not always happen in this exact order across frameworks. Many services open sockets **before** warm-up completes. Others bind ports only after initialization finishes. Either pattern works as long as the traffic-routing layer respects **the real readiness signal**.

**Principle:** never replace true readiness checks with hardcoded sleep timers. `sleep 30` is too short on heavily loaded hosts and wasteful on fast ones; build a check reflecting actual state.

## 2. Liveness, readiness, and startup solve three distinct questions

These three concepts are standard in orchestration platforms, whereas **Docker Engine has one unified healthcheck mechanism**, rather than three independent probes.

| Concept | Question | Example signal | What happens if designed poorly? |
| --- | --- | --- | --- |
| **Liveness** | Can the process still operate or is it stuck? | `/live` returns 200 while event loop/handler responds | Pointless restarts during transient dependency blips |
| **Readiness** | Should **new requests** be routed to this instance? | `/ready` returns 200 after app is ready to serve | Traffic arrives too early or healthy nodes get pulled prematurely |
| **Startup** | Is a long initialization still within acceptable bounds? | Init state, expected duration, warm-up status | Marked failed or killed before cold start completes |

### Example: API alive yet unready

An HTTP server responds:

```text
GET /live  -> HTTP 200 (alive)
GET /ready -> HTTP 503 (warming up)
```

This is completely normal. `/live` confirms the process works; `/ready` keeps business traffic out until preparation completes.

Once warm-up finishes:

```text
GET /live  -> HTTP 200
GET /ready -> HTTP 200 (ready)
```

If the database drops for a few seconds afterward, `/live` can stay 200 while `/ready` drops to 503 **if** the application's readiness contract requires an active DB connection. Decide based on reality: a service serving cached reads during DB blips may stay ready rather than taking the whole instance out of rotation.

### Which endpoint should Docker's healthcheck target?

Docker maintains only one health status per container. Pick according to operational need:

- Target `/ready` when you want **Compose to wait for readiness** before starting dependent services.
- Target `/live` if you only want stuck-process detection and have a **separate mechanism** managing readiness/traffic.
- When using an external load balancer/orchestrator, configure it to check `/ready` using its native capabilities. Never assume Docker `HEALTHCHECK` automatically becomes a universal readiness gate everywhere.

No single choice fits every architecture. What matters is **defining the signal, knowing who consumes it, and defining the action on state changes**.

## 3. How does Docker HEALTHCHECK work?

Declare the check directly in your Dockerfile:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s --start-period=30s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/ready || exit 1
```

This assumes `curl` exists in the image. Docker Engine executes the check **inside the container environment** per image/runtime settings—never from the host machine.

Healthchecks evaluate primarily via **exit code**:

- `0`: check succeeded.
- `1`: check failed.
- `2`: reserved by Docker; do not use for regular probe outcomes.

For HTTP endpoints, the check must exit non-zero when the status fails criteria. `curl -f` treats HTTP 4xx/5xx as failures, while `-sS` silences progress bars yet still prints errors. A command that prints output and **always exits 0** even on HTTP 503 produces **false positives**.

### Option meanings

| Option | Meaning | Selection guidance |
| --- | --- | --- |
| `--interval` | Healthcheck cadence | Frequent enough to detect issues without adding excessive load |
| `--timeout` | Max duration per probe run | Longer than reasonable probe latency; not excessively long |
| `--retries` | Consecutive failures required before `unhealthy` (once counted) | Avoids reacting to brief noise |
| `--start-period` | Post-start grace window; failures here usually do not count toward `unhealthy` | Should cover worst-case expected cold start |
| `--start-interval` | Check spacing during start period on supporting Docker Engines | Detects readiness early without keeping a short steady-state interval |
| `CMD` / `CMD-SHELL` | How the check command runs | Choose based on tools in the image and shell needs |

**Version note:** `--start-interval` is supported in newer Docker Engine releases (25.0 series onward); when targeting diverse environments, check Engine and Dockerfile frontend support rather than assuming it is always available.

Advanced example when supported:

```dockerfile
HEALTHCHECK --interval=30s --start-interval=3s \
  --timeout=2s --start-period=60s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/ready || exit 1
```

Here operators probe frequently during startup, then slow down during steady state.

### `start-period` does not mean "wait before starting probes"

**Healthchecks still run during `start-period`.** Failures in the grace period normally do not increment the unhealthy counter. However, if a probe **succeeds during the start period**, the container turns `healthy` early and **subsequent failures start counting** rather than staying immune for the rest of the grace window.

Two consequences:

1. Never set `start-period=60s` thinking Docker **won't probe** until second 60.
2. Never let `/ready` return 200 momentarily when the socket first opens and then revert to 503 during warm-up; an early pass ends effective grace protection.

### HEALTHCHECK is not the application startup command

`CMD`/`ENTRYPOINT` defines the main process. `HEALTHCHECK` defines a **periodic check** evaluating that container. If a Dockerfile has multiple HEALTHCHECK lines, **only the last HEALTHCHECK** takes effect in the image.

Disable an inherited base-image healthcheck via:

```dockerfile
HEALTHCHECK NONE
```

Use only with clear justification and an alternate monitoring mechanism; deleting healthchecks to "clear red status" never fixes app bugs.

## 4. `starting`, `healthy`, `unhealthy`, and container lifecycle

When a container with a healthcheck starts, health status typically starts at `starting`. Docker executes checks per config; a pass transitions to `healthy`. Reaching consecutive failure thresholds per `start-period` rules transitions to `unhealthy`. Passing again later returns to `healthy`.

```mermaid
flowchart TD
    A["Container running + health: starting"] -->|"Probe exit 0"| B["running + healthy"]
    A -->|"Enough counted failures"| C["running + unhealthy"]
    B -->|"Enough consecutive failures"| C
    C -->|"Probe exit 0"| B
    A -->|"Main process exits"| E["Container exited"]
    B -->|"Main process exits"| E
    C -->|"Main process exits"| E
```

**Remember:** `running` and `healthy` are two orthogonal dimensions. Docker CLI can show:

```text
Up 20 seconds (health: starting)
Up 45 seconds (healthy)
Up 2 minutes (unhealthy)
```

These lines are illustrative examples, not fixed outputs. Without a healthcheck, `docker ps` reports only process status, omitting healthy/unhealthy labels.

### Does HEALTHCHECK auto-restart containers?

**No—standalone Docker Engine does not auto-restart a container merely because health status turns `unhealthy`.** Restart policies like `--restart=always`, `unless-stopped`, or `on-failure` handle **main-process exits** per policy rules; they do not turn healthcheck failures into restart events.

Therefore:

- `unhealthy` does not imply `exited`.
- Never set `restart: always` in Compose expecting healthcheck failures to recycle the process.
- An external orchestrator, supervisor, or watchdog **may** watch health status and replace/restart instances; that is the orchestrator's policy, not an intrinsic effect of Dockerfile `HEALTHCHECK`.
- Blind restarts can be harmful when the cause is merely an overloaded DB; restarting wipes warm caches, triggers thundering herds, and slows recovery.

## 5. Designing a reliable readiness endpoint

A sound readiness endpoint responds fast under a crisp contract:

```text
HTTP 200 /ready    -> eligible for requests per defined criteria
HTTP 503 /ready    -> do not send new requests yet
HTTP 200 /live     -> process still responds at basic level
```

This is a common convention, not path names mandated by Docker. You can use other paths or TCP/exec probes when supported by consumers.

### What should readiness verify?

For a real API, criteria may include:

- Mandatory configuration loaded, validated, and missing no critical values.
- HTTP router initialized.
- Required database schema or migrations compatible with the app version.
- Connection pools/drivers ready for necessary queries.
- Essential ML models, dictionaries, indexes, or caches loaded.
- Endpoints registered with required rollout components when applicable.

Do not pack **every distant dependency** into readiness. If an optional service (analytics, email) is down while core API features still work, returning 503 on `/ready` causes avoidable downtime.

### Checks unsuitable on their own

| Overly simple probe | Risk |
| --- | --- |
| `pgrep java` | Process exists while deadlocked, warming up, or unresponsive |
| Checking `/tmp/started` file | File may be written before the system is genuinely ready |
| TCP port open | Process listening while handlers return 503 or lack config |
| `GET /` always returns 200 | Proves only static landing page, not business-request capability |
| `sleep 30; exit 0` | Reports healthy after an arbitrary guess regardless of app errors |
| Heavy DB query every second | Healthcheck becomes a load generator hurting DB recovery |
| External API call with no timeout | Probe hangs, skewing health status or leaking resources |

**Probes must be cheap, time-bounded, non-mutating, and diagnosable.** On databases, avoid lock-acquiring or state-mutating transactions just to check readiness.

## 6. Slow startup: from warm-up to accepting traffic

Slow startup is not a single failure type. Classify before increasing timeouts:

| Phase | Examples of slowness causes | Signals to watch |
| --- | --- | --- |
| Before app listens | Framework bootstrap, config parsing, module loading | Process logs, open ports, exit code |
| After HTTP port opens | Loading caches/models, initializing connection pools | `/live` may return 200 while `/ready` stays 503 |
| Incompatible DB/schema | Migrations running, indexes still building | Dependency error codes, migration state, bounded retries |
| Scaling from 0 to many replicas | Pulling/unpacking images, JIT, cold page cache | Startup latency, CPU, disk I/O, network |
| Resource-starved host/VM | CPU throttling, memory pressure, disk full, DNS timeout | `docker stats`, host metrics, OOM/ENOSPC |
| External service unreachable | DNS, TLS, auth, network, or rate limits | Error classes, retry budgets, readiness responses |

### Wait on real conditions, not blind timers

Instead of:

```sh
sleep 30
start-api
```

design the app/entrypoint to execute actual initialization steps, cap retry durations, and log clear reasons if readiness cannot be reached. Mark ready only after meeting the serving contract.

**Do not confuse startup retries with infinite retries.** When configuration is broken or a secret is missing, staying `starting`/`unhealthy` silently forever hinders diagnosis. Enforce operational deadlines, alerts, and config-error handling.

### Warm-up is more than "waiting enough seconds"

Real applications warm up by:

- Initializing connections to DBs, message brokers, or caches.
- Loading required ML models, dictionaries, or indexes.
- Warming JIT compilation or loading modules.
- Fetching config/feature flags and validating schema versions.
- Pre-fetching hot data to smooth initial request latency.

Report ready only once **mandatory** steps finish. Clock-driven endpoints work well to **simulate** and teach healthcheck behavior, never as authentic production readiness logic.

## 7. Self-contained lab: HTTP server alive immediately, ready after warm-up

This lab intentionally simulates an app that **opens its port right away** yet returns HTTP 200 on `/ready` only after a configurable warm-up period. You will observe `starting` → `healthy`; in a second test, you will observe `unhealthy` when warm-up exceeds the grace period.

Requirements: Docker Engine or Docker Desktop running Linux containers, ability to pull `python:3.12-alpine`, plus a `Dockerfile` and `app.py` in an empty lab directory. No registry login or database required.

**Safety scope:** host port 18080 binds only to the daemon host's `127.0.0.1` loopback, suited to lab environments. With a remote Docker daemon, that loopback belongs to the daemon host, not your CLI laptop. Do not reuse `warmup-lab` if another container already owns that name.

### 7.1. Create `app.py`

```python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STARTED = time.monotonic()
WARMUP_SECONDS = max(0.0, float(os.getenv("WARMUP_SECONDS", "15")))


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, message):
        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/live":
            self.reply(200, "alive")
            return

        if path == "/ready":
            remaining = WARMUP_SECONDS - (time.monotonic() - STARTED)
            if remaining > 0:
                self.reply(503, f"warming up; seconds_remaining={remaining:.1f}")
            else:
                self.reply(200, "ready")
            return

        self.reply(404, "not found")


if __name__ == "__main__":
    print(f"Simulated warm-up: {WARMUP_SECONDS}s", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Exact lab scope explained:**

- Server opens port 8000 and handles HTTP requests **before simulated warm-up completes**.
- `/live` returns 200 whenever the handler processes requests.
- `/ready` returns 503 during warm-up and 200 afterward.
- No real DB, ML model, or cache; elapsed time simulates readiness for repeatable observation.
- `0.0.0.0:8000` allows Docker network/port-mapped traffic; probing `127.0.0.1:8000` **inside the container** works for internal healthchecks.

### 7.2. Create Dockerfile with HEALTHCHECK

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

ENV PYTHONUNBUFFERED=1
ENV WARMUP_SECONDS=15

EXPOSE 8000

HEALTHCHECK --interval=3s --timeout=2s --start-period=20s --retries=2 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=1).read()"]

CMD ["python", "/app/app.py"]
```

Why `urllib.request`? Python's standard library is already inside the image; no need to install `curl` or `wget` just to run healthchecks. When `/ready` returns HTTP 503, `urlopen` raises an exception so Python exits non-zero; on HTTP 200, it exits cleanly.

Timings are chosen for **easy lab observation**, not production defaults. `--timeout=2s` exceeds the 1-second internal client timeout so Docker does not cut off the client mid-wait.

### 7.3. Build and run the container

In the directory containing `Dockerfile` and `app.py`:

```bash
docker build -t health-warmup-lab:dev .

docker run -d \
  --name warmup-lab \
  -e WARMUP_SECONDS=15 \
  -p 127.0.0.1:18080:8000 \
  health-warmup-lab:dev
```

From another terminal on **a host that can reach the published port**:

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
```

Right after launch, you can see:

```text
/live  -> HTTP 200
/ready -> HTTP 503, warming up
```

Once simulated warm-up finishes, `/ready` switches to HTTP 200. If you run the commands after warm-up already elapsed, both endpoints return 200; that is just observation timing, not a lab error.

**Key observation:** Docker published the port the moment the container started. It **did not wait for health status to become healthy before exposing port 18080**. `/ready` returned 503 because the app itself did so, not because Docker blocked traffic before healthy.

### 7.4. Inspect health status and check history

```bash
docker ps --filter name=warmup-lab

docker inspect warmup-lab \
  --format 'state={{.State.Status}} health={{.State.Health.Status}}'

docker inspect warmup-lab \
  --format '{{json .State.Health}}'

docker logs --tail 30 warmup-lab
```

Health output contains:

- `Status`: `starting`, `healthy`, or `unhealthy`.
- `FailingStreak`: consecutive counted failures per healthcheck rules.
- `Log`: recent probe outcomes with start/end times, exit codes, and output; history is bounded and **not a full log archive**.

`docker logs` captures application logs (here HTTP requests logged by `BaseHTTPRequestHandler` to stdout/stderr), whereas `.State.Health.Log` stores **healthcheck command executions**. These two sources complement each other and are not identical.

### 7.5. Test warm-up exceeding start period

After confirming `warmup-lab` is strictly a lab container, replace it with a run having a longer warm-up:

```bash
docker rm -f warmup-lab

docker run -d \
  --name warmup-lab \
  -e WARMUP_SECONDS=50 \
  -p 127.0.0.1:18080:8000 \
  health-warmup-lab:dev
```

Observe multiple times:

```bash
docker inspect warmup-lab \
  --format 'state={{.State.Status}} health={{.State.Health.Status}}'

docker inspect warmup-lab \
  --format '{{json .State.Health.Log}}'
```

Because a 50-second warm-up exceeds `--start-period=20s`, failing probes **after the grace period** accumulate past `--retries=2` and flip status to `unhealthy`. Once `/ready` starts returning 200, a subsequent passing probe brings status back to `healthy` **without restarting the container**.

Exact transition seconds depend on probe scheduling and runtime; never expect status to change on exact second 20 or 50.

### 7.6. Clean up the lab

```bash
docker rm -f warmup-lab
docker image rm health-warmup-lab:dev
```

Run only if these belong to your experiment and no other project references them. Never run `docker system prune` to wipe Docker data merely because you finished a lab.

## 8. From startup to Compose: waiting for a service to be healthy before starting dependents

Docker Compose can coordinate **initial startup** ordering using a dependency's health status.

Reusing `Dockerfile` and `app.py` from the lab, create `compose.yaml`:

```yaml
services:
  api:
    build: .
    environment:
      WARMUP_SECONDS: "15"
    ports:
      - "127.0.0.1:18080:8000"

  consumer:
    image: alpine:3.21
    depends_on:
      api:
        condition: service_healthy
    command:
      - sh
      - -c
      - |
        set -e
        wget -qO- http://api:8000/ready
        echo "consumer started after api became healthy"
```

Run:

```bash
docker compose config
docker compose up --build
```

Compose creates `api` and waits for its healthcheck to report `healthy` before **starting `consumer`**, on Compose versions supporting long-form `depends_on` with `service_healthy`.

Why does `consumer` call `http://api:8000/ready` instead of `localhost:18080`?

- `api` is the service name on the shared Compose network.
- `8000` is the **container port** the API listens on.
- `18080` is only the **host published port**.
- `localhost` inside `consumer` refers to `consumer` itself, not the API service.

Once `consumer` finishes, `api` may remain running depending on how you launched/managed it. Stop Compose with `Ctrl+C`, then:

```bash
docker compose down
```

`down` cleans up project resources per Compose rules. This example defines no persistent named volumes.

### `service_healthy` is not continuous traffic gating

`depends_on: condition: service_healthy` **delays starting the dependent service** until the healthcheck passes. It **does not**:

- Guarantee `api` stays healthy throughout `consumer`'s entire lifetime.
- Stop `consumer` automatically if `api` later becomes unhealthy.
- Prevent host ports or reverse proxies from routing traffic to an unhealthy `api`.
- Guarantee every consumer request succeeds; networks, databases, and app auth can still fail.
- Re-run startup dependency gating on every runtime `docker restart` or health transition the same way initial Compose startup does.

Some Compose options propagate explicit management restarts across dependencies, yet should never be mistaken for **continuous recovery after healthcheck failures**. Every service still needs timeouts, bounded retries, and business error handling.

## 9. Traffic gating: which component actually controls request routing?

This is the single most common production misconception.

Standard Docker Engine can:

1. Run container processes.
2. Publish container ports to the host.
3. Run healthchecks and track `starting/healthy/unhealthy`.

Yet Docker Engine **does not automatically block a published port just because a container turns unhealthy**. Routing traffic exclusively to ready instances requires an **orchestrator, gateway, or load balancer** that actively honors readiness.

```mermaid
flowchart LR
    U["Users"] --> LB{"Gateway / Load balancer"}
    LB -->|"Only when readiness policy passes"| A["API A: ready"]
    LB -. "Do not send new requests" .-> B["API B: warming / not ready"]
    A --> DB["Dependent services"]
    B --> DB
    A --> H1["/ready -> 200"]
    B --> H2["/ready -> 503"]
```

**This diagram shows an architectural goal**, not default behavior of every proxy. Verify your gateway/orchestrator's actual features, probe types, fail/recover thresholds, check intervals, and upstream update mechanics.

### Two common implementation patterns

**Pattern A: gateway probes the app endpoint directly.** The gateway actively polls `/ready` on each instance and keeps only ready instances in its upstream pool. This requires actual support in your gateway/version/license or control plane.

**Pattern B: orchestrator manages service endpoints.** The orchestration platform uses its own readiness mechanism to add/remove endpoints from traffic rotation. Note that the orchestrator's readiness probe may differ from a Dockerfile healthcheck. Never assume a Dockerfile instruction automatically configures every platform's probes.

### Safe traffic rollout flow

Typical rollout:

```text
pull image -> start container -> initialize -> readiness passes
           -> register/add instance to serving pool
           -> gradually shift traffic -> monitor errors/latency
```

When an instance loses readiness:

```text
readiness fails -> stop sending new requests to that instance
                -> allow in-flight requests to drain where supported
                -> investigate/recover or replace via orchestrator
```

**Stopping new requests** differs from **killing the process immediately**. If an app serves long requests or active transactions, allow draining time and proper shutdown signal handling.

## 10. Readiness should not depend on everything; liveness is not renamed readiness

An anti-pattern:

```text
GET /health -> check DB, Redis, mail server, analytics, queue,
               payment API, and every downstream in one request
```

If one non-critical auxiliary service hiccups, every API replica reports `unhealthy` together. The load balancer pulls all instances and triggers a **self-inflicted outage** even though core functions could still run.

Classify dependencies:

| Dependency | Should it block readiness? | Considerations |
| --- | --- | --- |
| Mandatory config not yet loaded | Usually **yes** | Cannot process requests properly yet |
| Primary DB for all business logic | Possibly **yes**, if unable to serve without it | Yet if every replica fails together, draining all of them may not improve availability |
| Acceleration cache with fallback | Usually **no** if app has a fallback path | Can keep serving ready with higher latency |
| Optional analytics/telemetry | Usually **no** | Should not cause outages over observability tools |
| Incompatible migration/schema | **Yes** if requests will fail or corrupt data | Coordinate migrations before rollout |
| Models/dictionaries required to answer | **Yes** until loaded | Opening a port is not enough to accept requests |

A sound design often includes:

- `/live`: lightweight check confirming the process still responds to basic loop checks.
- `/ready`: mandatory initialization done and ready to serve per contract.
- `/health/details`: internal diagnostics with restricted data and authentication—**never** expose raw DB state or credentials publicly.

Never expose a detailed diagnostic endpoint containing hostnames, internal versions, stack traces, or secrets as a public healthcheck.

## 11. Slow startup from resource limits and cold starts

Raising `start-period` prevents premature unhealthy flags, yet **does not fix the underlying cause of slow startup**.

Common causes and approaches:

| Cause | Symptom | Verification/improvement |
| --- | --- | --- |
| CPU throttling from low quotas | Prolonged JIT/init while CPU is saturated | `docker stats`, cgroup CPU metrics; set appropriate requests/limits |
| Memory pressure/OOM | Process exits, killed, or restart-looping | `docker inspect .State.OOMKilled`, logs, memory metrics |
| Slow or nearly full disk I/O | Cache restores, migrations, file scans crawl | `df`/`iostat`/storage metrics on authorized hosts |
| Large image pull | Container takes long to be created/started from deploy view | Pull/verify time, registry/cache, layer sizes |
| DNS/CA/proxy failures | Dependency connection timeouts at startup | Test DNS, TLS certs, proxies, networking from inside container |
| Loading large models | CPU/memory spikes before ready | Model-load metrics/logs, split artifacts, controlled pre-warming |
| Too many replicas warming at once | DB/cache swamped, thundering herd | Rolling rollouts, concurrency limits, retry jitter/backoff |

### `start-period` must reflect acceptable cold starts

If normal startup takes 10 seconds yet weak nodes take 45 seconds, `start-period=15s` produces transient `unhealthy` flags. Conversely, setting `start-period=15m` everywhere hides serious configuration mistakes.

You should:

1. Measure actual startup time distributions (cold/warm, versions, nodes).
2. Separate legitimate wait steps from unrecoverable faults.
3. Size grace periods and timeouts to deployment requirements.
4. Track **time to ready**, not merely time to process start.
5. Alert when startups exceed budgets rather than treating slow waits as normal success.

### Safe warm-up strategies

- Warm only **genuinely essential** resources before reporting ready.
- Limit concurrency when initializing dependencies so replicas do not stampede the DB together.
- Retry transient faults with exponential backoff/jitter and a hard deadline.
- Prefer slim images, controlled dependency caching, and clean BuildKit artifacts.
- Never load unbounded datasets into RAM just to optimize the first request.
- Manage caches/migrations by policy; never wipe persistent data during warm-up.

## 12. Healthchecks are workloads; design them not to trigger new failures

Healthchecks run periodically inside containers and consume resources.

### Timeouts at both layers

If Docker uses `--timeout=2s`, the probe's HTTP client needs a matching shorter timeout (e.g., 1 second) to avoid hanging or being abruptly terminated by Docker. Avoid:

```dockerfile
HEALTHCHECK CMD curl http://127.0.0.1:8080/ready
```

on images missing `curl` or without status checking. A probe calling a missing binary always fails even when the app works fine.

### Probes must not generate heavy load

Do not:

- Run migrations or create schemas on every healthcheck.
- Insert real DB records, delete data, or trigger business batches.
- Scan entire disks, rebuild indexes, or reload models per probe.
- Print secrets to healthcheck stdout/stderr.
- Make unbounded requests to external services.
- Set intervals so short that probes saturate CPU or connection pools.

Healthchecks must be **business-read-only**, cheap, bounded, and minimal in output.

### Exec form vs shell form

In Dockerfiles:

```dockerfile
# Shell form: requires a shell and support for the || operator.
HEALTHCHECK CMD wget -q -O /dev/null http://127.0.0.1:8080/ready || exit 1
```

In JSON exec form:

```dockerfile
# Exec form: executes binary directly, no shell operators.
HEALTHCHECK CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1)"]
```

Choose based on tools available in the image. On distroless/`scratch` images, shells/`curl`/Python are absent; the app can expose an `app healthcheck` subcommand or include a tiny probe binary. **Never bloat production images with debug tools just to rescue a poorly written probe**; design health interfaces aligned with image architecture.

## 13. Startup with dependencies: do not treat `depends_on` as magic

Compose `depends_on` coordinates **startup order and startup conditions**, yet does not remove the need for application resilience.

Common scenarios:

| Scenario | What Compose helps with | What the app still must do |
| --- | --- | --- |
| DB container not yet healthy when API starts | Wait for DB `healthy` via `condition: service_healthy` | Retry if DB drops or restarts afterward |
| Migration needs to run once | Run migration service/job with `service_completed_successfully` when suited | Manage schema versions, idempotency, and race prevention |
| Cache warming up | Wait for cache healthy if genuinely required | Define API's own readiness properly once cache is usable |
| API begins accepting host traffic | Compose does not hold published ports until ready | Dedicated gateway/entrypoint/readiness/traffic control |
| DB turns unhealthy post-startup | Does not auto-stop or restart consumers | Resilience, pool reconnects, timeouts, and backoff |

### Example: migrations as a separate step

```yaml
services:
  migrate:
    image: example-app:release
    command: ["app", "migrate"]
    restart: "no"

  api:
    image: example-app:release
    depends_on:
      migrate:
        condition: service_completed_successfully
    command: ["app", "serve"]
```

This declarative model is **illustrative**, assuming a real image supporting `app migrate` and `app serve`. It shows migrations completing before the API launches; it does not imply concurrent migrations across multiple hosts are automatically safe.

Never put schema-changing migration commands inside `HEALTHCHECK`. Probes repeat periodically and are not meant for mutating data.

## 14. Diagnosing: container `Up` yet requests still 503 or time out

Follow the path **process → healthcheck → HTTP endpoint → network/gateway → dependency**.

```mermaid
flowchart TD
    A["Requests fail right after container starts"] --> B["docker ps + docker inspect State"]
    B --> C{"Is process still running?"}
    C -->|"No"| D["Logs, exit code, OOMKilled, restart policy"]
    C -->|"Yes"| E{"Has healthcheck?"}
    E -->|"No"| F["Design clear readiness/liveness probe"]
    E -->|"Yes"| G["Inspect State.Health / Health.Log"]
    G --> H{"Is health starting/unhealthy?"}
    H -->|"Yes"| I["Check probe command, start-period, warm-up, dependencies"]
    H -->|"No"| J["Check traffic path, host port, proxy/LB"]
    I --> K["Test /live and /ready from the right vantage point"]
    J --> K
    K --> L["Separate DNS, TCP, HTTP 503, TLS/auth"]
    L --> M["Measure startup, logs, resources, fix at right layer"]
```

### Diagnostic command set

```bash
docker ps -a
docker inspect CONTAINER \
  --format 'running={{.State.Running}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'

docker inspect CONTAINER \
  --format '{{json .State.Health}}'

docker inspect CONTAINER \
  --format '{{json .Config.Healthcheck}}'

docker inspect CONTAINER \
  --format '{{json .HostConfig.RestartPolicy}}'

docker logs --tail 100 CONTAINER
docker stats --no-stream CONTAINER
```

Replace `CONTAINER` with the real name. `.State.Health` does not exist on containers **without healthchecks**. If a query prints `<no value>` or empty data, check configuration rather than assuming the container is unhealthy.

### Distinguishing a broken healthcheck from an unready app

| Symptom | Possible cause | Investigation step |
| --- | --- | --- |
| Prolonged `Up (health: starting)` | Long warm-up, probe failing, oversized start-period, or broken command | Health log, startup duration, HTTP endpoint |
| `Up (unhealthy)` while app serves HTTP fine | Missing binary, wrong path/port, HTTP/HTTPS mismatch, wrong localhost | Run the exact probe inside container, inspect exit code |
| `/live` 200, `/ready` 503 | Still warming up or mandatory dependency unready | State logs, cache/migration/DB readiness |
| `healthy` yet users still get 503 | Gateway/app routing bug, business routes differ from probe route, overload | End-to-end test via real upstream, metrics |
| Probe `curl` not found | Minimal image lacks `curl` | Use available tooling or app's built-in check command |
| Probe times out despite idle CPU | Deadlock, DNS/TLS stall, waiting on dependency, short timeout | Trace latency and probe steps |
| `unhealthy` yet container does not restart | Docker Engine never restarts for health fails alone | Inspect exit code, restart policy, orchestrator rules |
| Container restarts continuously | Main process exiting, OOM, misconfig, crash loop | `docker logs`, `State.ExitCode`/`OOMKilled`, resource limits |
| Compose consumer runs too soon | Short `depends_on` ignores healthy, or API lacks proper healthcheck | Compose `condition: service_healthy` and API health state |
| Compose consumer waits forever | Dependency never reaches healthy | Probe logs, service startup, readiness contract |
| First deploy fails then later succeeds | Cold caches, insufficient warm-up, socket opened early | Readiness gating, startup timing, rollout policy |
| Port published before healthy | Standard Docker port-publishing behavior | Enforce readiness in app/gateway; never expect Docker to block |
| Health flapping when DB slows | Probe runs overly sensitive DB queries or tight timeouts | Design readiness with proper hysteresis/retries |
| Scale-out slows down startups | Replicas swarm data/DB simultaneously | Resource metrics, jitter, rollout concurrency |

### Health logs and application logs differ

`docker logs` records process stdout/stderr, while `docker inspect .State.Health.Log` records recent probe outputs/exit codes. When probes fail before apps log fully, comparing both pinpoints "app died" versus "probe command written wrong."

Health log entries are capped and **not permanent monitoring storage**. In production, track metrics like container-start-to-ready time, failure counts, HTTP 503 rates, latency, and dependency health.

## 15. Security and operability of health endpoints

Because health endpoints are polled automatically, often at high frequency, treat them as serious API surfaces:

- **Never return secrets** such as passwords, bearer tokens, connection strings, or account info in responses.
- Avoid exposing unnecessary **internal system details** on public endpoints; return minimal aggregate status.
- Use `127.0.0.1` in internal probes when listeners allow, avoiding unneeded proxy hops.
- When gateways poll health endpoints across networks, apply proper routing and access controls; never assume internal health routes are safe to expose broadly.
- Verify TLS, DNS, host headers, and ports cleanly; a loopback HTTP probe behaves differently from real HTTPS client traffic through a gateway.
- Enforce sensible timeouts and rates so health endpoints cannot become DoS vectors against the service itself.
- **Never put mutating commands or migrations in probes** since Docker runs them repeatedly.
- Log just enough to diagnose; keep sensitive data out of Docker health logs and app logs.
- Alert on **unhealthy duration** and traffic impact rather than firing noisy alerts on brief expected cold starts.

For supply-chain verification, a base image containing a default healthcheck **does not prove** readiness of the application layered on top. Dockerfiles often must replace or disable inherited checks so they verify the real service without pulling extra dependencies.

## 16. Common misconceptions

| Claim | True or false? | Explanation |
| --- | --- | --- |
| "`docker ps` says `Up`, so the app is ready." | **False** | Running process does not prove warm-up finished |
| "An open TCP port means the service can take traffic." | **False** | Handlers or dependencies may still be unready |
| "`start-period` makes Docker wait out the grace window before probing." | **False** | Probes still run; grace only changes failure counting |
| "In `start-period`, passing then failing still stays immune for the full window." | **False** | An early pass ends grace protection for later failures |
| "Docker Engine auto-restarts containers on `unhealthy`." | **False** | Restart policies apply mainly on process exit |
| "Compose short-form `depends_on` guarantees readiness." | **False** | Orders container startup by default without waiting for healthy |
| "Compose `service_healthy` stops traffic after startup." | **False** | Startup gate only, not continuous LB gating |
| "An HTTP 503 healthcheck passes if `curl` ran cleanly." | **False** | Must check HTTP status/exit codes properly |
| "Using `/ready` for liveness is always better." | **False** | Dependency blips can trigger restart cascades |
| "`HEALTHCHECK` requires installing `curl`." | **False** | Can use other binaries/commands, including self-checks |
| "Docker health always reflects every live request." | **False** | Probes measure only what they were built to check |
| "Setting a huge `start-period` fixes a broken database." | **False** | Changes counting only, does not fix bugs |
| "Fixed-time warm-up equals production readiness." | **False** | Elapsed seconds never prove dependencies are ready |
| "Once a container is healthy, gateways automatically add it." | **False** | Gateways/orchestrators must be configured to use that signal |
| "HEALTHCHECK can safely run migrations repeatedly." | **False** | Probes must stay lightweight and non-mutating |
| "Restarting continuously during DB errors recovers faster." | **False** | Adds load and destroys warm caches |

## 17. Self-check questions and exercises

**Exercise 1 – Running vs ready.** `docker ps` shows an API `Up` and port 8080 returns HTTP 503 for the first 40 seconds. Which signals will you check to distinguish a bug from legitimate warm-up?

**Exercise 2 – Start period.** A Dockerfile declares `HEALTHCHECK --interval=5s --start-period=30s --retries=2 ...`. If the first probe fails, the next passes at second 10, and subsequent ones fail repeatedly before second 30, can you assume all later failures are ignored? Why or why not?

**Exercise 3 – Liveness vs readiness.** An API still serves cached pages while the DB is down. If both `/live` and `/ready` return 503 solely due to DB failure, what happens if an external orchestrator restarts containers on health failures?

**Exercise 4 – Unhealthy container still receiving traffic.** Docker host publishes `-p 8080:8000`. The container turns `unhealthy`, yet browsers still reach the host port. Is Docker broken? Where must you configure traffic stopping?

**Exercise 5 – Compose.** Web depends on a warmed-up API. Write long-form `depends_on` so Compose waits for API `healthy` at startup. If the API loses its DB 5 minutes later, does `web` stop automatically?

**Exercise 6 – Broken healthcheck.** A distroless image lacks shell and `curl`, yet inherits `HEALTHCHECK CMD curl ...`. The app serves fine. How do you fix it without bloating the image into a heavy debug container?

**Exercise 7 – Warm-up duration.** On a laptop the API warms up in 8s; on loaded CI nodes it takes 35s. How do you measure and pick `start-period` to avoid false unhealthies without hiding real failures forever?

**Exercise 8 – Traffic path.** Healthcheck `GET http://127.0.0.1:8000/ready` returns 200, yet requests through a reverse proxy hit TLS errors. What does that say about the probe's scope?

**Exercise 9 – Migrations.** Database migrations must finish before the API receives traffic. Should migrations run inside a 10-second healthcheck? Propose a Compose design and safety constraints.

**Exercise 10 – Security.** `/health/details` returns DB hostname, username, debug token, and error stack traces. What are the risks, and how should public/private checks be separated?

### Reference answers

1. Inspect `.State.Health`/`Health.Log`, app logs, readiness endpoints, startup duration, dependencies, CPU/memory, and repeating config errors.
2. No. A passing probe can transition the container to healthy, causing subsequent failures to count even before the nominal grace window ends.
3. Restart loops/cascades increase DB pressure and take down working cached functionality; liveness should avoid depending on transient downstream outages.
4. No. Docker health never blocks published ports. Gateways/LBs/orchestrators or the app itself must enforce readiness-based traffic routing.
5. `depends_on: {api: {condition: service_healthy}}` in Compose syntax; no, it primarily governs initial startup.
6. Use a built-in command like `app healthcheck` or a minimal probe binary, or replace/disable the healthcheck if external checks cover it; never leave a guaranteed-failing probe.
7. Measure startup time distributions across environments, set grace periods from real budgets, alert past deadlines, and probe true readiness signals rather than sleeping.
8. Loopback probes verify locally and cannot test end-to-end TLS/certificates/proxies; test gateway and client paths separately.
9. No. Create a dedicated migration job using `service_completed_successfully` where appropriate, enforcing idempotency, migration locks, and schema compatibility.
10. Risks leaking secrets/topology and aiding attacks. Have `/live`/`/ready` return minimal status, keeping details on authenticated, access-restricted internal routes.

## References

- [Docker Docs – Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): healthcheck syntax, options, and exit codes.
- [Docker Docs – Docker run health checks](https://docs.docker.com/reference/cli/docker/container/run/#healthchecks): health status and runtime overrides.
- [Docker Docs – Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy`, and `service_completed_successfully`.
- [Docker Docs – Compose services](https://docs.docker.com/reference/compose-file/services/): `healthcheck`, `depends_on`, and version limits of options.
- [Docker Docs – Container restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/): restarts on process exit and policy rules.

## Conclusion

**Successful startup does not equal readiness for traffic.** A container can run, open ports, and answer HTTP while still warming up or waiting on essential data. Separate liveness from readiness, write healthchecks matching real readiness criteria, tune `start-period`/`interval`/`timeout`/`retries`, and inspect outcomes via `docker inspect .State.Health`.

Docker `HEALTHCHECK` reports checked status; Compose `service_healthy` handles **startup waiting**; while **traffic admission decisions** belong to applications or explicitly configured gateways/orchestrators. Never treat healthchecks as restart controllers, firewalls, or universal functional guarantees.

Combining controlled warm-up, readiness-driven testing, dependency coordination, sensible resource limits, and rollout/drain/rollback policies lets Docker systems cut cold-start errors, stop premature traffic, and recover cleanly across changing environments.
