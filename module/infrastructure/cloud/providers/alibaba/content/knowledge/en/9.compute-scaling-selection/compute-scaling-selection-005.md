# Safe Scale-In and Draining In-Flight Work on Alibaba Cloud

> **Chapter:** Compute Scaling and Selection  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Java/Spring Boot systems on Alibaba Cloud using ECS, Auto Scaling, ALB, VPC, RDS, OSS, and container/serverless platforms. This lesson focuses on **reducing instance count without breaking requests, losing background work, or corrupting data**, while keeping compute costs aligned with actual demand.

## 1. Why is scale-in harder than shutting down a machine?

During traffic surges, systems typically **scale out**: adding instances to distribute load. When traffic subsides, they **scale in**: reducing instances to avoid paying for idle resources.

Terminating an ECS instance while requests or jobs are still running can cause:

- Clients receiving `502`, `503`, `connection reset`, or timeouts.
- An order-creation transaction committed to RDS before the HTTP response reached the customer, causing the next retry to create a duplicate.
- A worker that downloaded an object from OSS and reached 90% completion getting killed, leaving uncleaned intermediate files and incomplete output.
- A consumer acknowledging (*acknowledge*) a message too early, marking it processed even though business changes never committed.
- A WebSocket/SSE stream abruptly disconnecting with no reconnect strategy on the client.
- Auto Scaling oscillating between adding and removing instances on noisy metrics, disrupting service and creating needless cost.

Therefore, **safe scale-in** is not simply "waiting a few seconds before terminating." It is a coordinated protocol across **compute orchestration, load balancer, application, queues, database, and observability**.

**Learning outcomes:** After this lesson, learners can explain the ECS Auto Scaling scale-in lifecycle, design *connection draining*, configure Spring Boot graceful shutdown, stop accepting new jobs, preserve in-flight jobs, enforce bounded wait deadlines, handle retries/idempotency, and run intentional scale-in tests.

**Caveats:** API names, lifecycle states, wait durations, connection draining features, backend attachment mechanics, and termination policies depend on specific Alibaba Cloud services and versions. This lesson presents **architectural models and verification checkpoints**; when configuring production, cross-check official documentation for Auto Scaling (ESS), ALB/SLB, ECS, and your chosen runtime platform.

## 2. Classifying work before deciding how to drain

A Spring Boot instance may serve HTTP traffic and run background tasks simultaneously. Each workload class requires a different draining approach.

| Work type | Examples | Risk when instance disappears | Proper completion approach |
| --- | --- | --- | --- |
| Short HTTP requests | `GET /products`, `POST /orders` | Lost response, client retries causing duplicate side effects | Stop new requests; wait for in-flight; idempotency for writes |
| Long HTTP requests | Report exports, large uploads | Cut off at drain timeout | Move to async jobs or add resume/checkpoints |
| Background jobs | PDF invoice generation, OSS image resizing | Lost progress, partial outputs | Stop claiming jobs; finish within deadline or return to queue |
| Message consumers | RocketMQ/Kafka-compatible/appropriate queue | Bad acks, lost or duplicated processing | Pause consumer; ack after commit; handle duplicates |
| Schedulers | End-of-day aggregation | Multiple instances overlap or job aborted | Leases/leader election or distributed schedulers |
| WebSocket/SSE | Live notifications, dashboards | Long-lived connections severed | Signal reconnect, cursor/resume, and max timeout |
| RDS transactions | Inventory deduction, invoice creation | Rolled-back transactions or uncertain commit outcome | Short transactions, locks/idempotency, controlled retries |
| OSS file/multipart uploads | Large file uploads to buckets | Dangling multipart parts, incomplete objects | Resume/abort lifecycle rules; idempotent object keys |

Classify work by *duration, retryability, idempotency, and durable persistence*. Work without crash recovery cannot be guaranteed safe by a lifecycle hook alone.

### 2.1. Three engineering objectives

1. **Assign no new work to a departing instance:** remove the instance from routing/work assignment.
2. **Give in-flight work a fair chance to finish:** enforce bounded drain windows rather than waiting forever.
3. **If unfinished, make safe retry possible:** use durable queues, checkpoints, leases, idempotency, and proper transactions.

The third objective is vital because unannounced shutdowns—OOM kills, kernel panics, hardware power loss, zone failures, or platform-policy reclaims—can always occur.

## 3. Alibaba Cloud components involved in scale-in

Consider the logical diagram for an `order-service` backend:

```mermaid
flowchart TB
    Client["Client / mobile"] --> ALB["ALB: target health + drain"]
    subgraph ASG["Auto Scaling group / compute pool"]
        A["ECS A\nSpring Boot"]
        B["ECS B\nSpring Boot"]
        C["ECS C\nSpring Boot\nscaling in"]
    end
    ALB --> A
    ALB --> B
    ALB --> C
    C -->|Processing| RDS[("RDS")]
    C -->|Processing| OSS["OSS"]
    C -->|Consumer| MQ["Message queue"]
    ESS["Auto Scaling decision"] --> HOOK["Lifecycle hook / orchestration"]
    HOOK -->|Stop new work| ALB
    HOOK -->|Drain + checkpoint| C
    HOOK -->|Allow termination to proceed| ESS
```

**Layers of responsibility:**

- **Auto Scaling:** decides capacity changes and which group instance is eligible for scale-in per policies and group state.
- **Lifecycle hook/orchestration:** when supported and configured, opens a waiting window to execute cleanup before termination.
- **ALB/Server Load Balancer:** manages backend targets, health checks, and stopping new connections/connection draining per product specs.
- **Spring Boot:** stops accepting new requests, finishes managed in-flight requests, and closes resources on stop signals.
- **Queue/worker:** stops claiming jobs, writes checkpoints/leases, and acks at the right moment.
- **RDS/OSS:** persists durable state so another instance can resume or clients can safely retry.
- **CloudMonitor, SLS, ActionTrail:** metric/log/audit sources supporting visibility and investigation per product capabilities.

**No single mechanism** covers every layer automatically. For instance, ALB can stop sending HTTP requests to a target, but it will not automatically pause a RocketMQ consumer.

## 4. Scale-out, scale-in, and safe ordering

Scale-out is relatively straightforward: create instance -> bootstrap -> app ready -> enter traffic pool.

Scale-in should proceed in reverse with extra safeguards:

```mermaid
flowchart TD
    Decide["Decide capacity reduction"] --> Select["Select departing instance"]
    Select --> Wait["Lifecycle wait / orchestration if present"]
    Wait --> NoNew["Stop accepting new HTTP/jobs"]
    NoNew --> Dereg["Deregister/drain at ALB and dispatchers"]
    Dereg --> Finish{"In-flight finished\nwithin allowed window?"}
    Finish -->|Yes| Commit["Commit results + ack properly"]
    Finish -->|No| Recover["Checkpoint / return to queue / safe retry"]
    Commit --> Close["Close resources, shutdown Spring Boot"]
    Recover --> Close
    Close --> Complete["Complete hook / allow termination"]
    Complete --> Terminate["ECS leaves group"]
```

This is the **desired logical sequence**, not the default automatic behavior of every Auto Scaling version. Different products or attachment types execute deregistration or lifecycle callbacks in specific orders. Measure and verify in your actual environment rather than assuming ALB stops traffic the instant a lifecycle hook fires.

### 4.1. Do not equate "selected for scale-in" with "traffic stopped"

An instance selected for scale-in may still hold:

- Active HTTP requests running in thread pools.
- Open HTTP keep-alive connections or HTTP/2 streams.
- Queue messages received by a consumer but not yet acked.
- Actively executing scheduled tasks.
- Open database transactions.
- Multi-hour WebSocket or SSE sessions.

Measure per-instance **in-flight work**; low CPU or falling aggregate QPS does not prove all sessions have closed.

### 4.2. Scale-in policy differs from work-drain policy

A group can select instances for removal by age, Availability Zone, configuration, or supported policies. Those policies answer **which machine leaves**, not **when it is safe to leave**.

If an instance runs 30-minute jobs while the lifecycle timeout is 2 minutes, redesign the jobs with checkpoints/leases or isolate workers onto an appropriate pool. Do not stretch wait windows indefinitely to dodge durability design.

## 5. Lifecycle hooks in ECS Auto Scaling

When supported and configured, a **lifecycle hook** places an instance into a wait state during scale-in so an orchestrator can send notifications, check running tasks, and finish work before termination.

Reference flow:

1. Auto Scaling determines capacity must shrink per policy.
2. The system selects an ECS to remove from the group.
3. The scale-in lifecycle hook enters a **waiting** state and emits an event/notification via the configured channel.
4. A reliable handler receives the event, extracting **instance ID, scaling group ID, lifecycle token, and deadline** from the actual event payload.
5. The handler marks the instance ineligible for new work, coordinates ALB/consumers, and tracks in-flight task counts.
6. Upon completion or approaching deadline, it checkpoints/requeues unfinished work and invokes the lifecycle completion action.
7. Auto Scaling finishes removing the instance per product mechanics.

```mermaid
sequenceDiagram
    participant ESS as Auto Scaling
    participant Hook as Lifecycle hook
    participant Ctrl as Drain controller
    participant ALB as ALB
    participant App as ECS Spring Boot
    participant MQ as Queue
    ESS->>Hook: Scale-in instance selected
    Hook->>Ctrl: Notification + lifecycle context
    Ctrl->>ALB: Stop new routing / deregister target
    Ctrl->>App: Begin draining
    App->>MQ: Pause intake; finish/return unfinished work
    Ctrl->>App: Query in-flight/readiness
    App-->>Ctrl: Drained / timeout and checkpoint status
    Ctrl->>ESS: Complete lifecycle action
    ESS->>App: Shutdown / terminate instance
```

Alibaba Cloud APIs may include actions like **CompleteLifecycleAction** and wait-extension/heartbeat mechanisms if supported by the hook. Verify exact action names, token/instance parameters, RAM permissions, and time limits in current official docs. Never assume every lifecycle hook allows infinite extensions or that omitting the complete call cancels scale-in.

### 5.1. What if notifications are lost or the controller crashes?

Design for failure modes:

- Missing notifications or **duplicate** deliveries.
- Controller crashing after deregistering the target but before completing the hook.
- Controller sending drain commands multiple times.
- Instance already gone when a callback arrives.
- Lifecycle deadline expiring before a job finishes.
- Insufficient RAM permissions to act on ALB/Auto Scaling.

**Controllers should be idempotent.** Tie each drain to an instance/lifecycle token, persist state with expiration, implement backoff retries and alerts, and complete hooks under an approved failure policy. Never allow duplicate notification handling to terminate or stop unrelated instances.

### 5.2. Instance protection and proper grouping

If Auto Scaling supports **instance scale-in protection** for the instance/group type, use it selectively when a machine holds uninterruptible work. Overusing protection can prevent the group from shrinking, skew zone balance, and inflate costs.

Never treat protection as your primary mechanism for persisting business state. **Job state belongs in durable storage**, not on an immortal ECS. Instance protection is only a supplemental control and needs a removal workflow.

## 6. ALB draining: stopping new traffic before stopping the app

For HTTP/HTTPS APIs, a vital control point sits at the **load balancer**. With ALB, verify supported backend target deregistration, connection draining, listener/server group, and health check capabilities.

Sound sequence:

1. Mark the instance unready for new requests or remove it from the backend target list via ALB mechanics.
2. Wait for routing changes to propagate; never assume an API return means every proxy/POP stopped routing instantly.
3. Let already-arrived requests finish within an allowed window.
4. Only then signal Spring Boot to stop, aligning SIGTERM timing with ALB behavior.
5. Verify request error rates stay flat and sufficient healthy instances remain.

**Distinguish three concepts:**

| Concept | Meaning | What it does not guarantee |
| --- | --- | --- |
| Health check failing / readiness false | Signals ALB or orchestrator not to pick the target for new requests | Does not mean in-flight requests have finished |
| Target deregistration | Removes target from server group per product mechanics | Does not guarantee instant termination of all connections |
| Connection draining | Allows existing connections/requests to finish within a wait window | Does not handle message queues, DB transactions, or non-HTTP schedulers |

Do not rely exclusively on health checks. Health checks use **intervals and consecutive failure thresholds**, so flipping readiness to false takes time before the load balancer stops selecting the target. Graceful connection release differs across ALB/SLB products; test directly against your exact setup.

### 6.1. Example trace of a POST order request

A client sends `POST /api/orders` to ALB, which forwards to ECS C. ECS C writes to RDS and returns HTTP. Simultaneously, Auto Scaling moves to remove C.

- If C is killed before DB commit, the transaction rolls back; the client retries.
- If commit succeeds but the socket closes before sending the response, the client **does not know** the order succeeded; a retry could create a duplicate.
- If ALB stops routing new requests and lets existing requests complete, error probability drops, though mid-flight crashes remain possible.

Therefore, alongside draining, enforce **idempotency keys** or duplicate-detection rules and database unique constraints on mutating operations.

### 6.2. WebSocket, SSE, and HTTP streaming

WebSocket/SSE connections can outlast lifecycle timeouts; you cannot wait for "all connections to close naturally." Design for:

- Sending an application shutdown warning or appropriate close frame.
- Client reconnection through ALB while preserving session/authentication.
- Persistent cursors/`last-event-ID` or durable offsets if streams cannot drop events.
- Maximum connection draining caps plus client reconnect backoff.
- Zero reliance on in-memory sessions surviving on the departed ECS.

For HTTP/2 multiplexing and long polling, test exact behavior; "stopping new connections" does not always stop an already-open connection from opening new streams as expected.

## 7. Spring Boot graceful shutdown: letting active requests finish

Spring Boot supports graceful shutdown on supported embedded web servers per version. Typical config:

```properties
# Spring Boot (verify against your project version)
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=45s

# Use Actuator if exposing health/readiness probes
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
```

When the process receives a proper stop signal (e.g., SIGTERM closing the Spring application context cleanly), graceful shutdown stops accepting new requests and allows active requests to complete within the timeout. **Do not treat graceful shutdown as a safe shutdown for arbitrary background jobs**; workers, schedulers, databases, and client connections must be managed explicitly.

Operational notes:

- `timeout-per-shutdown-phase` caps **each lifecycle phase**, not necessarily total process shutdown time.
- Kubernetes, systemd, ECS Auto Scaling, and ALB each enforce **their own timeouts**; external limits can kill the process before Spring finishes.
- SIGKILL, OOM, or hard power-off **bypass** graceful shutdown.
- The readiness endpoint must actually be wired into ALB/health checks to influence routing.
- Server thread pool/connection limits and request timeouts must align with the drain window.

### 7.1. Setting readiness false earlier during shutdown

With Spring Boot Actuator, **ApplicationAvailability** lets the app signal refusal of traffic. For example, an orchestrator calls a protected *internal drain action*, shifting readiness to `REFUSING_TRAFFIC` prior to stopping the process:

```java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;

@Service
public class DrainCoordinator {
    private final ApplicationContext context;

    public DrainCoordinator(ApplicationContext context) {
        this.context = context;
    }

    public void beginDrain() {
        AvailabilityChangeEvent.publish(
                context, ReadinessState.REFUSING_TRAFFIC);
        // Notify workers to stop accepting new jobs here.
    }
}
```

This illustrates the **core of a drain action**, omitting management APIs and authentication. Any endpoint invoking `beginDrain()` must live on a private network with strict authentication and authorization; never expose it publicly where any client could stop a backend from serving traffic.

Key nuance: readiness lets ALB/health checks observe status **only if they actively poll that readiness endpoint and interpret its output**. It does not instantly remove a target from ALB. The orchestrator must wait for propagation/health windows or explicit deregistration before stopping the process.

### 7.2. Systemd on ECS

When running `order-service` via systemd, configure:

```ini
[Unit]
Description=Spring Boot Order Service
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=orderapp
WorkingDirectory=/opt/order-service
ExecStart=/usr/bin/java -jar /opt/order-service/order-service.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=100
KillSignal=SIGTERM

[Install]
WantedBy=multi-user.target
```

`TimeoutStopSec=100` grants systemd a wait window; adjust it after measuring actual shutdown time and Auto Scaling hook deadlines. If systemd force-kills after timeout, Java loses its chance to drain. When testing manual stops via `systemctl stop`, ensure no supervisor restarts the service or re-registers it into ALB.

Never swap `SIGTERM` for `SIGKILL` to speed up stops; if shutdown takes too long, investigate hung jobs and resource limits instead of disabling graceful shutdown.

### 7.3. Distinguishing readiness and liveness

- **Readiness:** should the instance receive **new traffic**?
- **Liveness:** is the process alive or does it need a restart?

During drain, readiness should turn false while liveness stays true: if liveness fails, a supervisor may restart the process and prematurely abort in-flight work. How ALB or runtimes consume these probes must be explicitly configured; ALB health checks and Kubernetes readiness/liveness are related but not identical in mechanics.

## 8. Tracking in-flight work in Java

To know when an instance can exit, measure active requests/jobs. For self-managed workers, use an **admission gate**:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class WorkGate {
    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final AtomicInteger inFlight = new AtomicInteger();

    public boolean tryBegin() {
        if (!accepting.get()) {
            return false;
        }

        inFlight.incrementAndGet();

        // Re-check to handle race with drain start signal.
        if (!accepting.get()) {
            inFlight.decrementAndGet();
            return false;
        }

        return true;
    }

    public void finish() {
        inFlight.decrementAndGet();
    }

    public void beginDrain() {
        accepting.set(false);
    }

    public int inFlight() {
        return inFlight.get();
    }

    public boolean isDrained() {
        return !accepting.get() && inFlight.get() == 0;
    }
}
```

**Race condition explanation:** if drain starts right after the first check but before incrementing the counter, the second check prevents a new job from slipping through post-drain. If a job was accepted and incremented before drain, the drain controller waits for that job to finish.

Every caller succeeding on `tryBegin()` must invoke `finish()` inside a `finally` block so the counter never leaks. Test race conditions and ensure rejected jobs never decrement the counter.

**Limitation:** this pattern fits *application-managed synchronous workers*; it does not automatically track HTTP requests, WebSockets, reactive streams, or third-party library background threads. For WebFlux/SSE, track subscription/stream lifecycles; for async servlet HTTP requests, a filter's `finally` block may run before request completion. Use framework-lifecycle metrics/observers rather than forcing one simple counter onto every traffic type.

### 8.1. Sample message handler

```java
public void handle(Message message) {
    if (!workGate.tryBegin()) {
        // Consumer should pause intake or use broker retry/requeue;
        // never ack an unprocessed message.
        return;
    }

    try {
        businessService.processIdempotently(message);
        acknowledger.ack(message);
    } finally {
        workGate.finish();
    }
}
```

This is **Java-like pseudocode**: `Message`, `businessService`, and `acknowledger` represent system abstractions. In real code, if a consumer already pulled a message and `tryBegin()` returns false, use the broker's **negative ack/requeue/retry or unclaim** mechanism; simply returning may not redeliver the message. If the broker auto-acks on callback return, disable auto-ack or use the right consumer API.

Desired success order: **durable business processing -> commit -> ack**, never ack first hoping processing succeeds later. If ack fails after commit, the message may be redelivered—so `processIdempotently` must tolerate duplicates.

## 9. Stopping consumers and background jobs properly

### 9.1. Queue consumers with RocketMQ or equivalent brokers

In systems using Alibaba Cloud Message Queue for Apache RocketMQ (or another broker), a worker pulls messages to generate invoices/images. On scale-in:

1. Mark the worker **draining**.
2. Stop or pause pulling **new messages** using the proper consumer API/framework.
3. Retain already-pulled, unfinished messages.
4. Let jobs complete if time remains and commit durably.
5. Ack per broker semantics **only after successful completion**.
6. Unfinished jobs must be retried/requeued via broker mechanisms, potentially relying on visibility/lease expiration or consumer rebalancing.
7. Close clients, thread pools, and connections only once no new work can start.

Ack behavior, offset commits, message invisibility, retry delays, max delivery limits, consumer group rebalancing, FIFO ordering, and transaction semantics **differ by broker, SDK version, and consumer mode**. Never copy a generic "nack" call across different MQ clients. Read the exact docs for your RocketMQ/SDK or Kafka-compatible stack before implementation.

### 9.2. At-least-once delivery and idempotency

In messaging, **at-least-once delivery** is the norm: a message can arrive again after timeouts, instance crashes, or failed acks.

Invoice creation example:

- `messageId` or `invoiceCommandId` stays stable across retries.
- An RDS table enforces a unique constraint on `invoice_command_id`.
- Inside the transaction, execute only if the command is not yet completed; persist status/result.
- If replayed, the worker reads prior status and avoids creating duplicate objects/orders.
- Ack after transaction and side effects follow a consistent strategy.

Never claim **end-to-end exactly-once** merely because a broker offers transaction features. Systems spanning RDS, OSS, and external APIs must enforce duplicate handling at side-effect boundaries.

### 9.3. Long jobs and checkpoints

Suppose a job processing 30,000 images takes 40 minutes while the drain window is only a few minutes. Never wait for the whole job on a terminating ECS. Instead:

- Split into small batches, each with a stable job ID.
- Persist checkpoints/offsets in RDS or durable storage.
- Use expiring leases and job-claiming mechanics so another instance can resume.
- Record each batch result via safely retryable operations.
- When draining: stop claiming new batches, finish the current batch or checkpoint, then release or expire the lease per design.
- When a new instance takes over: read checkpoint, check version, and continue.

**Never use local files on the ECS OS disk as the sole checkpoint store.** Once the instance terminates, the disk may be deleted or inaccessible to other workers.

## 10. Leases, fencing, and preventing split-brain writes

A durable job record might store:

| Field | Meaning |
| --- | --- |
| `job_id` | Job identifier key |
| `state` | `PENDING`, `RUNNING`, `DONE`, `FAILED`, ... |
| `owner_id` | Instance/worker currently holding the job |
| `lease_until` | Temporary processing expiration timestamp |
| `attempt` | Attempt counter |
| `checkpoint` | Last completed position |
| `lease_token` or version | Ownership generation tag preventing stale writes |

Job acquisition must be **atomic**. Illustrative SQL (adapt to actual RDS MySQL schema and engine):

```sql
-- :... values are application bind parameters.
UPDATE jobs
SET owner_id = :worker_id,
    lease_token = :new_token,
    lease_until = :deadline,
    state = 'RUNNING',
    attempt = attempt + 1
WHERE job_id = :job_id
  AND (
    state = 'PENDING'
    OR (state = 'RUNNING' AND lease_until < :now)
  );
```

The application checks updated row count: if 0, the worker does not own the job and must not run it. On completion, re-verify the token:

```sql
UPDATE jobs
SET state = 'DONE',
    checkpoint = :final_checkpoint
WHERE job_id = :job_id
  AND owner_id = :worker_id
  AND lease_token = :lease_token
  AND state = 'RUNNING';
```

If updated rows equal 0, the worker lost ownership or state changed; **never assume the commit succeeded**. For external side effects (OSS or payment APIs), enforce idempotency/fencing at the target system too. This SQL is a conceptual skeleton; use proper transactions, isolation levels, and consistent clocks to avoid production races.

### 10.1. Lease expiration does not stop the old worker

During a network partition or long GC pause on an ECS, its lease may expire and a new worker claims the job. The old worker can **wake up and keep writing**, resulting in two active writers.

Mitigations include monotonically increasing fencing tokens per claim, token validation on write, timeouts, and halting work when lease renewal fails. For external services unaware of fencing tokens, use unique keys, conditional writes, or transactional outboxes to prevent duplicate side effects.

## 11. Protecting transaction boundaries across RDS, OSS, and queues

Scale-in exposes gaps between systems that do not share atomic transactions.

### 11.1. Committed to RDS but failed before MQ ack

```mermaid
sequenceDiagram
    participant MQ as Message broker
    participant A as Worker ECS A
    participant DB as RDS
    participant B as Worker ECS B
    MQ->>A: Deliver message M
    A->>DB: Begin transaction + update
    DB-->>A: Commit OK
    Note over A: Scale-in / crash before ack
    MQ->>B: Redeliver M
    B->>DB: Attempt same business key
    DB-->>B: Detect already processed (idempotency)
    B->>MQ: Ack M
```

A Java `try/finally` block cannot guarantee "RDS commit and MQ ack are always one atomic transaction" when RDS and MQ are separate systems. Instead, embrace redelivery and **handle duplicates safely**.

### 11.2. Uploaded to OSS before recording result in RDS

Suppose a worker uploads `invoices/123.pdf` to OSS, then terminates before saving success to RDS. Retries should:

- Derive object keys from stable business IDs/versions to avoid piling up duplicate files per retry.
- Verify object existence, metadata/checksum, and integrity.
- Use conditional overwrites or object versioning as required.
- Persist result status transactionally; clean up unreferenced objects via lifecycle workflows.
- For incomplete multipart uploads, configure cleanup/lifecycle rules so orphaned parts do not accumulate storage bills.

Never treat an OSS upload success as whole-job completion until RDS commits the record.

### 11.3. Transactional outbox

When an order state change must emit an event, the **transactional outbox** pattern writes the business row and outbox event inside the **same RDS transaction**. A separate publisher relays outbox events to MQ and marks them published with retries.

This prevents "order committed but app died before publishing event." Publishers can still emit duplicates; consumers must remain idempotent. When scaling in a publisher, stop claiming new batches and finish or release unfinished batches per lease.

## 12. Timeout budgeting: aligning every deadline

A draining flow involves multiple deadlines:

- **T_hook:** remaining time before lifecycle hook timeout / Auto Scaling proceeds.
- **T_routing:** time for ALB to stop selecting the target and propagate per product behavior.
- **T_request:** wait time for in-flight requests to finish.
- **T_worker:** time to pause consumers, checkpoint, or finish jobs.
- **T_shutdown:** time for Spring Boot, systemd, JVM, and resources to close.
- **T_margin:** buffer for slow metrics/APIs, GC pauses, and retries.

A conservative design constraint:

```text
T_routing + max(T_request, T_worker) + T_shutdown + T_margin
    < T_hook_available
```

This assumes HTTP and workers drain **in parallel** after intake stops. If drained sequentially, sum their durations instead of taking `max`. If hook limits are insufficient, **do not stretch timeouts indefinitely**: make jobs checkpointable or isolate workers onto dedicated compute pools.

### 12.1. Timeout budget example

Suppose a **verified** lab environment grants a 180-second wait window. The team allocates:

| Phase | Illustrative budget |
| --- | ---: |
| Detect event, flip readiness, and deregister | 20 seconds |
| Wait for requests and short jobs | 90 seconds |
| Shut down application/systemd | 40 seconds |
| Buffer for API/metric/jitter | 30 seconds |
| **Total** | **180 seconds** |

These are **illustrative design numbers**, not Alibaba Cloud defaults or guaranteed limits. If the real hook only grants 120 seconds without extension, a 180-second plan is **invalid**. Base budgets on p95/p99 measurements plus margin, never on developer-laptop averages.

### 12.2. Never wait indefinitely

Suppose a job hangs waiting on an unresponsive external API:

- Waiting forever for `inFlight == 0` stalls or times out Auto Scaling.
- Force-killing immediately risks losing partial work or causing duplicate redeliveries.
- The fix is enforcing **deadlines**, network/DB timeouts, cooperative cancellation, checkpoints, and bounded retries.

### 12.3. Clocks and deadlines

Compute remaining time from authoritative orchestrator deadlines. For internal timeouts, use monotonic clocks rather than relying purely on wall clocks vulnerable to NTP jumps. For database-stored leases, use one consistent time source per design rather than comparing skewed host clocks.

## 13. Reviewable drain coordinator workflow

Below is **architectural pseudocode**, not a literal Alibaba Cloud API:

```text
onScaleInEvent(event):
    validate event origin, instance_id, scaling_group_id, lifecycle_token
    if already completed(event.token):
        return

    persist state = DRAIN_REQUESTED, deadline

    stopNewRouting(instance_id)       # ALB/server group if not auto-handled
    markAppNotReady(instance_id)      # internal authenticated drain signal
    pauseConsumers(instance_id)       # stop claiming new tasks

    wait until routing stopped or safe timeout
    while time_left > shutdown_reserve:
        if http_inflight == 0 and jobs_inflight == 0:
            break
        renewLifecycleWaitIfSupported()
        poll metrics/state with bounded retry

    checkpointOrReleaseUnfinishedJobs()
    stopAppGracefully(instance_id)
    verify drain result and log any incomplete jobs

    completeLifecycleAction(event.token)  # using proper product API/role
    persist state = COMPLETED
```

**Important warning:** adapt this pseudocode to actual lifecycle ordering. For example, an Auto Scaling group may manage ALB backends automatically; the coordinator must not manually deregister in conflict with service behavior. A local `COMPLETED` state does not confirm the ECS terminated cleanly; continue tracking lifecycle events/instance states.

### 13.1. Securing orchestration endpoints

If exposing an internal API like `POST /internal/drain`:

- Allow access only from management networks and authenticated/authorized principals.
- Bind instance ID or session token as an idempotency key; never let arbitrary clients drain instances.
- Never pass private keys/AccessKeys in query strings or logs.
- Use least-privilege IAM/RAM roles for Auto Scaling/ALB calls; separate metric-reading permissions if appropriate.
- Emit audit logs recording who initiated drain, timestamp, status, and reason.
- Enforce timeouts, request tracing, and alerts if the endpoint stops responding.

Trusting an unverified HTTP header like `X-Internal-Request: true` without verifying network/identity leaves the endpoint open to spoofing.

## 14. Scale-in for HTTP apps vs. workers

### 14.1. Stateless API groups

Design conducive to scale-in:

- Multiple ECS/SAE instances behind ALB.
- Shared session/token storage or revocable stateless tokens.
- Short requests; backends support graceful stop.
- Database connection pools close cleanly on shutdown.
- Mutating requests include idempotency keys.
- Verified ALB health/readiness and connection draining.

Avoid storing sessions or partial uploads on a single instance's local disk where clients cannot resume on another instance.

### 14.2. Queue worker groups

Design conducive to scale-in:

- Durable queue broker holding messages.
- Consumers pause new job intake when draining.
- Jobs split into small units, checkpointed to RDS/OSS.
- Ack/offset commit occurs after durable business execution.
- Idempotent message redelivery handling.
- Bounded lease/visibility timeouts so jobs never hang forever.
- Scaling policies driven by backlog, message age, and processing duration rather than CPU alone.

Do not force APIs and workers into one Auto Scaling group if unnecessary. When APIs scale by request rate and workers scale by queue depth, separating groups lets each tune its own capacity signals and drain windows.

### 14.3. Long-running task groups

If jobs routinely exceed lifecycle windows:

- Make jobs **checkpointable** or split into batches.
- Move to worker architectures with task leases and durable storage.
- Evaluate compute/batch platforms with native task distribution, lifecycles, and retries; never assume undocumented capabilities.
- Use controlled instance protection for special jobs without treating it as a state storage layer.

## 15. Different compute models, different scale-in conditions

The Alibaba Cloud module spans multiple compute choices. The principle—**stop assigning new work, finish or hand off existing work, then release compute**—applies broadly, though signals and timing vary.

| Platform | Orchestrator | What to verify during scale-in |
| --- | --- | --- |
| **ECS + Auto Scaling (ESS)** | Scaling group, lifecycle hook/instance management | Scale-in hooks, ALB backends, systemd/SIGTERM, deadlines |
| **SAE (Serverless App Engine)** | Platform application instance management | Rolling updates, stop grace, traffic routing, and supported readiness |
| **ACK (Kubernetes)** | Deployment/HPA/Cluster Autoscaler or related controllers | Pod readiness, `terminationGracePeriodSeconds`, `preStop`, PodDisruptionBudget, node drain |
| **Function Compute (FC)** | Serverless invocation platform | Request duration, timeouts, retries, event delivery; do not assume ECS-like hooks |
| **Dedicated container/worker** | Application queue/controller | Retries, checkpoints, leases, and durable state |
| **ECS Spot/Preemptible** (when used) | Policy-based resource reclamation | Interruption notices if supported, short deadlines, tolerance for sudden reclaim |

### 15.1. ACK with Kubernetes example

A Spring Boot Pod can configure readiness probes and grace periods:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: app
          image: registry.example.com/order-service:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
```

Illustrative manifest only. `preStop: sleep 10` adds a brief propagation buffer for endpoint updates, **not a substitute for stopping intake/checkpointing**, and `preStop` time counts toward Pod grace period. Use it only after measuring endpoint propagation with clear intent; long jobs still need worker-level draining. Kubernetes node scale-in also depends on PDBs, evictions, and Cluster Autoscaler behavior; never assume this YAML guarantees zero-loss Pod moves.

### 15.2. Function Compute and serverless

In Function Compute, instance lifecycles and invocation timeouts are platform-managed per service model. Focus on **idempotent** handlers, durable RDS/OSS writes, and retry/event delivery handling. Do not port ECS `CompleteLifecycleAction` code to FC. If work exceeds invocation limits, split tasks or use supported queues/workflows.

## 16. Scale-in policy, cooldown, and preventing capacity oscillation

Safe scale-in is not just clean shutdown; it is **deciding to shrink at the right time**.

Factors:

- **Minimum capacity:** preserve enough instances for baseline traffic and HA.
- **Scale-in threshold/window:** shrink only when metrics stay genuinely low long enough.
- **Cooldown/stabilization:** avoid bouncing between scale-out and scale-in on fluctuating QPS/CPU.
- **Backlog and job age:** workers may show low CPU while queues hold aging jobs; never scale in on CPU alone.
- **Scheduled workloads:** avoid removing workers right before scheduled batch jobs start.
- **Step size:** remove instances gradually to monitor error rates and latency rather than dropping many targets at once.
- **Zone distribution:** avoid losing zone redundancy or concentrating survivors in one Zone.
- **Instance protection and warm-up:** configure protections/limits per features and cost impact.

### 16.1. Metric selection scenario

Suppose three API instances show 10% CPU each, yet **workers** co-located on those machines still hold 200 two-minute jobs. A CPU-only scaling policy will scale in prematurely. Separate metrics by service or drive worker scaling from **queue backlog + age of oldest message + in-flight jobs**.

For periodic tasks, adjust desired capacity/schedules to known demand while still draining cleanly on scale-down. Never set min capacity to 0 if business flows require an always-running consumer without a wake-up trigger.

## 17. Metrics, logs, and alerts to observe

A drain solution requires evidence across three layers.

### 17.1. Infrastructure and routing layer

- ECS instance counts by scaling group state.
- Healthy backend target count in ALB/server group.
- `502`, `503`, `504`, and connection reset counts/rates.
- p95/p99 latency during scale-in.
- Lifecycle hook duration; hook timeout/failure counts.
- Detach/deregister/terminate events and timestamps.
- CPU/RAM/network on surviving instances post-shrink.

### 17.2. Java application layer

- `http_server_requests_active` or equivalent HTTP stack metric.
- `jobs_inflight`, `consumer_paused`, `drain_state`, and `drain_duration_seconds`.
- HikariCP active/idle/pending connections and pool close duration.
- JVM heap, GC pauses, active threads, graceful shutdown duration.
- Failed requests or transactions around SIGTERM.
- Tasks incomplete at drain deadline.

Exact metric names depend on Spring Boot/Micrometer, Actuator, broker SDKs, and custom instrumentation. Never assume a metric exists by default without enabling instrumentation and verifying ingestion.

### 17.3. Business reliability layer

- Duplicate orders or idempotency conflicts.
- Queue redelivery/retry/dead-letter counts.
- Oldest message age and backlog.
- Jobs with expired leases or reassignments.
- Incomplete OSS objects/unfinished multipart uploads.
- Invoices missing RDS/OSS links.
- SLO latency, availability, and business completion rates.

**Note:** a slight rise in queue redeliveries during scale-in can be expected when unfinished jobs return to the queue, whereas **data loss or duplicate side effects** signals a bug requiring investigation.

### 17.4. Alibaba Cloud observability sources

Combine **CloudMonitor**, **Simple Log Service (SLS)**, ALB/Auto Scaling logs, and **ActionTrail** per service capabilities to capture metrics, traces, and admin actions. Each drain event log should record `instance_id`, `scaling_group_id`, safely handled `trace_id` or `lifecycle_token`, `deadline`, before/after in-flight counts, and checkpoint/ack outcomes.

Never log bearer tokens, credentials, sensitive order contents, or full message payloads solely to debug shutdowns.

## 18. Hands-on lab: scaling in a Spring Boot ECS instance

**Objective:** prove that **started requests finish**, **new requests avoid draining instances**, and **unfinished jobs retry safely**. Use VPC, ECS, ALB, and Auto Scaling in an approved lab environment; set budgets/alerts as resources incur fees.

### 18.1. Environment

- A scaling group with at least two Spring Boot instances per lab capacity.
- ALB/server group health check targeting the readiness/health endpoint.
- `GET /demo/slow?seconds=20` returning after ~20 seconds with zero side effects.
- `POST /demo/orders` using an idempotency key and writing a record to lab RDS (or a durable test DB).
- A worker handling mock messages, exposing `jobs_inflight` and intentionally running 60 seconds.
- Lifecycle hook or drain controller configured appropriately for the product/Region.
- Logs/metrics identifying which instance ID served each response.

**Never perform intentional scale-in tests in production**, and never use real customer data or credentials. If the lab environment lacks lifecycle hooks or ALB draining support, document the limitation and test an alternative rather than pretending the feature ran.

### 18.2. HTTP drain test steps

1. Enable Spring Boot graceful shutdown and readiness endpoint.
2. Record healthy ALB targets, current instances, and relevant timeouts.
3. Fire multiple `GET /demo/slow` requests, tracking which instance received each.
4. Trigger removing one instance via admin-approved methods or simulate the lifecycle controller event in lab.
5. Once selected, verify the instance flips readiness/drain and ALB stops sending new requests.
6. Measure completed vs. error/reset in-flight requests.
7. Verify remaining instances continue serving normally.
8. Correlate timestamps for deregister, SIGTERM, cloud-init/systemd logs (if applicable), and ECS termination.
9. Ramp load back up and verify scale-out recovers without losing readiness/ALB health.
10. Record the timeline to tune drain windows/timeouts.

A request counts as "completed" only when **the client receives the valid response**, not merely because server logs show a database commit.

### 18.3. Long-job test

1. Submit a message with a fixed `job_id` whose processing exceeds the drain window.
2. Initiate scale-in on the instance executing it.
3. Confirm the consumer stops pulling new messages.
4. Persist checkpoint/lease when time runs short; never ack the unfinished message.
5. Let the surviving instance resume from checkpoint/lease.
6. Verify final outcome produced **exactly one business side effect** per idempotency key.
7. Inspect retry/dead-letter metrics, queue status, and RDS/OSS history.

### 18.4. Acceptance matrix

| Test | Expected result |
| --- | --- |
| Slow HTTP GET arriving before drain | Completes if within window/service capability |
| New HTTP request after routing stops | Never routed to draining instance |
| POST committed then response lost | Client retry does not create duplicate order |
| Worker processing message | Stops intake, completes or checkpoints/requeues |
| Redelivered message | Idempotent, zero duplicate effects |
| Scheduler on departing instance | No duplicate jobs; re-acquisition works |
| Lifecycle deadline reached | Clear fallback policy, never hangs forever |
| Coordinator gets duplicate notification | Handled idempotently |
| Coordinator loses connectivity | No lost jobs thanks to durable leases/queues |
| Normal SIGTERM | Spring Boot finishes graceful shutdown on time |
| SIGKILL/crash/OOM | Work recovers despite missing graceful stop |
| Sufficient remaining ALB targets | Availability meets SLO post-scale-in |
| Observability and cost | Timeline, metrics, error counts, duration, and resource cleanup verified |

### 18.5. Controlled failure injection

Run in lab only:

- Shorten the drain window below request duration to observe client timeouts/resets.
- Configure a queue consumer to auto-ack pre-processing and observe why crashes lose jobs.
- Disable idempotency on dummy data and simulate POST retries to observe duplicates.
- Feed duplicate lifecycle events to the controller and verify unrelated instances are not drained.
- Simulate network partition or kill a worker; verify lease expiration and handoff.
- Omit hook completion in lab, observe actual timeout/default action, and record product behavior.

Every experiment requires rollback and cleanup. Never destroy real data to prove resilience.

## 19. Production playbook before enabling scale-in

**Before activating capacity-reduction policies:**

- [ ] Application classifies short/long requests and jobs along with retry rules.
- [ ] ALB health checks, target deregistration, and drain behavior are verified.
- [ ] Spring Boot enables graceful shutdown and separates readiness from liveness.
- [ ] HTTP mutations enforce idempotency keys or equivalent duplicate guards.
- [ ] Workers support intake pausing and accurate in-flight metrics.
- [ ] Message acks/offset commits occur after durable processing; auto-ack is reviewed.
- [ ] Long jobs have tested checkpoint/lease/fencing or recovery mechanisms.
- [ ] RDS transactions and OSS/external API side effects share consistent retry strategies.
- [ ] Hook deadlines, ALB drains, Spring timeouts, and systemd/container grace periods align.
- [ ] Controllers use least-privilege RAM roles, authentication, and idempotency.
- [ ] Minimum capacity, cooldown/stabilization, and per-step removal caps are configured.
- [ ] Tested both normal scale-in **and** hard failures (SIGKILL/crash) in staging.
- [ ] Dashboards/alerts cover 5xx, queue backlog, drain timeouts, duplicates, and costs.
- [ ] Runbooks and on-call owners exist if scale-in fails or raises errors.

**During a critical scale-in:** monitor per-instance outcomes; if error rates, latency, or queue age spike past thresholds, pause scale-in, restore capacity per runbook, and investigate root causes. Avoid knee-jerk scaling oscillations while draining.

## 20. Review questions and design exercises

1. Why can an instance with low CPU still be **unsafe** to scale in?
2. How do scale-in policies, lifecycle hooks, ALB deregistration, and graceful shutdown solve different responsibilities?
3. Why does readiness=false not mean all in-flight HTTP requests have finished?
4. Should health/liveness failures be used as a drain signal? What is the impact of auto-restart?
5. Why does `server.shutdown=graceful` not guarantee a RocketMQ consumer acked properly?
6. If a message commits to RDS but the worker dies before ack, what can happen?
7. Where do idempotency keys and unique constraints prevent duplicate effects? What still needs handling in OSS?
8. Once a lease expires, can the old worker still write results? What does a fencing token solve?
9. Why should a 40-minute job not rely on a 2-minute lifecycle hook?
10. What conflicts must be avoided when tuning `terminationGracePeriodSeconds`, `preStop`, graceful shutdown, and load balancer routing in ACK?
11. If users hold multi-hour WebSocket sessions, what should you do instead of waiting for sockets to close naturally?
12. Which metrics prove scale-in both saves compute and preserves SLOs and data?
13. Why does separating API scaling groups from worker scaling groups usually allow more accurate metrics/drain windows?
14. What differentiates normal scale-in from sudden instance loss, and what proves true fault tolerance?
15. Why can reducing desired count without verifying remaining ALB targets per Zone create HA risks?

**Capstone exercise:** design `order-service` on Alibaba Cloud with two ECS Auto Scaling groups: an API group behind ALB and a worker group consuming PDF-creation events from RocketMQ; state stored in RDS, files in OSS. Specify scaling signals and minimum capacity per group, drain sequence, timeout budget, idempotency scheme, checkpoints/leases, logs/metrics, and rollback plan. For each group, describe both normal scale-in and unannounced instance death.

**Passing criteria:** learners demonstrate that the system **stops assigning new work**, **completes or recovers in-flight work**, **prevents duplicate business side effects**, and **preserves SLOs** after shrinking compute, backed by evidence on deadlines, costs, and rollback paths.

## 21. Documentation to consult in practice

Look up exact products, Regions, runtimes, and versions in use:

- **Alibaba Cloud Auto Scaling (ESS):** scaling groups, scale-in rules/policies, lifecycle hooks, waiting/complete actions, timeouts, and instance protection.
- **Alibaba Cloud ALB / Server Load Balancer:** server groups, health checks, target deregistration, connection draining, and session limits.
- **Alibaba Cloud ECS / systemd:** signal delivery, instance termination, RAM roles, and image/user-data preparation.
- **Alibaba Cloud Message Queue for Apache RocketMQ:** consumer SDKs, ack/retry, consumer rebalancing, invisibility/timeouts, and message ordering per service tier.
- **Alibaba Cloud RDS / OSS:** transactions, unique constraints, object versioning, multipart uploads, and lifecycle cleanup.
- **Alibaba Cloud SAE / ACK / Function Compute:** stop durations, readiness, preStop, termination grace, invocation timeouts, and runtime retries.
- **Spring Boot / Spring Framework / Micrometer:** graceful shutdown, lifecycle phases, ApplicationAvailability, Actuator probes, and metrics.
- **CloudMonitor / SLS / ActionTrail:** observing scale-in events, request errors, backlogs, costs, and admin changes.

**Core principle:** Safe scale-in does not mean "turning ECS off slowly." It means **the remaining fleet keeps serving accurately, unfinished work is never lost, and every business side effect is recorded validly once**, even when shutdown fails to follow the happy path.
