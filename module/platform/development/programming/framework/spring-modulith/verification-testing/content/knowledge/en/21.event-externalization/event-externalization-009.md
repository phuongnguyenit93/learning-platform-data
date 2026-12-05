# Consumer idempotency when receiving events again

Imagine the `orders` module of a Spring Modulith application publishes `PaymentCapturedV1` after a payment is recorded successfully. The event is externalized to Kafka; the accounting service receives the message and adds `1,234` minor currency units to revenue totals. Immediately after writing to the database, the consumer restarts **before committing the offset**. The broker may redeliver that exact message. If handled a second time with a plain addition, reports will record a single payment **twice**.

**Consumer idempotency when receiving events again** is the property ensuring a message **can be reprocessed without changing business outcomes more than once**. It does not require the broker never to send duplicates; instead, the consumer must maintain **an identification key, processed state, and transactions protecting side effects**. This is the foundation of safe design when producers retry, the Event Publication Registry resubmits publications, or consumers redeliver after errors.

This lesson belongs to the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module builds skills in verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, and putting quality gates in CI to prevent invalid dependencies and regressions. This lesson dives deep into **consumer idempotency**, highlights common confusions between producer publications and consumer acknowledgements, illustrates Java/Spring + PostgreSQL, and proposes tests capable of catching double-accounting bugs.

## 1. Why can an external event be received multiple times?

Many legitimate causes make the same event reappear:

1. **Producer retry** when the broker times out and the producer cannot be sure whether the previous message arrived.
2. **Event Publication Registry resubmission** because the publication was not marked complete before the producer crashed.
3. **Consumer finishes DB writes yet crashes before ACK/offset commit**, causing the broker to treat the message as unfinished.
4. **Consumer processing errors and broker redelivery** under retry/negative-acknowledgement policies.
5. **Consumer group rebalance** causing uncommitted-offset messages to be read again by another consumer.
6. **Historical replay or dead-letter topic/queue re-drive** triggered by an operator.
7. **Two integration contracts v1/v2 representing one business fact**, if a consumer subscribes to both without deduplication rules.

Not every case is "the broker broke." In systems targeting minimal event loss, **duplicate delivery is a normal state to design for upfront**.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Consumer DB
    P->>B: PaymentCaptured(eventId=E)
    B->>C: Deliver E
    C->>DB: Commit accounting effect E
    Note over C: Crash before ACK
    B->>C: Redeliver E
    C->>DB: Detect E already processed
    C-->>B: ACK after safe check
```

**The goal is not guaranteeing exactly one delivery.** The goal is that even when receiving `E` multiple times, the consumer's business outcome remains identical to `E` being processed successfully once.

## 2. Idempotency is a property of the operation, not how many times the listener runs

For an operation `f` and message `m`, idempotence is commonly expressed as:

\[
f(f(s,m),m)=f(s,m)
\]

where `s` is the data state prior to processing. Simply put: **reapplying the same message does not alter the outcome after the first successful application**.

Examples:

| Side effect | If invoked twice | Naturally idempotent? |
| --- | --- | --- |
| `status = "CAPTURED"` | Still CAPTURED | Usually yes, if there are no extra side effects |
| `total = total + 1234` | Total gets added twice | **No** |
| `INSERT payment(paymentId)` with unique key | Second attempt rejected/no row added | Can serve as a deduplication guard |
| Send invoice email | Recipient may receive two emails | Not by default |
| Call money transfer API | May create two monetary transfers | **Very dangerous**, requires target-side idempotency |
| Write audit log every listener run | May write two rows | Must distinguish delivery audit from business action |

**Idempotency does not mean the listener is invoked only once.** The listener may run multiple times, while the business effect is applied at most once per the defined key and policy.

## 3. Distinguishing identities in an event

A payment event needs at least three concepts:

- **`eventId`:** identifies a specific **business event**. Retries/resubmissions of **the same event** must preserve it.
- **`paymentId`:** identifies the payment entity; one payment may emit multiple events over its lifecycle.
- **`orderId`:** identifies the order; one order may hold multiple valid payments.

```text
Order O-1
  Payment P-1
    Event E-1 = PaymentAuthorized
    Event E-2 = PaymentCaptured
  Payment P-2
    Event E-3 = PaymentCaptured
```

If a consumer uses only `orderId` as its processed key, it might drop `E-3` even though it is a valid second payment. If it uses `paymentId` to suppress all events, it might drop corresponding refunds or adjustments.

**Keys for duplicate delivery** usually rely on `eventId` paired with namespace/source/consumer. **Keys for business rules** may be `paymentId`, `(paymentId, operation)`, or another identifier. Both key layers address different problems and typically coexist.

## 4. Architectural context: producer and consumer are not in the same process

An illustrative design:

```mermaid
flowchart LR
    O["Spring Modulith app<br/>orders module"] --> E["PaymentCapturedV1<br/>@Externalized"]
    E --> R["Publication registry<br/>producer side"]
    R --> B["Kafka topic<br/>orders.payment-captured.v1"]
    B --> L["Accounting consumer<br/>separate application"]
    L --> I["Consumer inbox<br/>processed_events"]
    L --> D["Accounting DB<br/>captured_payments + totals"]
```

Do not equate:

- **Producer Event Publication Registry**: tracks **publishing to targets**; completion does not confirm accounting processed it.
- **Consumer inbox/processed-events table**: tracks which business events **a specific consumer successfully applied**.
- **Broker offset/ack**: delivery/progress state of a broker consumer, not automatically equivalent to business database commit.

A completed publication record at the producer **does not** replace deduplication records at the consumer. Consumers still need idempotency because the broker itself can redeliver after the producer publication completes.

## 5. Minimal event contract for consumer deduplication

The producer can publish:

```java
// com/example/shop/orders/PaymentCapturedV1.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.payment-captured.v1")
public record PaymentCapturedV1(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        long amountMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

This is an **integration event** allowed outside the application, not a JPA entity. The `@Externalized` annotation expresses externalization intent; the real adapter, serializer, routing, transaction/persistence, and destination must be configured and verified.

Example JSON contract:

```json
{
  "eventId": "12a3f357-8d23-48b2-8781-9d63ec9179f9",
  "paymentId": "61ac4ca0-58ad-492d-9ab5-a0383a097728",
  "orderId": "bdd49792-7ba0-42fd-a901-f82512934642",
  "amountMinorUnits": 1234,
  "currency": "USD",
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

This is a **desired representation sample**, not a claim that every Spring Modulith adapter automatically generates this exact JSON. With Avro/Protobuf/CloudEvents or custom message headers, consumers must follow the actual schema/version.

**Keeping `eventId` immutable when resending the same event is mandatory.** If the producer generates a new UUID on each retry, the consumer cannot tell via `eventId` that it is the same original publication.

## 6. Consumers should have their own contracts instead of importing producer internals

Suppose the accounting consumer is **another Spring Boot application** with a matching payload model:

```java
// com/example/accounting/contracts/PaymentCapturedV1.java
package com.example.accounting.contracts;

import java.time.Instant;
import java.util.UUID;

public record PaymentCapturedV1(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        long amountMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

The consumer reads the **wire contract**, without importing `com.example.shop.orders.internal.PaymentEntity` or taking a binary dependency on the entire producer application. If a project intentionally shares a contract library, it too must have clear governance/versioning and contain no internal implementations.

On the accounting side, verify:

1. Is the source event authenticated/authorized to publish to the destination?
2. Is `eventId` required, parsed in the right format, and kept stable?
3. Is `amountMinorUnits` valid, non-negative, and free of overflow?
4. Does `currency` belong to the allowed set?
5. Is `occurredAt` interpreted in UTC or a specific business timezone?
6. Is the current schema version supported by the consumer?

From here on, examples use PostgreSQL to leverage `ON CONFLICT DO NOTHING`. That SQL is **not portable syntax across every RDBMS**; if using MySQL/SQL Server/Oracle, replace it with an equivalent atomic construct.

## 7. Anti-example: checking `exists` first and processing afterwards

An easy-to-write yet **unsafe** consumer:

```java
void handle(PaymentCapturedV1 event) {
    if (!processedEventRepository.existsById(event.eventId())) {
        revenueService.increase(event.amountMinorUnits());
        processedEventRepository.save(new ProcessedEvent(event.eventId()));
    }
}
```

There are at least two flaws:

**Race condition:** two consumers/threads may both see `existsById(E) == false`, both add revenue, and then one fails with a conflict when writing the marker.

**Crash window:** after adding revenue yet before writing the marker, the process dies; redelivery adds revenue again.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant DB as Database
    A->>DB: exists(E)? false
    B->>DB: exists(E)? false
    A->>DB: UPDATE total = total + amount
    B->>DB: UPDATE total = total + amount
    A->>DB: save marker E
    B->>DB: save marker E -> unique conflict
    Note over DB: If side effects committed separately, total may be doubled
```

Adding `synchronized` inside the JVM is also insufficient with multiple pods/replicas, restarts, or multiple consumer groups. Deduplication guards must rest on **atomic database operations or a reliable external idempotency service**.

## 8. Designing an inbox table with a unique constraint

In the **accounting consumer's** database, create a table marking processed events:

```sql
-- PostgreSQL; belongs to the accounting application, NOT
-- Spring Modulith's Event Publication Registry table.
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_source VARCHAR(160) NOT NULL,
    event_id UUID NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_source, event_id)
);
```

**Why a composite key?**

- `consumer_name` distinguishes multiple **business subscriptions/processors** reading the same event. One event may need to update accounting **and** fraud reporting once per processor.
- `event_source` distinguishes authenticated producer namespaces; it prevents event ID collisions across two independent systems.
- `event_id` identifies the specific event itself.

If a system has only one producer namespace and a single consumer, `event_id` alone might suffice. Still, **lock down namespace policy early**, especially when event catalogs span multiple sources or tenants.

**Never generate `consumer_name` randomly on each restart.** It must be stable per logical processor, not per instance/pod; changing names on deploy causes the inbox to forget previously processed events.

## 9. Designing side effects around business keys

Accounting can have projection tables:

```sql
CREATE TABLE captured_payments (
    payment_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    amount_minor_units BIGINT NOT NULL CHECK (amount_minor_units > 0),
    currency VARCHAR(3) NOT NULL,
    captured_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE daily_capture_totals (
    business_date DATE NOT NULL,
    currency VARCHAR(3) NOT NULL,
    total_minor_units BIGINT NOT NULL,
    capture_count BIGINT NOT NULL,
    PRIMARY KEY (business_date, currency)
);
```

`captured_payments.payment_id` is a **business constraint**: one payment must not be recorded as captured twice in this projection. It protects against a producer emitting **two different `eventId`s** for the same payment, which an `event_id` inbox alone would not catch.

`daily_capture_totals` is an aggregate table using addition, which is **not naturally idempotent**. Add to it only when the event is confirmed as a first-time application **and** the business entity has never been recorded.

Diagram:

```mermaid
flowchart TD
    E["PaymentCaptured(E, P)"] --> U{"Insert inbox key succeeds?"}
    U -->|No, E already exists| D["Duplicate delivery<br/>apply no side effect"]
    U -->|Yes| P{"Insert payment P valid?"}
    P -->|Payment already exists under other ID| X["Conflict/incident<br/>rollback + investigate"]
    P -->|Yes| T["Increment daily total"]
    T --> C["Commit in same transaction"]
```

## 10. Record the inbox marker and side effect in the **same transaction**

Principle:

```text
BEGIN consumer DB transaction
    Insert inbox marker with unique key
    If marker already exists:
        Do not apply business side effect
    If marker is new:
        Write projection keyed by business key
        Update aggregate totals
COMMIT
ACK broker message after DB transaction commits
```

Specifically, **the marker must commit only when the business effect succeeds**. If the marker commits independently while the projection fails, redeliveries get treated as duplicates even though the business effect never completed.

Conversely, if the projection commits and the marker is written in a separate transaction, a crash between the two steps causes redelivery to **repeat the side effect**.

Hence, the operating formula is typically:

> **One business effect transaction = one inbox decision + all local side effects.**

Note that side effects **outside the database**—such as email, HTTP APIs, or another broker—**do not automatically join the same transaction**; they require target-side idempotency or a dedicated outbox (see later section).

## 11. PostgreSQL `ON CONFLICT` resolves concurrency atomically

Marker insertion:

```sql
INSERT INTO consumer_inbox (
    consumer_name, event_source, event_id, event_type
)
VALUES (
    'accounting-payment-capture',
    'shop.orders',
    '12a3f357-8d23-48b2-8781-9d63ec9179f9',
    'orders.payment-captured.v1'
)
ON CONFLICT (consumer_name, event_source, event_id)
DO NOTHING;
```

Statement outcome in PostgreSQL:

- **1 row inserted:** inbox key did not exist; this handler holds the right to apply business effects in the **current transaction**.
- **0 rows inserted:** key already exists from a committed transaction; this is a duplicate delivery for that logical processor/source/event key.

PostgreSQL's unique constraint resolves concurrency conflicts at the database level. A second transaction may have to **wait for the first transaction to commit or roll back** to determine its outcome, instead of two threads both reading `exists=false` and proceeding.

Critical condition: the marker and side effect must still share the same transaction; **adding `ON CONFLICT` while splitting transactions is not enough**.

## 12. Java service processing events idempotently

Example handler using `JdbcTemplate` and one transaction manager covering the same PostgreSQL database:

```java
// com/example/accounting/AccountingEventProcessor.java
package com.example.accounting;

import com.example.accounting.contracts.PaymentCapturedV1;
import java.sql.Date;
import java.time.ZoneOffset;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountingEventProcessor {

    private static final String CONSUMER = "accounting-payment-capture";
    private static final String SOURCE = "shop.orders";
    private static final String EVENT_TYPE =
            "orders.payment-captured.v1";

    private final JdbcTemplate jdbc;

    public AccountingEventProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public enum Outcome { APPLIED, DUPLICATE }

    @Transactional
    public Outcome apply(PaymentCapturedV1 event) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.eventId(), "eventId");
        Objects.requireNonNull(event.paymentId(), "paymentId");
        Objects.requireNonNull(event.orderId(), "orderId");
        Objects.requireNonNull(event.occurredAt(), "occurredAt");
        Objects.requireNonNull(event.currency(), "currency");

        if (event.amountMinorUnits() <= 0) {
            throw new IllegalArgumentException(
                    "Captured amount must be positive");
        }

        int markerInserted = jdbc.update("""
                INSERT INTO consumer_inbox
                    (consumer_name, event_source, event_id, event_type)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (consumer_name, event_source, event_id)
                DO NOTHING
                """,
                CONSUMER, SOURCE, event.eventId(), EVENT_TYPE);

        if (markerInserted == 0) {
            return Outcome.DUPLICATE;
        }

        int paymentInserted = jdbc.update("""
                INSERT INTO captured_payments
                    (payment_id, order_id, amount_minor_units,
                     currency, captured_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (payment_id) DO NOTHING
                """,
                event.paymentId(),
                event.orderId(),
                event.amountMinorUnits(),
                event.currency(),
                java.sql.Timestamp.from(event.occurredAt()));

        if (paymentInserted != 1) {
            // New event ID yet payment was already accounted:
            // Do NOT add revenue, and do NOT silently ignore
            // a source data anomaly.
            throw new IllegalStateException(
                    "Payment already captured using another event ID");
        }

        var day = event.occurredAt()
                .atZone(ZoneOffset.UTC)
                .toLocalDate();

        jdbc.update("""
                INSERT INTO daily_capture_totals
                    (business_date, currency,
                     total_minor_units, capture_count)
                VALUES (?, ?, ?, 1)
                ON CONFLICT (business_date, currency)
                DO UPDATE SET
                    total_minor_units =
                        daily_capture_totals.total_minor_units
                        + EXCLUDED.total_minor_units,
                    capture_count =
                        daily_capture_totals.capture_count + 1
                """,
                Date.valueOf(day),
                event.currency(),
                event.amountMinorUnits());

        return Outcome.APPLIED;
    }
}
```

This is a **PostgreSQL + Spring JDBC** example requiring a real database schema, datasource, and transaction manager; it is not self-runnable from a single class alone. `@Transactional` must apply through a Spring proxy and cover **all JDBC statements against the same database**.

**Why throw when `payment_id` already exists with a different event ID?** That is a **fail-and-investigate** policy exposing a producer generating two capture events for the same payment. Systems whose business rules permit re-syncing an equivalent event may compare stored payloads and handle separately, yet must never silently add revenue a second time.

### Add validations per the real contract

The example above checks only null/positive. Production requires validating supported ISO currencies, time ranges/business dates (UTC is merely an illustrative choice), schema versions, source authorization, amount limits, and other business invariants. An invalid message must never be marked successfully processed.

## 13. Why must `apply` be called through another Spring bean?

`@Transactional` in Spring is usually implemented via proxies. If a method inside `AccountingEventProcessor` itself calls `this.apply(event)`, self-invocation can bypass the proxy and fail to open a transaction as intended.

Instead, the listener should inject the service:

```text
KafkaListener bean
    -> AccountingEventProcessor proxy
        -> BEGIN transaction
        -> inbox marker + business projection
        -> COMMIT
    <- return Outcome
    -> broker ACK
```

One way to verify without relying on proxy assumptions is running an **integration test with real PostgreSQL**, intentionally injecting a failure between two statements and proving no partial marker or projection remains after rollback.

In particular, never catch every exception inside `apply` and return `DUPLICATE`; doing so turns database/schema errors into "already processed" and makes the listener ACK away an unfinished message.

## 14. Kafka consumer ACKs **after the processing transaction commits**

In the accounting application, the listener can live in a separate bean:

```java
// com/example/accounting/PaymentCapturedKafkaListener.java
package com.example.accounting;

import com.example.accounting.contracts.PaymentCapturedV1;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class PaymentCapturedKafkaListener {

    private final AccountingEventProcessor processor;

    public PaymentCapturedKafkaListener(AccountingEventProcessor processor) {
        this.processor = processor;
    }

    @KafkaListener(
            topics = "orders.payment-captured.v1",
            groupId = "accounting-payment-capture"
    )
    public void on(
            PaymentCapturedV1 event,
            Acknowledgment acknowledgment) {

        // Returns only once the processor's consumer DB transaction
        // has committed successfully.
        var outcome = processor.apply(event);

        // For valid APPLIED or DUPLICATE:
        // ACK after decision/commit is confirmed.
        acknowledgment.acknowledge();
    }
}
```

For this code to run, the Spring Kafka listener container must use an appropriate **manual acknowledgement mode** (such as `MANUAL_IMMEDIATE` when chosen), **consumer auto-commit offset must be disabled**, and the converter/deserializer must build `PaymentCapturedV1` properly. When calling `acknowledge()`, understand the actual container and broker/config semantics; the ack API does not automatically guarantee the offset is durably committed at the exact instant of the call.

**Critical flow:** `processor.apply(event)` calls across another bean/proxy. When that `@Transactional` method **returns normally**, its transaction interceptor gets the chance to commit; only then does the listener ACK.

If `processor.apply(event)` throws an exception, the listener **never reaches `acknowledge()`**. Spring Kafka error handlers/container policies must be configured for retries, redelivery, or routing to a DLT; **do not assume every exception is redelivered infinitely by the broker**.

## 15. Why does ACKing before commit cause event loss?

Anti-example:

```text
Kafka delivers E
  -> ACK/commit offset
  -> BEGIN consumer DB transaction
  -> INSERT processed marker
  -> update projection FAILS
  -> ROLLBACK
```

The broker may consider E processed while the database has no side effect. Without another recovery/replay mechanism, the event **loses its business effect**.

Safer order aligned with *at-least-once processing*:

```text
Kafka delivers E
  -> BEGIN consumer DB transaction
  -> atomic dedupe + business side effect
  -> COMMIT consumer DB
  -> ACK/commit offset
```

A **DB commit → offset commit** gap still exists: crashing there causes redelivery. That is why the inbox table exists. **You cannot eliminate this gap simply by reversing the order**, because reversing it risks losing business effects.

## 16. Consumer-side crash-point matrix

| Crash/error point | Inbox marker | Business effect | Broker ACK | What should happen on redelivery? |
| --- | --- | --- | --- | --- |
| Before transaction | Not present | Not present | No | Process normally |
| After inserting marker, before projection, **uncommitted** | Rolled back | Rolled back | No | Reprocess normally |
| After projection, **uncommitted** | Rolled back | Rolled back | No | Reprocess normally |
| After **DB commit**, before ACK | Present | Applied | Uncertain | Detect duplicate, do not repeat effect |
| After broker ACK/offset commit | Present | Applied | Complete per broker | Not necessarily redelivered, yet still idempotent on replay |
| Message malformed before listener | Not created | Not present | Per error handler | Fix schema/deserializer/DLT, do not treat as processed |

This matrix reflects a **single DB transaction** and **ACK after commit** design. If side effects hit APIs outside the DB, or listeners use different transaction propagation, cells change and require dedicated design/testing.

## 17. Duplicate with same `eventId`: handling "succeed by doing nothing"

An idempotent consumer need not throw an error when receiving an already-applied event again:

```text
Attempt 1:
  inbox key (accounting, shop.orders, E) absent
  insert marker -> 1
  insert captured_payments(P) -> 1
  increment daily_total -> 1
  COMMIT
  ACK

Attempt 2:
  inbox key (accounting, shop.orders, E) exists
  insert marker -> 0
  SKIP projection + totals
  COMMIT read/no-op
  ACK
```

**ACKing a valid duplicate** is right: the consumer fulfilled its duty **on the earlier delivery**. Intentionally throwing an exception on every duplicate can make the broker redeliver endlessly and stall the consumer group.

However, `DUPLICATE` is valid only when there is proof the marker committed in the proper transaction. A marker persisted while side effects failed to commit due to a buggy design is **not** proof of successful processing.

## 18. Same business fact yet **different `eventId`**

A producer bug can emit:

```text
E1 = PaymentCaptured(paymentId=P, amount=1234)
E2 = PaymentCaptured(paymentId=P, amount=1234)
E1.eventId != E2.eventId
```

An inbox keyed solely on `eventId` **does not treat E2 as a duplicate of E1**, because they carry two different event IDs. If the consumer adds to totals a second time, an accounting error still occurs.

Hence the second layer is **business idempotency** via `captured_payments.payment_id PRIMARY KEY`. In the service from section 12, on E2:

1. Inserting inbox marker E2 succeeds provisionally.
2. Inserting payment P returns 0 because P already exists.
3. The service throws an exception; **the transaction rolls back marker E2 too**.
4. The task is classified as a **source data anomaly**, without adding revenue.

Another policy might treat E2 as an equivalent re-emission after **comparing all stored fields** and handle it as a duplicate business fact. Yet when `paymentId` collides while `amount`/`currency` differ, raise a **data consistency alert**—never silently ignore it.

Do not try to "fix" this by mutating E2's `eventId` to E1 inside the consumer; that erases evidence that the producer generated two distinct events.

## 19. Same event ID, different payload: safety is more than just "ignore"

Suppose a producer or external system sends:

```text
eventId = E, paymentId = P, amount = 1234
eventId = E, paymentId = P, amount = 9999
```

If the inbox checks only key E, the second delivery is ignored. Business side effects are not doubled, yet the system **fails to notice the event ID was reused with conflicting data**. That could indicate a producer bug, broken schema replay, or untrustworthy data.

For critical flows, also store:

- `payload_hash` of a published **canonical business representation**, or
- Immutable business fields to cross-check, or
- A reference to the real business record to verify consistency.

Conceptual schema extension example:

```sql
ALTER TABLE consumer_inbox
ADD COLUMN payload_hash CHAR(64);
```

**Note:** for hashing to be meaningful, define canonicalization: field order, timezone, version, decimal representation, and which metadata are included or excluded. Never arbitrarily hash raw JSON strings since different serializers order properties differently and make the same business event look distinct.

When receiving duplicate E, read the stored hash/fields and **alert on mismatch** instead of blindly trusting every message carrying that ID. When migrating v1→v2 during replay, distinguish representation changes from semantic data changes.

## 20. Concurrency: two instances receive the same event

A message can be processed concurrently due to rebalances, retry flows, overlapping subscriptions, or re-drives. Two instances invoke `AccountingEventProcessor.apply(E)` simultaneously:

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant DB as PostgreSQL
    A->>DB: INSERT inbox(E) ON CONFLICT DO NOTHING
    Note over A,DB: Transaction A is open
    B->>DB: INSERT inbox(E)
    Note over B,DB: May wait on unique key E
    A->>DB: Insert payment + total, COMMIT
    DB-->>B: Key E already exists -> 0 rows
    B->>DB: Apply no side effect
```

This is the advantage of a **unique constraint + atomic database insert**, rather than `SELECT exists` followed by `INSERT`.

If A rolls back, B can proceed and apply the event as the first delivery. Concurrency tests must cover both **A commits** and **A rolls back**, since both branches produce different valid outcomes.

**Do not use JVM-local locks** like `synchronized` or a `ConcurrentHashMap` as the sole deduplication mechanism across multiple pods; that state is not shared across instances and disappears on restart.

## 21. "Once" per logical consumer, not per accidental consumer group ID

Define the **logical consumer identity**. For example:

```text
Processor A: accounting.payment-capture
Processor B: fraud.payment-capture
Processor C: fulfillment.payment-capture
```

All three processors may need to apply **the same event E** once for their respective domains. Sharing one inbox keyed solely by `eventId` lets processor A insert the marker first and cause processor B to skip, losing B's business work.

This lesson's `(consumer_name, event_source, event_id)` key allows **once per logical processor**.

Kafka consumer groups serve partition distribution/progress; they do not automatically equal logical processors. Renaming a group ID to replay can re-read every event, yet the inbox must preserve idempotency by **business function**, not necessarily current consumer group name.

When multiple consumers run inside the same group, they must share **the same inbox store or shared deduplication mechanism** for that logical processor. Creating per-pod inbox tables breaks safety during rebalances.

## 22. Source, tenant, and trust boundaries of deduplication keys

Multiple producers may emit `PaymentCaptured`-style events. A UUID `eventId` normally has low collision probability, yet that does not replace namespace policy.

Example:

```text
Source: shop.orders
Consumer: accounting-payment-capture
Event ID: E

Inbox key = (accounting-payment-capture, shop.orders, E)
```

In multi-tenant systems, establish whether event E is **globally unique** or unique only within a tenant. When tenant-scoped, the inbox key may need `tenant_id`, though changing primary keys in production requires migration/reconciliation.

**Never blindly trust a `source` header writable by any publisher.** Source identity should tie to broker ACLs, credentials, authorized topics, cryptographic signatures/provenance metadata when needed, or trusted routing pipelines. If an attacker can forge an event sharing a real event's ID, a consumer checking only the inbox marker could be fooled.

Likewise, never use payload hashes or PII content as identifiers without weighing privacy, stability, and format changes.

## 23. Kafka exactly-once semantics do not automatically cover external databases

Kafka offers idempotent producers and transactional processing in certain **Kafka-to-Kafka** pipelines. However, when a consumer:

1. Reads a message from Kafka.
2. Writes data to **PostgreSQL**.
3. Commits the Kafka offset.

the **PostgreSQL transaction and Kafka offset commit do not by default form an atomic transaction** merely because Kafka transactions are enabled.

```mermaid
flowchart LR
    K["Kafka record E"] --> C["Consumer"]
    C --> P["PostgreSQL COMMIT<br/>marker + side effect"]
    C --> A["Kafka offset ACK/COMMIT"]
    P -.->|"No automatic 2PC"| A
```

The failure point `PostgreSQL commit succeeds → Kafka offset not committed` can still cause redelivery. An inbox table solves this via **idempotent reprocessing** instead of requiring broker and database to commit once in an imaginary distributed transaction.

Libraries/frameworks may offer varying levels of transaction coordination; read version semantics and test crashes. Never label a Kafka-transactions pipeline **end-to-end exactly-once with an external DB** without fitting design and proof.

## 24. RabbitMQ, JMS, and other redelivery mechanisms

Idempotency is not just for Kafka:

| Transport | Redelivery scenario | What the consumer must check |
| --- | --- | --- |
| Kafka | Uncommitted offset, rebalance, retry topic, replay | Inbox key, DB transaction, offset policy |
| RabbitMQ/AMQP | Message redelivered after NACK/requeue or dropped channel/consumer | ACK after side effect commits, redelivery/poison policy |
| JMS | Session recovery, transaction rollback, provider redelivery policy | Transaction boundaries and idempotency keys |
| Webhook | Provider retries HTTP on timeout or non-2xx | Stable request/event ID, dedupe, and HTTP response semantics |

AMQP `basicAck`, JMS acknowledgements, and Kafka offset commits are distinct mechanisms. **Do not copy Kafka configs verbatim into RabbitMQ** and call them equivalent.

Common thread: the consumer must decide **whether the business effect was already applied** using durable state under its own control. Transport redelivery flags help observability, yet **are not sole proof** of duplication. A producer can send a duplicate message without the broker flagging it as a redelivery of the previous delivery.

## 25. Deserialization fails before the listener is invoked

A schema-broken message can fail **before `@KafkaListener` ever receives `PaymentCapturedV1`**:

```text
Kafka bytes
   |
   v
Deserializer / converter
   |-- OK -> @KafkaListener -> @Transactional processor
   '-- ERROR -> listener never ran
```

If the deserializer fails, `AccountingEventProcessor.apply(...)` is not called, so **no "successfully processed" inbox marker exists**. That is right: the business effect never occurred.

Spring Kafka provides error-handling deserializers, container error handlers, retries/recoverers, and DLT options depending on version/config. Confirm:

- Are deserialization errors routed to the error handler?
- Are full payloads holding sensitive data logged/written to DLT?
- Can event IDs even be extracted when payloads fail to parse?
- How are messages re-driven after fixing schemas?
- When routing bad messages to DLT, under what conditions is the offset committed?

**Never create a "processed" inbox marker for messages that could not be validated and parsed.** If tracking receipt of malformed messages is needed, use a **dedicated quarantine/error store**, never sharing the "business effect applied" meaning.

## 26. Retries, DLT, and poison events: who is responsible?

An event that deserializes cleanly yet fails business validation (e.g., negative amount) is usually a **deterministic failure**, whereas temporary database unavailability is **recoverable**.

| Consumer-side failure | Sensible strategy | What NOT to do |
| --- | --- | --- |
| Database connection timeout | Retry with backoff and limit | Mark processed before writing DB |
| Temporary deadlock/serialization failure | Retry transaction per policy | Use in-memory dedupe flag instead of unique key |
| Event already applied successfully | Return `DUPLICATE` and ACK safely | Throw exception to retry infinitely |
| Invalid payload | Quarantine/DLT, report contract error | Swallow error and ACK as applied |
| Duplicate payment ID with different event ID | Investigate source; compare business fields per policy | Add revenue a second time |
| Downstream HTTP API rejects | Target API retries/idempotency | Assume DB rollback undoes HTTP requests |

**DLT (dead-letter topic/queue)** is not a successful completion state. Moving a message to a DLT lets the consumer group advance past it, yet that business event **has not been applied**. Assign owners, alerts, retention, fix/re-drive procedures, and reconciliation.

Never turn a DLT into a "silent event graveyard" just so the pipeline looks green.

## 27. Consumer retries differ from producer publication retries

There are two independent retry chains:

```mermaid
flowchart TD
    P["Producer Publication Registry"] -->|"Resubmit event E if incomplete"| B["Broker"]
    B -->|"Deliver / redeliver E"| C["Consumer"]
    C -->|"Retry DB transaction on failure"| D["Consumer database"]
    C -->|"Quarantine when poison"| Q["DLT / error store"]
```

The producer retries when **uncertain its publication to the broker completed**. The consumer retries when **uncertain its own business effect completed**. Both can cause the same event to appear multiple times.

**Never force the producer to resubmit all already-completed publications just because the consumer database had an outage.** If the broker received them and producer publications completed, the consumer should use its own retries/DLT/offsets. Asking the producer to re-emit is a special governed recovery operation, not a default reflex.

Every retry policy needs:

- Backoff/jitter to avoid retry storms.
- Caps on fast attempts and long-term handling mechanisms.
- Deterministic vs. transient error classification.
- Concurrency control to avoid redundant work on the same event.
- Stable event identity and telemetry separating attempts.

## 28. Event ordering and idempotency are two separate problems

Suppose the consumer receives:

```text
E1 = PaymentCaptured(paymentId=P, sequence=10)
E2 = PaymentRefunded(paymentId=P, sequence=11)
```

Due to retries, the consumer may receive `E2` before `E1`. Even though each event applies **at most once**, the final state can still be wrong if logic depends on order.

To guard against this:

1. Use aggregate version/sequence when ordering is required.
2. Define valid state transitions: do not refund a payment not yet confirmed captured if domain rules forbid it.
3. Allow buffering/reconciliation for late events when architecture demands it.
4. With Kafka, keying by payment/order can send matching keys to the same partition **if topology/adapter align**, yet **does not fix a producer resending an old event after a newer one**.
5. Test out-of-order and late replays separately from duplicate deliveries.

**"Never apply E1 twice" differs from "E1 and E2 applied in order."** An inbox table does not solve ordering by itself.

## 29. Refunds and compensations are new events, not duplicates

If payment P is captured and later refunded, those are two distinct business facts:

```text
PaymentCaptured(eventId=E1, paymentId=P, amount=1234)
PaymentRefunded(eventId=E2, paymentId=P, amount=1234)
```

A refund is **not a redelivery of E1**. The consumer must record E2 per the refund contract—e.g., booking an adjustment/offsetting entry—and must not collapse `E2` into `E1`'s inbox marker just because `paymentId` matches.

If multiple refunds can occur, business contracts need a distinct **refundId** or appropriate refund transaction/event identifier. One payment can have multiple valid partial refunds; never use `paymentId` as the sole unique key for all refunds.

In real consumer code, maintain a separate handler/contract for `PaymentRefundedV1`, state-machine rules, and idempotency tests for that event.

## 30. Version migration: v1 and v2 of the same fact

During migration from `PaymentCapturedV1` to `PaymentCapturedV2`, the producer may dual-publish two representations for **the same capture**.

```text
Topic v1: PaymentCapturedV1(eventId=E, paymentId=P)
Topic v2: PaymentCapturedV2(eventId=E, paymentId=P, fee=...)
```

If the accounting consumer subscribes to both topics and both handlers update revenue, it could count **twice**. Two handling layers apply:

- **Business-fact deduplication:** `paymentId`/capture identity ensures one capture isn't accounted twice.
- **Event-identity deduplication:** decide whether `eventId` is shared between v1/v2 or keys must include `eventType`. That depends on the contract and whether both representations denote **one fact** or two genuinely distinct events.

**Never blindly include topic names in dedupe keys.** Mechanically putting topic versions into the dedupe key makes consumers treat v1 and v2 as two independent events even for a single business fact. Stripping all versions from keys can collide distinct event types if IDs happen to overlap.

Before rollout, run **dual-publish contract tests and duplicate-business-effect tests** on consumers receiving both versions.

## 31. Inbox retention: purging markers too early can break replays

The inbox table grows with processed events. Purging old data is a real need, yet **TTLs must respect replay/redelivery policies**, not storage size alone.

Suppose:

```text
Day 1: consumer processes E and writes marker E.
Day 7: cleanup job deletes markers older than 3 days.
Day 10: operator replays this month's data.
Day 10: E arrives again; marker was deleted.
```

The consumer may treat E as brand-new. If the side effect adds revenue, replay creates duplicates.

Options:

1. Retain markers for at least the **redelivery/replay window** promised by the system.
2. Retain business-unique records `captured_payments(payment_id)` longer than inbox markers if audits require.
3. For large replays, use reconciliation pipelines or **isolated projection rebuilds** rather than assuming the inbox holds every historical marker.
4. Partition/archive inbox tables per compliance and query policies.
5. Test marker deletion + replay with historical data.

No universal TTL fits every system. Financial flows need longer retention/audit windows than caches or clickstreams. Avoid storing excessive PII merely "for deduplication"; store a compact policy-compliant identifier/hash instead.

## 32. Side effects outside the database: email, HTTP, money, and downstream brokers

The `@Transactional` + PostgreSQL inbox pattern protects side effects **inside the same DB transaction**. Yet if a handler also executes:

```java
paymentGateway.transferMoney(...);
emailService.sendInvoice(...);
webhookClient.post(...);
```

a PostgreSQL transaction rollback **cannot automatically undo** an already-completed HTTP/email call.

Example:

```text
Consumer E
  INSERT inbox(E) (uncommitted)
  calls money transfer API -> succeeds
  database update fails -> ROLLBACK
Redelivery E
  calls money transfer API a second time -> may transfer twice
```

Architectural options:

- **Target API supports idempotency keys:** pass the same key on every retry (e.g., `eventId` or business operation ID) and verify provider semantics.
- **Consumer outbox:** write an outbound intent inside the same inbox + projection transaction and dispatch after commit via a worker.
- **State machine/Saga:** track each step with explicit compensations when business rules require them.
- **Reconciliation:** query target status when HTTP outcomes time out before retrying.

**Never treat a local inbox as sufficient to make external side effects exactly-once** if the target lacks deduplication or proper coordination.

## 33. Combining a consumer inbox and outbox

A consumer may receive `PaymentCapturedV1`, record accounting entries, and then emit `AccountingEntryCreated` to another broker.

More resilient design:

```mermaid
flowchart TD
    E["Kafka PaymentCaptured E"] --> T["Consumer DB transaction"]
    T --> I["Inbox marker E"]
    T --> P["Accounting projection"]
    T --> O["Outbox: AccountingEntryCreated"]
    I --> C["COMMIT DB"]
    P --> C
    O --> C
    C --> A["ACK input event"]
    C --> W["Outbox dispatcher<br/>sends message after commit"]
    W --> B["Downstream broker"]
```

When **the inbox marker, projection, and outbox record** commit in the same database transaction, the consumer prevents "ACKed input without persisting output intent." The outbox dispatcher can retry independently if the downstream broker fails.

Still, **an outbox can also send duplicates when acks are lost**. Downstream consumers continue to need idempotency. No single pattern turns every cross-system hop into a once-only distributed transaction.

If the consumer itself is another Spring Modulith application, evaluate the Event Publication Registry for that app's outbound events. Yet consuming an external event **does not automatically** make Kafka inbox deduplication handled by the consumer's registry instead of a dedupe table.

## 34. Distinguishing valid duplicates from invalid messages

Never write:

```java
try {
    processor.apply(event);
} catch (Exception ex) {
    // Anti-example: treat every error as already handled!
    acknowledgment.acknowledge();
}
```

This snippet can ACK messages when the database is down, amounts are bad, or transactions roll back—**losing business events**.

Instead, define three outcomes:

| Outcome | Meaning | ACK/handling |
| --- | --- | --- |
| `APPLIED` | Marker + side effect committed | ACK per policy |
| `DUPLICATE` | Marker for the same logical consumer/source/event already committed earlier | ACK without repeating side effects |
| **FAILED** | Could not prove successful application | Do not ACK as success; let error handler/retry/DLT decide |

A **business conflict** where `paymentId` was already recorded under a different event may be non-retryable; route it to inspection/quarantine. That **does not mean** silently dropping the event or marking it succeeded.

Failures occurring in deserialization/validation **before a marker is written** should be managed separately from duplicate detection.

## 35. Which test suite proves a consumer is truly idempotent?

A trustworthy test suite spans multiple layers:

| Layer | Verification question |
| --- | --- |
| Validation unit tests | Are event ID, amount, currency, and source valid? |
| Database integration | Do inbox marker and side effects commit/roll back together? |
| Duplicate delivery tests | Send E twice; does the business effect apply once? |
| Concurrency tests | Do two instances/threads racing on E increment totals once? |
| Failure injection | Does a crash/error between marker and projection roll back everything? |
| Listener/ACK tests | Does offset/ACK happen only after DB commit succeeds? |
| Kafka/RabbitMQ integration | Do redelivery/retries actually occur and resolve safely? |
| Contract/schema | Does consumer read v1/v2 properly and route malformed payloads right? |
| Replay/retention | Do old events after marker archival cause duplication? |
| Business duplication | Are two distinct `eventId`s sharing the same `paymentId` blocked? |

A test mocking `existsById` to return `true` and asserting an update method wasn't called **does not prove race conditions are solved**. You need a real database with unique constraints, transactions, and true concurrency.

## 36. PostgreSQL integration test for receiving the same event twice

JUnit 5 + Testcontainers example; assumes the project has Spring JDBC and Flyway/Liquibase or schema migrations creating the tables from sections 8–9:

```java
package com.example.accounting;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.accounting.contracts.PaymentCapturedV1;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class AccountingEventProcessorIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("accounting");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired AccountingEventProcessor processor;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void reset() {
        jdbc.execute("TRUNCATE TABLE daily_capture_totals, "
                + "captured_payments, consumer_inbox");
    }

    @Test
    void sameEventTwiceChangesBusinessStateOnlyOnce() {
        var event = new PaymentCapturedV1(
                UUID.randomUUID(),
                UUID.randomUUID(),
                UUID.randomUUID(),
                1234L,
                "USD",
                Instant.parse("2026-11-26T02:00:00Z"));

        assertEquals(AccountingEventProcessor.Outcome.APPLIED,
                processor.apply(event));

        assertEquals(AccountingEventProcessor.Outcome.DUPLICATE,
                processor.apply(event));

        Integer inboxCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM consumer_inbox",
                Integer.class);
        Integer paymentCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM captured_payments",
                Integer.class);
        Long total = jdbc.queryForObject(
                "SELECT total_minor_units "
                + "FROM daily_capture_totals WHERE currency = 'USD'",
                Long.class);

        assertEquals(1, inboxCount);
        assertEquals(1, paymentCount);
        assertEquals(1234L, total);
    }
}
```

**This is an illustrative integration test:** it requires Testcontainers, PostgreSQL driver, migrations, Spring context, bean scanning, and related configs. Do not put `@Transactional` on this test class if you want to observe **real commits** of each service call; default test-managed transaction rollbacks would mask the behavior under test.

This test proves **applying one event twice through the same processor/DB** increases the business total only once. It **does not yet prove** Kafka ACK/offset behavior, broker redelivery, or producer externalization.

## 37. Failure injection: marker inserted yet projection fails

A test even more important than the happy path forces an error **after the inbox marker is inserted** yet before the transaction ends. For instance, with PostgreSQL `BIGINT`, establish an initial total and supply a huge amount causing overflow on addition.

```text
Given:
  daily_capture_totals.USD = 1234
  E2 is a new event, new paymentId, amountMinorUnits = LONG_MAX

When:
  processor.apply(E2)
  -> insert inbox E2
  -> insert captured_payment E2
  -> daily total + LONG_MAX triggers numeric overflow

Then:
  transaction must ROLLBACK
  consumer_inbox does NOT contain E2
  captured_payments does NOT contain E2's paymentId
  daily_capture_totals.USD remains 1234
  broker was NOT successfully ACKed by listener
```

This is an **intentional fault-injection technique in test environments**, not production business data. You may substitute a test adapter/failpoint throwing an exception before commit, provided production business code is not altered solely for tests.

If E2 persists in `consumer_inbox` despite the total rolling back, then transaction boundaries/propagation or datasource wiring are broken. Upon redelivery, inbox E2 would wrongly cause the consumer to skip the event—a severe regression.

### Spring transaction warning

If a service catches `DataAccessException` and returns normally without marking the transaction rollback-only as expected, earlier statements might commit unexpectedly. In the handler from section 12, exceptions **propagate** to the transaction interceptor to force rollback; tests must assert the real database outcome.

## 38. Concurrency test: two parallel runs with the same key

Concurrency tests should launch two tasks **through the real bean proxy** using two separate database transactions with the same `eventId`:

```text
Thread A -> processor.apply(E)
Thread B -> processor.apply(E)

Expected:
  One thread returns APPLIED.
  The other thread returns DUPLICATE,
    or waits for commit and then returns DUPLICATE.
  consumer_inbox has one marker E.
  captured_payments has one payment P.
  daily_capture_totals increases by exactly 1234.
```

Use `CountDownLatch`/`CyclicBarrier` with timeouts so both calls genuinely contend while avoiding test deadlocks. Never assume which specific thread wins. If the first thread rolls back due to an intentional fault, the second thread may become **`APPLIED`**; that is correct behavior.

Testing with H2 or mocked repositories may fail to reproduce PostgreSQL's `ON CONFLICT`, locking, or isolation semantics. For verifying race conditions, prefer the **exact production database type** via Testcontainers or equivalent test infrastructure.

## 39. Broker integration test: ACK, redelivery, and replay

After database tests, use Kafka/RabbitMQ integration to verify the real receiving path:

```text
Given:
  Kafka topic orders.payment-captured.v1 exists
  Accounting KafkaListener and manual ACK configured properly
  Consumer DB has inbox + projection schemas
  unique eventId=E, paymentId=P

When:
  Publish message E attempt 1.

Then:
  Accounting DB has marker E, captured_payment P.
  Total increases by 1234.
  Listener ACKs after processor transaction commits.

When:
  Republish the same message E (or redeliver after crash).

Then:
  Marker E still has one row.
  Payment P still has one row.
  Total does not increase a second time.
  Duplicate is handled and safely ACKed.
```

To prove real redelivery after a crash, test restarts/rebalances/offsets matching your broker and container config; **manually publishing message E twice does not fully prove crash-recovery**, though it is a very useful test for business idempotency.

ACK scenarios must be tested with the consumer's exact **ack mode, error handler, converter, and transaction manager**. On exceptions, verify the message does not commit offsets as successful and follows the intended retry/DLT flow.

## 40. Verifying the Spring Modulith producer and module boundaries

Idempotency is the consumer's responsibility, yet the producer must **provide stable event identity and contracts**. In the Spring Modulith producer application, verify:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModuleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks applicable architectural rules, including no dependency cycles, no illegal access to other modules' internal implementations, and compliance with `allowedDependencies` if declared.

Inside the same application, a `reporting` module with a listener referencing `orders.PaymentCapturedV1` creates a Java edge **`reporting → orders`**. **Runtime event flow is not a reverse Java edge.** If `orders` imports `reporting.internal` to invoke handlers or retries, it risks violating boundaries/cycles.

Test in-JVM event emission:

```java
// Structural example in the producer orders module.
@ApplicationModuleTest
class OrdersPaymentEventsTests {

    @Autowired OrderPaymentService service;

    @Test
    void capturePublishesEvent(PublishedEvents events) {
        service.capturePaymentForTest();
        assertThat(events.ofType(PaymentCapturedV1.class))
                .hasSize(1);
    }
}
```

The snippet above is a **structural template**; it requires JUnit, Spring Modulith Test, AssertJ, an `OrderPaymentService` bean/test fixture, and an appropriate database. `PublishedEvents` proves the Spring event was published; **it does not prove Kafka received the message, registry resubmission works, or the accounting consumer deduplicated it**.

With the accounting consumer **in a separate process**, `ApplicationModules.verify()` in the producer app cannot directly inspect the consumer's database, transactions, or Java module graph. Run **independent consumer integration tests** and consumer contract tests.

## 41. Observability: tracking both duplicates and processing errors

Do not log simply "event processed" for every delivery. A consumer needs separated telemetry:

| Conceptual metric/log | Meaning | Alert to watch |
| --- | --- | --- |
| `events_received` | Number of deliveries reaching consumer | Abnormal spikes from retries |
| `events_applied` | Business facts successfully applied | Reconcile against source |
| `events_deduplicated` | Redeliveries whose side effects were skipped | Spikes from broker/producer retries |
| `events_invalid` | Schema/validation failures | Producer contract regression |
| `business_key_conflicts` | Different event IDs sharing `paymentId` | Inconsistent producer data |
| `consumer_db_rollbacks` | Unfinished transactions | DB outage, deadlock, constraints |
| `consumer_processing_latency` | Processing latency per record | Bottleneck/slow DB |
| `consumer_lag` | Broker reading backlog | Low processing throughput |
| `dlt_pending_age` | Age of un-re-driven DLT messages | Forgotten incidents |

These are **suggested telemetry names**, not default metrics emitted by Spring Kafka/Spring Modulith. Attach `eventType`/`source` and logical processor to metrics, yet **avoid using `eventId` as a metric label** due to excessive cardinality. Event IDs belong in governed structured logs/traces.

Never log emails, card numbers, tokens, or full payloads into error messages/DLTs lacking proper access controls. Log event IDs, classified payment IDs, source, grouped error categories, and needed correlation IDs.

## 42. Runbook when seeing duplicate deliveries or wrong accounting

An investigation procedure:

1. **Identify `eventId` and `paymentId`** in dispute.
2. **Check inbox marker:** does the logical consumer/source/event key exist and commit?
3. **Check business tables:** was payment P accounted? Do amount/currency match the contract?
4. **Check totals/projections:** were totals incremented multiple times, or is the marker present while the projection is missing?
5. **Check broker delivery:** was there offset redelivery, replay, producer resubmission, or dual-publishing?
6. **Check transaction/ACK ordering:** did the processor commit before ACK, or did self-invocation drop `@Transactional`?
7. **Check business conflicts:** same `paymentId` with a new event ID, or same ID with a different payload?
8. **Classify error:** transient DB, deserialization, poison event, or source bug?
9. **Controlled remediation:** fix code/migrations, re-drive/DLT, reconcile, and audit.
10. **Add regression tests:** reproduce the exact crash window or race condition observed.

**Never arbitrarily delete inbox markers to "re-run an event"** if side effects already committed. Doing so can double-add revenue. When data corrections are needed, use **audited reconciliation/compensating business operations** with clear business rules.

## 43. CI quality gate for consumer idempotency

A pipeline spanning both producer and consumer should protect distinct invariants:

```text
Pull request
    |
    v
Compile + validation/contract unit tests
    |-- eventId, amount, currency, version?
    '-- sensitive fields omitted?
    |
    v
Producer: ApplicationModules.verify()
    '-- No cycles / invalid API dependencies?
    |
    v
Producer: @ApplicationModuleTest + PublishedEvents
    '-- Spring event published for right business fact?
    |
    v
Consumer: PostgreSQL Testcontainers
    |-- Same E twice -> one effect?
    |-- Marker + projection roll back together?
    |-- Different E, same paymentId -> conflict?
    '-- Two concurrent E -> one effect?
    |
    v
Broker/consumer integration
    |-- ACK after DB commit?
    |-- Redelivery, error handler, DLT?
    '-- Replay/dual-version does not double-count?
    |
    v
Failure/recovery tests
    '-- Crash between commit and ACK?
    |
    v
Merge/release when required gates PASS
```

Not every failure-injection test needs to sit in the fastest job, yet checks guarding monetary transactions and deduplication must **actually run in a mandatory stage**. Avoid `skipTests`, `@Disabled`, or test filters that keep CI green without running database/broker tests.

**One Mockito unit test and one `PublishedEvents` test are not enough to declare a system idempotent.** Race conditions require real database unique constraints/transactions; ACK semantics require real brokers/containers and listener configurations.

## 44. Pre-production review checklist

| Question | Expected evidence |
| --- | --- |
| Does the event keep a stable ID across retries/resubmits? | Producer contract/recovery tests |
| Does the inbox key match logical processor/source/scope? | Schema review and duplicate tests |
| Is there a real unique constraint in the DB? | Migrations and concurrency integration tests |
| Do marker and side effect share one transaction? | Failure-injection rollback tests |
| Is there a business key blocking different event IDs for the same fact? | Payment ID conflict tests |
| Are already-processed duplicates safely ACKed? | Listener + broker tests |
| Are business/database exceptions prevented from wrongful ACKs? | Negative listener/error-handler tests |
| Where do malformed messages failing before the listener go? | Deserializer/DLT tests |
| Do concurrent processors share deduplication state? | Multi-instance/concurrency tests |
| Can replay or v1–v2 migration duplicate business effects? | Replay/contract migration tests |
| Does inbox TTL cover the replay window? | Retention policy and tests |
| Are there external HTTP/email side effects? | Idempotency keys/outbox/compensation |
| Is broker ACK vs. consumer DB commit separation understood? | Crash-window tests |
| Do metrics/alerts separate duplicates from business errors? | Dashboards/runbooks |
| Do module boundaries pass? | `ApplicationModules.verify()` |
| Does CI execute integration tests? | Job logs, failures block merge |

Pair this checklist with the actual **SQL schemas, transaction managers, ACK modes, and error handlers**. Never infer from annotation names that a database and Kafka share an atomic transaction.

## 45. Self-check exercises and answers

### Exercise 1 — After DB commit yet before ACK

The consumer receives `PaymentCaptured(E)`, writes payment P and inbox marker E, commits PostgreSQL successfully, and then crashes before Kafka ACK.

**Question:** What must happen on redelivery?

**Answer:** Recognize inbox key E already committed, **do not add revenue a second time**, and then ACK the valid duplicate per policy. This is the exact crash window an inbox resolves.

### Exercise 2 — Writing the marker in a separate transaction

A service commits `processed_events(E)` first, and then the projection update fails.

**Question:** What is the consequence?

**Answer:** Redelivery sees E already processed and skips it, even though the business effect never finished. **Marker and side effect must share the same transaction.**

### Exercise 3 — Using `existsById`

Two replicas simultaneously call `existsById(E)` and both see false.

**Question:** Is `synchronized` on one replica enough?

**Answer:** **No.** Other replicas do not share that lock. An atomic insert backed by a database unique constraint or equivalent distributed deduplication mechanism is required.

### Exercise 4 — Same `paymentId` yet different `eventId`

E1 and E2 carry different event IDs, both describing a capture for payment P.

**Question:** Is an inbox keyed by `eventId` enough?

**Answer:** **Not yet.** Add a business-unique rule on `paymentId` or the corresponding capture identity, plus a policy for handling source anomalies.

### Exercise 5 — Producer retries and consumer retries

The producer resubmits E after a timeout; the consumer also redelivers E because the offset wasn't committed.

**Question:** How many messages might the consumer see?

**Answer:** Possibly **more than one**. The right goal is applying the side effect once per logical consumer and business fact, rather than expecting the broker to guarantee single delivery.

### Exercise 6 — Kafka transactions

A consumer enables Kafka transactions while writing accounting tables in an ordinary PostgreSQL database.

**Question:** Does that automatically make PostgreSQL and Kafka offset commits atomic?

**Answer:** **Not by default.** Examine concrete transaction coordination; inbox/unique constraints and ACKing after DB commit remain essential strategies.

### Exercise 7 — Renaming a Kafka consumer group

A team changes the group ID and replays from the beginning, while using an inbox marker keyed by a stable logical processor.

**Question:** Will every payment be added again?

**Answer:** **No**, provided inbox markers and business constraints still hold data and the consumer handles them properly. Changing group IDs does not wipe deduplication state; conversely, if the inbox was truncated, replay can cause duplicates.

### Exercise 8 — Is DLT considered processed?

An event fails deserialization, and the error handler moves it to a DLT.

**Question:** Should a processed marker be created as if the event were accounted?

**Answer:** **No.** The business effect never happened. DLT/quarantine needs a separate fix/re-drive process; "successfully applied" markers are recorded only after valid processing.

### Exercise 9 — Refund event

`PaymentCaptured(E1,P)` was processed; later `PaymentRefunded(E2,P)` arrives.

**Question:** Should E2 be dropped because `paymentId` P already exists?

**Answer:** **No.** A refund is a new business fact needing its own contract/handler. Use a refund ID or event ID to deduplicate refund events and apply refund logic properly.

### Exercise 10 — External HTTP API outside the database

A consumer writes the inbox marker in PostgreSQL, calls a money transfer API successfully, and then the DB transaction rolls back.

**Question:** Is the inbox alone enough to prevent transferring money twice?

**Answer:** **Not yet.** HTTP side effects do not roll back with PostgreSQL. Target-side idempotency keys, an outbox, or coordination/reconciliation mechanisms are required.

### Exercise 11 — Same event ID yet different amounts

Two payloads share `eventId=E`, yet the first amount is 1234 and the next is 9999.

**Question:** Is returning `DUPLICATE` alone enough to catch the data error?

**Answer:** **Not yet.** You need a policy comparing immutable fields or canonical payload hashes to alert on improper producer ID reuse, even though business effects aren't doubled.

### Exercise 12 — Purged inbox marker

Marker E is deleted after three days; ten days later an operator replays the same event E.

**Question:** What can happen?

**Answer:** The consumer treats E as new and may repeat side effects if no business guard remains. Retention must match the replay window; accounting data needs long-term business uniqueness/reconciliation.

### Exercise 13 — Two different logical consumers

Both accounting and fraud reporting must process E. Both share an inbox primary key containing only `eventId`.

**Question:** What is the risk?

**Answer:** The second consumer may be treated as a duplicate because of the first consumer's marker. Scope keys by **logical consumer** or separate inbox stores by responsibility.

### Exercise 14 — Which test proves atomicity?

A unit test mocks a repository so `existsById(E)=true` and asserts the update method is not called.

**Question:** Is that enough to prove production idempotency?

**Answer:** **Not yet.** You need integration tests with a real database, unique constraints, transactions, crash/failure injection, and concurrency.

### Exercise 15 — An event arrives out of order

`PaymentRefunded(sequence=11)` arrives before `PaymentCaptured(sequence=10)` because the captured event was retried late.

**Question:** Does a duplicate-blocking inbox solve this automatically?

**Answer:** **No.** Idempotency and ordering are two distinct problems; sequence/state machines or proper reconciliation are needed.

## 46. Summary

**Consumer idempotency when receiving events again** is not about stopping the broker from sending duplicates, but ensuring **business effects apply accurately once in business meaning when the same event is delivered or replayed multiple times**. A fundamental yet strong design uses an **inbox table with a unique constraint**, executes **the deduplication check, business record write, and projection update in the same database transaction**, and **ACKs the broker after the transaction completes**. On a crash after DB commit yet before ACK, redelivery becomes a valid no-op instead of double accounting.

Distinguish **`eventId` duplicate delivery** from **`paymentId` duplicate business facts**, and both from **valid refund/compensation events**. **Ordering, version migrations, inbox TTLs, consumer group replays, error handlers/DLTs, and non-DB HTTP side effects** each require dedicated policies; never assume an inbox alone delivers end-to-end exactly-once.

In `SPRING_MODULITH_VERIFICATION_TESTING`, verify the producer with **`ApplicationModules.verify()`** and **`@ApplicationModuleTest`/`PublishedEvents`**, while verifying consumers with **PostgreSQL transaction/unique-key integration tests**, **duplicate/concurrency/failure-injection tests**, and **broker ACK/redelivery tests**. Keeping these invariants in **CI quality gates** prevents lost events, double accounting, and architectural regressions before release.

## References

- [Spring Modulith — Working with Application Events and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring for Apache Kafka — Listener Container, Error Handling and Transactions](https://docs.spring.io/spring-kafka/reference/)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [PostgreSQL — INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/)
- [Microservices.io — Idempotent Consumer Pattern](https://microservices.io/patterns/communication-style/idempotent-consumer.html)
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html)
