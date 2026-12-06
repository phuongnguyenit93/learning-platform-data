# Using a Generic Repository That Hides Critical Per-Store Guarantees

Suppose a Java application defines a single `Repository<T, ID>` with `save()`, `findById()`, `delete()`, and `findAll()`, and reuses that same interface for MongoDB, Redis, Cassandra, and Neo4j. The business code looks tidy and makes switching storage engines seem effortless. Yet method names do not tell you how durably a record is persisted, whether a read can return stale data, whether updates protect against concurrent overwrites, whether keys expire, or whether an operation touching multiple records is truly atomic.

In the **Common Pitfalls** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we analyze the design flaw of **using a generic repository that hides critical per-store guarantees**. The scope covers Java applications using **MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph)**, including driver selection, read/write design, consistency, transactions, retries, indexing, scaling, and error handling. The goal is not to ban all shared interfaces: the goal is to make *the Java code's contract accurately state what the underlying data store and implementation actually guarantee*.

## 1. Why Does CRUD Look Identical on the Surface Yet Differ in Semantics?

An abstraction often starts with an example like:

~~~java
public interface GenericRepository<T, ID> {
    T save(T entity);
    java.util.Optional<T> findById(ID id);
    void deleteById(ID id);
    java.util.List<T> findAll();
}
~~~

This interface may work fine to cut boilerplate for trivial tasks. However, it **leaves critical questions unanswered**:

1. Is `save()` an insert, upsert, replace, partial update of allowed fields, or event append? Does it check versions/collisions?
2. When `save()` returns, was it acknowledged by one node, a majority of replicas, or merely queued in a buffer? Can the write be lost on failover?
3. Does `findById()` read from a primary, replica, cache, coordinator, or graph query? Can the caller see its own just-completed write?
4. Does `deleteById()` perform a physical delete, write a tombstone, set a TTL, delete a node along with its relationships, or remove a cache entry?
5. Does `findAll()` scan the entire dataset or run a bounded indexed query? Does it guarantee consistent ordering or a snapshot while paginating?
6. Does a timeout error mean the operation definitely did not apply, or could it have applied while the response was lost?
7. If the repository is swapped to another engine, which business invariants remain upheld and which ones break?

The danger comes from **implicit assumptions**: calling the same method leads callers of the interface to expect identical guarantees. A good abstraction must publish its *postconditions* and *failure modes*; unifying method names alone is not enough.

## 2. Differences That Cannot Be Hidden Behind the Word “save”

| Aspect | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Primary storage unit | Document in a collection | Key and value or data structure at key | Row/partition by CQL primary key | Node, relationship, property |
| Local updates | Writes to **a single document** are atomic | Single commands execute atomically on a Redis server; Lua/MULTI per Redis semantics | Writes per row/partition; conditional updates require suitable mechanisms like LWT | Operations inside a database transaction, can touch multiple nodes/edges |
| Duplicate-write semantics | Insert may fail with duplicate key; upsert/replace per filter | `SET` can overwrite; `SET NX` sets conditionally; TTL requires explicit handling | `INSERT`/`UPDATE` typically have upsert semantics; conflicts resolved by timestamp/cell | `CREATE` creates new entities; `MERGE` matches or creates a pattern conditionally |
| Reads and freshness | Read preference/read concern, sessions, and topology | Primary/replica reads; replication and failover affect freshness | Consistency level per request and replication factor | Transactions, routing, and causal consistency/bookmarks when appropriate |
| Durability | Write concern, journaling, replica set, and configuration | RDB/AOF, fsync settings, replication, and failover | Commit log, replica acknowledgment, consistency/topology | Transaction commit, cluster configuration, backups, and roles |
| Expiration or deletion | TTL index with background deletion; `$unset`/delete | TTL, eviction policy, `DEL`/`UNLINK` | TTL can create tombstones and undergo compaction | Properties can be removed when set to null; nodes/relationships have graph constraints |
| Dominant query style | Filters, indexes, aggregation, document model | By key, data-structure commands; scans carry cost | Queries by partition/clustering keys, access-pattern modeling | Pattern matching, traversal, indexes, graph queries |
| Common bottlenecks | Indexes, document size, shard key, read/write concern | Hot keys, memory/eviction, event loop, network | Hot/large partitions, tombstones, compaction, consistency | Traversal fan-out, query plans, page cache, lock contention |

This is a **reference guide**, not a claim that every engine configuration always provides one fixed level of consistency or durability. For instance, “writing to Redis succeeded” does not prove data survives failover; “Cassandra has multiple replicas” does not mean every operation is linearizable; “MongoDB has transactions” does not mean every `save` call ran inside a transaction.

Certain guarantees are **properties of an operation with specific parameters and topology**, not fixed labels attached to an entire DBMS. Therefore, you must define the conditions required by callers and the conditions satisfied by each adapter.

## 3. Six Design Flaws Caused by an Overly Generic Repository

### 3.1. Lost Updates Because “save” Is Unconditional

Two requests concurrently read inventory equal to 10:

~~~text
Request A                              Request B
read quantity = 10                     read quantity = 10
compute remaining = 9                  compute remaining = 8
save(quantity = 9)                     save(quantity = 8)

Final result may be 8 or 9;
it fails to reflect both sales operations accurately.
~~~

If `save()` means “overwrite the current object”, it does not express **atomically decrement inventory when enough stock remains**. The proper mechanism depends on the engine and requirements:

- **MongoDB:** atomic conditional update on the same document—for instance, filtering on sufficient quantity and using `$inc` to decrement; check matched/modified counts. If multiple documents plus an event must be written, design transactions/outbox per deployment conditions.
- **Redis:** commands like `DECRBY` are atomic on a single key, yet *by themselves* do not reject negative numbers. You can check the condition and decrement inside a Lua script, while handling idempotency and durability/failover separately.
- **Cassandra:** ordinary read-then-`UPDATE` does not protect against racing writers. If compare-and-set on a row/partition is required, use a **lightweight transaction (LWT)** with a condition and inspect the `applied` result; its cost and guarantee scope must be acceptable.
- **Neo4j:** modifying properties and creating relationships requires transactional queries, locks/constraints, or proper versioning; `MERGE` does not automatically solve all business contention.

**Common root cause:** the business invariant “never sell more than remaining stock” cannot be proved simply because every engine has a `save(Entity)` method.

### 3.2. Assuming Reads After Writes Always See the Latest Write

A `findById()` method does not disclose its read path. With MongoDB, read preference can route requests to a secondary; with Redis reading from replicas, data may not yet be replicated; with Cassandra, consistency level determines which replica set responds; with Neo4j, queries across sessions/roles may need causal bookmarks when read-your-writes is required.

Example after an update operation:

~~~text
HTTP PATCH /orders/O-7  -> 200
HTTP GET   /orders/O-7  -> stale status
~~~

This may be **permissible behavior** under the chosen consistency, or a violation of the SLO/contract if the application promised read-your-writes. An interface must not implicitly promise “strongly consistent” when the real adapter does not satisfy it. Where sessions, tokens, or consistency levels exist, fix the usage path explicitly and test under a realistic topology.

### 3.3. Blind Retries on Timeout Create Duplicate Transactions

A timeout means **the caller did not receive a result in time**; it does not prove the write failed. The command may have applied on the server while the response was lost. If a generic repository blindly retries every `save()` call, a payment or reservation can execute twice.

Distinguish clearly:

| Scenario | What Can a Retry Do? | Proper Handling |
| --- | --- | --- |
| Pure read that can be re-executed | Usually safe to retry with limits | Timeout budget, backoff with jitter, measure retries and real load |
| `SET key value` overwriting entire identical payload | Value-idempotent, yet still affects TTL, revisions, or related events | Inspect all side effects, not just the final value |
| `INCR`, `DECRBY`, append, unconditional edge creation | Retrying can apply a second time | Idempotency keys and prior-processing checks |
| Update with expected revision | Retry may hit a conflict after the first succeeded | Re-read state, distinguish “already applied” from “modified by someone else” |
| Transactional write where caller lost commit response | Uncertain whether commit succeeded | Track transaction outcome, idempotency, reconcile |

**Idempotency** is a property of a *business operation* upon receiving a duplicate request, not an automatic driver checkbox. An adapter should surface rich enough results/exceptions for the application to decide whether to retry, reconcile, or return an “uncertain” status when needed.

### 3.4. Treating a Cache as Durable Storage

A `Repository<Order>` can inadvertently be treated as the source of truth when its implementation switches from MongoDB to Redis. Yet Redis has TTLs, maxmemory/eviction, replication, and configurable persistence; cache entries can vanish without any business deletion.

If an entity is critical business data that must not be lost, confirm explicitly that storage and recovery guarantees are met. Conversely, if it is regenerable cache, the interface should speak in terms of **lookup, put with TTL, invalidate, and cache miss**; a cache miss is a normal outcome, not “the order was deleted”.

Another easily hidden trap is **overwriting TTL**. Calling `save()` can reset the expiration time when implemented via `SET`, while business code thinks it only updated the value. Make TTL/expiration an explicit parameter or policy and test that behavior.

### 3.5. Hiding Query Models and Hurting Scalability

`findAll()` on a small collection works fine; when switched to Cassandra, a query not targeting a partition key can force a broad scan and overload the cluster. In Redis, listing keys is not equivalent to an ordered query with stable pagination. In Neo4j, deep high-fan-out traversals need query plans and bounds; in MongoDB, unindexed filters scan many documents.

Generic methods like `findByField(name, value)` also hide that:

- MongoDB needs indexes, query shapes, and result limits.
- Redis needs explicit key design or app/search-managed secondary structures, lacking arbitrary secondary queries in basic key-value ops.
- Cassandra favors querying by partition/clustering keys; secondary indexes or `ALLOW FILTERING` should not be treated as magic substitutes for data modeling.
- Neo4j needs patterns, relationship directions, cardinality, indexes/constraints, and fan-out control.

To avoid an “abstraction that invites inefficient operations”, define **use-case-driven queries** such as `findRecentOrdersForCustomer(customerId, limit, cursor)` instead of an arbitrary query API hiding cost. The contract must state max limits, ordering, freshness, and pagination semantics.

### 3.6. Mistaking “Repository Transaction” for Cross-Store Transactions

Suppose a service must write an order to MongoDB, update Redis cache, append an event to Cassandra, and create an edge in Neo4j. A generic `transaction(() -> ...)` method does not turn all four stores into a single global ACID transaction.

Transactions within each engine have specific scopes: MongoDB supports multi-document transactions under deployment conditions; Redis has `MULTI/EXEC` and Lua, which are not equivalent to RDBMS rollback transactions; Cassandra has batches/LWTs with narrow bounds, not fully isolated cross-partition transactions; Neo4j has database transactions for graph modifications.

When operating across stores, you usually pick **one source of truth** and design **outbox, event delivery, idempotent projections, and retry/compensation** as required. Never return “entire system updated” if only the source write has been confirmed.

## 4. A Misleading Java Model and Its Consequences

The following illustrates an architectural flaw, not a recommended design:

~~~java
public interface Repository<T> {
    T save(T entity);
    T get(String id);
    void delete(String id);
}

public final class OrderService {
    private final Repository<Order> orders;

    public OrderService(Repository<Order> orders) {
        this.orders = orders;
    }

    public Order markPaid(String id) {
        Order current = orders.get(id);
        Order next = current.withStatus("PAID");
        return orders.save(next);
    }
}
~~~

If two threads update the same `Order` concurrently, the read–compute–write sequence can lose updates. If the MongoDB adapter implements `save()` using `replaceOne`, fields added by another service may be wiped out; if the Cassandra adapter uses an upsert, columns may overwrite under different timestamp semantics; if Redis cache suffers eviction, `get()` may return missing; if Neo4j uses `MERGE` without constraints, an unexpected graph topology may result.

Adding `@Transactional` to the service does not automatically enlist all four drivers into a distributed transaction either. Simply compiling, booting, and passing mocked unit tests only proves basic call wiring—not business constraints or behavior under network faults and concurrency.

### Questions You Must Answer Before Building an Abstraction

| Contract Question | Example Concrete Answer |
| --- | --- |
| What does the write change? | Only order status; all other fields remain untouched |
| Guarantee against overwrites? | Update only when `revision` still matches the read value |
| Can it be re-executed? | Same `idempotencyKey` applies at most once |
| When is success reported? | When the source of truth acknowledges the write per chosen durability config |
| Must reads see the latest write? | Read-your-writes required for this operation, or max staleness per SLO |
| How are commit disconnects handled? | Return uncertain status and reconcile by operation ID |
| Is TTL required? | Only for cache entries, TTL chosen by business policy |
| How are queries bounded? | By `customerId` and time, `limit <= 100`, explicit cursor |

If an interface cannot state these critical points clearly, narrow the abstraction or surface the corresponding capability in the method/use-case contract.

## 5. Designing Repositories Around Capabilities and Business Invariants

Rather than forcing four engines into an assumed CRUD mold, split **ports by data role** and **behaviors required by each use case**. The example below is a Java contract and does not by itself promise that a given implementation satisfies it: each adapter must prove compliance via integration tests.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

// MongoDB or an equivalent source of truth per system choice.
public interface OrderStore {
    record OrderView(String id, String status, long revision) {}

    enum UpdateOutcome {
        UPDATED, NOT_FOUND, CONFLICT
    }

    Optional<OrderView> findCurrent(String orderId);

    // Only update status when revision matches; do not replace whole document.
    UpdateOutcome updateStatusIfRevision(
            String orderId, long expectedRevision, String newStatus);
}

// Redis is a regenerable cache, so it must expose TTL and cache-miss semantics.
interface ProductCache {
    record CachedProduct(String sku, String title, Instant loadedAt) {}

    Optional<CachedProduct> lookup(String sku);
    void put(String sku, CachedProduct product, Duration ttl);
    void invalidate(String sku);
}

// Events are organized by partition key / ordering suited to the workload.
interface OrderEventLog {
    record Event(String orderId, String eventId,
                 Instant happenedAt, String eventType) {}

    // Adapter contract must handle duplicate eventId or report conflicts.
    void appendIfAbsent(Event event);
    List<Event> readByOrder(String orderId, int limit);
}

// Graph query describes the use case, including result bounds and traversal scope.
interface CustomerRelationshipGraph {
    record RelatedProduct(String productId, int commonPurchasers) {}

    List<RelatedProduct> suggestProducts(
            String customerId, int maxResults);
}
~~~

In a real project, these interfaces can reside in separate packages/classes. Placing them side by side clarifies the contracts, not complete code for every adapter. For example, `OrderEventLog.appendIfAbsent` is a **business requirement**; implementing it on Cassandra requires designing partition keys, write conditions, deduplication ID storage, and evaluating its cost. If an adapter cannot uphold it reliably, it must expose the limitation rather than pretending to be exactly-once.

### Why Are Use-Case Interfaces Easier to Verify?

- `updateStatusIfRevision` explicitly declares lost-update protection; the caller must handle `CONFLICT`.
- `ProductCache.put` forces callers to specify a lifetime; `lookup` clearly differs from reading the source of truth.
- `readByOrder` avoids assuming “read all events in the cluster” and enforces a result limit.
- `suggestProducts` declares a graph query; the service does not piece together CRUD filters unaware of traversal semantics.
- Adding a new engine requires proving the adapter satisfies the contract. If it cannot, redesign the use case or pick another store rather than masking violations behind an identical signature.

**Separation of responsibilities:** the application/domain defines invariants and required outcomes; the adapter picks drivers, queries, consistency, and transaction mechanisms to achieve those invariants; deployment configuration governs topology, durability, and operations. You need not leak every driver term into the domain, but differences affecting correctness must **surface as explicit contracts or policies**.

## 6. Concrete Example: Same “Reserve Inventory” Requirement, Different Implementations

Business requirement: “decrement SKU inventory by `q` only if sufficient stock exists; never go negative, and the same command ID must never decrement twice”. Two distinct guarantees must be separated:

1. **Atomic condition:** two concurrent requests cannot sell the same remaining units.
2. **Idempotency:** resending the same command after a timeout must not decrement a second time.

Solving (1) **does not automatically solve (2)**. The three approaches below illustrate each engine's scope; the snippets assume configured clients/collections and omit full deduplication plumbing.

### 6.1. MongoDB: Conditional Single-Document Update

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

// inventory: MongoCollection<Document>; sku is a unique key.
// q > 0 already validated by service; available is stored as an integer.
UpdateResult result = inventory.updateOne(
        and(eq("_id", sku), gte("available", q)),
        inc("available", -q));

if (result.getModifiedCount() == 1) {
    // Stock condition met and document decrement applied.
} else {
    // Item not found, or insufficient stock: read/investigate further.
}
~~~

This is an atomic conditional update on **one document**, preventing lost updates on `available`. However, if a client loses the response and retries, the decrement can run a second time while stock remains sufficient. To achieve once-only execution per business command, you need a **command-ID table/collection**, transaction, or atomic data model checking deduplication concurrently; all uncertain commit branches must be reconciled. If updating inventory alongside writing orders across multiple documents, define transactions/outbox and suitable write concerns.

### 6.2. Redis: Condition and Decrement via Lua on One Key

~~~lua
-- KEYS[1]: inventory key; ARGV[1]: positive integer quantity to deduct.
local quantity = tonumber(ARGV[1])
if not quantity or quantity <= 0 then
  return -3
end

local current = redis.call("GET", KEYS[1])
if not current then
  return -2
end

local available = tonumber(current)
if not available or available < quantity then
  return -1
end

redis.call("DECRBY", KEYS[1], quantity)
return 1
~~~

On a single Redis server, a Lua script executes atomically relative to other commands while running. In Redis Cluster, keys accessed by the script must satisfy Cluster slot constraints—for example, touching a single key. **This script has no idempotency key and does not promise durability across failovers.** If Redis serves as the inventory source of truth, establish persistence, replication, failover, retry, and deduplication before claiming full compliance.

### 6.3. Cassandra: Conditional Write via Lightweight Transaction

Assume a table keyed by `sku` as the partition key and `available` as a regular integer column, not a counter column:

~~~sql
-- Prior step: read current available using defined consistency.
-- expectedAvailable and nextAvailable computed and checked >= 0 in app.
UPDATE inventory
SET available = ?
WHERE sku = ?
IF available = ?;
~~~

The driver must inspect the **applied** flag of the conditional update result. If not applied, re-read, evaluate stock sufficiency, and perform bounded retries; never simulate CAS with plain upserts. LWT carries consensus overhead and is scoped to the conditioned data/partition; it does not become a full multi-partition transaction. Timeouts on conditional writes can also leave uncertain outcomes; duplicate-command protection still requires idempotency design.

### 6.4. Neo4j: Expressing Relationship Correctness and Transactions

In Neo4j, a more fitting responsibility might be “record that a customer placed an order and link products”:

~~~cypher
MATCH (c:Customer {id: $customerId})
MATCH (o:Order {id: $orderId})
MERGE (c)-[r:PLACED]->(o)
RETURN r;
~~~

Executed inside a driver transaction per contract, this needs appropriate indexes/uniqueness constraints on node IDs. **`MERGE` does not automatically guarantee uniqueness under concurrency without proper constraints**; verify with integration/concurrency tests. If data spans multiple nodes and multiple edges must update, define transaction scope, locking, retries, and graph postconditions. It cannot be shoehorned into “save a record by ID” while keeping full semantics.

## 7. Transactions and Consistency When Using Multiple Stores

An order workflow often looks like:

~~~text
Client confirms payment
          |
          v
Application service
          |
          +--> MongoDB: confirm Order (source of truth)
          |
          +--> Redis: invalidate cache
          |
          +--> Cassandra: append history event
          |
          +--> Neo4j: update relationship projection
~~~

No single `Repository.transaction()` wrapper makes all four steps commit/roll back atomically. A common design identifies the **business commit** step, then emits durable events and updates projections idempotently:

1. Within a transaction boundary **supported by the source engine**, write the order change and an outbox record (if using transactional outbox).
2. A worker reads the outbox and forwards events to the delivery channel; failures retry with bounds and tracking. Delivery may duplicate.
3. Consumers update Cassandra/Neo4j, checking event ID/version to prevent duplicate application; apply compensation or reconciliation if needed.
4. Redis cache is invalidated/updated using rules recoverable from the source of truth; cache misses never lose original data.
5. The API returns based on **the committed milestone** (e.g., order confirmed in MongoDB), noting that projections update with eventual consistency if allowed by design.

If a use case strictly requires every system to immediately reflect the new state together, an eventually consistent multi-store architecture will not satisfy it; you must then alter transaction boundaries or business requirements. “Hiding” the gap inside an adapter does not change system capabilities.

### Illustrating a Partial Failure

Suppose the MongoDB write succeeds, yet Redis times out. A `CompositeRepository.save(order)` might throw an exception; the caller thinks the order was not saved and retries, causing duplicate processing. A workflow with explicit outcomes must answer:

- Has the source-of-truth record committed?
- Does a cache timeout mean stale values stay served for some window?
- Does the event/outbox have an ID for replay?
- Is retrying safe? If uncertain, how do we reconcile via an operation ID?

That is why the business outcome must be decoupled from the sync status of secondary projections/caches.

## 8. Choosing Retry, Timeout, and Error Policies per Operation

A generic repository layer easily ends up with a catch-all handler:

~~~java
// Anti-pattern: every error on every operation is retried identically.
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        return repository.save(entity);
    } catch (RuntimeException ignored) {
        // Command may already have applied. Blind retry can trigger a 2nd side effect.
    }
}
throw new IllegalStateException("Could not save");
~~~

Driver exceptions differ in transience and outcome determinability. Rather than catching everything, classify by business decision:

| Scenario Type | What to Distinguish | Typical Action |
| --- | --- | --- |
| Network/timeout before commit certainty | Could it already have succeeded on the server? | Reconcile via operation ID; retry only if idempotent |
| Resource exhaustion failures | Pool exhaustion, throttling, full queue | Backpressure, concurrency limits, alerts; never escalate retries endlessly |
| Conflict / CAS not applied | Record changed by another writer | Re-read state, handle conflict as a business branch |
| Unique/constraint violation | Duplicate data or invalid relationship | Return data error or return existing receipt for duplicate key |
| Serialization/schema errors | Incompatible or corrupt record | Quarantine/alert, migrate version properly, do not futilely retry |
| Consistency/replica errors | Insufficient replicas or unmet ack conditions | Apply business-approved degradation policy |
| Cache miss/expired | May be a normal result | Read source, repopulate cache with TTL |

**Keep total execution within an end-to-end deadline** across the initial request and subsequent attempts. Allowed retries must use backoff/jitter, attempt limits or budgets, repeatability checks, and track physical attempts per logical request to avoid amplifying load on an already congested database.

## 9. Operational Observability: Measure Contracts, Not Just Methods

If every operation carries the label `repository.save`, dashboards struggle to distinguish pool queues, failed conditional writes, cache misses, LWT contention, or heavy traversals. A useful metric set reflects **actual behaviors**:

| Metric / Signal | Breakdown Labels | Purpose |
| --- | --- | --- |
| `storage_operation_duration` | engine, operation, outcome | p50/p95/p99 per concrete behavior |
| `storage_condition_failed_total` | engine, operation, reason | Distinguish conflicts, stock limits, constraints |
| `storage_retry_attempts_total` | engine, operation, retry_reason | Detect retry storms |
| `storage_cache_hit_total`, `storage_cache_miss_total` | cache, operation | Know whether misses are normal or anomalous |
| `storage_pool_wait_duration` | engine, pool | Spot bottlenecks at connection acquisition |
| `storage_request_in_flight` | engine, operation | Measure concurrency and queueing |
| `storage_projection_lag` | projection, event_type | Know how far secondary stores trail the source |
| Request trace/span | request ID, operation ID in authorized logs/traces | Investigate step ordering and uncertain outcomes |

Metric names in this table are **suggested internal names**, not default exporter names of the four engines. Never use raw Redis keys, document IDs, customer IDs, raw queries, or sensitive parameters as metric labels; cardinality will explode. Specific details belong in redacted, sampled traces/logs.

Observability should show both **offered load** and **completed throughput**, success/error rates, p95/p99, TTL evictions, Cassandra pending/compaction stats, MongoDB command/pool events, and Neo4j query/lock metrics per supported version. Higher p99 on an operation alone does not prove the DB is at fault; compare driver wait time, server execution, network, and background tasks.

## 10. When Is a Generic Abstraction Reasonable?

Not every feature needs a bespoke interface. An abstraction is helpful when **all adapters genuinely share the postconditions callers need** without demoting critical guarantees to “hidden details”.

| Case | Suitable Abstraction Level | Reason |
| --- | --- | --- |
| Display-only reads tolerating staleness, no writes, misses allowed | `ReadOnlyCatalog.lookup(id)` with explicit stale/miss contract | Caller requires neither linearizability nor transactions |
| Source-of-truth orders needing CAS and durability | Use-case port `OrderStore.updateIfRevision` | Must expose conflicts and write-acknowledgment points |
| Cache with TTL/eviction | `ProductCache` with `put(ttl)`/`invalidate` | TTL and cache miss are core semantics |
| Partitioned event log | `OrderEventLog.appendIfAbsent`/`readByOrder` | Requires ordering, partitions, dedupe, and query bounds |
| Multi-hop relationship queries | `CustomerRelationshipGraph` | Traversal patterns and transactions differ from CRUD |
| Multi-store writes | Workflow/outbox/saga in application layer | Requires step-by-step error reconciliation and eventual consistency |

An interface built solely to save 5 lines of driver calls is rarely worth blurring correctness boundaries. Conversely, use-case-aligned interfaces let you swap implementations **without trading away invariants**. Purely infrastructure details (pool sizing, node endpoints, compliant serializers) can stay inside adapters out of the domain's sight.

## 11. Contract Testing Instead of Only Mocking Repositories

Unit tests with mocks returning fixed values remain useful for app logic, yet they cannot prove an adapter satisfies semantics. You need a **contract/integration test suite** executed against representative engines and topologies:

| Test Scenario | What Must Be Verified | Bugs Mocks Commonly Miss |
| --- | --- | --- |
| Two writers concurrently updating same revision | Exactly one valid update succeeds; the other sees conflict | Lost updates from `replace/save` |
| Two competing stock reservation commands | No negative result / oversell | Non-atomic read–modify–write |
| Sending the same operation ID twice | Side effect is not applied twice | Retries duplicating events / stock deductions |
| Timeout after server might have written | Outcome can be determined, no false success | Blind caller retries |
| Read immediately after write per contract | Meets or explains chosen consistency | Stale secondary/replica reads |
| Cache write with TTL, expiry, eviction | Proper miss and reload; not treated as “order deleted” | Cache treated as source of truth |
| Partition/index queries | Results, limits, ordering/pagination, and performance meet requirements | Cluster-wide `findAll` scans |
| Multi-node/relationship writes | Correct edge count, constraints, transactions, and retries | `MERGE` creating duplicates under contention |
| Secondary projection failure | Source of truth intact, events replayable, cache rebuildable | Assuming everything rolled back |
| Restart/failover during read/write | Behavior matches declared durability and availability | Equating ACK with guaranteed data preservation |

### Example Concurrency Test for a CAS Contract

The JUnit 5 snippet below illustrates a **contract test** usable against any adapter claiming to implement `OrderStore.updateStatusIfRevision`. The fixture must create an order in its initial state, and the test runs against real storage. This is an example skeleton omitting fixture setup:

~~~java
import org.junit.jupiter.api.Test;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.*;

abstract class OrderStoreContractTest {
    protected abstract OrderStore store();
    protected abstract String createOrderAtRevision(long revision);

    @Test
    void concurrentUpdatesWithSameRevisionHaveOneWinner() throws Exception {
        String id = createOrderAtRevision(7);
        CountDownLatch start = new CountDownLatch(1);

        var pool = Executors.newFixedThreadPool(2);
        try {
            var first = pool.submit(() -> {
                start.await();
                return store().updateStatusIfRevision(id, 7, "PAID");
            });
            var second = pool.submit(() -> {
                start.await();
                return store().updateStatusIfRevision(id, 7, "CANCELLED");
            });
            start.countDown();

            var a = first.get(10, TimeUnit.SECONDS);
            var b = second.get(10, TimeUnit.SECONDS);
            long succeeded = java.util.stream.Stream.of(a, b)
                    .filter(x -> x == OrderStore.UpdateOutcome.UPDATED)
                    .count();
            assertEquals(1, succeeded);
            assertEquals(8L, store().findCurrent(id).orElseThrow().revision());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

**Note:** this example uses Java 17-compatible syntax and shuts down the executor in `finally`. A thread pool merely nudges the two calls close together; it **does not guarantee** the OS scheduler overlaps them at the exact point of contention—run multiple iterations and add stress tests when needed.

Contract tests vary by role: cache tests check TTL/eviction and fallbacks; event-log tests check dedupe and scoped ordering; graph tests check uniqueness/patterns/transactions; source-of-truth tests check CAS, durability/consistency, and rollback. Do not run one CRUD test suite across every adapter and conclude they behave identically.

## 12. Hands-On Exercise: Fixing a Flawed Abstraction in an E-Commerce Service

**Context:** A Java application shares `Repository<Order>` and `Repository<Product>` interfaces across MongoDB, Redis, Cassandra, and Neo4j. `save`, `findById`, and `findAll` are called during payment processing, product caching, event logging, and recommendation graph building. Under high load, some orders revert to old statuses, expired cache items are treated as “non-existent”, certain events appear twice, and graph queries spike in p99.

**Tasks:**

1. **List each use case** calling the generic repository; identify the source of truth, cache, event log, and graph projection. For each use case, write down precisely what must hold true once the operation succeeds.
2. **Identify hidden guarantees:** atomicity, durability, consistency, TTL, query shape, idempotency, failure outcome, and transaction scope. Cross-check against the four-engine comparison table.
3. **Design specialized ports** such as `OrderStore`, `ProductCache`, `OrderEventLog`, and `CustomerRelationshipGraph`; choose methods that express conditional updates, read bounds, TTLs, and conflict outcomes.
4. **Pick a critical invariant** such as “never decrement inventory past available stock” or “each event ID is processed at most once”. Implement the adapter on a suitable store and explain the atomicity/durability scope of the operation.
5. **Write integration tests** against real databases simulating two competing writers, post-timeout retries, or cache misses; record success/failure conditions and side-effect counts.
6. **Handle multi-store partial failures:** after committing at the source of truth, simulate cache/projection failures and verify replay, reconciliation, and recovery via idempotency keys.
7. **Measure impact:** compare p95/p99 latency, error rates, retries, conflicts, cache hits/misses, DB load, and projection lag before and after refactoring.
8. **Define acceptance criteria:** APIs satisfy invariants and SLOs, zero duplicate side effects, zero lost updates, and no reliance on hidden promises unbacked by adapters.

Sample analysis table:

| Feature | What Risk Does the Generic Repository Pose? | Expected Port / Outcome |
| --- | --- | --- |
| Mark order paid | `save` overwrites everything, uncontrolled retries | `updateIfRevision` + event ID + conflict outcome |
| Read product from cache | Miss/TTL mistaken for deleted data | `lookup`, `put(ttl)`, source-of-truth fallback |
| Write Cassandra event | Batch/insert mistaken for SQL transaction | Partitioned append, event ID, and explicit consistency |
| Recommend via Neo4j | `findAll` cannot express traversal, costly queries | Bounded use-case query, indexes/constraints, plan checks |
| Write across four stores | Assumes shared rollback | Source-of-truth commit + outbox + idempotent projections |

### Self-Check Questions

1. Why do two `save()` methods on MongoDB and Cassandra fail to prove identical update semantics?
2. Does a conditional Redis Lua stock-decrement script automatically guarantee duplicate-submission protection and failover durability?
3. When can `findById()` read stale data immediately after `save()` returns success?
4. Why cannot a write timeout be equated with “no changes happened”?
5. Why is `findAll()` especially dangerous on Cassandra and Redis at scale?
6. What is the difference between an individual engine's transaction and a transaction spanning MongoDB–Redis–Cassandra–Neo4j?
7. Which infrastructure details can a use-case interface hide, and which guarantees must it expose?
8. What contract tests catch lost updates or duplicate events that mocked repositories returning stub values miss?
9. If a Redis adapter is purely a cache, why must `Optional.empty()` not be interpreted as the order not existing?
10. When using Neo4j `MERGE`, why must you also analyze uniqueness constraints and concurrent contention?

A generic repository only holds value when **callers know its exact promises** and every adapter can uphold them. For Java applications accessing MongoDB, Redis, Cassandra, and Neo4j, differences in consistency, transactions, fault tolerance, TTLs, querying, and scaling are often integral to business correctness. Designing abstractions around **invariants and use cases**, then verifying them against real engines, keeps code clean without hiding vital guarantees.
