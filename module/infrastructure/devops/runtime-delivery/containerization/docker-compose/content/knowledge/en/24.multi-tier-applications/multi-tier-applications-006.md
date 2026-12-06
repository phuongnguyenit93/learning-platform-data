# Organizing Workers and Scheduled Tasks Separately from HTTP Services

In the **Multi-tier Applications** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a real architecture usually needs more than a web server and a database. The system also sends emails, processes images, generates reports, syncs data, cleans up old records, or runs periodic tasks. Putting all of that inside the process handling HTTP forces requests to wait a long time; when a background task fails or needs scaling, it drags the web service down with it.

**Separating roles** solves this:

- **HTTP API** accepts requests, authenticates/validates input, **enqueues a job**, and responds quickly.
- **Worker** runs in its own container, pulls jobs from the queue, and performs background work.
- **Scheduler** runs in its own container, **creates jobs on a schedule** for workers to process, instead of having the web server keep timers.
- **Queue/broker** is the intermediary passing work along; in this lab we use **Redis**.
- **Networks, volumes, environment variables, healthchecks, secrets, and shutdown policies** serve the stack's distinct operational needs.

This lesson builds a **Python HTTP API + Redis + worker + scheduler** example with Docker Compose so you can observe jobs created both via HTTP and on a recurring schedule. Beyond configuration, we analyze **reliability limits of a Redis List queue**, worker scaling strategies, duplicate-scheduler risks, and safe job design for real deployments.

## 1. Why Not Run Everything Inside an HTTP Request?

Suppose a user clicks "Export Report" and generating the report takes 40 seconds. If the HTTP handler does all the work itself:

1. The HTTP connection stays open too long and risks timing out at the browser, proxy, or load balancer.
2. Each request ties up web server worker resources.
3. If background processing fails or needs a restart, users are impacted directly.
4. Scaling HTTP capacity and scaling report generation become tightly coupled.
5. With multiple web replicas running, scheduled logic inside every web process can **fire multiple times**.

In a separated architecture, the HTTP handler only **acknowledges receipt** with `HTTP 202 Accepted` and a job ID. The client polls status later while the worker executes in the background. A single scheduler enqueues periodic jobs onto **the same queue** rather than executing heavy work inside the scheduling process itself.

```mermaid
flowchart LR
    U["Client / browser"] -->|"POST /jobs"| API["api: HTTP, port 8000"]
    API -->|"LPUSH job"| REDIS[("cache: Redis queue + status")]
    S["scheduler: every 20s"] -->|"LPUSH periodic job"| REDIS
    REDIS -->|"BRPOP"| W1["worker replica 1"]
    REDIS -->|"BRPOP"| W2["worker replica 2 if scaled"]
    W1 -->|"Write status"| REDIS
    W2 -->|"Write status"| REDIS
    API -->|"GET /jobs/id"| REDIS
    API -->|"HTTP 202 / status"| U
```

Key architectural point: **the HTTP service does not wait for the worker to finish a job**, and **the scheduler does not serve HTTP traffic**. All three share one queue system with appropriate access rules.

### Distinguishing the Four Components

| Component | Where does work come from? | Typical lifecycle | Needs host port published? |
|---|---|---|---|
| `api` | HTTP requests from clients | Long-running, returns fast responses | Often yes; lab binds `127.0.0.1` on Docker host. |
| `worker` | Queue/broker | Long-running, loops pulling and processing jobs | **No**; worker pulls jobs over internal network. |
| `scheduler` | Clock/schedule or time events | Long-running, enqueues periodic jobs | **No**; scheduler pushes jobs into queue. |
| `cache` / broker | Connections from api, worker, scheduler | Long-running, holds queues/state | **No** in the lab; services use internal DNS. |

A **one-off job** (such as a migration) has yet another lifecycle: it finishes and exits with code 0. Do not confuse long-running workers and schedulers with finite tasks that use `service_completed_successfully`.

## 2. Organizing Services in Docker Compose

Compose manages multiple services in one project, yet **each service has its own command, replica count, healthcheck, stop policy, and network set**. You do not need a separate Dockerfile per role if all three share the same runtime code.

Conceptual example:

```yaml
services:
  api:
    build: ./app
    command: ["python", "service.py", "api"]
    ports:
      - "127.0.0.1:8086:8000"

  worker:
    build: ./app
    command: ["python", "service.py", "worker"]

  scheduler:
    build: ./app
    command: ["python", "service.py", "scheduler"]
```

Even with the same `build: ./app`, the three services are **three distinct container/process roles**:

- `api` runs only the HTTP server loop.
- `worker` waits for and executes queued jobs.
- `scheduler` only decides **when to enqueue a job**, never executing job work itself.
- Each service can be updated or scaled independently as needed.

This snippet is not runnable yet because Redis, connection settings, and code are missing. Section 4 provides the full runnable setup.

### Do Not Use `depends_on` as a Queue

`depends_on` describes container startup order. It **does not pass jobs** from API to worker, guarantee the worker is ready to process, persist data, or perform retries. Those responsibilities belong to **the broker/queue and application logic**.

For example:

```yaml
depends_on:
  cache:
    condition: service_healthy
```

This makes worker/API/scheduler **wait for Redis to be healthy at startup**. If Redis disconnects later while services are already running, the application still needs error handling, retries, and reconnection.

## 3. Queue and Scheduling Options

A background-job system has several options:

| Solution | Best suited for | Watch out for |
|---|---|---|
| **Redis List + LPUSH/BRPOP** | Simple demos or non-critical jobs; clearly shows HTTP/worker separation. | `BRPOP` removes the job from the queue **before processing**; if a worker dies mid-job, the job can be lost. |
| **Redis Streams + consumer groups** | Tracking unacked jobs across multiple consumers. | Must implement `XACK`, pending handling, reclaiming, retries, and idempotency. |
| **RabbitMQ** | Message queuing with built-in acknowledgements/routing. | Requires broker management, durability, retry/dead-letter setup, and proper consumer config. |
| **Celery/RQ/Dramatiq** (ecosystem-dependent) | Using an established task queue framework instead of writing loops by hand. | Understand result backends, retry/ack/scheduling semantics, and broker compatibility. |
| **Cron / dedicated scheduler / CronJob** | Triggering periodic jobs by calendar time or schedule. | Must handle duplicate runs, timezones, missed runs, and result tracking. |

**The lab uses a Redis List to illustrate the architecture**, and does not claim exactly-once, at-least-once, or complete job recovery. Redis AOF persists **items still sitting in the queue**, but does not give `BRPOP` acknowledgements. Once the worker pops a job, it leaves the list. If the worker crashes before marking completion, you need separate recovery/requeue logic.

Also note that **the scheduler is a job producer**, not a job executor. Running the lab scheduler every 20 seconds simulates a **relative interval measured from process start**; it is **not** a wall-clock cron expression in local time and does not catch up on missed runs while the container was stopped.

## 4. Runnable Lab: Python API, Worker, Scheduler, and Redis

### 4.1. Directory Structure

Create a new project directory:

```text
tiered-jobs-lab/
├── compose.yaml
└── app/
    ├── Dockerfile
    ├── requirements.txt
    └── service.py
```

The lab does not require Python on the host; Docker Engine builds the Python image and runs it inside containers. On Docker Desktop or a remote Engine, confirm your Docker context and build context path.

### 4.2. `requirements.txt`

In `app/requirements.txt`:

```text
redis==5.2.1
```

The Redis Python client is required for services to talk to Redis. In real projects, manage lockfiles, image digests, and vulnerability scanning per policy. This lesson pins one dependency version to keep installs consistent.

### 4.3. Shared Dockerfile for All Three Roles

Contents of `app/Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN addgroup -S app && adduser -S app -G app
COPY --chown=app:app service.py ./

USER app
CMD ["python", "service.py", "api"]
```

The same image supports three modes:

```text
python service.py api
python service.py worker
python service.py scheduler
```

Compose overrides `CMD` via `command` on each service. Isolation comes from **separate running processes**, with no need for three identical Dockerfiles. The image runs Python under a non-root user. No runtime code bind mount is needed: source code is `COPY`ed into the image at build time for cleaner testing control.

### 4.4. `service.py` — Complete Lab Code

Contents of `app/service.py`:

```python
import json
import os
import signal
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redis import Redis, RedisError


REDIS_URL = os.environ.get("REDIS_URL", "redis://cache:6379/0")
QUEUE = "queue:jobs"
PORT = int(os.environ.get("PORT", "8000"))
SCHEDULE_SECONDS = int(os.environ.get("SCHEDULE_SECONDS", "20"))
stopping = threading.Event()

redis_client = Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=5,
)


def now():
    return datetime.now(timezone.utc).isoformat()


def enqueue(source):
    """Write status and push job onto the queue in a Redis transaction."""
    job_id = uuid.uuid4().hex
    record = {"id": job_id, "source": source}
    pipeline = redis_client.pipeline(transaction=True)
    pipeline.hset(
        f"job:{job_id}",
        mapping={"state": "queued", "source": source, "created_at": now()},
    )
    pipeline.expire(f"job:{job_id}", 86400)
    pipeline.lpush(QUEUE, json.dumps(record))
    pipeline.execute()
    print(f"[queue] enqueued id={job_id} source={source}", flush=True)
    return job_id


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, data):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/health":
            try:
                redis_client.ping()
                self.send_json(200, {"status": "ok"})
            except RedisError:
                self.send_json(503, {"status": "redis_unavailable"})
            return

        if path.startswith("/jobs/"):
            job_id = path[len("/jobs/"):]
            try:
                state = redis_client.hgetall(f"job:{job_id}")
            except RedisError:
                self.send_json(503, {"error": "redis_unavailable"})
                return
            if not state:
                self.send_json(404, {"error": "job_not_found"})
            else:
                self.send_json(200, {"id": job_id, **state})
            return

        self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/jobs":
            self.send_json(404, {"error": "not_found"})
            return
        try:
            job_id = enqueue("http")
        except RedisError:
            self.send_json(503, {"error": "redis_unavailable"})
            return

        # API only acknowledges receipt; it does not process the job here.
        self.send_json(202, {"id": job_id, "state": "queued"})


def run_api():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def shutdown_api(signum, frame):
        print(f"[api] signal={signum}; stopping HTTP", flush=True)
        # shutdown() must be called from a different thread than serve_forever().
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, shutdown_api)
    signal.signal(signal.SIGINT, shutdown_api)

    print(f"[api] listening on 0.0.0.0:{PORT}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        print("[api] stopped", flush=True)


def request_stop(signum, frame):
    print(f"[process] signal={signum}; will stop", flush=True)
    stopping.set()


def run_worker():
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    print("[worker] started; waiting for queue", flush=True)

    while not stopping.is_set():
        try:
            item = redis_client.brpop(QUEUE, timeout=2)
        except RedisError as exc:
            print(f"[worker] redis unavailable: {type(exc).__name__}", flush=True)
            time.sleep(2)
            continue

        if item is None:
            continue

        job_id = None
        try:
            job = json.loads(item[1])
            job_id = job["id"]
            redis_client.hset(f"job:{job_id}", "state", "running")
            print(f"[worker] start id={job_id} source={job['source']}", flush=True)

            # Simulate a 5-second background job.
            time.sleep(5)

            redis_client.hset(
                f"job:{job_id}",
                mapping={"state": "done", "finished_at": now()},
            )
            print(f"[worker] done id={job_id}", flush=True)
        except Exception as exc:
            print(f"[worker] failed: {type(exc).__name__}", flush=True)
            if job_id:
                try:
                    redis_client.hset(f"job:{job_id}", "state", "failed")
                except RedisError:
                    pass

    print("[worker] shutdown complete", flush=True)


def run_scheduler():
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    if SCHEDULE_SECONDS < 1:
        raise ValueError("SCHEDULE_SECONDS must be positive")

    next_run = time.monotonic() + SCHEDULE_SECONDS
    print(f"[scheduler] interval={SCHEDULE_SECONDS}s", flush=True)

    while not stopping.is_set():
        if time.monotonic() >= next_run:
            try:
                enqueue("periodic")
            except RedisError as exc:
                print(
                    f"[scheduler] redis unavailable: {type(exc).__name__}",
                    flush=True,
                )
            next_run = time.monotonic() + SCHEDULE_SECONDS
        time.sleep(0.5)

    print("[scheduler] shutdown complete", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "api"
    if mode == "api":
        run_api()
    elif mode == "worker":
        run_worker()
    elif mode == "scheduler":
        run_scheduler()
    else:
        raise SystemExit(f"Unknown mode: {mode}")
```

The code stays concise so **role boundaries** stand out clearly:

- `POST /jobs` only calls `enqueue("http")` and returns `202`. It never runs `time.sleep(5)`.
- `GET /jobs/<id>` reads `queued`, `running`, `done`, or `failed` status from Redis.
- `worker` runs a `BRPOP` loop, processes each job for 5 seconds, updates status, and loops back to the queue.
- `scheduler` uses `time.monotonic()` to enqueue a job with `source=periodic` on a relative interval. `worker` handles both job sources identically.
- `api` exposes `/health` checking Redis connectivity so Compose healthchecks reflect technical readiness.
- `worker` and `scheduler` trap `SIGTERM`, stop accepting/creating new jobs, and exit. If a signal arrives mid-job, the worker finishes the active job before exiting the loop.

**Technical limitation of the lab:** Redis List + `BRPOP` **has no acknowledgement step**. If the worker is killed after popping but before setting `done`, the job is no longer in the queue to re-run. `state=running` remains in the hash without automatically recovering into work. Critical jobs need a broker/queue framework with proper recovery logic.

## 5. Complete `compose.yaml`

In the `tiered-jobs-lab` root, create `compose.yaml`:

```yaml
name: tiered-jobs-lab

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

  api:
    build:
      context: ./app
      dockerfile: Dockerfile
    command: ["python", "service.py", "api"]
    environment:
      REDIS_URL: redis://cache:6379/0
      PORT: "8000"
    ports:
      - "127.0.0.1:${API_PORT:-8086}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
    stop_grace_period: 10s
    networks:
      - frontend_net
      - backend_net

  worker:
    build:
      context: ./app
      dockerfile: Dockerfile
    command: ["python", "service.py", "worker"]
    environment:
      REDIS_URL: redis://cache:6379/0
    depends_on:
      cache:
        condition: service_healthy
    stop_grace_period: 20s
    networks:
      - backend_net

  scheduler:
    build:
      context: ./app
      dockerfile: Dockerfile
    command: ["python", "service.py", "scheduler"]
    environment:
      REDIS_URL: redis://cache:6379/0
      SCHEDULE_SECONDS: "20"
    depends_on:
      cache:
        condition: service_healthy
    stop_grace_period: 10s
    networks:
      - backend_net

volumes:
  redis_data:

networks:
  frontend_net:
  backend_net:
```

**Compose does not create queues or schedules automatically:** the YAML creates and launches the processes; enqueue/consume/schedule logic lives in `service.py`. Stopping `scheduler` lets `worker` continue processing HTTP jobs; stopping `worker` lets `api` keep enqueuing jobs as long as Redis is running.

### Role of Key Fields

| Field / setting | Effect | Notes |
|---|---|---|
| `build.context: ./app` | All three Python processes build from one source tree. | Services reuse build cache; real systems distribute a single tested image by tag/digest. |
| `command: ... api/worker/scheduler` | Selects the container's **process role**. | Avoid running an HTTP listener and cron loop inside the same process. |
| `cache.healthcheck` and `depends_on: service_healthy` | Waits for Redis PING before starting the other processes. | Does not guarantee Redis stays healthy after startup. |
| `frontend_net` / `backend_net` | `api` sits on both; `worker`, `scheduler`, and Redis sit only on `backend_net`. | Networks do not replace authentication/secrets. |
| `127.0.0.1:8086:8000` | Host hits API on 8086; inside container API listens on 8000. | With a remote Engine, `127.0.0.1` is the Docker host, not necessarily the CLI laptop. |
| No `ports` on `worker`/`scheduler`/`cache` | None need host HTTP or broker exposure to work. | Services on `backend_net` still reach `cache:6379`. |
| `redis_data:/data` and `appendonly yes` | Redis persists AOF on a named volume across recreates. | AOF does not create acknowledgements for jobs already popped via `BRPOP`. |
| `stop_grace_period: 20s` on `worker` | Gives the 5-second active job room to finish on `SIGTERM`. | Longer real jobs need timeouts/checkpoints rather than raising grace indefinitely. |
| `SCHEDULE_SECONDS: "20"` | Scheduler enqueues a job on a 20-second interval in the lab. | Not a wall-clock cron, no catch-up, no leader election. |

Three services share `build`; Compose can reuse build cache across identical contexts. Production pipelines typically build **one versioned image** and deploy that same artifact across roles so roles never drift onto mismatched code.

## 6. Starting Up and Observing from HTTP to Worker

### 6.1. Validating Config and Bringing Up the Stack

In the directory containing `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up --build -d
docker compose ps --all
```

Inspect logs:

```bash
docker compose logs --tail=50 cache
docker compose logs --tail=50 api
docker compose logs --tail=50 worker
docker compose logs --tail=50 scheduler
```

When services run cleanly, expect:

- Redis passes its healthcheck and reports healthy.
- API listens on port 8000, and its HTTP healthcheck reaches `/health`.
- Worker logs `[worker] started; waiting for queue`.
- Scheduler logs `[scheduler] interval=20s` and enqueues a job after ~20 seconds.
- Worker/scheduler **have no HTTP healthcheck**; a `running` container only proves the process exists, not that jobs are being processed successfully.

First-time builds downloading dependencies from the Internet can take longer than subsequent runs. `docker compose up --build -d` is not a business test; run the checks below.

### 6.2. Calling the HTTP API and Getting a Job ID

From the Docker host:

```bash
curl -i http://127.0.0.1:8086/health
curl -i -X POST http://127.0.0.1:8086/jobs
```

Representative `POST /jobs` output:

```json
{
  "id": "e6f7a8b9c0d142fca8b9a1c2d3e4f567",
  "state": "queued"
}
```

The ID above **is only an example**; each request generates a new UUID. `HTTP 202 Accepted` means the API enqueued the job in Redis, **not** that the job has finished.

On PowerShell, if `curl` is aliased to something other than the curl binary, use `curl.exe` or an equivalent HTTP cmdlet. If running on a remote Docker Engine bound to Engine `127.0.0.1`, run the test from that Docker host or set up proper access—never expose ports to LAN/Internet just to test a lab.

### 6.3. Checking Job Status

Replace `JOB_ID` with the actual ID from the response:

```bash
curl http://127.0.0.1:8086/jobs/JOB_ID
```

Output varies with timing:

```json
{
  "id": "e6f7a8b9c0d142fca8b9a1c2d3e4f567",
  "state": "done",
  "source": "http",
  "created_at": "2026-01-01T00:00:00+00:00",
  "finished_at": "2026-01-01T00:00:05+00:00"
}
```

Timestamps are examples of ISO 8601 UTC formatting. Immediately after `POST`, state is usually `queued` or `running`; after ~5 seconds of worker processing, state becomes `done` if no error occurred.

Watch logs directly:

```bash
docker compose logs --timestamps --tail=100 worker
docker compose logs --timestamps --tail=100 api
```

Expect `[queue] enqueued ... source=http` in API logs and `[worker] start/done ... source=http` in worker logs. This confirms two decoupled processes: API **accepts work**, worker **executes work**.

### 6.4. Observing Periodic Jobs

Wait at least one `SCHEDULE_SECONDS=20` cycle, then inspect:

```bash
docker compose logs --timestamps --tail=100 scheduler
docker compose logs --timestamps --tail=100 worker
```

Expected scheduler logs:

```text
[scheduler] interval=20s
[queue] enqueued id=... source=periodic
```

Expected worker logs:

```text
[worker] start id=... source=periodic
[worker] done id=...
```

**The scheduler only enqueues**; it opens no HTTP listener and never executes the job's `time.sleep(5)`. When both HTTP and periodic jobs sit in the queue together, the worker drains them in queue order (`LPUSH` + `BRPOP` forms a simple FIFO queue).

Do not assume the scheduler fires at "an exact 20.000-second mark": the code polls a monotonic clock every 0.5 seconds, and enqueueing can be delayed by CPU, network, or Redis. When the container restarts, the interval starts over with no catch-up for missed ticks.

## 7. Scaling Workers Independently of API and Scheduler

A major payoff of this architecture is **scaling the job-processing tier independently**. In the lab, `worker` publishes no ports, sets no fixed `container_name`, and pulls work solely from Redis, so you can scale replicas via:

```bash
docker compose up -d --scale worker=3
docker compose ps --all
docker compose logs --tail=100 worker
```

Three `worker` containers now `BRPOP` from the queue. Each Redis List item is popped by **only one consumer** at a time, allowing multiple workers to run distinct jobs in parallel.

What **does not change**:

- The API can stay at one container and continue responding quickly.
- The scheduler must stay at **one instance** in this lab.
- Redis holds the project's shared queue—do not create three separate queues just because workers scaled.
- Workers address `cache` via DNS on `backend_net`, independent of container IPs.

### Scaling Does Not Replace Resource Control

If three workers run CPU- or I/O-heavy jobs simultaneously, the Docker host can run out of resources. In real systems, measure throughput, queue depth, latency, memory, bounded concurrency, and DB/broker limits rather than blindly scaling up. Adding workers also raises connection counts to Redis/databases and increases contention.

`docker compose up --scale worker=3` scales only the service meant to run multiple replicas; **never scale `scheduler` alongside it**. And never set `container_name: worker` on a service you plan to scale to multiple replicas.

### Why Not Scale `scheduler` Like `worker`?

If you run:

```bash
docker compose up -d --scale scheduler=2
```

**two independent scheduler processes** enqueue jobs every 20 seconds. Without coordination, the same periodic task gets enqueued **twice** (or more if scaled further). The lab has **no leader election, distributed lock, or unique schedule ID**, so never treat `--scale scheduler=2` as a way to make schedules highly available.

Running HA schedulers in production requires ensuring only one leader fires each schedule—using time-bounded leases/locks or atomic job deduplication, plus proper failover policies. A simple Redis lock (`SET key value NX EX`) reduces duplicates in basic cases, yet **does not completely solve** split-brain, lock expiry mid-execution, clock skew, retries, or exactly-once guarantees.

## 8. Two-Way Verification by Stopping Each Role

This exercise shows the services are genuinely decoupled.

### 8.1. Stop `worker`: API Still Accepts Jobs

In the lab environment:

```bash
docker compose stop worker
docker compose ps --all
curl -i -X POST http://127.0.0.1:8086/jobs
```

While Redis is healthy, the API still returns `202` and pushes new jobs onto the queue. With **no worker running**, job state stays `queued` until a worker returns. `scheduler` also keeps adding periodic jobs to the queue.

Start the worker back up:

```bash
docker compose start worker
docker compose logs --tail=100 worker
```

The worker pops and drains the backlog. If you previously scaled to 3 workers, stop/start by service name affects that service's containers per CLI rules; check `ps --all` to verify each replica's state.

**Limitation:** A surviving queue does not mean infinite capacity. If the worker stays stopped too long, backlog grows and Redis consumes RAM/disk; real systems need queue-depth monitoring, retention limits, quotas, and alerts.

### 8.2. Stop `scheduler`: HTTP Jobs Still Process

```bash
docker compose stop scheduler
curl -i -X POST http://127.0.0.1:8086/jobs
docker compose logs --tail=100 worker
```

The worker keeps pulling jobs from the API because it **does not depend on the scheduler**. This proves scheduler and worker have distinct jobs: scheduler creates scheduled tasks, worker executes tasks.

Start the scheduler again:

```bash
docker compose start scheduler
```

The 20-second timer restarts from when the new process boots; there is no catch-up logic for runs missed while stopped.

### 8.3. Stop `api`: Scheduler and Worker Still Run

```bash
docker compose stop api
docker compose ps --all
docker compose logs --tail=100 scheduler worker
```

HTTP intake is down, yet Redis, scheduler, and worker keep running. Scheduler keeps enqueueing periodic jobs; worker keeps draining the queue. When ready:

```bash
docker compose start api
```

**In real systems**, some jobs may depend on data/credentials from the API, database, or external services; configure dependencies, retries, and access control explicitly. The lab deliberately uses a single shared Redis queue to highlight process boundaries.

## 9. Distinguishing Queue Persistence from Job Completion Guarantees

Do not overlook this section when taking patterns to production.

### 9.1. What Do AOF and a Named Volume Provide?

In `compose.yaml`:

```yaml
cache:
  image: redis:7-alpine
  command: ["redis-server", "--appendonly", "yes"]
  volumes:
    - redis_data:/data
```

Redis writes to storage backed by the `redis_data` named volume. When `docker compose down` stops containers and `up -d` recreates them, AOF/volume can **restore jobs and statuses that were persisted in Redis**.

However, **AOF and volumes are not full backups and do not eliminate every data-loss window**; understand `fsync` policies and recovery rules. In the lab, `down --volumes` removes the Redis volume, wiping the queue and job statuses.

### 9.2. `BRPOP` Has an Unacknowledged Processing Gap

```mermaid
sequenceDiagram
    participant R as Redis List
    participant W as Worker
    participant S as Status hash
    R-->>W: BRPOP pops job and deletes it from list
    W->>S: state=running
    Note over W: Worker runs 5-second task
    alt Completed
        W->>S: state=done
    else Crash/SIGKILL
        Note over W,S: Job is gone from list; state may stay stuck in running
    end
```

Because `BRPOP` **removes the item from the list on read**, a worker dying mid-execution leaves unfinished work while the queue has nothing left to hand to another worker. In this example, the status hash also has a 24-hour TTL, so even the trace is not permanent history.

For higher reliability, consider:

- A broker/framework with **post-processing acknowledgements**, retries, dead-letter queues, and recovery.
- Redis Streams with `XREADGROUP`, `XACK`, and pending recovery via `XAUTOCLAIM` or an equivalent strategy.
- **Idempotency keys** so re-running a job does not send duplicate emails, double-charge, or create duplicate orders.
- **Retry limits and backoff**, timeouts, and transient vs. permanent error classification.
- Durable job/state tables, queue observability, and reconciliation for stuck jobs.
- A transactional outbox if business database updates and event publishing must not drift apart.

At-least-once queues allow **jobs to be re-executed** in failure scenarios, making idempotency essential. **Never claim exactly-once just by adding Redis, a volume, or `depends_on`.**

### 9.3. HTTP 202 Does Not Mean Processing Succeeded

The API returns `202 Accepted` once Redis accepts the job. Callers must check the job ID status or receive a dedicated callback/webhook. Production requires result TTL policies, authorization checks on querying job IDs, rate limiting, auditing, and flood protection.

The lab's `failed` status only records errors caught by the worker; **it does not retry automatically**. If Redis is unreachable when updating status, stored state may not match reality. Never use this lab directly for billing/payments or critical workflows without proper reliability guarantees.

## 10. Graceful Shutdown for API, Worker, and Scheduler

Each role has distinct shutdown requirements:

| Role | What to do on `SIGTERM` | Key detail |
|---|---|---|
| **API** | Stop accepting new requests; finish short in-flight requests. | Never return `202` if enqueue failed; never hold HTTP sockets open for background jobs. |
| **Worker** | Stop claiming new jobs; finish or checkpoint/requeue the active job. | Grace period must fit job execution time or ack/retry design. |
| **Scheduler** | Stop emitting new jobs; persist scheduler state if needed. | Avoid duplicate enqueues on restart/failover; define clear schedule semantics. |
| **Redis/broker** | Flush data per config and exit cleanly per image lifecycle. | Do not `kill -9` casually or delete volumes holding data to preserve. |

In the lab, the worker sleeps 5 seconds per job and has `stop_grace_period: 20s`, so `docker compose stop worker` gives it time to finish the current job before exiting. **Never assume a 20-second grace period guarantees arbitrary or runaway jobs finish.**

`api` registers a `SIGTERM` handler calling `server.shutdown()` on another thread to avoid deadlocking the HTTP server loop. `scheduler` and `worker` use a signal handler setting `stopping`. In standard Compose operations, Docker stops services depending on Redis before stopping Redis per `depends_on`, giving them a chance to write final statuses.

If a service starts via a shell wrapper that does not forward signals, the application may never receive `SIGTERM`. The lab launches Python directly in `command` and uses exec form in `Dockerfile` so signals reach the app process. When spawning child processes, consider `init: true` or a supervisor that forwards signals and reaps zombies properly.

## 11. Real Schedulers: Cron, Timezones, Catch-Up, and Deduplication

A loop like `SCHEDULE_SECONDS=20` demonstrates an **interval**, not "run at 02:00 every day". Real schedules must address:

- **Timezones**: is 02:00 UTC or a business timezone? Daylight Saving Time (DST) can cause a local wall-clock time to repeat or not exist.
- **Missed runs**: if the scheduler is down for 3 hours, should three missed jobs be backfilled or coalesced into one?
- **Overlapping jobs**: if the previous run is still executing, does the next tick run concurrently, skip, or queue?
- **Deduplication**: multiple scheduler replicas may trigger the same tick; you need locks or unique job keys.
- **Wall clock vs. monotonic**: `time.monotonic()` works well for measuring in-process intervals; calendar cron needs a controlled wall clock and timezone.
- **Ownership**: who owns the schedule—a scheduler container, CI, orchestration platform, or centralized scheduling service?
- **Audit/monitoring**: visibility into which schedules ran, which jobs were emitted, and which succeeded or were missed.

Practical options:

| Requirement | Appropriate setup |
|---|---|
| Simple dev/test needing one periodic job | A single `scheduler` container like this lab, kept at replica 1. |
| App already using a task queue framework | Built-in scheduler (e.g., Celery Beat) ensuring only one active scheduler. |
| Kubernetes infrastructure | `CronJob` or dedicated controller with concurrency and history policies. |
| Precise enterprise schedules across environments | Managed/centralized scheduler with dedupe, audit, and access controls. |
| HA multi-scheduler setup | Leader election/lease or distributed lock with fencing, unique schedule IDs, and idempotent jobs. |

Compose **does not provide a full HA cron orchestrator** merely by declaring a `scheduler` service. If a container is stopped, nothing runs schedules or backfills missed ticks unless your application implements that logic.

## 12. Networks, Secrets, and Access Control by Tier

### 12.1. Networks Isolate Connectivity Scope

The lab stack declares:

```yaml
networks:
  frontend_net:
  backend_net:
```

- `api` sits on both networks so it can later connect to a frontend/reverse proxy on `frontend_net` while reaching Redis on `backend_net`.
- `worker`, `scheduler`, and `cache` sit only on `backend_net`.
- Worker, scheduler, and Redis need no host ports. Roles reach Redis at **`cache:6379`**.

**Note:** This lab has no separate frontend/reverse-proxy service yet; `frontend_net` shows where the architecture extends. Network separation reduces unnecessary direct connections, yet **does not replace authentication, TLS, firewalls, or secrets**.

### 12.2. Unauthenticated Redis Fits Only Isolated Labs

Redis in this example has no ACL/password configured. It publishes **no host port**, yet every container on `backend_net` can connect to Redis. Real systems require auth/authorization, secure credentials, and transport protection suited to the environment—never ship unauthenticated `redis://cache:6379/0` to production.

If using Compose `secrets:`:

- Grant secrets only to roles that truly need them.
- Never put passwords/tokens in logs or job payloads.
- Avoid passing secrets via environment variables when file/secret-store injection is available.
- Protect host source files if secrets are file-backed; local Compose does not encrypt them by default.
- Never put secrets into Dockerfiles, Git, or image build layers.

### 12.3. Job Payloads Can Also Be Sensitive

Even on an internal queue, job payloads can carry emails, customer IDs, addresses, or sensitive records. The lab only stores `id` and `source`, keeping real user data out of Redis. For real jobs, consider passing **resource references** instead of payloads full of secrets, capping retention, and restricting who can query job status over HTTP.

## 13. Using Profiles and a Shared Image During Development

Sometimes you only need API + worker without the scheduler. You can add:

```yaml
services:
  scheduler:
    # Keep remaining scheduler fields from the lab file.
    profiles: ["periodic"]
```

This snippet is an **illustrative partial edit**, not a full service definition. With a profile:

```bash
# By default, omit scheduler when starting a clean project.
docker compose up -d

# Include scheduler when testing periodic tasks.
docker compose --profile periodic up -d
```

**Do not confuse profiles with stopping old containers:** if `scheduler` was already running earlier, running `up -d` without the profile does not automatically stop or remove `scheduler`; check `ps --all` and stop/remove it explicitly.

In real build/release workflows, deploy **one application image** with the same version/digest across the three commands. That keeps API and worker aligned on job schemas; however, during upgrades, maintain **backward compatibility between job producers and consumers** across rolling deployments so old queued payloads do not break new workers.

## 14. Integration Testing and CI for a Multi-Tier Stack

A meaningful test does not call `/health` and declare success. It verifies the **end-to-end flow**:

1. Stand up Redis, API, worker, and scheduler with a dedicated project name.
2. Wait for Redis/API healthchecks; verify worker started.
3. Send `POST /jobs` and capture the job ID.
4. Poll `GET /jobs/<id>` with a **bounded timeout** until `state=done`; fail on `failed` or timeout.
5. Inspect logs or metrics to confirm the worker processed it—not just that the API enqueued it.
6. Verify a `source=periodic` job emitted by `scheduler` completes when the interval fires, if schedules are under test.
7. Collect `ps --all` and `logs` on failure; clean up even if tests fail.

Starter command example:

```bash
docker compose -p ci-jobs-lab config --quiet
docker compose -p ci-jobs-lab up --build -d
docker compose -p ci-jobs-lab ps --all
curl -i -X POST http://127.0.0.1:8086/jobs
```

This is a **skeleton**, not a complete automated pipeline because the ID must be parsed from JSON and polled in a bounded loop. Real CI needs scripts/test frameworks parsing JSON, asserting `state=done`, and exiting non-zero on failure. Never use a fixed `sleep 60` in place of readiness checks or startup synchronization.

Compose CLI supports `docker compose up --wait` to wait for services to reach **running/healthy** per healthchecks. However, `worker` and `scheduler` in the lab **have no dedicated healthchecks**, so `running` does not prove jobs are being processed. Only an enqueue → done test proves the actual pipeline.

### Parallel CI Jobs and Host Ports

If two CI jobs on the same Docker Engine both publish `127.0.0.1:8086`, they **collide on the host port** despite different `-p` names. Assign a unique `API_PORT` per job, let Compose pick an ephemeral host port and query it with `docker compose port`, or run tests from inside a container on the network without publishing host ports.

Unique project names also isolate networks and named volumes per job. For CI with strictly isolated test data, decide explicitly whether teardown deletes **only that test project's volume** or keeps it for debugging. Never run `down --volumes` on production projects or shared environments holding data to keep.

### Cleanup When Tests Fail

A trailing `docker compose down` in a shell sequence **is not guaranteed to run** if the runner aborts immediately when a test fails. Use CI `finally`, `after_script`, or guaranteed teardown hooks. Store logs carefully without leaking credentials or sensitive payloads.

## 15. Troubleshooting by Symptom

| Symptom | Causes to check | How to verify |
|---|---|---|
| `POST /jobs` returns 503 | API cannot connect to Redis, Redis unavailable, or network error. | `logs api cache`, `ps`, `/health`, `backend_net`. |
| API returns 202 yet job stays `queued` | Worker stopped, cannot reach queue, or large backlog. | `ps --all`, `logs worker`, worker count, queue length. |
| Job stays `running` indefinitely | Worker crashed after `BRPOP`, failed updating status, or hung job. | `logs worker`, Redis status/queue; implement recovery/ack. |
| No `source=periodic` jobs appear | Scheduler not started, stopped, or 20s interval not elapsed. | `logs scheduler`, `ps --all`, `SCHEDULE_SECONDS`. |
| Periodic jobs fire multiple times | Multiple scheduler replicas or multiple projects sharing one Redis. | Check scheduler process count and broker/lock setup. |
| Scaling worker hits container name conflict | Hardcoded `container_name` or exclusive resource. | Remove `container_name`; keep workers stateless with externalized state. |
| Worker killed mid-job | Grace period too short, process didn't get SIGTERM, or job too long. | `stop_grace_period`, signal logs, job timeout/ACK. |
| Redis healthy yet API fails | Wrong `REDIS_URL`, credentials, role, network, or app bug. | `logs api`, non-secret env, service DNS; healthchecks don't cover all functionality. |
| Redis loses queue after recreate | Wrong volume, `down --volumes`, AOF disabled/unflushed, or project changed. | Check `redis_data`, project name, logs/volumes, and backups. |
| HTTP port unreachable from laptop | Remote Docker Engine, bound to host loopback, or wrong `API_PORT`. | `docker context show`, `docker compose port api 8000`, publishing host. |
| API runs jobs inline, slowing requests | Background worker not actually decoupled. | Profile request latency, inspect enqueue path and worker logs. |
| Worker re-running a job causes double effects | Queue/retry lacks idempotency. | Add job IDs/unique keys, transactions, and side-effect guards. |

Baseline diagnostic commands:

```bash
docker compose config --quiet
docker compose ps --all
docker compose logs --timestamps --tail=100 api
docker compose logs --timestamps --tail=100 worker
docker compose logs --timestamps --tail=100 scheduler
docker compose logs --timestamps --tail=100 cache

docker compose exec cache redis-cli LLEN queue:jobs
docker compose exec cache redis-cli INFO persistence
docker compose port api 8000
docker context show
```

`LLEN queue:jobs` reports **how many jobs have not yet been popped from the list**, not total running, done, or failed jobs. In the lab, each job's status also resides in Redis hash `job:<id>`. Never dump all Redis keys or real payloads into public logs/issues.

If `api`/`cache` containers are not running, `docker compose exec` cannot run; resolve `up --build -d`, image, healthcheck, network, or volume issues first. If Compose config is valid yet the app fails, read application tracebacks/logs—do not immediately wipe queues or volumes.

## 16. Production Worker/Scheduler Design Checklist

| Question | Required design choice |
|---|---|
| How fast must HTTP respond? | Enqueue fast, return `202 Accepted` + job ID; never hold HTTP requests for long tasks. |
| Can a job execute more than once? | Idempotency keys, unique constraints, transactional side effects, or clear processing contracts. |
| What if a worker dies mid-job? | Post-processing ACK/requeue/pending claim, retries, and dead-lettering for your chosen queue. |
| How many concurrent jobs per worker? | Bounded concurrency sized to CPU/RAM/I/O and broker/DB capacity. |
| Can multiple schedulers run? | Leader election/leases, schedule deduplication, and failover handling. |
| What happens to missed ticks? | Define catch-up, skip, or coalescing rules and timezone-aware schedules. |
| Do payloads contain sensitive data? | Broker read permissions, TTLs, encryption where appropriate, secret stores, and audits. |
| How durable must the queue be? | Volumes, persistence settings, backup/restore, and ack semantics. |
| How do active jobs behave on worker stop? | `SIGTERM` handling, drain, timeouts, checkpoints/acks, or safe retries. |
| Do skewed API/worker versions coexist? | Payload schema versioning, backward compatibility, and phased rollouts. |
| How are backlogs detected? | Queue depth, oldest-job age, throughput, success/failure rates, stuck jobs, and alerts. |
| What does CI verify? | Enqueue → worker done, scheduler job creation, timeouts, and project-scoped cleanup. |

**Rule:** Scaling workers, adding restart policies, or adding healthchecks does not create a reliable queue system by itself. Reliability lives in the **dequeue–ack–retry–idempotency protocol**, durable storage, and tested recovery workflows.

## 17. Practice Exercises and Self-Check Questions

**Exercise 1 — Separating roles.** Why shouldn't a 40-second task run directly inside an HTTP handler? Distinguish the responsibilities of `api`, `worker`, and `scheduler` in the lab.

**Exercise 2 — Reading Compose.** Which service publishes a host port? Which services publish **no** ports yet still reach Redis? What are the roles of `backend_net` and `frontend_net`?

**Exercise 3 — Tracing an HTTP job.** Send `POST /jobs`, record the ID, call `GET /jobs/<id>`, and inspect worker logs. When does the API return `202`? When does the job reach `done`?

**Exercise 4 — Periodic jobs.** Why does `scheduler` log `source=periodic` even with no HTTP client calling? Why is `worker` still the component doing the actual work?

**Exercise 5 — Stopping `worker`.** Run `docker compose stop worker` and submit two HTTP jobs. What status appears while no worker runs? What happens when you `start worker` again?

**Exercise 6 — Stopping `scheduler`.** Stop only `scheduler` while keeping `api` and `worker` up. Why do HTTP jobs still finish? Are missed scheduled ticks automatically backfilled?

**Exercise 7 — Scaling `worker`.** Run `--scale worker=3` and submit several jobs. What changes about concurrency? Why must you omit a fixed `container_name` on `worker`?

**Exercise 8 — Scaling `scheduler`.** Predict what happens with `--scale scheduler=2`. List at least three mechanisms needed in production to prevent duplicate periodic scheduling.

**Exercise 9 — `BRPOP` risk.** When Redis pops a job and the worker receives `SIGKILL` before finishing, is the job still in the list? Do AOF/named volumes put it back on the queue automatically? How would you upgrade this?

**Exercise 10 — Idempotency.** An email-sending or transaction-updating job may run twice under retries. Why are job IDs, unique constraints, and side-effect tracking necessary?

**Exercise 11 — Graceful shutdown.** In the lab the worker sleeps 5 seconds per job and `stop_grace_period` is 20 seconds. Explain why `stop` usually lets the active job finish, and what happens if a real task takes 3 minutes.

**Exercise 12 — Healthchecks and dependencies.** Does a healthy Redis guarantee every job processes properly? Why doesn't `depends_on: service_healthy` replace worker retry/reconnect logic after startup?

**Exercise 13 — Wall-clock scheduling.** If a task must run at 02:00 daily in a business timezone, why is `time.monotonic() + 20` insufficient? What decisions are needed for timezones, DST, missed runs, and overlaps?

**Exercise 14 — Persistent data.** With a job `queued`, run `docker compose down` and `up -d`. What do Redis AOF and the named volume preserve? Why can a job already popped by `BRPOP` before finishing still be lost?

**Exercise 15 — Security.** A team wants to put API tokens and full customer payloads into the queue as JSON and let every container attach to the broker. Identify the risks and how to restrict permissions, minimize sensitive payloads, and protect secrets.

**Exercise 16 — CI integration.** Design a test submitting a job to the API and polling until `done` with a timeout. How should CI report errors and collect logs if the worker never processes it? How should cleanup work when multiple jobs run in parallel?

### Cleaning Up the Lab

Inside `tiered-jobs-lab` on the right Docker context:

```bash
docker compose down
```

By default, `down` stops and removes Compose-managed containers and networks while **preserving named volume `redis_data`**. On restart, Redis recovers AOF and volume state. **Do not run `down --volumes` just to fix queue/worker bugs**, as that deletes test data you may want to keep.

Once you are done with the lab and sure Redis data is no longer needed, delete volumes deliberately for the exact project after verifying backups/recovery logs.

## 18. Key Takeaways

- **API receives and enqueues; worker processes; scheduler creates scheduled jobs.** The three roles belong in separate Compose services/processes rather than overloading HTTP handlers with heavy work.
- **Scale `worker` independently**, and never scale `scheduler` without coordination. The lab's single scheduler does not replace leader election, idempotency, or dedicated cron systems.
- **Redis List + `BRPOP` is a simple demo**: AOF/volumes persist data still in Redis, but do not protect jobs already popped and unacked. Critical jobs require proper ACK/retry/recovery semantics.
- **Networks, healthchecks, `depends_on`, `stop_grace_period`, and secrets serve distinct purposes.** Avoid unnecessary port publishing, keep credentials out of payloads, and handle `SIGTERM`/graceful draining explicitly.
- **Test the full path**: HTTP 202 → queue → worker → `done` status; monitor backlog, failures, duplicate schedules, and project-scoped cleanup in CI.
