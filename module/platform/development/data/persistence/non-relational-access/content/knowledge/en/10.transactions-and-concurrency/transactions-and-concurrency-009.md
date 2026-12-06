# Outbox, Compensation Workflows, and Coordination When Updating Multiple Stores

## 1. The Problem: One Business Action, Multiple Places Must Change

Suppose a Java application handles an order payment request. The system uses:

- **MongoDB:** stores orders and authoritative state.
- **Redis:** caches order status for fast lookup screens.
- **Cassandra:** stores an event timeline for analytical workflows.
- **Neo4j:** stores customer–product relationships for recommendations.
- **Payment and inventory services:** independent systems with their own decision authority.

When an order is confirmed, multiple places need to know about the change. Yet sequentially calling five APIs or database commands from one Java method **does not turn them into a single transaction**.

~~~java
// Anti-pattern: NOT atomic across multiple systems.
orderStore.markPaid(orderId);      // MongoDB: succeeds
cache.putPaid(orderId);            // Redis: may fail
timeline.appendPaid(orderId);      // Cassandra: may fail
graph.recordPurchase(orderId);     // Neo4j: may fail
~~~

If MongoDB already committed while Redis timed out, returning an HTTP error does not make MongoDB roll back automatically. If you retry everything from the beginning, the payment charge or event write may happen twice.

In the **Transactions and Concurrency** chapter of module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, this lesson focuses on two distinct yet frequently combined solutions:

1. **Transactional outbox:** keeps **the intent to emit an event** inside the same transaction as the authoritative source change, so a relay can recoverably send the event after commit.
2. **Sagas and compensation workflows:** coordinate **multiple local transactions** across services with separate ownership, defining the next step and what to do when a step fails.

You will learn exact boundaries, Java examples with MongoDB/Spring, how to update projections into Redis/Cassandra/Neo4j, concurrency control, retries, idempotency, timeouts, and operational observability. **The goal is not to make vague "exactly once" promises**, but to design verifiable behavior when commands or messages are duplicated, delayed, drop responses, or arrive out of order.

## 2. What Is Not Guaranteed by a Local Transaction?

### 2.1. Distinguishing Four Concepts

| Concept | Guarantee or goal | What it does not mean |
|---|---|---|
| **Local transaction** | A set of operations commits/rolls back within a single supporting storage engine | All calls to other stores automatically commit together |
| **Transactional outbox** | Source change and event description record are persisted in the same transaction | The broker has already received the event at source commit time |
| **Idempotent consumer** | Receiving the same event again produces no unintended side effects | The broker never delivers duplicate events |
| **Saga/compensation** | Coordinates local business steps and conditional compensating actions | Physically reverting the entire system as if no transaction ever happened |

**Atomicity**, **isolation**, **durability**, and **read consistency** are also distinct properties. For example, a valid MongoDB transaction does not guarantee Redis is updated; reading from MongoDB secondaries still follows read concern/read preference rules. In Cassandra, `BATCH` or LWT has a different scope from MongoDB transactions; in Neo4j, graph transactions do not cover sending emails or external payments.

### 2.2. Failure Scenarios of Dual Writes

Suppose Java both modifies `orders` and publishes a message to a broker:

| Execution order | Failure point | Consequence |
|---|---|---|
| Write DB then publish | DB commits, process crashes before publish | New state exists, yet **no event** exists to update projections |
| Publish then write DB | Message reaches consumer, DB write fails | Readers see an event for an **uncommitted** change |
| Write DB, publish, return HTTP | Broker receives event, ACK is lost | Producer does not know it sent; retry may emit a **duplicate event** |
| Write multiple DBs sequentially | First store commits, later store times out | State is **out of sync**; Java exception rollback has no cross-store effect |

None of these gaps can be fixed by switching APIs from synchronous to `CompletableFuture` or Reactor `Mono`. Changing the I/O model alters how you wait for or compose calls, not commit boundaries.

~~~mermaid
sequenceDiagram
    participant API as Java Service
    participant DB as MongoDB
    participant B as Broker
    API->>DB: Commit order = PAID
    DB-->>API: Success
    Note over API: Process crashes here
    API--xB: Cannot publish OrderPaid
    Note over DB,B: DB changed, broker unaware
~~~

## 3. Transactional Outbox: Persisting the Change and Event Intent Together

**Transactional outbox** adds an `outbox` table/collection inside **the same transaction-capable source as the business data**. One command updates the order and inserts an outbox record **in a single local transaction**.

~~~mermaid
flowchart LR
    CMD["Java command handler"] --> TX["Source transaction"]
    TX --> O[("MongoDB orders")]
    TX --> X[("MongoDB outbox")]
    X --> RELAY["Outbox relay / CDC"]
    RELAY --> BROKER["Event broker"]
    BROKER --> R[("Redis summary")]
    BROKER --> C[("Cassandra timeline")]
    BROKER --> G[("Neo4j projection")]
~~~

When the transaction **commits**, both exist simultaneously:

- The new state at the source, e.g., `Order.status=PAID`, `version=8`.
- The `OrderStatusChanged` record in the outbox, holding enough information for another process to publish later.

When the transaction **rolls back**, neither appears as a committed change. That is the outbox's primary guarantee.

**Outbox does not create a distributed transaction between the source and broker.** The relay can still publish duplicates after the broker receives the message but before the outbox record is marked sent. Therefore, receivers must handle **at-least-once delivery and idempotency**.

### 3.1. Fields of an Outbox Record

~~~json
{
  "_id": "evt-01JABC",
  "eventType": "OrderStatusChanged",
  "eventSchemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "O-42",
  "aggregateVersion": 8,
  "commandId": "cmd-77",
  "occurredAt": "2026-11-29T09:00:00Z",
  "payload": {
    "orderId": "O-42",
    "status": "PAID",
    "version": 8
  },
  "deliveryStatus": "PENDING",
  "attempts": 0
}
~~~

Fields to consider:

| Field | Purpose | Notes |
|---|---|---|
| `_id` / `eventId` | Stable event identity for deduplication | Never generate a new ID on relay retries |
| `commandId` | Correlates business command with event | Should have uniqueness policy for sensitive commands |
| `aggregateId` | Partitioning and per-order processing | Do not use this ID as a secret |
| `aggregateVersion` | Ordering within **one aggregate** | Not a global timestamp or system-wide total order |
| `eventType`, `eventSchemaVersion` | Tells consumers how to parse payload | Establish schema compatibility rules before changing |
| `payload` | Minimal data needed by projections | Avoid embedding unnecessary sensitive info/PII |
| `deliveryStatus`, `attempts` | Relay coordination, retries, tracking | Leases/locks prevent multiple relays from racing indefinitely |

This is an **illustrative schema**; your broker and database may need extra metadata like `traceId`, `tenantId`, `partitionKey`, `leaseOwner`, `leaseUntil`, `publishedAt`. Never put tokens, passwords, private keys, or full personal dossiers into events.

### 3.2. Events Should Describe What Actually Happened

A post-commit event like `OrderPaid` means **the order status was confirmed by the authoritative source under its policies**. It must not implicitly promise `RedisSynced`, `TimelineStored`, or `GraphUpdated` if those steps have not happened yet.

Distinguish:

- **Command:** `PayOrder` – request for action; may be rejected.
- **Domain event:** `OrderPaid` – fact accepted by the source.
- **Integration event:** externally published message with a versioned contract/schema.
- **Projection:** read-optimized copy, which may be lagging.

A command may produce multiple events, or a domain event may map to an integration event. Never use event names as a substitute for explicit guarantees about commit timing and consistency levels.

## 4. Java Example: MongoDB Transaction Writing State and Outbox

Assume `orders` is a collection with `_id`, `status`, and `version`. Spring Data MongoDB configures a **`MongoTransactionManager`** alongside `MongoTemplate`; the MongoDB environment must support transactions with an appropriate topology.

The snippet below uses `TransactionTemplate` to make the transaction boundary explicit:

~~~java
import com.mongodb.client.result.UpdateResult;
import java.time.Instant;
import java.util.Date;
import java.util.Objects;
import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.transaction.support.TransactionTemplate;

record OrderReceipt(String orderId, String status,
                    long version, String eventId) {}

final class MongoOrderCommandService {
    private final MongoTemplate mongo;
    private final TransactionTemplate transactions;

    MongoOrderCommandService(
        MongoTemplate mongo, TransactionTemplate transactions
    ) {
        this.mongo = mongo;
        this.transactions = transactions;
    }

    OrderReceipt markPaid(
        String orderId, long expectedVersion, String commandId
    ) {
        // commandId must keep a stable identity across retries.
        return Objects.requireNonNull(transactions.execute(status -> {
            Query predicate = Query.query(
                Criteria.where("_id").is(orderId)
                    .and("version").is(expectedVersion)
                    .and("status").is("PENDING")
            );
            Update change = new Update()
                .set("status", "PAID")
                .inc("version", 1);

            UpdateResult updated = mongo.updateFirst(
                predicate, change, "orders"
            );
            if (updated.getMatchedCount() != 1L) {
                // Throw to trigger transaction rollback.
                throw new IllegalStateException(
                    "Order absent, status invalid or version conflict"
                );
            }

            long newVersion = expectedVersion + 1;
            // Illustratively uses commandId as eventId to support deduplication.
            Document event = new Document("_id", commandId)
                .append("eventType", "OrderStatusChanged")
                .append("eventSchemaVersion", 1)
                .append("aggregateId", orderId)
                .append("aggregateVersion", newVersion)
                .append("commandId", commandId)
                .append("occurredAt", Date.from(Instant.now()))
                .append("deliveryStatus", "PENDING")
                .append("attempts", 0)
                .append("payload", new Document("orderId", orderId)
                    .append("status", "PAID")
                    .append("version", newVersion));

            mongo.insert(event, "outbox");
            return new OrderReceipt(
                orderId, "PAID", newVersion, commandId
            );
        }));
    }
}
~~~

**Limits to understand before using in production:**

1. `MongoTemplate` and `TransactionTemplate` must share **the same MongoDB transaction manager/session**. Misconfiguration can make the two commands commit independently; seeing an annotation or variable name does not prove the transaction is active.
2. Here the transaction covers **two collections inside MongoDB**: `orders` and `outbox`. Redis/Cassandra/Neo4j and the broker are not in this transaction.
3. `commandId` must be generated upfront by the client/service and **preserved** across retries. Unique `outbox._id` prevents committing two events with the same ID; on a resent command, the application must **look up the processed command state** to return the prior outcome instead of throwing an ambiguous conflict.
4. The example throws `IllegalStateException` for 404/409 to demonstrate rollback; real applications should distinguish **NOT_FOUND, INVALID_TRANSITION, VERSION_CONFLICT, and UNKNOWN_OUTCOME**.
5. If commit times out or the driver throws an **unknown commit result** error, never conclude "not written." Retry per transaction driver semantics and/or look up `commandId`.
6. An update and outbox insert committing together **does not prove** any external callback succeeded. Never send emails or charge cards inside a retryable transaction.

When using `@Transactional` instead of `TransactionTemplate`, the same conditions apply: proxy/method boundaries, selected transaction manager, and avoiding async subscriptions that detach from the transaction context.

### 4.1. Required Indexes

- `orders._id` is the unique identifier; `version` and `status` sit in the CAS predicate protecting transitions.
- `outbox._id` is unique, protecting event/command IDs within the defined scope.
- A relay query index might cover `deliveryStatus, nextAttemptAt, occurredAt`; **choose exact index field order only after finalizing the relay's exact predicate and sort**.
- If command lookup is needed, add a unique constraint/index on `commandId` scoped appropriately with `tenantId`. Do not assume global uniqueness if command IDs are only unique per tenant.

**Do not attach a TTL index to delete outbox items immediately after marking sent** without checking retention policies, replay needs, auditing, and consumer speed. Outboxes can grow fast: plan storage, cleanup, and access controls accordingly.

## 5. Outbox Relay: From Durable Record to Broker

The relay is responsible for reading unsent events from the outbox, publishing them to the broker or target service, and marking progress.

~~~mermaid
sequenceDiagram
    participant TX as MongoDB outbox
    participant R as Relay
    participant B as Broker
    participant C as Consumer
    R->>TX: Claim event e8 (lease)
    TX-->>R: e8
    R->>B: Publish e8, key=Order/O-42
    B-->>R: ACK
    R->>TX: Mark published
    B->>C: Deliver e8
    C->>C: Idempotent apply / ack
~~~

**Order and acknowledgment points matter:** the relay should treat an event as published only after a **clear, meaningful ACK** from the broker. Yet if the broker persisted the event and the ACK was lost before reaching the relay, the relay must resend; hence consumers must tolerate duplicates.

### 5.1. Polling, CDC, and Log Tailing

| Approach | Mechanism | Pros | What must be managed |
|---|---|---|---|
| **Polling publisher** | Periodically queries pending outbox items, claims/leases, publishes, updates status | Easy to understand; proactive batching and retries | Poll interval, indexes, leases, contention, backlog, ordering |
| **CDC/log-based relay** | Tails outbox changes from change stream/oplog/WAL where supported | Reduces polling and follows commit log closely | Resume tokens/offsets, log retention limits, restarts, duplicate events, connector security |
| **Hybrid** | CDC for low latency; polling/reconciliation to catch gaps | Increases resilience | Preventing both paths from scrambling order or duplicating outside contract |

With MongoDB, **change streams** can deliver post-commit changes on supported topologies. However, a change stream is **not** an infinitely durable message queue: manage resume tokens, oplog retention windows, slow-consumer incidents, and replay/backfills. When a resume window expires, you need a source outbox scan fallback if the architecture requires it.

### 5.2. Claim/Lease When Multiple Relays Run Concurrently

A production relay typically tracks state:

~~~text
PENDING -> IN_FLIGHT (leaseOwner, leaseUntil)
IN_FLIGHT -> PUBLISHED (after broker ACK)
IN_FLIGHT -> PENDING/RETRY (failure with backoff)
IN_FLIGHT (lease expired) -> reclaimable
~~~

**Claiming** must be an atomic conditional operation at the source (e.g., `findOneAndUpdate`/find-and-modify), not an unlocked "SELECT pending → process → UPDATE" where multiple relays grab the same rows. Include a lease ownership token so an expired worker **cannot overwrite the status** of a new worker.

~~~text
for each claimed event with lease token:
    try:
        publish(event, partitionKey=aggregateId)
        wait for broker's durable acknowledgement
        markPublishedIfLeaseStillOwned(eventId, leaseToken)
    catch retryableError:
        record failure and schedule bounded exponential backoff
    catch permanentError:
        quarantine / alert / resolve explicitly
~~~

This is **design pseudocode**, not a library API. A lease can expire mid-publish, causing two relays to emit the same event; consumer-side idempotency remains mandatory.

### 5.3. Preserving Per-Aggregate Ordering

Suppose one order emits `OrderCreated(v1)`, `OrderPaid(v2)`, `OrderShipped(v3)`. If the relay publishes `v3` before `v2`, a "latest state" read model can use the version to **avoid regressing to stale data**, while the timeline needs all three events semantically intact.

To protect order where needed:

- Write `aggregateVersion` at the source in the same transaction.
- Use `aggregateId` as the partition key for brokers guaranteeing ordering **within a single partition**.
- Structure the relay to avoid concurrently publishing multiple versions of the same aggregate in arbitrary order.
- Have consumers detect **gaps** (`v1` then `v3` when `v2` is expected) with policies for waiting, reloading snapshots, or reconciliation.

**There is no global total order** merely because each aggregate has a version. If an invariant spans two orders, two customers, or two warehouses, you need a stronger coordination mechanism rather than comparing versions across different aggregates.

## 6. Consumers: Delivered At-Least-Once, Yet Applying Effects Properly

Downstream of the relay sit independent consumers:

- **Redis:** updates `order:O-42:summary` or evicts/invalidates the cache key.
- **Cassandra:** writes events into a timeline keyed by partition and time, using `eventId` to avoid duplicate rows.
- **Neo4j:** updates purchase relationships from the event, with proper constraints/transactions.

If a consumer finishes processing and dies **before ACKing** the broker, the same event may be redelivered. Thus:

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant P as Projection DB
    B->>C: Deliver e8
    C->>P: Apply e8 atomically or deduplicate
    P-->>C: Success
    Note over C: Consumer crashes before ACK
    B->>C: Redeliver e8
    C->>P: Detect already applied / ignore safely
    P-->>C: No additional business effect
    C->>B: ACK
~~~

### 6.1. Current State and Timelines Have Different Policies

A **latest-state projection** tracks `sourceVersion`: apply only newer events for the same aggregate. Event v7 arriving after v8 must not downgrade state back to v7.

An **event timeline** retains every valid event by `eventId` and logical order; you cannot drop event v7 merely because v8 was already seen if audits require all steps. Deduplicate by event ID, handle version gaps, and reconcile.

| Target | Deduplication identity | Handling out-of-order events | Suitable operation |
|---|---|---|---|
| Redis latest state | Aggregate key + `sourceVersion` | Accept only newer versions atomically | Lua script or CAS within Redis scope |
| Cassandra timeline | `eventId` or uniquely defined event key | Store history and check gaps/versions per design | Event primary key; LWT when conditional insert is truly required |
| Neo4j graph projection | Unique event marker + constraint | Compute relationship state per version/semantics | Graph transaction and anti-duplication constraints |
| Email sender | Notification ID / event ID | Avoid duplicate emails where possible; external confirmations may be uncertain | Provider-side idempotency or record intent and send status |

**Merely writing a `processed(eventId)` marker and then executing the effect outside a transaction** is insufficient: crashing between marker and effect marks the event done without applying it. When marker and effect live in **the same transaction-capable store**, write both in the same transaction. If the effect lives in an external system, use a protocol handling unknown outcomes and reconciliation.

### 6.2. Redis Latest-State With Lua

Suppose a Redis Hash holds `status` and `sourceVersion`. The script below checks and updates **within the same server command**:

~~~lua
-- KEYS[1] = "order:O-42:summary"
-- ARGV[1] = newVersion, ARGV[2] = newStatus
local old = redis.call('HGET', KEYS[1], 'sourceVersion')
local incoming = tonumber(ARGV[1])
if incoming == nil then
    return redis.error_reply('invalid version')
end
if old ~= false and tonumber(old) >= incoming then
    return 0
end
redis.call('HSET', KEYS[1],
    'sourceVersion', ARGV[1],
    'status', ARGV[2])
return 1
~~~

For valid version numbers, duplicates or stale events do not overwrite the projection. This example fits **latest state**, not history. If the cache has a TTL, align TTL updates with this operation (e.g., add `EXPIRE` inside the script); if keys can be evicted, consumers must have a path to reload from source/replay.

Redis scripts are atomic **within eligible Redis execution scope** and do not participate in transactions with MongoDB, Cassandra, or Neo4j. Redis Cluster enforces key-slot rules if a script accesses multiple keys.

### 6.3. Cassandra: Idempotency by Event ID

To store a timeline, you might design the key as:

~~~sql
CREATE TABLE order_events_by_order (
    order_id text,
    event_id text,
    source_version bigint,
    event_type text,
    occurred_at timestamp,
    PRIMARY KEY ((order_id), event_id)
);
~~~

With this schema, a fixed `event_id` under **the same `order_id`** identifies a single row; re-writing the same ID acts as an upsert onto the same row when data is identical. However, if you must **distinguish "event already existed" before triggering another side effect**, or strictly guard an invariant, consider `INSERT ... IF NOT EXISTS` (LWT) per its cost and scope.

Designing a chronological timeline requires revisiting the **clustering key**: the table above prioritizes deduplication/lookup by event ID, **not time-ordered pagination**. A separate `order_events_by_time` table or materialized projection may be needed. When writing to two Cassandra tables, do not assume they form a general ACID transaction; control event replay and reconciliation.

**Never use Cassandra counters for "count once" effects** just because a message carries an event ID: retrying a counter increment can double-count. You need source-side idempotency or aggregation from unique events.

### 6.4. Neo4j: Marker and Graph Change in One Transaction

If a consumer creates `(:Customer)-[:BOUGHT]->(:Product)` relationships, it must track whether `OrderPaid` was already processed and guard against concurrent execution. Common pattern:

1. Create uniqueness constraints for `ProcessedEvent.id`, `Customer.id`, `Product.id`.
2. Within **one Neo4j transaction**, check/claim the event ID; if a completed marker exists, skip.
3. Update/create relationships by business keys and version; write the marker alongside the effects **in the same transaction**.
4. Commit before ACKing the broker.

If two consumers race on the same event, uniqueness constraints and transaction/locking force one to succeed while the other sees the processed state or retries/conflicts cleanly. `MERGE` alone **does not prove** end-to-end exactly-once, especially when relationships and markers involve multiple conditions.

## 7. Outbox Does Not Solve Every Multi-Place Update: When Do You Need a Saga?

**Outbox** ensures you do not lose the intent to publish a committed source change. It fits cleanly when Redis/Cassandra/Neo4j are **projections** that can update asynchronously.

Yet when multiple components **each hold independent business decision authority**, such as:

- Inventory Service must reserve stock.
- Payment Service must approve or decline payment authorization.
- Shipping Service must accept a shipment request.
- Order Service may confirm the order only if required conditions succeed.

Then a local transaction in Order Service cannot force Payment Service and Inventory Service to commit together. A **Saga** is a coordinated sequence of **local transactions** with persisted progress and compensation/forward-recovery strategies on failure.

### 7.1. Order Placement Saga Example

~~~mermaid
flowchart TD
    A["Create order PENDING"] --> B["Reserve inventory"]
    B --> C{"Stock reserved?"}
    C -- "No" --> X["Reject order"]
    C -- "Yes" --> D["Authorize payment"]
    D --> E{"Payment authorized?"}
    E -- "No" --> F["Release reservation"]
    F --> G["Cancel order"]
    E -- "Yes" --> H["Confirm order"]
    H --> I["Outbox: OrderConfirmed"]
    I --> J["Update cache/timeline/graph eventually"]
~~~

These steps are illustrative, not a mandatory sequence for all payment systems. You may need **authorize → capture** or reserve before/after depending on risk models. Every step needs a unique ID, timeout, state tracking, confirmation check, and failure compensation behavior.

**A saga does not hold database transactions open across network calls.** Instead, it commits each step locally, persists progress, and survives a full Java process restart partway through.

### 7.2. Compensation Is Not ACID Rollback

| Completed action | Possible compensation | Why it is not instant rollback |
|---|---|---|
| Reserved 2 items | Release the exact active reservation ID | Reservation may have expired or moved to shipping |
| Payment authorization | Void/release authorization | Provider has processing latency and pending states |
| Captured payment | Refund per policy | Refunds take time, incur fees, and leave audit trails; customer may still see original charge |
| Created shipment | Cancel shipment if not handed over | Once handed to carrier, may require a return workflow |
| Sent email | Send correction notice | Cannot "unsend" an email the recipient already read |
| Wrote event to audit timeline | Append an adjustment event | Must not erase history of real past business actions |

Compensation must be defined in **business terms**, not as a symmetric `DELETE` undoing an `INSERT`. A step may be **irreversible**, requiring **forward recovery**: continuing forward or resolving manually instead of trying to rewind to the initial state.

## 8. Orchestration or Choreography?

Two common coordination styles:

**Orchestration:** an **orchestrator** holds workflow state, sends commands to services, and processes replies/events to decide the next step.

**Choreography:** services react to events; no single central coordinator holds the entire flow in one state machine.

### 8.1. Comparison

| Criterion | Orchestration | Choreography |
|---|---|---|
| Knows the next step | Orchestrator | Event/consumer conventions across services |
| Workflow observability | More centralized, with workflow ID and step status | Requires tracing/correlation across multiple services |
| Complex flows, multi-step compensation | Easier to express ordering, timeouts, and compensation policies | Easily degrades into hard-to-follow event chains |
| Coupling | Services depend on command contracts; orchestrator knows workflow | Services depend on event contracts and emission timing |
| Evolvability | Central workflow edits, though orchestrator can grow large | Services remain relatively autonomous; event contract changes ripple |
| Coordination failure | Needs durable state, retries, and orchestrator HA | Needs all consumers durable, zero dropped events, loop prevention, and ordering controls |

Neither is universally superior. For payment–inventory flows with multi-branch compensation, **orchestration is usually easier to audit and recover**. For an `OrderPaid` event simply fanning out to independent projections, **choreography via integration events** is often more natural.

### 8.2. When Choreography Turns Into "Implicit Orchestration"

Example:

~~~text
OrderCreated
  -> InventoryReserved
     -> PaymentAuthorized
        -> ShipmentCreated
           -> OrderConfirmed
~~~

If every service must react to everything and infer the next step, adding a fraud-check step impacts many consumers. Reaction loops and retries can trigger **event storms** without correlation IDs and state-transition guards.

A durable orchestrator can be built with a workflow store table or an appropriate workflow engine. Either way, **authoritative ownership of each step** remains in the domain service; the orchestrator must never reach directly into every service's internal database to bypass APIs/contracts.

## 9. Designing a Concurrency-Safe Saga State Machine

### 9.1. State Must Be Persisted Durably

An order saga record might store:

~~~json
{
  "sagaId": "saga-O-42",
  "orderId": "O-42",
  "state": "PAYMENT_AUTHORIZATION_PENDING",
  "version": 5,
  "inventoryReservationId": "res-42",
  "paymentCommandId": "pay-O-42-v1",
  "deadlineAt": "2026-11-29T09:05:00Z",
  "lastCompletedStep": "RESERVE_INVENTORY",
  "nextRetryAt": "2026-11-29T09:02:00Z"
}
~~~

Distinguish:

- **Workflow ID / saga ID:** one workflow instance.
- **Command ID:** stable identity for a side-effecting call, preserved across retries.
- **Event ID:** identity of a message emitted from a committed step.
- **Aggregate version:** protects order state and update order.
- **Step attempt:** retry counter for monitoring/backoff, **not a new payment**.

### 9.2. State Transition Rules

| Current state | Signal | Next state | Action |
|---|---|---|---|
| `PENDING` | `InventoryReserved` | `PAYMENT_PENDING` | Send `AuthorizePayment` with fixed command ID |
| `PENDING` | `InventoryRejected` | `CANCELLING` | Conditionally cancel order |
| `PAYMENT_PENDING` | `PaymentAuthorized` | `CONFIRMING` | Confirm order |
| `PAYMENT_PENDING` | `PaymentRejected` | `RELEASING` | Release exact reservation ID |
| `CONFIRMING` | `OrderConfirmed` | `COMPLETED` | Finish workflow, emit integration event |
| `RELEASING` | `InventoryReleased` | `CANCELLED` | Finish compensation |

Every transition needs a **guard**: duplicate, expired, or foreign-workflow events must never regress state. Use CAS/optimistic locking on `saga.version` or per-`sagaId` serialization so two workers cannot advance the workflow concurrently. Out-of-order events can be parked/awaited/reconciled instead of blindly applied.

### 9.3. Compensation Must Also Be Idempotent

Suppose `ReleaseInventory(res-42)` freed the stock, yet the ACK back to the orchestrator was lost. Retrying must **not release extra inventory**. Inventory Service must accept `reservationId`, check state, and return a consistent result on duplicate calls.

Similarly, a payment provider may return `PENDING` after a timeout; the orchestrator must **query status by provider idempotency key/reference** before deciding to void/refund or start a new charge.

## 10. Java Example: Ports and Orchestrator Describing a Saga

Separate business decisions from HTTP/event transport:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletionStage;

record SagaId(String value) {}
record ReservationId(String value) {}
record PaymentReference(String value) {}

enum OrderSagaState {
    PENDING, INVENTORY_RESERVED, PAYMENT_PENDING,
    CONFIRMING, COMPLETED, RELEASING, CANCELLED, MANUAL_REVIEW
}

record OrderSaga(
    SagaId id,
    String orderId,
    OrderSagaState state,
    long version,
    Optional<ReservationId> reservation,
    Optional<PaymentReference> payment
) {}

interface SagaStore {
    Optional<OrderSaga> load(SagaId id);

    // Modify state only if expectedVersion still holds.
    boolean compareAndSet(OrderSaga next, long expectedVersion);
}

interface InventoryPort {
    CompletionStage<ReservationId> reserve(
        String orderId, String reservationCommandId
    );
    CompletionStage<Void> release(
        ReservationId reservationId, String releaseCommandId
    );
}

interface PaymentPort {
    CompletionStage<PaymentReference> authorize(
        String orderId, String paymentCommandId
    );
    CompletionStage<Void> voidAuthorization(
        PaymentReference reference, String voidCommandId
    );
}
~~~

These are **illustrative contracts**, not a complete orchestrator. Even though `CompletionStage` models async I/O, the code still requires a **durable workflow store** and post-restart recovery. When using event-driven commands, outbound orchestrator commands can also use a **workflow-store outbox** to avoid the bug where "state transitioned yet the command was never sent."

### 10.1. Organizing a Durable Step

A step like "inventory reserved, now authorize payment" should be coordinated by:

~~~text
1. Load saga, verify state is INVENTORY_RESERVED.
2. Within local transaction of saga store:
     - CAS state -> PAYMENT_PENDING, version + 1.
     - Insert outbox command AuthorizePayment with fixed paymentCommandId.
3. Commit.
4. Relay publishes command from outbox.
5. Payment Service idempotently processes command, saves outcome and event.
6. Orchestrator receives event with sagaId + commandId, checks guard, and
   moves state to CONFIRMING or RELEASING.
~~~

If the process dies after step 3, the outbox still ensures the command gets emitted. If the command publishes twice, Payment Service deduplicates. If two orchestrator workers race, CAS prevents out-of-order transitions; the losing worker reloads the saga and re-evaluates.

### 10.2. Do Not Block the Event Loop With Synchronous Calls

In Java, a command handler can use Spring MVC with **synchronous** MongoDB transactions while the relay uses an async client. Alternatively, the system can use Reactor/WebFlux and reactive drivers where compatible transaction support exists.

**Async/reactive does not change cross-store atomicity.** If using WebFlux while an adapter remains blocking, isolate blocking work on proper schedulers/drivers and bound concurrency; never call `.block()` on an event loop to "wait until committed." Workflow durability comes from **transactions and persisted state**, not an in-RAM callback.

## 11. Which Errors Need Retry, Compensation, or Manual Intervention?

Not every error should be treated alike:

| Failure category | Examples | Handling |
|---|---|---|
| **Transient infrastructure** | Brief timeout, dropped connection, leader switch | Bounded retry + backoff/jitter if idempotent or keyed by command ID |
| **Business rejection** | Out of stock, card declined | Transition to valid rejection state, trigger appropriate compensation |
| **Unknown outcome** | Provider received payment yet ACK lost | Query by idempotency/reference, reconcile; never immediately charge anew |
| **Permanent configuration** | Wrong credentials, incompatible event schema | Stop infinite retries, alert, fix config/schema |
| **Poison event** | Corrupt payload, undeserializable | Quarantine/DLQ with restricted access, fix and replay under control |
| **Compensation failed** | Payment void API down | Keep saga in waiting/compensating state, retry or manual review |
| **Irreversible step** | Goods delivered, funds settled | Forward recovery, refund/return workflow, audit trail |

**Do not equate HTTP errors with actual command failure.** HTTP 504 can happen after downstream already committed. A saga needs `UNKNOWN` or `PENDING_RECONCILIATION` instead of assuming "not executed."

### 11.1. Bounded Retries and Overall Deadlines

Three retries with a 5-second timeout each can stall a workflow for at least 15 seconds excluding backoff, while an inventory reservation might expire in 10 seconds. Establish **domain-aligned deadlines**, per-step timeouts, and bounded retries.

For retries:

- Classify retryable errors; permission, schema, and business rejections must not be retried like network errors.
- Use **exponential backoff with jitter**, capping attempt count and total duration.
- Include overload controls: **circuit breakers, rate limiting, bounded concurrency**.
- Preserve the command ID; minting a new ID each attempt destroys duplicate protection.
- Once thresholds exhaust, move to pending/manual review or DLQ per policy.

### 11.2. Compensation Must Inspect Current State

Before compensating, ask:

1. Did the original step definitely succeed, or is it still **unknown**?
2. Was the effect already compensated earlier?
3. Did a newer business action already consume the original step's output (shipped, captured)?
4. Does the compensating action carry its own conditions and idempotency key?
5. If compensation fails too, who owns retry/reconciliation and when does it escalate to manual?

**Never automatically delete audit data** to "roll back" a saga. Record corrective states/events and preserve controlled audit trails.

## 12. Contention and Ordering: Multiple Commands Reaching One Aggregate

### 12.1. Example: Payment and Cancellation Arriving Together

~~~mermaid
sequenceDiagram
    participant P as Pay handler
    participant O as Order source
    participant C as Cancel handler
    P->>O: Update WHERE status=PENDING AND version=7
    C->>O: Update WHERE status=PENDING AND version=7
    O-->>P: APPLIED -> version=8
    O-->>C: CONFLICT (matchedCount=0)
    Note over C,O: Reload and handle per post-payment rules
~~~

When all writers enforce **CAS/version and transition guards**, only one command wins a given version. The losing writer must reload and decide again per business rules. An application lock or Redis key cannot substitute for source constraints during failovers, clock skew, or lock expiration.

### 12.2. Orchestrator Handling Duplicate and Out-of-Order Events

For example, `InventoryReserved` arrives after `OrderCancelled`:

- Never automatically transition `CANCELLED → PAYMENT_PENDING`.
- Check `sagaId`, `commandId`, emitter, expected step, and version.
- If the reservation actually succeeded while the saga canceled, **release the reservation** as proper compensation instead of dropping the event and leaving inventory stranded.
- When two sagas compete for stock, Inventory Service must enforce the invariant at **inventory's authoritative store**, never relying on event ordering inside Order Service.

### 12.3. Bounded Concurrency

A broker can deliver thousands of events while Cassandra is slow. Relays and consumers must enforce:

- **In-flight caps**, connection pools, and batch sizes.
- Backpressure or durable backlogs rather than unbounded RAM buffers.
- Partitioning by `aggregateId` when per-aggregate order matters.
- Monitoring lag, oldest pending age, redeliveries, and queue growth.

`Flux.flatMap(..., concurrency=16)` bounds only **inner publishers of that pipeline**, without constraining upstream brokers or downstream databases. In event-driven systems, ACKs/offsets must advance **only after side effects are confirmed** per contract.

## 13. When to Use Transactions, Outbox, Sagas, or Two-Phase Commit?

~~~mermaid
flowchart TD
    A["A business change"] --> B{"All invariants in one store with suitable transactions?"}
    B -- "Yes" --> C["Local transaction or atomic conditional write"]
    B -- "No" --> D{"Remaining targets are only caches / read projections?"}
    D -- "Yes" --> E["Source transaction + outbox + idempotent consumers"]
    D -- "No" --> F{"Multiple services with independent decision authority?"}
    F -- "Yes" --> G["Saga: orchestration or choreography"]
    F -- "No" --> H["Revisit ownership and architecture"]
    G --> I["Local transactions + outboxes + compensation"]
    E --> J["Lag SLOs, replay, reconciliation"]
    C --> K["Test concurrency, failure, durability"]
    H --> K
    I --> K
    J --> K
~~~

**Two-phase commit (2PC)** is a distributed transaction protocol with a coordinator and protocol-capable participants. In theory it achieves coordinated commits, yet increases complexity, introduces blocking/availability trade-offs, and requires shared infrastructure support. **Never assume MongoDB + Redis + Cassandra + Neo4j + a payment provider share a working 2PC protocol merely because all have Java drivers.**

In most microservices and polyglot persistence architectures:

- Use **local transactions** when data can live in the same source.
- Use **outbox** when you must reliably emit information about committed changes.
- Use **sagas** when services maintain independent local state and decisions.
- Use **reconciliation** for prolonged failures, unknown outcomes, or cases where retries alone cannot ensure completeness.

Sagas typically **use an outbox inside each participant**, rather than competing with outbox. Outbox solves "events/commands can be lost between DB and broker"; sagas solve "how a workflow spanning multiple local decisions advances or compensates."

## 14. Data Consistency and User Experience

### 14.1. Never Call Eventual Consistency a Transaction

A user can pay successfully while a screen reading Redis briefly shows `PENDING`. APIs must communicate state honestly:

- Command responses return **the state/version just committed by the source** per write concern.
- Read models store **`sourceVersion`** and can support `minVersion`.
- A GET requesting `minVersion=8` returns the projection only once it reaches 8; otherwise it waits briefly or falls back to the source.
- For long-running flows, use explicit statuses like `PROCESSING`, `CONFIRMED`, `COMPENSATING`, `FAILED_MANUAL_REVIEW` rather than a bare "success/failure" boolean.

**`OrderPaid` succeeding does not mean `ShipmentCreated`.** When an entire workflow is not yet finished, distinguish **request accepted**, **local step completed**, and **saga finished**.

### 14.2. When Targets Cannot Tolerate Lag

Some decisions cannot rely on eventually consistent replicas:

- Deducting sellable stock or confirming reservations.
- Revoking sensitive access permissions.
- Confirming financial transactions or risk limits.
- Non-repeatable state transitions.

For these, keep the invariant at **an authoritative source with strong primitives/transactions**; projections remain display/lookup only. If multiple sources own separate conditions, the saga must define intermediate states and compensation instead of deciding from lagging replicas.

## 15. Security, Schema Versioning, and Data Lifecycle

Outboxes and events can retain sensitive data **longer** than intended if you focus solely on retries. Ensure:

1. **Minimize payloads:** emit IDs and essential fields rather than copying entire user dossiers.
2. **Access control:** restrict read permissions on outbox collections, broker topics, DLQs, and ops dashboards.
3. **Protect data in transit and at rest:** TLS, encryption-at-rest where required, secrets management.
4. **Schema evolution:** `eventSchemaVersion`, producer/consumer compatibility rules, and upgrade paths.
5. **Retention and deletion:** TTL/retention for outboxes, timelines, DLQs, and archives; apply personal-data deletion policies across replicas too.
6. **Safe replay:** replays must honor idempotency and separate domain events from side-effecting commands.
7. **Auditing:** retain correlation IDs, saga IDs, states, and compensation outcomes without logging passwords/tokens or sensitive payloads.

**Purging `PUBLISHED` outbox rows** does not automatically delete copies inside brokers, Cassandra timelines, or Neo4j. Design data lifecycles across all targets and verify deletion/redaction paths when business or legal rules require it.

## 16. Observability and Operations

### 16.1. Outbox Metrics

| Metric | Meaning |
|---|---|
| `outbox_pending_count` | Number of unpublished events per policy |
| `outbox_oldest_pending_age` | Longest-waiting event; catches stuck relays |
| `outbox_publish_latency_p95/p99` | Time from source commit to broker ACK |
| `outbox_publish_retry_total` | Broker errors, timeouts, retry storms |
| `outbox_lease_expired_total` | Relay crashes/expired leases or slow processing |
| `outbox_quarantine_count` | Events needing handling beyond normal retries |

### 16.2. Consumer and Saga Metrics

| Metric | Meaning |
|---|---|
| `projection_lag_p95/p99` | Delay from source event to replica update |
| `consumer_duplicate_detected_total` | Redelivery or duplicate signals |
| `consumer_backlog_oldest_age` | Whether consumers keep pace or fall behind |
| `saga_active_count` | Workflows not yet terminated |
| `saga_stuck_age` | Workflows stalled past design thresholds |
| `saga_compensation_total` | Compensations running or failing |
| `saga_manual_review_count` | Cases unable to self-recover |
| `unknown_outcome_total` | Timeouts after sending commands with unknown results |

Keep metric label sets bounded: `service`, `eventType`, `operation`, `outcome`, `step`. **Never put `orderId`, `eventId`, or `sagaId` into metric labels** due to high cardinality; keep them in access-controlled traces/logs with retention limits.

### 16.3. SLOs and Breach Actions

Example SLO: "99% of events update the Redis summary within 3 seconds of Order transaction commit." On breach:

- Pinpoint the bottleneck: source outbox write, relay claim, broker ACK, consumer, connection pool, or Redis.
- If lag rises, throttle ingestion or scale consumers carefully—**never increase retries blindly**.
- If the source supports `minVersion` reads, the API can fall back for requests needing fresh data.
- If an event is poison, move it to quarantine/DLQ with a controlled fix/replay procedure.
- When data drift is detected, run reconciliation from the authoritative source to restore read models.

## 17. Deliberate Fault Testing

A single "happy-path order placed" test does not prove outbox/saga safety. Verify final states, event IDs, side-effect counts, and post-restart recovery.

| Fault injection point | Expected guarantee |
|---|---|
| Throw before committing order + outbox | Both roll back together |
| Process dies right after MongoDB commits | Outbox remains for relay to publish after restart |
| Broker receives event, relay ACK lost | Relay may resend; consumer does not double-apply side effects |
| Consumer commits projection then dies before ACK | Redelivery does not regress version or double-increment counters |
| Relay lease expires mid-publish | New worker may send duplicate; business effect remains intact |
| Event v3 arrives before v2 | Latest state does not downgrade to v2; timeline handles gap per contract |
| Payment times out after provider authorizes | Orchestrator queries by idempotency key; does not authorize anew blindly |
| Reserve inventory succeeds, payment declines | Releases exact reservation ID, updates saga state |
| Release reservation times out | Compensation remains pending with retry/reconciliation; trail preserved |
| Two orchestrators process same saga | CAS/transition guard prevents issuing two commands with different IDs |
| Consumer stopped for hours | Backlog managed durably with replay/reconciliation |
| MongoDB/Redis/Cassandra/Neo4j node switch | Timeouts/failovers do not misclassify UNKNOWN as NOT_APPLIED |

**How to test:** in an isolated environment, inject faults/network delays, kill containers/workers at targeted points, reorder events, and create concurrency on the same order. Measure both **historical correctness** and p95/p99, backlogs, and convergence time—not merely the final value of one request.

## 18. Exercise: Building a Multi-System Order Workflow

**Context:** a Java site has Order Service on MongoDB, Inventory Service managing stock, Payment Service handling authorizations, Redis summary cache, Cassandra timeline, and Neo4j recommendations. Users may double-click pay; brokers and networks drop ACKs; consumers can process duplicates or lag.

**Practice requirements:**

1. Diagram the `PayOrder` flow from HTTP to MongoDB transaction (**order + outbox**), relay, broker, and all three projections.
2. Design event JSON containing `eventId`, `commandId`, `aggregateId`, `aggregateVersion`, `eventSchemaVersion`, and minimal payload.
3. Write a Java method updating `status=PENDING→PAID` via CAS and inserting an outbox record in the same MongoDB transaction. Explain `matchedCount=0`.
4. Describe two scenarios: process dies **before** commit vs. **after** commit but before publish. Where does the event exist?
5. Design claim leases and publish ACKs for two concurrent relays.
6. Write Redis logic accepting only newer `sourceVersion` updates; explain what to do if the cache key is evicted.
7. Contrast Cassandra **timeline** consumers with Redis **latest state** when event v3 arrives before v2.
8. Diagram a saga with `ReserveInventory → AuthorizePayment → ConfirmOrder`, plus two compensation branches for out-of-stock and payment declined.
9. Handle `AuthorizePayment` succeeding yet timing out; choose among status query, retry with the same idempotency key, or refund.
10. Design metrics/alerts to catch outbox backlogs, projection lag, and stuck sagas.

### Suggested Solution Outline

- **Order + outbox** is one local MongoDB transaction. The outbox record persists if the transaction commits, even if the Java process dies right after. The relay can republish after restart.
- **Lost broker ACK:** no mechanism in this model can both guarantee never resending and guarantee delivery; consumers must be idempotent.
- **Redis:** use CAS/scripts updating `sourceVersion` and `status` in one key. On cache miss, reload from source or controlled replay; cache is never the authority on whether an order was paid.
- **Cassandra:** timelines must keep all valid events; deduplicate by event ID and detect missing events rather than applying a "keep highest version only" rule that discards history.
- **Neo4j:** write the processed-event marker alongside graph effects inside one transaction with ID constraints; add retries for contention.
- **Saga:** each service owns its authoritative data; the orchestrator persists state and uses an outbox to send commands. Compensate with `ReleaseInventory` by reservation ID and `VoidAuthorization`/refund depending on payment state.
- **Payment timeout:** does not mean unauthorized. Query by idempotency key/reference and reconcile before issuing a new step.

**Extension challenge:** suppose shipping already created a label and handed over the parcel before a payment error was discovered. `CancelShipment` may no longer be valid. Design **forward recovery** (invoice recovery, return workflow, manual intervention) and matching saga/audit states.

## 19. Pre-Production Decision Checklist

1. **Authoritative sources:** which service/database owns each business invariant? Is anything writing directly into another service's DB?
2. **Transaction scope:** which statements commit together; are sessions/transaction managers wired properly?
3. **Outbox:** source and event written in one transaction; are event/command IDs stable and unique within scope?
4. **Relay:** atomic claims, leases, ACKs, bounded retries, replays, quarantine/logs, and retention?
5. **Ordering:** per-aggregate order or total order? Are partition keys/versions maintained?
6. **Consumers:** do markers/dedup and side effects share an atomic boundary where possible? Do they tolerate redelivery?
7. **Sagas:** durable state machine, transition guards, deadlines, correlation IDs, idempotent commands, and compensation?
8. **Unknown outcomes:** on post-send/post-commit timeouts, can you query or reconcile without duplicating effects?
9. **Read consistency:** how stale may projections get; are version/`minVersion` and fallbacks in place?
10. **Operations:** monitoring outbox age, projection lag, stuck sagas, DLQs, timeouts, manual reviews, and recovery failures?
11. **Security/data lifecycle:** minimal event data; TLS, permissions, retention, deletion, and schema versioning?
12. **Testing:** tested mid-step crashes, lost ACKs, duplicate processing, out-of-order events, and failovers under concurrency?

## 20. Takeaway

When multiple places must be updated, **there is no magic in a Java method, a transaction annotation, or a reactive API** that merges separate databases and external services into one shared transaction. Anchor **invariants** at authoritative sources using appropriate local transactions or conditional updates.

**Transactional outbox** ensures source changes and event emission intents **are saved together**, yet delivery can still duplicate—requiring resilient relays, idempotent consumers, and lag observability. **Sagas** coordinate multiple local transactions, durably persist progress, and apply **compensation or forward recovery** when steps fail. Outbox is typically a building block inside a saga, not an adversary to it.

In Java systems using **MongoDB, Redis, Cassandra, and Neo4j**, the right design explicitly documents **commit scope, command/event identities, ordering rules, indeterminate timeouts, data boundaries, and reconciliation**. That allows the system to keep operating cleanly across disconnects, retries, crashes, and failovers instead of working only on the happy path.
