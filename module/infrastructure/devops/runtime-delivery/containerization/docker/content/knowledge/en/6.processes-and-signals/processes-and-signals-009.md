# Designing Applications to Handle Stops, Restarts, and Host Loss

## 1. Why Must Containerized Applications Know How to Exit?

A container is not guaranteed to run forever. In a Docker environment, an application can be stopped for image updates, restarted due to errors, stopped to free resources, reconfigured, or moved to another host. Sometimes an entire host loses power, hits a kernel panic, or suffers disk failure. **A well-operated application must start up cleanly, handle stop signals, and recover after an interrupted run**.

For example, suppose an API is processing a payment request when an operator runs `docker stop`. If the process is terminated abruptly without control, the client may receive no response, the transaction may be left incomplete, or the system may emit duplicate events on retry. A queue-consuming worker can likewise lose progress if it keeps state only in RAM. Restart policies can relaunch the process, yet **they do not automatically guarantee data correctness or business consistency**.

This lesson belongs to the **Processes and Signals** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. The concepts here connect Docker Engine, Dockerfile/BuildKit, Compose, networking, volumes, resource limits, and supply chain security: even a properly packaged container must **shut down safely and recover verifiably** during deployment and operations.

After this lesson, you will be able to:

- Describe normal stops, crashes, OOM kills, daemon restarts, and host-loss scenarios.
- Explain the path `SIGTERM → application → controlled exit` and when `SIGKILL` occurs.
- Design startup, readiness, graceful shutdown, worker draining, and appropriate timeouts.
- Write an application that catches signals properly and package it so the process receives signals inside a container.
- Distinguish **restarting the same container on the same host** from **recovering after host loss**.
- Persist durable state, handle potential message redelivery, and test abrupt termination scenarios.

> **Technical scope:** Examples primarily target **Linux containers** running on Docker Engine or Docker Desktop in Linux containers mode. Windows containers have different signaling and shutdown mechanics; do not apply POSIX `SIGTERM`/`SIGKILL` examples verbatim to Windows processes.

## 2. Classify Stop Events Before Designing a Solution

Not every container stop goes through the same shutdown path.

| Event | Common mechanism | Can app clean up? | What to prepare |
| --- | --- | --- | --- |
| Operator runs `docker stop` | Docker sends stop signal, waits grace period, then forces stop if needed | **Yes**, if signal is caught and handled in time | Graceful shutdown, drain window |
| Operator runs `docker restart` | Controlled stop followed by starting the same container again | **Yes**, during the stop phase while system is still up | Idempotent shutdown and startup |
| Container redeployed via Compose/deployment tool | Old container is asked to stop and may be replaced by another container | **Yes**, if tooling grants reasonable timeout | Readiness, draining, volumes, traffic shifting |
| Main process crashes or exits unexpectedly | PID 1 exits, container changes state | **Uncertain**; may bypass handlers | Error handling, logging, recovery |
| Container is OOM-killed or sent `SIGKILL` | Kernel/runtime forcibly terminates process | **No** handler can run for `SIGKILL` | Durable storage, idempotency, resource headroom |
| Docker daemon/service restarts | Depends on daemon settings, live-restore, and restart policy | **Depends on stop/start mechanics** | Do not assume daemon restart always sends stop signals |
| Full host power loss, kernel panic, disk failure, or network partition | Host no longer executes containers normally | **No** expectation that handlers run | Recovery from external state, HA, backups, retries |

This table reveals two separate design requirements:

1. **Graceful shutdown** handles stops *that provide advance notice*.
2. **Crash recovery** ensures the system remains correct when *no notice is given at all*.

Satisfying only the first requirement fails when a host dies unexpectedly; relying solely on restart policies also fails to complete in-flight requests safely.

## 3. Signal Flow in Docker

### 3.1. What Does `docker stop` Send?

For a typical Linux container, running:

```bash
docker stop --time 25 CONTAINER_NAME
```

causes Docker to send the **stop signal** to the container's main process, usually `SIGTERM` unless the image or container specifies another signal. Docker waits up to the configured duration. If the process has not exited when time runs out, Docker forces termination, normally using `SIGKILL`. The `--time` option (also written `-t`) specifies the timeout in seconds; `-t -1` in the Docker CLI waits indefinitely and should not be used indiscriminately when deployment timeouts must remain bounded.

If `--time` is omitted, Docker uses the default grace period for the platform and configuration; on Linux, **10 seconds** is commonly cited, though container or Engine settings can override it. For applications with long requests or jobs, set an intentional **time budget** instead of assuming the default is enough.

```mermaid
sequenceDiagram
    participant Operator as Operator / Deploy
    participant Engine as Docker Engine
    participant App as PID 1: application
    participant Storage as DB / Queue / Storage

    Operator->>Engine: docker stop --time 25
    Engine->>App: stop signal (usually SIGTERM)
    App->>App: Stop accepting new work
    App->>App: Finish or cleanly cancel in-flight work
    App->>Storage: Safe commit/checkpoint/ack
    App->>App: Close connections, flush logs, exit
    alt Exits before deadline
        App-->>Engine: Process exit
        Engine-->>Operator: Stop completed
    else Exceeds deadline or ignores signal
        Engine->>App: SIGKILL / forced stop
        Engine-->>Operator: Container stopped
    end
```

`SIGKILL` cannot be blocked, caught, or delayed by a Linux application. Therefore, **every cleanup action must be time-bounded**, and critical data must be written durably *during normal processing*, not only inside a shutdown hook.

### 3.2. SIGTERM, SIGINT, SIGKILL, and Stop Signals

| Signal / Event | Common source | Expected application behavior |
| --- | --- | --- |
| `SIGTERM` | Default `docker stop`, system requesting termination | Stop taking new work, finish active work, flush, and exit within deadline |
| `SIGINT` | Ctrl+C in some foreground runs, or explicit signal | Typically triggers the same shutdown sequence as SIGTERM |
| `SIGQUIT` | Some runtimes/tools requesting dumps or exit | Handle only if explicitly required by the runtime; do not arbitrarily equate with SIGTERM |
| `SIGKILL` | `docker kill -s KILL`, grace period expiration, kernel kill | Cannot be caught or cleaned up; system must recover from persisted state |
| OOM kill | Kernel forces termination due to memory exhaustion | Do not expect SIGTERM; check `OOMKilled` and logs/resources |

You can send a signal to test behavior:

```bash
# Use only on test containers you are permitted to affect.
docker kill --signal=TERM CONTAINER_NAME
```

This sends a signal directly; **it is not identical to `docker stop`** because it does not run the same timeout-and-forced-termination sequence after the deadline. For normal shutdown, prefer `docker stop`. To test crash recovery, you can try `docker kill --signal=KILL` on a *lab* container, understanding that it cuts off work mid-flight and bypasses handlers.

### 3.3. The Grace Period Must Exceed Application Shutdown Time

Rough estimate:

```text
T_grace >= T_stop_accepting_new_work
         + T_max_in_flight_work
         + T_flush_and_close_resources
         + T_buffer
```

For instance, if a service needs up to 2 seconds to drop out of traffic routing, 12 seconds for in-flight requests, 3 seconds to close connections, and 3 seconds of safety buffer, the budget is roughly **20 seconds**. Choose the grace period and internal application timeouts so the handler finishes *before* Docker's forced-stop deadline.

This is a **design estimate**, not a guarantee that requests will finish. If requests are unbounded, tasks hang, deadlocks occur, or networks drop, the system needs timeouts and corresponding recovery mechanisms.

## 4. State-Driven Graceful Shutdown Design

A service application should follow an explicit lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Starting: Process starts
    Starting --> Ready: Dependencies connected and initialized
    Ready --> Draining: Stop requested
    Draining --> Closing: No active work / deadline reached
    Closing --> Stopped: Resources closed and exit
    Starting --> Failed: Startup failure
    Ready --> Failed: Crash / kill / host loss
    Draining --> Failed: Timeout expired or killed
    Failed --> Recovering: Next run
    Recovering --> Starting: Load durable state
```

### 4.1. Startup: Do Not Accept Traffic Until Ready

When a container is `running`, the main process is alive, yet the application might still be loading configuration, running migrations, or waiting on a database. Separate:

- **Liveness:** is the process capable of continuing, or is it deadlocked/hung?
- **Readiness:** can the service *currently* accept new requests safely?
- **Startup:** has the application finished initializing so it can begin serving?

Docker Engine provides **HEALTHCHECK** and Compose's `healthcheck` field to report `starting`, `healthy`, or `unhealthy` based on conditions. A healthcheck alone does not deliver full readiness semantics; an endpoint like `/readyz` is an application-level contract that the routing layer must honor properly.

> Docker Engine marking a container `unhealthy` **does not mean `--restart=always` will automatically restart it**. Restart policies primarily react to process exits; re-orchestrating based on health or readiness requires monitoring tooling or an orchestrator.

### 4.2. Receiving a Stop Request: Transition to Draining

Upon receiving SIGTERM, an application should typically follow these steps in order:

1. Set a **shutting down** flag to reject new work or return `503` on readiness.
2. Stop accepting new requests/messages, pause queue polling, or halt task dispatching.
3. Wait for active tasks to complete within a deadline; if they cannot finish, cancel cleanly so they can be retried.
4. Write checkpoints, commit transactions, and ack/nack according to safety rules.
5. Close listeners, DB/queue connections, and flush buffers that can flush within the deadline.
6. Exit with an exit code reflecting the shutdown outcome.

**Order matters greatly:** if you keep accepting work while closing the database, a new request can start and immediately fail. If you ack a message before committing data, work can be lost after a crash. If you wait indefinitely, Docker may force-stop the container before cleanup finishes.

### 4.3. A Signal Does Not Automatically Interrupt Every Task

An HTTP server can stop accepting new connections while still having active requests in flight. A worker can stop polling while still processing an already-fetched message. A thread or goroutine can be blocked on I/O without a timeout. Receiving SIGTERM in a handler is only the **starting point** of shutdown; application code must propagate cancellation/deadlines down to internal components.

For HTTP services, use the framework's graceful shutdown mechanism to stop accepting new connections and wait for active requests. For jobs/workers, decide which tasks should finish, which should abort, and how unfinished work returns to the queue.

### 4.4. Readiness and Traffic Routing Must Coordinate

Switching `/readyz` to `503` does not automatically redirect traffic if you run Docker on a single host with directly published ports. A load balancer, reverse proxy, or orchestrator must **actively consume readiness** to stop routing new requests. You may need a pre-drain step or propagation delay before closing the listener so upstream routers notice the change.

In simple Docker Compose setups, `healthcheck` helps observe container health, but Compose does not automatically shift traffic across replicas based on readiness. Achieving zero-downtime updates requires designing routing, replica counts, long-lived connections, sessions, and rollout strategies.

## 5. PID 1, Entrypoints, and Signal Forwarding

### 5.1. Why Does the Dockerfile Affect SIGTERM?

Docker typically sends the stop signal to the container's **main process (PID 1 in the PID namespace)**. If that is not the application process and the parent process does not forward signals, the application may never learn that a stop was requested.

Problematic Dockerfile example:

```dockerfile
# Shell form makes Docker run via a shell.
ENTRYPOINT /app/server
```

Depending on the shell and invocation, the application process may become a **child process** of the shell. If the PID 1 shell does not forward the stop signal to its child, the timeout expires before the server gets a chance to clean up.

Prefer **exec form**:

```dockerfile
ENTRYPOINT ["/app/server"]
```

In this setup, the application normally becomes PID 1 and receives stop signals directly. When a wrapper script is needed, use `exec` to replace the shell with the main process:

```sh
#!/bin/sh
set -eu

# Minimal checks/preparation here.
exec /app/server "$@"
```

Do not background the application with `/app/server &` and let the shell exit if Docker is supposed to track the application's lifecycle directly. Nor should you use `tail -f /dev/null` or an infinite loop merely to "keep the container alive": Docker needs to track the **real service process**.

### 5.2. PID 1 Must Also Handle Child Processes

On Linux, PID 1 has special duties regarding signals and reaping terminated child processes. If an application forks subprocesses without calling `wait`/reaping properly, zombie processes can accumulate.

For workloads with multiple child processes, consider:

- Fixing the application/wrapper to forward signals and reap children properly.
- Using `docker run --init` or `init: true` in Compose when appropriate. Docker inserts a tiny init process in front of the application to assist with signal forwarding and reaping orphaned children.
- Never assuming `--init` fixes business-logic bugs or replaces the server's graceful shutdown handler.

When using init, container PID 1 may be the init process rather than the application binary; verify the actual signal forwarding path and how the app receives shutdown.

## 6. Go Application Example Handling SIGTERM and HTTP Drain

The following example is a small server using the **Go standard library**. It provides `/readyz` to report readiness, `/work` to simulate a multi-second request, and catches both `SIGTERM` and `SIGINT`. Upon receiving a signal, the server stops accepting new requests, waits up to 15 seconds for active requests, and then exits.

Create `main.go` in an experimental directory **outside the learning content repository** when practicing:

```go
package main

import (
    "context"
    "errors"
    "fmt"
    "log"
    "net/http"
    "os"
    "os/signal"
    "sync/atomic"
    "syscall"
    "time"
)

func main() {
    var ready atomic.Bool
    ready.Store(true)

    mux := http.NewServeMux()

    mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
        if !ready.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        fmt.Fprintln(w, "ready")
    })

    mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
        select {
        case <-time.After(4 * time.Second):
            fmt.Fprintln(w, "work done")
        case <-r.Context().Done():
            log.Println("client cancelled request")
        }
    })

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    // ListenAndServe runs in a separate goroutine; shutdown is called from main.
    serverErr := make(chan error, 1)
    go func() {
        log.Println("listening on :8080")
        serverErr <- srv.ListenAndServe()
    }()

    // SIGTERM is the default stop signal on Linux containers.
    ctx, stop := signal.NotifyContext(
        context.Background(), os.Interrupt, syscall.SIGTERM,
    )
    defer stop()

    select {
    case <-ctx.Done():
        log.Println("shutdown requested")
        ready.Store(false)

        shutdownCtx, cancel := context.WithTimeout(
            context.Background(), 15*time.Second,
        )
        defer cancel()

        // Stop accepting new connections and wait for current requests.
        if err := srv.Shutdown(shutdownCtx); err != nil {
            log.Printf("graceful shutdown failed: %v", err)
            // When deadline expires, close open connections.
            _ = srv.Close()
        }
        log.Println("shutdown complete")
    case err := <-serverErr:
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Fatalf("server error: %v", err)
        }
    }
}
```

**Key mechanics in this example:**

- `signal.NotifyContext` cancels the context when the application receives SIGTERM/SIGINT. This uses process signals, independent of the Docker SDK.
- `atomic.Bool` safely flips readiness state across goroutines.
- `http.Server.Shutdown` stops accepting new connections and waits for active HTTP requests. It **does not automatically close upgraded connections** such as WebSockets; applications using WebSockets, streaming, gRPC, or background workers must add separate drain logic.
- The `/work` request has a finite duration so you can observe the difference between a controlled stop and an abrupt kill.
- If 15 seconds pass, the app forcibly closes open HTTP connections via `Close` before exiting. This is a program-level limit, not a Docker command.
- This example is for learning; it omits auth/TLS, tracing, rate limiting, and real transaction management.

One nuance to understand clearly: the program sets `ready=false` and calls `Shutdown` almost immediately afterward. As a result, `503` may only be observable for a tiny window before the listener stops accepting connections. In production, when load balancers rely on readiness, implement a **separate de-routing/pre-drain delay** before closing the listener or use orchestrator lifecycle hooks, rather than expecting this minimal example to deliver zero downtime on its own.

### 6.1. Dockerfile So the Go Process Receives Signals Directly

In the lab directory containing `main.go`, create `Dockerfile`:

```dockerfile
# Choose Go/Alpine versions supported by your organization in real usage.
FROM golang:1.25-alpine AS build
WORKDIR /src
COPY main.go .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server main.go

FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
COPY --from=build /out/server /server
USER app
EXPOSE 8080
STOPSIGNAL SIGTERM
ENTRYPOINT ["/server"]
```

Explanation:

- Multi-stage build keeps compiler tooling out of the runtime image.
- `CGO_ENABLED=0` produces a static Go binary without C library dependencies for this standard-library example.
- `USER app` avoids running the application process as root inside the container.
- `STOPSIGNAL SIGTERM` explicitly states the image's stop signal, even though it is already the Linux default.
- Exec-form `ENTRYPOINT` delivers stop signals straight to the binary.
- Alpine includes BusyBox utilities for simple healthcheck tests; production apps must pin/scan base images according to supply-chain policies.

Version tags in the example are **illustrative**. When practicing, pick valid tags/build platforms supported in your environment; do not treat sample tags as long-term security guarantees.

Build and run on a **test machine with Docker Engine installed**:

```bash
docker build -t signal-app:lab .

docker run -d \
  --name signal-app-lab \
  --stop-timeout 25 \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  signal-app:lab

docker logs signal-app-lab
curl http://127.0.0.1:8080/readyz
```

`--stop-timeout 25` sets Docker's wait limit when stopping; the code gives `Shutdown` up to 15 seconds, leaving safety margin before Docker forces termination. For real services, tune both deadlines based on request duration and downtime goals rather than copying sample numbers.

### 6.2. Testing a Stop While a Request Is Running

Use **two terminals** connected to the same Docker context.

Terminal A:

```bash
curl -v http://127.0.0.1:8080/work
```

As soon as the request begins, in Terminal B:

```bash
docker stop --time 25 signal-app-lab

docker ps -a --filter name=signal-app-lab
docker logs --timestamps signal-app-lab
```

If `/work` completes within the 15-second budget, `Shutdown` waits for the handler to return its response and then the process exits. If the request already finished before you ran `docker stop`, you did not observe the "in-flight" case on that attempt; repeat if needed.

When the program exits normally, `docker inspect` typically reports exit code 0:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' \
  signal-app-lab
```

Subsequent runs can start **the same container** again:

```bash
docker start signal-app-lab
curl http://127.0.0.1:8080/readyz
```

Do not run `docker run --name signal-app-lab` again while that name is still held by the existing container. Clean up when done:

```bash
docker stop signal-app-lab
docker rm signal-app-lab
```

### 6.3. Using Compose to Declare the Grace Period

You can express the same intent in `compose.yaml`:

```yaml
services:
  app:
    build: .
    image: signal-app:lab
    ports:
      - "127.0.0.1:8080:8080"
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 25s
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/readyz"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
```

Here `init: true` demonstrates using a tiny init for signal forwarding and child process reaping; a single-process Go app already handles signals, so init is not strictly required. The healthcheck uses `wget` from Alpine/BusyBox **inside the container**, so if you switch the runtime image to `scratch` or an image without `wget`, change the probe accordingly.

```bash
docker compose config
docker compose up -d --build
docker compose ps
docker compose stop
docker compose down
```

Run these commands only in the lab directory containing that `compose.yaml`. `docker compose down` stops and removes Compose project containers/networks; named volumes holding data you want to keep must be managed and backed up separately—never casually add `-v` to wipe volumes.

**Limitation:** `stop_grace_period` grants stop time per container; it does not set up load balancers, extra replicas, fencing, or cross-host data migration. A single-host Compose project still has a single point of failure.

## 7. Designing Workers/Consumers for Safe Shutdown

An HTTP server drains requests, while a worker drains **dequeued work**. Consider a worker consuming messages from a queue:

1. Poll a message from the broker.
2. Execute business logic.
3. Persist results durably to the database.
4. Acknowledge processing (ack) to the broker.

If the process dies after step 3 but before step 4, the broker may redeliver the message. If you ack before saving results and the container then dies, the work can be lost. Therefore, design must align with the broker's **delivery semantics** and application state, not merely running `docker stop` properly.

### 7.1. Separating Stop-Polling from Finishing Active Work

Illustrative pseudocode:

```text
on SIGTERM:
    stopping = true
    stop polling new messages
    set deadline for in-flight work

while application is running:
    if stopping:
        wait for in-flight jobs within deadline
        safely release/return unfinished jobs for retry
        close broker/database connections
        exit
    else:
        receive message with bounded timeout
        process message
        commit durable result
        ack message only after safe commit
```

This is a **conceptual algorithm**, not drop-in code for every broker. Across Kafka, RabbitMQ, SQS, or custom queues, offset commits, acks, visibility timeouts, and redelivery rules differ. Follow the ordering and semantics of your actual system.

### 7.2. Idempotency: Retrying Without Duplicating Side Effects

Suppose message `event_id=evt-001` adds loyalty points for a customer. The worker finishes processing and commits the points to the database, then crashes before acking; the broker redelivers the message after the worker restarts. If points are added again, the balance becomes wrong.

Common design:

- Attach a stable **event ID / idempotency key** to each task.
- Within a single transaction, check/record the processed event ID and update business data; a unique constraint or database concurrency control prevents two workers from double-applying.
- Ack only after the transaction succeeds.
- On redelivery, recognize the already-completed ID and ack without repeating side effects.

Pseudocode:

```text
for each message:
    begin database transaction
        if event_id not yet processed:
            update business data
            record processed_event(event_id) with UNIQUE constraint
    commit transaction
    acknowledge message
```

Checking/recording requires suitable isolation levels and constraints; a plain two-step `SELECT` then `INSERT` without concurrency guards can suffer race conditions. When external side effects exist—such as sending emails or calling payment APIs—use an **outbox pattern**, partner idempotency keys, or reconciliation workflows. No `--restart` flag creates cross-system exactly-once guarantees.

### 7.3. Long Jobs Must Checkpoint

If a batch job processes 100,000 records and keeps progress only in RAM, losing the host at record 90,000 forces restarting from scratch. Split work into smaller chunks, write checkpoints to a database or object storage, and ensure the next run knows what already completed.

Commit checkpoints at the right time—ideally in the same transaction as business outputs where possible. Marking a checkpoint complete **before** primary data is durable risks skipping work after a crash.

## 8. Container Restarts and Host Loss Are Two Different Problems

### 8.1. What Do Restart Policies Solve?

Docker supports restart policies such as `no`, `on-failure`, `always`, and `unless-stopped`. Under matching conditions, the daemon can try restarting an exited container. These policies help with process crashes on **the same Docker host**, but they neither detect nor migrate workloads when the host itself disappears.

| Mechanism | Can do | Cannot guarantee |
| --- | --- | --- |
| `docker restart CONTAINER_NAME` | Stops and restarts the same container on user command | Updating image/config or moving to another host |
| `--restart=on-failure[:N]` | Retries when PID 1 exits non-zero, up to limit | Restarting on exit 0, recovering from host loss |
| `--restart=always` | Auto-restarts per policy on Engine, including after daemon restart | Multi-host high availability |
| `--restart=unless-stopped` | Similar to always, while respecting manual stop across daemon restarts | Replacing backups or orchestration |
| Healthcheck | Reports healthy/unhealthy status for observability | Auto-restarting on standalone Docker Engine solely from unhealthy state |

Policies have rules regarding when a container counts as having started successfully and how manual stops behave. Do not assume an immediately crashing container will retry infinitely as expected. Verify actual behavior with `docker inspect`, `docker events`, daemon logs, and your Engine version's docs.

### 8.2. A Host Reboot Differs from Total Host Loss

If a host reboots cleanly and comes back up, several conditions must simultaneously hold for a service to recover:

1. The OS and Docker daemon/VM start back up.
2. Required images, volumes, filesystems, and networks remain accessible.
3. Restart policies or deployment tooling relaunch containers as intended.
4. Applications start, read persisted state, reconnect to dependencies, and become ready.

If a host is **permanently lost**, or a disk holding local data becomes inaccessible, Docker Engine on that host cannot heal itself. You need a replacement host and suitable deployment/orchestration mechanisms—such as a cluster orchestrator or failover runbook. Moving a container to another host also depends on network addressing, images, secrets, state, storage, and external services.

### 8.3. When a Host Dies, There Is No SIGTERM to Wait For

Power outages or kernel panics can occur without delivering any signal to the application. Any design that writes state only inside a shutdown handler is unreliable. To survive abrupt host loss, you need:

- Durable writes to persistent storage **during normal processing**, not deferred until stop.
- Properly ordered transactions, acks, and checkpoints.
- Recovery, reconciliation, and duplicate handling on startup.
- Client-side timeouts and retries when in-flight requests are severed.
- Backups and recovery procedures when volumes or hosts vanish.

### 8.4. Volumes Do Not Equal High Availability

Named volumes outlive individual containers on the same Docker host, yet **local Docker volumes usually live on host storage**. When a container runs on another host, the old local volume does not automatically appear there.

For systems needing multi-host failover, consider external/managed databases, replicated storage, or network storage with clear consistency semantics and backups. Match storage to the workload: mounting a single filesystem across multiple nodes does not automatically allow a database to run safely with multiple writers.

## 9. Application Recovery Contract: Startup, State, Dependencies

### 9.1. Startup Must Tolerate Re-Execution

A production application may start many times via deployments, restart policies, or failovers. Startup should:

- Reload configuration and secrets from managed sources.
- Initialize connection pools, verify dependencies with bounded deadlines, and apply retry/backoff.
- Avoid performing non-idempotent business effects merely because the process restarted.
- Use locks, leader election, or transactions if only one worker across the system should perform a given action.
- Report ready only once it can process requests safely.

For instance, automatically running database migrations **on every replica at startup** can cause contention if migrations are not concurrency-safe. Define migrations explicitly in pipelines or dedicated jobs with appropriate locking and rollback plans.

### 9.2. Prefer Keeping State Outside the Container Lifecycle

| State type | Suitable storage | Controls needed |
| --- | --- | --- |
| In-flight request | Ephemeral RAM + transaction/context | Deadlines, client retries, idempotency keys |
| Profiles/accounts/orders | Durable database | Transactions, replication, backups, migrations |
| Uploaded files or artifacts | Object storage / managed volume | Commits, access permissions, checksums, backups |
| Job progress | DB / checkpoint store | Atomicity and resumability |
| Unacked queue messages | Durable message broker | Redelivery, visibility timeout, consumer groups |
| Cache | Cache service or rebuildable memory | TTL, eviction, warm-up; never treat cache as source of truth |
| Config/secrets | Secret manager / managed config | No hardcoding in images, least-privilege access |

Docker's writable layer is suitable only for temporary data acceptable to lose when a container is replaced. Data needed for recovery must live independently of process/container lifecycles; if it must survive host loss, verify the storage backend's failure domains.

### 9.3. Client-Side Retries and Timeouts

During deployments or failovers, clients may encounter `connection reset`, timeouts, or HTTP 503. Retries improve resilience, yet are safe only for idempotent operations or operations protected against duplicates. For actions like payments, never blindly retry POST requests; use idempotency keys and status-query endpoints.

Timeouts that are too long hold threads/connections indefinitely; timeouts that are too short cause false failures while the backend is still finishing valid work. Align deadlines across clients, gateways, services, and databases.

## 10. Shutdown Timeouts and Appropriate Deployment Practices

### 10.1. Layer-by-Layer Budget Design

Suppose Docker is allowed at most 30 seconds to stop the application:

| Stage | Sample budget | Who is responsible? |
| --- | ---: | --- |
| Stop routing new work | 4 seconds | Gateway/orchestrator + readiness |
| Drain in-flight requests/jobs | 18 seconds | Application/framework |
| Flush logs, close connections/checkpoints | 4 seconds | Application and dependencies |
| Safety buffer | 4 seconds | End-to-end flow |
| **Total** | **30 seconds** | Must be less than or equal to configured grace period |

Numbers are illustrative. If a job can run for hours, extending the grace period to hours without checkpointing or resumability makes no sense. If a request exceeds the shutdown limit, the app must return work to a queue or signal the client to retry.

### 10.2. A Single Instance Cannot Guarantee Zero Downtime

Even with flawless graceful shutdown, if only **one container** serves all traffic, stopping that container creates an unavailability window for new requests. A SIGTERM handler cannot conjure up a replacement replica that does not exist.

Reducing deployment downtime generally requires multiple instances, readiness-aware reverse proxies/load balancers, rolling updates, externalized state, and traffic shifting. Standalone Compose does not inherently provide multi-host rolling updates and rescheduling like an orchestrator.

### 10.3. Do Not Use Fixed Sleeps as the Main Mechanism

A script running `sleep 30` before exiting delays shutdown without guaranteeing requests finished. Use proper signal handling, active in-flight request tracking, and real deadlines. A short pre-drain pause so load balancers observe readiness flips helps only when aligned with healthcheck intervals, propagation delays, and routing rules in your environment.

## 11. Observing and Diagnosing Unexpected Container Stops

### 11.1. Basic Diagnostic Commands

```bash
# List all containers, including stopped ones.
docker ps -a

# Status, exit code, OOM flag, and restart count.
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  CONTAINER_NAME

# Inspect configured stop timeout and stop signal.
docker inspect --format \
  'stopTimeout={{.HostConfig.StopTimeout}} stopSignal={{.Config.StopSignal}}' \
  CONTAINER_NAME

# Logs with timestamps.
docker logs --timestamps --tail 100 CONTAINER_NAME

# Stream Docker events for the container.
docker events --filter container=CONTAINER_NAME
```

Replace `CONTAINER_NAME` with an actual container name or ID. `docker events` streams continuously until interrupted. Stop timeout/signal fields may appear empty or show defaults depending on image/Engine configuration; check both the Dockerfile and runtime flags.

Key indicators to distinguish:

- `exit=0` after a controlled stop: likely the app cleaned up and exited normally.
- `exit=137`: commonly tied to `SIGKILL` termination, yet **never conclude OOM** without checking `OOMKilled` and context.
- `OOMKilled=true`: inspect memory limits, memory leaks, worker/concurrency counts, and host RAM/swap.
- `restarts` climbing steadily: possible crash loop or missing dependency. Restart policies only retry; they do not fix bugs.
- No shutdown logs: signal never reached the app, PID 1 mishandled it, process was killed instantly, or the host was lost.

### 11.2. Symptom and Action Reference Table

| Symptom | Likely possibilities | Next checks |
| --- | --- | --- |
| `docker stop` waits until deadline then kills container | Handler missed SIGTERM, hung request, grace period too short | Exec-form Dockerfile, PID 1, app logs, in-flight requests |
| Clients see 502/503 during deployment | Traffic still routed to draining instance or no healthy replica available | Readiness, LB, rollout order, connection draining |
| Container restarts and jobs run twice | Crashed after commit before ack, or non-idempotent retries | Transactions, acks, event IDs, outbox |
| Newly written files vanish after restart | Stored in replaced/deleted writable layer, or lacked fsync/commit | Volumes/DB/storage, backups, durability |
| Service fails to recover after host reboot | Docker daemon did not auto-start, misconfigured policy/volume/network | Daemon status, restart policy, dependencies |
| Host dies completely and service never starts on new host | No orchestrator/failover; state tied to old host | HA plan, registry, secrets, replicated storage |
| `docker ps` shows Up yet HTTP is unreachable | Process alive but not ready, wrong bind address, firewall | Health/readiness, app logs, port mappings |
| Container repeatedly OOM-killed | Memory limit too low, leak, or load exceeds design | `OOMKilled`, `docker stats`, profiling/resources |

### 11.3. Logs and Tracing Must Survive Incidents

When a host fails, logs stored solely on that host can be lost too. For workloads requiring post-incident forensics, ship logs, metrics, and traces to a centralized system and tag them with request IDs / job IDs for correlation. During shutdown, flush telemetry buffers within the deadline, while designing to tolerate losing a small tail of telemetry during `SIGKILL` or host loss.

Avoid logging secrets, tokens, or sensitive data. Centralized logging also requires access controls and retention policies.

## 12. Test Scenarios and Acceptance Criteria

A graceful shutdown design should only be considered trustworthy once tested under realistic scenarios. Run tests in an environment you are permitted to affect; **never stop a production Docker daemon or host** for these exercises.

| Scenario | How to test in lab | Expected result |
| --- | --- | --- |
| Stop with no active requests | `docker stop --time 25 signal-app-lab` | Shutdown logs appear and container exits within deadline |
| Stop while `/work` is running | Use two terminals as in Section 6.2 | Request finishes within deadline; server stops accepting new work |
| Stop with very short grace period | Create separate lab container with low timeout | Observe forced-kill risk; do not treat result as safe for production |
| Unannounced kill | On lab container with `--restart=no`, send `SIGKILL` | No cleanup logs; recovery relies on persisted state |
| Container crash/restart | Make a test job exit non-zero using an appropriate policy | Check exit code, restart count, idempotency |
| Start before dependency is ready | Delay database/queue startup in lab | App avoids falsely reporting ready; retries with bounds |
| Message redelivery after crash | Commit DB then simulate crash before ack | Message is redelivered without duplicating business side effects |
| Storage/network outage | Sever dependency in test environment | Bounded timeouts, alerts, retry/backoff, consistent state |
| Host reboot / host loss | Use dedicated lab VM/host with a recovery plan | Observe difference between same-host restart and cross-host failover |

### 12.1. Testing SIGKILL on a Dedicated Lab Container

To confirm shutdown hooks do not always run, use a container that **does not auto-restart** and holds no important data:

```bash
docker run -d \
  --name signal-kill-lab \
  --restart=no \
  -p 127.0.0.1:8081:8080 \
  signal-app:lab

# Read logs before killing.
docker logs --tail 10 signal-kill-lab

# Run only on the lab container just created.
docker kill --signal=KILL signal-kill-lab

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' \
  signal-kill-lab

docker logs --tail 20 signal-kill-lab
docker rm signal-kill-lab
```

After `SIGKILL`, the Go server has no opportunity to log `shutdown requested` for that stop. This demonstrates why business state can never rely solely on a SIGTERM callback.

### 12.2. Host-Loss Testing Requires an Isolated Environment

On a dedicated lab VM, you can design an exercise:

1. Run a container whose state is stored in a durable external database/queue outside the VM.
2. Submit a job and record its identifier and progress.
3. Simulate sudden VM loss using authorized lab tooling; **never run shutdown commands against a real host**.
4. Bring the workload up on another VM using your prepared procedure.
5. Verify service recovery, data correctness, duplicate-free retries, and disruption duration.

Without a second host or external storage, the test simply demonstrates that the system **does not yet support failover**, which is not a Docker bug. A single-host Docker Engine does not create high-availability infrastructure on its own.

### 12.3. Recommended Acceptance Criteria

Before declaring an application deployment-ready, require:

- The main process actually receives the stop signal; no shell wrapper swallows SIGTERM.
- Internal shutdown deadline is shorter than the Docker/Compose grace period.
- No new work is accepted while draining; in-flight requests/jobs finish or retry safely.
- Startup/readiness/healthchecks reflect real application state, not mere PID existence.
- Recoverable data is written durably; critical business operations are idempotent.
- Recovery, backup, or failover plans exist for `SIGKILL`, OOM, and host loss as required.
- Logs, metrics, and alerts cover slow shutdowns, crash loops, OOM kills, and failed recoveries.

## 13. Self-Check Questions and Design Exercise

1. Why are `docker stop` and a SIGTERM handler alone insufficient to protect data during a host power loss?
2. When Docker's wait timeout expires, which signal is normally used to forcibly terminate a Linux container? Can the application catch it?
3. Why is `ENTRYPOINT ["/app/server"]` usually better than shell-form `ENTRYPOINT /app/server` for forwarding SIGTERM?
4. Is returning `503` on readiness while draining enough on its own to stop requests from reaching a container? Which components must cooperate?
5. If requests can take 45 seconds while the grace period is only 20 seconds, what design changes are needed?
6. Why does `docker run --restart=always` fail to provide high availability if the host is permanently lost?
7. Does a local named volume surviving container replacement mean the data is accessible from another host?
8. For a message-processing worker, why must ack follow durable state commit?
9. If a worker crashes after commit but before ack, what can happen and how does idempotency handle it?
10. Why can a `running` container still not be ready?
11. If `docker inspect` reports exit code 137, what additional evidence must you inspect before blaming OOM?
12. Why must you verify both client-side retries and server-side idempotency when designing recovery for payment requests?

**Applied exercise:** Suppose you have a Java API receiving orders, a queue-reading worker, and PostgreSQL. Design a stop and recovery plan covering: (a) signals/timeouts for the API and worker; (b) how to stop accepting new work; (c) transactions and idempotency keys; (d) data storage and backups; (e) readiness; (f) permanent loss of the VM hosting Docker Engine; and (g) tests confirming zero lost or double-processed orders. Explain which responsibilities belong to the **application**, **Docker Engine**, and **orchestration/storage infrastructure**.

**Key takeaway:** Designing for SIGTERM lets applications stop cleanly; designing for SIGKILL and host loss forces applications to persist durable state, stay idempotent, and follow tested recovery procedures. Docker restart policies can relaunch processes on the same host, while surviving host failures depends on multi-component architecture, storage, routing, backups, and orchestration.
