# Avoiding healthchecks that create load or mutate data

## Learning objectives

After studying this lesson, you will be able to:

- Distinguish **container running**, **process alive (liveness)**, **ready to serve traffic (readiness)**, and the **startup phase**.
- Understand Docker HEALTHCHECK's `starting`, `healthy`, and `unhealthy` states; identify what conditions cause Docker to record each state without over-inferring from them.
- Write probes that are **lightweight, time-bounded, minimally dependent, and never mutate business data**; avoid large queries, writes, and expensive connection setups every few seconds.
- Configure Dockerfile `HEALTHCHECK` with `--interval`, `--timeout`, `--start-period`, `--retries`, and a check command actually present in the image.
- Read configuration, results, and check history using `docker inspect`, `docker ps`, logs, and live requests; distinguish a passing probe from a fully functional application.
- Estimate probe cost from **replica count, frequency, latency, and dependency load**; tune thresholds to SLOs, slow startups, and live traffic.
- Configure healthchecks in Docker Compose and accurately understand `depends_on: condition: service_healthy`, restart policies, and their limits.
- Practice with a simple Python HTTP server: a health endpoint that never alters action counters, readiness transitioning after startup, and observing the container both healthy and unhealthy.
- Diagnose false positives/negatives, timeouts, missing probe tools, DNS/`localhost` issues, and security implications of healthcheck endpoints.

## 1. Why can a healthcheck cause harm?

Healthchecks are designed to **observe** service status. Yet if implemented carelessly, a "health check" request can become a heavy workload of its own.

Example:

~~~text
Every 5 seconds:
  1. HTTP GET /health
  2. Open a fresh database connection
  3. SELECT COUNT(*) FROM orders
  4. Write health_check_at into the status table
  5. Send requests to three other microservices
~~~

With many containers repeating this loop, databases and dependencies absorb substantial load **even with zero real user traffic**.

Worse still, if a health endpoint accidentally **creates test orders**, **consumes queue messages**, or **runs migrations**, a periodic probe mutates state in ways nobody actively requested.

**Guiding principle:** A good healthcheck gathers **just enough signal to make the required decision**, with bounded cost and side effects. It is not an end-to-end business test suite running several times per minute.

~~~mermaid
flowchart TD
    A["Docker Engine runs scheduled healthcheck"] --> B["Probe command inside container"]
    B --> C{"Lightweight, bounded check?"}
    C -->|"Yes"| D["Read local state / lightweight endpoint"]
    D --> E["Exit 0 or 1"]
    C -->|"No"| F["Large query / DB write / fan-out to dependencies"]
    F --> G["Raises load, timeouts, and degrades system"]
    G --> H["Probe fails -> more alerts or orchestrator restarts"]
    H -. "Can trigger a vicious feedback loop" .-> F
~~~

## 2. "Running" does not mean "healthy", and "healthy" does not mean "ready"

Docker exposes multiple distinct layers of information:

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Container running** | Is the main process / PID 1 still alive? | `docker ps` reports `Up`. |
| **Liveness** | Is the process still responsive and able to continue work? | `GET /health/live` responds fast. |
| **Readiness** | Can the service currently accept real requests of a given type? | `GET /health/ready` returns OK after initialization. |
| **Startup** | Has the app cleared its initialization phase? | Config loaded, listener bound, essential schema/cache ready. |
| **Functional correctness** | Does a real business flow produce the right outcome? | Integration/E2E tests, isolated synthetic transactions. |

These answers do not always align. For instance:

- An API is **running** and passes liveness yet is **not ready** because config is still loading.
- An API returns 200 on `GET /health/live` while its main endpoints fail due to a database outage.
- An API is ready for read-only requests yet cannot handle write transactions.
- A service completely `healthy` per a simple probe may still contain business logic bugs.

### Docker HEALTHCHECK exposes only one health status

Docker Engine/Dockerfiles provide **one effective healthcheck per container**, rather than three separate liveness/readiness/startup fields like some orchestrators. You must **choose the signal matching how health status is consumed**.

If Compose uses `service_healthy` to wait for a dependency before starting another service, the probe should target minimal readiness. If an orchestrator triggers restarts from the result, a probe tied to too many dependencies risks restart cascades. Design **orchestration actions** alongside the probe type; never pick an endpoint merely by the path name `/health`.

## 3. Docker HEALTHCHECK states

For images/containers with a healthcheck, Docker can report:

| Status | Interpretation |
| --- | --- |
| `starting` | Not yet enough results to confirm healthy or unhealthy; typically during initial startup. |
| `healthy` | Recent check command returned success per probe policy. |
| `unhealthy` | Reached the configured consecutive failure threshold after accounting for startup grace. |

If a container **has no healthcheck**, do not expect a `State.Health.Status` field; `Up` reflects only the container/process.

### Probe exit codes

- **`0`**: check passed.
- **`1`**: check failed.
- **`2`**: **reserved** by the Dockerfile reference; should not be used arbitrarily as a result code.

In custom probe scripts, use `sys.exit(0)` for pass and `sys.exit(1)` for fail. Handle network/timeout errors explicitly and avoid dumping long stack traces containing sensitive details into health logs.

### No default "unhealthy = auto-restart"

**Standalone Docker Engine does not auto-restart a container just because health status turns `unhealthy`.** Restart policies like `--restart unless-stopped` or `always` handle **container process exits**, not every healthcheck failure.

Swarm, Kubernetes, or external controllers/monitors may watch and act according to their own rules. Never design remediation around "failing healthchecks will replace the container" without verifying which orchestrator actually does so.

## 4. Semantics of `interval`, `timeout`, `retries`, and `start-period`

Dockerfile example:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --start-period=30s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
~~~

| Parameter | Meaning | Common mistake |
| --- | --- | --- |
| `interval` | Wait between scheduled checks per Docker's scheduler. | Too short causes check volume to explode when scaling. |
| `timeout` | Max duration Docker allows one check execution. | Too tight to absorb scheduling jitter, or too long delaying alerts. |
| `retries` | Consecutive failures needed to declare unhealthy. | Setting `1` in noisy environments triggers false alarms. |
| `start-period` | Grace period for failing checks during startup. | Misreading it as Docker **skipping** checks during that window. |
| `start-interval` | On supporting Engine/Dockerfile frontends, overrides check spacing during startup. | Using it on unsupported versions or probing too aggressively at startup. |

**Notes on `start-period`:**

1. Docker **still executes healthchecks** during the start period.
2. Failures inside the grace window do not accumulate toward the unhealthy streak.
3. Once a check **passes during the start period**, the container is considered initialized/healthy; **subsequent failures start counting**.
4. After the start period expires, Docker applies `retries` and live results to determine unhealthy.

This suits slow-starting apps, yet never stretch grace periods indefinitely to hide genuine startup bugs.

### Estimating failure detection latency

With `interval=15s` and `retries=3`, a steady outage takes multiple cycles to reach unhealthy. Exact timing also depends on where in the cycle the outage began, probe duration, timeouts, and startup grace.

Never treat simple `interval × retries` as a second-accurate guarantee; treat it as an **order-of-magnitude estimate** and validate experimentally on a real Docker Engine.

## 5. Define "healthy" before writing the command

A minimal healthcheck contract should answer:

1. **Check target:** process, HTTP listener, worker loop, or request-handling capability at a specific level?
2. **Dependency scope:** strictly local or certain essential dependencies?
3. **Time budget:** max time a single check is allowed to spend?
4. **Immutability:** does the endpoint mutate business data, sessions, queues, or external resources?
5. **Failure semantics:** should a timeout fail immediately, retry at which layer, and alert whom?
6. **Consumers:** operators, Compose startup gating, load balancers, or another orchestrator?

### Choosing liveness and readiness by intent

| Signal | Good things to check | Things to avoid checking |
| --- | --- | --- |
| **Liveness** | Process/event loop still answers requests, key internal invariants. | All upstreams, fresh DB connections, system-wide business flows. |
| **Readiness** | App finished init and can serve key traffic classes now. | Data-mutating E2E workflows or full-table scans every few seconds. |
| **Startup** | Warm-up phase, migrations/init managed outside the probe. | Running migrations/seeds **inside the probe**. |
| **Synthetic transaction** | Isolated business flow with test isolation/cleanup and suitable cadence. | Running as a high-frequency Docker HEALTHCHECK against production data. |

### Not every dependency belongs in readiness

For example, an API serving images/static assets might keep working even if an analytics service stops. Returning `503` from readiness simply because analytics is unreachable drops healthy capacity needlessly.

Separate **essential dependencies** from **degradable dependencies**. For essential ones, favor short-lived cached state, bounded timeouts, and traffic-appropriate responses; avoid opening **brand-new connections** to every dependency on every check.

## 6. Healthchecks must never mutate business data

A dangerous anti-pattern is reusing business endpoints as "quick checks":

~~~text
GET /api/orders/create-demo
GET /jobs/consume-one
GET /admin/rebuild-cache
GET /maintenance/migrate
POST /payments/test-charge
~~~

Using `GET` does not guarantee the **actual implementation** is read-only. Middleware may refresh sessions, update last-seen timestamps, rotate tokens, increment business counters, or lock rows even on innocent-looking URLs.

**Separate health routes from write paths.** Example:

~~~text
GET /health/live     -> checks local process, zero DB writes
GET /health/ready    -> checks init state + required signals already tracked
POST /orders         -> mutates business data, NEVER called by healthchecks
~~~

### Side effects to avoid

| Effect type | Example hazard | Better rule |
| --- | --- | --- |
| **Writing business data** | Inserting test rows or updating `last_checked` in DB. | Never put CRUD or real transactions in health endpoints. |
| **Touching queues** | `BRPOP`/receiving a message and acking or deleting it. | Inspect backlog/connection metrics via proper tools without consuming. |
| **Acquiring locks** | `SELECT ... FOR UPDATE` or lock-holding transactions. | Read local state or minimal lock-free checks when genuinely needed. |
| **Running migrations** | Probe invoking `migrate up` as replicas boot concurrently. | Run migrations as an isolated, managed deploy step. |
| **Warming caches** | Each probe triggers rebuilding a large cache. | Warm independently; readiness checks only the completion flag. |
| **Calling billable services** | Probing via real payments, emails, or SMS. | Use isolated monitoring, mocks, or sandboxes outside healthchecks. |
| **Creating junk records** | Creating then "deleting" temp files or DB rows. | Never write in health endpoints; rollbacks rarely erase all traces. |

**Explained exception:** incrementing request metrics or writing a brief access log is normal operational telemetry, yet volume should still be bounded. "Data-immutable" here primarily means **zero impact on business or dependency state**, while minimizing unnecessary writes triggered by probes.

## 7. Lightweight probes: minimize dependencies

A good healthcheck typically:

- Runs **fast**, preferring local operations like an HTTP request to the container's own listener.
- Enforces **bounded timeouts** at both the Docker and HTTP client layers.
- Reads **minimal data**, avoiding large JSON payloads or full-table scans.
- Avoids opening new DB connections or hitting heavy dependencies per tick when cheaper signals exist.
- Does not launch browsers, import massive frameworks, or spawn heavy auxiliary runtimes unnecessarily.
- Uses **binaries/tools actually present in the image**.
- Requires neither root nor filesystem write access just to probe.
- Uses crisp pass/fail criteria rather than relying on an open TCP port alone.

### "TCP port open" is a very shallow signal

Even if TCP port 8080 is listening, the HTTP server may fail requests, the database may be unready, or responses may be broken.

Conversely, running a full workflow proving every dependency works is far too expensive every few seconds. Match **check depth to purpose**.

### Leverage state the app already tracks

Applications typically already know:

- Whether initialization finished.
- Whether graceful shutdown/draining is underway.
- Whether the event loop stalled past a threshold.
- Whether a circuit breaker on an essential dependency is open.

Health endpoints can **read internal state updated by normal operations**, rather than re-running every verification inside the health handler itself. Still, cached state needs a staleness limit and safe fail-closed behavior; an infinitely stale cache returns false healthies.

## 8. Cost model at multi-replica scale

Given:

- `R` replicas.
- Each replica probed on average every `I` seconds.
- Each probe calling `D` external dependencies.

Approximate average check rates are:

\[
\text{Healthchecks/s} \approx \frac{R}{I}
\qquad
\text{Dependency requests/s} \approx \frac{R \times D}{I}
\]

**Hypothetical example:** 120 replicas, one healthcheck every 10 seconds:

- Roughly **12 healthchecks per second** cluster-wide.
- If each check calls three dependencies, roughly **36 dependency requests/second**.
- Scaling to 1,000 replicas at 5-second intervals with three dependencies yields roughly **600 dependency requests/second**.

These averages ignore retries, timeouts, and synchronized bursts when replicas start together. In practice, **bursts** occur whenever many containers launch simultaneously.

### The "thundering herd" problem

When many containers run heavy database queries in a narrow window, healthchecks can:

1. Slow down the database.
2. Cause other checks to time out.
3. Mark large batches of containers unhealthy.
4. Trigger external orchestrators to pull traffic or restart them.
5. Trigger fresh warm-ups/reconnects, compounding pressure.

Break this cycle using lightweight endpoints, minimal dependency fan-out, tuned intervals/retries, controlled startup concurrency, and sound orchestration policies. Dockerfile `HEALTHCHECK` lacks a universal built-in jitter flag across all environments; when desynchronization is required, add it in the app, monitor, or orchestrator layer.

## 9. Timeouts, retries, and time budgets

Example:

~~~dockerfile
HEALTHCHECK --interval=20s --timeout=3s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
~~~

An ideal probe completes well inside `timeout=3s`. The HTTP client inside the script should also use a timeout **shorter than** Docker's deadline so it cleans up resources and exits clearly.

### Do not retry infinitely inside a single probe

Poor design:

~~~text
Healthcheck:
  while true:
    try calling database
    on error: sleep 1 second and retry
~~~

When the database fails, hundreds of probe processes linger and pile on retry traffic. Docker already provides `interval` and `retries` to sample over time; each single probe run should **fail fast and stay bounded**.

### Choosing check intervals around SLOs

| Case | Prefer | Avoid |
|---|---|---|
| Stateless service needing fast fault detection | Fast local endpoint, moderate interval, retries to smooth blips. | Heavy E2E queries every 1 second. |
| Slow-starting database | Appropriate grace/startup period, readiness reflecting actual availability. | Treating failures in the first 10 seconds as fatal crashes. |
| Batch worker processing long jobs | Probe checking internally maintained heartbeat/progress. | Treating "job still running" as unhealthy. |
| Service with many dependencies | Check essential ones only, tight timeouts, cached/bounded signals. | Calling every dependency sequentially on every check. |

No universal `interval/retries/timeout` tuple fits all workloads. Balance **check overhead**, **detection speed**, and **false-alarm rate**.

## 10. What should HTTP health endpoints return?

A minimal contract:

~~~text
GET /health/live
  200 OK      HTTP process still able to handle requests
  503         process/internal service unable to function at required level

GET /health/ready
  200 OK      ready to receive defined traffic
  503         starting/draining/missing essential dependency
~~~

This is an application convention, **not paths or status codes enforced by Docker**. Docker simply runs a command and reads its exit code; your command translates HTTP outcomes into exit codes.

### Return small, minimal responses

Example body:

~~~text
ready
~~~

Avoid returning:

- Connection strings, usernames/passwords, or access tokens.
- Stack traces or detailed internal environment info.
- Complete lists of nodes/replicas/database schemas.
- Database table rows or sensitive metrics to unauthenticated callers.

If reachable from external networks, enforce network policies and authentication/authorization. Local probes hitting `127.0.0.1` inside the container need no public port, yet **can still be accessed by processes sharing that network namespace**.

## 11. Probes run inside the container, not from the developer's machine

Dockerfile HEALTHCHECK executes **inside the container environment**, meaning:

- `http://127.0.0.1:8080/health/ready` hits **that container's own loopback**.
- No `-p 8080:8080` is needed when the probe calls the server inside the same container.
- A passing internal probe does not guarantee host ports are published correctly or external clients can reach it.
- To verify DNS/TLS/firewalls from real clients, monitor from an appropriate **external network vantage point**.

### What if the server only listens on loopback?

A server bound to `127.0.0.1` passes local healthchecks while peer containers and host port-forwarding fail to connect. Relying on health status alone here creates **false confidence**.

Test **two separate layers**: internal health and connectivity from real consumers. To accept traffic over Docker networks, listeners normally bind an appropriate interface such as `0.0.0.0` for IPv4, scoped by network/firewall policies.

## 12. Dockerfile HEALTHCHECK: exec form and shell form

Exec form example:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=2s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
~~~

Advantages:

- Free from shell pipeline or shell interpolation quirks.
- Exit code comes directly from the script.
- Easy to run directly during development via `docker exec` or container invocation.

Shell form example:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=2s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/health/ready || exit 1
~~~

Shell form relies on a shell and `wget` in the image, and `--spider`/status code behavior varies across implementations. That snippet **applies only if the real image provides a compatible `wget`**.

### Avoid installing bulky tools just for an overweight healthcheck

Never add a headless browser or a large extra runtime to a minimal image merely to probe an HTTP endpoint. If the app offers a lightweight health CLI or statically linked probe binary, use it. On `scratch` or distroless images, never assume `/bin/sh`, `curl`, `wget`, or Python exists.

Use **multi-stage builds** to copy a tiny probe binary into the runtime image when needed, then measure its startup time and resource footprint.

### Inherited HEALTHCHECK from base images

Base images may define a HEALTHCHECK. Downstream Dockerfiles can define a new HEALTHCHECK, or explicitly drop an inherited one via:

~~~dockerfile
HEALTHCHECK NONE
~~~

Disable only when you understand what replaces observability; never use `HEALTHCHECK NONE` to silence legitimate app errors.

## 13. Probe logs also carry cost and risk

Docker stores healthcheck results, including exit codes and truncated command output. Inspect them with:

~~~bash
docker inspect --format '{{json .State.Health}}' CONTAINER_NAME
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_NAME
~~~

Replace `CONTAINER_NAME` with an actual container configured with HEALTHCHECK. `.State.Health` will be absent if the image defines no healthcheck.

**Never print secrets in probe output.** Even for debugging, health history is readable by anyone with container inspect access. Log only brief failure codes such as `timeout` or `status=503`, never sensitive dependency response bodies.

Frequent health endpoint calls can also flood access logs. To control noise:

- **Reduce or sample** `/health/*` logs if audit policies permit.
- Track aggregated metrics for check failure rates and latency instead of logging full payloads every cycle.
- Do not strip all observability if incident response needs evidence.

Never update a database request counter on each healthcheck just to track "how many times it was probed."

## 14. Docker Compose: healthchecks and startup dependencies

Example configuration:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: health007-demo:1.0
    ports:
      - "127.0.0.1:18087:8080"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 15s

  observer:
    image: alpine:3.21
    command: ["sh", "-c", "echo 'api was healthy at start'; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
~~~

**This is a lab example**, not a production stack; `observer` merely demonstrates startup order without sending business traffic.

### What does `depends_on: condition: service_healthy` do?

In Compose versions supporting this syntax, Compose **waits for the dependency to report healthy before creating/starting the dependent service** in its orchestration flow. It **does not**:

- Turn Docker Engine into a readiness-aware load balancer.
- Guarantee the dependency stays healthy after startup.
- Auto-restart all downstream services whenever a dependency turns unhealthy.
- Replace app-side retries/backoff if the DB or network drops later.

If `api` turns unhealthy **after** `observer` starts, `depends_on` does not tell Compose to continuously stop/restart `observer`.

### Restart policy is a separate axis

~~~yaml
services:
  api:
    image: health007-demo:1.0
    restart: unless-stopped
~~~

`restart` governs **container/process lifecycle**. It does not guarantee an unhealthy container will be restarted. Other infrastructure controllers may enforce separate policies; always verify the semantics of your actual deployment platform.

## 15. Self-contained lab: a health endpoint that never alters demo data

This lab uses the Python standard library and a small HTTP server. It separates:

- `GET /health/live`: responds quickly without altering business data.
- `GET /health/ready`: returns `503` for the first few startup seconds, then `200`.
- `GET /demo/count`: reads how many demo actions have occurred.
- `POST /demo/action`: **intentionally mutates** the counter to prove only business operations change state; HEALTHCHECK **never calls POST**.

**Prerequisites:** Docker Engine Linux containers on an authorized lab machine; ability to pull `python:3.12-alpine`, host port `18087/tcp` free, not using a production context. No database, no disk writes, and no upstream calls. The demo counter lives **in process RAM only** and resets when the container is removed.

### Directory layout

~~~text
health007-lab/
├── Dockerfile
├── server.py
├── healthcheck.py
└── .dockerignore
~~~

Commands with `\` line continuations target Bash/Zsh. In PowerShell, either put the Docker command on one line or use PowerShell's line-continuation syntax instead of copying `\`.

## 16. `server.py`: separating health from business actions

~~~python
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


STARTED = time.monotonic()
READY_AFTER = float(os.getenv("READY_AFTER_SECONDS", "8"))
FORCE_NOT_READY = os.getenv("FORCE_NOT_READY", "0") == "1"

ACTION_COUNT = 0
ACTION_LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health/live":
            # Observes only whether the HTTP handler still responds.
            return self.reply(200, "alive\n")

        if path == "/health/ready":
            # No order creation, no DB writes, no dependency calls.
            initialized = time.monotonic() - STARTED >= READY_AFTER
            if initialized and not FORCE_NOT_READY:
                return self.reply(200, "ready\n")
            return self.reply(503, "not-ready\n")

        if path == "/demo/count":
            with ACTION_LOCK:
                value = ACTION_COUNT
            return self.reply(200, f"actions={value}\n")

        return self.reply(404, "not-found\n")

    def do_POST(self):
        global ACTION_COUNT
        if urlsplit(self.path).path != "/demo/action":
            return self.reply(404, "not-found\n")
        # Only this business demo endpoint mutates state.
        with ACTION_LOCK:
            ACTION_COUNT += 1
            value = ACTION_COUNT
        return self.reply(200, f"actions={value}\n")

    def log_message(self, format_string, *args):
        # Reduce repetitive access logs from health endpoints in this lab.
        if urlsplit(self.path).path.startswith("/health/"):
            return
        super().log_message(format_string, *args)


print("server listening on 0.0.0.0:8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

### Why is this example well suited for learning?

1. Both health endpoints use **GET** with minimal reads and never invoke `do_POST`.
2. Readiness checks only monotonic time and an env flag to simulate startup, never "re-initializing" the app per request.
3. `ACTION_COUNT` mutates solely in `POST /demo/action`; `GET /demo/count` inspects the count.
4. `log_message` suppresses repetitive health logs while keeping normal request logs.
5. The server listens on `0.0.0.0:8080` **inside the container**; the host binding is restricted to loopback in the lab.

**Model limitations:** a locally responding HTTP server does not represent full dependencies or prove functional correctness. There is no authentication on the demo POST route, so **never expose it publicly**; this is strictly a local experiment on side effects and readiness.

## 17. `healthcheck.py`: timeouts and bounded responses

~~~python
import sys
from urllib.error import URLError
from urllib.request import urlopen


URL = "http://127.0.0.1:8080/health/ready"

try:
    # Timeout shorter than Docker's --timeout.
    with urlopen(URL, timeout=1.0) as response:
        body = response.read(16)
        ok = response.status == 200 and body == b"ready\n"
except (URLError, TimeoutError, OSError) as error:
    # Never print URLs with tokens, business data, or response bodies.
    print(f"not-ready: {type(error).__name__}", flush=True)
    sys.exit(1)

sys.exit(0 if ok else 1)
~~~

**Design points:**

- Calls **this container's own** loopback; needs no DNS or published host port.
- Does not retry inside the script; Docker handles repetitions via `interval`/`retries`.
- Reads at most 16 bytes from a tiny response; never downloads large payloads.
- Exits `0` only on exact `200` and expected body.
- On `503`/connection refused/timeout, exits `1`; prints only the error type, leaking no response bodies.

Spawning a Python interpreter per healthcheck still carries overhead. For ultra-high-throughput workloads with many replicas, measure that overhead; a tiny compiled probe binary or optimized check endpoint may be preferable. Python was chosen here for simplicity and readability, not as the lowest-overhead option.

## 18. `Dockerfile`: checking readiness after startup

Contents of `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY server.py healthcheck.py ./
USER 10001:10001

EXPOSE 8080/tcp

HEALTHCHECK --interval=5s --timeout=2s --start-period=15s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]

CMD ["python", "-u", "server.py"]
~~~

Contents of `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

### Reading the lab configuration

| Component | Meaning |
| --- | --- |
| `USER 10001:10001` | Process runs non-root; no special privileges needed to bind port 8080. |
| `EXPOSE 8080/tcp` | Metadata documenting the listener; does not publish automatically. |
| `interval=5s` | Short cadence to observe state transitions in the lab; re-size for production. |
| `timeout=2s` | Keeps Docker from letting a probe hang indefinitely. |
| `start-period=15s` | Grace window for the demo's 8-second simulated startup. |
| `retries=3` | Requires multiple counted consecutive failures before turning unhealthy. |
| `CMD ["python", ...]` | Does not rely on a shell having `curl` or `wget`. |

The Python server writes no system files, so it runs non-root easily here. Never replace real app startup measurement with an arbitrary `start-period`; observe and tune for your real deployment workflow.

## 19. Lab: build and observe `starting → healthy`

### Step 1 — Verify Engine and existing resources

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker ps -a --filter name=health007-app
docker image ls health007-demo
~~~

Use the lab Docker Engine only. If `health007-app` already belongs to other work, pick a distinct name prefix across the whole lab; never delete non-lab resources.

### Step 2 — Build

Inside `health007-lab`:

~~~bash
docker build -t health007-demo:1.0 .

# Confirm HEALTHCHECK was recorded in image configuration.
docker image inspect \
  --format '{{json .Config.Healthcheck}}' health007-demo:1.0
~~~

### Step 3 — Run the server

~~~bash
docker run -d --name health007-app \
  --publish 127.0.0.1:18087:8080 \
  health007-demo:1.0
~~~

### Step 4 — Watch health status

~~~bash
docker ps --filter name=health007-app

docker inspect --format '{{json .State.Health}}' health007-app

docker inspect --format '{{.State.Health.Status}}' health007-app
~~~

Right after launch, status may be `starting`. After startup completes and a probe passes, status turns `healthy`. Exact timing varies with Docker's scheduler, startup speed, and environment.

**Allow enough observation time:** do not conclude "healthcheck is broken" if status is still `starting` one second after `docker run -d`; Docker needs time for the first probe and app bootstrap.

### Step 5 — Cross-check with HTTP requests

On the local host (Linux/macOS with curl):

~~~bash
curl -i http://127.0.0.1:18087/health/live
curl -i http://127.0.0.1:18087/health/ready
curl -s http://127.0.0.1:18087/demo/count
~~~

In Windows PowerShell, use `curl.exe` instead of the `curl` alias when needed.

Example output:

~~~text
GET /health/live  -> 200 alive
GET /health/ready -> 503 not-ready (during startup)
GET /health/ready -> 200 ready     (after startup completes)
GET /demo/count   -> actions=0
~~~

Readiness changes strictly based on elapsed time / environment variables, with zero business data mutation.

## 20. Lab: prove the healthcheck does not alter data

After the container has gone through several probe cycles:

~~~bash
curl -s http://127.0.0.1:18087/demo/count
docker inspect --format '{{.State.Health.Status}}' health007-app
curl -s http://127.0.0.1:18087/demo/count
~~~

Both counter reads should show:

~~~text
actions=0
~~~

**Why:** `GET /health/ready` and `GET /health/live` perform no actions and never increment the counter. Additional probe cycles never raise `ACTION_COUNT`.

### Deliberate mutation for contrast

Strictly in the local lab, send **one demo business POST**:

~~~bash
curl -s -X POST http://127.0.0.1:18087/demo/action
curl -s http://127.0.0.1:18087/demo/count
~~~

Result:

~~~text
actions=1
~~~

Read health status repeatedly or wait for periodic Docker HEALTHCHECK ticks: `actions=1` stays unchanged. It increments only when a client explicitly sends `POST /demo/action`.

**Important:** the POST here is an **intentional test action** against the lab's in-memory counter, not healthcheck behavior. Never send equivalent mutating POSTs against production data as a "quick check."

## 21. Lab: simulate failing readiness without touching a DB

To observe `unhealthy`, launch a **new** container with an env var forcing readiness to return `503`. No files or databases are modified, and the earlier lab container stays untouched.

### Step 1 — Verify the name is unused

~~~bash
docker ps -a --filter name=health007-not-ready
~~~

If that name is used outside the lab, rename before continuing.

### Step 2 — Launch the simulated container

~~~bash
docker run -d --name health007-not-ready \
  --env FORCE_NOT_READY=1 \
  --health-interval=5s \
  --health-timeout=2s \
  --health-start-period=5s \
  --health-retries=2 \
  health007-demo:1.0
~~~

No host port publishing is required: Docker's healthcheck calls loopback **inside the container**. The container still runs its HTTP server; only the readiness route returns `503` continuously.

### Step 3 — Inspect after multiple cycles

~~~bash
docker ps --filter name=health007-not-ready
docker inspect --format '{{json .State.Health}}' health007-not-ready
docker inspect --format '{{.State.Running}}' health007-not-ready
~~~

Once enough checks fail past the grace window, status turns `unhealthy` while `State.Running` stays `true`. This cleanly illustrates **the difference between health status and process state**.

### Step 4 — Inspect failure history

~~~bash
docker inspect --format '{{json .State.Health.Log}}' health007-not-ready
docker logs --tail 30 health007-not-ready
~~~

Health history records `exit=1` attempts or brief HTTP 503 messages. Server logs are intentionally quiet on health routes to prevent spam, making Docker's health history a key diagnostic source.

### Step 5 — Clean up the lab containers

~~~bash
docker stop health007-not-ready health007-app
docker rm health007-not-ready health007-app
~~~

Remove only containers you actually created; adjust the list if you ran only part of the lab. When no containers still use the lab image:

~~~bash
docker image rm health007-demo:1.0
~~~

Do not run `docker system prune -a` or indiscriminate `docker rm -f` on a shared Docker Engine just to clean up an exercise.

## 22. Extended lab: Compose waiting for healthy at startup

From `health007-lab` containing the Dockerfile and Python files, create `compose.yaml`:

~~~yaml
services:
  api:
    build: .
    image: health007-demo:1.0
    ports:
      - "127.0.0.1:18087:8080"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      start_period: 15s
      retries: 3

  observer:
    image: alpine:3.21
    command: ["sh", "-c", "echo 'api ready at startup'; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
~~~

Run on the lab Engine after cleaning up `health007-app` to avoid a port 18087 conflict:

~~~bash
docker compose -p health007demo config
docker compose -p health007demo up -d --build
docker compose -p health007demo ps
docker compose -p health007demo logs --tail 30
~~~

`observer` is created/started per `service_healthy` once `api` reaches healthy at startup. It does not test business endpoints itself; it illustrates **startup order and gating**.

Clean up:

~~~bash
docker compose -p health007demo down
~~~

**Do not infer from this example:** if `api` turns unhealthy an hour later, `observer` will not be automatically restarted. Compose does not turn `depends_on` into continuous dependency supervision.

## 23. Broken HTTP probe patterns: examples never to copy

### 23.1. Calling a data-mutating endpoint

~~~dockerfile
# AVOID: endpoint creates a record on every check.
HEALTHCHECK CMD curl -fsS http://127.0.0.1:8080/api/create-test-order
~~~

**Wrong:** each check can insert records, emit events, mutate tables, or trigger side effects. HTTP GET does not protect you if the handler violates GET safety semantics.

**Better:** use a `/health/ready` path that strictly reads state and is verified to avoid write paths.

### 23.2. Running full-table scan queries

~~~text
Every 5 seconds, on every replica:
  SELECT COUNT(*) FROM audit_events;
~~~

On large tables, this consumes heavy I/O/CPU or causes locks/cache churn depending on DB and query plan. Healthchecks are not for database benchmarking.

**Better:** if DB is mandatory, use a cheap bounded signal that the app can cache; evaluate whether every probe even needs a live DB query. `SELECT 1` is lighter, yet across many replicas still adds load if opening fresh connections every check.

### 23.3. Calling multiple upstreams sequentially

~~~text
Healthcheck:
  call-auth-service
  call-payment-service
  call-email-service
  call-analytics-service
~~~

When a single upstream slows down, the entire check drags out and fails even while the API serves core traffic. Requests also multiply by replica count.

**Better:** probe only dependencies essential to the readiness goal, enforce timeouts, inspect circuit breakers or existing state, and degrade gracefully where supported.

### 23.4. Shell pipelines masking exit codes

~~~dockerfile
# AVOID: can hide check command failures.
HEALTHCHECK CMD curl -f http://127.0.0.1:8080/health | cat
~~~

In many shells, a pipeline's exit code is the last command's code; `cat` succeeds even when `curl` fails.

**Better:** invoke a probe binary directly with deterministic exit codes or use explicit error handling without casual pipes.

### 23.5. Installing packages inside every check

~~~dockerfile
# AVOID: relies on Internet/package manager and mutates filesystem.
HEALTHCHECK CMD apk add --no-cache curl && curl -f http://127.0.0.1:8080/health
~~~

**Wrong:** healthchecks run repeatedly; installing packages each tick wastes time/bandwidth and mutates container layers. Bake required tools at build time or bundle a tiny probe binary.

## 24. Testing side-effect freedom at the application level

Having health handler code that "looks read-only" is not enough. Protect that property with **automated tests**.

### Helpful test types

| Test | What it proves |
| --- | --- |
| **Unit test** | `/health/live` and `/health/ready` handlers never invoke repository write methods. |
| **Integration test with test/mock DB** | Repeated health calls never increment row counts, sequences, or business versions. |
| **Dependency mocks** | Probes never call payment, email, or queue-consume paths. |
| **Light load test** | At target replica counts, probe CPU, DB connections, and latency stay within budget. |
| **Startup test** | Unready before init; ready after init; no migrations triggered inside probes. |
| **Failure injection** | When an essential dependency fails, status updates accurately without retry storms. |
| **Security test** | Health endpoints leak no secrets/internal metadata and allow no writes via GET. |

In the lab, checking `/demo/count` before and after repeated `/health/ready` calls is a simple way to verify state immutability.

In real apps, check for **indirect side effects** too: middleware refreshing sessions, auto-creating users, writing audit rows, polling queues, warming caches, or spawning background tasks per request.

## 25. External healthchecks remain necessary

In-container HEALTHCHECK sees only the **local environment**; it does not prove external infrastructure works.

Example:

| Check type | Runs from where? | What it catches |
| --- | --- | --- |
| Local Docker HEALTHCHECK | Inside container network namespace | Internal listener/handler, basic startup state. |
| Request from peer container | Same Docker/Compose network | Service DNS names, internal routing, container port/networking. |
| Request from host | Docker Engine host | Port publishing and host-side forwarding. |
| External synthetic monitoring | User-like network vantage point | Public DNS, TLS, ingress, reverse proxies, auth, real path. |
| Isolated E2E test | Scheduled pipeline/staging/monitoring | Multi-component business flows and correctness. |

**Never use one probe to replace every layer.** Rather than turning Docker HEALTHCHECK into a heavy E2E suite, place complementary checks at appropriate layers with their own frequencies, timeouts, and credentials.

In production, mutating synthetic transactions must use dedicated test accounts and isolated data with clear lifecycles, low rates, verified cleanup, and zero customer impact.

## 26. Docker Desktop and remote Docker contexts

When Docker CLI connects to Docker Desktop or a remote daemon:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
~~~

**Pay attention:**

- Docker healthchecks run inside containers on the **daemon managing those containers**, not on your laptop simply because you ran `docker inspect` locally.
- `127.0.0.1` inside a healthcheck is the container's loopback. `127.0.0.1` in host `curl` is the loopback of the **machine running `curl`**.
- Docker Desktop runs a Linux VM/backend that can differ in startup speed, resource limits, and port forwarding.
- `docker ps`/`docker inspect` reflect the Docker Engine of your **active context**; never mix staging and production outputs.
- A container on a remote Engine can be healthy while your laptop still cannot reach a published port without proper routing or tunnels.

When debugging, explicitly note the **request origin**, container ID, Docker context, host/port, health status, and timestamp.

## 27. Security and permission boundaries for probes

Because a healthcheck runs periodically inside the container, inspect its privileges:

- Run under the image's **non-root USER** whenever possible; never grant admin privileges just to `curl` an endpoint.
- Never store credentials inside HEALTHCHECK commands or URLs; commands and outputs surface in image metadata, `inspect`, and logs.
- Never turn health endpoints into backdoors for admin actions, migrations, or broad cloud access.
- If readiness checks an authenticated dependency, use internal app signals or minimally scoped tokens/identities—never bake keys into Dockerfiles.
- Never expose detailed health endpoints containing stack traces onto public networks.
- Never enable `--privileged`, `--network host`, or disable TLS just because a probe failed.
- Protect against DoS: an expensive health endpoint can be abused if publicly reachable.
- Keep health checks **idempotent, bounded, and observable**; monitor frequencies and failures without printing sensitive data.

## 28. Troubleshooting table

| Symptom | Possible cause | Verification and resolution |
| --- | --- | --- |
| Container `Up` yet `unhealthy` | Probe failing while main process remains alive. | Check `.State.Health.Log`, exit codes, local requests, and readiness contract. |
| Health stuck `starting` | Startup unfinished, check not passing, or grace period active. | Check timings and logs; verify `interval`/`start-period` and real bootstrap. |
| Healthcheck always fails with `curl: not found` | Runtime image lacks `curl`. | Bundle a fitting probe or use available tools; never install per check. |
| Check works on host yet fails in container | `localhost` or network/DNS differs between environments. | Run probe inside the target container; check listener and endpoint. |
| Healthcheck `healthy` yet users cannot connect | Local probe misses host ports, proxies, public DNS/TLS. | Test from real hosts/clients and ingress layers. |
| Healthcheck marks unhealthy when DB slows while API still serves partially | Readiness overly strict, lacking degradable/essential split. | Trim dependency criteria and design graceful degradation. |
| DB load climbs whenever replicas scale | Probes open DB connections/queries every tick. | Measure probes × replicas; cut fan-out; use cheap/bounded state. |
| Health endpoint inserts rows into DB | Side effect inside handler or middleware. | Separate write paths, test DB rows/transactions, avoid actions in probes. |
| Healthcheck creates sessions on GET | Middleware session refresh or audit writes. | Exempt health routes from business sessions; audit side effects. |
| Healthcheck times out while app runs | Event loop overloaded, heavy probe, or tight timeout. | Measure latency, CPU, queues, probe overhead; tune timeouts/retries. |
| Probe hangs long and spawns multiple processes | Retry loop in script or unbounded dependency calls. | Add deadlines, remove infinite retries, pair Docker + client timeouts. |
| `start-period` did not prevent early unhealthy | Early check passed inside grace, then consecutive fails occurred. | Understand success/failure transition rules; inspect `Health.Log` and startup contract. |
| `unhealthy` yet container does not restart | Docker restart policies do not react to health failures alone. | Check controller/orchestrator setup; implement dedicated remediation. |
| Dependent Compose service starts before API is ready | Missing `service_healthy` or probe ignores readiness. | Verify Compose config, service condition, and startup state. |
| Dependent Compose service stays running when API turns unhealthy | `depends_on` does not supervise/restart continuously post-startup. | Dependent apps need retry/backoff and self-healing. |
| Probe output prints tokens/sensitive responses | Script prints URLs, headers, or bodies to health logs. | Scrub secrets from logs, rotate exposed tokens, shrink output. |
| Browser/worker crashes under frequent probes | Probe consumes heavy CPU/RAM/FDs or triggers heavy tasks. | Profile and budget costs; replace with light internal signals. |
| Health state absent in inspect | Image omits HEALTHCHECK or it was disabled/overridden. | Check `.Config.Healthcheck` and container creation flags. |
| Healthy yet business E2E still fails | Health inspects only a narrow subset of signals. | Add dedicated monitoring/E2E tests instead of bloating internal probes. |

### Short investigation workflow

1. **Right Engine/container?** `docker context show`, `docker ps -a`.
2. **HEALTHCHECK defined?** `docker image inspect` and `docker container inspect`.
3. **Actual results?** `.State.Health.Status`, `.State.Health.Log`, exit codes/timeouts.
4. **Where does the probe run?** Tools/script present? Which container's `localhost`?
5. **What does the handler do?** Queries, writes, queue touches, middleware, or network fan-out?
6. **Actual load?** Replicas × frequency × external calls; measure latency/CPU/DB.
7. **Who consumes health status?** Compose dependencies, operators, or a restart controller?
8. **Fix at the right layer**, then test startup, failure, recovery, and side-effect freedom.

## 29. Case study: healthchecks take down the database during replica scaling

A system runs 30 replicas, each executing a Docker healthcheck every 5 seconds. `GET /health`:

1. Opens a new PostgreSQL connection.
2. Runs `SELECT COUNT(*) FROM orders` on a massive transaction table.
3. Writes the check timestamp to `system_status`.
4. Returns `200` if everything succeeds.

During peak traffic, the database slows down and healthchecks lag. Multiple replicas turn unhealthy, an external controller restarts part of the workload, and a connection storm erupts.

**Root cause analysis:**

- Probe was far heavier than needed to judge whether an API can accept requests.
- Cluster-wide frequency generated non-user queries and transactions.
- The health endpoint **mutated state** and contended for locks/I/O with live traffic.
- The controller restarted on health status, creating a feedback loop.

**Remediation:**

- Liveness reads only event-loop/process responsiveness.
- Readiness reads init state and minimal essential-dependency signals with timeouts and freshness limits.
- Remove writes to `system_status` from the health handler.
- Move deep DB checks to low-frequency dedicated monitoring.
- Tune interval/retries, cap startup concurrency, and avoid restart cascades.
- Load-test at high replica counts and compare DB CPU/queries/locks before and after.

**Success measure:** Healthchecks stay within CPU/time budgets, zero business rows originate from probes, DB load stays flat when scaling replicas, and local vs dependency failures are cleanly separated.

## 30. Case study: a health endpoint silently creates records

A payment-integration service exposes `GET /health`, implemented by reusing "create a zero-amount transaction to verify the payment gateway works."

Initially, running every 30 seconds on a single container went unnoticed. Once scaled across many replicas, it generated huge volumes of fake transactions and audit events, even though most were voided afterward.

**Problem:** "Voiding a transaction" does not erase all side effects: gateways still log events, allocate IDs, fire webhooks, or bill API calls. This shows why **business workflows must never double as Docker HEALTHCHECKs**.

**Design fix:**

- `/health/live` checks local process health.
- `/health/ready` checks init state and minimal connection/circuit-breaker signals needed for serving traffic.
- Payment sandbox synthetic checks move to an isolated scheduled job using test credentials/data, never hitting live payment APIs on every probe.
- Automated tests enforce the rule: calling health N times **creates zero transactions, webhooks, queue messages, or data mutations**.
- Restrict access and output on health routes.

**Lesson:** A health endpoint returning `200` continuously can itself be the hidden source of unwanted costs and corrupted data.

## 31. Self-check questions

**Question 1.** Does `docker ps` reporting `Up` mean an API is ready for business traffic?

*Hint:* No. It reflects only container/process status, not readiness.

**Question 2.** With `HEALTHCHECK --start-period=30s`, does Docker completely skip running probes for the first 30 seconds?

*Hint:* No. Probes still run; failures in grace are normally excluded, yet an early pass can end failure immunity.

**Question 3.** Does standalone Docker Engine auto-restart a running container when health status becomes `unhealthy`?

*Hint:* Not by default. Health status and restart policies are separate mechanisms.

**Question 4.** Why can `GET /health` mutate data despite using HTTP GET?

*Hint:* Handlers or middleware can write to DBs, create sessions, consume queues, or trigger business actions; GET does not automatically enforce safe semantics in code.

**Question 5.** A healthcheck calls three upstreams every 5 seconds across 1,000 replicas. Roughly what is the average dependency load?

*Hint:* About `1000 × 3 / 5 = 600` requests/second, excluding bursts and retries.

**Question 6.** Does a passing local HTTP probe to `127.0.0.1:8080` prove Internet users can reach the app?

*Hint:* No. Port mapping, DNS, TLS, firewalls, and ingress must be tested from external network points.

**Question 7.** Why shouldn't every HEALTHCHECK run a workflow that creates and immediately deletes a test row?

*Hint:* It still allocates IDs, writes transaction logs, emits events, grabs locks, fires webhooks, or incurs irreversible fees.

**Question 8.** A probe script has no timeout when calling a DB. Since Docker `--timeout` is set, is a client timeout still needed?

*Hint:* Yes. A shorter client timeout cleans up resources and logs clear reasons; Docker's deadline is only an outer backstop.

**Question 9.** A `scratch` image's healthcheck calls `curl` and always fails. How do you fix it?

*Hint:* The image lacks `curl`; bundle a real probe binary/script or use external observation rather than assuming a shell exists.

**Question 10.** Does `depends_on: condition: service_healthy` guarantee dependent services restart whenever a dependency later becomes unhealthy?

*Hint:* No. It mainly gates initial startup; apps still need their own retries/backoff.

**Question 11.** In the lab, after 20 healthchecks, `GET /demo/count` still returns `actions=0`. What does this prove?

*Hint:* In the lab model, health handlers do not trigger counter-incrementing actions. Production apps still need checks for indirect side effects.

**Question 12.** If readiness fails because an analytics service goes down while the API still processes checkouts fine, what needs revisiting?

*Hint:* Separate essential from degradable dependencies; readiness should not fail for every non-critical downstream.

## 32. Pre-release HEALTHCHECK checklist

- [ ] Distinguished needs for **liveness, readiness, startup, and functional E2E tests**.
- [ ] Clearly defined what "healthy" means and who consumes the signal.
- [ ] Probes never create, update, or delete business data; never consume/ack queues.
- [ ] Middleware on health routes creates no unwanted sessions or transactions.
- [ ] No migrations, cache rebuilds, package installs, or browser launches inside probes.
- [ ] Every check has an explicit deadline; client timeout is shorter than Docker timeout.
- [ ] `interval` and `retries` tuned to load and detection targets, not needlessly tight by default.
- [ ] `start-period` matches real startup and early-pass rules are understood.
- [ ] Avoided excessive dependency fan-out; checks remain minimal and cheap.
- [ ] Calculated probe load at target replica counts and checked rollout bursts.
- [ ] Probe command/tools exist inside the runtime image with crisp 0/1 exit codes.
- [ ] Checked `docker inspect .State.Health` and `Health.Log` in the right Docker context.
- [ ] Probe output/logs leak no secrets, stack traces, or sensitive data.
- [ ] Understood limits of Docker Compose `service_healthy` and restart policies.
- [ ] Added external host/network monitoring and separate E2E tests as needed.
- [ ] Tested slow startup, dependency outages, recovery, and false-healthy/unhealthy cases.
- [ ] Protected health endpoints against unauthorized access and DoS.
- [ ] Profiled performance of the healthcheck command itself at expected replica scale.

## 33. Summary

**Healthchecks exist to determine application state, never to generate heavy load or mutate data.** In Docker, `HEALTHCHECK` runs periodically inside the container and turns command outcomes into `starting`, `healthy`, or `unhealthy`. Choose timing, timeouts, retries, and startup grace carefully, while remembering Docker Engine **does not auto-restart containers solely for being unhealthy**.

A resilient design separates **lightweight liveness**, **serving-accurate readiness**, **independently bounded startup**, and low-frequency E2E checks in a dedicated monitoring tier. Health routes must never create transactions, mutate databases, consume queues, or trigger migrations; CPU/DB/network and log costs must stay bounded as replicas scale.

Workflow to keep in mind: **define the required signal → write a read-only, bounded probe → configure HEALTHCHECK → inspect status and logs → simulate faults/startup → measure load at scale → verify zero side effects**. This is the foundation for safe, observable Dockerfiles, Compose stacks, and container deployments that avoid cascading failures.

## Official references

- [Docker Docs — Dockerfile HEALTHCHECK reference](https://docs.docker.com/reference/dockerfile/#healthcheck): `HEALTHCHECK` syntax, exit codes, states, interval, timeout, start period, and retries.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--health-*` options, limits, and container behavior.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): reading container state, config, and healthcheck history.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policy semantics and container lifecycle.
- [Docker Docs — Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and `service_healthy`.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `healthcheck`, `depends_on`, `restart`.
- [Docker Docs — Docker networking](https://docs.docker.com/engine/network/): container network namespaces and loopback.
- [RFC 9110 — HTTP safe methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-safe-methods): semantic safety of HTTP GET and server responsibilities.
