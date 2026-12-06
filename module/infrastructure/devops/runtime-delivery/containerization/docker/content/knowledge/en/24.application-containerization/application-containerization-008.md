# Background Tasks, Schedules, and Job Handling on Container Stop

Containerized applications do far more than answer HTTP requests. They send queued emails, render PDF reports, process images, synchronize data, scan payment expirations, run periodic tasks, or execute one-off migrations. These workloads **do not share the same lifecycle** as an HTTP server. Failing to separate them causes subtle bugs during deploys or container stops: interrupted jobs, duplicate emails, cron jobs firing three times after scaling, premature queue ACKs, or dead background processes inside containers still reporting `running`.

In the **Application Containerization** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this lesson focuses on designing and operating **background workers**, **scheduled jobs**, and **one-off jobs** on Docker Engine and Compose. It connects image/container architecture, Dockerfiles, BuildKit, networking, volumes, healthchecks, resource limits, and security to critical operational requirements: **clean startup, safe job claiming, graceful shutdown, recovery, and duplicate prevention**.

**Core principle:** Docker manages the lifecycle of **containers and processes**—it does not guarantee the correctness of **business jobs**. Applications and queues/schedulers must jointly define when a job is claimed, completed, acknowledged, and safely retried.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **HTTP services**, **background workers**, **schedulers**, **one-off jobs**, and **batch containers**.
2. Pick the right process model: one primary responsibility per container; distinguish `CMD`, `ENTRYPOINT`, `docker compose up`, `run`, and `exec`.
3. Describe the shutdown sequence `SIGTERM` → stop claiming new jobs → finish or release in-flight jobs → exit before the grace period expires.
4. Explain differences among `docker stop`, `docker kill`, restart policies, healthchecks, and application-level self-recovery.
5. Recognize pitfalls with `sh -c "worker &"`, PID 1, signal forwarding, and zombie processes; apply exec form or `init: true` where appropriate.
6. Design ACKs/leases, visibility timeouts, retry/backoff, idempotency keys, and dead-letter policies aligned with queue semantics.
7. Contrast scheduling **outside Docker** (host cron/CI/scheduler) with cron **inside a container**, including multi-replica scaling impact.
8. Run a self-contained Python + SQLite volume lab: enqueue, process, stop gracefully, restart, and recover interrupted jobs.
9. Inspect logs, exit codes, OOM events, health status, CPU/RAM usage, and durable state without leaking secrets.
10. Identify lab limitations and pick appropriate tooling for multi-node production databases and message brokers.

## 1. Classify Workloads Before Writing a Dockerfile

| Workload Type | Trigger | Expected Lifecycle | Examples |
| --- | --- | --- | --- |
| **HTTP/API server** | Incoming client request | Long-running, concurrent serving | REST API, website |
| **Background worker** | Queued jobs or task polling | Long-running, waiting for new jobs | Email delivery, image resizing |
| **Scheduled job** | Time trigger from a scheduler | Usually runs once and exits | Hourly data aggregation |
| **One-off job** | Intentional operator/pipeline trigger | Runs to completion and exits with status | Database migration, one-time import |
| **Batch job** | Input dataset or job ticket | Exits after finishing batch | ETL, daily report export |
| **Event consumer** | Stream of broker events | Long-running with offsets/ACKs | Kafka/RabbitMQ consumer |

One codebase can run across **multiple roles**, such as web and worker sharing an image while overriding `command`. What matters is ensuring each role's main process, scaling behavior, healthcheck, and shutdown semantics match its job.

### 1.1. Should a Job Run Inside an HTTP Request?

Suppose a user requests a large report:

~~~text
POST /reports
    |
    +-- synchronous option: request blocks 2 minutes rendering PDF
    |
    '-- asynchronous option:
          create job + return 202 and job_id
                    |
                queue/worker
                    |
              update status
                    |
          GET /reports/{job_id}
~~~

Asynchronous execution fits heavy tasks that tolerate retries, need concurrency caps, or risk exceeding HTTP/proxy timeouts. Never adopt a queue merely because an in-process function is "async": you need **durable job state**, progress tracking, error semantics, and result retention policies.

### 1.2. Separating Components by Responsibility

~~~mermaid
flowchart LR
    C["Client / API consumer"] --> A["HTTP API"]
    A -->|"enqueue job + idempotency key"| Q[("Durable queue / job store")]
    S["Scheduler"] -->|"enqueue scheduled job"| Q
    Q -->|"claim / lease"| W1["Worker replica A"]
    Q -->|"claim / lease"| W2["Worker replica B"]
    W1 --> D[("Database / object storage")]
    W2 --> D
    W1 -->|"ACK / commit result"| Q
    W2 -->|"ACK / commit result"| Q
    O["Observability"] -.-> A
    O -.-> S
    O -.-> W1
    O -.-> W2
~~~

In production, queues may use RabbitMQ, SQS, Kafka, Redis Streams, PostgreSQL-backed tables, or dedicated job systems, each with **distinct ACK, visibility, retry, ordering, and delivery semantics**. This logical architecture does not imply Docker Compose creates queues or schedulers automatically.

### 1.3. One Container Does Not Equal One Job

- A **long-running worker container** processes thousands of jobs, each tracking its own state.
- A **one-off container** executes a single batch and exits; its exit code reflects that container-level run.
- A **scheduler container** emits job tickets into a queue without executing business work itself.

If one job fails while the worker process stays alive, Docker still reports the container `running` or `healthy`. Conversely, a worker exiting 0 shows the process followed its exit path—it **does not prove transactions committed properly**. Track job states explicitly.

## 2. Container Lifecycle Is Not Job Lifecycle

Docker Engine monitors the main process (PID 1 in its namespace); other processes inside are children or dependents. When the main process exits, the container stops—lingering child processes will not keep a container properly alive.

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Job enqueued
    Pending --> Claimed: Worker claims/leases
    Claimed --> Processing: Starts processing
    Processing --> Completed: Result committed and ACKed
    Processing --> Retryable: Transient error / worker killed
    Retryable --> Pending: Backoff or lease expired
    Processing --> Failed: Permanent error / max attempts reached
    Failed --> DeadLetter: Dedicated triage workflow
    Completed --> [*]
~~~

These job states form an **application/queue contract**, not built-in Docker Engine states. Docker container states are `created`, `running`, `exited`, and `restarting`, paired with `starting`/`healthy`/`unhealthy` when a `HEALTHCHECK` exists.

| Event | Docker Handles | Application / Queue Must Handle |
| --- | --- | --- |
| Create and start worker container | Namespaces, mounts, process spawn | Connect to queue, validate config |
| Job enqueued | Unaware of job contents | Persist durable record / publish message |
| Worker receives job | Grants no business lease | Claim/ACK via queue or transaction semantics |
| `docker stop` | Sends stop signal, waits, then force-kills on timeout | Stop claiming, drain, checkpoint, or release lease |
| Worker crashes / OOMs | Sees process/container exit | Retry/reclaim un-ACKed jobs |
| `restart: unless-stopped` | Restarts container per policy | Prevent duplicate side effects when re-running |
| Scaling `--scale worker=3` | Spawns multiple containers | Concurrency control, idempotency, capacity limits |

### 2.1. PID 1 and Shell Wrappers

Dockerfiles should use exec form for the main process:

~~~dockerfile
CMD ["python", "-u", "/app/worker.py"]
~~~

Fragile pattern:

~~~dockerfile
CMD sh -c "python /app/worker.py & wait"
~~~

When a shell or wrapper fails to forward signals properly, Docker sends `SIGTERM` to PID 1 while the **actual worker** misses it, or the shell exits before cleanup completes. `&` backgrounds the worker in the shell so Docker stops tracking it directly.

**Recommended:** run the main process in the foreground using exec form or an entrypoint ending with `exec worker` when shell setup is needed; run multiple processes in one container only when justified with a proper signal-forwarding, child-reaping supervisor.

~~~sh
#!/bin/sh
set -eu
# Perform brief setup; never background work or swallow errors.
exec python -u /app/worker.py
~~~

The entrypoint file must be executable and placed at a valid image path. `exec` replaces the shell process with the worker so signals reach the worker directly instead of getting trapped in the shell.

### 2.2. What Does `init: true` Help With—and What Does It Not?

In Compose:

~~~yaml
services:
  worker:
    image: example/worker:1
    init: true
~~~

Where supported by the Engine, `init: true` places a lightweight init (such as Tini) at PID 1 to forward signals and reap zombie child processes. However, it **does not** save job state, renew leases, roll back transactions, or know whether an email was already sent. Applications must still handle signals and bounded shutdowns.

### 2.3. Separating Web and Worker Responsibilities Explicitly

When sharing source code and images:

~~~yaml
services:
  api:
    image: myapp:1
    command: ["python", "-m", "myapp.web"]

  worker:
    image: myapp:1
    command: ["python", "-m", "myapp.worker"]
~~~

This is an **illustrative structure**, not a prebuilt runnable image. Both services share a single BuildKit/multi-stage build artifact while retaining **independent lifecycles, scaling, resource budgets, and log streams**. Never run hidden worker crons inside every web replica if concurrency must stay controlled.

## 3. Stopping Containers: `SIGTERM`, Grace Period, and `SIGKILL`

Normally, `docker stop` sends a soft stop signal (default `SIGTERM`, customizable via `STOPSIGNAL` or `stop_signal`), waits for a grace period, and sends **`SIGKILL`** if the process has not exited.

~~~mermaid
sequenceDiagram
    participant O as Docker/Compose operator
    participant E as Docker Engine
    participant W as Worker PID 1
    participant Q as Queue / job store
    O->>E: docker stop / compose stop
    E->>W: SIGTERM (default)
    W->>W: Set draining=true
    W->>Q: Stop claiming new jobs
    W->>W: Wait for current job or checkpoint
    W->>Q: Commit result + ACK / release lease
    W-->>E: Exit before stop_grace_period
    Note over E,W: On timeout, Engine sends SIGKILL
~~~

### 3.1. Shutdown Steps on Receiving `SIGTERM`

A resilient worker typically:

1. **Enters draining mode:** stops pulling new jobs from the queue or accepting new side tasks.
2. **Updates readiness:** pauses traffic/consumer registration per platform conventions.
3. **Finishes the active job** if within budget—or checkpoints, nacks/requeues, or releases the lock/lease per queue features.
4. **Commits side effects and ACKs in safe order** matching delivery semantics.
5. Closes connection pools and flushes logs within bounded time.
6. Exits with an intentional code before the Engine forces termination.

No single commit/ACK sequence fits every broker and external side effect. For at-least-once queues, the golden rule is **never ACK a job before durable results are committed**, unless business rules explicitly accept dropping jobs.

### 3.2. Stop Deadlines Are Finite

Compose allows:

~~~yaml
services:
  worker:
    image: example/worker:1
    stop_signal: SIGTERM
    stop_grace_period: 30s
~~~

This is a **configuration pattern**. `stop_grace_period` is how long Docker/Compose waits before forcing termination, not a guarantee that jobs finish in 30 seconds. If a worker runs 5-minute jobs, add checkpoint/resume, cooperative cancellation, or lease recovery rather than stretching grace periods indefinitely.

With the `docker stop` CLI, pass a timeout flag as needed:

~~~bash
docker stop --timeout 20 WORKER_CONTAINER
~~~

`WORKER_CONTAINER` is a placeholder. Never run stop commands on production containers without authorization and a drain plan. Default timeouts vary across OSes and container backends, so set explicit values and measure actual behavior when timing matters.

### 3.3. `SIGKILL` Cannot Be Caught by Applications

`SIGKILL` and OOM kills terminate processes immediately without running cleanup callbacks. Power loss or Docker host crashes likewise bypass draining. Therefore **job durability cannot rely solely on `SIGTERM` handlers**.

Pair graceful shutdown with:

- A durable queue or job store rather than in-RAM queues.
- Leases/visibility timeouts so un-ACKed jobs get reassigned.
- Idempotency keys so retries do not duplicate side effects.
- Database transactions/outbox patterns when coordinating DB writes and events.
- Max retry limits, backoff/jitter, and dead-letter queues.
- Monitoring for stuck jobs, expired leases, and retry storms.

### 3.4. Commonly Misunderstood Commands and Settings

| Command / Setting | Typical Behavior | Guarantees Job Correctness? |
| --- | --- | --- |
| `docker stop` | Sends stop signal then kills on timeout | No |
| `docker kill` (default) | Sends `SIGKILL` immediately | No; skips cleanup |
| `docker compose stop worker` | Stops project worker containers per Compose logic | No |
| `docker compose down` | Stops/removes project containers and networks | No; protect data and leases |
| `docker restart` | Stops and restarts the container | Does not recover jobs/ACKs automatically |
| `restart: unless-stopped` | Restarts stopped processes unless manually stopped | Does not ACK or deduplicate retries |
| `HEALTHCHECK` | Records `healthy`/`unhealthy` status | Does not auto-restart unhealthy containers |

A healthcheck merely confirms the worker appears capable of running per its contract. It is **not** a job producer, scheduler, or broker ACK manager.

## 4. Scheduling: Where Does Cron Live and Who Triggers It?

Docker Engine **does not turn a Compose service into a cron job**. In Compose, `restart` governs process restarts, not calendar schedules like "run every Monday at 03:00" with full scheduler semantics.

Any schedule design must answer:

- Who is the **source of truth**? Host cron, systemd timer, CI scheduler, Kubernetes CronJob, an app scheduler, or a cloud scheduler?
- Does each tick emit **one job record** or spawn **one job container**?
- If a scheduler duplicates or a node restarts, what stops double enqueueing?
- If a run is missed during downtime, should it catch up?
- How are timezones, DST transitions, NTP clock skew, and holidays handled?
- If a run outlasts the next interval, should the next tick **skip, queue, or overlap**?

### 4.1. Common Scheduling Patterns

| Pattern | Usage | Pros | Limitations |
| --- | --- | --- | --- |
| **Host cron invoking `docker compose run --rm`** | Spawns one-off container per tick | Simple on a single host | Single-host bound, Docker CLI perms, overlap/missed runs |
| **systemd timer invoking Compose** | Spawns one-off job on timer | Host service logs, optional `Persistent=` catch-up | OS/systemd dependent |
| **CI scheduled pipeline** | Runs versioned image on CI schedule | Tied to version/CI audit logs | CI runner downtime, credentials, quotas |
| **Singleton scheduler service** | Scheduler process enqueues into queue | Custom business/schedule logic | Needs HA/leader election and durable schedule state |
| **Cron daemon inside container** | Container cron triggers local tasks | Bundles schedule with image | Harder signals, logs, overlap control, singleton enforcement, TZ |
| **Job platform (CronJob/cloud scheduler)** | Platform manages job runs per policy | Built-in concurrency/retry/TTL controls | Platform lock-in and semantics |

No pattern automatically yields **exactly-once side effects**. For billing or payouts, enforce transactions and idempotency at the business layer rather than assuming cron fires once per minute cleanly.

### 4.2. Using One-Off Containers for Periodic Tasks

Pattern invoked by an external scheduler:

~~~bash
docker compose -f /srv/app/compose.yaml -p batch-prod run --rm --no-deps -T worker python /app/tasks.py enqueue-slot
~~~

This uses **illustrative paths and services**: `/srv/app/compose.yaml`, the image, script, mounts, and credentials must actually exist. `--no-deps` skips starting Compose dependencies; use it only when the required backend/queue is already running and you want clear failure if unavailable.

`docker compose run` spawns a **one-off container**, executes the command, and exits; `--rm` cleans up the container afterward, so outputs must go to **durable storage** (DB/object storage/queue). This differs fundamentally from `docker compose up -d` for continuous workers.

Illustrative host crontab entry:

~~~crontab
*/5 * * * * /usr/bin/docker compose -f /srv/app/compose.yaml -p batch-prod run --rm --no-deps -T worker python /app/tasks.py enqueue-slot
~~~

Do not copy verbatim if `docker` sits outside `/usr/bin/docker` or the cron user lacks Docker Engine rights. Add logging, timeouts, and overlap/lock guards if tasks can exceed five minutes. **Docker daemon privileges are root-equivalent** on rootful Engines; never grant them lightly to untrusted cron accounts.

### 4.3. Cron Inside a Container: Possible, with Clear Limits

Some setups run a cron daemon as the container's main process:

~~~dockerfile
# Architectural illustration, not a standalone Dockerfile.
# Cron must be installed and schedule files added in the image.
CMD ["crond", "-f", "-l", "8"]
~~~

`crond` flags vary across BusyBox, Debian cron, and cronie. Ensure the binary exists, forward logs to stdout/stderr, handle signals, and guard job concurrency.

**Scaling pitfall:** if `docker compose up --scale scheduler=3` runs three containers with identical crontabs, **all three** fire at the same minute. For once-per-schedule jobs, use a single scheduler or leader election/distributed locks plus idempotent enqueueing. Omitting published ports does not stop duplicate schedules.

### 4.4. Timezones, DST, and Missed Schedules

A `0 2 * * *` schedule can fire **0, 1, or 2 times** on Daylight Saving Time changeover days in some timezones, and local time diverges from UTC. Never trust an arbitrary container's local clock for billing cutoffs or regulatory reports.

Guidelines:

1. Standardize schedule clocks (e.g., UTC) and convert business rules explicitly.
2. Identify each period by an explicit **slot ID** or business date.
3. Enforce a **unique key** on enqueued jobs so duplicate triggers become idempotent no-ops.
4. Decide whether missed slots catch up; if so, cap backlogs and ordering.
5. Use reliable time sources in distributed setups instead of skewed local clocks.

In the lab below, a 5-minute slot gets an ID from Unix epoch buckets—**illustrating duplicate-enqueue prevention**, not guaranteeing production scheduling SLA.

## 5. Queue Semantics: ACKs, Leases, and Duplicate Processing Risks

Whenever a worker pulls a job, clarify the delivery guarantee. Some queues offer **at-most-once**, most popular brokers offer **at-least-once**, and "exactly-once" claims normally apply strictly within one broker/DB transaction—not across external APIs.

### 5.1. ACK Before or After Side Effects?

Consider an email-sending job:

~~~mermaid
sequenceDiagram
    participant Q as Durable queue
    participant W as Worker
    participant E as Email provider
    Q->>W: Deliver job J
    W->>E: Send email
    E-->>W: Provider accepts
    W-xQ: Crash before ACK
    Note over Q: Job J remains un-ACKed
    Q->>W: Redeliver J
    W->>E: Resends without deduplication
~~~

If you **ACK before sending**, crashing after ACK **loses the email**. If you **ACK after sending**, crashing between send and ACK **sends the email twice**. Docker restart policies cannot eliminate this uncertainty window.

Mitigations by use case:

- Attach an **idempotency key** so business operations apply at most once wherever controllable.
- Use a transactional outbox to coordinate DB commits and event emission.
- Use external provider idempotency headers where supported; otherwise build deduplication or explicit reconciliation for "uncertain outcome" states.
- Embrace at-least-once semantics, monitor duplicates, and crash-test every boundary.

### 5.2. Leases / Visibility Timeouts

Queues can **hide in-flight jobs from other consumers** while a worker processes them:

~~~text
pending --claim--> processing(owner=A, lease_until=T)
                     |-- complete + ACK --> completed
                     |-- worker dies --> lease expires --> pending/reclaim
~~~

If a worker dies from `SIGKILL` or host crash, lease expiration allows another worker to reclaim the job. To prevent **two workers running concurrently** when a valid job outlasts its lease, implement **lease renewal/heartbeats** and validate **owner or fencing tokens** at commit time.

A fixed 30-second lease is **unsafe** for 5-minute jobs under multiple workers. An old worker could still execute external side effects after its lease expired; checking owner in the job table blocks stale job-store updates, **not external side effects**.

### 5.3. Retries, Backoff, and Dead-Letter Queues

Never retry all errors identically:

| Error Type | Examples | Handling |
| --- | --- | --- |
| **Transient** | Brief broker blip, HTTP 503 | Retry with exponential backoff and jitter |
| **Rate limited** | HTTP 429 | Honor `Retry-After`/quotas; lower concurrency |
| **Permanent data error** | Malformed payload, missing required field | Do not loop forever; send to DLQ and alert |
| **Authorization error** | Insufficient token scopes | Halt retries until permissions are fixed |
| **Uncertain outcome** | Timeout after submitting payment | Query status/idempotency key before retrying |
| **Worker `SIGKILL`** | Interrupted mid-job before ACK | Reclaim on lease expiry; guard side effects |

Define **max attempts**, retry budgets, backoff ceilings, DLQ retention, and replay tools. Poison messages must never crash-loop workers or stall the entire queue.

### 5.4. Business-Meaningful Job Identifiers

Examples:

~~~text
report:customer-123:2026-11
invoice:order-456:v2
daily-sync:tenant-789:2026-11-30
~~~

These IDs are generic samples containing **no secrets**. Unique keys should match "one non-repeatable business action," not random UUIDs generated on every retryable submission. Fixed job IDs prevent duplicate enqueue records, though they do not guarantee exactly-once external side effects without downstream deduplication.

## 6. Scaling Workers: Increase Concurrency Without Multiplying Cron

For a worker service lacking `container_name` or fixed host ports:

~~~yaml
services:
  worker:
    image: example/worker:1
    command: ["python", "-m", "app.worker"]
    restart: unless-stopped
~~~

You can scale:

~~~bash
docker compose -p example-app up -d --scale worker=3
~~~

**Illustrative structure only:** `example/worker:1` must exist, and queue handlers must be concurrency-safe. When multiple workers read one queue, the queue must enforce **atomic claims/consumer groups** or transactional locks.

### 6.1. Three Workers and One Scheduler Are Different Counts

~~~mermaid
flowchart TB
    S["Single scheduler\nor elected leader"] -->|"enqueue per slot"| Q[("Queue / job store")]
    Q --> W1["worker-1"]
    Q --> W2["worker-2"]
    Q --> W3["worker-3"]
~~~

Scale workers to clear backlogs while keeping **one scheduled emitter**. Scaling a non-coordinated scheduler to three causes duplicate emissions. Unique job IDs/DB constraints block duplicate rows, yet do not replace proper schedule governance and catch-up control.

### 6.2. Resource and Downstream Limits

A worker running 10 threads with a 20-connection DB pool scaled to 8 replicas creates **80 threads and up to 160 DB connections**. Size replicas against CPU/RAM/IOPS, DB connection ceilings, third-party API rate limits, and per-job duration.

Monitor queue depth, oldest-job age, completed/failed rates, retries, DLQ depth, active leases, CPU, memory, network, and downstream latency. Seeing three `Up` rows in `docker compose ps` does not prove backlog is draining faster.

### 6.3. Worker-Specific Healthchecks

A worker without an HTTP listener should not spin up a dummy web server solely for `/healthz`. Probe the consumer loop or heartbeat freshness instead, keeping in mind:

- An empty queue **does not mean** the worker is unhealthy.
- A long legitimate job does not mean the worker is stuck.
- Checking only PID existence misses deadlocked consumer threads.
- Brief queue disconnects warrant retry/backoff rather than restarting the whole fleet.
- Standalone Docker Engine does not restart `unhealthy` containers automatically.

For one-off batch containers, **exit codes and job outputs** carry more meaning than periodic healthchecks.

## 7. Self-Contained Lab: Worker with Durable Job Store and Graceful Shutdown

This lab uses the **Python standard library** (`sqlite3`, `signal`, `time`) and a **named volume** on **one Docker Engine**. It simulates a durable job store moving through `pending` → `processing` → `done` with owner/lease tracking and duplicate-ID protection.

**Safety scope:** the lab sends no emails, makes no outbound Internet calls, publishes no host ports, uses no real DB, and writes no sensitive data. "Side effects" are solely console logs and SQLite updates. **Never use this lab code as a production job queue**: it lacks continuous lease renewal, dead-letter queues, auth, full retry policies, multi-host storage, and external side-effect coordination.

Create an isolated directory:

~~~text
container-worker-lab/
├── Dockerfile
├── compose.yaml
├── tasks.py
└── .dockerignore
~~~

### 7.1. Create `tasks.py` — Job Lifecycle Script

Full script:

~~~python
import os
import re
import signal
import socket
import sqlite3
import sys
import time
import uuid


DB_PATH = os.getenv("DB_PATH", "/data/jobs.sqlite3")
WORK_SECONDS = float(os.getenv("WORK_SECONDS", "8"))
LEASE_SECONDS = float(os.getenv("LEASE_SECONDS", "30"))
stopping = False


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def setup():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = connect()
    try:
        with conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS jobs (
                       id TEXT PRIMARY KEY,
                       state TEXT NOT NULL,
                       attempts INTEGER NOT NULL DEFAULT 0,
                       owner TEXT,
                       lease_until REAL NOT NULL DEFAULT 0,
                       created_at REAL NOT NULL,
                       completed_at REAL
                   )"""
            )
    finally:
        conn.close()


def add(job_id):
    if not re.fullmatch(r"[A-Za-z0-9._:-]{1,80}", job_id):
        raise ValueError("Job ID must use 1..80 safe characters")
    conn = connect()
    try:
        with conn:
            cursor = conn.execute(
                """INSERT OR IGNORE INTO jobs
                   (id, state, created_at) VALUES (?, 'pending', ?)""",
                (job_id, time.time()),
            )
        print(
            "enqueued" if cursor.rowcount == 1 else "already exists",
            job_id,
            flush=True,
        )
    finally:
        conn.close()


def list_jobs():
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT id, state, attempts, owner,
                      CAST(lease_until AS INTEGER)
               FROM jobs ORDER BY created_at, id"""
        )
        for job_id, state, attempts, owner, lease_until in rows:
            print(job_id, state, attempts, owner, lease_until)
    finally:
        conn.close()


def claim(owner):
    conn = connect()
    try:
        now = time.time()
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """SELECT id FROM jobs
               WHERE state = 'pending'
                  OR (state = 'processing' AND lease_until <= ?)
               ORDER BY created_at, id LIMIT 1""",
            (now,),
        ).fetchone()
        if row is None:
            conn.commit()
            return None
        job_id = row[0]
        conn.execute(
            """UPDATE jobs
               SET state = 'processing', owner = ?,
                   attempts = attempts + 1, lease_until = ?
               WHERE id = ?""",
            (owner, now + LEASE_SECONDS, job_id),
        )
        conn.commit()
        return job_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def complete(owner, job_id):
    conn = connect()
    try:
        with conn:
            cursor = conn.execute(
                """UPDATE jobs
                   SET state = 'done', owner = NULL,
                       lease_until = 0, completed_at = ?
                   WHERE id = ? AND state = 'processing'
                     AND owner = ? AND lease_until > ?""",
                (time.time(), job_id, owner, time.time()),
            )
        return cursor.rowcount == 1
    finally:
        conn.close()


def handle_term(signum, frame):
    global stopping
    stopping = True
    print("SIGTERM: stop claiming; finish current job", flush=True)


def work():
    signal.signal(signal.SIGTERM, handle_term)
    owner = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"
    print("worker started", owner, flush=True)

    while not stopping:
        job_id = claim(owner)
        if job_id is None:
            time.sleep(1)
            continue

        print("job started", job_id, flush=True)
        # Simulates work; no external side effects.
        time.sleep(WORK_SECONDS)
        if complete(owner, job_id):
            print("job completed", job_id, flush=True)
        else:
            print("lease lost; do not acknowledge", job_id, flush=True)

    print("worker stopped gracefully", flush=True)


def main():
    setup()
    if len(sys.argv) < 2:
        raise SystemExit("usage: tasks.py add ID | enqueue-slot | list | work")
    command = sys.argv[1]
    if command == "add" and len(sys.argv) == 3:
        add(sys.argv[2])
    elif command == "enqueue-slot" and len(sys.argv) == 2:
        # One shared ID per 5-minute UTC Unix epoch bucket.
        add("scheduled-" + str(int(time.time()) // 300))
    elif command == "list" and len(sys.argv) == 2:
        list_jobs()
    elif command == "work" and len(sys.argv) == 2:
        work()
    else:
        raise SystemExit("invalid command or arguments")


if __name__ == "__main__":
    main()
~~~

**Code notes:**

- `setup()` creates the table if absent, using unique primary key `id` to prevent *duplicate-ID enqueues*.
- `claim()` uses SQLite `BEGIN IMMEDIATE` to **select and claim a job atomically**, keeping concurrent local workers from claiming the same row simultaneously.
- Jobs enter `processing` with `owner` and `lease_until`. If a worker vanishes, a subsequent `claim` after lease expiry reclaims the job.
- `complete()` transitions to `done` only while the caller remains **current owner** with an active lease; this guards the job store, **not** external side effects.
- `handle_term()` sets a flag without doing complex work inside the signal handler. The worker stops claiming new jobs and finishes its active job before exiting.
- `WORK_SECONDS` must remain shorter than `LEASE_SECONDS` in this demo; outliving the lease allows another worker to reclaim it and rejects the stale owner's ACK. Production needs lease renewal and fencing tokens.
- `enqueue-slot` builds a deterministic ID per 5-minute bucket so repeated triggers in the same window do not create duplicate rows.

**Key limitations:** this is an **illustrative** at-least-once pattern using host Unix clocks and single-filesystem SQLite. It omits lease renewal, scheduler crash recovery, DLQs, backoff, outbox transactions, multi-node queues, encryption, and job cancellation. Never cite lab results as proof of production exactly-once processing.

### 7.2. Dockerfile with a Single Main Process

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY tasks.py /app/tasks.py
CMD ["python", "-u", "/app/tasks.py", "work"]
~~~

The image holds only Python stdlib and the script—no `curl`, SSH, or package manager needed, and no `EXPOSE`/published port because the worker **does not serve HTTP**.

Because the lab uses a fresh named volume at `/data` without an ownership-prep step, it intentionally leaves the base image's default user to avoid first-time SQLite write permission failures. **This is not production-hardened**: production needs a non-root user, explicit volume UID/GID permissions, read-only rootfs where feasible, resource limits, pinned digests, and secret/network policies. Never use `--privileged` to bypass volume permissions.

`.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.key
*.pem
__pycache__/
*.pyc
*.sqlite3
*.sqlite3-*
logs/
~~~

Keep credentials and host-generated database files out of the build context. Lab job state lives inside the named volume at runtime rather than baked into the image.

### 7.3. Compose File for Worker and Named Volume

~~~yaml
services:
  worker:
    build: .
    image: jobs-lab:1
    init: true
    command: ["python", "-u", "/app/tasks.py", "work"]
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: unless-stopped
    environment:
      DB_PATH: /data/jobs.sqlite3
      WORK_SECONDS: "8"
      LEASE_SECONDS: "30"
    volumes:
      - jobs-data:/data

volumes:
  jobs-data:
~~~

Parameters are coordinated intentionally: demo work takes **8 seconds**, stop grace is **15 seconds**, and leases last **30 seconds**. Receiving `SIGTERM` mid-8-second job normally leaves time to finish and ACK before the grace period expires. Do not generalize these numbers to unbounded production jobs.

`restart: unless-stopped` restarts crashed workers per policy, **without** backing up SQLite or handling ACKs/duplicates. Manual stops should not trigger immediate restarts.

**Data:** `jobs-data` is a Compose-managed named volume surviving container recreation independently. Never pass `docker compose down -v` when keeping job state. Shared SQLite on one Docker host is **not** an HA database or distributed broker.

### 7.4. Build the Image and Enqueue a Job Before Starting the Worker

Inside `container-worker-lab`:

~~~bash
docker compose -p worker-lab config
docker compose -p worker-lab build
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add demo-001
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Expected initial output:

~~~text
enqueued demo-001
demo-001 pending 0 None 0
~~~

This is **illustrative output**; `lease_until` starts at `0`. `run` spawns a **short-lived container** for the CLI task instead of launching the long-running default `work` command.

Because the SQLite file sits in the named volume, removing the temporary `run` container leaves the job record intact outside the image and writable layer.

### 7.5. Start the Long-Running Worker

~~~bash
docker compose -p worker-lab up -d worker
docker compose -p worker-lab ps
docker compose -p worker-lab logs --tail 40 worker
~~~

The worker boots, claims `demo-001`, sleeps ~`WORK_SECONDS=8`, and commits `done`. Inspect once enough time has elapsed:

~~~bash
docker compose -p worker-lab exec -T worker python /app/tasks.py list
docker compose -p worker-lab logs --tail 80 worker
~~~

Expected row:

~~~text
demo-001 done 1 None 0
~~~

`attempts=1` shows one claim inside the lab—not proof an external email sent exactly once, as the script executes no external side effects.

### 7.6. Test Duplicate Enqueue

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add demo-001
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Expected: `already exists demo-001`. SQLite's primary key prevents **creating two rows with the same ID**. It does not stop two HTTP requests with different IDs from repeating one business action; idempotency keys must capture **business intent**.

### 7.7. Test `SIGTERM` Mid-Job

Open **two terminals** in the lab folder. In Terminal 1:

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add demo-stop
docker compose -p worker-lab logs --follow worker
~~~

As soon as `job started demo-stop` appears (during the ~8-second processing window), run in Terminal 2:

~~~bash
docker compose -p worker-lab stop worker
~~~

Watch Terminal 1: the worker logs `SIGTERM: stop claiming; finish current job`, then `job completed demo-stop`, and `worker stopped gracefully`. If you ran stop too late after completion, retry with a fresh job ID.

Here `stop_grace_period: 15s` exceeds the 8-second job, so the worker **usually** finishes before forced termination. Heavy host load or missing signal forwarding can alter real outcomes.

Verify after stop:

~~~bash
docker compose -p worker-lab ps -a
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Never combine stopping the worker with deleting the database or volume when you still need to inspect job outcomes and recovery.

### 7.8. Restart After Graceful Stop

~~~bash
docker compose -p worker-lab up -d worker
docker compose -p worker-lab logs --tail 40 worker
docker compose -p worker-lab exec -T worker python /app/tasks.py list
~~~

Jobs marked `done` are not re-selected by `claim()`, which queries only `pending` or expired `processing` rows—because of **durable SQLite state**, not Docker remembering completed tasks.

### 7.9. Optional Advanced Step: Simulating `SIGKILL`

**Run strictly against your self-created `worker-lab` project.** Never send `SIGKILL` to production workers without a recovery plan.

In Terminal 1:

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add demo-kill
docker compose -p worker-lab logs --follow worker
~~~

Right as `job started demo-kill` prints, run in Terminal 2:

~~~bash
docker compose -p worker-lab kill -s SIGKILL worker
docker compose -p worker-lab ps -a
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Depending on restart policy, Engine, and timing, the worker may restart or remain stopped. The interrupted job stays `processing` with `owner` and `lease_until`. Immediately after `SIGKILL`, it **will not be reclaimed yet** until the lease expires.

Once that **job's lease timestamp has expired** (check the epoch integer in `list`) and the worker is running again:

~~~bash
docker compose -p worker-lab up -d worker
docker compose -p worker-lab logs --tail 100 worker
docker compose -p worker-lab exec -T worker python /app/tasks.py list
~~~

The worker reclaims the job and increments `attempts` from 1 to 2. If the job finished before `SIGKILL` landed, retry with a new ID and kill sooner.

**Crucial note:** because the lab triggers no external side effects, reprocessing causes no duplicate emails or charges. Production workers require **idempotency, fencing/lease renewal, and side-effect guards** rather than copying this SQLite script verbatim.

### 7.10. Test Scheduled Slot Deduplication

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py enqueue-slot
docker compose -p worker-lab run --rm -T worker python /app/tasks.py enqueue-slot
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

When both commands execute inside **the same 5-minute UTC epoch bucket**, the second prints `already exists scheduled-...`. Crossing a bucket boundary produces two distinct IDs as expected.

This illustrates **duplicate-enqueue protection per slot**, not missed-schedule catch-up. Production schedulers track emitted slots, scan missed windows after downtime, and bound catch-up backlogs per policy.

### 7.11. Remove Containers While Preserving Durable Data

~~~bash
docker compose -p worker-lab down
docker volume ls
~~~

Default `down` deletes project containers and networks **without removing named volume** `jobs-data`. Recreating the worker or running `run ... list` still sees stored rows.

When you **genuinely want to erase all lab data**, verify the exact project and volume first rather than running broad cleanup commands:

~~~bash
# LAB ONLY: permanently deletes this project's named volumes.
docker compose -p worker-lab down -v
~~~

**Warning:** `down -v` deletes declared project named volumes; in production without backups, it destroys data irreversibly. Never run it just to "reset a job," and never run `docker system prune --volumes` on shared Engines.

## 8. Reading Lab Results Accurately: What Was Actually Proven?

| Test | What the Lab Proved | What It **Did Not** Prove |
| --- | --- | --- |
| Enqueue then delete one-off container | Job record persists in named volume | Named volume provides multi-node HA storage |
| Send `SIGTERM` mid-8s job | Worker can drain within grace period | Any arbitrary job always finishes before shutdown |
| Send `SIGKILL` mid-job | Un-ACKed job can reclaim after lease expires | External side effects execute exactly once |
| Call `add` twice with same ID | Unique key blocks duplicate ID rows | Every business-level duplicate request is deduplicated |
| Call `enqueue-slot` twice | Slot ID blocks duplicate emissions in one slot | Scheduler never misses intervals |
| `docker compose up` after `down` | Fresh container sees existing volume data | Docker Compose auto-backs up or replicates volumes |
| `restart: unless-stopped` | Worker process restarts per policy | Queue ACK, compensation, or business retries happen automatically |

### 8.1. Why Not Scale the SQLite Worker Lab Across Multiple Hosts?

SQLite is an embedded single-filesystem database using local locking/transactions. **Docker Engine local named volumes are not multi-node shared/distributed storage.** Network filesystems also alter lock semantics; never share one SQLite file across hosts expecting a distributed message broker.

For multi-replica production workloads, choose a proper queue or DB with defined wire protocols, atomic ACK/transactions, retry/visibility guarantees, and HA—then test crash recovery, redelivery, partitions, and failover against that technology.

### 8.2. Why Owner Checks on Leases Are Still Not Enough

A slow old worker may already have executed an external side effect (such as a bank transfer) **before** calling `complete()`. If its lease expired and a second worker ran the job, two side effects occur even though SQLite rejects the stale owner's ACK.

Production systems therefore require **idempotency keys at the side-effect target**, transactional outbox / provider dedupe APIs, and fencing tokens guarding stale writers. Never claim "having a lease guarantees exactly-once execution."

## 9. Choosing How to Run Tasks in Docker Compose

### 9.1. Long-Running Workers: `up -d`

~~~bash
docker compose -p worker-lab up -d worker
docker compose -p worker-lab ps
docker compose -p worker-lab logs --tail 100 worker
~~~

Fits continuous queue consumers. On crashes, restart policies revive the process while the queue/job store recovers jobs. Updated env vars or config files **do not take effect automatically** in running processes—plan controlled recreation and safe draining.

### 9.2. One-Off Jobs: `run --rm`

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add one-off-01
~~~

Spawns a fresh container running the override command instead of the default worker loop. If it exits nonzero, CI/schedulers must treat it as **job failed**; `--rm` does not imply success.

**Avoid `docker compose exec worker ...`** for independent one-off jobs: `exec` requires a running target container and shares its lifecycle, whereas `run` creates an isolated task container. Keep `exec` for diagnostics or controlled admin tasks.

### 9.3. Database Initialization / Migrations: Checkpointed One-Off

Pattern:

~~~yaml
services:
  migrate:
    image: example/app:1
    command: ["./app", "migrate"]
    restart: "no"

  api:
    image: example/app:1
    command: ["./app", "serve"]
~~~

**Illustrative** configuration. Migrations must run as a **coordinated, idempotent/locked/versioned** release step rather than inside every `api` replica. `restart: "no"` stops endless container restarts, yet operators/CI could still invoke `migrate` twice, so migrations must still handle locks and re-runs safely.

Compose `depends_on: condition: service_completed_successfully` (where supported) waits for an init job during startup, yet **does not coordinate concurrent pipelines** across deploys or guarantee backward compatibility with older app replicas.

### 9.4. Why Not Just Run `sleep infinity`?

Developers sometimes write:

~~~yaml
services:
  batch:
    image: example/app:1
    command: ["sleep", "infinity"]
~~~

to keep a container alive and invoke `docker compose exec batch ./task` externally. While handy for **debugging**, it is poor design for **production scheduled jobs**:

- PID 1 reflects neither task progress nor success.
- If the task crashes, the container stays `running`.
- Restart policies watch `sleep`, unaware of task failures.
- `docker compose down` can sever `exec` tasks without graceful contracts.

Prefer **one-off containers per batch** returning clean exit codes, or a true worker process acting as PID 1 for continuous consumers.

## 10. Graceful Stop Strategies by Workload Type

Not every job must "finish at all costs." Match strategy to workload:

| Task Type | On `SIGTERM` | If Grace Expires |
| --- | --- | --- |
| Short idempotent job | Stop claiming, finish, ACK | Queue redelivers if un-ACKed |
| Large upload / video transcode | Checkpoint resumable progress | Discard partial output or resume from marker |
| DB transaction | Commit if complete, else roll back cleanly | DB aborts/rolls back per driver |
| HTTP request worker | Stop accepting, drain active requests | Client retries; idempotency guards writes |
| Email / SMS provider call | Record idempotency key / provider status | Query provider status before resending |
| Streaming consumer | Stop polling, process/commit offsets per broker rules | Redeliver from last committed offset |
| Cron scheduler | Stop emitting new jobs; persist schedule state | Reconcile missed slots from durable state |

### 10.1. Verifiable Graceful Drain Order

~~~mermaid
flowchart TD
    A["SIGTERM received"] --> B["draining=true / readiness drops"]
    B --> C["Stop polling or claiming new jobs"]
    C --> D{"Any job in flight?"}
    D -->|No| H["Flush logs, close connections, exit"]
    D -->|Yes| E{"Finishes within grace?"}
    E -->|Yes| F["Durable commit / verified ACK"]
    F --> H
    E -->|No| G["Checkpoint / release lease or accept reclaim per policy"]
    G --> H
~~~

Not all brokers let workers "release a lease" immediately; some wait out visibility timeouts. Never delete a queue message before committing results, and never answer `SIGTERM` with an immediate `exit(0)` while work remains unpersisted.

### 10.2. Intentional Stops and Restart Policies

Some assume `restart: always` or `unless-stopped` restarts containers unconditionally in every scenario. Policies have specific semantics for **manual stops**, daemon restarts, and exit handling; test against your actual Engine/Compose version and inspect `docker events` and `docker compose ps`.

If a continuous worker exits `0` whenever the queue is empty, restart policies create a rapid start/exit loop. Conversely, if a **batch job** is meant to finish and exit `0`, never attach a restart policy that reruns it endlessly.

### 10.3. Premature Killing Is Often a Configuration Bug, Not Just Code

If a job takes ~45 seconds yet Compose sets:

~~~yaml
stop_grace_period: 5s
~~~

Docker will kill mid-flight workers almost every stop. Without checkpoints/retries, work breaks. Yet setting a one-hour grace period stalls rollouts and host maintenance. Break up oversized jobs, add checkpoints, support cooperative cancellation, renew leases, and set measured, bounded grace periods.

## 11. Observability: Monitor Jobs, Workers, and Schedulers Separately

A dashboard showing only `container running` and CPU cannot tell whether jobs succeed. Monitor three layers:

**Container layer**

- Replicas running/restarting/exited, PID 1 exit codes, `OOMKilled`, health status.
- CPU, memory, file descriptors, disk usage, network reachability.
- `SIGTERM` arrival, shutdown duration, signal forwarding, grace-period timeouts.

**Worker layer**

- Worker identity, active task count, idle time, processing duration.
- Queue connection errors, lease renewals, ACK failures, pool saturation.
- Workers currently draining and kills occurring mid-job.

**Job / scheduler layer**

- Queue depth and **age of oldest pending job** (not count alone).
- Completed/failed/retried rates and p95/p99 job latency.
- Expired leases, attempt counts, poison messages, DLQ depth.
- Scheduled ticks fired, missed, caught up, and duplicate enqueues blocked.
- Side-effect correctness and duplicate suppression.

### 11.1. Basic Docker Diagnostic Commands

~~~bash
docker compose -p worker-lab ps -a
docker compose -p worker-lab logs --timestamps --tail 100 worker
docker stats --no-stream
docker compose -p worker-lab ps -q worker
~~~

With a real container ID:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' CONTAINER_ID
~~~

Replace `CONTAINER_ID` with the real project container ID. Avoid running kill/remove commands while still investigating.

### 11.2. Why Logs Should Include Job ID and Attempt

Logs formatted as:

~~~text
job_id=demo-001 attempt=2 owner=worker-abc event=started
job_id=demo-001 attempt=2 owner=worker-abc event=completed
~~~

far outperform a bare `done`. They distinguish first runs from crash retries or overlapping stale owners after lease expiry. In production, propagate correlation/request IDs across API → queue → worker → downstream dependencies while **never logging PII payloads or access tokens**.

### 11.3. Timeouts and Backpressure

If backlogs climb while worker CPU stays low, workers may be blocked on slow DBs/APIs, oversized timeouts, or tiny connection pools. If worker CPU hits 100% as queues grow, profile throughput before scaling blindly. If downstream APIs rate-limit you, adding more workers triggers retry storms.

Backpressure principles:

1. Cap concurrency per worker and across the fleet.
2. Enforce retry budgets plus exponential backoff with jitter.
3. Pause claiming new jobs when local resources saturate.
4. Track oldest-job age against SLAs rather than CPU utilization alone.
5. Throttle producers or prioritize urgent jobs during backlog spikes.

## 12. Security When Running Background Workloads

Workers routinely hold credentials for sensitive databases, file storage, or external APIs. Having no HTTP port **does not make a worker safe**.

### 12.1. Grant Only Necessary Privileges

- Run non-root whenever possible; provision mounted volume ownership before boot.
- Never mount `/var/run/docker.sock` unless managing the Engine is truly required; Docker API access is host-critical.
- Attach workers only to networks needed for queues/DBs, not every network in the project.
- Never publish DB/queue admin ports to the host just for workers; use service DNS and container ports on user-defined bridges.
- Enforce resource limits so one runaway job cannot starve the host.
- Restrict egress, allowlists, and TLS validation when calling external providers.

### 12.2. Handle Secrets Separately

Never put tokens in Dockerfile `ARG`/`ENV`, CLI arguments, job names, logs, or built layers. In Compose, use `secrets:` / secret managers with tight runtime permissions rather than treating `.env` as a secure vault.

When an API key leaks into logs or Git history, revoke and rotate it immediately and assess blast radius rather than merely deleting a line.

### 12.3. Prevent Job Payload Injection

Validate schemas, types, and sizes on user-supplied job payloads, and never concatenate untrusted fields into shell commands like:

~~~python
# UNSAFE: passes user-controlled filename directly to a shell.
os.system("convert " + user_supplied_filename)
~~~

Use native library APIs or `subprocess.run([...], shell=False)` with strict allowlists, canonicalized paths, and sandboxing. Because workers run asynchronously outside HTTP request traces, exploits can go unnoticed without audit logs, quotas, and patched dependencies.

### 12.4. Scaling Replicas Expands Credential Exposure

Sharing one secret across replicas increases the number of processes holding that credential. Use platform workload identities where distinct per-workload credentials are required rather than inventing per-index credentials from Compose container names. Never grant a scheduler broad permissions to spawn arbitrary host containers when it only needs to enqueue tickets.

### 12.5. Supply-Chain Hygiene Still Applies

Pin image digests per policy, use multi-stage builds/BuildKit cleanly, keep secrets out of layers, scan for CVEs/SBOMs, track provenance, and smoke-test final runtime images. Portless workers can still harbor vulnerable dependencies or leaked env credentials.

## 13. Troubleshooting Workers, Schedules, and Shutdowns

| Symptom | First Hypotheses | Evidence to Inspect | Resolution |
| --- | --- | --- | --- |
| Worker processes zero jobs | Wrong queue name, config, network, or poll loop | Logs, queue depth, DNS, env | Fix connectivity/consumer; test synthetic job |
| Container `running`, backlog stays flat | Deadlocked worker, slow dependency, low concurrency | Job start/end metrics, pools, traces | Fix bottleneck, timeouts, backpressure |
| Container crash-loops | PID 1 crash/OOM + restart policy | `ps -a`, `logs`, `ExitCode`/`OOMKilled` | Fix root cause rather than hiding behind restarts |
| Container hangs on `stop` until killed | Shell swallowed signal, uninterruptible job, bad wrapper | Process tree, `SIGTERM` logs, grace config | Use exec form/init, draining, deadlines |
| Jobs vanish on restart | Stored only in RAM or writable layer | Queue/DB durability, volume mounts | Use durable job store and proper ACKs |
| Jobs execute twice | At-least-once redelivery, short lease, duplicate cron | Job ID/attempt/owner, broker logs | Add idempotency, lease renewal, fencing |
| Job stays `processing` forever | Worker died, lease never expires, missing sweeper | Lease timestamps, worker heartbeats | Reclaim per policy; alert on stuck jobs |
| All three replicas run the same cron | Cron embedded in each replica | Crontabs, replica count, per-instance logs | Single scheduler/leader + unique slot keys |
| Scheduled runs skipped | Host/CI downtime, timezone/DST, cron typo | Scheduler logs, missed-slot ledger | Define catch-up policy and durable schedule |
| One-off job reruns repeatedly | Wrong restart policy, double CI/scheduler trigger | Scheduler invocations, container events | Separate one-off runs and control retries |
| Backlog worsens after scaling workers | Downstream saturated, HTTP 429s, DB lock contention | DB connections, 429 metrics, p95 latency | Bound pools/rate limits, apply backpressure |
| `SIGKILL` duplicates side effects | ACK after external call + redelivery | Provider request IDs, attempt counts | Deduplicate at target system / outbox |
| Named volume still holds data after `down` | Intentional persistent storage behavior | `docker volume ls`, Compose `volumes` | Keep/back up; avoid casual `down -v` |
| Worker hits `permission denied` on `/data` | Non-root UID/GID mismatches volume owner | Logs, mount owner/mode | Provision permissions properly; avoid `--privileged` |
| `HEALTHCHECK` healthy while jobs stall | Probe checks only PID or DB ping | Probe command, job progress metrics | Fix health contract; alert on stuck jobs |

### 13.1. Layered Troubleshooting Workflow

~~~mermaid
flowchart TD
    A["Job did not complete"] --> B{"Durable job record/message exists?"}
    B -->|No| C["Producer / transaction / enqueue failed"]
    B -->|Yes| D{"Worker running?"}
    D -->|No| E["ps, logs, exit code, OOM, restart policy"]
    D -->|Yes| F{"Job claimed / leased?"}
    F -->|No| G["Queue config, network, permissions, pools"]
    F -->|Yes| H{"Worker making progress?"}
    H -->|No| I["Dependencies, deadlocks, timeouts, resources"]
    H -->|Yes| J{"Result committed / ACKed?"}
    J -->|No| K["Transactions, provider state, retry rules"]
    J -->|Yes| L["Verify business outcome, not just exit code"]
~~~

Follow evidence strictly. Never scale workers just because backlogs grow if the real bottleneck is DB locking, expired secrets, or upstream rate limits.

### 13.2. Investigating Why `SIGTERM` Never Reached the Worker

Check the Dockerfile:

~~~dockerfile
# Preferred:
CMD ["python", "-u", "/app/worker.py"]
~~~

Versus shell form:

~~~dockerfile
# Risky for signals if shell drops forwarding:
CMD python -u /app/worker.py
~~~

Not every shell fails identically, yet PID 1 becomes a shell with unpredictable forwarding. If setup shell logic is required, end with `exec` to replace the shell with the worker; for multi-child containers, evaluate `init: true` or a proper supervisor.

### 13.3. Fixing `permission denied` After Switching to Non-Root

Common pitfall: adding `USER 10001:10001` to the Dockerfile while `/data`'s named volume remains owned by root without write bits for 10001. Fix it by **provisioning volume ownership/permissions** during deployment, via a controlled init step or storage driver options, then running the worker non-root.

Never jump to `chmod 777` or `--privileged`. On Docker Desktop (Windows/macOS), mount ownership semantics differ from native Linux Engines—test on production-like backends.

### 13.4. When Healthchecks Turn Unhealthy While Workers Run Normally

Docker Engine **does not auto-restart** `unhealthy` containers. If a probe marks the worker unhealthy whenever queue depth > 0, **the health contract is broken**. Healthchecks should verify the consumer loop stays alive and responsive, while queue backlog drives separate metrics/alerts/autoscaling.

### 13.5. When a Cron Command Exits 0 Yet Produces No Results

Check four stages:

1. Did the scheduler **actually invoke** the command (timestamp, exit code, stderr)?
2. Did the command **persist a durable job** with an idempotency key?
3. Did a worker **claim, execute, commit, and ACK** the job?
4. Is the consumer/UI reading the updated output state?

An exit code 0 from a **producer** `docker compose run --rm` proves only that enqueueing finished—asynchronous execution **may still be queued or failing**.

## 14. Designing Multi-Environment Deployments

### 14.1. Development

- Single worker replica, local test queue/DB, synthetic job IDs with zero sensitive data.
- Schedules triggered manually for step-by-step observation.
- Logs on stdout/stderr with disposable test data.
- Test `SIGTERM` mid-job, `SIGKILL`/timeouts, and retries.
- Never stop shared Engines/hosts to simulate crashes without permission.

### 14.2. CI / Integration Tests

- Verify one-off jobs return accurate exit codes on success and failure.
- Test concurrent idempotent enqueues with matching keys.
- Test redelivery after kills both pre-ACK and post-commit.
- Test backlogs, lease expiration, retry caps, DLQs, and ordering against real backends.
- Verify Compose `config`, mount targets, secrets, runtime UID, and `SIGTERM` delivery on the final image.
- Keep sensitive data out of CI logs and artifacts.

### 14.3. Production

- Use a durable, operated broker/DB with backups and HA as required.
- Isolate queue/topic names, identities, TLS, permissions, and quotas per environment.
- Separate schedulers from workers; enforce leader election if schedulers run multi-replica.
- Perform bounded draining rollouts; never confuse single-host `up --scale` with HA.
- Cap concurrency against DBs, external providers, I/O, CPU/RAM, and job priority.
- Alert on oldest-job age, poison messages, stuck leases, and missed schedules.
- Maintain runbooks for DLQ replay, idempotency checks, and uncertain-state triage.
- Support code rollbacks while maintaining backward/forward schema/payload compatibility for queued jobs.

### 14.4. Payload Compatibility During Rolling Deploys

Often overlooked: when deploying a new worker image, **older API instances may still have enqueued jobs using the previous schema**. New workers must parse legacy payloads (or upcast them), and during rolling deploys old workers might briefly see payloads from newer APIs.

Version job payloads explicitly:

~~~json
{
  "job_type": "generate_report",
  "schema_version": 2,
  "job_id": "report-2026-11-30-001",
  "payload": {
    "report_key": "demo"
  }
}
~~~

This is **synthetic sample data**. Production requires schema validation, backward/forward compatibility policies, TTLs, DLQ replay, payload size caps, and zero secrets inside payloads.

### 14.5. Multi-Stage Builds and Per-Role Commands

Build one binary/image and launch per role:

~~~yaml
services:
  api:
    image: example/app:sha256-pinned
    command: ["/app", "serve"]
  worker:
    image: example/app:sha256-pinned
    command: ["/app", "consume"]
  scheduler:
    image: example/app:sha256-pinned
    command: ["/app", "schedule"]
~~~

This illustrates **architecture only**—neither `example/app:sha256-pinned` nor that literal tag syntax represents a real registry digest pin. Real digest pins take the form `repository@sha256:<digest-hex>` verified for multi-platform compatibility.

Avoid identical `restart` and `healthcheck` settings across distinct roles: one-off batches rely on exit codes, schedulers follow slot rules, workers need drain/ACK handling, and APIs follow HTTP readiness contracts.

## 15. Practice Scenarios and Exercises

### Exercise A — Classifying Three Process Types

An e-commerce app includes a web API, image-upload processing, nightly revenue reports, and deployment migrations.

1. Classify which parts are long-running, queued/scheduled jobs, or one-off tasks.
2. Sketch `api`, `worker`, and scheduler mechanisms in Compose.
3. Explain why nightly report cron must not run inside **every web replica**.
4. Identify which data belongs outside the container writable layer.
5. List operations requiring idempotency keys.

### Exercise B — Gracefully Stopping an Active Worker

Using Section 7's lab:

1. Enqueue `demo-stop` and watch logs for `job started`.
2. Run `docker compose stop worker` mid-execution.
3. Record `SIGTERM`/completion/exit logs and compare against `stop_grace_period`.
4. Run `tasks.py list` afterward to verify whether the job is `done` or `processing`.
5. Design a solution if a job can run 20 minutes while stop grace is 30 seconds.

**Question:** why not call `exit(0)` immediately inside the signal handler to "stop faster"?

### Exercise C — `SIGKILL` and Redelivery

1. Enqueue a fresh ID, wait for processing to begin, and send `SIGKILL` strictly to the lab container.
2. Inspect `processing`, `owner`, and `lease_until`.
3. Predict what happens before versus after lease expiration.
4. Restart the worker and check `attempts`.
5. Explain why SQLite's unique `id` alone cannot prevent duplicate emails if real emails send prior to ACK.
6. Specify what guarantees a stale lease owner cannot commit side effects after lease reassignment.

### Exercise D — Designing a Five-Minute Scheduled Job

A metrics job runs every five minutes:

1. Compare host cron, CI scheduler, container cron, and a dedicated scheduler service; explain trade-offs.
2. Define a deterministic slot ID per 5-minute UTC epoch bucket.
3. If the scheduler fires three times for one slot, how do you enforce a single job record?
4. After a 17-minute host outage, should it backfill three or four missed slots? Base the answer on business policy rather than guessing.
5. If a run takes 9 minutes on a 5-minute schedule, choose **skip, queue, or parallel** and justify.
6. Design alerts for missed slots or stalled completions.

### Exercise E — Scaling Worker Queues

Three workers read 500 jobs:

- Why are atomic claims or consumer-group semantics mandatory?
- Why does setting `container_name: worker-fixed` break `--scale worker=3`?
- With 3-minute email jobs and a 30-second lease, what fails?
- If the database allows 100 max connections and each worker opens a 25-connection pool, what is the scaling ceiling before accounting for other clients?
- If an external provider returns HTTP 429, will adding more worker replicas help?
- Why track queue depth and oldest-job age together?

### Exercise F — Deployment Incident Post-Mortem

Timeline:

~~~text
12:00  CI deploys web+worker version B
12:01  Two worker replicas process the same job report-01
12:02  System sends report twice
12:03  Old worker receives SIGKILL while awaiting ACK
12:04  New worker reclaims report-01
~~~

Plan evidence collection across producer job IDs, consumer owners/attempts, broker delivery flags, provider request IDs, ACK/commit timestamps, shutdown signals, and deployment events. Then design fixes for **side-effect idempotency**, lease renewal, draining/rollout windows, and retry policies.

**Never** "fix" duplicates simply by disabling retries altogether or stretching leases to 24 hours on crashes—that leaves crashed jobs stuck far too long.

### Exercise G — Testing One-Off Batches

A migration command must run once per release:

1. Why is `docker compose run --rm migrate` safer than running migrations inside every `web` replica?
2. If CI retries after a timeout, how do you prove whether the migration already ran or is still running?
3. Why doesn't `restart: "no"` alone guarantee exactly-once execution?
4. What logs, exit codes, migration history, and transaction locks are needed?
5. When rolling back the app image, what must happen if the schema already migrated?

## 16. Background Workload Review Checklist

| Item | Question to Answer | Evidence |
| --- | --- | --- |
| Process role | Web, worker, scheduler, or one-off? | `CMD`/`ENTRYPOINT`, Compose services |
| PID 1 | Receives and forwards signals properly? | `SIGTERM` lab, logs, process tree |
| Shutdown | Stops claiming and drains active work? | Draining logs, `stop_grace_period` |
| Kill / crash | Do jobs recover after `SIGKILL`/OOM? | Lease-expiry tests |
| Persistence | Does job store/queue live outside containers? | Volumes/broker, backup policy |
| ACK / commit | Where are side effects committed vs. ACKed? | Transaction traces |
| Idempotency | Do duplicate deliveries repeat side effects? | Replay tests, unique keys, provider idempotency |
| Retries | Backoff/jitter, max attempts, DLQ configured? | Queue config and tests |
| Scheduling | Clear emitter, timezone, missed-slot handling? | Scheduler run history |
| Scaling | Do N workers claim atomically within capacity? | Concurrency tests, resource metrics |
| Health | Does an empty queue stay healthy properly? | Probe contract |
| Image / security | Non-root, secrets, pinned images, scans? | Dockerfile and build audits |
| Storage | UID/GID, backups, concurrent write safety? | Mount configs, restore tests |
| Observability | Job ID, attempt, latency, oldest age tracked? | Metrics and log dashboards |
| Rollout | Old/new payload compatibility and draining? | Integration tests and runbooks |
| Recovery | Can operators replay, inspect DLQ, compensate? | Incident drills |

## 17. Knowledge Summary

| Statement | Verdict |
| --- | --- |
| Container `running` guarantees background jobs are processing properly | **False** |
| `docker stop` gives apps a chance to handle `SIGTERM` before kill | **True when configured**, within a finite deadline |
| `SIGKILL` can be caught to run cleanup code | **False** |
| Docker restart policies handle queue ACKs and job recovery | **False** |
| Using a durable queue alone prevents duplicate job execution | **False** |
| Unique job IDs prevent duplicate enqueues for one idempotency key | **True**, yet do not guard external side effects alone |
| Scaling three cron containers runs schedules once | **False**; can emit duplicates |
| Jobs outliving leases need heartbeats/renewal and fencing | **True** |
| Named volumes outlive container writable layers | **True**, per lifecycle and volume-removal flags |
| One-off jobs rely on clear exit codes and durable results | **True** |

**Conclusion:** Docker packages and supervises processes, while reliable background processing depends on **separating web/worker/scheduler roles**, **durable job storage**, **proper ACK/lease/idempotency contracts**, **`SIGTERM` draining**, and **recovery from `SIGKILL`/host crashes**. In Docker Compose, use `up -d` for continuous workers, `run --rm` for one-off tasks, governed scheduling without blindly scaling cron, and verification at the **job and business-outcome layer**—not container status alone.

## Official References

- [Docker: Multi-container applications](https://docs.docker.com/get-started/docker-concepts/running-containers/multi-container-applications/)
- [Dockerfile reference: CMD, ENTRYPOINT, STOPSIGNAL](https://docs.docker.com/reference/dockerfile/)
- [Docker CLI: docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker CLI: docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/)
- [Docker: Start containers automatically / restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker CLI: docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker CLI: docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker CLI: docker compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker CLI: docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose: Service attributes (init, stop_signal, stop_grace_period, restart)](https://docs.docker.com/reference/compose-file/services/)
- [Docker: Volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Bridge networking](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Python: sqlite3 transactions](https://docs.python.org/3/library/sqlite3.html)
- [Python: signal handling](https://docs.python.org/3/library/signal.html)
