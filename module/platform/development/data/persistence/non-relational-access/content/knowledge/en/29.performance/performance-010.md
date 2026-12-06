# Optimizing While Still Meeting Data Correctness and Durability Requirements

## 1. Placing Performance Inside the Data Contract

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Each database engine has distinct data organization, consistency models, durability mechanisms, and transaction support. When selecting drivers, indexes, query patterns, caches, batches, or scaling strategies, the goal is never simply making operations faster; results must remain **correct** under business rules and **durable** to the committed level.

For instance, an ordering service might read inventory from a cache in 2 ms instead of MongoDB in 20 ms. If the cache returns a stale quantity and the service accepts two final orders for the same item, higher speed has been traded for a business bug. Similarly, an API returning HTTP 200 the instant it writes to Redis memory can look blazing fast, yet if data has not reached the required durability level, a crash can invalidate that confirmation.

A verifiable way to state a performance target:

> **Cut order-creation API p95 below 200 ms at target load while never overselling inventory, never charging twice on retries, and never confirming an order before its state reaches the agreed durability level.**

Numbers in examples are illustrative practice targets, not universal standards.

After this lesson, learners can:

- Translate "data correctness" and "data durability" into testable invariants and guarantees.
- Analyze impacts on correctness, consistency, and durability when altering caches, read/write concerns, consistency levels, transactions, retries, or batches.
- Pick optimization tactics suited to MongoDB, Redis, Cassandra, Neo4j, and cross-store relationships.
- Measure outcomes and run fault tests to confirm a performance change still honors the data contract.

## 2. Distinguishing the Properties to Protect

**Correctness** means data and operation outcomes obey business rules: inventory never goes negative, balances are never debited twice, and an order never transitions illegally from `CANCELLED` back to `PAID`. A database can store and read data "consistently" per its own rules while the application still corrupts state due to missing concurrency checks or unsafe retries.

**Observable consistency** defines which values reads at different times and nodes may observe. Examples: reading committed data that may be stale, read-your-own-writes, or linearizable reads/writes within supported scope. Consistency is part of the correctness contract, not a strict synonym for correctness.

**Durability** answers: once the system reports a write succeeded, which failure modes will the data survive? Writing to RAM, appending to an on-disk log, acknowledging across multiple replicas, and holding independent backups/restores are distinct tiers. Having backups does not mean every acknowledged mutation is already safe.

**Atomicity** means a unit of change is applied either completely or not at all. Single-document atomicity does not automatically extend into a transaction across two documents, two collections, or two independent databases.

**Fault tolerance and recovery** describe behavior when nodes, networks, processes, or whole zones fail. A write acknowledged under one setting does not imply survival against every disaster; define failure domains and recovery objectives (RPO/RTO).

| Business requirement | Invariant or required observation | Verification example |
| --- | --- | --- |
| Never oversell inventory | Every successful reservation satisfies available ≥ 0; total reserved never exceeds stock | Concurrent clients ordering the same SKU |
| Prevent duplicate operations | Same `requestId` produces at most one business effect | Resending request after timeout or lost response |
| Read-your-writes | User updating an address sees the new address in confirmation flow | Write followed by read via replica or cache |
| Order durability | Orders confirmed created survive faults covered by the contract | Process kill or node failover right after ACK |
| Event history | Every critical state transition can be reconciled or replayed | Network drop between commit and event publish |
| Analytics & reporting | Allowed to lag a few seconds without breaking ordering logic | Compare eventual reports against source data |

Not every screen must read the latest state, nor must every write synchronize with every external system. Explicitly define **where** stale data is acceptable, **for how long**, **who** reconciles discrepancies, and **when** data counts as committed.

## 3. Establish the Contract Before Optimizing

Before tuning driver settings or storage layouts, fill out a contract table per operation type:

| Operation | Non-negotiable correctness | Acceptable freshness | Durability requirement | Permitted optimizations |
| --- | --- | --- | --- | --- |
| Reserve an item | Never drop inventory below 0; retries never reserve twice | Decision based on atomically updated state | Persist reservation before reporting success | Conditional updates, indexes, fewer round trips |
| Browse product catalog | Never show wrong IDs or prices if price drives checkout | Few seconds stale per policy | Cache rebuildable from source | Redis cache, pagination, precomputation |
| Payment | Never charge twice for the same request | Fresh enough to decide safely | Traceable through failures | Idempotency, transaction/outbox, bounded retries |
| Update recommendation graph | Graph edges obey application constraints | Can update with lag | Recoverable from events or source | Async writes, batching into Neo4j |
| Operational reports | Accurate totals per defined window and rules | Measurable lag acceptable | Input events must be replayable | Query-aligned Cassandra tables, background aggregation |

For each row, state **scope** (single record, partition, transaction, data region, or whole system), **success conditions**, and **handling when write completion is uncertain**. This becomes the yardstick for evaluating every latency-reduction proposal.

## 4. Understand Each NoSQL Engine's Guarantee Model

### 4.1. MongoDB: Atomic Documents, Transactions, and Read/Write Concerns

MongoDB guarantees atomicity for a write operation on a **single document**, even when modifying multiple fields inside it. Grouping fields that always update together into one document can reduce multi-document transaction needs. Still, giant documents, unbounded arrays, or heavy contention on one document perform poorly; never cram everything into a single document.

**Write concern** sets acknowledgment depth. For example, **`w: "majority"`** waits for a majority of voting members to record the change per replica set semantics and config, reducing the risk of losing acknowledged writes on primary elections. **`j: true`** requests journal acknowledgment where supported; understand your deployment's journaling and durability contract. **`readConcern: "majority"`** favors majority-committed data yet does not guarantee every read sees the latest write across clients. If business logic requires linearizable reads on one document under supported conditions, consider **`readConcern: "linearizable"`** paired with matching write concerns, accepting higher latency and lower availability.

**Multi-document/multi-collection transactions** keep related mutations atomic, though long-held transactions increase conflicts and resource contention. When using transactions, design retry paths, handle unknown commit outcomes, and keep business-level idempotency. Driver retryable writes do not replace idempotency keys across every API flow.

Java example with the MongoDB synchronous driver: decrement stock via **one atomic conditional update** instead of a race-prone "read quantity then write back" sequence:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;

public final class InventoryRepository {
    private final MongoCollection<Document> inventory;

    public InventoryRepository(MongoCollection<Document> inventory) {
        this.inventory = inventory;
    }

    public boolean reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }
        return inventory.updateOne(
            and(eq("_id", sku), gte("available", quantity)),
            Updates.inc("available", -quantity)
        ).getModifiedCount() == 1;
    }
}
~~~

Checking **`available ≥ quantity`** and decrementing happen atomically on the same document; two concurrent buyers claiming the last unit cannot both pass. Ensure an appropriate index supports the filter (`_id` is indexed by default here).

**Critical limitation:** this snippet protects the quantity invariant yet **is not idempotent**. If the database succeeds and the client loses the response, retrying the same `requestId` deducts stock a second time. Real order flows must record a unique `requestId` alongside the reservation outcome—typically via a unique constraint and suitable transaction, or a document model holding reservation records updated atomically—and check for existing outcomes on retry rather than repeating unsafe deductions.

### 4.2. Redis: Atomic Commands Do Not Equal Durable Writes

Redis excels at caching, short-lived counters, and low-latency key-value access. Single commands like **`INCR`** run atomically within the handling Redis instance; **`MULTI/EXEC`**, **`WATCH`**, or Lua scripts handle certain multi-command logic. Yet execution atomicity is distinct from surviving a crash.

Choose persistence policies based on data criticality:

- **Persistence disabled:** in-memory values can vanish on process or host failure.
- **RDB snapshots:** useful for point-in-time recovery, though mutations after the latest snapshot may be missing from disk.
- **AOF:** logs mutating commands; fsync policies like **`everysec`** vs **`always`** trade write overhead against crash-loss windows, also depending on storage hardware and failure modes.
- **Replication and `WAIT`:** lets a client wait for replicas to acknowledge receiving writes; **`WAIT` does not turn Redis into a consensus transaction engine and does not guarantee replicas fsynced or zero loss on failover**.

If inventory, balances, or payment states require durable storage, never move them to Redis merely for speed. A sounder architecture uses Redis as a cache/accelerator while keeping decision-critical records in a store with explicit consistency and durability guarantees.

**Cache-aside** typically works like this:

~~~text
READ:  cache hit -> return data per permitted policy
       cache miss -> read source -> populate cache with TTL -> return

WRITE: update source with required acknowledgment
       -> invalidate or update cache safely
       -> return result
~~~

Even deleting cache after a write has a race: a reader fetches an old value from the source, the writer updates and deletes cache, and the reader writes the stale value back into cache. When fresh reads are mandatory, bypass cache on business-critical paths, use versioned/conditional cache updates, or verify invalidation designs. TTL bounds typical entry age rather than providing strong consistency.

### 4.3. Cassandra: Consistency Levels, Replicas, and Conditional Writes

Cassandra distributes data by partition and replication factor. Consistency levels specify how many replicas must respond to reads or writes. In a datacenter with **RF = 3**, reading and writing at **`LOCAL_QUORUM`** typically requires two local replicas to respond, intersecting read and write replica sets under normal operation. Still, **`LOCAL_QUORUM`** does not eliminate concurrency hazards: Cassandra resolves conflicts by timestamp, so concurrent read-modify-write races can still cause lost updates without proper design.

When writes must check conditions consistently, evaluate **Lightweight Transactions (LWT)** such as **`INSERT ... IF NOT EXISTS`** or **`UPDATE ... IF ...`** using Cassandra's consensus protocol, accepting the extra latency cost. Never rely on Java-level "SELECT then UPDATE" as a race guard.

Speeding up writes by lowering consistency to `ONE` cuts wait times while altering visibility and fault tolerance. If business rules demand majority-replica confirmation within a datacenter, `ONE` breaks that contract. Inspect `durable_writes`, commit logs, disk faults, timeouts, read repair, and recovery before claiming a write is durable.

Query-driven **partition keys** prevent multi-partition scans, yet avoid funneling an entire hot account into an unbounded partition. TTLs fit bounded-lifecycle data, though tombstone deletions burden reads and compaction; never treat TTL as a substitute for auditable deletion or mandatory retention rules. Likewise, Cassandra `BATCH` does not simply make all inserts faster: cross-partition batches load coordinators and serve atomicity/coordination goals different from bulk ingestion.

### 4.4. Neo4j: Graph Transactions and Causal Reads

Neo4j supports ACID transactions for graph operations within a database. When tuning traversals and edge writes, keep related mutations inside an appropriate transaction; never split one logical change across two independent commits when business rules demand all-or-nothing outcomes.

In Java, **`Driver`** is shared across the application lifecycle, while **`Session`** is created short-lived per unit of work. Driver-managed transactions can rerun transaction functions on transient failures, so callbacks must never directly call non-idempotent payment gateways or email senders.

In clusters, **bookmarks** enable causal consistency so subsequent reads wait to observe prior writes, depending on bookmark propagation and config. Read-only recommendation paths tolerant of slight lag can use looser read paths to offload traffic; confirming a newly created relationship must preserve the visibility promised to the user.

Graph tuning starts with **`EXPLAIN`/`PROFILE`**, indexes, and constraints for starting nodes, plus bounding traversal depth and result counts. A fast graph query that skips relationship filters or reads stale state during a critical decision fails correctness.

## 5. Speed-Up Tactics and Safe Operating Conditions

| Technique | Expected benefit | Data risk | Conditions for acceptance |
| --- | --- | --- | --- |
| Cache reads in Redis | Lower latency and source load | Stale reads, invalidation races | Classify stale-tolerant operations; TTL/versioning and strict read paths |
| Asynchronous writes | API waits less | Reporting success before surviving crashes | Acknowledge only true durability level; use durable queues/logs |
| Lower write concern / consistency level | Fewer replica waits | Higher risk of losing ACKed writes or stale reads | Allowed only by business contract and failure model |
| Batching and bulk writes | Fewer round trips and less overhead | Partial success, duplicate retries, oversized transactions | Track per-item outcomes; idempotency; batch caps; transactions where needed |
| Denormalization, precomputed views | Faster reads | Divergent copies, harder updates | Clear source of truth; events/outbox; reconciliation and repair |
| Larger pools / concurrency | More parallel work | Contention, timeouts, and overload worsen latency | Measure pool wait, in-flight, p95/p99, DB resources; cap queues |
| Extra replicas, sharding | Spread reads, storage, and load | Replica lag, complex cross-shard ops | Proper routing/consistency, failover tests, hot-partition controls |
| Tight read/write timeouts | Stop holding threads too long | Write outcome may be **unknown** on client timeout | `requestId`, status lookup, and safe retries |
| Payload compression and field projection | Less bandwidth, decoding, memory | Dropping fields needed for invariant checks | Keep all fields required for decisions and verification |

Never optimize based on a single latency number. Cutting p50 while p99 and lost-state errors climb is an unacceptable result.

## 6. Scenarios That Commonly Break After Speeding Up

### 6.1. Concurrent Read–Modify–Write

~~~text
Current inventory: 1

Client A: reads 1
Client B: reads 1
Client A: writes 0 -> confirms reservation
Client B: writes 0 -> confirms reservation
                 => both requests accepted
~~~

Prevent this with atomic conditional updates, transactions, compare-and-set, or store-native conditional operations. In-JVM locks do not protect across multiple application instances.

### 6.2. Timeout Does Not Prove Write Failure

~~~text
Client sends write -> Database commits -> network drops ACK -> Client times out
                                           |
                                           v
                                     Client retries?
~~~

Retrying a "deduct 100,000 VND" call without a `requestId` guard can double-charge. For non-idempotent operations, attach unique business keys and store outcomes so retries return the original result; on unknown states, inspect committed state before creating new effects. Pair with total deadlines, backoff, and retry caps to avoid retry storms.

### 6.3. Two Systems Do Not Commit Together

~~~text
MongoDB: saves order successfully
      |
      X (process crashes)
      |
Broker: never receives "OrderCreated"
      |
      v
Cassandra/Neo4j: projections never updated
~~~

Writing to a database and publishing an event in two separate steps leaves that gap. When downstream stores serve search or reporting, a **transactional outbox** helps: commit the business change and an outbox record in the same transaction **at the source database**, letting a worker republish outbox entries until acknowledged. Consumers must be idempotent, version/order-aware, and backed by reconciliation. An outbox prevents losing committed source events, yet **does not create a distributed atomic transaction across MongoDB, Redis, Cassandra, and Neo4j**; convergence lag remains.

### 6.4. Out-of-Order Cache Updates

Even **database commit -> delete cache** can race with a slow reader. When fresh post-update reads are mandatory (such as final price at checkout), decide directly on the authoritative store or version-guarded data rather than trusting a TTL cache.

### 6.5. Acknowledging Before Durability

An in-memory queue or a Redis instance without suitable persistence runs fast, yet cannot honor "success means never lost." If an API intentionally returns **202 Accepted** for async workflows, define explicitly what "accepted" guarantees and what status users must await for completion. Switching 200 to 202 solves nothing if accepted work can still vanish silently.

## 7. Reference Design for an Order Service

Suppose a Java application uses:

- **MongoDB** as authoritative source for order state and inventory needing atomic updates/transactions.
- **Redis** to cache product catalog details for browsing screens where bounded staleness is allowed.
- **Cassandra** to store normalized event data for timeline reads and analytics queries.
- **Neo4j** to store product recommendations and entity relationship paths.

~~~text
               +---------------------+
               | Java Order API      |
               +----------+----------+
                          |
                   unique requestId
                          |
                          v
      +------------------------------------------+
      | MongoDB: transaction/atomic update       |
      | - Check and reserve inventory            |
      | - Write order, status, idempotency key   |
      | - Write outbox event                     |
      +----------------------+-------------------+
                             |
                   commit confirmed
                             |
                +------------+-------------+
                | Return result per contract|
                +--------------------------+
                             |
                    Outbox publisher
                             |
                        Event broker
                             |
             +---------------+---------------+
             |                               |
     Cassandra projection           Neo4j projection
       (events/history)             (recommendations)

  Redis product cache: fast browsing reads;
  never use cache to decide inventory reservation.
~~~

**The critical write path** pays extra cost for correctness guarantees: require a `requestId`; mutate via transactions or conditional atomic updates; choose write concern per fault-tolerance targets; only then return success. If a client disconnects after commit, the same `requestId` must read back the prior outcome without creating a second order. Reporting and graph projections process asynchronously with bounded lag and replayability.

**Different read paths hold different guarantees:** product pages allow caching; reservation confirmation reads the source or committed state; Cassandra reports state last-updated timestamps without driving transactional decisions; graph suggestions are eventually consistent projections.

**Architectural constraint:** assign one authoritative store per invariant. Letting two datastores independently decide stock deductions demands extra distributed coordination at steep cost. Across multiple services, sagas and compensations can help, though compensation cannot perfectly undo external side effects like physical shipping or settled charges.

## 8. Measuring Performance, Correctness, and Fault Survival Together

### 8.1. Baselines and Controlled Change Tests

1. **Define the workload.** Record read/write counts, hot/cold key distributions, payload sizes, per-API p95/p99 targets, Java instance counts, and database topologies. Include cache misses in tests.
2. **Write testable invariants.** Examples: no negative inventory; at most one successful order per `requestId`; total reserved ≤ recorded stock.
3. **Measure the baseline.** Record consistency/durability settings, caching strategy, transactions, timeouts, retries, and error rates as the reference for every comparison.
4. **Change one factor at a time.** For example, add catalog caching or adjust batch size while holding dataset and offered rate fixed. Run sufficient warm-up and measure in steady state.
5. **Inject faults and verify recovery.** Kill processes after ACK, step down primaries, sever links, throttle replicas/brokers, restart consumers, and replay duplicate `requestId`s. Reconcile data after stabilization.
6. **Evaluate on both axes.** Accept an optimization only when latency/throughput improve or hit targets while all invariants and durability guarantees remain intact.

### 8.2. Metrics to Observe

| Group | Metrics | Question |
|---|---|---|
| API performance | RPS, p50/p95/p99, timeouts, 4xx/5xx rates | Does it improve under realistic load and peaks? |
| Resources | CPU, RAM, GC pauses, connection pool wait, in-flight, queue depth | Did the bottleneck merely move from DB to app? |
| Database | Query latency, slow queries, lock/write conflicts, replication lag, disk I/O | Is the bottleneck queries, resources, or replication? |
| Correctness | Invariant violations, duplicate effects, lost updates, projection errors | Are results still right after concurrency and retries? |
| Freshness | Cache age, replica lag, outbox lag, convergence time | Does worst-case staleness exceed the contract? |
| Durability & recovery | ACKed writes lost, unpublished backlog, replay/recovery, measured RPO/RTO | Does the system keep its promises under expected faults? |

Measure p95/p99 at both the API caller and database layers; buffering writes can make the API look temporarily faster while commit latency, backlogs, or projection lag worsen.

### 8.3. Test Scenario Matrix

| Scenario | Action performed | Expected verification |
|---|---|---|
| Concurrent claims on last 1 unit | 100 parallel requests for the same SKU | At most one reservation succeeds; stock never negative |
| Lost response after commit | Commit completes, drop link before ACK | Retrying same `requestId` does not duplicate effects |
| Failover after acknowledged write | Write with target durability, step down primary | Committed data survives per published guarantee |
| Stale cache racing with updates | Delay old reader behind writer | Business decision path never uses overly stale values |
| Consumer stopped for 5 minutes | Keep producing events, restart consumer | Projections catch up without gaps or duplicates; lag measured |
| Retry storm | Increase DB latency until clients time out | Queues stay bounded; requests shed/rejected per policy |
| Schema or index migration | Run migration under live load | Query results and constraints stay valid before and after |

When reconciling, do not merely count rows. Compare **values and relationships**: total quantities, valid state transitions, `requestId`s, versions, event ordering, foreign references, and acknowledged records. Lost or duplicated data can hide behind matching row counts.

## 9. Hands-On Exercise: Deciding Whether to Relax Consistency for Latency

A team operating an order service tests three configurations. Goals: **order-creation p95 < 180 ms** at target traffic, **zero overselling**, **at most one effect per `requestId`**, and **zero lost confirmed orders across the specified failover faults**.

| Configuration | Order & inventory write path | Catalog read path | What to verify |
| --- | --- | --- | --- |
| A — Baseline | MongoDB conditional update/transaction; write concern per fault tolerance spec | Read MongoDB | Baseline correctness and durability; current latency |
| B — Preserve safety, optimize reads | Keep write level and invariant checks intact | Redis cache for catalog; source reads for final price/stock | Browsing p95 drops while order confirmation stays accurate |
| C — Relax write guarantees | Weaken write concern or ACK before durable write | Redis cache | May run faster; verify whether acknowledgment rules were violated |

**Task 1:** send at least 50 concurrent requests for a SKU with only 3 units left. Use a unique `requestId` per request, then intentionally replay several `requestId`s. Measure successful reservations, `requestId`s causing more than one effect, and remaining inventory.

**Task 2:** run the identical workload on A, B, and C. Record p50/p95/p99, throughput, cache hit rate, MongoDB write conflicts/latency, and connection wait times. Never declare a config compliant from p95 alone.

**Task 3:** terminate a node/process right after writes are acknowledged, then read back all `requestId`s and outcomes. Compare actually committed data, client-observed results, and system recovery. If C fails fault-tolerance checks, reject C even if it is faster.

**Task 4:** pause the consumer updating Cassandra and Neo4j, then resume it. Verify projections converge, deduplicate properly, and report lag. Add a maximum convergence time to acceptance criteria for reporting and recommendation pages.

**Task 5:** recommend a final configuration grounded in the evidence table. Option B can be chosen if caching serves only stale-tolerant reads, order creation preserves its contract, and all fault tests pass. The fastest configuration is not automatically the right configuration.

### Self-Check Questions

1. Why should MongoDB's **`readConcern: "majority"`** not be interpreted as "every read sees the absolute latest write"?
2. Why does Cassandra **`LOCAL_QUORUM`** not automatically eliminate all read–modify–write race conditions?
3. If Redis reports a successful write and **`WAIT`** returns enough replicas, why must persistence and failover still be checked before promising zero data loss?
4. Why should a driver-retried transaction never contain a non-idempotent payment service call?
5. What gap between saving an order and publishing an event does an outbox close? Does it turn separate databases into a single shared transaction?
6. When throughput increases alongside rising duplicates and projection lag, what changes must be audited before releasing?

## 10. Operating Principles

NoSQL optimization must begin from the **data contract**: invariants, acceptable freshness, durability tiers, failure domains, recoverability, and the exact meaning of an ACK. Only then apply speed-ups: aligned indexes, lean projections, reused clients, bounded concurrency, caches on stale-tolerant reads, controlled batching, and transactions or conditional operations where required.

For MongoDB, Redis, Cassandra, and Neo4j, respect each driver and datastore's true semantics instead of forcing one generic setting. Never silently trade an implicit business guarantee for a few milliseconds of latency; make every consistency or durability change explicit, test it under concurrent load and faults, and re-measure against the same acceptance criteria. An optimization succeeds only when the system is **faster while data remains accurate and recoverable as promised**.
