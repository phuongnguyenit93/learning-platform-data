# Defining Synchronous, Asynchronous, and Transaction Boundaries

When evaluating a service before promoting it to production, the team must know precisely which part of a business behavior runs immediately within the request, which part moves to background processing, and where data is protected by transactions. These three concepts are related but distinct: synchronous describes how components coordinate and when the caller receives a result; asynchronous describes decoupling the moment of intake from the moment processing finishes; and a transaction defines the scope of data changes guaranteed under a consistent set of rules.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, defining these boundaries helps assess a service's operability before production. Because the module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response, architectural documentation must show who owns each step, when an operation is considered complete, what happens when a dependency fails, and how to recover data or resume work. This is also a key input to an evidence-based Operational Readiness Review (ORR).

A design can respond quickly to requests while leaving downstream work stuck. A message can be acknowledged by a broker without yet being processed. A request can time out on the client while the server transaction already committed. Without distinguishing these states, teams easily define incorrect SLIs, trigger duplicate side effects on retries, or promote services to production without adequate recovery procedures.

## 1. Distinguishing the Three Types of Boundaries

### 1.1. Synchronous Boundary

In synchronous communication, the caller waits for the response to the requested operation. Common examples include an HTTP request calling an API and awaiting a response, or a service invoking a gRPC method. The caller typically needs the result to proceed to the next step.

Operational characteristics:

- Caller wait time is tied directly to the response time of the dependency chain.
- Timeouts, connection errors, and resource limits can propagate across components.
- When a dependency slows down, threads, connections, or request slots can be held longer than expected.
- The response may confirm the final business outcome, or only an intermediate step; the contract must state which.

### 1.2. Asynchronous Boundary

In asynchronous communication, the caller submits a job or event without waiting for all downstream processing to finish. Communication typically passes through queues, topics, event brokers, schedulers, or durable job stores. The caller receives an intake acknowledgment, a job ID, or an intermediate status.

Operational characteristics:

- The time of intake and the time of completion are separated.
- Work can sit in a queue, be retried, or be processed after a component recovers from brief downtime.
- Teams must monitor backlogs, message age, processing lag, completion rates, and DLQs.
- Messages can be redelivered; consumers must handle duplicates and partial completion.
- Callers need a way to query status or receive the final outcome if the business requires it.

### 1.3. Transaction Boundary

A transaction defines a group of data changes that must obey consistency guarantees. In a relational database, transactions typically provide ACID properties: Atomicity, Consistency, Isolation, and Durability. Other systems have their own transaction models and guarantees; read the exact semantics of the datastore or broker in use.

A transaction does not necessarily align one-to-one with an HTTP request or a message. A single request may execute multiple local transactions; a single business process may span multiple requests, services, and messages. A database transaction may commit before asynchronous workers run. Therefore, define all three:

- **Transaction boundary:** Which data commits or rolls back together.
- **Business process boundary:** When the business action is considered complete.
- **Communication boundary:** Which component calls which component, synchronously or asynchronously.

For example, an order-creation API might commit an order record and an outbox record inside the same database transaction. A separate relay reads the outbox and publishes an event. A consumer receives the event and opens another transaction to update processing state. The entire workflow is one business process, yet it spans multiple local transactions and an asynchronous boundary.

## 2. Mapping the Flow Before Deciding Boundaries

Before choosing synchronous or asynchronous execution, describe the business behavior end-to-end. Identify the initiator, participating components, data read/written, user-facing responses, and when the business outcome is considered complete.

For each step, record:

| Attribute | Question to Answer |
|---|---|
| Trigger | Does a request, event, schedule, or manual action start this step? |
| Caller and callee | Which component initiates, and which receives and processes? |
| Communication mode | Synchronous, asynchronous, streaming, or batch? |
| Returned result | Final outcome, intake acknowledgment, or intermediate state? |
| Data changes | Which records are created, updated, or deleted? |
| Transaction | Which changes must commit or roll back together? |
| Failure behavior | How are timeouts, retries, duplicates, partial failures, and compensation handled? |
| Ownership | Which team owns the API, message contract, data, and operations? |
| Observability | Which metrics, logs, traces, and alerts confirm this step succeeded? |

Clearly label business states such as `RECEIVED`, `ACCEPTED`, `PROCESSING`, `COMPLETED`, `FAILED`, or `CANCELLED`. Use only states meaningful in the domain and define state transition rules. Never treat an HTTP status or broker ACK as business completion if it confirms only intake.

## 3. When to Keep Processing Synchronous

Synchronous processing fits when the caller needs an immediate result to proceed, the operation is short with clear time bounds, or the business contract requires instant feedback.

Commonly suitable cases:

- Low-latency data reads not requiring long-running jobs.
- Authentication or precondition checks before accepting an operation.
- Small updates that can finish within one request using a local transaction.
- Fetching results from a dependency whose latency and availability fit the request budget.
- Validation checks determining whether work can be accepted.

Synchronous calls offer a simple interaction model: callers get immediate results, errors propagate directly, and job status lookups are rarely needed. However, long call chains raise latency and couple runtime availability across services. Every added hop introduces another point that can time out, fail, or exhaust resources.

### 3.1. Timeout and Deadline Budgets

Set timeouts across the entire path rather than independently per client and dependency. If the client waits 2 seconds, the gateway waits 5 seconds, and the service waits 10 seconds on a dependency, the layers hold conflicting expectations. The client may give up while the service continues holding resources or committing changes.

A common pattern is propagating deadlines or remaining time budgets down across hops. Every component must abort or transition cleanly when the deadline expires. Dependency timeouts must fit within the parent request's budget, leaving margin for response serialization, logging, and cleanup.

Not every timeout means the operation failed. If the connection drops after the server commits yet before the response reaches the client, the caller does not know the final outcome. For writes, require idempotency keys or status inquiry APIs so callers can determine outcomes without creating duplicate transactions.

### 3.2. Avoiding Long Synchronous Call Chains

A flow where API A calls B, B calls C, and C calls D stacks latency and couples availability. If any dependency slows down or errors, end-to-end requests suffer even while individual components remain running.

When keeping calls synchronous, consider:

- Capping hop counts and total wait durations.
- Enforcing per-dependency timeouts and cancellation when callers disconnect.
- Sizing connection pools, thread pools, concurrency limits, and bulkheads.
- Using circuit breakers to pause calls when a dependency fails repeatedly.
- Applying rate limits to prevent cascading overload.
- Using fallbacks only when alternative results preserve business meaning and avoid corrupting data.
- Using tracing to pinpoint which hop consumes latency or generates errors.

Never return stale cache data as a fallback for financial operations or states requiring strict accuracy unless business rules permit it. Fallbacks need explicit contracts and testing; a default response can mask severe bugs.

## 4. When to Decouple Processing Asynchronously

Asynchronous processing fits when work can finish after the caller receives acknowledgment, has variable duration, needs to absorb burst traffic, or needs to decouple producer and consumer lifecycles.

Commonly suitable cases:

- Sending emails, SMS, push notifications, or follow-up jobs after the main transaction completes.
- Generating reports, processing large files, exports/imports, and batch jobs.
- Processing events to update multiple read models or integrate external systems.
- Jobs requiring retries when dependencies are temporarily unavailable.
- Work that can queue to smooth load against consumer capacity.
- Long-running business workflows tracking state across multiple steps.

Asynchronous decoupling keeps producers from holding requests open throughout consumer execution. Brokers or durable queues can absorb bursts within configured limits. However, queues do not eliminate capacity limits; they shift when load is processed and accumulate backlogs if arrival rates exceed processing rates for extended periods.

### 4.1. Intake Contracts and Final Outcomes

An asynchronous intake API must clarify what is guaranteed when returning a response. For instance, `202 Accepted` typically indicates the request was accepted for processing; it does not promise the job will succeed. The contract should provide:

- A job or transaction identifier.
- Initial state and what that state means.
- How to query status or receive outcome callbacks/events.
- Expected completion window or expiration policy, if any.
- Cancellation rules if supported by the business.
- Duplicate request handling and idempotency keys.
- Meaning of synchronous intake errors, such as an unavailable queue or invalid payload.

Distinguish failures to accept work from failures occurring after acceptance. If the queue durably persisted the job, the response can confirm acceptance; if the producer cannot tell whether the broker saved the message, callers need safe retry capability using the same idempotency key.

### 4.2. Backpressure and Processing Capacity

Producers can generate messages faster than consumers process them. Design must establish queue caps, retention, publish rates, consumer concurrency, batch sizes, and threshold policies.

Options may include:

- Rejecting or throttling new requests when intake capacity is exhausted.
- Limiting consumer concurrency and throughput to protect databases or downstream systems.
- Scaling consumers up to supported partition or parallelism limits.
- Splitting queues by job type or priority tier.
- Setting TTL/expiry for jobs that lose value after a deadline.
- Applying per-tenant or per-producer quotas so one source cannot starve others.

Do not monitor queue depth alone. Measure ingress rate, processing rate, oldest message age, estimated backlog drain time, and DLQ counts. A queue with steady depth containing expired messages still signals degradation.

## 5. Distinguishing Database Transactions from Business Transactions

### 5.1. Local Transactions

A local database transaction groups changes that must commit or roll back together inside one transaction-capable datastore. For instance, creating an order header and inserting order line items in the same transaction prevents headers without items.

```sql
BEGIN;

INSERT INTO orders (order_id, status, total_amount)
VALUES ('ORD-1001', 'PENDING', 1250000);

INSERT INTO order_items (order_id, sku, quantity)
VALUES ('ORD-1001', 'SKU-01', 2);

COMMIT;
```

This illustrative example assumes both tables reside in the same database transaction. Production systems must use parameterized queries, application-generated identifiers following naming rules, and proper error/rollback handling. Never hold transactions open across network calls or user waits; long transactions hold locks, increase contention, and reduce throughput.

### 5.2. Transactions Do Not Automatically Span Multiple Services

A SQL transaction cannot automatically guarantee atomicity across database A, a payment provider call, a broker publish, and database B. Each system has its own commit boundary. If one step succeeds and the next fails, the workflow can end up in a partial state.

For example: an ordering service commits an order, calls the payment provider successfully, then fails to save payment status due to a database error. On restart, the service must know whether the payment was already created. A blind retry could create a second charge. Enforce idempotency keys, provider status inquiries, or reconciliation workflows to resolve uncertain outcomes.

### 5.3. Long-Running Business Transactions

A business transaction is a unit of business work spanning multiple steps and systems. It may last milliseconds or several hours. Never hold a database transaction open across an entire long-running process. Instead, use local transactions per step paired with orchestration patterns such as sagas to manage progress.

A business process must define:

- Valid states and permitted transitions.
- Which steps must finish before subsequent steps begin.
- Which steps may execute in parallel.
- Timeout, retry, and abort conditions.
- How to handle earlier steps succeeding when a later step fails.
- How to undo business effects via compensation where possible.
- How to reconcile and intervene manually when self-recovery fails.

## 6. Choosing the Right Consistency Level

Synchronous/asynchronous communication and strong/eventual consistency are separate axes. A synchronous request may read eventually consistent data; an asynchronous message may trigger a local transaction with strong consistency inside one database.

### 6.1. Strong Consistency Within a Boundary

Strong consistency typically means a read after a successful write sees the new value according to system semantics. Exact guarantees depend on the datastore, transaction isolation level, replica topology, and read/write routing.

Use it when the business must observe the latest state immediately, such as checking a balance before approving a transaction or enforcing an invariant preventing duplicate resources with the same key. Account for costs in latency, locking, contention, and scalability.

### 6.2. Eventual Consistency

Eventual consistency lets replicas or components diverge temporarily, assuming the system converges over time without sustained errors. This model suits read models, search indices, dashboards, notifications, or integrations not requiring synchronous updates.

When using eventual consistency, define:

- Acceptable lag from the user and business perspective.
- Intermediate states displayed by APIs or UIs.
- How users know data is still updating.
- Handling for late, duplicate, or out-of-order events.
- How divergence is detected and repaired if convergence fails.

### 6.3. Read-Your-Writes and Ordering

A common UX issue happens when a user updates data and immediately reads back the old value because the read hit an unsynchronized replica. If the business requires read-your-writes, return updated state from the write path, route reads temporarily to the primary, use version tokens, or wait until replicas reach the relevant watermark.

For events, ordering is guaranteed only within the scope supported by the broker and partition configuration. Never assume global ordering across multiple partitions or producers. Where order matters, define partition keys, version/sequence numbers, and rules to reject or ignore stale events.

## 7. Design Patterns Bridging Transactions and Messaging

### 7.1. Transactional Outbox

A common mistake is updating a database and publishing an event as two independent operations. If the database commit succeeds but publishing fails, data changed without consumers receiving the event. If publishing succeeds and the database rolls back, consumers process an event reflecting uncommitted state.

The transactional outbox solves this gap by writing business changes and an outbox record inside the same database transaction. A separate relay reads unsent outbox records and publishes them to the broker.

```mermaid
flowchart LR
    API[Order API] --> TX[Database transaction]
    TX --> O[(Orders table)]
    TX --> OB[(Outbox table)]
    OB --> R[Outbox relay]
    R --> B[(Message broker)]
    B --> C[Consumer]
```

The outbox guarantees that business mutations and the intent to emit an event commit atomically in the database. It does not automatically guarantee exactly-once delivery to consumers. The relay may publish and crash before marking the outbox sent, causing duplicate publishes. Consumers therefore still need idempotency or inbox/deduplication.

Outbox columns typically include event ID, aggregate ID, event type, schema version, payload or payload reference, creation timestamp, delivery status, and attempt count. Define retention, cleanup, retries, poison-event handling, and alerts when records wait too long.

### 7.2. Consumer Inbox and Deduplication

Consumers can record processed event IDs in an inbox table or deduplication store. Recording that an event was processed and applying business data updates should occur inside the same local transaction so the two states cannot diverge.

Reference flow:

1. Consumer receives a message carrying a stable event ID.
2. Open a database transaction.
3. Check whether the event ID was already processed.
4. If not, apply business changes and insert the event ID into the inbox.
5. Commit the transaction.
6. ACK the message after the commit succeeds.

If the consumer crashes after commit but before ACK, the broker can redeliver the message. The inbox lets the retry recognize the event was already applied and skip duplicate side effects. If ACK occurs before commit, a crash can lose the message from the queue before data is updated. ACK and commit ordering must match actual broker semantics and transaction mechanisms.

Deduplication stays effective only for the designed key scope and retention window. If inbox rows are purged too early while the broker can still replay older events, side effects can repeat. Set retention based on retry windows, replay policies, and business rules.

### 7.3. Sagas and Compensation

A saga splits a long-running business transaction into a sequence of local transactions. Each step commits independently. If a later step fails, the workflow runs compensating actions to return the business to an acceptable state.

Example order creation flow:

1. Create order in `PENDING` state.
2. Reserve inventory.
3. Request payment provider to authorize payment.
4. Confirm order and emit completion event.

If payment fails after reserving inventory, the system releases inventory and marks the order failed. If releasing inventory also fails, the saga must retry, alert, and allow manual intervention.

Compensation is not a physical rollback of previously committed systems. For instance, a refund is a new transaction that takes time; a sent email cannot be unsent. Define intermediate states, idempotency per step, and handling for failed compensations.

Sagas can be coordinated by an orchestrator persisting workflow state or implemented via event-driven choreography. Orchestration makes state and control order easier to see but introduces a coordinator component. Choreography reduces direct coupling, though business flows can scatter and become harder to trace. Choose based on complexity, control needs, and operational capability.

```mermaid
flowchart TD
    S[Start order saga] --> A[Create pending order]
    A --> I[Reserve inventory]
    I --> P[Authorize payment]
    P -->|Success| C[Confirm order]
    P -->|Failure| R[Release inventory]
    R --> F[Mark order failed]
    C --> D[Publish order confirmed]
```

### 7.4. Two-Phase Commit and Practical Limits

Two-phase commit (2PC) can coordinate commits across resource managers supporting the protocol, yet introduces coordinator dependencies and can hold resources/locks during waits. Many external APIs, brokers, and datastores do not participate in a shared 2PC protocol. Never assume you can wrap an entire microservice workflow in a single distributed ACID transaction.

If considering 2PC, verify that datastores/drivers/brokers genuinely support it, and evaluate in-doubt states, coordinator recovery, timeouts, and participant disconnect impact. For many business workflows, local transactions paired with outbox, idempotency, sagas, and reconciliation are more practical.

## 8. Idempotency, Retries, and Delivery Semantics

### 8.1. Idempotency

An idempotent operation can run multiple times with the same identifier/inputs without producing additional side effects beyond the defined outcome. This is vital when clients retry requests, brokers redeliver messages, or workers rerun.

For write APIs, use an idempotency key provided by the caller or derived from business rules. The server must store the key, scope, processing state, and associated outcome. If the same key arrives again, return a consistent outcome or an in-progress status. If the same key arrives with a different payload, reject or handle per an explicit contract.

For consumers, use event IDs or business transaction IDs to deduplicate. Make marking processed state and updating domain state atomic inside the local transaction. When calling external providers, use provider-supported idempotency keys or status lookups before retrying.

### 8.2. Controlled Retries

Retries help with transient errors like network blips, rate limits carrying retry guidance, or brief dependency unavailability. Retries cannot fix permanent business errors like invalid inputs, denied permissions, or incompatible schemas.

A retry policy must state:

- Which error classes are retried and which stop immediately.
- Maximum attempt count or overall deadline.
- Backoff strategy, typically exponential with jitter to avoid synchronized retries.
- Retry budget and concurrency limits.
- Where jobs waiting for retry are stored and how attempt counts are observed.
- Behavior when retries exhaust: DLQ, failed state, alerts, or manual handling.
- Idempotency conditions protecting side effects.

Avoid uncoordinated retries across multiple layers without a shared budget. If the client retries 3 times, the gateway retries 3 times, and the service retries a dependency 3 times, total calls can multiply far beyond expectations. Under dependency overload, synchronized retries amplify outages. Use deadlines, jitter, circuit breakers, and retry budgets to keep retries under control.

### 8.3. At-Most-Once, At-Least-Once, and Effectively-Once

Delivery semantics depend on broker, producer configuration, consumer acknowledgment, transaction integration, and failure modes. In general:

- **At-most-once:** Messages may be lost, never redelivered; suitable only when dropping an event is acceptable.
- **At-least-once:** Messages are not dropped under the system's guarantees, yet may be delivered multiple times; consumers need idempotency.
- **Exactly-once:** Some platforms offer processing guarantees within narrow scopes or specific transactional integrations. Never generalize that into end-to-end exactly-once across arbitrary external side effects.
- **Effectively-once:** Achieves a business outcome equivalent to once-only execution through deduplication, idempotency, local transactions, and reconciliation, even when messages are delivered multiple times.

Architecture docs must state exact configured semantics and guarantee scopes. Never write "exactly once" without specifying whether it applies to producer, broker, consumer state, or the full business process.

## 9. Handling Partial Failures and Uncertain Outcomes

The hardest failures happen when one component commits while the caller never gets confirmation, or when a workflow completes some steps before failing.

| Scenario | Risk | Handling to Define |
|---|---|---|
| Client times out after server commits | Client retry triggers duplicate action | Idempotency keys, status/outcome lookup by request ID |
| Database commits, event publish fails | Consumers miss the state change | Transactional outbox and outbox backlog alerts |
| Publish succeeds, relay fails to mark sent | Event published multiple times | Stable event IDs and consumer deduplication |
| Consumer commits, crashes before ACK | Message redelivered | Inbox/idempotency inside consumer transaction |
| ACK sent before data commits | Message lost despite unupdated state | Commit state before ACK per broker semantics |
| Payment provider times out with unknown outcome | Unclear whether transaction occurred | Provider idempotency keys, status inquiry/reconciliation |
| Saga compensation fails | Workflow stuck in partial state | Compensation retries, alerts, pending state, runbook |
| Poison message | Consumer loops on error and backlog builds | Retry caps, DLQ, quarantine, fix/replay procedure |
| Out-of-order events | Older state overwrites newer state | Sequence/version numbers, partition keys, state transition checks |
| Prolonged dependency disconnect | Retries drive unbounded load and backlogs | Circuit breakers, backpressure, quotas, degradation plan |

Never hide uncertainty by prematurely marking uncertain states as failed. If a provider outcome is unclear, represent it as `UNKNOWN` or `PENDING_RECONCILIATION` in the domain to prevent unsafe repeats. Establish reconciliation procedures to verify real outcomes and repair discrepancies.

## 10. Designing Job States and Lifecycles

For asynchronous workflows, job states must be clear enough for users, operations, and automation to know what is happening.

Reference model:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> PROCESSING
    PROCESSING --> COMPLETED
    PROCESSING --> RETRY_WAIT
    RETRY_WAIT --> PROCESSING
    PROCESSING --> FAILED
    PROCESSING --> COMPENSATING
    COMPENSATING --> CANCELLED
    COMPENSATING --> MANUAL_REVIEW
    RETRY_WAIT --> MANUAL_REVIEW
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

This is a conceptual example. Real states must reflect your domain and define valid transitions. For each state, record:

- Entry and exit conditions.
- Components authorized to execute transitions.
- Timestamps, version numbers, and correlation identifiers to store.
- Behavior when the same transition is triggered multiple times.
- State deadlines or timeouts.
- How it is surfaced to users and alerted to operations.

Never leave a job stuck in `PROCESSING` indefinitely. Use leases, heartbeats, timeouts, or watchdogs to detect dead workers. However, a timeout does not prove the worker created no side effects; before rerunning, enforce idempotency or check actual state.

## 11. Observing Synchronous and Asynchronous Boundaries

Observability must let on-call engineers trace an action end-to-end and distinguish intake, processing, commit, publish, ACK, and business completion.

### 11.1. Metrics

Useful metrics typically include:

| Location | Suggested Metrics | Meaning |
|---|---|---|
| Synchronous API | Request rate, success/error rate, latency histogram, timeout count | Request/response quality |
| Dependency calls | Call rate, latency, errors, retries, circuit breaker state | Dependency impact |
| Database transactions | Commits/rollbacks, transaction duration, lock waits, deadlocks | Ability to complete data changes |
| Outbox | Pending count, oldest unpublished age, publish failures, retry count | Whether committed events are leaving |
| Broker | Publish/consume rates, queue depth, message age, retention usage | Intake and buffering health |
| Consumer | Processing duration, success/failure, retries, DLQ, in-flight | Consumer capacity and failures |
| Saga/workflow | Active workflows, age by state, compensation failures, completion time | Whether business flows are advancing |

Connect component metrics to business SLIs. Rising queue depth signals a backlog, whereas completion latency SLIs or on-time completion rates show whether users are actually impacted.

### 11.2. Logs and Traces

Logs should include correlation ID, request ID, business transaction ID, event ID, and workflow ID as appropriate. Never log secrets or sensitive personal data. Traces should capture spans for synchronous calls, publishes, consumes, and critical processing steps; across asynchronous flows, use trace context propagation or span links per platform support.

Do not assume a single distributed trace will always link every step when messages execute minutes later or across many services. Persist durable correlation identifiers inside messages and business records so lookups still work after traces expire.

### 11.3. Alerting

Alerts should focus on actionable conditions:

- Request timeouts or error budget burn exceeding thresholds.
- Persistent dependency failures or circuit breakers staying open too long.
- Outbox containing aged unpublished records.
- Queue message age or processing lag exceeding deadlines.
- Continuously climbing consumer lag or DLQ counts exceeding thresholds.
- Workflows stuck in one state too long.
- Failed compensations or reconciliations.
- Unusual spikes in transaction rollbacks, deadlocks, or lock waits.

Every critical alert requires an owner, severity, dashboard, runbook, and recovery verification criteria. Alerting solely on queue depth or CPU without linking to impact creates noise or misses business failures.

## 12. Linking Boundaries to SLIs/SLOs

Each boundary may need its own SLI. Do not merge "accepted" and "completed" into a single percentage when the two states carry different commitments.

| Behavior | Boundary SLI | End-to-End SLI Possibly Needed |
|---|---|---|
| Synchronous API | Rate of requests returning contract-compliant results and latency | Rate of business completions when response does not cover full workflow |
| Async intake API | Rate of jobs durably accepted/persisted | Rate of jobs completing before deadline |
| Outbox relay | Event publish rate and pending record age | Time from commit until downstream observes change |
| Consumer | Rate of messages processed cleanly in local transaction | Rate of workflows finishing accurately and on time |
| Saga | Rate of workflows reaching valid terminal states | Completion duration, compensation rate, manual intervention rate |
| Data replication | Replication lag | Rate of reads observing sufficiently fresh data |

SLIs must define the denominator accurately. For example, a consumer processing success rate must not drop retry-exhausted messages from the denominator if those remain unfinished jobs. For deadline-bound workflows, include due jobs that never triggered or are stuck.

Choose SLOs according to business criticality and technical capability. An API may target low latency, whereas a reconciliation job may target finishing before a specific daily cutoff. Numbers and time windows must be agreed upon with the Product/Business Owner and measured using verified telemetry.

## 13. Decision Table: Synchronous, Asynchronous, and Transactions

| Criterion | Synchronous | Asynchronous | Transaction Question |
|---|---|---|---|
| Caller needs immediate result | Suitable | Suitable only if intake acknowledgment suffices | Which results must commit before responding? |
| Processing duration | Short, predictable | Long or variable | Will transactions remain open too long? |
| Burst traffic | Can exhaust request slots | Queues absorb within limits | Can write/lock resources sustain drain speed? |
| Retries | Caller/dependency need bounded retries | Broker/worker can redeliver | Are side effects idempotent? |
| Consistency | Can read outcomes immediately within chosen boundary | May expose intermediate / eventual consistency | Which invariants must stay atomic? |
| Coupling | Caller availability tied to callee | Producer and consumer decoupled in time | What if step N commits and N+1 fails? |
| Observability | Request latency/errors | Backlogs, age, completion, DLQ | Can transactions/workflows be traced? |
| Recovery | Retries/status queries or local rollback | Replay, DLQ, compensation, reconciliation | Can recovery avoid duplicate side effects? |

No single interaction style fits every situation. You can combine both: a synchronous API validates and accepts work, while asynchronous workers execute long-running steps. What matters is keeping contracts, states, transaction boundaries, and operational ownership clear on both sides.

## 14. End-to-End Example: Order Creation and Payment Processing

Suppose an e-commerce service accepts order creation requests. The system must persist orders, reserve stock, authorize payment, notify customers, and update order status.

One way to structure boundaries is:

1. Client calls `POST /orders` synchronously. The API validates the payload, idempotency key, and basic preconditions.
2. The API opens a database transaction, creates the order in `PENDING` state, writes an `OrderRequested` outbox event, and commits.
3. The API returns `202 Accepted` with `order_id` and a status polling URL. The contract clarifies the order is accepted—not yet paid or completed.
4. The outbox relay publishes the event. A consumer starts a saga to reserve inventory and authorize payment with the provider.
5. Each step updates state via local transactions; event IDs and idempotency keys guard retries.
6. Once all required steps succeed, the saga confirms the order and emits `OrderConfirmed`. If payment fails, the saga releases stock and transitions the order to failed or needs attention.
7. A worker sends notifications; notification failure need not reverse a confirmed order, though it requires separate retries and monitoring.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Order API
    participant D as Order DB + Outbox
    participant B as Broker
    participant W as Workflow Worker
    participant I as Inventory
    participant P as Payment Provider
    U->>A: POST /orders + idempotency key
    A->>D: Transaction: create pending order + outbox
    D-->>A: Commit
    A-->>U: 202 Accepted + order_id
    D->>B: Publish OrderRequested
    B->>W: Deliver event
    W->>I: Reserve inventory
    I-->>W: Reservation result
    W->>P: Authorize payment
    P-->>W: Payment result
    W->>D: Commit workflow/order state
    W-->>B: ACK after local commit
```

This diagram is conceptual; a real implementation may involve more databases, queues, or services. Reviewers must verify each call, schema, transaction, and owner against actual configuration.

Corresponding SLIs can include:

- Rate of valid requests accepted and durably stored.
- Rate of order-creation workflows finishing within the deadline.
- Rate of payments authorized per contract.
- Oldest event age in queues and oldest unpublished outbox record age.
- Consumer processing success rate and DLQ rate.
- Rate of orders whose final state matches payment/inventory outcomes after reconciliation.

If a client times out after the database commit, the same idempotency key enables looking up the already created order. If the relay publishes an event twice, consumer deduplication prevents duplicate stock reservations or payment authorizations. If the provider times out with an unknown outcome, the workflow moves to a query/reconciliation state before retrying. If notifications fail, orders still complete while notification alerts go to their separate owner.

## 15. Architectural Decisions to Record in Documentation

For each critical flow, store a structured record:

| Field | Content |
|---|---|
| `flow_id` | Business flow identifier |
| Purpose | Business outcome the flow must achieve |
| Initiator | User, API, scheduler, or producer |
| Steps | Ordered or parallel list of participating components |
| Communication mode | Sync, async, streaming, or batch per hop |
| Contract | API/event schema, version, and response/ACK semantics |
| State model | States, transitions, and terminal conditions |
| Transaction boundary | Datastore, data committed together, and required isolation |
| Consistency | Strong, eventual, read-your-writes, ordering requirements |
| Idempotency | Key, scope, retention, and deduplication mechanism |
| Retry / failure | Retryable errors, backoff, deadlines, DLQ, compensation |
| Capacity | Timeouts, concurrency, rates, queue limits, retention |
| Owner | Owners of service, API, events, data, and dependencies |
| Observability | SLIs, metrics, traces, logs, dashboards, alerts, runbooks |
| Recovery | Replay, reconciliation, rollback, or manual repair |

### 15.1. Reference YAML Template

```yaml
flow:
  id: ORDER-CREATION-001
  name: Create and confirm order
  owner: "[service owner]"
  initiator: customer_api
  steps:
    - id: accept-request
      mode: synchronous
      contract: "POST /orders"
      result: accepted_with_order_id
      transaction: order_db_create_order_and_outbox
    - id: publish-requested-event
      mode: asynchronous
      mechanism: transactional_outbox
      event: OrderRequested
    - id: reserve-and-authorize
      mode: asynchronous
      mechanism: saga
      idempotency: event_id_and_provider_idempotency_key
    - id: notify-customer
      mode: asynchronous
      retry_policy: bounded_exponential_backoff
  business_completion:
    state: CONFIRMED
    deadline: "[agreed business deadline]"
  consistency:
    order_state: strong_within_order_database
    downstream_views: eventual
  recovery:
    duplicate_event: inbox_deduplication
    publish_failure: outbox_retry_and_alert
    uncertain_payment: query_and_reconciliation
  observability:
    correlation_id: required
    sli: "[link to SLI definitions]"
    dashboard: "[link to dashboard]"
    runbook: "[link to runbook]"
```

This is a descriptive template, not runtime configuration. Replace placeholder values with actual contracts and mechanisms. Never store credentials, secrets, or personal data in documentation records.

## 16. Bringing Boundaries into the Operational Readiness Review

ORR must check whether the design operates cleanly under failures and whether evidence confirms the documented mechanisms actually work.

| Review Question | Evidence to Expect |
|---|---|
| Do synchronous boundaries have aligned timeouts and deadlines? | Client/gateway/service configs, dependency timeouts, traces, timeout tests |
| Do async APIs distinguish accepted vs. completed? | API contracts, state models, status endpoints, or callback contracts |
| Do queues have limits and backpressure? | Broker configs, retention, quotas, capacity tests, alerts |
| Do transaction boundaries protect invariants? | Schemas, transaction code/config, isolation levels, concurrency tests |
| Can database state and published events diverge? | Outbox design, relay monitoring, failure tests |
| Do consumers handle duplicates safely? | Inbox/deduplication design, idempotency tests, replay drills |
| Are retries bounded without amplifying load? | Retry policies, deadlines, jitter, circuit breakers, retry metrics |
| Do multi-step workflows handle partial failures? | Saga state models, compensation tests, manual recovery runbooks |
| Is eventual consistency explicitly accepted? | Business requirements, freshness SLIs, UI states, reconciliation |
| Is end-to-end tracing possible? | Correlation IDs, sample traces/logs, workflow dashboards |
| Can owners handle incidents? | Service catalogs, on-call, escalation, access permissions, runbooks |

Key test scenarios include: client timeout after commit, broker downtime, duplicate relay publish, consumer crash between commit and ACK, out-of-order messages, unknown provider outcomes, backlog spikes, and compensation failures. Results must state final data states, emitted alerts, recipients, and recovery steps.

If the design cannot guarantee data correctness or lacks ways to handle uncertain outcomes, this can be a launch-blocking risk. Accepting an exception requires authorized sign-off with mitigations, an owner, and an explicit expiration date.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `202` response as completion | Users think business work finished while workers have not run | Define accepted vs. completed and expose status contracts |
| Unbounded chains of synchronous calls | Latency and errors cascade; connections/threads exhaust | Enforce deadlines, timeouts, bulkheads, circuit breakers, hop caps |
| Holding database transactions open over network calls | Long locks, contention, transaction timeouts | Keep local transactions short; decouple long workflows |
| Updating database and publishing messages separately | Data and events can drift out of sync | Use transactional outbox or supported transaction integration |
| Assuming brokers provide end-to-end exactly-once | Side effects can still repeat in external systems | Enforce idempotency, inbox, reconciliation, and explicit semantic scopes |
| ACKing before committing data | Messages lost if consumer crashes | Commit local state before ACK per broker semantics |
| Infinite retries | Amplifies load and swells backlogs | Enforce retry budgets, deadlines, backoff, jitter, DLQ |
| Missing intermediate workflow states | Cannot tell if jobs are waiting, running, or stuck | Use state machines, timeouts, heartbeats, status queries |
| Untested saga compensations | Data stranded in partial states | Drill compensation failures and manual recovery |
| Measuring only queue depth | Misses aged messages and missed deadlines | Measure age, lag, completion, and oldest pending item |
| No reconciliation | Cross-system drift persists unnoticed | Add reconciliation jobs, owners, alerts, repair procedures |

## 18. Exit Criteria for Boundary Documentation

Documentation is ready for ORR when:

1. Critical business flows have diagrams from trigger to terminal state.
2. Every hop specifies communication mode, caller/callee, contract, and owner.
3. Intake acknowledgment responses are distinguished from business completion outcomes.
4. Transaction boundaries, co-committed data, and protected invariants are clearly documented.
5. Consistency, ordering, and freshness levels match business requirements.
6. Retries, timeouts, idempotency, duplicates, DLQs, and uncertain outcomes have explicit policies.
7. Multi-step workflows have state models, compensations, or reconciliation workflows.
8. Queues, workers, and dependencies have capacity bounds, backpressure, and alerting.
9. SLIs/SLOs reflect intake, completion, latency, lag, or correctness for the behaviors being protected.
10. Failure test evidence and runbooks exist for on-call engineers to recover safely.

When synchronous, asynchronous, and transaction boundaries are accurately defined, teams can predict where failures propagate, protect data under retries, and measure true business completion times. Clear documentation equips ORR reviewers to assess designs using evidence while aligning engineering and operations on ownership prior to production launch.
