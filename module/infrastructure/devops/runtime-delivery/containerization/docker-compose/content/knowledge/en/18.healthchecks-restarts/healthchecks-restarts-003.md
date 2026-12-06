# Configuring interval, timeout, retries, and startup period

In the **Health and Restarts** chapter, Docker Compose does not just need to know whether a container has a running process—it needs to know **whether the application is ready to serve or stuck**. A PostgreSQL instance with a running PID may not be accepting connections yet; an API with an open port may still be waiting on cache or migrations. `docker compose ps` might show a container as `running`, yet if it has a healthcheck, its health status may still be `starting` or `unhealthy`.

Compose lets you declare a `healthcheck` with `interval`, `timeout`, `retries`, `start_period`, and, on supported versions, `start_interval`. Misconfiguring these parameters can cause **false negatives** (the app starts normally but is marked unhealthy), **slow detection**, or excessive probe load on the service.

This lesson helps you calculate and verify a sensible healthcheck schedule; distinguish startup from steady-state operation; combine `depends_on: condition: service_healthy`, `docker compose up --wait`, and restart policies; and practice with a **Python API + Redis** stack featuring a simulated startup delay, private network, named volume, and commands to toggle the unhealthy state. The ultimate goal is a reproducible operations and integration-testing workflow, rather than inferring health solely from an alive process.

## 1. What does a healthcheck test?

A Docker healthcheck is a **command executed periodically by the Engine inside the container**. Its outcome is normally interpreted via exit code:

- **`0`**: probe succeeded.
- **Non-`0`**: probe failed (code `1` is standard; code `2` is reserved in Docker healthcheck conventions).
- **Exceeded `timeout`**: probe is treated as failed even if the app has not returned yet.

A healthcheck can call an HTTP endpoint on the container's own loopback, run `pg_isready`, `redis-cli ping`, or verify an appropriate application operation. The Engine records the result and updates status, but **does not understand application business semantics** beyond the condition you write.

Three states to know:

| State | Interpretation | Suggested action |
| --- | --- | --- |
| `starting` | Healthcheck has not yet placed the container into a stable healthy/unhealthy state; container was recently created/started | Monitor startup duration, probes, and `start_period`. |
| `healthy` | Probes succeeded according to configured rules | Dependents can start via `service_healthy`; continue monitoring. |
| `unhealthy` | Enough consecutive probe failures counted per the rules | Investigate app, dependencies, resources, and probe; do not assume the container stopped. |

**`running` and `healthy` are two different dimensions.** A container can be running yet unhealthy. Conversely, if the container's PID 1 exits, the container stops; a healthcheck cannot keep a container alive in place of the main process.

~~~mermaid
flowchart TD
    S["Container starts"] --> A["Health: starting"]
    A --> P{"Probe completed?"}
    P -->|"Success"| H["healthy"]
    P -->|"Failed within start_period<br/>never healthy yet"| A
    P -->|"Counted failure"| F["Increment consecutive failures"]
    F --> R{"Reached retries?"}
    R -->|"Not yet"| A
    R -->|"Reached"| U["unhealthy"]
    H --> L{"Next probe"}
    L -->|"Success"| H
    L -->|"Consecutive failures reach retries"| U
    U -->|"One probe succeeds"| H
    U -->|"Keeps failing"| U
~~~

The diagram simplifies execution timing to highlight the rule: **success transitions to healthy; failures are counted per `retries`; `start_period` only exempts eligible initial failures**, without preventing healthchecks from running.

## 2. Five timing and failure-counting parameters

Sample configuration:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 20s
      start_interval: 2s
~~~

This is an **illustrative snippet**, not a complete app. The Python command uses the standard library included in the `python` image, without assuming `curl` exists. If the endpoint returns HTTP 503 or fails to connect, `urllib.request.urlopen` raises an exception and Python exits non-zero: the probe fails.

| Field | Meaning | What it does NOT mean |
| --- | --- | --- |
| `interval: 5s` | Regular check cadence between probe runs | Not the max wait time for a single probe. |
| `timeout: 3s` | Maximum duration for **each probe run** | Not the startup timeout for the whole service. |
| `retries: 3` | Threshold of **counted consecutive failures** to turn `unhealthy` | Not the container restart count. |
| `start_period: 20s` | Startup grace window; failures here **normally do not count toward the threshold** while not yet healthy | Not an instruction to "sleep 20 seconds before checking." |
| `start_interval: 2s` | Separate check cadence during startup on supporting Engine/Compose versions | Not the allowed startup duration; does not replace `start_period`. |

Compose durations use formats such as `500ms`, `2s`, `1m`. In environments with multiple Compose CLI/Docker Engine versions, verify `docker compose version`, `docker version`, and which fields the Engine accepts before adopting newer options.

### 2.1. `interval` — balancing detection time and probe load

Probes too sparse → issues may be detected slowly. Probes too frequent → more commands/processes/connections, adding pressure to a struggling app or backend.

For example, `interval: 5s` fits a demo lab, but is not automatically right for every production service. A healthcheck running a complex DB query consumes CPU and connection pool slots; if every replica runs it every second, total load becomes significant.

Actual cadence is also affected by when a probe finishes and Engine scheduling; **do not add/subtract seconds like a hard deadline**.

### 2.2. `timeout` — bounding a single check

If a probe hangs, `timeout` caps how long to wait for a result. The command:

~~~yaml
test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8000/health >/dev/null || exit 1"]
timeout: 3s
~~~

requires the image to have `curl` and a compatible shell. Since the lab uses Python, we use `CMD` with the Python standard library instead of installing `curl` into the image.

Ensure the **in-client timeout** (e.g., HTTP timeout of 2 seconds) does not unintentionally exceed the **Docker healthcheck timeout** (e.g., 3 seconds). The Docker timeout is the outer backstop; the client timeout helps fail fast and can yield clearer error messages.

### 2.3. `retries` — consecutive failures, not lifetime total

`retries: 3` means three **counted consecutive failed** probes can move a container from healthy to unhealthy. A single successful probe normally resets the failure streak and returns the container to healthy.

Example when a container is already healthy:

~~~text
Probe:       FAIL  FAIL  PASS  FAIL  FAIL  FAIL
Fail streak:    1     2     0     1     2     3
Status:     healthy ... healthy ...         unhealthy
~~~

If a backend has a brief glitch and recovers before `retries` is reached, the container does not necessarily become unhealthy. Conversely, if even a transient error has severe impact, a high threshold delays detection. Choose based on SLOs, dependency behavior, and the cost of false alarms.

### 2.4. `start_period` — exempts startup failures, does not stop probes from running

Suppose an API needs around 12 seconds to load data and start its HTTP server. You set:

~~~yaml
start_period: 20s
interval: 5s
retries: 3
~~~

Early on, the Engine still runs probes; probes that **fail before `start_period` expires** do not increment the failure threshold under startup rules. If the API returns healthy at second 12, the container can become healthy **right on that passing probe**, without waiting the full 20 seconds.

**Common pitfall:** once a probe succeeds during `start_period`, the container is considered successfully started; **subsequent failures can be counted immediately**, even if elapsed time since start is still within the initial `start_period` window. `start_period` is not an "unconditional 20-second shield" after already becoming healthy.

This grace period matters for services with variable startup times such as database recovery, cache warming, or migrations. Still, avoid setting a massive start period to hide permanent startup bugs; inspect logs and enforce an overall pipeline wait bound.

### 2.5. `start_interval` — increasing probe frequency during startup

When supported:

~~~yaml
start_period: 20s
start_interval: 2s
interval: 30s
~~~

The intent is to check relatively quickly while the service is **not yet ready**, then switch to a sparser cadence once startup completes. This avoids waiting too long for the next probe during boot while keeping steady-state load low.

**Compatibility:** `start_interval` requires sufficiently recent Docker Engine/Compose versions (Docker Engine 25.0+ supports health start interval; the Compose CLI must also recognize the field). If your environment rejects the field as unsupported, omit `start_interval` and choose an `interval` that suits your startup time; do not treat this field as mandatory for healthchecks to work.

Specifically, `start_interval` does **not** extend the startup grace window. It only alters probe cadence during the supported startup phase.

## 3. Understanding timelines without turning estimates into guarantees

Suppose a container has:

~~~yaml
interval: 5s
timeout: 3s
retries: 3
start_period: 15s
start_interval: 2s
~~~

And the application takes around **8 seconds** before its HTTP port is ready.

~~~text
Time since container start (illustrative, not a fixed Engine schedule):

0s                8s                 15s            ...
|-----------------|------------------|---------------|
container start   API starts listening  end of start_period
        probes fail during grace
              probe succeeds → healthy as soon as check passes
                                            probes continue at normal interval
~~~

In practice, the Engine schedules probes based on previous run timing and results. If startup drags to **25 seconds** instead of 8, failures during the grace window are normally uncounted; once grace ends, consecutive failures drive the status to unhealthy per `retries`. When the API finally succeeds, the container can still transition from unhealthy to healthy.

**Planning estimate, not an exact timing formula:** once the grace period ends, reaching N consecutive failures requires actual checks to run. With `interval = I`, `retries = N`, and each probe taking up to `timeout = T`, detection latency can span multiple `I` cycles plus probe execution times and Engine scheduling jitter. Never claim it is "guaranteed unhealthy at exactly `start_period + retries × interval`" because check start times, early passes, probe durations, and scheduling all shift it.

When operating systems with strict startup limits, separate three concepts:

- **Healthcheck grace**: `start_period` exempts startup failures.
- **Single-check execution limit**: `timeout`.
- **Orchestration/pipeline deadline**: e.g., `docker compose up --wait --wait-timeout ...` on supporting CLIs, or an independent CI timeout.

A service with a long start period paired with a short CI timeout can still fail the pipeline **before** the service becomes healthy.

## 4. Where does `test` run and how do exit codes work?

Compose accepts common `test` forms:

~~~yaml
healthcheck:
  test: ["CMD", "python", "-c", "print('ok')"]
~~~

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "test -f /run/ready.flag"]
~~~

~~~yaml
healthcheck:
  test: "test -f /run/ready.flag"
~~~

The string form is equivalent to running via shell per Compose conventions; to minimize quoting/env-var ambiguity, the `CMD` list form is usually easier to control when no shell is needed.

| Form | How it runs | Requirements |
| --- | --- | --- |
| `["CMD", "executable", "arg1", ...]` | Invokes executable directly | Executable exists in the container; no automatic shell pipes/redirection. |
| `["CMD-SHELL", "command ..."]` | Runs via shell inside container | Image has a shell; watch `$$` escaping if the shell should expand runtime vars. |
| String `"command ..."` | Shorthand for a shell command | Verify quoting and tools inside the image. |
| `["NONE"]` or `disable: true` | Disables inherited/active healthcheck | Use intentionally only; loses health evaluation. |

**Healthchecks run inside the container's own network namespace and filesystem.** Thus, an API checking `127.0.0.1:8000` on **the API container** is right. If the API needs to check Redis in another service, it must reach hostname **`cache`** over the shared Docker network, not `localhost:6379` inside the API.

A healthcheck declared in a Dockerfile via `HEALTHCHECK` can be **overridden** by Compose using `services.<service>.healthcheck`. Avoid accidentally defining two checks where only one actually takes effect; use `docker compose config`/`docker inspect` to confirm the final configuration.

### Why use a `/health` endpoint instead of just checking PID?

A running PID 1 does not mean the app is ready. An HTTP endpoint can verify:

- the listener is open;
- the app has loaded required configuration;
- critical dependencies are ready, if required for readiness;
- the core request path responds within a short deadline.

However, do not cram **every** dependency or heavy operation into a healthcheck. If Redis blips briefly, an API that can still serve most endpoints may not need to mark itself unhealthy depending on your definition of health. Distinguish **liveness** (process can still serve at a basic level) from **readiness** (ready to accept the intended traffic). Docker HEALTHCHECK provides **one overall health status**, rather than splitting into two separate probes like some other orchestrators.

## 5. Lab: slow-starting API and Redis with healthcheck

The lab builds a two-service stack with a network, named volume, and environment variables:

- **`cache`**: Redis with a `redis-cli ping` healthcheck, AOF, and named volume `redis_data`. Does not publish the Redis port to the host.
- **`api`**: Python 3.12 HTTP server. On startup, it intentionally sleeps `STARTUP_DELAY_SECONDS`, then listens on port `8000`. The `/health` endpoint checks TCP connectivity to Redis; learners can create `/tmp/force-unhealthy` to force the endpoint to return 503 **without causing PID 1 to exit**.
- **Docker Compose**: `api` waits for Redis to become healthy via `depends_on`; the API healthcheck sets `interval`, `timeout`, `retries`, `start_period`, and `start_interval`.

This configuration is for a **trusted development-machine lab**; Redis has no password and sits only on the backend network. Do not use this Redis configuration for public/production services. When auth/tokens are needed, provide them via a secret manager or appropriate Compose secrets, not embedded in lab files or logs.

### 5.1. Directory structure

Create a directory, e.g. `compose-health-lab`:

~~~text
compose-health-lab/
├── compose.yaml
├── .env
└── api/
    ├── Dockerfile
    └── app.py
~~~

Requires Docker Engine and Docker Compose CLI v2. If `start_interval` is rejected by the daemon/CLI, see the compatibility option in section 7.

### 5.2. Python API with startup delay and health endpoint

Contents of `api/app.py`:

~~~python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


STARTUP_DELAY = int(os.environ.get("STARTUP_DELAY_SECONDS", "8"))
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
FORCE_FAILURE_PATH = Path("/tmp/force-unhealthy")


def cache_tcp_ready():
    try:
        with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=1):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        forced = FORCE_FAILURE_PATH.exists()
        cache_ready = cache_tcp_ready()
        healthy = (not forced) and cache_ready
        status = 200 if healthy else 503

        if self.path == "/health":
            payload = {
                "status": "ok" if healthy else "unavailable"
            }
        else:
            payload = {
                "service": "api",
                "cache_tcp_ready": cache_ready,
                "forced_unhealthy": forced,
            }

        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


if not 0 <= STARTUP_DELAY <= 120:
    raise ValueError("STARTUP_DELAY_SECONDS must be in [0, 120]")

print(f"Starting API, waiting {STARTUP_DELAY}s", flush=True)
time.sleep(STARTUP_DELAY)
print("Starting HTTP listener on port 8000", flush=True)

server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
server.serve_forever()
~~~

Notes:

1. The API **has not opened its listener while sleeping**, so initial HTTP probes fail with connection refused—this is intentional to demonstrate `start_period`.
2. Once listening, the endpoint still returns 503 if Redis cannot be reached over TCP or `/tmp/force-unhealthy` exists.
3. The force-failure file **does not make the API process exit**. Thus you observe Docker marking it unhealthy while the `restart` policy does not intervene in the running container.
4. A TCP connect to Redis only confirms the network and port have a listener; it is **not a full check of Redis AUTH or commands**.
5. The Python server uses the standard library and plain HTTP, intended for labs only, not production setups.

### 5.3. Dockerfile

Contents of `api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /opt/app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
~~~

The process runs under an unprivileged UID/GID. On standard Alpine images, `/tmp` normally has permissions allowing temporary file creation (sticky directory); the `touch /tmp/force-unhealthy` exercise will run as the service's user. If you hit unusual permission errors, check `id` and `ls -ld /tmp` before editing.

### 5.4. `.env` file

~~~dotenv
HOST_PORT=8080
STARTUP_DELAY_SECONDS=8
~~~

Here `.env` supplies **interpolation values** for `compose.yaml`. The API receives `STARTUP_DELAY_SECONDS` because Compose explicitly declares it under `environment`, not because `.env` automatically injects all variables into the container.

### 5.5. Complete Compose YAML

Contents of `compose.yaml`:

~~~yaml
name: health-timing-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: health-timing-api:dev
    environment:
      STARTUP_DELAY_SECONDS: "${STARTUP_DELAY_SECONDS:-8}"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    ports:
      - "127.0.0.1:${HOST_PORT:-8080}:8000"
    networks:
      - backend
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 15s
      start_interval: 2s

networks:
  backend: {}

volumes:
  redis_data: {}
~~~

**Explanation of both services' timings:**

| Service | Setting | Why |
| --- | --- | --- |
| `cache` | `interval: 5s`, `timeout: 3s`, `retries: 5`, `start_period: 10s` | Redis normally boots quickly but still has leeway when loading AOF data. |
| `api` | `interval: 5s` | After startup, retries periodically fast enough for the lab. |
| `api` | `timeout: 3s` | Prevents hanging probes; inner HTTP client uses a 2s timeout. |
| `api` | `retries: 3` | Avoids marking unhealthy from a single brief probe hiccup. |
| `api` | `start_period: 15s` | Grace window for an API with `STARTUP_DELAY_SECONDS=8`, plus slight boot overhead. |
| `api` | `start_interval: 2s` | Checks more frequently during initial boot on supporting environments. |
| `api` | `restart: unless-stopped` | Demonstrates restarting when the **container exits** per policy, not merely when unhealthy. |

**`cache` does not publish port 6379** because the API reaches Redis via service name `cache:6379` on the `backend` network. The API publishes on host loopback for `curl`; the API's healthcheck runs **inside the container**, so it uses the API's `127.0.0.1:8000` rather than host port `8080`.

The `redis_data` named volume lets Redis AOF data persist across container lifecycles; however, **healthy/unhealthy status is not stored in the volume** and is re-evaluated when a new container starts.

## 6. Running the lab and observing `starting` to `healthy`

### 6.1. Validate the model

~~~bash
docker compose version
docker version
docker compose config -q
docker compose config
~~~

`docker compose config` lets you verify interpolated values such as `HOST_PORT=8080`, `STARTUP_DELAY_SECONDS=8`, and the `healthcheck` block. `config -q` validates YAML/schema; it does **not** run probes or prove the daemon supports every field. If you get an error about `start_interval`, use the compatibility option in section 7.

### 6.2. Starting with and without `--wait`

First you can run:

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=40 cache
docker compose logs --tail=40 api
~~~

When the API first starts, `ps` may show `Up ... (health: starting)`. Once Redis is evaluated healthy, the API starts; after the startup delay, the HTTP server opens its port, the healthcheck passes, and the API's status transitions to `healthy`.

You can check `docker compose ps` at intervals without running an infinite polling loop.

On subsequent runs or when you want CI to wait for readiness:

~~~bash
docker compose up -d --build --wait
docker compose ps
~~~

`--wait` tells Compose to wait until services reach running/healthy per available conditions. It does **not** alter `interval`, `timeout`, or `start_period` on healthchecks. On supporting CLIs, you can add `--wait-timeout 90` to set an overall deadline for `up`; this deadline is **distinct** from each probe's `timeout: 3s`.

If your Compose version does not support `--wait`, run `up -d` and then actively check `ps`/`inspect` with a deadline in your script/pipeline.

### 6.3. Testing endpoints from the host

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/
~~~

Once the API is healthy and Redis is reachable, `/health` is expected to return HTTP 200 with JSON:

~~~json
{"status":"ok"}
~~~

Endpoint `/` returns JSON with `"service":"api"` and `"cache_tcp_ready":true`. If `HOST_PORT` is not `8080`, obtain the real port via:

~~~bash
docker compose port api 8000
~~~

A request made before the API opens its listener gets connection refused; when the listener is up but Redis is unreachable, it returns 503. Both are signals to interpret in terms of **startup phase** and **dependency status**, not automatically errors requiring a container restart.

## 7. If your environment does not support `start_interval`

On Engine/Compose versions that do not support this field, startup can fail with a configuration or runtime error. Edit **only `api`'s healthcheck block** as follows:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
  interval: 5s
  timeout: 3s
  retries: 3
  start_period: 15s
~~~

This is a **service snippet**, not the full `compose.yaml`. Without `start_interval`, the healthcheck remains valid on environments supporting the remaining fields; checks run on the `interval` cadence across the relevant lifecycle.

If you need frequent startup checks on an older Engine without `start_interval`, you can pick a smaller `interval` across the whole lifecycle at the cost of higher steady-state probe load. Do not attempt to work around platform capabilities in Compose YAML; verify and manage Engine versions separately.

## 8. Observing healthcheck results in Docker Engine

### 8.1. `docker compose ps` and logs

~~~bash
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 cache
~~~

`docker compose logs` shows stdout/stderr from **the application process**, and does not necessarily list every healthcheck result. To see the status, failing streak, and probe output recorded by the Engine, use `docker container inspect`.

On Bash/POSIX shells, fetch the container ID and inspect:

~~~bash
docker compose ps -q api
docker container inspect --format '{{.State.Health.Status}} {{.State.Health.FailingStreak}} {{.RestartCount}}' "$(docker compose ps -q api)"
~~~

On PowerShell:

~~~powershell
$id = docker compose ps -q api
docker container inspect --format '{{.State.Health.Status}} {{.State.Health.FailingStreak}} {{.RestartCount}}' $id
~~~

Illustrative output:

~~~text
healthy 0 0
~~~

Numbers change with real state; `RestartCount` is how many times the container has restarted, **not** how many times the healthcheck has failed. After recreating a container, the ID and counters can change.

To view the detailed health object:

~~~bash
docker container inspect --format '{{json .State.Health}}' "$(docker compose ps -q api)"
~~~

The JSON typically includes:

| Field | Meaning |
| --- | --- |
| `State.Health.Status` | `starting`, `healthy`, or `unhealthy`. |
| `State.Health.FailingStreak` | Current count of counted consecutive failures. |
| `State.Health.Log[]` | Several recent outcomes: start/end timestamps, exit code, and probe output. |
| `RestartCount` | Container restart counter; not equivalent to FailingStreak. |
| `State.Status` | Docker-level process/container state, e.g., `running`. |

Docker keeps only a handful of recent healthcheck logs; do not treat `State.Health.Log` as a complete historical observability system. Output data can include HTTP errors, exceptions, or anything printed by the probe script; **never let probes print tokens/passwords**.

### 8.2. Network checks from inside the container

~~~bash
docker compose exec api python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2).status)'
docker compose exec cache redis-cli ping
~~~

When healthy, the outputs are `200` and `PONG`. Running the Python command in an unhealthy API container raises an exception (HTTP 503 or connection refused); that is precisely the failure observed by the healthcheck.

## 9. Experiment A: `healthy → unhealthy` without PID 1 exiting

This is the core experiment distinguishing **healthchecks** from **restart policies**. Once the API is healthy:

~~~bash
docker compose exec api sh -c 'touch /tmp/force-unhealthy'
docker compose ps -a
~~~

The Python API is still running its HTTP server, yet `/health` returns 503 because the marker file exists. After `retries: 3` **counted** consecutive probe failures, the Engine moves `api` to `unhealthy`.

Read the state after probes run:

~~~bash
docker container inspect --format '{{.State.Health.Status}} {{.State.Health.FailingStreak}} {{.RestartCount}}' "$(docker compose ps -q api)"
docker compose logs --tail=50 api
~~~

Expected illustrative output once failures reach threshold:

~~~text
unhealthy 3 0
~~~

**The trailing `0` is not guaranteed if the container already restarted for another reason earlier**, but the key observation is that `RestartCount` **does not increment solely because health turned unhealthy**. `restart: unless-stopped` does not create a "restart whenever healthcheck fails" loop.

To confirm the process is still running:

~~~bash
docker compose ps -a
docker compose exec api sh -c 'id; test -e /tmp/force-unhealthy && echo "forced failure active"'
~~~

Some versions/conditions may cause `docker compose up --wait` to return an error when a service is unhealthy; that is the behavior of the **orchestration/wait step**, not Docker auto-restarting the container.

### Recovering without restarting

Remove the marker file:

~~~bash
docker compose exec api sh -c 'rm -f /tmp/force-unhealthy'
~~~

On the next passing healthcheck, the status can return to `healthy` and `FailingStreak` resets to 0. There is no need to recreate the container once the app genuinely recovers.

**Takeaway:** a healthcheck is a **detection/reporting mechanism**, not a **self-repair mechanism**. Continuously restarting a service can worsen instability if the root cause is a slow dependency or bad config. Restarting on unhealthy requires **separate**, carefully designed orchestration or reaction policies; it does not happen automatically from `restart: unless-stopped`.

## 10. Experiment B: increasing startup delay and tuning start period

Change `STARTUP_DELAY_SECONDS` in `.env` from `8` to `25`:

~~~dotenv
HOST_PORT=8080
STARTUP_DELAY_SECONDS=25
~~~

Keep `api`'s healthcheck:

~~~yaml
interval: 5s
timeout: 3s
retries: 3
start_period: 15s
start_interval: 2s
~~~

Reapply the API service:

~~~bash
docker compose config
docker compose up -d --force-recreate api
docker compose ps -a
~~~

With a 25-second startup delay, the API does not accept HTTP initially. Probes failing within `start_period: 15s` are not counted under grace rules; afterward, if failures continue up to the threshold, the API can become unhealthy **before the HTTP server opens its port**. Once the server comes up and Redis is reachable, the healthcheck passes and transitions back to healthy.

**Do not infer exact second marks** from a single observation: Engine scheduling, Redis readiness timing, and probe execution shift results. What matters is seeing that a start period **shorter than actual startup time** increases the likelihood of transient unhealthy states.

A better setting for an environment with ~25s startup is raising the grace window:

~~~yaml
start_period: 35s
start_interval: 2s
interval: 5s
timeout: 3s
retries: 3
~~~

After editing, reapply:

~~~bash
docker compose up -d --force-recreate api
docker compose ps -a
~~~

With `start_period: 35s`, startup failures before the API is ready are normally uncounted; a passing probe moves the container to healthy right away without necessarily waiting the full 35 seconds.

**Do not set a huge start period just to ignore real errors.** Measure startup on cold start, after restart, with slow dependencies, and with large persistent data; pick a grace period with reasonable headroom, and combine it with an overall CI deadline to avoid infinite waits.

### Resetting the lab to defaults

Reset to:

~~~dotenv
HOST_PORT=8080
STARTUP_DELAY_SECONDS=8
~~~

and reset `api`'s healthcheck to `start_period: 15s`. Apply with `docker compose up -d --force-recreate api`. Do not run `docker compose restart api` expecting changes to `environment` or healthcheck timing in the configuration to take effect: `restart` on an existing container **does not rebuild its configuration** from updated YAML.

## 11. Experiment C: distinguishing probe timeout from startup duration

`start_period` and `timeout` solve two different problems. Suppose the API serves `/health` very slowly because a thread is blocked and the request takes 10 seconds:

- With `timeout: 3s`, any probe running longer than 3 seconds is treated as failed.
- Even with `start_period: 30s`, once the container has been marked healthy, subsequent probe failures can be counted immediately.
- Increasing `start_period` will not make a 10-second probe succeed.
- Increasing `timeout` to 15s lets the probe wait longer, but also delays detecting a stuck service and holds resources longer.

Do not simulate an infinitely hanging endpoint in a shared environment. To test in a lab, you can temporarily add a handler branch returning slowly with a bound in `app.py` and rebuild, or inspect timeout logs in a controlled staging system. The core lesson is that **a single probe** has its own deadline; **service startup** has its own grace window; and **stack orchestration** has its own overall deadline.

A good healthcheck should be fast, have minimal side effects, enforce an internal timeout, and avoid depending on resources unrelated to the service's "ready/healthy" meaning.

## 12. Healthcheck, restart policy, and dependencies: three separate mechanisms

Three features commonly mixed up:

| Mechanism | What does it control? | Auto-restarts on `unhealthy`? |
| --- | --- | --- |
| `healthcheck` | Engine runs probes, records `starting/healthy/unhealthy` | **No**. |
| `restart: no / on-failure / always / unless-stopped` | Docker Engine decides whether to restart a **container whose main process exited** per policy | **No**, if the process is still running despite being unhealthy. |
| `depends_on: condition: service_healthy` | Compose delays starting a dependent service until its dependency evaluates healthy during Compose flow | **No**; does not continuously monitor to auto-heal dependents. |
| `docker compose up --wait` | CLI waits for appropriate service states before exiting | Does not fix broken services. |

### 12.1. Restart policies apply on process exit

Example:

~~~yaml
services:
  api:
    restart: unless-stopped
~~~

The Engine can restart the container when PID 1 exits under that policy, subject to intentional stops and corresponding rules. However, an API that keeps running and returns 503 on `/health` **is not restarted simply for being `unhealthy`**.

With `restart: on-failure`, the Engine looks at a non-0 exit code from the main process; **exit code 1 from a separate healthcheck probe is not the same as PID 1's exit code**.

### 12.2. `depends_on` does not replace application retries

Example:

~~~yaml
services:
  api:
    depends_on:
      cache:
        condition: service_healthy
~~~

Compose waits for Redis to be healthy before starting the API during startup. If Redis goes down afterward:

- The API may become unhealthy if `/health` checks Redis and fails.
- Docker does not auto-restart the API just because health changed.
- Compose does not continuously stop/start the API as Redis health fluctuates.
- Application code needs timeouts, retry/backoff, and reconnect/circuit-breaker handling as appropriate.

When using `depends_on.restart: true` in newer Compose versions, understand that it relates to **explicit Compose dependency update/restart operations per configuration**, not an automatic restart watcher triggered whenever a healthcheck fails.

### 12.3. Healthchecks do not replace external monitoring and readiness

A production stack still needs logging, metrics, alerting, functional tests, backup/recovery, and resource limits. A healthcheck is just one signal. Even when the API is healthy, the app can still suffer business bugs, wrong credentials on an infrequently used path, or a database running out of disk space.

## 13. Choosing parameters based on service behavior

There is no single "one-size-fits-all" set of numbers. Use the following table for discussion, **never copy blindly into production**:

| Service group | Characteristics | Guidance |
| --- | --- | --- |
| Fast-starting HTTP API | Listener ready in a few seconds, lightweight probe | Moderate `interval`; short `start_period` with margin; `retries` high enough to ignore transient blips. |
| Database needing init/recovery | May load data, replay WAL/AOF, run migrations; variable startup | Measure cold start; generous `start_period`; probe with DB-native tool; separate overall CI deadline. |
| Non-HTTP worker | Queue/process based, may take time to warm up | Design a probe checking work-processing capability rather than relying on a nonexistent HTTP endpoint. |
| Proxy / static web | Usually fast startup, few dependencies | Local HTTP or lightweight config readiness probe; avoid needless overhead. |
| Service with flaky dependency | Connections may drop briefly | Tune `retries/interval` to curb flapping; app needs reconnect logic. |
| CI integration test | Wants fast failure reporting and reproducibility | Check versions, use `up --wait` with a deadline, log states, and run business tests after healthy. |

### Healthcheck design checklist

1. **Meaning:** What does `healthy` prove—merely an alive PID, an open listener, or a minimal business endpoint?
2. **Command:** Does the executable actually exist in the image? Does the Dockerfile include `curl`, `wget`, `python`, or `pg_isready`? Is there a shell?
3. **Address:** Probes run inside the container; use local loopback when checking the service itself, and service names when checking dependencies.
4. **Cost:** Does the probe create heavy connections/queries, mutate data, or cause locks?
5. **Startup:** Measure a reasonable worst-case startup duration, and set `start_period` and `start_interval` accordingly on supporting environments.
6. **Detection:** Pick `interval`, `timeout`, and `retries` balancing false alarms, recovery speed, and desired detection time.
7. **Security:** Do not put tokens/passwords into healthcheck shell commands or logs; use secrets when needed.
8. **Recoverability:** When unhealthy, what **will the system do**? Who gets alerted, what retries, is a separate operator/action needed?
9. **Compatibility:** Verify Compose CLI/Engine behavior across dev, CI, and real servers.
10. **Verification:** Do not stop at `config`; read `State.Health`, logs, test endpoints, and repeat with slow startup and failing dependencies.

## 14. Common issues and diagnosis

Foundational commands:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 cache
docker container inspect --format '{{json .State.Health}}' "$(docker compose ps -q api)"
docker compose port api 8000
~~~

| Symptom | Primary possibilities | How to handle |
| --- | --- | --- |
| API stays `starting` long while process is running | Startup delay, slow dependency, no passing probe yet | Check logs, inspect health log, confirm timeline and listener port. |
| API becomes `unhealthy` before opening HTTP listener | `start_period` too short for cold start; or wrong probe | Measure startup; adjust grace/check cadence and fix probe. |
| Probe fails `executable not found` | Minimal image lacks `curl`/shell/chosen tool | Use a tool present in the image, such as Python stdlib or an appropriate small health binary. |
| Probe times out even though manual request responds | Timeout too short, slow endpoint, or resource starvation | Compare client timeout and Docker `timeout`; reduce probe cost/investigate app. |
| API becomes healthy early then unhealthy within start period | One passing probe ended grace | Check readiness stability and probe design; do not expect grace to protect forever. |
| `retries: 3` yet 1–2 failures are not unhealthy | Threshold requires **consecutive failures** | Check `FailingStreak`; this may be expected behavior. |
| Healthcheck not running at expected cadence | `start_interval`/`interval`, probe duration, daemon scheduling, or stale config | Inspect `docker compose config`, `docker inspect`; recreate after config changes. |
| Edited YAML yet state stays the same | Only ran `restart` on existing container | Use `docker compose up -d --force-recreate api` when applying new config. |
| Container unhealthy but does not auto-restart | Healthchecks do not trigger restart policies | Confirm PID 1 is still running; design separate alerting/remediation. |
| API does not start because cache is unhealthy | `depends_on: service_healthy` waiting on dependency | Check Redis healthcheck/logs and Compose/CI wait limits. |
| Docker reports `start_interval` unsupported | Older Compose CLI/Engine | Check version, remove the new field, or upgrade environment per policy. |
| Host cannot reach `127.0.0.1:8080` while API is healthy | Different port mapping/host context, firewall, or wrong target address | Check `docker compose port api 8000`, Docker context, and host firewall. |
| API turns unhealthy on brief Redis blip | Healthcheck depends on Redis even if API can serve some requests | Define readiness semantics carefully; add reconnect and avoid overly coupled probes. |
| Probe prints secrets into `inspect` Health.Log | Check command exposed sensitive data | Strip secrets from logs, restrict permissions, rotate exposed credentials. |
| `--wait` fails even with long start period | CI/`--wait-timeout` deadline shorter than real startup, or permanent service error | Separate orchestration timeout from single-probe `timeout`; read exact logs. |
| Redis keeps data after `down` | `redis_data` named volume remains | Normal behavior; do not run `down --volumes` if preserving data. |

**Investigation order:** healthcheck configuration → user/executable/endpoint inside container → network and dependencies → app logs → Engine state/`FailingStreak` → distinction between "probe failed" and "PID 1 exited." Never tweak `retries`, `timeout`, or `restart` blindly before understanding what the probe is testing.

## 15. Practice exercises

**Exercise 1 — Reading semantics.** Given `interval: 5s`, `timeout: 3s`, `retries: 3`, `start_period: 15s`, and `start_interval: 2s`, explain each field without misusing the word "restart." Which field exempts initial failures? Which bounds a single probe?

**Exercise 2 — Predicting states.** The API takes 8 seconds before listening on HTTP. Within a 15-second start period, early probes return connection refused, and later ones succeed. Must the container wait the full 15 seconds to become healthy? Why?

**Exercise 3 — Proving early healthy.** Suppose a probe succeeds at second 4 inside `start_period: 30s`, then subsequent probes fail consecutively. Are the new failures counted immediately? Why shouldn't 30 seconds be treated as an unconditional exemption?

**Exercise 4 — Running the lab.** Set up `compose-health-lab`, run `docker compose up -d --build --wait`, and check `ps`, `logs`, HTTP `/health`, and `docker inspect State.Health`. Record `Status`, `FailingStreak`, and `RestartCount`.

**Exercise 5 — Unhealthy while process lives.** Create `/tmp/force-unhealthy` in the API container, observe failed probes and status after `retries`. Why didn't `restart: unless-stopped` restart the container? Remove the marker and observe recovery.

**Exercise 6 — Slow startup.** Change `STARTUP_DELAY_SECONDS` from 8 to 25. Compare `start_period: 15s` and `start_period: 35s`. Record whether transient unhealthy appears and explain why transition times are not exact to the second.

**Exercise 7 — Hypothetical timeout.** A health endpoint takes 6 seconds due to a heavy query while Docker's timeout is 3 seconds. What happens? Should you raise the timeout, cut probe cost, or revise the healthy condition? Answer based on the purpose of a healthcheck.

**Exercise 8 — Choosing tools.** A `scratch` or distroless image has no `curl` and no shell; the Dockerfile still declares a healthcheck using `curl`. Predict the result and list proper options: a dedicated executable in the image, an app-provided health probe, or adjusting the monitoring mechanism.

**Exercise 9 — Dependencies and ports.** The API listens on port 8000 inside the container, host publishes port 8080, and Redis runs on port 6379 on the `backend` network. Should the API's own healthcheck call `127.0.0.1:8000` or `127.0.0.1:8080`? What hostname should the API use to check Redis?

**Exercise 10 — No self-healing.** Distinguish `healthcheck`, `restart: on-failure`, `restart: unless-stopped`, `depends_on.service_healthy`, and `docker compose up --wait`. Which marks unhealthy, which restarts when PID 1 exits, and which waits on a dependency?

**Exercise 11 — Choosing parameters for CI.** A PostgreSQL container takes about 40 seconds to initialize on cold start and 10 seconds normally. Propose how to measure and set `start_period`, `interval`, `timeout`, and `retries`, alongside a separate CI deadline. Why is `start_period: 1h` not a recipe for a good pipeline?

**Exercise 12 — Inspecting probes.** In an unhealthy container, `docker compose logs` does not show all healthcheck errors. Which tool do you use to view `State.Health.Log[]` and `FailingStreak`? Why shouldn't probe scripts print passwords?

**Exercise 13 — Data and lifecycle.** After writing a key to Redis, run `down` then `up` again. Are the named volume and health state preserved the same way? Why shouldn't you use `down --volumes` to fix a healthcheck?

**Exercise 14 — Older platforms.** A test environment's Docker Engine does not support `start_interval`. Modify the healthcheck to still use `interval/timeout/retries/start_period` and explain the tradeoff between startup cadence and steady-state probe load.

**Completion criteria:** you can configure healthcheck parameters matching the measurement goal; understand failures in `start_period`, early passes, and `retries`; distinguish probe timeout from startup/CI deadlines; inspect health/`FailingStreak`/`RestartCount` with Docker inspect; prove that unhealthy does not auto-restart; and coordinate `depends_on`, networks, volumes, logs, and application tests according to their proper roles.

## Key takeaways

**`interval` controls probe cadence, `timeout` bounds each probe's duration, `retries` is the consecutive failure threshold, `start_period` gives grace for startup errors, and `start_interval` speeds up startup checks where supported.** These parameters let Docker evaluate `starting/healthy/unhealthy`—they **do not fix bugs or auto-restart on unhealthy alone**. Use `docker compose config` to validate the model, `docker compose ps` and `docker inspect State.Health` to observe runtime, `depends_on: service_healthy` to coordinate startup, and `up --wait` for bounded waiting in CI. Most importantly, write probes that are short, meaningful, low-load, secret-free, and verified in the exact Docker Compose environment where they will operate.
