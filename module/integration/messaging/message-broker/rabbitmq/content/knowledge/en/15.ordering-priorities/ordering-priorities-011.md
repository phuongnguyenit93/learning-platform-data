# Sequence Numbers and Handling Out-of-Order Messages

**Chapter:** Ordering and Priorities  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Building asynchronous messaging systems with RabbitMQ, exchanges, queues, bindings, routing, and send/receive via Java or Spring AMQP; covering publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

An order service emits consecutive events for the same order:

```text
Order O-1001
  version=1  → OrderCreated
  version=2  → OrderPaid
  version=3  → OrderCancelled
```

Suppose the application receives `OrderCancelled(version=3)` before `OrderPaid(version=2)`. If the handler updates order status on a "whichever message arrives first writes last" basis, the order can revert from `CANCELLED` back to `PAID`—a severe business bug. Durable queues, publisher confirms, and manual consumer ACKs **do not automatically prevent** this.

One approach is attaching a **sequence number** to each event for the same business entity, while consumers compare it against the last processed version:

- **Next version:** process normally.
- **Older or duplicate version:** verify idempotency and skip repeated side effects.
- **Skipped version:** detect a *gap*, withholding side effects that depend on missing events.

> **Core point:** RabbitMQ guarantees ordering **within appropriate protocol boundaries**, yet **business sequence numbers** must be defined and verified by the application. Delivery tags, publisher confirm sequences, and timestamps cannot substitute for an order or account version.

This lesson guides you through building criteria to detect out-of-order messages, handling gaps and duplicates, choosing durable storage, writing Java/Spring AMQP code, fault testing, and creating an operations runbook.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **business sequence/aggregate version**, producer-local sequence, publisher confirm sequence, consumer delivery tag, and stream offset.
2. Identify the unit requiring ordering: system-wide, per queue, per topic, or **per `aggregateId`**.
3. Design a message envelope carrying `eventId`, `aggregateId`, `aggregateVersion`, `eventType`, and schema version.
4. Allocate business versions **under contention control** inside a database transaction.
5. Implement `incomingVersion == lastAppliedVersion + 1` checks classifying **NEXT / DUPLICATE_OR_STALE / GAP / CONFLICT**.
6. Explain why ACKing a gapped message buffered **only in RAM** risks losing work if the consumer crashes.
7. Design a **durable inbox** persisting messages prior to ACK, then applying contiguous versions sequentially.
8. Distinguish permanent schema errors from recoverable gaps; avoid infinite `requeue=true`.
9. Run a Java RabbitMQ lab with intentionally out-of-order input `1,3,2,2,5,4,6` and verify business apply order `1..6`.
10. Structure Spring AMQP listeners to ACK after durable commit and configure retry/DLQ policies.
11. Evaluate the roles of Single Active Consumer, prefetch, sharding, outbox, and competing consumers.
12. Build a test suite covering duplicate publishes, redeliveries, missing versions, timeouts, poison messages, and multi-instance races.

## 2. Why Can Messages Arrive Out of Business Order?

Under basic conditions, RabbitMQ enqueues messages published **sequentially on one channel** in publish order at target queues. However, multiple producers/channels can interleave; priority, competing consumers, requeues, and other features can change observed processing order. <https://www.rabbitmq.com/docs/queues>

```mermaid
flowchart LR
    A["Order API<br/>v1 Created"] --> C1["Channel A"]
    B["Payment Worker<br/>v2 Paid"] --> C2["Channel B"]
    D["Cancellation Worker<br/>v3 Cancelled"] --> C3["Channel C"]
    C1 --> Q[("orders.events")]
    C2 --> Q
    C3 --> Q
    Q --> Consumer["Order projection consumer"]
    Consumer --> DB[("Business state")]
```

A valid schedule when multiple channels publish independently:

```text
Business order:   v1 → v2 → v3
Publish arrival:  v1 → v3 → v2
Queue enqueue:    v1 → v3 → v2
Consumer receive: v1 → v3 → v2
```

RabbitMQ did not "sort wrong" here: **the emission sources did not serialize business versions into a single sequential publish stream**.

Even when a queue enqueues `v1,v2,v3`, two consumers can finish out of order:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Projection DB

    Q->>C1: Deliver v1
    Q->>C2: Deliver v2
    C2->>DB: Fast commit v2
    C1->>DB: Slow commit v1
    Note over DB: Without version checks,<br/>state can be overwritten backward
```

### 2.1. Causes to Distinguish

| Cause | Where | Symptom | How Sequence Checker Helps |
|---|---|---|---|
| Multiple producer channels | Publish/enqueue | v3 enqueued before v2 | Detects gap, holds v3 |
| Multiple active consumers | Delivery/processing | v2 commits before v1 | Row lock/CAS version blocks backward write |
| Async handler in executor | Processing | Future v3 completes before v2 | Applies under version lock |
| `basic.nack` requeue | Redelivery | Old message reappears | Idempotency and stale detection |
| Publisher retry after lost confirm | New publish attempt | Two copies sharing eventId/version | Deduplicates by eventId and version |
| Message priority | Delivery | High-priority message overtakes older one | Version check avoids relying on strict FIFO |
| TTL/overflow/DLX | Retention | Entire version missing | Gap timeout and recovery workflow |
| Parallel outbox relays | Emission source | v2 sent before v1 | Claim/partition cleanly by key |
| Resizing sharded queues | Routing | v2 and v3 hit different shards | Version gate and migration plan |

Never blame every out-of-order case on the same root cause. A **gap** signals a missing business invariant at delivery time; it **does not prove** the broker lost a message.

## 3. Five Numbers Often Mistaken for a "Sequence"

### 3.1. Business Sequence / Aggregate Version

Issued by the **application** within a business scope like `orderId=O-1001`. If business order is v1 → v2 → v3, consumers should apply them in version order.

```json
{
  "eventId": "evt-order-1001-v3",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 3,
  "eventType": "OrderCancelled"
}
```

`aggregateVersion=3` **does not mean** this is the third message in the entire RabbitMQ cluster. It means it is the third version **in the sequence defined for O-1001**.

### 3.2. Producer-Local Sequence

A process might emit `producerId=orders-api-3` and `producerSeq=1087`. This helps debug a single producer instance's emission order; it resets on restart or differs across pods.

**Never use `producerSeq` as an aggregate version if multiple producers can update that aggregate.**

### 3.3. Publisher-Confirm Publish Sequence

After calling `channel.confirmSelect()`, Java client exposes `getNextPublishSeqNo()` for the next sequence number on **that channel**:

```java
channel.confirmSelect();
long nextPublishSeqNo = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, props, body);
```

This sequence number:

- Starts fresh per **confirm-mode channel**.
- Maps broker ACK/NACKs to publish attempts.
- Can appear as `seq=1` on many different channels.
- Never describes `aggregateVersion` or processing order.
- Does not survive opening a new channel on reconnect/retry.

Publisher ACK confirms broker acceptance of a publish, **not** consumer processing. <https://www.rabbitmq.com/docs/confirms>

### 3.4. Consumer Delivery Tag

An AMQP 0-9-1 delivery includes `deliveryTag`:

```java
long deliveryTag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(deliveryTag, false);
```

This tag only ACKs/NACKs/rejects **that exact delivery on the receiving channel**. Redeliveries can receive a **new delivery tag**, and two channels can both observe tag 1.

**Never store delivery tags in the database as business sequence.** ACKing on the wrong channel causes `PRECONDITION_FAILED - unknown delivery tag`.

### 3.5. RabbitMQ Stream Offset

RabbitMQ Streams are append-only logs; offsets mark positions **in the stream** to support replay. An offset is stream append order, **not automatically causal order** across two producers updating the same `orderId`.

When long-term replay or log-style consumption is required, streams are a strong option, yet business versions and partition keys are still required. <https://www.rabbitmq.com/docs/streams>

### 3.6. Comparison Table

| ID/Number Type | Who Allocates? | Scope | Survives Reconnect? | Used For |
|---|---|---|---|---|
| `aggregateVersion` | Business source/DB | One business aggregate/partition | **Yes** if transaction is durable | Verifying business order |
| `eventId` | Application | One logical event | **Yes**, kept stable across retries | Idempotency |
| `publishAttemptId` | Publisher | One send attempt | Can be logged | Tracing retries |
| Publisher sequence | Client channel confirm mode | One publishing channel | Not durable across channels | Correlating confirms |
| Delivery tag | Broker receiving channel | One consumer channel | **No** | ACK/NACK |
| `redelivered` flag | Broker | One delivery attempt | Varies by attempt | Redelivery hint, not a counter |
| Stream offset | RabbitMQ stream | One stream/partition | Yes per retention | Re-reading / log position |
| `occurredAt` | Producer clock | Timestamp | Present in payload | Auditing, not an absolute order oracle |

## 4. Define Sequence Scope Before Writing Code

A sequence is meaningful only once you answer:

1. **Per which entity?** `orderId`, `accountId`, `deviceId`, or a global projection?
2. **Who is authorized to issue the next number?** A database transaction, a sequencer service, or a single log source?
3. **Where does it start?** Version 0 means no events yet and version 1 is first, or another starting value?
4. **Are intentional gaps allowed?** Some sequences skip numbers on transaction rollbacks or event filtering.
5. **When does version increment?** On business state commit, not when the consumer receives the message.
6. **If multiple writers emit events, how are they synchronized?** Locks, optimistic concurrency, or a coordinated sequencer.
7. **During backfill/replay, what is the source of truth?** Committed versions and state, not queue read time.

Contrasting example:

```text
Order O-1001:    1,2,3,4
Order O-1002:    1,2

Global queue arrival:
  O-1002/v1, O-1001/v1, O-1001/v2,
  O-1002/v2, O-1001/v3, O-1001/v4
```

This is completely valid if ordering is scoped **per `orderId`**. Never flag a gap on O-1001 just because O-1002/v2 arrived.

### 4.1. Contiguous Sequences vs. Sequences with Valid Gaps

The `v == last+1` rule holds only when the source promises **contiguous versions for every event required by this consumer**.

If the app filters out certain events before sending, or a subscription receives only two of five aggregate events, a consumer may legitimately see `1,3,5` with no message loss. In that case:

- Define a **per-subscription/per-projection sequence**, or
- Emit no-op cursor-advancing events for filtered transitions, or
- Include `previousVersion`/`causationVersion` for explicit linking, or
- Switch to "any version newer than current may apply" **only if domain logic genuinely permits**.

**Never enforce contiguous sequences when the producer's contract does not guarantee them.**

### 4.2. Multi-Tenant and Multi-Stream Systems

If event IDs or order IDs can collide across tenants, include tenant in the key:

```text
orderingKey = (tenantId, aggregateType, aggregateId)
sequence    = aggregateVersion within orderingKey
```

Enforce matching DB constraints. Never merge two tenants' orders merely because both happen to be `orderId` `"1001"`.

## 5. Message Envelopes Carrying Enough Info to Detect Disorder

Illustrative contract:

```json
{
  "eventId": "evt-8b26b3bd",
  "tenantId": "tenant-a",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 3,
  "eventType": "OrderCancelled",
  "schemaVersion": 2,
  "occurredAt": "2026-11-28T08:35:00Z",
  "producer": "order-service",
  "causationId": "cmd-cancel-9912",
  "payload": {
    "reason": "customer_request"
  }
}
```

Field meanings:

| Field | Purpose | Validation Rule |
|---|---|---|
| `eventId` | Idempotency/tracing per logical event | Required, stable across retries |
| `tenantId` | Tenant isolation/key scope | Required in multi-tenant systems |
| `aggregateType` | Distinguishes Order/Account/... | Validated enum/string |
| `aggregateId` | Key identifying the sequence | Non-empty |
| `aggregateVersion` | Per-aggregate ascending version | Positive integer per contract |
| `eventType` | Business state transition | Within supported schema |
| `schemaVersion` | Selects deserializer/adapter | Handle unsupported versions cleanly |
| `occurredAt` | Audit/occurrence timestamp | Never use as an ordering oracle |
| `causationId` | Causal trace linking | Does not replace `aggregateVersion` |
| `payload` | Business data | Validate types and size bounds |

In AMQP properties, you can set `messageId=eventId` and `contentType=application/json`. However, **RabbitMQ does not automatically deduplicate by `messageId`** and does not enforce business ordering from a version header.

### 5.1. Envelope Version Is a Contract, Not a UI Counter

Dashboards display queue length, consumer count, and publisher confirm sequences, yet **never** rely on those metrics to infer an event's `aggregateVersion`. Business sequences must live inside the payload or app-validated metadata.

### 5.2. Risk of `eventId` and Version Conflicts

Two messages sharing `(tenantId, aggregateId, aggregateVersion=3)` with **different `eventId`/payloads** must never be silently treated as harmless duplicates.

Example:

```text
Event E-A: O-1001 version=3, type=OrderCancelled
Event E-B: O-1001 version=3, type=OrderPaid

=> CONFLICT: two distinct outcomes competing for one version.
=> Must quarantine and investigate producer/serialization bug.
```

Consumers should enforce unique constraints and check `eventId`/hash on version collisions. Never check only `version<=last` and blindly ACK without conflict auditing.

## 6. Allocating Versions Properly at the Source

Never allocate versions with an in-memory `AtomicLong` per pod when multiple pods emit events for the same aggregate. Under concurrency, versions can collide or commit out of publish order.

### 6.1. Optimistic Concurrency in the Database

PostgreSQL conceptual example assuming `orders` row already exists at `version=1`:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE order_id = 'O-1001'
  AND version = 1
RETURNING version;

-- Require exactly 1 row updated returning version=2.
-- If 0 rows, roll back; re-read version and decide whether to retry.

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, payload, status
) VALUES (
    'evt-order-1001-v2', 'Order', 'O-1001',
    2, 'OrderPaid',
    '{"orderId":"O-1001"}', 'NEW'
);

COMMIT;
```

**In real apps**, run `INSERT outbox` only when `UPDATE ... RETURNING` succeeded; both operations share one DB transaction. Enforce a unique constraint on `(aggregate_type, aggregate_id, aggregate_version)` or equivalent in the outbox.

If the transaction fails to commit, no new event version is emitted.

### 6.2. Transactional Outbox Eliminates Dual-Write Gaps

```mermaid
flowchart LR
    API["Business command"] --> DB[("DB transaction:<br/>Order state + Outbox")]
    DB --> RELAY["Outbox relay"]
    RELAY -->|"publish with confirms"| EX{"Exchange"}
    EX --> Q[("Queue / shard")]
    Q --> C["Ordered consumer"]
    C --> PROJ[("Projection / Inbox")]
```

An outbox protects events between DB commit and publish. However, **an outbox does not automatically sort across multiple relay workers**. If worker R1 claims v2 while R2 claims v3, v3 can still publish ahead of v2.

Add explicit rules:

- One relay owner/lease per aggregate at a time, **or**
- Publish only the version immediately following the last confirmed version in the chain, **or**
- Allow parallel publishes while consumers enforce a durable inbox and version gate.
- When sharding by `aggregateId`, keep mappings stable across migrations.
- Keep `eventId` unchanged when retrying after timeout/NACK.

### 6.3. Do Not Confuse Source Order with Publish Order

`UPDATE orders version=3` committing after version=2 does not guarantee the outbox rows hit RabbitMQ in that order if relays use parallel threads/channels. That does not necessarily lose events, yet creates temporary gaps at consumers.

Sequence checkers are the **final safety net**, not an excuse to ignore source-side ordering when achievable.

## 7. Consumer Message Classification Algorithm

Definitions:

- `k`: ordering key, e.g., `(tenantId, Order, O-1001)`.
- `last(k)`: highest version **contiguously applied and committed** for `k`.
- `v`: version on the incoming message.
- `id`: `eventId` of the message.

```mermaid
flowchart TD
    R["Receive event (k,v,id)"] --> VALID{"Valid envelope/schema?"}
    VALID -->|"No"| DLQ["Reject/quarantine + alert"]
    VALID -->|"Yes"| LOAD["Load lastApplied(k) and event identity"]
    LOAD --> CMP{"Compare v vs last"}
    CMP -->|"v = last+1"| APPLY["Apply + commit new version"]
    CMP -->|"v ≤ last"| OLD{"Same eventId/version already processed?"}
    OLD -->|"Yes"| DUP["Duplicate/stale: no repeated side effect"]
    OLD -->|"No"| CONFLICT["Stale with different identity: investigate/triage"]
    CMP -->|"v > last+1"| GAP["Gap detected"]
    GAP --> STORE["Persist durably or bounded retry"]
    APPLY --> DRAIN["Check consecutive waiting versions"]
    DRAIN --> ACK["ACK after commit/durable handoff"]
    DUP --> ACK
    STORE --> HOFF["ACK only if persisted in durable inbox"]
```

### 7.1. State Transition Table

Suppose `lastAppliedVersion=4`:

| Incoming Version | Classification | Action |
|---:|---|---|
| 5 | **NEXT** | Validate, apply business effect, commit `last=5`, ACK |
| 4 | **DUPLICATE/STALE** | Verify `eventId`/version, skip duplicate side effect, ACK |
| 3 | **STALE** | Verify identity/history; never regress state |
| 6 | **GAP** | Missing v5; store safely and wait/resync |
| 8 | **GAP** | Missing v5,v6,v7; do not apply v8 |
| 0 or negative | **INVALID** | Reject/quarantine per schema policy |
| 5 with conflicting `eventId` in DB | **CONFLICT** | Never silently overwrite; quarantine/alert |

**Critical rule:** if `v=4` yet the message carries data differing from the committed version 4, never silently ACK as a benign duplicate; flag a **data conflict**.

### 7.2. Concise Mathematical Notation

\[
\operatorname{classify}(v,last)=
\begin{cases}
\text{NEXT}, & v=last+1,\\
\text{STALE/DUPLICATE}, & v\le last,\\
\text{GAP}, & v>last+1.
\end{cases}
\]

When the outcome is NEXT:

\[
last' = v
\]

only **after the business transaction commits cleanly**. On GAP, never set `last'=v` merely because event `v` was observed.

### 7.3. Distinguishing Duplicate from Stale

- **Duplicate:** exact `eventId` already processed earlier, e.g., from publisher retries or broker redelivery.
- **Stale:** version lower than current state; could be a valid duplicate of an older event or obsolete data no longer applicable.
- **Conflict:** identical version whose payload/identity contradicts authoritative history.

Regarding side effects, duplicates/stale items are typically **skipped**, yet for auditing they have distinct causes and severity.

### 7.4. Why Must Compare-and-Update Be Atomic?

Two consumer threads receive v5 and v6 simultaneously, both reading `last=4`. Without locking:

```text
Thread A reads last=4, decides to apply v5
Thread B reads last=4, thinks v6 is a gap
Thread A commits v5
Thread B needlessly retries
```

Even worse: two deliveries of v5 processed in parallel both think it is unapplied and execute the side effect twice.

Use `SELECT ... FOR UPDATE` per aggregate, optimistic CAS `WHERE last_applied_version = v-1` checking row count, unique constraints, and DB transactions. An in-JVM mutex alone **is insufficient** across multiple pods.

## 8. A Complete Out-of-Order Sequence Walkthrough

Consumer starts at `last=0`, receiving:

```text
1, 3, 2, 2, 5, 4, 6
```

Progression:

| Step | Message | Prior Last | Classification | Action | New Last |
|---:|---:|---:|---|---|---:|
| 1 | v1 | 0 | NEXT | Apply v1 | 1 |
| 2 | v3 | 1 | GAP | Hold v3, missing v2 | 1 |
| 3 | v2 | 1 | NEXT | Apply v2, then apply held v3 | 3 |
| 4 | v2 | 3 | DUPLICATE | Skip side effect; ACK | 3 |
| 5 | v5 | 3 | GAP | Hold v5, missing v4 | 3 |
| 6 | v4 | 3 | NEXT | Apply v4, then apply v5 | 5 |
| 7 | v6 | 5 | NEXT | Apply v6 | 6 |

Desired outcome:

```text
Received:              1,3,2,2,5,4,6
Applied to business:   1,2,3,4,5,6
Duplicates suppressed: 1
Gap detections:        2
Pending gap buffer:    empty
Last applied version:  6
```

**RabbitMQ did not auto-sort** into `1,2,3,4,5,6`. The **consumer** classified and deferred out-of-order versions.

### 8.1. Draining Versions Once a Gap Fills

Event v3 was held earlier. When v2 arrives and commits:

1. `last` advances from 1 to 2.
2. Look up pending event for v3.
3. Apply v3, commit `last=3`.
4. Look up pending v4; if absent, stop.
5. ACK v3 **only after** business commit or matching durable handoff.

This is called **draining the contiguous prefix**: releasing only consecutive versions starting from `last+1`.

### 8.2. Multiple Aggregates Can Interleave

```text
Received:
  O-1001/v1
  O-1002/v3
  O-1001/v2
  O-1002/v1
  O-1002/v2

State:
  O-1001 last=2
  O-1002 last=3 after buffering v3 and applying v1,v2
```

Never share one global `lastVersion` when ordering is **per `orderId`**. Otherwise O-1002/v3 would wrongly compare against O-1001/v2.

## 9. Safe Gap Handling: Never Make RAM Your Sole Source of Truth

A **GAP** does not prove the earlier message is lost; it may be in flight at the broker, processing slowly, sitting in an outbox, or parked in a DLQ. React appropriately.

### 9.1. Option A — Hold the Delivery Unacked Temporarily

The consumer holds v3 unacked while continuing to receive v2 (provided enough credit exists and callbacks do not block).

Pro: if the channel dies, the broker can redeliver v3.

Cons:

- `prefetch=1` lets v3 exhaust credit, blocking v2 from reaching that consumer.
- Sequential listeners blocking inside the callback cause **head-of-line blocking**.
- Consumer acknowledgement timeouts can close the channel if held too long.
- A shared queue carrying many keys stalls behind one gapped key.
- Unsuitable for gaps lasting hours or days.

**Use this strategy only for brief gaps with timeouts and bounded pending counts**, paired with crash tests.

### 9.2. Option B — Reject/NACK and Retry with Delay

The consumer routes gapped messages through a retry pipeline with TTL, DLX, or a scheduler. By the time it returns, v2 may have arrived.

**Never** loop `basicNack(tag,false,true)` with zero delay: that causes a requeue storm burning CPU/network and starving valid messages.

Also note that on RabbitMQ quorum queues since 4.3, `basic.reject` requeue and `basic.nack` requeue account for failed-delivery counts differently; never repurpose poison-message delivery limits as a gap scheduler.

Limitation of retry queues: when many keys have independent gaps, fixed delays inflate latency or trigger excessive retries; enforce bounded retries before escalating to triage.

### 9.3. Option C — Durable Inbox (Recommended for Long or Critical Gaps)

The consumer writes incoming events into a **durable inbox table**, then ACKs RabbitMQ **after the inbox insert transaction commits**. A worker reads the inbox and applies contiguous versions.

```mermaid
flowchart LR
    Q[("orders.work")] --> C["AMQP consumer"]
    C --> IN[("Durable inbox<br/>eventId, key, version, payload")]
    C -.->|"ACK after inbox commit"| Q
    IN --> G["Version-gated worker<br/>per aggregate"]
    G --> PROJ[("Business projection<br/>lastAppliedVersion")]
    G --> ALERT["Gap timeout / conflicts<br/>monitoring"]
```

Pros:

- Storage responsibility transfers cleanly from broker to database **before ACK**.
- Consumers can ACK gapped v3 without risking loss on JVM crash.
- Eliminates needing large prefetch to hold gaps in RAM.
- Inbox supports indexing, quotas, retention, and gap-age alerts.
- Workers serialize per key via DB transactions across multiple pods.

Trade-offs:

- Extra DB writes/storage and asynchronous apply stage.
- Must design worker scanning, locks, indexes, recovery, and cleanup.
- RabbitMQ ACK now means **durably saved to inbox**, **not necessarily business effect finished**; end-to-end SLOs must track inbox pending/applied separately.

### 9.4. Mistake: ACKing a Gap After Storing Only in a Map

```java
// UNSAFE in production:
pendingInMemory.put(event.version(), event);
channel.basicAck(deliveryTag, false);

// If the JVM crashes here, v3 is gone from RabbitMQ
// AND gone from RAM.
```

Early ACKs require a **durable handoff** of responsibility; never treat a JVM `ConcurrentHashMap` or executor queue as durable storage.

### 9.5. Quotas and Gap Limits

Even a durable inbox needs bounds:

- Max pending events per aggregate and per tenant.
- Max gap age; alert if v2 remains missing too long.
- Payload byte caps, retention, and storage budgets.
- Per-key error rate limits/retry caps.
- Publisher/outbox backpressure if backlog grows too large.
- Quarantine for version conflicts, bad schemas, and oversized payloads.
- Replay guidelines preserving `eventId`/version to avoid duplicate effects.

Never hoard gapped events forever claiming "zero loss"; finite capacity and recovery workflows must be explicit.

## 10. Durable Inbox: Data Structures and Transactions

An **illustrative** PostgreSQL schema for one consumer subscription:

```sql
CREATE TABLE order_projection (
    tenant_id VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    last_applied_version BIGINT NOT NULL DEFAULT 0,
    status VARCHAR(50) NOT NULL,
    PRIMARY KEY (tenant_id, aggregate_id)
);

CREATE TABLE order_inbox (
    subscription VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    tenant_id VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    payload JSONB NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'RECEIVED',
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    applied_at TIMESTAMPTZ,
    PRIMARY KEY (subscription, event_id),
    UNIQUE (
        subscription, tenant_id,
        aggregate_id, aggregate_version
    ),
    CHECK (aggregate_version > 0)
);

CREATE INDEX order_inbox_pending_by_key
ON order_inbox (
    subscription, tenant_id, aggregate_id, aggregate_version
)
WHERE state = 'RECEIVED';
```

Key design points:

- Primary key `(subscription, eventId)` prevents a subscription from storing the same logical event twice.
- Unique `(subscription, tenantId, aggregateId, aggregateVersion)` blocks two distinct events from claiming the same business version.
- On unique collision, **compare identity/payload hash**; never blindly `ON CONFLICT DO NOTHING` in all cases.
- `order_projection.last_applied_version` advances only when that version's side effects commit.
- Do not purge APPLIED inbox rows too aggressively if long duplicate windows or replay audits are needed.

### 10.1. Ingress: Write to Inbox Before ACKing

Logical transaction:

```text
Receive RabbitMQ delivery with (key, version, eventId)
BEGIN DB TRANSACTION
  Validate envelope and schema
  INSERT inbox row if truly new
  On duplicate eventId:
      compare existing key/version/hash
      if matches: accept as duplicate
      else: conflict → rollback/quarantine
  On same key/version with different eventId:
      conflict → rollback/quarantine
COMMIT DB TRANSACTION

Only now:
  basicAck(deliveryTag, false)
```

If DB commit succeeds and the consumer dies before ACK, the broker redelivers. Next time the inbox unique constraint catches the duplicate and ACKs without storing a second row.

### 10.2. Worker: Apply Contiguous Versions Under Lock

```text
For each (subscription, tenantId, aggregateId):
  BEGIN DB TRANSACTION
    SELECT order_projection ... FOR UPDATE
    expected = lastAppliedVersion + 1

    WHILE inbox row exists with version = expected AND state=RECEIVED:
        validate domain transition
        apply business effect
        mark inbox row APPLIED
        update order_projection.lastAppliedVersion = expected
        expected = expected + 1
        stop at maxBatchSize
  COMMIT
```

**Requirement:** locking must happen in the **database** (row lock/optimistic CAS), not merely an in-instance mutex. Two workers across two pods must never apply the same version simultaneously.

If applying external side effects outside the DB (email/payment/API), DB locks cannot make them atomic: use idempotency keys or an **outbox** for external calls.

### 10.3. Why Never Mark Inbox APPLIED Before Business Commit?

If `APPLIED` were persisted before the business update succeeded, a crash could cause the event to be skipped forever. Inbox state, projection, and business effects must commit in **the same transaction** when residing in the same DB.

### 10.4. Optimistic CAS Pattern Instead of Long Locks

Given the expected version, consumers can run:

```sql
UPDATE order_projection
SET last_applied_version = :incoming_version,
    status = :new_status
WHERE tenant_id = :tenant_id
  AND aggregate_id = :aggregate_id
  AND last_applied_version = :incoming_version - 1;
```

If row count is 0, **re-read state and re-classify**: another worker may have applied that version, or a gap remains. Commit side effects only when CAS and related updates live in the same transaction.

Never run CAS after calling an external API, because a failed CAS cannot automatically roll back the external API call.

## 11. Java Lab: Detecting Gaps, Holding Deliveries, and Draining in Sequence

This lab uses the RabbitMQ Java client AMQP 0-9-1, an isolated queue, and a test consumer. It demonstrates end-to-end:

1. Create a fresh lab queue with no priority and no other consumers.
2. Publish persistent messages in an **intentionally out-of-order** sequence: `1,3,2,2,5,4,6`.
3. Await publisher confirms.
4. Reader calls `basicGet(autoAck=false)` to read **enqueued** messages in queue order.
5. On NEXT, apply the version and ACK that individual delivery.
6. On GAP, **hold the delivery Unacked in RAM** until the missing version arrives.
7. Once the gap fills, drain consecutive versions and ACK processed deliveries.
8. On already-processed duplicates, skip side effects and ACK.
9. Assert business apply order equals `1,2,3,4,5,6`.

**Intentional limitations:** this lab simulates business state **in memory** and uses `basicGet` to verify the state machine; it does **not** replace durable inboxes or production push consumers. It intentionally sends out of order to exercise the algorithm, rather than claiming the broker reordered a sequential single-channel stream.

### 11.1. Environment Setup

Requires JDK 17+, RabbitMQ AMQP 0-9-1 at `localhost:5672`, and the Java client.

Example isolated lab container:

```bash
docker run -d --name rabbitmq-sequence-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

If ports are busy, change host ports or use an existing lab broker per team policy. Never stop/replace/delete volumes of production or shared brokers. Sample credentials are **never for production**.

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

The example targets Java client 5.x; real projects should select releases compatible with their JDK and running broker.

### 11.2. Complete Java Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.TreeMap;
import java.util.UUID;

public final class SequenceGapLab {
    private static final String ORDER_ID = "O-1001";
    private static final long CONFIRM_TIMEOUT_MS = 10_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queueName = "lab.sequence."
                + UUID.randomUUID().toString().substring(0, 8);

        try (Connection connection =
                     factory.newConnection("sequence-gap-lab");
             Channel setup = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Completely fresh classic queue, no priority enabled.
            Map<String, Object> queueArgs =
                    Map.of("x-queue-type", "classic");
            setup.queueDeclare(
                    queueName, true, false, false, queueArgs);

            publisher.confirmSelect();

            // INTENTIONALLY out-of-business-order TEST sequence;
            // not the broker reordering a sequential single channel.
            List<Long> sentVersions = Arrays.asList(
                    1L, 3L, 2L, 2L, 5L, 4L, 6L);

            for (long version : sentVersions) {
                String eventId = "E-" + ORDER_ID + "-v" + version;
                String text = ORDER_ID + "|" + version + "|" + eventId;

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("text/plain")
                                .contentEncoding("UTF-8")
                                .deliveryMode(2) // persistent
                                .build();

                publisher.basicPublish(
                        "",                  // Default exchange
                        queueName,           // Routing key = queue
                        properties,
                        text.getBytes(StandardCharsets.UTF_8));
            }

            publisher.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);

            int ready = consumer.queueDeclarePassive(queueName)
                    .getMessageCount();
            require(ready == sentVersions.size(),
                    "Queue must contain 7 messages before reading");

            VersionGate gate = new VersionGate();

            for (int i = 0; i < sentVersions.size(); i++) {
                GetResponse delivery =
                        consumer.basicGet(queueName, false);
                require(delivery != null,
                        "Expected message at index " + i);

                Event event = Event.decode(delivery);

                require(ORDER_ID.equals(event.orderId),
                        "Unknown ordering key: " + event.orderId);
                require(
                        Objects.equals(
                                event.eventId,
                                delivery.getProps().getMessageId()),
                        "Body eventId differs from AMQP messageId");

                gate.accept(event, delivery, consumer);
            }

            require(gate.pending.isEmpty(),
                    "No unresolved gap allowed in this lab");
            require(gate.lastApplied == 6L,
                    "Last applied version must be 6");
            require(
                    gate.applyOrder.equals(
                            Arrays.asList(1L, 2L, 3L, 4L, 5L, 6L)),
                    "Business apply order is incorrect");
            require(gate.duplicateCount == 1,
                    "Exactly one duplicate should be suppressed");
            require(gate.gapCount == 2,
                    "Two temporary gaps should be detected");

            // RPC on the same receiving channel after ACK frames.
            // getMessageCount counts Ready only, not Unacked.
            int finalReady = consumer
                    .queueDeclarePassive(queueName)
                    .getMessageCount();
            require(finalReady == 0, "Expected Ready=0");

            System.out.println("Received: " + sentVersions);
            System.out.println("Applied:  " + gate.applyOrder);
            System.out.println("Gaps:     " + gate.gapCount);
            System.out.println("Duplicates ignored: "
                    + gate.duplicateCount);
            System.out.println("PASS: versions applied in order");
            System.out.println("Queue to clean up: " + queueName);

            // Durable queue remains after connection closes.
            // Delete only the exact printed queue name after recording results.
        }
    }

    private static final class Event {
        final String orderId;
        final long version;
        final String eventId;

        Event(String orderId, long version, String eventId) {
            this.orderId = orderId;
            this.version = version;
            this.eventId = eventId;
        }

        static Event decode(GetResponse delivery) {
            String text = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            String[] parts = text.split("\\|", -1);

            if (parts.length != 3) {
                throw new IllegalArgumentException(
                        "Invalid event body: " + text);
            }
            return new Event(
                    parts[0],
                    Long.parseLong(parts[1]),
                    parts[2]);
        }
    }

    private static final class Held {
        final Event event;
        final GetResponse delivery;

        Held(Event event, GetResponse delivery) {
            this.event = event;
            this.delivery = delivery;
        }
    }

    private static final class VersionGate {
        long lastApplied = 0;
        int gapCount = 0;
        int duplicateCount = 0;

        final List<Long> applyOrder = new ArrayList<>();
        final Map<Long, String> appliedIds = new HashMap<>();
        final NavigableMap<Long, Held> pending = new TreeMap<>();

        void accept(
                Event event, GetResponse delivery, Channel channel)
                throws Exception {

            if (event.version <= lastApplied) {
                String appliedId = appliedIds.get(event.version);
                require(Objects.equals(appliedId, event.eventId),
                        "Conflicting event for version "
                                + event.version);

                duplicateCount++;
                channel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(),
                        false);
                System.out.println("DUPLICATE v" + event.version);
                return;
            }

            if (event.version > lastApplied + 1) {
                Held prior = pending.putIfAbsent(
                        event.version, new Held(event, delivery));
                require(prior == null,
                        "Second pending event with same version");

                // DO NOT ACK this message: held in RAM only.
                gapCount++;
                System.out.println("GAP on v" + event.version
                        + "; waiting for v" + (lastApplied + 1));
                return;
            }

            applyAndAck(event, delivery, channel);

            // After applying v2, drain previously held v3.
            // After applying v4, drain previously held v5.
            while (pending.containsKey(lastApplied + 1)) {
                Held next = pending.remove(lastApplied + 1);
                applyAndAck(next.event, next.delivery, channel);
            }
        }

        private void applyAndAck(
                Event event, GetResponse delivery, Channel channel)
                throws Exception {

            require(event.version == lastApplied + 1,
                    "Cannot apply non-consecutive version");

            // LAB ONLY: simulates in-memory business effect.
            // Production: DB commit version + side effect before ACK.
            applyOrder.add(event.version);
            appliedIds.put(event.version, event.eventId);
            lastApplied = event.version;

            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            System.out.println("APPLY v" + event.version);
        }
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }
}
```

### 11.3. Expected Output

```text
APPLY v1
GAP on v3; waiting for v2
APPLY v2
APPLY v3
DUPLICATE v2
GAP on v5; waiting for v4
APPLY v4
APPLY v5
APPLY v6
Received: [1, 3, 2, 2, 5, 4, 6]
Applied:  [1, 2, 3, 4, 5, 6]
Gaps:     2
Duplicates ignored: 1
PASS: versions applied in order
```

If another consumer or queue policy alters messages, the lab assertions may fail. Each run uses a random queue suffix to avoid stale data.

### 11.4. Why Can v3 Be ACKed After v2 Even Though v3 Arrived First?

Delivery tags might be `tag=2` for v3 and `tag=3` for v2. Consumers are **not forced to ACK in tag order**. They can process v2 then v3 and ACK individually:

```java
channel.basicAck(tagOfV2, false);
channel.basicAck(tagOfV3, false);
```

`multiple=false` ensures only the processed delivery is ACKed. **Never** call `basicAck(tagOfV3, true)` (or bulk-ACK higher tags) if earlier deliveries have not finished their business effects.

### 11.5. What If Only v1 Then v3 Ever Arrive?

In the Java lab, v3 stays Unacked in RAM; when the channel/connection closes, RabbitMQ redelivers it. Keeping the channel open forever risks consumer acknowledgement timeouts and degraded processing.

That is why **production must not wait indefinitely in a `Map`**. Use a durable inbox with gap timeouts, or delayed retry queues with explicit policies.

### 11.6. Program Limitations

- `basicGet` inspects a quiescent queue; RabbitMQ advises **push consumers** for production strict ordering.
- The program intentionally injects an out-of-order batch; it **does not simulate** multi-channel producers or network races.
- Business state here is merely in-memory `List<Long>`/`Map`; it does not prove durability across JVM crashes.
- Only **one ordering key** is modeled. Production needs state per `(tenantId, aggregateId)`.
- Durable queues and persistent messages illustrate properties, yet full durability needs publisher confirms, cluster/queue settings, and matching failure models.
- `queueDeclarePassive(...).getMessageCount()` counts **Ready** only, not business commits or Unacked.
- Production consumers need full channel/connection management and redelivery handling.

## 12. Spring AMQP: Durable Ingest and Sequence Checking

A well-structured Spring listener for critical work separates two steps:

1. **Ingest:** read, validate envelope, persist into a durable inbox within a DB transaction; ACK RabbitMQ upon durable commit.
2. **Apply:** separate worker reads inbox, applies contiguous versions under row locks/unique constraints, updating projection and inbox state in one transaction.

### 12.1. Sample Listener Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password from SPRING_RABBITMQ_PASSWORD
    listener:
      type: simple
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Consumers can receive versions of the same key concurrently; **DB transactions/locking** resolve races during inbox writes and version application. `concurrency=2` does not guarantee ordered business execution.

### 12.2. Listener Persisting to Inbox Before ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedEventInboxListener {
    private final OrderedInboxService inbox;

    public OrderedEventInboxListener(OrderedInboxService inbox) {
        this.inbox = inbox;
    }

    @RabbitListener(
            queues = "orders.work",
            ackMode = "MANUAL")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Service must use durable DB transaction, validate
            // eventId / ordering key / version / schema.
            // Return only after transaction commits cleanly.
            inbox.persistValidatedEvent(message.getBody());

        } catch (InvalidEventEnvelopeException invalid) {
            // Payload unfixable by retry; send to DLQ.
            channel.basicReject(tag, false);
            return;

        } catch (RuntimeException infrastructureFailure) {
            // Assumes orders.work has retry/DLX configured:
            // requeue=false routes to DLX.
            // Without DLX, message may be discarded.
            channel.basicNack(tag, false, false);
            return;
        }

        // DURABLY PERSISTED IN INBOX, not just RAM Map/Executor.
        channel.basicAck(tag, false);
    }
}
```

`OrderedInboxService` and `InvalidEventEnvelopeException` are **application components you must implement**. `persistValidatedEvent` must commit its transaction before returning.

To retry on database outages, provision real **DLX/retry routing** rather than calling `requeue=false` with no DLX declared. Listeners typically also define a distinct policy for **CONFLICT**, separate from invalid schemas and transient errors.

**Code note:** exceptions thrown by `basicAck` must not fall into a `catch` block that then NACKs the same delivery; the ACK might already have reached the broker, making the outcome UNKNOWN. Keep ACK outside the business `try` block to prevent double settlement.

### 12.3. Advancing State in the Inbox Transaction

Pseudocode for the apply service:

```java
@Transactional
public int applyContiguous(String tenantId, String orderId) {
    // 1. SELECT projection FOR UPDATE by (tenantId, orderId)
    ProjectionState state = repository.lockProjection(tenantId, orderId);

    int processed = 0;
    while (processed < 50) {
        long next = state.lastAppliedVersion() + 1;
        InboxEvent event =
                inboxRepository.findReceived(tenantId, orderId, next);

        if (event == null) {
            break;
        }

        domainService.apply(event); // DB side effect in same tx
        inboxRepository.markApplied(event.eventId());
        repository.advanceVersion(tenantId, orderId, next);

        state = state.withLastAppliedVersion(next);
        processed++;
    }
    return processed;
}
```

**This is domain-dependent pseudocode.** `ProjectionState`, `InboxEvent`, and repository APIs are left to the application to implement. Across multiple pods, row locks/CAS ensure **only one** worker applies a version per aggregate, unlike an in-JVM `synchronized` block.

If a 50-event batch holds locks too long, shrink batch size and commit smaller contiguous chunks. Measure lock duration, DB log growth, and throughput.

### 12.4. Does Spring AUTO Replace Sequence Checks?

No. Spring `AcknowledgeMode.AUTO` ACKs when the listener returns cleanly; it **never validates business versions** for you.

If a listener runs `executor.submit(event)` and returns, AUTO ACKs **before the async task finishes**. Use Spring's supported async return types for ACK coordination, or the durable inbox pattern above.

### 12.5. Does ACKing After Inbox Persistence Weaken Guarantees?

It shifts the responsibility boundary:

```text
RabbitMQ is responsible for delivering the event to the inbox writer.
The Inbox DB is responsible for storing and applying the event afterward.
The business projection must still advance strictly by version.
```

Once the inbox commits and RabbitMQ ACK succeeds, the message leaves the queue **before business side effects finish**—which is **by design** when the inbox is durable and monitored/retried by workers. Conversely, purging the inbox without backup breaks end-to-end guarantees.

## 13. Multiple Consumers, Prefetch, and Single Active Consumer

### 13.1. Prefetch Is Not a Sequence Check

`prefetch=1` caps Unacked deliveries **per consumer**, without enforcing `aggregateVersion`. Four consumers still process four events concurrently, potentially sharing a key.

```text
Consumer A: O-1001/v2
Consumer B: O-1001/v3
Consumer C: O-1002/v1

DB last(O-1001)=1
=> only v2 can apply; v3 must wait.
```

### 13.2. Single Active Consumer Reduces Downstream Reordering

A queue with `x-single-active-consumer=true` delivers to only one active consumer at a time; standbys take over if active leaves.

```java
Map<String, Object> args = Map.of(
        "x-queue-type", "classic",
        "x-single-active-consumer", true);

channel.queueDeclare(
        "orders.shard.0", true, false, false, args);
```

When the active handler processes sequentially, SAC preserves processing order relative to **enqueue order**. However, it **cannot fix** v3 already enqueued before v2 from multiple publisher channels. Aggregate versions remain necessary.

When the active consumer dies, Unacked deliveries redeliver; `eventId`/idempotency remain mandatory.

### 13.3. `prefetch=1` and Gaps Can Cause Blocking

If a queue enqueues v3 then v2, and a `prefetch=1` consumer receives v3:

- If the handler **holds v3 Unacked waiting for v2**, the broker cannot deliver v2 to that consumer.
- If the handler **immediately requeues v3**, it risks a hot loop or repeated redelivery of v3.
- If the handler **persists v3 to a durable inbox and ACKs**, the broker delivers v2 and the inbox worker applies in version order.

This is a practical reason to decouple **ingest** from **apply** whenever publishing can arrive out of order.

## 14. Partition-by-Key: Per-Aggregate Order with Parallelism

Not all business events need a global sequence. Usually only each `orderId` or `accountId` needs consistency.

### 14.1. Sharding by `aggregateId`

Example:

```text
stableHash("O-1001") mod 4 → shard.2
stableHash("O-1002") mod 4 → shard.0
stableHash("O-1003") mod 4 → shard.2

orders.shard.0 → consumer group / SAC
orders.shard.1 → consumer group / SAC
orders.shard.2 → consumer group / SAC
orders.shard.3 → consumer group / SAC
```

An aggregate stays on the same shard throughout a routing epoch. Independent aggregates process concurrently across shards.

RabbitMQ 4.4 provides the built-in `x-modulus-hash` exchange type; changing shard counts/bindings alters key mappings, requiring migration. Do not confuse it with the Consistent Hash Exchange plugin. <https://www.rabbitmq.com/docs/modulus-hash-exchange>

### 14.2. Sharding Does Not Replace Source Version Allocation

Suppose v3 publishes ahead of v2 into the **same shard** because two relay threads ran concurrently. The queue enqueues v3 before v2. SAC preserves that order—meaning **still wrong business order**.

Avoid this with an ordered relay per aggregate, or consumer version gates as detailed here.

### 14.3. Changing Shard Count Must Be Controlled

If v2 sits in an old shard while v3 routes to a new shard, two consumers can process versions of the same aggregate concurrently.

Required steps:

1. Mark routing epochs/versions.
2. Drain or confirm old shards completed affected keys.
3. Emit new versions under the new routing epoch cleanly.
4. Validate version/idempotency durably at consumers.
5. Keep a rollback plan if the new mapping triggers widespread gaps.

Never treat `hash(aggregateId) mod N` as invariant when `N` changes.

## 15. Retries, Dead-Lettering, and Poison Messages on Missing Versions

### 15.1. Temporary Gaps

v3 arrives before v2 because v2's producer is retrying. Once v2 arrives, the inbox worker drains and catches up.

Response:

- Record `gapDetectedAt` and expected version.
- Continue ingesting/durably holding gapped messages.
- When v2 arrives, process v2 then v3.
- Clear the alert once the gap closes within SLO.
- Avoid hot-retrying v3 through the main queue.

### 15.2. Permanent Gaps

v2 never arrives due to producer crash, dropped outbox row, TTL expiration, or DLQed payload.

When gap age exceeds threshold:

- Inspect producer outbox and publish-confirm outcomes.
- Inspect queue retention, DLX/DLQ, overflow, and topology.
- Verify whether v2 exists in the source of truth.
- Replay with the **exact logical `eventId`/version** from durable source.
- If v2 was never created per contract, fix the source or execute an audited **reconciliation rule**; never fabricate a fake v2.
- Never manually bump `lastApplied` from 1 to 3 just to make queues look green.

### 15.3. Bad-Schema Payloads Differ from Gaps

If v2 arrived yet failed to parse, v3 waits in a gap until v2 is fixed or resolved by business policy.

Separate four incident types:

- **INVALID_SCHEMA:** malformed v2 → quarantine, fix producer/replay per policy.
- **GAP:** valid v3 missing v2 → pending, age-based alert.
- **CONFLICT:** two competing events at same version → investigate data integrity.
- **DEPENDENCY_FAILURE:** transient DB/API outage → delayed/backoff retry.

Never treat all four uniformly as infinite `basicNack(requeue=true)`.

### 15.4. Quorum `delivery-limit` Does Not Solve Ordering

Quorum queues include poison-message/`delivery-limit` handling. **Since RabbitMQ 4.3**, `basic.reject(requeue=true)` signals failed processing and increments the failure counter, whereas `basic.nack(requeue=true)` does not increment it under the new semantics. Neither mechanism **manufactures missing v2**.

Repeatedly rejecting/requeuing gapped v3 can push it to the DLQ or discard it once the limit trips, complicating recovery. Separate gap handling from actual processing failures. <https://www.rabbitmq.com/docs/quorum-queues>

## 16. Controlled Testing: Scenario Matrix

| ID | Input / Fault | Expected Classification | Oracle |
|---|---|---|---|
| **S-01** | `1,2,3` same key | NEXT ×3 | Applied `1,2,3` |
| **S-02** | `1,3,2` | GAP v3, then drain | Applied `1,2,3` |
| **S-03** | `1,2,2,3`, same `eventId` v2 | Duplicate | V2 has 1 business effect only |
| **S-04** | `1,3,4`, v2 missing long-term | Open GAP | `lastApplied` stays 1, pending durable |
| **S-05** | v2 and v2' same version, different `eventId` | CONFLICT | Never silently ACK as duplicate |
| **S-06** | Consumer dies after inbox COMMIT before ACK | Redelivery | Inbox has 1 logical row, ACKed next attempt |
| **S-07** | Consumer dies before inbox COMMIT | Unprocessed delivery | Broker redelivers, zero event loss |
| **S-08** | Publisher retries v2 after lost confirm | Two publish attempts | One business effect per `eventId`/version |
| **S-09** | Two consumers receive v2, v3 concurrently | Contention/race | DB commits contiguous versions only |
| **S-10** | `prefetch=1`, v3 arrives before v2 | Blocks if held Unacked | Durable inbox or delayed retry |
| **S-11** | Event v3 has higher priority than v2 | Out-of-order delivery | Version gate prevents backward write |
| **S-12** | v2 in DLQ, v3 in inbox | Gap persists | Alert, replay/triage from source |
| **S-13** | Subscription filters out v2 intentionally | Gap relative to global aggregate | Needs per-subscription sequence contract |
| **S-14** | Two aggregates A/B interleaved | No global gap | Independent state per key |
| **S-15** | Key rebalanced to another shard | Risk of parallel out-of-order run | Migration + version check |
| **S-16** | Consumer applied v3, receives v2 with different `eventId` | Stale/conflict | Never regresses projection |
| **S-17** | Event version 0 or negative | Invalid envelope | Reject/quarantine |
| **S-18** | Queue TTL drops v2 before apply | Persistent gap | Retention alert + source replay |
| **S-19** | ACK lost after DB commit | Redelivery | Idempotency, zero duplicate effects |
| **S-20** | External payment API timeout | Unknown outcome | External idempotency key/compensation |

### 16.1. What Does a Proper Oracle Measure?

Never assert solely that RabbitMQ queue `Ready=0`. An empty queue can result from ACKs, discards, TTL expiration, or DLQ routing.

A meaningful oracle checks:

```text
For ordering key O-1001:
  sourceCommittedVersions = [1,2,3,4,5,6]
  inboxReceivedEventIds   = all expected logical IDs
  appliedVersions         = [1,2,3,4,5,6]
  lastAppliedVersion      = 6
  duplicateEffects        = 0
  unresolvedGaps          = 0 after convergence
```

If `appliedVersions=[1,3,2]` happened to leave the final state looking right, the test must still FAIL when the contract demands **in-order side effects**.

### 16.2. Fault-Inject at the Exact Boundary

To test S-06: insert a test hook **after inbox DB COMMIT and before consumer ACK**. Never just `sleep(100)` and kill randomly; execution might stop elsewhere.

To test S-09: run two real consumers with a synchronization barrier so both read/claim versions for the same key simultaneously, verifying DB row locks/CAS and unique constraints.

To test S-04: never "wait forever"; set a deadline asserting pending/alert state, then inject v2 to verify draining completes.

## 17. Observability, Alerting, and Runbook

### 17.1. Metrics to Track

| Suggested Metric | Meaning |
|---|---|
| `sequence_gap_detected_total` | Newly detected gaps |
| `sequence_gap_pending_keys` | Ordering keys missing a version |
| `sequence_gap_oldest_age_seconds` | Age of oldest open gap |
| `sequence_duplicate_suppressed_total` | Duplicates skipped without repeat effects |
| `sequence_conflict_total` | Same key/version with different identity |
| `sequence_out_of_order_received_total` | Incoming versions > `last+1` |
| `inbox_received_total` / `inbox_applied_total` | Ingest vs. apply throughput |
| `inbox_pending_messages` | Total events awaiting apply |
| `inbox_storage_bytes` | Pending storage footprint |
| `publisher_confirm_unknown_total` | Unconfirmed publish outcomes |
| `consumer_redelivery_total` | Redeliveries from lost ACKs/closed connections |
| `dlq_messages_ready` | Rejected or expired events |
| `business_version_cas_conflict_total` | Races caught by DB |
| `outbox_oldest_unsent_age_seconds` | Whether producers hold stale unsent events |
| `processing_latency_seconds` | Ingest and apply latency tracked separately |

These are **suggested application metric names**, not claims that RabbitMQ exporters emit them verbatim. Never put `aggregateId`/`eventId` in Prometheus labels due to high cardinality; keep them in access-controlled structured logs/traces.

### 17.2. What Fields Should a Gap Log Include?

```json
{
  "scenario": "sequence_gap",
  "consumer": "order-projector",
  "tenantId": "tenant-a",
  "aggregateId": "O-1001",
  "lastAppliedVersion": 1,
  "expectedVersion": 2,
  "incomingVersion": 3,
  "eventId": "evt-order-1001-v3",
  "publisherAttemptId": "publish-204",
  "queue": "orders.work",
  "redelivered": false,
  "action": "persisted_to_inbox"
}
```

Do not log full payloads containing PII/secrets. Wall clocks aid investigation, yet never replace sequence numbers for comparisons.

### 17.3. Runbook for Persistent Gaps

1. **Scope it:** `tenantId`, `aggregateId`, `expectedVersion`, and consumer subscription.
2. **Check source:** aggregate state, outbox rows v2/v3, producer transactions/version allocation.
3. **Check publish path:** confirms/returns, routing key, alternate exchange, queue bindings.
4. **Check broker:** Ready/Unacked, DLX/DLQ, TTL/overflow, quorum availability, connection errors.
5. **Check consumer:** inbox row presence, version lock/CAS, poison events, manual ACK/timeouts.
6. **Determine truly missing vs. merely delayed:** v2 may sit in a retry queue or another handler.
7. **Audited recovery:** replay v2 with original `eventId`/version or execute an approved reconciliation rule.
8. **Drain and verify:** `appliedVersion` advances contiguously, business invariants hold, pending gap clears.
9. **Record root cause:** duplicate version assignment, dropped outbox row, routing migration, or retention expiry.
10. **Add regression test:** turn the incident into an S-xx test with an explicit fault boundary.

**Never manually patch `lastAppliedVersion=3`** to "clear the error" without assessing v2's business impact; that can permanently corrupt projections.

## 18. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "Incrementing delivery tags are a business sequence" | Delivery tags are scoped per receiving channel and attempt, not durable |
| "Publisher `seq=5` means order version 5" | Publisher sequence is per publishing channel |
| "Same `messageId` makes RabbitMQ deduplicate" | Multiple publish attempts with the same `messageId` still queue |
| "Earlier timestamp means message must run first" | Clock skew/network/schedulers defeat wall-clock ordering |
| "Queue FIFO fixes all producer concurrency" | Cross-channel interleaving still occurs |
| "SAC knows v2 precedes v3" | SAC only limits downstream concurrency; unaware of domain versions |
| "`prefetch=1` eliminates gaps" | Holding Unacked v3 can block v2 behind it |
| "ACKing after `HashMap.put` is safe" | JVM crash loses ACKed data |
| "GAP always means RabbitMQ lost the message" | It could be in outbox, retry, Unacked, or in flight |
| "Waiting forever for v2 is safe" | Triggers ACK timeouts, backlogs, memory pressure, and liveness loss |
| "Duplicate versions can always be ACKed right away" | Must verify `eventId`/hash to catch conflicts |
| "One in-JVM mutex suffices across 10 pods" | Requires DB locks/CAS or partition ownership |
| "Outbox automatically preserves version order" | Parallel relay workers can publish out of sequence |
| "Hot requeuing fixes gaps quickly" | Can trigger retry storms/poison loops |
| "ACKing an event means projection updated" | With durable inbox, ACK proves handoff committed |
| "Seeing v3 lets `last` jump to 3" | Advance only when all mandatory prior versions applied |
| "Queue `Ready=0` means everything finished" | Unacked, pending inbox, and DLQ can still hold work |

## 19. Practice Exercises and Suggested Answers

### Exercise A — Classifying a Sequence

`last=4`. Receive `v7, v5, v6, v6, v8` sequentially. Record state after each step assuming the consumer durably buffers gaps and applies contiguous versions.

**Answer:**

- v7 → GAP, pending v7, `last=4`.
- v5 → APPLY, `last=5`, pending v7.
- v6 → APPLY, then drain v7, `last=7`.
- v6 duplicate/stale → skip side effect.
- v8 → APPLY, `last=8`.

### Exercise B — Two Interleaved Orders

Input:

```text
O-A/v1, O-B/v2, O-A/v3, O-B/v1, O-A/v2
```

Both keys start at `last=0`. Write the **per-key** apply order.

**Answer:** O-A applies 1, holds 3, then after v2 arrives drains 2 and 3; O-B holds v2, then when v1 arrives applies 1 and 2. There is no global `lastVersion`.

### Exercise C — Why Holding Unacked Can Deadlock

A queue holds `v3,v2`. A consumer with `prefetch=1` holds v3 Unacked waiting for v2. Why might v2 never be delivered? Propose two ways to avoid this: durable inbox before ACK, or bounded delayed retries with clear timeouts.

### Exercise D — Same Version, Different Event

Events `E-A` and `E-B` both claim `O-42/version=5`, with different payloads. Why is checking `v<=last` insufficient to skip E-B once E-A applied? Design unique constraints/auditing to catch this.

### Exercise E — Crash Between Milestones

A listener persists v3 to the inbox, then its connection drops before `basicAck`. The broker redelivers v3. What must assertions verify?

**Hint:** inbox holds one logical row for that `eventId`; duplicate matches identity; ACK succeeds after verification; business effect executes at most once.

### Exercise F — Premature ACK

Compare:

```java
// Unsafe when stored in RAM only:
pending.put(version, message);
channel.basicAck(tag, false);

// Safe when transferred to durable storage:
inboxService.persistAndCommit(message);
channel.basicAck(tag, false);
```

Describe the failure window for each when the JVM crashes right after ACK.

### Exercise G — SQL Concurrency

Two pods process v5 of O-1001 concurrently. Both read `last=4`. Why must both not commit side effects? Write a solution using `SELECT ... FOR UPDATE` or `UPDATE ... WHERE last=4` with row-count verification.

### Exercise H — Producer Sequence vs. Publisher Confirm

A publisher channel has sequence=6; a consumer receives delivery tag=27; the payload carries `aggregateVersion=3`. Which of the three should be saved as the order version, and why?

**Answer:** 3 (when legitimately allocated by the business source); 6 and 27 are protocol/channel-scoped only.

### Exercise I — Resizing Shard Count

An aggregate has v2 in an old shard and v3 in a new shard after scaling queues. What prevents applying v3 before v2? List changes needed in routing, relay, and consumer gate.

### Exercise J — Truly Missing Version

The producer outbox has v1 and v3, missing v2. The consumer stays blocked on the gap. Should you fabricate a `NO_OP/v2` event just to advance? **No**, unless the domain contract and system owners authorize an official audited reconciliation after assessing side effects. Outline the investigation workflow.

### Exercise K — Designing an Automated Integration Test

Write an integration test:

1. Create a new queue and enable publisher confirm mode.
2. Publish `1,3,2,2,5,4,6`.
3. Record NEXT/GAP/DUPLICATE transitions.
4. Assert applied versions are contiguously `1..6`.
5. Repeat with a simulated crash after inbox commit before ACK.
6. Document that the test proves business ordering under the modeled faults, not multi-node quorum failover if running against a single-node lab broker.

## 20. Production Checklist

- [ ] Documented **ordering keys** and **sequence contracts** for every event family.
- [ ] Sequences allocated atomically on business state commit, never from wall clocks or per-pod counters.
- [ ] `eventId` stable across retries; never regenerate `eventId` for the same logical event.
- [ ] Unique constraints on `eventId` and `(subscription, orderingKey, version)` where applicable.
- [ ] Message envelope carries `aggregateId`, `aggregateVersion`, `schemaVersion`, and event type.
- [ ] Consumers validate positive versions, non-empty keys, and event identity/hashes.
- [ ] NEXT applies only when version is `lastApplied + 1`; state advances after DB commit.
- [ ] STALE/DUPLICATE never repeat side effects; CONFLICT is never silently ACKed.
- [ ] GAPs are persisted durably or retried within bounds; never ACK while held in RAM only.
- [ ] Deliveries are not held Unacked forever; deadlines, prefetch/ACK timeouts, and liveness policies exist.
- [ ] Durable inbox commits prior to RabbitMQ ACK when using handoff.
- [ ] Inbox worker uses per-aggregate locks/CAS across multiple pods.
- [ ] Projection updates, processed markers, and inbox `APPLIED` commit atomically in the same DB.
- [ ] External side effects use idempotency keys or a dedicated outbox.
- [ ] Outbox relays cannot accidentally emit versions out of order via parallel claiming.
- [ ] Handled publisher timeouts/UNKNOWN, confirm ACKs, and mandatory returns.
- [ ] Requeue/DLX/retries avoid hot loops and silent drops of required versions.
- [ ] Single Active Consumer/prefetch applied within proper bounds; never substitutes for version gates.
- [ ] Shard mappings stay stable; shard count changes include migrations and regression tests.
- [ ] Metrics measure gap counts/ages, inbox pending, duplicates, conflicts, and applied versions.
- [ ] Runbooks exist for permanent gaps, poison messages, retries, and audited replays.
- [ ] Fault-injection tests cover post-inbox-commit / pre-consumer-ACK crashes.
- [ ] Tested multiple concurrent consumers/instances against real DB locking.
- [ ] Never use production queues or disrupt live clusters to test ACK/network failures.
- [ ] Keep passwords and sensitive payloads out of logs; keep `eventId`/`aggregateId` out of metric labels.

## 21. Summary and References

**Six key conclusions:**

1. **Sequence numbers here are per-aggregate business versions**, not publisher-confirm sequences, delivery tags, or timestamps. Protocol numbers have channel scope and distinct purposes.
2. **Checkers must classify NEXT, DUPLICATE/STALE, GAP, and CONFLICT.** Apply only the version immediately following committed `lastApplied`; never "jump over" a gap automatically.
3. **Out-of-order arrivals do not necessarily mean RabbitMQ malfunctioned.** Multiple producer channels, competing consumers, priorities, redeliveries, and publisher retries can all alter observed order.
4. **ACK only after business commit or durable handoff.** ACKing a gap buffered solely in RAM risks data loss; a durable inbox is best for long-lived gaps.
5. **Outbox, partition-by-key, and Single Active Consumer reduce reordering**, yet source-side version allocation and consumer/DB concurrency controls remain mandatory.
6. **Tests must prove business-effect order**, not just empty Ready counts or callback order. Test duplicates, missing versions, crashes, reconnects, and gap timeouts.

Official documentation to verify against your RabbitMQ/Spring AMQP version:

1. [RabbitMQ — Queues, Message Ordering](https://www.rabbitmq.com/docs/queues): per-channel enqueue ordering, multi-channel interleaving, priority, multiple consumers, requeues, and Single Active Consumer.
2. [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): ordering and requeue semantics in AMQP 0-9-1.
3. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher sequences, consumer delivery tags, ACK, NACK, redeliveries, and reliability.
4. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel thread safety, confirms, consumer callbacks, and recovery.
5. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, Single Active Consumer, prefetch, and acknowledgement timeouts.
6. [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting Unacked deliveries and head-of-line blocking risk.
7. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability, delivery limits, retries, and failure semantics.
8. [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream offsets, replay, and ordering in append-only logs.
9. [RabbitMQ — Modulus Hash Exchange](https://www.rabbitmq.com/docs/modulus-hash-exchange): partition-by-key with `x-modulus-hash`.
10. [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener configuration, manual/AUTO ACK, and dispatch.
11. [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACK/NACK after async processing completes.
12. [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): AMQP transactions, DB synchronization, and limitations.
13. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated publisher confirms, mandatory returns, and channel publishing.

By issuing **`aggregateVersion` from an authoritative source** and building consumers with a **version gate**, you turn "messages occasionally arrive out of order" into observable, testable, recoverable states. What matters is not forcing every RabbitMQ message across the entire system into one global order, but **preserving accurate business-effect order per key**, surfacing missing versions early, and never trading away data safety just to make queues look empty.
