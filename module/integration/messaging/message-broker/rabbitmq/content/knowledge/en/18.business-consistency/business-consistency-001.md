# Idempotency and the Impact of Reprocessing the Same Message in RabbitMQ

## 1. Real-World Problem: Is Processing an Event Twice Dangerous?

**Order Service** emits an `OrderPaid` event for **Billing Service** to issue an invoice. RabbitMQ has delivered the event, and Billing has successfully written the invoice to the database, but the connection to the broker is dropped **before the consumer ACK arrives**. RabbitMQ cannot know for sure whether the business transaction was committed, so it may redeliver that event.

If the handler only has:

```java
// WRONG example if called multiple times it generates multiple invoices.
invoiceRepository.save(new Invoice(orderId, amount));
```

then one order can generate **two invoices**. For more sensitive business operations, the consequences are **charging twice, awarding loyalty points twice, sending emails twice, or deducting inventory twice**.

The key point: **RabbitMQ guarantees and observes the state of delivery/ACK, not a shared transaction with the database and external APIs**. For safe replay, the business handler must be **idempotent**.

In the **Business Consistency** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, we learn how to build asynchronous messaging systems using exchanges, queues, bindings, routing, Java or Spring AMQP; applying publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations. The topic here is **"Idempotency and the Impact of Reprocessing the Same Message"**; this is not merely a technique to avoid duplicate logs, but protecting **business outcomes** against every form of retry, redelivery, and replay.

### After this lesson, you can

1. Define idempotency at the **business-effect level** and distinguish it from delivery deduplication.
2. Identify when a message is reprocessed: lost ACK, consumer crash, unknown publisher confirm, NACK/requeue, retry queue, DLQ replay, failover errors.
3. Choose the right-scoped **eventId**, `businessOperationId`, and idempotency key; avoid using `deliveryTag` or `redelivered` as the source of truth.
4. Build a **transactional inbox/processed_events + business logic** using unique constraints in the database.
5. Understand the "check-then-act" race condition and why **INSERT ... ON CONFLICT** in the same transaction is better than checking existence first and writing separately.
6. Write a RabbitMQ Java client consumer with manual ACK **after database commit**, treating duplicates as successes that produce no side effects.
7. Write a Spring AMQP listener with `@Transactional`, Spring `AUTO` acknowledgement, and clear DLX/error branches.
8. Protect **external (off-database)** side effects (HTTP payments, emails, inventory) with idempotency keys, outbox, and reconciliation.
9. Protect event ordering by `aggregateVersion`, distinguishing duplicates from stale events and missing events.
10. Test concurrent duplicates, crash windows, retries, DLQ replay, and cluster failover; monitor using business metrics.

> **Scope:** RabbitMQ AMQP 0-9-1, consumer acknowledgements, publisher confirms, and Java/Spring AMQP. The term "exactly once" in this article is always evaluated **along the boundary of business effects**, not equated with a message appearing only once on the network.

## 2. What Is Idempotency?

A processing operation `f` is idempotent when repeating **the same request with the same business identity** does not change the result after the first successful execution:

\[
f(f(S,e),e) = f(S,e)
\]

Where:

- `S` is the state before processing.
- `e` is an event with a **stable identity**.
- `f(S,e)` is the state after applying the event.
- Reapplying **the same e** must not produce new side effects.

Example:

```text
Initial state:
  invoice_count(orderId=O-1001) = 0

Receive OrderPaid(eventId=E-500, orderId=O-1001):
  create invoice #INV-1
  invoice_count = 1

RabbitMQ redelivers exact E-500:
  detect E-500 already processed
  DO NOT create invoice #INV-2
  invoice_count remains = 1

Consumer ACKs the redelivered delivery.
```

### 2.1. Idempotency by Outcome, Not "Never Call the Code Again"

An idempotent consumer can still:

- Parse JSON multiple times.
- Query the database multiple times.
- Write logs on each receipt.
- Increment `duplicate_seen_total` when encountering a duplicate.
- ACK different deliveries of the same event.

But it **does not repeat the business effect** such as invoice creation, payment capture, or inventory decrement.

### 2.2. Operations That Are / Are Not Naturally Idempotent

| Operation | Naturally Idempotent? | Why / How to Fix |
| --- | --- | --- |
| `SET status='PAID'` | **Conditional** | Repeating the same value does not change state, but does not sufficiently protect event ordering |
| `SET amount=100` | Yes by value | Does not automatically guarantee the right person/version |
| `balance = balance + 100` | **No** | Duplicate events add funds multiple times; requires eventId/unique guard |
| `stock = stock - 1` | **No** | Duplicates deduct stock multiple times |
| `INSERT invoice(...)` without unique | **No** | Creates one row each time |
| `INSERT ... ON CONFLICT DO NOTHING` on stable key | **Conditional** | Only if the conflict key maps to exactly one business operation |
| HTTP `POST /payments/capture` | Not by default | Needs provider idempotency key and/or reconciliation |
| Send email | Usually no | May send two emails; deduplicate by notification ID, provider support, or accept at-least-once |
| Set a feature flag = true | Usually yes | Must check side effects triggered by the flag change |
| Write "processed" log | Can be written multiple times | Does not imply the business transaction committed |

**Note:** A SQL statement `UPDATE ... SET status='PAID'` may look idempotent, but a late-arriving event after `REFUNDED` can revert the state back to `PAID`. Therefore **idempotency does not replace ordering and state transition validation**.

## 3. Why Can RabbitMQ Deliver or Produce Duplicate Messages?

### 3.1. Consumer Committed, but ACK Was Lost

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant C as Billing Consumer A
    participant DB as Billing Database
    participant B as Billing Consumer B
    Q-->>C: Deliver E-500 (tag=17)
    C->>DB: BEGIN, create invoice, COMMIT
    DB-->>C: COMMIT OK
    C--xQ: basic.ack(tag=17) lost
    Note over Q: Connection / channel closes
    Q-->>B: Redeliver E-500 (new tag)
    B->>DB: EventId E-500 already processed?
    DB-->>B: Yes → no-op
    B->>Q: ACK the redelivered copy
```

**This is the fundamental reason not to argue "we use manual ACK so it is processed only once."** Manual ACK prevents losing work when a consumer dies before ACKing, but creates the possibility of **redelivery after business commit**.

### 3.2. Publisher Did Not Receive Confirm, Then Republished

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant Q as RabbitMQ
    participant C as Billing Consumer
    P->>Q: Publish eventId E-500
    Q--xP: Publisher confirm ACK does not arrive
    Note over P: Timeout is UNKNOWN state
    P->>Q: Retry publish same E-500
    Q-->>C: Copy 1 of E-500
    Q-->>C: Copy 2 of E-500
```

RabbitMQ can hold **two distinct message copies** with the same business event ID. Both deliveries can have `redelivered=false` because **each copy is delivered for the first time**.

Therefore deduplicating only when `redelivered=true` is **insufficient** for publisher republish scenarios. RabbitMQ documentation recommends designing idempotent consumers because publisher recovery can emit duplicates when confirms are lost.

### 3.3. NACK, Cancel, Failover, and Retry/DLQ Replay

Other causes:

- Consumer sends `basicNack(tag,false,true)` or `basicReject(tag,true)`, requesting requeue.
- Consumer crashes/reconnects while a delivery is still Unacked.
- Channel closes due to protocol error or acknowledgement timeout.
- Quorum queue failover causes unacked deliveries to be redelivered.
- Service republishes from the outbox after restart because the record was not yet marked "sent".
- Retry exchange/queue or scheduler replays a business event.
- Operator replays the DLQ to recover failed tasks.
- An upstream service publishes two copies with the same content (or the same business operation with different event IDs).

**Not all duplicates are broker redeliveries.** Therefore we must separate the concept of "the same delivery being redelivered" from "two physical messages corresponding to the same business effect".

### 3.4. Local Retries Do Not Create a New Delivery

If a handler executes:

```java
for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        processBusiness(event);
        break;
    } catch (TransientDatabaseException e) {
        // Next attempt inside the same callback.
    }
}
```

then the broker still sees **one Unacked delivery** until ACK/NACK. However, the side effect can still be invoked multiple times — so **local retries must also be idempotent**.

## 4. Four Crash Windows and What Must Happen

Suppose event `E-500` creates an invoice. The handler uses a database transaction and manual consumer ACK.

| Failure Point | DB State | ACK State | Upon Redelivery | Desired Outcome |
| --- | --- | --- | --- | --- |
| Before BEGIN | Not written | Not ACKed | Process as first time | One invoice |
| After INSERT but **before COMMIT** | Transaction rolls back when connection drops | Not ACKed | Run new transaction | One invoice |
| **After COMMIT, before ACK** | Invoice + dedupe marker written | Uncertain if ACK reached broker | Detect duplicate, no-op, ACK | **Still one invoice** |
| ACK reached broker | Committed | Broker removes delivery | Not redelivered for this ACK, though another published copy may still arrive | **Still one invoice** |

### 4.1. Why Not ACK Before Commit?

```text
WRONG:
  Receive E-500
  ACK RabbitMQ
  Begin DB transaction
  Crash before COMMIT

Broker: processed E-500.
Database: no invoice.
→ Lost business effect.
```

### 4.2. Why Is "Commit Then ACK" Alone Not Enough?

```text
STILL NEED IDEMPOTENCY:
  Receive E-500
  COMMIT invoice
  Crash before ACK reaches broker
  Receive E-500 again
  Without dedupe: creates another invoice
```

**The right order is COMMIT before ACK, plus an idempotency guard in the same transaction.** No single JDBC `commit()` call makes a RabbitMQ consumer ACK share an atomic transaction with the DB.

## 5. Business Identity: Which Idempotency Key to Choose?

### 5.1. `eventId` Differs from `deliveryTag` and `correlationId`

| Field | Who Creates It? | Scope | Use as Dedupe Key? |
| --- | --- | --- | --- |
| `eventId` in payload/header | Domain producer / transactional outbox | One logical event across retries/replays | **Yes**, if stable and unique per contract |
| AMQP `messageId` | Set by producer, not auto-generated by broker | Message metadata | **Conditional**, when producer guarantees stability |
| `businessOperationId` / payment ID | Domain/service calling API | One task with external side effect | **Yes**, often better than eventId for payments |
| `orderId` | Domain | One aggregate with multiple events | **Do not use alone** if multiple events must be processed for an order |
| `aggregateVersion` | Domain | Sequence within an aggregate | Combine with `orderId` to control ordering |
| `correlationId` | App tracing/RPC | May group multiple events | Not unique per event by default |
| `deliveryTag` | Broker per consumer channel | One delivery on one channel | **No**: changes on redelivery/reconnect |
| `redelivered` | Broker boolean | Hint about delivery | **No**: does not cover duplicate copies |
| Event timestamp | Producer | A point in time | **No**: clock skew, collisions |

### 5.2. Producer Must Generate Identity **Before the First Publish**

Example payload:

```json
{
  "eventId": "7de4abf0-b26a-4f18-9ad3-c1e497318970",
  "eventType": "order.paid.v1",
  "orderId": "ORD-1001",
  "aggregateVersion": 5,
  "paymentId": "PAY-2009",
  "amount": "125.00",
  "currency": "USD",
  "occurredAt": "2026-11-28T02:00:00Z"
}
```

Producer attaches AMQP properties:

```java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .messageId(event.eventId().toString())
        .type("order.paid.v1")
        .contentType("application/json")
        .deliveryMode(2)
        .build();
```

When a publisher encounters an UNKNOWN confirm, **retry the same eventId**, do not call `UUID.randomUUID()` again to turn an old event into a "new event". To keep it stable across restarts, store `eventId` in an **outbox row in the same DB transaction that creates the event**.

### 5.3. Keys Must Be Scoped by Consumer/Business Effect

An event `OrderPaid(E-500)` can be used by:

- Billing Consumer to create an invoice.
- Loyalty Consumer to award points.
- Analytics Consumer to update reports.

If there is **one shared processed_events table** storing only `event_id`, Billing processing first could accidentally make Loyalty think it was already processed and skip it.

An appropriate key usually looks like:

```text
PRIMARY KEY (consumer_name, event_id)

("billing.invoice.v1", E-500)
("loyalty.points.v1", E-500)
("analytics.order-paid.v2", E-500)
```

Different consumers can process the same event independently. When changing a consumer's business effect or version, consider changing `consumer_name` or performing a controlled migration — do not delete dedupe history just to "rerun safely".

### 5.4. What If Payload Changed While Reusing the Same eventId?

If a producer emits two different payloads with the same `eventId` due to a bug, deduplicating solely by ID can hide data errors. Do the following:

- Define `eventId` as immutable for a logical event.
- Optionally store `payload_hash` or `schema_version` alongside the dedupe record.
- When an ID is duplicated with different hash/business fields, **do not silently treat it as the same event**; raise a contract/security error and route for investigation.
- Do not use payload hash **alone** as identity: two valid business operations can have identical bodies.

## 6. Four Levels of Idempotency

### 6.1. Level A — Naturally Idempotent Operations

For example, setting a fixed value if the state matches:

```sql
UPDATE subscription
SET enabled = TRUE
WHERE subscription_id = :id
  AND state_version = :expected_version;
```

The same version cannot be updated twice if `state_version` is incremented properly on commit. However, side effects like sending notifications still need separate protection.

### 6.2. Level B — Unique Constraints on Business Resources

If the contract states "at most one invoice per order":

```sql
CREATE UNIQUE INDEX uq_invoice_order_id
ON invoices(order_id);
```

When a duplicate message tries to insert a second invoice, the database blocks the duplicate. However, **a SQL unique violation alone does not tell whether this is a valid duplicate or a business conflict**. You must distinguish:

- Same `eventId`, same order/amount: valid retry duplicate.
- Different event, same order, different amount: **business conflict**, do not arbitrarily ACK.
- Invoice already exists, but another side effect has not completed: needs reconciliation/workflow, not merely ignoring it.

### 6.3. Level C — Transactional Inbox / Processed-Events

Each consumer persists the processed `eventId` **in the same transaction** as the business effect. Duplicate events will not be reapplied.

This is the most common approach for events that mutate **a single database** under an at-least-once delivery model.

### 6.4. Level D — End-to-End Idempotency Across Multiple Systems

When a handler calls a payment provider, sends an email, or publishes downstream events:

- A database unique constraint cannot roll back an already-processed **payment API** call.
- You need an **idempotency key at the target API**, or a **transactional outbox** to decouple side effects.
- When a provider does not support idempotency, you need a read/reconcile step, a unique business operation, and sometimes **compensation**, rather than promising absolute exactly-once.

**Conclusion:** "Using an inbox table" only protects effects placed in **the same transaction as the inbox**; it does not automatically protect external side effects.

## 7. Dedupe Strategies That Look Right but Easily Fail

| Pattern | Risk | Better Approach |
| --- | --- | --- |
| `if (!exists(eventId)) { insertInvoice(); markProcessed(); }` across two transactions | Both consumers see absent and both execute | Unique constraint and atomic transaction |
| Mark processed **before** business commit | Crash leaves event marked done without business work executed | Dedupe marker + effect in the same transaction |
| Mark processed **after** separate business commit | Crash between two commits → duplicate side effect | Same transaction, if on the same DB |
| Redis `SETNX` with 5-minute TTL for a permanent invoice | Retry after TTL re-creates the effect | Durable DB unique constraint and retention aligned with replay horizon |
| Dedupe by `redelivered=true` | Duplicate publisher copies can both be false | Stable eventId and domain check |
| Dedupe by `deliveryTag` | Tag changes on a new channel | Stable event ID |
| `SELECT exists` then `INSERT` without lock/unique | Check-then-act race | Constraint independent of app concurrency |
| Catch all `DataIntegrityViolationException` then ACK | Can mask other conflicts | Classify by constraint / business state |
| Write `processed_events` then call HTTP payment | DB commit can lose payment after crash | Outbox/workflow + provider idempotency key |
| Generate new `eventId` when republishing from DLQ | Loses dedupe history | Keep old event ID; record separate `replayAttemptId` |
| ACK duplicate before checking business state | Missing/wrong marker skips real work | Atomic marker/effect and reconciliation |
| Dedupe forever without retention policy | Table grows unbounded | Grounded retention, archive/replay policy |

## 8. Transactional Inbox: The Strongest Invariant Within One Database

### 8.1. The Invariant

For each `(consumer_name, event_id)` key pair:

> Either **both the processed marker and the business effect commit together**, or **both roll back together**. There is no durable state where "processed=true while the business logic was not executed" caused by this transaction.

```mermaid
flowchart TD
    D["RabbitMQ Delivery<br/>eventId=E-500"] --> TX["BEGIN DB transaction"]
    TX --> INS{"INSERT processed_events<br/>ON CONFLICT DO NOTHING"}
    INS -->|"0 rows: already processed"| NOOP["COMMIT no-op"]
    INS -->|"1 row: new event"| BUSINESS["Validate + write invoice"]
    BUSINESS --> OUTBOX["Optionally write outbox event<br/>in same transaction"]
    OUTBOX --> COMMIT["COMMIT DB"]
    NOOP --> ACK["ACK RabbitMQ"]
    COMMIT --> ACK
    BUSINESS -->|"Any error"| ROLLBACK["ROLLBACK DB<br/>DO NOT ACK as success"]
```

### 8.2. Why Is the Marker Inserted **at the Start of the Transaction**?

This uses the database unique index as a **concurrency arbitration gate**:

- Consumers A and B process `E-500` concurrently.
- A inserts the marker first, **not yet committed**.
- B tries to insert the same unique key; the database handles the conflict/waits for A's outcome per isolation semantics.
- If A commits, B inserts `0 rows` → duplicate, skips business effect.
- If A rolls back, B can become the processor of the new event.

A **unique constraint in the database** is mandatory. A JVM `synchronized` block is unsafe across multiple pods or processes.

### 8.3. Order of Operations Within a Transaction

```text
RabbitMQ deliver E-500
  BEGIN TRANSACTION
    INSERT processed_events(Billing,E-500) ON CONFLICT DO NOTHING

    if inserted=0:
        COMMIT
        return DUPLICATE

    validate business state
    INSERT invoice(...)
    INSERT outbox_event(invoice.created, ...)
  COMMIT

RabbitMQ consumer ACK after COMMIT.
```

If a SQL statement fails after the marker insert, rollback must roll back **both the marker and the invoice/outbox**.

### 8.4. Do Not Merge DB Transaction and RabbitMQ ACK by Calling ACK "in the Middle"

The following order is invalid:

```text
BEGIN DB
INSERT processed_event
BASIC.ACK RabbitMQ      ← bug: broker may accept ACK
INSERT invoice
ROLLBACK DB
```

When DB rolls back after the ACK has reached the broker, the business effect for the event can be lost. **Do not ACK inside a transaction that can still roll back**; exit the transaction boundary first, then ACK.

## 9. Illustrative Consistent PostgreSQL Schema

This SQL example chooses a specific contract: event `order.paid.v1` creates **one** invoice per `order_id`. PostgreSQL 14+ or a compatible version can be used.

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    order_id      VARCHAR(120) NOT NULL,
    payload_hash  VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id UUID PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL UNIQUE,
    amount NUMERIC(19, 2) NOT NULL CHECK (amount > 0),
    currency CHAR(3) NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS outbox_events (
    outbox_id UUID PRIMARY KEY,
    aggregate_id VARCHAR(120) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_outbox_unpublished
    ON outbox_events (created_at)
    WHERE published_at IS NULL;
```

### 9.1. Primary Keys and Unique Constraints Have Distinct Meanings

- `processed_events(consumer_name,event_id)`: the same event is processed at most once **by a business consumer**.
- `invoices(order_id) UNIQUE`: the same order does not produce two invoices, **even if a buggy producer attaches a new event ID**.
- `outbox_events(outbox_id)`: each logical downstream event has its own ID, republished with a stable ID when confirms are UNKNOWN.
- `payload_hash`: detects two inconsistent payloads sharing the same event ID.

Do not use `processed_events` as the sole store of business data; the invoice/outbox/main state tables remain the source of truth.

### 9.2. Atomic SQL Guard

```sql
INSERT INTO processed_events
  (consumer_name, event_id, order_id, payload_hash)
VALUES
  (:consumerName, :eventId, :orderId, :payloadHash)
ON CONFLICT (consumer_name, event_id)
DO NOTHING;
```

If the number of inserted rows is 0, the consumer must inspect the existing marker when the contract requires comparing the hash and order ID before treating it as a valid duplicate. For strict auditing, **never treat a conflict as success without comparing data**.

### 9.3. Race Test with Two Transactions

```text
T1 (consumer A)                 T2 (consumer B)
-------------------------       ---------------------------
BEGIN                           BEGIN
INSERT marker E-500
                                INSERT marker E-500
                                (waits on unique conflict)
INSERT invoice O-1001
COMMIT
                                INSERT returns 0 rows
                                SELECT existing marker/hash
                                COMMIT no-op

Result: 1 invoice, 1 processed event.
```

**Wrong approach:**

```text
A: SELECT EXISTS(eventId) → false
B: SELECT EXISTS(eventId) → false
A: INSERT invoice
B: INSERT invoice
A: INSERT processed marker
B: INSERT processed marker → conflict

If B already committed its effect before conflict (due to split transactions),
it may have created duplicate effects or inconsistent state.
```

### 9.4. Dedupe History Retention

The dedupe table grows over time; never delete markers simply because they are older than one day when:

- Retry queues have a 7-day retention.
- DLQs can be replayed after six months.
- Outboxes can hold pending/resend rows for weeks.
- Backup restores can make messages reappear after a disaster.

A safe policy requires a **duplicate horizon**: the maximum time a logical event can return, plus a downtime/DR margin. If markers must be purged, preserve **business uniqueness** (e.g., `invoices.order_id`) and/or archive enough dedupe data to guard against historical replay.

## 10. "ON CONFLICT DO NOTHING" Alone Can Hide Contract Conflicts

Suppose:

```text
E-500, order O-1001, amount=125.00
E-500, order O-9999, amount=9000.00 (producer bug / bad replay)
```

The same `eventId` with different content is an **inconsistent duplicate**. If SQL just returns 0 rows and ACKs, the wrong message can be silently ignored.

Handling pattern:

```text
inserted == 1:
  apply business effect
  commit

inserted == 0:
  SELECT persisted orderId, payloadHash for (consumer,eventId)
  IF both match incoming:
      commit, return DUPLICATE
  ELSE:
      raise ContractViolation
      send to incident/DLQ (do not ACK as success)
```

### 10.1. Hash Must Be Stable and Independent of JSON Formatting

If the producer serializes the same object to JSON with different field ordering or whitespace, raw byte hashes can differ despite identical meaning. There are two options:

1. Use **canonical JSON** with stable schema/serialization and hash those bytes.
2. Hash an explicit set of business fields: `eventType`, `orderId`, `amount`, `currency`, `aggregateVersion`, after canonicalization.

The purpose of the hash here is to **detect misused/reused eventIds**, not to replace `eventId` with a hash.

### 10.2. Do Not Unconditionally Treat Unique Errors on Invoices as Duplicates

If the same order receives two **different business events**: `E-500` invoice amount 125 and `E-501` invoice amount 999, the unique invoice order ID must raise a conflict. Never "ignore the exception because an invoice already exists" when the amount or operation does not match.

To distinguish them, query the existing invoice and compare the business key and contract, then log an alert/reconciliation. If the schema legitimately allows multiple invoices per order (installments/taxes), **change the unique key and domain policy** instead of rigidly enforcing one invoice/order.


## 11. Java Client + JDBC: Idempotent Consumer with Manual ACK

The following Java snippet illustrates a **consumer runtime component** using RabbitMQ Java client, Jackson, and JDBC. It does not open a mock database or simply print logs and pretend it committed: the caller must supply a `DataSource` configured to PostgreSQL containing the schema from Section 9.

### 11.1. Message Contract and Dependencies

Sample message:

```json
{
  "eventId": "7de4abf0-b26a-4f18-9ad3-c1e497318970",
  "orderId": "ORD-1001",
  "amount": 125.00,
  "currency": "USD"
}
```

Reference Maven dependencies (choose project-approved versions):

```xml
<dependencies>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
  </dependency>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.18.4</version>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.5</version>
  </dependency>
</dependencies>
```

These versions merely illustrate compatible Java APIs; follow your actual BOM/security policy. Even without a connection pool, a valid JDBC `DataSource` can be passed. Production should use a bounded pool, metrics, and timeouts.

### 11.2. Transactional Implementation

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;

import javax.sql.DataSource;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

public final class JdbcIdempotentBillingConsumer {
    private static final String CONSUMER = "billing.invoice.v1";
    private static final ObjectMapper JSON = new ObjectMapper();

    public record OrderPaid(
            UUID eventId,
            String orderId,
            BigDecimal amount,
            String currency) {}

    public enum Outcome { APPLIED, DUPLICATE }

    public static String register(
            Channel consumerChannel,
            DataSource dataSource) throws IOException {

        Objects.requireNonNull(dataSource);
        consumerChannel.basicQos(4);

        return consumerChannel.basicConsume(
            "billing.order-paid.q",
            false, // manual ACK
            (consumerTag, delivery) -> {
                long tag =
                        delivery.getEnvelope().getDeliveryTag();

                // 1. Classify malformed payloads before the transaction.
                OrderPaid event;
                try {
                    event = JSON.readValue(
                            delivery.getBody(), OrderPaid.class);
                    validate(event);
                } catch (JsonProcessingException |
                         IllegalArgumentException badPayload) {
                    // Must provision DLX/DLQ. Do not retry invalid JSON.
                    consumerChannel.basicNack(tag, false, false);
                    return;
                }

                Outcome outcome;
                try {
                    // 2. BEGIN → marker + invoice + outbox → COMMIT.
                    outcome = processInDb(dataSource, event);
                } catch (Exception failure) {
                    // Lab example: route message to DLX/DLQ
                    // if the transaction fails.
                    // Production must CLASSIFY transient SQL / conflict,
                    // delayed retry, alerts, and retry budget.
                    System.err.println(
                            "Processing failed for "
                            + event.eventId() + ": " + failure);
                    consumerChannel.basicNack(tag, false, false);
                    return;
                }

                // 3. ACK only after COMMIT; DO NOT wrap ACK in the DB
                // try/catch and NACK the same tag if ACK I/O outcome is
                // UNKNOWN (ACK may already have reached the broker).
                consumerChannel.basicAck(tag, false);
                System.out.println(
                        "eventId=" + event.eventId()
                        + " outcome=" + outcome);
            },
            cancelled -> System.out.println(
                    "Consumer cancelled: " + cancelled));
    }

    private static void validate(OrderPaid event) {
        if (event == null ||
                event.eventId() == null ||
                event.orderId() == null ||
                event.orderId().isBlank() ||
                event.currency() == null ||
                event.currency().length() != 3 ||
                event.amount() == null ||
                event.amount().signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order.paid event");
        }
    }

    private static String identityHash(OrderPaid e)
            throws Exception {
        // Canonical business fields: do not hash raw JSON whitespace.
        String canonical =
                "order.paid.v1" + "|" + e.orderId()
                + "|" + e.amount().stripTrailingZeros()
                                .toPlainString()
                + "|" + e.currency().toUpperCase(Locale.ROOT);
        byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }

    private static Outcome processInDb(
            DataSource dataSource, OrderPaid event)
            throws Exception {

        String hash = identityHash(event);

        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);

            try {
                // Insert marker in the same transaction as the invoice.
                int inserted;
                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO processed_events " +
                        "(consumer_name, event_id, order_id, " +
                        " payload_hash) VALUES (?, ?, ?, ?) " +
                        "ON CONFLICT (consumer_name, event_id) " +
                        "DO NOTHING")) {
                    ps.setString(1, CONSUMER);
                    ps.setObject(2, event.eventId());
                    ps.setString(3, event.orderId());
                    ps.setString(4, hash);
                    inserted = ps.executeUpdate();
                }

                if (inserted == 0) {
                    // This could be a valid duplicate
                    // or a reused eventId with a different payload.
                    String storedOrder;
                    String storedHash;
                    try (PreparedStatement ps = db.prepareStatement(
                            "SELECT order_id, payload_hash " +
                            "FROM processed_events " +
                            "WHERE consumer_name=? AND event_id=?")) {
                        ps.setString(1, CONSUMER);
                        ps.setObject(2, event.eventId());

                        try (ResultSet rs = ps.executeQuery()) {
                            if (!rs.next()) {
                                throw new IllegalStateException(
                                        "Dedupe marker unexpectedly absent");
                            }
                            storedOrder = rs.getString(1);
                            storedHash = rs.getString(2);
                        }
                    }

                    if (!event.orderId().equals(storedOrder) ||
                            !hash.equals(storedHash)) {
                        throw new IllegalStateException(
                                "Same eventId with different business data");
                    }

                    db.commit();
                    return Outcome.DUPLICATE;
                }

                UUID invoiceId = UUID.randomUUID();

                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO invoices " +
                        "(invoice_id, order_id, amount, currency, status) " +
                        "VALUES (?, ?, ?, ?, ?)")) {
                    ps.setObject(1, invoiceId);
                    ps.setString(2, event.orderId());
                    ps.setBigDecimal(3, event.amount());
                    ps.setString(4, event.currency());
                    ps.setString(5, "CREATED");
                    ps.executeUpdate(); // UNIQUE(order_id) adds extra protection
                }

                // Outbox shares the same DB transaction; DO NOT publish to
                // RabbitMQ directly inside the transaction and assume atomicity.
                UUID outboxId = UUID.randomUUID();
                String outgoingJson = JSON.writeValueAsString(
                        java.util.Map.of(
                            "eventId", outboxId.toString(),
                            "eventType", "invoice.created.v1",
                            "invoiceId", invoiceId.toString(),
                            "orderId", event.orderId()));

                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO outbox_events " +
                        "(outbox_id, aggregate_id, event_type, payload) " +
                        "VALUES (?, ?, ?, CAST(? AS jsonb))")) {
                    ps.setObject(1, outboxId);
                    ps.setString(2, event.orderId());
                    ps.setString(3, "invoice.created.v1");
                    ps.setString(4, outgoingJson);
                    ps.executeUpdate();
                }

                db.commit();
                return Outcome.APPLIED;

            } catch (Exception failure) {
                db.rollback();
                throw failure;
            }
        }
    }
}
```

### 11.3. Limitations of the Snippet

The code serves to verify transactional behavior, but is **not a standalone production program**:

- The caller must create/configure the `DataSource`, PostgreSQL schema, RabbitMQ connection, and a **long-lived consumer channel**.
- The `billing.order-paid.q` queue and DLX/DLQ are created by a provisioner/IaC; the runtime consumer only needs read permissions.
- Transient SQL errors are currently **NACKed without requeue** for ease of observation. Production needs error classification, bounded backoff retries, and corresponding DLQ/parking; **if the DLX is missing, messages may be discarded**.
- Never catch and ACK every `Exception`: only ACK once `processInDb` has committed or confirmed a valid duplicate.
- `identityHash` is only an illustrative canonicalization; you need a shared normalization contract for amount/currency/order ID/version agreed with the producer.
- If `db.commit()` throws due to connection loss, the commit state **may be unknown**. Do not conclude "definitely not committed" from the exception alone; the returning message will be arbitrated by the idempotency guard.
- If a different event with a **new eventId** tries to create an invoice for the same order, `invoices.order_id` uniqueness rolls back the transaction; this is a business conflict needing reconciliation rather than treating it as a retry duplicate.
- ACK/NACK must use the **same receiving channel** and `multiple=false`, especially when other workers process concurrently.
- The example lacks queue ownership/graceful shutdown/recovery management; cancel the consumer, drain inflight work, then close the channel/connection cleanly per lifecycle.

### 11.4. Why Can the Marker Be Committed Before ACK?

Because the marker and invoice are **in the same database transaction**, after `db.commit()` both exist together. If the ACK is lost, next time `INSERT ... ON CONFLICT DO NOTHING` returns 0 → hash matches → no-op → ACK the redelivered message.

If an error occurs before commit, rollback removes **both the marker and the invoice/outbox**. The delivery then enters the recovery path where it can be genuinely processed without being blocked by a bogus marker.

## 12. Experimenting with Java: One Event, Two Physical Messages

To verify idempotency, you can publish **two copies with the same eventId**. This is an important case because both deliveries may have `redelivered=false`.

### 12.1. Minimal Java Publisher for the Lab

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

public final class PublishDuplicateLab {
    static void publishTwice(
            Channel publisherChannel,
            String queue,
            String sameJson,
            String stableEventId) throws Exception {

        publisherChannel.confirmSelect();

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .messageId(stableEventId)
                .deliveryMode(2)
                .build();

        byte[] body =
            sameJson.getBytes(StandardCharsets.UTF_8);

        // Default exchange: routing key = queue name.
        publisherChannel.basicPublish(
            "", queue, true, props, body);
        publisherChannel.basicPublish(
            "", queue, true, props, body);

        publisherChannel.waitForConfirmsOrDie(10_000);
    }
}
```

**Preconditions:** `queue` must exist and the producer must have write permission. The lab requires a queue provisioned in a test vhost, never using production queue names. `mandatory=true` does not replace handling `basic.return`; the example assumes the queue has a valid route. Publisher confirms protect the publishing path but **do not merge two copies into one**.

### 12.2. Expected Results to Reconcile

For two physical copies with the same `eventId=E-500`:

```text
RabbitMQ:
  deliveries received = 2
  broker redelivered flags can both be false
  consumer ACKs (one per delivery) = 2

Database:
  processed_events(E-500, billing.invoice.v1) = 1 row
  invoices(orderId=ORD-1001)                 = 1 row
  outbox_events(invoice.created for O-1001) = 1 row

Metrics:
  applied_total   += 1
  duplicate_total += 1
```

Do not expect the ACK count to equal the invoice count. An idempotent consumer **ACKs valid duplicates** after verifying DB completion; it does not NACK them indefinitely.

### 12.3. Testing Two Concurrent Consumers

Place two consumers on **two channels** on the same queue and publish multiple copies with the same ID. Even if both callbacks enter the DB simultaneously, the **database unique constraint** must ensure only one transaction executes the business effect.

If the code only checks `if (!processed)` in Redis/local cache without a DB constraint, concurrent duplicate tests easily produce two invoices.

## 13. Spring AMQP: `@Transactional` and Container ACK

Spring AMQP cleanly separates the **database transaction** from **RabbitMQ consumer acknowledgement**. With Spring `AcknowledgeMode.AUTO`, the container ACKs after the listener completes successfully, while the `@Transactional` service commits/rolls back when the service method exits.

### 13.1. Listener Configuration

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 2
        prefetch: 4
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Meaning:

- Two consumers can process events concurrently; **unique constraints** are the safeguard against duplicate races.
- Prefetch only bounds **Unacked deliveries**; it does not guarantee an event is received only once.
- Spring `AUTO` **is not AMQP autoAck=true**. For synchronous listeners, the container normally ACKs after the listener returns normally.
- `default-requeue-rejected: false`: exceptions typically reject without requeue; requires a **provisioned DLX/DLQ** to avoid discarding messages. Do not copy this setting into production without a recovery topology.
- To retry transient failures, configure an appropriate retry advice/recoverer; avoid creating an unbounded hot requeue loop.

### 13.2. Transactional Service Keeping Marker and Invoice Together

The following version uses `JdbcTemplate` to avoid ORM-specific unique violation handling. Table names match the schema in Section 9.

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;

@Service
public class BillingTransactionalService {

    public record OrderPaid(
        UUID eventId,
        String orderId,
        BigDecimal amount,
        String currency) {}

    public enum Result { APPLIED, DUPLICATE }

    private static final String CONSUMER = "billing.invoice.v1";

    private final JdbcTemplate jdbc;

    public BillingTransactionalService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Result apply(OrderPaid event, String payloadHash) {

        int inserted = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name, event_id, order_id, payload_hash) " +
            "VALUES (?, ?, ?, ?) " +
            "ON CONFLICT (consumer_name, event_id) DO NOTHING",
            CONSUMER, event.eventId(),
            event.orderId(), payloadHash);

        if (inserted == 0) {
            Map<String, Object> previous = jdbc.queryForMap(
                "SELECT order_id, payload_hash " +
                "FROM processed_events " +
                "WHERE consumer_name=? AND event_id=?",
                CONSUMER, event.eventId());

            if (!event.orderId().equals(previous.get("order_id")) ||
                !payloadHash.equals(previous.get("payload_hash"))) {
                // Exception must trigger DB transaction rollback.
                throw new IllegalStateException(
                    "eventId reused with different payload");
            }
            return Result.DUPLICATE;
        }

        UUID invoiceId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO invoices " +
            "(invoice_id, order_id, amount, currency, status) " +
            "VALUES (?, ?, ?, ?, ?)",
            invoiceId, event.orderId(),
            event.amount(), event.currency(), "CREATED");

        // SQL outbox event in the same DB transaction:
        UUID outboxId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO outbox_events " +
            "(outbox_id, aggregate_id, event_type, payload) " +
            "VALUES (?, ?, ?, " +
            "CAST(jsonb_build_object(" +
            "'eventId', CAST(? AS text), " +
            "'invoiceId', CAST(? AS text), " +
            "'orderId', CAST(? AS text)) AS jsonb))",
            outboxId, event.orderId(), "invoice.created.v1",
            outboxId, invoiceId, event.orderId());

        return Result.APPLIED;
    }
}
```

**SQL Note:** `jsonb_build_object` already returns JSONB, so it can be written concisely without the outer CAST; the example highlights that the payload is generated **within the same DB transaction** without calling RabbitMQ in the service. Real applications should standardize the outbox format and schema versioning.

### 13.3. Listener Parses and Calls a Separate Bean Service

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Locale;

@Component
public class BillingOrderPaidListener {
    private final BillingTransactionalService service;
    private final ObjectMapper mapper;

    public BillingOrderPaidListener(
            BillingTransactionalService service,
            ObjectMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.order-paid.q")
    public void onDelivery(String json) {
        BillingTransactionalService.OrderPaid event;

        try {
            event = mapper.readValue(
                json, BillingTransactionalService.OrderPaid.class);
        } catch (JsonProcessingException ex) {
            // Permanent invalid JSON; requires DLX/DLQ.
            throw new AmqpRejectAndDontRequeueException(
                "Invalid JSON", ex);
        }

        // Production: validate and canonicalize per business contract.
        if (event.eventId() == null ||
            event.orderId() == null ||
            event.amount() == null ||
            event.amount().signum() <= 0 ||
            event.currency() == null) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid required business fields");
        }

        String canonical =
                "order.paid.v1|" + event.orderId() + "|"
                + event.amount().stripTrailingZeros()
                                .toPlainString()
                + "|" + event.currency().toUpperCase(Locale.ROOT);

        String hash;
        try {
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            hash = HexFormat.of().formatHex(digest);
        } catch (java.security.NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 missing", ex);
        }

        // Transaction interceptor on a DIFFERENT bean:
        // DB COMMIT happens before this method returns.
        // Container ACKs after listener returns normally.
        service.apply(event, hash);
    }
}
```

**Constraint to remember:** `@Transactional` usually operates through a Spring proxy. If a `@Transactional` method is called via `this.apply(...)` internally within the same bean (self-invocation) or uses the wrong transaction manager, the transaction may not be applied as intended. Verify with an integration test using a real DB transaction.

### 13.4. Why Can't Spring Rabbit Transactions Be Treated as XA with the DB?

Spring AMQP has transaction support for RabbitMQ channels and transaction synchronization with other sources, but it **does not automatically create a strict distributed XA transaction** across RabbitMQ and every database/API. Spring documentation describes coordinating with a DB as **best-effort one-phase commit** in certain configurations; there is still a failure window after one side commits.

Therefore, the architecture above chooses an **atomic DB transaction for marker + invoice + outbox**, then lets RabbitMQ **ACK after the listener succeeds**. If the ACK is lost, redelivery is handled safely via idempotency.

### 13.5. When a Callback Returns an Asynchronous Future

Wrong example without configuring an async contract:

```java
@RabbitListener(queues = "billing.order-paid.q")
public void consume(String json) {
    CompletableFuture.runAsync(
        () -> service.processBusiness(json));
    // Returns IMMEDIATELY: container may ACK before DB commit.
}
```

If you genuinely use async-return types supported by Spring, configure the right version, acknowledgement mode, and exception propagation; do not `fire-and-forget` and assume the message stays Unacked until the future completes.

## 14. Spring `AUTO`, `MANUAL`, Retry, and Idempotency

### 14.1. Three Different ACK Modes

| Mode | Who ACKs? | Notes |
| --- | --- | --- |
| `AcknowledgeMode.AUTO` | Container when listener succeeds | Suitable for synchronous listener + transactional service |
| `AcknowledgeMode.MANUAL` | Listener code via `Channel` and delivery tag | Must ACK after the transaction has completed |
| `AcknowledgeMode.NONE` | RabbitMQ auto-ack | Risk of losing events if consumer crashes before business commit |

**Do not confuse `AUTO` in Spring with `autoAck=true` in RabbitMQ.** This confusion often leads learners to pick the wrong reliability level.

### 14.2. With Manual ACK and Spring `@Transactional`

If a listener has `@Transactional` directly on its own method and calls `channel.basicAck` *inside the method* before the transaction interceptor commits, the ACK can occur **before DB commit**. Safe approach:

- Place the transactional business logic in a **service method on a separate bean**.
- The listener calls the service; the service returns **after the transaction commits**.
- Only after receiving the result does the listener ACK the tag over the same channel.

Or use Spring container `AUTO` for synchronous flows as in Section 13. Never just check for the annotation and claim "ACK happened after commit".

### 14.3. Duplicates Are Not Errors Requiring a DLQ

For an event with the same ID and same already-committed payload/business effect:

```text
Received E-500 again
  → DB guard returns DUPLICATE
  → transaction finishes cleanly
  → container ACKs delivery
  → increment duplicate_seen_total
```

**Do not NACK infinitely** on a valid duplicate, because retrying will never turn it into a new event.

### 14.4. When Errors Occur Before Commit

If a SQL timeout, DB deadlock, or transient API failure occurs before the effect commits:

- Let the transaction roll back.
- Do not write the marker as "done" outside the transaction.
- Propagate the exception to retry/advice/container.
- Apply retries with a **budget and backoff**, then dead-letter/delayed retry when exhausted.
- Do not hot-requeue indefinitely during a dependency outage.
- For an unknown DB commit result, **let the next delivery reconcile against the unique marker**, rather than generating a new eventId.

## 15. Side Effects Outside the DB: Idempotency Is Much Harder

### 15.1. A DB Transaction Cannot Roll Back an Already-Succeeded HTTP Payment

```mermaid
sequenceDiagram
    participant C as Consumer
    participant DB as Local Database
    participant API as Payment Provider
    C->>DB: BEGIN
    C->>DB: INSERT processed E-500
    C->>API: Capture payment PAY-2009
    API-->>C: Payment committed OK
    C->>DB: INSERT invoice → SQL error
    C->>DB: ROLLBACK (marker lost)
    Note over API: Payment was still captured
    Note over C: Retry of E-500 may call capture again
```

This is the **dual-write problem**. Atomic marker+invoice **does not** imply atomic marker+payment provider.

### 15.2. Use an Idempotency Key at the Target API

If the payment provider supports an idempotency key:

```http
POST /payments/capture
Idempotency-Key: capture-PAY-2009
Content-Type: application/json

{"paymentId":"PAY-2009","amount":"125.00","currency":"USD"}
```

On timeout or retry, resend the **same key for the same logical operation**. The provider can return the previous result instead of charging again.

Conditions:

- Read and verify the specific provider's **idempotency semantics, key retention duration, and conflict behavior**.
- The key should represent the **capture operation**, rather than automatically using a global eventId if one event triggers multiple different side effects.
- Do not send a different payload with an old key; the provider will usually reject it or require investigation.
- If provider retention is shorter than your replay horizon, you need **reconciliation and your own operation record**.

### 15.3. Saga/Operation State When Outcome Is UNKNOWN

One model:

```text
payment_operations:
  operation_id=CAPTURE-PAY-2009  (unique)
  status=PENDING | IN_PROGRESS | SUCCEEDED | FAILED | UNKNOWN
  provider_reference=...
  next_retry_at=...
  attempt_count=...

Consumer:
  - record operation intent in DB (idempotent)
  - ACK after intent commits if contract is "accepted for async work"
  - separate worker executes capture with stable key
  - if timeout → UNKNOWN, reconcile with provider
  - only transition to SUCCEEDED after a reliable result
```

Requires lease/timeout/fencing when multiple workers exist; do not hold an AMQP delivery Unacked for hours waiting on a provider.

### 15.4. Transactional Outbox for Outbound Events

In the invoice creation transaction, insert an `InvoiceCreated` outbox row. A publisher worker reads pending rows, publishes to RabbitMQ with `messageId=outbox_id`, waits for publisher confirm (and handles mandatory returns), then marks it sent.

```mermaid
flowchart LR
    Q["OrderPaid queue"] --> C["Billing consumer"]
    C --> TX["DB transaction<br/>processed + invoice + outbox"]
    TX --> ACK["ACK input delivery"]
    TX --> PUB["Outbox relay"]
    PUB -->|"publish confirmed"| EX["invoice.events exchange"]
    EX --> OTHER["Downstream queues"]
```

If the confirm is lost, the relay may send a copy of `InvoiceCreated` again. **Downstream consumers must also be idempotent** based on the stable `outbox_id/eventId`.

Do not publish events to the broker **inside the DB transaction** and assume the two commits are atomic. The outbox chooses **at-least-once publish + idempotent consumers**, not a promise of exactly-once transport.

### 15.5. Is Email/Notification "Exactly Once"?

Many email providers do not provide strong idempotency semantics across all APIs. You can apply:

- Unique `notification_operation_id` in the application.
- Notification outbox and delivery status.
- Provider message ID, dedupe key, or read-back API if supported.
- Accept and declare **at-least-once sends** if provider outcomes cannot be confirmed.
- Reconciliation/manual escalation for legally significant or critical transactional emails.

**Never claim "we have processed_events so emails are sent exactly once"** if emails are sent outside the DB transaction.

## 16. Idempotency and Ordering Are Two Distinct Invariants

### 16.1. Duplicate Events Differ from Out-of-Order Events

```text
Current order state: version=3

Receive version=3 again, old eventId:
  DUPLICATE → no-op

Receive version=2 (never processed in this consumer):
  STALE / OUT-OF-ORDER → requires clear policy

Receive version=5 while at version=3:
  GAP (missing version=4) → defer/alert/reconcile
```

**Same eventId** means reprocessing **the same logical event**. An **old version** could be a valid delayed event, not a duplicate; you cannot simply "ignore any version <= current" if the business requires auditing or other side effects.

### 16.2. Atomic Version Guard

For a projection where `last_version` increments sequentially per event:

```sql
UPDATE order_projection
SET
    status = :next_status,
    last_version = :incoming_version
WHERE
    order_id = :order_id
    AND last_version = :incoming_version - 1;
```

Depending on affected rows:

- **1**: the next version was applied.
- **0**: must distinguish missing event, stale, duplicate, or entity not yet created.
- Never "ACK as success" when the state cannot be verified.

### 16.3. Durable Inbox for Out-of-Order Events

```text
Database state lastVersion=3
Receive v5:
  store event in pending_inbox(orderId,version=5)
  commit inbox → ACK delivery

Receive v4:
  apply v4 → state lastVersion=4
  find pending v5
  apply v5 → state lastVersion=5
```

With a durable inbox, ACK means **work has been durably recorded**, not necessarily that the final business effect executed immediately. SLOs must measure from event created to **final business commit**, not stop at inbox commit.

### 16.4. Priority and Competing Consumers Make It Worse

- Multiple consumers can commit v2 before v1.
- Message priority can cause a "newer" event to be delivered before an "older" event.
- Requeue or retry queues can push an event later.
- Single Active Consumer reduces active subscribers but **does not serialize tasks** if the listener delegates asynchronously.
- Quorum queues increase message durability, **not exactly-once business state**.

If strict ordering per `orderId` is needed, use ordered lanes/partitions, synchronous processing, or a version guard + durable inbox. Idempotency only handles **replays of the same event**.

## 17. Broker Settings, Consumer Flow Control, and Dedupe Effectiveness

### 17.1. Prefetch and Consumer Count

A consumer with `prefetch=1` only holds one Unacked delivery; multiple consumers/replicas can still concurrently receive **copies of the same logical event** or different events.

```text
2 replicas × 4 consumers/replica × prefetch 10
≈ 80 potential Unacked deliveries across the deployment.
```

Among them there may be two copies with the same `eventId`. **Only a database constraint across all replicas** guarantees a unique business effect.

### 17.2. Quorum Queues and Publisher Confirms

Quorum queues replicate messages by consensus, protecting durability when a majority is available. Publisher confirms show that the broker accepted a publish per queue semantics; consumer ACK only tells the broker it may drop the delivery after application handling.

They **do not equal business exactly-once**:

- Confirm timeout → producer may republish a duplicate.
- Consumer ACK timeout/loss → broker may redeliver.
- Quorum leader failover → unacked deliveries need recovery.
- If a caller uses AMQP `autoAck=true`, messages can lose business effects on crash even on a quorum queue.

### 17.3. Retry and DLX

When a consumer encounters errors:

| Case | What to Do? | Relevance to Idempotency |
| --- | --- | --- |
| Transient database error before commit | Roll back, bounded retry with backoff | EventId stays unchanged |
| Unknown database commit outcome | Do not generate new ID, retry/reconcile | Unique marker arbitrates |
| Valid duplicate | Return success, ACK | Do not hot-retry |
| Same eventId, different payload | Contract violation, alert/DLQ | Do not ACK as normal duplicate |
| Permanent invalid schema | Reject without requeue → DLQ if configured | Do not write `processed=true` without an effect |
| Provider timeout after side effect | Reconcile/idempotency key | Do not multiply side effects |
| DLQ replay after 30 days | Keep logical event ID | Dedupe retention must be sufficient |
| Retry queue TTL returns to main | Process same event ID, increment attempt metadata | Do not reset idempotency |

**A DLX does not automatically guarantee a DLQ exists.** Proper exchange, binding, and target queue topology are required. `basicNack(tag,false,false)` without a matching DLX can discard messages.

### 17.4. "Processed Once" Can Mean Multiple Deliveries, One Effect

An at-least-once delivery system can have:

```text
physical deliveries  = 5
same logical event ID = E-500
handler invocations   = 5
DB invoice inserts    = 1
outbox entries        = 1
consumer ACKs         = 5
```

This can be **correct and desirable behavior**. Do not try to force `handlerInvocations=1` by disabling retries/redeliveries; make **business effect count=1** for a logical event while observing the causes of duplicate deliveries to optimize load.


## 18. Idempotency Tests Must Verify **Business Invariants**

### 18.1. From Product Requirements to Measurable Invariants

For a contract of one invoice per paid order:

```text
INVARIANT A:
  count(invoices where order_id='ORD-1001') <= 1

INVARIANT B:
  count(processed_events where
        consumer_name='billing.invoice.v1'
        and event_id='E-500') <= 1

INVARIANT C:
  Invoice exists AND processed marker exists
  must commit together or roll back together.

INVARIANT D:
  If input E-500 is redelivered 10 times,
  invoice amount / status is not erroneously reapplied.

INVARIANT E:
  An event with the same eventId but different business fields
  must be detected as a contract violation.
```

Merely checking `consumer ACK count` or "no exceptions thrown" does not prove those invariants. **Database state is the primary measurement.**

### 18.2. Fault Matrix by Crash Window

| Fault Injection | What to Verify | Failure Sign |
| --- | --- | --- |
| Kill consumer before BEGIN | Message redelivered, invoice written once | Message lost or missing invoice after recovery |
| Kill after marker insert, before commit | Marker and invoice roll back together | Marker "done" exists while invoice does not |
| Kill after invoice insert, before commit | No orphan invoice on rollback | Invoice appears without a marker |
| Kill after commit, before ACK | Redelivery is a valid duplicate | Extra invoice/outbox written |
| Lost/UNKNOWN publisher confirm | Producer resends same eventId | Consumer creates multiple invoices |
| Publish two identical copies | Dedupe applies even if `redelivered=false` | Second copy creates a new effect |
| Two consumers receive duplicate concurrently | Unique constraint arbitrates atomically | Both inserts succeed |
| One copy same ID, different amount | Conflict detected | Wrong copy ACKed as duplicate |
| DB transaction deadlock | Rollback, retry within budget | Marker exists without committed effect |
| DLQ replay after many days | Idempotent, no repeated side effect | Dedupe TTL too short |
| Quorum failover while unacked | Redelivery occurs, no duplicate effect | Invoice duplicated |
| Consumer callback loses ACK | Channel recovery, duplicate no-op | Wrong channel for ACK/tag |
| Crash after local API side effect | Dedupe/reconcile at provider | Payment captured twice |
| Retry event version=5 before version=4 | Business version guard | Projection version jumps or reverts |
| Remove message from DLQ and republish with new ID | Test must fail per policy | Replay breaks logical event identity |

### 18.3. Tests Must Not Confuse a "New Event" with a Duplicate

If an event shares `orderId` but has a **new eventId** and different business meaning, rejection by the unique invoice key may be right, yet it must be recorded explicitly as a **business conflict**, not counted in `duplicate_total`.

Minimum outcome classification:

```text
APPLIED_NEW
DUPLICATE_SAME_EVENT
CONTRACT_CONFLICT_SAME_ID
BUSINESS_CONFLICT_NEW_ID
STALE_VERSION
MISSING_VERSION
TRANSIENT_FAILURE
PERMANENT_FAILURE
DEAD_LETTERED
UNKNOWN_COMMIT_RESULT
```

Distinct outcomes help operations distinguish "idempotency is working" from "errors are being ignored".

## 19. Verification Lab from RabbitMQ to PostgreSQL

The lab uses a **dedicated vhost, queue, and database**. Never delete or replay production messages.

### 19.1. Setup

1. Provision the PostgreSQL schema from Section 9 in the **lab database**.
2. Provision the exchange/queue `billing.order-paid.q` along with DLX/DLQ in the **lab RabbitMQ vhost**.
3. Start one Java or Spring consumer instance (configured with DataSource and broker permissions).
4. Publish an `OrderPaid` event with a fixed ID and valid body.
5. Publish the same message again, then use **two consumers** or two replicas to test concurrent handling.
6. Inspect the database using the SQL queries below.

The consumer runtime account only needs permissions to consume; schema/queue provisioning is a separate privilege. **Do not hardcode passwords/tokens** in source code or article exercises.

### 19.2. Queries After First Receipt and Duplicate Receipt

```sql
SELECT
    consumer_name,
    event_id,
    order_id,
    payload_hash,
    processed_at
FROM processed_events
WHERE event_id =
    '7de4abf0-b26a-4f18-9ad3-c1e497318970'::uuid;

SELECT
    invoice_id,
    order_id,
    amount,
    currency,
    status
FROM invoices
WHERE order_id = 'ORD-1001';

SELECT
    outbox_id,
    aggregate_id,
    event_type,
    published_at
FROM outbox_events
WHERE aggregate_id = 'ORD-1001';
```

**Expectations for one logical event delivered 2–10 times:**

- One marker for `billing.invoice.v1` + eventId.
- One invoice for orderId.
- One outbox intent for `InvoiceCreated` emitted by this event.
- No event ACKed before commit on the success path.
- All valid duplicate deliveries are ACKed **after verifying the marker and business identity**.

### 19.3. Inject Crash After Commit Before ACK

In a **test build**, add a hook right after `processInDb(...)` returns and before `basicAck(...)`:

```java
// ONLY in lab environment, never deploy to production:
Outcome outcome = processInDb(dataSource, event);

if (testHookCrashAfterCommit) {
    // Simulate process termination before ACK.
    Runtime.getRuntime().halt(77);
}

consumerChannel.basicAck(tag, false);
```

When the consumer restarts:

```text
RabbitMQ redelivers E-500
DB processed_events already has E-500
Processor returns DUPLICATE_SAME_EVENT
No new invoice/outbox inserted
ACK the redelivered delivery
```

**Never execute `halt` in a production service.** It can be replaced by controlling test container lifecycles or killing processes in a test harness with guardrails so other systems are unaffected.

### 19.4. Inject Rollback Before Commit

Create a controlled error in a test right after inserting the marker and before creating the invoice/committing:

```java
// Test-only, inside the same DB transaction:
insertProcessedMarker(...);
throw new RuntimeException("Simulated before-commit failure");
// DB transaction must roll back the marker.
```

Then verify the marker **does not exist**. If the marker persists, the code used multiple transactions or wrong auto-commit settings, risking a "false processed" state that causes the message to be permanently skipped.

### 19.5. Test Real Concurrent Duplicates

Run two consumer instances on the same lab queue and publish multiple physical copies with the same eventId. With unique constraints:

- At most one transaction creates the marker.
- At most one invoice.
- At most one outbox event.
- Remaining consumers detect the duplicate and ACK.

Repeat at least a few dozen times across various concurrency levels. Do not rely on a single lucky race run as sole proof; **assert constraints and DB state** after every run.

## 20. Runbook When Operators Encounter Duplicates or State Drift

### 20.1. Message Processed Multiple Times

1. Check if `eventId` remained stable across producer retries.
2. Cross-check `messageId`, `redelivered`, publisher attempts, and broker consumer logs.
3. Identify the source: UNKNOWN publisher confirm, consumer channel reconnect, retry queue, DLQ replay, or upstream duplicate.
4. Read `processed_events` in the DB within the consumer's scope.
5. If the marker exists but the effect is missing, investigate transaction boundaries or migrations; **do not blindly delete the marker**.
6. If the effect was duplicated, halt the side-effect source (especially payments), identify the business operation ID, and reconcile.
7. Fix the application guard and rerun integration tests before replaying.

### 20.2. Case: "Marker Exists, Invoice Does Not"

In a proper single-DB-transaction model, this **cannot be a durable outcome of a successful transaction alone**. Suspect:

- Marker and invoice were written in two separate transactions.
- Handler caught an exception yet committed the marker.
- Manual operation later edited/deleted the invoice.
- Schema/backup/restore from mismatched points in time.
- "Processed" event logic meant something different from invoice completion.
- Replication lag or reading from an out-of-sync read replica.

Do not automatically delete the marker and replay immediately; identify the **source of truth, audit trail, and business compensation**.

### 20.3. Case: "Invoice Exists, Marker Does Not"

Common causes:

- Invoice was created first and the marker was written in another transaction.
- Code ignored an exception when inserting the marker.
- Operator deleted markers to run a backfill.
- Partial database restore.

Risk: replay will try to create the invoice again; unique `order_id` may block it, leaving the event stuck in retries. Reconcile the invoice/eventId, repair the marker **inside a controlled transaction**, and audit the change.

### 20.4. When the DLQ Needs Replay

A safe procedure:

1. Identify source queue, error reason, retry count, and event ID.
2. Classify the failure as permanent/transient/contract conflict.
3. Fix the dependency/code/data before replaying.
4. Preserve event ID, business operation ID, and payload contract; record a separate replay batch/attempt ID.
5. Inspect `processed_events` and business state before republishing.
6. Rate-limit the replay to avoid overload or changing per-aggregate ordering.
7. Use publisher confirms and mandatory returns; do not ACK/delete from the DLQ before ensuring the replayed copy was accepted per contract.
8. Reconcile post-replay: newly applied, duplicates, contract conflicts, DLQ residual, business SLO.

**Do not use replay as a cure-all for business errors:** Missing/out-of-order events may require fixing source data and reconciling first.

## 21. Monitoring and Auditing Within Business-Effect Scope

### 21.1. Broker Metrics Are Not Enough

RabbitMQ Management/Prometheus can provide:

- `messages_ready` and `messages_unacknowledged`.
- Delivery, ACK, redelivery, and requeue rates.
- Publisher confirms and returns.
- Queue depth, consumer count, and consumer capacity.
- Quorum/cluster health, memory/disk alarms.
- DLX/DLQ backlog if the queue is monitored.

These measurements **do not know whether an invoice was created once or a payment was captured twice**. Application/database metrics are required.

### 21.2. Suggested Consumer Metrics

| Metric | Meaning | Alert Condition |
| --- | --- | --- |
| `business_event_applied_total` | New events truly committed | Unexpected drop while incoming rate is steady |
| `business_event_duplicate_total` | Same eventId and already-processed payload | Spike during publisher reconnect/DLQ replay |
| `business_event_conflict_total` | Same ID with different payload or business conflict | **Investigate immediately** |
| `business_inbox_rollback_total` | Incomplete transactions | DB outage / migration |
| `business_effect_double_apply_total` | Invariant violation if detected | High severity |
| `invoice_unique_conflict_total` | Unique order ID blocked a conflict | Distinguish duplicates from producer bugs |
| `consumer_ack_after_commit_total` | ACK path after DB commit | Correlate with broker ACK events |
| `business_commit_latency_p99` | Time to produce the effect | Business SLA |
| `duplicate_check_latency_p99` | Cost of guard | Unique hot spots/DB contention |
| `outbox_pending_age_seconds` | Unpublished outbox items | Relay/confirm problems |
| `external_unknown_outcome_total` | HTTP timeouts with unknown side effect | Reconciliation must run |
| `replay_batch_duplicate_ratio` | Duplicate ratio during DLQ replay | Retention and replay source |
| `idempotency_marker_retention_days` | Marker retention duration | Is it sufficient for the duplicate horizon? |

These are **article-proposed metric names**, not automatically exported by the RabbitMQ exporter or Spring Actuator. Monitoring data must bound cardinality: never attach `eventId` or `orderId` as Prometheus labels per event, as that causes unbounded cardinality growth.

### 21.3. Structured Logs Reconcilable Without Exposing Sensitive Data

```text
eventId=7de4abf0-b26a-4f18-9ad3-c1e497318970
eventType=order.paid.v1
consumer=billing.invoice.v1
orderRefHash=sha256:...
brokerRedelivered=true
deliveryTag=17
transactionOutcome=COMMITTED_DUPLICATE
invoiceCountForOrder=1
outboxIntentCount=1
processingMs=42
```

`deliveryTag` is channel-scoped only; never use it as `eventId`. For payloads/payments, restrict personal data, account numbers, tokens, or secrets in logs/DLQs. Maintain audits according to access controls, retention, and organizational policy.

### 21.4. Business Alerts Matter More Than a Pretty ACK Rate

An `ACK/s=1000` dashboard can hide handlers ACKing prematurely without creating invoices. Reconcile:

```text
Source event count (logical, unique)
  ↕
RabbitMQ routed/delivered count (physical copies)
  ↕
Processed marker count (per consumer)
  ↕
Invoice/balance/operation count (business effects)
  ↕
Outbox / downstream completion count
```

A gap between **physical deliveries** and **logical events** is normal when duplicates occur. A gap between **accepted logical business events** and **final business effects** must be explained by explicit pending/error/compensation states.

## 22. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Alternative Principle |
| --- | --- | --- |
| "RabbitMQ confirmed so there won't be duplicates" | Lost publisher confirm still causes duplicate resends | Stable eventId, idempotent consumer |
| "Manual ACK guarantees exactly-once" | Crash after commit before ACK causes redelivery | Commit + idempotency + ACK |
| "Dedupe only when redelivered=true" | Duplicate physical publishes can both be false | Check identity on every delivery |
| "Use deliveryTag as message ID" | Tag changes on reconnect/channel | Domain event ID |
| "One orderId = one eventId" | Cannot process multiple events/order | EventId and aggregateVersion |
| "SELECT first then INSERT" | Race between 2 consumers | Unique constraint + atomic insert |
| "Commit marker before effect" | Event skipped even though effect never happened | Same transaction |
| "Commit effect before separate marker" | Retry creates duplicate effect | Same transaction |
| "One-hour Redis TTL protects one-year replay" | Key expires, duplicate occurs | Durable uniqueness/retention |
| "Duplicate = NACK requeue" | Hot loop never turns it into a new event | ACK valid duplicates |
| "Unique invoice violation is always success" | Masks amount conflict or producer bug | Business comparison and alert |
| "ACK inside @Transactional listener before return" | ACK can precede DB commit | Separate transactional service, then ACK |
| "Spring AUTO is AMQP autoAck" | Can choose wrong reliability semantics | Understand container semantics |
| "Calling HTTP payment inside DB tx is atomic" | HTTP side effect does not roll back | Idempotency key + saga/outbox |
| "Outbox creates exactly-once publish automatically" | Relay resends on UNKNOWN confirm | Idempotent downstream |
| "Quorum queue guarantees once" | Replication does not prevent redelivery | Dedupe effects |
| "Delete processed_events to replay" | Risk of double business effects | Audit/reconciliation/retention policy |
| "Change eventId when replaying DLQ" | Loses dedupe history | Keep logical ID, separate attempt ID |
| "Share consumer_name across services" | One service blocks another | Scope key by consumer/effect |
| "Same ID skips even with different payload" | Masks corruption/contract bugs | Payload hash/business verification |
| "With multiple consumers, synchronized is enough" | Lock is inside one JVM only | DB constraint across replicas |
| "Retry rollback-only SQL transaction" | Repeated failures even when dependency is healthy | New transaction per attempt |
| "Only check ACK rate" | Misses duplicate/missing invoices | Business invariants and reconciliation |

## 23. Self-Check Exercises and Answers

**Q1.** Billing committed an invoice and crashed before ACKing. Can RabbitMQ redeliver the event?

**Answer:** Yes. Unacked deliveries can be requeued when the channel/connection closes. The consumer must detect the duplicate and ACK the redelivered message.

**Q2.** A publisher publishes event `E-1`; the broker receives it, but the confirm is lost. The publisher republishes `E-1`. Can the `redelivered` flag on both copies be false?

**Answer:** Yes. Each physical copy can be delivered by the broker for the first time. Never deduplicate based solely on this flag.

**Q3.** Why is `deliveryTag` not used as a dedupe key?

**Answer:** The tag is scoped only to the receiving channel, not domain identity; it changes when a message is delivered over a different channel.

**Q4.** A handler adds `balance=balance+100` upon receiving `E-1`. If E-1 arrives three times without a guard, what happens?

**Answer:** The balance can increase by 300 instead of 100. An eventId/unique marker inside the balance-updating transaction is required.

**Q5.** The same `OrderPaid E-1` is processed by Billing and Loyalty. How should the dedupe key be stored?

**Answer:** By `(consumer_name, event_id)` so the two business consumers can apply effects independently.

**Q6.** Two consumers both see `SELECT exists(E-1)=false`. What happens if both write the side effect?

**Answer:** Check-then-act race; can double-apply. Use a unique constraint and an atomic transaction.

**Q7.** The marker committed in transaction A; the invoice wrote in transaction B and failed. Can event replay be wrongly blocked?

**Answer:** Yes. The bogus marker says "done" while no invoice was created. Both writes must share one transaction if on the same DB.

**Q8.** After `INSERT processed_events ON CONFLICT DO NOTHING` returns 0, can you always ACK immediately without checking anything?

**Answer:** No. Under strict contracts you must verify the stored order/payload hash so misused event IDs are not masked.

**Q9.** Same eventId but different orderId — is that considered a valid duplicate?

**Answer:** No. That is a contract violation requiring alerting/DLQ or reconciliation.

**Q10.** Can `invoices(order_id) UNIQUE` protect if the producer emits two different event IDs for the same logical order?

**Answer:** It can prevent creating a second invoice, but you must classify whether it is a business-level duplicate or another valid event; do not automatically ACK every conflict.

**Q11.** Why is `@Transactional` on a listener with a manual ACK in the middle of the method not guaranteed safe?

**Answer:** The transaction interceptor may commit **after the method returns**, whereas the code already ACKed inside. Put the transaction in a separate bean service and ACK after the service returns cleanly.

**Q12.** Is Spring `AcknowledgeMode.AUTO` the same as RabbitMQ `autoAck=true`?

**Answer:** No. Spring AUTO normally ACKs when a synchronous listener completes; broker autoAck confirms immediately upon delivery.

**Q13.** If DB commit succeeded and the consumer ACK was lost, should the marker be deleted to allow reprocessing?

**Answer:** No. Keep the marker, treat the duplicate as a no-op, and ACK the new delivery, unless there is a special correction/audit procedure.

**Q14.** Does a DB transaction roll back a payment capture already processed by an HTTP provider?

**Answer:** No. Use provider idempotency keys, reconciliation, or a workflow/saga.

**Q15.** Why is using `eventId` directly as an HTTP idempotency key sometimes insufficient?

**Answer:** One event can trigger multiple operations; the key should be scoped to the **business operation** such as payment capture, refund, or notification.

**Q16.** An outbox worker receives an UNKNOWN publisher confirm. Can it resend the outbox row?

**Answer:** It may have to resend the same stable outbox ID; downstream consumers must be idempotent to handle duplicate copies.

**Q17.** Event v5 arrives while the projection is at version 3. Is eventId idempotency enough to apply v5?

**Answer:** No. That is a version gap; v4, a durable pending inbox, or reconciliation is needed before applying v5.

**Q18.** If `processed_events` is purged after 7 days while the DLQ is replayed after 90 days, what is the risk?

**Answer:** Old events no longer have a dedupe marker and can re-create effects, unless business unique constraints or archived history still protect them.

**Q19.** An event undergoes 4 local retries within the same delivery. What happens to the delivery tag?

**Answer:** It stays the same unless the broker actually redelivers via another mechanism. Local attempts can still produce duplicate side effects if not idempotent.

**Q20.** Does a quorum queue guarantee no duplicate effects after a leader failover?

**Answer:** No. Quorum increases durability/availability with a majority, but unacked deliveries can still be redelivered.

**Q21.** Two replicas use `synchronized(eventId)` in the JVM. Is that enough to avoid races?

**Answer:** No. JVM locks do not span replicas; only a DB unique constraint or a genuinely verified distributed mechanism protects across replicas.

**Q22.** A valid duplicate has already been fully processed by the DB. Should the consumer NACK-requeue or ACK?

**Answer:** **ACK** after verifying the prior result; NACK-requeue loops pointlessly.

**Q23.** When the DB reports a unique invoice conflict for a new eventId, should it be classified into `duplicate_total`?

**Answer:** Not automatically. Read business state, compare event and amount; it may be a conflict needing investigation.

**Q24.** If a listener launches a `CompletableFuture` and returns immediately under Spring AUTO, what can happen?

**Answer:** The container may ACK before the async DB commit completes, unless a proper version-supported async return contract is used.

**Q25.** Besides ACK counts, what must a good idempotency test verify?

**Answer:** Invariants on invoice/balance/payment counts, atomic marker+effect, payload conflicts, concurrent duplicates, crash after commit before ACK, DLQ replay, and downstream side effects.

## 24. Production Deployment Checklist

- **Is logical event identity defined** stably from the producer/outbox?
- **Is the consumer/effect scope defined** for the dedupe key, avoiding one service blocking another?
- **Is `messageId` verified to be stably generated by the producer**, rather than assumed broker-generated?
- **Is there a unique constraint/database guard** across multiple consumers/replicas?
- **Are the marker and DB business effect in the same transaction**, committing/rolling back atomically?
- **Does the consumer ACK after DB commit**, never before or inside a transaction that can still roll back?
- **Are Spring AUTO/MANUAL configured properly**, without confusing them with broker autoAck?
- **Is there a plan for UNKNOWN commit results** and redeliveries without generating new eventIds?
- **Are valid duplicates ACKed as successes**, avoiding hot requeues?
- **Is reused eventId with different payload/business data detected**, rather than swallowing contract violations?
- **Are business uniqueness guards** (invoice/order/payment IDs) in place alongside event-level dedupe?
- **Are stable idempotency keys used for external APIs**, with provider retention and reconciliation?
- **If publishing downstream**, is an outbox/relay with confirms and idempotent downstream consumers used?
- **Is idempotency separated from ordering**, with version guards or ordered lanes per key when needed?
- **Are there retry budgets/backoff/DLQ**, without infinite NACK requeues?
- **Are DLX/DLQ provisioned and tested** before rejecting without requeue?
- **Are prefetch/concurrency bounded**, avoiding unbounded executors?
- **Have crash windows been tested**, especially after COMMIT before ACK?
- **Have duplicate publisher copies with `redelivered=false`** and concurrent deliveries been tested?
- **Have failover/reconnect and historical DLQ replays been tested**, not just the happy path?
- **Is dedupe retention ≥ replay/DR horizon**, with an archive/backfill/audit plan?
- **Are APPLIED/DUPLICATE/CONFLICT metrics**, business commit latency, and invariants tracked?
- **Is there a reconciliation runbook** when markers and business state diverge?
- **Are logs free of secrets/PII**, with least-privilege vhost and DB permissions?
- **Is there a rollback plan for changes to `consumer_name`/schema/uniqueness rules**, without deleting markers?

## 25. Summary

**Idempotency does not mean a message is delivered only once. It means reprocessing the same business event does not create extra unintended side effects.**

Five central principles:

1. **Accept at-least-once and potential duplicates:** Lost publisher confirms can create two copies; lost consumer ACKs can cause redelivery. `redelivered=false` is not proof that a business event appeared only once.
2. **Use stable eventId and business operation IDs:** Do not blindly use `deliveryTag`, timestamps, or `correlationId`; scope dedupe by consumer/business effect.
3. **Protect with database transaction + unique constraint:** Marker, invoice, and outbox must commit/roll back together. **ACK only after COMMIT**; upon receiving a valid duplicate, no-op and ACK.
4. **Off-DB side effects require separate mechanisms:** HTTP payments/emails do not roll back with the DB transaction; require provider idempotency keys, reconciliation, sagas/durable jobs, or compensating processes.
5. **Idempotency differs from ordering and durability:** Quorum queues, publisher confirms, retry/DLQ, prefetch, or Single Active Consumer do not replace checking business versions, uniqueness, and crash windows.

The invariant to remember:

\[
\text{Multiple physical deliveries of the same event}
\;\Longrightarrow\;
\text{At most one valid business effect per contract.}
\]

**Final question:** *If the same `OrderPaid` is published twice, processed concurrently by two pods, committed to the database while the ACK is lost, and then replayed from the DLQ six months later, can your system prove it created only one invoice and did not call payment capture again?* If not, your idempotency mechanism is not yet complete.

### Official References

- [RabbitMQ — Reliability Guide: Duplicate Messages and Idempotent Consumers](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumers and Consumer Cancellation](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Publisher Guide: Routing and Mandatory Returns](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Resilience and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Transaction Isolation and Unique Constraints](https://www.postgresql.org/docs/current/transaction-iso.html)
