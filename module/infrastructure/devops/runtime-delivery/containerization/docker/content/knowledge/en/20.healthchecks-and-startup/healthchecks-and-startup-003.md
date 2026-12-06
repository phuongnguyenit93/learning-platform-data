# Interval, timeout, retries, and start period

A container can display `Up 30 seconds` while the application is not yet ready to accept requests: the process is running while it loads configuration, creates connection pools, or finishes migrations. Conversely, a slow-starting application can be marked `unhealthy` too early if the healthcheck is configured too aggressively. Both situations show that **process state** and **health state** are not synonymous.

Docker lets you declare a **healthcheck**: a command periodically executed by Docker Engine inside the container to observe a condition chosen by the image builder or deployer. Four parameters are especially important: **`interval` (check interval), `timeout` (wait limit), `retries` (consecutive failures), and `start-period` (startup failure grace period)**. Newer Docker versions also include **`start-interval`** to adjust probe frequency during the startup phase.

This lesson belongs to the **Healthchecks and startup** chapter in the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. This knowledge connects Docker Engine, Dockerfiles, container lifecycle, networking, volumes, Compose, resource management, and operational troubleshooting. The goal is to **define meaningful health checks, pick parameters suited to real startup behavior, interpret results accurately, and recognize the limits of Docker's healthcheck mechanism**.

## 1. Three different questions: running, alive, and ready?

When operating a service, distinguish:

1. **Is the process/container running?** PID 1 has not exited and Docker reports `running` or `Up`.
2. **Is the application alive (liveness)?** The process can still make progress per defined criteria, not merely exist.
3. **Is the application ready to serve (readiness)?** Can the service accept traffic/business requests under its current contract?

| Scenario | Docker process | Liveness | Readiness |
| --- | --- | --- | --- |
| Web server opened listener and serves successfully | Running | Passes | Passes |
| Web server initializing cache, not serving business logic yet | Running | May pass | Not yet passing |
| Process hung, not processing event loop | Running | Fails | Fails |
| Main process exited | Exited | Fails | Fails |
| API can serve on its own yet dependent DB lost connectivity | Running | May pass | Depends on business contract |
| Batch worker waiting for new jobs | Running | May pass | Should not be judged solely by HTTP if no endpoint exists |

Docker Engine **has only one standard `HEALTHCHECK` mechanism per container**. It does not provide three independent liveness, readiness, and startup probes like some orchestrators. Therefore, the designer must decide **which condition is reflected in the health status** and how the system consuming that status will act.

Example of an HTTP API:

```text
GET /live  -> 200 when basic request-processing loop is still working
GET /ready -> 200 when API is ready to serve, 503 if not yet ready
```

If Docker's healthcheck calls `/ready`, Docker tracks **readiness as defined by the application**. This is useful for Compose dependency gating, yet avoid assuming `unhealthy` means Docker has stopped or replaced the container.

## 2. Where does healthcheck run and how is state managed?

The healthcheck command is run by Engine **inside the container**, within the container's namespaces/filesystem and runtime environment per Docker's mechanism. It is not a request sent from an external monitoring system over the Internet, nor does it go through a published host port.

```mermaid
flowchart TD
    ENG["Docker Engine"] -->|"Periodically runs HEALTHCHECK command"| PROBE["Probe inside container"]
    PROBE -->|"Exit 0"| PASS["One passing check"]
    PROBE -->|"Non-zero exit or timeout"| FAIL["One failing check"]
    PASS --> HE["State: healthy"]
    FAIL --> CNT["Count consecutive failures per start-period rules"]
    CNT -->|"Reaches retries"| UN["State: unhealthy"]
    CNT -->|"Below retries"| KEEP["Keep appropriate current state"]
    HE -->|"Next cycle still checks"| PROBE
    UN -->|"Next cycle still checks"| PROBE
```

When a container with a healthcheck starts running, its initial health state is normally **`starting`**. If a probe succeeds, the status transitions to **`healthy`**. If enough counted consecutive checks fail, the status transitions to **`unhealthy`**. A later passing probe can return `unhealthy` back to `healthy`.

| State | Interpretation |
| --- | --- |
| `starting` | Healthcheck configured; Docker has not yet confirmed healthy or exceeded startup failure threshold |
| `healthy` | Most recent check/sequence satisfied the healthy transition condition |
| `unhealthy` | Accumulated enough counted consecutive failures to hit the threshold |
| No `.State.Health` | Container may lack a healthcheck configuration; do not conclude it is an error |
| `exited`/`dead` | Container lifecycle states, distinct from health status while the process is running |

**Distinguish the two lifecycles:**

```text
Container lifecycle: created -> running -> exited / removed
Container health:    starting -> healthy <-> unhealthy
```

Transitioning from `healthy` to `unhealthy` **does not mean** transitioning from `running` to `exited`. In standalone Docker Engine, `HEALTHCHECK` **does not auto-restart** a container merely because it is `unhealthy`. Restart policies like `--restart=on-failure` trigger on **process/container exit**, not health status alone. Compose can use health status when starting dependent services, without thereby becoming a full recovery orchestrator.

## 3. Four primary parameters and one additional parameter

Dockerfile example:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=30s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

| Parameter | Meaning | Example | Impact |
| --- | --- | --- | --- |
| `--interval` | Interval between scheduled healthchecks during steady state | `10s` | Post-startup observation frequency |
| `--timeout` | Maximum time for **a single probe** to finish | `2s` | Timed-out probes count as failures |
| `--retries` | Number of **counted consecutive failures** before reporting unhealthy | `3` | Tolerates transient glitches |
| `--start-period` | Failure grace window during the startup phase | `30s` | Prevents marking unhealthy while the app is still initializing |
| `--start-interval` | Separate check interval **during the startup phase**, on supporting Engines | `3s` | Detects readiness sooner without raising steady-state frequency |

Example with `start-interval` for supporting environments:

```dockerfile
# Requires Docker Engine/BuildKit supporting --start-interval
HEALTHCHECK --interval=30s --timeout=3s \
  --start-period=60s --start-interval=5s \
  --retries=3 CMD ["python", "/app/healthcheck.py"]
```

`--start-interval` is supported in newer Docker Engine releases (Docker Engine 25.0+ in corresponding implementations). Older Engines/Buildx may reject this flag; check `docker version` and documentation for your version before using it. The lab examples below **do not require** `--start-interval`, avoiding tying exercises to a single Engine version.

### What these parameters do **not** do

- `interval` is **not** the timeout of real user requests hitting the application.
- `timeout` does **not** bound the application's total startup time; it only bounds **a single probe execution**.
- `retries` does **not** mean Docker immediately retries the probe three times inside one cycle.
- `start-period` is **not** a `sleep` command postponing all probes until the duration ends.
- `start-interval` does **not** replace `start-period` or the probe's success condition.
- None of these parameters configure TLS, authentication, load balancer routing, or restarting unhealthy containers.

## 4. `interval`: check spacing, not an absolute wall clock

`interval` controls healthcheck frequency during normal operation. Example:

```dockerfile
HEALTHCHECK --interval=20s CMD ["true"]
```

The `true` command here is an example **with zero value for measuring app health**, because it always succeeds as long as it can execute.

### How to understand the check schedule

Docker describes checks as cycles scheduled after the container starts and after previous probes complete. Actual spacing between checks depends on **probe runtime, startup configuration, host resources, and daemon scheduling**.

Suppose a probe usually takes around 200 ms:

```text
T0:      Container is started
T0+...:  Probe 1
T1+...:  Probe 2
T2+...:  Probe 3
```

Do not interpret `interval=10s` as a guarantee that checks occur at exactly seconds 10, 20, and 30 in every case. When calculating failure detection latency, account for when the failure occurred relative to the cycle and how long each probe executes.

### How to choose an interval?

- For high-traffic APIs, detect failures relatively quickly without checking so often that it adds noticeable load.
- For slow-starting services or batch workers, overly frequent probes create log noise and extra I/O.
- Across hundreds of containers, even a light probe every few seconds generates substantial total queries, especially if each probe hits a database.
- When glitches are shorter than the interval, Docker health status may miss them; use telemetry outside healthchecks to track latency, error rates, and saturation.

**Trade-off:** a small interval speeds up periodic detection at the cost of higher overhead; a large interval lowers overhead at the cost of slower detection.

## 5. `timeout`: limit for a single check

If a healthcheck is configured:

```dockerfile
HEALTHCHECK --timeout=2s CMD ["python", "/app/healthcheck.py"]
```

Docker expects the healthcheck command to complete within the allowed window. If it hangs too long, **that check fails**, even though the main application process may still be running.

Example of an unsuitable probe:

```sh
#!/bin/sh
# Do not use as a production healthcheck if execution time is uncontrolled.
sleep 60
exit 0
```

With `--timeout=2s`, this probe cannot finish in time and is recorded as a failure.

### Two timeout layers to distinguish

An HTTP probe can have both an **internal HTTP client timeout** and an **outer timeout enforced by Docker**:

```python
from urllib.request import urlopen

with urlopen("http://127.0.0.1:8080/ready", timeout=1.0) as r:
    ok = r.status == 200
```

With Docker `--timeout=2s`, a 1-second client timeout lets the script fail cleanly sooner, while Docker enforces an outer bound covering Python startup, scheduling, and remaining code. Leave headroom for interpreter startup and scheduling.

**Do not set timeout too close to the endpoint's normal latency**: GC pauses, CPU throttling, brief I/O spikes, or host overload can trigger false failures. Conversely, an overly long timeout delays recognizing a hung service.

A healthcheck must have **bounded behavior**: avoid invoking commands that could wait indefinitely on unresponsive DNS, databases, or external APIs.

## 6. `retries`: consecutive failures, not total lifetime runs

Suppose:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --retries=3 CMD ["python", "/app/healthcheck.py"]
```

Once outside the grace window, a result sequence might look like:

```text
FAIL(1) -> FAIL(2) -> PASS -> FAIL(1) -> FAIL(2) -> FAIL(3)
                            ^ resets counter      ^ unhealthy
```

A passing probe resets the consecutive failure streak and returns status to `healthy` as appropriate. Thus `retries=3` does not mean "allowed to fail three times total over the container's entire lifetime."

### Two bad extremes

**`retries=1` with a short interval:** detects unhealthy quickly yet is very sensitive to network/CPU jitter. A brief CPU scheduling delay on the health endpoint can mark the whole service failed.

**Very large `retries` with a long interval:** fewer false positives, yet delays detecting real outages, causing external systems relying solely on health status to keep routing traffic to a broken instance longer.

If you need alerting within roughly 30 seconds, do not assume `interval=10s,retries=3` always guarantees exactly 30 seconds. Account for probe duration, startup policy, when the failure began, scheduling, and how external monitors poll results.

## 7. `start-period`: tolerates startup failures while still checking

An application takes 40 seconds to load data. If probing starts immediately with `retries=3` and a short interval, it could be marked unhealthy while behaving completely normally.

Configuration:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=50s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

During the **start period**, failing checks normally **do not increment the failure counter toward unhealthy**. Nevertheless, probes **are still executed** during this time.

### Crucial exception: an early pass ends the grace phase

Suppose `start-period=60s`:

```text
t≈0s    Container starts: health = starting
t≈10s   FAIL: still in grace period
t≈20s   FAIL: not counted toward unhealthy
t≈30s   PASS: container reaches healthy
t≈40s   FAIL: counted as consecutive failure since already healthy
t≈50s   FAIL: counted as consecutive failure
t≈60s   FAIL: may transition to unhealthy (retries=3)
```

These timestamps are **illustrative**, not an exact schedule guaranteed by Docker.

Once a healthcheck passes during `start-period`, the container is considered started and healthy. **Subsequent failures can count toward the `retries` threshold even if the nominal `start-period` has not elapsed**.

Therefore, a health endpoint **must not return `200` before the application is genuinely ready**, only to fail again during another normal initialization step. If readiness toggles multiple times during startup, define initialization states more cleanly or check sufficiently strict criteria.

### `start-period` will not save an overly heavy probe

If each probe reads the entire database or creates heavy load, setting `start-period=2m` does not stop probes from running during those two minutes. Design probes to be **light, fast, and free of side effects** from the start.

## 8. `start-interval`: faster check cadence during startup

A common need: an application can become ready anywhere between 5 and 40 seconds. Once healthy, checking every 30 seconds is enough; during startup, you want faster readiness detection.

When supported by the Engine:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s \
  --start-period=45s --start-interval=5s \
  --retries=3 CMD ["python", "/app/healthcheck.py"]
```

Idea:

- During startup, healthchecks can run at `start-interval=5s`.
- After startup, the steady-state cadence is `interval=30s`.
- A PASS during startup marks the container healthy sooner.
- `start-period=45s` controls how unready failures are counted, **not** which endpoint is checked.

### Compatibility and fallback

`start-interval` is newer than the four base parameters and requires supporting Engine/Buildx/Compose versions. A Dockerfile using it may fail to build on older systems. Before using it:

```bash
docker version
docker buildx version
docker compose version
```

If older systems lack support, typical fallbacks are choosing a smaller `interval` that meets startup goals and accepting that frequency post-startup, or upgrading Engine/Compose through an approved process. Never alter a production Docker daemon casually just to try a flag.

Do not confuse `start-interval` with `start-period`: **one parameter sets probe frequency**, while the other sets **how failures are tolerated during startup**.

## 9. How Docker interprets healthcheck command results

A healthcheck command primarily reports its result via its **exit code**:

| Exit code | Conventional meaning in Docker HEALTHCHECK |
| --- | --- |
| `0` | Probe succeeded |
| `1` | Probe failed |
| `2` | Reserved value; do not use intentionally |
| Other non-zero codes | Should not be designed as "healthy" codes; Docker treats as failure or unsuccessful per runtime mechanics |

Example script:

```sh
#!/bin/sh
if test -r /app/ready.flag; then
  exit 0
fi
exit 1
```

This is only an illustrative file-based probe. If the file is created before connections to essential services are ready, the healthcheck will produce **false positives**.

### `CMD` and `CMD-SHELL`

Dockerfile supports forms like:

```dockerfile
HEALTHCHECK --interval=10s \
  CMD ["python", "/app/healthcheck.py"]
```

or:

```dockerfile
HEALTHCHECK --interval=10s \
  CMD-SHELL "wget -q --spider http://127.0.0.1:8080/ready || exit 1"
```

- **Exec form** (`CMD ["...", "..."]`) invokes the program directly as supported by Docker; no shell is needed for command parsing.
- **Shell form** (`CMD-SHELL ...`) requires a valid shell inside the image and OS-appropriate shell syntax.
- If the image is `scratch` or distroless **without a shell/curl/wget**, shell/curl probes will consistently fail even when the app runs fine.
- `curl`/`wget` flags vary across images and versions; never assume every tool is installed.

A `curl --fail`-based probe turns HTTP 4xx/5xx codes into failures. Yet calling `curl` without status checks lets an HTTP 503 response exit 0 unintentionally.

**Required:** define clear success criteria. "Responds to TCP" does not automatically mean "API is ready to serve orders."

## 10. Choosing endpoints: light, meaningful, and side-effect-free

A probe should measure the exact condition the orchestrator needs to know, at low cost.

### Liveness and readiness

Application example:

```text
/live
  - Confirms event loop/HTTP server responds
  - Does not depend on an external service prone to blips

/ready
  - Confirms application finished initialization
  - May check essential dependencies per contract
  - Returns HTTP 503 if not yet able to serve business traffic
```

**Avoid** making a liveness endpoint call a chain of external services like payment gateways, SMTP, analytics, and databases with heavy queries. If one external dependency hiccups, hundreds of containers can simultaneously turn unhealthy, causing alarm storms or unnecessary mass restarts by an orchestrator.

If Docker `HEALTHCHECK` gates Compose `depends_on: condition: service_healthy`, a **meaningful readiness** endpoint is usually better than pure liveness. Yet if the environment uses health status to replace/restart instances, design for that system's goals: no single endpoint fits every system.

### Do not equate "DB reachable" with "app completely ready"

A DB healthcheck may return 200 after TCP connect while schema migrations are still running, an account lacks permissions, or sample transactions fail. Conversely, an overly deep endpoint can generate expensive queries.

Balance the design:

1. Verify minimal initialization steps are complete.
2. Verify the process can handle a simple request.
3. For mandatory dependencies, use short checks with explicit timeouts.
4. Never write business data or run side-effect transactions on every probe.
5. Apply proper authentication/network restrictions to avoid exposing system details to the Internet.

### `localhost` in a healthcheck targets the container itself

If a healthcheck runs inside container `api`:

```text
http://127.0.0.1:8080/ready
```

it calls the API **inside that same container**, requiring no `-p 8080:8080`. To call another DB container, use its service name or network address; `localhost:5432` inside the API container does not point to the DB.

This is especially important when CI/Compose runs against a remote Docker context: the healthcheck still executes inside the container on the target Engine, not on the machine running the Docker CLI.

## 11. Dockerfile declarations and layered configuration sources

Example application Dockerfile assuming Python and a probe script:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app

COPY app.py healthcheck.py ./

HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=30s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]

CMD ["python", "-u", "/app/app.py"]
```

The Dockerfile defines the **default healthcheck inside the image**. At deployment time, operators can override parameters or disable the healthcheck at the run/Compose layer as needed.

### How many `HEALTHCHECK` instructions can an image have?

Within a single image stage, only the final healthcheck takes effect in the image config. If a Dockerfile has multiple `HEALTHCHECK` instructions, the last one overrides earlier ones. The final stage of a multi-stage build also determines the exported image's healthcheck, whether inherited or declared in that final stage.

You can disable an inherited base-image healthcheck:

```dockerfile
HEALTHCHECK NONE
```

However, do not disable a healthcheck without understanding why the base image included it, especially in environments where orchestration depends on health status.

### Docker run overrides

For an image that already defines a healthcheck:

```bash
docker run -d \
  --name app-hc \
  --health-interval=15s \
  --health-timeout=3s \
  --health-retries=4 \
  app:1.0
```

`--health-*` flags supported by Docker Engine override healthcheck values at container creation. Check version compatibility for newer flags, especially `--health-start-interval`. To disable checking:

```bash
docker run --no-healthcheck app:1.0
```

`--no-healthcheck` illustrates disabling tracking of the inherited healthcheck for that container. Do not use it to mask startup errors or falsely report healthy status.

### Runtime config differs from image contents

Changing runtime healthcheck flags **does not** modify the Dockerfile or rebuild the image. Conversely, editing a Dockerfile and building a new image **does not** alter an already-created container unless it is recreated. When investigating, inspect the container's **actual config**, not only the Dockerfile in the repository.

## 12. Compose: same parameters, plus dependency wait conditions

Example Compose service:

```yaml
services:
  api:
    build: .
    environment:
      STARTUP_DELAY_SECONDS: "12"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      retries: 2
      start_period: 18s
```

`interval`, `timeout`, `retries`, and `start_period` map to the corresponding healthcheck configuration per Compose/Engine support. Sufficiently recent Compose and Engine versions also support `start_interval`.

**Note:** Compose's `healthcheck:` can override the image's healthcheck. If Compose healthcheck settings differ from the Dockerfile, inspect the **resolved Compose output** and the running container rather than assuming the Dockerfile always wins.

Inspect:

```bash
docker compose config
docker compose ps
```

And verify which parameters the created container actually received:

```bash
docker container inspect --format \
  '{{json .Config.Healthcheck}}' CONTAINER_NAME
```

### `depends_on: condition: service_healthy`

Compose can wait for a service to reach healthy before creating/starting dependent services per supported rules:

```yaml
services:
  api:
    build: .
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      retries: 2
      start_period: 18s

  consumer:
    image: alpine:3.21
    command: ["sh", "-c", "echo consumer started; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
```

In this example, `consumer` is created based on `api`'s readiness condition, not merely because the `api` container has been running for a few seconds.

**Three limits to remember:**

1. Dependency startup gating **does not replace** retry/reconnect logic if the API or DB disconnects later.
2. Docker Compose does not continuously monitor and recreate `consumer` whenever a dependency becomes unhealthy; do not mistake a dependency graph for an HA orchestrator.
3. When deploying to another orchestrator, waiting/startup/health semantics may differ; always verify on the target platform.

If a dependency lacks a healthcheck while requiring `service_healthy`, Compose lacks the expected health evidence and the workflow may not run properly. Never fall back to short-list `depends_on` when real readiness gating is needed.

## 13. Full lab: a slow-readiness Python application

This lab builds a small HTTP service using the **Python standard library**, needing no database or runtime Internet access. The service opens its port immediately, yet returns **503 on `/ready`** until startup delay elapses. The healthcheck probes `/ready` to illustrate `start-period`, `interval`, `timeout`, and `retries`.

**Prerequisites:**

- Docker Engine or Docker Desktop running Linux containers, CLI with Dockerfile build support and container run/inspect privileges.
- Ability to pull `python:3.12-alpine`.
- Create a dedicated directory named `health-lab/`; do not run on a production host or reuse existing container names.
- Host port `18088` used only if free; shell commands assume Bash/sh, and Python is not required on the host.

### 13.1. Create `app.py`

```python
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

STARTED_AT = time.monotonic()
STARTUP_DELAY = max(0.0, float(os.environ.get("STARTUP_DELAY_SECONDS", "12")))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status = 200
            body = {"status": "alive"}
        elif self.path == "/ready":
            elapsed = time.monotonic() - STARTED_AT
            ready = elapsed >= STARTUP_DELAY
            status = 200 if ready else 503
            body = {
                "status": "ready" if ready else "starting",
                "elapsed_seconds": round(elapsed, 2),
            }
        else:
            status = 404
            body = {"error": "not found"}

        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), Handler)
    print(f"HTTP server on :8080, startup delay={STARTUP_DELAY}s", flush=True)
    server.serve_forever()
```

**Explanation:** `/live` returns 200 as long as the HTTP handler can process requests; `/ready` returns 503 before `STARTUP_DELAY` elapses. This is only a readiness simulation—do not copy timer-based checks into production instead of verifying real initialization conditions.

`HTTPServer` is single-threaded in this example. In production, use an HTTP server/framework suited to your workload's concurrency, timeouts, signal handling, and logging needs.

### 13.2. Create `healthcheck.py`

```python
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

URL = "http://127.0.0.1:8080/ready"

try:
    with urlopen(URL, timeout=1.0) as response:
        if response.status == 200:
            print("READY", flush=True)
            sys.exit(0)

        print(f"NOT_READY status={response.status}", flush=True)
        sys.exit(1)
except (HTTPError, URLError, TimeoutError, OSError) as exc:
    print(f"HEALTHCHECK_FAILED {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
    sys.exit(1)
```

The script **returns exit code 0 only on HTTP 200**, and returns 1 when unready, unreachable, on DNS/TCP errors, or on timeout. `HTTPError` covers HTTP error responses such as 503. Client `timeout=1.0` is smaller than Dockerfile `--timeout=2s` to leave room for Python startup.

**There are no credentials** in the script and it calls internal loopback only; no published host port is needed for the healthcheck to work.

### 13.3. Create `Dockerfile`

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

COPY app.py healthcheck.py ./

ENV PYTHONDONTWRITEBYTECODE=1

HEALTHCHECK --interval=5s --timeout=2s \
  --start-period=18s --retries=2 \
  CMD ["python", "/app/healthcheck.py"]

EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Create `.dockerignore` to keep unnecessary files out of the build context:

```dockerignore
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.log
```

Here:

- `interval=5s` makes it easy to observe multiple probes in a short time.
- `timeout=2s` limits each probe execution.
- `retries=2` requires two counted consecutive failures to transition to unhealthy.
- `start-period=18s` accommodates the example's 12-second startup delay.
- `EXPOSE 8080` is metadata; it does **not** publish ports to the host.
- The exec-form HEALTHCHECK uses the `python` binary already present in the runtime image.

### 13.4. Build and run the container

```bash
docker build -t health-lab:1 .

docker run -d \
  --name health-lab-ok \
  -e STARTUP_DELAY_SECONDS=12 \
  -p 127.0.0.1:18088:8080 \
  health-lab:1
```

Publishing on host loopback is solely so learners can inspect HTTP responses from the Docker host; **the healthcheck does not require this published port**. If the Engine runs remotely, `127.0.0.1:18088` on your CLI laptop does not automatically reach the port on the remote daemon.

### 13.5. Observe `starting` then `healthy`

Run multiple times during startup:

```bash
docker ps --filter name=health-lab-ok

docker container inspect --format \
  'state={{.State.Status}} health={{.State.Health.Status}}' \
  health-lab-ok

docker container inspect --format \
  '{{range .State.Health.Log}}{{println .Start .End .ExitCode .Output}}{{end}}' \
  health-lab-ok
```

During startup, you may see:

```text
state=running health=starting
```

Once `/ready` returns HTTP 200 during a healthcheck cycle, expect:

```text
state=running health=healthy
```

Exact timing depends on probe scheduling and host scheduling. If inspected right before any probe runs, `Log` may be empty. Docker health logs retain only a recent subset of results with bounded output; they **do not replace long-term application logging**.

### 13.6. Compare `/live` with `/ready`

From the Engine host:

```bash
curl --fail --show-error \
  http://127.0.0.1:18088/live
```

`/live` can return 200 as soon as the server is listening.

While still unready:

```bash
curl -i http://127.0.0.1:18088/ready
```

Expect HTTP 503 with JSON `"status": "starting"`; after the startup delay passes, expect HTTP 200 with `"status": "ready"`.

`curl --fail` typically exits non-zero on HTTP 4xx/5xx. When you need to read the HTTP 503 body, use `curl -i` as shown rather than mistaking silent `curl --fail` output for an unresponsive app.

### 13.7. Clean up this exercise's container

```bash
docker stop health-lab-ok
docker rm health-lab-ok
```

Do not use `docker rm -f` if a service holds data needing recovery; in this lab the service has no business data volumes.

## 14. Control experiment: start-period too short

Use the **same image** while increasing startup delay to 35 seconds and overriding start-period to 5 seconds.

```bash
docker run -d \
  --name health-lab-short \
  -e STARTUP_DELAY_SECONDS=35 \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  --health-start-period=5s \
  health-lab:1
```

In typical setups, after the short grace period, consecutive failed probes cause Docker to report `unhealthy` while the main process remains `running`:

```bash
docker ps --filter name=health-lab-short

docker container inspect --format \
  'running={{.State.Running}} health={{.State.Health.Status}}' \
  health-lab-short
```

Expected output at a point during startup:

```text
running=true health=unhealthy
```

Once elapsed time exceeds roughly 35 seconds, `/ready` returns 200. **Healthchecks continue executing periodically**, so the next PASS transitions status back to `healthy` without restarting the container.

### Interpreting results accurately

1. `unhealthy` does **not** mean PID 1 died.
2. Standalone Docker Engine **does not auto-restart** unhealthy containers.
3. If Compose uses a `service_healthy` dependency, the dependent service will remain unstarted while the API is unhealthy.
4. Recovering to healthy proves the probe passed again, **not** that all business features were tested.
5. The usual fix is adjusting readiness criteria or `start-period` based on measured startup time, **not** disabling the healthcheck.

Clean up the lab:

```bash
docker stop health-lab-short
docker rm health-lab-short
```

### Safely demonstrating timeouts conceptually

A hypothetical healthcheck:

```dockerfile
HEALTHCHECK --interval=10s --timeout=1s --retries=2 \
  CMD ["python", "-c", "import time; time.sleep(3)"]
```

will repeatedly exceed the timeout if Python executes normally. This is an **illustrative example**—never use it in place of a real healthcheck: it checks nothing in the app and only generates false failures. To test timeouts in practice, use an isolated test container rather than touching user-serving apps.

## 15. Docker Compose lab: waiting for a service to become ready

Reuse `app.py`, `healthcheck.py`, `Dockerfile`, and `.dockerignore`. Create `compose.yaml` in a **dedicated lab directory**:

```yaml
services:
  api:
    build: .
    environment:
      STARTUP_DELAY_SECONDS: "12"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      retries: 2
      start_period: 18s

  consumer:
    image: alpine:3.21
    command: ["sh", "-c", "echo consumer started; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
```

Notice `api` has no `ports:`: Compose creates a dedicated network for the project, so `consumer` can still reach `api:8080` internally. The healthcheck uses `127.0.0.1:8080` **inside the API container**; no host port is needed.

### Start and observe

```bash
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs api
docker compose logs consumer
```

On supporting Compose versions when conditions are met, `consumer` starts only after `api` turns healthy. Exact timing depends on healthcheck scheduling. Never infer from a successful `docker compose up -d` that all endpoints passed integration tests.

You can run the check directly inside the container:

```bash
docker compose exec api \
  python /app/healthcheck.py
```

This **runs a manual probe** and returns that single run's exit code; it does not replace Engine's accumulated `retries` health state.

Clean up the lab Compose project:

```bash
docker compose down
```

Do not pass `-v` indiscriminately in other projects, as it deletes named data volumes.

### When a dependency turns unhealthy later

`depends_on: condition: service_healthy` is a **startup** orchestration condition in Compose, not a guarantee that `consumer` will stop if `api` later becomes unhealthy. Consumers and other services must implement timeouts, retries/backoff, connection recovery, and runtime error handling.

In distributed systems, dependency readiness should be paired with circuit breakers, service discovery, and traffic-routing policies; Docker healthchecks alone do not create high availability.

## 16. Reading health status via CLI, inspect, and events

### Quick check with `docker ps`

```bash
docker ps --filter name=health-lab-ok
```

Example output might show:

```text
Up 23 seconds (health: starting)
Up 1 minute (healthy)
Up 2 minutes (unhealthy)
```

`docker ps` shows summary status at query time, without providing the full cause.

### Reading config and recent probe results

```bash
docker container inspect --format \
  '{{json .Config.Healthcheck}}' \
  CONTAINER_NAME
```

```bash
docker container inspect --format \
  '{{json .State.Health}}' \
  CONTAINER_NAME
```

When present, `.State.Health` normally reports current status, consecutive failure count, and recent probe entries with timestamps, exit codes, and outputs.

To print individual records:

```bash
docker container inspect --format \
  '{{range .State.Health.Log}}{{println .Start .End .ExitCode .Output}}{{end}}' \
  CONTAINER_NAME
```

Probe output may be truncated/kept short and must never include credentials, tokens, or sensitive content. When a container has no healthcheck, querying deep `.State.Health` fields may fail or return nothing; inspect the top-level object first.

### Monitoring status transition events

In a monitoring terminal:

```bash
docker events \
  --filter type=container \
  --filter event=health_status
```

Docker versions differ in exact event formatting and filtering; you can observe event type/actor and filter by container in log systems. `docker events` is useful for live watching, not permanent storage. Production solutions should export metrics/events and logs to an observability backend with retention.

### Do not overlook Docker context

```bash
docker context show
docker version
```

If the CLI is on your laptop while the daemon runs on another host, `docker inspect`/events reflect containers on the **connected daemon**. Loopback ports in a probe still refer to loopback inside the container, not your laptop.

## 17. Spotting common configuration mistakes

| Symptom | Possible cause | Check/fix |
| --- | --- | --- |
| Container `Up` yet fails to serve requests | Process running, readiness not met | Check `/ready`, logs, and startup duration |
| `unhealthy` too early on deploy | `start-period` too short, slow readiness | Measure startup p95/p99, tune start period and retries |
| No probes seen during startup | First cycle not reached yet or daemon/version difference | Inspect config, timing, and start interval |
| Long `start-period` yet still unhealthy early | Probe previously passed; later fails count | Inspect timeline and readiness criteria |
| Healthcheck always FAILS despite healthy API | Wrong port, URL, or `localhost` namespace in probe | Test manually inside container, inspect listening port |
| `unhealthy` after switching to distroless image | Shell/curl/wget/python missing in final image | Switch to a properly bundled probe binary |
| HTTP probe gets 503 yet Docker reports healthy | Script exits 0 without checking status | Check `curl --fail`, exit codes, and probe logic |
| Healthcheck repeatedly times out | Heavy endpoint, slow network, CPU throttling | Reduce probe work; set reasonable timeout |
| Healthcheck consumes high CPU | Interval too short or probe too heavy | Measure cost, increase interval, simplify endpoint |
| `retries=3` yet unhealthy post-startup | Three counted consecutive failures occurred | Check `.State.Health.Log` and `FailingStreak` |
| `unhealthy` yet Docker does not restart | Health status differs from container exit | Design recovery/monitoring/orchestration properly |
| `restart: always` still does not cure unhealthy | Restart policy does not fire on health status alone | Find app root cause instead of expecting restarts |
| Compose `depends_on` set yet DB not ready | Short syntax waits for start, not healthy | Use healthcheck + `condition: service_healthy` where appropriate |
| Dependent Compose service never created | Dependency never reaches healthy | Inspect health log, URL, start period, retries |
| `docker compose restart` does not apply new healthcheck | Old container retains prior config | Recreate cleanly via appropriate `up` |
| Healthcheck changed in Dockerfile yet unchanged at runtime | New image not built or container not recreated | Compare image IDs and `.Config.Healthcheck` |
| `--start-interval` rejected | Engine/frontend/Compose too old | Check versions; use fallback or approved upgrade |
| Healthcheck calls external Internet and fails DNS | External dependency, proxy, firewall, or CA | Use internal probe; separate downstream checks |
| Incident occurs while health stays healthy | Probe too shallow, interval too large, wrong failure mode | Add synthetic monitoring/metrics |
| Container OOMKilled right after being `healthy` | Probe does not predict memory exhaustion | Check OOM events, memory cgroups, `docker stats` trends |
| Health logs lack older errors | Docker stores only a few recent entries | Ship logs/events to centralized observability |
| Health endpoint exploited externally | Public endpoint leaking details | Bind internally, minimize output, apply auth/network policies |
| `/live` healthy while `/ready` fails | App alive yet unable to serve | Decide which signal drives Docker health |
| Host `curl localhost` works yet healthcheck fails | Host published port differs from container probe URL | Check probe inside container and HTTP status |

### Short investigation workflow

1. Confirm the **Engine, container ID, and image ID** being inspected.
2. Run `docker ps` to separate `running/exited` from `starting/healthy/unhealthy`.
3. Inspect `.Config.Healthcheck`: command, interval, timeout, retries, start period, and start interval if present.
4. Inspect `.State.Health`: recent probes, exit codes, `FailingStreak`, timestamps.
5. Read application logs; test the probe manually inside the container using available tools.
6. Verify whether the endpoint uses loopback or service networking, its HTTP status, and timeouts.
7. Compare against actual startup timeline, CPU/RAM/I/O pressure, DB migrations, and dependencies.
8. Fix probe conditions/parameters, rebuild/recreate if needed, and verify `starting` to `healthy`.
9. Collect metrics, events, alerts, and verification results in the real deployment environment.

Never blindly delete containers/volumes or disable healthchecks just to silence alerts. Recreating containers can lose data stored in the writable layer if not persisted properly.

## 18. Choosing parameters from data, not guesswork

Suppose an API has observed metrics:

```text
Startup time:
  p50 = 8 seconds
  p95 = 22 seconds
  p99 = 36 seconds

Probe latency:
  p50 = 30 ms
  p99 = 400 ms
  rarely up to 800 ms under CPU throttling

Risk:
  Prolonged readiness failures must be detected within roughly 1 minute
```

These are **hypothetical numbers** to practice reasoning, not universal recommendations for every service.

A reasonable reference configuration could be:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=45s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

If Engine supports it and you want faster startup checks:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=45s --start-interval=3s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

### Evaluation

- **Start period 45s** exceeds the 36s p99 startup with margin, while still requiring handling of outlier startups.
- **Timeout 2s** exceeds the assumed 400 ms p99 probe latency, tolerating brief spikes without lingering forever.
- **Interval 10s** balances detection speed with overhead, subject to CPU throttling and cluster size.
- **Retries 3** tolerates short glitches, requiring multiple consecutive cycles before marking unhealthy.
- If the app reports PASS prematurely before dependencies are ready, `start-period` will not fix flawed readiness logic.

### Multiplication cannot replace measurement

Saying "`interval=10s,retries=3` means failures are reported in exactly 30s" is **insufficiently accurate**. Actual timing also depends on:

- When the failure starts relative to the probe cycle.
- Whether probes finish quickly or hit the full timeout.
- `start-period`/`start-interval` durations.
- Docker daemon scheduler, host CPU, I/O, and contention.
- How long downstream systems take to read and act on health status.

For services with strict failure-detection SLAs, measure end-to-end from fault injection to alert/traffic reroute and tune observability/orchestration, not just a few `HEALTHCHECK` flags.

## 19. Healthchecks alone do not guarantee system availability

A single-container service:

```text
nginx -> api container
```

If `api` is unhealthy yet `nginx` keeps forwarding requests to it, the healthcheck does not automatically remove `api` from traffic. Changing routing requires a **load balancer/orchestrator that actively consumes health status or readiness endpoints** and enforces policy.

Across multiple replicas, combine:

1. **Readiness for traffic routing** to avoid sending requests to unready instances.
2. **Liveness and process monitoring** to detect hangs/crashes.
3. **Startup policies** to avoid killing instances legitimately initializing.
4. **Graceful shutdown** to drain in-flight requests during deploys.
5. **Retry/backoff and circuit breakers** during transient dependency failures.
6. **CPU/RAM limits** to avoid OOMs or prolonged starvation.
7. **Observability** tracking latency, errors, saturation, health transitions, and user impact.

Standalone Docker `HEALTHCHECK` is a **signal**, not an independent self-healing/HA service. Health status also does not prove an image was scanned for vulnerabilities, packages/CAs are valid, or volume data is safe.

### Connection between memory OOM and slow startup

Under CPU throttling or memory pressure, healthchecks can time out even when application logic is sound. Conversely, a fast health endpoint cannot detect every memory leak or native dependency issue. When the OOM killer terminates the main process, the container lifecycle moves to `exited` and periodic healthchecks stop as they do for any stopped container.

Diagnose **resources and health together**, avoiding raising `timeout` excessively to hide SLO violations.

## 20. Healthcheck security and operational safety

### Permissions and sensitive data

A healthcheck is a command executed periodically inside the container. If it runs complex shell scripts, reads credential files, logs into databases, or makes network calls, it also presents an **error and data-exposure surface**.

Principles:

- Never embed passwords, API keys, or bearer tokens in `HEALTHCHECK` commands, Dockerfiles, `docker inspect` output, or health logs.
- Avoid printing connection strings, PII-bearing response bodies, or sensitive internal details to probe stdout/stderr.
- If checking an authenticated dependency, grant least privilege via proper secrets mechanisms and check for leakage via process arguments/logs.
- Let health endpoints return minimal information; **never** expose stack traces, hostnames, runtime versions, or internal configuration publicly.
- Use non-root runtimes, filesystem permissions, and appropriate network policies; healthchecks should never require `--privileged`.
- Do not let probes write business data or create side-effect resources.
- Enforce timeouts in both the HTTP client and Docker; prevent hung scripts from piling up processes.
- Whenever the image changes, verify probe tools still exist in the **final image**.
- If using shell form, escape/quote carefully; never interpolate untrusted input into shell commands.

### Risk of overly deep healthchecks

Suppose every 5 seconds a probe runs a heavy database query. Across 200 containers, that check volume generates substantial load—especially when the database is already degraded. The healthcheck can **worsen the outage**.

Keep probes short, use cached state where sensible, layer checks (local readiness vs external synthetic monitoring), and apply rate limits/timeouts to dependency checks. Never turn a healthcheck into a recurring load test.

## 21. Pre-release checklist

| Question | Verification criterion |
| --- | --- |
| What does the healthcheck measure? | Liveness/readiness clearly defined by function |
| Is the container listening on the right port? | Probe targets right namespace, URL, and internal port |
| Are exit codes 0/1 handled properly? | HTTP 503/connection errors cause probe failure |
| Can the probe run in the final image? | Required binaries and dependencies present, no missing shell |
| How was interval chosen? | Overhead vs detection-speed requirements measured |
| Is timeout reasonable? | Larger than normal probe latency, smaller than hang threshold |
| How were retries chosen? | Not hypersensitive to transient glitches, does not hide real outages long |
| Does start period reflect startup p95/p99? | Provides headroom without generating false unhealthies |
| Can the probe PASS too early? | Returns success only after app is genuinely ready |
| Using start interval? | Engine/Compose compatibility verified, startup cadence tested |
| Are Dockerfile/Compose configs consistent? | Verified via `docker compose config`, `.Config.Healthcheck` |
| Using `depends_on` for dependencies? | Where needed, `condition: service_healthy` and app still has retries |
| What action follows unhealthy? | Alerting, routing, operator, or orchestrator action clearly defined |
| Is Docker restart policy understood? | Unhealthy is not treated as process exit |
| Are logs and metric histories collected? | Health transitions, latency, failures, app logs, resource metrics |
| Does the probe leak secrets/PII? | Minimal command/output, restricted permissions |
| Does checking create load? | Probe cost measured at realistic replica count |
| Are mid-run failures handled? | Backoff/reconnect, readiness can return to healthy |
| Does startup differ across platforms/hosts? | Measured on AMD64/ARM64, Desktop/production hardware as needed |
| Was controlled fault injection run? | Tested starting, healthy, unhealthy, recovery, timeout |
| Is an investigation runbook ready? | Inspect logs, config, events, networking, and resources |
| Is there a rollout/rollback plan? | Image digest, Compose recreate, volume and dependency compatibility |

**Operational benchmark:** when a service is genuinely unready, health status must not report healthy falsely; when ready, it must not flap unhealthy due to an overly heavy probe or overly tight timeout. Furthermore, health status must connect to an intentional action in the pipeline or monitoring system.

## 22. Self-check questions

1. Why can a `running` container still be `unhealthy`?
2. How does Docker `HEALTHCHECK` differ from process lifecycle states?
3. How do `starting`, `healthy`, and `unhealthy` transition between one another?
4. What does `interval` control, and why should probe scheduling not be treated like an exact wall clock?
5. Does `timeout` apply per probe or to total application startup time?
6. Why should an HTTP probe have a shorter client timeout than Docker's health timeout?
7. Does `retries=3` count three total errors or three counted consecutive errors?
8. How does a PASS between two failure streaks affect the `retries` counter?
9. Does `start-period=60s` delay all healthchecks for 60 seconds?
10. If a probe PASSES at second 20 of a 60-second start period and then FAILS, are those failures counted?
11. How does `start-interval` differ from `interval` and `start-period`?
12. Why must Engine/Compose versions be checked before using `start-interval`?
13. What do HEALTHCHECK exit codes 0 and 1 mean? Why avoid intentionally using exit code 2?
14. What advantage does `CMD` exec form have for shell-less images?
15. Why can checking only an open TCP port create false healthy states?
16. When should a Docker healthcheck call `/ready` instead of `/live`?
17. Why does an in-container healthcheck not need Docker `-p` to call `127.0.0.1:8080`?
18. For an API container calling a DB container, is `localhost:5432` correct?
19. Which two inspect commands show `.Config.Healthcheck` and `.State.Health`?
20. Why does standalone Docker Engine not auto-restart a container solely for being `unhealthy`?
21. Which part of startup dependency does Compose `depends_on: condition: service_healthy` solve?
22. Why does `depends_on` not replace retries if a dependency drops at runtime?
23. In the Python lab, what is the difference between `/live` and `/ready`?
24. Why can lowering `start-period` to 5 seconds cause a 35-second startup app to be reported unhealthy?
25. When an app recovers from `unhealthy` to `healthy`, must Docker restart the container to update the status?
26. Which CPU, memory, or I/O metrics can make a probe time out even when endpoint logic is sound?
27. How can you prevent healthchecks from overloading an already struggling database?
28. Why should tokens or sensitive details never be written to healthcheck output?
29. If health status is healthy yet users still see errors, what extra observability should you add?
30. Which failure modes must be tested before using a healthcheck to gate production traffic?

**Key summary:** **`interval`** adjusts check cadence, **`timeout`** bounds **each** probe run, **`retries`** requires **consecutive** failures, and **`start-period`** grants failure grace during startup without **delaying** probes. When supported, **`start-interval`** provides a dedicated startup cadence. A single PASS can mark healthy early, causing subsequent FAILs to count even before the nominal start period ends. Docker health status **differs** from running/stopped lifecycle states and does not automatically ensure restarts or HA. To configure it properly, measure actual startup, write meaningful low-cost probes, verify `.Config.Healthcheck`/`.State.Health`, and wire health status into proper monitoring, orchestration, and incident-response workflows.
