# Practicing Healthchecks, Dependencies, and Graceful Shutdown

## Learning Objectives

After completing this lab, you will be able to:

- Explain and directly observe the three Docker container health states — `starting`, `healthy`, and `unhealthy` — distinguishing them from process lifecycle states (`created`/`running`/`exited`).
- Author a **lightweight, read-only, timeout-bounded** HTTP healthcheck using the Python standard library rather than assuming `curl` or `wget` is installed in the image.
- Design `/health/live` and `/health/ready` endpoints, deciding when readiness should check dependencies and when you **should not** call every downstream dependency on every probe.
- Configure `healthcheck.test`, `interval`, `timeout`, `retries`, and `start_period` in Compose, accurately explaining why **`start_period` does not stop probes from running**.
- Use `depends_on: condition: service_healthy` to wait for a dependency to become healthy **during Compose startup**, while recognizing its limits: it is **not** continuous runtime dependency monitoring or cascading restart automation.
- Cross-check `restart` policies, health status, and process exits, avoiding confusing "unhealthy" with "Docker automatically restarts the container."
- Write exec-form `ENTRYPOINT`/`CMD` so the application receives `SIGTERM`, finishes in-flight requests, and closes the server before the timeout.
- Apply `stop_grace_period` alongside `docker stop`, `docker compose stop`, and `docker compose down` in a controlled manner.
- Build a two-service Docker Compose lab (`backend` and `api`) where `backend` has **delayed readiness**, `api` waits for `backend` health, and `/work?seconds=6` demonstrates graceful draining.
- Simulate stopping and recovering a dependency; inspect `docker inspect .State.Health`, `docker compose ps`, `docker compose logs`, and HTTP codes to verify actual behavior.
- Propose production readiness checks covering bounded startup, readiness/traffic SLOs, logs/metrics, retry/backoff, cancellation, capacity, and shutdown budgets.
- Clean up only lab resources without Engine-wide prunes or wiping unrelated volumes; distinguish **expected** behavior from unexecuted experimental claims.

## 1. Deployment Scenario: Process Running Yet Application Not Ready

Consider a two-service system:

~~~text
backend: starts up and warms up data for 10 seconds
api:     needs backend ready to serve client requests
~~~

If you look only at whether containers are `running`:

~~~text
T0: Docker starts backend process.
T1: Backend is still warming up, not yet serving data.
T2: Docker starts api process.
T3: Api calls backend and hits 503/timeout.
T4: Backend finishes warming up.
~~~

An application can be "running" while still returning errors because its dependency is not ready. Starting in **container order** does not equal starting by **readiness condition**.

### Two Techniques Covered Here

1. **Healthcheck** provides Docker with an observable signal of container health.
2. **Compose `depends_on` `condition: service_healthy`** uses a dependency's health signal to gate starting dependent services during specific Compose operations.

### Third Technique

When deploying a new version or stopping a container, the application must **shut down gracefully**: stop accepting new work while letting in-flight work complete within a bounded budget. Healthchecks, dependency gating, and graceful shutdown are **three complementary mechanisms**, none replacing the others.

## 2. Practice System Diagram

~~~mermaid
flowchart TD
    CLIENT["curl on lab host<br/>127.0.0.1:18011"] --> API["api<br/>:8080 inside Compose network"]
    API -->|"HTTP /health/ready or /data"| BACKEND["backend<br/>:8080 internal"]
    PH1["Compose backend healthcheck<br/>python /app/probe.py"] --> BACKEND
    PH2["Compose api healthcheck<br/>python /app/probe.py"] --> API
    DC["Compose depends_on<br/>service_healthy"] -.->|"gate on start"| API
    DC -.-> BACKEND
    STOP["docker compose stop api<br/>SIGTERM"] --> API
    API -->|"wait in-flight /work"| DRAIN["graceful drain + exit"]
~~~

The lab publishes only **api** on **host loopback**. Backend publishes no host port and is reachable strictly by services on the Compose network via hostname `backend`.

**No real database, queue, secrets, host volumes, or Docker socket are used.** Backend plays the role of an internal service with delayed readiness to observe orchestration; it **does not act as a production HA mechanism or database**.

## 3. Container Health Differs From Process Lifecycle

~~~text
Container lifecycle:
  created -> running -> exited / restarting / dead ...

Health status (when HEALTHCHECK is defined):
  starting -> healthy -> unhealthy -> healthy ...
~~~

These two state machines answer different questions:

| Field inspected | Example | Question answered |
| --- | --- | --- |
| `.State.Status` | `running` | Is the primary process/container currently running? |
| `.State.Health.Status` | `starting` | Docker has not yet confirmed healthy or completed checks. |
| `.State.Health.Status` | `healthy` | Recent health probes met the check threshold. |
| `.State.Health.Status` | `unhealthy` | Docker recorded enough consecutive failed checks per policy. |
| `.State.ExitCode` | `0`/`1`/`137` | What code did the primary process exit with? |

A container can be **`running` + `unhealthy`**. That is why you must never rely on a single `docker ps` column to conclude requests are healthy.

### When No Healthcheck Exists

An image/container lacking `HEALTHCHECK` or Compose `healthcheck` may **have no `.State.Health`**. Never interpret a missing Health field as "healthy"; it means **unchecked**.

## 4. What Is a Healthcheck Under the Hood?

Docker Engine periodically executes a configured command inside the container and interprets its **exit status**:

- Exit code `0`: check succeeded.
- Exit code `1`: check failed.
- Exit code `2`: reserved per Dockerfile reference; do not assign custom meanings to it.

Example using Python already present in the image:

~~~dockerfile
HEALTHCHECK --interval=5s --timeout=2s --retries=3 \
  CMD ["python", "/app/probe.py"]
~~~

In Compose, `healthcheck` can be declared per service:

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/probe.py"]
  interval: 5s
  timeout: 2s
  retries: 3
  start_period: 15s
~~~

**Important:** The healthcheck command is not the application's `CMD`. It is a **separate check process** run periodically by the Engine; an image with a healthcheck yet missing a proper app process still won't work.

## 5. Liveness, Readiness, and Startup: Three Different Questions

| Signal type | Question | Illustrative endpoint |
| --- | --- | --- |
| **Liveness** | Is the process alive enough to stay running? | `GET /health/live` |
| **Readiness** | Can this instance accept business traffic right now? | `GET /health/ready` |
| **Startup progress** | Is this instance still in valid initialization? | Startup timeout, grace period, and logs; doesn't always need a separate endpoint. |

Example:

~~~text
Backend process running = true
Backend /health/live     = 200
Backend /health/ready    = 503 during first 10 seconds
Backend /health/ready    = 200 after warm-up
~~~

In Docker Compose/Engine, you pick **one healthcheck command** to drive container Health status. It does not natively separate two independent probe types like some full-featured orchestrators.

### What to Weigh When Picking the Probe

- If using **`/live`**, healthchecks can pass even before the app can reach dependencies.
- If using **`/ready`**, a dependency outage can mark many services `unhealthy` simultaneously while processes stay alive, triggering alerts or cascades if an external watchdog restarts containers based on Health.
- Therefore **match the probe to your orchestration goal**, separating restart-oriented liveness from routing-oriented readiness.

This lab deliberately uses `/health/ready` as its Compose healthcheck to showcase startup gating and outage reactions. **This is an educational choice, not a blanket mandate for every production workload.**

## 6. Healthchecks Must Be Safe, Fast, and Non-Mutating

A sound healthcheck typically:

- Runs inside the container targeting `127.0.0.1` to reach the local app process.
- Reads minimal state with a bounded timeout and minimal output.
- Writes no business data; never creates orders, payments, accounts, or jobs as a test.
- Never runs migrations, installs packages, or executes `docker build`.
- Avoids full-table DB queries or fanning out across many downstream services on every probe.
- Avoids infinite retries and never prints tokens/credentials to stdout/stderr.
- Fails cleanly when sockets, networks, or the app are unresponsive.

**Dangerous anti-pattern:**

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -f http://127.0.0.1:8080/health || true"]
~~~

`|| true` masks failures into exit code 0, producing a **false `healthy` status**. Never add it just to keep containers from turning `unhealthy`.

Another common mistake:

~~~yaml
test: ["CMD", "curl", "-f", "http://127.0.0.1:8080/health"]
~~~

when a minimal image lacks the `curl` binary. Our lab uses the **Python standard library** already in the base image instead of installing extra tools per check.

## 7. Meaning of `interval`, `timeout`, `retries`, and `start_period`

| Property | Effect | Note |
| --- | --- | --- |
| `interval` | Time between scheduled Engine checks. | Too short adds load; depends on probe duration. |
| `timeout` | Max duration for **each** health command run. | Slightly higher than the probe's internal HTTP timeout. |
| `retries` | Consecutive failures to transition `unhealthy`. | Not retries inside a single HTTP probe. |
| `start_period` | Startup grace window for initializing containers. | Checks **still run**; failures are discounted during grace per semantics unless already healthy early. |
| `start_interval` | Custom check cadence during startup grace on supporting Engines. | Don't assume older Engines/Compose plugins support it; unnecessary here. |

### Sample Configuration

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/probe.py"]
  interval: 4s
  timeout: 2s
  retries: 3
  start_period: 15s
~~~

For a backend needing ~10 seconds to warm up, initially you may observe:

~~~text
Container: running
Health:    starting
GET /health/live  -> 200
GET /health/ready -> 503

Once initialization finishes:
Container: running
Health:    healthy
GET /health/ready -> 200
~~~

This is the **expected state progression**; exact timings depend on scheduler cadence, timeouts, and probe alignment.

### The `start_period` Pitfall

`start_period: 15s` **does not tell Docker to sleep 15 seconds before probing**. A probe succeeding early during grace flips the state to `healthy`, after which **subsequent failures count immediately**, even before `start_period` expires. Do not rely on grace windows to hide flaky startup failures.

## 8. Estimating Time to Detect Unhealthy State

With `interval=4s` and `retries=3`, an already healthy instance requires multiple consecutive failed probes before turning `unhealthy`. Actual detection time depends on when failure begins, probe latency, timeout duration, and Engine scheduling — **not rigidly 12 seconds**.

Production must balance:

- **Detecting real failures fast enough** to protect SLOs.
- **Tolerating brief glitches** without overly sensitive cascades.
- **Keeping probe load** modest on backends.
- Sizing startup grace to measured cold starts without masking prolonged failures.

With `R` replicas each making `D` downstream calls per `I` seconds, extra dependency probe load averages roughly:

\[
\text{dependency probes / second} \approx \frac{R \times D}{I}
\]

For instance, 100 replicas each probing 2 downstream services every 5s generate ~**40 downstream checks/s** on average (excluding synchronization jitter and bursts). **Never deploy heavy fan-out healthchecks** across hundreds of replicas without calculating load.

## 9. Short-Form `depends_on` Does Not Mean Readiness

Compose short syntax:

~~~yaml
services:
  api:
    depends_on:
      - backend
~~~

specifies **start/stop ordering**. Compose launches the dependency before the dependent, yet **does not wait for `backend` to report healthy** from short form alone.

While `backend`'s process is up and warming up, `api` can start while `backend` isn't ready yet.

### Long Syntax Requires Healthchecks

~~~yaml
services:
  api:
    depends_on:
      backend:
        condition: service_healthy
~~~

Compose waits until `backend` reaches `healthy` before starting `api` during Compose-managed dependency startup.

**Key constraint:** The name under `depends_on` is a **Compose service name**, not an arbitrary hostname. `backend` must also define a valid healthcheck for `service_healthy` to have meaning.

## 10. `depends_on` Is Not Continuous Dependency Monitoring

Once both services are running:

~~~text
T0: backend = healthy  -> Compose starts api
T1: api = healthy
T2: backend stops/crashes -> backend unavailable
T3: api may remain running, /health/live 200
T4: api /health/ready 503, Docker may report unhealthy
~~~

Compose **does not stop and restart `api`** simply because `backend` turned unhealthy post-startup. `depends_on` is not a background control loop watching `backend` forever.

### Distinguishing `depends_on.restart: true`

Some Compose versions support:

~~~yaml
depends_on:
  backend:
    condition: service_healthy
    restart: true
~~~

`restart: true` **inside a `depends_on` edge** applies only to specific **Compose-driven update/restart operations on the dependency**; it **does not** mean Compose continuously restarts `api` whenever the `backend` process crashes and Engine restarts it.

The lab **leaves this option off** so learners observe `api` staying alive during a `backend` outage.

## 11. `restart` Policy Differs From Healthcheck

Service-level examples:

~~~yaml
restart: "no"
~~~

Or:

~~~yaml
restart: unless-stopped
~~~

This governs container restarts **on process lifecycle/exit events** handled by Docker Engine. It **never implies an `unhealthy` container restarts automatically**.

| Scenario | Behavior with Engine / Compose |
| --- | --- |
| Process exits 1 with `on-failure` | Engine may restart per policy. |
| Process exits with `unless-stopped` | Engine may restart per policy conditions. |
| Process stays up while healthcheck reports `unhealthy` | Container **does not auto-restart merely from healthcheck failure** on standalone Docker Engine. |
| Backend stops after api started | Compose `depends_on` does not continuously recreate api. |
| External orchestrator with health watchdog | May behave differently if **explicitly configured**; check the actual platform. |

The lab sets `restart: "no"` to keep behavior predictable. In production, choosing a restart policy pairs with **liveness design, alerting, backoff, and dependency recovery** — never turn on restart loops to mask readiness bugs.

## 12. Restarting Backend Does Not Make API Replay Failed Requests

While `backend` is down, `GET /data` on `api` returns `503 Service Unavailable`. Once `backend` recovers, **subsequent** requests succeed, while earlier failed requests **are not automatically replayed by Docker**.

For real applications:

- Clients can retry **idempotent** requests using bounded exponential backoff with jitter.
- Writes, payments, and jobs need idempotency keys and business-specific retry policies.
- Workers need timeouts, circuit breakers, and sound queue semantics.
- Healthchecks must never retry infinitely or perform business writes.

This lab uses a read-only GET route to observe outage/recovery and does not model transaction processing.

## 13. Dockerfile `STOPSIGNAL` and PID 1

Docker normally sends `SIGTERM` to the primary process when stopping a Linux container, then waits for a bounded grace period before force-killing if needed.

~~~dockerfile
STOPSIGNAL SIGTERM
CMD ["python", "-u", "/app/service.py"]
~~~

**Exec form** makes the Python process PID 1 inside the container so its Python signal handler receives `SIGTERM` directly.

Counter-example:

~~~dockerfile
CMD python -u /app/service.py
~~~

Shell-form `CMD` wraps the command in `/bin/sh -c`, often leaving the shell as PID 1 without forwarding signals cleanly. When graceful shutdown is needed, use exec form or a wrapper script ending with `exec "$@"`.

### Mechanism Alone Is Not Enough

Switching to exec form **does not magically make an application graceful**. The process must:

1. Catch the signal.
2. Stop accepting new work.
3. Let in-flight work finish within a bounded deadline.
4. Flush/commit/ack cleanly.
5. Close listeners and resources before exiting.

The lab implements all of these steps visibly.

## 14. `stop_grace_period` and Shutdown Budgets

Compose:

~~~yaml
stop_grace_period: 15s
stop_signal: SIGTERM
~~~

Compose/Docker gives the app **up to ~15 seconds to exit** before force-stopping. Against a 6-second request, a 15-second budget **provides headroom** assuming draining and cleanup don't stall.

### Four Timeouts to Align

| Component | Example | Meaning |
| --- | --- | --- |
| Healthcheck client timeout | 0.8 seconds | Bounds the probe's HTTP call. |
| Engine healthcheck timeout | 2 seconds | Bounds the healthcheck subprocess itself. |
| Application request deadline | Max 8 seconds in lab | Bounds in-flight work duration. |
| Stop grace period | 15 seconds | Allows request completion and cleanup before SIGKILL. |

**Never set a grace period shorter than legitimate tasks require** and still expect zero dropped requests. Yet never make it infinite either: production needs deadlines, cancellation, and recovery for stuck tasks.

## 15. Graceful Shutdown Is Not Just `sleep` Before Exiting

Bad pattern:

~~~python
def on_sigterm(signum, frame):
    time.sleep(10)
    raise SystemExit(0)
~~~

Blindly sleeping 10 seconds **neither proves** in-flight tasks finished nor rejects new work arriving in the meantime. Blocking I/O or sleeps inside a signal handler can also deadlock or confuse deadlines.

### Pattern Used in This Lab

- The signal handler merely **sets a stop event**.
- Request handlers reject new work once draining begins.
- In-flight `/work` tasks are allowed to finish within an 8-second cap.
- The main thread invokes `HTTPServer.shutdown()` from a **different thread than the server loop**, closing the listener and waiting for worker threads.
- Explicit logs print: `signal_received`, `drain_start`, `work_done`, `shutdown_complete`.

**Python note:** `BaseServer.shutdown()` must be called while `serve_forever()` runs **in a separate thread** to avoid deadlocking. The lab code deliberately splits the server thread and main thread for this reason.

## 16. When Should Healthchecks Query Dependencies?

Consider two services:

~~~text
api /health/live  -> checks whether api process responds
api /health/ready -> checks api is not draining and backend is ready
~~~

This design works well to **demonstrate** readiness, yet should not be copied blindly into systems with hundreds of services:

- If an API probe fans out to 5 dependencies, one minor outage can flip many APIs unhealthy together.
- If an external controller restarts unhealthy instances, restart cascades can follow.
- If backend health runs a heavy DB query, hundreds of replicas pile load onto an already struggling DB.

### Design Distinction

| Dependency type | Include in readiness? | Consideration |
| --- | --- | --- |
| Critical dependency required for all requests | Often needed for readiness signaling. | Cache state / use bounded probes, avoid N+1 load. |
| Optional service | Usually shouldn't fail the entire API. | Degraded mode / feature-level health. |
| Database with expensive queries | Never scan full tables every 5s. | Lightweight ping, metrics, connection-pool health. |
| Uncontrolled external service | Observe separately. | Avoid triggering global unhealthy cascades. |

Our lab uses one mock backend with a lightweight endpoint, a 0.8s timeout, and zero writes.

## 17. Stopping Backend Before API: Why Order Matters

If the API still takes traffic after the backend has stopped, client requests fail with 503. Systems with dependency chains normally want to **stop dependent services before dependencies**.

Compose respects `depends_on` during Compose-managed lifecycle stops, yet:

- Direct `docker stop BACKEND_CONTAINER` **does not stop the API**.
- A backend can crash or partition unexpectedly.
- Infrastructure crashes or hard kills can bypass ordering.
- Open client sessions or DB transactions are never guaranteed to finish automatically.

Apps must therefore **tolerate runtime dependency outages** even when startup gating is spotless.

## 18. Evidence to Capture During Practice

| Observation | Command / evidence |
| --- | --- |
| Backend process running while warming up | `docker compose ps` and `/health/live` / `/health/ready`. |
| Backend transitions to healthy | `docker inspect .State.Health` and backend logs. |
| API waits for backend | `depends_on.service_healthy`, timestamps in logs and service creation/start. |
| Both healthy | `docker compose ps`, `docker inspect`, `GET /data`. |
| Backend outage | `docker compose stop backend`, HTTP 503 from API, API Health may go unhealthy. |
| API process still alive | `docker inspect .State.Status=running`, `GET /health/live=200`. |
| Dependency recovery | `docker compose start backend`, API readiness returns 503 → 200. |
| Graceful shutdown | `docker compose stop api`, logs showing signal/drain/work_done/shutdown. |
| Scoped project cleanup | `docker compose down`, service containers/network removed, image inspect optional. |

**Never submit expected sample outputs from this guide as proof you ran the lab.** Always capture real results from your own Engine and version.

## 19. Safety Conditions and Preflight

Run the lab strictly on a **Docker Engine/Desktop you are authorized to manage**, never on production, shared contexts, or someone else's daemon.

### Requirements

- Docker Engine and Docker Compose plugin supporting `depends_on.condition: service_healthy`.
- Linux container mode and ability to pull `python:3.12-alpine` (or pre-cached locally).
- Host port **18011** free on loopback `127.0.0.1`; if occupied, pick another port consistently throughout.
- Compose project name `hc011demo` and image `hc011demo:lab` unused by other workloads.
- Dedicated lab directory free of production data, credentials, or secrets.
- Disk space for the Python Alpine image and small container logs.
- Bash/Zsh/WSL for multi-line commands; on Windows PowerShell, run single-line Docker CLI commands or adapt line continuations.

### Read-Only Preflight Commands

~~~bash
docker context show
docker version
docker compose version
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker image ls hc011demo
docker ps -a --filter name=hc011demo
~~~

If the context points to the wrong Engine, names collide with someone else's project/image, or the host port conflicts, **never delete external resources to claim the names**. Switch to a clean test VM/Engine or change prefixes/ports consistently.

### Convention

Outputs mentioned below (`starting`, `healthy`, `503`, `shutdown_complete`) are **grounded expectations from code and config**, not logs from an already executed run on your host.

## 20. Project Layout

Create a dedicated directory such as `hc011-lab/`:

~~~text
hc011-lab/
├── Dockerfile
├── compose.yaml
├── service.py
├── probe.py
└── .dockerignore
~~~

Learners create these files inside their own practice directory. Authoring this guide **did not create extra files outside the assigned Markdown/YAML docs**.

### Why Build Only One Image?

Both Compose services `backend` and `api` use the **same Python image** driven by different `ROLE` values. That reduces Dockerfiles and highlights the difference between:

- **Image:** packaged filesystem and process defaults.
- **Service:** runtime env, dependency policy, healthcheck, host port.
- **Container:** running process instance for a service.

In production, backend and API are usually separate images/services; the lab avoids duplicating boilerplate unnecessarily.

## 21. Writing `service.py` — Imports, Config, and Shared State

Below is the **complete `service.py` file**; key parts are analyzed afterward.

~~~python
import json
import math
import os
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen


ROLE = os.environ.get("ROLE", "api")
PORT = int(os.environ.get("PORT", "8080"))
BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:8080").rstrip("/")
STARTUP_DELAY = float(os.environ.get("STARTUP_DELAY_SECONDS", "0"))

if ROLE not in {"api", "backend"}:
    raise SystemExit("ROLE must be api or backend")
if not (0 <= STARTUP_DELAY <= 120):
    raise SystemExit("STARTUP_DELAY_SECONDS must be between 0 and 120")
if PORT != 8080:
    raise SystemExit("This lab uses PORT=8080")

started_at = time.monotonic()
stop_requested = threading.Event()
active_lock = threading.Lock()
active_requests = 0


def backend_local_ready():
    return (
        not stop_requested.is_set()
        and time.monotonic() - started_at >= STARTUP_DELAY
    )


def dependency_ok(path):
    try:
        with urlopen(f"{BACKEND_URL}{path}", timeout=0.8) as response:
            response.read(256)
            return response.status == 200
    except (URLError, TimeoutError, OSError, ValueError):
        return False


def is_ready():
    if stop_requested.is_set():
        return False
    if ROLE == "backend":
        return backend_local_ready()
    return dependency_ok("/health/ready")


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            print("client_disconnected", flush=True)

    def log_message(self, fmt, *args):
        path = urlsplit(self.path).path
        if not path.startswith("/health/"):
            print(
                f"http role={ROLE} path={path} result={fmt % args}",
                flush=True,
            )

    def do_GET(self):
        global active_requests
        parsed = urlsplit(self.path)

        if parsed.path == "/health/live":
            self.reply(200, {"role": ROLE, "live": True})
            return

        if parsed.path == "/health/ready":
            ok = is_ready()
            self.reply(
                200 if ok else 503,
                {"role": ROLE, "ready": ok},
            )
            return

        if parsed.path == "/data":
            if ROLE == "backend":
                if not backend_local_ready():
                    self.reply(503, {"error": "backend_not_ready"})
                else:
                    self.reply(200, {"source": "backend", "value": "demo"})
                return

            if stop_requested.is_set() or not dependency_ok("/data"):
                self.reply(503, {"error": "backend_unavailable"})
            else:
                self.reply(200, {"source": "api", "value": "demo"})
            return

        if parsed.path == "/work" and ROLE == "api":
            values = parse_qs(parsed.query).get("seconds", ["3"])
            try:
                seconds = float(values[0])
            except (ValueError, IndexError):
                self.reply(400, {"error": "invalid_seconds"})
                return

            if not math.isfinite(seconds) or not (0 <= seconds <= 8):
                self.reply(400, {"error": "seconds_must_be_0_to_8"})
                return

            with active_lock:
                if stop_requested.is_set():
                    self.reply(503, {"error": "draining"})
                    return
                active_requests += 1

            try:
                print(f"work_started seconds={seconds}", flush=True)
                time.sleep(seconds)
                print("work_done", flush=True)
                self.reply(200, {"work": "completed", "seconds": seconds})
            finally:
                with active_lock:
                    active_requests -= 1
            return

        self.reply(404, {"error": "not_found"})


def on_signal(signum, _frame):
    print(f"signal_received name={signal.Signals(signum).name}", flush=True)
    stop_requested.set()


signal.signal(signal.SIGTERM, on_signal)
signal.signal(signal.SIGINT, on_signal)

server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
server.daemon_threads = False
server.block_on_close = True
server_thread = threading.Thread(target=server.serve_forever)
server_thread.start()

print(f"service_started role={ROLE} port={PORT} pid={os.getpid()}", flush=True)
try:
    while not stop_requested.wait(0.2):
        pass
finally:
    with active_lock:
        in_flight = active_requests
    print(f"drain_start in_flight={in_flight}", flush=True)
    server.shutdown()
    server.server_close()
    server_thread.join()
    print("shutdown_complete", flush=True)
~~~

### Safety Properties of the Program

- Handles only small GET routes, **performing zero database or filesystem writes**.
- `/work` caps duration at **8 seconds**, preventing unbounded tasks.
- `dependency_ok` enforces a 0.8-second HTTP timeout and reads at most 256 bytes.
- `/health/ready` checks local state and a tiny dependency probe; runs no migrations and mutates no data.
- `log_message` suppresses noisy access logs for `/health/` probes.
- Server thread runs separately from the main thread so `server.shutdown()` cannot deadlock.
- `daemon_threads=False` and `block_on_close=True` force main to wait for worker threads during shutdown.
- Process handlers use no databases or distributed locks; this is a lifecycle lab, not a production web server design.

**Never expose `http.server` directly as a public production HTTP server**: it lacks TLS/hardening, admission control, and production connection management found in production ASGI/WSGI servers.

## 22. Reading `service.py` by Lifecycle Phase

### Startup

~~~text
Start process
  -> read ROLE, PORT, and STARTUP_DELAY
  -> bind HTTP server on port 8080
  -> run serve_forever inside server thread
  -> main thread waits on stop_requested
~~~

When `ROLE=backend`, `/health/ready` returns 503 until the warm-up period elapses. When `ROLE=api`, readiness depends on a lightweight HTTP check to `http://backend:8080/health/ready` across the Compose network.

### Request Handling

~~~text
GET /health/live  -> 200 while process responds
GET /health/ready -> 200 or 503 based on readiness
GET /data         -> backend data or 503 if dependency unavailable
GET /work         -> api simulates 0-8s of work
~~~

`/work` **does not call backend** so the lab focuses cleanly on draining in-flight API work during stop. Real applications may have requests mid-DB transaction or queue interaction requiring dedicated cancellation/commit/rollback semantics.

### Shutdown

~~~text
SIGTERM -> signal handler sets stop_requested
           |
           v
main: drain_start
      server.shutdown()
      server.server_close() waits for existing worker threads
      server_thread.join()
      shutdown_complete
      process exits
~~~

### Why Doesn't the Signal Handler Call `server.shutdown()` Directly?

Signal handlers must stay tiny; ours only sets an event. The main thread executes cleanup once woken. Per Python standard library rules, `BaseServer.shutdown()` requires `serve_forever()` to run in a separate thread to prevent deadlock; this design satisfies that requirement.

## 23. Writing `probe.py` — Minimal Health Command

Create `probe.py`:

~~~python
import sys
from urllib.error import URLError
from urllib.request import urlopen


def main():
    try:
        with urlopen(
            "http://127.0.0.1:8080/health/ready",
            timeout=0.8,
        ) as response:
            response.read(256)
            return 0 if response.status == 200 else 1
    except (URLError, TimeoutError, OSError, ValueError):
        return 1


if __name__ == "__main__":
    sys.exit(main())
~~~

### Purpose of Each Line

- `127.0.0.1:8080` targets **loopback inside the inspected container**, not the Docker host.
- Path `/health/ready` is a read-only HTTP GET causing no business state mutation.
- HTTP client timeout **0.8 seconds** stays comfortably under Docker's **2-second** healthcheck timeout.
- Exits `0` on healthy and `1` on failure.
- Prints no response bodies, credentials, or noisy output.

### Why Avoid Checking the Entire System?

Here `api` readiness probes `backend`, and `backend` checks only warm-up elapsed time. Each API replica emits one brief dependency call per probe. Production designs need **probe load budgeting, circuit breaking, read-only probes, and targeted alerts** rather than fan-out probes that overload an unhealthy backend.

## 24. Shared `Dockerfile` for Both Services

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY service.py probe.py /app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8080
STOPSIGNAL SIGTERM

CMD ["python", "-u", "/app/service.py"]
~~~

### Explanation

- The base image includes the Python standard library and `/bin/sh`, yet the lab needs no shell to start the app.
- `COPY` pulls only the two scripts rather than copying the whole folder.
- `PYTHONDONTWRITEBYTECODE=1` avoids unnecessary `__pycache__` writes.
- Numeric UID 10001 needs no root privileges to bind port 8080.
- `EXPOSE` is **metadata** only; it does not publish 8080 to the host.
- `STOPSIGNAL SIGTERM` documents the expected shutdown signal.
- `CMD` uses **exec form**: the Python process runs directly as PID 1.

### Why Omit `HEALTHCHECK` From the Dockerfile?

The lab declares healthchecks **on the Compose services** so intervals and start periods are visible and easily tweaked without rebuilding the image. You can embed `HEALTHCHECK` in a Dockerfile when images should carry default probes, noting Compose `healthcheck` can **override** image defaults.

**One image serves both `backend` and `api`** because `ROLE` is runtime configuration rather than a build-time `ARG` or split codebase.

## 25. Writing `.dockerignore`

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__/
*.pyc
*.db
*.db-*
secrets/
output/
~~~

Only `service.py` and `probe.py` enter the image. Never embed API tokens, private keys, or host databases in the build context. In other labs needing build-time secrets, use BuildKit secret mounts rather than `ARG` or `ENV`.

**Note:** Ignore files do not guarantee complete security if a Dockerfile fetches secrets elsewhere or a CI builder runs with elevated permissions; always audit image sources, build inputs, and permissions.

## 26. Writing `compose.yaml`: Healthchecks, Dependencies, and Shutdown

~~~yaml
name: hc011demo

services:
  backend:
    build:
      context: .
    image: hc011demo:lab
    environment:
      ROLE: backend
      PORT: "8080"
      STARTUP_DELAY_SECONDS: "10"
    healthcheck:
      test: ["CMD", "python", "/app/probe.py"]
      interval: 4s
      timeout: 2s
      retries: 3
      start_period: 15s
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: "no"
    read_only: true

  api:
    image: hc011demo:lab
    environment:
      ROLE: api
      PORT: "8080"
      BACKEND_URL: "http://backend:8080"
      STARTUP_DELAY_SECONDS: "0"
    depends_on:
      backend:
        condition: service_healthy
    ports:
      - "127.0.0.1:18011:8080"
    healthcheck:
      test: ["CMD", "python", "/app/probe.py"]
      interval: 4s
      timeout: 2s
      retries: 3
      start_period: 15s
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: "no"
    read_only: true
~~~

### Key Image Note

`backend` defines `build` and `image: hc011demo:lab`, whereas `api` references **the same local image**. Therefore **build `backend` first** with `docker compose build backend`; never assume Compose builds an image for `api` when only `image:` is declared.

### Key Network Note

Compose creates a default project network. Hostname `backend` resolves to the backend service on that network, so **never use `localhost` inside `api` to reach `backend`**: `127.0.0.1` inside `api` is **the `api` container itself**, not `backend`.

Meanwhile, each container's healthcheck calls `127.0.0.1` because it probes **the process inside that exact container**. Those two contexts differ without contradiction.

### Key Mount Note

The lab uses **no volumes or bind mounts** and sets `read_only: true` on root filesystems. All state is ephemeral and reproducible, eliminating risk of deleting user data during cleanup.

### Key Health Note

Both `backend` and `api` probe `/health/ready`. When `backend` stops, `api` can transition to `unhealthy` after repeated failed checks while its process remains running. This is **deliberate for observation**, not a prescription for production liveness probes.

## 27. Validate the Compose Config Before Changing the Environment

Inside `hc011-lab`:

~~~bash
docker context show
docker compose config
docker compose config --services
~~~

Verify:

- Compose project name is `hc011demo`.
- Exactly two services exist: `backend` and `api`.
- `api.depends_on.backend.condition` equals `service_healthy`.
- API publishes solely on loopback `127.0.0.1:18011`.
- No `volumes`, bind mounts, secrets, or privileged flags exist.
- `stop_grace_period` is 15 seconds.
- `restart: "no"` is intact, with no health-triggered restart policies.

If the effective model differs unexpectedly due to override files, profiles, or env vars, **stop before `up`**. Never alter a production Compose file to run this lab.

## 28. Build the Image Once

~~~bash
docker compose build backend
docker image ls hc011demo
docker image inspect \
  --format 'Cmd={{json .Config.Cmd}} User={{.Config.User}} StopSignal={{.Config.StopSignal}}' \
  hc011demo:lab
~~~

### Expectations

- Tag `hc011demo:lab` exists locally on the **lab Engine**.
- `CMD` is `["python","-u","/app/service.py"]`.
- `User` is `10001:10001`.
- `StopSignal` is `SIGTERM`.

**Never run `docker image prune -a` to reclaim space if a build fails.** Debug Dockerfile/context/network errors first; clean up only test artifacts you own.

### Why Build Before `up`?

Because `api` specifies `image: hc011demo:lab` without `build:`, an explicit build prevents Compose from searching or pulling an unexpected remote image of that name. Production should use **fully qualified repositories and pinned digests**; the lab uses a local tag for simplicity.

## 29. Start Backend Alone and Observe Delayed Readiness

~~~bash
docker compose up -d backend
docker compose ps
docker compose logs --tail 20 backend
~~~

Immediately after starting, Docker may show:

~~~text
backend   Up ... (health: starting)
~~~

This is illustrative output; exact formatting varies by Compose version. Backend already has an HTTP listener up, yet readiness still returns 503 for the first 10 seconds.

### Inspect Directly Inside the Backend Container

~~~bash
docker compose exec -T backend \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health/live", timeout=1).status)'
~~~

Expect `200`. To test `/health/ready`, run:

~~~bash
docker compose exec -T backend python /app/probe.py
~~~

Exits `1` before ready and `0` once ready; **an initial exit `1` is expected**, not a lab error.

### Read Health Status From the Engine

~~~bash
cid=$(docker compose ps -q backend)
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' "$cid"
docker inspect --format '{{json .State.Health.Log}}' "$cid"
~~~

The commands above target Bash/Zsh/WSL. On PowerShell, assign:

~~~powershell
$cid = docker compose ps -q backend
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' $cid
docker inspect --format '{{json .State.Health.Log}}' $cid
~~~

### After Backend Warms Up

Backend flips to `healthy` once the probe succeeds. Avoid timing an exact 10-second mark from `docker compose up` to `healthy`: Docker Engine healthcheck scheduling and container startup add their own latency.

## 30. Start API Gated by Dependency Health

While `backend` is still `starting`, run:

~~~bash
docker compose up -d api
docker compose ps
docker compose logs --tail 20 api backend
~~~

Compose honors `depends_on.condition: service_healthy` by **waiting until `backend` turns healthy before creating/starting `api`** during that Compose operation.

### If Backend Was Already Healthy When You Ran `up`

`api` starts immediately; that **does not** mean `depends_on` was ignored. To watch the waiting phase reliably on the lab Engine, stop and recreate both lab services (or raise `STARTUP_DELAY_SECONDS` to a bounded value) and repeat.

**Never set an excessively large delay** and never run delay experiments on production.

### Evidence to Record

- Compose model specifies long-form `depends_on`.
- Backend health transitions from `starting` to `healthy`.
- Log `service_started role=backend` appears before `service_started role=api`.
- API started after dependency readiness in an observed cold start.

**Note:** Log timestamps clarify ordering, yet never replace checking Docker Engine Health state and real requests.

## 31. Test API Endpoints From the Host

Lab publishing:

~~~text
Host loopback: 127.0.0.1:18011
API container: 8080
Backend container: 8080 (unpublished)
~~~

On Bash/Zsh with `curl`:

~~~bash
curl --fail-with-body --max-time 3 \
  http://127.0.0.1:18011/health/live

curl --fail-with-body --max-time 3 \
  http://127.0.0.1:18011/health/ready

curl --fail-with-body --max-time 3 \
  http://127.0.0.1:18011/data
~~~

On Windows PowerShell, use `curl.exe` or `Invoke-WebRequest` as appropriate; avoid mistaking PowerShell 5.1's `curl` alias for GNU curl.

### Expected Responses

~~~json
{"role": "api", "live": true}
~~~

~~~json
{"role": "api", "ready": true}
~~~

~~~json
{"source": "api", "value": "demo"}
~~~

API `/data` calls backend `/data` with a 0.8-second timeout and returns mock JSON **without creating or modifying real data**.

### If `curl --fail-with-body` Is Unsupported

`--fail-with-body` requires a recent curl build; alternatively run:

~~~bash
curl -i --max-time 3 http://127.0.0.1:18011/data
~~~

`-i` prints HTTP headers so you read `200`/`503` directly. Missing host `curl` is a workstation tooling gap, not a backend healthcheck failure — container probes run Python internally.

## 32. Observe `State.Health` and Process State Side by Side

With both services running:

~~~bash
docker compose ps -a

api_id=$(docker compose ps -q api)
backend_id=$(docker compose ps -q backend)

docker inspect \
  --format 'API process={{.State.Status}} health={{.State.Health.Status}}' \
  "$api_id"

docker inspect \
  --format 'BACKEND process={{.State.Status}} health={{.State.Health.Status}}' \
  "$backend_id"
~~~

On PowerShell:

~~~powershell
$apiId = docker compose ps -q api
$backendId = docker compose ps -q backend
docker inspect --format 'API process={{.State.Status}} health={{.State.Health.Status}}' $apiId
docker inspect --format 'BACKEND process={{.State.Status}} health={{.State.Health.Status}}' $backendId
~~~

### Inspect Health Logs Without Guessing

~~~bash
docker inspect --format '{{json .State.Health.Log}}' "$api_id"
docker inspect --format '{{json .State.Health.Log}}' "$backend_id"
~~~

`Health.Log` keeps recent check entries showing `Start`, `End`, `ExitCode`, and `Output`. Output is empty because `probe.py` **stays silent**, intentionally avoiding log spam or leaking info.

### Inspect Configuration Sources

~~~bash
docker inspect --format '{{json .Config.Healthcheck}}' "$api_id"
docker inspect --format '{{json .HostConfig.RestartPolicy}}' "$api_id"
docker inspect --format '{{.Config.StopSignal}}' "$api_id"
~~~

Cross-check against your Compose model. **Never confuse `.Config.Healthcheck` (policy) with `.State.Health` (execution result).**

## 33. Simulate a Backend Outage After the Stack Is Healthy

Strictly on the **lab project**, stop backend intentionally:

~~~bash
docker compose stop backend
docker compose ps -a
~~~

The API keeps running:

~~~bash
curl -i --max-time 3 http://127.0.0.1:18011/health/live
curl -i --max-time 3 http://127.0.0.1:18011/health/ready
curl -i --max-time 3 http://127.0.0.1:18011/data
~~~

### Expected Outcomes

| API endpoint | Expected status | Reason |
| --- | --- | --- |
| `/health/live` | HTTP 200 | API process and HTTP server remain alive. |
| `/health/ready` | HTTP 503 | Backend is unavailable to readiness probe. |
| `/data` | HTTP 503 | Backend `/data` fails to respond. |

**Key takeaway:** The API process **remains `running`** even as readiness fails. On standalone Engine/Compose, a backend outage **does not automatically stop or recreate the API container** simply because `depends_on` governed startup.

### Wait for Healthcheck to Reflect the Outage

After a few healthcheck intervals:

~~~bash
docker compose ps -a
api_id=$(docker compose ps -q api)
docker inspect --format \
  'process={{.State.Status}} health={{.State.Health.Status}}' \
  "$api_id"
~~~

API health transitions to `unhealthy` after the configured consecutive failures; exact timing varies with healthcheck scheduling.

**Never use `docker kill` or delete the backend container to simulate an outage.** `docker compose stop backend` is clean, easily reversible, and preserves state.

## 34. Recover Backend and Watch API Self-Heal to Healthy

~~~bash
docker compose start backend
docker compose ps -a
docker compose logs --tail 20 backend
~~~

When the **new** backend process starts, `STARTUP_DELAY_SECONDS=10` starts fresh from process launch; readiness remains 503 during that warm-up window.

Monitor API:

~~~bash
curl -i --max-time 3 http://127.0.0.1:18011/health/ready
curl -i --max-time 3 http://127.0.0.1:18011/data

api_id=$(docker compose ps -q api)
docker inspect --format '{{.State.Health.Status}}' "$api_id"
~~~

Once backend turns healthy and enough API probes pass, API readiness returns 200 and Docker Health flips back to `healthy` **without recreating the API container**.

### What This Proves

- `depends_on.service_healthy` is **startup gating**, not a cascading shutdown trigger.
- API handles dependency unavailability cleanly with HTTP 503 instead of crashing in loops.
- Once the dependency recovers, **new requests** succeed without forcing an API restart.
- No business state was duplicated or corrupted because only GETs ran.

### Limitation

Real production apps can hold broken connection pools, tripped circuit breakers, stale DNS caches, or half-finished transactions; they need genuine reconnect/backoff logic. **Never assume every app recovers automatically just because our Python demo opens a fresh `urllib` call per request.**

## 35. Practicing Graceful Shutdown With No In-Flight Requests

With backend recovered and API healthy, stop the API:

~~~bash
docker compose stop api
docker compose ps -a
docker compose logs --tail 30 api
~~~

Expect logs containing events:

~~~text
service_started role=api port=8080 pid=1
signal_received name=SIGTERM
drain_start in_flight=0
shutdown_complete
~~~

Docker delivers SIGTERM to PID 1, the Python handler sets the event, and the main thread shuts down the HTTP server cleanly before exiting.

### Verify Exit Status

~~~bash
api_id=$(docker compose ps -aq api)
docker inspect \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' \
  "$api_id"
~~~

Notice `-a` in `docker compose ps -aq api` so stopped containers are included. Under this lab implementation, exit code is `0` on clean shutdown.

### Start API Back Up

~~~bash
docker compose start api
docker compose ps -a
~~~

Start API only after backend is healthy; if backend recently restarted and is still warming, API readiness temporarily reports 503. **Never assume every `docker compose start` enforces identical dependency gating as a fresh `docker compose up` creation.**

## 36. Practicing Graceful Shutdown During an In-Flight `/work` Request

This test requires **two terminals** targeting the same lab Docker Engine. API must be running, backend recovered, and host port `18011` reachable.

### Terminal A — Send a 6-Second Request

~~~bash
curl -i --max-time 12 \
  'http://127.0.0.1:18011/work?seconds=6'
~~~

If you want to watch logs live:

~~~bash
docker compose logs --follow api
~~~

Run `logs --follow` in a separate window or stop it once you observe the needed lines; avoid leaving log followers hanging indefinitely.

### Terminal B — Confirm the Request Started

~~~bash
docker compose logs --tail 20 api
~~~

Only once you see:

~~~text
work_started seconds=6.0
~~~

stop the API while the request is still executing:

~~~bash
docker compose stop api
~~~

**Timing matters:** Waiting longer than 6 seconds lets the request finish before stop arrives, **failing to prove in-flight request draining**. Repeat cleanly if needed.

### What Terminal A and Logs Should Show

Terminal A should receive HTTP 200 with:

~~~json
{"work": "completed", "seconds": 6.0}
~~~

API logs should show:

~~~text
work_started seconds=6.0
signal_received name=SIGTERM
drain_start in_flight=1
work_done
shutdown_complete
~~~

**This output illustrates stopping mid-request.** Interleaving between HTTP access log lines and signal event lines can vary slightly across threads, yet seeing `work_done` before `shutdown_complete` proves the worker thread was allowed to finish.

### Why Wasn't the Container Force-Killed Immediately?

`stop_grace_period: 15s` grants the process a bounded shutdown window; the program joins worker threads (capped at 8 seconds in the lab) before exiting. Exceeding the deadline lets the runtime force-kill it and fail the client request.

**Never drop `stop_grace_period` to 1 second in production** just to see if an app survives. On a disposable lab, you can experiment with shorter timeouts while recognizing it as an intentional negative test.

## 37. Graceful Shutdown at Container Level vs Compose Service Level

When checking a specific container:

~~~bash
# Read the running API container ID; do not guess names.
api_id=$(docker compose ps -q api)
docker inspect --format '{{.Config.StopSignal}}' "$api_id"
docker inspect --format '{{json .Config.Cmd}}' "$api_id"
~~~

For that verified container:

~~~bash
docker stop --timeout 15 "$api_id"
~~~

This stops **that specific container** without invoking Compose's dependency lifecycle orchestration.

### Comparison

| Command | Scope |
| --- | --- |
| `docker stop CONTAINER` | Single container ID/name. |
| `docker compose stop api` | The `api` service inside the current Compose project. |
| `docker compose down` | Stops and removes Compose-managed containers/network; keeps named volumes unless `-v` is passed. |
| `docker kill CONTAINER` | Sends a forced signal immediately; not a default graceful stop. |

In this lab, **prefer `docker compose stop api`**. Use `docker stop` only after verifying IDs to understand the container-level boundary.

## 38. Control Thought Experiment: App Without a SIGTERM Handler

If an app ignores SIGTERM or a shell wrapper sits at PID 1 without forwarding signals, the flow looks like:

~~~text
docker stop API
  -> SIGTERM hits shell PID 1
  -> child app keeps running or gets orphaned
  -> grace period expires
  -> SIGKILL / unexpected exit code
~~~

This is a **conceptual comparison**; do not break the lab app to hang and force-kill it.

### Real-World Causes

- Dockerfile uses `CMD python app.py` instead of exec form.
- Entrypoint script omits `exec "$@"`.
- App catches the signal yet fails to close listeners or drain tasks.
- App hangs inside a transaction, lock, or network call outlasting grace.
- Child processes are not properly shut down and reaped.
- An external orchestrator sends SIGTERM concurrently with other lifecycle events.

**Never conclude every exit code `137` comes from shell-form CMD**; it can also stem from OOM kills, manual `docker kill`, or runtime timeouts. Check `docker inspect .State.OOMKilled`, logs, and host events.

## 39. Reading Logs Without Burying Business Requests Under Healthchecks

~~~bash
docker compose logs --tail 50 api backend
docker compose ps -a
~~~

With probes running every 4 seconds, logging every `/health/ready` call creates noise. The lab deliberately **omits health requests from access logs**, while `docker inspect .State.Health.Log` still preserves recent probe outcomes.

### Signal Classification

| Log line or field | Interpretation |
| --- | --- |
| `service_started role=backend` | Backend process is listening; not necessarily ready yet. |
| `service_started role=api` | API process started. |
| `State.Health.Status=healthy` | Container healthcheck passing. |
| `work_started` | A simulated work request began. |
| `signal_received name=SIGTERM` | Primary process caught shutdown signal. |
| `drain_start in_flight=1` | Main thread began shutdown with one active request. |
| `work_done` | Handler finished simulated work. |
| `shutdown_complete` | HTTP server and worker threads closed cleanly before exit. |

Never log access tokens, sensitive request bodies, or raw auth headers when implementing similar logging in production.

## 40. Distinguishing `docker compose up --wait` From `depends_on`

On Compose plugins supporting `--wait`:

~~~bash
# Optional when wanting the CLI to block until services are running/healthy:
docker compose up -d --wait
~~~

`--wait` is a **CLI operation flag** that blocks until target services reach running/healthy conditions; it is not a persistent watchdog after the command returns.

| Mechanism | What does it wait for? | Scope |
| --- | --- | --- |
| `depends_on: service_started` / short form | Dependency started. | Service relationship during Compose startup. |
| `depends_on: service_healthy` | Dependency reports healthy status. | Gates dependent service launch. |
| `docker compose up --wait` | Included services become running/healthy within CLI timeout. | The CLI invocation itself. |
| Docker Engine healthcheck | Periodic probes updating Health status. | Individual container state. |
| External monitoring | SLOs, latency, correctness, and dependency health. | Ongoing post-deploy operations. |

**CLI exit 0 still does not prove live user transactions succeed.** Release gates should test HTTP traffic, data integrity, metrics, and stop/restart behavior.

## 41. `start_period` vs Restart Policy vs `stop_grace_period`

Three fields sharing "period" or "restart" are often mixed up:

~~~yaml
healthcheck:
  start_period: 15s
  interval: 4s
restart: "no"
stop_grace_period: 15s
~~~

**Breakdown:**

- `healthcheck.start_period`: failure grace period while the **container is starting**.
- `restart`: Engine restart rule when a container **exits**.
- `stop_grace_period`: window granted for graceful shutdown on **stop**.

They govern **three completely different phases**. Raising `start_period` will not give `/work` more time during stop; raising `stop_grace_period` will not make `backend` warm up faster; setting `restart: always` will not repair an unavailable dependency.

## 42. Multiple Replicas and Avoiding Thundering Herds

With multiple API replicas, every `/health/ready` probe calls `backend`. Deploying 100 API containers at once yields:

~~~text
100 API probes -> single backend
                -> request bursts / timeouts
                -> many APIs report unhealthy
                -> external watchdog restarts more containers
~~~

The lab runs only **one API and one backend**. In production:

- Measure per-replica probe cost and aggregate load.
- Cache readiness state locally with bounded re-evaluation where appropriate.
- Avoid fanning out health probes across every downstream service or running expensive DB queries.
- Decouple liveness from critical dependency readiness whenever restart policies risk cascading restarts.
- Add jitter and backoff to app retries rather than synchronized retry bursts.
- Rely on external LB readiness checks and dedicated SLO monitoring.

**Probe tweaks can reshape cluster-wide behavior**, not just one endpoint. Test changes in staging and verify failure modes.

## 43. Strictly Scoped Lab Cleanup

### Step 1 — Verify the Exact Project

~~~bash
docker context show
docker compose config --services
docker compose ps -a
docker image ls hc011demo
~~~

Confirm only your lab `backend` and `api` services and `hc011demo:lab` image appear.

### Step 2 — Stop and Remove Project Containers/Network

~~~bash
docker compose down
docker compose ps -a
~~~

`docker compose down` normally stops and removes Compose-managed containers and networks. This lab created no volumes or bind mounts. **Never add `-v`** needlessly.

### Step 3 — Local Image

Once certain `hc011demo:lab` was created strictly for this lab and no containers reference it:

~~~bash
docker image inspect hc011demo:lab
docker image rm hc011demo:lab
~~~

If removal fails because a container still references it, check running/stopped containers cleanly; **never force with `docker image rm -f`**, and never run `docker image prune -a` or `docker system prune --volumes`.

### Step 4 — Host Lab Files

`Dockerfile`, `service.py`, `probe.py`, `compose.yaml`, and `.dockerignore` live strictly inside **your dedicated lab directory**; never delete other host folders. Save redacted command logs and evidence per policy if desired.

### Step 5 — Final Check

~~~bash
docker compose ps -a
docker image ls hc011demo
~~~

**Do not delete the `python:3.12-alpine` base image**, as other projects may share it.

## 44. Case Study: Database Process Running Yet Application Connections Fail

### Context

A Compose project runs PostgreSQL (`db`) and an app (`api`). Legacy config:

~~~yaml
services:
  api:
    depends_on:
      - db
~~~

The DB container enters `running`, yet PostgreSQL is still replaying recovery logs, executing init scripts, or not yet accepting sockets. `api` starts immediately, fails to connect, and exits.

### Analysis

Short-syntax `depends_on` dictates **start order** rather than a DB readiness gate. A DB container shows `running` well before its database engine is ready for connections.

### Solution

1. Give the DB an **engine-appropriate**, lightweight healthcheck such as `pg_isready` for PostgreSQL.
2. Have `api` declare `depends_on: {db: {condition: service_healthy}}` when Compose orchestrates startup.
3. Still implement bounded reconnect/backoff in `api` if the DB drops **after startup**.
4. Never test DB health by inserting/deleting business rows.
5. Monitor actual query errors and latency, not merely container Health state.

**Never put `pg_isready` in an image lacking that binary**, nor mistake an open TCP socket for proof that schema migrations finished.

## 45. Case Study: Healthcheck Always Healthy Because It Hides Failures

### Context

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/ready || true"]
~~~

The API returns 503, yet Docker Health stays `healthy` because the shell line exits 0 via `|| true`.

### Fix

- Probes must exit non-zero whenever health criteria fail.
- Use `curl -f`/`wget` only when present in the image, and always configure an explicit HTTP timeout.
- With Python stdlib, use a minimal probe script like our `probe.py`.
- Test by intentionally taking a dependency offline in **staging/lab**.
- Inspect `.State.Health.Log[].ExitCode` alongside actual HTTP codes rather than reading `docker ps` alone.

**Never tweak a healthcheck just to turn dashboards green.** Fix the health definition and underlying service instead of swallowing exit codes.

## 46. Case Study: Docker Does Not Restart an Unhealthy Container

### Context

An operator sets:

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/probe.py"]
restart: unless-stopped
~~~

The container stays running while probes fail continuously, showing `unhealthy`. The operator assumed `restart: unless-stopped` would recreate it automatically when Health failed.

### Cause

Standalone Docker Engine restart policies respond to **container exits** per policy semantics. **Unhealthy is not an exit.** While the primary process stays alive, the Engine **does not restart containers by default** simply for turning unhealthy.

### Remediation

- Fix the underlying readiness cause: dependencies, ports, process health, credentials, config.
- Design the app to recover cleanly once transient dependency outages clear.
- Add explicit monitoring/alerting or an orchestrator policy if task replacement on health failure is genuinely desired.
- Avoid external watchdogs restarting entire fleets simultaneously during a central dependency blip.

**Diagnostic rule:** `.State.Status=running` and `.State.Health.Status=unhealthy` frequently hold simultaneously.

## 47. Case Study: Every Replica Turns Unhealthy During a Redis Slowdown

### Context

An API runs 200 replicas. Every healthcheck calls Redis 3 times and checks the DB twice. A slow Redis causes probes to time out; an external restart controller starts restarting API containers en masse.

### Consequences

- An already overloaded Redis absorbs hundreds more probe requests/s.
- Many API replicas mark `unhealthy` despite still being able to serve non-Redis endpoints.
- Mass restarts flush local caches and spike startup CPU load.
- Users experience a broader outage than the original Redis slowdown.

### Redesign

1. Separate liveness (process alive) from feature-level dependency readiness.
2. Classify **critical vs optional dependencies** per route.
3. Cache readiness state or use minimal probes with tight timeouts and dedicated metrics.
4. Disable automatic restarts triggered by readiness failures when cascades are possible.
5. Calculate probe load (`replicas × calls / interval`) including burst peaks.
6. Use circuit breakers, degraded responses, and bounded jittered retries on real traffic.

**Lesson:** Healthchecks generate real load and require budgets plus failure-domain isolation.

## 48. Case Study: Rolling Update Drops Requests Because Shutdown Isn't Graceful

### Context

A service handles HTTP jobs lasting up to 20 seconds. Deployment config:

~~~dockerfile
CMD sh -c "python app.py"
~~~

and:

~~~yaml
stop_grace_period: 5s
~~~

When old containers stop, in-flight requests get severed because the app misses SIGTERM or gets SIGKILLed after 5 seconds.

### Diagnosis

~~~bash
docker inspect --format '{{json .Config.Cmd}}' CONTAINER_NAME
docker inspect --format '{{json .Config.Entrypoint}}' CONTAINER_NAME
docker top CONTAINER_NAME
docker logs --tail 100 CONTAINER_NAME
~~~

These are **read-only** commands run while inspecting existing authorized containers. Also check `.State.OOMKilled`, stop timestamps, and app timeouts.

### Remediation

- Use exec form so the main app process receives signals directly.
- Implement draining: stop taking new work, complete or checkpoint active work, exit within budget.
- Size `stop_grace_period` to measured request deadlines plus shutdown overhead.
- For long jobs, design idempotency, cancellation, and requeuing instead of waiting forever.
- Test from the client side to verify active requests complete rather than trusting a `SIGTERM` log line alone.

**`stop_grace_period` cannot extend a boundless task forever.** Tasks exceeding reasonable budgets require checkpoint/retry protocols rather than endlessly inflating timeouts.

## 49. Symptom-Based Troubleshooting Table

| Symptom | First hypothesis | Check / remediation |
| --- | --- | --- |
| `api` starts before `backend` is ready | Short `depends_on` or missing backend healthcheck. | `docker compose config`, add `service_healthy`. |
| `up -d api` hangs waiting | Backend stuck `starting`/`unhealthy`, probe failing. | `docker compose ps`, `logs`, `inspect .State.Health`. |
| Backend healthy too soon | Probe only checks open port/process, skipping warm-up. | Compare `/health/live` vs `/health/ready`. |
| Always healthy despite HTTP 503 | Probe command ends with `|| true` or ignores HTTP status. | Run probe manually, check `ExitCode`. |
| Always unhealthy | Missing binary, wrong URL/port/path, timeout exceeded. | `.Config.Healthcheck` and `.State.Health.Log`. |
| Slow transition to unhealthy | Interval, retries, start period, timeout math. | Inspect policy and compute detection window. |
| Health initially reports `starting` | Within startup grace or awaiting first pass. | Wait/inspect readiness before restarting prematurely. |
| Turns unhealthy yet container stays `Up` | Main process alive; restart policy ignores `unhealthy`. | Compare `.State.Status` vs `.State.Health.Status`. |
| API stays healthy when backend dies | API probe checks liveness only, ignoring dependency. | Re-evaluate readiness vs SLO design. |
| API `/live` 200, `/ready` 503 | Dependency down or app is draining. | Backend health, network, logs. |
| API cannot reach `backend` | Wrong Compose service DNS or mismatched network. | Verify service name, network, endpoint. |
| API fails calling backend via `localhost` | `localhost` is the API container itself. | Call `http://backend:8080` across Compose network. |
| Host cannot reach `backend:8080` | Backend publishes no host port. | Intentional in this lab; use internal network. |
| Host port `18011` busy | Port conflict or different Docker context. | Pick free loopback port, verify `docker compose config`. |
| Host lacks `curl` | Workstation tool missing. | Use `curl.exe`, PowerShell, or Python client. |
| Python probe fails to execute | Script missing from `COPY`, bad path, permissions. | Build logs, `docker exec` check, image inspect. |
| API exits immediately | Invalid `ROLE`/`PORT` env or Python exception. | `docker compose logs api`, `docker compose ps -a`. |
| Backend restarted yet API stayed put | `depends_on` is not continuous restart automation. | Check runtime policy and app reconnect logic. |
| API stays 503 right after backend starts | Backend needs 10s warm-up again. | Wait for backend healthy, check API readiness. |
| API stays 503 after backend is healthy | `BACKEND_URL`/DNS/network/timeout or backend `/data` failing. | Check `BACKEND_URL`, logs, internal probes. |
| `stop` prints no `signal_received` | Shell sits at PID 1, wrong signal, or process exited early. | Inspect image `CMD`/`ENTRYPOINT`, `docker top`. |
| `shutdown_complete` logged yet client errored | Handler failed/disconnected or client timeout too low. | Compare client timeout, HTTP output, and server logs. |
| `docker stop` exits 137 | Grace timeout hit, OOM, or manual kill. | `.State.OOMKilled`, logs, stop duration, host events. |
| Drain didn't show `in_flight=1` | Request finished early or hadn't arrived yet. | Wait for `work_started` then stop before `work_done`. |
| Stopping API also stopped backend | Ran `down`/`stop` on whole project instead of `stop api`. | Check exact command and Compose service status. |
| Two instances ran the same job | Rolling overlap without idempotency. | Add leader election/ACK/checkpoint and rollout controls. |
| Active Compose health differs from file | Override file, merge, or env interpolation. | Run `docker compose config` with exact project/`-f`. |
| `docker compose up --wait` blocks or errors | Service never reached running/healthy, or CLI version mismatch. | Check Compose version, health logs, readiness. |
| Lab cleanup hit another project | Name collision, `prune`, or `rm -f`. | Verify ownership, scope strictly by name/Engine. |

### Evidence Inspection Flow

1. **Right Engine/project?** `docker context show` and `docker compose config`.
2. **Process alive?** `docker compose ps -a` and `.State.Status`.
3. **Health policy?** `.Config.Healthcheck`.
4. **Actual health?** `.State.Health.Status` and `Health.Log[].ExitCode`.
5. **Network/dependency?** `backend` DNS, backend readiness, api readiness, TCP/HTTP timeouts.
6. **Stop behavior?** PID 1, `SIGTERM` log, active requests, grace window, exit code.
7. **Business impact?** Synthetic requests, error rate, latency, data integrity.
8. **Decision?** Fix app/health policy, scale capacity, redesign readiness, or roll forward/back per runbook.

## 50. CI/Staging Verification Flow Before Production Rollout

A pipeline must never just run `docker compose up -d` and declare success.

~~~text
Build pinned image artifact
   |
   v
Validate Dockerfile ENTRYPOINT/CMD + permissions
   |
   v
Deploy staging Compose stack
   |
   v
Dependency health startup gate
   |
   v
App readiness + synthetic HTTP requests
   |
   v
Simulate dependency outage and recovery
   |
   v
Simulate SIGTERM with in-flight request
   |
   v
Verify logs, SLOs, and zero data loss
   |
   v
Approve progressive production rollout
~~~

### Recommended PASS Criteria

| Check | Criterion |
| --- | --- |
| Build/start | Image builds cleanly; process runs non-root where applicable. |
| Healthcheck | Probe exits 0 when ready, exits 1 when genuinely unavailable. |
| Startup gating | Dependent waits for healthy dependency during Compose launch. |
| Readiness | `/health/ready` accurately reflects startup and outage states. |
| Liveness | `/health/live` is not conflated with dependency readiness. |
| Runtime outage | API returns 503 cleanly rather than crash-looping. |
| Recovery | Once backend recovers, new API requests succeed. |
| Graceful stop | `SIGTERM` reaches main process; in-flight work finishes inside budget. |
| Bounded behavior | Clear HTTP client timeouts, work deadlines, and stop grace. |
| Observability | Status, exit codes, logs, and metrics explain failures clearly. |
| Cleanup | No volumes or images outside the lab project deleted. |

**Never take a single HTTP GET passing as proof that all business transactions are safe.** Production needs realistic API tests, error-budget checks, load tests, and data-consistency validation.

## 51. Controlled Extension Exercises

### Exercise 1 — Increase Startup Delay

In your **isolated lab's `compose.yaml`**, change:

~~~yaml
STARTUP_DELAY_SECONDS: "18"
~~~

Observe `backend` starting in `starting` and potentially failing checks depending on timing/policy. Explain why `start_period: 15s` **does not automatically make backend healthy at 15 seconds**.

Do not set excessively huge values (code caps it at 120s); avoid excessive repeats on shared Engines.

### Exercise 2 — Switch Healthcheck to Liveness

In `api`, if you switch the probe target from `/health/ready` to `/health/live` via a script or service command override, predict:

- What happens to API Docker Health when `backend` stops?
- Can API `GET /data` still fail?
- Why do external readiness routing and metrics still matter?

**Do not modify the main lab before completing the outage/recovery steps in Sections 33–34.**

### Exercise 3 — Compare `service_started` vs `service_healthy`

On the test project only, change:

~~~yaml
depends_on:
  backend:
    condition: service_started
~~~

After recreating the lab services, compare timestamps for backend starting, api `service_started`, and backend turning `healthy`.

**Note:** `service_started` only enforces launch order, not readiness. Avoid copying it to production when dependencies require readiness.

### Exercise 4 — Lower the Stop Budget

Keep `/work?seconds=6`; observe why `stop_grace_period: 15s` gives comfortable headroom. Strictly on a disposable lab, drop the timeout to **3 seconds**, repeat the request, and observe the forced kill.

This is an **intentional negative test**: client requests will fail, so never try it against live data or traffic.

### Exercise 5 — Budget Probe Counts

Compute:

\[
\frac{40\text{ replicas} \times 1\text{ dependency check}}{10\text{ seconds}}
=4\text{ checks/s}
\]

Now assume the readiness probe queries 5 dependencies; recalculate total rate and propose ways to prevent fan-out and cascades. No need to launch 40 containers for this calculation.

## 52. Self-Check Questions

**Q1.** Is a `running` container always `healthy`?

*Hint:* No; process state and Health status are distinct fields.

**Q2.** What does a healthcheck exiting 0 mean?

*Hint:* The probe met whatever condition the script checks; it doesn't prove all business flows work.

**Q3.** Does `start_period` stop Docker from running probes during startup grace?

*Hint:* No. Probes still run; failure counting applies grace semantics.

**Q4.** If a probe passes early inside `start_period`, do later failures count?

*Hint:* Yes.

**Q5.** Why should the HTTP client timeout inside a probe be shorter than Docker's healthcheck timeout?

*Hint:* So the probe can exit cleanly with status 1 before the Engine kills it.

**Q6.** What risk comes from appending `|| true` to a healthcheck command?

*Hint:* It masks failed exit codes into 0, creating false `healthy` state.

**Q7.** How does `/health/live` differ from `/health/ready`?

*Hint:* Process liveness differs from readiness to serve requests.

**Q8.** Does `depends_on: [backend]` wait for `backend` to be `healthy`?

*Hint:* No; short form mainly coordinates launch order.

**Q9.** Which Compose syntax waits for a dependency to turn `healthy` before starting the dependent?

*Hint:* Long syntax `depends_on.backend.condition: service_healthy`.

**Q10.** When `backend` becomes `unhealthy` after startup, does Compose restart `api` automatically?

*Hint:* Not from `depends_on` alone.

**Q11.** Does `restart: unless-stopped` restart a container simply for being `unhealthy`?

*Hint:* Not on standalone Docker Engine; restart policies watch process exits.

**Q12.** When `api` stays `running` while `/data` returns 503 because `backend` stopped, must the Docker network be broken?

*Hint:* No; the dependency may genuinely be down.

**Q13.** Inside `api`, does `127.0.0.1` reach `backend`?

*Hint:* No, it refers to `api`'s own loopback.

**Q14.** Why is `probe.py` calling `127.0.0.1` correct?

*Hint:* The probe checks the HTTP server inside **that same container**.

**Q15.** What does `stop_grace_period` control?

*Hint:* How long runtime waits for shutdown after stop signal before force-killing — not startup grace.

**Q16.** Why does exec-form `CMD ["python", ...]` handle signals better?

*Hint:* The app runs directly as PID 1 without a shell swallowing signals.

**Q17.** Should Python's `server.shutdown()` be called from the same thread running `serve_forever()`?

*Hint:* No; per Python docs it must run from a different thread to avoid deadlock.

**Q18.** Why is `server.daemon_threads=False` important in this lab?

*Hint:* Ensures request worker threads aren't abandoned on close so main waits for in-flight work.

**Q19.** How do you prove graceful stop waited for a 6-second request?

*Hint:* Client gets HTTP 200, logs show `work_done` before `shutdown_complete`, and process exits 0.

**Q20.** If the request already finished before `SIGTERM` arrived, did the test prove in-flight draining?

*Hint:* No; you must see `work_started`, stop before `work_done`, and see completion cleanly.

**Q21.** Can `api` recover health without being recreated after `backend` comes back?

*Hint:* Yes, for apps opening fresh connections/probes like this lab.

**Q22.** Is `docker compose up --wait` a continuous monitor?

*Hint:* No, it's a CLI wait option for that command invocation.

**Q23.** How many dependency calls/s on average does a healthcheck making 4 dependency calls across 100 replicas every 5s create?

*Hint:* About 80 calls/s before accounting for bursts or retries.

**Q24.** Why shouldn't production healthchecks place dummy test orders?

*Hint:* Side effects, write load, duplicate records, and risky cleanup/retries.

**Q25.** Which Docker command shows `.State.Health.Log` and `.State.Status`?

*Hint:* `docker inspect` against the exact container ID.

**Q26.** Does `docker compose down` delete images and all volumes by default?

*Hint:* No; depends on flags/resources — never pass `-v` or `prune` carelessly.

## 53. Safe Practice and Deployment Checklist

- [ ] Identified an authorized lab Docker context/Engine.
- [ ] Confirmed project `hc011demo` and image tag `hc011demo:lab` do not collide with others' resources.
- [ ] Created `service.py`, `probe.py`, `Dockerfile`, `compose.yaml`, and `.dockerignore` inside a dedicated lab folder.
- [ ] Built the image before `api` references the local tag.
- [ ] Containers run under a non-privileged UID with read-only root filesystems in the lab.
- [ ] Backend port unpublished; no host volumes, secrets, or Docker socket mounts.
- [ ] API host port bound strictly to `127.0.0.1`.
- [ ] Healthcheck command invokes binaries verified to exist in the image.
- [ ] Probe is read-only, writing no business rows and running no migrations.
- [ ] Probe HTTP timeout stays shorter than Docker's healthcheck timeout.
- [ ] Probe exits 0/1 strictly per HTTP/readiness result; no `|| true`.
- [ ] Distinguished `running` from `starting`/`healthy`/`unhealthy`.
- [ ] Understood `start_period` as failure grace rather than delayed probing.
- [ ] Selected `interval`, `timeout`, and `retries` aligned with startup and SLOs.
- [ ] Observed backend delayed readiness via both HTTP and Docker Health.
- [ ] Validated Compose long-form `depends_on.service_healthy` via `docker compose config`.
- [ ] Confirmed API starts after backend turns healthy under Compose gating.
- [ ] Understood startup gating does not govern ongoing runtime outages.
- [ ] Verified `/live` stays 200 while `/ready` and `/data` return 503 when backend stops.
- [ ] Observed API can stay `running` while reporting `unhealthy`.
- [ ] Distinguished exit-based `restart` policies from health status transitions.
- [ ] Verified API recovers on new requests once backend returns.
- [ ] Planned bounded retries, backoff, and circuit breakers for production dependencies.
- [ ] Distinguished `localhost` across container network namespaces.
- [ ] Used exec-form `CMD`/`ENTRYPOINT` so the app catches stop signals.
- [ ] Kept the `SIGTERM` handler tiny (setting drain flag) and performed cleanup outside it.
- [ ] Distinguished `stop_grace_period` from `start_period`.
- [ ] Budgeted stop grace above request deadlines plus cleanup overhead.
- [ ] Verified in-flight graceful shutdown overlapping an active request.
- [ ] Observed `work_done` before `shutdown_complete` during graceful draining.
- [ ] Confirmed HTTP 200 on the client side rather than trusting logs alone.
- [ ] Recognized healthcheck pass ≠ business SLO pass.
- [ ] Planned external monitoring, error budgets, and alerting.
- [ ] Budgeted probe fan-out load at higher replica counts.
- [ ] Avoided external watchdogs capable of restart cascades.
- [ ] Kept business writes, emails, and payments out of healthchecks.
- [ ] Avoided reckless `docker kill`, `down -v`, or `prune` commands.
- [ ] Cleaned up solely lab containers, networks, and images created by yourself.
- [ ] Recorded real observed outputs or clearly marked illustrative expectations.
- [ ] Added dependency outage/recovery and `SIGTERM` drain tests to CI plans.
- [ ] Accounted for LB draining, DB/queue semantics, worker idempotency, and rollback in production plans.

## 54. Summary

**Healthchecks, dependency orchestration, and graceful shutdown govern three distinct phases of a Docker application's lifecycle.** Healthchecks report whether an internal probe passes; `depends_on.condition: service_healthy` lets Compose **wait for dependency readiness at startup**; and `SIGTERM` paired with `stop_grace_period` and application draining lets containers **shut down without dropping active work within a bounded budget**.

A container can be `running` and `unhealthy`. A post-startup backend outage does not trigger Compose to restart all dependents. An app passing healthcheck 200 can still fail business logic. Sound health design therefore separates **liveness, readiness, and startup**, budgets probe fan-out load, and tracks real traffic and SLOs externally.

Our two-service Python lab demonstrates each piece concretely: backend 10-second delayed readiness, API gated on `service_healthy`, backend outage flipping API `/ready`/`/data` to 503 while the process keeps running, backend recovery restoring API health without recreate, and an in-flight request completing across `SIGTERM` thanks to exec-form `CMD`, a drain flag, clean `ThreadingHTTPServer` shutdown, and a 15-second grace window.

**Workflow to remember:** **build image → inspect Compose model → start backend → observe Health → start API conditionally → test traffic → simulate dependency outage/recovery → stop API mid-request → inspect logs/exit code → clean up within scope**.

## Official References

- [Docker Docs — Dockerfile HEALTHCHECK reference](https://docs.docker.com/reference/dockerfile/#healthcheck): exit codes, `start_period`, `interval`, `timeout`, `retries`, and healthy/unhealthy transitions.
- [Docker Docs — Compose Specification services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck): `healthcheck.test`, `interval`, `timeout`, `retries`, `start_period`, and overrides.
- [Docker Docs — Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_started`, `service_healthy`, and startup limits.
- [Docker Docs — Compose Specification services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on): short/long syntax and dependency `restart`.
- [Docker Docs — Compose Specification services: stop_grace_period](https://docs.docker.com/reference/compose-file/services/#stop_grace_period): container stop grace periods.
- [Docker Docs — Compose Specification services: stop_signal](https://docs.docker.com/reference/compose-file/services/#stop_signal): Compose-specified stop signals.
- [Docker Docs — Docker container restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/): exit-driven restarts and policy semantics.
- [Docker Docs — Docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, timeout, and forced kill after grace.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `State`, `Health`, `HostConfig.RestartPolicy`, and metadata.
- [Docker Docs — Docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): viewing stdout/stderr.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--wait` and creating/starting services.
- [Docker Docs — Docker Compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/): stopping services without removing containers.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): stopping/removing project resources and volume options.
- [Docker Docs — Container networking](https://docs.docker.com/engine/network/): loopback, bridge networks, and DNS service discovery.
- [Docker Docs — Dockerfile ENTRYPOINT/CMD](https://docs.docker.com/reference/dockerfile/#entrypoint): exec vs shell form, PID 1, and signal forwarding.
- [Docker Build Check — JSONArgsRecommended](https://docs.docker.com/reference/build-checks/json-args-recommended/): signal pitfalls of shell-form args.
- [Python — http.server documentation](https://docs.python.org/3/library/http.server.html): `BaseHTTPRequestHandler` and `ThreadingHTTPServer`, including warnings against public production exposure.
- [Python — socketserver documentation](https://docs.python.org/3/library/socketserver.html): `BaseServer.shutdown()`, `serve_forever()`, `ThreadingMixIn.daemon_threads`, and `block_on_close`.
- [Python — signal documentation](https://docs.python.org/3/library/signal.html): handling `SIGTERM`, signal handlers, and the main thread.
