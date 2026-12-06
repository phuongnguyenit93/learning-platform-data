# Asynchronous Models, Queues, and Event-Driven Communication

## 1. When an API Cannot Return the Final Result Immediately

An e-commerce application receives a request to create an order. After receiving the payload, the system still needs to check inventory, reserve stock, process payment, issue an invoice, and send notifications. If the API tries to finish every step before sending the HTTP response, wait times can grow long, one slow dependency will stall the entire request, and retries can trigger duplicate operations.

**Asynchronous** communication allows the sender and the processor **not to wait for each other to finish the work within the same call**. A request can be accepted, persisted for processing, and have its outcome delivered later via status polling, push notifications, webhooks, or events. It is a choice of **interaction model** in API design, not a data format.

Conceptual example:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Order API
    participant Q as Queue
    participant W as Worker
    participant DB as Database
    C->>API: POST /v1/order-requests
    API->>DB: Persist request + status
    API->>Q: Publish processing command (reliably)
    API-->>C: 202 Accepted + requestId/Location
    Q->>W: Deliver message
    W->>DB: Process business logic and store result
    W-->>Q: Ack after durable processing
    C->>API: GET /v1/order-requests/{requestId}
    API-->>C: completed / failed / processing
```

The illustrated model is **only safe** when recording the request and publishing the message use a mechanism that prevents data loss in between, such as a *transactional outbox*. Placing two arrows next to each other in a diagram does not automatically make them atomic.

In the `INTEGRATION_API_FUNDAMENTALS` module, the goal is not merely knowing how to use a message broker: an API designer must publish a **communication contract** that clearly states when a request is accepted, final outcomes, errors, redelivery behavior, ordering, security, performance, and each side's responsibilities.

## 2. Distinguishing Synchronous, Asynchronous, and Event-Driven

Three terms are frequently conflated:

| Concept | Core Idea | Example | Key Caveat |
| --- | --- | --- | --- |
| **Synchronous request–response** | Client waits for the operation's outcome within the same call. | `GET /products/42` returns `200` and JSON. | Exposed to dependency latency and timeouts. |
| **Asynchronous task processing** | Client submits a request, gets a tracking ID, and retrieves the outcome later. | `POST /exports` returns `202` and `Location` to check progress. | `202` does not mean "business success." |
| **Event-driven communication** | Producer publishes information about something that already happened; subscribers react per contract. | `OrderPaid` triggers the shipping service to begin fulfillment. | Events may arrive late, duplicated, or out of order depending on infrastructure. |

These dimensions can be **combined**. A system can use synchronous HTTP to accept a command, an asynchronous queue to execute it, and events to announce the outcome. An HTTP endpoint returning `202` does not have to use a message broker; the application may use a job scheduler or database as long as commitments are met. Conversely, an event consumer might make synchronous HTTP calls to enrich data during processing.

An important distinction: **asynchronous describes the timing relationship and waiting for a result**; **event-driven describes triggering work upon receiving notification of something that happened**. Event-driven systems often operate asynchronously, but these are two distinct design axes.

### 2.1. When to Use Each Model

- **Fast response, data needed right away:** reading product details, simple form validation → request–response is usually easiest to understand.
- **Long-running or resource-heavy tasks:** exporting reports, image processing, syncing thousands of records → asynchronous jobs and a status API.
- **One occurrence requiring independent reactions from multiple systems:** payment completion triggering inventory, invoicing, and notifications → publish/subscribe.
- **Need to absorb traffic bursts:** buffer tasks in a queue so workers process within capacity while controlling backlog.

Do not convert every API to asynchronous by default: users may need immediate confirmation, retry/deduplication complexity increases, and **immediate consistency becomes harder to guarantee**.

## 3. Core Components of a Messaging System

```mermaid
flowchart LR
    P["Producer"] -->|"publish"| B["Broker / Queue / Topic"]
    B -->|"deliver"| W1["Consumer / Worker A"]
    B -->|"deliver"| W2["Consumer / Worker B"]
    W1 --> D[("State / Side effects")]
    W2 --> D
```

- **Producer:** constructs and sends messages representing requests or events. The producer should follow the schema, attach identifiers, and report publication success only once the broker has confirmed at the required durability level.
- **Message:** the unit of exchange consisting of a payload and metadata such as `messageId`, `eventType`, `occurredAt`, `correlationId`, and `schemaVersion`. Field names and structure are defined by the contract.
- **Broker:** infrastructure that accepts, stores/routes, and delivers messages. "Queue" or "topic" has product-specific semantics; never assume all brokers behave identically.
- **Consumer/worker:** receives messages, checks preconditions, executes business logic, persists side effects, and acknowledges (`ack`) once safe conditions are met.
- **Dead-letter queue/topic (DLQ):** holds messages that could not be processed successfully after retry policies or due to permanent errors, supporting investigation and controlled reprocessing.

A broker may use **push delivery** (pushing to consumers) or **pull delivery** (consumers actively fetching). Some brokers support message retention and replay via offsets; others delete messages after acknowledgment or expiration. Exact guarantees regarding ack, durability, ordering, redelivery, and retention must come from the chosen technology and its actual configuration.

### 3.1. Queues and Pub/Sub Serve Different Purposes

A **queue with competing consumers** typically aims to have each unit of work processed by one worker from a pool at a time:

```text
Producer -> [Queue: generate-report]
                 |-> Worker A: report 001
                 |-> Worker B: report 002
                 |-> Worker C: report 003
```

Workers A/B/C share the load. If a worker fails to ack and the broker supports redelivery, the message may be delivered to another worker; **this does not guarantee each task runs only once**.

**Publish/subscribe (pub/sub)** allows multiple parties to receive the same event stream via independent subscriptions:

```mermaid
flowchart TB
    O["Order Service: OrderPaid"] --> T["Topic / Event Stream"]
    T --> S1["Inventory Subscriber"]
    T --> S2["Billing Subscriber"]
    T --> S3["Notification Subscriber"]
```

Here, each subscriber performs its own business action. If each service has a separate subscription or appropriately configured consumer group, all three can process `OrderPaid`. If all three workers share **one competing consumer group**, each message is typically delivered to only one member of that group at a time—failing to achieve the desired fan-out.

**Queue**, **topic**, **stream**, **partition**, and **consumer group** are related concepts, not synonyms. When choosing RabbitMQ, Kafka, cloud queue services, or another broker, verify the exact message path, replay behavior, and semantics of the selected product.

## 4. Command, Event, and Notification: Different Meanings

A message can represent either a **request to do something** or a **notice that something happened**.

| Kind | Meaning | Example Name | Question the Consumer Asks |
| --- | --- | --- | --- |
| **Command** | Requests a responsible party to perform an action. | `ReserveInventory` | "Must I execute this command; if it fails, how do I report back?" |
| **Event** | A business occurrence that happened according to the producer. | `InventoryReserved` | "How does this event affect my state or workflow?" |
| **Notification** | A notice or signal letting another party know something changed; may carry minimal data. | `OrderChanged` | "Do I need to fetch the latest state details?" |

`ReserveInventory` expresses **intent** and can be rejected. `InventoryReserved` is a **result event** confirming success. Never emit `InventoryReserved` *before* the reservation has been durably recorded.

Good event design:

- Names describe an action that already happened in the past tense, such as `OrderPaid` or `InvoiceIssued`.
- Payloads include entity IDs, an event ID, and necessary data per contract semantics.
- Avoid forcing consumers to know internal tables, ORM classes, or temporary internal states.
- Avoid naming an event after a specific consumer, such as `SendEmailNow`, when the real fact is `OrderPaid`.

An event can carry full state so subscribers need not call the producer back (*event-carried state transfer*), or carry only IDs requiring subscribers to query (*event notification*). Choose by balancing autonomy, freshness, message size, access permissions, and sensitive-data exposure.

## 5. Building a Trackable Asynchronous API

Suppose a partner submits a report-export request taking 2–5 minutes. An integration-friendly HTTP contract could look like:

**1. Submit the request:**

```http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.org
Content-Type: application/json
Idempotency-Key: export-tenant17-20261127-01

{
  "type": "monthly-revenue",
  "month": "2026-10"
}
```

**2. API confirms acceptance, not completion:**

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/report-jobs/JOB-817
Retry-After: 5

{
  "jobId": "JOB-817",
  "status": "queued",
  "statusUrl": "/v1/report-jobs/JOB-817"
}
```

Under HTTP semantics, `202 Accepted` means **accepted for processing** and the request might ultimately not be carried out. The `Location` header in the example is an API convention pointing to the status resource; `Retry-After` suggests when to check next, and its meaning should be documented in the contract (it does not promise completion in 5 seconds). HTTP itself does not guarantee that a `202` creates a durable message: that is an implementation responsibility.

**3. Client tracks progress:**

```http
GET /v1/report-jobs/JOB-817 HTTP/1.1
Host: reports.example.org
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "JOB-817",
  "status": "completed",
  "resultUrl": "/v1/report-jobs/JOB-817/result",
  "completedAt": "2026-11-27T09:40:00Z"
}
```

If processing fails, the status API can return `status: "failed"` with a business error code and retry guidance. **HTTP `200` on GET job status only means the status query succeeded**; it does not mean the job succeeded. Clients must inspect the status field.

A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> processing
    processing --> completed
    processing --> retrying: transient error
    retrying --> processing: retry
    processing --> failed: unrecoverable error
    retrying --> failed: limit reached
    queued --> cancelled: cancelled per contract
    processing --> cancelled: only if safely supported
    completed --> [*]
    failed --> [*]
    cancelled --> [*]
```

This is a **sample state pattern**, not a mandatory standard. The API must define valid transitions, cancellation permissions, result retrieval, job retention period, result deletion timing, and what is returned once a `jobId` expires.

### 5.1. How Does the Client Receive the Result?

| Method | Strengths | Limitations |
| --- | --- | --- |
| **Polling GET status** | Easy to integrate when clients only support outbound HTTP. | Generates repeated requests; needs intervals, backoff, and rate limits. |
| **Webhook callback** | Producer actively notifies when results are ready. | Receiver needs a public endpoint and signature verification; requires retry/deduplication. |
| **SSE/WebSocket** | Well suited for near-real-time UI updates. | Requires managing long-lived connections, resume, authentication, and disconnects. |
| **Message/event subscription** | Fits backends already using brokers; reduces direct coupling. | Receiver needs consumer infrastructure and schema/offset management. |

Choose the channel matching partner capabilities; never assume a webhook arrives exactly once or arrives before the client queries the result itself.

## 6. Delivery Semantics: Ack Does Not Mean Exactly-Once Processing

Three common concepts:

| Delivery Level | Simple Description | Consequence for Consumer |
| --- | --- | --- |
| **At-most-once** | The broker/delivery mechanism does not automatically resend after certain failures. | Processing may be lost; typically reduces duplicates. |
| **At-least-once** | Messages are redelivered until ack conditions or retry limits are reached. | Consumers must tolerate duplicate messages; duplicates can occur. |
| **Exactly-once** | Some systems provide single processing/recording guarantees within a **very specific scope**. | Never assume it automatically covers external databases, email, payments, or HTTP calls outside the broker. |

An important example with at-least-once:

```text
1. Broker delivers message M-100 to worker.
2. Worker writes "paid" status to database.
3. Worker crashes before sending ack.
4. Broker redelivers M-100.
5. Without duplicate checks, worker may execute the business effect a second time.
```

That is why **acking after durable side effects** reduces the risk of losing work, while simultaneously introducing the possibility of duplicate processing. If you ack **before** durable processing, a worker crash marks the message complete even though no outcome exists. Ack ordering must be designed alongside data durability.

A broker may advertise "exactly-once processing" for an internal transactional pipeline; if the handler also calls an external payment gateway, that guarantee **does not automatically extend** to the payment gateway. Integration design must explicitly define transaction boundaries and duplicate protection for external effects.

### 6.1. Idempotency: The Key to Handling Redeliveries

An **idempotent** operation is one that, when applied multiple times, produces the **same final business effect as applying it once**, within the scope defined by the contract. For instance, "set order status to paid" can be idempotent; "add 100 loyalty points" is not idempotent if every retry adds another 100.

Conceptual SQL example of a deduplication table:

```sql
BEGIN;

-- event_id has a UNIQUE constraint.
INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('loyalty-service', 'EVT-100')
ON CONFLICT DO NOTHING;

-- Award points ONLY IF the INSERT actually created a new row.
-- Update points and insert into processed_messages in the same transaction.

COMMIT;
```

The `UNIQUE (consumer_name, event_id)` constraint within the same transaction is the critical part. The snippet illustrates the mechanism without showing the specific point-update query; an implementation must not award points if the `INSERT` created no new row. If the side effect is sending email or calling a payment gateway, use another appropriate mechanism, such as an **idempotency key supported by the target service** or a workflow tracking completed effects.

**Distinguish two keys:** `messageId` detects redelivery of the same message, whereas `businessOperationId` or `Idempotency-Key` can deduplicate **equivalent business requests** sent under different message IDs. Pick the key matching the deduplication scope.

## 7. Ordering, Partitioning, and Eventual Consistency

Queue-based communication typically makes a system **eventually consistent**: the event producer has confirmed a change, while other projections or subscribers update later. This does not mean data can be "arbitrarily wrong"; bounds and workflow-appropriate handling are required.

Order lifecycle example:

```text
OrderCreated(orderId=O-19, version=1)
OrderPaid(orderId=O-19, version=2)
OrderCancelled(orderId=O-19, version=3)
```

If `OrderCancelled` reaches a consumer before `OrderPaid`, blindly updating state in arrival order can leave the order marked "paid" after cancellation. Some brokers preserve ordering **within a partition or message group**, but do not automatically guarantee global ordering across the whole system.

Ways to handle this:

- Choose a **partition/message-group key by aggregate ID**, such as `orderId`, when per-order ordering is needed and the broker supports it.
- Include `aggregateVersion` or a business sequence number in events so consumers can detect stale, duplicate, or missing events.
- Apply conditional version updates on projections; if `v3` arrives while `v2` is missing, apply a wait policy, query a snapshot, or route to retry.
- Design operations with state preconditions. Never assume events always arrive in order or on time.

**Example:** if a projection only transitions from version `n` to `n+1`, an event with version less than or equal to the current version can be ignored after validation; a version gap requires a gap-filling strategy rather than overwriting blindly.

### 7.1. Replaying Is Not the Same as First-Time Processing

A streaming system can replay historical events to rebuild state. **Never automatically re-send emails, re-charge payments, or trigger external webhooks during a replay**, unless explicit controls are in place. Separate handlers used to **build projections from events** from handlers performing **irreversible side effects**. Retention, offsets, snapshots, and event versioning all govern long-term replayability.

## 8. Reducing Message Loss with a Transactional Outbox

A common mistake when producing events:

```text
1. Write order to database -> COMMIT succeeds.
2. Publish OrderCreated to broker -> network failure.
3. Order exists, yet other systems have no idea a new order was created.
```

Reversing the order does not fully solve it: publishing first and committing afterward—if the commit fails—can emit an event for an order that never existed. Two independent storage systems **do not become one transaction merely by calling them sequentially**.

The **transactional outbox** pattern writes the business change and an event record in the **same single-database transaction**; a relay or CDC process later publishes events from the outbox to the broker:

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction: order + outbox"]
    TX --> DB[("Orders DB / Outbox")]
    DB --> RELAY["Outbox Relay / CDC"]
    RELAY --> BROKER["Event Broker"]
    BROKER --> C["Idempotent consumer"]
```

Conceptual SQL example:

```sql
BEGIN;

INSERT INTO orders (id, status)
VALUES ('O-19', 'created');

INSERT INTO outbox_events (id, event_type, aggregate_id, payload)
VALUES (
  'EVT-19',
  'OrderCreated',
  'O-19',
  '{"orderId":"O-19","version":1}'
);

COMMIT;
```

The relay publishes `EVT-19`, then marks it published after broker confirmation. The relay can crash after publishing but before marking it published, resulting in **re-publication**. Therefore, an outbox reduces lost events, but **consumers still need idempotency**. You must also design relay retries, backlog monitoring, cleanup of old records, and per-aggregate publish ordering where needed.

A complementary consumer-side pattern is an **inbox/deduplication table** recording processed messages inside the consumer's business transaction. Outbox on the producer and inbox/idempotency on the consumer address two different sides of reliability.

## 9. Retries, Backoff, DLQs, and Overload Protection

Brokers may redeliver messages due to network errors, consumer crashes, timeouts, or transient errors in downstream dependencies. Consumers must **classify errors** before retrying.

| Error | Example | Handling Approach |
| --- | --- | --- |
| **Transient** | Database timeout, dependency returns `503`. | Bounded retries with exponential backoff and jitter. |
| **Rate limit** | Downstream returns `429`. | Reduce concurrency, honor `Retry-After` if present, apply backpressure. |
| **Invalid data/contract** | Message missing required fields or malformed schema. | Do not retry endlessly; route to an error channel, alert, and fix data or consumer. |
| **Business conflict as final outcome** | Insufficient stock, legitimate payment decline. | Persist business failure state; do not treat as a system error to retry forever. |
| **Unknown error** | Handler bug introduced after deployment. | Cap retries, route to DLQ/alert, investigate; reprocess only when safe. |

**Exponential backoff** increases wait time between attempts—for example 1s, 2s, 4s, 8s (up to a cap)—combined with **jitter** so multiple workers do not retry at the exact same instant. These numbers are purely illustrative, not universal defaults.

Pitfalls to avoid:

- **Poison message:** the same message always fails; immediate infinite retries clog the queue.
- **Retry storm:** an overloaded downstream receives waves of repeated calls from many consumers.
- **DLQ as an unmonitored "trash bin":** messages land in the DLQ with no owner, alerts, triage process, or replay plan.
- **Replay without idempotency:** fixing a bug and replaying the DLQ causes duplicate business effects.
- **Ignoring expiration:** an expired order task still gets executed by a worker hours later if deadlines/business validity are not checked.

### 9.1. Backpressure and Scaling Consumers

If producers emit 10,000 messages/minute while workers process 2,000 messages/minute, the backlog will grow steadily. A queue provides a **temporary buffer**, not infinite processing capacity. Monitor and define:

- Ingress/egress rates, backlog depth, and **oldest message age**.
- Max concurrency, worker count, partition count, connection pools, and downstream load.
- Retry rate, DLQ rate, message size limits, and retention.
- Admission control/rate-limiting policies when the system is saturated.

Adding workers does not always increase throughput: it may simply increase resource contention or exceed a partner's rate limit. If sustained inflow exceeds capacity, you must increase real processing capacity or shed/throttle traffic per policy.

## 10. Sagas: Coordinating Multi-Step Workflows Without a Global Transaction

When a workflow spans multiple independent services, do not assume all operations can be wrapped in a single shared database transaction. A **saga** coordinates business steps and **compensating actions** when a later step fails.

Example order flow:

```mermaid
flowchart TD
    A["Create Pending order"] --> B["Reserve inventory"]
    B --> C{"Reservation succeeded?"}
    C -->|No| D["Order Failed / out of stock"]
    C -->|Yes| E["Process payment"]
    E --> F{"Payment succeeded?"}
    F -->|Yes| G["Order Confirmed"]
    F -->|No| H["Issue release-reservation command"]
    H --> I["Order Failed / reconcile if compensation fails"]
```

Two coordination styles exist:

- **Choreography:** each service reacts to events and emits new events; eliminates a central coordinator, though long flows become harder to observe.
- **Orchestration:** a coordinator decides the next step, timeouts, retries, and compensations; makes overall progress easier to see, though orchestrator reliability must be protected.

Compensation **is not an ACID rollback**. For example, a sent email cannot be reliably "unsent"; a captured payment may require a refund with its own delay and business rules. Any step can be re-invoked, so transaction IDs, state tracking, idempotency, and reconciliation logs are essential.

Sagas fit when **a single business transaction spans multiple services**; not every queue-based system needs a saga.

## 11. Event Contracts: Schemas, Versioning, and Compatibility

Every published event is part of an integration interface that can outlive the producer's current code. Example JSON envelope carrying event details:

```json
{
  "eventId": "EVT-20261127-00019",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "occurredAt": "2026-11-27T09:00:00Z",
  "aggregateId": "O-19",
  "aggregateVersion": 2,
  "correlationId": "REQ-817",
  "data": {
    "orderId": "O-19",
    "paymentId": "PAY-91",
    "currency": "VND",
    "paidAmount": 125000
  }
}
```

This is an **illustrative application-defined schema**. It does not automatically conform to CloudEvents. If you choose [CloudEvents](https://cloudevents.io/), use its standardized attributes such as `id`, `source`, `specversion`, `type`, `time`, and the corresponding format/transport bindings. **AsyncAPI** specifications can document channels, messages, operations, and schemas for asynchronous communication.

An event contract must specify:

| Category | What to Clarify |
| --- | --- |
| **Identity and semantics** | Event type, `eventId`, `aggregateId`, what "happened" means, and emission boundary. |
| **Timing** | Whether `occurredAt` is business event time or producer publish time; clocks may skew. |
| **Schema** | Required/optional fields, enums, nullability, units, date formats, and extension rules. |
| **Delivery** | Where to subscribe, delivery guarantee, ordering scope, retention, replay, and expected maximum lag. |
| **Failures** | Retries, DLQs, poison messages, remediation, and reprocessing support. |
| **Security** | Publish/consume permissions, encryption, authenticity, sensitive-data classification, and retention. |
| **Versioning** | Who owns the schema, which changes are compatible, and how long old readers are supported. |

### 11.1. Compatible Changes Are More Than Adding Fields

Adding an optional field is usually **more compatible** if consumers ignore unknown fields. However, a consumer using a strict schema validator may still fail. Changing `paidAmount` from integer to string, changing currency units, removing an event type, or shifting the meaning of "paid" from *authorized* to *captured* can all break systems even when JSON still parses.

Practical practices: define schema-evolution rules, check compatibility in CI, run consumer-driven contract tests, introduce a new event version for major changes, and maintain a transition window. **Do not let consumers depend directly on internal CDC table layouts** as if they were a stable API, unless explicitly agreed as the contract.

### 11.2. Event Naming and Domain Boundaries

Events published outside a business domain (integration events) generally need higher stability than a service's internal events. Emit events after business data commits or via an outbox. Avoid emitting raw database column-change events like `CustomerPhoneColumnChanged` that force subscribers to understand internal storage structure.

## 12. Security for Queues, Events, and Webhooks

Asynchronous models are not exempt from API security requirements:

1. **Authentication and authorization:** which topics can a producer publish to, which event types can a consumer subscribe to, and does a webhook receiver verify sender identity?
2. **Payload protection:** use transport encryption as required, encrypt sensitive data at rest, and minimize personal data and tokens in messages.
3. **Webhook signatures:** verify signatures over exact bytes/payload per agreed format, check timestamps, and prevent replay using event IDs or nonces with appropriate retention.
4. **Data minimization and retention:** brokers, DLQs, logs, traces, and event copies can retain data longer than intended; enforce matching retention and access controls.
5. **Never trust external input:** validate schemas, sizes, formats, and business permissions; never turn payloads into unvalidated commands or uncontrolled fetch URLs.
6. **Secret management:** broker credentials, webhook signing keys, and tokens need secure storage/rotation and must never appear in events or logs.

For example, a webhook receiver should return `2xx` **only after durably persisting** the event or a job to process it (per contract). If the receiver returns `2xx` before ensuring the message is saved, the provider considers it delivered even if the receiver crashes and loses it. If it returns an error after processing but before the response reaches the producer, the producer may retry—requiring idempotency.

## 13. Operations, Observability, and Communication Quality

In synchronous systems, a request trace crosses services close together in time. With queues and events, execution spans multiple processes and may take minutes. Steps must therefore be linked via **correlation IDs** and message metadata.

| Observability Signal | Operational Meaning |
| --- | --- |
| Publish success/failure | Did the producer actually write the message to the broker as committed? |
| Queue depth / lag / oldest age | How large is the backlog and how delayed is processing? |
| Processing time, end-to-end latency | How long from request receipt to completion? |
| Retry/redelivery count | Are transient errors or handler bugs causing repeated processing? |
| DLQ count and message age | Is there stuck work requiring intervention? |
| Consumer throughput and error rate | Processing capacity relative to ingress load and failure rate. |
| Outbox lag, relay failures | Are committed events stuck waiting to reach the broker? |
| Idempotency conflict / duplicate count | Are duplicate messages being blocked according to contract? |

A trace can link `requestId=REQ-817`, `jobId=JOB-817`, `eventId=EVT-...`, and `correlationId=REQ-817`. Do not reuse a single ID for unrelated concepts if their meanings differ; preserve relationships so you can trace root cause and outcome.

Performance commitments should state **end-to-end latency** at percentiles such as p95/p99, rather than just broker-publish latency. For example, an internal objective such as "95% of small reports complete within 2 minutes of acceptance at up to N jobs/minute" is measurable; actual numbers must come from system capacity and business needs, not assumed simply because a queue exists.

Reliability also requires **reconciliation**: periodically detecting orders accepted whose jobs never transitioned, outbox events never published, unhandled DLQ items, and published jobs that no subscriber completed. Never rely solely on "the message was sent successfully."

## 14. Designing an End-to-End Asynchronous Integration

### 14.1. Scenario: Accepting Orders via API

Partners submit orders; the system handles inventory and payment and delivers final status. Proposed contract:

```text
POST /v1/order-requests                 -> 202 + requestId
GET  /v1/order-requests/{requestId}     -> queued | processing | completed | failed
GET  /v1/orders/{orderId}               -> successfully created order
Event OrderConfirmed                    -> subscribers receive success outcome
Event OrderRejected                     -> subscribers receive rejection outcome
```

Decisions to align on before coding:

1. **Ingestion:** run basic validation before returning `202`, persist the request durably, and prevent duplicates via `Idempotency-Key` or business ID.
2. **Processing:** use a job record and reliable queue/relay; define the state owner, retries, deadlines, and concurrency limits.
3. **Business logic:** if out of stock, record `failed` with `reasonCode=OUT_OF_STOCK`; for infrastructure errors, retry per policy and expose transparent status.
4. **Event emission:** emit `OrderConfirmed` only after the confirmed state is durably persisted; use an outbox if database transactions and the broker are separate.
5. **Notifications:** subscribers must be idempotent by event ID/operation ID; define rules for duplicates and ordering when one order emits multiple events.
6. **Recovery:** implement DLQs, backlog alerts, reconciliation, and safe reprocessing.
7. **Compatibility:** version schemas and API docs; publish terminal states, status retention windows, security, and rate limits.

**You do not need** every component on day one. For a low volume of internal reports, a job table + background worker + polling may suffice. For event streams consumed independently by many systems, pub/sub and a schema registry/AsyncAPI add real value. Match complexity to load and commitments.

### 14.2. Interaction Model Selection Table

| Primary Requirement | Typical Pattern | Key Decision Question |
| --- | --- | --- |
| Need data immediately to display | Synchronous HTTP | Can it meet timeouts and SLOs? |
| Long task, result returned later | HTTP `202` + job status | Who stores state and how does the client fetch the result? |
| Distribute independent work evenly | Queue + competing consumers | Is each job idempotent and is backlog controlled? |
| Multiple parties react to the same event | Pub/sub or event stream | Does each subscriber have an independent subscription? |
| Rebuild projections from history | Event log with suitable retention/replay | How are schemas, offsets, versions, and replay side effects handled? |
| Multi-service workflow with compensation | Saga | Who coordinates, how is compensation handled on failure, and how is it reconciled? |

## 15. Practice Exercises and Answers

**Exercise 1 – Synchronous or asynchronous?** A video-creation API takes several minutes to render. Users who close and reopen their browser must still see status. Propose two HTTP endpoints, the acceptance status, and how to determine the final result.

**Exercise 2 – Queue or pub/sub?** Three image-processing workers share the same logic, while three independent services (billing, analytics, notification) all need to know about `InvoicePaid`. Which model should each scenario use, and why?

**Exercise 3 – Ack and redelivery.** A consumer deducts 100 points from an account and crashes before acking. The broker redelivers the same event. How do you prevent deducting 200 points? What happens if you ack before deducting points?

**Exercise 4 – DB write and publish.** A service updates an order in the DB successfully, but the broker is unreachable. If the code simply calls `commit()` then `publish()`, what is the risk? Propose a mechanism to close this gap.

**Exercise 5 – Event ordering.** A consumer receives `OrderCancelled(version=3)` before `OrderPaid(version=2)`. Should it overwrite state blindly in arrival order? State conditions for handling this accurately.

**Exercise 6 – Schema change.** A producer changes `paidAmount` from an integer in VND to a string representing USD while keeping the same event type and schema version. Why is this dangerous even though the JSON remains valid?

<details>
<summary>Suggested Answers</summary>

1. `POST /v1/video-jobs` returns `202 Accepted` with `jobId` and `Location`; `GET /v1/video-jobs/{jobId}` returns `queued/processing/completed/failed`. The video result is only ready when status is `completed`, providing a download URL and access expiration per contract.
2. Three workers performing the same kind of task → queue with competing consumers to share load. Three independent services all needing `InvoicePaid` → pub/sub with an independent subscription or consumer group per service.
3. Enforce a unique constraint on `(consumer, event_id)` and record the processed entry in the same transaction as deducting points; if already processed, ack without deducting again. Acking before the transaction commits risks losing work if the worker crashes.
4. The order commits while the event goes unpublished, causing subscribers to miss it. Use a transactional outbox written in the same transaction as the order and published later by a relay; consumers stay idempotent because the relay may redeliver.
5. Never update blindly in arrival order. Define a state machine, version/ordering scope, reject or ignore older events, handle version gaps, or rebuild from the authoritative source. Correctness also depends on cancellation vs. payment semantics.
6. Keeping the same field name while changing type, unit, and meaning causes parsing failures or wrong financial calculations. Manage schemas/versions, migrations, consumer tests, and explicit event contracts.

</details>

## 16. Takeaways and References

Principles to uphold throughout integration API design:

- **Asynchronous separates acceptance time from completion time.** Returning `202` is not a guarantee of business success.
- **Queues distribute work; pub/sub fans out events.** Configure subscriptions/consumer groups to match your goal.
- **Messages can be duplicated, delayed, and reordered.** Design idempotency, ordering scope, deadlines, and replay into the contract from the start.
- **Outbox bridges the DB–broker gap; inbox/dedup protects the consumer.** Never mistake broker ack for a transaction spanning multiple systems.
- **Reliability is an end-to-end outcome.** Measure backlog, latency, retries, DLQs, reconciliation, and business processing state.
- **Events are also API contracts.** They require schemas, versioning, semantics, security policies, and compatibility just like HTTP APIs.

Reference materials:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics, `202 Accepted`, `429`, `503`, and `Retry-After`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error representation for HTTP APIs.
- [CloudEvents Specification](https://github.com/cloudevents/spec): standardized event context/schema for interoperability.
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest): contract specification for events, messages, channels, and asynchronous operations.
- [Enterprise Integration Patterns](https://www.enterpriseintegrationpatterns.com/): patterns including Message Channel, Publish–Subscribe Channel, Dead Letter Channel, Idempotent Receiver, and Process Manager.

**Closing question:** If the same message arrives twice, arrives two hours late, or arrives out of order, does your system still produce **exactly one valid business outcome**, report status clearly, and recover cleanly? The answer tells you whether your asynchronous model is ready for real integration.
