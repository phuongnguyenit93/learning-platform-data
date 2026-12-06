# Choosing a Deduplication Key from `messageId` or Business Identifiers

RabbitMQ can **redeliver** a message when a consumer crashes before ACKing, when a connection drops, or when an application republishes because it did not receive a publisher confirm in time. Therefore, even a system using durable queues, publisher confirms, manual consumer acknowledgements, and quorum queues must prepare for **duplicate deliveries** and sometimes **duplicate publishes**. If a consumer creates an invoice, records a payment, deducts inventory, or sends a notification every time it receives a message, a single business operation may be executed multiple times.

Deduplication and idempotent processing usually begin with the question: **"Which identifier represents the same unit of work that must be executed exactly once from a business standpoint?"** There are two familiar candidates:

- **`messageId`**: the AMQP 0-9-1 `BasicProperties.messageId` property **supplied by the publisher**, which can remain stable across replays *if the publisher actively preserves it*.
- **Business identifier**: `eventId`, `commandId`, `paymentRequestId`, `orderId + operation`, `invoiceId`, or an **idempotency key issued when the request was accepted**.

These two keys may share the same value, yet they **do not inherently share the same semantics**. Choosing the wrong one can cause the consumer to **apply duplicate side effects** or conversely **skip a legitimate business operation** by mistaking it for a duplicate.

This article belongs to the **Business Consistency** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, focusing on building RabbitMQ applications via exchanges, queues, bindings, routing, and Java/Spring AMQP; framing key selection in relation to publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, and cluster operations.

> **Core takeaway:** `messageId` is only useful when **the publisher controls and keeps it stable**. A business identifier is only useful when it **truly represents a single unique operation**, not merely an entity ID. To be correct under concurrency and crashes, you need **a clearly scoped unique key + durable constraints/transactions + ACK and side-effect policies**; checking an in-memory ID set is not enough.

## 1. "Delivered Exactly Once" Is Not a RabbitMQ Guarantee

An example with two deliveries of the same event:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant MQ as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    P->>MQ: publish messageId=m-42
    MQ-->>P: publisher confirm ACK
    MQ-->>A: basic.deliver m-42 (tag=21)
    A->>DB: COMMIT invoice=INV-42
    Note over A,MQ: A crashes before consumer ACK
    MQ-->>B: Redelivery m-42 (tag=8)
    B->>DB: Dedup / check invoice operation
    DB-->>B: Already processed, do not create another
    B->>MQ: basic.ack(tag=8)
```

In this example, the broker behaves correctly: when A has not ACKed and the connection drops, the message can be redelivered. B cannot infer from the delivery tag whether the work completed: **the delivery tag is meaningful only on the corresponding consuming channel**; `21` on channel A and `8` on channel B are not business IDs.

### 1.1. Common Sources of Duplicates

| Duplicate Source | Example | Why Does an Event Appear Multiple Times? |
| --- | --- | --- |
| Lost consumer ACK | DB commit succeeds, consumer crashes before ACK | Broker redelivers the old message |
| Dropped connection/channel | Handler is processing, connection drops | Broker does not know the business outcome |
| Lost publisher confirm | Broker received message, but publisher timed out | Publisher retries a new publish |
| Outbox relay crash | Broker confirmed, then relay crashed before writing DB `SENT` | Outbox replays the same event |
| Retry from DLQ | Operator re-drives event after fixing a bug | An old event is republished |
| HTTP client retry | Client resends POST due to timeout | Two commands, different messages, same request |
| Batch import/reconciliation | Reprocessing historical data | Already-processed events reappear |
| Multiple producers emitting events | Two services both infer "send invoice for order A" | Two event IDs may differ, yet side effect duplicates |

Not every row in this table is **the same AMQP message**. The last group can represent **business duplicates even when message IDs differ**.

### 1.2. Three Questions to Verify Correctness

1. **Which delivery was received?** Inspect envelope/channel/routing and broker redelivery.
2. **Which business request was accepted?** Inspect `eventId`, `commandId`, idempotency key, or `orderId + business operation`.
3. **Which side effect occurred?** Inspect the database, invoice, payment, email, or downstream ledger.

These three answers are related, but **not identical**. You may receive two deliveries and apply only one business effect; you may also receive two different `messageId`s yet still be allowed to create only one invoice for the same billing period.

## 2. Understanding RabbitMQ's `messageId` Accurately

In AMQP 0-9-1, `messageId` is a **message property set by the publisher**. RabbitMQ **does not automatically assign a globally stable ID to every message** when the publisher leaves this property empty.

Java example:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

String eventId = "evt-order-42-paid-v3";
AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
        .messageId(eventId)
        .deliveryMode(2)
        .contentType("application/json")
        .build();

channel.basicPublish(
        "orders.events",
        "order.paid",
        true,
        properties,
        jsonBody.getBytes(StandardCharsets.UTF_8));
```

Here `channel` and `jsonBody` are created by the application; the code only illustrates **how the publisher sets `messageId`**. Simply setting `messageId` **does not** make RabbitMQ automatically deduplicate messages carrying the same property: the broker can still store and deliver **two copies** if the publisher publishes twice.

### 2.1. `messageId` Is Not Synonymous with Other IDs

| Field | Who Assigns It? | Scope / Meaning | Should It Be Used as a Dedup Key? |
| --- | --- | --- | --- |
| `BasicProperties.messageId` | Publisher | Message identifier per publisher contract | **Conditional**: stable and unique within scope |
| `deliveryTag` | Broker per channel | ACK/NACK sequence number on receiving channel | **No**: changes across deliveries/channels |
| `consumerTag` | Client/broker on subscribe | Consumer subscription | **No**: one consumer handles many messages |
| `correlationId` | Publisher/requester | Links request/response/tracing | Not by default: one correlation can span many events |
| Routing key | Publisher/DLX queue | Selects queue via exchange binding | **No**: many messages share the same key |
| `redelivered` | Broker | Flag indicating delivery may have been attempted before | **No**: neither an identifier nor an attempt count |
| Publisher sequence number | Publishing channel | Correlates publisher confirms | **No**: scoped to channel/session, changes on reconnect |
| `x-death.count` | Broker on dead-letter | Dead-letter history per queue/reason semantics | **No**: not a business ID or business count |
| `eventId` in payload | Event-emitting system | ID of a domain event | Usually **suitable** if contract is sound |
| `paymentRequestId`/`commandId` | API/domain | A business request/operation | Suitable for **same-operation dedup** |
| `orderId` | Domain | Order entity, which has multiple events | **Do not use alone** if multiple events are valid |

**Do not assume:** that if `messageId` is a UUID, it is automatically safe. UUID randomness/uniqueness only solves **collisions between message IDs**; it does not solve **a publisher generating a new UUID for the same business work on retry**.

### 2.2. Conditions for Using `messageId` Reliably

Use `messageId` for **transport/event deduplication** when all of the following hold simultaneously:

1. Every publisher adheres to a contract **requiring `messageId`**.
2. The ID is **unique** within the domain, tenant/producer/stream, or defined scope.
3. **Retries, redeliveries, outbox replays, and manual re-drives** preserve **the same ID for the same logical event**.
4. A **genuinely new event** receives a **new ID** (no indiscriminate reuse).
5. The consumer defines a clear dedup **scope**: usually `(consumerGroup, messageId)` or `(tenantId, consumerGroup, messageId)`.
6. The consumer records processed status **in a durable store with atomic constraints**, not merely an in-process `HashSet`.

If the publisher **calls `UUID.randomUUID()` on every retry**, condition 3 fails no matter how good each individual ID is.

### 2.3. Three Different Ways of Setting `messageId`

```text
Correct when deduplicating the same event:
  Publish #1:     messageId=evt-42
  Timeout → retry: messageId=evt-42

Wrong when dedupe is needed but ID changes:
  Publish #1:     messageId=uuid-A
  Timeout → retry: messageId=uuid-B

Wrong when grouping all events of the same order:
  order.created: messageId=order-42
  order.paid:    messageId=order-42
  order.shipped: messageId=order-42
```

The last case will cause a consumer deduplicating by `messageId` to **erroneously skip valid updates** if they share the same scope.

## 3. "Business Identifier" Has Multiple Granularity Levels

A business identifier is not necessarily `orderId`. A domain entity typically has **multiple valid operations**.

```text
orderId = order-42
  ├── CreateOrder(commandId=cmd-A)
  ├── PayOrder(paymentRequestId=pay-7)
  ├── ShipOrder(shipmentId=ship-2)
  └── RefundOrder(refundRequestId=refund-9)
```

If you only store `processed_orders(orderId)`, then after `CreateOrder` all subsequent steps risk being skipped. The right key depends on **what is allowed to happen at most once**.

### 3.1. Distinguishing Entity, Event, and Operation Identity

| Key | What Does It Identify? | Example | Deduplication Meaning |
| --- | --- | --- | --- |
| `orderId` | An entity | `order-42` | Insufficient for all transitions |
| `eventId` | An event that occurred | `evt-42-paid` | Deduplicates replays of **the same event** |
| `commandId` | A requested command | `cmd-capture-7` | Deduplicates retries of the same command |
| `paymentRequestId` | A payment request | `pay-7` | Deduplicates **the same charge transaction** |
| `invoiceId` | A single invoice | `INV-2026-0042` | Invariant "never create the same invoice twice" |
| `(orderId, invoiceType, period)` | A business operation within scope | `(order-42, FINAL, 2026-11)` | Prevents two event IDs from creating one invoice |
| `(aggregateId, version)` | A state-change version of an entity | `(order-42, 3)` | Prevents reapplying a version while checking order |
| `customerId` | A customer | `customer-7` | Usually too broad; one customer has many transactions |

### 3.2. A New `messageId` Can Still Be a Business Duplicate

Suppose an HTTP client sends `POST /payments` and times out. The client retries with a **different request ID**, and both calls emit two domain events:

```text
First request:
  messageId = msg-a
  eventId   = evt-a
  paymentRequestId = pay-42

Repeated request:
  messageId = msg-b
  eventId   = evt-b
  paymentRequestId = pay-42
```

Deduplicating by `messageId` or `eventId` **does not detect that both requests are trying to execute the same `pay-42`**. For payment side effects, `paymentRequestId` or a **payment request idempotency key** accurately expresses "capture only once". This must be accompanied by verifying amount/currency/order in the payload to prevent reusing the same key with conflicting data.

### 3.3. Same `orderId` Does Not Mean Same Payment

An order may legitimately support multiple payments (deposit, balance payment, installment payments, multiple captures per contract). Using **`orderId` alone as the payment dedup key** can mistakenly drop real business operations. When the domain allows multiple payments, the scope must distinguish **the payment request/attempt defined by the business model**, rather than simply `orderId`.

**Selection rule:** prefer the **ID of the operation requiring an "at-most-once business effect"**, not the generic ID of an entity participating in the operation.

## 4. Two Layers of Deduplication Should Be Distinguished

```mermaid
flowchart TB
    MQ["RabbitMQ delivery"] --> K1{"Transport/event dedup<br/>consumerGroup + eventId/messageId"}
    K1 -->|"Same event already processed"| ACK["ACK, do not reapply"]
    K1 -->|"New event with valid ID"| K2{"Business uniqueness<br/>paymentRequestId/invoiceKey"}
    K2 -->|"Operation already completed"| REUSE["Read old result<br/>no new side effect"]
    K2 -->|"New valid operation"| TX["Transaction + invariant<br/>commit effect + markers"]
    REUSE --> ACK
    TX --> ACK
```

**Layer A — Message/event dedup:** the same logical event redelivered by the broker, replayed by the publisher, or re-driven by an operator, usually recognized via a stable `eventId`; `messageId` can map directly from the event ID.

**Layer B — Business operation idempotency:** two logical events with **different IDs** that both propose the same operation (e.g., capturing the same `paymentRequestId`). This layer requires **unique business keys/constraints**, not just comparing message properties.

| Case | Same Event Key? | Same Operation Key? | Result |
| --- | --- | --- | --- |
| RabbitMQ redelivery | Yes if ID is stable | Yes | Guarded at both layers |
| Publisher timeout then replay same outbox event | Yes | Yes | Event dedup usually suffices for this event |
| Two duplicate-intent HTTP requests, each emitting a different event | No | Yes | **Business dedup** required |
| Same order paid then shipped | No | **Different** | Both must be processed |
| Draft invoice edited into final invoice | May differ | Depends on invoice rules | Needs explicit business contract |
| Billing and Audit consumers process same event | Yes | **Different side effect/consumer group** | Each group processes once |

Do not omit either layer if the system has both **transport retries** and **duplicate business requests**. Deduplicating by `eventId` avoids event replays; business constraints prevent multiple events from producing a non-repeatable business outcome.

## 5. Key Selection Decision Matrix

Before coding, answer: *"When must two deliveries be treated as the same unit of work?"*

| Problem | Primary Key to Consider | Secondary Key / Invariant | Common Mistake |
| --- | --- | --- | --- |
| `OrderPaid` event replayed via RabbitMQ | `(consumerGroup, eventId)` or stable `messageId` | `(orderId, version)` for state transition | Using `deliveryTag` |
| REST create order retried by client | `(tenantId, requestId/idempotencyKey)` | Validate request fingerprint, unique order reference | Generating new ID on timeout |
| Capture payment | `(merchantId, paymentRequestId)` | Unique gateway idempotency + amount/currency | Using `orderId` alone |
| Issue invoice for a billing period | `(tenantId, orderId, invoiceType, billingPeriod)` | Unique invoice business constraint | Dedup by event ID when two different events arrive |
| Send welcome email "at most once per campaign" | `(customerId, campaignId, templateVersion?)` | Unique send record per contract | Using `customerId` alone |
| Update projection by version | `(projectionName, aggregateId, version)` | Conditional update `currentVersion=N-1` | Having only messageId, still applying version 9 before 8 |
| Compute event-based analytics | `(consumerGroup, eventId)` | Counter update in same transaction | RAM cache dedup then process |
| Notifications allowed multiple times | `(notificationRequestId)` | Determine whether each resend is new or a retry | Blocking all notifications for the same user |
| Partial refunds allowed multiple times | `(merchantId, refundRequestId)` | Unique operation; amount/account validation | Using `paymentId` alone as unique key |
| Multi-tenant with overlapping messageIds | `(tenantId, consumerGroup, eventId)` | Tenant isolation + unique constraints | System-wide dedup with an un-namespaced string |

These suggestions are **design patterns**, not a rigid formula. Specifically, the `?` in `templateVersion?` means only include version if **the business contract allows treating sending the same campaign with a new template as a new unit of work**. Arbitrarily adding a dimension can defeat the intended deduplication.

### Key Selection Checklist

1. **Identity:** does the key accurately reflect a single logical event or a single business operation?
2. **Stability:** do all retries, redrives, and reconnects keep the same key?
3. **Uniqueness:** could two distinct valid operations accidentally share the same key?
4. **Scope:** do tenant, merchant, consumer group, handler/effect, or source system need to participate?
5. **Lifetime:** how long must the key be remembered relative to replay/settlement history?
6. **Atomicity:** are unique constraints and transactions enforced under concurrency?
7. **Conflict:** what happens on the same key with a different payload?
8. **Downstream:** do off-DB side effects use the same idempotency key or require reconciliation?

If any item's answer is unclear, do not choose `messageId` merely because it is readily available in the client API.

## 6. Namespace, Scope, and Dedupe Key Formatting

A single ID value is often not enough to express **who** is processing and **what** the ID means. For instance, different producers may emit `messageId="42"`; Billing and Audit are both allowed to process event `evt-7` once, yet they perform **two independent side effects**.

### 6.1. Scope by Consumer Effect

```text
incoming:
  tenantId   = tenant-blue
  source     = orders
  eventId    = evt-007

Effective event-dedup key:
  (tenant-blue, billing-invoice-projection, evt-007)

Another consumer:
  (tenant-blue, audit-log-projection, evt-007)
```

If **a single shared `processed_messages` table with system-wide `unique(eventId)`** is used, Billing recording completion can cause Audit to skip the same event, even though Audit has not completed its job.

### 6.2. Valid Scoping Strategies

| Scope | When to Use | Watch Out For |
| --- | --- | --- |
| `(consumerGroup, eventId)` | `eventId` is globally unique and groups are well-managed | Consumer group name changing across deploys |
| `(tenantId, consumerGroup, eventId)` | Event IDs may repeat across tenants; data must be isolated | Tenant must be authenticated; never trust raw headers |
| `(sourceSystem, consumerGroup, eventId)` | Multiple upstreams issue IDs in their own namespaces | Changing `sourceSystem` on retry breaks dedup |
| `(effectName, operationId)` | One event produces multiple independent side effects | Each effect needs its own marker or joint atomic transaction |
| `(aggregateId, version, projectionName)` | Event sourcing/projection by version sequence | Missing version or inconsistent version assignment by publisher |
| `(merchantId, paymentRequestId)` | Capture/refund per business request | Must verify merchant, amount, currency, operation type |

**The scope name is part of the data:** if a service version renames `billing-v1` to `billing-v2` and the dedup table uses the group name in its key, the same event may be reprocessed. If you want a **migration/replay to rebuild a projection**, you may intentionally use a **new scope**; if you do not want to re-execute real side effects, keep the effect identity stable across versions.

### 6.3. Store Tuples, Not Arbitrary String Concatenations

Avoid building keys like:

```text
tenant + "|" + consumerGroup + "|" + eventId
```

...without escaping/canonicalization, because `a|b`, `c` and `a`, `b|c` create ambiguity when components are uncontrolled. Better yet, store **separate columns** with a composite unique index; or serialize with a standard length-prefixed/escaped, versioned format.

Likewise, standardize **casing, Unicode normalization, nulls, whitespace, timezones, and decimal formatting** if a business key is built from text fields. Whether `Invoice-01` and `invoice-01` count as the same invoice is a domain contract question, not a RabbitMQ question.

### 6.4. `tenantId` Must Be Authenticated

If `tenantId` comes from an untrusted header, a publisher could supply another tenant's ID to cause collisions or cross dedup boundaries. Ingress should authenticate the sender/vhost/principal and verify that `tenantId` is authorized. **Namespacing does not replace authorization.**

## 7. Keeping IDs Stable from API and Transactional Outbox to RabbitMQ

One of the most effective ways to prevent errors is generating the **logical event ID exactly once** when writing the outbox in the same business transaction, then **reusing that exact ID** on every publisher attempt.

```mermaid
flowchart LR
    API["HTTP request<br/>Idempotency-Key=req-42"] --> DB["Business transaction"]
    DB --> O["Outbox row<br/>eventId=evt-42"]
    O --> R["Outbox relay"]
    R -->|"messageId=evt-42"| MQ["RabbitMQ"]
    MQ -. "Confirm timeout" .-> R
    R -->|"Retry SAME messageId=evt-42"| MQ
    MQ --> C["Consumer"]
    C --> K["Unique (consumerGroup,eventId)"]
```

### 7.1. Distinguishing `requestId` and `eventId`

One `PayOrder(req-42)` request can produce multiple domain events:

```text
Request idempotency key: req-42
  ├── evt-100: PaymentAuthorized
  ├── evt-101: OrderPaid
  └── evt-102: ReceiptRequested
```

In this case, **do not use `req-42` as the `messageId` for all three events** if consumers deduplicate by `messageId` in the same scope. Instead:

- `requestId=req-42` is used at the API layer to deduplicate the **request**.
- Each event has its own `eventId` (`evt-100/101/102`) and `messageId=eventId`.
- `correlationId=req-42` or a `causationId` header links the event chain.
- Business operation key `paymentRequestId=pay-7` controls charging **once per request**.

These keys coexist; none replaces all the others.

### 7.2. Example Outbox Table

```sql
CREATE TABLE outbox_events (
    event_id         UUID PRIMARY KEY,
    aggregate_id     VARCHAR(100) NOT NULL,
    event_type       VARCHAR(120) NOT NULL,
    aggregate_version BIGINT,
    correlation_id   VARCHAR(120),
    payload_json     JSONB NOT NULL,
    status           VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_attempt_at  TIMESTAMPTZ
);
```

On the first business commit, create `event_id` along with the outbox row in the **same DB transaction**. The relay only **reads the persisted `event_id`**; it never generates a new UUID on `basicPublish` timeout, channel reconnect, or Pod restart.

### 7.3. Java Publisher Using the Outbox ID

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;

record OutboxEvent(String eventId, String eventType, byte[] payload) {}

final class OutboxPublisher {
    private final Channel channel;

    OutboxPublisher(Channel channel) {
        this.channel = channel;
    }

    void publish(OutboxEvent event) throws IOException {
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(event.eventId())
                .type(event.eventType())
                .deliveryMode(2)
                .contentType("application/json")
                .build();

        channel.basicPublish(
                "orders.events",
                "order.paid",
                true,
                props,
                event.payload());
    }
}
```

This code illustrates the **`messageId=outbox.eventId` invariant**, without publisher confirms, mandatory returns correlation, connection recovery, backpressure, or updating outbox status. Production must add those components before marking the outbox `BROKER_CONFIRMED`.

### 7.4. When a Publish Times Out

```text
Outbox eventId=evt-42  [PENDING]
        |
        +-- Attempt A: publish(evt-42) → timeout before confirm
        |
        +-- Attempt B: publish(evt-42) → confirm ACK
        |
        +-- Broker may have received both A and B
        |
        +-- Consumer sees evt-42 twice; dedup commits effect once
```

**Publisher confirm ACK does not prove the consumer executed the business logic**, and a timeout does not prove the broker **did not receive it**. This is why the outbox uses a stable ID and the consumer must be idempotent.

## 8. Why an In-Memory Cache or `Set` Is Not Enough

A commonly seen naive approach:

```java
Set<String> processed = ConcurrentHashMap.newKeySet();

void onMessage(String messageId, byte[] body) {
    if (processed.add(messageId)) {
        applyBusinessEffect(body);
    }
}
```

This pattern is **unsafe for business consistency**:

1. Pod restarts lose `processed`.
2. Two replicas have **two separate Sets**, both processing the ID if messages arrive across queues or are republished.
3. `processed.add` can succeed **before** `applyBusinessEffect` fails, causing retries to wrongly skip the event.
4. An unbounded Set grows RAM; eviction lets old IDs be reprocessed.
5. The Set does not form a transaction with the database, payment gateway, or source acknowledgement.

Even with **Redis `SETNX`**, marking processed before the effect commits means a crash between steps causes **lost work**. Marking after the effect commits means two workers can both execute the effect before the marker appears. You need a **transaction with the effect in the same data store**, or a workflow with state/lease/idempotency/reconciliation when the effect is external.

### When Is a Cache Still Useful?

A cache can **reduce DB queries** by filtering out some already-processed duplicates, but it should not be the **source of truth** for money, inventory, or outcomes that must never be duplicated. On a cache miss, a durable atomic mechanism behind it is still required. On a cache hit, you may still need to verify the durable marker depending on cache trustworthiness.

## 9. Database Uniqueness: Protecting Under Concurrency and Crash

Often the most effective solution for consumers with side effects in **the same database** is creating a **unique constraint** on the dedup key, claiming and updating business state in **the same DB transaction**, and ACKing the delivery **after commit**.

### 9.1. Table Design for Event Deduplication

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    tenant_id       VARCHAR(80) NOT NULL,
    consumer_group  VARCHAR(120) NOT NULL,
    event_id        VARCHAR(160) NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_group, event_id)
);
```

For the Billing consumer:

```text
tenant_id      = tenant-blue
consumer_group = billing-invoice
event_id       = evt-42
```

If two pods both try to process one event, the **DB unique index and transaction** decide which single transaction inserts the new marker. Do not rely on `if (!exists) insert` as two separate SQL statements without locking/transactions, because of the race between **check** and **insert**.

### 9.2. The "Marker + Effect" Transaction

```sql
BEGIN;

INSERT INTO processed_events (
    tenant_id, consumer_group, event_id
)
VALUES (:tenant_id, 'billing-invoice', :event_id)
ON CONFLICT (tenant_id, consumer_group, event_id)
DO NOTHING;

-- Only if INSERT affected_rows = 1:
--   validate business constraints;
--   create/update invoice in the SAME transaction.
-- If INSERT affected_rows = 0:
--   event was already handled by a previously committed transaction;
--   do not execute the effect again.

COMMIT;
-- Only ACK RabbitMQ delivery after a successful commit.
```

**Correctness depends on the business effect being inside the same transaction.** If the marker is committed first and the invoice created afterward, a crash can cause retries to be skipped even though the invoice does not exist. If the transaction rolls back (validation error, DB timeout before commit), the marker **does not exist**, so the event can be reprocessed per retry policy.

### 9.3. Two Events with Different IDs, Same Business Effect

Add a **business constraint** to the `invoices` table:

```sql
CREATE TABLE invoices (
    id               UUID PRIMARY KEY,
    tenant_id        VARCHAR(80) NOT NULL,
    order_id         VARCHAR(120) NOT NULL,
    invoice_type     VARCHAR(30) NOT NULL,
    billing_period   VARCHAR(20) NOT NULL,
    amount_cents     BIGINT NOT NULL,
    currency         VARCHAR(3) NOT NULL,
    UNIQUE (tenant_id, order_id, invoice_type, billing_period)
);
```

Suppose `evt-a` and `evt-b` both request an invoice for `(tenant-blue,order-42,FINAL,2026-11)`:

- **Event dedup** lets both `evt-a` and `evt-b` pass because their IDs differ.
- **Unique business constraint** prevents creating two invoices with the same business key.
- The consumer must check **amount/currency/schema/operation identity**: if two events share the key with conflicting content, never silently treat one as a harmless duplicate.
- If the effect already exists with matching payload/contract, the new event can be recorded as **already applied** transactionally and ACKed without creating a second invoice.

That is the difference between **receiving a duplicate event** and **receiving a duplicate business intent**.

## 10. Atomic Insert, Transaction Isolation, and Contention Cases

### 10.1. Why Not "Select Then Insert" Without Locking?

```text
Worker A: SELECT eventId=evt-42 → not found
Worker B: SELECT eventId=evt-42 → not found
Worker A: create invoice
Worker B: create invoice
Worker A: INSERT marker
Worker B: INSERT marker → unique conflict
```

If the invoice was already created in an external system or committed independently, the unique conflict **arrives too late** to undo B's side effect. You need an **atomic claim before the effect within a transaction**, or external idempotency with the same operation ID.

### 10.2. `ON CONFLICT DO NOTHING` Does Not Create Business Invariants by Itself

A successful `processed_events` insert only establishes **the right to process an event**. If the handler allows `amount=-1000`, applies version 9 before version 8, or regresses order state, the event can still be **processed exactly once yet wrongly**. You must combine:

- Business validation and authorization.
- Appropriate unique business keys/constraints.
- Conditional version transitions if ordering is needed.
- A transaction covering all changes in the same database.
- ACK after commit or durable handoff.

### 10.3. Isolation Levels and Concurrent Duplicates

In PostgreSQL, a unique index is an important concurrency barrier. Two `INSERT ... ON CONFLICT` transactions on the same key may have to **wait on the in-flight transaction** before one learns of the conflict when the other commits or rolls back. Do not read `0 affected rows` and conclude **the system completed the business effect** if your design commits a `PROCESSING` marker before the effect. With the **marker + effect in the same transaction** pattern, a committed marker only appears after the effect in that transaction has committed.

If a workflow must persist `PENDING/PROCESSING` across multiple transactions (for external APIs), it requires a **state machine, lease, fencing, recovery, and reconciliation**; the simple "row exists = success" rule cannot be applied verbatim.

### 10.4. An Event Reappearing Is Not an Error Requiring Panic

Receiving duplicates is **normal expected behavior** under at-least-once delivery. If dedup is accurate and the effect already committed:

1. Do not execute the effect a second time.
2. ACK the new delivery on **the right consuming channel**.
3. Increment `duplicate_skipped`, log the event ID in a controlled manner.
4. Do not throw an exception or infinitely requeue a valid duplicate.

However, if a duplicate carries a **different payload with the same ID**, or a marker reports `PROCESSING` without a result, that is a **conflict/in-flight** case and must not be automatically ACKed as a completed duplicate.

## 11. Java Client: Reading `messageId`, Checking the Contract, and ACKing at the Right Time

The RabbitMQ Java client reads `messageId` from `Delivery.getProperties()`. The following example expresses the **receive flow**: a single consumer/channel owns the ACK; synchronous processing runs a single database transaction via a custom-defined interface.

### 11.1. Consumer Flow

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant C as Java consumer
    participant S as IdempotentOrderService
    participant DB as Database
    MQ-->>C: deliver m-42, tag=17
    C->>C: Validate messageId/event schema
    C->>S: applyOnce(tenant, group, eventId, event)
    S->>DB: BEGIN
    S->>DB: INSERT processed_events (unique key)
    alt Marker inserted
        S->>DB: Business update + invariant
    else Marker already committed
        S->>DB: Skip duplicate effect
    end
    S->>DB: COMMIT
    S-->>C: APPLIED or DUPLICATE
    C->>MQ: basic.ack(tag=17, multiple=false)
```

If the transaction fails, the consumer **does not ACK as success**; the error branch must classify permanent/transient errors and route to retry/DLQ or durable hold per policy. Never use infinite `basicNack(..., requeue=true)` as a fix mechanism.

### 11.2. RabbitMQ Java Callback Example

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public final class IdempotentConsumer {
    private final Channel channel;
    private final OrderEventProcessor processor;

    public IdempotentConsumer(
            Channel channel, OrderEventProcessor processor) {
        this.channel = channel;
        this.processor = processor;
    }

    public void start() throws java.io.IOException {
        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String messageId = delivery.getProperties().getMessageId();
            byte[] body = delivery.getBody();

            try {
                if (messageId == null || messageId.isBlank()) {
                    throw new InvalidEventException(
                            "Missing stable messageId");
                }

                // Parser must verify schema, tenant, eventId, operation.
                OrderPaidEvent event =
                        OrderPaidEvent.parse(body, StandardCharsets.UTF_8);

                if (!messageId.equals(event.eventId())) {
                    throw new InvalidEventException(
                            "messageId differs from payload eventId");
                }

                ProcessingResult result = processor.applyOnce(
                        event.tenantId(),
                        "billing-invoice",
                        event.eventId(),
                        event);

                // applyOnce returns only after DB commit; DUPLICATE also ACKs.
                System.out.println("eventId=" + event.eventId()
                        + " result=" + result);
                channel.basicAck(tag, false);
            } catch (InvalidEventException permanent) {
                // Source queue must have appropriate DLX/DLRK for quarantine.
                channel.basicReject(tag, false);
            } catch (Exception transientOrUnknown) {
                // LAB: do not blindly ACK. Production needs retry scheduler,
                // bounded backoff/attempt budget, and durable state storage.
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume(
                "orders.paid.work",
                false, // manual consumer ACK
                callback,
                consumerTag -> System.err.println(
                        "Consumer cancelled: " + consumerTag));
    }
}
```

**Custom-defined types:** `OrderEventProcessor`, `OrderPaidEvent`, `ProcessingResult`, `InvalidEventException`. They are part of the illustrative contract, not built-in RabbitMQ library types. `OrderPaidEvent.parse` must also safely handle JSON/charset/size/schema/tenant validation.

**Do not copy verbatim to production:**

- `catch (Exception)` lumps all errors into reject-to-DLX, which can send transient DB errors to the DLQ. You need a **classifier + retry budget + reconciliation**.
- If the source's DLX/DLRK/binding is misconfigured, `basicReject(..., false)` may not retain the message in the DLQ depending on current dead-lettering reliability.
- `messageId` is set by the publisher; if the contract does not require `messageId=eventId`, read identity from an authenticated source rather than guessing.
- `Channel` must not be shared carelessly across threads; ACK on the **channel that received the delivery**. When a channel is lost, old delivery tags cannot be used on a new channel.
- `basicQos(10)` limits outstanding deliveries; it **does not** guarantee business serialization or commit order. The synchronous handler in the example simplifies this.
- With sensitive data, do not log the entire body; log only IDs, statuses, and classified errors.

### 11.3. What If `messageId` Is Missing?

Do not generate a new UUID inside the consumer and call it a dedup ID: when the broker redelivers, a different UUID will be generated, turning duplicates into new events. Options:

1. **Mandatory ID contract:** reject/quarantine messages missing `messageId` or `eventId`, and notify upstream to fix the publisher.
2. **Explicitly contracted business key:** extract a verified `paymentRequestId` or `invoiceKey` from the payload to perform business deduplication.
3. **Legacy integration:** an ingress adapter **assigns a replay-capable stable ID** and persists the mapping in a durable store.
4. **Clearly scoped fingerprint:** only consider if the domain confirms two payloads with the same canonical form **truly represent the same logical event**; never use an arbitrary body hash as the default.

Body hashes can confuse two distinct valid operations with identical payloads; conversely, they can give two copies of the same intent **different hashes** due to timestamps, JSON field ordering, or metadata.

## 12. Spring AMQP: Transaction + Marker in a Service Separate from the Listener

In Spring Boot/Spring AMQP, `@RabbitListener` is the delivery entry point. Dedup logic should live in a **separate transactional service** so it can be unit/integration tested and so Spring AOP `@Transactional` works properly across bean invocations.

### 12.1. Idempotent Service with PostgreSQL/JdbcTemplate

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

enum ApplyResult {
    APPLIED, EVENT_ALREADY_PROCESSED, BUSINESS_ALREADY_APPLIED
}

@Service
public class InvoiceApplyService {
    private final JdbcTemplate jdbc;

    public InvoiceApplyService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ApplyResult applyOnce(
            String tenantId, String eventId, OrderPaidEvent event) {

        int markerInserted = jdbc.update(
                """
                INSERT INTO processed_events
                    (tenant_id, consumer_group, event_id)
                VALUES (?, 'billing-invoice', ?)
                ON CONFLICT (tenant_id, consumer_group, event_id)
                    DO NOTHING
                """,
                tenantId, eventId);

        if (markerInserted == 0) {
            return ApplyResult.EVENT_ALREADY_PROCESSED;
        }

        // Invoice identity applies even when two logical event IDs
        // both request creating the FINAL invoice of one order in one period.
        UUID invoiceId = UUID.randomUUID();
        int invoiceInserted = jdbc.update(
                """
                INSERT INTO invoices
                  (id, tenant_id, order_id, invoice_type,
                   billing_period, amount_cents, currency)
                VALUES (?, ?, ?, 'FINAL', ?, ?, ?)
                ON CONFLICT
                  (tenant_id, order_id, invoice_type, billing_period)
                DO NOTHING
                """,
                invoiceId,
                tenantId,
                event.orderId(),
                event.billingPeriod(),
                event.amountCents(),
                event.currency());

        if (invoiceInserted == 1) {
            return ApplyResult.APPLIED;
        }

        // Business key exists; MUST verify business result contract
        // (amount/currency/schema) before treating as harmless duplicate.
        Integer matches = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM invoices
                WHERE tenant_id = ?
                  AND order_id = ?
                  AND invoice_type = 'FINAL'
                  AND billing_period = ?
                  AND amount_cents = ?
                  AND currency = ?
                """,
                Integer.class,
                tenantId,
                event.orderId(),
                event.billingPeriod(),
                event.amountCents(),
                event.currency());

        if (matches == null || matches != 1) {
            throw new IllegalStateException(
                    "Same invoice key, conflicting business payload");
        }
        return ApplyResult.BUSINESS_ALREADY_APPLIED;
    }
}
```

**Assumptions:** PostgreSQL, the two tables `processed_events` and `invoices` are declared per Section 9, and `OrderPaidEvent` is a DTO with `orderId`, `billingPeriod`, `amountCents`, `currency`. This example focuses on **dedup within the same database**; it omits full service validation, ledger, refunds, domain-specific transaction isolation, or conflict auditing.

Key point: when `InvoiceApplyService.applyOnce` returns, the transaction has committed successfully (assuming no exceptions and a properly working transaction manager). If `INSERT invoice` or `SELECT` fails, the transaction rolls back, and **the marker insert also rolls back**, allowing the next delivery to retry.

**Conflict policy:** the code throws an exception on the same business key with mismatched amount/currency. Production must classify this as **PERMANENT_CONFLICT**, persist the case in an **error store/quarantine**, and alert, avoiding infinite requeue. Do not treat `COUNT(*)=1` as sufficient to distinguish all valid revisions if the domain permits editing invoices; update the contract to match actual business rules.

### 12.2. Spring Listener Reading Both Message Property and Payload

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingInvoiceListener {
    private final InvoiceApplyService service;

    public BillingInvoiceListener(InvoiceApplyService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.paid.work")
    public void onMessage(Message message) {
        String messageId =
                message.getMessageProperties().getMessageId();

        // Parser/schema/tenant resolver implemented by application.
        OrderPaidEvent event =
                OrderPaidEvent.fromJson(message.getBody());

        if (messageId == null ||
                !messageId.equals(event.eventId())) {
            throw new InvalidEventException(
                    "Missing/mismatching event identity");
        }

        ApplyResult result = service.applyOnce(
                event.tenantId(), event.eventId(), event);
        // Do not call basicAck here with Spring AUTO:
        // container ACKs when listener returns normally.
    }
}
```

`OrderPaidEvent.fromJson`, `InvalidEventException`, and domain classes are **templates to implement**, not built-in Spring AMQP APIs. `event.tenantId()` must be verified against the principal/source rather than blindly trusted from the body.

### 12.3. Distinguishing Spring AUTO and AMQP autoAck

With Spring `AcknowledgeMode.AUTO`, the listener container typically ACKs after the method **returns normally**. This differs completely from AMQP `autoAck=true` (where the broker considers the delivery settled without waiting for an application ACK). When a listener throws an error:

- The error handler and retry advice decide reject/requeue per configuration.
- For permanent identity/schema conflicts, use `AmqpRejectAndDontRequeueException` or a custom recoverer per policy, **routing to a provisioned quarantine**.
- For transient DB failures, use bounded retries/backoff, never turning an error into a **success ACK**.
- If a listener returns immediately and processes async fire-and-forget, the container may ACK **before DB commit**, breaking message preservation. Use an appropriate async acknowledgement contract or process synchronously in basic scenarios.

### 12.4. Why Isn't `@Transactional` on the Listener Enough?

`@Transactional` only manages resources supported by the transaction manager. A handler that updates PostgreSQL, calls an external payment API, and ACKs RabbitMQ does not automatically form a distributed atomic transaction. A safer pattern is:

```text
RabbitMQ message
    ↓
DB transaction:
    - processed_events marker
    - business state update
    - outbox intent for external side effect
    ↓
COMMIT
    ↓
Consumer ACK
    ↓
Outbox relay → external API with stable idempotency key
```

Never call a payment gateway and write `processed_events` afterward while assuming a PostgreSQL transaction can roll back the gateway charge if the DB commit fails.

## 13. Two Messages with Different IDs: Business Uniqueness Is the Final Barrier

A common example in invoicing systems:

```json
{
  "messageId": "evt-A",
  "eventId": "evt-A",
  "tenantId": "tenant-blue",
  "orderId": "order-42",
  "invoiceType": "FINAL",
  "billingPeriod": "2026-11",
  "amountCents": 125000,
  "currency": "USD"
}
```

Next message:

```json
{
  "messageId": "evt-B",
  "eventId": "evt-B",
  "tenantId": "tenant-blue",
  "orderId": "order-42",
  "invoiceType": "FINAL",
  "billingPeriod": "2026-11",
  "amountCents": 125000,
  "currency": "USD"
}
```

When both messages arrive in `billing.work`:

| Layer | `evt-A` | `evt-B` | Result |
| --- | --- | --- | --- |
| Event dedup `(group,eventId)` | Absent → process | Different ID → also absent | Both treated as new events |
| Unique invoice business key | Absent → insert | Present → do not insert | **Only one invoice** |
| Payload consistency | Correct amount/currency | Same amount/currency | Can treat as business already applied |
| ACK | After commit | After verifying invariant in transaction | No infinite retry loop |

If `evt-B` changes `amountCents=999999`, the outcome differs: **same business operation key, conflicting content**. Do not skip it as "same ID", and do not create a new invoice. This requires **conflict/quarantine, auditing, and a business decision**.

## 14. Key Contracts Should Be Explicit in the Schema/Event

A clear event contract:

```json
{
  "eventId": "evt-42",
  "eventType": "OrderPaid",
  "schemaVersion": 3,
  "source": "order-service",
  "tenantId": "tenant-blue",
  "aggregateId": "order-42",
  "aggregateVersion": 8,
  "correlationId": "req-99",
  "causationId": "cmd-pay-77",
  "operation": {
    "type": "CAPTURE_PAYMENT",
    "paymentRequestId": "pay-77"
  },
  "payload": {
    "amountCents": 125000,
    "currency": "USD"
  }
}
```

### Recommended Contract

- `eventId`: unique within the defined scope; **unchanged when replaying the same domain event**.
- `BasicProperties.messageId=eventId`: consistent convention if consumers use `messageId` for event dedup.
- `aggregateId/aggregateVersion`: serves sequencing/projections; **do not use `aggregateId` alone** for event dedup.
- `paymentRequestId`: key for the **payment operation** if business rules require one capture per request.
- `correlationId/causationId`: traces relationships between steps; **not a dedup key by default**.
- `schemaVersion`: helps parsers understand the format; bumping `schemaVersion` **does not turn an existing business event into a new event**.
- `source`/`tenantId`: namespace if needed; verify authorization from the true source.

**Schema evolution:** if an old event is replayed after a schema upgrade, keep the original `eventId`. If the goal is **rebuilding a projection** from old events, use a separate `projectionVersion/rebuildScope` to permit recomputation rather than changing domain event IDs regardless of downstream side effects.

## 15. External Side Effects: Payments, Emails, and HTTP Do Not Share a DB Transaction

If a consumer updates a database **and** calls an external system, `processed_events` alone may not suffice to prevent repeated side effects. One of the hardest failure windows:

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant C as Payment consumer
    participant PG as Payment gateway
    participant DB as Application DB
    MQ-->>C: Deliver evt-42
    C->>PG: Capture payment pay-7
    PG-->>C: HTTP 200 CAPTURED
    Note over C: Process crashes before DB commit/ACK
    MQ-->>C: Redelivery evt-42
    C->>DB: No processed marker yet
    Note over C: Calling capture with a new ID risks charging twice
```

Even with the same `messageId`, **there is no DB marker** because the transaction never committed. If the gateway API does not support idempotency or status queries, the system cannot reliably deduce from RabbitMQ alone whether the first capture occurred.

### 15.1. Keep the External Idempotency Key Stable

If the gateway supports an idempotency key, the application should use a stable **business operation ID**:

```text
paymentRequestId = pay-7
external idempotency key = merchant-12:CAPTURE:pay-7

RabbitMQ attempt 1:
  messageId=evt-A
  paymentRequestId=pay-7

RabbitMQ attempt 2 / re-drive:
  messageId=evt-A or evt-B
  paymentRequestId=pay-7

All gateway requests use the SAME external idempotency key.
```

The key `merchant-12:CAPTURE:pay-7` is illustrative; ensure compliance with the actual gateway's length/charset limits, idempotency retention period, and response semantics. **Not every API retains idempotency keys forever**: if the provider cache expires, a late retry can still create a new charge, so the application needs reconciliation/ledgers.

### 15.2. Workflow Combining State Store and External API

```mermaid
flowchart TD
    D["RabbitMQ delivery"] --> L["Claim operationId<br/>durable state + lease"]
    L --> S{"Operation status?"}
    S -->|COMPLETED| A["ACK delivery, do not call again"]
    S -->|PROCESSING by another worker| H["Bounded defer/hold<br/>do not blindly ACK"]
    S -->|NEW/RETRYABLE| E["Call external API<br/>stable idempotency key"]
    E --> R{"External response"}
    R -->|Success| COM["Commit COMPLETED + result"]
    COM --> A
    R -->|Timeout/unknown| U["Persist UNKNOWN<br/>query status/reconcile"]
    U --> A2["ACK only after durable handoff"]
    R -->|Permanent conflict| F["Persist FAILED_FINAL<br/>quarantine"]
    F --> A2
```

**Critical checkpoint:** when an external side effect is in `UNKNOWN` state, do not assume an HTTP timeout means definite failure; do not generate a new idempotency key to "try fresh". If the external API does not support dedup keys, you can only build risk-mitigation/reconciliation/compensation workflows, not promise absolute exactly-once.

### 15.3. Idempotent APIs Usually Also Require Payload Consistency

A payment request with the same idempotency key that later changes `amount=125000` to `amount=500000` **must not** be automatically treated as the same valid operation. Store the **request fingerprint and expected result** for the business operation. When a key is reused with a different payload, return a conflict error and alert rather than executing the new request.

### 15.4. Emails and Webhooks Also Have Business Uniqueness

A `CustomerRegistered` message can be redelivered. If the requirement is "send at most one welcome email in campaign X", the right business ID is **`(customerId, campaignId, messagePurpose)`**, not necessarily `eventId`. Conversely, if the same customer is allowed to receive **multiple legitimate notifications**, using `customerId` alone drops subsequent sends.

With an email provider lacking an idempotent send API, persist the **send intent** and track the provider message/status; upon timeout after sending, move to reconciliation or accept an at-least-once strategy that may send duplicates per business agreement. Never use `messageId` to claim emails cannot possibly be sent twice.

## 16. In-Progress Markers, Leases, and Fencing: When Effects Cannot Share a Transaction

The **marker + effect in one DB transaction** pattern from Section 9 is strong, but an external API call may take seconds or time out ambiguously. Never hold a PostgreSQL transaction open across a network call. When splitting across transactions, persist explicit states:

```text
NEW → PROCESSING → COMPLETED
           ├────→ UNKNOWN → RECONCILING → COMPLETED/FAILED_FINAL
           ├────→ RETRY_READY
           └────→ FAILED_FINAL
```

### 16.1. Operation Idempotency Table

```sql
CREATE TABLE business_operations (
    tenant_id         VARCHAR(80) NOT NULL,
    operation_type    VARCHAR(80) NOT NULL,
    operation_id      VARCHAR(160) NOT NULL,
    payload_digest    VARCHAR(128) NOT NULL,
    status            VARCHAR(30) NOT NULL,
    result_reference  VARCHAR(160),
    lease_owner       VARCHAR(120),
    lease_until       TIMESTAMPTZ,
    generation        BIGINT NOT NULL DEFAULT 0,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_type, operation_id)
);
```

Here `payload_digest` only helps **detect same key with different payload**, not serve as the primary ID source. The digest must be computed over **canonical business fields** using a controlled algorithm and canonicalization version; if the data contains guessable secrets, consider HMAC or storing encrypted fields instead of exposing raw hashes.

### 16.2. Distinguishing Three Marker States

| Marker State | Meaning | What Should a Consumer Receiving the Same Operation ID Do? |
| --- | --- | --- |
| `COMPLETED` | Business outcome committed/reconciled | Do not re-execute side effect; return/record prior result |
| `PROCESSING` (lease valid) | Another worker currently holds processing rights | Do not run in parallel; defer/wait with bounds |
| `PROCESSING` (lease expired) | Owner may have died or stalled | Claim new generation with fencing; reconcile prior effect before retrying |
| `UNKNOWN` | Side effect may already have occurred | Query downstream/idempotency status; do not blindly resend |
| `FAILED_FINAL` | Concluded not to auto-retry | Quarantine/manual review per policy |
| `RETRY_READY` | Confirmed eligible for retry | Claim within budget, using the same business operation ID |

**Never treat a committed `PROCESSING` marker as "already finished".** If every duplicate is ACKed simply because a row exists, in-flight work can be lost when the owning worker actually died.

### 16.3. Lease and Fencing Generation

```text
Operation pay-7:
  Generation=12, owner=worker-A
  Lease timeout

Worker B claims:
  Generation=13, owner=worker-B

Worker A wakes up, tries to write result with generation=12
  UPDATE ... WHERE generation=12 → 0 rows
  Cannot overwrite worker B's state
```

Fencing protects the **state store**, but **does not automatically stop an already in-flight HTTP request** from affecting the gateway. Hence a stable gateway idempotency key/reconciliation is still needed. A lease too short causes overlaps; a lease too long slows recovery. Size it based on real timeouts/heartbeats and monitor expired leases.

### 16.4. Combining Outbox and Inbox

```mermaid
flowchart LR
    MQ["RabbitMQ delivery"] --> IN["Inbox/processed_events<br/>consumerGroup + eventId"]
    IN --> TX["DB transaction<br/>business intent + op key"]
    TX --> OUT["Outbox command<br/>operationId=pay-7"]
    OUT --> RELAY["External API worker"]
    RELAY --> API["Gateway idempotency<br/>merchant:CAPTURE:pay-7"]
    API --> REC["Business result<br/>COMPLETED / UNKNOWN"]
```

The consumer only ACKs RabbitMQ after the **DB transaction storing inbox/intent** succeeds. The outbox worker then executes the external side effect with idempotency. This decoupling reduces reliance on the broker delivery lifecycle, while introducing operational duties for **outbox/inbox backlogs, retention, leases, and deadlines**.

## 17. Ordering and Versions: `messageId` Is Insufficient to Protect State

Even if event IDs are deduplicated perfectly, two valid events with different IDs can arrive **out of order**:

```text
Order-42:
  evt-8  version=8  PAID
  evt-9  version=9  SHIPPED

RabbitMQ delivers evt-9 before evt-8.
```

If the consumer only checks `processed_events(eventId)`, both are new, and `SHIPPED` can commit before `PAID`. You must add **aggregate version/sequence**:

```sql
-- Example version-guarded projection update:
UPDATE order_projection
SET status = :next_status,
    aggregate_version = :incoming_version
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND aggregate_version = :incoming_version - 1;
```

Affected rows result:

- `1`: transition can be applied if business rules are valid.
- `0`: must distinguish **duplicate/stale**, **version gap**, **missing aggregate**, or **concurrent update conflict**; do not ACK and drop an event without a recovery source.

### 17.1. When Encountering a Version Gap

If version 9 arrives before 8 and the consumer holds 9 **unacked** with `prefetch=1` while 8 sits behind it in the same queue, a **deadlock** can occur. Instead of waiting indefinitely:

1. Persist event 9 in a **durable inbox/hold store keyed by `(aggregateId, version)`**.
2. ACK delivery 9 **only after the inbox commit**.
3. Continue consuming version 8 and apply it if valid.
4. Then pull event 9 from the inbox and apply it.
5. If version 8 does not arrive within a timeout, investigate the source/outbox and reconcile.

### 17.2. When Replaying Projections

A new projection may need to **re-read all historical events to recompute state**; that is not a "duplicate delivery to discard". You can use:

```text
Original effect scope: orders-projection-v1
Rebuild effect scope:  orders-projection-v2-rebuild
```

Within the rebuild scope, reapplying the same `eventId` is **intentional** for the new projection. However, **never re-run external payments/emails** under a rebuild scope: those are non-replayable side effects. Separate **pure projections** from **irreversible side effects** and define each consumer effect's scope explicitly.

## 18. Multi-Queue Fanout: Each Consumer Group Has the Right to Process the Same Event

RabbitMQ exchange `orders.events` can route `OrderPaid(evt-42)` to multiple queues:

```mermaid
flowchart TB
    EX["orders.events<br/>topic exchange"] -->|"order.paid"| BQ["billing.jobs"]
    EX -->|"order.paid"| AQ["audit.jobs"]
    EX -->|"order.paid"| NQ["notification.jobs"]
    BQ --> B["Billing effect<br/>scope=billing"]
    AQ --> A["Audit effect<br/>scope=audit"]
    NQ --> N["Notification effect<br/>scope=notification"]
```

These are **not duplicates to suppress across queues**. Billing, Audit, and Notification have **three independent processing obligations**. If a global unique marker on `eventId=evt-42` alone is used, whichever consumer commits first can cause the other two to **drop valid work**.

| Queue / Consumer Effect | Valid Dedup Key | Additional Business Key |
| --- | --- | --- |
| `billing.jobs` | `(tenant, billing, evt-42)` | `(tenant, paymentRequestId)` |
| `audit.jobs` | `(tenant, audit, evt-42)` | `(tenant, auditEventId)` per contract |
| `notification.jobs` | `(tenant, notification, evt-42)` | `(customerId, campaignId, purpose)` |

If one event must send **two independent notification types** within the same consumer group, separate the effect scopes or place both effects in an atomic transaction; never mark the whole `processed(evt-42)` as succeeded before both obligations are durably persisted.

### Re-Driving from DLQ Can Also Produce Copies in Other Groups

Suppose only Audit failed, and an operator republishes `evt-42` to the **original exchange**. The broker can route it again to **Billing and Notification** even though those two groups already succeeded. Each group must have independent dedup; better yet, **route retries scoped specifically to the target consumer group** when the business only wants to replay Audit.

## 19. Retention: How Long Should Deduplication Keys Be Remembered?

A dedup design often works well at launch, until months later the ops team schedules a job to **delete all `processed_events` older than 7 days** to save space. If a DLQ is re-driven after 30 days, the same event can be reprocessed because its marker was deleted.

### 19.1. Timelines to Include in the Equation

```text
T0               Event emitted for the first time
T0 + 1h          Consumer applied it, wrote processed marker
T0 + 7d          Cleanup job deletes old markers
T0 + 30d         Operator re-drives event from DLQ
                  -> Marker gone, duplicate can be reapplied
```

**Idempotency retention must match the replay window**, not merely how long a message normally sits in a queue. Replay sources include:

- Consumer redeliveries after failover/restart.
- Publisher outbox holding pending items during a broker resource alarm.
- DLQ/quarantine awaiting daily/weekly operator triage.
- Batch reprocessing, backup restores, projection rebuilds.
- Client retries per API contract.
- Financial side effects with long verification/settlement lifecycles.

### 19.2. Distinguishing Markers and Business Constraints

| Evidence | Typical Retention per Contract | When Deleted |
| --- | --- | --- |
| `processed_events(eventId)` | At least long enough for replay windows/SLAs | Old events may be treated as new |
| `invoices` with unique invoice business key | Business record lifecycle | No proof remains that invoice was created |
| `business_operations(paymentRequestId)` | Idempotency/settlement window | Old payment operation may re-run |
| API idempotency response cache | Published client retry window | Expired client retries may become new requests |
| DLQ/quarantine record | Triage and compliance rules | Lose ability to recover failed events |
| Outbox event | Until publish confirmed/replay audit per policy | May lose source for republishing |

**Business unique constraints can outlive short-term markers.** For instance, even if `processed_events` is purged after 90 days, a unique invoice key can still block duplicate invoice creation. Still, do not wipe out markers while other side effects lack **equivalent constraints**.

### 19.3. Bounded Storage Strategies

- Use **time/scope partitioning** and archive markers properly instead of keeping one unbounded hot table.
- For non-repeatable side effects like payments, retain **business operations/results** long-term per domain regulations.
- If markers must be deleted, define a **max supported replay age** and block/manually review events too old to reconcile.
- Keep **schema version, event type/source/scope** sufficient to interpret historical keys.
- Ensure **outbox/inbox/DLQ** retentions do not conflict unexpectedly.
- Privacy deletions/anonymization must still comply with data policies; references/tombstones without raw PII can be used where permitted.

**There is no universal retention period for every system.** Each consumer effect needs an explicit replay/retention contract adequate to uphold deduplication.

## 20. "Same Key, Different Payload" Is a Conflict, Not a Harmless Duplicate

Suppose a client sends:

```json
{
  "idempotencyKey": "pay-42",
  "orderId": "order-7",
  "amountCents": 125000,
  "currency": "USD"
}
```

And later resends:

```json
{
  "idempotencyKey": "pay-42",
  "orderId": "order-7",
  "amountCents": 150000,
  "currency": "USD"
}
```

Same `idempotencyKey`, different amount. If the code simply says "key exists → return success", the user may think `150000` was charged when only `125000` occurred. If the code says "key is new/amount changed → proceed", it violates the meaning of an idempotency key.

### 20.1. Classifying Three Cases

| Key | Payload per Business Contract | Handling |
| --- | --- | --- |
| **Does not exist** | Valid | Claim operation, execute fresh |
| **Already exists** | Semantically equivalent | Return prior result / ACK duplicate after verifying state |
| **Already exists** | Non-equivalent / conflict | Raise `IDEMPOTENCY_KEY_CONFLICT`, do not execute new side effect |

**Do not use raw JSON byte equality** if non-essential fields like `requestedAt`, field order, or whitespace can change while representing the same request. Conversely, never ignore critical fields like `amount`, `currency`, `payee`, `invoiceType`. Define **versioned canonicalization** and check domain equivalence.

### 20.2. Normalizing Keys Before Storage

Rules to decide:

- Are `pay-42` and `PAY-42` **the same or different**?
- Are `2026-11-01T00:00:00Z` and `2026-11-01T07:00:00+07:00` the same instant?
- Are `1250.00` and `1250` the same amount? Prefer **integer minor units** where the business allows.
- Unicode normalization in external references.
- Do `null`/missing/empty string mean the same thing?
- Which timezone governs `invoicePeriod`? Is a standard `[start,end)` interval used?

Do not blindly apply `String.trim().toLowerCase()` to every field regardless of semantics; some provider IDs or tokens are case-sensitive.

### 20.3. Payload Hashing Does Not Solve Business Identity

Some systems take `SHA-256(body)` as the dedup key. This carries risks:

1. Two **independently valid requests** with identical bodies get treated as duplicates.
2. Adding a timestamp/tracing field to the same request yields a different hash.
3. Inconsistent canonical JSON produces unstable hashes across languages.
4. Hashes lack **scope/effect identity**, risking merging across consumers.
5. Exposing hashes of guessable data can leak information via dictionary attacks.

Use hashes/fingerprints to **check for conflicts on an already-chosen business idempotency key**, not to replace selecting a logical operation ID.

## 21. DLX, Retries, Quorum Queues, and Dedupe Reliability

Dedup must withstand the very RabbitMQ mechanisms developers use to make systems more reliable:

### 21.1. Consumer Manual ACK and Redelivery

`basicAck(tag,false)` settles a **delivery** on the channel, not business state. The right flow for effects in the same database:

```text
Receive → validate → DB transaction (marker + business effect)
        → COMMIT OK → consumer basicAck
```

If DB commit succeeds and the ACK is lost, RabbitMQ can redeliver; the unique marker keeps reprocessing safe. If the ACK is sent before DB commit and the process crashes, the broker may consider the delivery finished and **not redeliver**, even though the business effect never occurred.

### 21.2. Publisher Confirms and Outbox Replay

Publisher ACK confirms the broker accepted the publish per its semantics, not that the consumer completed. If a publisher ACK is lost, relay retries can cause the same `eventId` to appear in **multiple message copies**; deduplicating by a stable event ID filters them in the application.

### 21.3. Dead-Lettering, TTL Retries, and Manual Re-Drive

RabbitMQ can add `x-death` when a message is dead-lettered, and a TTL retry queue can route messages back to the source after a delay. Do not alter the business `eventId` across the retry lane, **unless genuinely creating a new business event per contract**.

For DLQs:

- Source queues need valid DLX/DLRK/bindings for messages to reach the DLQ.
- DLQs must have an owner, retention, and re-drive policy.
- Re-drive **preserves the same logical event ID** when replaying the same event.
- If it is actually a new **compensating command**, create a new `commandId`, set `causationId` to the old event, and guard the business effect with its own key.

### 21.4. Quorum Queues Do Not Auto-Dedupe by `messageId`

Quorum queues manage replicated queue availability/durability per their semantics; they **do not turn `BasicProperties.messageId` into a broker-wide unique dedup key**. Quorum `delivery-limit` caps redelivery loops, yet does not know whether an invoice was created or a gateway captured payment. Business dedup must remain in application/domain state.

### 21.5. SAC Does Not Replace Business Idempotency

Single Active Consumer limits **one active consumer registration per queue**, yet an active consumer can still process multiple deliveries concurrently (`prefetch>1` + async tasks). If it crashes after commit before ACK, the standby can receive redeliveries. Unique keys, transactions, and idempotency are still needed.

**No single RabbitMQ switch replaces everything:** `durable`, `persistent`, `publisher confirms`, `consumer ACK`, `quorum`, `SAC`, and `DLX` each solve **different layers of problems**. Proper deduplication requires **business identity + durable state + atomic effects**.

## 22. Monitoring: Measure Duplicates at the Right Layer

A system with many **duplicate deliveries** yet **zero duplicate business effects** may be operating completely correctly under an at-least-once design. Conversely, a system with zero `redelivered=true` flags can still execute **two identical-intent payment requests** because the publisher generated two new `messageId`s.

### 22.1. Metrics to Track

| Group | Metric / Observable | Interpretation |
| --- | --- | --- |
| Broker delivery | Delivery rate, redelivery rate, ready/unacked | Are replays or crash/ACK losses occurring? |
| Producer/outbox | Outbox retry count, publisher confirm timeouts | Why might the producer be publishing duplicates? |
| Event dedup | `event_duplicate_skipped_total` | Same event ID received multiple times in a scope |
| Business dedup | `business_operation_already_applied_total` | Different event IDs requesting the same operation |
| Identity quality | `message_id_missing_total`, `event_id_mismatch_total` | Publisher violating identity contract |
| Conflict | `idempotency_conflict_total` | Same operation key, mismatched payload/result |
| Transaction | Unique constraint conflict/retry count, commit latency | Is the DB experiencing races/lock contention? |
| Processing state | `operation_inflight`, `operation_unknown`, stale leases | Is work stalled or outcomes unknown? |
| Retention | Oldest processed marker, upcoming cleanup, replay age | Are markers being deleted before the replay window? |
| External effects | Gateway idempotency hit/status reconciliation | Are external calls being re-invoked? |
| Business invariant | Double invoice/charge detected, version conflict | Are **business outcomes** being violated? |
| DLQ | DLQ ready/age/re-drive rate | Could old events return past retention? |

The metric names in the table are **design concepts**, not all automatically exported by RabbitMQ. The application must instrument dedup decisions and state transitions.

### 22.2. Illustrative Application Metric Names

```text
message_identity_missing_total{producer,consumer_group}
message_identity_conflict_total{consumer_group,error_type}
event_dedup_skipped_total{consumer_group}
business_operation_dedup_total{effect_type}
business_operation_unknown_total{effect_type}
business_operation_reconcile_total{effect_type,outcome}
consumer_transaction_conflict_total{consumer_group}
business_duplicate_effect_detected_total{effect_type}
processed_marker_retention_age_seconds{consumer_group}
dlq_redrive_replayed_total{consumer_group}
```

Never use `messageId`, `eventId`, `customerId`, or `orderId` as **unbounded-cardinality Prometheus labels**. Keep those IDs in structured logs/traces with appropriate access controls and retention. Metrics per producer/consumer group/effect type should have bounded label sets.

### 22.3. Illustrative Logs for Two Layers of Deduplication

```text
INFO event-received messageId=evt-42 eventId=evt-42
     consumerGroup=billing tenant=tenant-blue
INFO event-marker-inserted eventId=evt-42
INFO invoice-created invoiceKey=order-42:FINAL:2026-11
INFO transaction-committed eventId=evt-42
INFO delivery-acked eventId=evt-42

WARN event-duplicate-skipped eventId=evt-42
     consumerGroup=billing reason=marker-exists

INFO event-received messageId=evt-99 eventId=evt-99
INFO invoice-already-applied invoiceKey=order-42:FINAL:2026-11
     eventId=evt-99 reason=same-business-operation
```

Logs are **illustrative and application-emitted**; RabbitMQ does not log all business events by itself. If sensitive data is present, use safe references/IDs or enterprise-standard masking.

### 22.4. Alerts Should Distinguish Benign Duplicates from Anomalies

Occasionally, a rise in `event_dedup_skipped_total` after a rolling deployment is a predictable result of consumer crashes after commit and does not necessarily mean data loss. However, investigate if:

- `idempotency_conflict_total` spikes: **same key, different payload**.
- `message_id_missing_total` jumps after a producer release.
- Event replay age exceeds marker retention.
- `business_duplicate_effect_detected_total > 0` for critical effects.
- `UNKNOWN` operations accumulate and are not reconciled within SLA.
- Duplicate publisher attempts rise due to blocked broker / confirm timeouts.
- DLQ re-drives cause multiple consumer groups to reprocess.

**Ultimate measure of success:** not just a "high dedup hit rate", but that **every business operation produces a valid, reconcilable outcome**, even under duplicates, retries, and crashes.

## 23. Runbook: Duplicate Invoice Detected Despite `messageId`

When an operator reports that `order-42` has two invoices, determine whether this is a **duplicate message**, a **duplicate operation**, or a **business contract allowing multiple invoices**.

### Step 1 — Select the Business-Effect Source of Truth

Collect:

- Both `invoiceId`s, `tenantId`, `orderId`, `invoiceType`, `billingPeriod`, amount/currency.
- Event IDs and `BasicProperties.messageId` from structured logs if available.
- `paymentRequestId`/`commandId`, correlation/causation IDs.
- Source system, consumer group, deployments, and DB commit timestamps.
- Does a unique invoice key exist in the DB? If so, are the scope/columns right?

Do not look solely at RabbitMQ Management queue depth, because it **does not show how many invoices were created**.

### Step 2 — Reconcile IDs Along Both Axes

| Finding | Likely Cause | Remediation |
| --- | --- | --- |
| Same `messageId`, same `eventId`, two invoices | Marker not atomic with effect, wrong scope, or retention lost | Transaction + unique constraint + audit |
| Different `messageId`, same `eventId`, two invoices | Producer did not attach stable property; consumer trusted `messageId` only | Dedupe by stable `eventId` + contract |
| Different `messageId`, different `eventId`, same payment request | Missing business dedup | Unique operation ID + downstream idempotency |
| Same `orderId`, different invoiceType/period | Possibly two legitimate operations | Check domain contract; do not delete by mistake |
| Same key, different amount | Conflict, not a benign duplicate | Quarantine/reconciliation |
| Billing and Audit same `eventId` | Two different consumer effects | Scope marker by `consumerGroup` |
| DLQ re-drive of old message after cleanup | Marker retention too short | Fix retention, business constraint |
| External gateway charged twice while DB marker has one | Gateway call outside transaction | External idempotency key/status reconciliation |

### Step 3 — Check ACK and Retry Flow

1. Did consumer ACK **before or after** DB commit?
2. Did publisher confirm time out and did the outbox relay generate a new `messageId`?
3. Does the Spring listener use `@Async void` or fire-and-forget causing early ACK?
4. Do DLX/retry queue/re-drive preserve the old `eventId`?
5. Are multiple replicas checking `exists` then inserting outside a transaction?
6. Is a `Redis SETNX`/cache marker being set before the effect?
7. Are `406 unknown delivery tag` errors, channel reconnects, or stale consumers causing repeats?
8. Is there a source of truth to reconcile external API outcomes on timeout?

### Step 4 — Inspect Constraints and Schema

For PostgreSQL, use appropriate **read-only** queries in an authorized environment, e.g.:

```sql
-- Check invoices by business key.
SELECT tenant_id, order_id, invoice_type, billing_period,
       COUNT(*) AS invoice_count
FROM invoices
GROUP BY tenant_id, order_id, invoice_type, billing_period
HAVING COUNT(*) > 1;

-- Check marker for the right scope/event if needed.
SELECT tenant_id, consumer_group, event_id, processed_at
FROM processed_events
WHERE event_id = :event_id;
```

These queries follow the **article's example schema**, not RabbitMQ internal tables. When a system already has duplicate data, **do not add a unique constraint via a data-destroying script**; classify which invoice is valid, audit, and compensate per accounting policy with a controlled migration.

### Step 5 — Check Topology If Re-Driven or Multiple Consumer Groups Exist

```bash
# Read-only examples, adjust vhost per infrastructure:
rabbitmqctl list_queues -p /orders \
  name type consumers messages_ready messages_unacknowledged
rabbitmqctl list_bindings -p /orders \
  source_name destination_name routing_key
rabbitmqctl list_policies -p /orders
```

`\` is POSIX shell line-continuation syntax; in PowerShell put each command on one line. Use Management UI/HTTP API to read metadata and verify DLX/queues/bindings; **never purge/delete queues** to test deduplication.

### Step 6 — Contain the Incident and Recover

If duplicate side effects are detected:

1. **Throttle/pause the faulty side-effect source** while keeping events/outbox/inbox durable.
2. Block in-progress business operations sharing unclear keys; move to `UNKNOWN`/manual review.
3. Fix the **identity contract or unique constraints** and test before reopening.
4. Check migrations of idempotency keys/payload digests/retention.
5. Reconcile/compensate duplicate invoices/payments per approved business process.
6. Re-drive with an exact scope, rather than broadcasting events across all consumer groups indiscriminately.
7. Verify business invariants, completion, and audit trails.

Never automatically **refund, delete invoices, or purge data** solely upon a duplicate alert; these actions have business consequences requiring owner approval.

## 24. Incident Matrix: Which Key Protects Against What?

| Situation | Appropriate Key | What Else Is Needed? |
| --- | --- | --- |
| Consumer redelivery same `messageId` | Stable `(group,messageId)` or `(group,eventId)` | Atomic processed marker |
| Publisher timeout then retry with different ID | Stable business event ID/read from outbox | Fix publisher identity, do not randomize per attempt |
| HTTP create order retry with old request ID | `(tenant,requestId)` | Payload conflict validation, response replay |
| Two domain events creating same final invoice | `(tenant,order,invoiceType,period)` | Unique constraint on invoice table |
| Payment capture with multiple request retries | `(merchant,paymentRequestId)` | Gateway idempotency, status reconciliation |
| One order with multiple valid payments | `paymentRequestId`, not `orderId` alone | Domain contract for multiple operations |
| Billing and Audit on same event | `(consumerGroup,eventId)` | Separate scopes/effects |
| Same ID, different payload | Operation key + canonical fingerprint | Conflict policy/quarantine |
| Event missing `messageId` | Validated payload `eventId` or quarantine | Never generate a UUID per delivery |
| DLQ re-drive after 30 days | Stable `eventId` + business unique key | Retention/replay contract |
| Quorum consumer failover | Stable `eventId` | Dedup transaction after redelivery |
| Version 9 arrives before 8 | `(aggregateId,version)` + `eventId` | Conditional transition/durable gap inbox |
| External API timeout after charge | Payment operation key | Reconcile, do not blind-retry |
| Worker A lease expires, B reprocesses | Operation ID + claim generation | Fencing/lease/idempotency |
| Projection rebuild | `(projectionScope,eventId)` | Separate rebuild scope, do not re-run external effects |
| Same `messageId` in two tenants | `(tenant,consumerGroup,messageId)` | Tenant authorization |
| Same body sent twice legitimately | Distinct logical operation IDs | Never use body hash as default key |
| Source message has multiple side effects | `(effectType,eventId)` or atomic joint transaction | Never mark whole event done while an effect is pending |

## 25. Security and Authorization of Idempotency Keys

Idempotency keys commonly appear in API headers, RabbitMQ properties, and databases. They can become an **attack surface** if senders can arbitrarily pick keys and results are served from cache without validating scope.

### 25.1. Principles to Apply

1. **Authenticate publisher/tenant** before selecting the namespace. A sender in tenant A must never use tenant B's event ID to retrieve results or block B's work.
2. **Never use an idempotency key as an access token**. The key identifies an operation; it does not prove the caller has permission on that resource.
3. Before returning a **cached prior processed result**, still check authorization, tenant isolation, and payload consistency.
4. Bound key length/charset to prevent DB index abuse, log injection, oversized properties, and high-cardinality metrics.
5. Set quotas on how many unique requests/keys a tenant can create.
6. Do not log sensitive payloads; hashes/fingerprints also need data security policies if they expose guessable values.
7. Encrypt/retain/back up `processed_events` and `business_operations` tables per data classification.
8. Separate queue/policy `configure` privileges from business consumer `read` and publisher `write` permissions.
9. Never use replay/re-drive as a path to bypass authorization or business invariants.

### 25.2. A Client-Supplied Key Is Not an Immutable Truth

For public APIs, a client may reuse the same key while altering the payload; the server must detect the conflict. For internal publishers, they can be more trusted if authenticated, yet still require **schema validation and unique constraints** to survive bugs or bad rollouts.

**Do not stake payment system safety solely on the promise "the producer will never generate duplicate IDs".** Underlying barriers need independent enforcement.

## 26. Hands-On Lab: Proving Correct Deduplication Under Failure Scenarios

**Environment:** development/test RabbitMQ or standalone container, `dedup-lab` vhost, test database, and synthetic data. Never process real payments, delete production queues, or deliberately break quorum on a live cluster. Exercises require **checking the database/side effects**, not merely counting ACKed messages.

### Exercise 1 — Stable `messageId` Across Publisher Retries

1. Create outbox event `eventId=evt-lab-1`, with fixed body and type.
2. Publish to a durable test queue with `messageId=evt-lab-1`.
3. Simulate the publisher missing the confirm, then **republish the same eventId**.
4. Have the consumer receive both copies; write marker `(billing,evt-lab-1)` in the DB.
5. Verify the event is applied once and the second copy is ACKed after finding the marker.

**PASS:** `messageId` stays constant across publish attempts, business effect count = 1, broker may deliver twice.

### Exercise 2 — Publisher Retry Generating New UUID Causes Duplicate Event

1. Publish the same logical event twice, using `messageId=uuid-A` and `uuid-B`.
2. Run a consumer that only dedupes by `messageId`; observe **two processed marker rows**.
3. Add a business unique constraint on the invoice operation key.
4. Re-run and verify invoice count = 1 despite two different event IDs.
5. Fix the publisher to use **eventId from the outbox** instead of generating a UUID on every publish attempt.

**PASS:** demonstrates the limitation of `messageId` and the protective role of business uniqueness.

### Exercise 3 — Using `orderId` Alone as Key Drops Legitimate Work

1. Create events `OrderCreated`, `OrderPaid`, `OrderShipped` all with `orderId=order-42`.
2. Test consumer uses `orderId` alone as dedup key; observe the last two events wrongly skipped.
3. Replace with `(consumerGroup,eventId)` to prevent replays and `(orderId,version)` for state transitions.
4. Verify the database transitions sequentially CREATED → PAID → SHIPPED per contract.

**PASS:** all three valid events are processed; replaying one event creates no second effect.

### Exercise 4 — Two Consumer Groups Receiving the Same Event

1. Bind `billing.jobs` and `audit.jobs` to `order.paid` in a test exchange.
2. Publish one event `evt-lab-4`.
3. Using **global `unique(eventId)`**, observe the second group can be wrongly skipped.
4. Fix the marker key to `(consumerGroup,eventId)` and re-run.
5. Verify Billing creates an invoice **once** and Audit writes an audit record **once**.

**PASS:** the same `eventId` produces two **intended side effects in two scopes**, without cross-group suppression.

### Exercise 5 — Concurrent Duplicates with PostgreSQL Unique Constraint

1. Start two workers receiving the same event ID (two published copies in the lab).
2. Use a barrier so both transactions prepare to insert the marker simultaneously.
3. Execute `INSERT ... ON CONFLICT DO NOTHING` and the business update **in one transaction**.
4. Observe one transaction inserts the marker; the other waits/receives a conflict per DB semantics.
5. Verify invoice count = 1, marker count = 1, and both deliveries are properly ACKed.

**PASS:** correctness does not depend on thread scheduling or in-memory checks.

### Exercise 6 — Crash Between Marker and Business Effect

1. Create a test handler that writes the marker and intentionally throws an exception **before the invoice insert** yet **within the same transaction**.
2. Verify the transaction rolls back the marker as well.
3. Let the broker redeliver the event.
4. This time the handler completes marker + effect and commits.
5. Verify invoice count = 1 and the marker is recorded properly.

**PASS:** no `COMPLETED` marker state exists without the business effect due to split commits.

### Exercise 7 — Crash After Commit, Before Consumer ACK

1. Consumer receives `evt-lab-7` and commits the processed marker + business effect.
2. Close the test consumer's connection **before ACKing the delivery**.
3. Let RabbitMQ redeliver on a new connection/channel.
4. Handler inspects the marker, skips creating a second invoice, and ACKs with the **new delivery tag**.
5. Verify `duplicate-skipped` metric increments and invoice count stays unchanged.

**PASS:** handles at-least-once redelivery cleanly without multiplying side effects.

### Exercise 8 — Two Different Event IDs, One Invoice Business Key

1. Send `evt-A` and `evt-B` with different IDs but the same `(tenant,orderId,invoiceType,period)`.
2. Use the same amount/currency; verify only one invoice is created.
3. Change `evt-B`'s amount to a different value.
4. Verify `IDEMPOTENCY_KEY_CONFLICT` is detected and no new invoice is created.
5. Record a quarantine case with an owner rather than requeuing infinitely.

**PASS:** distinguishes **business already applied** from **payload conflict**.

### Exercise 9 — Message Missing `messageId`

1. Publish a message without `BasicProperties.messageId`.
2. Verify the consumer does not generate a random UUID and treat it as a stable ID.
3. Under a mandatory-ID policy, route the message to a test quarantine queue.
4. Test a legacy adapter using a stable `eventId` in the payload with a verified durable mapping.
5. Redeliver/replay and verify the same logical event is still recognized properly.

**PASS:** no "new ID per delivery"; missing identity is clearly reported to the producer.

### Exercise 10 — Same Key, Different Payload

1. Create operation `paymentRequestId=pay-42`, amount=125000, currency=USD.
2. Client resends the same operation ID with amount=150000.
3. Verify policy returns conflict, neither executing a new payment nor reporting false success.
4. Resend the same key with an equivalent payload but different JSON field order.
5. Verify canonicalization recognizes it as the same request when allowed by the domain.

**PASS:** deduplication keys are always paired with content/contract checks.

### Exercise 11 — External Payment Timeout After Success

1. Mock gateway "capture succeeds, but HTTP response is dropped".
2. Consumer marks `UNKNOWN`, keeping `paymentRequestId` stable.
3. Simulate message redelivery and publisher replay.
4. Do not generate a new capture request ID; call the status API or retry with the **same idempotency key** per mock gateway contract.
5. Reconcile `CAPTURED`, record `COMPLETED`, and verify only one charge occurred.

**PASS:** `UNKNOWN` state is not treated as failed or duplicate-completed before evidence exists.

### Exercise 12 — Marker Cleanup Before DLQ Re-Drive

1. Create processed marker `evt-lab-12`; place a copy in the test DLQ.
2. Simulate running marker cleanup with retention **shorter than the DLQ age**.
3. Re-drive the event; demonstrate event dedup no longer has the marker.
4. Verify the business unique constraint still keeps effect count = 1 if supported by the effect.
5. Align retention with the replay window or block/manually review overly old events.

**PASS:** explains the retention–replay relationship and prevents unrecoverable side effects.

### Exercise 13 — Replay into a New Consumer Projection

1. An event `evt-lab-13` was already processed by Billing and `projection-v1`.
2. Create a new `projection-v2` requiring historical rebuild.
3. Choose scope `projection-v2`, allowing old events to update `projection-v2`.
4. Keep the Billing scope/operation key **preventing re-calling the gateway**.
5. Verify `projection-v2` is accurate and external side-effect count did not increase.

**PASS:** intentional rebuilds are not confused with duplicates on an already-completed effect.

### Exercise 14 — Lease Expiration and Stale Worker

1. Worker A claims `pay-42` with `generation=7`, status `PROCESSING`.
2. Let A's lease expire in a controlled manner, then worker B claims `generation=8`.
3. Worker A tries to commit a result using the old generation; DB rejects the update.
4. Worker B reconciles external status before issuing any further request.
5. Verify final operation is `COMPLETED` once per idempotency key.

**PASS:** fencing protects DB state; the system does not assume fencing alone stops external side effects.

### Exercise 15 — Re-Drive via Original Exchange to Multiple Queues

1. Publish `evt-lab-15` to a fanout/topic exchange: both Billing and Audit receive it.
2. Billing succeeds; Audit fails and enters the DLQ.
3. Re-drive the event via the original exchange in the lab; observe both groups may receive it again.
4. With per-group dedup, Billing skips the copy while Audit can process after the fix.
5. Compare with a designed **Audit-queue-only** re-drive path.

**PASS:** proper scoping and idempotency prevent repeated side effects in already-succeeded groups.

### Exercise 16 — Version Ordering Cannot Be Replaced by `eventId`

1. Create projection state `order-42 version=7`.
2. Publish `evt-v9` then `evt-v8`, with completely different IDs.
3. Using event dedup alone, demonstrate the risk of applying version 9 before 8.
4. Add conditional update `currentVersion=incomingVersion-1`.
5. Store version 9 in a durable inbox, ACK after inbox commit, and apply 8 then 9.

**PASS:** dedup and ordered-state consistency are verified **independently**.

### Consolidated Acceptance Matrix

| Criterion | Evidence |
| --- | --- |
| Message ID stability | Publisher retries/replays keep the same logical event ID |
| Event dedup | One effect for two deliveries of the same `eventId` |
| Business dedup | Two event IDs for the same operation do not create two effects |
| Multi-consumer scope | Billing and Audit can both complete the event |
| Concurrency | Unique constraint/transaction wins the race |
| ACK placement | Commit before ACK; redelivery after commit is safe |
| Identity validation | Missing/mismatching IDs are not ignored |
| Payload conflict | Same key different payload does not report false success |
| External API | Timeouts are reconciled using a stable provider idempotency key |
| Retention | Re-drives within/beyond windows do not multiply side effects |
| Ordering | Version gate independent of event dedup |
| Recovery | Lease/fencing and restart/replay recover cleanly |
| Observability | Measures event duplicates and business duplicates separately |

## 27. Case Study: "Already Deduplicated by `messageId`" Yet Charged Twice

A Checkout system sends payment commands to RabbitMQ. The team sets `BasicProperties.messageId=UUID.randomUUID()` every time the publisher calls `basicPublish`, and the consumer uses a `processed_messages(messageId)` table as its filter. They assume this prevents duplicates because each message has a unique UUID.

### 27.1. Incident Timeline

```text
10:00:00.000  User clicks PayOrder(order-42, paymentRequestId=pay-777)
10:00:00.050  Checkout creates messageId=msg-A, publishes PaymentCaptureRequested.
10:00:00.070  RabbitMQ accepts message; publisher confirm is lost on the network.
10:00:00.500  Checkout times out, retries with new UUID: messageId=msg-B.
10:00:00.520  RabbitMQ accepts the second message.
10:00:01.000  Consumer #1 processes msg-A: processed_messages lacks msg-A.
10:00:01.200  Consumer #2 processes msg-B: processed_messages lacks msg-B.
10:00:01.400  Both consumers call the gateway with different request IDs.
10:00:02.000  Gateway executes 2 captures for the same paymentRequestId.
10:00:02.100  Each consumer writes its own marker and ACKs.
```

All actions in the timeline are **simulated**. RabbitMQ did nothing wrong accepting two messages with different IDs. `processed_messages(messageId)` also did exactly what was asked: `msg-A` differs from `msg-B`. **The mistake lies in defining the identity of the same payment operation** and the order of effect vs. marker.

### 27.2. Assessment Table

| Initial Design | Problem |
| --- | --- |
| Assigning a new `messageId` on every `basicPublish` | Retrying the same event creates a new message ID |
| Deduplicating only by `messageId` | Fails to detect multiple events for the same payment operation |
| No `(merchantId,paymentRequestId)` unique business key | Two workers concurrently decide to execute payment |
| Gateway requests use different idempotency keys | Gateway treats them as two valid transactions |
| Marker written after external side effect | Crash/timeout between effect and marker causes repeats |
| Only measuring broker redelivery flag | Duplicate publishes do not necessarily have `redelivered=true` |

### 27.3. Fixed Design

```mermaid
flowchart TB
    A["PayOrder request<br/>paymentRequestId=pay-777"] --> V{"API identity + payload validation"}
    V --> OP["DB operation row<br/>unique(merchant,CAPTURE,pay-777)"]
    OP --> OUT["Transactional outbox<br/>eventId=evt-777"]
    OUT --> MQ["RabbitMQ<br/>messageId=evt-777"]
    MQ --> C["Billing consumer"]
    C --> E["Event dedup<br/>billing + evt-777"]
    E --> B["Business operation state<br/>merchant + pay-777"]
    B --> EXT["Gateway<br/>stable idempotency key"]
    EXT --> RESULT["COMPLETED / UNKNOWN + reconcile"]
```

Changes:

1. **API layer:** accept `paymentRequestId`/idempotency key from the request, check authorization and monetary fields; same key with different amount/currency returns conflict.
2. **Producer/outbox:** generate `eventId=evt-777` once in the transaction; all publisher attempts keep `messageId=evt-777`.
3. **Consumer event dedup:** marker `(consumerGroup=payment-capture,eventId=evt-777)` to tolerate broker redeliveries/replays.
4. **Business operation:** unique key `(merchantId,CAPTURE,paymentRequestId)` to prevent two event IDs from requesting the same capture.
5. **Gateway:** use the **same external idempotency key** across all retries per provider contract.
6. **Timeout:** if gateway outcome is unclear, enter `UNKNOWN` and reconcile rather than issuing a new request ID and capturing again.
7. **ACK:** only after safe transaction or durable handoff; publisher confirm callback does not decide business completion.
8. **Monitoring:** measure event duplicates, business duplicates, idempotency conflicts, unknown operations, and actual gateway captures.

### 27.4. What to Verify After Fixing

- Publish twice with the **same `eventId`**: only one payment side effect.
- Publish two **different event IDs with the same `pay-777`**: still only one payment side effect.
- Retry same `pay-777` with different amount: conflict, **no charge**.
- Crash after gateway success before DB commit: call again with old key/reconcile, no extra charge.
- Consumer ACK lost: redelivery deduplicated; each group has its own marker.
- Re-drive after a long time: business operation record/gateway contract still protects the effect.

**Lesson:** to prevent duplicate payments, a stable `messageId` helps, yet it is **not the ultimate business key**. The **payment request identifier** and the ability to store/reconcile results determine whether two charges occur.

## 28. Common Design Mistakes and Fixes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Treating `messageId` as a broker-generated unique ID | Messages can lack it or publishers can duplicate it | Producer contract to assign and validate ID |
| Generating a new UUID on each publish retry | Same event becomes two IDs | ID lives in outbox/logical event and is reused |
| Using `deliveryTag` for deduplication | Tag changes per channel/delivery | Stable event ID |
| Using `redelivered` to detect duplicates | Misses two distinct publish attempts | Durable event/business dedup |
| Using `orderId` alone | Skips valid transitions | Scoped event ID or operation ID |
| Using only `eventId` for payments | Two events with different IDs can still capture twice | `paymentRequestId`/business constraint |
| Global `unique(eventId)` across all queues | Other consumer groups get skipped | Scope `(consumerGroup,eventId)` |
| Forgetting tenant/source namespace | Collisions or cross-tenant leaks | Composite key + authorization |
| `if (!exists) insert` outside transaction | Two workers both pass the check | Unique constraint + atomic transaction |
| Committing marker before business effect | Crash causes event to be wrongly skipped | Marker and effect in same transaction |
| Writing marker only after external API | Crash after API causes duplicates | Stable external key + operation state/reconcile |
| RAM-only Redis/Set as sole truth | Restarts/replicas lose state | Durable DB/inbox/idempotency store |
| Seeing `PROCESSING` row and ACKing as duplicate | Effect may not have finished | Lease/fencing/status policy |
| Same key, different payload returns success | Returns wrong result and hides conflict | Canonical fingerprint + conflict handling |
| Using body hash as default key | Merges valid distinct requests; metadata changes hash | Logical operation ID |
| ACKing before DB commit | Broker will not redeliver even if effect incomplete | ACK after commit/handoff |
| Treating Quorum/SAC as exactly-once | Duplicate effects can still occur | Business idempotency |
| Changing `eventId` arbitrarily on DLQ re-drive | Loses logical event trail | Keep `eventId` when replaying the same event |
| Forgetting DLQ retry routing across multiple groups | Already-succeeded groups receive event again | Per-group dedup + scoped replay |
| Deleting markers after 7 days, replaying after 30 days | Old duplicate becomes a new event | Retention/replay window, business constraints |
| Auto-retrying external payment timeouts | Risks double charging | `UNKNOWN` + provider reconciliation |
| Ignoring ordering | Event applied once yet at wrong version | Conditional update + durable gap inbox |
| Putting IDs/payloads into metric labels | High cardinality and data leakage | Bounded labels, protected structured logs |
| Using idempotency key as an access token | Cross-tenant result exposure | Verify permissions, separate key from auth |

## 29. Review Questions

1. Who sets `BasicProperties.messageId`? Does RabbitMQ automatically assign a globally unique ID if the publisher omits it?
2. Why cannot `deliveryTag` be used as a dedup key across consumer reconnects/failovers?
3. What `messageId` value must a publisher retry preserve after a confirm timeout to deduplicate the same logical event?
4. If every publish retry generates a new UUID, what fails in a `messageId`-based dedup system?
5. How does `eventId` differ from `orderId`? Why not use `orderId` alone for all events?
6. What is the difference between **event/message dedup** and **business-operation idempotency**?
7. Two events `evt-A` and `evt-B` with different IDs both request invoice `(order-42,FINAL,2026-11)`. Which constraint is needed for protection?
8. If an order is allowed multiple payment requests, should the business key be `orderId` alone?
9. Why shouldn't Billing and Audit share a single global `unique(eventId)` if they perform two separate tasks?
10. When should `(tenantId,consumerGroup,eventId)` be used instead of `(consumerGroup,eventId)`?
11. Why is `if (!exists) insert` insufficient under concurrency?
12. What does the `INSERT processed_events ... ON CONFLICT DO NOTHING` pattern protect?
13. Why must the marker and invoice update be in the same transaction?
14. If DB commit succeeds but the RabbitMQ consumer ACK is lost, what happens and how is it handled?
15. If a consumer ACKs **before** DB commit and the process crashes, is RabbitMQ guaranteed to redeliver?
16. Same `paymentRequestId` with different amount/currency: benign duplicate or conflict?
17. Why can taking SHA-256 of raw JSON as a dedup key fail?
18. Are `correlationId`, `consumerTag`, and `x-death.count` default business operation keys?
19. Why can't an external payment capture be rolled back by PostgreSQL `@Transactional`?
20. After a gateway timeout on a successful capture, which state should be entered before deciding to retry?
21. Within what scope must an external idempotency key stay stable, and why do you need to know the provider's retention window?
22. How does a `PROCESSING` marker differ from a `COMPLETED` marker when an event is redelivered?
23. Which error does fencing generation prevent? Does it automatically prevent an external API from creating duplicates?
24. When an event is replayed to rebuild `projection-v2`, should it reuse `projection-v1`'s dedup scope?
25. Why can a business unique constraint still protect an effect after an event marker expires?
26. What risk arises from a DLQ re-drive after 30 days when processed markers are kept for only 7 days?
27. Do SAC or Quorum queues automatically deduplicate by `messageId` at the broker?
28. A message with version 9 arrives before version 8; does `eventId` dedup ensure proper business order?
29. Which metrics distinguish broker redeliveries from two logical events duplicating a business request?
30. In a "double invoice" incident, why should invoice business keys be checked before checking broker delivery tags?

**Brief answers:** (1) Set by publisher, no automatic global ID; (2) tag is channel-scoped; (3) same event ID from outbox; (4) duplicates slip through; (5) event vs. entity; (6) same event vs. same operation; (7) unique invoice business key; (8) no, use payment request/operation; (9) two independent effects; (10) when tenant scopes differ; (11) check–insert race; (12) atomic event claim; (13) roll back together; (14) redelivery, skipped via marker; (15) no; (16) conflict; (17) same body doesn't guarantee same operation, bytes vary; (18) no; (19) gateway is outside DB; (20) UNKNOWN/reconcile; (21) per business request and provider contract; (22) unfinished differs from committed; (23) blocks stale DB writer, insufficient for gateway; (24) needs separate rebuild scope; (25) invariant outlives marker; (26) replay re-applies effect; (27) no; (28) no, needs version gate; (29) event dedup and business dedup + operation state; (30) because side effects can duplicate even with valid deliveries.

## 30. Production Deployment Checklist

| Check Question | Acceptance Criterion |
| --- | --- |
| Is it documented what constitutes a logical event? | ID/scope/version defined in schema and docs |
| Is producer-assigned `messageId` mandatory? | Contract exists and missing/invalid IDs are checked |
| Do publisher retries preserve `messageId`? | Yes, read from outbox event record |
| Does `messageId` correspond to `eventId`? | Clear mapping/rule, validated by consumer |
| Are `eventId`, `commandId`, `orderId`, and `paymentRequestId` distinguished? | Yes, no conflated meanings |
| Does the dedup key accurately reflect the **operation**? | Yes, avoids entity ID alone |
| Is there appropriate tenant/source/consumerGroup/effectName scoping? | Clear composite unique key |
| Are there business unique constraints where effects are written? | Yes, prevents two event IDs creating one invoice/charge |
| Are same-key/different-payload conflicts checked? | Yes, no false success returned |
| Are there normalization and canonical fingerprint rules? | Versioned with domain semantics |
| Does the consumer use a durable marker instead of a RAM-only Set? | Appropriate DB/inbox/idempotency store |
| Are marker and business update in the same DB transaction? | Yes, synchronized rollback on failure |
| Has the race of two workers on the same key been tested? | Atomic insert/unique constraints verified |
| Is RabbitMQ ACKed after transaction commit? | Yes, duplicate redeliveries safely ACKed |
| Are Spring `AUTO` / Java manual ACK properly understood? | Yes, no double ACK or premature ACK |
| Are lost publisher confirms/ACKs handled? | Stable IDs + idempotency |
| Are `PROCESSING`, `COMPLETED`, `UNKNOWN` distinguished? | Yes, row existence is not treated as done |
| Are lease/generation/fencing used for external effects? | Recovery does not overwrite state |
| Does the external API use a stable idempotency key? | Yes, or reconciliation/compensation policy |
| Is provider idempotency retention measured? | Yes, no late retries with expired keys |
| Do business conflicts/unknowns have an owner? | Terminal case/quarantine/alerts |
| Do outbox/inbox and retry stores have quotas/capacity? | Yes, no unbounded growth |
| Is marker retention compatible with DLQ/replay windows? | Yes, tested replaying old messages |
| Are external side effects avoided during projection rebuilds? | Separate projection scope |
| Are version/order checks in place beyond event dedup? | Yes if business requires ordering |
| Does DLQ re-drive preserve the logical event ID? | Yes, not arbitrarily randomized |
| Has re-driving to the original exchange been analyzed for other queues? | Analyzed with per-group dedup |
| Are event-duplicate and business-duplicate metrics separated? | Yes, alerts on conflicts and double effects |
| Are runbooks and before/after-commit crash tests in place? | Yes, DB results verified |
| Are RBAC/TLS/tenant authorization enforced? | Yes, idempotency keys are not auth tokens |
| Are retention, privacy, auditing, and backups defined for dedup data? | Owner and maintenance schedule exist |
| Is "no AMQP exactly-once guarantee" documented? | Boundaries and business consistency mechanisms documented |

### Quick Review Rules for a Consumer Pull Request

When reviewing a new handler, ask in order:

1. **Does this key identify an event or a business operation?**
2. **If the publisher retries with a new UUID, is the effect still protected?**
3. **If the consumer crashes right after DB commit but before ACK, does the effect repeat?**
4. **If two Pods receive the same event simultaneously, which constraint prevents duplicate processing?**
5. **If the same key arrives with a different payload, does the code detect the conflict?**
6. **If an external API times out, what does the code rely on to decide retry?**
7. **If the DLQ is re-driven after markers expire, does any business invariant still protect it?**

If any question lacks a clear answer, the system cannot yet be considered reliably idempotent.

## 31. Summary

In RabbitMQ, `BasicProperties.messageId` is a **publisher-supplied property**, not a broker-enforced deduplication key. It is a good choice for **event/message dedup** when assigned **once per logical event**, unique within its defined scope, and **kept unchanged across outbox retries, connection failures, redeliveries, and DLQ re-drives**. Never use `deliveryTag`, `consumerTag`, `redelivered`, `x-death.count`, or routing keys as deduplication IDs.

For **business correctness**, choose a key representing **the exact operation that must not run twice**: `paymentRequestId`, `commandId`, unique invoice key, or `(aggregateId, version)` per contract. `orderId` alone is usually too broad because one order has multiple legitimate operations; conversely, two different `eventId`s can still attempt **the same payment/invoice operation**.

A reliable design typically employs **two complementary control layers**: event dedup on `(tenant, consumerGroup, eventId)` and **business uniqueness on the operation key**. Markers and business updates must use **unique constraints/atomic transactions** when co-located in the same database, with **ACK after commit**. When side effects lie outside the DB, add **operation state, stable external idempotency keys, durable outbox/inbox, leases/fencing, and reconciliation for `UNKNOWN` states**. Maintain retention compatible with the replay window and distinguish valid duplicates from same-key payload conflicts.

**The measure of success is not the count of ACKed messages, but the count of contract-compliant business effects:** each critical operation occurs only as many times as permitted, distinct events are still processed properly, and the system remains verifiable under crashes, retries, concurrent consumers, and historical replays.

### References

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): boundaries between publisher confirms and consumer ACKs, redeliveries.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): lost confirms, recovery, and duplicate deliveries.
- [RabbitMQ – Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `BasicProperties`, `basicPublish`, `basicConsume`, delivery tags, and confirms.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle, routing, durability.
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchanges/bindings and multiple queues receiving events.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, retries/re-drives, and `x-death`.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated queues, delivery limits, and delivery semantics.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacknowledged deliveries and concurrency.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing messages, headers/properties, and correlated confirms.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers and acknowledgement modes.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): handling/requeue/recovery.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and `@Transactional`.
- [PostgreSQL – INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic unique conflict handling.
- [PostgreSQL – Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): unique constraints and primary keys.
