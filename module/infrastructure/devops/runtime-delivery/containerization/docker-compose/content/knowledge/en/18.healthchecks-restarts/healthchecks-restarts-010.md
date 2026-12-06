# Designing checks that avoid heavy load or leaking sensitive information

## Goal and context

In the **Health and Restarts** chapter of the **DEVOPS_DOCKER_COMPOSE** module, healthchecks let Docker Engine record container status and let Docker Compose coordinate dependent services. In a stack with an API, Redis, workers, networks, volumes, and environment variables, the check must answer the right question: *is the service capable of performing its required role?*

A poorly designed healthcheck can cause two counterproductive problems:

1. **Self-inflicted load:** querying huge tables every few seconds, calling external APIs, or performing logins slows down the system even with zero user traffic.
2. **Data leaks:** placing passwords/tokens in check commands, URLs, output, or logs allows anyone with config/container visibility to see secret values.

Therefore, the goal is not "probe as deeply and frequently as possible," but rather **sufficient signal, minimal cost, meaningful failures, and zero exposure of sensitive information**.

After this lesson, you will be able to:

- Distinguish container `running` state, `starting/healthy/unhealthy` status, **liveness**, and **readiness**.
- Design endpoints/probes that are **lightweight, time-bounded, and side-effect-free**.
- Configure `test`, `interval`, `timeout`, `retries`, `start_period`, and recognize `start_interval`.
- Estimate call frequency across multiple replicas to avoid overloading databases or external systems.
- Know why Docker Engine's `restart:` **does not auto-restart a container solely for an unhealthy status**.
- Avoid putting credentials into check commands, process arguments, URLs, logs, or `docker inspect` output.
- Practice with a **Python API + Redis + observer** stack: read health status, trigger intentional faults, check readiness, and observe restarts.
- Build a healthcheck testing checklist and diagnose common failures.

## 1. What does a healthcheck actually check?

Docker Engine reports the following health states for a container with a healthcheck:

| State | Meaning |
| --- | --- |
| `starting` | In the startup/waiting window for initial checks; not yet determined healthy |
| `healthy` | Recent checks passed per healthcheck rules |
| `unhealthy` | Recorded enough consecutive failures after the required startup phase |
| No health status | Image/service has no active healthcheck; **not equivalent** to healthy |

A container can be **`running` and `unhealthy` simultaneously**. The main process remains alive, while the check fails.

~~~mermaid
flowchart TD
    C["Container running"] --> P["Docker Engine runs healthcheck periodically"]
    P -->|Exit code 0| H["healthy"]
    P -->|"Consecutive failures reach retries"| U["unhealthy"]
    H --> P
    U --> P
    U -.-> N["Does not auto-restart by default<br/>merely from unhealthy"]
~~~

Each execution of `healthcheck.test` runs **inside the container environment**. Docker evaluates the command's **exit code**: `0` is success, `1` is failure; code `2` is reserved and should not be used as a normal probe outcome.

**A healthcheck is not a comprehensive security or quality check.** A healthy status does not prove data is uncorrupted, the API has no vulnerabilities, secrets are managed safely, or all business flows succeed.

### Liveness and readiness: two different questions

- **Liveness:** is the process/service still capable of running, or is it wedged/unrecoverably broken? Usually needs a fast, local, stable measurement.
- **Readiness:** at this moment, does the service meet the conditions to **serve traffic**? May depend on Redis/database, schema, resources, or warm-up.

Docker Compose uses **one `healthcheck` definition per service**, rather than two standard `livenessProbe` and `readinessProbe` fields like some other orchestrators.

You can still design **two application endpoints**:

~~~text
GET /healthz  -> "I am still running" (local, lightweight check)
GET /readyz   -> "I can serve requests" (may check required dependencies)
~~~

Then pick the right endpoint for Docker's healthcheck and for external coordinators. If another service depends on `api` via `depends_on: condition: service_healthy`, it waits for the **healthcheck actually declared**, rather than automatically knowing about a separate `/readyz` endpoint.

## 2. Designing lightweight probes: signal greater than cost

### 2.1. Prefer local, constant-cost checks

Example Python API endpoint:

~~~python
def healthz():
    # Do not query the database, do not load user lists.
    return 200, "ok"
~~~

A good probe should be:

1. **Fast:** normally finishes well within `timeout`.
2. **Lightweight:** minimal CPU, RAM, I/O, no large data scans.
3. **Free of business writes:** never create users, enqueue jobs, run migrations, or mutate the database.
4. **Time-bounded:** never wait indefinitely when networks/dependencies fail.
5. **Simple and deterministic:** `0` on pass, non-`0` on failure; no dependence on long log strings.
6. **Free of privileged credentials:** where possible, use an internal endpoint returning minimal status.
7. **Free of sensitive data:** return only `ok` or `unavailable`, without attaching config, stack traces, or tokens.

Probes used for readiness may need a critical dependency check, yet **keep scope tight**: for instance, Redis `PING` or database `SELECT 1` with a short timeout and proper pooling/connection handling, rather than heavy business queries.

### 2.2. Checks that do NOT belong in frequent healthchecks

| Problematic probe | Why is it dangerous? | Better approach |
| --- | --- | --- |
| `SELECT COUNT(*) FROM huge_table` | Scans large datasets, spiking I/O/CPU | Check connection or an ultra-light query with timeout |
| Calling third-party APIs every 2s | Introduces external coupling, costs/rate limits, false unhealthy | Check locally; monitor external integrations at a separate cadence |
| Hitting `/login` with real user/password | Creates sessions, floods audit logs, risks leaking credentials | Internal health endpoint requiring no privileged login |
| Running migrations or test `INSERT`s | Side effects, locks, data bloat | Keep probes read-only and non-mutating |
| Running backups or database dumps | Heavy I/O, slows system, risks leaking data | Schedule backups via separate controlled workflows |
| Checking every dependency of every service on each probe | One fault triggers cascading `unhealthy`, multiplies load on shared DB | Separate liveness/readiness; check dependencies selectively |
| Spawning heavy processes/new JVMs every few seconds | CPU/RAM spikes impacting main application | Query an endpoint inside the running process or use a tiny CLI tool |

**Practical balance:** `/healthz` too shallow can report healthy when the API cannot serve requests; `/readyz` too deep can mark an entire stack unhealthy over a brief glitch in a non-essential service. Document clearly what each endpoint decides and who consumes it.

## 3. Configuring check cadence and timeouts

Compose example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import sys
          import urllib.request
          try:
              with urllib.request.urlopen(
                  "http://127.0.0.1:8000/healthz", timeout=1
              ) as response:
                  sys.exit(0 if response.status == 200 else 1)
          except Exception:
              sys.exit(1)
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 20s
~~~

Explanation:

| Field | Practical meaning | Risk when misconfigured |
| --- | --- | --- |
| `test` | Command run **inside container** to evaluate health | Wrong command, missing binary, wrong endpoint, or secret leak |
| `interval` | Rest period between probe runs per Engine mechanics | Too short causes overload; too long slows fault detection |
| `timeout` | Max time limit for one probe run | Too short causes false negatives; too long delays detection and holds resources |
| `retries` | Consecutive failures required to mark unhealthy | Too small is sensitive to spikes; too large hides faults too long |
| `start_period` | Grace period for failures during app initialization | Too short causes normal startups to be flagged as errors |
| `start_interval` | Check cadence during startup on supporting Compose/Engine versions | Rejected on older versions; too frequent still adds load |

**Key detail about `start_period`:** failures during grace do not count as normal startup failures, **yet once a healthcheck succeeds inside this window, later failures can be counted**. Thus `start_period` is not simply "suppress all alerts for N seconds" regardless of outcome.

`start_interval` is supported in newer Docker Compose/Engine versions. Before using it, check actual versions with `docker compose version`, `docker version`, and matching docs; never assume older Docker Engines recognize the field.

### Frequency scales with replica count

Every container/replica executes its own healthcheck. With `N` replicas, an interval of `I` seconds, and a fast probe, estimated runs per minute are:

[
P \approx N \times \frac{60}{I}
]

For example, **30 replicas** with a **2-second** interval: roughly **900 probes/minute**. If each probe queries the database, it generates nearly 900 extra queries per minute solely for health checking.

With **30 replicas** and a **15-second** interval: roughly **120 probes/minute**. Even then, a heavy check can still cause harm at this rate.

These numbers are **estimates**; probe execution duration, container startup, and Docker scheduling affect real rates. When measuring load, track call counts, latency, CPU, I/O, and timeout rates.

### Do not use one rigid interval for every service

- HTTP APIs can usually use fast local probes at a moderate interval.
- Databases must balance failure detection against query load.
- Long-running job workers may need a process heartbeat rather than an HTTP probe.
- One-off jobs that **succeed and exit** do not fit a continuously healthy daemon model; consider `service_completed_successfully` for startup dependencies.

Start with an acceptable load budget, observe the real environment, and tune; do not pick aggressive frequencies just to watch status flip within two seconds.

## 4. `CMD`, `CMD-SHELL`, and exit codes

### 4.1. `CMD`: run command directly

~~~yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
~~~

This is the common way to check Redis when the image includes `redis-cli`. Docker needs the tool **inside the container**, not only on the host.

For a Python API:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import socket; s=socket.create_connection(('127.0.0.1',8000),1); s.close()"
~~~

This TCP check is very lightweight, yet only proves port 8000 **accepts connections**, not that app endpoints handle business logic properly. For readiness, check HTTP status or a slightly stronger signal.

### 4.2. `CMD-SHELL`: allow shell syntax

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/healthz || exit 1"]
~~~

Shell expressions easily support `||`, pipelines, and runtime variables, yet:

- The image must include a shell and `wget`; many minimal images lack them.
- `sh -c` adds a shell layer and can introduce quoting/escaping bugs.
- Using `$` in `compose.yaml` allows Compose to **interpolate first**. Passing dollar signs to runtime requires `$$`; never use that as a way to inject secrets into command strings.
- **Never run `curl -v` or `wget -S` against endpoints with sensitive headers**, as error/debug output can leak headers and URLs.

For resource-constrained probes, direct `CMD` is usually more predictable. Pick a form matching tools already present, rather than installing heavy client suites solely for health checks.

### 4.3. Avoid accidentally treating HTTP 500 as success

A check testing only TCP connection success returns exit `0` even when the API responds with HTTP 503. With `curl`, the `--fail` flag (or checking status code explicitly) ensures HTTP 4xx/5xx returns failure.

With Python `urllib.request.urlopen`, HTTP 4xx/5xx raises `HTTPError`. The snippet in section 3 catches exceptions and returns `exit 1` without printing stack traces, keeping health logs small and avoiding leaking URLs/headers.

**Never write probes like `some-command || true`**, which turns every error into exit 0 and falsely reports the container healthy.

## 5. Avoiding secret leaks in healthcheck commands and results

### 5.1. Never hard-code tokens/passwords in `healthcheck.test`

**DO NOT USE** example:

~~~yaml
services:
  api:
    image: example/api:dev
    healthcheck:
      test:
        - CMD-SHELL
        - 'curl -v -H "Authorization: Bearer DEMO_SECRET_VALUE" http://127.0.0.1:8000/admin'
~~~

`DEMO_SECRET_VALUE` is just an illustrative string, not a real credential. In real apps, this pattern exposes tokens in:

- `compose.yaml`, Git history, or CI artifacts.
- `docker compose config` output and container config shown by `docker inspect`.
- Process arguments while the check command runs.
- Healthcheck output, logs, or debug output if the client prints headers/URLs.
- Configuration snapshots stored by collection/monitoring tools.

**Preferred solution:** expose an internal endpoint such as `/healthz` returning a minimal `ok`, requiring no app token and exposing no data. Restrict access via proper network/ingress controls rather than making a health endpoint a public internal-info API.

### 5.2. Environment variables do not automatically make commands safe

Replacing a hard-coded token with `$API_TOKEN` keeps the token out of YAML, yet **does not eliminate the risk**:

- If Compose interpolates the token early, the real value still lands in effective config.
- If the shell expands the variable at runtime, tools taking tokens via CLI arguments remain visible in process lists/monitoring to privileged observers.
- If the command prints errors or debug info, the token can still land in health logs.

Use Compose `secrets` to mount file-based credentials for **operations that genuinely need secrets**. For frequent healthchecks, it is best to design them **without needing privileged secrets**; avoid making `/run/secrets` something a periodic probe reads unless strictly necessary.

### 5.3. Keep responses and logs strictly minimal

Good endpoint:

~~~text
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

Problematic endpoint:

~~~json
{
  "database_url": "postgres://app:password@db:5432/prod",
  "api_token": "real-token",
  "internal_hostname": "sensitive.internal.example",
  "last_user_email": "user@example.com",
  "stack_trace": "..."
}
~~~

This illustrates **what NOT to return**, not real configs or credentials.

Watch out for an often-overlooked leak vector: Docker Engine saves **output from recent healthchecks** in container metadata, readable via `docker inspect`. If a probe prints a secret to stdout/stderr, it lingers in healthcheck history even if the main app never logs it.

For an unready endpoint, HTTP 503 with `unavailable` or exit code 1 suffices. Detailed causes belong in a dedicated logging/monitoring system with **sensitive data scrubbed** and access-controlled.

### 5.4. Health endpoints are not administrative backdoors

Never use a healthcheck to:

- Automatically reset passwords/databases.
- Flush system-wide caches on unhealthy.
- Purge queues or delete data to "clean up" state.
- Call dangerous admin endpoints with production credentials.
- Restart other services via a mounted Docker socket.

A probe must strictly **observe** and report results. Recovery logic belongs in controlled orchestration/application channels; a repeating health command should never hold destructive data permissions.

## 6. `depends_on`, `restart:`, and the limits of unhealthy

Suppose:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      cache:
        condition: service_healthy
    restart: unless-stopped

  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 15s
      timeout: 3s
      retries: 3
~~~

Distinguish three mechanisms:

| Mechanism | Effect | What it **does NOT guarantee** |
| --- | --- | --- |
| `healthcheck` | Docker Engine records `starting/healthy/unhealthy` from probes | Does not fix bugs or restart apps |
| `depends_on.condition: service_healthy` | When Compose starts the dependent, waits for dependency to become healthy | Does not continuously watch to stop/restart dependents when health changes |
| `restart: unless-stopped` | Docker Engine can restart container when process exits per policy | **Does not restart merely because healthcheck is unhealthy** |
| `depends_on.<service>.restart: true` | Compose can restart dependent after explicit Compose dependency update/restart | Does not fire on arbitrary runtime crashes/restarts |

If the API process keeps running while its healthcheck reports unhealthy, investigate the real cause: blocked threads, resource exhaustion, dependency outage, or broken probe. Do not expect `restart: always` to heal every unhealthy condition.

**Note on `start_period`:** this is a startup grace period for counting failures, not a mechanism letting a system remain unhealthy for minutes after already turning healthy.

## 7. Lab: lightweight, secret-free probes distinguishing healthy from ready

The lab creates three services:

- **`cache`**: Redis with a named volume and `PING` healthcheck.
- **`api`**: Python HTTP server exposing `/healthz` (lightweight, local), `/readyz` (calls Redis `PING` with short timeout), `/stats-demo` (non-sensitive probe counter), and `/work` (simulates business request). The API's Docker healthcheck only targets `/healthz` and sets `restart: unless-stopped`.
- **`observer`**: Python sleep container depending on API `service_healthy`; illustrates that health conditions apply at startup rather than acting as continuous watchers.
- All three share the Compose-managed default Docker network; Redis publishes no host ports.

**Requirements:** Docker Engine/Desktop, Docker Compose, and ability to pull `python:3.12-alpine` and `redis:7-alpine`. Host TCP port `18182` needs to be free. This is strictly a lab using no real credentials or data.

### Step 1: Create `compose.yaml`

~~~yaml
name: safe-health-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 10s

  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import socket
        import time
        from pathlib import Path
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        counters = {"health": 0, "ready": 0, "work": 0}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                # Lab: do not print request headers, tokens, or URLs.
                pass

            def reply(self, status, body):
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/healthz":
                    counters["health"] += 1
                    status = (
                        503 if Path("/tmp/force-unhealthy").exists()
                        else 200
                    )
                    self.reply(
                        status,
                        "unavailable\n" if status != 200 else "ok\n"
                    )
                    return

                if self.path == "/readyz":
                    counters["ready"] += 1
                    try:
                        with socket.create_connection(
                            ("cache", 6379), timeout=0.5
                        ) as conn:
                            conn.sendall(b"PING\r\n")
                            ready = conn.recv(32).startswith(b"+PONG")
                    except OSError:
                        ready = False
                    self.reply(
                        200 if ready else 503,
                        "ready\n" if ready else "unavailable\n"
                    )
                    return

                if self.path == "/stats-demo":
                    self.reply(
                        200,
                        "health_calls=" + str(counters["health"]) +
                        " ready_calls=" + str(counters["ready"]) +
                        " work_calls=" + str(counters["work"]) + "\n"
                    )
                    return

                if self.path == "/work":
                    counters["work"] += 1
                    time.sleep(0.3)
                    self.reply(200, "work-done\n")
                    return

                self.reply(404, "not-found\n")

        print("api listening on 8000", flush=True)
        ThreadingHTTPServer(
            ("0.0.0.0", 8000), Handler
        ).serve_forever()
    ports:
      - "127.0.0.1:18182:8000"
    depends_on:
      cache:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import sys
          import urllib.request
          try:
              with urllib.request.urlopen(
                  "http://127.0.0.1:8000/healthz", timeout=1
              ) as response:
                  sys.exit(0 if response.status == 200 else 1)
          except Exception:
              sys.exit(1)
      interval: 15s
      timeout: 3s
      retries: 2
      start_period: 10s

  observer:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("observer started", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy

volumes:
  redis_data:
~~~

**Why is the lab designed this way?**

- The API's Docker healthcheck only calls the **in-container loopback** endpoint, never via host port or Internet.
- `/healthz` reads no secrets, never calls Redis, and returns only `ok` or `unavailable`.
- `/readyz` checks the real dependency with a `0.5`-second timeout, yet is **not** called periodically by the Engine healthcheck, avoiding extra Redis queries on every API probe.
- `/stats-demo` returns only demo counters, no configuration or user info. Production systems would not necessarily expose such an endpoint.
- `/work` simulates heavier handling via `sleep(0.3)` without mutating data.
- `ThreadingHTTPServer` lets multiple requests be served concurrently in the lab; this server is for learning only, not production HTTP serving.
- `restart: unless-stopped` is included to prove an **unhealthy** result does not auto-restart the Python process.

### Step 2: Validate config and start stack

~~~bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=20 api observer
~~~

Expected result after startup completes:

- Redis reaches healthy once `redis-cli ping` succeeds.
- API starts after Redis is healthy.
- API healthcheck reaches healthy because `/healthz` returns 200.
- Observer starts after API is healthy.

`docker compose config` only checks the model, not actual probe quality. Inspect `ps`, logs, exit codes, and HTTP behavior to verify runtime results.

### Step 3: Verify three endpoints exposing no secrets

On the **Docker host**:

~~~bash
curl -i http://127.0.0.1:18182/healthz
curl -i http://127.0.0.1:18182/readyz
curl -i http://127.0.0.1:18182/stats-demo
curl -i http://127.0.0.1:18182/work
~~~

Normally:

- `/healthz`: HTTP 200, `ok`.
- `/readyz`: HTTP 200, `ready` while Redis is healthy.
- `/stats-demo`: counters such as `health_calls=3 ready_calls=1 work_calls=0`; exact numbers vary with timing.
- `/work`: HTTP 200, `work-done`, intentionally slower than `/healthz`.

No tokens, passwords, or connection strings are required for the lab's healthchecks.

**Remote Docker Engine note:** `127.0.0.1` in these `curl` commands is the host loopback where ports are published, not necessarily reachable from your laptop if your Docker context points to a remote Engine.

### Step 4: Observe health status and history

~~~bash
docker compose ps -a
docker compose ps -q api
~~~

Note `api`'s container ID, then substitute for the placeholder:

~~~bash
docker inspect --format '{{.State.Health.Status}}' <API_CONTAINER_ID>
docker inspect --format '{{json .State.Health.Log}}' <API_CONTAINER_ID>
~~~

In this lab, health logs **contain no sensitive data** because the Python snippet returns an exit code without printing bodies/headers or tracebacks. On real stacks, **never post raw `docker inspect` output to public issues/logs** without auditing env vars, commands, URLs, and health logs.

After a brief wait, call again:

~~~bash
curl -s http://127.0.0.1:18182/stats-demo
~~~

`health_calls` increases with each Docker Engine probe of `/healthz`. Manual calls to `/healthz` add to the counter as well; this tracks request count, not full CPU/I/O cost.

### Step 5: Intentionally fail healthcheck without stopping the process

Create a **lab-only failure flag** inside the API container's writable layer:

~~~bash
docker compose exec api python -c "from pathlib import Path; Path('/tmp/force-unhealthy').touch()"
~~~

From the host, the endpoint now returns 503:

~~~bash
curl -i http://127.0.0.1:18182/healthz
docker compose ps
~~~

Once Docker Engine observes `retries: 2` consecutive failures, the API's status flips to **`unhealthy`**.

Yet observe:

- The Python HTTP server is still running.
- `curl` still connects and receives HTTP 503.
- `restart: unless-stopped` **does not auto-restart the container solely for unhealthy**.
- `observer`, which started after the API's initial healthy state, **does not automatically stop** merely because the API's health changed post-startup.

Recover:

~~~bash
docker compose exec api python -c "from pathlib import Path; Path('/tmp/force-unhealthy').unlink(missing_ok=True)"
docker compose ps
~~~

Docker Engine probes again on the next cycle; after passing, the API returns to `healthy`. No need to delete containers or volumes just to test a health state.

### Step 6: Stop Redis and distinguish liveness from readiness

Once the API is healthy again, run:

~~~bash
docker compose stop cache
curl -i http://127.0.0.1:18182/healthz
curl -i http://127.0.0.1:18182/readyz
docker compose ps
~~~

Expected result:

- `/healthz` still returns **200 OK**, because the API process is serving and the lightweight endpoint does not depend on Redis.
- `/readyz` returns **503 unavailable**, because Redis was stopped.
- Docker still sees the API as `healthy` because its declared healthcheck only calls `/healthz`.
- `observer` keeps running; `depends_on.condition: service_healthy` is not a continuous watcher stopping dependents.

This is not a Compose bug. It illustrates the **intentional separation between liveness and readiness**. If an orchestrator needs readiness, configure it to check `/readyz` (within sensible load limits); if using `/readyz` as the Docker healthcheck, evaluate the risk of multiplying Redis load and cascading unhealthy states first.

Restore Redis:

~~~bash
docker compose up -d cache
docker compose exec cache redis-cli PING
curl -i http://127.0.0.1:18182/readyz
~~~

Once Redis is back up, `/readyz` returns to 200 without touching the API healthcheck.

### Step 7: Assessing frequency impact

The config uses `interval: 15s`. To illustrate cost analysis, **there is no need to crank the probe to an ultra-high rate or generate heavy load**.

Suppose 30 API replicas:

| Strategy | Estimated probes/minute | Cost on dependency |
| --- | --- | --- |
| Every 15s, local HTTP only | ~**120** | Zero Redis calls |
| Every 5s, local HTTP only | ~**360** | Zero Redis calls |
| Every 2s, hitting Redis/database | ~**900** | Adds ~900 dependency ops/minute |

Do not assume the bottom row is always catastrophic; impact depends on check cost, baseline load, and dependency capacity. Yet this is why you must **measure and set a load budget** before enabling a config across many replicas.

To measure in the lab, compare `/stats-demo` before/after an observation window alongside container CPU/memory:

~~~bash
docker stats --no-stream
~~~

These are aggregate container metrics, not isolated probe CPU. Deeper measurement requires metrics on probe duration, request counts, DB pools, and probe-induced queries.

### Step 8: Clean up lab and preserve volumes

~~~bash
docker compose down
~~~

`down` removes project-managed containers and networks while **keeping the `redis_data` named volume** by default. That is right when stopping the lab while preserving Redis data.

Only if you confirmed the volume contains disposable test data:

~~~bash
docker compose down --volumes
~~~

`--volumes` wipes Redis data. **Never use `down -v` to fix a bad healthcheck**, because a probe bug does not mean data should be deleted.

## 8. When to auto-restart vs. when to fix the healthcheck

A failing probe can reflect:

1. **Real app fault:** deadlock, process not serving HTTP, resource exhaustion.
2. **Dependency unavailable:** Redis/database down or network fault.
3. **Overly sensitive probe:** timeout too short, retries too few.
4. **Overly heavy probe:** probe load itself causing endpoints to time out.
5. **Misconfigured probe:** wrong port, missing `curl`/`wget`, wrong hostname, wrong path, or missing permissions.
6. **Security misstep:** probe needs a rotated token or endpoint leaks sensitive details.

Identify the root cause before increasing `retries` or adding restart policies. Mass auto-restarts can trigger a **restart storm**: services continually reboot, drop warm caches, spike connection churn, and overload shared dependencies further.

Before automating recovery:

- Confirm the health signal is trustworthy.
- Measure recovery time and evaluate the blast radius of killing/restarting the app.
- Separate transient retryable errors from errors needing operator intervention.
- For databases, ensure durable storage, backups, and tested migrations.
- Enforce backoff and consecutive-restart caps in the appropriate management layer.
- Record healthcheck failure counts and unhealthy durations, **without logging credentials**.

Docker Compose does not provide a built-in "unhealthy → auto-recreate service" loop from `healthcheck` and `restart: always` alone. If that behavior is required, implement it in an appropriate orchestration/monitoring layer with safeguards against destructive loops.

## 9. Security review before enabling a probe

| Question | Desired answer |
| --- | --- |
| Does the probe contain passwords/tokens in YAML, URL, headers, or command? | **No** |
| Does the probe print raw responses, stack traces, environment, or request headers? | **No** |
| Does the endpoint expose DB host/DSN, user info, tenant names, or internal versions? | No, unless explicitly allowed by policy |
| Does the probe hit admin endpoints or perform data writes/deletes? | **No** |
| Does it require Docker socket access or root solely for healthchecks? | Usually **No** |
| Is the health endpoint unintentionally exposed to the public Internet? | Accessible only within its designed boundary |
| Is access to `docker inspect`, Compose configs, and logs controlled? | Yes |
| On secret rotation, will a stale token cause false unhealthy alerts? | Avoid token dependence, or use clean reload/rotation |
| Are frequency and timeout bounded to avoid heavy load? | Yes and measured |
| If the probe fails, are separate diagnostics available without secrets? | Yes |

**Note:** Not every `/healthz` endpoint has to be public or unauthenticated everywhere. In Compose, probes can call `127.0.0.1` **inside the container**; ingress/reverse proxies and networks control external access. If access control is mandatory, design internal probing without **putting production credentials on the command line**.

## 10. Troubleshooting common issues

| Symptom | Possible cause | Check/fix |
| --- | --- | --- |
| Container `running` yet `unhealthy` | App not meeting probe or bad probe | `docker compose ps`, `docker inspect .State.Health`, app logs |
| HTTP 200 yet healthcheck fails | Wrong port/path, missing binary, or exit code issue | Run exact command **inside container**; check `test` and safe stdout |
| Healthcheck always healthy despite HTTP 503 | Shell command ends with `|| true` or checks TCP only | Check exit codes and actual HTTP status |
| Healthcheck fails during startup then stabilizes | `start_period`/timeout too tight | Tune grace period and inspect initialization |
| API healthy yet cannot reach Redis | Liveness probe does not measure readiness | Inspect `/readyz`, network, Redis healthcheck; separate the two signals |
| CPU/DB QPS spikes when scaling replicas | Every replica runs the same heavy check | Estimate `N × 60/I`; switch to light local probe or lower cadence |
| Container unhealthy yet does not restart | `restart:` handles process exit, not health failures | Diagnose cause; use proper recovery mechanism |
| Healthcheck output contains a token | Probe prints headers/URL/response or verbose logs | Stop printing, restrict log access; **revoke/rotate** exposed token |
| `curl` in minimal image reports `not found` | Binary not installed in container | Use built-in tools, runtime health script, or suitable image |
| `CMD-SHELL` uses `$VAR` and resolves empty | Compose interpolated variable before runtime | Distinguish interpolation vs. shell; if using `$$`, avoid putting secrets in args |
| Probe hangs indefinitely | No internal timeout or Docker timeout too long | Bound HTTP/TCP timeouts and `healthcheck.timeout` |
| Health status flaps | Timeout too tight, resource spikes, too few retries | Track latency, tune policy from data |
| `depends_on: service_healthy` blocks observer | Dependency not healthy yet or probe too strict | Read health log and verify healthcheck goal |
| `restart api` leaves lab failure flag intact | `restart` keeps the same container's writable layer | Delete flag or intentionally recreate container; do not delete volumes arbitrarily |
| `inspect` reveals `environment` values | Secrets passed via env vars/config | Do not share raw output; use proper secret handling and access control |
| Container reports healthy yet business flow fails | Probe too shallow or missing separate monitoring | Add proper readiness/synthetic checks **at a safe cadence** |

### Four-step investigation workflow

~~~bash
# 1. Does the Compose model declare the right probe/port?
docker compose config --quiet
docker compose config

# 2. Is the container actually running and what is its health status?
docker compose ps -a
docker compose ps -q api

# 3. Inspect health status and health log (replace with real ID).
docker inspect --format '{{.State.Health.Status}}' <API_CONTAINER_ID>
docker inspect --format '{{json .State.Health.Log}}' <API_CONTAINER_ID>

# 4. Lab only: check endpoints from host.
curl -i http://127.0.0.1:18182/healthz
curl -i http://127.0.0.1:18182/readyz
~~~

**Never publish raw health logs without auditing for sensitive data.** When troubleshooting, determine whether the fault lies in the probe, app, dependency, or resource limits before editing cadence or restart policies.

## 11. Checklist for designing a new service's healthcheck

1. **Clarify which decision the healthcheck serves:** startup ordering, liveness, readiness, or alerting?
2. **Pick the smallest sufficient signal:** local, read-only, avoiding excess dependencies.
3. **Use tools present in the image:** avoid assuming missing `curl`/shells.
4. **Set bounded timeouts at multiple layers:** client timeout and `healthcheck.timeout`.
5. **Base interval/retries/start_period on data:** balance false positives against detection latency.
6. **Account for scale:** probes multiply by every replica; limit DB/external API calls.
7. **Never expose secrets:** no credentials in commands/URLs/output/health history.
8. **Return accurate exit codes:** 0 on pass, 1 on fail; never swallow errors with `|| true`.
9. **Ensure unhealthy triggers no destructive effects:** never wipe data or purge queues.
10. **Design recovery independently:** retries, reconnects, circuit breakers, graceful shutdown, monitoring, and right-sized restart policies.
11. **Test both healthy and failure paths:** intentionally trigger 503s, verify logs, and test recovery.
12. **Verify against live Compose:** `config`, `ps`, `inspect`, HTTP/TCP; never rely on reading YAML alone.

## 12. Self-check questions

**Q1.** Can a `running` container be `unhealthy`?  
**Answer:** Yes. `running` says the main process exists; `unhealthy` says probes failed up to threshold.

**Q2.** Does `restart: always` restart a container by default when its healthcheck turns unhealthy?  
**Answer:** No. Docker Engine restart policies primarily tie to process lifecycle events, rather than treating unhealthy status as a restart trigger.

**Q3.** Why shouldn't a healthcheck run `SELECT COUNT(*) FROM huge_table` every few seconds?  
**Answer:** It creates heavy I/O/CPU load that multiplies across replicas and slows down the dependency.

**Q4.** With 30 replicas, each probing every 2 seconds against the DB, roughly how many calls occur per minute if probes are fast?  
**Answer:** Roughly `30 × 60/2 = 900` calls/minute.

**Q5.** Does `start_period` guarantee failures during that window are never counted?  
**Answer:** No. Once a probe succeeds during the start phase, subsequent failures can count under healthcheck rules.

**Q6.** `/healthz` returns 200 while Redis is down, yet `/readyz` returns 503. Is that necessarily a bad design?  
**Answer:** No. That can reflect separating liveness (process still running) from readiness (dependencies ready to serve). Use the right endpoint for each decision.

**Q7.** Why should tokens never be hard-coded in `healthcheck.test`?  
**Answer:** They can leak through Compose YAML, `docker inspect`, process arguments, output, or health history.

**Q8.** If you want to avoid leaking stack traces when an HTTP probe hits 503, what should you do?  
**Answer:** Catch the error, return exit code 1, and avoid printing response bodies, headers, or sensitive details; collect details via separate secure logging.

**Q9.** Does `depends_on.condition: service_healthy` monitor dependencies to stop/start dependents whenever health flips?  
**Answer:** No. It mainly coordinates startup during Compose lifecycle operations; apps still need retry/reconnect logic.

**Q10.** Why doesn't a passing TCP check prove an API is ready?  
**Answer:** The process may have opened a port yet return HTTP 500 or fail business logic; a proper readiness signal is required.

**Q11.** When a healthcheck calls for `curl` yet the image lacks that binary, what should you do?  
**Answer:** Use tools already in the image, an internal endpoint with the available runtime, or build an appropriate image; do not treat `curl not found` as an app failure.

**Q12.** Should you run `docker compose down -v` to fix an unhealthy healthcheck?  
**Answer:** No. `-v` deletes volumes and data; diagnose the healthcheck root cause first.

**Conclusion:** Good healthchecks are **fast, bounded, side-effect-free, and secret-free**. Frequency must be evaluated across actual replica counts; `healthy/unhealthy` outcomes are diagnostic/coordination signals that do not automatically mean restarts or full-system readiness.

## References

- Docker Docs — [Compose Specification: `healthcheck`](https://docs.docker.com/reference/compose-file/services/#healthcheck): `test`, `interval`, `timeout`, `retries`, `start_period`, `start_interval`, and `disable`.
- Docker Docs — [Dockerfile reference: `HEALTHCHECK`](https://docs.docker.com/reference/dockerfile/#healthcheck): exit codes, container states, runtime timing, output storage, and health parameters.
- Docker Docs — [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on.condition: service_healthy` and dependency coordination limits.
- Docker Docs — [Compose Services: `restart` and `depends_on`](https://docs.docker.com/reference/compose-file/services/): distinguishing restart policies from restart propagation during Compose actions.
- Docker Docs — [Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies at Docker Engine, not equated with unhealthy status.
- Docker Docs — [`docker inspect`](https://docs.docker.com/reference/cli/docker/inspect/): reading health status, probe logs, and container metadata.
- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): supplying secrets per file/service instead of embedding directly in environment and commands.
- Docker Docs — [`docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/) and [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): checking service configuration and status.
