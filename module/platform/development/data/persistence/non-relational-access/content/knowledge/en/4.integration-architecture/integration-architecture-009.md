# Avoiding Assuming All Spring Data Mechanisms Behave Identically Across Stores

## 1. A Shared Programming Interface Does Not Mean a Shared Data Model

**Spring Data** provides familiar concepts such as repositories, entity mapping, derived query methods, templates/clients, and certain transaction mechanisms. These conveniences make Java applications easier to structure, yet **actual runtime behavior depends on the datastore, driver, Spring Data version, and deployment configuration**.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, a Java application may use MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Calling `save(entity)` or `findById(id)` across all four does not mean the four calls share the same update semantics, indexing, consistency, transactions, latency, or scalability.

For example, an e-commerce system needs:

- MongoDB to store product data and filter by tenant, category, and price.
- Redis to cache frequently accessed product information.
- Cassandra to store device events over time inside partitions.
- Neo4j to manage user–product relationships for recommendations.

In that architecture, each store solves a specific query pattern. Applying uniform assumptions—such as “every repository supports arbitrary filtering and pagination” or “`@Transactional` automatically protects every store”—allows an app to pass on small test data while failing under real load.

The goal of this lesson is to recognize **abstraction boundaries** and design a Java integration layer that makes explicit the guarantees each store actually provides.

## 2. Same API, Different Contracts

Look at these familiar methods:

```java
interface ProductRepository extends CrudRepository<Product, String> {
    Optional<Product> findById(String id);
}

// Calls look identical in form:
repository.save(product);
repository.findById("p-42");
repository.deleteById("p-42");
```

This snippet illustrates repository shape, not a single repository that magically connects to all stores. Each Spring Data module has its own repository types, mapping metadata, identity mechanisms, and implementations. In projects using multiple modules, you must also configure **which datastore each repository binds to**.

| Topic | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Storage model | Documents in collections | Keys and data structures; Spring Data Redis repositories typically map objects to hashes | Rows within partitions ordered by clustering keys | Nodes, relationships, and properties |
| Natural access | By `_id`, filters/indexes, and aggregations | By keys, hashes, sets, sorted sets; secondary indexes managed via specific mapping/conventions | By partition key and clustering order | Start at an indexed node then traverse the graph |
| Identity | `@Id` maps to `_id`; check types and conversions | `@Id` typically participates in building Redis keys with keyspace/prefix | Primary key can combine partition/clustering columns | Node identity managed via mapping and ID generation strategy |
| Query conditions | Rich filters and aggregations | Repository queries limited to supported index types | Query shapes strongly constrained by partition/clustering | Cypher and edge traversals |
| Transactions | Atomic within one document; multi-document transactions when deployment supports | Atomic single commands / MULTI-EXEC with Redis limits | Atomicity, conditional updates, batches per Cassandra rules; not equivalent to SQL transactions | Graph transactions supported by Neo4j |
| TTL / expiration | TTL indexes and background cleanup | Key-level TTL; memory eviction differs from TTL | Data TTL with write/cell/row semantics | No default Redis-like TTL mechanism |
| Pagination | Skip/limit or index-backed keyset | Depends on data structure and query | Paging state along result rows, not arbitrary offsets | `SKIP`/`LIMIT` in Cypher; mind sorting/counting costs |

This table guides design decisions. Specific capabilities also depend on versions, configurations, extensions, and APIs used. **Always verify behavior on the exact framework, driver, and server versions in use** before treating any annotation or interface as a performance or transactional guarantee.

## 3. Repositories Are an Access Layer, Not a Unified Storage Contract

Spring Data defines interfaces like `Repository`, `CrudRepository`, `PagingAndSortingRepository`, and store-specific variants. Modules provide `MongoRepository`, `CassandraRepository`, and `Neo4jRepository`; Redis also supports repositories for entities mapped using Spring Data Redis mechanisms.

Distinguish three layers:

1. **Java interface:** describes only the calls source code is permitted to make.
2. **Store module:** translates calls into store-specific commands and mapping logic.
3. **Database:** determines what actually gets read/written, atomicity scope, freshness, and execution cost.

### 3.1. Do Not Assume `save` Always Means “Write Only Changed Fields”

`save` can trigger an insert or update/upsert depending on entity identity, new/existing state, versioning, and store. More importantly, object-to-store mapping can turn **a DTO missing fields into an unintended overwrite**.

For example: a MongoDB document holds `name`, `price`, and `description`, while code maps only `name` and `price` into a new entity and calls `save`. Depending on the save operation and mapping, `description` risks being wiped when the document is replaced. An intent to “change price” should be expressed as a targeted field update via `MongoTemplate` or a purpose-built repository method.

With Redis, updating one field inside a hash versus rewriting the entire entity are distinct operations. With Cassandra, `INSERT`/`UPDATE` statements typically have upsert semantics over written columns; null, unset, or unbound fields can behave differently. With Neo4j, saving an aggregate containing relationships may update the relationship set considered owned by that entity. **Never rely on a partially loaded aggregate to safely overwrite a graph.**

If the business intent is *adjusting one field*, design an explicit method such as `changePrice(productId, expectedRevision, newPrice)` and implement the appropriate native operation inside each store's adapter.

### 3.2. Do Not Treat `findById` as Equivalent to Reading the “Latest” State

Across all stores, `findById` returns an entity if the key is found. Yet questions around **read-after-write**, replicas, consistency levels, and transaction snapshots remain:

- MongoDB: read preference, read concern, write concern, and topology govern what callers observe.
- Redis: primary/replica replication, expiration, eviction, persistence, and routing affect results.
- Cassandra: read/write consistency levels, replication factor, and timestamp conflicts determine observed data.
- Neo4j: sessions, transactions, and cluster read/write routing govern how causal consistency is preserved.

Even when every store returns the same Java `Optional<T>`, it represents only the outcome of **that specific read**: `empty` does not prove the record never existed or is absent on another node at that moment.

## 4. Mapping Entities and Keys: Same Annotation Name, Different Meaning

### 4.1. MongoDB: Documents and the `_id` Key

Illustrative example with Spring Data MongoDB:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("products")
@CompoundIndex(
    name = "tenant_category_price",
    def = "{'tenantId': 1, 'category': 1, 'price': 1}"
)
public class ProductDocument {
    @Id
    private String id;
    private String tenantId;
    private String category;
    private long price;

    // Constructors, getters, and setters omitted.
}
```

`@Document` names the collection, and `@Id` maps to `_id`. With `String` IDs, certain values may be converted to BSON `ObjectId` depending on mapping rules and annotations; if you need to preserve String types, check strategies like `@MongoId` and stored data. Never assume two keys match just because they *look identical* when comparing BSON ObjectId keys against String keys.

`@CompoundIndex` declares an index for mapping metadata. It **does not guarantee the index exists across all environments**: verify auto-index-creation settings, applied migrations, and actual indexes on the database. Even when an index exists, not every query variation uses it.

### 4.2. Redis: `@RedisHash` Defines Keyspace, TTL, and Mapping Behavior

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;

@RedisHash(value = "product-summary", timeToLive = 300)
public class ProductSummaryCache {
    @Id
    private String id;
    private String name;
    private long price;

    // Constructors, getters, and setters omitted.
}
```

This example uses Spring Data Redis repository mapping, typically storing objects as Redis hashes with keys constructed from keyspace + ID. The TTL here is **300 seconds for the stored entry**, not per-property expiration inside a MongoDB document.

Redis can also be accessed via `RedisTemplate`, `StringRedisTemplate`, or native APIs for hashes, sets, sorted sets, streams, and specialized commands. An object persisted via `RedisRepository` does not automatically gain document-collection query capabilities.

Never build a “list all products” API by scanning the entire keyspace. Maintain cache indexes/partitions tailored to queries, or route such queries to the authoritative datastore. In multi-tenant environments, cache keys should include tenant identifiers or use isolated keyspaces to avoid leaking another tenant's data.

### 4.3. Cassandra: Primary Key Is Query Design

A Cassandra table for device event streams:

```sql
CREATE TABLE events_by_device (
    device_id text,
    day_bucket text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Here `(device_id, day_bucket)` is a composite partition key; `occurred_at` and `event_id` are clustering columns. When mapping with Spring Data Cassandra, use `@Table`, `@PrimaryKeyClass`, and `@PrimaryKeyColumn` to express these parts. **Do not replace them with a plain `@Id String id`** if critical queries route by composite partitions.

Typical query:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device
WHERE device_id = 'device-17'
  AND day_bucket = '2026-11-29'
LIMIT 50;
```

That differs sharply from asking to “find all events with `event_type = 'ERROR'` across all devices.” If the store lacks a table or index supporting that second query, naming a repository method `findByEventType` will not conjure an efficient access path.

### 4.4. Neo4j: Node IDs and Relationships Are Structural

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("User")
public class UserNode {
    @Id
    private String id;
    private String displayName;

    @Relationship(type = "FOLLOWS")
    private java.util.Set<UserNode> follows;

    // Constructors, getters, and setters omitted.
}
```

`@Node` and `@Relationship` describe graph structure. When loading a `UserNode`, how many relationships get fetched depends on queries and mapping setup. Accessing `follows` is not equivalent to an arbitrary relational ORM join, and loading broad subgraphs can explode intermediate data rapidly.

For multi-hop traversals, prefer explicit Cypher queries when you need to constrain path length, edge types, predicates, and result counts rather than crafting unwieldy derived query methods.

## 5. Derived Queries and `@Query`: Method Names Do Not Guarantee Feasibility

Spring Data can derive queries from method names according to each module's conventions. **A valid Java method name does not prove the backend supports the predicate, uses an index, or runs with acceptable complexity.**

Example in Spring Data MongoDB:

```java
import org.springframework.data.mongodb.repository.MongoRepository;
import java.util.List;

interface MongoProducts
        extends MongoRepository<ProductDocument, String> {

    List<ProductDocument>
        findTop20ByTenantIdAndCategoryOrderByPriceAsc(
            String tenantId, String category);
}
```

This method filters and sorts by attributes. Efficiency still must be checked with `explain` on real data, verifying indexes covering `tenantId`, `category`, and `price`. When filters change, required indexes can change too.

With Cassandra, queries must align with the partition/clustering model or verified indexing capabilities. Redis repositories rely on specialized index structures, so do not expect every MongoDB filter or sort keyword to be available. Neo4j can derive simple queries from method names, yet complex graph patterns generally require Cypher.

`@Query` also varies across modules:

| Module | Common query language or style | What to verify |
|---|---|---|
| Spring Data MongoDB | BSON/JSON queries, aggregation pipelines, `MongoTemplate` ops | Indexes, projections, collation, tenant filters, read concern |
| Spring Data Cassandra | CQL, `CassandraTemplate`, and driver ops | Partition keys, clustering, consistency, paging |
| Spring Data Neo4j | Cypher, `Neo4jClient`, and repository queries | Traversal depth, node degree, result mapping, transactions |
| Spring Data Redis | Redis operations, key-value repositories, supported indexes | Key/command types, TTLs, secondary index maintenance, cluster slots |

There is no single `@Query` syntax portable verbatim across MongoDB, Cassandra, and Neo4j with identical meaning. Dropping down to native APIs or templates when needed is how you **express requirements accurately** instead of forcing disparate engines behind a fake interface.

### 5.1. A Query Returning Right Results Can Still Be Wrong on Cost

A query taking 5 ms on 100 rows can crawl on 10 million rows. Check:

- Does it use an index matching filters and sort order, or scan data?
- Does Cassandra target one partition or scatter across many partitions?
- Does Redis look up directly by key or build lists via scans?
- Does Neo4j start from an indexed node and bound traversed edges?
- Does fetching entities pull huge graphs, unneeded fields, or extra sub-queries?

Simply getting a new repository method to compile and pass small tests is no proof it scales.

## 6. Pagination, Sorting, and Total Counts Differ Across Stores

A controller accepting `page=5&size=20` may tempt you to use `Pageable`. Yet you must verify whether the store supports **offsets**, **cursors**, **paging states**, or only ordering within a partition.

| Pagination style | Characteristics | Caveats |
|---|---|---|
| MongoDB skip/limit | Skips N records then returns a page | Large offsets get expensive; needs deterministic sort |
| MongoDB keyset | Continues after sort-key tuple, e.g., `(createdAt, _id)` | Continuation condition must handle duplicate sort values |
| Cassandra paging state | Driver resumes from backend-encoded cursor | No arbitrary jumping to “page 500” like SQL offsets |
| Redis | Depends on sorted sets, indexes, or other structures | Never assume an arbitrarily filterable/sortable `Page<T>` |
| Neo4j `SKIP/LIMIT` | Limits Cypher output | Stable `ORDER BY`, sort/count costs, and graph fan-out |

`Page<T>` usually implies **total element counts**; computing totals may require a separate expensive count query. `Slice<T>` typically only checks for a next page, though implementations and limits vary by module. With Cassandra, respect native paging state and query limits; never promise frontends arbitrary random page jumps merely because Java has a `Pageable` type.

When data changes continuously, pagination must also handle inserted/deleted records or shifting sort fields between requests. Sorting without a unique tie-breaker key can duplicate or skip items across pages.

## 7. `@Transactional` and Consistency: Identify True Boundaries

Look at this annotation:

```java
@Transactional
public void placeOrder(CreateOrder command) {
    orderRepository.save(toOrder(command));
    cacheRepository.deleteById(command.productId());
    recommendationRepository.save(toRecommendation(command));
}
```

This illustrates **a dangerous assumption**: placing an annotation on a method does not automatically create an atomic transaction spanning MongoDB, Redis, and Neo4j. Spring selects one configured transaction manager while other stores operate outside that transaction scope. If the second or third call fails, earlier stores may already have committed partial data.

### 7.1. Characteristics per Store

| Store | Transaction/atomicity to understand |
|---|---|
| MongoDB | Single-document writes are atomic; multi-document transactions require compatible deployment/topology, transaction managers, and mind transaction limits |
| Redis | Individual commands follow per-command atomicity; `MULTI/EXEC` batches commands under Redis semantics without SQL-style rollback and faces cluster/slot constraints |
| Cassandra | Writes and batches have specific guarantees; `IF ...` offers conditional LWTs; no general SQL-like transactions across tables/partitions |
| Neo4j | Supports graph transactions scoped to one Neo4j transaction; external failures do not roll it back |

When multiple `PlatformTransactionManager` beans exist, misconfiguration or omitting a qualifier can open transactions against the wrong store or fail bean resolution. Specify names explicitly when multiple managers are present, e.g.:

```java
@Transactional("mongoTransactionManager")
public void updateProductInsideMongo(ProductChange command) {
    // Transactional only when the manager bean is configured
    // and MongoDB operations properly join the transaction/session.
}
```

`mongoTransactionManager` is an illustrative name; the project must declare the bean and compatible connection setup. For Redis, `RedisTemplate` joins transaction mechanisms only when explicitly configured; for Cassandra, Spring annotations cannot invent general ACID guarantees.

### 7.2. Updating Multiple Stores: Designing for Intermediate States

A common pattern is **writing to the authoritative source in a local transaction**, then publishing events for caches/indexes/read models:

```mermaid
flowchart LR
    A[Java service] --> B[MongoDB: write primary data]
    B --> C[Outbox within feasible commit scope]
    C --> D[Event publisher]
    D --> E[Consumer: Redis cache]
    D --> F[Consumer: Neo4j read model]
    D --> G[Consumer: search index]
```

In an outbox design, events must be written inside the same transaction as primary data **where the datastore supports that boundary**. Consumers must be idempotent with proper retries and dead-letter/reconciliation handling. “Exactly once across all stores” cannot be assumed from an event bus or Spring Data.

If a service only needs caching, **cache-aside** with post-commit invalidation is often simpler. Yet failed cache deletes can expose stale data; pair with TTLs, invalidation retries, or refresh strategies aligned with business staleness tolerances.

## 8. Optimistic Locking, Atomic Updates, and Retries

`@Version` is a helpful Spring Data concept, yet **never assume all modules share identical support, version types, or conflict error behavior**. Check exact module documentation and behavior before relying on it. Even when versioning guards an entity, it does not concurrently protect copies in caches, search indexes, and graphs.

MongoDB example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("inventory")
public class InventoryDocument {
    @Id
    private String id;

    @Version
    private Long revision;

    private long quantity;

    // Constructors, getters, and setters omitted.
}
```

When saving with optimistic locking, the version detects concurrent writers; code must handle conflict errors (such as `OptimisticLockingFailureException`) per business rules. Also configure appropriate write concerns so failure detection is meaningful. **Never use `@Version` to assume all inventory increments/decrements are automatically retry-safe.**

Depending on the store, native commands are often clearer than a “read → mutate object → save” cycle:

- MongoDB: `$inc`, `$set`, and filters on `revision`/conditions combined into one atomic document update.
- Redis: `INCR`/`HINCRBY` for integer key/field updates; retries after timeout must assess double-increment risks.
- Cassandra: conditional writes with `IF`/LWT only when compare-and-set is genuinely needed; avoid using them by default due to cost.
- Neo4j: update properties or relationships inside Cypher transactions, managing contention and business idempotency.

When a request times out, the client may **not know** whether the server succeeded. For non-idempotent commands, blind retries can cause double effects. Use idempotency keys, check processed request IDs, or use store-appropriate conditional operations.

## 9. TTL, Deletion, and Indexing Are Not Equivalent

For the same goal of “expire data after 5 minutes,” each store works differently:

| Store | Mechanism | What to understand |
|---|---|---|
| Redis | Key `EXPIRE`/TTL; `@RedisHash(timeToLive = ...)` for repository mapping | Keys expire; memory-pressure eviction is a separate mechanism |
| MongoDB | TTL index on a date field | Cleanup runs asynchronously in the background; no millisecond-exact disappearance guarantee |
| Cassandra | TTL attached to written data | Expirations create tombstones affecting compaction; not equivalent to deleting a Redis key |
| Neo4j | Typically requires cleanup rules or jobs | No universal guarantee that “adding a TTL annotation auto-deletes nodes and relationships” |

Similarly named metadata annotations may be supported in one module and absent in another. Beyond expiration, deletion semantics differ too: deleting a document, deleting a Redis key, writing Cassandra tombstones, and deleting nodes with relationships in a graph carry very different costs and limits.

**Indexing is also store-specific.** `@Indexed` does not turn Redis into a general filtering engine, make Cassandra support arbitrary `WHERE` clauses, or let Neo4j traverse unbounded high-degree graphs cheaply. Tie annotations to concrete queries, actual indexes, and query plans/profiles.

## 10. Reactive APIs Do Not Make Blocking Calls Non-Blocking

Spring Data offers both blocking and reactive APIs where supported by modules/drivers. However:

- `CrudRepository<T, ID>` is synchronous; `ReactiveCrudRepository<T, ID>` carries reactive stream contracts.
- Versions, modules, and methods vary in reactive support. Never infer one datastore's capabilities just because another exposes a similar reactive repository type.
- Wrapping a blocking call with `Mono.just(repository.findById(id))` still executes the blocking call **before creating the Mono**; it does not make the driver reactive.
- Mixing reactive and blocking requires managing threads, pools, backpressure, and cancellation properly; never call `block()` on an event loop.

An example of the wrong approach:

```java
// findById runs immediately on the current thread; Mono.just does not make it non-blocking.
Mono<Optional<ProductDocument>> wrong =
    Mono.just(mongoProducts.findById(productId));
```

If you need reactive pipelines, prefer module-supported reactive drivers and repositories, defining timeouts, retries, transaction contexts, and connections accordingly. Never mix synchronous `@Transactional` with reactive flows and expect the transaction to span emitted async operations.

## 11. Designing the Integration Layer by Capability, Not Repository Names

Instead of forcing four datastores behind one `GenericNoSqlRepository<T>` with every operation, define **ports aligned to business needs and query patterns**:

```java
public interface ProductCatalog {
    Optional<Product> findProduct(String tenantId, String productId);
    List<Product> findByCategory(
        String tenantId, String category, int limit);
    void changePrice(
        String tenantId, String productId, long newPrice);
}

public interface ProductSnapshotCache {
    Optional<Product> get(String tenantId, String productId);
    void put(Product product, Duration ttl);
    void evict(String tenantId, String productId);
}

public interface DeviceEventFeed {
    List<DeviceEvent> recentEvents(
        String deviceId, String dayBucket, int limit);
}

public interface FollowRecommendations {
    List<String> recommendUserIds(String userId, int limit);
}
```

These are business design interfaces; `Product`, `DeviceEvent`, and `Duration` are corresponding domain types/imports defined in the application. Adapters can implement them using MongoDB, Redis, Cassandra, and Neo4j. **Services call ports based on need**, while adapters manage native queries, consistency, mapping, and store-specific errors.

```mermaid
flowchart TB
    S[Application service] --> P[ProductCatalog port]
    S --> C[ProductSnapshotCache port]
    S --> E[DeviceEventFeed port]
    S --> R[FollowRecommendations port]
    P --> M[MongoDB adapter]
    C --> RD[Redis adapter]
    E --> CA[Cassandra adapter]
    R --> N[Neo4j adapter]
```

The advantage is that signatures explicitly reveal capabilities. For example, `DeviceEventFeed.recentEvents(deviceId, dayBucket, limit)` requires partition keys, preventing callers from accidentally scanning all of Cassandra. A generic repository accepting arbitrary `Specification<T>` filters hides that critical constraint.

### 11.1. Cache-Aside Between MongoDB and Redis

A read path can check Redis first, then query MongoDB on cache miss:

```java
public final class ProductReadService {
    private final ProductCatalog catalog;
    private final ProductSnapshotCache cache;

    public ProductReadService(
            ProductCatalog catalog, ProductSnapshotCache cache) {
        this.catalog = catalog;
        this.cache = cache;
    }

    public Optional<Product> findProduct(
            String tenantId, String productId) {

        Optional<Product> cached = cache.get(tenantId, productId);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<Product> original =
            catalog.findProduct(tenantId, productId);

        original.ifPresent(product ->
            cache.put(product, Duration.ofMinutes(5)));
        return original;
    }
}
```

This snippet illustrates only cache-aside. Production code needs policies for Redis unavailability (fallback vs. fail), stampede protection, cache payload versioning, avoiding storing sensitive data, and tenant-isolated cache keys. Product updates need post-commit invalidation rather than relying on an assumed shared MongoDB/Redis `@Transactional`.

Services must also avoid treating cached objects from Redis as canonical truth—especially for prices, stock, or access checks requiring fresh verification.

## 12. Managing Errors According to Each Store's Capabilities

Seeing Spring's `DataAccessException` does not mean every root cause or recovery action is the same. Drivers/modules map network errors, timeouts, unique constraints, optimistic locks, unavailable replicas, and CQL/Cypher failures differently.

Decisions each adapter should make explicit:

| Scenario | Decision to clarify |
|---|---|
| Redis cache unreachable | Return an error or fall back to primary source? Guard against stampedes when many requests fall back concurrently? |
| MongoDB revision conflict | Return business conflict, re-read, or bounded retry? |
| Cassandra unavailable at requested consistency level | Accept lower consistency or fail? Who is authorized to make that decision? |
| Neo4j transaction timeout | Is retry safe? Could Cypher duplicate nodes/relationships on replay? |
| Cache eviction succeeds but source write fails | Source remains authoritative; how should the cache be repopulated? |
| Source write succeeds but read-model update fails | Which retry queue, reconciliation, and sync-lag indicators are used? |

Classify errors into business-meaningful groups: not found, conflict, invalid query, temporarily unavailable, timeout with unknown outcome, constraint violation, and data/mapping error. Retry only appropriate groups with timeouts, attempt limits, backoff/jitter, and deduplication where needed.

In multi-tenant systems, tenant filters and authorization must sit along the proper query path. `findById(productId)` does not enforce authorization merely because it runs through a Spring Data repository.

## 13. Testing Against Real Backends and Measuring Real Queries

Mocking repositories helps test service logic, yet **never verifies** MongoDB, Redis, Cassandra, or Neo4j semantics. When combining stores, run integration tests against real server/driver versions (using Testcontainers in dev/CI where suitable).

| Test area | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Mapping/ID | String/ObjectId `_id`, nulls/missing, versions | Keyspace rules, serialization, TTLs | Composite keys, unset/null columns, CQL types | Node IDs, labels, relationships, projections |
| Queries | Filters, indexes, sorts, `explain` | Exact keys/indexes, commands, TTLs | Partition access, paging, tracing | Cypher `PROFILE`, traversed edges, intermediate rows |
| Concurrent writes | Revisions, write concern | Atomic commands, counter retries | LWT, consistency levels, timestamps | Transactions and relationship mutations |
| Failures | Failover/timeouts and commit errors | Cache outage, eviction, expiration | Unavailable, timeouts, hot partitions | Transaction retries, cluster read/write |
| High load | Selectivity and cardinality | Hot keys, memory, cache misses | Partition sizes, tombstones, fan-out | High-degree nodes, traversal depth |

Effective tests verify both **results and access paths**: returning the right 20 items is insufficient if MongoDB scans an entire collection, Cassandra fans out across partitions, or Neo4j materializes millions of intermediate rows.

Key metrics to watch include p50/p95/p99 per endpoint and datastore call, timeouts, connection pool saturation, cache hit/miss ratios, conflicts/retries, read-model sync lag, and items scanned per query.

### 13.1. Testing Repository Interface Changes

When changing `findById` to `findByTenantIdAndId` or adding `Pageable`, do not just rename the method and assume you are done. Check every dimension:

1. Does the module support the method and generate the right query?
2. Is the tenant filter applied at the database before returning rows?
3. Which key/index/partition/graph path serves the query?
4. Do sorting and pagination stay stable while data changes?
5. Do concurrent writes or retries corrupt results?
6. Are there behavioral differences between single-node dev setups and production topologies?

## 14. Practice Scenario: From One Generic Interface to Capability-Aligned Adapters

A project declares:

```java
interface UniversalNoSqlRepository<T> {
    T save(T entity);
    Optional<T> findById(String id);
    List<T> search(String keyword, int page, int size);
    void delete(String id);
}
```

The team plans to implement this interface for MongoDB, Redis, Cassandra, and Neo4j. Before writing adapters, answer:

1. Which kind of search does `search(keyword, page, size)` represent: exact match, full-text, or graph traversal? Which store has a natural access path for it?
2. Should `save` insert, upsert, update one field, or write an entire aggregate? What optimistic locking and atomicity guarantees does it enforce?
3. Does `findById` need a tenant ID, read-your-writes, or a specific consistency level?
4. Must `delete` clear caches, remove graph edges, consider tombstones/TTLs, or emit notification events?
5. If one command succeeds and another store's command fails, which intermediate states are acceptable to the business?

**Design direction:** drop the generic `search` and replace it with query-aligned ports such as `searchProducts(tenantId, filters, cursor)`, `recentDeviceEvents(deviceId, bucket, limit)`, and `findRecommendations(userId, depth, limit)`. Each method carries its own inputs, outputs, consistency, and load bounds; adapters choose backend-supported commands and access paths.

### Self-Check

- Why does `CrudRepository.save` not guarantee that only modified properties are written?
- Why does calling `findByEventType` in Cassandra not replace designing partition keys and indexes?
- Does Java's `Pageable` always allow jumping to page 500 in Cassandra?
- Does `@Transactional` automatically roll back a MongoDB write if a Redis command outside the transaction fails?
- In what key ways do Redis TTLs differ from MongoDB TTL indexes and Cassandra TTLs?
- Why can `Mono.just(blockingRepository.findById(id))` still block a thread?
- Why do mock-based tests fail to prove query plans, atomicity, or read-your-writes?

**Remember:** Spring Data gives Java adapters a uniform programming feel, yet never erases the nature of document, key-value, wide-column, and graph stores. Design APIs around business queries, make transaction and consistency boundaries explicit, inspect mapping/indexing/pagination/TTL per module, and verify with real drivers and backends. **Correctness and performance must be proven at the datastore layer**, never inferred from Spring Data annotations or interface names alone.
