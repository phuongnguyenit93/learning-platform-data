# Coordinating Graceful Shutdown with Version Updates

## 1. Why Can Deploying a New Image Drop Requests Even While the Old Container Is Running?

A Docker-hosted API is updated from version `v1` to `v2`. The pipeline builds and pushes the new image, passes tests, and invokes `docker compose up -d`. The operator sees the `v2` container running and assumes the release is complete. Yet during those few seconds of cutover, users encounter HTTP 502 errors, an order-processing job executes twice, and a WebSocket drops.

The root cause is usually not the new image. **The old container was told to stop while still processing work**, and the proxy/worker/queue layers were not coordinated:

- The reverse proxy kept routing new connections into a container preparing to stop.
- The app received `SIGTERM`, yet the entrypoint failed to forward the signal to the actual process.
- A request takes 20 seconds, while the default or configured stop timeout gives only a few seconds.
- The process was forcibly terminated before finishing requests, flushing logs, committing transactions, or returning un-ACKed messages.
- The new version started before dependencies or database migrations were compatible.
- The system conflated process **running**, container **healthy**, application **ready**, and business **safe to receive traffic**.

The topic **"Coordinating Graceful Shutdown with Version Updates"** belongs to the **Deployment and Recovery** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. The goal is not merely understanding Docker Engine, images/containers, networking/volumes, Dockerfile, BuildKit, and Compose, but applying that knowledge to update services with controlled disruption, data integrity, and security risk management.

After this lesson, you will be able to:

1. Explain how *graceful shutdown* differs from forced termination, container restarts, and container recreation.
2. Trace the path `SIGTERM → stop accepting work → drain → complete/roll back in-flight work → close resources → exit`.
3. Understand the roles of `PID 1`, Dockerfile exec-form, `STOPSIGNAL`, `init: true`, and signal forwarding.
4. Align **drain duration** with `docker stop --timeout`, Compose `stop_grace_period`, and real shutdown deadlines.
5. Design readiness/healthchecks, load balancer draining, connection timeouts, long-lived streams, and retries.
6. Protect transactions, worker queues, message acknowledgments, and volume data during updates.
7. Distinguish **Compose recreate** from **Swarm rolling updates**, and understand `start-first`/`stop-first` and their limits.
8. Practice with a small Node.js app handling `SIGTERM` to observe in-flight HTTP requests during an image update.
9. Prepare **rollback/fix-forward**, version compatibility, schema migrations, and runtime image digest verification.
10. Use runbooks/troubleshooting tables to investigate dropped connections, pending tasks, `SIGKILL`, slow deploys, or job replays.

**Important assumption:** Graceful shutdown **reduces risk** rather than guaranteeing zero downtime, exactly-once processing, or keeping connections alive indefinitely. Outcomes depend on work duration, topology, health/readiness, replica counts, load balancers, and timeout policies.

## 2. Container Lifecycle During a Version Update

### 2.1 "Swapping the Image" Does Not Edit the Old Container's Filesystem

A Docker image is an artifact used to create containers. Once you build/pull a new image:

- A running container **does not automatically change** its filesystem or binary.
- `docker restart` or `docker compose restart` restarts the existing container and **does not pick up the new image**.
- Creating a container from image `v2` to replace `v1` requires the corresponding deploy/recreate/rolling-update operation.
- If you modify security flags, environment variables, mounts, networks, logging, or healthchecks, merely editing the Compose file and calling `restart` will not apply creation-time attributes.

Therefore, deployment has at least two jobs: **releasing the exact new image** and **shifting workload/traffic from old containers to new containers**.

### 2.2 Ideal Timeline

```mermaid
sequenceDiagram
    participant U as Client
    participant L as Edge proxy / LB
    participant O as Deploy controller
    participant V1 as Container v1
    participant V2 as Container v2
    O->>V2: Create v2 / startup / warm-up
    V2-->>O: Ready per application criteria
    O->>L: Add v2 to backend pool
    O->>L: Stop sending new traffic to v1
    L-->>V1: In-flight requests continue
    O->>V1: Send stop signal (typically SIGTERM)
    V1->>V1: Drain, finish requests/jobs, flush
    V1-->>O: Exit 0 on completion
    L->>V2: New requests
    U->>L: Post-cutover requests
```

This diagram shows the **operational coordination flow**. Do not assume every Docker Compose or Swarm command **automatically executes all steps**. For instance, standalone Compose provides neither canary traffic routing nor external LB draining; those belong at the proxy/LB layer by design.

### 2.3 Timeline During an Ungraceful Shutdown

```mermaid
flowchart LR
    OLD["Container v1 handling a 20s request"] --> TERM["Docker sends SIGTERM"]
    TERM --> IGNORE["Process misses signal / does not drain"]
    IGNORE --> TIMEOUT["Grace timeout expires"]
    TIMEOUT --> KILL["SIGKILL / forced termination"]
    KILL --> ERR["Request resets, transaction needs recovery / message may replay"]
    ERR --> RETRY["Client retries or operator recovers"]
```

Similarly, if the app handles the signal yet the grace period is **shorter** than the time needed to finish work, forced termination still happens. Adding a signal handler without budgeting timeouts is insufficient.

### 2.4 Three Deployment Milestones to Measure Separately

| Milestone | Question | Evidence |
| --- | --- | --- |
| **Artifact ready** | Does `v2` match source, dependencies, digest, and tests? | Registry digest, CI tests, SBOM/scan |
| **New process ready** | Has the new container started and served real requests? | App readiness, dependency checks, smoke tests |
| **Old process drained** | Did the old container stop accepting new work and finish in-flight work? | In-flight metrics, process logs, queue offsets, exit status |

A pipeline checking only that `docker compose ps` shows `Up` does not prove these three milestones.

## 3. Graceful Shutdown Is a Coordinated Protocol

### 3.1 Operational Definition

*Graceful shutdown* is the sequence where an application **receives a stop request**, stops accepting new work, properly resolves remaining work, and exits predictably.

An API typically needs to:

1. Set `draining=true` so readiness/edge stops routing to it.
2. Stop accepting new TCP connections or HTTP requests.
3. Wait for in-flight requests up to a deadline.
4. Finish transactions/flush state per DB driver semantics.
5. Stop background schedulers and consumer loops.
6. Close DB pools, sockets, streams, and telemetry exporters in order.
7. Log a **secret-free** summary and exit with an appropriate code.

A queue worker may follow a different order: **stop fetching new messages → complete/ACK finishable jobs → NACK/requeue or let visibility timeout reclaim unfinished jobs → exit**.

### 3.2 Graceful Shutdown Does Not Mean Waiting Forever

If an upload request lasts hours, a container cannot block deployments indefinitely. Enforce a **deadline** and business contract:

- Short requests: usually allowed to complete within the grace window.
- Long requests: return an async job ID, support resume/chunking, or checkpoint.
- WebSockets/streams: notify the client that the server is going away so clients reconnect per protocol.
- Queue jobs: cooperative cancellation, idempotency, checkpoints, and retries.
- DB transactions: enforce sensible timeouts; commit/roll back before the deadline.
- Forced kill after deadline: document what gets **replayed/recovered** if the process dies.

A resilient system does not assume **every task finishes before Docker sends `SIGKILL`**; it must preserve correctness even under sudden power loss or kernel crashes with no `SIGTERM` at all.

### 3.3 Application Draining vs. Load Balancer Draining

**Application draining:** the process refuses new work and holds/closes resources cleanly.

**Traffic draining:** the edge proxy/LB removes the old backend from new-request rotation, optionally waiting for existing connections/draining timeouts before closing.

If the app starts draining **while** the LB still sends new connections, clients may hit `503` or connection resets; sometimes that is intentional rather than processing risky work, yet it is not zero downtime.

**Workflows should proactively deregister the old backend before sending `SIGTERM`**, wait for LB propagation/connection draining, and then stop the process with sufficient grace. Compose has no built-in "pre-stop hook and external LB lifecycle" doing all of this automatically.

### 3.4 Readiness States Must Carry Clear Meaning

| State | Process Running? | Accepts New Work? | Expected Orchestrator Action |
| --- | --- | --- | --- |
| Starting | Yes | Not yet | Do not route production traffic |
| Ready | Yes | Yes | Route traffic |
| Draining | Yes | **No** | LB stops sending new traffic, waits for in-flight |
| Stopping | Possibly | No | Wait for close/flush until deadline |
| Exited | No | No | Replace task/container, record status |
| Failed | Yes/no | Untrusted | Do not route; investigate/restart/roll back |

**A passing healthcheck does not automatically imply readiness.** Docker healthchecks run inside the container; standalone Compose/Engine does not automatically update an external LB pool based solely on `healthy`.

## 4. How Does Docker Engine Send Stop Signals?

### 4.1 `docker stop` Usually Starts with a Soft Signal

For Linux containers, Docker Engine sends the container's **stop signal** to its main process (per `STOPSIGNAL`/`StopSignal`, commonly defaulting to `SIGTERM`), waits for a timeout, and force-terminates if the process has not exited.

Example on an **owned lab container**:

```bash
docker stop --timeout 30 <verified-lab-container>
```

This waits roughly 30 seconds before forcing termination if needed. Actual behavior depends on daemon/OS/container stop configuration. Never use `--timeout -1` (waiting indefinitely if CLI allows) as a production fix without evaluating timeouts and upstream availability.

### 4.2 Stop Signals, Timeouts, and Forced Termination

| Component | Role | What to Remember |
| --- | --- | --- |
| `SIGTERM` | Notifies the process to terminate | App must handle it or follow default signal action |
| `STOPSIGNAL` | Sets the signal Docker sends on stop | Does not extend the wait time |
| `docker stop --timeout N` | Grants a grace window during stop | Does not guarantee the app stops receiving traffic in time |
| Compose `stop_signal` | Overrides the service's stop signal | Ensure the app handles that exact signal |
| Compose `stop_grace_period` | Sets the wait duration before forced kill | Must exceed expected drain time and fit within SLO |
| `SIGKILL` | Terminates a process unconditionally | Skips user-space cleanup handlers |
| Exit code | Process/container exit status | 137 often corresponds to `SIGKILL` but **can be OOM**, not proof of stop timeout |

Docker Engine on Linux commonly defaults to a **10-second** stop timeout if unconfigured; Windows containers and orchestrators may have different defaults. Set explicit timeouts rather than relying on defaults for long-running requests/jobs.

### 4.3 `docker kill` Is Not an Intentional Shutdown Path

```bash
# DO NOT use as a default production rollout action.
docker kill <verified-container-id>
```

`docker kill` defaults to `SIGKILL` on Linux, bypassing normal cleanup. You can send another signal via `--signal` in **lab** tests; however, for controlled version replacements, prefer stop/recreate/rolling updates with appropriate signals and grace periods.

**Never use `docker kill` to "speed up deploys"** while a container holds active transactions, write queues, or unflushed state.

### 4.4 `docker restart` Differs from `docker compose up`

```bash
# Restarts the existing container; DOES NOT change the image.
docker restart <verified-container-id>
```

`docker restart` stops and restarts an existing container. `docker compose restart` does the same at Compose service level: it does not swap images, code, or creation-time config.

To apply image `v2`, create new containers from the new artifact via Compose/Swarm/deploy tooling. Graceful stop helps in both restarts and recreations, though **deploy goals and version-change risks** apply specifically to image updates.

### 4.5 Effective Deadlines May Be Shorter Than You Think

When pipeline, Docker Engine, and load balancer all enforce timeouts:

```text
CI job timeout           = 120 seconds
Deployment step timeout  = 60 seconds
LB connection drain      = 20 seconds
Docker stop grace        = 30 seconds
App hard shutdown        = 25 seconds
DB transaction timeout   = 15 seconds
```

These numbers are **illustrative**, not default recommendations. If a CI job cancels after 15 seconds while the app needs 25 seconds to drain, your "30-second grace plan" can be cut short externally.

Establish a **layered timeout budget**—for instance, making the app's hard deadline shorter than stop grace with a safety margin, and giving the deployment step enough room for startup, draining, and verification. Never set every timeout equal and assume they run strictly sequentially.

## 5. PID 1, ENTRYPOINT, and Container Signal Handling

### 5.1 Signals Go to the Main Process

Docker delivers the stop signal to the container's managed main process, typically **PID 1 in the PID namespace**. If the app is wrapped inside a shell script rather than being PID 1, verify whether the wrapper **forwards signals**.

Poor Dockerfile form if you want signals reaching Node directly:

```dockerfile
# Shell form: invokes via /bin/sh -c and can break signal forwarding.
CMD node server.mjs
```

Better pattern for a Node application:

```dockerfile
# Exec form: executes the app process directly.
CMD ["node", "server.mjs"]
```

**Shell form does not make every container "unstoppable,"** yet it inserts a shell layer prone to signal/child-process issues whenever the shell fails to `exec` the binary.

### 5.2 Entrypoint Scripts Should Use `exec` When Appropriate

An entrypoint shell script can run setup tasks and then replace itself with the app:

```sh
#!/bin/sh
set -eu

# Setup without printing secrets...
echo "starting service" >&2

exec node /app/server.mjs
```

`exec` replaces the shell process with the Node process so signals hit the app directly and the exit status reflects the app.

If an entrypoint must manage **multiple child processes**, `exec` on a single child is not enough: use a proper process supervisor/init supporting signal forwarding, zombie reaping, and child shutdown policies.

### 5.3 Signals in Multi-Process Shell Wrappers

Pattern to avoid:

```sh
#!/bin/sh
node /app/server.mjs &
node /app/worker.mjs &
wait
```

Without explicit signal traps/forwarding and proper wait/error handling, the shell may exit before children finish draining. Docker has no visibility into internal shell background jobs.

Better options:

- Follow **one main service process per container** where appropriate.
- Use a trusted, tested init/supervisor when multiple processes are unavoidable.
- Split workers into **separate services/containers** for clear lifecycle orchestration.
- Write `SIGTERM` forwarding and child completion tests, not just checking container exit.

### 5.4 What Does `init: true` Help With?

In Compose, a service can declare:

```yaml
services:
  api:
    image: example/api:lab
    init: true
```

This tells Docker to inject a minimal init process providing **signal forwarding and reaping of orphaned child processes** per Engine capabilities.

It **does not write graceful shutdown logic** for your app, force child processes to flush state, or prevent DB transactions from being killed on timeout. For an app already handling `SIGTERM`, `init` resolves certain PID 1/child quirks—still verify with real stop tests.

### 5.5 `STOPSIGNAL` and `stop_signal` Must Match the Framework

Dockerfile:

```dockerfile
STOPSIGNAL SIGTERM
```

Compose:

```yaml
services:
  api:
    image: example/api:lab
    stop_signal: SIGTERM
    stop_grace_period: 40s
```

If a framework expects `SIGINT` or another signal for graceful shutdown, configure it explicitly. Never switch to `SIGKILL` and expect cleanup to run.

When Dockerfile and Compose specify different stop signals, inspect the **actual running container config** and orchestrator behavior instead of guessing from an older file.

### 5.6 Linux PID 1 Has Special Signal Semantics

PID 1 processes inside a Linux namespace have special default signal disposition rules in certain situations. Therefore, **never assume "default `SIGTERM` always kills a process immediately"** when an app registers no handler. Verify with a real container:

```bash
docker inspect \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}} {{.Config.StopSignal}}' \
  <verified-container-id>
```

This reflects image/container configuration, not proof that cleanup runs. Observe logs, signals, in-flight work, and exit codes in a lab.

## 6. Readiness, Healthchecks, and Stopping New Traffic

### 6.1 Liveness, Startup, and Readiness Solve Different Problems

| Probe Type | Question | What Should Failure Mean? |
| --- | --- | --- |
| Startup | Has the app initialized enough to begin other checks? | Do not send production traffic yet |
| Liveness | Is the process stuck/broken and needing recovery? | Orchestrator-dependent; may restart |
| Readiness | Should the app **accept new work right now**? | Pull from backend pool; keep running to drain |
| Business health | Do critical business paths work properly? | Investigate downstream/schema/behavior |

Docker `HEALTHCHECK` is an Engine-level container check. It **does not provide the full probe semantics and LB routing of Kubernetes**. In standalone Compose, an `unhealthy` service does not mean an external reverse proxy has removed it from upstream.

### 6.2 APIs Should Reflect Draining State

Example app endpoints:

```text
GET /live
  -> 200 if process is alive and event loop responds

GET /ready
  -> 200 if startup finished and accepting new requests
  -> 503 if draining or not ready yet

GET /version
  -> non-sensitive revision and image build metadata
```

Upon receiving `SIGTERM`, the app flips `ready=false` before closing its listener. If the LB polls health checks, it can detect the unready backend and stop routing new traffic. Still, propagation delay and probe intervals can exceed the time the listener stays open.

**Never rely solely on readiness polling to stop traffic on time.** For high-SLO releases, explicitly deregister the backend at the LB before sending `SIGTERM`, or enforce a measured **pre-drain window**.

### 6.3 Graceful HTTP Listener Shutdown Does Not Keep TCP Connections Alive Forever

On shutdown, an HTTP server should:

- Stop accepting new connections.
- Reject unstarted new requests or wait for the proxy to stop routing.
- Wait for responses on in-flight requests within a deadline.
- Handle idle keep-alive connections per framework API.
- Signal clients to reconnect for WebSocket/gRPC streams.
- Close pools/telemetry only after requests truly complete.

**Connections cannot survive process exit.** Long-lived connections need a reconnection protocol; the server sends a "going away" frame per protocol and clients resume from a checkpoint.

### 6.4 Retries Are Safe Only with Idempotency

If `POST /orders` resets after the server commits a DB transaction but before returning the response, the client cannot tell whether it succeeded. Blind retries can create duplicate orders.

Solutions:

- **Idempotency keys** paired with unique constraints or durable deduplication.
- Clear transaction boundaries and consistent commit/response semantics.
- Bounded client timeouts/retries with backoff.
- Correlation ID logging without PII/secrets.
- Business recovery/reconciliation for uncertain outcomes.

Graceful draining reduces the chance of mid-flight resets, yet **never replaces exactly-once/business idempotency design**.

## 7. Worker Queues, Jobs, and Transactions During Process Stop

### 7.1 HTTP Requests and Queue Messages Have Different Lifecycles

An HTTP API faces **client timeouts** and external LBs. A queue worker relies on **acknowledgments, visibility timeouts, consumer group ownership, and message redelivery**.

Suppose a worker is processing 10 jobs when `SIGTERM` arrives:

1. Set `accepting=false` to stop polling/fetching new jobs.
2. Never ACK unfinished jobs prematurely.
3. Wait for active jobs up to the deadline.
4. Commit data/side effects and ACK finished jobs per queue protocol.
5. For unfinished jobs, roll back/requeue/NACK or let the lease/visibility timeout expire per **queue semantics**.
6. Close connections cleanly and save necessary checkpoints.
7. Exit before stop grace; if killed, rely on redelivery/idempotency.

### 7.2 Never ACK Early and Never Assume Exactly-Once

If a worker ACKs on receipt and writes to the DB afterward, a `SIGKILL` in between **drops work the queue will not redeliver**.

If a worker writes to the DB first and ACKs afterward, a `SIGKILL` right after commit causes redelivery and duplicate execution.

No trivial ordering guarantees exactly-once across all systems. Use **idempotent consumers, transactional outbox/inbox, deduplication, or broker transactions** as supported by your backend.

### 7.3 Long Jobs Need Checkpoints and Cooperative Cancellation

Suppose a reporting job takes 15 minutes while stop grace is 30 seconds. Do not bump `stop_grace_period` to 20 minutes and stall deployments indefinitely if the app can checkpoint:

- Break work into small steps with durable state.
- Write checkpoints atomically and verify them.
- Support resuming from the last incomplete step.
- Avoid writing final output before all data is ready.
- Use leases/heartbeats so another worker can reclaim crashed jobs.

**Graceful shutdown does not turn a container into durable state storage.** Persist state in a database, volume, object store, or queue—not just a container's writable layer.

### 7.4 Scheduled Jobs Across Multiple Replicas

During an overlapping rollout between v1 and v2 (such as Swarm `start-first`), two replicas can run periodic schedulers concurrently without leader election or distributed locking.

Possible consequences:

- Sending emails/notifications twice.
- Double-charging customers.
- Writing duplicate reports.
- Running two DB migrations simultaneously.

Fix: separate scheduled workers from API replicas, use queues/leader leases, idempotency, unique constraints, and explicit job ownership. **Never rely on "only one container exists" if your release strategy allows two versions to overlap.**

### 7.5 Redis Streams, RabbitMQ, Kafka: Each Broker Has Its Own Semantics

No single shutdown runbook applies verbatim to every broker:

- Kafka consumer groups involve rebalances, offset commits, and partition assignments.
- RabbitMQ involves manual ACK/NACK, prefetch counts, and requeuing.
- Redis Streams involve pending entries, consumer groups, and claim/retry mechanisms.
- Cloud queues involve visibility timeouts, dead-letter queues, and lease extensions.

When writing a queue worker's `SIGTERM` handler, inspect the **exact library/driver API** and verify crash recovery under forced kills. Never just call `connection.close()` and assume every message executes once.

## 8. Databases, Volumes, and Consistency During Rollout

### 8.1 Never Edit Volumes Directly to Update Code

Ship code updates as new images while keeping persistent data in named volumes, managed bind mounts, or external databases. When containers are recreated, data volumes persist.

**Never run `docker compose down --volumes` to update versions** on stacks with databases/uploads; that flag can delete project volumes. Likewise, never delete `/var/lib/docker/volumes` or DB WAL files to "reset" an app before rollout.

### 8.2 Graceful Shutdown Is Not Enough When DB Transactions Exceed the Deadline

A request may hold an open transaction and table locks when `SIGTERM` arrives:

- Reject new transactions.
- Wait for in-flight transactions to finish when possible.
- Enforce sensible query/transaction timeouts.
- If the deadline nears, safely roll back/cancel via the driver.
- Close connection pools after requests finish.
- If killed forcibly, the DB relies on its own transaction rollback/crash recovery.

Never write a `SIGTERM` handler that immediately calls `process.exit(0)`: the app may leave uncommitted writes or un-ACKed messages.

### 8.3 Do Not Confuse App Rollout with Database Recovery

Graceful shutdown prevents some process-replacement errors, yet never replaces:

- Backups and restore drills.
- Database WAL/PITR and high availability.
- Schema migration planning.
- Idempotent commands and workers.
- Credential rotation and certificate lifecycles.
- Crash safety after sudden host power loss or `kill -9`.

For stateful services, image rollback alone may not safely revert schemas or data.

### 8.4 Coordinating Schema Changes with Image Updates

If `v2` needs a new column that `v1` does not understand, use **expand → migrate → contract**:

1. **Expand:** modify the schema so `v1` keeps working—e.g., add a nullable column or feature flag.
2. **Deploy v2:** the app tolerates coexisting `v1`/`v2` instances for a window.
3. **Migrate/backfill:** run under control, monitor progress, and avoid heavy locks.
4. **Verify:** both business behavior and telemetry pass.
5. **Contract:** drop legacy fields/constraints only once no `v1`/legacy consumers or rollback windows remain.

Never place breaking DB migrations in each replica's startup script; under `start-first`, both versions run concurrently.

### 8.5 Why "Image Rollback" Is Not Always "System Rollback"

Image `v1` may still sit in the registry, yet while `v2` ran:

- The schema changed incompatibly for `v1`.
- New data was written in a new format.
- New event payload versions went to queues.
- Credentials/certificates rotated.
- Downstream API contracts changed.

Always evaluate **data compatibility and external side effects** before rolling back. In some cases, a **fix-forward** is faster and less risky than reverting to the old image.

## 9. Resource Limits, OOM, and Shutdown Duration

### 9.1 OOM Kills Bypass Graceful Handlers

If a container exceeds its memory limit or the host OOM killer targets its process, the process dies immediately and **never runs `SIGTERM` cleanup**.

```bash
docker inspect \
  --format '{{.State.OOMKilled}} {{.State.ExitCode}} {{.State.FinishedAt}}' \
  <verified-container-id>
```

Exit code `137` alone does not distinguish **Docker's forced `SIGKILL` after timeout** from an **OOM kill** or external signal. Inspect `OOMKilled`, container events, kernel/host logs, and stop timelines. Because recreate may erase container metadata, capture logs and metrics centrally beforehand.

### 9.2 Draining Requires CPU, Memory, and Network Headroom

During shutdown, the system may simultaneously:

- Finish in-flight memory-holding requests.
- Flush buffers, telemetry, and DB operations.
- Tear down connections.
- Write checkpoints/state.
- Start warming up the new version and opening new connection pools.

If a release runs two versions concurrently (`start-first`), budget **enough resources for overlap**, not just one replica set. If the cluster lacks CPU/RAM, new tasks stall in pending or OOM, defeating `start-first` availability.

### 9.3 Grace Periods Must Fit Within Release Budgets

With an 8-second request and a 20-second app hard shutdown deadline, a 30-second stop grace leaves healthy buffer. If requests take 2 minutes while stop grace is 30 seconds, decide:

- Can request duration be reduced or moved to an async API?
- Can edge pre-drain handle a 2-minute window?
- Should stop grace and deployment/CI timeouts increase within SLO?
- If killed mid-flight, do retries and data remain consistent?

**Never raise timeouts merely to mask an application deadlock.** Timeouts bound blast radius; hung shutdowns must be observed and fixed.

### 9.4 Signals Must Be Tested Under Failure Conditions

Test at least:

- Idle container with zero requests.
- Container handling one slow request.
- High concurrency of in-flight requests.
- Slow DB queries.
- Queue worker about to ACK a job.
- Upstream LB holding idle/keep-alive connections.
- Simulated OOM/`SIGKILL` **only in lab** to validate crash safety—never in production.

Ensure correctness never depends unconditionally on receiving `SIGTERM`, given power outages or kernel crashes.

## 10. Docker Compose: Applying Graceful Stop During Container Recreation

### 10.1 Compose Manages an App on One Engine

Standalone Docker Compose manages containers/networks/volumes on **a single Docker Engine context**. When `docker compose up` detects image/config changes, it stops and **recreates containers** per the desired model.

This **does not turn Compose into a multi-node rolling orchestrator**. With **one replica and one published host port**, there is a gap while the old container stops and the new one starts; never assume zero downtime. Eliminating disruption requires multiple backends behind an LB and controlled traffic shifting.

### 10.2 Relevant Compose Fields

```yaml
services:
  api:
    image: example/api:v2
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s
    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.mjs"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s
    restart: unless-stopped
```

Field summary:

| Field | Effect | What It Does Not Guarantee |
| --- | --- | --- |
| `init: true` | Minimal init for signal forwarding/child reaping | Does not implement app shutdown handlers |
| `stop_signal` | Signal Docker sends on stop | Does not extend grace timeout |
| `stop_grace_period` | Wait time before forced kill | Does not drain an external LB |
| `healthcheck` | Evaluates container health | Does not make standalone Compose update external LB backends |
| `restart` | Engine restart policy on exit/failure | Does not roll out new images |
| `ports` | Publishes host ports on Docker Engine | Does not load-balance URLs across versions |

Some fields/behaviors vary across Docker Compose/Engine versions; verify the model with `docker compose config --quiet`, runtime inspection, and live probes rather than reading YAML alone.

### 10.3 Commonly Confused Deployment Commands

```bash
# Pulls images for services defining image: per policy.
docker compose pull

# Builds images for services defining build: in Compose.
docker compose build

# Applies the model; recreates containers when image/config differs.
docker compose up -d

# Forces recreation even if Engine thinks image/config are unchanged.
docker compose up -d --force-recreate

# Restarts existing containers only; does not swap images.
docker compose restart
```

**Note:** `docker compose pull` does not rebuild locally built `build:` images from a new Dockerfile/base; `docker compose build` does not replace running containers; `restart` does not deploy new artifacts. Execute the sequence matching your image source of truth and verify the running container's image afterward.

### 10.4 `docker compose stop` vs. `down`

```bash
# Stops containers while keeping container/resource objects per scope.
docker compose stop

# Stops and removes project containers/networks per Compose lifecycle.
docker compose down
```

Both respect stop grace, yet `down` performs teardown. `docker compose down --volumes` **can delete named/anonymous volumes in scope**, posing high risk to databases/uploads. Never use `down -v` by default during version updates.

To stop one specific service:

```bash
docker compose stop api
```

Check service dependencies, jobs, and LBs before stopping. A passing app healthcheck does not guarantee background queue jobs have finished draining.

### 10.5 Pre-Release Steps for Single-Host Compose

1. Build/pull the approved image, capture its digest, and verify compatibility.
2. Take DB backups and confirm a compatible schema migration plan.
3. Verify `stop_grace_period` suits request/job durations.
4. Halt traffic or route to maintenance/alternate backends via **external proxy/LB** if needed.
5. Wait for in-flight requests to drop to acceptable levels via metrics.
6. Run `docker compose up -d` to apply the new image/model.
7. Verify the new container is running/healthy and passes business smoke tests.
8. Restore traffic and monitor error rates and latency.
9. Verify the real image ID/digest and keep a rollback plan ready.

Single-replica Compose **does not automate steps 4 and 5**. Those are operational steps integrated at the network/edge layer; never assume `stop_grace_period` alone eliminates downtime.

## 11. Lab A — Writing an HTTP Service Handling `SIGTERM` and In-Flight Requests

**Goal:** build a dependency-free Node.js HTTP service exposing `/ready`, `/live`, `/version`, and a `/slow` endpoint taking 12 seconds. When Docker sends `SIGTERM`, the app stops accepting new connections, waits for in-flight requests up to a deadline, and exits while logging key milestones.

**Prerequisites:** Docker Engine with Linux containers, Docker Compose plugin or Docker CLI on an **isolated/personal lab host**, ability to pull `node:24-alpine`, free loopback port `18095`, and a POSIX shell for demo commands. Never run on production Engines or shared runners. All data is dummy fixtures with no real secrets/DBs.

### 11.1 Lab File Structure

```text
graceful-update-lab-005/
├── Dockerfile
├── server.mjs
├── healthcheck.mjs
├── compose.yaml
└── .dockerignore
```

Before creating resources, confirm the Compose project `graceful-update-lab-005` does not already exist on your Engine. If it collides, pick another lab name across all commands rather than deleting someone else's environment.

### 11.2 Dockerfile Using Exec-Form

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

WORKDIR /app

ARG APP_VERSION=v1
ENV APP_VERSION=${APP_VERSION}
ENV NODE_ENV=production

COPY --chown=node:node server.mjs healthcheck.mjs ./

USER node
EXPOSE 8080
STOPSIGNAL SIGTERM
CMD ["node", "/app/server.mjs"]
```

Explanation:

- Uses a Node.js runtime image—**no `npm install` needed** for this lab.
- `CMD` uses **exec form**, avoiding a `sh -c` wrapper; Node receives signals directly or via Docker's init if enabled.
- `STOPSIGNAL SIGTERM` declares the expected stop signal.
- `USER node` avoids running the application process as root.
- `APP_VERSION` is **non-sensitive** version metadata; never pass passwords/tokens in Docker build `ARG`s.
- `EXPOSE 8080` is metadata; the host loopback port is mapped later in Compose `ports`.
- For production, pin the base image digest, lock dependencies, and scan for CVEs—never assume `node:24-alpine` is immutable over time.

### 11.3 Source Code with Deadline and `SIGTERM` Logging

Create `server.mjs`:

```javascript
import http from "node:http";

const version = process.env.APP_VERSION || "unknown";
const port = 8080;
const slowMs = 12_000;
const shutdownDeadlineMs = 20_000;

let ready = false;
let draining = false;
let active = 0;
let shutdownStarted = false;

const server = http.createServer((req, res) => {
  if (req.url === "/live") {
    res.writeHead(200, { "content-type": "text/plain" });
    res.end("alive\n");
    return;
  }

  if (req.url === "/ready") {
    const status = ready && !draining ? 200 : 503;
    res.writeHead(status, { "content-type": "text/plain" });
    res.end(status === 200 ? "ready\n" : "draining\n");
    return;
  }

  if (!ready || draining) {
    res.writeHead(503, {
      "content-type": "text/plain",
      "connection": "close"
    });
    res.end("service unavailable\n");
    return;
  }

  active += 1;
  res.once("close", () => {
    active -= 1;
    console.log("request closed; active=" + active);
  });

  const delay = req.url === "/slow" ? slowMs : 0;

  setTimeout(() => {
    if (res.destroyed) return;
    res.writeHead(200, { "content-type": "text/plain" });
    res.end("version=" + version + " active=" + active + "\n");
  }, delay);
});

server.listen(port, "0.0.0.0", () => {
  ready = true;
  console.log("listening port=" + port + " version=" + version);
});

function gracefulStop(signal) {
  if (shutdownStarted) return;
  shutdownStarted = true;
  draining = true;
  ready = false;
  console.log("shutdown signal=" + signal + " active=" + active);

  // Stop accepting new connections; allow in-flight requests to finish.
  server.close((err) => {
    if (err) {
      console.error("server close error:", err.message);
      process.exitCode = 1;
    } else {
      console.log("graceful shutdown complete");
      process.exitCode = 0;
    }
  });

  // Node 24: close remaining idle HTTP keep-alive connections.
  server.closeIdleConnections?.();

  const hardDeadline = setTimeout(() => {
    console.error("shutdown deadline exceeded; active=" + active);
    // Lab: cut remaining HTTP connections and exit with error.
    server.closeAllConnections?.();
    process.exit(1);
  }, shutdownDeadlineMs);
  hardDeadline.unref();
}

process.once("SIGTERM", () => gracefulStop("SIGTERM"));
process.once("SIGINT", () => gracefulStop("SIGINT"));
```

**Significance of this Node pattern:** when `SIGTERM` arrives, `server.close()` stops accepting new connections and waits for active requests per Node HTTP server semantics. The 20-second timeout is an **internal lab deadline**, shorter than the 30-second Compose grace period we will configure. Because the app opens no DB/queue, no extra transaction/ACK cleanup is shown. If using WebSockets, HTTP/2, gRPC, uploads, or worker threads, dedicated draining logic is needed; **`server.closeAllConnections()` does not automatically close upgraded WebSocket connections**.

This code targets Node 24; `closeIdleConnections`/`closeAllConnections` APIs depend on Node version. It is an educational demo, not a replacement for stress tests or a production server with TLS, auth, timeouts, and memory limits.

### 11.4 Healthcheck Using Node Standard Library

Create `healthcheck.mjs`:

```javascript
import http from "node:http";

const req = http.get(
  "http://127.0.0.1:8080/ready",
  { timeout: 2000 },
  (res) => {
    res.resume();
    res.on("end", () => {
      process.exit(res.statusCode === 200 ? 0 : 1);
    });
  }
);

req.on("timeout", () => req.destroy(new Error("timeout")));
req.on("error", () => process.exit(1));
```

The healthcheck executes **inside the app container**, so `127.0.0.1:8080` is the container's loopback. It does not reflect whether external host clients can connect via published ports or an external LB.

### 11.5 Why Track Active Requests with the `close` Event?

A request can complete normally or be aborted by the client. `res.once("close", ...)` decrements `active` whenever the response closes. This counter illustrates lab behavior; real systems require framework-specific concurrency metrics, request timeouts, and proper resource cleanup.

If an app uses streams or chunked responses, request handlers may need an abort signal to stop downstream work once the client closes the socket. Avoid writing sensitive data or triggering side effects after cancellation without explicit business rules.

## 12. Lab B — Compose Replaces `v1` with `v2` and Observes Graceful Stop

### 12.1 Compose File for Two Image Versions

Create `compose.yaml` inside `graceful-update-lab-005`:

```yaml
name: graceful-update-lab-005

services:
  api:
    image: graceful-update-lab-005:${IMAGE_TAG:-v1}
    build:
      context: .
      dockerfile: Dockerfile
      args:
        APP_VERSION: "${IMAGE_TAG:-v1}"
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s
    ports:
      - "127.0.0.1:18095:8080"
    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.mjs"]
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 5s
    restart: "no"
```

`IMAGE_TAG` uses **Compose variable interpolation**, supplied via environment variables when invoking Compose. This project uses **a single replica** and a host loopback port, so **it does not demonstrate zero downtime**. With a remote Docker Engine, loopback belongs to the **daemon host**, not the CLI machine; this lab assumes a local Engine.

### 12.2 `.dockerignore`

```dockerignore
.git
node_modules/
.env
.env.*
secrets/
backups/
*.pem
*.key
*.log
```

Excludes unnecessary/sensitive files from the build context. Never place tokens in `ARG`, `ENV`, sample code, or logs.

### 12.3 Preflight

Inside the lab directory:

```bash
docker context show
docker version
docker compose version
docker compose config --quiet
docker compose config --services
```

Verify TCP port `18095` has no listener owned by anything else. If occupied, choose another lab port consistently in both YAML and `curl`—never remove another workload using that port on a shared Engine.

### 12.4 Build and Run `v1`

```bash
IMAGE_TAG=v1 docker compose build api
IMAGE_TAG=v1 docker compose up -d --no-build api

docker compose ps
curl -i http://127.0.0.1:18095/ready
curl -i http://127.0.0.1:18095/
```

Expected: `/ready` returns HTTP 200 and `/` returns `version=v1`. On the first run, Docker needs registry access to pull the base image. `--no-build` ensures `up` uses the locally built lab image (requires Compose CLI support).

Check the container's image ID:

```bash
docker inspect \
  --format '{{.Image}}' \
  "$(docker compose ps -q api)"
```

Record this value as evidence of which image **container v1** uses; it is a **local image ID**, not automatically equal to a registry manifest digest.

### 12.5 Build `v2` Before Shifting Traffic

```bash
IMAGE_TAG=v2 docker compose build api
docker image ls graceful-update-lab-005
```

Key takeaway: building `v2` **does not recreate container `v1`**. Even though `APP_VERSION` changed to `v2` and the `v2` tag now exists, `/` still returns `version=v1` until you run `up` with the updated config.

Never run `docker compose restart` to swap images; it restarts the existing container.

### 12.6 Observing an In-Flight Slow Request During Compose Recreation

In a POSIX shell on the lab machine, run as a continuous sequence:

```bash
# Start an in-flight /slow request handled by container v1.
curl --no-buffer -sS \
  http://127.0.0.1:18095/slow > slow-response.txt &
REQ_PID=$!

# Wait 1 second for the request to enter v1, then replace with v2.
sleep 1
IMAGE_TAG=v2 docker compose up -d --no-build api

# Wait for the client request to finish (or fail); inspect output.
wait "$REQ_PID"
cat slow-response.txt

# Verify the current app version.
curl -i http://127.0.0.1:18095/
```

**Expected under healthy lab conditions:**

- When Compose stops `v1`, Node receives `SIGTERM`, stops taking new connections, and lets `v1` complete `/slow` in **12 seconds**.
- `v1` logs start/drain/complete and exits before the **30-second** grace timeout.
- Compose creates/starts `v2`, and `/` returns `version=v2`.
- During the transition, other clients **can still experience a brief outage** because the project has only one backend and Compose does not orchestrate an external LB.

Exact timing is not guaranteed if the request did not reach the app before `SIGTERM`, the port was busy, the runtime is slow, or CLI/Engine drivers differ. If `wait` errors out, do not blame shell syntax—inspect the timeline, network, and app state to understand why.

### 12.7 Inspecting Logs and State

```bash
docker compose ps -a
docker compose logs --tail=100 api
docker image inspect \
  --format '{{.Id}}' \
  graceful-update-lab-005:v2
```

**Note on logs:** after recreation, Compose may remove the old container, so `docker compose logs` may not retain all `v1` logs. For accurate investigations, stream logs to a **centralized logging backend** or capture them beforehand; never treat missing old logs as proof the signal handler failed to run.

If permitted in the lab, you can run `docker events` filtered by container/project in another terminal to record the stop/die/create/start timeline, keeping in mind that Engine lifecycle events **do not prove** application transactions committed.

### 12.8 Testing Proactive Graceful Stop

While `v2` is running:

```bash
docker compose stop api
docker compose ps -a
```

Node receives the stop signal, begins graceful shutdown, and exits immediately when no requests are active rather than waiting the full 30 seconds. You can then restart the existing container:

```bash
docker compose start api
curl -i http://127.0.0.1:18095/ready
```

`start` resumes the existing container; it **does not deploy an image `v3`**. To test `SIGKILL`/OOM scenarios, use a dedicated lab VM and recovery drill—never run `docker kill` against real data.

### 12.9 Why Does This Lab Not Prove Zero Downtime?

Because with one container and one entry port:

- No `v2` replica is ready **before** `v1` stops.
- No external LB shifts new requests to `v2` prior to stopping `v1`.
- Port `18095` is bound to a standalone container lifecycle.
- Even if a healthcheck marks `v2` healthy, it cannot sustain connectivity across the gap.

The lab demonstrates **`SIGTERM` handling and in-flight draining**, not a disruption-free rollout. Real zero-downtime requirements demand multiple replicas/blue–green or Swarm/orchestration + proper LB/readiness.

### 12.10 Scoped Lab Project Cleanup

```bash
docker compose down
```

There are no named volumes in this lab. Once you no longer need the two images and verify no other containers reference them:

```bash
docker image rm graceful-update-lab-005:v1
docker image rm graceful-update-lab-005:v2
```

Never run `docker system prune -a --volumes` on a shared Engine. `slow-response.txt` contains dummy data and can be kept for comparison or removed inside your lab directory.

## 13. Docker Swarm: Rolling Updates with `start-first` and `stop-first`

### 13.1 Why Does Swarm Differ from Standalone Compose?

Docker Swarm manages **services** and **tasks** across nodes. A replicated service runs multiple tasks; when updating an image or service spec, Swarm applies a **rolling-update policy** replacing groups of tasks rather than swapping everything at once.

Key configuration fields:

- `deploy.replicas`: desired task count.
- `deploy.update_config.parallelism`: tasks updated concurrently per batch.
- `deploy.update_config.delay`: wait between batches.
- `deploy.update_config.order`: `stop-first` or `start-first`.
- `deploy.update_config.failure_action`: `pause`, `continue`, or `rollback` on update failure per Swarm rules.
- `deploy.update_config.monitor`: failure monitoring window post-update per Swarm semantics.
- `deploy.rollback_config`: task replacement strategy during rollback.
- `stop_grace_period`: duration allowed for a container to stop gracefully before forced kill.

Fields in a **Stack file** must match syntax supported by `docker stack deploy`. Local Docker Compose and Docker Stack **do not support all the same features**; verify CLI/Engine versions and check `docker service inspect`.

### 13.2 `stop-first`

```mermaid
sequenceDiagram
    participant O as Swarm scheduler
    participant A as Task v1
    participant B as Task v2
    O->>A: Stop v1 (SIGTERM per stop policy)
    A->>A: Drain in-flight work
    A-->>O: Exit or grace expires
    O->>B: Create task v2
    B-->>O: Startup, health
    Note over A,B: Backend gap exists if only 1 replica
```

**`stop-first`** is the default in many Swarm configurations: stop the old task before launching the replacement task in an update group.

Advantages:

- Does not require two tasks simultaneously on one node for that slot.
- Fits services holding exclusive resources or fixed host ports.
- Helps maintain a **single active writer** on a node when designed accordingly.

Disadvantages:

- With **one replica**, downtime occurs until the new task is ready.
- With multiple replicas, parallelism/backend load must stay within remaining capacity.
- Does not protect in-flight requests if the app itself fails to drain.

### 13.3 `start-first`

```mermaid
sequenceDiagram
    participant O as Swarm scheduler
    participant A as Task v1
    participant B as Task v2
    O->>B: Create task v2 first
    B-->>O: Task running, passes Swarm checks
    O->>A: Request v1 stop
    A->>A: Handle SIGTERM / drain
    A-->>O: Exit or grace expires
    Note over A,B: v1 and v2 coexist temporarily
```

**`start-first`** starts the replacement task before stopping the old task per update strategy. It suits stateless services behind **ingress routing** with sufficient capacity headroom.

However:

- **`start-first` does not mean an LB deeply tested business readiness on `v2`.**
- During overlap, both versions may handle traffic or execute background jobs.
- Requires CPU/memory/network headroom for both old and new tasks.
- If the service binds a **fixed host-published port** per node, `v2` may fail to schedule while `v1` holds that port.
- Apps using exclusive mounted block storage or single DB writers may fail with two concurrent instances.
- Healthchecks are only one signal; high-SLO apps still need business smoke checks and traffic gates.

### 13.4 One Replica with `start-first` Is Still Not Guaranteed Zero Downtime

With a single replica behind an ingress port, `start-first` shrinks the backend gap compared to `stop-first`. Yet if `v2` reports `running` before cache warm-up or migrations finish, Swarm or a proxy can route requests to `v2` prematurely.

**Solution:** design real startup/readiness checks, meaningful healthchecks, prewarming, sensible retries/timeouts, and LB traffic gates where needed. Never stamp "zero downtime" just because a Stack file sets `order: start-first`.

### 13.5 Update Monitoring Is Not Synthetic Business QA

Configuring:

```yaml
deploy:
  update_config:
    monitor: 30s
    failure_action: rollback
```

helps Swarm react when updated tasks fail Swarm's own health/lifecycle checks. Yet a version can avoid crashing and pass its healthcheck while payments fail or latency jumps 5x.

Pair this with **external monitoring, synthetic transactions, and manual/automated approval gates** for business quality. `failure_action: rollback` does not replace business-regression detection and never reverses data migrations.

## 14. Sample Stack File Combining Graceful Stop and Rolling Update

### 14.1 Reference Configuration

Assume the Node app from Section 11 has been built, scanned/tested, and **pushed to a registry reachable by all Swarm nodes**. A Stack file might look like:

```yaml
version: "3.8"

services:
  api:
    # Replace placeholder with the real tested image digest.
    image: registry.example.invalid/team/graceful-api@sha256:<approved-manifest-digest>

    ports:
      - target: 8080
        published: 18096
        protocol: tcp
        mode: ingress

    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s

    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.mjs"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s

    deploy:
      mode: replicated
      replicas: 3

      update_config:
        parallelism: 1
        delay: 8s
        order: start-first
        failure_action: rollback
        monitor: 40s
        max_failure_ratio: 0

      rollback_config:
        parallelism: 1
        delay: 5s
        order: stop-first
        monitor: 40s

      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3

      resources:
        reservations:
          cpus: "0.25"
          memory: 128M
        limits:
          cpus: "1.0"
          memory: 512M

    networks:
      - app_net

networks:
  app_net:
    driver: overlay
```

**Do not run this file verbatim:** registry domain and digest are placeholders; it requires an authorized environment, OS/CPU-matching images, overlay networking, and resource headroom. Docker Stack uses Swarm's parser/deployment model; Compose spec fields can behave differently across versions, so inspect which fields actually apply to the live service spec.

### 14.2 Meaning of Control Gates

| Field | What It Controls | What It Does Not Automatically Control |
| --- | --- | --- |
| `replicas: 3` | Desired task count | That traffic hits only app-ready tasks |
| `parallelism: 1` | Batch size per update step | Business validation between batches |
| `delay: 8s` | Pause between update batches | Waiting for every request to finish |
| `order: start-first` | New task starts before old task stops | Strict zero downtime |
| `failure_action: rollback` | Reacts to Swarm task failure criteria | Rolling back DB migrations |
| `monitor` | Failure observation window for updates | Measuring full 5xx/latency/transaction health |
| `stop_grace_period: 30s` | Allows old task time to stop | Notifying external LBs to drain |
| `healthcheck` | In-container probe | End-to-end readiness or edge routing |
| `resources` | Scheduler/runtime reservations and limits | Adding CPU/RAM for overlap automatically |
| `mode: ingress` | Publishes port through Swarm routing mesh | L7 HTTP proxying or TLS termination |

### 14.3 Inspecting Live Service Config

On an **authorized manager** after a real deploy:

```bash
docker service inspect \
  --pretty <verified-service-name>

docker service inspect \
  --format '{{json .Spec.UpdateConfig}}' \
  <verified-service-name>

docker service inspect \
  --format '{{json .Spec.TaskTemplate.ContainerSpec}}' \
  <verified-service-name>
```

These are **observational** commands, yet full service spec output can contain internal configuration metadata; avoid posting raw inspects with sensitive data. If Stack YAML specifies 30s while runtime shows something else, verify parser/Engine versions, target service, and how deployment ran.

### 14.4 When Not to Use `start-first`

- Service is a **single writer** without leader election or transaction fencing.
- Host-mode publishing binds a **fixed port**, blocking old and new tasks on the same node.
- Nodes lack CPU/memory headroom for two concurrent versions.
- External dependencies enforce tight connection or license caps.
- Schema migration does not yet allow `v1` and `v2` concurrently.
- Non-idempotent background tasks without deduplication.
- Storage/network volumes do not allow two containers attaching/writing simultaneously.

In those cases, use `stop-first` with a maintenance window, blue–green at another layer, leader locks, or redesign the app. Never sacrifice data correctness just to shave off a few seconds of downtime.

## 15. Lab C — Observing Rolling Update and Stop Grace on a Lab Swarm (Optional)

**Goal:** practice updating 3 Swarm replicas with `parallelism=1`, `start-first`, and `SIGTERM`-aware containers. This lab **does not measure production SLOs** and should only run on a dedicated Swarm lab with an authorized registry.

### 15.1 Prerequisites and Preparation

Required:

- A single- or multi-node Linux Swarm lab cluster with a manager and enough resources for **both old and new tasks** during overlap.
- Free ingress TCP port `18096`, firewalled to the lab network.
- A registry hosting two versions of the Section 11 Node app—e.g., `graceful-api:v1` and `graceful-api:v2`—**pushed with real digests** pullable by every node.
- Ability to inspect healthchecks/logs and verify each version's digest.
- Authorization to modify services in your **owned lab cluster**; never experiment on shared/production Swarms.

Never run `docker swarm init` or `leave --force` on clusters running other workloads. Never rely on local tags in the manager's image store expecting workers to automatically have them.

### 15.2 Create the Deployment Configuration

Replace the placeholder `image:` in Section 14's Stack template with the **real scanned and tested `v1` manifest digest**. Pick a distinct stack name, for example:

```text
graceful-stack-lab-005
```

On the lab manager:

```bash
docker stack deploy \
  -c stack.yml \
  graceful-stack-lab-005

docker stack services graceful-stack-lab-005
docker stack ps graceful-stack-lab-005
```

Wait until all replicas come up; inspect `docker service ps --no-trunc` if any task fails to pull, hits a port conflict, or lacks resources.

### 15.3 Record the `v1` Baseline

```bash
docker service ls
docker service ps --no-trunc graceful-stack-lab-005_api

docker service inspect \
  --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' \
  graceful-stack-lab-005_api

docker service inspect \
  --format '{{json .Spec.UpdateConfig}}' \
  graceful-stack-lab-005_api
```

Compare the service image spec against the approved digest. On individual nodes/tasks, inspect local image IDs if needed; **never equate a local config image ID with a registry manifest/index digest**.

### 15.4 Execute Controlled Rollout to `v2`

Update `image:` in the **lab** Stack file to the approved `v2` digest, then run:

```bash
docker stack deploy \
  -c stack.yml \
  graceful-stack-lab-005

docker service ps --no-trunc graceful-stack-lab-005_api
docker service ls
```

Swarm replaces tasks per `update_config`. Watch task histories, desired states, and new image references. With `parallelism: 1` and `order: start-first`, batches transition sequentially with brief overlap between old and new tasks.

Alternatively in the lab you can run `docker service update --image <approved-digest-ref> ...`, though editing the Stack file keeps **declarative configuration as source of truth**. If you update via CLI without updating the Stack file, a subsequent `stack deploy` will revert your change.

### 15.5 Watch Real Failure Behavior

In an observation terminal:

```bash
docker service ps --no-trunc graceful-stack-lab-005_api
docker service inspect --pretty graceful-stack-lab-005_api
docker service logs --tail 100 graceful-stack-lab-005_api
```

`docker service logs` works only with Swarm-compatible logging drivers; in practice rely on centralized logging. If stopped old tasks are garbage-collected per task history retention, never conclude they didn't receive `SIGTERM` merely because CLI logs vanished.

Observe:

- Did `v1` and `v2` overlap concurrently?
- How many tasks changed at a time?
- Did any task fail or trigger rollback due to health, startup, or resource limits?
- Did slow requests finish draining rather than resetting?
- Post-rollout, are all active tasks running `v2`?
- Did stopping `v1` cause any spike in client errors or 5xx responses?

### 15.6 Do Not Mistake Task History for Business Acceptance

Swarm may finish updating tasks while external clients still hit errors if:

- Cache warm-up exceeds health/start period.
- DB migrations are incompatible.
- A proxy still routes to a draining old task.
- Long-lived streams drop without reconnect logic.
- Sessions live only in `v1` RAM.
- `v2` returns wrong business data despite HTTP 200 healthchecks.

Combine **synthetic requests, error rates, latency, events, and DB checks** to verify deployment quality.

### 15.7 Scoped Lab Stack Cleanup

Once verified the stack name is yours and holds no data to keep:

```bash
docker stack rm graceful-stack-lab-005
docker stack services graceful-stack-lab-005
```

Stack removal runs asynchronously; wait until tasks and networks finish tearing down. Never run `docker swarm leave --force` or `docker system prune -a --volumes` to clean up a test stack.

## 16. Coordinating Reverse Proxies and Load Balancers for Traffic Draining

### 16.1 What Do L4/L7 Layers Do During a Release?

An **L4 load balancer** distributes TCP connections across backends based on health checks/policy. An **L7 proxy** speaks HTTP and handles path/host routing, TLS termination, retries, timeouts, connection draining, and header normalization.

Swarm's ingress routing mesh forwards connections to service tasks, yet **does not replace full L7 proxy behavior**. Standalone Compose has no Swarm routing mesh at all. Know which edge component controls traffic before stopping containers.

### 16.2 Safer Pre-Drain Workflow

```mermaid
sequenceDiagram
    participant D as Deployment controller
    participant LB as External LB
    participant OLD as v1
    participant NEW as v2
    D->>NEW: Start new process, prewarm
    NEW-->>D: Business readiness PASS
    D->>LB: Add v2 backend / enable v2 route
    LB-->>D: v2 health and route confirmed
    D->>LB: Mark v1 draining/stop new traffic
    LB-->>D: Existing connections drained or deadline
    D->>OLD: Graceful stop signal
    OLD->>OLD: Flush, ack, close pools
    OLD-->>D: Exit / release
```

Exact ordering depends on infrastructure and update policy; no single command runs this sequence across every LB.

**When using Swarm's internal routing mesh**, an external LB sees Swarm nodes rather than individual tasks. "Pulling `v1` out of the backend pool" may require an internal orchestrator/proxy mechanism or splitting blue and green into **two separate services** to control routing. Never describe an edge LB as targeting Swarm task IPs directly without a discovery/management layer.

### 16.3 Sticky Sessions and Connection-Bound State

If your app relies on:

- WebSockets or Server-Sent Events.
- HTTP/2 multiplexing or gRPC streaming.
- In-memory session state inside a single replica.
- Long polling and chunked uploads.

then draining must account for connection lifetimes and handoff:

1. Emit protocol-level close notices (e.g., an appropriate WebSocket close code).
2. Have clients reconnect and resume via cursor/event ID.
3. Use a shared session store or stateless auth tokens.
4. Bound drain timeouts and close stale connections.
5. Track active connections per backend.
6. Keep retry policies safe from duplicating writes.

**Never assume a longer stop grace keeps WebSockets open across process exit.** Connections must be built to reconnect.

### 16.4 Healthcheck Intervals and Propagation Delays

If an external LB probes every 10 seconds and requires 3 consecutive failures to eject a backend, it can keep routing new traffic for **tens of seconds** after the app sets `ready=false`. Calling `server.close()` immediately on `SIGTERM` can reset requests arriving during that gap.

Mitigations:

- Explicitly deregister the backend via LB API before sending `SIGTERM`.
- Add a pre-drain delay sized for health-check propagation and TTLs.
- Enable safe proxy retries for idempotent requests rejected by a draining backend.
- Keep enough remaining capacity to absorb load when removing a backend.
- Monitor 5xx rates and active connections directly, not just health state.
- Test timing under both host failures and rolling updates in staging.

Never pick a fixed 5-second delay without measuring real LB propagation behavior.

### 16.5 DNS Cutover and TTL Do Not Replace Connection Draining

In DNS-based blue–green cutovers, updating DNS records shifts new traffic gradually per client resolver TTLs. Existing connections may stay pinned to the old IP, resolvers may ignore short TTLs, and upstream caching varies.

Thus **DNS cutover is not a reliable connection-draining mechanism**. Manage edge backends and connection timeouts directly at the proxy/LB when strict guarantees are required.

## 17. Version Compatibility and Deployment Strategies

### 17.1 Rolling, Blue–Green, and Canary Differences

| Strategy | How It Updates | Shutdown Impact | Key Preconditions |
| --- | --- | --- | --- |
| **Recreate** | Stop `v1`, then start `v2` | Downtime with single backend | Maintenance window / client retries |
| **Rolling** | Replace replica batches | Drain per task | Enough replicas, resource headroom, compatibility |
| **Start-first rolling** | Create `v2` before stopping `v1` | `v1`/`v2` overlap | Readiness, duplicate-worker protection |
| **Blue–green** | Two environments/services, then switch traffic | Drain all blue post-cutover | LB control, data compatibility, double compute cost |
| **Canary** | Shift a traffic slice to `v2` | Drain old/canary per plan | Metrics/gating, weighted routing, rollback |
| **Feature flag** | Change behavior without necessarily changing images | Fewer process stops, still requires code rollout | Flag safety, config rollout, audit |

Never confuse `docker compose up -d --build` with canary or rolling updates. It applies a **single-Engine model/recreation** without built-in weighted traffic routing.

### 17.2 Backward Compatibility Is Required for Overlap

During rolling or `start-first` updates, you can simultaneously have:

- `v1` and `v2` API processes serving requests.
- `v1` and `v2` queue consumers reading the same topic.
- Old and new clients hitting shared backends.
- A DB schema midway through expand/migrate.
- Old and new events coexisting in a queue.
- Shared cache keys/schemas accessed by both versions.

Maintain a **forward/backward compatibility window** across APIs, event schemas, DB migrations, and session formats. If `v2` writes data `v1` cannot parse, rolling back to `v1` fails even if the old image remains pullable.

### 17.3 Expand–Contract Database Migrations

Safer alternative to renaming a column in place:

```text
Release A:
  - Add new nullable column, retain old column
  - v1 keeps running

Release B:
  - v2 reads both old and new data
  - Dual-writes or backfills per reviewed plan

Migration job:
  - Batch backfill without long table locks
  - Verify row counts, invariants, and replica lag

Release C:
  - All clients/workers use the new schema
  - Drop old column only after the rollback window closes
```

Not every system needs dual-writes; choose based on DB/ORM/transaction semantics and data impact. The key rule is avoiding breaking migrations while `v1` and `v2` overlap.

### 17.4 HTTP API Compatibility

During rolling updates:

- Keep legacy endpoints alive long enough for older clients.
- Version payloads/contracts cleanly.
- Preserve idempotency key semantics.
- Avoid changing session/cookie formats in ways that unexpectedly log everyone out.
- Test mixed-version requests with an LB routing randomly across replicas.
- Ensure `v2` understands `v1` events/requests during the transition.

If long-running requests/streams exist, whichever version started them must be able to finish without being broken mid-flight by new backend schemas.

### 17.5 Stateful Services Need Dedicated Sequences

For databases, message brokers, search clusters, or replicated stateful workloads, rolling Docker containers is **only part of the job**. These systems involve:

- Wire-protocol and replication compatibility across versions.
- Leader election, quorum, and cluster membership changes.
- Persisted storage/schema formats.
- Recovery sequences and snapshots/WAL/backups.
- Rebalancing/compaction traffic surges when nodes rejoin.

Never blindly copy a stateless HTTP `start-first, replicas=3` policy onto a database. Follow product-specific upgrade procedures and restore drills.

## 18. Controlling Artifacts, Config, and Secrets Across Version Changes

### 18.1 Use Image Digests as the Release Source

Pipeline chain:

```text
source commit -> CI tests -> build image -> SBOM/scan
   -> registry manifest digest -> deploy config
   -> running container/task image verification
```

Never use `latest` as proof of the running version. Tags can move after CI finishes; for multi-platform images, an index digest maps to multiple platform-specific manifests.

Pin the **approved digest** in deployment records, checking both registry manifest/index level and local image ID during runtime verification.

### 18.2 Do Not Outlive or Prematurely Revoke Shared Secrets

During `v1`/`v2` overlap:

- `v1` may hold older DB sessions/credentials.
- `v2` may introduce new credentials or rotated certificates.
- Rollback may depend on the old credential remaining valid.
- Secret manager rotation might revoke `v1`'s access before draining completes.

Coordinate rotations in sequence: support an overlapping old/new credential window when policy permits, update all consumers, verify, and only then revoke the old credential without leaving it active indefinitely. Never print secrets in env dumps or logs while debugging signals.

### 18.3 Docker Config Changes May Require Recreation

Changing `stop_grace_period`, `healthcheck`, `USER`, capabilities, mounts, or networks typically requires container recreation. `docker compose restart` restarts existing containers **without applying the new model**.

Before deploying, verify:

- The CI-generated Compose/Stack model was reviewed.
- Exact image digest and platform.
- Runtime user/UID/GID matching volumes.
- Actual stop signal/grace inside the container/task spec.
- Healthcheck readiness behavior.
- Proxy/network/port exposure and resource limits.
- Secrets sourced from trusted providers.

### 18.4 Data Volumes Have Independent Lifecycles from Images

An updated image might change file ownership, working directory, or data paths. On recreation, the old volume still holds data, yet the new app may fail due to permission/path/schema mismatches.

Never fix this with `chmod -R 777` or by deleting and recreating the volume. Inspect actual mounts, UID/GID, SELinux labels, DB migrations, and backups before proceeding.

### 18.5 Supply-Chain Updates Can Break Shutdown/Recovery

A base image update can alter:

- Signal handling or default init behavior.
- System libraries and TLS defaults.
- CA certificates and DB driver behavior.
- Upstream PID 1/entrypoint scripts.
- Architecture/platform compatibility.
- File permissions and default users.
- Process memory footprint.

Re-run graceful shutdown tests **against the final release artifact**, not just unit tests on old source. Security patches are critical, yet still require compatibility and rollback verification.

## 19. Rollback, Fix-Forward, and Recovery After a Failed Deploy

### 19.1 What Must a Rollback Actually Restore?

A complete rollback may require:

1. Confirming the previous image digest is still permitted to run.
2. Confirming schema/data compatibility.
3. Shifting LB/routing from `v2` back to `v1` if needed.
4. Gracefully draining `v2` tasks holding in-flight work.
5. Starting/restoring `v1` tasks with exact artifacts and configs.
6. Checking integration and business invariants.
7. Verifying logs, metrics, and error rates recover.
8. Recording the incident timeline and root cause.

Never assume `docker compose down` followed by `up` is a safe rollback if `v2` already ran migrations or wrote new data.

### 19.2 Compose Rollback Limitations

In the **lab** using local tags:

```bash
# Simulates lab image rollback only if app/data allow it.
IMAGE_TAG=v1 docker compose up -d --no-build api
```

In production, update the deployment source/config back to the **approved `v1` digest** and apply it via `up` or your rollout pipeline. Verify the running container image afterward.

**Standalone Compose can cause another brief outage during rollback.** If interruption is unacceptable, blue–green or dual backends behind an LB must already be in place before the incident.

### 19.3 Swarm Rollback via Service Update Policy

Swarm supports automatic rollback on failed updates (`failure_action: rollback`) or controlled manual rollback:

```bash
# Only on an authorized Swarm lab/service.
docker service rollback <verified-lab-service>
```

This reverts the service spec/task template to Swarm's prior revision; **it does not undo DB migrations, message processing, or external API calls**. Automatic rollbacks trigger on Swarm-detected task failures and will not catch every business regression.

If Stack YAML is your source of truth, synchronize the rolled-back digest/config back into the Stack file so the next `stack deploy` does not re-apply the broken version.

### 19.4 When Is Fix-Forward Less Risky Than Rollback?

Consider fixing forward when:

- The DB already holds schema/data that cannot safely revert quickly.
- `v2` published events that `v1` cannot understand.
- Credentials rotated and `v1` lacks support for the new ones.
- `v1` carries an unacceptable security vulnerability.
- The `v2` regression is isolated and has a tested hotfix ready.
- Rolling back would cause a larger outage than the allowed rollback window.

Base the decision on risk, SLOs, and data invariants—not a reflex that "every bug means rollback."

### 19.5 Failures Mid-Drain Require Business-Level Recovery

If a task takes `SIGKILL` mid-DB write or message processing:

- The DB runs transaction recovery, yet external side effects may not roll back.
- Queues redeliver messages after lease/visibility timeouts expire.
- Clients may retry requests unsure whether the server committed.
- Distributed locks/leases may have to expire or transfer.
- Systems need reconciliation and deduplication.

That is why idempotency, transactional queues/DBs, and observability **can never be replaced by longer grace timeouts**.

## 20. Metrics, Logs, and Rollout Acceptance Tests

### 20.1 Key Metrics to Observe

| Metric | Description | When to Watch |
| --- | --- | --- |
| `ready_backends` | Backends actually able to take traffic | Before/during/after rollout |
| `inflight_requests` | Active requests on `v1`/`v2` | Pre-drain and stop |
| `active_connections` | Open HTTP/WebSocket/gRPC connections | Draining long-lived connections |
| `shutdown_duration_seconds` | Elapsed time from `SIGTERM` to exit | Compare against stop grace |
| `forced_termination_count` | Stop timeout/`SIGKILL` incidents | Investigating deadlines/OOM |
| `request_5xx_rate` | Client errors during update | Detecting downtime/backend gaps |
| `request_latency_p95_p99` | Cold-start or capacity slowdowns | Compare against baseline |
| `queue_inflight/lag` | Active jobs and queue backlog | Stopping/starting consumers |
| `duplicate_job_count` | Non-idempotent replays | After task failures/rollouts |
| `db_connections/transactions` | Pool usage and DB draining state | Pre-stop and post-start |
| `running_image_digest` | Serving artifact | Verifying actual deployment |
| `oom/restart_count` | Resource pressure and task churn | During `start-first` overlap |

A log saying `"received SIGTERM"` does not prove graceful shutdown finished. Capture **last work completed, resources closed, exit status**, plus client/business verification.

### 20.2 Secret-Free Shutdown Log Example

Illustrative expected output:

```text
2026-11-30T10:00:00Z version=v1 event=shutdown_received signal=SIGTERM inflight=2
2026-11-30T10:00:04Z version=v1 event=request_finished request_id=fixture-1 inflight=1
2026-11-30T10:00:09Z version=v1 event=request_finished request_id=fixture-2 inflight=0
2026-11-30T10:00:09Z version=v1 event=shutdown_complete duration_ms=9000 exit_code=0
```

This is **illustrative output**, not captured from a live production system. Never log Authorization headers, DB passwords, private keys, or raw personal data when debugging drain behavior.

### 20.3 External Client Testing

In staging:

- Send both fast and slow requests under controlled load.
- Trigger rollout while requests are in flight.
- Count successful responses, errors, and retries.
- Test write requests with idempotency keys.
- Test active queue jobs and ACKs.
- Test WebSocket reconnects or gRPC stream restarts.
- Test `v1`/`v2` mixed-version compatibility.
- Test startup and healthcheck failures to observe update behavior.
- Test rolling forward/back across old and new digests per rollback plan.

**Never simulate failures in production by killing containers handling live data**, except during specifically approved change windows/runbooks.

### 20.4 Inspecting the Real Daemon and Container Image

Compose:

```bash
docker context show
docker compose ps -a
docker compose logs --tail=100 api
docker inspect --format '{{.Image}}' \
  "$(docker compose ps -q api)"
```

Swarm (manager):

```bash
docker service ls
docker service ps --no-trunc <verified-service>
docker service inspect \
  --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' \
  <verified-service>
```

Cross-check against the release record. Local image ID, manifest digest, and multi-platform index digest **are not always identical**; compare at the right level per host/task. Never paste raw container environments/inspects into public chat.

### 20.5 Recording Rollback Feasibility and Recovery Readiness

Minimum release record example:

```yaml
release_id: "<approved-release-id>"
source_revision: "<git-commit>"
old_image_digest: "<verified-v1-digest>"
new_image_digest: "<verified-v2-digest>"
schema_compatibility: "<review-result>"
deployment_strategy: "rolling-start-first"
stop_signal: "SIGTERM"
stop_grace: "30s"
app_shutdown_deadline: "20s"
lb_drain_policy: "<approved-policy>"
test_outcome: "PASS"
observed_shutdown_duration: "<measured-seconds>"
observed_5xx_rate: "<measured-rate>"
rollback_feasible: "<yes/no + reason>"
owner: "<release-owner>"
```

These values are **placeholders**, not real measurements. If rollback is infeasible due to migrations, that limitation must be approved **before releasing**.

## 21. Troubleshooting Table for Version Updates and Graceful Stop

| Symptom | Common Cause | Diagnosis | Fix |
| --- | --- | --- | --- |
| Container gets `SIGTERM` yet refuses to exit | Hung handler, unclosed DB pool, open socket | App logs, active handles, stop timeline | Set deadline, close resources, fix handler |
| Container exits immediately on `SIGTERM` | App calls `process.exit()` early without draining | Start/finish logs, client errors | Use `server.close`/drain to finish in-flight |
| Exit code 137 on deploy | Forced `SIGKILL` after timeout or OOM | `State.OOMKilled`, kernel logs, events | Separate causes; fix grace or memory limits |
| Dockerfile shell-form `CMD` blocks signals | Shell PID 1 fails to forward | Inspect `Entrypoint`/`Cmd` and process tree | Use exec form or `exec` in wrapper script |
| `init: true` enabled yet requests still drop | Init only forwards/reaps; doesn't write drain code | App shutdown logs | Implement app drain logic |
| `stop_grace_period` 30s yet requests run 60s | Grace shorter than long jobs | Request duration histogram | Checkpoint/async jobs or re-budget timeouts |
| `SIGTERM` arrives yet LB keeps routing | Slow health propagation, missing pre-drain | LB backend metrics and route config | Deregister route before stop and wait for drain |
| `/ready` returns 503 yet external LB routes traffic | LB ignores that probe | LB healthcheck config | Wire readiness probe to LB or control plane |
| Healthcheck passes yet API returns 500 | Probe checks process only; DB fails | Business smoke tests, DB traces | Deepen readiness and quality gates |
| Compose `up` causes brief 502 | Single container recreated with no spare backend | Stop/start timeline, LB logs | Blue–green, maintenance window, retries, or Swarm |
| `docker compose restart` stays on `v1` | Restarted existing container | Image ID, Compose config | Build/pull and recreate with `v2` image |
| `docker compose build` ran yet traffic hits `v1` | Container not recreated | Runtime container image ID | Run `up -d` to apply new image |
| `docker compose pull` misses local-built updates | Service uses `build:` | Compose config, image ref | Rebuild from patched Dockerfile/base |
| Compose service stays stopped | Startup/dependency/port error | `compose ps -a`, logs, port owner | Fix image/config/port conflict |
| Swarm `start-first` new task stays pending | Insufficient CPU/memory/nodes | `service ps --no-trunc`, resource reservations | Add capacity or change update strategy |
| Swarm host-mode fixed port collides | Old task holds host port; `start-first` adds task | Service ports/mode/placement | Use `stop-first` or change port/LB design |
| Swarm `failure_action: rollback` misses business bug | Task stays healthy; Swarm misses app regression | 5xx and business metrics | External policy gate and manual rollback |
| Image rollback still fails DB | `v2` migration broke `v1` compatibility | Schema/diff/migration ledger | Expand–contract, restore, or fix forward |
| `v1` and `v2` both run cron job | `start-first` overlap without locking/idempotency | Job logs, duplicate events | Leader election, queue, deduplication |
| Message processed twice | ACK after commit followed by kill | Queue offsets, DB idempotency | Dedupe, outbox, or transactions |
| Message lost | ACK before side effect followed by kill | Queue ACK trace, DB state | ACK only after commit; add recovery |
| Interrupted transaction leaves cross-service mismatch | Cross-service calls lack saga/idempotency | DB/event traces | Business reconciliation, safe retries |
| WebSocket drops on rollout | Connections cannot survive process exit | Active sockets, client close events | Close frames and reconnect/resume protocol |
| gRPC stream fails to recover | Client lacks retry/reconnect | Stream logs/timeouts | Implement protocol-compliant retry/resume |
| Node healthcheck fails in lab | Wrong file copy, path, or permissions | Dockerfile `COPY`, health logs | Inspect real image contents and paths |
| App binds `127.0.0.1` inside container | Published port cannot reach listener | App listen address | Bind appropriate container network interface |
| Graceful shutdown intermittently slow | Idle sockets or DB pools left open | Active handles, connection metrics | Close idle connections and drain pools |
| CI job times out mid-deploy | Pipeline timeout shorter than rollout+grace | CI logs and release timeline | Adjust timeout budgets and gating |
| Swarm reports full replicas yet requests fail | Backends not truly ready or overlay/LB broken | End-to-end `curl`, network metrics | Diagnose LB/overlay/app layer by layer |
| Swarm update replaces only some tasks | Update paused/failed/placement blocked | `service ps`, update status | Check task errors, approvals, or rollback |
| Scale-up + `start-first` triggers OOM | Overlap exceeds available memory | Host memory/OOM metrics | Tune reservations/limits/capacity |
| DB not ready while API starts early | Startup dependency vs. readiness mismatch | DB health, API connect logs | Retry/backoff and readiness checks |
| Right image digest yet old app config | Container not recreated, stale env | Service spec / Compose model | Apply model properly and verify config |
| Missing `SIGTERM` logs for `v1` container | Old container removed or local log driver dropped them | Central logging, events | Stream logs beforehand and enforce retention |
| `docker kill` loses active work | `SIGKILL` skips cleanup | Command/host events | Use graceful stop policies and crash-safe design |
| Restart policy loops failing app | Crash loop, never ready | Restart count/health/events | Fix root cause rather than abusing restarts |
| Error rate remains high post-rollback | Stale cache/sessions/events | Edge/app metrics and downstream | Reconcile state and re-verify readiness |
| Changed `STOPSIGNAL` didn't take effect | Container not recreated | `docker inspect Config.StopSignal` | Recreate container with updated image/config |
| Old host port still occupied | Container didn't stop or another workload holds it | `docker ps`, port owner | Verify owner; never kill blindly |
| Rolling update succeeds yet users lose sessions | Sessions lived in `v1` RAM | User session metrics | Shared session store, affinity, or reconnect |
| TLS cert rotation breaks `v1` mid-drain | Old credential revoked too early | Auth handshake logs | Overlap rotation window across rollout |
| Prod traffic shifts back too early | Warm-up/DB health not truly ready | Synthetic tests, p95/p99 | Gate cutover on readiness and business checks |
| Downstream DB connection cap exceeded | `v1`/`v2` overlap opens double pools | DB connection counts | Size pools and capacity for overlap |

### 21.1 Distinguishing Two Commonly Confused Failure Types

**Lifecycle/shutdown errors:** occur around `SIGTERM`, stop timeouts, process exits, task replacement, and dropped connections.

**Application/version errors:** occur even after the new container is ready—e.g., bad schema, feature flag, dependency mismatch, or changed response contract.

Both can happen together, yet their fixes differ: extending grace never fixes bad SQL; rolling back code never recovers dropped requests or reverts committed transactions.

### 21.2 On Seeing Exit 137, Never Diagnose from One Number

Investigation steps:

1. Was there a `docker stop`, Compose recreate, or Swarm update event?
2. Did the app log receiving `SIGTERM`?
3. What stop timeout was actually configured?
4. Does the container show `OOMKilled=true`?
5. Do kernel/container logs record an OOM event?
6. Was CPU/memory usage abnormal before stop?
7. Which active work/handles were still open in the graceful handler?
8. Was there a host/daemon shutdown or external kill signal?

Only after separating the root cause should you adjust `stop_grace_period`, fix app shutdown code, or raise resource limits.

## 22. Runbook for Controlled Deployment and Recovery

### 22.1 Phase A — Pre-Deployment Preparation

```text
[ ] A1. Verify exact Docker Engine/context and target environment
[ ] A2. Have v2 image digest, source revision, scan/tests, and release approval
[ ] A3. Know v1 digest, rollback path, and image retention window
[ ] A4. Review v1–v2 schema/data/event/API compatibility
[ ] A5. Have backup/restore plan if update touches persistent data
[ ] A6. Define downtime/error SLO and user-protection plan
[ ] A7. Confirm CPU/RAM/port headroom for overlap if using start-first/blue-green
[ ] A8. App handles SIGTERM with grace budget and hard deadline
[ ] A9. LB/proxy readiness, draining, retries, and connection timeouts configured
[ ] A10. Worker queue ACK/retry/idempotency and scheduled job ownership clear
```

### 22.2 Phase B — Applying the New Version

**Single-host Compose:**

```text
1. Build/pull v2 image and verify artifact digest.
2. Shift external traffic to maintenance/alternate backend if required.
3. Drain v1 work per metrics/endpoint runbook.
4. Run docker compose up -d with the v2 model.
5. Verify health, image ID, and HTTP/DB/worker smoke tests.
6. Re-enable traffic to v2; monitor error rates and latency.
```

**Swarm replicated service:**

```text
1. Push v2 digest to a registry reachable by all nodes.
2. Apply stack/service spec with suitable update_config.
3. Monitor each update group (desired/running tasks, image).
4. Gate progression on health, metrics, and business checks per policy.
5. Verify old tasks drain and long-lived connections are handled.
6. Complete rollout and verify all active tasks run v2.
```

This is an **architectural runbook**, not a verbatim production command script; every environment has its own owners, LB, registry, and permissions.

### 22.3 Phase C — Detecting Regressions

If 5xx, latency, or duplicate jobs spike:

1. Pause the rollout/canary if supported by your mechanism.
2. Preserve evidence: image digests, logs, request IDs, and metrics.
3. Separate network/health/draining faults from code/schema bugs.
4. Inspect compatibility of written data and migrations.
5. Decide between rollback and fix-forward with owners/incident commander.
6. Protect data before altering schemas or restoring backups.
7. Never delete volumes or run `docker system prune` to "reset" the app.
8. Monitor state post-remediation and log the timeline.

### 22.4 Phase D — Post-Deployment Verification

```text
[ ] D1. All running containers/tasks verified on v2 image
[ ] D2. Readiness and business smoke tests PASS
[ ] D3. Old tasks no longer receive new work
[ ] D4. Old in-flight work completed or safely recovered
[ ] D5. No significant spike in HTTP errors or connection resets
[ ] D6. Queue backlog and duplicate-job metrics stable
[ ] D7. DB transactions, replication, and migrations healthy
[ ] D8. Latency, CPU/RAM, and network within SLO thresholds
[ ] D9. Backups, logs, and monitoring remain operational
[ ] D10. Rollback/fix-forward readiness and release record complete
```

**Definition of done:** the app **serves the approved version**, prior work finished or recovered per business rules, error budgets remain intact, and post-deploy verification evidence is recorded. Never close a ticket solely because the CLI printed `done`.

## 23. Security and Administrative Boundaries in Shutdown/Deploy

### 23.1 Stop Signals Must Come from Proper Authority

Anyone able to control Docker Engine can stop/delete containers and swap images/services. On rootful Linux, Docker API permissions are sweeping, so deployment pipelines need **scoped dedicated identities** or isolated runners—never expose the production Docker socket to untrusted PR builds.

### 23.2 Never Leak Configuration While Debugging

During deployment incidents:

- `docker inspect` can expose environment variables, host paths, and secret-related metadata.
- `docker compose config` can interpolate environment values holding credentials.
- Logs can contain Authorization headers, connection strings, or payloads.
- `env` or shell `set -x` tracing can print secrets.
- Release configs can expose network topology and private hostnames.

Extract only required fields through controlled collection channels. When `v2` needs new credentials, fetch them from a secret manager—never store passwords in Dockerfile `ARG`s or CI logs.

### 23.3 What Risks Do Overly Long Grace Periods Create?

A buggy app holding connections/locks too long across ongoing deploys can:

- Multiply concurrent running versions and CPU/RAM consumption.
- Hold DB locks/transactions open.
- Delay urgent security patches.
- Extend lifetimes of deprecated credentials.
- Exhaust deployment timeouts and CI runner slots.
- Mask hung shutdown handlers.

**Measure real drain durations** and enforce an upper bound. Graceful shutdown is a bounded protocol, not permission to linger indefinitely.

### 23.4 Security Patches Need the Same Rollout Discipline

When patching base images or runtimes, identical app source yields a different artifact. Verify:

- Base image and package fixed versions match the advisory.
- SBOM/vulnerability scans cover the new digest and platform.
- Startup, healthcheck, and signal handling still work.
- Rollback does not revert to an image with an unacceptable CVE without formal risk acceptance.
- Secrets, certificates, and mount permissions remain compatible.

Never trade away security for an untested claim of zero downtime.

### 23.5 Never Resort to "Kill Everything" During Incidents

Reactions to avoid:

```bash
# THESE COMMANDS ARE NOT SAFE DEFAULT DEPLOYMENT RUNBOOKS:
docker kill <prod-container>
docker compose down --volumes
docker system prune -a --volumes
```

`docker kill` skips cleanup; `down --volumes` or `system prune --volumes` can destroy persistent data. Deployment incidents require **narrowing blast radius and protecting data**, never wiping data to turn a CLI output green.

## 24. Checklists and Self-Check Questions

### 24.1 Technical Checklist for Dockerfiles and Apps

- [ ] Use exec-form `CMD`/`ENTRYPOINT` or a wrapper with verified signal forwarding.
- [ ] App genuinely receives `SIGTERM` or its configured stop signal.
- [ ] Exposes `draining`/`ready=false` state and stops accepting new work.
- [ ] Defines behavior for slow HTTP requests, keep-alives, and WebSockets/streams.
- [ ] Graceful handler waits for in-flight requests/jobs up to a deadline.
- [ ] DB transactions, ACKs, and flushes follow real backend semantics.
- [ ] Never ACKs queue jobs before side effects complete if job loss is unacceptable.
- [ ] Uses idempotency, retries, and reconciliation for sudden crashes.
- [ ] Hard app shutdown deadline is shorter than approved stop grace.
- [ ] Shutdown logs contain no tokens, PII, or passwords.
- [ ] Tested shutdown both idle and under load.
- [ ] Tested forced kill/OOM recovery in a lab environment.

### 24.2 Checklist for Compose, Swarm, and Proxies

- [ ] Distinguishes Compose recreation from Swarm rolling updates.
- [ ] Never uses `docker compose restart` to deploy a new image.
- [ ] `stop_grace_period` and `stop_signal` match real app behavior.
- [ ] Healthchecks are meaningful and not conflated with external readiness gates.
- [ ] Pre-drain/traffic withdrawal at LB/proxy implemented where SLO requires.
- [ ] `start-first` budgets CPU/RAM and compatibility for `v1`/`v2` coexistence.
- [ ] Fixed host-published ports evaluated for `start-first` conflicts.
- [ ] Stateful services use dedicated upgrade procedures rather than blind stateless rolling updates.
- [ ] Rollback or fix-forward plan and backup/data migration reviews ready.
- [ ] Every node can pull the digest-pinned image for its platform.
- [ ] Metrics track in-flight work, stop duration, 5xx, and restarts.
- [ ] DB volumes are never deleted during deploys.
- [ ] Timeouts aligned across app, LB, CI, and deployment tools.
- [ ] Node/task failure and recovery paths tested in matching environments.
- [ ] Release record captures image digest, version, migration, and acceptance outcomes.

### 24.3 Self-Check Questions

1. **What is graceful shutdown?** The app stops accepting new work, finishes or safely yields active work, and exits within a defined deadline.
2. **Why does building/pulling `v2` not switch a running `v1` container to the new code?** Containers bind to their image at creation time; recreation or rollout is required.
3. **Does `docker compose restart` pick up a new image?** No; it restarts existing containers.
4. **What is the usual default stop signal for Linux Docker containers?** `SIGTERM` unless overridden.
5. **What can Docker do once the stop timeout expires?** Send a forced termination signal such as `SIGKILL`.
6. **Why is `docker kill` unsuitable for normal rollouts?** Sending `SIGKILL` denies the app normal graceful cleanup.
7. **How does PID 1 matter?** Stop signals go to the main process; wrapper/PID 1 behavior determines whether the app receives and handles signals properly.
8. **Why is Dockerfile exec-form preferred for single-process apps?** It removes an intermediate shell layer that can swallow or mishandle signals.
9. **What does `exec` in a shell entrypoint do?** Replaces the shell with the app process so signals and exit codes flow cleanly.
10. **Does `init: true` wait for DB transactions to finish?** No; it forwards signals and reaps zombies, while the app must handle business draining.
11. **How do `STOPSIGNAL` and `stop_grace_period` differ?** One specifies the stop signal; the other sets the wait duration before forced kill.
12. **Why does a 60-second grace period not guarantee a 30-second request finishes?** LB/CI timeouts, readiness lag, signal handler bugs, resource limits, or crashes can intervene.
13. **How does readiness differ from liveness?** Readiness gates new work; liveness checks whether the process is healthy enough to avoid restart.
14. **Does a Compose healthcheck remove a backend from an external LB automatically?** No.
15. **When an app sets `ready=false` on `SIGTERM`, does the LB stop routing instantaneously?** Not necessarily; probe intervals and propagation delays still apply.
16. **Why use pre-drain before `SIGTERM`?** To stop new traffic reaching the old backend before closing listeners.
17. **Can WebSockets stay open across process exit?** No; they require close notices, reconnection, and resume protocols.
18. **Can HTTP keep-alive affect shutdown?** Yes; idle and active persistent connections must be closed cleanly.
19. **Why can retrying a `POST` create duplicates?** The server may have committed before the response dropped, prompting the client to resend.
20. **How do idempotency keys help?** They deduplicate business operations across client retries.
21. **What must a queue worker do before stopping?** Stop fetching, finish/ACK or requeue active jobs, and close consumers per broker semantics.
22. **What is the risk of ACKing before writing to the DB?** Losing the job if the process dies after ACK and before side effects commit.
23. **What is the risk of ACKing after commit?** Redelivery on crash after commit, requiring idempotent handling.
24. **Does stop grace replace crash safety?** No; OOM, forced kills, or power loss still kill processes abruptly.
25. **Is single-replica Compose recreation zero-downtime by default?** No; disruption typically occurs during stop/start.
26. **Does `docker compose build` replace serving containers?** No; `up`/recreation is needed.
27. **Does `docker compose pull` rebuild services using `build:`?** No.
28. **Why avoid `down --volumes` when deploying DB apps?** It can delete data volumes.
29. **What does Swarm `stop-first` mean?** Stop the old task before creating the replacement within an update batch.
30. **What does Swarm `start-first` mean?** Create the replacement task before stopping the old task.
31. **Does `start-first` automatically enforce LB business readiness?** No.
32. **Why can `start-first` hit resource shortages?** Old and new tasks consume CPU/RAM simultaneously during overlap.
33. **Why do host-mode fixed published ports collide under `start-first`?** The old task holds the host port, blocking the new task on the same node.
34. **Does `failure_action: rollback` roll back database migrations?** No.
35. **Can a `healthy` `v2` still introduce a regression?** Yes, if probes do not cover business/API behavior.
36. **When can image rollback become infeasible?** When schemas, events, credentials, or data formats changed incompatibly.
37. **How does expand–contract help?** It allows `v1` and `v2` to coexist safely across a controlled migration window.
38. **Which scheduled jobs tend to duplicate under `start-first`?** Cron/background schedulers running in both old and new replicas without locking/deduplication.
39. **Does exit code 137 always mean Docker stop timeout?** No; it can also indicate OOM or an external `SIGKILL`.
40. **How do you verify an OOM kill?** Check `State.OOMKilled`, kernel/container events, and resource metrics.
41. **Why did the Node lab use `server.close()`?** To stop accepting new connections while allowing in-flight HTTP requests to complete up to a limit.
42. **What were the Compose grace, app hard deadline, and slow request times in the lab?** 30s Compose grace, 20s app deadline, 12s slow request.
43. **Why build `v2` before starting the slow request?** To separate image build time from `v1` shutdown so draining can be observed cleanly.
44. **When is `docker service ps --no-trunc` useful?** Viewing full task status/errors during Swarm rolling updates.
45. **Why not rely solely on image tags?** Tags are mutable; pin digests, track source of truth, and verify runtime containers.
46. **Does an external LB behind Swarm ingress necessarily see individual tasks?** Not necessarily; it depends on LB and routing mesh architecture.
47. **Why is Swarm's update `monitor` timeout not business QA?** It tracks Swarm task failures/update health, not every business logic failure.
48. **When can fix-forward beat rollback?** When rollback breaks schema/data compatibility or reintroduces a critical security flaw.
49. **What defines closing a deployment ticket?** Exact approved version/digest serving, prior work safe, errors/latency within SLO, and recovery evidence recorded.
50. **What is the core takeaway of this lesson?** **Version updates must coordinate traffic/draining, signals/grace, data correctness, and rollout/rollback policies—never just swapping an image tag or restarting a container.**

**Remember:** **Graceful shutdown is a protocol shared across Docker Engine, the application process, and traffic/work orchestrators**: catch the stop signal, refuse new requests/jobs, finish or safely yield in-flight work, close resources, and exit **before the stop deadline**. Use proper exec-form/PID 1 handling, bounded `stop_grace_period`, real readiness, and LB pre-draining. **Single-container Compose recreation is not zero downtime**; Swarm offers `start-first`/`stop-first` rolling updates yet still needs capacity headroom, `v1`/`v2` compatibility, health/business gates, and rollback/fix-forward plans. Measure **in-flight work, shutdown duration, HTTP errors, queue state, and runtime image digests**, protect volumes/data, and never use `docker kill` or `prune` to cover up a failed deploy before finding root cause.
