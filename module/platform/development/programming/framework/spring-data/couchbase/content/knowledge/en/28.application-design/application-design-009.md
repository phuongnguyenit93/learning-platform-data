# Reliably Coordinating Data Updates with External Events

In a **Spring Data Couchbase** application, updating a document often triggers actions in external systems: sending messages to Kafka, calling payment APIs, firing webhooks, issuing invoices, updating inventory, or sending emails. The hard problem is that **updating the database and sending the event do not share a single transaction**. If the document commits while the message never arrives, systems drift out of sync; if the message is sent first and the database rolls back, consumers act on a change that never existed.

This lesson belongs to the **Application Design** chapter of **SPRING_DATA_COUCHBASE**: building the Couchbase access layer with document mapping, Repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability. Here we focus on **transactional outbox**, **idempotent inbox**, **at-least-once delivery**, **reconciliation**, and practical limits when coordinating Couchbase with external services.

> **Core rule:** Commit business changes and the **intent to emit an event** inside the same Couchbase transaction; delegate delivery to a separate relay, accept duplicate deliveries, and require idempotent consumers. Never promise end-to-end exactly-once semantics from retries, `@Transactional`, or broker acknowledgements alone.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Point out the dual-write failure when calling `repository.save(...)` and `publisher.send(...)` sequentially.
2. Distinguish CAS, durability, transactions, at-most-once, at-least-once, and exactly-once semantics.
3. Design an outbox event document committed together with a domain document.
4. Use SDK `cluster.transactions().run(ctx -> ...)` with `ctx.get`, `ctx.replace`, and `ctx.insert`, avoiding external side effects inside transaction lambdas.
5. Explain why Spring `@Transactional`/`@TransactionalEventListener(AFTER_COMMIT)` does not automatically guarantee durable broker publishing.
6. Build a polling relay or DCP/CDC pipeline while understanding source-connector latest-version delivery limits.
7. Use CAS and leases when multiple workers claim outbox entries, knowing why duplicates can still occur.
8. Use stable event IDs and a transactional inbox to prevent double application.
9. Design webhook/consumer handlers for duplicates, out-of-order events, poison messages, and retries.
10. Understand per-aggregate/partition ordering, versioning, and schema evolution.
11. Handle ambiguous timeouts, crash windows, retention/TTL, multi-tenant security, observability, and reconciliation.
12. Write integration tests with fault injection rather than testing only the happy path.

## 2. Running Scenario: Order Transitions to PAID

Operational layout:

~~~text
Bucket shop
  Scope sales
    Collection orders
    Collection outbox_events
    Collection inbox_events

Order key: order::tenant-01::1001
Outbox key: outbox::tenant-01::evt-9b2c
Inbox key: inbox::invoice::tenant-01::evt-9b2c
~~~

Order document:

~~~json
{
  "tenantId": "tenant-01",
  "orderId": "1001",
  "status": "PENDING",
  "totalMinorUnits": 245000,
  "currency": "VND",
  "businessVersion": 7
}
~~~

When payment is **verified**, the system must:

- Transition `status` from `PENDING` to `PAID` and increment `businessVersion`.
- Emit `OrderPaid` to invoicing, inventory, and notification services.
- Prevent false emission when the domain transaction rolls back.
- Never lose event emission intent after a crash.
- Tolerate duplicate payment callbacks and broker redeliveries without creating two invoices or double side effects.
- Ensure other tenants' data never leaks into events or consumers.

Start from **business invariants** before choosing Kafka, Eventing, or SDK APIs.

## 3. The Dual-Write Problem: Both Orders Have Failure Windows

**Write Couchbase first, publish second:**

~~~java
orderRepository.save(paidOrder);
brokerPublisher.send(orderPaidEvent);
~~~

~~~text
T0  Order=PAID commits successfully
T1  Process crashes / broker unavailable
T2  Send never runs
=> Database changed; external systems remain unaware
~~~

**Publish first, write Couchbase second:**

~~~java
brokerPublisher.send(orderPaidEvent);
orderRepository.save(paidOrder);
~~~

~~~text
T0  Broker receives OrderPaid
T1  Consumer issues invoice
T2  Database save fails / CAS conflict
=> Consumer acted on an event that never committed
~~~

Adding `try/catch`, retries, or flipping order does not create an atomic commit spanning Couchbase and a broker or HTTP API.

## 4. Guarantees You Must Not Equate

| Mechanism | Protects | Does not automatically protect |
| --- | --- | --- |
| `@Version` / KV CAS | Version-conditional update on one document | External event emission |
| Couchbase transaction | Atomicity of enlisted supported Couchbase operations | Arbitrary Kafka/HTTP/email calls |
| Sync durability | Mutation replication/persistence acknowledgement per policy | Consumer business processing |
| SDK retry | Re-attempting operations when SDK deems safe | Exactly-once for all side effects |
| Broker at-least-once | Messages may be delivered/received multiple times per guarantee | Preventing double business application |
| Outbox | Durably records emission intent alongside domain changes | Consumer processing strictly once |
| Inbox | Deduplicates/records processing by event ID | Global ordering |
| Saga | Multi-step workflows and compensation | Multi-system ACID rollback |

A reliable system **combines** these mechanisms and states its exact guarantee boundaries.

## 5. Transactional Outbox Architecture

~~~text
Client / Payment provider
          |
          v
Verify + validate business command
          |
          v
+----- Couchbase transaction -----+
|                                  |
| Update Order -> PAID             |
| Insert Outbox(OrderPaid)         |
|                                  |
+--------- Commit -----------------+
                  |
           Outbox relay
                  |
          Kafka/Queue/HTTP
                  |
            Consumer
                  |
        Inbox + domain update
~~~

What a Couchbase transaction guarantees: if it commits, the Order change and outbox record exist together; if it rolls back, neither commits. **Broker publishing happens afterward**, can repeat, and requires idempotency. If the transaction outcome is ambiguous, look up state and reconcile rather than assuming rollback.

## 6. Outbox Event Schema

Illustrative `outbox_events` document:

~~~json
{
  "type": "outbox_event",
  "eventId": "evt-9b2c",
  "tenantId": "tenant-01",
  "aggregateType": "Order",
  "aggregateId": "order::tenant-01::1001",
  "aggregateVersion": 8,
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T03:00:00Z",
  "nextAttemptAt": "2026-11-25T03:00:00Z",
  "status": "PENDING",
  "attempts": 0,
  "payload": {
    "orderId": "1001",
    "amountMinorUnits": 245000,
    "currency": "VND"
  }
}
~~~

Design rules:

- `eventId` is the stable identity of one **logical event**.
- `aggregateId` identifies the source entity; `aggregateVersion` supports ordering.
- `schemaVersion` applies to the **event contract**, not CAS.
- `occurredAt` is the business timestamp, never used as a unique global sequence.
- `nextAttemptAt` drives the relay; avoid missing fields that complicate indexing.
- `status` and `attempts` are publisher metadata, excluded from public payloads.
- `payload` stays minimal, omitting unnecessary passwords, tokens, or PII.
- The document is **inserted in the same transaction** as the Order update.

## 7. SDK Transactions: Committing Domain State and Outbox Together

Java SDK 3.x offers `cluster.transactions().run(...)` and transactional KV APIs like `ctx.get`, `ctx.replace`, and `ctx.insert`.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public void confirmPaid(
        Cluster cluster,
        Collection orders,
        Collection outbox,
        String orderKey,
        String eventKey,
        String eventId,
        String tenantId) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult current = ctx.get(orders, orderKey);
        JsonObject order = current.contentAs(JsonObject.class);

        if (!tenantId.equals(order.getString("tenantId"))) {
            throw new SecurityException("Wrong tenant");
        }
        if (!"PENDING".equals(order.getString("status"))) {
            throw new IllegalStateException("Invalid transition");
        }

        Long oldVersion = order.getLong("businessVersion");
        if (oldVersion == null) {
            throw new IllegalArgumentException("Version missing");
        }
        long nextVersion = oldVersion + 1;

        order.put("status", "PAID");
        order.put("businessVersion", nextVersion);

        JsonObject outboxEvent = JsonObject.create()
                .put("type", "outbox_event")
                .put("eventId", eventId)
                .put("eventType", "OrderPaid")
                .put("tenantId", tenantId)
                .put("aggregateId", orderKey)
                .put("aggregateVersion", nextVersion)
                .put("schemaVersion", 1)
                .put("status", "PENDING")
                .put("attempts", 0)
                .put("nextAttemptAt", "2026-11-25T03:00:00Z")
                .put("payload", JsonObject.create()
                        .put("orderId", order.getString("orderId")));

        ctx.replace(current, order);
        ctx.insert(outbox, eventKey, outboxEvent);
    });
}
~~~

Notes:

1. `orders` and `outbox` are `Collection` handles for the right keyspace with required privileges.
2. Both mutations **use `ctx`** inside the same transaction; never call `orders.upsert(...)` outside `ctx`.
3. Determine `eventId`/`eventKey` **before** the transaction callback; never mint a fresh event ID on each retry.
4. The transaction framework may re-run the lambda after conflicts or transient errors. **Never send to Kafka, make HTTP calls, send emails, or trigger external side effects inside the callback.**
5. This is an **SDK skeleton**: production code must verify `paymentId`/amount/currency, schemas, auditing, type discriminators, and duplicate-payment guards.
6. Raw SDK JSON bypasses Spring Data `@Field`/`@Version`/converters/callbacks. If entities are also written via Repositories, align document contracts and integration tests.
7. `nextAttemptAt` must come from your clock/application policy at the proper point; literal strings here illustrate data shape only.
8. Never assume the broker received the event simply because the database transaction succeeded.

## 8. Why Never Send Messages Inside a Transaction Callback?

Wrong:

~~~java
cluster.transactions().run(ctx -> {
    // ctx.replace(...)
    brokerPublisher.send(event); // external side effect!
    // ctx.insert(...)
});
~~~

A retry can **re-run the callback**. Messages could be sent multiple times even if the original transaction attempt rolled back. When the broker is slow, the transaction holds resources longer, increasing conflicts and timeouts.

Transaction callbacks must contain only **Couchbase transactional operations** and pure computation—never emails, HTTP calls, or raw non-transactional SDK mutations.

## 9. Spring `@Transactional` Does Not Automatically Enlist Brokers

~~~java
@Transactional
public void onPayment() {
    orderRepository.save(paid);
    kafkaTemplate.send("orders", event);
}
~~~

Nothing here proves the Couchbase write and Kafka send commit atomically. Spring Data Couchbase transaction management and broker integrations must be verified **against your version, configuration, and APIs**; raw `Collection.upsert(...)` also does not automatically join a Spring transaction just by sharing a `Cluster`.

When using Spring transaction integration, run real tests proving both **Order** and **Outbox** commit and roll back together rather than unit-testing that annotations exist.

## 10. `AFTER_COMMIT` Listeners Do Not Replace an Outbox

~~~java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
void afterPaid(OrderPaid event) {
    brokerPublisher.send(event);
}
~~~

If the JVM crashes **after DB commit yet before the listener runs**, the event is lost. `AFTER_COMMIT` works well as an **optimization** to wake a relay immediately when a durable outbox already exists. If the wakeup signal is lost, polling or CDC relays still recover `PENDING` records.

## 11. Keyspace, Indexes, and Expiry for the Outbox

Example layout:

~~~text
shop.sales.orders
shop.sales.outbox_events
shop.sales.inbox_events
~~~

Define clearly:

- Stable, unique event keys isolated across tenants.
- Configured/allowlisted broker routing, never raw user-supplied endpoints.
- A dedicated index on `status`/`nextAttemptAt` when polling.
- RBAC separating publisher, relay, and consumer roles; never let every worker edit every Order.
- Backups/restores, retention, and capacity planning.
- **Never set short TTLs on `PENDING`/`LEASED`/`DEAD` outbox records** if expiry would erase unfinished publishing intent.
- If the bucket/collection sets `maxExpiry`, verify its impact on outbox/inbox documents.
- Purge `SENT` records only after retention, audit, and replay windows are satisfied.

## 12. Relay: Polling or CDC/DCP

Two architectures:

**Application-managed polling**

~~~text
Query eligible PENDING events
    -> Claim CAS + lease
    -> Publish broker/HTTP
    -> Mark SENT on ack
    -> Retry/reconcile on failure
~~~

**Change Data Capture**

~~~text
Couchbase documents
    -> DCP / Couchbase Kafka Source Connector
    -> Kafka topic
    -> Consumers
~~~

Polling gives direct control over attempts, retries, and leases, at the cost of indexes and concurrency coordination. DCP avoids polling scans yet introduces **ordering and document-history limitations**. Both require idempotent consumers.

## 13. DCP/Kafka Connector Does Not Guarantee Every Document Version

The Couchbase Kafka Source Connector uses **Database Change Protocol (DCP)**; its documentation guarantees **at-least-once delivery of the latest version of each document**.

Suppose an Order changes rapidly:

~~~text
Order document: V1(PENDING) -> V2(PAID) -> V3(REFUNDED)
Connector offline or lagging -> may observe only V3
~~~

Do not rely on CDC of a **mutable Order document** as your sole source if downstream must receive both **OrderPaid and OrderRefunded**. Options:

- Write a separate **immutable event document** per logical transition (one key per `eventId`).
- Or configure **change history** where deployment/retention/connector support it, subject to history retention limits.
- Maintain checkpoints/replays and ensure events are not purged by TTL before the connector catches up.

Connectors can replay on restart; per-vBucket ordering holds within documented bounds (barring rewinds), with **no global ordering across vBuckets**. Expiry events may be published when documents are purged rather than at the exact TTL deadline.

**Crucial:** if a mutable outbox record flips quickly from `PENDING` to `SENT`, the source connector may emit only **the latest `SENT` state** and miss `PENDING`. For CDC event logs, prefer immutable event documents and track dispatch state separately, or use another thoroughly tested extraction design.

## 14. Eventing Service Does Not Automatically Create Exactly-Once HTTP Side Effects

Couchbase Eventing Service runs handlers when documents mutate or timers fire. It suits near-real-time processing, yet handlers can coalesce rapid mutations on the same document, and HTTP calls inside handlers never join a Couchbase transaction.

Never treat Eventing as a guarantee that "every domain transition fires strictly once" without designing event identity, retries, deduplication, and replay. When every business event must be emitted reliably, prefer durable immutable event documents or a transactional outbox.

## 15. Polling Relay: Querying Eligible Events

With an application-managed relay, a query might select:

~~~sql
SELECT META(e).id AS id,
       e.eventId AS eventId,
       e.aggregateId AS aggregateId,
       e.eventType AS eventType,
       e.attempts AS attempts,
       e.nextAttemptAt AS nextAttemptAt
FROM `shop`.`sales`.`outbox_events` AS e
WHERE e.type = "outbox_event"
  AND e.status = "PENDING"
  AND e.nextAttemptAt <= $nowIso
ORDER BY e.nextAttemptAt ASC, META(e).id ASC
LIMIT $batchSize;
~~~

All timestamps must follow one normalized UTC format so string comparisons remain accurate. If `nextAttemptAt` could be missing/`NULL`, handle it explicitly in predicates (or normalize the schema at insert time).

Points to note:

- `LIMIT 100` caps **result rows**, not necessarily forcing the Query Service to scan only 100 index entries.
- GSIs can lag behind mutations; relays **must poll periodically**, not run once after commit.
- `QueryScanConsistency.REQUEST_PLUS` improves single-query freshness yet does not replace CAS claiming.
- Benchmark index and Query Service load against event creation and purge rates.
- Jobs need restart/recovery schedules; one query finding zero `PENDING` rows does not prove all events published.

## 16. Purpose-Built Polling Indexes

An illustrative partial GSI:

~~~sql
CREATE INDEX idx_outbox_due
ON `shop`.`sales`.`outbox_events`(
    status, nextAttemptAt, eventId
)
WHERE type = "outbox_event";
~~~

This DDL is for discussion, not a universal optimal index for every workload. When deploying, check:

1. Does the SQL++ predicate match the partial index?
2. Does the relay also scan expired `LEASED` items? If so, design lease-recovery queries/indexes explicitly.
3. How long are `SENT` records retained?
4. Does `EXPLAIN` use the intended index?
5. Will polling every second contend with OLTP traffic on the Query Service?
6. Can relay work queues be partitioned by tenant or partition?
7. When multiple workers query the same record, **CAS** arbitrates who wins the claim.

Indexes discover candidates; **they never act as locks or distributed queue leases**.

## 17. CAS Claims and Leases Across Multiple Workers

Timeline:

~~~text
Worker A: GET outbox::evt-1, CAS=A, status=PENDING
Worker B: GET outbox::evt-1, CAS=A, status=PENDING
Worker A: CAS replace status=LEASED -> succeeds, CAS=B
Worker B: CAS replace with CAS=A -> CasMismatchException
=> At that claim moment, A wins
~~~

Code illustrating a single claim step:

~~~java
GetResult current = outbox.get(eventKey);
JsonObject event = current.contentAsObject();

if (!"PENDING".equals(event.getString("status"))) {
    return; // Skip; real logic also handles expired leases
}

event.put("status", "LEASED");
event.put("leaseOwner", workerId);
event.put("leaseUntil", leaseUntilIso);

outbox.replace(
        eventKey,
        event,
        replaceOptions()
                .cas(current.cas())
                .preserveExpiry(true));
~~~

In production:

- Leases have deadlines and recovery for crashed workers.
- Once a lease expires, another worker can reclaim it; **double publishing can still happen**.
- The lease-holding worker checks owner/fencing tokens and CAS when marking `SENT`.
- Clocks across pods can skew; define clock, deadline, and tolerance policies explicitly.
- With many workers, apply backoff/jitter and claim concurrency caps.
- TTL updates must never accidentally purge events before relay completion.
- If CDC reads the collection, filter `PENDING→LEASED→SENT` dispatch mutations apart from **immutable domain events**.

CAS arbitrates who updates **one version of an outbox document**; it never locks the broker or HTTP provider.

## 18. Relay State Machine and Persisted States

~~~text
PENDING  --CAS claim--> LEASED
LEASED   --broker ACK--> SENT
LEASED   --retryable failure--> PENDING(nextAttemptAt=...)
LEASED   --worker crash / lease expire--> recoverable
PENDING/LEASED --permanent failure--> DEAD
SENT     --retention elapsed--> archived/deleted
~~~

A relay record might hold:

~~~json
{
  "status": "LEASED",
  "leaseOwner": "relay-07",
  "leaseUntil": "2026-11-25T03:05:00Z",
  "attempts": 3,
  "nextAttemptAt": "2026-11-25T03:05:00Z",
  "lastErrorCategory": "BROKER_TIMEOUT"
}
~~~

Rules:

1. Mark `SENT` only after receiving acknowledgement per the **broker/provider contract**.
2. `SENT` does not prove the consumer created the invoice; it usually means only **delivered to the broker**.
3. On timeout, mark `UNKNOWN` or let the lease recover, ensuring safe retries by `eventId`.
4. Never let `DEAD` records vanish silently; provide DLQs and manual triage.
5. Enforce finite retry budgets, backoff, and jitter; never tight-loop retries.
6. Guard every state transition with CAS/owner checks so stale workers cannot overwrite newer ones.
7. On job restarts, scan both `PENDING` and expired `LEASED` records per policy.

## 19. Failure Window: Published Yet Not Marked `SENT`

~~~text
T0  Event PENDING
T1  Worker claims
T2  Broker receives event and returns ACK
T3  JVM crashes before updating status=SENT
T4  Lease expires; another worker publishes the same eventId
=> Consumer receives a duplicate
~~~

You cannot "fix" this by marking `SENT` **before** publishing:

~~~text
T0  Mark SENT
T1  JVM crashes before sending to broker
=> Event permanently lost even though status says sent
~~~

Therefore, transactional outbox designs accept **at-least-once publishing** instead of promising exactly-once across Couchbase and independent brokers.

## 20. Event Envelopes: Idempotency and Stable Versioning

External messages should carry an explicit contract:

~~~json
{
  "eventId": "evt-9b2c",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "tenantId": "tenant-01",
  "aggregateId": "order::tenant-01::1001",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-25T03:00:00Z",
  "data": {
    "orderId": "1001",
    "amountMinorUnits": 245000,
    "currency": "VND"
  }
}
~~~

- Keep the **same `eventId`** across all publish attempts of the same logical event.
- `aggregateVersion` prevents stale events from overwriting newer state.
- `schemaVersion` lets readers distinguish V1/V2; never substitute CAS.
- `tenantId` must be verified on receipt; never trust an unauthenticated/unrouted string.
- Keep payloads minimal using business IDs and needed projections rather than emitting full Spring entities with PII.
- Use `aggregateId` as the message key when brokers partition by key and local ordering matters.
- Never mint a fresh UUID on retries or repeated payment callbacks.

## 21. At-Least-Once Consumers Can Receive Duplicates Even When Relays Behave

A naive consumer:

~~~java
void consume(OrderPaid event) {
    invoiceService.createInvoice(event.orderId());
    broker.acknowledge(event);
}
~~~

Failure:

~~~text
T0  Consumer creates invoice successfully
T1  JVM crashes before broker ack / offset commit
T2  Broker redelivers the same event
T3  Consumer creates a second invoice
~~~

Without inbox/idempotency logic, **at-least-once delivery** turns into **multiple business side effects**.

A consumer must define what constitutes *the same logical event* versus *a valid new event*; never write `if (orderId exists) return` if one Order can emit multiple distinct events.

## 22. Transactional Inbox: Writing Receipts Together with Domain Updates

When the consumer writes to Couchbase, use a transaction to atomically:

1. Insert an **inbox receipt** with a unique key scoped by `eventId`/consumer/tenant.
2. Apply the consumer's business update (e.g., creating an Invoice document).
3. Commit both together.

~~~text
Message OrderPaid(eventId=evt-9b2c)
           |
           v
Couchbase transaction
   |
   +-- Insert inbox::invoice::tenant-01::evt-9b2c
   +-- Insert invoice::tenant-01::order-1001
   |
  Commit
           |
           v
Acknowledge broker delivery
~~~

If the message is redelivered:

- Receipt key already exists → recognize **event already processed** and avoid creating another Invoice.
- If the transaction rolled back, neither receipt nor Invoice committed, so retrying is safe.
- If commit succeeded while broker ack failed, redelivery finds the receipt and can safely acknowledge.

**Note:** Inside transactions, duplicate receipt/invoice errors may be wrapped by SDK transaction exceptions; inspect and classify the existing receipt rather than assuming `DocumentExistsException` always surfaces directly. If a receipt shares the ID yet has a differing payload fingerprint, treat it as **identity collision/tampering**, never ignoring it.

## 23. Inbox Handler Skeleton Using an SDK Transaction

Simple example executing **two atomic inserts** in Couchbase:

~~~java
public void applyOrderPaid(
        Cluster cluster,
        Collection inbox,
        Collection invoices,
        OrderPaidMessage event) {

    String receiptKey = "inbox::invoice::"
            + event.tenantId() + "::" + event.eventId();

    String invoiceKey = "invoice::"
            + event.tenantId() + "::" + event.orderId();

    cluster.transactions().run(ctx -> {
        JsonObject receipt = JsonObject.create()
                .put("eventId", event.eventId())
                .put("tenantId", event.tenantId())
                .put("consumer", "invoice")
                .put("payloadHash", event.canonicalHash());

        JsonObject invoice = JsonObject.create()
                .put("orderId", event.orderId())
                .put("tenantId", event.tenantId())
                .put("status", "CREATED")
                .put("sourceEventId", event.eventId());

        ctx.insert(inbox, receiptKey, receipt);
        ctx.insert(invoices, invoiceKey, invoice);
    });
}
~~~

`OrderPaidMessage` and `canonicalHash()` are **illustrative application types/methods**, not SDK APIs. Production code must validate signatures, event schemas, tenant authorization, and status transitions prior to starting the transaction.

If the receipt already exists:

- Outside the transaction, classify errors per your transaction API.
- Inspect the committed receipt, `eventId`, and fingerprint.
- If they match → treat as an already-processed duplicate and ack.
- If they mismatch → fail closed / quarantine; never silently "skip as success."
- If no receipt exists yet the Invoice key already exists → treat as a business conflict or legacy state, **never recording it as a duplicate success**.

Never call external email or payment APIs inside the transaction callback; if consumer side effects are also external, use a **subsequent outbox** or verified provider idempotency.

## 24. Inbox Receipts Need Sufficient Retention

If a consumer deduplicates for 7 days while the broker can replay a message after 30 days, expired receipts no longer block duplicates.

Choose retention based on:

- Broker retention and reprocessing horizons.
- Backup recovery SLAs.
- Manual replay / DLQ retention.
- Downstream event/ledger lifespans.
- Risk of event ID reuse.
- Legal data-retention or erasure mandates.
- Storage and index costs.

Keep compact receipts `{eventId, consumer, tenant, hash, processedAt}` and retain/archive longer rather than deleting right after ack. **Never let bucket `maxExpiry` silently purge receipts earlier than the replay window.**

Even with long-lived receipts, govern capacity and access control. Retention is a business and security decision, not mere housekeeping.

## 25. Out-of-Order Events: CAS Does Not Order Messages

Suppose one Order emits:

~~~text
Version 8:  OrderPaid
Version 9:  OrderRefunded
~~~

A consumer might receive `OrderRefunded` before `OrderPaid` due to retries, partitions, or parallel subscriptions.

If the consumer simply runs:

~~~java
invoice.status = event.newStatus();
repository.save(invoice);
~~~

the stale event can overwrite the newer state.

Strategies:

1. Use `aggregateId` as partition key to minimize reordering within a topic.
2. Persist monotonic `aggregateVersion` / sequence numbers.
3. Enforce a state machine permitting only valid transitions.
4. For stale events (`version <= lastAppliedVersion`), verify and skip.
5. For gaps (`version > lastAppliedVersion + 1`), defer, retry, or reconcile if step-by-step order is required.
6. Use CAS/transactions when persisting the new applied version.
7. Never assume global ordering across partitions, vBuckets, topics, or consumers.
8. Never use wall-clock `occurredAt` for total ordering when clock skew is possible.

**Delivery order and business correctness are two independent layers.**

## 26. Partition Keys and Per-Aggregate Ordering

Kafka example:

~~~text
Topic orders.events
Key: order::tenant-01::1001
Value: OrderPaid(... aggregateVersion=8 ...)
~~~

With a stable key and consistent partitioner, messages for the same aggregate generally land in the same partition, preserving **in-partition order** barring producer/relay replays or reordering.

However:

- There is no global ordering across different aggregates.
- Two producers or relays emitting different versions concurrently can reorder them.
- Rebalances, replays, and multi-topic flows break naive assumptions.
- `eventId` deduplication and `aggregateVersion` guards remain mandatory.
- An aggregate can split across partitions if its key format changes mid-migration.
- Use an owner/sequence generator per aggregate rather than abusing CAS as a business sequence.

When strict ordering is required, build keyed serializers/schedulers or consumer state machines rather than treating "Kafka preserves order" as absolute.

## 27. Webhooks from External Systems: Inbox Starts at the Door

Payment providers may deliver the same webhook repeatedly and **out of order**. A handler should:

1. Read the **raw request body** and required headers.
2. Verify signature/HMAC per provider docs alongside timestamp tolerance and anti-replay checks.
3. Parse the schema and extract `providerEventId`, account/tenant, and event type.
4. Verify the event belongs to an authorized merchant/account.
5. Persist a durable inbound receipt/inbox or process domain + receipt inside a transaction.
6. Return 2xx/202 **after durable acceptance** per contract.
7. If processed asynchronously, run a worker/recovery job draining `PENDING` inbox entries.
8. On transient processing errors, return an appropriate status for provider retry or handle internally with zero loss.
9. Never equate webhook delivery with verified payment completion; validate event/status/amount/currency per contract.

Never log signature secrets, PCI data, or PII, and never trust `tenantId` from the payload unless bound to an authenticated webhook endpoint/merchant credential.

## 28. Handling Duplicate Payment Callbacks Without Re-Emitting Events

A business rule might state:

~~~text
PENDING + verified PaymentSucceeded(paymentId=X)
    -> PAID, emit OrderPaid(eventId derived from X)

PAID + same PaymentSucceeded(paymentId=X)
    -> idempotent success; never emit a new OrderPaid

PAID + different paymentId
    -> review/reconcile; never trigger a second charge automatically

REFUNDED + old PaymentSucceeded
    -> never revert state to PAID
~~~

How to implement:

- Store processed `paymentId`s in the domain document or durable receipts.
- Derive stable keys/event IDs from provider transaction identities.
- Validate status transitions, totals, and currency.
- Transactionally insert receipt + update Order + insert outbox event.
- If the transaction hits commit ambiguity, inspect Order/receipt/outbox to reconcile.
- When a new callback represents a distinct business event, never deduplicate solely by `orderId`.

Here, **exactly-once business effect** is a property engineered and tested through idempotency and invariants, not a transport-level once-only guarantee.

## 29. Calling External Payment APIs Is a Saga, Not a DB Transaction

Avoid:

~~~java
cluster.transactions().run(ctx -> {
    ctx.replace(orderDoc, paidBody);
    paymentProvider.capture(card); // side effect outside Couchbase
});
~~~

A sensible workflow:

~~~text
Create Order(status=PENDING_CAPTURE)
   + Outbox(PaymentCaptureRequested)
            |
       Payment worker
            |
   Call provider with idempotencyKey
            |
    +-------+--------+
    |                |
 capture succeeded   failed/unknown
    |                |
 Verify result       retry/reconcile
    |
 Couchbase transaction:
  Order -> PAID
  Outbox -> OrderPaid
~~~

When compensation is needed (refunds, releasing stock), design a **saga** with explicit states, idempotency, timeouts, and audits. Compensation **is not ACID rollback**: a refund itself can fail, requiring persistent tracking of unresolved states.

## 30. Retries, Backoff, DLQs, and Poison Events

Classify errors before retrying:

| Error class | Examples | Handling |
| --- | --- | --- |
| Transient | Broker timeout, network flap, 503 | Bounded retries, exponential backoff + jitter |
| Rate limit | HTTP 429 | Honor `Retry-After` / quotas; avoid retry storms |
| Authorization | Expired API key, wrong tenant | Halt / fail closed and alert |
| Schema / validation | Unknown event type, missing required field | Quarantine / `DEAD`; fix schema/migration |
| Business conflict | Invoice already belongs to another event | Reconcile; never blind-retry |
| Ambiguous outcome | HTTP timeout after provider may have processed | Look up via idempotency key / provider reference |
| Lease conflict | CAS mismatch | Another worker won; never publish from stale claim |

`DEAD`/DLQ is an **operational starting point**, not a bin for deleting events to keep dashboards green. Record original event ID, retry history, error category, owner, replay policy, and resolution status.

A poison event must not block all events for a tenant or partition indefinitely; yet skipping it can violate aggregate ordering. Pick a strategy aligned with your invariants.

## 31. Couchbase Durability Does Not Guarantee External Delivery

Couchbase supports durability levels such as `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` on supported deployments. Durability governs **Data Service mutation persistence**, not whether a broker or HTTP receiver processed the event.

~~~java
import com.couchbase.client.java.durability.DurabilityLevel;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

collection.insert(
        id,
        body,
        insertOptions().durability(DurabilityLevel.MAJORITY));
~~~

This is a **standalone KV write**. Inside transactions, configure durability via **transaction options**; never call `collection.insert` directly inside a callback instead of `ctx.insert`.

| Acknowledgement point | What it proves | What it does not prove |
| --- | --- | --- |
| Couchbase transaction commit | Domain + outbox committed together | Broker received event |
| Sync durability | DB mutation met chosen persistence guarantee | Consumer executed |
| Broker ACK | Broker accepted message per policy | Invoice/payment succeeded |
| Consumer inbox commit | Receipt + DB effect committed | External HTTP side effect finished |
| Provider HTTP 200 | Provider returned response per contract | Exactly-once if provider lacks support |

Never treat one layer's acknowledgement as proof that the entire workflow succeeded.

## 32. Commit Ambiguity and Transaction Retries

A transaction may commit on the Server while the client receives no response. **Commit ambiguity** does not mean rollback. Proper procedure:

1. Use stable business `commandId`/`paymentId`.
2. Keep `eventId`/outbox keys constant across all attempts.
3. Inspect Order state, receipts, and outbox records once the cluster is reachable.
4. If Order is `PAID` and the matching outbox entry exists, never emit a second logical event.
5. If records disagree, route to reconciliation with full audit trails.
6. Never patch manually with two separate raw writes **outside a transaction**.
7. While unresolved, return processing/unknown rather than declaring definite failure.
8. Never execute external side effects inside transaction lambdas, because lambdas can retry.

## 33. Kafka Transactions Do Not Automatically Enlist Couchbase

Kafka transactional producers and stream processing provide exactly-once semantics **within configured Kafka boundaries**, yet:

~~~text
Couchbase transaction commit
         |
Kafka producer transaction commit
~~~

remain **two separate resource boundaries**. Using Kafka transactions does not create an atomic commit across both systems.

When claiming "exactly once," state explicitly whether you mean **one Kafka message**, **one consumer invocation**, **one Invoice document**, or **one external payment capture**. Specify and verify guarantees in terms of **business effects**, not transport feature names.

## 34. Duplicates Still Carry Cost and Risk

Even with an inbox:

- Duplicate events consume network, CPU, and transaction reads.
- Short receipt TTLs allow old replays to re-apply.
- Same `eventId` with differing payloads may mask tampering.
- Retry storms create hot partitions and timeouts.
- Providers may retain idempotency keys only for a finite window.
- External HTTP side effects triggered before writing receipts can still repeat.

Therefore, enforce bounded retries, rate limits, payload fingerprints, durable receipts, DLQs, and provider reconciliation. **Idempotency is never just an in-memory `Set<String>`.**

## 35. Explicit Event Schema Evolution

~~~json
{
  "eventId": "evt-9b2c",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "aggregateId": "order::tenant-01::1001",
  "aggregateVersion": 8,
  "data": {
    "orderId": "1001",
    "amountMinorUnits": 245000,
    "currency": "VND",
    "paymentMethod": "CARD"
  }
}
~~~

- Keep event `schemaVersion` independent of Spring `_class` or document schema versions.
- Prefer additive optional fields with clear defaults.
- Support both V1 and V2 across migration and replay windows.
- Define policies for unknown event types/versions; quarantine financial effects rather than guessing.
- Run producer/consumer contract tests before deploying.
- Never serialize full Spring entities as an event API.
- Replays years later can still encounter legacy event formats.

Valid JSON parsing does not guarantee **business-compatible** message semantics.

## 36. Reactive Relays Need Bounded Concurrency and Per-Event Outcomes

Example orchestration:

~~~java
Flux.fromIterable(candidateIds)
        .flatMap(id -> claimPublishAndMark(id), 8);
~~~

`claimPublishAndMark` is an application helper returning `Mono<PublishOutcome>`, not an SDK API. It handles CAS claiming, async broker sending, awaiting ACK, and updating status or scheduling retries.

Avoid:

- `Mono.just(blockingSend())` on the WebFlux event loop.
- Fire-and-forget `subscribe()` returning success immediately.
- `onErrorResume(e -> Mono.empty())` swallowing failures.
- Batch-wide `retry(3)` replaying already-sent events.
- Mistaking `flatMap(..., 8)` for a cluster-wide concurrency cap across pods.
- Treating cancellation or timeout as proof the broker never received the event.

Use global bulkheads, rate limiting, retry budgets, and metrics for pending age, duplicates, and timeouts.

## 37. TTL and Retention for Outbox and Inbox

| Data | Policy | Risk of too-short TTL |
| --- | --- | --- |
| Domain Order | Business/legal retention | Cannot reconcile |
| Outbox `PENDING`/`LEASED`/`DEAD` | Keep until processed or reconciled | Unsent events vanish |
| Outbox `SENT` | Audit/replay window, then archive | Proof of dispatch lost |
| Inbox receipt | Cover broker/DLQ/backup replay horizon | Old duplicates re-apply |
| Immutable CDC events | Long enough for connector ingestion/recovery | DCP lag misses events |
| Saga state | Until workflow resolves | Cannot resume |

Inspect bucket/collection `maxExpiry` and how SDK or Spring expiry annotations apply. Never let a `PENDING` outbox item expire after a few hours. TTL is not an exact payment/refund timer; Eventing and expiry purges can lag.

## 38. Multi-Tenant Security and Minimal Payloads

1. Derive tenant from authenticated context or verified payment merchant mapping.
2. Verify webhook signatures, timestamps, and anti-replay protection.
3. Never embed secrets or tokens in outbox `eventId`/`aggregateId`.
4. Consumers verify event source, tenant, and target resources.
5. Never let message payloads choose arbitrary buckets, scopes, collections, or callback URLs.
6. Resolve topics/endpoints/routing from allowlists with least-privilege RBAC.
7. Omit PII when downstream services do not need raw entity fields.
8. Secure brokers, DLQs, backups, logs, and retention stores.
9. Never log card details, JWTs, signatures, encryption keys, or customer PII.
10. Data-erasure requests must account for replicated events and audit constraints.

**At-least-once delivery that leaks tenant data is still an untrustworthy system.**

## 39. Observability Must Trace From Outbox to Business Effect

| Metric | Question to answer |
| --- | --- |
| `outbox_pending_count` | How many events remain unpublished? |
| `outbox_oldest_pending_age_seconds` | How long has the oldest event waited? |
| `outbox_lease_expired_count` | Are workers crashing or stuck? |
| `outbox_publish_attempts_total` | Is a retry storm occurring? |
| `outbox_ack_latency_p95` | Are broker/provider acknowledgements slowing down? |
| `outbox_dead_count` | How many poison events need intervention? |
| `inbox_duplicates_total` | Are consumers seeing elevated duplicate rates? |
| `consumer_apply_latency_p95` | Are business effects lagging? |
| `aggregate_version_gap_count` | Are consumers hitting out-of-order or missing versions? |
| `webhook_signature_failures` | Attack or misconfiguration? |
| `saga_unresolved_age_seconds` | Which workflows are stalled? |
| `reconciliation_mismatch_count` | Are domain, events, and receipts diverging? |

Structured traces can link:

~~~text
HTTP traceId
    -> commandId / paymentId
    -> Couchbase transaction attempt
    -> outbox eventId
    -> broker topic / partition / offset
    -> inbox receipt / consumer transaction
    -> invoice ID / external provider reference
~~~

Never place `eventId`, emails, document IDs, or tenant secrets into high-cardinality Prometheus labels; use access-controlled, redacted logs and traces. Broker send success is only one **milestone**, never a substitute for monitoring consumer/business outcomes.

## 40. Reconciliation Jobs Are the Safety Net After Incidents

Not every divergence is fixed by retries alone. Connector checkpoints can be lost, old backups restored, or providers may return ambiguous outcomes. Scheduled reconciliation jobs should detect:

1. `PAID` Orders missing a matching `OrderPaid` outbox entry for that command/version.
2. `PENDING`/`LEASED` outbox entries stuck past lease expiration.
3. `SENT` outbox entries without a downstream invoice or ACK within SLA.
4. Two invoices sharing the same business identity.
5. Provider payments marked `CAPTURED` while Order stays `PENDING`.
6. Saga steps/compensations stuck in `UNKNOWN`.
7. `DLQ`/`DEAD` records exceeding SLA.
8. Receipts with matching `eventId` yet mismatched hashes.

Illustrative report:

~~~json
{
  "orderId": "1001",
  "paymentStatus": "CAPTURED",
  "orderStatus": "PAID",
  "outboxStatus": "SENT",
  "invoiceStatus": "MISSING",
  "suggestedAction": "REPLAY_SAME_EVENT_ID"
}
~~~

`suggestedAction` is a **recommendation**, never auto-executed if the side effect might not be idempotent. Reconciliation must log audits and validate business constraints.

## 41. Backups and Restores Do Not Undo External Side Effects

Timeline:

~~~text
T0  Order + outbox commit
T1  Broker delivers OrderPaid; consumer creates invoice
T2  Couchbase backup snapshot taken before T1
T3  Restore; outbox may revert to PENDING
T4  Relay replays the old eventId
~~~

If the inbox database also restores to a different point in time, both receipts and business state can diverge from real-world history.

Therefore:

- Define RPO/RTO across domain, outbox, inbox, and broker.
- Retain archive/audit evidence where required.
- After restores, compare against broker offsets, payment providers, and invoice ledgers before bulk replays.
- Never mint a new `eventId` "to compensate"; preserve the original identity for the same logical event.
- Ensure consumer/version guards stop stale records from overwriting newer states.
- Enforce runbooks, approval gates, and rate limits for bulk recovery.
- Expect connector rewinds to redeliver historical records.
- Never assume restoring Couchbase rolls back external payment captures.

**Restoring data never un-sends an email or reverses a captured card charge.**

## 42. Integration Testing Domain + Outbox Transactions

Run against a **Couchbase deployment supporting transactions**, not mocked beans alone.

**A — Commit:**

~~~text
Given Order=PENDING, no outbox event
When  update PAID + insert outbox in same transaction
Then  Order=PAID, version incremented
And   outbox event has exact key, tenant, schema, and payload
~~~

**B — Rollback:**

~~~text
Given Order=PENDING
When  transaction fails between the two staged mutations
Then  Order stays PENDING
And   outbox event does not commit
~~~

**C — Duplicate confirmation:**

~~~text
Given the same verified paymentId arrives twice concurrently
When  two transaction attempts race on the same Order
Then  only one logical OrderPaid/command is recorded
And   the other request gets an idempotent answer or clear conflict
~~~

Tests must assert **committed DB state**, not merely callback execution or in-memory objects. Stabilize `eventId` to catch duplicate commands.

## 43. Fault Injection Across Every Failure Window

| Fault injection point | Expected outcome |
| --- | --- |
| Before transaction commit | No Order `PAID` or outbox committed |
| After commit, before relay | `PENDING` outbox remains recoverable |
| Before broker send | Retries succeed |
| After broker ACK, before `SENT` | Possible duplicate; consumer stays idempotent |
| Worker crashes mid-lease | Lease expires and recovers cleanly |
| Worker A marks after B claims lease | CAS/owner check rejects A |
| Consumer commits before offset ack | Redelivery creates no second Invoice |
| Receipt inserts inside attempt while invoice insert fails | Transaction rolls back both |
| Provider HTTP timeout after capture | Lookup/reconcile; never blind double-charge |
| Version 9 arrives before 8 | Caught by state machine / version check |
| Outbox TTL too short | Test exposes lost event; fix policy |
| 100 workers retry simultaneously | Global rate limiting / bulkhead holds |
| Restore old backup | Reconciliation prevents double charges |
| Invalid webhook signature | Domain untouched; audited |

Run fault injection strictly in isolated test/staging environments. Never cut production networks "to test resilience" without formal risk plans and approvals.

## 44. Benchmarking and Capacity Planning

A benchmark should vary these dimensions:

~~~text
Event rate:       10, 100, 1000/s
Relay workers:    1, 4, 16, 64
Payload sizes:    1KB, 10KB, 100KB
Broker latency:   normal, high, timeout
Consumer latency: 5ms, 100ms, 2s
Failure rates:    0%, 1%, 10%
~~~

Measure:

- Couchbase transaction p95/p99, CAS conflicts, and durability latency.
- Outbox data/index growth, write amplification, and purge overhead.
- Polling SQL++ CPU, `EXPLAIN` plans, and GSI scan cost.
- Pending age and backlog drain time after broker outages.
- Producer retries, timeouts, and partial ACKs.
- Duplicate rates and inbox contention.
- Kafka partition skew by `aggregateId`.
- Consumer lag, heap/GC pressure, and DLQ volume.
- Added load on Repositories, Templates, and OLTP traffic sharing the cluster.

Do not scale relay workers solely for peak throughput in a short benchmark. Tune for acceptable **tail latency, error rates, database load, and recovery SLOs**.

## 45. Architectural Selection Matrix

| Use case | Starting direction | Limits / conditions |
| --- | --- | --- |
| Non-critical marketing email | Best-effort after commit may suffice | Accepts occasional event loss |
| Order state must emit events | Transactional outbox | Domain + outbox commit together |
| Syncing cache to latest state | CDC on mutable document | May skip intermediate versions |
| Every transition must be emitted | Immutable event documents | Sufficient identity/retention |
| Kafka delivery from Couchbase | Polling relay or DCP connector | At-least-once + idempotent consumers |
| Multiple relay workers | CAS lease claims | Duplicates can still occur |
| Consumer writes invoice to Couchbase | Transactional inbox + invoice | Ack broker after commit |
| Consumer calls payment API | Provider idempotency + saga | Reconcile ambiguous outcomes |
| Payment webhooks | Signature verification + durable inbox | Deduplication and ordering |
| Multi-service workflow with compensation | Saga | Not ACID rollback |
| Strict global event ordering | Specialized architecture, high cost | Never assume from vBuckets/Kafka |
| Disaster recovery | Reconciliation / replay jobs | Independent evidence checks |

Match guarantees to **the cost of side effects**: a promotional email differs vastly from capturing money.

## 46. Code Review Checklist

### Domain, transactions, and events

- [ ] Domain transition and outbox insert share one Couchbase transaction.
- [ ] Zero broker/HTTP/side effects inside transaction lambdas.
- [ ] `eventId`/`commandId` stay constant across retries.
- [ ] `aggregateVersion`, `eventType`, `schemaVersion`, and `payload` follow explicit contracts.
- [ ] Ambiguous transaction commits have reconciliation paths.
- [ ] Spring `@Transactional` is not treated as a broker transaction.
- [ ] `AFTER_COMMIT` listeners do not replace a durable outbox.
- [ ] CAS/`@Version`, mapping, TTL/expiry, and tenants stay consistent across SDK and Spring.

### Relay and consumers

- [ ] Polling queries are indexed and run periodically.
- [ ] CAS claim + lease + owner/fencing checks are enforced.
- [ ] Broker ACK precedes marking `SENT`.
- [ ] Backoff, jitter, max attempts, and `DEAD`/DLQ handling are in place.
- [ ] DCP source latest-version delivery semantics are understood.
- [ ] Immutable event docs used whenever every logical transition must be emitted.
- [ ] Inbox receipt and domain effect commit atomically when both use Couchbase.
- [ ] Broker offset/ack occurs after business commit.
- [ ] Duplicate `eventId` + payload fingerprints are verified.
- [ ] Aggregate ordering and version gaps are handled.
- [ ] External providers use idempotency and reconciliation.

### Security and operations

- [ ] Webhook signatures, timestamps, and anti-replay checks enforced.
- [ ] Payloads minimize PII; routing uses allowlists.
- [ ] Outbox/inbox retention covers outage, replay, and restore windows.
- [ ] Metrics exist for oldest-pending age, `DEAD` counts, duplicates, lag, and retries.
- [ ] Recovery and reconciliation runbooks exist.
- [ ] High-cardinality IDs excluded from metric labels.
- [ ] Fault-injection tests cover every crash window.
- [ ] Server, SDK, Spring, and Kafka Connector versions verified.

## 47. Practice Exercises

**A — Domain + outbox**

1. Create `shop.sales.orders` and `shop.sales.outbox_events`.
2. Seed a `PENDING` Order with `businessVersion=7`.
3. Use `ctx.get/replace/insert` to commit `PAID` + `OrderPaid`.
4. Derive a stable `eventId` from a verified `paymentId`.
5. Force a rollback between both mutations and verify neither persisted.
6. Test two concurrent callbacks with the same `paymentId`.
7. Verify zero broker calls inside the lambda.

**B — Relay**

1. Create a GSI/SQL++ query selecting `PENDING` events.
2. Implement CAS claims and lease ownership.
3. Publish to a fake broker supporting ACKs and timeouts.
4. Mark `SENT` after ACK; retry or mark `UNKNOWN` on failure.
5. Crash after ACK before `SENT` to test duplicate handling.
6. Test lease expiration and stale workers.
7. Build DLQ, bounded retries, and manual replay.

**C — Inbox / consumer**

1. Scope receipt keys by consumer + tenant + `eventId`.
2. Insert receipt + Invoice inside one transaction.
3. Deliver duplicate messages and verify only one Invoice exists.
4. Crash after consumer commit before broker ack.
5. Send duplicate `eventId` with a different payload → quarantine.
6. Deliver `aggregateVersion=9` before version 8.
7. Verify inbox retention outlasts the replay window.

**D — Webhooks / CDC / operations**

1. Verify webhook signatures before touching data.
2. Send identical payment events multiple times and verify logical idempotency.
3. Compare CDC on mutable Orders vs. immutable event documents.
4. Explain why Kafka Source Connector can skip `V2` in `V1→V2→V3`.
5. Simulate a payment-provider timeout after capture; implement lookup/reconciliation.
6. Write runbooks for outbox backlogs and backup restores.

## 48. Self-Check Questions

1. Why does swapping `save` and `publish` order fail to solve dual-write?
2. What does a Couchbase transaction guarantee, and what does it not guarantee?
3. Why are side effects inside transaction callbacks dangerous?
4. Does an `AFTER_COMMIT` listener close the JVM crash window?
5. Why must `eventId` remain stable prior to transaction retries?
6. What identity, version, tenant, and payload fields does an outbox event need?
7. Does DCP guarantee delivering every intermediate version of a mutable document?
8. Why are immutable event documents safer than mutable state for event logs?
9. Does CAS claiming stop all duplicate publishes after lease expiration?
10. Why can duplicates still occur when `SENT` is marked after ACK?
11. Why must inbox receipts and business effects share one transaction?
12. What does acknowledging the broker after DB commit prevent?
13. One Order has multiple events; why not deduplicate solely by `orderId`?
14. How does `aggregateVersion` differ from KV CAS?
15. Is Kafka partition ordering the same as global ordering?
16. Which failures/attacks do webhook signatures and timestamps prevent?
17. Does a payment HTTP timeout mean the provider did not capture funds?
18. How does saga compensation differ from ACID rollback?
19. How can outbox/inbox TTLs break recovery?
20. Does Couchbase durability guarantee consumer execution?
21. Do Kafka producer transactions automatically enlist Couchbase?
22. Which sources must reconciliation compare?
23. What test proves the `ACK→SENT` crash window is handled safely?
24. How can a retry storm impact OLTP workloads?

## 49. Official Documentation and Version Alignment

- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): `cluster.transactions().run`, `ctx.get/insert/replace`, lambda retries, and errors.
- [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): ambiguous vs. unambiguous timeouts, idempotency, retries.
- [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): durability levels, failovers, and ambiguous writes.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): Query Service, GSI freshness, and `REQUEST_PLUS`.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes for outbox polling.
- [Couchbase Kafka Connector — Introduction](https://docs.couchbase.com/kafka-connector/current/index.html): DCP source and sink.
- [Couchbase Kafka Connector — Delivery Guarantees](https://docs.couchbase.com/kafka-connector/current/delivery-guarantees.html): at-least-once latest-version, rewinds, vBucket ordering, and TTL deletions.
- [Couchbase Server — Eventing Service](https://docs.couchbase.com/server/current/learn/services-and-indexes/services/eventing-service.html): mutation-driven handlers and timers.
- [Couchbase Server — Eventing Terminology](https://docs.couchbase.com/server/current/eventing/eventing-Terminologies.html): `OnUpdate`/`OnDelete` and coalescing.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS, expiry, and mutations.
- [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): entities, converters, optimistic locking.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): lower-level Spring mapping.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener`.

**Version note:** This lesson illustrates Couchbase Java SDK **3.x**, compatible Spring Data Couchbase, and a properly configured Kafka Connector. Transaction APIs, Spring integration, Eventing/CDC, GSIs, durability, and delivery semantics depend on Server, SDK, and Connector versions and editions. Compile and test against real clusters and brokers to verify fault behavior and security contracts before production. This STEP 4 draft **does not replace STEP 6 Content QA**.

> **Key takeaway:** Coordinating databases and external events is a **two-transaction-boundary problem**. Commit **domain + outbox in one Couchbase transaction**, relay **at-least-once** with retries and leases, process consumers with **transactional inbox/idempotency**, enforce aggregate ordering, and reconcile after crashes or restores. Neither CAS, durability, broker ACKs, nor `@Transactional` creates end-to-end exactly-once semantics on its own.
