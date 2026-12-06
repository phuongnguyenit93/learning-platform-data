# Designing Application Retries When a Dependency Loses Connectivity After Startup

## Lesson Objectives

After completing this lesson, you will be able to:

- Distinguish **startup ordering** managed by Docker Compose from **runtime connection recovery** that the application must handle itself.
- Explain why `depends_on`, `condition: service_healthy`, `healthcheck`, `restart: unless-stopped`, or `depends_on.<service>.restart: true` **do not replace** application-level retry/reconnect mechanisms.
- Identify transient errors when PostgreSQL, Redis, a message broker, an external API, or DNS is interrupted; classify errors that **should not be retried**.
- Design retries with **timeouts**, **exponential backoff**, **jitter**, bounded total duration/attempts per operation type, and clean termination.
- Handle broken connection pools, stale TCP sockets, IP changes after recreate, transaction retries, idempotency, and duplicate execution risks.
- Build a Compose stack with Redis and a Python client capable of reconnecting after Redis is stopped and started again, **without restarting the client**.
- Verify behavior via logs, healthchecks, fault injection, and measurable recovery criteria while recognizing the limits of the test.
- Propose a workflow applicable to development, integration testing/CI, and production across multiple services, volumes, and secrets.

This lesson belongs to the **Dependencies and Startup Order** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches declaring and operating multi-container applications using services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration-testing stacks; and handling dependencies, secrets, persistent data, and operational incidents. This lesson focuses on what **happens after startup succeeds**: a once-healthy dependency can suddenly lose connectivity, and the application must decide whether to retry, degrade functionality, fail, or exit.

## 1. Starting in Order Does Not Guarantee Persistent Connectivity

Consider an API application depending on PostgreSQL:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
```

This is merely a structural illustration: `example/api:1.0` is a placeholder image, and PostgreSQL still needs initialization variables and proper secrets before it can run.

`depends_on.db.condition: service_healthy` tells Compose to wait for `db` to reach healthy status at the **moment `api` starts**. It helps prevent "API starting faster than the database." Once the API is running, however:

- PostgreSQL can restart due to a crash, configuration update, or maintenance action.
- The network can drop packets, reset connections, or suffer temporary partitions.
- The database can reject new connections due to overload, maintenance, or exhausted connection slots.
- The database container can be **recreated** and receive a new IP on the Compose network.
- An idle connection in the pool can be closed by the server even though hostname `db` still resolves.

**Conclusion:** startup conditions check a single **point in time**, whereas connection resilience is an **ongoing concern across the application's entire lifecycle**.

### 1.1. Timeline Illustration

```text
t0                 t1                t2                 t3
|                  |                 |                  |
DB healthy --------+                 |        DB restart +--- healthy
                   |                 |                  |
API start ----------+---- serves OK --X---- retry/backoff ------+--- OK
                                     ^
                                     Existing connection closed or timed out

depends_on helps at t1.
The application recovers itself during t2 -> t3.
```

An application without retries may crash at `t2`, keep holding a broken pool, or return errors forever even after the DB recovers. An application with proper reconnect detects the fault, discards the broken connection, retries per policy, and restores normal operation once the dependency can serve again.

## 2. Who Is Responsible for What: Compose or the Application?

| Mechanism | What Does It Do? | What Does It **Not** Guarantee? |
| --- | --- | --- |
| `depends_on: [db]` | Starts dependency before dependent service. | Does not wait for DB readiness to run business queries. |
| `depends_on.db.condition: service_healthy` | Waits for DB healthcheck to pass when creating dependent service. | Does not continuously monitor or reconnect during runtime. |
| `depends_on.db.restart: true` | Lets Compose restart dependent service after **certain explicit Compose operations** updating/restarting dependency. | Not a listener auto-restarting API whenever DB crashes or Docker runtime auto-restarts it. |
| `healthcheck` | Supplies container health status signal. | Turning `unhealthy` does not automatically make Docker Compose restart the container or fix connections. |
| `restart: on-failure` | Restarts the **container process** after it exits with an error per policy. | Does not heal a still-running process holding broken connections; does not make business operations safe to retry. |
| `restart: unless-stopped` | Container restart policy on process exit unless explicitly stopped. | Does not prevent query failures or force immediate reconnect while the process stays alive. |
| Application-level retry/reconnect | Retries connections or operations with timeouts/backoff, manages pool and state. | Does not fix wrong credentials, broken schemas, missing privileges, or indefinite outages. |

**Be careful with the two different `restart` fields:**

```yaml
services:
  api:
    restart: unless-stopped      # Container runtime policy
    depends_on:
      db:
        condition: service_healthy
        restart: true             # Restart linkage on explicit Compose operations
```

`services.api.restart` and `services.api.depends_on.db.restart` **do not share the same meaning**. Docker Docs state `depends_on ... restart: true` applies when Compose controls dependency updates/restarts, excluding cases where the runtime auto-restarts a container after a crash.

Even when both are configured, the client must still handle **errors on active sessions**. Restarting the entire API every time the DB briefly drops increases downtime and disrupts requests that do not even need the DB.

Sources: [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/) and [Compose Specification — depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on).

## 3. Classify Errors Before Retrying

A proper retry loop must not treat **every exception** identically.

| Error Category | Examples | Handling Strategy |
| --- | --- | --- |
| **Transient connection loss** | `connection refused`, `connection reset by peer`, TCP timeout, EOF while reading response. | Discard broken socket, re-resolve hostname if needed, reconnect with backoff/jitter. |
| **Temporary dependency overload** | DB rejects new connections, HTTP 503, 429 with `Retry-After`, broker unavailable. | Bounded retries, honor backpressure/`Retry-After`, limit concurrency. |
| **Retryable transaction errors** | Deadlock or serialization conflict per DB/driver error codes. | Roll back and retry the **entire safe transaction** with a cap; never blindly retry single statements. |
| **Address/endpoint changes** | DB container recreated, old IP stopped working. | Use service hostname, open fresh connections so resolver finds current IP. |
| **Authentication/authorization** | Wrong password, expired/revoked token, HTTP 401/403 without valid refresh path. | **Fail fast** or refresh credentials via a designed mechanism; never loop requests infinitely. |
| **Misconfiguration** | Wrong hostname, wrong port, missing secret, invalid TLS CA. | Fix configuration and surface the error; do not use retries to hide static bugs. |
| **Business or input errors** | HTTP 400, SQL constraint violation, invalid query schema. | Return clear errors or handle in business logic; do not retry verbatim. |
| **Sustained resource exhaustion** | Exhausted CPU/memory, full disk, long-lived connection limits. | Shed load, alert, adjust serving policy; do not speed up retry loops. |

**Never blindly retry every `Exception`.** Doing so turns coding bugs, missing SQL tables, or revoked credentials into hung processes spamming logs endlessly. In real applications, classification must inspect exception types, driver error codes, SQLSTATE, HTTP status codes, and protocol semantics.

### 3.1. Questions to Answer Before Adding a Retry Loop

1. Is this error likely to **resolve itself simply by waiting**?
2. Is the retried action **establishing a connection** or **a business mutation**?
3. If the prior request succeeded yet the **response was lost**, will repeating it cause duplicate transactions?
4. Does every attempt have a timeout? Does total handling have a deadline?
5. Could concurrent requests cause a **retry storm** worsening dependency overload?
6. When the retry budget runs out, does the app return an error, enqueue to a dead-letter/retry queue, or update readiness status?
7. During prolonged disconnection, should the process stay alive to self-recover or exit/alert monitoring?

## 4. Building Blocks of a Reliable Retry Policy

### 4.1. Connection Timeouts and Operation Timeouts

A request can hang not because a dependency is "down," but because a connected socket stalls indefinitely waiting on a response. Distinguish:

- **Connect timeout:** time limit for establishing the TCP/TLS connection.
- **Read/operation timeout:** time limit waiting for a query or response once connected.
- **Overall deadline:** maximum time the app or request may spend across the entire retry sequence.
- **Shutdown/cancellation:** when the service is stopping, retry loops should abort cleanly on signal instead of hanging container shutdown.

Principle example: a user HTTP request with a 3-second overall deadline **cannot** reasonably run 10 retries with 5-second timeouts each. Retry policy must respect remaining request budget.

For a **background worker** that can wait several minutes for a dependency to return, the reconnect loop may run longer yet still needs backoff, logs/metrics, and clean shutdown. Never copy a worker's retry policy directly onto a request/response API.

### 4.2. Exponential Backoff

Instead of retrying steadily every 10 ms, increase the wait interval after each consecutive failure:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Where:

- `d_0`: base wait duration, e.g., 0.5 seconds.
- `n`: consecutive failure count for this reconnect episode, starting at 1.
- `d_max`: maximum delay cap, e.g., 8 seconds.

Example with `d_0 = 0.5s`, `d_max = 8s`:

| Consecutive Failure | Max Backoff Before Jitter |
| --- | --- |
| 1 | 0.5 seconds |
| 2 | 1 second |
| 3 | 2 seconds |
| 4 | 4 seconds |
| 5 | 8 seconds |
| 6 onward | 8 seconds |

After a successful connection and operation, typically **reset the failure counter**, so an old outage does not impose massive delays on isolated future hiccups.

### 4.3. Jitter Prevents Synchronized Client Retries

If 100 containers lose the DB simultaneously and all retry at exactly 1, 2, 4, and 8 seconds, the system can receive **hundreds of requests at the exact same instant** the moment the DB recovers.

*Jitter* picks a randomized delay within a window around the backoff. Two common variants:

- **Full jitter:** random between `0` and `d_n`.
- **Equal jitter:** random between `d_n/2` and `d_n` to guarantee a minimum pause.

The lab uses equal jitter because it is easy to observe and prevents overly tight retry bursts. Never describe jitter as "wait exactly 2 seconds"; it intentionally makes actual intervals between attempts **vary**.

### 4.4. Attempt Limits and Total Duration

**There is no single standard retry count for all workloads.**

- For **user-facing HTTP requests**, typically use a short **overall deadline** and few attempts. If still failing, return 503/504 appropriately with useful operational telemetry rather than wrong data.
- For **long-lived consumers/workers**, you can reconnect continuously during transient dependency outages, provided backoff is capped and degraded status is observable.
- For **mandatory startup connections** in a one-shot job, retry within a bounded window and then exit non-zero so CI flags the failure.
- For **message queues**, use message-level retry/delay/dead-letter policies—**distinct** from socket reconnect loops.

A good retry library supports attempt caps, deadlines, backoff, jitter, stop conditions, and logging callbacks. Pick a library only after deciding **which operations are safe to retry**, rather than slapping a retry decorator on every function.

### 4.5. Retry Budgets, Circuit Breakers, and Load Limits

Even if each request retries only twice, a system handling 10,000 requests/sec can generate an extra 20,000 calls/sec against an already overloaded dependency.

Additional protective layers:

- **Retry budget:** caps the ratio/volume of retry requests relative to normal traffic.
- **Circuit breaker:** after repeated failures, temporarily pauses calls to the dependency and allows controlled probes when testing recovery.
- **Bulkhead/concurrency limit:** caps simultaneous connections and in-flight requests to a dependency.
- **Queue/backpressure:** waits or rejects cleanly instead of letting thousands of requests pile up awaiting connections.
- **Load shedding:** fails non-essential features early under overload.

These live at the **application/SDK or proxy layer**, not as automatic effects of `depends_on`.

## 5. Reconnects Must Handle Stale Sockets and New DNS

On a Compose network, services are typically addressed by name:

```yaml
services:
  api:
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:16-alpine
```

Two services on the same network connect via `db:5432`. Do not use `localhost:5432` inside the API to reach PostgreSQL in container `db`, and never hardcode container IPs.

Docker can **assign a new IP when a container is recreated**, while keeping the `db` service name stable. Old TCP connections to the old IP will close; the app must catch the error and open a **new connection** so the resolver looks up the current address.

### 5.1. Connection Lifecycle Management

A resilient client generally follows this flow:

```text
Create connection -> run operation -> succeeded?
     |                                    |
     |                                    +---- Yes: continue and reset errors
     v
Connection-loss exception?
     |
     +-- No: classify permanent error, return appropriate failure
     |
     +-- Yes:
            1. Close/discard broken socket or connection object
            2. Log event and update metrics
            3. Backoff + jitter within chosen budget
            4. Create fresh connection to service hostname
            5. Retry safe operation or continue processing loop
```

Simply calling `send()` again on the **same reset socket** is not reconnecting. For PostgreSQL/Redis/AMQP, use the **pool invalidation**, auto-reconnect, or connection lifecycle features supported by the driver, and verify their limits and behavior.

### 5.2. Connection Pools Need Health/Pre-Ping and Invalidation

In pooled applications:

- Pools can retain connections closed by the database while idle or during restarts.
- **Pre-ping/validation** before checking out a pooled connection catches stale connections; it does not replace mid-transaction error handling.
- When a connection actually fails, **invalidate/evict** it so later requests do not reuse it.
- Tune **max lifetime**, idle timeout, and pool size to database/proxy characteristics.
- After reconnect, prior session or transaction state **is not preserved automatically**: transactions, prepared statements, locks, and temporary tables may all be gone.

Never use pool settings as a workaround for a persistently overloaded database; inspect server connection limits and performance too.

### 5.3. Avoid Hard-Caching IPs

Never resolve `db`'s IP via `getent hosts db` at startup and reuse that IP forever. Use the hostname, letting the driver or code perform fresh lookups on reconnect. If a library caches DNS on its own, inspect its TTL and refresh policy.

Docker Docs explicitly state: when Compose replaces a container during an update, the new container receives a different IP; **the service name remains unchanged**, connections to the old container stop working, and **clients must detect this and reconnect**.

Source: [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/).

## 6. Retrying a Connection Is Not Retrying Business Logic

This distinction is critical whenever an API processes transactions, payments, or database writes.

### 6.1. The "Succeeded but Lost Response" Scenario

Suppose an API sends an order-creation command:

```text
API ---- POST create-order ----> DB / order service
API <--- connection drops before response arrives
```

Two possibilities exist:

1. The command was **not** processed by the server.
2. The command **committed successfully**, yet the response was lost in transit.

If the API retries the exact request without deduplication, it can create **two orders**, charge twice, or send two notifications. Neither `depends_on`, `restart: always`, nor exponential backoff solves this.

### 6.2. Idempotency and Deduplication

An **idempotent** operation produces the same desired outcome whether executed once or multiple times with the same payload/key. For instance:

- Side-effect-free reads can usually be retried when policy permits.
- `PUT` updating a resource to a target state can be designed idempotently.
- `POST` creating a payment/order **is not automatically idempotent** just by using HTTP.
- SQL `INSERT` without a business key/uniqueness constraint can insert a new row every time.

One design pattern:

1. Client generates a unique `idempotency_key` for **one business request**.
2. Server persists that key alongside the result in a DB with an appropriate unique constraint/transaction.
3. Upon receiving the same key again, the server returns the prior outcome or checks status without executing a second side effect.
4. If the first outcome is unknown, the client can query status by key rather than creating a new command.

**Illustrative** SQL model (not a complete migration):

```sql
CREATE TABLE payment_requests (
    idempotency_key TEXT PRIMARY KEY,
    payment_id TEXT NOT NULL,
    status TEXT NOT NULL
);
```

Real implementations must handle concurrency, transaction boundaries, pending states, and mid-step failures. A unique constraint is one building block, **not enough** to build a complete payment system from a single sample table.

### 6.3. Retrying Entire Transactions When Drivers Report Retryable Errors

For databases:

- When a transaction fails due to deadlock/serialization conflict with a retryable DB error code, **roll back** and start a **new transaction**.
- Never simply retry the last statement inside an already-aborted transaction.
- Any external side effects inside transaction logic (sending email, calling another API) need patterns like outbox or idempotency to avoid duplicate actions.
- If connectivity drops **during commit**, the result can be uncertain. Do not assume rollback happened; use business keys/state reconciliation.

For message brokers, consumers can receive redelivered messages after crashes. Design idempotent handlers, proper acknowledgment timing, and dead-letter policies rather than only retrying socket connections.

## 7. What Should Healthchecks, Readiness, and Liveness Reflect?

### 7.1. Dependency Healthchecks

Redis example:

```yaml
services:
  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s
```

The healthcheck indicates whether Redis replies `PING` inside the container per that config. It does not guarantee all Redis operations or business logic will succeed.

In Compose:

```yaml
services:
  client:
    depends_on:
      redis:
        condition: service_healthy
```

Compose waits for Redis healthy **when starting `client`**. If Redis later stops or turns unhealthy, Compose **does not convert** this healthcheck into a business retry loop inside `client`.

### 7.2. API Readiness

An application can expose:

- `/live`: is the process running without a fatal deadlock?
- `/ready`: is the app **ready to serve critical request paths**?
- `/health`: summary for observability; define clearly instead of overloading for everything.

Avoid letting transient dependency blips fail liveness and trigger constant API restarts. If a dependency recovers quickly, the client can report degraded/not-ready for routes requiring the DB while staying alive to reconnect.

**Compose limitation:** a container marked `unhealthy` **is not automatically restarted solely due to health status** by `restart: unless-stopped`. Restart policies react mainly to **container process exit**. Other orchestrators may use health/liveness for self-healing via their own rules; do not assume Compose does this natively.

### 7.3. Keep Logs and Metrics Useful Without Spamming

Log:

- Outage start time and recovery time.
- Affected dependency and operation (e.g., Redis cache read, DB write).
- Classified error type, attempt number, planned delay/backoff.
- Recovery duration and failed request counts.
- Degraded/circuit-breaker states and queue depth if applicable.

Avoid logging:

- Passwords/tokens inside database URLs, headers, or exception strings containing credentials.
- Entire container environments/secrets.
- Log entries every 10 ms throughout a multi-hour outage.

Use structured logging, rate limiting, or log **on state transitions**; add metrics like `dependency_connect_failures_total`, `dependency_recovery_seconds`, and `retry_attempts_total`. Metric names are suggestions and should align with your organization's monitoring standards.

## 8. Hands-On Lab: Client Keeps Running When Redis Stops and Recovers

This lab uses **Redis 7** and **Python 3** standard library. The client holds a long-lived TCP connection, periodically sends Redis `PING`, detects closed connections, waits with exponential backoff + jitter, and opens a fresh connection. No `redis-py` or real database is needed; the lab verifies **connection/protocol-layer reconnection**.

### 8.1. Project Structure

Create a dedicated directory:

```text
compose-retry-lab/
├── compose.yaml
└── client.py
```

Prerequisites:

- Docker CLI with Compose plugin and active Docker Engine/Desktop.
- Ability to pull `redis:7-alpine` and `python:3.13-alpine`.
- Run on a lab Docker context, not a shared production daemon.
- Never put real credentials in Compose or scripts; the lab runs unauthenticated Redis on an **isolated project network** without publishing Redis ports to the host.

### 8.2. `compose.yaml` File

```yaml
name: retry-lab

services:
  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 5
      start_period: 5s

  client:
    image: python:3.13-alpine
    working_dir: /app
    command: ["python", "-u", "client.py"]
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    volumes:
      - type: bind
        source: ./client.py
        target: /app/client.py
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      redis:
        condition: service_healthy
    restart: unless-stopped
```

Key notes:

1. No `ports` on Redis. `client` reaches `redis:6379` over the default Compose network.
2. `healthcheck` lets Compose wait for Redis readiness **before the initial `client` start**.
3. `restart: unless-stopped` applies when the **`client` process dies**; in the test scenario, the goal is for client **not to die** when Redis stops.
4. `./client.py` is bind-mounted read-only into the Python container; the file must exist on the host. `create_host_path: false` stops Docker from creating a wrong directory if the file is missing.
5. `depends_on.redis.restart: true` is omitted in the lab so Compose start/stop operations on Redis **do not intentionally restart the client** and skew results.
6. Port and hostname values are non-sensitive config; no database passwords, tokens, or named volumes are required.

### 8.3. `client.py`: Reconnect with Backoff + Jitter

```python
import os
import random
import socket
import time

HOST = os.getenv("REDIS_HOST", "redis")
PORT = int(os.getenv("REDIS_PORT", "6379"))

CONNECT_TIMEOUT_SECONDS = 2.0
READ_TIMEOUT_SECONDS = 2.0
BASE_DELAY_SECONDS = 0.5
MAX_DELAY_SECONDS = 8.0
PING_INTERVAL_SECONDS = 2.0

# Redis RESP protocol for argument-free PING command.
PING_COMMAND = b"*1\r\n$4\r\nPING\r\n"
PONG_REPLY = b"+PONG\r\n"


def log(message: str) -> None:
    print(time.strftime("%H:%M:%S"), message, flush=True)


def retry_delay(failures: int) -> float:
    # Cap exponent to avoid huge numbers.
    exponent = min(max(failures - 1, 0), 6)
    maximum = min(
        MAX_DELAY_SECONDS,
        BASE_DELAY_SECONDS * (2 ** exponent),
    )
    # Equal jitter: sleep randomly between 50% and 100% of cap.
    return random.uniform(maximum / 2, maximum)


def main() -> None:
    failures = 0
    log(f"starting client; Redis endpoint={HOST}:{PORT}")

    while True:
        try:
            # Each pass resolves the hostname and opens a fresh TCP connection.
            with socket.create_connection(
                (HOST, PORT), timeout=CONNECT_TIMEOUT_SECONDS
            ) as conn:
                conn.settimeout(READ_TIMEOUT_SECONDS)
                failures = 0
                log("CONNECTED to Redis")

                with conn.makefile("rb") as reader:
                    while True:
                        conn.sendall(PING_COMMAND)
                        reply = reader.readline(1024)

                        if not reply:
                            raise ConnectionError("connection closed")
                        if reply != PONG_REPLY:
                            raise ConnectionError(
                                "unexpected Redis PING reply"
                            )

                        log("PING OK")
                        time.sleep(PING_INTERVAL_SECONDS)

        except OSError as exc:
            # Retry only connection/IO errors; unexpected code bugs are not swallowed.
            failures += 1
            delay = retry_delay(failures)
            log(
                f"DISCONNECTED ({type(exc).__name__}); "
                f"retry #{failures} in {delay:.2f}s"
            )
            time.sleep(delay)


if __name__ == "__main__":
    main()
```

**Design explanation:**

- `socket.create_connection((HOST, PORT), timeout=...)` opens a **new** TCP connection and re-resolves hostname `redis` on each connection attempt.
- `conn.settimeout` bounds I/O waits. Without a timeout, reads can hang indefinitely during partial network drops.
- `PING_COMMAND` uses RESP to send `PING`, and `PONG_REPLY` checks the valid reply. This is not a full Redis client library, just enough for connection testing.
- The TCP connection is reused across multiple `PING`s. When Redis stops, reads/writes fail or hit EOF, exiting the `with` block and closing the old connection.
- Only `except OSError` is caught, covering standard Python socket/connection errors. Unexpected programming bugs are not masked by infinite retries.
- `retry_delay` caps delays at 8 seconds and adds jitter, preventing CPU spin loops and reducing retry storms.
- `failures = 0` resets after a successful connection; if failures recur after stable operation, backoff starts fresh.
- Backoff times in logs vary from attempt to attempt because of jitter.

**Code sample limits:** lacks graceful shutdown handlers, dedicated metrics, overall deadlines, or idempotent business handling. Add those in production applications. This example strictly verifies reconnect behavior for **a TCP client and a retry-safe Redis PING command**.

### 8.4. Step 1 — Validate Config and Startup

In `compose-retry-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps
```

Expect:

- `config --quiet` succeeds and recognizes `redis` and `client`.
- Redis becomes healthy before Compose starts `client` the first time.
- `client` status is running.
- No Redis host port required; testing occurs on the isolated network.

Note: `config --quiet` does not prove Python syntax is valid or images pulled properly; verify at runtime.

### 8.5. Step 2 — Observe Normal Operation

```bash
docker compose logs --tail=30 client
```

You will see logs similar to:

```text
12:00:01 starting client; Redis endpoint=redis:6379
12:00:01 CONNECTED to Redis
12:00:01 PING OK
12:00:03 PING OK
12:00:05 PING OK
```

Timestamps are illustrative. To follow live logs, open a **first terminal**:

```bash
docker compose logs -f --tail=20 client
```

To prove the client never restarts during the test, record its **container ID** and status before stopping Redis:

```bash
docker compose ps -q client
docker compose ps
```

Container names can stay identical across recreates, so **container ID** is the more reliable identifier to compare.

### 8.6. Step 3 — Disrupt the Dependency After Startup

Keep the first terminal tailing client logs. In a **second terminal** in the lab directory:

```bash
docker compose stop redis
docker compose ps
```

Expected:

1. Redis stops.
2. Client stays running, not stopped automatically by Compose because of `depends_on`.
3. A `PING` iteration hits `ConnectionError`/`BrokenPipeError`, `ConnectionResetError`, or timeout.
4. Client logs `DISCONNECTED ... retry #...`, sleeps a randomized backoff, and tries reconnecting.
5. While Redis stays down, socket creation attempts return `ConnectionRefusedError` or DNS errors depending on network state.

**Key result:** client did not need to restart just to retry; the process stays alive waiting to recover. If client exits with a Python traceback, inspect `docker compose logs client` and check the source file—that is a bug, not the expected Redis outage behavior.

Do not use `docker compose down` to induce the outage, as that removes the client and network too, preventing independent reconnect verification.

### 8.7. Step 4 — Restore Redis and Observe Automatic Connection Recovery

In the second terminal:

```bash
docker compose start redis
docker compose ps
```

In the client log terminal, once Redis accepts connections again and the active sleep expires, you will see:

```text
12:03:20 DISCONNECTED (ConnectionRefusedError); retry #4 in 3.28s
12:03:24 CONNECTED to Redis
12:03:24 PING OK
12:03:26 PING OK
```

Timings and attempt counts are illustrative; they vary with jitter, OS, and Redis boot speed. Verify:

- You **did not** run `docker compose restart client`.
- Client's container ID **remained unchanged** across `stop redis`/`start redis`.
- After the outage, logs show new `CONNECTED` and `PING OK` lines.
- No secrets appear in logs.

`start redis` only recovers a stopped dependency; it does not prove every database or broker workflow resumes seamlessly after complex outages. The lab demonstrates the **TCP/Redis PING layer**.

### 8.8. Step 5 — Recreate Redis to Observe Stale Connections

Optionally, from the second terminal:

```bash
docker compose up -d --force-recreate redis
docker compose ps
docker compose logs --tail=30 client
```

This simulates a dependency being **recreated** and possibly assigned a new container IP. The old TCP stream closes; client detects the error and opens a new socket to hostname `redis`. Because the service name stays constant, the app never needs hardcoded IPs.

**Note:** depending on runtime speed, recreate can happen fast enough that client logs only one brief disconnect. Do not try to force a long outage just to observe the mechanism; check that Redis's container ID changed and `PING OK` resumed afterward.

### 8.9. Step 6 — Distinguish Healthchecks from Reconnects

While Redis is stopped or not yet ready, check:

```bash
docker compose ps
docker compose logs --tail=30 redis
docker compose logs --tail=30 client
```

You see Redis's health status changing over time; that is a **signal about the dependency**. Meanwhile, client runs its own retry loop.

**Never conclude** from a healthcheck that the client is successfully processing all requests. A `PING` healthcheck only verifies Redis responds to a simple command; operations like transactions or stream consumers still need separate verification.

### 8.10. Clean Up the Project

Stop `docker compose logs -f` in the first terminal using Ctrl+C (exits log tailing without stopping services). In the second terminal:

```bash
docker compose down
```

The lab declares no named volume for Redis; lesson data does not need preserving. Avoid making `down -v` a habit in other stacks holding databases/volumes you must protect.

## 9. Applying to Real PostgreSQL, Redis, and Message Brokers

### 9.1. PostgreSQL: Pools, Transactions, and Readiness

A PostgreSQL stack typically includes:

```yaml
services:
  api:
    image: example/api
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

This is an **illustrative** configuration, not runnable immediately because `example/api` and the secret file must be supplied, and the API must support `DB_PASSWORD_FILE`. Operational points to keep in mind:

- `pg_isready` reports PostgreSQL accepts connections, without fully validating business queries or API privileges.
- API needs drivers/pools with timeouts, connection-error detection, pool connection invalidation, and reconnection via hostname `db`.
- When an in-flight transaction disconnects, never keep reusing the broken transaction object.
- When the database restarts, the app must recognize old session/transaction state was lost.
- Named volume `db_data` persists data across recreates, yet does not guarantee data compatibility across PostgreSQL major version upgrades.
- Editing a password in the secret file does not automatically rotate credentials already persisted inside an initialized PostgreSQL volume.

### 9.2. Redis: Cache vs. Durable Data

When Redis serves as a cache:

- Transient cache read failures can be designed to **fall back to the primary data source**, with suitable timeouts.
- Cache write failures do not necessarily have to fail the primary request if the cache is not the source of truth.
- Never let cache retries stall every API request for tens of seconds.
- If Redis acts as a **queue or critical data store**, do not treat it like a disposable cache; design dedicated persistence, acknowledgments, and data consistency.

### 9.3. Message Brokers: Reconnect and At-Least-Once Delivery

With RabbitMQ/Kafka or similar brokers:

- A **network reconnect loop** does not replace **re-registering subscriptions/consumers** when an old session drops.
- Acknowledgments, offset commits, and message redeliveries can cause a message to be processed **more than once**.
- Consumer handlers should be idempotent or include deduplication.
- Retrying business-failed messages needs delays and dead-letter/quarantine policies rather than blocking one poison message forever.
- Only acknowledge after reaching an appropriate durable checkpoint; never assume receiving a message means business work finished.

Exact ack/offset semantics depend on the broker and client library; read their specific documentation before deploying.

### 9.4. External APIs Outside Compose

If an app calls internet services or APIs running on the host:

- `depends_on` **does not manage** dependencies that are not Compose services.
- Set timeouts and HTTP retries matching status codes/methods and provider policies.
- Honor `Retry-After`, rate limits, and idempotency keys.
- Configure DNS, TLS CAs, proxies, and secrets appropriate for the runtime environment.
- Never turn 401/403 credential errors into retry storms.

## 10. Long-Term Failure Strategy: Fail Fast, Degrade, or Keep Waiting?

Product requirements dictate behavior when a dependency does not recover.

| Application Type | Short Dependency Outage | Prolonged Outage | Example Metrics / Criteria |
| --- | --- | --- | --- |
| HTTP API requiring DB for most endpoints | Small retry budget; return 503 for uncompletable requests. | Mark not-ready/degraded, keep observing, optionally shed/pause traffic. | P95 latency, 503 rate, DB reconnect time. |
| API with non-essential cache | Short timeout; fall back cache misses to DB if DB is healthy. | Bypass cache gracefully, limit DB load. | Cache failure rate, DB saturation. |
| Background worker pulling messages | Pause polling or reconnect with backoff, preserve offsets/acks. | Wait within resource limits, alert, monitor queue lag. | Consumer lag, time since last successful ack. |
| One-shot data import job | Bounded retries for network errors, roll back work unit. | Exit non-zero so scheduler/CI fails or reschedules. | Records processed, checkpoint, job timeout. |
| Gateway calling external API | Timeout + few retries on safe methods. | Circuit breaker and clear error responses. | Upstream error/latency, retry amplification. |

There is **no contradiction** between "retry" and "fail fast": apply them at the **right layer**. A background worker can keep waiting to reconnect with controlled delays while each individual task has a timeout and finite retry policy. Conversely, an HTTP request handler should never hold a user's request open indefinitely just because a background pool is trying to reconnect.

## 11. Systematic Observability and Testing

### 11.1. Faults to Simulate

Once an app runs stably, a solid integration test suite should exercise:

1. **Dependency stopped:** `docker compose stop redis`, then `start redis`.
2. **Dependency recreated:** `docker compose up -d --force-recreate redis`.
3. **DNS change on recreate:** ensure client never hardcodes IPs and reconnects by hostname.
4. **Slow/timed-out dependency:** verify requests never hang past deadlines; use a test proxy or proper fault-injection tool rather than breaking production networks.
5. **Permanent credential error:** confirm the app **does not** infinitely retry authentication failures.
6. **Concurrent client reconnects:** observe backoff+jitter and rate-limiting after recovery.
7. **Lost response mid-commit/publish:** verify idempotency/dedup prevents duplicate side effects.
8. **Shutdown mid-retry:** when stopped, the app exits cleanly without hanging on long uninterruptible sleep delays.

Tests 4–8 require application logic and dedicated fault-injection tooling; the Redis lab in section 8 covers only a subset (1–3).

### 11.2. Concrete Acceptance Criteria

Illustrative team targets (not universal SLAs):

- Client keeps the same container ID across `stop redis` followed by `start redis`.
- When Redis disconnects, client logs the interruption without crashing on unhandled exceptions.
- After Redis recovers, client logs new `CONNECTED` and `PING OK` lines.
- Backoff is capped at 8 seconds in the lab without tight CPU retry loops.
- No credentials or sensitive request payloads appear in logs.
- In a dedicated permanent-failure test, errors are classified and reported clearly rather than retried silently.

In real systems, measure recovery times via metrics, track SLOs, and alert if outages exceed acceptable thresholds. Never set a goal that "every request always succeeds" while a mandatory dependency is genuinely down; a better goal is **controlled failure and automatic recovery**.

### 11.3. Config Checks and Runtime Checks Do Not Replace Each Other

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 client
docker compose logs --tail=50 redis
```

- `config --quiet` validates Compose structure, without knowing if the app reconnects.
- `ps` reports current container and health states, without proving business requests succeed.
- `logs` reveals reconnect signals, yet real tests must verify functionality after outages.
- `docker inspect` can inspect restart counts and container IDs when needed, without replacing end-to-end tests.

## 12. Common Retry Design Mistakes

| Design / Mistake | Why Is It Wrong or Incomplete? | How to Improve |
| --- | --- | --- |
| Only using `depends_on: service_healthy` | Only handles startup time, not subsequent outages. | Add reconnects, timeouts, backoff, appropriate health/readiness. |
| `restart: always` hoping errors clear up | Process can stay running holding broken connections; repeated restarts increase downtime. | Let the app handle connection errors; reserve restart policies for unrecoverable process exits. |
| Retrying every 10 ms | Wastes CPU, floods logs, overloads recovering dependency. | Exponential backoff + jitter + concurrency limits. |
| Retrying 10 times per request, 5s each | Latency exceeds user deadlines; ties up resources and amplifies load. | Overall deadline, retry budget, small attempt count. |
| Retrying every exception | Masks coding bugs, wrong secrets, or schema mismatches. | Classify transient vs. permanent errors per driver/protocol. |
| Reusing a closed connection object | Resending on an invalid socket does not reconnect. | Close/invalidate, open fresh connection, re-resolve DNS. |
| Hardcoding DB container IP | IP changes on recreate. | Use service name `db` and fresh lookup on reconnect. |
| Retrying a payment command after lost ACK | Server may have committed; creates duplicate transaction. | Idempotency keys, dedup/reconciliation, proper transaction boundaries. |
| Retrying an SQL statement inside an aborted transaction | Transaction is already failed and cannot continue arbitrarily. | Roll back and retry the whole transaction when error codes allow. |
| Failing healthcheck expecting Compose to auto-restart | Compose does not restart by default on health state. | Separate liveness/readiness and choose suitable recovery mechanisms. |
| Failing to reset backoff after recovery | Minor hiccup hours later suffers huge delay. | Reset counter once a defined success milestone is reached. |
| Missing signal handling | Worker delays shutdown or drops messages mid-flight. | Handle SIGTERM/cancellation, close connections, flush/checkpoint cleanly. |
| Logging passwords in URLs/logs during retries | Leaks credentials in traces/CI logs. | Redact metadata and use runtime secrets/secret managers. |
| Synchronized retries after outage | All clients slam the newly recovered DB simultaneously. | Jitter, circuit breakers, connection/pool caps. |

## 13. Self-Assessment Exercises

### Question 1 — Is `service_healthy` Enough?

An API starts after PostgreSQL is healthy via `depends_on.db.condition: service_healthy`. Twenty minutes later, DB is restarted and the API can no longer run queries even after DB is back up.

**Answer:** Not enough. `service_healthy` handles startup, not repairing broken TCP connections or pools later. The API must detect errors, invalidate connections, reconnect by service name, and retry operations **safely** with timeouts/backoff.

### Question 2 — Two Kinds of `restart`

Compose has:

```yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

**Question:** If the DB process dies and Docker runtime auto-restarts DB, is Compose guaranteed to restart API because of `depends_on.db.restart: true`?

**Answer:** No. `restart: true` inside `depends_on` ties to explicit Compose operations controlling the dependency, not continuous monitoring of runtime crashes. API's `restart: unless-stopped` triggers when the API process itself exits per policy, not to force reconnects while API stays running.

### Question 3 — Container IP Changes After Recreate

A worker caches `redis`'s IP at startup. Redis gets recreated with `--force-recreate` and receives a new IP. The worker keeps calling the old IP.

**Answer:** Fragile design. The worker should connect via hostname `redis`, detect connection errors, close old sockets, re-resolve the name, and open fresh socket/driver connections.

### Question 4 — Choosing Backoff

A job has 100 containers losing Redis simultaneously. Every container retries every 1 second on the dot.

**Answer:** Likely to trigger a retry storm. Use capped exponential backoff with jitter, enforce timeouts, and limit connection/attempt counts. In large systems consider circuit breakers and retry budgets.

### Question 5 — Errors That Should Not Be Retried

An API calls a payment service and receives HTTP 401 due to an invalid token. Should it retry 100 times?

**Answer:** No. That is an authentication error that will not clear up by repeating identical requests. Verify/rotate credentials safely or return a controlled error instead of spamming the provider.

### Question 6 — Lost Response After Order Creation

An API calls another service to create an order. The server writes to the DB, yet the connection drops before the client gets the response. The client retries the order-creation request.

**Answer:** Can create duplicate orders. Requires idempotency keys/unique constraints, returning previously recorded results, and state reconciliation. Network retries do not guarantee exactly-once execution.

### Question 7 — Lab Client Stays Running While Dependency Stops

After `docker compose stop redis`, client logs `DISCONNECTED` and retries with increasing delays. After `start redis`, client logs new `CONNECTED` and `PING OK` lines; client's container ID stays unchanged.

**Answer:** This proves the lab's TCP-layer reconnect mechanism works. However, it does not prove safe database/broker transaction handling or measure SLAs under all network conditions.

### Question 8 — Readiness or Liveness?

An API only uses Redis for caching, while core business features still work from the DB. Redis briefly disconnects. Should `/live` fail so the API restarts constantly?

**Answer:** Generally no. If cache is non-essential, the API can degrade and keep serving via fallback while retrying Redis. Distinguish liveness (is the process healthy enough to stay running?) from readiness/critical-task capability; never overuse restarts.

### Completion Checklist

- I understand `depends_on` and `healthcheck` only handle startup/health signals, not healing broken connections afterward.
- I distinguish container restart policies from `depends_on.<dependency>.restart: true`.
- I know how to classify transient vs. permanent errors and set operation timeouts/deadlines.
- I use exponential backoff with jitter, reset error counters on recovery, and mitigate retry storms.
- I handle stale sockets/pools, use service hostnames, and re-resolve DNS after recreates.
- I distinguish connection retries from transaction/business retries, understanding idempotency and lost ACKs.
- I can inject faults via `stop redis` / `start redis` while keeping the client alive and self-reconnecting.
- I inspect logs/metrics/health without leaking secrets or expecting `unhealthy` to trigger automatic restarts.
- I choose degradation, fail-fast, or controlled waiting based on application type.

## References

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/) — limits of `depends_on`, conditions, and `restart: true` on explicit Compose operations.
- [Docker Docs — Compose Specification, depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on) — `service_started`, `service_healthy`, `service_completed_successfully`, and dependent restarts.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — service DNS and client responsibility to detect disconnects and reconnect when containers are recreated with new IPs.
- [Docker Docs — Healthchecks](https://docs.docker.com/reference/compose-file/services/#healthcheck) — healthcheck fields and health status signals.
- [Docker Docs — Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/) — container restart policies and limits.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/) — restarting containers and why config changes are not applied via `restart`.
- [Docker Docs — Docker Compose Quickstart](https://docs.docker.com/compose/gettingstarted/) — Redis healthcheck and dependent app example.
- [Docker Docs — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/) — observing runtime behavior and client reconnects.
- [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — principles of timeouts, retry budgets, exponential backoff, and jitter to prevent overload.
