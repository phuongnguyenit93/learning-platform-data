# Worker Health and Readiness in Spring Batch

## Lesson Objectives

A Spring Batch worker may have **a live JVM** and **return HTTP 200 on its health endpoint**, yet remain unable to process any partition because its consumer has not connected to the broker, its JDBC pool is exhausted, or `JobRepository` is unreachable. Conversely, a worker executing a long chunk might temporarily reject new work yet **should never be killed**: it may be holding an uncommitted transaction and checkpoint.

**Worker health and readiness** answers four distinct questions: *is the process alive?*, *can the worker accept new work?*, *is accepted work making progress?*, and *is committed data accurate?* Each question requires different evidence and different actions.

This lesson belongs to the **Worker Design** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for large workloads via multi-threaded steps, parallel steps, partitioning, and distributed models—while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating within real resource constraints.

After this lesson, you will be able to:

- Distinguish liveness, startup, readiness, draining, progress, and business correctness.
- Design readiness states for remote chunking and remote partitioning workers.
- Use Spring Boot Actuator health groups, Kubernetes probes, and custom `HealthIndicator`s.
- Explain why HTTP readiness **does not automatically pause RabbitMQ/Kafka consumers**.
- Bind worker admission to consumer lifecycles, DB/HTTP pools, and `JobRepository`.
- Implement graceful draining, rolling deploys, retry/restart handling, and stuck-partition detection.
- Write unit, integration, and fault-injection tests plus an operational runbook.

## 1. A Health Endpoint Returning UP Does Not Prove a Worker Can Process Work

A cluster has four worker JVMs:

~~~text
worker-01  process=UP  HTTP /health=200  consumer=READY
worker-02  process=UP  HTTP /health=200  broker=DISCONNECTED
worker-03  process=UP  HTTP /health=200  jdbcPoolPending=25
worker-04  process=UP  HTTP /health=200  partition 20 minutes without progress
~~~

All four processes are alive, yet their operational health differs completely. Worker 02 needs to reconnect or pause intake; worker 03 needs DB bottleneck investigation or concurrency tuning; worker 04 needs inspection of `StepExecution`, checkpoints, locks, and thread dumps.

If liveness depends on broker connectivity, a shared outage can trigger **continuous fleet-wide worker restarts** right as the broker or DB is recovering. Health signals must therefore map to **specific actions** by both the orchestrator and the application.

A single healthy boolean never replaces per-partition progress, ACK/offset commits, or business data reconciliation.

## 2. Distinguishing the States

| Concept | Question | Action |
| --- | --- | --- |
| **Liveness** | Is the process internally broken beyond self-recovery? | Kubelet/supervisor restarts on genuinely unrecoverable failures |
| **Startup** | Has required bootstrapping finished? | Grant startup time before enforcing normal probes |
| **Readiness** | Is the worker safe to accept **new work**? | Allow or halt admission |
| **Draining** | Are we intentionally halting intake ahead of shutdown? | Stop intake and finish in-flight work |
| **Progress** | Is accepted work actually moving forward? | Metrics, watchdogs, alerts, and investigation |
| **Correctness** | Did business outputs commit accurately without gaps or duplicates? | `JobRepository` and business reconciliation |

**Liveness ≠ readiness:** a worker can be alive while the broker is temporarily unavailable; restarting the process will not restore the broker.

**Readiness ≠ progress:** a draining worker can report `NOT_READY` while actively finishing an in-flight chunk.

**Progress ≠ correctness:** rising `readCount` does not prove the writer committed or side effects were not duplicated.

## 3. Worker Lifecycle with Explicit States

An **application-proposed** state machine:

~~~mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> READY: Init, handler, consumer OK
    STARTING --> BLOCKED: Prerequisites unmet
    BLOCKED --> READY: Recovered
    READY --> DEGRADED: Capacity reduced
    DEGRADED --> READY: Resources stabilized
    READY --> DRAINING: Scale-down/shutdown
    DEGRADED --> DRAINING: Scale-down/shutdown
    BLOCKED --> DRAINING: Scale-down/shutdown
    DRAINING --> STOPPED: Cleanup
    STOPPED --> [*]
~~~

- **STARTING:** context, listeners, or dependencies are bootstrapping.
- **READY:** all contracts for accepting additional work are satisfied.
- **DEGRADED:** still has constrained capacity or approaching saturation.
- **BLOCKED:** temporarily barred from accepting new work.
- **DRAINING:** intake halted while giving in-flight work a chance to finish.
- **STOPPED:** process shut down.

This is not a built-in Spring Batch or Kubernetes enum. Map `READY` to readiness `UP`, and the rest to `OUT_OF_SERVICE`. Liveness stays `UP` during `BLOCKED` on recoverable outages and during `DRAINING`.

### A Valid State Combination

~~~text
admission = NOT_READY
activeStepExecutions = 1
currentStep = RUNNING
~~~

The worker is draining: accepting no new partitions while completing its active chunk/`StepExecution`. Never equate `NOT_READY` with `FAILED`.

## 4. Liveness: Reserve for Unrecoverable Local Failures

Liveness should answer: **will restarting this specific process restore it to a safe state?**

Do not turn these into default liveness conditions:

- Does the external DB, broker, or API respond at the exact instant of the probe?
- Is the JDBC pool currently at max active connections?
- Has queue age exceeded SLA?
- Is worker CPU at 100% during CPU-bound work?
- Is one partition slow due to a hot row or DB lock?

If a DB outage causes every worker to restart repeatedly, when the DB recovers it gets slammed by both a reconnect storm and a request retry storm.

Liveness should fail on fatal local state corruption, permanently dead core runtimes, or proven unrecoverable local deadlocks. A healthy probe must be **cheap, fast, and side-effect-free**: never create test `JobExecution`s, scan tables, or call expensive APIs.

## 5. Readiness Means Safe to Accept New Work

A ready worker may already be busy, provided admission/backpressure ensures it never exceeds its resource budget.

Typical readiness prerequisites:

1. Critical config, secrets, and schemas are valid.
2. Required handlers and `StepLocator`s are registered.
3. Broker consumers or listeners can receive requests per protocol.
4. `JobRepository` and mandatory resources are available per policy.
5. DB/HTTP pools enforce load caps so work never exceeds safe capacity.
6. Reply paths work when workers must send completion responses to the manager.
7. The worker is not draining or shutting down.

**Readiness must never run heavy DB transactions every few seconds.** Rely on listener lifecycle state, connection events, circuit breakers, pool metrics, and lightweight cached checks.

### Avoiding Oscillation

A Hikari pool can jump from 9/10 to 10/10 active connections within milliseconds. Flipping readiness `UP`/`DOWN` on every flicker causes flapping. Use thresholds, hysteresis, and stabilization windows; keep readiness `UP` when brief pending waits remain within capacity policy.

## 6. Startup Differs from Operational Outages

A worker may need time to load configs, initialize `DataSource`s, load serializers, register `StepLocator`s, connect to the broker, and validate metadata schemas before taking jobs.

In Kubernetes, **`startupProbe`** grants a longer bootstrap budget. Until startup succeeds, liveness and readiness probes are deferred by Kubernetes mechanics.

`ApplicationReadyEvent` merely signals Boot reached a lifecycle milestone—it **does not prove** Kafka consumers received topic assignments, RabbitMQ listeners subscribed, or `JobRepository` is usable. The controller should switch to `READY` only when all worker prerequisites actually hold.

Give startup a finite deadline: if schemas are incompatible or step names are misconfigured, fail visibly instead of hanging forever.

## 7. Kubernetes Readiness Does Not Automatically Pause Broker Consumers

This is the single biggest trap for message-driven workers. Kubernetes readiness primarily governs whether a pod sits in **Service endpoints** for inbound HTTP/gRPC traffic. Kafka and RabbitMQ consumers, however, are outbound clients actively pulling from the broker.

~~~mermaid
flowchart TB
    K["Kubelet readinessProbe"] --> S["Pod Ready/Service endpoints"]
    S -. "Does not control" .-> C["Kafka/RabbitMQ consumer"]
    A["Worker admission controller"] -->|pause/stop/start per contract| C
    C --> W["Handler / StepExecution"]
~~~

If `/readyz` returns 503 while the listener remains running, the worker **can still pull new partitions**. To truly halt intake, control the listener/consumer through its adapter API or enforce an admission gate.

Readiness also does not cancel already-prefetched/unacked messages or `RUNNING` `StepExecution`s. You still need a **drain/recovery policy** for work already accepted.

## 8. Remote Chunking: Check the Reply Path Too

In remote chunking, the manager typically reads and batches chunks; workers receive chunks, process/write, and send replies.

~~~mermaid
flowchart LR
    M["Manager read/chunk"] --> B[["Request queue"]]
    B --> C["Worker consumer"]
    C --> P["Processor/Writer"]
    P --> DB[("Business DB")]
    P --> R[["Reply destination"]]
    R --> M
~~~

Readiness for a remote chunking worker must check:

- Consumer can receive chunks and deserialize compatible schema versions.
- Processor/writer/SDKs are initialized and essential DB/API resources are healthy.
- Reply publishing path and correlation work properly.
- In-flight chunk limits are respected.
- Not in draining state.

### Worker Commits, Yet Reply Is Lost

~~~text
Manager: request C42 SENT
Worker:  DB COMMITTED
Reply:   LOST / UNKNOWN
Manager: TIMEOUT
~~~

A manager timeout **does not** prove the DB didn't commit. Broker redelivery may deliver chunk C42 to a worker again. Writers need business-key idempotency, request/reply correlation, and reconciliation—never blind retries.

**Remote chunking does not automatically allocate a worker `StepExecution` per chunk**, unlike remote partitioning.

## 9. Remote Partitioning: JobRepository and StepExecution Ownership

In remote partitioning, the manager creates worker `StepExecution`s/`ExecutionContext`s and dispatches requests; workers read metadata and run the worker step themselves.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant J as JobRepository
    participant B as Broker
    participant W as Worker
    participant D as Business DB

    M->>J: Create worker StepExecution
    M->>B: Dispatch StepExecutionRequest
    B->>W: Request
    W->>J: Load StepExecution/context
    W->>W: Run worker step
    W->>D: Commit chunks
    W->>J: Update checkpoint/status
    W-->>M: Reply/status per protocol
~~~

Readiness must verify registered handlers/`StepLocator`s, compatible `JobRepository`/metadata schemas, adequate resource pools, consumer intake, and drain policy. Yet readiness **is not a lease**: if the manager times out, the old worker may still be executing that `StepExecution`. Never re-dispatch the same `StepExecution` to another worker without reconciling ownership/metadata and recovery policy.

### Readiness Is Not StepExecution Status

A worker may report `NOT_READY` because it is draining while a `StepExecution` remains `RUNNING`. Conversely, it may report `READY` with zero active partitions. `JobRepository` stores per-execution metadata; health state reflects only whether the worker can accept new work.

## 10. Spring Boot Actuator Health Groups

For Spring Boot workers running a web server and `spring-boot-starter-actuator`, enable probe health groups for kubelet:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        readiness:
          include: readinessState,workerAdmission
  endpoints:
    web:
      exposure:
        include: health,info
~~~

In corresponding Boot 3.x setups, typical paths are:

- `/actuator/health/liveness`
- `/actuator/health/readiness`
- `/livez` and `/readyz` on the main server port when additional paths are supported/enabled.

This assumes a custom indicator ID `workerAdmission`, implemented next. Spring Boot availability states **do not automatically inspect full broker consumer lifecycles**. Also verify health status mappings; `DOWN`/`OUT_OF_SERVICE` typically return HTTP 503 by default.

If the management port differs from the main application port, an `UP` endpoint on the management port does not prove the main server is healthy. Test actual paths and ports inside the built image.

## 11. Java: Custom HealthIndicator for Worker Admission

A `HealthIndicator` that reflects state **updated by a lifecycle controller**, instead of polling the DB or broker on every kubelet check:

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("workerAdmissionHealthIndicator")
public final class WorkerAdmissionHealthIndicator
        implements HealthIndicator {

    public enum State {
        STARTING, READY, BLOCKED, DRAINING
    }

    private final AtomicReference<State> state =
            new AtomicReference<>(State.STARTING);

    public State currentState() {
        return state.get();
    }

    public void markReady() {
        state.set(State.READY);
    }

    public void markBlocked() {
        state.set(State.BLOCKED);
    }

    public void markDraining() {
        state.set(State.DRAINING);
    }

    @Override
    public Health health() {
        State current = state.get();

        if (current == State.READY) {
            return Health.up()
                    .withDetail("workerState", current.name())
                    .build();
        }
        return Health.outOfService()
                .withDetail("workerState", current.name())
                .build();
    }
}
~~~

Spring Boot normally strips the `HealthIndicator` suffix from bean name `workerAdmissionHealthIndicator`, yielding contributor ID `workerAdmission`. Verify the endpoint in your target version if using a custom registry.

### What This Example Intentionally Omits

- Does not query `JobRepository` or the broker inside `health()`.
- Does not know on its own whether listeners subscribed or executors have capacity.
- Does not pause/start consumers itself.
- Does not mutate `StepExecution` statuses or transactions.
- Does not guarantee idempotency.

**The indicator only exposes state.** A lifecycle coordinator must call `markReady()` **after** confirming all intake preconditions, `markBlocked()` when intake becomes unsafe, and `markDraining()` before halting new work.

### Avoid Fragmented Controllers

If a listener reconnect calls `markReady()` while the database is still down, readiness lies. Use a single controller aggregating **all state inputs** rather than letting the last callback overwrite a bare boolean.

## 12. Admission Controller: One Trustworthy State Aggregator

Input events:

~~~text
onBootstrapComplete
onListenerStarted
onListenerDisconnected
onRequiredDatabaseUnavailable
onRequiredDatabaseRecovered
onJobRepositoryFailure
onJobRepositoryRecovered
onDrainRequested
onShutdownComplete
~~~

Pseudocode:

~~~text
readyToAccept =
    bootstrapComplete
    AND handlersRegistered
    AND listenerCanReceive
    AND requiredDependenciesWithinPolicy
    AND admissionEnabled
    AND NOT draining
~~~

This is an application contract, not automatic Spring Integration behavior.

### Two Implementation Approaches

**Approach A — Event-driven:** update state from listener lifecycle events, error/recovery callbacks, and lightweight scheduled checks. Minimal extra load on downstream dependencies.

**Approach B — Cached health state:** periodically probe genuinely required dependencies with short deadlines and cache the outcome. HTTP probes read the cache without performing slow network calls.

Either way, handle concurrent callbacks, stale states, timeouts, and transitions cleanly. A thread-safe reducer or immutable state snapshot prevents races.

### Crucial Rule: Health Signal and Actual Intake Must Match

When the controller marks `BLOCKED`, control the listener via supported APIs or block admission before accepting work. If `/readyz` returns 503 while consumers keep pulling and ACKing requests improperly, the policy is unenforced.

Never let the health controller create a parallel `JobRepository`/partition-ownership system; it strictly gates intake alongside framework metadata and protocols.

## 13. Kubernetes: Startup, Liveness, and Readiness Probes

Example worker listening on main HTTP port 8080 with Actuator additional paths enabled as in Section 10:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-worker
spec:
  replicas: 4
  selector:
    matchLabels:
      app: batch-worker
  template:
    metadata:
      labels:
        app: batch-worker
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: example.internal/batch-worker:versioned
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
            timeoutSeconds: 2
~~~

**How to read this:**

- `startupProbe` grants 30 × 5 seconds—**roughly 150 seconds**—of startup budget; actual scheduling/timeouts depend on kubelet.
- Until startup passes, liveness and readiness probes are held off.
- Exceeding liveness `failureThreshold` restarts the container.
- Readiness failures primarily remove the pod from Service endpoints; **they do not automatically stop broker consumers**.
- `terminationGracePeriodSeconds` budgets shutdown cleanup, not a guarantee that every chunk commits.

Values are illustrative; tune them to JVM startup time, listener time-to-ready, GC pauses, p99 chunk duration, and real SLAs.

### Warning on Separate Management Ports

If health endpoints run on a separate management port, the main application server can break while the management port still returns 200. Exposing additional health paths on the main port catches some of those failures. Still, in a worker driven purely by broker consumers, **even the main HTTP port does not prove consumers are alive**; a custom admission indicator fills that gap.

## 14. Headless Workers: Readiness Need Not Be HTTP

A worker may be a pure message-consumer Java process without `spring-boot-starter-web`, leaving no default HTTP health URL.

Options:

| Approach | Advantage | Caveats |
| --- | --- | --- |
| Enable lightweight management HTTP server | Uses Actuator and Kubernetes HTTP probes | Must secure port and configure web server properly |
| Sidecar/supervisor health endpoint | Decouples operations | Sidecar must read **live** worker state, never stale data |
| Kubernetes `exec` probe | No HTTP port needed | Process spawn overhead, command timeouts, and stale markers |
| TCP socket probe | Simple | Open socket does not prove consumers work |
| External monitoring | Cluster-wide view | Does not replace internal admission control |

If using a ready marker file, delete/reset it cleanly at startup, on broker disconnect, and during drain. A leftover file from a crash **never** proves readiness.

**Readiness is an operational contract**—HTTP is not mandatory for every worker. Whichever mechanism you pick, the process must still gate intake and recover cleanly per Spring Batch rules.

## 15. RabbitMQ: Listener State, Prefetch, ACK, and Drain

With RabbitMQ, distinguish these layers:

~~~text
Connection → Channel → Consumer registration
    → Prefetched/unacked messages → Handler
    → DB transaction → Reply publish → ACK per container policy
~~~

A healthy connection does not prove a consumer subscribed to the right queue. A stopped consumer may still hold unacked messages or running handlers.

### When a Worker Becomes NOT_READY

- Pause/stop intake via the lifecycle API **matching your inbound adapter/gateway/container**.
- Monitor active handlers and prefetched/unacked counts.
- Give in-flight work a finite completion deadline.
- Never report work complete merely because health changed.
- If the worker dies before ACK, the broker may redeliver; writers must be idempotent.

### Failure After DB Commit

~~~text
T0  RabbitMQ delivers chunk C42
T1  Worker processes and DB COMMITs
T2  Worker dies before ACK/reply
T3  Broker may redeliver C42
~~~

This is a natural duplicate window. **Broker ACKs are not atomic with business DB commits** without a specialized transaction protocol spanning both. Readiness cannot prevent duplicate writes; you need business keys, transactions, idempotency ledgers, and reconciliation.

### Never Use Hot Requeue as a Health Strategy

During a DB outage, having workers immediately NACK/requeue in a tight loop burns CPU and hammers the DB. Use bounded retries, backoff/jitter, DLQ/quarantine, and `BLOCKED` status where needed.

## 16. Kafka: Pause/Stop Differs from Readiness and Offset Commit

In Kafka, a consumer group owns topic partitions via assignment/rebalance. A `NOT_READY` worker can pause its listener to stop fetching new records where supported, yet note:

- Pausing does not cancel already-polled/in-flight records.
- The consumer may still need to poll to maintain group membership.
- Stopping the container can trigger a rebalance and reassign partitions.
- Offset commits are not automatically atomic with writer DB transactions.
- Kafka partition order does not automatically guarantee DB commit order under async handlers.
- Retry topics can let newer records overtake failed earlier ones.

If a handler blocks beyond `max.poll.interval.ms` or violates the poll contract, Kafka triggers a rebalance. HTTP liveness staying `UP` does not mean the consumer still owns its partitions.

### Which Signals Should Drive Readiness?

Listener/container running state, assignment/paused state, reconnect/rebalance churn, offset commit failures, and downstream admission budget. Never treat **JVM count** or **consumer group size** as sole proof.

**Never call long `Thread.sleep` inside the Kafka poll thread** to apply backpressure. Use pause/resume and listener config per your API/version, then test behavior under DB outages and rebalances.

## 17. Both Manager Dispatch and Worker Capacity Must Be Bounded

In partitioning, the manager might create 100 partitions while the cluster runs only eight worker `StepExecution`s concurrently. That is normal if queues and SLAs are properly sized.

Coordinate across:

1. Manager outstanding requests/partitions cap.
2. Broker queue depth, oldest message age, or consumer lag.
3. Consumer concurrency and worker executor queues.
4. JDBC/HTTP pool budgets across all worker JVMs.
5. `JobRepository` metadata load and transaction capacity.
6. Reply/correlation handling when workers finish out of order.

~~~mermaid
flowchart LR
    M["Manager dispatch"] --> G{"Outstanding below threshold?"}
    G -->|Yes| B[["Broker queue"]]
    G -->|No| WAIT["Backpressure"]
    B --> A["Admission boundary"]
    A --> W["Worker step/handler"]
    W --> DB[("DB/JobRepository")]
    W -. "Reply/status" .-> M
~~~

This is a logical flow: the broker **does not call `/readyz`** to decide message delivery. Your application must govern actual listener/admission behavior.

If all workers turn `BLOCKED` while the manager keeps publishing, queue age climbs; enforce throttling, controlled job stop/fail, or bounded wait deadlines so broker retention/message TTL never silently drops work.

## 18. Resource Pool Saturation Is Not a Liveness Failure

A worker may have 16 consumer threads sharing four JDBC connections. When DB queries slow down, JDBC pending waits climb and consumers block for connections. The JVM is alive—do not restart it simply because active connections hit max.

| Metric | Signal to Investigate |
| --- | --- |
| JDBC active, idle, pending | Is the pool congested? |
| Connection acquire p95/p99 | How long do handlers wait before querying? |
| DB lock waits/deadlocks | Is lock contention the real bottleneck? |
| CPU/throttling | Is the worker CPU-bound? |
| Heap/GC pauses | Are prefetch/chunk buffers oversized? |
| HTTP 429/503 and client pending | Quota hit or API outage? |
| Queue age/unacked/lag | Where is work piling up? |
| Active `StepExecution`s | Is work running and advancing? |

### How to Respond

- If the DB has headroom and the pool is genuinely small: consider raising the pool **within budget**.
- If the DB is already saturated: lower concurrency and tune queries, indexes, and locks.
- If API quota is low: rate-limit, bulkhead, and honor `Retry-After`.
- If executor queues grow long: bound in-flight work and eliminate unbounded queues.
- If an SDK lacks thread safety: fix object lifecycles before adding workers.

**Never turn transient resource saturation into flapping `NOT_READY` toggles.** Stay `READY` with backpressure or switch to `DEGRADED`; move to `BLOCKED` with hysteresis only when taking more work remains unsafe for a sustained window.

## 19. Work Progress Differs from Process Health

A worker can be `READY` yet hold a `StepExecution` stuck for too long without progress. Dedicated work/metric monitoring is required.

Track per `StepExecution`/partition:

- `lastCommittedChunkAt`: latest commit timestamp if reliably instrumented.
- `readCount`, `writeCount`, `commitCount`, and `rollbackCount`.
- `lastProgressAt`: last meaningful counter change—not heartbeat timer ticks.
- `stepExecutionId`, partition name, and worker instance.
- `queueAge`/message processing duration when using middleware.
- DB lock waits, connection acquire latency, and thread stacks during stalls.

**Never rely solely on an HTTP heartbeat** to conclude a partition is advancing. Heartbeat timers keep firing even while handlers deadlock on the DB.

### Why a Slow Partition Is Not Always Hung

A CPU-heavy chunk can legitimately run 15 minutes with `readCount` updating only at commit. A rigid watchdog killing workers after “no commit for 60 seconds” will repeatedly abort valid large chunks.

Classify processing phases, p99 durations, and business deadlines. Watchdogs exist for **alerting and reconciliation**—never to blindly restart `StepExecution`s unsafely.

## 20. Stale StepExecutions and Zombie Workers

In remote partitioning, the manager assigns partition A to worker-1, then connectivity drops:

~~~text
Manager: has not received reply from worker-1
Worker-1: still running, DB transaction active
Worker-2: ready to accept work
~~~

If the system immediately reassigns A to worker-2 solely on manager timeout, both workers can write the same data. That causes **duplicate execution** at the `StepExecution` level, not a simple readiness glitch.

### Evidence to Combine

1. `StepExecution` status in `JobRepository`.
2. Whether the worker instance is alive and still executing that work.
3. Whether heartbeats/progress are genuinely fresh and bound to that execution.
4. Which business DB/ledger writes already committed.
5. Broker request/reply/ACK state.
6. Leases/ownership/fencing tokens, if built into the architecture.

Spring Batch `JobRepository` **is not automatically a distributed lease/fencing token** for arbitrary retry-dispatch designs. To guarantee two workers never run the same partition concurrently, design explicit ownership/recovery or use framework-supported patterns within their guarantees.

### Stuck Does Not Equal Crashed

A partition blocked on a DB lock may need query cancellation, lower concurrency, or transaction fixes—not a pod restart. Killing a worker mid-commit can create another “committed without manager knowing” state.

## 21. Graceful Shutdown: Drain First, Shut Down Second

A safe scale-down/rolling-deploy sequence:

1. **Mark `DRAINING`** and set readiness to `NOT_READY` so the orchestrator sees the transition.

2. **Halt new work intake** via the broker listener/admission gate—not just HTTP status.

3. **Monitor active handlers/`StepExecution`s** and prefetched/unacked messages; prevent uncontrolled queue buildup.

4. **Let active work finish within a reasonable deadline**, commit/roll back, and send replies per protocol.

5. **Clean up resources:** close listeners/consumers, executors, JDBC/HTTP clients, and flush telemetry in lifecycle order.

6. **If the deadline expires**, recover incomplete work cleanly via broker/`JobRepository`; never assume everything committed.

7. **Reconcile after rollout:** inspect `StepExecution` statuses, duplicates, lag, DLQs, and business keys.

A common healthy state:

~~~text
workerAdmission = DRAINING
readiness = OUT_OF_SERVICE
liveness = UP
activeStepExecutions = 1
lastCommitAt = recent
~~~

This is healthy draining, not a liveness failure needing restart.

### Spring Boot Graceful Shutdown Is Not Enough for Messaging Workers

For web servers, settings like these enable HTTP graceful shutdown:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 90s
~~~

However, those properties **do not automatically guarantee** every Spring Integration inbound adapter, RabbitMQ/Kafka listener, and worker step drains cleanly per protocol. Configure component lifecycle hooks, shutdown ordering, and test under abrupt kills.

## 22. Kubernetes Termination, preStop, and Intake Shutdown Order

When kubelet terminates a pod, `SIGTERM` and the grace period may arrive while the worker holds a partition. Define:

- Who flips the worker to `DRAINING` first?
- Who stops consumer intake?
- Who awaits active handlers?
- When are replies/ACKs/offset commits sent?
- How long to wait before force termination?
- Who reconciles ambiguous outcomes?

### Grace Periods Need a Real Budget

If p99 chunk duration is 45 seconds, you also need time for replies, rollbacks, and connection shutdown. A 10-second grace period is too short here, while an infinite grace period solves nothing for wedged workers. Choose values from SLOs and failure tests.

### preStop Hooks Are Not a Transaction Protocol

A Kubernetes `preStop` hook can call an internal drain endpoint, yet that endpoint must be authenticated and idempotent; hooks also have timeouts and may not run on crashes. Never rest correctness entirely on hooks.

**Design for sudden kills.** Graceful shutdown reduces redelivery probability, yet cannot eliminate the commit-before-reply window.

### Rolling Deploys Across Versions

Mismatched manager/worker versions can clash on message payloads, `StepExecutionRequest`s, or serializers. `READY` health must reflect compatible protocol support, backed by compatibility tests and rollout strategy. Adding replicas will not fix a protocol mismatch.

## 23. Pure Scheduled-Job Workers: Tie Readiness to How Work Arrives

Not every Spring Batch worker is a message consumer. A process may:

- Pull requests from RabbitMQ/Kafka.
- Be orchestrated by a manager via remote partitioning.
- Accept commands via an internal HTTP endpoint.
- Launch jobs itself via a scheduler or CLI.
- Run a periodic worker step via external orchestration.

Each model has a distinct **admission boundary**. For HTTP workers, `readiness=false` keeps Services from routing HTTP requests. For message workers, you must control the consumer. For scheduler/CLI workers, HTTP readiness **does not stop cron/schedulers from launching jobs**.

If scheduled triggers can fire while `ready=false`, the scheduler must consult the admission policy or pause/disallow launches via lifecycle controls. **Never abort a `RUNNING` job** merely because readiness flipped false: it has its own transactions, checkpoints, and stop/restart protocol.

### Mandatory Design Question

**Who can still hand work to a worker when it is `NOT_READY`?**

If you cannot name a specific component and API enforcing the block, you have observability signals—not real readiness control.

## 24. Retry Storms: Do Not Mask Root Causes with Readiness and Liveness

When the DB goes down, multiple layers may retry simultaneously:

- Producer publish retries.
- Broker requeues/redeliveries.
- Integration handler retry advice.
- Spring Batch chunk/item retries.
- Manager request timeouts/retries.
- Job restarts.

If worker liveness also fails whenever the DB fails, containers crash-loop; every restart wipes in-memory counters and triggers extra reconnect and publish attempts.

### Intentional Retry Budgets

| Layer | Cap |
| --- | --- |
| Handler/worker | Max attempts, backoff + jitter |
| Broker | Delayed retry/DLQ; no tight hot requeues |
| Manager | Outstanding requests cap, timeouts/reconciliation |
| Batch step | Fault-tolerant retry/skip per business exception |
| Job restart | Stable checkpoints, capped execution attempts |
| Database/API | Idempotency keys, unique constraints, quotas |

Readiness `BLOCKED` **throttles new intake during downstream outages**, yet does not mean in-flight requests were ACKed cleanly. In-flight requests must drain, fail explicitly, or redeliver per policy.

### Error Classification

- Transient network/DB errors: reconnect with backoff; keep liveness `UP`.
- Malformed payload schemas or unregistered step names: fail fast to quarantine/DLQ.
- Invalid credentials/permissions: `BLOCKED` or fail startup per policy—never tight-loop retry.
- SQL deadlocks: analyze transactions; apply bounded retries.
- Unrecoverable business validation errors: never try to “fix” via readiness flapping.

## 25. Health and Idempotency Are Two Separate Boundaries

Suppose a worker processes a chunk containing event E42:

~~~text
T0  Broker delivers request C42
T1  Worker writes event E42
T2  Business DB COMMITs
T3  JVM dies before reply/ACK
T4  Request C42 redelivers to another worker
~~~

Both workers can have completely valid liveness and readiness at execution time. **No health probe can prevent duplicate side effects.**

You need business idempotency. With stable event identity, a ledger pattern:

~~~sql
CREATE TABLE applied_business_event (
    event_id UUID PRIMARY KEY,
    payload_sha256 CHAR(64) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Inside the same business transaction, claim the event via the unique constraint and apply the business update once. On duplicate event ID with matching payload, skip reapplying; on matching ID with differing payload, raise a conflict.

Never rely on `messageId`, `correlationId`, `partitionName`, or `jobExecutionId` by default as cross-restart deduplication keys—their scopes belong to transport/execution, not business operations.

For HTTP side effects outside the DB transaction, use API idempotency keys, outbox/inbox tables, or dedicated reconciliation. `READY` health attests only to **intake capability**, never exactly-once execution.

## 26. Minimum Metrics for Worker Readiness and Progress

A good dashboard separates **worker admission** from **execution progress**.

| Metric/Log Field | Question Answered |
| --- | --- |
| `worker_admission_state` | Is state currently `READY`, `BLOCKED`, or `DRAINING`? |
| `worker_readiness_transition_total` | Is the worker flapping? |
| `worker_listener_connected` | Is the consumer connected/bound? |
| `worker_active_handlers` | How many requests are actively processing? |
| `worker_active_step_executions` | How many partition `StepExecution`s are running? |
| `worker_oldest_active_work_age` | How long has the oldest active work been running? |
| `worker_last_progress_age` | How long since real progress occurred? |
| `broker_oldest_message_age` | How long has work been sitting in the broker? |
| `broker_redeliveries_total` | Are requests redelivering heavily? |
| `worker_reply_failures_total` | Are finished chunks failing to reply? |
| `job_repository_write_latency` | Are metadata/checkpoints slowing down? |
| `jdbc_pool_pending` | Is the pool exhausted or queuing? |
| `db_lock_wait` | Are workers contending on locks? |
| `worker_retry_attempts_total` | Are retries amplifying load? |
| `business_reconciliation_failures_total` | Are final outputs failing validation? |

Metric names are **suggestions**, not metrics automatically emitted by Spring Batch/Actuator.

### Avoid High Cardinality

Never attach `stepExecutionId`, `partitionName`, `correlationId`, or customer IDs as default Prometheus labels when values can scale into tens of thousands or millions. Keep them in structured logs/traces; restrict metric labels to bounded dimensions like `job`, `step`, `status`, `workerPool`, and `errorCategory`.

## 27. Log Readiness Transitions with Reasons—Not Every Probe

An endpoint polled by kubelet every five seconds generates millions of useless logs if logged at `INFO` every call.

Instead, log **on state transitions**:

~~~text
INFO  event=worker_admission_changed
      from=STARTING to=READY
      reason=CONSUMER_BOUND
      workerInstance=worker-03

WARN  event=worker_admission_changed
      from=READY to=BLOCKED
      reason=REPLY_BROKER_UNAVAILABLE
      activeStepExecutions=2
      workerInstance=worker-03

INFO  event=worker_admission_changed
      from=BLOCKED to=READY
      reason=DEPENDENCY_RECOVERED
      workerInstance=worker-03

INFO  event=worker_admission_changed
      from=READY to=DRAINING
      reason=ROLLING_DEPLOY
      activeStepExecutions=1
      workerInstance=worker-03
~~~

Include on each transition:

- UTC timestamp and worker instance/version.
- Prior and new states.
- Finite reason code enum.
- Active handlers/`StepExecution`s and queue age where relevant.
- Related `JobExecution`/`StepExecution` IDs in detailed logs/traces—not metric labels.
- Drain deadline timestamp when transitioning to `DRAINING`.

**Never log secrets, passwords, full message payloads, or raw exceptions carrying tokens** just because readiness dropped. Also restrict health endpoint details for unauthenticated callers.

## 28. Hysteresis: Preventing READY/BLOCKED Flapping

A readiness controller flipping state whenever a connection pool hits capacity for an instant can trigger:

1. Multiple pods turning `NOT_READY` simultaneously.
2. Controllers pausing consumers en masse.
3. Queue age spiking and managers timing out.
4. Pods turning `READY` together and getting flooded.
5. An unrecovered DB getting slammed again.

### Illustrative Policy

| Signal | Hypothetical Threshold/Window | Action |
| --- | --- | --- |
| Broker disconnect | Disconnected for 5 seconds without recovery | Switch `BLOCKED`, halt intake |
| DB pool pending | Above threshold continuously for 30 seconds | `DEGRADED`, throttle concurrency |
| DB unable to run essential ops | Confirmed across multiple observations | `BLOCKED` |
| Dependency recovered | Stable for 20 seconds and listener bound | Switch `READY` |
| Shutdown requested | Immediately upon drain trigger | `DRAINING`, stop new intake |

Values are **illustrative**. Every delay increases reaction time; for dangerous failures where taking more work corrupts data, do not wait 30 seconds. For transient blips, hysteresis keeps the fleet steady.

Crucially, separate **health observations** from **admission decisions**. Isolated timeouts may warrant `DEGRADED` without declaring process death.

## 29. Unit Testing HealthIndicator and Lifecycle States

Small unit tests should prove initial state is not `READY`, transitions work accurately, and liveness is not conflated with readiness.

JUnit 5 example for the class in Section 11:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.health.Status;

class WorkerAdmissionHealthIndicatorTest {

    @Test
    void notReadyUntilExplicitlyAllowedAndBlockedDuringDrain() {
        WorkerAdmissionHealthIndicator indicator =
                new WorkerAdmissionHealthIndicator();

        assertEquals(
                Status.OUT_OF_SERVICE,
                indicator.health().getStatus());

        indicator.markReady();
        assertEquals(
                Status.UP,
                indicator.health().getStatus());

        indicator.markDraining();
        assertEquals(
                Status.OUT_OF_SERVICE,
                indicator.health().getStatus());
    }
}
~~~

This verifies **the simple indicator state machine**, not whether listeners actually paused or `JobRepository` is healthy. Add tests at the real boundaries too.

### Deeper Controller Tests

- Consumer bound while DB is unavailable → remains `BLOCKED`.
- DB recovers while handler is unregistered → remains `BLOCKED`.
- All preconditions met → transitions to `READY` cleanly once.
- Broker disconnects while `READY` → switches `BLOCKED` and intake stops per policy.
- In `DRAINING` → never reverts to `READY` on a late reconnect callback.
- Concurrent events from two threads → consistent state.
- Flapping thresholds/hysteresis → no rapid toggling.
- `health()` makes zero DB/API calls; responds quickly and consistently.

## 30. Integration Testing Actuator and Consumer Admission

In Spring Boot integration tests with Actuator and real messaging listeners, verify both **HTTP responses** and **actual work intake**.

| Phase | HTTP Readiness | Expected Consumer Behavior |
| --- | --- | --- |
| Bootstrapped but unbound | 503/`OUT_OF_SERVICE` | Processes zero new requests |
| Listener ready + dependencies OK | 200/`UP` | Accepts requests within budget |
| Explicitly `BLOCKED` | 503/`OUT_OF_SERVICE` | Halts new intake; active work follows drain policy |
| Actively `DRAINING` | 503/`OUT_OF_SERVICE` | Accepts no new work; completes active work |
| After clean stop/restart | Follows bootstrap then `READY` | Consumer reconnects and restores state |

HTTP statuses here assume default Boot mappings and the tested group config; if custom status mappings exist, assert against your real contract.

### Avoid Fixed Sleeps in Tests

A test like:

~~~java
startWorker();
Thread.sleep(3000);
assertReady();
~~~

flakes in CI. Poll conditions with finite deadlines—such as Awaitility for HTTP and listener states—and verify business/metadata outputs after requests complete.

### A Real Broker Matters

In-memory Spring Integration `DirectChannel`s do not simulate ACKs, offset commits, redeliveries, reply routing, or consumer rebalances. Use Testcontainers or a real broker matching production transport to validate readiness realistically.

## 31. Fault-Injection Matrix: Real Workers and Failure Points

| Failure Point | Simulation | What to Verify |
| --- | --- | --- |
| Before listener subscribes | Block broker DNS/connect | Liveness can stay `UP`; readiness must not be `READY` |
| After listener subscribes | Cut broker connection | Admission drops and reconnects cleanly |
| `JobRepository` unavailable | Interrupt metadata DB | Workers do not unsafely accept new `StepExecution`s |
| Business DB pool exhausted | Hold connections in test | Backpressure engages without restart storms |
| API 503/429 | Fault stub/circuit breaker | Retry budgets and readiness policies behave sensibly |
| Handler stuck on DB lock | Hold intentional lock | Progress alerts fire; no unsafe auto-reassignment |
| Worker dies before commit | Kill process | Requests/partitions recover properly |
| Worker dies after commit, before ACK/reply | Precision kill | Zero duplicate business side effects |
| Reply path unavailable | Block reply broker | Correlation/reconciliation works without blind retries |
| `DRAINING` mid-chunk | Scale-down/hook | Zero new intake; in-flight work reaches clear outcome |
| Kafka rebalance | Stop one consumer | Assignments, offsets, and idempotency hold |
| Rolling upgrade | Mixed worker versions | Protocols/schemas stay compatible or fail explicitly |

**Test all three layers:** health/admission state, `JobRepository`/broker state, and business data. Returning 503 properly does not prove requests weren't mis-ACKed.

### Minimum Multi-JVM Test

Run a manager, two worker processes, a real broker, and `JobRepository`. Have worker A begin committing chunks/partitions, then disconnect it while worker B stays alive. Verify the manager does not misroute replies, `StepExecution` ownership/recovery is sound, zero data duplicates appear, and worker readiness reflects actual intake state.

## 32. Case Study: 48 Million Transactions in 40 Minutes

A system processes **48,000,000 transactions** within **40 minutes** using remote partitioning across 12 worker JVMs, Kafka/RabbitMQ depending on transport, and PostgreSQL for `JobRepository` and target storage.

Ideal minimum throughput:

\[
R_{\mathrm{required}}=
\frac{48{,}000{,}000}{40 \times 60}
=20{,}000\ \mathrm{items/s}
\]

This is an ideal floor before startup, queuing, retries, commit overhead, or tail-partition skew.

### Flawed Initial Design

- Worker readiness reported `UP` immediately on Spring Boot `ApplicationReadyEvent`.
- Pods turned `READY` before broker consumers finished subscribing.
- Manager flooded the broker with partition requests.
- Target DB overloaded; handlers retried relentlessly.
- Liveness ran a DB ping, causing multiple JVMs to crash-loop simultaneously.
- Replies dropped, work re-dispatched, and writers were not fully idempotent.

Dashboards reported high “messages processed,” yet `JobExecution` missed SLA and business reconciliation uncovered duplicates.

### Improved Design

1. Readiness switches to `READY` only after handlers, `JobRepository`, and consumer intake are genuinely active.
2. Liveness does not fail directly on shared DB/broker outages.
3. A worker admission controller synchronizes HTTP readiness with listener pause/stop controls.
4. Manager caps outstanding partitions; consumer concurrency is bounded.
5. Retry budgets, exponential backoff + jitter, and DLQ/quarantine are enforced.
6. Writers use idempotent upserts/ledgers keyed by business key.
7. Dashboards track worker progress, DB lock waits, pool pending waits, and broker queue age.
8. Rolling deploys drain cleanly, never reassigning the same `StepExecution` without ownership enforcement.

### Hypothetical JDBC Connection Budget

The DB permits 140 connections. With 12 worker JVMs at max 8 connections each, worker ceiling is `12 × 8 = 96`. Reserve 16 for manager/other metadata pools and 24 for other apps/headroom:

\[
96+16+24=136 \leq 140
\]

This is only the **configured connection ceiling**, not proof DB CPU/I/O/locks handle the load. Scaling to 16 workers at max 8 pushes workers alone to 128 plus 40 = 168, blowing past budget.

### Illustrative Benchmark

| Configuration | Useful Throughput | Ideal Time (N / R) | Outcome |
| --- | ---: | ---: | --- |
| 8 workers, DB contention | 17,000 items/s | 47.1 min | Misses SLA |
| 12 workers, DB contention | 21,000 items/s | 38.1 min | Minimal headroom |
| 12 workers, contention fixed + bounded retries | 24,000 items/s | 33.3 min | Solid headroom |
| 16 workers, DB near ceiling | 25,000 items/s | 32.0 min | Tiny marginal gain |
| 12 workers, non-idempotent retries | 26,000 attempts/s reported | Unreliable | FAILS correctness |

All numbers are **hypothetical**. `N/R` estimates throughput runtime, not true `JobExecution` wall time. Always benchmark full jobs with retries/failover and reconcile business keys before choosing a configuration.

### Incident Takeaways

Accurate readiness governs **when to accept more work**; it does not fix DB contention or duplicates on its own. Accurate liveness prevents restart storms, yet does not stop zombie `StepExecution`s. Combine ownership/recovery, backpressure, idempotency, and observability.

## 33. Runbook for NOT_READY Workers

When alerts report multiple `NOT_READY` workers, never blindly restart the fleet.

**Step 1 — Classify the signal.** Inspect readiness state/reason, liveness, startup status, and active handlers. If `DRAINING` during a planned rollout, it may be expected.

**Step 2 — Inspect the broker.** Check RabbitMQ connections/channels/consumer counts and ready/unacked messages; or Kafka consumer assignments, lag, rebalances, and paused state.

**Step 3 — Inspect `JobRepository`.** Check metadata schema, connection waits, `RUNNING`/`FAILED` `StepExecution`s, and stale executions.

**Step 4 — Inspect downstream systems.** Check JDBC active/pending counts, SQL latency, lock waits, HTTP 429/503s, and CPU/heap/GC.

**Step 5 — Verify actual admission.** Did workers pause intake? Is work still running? Are queues flooding because the manager keeps publishing?

**Step 6 — Inspect retries.** Check attempts/backoff/DLQs and load amplification; never enable hot requeues just to “make readiness green.”

**Step 7 — Pick recovery.** Reconnect, tune capacity, or restart individual workers per root cause; reconcile ambiguous `StepExecution`s before re-dispatching.

**Step 8 — Reconcile.** Confirm `JobExecution` outcomes and final data; green logs/health `UP` never prove output correctness on their own.

### When Should You Restart a Process?

Only on unrecoverable local failures, or when the runbook verifies safe restart for active `StepExecution`s. During shared DB or broker outages, mass restarts rarely help.

## 34. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “`/health` returning 200 means the worker can process partitions.” | Consumers, `JobRepository`, or reply paths may still be broken. |
| “Pod readiness false stops Kafka/RabbitMQ message delivery.” | Not automatically; requires listener/admission control. |
| “Fail liveness when the broker is down so kubelet restarts.” | Restart storms make outages worse. |
| “`ApplicationReadyEvent` means consumers are subscribed.” | Two distinct lifecycles that require explicit verification. |
| “Readiness false means all chunks rolled back.” | The worker may be draining and committing cleanly. |
| “Health `UP` proves `StepExecution` is advancing.” | Progress must be monitored separately. |
| “Manager timeout means the old worker stopped.” | The old worker may still be running or already committed. |
| “`JobRepository RUNNING` always proves the process is alive.” | Metadata can go stale after crashes or network splits. |
| “Restarting the pod guarantees zero duplicate writes.” | Duplicates can still occur in the commit-before-reply window. |
| “Kafka pause equals stop and offset commit.” | Pause, stop, and offset commits are distinct contracts. |
| “RabbitMQ ACK means exactly-once DB commit.” | Not atomic by default. |
| “Adding workers solves pool exhaustion.” | Extra connections and locks can slow the DB down further. |
| “Query every dependency inside the probe to be safe.” | Heavy probes add load and cause false failures under stress. |
| “Flip `NOT_READY` the instant the JDBC pool fills once.” | Requires capacity policy and hysteresis. |
| “Missing `partition_finished` log means rollback.” | JVM may have died after commit before flushing logs. |
| “Health is an idempotency/restart mechanism.” | Health handles observability/admission; correctness needs transactions and metadata. |

## 35. Worker Production-Readiness Checklist

- [ ] Liveness, startup, readiness, progress, and correctness are clearly defined.
- [ ] Liveness never fails on shared DB/broker/API outages.
- [ ] Startup probe provides realistic bootstrap time with a finite deadline.
- [ ] Readiness never turns `READY` before handlers, listeners, and essential dependencies are ready.
- [ ] `ApplicationReadyEvent` is never treated as the sole readiness signal.
- [ ] Custom `HealthIndicator` responds quickly with zero side effects.
- [ ] Broker consumer intake genuinely pauses/throttles when `BLOCKED` or `DRAINING`.
- [ ] Kubernetes readiness false is not mistaken for pausing the broker.
- [ ] Remote chunking verifies reply paths and correlation.
- [ ] Remote partitioning verifies `JobRepository`, `StepLocator`, and `ExecutionContext`.
- [ ] Outstanding work, executor concurrency, and consumer concurrency are bounded.
- [ ] JDBC/HTTP pools are budgeted cluster-wide, not merely per JVM.
- [ ] Readiness thresholds use hysteresis to prevent flapping.
- [ ] Metrics track progress for active `StepExecution`s and queue age.
- [ ] Procedures handle stuck workers, stale metadata, and safe ownership transfers.
- [ ] The same `StepExecution` is never reassigned while the old worker may still be running.
- [ ] Bounded retries, backoff/jitter, and DLQ policies are enforced.
- [ ] Writers are idempotent, with reconcilable checkpoints and restarts.
- [ ] Workers drain gracefully prior to scale-down or rolling deploys.
- [ ] Termination grace periods accommodate p99 chunks, rollbacks, and replies.
- [ ] Architecture stays safe even when workers are killed abruptly without running lifecycle hooks.
- [ ] Health endpoints are secured and suppress sensitive details and secrets.
- [ ] Logs capture readiness transition reasons while dynamic IDs stay out of high-cardinality metric labels.
- [ ] Unit/integration tests prove `NOT_READY` workers stop consuming work.
- [ ] Fault injection covers pre/post-commit crashes and lost replies.
- [ ] Runbooks handle outages without mass restarts.
- [ ] Solutions pass only when useful throughput, SLA, **and** data correctness all pass.

## 36. Self-Check Questions

**1. A worker returns HTTP 200 yet its Kafka listener has zero assigned partitions. Should it be considered `READY`?**

No, if the readiness contract requires the ability to receive records. Measure actual listener/assignment/admission state; HTTP liveness `UP` only proves the process is alive.

**2. The DB stalls briefly for 20 seconds. Why shouldn't liveness fail?**

Because it is a shared dependency outage, not an unrecoverable process fault. Restarting every worker triggers reconnect and retry storms.

**3. Does a `NOT_READY` pod stop pulling RabbitMQ messages?**

Not automatically. The worker must pause/stop listener intake via its lifecycle API or an admission boundary.

**4. Can a `DRAINING` worker still have a `RUNNING` `StepExecution`?**

Yes. It is finishing work already accepted while refusing new work. That is normal, not an automatic error.

**5. Why does `JobRepository` matter for remote partitioning readiness?**

Workers must fetch `StepExecution`/`ExecutionContext` and persist checkpoints/statuses per protocol. Inaccessible metadata breaks processing and recovery.

**6. Beyond inbound consumption and the writer, what path must remote chunking check?**

The reply/correlation path back to the manager; committing to the DB and losing the reply causes timeouts and redeliveries.

**7. HikariCP pending waits are rising—should you immediately restart the worker?**

No. Inspect DB load, locks, query latency, and pool budgets; lowering concurrency or tuning the DB may be needed instead.

**8. Does `ApplicationReadyEvent` guarantee Kafka consumers are subscribed?**

No. It is a Spring Boot lifecycle milestone; verify actual listener/consumer state.

**9. A worker emits a heartbeat every second. Does that prove its partition is progressing?**

No. The timer can fire while handlers sit deadlocked on the DB. Track work progress and metadata separately.

**10. The manager times out on a `StepExecution`. Should it immediately hand it to another worker?**

No, while the old worker might still be running. Reconcile ownership, metadata, and side effects first.

**11. What three distinct problems do liveness, readiness, and idempotency solve?**

Liveness decides whether to restart the process; readiness controls admission of new work; idempotency protects business effects when work replays.

**12. Should a `HealthIndicator` polled every five seconds scan the entire source table?**

No. Probes must be fast and lightweight, avoiding extra load, deadlocks, and timeouts under stress.

**13. Does Kafka pause automatically commit offsets for already-processed records?**

No. Pausing intake and committing offsets are separate contracts governed by listener ACK/transaction policies.

**14. When a worker dies after DB commit yet before ACK, what can happen?**

The broker may redeliver; idempotent writers, correlation, and reconciliation prevent duplicate side effects.

**15. When scaling replicas from 12 to 16, why must you recalculate the JDBC pool?**

The cluster-wide connection ceiling grows with pool count, risking exceeding the DB connection budget or worsening lock contention even when per-JVM settings stay unchanged.

**16. When is readiness `DOWN` actually good behavior?**

When the worker is intentionally `DRAINING`, still bootstrapping, or temporarily unable to accept new work safely. Liveness can stay `UP` while active work drains.

---

**Remember:** **Liveness decides whether a process needs restarting; readiness decides whether it can accept new work; progress shows whether `StepExecution` is advancing; correctness requires `JobRepository` and data reconciliation.** For Spring Batch workers consuming from RabbitMQ or Kafka, HTTP readiness **does not control consumers automatically**. A sound design links admission signals to listener lifecycles, backpressure, and graceful draining—while surviving post-commit/pre-reply crashes, handling retries/restarts safely, and preventing restart storms during shared dependency outages. The goal is **workers with explicit intake control, reliable recovery, and accurate data completion within SLA**.
