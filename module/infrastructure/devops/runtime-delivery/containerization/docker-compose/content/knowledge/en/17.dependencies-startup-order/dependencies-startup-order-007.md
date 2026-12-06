# Understanding Shutdown Order and Dependency Impact When Operating on Individual Services

## Objectives and Context

In the **Dependencies and Startup Order** chapter of the **DEVOPS_DOCKER_COMPOSE** module, multi-container applications often include an API, a worker, Redis, or a database. The API needs a cache to handle requests; the worker needs the API to complete tasks. Docker Compose lets you describe those relationships via `depends_on`.

At startup, we care about **whether the dependency runs first**. Yet during shutdown or maintenance, the following questions matter even more:

- If Redis stops first, how are the running API and worker affected?
- If only the worker is stopped, does Compose automatically stop the API and Redis?
- When running `docker compose restart cache`, do dependent services get restarted?
- If Redis crashes on its own and is restarted by Docker Engine, does `depends_on` re-run the service chain?
- How do `stop`, `down`, `start`, `restart`, and `up --no-deps` differ?

After this lesson, you will be able to:

1. Read a dependency graph and predict **startup, stop, and container removal** order.
2. Distinguish `service_started`, `service_healthy`, and `service_completed_successfully`.
3. Understand the effect of `depends_on.restart: true` compared with service-level `restart:`.
4. Stop or restart **one specific service** without mistakenly assuming Compose automatically orchestrates the entire system.
5. Use `stop_signal`, `stop_grace_period`, and logs to evaluate graceful shutdown.
6. Practice with a three-service **Redis → Python API → Python worker** stack featuring healthchecks and a named volume.
7. Design applications with retries/reconnects when a dependency becomes unavailable.

**Principle:** `depends_on` describes lifecycle orchestration **performed by Compose**. It **does not replace** error handling, retries, reconnects, finishing in-flight work on shutdown, or continuous monitoring inside the application.

## 1. Determining Dependency Direction

Example:

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: python:3.12-alpine
    depends_on:
      - cache

  worker:
    image: python:3.12-alpine
    depends_on:
      - api
~~~

Interpretation:

- `api` **depends** on `cache`; `cache` is the API's dependency.
- `worker` **depends** on `api`; `worker` is the API's dependent.
- `cache` does not depend on `worker` simply because `worker` may reach `cache` through `api`.

~~~mermaid
flowchart LR
    C["cache / Redis"] -->|"API needs cache"| A["api"]
    A -->|"Worker needs API"| W["worker"]
~~~

| Full-Stack Phase | Order to Understand | Reason |
| --- | --- | --- |
| **Start/create** | `cache → api → worker` | Run dependency before dependent |
| **Stop** | `worker → api → cache` | Stop dependent before turning off the component it uses |
| **Remove via `down`** | `worker → api → cache` | Remove containers in reverse dependency order |

When two services **do not depend on each other**, Compose does not enforce a strict ordering between them. Independent steps may proceed concurrently. Do not infer from YAML line order that services are stopped in display order.

**A dependency graph is not a network diagram:** two containers can communicate on the same network without `depends_on`. Conversely, declaring `depends_on` does not make programs connect, authenticate, or open ports automatically.

## 2. Short and Long Forms of `depends_on`

### 2.1. Short Form Only Ensures Startup Ordering

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      - cache

  cache:
    image: redis:7-alpine
~~~

Compose puts `cache` into the start sequence before `api`, yet short form **does not wait for `cache` to become healthy**. Redis can be in container state `running` while still initializing and not answering `PING` yet.

The equivalent long form for the condition:

~~~yaml
depends_on:
  cache:
    condition: service_started
~~~

### 2.2. Waiting for Dependency Healthy

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6
~~~

When Compose starts `api` in this graph, `cache` must reach the healthy state according to its declared healthcheck.

| Condition | When Is It Satisfied? | Used For |
| --- | --- | --- |
| `service_started` | Dependency container has started | Simple services, clients with retries |
| `service_healthy` | Dependency has a healthcheck and passes healthy | Redis, databases, HTTP APIs with readiness probes |
| `service_completed_successfully` | Dependency runs until exiting successfully | Preparation or migration steps modeled as one-shot services |

A good healthcheck must measure **actual ability to serve required requests**, not just check that a process is running. `redis-cli ping` measures whether Redis responds, yet does not prove all data migrations completed.

### 2.3. Optional Dependencies with `required: false`

Starting in Docker Compose **2.20.0**, you can declare:

~~~yaml
depends_on:
  metrics:
    condition: service_started
    required: false
~~~

If a genuinely **optional** dependency is unavailable, Compose can warn rather than treating it as a startup-blocking error. The application must still include logic to operate when that dependency is missing. Never mark a mandatory database `required: false` to silence warnings: doing so can produce a running stack with broken business logic.

## 3. Stopping the Entire Stack: Reverse Startup Order

With the graph `cache → api → worker`, when operating on **all services**:

~~~bash
docker compose stop
~~~

Compose stops in dependency order: handling dependents like `worker` first, then `api`, and finally `cache`. This gives the worker a chance to finish work while the API is still available, and gives the API time to process before the database/cache shuts down.

With:

~~~bash
docker compose down
~~~

Compose also stops/removes containers along the dependency relationships; in the graph above, `worker` is removed before `api`, and `api` before `cache`. `down` also removes project networks, whereas `stop` keeps containers and networks.

~~~mermaid
flowchart TD
    R["cache + api + worker running"] --> Q{"Full-stack command"}
    Q -->|"docker compose stop"| S["Stop worker → api → cache"]
    S --> T["Keep containers and network<br/>Can be started again"]
    Q -->|"docker compose down"| U["Stop/remove worker → api → cache"]
    U --> V["Remove containers/network<br/>Keep named volumes by default"]
~~~

**Note:** the order in which log lines appear can be affected by logging drivers, signals, and execution latency. For independent services, ordering can interleave. Combine `ps`, `logs --timestamps`, and application status rather than concluding solely from a single console line.

### Why Does Shutdown Order Matter?

A worker processing a job may need to report results to the API; the API may need to write to Redis or the database before closing connections. If a dependency shuts down first, cleanup operations fail.

However, Compose **does not write shutdown logic** for services:

- The worker must stop accepting new jobs and finish or checkpoint the active job.
- The API must stop accepting new requests, finish remaining work, and close connections.
- Redis/database must persist data according to its persistence settings.
- If a process hangs or ignores SIGTERM, Docker can force-kill it after a timeout.

Shutdown order merely **creates favorable conditions**; it does not guarantee transactions or tasks finished cleanly.

## 4. SIGTERM, Grace Period, and Data

Normally, Docker sends a stop signal to the container's main process (typically SIGTERM on Linux), waits for it to exit, and may send SIGKILL if the deadline expires.

Example:

~~~yaml
services:
  worker:
    image: python:3.12-alpine
    stop_signal: SIGTERM
    stop_grace_period: 15s
~~~

- `stop_signal`: signal sent when Docker requests a stop.
- `stop_grace_period`: time allowed for the app to shut down before forced termination.
- `docker compose stop -t 20`: overrides the timeout for the `stop` **command** itself.
- A container can still be force-killed if it exceeds the timeout, even when the dependency graph is right.

### PID 1 and Signal Forwarding

If an image entrypoint is a shell running a child command without forwarding signals, the real program may never receive SIGTERM as expected. A shell entrypoint can use `exec`:

~~~sh
#!/bin/sh
set -e
# Prepare state then replace the shell with the application process.
exec python app.py
~~~

Docker Compose also supports `init: true` where appropriate to add an init process that forwards signals and reaps child processes. That is an **inside-container** mechanism, distinct from ordering **between services**.

### Volumes Still Need Their Own Policy

When Redis mounts a named volume at `/data`, standard `stop` and `down` commands do not delete the named volume. However, `docker compose down --volumes` can **delete data**. Never add `-v` just to reset startup ordering.

Even while preserving volumes, configure appropriate Redis persistence and backups; stopping in the right order does not guarantee applications flushed data successfully.

## 5. Impact of Commands Targeting a Single Service

**Key point:** `depends_on` orchestrates the graph when Compose executes an operation involving related services. Do not assume targeting **one** service always stops or restarts every dependent or dependency automatically.

| Command | Primary Action | What to Check |
| --- | --- | --- |
| `docker compose up -d worker` | Starts worker and required dependencies per model | Were API/cache started and did they satisfy conditions? |
| `docker compose up -d --no-deps worker` | Starts worker **without starting dependencies** | Does worker error when API is not running? |
| `docker compose stop worker` | Stops worker | API and cache typically **keep running** |
| `docker compose stop cache` | Stops Redis | API/worker may remain running yet error on requests |
| `docker compose start worker` | Starts an **existing** worker container | Are there unapplied model changes? Is the dependency healthy? |
| `docker compose restart cache` | Restarts Redis | Edges with `depends_on.restart: true` can cause API to restart too |
| `docker compose restart --no-deps cache` | Restarts Redis **without restarting dependents** | API must reconnect on its own |
| `docker compose stop` | Stops the whole stack | Dependents handled before dependencies; containers remain |
| `docker compose down` | Stops/removes the whole stack | Containers/networks removed; named volumes preserved by default |

### Stopping Only the Worker

~~~bash
docker compose stop worker
docker compose ps
~~~

There is no reason stopping the worker should stop the API and Redis. This is useful when halting queue processing while keeping the API serving, or when debugging the worker in isolation.

Starting the worker via the Compose model:

~~~bash
docker compose up -d worker
~~~

If you only want to start an existing container again, `docker compose start worker` works, yet it **does not update** image, environment, volume, or new YAML changes.

### Stopping Only the Cache

~~~bash
docker compose stop cache
docker compose ps
~~~

API and worker may still show as `running`. However:

- API no longer receives responses from Redis.
- API business endpoints may return HTTP 503 errors.
- API's healthcheck can transition to `unhealthy` after check cycles.
- Worker may keep retrying or fail, depending on how it is coded.

**Compose is not a continuous monitor that auto-stops dependents whenever a dependency turns unhealthy**. Conversely, when Redis returns to healthy, Compose does not promise to re-run a full-graph start/stop cycle either.

## 6. Two Different Meanings of `restart`

### 6.1. Service-Level `restart:`: Docker Engine Policy

~~~yaml
services:
  cache:
    image: redis:7-alpine
    restart: unless-stopped
~~~

This policy controls whether Docker Engine restarts **the `cache` container itself** after container stop/exit events per the policy rules.

Common values are `no`, `on-failure`, `always`, `unless-stopped`. It does not tell the **API to restart** when Redis crashes on its own and the runtime recovers it.

**`unhealthy` does not mean Docker Engine auto-restarts the container.** Restart policies rely mainly on process lifecycle events; healthcheck changes do not trigger restarts by default.

### 6.2. `restart: true` Inside `depends_on`

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      cache:
        condition: service_healthy
        restart: true

  cache:
    image: redis:7-alpine
~~~

In Docker Compose **2.17.0 and later**, `depends_on.cache.restart: true` means: after Compose updates or restarts the `cache` dependency in a supported explicit Compose operation, Compose restarts the dependent `api` so the application can re-establish connections.

It **does not** mean every time Redis crashes or auto-restarts via Docker Engine's policy, the API will restart.

~~~mermaid
flowchart TD
    X["docker compose restart cache"] --> Y["Compose restarts cache"]
    Y --> Z{"api depends_on cache<br/>restart: true?"}
    Z -->|"Yes"| A["Compose restarts api"]
    Z -->|"No"| B["No guarantee of auto-restarting api"]
    C["cache crashes / Docker Engine auto-restarts"] --> D["Does not automatically trigger<br/>depends_on.restart: true"]
~~~

The CLI flag `docker compose restart --no-deps cache` skips restarting dependents during that operation.

**Do not generalize across edges.** If worker depends on API without `restart: true` on `worker → api`, there is no basis to assume it restarts alongside API. Verify every edge and observed state.

## 7. Lab: Redis → Python API → Worker, Verifying Shutdown Order

The lab builds three services in one project:

- **`cache`** is Redis with AOF enabled and named volume `redis_data`; healthcheck uses `redis-cli ping`.
- **`api`** is a Python HTTP server whose `/ready` endpoint tests Redis `PING`. API has a SIGTERM handler that logs before exiting.
- **`worker`** is a Python process periodically polling `/ready` on the API. On connection loss, worker logs the error type and retries without exiting.
- API depends on cache with `service_healthy` and `restart: true` on this edge.
- Worker depends on API with `service_healthy`, **without `restart: true`**.

**Prerequisites:** Working Docker Engine/Desktop and Compose, able to pull `redis:7-alpine` and `python:3.12-alpine`, host TCP port `18181` unused. Use a dedicated lab directory and no real data.

### Step 1: Create `compose.yaml`

~~~yaml
name: dependency-stop-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6
    stop_grace_period: 10s

  api:
    image: python:3.12-alpine
    environment:
      CACHE_HOST: cache
    command:
      - python
      - -u
      - -c
      - |
        import os
        import signal
        import socket
        import time
        from http.server import BaseHTTPRequestHandler, HTTPServer

        def on_stop(signum, frame):
            print("api: SIGTERM; finishing requests", flush=True)
            time.sleep(1)
            print("api: shutdown complete", flush=True)
            raise SystemExit(0)

        signal.signal(signal.SIGTERM, on_stop)

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def do_GET(self):
                if self.path != "/ready":
                    self.send_response(404)
                    self.end_headers()
                    return
                try:
                    with socket.create_connection(
                        (os.environ["CACHE_HOST"], 6379), timeout=2
                    ) as connection:
                        connection.sendall(b"PING\r\n")
                        reply = connection.recv(64)
                    ready = reply.startswith(b"+PONG")
                except (OSError, KeyError):
                    ready = False

                status = 200 if ready else 503
                payload = b"ready\n" if ready else b"cache-unavailable\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        print("api: listening on 8000", flush=True)
        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18181:8000"
    depends_on:
      cache:
        condition: service_healthy
        restart: true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3)"
      interval: 5s
      timeout: 4s
      retries: 4
    stop_grace_period: 8s

  worker:
    image: python:3.12-alpine
    environment:
      API_URL: http://api:8000/ready
    command:
      - python
      - -u
      - -c
      - |
        import os
        import signal
        import time
        import urllib.request

        def on_stop(signum, frame):
            print("worker: SIGTERM; finishing task", flush=True)
            time.sleep(1)
            print("worker: shutdown complete", flush=True)
            raise SystemExit(0)

        signal.signal(signal.SIGTERM, on_stop)

        while True:
            try:
                with urllib.request.urlopen(
                    os.environ["API_URL"], timeout=3
                ) as response:
                    print(
                        "worker: api status", response.status,
                        flush=True
                    )
            except Exception as exc:
                print(
                    "worker: api unavailable",
                    type(exc).__name__,
                    flush=True
                )
            time.sleep(4)
    depends_on:
      api:
        condition: service_healthy
    stop_grace_period: 8s

volumes:
  redis_data:
~~~

**Lab design goals:**

- API **genuinely requires Redis** to report `ready`; stopping Redis makes `/ready` return 503.
- Worker handles errors via retries, illustrating the gap between an app still `running` and its dependency being `healthy`.
- API/worker SIGTERM handlers print messages so shutdown ordering is observable.
- Redis uses a named volume and publishes no host ports. API publishes `127.0.0.1:18181:8000` for host testing.
- `depends_on` orchestrates startup, while Python code performs actual connections and error handling.

### Step 2: Validate the Model Before Running

~~~bash
docker compose version
docker compose config --quiet
docker compose config
docker compose config --services
~~~

Verify: `cache` has a healthcheck; `api` depends on `cache` healthy and sets `restart: true`; `worker` depends on `api` healthy. The model creates no cycle `cache → api → worker → cache`.

### Step 3: Start Up and Verify Readiness

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 cache api worker
~~~

Expected order:

1. Redis starts and its healthcheck reaches healthy when `PING` replies.
2. Compose starts API after cache is healthy.
3. API healthcheck calls `/ready`; endpoint returns 200 when Redis is healthy.
4. Worker starts after API is healthy and prints `worker: api status 200`.

On the Docker host:

~~~bash
curl -i http://127.0.0.1:18181/ready
~~~

Expect HTTP 200 with body `ready`. If Docker Engine runs on a remote host, your local `localhost` is not necessarily the Docker host publishing the port.

Write Redis data to verify persistence:

~~~bash
docker compose exec cache redis-cli SET shutdown_lesson "persisted"
docker compose exec cache redis-cli GET shutdown_lesson
~~~

### Step 4: Stop **Only Worker**

~~~bash
docker compose stop worker
docker compose ps
docker compose logs --tail=15 worker
~~~

Expected results:

- `worker` container enters stopped state.
- `api` and `cache` continue running.
- Worker logs show `worker: SIGTERM` and `worker: shutdown complete`.
- API endpoint still returns HTTP 200 while cache stays healthy.

Verify:

~~~bash
curl -i http://127.0.0.1:18181/ready
docker compose up -d worker
docker compose ps
~~~

Use `up` so Compose evaluates the current model; `start worker` only starts the existing container without applying config updates.

### Step 5: Stop **Only Cache** and Observe Dependents

~~~bash
docker compose stop cache
docker compose ps
docker compose logs --tail=20 api worker
~~~

After healthchecks rerun:

- Redis is stopped.
- API may stay **running**, yet `/ready` returns HTTP 503 and its healthcheck turns unhealthy.
- Worker may stay **running**, yet logs `worker: api unavailable HTTPError` or a matching error.
- Compose does not force-stop or restart worker when an already-running dependency turns unhealthy.

Check:

~~~bash
curl -i http://127.0.0.1:18181/ready
~~~

HTTP 503 is the **intended experimental result**. If you cannot connect at all, inspect `docker compose ps` and `logs` to verify whether API itself stopped.

Restore Redis:

~~~bash
docker compose up -d cache
docker compose ps
docker compose exec cache redis-cli GET shutdown_lesson
~~~

Once Redis is healthy, API and worker recover on their next check/retry thanks to **application checking and retry logic**. Do not treat that as evidence that Compose continuously re-runs `depends_on`.

### Step 6: Restart Cache with Compose and Observe the `restart: true` Edge

Ensure cache/API are active again, then:

~~~bash
docker compose restart cache
docker compose ps
docker compose logs --timestamps --tail=35 cache api worker
~~~

Because API declared `depends_on.cache.restart: true`, a supported Compose restart of cache also restarts API. API logs show `api: SIGTERM` and `api: listening on 8000` again.

**Do not assume worker restarts automatically**: the `worker → api` edge does not declare `restart: true`. Worker still has to tolerate the brief API interruption using retries.

Compare with:

~~~bash
docker compose restart --no-deps cache
docker compose ps
docker compose logs --timestamps --tail=25 api worker
~~~

`--no-deps` instructs Compose not to restart dependent services in this restart command. Either way can create a brief Redis disconnection window, which is why `restart: true` **does not replace** application reconnects/timeouts.

### Step 7: Stop **All** and Observe Reverse Order

~~~bash
docker compose stop
docker compose ps -a
docker compose logs --timestamps --tail=100 worker api cache
~~~

Expected:

- Worker prints SIGTERM and finishes shutdown before API.
- API prints SIGTERM and finishes shutdown before Redis.
- Redis logs its shutdown process; containers remain in stopped state.
- If timestamps/logs fluctuate slightly, check config and actual states rather than assuming every stop happens instantaneously.

Bring back up:

~~~bash
docker compose up -d
docker compose ps
docker compose exec cache redis-cli GET shutdown_lesson
~~~

Redis still holds `"persisted"` thanks to AOF and the named volume.

### Step 8: Comparing Stop vs. Project Removal

~~~bash
docker compose down
docker compose ps -a
docker volume ls --filter "label=com.docker.compose.project=dependency-stop-lab"
~~~

Unlike `stop`, `down` removes containers and networks. Logs stored solely inside removed containers are no longer accessible via `docker compose logs`; if needed for investigation, **collect logs before `down`**.

The Redis named volume remains by default. Test:

~~~bash
docker compose up -d
docker compose exec cache redis-cli GET shutdown_lesson
~~~

`"persisted"` is expected to still exist.

Only when data is **genuinely disposable lab data**:

~~~bash
docker compose down --volumes
~~~

`--volumes` removes the `redis_data` named volume; never run on databases you need to keep.

## 8. Things to Keep in Mind When Using Each Command

### `docker compose start` Does Not Replace `up`

~~~bash
docker compose start api
~~~

`start` starts an **already existing** API container; it does not create a missing one and does not pick up new image, environment, port, or mount changes from YAML. For config changes or having Compose evaluate dependencies against the current model, `docker compose up -d api` is appropriate.

### `up --no-deps` Intentionally Skips Dependencies

~~~bash
docker compose up -d --no-deps api
~~~

`--no-deps` skips starting dependencies. It helps test resilience, though if API strictly requires Redis, starting it this way can make API report errors. Do not use it by default on your main startup path when relying on `service_healthy`.

### `run --no-deps` Creates a One-Off Container

~~~bash
docker compose run --rm --no-deps worker python -c "print('one-off check')"
~~~

This creates a one-off container using the `worker` service config without starting dependencies. It **does not restart the running `worker` container** created by `up`. Port publishing rules for `run` also differ from `up`; do not infer full stack lifecycle behavior from a single `run` invocation.

### `restart` Does Not Apply New YAML Changes

~~~bash
docker compose restart api
~~~

Restart operates on the existing container. If you modified the Compose file or environment sources, `restart` does not recreate the container to apply those changes. Use `docker compose up -d api` when applying an updated model.

### `kill` Differs from Graceful Stop

~~~bash
docker compose kill worker
~~~

`kill` typically sends SIGKILL to force-stop a container without guaranteeing the process runs SIGTERM handlers or flushes data. Use it only when you accept the consequences; for critical jobs, prefer `stop` and graceful shutdown.

## 9. Why Is `depends_on` Not a Continuous Self-Healing Mechanism?

~~~mermaid
flowchart TD
    A["up: cache healthy"] --> B["api healthy"]
    B --> C["worker started"]
    C --> D["cache loses connectivity / stops"]
    D --> E["api may remain running<br/>but /ready returns 503"]
    E --> F["worker may remain running<br/>but HTTP requests fail"]
    F --> G["App must retry/reconnect<br/>or be orchestrated for recovery"]
~~~

Distinctions to keep clear:

- **`running` differs from `ready`:** a live process does not mean it can serve requests.
- **`unhealthy` differs from `stopped`:** healthcheck fails while the process may keep running.
- **`restart: always` differs from health monitoring:** Docker Engine does not restart containers by default just because healthchecks fail.
- **`depends_on.restart: true` differs from automatic recovery:** does not cover arbitrary crashes or runtime restarts.
- **Graceful stop differs from completing transactions:** applications must design their own idempotency, checkpoints, acknowledgments, and shutdown strategy.

In a real worker, stop accepting new work before exiting, finish or checkpoint the current job, and never acknowledge success to the queue before data is durably committed. Depending on business needs, add timeouts, exponential backoff, jitter, and circuit breakers. Compose does not generate those mechanisms.

## 10. Troubleshooting Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| API fails connecting to Redis right after `up` | Short `depends_on` only waits for started | Use Redis healthcheck and `service_healthy`, add app retries |
| Worker runs before API is ready | Healthcheck does not reflect readiness, `--no-deps` passed, or wrong graph | Check `config`, healthcheck, startup logs |
| Stopped cache yet API stays running | `stop cache` targets a single service | Expected behavior; inspect API health, 503s, and retries |
| Redis stopped yet API stays healthy | API healthcheck only checks HTTP server, not cache | Use a readiness endpoint testing required dependencies |
| API unhealthy yet runtime does not restart it | Healthcheck failure does not equal process exit | Diagnose root cause; add suitable recovery mechanisms |
| `restart cache` also restarts API | `depends_on.cache.restart: true` is configured | Inspect edge and use `--no-deps` to isolate operations |
| Redis crashes and Engine restarts it, yet API doesn't restart | Runtime restarts do not trigger `depends_on.restart` | Design reconnects, verify restart policies |
| Worker receives SIGKILL or loses a job | Exceeded grace period, broken signal handler, or uncheckpointed job | Check `stop_signal`, `stop_grace_period`, PID 1, job logic |
| `start api` ignores new config | `start` does not recreate containers | Use `up -d api` to apply configuration |
| `down` wipes container logs | Containers were removed | Export logs before `down` or use centralized logging |
| Redis loses data after cleanup | Used `down -v` or changed volume/project name | Verify mounts and backups; never use `-v` to fix startup |
| Stopping one service does not stop its dependency | Targeted operations do not necessarily orchestrate the entire graph | Distinguish single-service commands from full-stack `stop` |
| Log order looks reversed from expectation | Different graph edges, independent services, or log buffer flush timing | Check model, `ps`, timestamps, and actual logs |

### Diagnostic Command Set

~~~bash
# Which dependency relationships did Compose parse?
docker compose config --quiet
docker compose config

# Which services are stopped, running, or unhealthy?
docker compose ps -a

# Log lines and shutdown timing?
docker compose logs --timestamps --tail=100 cache api worker

# Test Redis (while container is running):
docker compose exec cache redis-cli PING

# Is API still ready?
curl -i http://127.0.0.1:18181/ready
~~~

If `exec cache` fails because the container is stopped, that is a different situation from Redis running yet failing to answer PONG. Do not blindly alter `depends_on` to fix errors; separate **container lifecycle**, **network connectivity**, **health**, and **business logic**.

## 11. Pre-Maintenance Checklist for Dependencies

1. **Right scope?** Verify Docker context, project name `-p`, `-f` files, and profiles.
2. **What is the graph?** Which services use Redis directly? Which dependents use API?
3. **Specific goal?** Stopping worker, restarting cache, or tearing down the whole stack? Pick `stop SERVICE`, `restart SERVICE`, or `down` intentionally.
4. **How is readiness defined?** Does the healthcheck test the required business path?
5. **Does the app tolerate transient errors?** Are timeouts, retries, reconnects, job acknowledgments, and idempotency in place?
6. **How does restart propagation work?** Which edges declare `depends_on.restart: true`? Is `--no-deps` needed for testing?
7. **Is graceful shutdown long enough?** Does SIGTERM reach the right process; does grace period fit the job with checkpoint/flush?
8. **Where is data kept?** Do Redis/databases have named volumes and backups? Are you avoiding `down -v` when merely restarting?
9. **Can you verify the outcome?** Prepare `ps`, logs, healthcheck, and business tests afterward.
10. **How to recover?** Have a plan to bring the dependency back, verify readiness, and handle failed jobs.

A low-risk dev/test workflow is: **check graph → record baseline state → act on targeted service → observe dependents → restore dependency → verify readiness and data**.

## 12. Knowledge Self-Check

**Question 1.** `worker` depends on `api`, and `api` depends on `cache`. When stopping the entire stack, which service is processed first?  
**Answer:** Worker first, API second, cache last.

**Question 2.** Does `depends_on: [cache]` wait for Redis to reply PONG?  
**Answer:** No. Short syntax only ensures the dependency is started, not healthy.

**Question 3.** What is needed for API to start only once Redis is healthy?  
**Answer:** Redis needs a healthcheck; API needs `depends_on.cache.condition: service_healthy`.

**Question 4.** Running `docker compose stop cache`, must worker automatically stop?  
**Answer:** No. Dependents can remain running while requests fail; verify status and application handling.

**Question 5.** Does `restart: unless-stopped` on Redis mean API restarts when Redis crashes?  
**Answer:** No. That is a restart policy for Redis itself, not dependency propagation.

**Question 6.** Under what circumstances does `depends_on.cache.restart: true` trigger?  
**Answer:** When Compose updates/restarts cache via a supported explicit Compose operation, Compose restarts the dependent API; not on every runtime restart.

**Question 7.** What is `docker compose restart --no-deps cache` used for?  
**Answer:** Restarting cache without restarting dependents through the dependency graph.

**Question 8.** Why does `docker compose start api` not replace `docker compose up -d api`?  
**Answer:** `start` only boots an existing container; `up` evaluates the current model and can create/recreate containers and start dependencies.

**Question 9.** Can worker still lose a job even when shutdown ordering is right?  
**Answer:** Yes. The app must handle SIGTERM, checkpointing/acknowledgment, and graceful shutdown timing.

**Question 10.** What is the key difference between `stop` and `down`?  
**Answer:** `stop` preserves containers for starting again; `down` removes containers/networks while keeping named volumes by default.

**Question 11.** If API is running yet readiness returns 503, should it be considered ready?  
**Answer:** No. Running is a process state; readiness reflects ability to serve.

**Question 12.** Should you run `down -v` to "guarantee restarting in the right order"?  
**Answer:** No. `-v` can delete volumes/data and does not control shutdown order.

**Key takeaway:** Compose starts dependencies before dependents and stops the whole stack in reverse order, yet **operating on an individual service does not mean stopping or recovering the entire graph**. Keep **Compose lifecycle**, **service health**, and **application fault tolerance** clearly separated.

## References

- Docker Docs — [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): start/stop order, healthchecks, and `restart: true`.
- Docker Docs — [Compose Workload Specification: `depends_on`](https://docs.docker.com/reference/compose-file/workload-spec/#depends_on): short/long syntax, `condition`, `restart`, `required`, and service removal order.
- Docker Docs — [`docker compose stop`](https://docs.docker.com/reference/cli/docker/compose/stop/): stopping services, preserving containers, and timeouts.
- Docker Docs — [`docker compose start`](https://docs.docker.com/reference/cli/docker/compose/start/): starting existing containers.
- Docker Docs — [`docker compose restart`](https://docs.docker.com/reference/cli/docker/compose/restart/): restart behavior, `--no-deps`, does not apply new config.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): creating/starting/updating containers, `--no-deps`.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): removing containers/networks and `--volumes` option.
- Docker Docs — [Compose services: `stop_signal`, `stop_grace_period`](https://docs.docker.com/reference/compose-file/services/): graceful shutdown.
- Docker Docs — [Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies in Docker Engine.
