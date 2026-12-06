# Intentional Data Duplication and Defining Authoritative Sources

## 1. The Problem: One Piece of Data, Many Ways to Access It

In a Java system, a business object often needs to appear in multiple places. Orders are stored to serve transactions, a summary is placed in Redis to render the home page faster, change history is organized chronologically in Cassandra, while customer–product relationships may be modeled in Neo4j for interaction analysis. All of them describe the same business reality, yet serve **different access patterns**.

Deliberately maintaining extra representations of data is referred to here as **intentional data duplication** (*denormalization*). This decision can cut query round trips, avoid expensive joins, and tailor read models to each datastore. In return, the system must answer:

1. **Who decides the true value?** When copies conflict, which one is authoritative?
2. **Who is allowed to write?** Which source does a business command update first?
3. **How are copies created and synchronized?** What happens when sync lags or fails?
4. **How stale can readers tolerate?** What consistency is needed for each operation?
5. **How are errors corrected, data deleted, and copies rebuilt?**

In the **Access Models** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, this is a foundational decision prior to integrating drivers, repositories, or Java libraries for MongoDB, Redis, Cassandra, and Neo4j. It directly affects indexing, transactions, consistency, scalability, error handling, and operational cost.

## 2. Distinguishing Types of "Copies"

The term *replication* is used broadly, so separate these concepts to choose the right mechanism.

| Copy Type | Primary Purpose | Example | Who Is Responsible for Correctness? |
|---|---|---|---|
| **Infrastructure replica** | Fault tolerance, high availability, optional read scaling | Members of a MongoDB replica set | Database engine and replication/consistency policies |
| **Cache** | Reduce latency and source read load | Redis storing order summaries with TTL | Application and cache invalidation/refresh policy |
| **Read model / projection** | Optimize a specific query pattern | Cassandra storing user activity history by time | Pipeline building projections from source changes |
| **Same-store copy** | Avoid joins or optimize lookups | Product name saved inside each order line item | Domain update rules and storage design |
| **Integration copy** | Serve search or relationship queries in another system | Neo4j storing relationships from business events | Original data owner and graph sync mechanism |

**A database replica is not an independent read model.** Replicas are typically synchronized by the storage engine itself. For Redis caches or Cassandra/Neo4j projections, the application must define events, versions, sync timing, and recovery paths itself.

Two related concepts:

- **Denormalization:** accepting duplicated data for efficient access; can occur inside a single MongoDB collection.
- **Polyglot persistence:** using multiple datastore types for differing needs. Can be applied without duplicating all data, and denormalization can be used even with a single database.

Never treat copies across multiple stores as equal "sources of truth." When the same attribute is written independently in multiple places without reconciliation rules, inconsistency becomes a built-in trait of the design.

## 3. What Does "Authoritative Source" Mean?

An **authoritative source** (often called *system of record* or *source of truth*) is the component authorized to confirm the valid state of business data. It answers: which data is right, which changes are valid, who can mutate it, and which copies must be repaired upon drift.

For example, in a sales system:

| Data / Field | Authoritative Source | Possible Copies | Rule on Conflict |
|---|---|---|---|
| Order status | **Order Service**, durably stored in the order store | Redis order cache, Cassandra order timeline | Status from Order Service prevails |
| Current list price | **Catalog/Pricing Service** | Price lookup cache, search index | Use current price from owner for quoting |
| Price locked at checkout | **Order Service** (snapshot in order) | History page read model | Keep checkout-time price; do not overwrite with new catalog prices |
| Sellable stock count | **Inventory Service** | Display stock cache | Order placement must obey Inventory Service's reservation rules |
| "Following" relationship | **Social/Relationship Service** | Neo4j or recommendation model | Relationship owner decides creation/removal |

Subtle point: **ownership is determined by business meaning**, potentially at the aggregate or per-field level, rather than mechanically assigning "MongoDB is the truth for everything." "Current price" and "locked-in price" are two distinct business facts even though both are called "price."

A **read copy** can be responsible for serving fast queries while **lacking authority to alter original data unilaterally**. For instance, Redis answers "what status does this order currently show," whereas a "cancel order" command must go to Order Service to verify cancellation rules and persist valid changes.

### 3.1. Domain Ownership vs. Physical Storage

Separate three layers of responsibility:

1. **Business owner:** the service/use case deciding valid state per domain rules.
2. **Authoritative durable store:** the database/collection/table where the business owner commits state.
3. **Projection owner:** the component creating, updating, monitoring, and rebuilding read copies.

In small systems, all three may live in one Java application. In microservices, they may live in separate services. Regardless of architecture, each business write still needs **one clearly defined write path**.

### 3.2. Minimal Ownership Specification

For every copy, write down a contract:

| Attribute | Example Content |
|---|---|
| Data name and key | \`OrderSummary\` by \`orderId\` |
| Business owner | Order Service |
| Authoritative source | MongoDB \`orders\` |
| Copy | Redis \`order:summary:{orderId}\` |
| Write-path owner | Order Service command API |
| Sync mechanism | Outbox event → consumer updates Redis |
| Consistency policy | Accepts status lag up to screen SLO; edit/cancel commands always check source |
| Conflict resolution | Apply only changes with a newer \`version\` |
| Recovery method | Delete or rebuild cache from MongoDB source |
| Deletion/retention | Delete cache when order is deleted per policy; bound event/copy storage |

Documenting the authoritative source early prevents a new team from reading the cache, mistaking it for the truth, and adding direct writes to Redis.

## 4. When Should Data Be Intentionally Duplicated?

### 4.1. Queries Need Different Sort Orders or Keys

For example, order records are optimized for \`orderId\`, while the history page needs orders by \`customerId\` sorted descending by time. You can add an appropriate index directly in MongoDB. Only if the read path has vastly different traffic, retention, or query shapes should you build a separate read model.

**The first decision is optimizing the access path inside the existing store** (indexes, projections, pagination, materialized views where appropriate) before weighing the benefits and costs of an independent copy.

### 4.2. Features Need a Different Storage Structure

- **MongoDB/document:** store whole business aggregates read together, such as orders and line items.
- **Redis/key–value:** return fast results by key or hold temporary state with TTL.
- **Cassandra/wide-column:** organize events by partition key and clustering key for time-based queries.
- **Neo4j/graph:** represent edges between entities for relationship traversal.

Copying source data to a specialized store makes sense when that query truly matters. Every separate read model must have an owner, update strategy, and effectiveness metric.

### 4.3. Reducing Dependencies on the Read Path

For example, an order detail page needs to display purchased product names. Storing the **name at purchase time** inside the order removes the need to call Catalog Service on every read and prevents historical orders from mutating when a product is renamed.

This is not merely "caching the product name." The purchase-time name can be **authoritative historical data inside the order itself**, whereas the current product name belongs to Catalog. Distinguish both meanings before designing synchronization.

## 5. Architecture Pattern: One Write Path, Multiple Read Paths

A common pattern keeps a clearly owned write path and derives query-optimized projections.

~~~mermaid
flowchart TD
    W["Client: order mutation command"] --> A["Order Application Service"]
    A --> T["Source transaction"]
    T --> O[("MongoDB: authoritative orders")]
    T --> X[("MongoDB: outbox")]
    X --> P["Outbox relay / CDC"]
    P --> E[("Message broker / event log")]
    E --> C1["Redis projection consumer"]
    E --> C2["Cassandra timeline consumer"]
    E --> C3["Neo4j relationship consumer"]
    C1 --> R[("Redis: summary cache")]
    C2 --> D[("Cassandra: timeline")]
    C3 --> G[("Neo4j: relationships")]
    Q["Client: read query"] --> B["Query service / API"]
    B --> R
    B --> D
    B --> G
    B -. "Read source when authoritative state needed" .-> O
~~~

In this model:

- **Application service** enforces commands and business rules.
- **MongoDB source** persists accepted order state.
- **Outbox** records the intent to publish an event in the same transaction as the source change, when platform and config support it.
- **Relay/broker** delivers events to consumers; consumers must not assume exactly-once delivery.
- **Redis/Cassandra/Neo4j** receive the data tailored to their respective queries.
- **Query service** must understand copy freshness bounds and fall back to the source when correctness demands it.

This example shows multiple stores to illustrate the pattern. A real application might only need MongoDB and Redis, or one database with a couple of indexes. Do not build three projections simply because three databases exist.

### 5.1. Write and Sync Flow Over Time

~~~mermaid
sequenceDiagram
    participant UI as Client
    participant S as Order Service
    participant DB as MongoDB
    participant R as Outbox relay
    participant MQ as Broker
    participant C as Consumer
    participant P as Projection

    UI->>S: UpdateOrderStatus(orderId, expectedVersion)
    S->>DB: Transaction: update orders + insert outbox event
    DB-->>S: Commit succeeded
    S-->>UI: Confirm command persisted to source
    Note over UI,P: Projections may lag behind at response time
    R->>DB: Read unpublished events
    R->>MQ: Publish OrderStatusChanged
    MQ-->>R: Acknowledgment
    MQ->>C: Deliver event (may repeat)
    C->>P: UpsertIfNewer(orderId, version, payload)
    P-->>C: Applied or skipped stale version
    C-->>MQ: Acknowledge after safe processing
~~~

If the API returns "success" immediately when MongoDB commits, that result **does not mean** every projection is already updated. Post-write consistency must be defined as part of the API contract and user experience.

## 6. Sync Mechanisms and Trade-offs

| Mechanism | How It Works | Strengths | Risks / Best Fit |
|---|---|---|---|
| **Cache-aside** | Read cache; on miss, read source and populate cache | Simple, cache holds only accessed data | Stale cache, stampede, race between miss and update |
| **Single-component write-through** | Writes pass through one layer managing source and cache | Centralized write control | Does not create atomic transactions across two stores; must handle step-by-step errors |
| **Direct dual write** | Write source then write copy within one request | Easy to picture initially | Crash between writes causes drift; retries and verification are very complex |
| **Transactional outbox** | Write source change and event in same transaction, relay event later | Prevents losing event-publish intent if process dies post-commit | Relay, duplicates, backlog, and consumer state must be handled |
| **Change Data Capture (CDC)** | Read changes from source log/change stream | Callers don't need to emit events manually; captures data mutations | Must manage read positions, retention, schemas, snapshots; raw DB changes lack domain semantics |
| **Snapshot/backfill** | Scan source to build fresh projections | Used for initialization or fixing data drift | Source keeps changing during backfill; needs start point, watermark, and forward sync |
| **Periodic reconciliation** | Compare source and copy state, then repair mismatches | Catches silent bugs, aids recovery | Scan cost, detection delay, requires matching rules |

**Outbox** and **CDC** can be combined: the app writes to an outbox alongside the source mutation, and CDC tails the outbox collection to publish events. The benefit is that events reflect committed business decisions; still, the pipeline needs retries and progress monitoring.

### 6.1. Why Naive Dual Writes Break Easily

Suppose a Java handler runs:

~~~text
1. MongoDB.updateOrderStatus("PAID")        -> succeeds
2. Redis.setOrderSummary(status="PAID")      -> timeout
3. API returns error or retries the whole command
~~~

At step 2, Redis might not have updated **or might have updated while the client missed the response**. Retrying the entire command without idempotency can double-execute business logic, such as charging twice or sending duplicate notifications. Not retrying leaves the cache stale.

Even if both succeed in the happy path, a process crash between steps 1 and 2 still causes drift. That is why two driver calls cannot be treated as a distributed atomic transaction.

### 6.2. What Does Outbox Solve?

With **transactional outbox**, the order mutation and the event record commit **within the same source transaction boundary**. If the transaction rolls back, neither takes effect. If it commits, the outbox record survives for the relay to pick up even if the app process dies.

Outbox **does not** make events and projections complete simultaneously; events can be delivered multiple times on relay/broker retries. A sound model pairs **at-least-once delivery**, **idempotent consumers**, backlog monitoring, and reconciliation.

With MongoDB, multi-document transactions require a deployment supporting transactions (e.g., an appropriate replica set or sharded cluster), and operations must share the same MongoDB session/transaction. An \`@Transactional\` annotation does not magically turn Redis, broker, and MongoDB writes into one transaction.

## 7. Java Example: Decoupling Business Commands from Projections

The snippet below shows a write contract using a **Spring transaction** with a MongoDB source. Implementations of \`OrderStore\` and \`OutboxStore\` belong to infrastructure; both must write inside **the same MongoDB transaction**. The example assumes the target status has already passed business rules prior to invocation.

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.transaction.support.TransactionTemplate;

record OrderStatusChanged(
    String eventId,
    String orderId,
    long orderVersion,
    String status,
    Instant occurredAt
) {}

interface OrderStore {
    // One atomic DB write: update only if version matches.
    boolean changeStatusIfVersion(
        String orderId, long expectedVersion, String nextStatus
    );
}

interface OutboxStore {
    void append(OrderStatusChanged event);
}

final class ChangeOrderStatus {
    private final TransactionTemplate mongoTransaction;
    private final OrderStore orders;
    private final OutboxStore outbox;

    ChangeOrderStatus(
        TransactionTemplate mongoTransaction,
        OrderStore orders,
        OutboxStore outbox
    ) {
        this.mongoTransaction = mongoTransaction;
        this.orders = orders;
        this.outbox = outbox;
    }

    void execute(
        String orderId, long expectedVersion, String nextStatus
    ) {
        mongoTransaction.executeWithoutResult(status -> {
            boolean updated = orders.changeStatusIfVersion(
                orderId, expectedVersion, nextStatus
            );
            if (!updated) {
                throw new OptimisticLockingFailureException(
                    "Order was changed concurrently or does not exist"
                );
            }

            outbox.append(new OrderStatusChanged(
                UUID.randomUUID().toString(),
                orderId,
                expectedVersion + 1,
                nextStatus,
                Instant.now()
            ));
        });
    }
}
~~~

Key conditions keeping this example safe:

1. \`TransactionTemplate\` must use a properly configured **MongoTransactionManager**; both adapters must share the same MongoDB resource and participate in the Spring-managed transaction.
2. \`changeStatusIfVersion\` must perform a **database compare-and-set** (e.g., filtering by \`_id\` and \`version\`, updating and incrementing version in one operation), rather than reading version then writing unconditionally.
3. \`outbox.append\` writes the event into a collection within the same transaction with a unique event ID; do not publish directly to the broker inside this transaction.
4. \`expectedVersion + 1\` merely illustrates one version-increment policy for an aggregate. Production systems must ensure all authoritative write paths obey the same rule.
5. The example omits authorization, state transition checks, validation, **command** idempotency keys, and driver config. Those belong to the real use case regardless of whether projections exist.

The payoff: upon successful commit, both the source and the **sync intent** record are saved together. Events are then forwarded by a separate relay.

### 7.1. Consumers Must Tolerate Duplicates and Out-of-Order Events

If a consumer receives:

~~~text
Order-42, version=17, status="PAID"
Order-42, version=17, status="PAID"      <- redelivered
Order-42, version=16, status="CREATED"   <- arrived late
Order-42, version=18, status="SHIPPED"
~~~

Applying everything in arrival order would "regress" the projection from \`PAID\` back to \`CREATED\`. Enforce a rule to **accept only newer versions**:

~~~java
interface OrderSummaryProjection {
    // Adapter must compare version and update atomically.
    // Returns true if applied; false if stale or duplicate.
    boolean applyIfNewer(
        String orderId, long incomingVersion, String incomingStatus
    );
}

final class OrderSummaryConsumer {
    private final OrderSummaryProjection projection;

    OrderSummaryConsumer(OrderSummaryProjection projection) {
        this.projection = projection;
    }

    void onOrderStatusChanged(OrderStatusChanged event) {
        projection.applyIfNewer(
            event.orderId(),
            event.orderVersion(),
            event.status()
        );
        // Ack only after updating or safely skipping stale event.
    }
}
~~~

**Important:** do not implement \`applyIfNewer\` as "GET version → compare in Java → SET value" when multiple consumers run concurrently, as two consumers may read the old version and overwrite out of order. Comparison and update must be atomic via the target store's primitives: conditional commands or Redis scripts per key, CAS/LWT where appropriate, or store-specific transactions/conditional updates.

Additional cases:

- **Event ID** tracks processed events when aggregate version alone is insufficient (e.g., events affecting multiple projections).
- **Monotonically increasing aggregate version** distinguishes newer vs. older updates; do not assume global ordering across aggregates.
- **Event schema version** helps consumers read old/new formats during staggered deployments.
- **Per-aggregate ordering** may need producer/partition pinning or queuing/retrying early arrivals if a projection requires the complete transition sequence.
- **Deleted state:** versions must still be tracked via tombstones or suitable watermarks. Once a cache key expires by TTL and forgets its latest version, a late-arriving stale event could resurrect outdated data.

A projection tracking only **latest state** can skip intermediate versions if newer updates carry full needed state. Projections **accumulating revenue** or storing **full state transition history** cannot arbitrarily drop events; they must enforce idempotency and gap detection per calculation semantics.

## 8. Reading Stale Data: Consistency Guarantees and User Experience

When separating source and read models, systems commonly accept **eventual consistency** on certain read paths. Define precisely what "eventually" means for users instead of assuming every screen tolerates stale values.

| Scenario | Typical Requirement | Design Direction |
|---|---|---|
| Just updated order status and viewed it | Caller expects to see the newly written status | Return new status in response, read source by ID, or bounded wait-for-version |
| Product recommendation page | Can tolerate lagged data | Asynchronously updated Neo4j/Redis projection |
| Pre-checkout inventory check | Needs accurate decision per reservation rules | Request confirmation from authoritative Inventory Service |
| Recent activity statistics | Can tolerate published lag | Cassandra read model with update timestamp/watermark |
| Revoking access permissions | Must take effect per security policy | Check authoritative source/permission version, or guaranteed revocation mechanism; avoid unchecked stale caches |

### 8.1. Read-Your-Writes and Versioning

Suppose an update API returns:

~~~json
{
  "orderId": "O-42",
  "status": "PAID",
  "version": 17
}
~~~

Immediately afterward, the client can query the read model with \`minVersion=17\`. If the copy only has version 16, the API can:

1. Wait for the projection to catch up to version 17 within a **bounded timeout**.
2. Read directly from the authoritative source when business rules allow.
3. Return \`202 Accepted\` or a "syncing" state if explicitly part of the API contract.

Never claim "read-your-writes" if the application simply reads cache without checking versions. Reading the source only delivers the guarantee when read concerns/access paths match the consistency level required.

### 8.2. Measuring Sync Lag

Useful metrics:

- **Projection lag (time):** gap between source confirmation and projection application; use reasonably synchronized clocks and consistent measurement definitions.
- **Event backlog:** volume of unprocessed records/events; also track the age of the oldest pending record.
- **Applied version / checkpoint:** version or log position safely processed.
- **Dead-letter / retry count:** failed event count, retry counts, and backoff delays.
- **Reconciliation mismatch rate:** fraction of sampled copies differing from the source.

Not every event stream has one global \`lastAppliedVersion\`; versions are usually per aggregate, while consumer checkpoints may be per-partition/stream offsets or resume tokens.

## 9. Failures, Deletions, and Recovery: The Often-Forgotten Parts

### 9.1. Failure After Source Commit

Suppose MongoDB commits successfully, yet the Java process dies before returning HTTP. The client may not know the command succeeded and resend it. Therefore, **command idempotency keys** or clearly interpreted conditional writes are required. Idempotent consumers **do not by themselves** prevent duplicate business execution at the source.

### 9.2. Broker or Projection Outage

The source can continue accepting commands if business contracts permit, while the outbox accumulates. The system needs:

- Bounded and monitored outbox size, backlog, and lag duration.
- Backoff retries for transient errors; distinguishing invalid payloads, incompatible schemas, and connection errors.
- Not deleting outbox events before meeting delivery confirmation requirements.
- Replay and reconciliation workflows; avoiding infinite retry loops on a *poison message*.
- Criteria for shedding load or rejecting commands when sync lag breaches commitments.

These decisions sit at the application–infrastructure boundary and cannot be solved merely by raising driver timeouts.

### 9.3. Authorized Deletion and Sensitive Data

When a user requests data deletion under applicable policy, deleting at the source **is not enough** if copies reside in caches, indexes, graphs, backups, and event logs. Map all data locations, propagate deletion or anonymization signals to copies, and track deletion status alongside retention policies.

For asynchronous projections, \`Deleted(version=20)\` must defeat a late-arriving \`Updated(version=19)\`. If deletions are represented by **tombstones**, keep them long enough to prevent old events from resurrecting records. Backups must be handled per designed retention/restore procedures.

### 9.4. Safely Rebuilding Projections While the Source Mutates

Rebuilding a projection from the entire source should not start by scanning an actively written table while assuming point-in-time consistency.

A typical procedure:

1. Establish a **sync point (checkpoint/watermark)** or consistent snapshot matching the source engine.
2. Build the new projection from snapshot/backfill without disrupting the live read projection.
3. Consume and apply mutations occurring after the chosen mark; handle duplicates and ordering.
4. Compare counts, checksums, or business invariants between source and projection where verifiable.
5. Switch read traffic to the new projection, monitor errors, and keep rollback capability.

Feasibility of snapshot + change stream depends on engine capabilities, log retention, and write semantics; design and test against the real technology. Application wall-clock time cannot serve as a reliable checkpoint without corresponding synchronization guarantees.

## 10. Indexes, Data Models, and Copy Costs

Duplication exists for **specific access paths**. Define what will be queried before copying data.

| Target Store | Representation Example | Optimized Read Path | Costs to Account For |
|---|---|---|---|
| **Redis** | \`order:summary:{id}\` with TTL | Fast access by order ID | RAM, eviction policy, cache sync/invalidation, cache misses |
| **MongoDB** | Document storing purchase-time line item and address snapshots | Whole-order read by \`_id\` | Document size, repeated updates, indexes, document size limits |
| **Cassandra** | Timeline partitioned by \`(customerId, timeBucket)\` | Customer events over a time range | Wide/hot partitions, tombstones, compaction, replicas |
| **Neo4j** | Relationship \`(:User)-[:BOUGHT]->(:Product)\` | User–product and related-item traversal | High-degree nodes, start-node indexes, edge update costs |

For example, an \`OrderPaid\` event goes to Cassandra to build a timeline. The consumer must establish **partition key, clustering key, and duplicate-write protection** beforehand. Picking one partition for all users' orders skews access; splitting by \`customerId\` and time bucket makes sense when the primary query views one customer's history over a time window.

Duplication also increases:

- **Write amplification:** one business change triggers multiple writes, index updates, and network transfers.
- **Storage amplification:** multiple data versions, replicas, caches, logs, and backups.
- **Operational complexity:** sync jobs, observability, versioning, incident response, and on-call burden.
- **Schema evolution cost:** when field names or semantics change, multiple consumers must upgrade in coordination.

Benefits must be proven via **read latency, throughput, scalability, or query simplicity**, weighed against these added costs.

## 11. Decision Checklist Questions

Before adding another copy, complete this table for your use case:

| Question | Minimum Answer Required |
|---|---|
| **Which query** does the copy serve? | Inputs, filters, sorting, result count, and SLO |
| Can an index/projection at the source suffice? | Simpler options tried and measured results |
| **Who owns** the data and each attribute? | Service/use case name, authoritative source, owner |
| How many places accept **write commands**? | One clear write path; exceptions have concrete reconciliation rules |
| How is it synchronized? | Outbox, CDC, cache-aside, batch/snapshot, or combination |
| How are lost, duplicate, out-of-order events handled? | Versions, idempotency, checkpoints, retries, and replay |
| How stale can readers tolerate? | Staleness SLO, fallback, read-your-writes when needed |
| How to **delete and rebuild** data? | Rebuild procedure, verification, retention/tombstones |
| What are the added costs? | Storage, replicas, write load, network, staffing |
| How do you detect drift? | Lag metrics, reconciliation, and concrete alerts |

If owners and recovery paths are not yet clear, avoid opening extra write paths into copies. Still, a simple cache can be used safely when backed by TTLs, a clear source, and proper invalidation/rebuild paths.

## 12. Application Exercise

**Context:** a Java sales platform stores orders in MongoDB, serves fast history pages from Redis, records status change timelines in Cassandra, and manages product–customer-group relationships in Neo4j. Previously, controllers wrote simultaneously to MongoDB and Redis, occasionally leaving order status displayed inaccurately.

**Tasks:**

1. Identify the authoritative source of \`Order.status\`, purchase-time price, and customer-group relationships. Note how ownership can vary by attribute.
2. Diagram the \`PAID\` write path from application service to source, outbox, and projections. Define when the API is allowed to report write success.
3. Design an event carrying \`eventId\`, \`orderId\`, \`aggregateVersion\`, \`status\`, \`occurredAt\`, \`schemaVersion\`. Explain each field's role.
4. A consumer receives version 8, then 7, then duplicate 8, then 9: what should the projection state be after each? For an append-only timeline, is the handling identical to a latest-state cache?
5. Specify handling when Redis is unreachable for 15 minutes, a Cassandra consumer crashes after writing but before ack, and an order is deleted by policy.
6. Propose two operational metrics measuring projection **freshness and correctness**, plus a periodic reconciliation workflow.

**Solution hints:**

- \`Order.status\` is confirmed by Order Service and the authoritative order store; Redis cache is read-only. Purchase-time price is an order snapshot; current list price belongs to Catalog/Pricing. Customer-group relationships may belong to Relationship Service if it owns that business domain.
- Commands write to MongoDB and the outbox in the same source transaction; the API may confirm **persisted to source** after commit. Redis/Cassandra/Neo4j sync asynchronously via consumers under the published consistency contract.
- For a **latest-state projection**, version 8 applies, version 7 and duplicate version 8 are ignored, and version 9 replaces version 8. Version checks must be atomic. For an **event timeline**, each event must be stored once by event ID or unique event key—do not discard version 7 just because version 8 arrived if full history is required.
- Redis outages can route API reads to the source or return fallback data per SLO; consumers continue bounded processing and replay. Cassandra writes completed prior to ack must be safely idempotent. Deletions must propagate to copies while guarding against stale events.
- Track **event age/lag** and **mismatch rate** by reconciling sampled order IDs between projections and source. When lag rises, diagnose whether bottlenecks sit in outbox, broker, consumer, or target store.

## 13. Key Takeaways

Intentional data duplication means **trading write load, storage, and sync complexity for better read paths**. It succeeds when the system defines clearly which data is authoritative, who may mutate it, how copies refresh, and what happens when copies disagree.

In Java applications accessing MongoDB, Redis, Cassandra, and Neo4j, keep **business rules and authoritative sources on the write path**, while adapters, drivers, and projections implement tailored read paths. Outbox/CDC, idempotency, versioning, and reconciliation make data movement recoverable—but never replace upfront decisions on ownership, acceptable freshness, and required correctness.
