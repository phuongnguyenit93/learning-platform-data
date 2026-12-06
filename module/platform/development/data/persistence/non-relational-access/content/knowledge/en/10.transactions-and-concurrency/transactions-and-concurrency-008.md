# Cross-Store Operations and Why You Cannot Default to a Shared Transaction

## 1. One Business Action, Multiple Storage Systems: What Can Go Wrong?

Suppose a Java ordering service does four things when a customer confirms an order:

1. Writes order status <code>CONFIRMED</code> to **MongoDB**.
2. Updates the order copy in **Redis** for fast screen reads.
3. Writes activity history to **Cassandra**.
4. Updates customer–product relationships in **Neo4j**.

Initial code might look very clean:

~~~java
void confirmOrder(String orderId) {
    mongoOrders.markConfirmed(orderId);
    redisOrderCache.evict(orderId);
    cassandraActivities.recordConfirmed(orderId);
    neo4jRelationships.linkOrderProducts(orderId);
}
~~~

Yet if MongoDB commits successfully, Redis times out, and the method throws an exception, **does MongoDB roll back automatically?** No. If Redis succeeds and Cassandra fails, **does rolling back a Neo4j session undo the prior two systems?** Also no.

This is the nature of **cross-store operations**: multiple systems with independent connection lifecycles, write logs, consensus protocols, transaction capabilities, and failure domains. Each command can uphold its own guarantees while **the overall business action ends up only partially complete**.

In module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java accesses MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), while evaluating consistency, transactions, scaling, and error handling. This lesson in the **Transactions and Concurrency** chapter explains why you should not treat four driver calls as a shared transaction merely by placing them inside one Java method or attaching a transaction annotation.

### Learning Objectives

After this lesson, learners will be able to:

- Identify the exact **atomicity boundary** of each data store.
- Distinguish **single-datastore transactions**, **distributed commit protocols**, **eventual consistency**, **sagas**, and **outbox**.
- Describe failure patterns causing partial updates; analyze timeouts with indeterminate outcomes.
- Design MongoDB as the source of truth and Redis/Cassandra/Neo4j as caches or read projections with explicit consistency contracts.
- Implement Java flows using **local transactions + transactional outbox**, handling duplicate and out-of-order events.
- Design **business compensation**, safe retries, reconciliation, and fault testing.
- Explain why mechanisms labeled "transaction," "batch," "quorum," or "exactly once" do not automatically guarantee system-wide atomicity.

## 2. Three Correctness Boundaries to Distinguish

| Boundary | Question to ask | Example |
|---|---|---|
| **Within a single object/data unit** | Is a single operation atomic at this scope? | Conditional update on one MongoDB document |
| **Within a single datastore** | Which records can join the same engine-supported transaction? | MongoDB transaction spanning an order document and an outbox document in a valid deployment |
| **Across multiple datastores/services** | Is there a shared protocol ensuring all commit or abort together? | MongoDB + Redis + Cassandra + Neo4j: **must not be assumed** |

A real transaction provides specific properties within the scope its engine claims to support. **Atomicity** means work inside that boundary commits/aborts per engine guarantees. **Isolation** governs what concurrent operations can observe. **Durability** determines what failures acknowledged data survives per policy.

Do not assume that:

~~~text
@Transactional
public void confirm() {
    writeMongo();
    writeRedis();
    writeCassandra();
    writeNeo4j();
}
~~~

turns all four datastores into one group that commits or rolls back together. A transaction manager typically manages **resources registered with and actively participating in its protocol**, rather than turning arbitrary network calls inside a method into an atomic transaction. Always verify the specific transaction manager, drivers, resource adapters, enlistment mechanisms, and rollback rules of your technology stack.

### 2.1. ACID Does Not Mean ACID Across Every System

A MongoDB transaction can cover permitted changes inside MongoDB; Neo4j manages its own graph transactions; Redis and Cassandra have distinct models. When each system commits independently, you get **four separate local transactions succeeding or failing on their own**, not one global transaction.

### 2.2. Sequential Execution Does Not Mean Atomic Commit

Calling methods sequentially in Java only creates **invocation order**. When step two fails, the already-committed step one remains. Moreover, upon timeout, a command may still be executing or already applied by the server while the client misses the response. This prevents manual post-exception rollbacks from serving as a reliable all-or-nothing guarantee.

### 2.3. Two Data Roles Often Serve Different Purposes

In the order example:

- **System of record (source of truth):** confirmed business state, such as the <code>Order</code> document in MongoDB.
- **Projections / secondary read paths:** Redis cache, Cassandra activity stream, and Neo4j relationships serving specific access patterns.

If the latter three are reconstructible projections, they do not necessarily need to commit synchronously together. The system can choose **controlled eventual consistency**, stating acceptable lag, error handling, and recovery mechanisms. If another store actually owns **financial or inventory invariants**, analyze it separately; never label every store a "cache" to dodge transactional requirements.

## 3. How Transaction Support Differs Across MongoDB, Redis, Cassandra, and Neo4j

| Technology | Typical atomic/transactional unit | What it does **not** automatically provide |
|---|---|---|
| **MongoDB** | Single-document operations are atomic; multi-document transactions supported in eligible deployments | Does not automatically commit alongside Redis, Cassandra, Neo4j, or payment systems |
| **Redis** | Individual Redis commands are atomic per command semantics; <code>MULTI/EXEC</code>, <code>WATCH</code>, and scripts cover certain Redis-scoped sequences | No general ACID rollback for already-run commands in <code>EXEC</code>; does not make Redis + MongoDB one transaction |
| **Cassandra** | Cell/row-level writes per Cassandra semantics; conditional updates via LWT; batches have specific guarantees distinct from RDBMS isolated transactions | No cross-store transactions; <code>BATCH</code> does not automatically provide global isolation/serializability |
| **Neo4j** | Graph transactions within the database/cluster scope supported by the product; constraints, managed transactions | Neo4j transactions cannot roll back MongoDB, Redis, or Cassandra |

### 3.1. MongoDB

MongoDB provides single-document atomic updates; if multiple documents within the same MongoDB deployment must commit together, consider session transactions subject to deployment topology, read/write concern, and transaction limits.

One reminder: transactions protect **operations explicitly passed the same session**. Having a <code>ClientSession</code> variable in scope is useless if collection calls forget to pass the session parameter.

### 3.2. Redis

<code>MULTI/EXEC</code> executes a queued group of commands per Redis mechanics in a single transaction execution; <code>WATCH</code> provides optimistic concurrency checks. Yet an execution-time command error does not make Redis roll back previously succeeded commands. <code>DISCARD</code> drops the queue before <code>EXEC</code>; it never undoes an already-executed transaction.

Redis Lua scripts provide atomicity within eligible Redis command execution, yet scripts cannot govern MongoDB or external service commits. In Redis Cluster, multi-key operations also carry hash-slot restrictions.

### 3.3. Cassandra

Cassandra <code>BATCH</code> is helpful for grouped writes with specific guarantees, yet is not equivalent to a fully isolated SQL transaction. A logged batch helps ensure mutations in the batch are eventually applied via the batchlog, without giving readers across multiple partitions a single consistent snapshot.

Lightweight transactions (<code>IF</code>, <code>IF NOT EXISTS</code>) use a stronger consistency protocol for specific conditions. They carry dedicated overhead and do not turn a Cassandra operation into a shared transaction with Redis/MongoDB/Neo4j.

### 3.4. Neo4j

The Neo4j Java Driver supports transactions for graph reads/writes and constraint enforcement. Managed transaction callbacks may re-execute when the driver retries transient errors; do not place email sending, payment API calls, or updates to other datastores directly inside the callback without idempotency. Rolling back the graph never undoes external calls already executed inside the callback.

## 4. How Many Failure Points Exist in a Four-Step Java Call?

Consider the naive flow:

~~~mermaid
sequenceDiagram
    participant API as OrderService
    participant M as MongoDB
    participant R as Redis
    participant C as Cassandra
    participant N as Neo4j

    API->>M: 1. markConfirmed(order)
    M-->>API: COMMIT OK
    API->>R: 2. evict cache
    R-->>API: OK
    API->>C: 3. append activity
    C--xAPI: TIMEOUT
    Note over API,C: MongoDB and Redis may already have changed
    Note over API,N: Neo4j has not received the command
~~~

At the Cassandra timeout, you do not know whether the activity was written or not. If the application returns HTTP 500 and the caller retries <code>confirmOrder()</code>, it may duplicate the activity or bump the version again.

### 4.1. Illustrative Failure Matrix

| Failure point | MongoDB | Redis | Cassandra | Neo4j | Business problem |
|---|---|---|---|---|---|
| Before step 1 | Unchanged | Unchanged | Unchanged | Unchanged | Safe to retry with the same operation ID |
| After MongoDB commit | Changed | Unchanged | Unchanged | Unchanged | Cache and read models are stale |
| After Redis eviction | Changed | Possible miss | Unchanged | Unchanged | Activity history not yet visible |
| Cassandra timeout | Changed | Possible miss | **Indeterminate** | Unchanged | Cannot infer outcome from exception |
| Neo4j timeout | Changed | Handled | Handled or unknown | **Indeterminate** | Cannot assert full success or failure |
| Client loses response after all | Likely changed | Likely changed | Likely changed | Likely changed | Caller retries easily cause duplicate effects |

Even if each driver is configured to retry, independent retries at every tier can produce unpredictable states and execution counts unless business logic is idempotent.

### 4.2. Why "On Failure, Run Backwards" Is Not Enough

A naive approach:

~~~java
try {
    mongoOrders.markConfirmed(orderId);
    cassandraActivities.appendEvent(orderId);
} catch (Exception failure) {
    mongoOrders.markCreated(orderId); // Unsafe.
    throw failure;
}
~~~

Between confirm and rollback, another worker might already have shipped the order or processed payment. Reverting status back to <code>CREATED</code> can overwrite valid forward progress. The rollback call itself can also time out, and you aren't even sure the Cassandra write failed.

Distinguish **local transaction rollback** from **business compensation**. Compensation is a new conditional action that can itself fail and cannot erase every side effect that already happened (e.g., sent emails, transferred funds, external partner responses).

## 5. Why Cannot You Default to a Transaction Manager or XA/2PC?

### 5.1. Two-Phase Commit Protocol (2PC)

A 2PC-style distributed transaction requires participants sharing **the same protocol** and capable of holding prepared state:

~~~mermaid
sequenceDiagram
    participant T as Transaction Coordinator
    participant A as Resource A
    participant B as Resource B

    T->>A: PREPARE
    T->>B: PREPARE
    A-->>T: VOTE YES
    B-->>T: VOTE YES
    Note over T: Durably log global decision
    T->>A: COMMIT
    T->>B: COMMIT
    A-->>T: ACK
    B-->>T: ACK
~~~

If one participant votes NO, the coordinator decides to abort per protocol. If the coordinator or network fails after prepare, participants may remain blocked awaiting a decision, hurting availability and holding resources. Durable logs, recovery, and protocol-compliant timeouts are required.

XA is a common interface/protocol for coordinating transactions across XA-capable resources; it does **not** mean every NoSQL driver is an XA resource. The four datastores examined here cannot simply be enlisted into a shared XA transaction via a Java annotation.

### 5.2. Checks Needed If Considering 2PC

1. Do all resources and drivers **genuinely support the same distributed commit protocol**?
2. Does that support apply to your cluster mode, major versions, and deployment environment?
3. What happens if the coordinator dies after PREPARE or after deciding COMMIT?
4. Can in-doubt transactions be recovered and locks/resources released?
5. Do latency, throughput, recovery-log operations, and time limits meet your SLA?
6. Do external payment/email systems join the protocol or expose only independent HTTP APIs?

**Bottom line:** 2PC can be valid within ecosystems of supporting resources, yet it is not a default capability across all NoSQL systems and does not eliminate failure, availability, and operational trade-offs.

## 6. Alternative Design: One Source of Truth and Recoverable Projections

For the hypothetical ordering system, you can assign roles:

| Component | Role | Must commit together with MongoDB? |
|---|---|---|
| **MongoDB orders** | Source of truth for order status, version, and invariants | Changes inside the same MongoDB can use a transaction |
| **MongoDB outbox** | Durable event log describing the just-committed change | **Yes**: written in the same MongoDB transaction |
| **Redis order cache** | Fast-read copy; allowed bounded misses/staleness | No; can invalidate/rebuild |
| **Cassandra customer activity** | Partitioned high-throughput history read model | No; receives events and updates asynchronously |
| **Neo4j order/product graph** | Projection serving relationship queries | No; receives events and updates asynchronously |

~~~mermaid
flowchart TB
    A[Java Command API] --> T["MongoDB transaction"]
    T --> O[(Orders: source of truth)]
    T --> X[(Outbox events)]
    X --> P[Outbox relay / publisher]
    P --> E[(Event transport)]
    E --> C[Redis cache consumer]
    E --> D[Cassandra activity consumer]
    E --> G[Neo4j graph consumer]
    C --> R[(Redis)]
    D --> W[(Cassandra)]
    G --> N[(Neo4j)]
~~~

Every path downstream of the outbox can lag or retry independently. The system does not claim all projections are updated the instant the primary write succeeds. Instead, it guarantees:

- Primary state is accurate per MongoDB guarantees.
- The event describing the change is persisted **in the same transaction** as the primary state.
- Consumers can re-process without creating duplicate business effects.
- Mechanisms exist to monitor lag, handle errors, and rebuild projections.

A sound architectural choice explicitly states **how stale projections may become**, what UI state is shown while syncing, and who is responsible for remediating drift.

## 7. Transactional Outbox: Solving State Persistence Plus Event Emission

### 7.1. The Dual-Write Trap

The following still has a failure window:

~~~java
orders.markConfirmed(orderId); // Commits in MongoDB
eventBus.publish(event);       // Can fail, time out, or process crashes
~~~

If writing the order succeeds and the process dies before <code>publish</code>, downstream stores never learn to update. Swapping the order is unsafe too: publishing first and failing the MongoDB write lets consumers process an event for state that never committed.

### 7.2. Same Transaction for Order and Outbox in MongoDB

Create two collections <code>orders</code> and <code>outbox_events</code> in a MongoDB deployment supporting transactions; the outbox stores an event with a unique ID, version, and payload.

Document example:

~~~javascript
// orders
{
  _id: "ord-17",
  status: "CREATED",
  version: NumberLong(7)
}

// outbox_events
{
  _id: "evt-ord-17-confirm-v8",
  type: "OrderConfirmed",
  aggregateId: "ord-17",
  aggregateVersion: NumberLong(8),
  payload: {
    orderId: "ord-17",
    newStatus: "CONFIRMED"
  },
  createdAt: ISODate("2026-11-29T03:15:30Z"),
  publishedAt: null
}
~~~

<code>outbox_events._id</code> is unique in MongoDB; establish stable event ID conventions for retries. In production, use high-uniqueness event/operation IDs, include <code>schemaVersion</code> in payloads, and add indexes for unpublished outbox records tailored to your relay strategy.

### 7.3. Java Sync Driver: Conditional Update and Outbox Insert in One Transaction

Illustrative MongoDB Java Sync Driver example; <code>MongoClient</code> and the two collections are created and managed by the composition root. Read/write concerns, transaction options, retries, indeterminate commit errors, and indexes must be configured and tested per deployment.

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class MongoOrderCommand {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    MongoOrderCommand(
            MongoClient client,
            MongoCollection<Document> orders,
            MongoCollection<Document> outbox) {
        this.client = client;
        this.orders = orders;
        this.outbox = outbox;
    }

    boolean confirm(
            String orderId,
            long expectedVersion,
            String stableEventId,
            Instant commandTime) {

        // Every attempt of the same operation uses the same stableEventId.
        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                UpdateResult updated = orders.updateOne(
                        session,
                        and(
                            eq("_id", orderId),
                            eq("status", "CREATED"),
                            eq("version", expectedVersion)
                        ),
                        combine(
                            set("status", "CONFIRMED"),
                            inc("version", 1L)
                        )
                );

                if (updated.getModifiedCount() != 1) {
                    return false;
                }

                Document event = new Document(
                        "_id", stableEventId)
                    .append("type", "OrderConfirmed")
                    .append("aggregateId", orderId)
                    .append("aggregateVersion", expectedVersion + 1)
                    .append("payload", new Document(
                            "orderId", orderId)
                        .append("newStatus", "CONFIRMED"))
                    .append("createdAt", Date.from(commandTime))
                    .append("publishedAt", null);

                outbox.insertOne(session, event);
                return true;
            });
        }
    }
}
~~~

**Atomicity scope:** both the <code>orders</code> update and <code>outbox.insertOne</code> receive the same <code>session</code>, so they can commit/abort in the same MongoDB transaction under supported configurations. Redis, Cassandra, and Neo4j **are not in this transaction**.

**Concurrency control:** the filter checks both <code>status</code> and <code>version</code> at write time. Two writers with <code>expectedVersion=7</code> must not be assumed to both win; test contention outcomes and handle write conflicts properly.

**Important limitations of this sample:**

- <code>withTransaction</code> includes retry logic for eligible transient/commit errors; the callback can re-run. Never put side effects outside MongoDB inside the callback.
- If the commit occurred yet the client missed the response, the caller outcome may be **indeterminate**. Never treat an exception as proof of "not confirmed."
- <code>false</code> means the filter did not match during an observed execution; it does not distinguish missing order, already CONFIRMED, or wrong version.
- Use consistent <code>stableEventId</code> and operation IDs to **reconcile after timeouts**. For instance, query outbox/document state and return the corresponding result.
- Choose suitable write concern, durability, timeouts, transaction lifetime, and schema indexes; do not assume all MongoDB deployments share identical transaction support and operational constraints.

### 7.4. Post-Commit, a Relay Reads Outbox to Emit Events

A relay is a separate process or scheduled worker:

~~~text
LOOP:
  1. Fetch a batch of unpublished or validly leased outbox items
  2. Publish events to event transport
  3. On publisher ACK, mark publishedAt
  4. On failure, backoff and retry
  5. Monitor oldest pending event age, retries, and dead-letters
~~~

Design claims/leases when running multiple workers. If two relays read the same event without claiming, both can publish duplicates; even with leases, publishing successfully and crashing before marking <code>publishedAt</code> still produces **duplicates**.

**This is normal for at-least-once delivery**; never try to prove end-to-end exactly-once merely from "marked published."

### 7.5. Boundaries of the Outbox

Transactional outbox guarantees that primary state and **the intent to emit an event** are saved in the same local transaction. It does not guarantee:

- The broker is always available.
- Each consumer receives only a single copy of the event.
- Every projection is updated by the time the HTTP call returns success.
- Events are never processed out of order when multiple workers run.
- Zero data loss if outbox records are purged too early or relays fail for extended periods.

That is why outbox must be paired with idempotent consumers, version/order handling, retention policies, and reconciliation.

## 8. Inbox, Idempotency, and Duplicate Events

A consumer receiving <code>OrderConfirmed(eventId=E1, version=8)</code> may receive E1 again after a retry or transport redelivery. If the second delivery creates another activity row or increments a counter again, the system double-applies.

### 8.1. You Need a Stable Business Identity

Distinguish:

- <code>commandId</code> or HTTP request idempotency key.
- <code>eventId</code> of a committed event.
- <code>aggregateId</code> and <code>aggregateVersion</code> of the business object.
- <code>deliveryAttempt</code> of the transport.

Different <code>deliveryAttempt</code> numbers for the same event **must never** be used as the deduplication key. A retried command after timeout must also reuse its original idempotency key instead of generating a brand-new ID.

### 8.2. Inbox Pattern Inside the Target Datastore

When possible, the consumer records event receipt and updates the projection **inside the same transaction of the target datastore**:

~~~text
CONSUME event E1:
  BEGIN local transaction in target store
    INSERT inbox_receipt(consumer="graph", eventId=E1)
      with unique key
    APPLY projection change if version is appropriate
  COMMIT
  ACK transport
~~~

If the receipt already exists, the consumer concludes E1 was processed earlier and ACKs per policy. If receipt recording and projection updates happen in **two different datastores**, you run right back into a dual write. When the target datastore lacks multi-record transactions, use idempotent/self-version-checked operations or controlled reconciliation rather than claiming every consumer has an atomic inbox.

### 8.3. Cassandra: Designing Events Around the Primary Key

If Cassandra activity history uses a primary key stabilized on <code>eventId</code>, writing the same event multiple times can yield the same final data shape. However:

- Cassandra resolves concurrent writes by version/timestamp; do not infer "upsert equals exactly once" for counters.
- Never mint a new UUID on each retry.
- When processing both version 8 and version 9 events, define how display order and current-state semantics are preserved.
- Writing an inbox/marker and another partition's read model requires analyzing real transaction guarantees rather than mistaking <code>BATCH</code> for a full ACID transaction.

Append-only table example:

~~~sql
CREATE TABLE shop.activity_by_customer_month (
    customer_id text,
    month_bucket text,
    occurred_at timestamp,
    event_id uuid,
    order_id text,
    kind text,
    PRIMARY KEY (
        (customer_id, month_bucket),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

Keeping keys and <code>eventId</code> consistent across retries avoids duplicate rows **if** every primary key component stays identical; <code>occurred_at</code> must also stay fixed, never replaced by retry processing time.

### 8.4. Redis: Never Let Stale Cache Updates Overwrite Newer Cache State

Two events for the same order can arrive out of order:

~~~text
E8: order version 8, status CONFIRMED
E9: order version 9, status SHIPPED

Consumer processes E9 before E8.
If E8 writes cache last -> cache "rolls back" to CONFIRMED.
~~~

You could choose simply to **evict cache** on every event, reloading from source on cache miss. Yet a concurrent request could read stale source state before invalidation and populate stale cache after invalidation. To prevent version regressions, use **version-aware writes**, suitable CAS/scripts, or bypass to source-of-truth on critical read paths.

A plain Redis <code>SET</code> does not guarantee "write only if version is newer" unless implemented atomically with supported mechanisms.

### 8.5. Neo4j: MERGE and Constraints Are Not System-Wide Deduplication

In Neo4j, <code>MERGE</code> on a business ID combined with uniqueness constraints avoids creating duplicate nodes within the graph:

~~~cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE o.id IS UNIQUE;
~~~

The projection can store <code>aggregateVersion</code>. When receiving an event older than existing state, do not overwrite the newer node with stale data. Version checks and updates must use a proper concurrency mechanism rather than a "read version then write" split across two separate transactions.

If each event adds a relationship, key the relationship by event identifier or create a uniquely keyed event node so consumers can detect prior application. Never assume <code>MERGE</code> on an unconstrained pattern eliminates races across concurrent consumers.

## 9. Late or Out-of-Order Events: Version Contracts Are Required

At-least-once transports can duplicate events; multiple partitions/consumers can process an aggregate's events out of order. Common strategies:

| Strategy | When to use | Limits |
|---|---|---|
| **Version-guarded projection** | Projection holds latest aggregate state | Must check and update version atomically at target |
| **Append-only event log** | History must retain every event | Queries must handle ordering and event-ID duplicates |
| **Per-key ordered transport** | Preserve ordering within one stream per aggregate ID | Does not create global order; failures/replays still need idempotency |
| **Rebuild from source-of-truth** | Projections are reconstructible | Requires watermarks/checkpoints and rebuild throttling |
| **Conditional compare-and-set** | Version regressions forbidden | Requires mechanism supported by target datastore |

Event contract example:

~~~json
{
  "eventId": "evt-ord-17-v8",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "ord-17",
  "aggregateVersion": 8,
  "type": "OrderConfirmed",
  "occurredAt": "2026-11-29T03:15:30Z",
  "data": {
    "status": "CONFIRMED"
  }
}
~~~

Do not confuse <code>occurredAt</code> with authoritative event order. Clocks across nodes skew; for per-aggregate ordering, versions or guaranteed log offsets are more reliable than wall-clock timestamps.

### 9.1. Is Dropping Old Events Always Safe?

If a projection is an order-status snapshot, discarding E8 after applying E9 makes sense. But if E8 carries unique historical facts, dropping it loses history. Out-of-order handling therefore depends on the projection:

- **Current-state projection:** typically uses a version guard.
- **Activity history:** uses event IDs, stores all events, and sorts by defined criteria.
- **Counter/aggregate:** needs dedicated deduplication so the same event is never counted twice.
- **Graph relationships:** determine which nodes/edges exist after each event and whether deletions/compensations need handling.

## 10. Saga: Coordinating Multiple Compensatable Business Steps

Transactional outbox solves **persisting state + event emission intent**. Sagas solve a broader problem: long-running workflows spanning multiple local transactions where steps may need **business compensation** upon failure.

### 10.1. Example: Order Confirmation and Payment Capture

A realistic workflow may include:

1. Create order in <code>PENDING</code> state.
2. Request stock reservation from inventory service with an idempotency key.
3. Request payment from payment provider with an idempotency key.
4. Once both inventory and payment conditions succeed, move order to <code>CONFIRMED</code>.
5. Emit <code>OrderConfirmed</code> to update Redis/Cassandra/Neo4j.

If payment is declined, you can **release the reservation** and move the order to <code>REJECTED</code>. If payment succeeds yet stock reservation expired, you need explicit business handling such as refunding or backordering rather than assuming a charge can simply be rolled back.

~~~mermaid
flowchart TD
    A["Order PENDING"] --> B["Reserve inventory"]
    B -->|Succeeded| C["Request payment"]
    B -->|Failed| R["Order REJECTED"]
    C -->|Succeeded| D["Order CONFIRMED"]
    C -->|Failed| E["Release inventory"]
    E --> F["Order REJECTED / Manual review"]
    C -->|Timeout: uncertain| U["Check payment status by idempotency key"]
    U -->|Confirmed| D
    U -->|Failed| E
    U -->|Still unknown| Q["PENDING_REVIEW; retry reconciliation"]
~~~

This diagram is illustrative. Production workflows must also handle timeouts/unknown outcomes on inventory reservation and compensation. Never issue "charge again" merely because the first attempt returned no response.

### 10.2. Saga Orchestration vs. Choreography

| Model | How it works | Pros | Risks |
|---|---|---|---|
| **Orchestration** | One coordinator tracks workflow state, sends commands per step, and handles replies/events | Easier to track state and centralize compensation | Orchestrator needs durability, recovery, timeouts, and must avoid becoming a bottleneck |
| **Choreography** | Services react to events and emit subsequent events | Less central coordination, decoupled components | Hard to see full flow, cyclic dependencies, and detecting stuck sagas |

Regardless of model, **each step has its own local transaction**. Sagas do not provide ACID isolation across the entire chain. Mid-flight, observers may see <code>PENDING</code>, <code>RESERVED</code>, <code>PAYMENT_REQUESTED</code> before reaching a terminal state.

### 10.3. Compensation Is Not a Perfect Technical Inverse

- Payment capture → refund: incurs fees, delays, legal constraints, or new failures.
- Send email → cannot reliably "recall" an email already delivered to an inbox.
- Increment view count → decrementing later may miscalculate if other events intervened.
- Delete graph edge → must verify which event created that edge before deleting.

Each compensation is a **new** business action needing a stable ID, preconditions, state machine transitions, and retry/reconciliation support. When compensation itself fails, you need a manual review state or designed recovery process.

## 11. Distinguishing Atomicity and Isolation Across Multi-Store Reads

Even with eventual sync, an application can read an **inconsistent cross-version combination**.

Example at one instant:

~~~text
MongoDB: Order.status = SHIPPED, version = 9
Redis:   Order.status = CONFIRMED, version = 8
Cassandra activity: already has SHIPPED event (v9)
Neo4j graph: still at version 7
~~~

An endpoint aggregating data from all four stores can return a "hybrid" picture mixing versions. This is **cross-store read consistency**, which cannot be fixed solely by write transactions in MongoDB.

### 11.1. Read Contract Options

1. **Authoritative read:** critical endpoints read primary status from MongoDB; projections only enrich non-invariant fields.
2. **Eventual read:** UI tolerates lag and displays "updating" or last-updated metadata.
3. **Version gate:** if a projection's version is below required, return pending/retry-later or fall back to primary source.
4. **Workflow-synchronized snapshot/materialized view:** publish an aggregated snapshot only after verifying all required components meet criteria; needs coordination and timeouts.
5. **Causal/session context:** pass the version/watermark the caller needs to see; avoid implicitly promising cross-system causal reads across all datastores.

No single consistency level fits every page. Activity history pages can tolerate lag, whereas payment confirmation must rely on a source with enforced invariants.

### 11.2. Cross-Store Pagination

If an API merges Cassandra history with Neo4j relationship data and paginates, define sorting criteria, watermarks, and consistency explicitly. Per-datastore cursors do not yield a shared atomic snapshot. A page might combine Cassandra version 9 with Neo4j version 7; the API contract must state those limits or build a unified read model for that query.

## 12. Concurrency: Preventing Overwrites, Duplicates, and Invalid Transitions

### 12.1. Optimistic Concurrency Control (OCC)

An order-status write must update conditionally:

~~~text
expected state: CREATED
expected version: 7

update if both conditions still match:
  status  -> CONFIRMED
  version -> 8
~~~

In MongoDB, filter and update on one document handle this atomically. In Cassandra, conditional operations need LWT for CAS. In Neo4j, use transactions/constraints and properly synchronized updates. Redis can use <code>WATCH</code>/<code>MULTI</code> or scripts for Redis-scoped conditional operations.

Never do "read version → check in Java → unconditional write" and call it OCC. Two writers can both read version 7 and both overwrite.

### 12.2. Idempotency and Version Solve Different Problems

- **Idempotency key:** a repeated business request does not apply its effect a second time.
- **Version/expected state:** two distinct competing requests on the same object cannot silently overwrite each other.

Both are needed when APIs experience retries and concurrent operations. A request reusing an idempotency key with a different payload must be treated as a conflict or error per contract, never returning the old outcome for new content.

### 12.3. End-to-End Exactly-Once Is a Very Strong Claim

A broker or framework may provide exactly-once processing within a narrow scope (e.g., broker-internal transactions). Yet when a consumer calls MongoDB, Cassandra, Redis, Neo4j, or an HTTP payment API, you must analyze atomicity between **offset acknowledgment** and **target-store effect** separately.

Practical pattern:

~~~text
At-least-once delivery
+ stable operation/event IDs
+ idempotent or conditionally guarded handlers
+ durable retry/retention
+ reconciliation
= business effect can achieve "effectively once" per verifiable definition
~~~

Do not label anything "exactly once" without clearly stating which invariants are guaranteed, in what scope, and under which failures.

## 13. Retries, Timeouts, and Indeterminate Outcomes

For every Java call to a datastore or external service, separate:

| Situation | Can conclude | Must not conclude |
|---|---|---|
| Validation failure before sending | Command was not sent on that attempt | Earlier attempts never wrote |
| Server returns explicit conditional conflict | That attempt's condition did not apply | No other request modified the data |
| Timeout before receiving write response | Client outcome is **indeterminate** | "Database definitely rolled back" |
| Connection error before any bytes sent | May be pre-send failure if driver-verified | Never infer unsent from a generic exception |
| Client receives commit success | Transaction finished per configured guarantees | All projections and brokers are already updated |

### 13.1. Safe Retry Policy

1. Use a **stable operation ID** across all attempts.
2. Retry only when the operation is idempotent or backed by reconciliation.
3. Apply exponential backoff with jitter, finite attempts, and an overall deadline.
4. Separate conflicts, permanent validation errors, transient connection failures, and unknown outcomes.
5. Avoid uncontrolled multi-tier retries: HTTP client, service, driver, and broker consumer retrying concurrently.
6. When unable to resolve outcome, move the workflow to an inspection or manual review state rather than triggering a fresh effect.

### 13.2. Mongo Transaction Callbacks and Side Effects

Never place <code>eventBus.publish</code> or <code>paymentClient.charge</code> inside a <code>withTransaction</code> callback. The driver can re-run the callback on transient errors; MongoDB rolls back session writes, yet cannot roll back external network calls.

Place side effects after the primary transaction commits with a persisted **outbox event**, then process them via idempotent relays/consumers.

## 14. Choosing Strategies by Consistency Requirements

| Problem | Mechanism to consider | Why |
|---|---|---|
| Updating a single document | MongoDB atomic conditional update | Simple; avoids unnecessary multi-document transactions |
| Writing Order and outbox in the same MongoDB | MongoDB multi-document transaction | Prevents committing primary state without event emission intent |
| Syncing Redis cache with MongoDB | Cache-aside/event invalidation, TTL, version | Cache is reconstructible; bounded staleness acceptable |
| Writing Cassandra history from events | Stable event ID, append-only read model, replay | Updates asynchronously, tolerates duplicates |
| Maintaining Neo4j graph from events | Graph transactions, constraints, version guards | Ensures graph correctness without 2PC |
| Payment + inventory reservation + order confirm | Saga, state machine, compensation, idempotency | Long workflow across resources without shared transaction |
| Computing reports across four stores | Dedicated read model or version watermarks | Avoids assuming a cross-store snapshot |
| Strict atomicity across multiple resources | Evaluate consolidating into one transaction boundary or a supported distributed commit protocol | Guarantees cannot be conjured by method names or annotations |

A valid architectural decision is **reducing the number of data stores responsible for an invariant**. If business correctness requires two objects to commit together, first check whether they can live in **the same datastore/aggregate** before reaching for distributed workflows.

## 15. Observing Eventual-Consistency Systems

When three projections sync asynchronously, "no exceptions" does not tell you they caught up to the primary source.

### 15.1. Metrics to Collect

| Group | Metric / evidence | Meaning |
|---|---|---|
| Order command | Success/conflict/timeout, version, operation ID | Are primary writes preserving invariants? |
| MongoDB transaction | Retries, aborts, unknown commit outcomes | Detects uncertain transactions or contention |
| Outbox | Pending count, oldest event age, publish latency, retry count | Are events stuck or delayed? |
| Event transport | Consumer lag, redeliveries, dead-letters, partition backlog | Is fan-out failing or duplicating heavily? |
| Redis projection | Cache miss/hit, stale versions, invalidation lag | Is the read cache keeping up with source? |
| Cassandra projection | Event lag, write timeouts, duplicates, partition hotspots | Is the activity read model missing data or slow? |
| Neo4j projection | Projection version, transaction errors, constraint failures | Is the graph keeping up and internally consistent? |
| Reconciliation | Drift count, repair duration, unfixable records | Measures true eventual correctness instead of assuming it |

Avoid using order IDs or customer IDs as metric labels due to high cardinality and data exposure. Use trace IDs, operation types, and event IDs inside access-controlled logs with data protection policies.

### 15.2. UI State Must Reflect Freshness

If confirm committed in MongoDB yet Cassandra activity has not been projected, the API can return:

~~~json
{
  "orderId": "ord-17",
  "status": "CONFIRMED",
  "version": 8,
  "activityProjection": "PENDING"
}
~~~

This is only an illustrative API shape. The system must define who may see pending state and how to verify projections caught up, rather than forever returning pending from an un-updated flag.

Never display "entire system completed" just because the primary write succeeded if the business genuinely requires an additional step before confirming to the user.

## 16. Reconciliation: Fixing Drift Instead of Assuming Events Never Drop

Reconciliation compares the source of truth against projections under a measurable rule:

~~~text
for each Order changed since last checkpoint:
    expectedVersion = MongoDB order.version

    redisVersion = cache.version (if key exists)
    cassandraEvents = events for order
    neo4jVersion = graph.order.aggregateVersion

    if projection is behind or inconsistent:
        schedule safe rebuild / replay
        record remediation result
~~~

This is pseudocode; production needs pagination, checkpoints, load throttling, tombstone/delete handling, schema evolution, and races between scans and concurrent writes.

### 16.1. Reliable Checkpoints

Using wall-clock <code>updatedAt</code> timestamps as checkpoints risks skipping records due to clock skew or identical timestamps. Consider event positions/sequences, change-stream resume tokens, or checkpoints with explicit tie-breakers and safe overlapping replays.

### 16.2. Store-Specific Repair Mechanisms

- **Redis:** evict and reload from source; if needed, repopulate cache with version guards and TTLs.
- **Cassandra:** replay events under stable IDs, avoiding non-idempotent increments; rebuild partitions on schedule when necessary.
- **Neo4j:** upsert nodes/relationships by business ID, constraints, and version; handle deletes/compensations via explicit events.
- **MongoDB:** inspect state/idempotency keys, verify outbox presence; handle transaction timeouts via evidence rather than re-running arbitrary logic.

### 16.3. DLQ and Manual Review

A dead-letter queue is not a place to forget events. Every failure category needs an owner, retry policy, payload/schema remediation path, replay capability, and incident-closure criteria. For payments or regulated data, preserve evidence and design explicit manual review procedures.

## 17. Testing Cross-Store Failures

### 17.1. Why Unit Tests Are Insufficient

Mocking <code>redisCache.evict()</code> to return success only verifies Java branching. It never tests real Mongo transactions, outbox relays, duplicate deliveries, Cassandra eventual replication, or Neo4j constraints.

Combine unit tests for state machines/decisions with integration tests against real datastores and network fault injection.

### 17.2. Suggested Test Matrix

| Scenario | How to inject fault / contention | Expected invariant |
|---|---|---|
| Mongo commits before relay runs | Pause relay | New order state and outbox record coexist |
| Mongo transaction aborts | Trigger write conflict or controlled error | No outbox record exists for uncommitted change |
| Crash after publish, before mark published | Kill relay at exact step | Event may redeliver; consumer does not double-apply |
| Two consumers receive same event | Deliver E1 twice concurrently | Final projection reflects exactly one effect per contract |
| E9 arrives before E8 | Reorder delivery | Current-state projection does not regress version |
| Redis unavailable | Block Redis while Mongo source runs | Primary remains correct; cache falls back per policy without load storm |
| Cassandra write timeout | Drop response after send | Retry/reconciliation avoids duplicate history |
| Neo4j transaction fails | Drop connection or trigger conflict | Graph can replay and reach expected version |
| Payment timeout after charge | Drop provider reply while charge persists | Never charge twice with a different operation ID |
| Compensation fails | Block release/refund | Saga enters retry or manual review state; does not report full rollback |
| Multiple writers with same expectedVersion | Run confirm/cancel concurrently | Incompatible state transitions cannot both succeed |
| Deletes/TTL drift across stores | Evict cache before read model updates | Deleted data never resurrects from unguarded old replays |

### 17.3. Repeatable Integration Test Sequence

~~~text
GIVEN Order(ord-17): CREATED, version=7
AND no related outbox/projection for version=8

WHEN confirm(ord-17, expectedVersion=7, commandId=C1)
THEN Mongo order = CONFIRMED, version=8
AND Mongo outbox contains exactly one event for C1

WHEN relay publishes same event twice
THEN Cassandra history contains one logical event E8
AND Neo4j order projection reaches version=8
AND Redis does not serve an older version as authoritative

WHEN replay E8 after E9 has been applied
THEN current-state projections remain at version >= 9

WHEN client repeats C1 after an uncertain response
THEN no second confirm business effect is produced
~~~

Every assertion must inspect real persisted data and storage models. For eventual projections, tests can wait on a **deadline-bounded state condition** rather than calling <code>sleep(2000)</code> and assuming sync finished.

In integration tests, record server/driver versions, topologies, consistency settings, fault-injection sequences, outcomes, and trace logs. Never conclude cross-store strict atomicity from a passing test run.

## 18. Runbook When Drift Appears Across MongoDB, Redis, Cassandra, and Neo4j

When a user reports an order is confirmed yet history/graph has not updated:

1. **Determine authoritative state:** read the order and version from MongoDB under appropriate read concern/contract; never rely on Redis cache as sole proof.
2. **Inspect transaction/outbox:** did that version's event commit? Are there duplicate events or schema-invalid payloads?
3. **Inspect relay:** is the outbox item pending, lease-expired, retrying, failing publication, or awaiting uncertain broker ACK?
4. **Inspect consumer:** was the event dead-lettered, processed out of order, hitting duplicate receipts, or failing Neo4j constraints/Cassandra timeouts?
5. **Compare projection versions:** what version do Redis, Cassandra, and Neo4j show; is replay or rebuild needed?
6. **Pick safe remediation:** replay event with its original ID, repair projections, evict cache; never issue unfounded new business commands.
7. **Verify post-fix:** compare records and confirm no double charges, lost updates, or mistaken deletes occurred.
8. **Prevent recurrence:** add backlog/lag alerts, fault-injection tests, and appropriate retention limits.

If payment was genuinely charged yet MongoDB missed it, reconcile with the payment provider using idempotency key/transaction reference; never create a new charge or mark failed solely because MongoDB lacks the row.

## 19. Architecture Decision Process

Before implementing a "write to four places" flow, answer in order:

1. **What is the invariant?** E.g., cannot charge an order twice, or merely keep cache reasonably fresh?
2. **Where does the invariant live?** Can all data needed for checking live in one aggregate/local transaction?
3. **Which stores are reconstructible projections?** What staleness is acceptable and what is the rebuild strategy?
4. **Are there external side effects?** How do payments, emails, or inventory services handle idempotency and compensation?
5. **Do we need atomicity or eventual consistency?** Who may see intermediate states, and what does the UI show?
6. **Which data-sync protocol fits?** Transactional outbox, CDC, inbox, saga, or a resource manager truly supporting distributed commits?
7. **Who owns failures?** Which team owns retry budgets, timeouts, DLQ, reconciliation, and manual review?
8. **How is it verified?** Concurrency tests, network drops, crash points, and production acceptance criteria?

### Short Architecture Decision Record (ADR) Example

> **Context:** Orders live in MongoDB, Redis caches them, and Cassandra/Neo4j serve specialized reads. Customers must see exact order status right after confirming, while history and recommendations may lag within documented bounds.
>
> **Decision:** MongoDB owns the Order aggregate and transactional outbox. Java writes Order + event in a single Mongo transaction with version guards and operation IDs. A relay emits events at-least-once; consumers use event IDs/versions, idempotent handling, and reconciliation. Redis is not a source of truth.
>
> **Non-guarantees:** No shared transaction spans all four stores; no unified instantaneous snapshot; no end-to-end exactly-once delivery.
>
> **Risks & mitigations:** Duplicate/out-of-order events, relay downtime, projection lag, indeterminate timeouts. Controlled via bounded retries, versions, inbox/conditional writes, metrics, DLQ, and replay.
>
> **Revisit when:** An invariant requires data across multiple stores to commit simultaneously without intermediate states—redesign ownership or adopt a transaction mechanism covering all actual participating resources.

## 20. Hands-On Exercise: Order Confirmation Across Stores

**Context:** build a small Java service with MongoDB as the order source, Redis as cache, Cassandra storing history, and Neo4j storing customer–order relationships. The goal is proving the system **does not need to pretend cross-store transactions exist**, yet recovers cleanly and protects business invariants.

### Part A — Modeling

1. Write a role table per datastore: source-of-truth vs. projection, keys, TTLs, consistency, and rebuildability.
2. Define the <code>CREATED → CONFIRMED</code> transition with a strictly single-incrementing version.
3. Define <code>commandId</code>, <code>eventId</code>, <code>aggregateVersion</code>, and duplicate/out-of-order rules.
4. State acceptable lag for Redis/Cassandra/Neo4j and API behavior while projections lag.

### Part B — Java Implementation

1. Create MongoDB collections <code>orders</code> and <code>outbox_events</code> with appropriate constraints/indexes.
2. Write a transaction conditionally updating Order by version and inserting an outbox event in the same session.
3. Write a relay reading outbox and publishing events over your chosen transport; simulate republishing after crashing before marking published.
4. Write a Redis projection handler with TTL/invalidation and version guards or fallback.
5. Write a Cassandra activity handler using <code>eventId</code> as a stable key component.
6. Write a Neo4j projection handler with uniqueness constraints and version policies.
7. Add dead-letter/retry handling, backlog metrics, and a basic reconciliation job.

### Part C — Deliberate Fault Injection

- Kill Redis right after MongoDB commits confirm.
- Make the relay publish the same event twice.
- Deliver event version 9 before version 8.
- Disconnect Cassandra after the server receives the write but before the client gets the reply.
- Inject a transient Neo4j error then replay.
- Run concurrent confirm and cancel requests with the same expectedVersion.
- Test a naive manual rollback and explain why it is unsafe.

### Part D — Report

| Criterion | Evidence to submit |
|---|---|
| Local atomicity | Order and outbox commit/abort together |
| Concurrency | Version guard prevents overwrites |
| Idempotency | Repeated commands/events produce no new effect |
| Freshness | Version/lag across Redis, Cassandra, Neo4j |
| Fault tolerance | Replay after crash, timeouts, duplicates, and out-of-order delivery |
| Recovery | Reconciliation fixes drifted projections |
| Boundaries | Documentation explicitly states where cross-store atomicity does not exist |
| Observability | Traces, backlogs, dead-letters, retries, and convergence times |

**Passing criteria:** the system may temporarily drift across projections without violating source-of-truth invariants; once faults resolve, projections have clear convergence/reconciliation paths; no false claims appear that annotations or local transactions roll back all of MongoDB, Redis, Cassandra, and Neo4j.

## 21. Self-Assessment Questions

1. Why does a Java method invoking four drivers sequentially not create atomicity across four datastores?
2. In MongoDB, what condition truly places an Order update and an outbox insert into the same transaction?
3. How does Redis <code>MULTI/EXEC</code> differ in limits from MongoDB multi-document transactions? Does it roll back all executed commands when one errors?
4. Why cannot Cassandra <code>BATCH</code> be treated as a serializable cross-system transaction?
5. Can a Neo4j rollback undo a Redis cache eviction or a sent email?
6. If MongoDB commits successfully and the process crashes before publishing the event, what problem does the outbox solve?
7. Why can an outbox still emit the same event twice?
8. When a consumer writes a receipt in Redis and a projection in Neo4j, can both operations be claimed atomic?
9. Why do event IDs and aggregate versions serve two different purposes?
10. When event version 9 arrives before version 8, how should a latest-state projection handle it? What about an event-history projection?
11. Why is saga compensation not identical to a transaction rollback?
12. If a payment provider charged the card yet the client timed out, how do you avoid a double charge?
13. Why can an endpoint aggregating MongoDB, Redis, and Neo4j return mixed versions?
14. When should a genuine distributed commit protocol be considered, and which resources must participate?
15. Why must <code>paymentClient.charge()</code> not live inside a retryable managed-transaction callback?
16. How do you test "publish succeeded yet relay crashed before marking published"?
17. How does reconciliation differ in purpose from immediate retries?
18. Why does a cache TTL not prove source-of-truth data was deleted or never existed?
19. Which metrics expose a projection stuck for hours even while the confirm API succeeds?
20. If an invariant cannot tolerate any intermediate state, what architectural question should you ask before choosing a saga?

**Conclusion:** **local transactions cover only changes belonging to their resource and protocol**. When Java coordinates MongoDB, Redis, Cassandra, and Neo4j, commits, timeouts, and failures occur independently. Rather than assuming a shared transaction, identify the source of truth, use local transactions for invariants, transactional outbox for events, idempotent consumers for duplicate handling, sagas for multi-step workflows, and reconciliation for prolonged drift. A reliable system is not one that never experiences intermediate states, but one that **knows which states are valid, which guarantees are committed, and how to recover when things deviate from the happy path**.
