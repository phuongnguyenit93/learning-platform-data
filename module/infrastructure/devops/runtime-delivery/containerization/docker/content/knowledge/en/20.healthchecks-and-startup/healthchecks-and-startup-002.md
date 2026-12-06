# Designing HEALTHCHECK commands around actual serving capability

A container can be in the `running` state while the application inside has not opened its port yet, is still loading data, has not finished migrations, is blocked calling a database, or simply returns HTTP `503 Service Unavailable`. Thus, **an alive PID 1 process does not mean the application is ready to serve**.

Docker supports the `HEALTHCHECK` instruction in Dockerfiles and `healthcheck` configuration in Compose to periodically execute a check **within the container's context**. Results are translated by Docker Engine into `starting`, `healthy`, or `unhealthy` states. A useful healthcheck must reflect the ability to deliver the expected functionality, not just verify that a process exists or a TCP port is open.

This lesson is part of the **Healthchecks and startup** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module: combining Docker Engine, images/containers, networking, volumes, Dockerfiles, BuildKit, Compose, resource management, and supply-chain security to design observable startup behavior, reliable deployments, and operational troubleshooting.

**Most important idea:** define what "able to serve" means for this specific service first, then write a **small, fast, safe check with accurate exit codes** to measure it. Not every service shares the same definition of healthy.

## Learning objectives

After this lesson, you will be able to:

- Distinguish `running`, `starting`, `healthy`, `unhealthy`, **liveness**, **readiness**, and **startup**.
- Write correct `HEALTHCHECK CMD` syntax in exec form and `CMD-SHELL` in shell form.
- Select `--interval`, `--timeout`, `--retries`, and `--start-period` parameters suited to actual startup times.
- Design `/healthz` and `/readyz` endpoints around the application's request-handling capability without causing abnormal load or leaking secrets.
- Create Dockerfiles with healthchecks **that do not rely on tools absent** from the runtime image.
- Inspect `docker inspect .State.Health` and recent probe logs for diagnostics.
- Use Compose `healthcheck` and `depends_on: condition: service_healthy` to coordinate dependencies **at startup**, understanding post-startup limits.
- Avoid confusing healthchecks with auto-restart, load balancing, data migrations, or overall product quality guarantees.

## 1. Process aliveness, serving capability, and Docker states differ

Suppose an API needs to load configuration, connect to a database, and warm caches before handling requests. During that window, the API process is running yet returns `503` for business requests.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: Start PID 1
    state Running {
        [*] --> Starting: Has HEALTHCHECK
        Starting --> Healthy: Probe succeeds
        Starting --> Unhealthy: Enough failures per rules
        Healthy --> Unhealthy: Consecutive probes fail
        Unhealthy --> Healthy: Probe succeeds again
    }
    Running --> Exited: PID 1 terminates
~~~

This diagram aids visualization; container `running`/`exited` state and health status **are two separate observation dimensions**. When a container defines no healthcheck, `.State.Health` is typically absent; that does not mean Docker has confirmed the application is healthy.

| Concept | Question answered | What is **not** guaranteed |
| --- | --- | --- |
| `running` | Is PID 1 in the container still running? | Service is accepting or properly handling requests |
| Liveness | Is the process/app stuck and unable to self-recover? | It is eligible to receive new traffic |
| Readiness | Can the **current** instance accept and serve traffic properly? | It will remain healthy indefinitely |
| Startup | Has the application cleared a potentially lengthy initialization phase? | External dependencies will never fail |
| Docker `healthy` | Did the recent HEALTHCHECK command succeed per Engine rules? | Every endpoint and every dependency works |
| Docker `unhealthy` | Did enough consecutive checks fail under current parameters? | PID 1 exited or Engine restarted the container |

### 1.1. Liveness, readiness, and startup are not a single check

**Liveness** should detect situations where an instance can no longer make progress on its own, such as a completely stuck event loop or inability to respond to a trivial request. Failing liveness in a system with an appropriate restart mechanism **may** lead to recreating the process.

**Readiness** indicates whether an instance should receive new requests right now. During database maintenance, the application may stay alive, perform cleanup, and recover connections; temporarily marking it **not ready** is usually better than continuously restarting it.

**Startup** provides a grace period for long initializations. In Docker Engine, `--start-period` avoids counting early failures toward the `unhealthy` threshold. Docker provides **a single container healthcheck**, not three separate probe types like some orchestrators.

A healthcheck endpoint should test only what ties directly to **the purpose for which you consume health status**, for example:

- If Compose waits on `service_healthy` before starting a client, the check should lean toward **readiness**.
- If an external system only wants a signal that the process still responds, a lightweight internal **liveness** check may suffice, though it should not be used to declare the instance ready.
- If you want to verify a specific feature's dependencies, use a **dedicated endpoint** or a controlled synthetic transaction rather than cramming the entire system into a short-interval healthcheck.

### 1.2. Running but not yet ready: a startup timeline example

~~~text
T+0s   Docker starts container, PID 1 is alive
T+2s   HTTP server opens port, app still loading data
T+6s   /healthz -> 200; /readyz -> 503
T+9s   Cache/connection pool ready
T+10s  /readyz -> 200
T+25s  Essential dependency unavailable: /readyz -> 503
T+40s  Recovery succeeds: /readyz -> 200
~~~

This is an **illustrative timeline**, not timestamps guaranteed by Docker. A probe checking only a TCP port would report success from T+2s even though business functionality is unusable. When designing readiness, observe the state the API actually relies on to serve requests.

## 2. HEALTHCHECK is a command executed inside the container

Dockerfile supports the form:

~~~dockerfile
HEALTHCHECK [OPTIONS] CMD command
~~~

On each probe cycle, Docker Engine runs the configured command inside the **running container**. The check can call a loopback HTTP endpoint, perform a simple IPC check, or inspect internal status through a dedicated utility.

Common example when the image actually contains `curl`:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/readyz > /dev/null || exit 1
~~~

This example is valid only when:

1. `curl` **exists** in the runtime image.
2. The server **is actually listening** on `127.0.0.1:8080` from inside the container.
3. `/readyz` returns a success HTTP code when the instance can serve.
4. A shell and `> /dev/null` redirection syntax are present if using shell form.

With `scratch`/distroless images lacking a shell or `curl`, you cannot copy that line verbatim into a Dockerfile and expect it to work. Use an existing check executable or write a **lightweight probe program** matching the runtime.

### 2.1. Exec form, shell form, and Compose CMD-SHELL

Two common forms:

~~~dockerfile
# Exec form: runs executable directly, no shell needed.
HEALTHCHECK CMD ["python", "/app/healthcheck.py"]
~~~

~~~dockerfile
# Dockerfile shell form: requires /bin/sh or a compatible shell in the Linux image.
HEALTHCHECK CMD curl -fsS http://127.0.0.1:8080/readyz >/dev/null || exit 1
~~~

In **Docker Compose**, checks are written under `test:` with `CMD-SHELL`:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/readyz >/dev/null || exit 1"]
~~~

| Choice | Usually appropriate when | Pitfalls |
| --- | --- | --- |
| `CMD ["program", "arg"]` | A check executable exists; want to minimize shell reliance | Cannot use shell operators like `|`, `&&`, `>` |
| Dockerfile `HEALTHCHECK CMD command` | Need command chaining, redirection, exit code checks | Image needs a shell; quoting/pipes easily skew results |
| Compose `test: ["CMD-SHELL", "..."]` | Configuring shell-style healthchecks in Compose | Different syntax from Dockerfile; requires an appropriate shell |

**Avoid pipelines that mask errors:** a command like `curl URL | grep "ok"` can inherit `grep`'s exit code even if `curl` fails, depending on the shell and error handling. If pipes are unavoidable, control exit status explicitly or prefer an executable probe that checks HTTP codes/bodies directly.

### 2.2. What do exit codes mean?

| Exit code | HEALTHCHECK meaning |
| --- | --- |
| `0` | Probe succeeded, container considered healthy per state machine |
| `1` | Probe failed, Engine counts toward failure/retries logic |
| `2` | Reserved value; **do not use** in application checks |

If a script prints `OK` to stdout yet exits with code `1`, Docker still considers the check **failed**. Conversely, if it prints an error yet exits `0` because the shell returns the last command's exit code, Docker records a pass. Thus **exit code is the primary contract**; output only assists debugging.

Common design mistakes:

~~~sh
# AVOID: only prints "unready", while echo can exit 0.
if ! curl -fsS http://127.0.0.1:8080/readyz; then
  echo "unready"
fi
~~~

Fix by returning non-zero:

~~~sh
curl -fsS http://127.0.0.1:8080/readyz >/dev/null || exit 1
~~~

However, `curl -f` evaluates mainly HTTP status codes (notably 4xx/5xx errors); it does not inspect business payload or every redirect case. For critical readiness, use an endpoint with well-defined status codes and a probe verifying the required signals.

## 3. Choosing interval, timeout, retries, and start-period

Example:

~~~dockerfile
HEALTHCHECK --interval=10s --timeout=2s --start-period=30s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
~~~

| Option | Role | Design notes |
| --- | --- | --- |
| `--interval=10s` | Scheduling gap between checks per Docker's mechanism | Too short increases load/logs; too long delays detection |
| `--timeout=2s` | Maximum time allowed for **a single probe run** | If the probe hangs or expires, it counts as a failure |
| `--retries=3` | Consecutive failures required to transition to `unhealthy` | Not the number of times Docker retries within one probe |
| `--start-period=30s` | Grace period for failures during startup | Does not keep status `starting` forever once a probe passes |

**Timing principle:** the probe must be **significantly faster and cheaper** than `timeout`, while leaving enough time to complete under legitimate machine load. If the endpoint routinely takes over 2 seconds when healthy, `timeout=2s` will cause false negatives.

The values above are **illustrative only**, not standard defaults for every service. An API responding in milliseconds and a batch system loading a 10 GB artifact have completely different needs.

### 3.1. Understanding start-period accurately

`--start-period` prevents **failed probes** during startup from incrementing the failure counter as usual. However, **if a probe succeeds during the start-period**, Docker can treat the container as having started serving; subsequent failures are counted even if the remaining grace window has not elapsed.

Example:

~~~text
T+0s   Start container -> status starting
T+5s   Probe fails -> startup grace, does not increment unhealthy threshold
T+10s  Probe succeeds -> status healthy (startup considered successful)
T+15s  Probe fails -> begins counting consecutive failures
T+20s  Probe fails -> continues counting
T+25s  Probe fails -> may transition to unhealthy if retries=3
~~~

Exact scheduling depends on `interval`, probe runtime, container start time, and Engine internals; do not treat this diagram as a fixed per-second cron.

**Common misconception:** setting `start-period=60s` and believing the container cannot become `unhealthy` before T+60s. An early passing probe can end the grace logic sooner.

### 3.2. Adding start-interval when supported

Newer Dockerfile frontends/Engines support `--start-interval` to adjust the check cadence **during start-period**, separate from the steady-state `--interval`. This option has version requirements; if an environment rejects it, verify the running Docker/BuildKit/Dockerfile frontend rather than forcing it blindly.

Example for environments **verified to support it**:

~~~dockerfile
# syntax=docker/dockerfile:1
HEALTHCHECK --interval=30s --start-period=40s --start-interval=5s \
  --timeout=3s --retries=3 CMD ["python", "/app/healthcheck.py"]
~~~

`--start-interval` is not mandatory for a proper healthcheck. If startup and steady state do not require different frequencies, the four core parameters are usually sufficient.

### 3.3. Do not compute time-to-unhealthy with rigid multiplication

"Three retries times 10 seconds always equals exactly 30 seconds" is inaccurate. Probe timing is affected by each run's execution time, startup state, Engine version, and prior healthy passes. Use `docker inspect .State.Health.Log`, `FailingStreak`, and timestamps to measure actual behavior.

### 3.4. A bad healthcheck can itself cause an outage

If a healthcheck runs a large SQL scan every 2 seconds, invokes `curl` without a timeout, or spawns a new JVM on every check, the check can:

- Spike CPU/RAM/I/O and add latency to real business traffic.
- Exhaust connection pools when the service is already stressed.
- Flood logs with warnings, obscuring other incidents.
- Cause healthy/unhealthy flapping induced by the probe's own load.
- Trigger false timeouts under CPU throttling even while the app can still serve.

The default design should be **O(1) or near-constant time**, with no business side effects, no migrations, no record creation, no large file reads, and no fan-out to external services every few seconds.

## 4. Designing checks around real serving capability

A reliable healthcheck must answer: **can this instance serve the type of requests the system intends to send it right now?** Clarify:

1. Who will **consume** health status—operators, Compose startup gating, dashboards, or an external orchestrator?
2. What **minimum conditions** does the service genuinely need to perform its business function?
3. If conditions temporarily fail, should the instance be **drained of traffic** or genuinely **restarted**?
4. How much CPU, I/O, connections, and time is each probe allowed to consume?
5. What information may appear in logs/responses without exposing sensitive data?

### 4.1. Healthy definitions by service type

| Service | Too shallow | More appropriate check | What to avoid |
| --- | --- | --- | --- |
| HTTP API | Only `ps` checking PID | HTTP `/readyz` verifying router, config, and essential components ready | Calling write operations on every probe |
| Reverse proxy | Nginx process alive | Loopback request to listener and representative local route | Calling dozens of upstreams on every probe |
| Database | Checking open TCP port | Vendor-supported readiness/auth check, accounting for primary/replica roles | Creating/dropping tables or heavy queries |
| Message broker | PID exists only | Management API/health signal showing node accepts appropriate work | Publishing real messages to production queues every few seconds |
| Worker queue | Worker process present | Worker main loop progressing, essential queue connected, not stuck | Restarting when queue is empty or during a valid long job |
| Scheduled/batch job | Not yet exited | Usually **exit code/job result**, not forcing an HTTP healthcheck | Turning a short job into a daemon just to show healthy status |
| Static web server | Process exists | HTTP GET on a small internal asset returning expected status | Calling external CDN to judge local server health |

**There is no universal check:** reading `/healthz` does not prove customer transactions work; querying the database does not prove every API endpoint works. Design around each service's **operational contract**.

### 4.2. Liveness can be shallow; readiness needs the right dependencies

An HTTP API might define:

~~~text
GET /healthz
  200 OK       event loop and HTTP handler still respond

GET /readyz
  200 OK       initialization done, ready to receive requests
  503          startup incomplete or essential dependency lost
~~~

However, readiness **should not** blindly depend on every external service. If an API serving local cache still works when an analytics service goes down, marking the entire API unready because of analytics is overreacting and risks cascading failures. Classify dependencies:

- **Essential:** without it, requests sent to the instance will fail; consider reflecting it in readiness.
- **Non-essential:** can degrade while core features keep working; report via separate metrics.
- **Globally shared:** if all replicas mark themselves unready when a single global dependency glitches, you risk pulling **all** traffic and worsening the incident. Design graceful degradation, cache/fallbacks, and suitable LB policies.

### 4.3. Avoid probes with side effects

Healthchecks are **not full synthetic business transaction tests**. A GET to `/readyz` is normally far better than a POST creating orders, sending emails, or charging payments. If you need end-to-end verification with synthetic transactions, run it in a separate monitoring pipeline using sandbox/test accounts and controlled cleanup.

Likewise, never put SQL migrations, table-locking operations, `npm install`, artifact downloads, database backups, or file deletions inside `HEALTHCHECK`. Probe commands must be safe to run repeatedly, concurrently with real traffic, and without mutating application state.

### 4.4. Why check via `127.0.0.1`?

For a containerized HTTP service, calling `http://127.0.0.1:PORT/readyz` from HEALTHCHECK:

- Needs no published host port, service DNS name, or external network.
- Tests the listener and handler **inside the container itself**.
- Separates "app not listening" from host port publishing/NAT issues.

Yet this **only verifies locally**. A container can report healthy via `127.0.0.1` even when:

- The app binds loopback only so **other containers cannot reach it** over bridge networks.
- `docker run -p`/Compose `ports` are misconfigured or firewalls block external clients.
- A reverse proxy misroutes hosts/headers/TLS, auth fails, or an LB misses the endpoint.

Therefore, internal healthchecks must be paired with **smoke tests from real clients or the target network** in CI/CD and monitoring, never used as sole proof of external reachability.

### 4.5. Do not let health endpoints leak internal state

Health endpoints should return short responses with clear status codes, such as:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

ready
~~~

When not ready:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain

not ready
~~~

Never return database passwords, DSNs containing credentials, access tokens, environment variables, internal topology, stack traces, or host IP lists on a potentially reachable endpoint. Never pass secrets in probe URLs, because healthcheck commands and outputs can appear in Docker image config/inspect or logs.

If a health endpoint is strictly internal, restrict listeners, reverse proxy routes, or network access; do not use "it's just a health endpoint" as an excuse to expose an extra host port openly to the Internet.

## 5. What happens when Docker marks a container unhealthy?

A common misconception: `HEALTHCHECK` **does not automatically restart a container** when its status changes to `unhealthy`.

~~~mermaid
flowchart TD
    A["PID 1 still running"] --> B["Docker probe fails enough retries"]
    B --> C["Health status = unhealthy"]
    C --> D["docker ps / inspect / events show status"]
    C -.-> E["Does not turn into container exit"]
    C -.-> F["Does not trigger restart policy for unhealthy"]
    G["PID 1 exits / gets killed"] --> H["Container exited"]
    H --> I["Restart policy may apply per configuration"]
~~~

`--restart=always`, `--restart=unless-stopped`, or Compose restart policies act on **container/process lifecycle**, not merely `Health.Status=unhealthy`. External monitors or orchestrators may react to health status according to their own policies, but never **silently assume** Docker Engine performs that action.

| Observation | Standard Docker Engine | Operational action |
| --- | --- | --- |
| Container `running (healthy)` | PID 1 running and recent probe passed | Continue functional monitoring |
| Container `running (unhealthy)` | PID 1 still running, probes failed past threshold | Inspect health log, app logs, dependencies/resources |
| Container `exited` | PID 1 terminated | Investigate exit code, signal, OOM, and restart policy |
| Service waiting on healthy dependency in Compose | Compose waits before starting dependent service | Does not mean Compose drains traffic or restarts if dependency turns unhealthy later |

If a container restarts right when it turns unhealthy, check **who** actually triggered the restart: the app exiting on its own, OOM killer, an operator, a monitoring agent, daemon policy, or external orchestration.

## 6. Self-contained lab: HTTP API with real startup and readiness

This lab uses the Python standard library to avoid installing `curl` just for healthchecks. `/readyz` returns `503` for the first few seconds during initialization and `200` once ready. We also include a test flag to **temporarily switch to unready without terminating PID 1**, letting us observe Docker health status changes.

Create directory:

~~~text
healthcheck-lab/
├── Dockerfile
├── app.py
├── healthcheck.py
└── .dockerignore
~~~

No package manager or Internet access inside the container is needed to run probes. Docker may still need network access to pull `python:3.13-alpine` on the first build.

### 6.1. Write `app.py`: separate healthz and readyz

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import time


STARTED_AT = time.monotonic()
STARTUP_SECONDS = 8.0
NOT_READY_FLAG = Path("/tmp/health-lab-unready")


def is_ready() -> bool:
    started = (time.monotonic() - STARTED_AT) >= STARTUP_SECONDS
    return started and not NOT_READY_FLAG.exists()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, content = 200, b"alive\n"
        elif self.path == "/readyz":
            status = 200 if is_ready() else 503
            content = b"ready\n" if status == 200 else b"not ready\n"
        elif self.path == "/hello":
            status = 200 if is_ready() else 503
            content = b"hello\n" if status == 200 else b"warming up\n"
        else:
            status, content = 404, b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    print("HTTP server starting on 0.0.0.0:8080", flush=True)
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.serve_forever()
~~~

In this simulation:

1. The process listens on `0.0.0.0:8080` immediately upon start.
2. `/healthz` returns 200 as long as the HTTP handler is running.
3. `/readyz` returns 503 during **the first ~8 seconds** or whenever `/tmp/health-lab-unready` exists.
4. `/hello` simulates a business request: returning 200 only when `is_ready()` is true.

This is a **timer-simulated startup condition**, not a production pattern. In a real application, `is_ready()` must inspect real state (initialization, essential connection pools, request-serving ability) rather than waiting 8 seconds and claiming health.

### 6.2. Write `healthcheck.py`: validate response and exit code

~~~python
import sys
import urllib.error
import urllib.request


URL = "http://127.0.0.1:8080/readyz"


def main() -> int:
    try:
        with urllib.request.urlopen(URL, timeout=1.0) as response:
            content = response.read(64)
            if response.status == 200 and content == b"ready\n":
                return 0
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        # Log only the error class. Do not log tokens, config, or sensitive data.
        print("readiness failed:", type(error).__name__, file=sys.stderr)
        return 1

    print("readiness failed: unexpected response", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
~~~

**Read carefully:**

- Uses `urllib.request` from Python stdlib, without needing `curl`.
- Internal 1-second request timeout is **smaller than** the 2-second Engine timeout, giving the probe a chance to fail cleanly.
- Checks both HTTP status `200` and exact body `ready\\n` per the lab contract.
- Returns exit code `0` when healthy, `1` on HTTP 503, TCP refused, timeout, or unexpected response.
- Contains no credentials in the URL. Output is restricted to the **error type**, avoiding internal information leakage.

In `urllib.request.urlopen`, HTTP 503 raises `HTTPError` (a subclass of `URLError`), which hits the `except` branch and returns `1`. Other exceptions in real programs should follow your contract; even if a probe crashes, Engine records a failure, though concise diagnosable output is best practice.

### 6.3. Dockerfile: HEALTHCHECK matching the runtime

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

WORKDIR /app
COPY app.py healthcheck.py ./

# Container port bound by the HTTP server; not auto-published to host.
EXPOSE 8080

# No need to install curl or an extra shell to run the probe.
HEALTHCHECK --interval=5s --timeout=2s --start-period=15s --retries=3 \
    CMD ["python", "/app/healthcheck.py"]

# App and probe do not need root to bind port 8080 or read the flag in /tmp.
USER 10001:10001
CMD ["python", "-u", "/app/app.py"]
~~~

Both the app and healthcheck use the Python interpreter already in the runtime image. `USER 10001:10001` is a numeric UID/GID, requiring no username entry in `/etc/passwd` for this example. Both the Python scripts and `/app` need read permission for that user; with `COPY` in this example, files are created with appropriate read permissions.

`HEALTHCHECK` does not execute during `docker build`; it is stored in image metadata and run by Engine when **the container runs**. Hence a successful Dockerfile build does not prove the endpoint is healthy.

Create `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__/
*.pyc
dist/
build/
*.log
~~~

Do not send secrets, logs, or temporary files into the build context. In real projects, files required for build/test must be kept intentionally; selective `COPY` reduces the chance of accidentally baking unwanted contents into the image.

### 6.4. Build, run, and observe startup states

Inside `healthcheck-lab`:

~~~bash
docker build -t health-lab:1 .
docker image inspect --format '{{json .Config.Healthcheck}}' health-lab:1
docker run -d --name health-lab -p 127.0.0.1:18098:8080 health-lab:1
docker ps --filter name=health-lab
~~~

If host port `18098` is used by another service, pick a free high port and update it consistently across access commands. The built image only defines **container port 8080**; host port mapping is a runtime setting.

Right after `docker run`, `docker ps` may show `(health: starting)`. Over subsequent probes, once `/readyz` returns 200, status transitions to `healthy`. Actual timing depends on startup speed, probe scheduling, and host load. Do not expect `healthy` at exactly T+8s, as Engine may not run a probe at that exact second.

From the host:

~~~bash
curl -i --connect-timeout 2 --max-time 5 http://127.0.0.1:18098/healthz
curl -i --connect-timeout 2 --max-time 5 http://127.0.0.1:18098/readyz
curl -i --connect-timeout 2 --max-time 5 http://127.0.0.1:18098/hello
~~~

If called right during startup, `/healthz` returns 200 while `/readyz` and `/hello` return 503. Once simulated initialization finishes, `/readyz` and `/hello` return 200. This proves **an open TCP port and responsive HTTP handler are not enough to conclude the app is ready**.

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; use `curl.exe` for standard curl syntax. Host commands apply only if the Docker Engine/backend publishes loopback on the controlled host; with a remote Docker context, your laptop's `localhost` is not the remote host's localhost.

### 6.5. Reading Health.Status, FailingStreak, and probe entries

~~~bash
docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' health-lab
docker inspect --format '{{json .State.Health}}' health-lab
docker ps --filter name=health-lab --format "table {{.Names}}\t{{.Status}}"
~~~

When `HEALTHCHECK` is configured and Engine has run probes, `.State.Health` typically contains:

~~~json
{
  "Status": "healthy",
  "FailingStreak": 0,
  "Log": [
    {
      "Start": "2026-01-01T00:00:00Z",
      "End": "2026-01-01T00:00:00Z",
      "ExitCode": 0,
      "Output": ""
    }
  ]
}
~~~

This is a **structural illustration**, not actual captured output; timestamps, entry count, and output depend on your container. Docker retains only a handful of recent healthcheck records, not a long-term log archive. Never write secret data to `Output`.

Reading specific fields individually:

~~~bash
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' health-lab
docker inspect --format '{{if .State.Health}}{{.State.Health.FailingStreak}}{{end}}' health-lab
docker inspect --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}' health-lab
docker logs --tail 30 health-lab
~~~

`docker logs` typically records stdout/stderr from **the main application process** and processes attached to the logging driver per runtime configuration, whereas healthcheck command output is stored by Engine in **Health.Log**. Therefore `docker logs` and `docker inspect .State.Health.Log` provide **two complementary sources of evidence**, neither fully replacing the other.

### 6.6. Intentionally failing readiness while keeping the app running

Perform only on the **lab container**:

~~~bash
docker exec health-lab sh -c 'touch /tmp/health-lab-unready'
docker exec health-lab python /app/healthcheck.py
docker inspect --format '{{json .State.Health}}' health-lab
~~~

`python /app/healthcheck.py` is expected to exit with code `1` here. This is a **manual check** and does not make Docker Engine increment `FailingStreak` the way Engine-scheduled probes do. To observe the official transition from `healthy` to `unhealthy`, let Engine execute scheduled probes until `--retries=3` is reached.

Meanwhile:

~~~bash
docker ps --filter name=health-lab
curl -i http://127.0.0.1:18098/healthz
curl -i http://127.0.0.1:18098/readyz
~~~

Expected observations:

- Container **stays Running** because PID 1 does not exit.
- `/healthz` continues returning 200—the main app loop is working.
- `/readyz` returns 503, Engine records failing probes, and after the threshold it displays `(unhealthy)`.
- Docker Engine **does not auto-restart the container just for being unhealthy**.

If auto-restart is enabled or an external orchestrator is running, inspect logs and events to verify whether something else triggered a restart; do not guess from health status alone.

### 6.7. Recovering without recreating

~~~bash
docker exec health-lab sh -c 'rm -f /tmp/health-lab-unready'
docker exec health-lab python /app/healthcheck.py
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' health-lab
~~~

A manual probe returning `0` proves the endpoint is ready again at that moment. Engine-managed status may still show `unhealthy` until **Engine's next scheduled probe** succeeds; then the container returns to `healthy` without needing a restart.

This is an important property: transient dependency failures do not necessarily require restarting the process. Applications should use retry/backoff and recover gracefully when appropriate.

### 6.8. Clean up only the lab resources

~~~bash
docker stop health-lab
docker rm health-lab
~~~

Those commands do not remove image `health-lab:1`; if no longer needed, delete **only the lab image tag** once no containers reference it:

~~~bash
docker image rm health-lab:1
~~~

Do not run `docker system prune -a --volumes` to clean up an exercise: it can affect images, build cache, and volumes belonging to other projects.

## 7. Docker Compose healthcheck and depends_on

Compose lets you declare healthchecks at the service level, overriding or extending image behavior, and use `depends_on` to require that **dependencies reach healthy during startup**.

### 7.1. Compose example reusing the lab Dockerfile

Create `compose.yaml` inside `healthcheck-lab`:

~~~yaml
services:
  api:
    build: .
    image: health-lab:compose
    ports:
      - "127.0.0.1:18098:8080"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      start_period: 15s
      retries: 3

  client:
    image: alpine:3.21
    command: ["sh", "-c", "wget -qO- http://api:8080/hello; sleep 120"]
    depends_on:
      api:
        condition: service_healthy
~~~

Explanation:

- Compose builds service `api` from the Dockerfile containing a healthcheck; the `healthcheck:` block in Compose **overrides the corresponding healthcheck settings** for that service per Compose.
- `client` waits for `api` to become `healthy` before Compose starts it under the `service_healthy` condition.
- From `client`, URL `http://api:8080/hello` uses the service name and **container port 8080** on Compose's default network, without needing host port `18098`.
- The client `command` runs a single HTTP request and then `sleep` so the container remains inspectable; it is not a production application.

Run:

~~~bash
docker compose -p health-lab-compose config
docker compose -p health-lab-compose up -d --build
docker compose -p health-lab-compose ps
docker compose -p health-lab-compose logs --tail 50 api
docker compose -p health-lab-compose logs --tail 50 client
~~~

**Note:** if you just completed Lab 6 and container `health-lab` is still publishing port `18098`, Compose will attempt to bind the same host port and hit a **port conflict**. Stop/remove the Lab 6 container per Section 6.8 before running Compose, or choose a separate host port for Compose.

Once `api` becomes healthy, `client` runs and logs `hello`. If `client` fails after starting, Compose does not guarantee future connection retries or ongoing `api` readiness. Real applications require client retry/backoff, timeouts, reconnect handling, and proper dependency checks.

### 7.2. depends_on: service_healthy does not replace ongoing traffic management

`service_healthy` primarily **coordinates startup order by dependency relationship**. It does not mean:

- Docker Compose will continuously monitor and **stop `client`** if `api` later becomes unhealthy.
- Every request from `client` after startup will succeed.
- When `api` turns unhealthy, Compose automatically creates a new `api` container.
- If a global dependency fails, restarting all dependent services will reliably recover them.

For infrastructure requiring load balancing, rolling updates, service routing, and automated recovery, design the appropriate orchestration and monitoring components. Docker Compose is an application definition and startup tool; it does not provide the full readiness/liveness policies of full orchestration platforms.

### 7.3. CMD-SHELL in Compose and quoting pitfalls

Compose supports:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "python /app/healthcheck.py"]
  interval: 10s
  timeout: 3s
  retries: 3
~~~

This block is an **alternative** for `api`'s `healthcheck:` block—do not add two `healthcheck` blocks to the same service. Use `CMD-SHELL` when you explicitly need a shell; with a Python script already present, `["CMD","python","/app/healthcheck.py"]` is usually simpler and less prone to quoting mistakes.

Example of a flawed healthcheck:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://localhost:8080/readyz | grep ready"]
~~~

Besides the fact that `curl` and `grep` might not be installed, the pipeline can return an exit code that fails to reflect `curl` errors. Use pipelines only when shell availability, installed tools, and exit-status handling are verified.

### 7.4. Overriding or disabling healthchecks requires justification

A Dockerfile can disable a base-image healthcheck via:

~~~dockerfile
HEALTHCHECK NONE
~~~

Compose supports disabling healthchecks depending on version capability:

~~~yaml
healthcheck:
  disable: true
~~~

Docker CLI also supports options to override/disable healthchecks at container runtime depending on version and flags. Use these only for temporary diagnostics or when application policy genuinely conflicts with an inherited probe; **never turn off healthchecks to hide production startup/readiness failures**.

### 7.5. Clean up the Compose lab

~~~bash
docker compose -p health-lab-compose down
~~~

Do not pass `down -v` when only cleaning up networks and containers, especially if a real Compose file has persistent named data volumes. This lab defines no data volumes, yet the operational habit matters.

## 8. Common healthcheck patterns and their limits

### 8.1. HTTP API with curl

If the runtime image **already includes curl**:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD curl -fsS --max-time 2 http://127.0.0.1:8080/readyz >/dev/null || exit 1
~~~

Here curl's `--max-time 2` is shorter than Docker's `--timeout=3s`; this helps `curl` exit with an error code before Engine has to kill a timed-out probe. Adding `--max-time` does not completely replace Engine's timeout if another error occurs or the shell hangs.

**Do not add curl just because you saw this pattern.** For minimal runtime images, use an internal check binary, an already-present Python/Node interpreter, or external endpoint checks instead of increasing image size, attack surface, and runtime package patching overhead.

### 8.2. PostgreSQL with pg_isready

Compatible PostgreSQL images provide `pg_isready`, a utility checking whether **the server is ready to accept connections** per PostgreSQL semantics. Compose example for a **configured** database service:

~~~yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: "SET_VIA_SECURE_CONFIGURATION"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 30s
~~~

This is a **syntax illustration**, not a production config: placeholder passwords must be **replaced with a proper secret mechanism**; never commit real passwords into version-controlled Compose files. Compose's `$${POSTGRES_USER}` escaping preserves the `$` sign so the container shell expands the environment variable rather than Compose substituting from the host beforehand.

`pg_isready` is not an application SQL transaction test and does not verify roles, schemas, migrations, or read/write permissions. If the application requires a separate migration step before serving requests, application readiness must still reflect actual serving capability.

For production databases, monitor replication lag, disk pressure, backups, locking, and role-specific query ability as well. Never make healthchecks write to customer tables or run heavy queries.

### 8.3. Node.js: use the existing interpreter instead of adding curl

If the image already runs Node.js and the app has a readiness endpoint, you can write a probe using standard Node. Example **separate file** `healthcheck.mjs`:

~~~javascript
const controller = new AbortController();
const deadline = setTimeout(() => controller.abort(), 1500);

try {
  const response = await fetch("http://127.0.0.1:3000/readyz", {
    signal: controller.signal
  });
  if (!response.ok) process.exitCode = 1;
} catch {
  process.exitCode = 1;
} finally {
  clearTimeout(deadline);
}
~~~

Once copied into the Dockerfile:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD ["node", "/app/healthcheck.mjs"]
~~~

This assumes a Node runtime supporting `fetch` and `AbortController`, with the app exposing `/readyz` on container port `3000`. Do not copy blindly into an image lacking Node or that endpoint. Using a separate file is easier to test than long `node -e` strings with multiple layers of escaping.

**Important:** if a Node application is experiencing CPU starvation, spawning another Node process for each probe also consumes resources. Measure actual overhead before choosing very short probe intervals.

### 8.4. Go static/scratch: use a binary probe

A `scratch` image has no `sh`, `curl`, or `wget`. A Go application can:

- Expose HTTP `/readyz` and use a **separate probe binary** built in the builder stage and `COPY --from` into runtime.
- Or support a `/server healthcheck` subcommand so the same binary performs a short loopback request and returns exit code `0`/`1`.
- Or rely on an orchestrator/monitoring system probing the endpoint externally, if suited to the environment and internal Docker HEALTHCHECK is unnecessary.

Example **illustrating only the command** for an application supporting that subcommand:

~~~dockerfile
FROM scratch AS runtime
COPY --from=build /out/server /server
USER 10001:10001
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD ["/server", "healthcheck"]
ENTRYPOINT ["/server"]
~~~

This snippet **is not a standalone Dockerfile**: the `build` stage and `healthcheck` subcommand logic must be implemented. Do not assume an arbitrary web binary understands `healthcheck`. Because healthcheck spawns a new process, the subcommand must actually connect to PID 1 rather than unconditionally printing `ok` and returning `0`.

### 8.5. For workers/batches: HTTP is not always appropriate

A worker pulling jobs from a queue may not serve HTTP. You can maintain an internal heartbeat or timestamp file updated **by the active processing loop**, then have the probe check heartbeat freshness. Distinguish:

- Worker idle with no jobs: **may still be healthy**, since an empty queue is normal.
- Worker legitimately running a 20-minute job: **not necessarily unhealthy** simply for not updating a job-completion marker.
- Worker event loop deadlocked: heartbeat stops advancing and should be flagged unhealthy.
- Queue temporarily lost: worker is alive and able to retry; depending on your readiness contract, it may not be ready for new work.

Heartbeats may need monotonic clocks, sensible update intervals, and cleanup/reset on process restart. **Do not merely check if a file exists**: a stale heartbeat left over from a prior process can falsely report a logically dead worker as healthy.

If the program is a **job that runs to completion and exits**, using exit codes, job status, and scheduler logging is usually better than turning a short job into a daemon just for `HEALTHCHECK`.

## 9. Common mistakes

| Mistake | Why it is harmful | How to fix |
| --- | --- | --- |
| Using `pgrep` for PID without checking serving capability | Process exists yet fails to handle requests | Verify real API/worker heartbeat |
| Checking TCP port when app is not ready | Socket opens before dependency init finishes | Use a readiness endpoint reflecting required state |
| Probing an external Internet URL every 5s | External network blips mark all replicas unhealthy | Check local readiness; monitor third parties separately |
| Using `curl` in `scratch` | Executable missing, every probe fails | Use an existing executable or dedicated probe binary |
| Using `CMD-SHELL` when image lacks a shell | Docker cannot run shell expressions | Switch to exec form |
| Health script prints `failure` yet exits 0 | Engine falsely marks healthy | Enforce accurate return codes per contract |
| Endpoint returns 200 even when not ready | False positive | Return 503 or another non-success status when unready |
| Health endpoint creates data or runs heavy queries | Probe causes side effects/overload | Keep probes lightweight and idempotent |
| `--timeout` too short | False negatives under mild resource pressure | Measure valid probe latency and add headroom |
| `--start-period` too long | Real startup failures stay masked for long periods | Base on measured startup with an upper bound |
| `--retries=1` with flaky dependencies | Flapping and noisy alerts | Add hysteresis via retries/interval and app retries |
| Assuming `unhealthy` auto-restarts | No recovery happens as expected | Design dedicated monitoring/recovery/orchestration |
| Assuming Compose `depends_on` maintains readiness forever | Dependencies can still fail after startup | Client-side retries, observability, and traffic management |
| Logging tokens/cookies in Health.Log | Secrets exposed via inspect/API | Keep secrets out of commands/URLs/output |
| Healthcheck calls localhost only while app binds loopback | Container healthy yet unreachable externally | Smoke-test from real networks/clients |
| Changing image without checking inherited healthcheck | Old probe hits wrong port/path | Inspect Config.Healthcheck and override intentionally |
| Using readiness as liveness to restart on dependency outage | Can trigger fleet-wide restart loops | Separate probe goals and action policies |

### 9.1. You cannot explain root cause from `docker ps` alone

Example:

~~~text
health-lab   Up 2 minutes (unhealthy)
~~~

This output does not tell you **why** the probe failed. Next steps:

~~~bash
docker inspect --format '{{json .State.Health}}' health-lab
docker logs --timestamps --tail 100 health-lab
docker inspect --format '{{json .Config.Healthcheck}}' health-lab
~~~

`ExitCode=127` in many cases suggests the probe executable or shell is missing; if HTTP probes report refused, check listeners and ports; if HTTP 503, inspect readiness state. Always read **specific logs and configurations** rather than guessing from numbers.

### 9.2. Flapping: continuous `healthy ↔ unhealthy` oscillation

A service oscillating between healthy and unhealthy may be caused by:

1. Overly tight probe: `timeout` shorter than normal latency.
2. Flaky dependency even while the app can still serve most features.
3. CPU throttling, memory pressure, or GC pauses delaying the probe.
4. Healthcheck requests competing for connection pools with business traffic.
5. One probe passing early inside `start-period`, followed by failures.
6. A reverse proxy or DNS/path probe hitting an unstable endpoint.

Diagnose via `Health.Log` timestamps, response times, and app logs; also check `docker stats`, OOMs, CPU/RAM limits, and telemetry. **Do not "fix" by setting an infinite timeout**; instead tune appropriately after identifying the error type and the cost of false positives/false negatives.

## 10. Diagnostic workflow when a healthcheck fails

~~~mermaid
flowchart TD
    A["docker ps: unhealthy"] --> B["docker inspect: .Config.Healthcheck + .State.Health"]
    B --> C{"Can the command execute?"}
    C -->|No| D["Missing executable/shell, wrong path/permissions/quoting"]
    C -->|Yes| E{"Can probe connect to app?"}
    E -->|No| F["Wrong port, bind address, not listening, process crash"]
    E -->|Yes| G{"Does response match contract?"}
    G -->|No| H["503/not ready, wrong body, dependency, auth/TLS"]
    G -->|Yes| I["Check timeout, latency, resource contention"]
    D --> J["Fix Dockerfile/probe"]
    F --> J
    H --> K["Fix readiness condition or app bug"]
    I --> L["Measure and tune timings/thresholds"]
~~~

### 10.1. Verify the probe command exists inside the container

Read `Config.Healthcheck` of the image/container, then check:

- Does exec form use the **right path and executable name**?
- Does the runtime image contain interpreters like `python` or `node`?
- If shell form, is `/bin/sh` or an equivalent shell present?
- Do scripts have read/execute permissions and compatible line endings?
- Did `WORKDIR` or `USER` alter relative paths or file permissions?
- Was an **environment variable** expanded incorrectly between Dockerfile and Compose?

A healthcheck that cannot execute usually indicates a **probe** mistake rather than a broken application. Still, do not disable the healthcheck outright; fix the script/command to restore proper visibility.

### 10.2. Separate network issues from readiness issues

If the probe targets `127.0.0.1:8080`:

| Result | Issue layer to inspect |
| --- | --- |
| `Connection refused` | App not listening, wrong port, or wrong bind interface |
| TCP connect timeout | Abnormal network namespace/proxy/routing or resource exhaustion |
| HTTP `404` | `/readyz` route unimplemented or reverse proxy misrouted |
| HTTP `503` | Endpoint working and application explicitly reporting **not ready** |
| HTTP `200` with unexpected body | Probe/app mismatch, changed contract |
| TLS certificate error | Misconfigured HTTPS URL/SNI/CA trust |
| Program exits 0 despite HTTP failure | Exit-status bug in probe |
| Probe killed by timeout | Command hung, high latency, or resource starvation |

With **loopback endpoints**, no host port publishing is required for the healthcheck to work. To test host networking, run **supplementary** checks from the host/client. Never replace `127.0.0.1` in the check command with a public host domain without good reason, as that introduces unnecessary proxy/network dependencies.

### 10.3. Observe container resources and limits

~~~bash
docker stats --no-stream
docker inspect --format '{{.State.Status}} {{.State.OOMKilled}} {{.State.ExitCode}}' health-lab
docker inspect --format '{{json .State.Health.Log}}' health-lab
~~~

If the container was OOM-killed and exited, that is a PID 1 lifecycle failure; if `running` yet probes time out due to CPU contention, that is a probe timing/execution issue. Both can accompany resource pressure, yet their fixes differ.

Measure **actual endpoint latency** and review logs/metrics before blindly raising memory/CPU or loosening deadlines. For databases, check disk I/O and connection saturation; for JVM/Node, inspect GC/event loops; for Python, inspect thread/process pools and blocked dependencies.

### 10.4. Review configuration change history

If an entire fleet turns unhealthy after a new image release, check:

- Did the Dockerfile or base image alter an **inherited HEALTHCHECK**?
- Did the endpoint change from `/health` to `/readyz`, or change ports?
- Did the runtime image drop `curl`/`sh` while the probe still calls it?
- Did switching to non-root prevent the script from reading a file/path?
- Were timeout/retries/start-period tightened too aggressively?
- Is Compose overriding the healthcheck with an outdated definition?
- Did an unfinished dependency migration push startup beyond the configured window?

This is why you must test the **final image** before publishing, not just run unit tests in a builder stage.

## 11. Testing and rolling out healthchecks in CI/CD

A check is only trustworthy if it has been **tested under both passing and failing conditions**. Example:

~~~mermaid
flowchart TD
    A["Build runtime image"] --> B["Run container"]
    B --> C["Probe starting: not ready yet"]
    C --> D["Probe healthy after init"]
    D --> E["Simulate dependency/unready"]
    E --> F["Probe unhealthy while PID stays running"]
    F --> G["Restore dependency"]
    G --> H["Probe returns to healthy"]
    H --> I["Smoke test from real client/network"]
~~~

In the Python lab, these steps can be observed via `/healthz`, `/readyz`, and `/tmp/health-lab-unready`. In production pipelines, **never** create/remove flag files ad hoc; use controlled test fixtures/environments to simulate unavailable backends or read-only modes.

### 11.1. Verify three minimum scenarios

| Scenario | Expected outcome | Why it matters |
| --- | --- | --- |
| Startup incomplete | `starting`/HTTP 503, then healthy | Avoids sending traffic to unready instances |
| Essential component temporarily broken | Unhealthy after failure threshold while PID 1 can stay alive | Prevents confusing dependency outages with process exits |
| Dependency recovers | Returns to healthy after passing probe | Proves the app can self-recover |

Add tests for wrong port, wrong URL, missing executable, CPU limits, multiple replicas, and network segmentation. Confirm the health endpoint exposes no secrets in responses or `Health.Log`.

### 11.2. Avoid overly broad checks that cause cascading failures

Suppose 20 replicas all query a database on every probe:

~~~text
Each replica: 1 probe every 2 seconds
20 replicas: 10 probes/second, excluding business traffic
~~~

If probes open new connections, execute heavy queries, and time out after 5 seconds, they consume extra resources right when the database slows down. One shared dependency can turn **all replicas** unhealthy simultaneously, leaving the load balancer with zero ready endpoints.

Alternative designs:

- Inspect **existing** connection pool state instead of opening new connections unnecessarily.
- Cache dependency check results for a short TTL, separating fast probes from periodic deep checks.
- Support degraded mode when core capabilities can still serve.
- Measure fleet-wide probe cost, especially as replica counts scale.
- Define behavior when **zero ready instances remain** to avoid uncontrolled restart/cascade loops.

### 11.3. Readiness is not the sole gate for publishing an image

An image reporting healthy can still:

- Contain vulnerable dependencies, secrets baked into layers, or weak TLS settings.
- Lack permissions on business endpoints because healthchecks require no auth.
- Fail on another architecture (`amd64` vs `arm64`) despite succeeding in multi-platform builds.
- Fail when traffic traverses a reverse proxy/Compose network/firewall instead of loopback.
- Corrupt data during migrations even while `/readyz` returns 200.

Therefore combine healthchecks with unit/integration tests, security scanning, build artifact verification, TLS/auth tests, resource profiling, and policy-driven rollout/rollback. It is an **operational signal**, not an all-encompassing quality or security certificate.

### 11.4. Healthcheck modifications and compatibility

When editing a Dockerfile:

1. Confirm the runtime still contains the executable/shell needed by the probe.
2. Confirm endpoint path/port did not change unintentionally.
3. Compare `Config.Healthcheck` between old and new images via `docker image inspect`.
4. Run smoke tests and unready simulations on the **final image**, including under non-root runtime.
5. With Compose, run `docker compose config` to inspect the merged/interpolated `healthcheck` and `depends_on`.
6. Retain sufficient logs/metrics to detect delayed healthy transitions or health flapping.
7. Open traffic only when both readiness criteria and appropriate security checks pass.

Never change a service port or publish extra host ports merely so an in-container healthcheck can reach localhost.

## 12. Practice questions and completion criteria

### Exercise A — Design meaningful endpoints

An order-processing API must load schemas and connect to a database before accepting orders, yet can return HTTP `200` on `/healthz` throughout startup.

1. Define specifically when `/readyz` returns 200 and when it returns 503.
2. Explain why having port `8080` open is not enough proof that the app can take orders.
3. For a non-essential analytics service, should `/readyz` fail when analytics stops? State the conditions.
4. Describe how to avoid running heavy queries every 5 seconds.
5. Name two types of sensitive data that must never be returned from health endpoints.

### Exercise B — Test HEALTHCHECK exit codes accurately

1. Create `app.py`, `healthcheck.py`, and `Dockerfile` as in Section 6.
2. Build `health-lab:1` and run a container publishing `127.0.0.1:18098` on the host.
3. Call `/healthz` and `/readyz` right away; record the differences.
4. Use `docker inspect` to read `Health.Status`, `FailingStreak`, and probe logs.
5. Create `/tmp/health-lab-unready`; confirm the process stays running while `/readyz` returns 503.
6. Remove the flag file; confirm the instance returns to healthy without recreating the container.

**Question:** Does manually running `docker exec health-lab python /app/healthcheck.py` immediately update Docker Engine's `FailingStreak`? Why or why not?

### Exercise C — Fix a broken Dockerfile

Given Dockerfile:

~~~dockerfile
FROM python:3.13-alpine
COPY app.py /app.py
HEALTHCHECK --interval=1s --timeout=100ms --retries=1 CMD curl http://127.0.0.1:8080/
CMD ["python", "/app.py"]
~~~

Identify at least five risks: is `curl` guaranteed to exist in the image, does `/` measure readiness or just return HTML, is a 100ms timeout too short, does a 1s interval create unnecessary load, and should a single failure immediately mark it unhealthy? Propose a configuration with a probe script that returns clear exit codes and a reasonable `start-period`.

### Exercise D — Compose `service_healthy` dependency

1. Run the `api`/`client` Compose example from Section 7 after cleaning up standalone containers occupying the host port.
2. Observe startup order and logs; confirm `client` calls `http://api:8080/hello` using **service name** and container port.
3. Explain why `depends_on: condition: service_healthy` does not force Compose to restart `client` if `api` later becomes unhealthy.
4. Describe a client retry/backoff strategy and how to avoid restart storms.
5. Contrast selecting ready services with restart policies triggered when PID 1 actually exits.

### Exercise E — Diagnose three incidents

| Scenario | Analysis to present |
| --- | --- |
| Container `running (unhealthy)`, probe reports `curl: not found` | Why the fault lies in the probe executable rather than proving the app is dead |
| `/healthz` returns 200 yet `/readyz` returns 503 during DB maintenance | Should PID 1 be restarted immediately? How do liveness and readiness differ? |
| Container healthy on localhost yet bridge client gets `Connection refused` | Could the app be binding `127.0.0.1` inside the container? Which network must be tested? |

For each case, list the `docker inspect`/`docker logs` commands and an appropriate network/HTTP test. Avoid fixing by disabling healthchecks or opening ports to the Internet.

### Exercise F — Security and scalability

Suppose 100 replicas query the database with a large query every 2 seconds. Propose how to:

- Reduce probe load and connection overhead.
- Separate essential from non-essential dependencies.
- Prevent a global outage from draining every ready endpoint simultaneously.
- Prevent healthcheck output from containing tokens/DSNs/passwords.
- Measure CPU/RAM impact and test readiness across the actual deployment access path.

### Completion criteria

You meet the objective when you can explain why `running` differs from `healthy`, design a readiness endpoint reflecting actual functionality, write a `HEALTHCHECK` with accurate exit codes and parameters, read `Health.Log`, reproduce and recover from `unhealthy`, understand the limits of `depends_on`/restart policies, and avoid turning healthchecks into heavy operations or data-leak vectors.

## 13. Pre-release HEALTHCHECK review checklist

| Question | Required answer before use |
| --- | --- |
| What does healthy mean? | Clear readiness/liveness contract tied to usage |
| Where does the probe run? | Inside container or external monitor; right network/port |
| Which executable does the probe use? | Verified present in the **runtime image**? |
| Does the probe have side effects? | No business actions, data mutations, or heavy load |
| Are exit codes accurate? | 0 pass, 1 fail; no silently swallowed errors |
| Is the timeout reasonable? | Probe finishes quickly even when failing, clear bounds |
| Does startup have a grace window? | `start-period` tuned and early-pass behavior understood |
| Do retries provide hysteresis? | Avoids flapping without masking failures too long |
| Any secret leakage? | None in commands, URLs, HTTP bodies, or stdout/stderr |
| PID 1 exit vs unhealthy? | Recovery/restart actions designed separately |
| Using Compose `service_healthy`? | Startup gating only; clients still implement retries |
| Tested unhealthy → healthy? | Simulated failure and recovery tests executed |
| Measured load? | CPU, memory, connection pools, log volume under load |
| Tested real network path? | Smoke tests outside loopback when published |

**Conclusion:** HEALTHCHECK is not a "token ping command." It is an **executable operational contract**: defining what the application can serve, checking just enough at low cost, signaling via exit codes, and providing diagnostic evidence on failure. Combined properly with Dockerfiles, BuildKit, Docker Engine, Compose, resource controls, and observability, healthchecks reduce startup errors and support rollouts—without replacing retry design, security, backups, or container lifecycle management.

### References

- [Dockerfile reference: HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [Docker: Container healthchecks](https://docs.docker.com/engine/containers/run/#healthchecks)
- [Docker Compose file: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Compose file: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose: Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker CLI: docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
