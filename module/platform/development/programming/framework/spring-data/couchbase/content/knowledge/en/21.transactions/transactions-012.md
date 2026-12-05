# Couchbase Transactions with HTTP, Queues, or Other Databases

In the **Transactions** chapter of the **SPRING_DATA_COUCHBASE** module, we can use Spring Data Repositories, `CouchbaseTemplate`, or the Java SDK Transactions API to coordinate **multiple Couchbase documents** inside a transaction. However, a real-world application rarely talks only to Couchbase: it also sends HTTP requests to payment services, publishes messages to Kafka/RabbitMQ, writes data to PostgreSQL, or receives webhooks.

The problem is that **the commit boundary does not automatically extend across these systems**. Even if a service has `@Transactional(transactionManager = "couchbaseTransactionManager")`, Couchbase cannot automatically roll back sent emails, funds captured by a payment gateway, messages accepted by a broker, or independently committed PostgreSQL records.

A reliable integration design must answer accurately:

1. **What is atomically committed by Couchbase?**
2. **What happens if the application crashes between the Couchbase commit and calling another system?**
3. **If an HTTP response or message acknowledgment is lost, is it safe to call again?**
4. **How does the system reconcile, replay, deduplicate, and compensate?**

This lesson distinguishes **local transactions**, **dual writes**, **transactional outbox**, **inbox/idempotent consumers**, **sagas**, and **eventual consistency**, placing them in the context of Spring Data Couchbase with bucket/scope/collection, `@Version`/CAS, SQL++, TTL, and the reactive API. The goal is not promising "exactly once" via an annotation, but explicitly defining each guarantee and building failure-recovery workflows.

## 1. Learning Objectives

After this lesson, you will be able to:

- Point out the **real ACID scope** of a Couchbase transaction compared to HTTP, message brokers, and other datastores.
- Explain why a **dual write** (writing Couchbase then publishing/calling an API) is not atomic and which failure windows exist.
- Model a **transactional outbox**: business document and pending event written in **the same Couchbase transaction**.
- Design an **outbox relay** with claim/lease, retries, dead-lettering, recovery, and CAS-based concurrency protection.
- Design **idempotent consumers** and **inboxes** when a broker redelivers the same event, especially when the consumer writes to Couchbase or PostgreSQL.
- Distinguish **at-least-once delivery**, **at-most-once handling**, **effectively-once business effects**, and the limits of "exactly once."
- Use **sagas** with explicit states, timeouts, compensation steps, and reconciliation for non-rollbackable HTTP workflows.
- Design `requestId`, `orderId`, `eventId`, and payment idempotency keys that remain **stable across retries**.
- Handle **ambiguous commits**, HTTP timeouts, and lost broker acknowledgments without creating duplicate payments or orders.
- Distinguish `@Transactional`, SDK `ctx`, `CouchbaseTransactionalOperator`, and local transactions of other databases/brokers.
- Build an integration test matrix injecting crashes/faults at boundary points and verifying business invariants.

## 2. Running Scenario: Creating an Order, Capturing Payment, and Posting a Ledger

An e-commerce application needs to perform:

1. Create an order in Couchbase.
2. Call a **Payment API** over HTTP to capture funds.
3. Emit `OrderPaid` to downstream systems via a message queue.
4. Post accounting entries into the PostgreSQL Ledger Service.

Assume Couchbase data resides at:

```text
Bucket: appdata
Scope: commerce

Collections:
  orders       # Order state
  outbox       # Pending events to publish
  inbox        # Processed events in consuming services
  requests     # Markers/idempotency if not keying by orderId
```

Example command:

```json
{
  "checkoutId": "CK1001",
  "tenantId": "tenant-a",
  "customerId": "C301",
  "amountMinor": 129900,
  "currency": "VND"
}
```

Business rules:

- One `checkoutId` represents **one order intent**, not one HTTP request attempt.
- `amountMinor` is money in minor units defined by the app; **never use `double` for money**.
- Publish `PAID` only with evidence from the payment provider confirming payment per contract.
- The `OrderPaid` event must never appear as an effective event unless Couchbase records the matching `PAID` state.
- If HTTP, broker, or consumer retries, **never create another order, charge, or ledger entry** for the same business intent.
- Never treat "returning HTTP 202" as synonymous with "payment succeeded."

**Diagram:**

```mermaid
flowchart LR
    C["HTTP Client"] --> A["Order Application Service"]
    A --> DB[("Couchbase: orders / outbox")]
    DB --> R["Outbox Relay"]
    R --> MQ["Message Broker"]
    MQ --> L["Ledger Consumer"]
    L --> PG[("PostgreSQL Ledger")]
    A -.-> P["Payment Provider HTTP"]
    P -.-> W["Payment Webhook / Query"]
    W --> A
```

Every network edge between components is a place where timeouts, crashes, duplicates, or reordering occur. **No single Couchbase transaction manager automatically coordinates all those edges.**

## 3. Transaction Boundaries: What Actually Commits Together?

| Operation | Can Sit Inside One Couchbase Transaction? | Condition |
| --- | --- | --- |
| Read/replace `orders/CK1001` | **Yes** | Operation supported by SDK/Spring Data transaction integration |
| Insert outbox event `PaymentRequested` | **Yes** | Same transaction context, right collection |
| Insert inbox marker in same cluster | **Yes** | Same context, insert-only |
| Write another collection in Couchbase | **Possible** | Verify SDK/server support and keyspace permissions |
| Call Payment HTTP `POST /charges` | **No** | Provider has its own transaction |
| Publish Kafka/RabbitMQ message | **No** | Broker has its own commit/ack |
| Write a row in PostgreSQL | **No** | PostgreSQL has its own local transaction |
| Send email/SMS | **No** | Does not roll back with Couchbase |
| Write Redis cache | **No** | Independent operation unless managed by another workflow |
| Call external search API | **No** | Effects and visibility live outside Couchbase |

**Being in the same Java method does not mean sharing a transaction.** **Being in the same `run(ctx -> ...)` lambda is not enough either** if calling regular SDK operations outside `ctx` or invoking HTTP services inside the lambda.

### 3.1. A Local Transaction Is Still Highly Valuable

For instance, inside one Couchbase transaction you can:

```text
INSERT order::tenant-a::CK1001 (status=PENDING_PAYMENT)
INSERT outbox::tenant-a::PaymentRequested::CK1001
COMMIT
```

After commit, both **the order** and **the intent to trigger payment** are durably persisted. If the app crashes right afterward, the relay can resume processing the outbox. This is a valuable guarantee **inside Couchbase** even before the Payment Provider can be committed.

### 3.2. Clarifying the Term "Distributed Transaction"

Couchbase distributed transactions coordinate multiple Couchbase documents within supported scope. That **does not mean** Couchbase implements **XA/two-phase commit** across PostgreSQL, Kafka, HTTP providers, and Couchbase.

When a workflow coordinates systems that do not share a single commit protocol, design using **state machines, idempotency, retries, and compensation**.

## 4. Why Dual Writes Always Have Failure Windows

A deceptively simple snippet:

```java
orderRepository.save(order);
kafkaTemplate.send("orders", event);
```

When these two operations are **independent**:

- Couchbase succeeds, process crashes before publish → **lost event**.
- Publish succeeds, yet Couchbase fails to commit order state → **phantom event with no corresponding truth**.
- Broker receives event yet ack drops → app re-publishes → **duplicate event**.
- Both Couchbase and broker succeed yet HTTP response drops → client resends → **duplicate command**.

Swapping the order does not fix it:

```java
kafkaTemplate.send("orders", event);
orderRepository.save(order);
```

It merely swaps the failure window: consumers can see the event before the order is written, and the order write can fail after the event already went out.

### 4.1. Failure Matrix for Two Systems

| Failure Point | Couchbase | Broker | Consequence Without Recovery |
| --- | --- | --- | --- |
| Before both operations | Not written | Not published | Safe to retry command |
| After Couchbase, before publish | Written | Not published | **Lost event** |
| After publish, before Couchbase | Not written | Published | **Phantom event** |
| After publish, before broker ack | May be written | Broker may have received | **Risk of duplicate publish** |
| After both, before HTTP response | Written | Received | **Client may resend** |

**You cannot prove cross-system atomicity by calling them sequentially and catching exceptions.**

### 4.2. `@Transactional` Does Not Solve Dual Writes

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void createOrder() {
    repository.save(order);
    kafkaTemplate.send("orders", event);
}
```

When executed, this **does not turn Kafka into a resource of the Couchbase transaction**. If Couchbase aborts after Kafka accepted the message, the broker does not automatically roll back.

Similarly, JPA's `@Transactional` manages only the transaction scope supported by the JPA manager; it does not combine Couchbase + PostgreSQL.

## 5. A Better Model: Transactional Outbox

A **transactional outbox** writes **business state and event intent** in the same local transaction. A separate process publishes events after observing committed outbox records.

```mermaid
flowchart TD
    A["CreateOrder CK1001"] --> B["Couchbase transaction"]
    B --> C["INSERT order PENDING_PAYMENT"]
    B --> D["INSERT outbox PaymentRequested"]
    C --> E["Atomic Couchbase commit"]
    D --> E
    E --> F["Outbox relay polling / stream"]
    F --> G["Publish to broker"]
    G --> H["Consumer with eventId dedupe"]
```

Key distinctions:

- **Business order + outbox intent:** atomic inside Couchbase.
- **Outbox → broker:** typically **at-least-once** when the relay retries; not atomic with Couchbase.
- **Broker → consumer:** may redeliver, so the consumer must be **idempotent**.
- **Consumer → PostgreSQL:** needs a transaction **in PostgreSQL** for ledger entries and processed markers.

An outbox does not make Kafka/Payment/PostgreSQL part of the Couchbase transaction. It turns **the risk of losing event-publishing intent** into a durable record that can be retried.

## 6. Document Keys and Minimal Data

Use deterministic keys scoped by tenant and command:

```text
orders:
  order::tenant-a::CK1001

outbox:
  outbox::tenant-a::PaymentRequested::CK1001

inbox:
  inbox::tenant-a::PaymentResult::PAY9001
```

Order document:

```json
{
  "orderId": "CK1001",
  "tenantId": "tenant-a",
  "customerId": "C301",
  "amountMinor": 129900,
  "currency": "VND",
  "status": "PENDING_PAYMENT",
  "paymentId": null,
  "versionOfEvent": 1
}
```

Outbox event:

```json
{
  "eventId": "PaymentRequested::tenant-a::CK1001",
  "aggregateId": "CK1001",
  "aggregateType": "Order",
  "eventType": "PaymentRequested",
  "tenantId": "tenant-a",
  "amountMinor": 129900,
  "currency": "VND",
  "deliveryStatus": "PENDING",
  "attemptCount": 0
}
```

**Key identifiers:**

- `orderId`/`checkoutId` stable per business request.
- `eventId` stable per **logical event**; never issue a new UUID each time the relay re-publishes.
- `payment idempotency key` passed to the provider per provider contract; unchanged across retries.
- `tenantId` must come from authenticated/authorized context, never trusting spoofed client strings.
- Couchbase key uniqueness is scoped to **the collection**, not cluster-wide.
- Same `checkoutId` with a different payload must be **rejected**, never silently returning the old payload's outcome.

### 6.1. Why Not Use Random UUIDs Inside Transaction Retries?

A transaction callback can be retried by the SDK. Generating a fresh `eventId` inside the callback lets a later attempt change message identity. Issue stable command-derived IDs **before starting the transaction** or derive them deterministically from the command.

## 7. Java SDK Example: Committing Order and Outbox Together

When using the SDK directly, every protected mutation must go through transaction context `ctx`.

```java
package com.example.commerce;

import java.util.Objects;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class CreateOrderTransaction {

    private final Cluster cluster;
    private final Collection orders;
    private final Collection outbox;

    public CreateOrderTransaction(
            Cluster cluster,
            Collection orders,
            Collection outbox) {
        this.cluster = cluster;
        this.orders = orders;
        this.outbox = outbox;
    }

    public void create(
            String authorizedTenant,
            String checkoutId,
            String customerId,
            long amountMinor,
            String currency) {

        if (authorizedTenant == null
                || authorizedTenant.isBlank()
                || checkoutId == null
                || checkoutId.isBlank()
                || customerId == null
                || amountMinor <= 0
                || !Objects.equals(currency, "VND")) {
            throw new IllegalArgumentException(
                    "Invalid checkout information");
        }

        String orderKey = "order::"
                + authorizedTenant + "::" + checkoutId;
        String eventKey = "outbox::"
                + authorizedTenant
                + "::PaymentRequested::" + checkoutId;

        JsonObject order = JsonObject.create()
                .put("orderId", checkoutId)
                .put("tenantId", authorizedTenant)
                .put("customerId", customerId)
                .put("amountMinor", amountMinor)
                .put("currency", currency)
                .put("status", "PENDING_PAYMENT");

        JsonObject event = JsonObject.create()
                .put("eventId", "PaymentRequested::"
                        + authorizedTenant + "::" + checkoutId)
                .put("aggregateId", checkoutId)
                .put("eventType", "PaymentRequested")
                .put("tenantId", authorizedTenant)
                .put("amountMinor", amountMinor)
                .put("currency", currency)
                .put("deliveryStatus", "PENDING");

        cluster.transactions().run(ctx -> {
            ctx.insert(orders, orderKey, order);
            ctx.insert(outbox, eventKey, event);
        });
    }
}
```

This is **the creation core**, not the complete idempotent API. If the prior call committed yet its response dropped, insert-only will hit an existing key; the application layer must **look up the order/compare payload and return the prior outcome**, rather than generating a new ID or looping forever.

### 7.1. Why Use Insert-Only?

`ctx.insert` rejects keys already present in the collection. Two requests with the same `checkoutId` must never independently overwrite an order. `upsert` can overwrite processed state and is unsuitable for protecting single-command uniqueness.

### 7.2. Target the Right Collection

```java
var scope = cluster.bucket("appdata").scope("commerce");

Collection orders = scope.collection("orders");
Collection outbox = scope.collection("outbox");
```

SDK `Collection` does not read `@Collection` from Spring Data entities. If the repository uses `commerce.orders` while the SDK opens `defaultCollection()`, they write two different documents even with identical key strings.

### 7.3. Never Call the Payment API Inside the Callback

```java
cluster.transactions().run(ctx -> {
    ctx.insert(orders, orderKey, order);
    paymentClient.charge(...); // Wrong boundary.
    ctx.insert(outbox, eventKey, event);
});
```

Callbacks can re-run; the provider does not roll back when Couchbase aborts. Furthermore, HTTP calls stretch transactions, increasing conflicts and timeouts.

## 8. Using Spring Data Couchbase Repository/Template Instead of SDK

In Spring Data, the entity can be mapped:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String checkoutId;
    private long amountMinor;
    private String currency;
    private String status;

    @Version
    private Long version;

    public OrderDocument() {}
    // Constructors, getters, setters per application conventions.
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

Service defining the boundary:

```java
@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void acceptOrder(CreateOrderCommand command) {
        orders.save(buildOrder(command));
        outbox.save(buildOutboxEvent(command));
    }
}
```

**This is a structural example**; `OutboxRepository`, `CreateOrderCommand`, and helpers are omitted. Claim that both `save` calls commit together only when:

1. Your Spring Data Couchbase version supports those repository operations inside transactions.
2. `couchbaseTransactionManager` is the right manager; order/outbox repositories share the same transaction infrastructure.
3. The public method is invoked **through the Spring proxy**, not via `this.acceptOrder(...)` on the same target.
4. Entity mapping, `@Version`, bucket/scope/collection, and RBAC/ATR are valid.
5. **Insert-only** semantics for order/outbox are properly enforced. `save` does not substitute for insert-only when uniqueness is required.
6. An integration test intentionally failing after the first mutation confirms no partial commit.

**Do not choose Repository or Template thinking they automatically create distributed transactions**; they are data access layers, while transaction support depends on API/context/version.

## 9. Distinguishing Atomicity from Event Publishing

A transaction writing an order and an outbox record can result in:

- **Commit:** both order and outbox record exist.
- **Abort:** neither change is committed.
- **Ambiguous commit:** app does not yet know outcome; reconcile by `checkoutId`.
- **Outbox still `PENDING`:** event not yet published or acknowledged—**does not mean the order failed to commit**.

If the relay goes down, the order remains safely in Couchbase with a pending outbox record. This is a **recoverable** state, unlike dual writes that can permanently lose publishing intent.

### 9.1. Do Not Promise Immediate Event Delivery

Outbox relays have polling/streaming latency and may back off on broker errors. Consumers may observe an order **after** the API returned accepted. That is **eventual consistency** across services.

If an API requirement demands synchronization up to final state, explicitly specify **latency, timeouts, and the `UNKNOWN` path**, rather than ignoring network limits just to return 200.

## 10. Outbox Relay: From `PENDING` to Broker

A relay typically performs:

```text
1. Query a batch of due PENDING outbox records.
2. Claim events with CAS/lease so multiple workers minimize contention.
3. Publish events with stable eventId.
4. Await appropriate broker acknowledgment.
5. Mark events DELIVERED (or ACKNOWLEDGED).
6. On failure: retry with backoff / DLQ / alert.
```

The outbox relay **does not run inside the order-creation transaction**. It can run in a separate process/worker and restart at any time.

### 10.1. Querying Batches with SQL++

Example keyspace `appdata.commerce.outbox`:

```sql
SELECT META(e).id AS documentKey,
       e.eventId,
       e.eventType,
       e.deliveryStatus,
       e.nextAttemptAt
FROM `appdata`.`commerce`.`outbox` AS e
WHERE e.deliveryStatus = "PENDING"
ORDER BY e.nextAttemptAt
LIMIT 100;
```

Index:

```sql
CREATE INDEX ix_outbox_status_due
ON `appdata`.`commerce`.`outbox` (
    deliveryStatus,
    nextAttemptAt
);
```

Ensure `nextAttemptAt` is initialized and updated per policy; if using missing/null values, align predicates/indexes with actual data behavior.

**A query returning `PENDING` rows does not mean exclusive claim.** Two workers can fetch the same record, especially with asynchronously updated indexes. Key-level contention control is needed at claim time.

### 10.2. CAS Claims, Leases, and Fencing

A relay can read a document and transition `PENDING` to `LEASED` via a **CAS**-protected replace:

```text
Outbox event:
  deliveryStatus: LEASED
  claimOwner: worker-7
  leaseUntil: 2030-01-01T00:05:00Z
  claimToken: 42
  attemptCount: 3
```

- CAS detects concurrent edits on **the outbox document itself**.
- Lease expiration allows another worker to take over when an old worker dies.
- `claimToken`/fencing token is a **business field** reducing the chance a stalled worker overwrites newer state; verify token/CAS when marking delivered.
- Claims do not guarantee an event will **publish only once**, because a worker can crash after publishing yet before marking.
- Monitor clocks/lease durations and backpressure; never assume worker clocks are perfectly synced or that a stalled worker stops the instant its lease expires.

### 10.3. Never Write "Atomic-Sounding" Code Without CAS

```java
if ("PENDING".equals(event.getString("deliveryStatus"))) {
    broker.publish(event);
    outbox.upsert(eventKey, delivered); // Races with another worker.
}
```

This pattern is unsafe: two workers both read `PENDING` and both publish. Use conditional mutations/CAS or verified claim logic; then keep **consumer dedupe** to handle crashes/lost acks.

## 11. The Window Between Publish and Marking `DELIVERED`

```mermaid
sequenceDiagram
    participant R as Outbox Relay
    participant B as Broker
    participant DB as Couchbase
    R->>DB: Claim event E1001
    DB-->>R: Lease succeeded
    R->>B: Publish E1001
    B-->>R: Broker received event
    Note over R: Process crashes before marking DELIVERED
    R->>DB: New worker sees expired lease
    R->>B: Re-publish E1001
    Note over B: Duplicate delivery can occur
```

When the relay publishes and crashes before updating Couchbase status, the event may be sent again. This is inherent to **at-least-once relays** in common architectures.

**You cannot fix this merely by "wrapping publish in a Couchbase transaction."** The broker does not join the Couchbase commit, leaving an asynchronous gap.

### 11.1. Lost Broker Acknowledgments

Even without a relay crash:

- The broker accepted the message.
- Network drops the ack packet.
- The relay assumes publish failed and resends.

A stable `eventId` and idempotent consumers are essential.

### 11.2. Why Must "Exactly Once" Always State Its Scope?

Some brokers support transactions/exactly-once processing **within supported broker/stream boundaries**. That does not turn external Couchbase or PostgreSQL writes into **a shared atomic commit**.

Whenever architecture docs use "exactly once," state explicitly: exactly once **where**, keyed by **what**, under **which failure windows**, and proven by **which tests**.

## 12. Idempotent Consumers: An Event Can Arrive Multiple Times

Suppose Ledger Consumer receives:

```json
{
  "eventId": "OrderPaid::tenant-a::CK1001",
  "eventType": "OrderPaid",
  "tenantId": "tenant-a",
  "orderId": "CK1001",
  "paymentId": "PAY9001",
  "amountMinor": 129900,
  "currency": "VND"
}
```

The broker may redeliver the same event due to consumer restarts, uncommitted offsets, broker redelivery, or lost acks.

**Never** write:

```java
void onMessage(OrderPaid event) {
    ledger.insertDebitAndCredit(event);
    ack();
}
```

if `ledger.insertDebitAndCredit` lacks duplicate protection. Redelivery will post a second accounting entry.

### 12.1. Idempotent Consumer Contract

A consumer should:

1. Validate schema/version, message source, tenant/authorization, and minimal fields.
2. Use a **stable `eventId`** as the inbox/deduplication key.
3. Inside **the target datastore's local transaction**, write both the inbox marker and business mutations so they commit together.
4. If `eventId` was already processed, compare content/payload hash and **do not apply business mutations again**.
5. Acknowledge/ack the message **only after the local transaction outcome succeeds or the duplicate is safely handled**.
6. If the outcome is uncertain, query the local inbox/state; never ack blindly or repeat mutations unchecked.

**The inbox must sit inside the same atomic boundary as the consumer's business mutations** if the goal is effectively-once business effect in that datastore.

## 13. Inbox + Business Mutations Inside Couchbase

Suppose Payment Result Consumer updates `orders` in Couchbase. It receives `PaymentCaptured` and needs to:

- Transition `orders/CK1001` from `PENDING_PAYMENT` to `PAID`.
- Insert an inbox marker confirming event `PAY9001` was processed.
- Insert outbox event `OrderPaid` for Ledger Service.

One SDK transaction can do all three:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public void applyPaymentCaptured(
        Cluster cluster,
        Collection orders,
        Collection inbox,
        Collection outbox,
        String tenantId,
        String orderId,
        String paymentId,
        long amountMinor) {

    String orderKey = "order::"
            + tenantId + "::" + orderId;

    String inboxKey = "inbox::"
            + tenantId + "::PaymentCaptured::" + paymentId;

    String paidEventKey = "outbox::"
            + tenantId + "::OrderPaid::" + orderId;

    cluster.transactions().run(ctx -> {
        TransactionGetResult current =
                ctx.get(orders, orderKey);
        JsonObject body = current.contentAsObject();

        if (!tenantId.equals(body.getString("tenantId"))
                || !body.getLong("amountMinor")
                        .equals(amountMinor)) {
            throw new IllegalStateException(
                    "Wrong tenant or amount");
        }

        if (!"PENDING_PAYMENT".equals(
                body.getString("status"))) {
            throw new IllegalStateException(
                    "Order status does not allow updating");
        }

        JsonObject inboxMarker = JsonObject.create()
                .put("eventId", "PaymentCaptured::"
                        + tenantId + "::" + paymentId)
                .put("orderId", orderId)
                .put("status", "APPLIED");

        JsonObject paidEvent = JsonObject.create()
                .put("eventId", "OrderPaid::"
                        + tenantId + "::" + orderId)
                .put("eventType", "OrderPaid")
                .put("orderId", orderId)
                .put("paymentId", paymentId)
                .put("tenantId", tenantId)
                .put("amountMinor", amountMinor)
                .put("deliveryStatus", "PENDING");

        ctx.insert(inbox, inboxKey, inboxMarker);
        ctx.replace(current,
                body.put("status", "PAID")
                    .put("paymentId", paymentId));
        ctx.insert(outbox, paidEventKey, paidEvent);
    });
}
```

**This pattern only describes applying a new event.** Upon duplicate delivery, insert-only inbox fails; the handler must **reconcile inbox/order, compare payloads, and report processed** if it is the same valid event. Never swallow exceptions inside the callback and emit a fake ACK.

### 13.1. Do Not Update an Already-`PAID` Order with an Old Event

If `PaymentCaptured` arrives after the order is already `REFUNDED` or handled by another workflow, seeing an absent `eventId` **is not sufficient** to flip state back to `PAID`. Check the **state machine**, `paymentId`, amount, and business ordering.

### 13.2. Is an Unexpected State an Error or a Duplicate?

- `PAID` with the same `paymentId`: likely a valid duplicate; verify marker/payload.
- `PAID` with a different `paymentId`: **serious conflict**; requires investigation.
- `CANCELLED` while provider reports captured: may require **refund/compensation**; never silently ignore.
- Missing order: event may belong to another tenant or arrived before local entity creation; classify as **retryable dependency** with a budget rather than fabricating an order.

## 14. Inbox in PostgreSQL: A Separate Local Transaction

Ledger Service stores entries in PostgreSQL and **cannot join Order Service's Couchbase transaction**. It uses a PostgreSQL transaction to atomically:

1. Record `eventId` as processed.
2. Insert the corresponding ledger entries.
3. Commit the local transaction.

Pseudocode:

```sql
BEGIN;

INSERT INTO processed_events(event_id, payload_hash)
VALUES (:event_id, :payload_hash)
ON CONFLICT (event_id) DO NOTHING;

-- Only if INSERT actually created a new row:
INSERT INTO ledger_entries(
    entry_id, order_id, account_id,
    amount_minor, currency, direction
)
VALUES (...);

-- If event_id already existed, compare payload_hash and
-- skip already-applied ledger entries.
COMMIT;
```

**Important:** Never insert ledger entries if `INSERT processed_events` did not insert a new row. On duplicates, compare `payload_hash`/message source; if the same `eventId` carries different content, raise a conflict.

The snippet uses simplified SQL to illustrate the **PostgreSQL atomic boundary**. In real implementations, use `RETURNING`, appropriate transaction isolation/unique constraints, and concurrency handling per your PostgreSQL version.

### 14.1. When to ACK the Broker?

ACK only after:

- The PostgreSQL transaction committed and outcome is confirmed; or
- A duplicate `eventId` was verified and requires no re-posting.

If PostgreSQL commits and the process crashes before ACK, the broker may redeliver. The inbox/unique constraint lets the consumer re-receive without double-posting the ledger.

### 14.2. Never Hold a Couchbase Transaction Open Waiting for PostgreSQL

A long Couchbase transaction does not put PostgreSQL into the same atomic unit. It only prolongs read/write set locks, increases conflicts and timeouts, and risks callback retries while external resources already committed.

## 15. HTTP Payment Provider: Non-Rollbackable Boundaries

With HTTP:

```java
paymentClient.capture(
        orderId, amountMinor, idempotencyKey);
```

The provider may:

- Accept and succeed, returning `200`/`201`.
- Return a deterministic business error, e.g., payment declined.
- Return `500` after performing partial work, depending on API contract.
- Succeed while response drops, causing the client to time out.
- Return `202 Accepted` for asynchronous processing.
- Deliver a webhook successfully, lose it, or send it twice.

**An HTTP status alone is not a cross-system rollback mechanism.** The API may support idempotency keys, payment intent IDs, and status-query endpoints; follow the exact provider documentation.

### 15.1. Idempotency Keys for Payments

A payment intent should have a stable **payment operation ID**, e.g.:

```text
paymentKey = payment::tenant-a::CK1001::capture-v1
```

If an HTTP request times out, retry with **the same key** only when the provider guarantees safe semantics within the retention window. Never generate a fresh key, as that can create a second charge.

### 15.2. `UNKNOWN` Is a Valid State

If you do not know whether a charge processed, transition the workflow to `PAYMENT_UNKNOWN` or `NEEDS_RECONCILIATION` and query the provider by payment intent/key. Never mark the order `FAILED` or blind-call charge again.

### 15.3. Never Perform HTTP Calls Inside a Couchbase Transaction Callback

SDK callbacks may retry; the provider does not roll back if Couchbase aborts. Putting HTTP calls inside callbacks also holds transaction resources longer and increases conflicts.

## 16. Sagas: Workflows Spanning Multiple Local Commits

When Couchbase, a payment provider, a broker, and PostgreSQL cannot share a single global transaction, use a **saga**: a stateful sequence of business steps where each step has a **local transaction** and a **compensation** mechanism if a later step fails.

Example:

```mermaid
flowchart TD
    A["Order PENDING_PAYMENT in Couchbase"] --> B["Send PaymentRequested from outbox"]
    B --> C{"Payment provider outcome"}
    C -->|"Captured"| D["PaymentCaptured event"]
    D --> E["Order -> PAID + OrderPaid outbox"]
    E --> F["Ledger consumer writes PostgreSQL"]
    C -->|"Declined"| G["Order -> PAYMENT_FAILED"]
    C -->|"UNKNOWN"| H["Reconcile payment status"]
    H --> C
    F -->|"Ledger unavailable"| I["Retry/DLQ, do not re-charge"]
```

Depending on business rules, steps may include reserving stock, authorizing payment, capturing payment, issuing an invoice, and shipping. Each step is a local transaction or external operation with its own outcome.

### 16.1. Compensation Is Not ACID Rollback

If a charge succeeded and a later step fails, a **refund** may be required. A refund:

- Is a **brand-new operation**, not an erasure of the original charge history.
- Can fail or return `UNKNOWN`.
- Needs its own idempotency key and reconciliation.
- May not instantly restore the user to their exact prior state.

Therefore, never call a saga a "cross-system ACID transaction." It provides a **controlled completion/compensation workflow**.

### 16.2. Orchestration vs. Choreography

| Saga Style | Coordination | Pros | Risks |
| --- | --- | --- | --- |
| **Orchestration** | A central coordinator persists state and sends commands | Easy to observe state machine/timeouts | Coordinator is critical and needs HA/idempotency |
| **Choreography** | Services react to events | Less direct coupling to a coordinator | Complex flows with many steps; hard to trace cyclic events |
| **Hybrid** | Coordinator for critical steps, events for notifications/ancillary steps | Balances responsibilities | Must clearly assign state ownership |

Do not pick based solely on coding style; choose by step count, reversibility, audit needs, and operability.

## 17. Designing an Order State Machine

Example:

```text
RECEIVED
  -> PENDING_PAYMENT
      -> PAYMENT_UNKNOWN
          -> PENDING_PAYMENT (only if reconciliation allows)
          -> PAID
          -> PAYMENT_FAILED
      -> PAID
      -> PAYMENT_FAILED
  -> CANCEL_PENDING
      -> CANCELLED
      -> REFUND_PENDING
          -> REFUNDED
          -> REFUND_UNKNOWN
```

Not every app needs these exact states. What matters is that **every state transition has a guard and evidence**.

| From State | Valid Event | To State | Condition |
| --- | --- | --- | --- |
| `PENDING_PAYMENT` | Payment captured | `PAID` | `paymentId`/amount/currency match |
| `PENDING_PAYMENT` | Payment confirmed declined | `PAYMENT_FAILED` | Provider evidence exists |
| `PENDING_PAYMENT` | Provider timeout | `PAYMENT_UNKNOWN` | No final outcome yet |
| `PAYMENT_UNKNOWN` | Reconcile captured | `PAID` | Provider reconciliation |
| `PAID` | Refund authorized | `REFUND_PENDING` | Refund policy permits |
| `REFUND_PENDING` | Refund confirmed | `REFUNDED` | `refundId`/amount match |
| Any | Stale/invalid event | Unchanged + classify | Never flip state arbitrarily |

### 17.1. CAS and State Guards

In Spring Data Couchbase, `@Version Long` carries CAS metadata to detect stale entities on update. Yet **CAS is only a single-document write condition**, whereas deciding "only `PENDING_PAYMENT` may transition to `PAID`" must be checked **inside the transaction attempt** and re-evaluated on retry.

If two competing workflows edit the same order, handle conflicts by re-reading and validating the state machine, **never blind-retry overwrites**.

### 17.2. Do You Need Event Versions or Sequences?

Events can include `aggregateVersion`/`sequence` so consumers detect **stale, duplicate, or out-of-order** events. Never assume an entire broker guarantees global ordering; ordering usually depends on partitions/keys and configuration. If business rules require per-`orderId` ordering, use appropriate routing keys **and** consumer-side state/version guards.

## 18. Outbox + Saga: Aligning Steps at the Right Boundaries

A workflow can be organized as:

```text
Request Create Order
    |
    v
Couchbase local transaction:
    INSERT order PENDING_PAYMENT
    INSERT outbox PaymentRequested
    |
    v
Outbox relay -> Broker/Worker
    |
    v
Payment HTTP (idempotency key)
    |
    +-- captured --> PaymentResult event
    |                 |
    |                 v
    |          Couchbase local transaction:
    |              INSERT inbox PaymentResult
    |              UPDATE order PAID
    |              INSERT outbox OrderPaid
    |                 |
    |                 v
    |          Outbox relay -> Ledger Consumer
    |                 |
    |                 v
    |          PostgreSQL local transaction:
    |              INSERT processed_events
    |              INSERT ledger entries
    |
    +-- unknown --> Reconciliation worker
    |
    +-- declined -> Order PAYMENT_FAILED
```

Every arrow between systems can be retried, duplicated, or delayed. **Assign stable IDs and govern outcomes at each step**, rather than assuming "one whole request runs once."

## 19. Transaction Callback Retries and External Side Effects

The Couchbase Java SDK can retry attempts:

```java
cluster.transactions().run(ctx -> {
    // ctx.get/ctx.insert/ctx.replace operations...
});
```

Inside each attempt, only:

- Re-read protected documents via `ctx`.
- Compute purely from command inputs and freshly read data.
- Validate tenant, amount, state, and business invariants.
- Stage mutations using transaction-aware operations.
- Create events/markers with **stable IDs**.

Avoid:

```java
cluster.transactions().run(ctx -> {
    ctx.replace(...);
    paymentClient.capture(...); // May charge twice.
    kafkaTemplate.send(...);     // May publish twice.
    jdbcTemplate.update(...);    // Does not roll back with Couchbase.
});
```

**Never create external side effects inside a callback that the SDK may re-execute.** Callback completion is not a post-commit hook.

### 19.1. Do Not Mix SDK `collection.upsert` Inside the Callback

`ctx.insert`/`ctx.replace`/`ctx.remove` are transaction-aware APIs. Ordinary `collection.upsert`, even inside the lambda, **does not automatically join the transaction**. The same applies to ordinary `cluster.query` vs. transactional `ctx.query` in supporting versions.

## 20. Reactive Integration Does Not Stretch Transactions Across the Network

With WebFlux/Reactive Spring Data, a service can use `CouchbaseTransactionalOperator` to wrap supported Couchbase Publishers:

```java
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import reactor.core.publisher.Mono;

public Mono<OrderDocument> acceptOrder(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        OrderDocument order) {

    return operator.execute(status ->
            template.insertById(OrderDocument.class)
                    .one(order))
            .single();
}
```

**This is a scope example**, not a claim that an outbox event was written; for atomic order + outbox, **add the outbox insert inside the same callback** and confirm both operations support transactions in your application version.

### 20.1. `Mono.when` Does Not Create a Distributed Transaction

```java
Mono<Void> workflow = Mono.when(
        reactiveOrderRepository.save(order).then(),
        httpPaymentClient.capture(payment).then(),
        reactiveKafkaSender.send(event).then());
```

This only coordinates three Publishers. It **creates no atomic commit** across Couchbase, the Payment API, and the broker. One branch can succeed while another fails.

### 20.2. Never Manually `subscribe()` Inside the Transaction Operator

If you manually subscribe to another mutation Publisher inside `operator.execute(...)`, that branch can run **outside the lifecycle/context** managed by the operator. Chain supported Couchbase mutations into **one Publisher**, while keeping HTTP/broker side effects **outside the scope** via an outbox.

### 20.3. Reactor Timeouts/Cancellations

`timeout(Duration.ofSeconds(3))` can cancel upstream on expiration. **Never assume cancellation means confirmed rollback**; the transaction may be committing or already committed while the caller missed the final signal. Use a stable `orderId`/`checkoutId` and a status API to reconcile.

### 20.4. Do Not Apply `retryWhen` Recklessly

Reactive `retryWhen` can resubscribe the whole workflow. If a prior attempt committed yet the response dropped, resubscribing can create a second command without idempotency. Retry only eligible errors and protect with stable IDs and insert-only markers.

## 21. One Event Processed Across Two Datastores: Who Owns the Truth?

When Couchbase Order Service and PostgreSQL Ledger Service store different data, define the **source of truth**:

| Question | Example Clear Decision |
| --- | --- |
| Who decides whether an order is paid? | Payment Provider outcome + Order Service state machine |
| Who decides whether a ledger entry exists? | Ledger Service in PostgreSQL |
| What are events for? | Communicating confirmed facts, not replacing the publisher's DB transaction |
| When ledger lags, what is the order state? | `PAID` yet `LEDGER_PENDING`/separate operational status |
| If ledger stays down for a long time? | Retry/DLQ/escalation; never re-charge |
| If consumer receives an old event? | Inbox/sequence/state guard |
| If two sources disagree? | Reconciliation, audit trail, and resolution runbook |

**Eventual consistency must be intentional.** Never let the UI assume "every service is synchronized" the moment a single local transaction finishes.

### 21.1. Read Models and CQRS

An event-driven read model can lag behind the write model. A user who just placed an order may need to see `PENDING_PAYMENT` immediately in Order Service while Ledger Service reports have not yet updated. When displaying state across sources, clearly distinguish **authoritative state** from **synchronized state** rather than conflating them.

## 22. Events Are Not Commands

**Command:** requests the system to perform an action; may be rejected.

```json
{
  "commandId": "PaymentRequested::tenant-a::CK1001",
  "type": "CapturePayment",
  "orderId": "CK1001",
  "amountMinor": 129900
}
```

**Event:** announces something that already happened and was confirmed by the emitting system:

```json
{
  "eventId": "OrderPaid::tenant-a::CK1001",
  "type": "OrderPaid",
  "orderId": "CK1001",
  "paymentId": "PAY9001"
}
```

If an order is only at `PENDING_PAYMENT`, never emit an event named `OrderPaid` as if the provider already captured funds.

### 22.1. Correlation and Causation Relationships

To trace a saga:

- `correlationId`: one checkout/saga spanning services.
- `causationId`: which command/event triggered the current message.
- `eventId`: identifier of one logical event.
- `attemptId`: one delivery/processing attempt, **distinct from `eventId`**.
- `paymentId`: provider identifier, used for reconciliation.

Never issue a new `eventId` when merely re-publishing the same event.

## 23. Event Ordering Glitches and Stale Records

Suppose a consumer receives:

```text
E1: OrderPaid    (version 3)
E2: OrderRefunded (version 4)
E3: OrderPaid    (version 3)  # late redelivery
```

Processing E3 as a fresh event can revert a refunded order back to paid.

You need:

- Inbox dedupe by `eventId`.
- State transition guards (never go back to `PAID` from `REFUNDED` on a stale event).
- Aggregate version/sequence where appropriate.
- Partition/routing key by aggregate to reduce reordering, without relying on it alone.
- Policies for gaps, missing events, or poison messages.

**Idempotency only prevents re-processing the same event.** It does not by itself resolve **two distinct events arriving in an invalid business order**.

## 24. Compensation and Compensating Events Must Be Idempotent

If payment was captured yet the order cannot be fulfilled per policy, the saga may request a refund:

```text
refundId = refund::tenant-a::CK1001::v1
```

Record local state `REFUND_PENDING` and outbox `RefundRequested`; a worker calls the provider using a stable **refund idempotency key**.

Never call refund inside a Couchbase transaction callback as a "rollback hook." The provider can time out; refunds also have `UNKNOWN` outcomes requiring reconciliation.

### 24.1. Compensation Must Be Conditional

Do not auto-refund if:

- The charge never succeeded.
- The same `paymentId`/amount was already refunded.
- A dispute is actively handled by staff.
- The provider requires a manual review process.

Each compensation step has **guards and idempotency** just like an independent business command.

## 25. Errors and Outcomes: Never Lump into One Catch Block

A workflow must distinguish:

| Result Type | Meaning | Action |
| --- | --- | --- |
| Couchbase commit confirmed | Local business state + outbox committed | Emit matching result; relay runs later |
| Couchbase confirmed abort | Local mutations did not complete | Controlled retry if error is eligible |
| Couchbase ambiguous commit | Local commit unclear | Reconcile order/outbox by `checkoutId` |
| Payment declined | Provider confirmed no capture | Update `PAYMENT_FAILED` with evidence |
| Payment timeout/unknown | Provider may have captured | Query provider by ID; never charge with new key |
| Broker ack lost | Broker may have received event | Re-publish with same `eventId`; consumer dedupes |
| Consumer DB committed, ack lost | Local effect likely finished | Redelivery handled by inbox |
| Consumer poison message | Unprocessable schema/payload | DLQ, classify, and handle manually |
| Out-of-order event | Missing prior condition/version | Hold/retry or reconcile |
| Saga compensation unknown | Refund completion unclear | Reconcile `refundId`/provider |

**Never** use a single `catch (Exception) { retryEverything(); }` branch for all of these outcomes.

## 26. Failure Matrix for Multi-Step Systems

| Crash/Failure Location | Possible Remaining State | Recovery Path |
| --- | --- | --- |
| Before Couchbase order transaction | No order/outbox yet | Client retries same `checkoutId` |
| After order commit, before response | Order/outbox exist | Look up by `checkoutId`; do not create duplicate |
| After order commit, relay not yet run | Outbox `PENDING` | Relay polling/stream resumes |
| Relay published, before marking | Event may have arrived; outbox not delivered | Re-publish; consumer inbox dedupes |
| Broker ack lost | Event may have been received | Retry same `eventId` |
| Payment HTTP timeout | Payment outcome unclear | Provider reconciliation, same idempotency key |
| Duplicate webhook delivery | Same payment event arrives twice | Insert-only inbox + state guard |
| Late webhook arrival | State differs from expected | Stale/out-of-order guard, reconcile |
| Order `PAID` committed, Ledger not updated | `OrderPaid` event `PENDING`/in-flight | Outbox relay continues |
| Ledger committed, before broker ACK | PostgreSQL has entries + inbox | Redelivery is a no-op |
| Refund request timeout | Refund execution unclear | Query provider/`refundId` |
| Unparseable message | Consumer cannot apply | Quarantine/DLQ + alert |

This is why you must design to **be restartable**, rather than assuming every process stays alive from start to finish.

## 27. TTL and Retention: Risk of Forgetting Idempotency Too Soon

Suppose the outbox delivered an event, yet `processed_events` or the Couchbase inbox marker expires before the redelivery window closes:

```text
Day 1: Event E1001 processed.
Day 2: Inbox marker deleted by TTL.
Day 4: Broker replays E1001.
Day 4: Consumer may post to ledger a second time.
```

Retention must consider:

- Client/broker/provider retry durations.
- Message retention, replay, and DLQ periods.
- Saga/reconciliation windows.
- Audit/compliance policies.
- How long compensation may be triggered.
- Marker storage cost and archiving strategy.

**Document TTL is not transaction expiration.** A marker auto-expiring does not undo external effects in other systems. For events subject to long-horizon replays, **durable unique constraints or proportional retention** matter more than short TTLs.

### 27.1. Never Use TTL as a Saga Timeout

A saga timeout is **a signal to re-check workflow state**. It should never simply delete orders/markers before verifying payment or ledger outcomes.

## 28. Observability: Seeing Boundaries, Not Just One Method's Logs

Monitor:

| Metric/Tracing | Meaning |
| --- | --- |
| `orders_accepted_total` | Commands confirmed locally committed/accepted |
| `orders_payment_pending` | Orders awaiting payment outcome |
| `payment_unknown_total` | Needs provider reconciliation |
| `outbox_pending` | Backlog of unpublished events |
| `outbox_oldest_age` | Abnormally stalled events |
| `outbox_delivery_attempts_total` | Relay publish attempts |
| `outbox_delivery_failures_total` | Broker/provider errors |
| `inbox_duplicates_total` | Redeliveries deduplicated |
| `inbox_payload_conflicts_total` | Same `eventId` with differing payload |
| `ledger_postings_total` | Entries committed in PostgreSQL |
| `saga_compensations_pending` | Incomplete compensation steps |
| `couchbase_transaction_conflicts_total` | Contention/hot keys |
| `couchbase_transaction_unknown_total` | Ambiguous local commits |
| `reconciliation_age` | Duration `UNKNOWN` outcomes remain unresolved |
| `dlq_messages_total` | Events needing out-of-band handling |

### 28.1. Correlation Tracing

Propagate `checkoutId`/`correlationId` across HTTP, outbox, broker, and consumers. Never log access tokens, card data, passwords, or full documents containing sensitive data. Separate **transaction attempts** from **business committed orders**, since SDK callbacks may retry.

### 28.2. Dashboards Must Distinguish Sources of Truth

An empty queue does not prove Ledger Service processed every event. A `PAID` order does not prove the email was sent. Expose statuses and metrics per **each boundary**.

## 29. Security in Cross-Service Integrations

- **HTTP/webhook authentication:** verify provider signatures or auth mechanisms, preventing replays per policy.
- **Tenant isolation:** cross-check tenant of orders and events; never blindly trust message payloads.
- **Least privilege:** Couchbase service has access only to exact bucket/scope/collection and transaction metadata; Ledger consumer has minimal PostgreSQL privileges.
- **Secrets:** store credentials, broker auth, and payment API keys in a secret manager; never in code/logs.
- **Message validation:** schema versions, size limits, required fields, poison message handling.
- **Idempotency key scoping:** key names must bind tenant + operation to avoid cross-tenant collisions.
- **Audit:** persist payment/refund history, event deliveries, and reconciliation decisions.

Transaction atomicity does not automatically enforce authorization or cross-tenant filtering.

## 30. Test 1: Order + Outbox Commit or Abort Together

Test fixture has empty `orders`/`outbox` collections at key `CK1001`.

**Happy path:**

```java
@Test
void createOrderAlsoCreatesOutboxEvent() {
    transaction.create(
            "tenant-a", "CK1001", "C301",
            129900L, "VND");

    JsonObject order = orders.get(
            "order::tenant-a::CK1001")
            .contentAsObject();

    JsonObject event = outbox.get(
            "outbox::tenant-a::PaymentRequested::CK1001")
            .contentAsObject();

    assertEquals(
            "PENDING_PAYMENT", order.getString("status"));
    assertEquals(
            "PENDING", event.getString("deliveryStatus"));
}
```

**Forced abort:** in a test-only path, invoke `ctx.insert(orders, ...)` and intentionally throw before inserting outbox:

```java
cluster.transactions().run(ctx -> {
    ctx.insert(orders, orderKey, order);
    throw new IllegalStateException(
            "FORCED_ABORT_TEST_ONLY");
});
```

Once the SDK confirms abort, neither `orderKey` nor `outboxKey` **must appear as a successful commit**. The test must read real stored data, not just assert an exception.

**Never inject faults into production** or delete ATRs to force rollbacks.

## 31. Test 2: Crash Between Broker Publish and Marking Delivered

Test the relay repeatably:

1. Prepare outbox event `E1001=PENDING`.
2. Relay claims and publishes event to a test broker.
3. Consumer receives it and records an inbox marker.
4. Intentionally stop the relay **before marking `DELIVERED`**.
5. Restart relay; lease expires → re-publishes `E1001`.
6. Consumer receives the duplicate.
7. Query target database: **only one business effect**; inbox/`eventId` stays unchanged.

This test proves consumer deduplication; it **does not prove the broker delivers only once**.

## 32. Test 3: PostgreSQL Ledger Commits Before Broker ACK

In a test environment:

1. Consumer receives `OrderPaid(E1001)`.
2. Begin PostgreSQL transaction.
3. Insert `processed_events(E1001)` and ledger entries.
4. Commit PostgreSQL.
5. Simulate crash **before broker ACK**.
6. Broker redelivers `E1001`.
7. Consumer detects duplicate marker, compares payload, and skips posting ledger a second time.
8. Verify debits/credits balance and only one set of entries exists.

Do not assert only that the broker offset advanced; inspect **the final ledger**.

### 32.1. Why Is This Not a Couchbase Transaction?

Couchbase finished its job when order/outbox committed. Ledger Service uses **its own PostgreSQL transaction**. They are linked by `eventId`, retries, and reconciliation, not a shared XA commit.

## 33. Test 4: HTTP Response Loss After Payment Captured

Deterministic test:

```text
1. Send capture with stable paymentKey.
2. Mock/fixture provider records captured.
3. Intentionally drop the success response to the app.
4. App receives timeout -> PAYMENT_UNKNOWN.
5. Worker queries provider by paymentKey/paymentId.
6. Receives captured confirmation.
7. Writes PaymentCaptured/OrderPaid per state machine.
8. Never calls capture a second time with a new paymentKey.
```

This tests **response loss after effect**. It differs from "provider returns confirmed declined"; the two errors require distinct workflows.

When a provider supports idempotent retries with the same key, verify **retention and semantics** in provider docs; never assume all Payment APIs share identical contracts.

## 34. Test 5: Concurrent Same `checkoutId`, Same `eventId`, and Parallel Processing

Run two `CreateOrder(CK1001)` requests concurrently:

- Both may attempt inserting order/outbox.
- **Only one local create** commits under insert-only rules.
- The other request must reconcile ID and payload.
- If payloads match, return the prior outcome instead of creating a second order.
- If payloads differ, return conflict.

Also have two relay workers try claiming the same outbox event concurrently. CAS/leases curb duplicate sends; **consumer inbox remains the final safeguard** since crashes/redeliveries can still duplicate messages.

## 35. Test 6: Saga Failures and Compensation

Create test cases:

| Scenario | Expected State |
| --- | --- |
| Payment declined | Order `PAYMENT_FAILED`; do not emit `OrderPaid` |
| Payment captured, Ledger temporarily down | Order `PAID`, event queued for retry; never re-charge |
| Payment captured, order update failed | `PAYMENT_UNKNOWN`/reconcile then proceed or compensate per policy |
| Refund requested, provider timeout | `REFUND_UNKNOWN`; query `refundId` |
| Refunded event arrives before paid | Hold/reconcile; never perform illegal state jump |
| Consumer crashes after DB commit | Redelivery deduplicated by inbox |
| Outbox marker TTL too short | Test detects replay can double-write |
| Kafka broker unavailable for extended period | Backoff/DLQ/alert; do not lock Couchbase transactions |

A saga test must assert **final state and action history**, not just an HTTP response code.

## 36. Architectural Decision Table

| Need | Usually Suitable Choice | Limitation |
| --- | --- | --- |
| Update two Couchbase accounts in one commit | Couchbase multi-document transaction | Does not protect external APIs |
| Order + event publishing intent in one commit | Couchbase transactional outbox | Event delivery can still duplicate |
| Broker redelivers events | Inbox + local transaction + unique ID | Requires retention and payload-conflict handling |
| Couchbase event → PostgreSQL ledger | Outbox + broker + PG inbox/ledger transaction | Eventual consistency between the two DBs |
| HTTP payment with timeouts | Provider idempotency + query/reconciliation | Outcome can be `UNKNOWN` |
| Multi-service workflow with compensation | Saga + state machine + outbox | Compensation is not atomic rollback |
| Email after commit only, loss tolerable | Simple post-commit action | Crash after commit can lose email |
| Email/events must be retryable | Outbox + dispatcher + dedupe | Does not guarantee recipient sees strictly once |
| Transaction spanning Couchbase + JPA | Async design or specialized solution with clear contract | No automatic XA via `@Transactional` |
| Read model lags behind | Eventual consistency + status API | Cannot promise instant updates |

## 37. Pre-Production Checklist

### 37.1. Boundaries

- [ ] Listed **every system** participating in the use case and its local transaction.
- [ ] No HTTP/broker/PostgreSQL writes directly inside retryable Couchbase callbacks.
- [ ] Couchbase order and outbox written via **transaction-aware** operations.
- [ ] Forced-abort test after first mutation exists.
- [ ] Ambiguous commit/timeout policy defined **per system**.

### 37.2. Events and Retries

- [ ] `checkoutId`, `eventId`, and `paymentKey` are stable across retries.
- [ ] Insert-only markers/unique constraints enforced at mutation time.
- [ ] Duplicate IDs **compare payloads** rather than blindly returning success.
- [ ] Outbox relay has claim/lease/CAS, backoff, DLQ, and backlog monitoring.
- [ ] Consumers write inbox and business mutations in **the same local transaction**.
- [ ] Consumers dedupe events redelivered after commit yet before ACK.
- [ ] State/version guards handle late or out-of-order events.
- [ ] Marker retention outlasts replay/reconciliation windows.

### 37.3. HTTP and Sagas

- [ ] Payment provider idempotency/reconciliation contract verified.
- [ ] Never retry charges with a fresh key after timeout.
- [ ] Explicit `UNKNOWN` state exists; timeouts are not treated as confirmed failures.
- [ ] Compensation workflows exist for compensable steps.
- [ ] Manual handling/escalation exists when compensation also returns `UNKNOWN`.
- [ ] Correlation tracing and audit trails span services.

### 37.4. Operations

- [ ] System monitors outbox backlog, oldest age, duplicates, DLQ, and reconcile age.
- [ ] Worker restarts and DLQ reprocessing do not cause duplicate mutations.
- [ ] Load tests cover hot-key/conflicts, concurrency, and backpressure.
- [ ] SQL++ indexes match queries; KV used for ID lookups; RBAC/ATR permissions valid.
- [ ] Secrets, signature checks, tenant isolation, and PII logging audited.

## 38. Hands-On Exercises

Set up a test environment with Couchbase `appdata.commerce`, a test broker, and PostgreSQL Ledger Service.

**Exercise 1 — Draw Boundaries.** List commits across Couchbase, payment provider, broker, and PostgreSQL; mark every network edge that can drop acks.

**Exercise 2 — Dual Write.** Write an order `save` followed by `publish` and identify at least four failure windows.

**Exercise 3 — Outbox Atomicity.** Use SDK `ctx.insert` for order and outbox; test happy path and forced abort.

**Exercise 4 — Duplicate Commands.** Send two requests with the same `checkoutId`, compare payloads, and avoid creating a second order/outbox if already applied.

**Exercise 5 — Relay Polling.** Create a `deliveryStatus`/`nextAttemptAt` index and query batches of `PENDING` events.

**Exercise 6 — CAS Claim.** Have two relay workers try claiming the same event. Verify one worker wins the conditional mutation while the loser retries other events.

**Exercise 7 — Crash After Publish.** Publish to broker then crash before marking `DELIVERED`, restart, and verify consumer dedupe.

**Exercise 8 — Couchbase Inbox.** Consume `PaymentCaptured`, atomically insert inbox, update order, and write `OrderPaid` outbox.

**Exercise 9 — PostgreSQL Inbox.** In one PG transaction, insert processed event and ledger entries; simulate redelivery after commit before ACK.

**Exercise 10 — HTTP Timeout.** Mock provider captured yet drop response; order transitions to `PAYMENT_UNKNOWN` then reconciles.

**Exercise 11 — Saga.** Diagram `PENDING_PAYMENT`, `PAID`, `PAYMENT_FAILED`, `REFUND_PENDING`, `REFUNDED`, `UNKNOWN` and guards for every transition.

**Exercise 12 — Compensation.** Simulate captured yet unfulfillable order; issue an idempotent `RefundRequested`.

**Exercise 13 — Event Ordering.** Deliver `OrderRefunded` before `OrderPaid`, then redeliver `OrderPaid`; consumer must not revert refunded state.

**Exercise 14 — TTL.** Pick retention for inbox/`processed_events` matching broker replay and audit; show how too short a TTL risks double processing.

**Exercise 15 — Monitoring.** Build a dashboard from outbox oldest age, backlog, delivered, duplicates, saga `UNKNOWN`, and compensation pending.

**Exercise 16 — Reactive.** Compare `CouchbaseTransactionalOperator` against `Mono.when(repository.save, httpCall, brokerSend)` to show why coordinating Publishers does not create atomicity.

**Exercise 17 — Security.** Verify event tenant, DB permissions, and webhook signatures; test forged events or `checkoutId` reuse with mismatched payloads.

**Exercise 18 — Incident Drill.** Simulate broker outage for two hours then recovery; ensure the relay resumes publishing and the ledger creates no duplicate entries.

Run crash/fault-injection exercises only in a recreatable test environment. Never break transaction metadata, stop production brokers, or call real payment gateways for drills.

## 39. Self-Check Questions

1. Why does `@Transactional(transactionManager="couchbaseTransactionManager")` not roll back a completed HTTP payment?
2. What is a dual write? Does swapping the order of Couchbase write and Kafka publish fix atomicity?
3. Which data does a transactional outbox persist in the same Couchbase transaction?
4. Under what circumstances can an outbox relay publish an event twice?
5. Why do CAS/lease claims not replace consumer deduplication?
6. How does `eventId` differ from `attemptId`?
7. Why should you not generate a new `eventId` when re-publishing?
8. How can a system achieve duplicate-free business effects when a broker redelivers messages?
9. Where must the inbox marker reside if business mutations write to PostgreSQL?
10. Why does inserting a marker in Couchbase while writing ledger rows in PostgreSQL **not** form one atomic unit?
11. If PostgreSQL commits and the broker ACK drops, what should the consumer do when the event arrives again?
12. Why is `ON CONFLICT DO NOTHING` only useful when ledger inserts depend on the marker actually being inserted?
13. What is the difference between at-least-once delivery and effectively-once business effects?
14. Why does "Kafka exactly-once" not automatically guarantee Couchbase + PostgreSQL exactly-once?
15. When a Payment API times out, can the payment be assumed failed?
16. Across which retries must a payment idempotency key stay stable?
17. When a `PaymentCaptured` webhook arrives twice or late, what must the state machine check?
18. How does saga compensation differ from ACID rollback?
19. How can a refund timeout be classified?
20. What happens if `OrderPaid` arrives after `OrderRefunded`?
21. How does CAS/`@Version` help order state transitions?
22. Can `Mono.when` commit Couchbase and an HTTP payment together?
23. Where do SDK transaction callback retries impact side effects like emails?
24. Why is `collection.upsert` called inside a `ctx` callback not implicitly transactional?
25. What does SQL++ `REQUEST_PLUS` solve, and what does it not solve?
26. If the outbox has `PENDING` events stuck for too long, what causes should an operator check?
27. What happens if an inbox marker's TTL is shorter than replay windows?
28. Why must Order `PAID` be distinguished from Ledger `UPDATED`?
29. Which IDs must a reprocessed DLQ event preserve?
30. What is the source of truth for payment, order, and ledger?
31. Why does Couchbase distributed transaction not equal XA with JPA?
32. When should HTTP 202 be returned instead of declaring an order completed?
33. Why must the same `checkoutId` with a different payload be rejected?
34. Which tests prove an outbox never loses event intent while still allowing duplicate delivery?
35. What must the system do if a refund compensation also returns `UNKNOWN`?
36. Which IDs should audit/traces record without exposing secrets or sensitive data?

## 40. Key Takeaways

**Couchbase transactions have boundaries.** They can atomically commit supported Couchbase documents within the same context, yet **do not automatically commit or roll back HTTP, Kafka/RabbitMQ, PostgreSQL, emails, or payment providers**. Never use `@Transactional`, `Mono.when`, or an SDK lambda to promise atomicity across those systems.

**Transactional outbox** solves committing **business data + event-publishing intent** together in Couchbase. Outbox relays need retries and can emit duplicates; therefore **consumer inboxes, unique IDs, and local transactions in target datastores** protect business effects from duplication. Kafka/broker transactions have their own scope and cannot combine two databases automatically.

For **HTTP payments and multi-step workflows**, use **idempotency keys, state machines, sagas, compensation, and reconciliation**. Timeouts or lost acknowledgments can produce `UNKNOWN`, never proving rollback occurred. Duplicate, delayed, or out-of-order events require guards by ID, payload, and state.

Finally, claim guarantees only after **testing on your exact Couchbase Server/SDK/Spring Data versions and integration environment**: forced aborts, crashes after publish, duplicate redeliveries, PostgreSQL commits before ACK, HTTP response losses, compensation failures, and replays. A reliable design does not assume every system stays up continuously; it **preserves invariants and provides recovery paths whenever any step is interrupted**.
