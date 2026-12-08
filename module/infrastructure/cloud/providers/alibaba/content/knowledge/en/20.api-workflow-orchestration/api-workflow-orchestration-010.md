# Choosing Synchronous Calls, Message Queues, and Workflows on Alibaba Cloud

## 1. Problem Statement: Three Ways to Structure an Order Request

An e-commerce platform written in Spring Boot on Alibaba Cloud receives a `POST /orders` request. Completing an order may require checking inventory, confirming payment, booking a shipment, sending an email, and updating analytics reports. Some steps must return immediately before the buyer leaves the checkout page; others can run seconds or minutes later; still others last hours while waiting on partners or approvals.

Three architectural models are commonly weighed:

1. **Synchronous call:** service A calls service B directly over HTTP/gRPC and **waits for a response** before proceeding.
2. **Message queue / event-driven:** the producer sends a message to a broker; consumers process it **asynchronously**, typically with independent retries and backlogs.
3. **Workflow orchestration:** an orchestrator **maintains execution state**, invokes multiple tasks sequentially, branches, waits, retries, and runs compensating actions when needed.

These three models are **not mutually exclusive**: an API can perform synchronous validation, write RDS + outbox within one transaction, publish events through ApsaraMQ for RocketMQ, and launch a CloudFlow workflow for multi-step orchestration. Making the right choice means designing **wait boundaries, state ownership, delivery guarantees, and recovery**—not simply swapping `RestTemplate` for `send()`.

In the **API and Workflow Orchestration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson uses Cloud-native API Gateway/API Gateway, ALB, ECS/ACK, Function Compute (FC), ApsaraMQ for RocketMQ, Simple Message Queue (SMQ/MNS), EventBridge, CloudFlow (Serverless Workflow), RDS/PolarDB, RAM, and CloudMonitor as examples. The focus is making architectural decisions that are **safe, scalable, observable, and cost-controlled**, rather than building just a quick demo snippet.

### 1.1. Learning Outcomes

After completing this lesson, learners will be able to:

1. Distinguish **synchronous request-response**, **asynchronous messaging**, and **stateful workflow orchestration** in terms of durability, coupling, latency, and failure semantics.
2. Build a decision matrix using **user-perceived latency, task duration, dependency count, coordination needs, RPO/RTO, and throughput**.
3. Apply timeout budgets, cancellation, deadline propagation, retries with backoff, circuit breakers, bulkheads, and idempotency to synchronous calls.
4. Design **`HTTP 202 Accepted` + operation/status endpoints** for long-running work instead of holding HTTP requests open for minutes.
5. Choose **RocketMQ, SMQ, or EventBridge** for commands/events, worker queues, and fan-out; understand consumer groups, FIFO, retries, and DLQs.
6. Use **transactional outbox/inbox** to prevent dropped events at the DB–broker boundary and eliminate duplicate side effects.
7. Explain the role of **CloudFlow state machines**, FDL, Task/Choice/Parallel/Map/Wait, Retry/Catch, and callback integrations.
8. Design **Sagas** with compensation and identify irreversible steps such as captured payments or already-sent emails.
9. Combine APIs, queues, and workflows into an end-to-end system with tracing, metrics, security, billing, and runbooks.
10. Complete a lab with fault injection: payment timeouts, worker crashes, poison messages, workflow failures, and safe replays.

**Thesis:** *Sync optimizes for immediate decisions; queues optimize for load decoupling and task dispatch; workflows optimize for multi-step processes that must remember where they are and what to do upon failure.* None of these models produces exactly-once business effects automatically.

## 2. Foundational Concepts: Who Waits, Where State Lives, and How Failures Appear

| Dimension | Synchronous Call | Message Queue | Stateful Workflow |
| --- | --- | --- | --- |
| Who drives flow? | Caller calls callee and waits | Producer publishes; consumers pull/receive from broker | Orchestrator directs next step |
| Common protocols | HTTP/HTTPS, gRPC | RocketMQ, SMQ, Kafka, AMQP | CloudFlow FDL, service APIs, callbacks |
| What does caller get? | Outcome or timeout/error within the request | Broker acceptance/queued receipt, **not the business result** | Execution ID/status; flow waits asynchronously, not the HTTP caller |
| State between steps | Caller stack or application DB | Broker offset/ACK, app DB, and inbox/outbox | State machine execution history + business DB |
| Offline/restart handling | Caller typically retries or sends a new request | Broker holds backlog up to retention; consumers resume | Workflow tracking/checkpoints per mode |
| Runtime coupling | High; slow callee degrades caller | Lower temporally; still carries contract coupling | Moderate; orchestrator knows task names and branches |
| Multi-step branching | Embedded in service code | Distributed choreography across events | Choice, Parallel, Map, Wait, Retry/Catch |
| Hardest failures | Timeouts, partial results, cascading failures | Duplicates, backlogs, poison messages, expiry | Partial completion, compensation, stale callbacks |
| Observability | Request traces, p95/p99 | Topic/group lag, DLQ depth, end-to-end event age | Execution/state metrics, task history, business progress |
| Not guaranteed | Caller timeout never proves callee did not commit | Broker ACK never proves consumer finished work | Flow `Succeeded` never proves external side effects are sound |

### 2.1. A Synchronous Call Can Still Trigger Asynchronous Work

`POST /jobs` can **synchronously** authenticate, insert a job into RDS, and return `202` in 50 ms while executing the actual job **asynchronously** in the background. Conversely, a CloudFlow `Task` calling HTTP with `RequestComplete` **waits synchronously between states**, even though the workflow owns a long-lived execution ID. Do not classify patterns solely by HTTP transport or Function Compute usage.

### 2.2. Events, Commands, and Workflow Tasks Differ

- **Event:** something that happened, e.g., `OrderPaid`; multiple domains may subscribe independently with no single assigned handler.
- **Command:** an instruction to perform an action, e.g., `ReserveInventory`; has a clear business owner/output and must report success or failure.
- **Workflow Task:** a step inside a process, e.g., `ReserveInventory` then `CapturePayment`; the orchestrator governs ordering, state, and compensation.

An `OrderPaid` event **must not** trigger five groups to charge payment separately; a `CapturePayment` command **should not** fan out to five payment workers in five different consumer groups.

### 2.3. One Request Can Have Multiple Definitions of "Success"

```text
HTTP 200: API completed the action defined by the endpoint.
HTTP 202: Request was accepted for later processing; not yet finished.
Broker SendReceipt: Broker accepted the message per contract.
Consumer ACK: Consumer acknowledged processing per protocol.
CloudFlow Succeeded: Flow reached a terminal success state.
Business Completed: RDS/PolarDB/payment ledger/warehouse reconciled accurately.
```

**Never substitute transport-layer status codes for business correctness.** In payments, a proxy's `200 OK` might merely mean gateway `ACCEPTED`, not settled funds; systems require explicit state contracts.

## 3. Selection Matrix by Business Need

| Requirement | Preference | Rationale | What Must Be Added |
| --- | --- | --- | --- |
| Read live price/stock to display in 100–300 ms | **Sync** | User needs instant feedback; read-only | Cache, timeout, fallback, and consistency guard |
| Check authorization and validate input | **Sync** | Must block invalid requests before acceptance | RBAC, rate limits, validation |
| Send email after order creation | **Queue** | Never prolong checkout due to slow SMTP | Retry, DLQ, idempotency |
| Resize OSS file taking 1–5 minutes | **Queue + 202** | Long job, scaled workers, single output | Status endpoint, OSS claim-check, visibility/retry |
| Fan-out `OrderPaid` to analytics, notifications, loyalty | **Topic + consumer groups** | Each domain consumes independently | Event contract, per-group lag, replay |
| Reserve inventory → payment → shipment with rollback | **Workflow / Saga** | Dependent multi-step flow tracking progress | Compensation and stateful execution |
| Wait 2 days for manager approval | **Workflow callback** | Cannot hold HTTP connections or consumer threads for 2 days | Tokens, timeouts, auth, stale-callback guards |
| Run 1,000 tasks across an array of files in controlled parallel | **Workflow Map or queue workers** | Needs controlled fan-out and completion aggregation | Concurrency cap, rate limits, cost tracking |
| Push RDS changes to T+1 analytics | **Queue/CDC + DataWorks/MaxCompute** | Throughput, backfills, batch scheduling | Durable source, watermarks, data quality |
| Connect services via event filtering without stateful processes | **EventBridge** | Pattern routing, not a Saga engine | Target retries/DLQs, quotas |
| Checkout needs immediate payment confirmation while email runs async | **Hybrid** | Critical path sync; non-critical async | DB outbox, post-commit notification event |
| Short multi-step logic taking milliseconds without checkpoints | **Sync inside one service** | Minimal moving parts and latency overhead | Avoid over-engineering with a state machine |

### 3.1. Five Questions Before Picking Services

1. **What must the user truly know before the request returns?** Merely `accepted`, or `paid`/`reserved`/`shipped`?
2. **Can the work outlast HTTP/gateway deadlines?** If yes, design an async contract.
3. **If the caller or consumer crashes mid-way, who remembers the step and resumes?** Without an owner, build a DB job ledger or workflow.
4. **Do multiple parties care about an event, or is there an ordered process?** Fan-out favors pub/sub; branched flows with compensation favor orchestration.
5. **On retry, what might happen twice?** Double charges, double stock deductions, duplicate emails, or doubled reports require idempotency/compensation.

### 3.2. Practical Decision Tree

```mermaid
flowchart TD
    S["New capability"] --> NEED{"Does client need immediate outcome?"}
    NEED -->|Yes| FAST{"Can it finish safely inside request deadline?"}
    FAST -->|Yes| SYNC["Sync HTTP/gRPC + timeout/circuit breaker"]
    FAST -->|No| API["202 + operation status / callback"]
    NEED -->|No| MULTI{"Multi-step chain, waits, branches, or compensation?"}
    API --> MULTI
    MULTI -->|Yes| FLOW["CloudFlow stateful workflow / Saga"]
    MULTI -->|No| FAN{"Multiple consumer domains need independent events?"}
    FAN -->|Yes| EVENT["RocketMQ topic + groups / EventBridge routing"]
    FAN -->|No| Q["SMQ queue / RocketMQ worker group"]
    FLOW --> TASKS["Tasks can invoke FC, HTTP, or queue + callback"]
```

This tree is an architectural guide, not dogma. **Workflows can execute sync calls and enqueue messages**, and **queue consumers can trigger workflows**. Avoid putting trivial arithmetic or simple queries into workflows when transition and operational overhead outweigh benefits.

## 4. Synchronous Calls: When to Use and How to Design

Typical path:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway / ALB
    participant O as Orders API (ACK/ECS)
    participant I as Inventory API
    participant D as RDS/PolarDB
    C->>G: POST /orders/preview
    G->>O: Forward request
    O->>I: GET stock + deadline
    I->>D: Read stock
    D-->>I: available
    I-->>O: 200 + snapshot
    O-->>G: 200 preview result
    G-->>C: 200
```

**Fits well:** validation, read models, lightweight quotes, immediate authorization checks, or local single-DB/service transactions. Chaining five synchronous dependencies increases total latency and failure probability; constrain fan-out and propagation strictly.

### 4.1. End-to-End Deadlines Over Raw HTTP Client Timeouts

Suppose a product requires **API p99 under 800 ms**. Illustrative budget breakdown:

```text
End-to-end budget:                 800 ms
API Gateway, TLS, routing:        100 ms
Orders app validation/business:   100 ms
Inventory RPC + network:         200 ms
RDS read/write:                  200 ms
Serialization, margin:           200 ms
Total:                            800 ms
```

Figures are **illustrative**, not Alibaba Cloud latencies—measure real services. If Inventory RPC timeout is 1s while the API deadline is 800 ms, the caller times out before the RPC even cancels. Propagate an **absolute deadline** across hops by subtracting elapsed time before downstream calls rather than configuring 30-second timeouts everywhere.

### 4.2. Mandatory Fault Policies

- **Timeouts:** enforce explicit connect and read/response timeouts; never hang indefinitely.
- **Retries:** auto-retry strictly idempotent or keyed operations with bounded attempts, exponential backoff, and jitter.
- **Circuit breakers:** trip circuits when callees fail repeatedly to stop synchronous cascades.
- **Bulkheads:** isolate connection and thread pools across inventory, payment, and analytics so one fault cannot starve all threads.
- **Rate limiting:** enforce API Gateway/ALB and service quotas by caller/tenant and backend capacity.
- **Fallbacks:** return cached/degraded values only where staleness is safe—**never** auto-approve payments or stock commitments from stale caches.
- **Tracing:** enforce one cross-service contract for `traceId`, `requestId`, and `idempotencyKey`.

### 4.3. Dangerous Retries After Caller Timeouts

```text
Orders -> Payment.capture(idempotencyKey=order-1001)
Payment service COMMITS capture, but the HTTP response drops.
Orders times out and retries capture...
```

Retrying without a **provider idempotency key** risks double capture. With a stable key, the payment service returns the prior result or lets you query transaction status to confirm the outcome. An HTTP timeout means **unknown outcome**, never guaranteed failure.

### 4.4. Cloud-Native API Gateway and ALB Are Not Workflow Engines

Per Cloud-native API Gateway docs (**23/06/2026**), each route sets a **timeout policy** returning **`HTTP 504 Gateway Timeout`** when exceeded; **Traditional API Gateway** also sets connect/write/read timeouts. **Never crank gateway timeouts up to minutes or hours to handle long jobs**: it ties up connections, ruins scalability, and cannot recover state if clients or gateways disconnect.

Configuring independent retries at both gateway and client can multiply requests (`3 × 3 = 9`) onto a mutating endpoint. Review total retry budgets, idempotency keys, and per-hop retry ownership.

## 5. Asynchronous APIs: HTTP 202 + Operation Resources Over Held Connections

When processing outlasts safe request deadlines, HTTP APIs should return a **receipt/resource ID** for status tracking:

```http
POST /v1/jobs
Idempotency-Key: user-123-job-456
Content-Type: application/json

{"jobType":"resize-image","objectKey":"uploads/demo/original.jpg"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-9ce4
Retry-After: 3
Content-Type: application/json

{"operationId":"op-9ce4","status":"ACCEPTED"}
```

Clients can then poll:

```http
GET /v1/operations/op-9ce4
```

```json
{
  "operationId": "op-9ce4",
  "status": "RUNNING",
  "createdAt": "2026-11-29T02:00:00Z",
  "updatedAt": "2026-11-29T02:00:03Z",
  "progress": 40,
  "resultUrl": null,
  "errorCode": null
}
```

States should progress **`ACCEPTED → RUNNING → SUCCEEDED/FAILED/CANCELLED`** backed by a source of truth (RDS job ledger or workflow execution). Only return **202 after durable persistence or confirmed broker acceptance**; returning 202 backed only by in-memory state loses work if the Pod crashes.

### 5.1. Commonly Missed API Details

| Concern | Recommendation |
| --- | --- |
| `POST` idempotency | Use `Idempotency-Key` + DB unique index; reject matching keys with altered payloads (`409`) |
| Saturated queue/resources | Return `429` or `503` with retry hints instead of accepting unboundedly |
| Per-user status access | Verify ownership/tenant so callers cannot enumerate others' operation IDs |
| Aggressive polling | Set polling intervals, `Retry-After`, or webhooks where suitable |
| Stale status | Expose `updatedAt`, `lastProgressAt`, and SLA expectations |
| Large results | Store artifacts in OSS and issue scoped signed links instead of bloating JSON |
| Cancellation | `POST /operations/{id}/cancel` is a **conditional cancel request**, not proof downstream work stopped |
| Operation retention | Retain status history longer than client polling and reconciliation windows |
| Returning results | Expose result links on `SUCCEEDED`; return stable error codes and retriability flags on `FAILED` |

### 5.2. Two Patterns for Implementing 202

```text
Option A — Queue-backed:
POST -> RDS jobs + outbox (one DB transaction) -> HTTP 202
  -> Outbox Dispatcher -> RocketMQ/SMQ -> Worker -> RDS job state -> GET

Option B — Workflow-backed:
POST -> validate authorization/idempotency
  -> durable request ledger / CloudFlow StartExecution
  -> return operationId (mapping to ExecutionName) + HTTP 202
  -> CloudFlow tasks and callbacks -> RDS read model -> GET
```

Option B must close the gap between **RDS commit** and **`StartExecution`** (or mapping update) using durable dispatching, deterministic execution names, and reconciliation. `StartExecution` confirms only **that an execution started or already existed with that name**, not that the workflow succeeded.

### 5.3. Why HTTP 202 Never Guarantees Completion

HTTP 202 confirms only durable intake. If queue messages expire, payment fails inside the workflow, or inputs fail deeper validation, the terminal status can still be `FAILED`. Define **timeouts/SLAs**, completion notifications, and owner runbooks—never equate 202 with guaranteed success.

## 6. Message Queues: Decoupling Load and Producer–Consumer Timing

```mermaid
flowchart LR
    O["Orders service"] -->|"Publish OrderPaid"| T["RocketMQ topic orders_events_v1"]
    T --> C1["cg_email group"]
    T --> C2["cg_loyalty group"]
    T --> C3["cg_analytics group"]
    C1 --> EMAIL["Email provider"]
    C2 --> POINTS["RDS loyalty ledger"]
    C3 --> DW["OSS / MaxCompute"]
```

Once accepted by the broker, a message waits until consumers are available within **retention and resource quotas**. Slow email servers cannot stall checkout; analytics maintains its own consumer group reading at its own pace. Brokers act as a **buffer and delivery layer**, never replacing authoritative order/payment ledgers in RDS.

### 6.1. Choosing Alibaba Cloud Messaging Services

| Service | Primary Role | Delivery / Ordering | Notes |
| --- | --- | --- | --- |
| **ApsaraMQ for RocketMQ 5.x** | Microservice events/commands, consumer groups, FIFO, delay, transactional messages | `NORMAL`/`FIFO`/`DELAY`/`TRANSACTION` topics | Topic must match message type; verify group retry/DLQ, retention, SDK mode |
| **Simple Message Queue (SMQ, formerly MNS)** | Simple work queues for competing workers; topic→queue/HTTP fan-out | Visibility timeout + `DeleteMessage`; FIFO where supported | SMQ queues are not Kafka log offsets |
| **ApsaraMQ for Kafka** | Event logs/streaming and multi-consumer offset replay | In-partition ordering; group committed offsets | Size partitions, retention, and handle rebalances |
| **EventBridge** | Event bus/rule filtering/routing to targets like FC, RocketMQ, SMQ/HTTP | Target-stage delivery retries/DLQs | Routing **does not** manage stateful Sagas |
| **CloudFlow** | Orchestrates Task/Choice/Wait/Parallel/callbacks | Execution and state transitions | Not a broker log with consumer groups |

If you only need a queue to resize images and delete finished tasks, **SMQ queue** may suffice. To broadcast `OrderPaid` across multiple independent domains with per-aggregate FIFO, consider **RocketMQ**. For long-retention log streaming and offset replays, consider **Kafka**. To pattern-route cloud/custom events without stateful orchestration, consider **EventBridge**. To track multi-service workflow steps, pick **CloudFlow** or a dedicated orchestrator.

### 6.2. Topics and Queues Mean Different Things Across Products

- RocketMQ topics hold internal message queues: consumers in the **same group** share load, while multiple groups consume independently.
- SMQ queues expose `ReceiveMessage`, `ReceiptHandle`, and `DeleteMessage`; fan-out uses **SMQ topics + subscriptions to multiple queues**.
- Kafka topics span **partitions**; each consumer group tracks per-partition offsets, capping group parallelism at partition count.
- EventBridge rules filter patterns toward targets; buses lack Kafka-style group offsets.

**Never cram unrelated business consumers into one RocketMQ group.** Sharing one group across email, inventory, and analytics splits messages among them instead of delivering every event to each service. Assign each consumer domain its own group.

### 6.3. What Queues Solve vs. What They Do Not

**Solves:** burst buffering, temporal decoupling, consumer scaling, delivery retries, DLQ capture, event fan-out. **Does not solve automatically:** orchestrating 10-step business ordering, tracking compensated steps, waiting days for human approval, recovering expired messages, guaranteeing exactly-once business side effects, or enforcing business invariants.

### 6.4. Replacing a 10-Hop Synchronous Chain

```text
Synchronous chain:
    API -> Orders -> Inventory -> Payment -> Invoice -> Email -> Analytics
    all segments share one caller deadline

Hybrid:
    API -> Orders DB transaction -> immediate response
       -> outbox event -> topic
          -> email group
          -> analytics group
          -> inventory group (only if business permits eventual consistency)
```

**Warning:** if checkout requires verified stock holds and captured payment before confirming, you cannot push them to fire-and-forget queues and return `ORDER_CONFIRMED`. Return `PENDING` or orchestrate explicitly until preconditions finish.

## 7. Messaging Reliability: Outbox, Inbox, Retries, and DLQs

### 7.1. The Dual-Write Gap

Deceptively fragile code:

```text
BEGIN DB
  UPDATE orders SET status='PAID'
COMMIT DB
publish OrderPaid to RocketMQ
```

Crashing after DB commit before publishing leaves an order `PAID` with no event. Publishing before DB commit leaks events if the DB rolls back. Java `@Transactional` alone creates no cross-boundary transaction between MySQL/RDS and a broker.

### 7.2. Transactional Outbox

```mermaid
flowchart LR
    API["Orders API"] --> TX["RDS single transaction"]
    TX --> O["orders updated"]
    TX --> OB["outbox row saved"]
    OB --> RELAY["Dispatcher / CDC"]
    RELAY --> MQ["ApsaraMQ RocketMQ/SMQ"]
    MQ --> WORK["Worker"]
    WORK --> INBOX["Unique inbox + business transaction"]
```

In **one single database transaction**, update the order and insert an **outbox row**. A dispatcher publishes strictly after commit, retrying if the broker fails. If it crashes **after broker ACK but before marking `SENT`**, retries may publish duplicates—so **consumers must deduplicate** via a stable application `eventId`.

```sql
-- Illustrative MySQL schema; execute in lab RDS/PolarDB only.
CREATE TABLE outbox_events (
  event_id VARCHAR(80) NOT NULL PRIMARY KEY,
  aggregate_id VARCHAR(80) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  event_type VARCHAR(60) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  publish_status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  created_at DATETIME(6) NOT NULL,
  published_at DATETIME(6) NULL,
  KEY idx_publish_status_created (publish_status, created_at)
) ENGINE=InnoDB;

CREATE TABLE processed_events (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(80) NOT NULL,
  result_status VARCHAR(32) NOT NULL,
  processed_at DATETIME(6) NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
```

Do not treat `outbox_events` as an infinite queue: add retention cleanup, retry bounds, concurrent dispatcher locks, poison quarantine, and reconciliation. With CDC outboxes, manage schemas, offsets, and replication lag. **Never mark an outbox row `SENT` before confirmed broker acceptance.**

### 7.3. Durable Inbox and Post-Commit ACK

```text
Consumer receives eventId=evt-order-1001-v3
   -> Validate schema and payload
   -> DB BEGIN
       INSERT processed_events(group,eventId,...) with UNIQUE PK
       UPDATE business ledger exactly once
      DB COMMIT
   -> ACK broker

On redelivery:
   -> UNIQUE conflict / already processed
   -> never credit points or deduct stock a second time
   -> ACK with verified outcome
```

**Never run `SELECT EXISTS` followed by `UPDATE` outside a transaction**: two workers can both read false and both mutate state. Rely on unique keys inside transactions or conditional updates. For external email/payment calls outside DB transactions, pair inboxes with **provider idempotency keys** or reconciliation.

### 7.4. Retries Do Not Equal Exactly-Once

| Scenario | Handling |
| --- | --- |
| Broker unreachable over network | Dispatcher retries using the exact same `eventId`, never minting a new one |
| Broker accepted, producer timed out | Ambiguous publish; safe to retry while consumers deduplicate |
| Worker committed DB, ACK lost | Broker redelivers; inbox suppresses duplicate mutations |
| Worker payment API call timed out | Query by idempotency key / reconcile prior to retrying |
| Invalid schema / permanent fault | Route to quarantine/DLQ, alert, and stop endless retries |
| DB temporarily unavailable | Bounded retry with backoff/jitter and capped concurrency |
| Broker retention expired before recovery | Backfill from outbox/event journal/OSS—never reset offsets expecting deleted bytes |

Per RocketMQ 5.x docs, `NORMAL` messages cycle `Ready → Inflight → Acked → Deleted` upon retention expiry, while retries cycle `WaitingRetry → DLQ/Discard` per policy. **ACKed messages do not vanish instantly, yet retention stays finite**—never assume infinite replayability.

### 7.5. Dead-Letter Queues and Operational Ownership

DLQs collect messages exhausting retries. Enable retention policies, configure valid DLQ destinations, assign permissions, set alerts, and designate owners. **Never** auto-redrive a DLQ endlessly back into the primary topic: persistent schema faults create costly loops. Redrives require rate caps, canaries, ledger checks, and human approval audits.

## 8. Message Groups, Ordering, and Backpressure

### 8.1. Enforcing Ordering at the Right Boundary

RocketMQ 5.x offers **`NORMAL`**, **`FIFO`**, **`DELAY`**, and **`TRANSACTION`** message types matching topic types. `FIFO` preserves delivery order per **`MessageGroup`**. For order lifecycles:

```text
MessageGroup="order:1001": Created -> Paid -> Shipped
MessageGroup="order:1002": Created -> Cancelled

Correct: each order keeps its own independent sequence.
Wrong: MessageGroup="all-orders" serializes every order in one queue.
```

If producers emit events for the same order **out of business order**, FIFO cannot fix it; combine `aggregateVersion`, state transitions, and authoritative sources. **FIFO does not guarantee exactly-once consumer processing**, as failures still trigger redeliveries.

### 8.2. Real Throughput Limits

```text
Actual useful throughput <= min(
  producer and broker quotas,
  queue/partition/message-group parallelism,
  consumer CPU/memory/inflight,
  downstream database/payment-provider limit
)
```

Scaling ACK workers from 5 to 50 Pods helps nothing if RDS caps at 500 writes/s or all traffic shares one FIFO group. Pair lag-based HPA autoscaling and max replica caps with **downstream backpressure** to keep from overwhelming databases.

### 8.3. Backlog Drain Estimates

Example:

```text
Producer rate          = 1,200 messages/s
Current consumer rate  =   900 messages/s
Net backlog growth     =   300 messages/s
After 30 minutes       =   540,000 messages accumulated

After scale, consumer  = 1,800 messages/s
Net drain rate         =   600 messages/s
Estimated drain time   =   900 seconds = 15 minutes
```

This assumes **steady rates**, ignoring poison retries, hot groups, cooldowns, network limits, and disk saturation. If retention is shorter than repair + drain time, mitigate expiry early using outbox archives or allowed retention adjustments before messages vanish.

### 8.4. When Queues Actually Complicate Systems

If UX requires synchronous live stock validation before quoting prices, adding a broker forces **eventual consistency**, extra read models, larger failure surfaces, and delayed feedback. Turning one tiny fast HTTP lookup into topics, consumer groups, and DLQs is pure over-engineering. Always weigh **operational overhead**, not just decoupling aesthetics.

## 9. Workflow Orchestration: Why Message Chains Fall Short

Consider `ReserveInventory → AuthorizePayment → ArrangeShipment → NotifyUser`. If each service merely consumes and emits the next event, tracking "what step are we on," "what must refund," and "which orders await warehouse callbacks" fragments across codebases, forcing engineers to stitch traces across topics just to diagnose one order.

**CloudFlow** offers serverless state machines to **orchestrate distributed tasks** across Function Compute, Alibaba Cloud APIs, HTTP endpoints, and VMs/containers (via supported integrations), owning step ordering, transitions, checkpoints, and Retry/Catch rules. Use workflows when processes clearly require **long-running state, branching, waits, or compensation**.

### 9.1. What an Orchestrator Knows vs. Does Not Know

**Knows:** which Task ran, what output returned, which next state to invoke, retry counts, state payloads, and execution state per FDL definition. **Does not know automatically:** whether funds settled at a bank, whether inventory deducted twice, whether an HTTP timeout actually committed downstream, or what business compensation restores invariants. Those belong to **Task implementations and business ledgers**.

### 9.2. Flow States in CloudFlow

| State | Role | Example |
| --- | --- | --- |
| **Task** | Calls FC, HTTP, or Alibaba Cloud APIs | Reserve inventory, issue invoice |
| **Pass** | Transforms/forwards input; placeholders | Normalize metadata / test scaffolding |
| **Choice** | Branches conditionally | Route `amount > 5,000,000` to manual review |
| **Parallel** | Runs independent branches concurrently | Generate invoice while updating analytics |
| **Map** | Iterates a task over a collection | Resize 200 image objects |
| **Wait** | Pauses for supported intervals | Wait briefly before re-checking status |
| **Succeed** | Ends branch/flow successfully | Completed |
| **Fail** | Terminates with error code | Validation rejected |

FDL states have unique names linking via `Next` or terminating via `End: true` (never both). **Pass creates zero external business side effects**; database mutations belong inside Tasks invoking authorized services.

### 9.3. Standard vs. Express Differences

Per 2026 CloudFlow docs, **Standard mode** persists detailed per-step state suited for complex/long-running jobs, whereas **Express mode** targets simpler low-latency/high-throughput APIs without storing Standard's full step-state ledger. Feature support differs by mode: `StartExecution` OpenAPI docs dated **26/10/2026** listed **Standard execution mode** only at that time. Verify exact region, edition, and API support before building.

### 9.4. CloudFlow vs. an RDS State Machine

For a fast 2-step routine lacking long retries or waits, Spring Boot + an RDS state table can be simpler. Once workflows hit 10 steps with approvals, timers, branches, callbacks, and audit trails, CloudFlow avoids maintaining custom schedulers and checkpoint engines—though it still demands **versioning, IAM, cost controls, idempotency, and business state guards**.

## 10. Orchestration Is Not a Global Transaction: Introducing Sagas

Because each microservice owns distinct databases or external APIs, no native ACID transaction spans Orders DB, Inventory DB, Payment gateways, and Shipping APIs. **Saga** decomposes a flow into local transactions `T1, T2, ...` paired with compensating actions `C1, C2, ...` upon failure.

```mermaid
flowchart TD
    START["Create order PENDING"] --> RES["T1: Reserve stock"]
    RES --> AUTH["T2: Authorize payment"]
    AUTH --> SHIP["T3: Book shipment"]
    SHIP --> DONE["Mark order CONFIRMED"]
    RES -->|Failure| REJ["Order REJECTED"]
    AUTH -->|Failure| RELEASE["C1: Release stock"]
    RELEASE --> REJ
    SHIP -->|Failure| VOID["C2: Void payment authorization"]
    VOID --> RELEASE
```

### 10.1. Compensation Is a New Business Transaction, Not a Global MySQL Rollback

`ReserveStock` can be compensated via `ReleaseReservation` while unfulfilled. `AuthorizePayment` can be compensated via `VoidAuthorization` prior to capture; post-capture requires `Refund` with external latency and fees. Sent emails cannot be "unsent"—send a correction email instead.

| Step | Local Commit | Suitable Compensation | Constraint |
| --- | --- | --- | --- |
| Reserve inventory | Reservation ID & TTL | Release reservation | Never release post-fulfillment without checking state |
| Authorize payment | Authorization ID | Void authorization | Query status before voiding after timeouts |
| Capture payment | Capture ID | Refund / adjustment | Not an instant free rollback; incurs fees |
| Book shipment | Shipment booking ID | Cancel booking | May be uncancellable after pickup |
| Send email | Provider send receipt | Correction email | Cannot retract delivered emails |
| Update analytics | Projection/version | Rebuild/overwrite derived state | Never tamper with payment ledgers casually |

### 10.2. Rules for Sound Sagas

1. **Make every local step idempotent** via `orderId/stepName/attempt` keys, returning prior committed outputs on repeat calls.
2. **Make compensations idempotent** with `REQUESTED/RUNNING/SUCCEEDED/FAILED` tracking and clear owners if stuck.
3. **Only compensate steps that actually committed**; reconcile ambiguous outcomes first.
4. **Retry transient faults** within deadlines; never loop infinitely on business rejections.
5. **Never parallelize causally dependent mutations**; restrict `Parallel` to genuinely independent work.
6. **Expose `CONFIRMED`** only once every precondition settles; otherwise expose `PENDING` or `MANUAL_REVIEW`.

### 10.3. Order State Contract

```text
PENDING
  -> INVENTORY_RESERVED
  -> PAYMENT_AUTHORIZED
  -> SHIPPING_BOOKED
  -> CONFIRMED

Failure:
  -> COMPENSATING
  -> CANCELLED / REJECTED

Exceptions:
  -> MANUAL_REVIEW (when payment outcome is ambiguous or compensation fails)
```

Never let CloudFlow update tables solely off workflow step names. Protect state transitions inside RDS/PolarDB via **conditional updates and unique keys**, e.g., `UPDATE orders SET status='CONFIRMED' WHERE order_id=? AND status='SHIPPING_BOOKED'`, logging all transaction IDs and provider references.

## 11. CloudFlow: Designing State Machines with Flow Definition Language (FDL)

**CloudFlow** uses **Flow Definition Language** to declare state machines. Current 2026 docs specify `Type: StateMachine`, `SpecVersion: v1`, `Name`, `StartAt`, and `States`. FDL is an orchestration DSL, **not Kubernetes YAML or an event payload**.

### 11.1. Simple Flow: Correct Choice and Wait Syntax

```yaml
# Illustrative FDL for CloudFlow Studio / Standard lab.
# Example input: {"requiresReview": true}
Type: StateMachine
Name: OrderDecisionDemo
SpecVersion: v1
StartAt: Decision
States:
  - Type: Choice
    Name: Decision
    Branches:
      - Condition: $Input.requiresReview == true
        Next: ReviewDelay
    Default: Approved

  - Type: Wait
    Name: ReviewDelay
    Seconds: 3
    Next: MarkReviewRequested

  - Type: Pass
    Name: MarkReviewRequested
    OutputConstructor:
      status: REVIEW_REQUESTED
    End: true

  - Type: Pass
    Name: Approved
    OutputConstructor:
      status: APPROVED
    End: true
```

This demonstrates **branching**, a **3-second pause**, and **termination**; it **does not ask a real human reviewer**. Multi-day human approvals require `TaskMode: WaitForCustomCallback` with authenticated task tokens (Section 12), never `Wait 3 seconds`.

### 11.2. Task Invoking Function Compute with Retry and Catch

```yaml
# Illustrative FDL; substitute real ARNs, function code, and permissions.
Type: StateMachine
Name: InventoryTaskDemo
SpecVersion: v1
StartAt: ReserveInventory
States:
  - Type: Task
    Name: ReserveInventory
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/reserve-inventory/LATEST
      invocationType: Sync
      body:
        orderId: "lab-order-1001"
        requestId: "lab-reserve-1001"
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.InternalServerError
        Description: retry temporary FC errors
        MaxAttempts: 3
        IntervalSeconds: 2
        BackoffRate: 2.0
        MaxBackoffSeconds: 20
    Catch:
      - Errors:
          - FnF.ALL
        Description: route persistent failures
        OutputConstructor:
          status: RESERVATION_FAILED
        Next: ReservationFailed
    Next: ReservationSucceeded

  - Type: Pass
    Name: ReservationSucceeded
    OutputConstructor:
      status: RESERVED
    End: true

  - Type: Pass
    Name: ReservationFailed
    End: true
```

**This FDL template requires a real FC setup** rather than implying pre-verified execution. `Retry` handles transient FC errors; `Catch` runs **after** retries exhaust and transitions elsewhere. `ReservationFailed` uses `Pass` here solely to **demonstrate branching**, not to indicate an engine failure or automated compensation. Production workflows need explicit `Fail` states, status ledgers, or compensating steps.

### 11.3. Align Retry/Catch Rules with Real Error Types

Per CloudFlow **Error handling 11/03/2026**:

- `Retry` defines `Errors`, `Description`, `MaxAttempts`, `IntervalSeconds`, plus optional `BackoffRate` and `MaxBackoffSeconds`.
- `Catch` defines `Errors`, `Description`, `Next`, and optional `OutputConstructor`.
- States allow multiple rules; the **first matching rule** wins, so list specific errors ahead of `FnF.ALL`.
- `Retry`/`Catch` apply to `Task`, `Parallel`, and `Map` per spec.
- `FnF.TaskTimeout` differs from flow-wide `FnF.Timeout`; never let a wildcard retry business faults like `PaymentRejected`.

**Do not retry every error identically.** `InvalidCard` and `OUT_OF_STOCK` are business rejections requiring transitions or compensation rather than 100 blind retries.

### 11.4. Important Wait State Limits

Per **CloudFlow Wait 11/03/2026**, `Seconds`-based waits cap at **1–300 seconds (Standard)** and **1–20 seconds (Express)** per state. Never set **`Seconds: 172800` to wait 2 days for approval**. Long approvals require **Task callbacks + task tokens** or scheduled jobs backed by DB status tables. Verify limits per mode and integration.

### 11.5. `ExecutionName` and Idempotency on `StartExecution`

CloudFlow **StartExecution OpenAPI updated 26/10/2026** requires unique execution names per flow: calling with an active running name returns the active execution, whereas calling with a finished execution's name returns `ExecutionAlreadyExists`. Derive a **canonical execution name from `operationId`** to deduplicate launches, while **never treating execution names as your sole business transaction lock**.

```text
operationId:  op-order-1001-20261129
FlowName:     OrderSagaLab
ExecutionName: op-order-1001-20261129
Input:       {"orderId":"1001","operationId":"op-order-1001-20261129"}
```

If `StartExecution` times out, **call `DescribeExecution` before inventing a new ID**; if `ExecutionAlreadyExists` fires on a finished run, inspect its result/ledger rather than renaming and re-charging payment. Pair start deduplication with step-level idempotency.

## 12. CloudFlow `TaskMode`: Sync, System Callback, and Custom Callback

CloudFlow documents three **service integration modes** (**11/03/2026**), though **not every service/API supports all three**.

| `TaskMode` | How State Completes | Best For | Risks to Guard |
| --- | --- | --- | --- |
| **RequestComplete** | Workflow awaits immediate API response | Short FC/HTTP tasks | Timeouts, ambiguous side effects, retries |
| **WaitForSystemCallback** | Launches async job; integrated service signals finish | Supported Alibaba async services | Underlying job may keep running after flow stop |
| **WaitForCustomCallback** | Holds task token until caller invokes `ReportTaskSucceeded`/`ReportTaskFailed` | Human approvals, external workers, long tasks | Token security, duplicate/late callbacks, expiry |

### 12.1. HTTP Integration Does Not Replace a Job Queue

CloudFlow HTTP task example:

```yaml
Type: StateMachine
Name: HttpWorkflowDemo
SpecVersion: v1
StartAt: CallService
States:
  - Type: Task
    Name: CallService
    Action: HTTP:Request
    TaskMode: RequestComplete
    Parameters:
      url: https://api.example.invalid/lab/validate
      method: Get
    End: true
```

This placeholder URL **is not runnable as-is**. Reaching VPC services requires proper network integrations (never assume CloudFlow reaches private Pod IPs directly). If the endpoint immediately returns `202`, `RequestComplete` stops waiting at that HTTP response rather than awaiting background completion—use callback modes or supported integrations instead.

### 12.2. Custom Callbacks with Task Tokens

```mermaid
sequenceDiagram
    participant F as CloudFlow
    participant Q as SMQ/RocketMQ
    participant W as External worker
    participant DB as Orders DB
    F->>Q: Publish task + one-time callback token
    Note over F: WaitForCustomCallback
    Q-->>W: Deliver task message
    W->>DB: Idempotent business transaction
    DB-->>W: Committed
    W->>F: ReportTaskSucceeded(token,result)
    F-->>F: Advance to next state
```

Illustrative FDL using an **intermediary FC function** to forward the task token cleanly to external workers:

```yaml
Type: StateMachine
Name: CallbackDemo
SpecVersion: v1
StartAt: DispatchTask
States:
  - Type: Task
    Name: DispatchTask
    Action: FC:InvokeFunction
    TaskMode: WaitForCustomCallback
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/dispatch-task/LATEST
      invocationType: Async
      body:
        operationId.$: $Input.operationId
        taskToken.$: $Context.Current.TaskToken
    End: true
```

`dispatch-task` must publish securely and ensure callbacks fire strictly **after** workers commit business effects. **A task token is a state-changing credential**—never log raw tokens, expose them on public buses, or embed them in URLs unprotected. Handle **duplicate callbacks**, late callbacks after timeouts/cancels, and retries if the callback API times out.

### 12.3. Does Stopping a Workflow Cancel External Jobs?

Never assume so. Per **Service integration modes**, stopping a `WaitForSystemCallback` flow triggers only **best-effort cancellation**, leaving underlying jobs running if permissions fail or services lag. Likewise, stopping a flow mid-`WaitForCustomCallback` never rolls back an ACK worker's already-committed DB write.

**Design in:** `cancelRequested` flags, `cancellationToken`/`fencingVersion`, step idempotency, final reconciliation, and policy-driven external cleanup. Flipping workflow state to `STOPPED` never equals `payment refunded`.

## 13. Orchestration vs. Choreography: Where Should Decisions Live?

### 13.1. Event Choreography

```mermaid
flowchart LR
    O["Orders emits OrderCreated"] --> T["RocketMQ topic"]
    T --> INV["Inventory consumes -> emits StockReserved"]
    INV --> T2["New domain event"]
    T2 --> PAY["Payment consumes -> emits PaymentAuthorized"]
    PAY --> T3["New domain event"]
    T3 --> SHIP["Shipping consumes"]
```

Each service listens and emits downstream events without a central controller. **Strengths:** loose coupling, team autonomy, trivial addition of passive listeners like analytics. **Risks:** fragmented process state, obscure global status, scattered compensations, and complex topic/version meshes under branching and retries.

### 13.2. Orchestrator-Led Flows

```mermaid
flowchart TD
    F["CloudFlow OrderSaga execution"] --> I["ReserveInventory Task"]
    I --> P["AuthorizePayment Task"]
    P --> S["BookShipment Task"]
    S --> D["OrderConfirmed"]
    P -->|"Failure"| CI["ReleaseInventory compensation"]
    S -->|"Failure"| CP["Void/Refund Payment compensation"]
    CP --> CI
```

The orchestrator owns **state transitions**, progress visibility, and error routing while services execute clean command contracts. **Strengths:** strong control and recovery for long transactions. **Risks:** domain coupling inside workflow definitions requiring strict versioning, SLOs, IAM scoping, and API compatibility tests.

### 13.3. Combining Both Cleanly

You rarely pick exclusively one. A balanced Orders architecture uses:

- **CloudFlow** for **critical** OrderSaga steps (reserve, authorize, ship, compensate).
- Once `OrderConfirmed` commits in RDS, **outbox + RocketMQ topic** fans out `OrderConfirmed` to email, loyalty, and analytics.
- **EventBridge** routes OSS/FC infrastructure events without gating order confirmation.

Email delays never block orders, while payment authorization never hides inside an untraceable event chain.

### 13.4. When Pure Choreography Suffices

When consumers are genuinely independent, no multi-step transaction spans them, and listener failure cannot invalidate origin state, pure pub/sub works cleanly. For example, `CatalogPriceUpdated` feeding search indexing and cache invalidation fits independent group retries far better than paying CloudFlow transition fees for trivial fan-out.

## 14. Hybrid Reference Architecture: API, Outbox, Queue, and CloudFlow

```mermaid
flowchart TB
    USER["Web/mobile client"] --> APIG["Cloud-native API Gateway / ALB"]
    APIG --> ORD["Orders Spring Boot on ACK"]
    ORD --> DB[("RDS/PolarDB: orders + operations + outbox")]
    ORD -->|"StartExecution via durable dispatcher"| FLOW["CloudFlow: OrderSaga"]
    FLOW --> RES["FC/HTTP: ReserveStock"]
    FLOW --> PAY["FC/HTTP: AuthorizePayment"]
    FLOW --> SHIP["FC/Queue callback: BookShipment"]
    RES --> INVDB[("Inventory DB")]
    PAY --> GATE["Payment provider"]
    SHIP --> SHIPAPI["Shipment provider"]
    FLOW -->|"Completion callback/read model update"| DB
    DB --> RELAY["Outbox dispatcher"]
    RELAY --> MQ["ApsaraMQ RocketMQ topic"]
    MQ --> EMAIL["cg_email worker"]
    MQ --> LOYAL["cg_loyalty worker"]
    MQ --> ANA["cg_analytics worker"]
    USER -->|"GET /operations/{id}"| APIG
```

### 14.1. Transaction Boundaries

**Boundary A — HTTP request:** authenticate, validate, create `PENDING` order, and write operation/outbox or dispatch intent in RDS. Fail cleanly if DB write fails; never return a fake `202`.

**Boundary B — Workflow start:** invoke `StartExecution` with a deterministic `ExecutionName`; on timeout, query execution state and reconcile with the DB operation ledger. Workflow names never replace RDS unique keys.

**Boundary C — Business Task:** every FC/HTTP/ACK worker enforces a unique `stepExecutionId`/business key, commits authoritative state, and only then acknowledges/callbacks.

**Boundary D — Domain event publish:** post-order completion writes an outbox row and emits to topics where each consumer group manages its own inbox, retries, lag, and DLQ.

**Boundary E — Client read model:** `GET /operations/{id}` reads authoritative business ledgers rather than trusting a Pass terminal state if payment DB commits failed.

### 14.2. Bounded Eventual Consistency

Clients may see `PENDING` for 5–30s before `CONFIRMED` or `REJECTED`. Protect late callbacks arriving after deadlines using `aggregateVersion`/conditional updates so orders never flip `CANCELLED → CONFIRMED`. Where read-your-writes consistency matters immediately after payment, query authoritative payment ledgers or mapped states while respecting network/timeout limits.

### 14.3. Keeping CloudFlow Scope Tight

- Never store **full card numbers, secrets, or sensitive PII** in state payloads or execution histories.
- Pass `orderId`, `operationId`, `payloadObjectKey`, and slim metadata; let authorized services read private business data.
- Keep large objects in OSS referenced by pointer + version/checksum.
- Never turn CloudFlow into an event broadcaster for user notifications—fan out via topics instead.
- Never wrap simple one-step thumbnail workers in branched workflows when a direct queue worker handles them cleanly.

## 15. Standardizing an Operable API-to-Workflow Contract

```json
{
  "operationId": "op-order-1001-20261129",
  "operationType": "CREATE_ORDER",
  "schemaVersion": 1,
  "idempotencyKey": "checkout-1001-v1",
  "aggregateId": "1001",
  "requestedAt": "2026-11-29T02:00:00Z",
  "deadlineAt": "2026-11-29T02:10:00Z",
  "correlationId": "corr-1001",
  "payloadRef": "oss://private-bucket/lab/orders/1001.json"
}
```

This is an **application contract**, not a mandatory `StartExecution` schema. Validate ownership, tenant, payload sizes/types at ingress; the OSS URI above is a placeholder requiring real RAM/STS/time-bounded access policies rather than sticking long-lived signed URLs into execution history.

### 15.1. State Table for Frontends and Operators

| Status | What Users Understand | Condition |
| --- | --- | --- |
| `ACCEPTED` | Request durably persisted | RDS job ledger / dispatch record committed |
| `RUNNING` | Process underway | Valid execution mapping and active heartbeats/progress |
| `WAITING_APPROVAL` | Awaiting reviewer or external task | Active deadline, owner, and protected task token |
| `COMPENSATING` | Rolling back after failure | Tracks committed steps and ongoing compensations |
| `SUCCEEDED` | Business preconditions verified | Payment, stock, and shipping ledgers agree |
| `FAILED` | Unrecoverable failure | Clear `errorCode` and retriability flag |
| `CANCELLED` | Validly cancelled | Side effects compensated or flagged pending |
| `MANUAL_REVIEW` | Ambiguous outcome needing human review | Never auto-flagged success or refunded blindly |

**Never delete `COMPENSATING` history just because status reached `CANCELLED`.** Retain audit state transitions, actors, timestamps, and referenced payment/reservation IDs per retention rules.

### 15.2. Mapping Operations to Executions

```text
operations table:
  operation_id unique
  idempotency_key unique within (tenant, operation_type)
  request_hash
  business_aggregate_id
  flow_name
  execution_name
  status
  version
  created_at, updated_at, deadline_at

workflow_events / task_log:
  operation_id, step_name, attempt, outcome
  downstream_reference, error_code, committed_at
```

When a client retries `POST /orders` after a lost HTTP response, matching `(idempotency_key, request_hash)` must return the existing operation rather than spawning duplicates. If the same key arrives with a mutated payload, return `409 Conflict` instead of silently folding two distinct orders under one key.

## 16. Deep Dive Into Five Scenarios: Picking One Pattern or Combining Them

### 16.1. Inventory Lookup Before Displaying Price

**Prompt:** frontend needs `availableQuantity` and `sellablePrice` within a few hundred ms.

**Design:** call **sync HTTP/gRPC** to inventory/price read models over private networking with tight deadlines and short cache TTLs matching consistency rules. RDS/PolarDB read replicas or Redis speed reads, though final purchase confirmation must always check authoritative stock.

**Avoid:** publishing `CheckStock` to a queue and blocking an HTTP thread awaiting callbacks without compelling reason.

### 16.2. Resizing Product Images from OSS

**Prompt:** resizing takes 2s to 2 min and shouldn't block `POST /images`.

**Design:** API writes job + outbox, returns `202`, and SMQ/RocketMQ workers transform and upload back to OSS before updating RDS status. Pass `objectKey/versionId/checksum`, never raw bytes inside messages.

**Observe:** queue oldest age, worker pass/fail, DLQ depth, operation p95/p99, and OSS output existence. On crash between OSS write and ACK, retries must detect existing versioned outputs via idempotency keys instead of duplicating work.

### 16.3. Multi-Step Order Payment

**Prompt:** reserve stock, authorize/capture payment, book shipment—with timeouts and rollbacks.

**Design:** **CloudFlow Standard/Saga** orchestrates long steps via FC/HTTP or ACK callbacks; API returns `202 + operationId` when surpassing request deadlines, backed by authoritative payment/stock ledgers and idempotency keys.

**Avoid:** unowned `ReserveStockEvent → PaymentEvent → ShippingEvent` chains assuming eventual consistency fixes partial failures by magic.

### 16.4. Confirming an Order, Then Notifying Downstream

**Prompt:** order is `CONFIRMED` in RDS; email, SMS, loyalty, and analytics must not stall responses.

**Design:** RDS outbox emits `OrderConfirmed` onto a **RocketMQ `NORMAL` topic** with four isolated consumer groups. Email outages merely delay notifications rather than rolling back confirmed orders. If loyalty points are strictly mandatory pre-confirmation, keep them inside the critical Saga instead of hiding them in async pub/sub.

### 16.5. High-Value Refund Approval

**Prompt:** large refunds need dual sign-off over up to 2 days with full auditing and deadlines.

**Design:** **CloudFlow Standard + `WaitForCustomCallback`** (or a durable approval workflow). Approvals trigger `ReportTaskSucceeded` with scoped valid tokens; rejections/timeouts follow Catch/failure policies. Never use a 300s `Wait` loop for multi-day pauses. Track `approvalId`, deadlines, reviewer roles, signatures, one-time tokens, and audit records.

### 16.6. Final Pattern Comparison Matrix

| Problem | Sync | Queue | CloudFlow |
| --- | --- | --- | --- |
| Fast read / validation | <text>Should</text> | Little benefit | Overkill |
| Background single task | API intake / 202 | **Should** | Possible if multi-step |
| Independent pub/sub | API emits event | **Should** | No need to orchestrate every listener |
| Waiting for human approval | Never hold sockets | Queues may handle notifications | **Should** |
| Multi-step Saga with compensation | Tasks still need idempotency | Step delivery / callbacks | **Should** |
| High-volume streaming analytics | Query/API limits apply | Kafka/RocketMQ/event pipelines | Only for jobs needing coordination |
| 3-hour long-running export | `202` status endpoint | Worker queues / FC jobs | **Viable** when checkpoints/state help |

## 17. Timeouts, Retries, and Cancellation: Fault Budgets Across All Three Models

### 17.1. Layered Timeout Budgets

```text
Client navigation timeout
  >= gateway overall route deadline
  >= app request deadline
  >= internal RPC deadline

Workflow execution timeout
  >= sum/critical path of states + queue/callback waits + recovery margin

Queue visibility/invisible duration
  > expected worker processing time per attempt (or extend periodically)

External payment provider timeout
  bounds only an attempt, not its eventual business outcome
```

`>=` represents sensible nested hierarchy rather than forcing equal numbers. Prevent gateway `HTTP 504` responses while backends still execute and commit, lest unkeyed client retries duplicate orders.

### 17.2. Nested Retry Amplification

Suppose API Gateway retries 3 times, Orders API retries 3 times, CloudFlow Task retries 3 times, and RocketMQ workers retry 3 times. In the worst case, **attempts can multiply up to 81** if every tier retries the same side effect. Depending on boundary ownership, real multipliers vary—illustrating the **layered retry risk**.

**Fix:** assign **one retry owner per boundary**, propagate `idempotencyKey` end-to-end, bound total deadlines/attempts, inject jitter, and exclude non-retryable errors. Once the gateway returns `504` or `202`, stop clients from spawning duplicate executions.

### 17.3. Which Errors Should Retry?

| Code / Outcome | Policy |
| --- | --- |
| `HTTP 429` | Exponential backoff honoring `Retry-After` within attempt caps |
| `HTTP 502/503` transient | Retry only if operation is idempotent or keyed |
| `HTTP 504` payment capture | **Unknown outcome**: query/reconcile before any retry |
| `HTTP 400` schema fault | Permanent: reject/quarantine without retrying |
| `409 Conflict` stale order version | Business conflict: reload authoritative state and reconcile |
| `OUT_OF_STOCK` | Business rejection / compensation; never retry indefinitely |
| `FC.ResourceThrottled` | Bounded retries in CloudFlow; reduce concurrency |
| Callback after timeout/cancel | Reject or reconcile via execution+step version; never revive blindly |
| Queue message failure | Broker retry/DLQ—avoid simultaneously layering workflow retries |

### 17.4. Cancellation Is a Request, Not a Rollback

Cancelling an `operationId` mid-shipment hits three cases:

1. Shipment hasn't started → stop task best-effort.
2. Shipment booked without returning ACK → look up shipment ID and cancel conditionally.
3. Carrier already picked up → uncancellable; route to manual review or RMA returns.

Hence `CANCEL_REQUESTED` differs from `CANCELLED`. `StopExecution` never promises every HTTP/FC/ACK worker stopped or refunded; maintain **independent compensation and reconciliation**.

### 17.5. Ordered Stop vs. Compensation

```mermaid
sequenceDiagram
    participant U as User
    participant A as Orders API
    participant F as CloudFlow
    participant P as Payment provider
    participant D as RDS Ledger
    U->>A: Cancel operation
    A->>D: Mark CANCEL_REQUESTED with version check
    A->>F: Request stop or route to compensation
    F->>P: Query transaction outcome
    P-->>F: Already captured
    F->>P: Refund by idempotency key
    F->>D: Record refund reconciliation and final status
    D-->>A: CANCELLED or MANUAL_REVIEW
    A-->>U: Final state via GET operation
```

This diagram shows a **business recovery design**—CloudFlow does not magically call refund APIs inside `StopExecution`. If stopping cuts off compensation branches, operators must launch an audited recovery flow rather than pulling the plug before compensations run.

## 18. Data, Schemas, and Versioning Across APIs, Events, and Workflows

### 18.1. Three Contracts to Version Independently

| Contract | Examples | Versioning Risk |
| --- | --- | --- |
| **HTTP API** | `POST /orders`, `GET /operations/{id}` | Older clients send legacy fields or misread new statuses |
| **Message events** | `OrderConfirmed`, `schemaVersion=2` | Older consumers fail to parse v2 payloads |
| **Workflow FDL / inputs** | `OrderSaga-v3`, `reservationId`, `paymentRef` | Long-running v2 flows collide with newly deployed schemas |

Enforce **contract tests** across producers/consumers, API compatibility suites, and FDL migration rules. Never rename Topics or ConsumerGroups just to add an optional JSON field, as new group names change starting offsets.

### 18.2. Always Carry Correlation Metadata

```json
{
  "eventId": "evt-order-1001-confirmed-v3",
  "schemaVersion": 3,
  "eventType": "OrderConfirmed",
  "occurredAt": "2026-11-29T02:00:10Z",
  "aggregateId": "1001",
  "aggregateVersion": 8,
  "operationId": "op-order-1001-20261129",
  "workflowExecutionName": "op-order-1001-20261129",
  "correlationId": "corr-checkout-1001",
  "data": {"status":"CONFIRMED","currency":"VND","amount":"150000.00"}
}
```

This is an application event envelope, **not a broker-mandated schema**. `eventId` stays stable across publishes/replays (while broker `MessageId` changes on retries); `aggregateVersion` blocks out-of-order overwrites; represent monetary `amount` as decimal strings rather than IEEE floats.

### 18.3. CloudFlow Inputs/Outputs Are Not Secret Vaults

Execution histories retain state inputs, outputs, logs, and traces. Pass only opaque reference IDs—**never** AccessKeys, OAuth tokens, full customer PII, or bank/card credentials. Keep sensitive records inside private RDS/OSS fetched by least-privilege FC tasks.

### 18.4. Workflow Versions and In-Flight Executions

When deploying v3 while 1,000 v2 executions remain active, check exact CloudFlow qualifier/version/alias semantics rather than assuming behavior stays isolated automatically. Support **dual-read schema compatibility** and retain prior FC function aliases until in-flight executions finish.

### 18.5. State Ledger Data Model

```sql
-- Example MySQL DDL, lab-only; real production constraints require DBA review.
CREATE TABLE operations (
  operation_id VARCHAR(80) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(120) NOT NULL,
  request_sha256 CHAR(64) NOT NULL,
  business_id VARCHAR(80) NOT NULL,
  status VARCHAR(24) NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  execution_name VARCHAR(128) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uq_tenant_idempotency (tenant_id, idempotency_key)
) ENGINE=InnoDB;

-- Run inside transaction and verify affectedRows = 1:
UPDATE operations
SET status='RUNNING', version=version+1, updated_at=NOW(6)
WHERE operation_id='op-order-1001-20261129'
  AND status='ACCEPTED'
  AND version=1;
```

**Never** overwrite production `operations`/outbox/inbox tables with lab DDL; follow tested migrations and backups. Optimistic version guards catch race conditions cleanly, though they **never replace payment ledgers**.

## 19. Observability and SLOs: Three Layer Dashboards, One Business Trace

### 19.1. API Layer

| Metric | Meaning | When Anomalous |
| --- | --- | --- |
| HTTP p50/p95/p99 | User-experienced latency | Split gateway, app, and DB spans |
| 4xx/5xx/504 | Validation faults, server errors, timeouts | Check timeout budgets and dependencies |
| 429 throttling | Gateway backpressure | Adjust rate limits and capacity |
| Circuit breaker open rate | Systemic downstream failures | Inspect target health and fallbacks |
| Idempotency conflicts | Duplicate retries or altered payloads | Audit client retry loops and keys |
| Accepted vs. completed ops | Are 202s finishing cleanly downstream? | Watch incomplete job age |

### 19.2. Queue Layer

| Metric | Meaning | When Anomalous |
| --- | --- | --- |
| Producer send errors | Dispatcher publish failures | Check network, topics, auth, quotas |
| Outbox pending age | Rows committed but unpublished | Relay fault or capacity shortage |
| Topic publish TPS & size | Traffic bursts vs. broker limits | Inspect throttling and billable units |
| Consumer group lag count/age | Unprocessed backlog | Offline consumers, slow handlers, hot FIFO groups |
| Success vs. deduped counts | Are business effects committing once? | Check inbox/checkpoint logic |
| Retry/DLQ ingress | Transient/permanent failures | Triage schemas, IAM, downstream health |
| Retention headroom | Time left before broker deletes messages | Scale, fix bugs, or archive via outbox |

### 19.3. CloudFlow Layer

CloudFlow 2026 exposes **`ExecutionsStarted`, `ExecutionsSucceeded`, `ExecutionsFailed`, `ExecutionsTimedOut`, `StateTransitions`, and `ExecutionExecTimeMs`** in CloudMonitor. Inspect **execution history and state durations** to isolate stuck callbacks, FC errors, and retry loops driving up transition charges.

A flow remaining `Running` during a 24-hour human approval is healthy—pair monitoring with **business wait deadlines**. Conversely, a flow `Succeeded` via the demo `ReservationFailed` `Pass` terminal does not mean checkout succeeded: alert on **status ledgers and business gates**, not engine exit codes alone.

### 19.4. End-to-End Order Timeline

```text
clientRequestedAt
  -> apiAcceptedAt
  -> operationPersistedAt
  -> workflowStartedAt
  -> reserveStockCommittedAt
  -> paymentAuthorizedAt
  -> shippingBookedAt
  -> orderConfirmedAt
  -> domainEventBrokerAcceptedAt
  -> emailConsumedAt / analyticsAppliedAt
```

This yields distinct SLIs for **checkout decision latency**, **order confirmation SLA**, **outbox publish lag**, **notification freshness**, and **analytics freshness**. An API p99 of 100 ms means little if `OrderConfirmed` takes 20 minutes.

### 19.5. Safe Correlation and Tracing

Log `operationId`, redacted `orderId`, `workflowExecutionName`, `stepName`, `eventId`, group ID, broker message ID, retry attempt, error code, and downstream reference—never raw card or customer PII. Configure CloudMonitor, SLS/ARMS/OpenTelemetry while watching log retention fees.

## 20. Security: Identity, Network, and State-Mutation Controls

### 20.1. Permission Boundaries

| Principal | Allowed Actions | Prohibited |
| --- | --- | --- |
| Browser/mobile client | Call APIG/ALB public APIs with JWT/session | Holding RocketMQ secrets or calling CloudFlow admin APIs |
| Orders API RAM role | Create/query operations and start scoped flows | Creating/deleting arbitrary flows or reading payment secrets |
| CloudFlow execution role | Invoke exact needed FC/HTTP/cloud APIs | `AliyunFullAccess` or account-wide `oss:*` |
| Outbox dispatcher | Publish to approved topics | Reading all groups, resetting offsets, deleting topics |
| Inventory worker | Reserve/release stock under tight DB role | Account-wide RDS admin |
| Payment worker | Fetch provider secrets from Secrets Manager | Passing raw credentials inside workflow inputs/outputs |
| Email/Analytics groups | Subscribe strictly to allowed topics | Reading sensitive PII or raw payment data |
| SRE/on-call | Read metrics/history; execute approved retries/replays | Self-issuing unapproved refunds or resetting offsets to latest everywhere |

### 20.2. Network Paths

```text
Internet clients
  -> Cloud-native API Gateway / ALB with TLS & auth
  -> ACK/ECS services in VPC
  -> Private RDS/PolarDB and message broker endpoints
  -> CloudFlow/FC via supported service integrations and RAM roles
```

Never assume CloudFlow/FC can arbitrarily reach every VPC Pod IP without configuring **proper network integration**. Enforce TLS, least-privilege Security Groups, and tight allowlists—never expose MySQL 3306 or RocketMQ admin ports to `0.0.0.0/0` just to fix connectivity errors.

### 20.3. Callback Tokens Are State-Mutation Credentials

In `WaitForCustomCallback`, holding the token authorizes completing or failing a workflow step. Treat tokens as **short-lived secrets** bound to `operationId/executionId/stepName/attempt`, never accepting user-supplied tokens. Human approval APIs must verify identity, roles, permissions, signatures/nonces, and deadlines, invoking callbacks **strictly once after writing an audit row**.

### 20.4. Authenticate All Webhooks and Event Targets

Incoming HTTP webhooks from payment gateways, SMQ, or EventBridge require HMAC signature verification, timestamp/nonce anti-replay checks, HTTPS, deduplicated event IDs, and idempotent processing. Never trust public endpoints solely because a broker points to them.

### 20.5. Multi-Tenant Data Isolation

Topic names, consumer group names, or a `tenantId` inside JSON **do not create isolation automatically**. Validate tenant ownership when creating operations, inside workers loading by ID, and during `GET` polling. Dedicated topics/groups/brokers per high-sensitivity tenant require weighing quotas, cost, and ops effort.

## 21. Performance, Scale, and Per-Layer Limits

### 21.1. One Fast Layer Does Not Make Every Stage Fast

Suppose an API ingests 1,000 orders/s for 10 minutes:

```text
API accepted rate:         1000 operations/s
CloudFlow start capacity:  governed by actual quota/edition
Payment provider quota:     500 authorizations/s
Inventory DB capacity:      700 reservations/s
Notifications consume:     2000 events/s
```

The critical bottleneck is **payment at 500/s**, not email at 2,000/s. Launching 1,000 workflows/s unconstrained builds CloudFlow backlogs, causes provider 429 throttles, and multiplies retry transitions/costs. **Shape ingress** to sustainable critical-path capacity and SLOs rather than sizing everything to peak intake TPS.

### 21.2. Estimating Concurrency with Little's Law

In roughly steady state:

```text
Average concurrency ≈ arrival_rate × average_duration

Example: 100 orders/s × 8s active workflow duration ≈ 800 concurrent executions.
```

This estimates **open/active workflows**, not continuously running FC containers—workflows waiting hours on human callbacks consume active execution slots without burning compute the whole time. Check real **CloudFlow concurrency limits**, FC concurrent invocation quotas, and API rate caps directly.

### 21.3. Parallel and Map Constraints Beyond FDL

`Parallel` shortens critical paths when tasks are **genuinely independent**. `Map` accelerates fan-out across 1,000 images, yet calling OSS/RDS per item requires concurrency limits and rate controls to prevent 429/503 outages. Never run `Payment` and `ReserveInventory` in parallel just for speed if compensation dependencies demand order.

**Cap concurrency across multiple boundaries:** API Gateway throttles, queue worker HPA ceilings, FC reserved concurrency, CloudFlow Map integration caps (where supported), RDS connection pools, and payment provider limits. Never assume one generic `maxConcurrency` knob applies identically across every FDL state/SDK.

### 21.4. Buffering Limits and Backpressure

Queues absorb bursts only up to **backlog, retention, and storage limits**. When producers permanently outpace consumers, queues fill indefinitely while returning `202` makes **unbounded promises** to users. Enforce early admission rejection or throttling when lag, oldest-message age, or retention headroom breaches SLOs.

### 21.5. Balancing Synchronous Critical Paths vs. Workflows

| Operation | Typical Duration | Common Optimal Path |
| --- | --- | --- |
| JWT validation | Few ms | Gateway / app sync |
| Read product catalog | Tens of ms | Cache / DB read model sync |
| Reserve inventory TX | Tens to hundreds of ms | Sync Task / FC when required |
| Payment provider API | Timeout/unknown risk | Task with idempotency + reconciliation |
| External shipment booking | Seconds to minutes | Async Task / callback if slow |
| Generate PDF invoice | Seconds to minutes | Queue worker + OSS (or workflow step) |
| Send notification | Non-critical | Independent queue groups |
| Daily batch analytics | Minutes to hours | DataWorks / MaxCompute batch (optional high-level orchestration) |
| Human approval wait | Hours to days | Durable callback state—never open sockets |

## 22. FinOps: Costs Across Workflow Transitions, Queues, and Apps

### 22.1. Same Use Case, Distinct Cost Profiles

| Model | Direct Cost Drivers | Hidden Operational / Cloud Costs |
| --- | --- | --- |
| **Sync API** | APIG/ALB requests & traffic, ECS/ACK/FC compute, RDS | Held threads, timeout retries, cascading outages, peak over-provisioning |
| **Queue** | Broker instances, sends/receives, storage, retention | Consumer Pods, retries/DLQs, ops triage, cross-AZ network |
| **CloudFlow** | **Step transitions** across states, branches, loops, retries | FC invocations, HTTP/API calls, logs/metrics, callback workers |
| **Hybrid** | Sum of all active layers | Correlation infrastructure, staging parity, idempotency DBs, incident recovery |

CloudFlow docs (**15/06/2026**) detail **pay-as-you-go by step transitions**, referencing **5,000 free transitions/month/account** and **USD 0.25 per 10,000 transitions**; verify commercial pricing per region, account, and promotion rather than hardcoding doc estimates into production budgets. `Parallel` and `Map` charge per executed branch/iteration; `Choice` charges only the selected path.

### 22.2. Estimating Saga Transitions

Suppose each `OrderSaga` runs:

```text
ValidateOrder         Task
ReserveStock          Task
AuthorizePayment      Task
Choice (success path) Choice
BookShipment          Task
FinalizeOrder         Task
PublishEvent          Task
```

The happy path takes roughly **7 transitions** counting executed states simply. Retries and compensations raise totals, so monitor **CloudFlow `StateTransitions` metrics and official billing rules**. At 100,000 orders/day, 7 transitions/order yields **700,000 transitions/day** before retries (excluding FC/DB/brokers). Confirm pricing, modes, and quotas directly in the billing console.

### 22.3. Estimating Queue Fan-Out Volume

```text
10,000 OrderConfirmed events/min
× 3 independent consumer groups
= 30,000 logical group deliveries/min (if all subscribe to all events)
```

Actual billable units vary by payload size, message type, instance edition, retries, and broker tier—a 4 KiB event bills differently from a 128 KiB event. **Never apply one flat unit multiplier across RocketMQ, SMQ, and Kafka**, and factor EventBridge multi-target fan-out separately.

### 22.4. Curbing Retry Cost Amplification

If a flaky payment step triggers 3 CloudFlow retries and each FC call makes 3 HTTP retries, one order can hit **9 gateway requests** alongside multiplied CloudFlow transitions and FC invocations. Assign one **retry owner**, pass idempotency keys, bound backoff, and fix root errors rather than eating silent incident spend.

### 22.5. Full-System Cost Formula

```text
Monthly_total ≈
    Gateway/ALB requests + traffic/egress
  + ECS/ACK/FC compute/runtime
  + RDS/PolarDB DB CPU/IO/storage/logs
  + Broker message sends/receives/storage/retries/DLQ
  + CloudFlow executed step transitions
  + EventBridge rules/targets (if used)
  + OSS objects/requests/download
  + SLS/ARMS/CloudMonitor traces/log retention
  + backup/DR/cross-region/network
```

Price every component using the **Alibaba Cloud Pricing Calculator** and real resource invoices. **Smart FinOps never picks the cheapest per-request option** if it widens RPO, causes double payments, or leaves systems unrecoverable.

## 23. Troubleshooting: Did It Break in the API, Queue, or Workflow?

### 23.1. Diagnostic Tree

```mermaid
flowchart TD
    START["User reports incomplete order"] --> API{"What did HTTP request return?"}
    API -->|"504 / timeout"| TIME["Check backend transaction + idempotency ledger"]
    API -->|"202 Accepted"| LEDGER{"Operation ledger exists & status?"}
    LEDGER -->|"Missing"| BUG["202 sent before durable accept?"]
    LEDGER -->|"ACCEPTED"| DISPATCH["Outbox / workflow StartExecution status"]
    LEDGER -->|"RUNNING"| EXEC["CloudFlow execution history"]
    EXEC --> TASK{"Task stuck/failing?"}
    TASK -->|"Callback wait"| CALLBACK["Check token/worker/deadline"]
    TASK -->|"Payment unknown"| PAY["Query provider by idempotency key"]
    TASK -->|"Retry exhausted"| COMP["Catch/compensation/Manual Review"]
    DISPATCH --> MQ{"Queue lag/retry?"}
    MQ -->|"Lag increasing"| BACK["Scale/repair downstream, retention headroom"]
    MQ -->|"DLQ"| POISON["Fix poison, controlled re-drive"]
```

### 23.2. Common Incidents

| Symptom | Common Root Cause | Actions |
| --- | --- | --- |
| `HTTP 504` followed by two orders | Client retried after backend committed without idempotency | Query by key; enforce API unique constraints |
| `202` yet zero job records | API returned before durable DB/broker write | Fix commit-before-202 boundary; audit outbox |
| Order stuck `PENDING` | Dispatcher failed or workflow never launched | Check outbox pending age and `StartExecution`/`DescribeExecution` |
| Flow `Failed` from FC quota | Exceeded FC concurrency / throttling | Reduce fan-out/retries; request quota increase |
| Flow `Succeeded` yet order stays `PENDING` | Terminal `Pass` masked missing DB commit | Inspect ledgers; fix workflow success gates |
| Workflow stuck `Waiting` | Custom callback unsent or invalid | Check token lifecycle, worker logs, and deadlines |
| `StartExecution` throws `ExecutionAlreadyExists` | Duplicate execution name already finished | Inspect prior status; never rename to double-charge |
| Flow stopped while FC keeps running | Best-effort cancel left external job detached | Inspect external job state; cancel/compensate carefully |
| Email sent twice | Consumer ACK dropped without inbox/provider keys | Enforce durable dedup and provider keys |
| High notification lag | Slow workers, provider 429s, backlog buildup | Inspect group lag, backoff, and rate limits |
| Single FIFO order stuck | Poison message causing head-of-line blocking | Isolate `MessageGroup`, inspect DLQ, recover state |
| Empty DLQ despite exhausted retries | Retain policy disabled or misconfigured DLQ topic | Enable policy, trace errors, backfill from source |
| Stale callback flips `CANCELLED` to `CONFIRMED` | Missing version/fencing or expired-token check | Reject stale callbacks via conditional DB updates |
| Funds captured while inventory released | Ambiguous payment timeout skipped reconciliation | Reconcile authoritative payment ledger; escalate manual review |
| Cost spike after flow deploy | Retry loops, uncapped Map fan-out, high transitions | Check `StateTransitions`/FC/broker metrics; roll back |
| Gateway fails reaching private service | VPC/SG/CIDR/TLS/route misconfiguration | Fix private networking cleanly rather than opening `0.0.0.0/0` |

### 23.3. Runbook for Ambiguous Payment Outcomes

1. Capture `operationId`, `orderId`, `idempotencyKey`, provider capture/authorization references, UTC timestamps, and RDS status.
2. **Pause payment retries** until outcome clarity is restored.
3. Query the payment gateway via idempotency key/reference; cross-check signed webhooks and ledgers.
4. If authorized/captured, persist result and continue the Saga cleanly without re-charging; if definitively failed, branch to compensation/rejection.
5. If gateway remains unreachable or uncertain, move to `MANUAL_REVIEW` with deadlines and escalation—never blindly refund and re-authorize in loops.
6. After resolution, confirm zero double captures or duplicate inventory locks and document trace IDs and corrective actions.

### 23.4. Runbook When Queue Backlog Nears Retention Expiry

1. Record broker/topic/group, oldest pending age, retention hours, DLQ state, and outbox journal availability.
2. Calculate `remainingRetention = retention - oldestAge` and `estimatedCatchup = backlog / netDrainRate`.
3. If headroom is tighter than repair + catchup + safety margin, **prioritize preserving source events**: extend retention within limits or prepare outbox backfills.
4. Fix consumer/downstream faults *before* scaling out—adding Pods against an overloaded RDS makes outages worse.
5. Canary-redrive/replay through idempotent inboxes while respecting event ordering and authoritative state.
6. Reconcile `source distinct eventIds` against `consumer processed` records and business aggregates post-recovery.

### 23.5. Runbook When Workflow Compensation Fails

1. Refuse transitioning business state to clean `CANCELLED` until compensation verifies cleanly.
2. Log committed steps (`reserveId`, `authorizationId`, `shipmentId`), attempted compensations, and errors.
3. Retry **strictly idempotent compensations** (e.g., keying `releaseReservationId` so releases cannot double-credit).
4. On provider timeout, query real status first before voiding or refunding by guess.
5. Route stuck cases to `MANUAL_REVIEW` with explicit owners, deadlines, and audits.
6. Once all side effects settle, update the operation ledger via conditional version checks and notify clients.

## 24. Hands-On Lab: Picking Models and Building a Recoverable Orders App

### 24.1. Scope, Assumptions, and Safety Guardrails

Run inside an **authorized Alibaba Cloud lab/sandbox account** with budget caps. Sample topology:

```text
Region:                   Organization-assigned lab region
Entry point:              Cloud-native API Gateway/ALB (if permitted)
Application:              Spring Boot Orders API on ECS/ACK or local lab
Database:                 RDS MySQL / PolarDB MySQL lab
Queue:                    RocketMQ 5.x NORMAL topic orders_events_lab
Consumer groups:          cg_email_lab, cg_analytics_lab
Optional job queue:       SMQ queue image_resize_lab
Workflow:                 CloudFlow Standard flow OrderDecisionDemo
Function Compute:         reserve-inventory / dispatch-task lab functions
Object storage:           Private OSS bucket (only if testing image jobs)
Monitoring:               CloudMonitor, SLS/ARMS per quota
Budget:                   Clear duration and cost caps
Data:                     Synthetic orders 1001–1020 only, zero PII
```

**Never touch production checkout/payments.** Use mock payment endpoints enforcing deterministic idempotency rather than real cards or live emails. If cloud provisioning permissions are absent, design on paper recording **`Expected / Not executed`** without claiming live Alibaba Cloud execution.

### 24.2. Task A — Architectural Decision Making

Submit a matrix selecting patterns and rationale for:

| Requirement | Criteria | Appropriate Choice |
| --- | --- | --- |
| Check SKU stock for catalog display | Low p99, read-only | Sync API |
| Generate 100 OSS thumbnails | Multi-minute runtime, worker scaling | `202` + SMQ/RocketMQ queue |
| Notify 3 services on `OrderConfirmed` | Independent fan-out | RocketMQ topic + groups |
| Reserve + authorize + ship + compensate | Multiple local TXs + conditional rollbacks | CloudFlow Saga |
| Wait 2 days for refund approver | Durable wait & callback | CloudFlow custom callback |
| Route OSS `ObjectCreated` to Function Compute | Cloud event pattern rules | EventBridge |

Explain **state ownership, source of truth, retry responsibility, idempotency needs, and user-facing status** for every item—never merely write "async uses MQ" without defining contracts.

### 24.3. Task B — Sync HTTP and Deadlines

1. Build read-only `GET /v1/inventory/sku-001` returning `available` and `checkedAt`.
2. Route via APIG/ALB or lab ingress to Inventory API with a **tight request deadline** and correlation ID logging.
3. Inject a 1,500 ms mock downstream delay with client timeout lower than 1,500 ms.
4. Observe timeout/`504` generation by layer and verify **zero** business mutations occurred.
5. Measure p50/p95/p99 across healthy and degraded runs; enable circuit breaker/read-only fallback if appropriate.

**Acceptance:** hanging inventory does not hang the caller endlessly or exhaust thread pools, returning controlled errors/degraded read responses—and never applying stale fallback caches to stock commits.

### 24.4. Task C — Durable `202` Operation API

1. Create `operations` and `outbox_events` tables in lab MySQL per Sections 7/18.
2. Send `POST /v1/jobs` with `Idempotency-Key: lab-user-001-job-001`, inserting operation `ACCEPTED` and outbox `ProcessJobRequested` inside **one DB transaction**.
3. Return `HTTP 202` with `operationId` and `Location` strictly post-commit.
4. Have workers consume the message and transition `RUNNING → SUCCEEDED` via conditional updates.
5. Verify `GET /operations/{id}` reports accurate interim and final statuses.
6. Resend the identical key and payload twice: verify **the exact same operation returns** with zero duplicate jobs.
7. Resend the identical key with an altered payload: verify the API returns **conflict** (`409`).

**Fault injection:** stop the dispatcher after DB commit prior to broker send; confirm outbox `PENDING` publishes upon restart. Next, stop **after broker ACK prior to marking `SENT`**; verify redelivery is suppressed cleanly by the consumer inbox.

### 24.5. Task D — Queue Fan-Out and Consumer Groups

1. Create RocketMQ 5.x **`NORMAL` topic** `orders_events_lab` with suitable retention.
2. Create `cg_email_lab` and `cg_analytics_lab`, each subscribed cleanly to the topic.
3. Run two email workers **inside `cg_email_lab`** and one analytics worker in `cg_analytics_lab`.
4. Publish 10 `OrderConfirmed` events with unique `eventId`s and inspect broker receipts/traces.
5. Confirm each group processes all 10 events cleanly, with **two email replicas sharing load** (10 emails total, not 20).
6. Crash an email worker after inbox DB commit before ACK, confirming redelivery leaves business counts untouched.
7. Inject an invalid schema event, capture in DLQ/quarantine, patch consumer, and canary-redrive preserving stable `eventId`.

If topic retention expires, **never reset offsets expecting deleted broker bytes to return**; recover via outbox/OSS journals instead. Record group lag/age, retries, DLQs, and suppressed duplicates.

### 24.6. Task E — Running CloudFlow FDL

1. Open CloudFlow Console/Workflow Studio in your lab region and create a **Standard flow** named `OrderDecisionDemo`.
2. Deploy Choice/Wait/Pass FDL from Section 11 and test `{"requiresReview":true}` and `false`.
3. Verify `ReviewDelay` pauses cleanly within bounds while `Approved` completes immediately.
4. Record execution name, status, redacted input/output, state history, and `StateTransitions`.
5. Run `InventoryTaskDemo` only once valid FC ARNs and scoped RAM roles exist; inject `FC.ResourceThrottled` or safe test errors to observe Retry/Catch and `ReservationFailed`.
6. Document why a **`Pass` terminal state** marks the flow `Succeeded` despite business failure, and replace it with business-accurate terminal/ledger handling.
7. Test `StartExecution` uniqueness with duplicate active vs. finished `ExecutionName`s, calling `DescribeExecution` before launching retries.

**Never** fire 1,000 parallel executions blowing quotas/budgets—keep runs small within budget while checking unique FDL names, `StartAt` validity, and IAM/FC ARNs.

### 24.7. Task F — Queue/FC Callbacks (Advanced)

1. Deploy `CallbackDemo` (Section 12) and mock FC `dispatch-task` in lab.
2. Verify CloudFlow transmits the task token via a **private/trusted** channel without logging raw tokens.
3. Have the worker perform mock idempotent writes in lab RDS.
4. Call `ReportTaskSucceeded` with the token strictly post-commit and verify flow advancement.
5. Send duplicate and late callbacks after cancellation, confirming safe rejection/handling.
6. Simulate worker disconnect and confirm the flow remains `WAITING` within limits rather than auto-succeeding.

**Evidence:** flow pauses until valid callback; zero leaked tokens; duplicate callbacks produce zero duplicate stock/payment mutations.

### 24.8. Task G — Saga and Compensation on Mock Services

Create three business tasks backed by a state ledger:

```text
T1 ReserveStock(1001) -> reservationId r1001
T2 AuthorizePayment(1001) -> authorizationId a1001
T3 BookShipment(1001) -> shippingId s1001
```

Execute three scenarios:

1. **Happy path:** T1/T2/T3 succeed → `CONFIRMED` with references stored in RDS.
2. **Payment rejected:** T1 succeeds, T2 returns business rejection → call **`ReleaseReservation(r1001)`** strictly once → `REJECTED`.
3. **Shipping fails post-authorization:** T1/T2 succeed, T3 fails → **`VoidAuthorization(a1001)`** then **`ReleaseReservation(r1001)`** (querying mock status first on timeout).

**Never write `ORDER_CANCELLED` when compensation remains `FAILED`.** Transition to `MANUAL_REVIEW` with owner/audit tracking. Replaying identical step inputs must return stored status rather than double-deducting stock or charging twice.

### 24.9. Task H — Monitoring, SLOs, and FinOps

1. Collect HTTP p99, 504s, FC/CloudFlow execution failures/timeouts, and state transitions.
2. Track outbox pending age, broker lag/oldest age, retry/DLQ counts, and stale `ACCEPTED` operations.
3. Model 10,000 orders/day averaging 7 CloudFlow transitions (**70,000 transitions/day**), separating FC, DB, and broker spend.
4. Configure lab-appropriate alerts when operations stay `RUNNING` > 10 minutes or `MANUAL_REVIEW` lacks an owner.
5. Verify retention windows across job status, outbox/inbox, and DLQs cover retry/replay and reconciliation horizons.
6. Clean up approved lab resources thoroughly (CloudFlow executions/triggers, FC functions, RocketMQ instances/topics/groups, SMQ queues, OSS objects, and DB instances).

### 24.10. Lab Report Template

```text
Environment / Region / Alibaba Cloud service editions:
Chosen pattern per business case and why:
HTTP timeout budget / p95/p99 / 504 count:
OperationId / IdempotencyKey / requestHash:
API 202 durable acceptance evidence:
Outbox count / publish result / duplicate suppression:
RocketMQ topic(s), consumer groups, subscriptions:
Group lag, retry count, DLQ sample and outcome:
CloudFlow FlowName/ExecutionName/FDL version:
State transitions / retry/catch / custom callback result:
Saga committed steps / compensations / final ledger state:
Source-vs-sink business reconciliation:
Security/RAM/network checks and secret handling:
Cost estimate across API, FC, broker, CloudFlow, DB, OSS, monitoring:
Incident notes / blockers / cleanup evidence:
```

**Tie every measurement to real lab runs, regions, and accounts.** Where cloud permissions were unavailable, mark **`Expected / Not executed`** instead of claiming live Alibaba Cloud execution.

## 25. Acceptance Matrix and Pitfalls to Catch

| ID | Scenario | Acceptance Criterion |
| --- | --- | --- |
| T01 | Choosing sync | Clear justification needing immediate response within deadline |
| T02 | Choosing queue | Background, fan-out, or buffering use case without promising instant business completion |
| T03 | Choosing workflow | Clear multi-step dependencies, callbacks, or compensation |
| T04 | Avoiding over-engineering | Simple read-only calls stay concise rather than 10-step workflows |
| T05 | HTTP timeout budget | End-to-end and internal RPC deadlines include safety margins |
| T06 | Gateway 504 | Distinguishes caller timeouts from proving callee skipped commit |
| T07 | Retrying HTTP side effects | `IdempotencyKey` prevents duplicate payments/orders |
| T08 | 202 contract | Returned strictly after durable intake; includes `operationId` and status endpoint |
| T09 | Duplicate POST | Matching key/payload returns prior operation without duplicate jobs |
| T10 | Key conflict POST | Matching key with altered payload returns conflict / `409` |
| T11 | Outbox atomicity | RDS change and outbox row share one transaction |
| T12 | Dispatcher crash | Restart resumes emitting `PENDING` outbox rows |
| T13 | Ambiguous broker ACK | Stable `eventId` + inbox suppresses business duplicates |
| T14 | Pub/sub groups | Email and analytics hold separate groups receiving events independently |
| T15 | Same-group scaling | Multiple email Pods load-balance without multiplying emails |
| T16 | Broker message types | RocketMQ `NORMAL`/`FIFO`/`DELAY`/`TRANSACTION` match topic type |
| T17 | Queue backlogs | Measures lag count, oldest age, and retention headroom |
| T18 | Poison messages | Enforces bounded retries, DLQ/quarantine, and owner |
| T19 | Per-aggregate FIFO | Preserves per-`orderId` ordering without serializing global traffic |
| T20 | CloudFlow FDL syntax | Valid `StateMachine`, `StartAt`, unique names, `Next`/`End` |
| T21 | CloudFlow Choice | Routes both test inputs accurately |
| T22 | CloudFlow Wait | Avoids violating multi-day `Wait` limits; uses callbacks |
| T23 | CloudFlow Retry/Catch | Bounds transient retries; routes unrecoverable faults |
| T24 | `StartExecution` dedup | Prevents duplicate executions on timeouts/repeated names |
| T25 | Callback tokens | Secured tokens, post-commit callbacks, duplicate/stale protection |
| T26 | Saga happy path | T1/T2/T3 succeed → `CONFIRMED` matching ledgers |
| T27 | Saga payment declined | Releases stock cleanly with clear business rejection |
| T28 | Saga shipping failed | Voids/refunds per state + releases stock strictly once |
| T29 | Compensation failure | Flags `MANUAL_REVIEW` without faking `CANCELLED` |
| T30 | Stopped workflows | Verifies external tasks aren't assumed auto-stopped/refunded |
| T31 | Execution metrics | Tracks `Failed`/`TimedOut`/`StateTransitions` and operation logs |
| T32 | Business correctness | Reconciles source vs. payment/stock ledgers accurately |
| T33 | Security | Enforces least-privilege RAM/DB/broker, callback token & PII hygiene |
| T34 | Performance/capacity | HPA/rate limits/FC/CloudFlow concurrency protect downstreams |
| T35 | FinOps | Separates broker, FC, CloudFlow transition, DB, OSS, and monitoring spend |
| T36 | Cleanup | Removes lab assets cleanly leaving zero lingering billable resources |

### 25.1. Anti-Patterns: Confusing Transport Changes with Business Correctness

| Anti-Pattern | What Fails | Better Design |
| --- | --- | --- |
| Holding HTTP open 10 min for image work | Client/gateway timeouts, pinned threads | `202` + queue / operation status |
| Returning `202` before DB/queue commit | Crashes drop jobs already promised accepted | Durable operation + outbox or confirmed broker ACK |
| Fire-and-forget events for every business step | No process owner or clean compensation | CloudFlow Saga for critical paths |
| Putting every log line through CloudFlow | Unnecessary transition spend & coupling | Kafka/RocketMQ/SMQ streams & workers |
| Treating EventBridge routing as a Saga transaction | Retains no workflow state or compensation | CloudFlow + durable ledger |
| Immediately retrying payment after HTTP 504 | Provider may already have captured | Query by idempotency key / authoritative ledger |
| Unlimited retries across Gateway + app + FC + flow | Retry storms & ballooning costs | Single retry owner & bounded budgets per hop |
| Two domains sharing one RocketMQ group | Messages split instead of fanning out | Separate group per domain |
| ACKing messages before DB commit | Crash drops business updates forever | Commit first, then ACK + unique inbox |
| Using broker `MessageId` as business key | Producer retries mint new broker IDs | Stable application `eventId` |
| Treating workflow `Succeeded` as payment confirmation | Engine state misses downstream ledger truth | Business quality gates & reconciliation |
| Treating compensation as cloud-wide SQL rollback | Payments, refunds, and parcels carry real side effects | Saga compensating actions + manual review |
| Treating `StopExecution` as guaranteed cancellation | Detached FC/HTTP workers keep running | Inspect/cancel external jobs & compensate |
| Writing `Wait 172800s` inside FDL | Exceeds documented Wait state caps | Custom callbacks for multi-day approvals |
| Logging raw callback tokens | Leaks authorization to finish workflow steps | Secret protection, scoped one-time checks |
| Scaling consumer replicas without checking RDS | Triggers DB connection storms & locks | Bounded concurrency & downstream caps |
| Resetting offsets to `latest` during backlog spikes | Silently skips unprocessed business events | Repair, scale, and backfill under approval |
| Embedding PII inside workflow payloads/logs | Leaks sensitive data across history & traces | Opaque refs, masking, restricted RBAC |

### 25.2. Evidence Required for Sign-Off

- **Sync:** `requestId` traces, timeout configurations, p95/p99 latency, and backend commit checks.
- **Queue:** `eventId`, broker receipts, per-group delivery traces, inbox rows, DLQs/quarantine, backlog/oldest age.
- **Workflow:** `FlowName`/`ExecutionName`, FDL version, execution history, Retry/Catch records, callback events, compensation logs.
- **Business:** source vs. destination ledger parity, order/payment/stock counts, zero duplicate effects, transition histories.
- **FinOps:** CloudFlow `StateTransitions`, FC invocations, broker sends/receives/storage, DB I/O, networking, monitoring spend.

Never rely on one green "Running/Healthy" dashboard to certify business invariants.

## 26. Production Checklist Before Selecting Models and Deploying

### 26.1. Architecture and Contracts

- [ ] Classify every operation as **immediate sync / independent background / multi-step workflow**.
- [ ] Define explicit p95/p99 deadlines for sync calls beyond default client timeouts.
- [ ] Choose **`200`, `201`, or `202` responses** matching real business semantics.
- [ ] Back every `202` endpoint with a durable operation resource, status URL, and idempotency key.
- [ ] Isolate independent pub/sub listeners onto separate topics/groups/subscriptions.
- [ ] Assign an explicit owner/state machine and terminal states whenever waits, branches, or compensations exist.
- [ ] Pick CloudFlow Standard vs. Express based on trace/history, concurrency, callbacks, and versioning needs.
- [ ] Version-control FDL with validated `Next`/`End`, state names, Retry/Catch, and `TaskMode`.
- [ ] Define callback/timeout/status contracts for long-running external tasks instead of holding HTTP connections open.
- [ ] Keep authoritative truth in RDS/PolarDB rather than treating queue messages as sole order/payment state.
- [ ] Enforce event schemas/versions, correlation IDs, operation IDs, and aggregate versions.

### 26.2. Correctness and Recoverability

- [ ] Guard DB writes + event publishing using transactional outbox or equivalent atomic design.
- [ ] Implement outbox dispatchers with leases, concurrency caps, retries, metrics, and cleanup.
- [ ] Equip consumers with durable inboxes/idempotency keys and post-commit ACKs.
- [ ] Protect external payments/fulfillment with idempotency and unknown-outcome reconciliation.
- [ ] Make Saga tasks/compensations idempotent, compensating only committed steps with manual review fallbacks.
- [ ] Block concurrent workflows from racing on the same order via optimistic locking/fencing.
- [ ] Enforce bounded retries, backoff + jitter, circuit breakers, bulkheads, and DLQs.
- [ ] Assign owners for DLQs, poison triage, and approval-gated replays.
- [ ] Align retention windows across messages, outboxes/inboxes, and job status histories.
- [ ] Test client retries after HTTP 504 and worker crashes between DB commit and ACK.
- [ ] Test long-running callbacks arriving late, twice, or never.
- [ ] Plan external job cleanup and business compensation explicitly around `Stop`/`Cancel` calls.

### 26.3. Security, Performance, and Cost Controls

- [ ] Enforce AuthN/AuthZ, rate limits, TLS, input validation, and tenant ownership on public APIs.
- [ ] Route broker/DB/FC connectivity privately where supported with tight SGs and least-privilege RAM.
- [ ] Restrict CloudFlow execution roles strictly to needed services (never account-wide admin).
- [ ] Exclude callback tokens and provider secrets from logs and public event bodies.
- [ ] Exclude raw PII and payment card tokens from workflow payloads and logs.
- [ ] Monitor API p99/504, queue lag/oldest age, DLQs, and CloudFlow `Failed`/`TimedOut`/transitions.
- [ ] Measure **end-to-end business SLAs** instead of equating 202s or broker ACKs with order confirmation.
- [ ] Model capacity across flow concurrency, FC, brokers, ACK HPA, DB pools, and partner quotas.
- [ ] Track costs independently for Gateway/ALB, FC/ACK, RDS, brokers, CloudFlow transitions, OSS, and observability.
- [ ] Establish budgets, alerts, and cleanup plans for replay/test resources, DLQs, and workflow histories.
- [ ] Rehearse DR drills covering durable sources, privacy retention, and audit trails.

## 27. Official Alibaba Cloud Reference Sources

Links align with **2026** documentation. Prior to deployment, verify **Region, edition, CloudFlow workflow mode, API Gateway type, RocketMQ SDK/protocol, service quotas, and real pricing**. Capabilities may carry mode-specific limits or regional availability rules.

### 27.1. API Gateway, Function Compute, and Integrations

- [Cloud-native API Gateway — Configure timeout policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-timeout-policy) — route deadlines and HTTP 504 (06/2026).
- [Traditional API Gateway — TCP connection timeouts](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/tcp-connection-timeout-configuration) — connect/write/read timeouts (06/2026).
- [CloudFlow — Integrate with Function Compute](https://www.alibabacloud.com/help/en/serverless-workflow/latest/integrated-function-compute) — `FC:InvokeFunction`, `TaskMode`, and data passing.
- [CloudFlow — Integrate with HTTP services](https://www.alibabacloud.com/help/en/serverless-workflow/latest/integrated-http) — `HTTP:Request`, `RequestComplete`/callbacks (03/2026).

### 27.2. CloudFlow Workflows and FDL

- [CloudFlow — What is CloudFlow?](https://www.alibabacloud.com/help/en/serverless-workflow/latest/what-is-cloudflow) — stateful orchestration, checkpoints, workflow scenarios (03/2026).
- [CloudFlow — Flow Definition Language](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-definition-introduction) — `Type: StateMachine`, unique state names, `Next/End`, states (03/2026).
- [CloudFlow — Core terms and modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/basic-concepts-new) — Standard/Express and Task/Choice/Parallel/Map/Wait.
- [CloudFlow — Task](https://www.alibabacloud.com/help/en/serverless-workflow/latest/task-task) — Task `Action`/`Parameters` and integrations.
- [CloudFlow — Choice](https://www.alibabacloud.com/help/en/serverless-workflow/latest/select-choice) — branch conditions and `Default`.
- [CloudFlow — Wait](https://www.alibabacloud.com/help/en/serverless-workflow/latest/wait-wait) — max pause per workflow mode (03/2026).
- [CloudFlow — Error handling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling) — Retry/Catch, backoff, and FnF error types (03/2026).
- [CloudFlow — Service integration modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern) — `RequestComplete`/`SystemCallback`/`CustomCallback` and limits.
- [CloudFlow — StartExecution API](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-startexecution) — execution uniqueness/idempotency (10/2026).
- [CloudFlow — Manage workflow executions](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-execution-management) — start, stop, and execution history (09/2026).
- [CloudFlow — StopExecution](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-stopexecution) — workflow stop and constraints (08/2026).
- [CloudFlow — Monitoring metrics](https://www.alibabacloud.com/help/en/serverless-workflow/latest/monitoring-indicators) — executions started/succeeded/failed/timed out, state transitions (03/2026).
- [CloudFlow — View metrics and alerts](https://www.alibabacloud.com/help/en/serverless-workflow/latest/view-metrics-and-set-monitoring-alarm-rules) — CloudMonitor/SLO (09/2026).
- [CloudFlow — Billing overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/billing-billing) — pay-as-you-go by transitions, reference quota and pricing (06/2026).

### 27.3. Messaging and Routing

- [ApsaraMQ for RocketMQ 5.x — Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) — decoupling, Ready/Inflight/Acked lifecycle.
- [RocketMQ 5.x — Message types and attributes](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — `NORMAL`/`FIFO`/`DELAY`/`TRANSACTION` and retention timestamps.
- [RocketMQ 5.x — Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types) — `PushConsumer`/`SimpleConsumer`, ACK, retries (08/2026).
- [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — retry state machine and group policies.
- [RocketMQ 5.x — Transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) — half messages, local transaction/checker, and eventual consistency.
- [RocketMQ 5.x — Send retries and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling) — producer retry ambiguity and backpressure.
- [RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — broker/consumer attempt logs (2026).
- [RocketMQ 5.x — Quotas and limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — message sizes, retries, per-instance concurrency (2026).
- [SMQ — Get started with queues](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues) — Send/Receive/Delete and visibility.
- [SMQ — Get started with topics](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics) — subscriptions/fan-out.
- [EventBridge — Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules) — routing patterns/targets (03/2026).
- [EventBridge — Retry and DLQ policies](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — delivery backoff, fault tolerance, and DLQs (03/2026).

**Conclusion:** For applications on Alibaba Cloud, **never choose sync, queues, or workflows out of trendiness**. Establish user deadlines, task duration, authoritative data sources, error/timeout semantics, fan-out requirements, and compensation needs upfront. Use **sync** when immediate decisions matter, **queues/events** for decoupled workloads, buffering, and task distribution, and **CloudFlow** for stateful multi-step processes needing retries, callbacks, and recovery. Pair them with **durable intake, transactional outboxes, idempotent consumers, Saga compensation, least privilege, observability, and FinOps** so your system executes quickly while remaining auditable and recoverable under failure.
