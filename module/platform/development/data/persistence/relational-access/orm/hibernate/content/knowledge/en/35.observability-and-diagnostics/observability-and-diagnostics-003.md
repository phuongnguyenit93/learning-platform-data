# SessionFactory Statistics and Entity or Collection Load Metrics in Hibernate ORM

When an API is slow, we need to know what Hibernate actually did: how many entities were loaded, how many collections were initialized, how many queries ran, whether N+1 occurred, and whether caches reduced database reads. Counting repository method invocations is usually insufficient: Hibernate can generate SQL during lazy loading, before flush, during cascades, during identifier allocation, or because of a fetch plan.

Hibernate ORM provides the **Statistics API**, typically accessed via `SessionFactory.getStatistics()`, to observe ORM-layer events. Typical metric groups are:

- Entity: load, fetch, insert, update, delete, optimistic locking failure.
- Collection: load, fetch, update, recreate, remove.
- Query: execution count, recorded execution times, query cache.
- JDBC/Session: prepared statements, flushes, session open/close, connections, transactions.
- Cache: second-level cache hit/miss/put, query cache hit/miss/put.
- Detailed statistics by entity name, collection role, query string, and cache region depending on Hibernate version.

**Important:** A single SQL SELECT can load 200 entities; a collection of 500 elements is still **one collection instance**; a single HQL query can trigger 20 additional SQL SELECTs via lazy loading. Therefore, **loads, fetches, query executions, and prepared statements are not equivalent counts**.

This lesson explains how to enable/retrieve `Statistics`, interpret each counter accurately, track down N+1, distinguish batch fetching from JDBC batching, read cache/query statistics, measure a use case in integration tests, wire up monitoring, and avoid drawing wrong conclusions from `SessionFactory`-wide numbers.

---

## 1. Where Does Statistics Sit in Hibernate Architecture?

Path of a use case:

```text
HTTP / Scheduled Job
        |
        v
Application Service
        |
        v
EntityManager / Session
        |
        +-- JPQL/HQL/Criteria
        +-- find/getReference
        +-- lazy entity/collection loading
        +-- dirty checking/cascade
        |
        v
Hibernate SQL generation
        |
        v
JDBC prepare/bind/execute
        |
        v
Database

SessionFactory Statistics
        ^
        | ORM events across multiple Sessions
        +-- Entity/collection counters
        +-- Query statistics
        +-- Cache statistics
        +-- Session/JDBC preparation counters
```

One `SessionFactory` can serve many `Session`/`EntityManager` instances and numerous transactions. `Statistics` counters are **SessionFactory-scoped cumulative statistics**, not scoped per HTTP request by default.

### 1.1. SessionFactory vs Session

- `SessionFactory`: long-lived object holding mapping metadata and vending Sessions; statistics belong to this scope.
- `Session`: unit of work with a persistence context/first-level cache managing entity instances.
- `EntityManager`: Jakarta Persistence API; when the provider is Hibernate, you can `unwrap` to access Hibernate APIs.

An application with multiple `EntityManagerFactory` instances can have multiple `SessionFactory` instances and independent statistics sets.

### 1.2. One Statistics Instance Does Not Cover an Entire Cluster

If the application runs across three pods:

```text
Pod 1 -> SessionFactory 1 -> Statistics 1
Pod 2 -> SessionFactory 2 -> Statistics 2
Pod 3 -> SessionFactory 3 -> Statistics 3
```

You cannot read `getEntityLoadCount()` on Pod 1 and treat it as the system-wide total. For cluster-wide metrics, use an exporter/monitoring system aggregating across instances.

## 2. Enabling Hibernate Statistics

Hibernate configuration:

```properties
hibernate.generate_statistics=true
```

Spring Boot passes Hibernate properties via:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

YAML example:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        generate_statistics: true
```

This syntax belongs to Hibernate configuration; applications with multiple persistence units must ensure the property is set on the target factory.

### 2.1. Verifying It Is Enabled

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

Statistics stats = sessionFactory.getStatistics();

if (!stats.isStatisticsEnabled()) {
    throw new IllegalStateException(
        "Hibernate statistics are disabled"
    );
}
```

A counter reading `0` when statistics are **disabled** does not prove the application ran no queries.

### 2.2. Enabling/Disabling via API

```java
stats.setStatisticsEnabled(true);
```

This affects collection across the `SessionFactory`, not just the calling thread. In production, do not expose a public endpoint allowing arbitrary users to toggle statistics or reset counters.

### 2.3. Overhead

Statistics incur counter update overhead and may retain per-query metadata and combine with logging. Exact impact depends on version, workload, and the number of query shapes. Enabling it in development/testing is sensible; production requires evaluating overhead, memory, access controls, and metric cardinality.

## 3. Retrieving Statistics in a Java/JPA Application

Native Hibernate:

```java
SessionFactory factory = ...;

Statistics stats = factory.getStatistics();
```

Via JPA `EntityManagerFactory`:

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory factory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = factory.getStatistics();
```

This is a Hibernate-specific API, not standard JPA. With another JPA provider, `unwrap` may fail.

A Spring component:

```java
@Component
public final class HibernateDiagnostics {

    private final Statistics statistics;

    public HibernateDiagnostics(
            EntityManagerFactory emf) {

        SessionFactory sf = emf.unwrap(
            SessionFactory.class
        );

        this.statistics = sf.getStatistics();
    }

    public Statistics statistics() {
        return statistics;
    }
}
```

Do not expose the entire `Statistics` object directly over REST to external users; query/entity/region details can reveal internal system structure.

## 4. Entity Load, Fetch, Insert, Update, Delete

Common methods:

```java
long loads = stats.getEntityLoadCount();
long fetches = stats.getEntityFetchCount();
long inserts = stats.getEntityInsertCount();
long updates = stats.getEntityUpdateCount();
long deletes = stats.getEntityDeleteCount();
long optimisticFailures =
    stats.getOptimisticFailureCount();
```

API names can vary slightly by Hibernate version. The goal is understanding each counter:

| Metric | Practical meaning | Do NOT interpret as |
|---|---|---|
| Entity load | Entity instances loaded/hydrated by ORM per statistics | Number of SELECTs |
| Entity fetch | Entity fetch operations per Hibernate semantics, often tied to lazy associations/lookups | Every entity appearing in an HQL result |
| Entity insert | Inserts through entity lifecycle recorded by statistics | Number of JDBC round-trips |
| Entity update | Updates through entity lifecycle | Number of setter calls |
| Entity delete | Deletes through entity lifecycle | All physical rows deleted by the DB |
| Optimistic failure | Optimistic locking failures recorded by Hibernate | All database deadlocks or business conflicts |

### 4.1. One SELECT, Many Entity Loads

Example:

```java
List<Customer> customers = em.createQuery("""
    select c
    from Customer c
    where c.active = true
    """, Customer.class)
    .getResultList();
```

If the query returns 100 `Customer` entities not yet managed/cached, `entityLoadCount` may increase by roughly 100 while the SQL may be just one SELECT.

**Entity load is an object-layer measurement, not an SQL statement count.**

### 4.2. Entity Fetch Differs from Entity Load

If a root query returns 20 `PurchaseOrder` entities and code subsequently accesses 20 lazy `Customer` associations not in context/cache, Hibernate may issue additional SELECTs to fetch those Customers.

The entity fetch counter may increase in this pattern. However, it does not automatically increase by 20 merely because the root query returned 20 Orders. Inspect the SQL and exact mapping to interpret accurately.

### 4.3. Scalar Queries Do Not Load Entities

```java
Long count = em.createQuery("""
    select count(c)
    from Customer c
    """, Long.class)
    .getSingleResult();
```

This query touches the database without hydrating `Customer` entities, so entity load count may not increment.

### 4.4. Bulk DML Is Not a Per-Entity Update

```java
int changed = em.createQuery("""
    update Customer c
    set c.active = false
    where c.expiredAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Bulk HQL UPDATE does not iterate over managed `Customer` instances to dirty-check and invoke entity lifecycle callbacks. Do not treat `entityUpdateCount` as the number of bulk-updated rows.

## 5. Collection Load and Collection Fetch

Methods:

```java
long loads = stats.getCollectionLoadCount();
long fetches = stats.getCollectionFetchCount();
long updates = stats.getCollectionUpdateCount();
long recreated = stats.getCollectionRecreateCount();
long removed = stats.getCollectionRemoveCount();
```

| Metric | Meaning | Pitfall to avoid |
|---|---|---|
| Collection load | Number of persistent collection instances initialized/loaded | Not the total element count |
| Collection fetch | Collection fetch operations per Hibernate statistics | Not simply the number of application-invoked queries |
| Collection update | Collection update operations recorded by the ORM | Not equal to child entity updates |
| Collection recreate | Collection recreation operations | Not counting Java `ArrayList` creations |
| Collection remove | Collection removal operations | Not necessarily equal to deleted rows |

### 5.1. A Collection of 500 Elements Is Still One Collection

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class, orderId
);

int lineCount = order.getLines().size();
```

If the collection is uninitialized, Hibernate may load 500 `OrderLine` rows. Collection load count may increase by one for `PurchaseOrder.lines`; entity load count may increase by the number of `OrderLine` entities.

With extra-lazy mappings or cached collections, `size()` may take a different path. Do not treat this example as an absolute formula for every mapping.

### 5.2. Collection Load Differs from Separate Fetch

`JOIN FETCH` can initialize collections within the root query itself. In that case, loaded collections still increase, while separate SELECTs from lazy collection fetches can drop sharply.

This illustrates why **reducing collection fetch count does not necessarily reduce collection load count**.

### 5.3. Collection Statistics Are a Key N+1 Signal

Sequentially initializing multiple lazy to-many associations can cause `collectionFetchCount` to scale with the number of root owners. Combine with `prepareStatementCount` and SQL logs to confirm a true N+1.

## 6. EntityStatistics by Entity Type

Global entity counts only provide totals. To see which entity causes heavy loading:

```java
import org.hibernate.stat.EntityStatistics;

String entityName =
    "com.example.domain.PurchaseOrder";

EntityStatistics es =
    stats.getEntityStatistics(entityName);

long loads = es.getLoadCount();
long fetches = es.getFetchCount();
long inserts = es.getInsertCount();
long updates = es.getUpdateCount();
long deletes = es.getDeleteCount();
```

The entity name must match Hibernate's metadata, especially when `@Entity(name = "...")` is used.

You can discover entity names in versions providing the API:

```java
for (String name : stats.getEntityNames()) {
    System.out.println(name);
}
```

### 6.1. A Screen Returning 20 Orders Loads 2,000 Lines

Per-entity stats may reveal `PurchaseOrder` loads = 20 and `OrderLine` loads = 2,000. That signals **over-fetching** even if the SQL is a single JOIN.

### 6.2. Entity Loads Are Not Only Read from the Database

L2 cache can supply entity state; when materializing entities into the context, some load counters still reflect ORM loads. To determine actual SQL, inspect statement/cache metrics separately.

### 6.3. Do Not Turn Entity Names into Unbounded Metric Labels

The number of entity classes is usually finite, but never attach arbitrary entity IDs, user IDs, or tenant IDs to metric labels. That causes high cardinality and can leak data.

## 7. CollectionStatistics by Association Role

A mapping:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}
```

Hibernate identifies collections by **role**, typically formatted as:

```text
com.example.domain.PurchaseOrder.lines
```

Reading statistics by role:

```java
import org.hibernate.stat.CollectionStatistics;

CollectionStatistics cs =
    stats.getCollectionStatistics(
        "com.example.domain.PurchaseOrder.lines"
    );

long loadCount = cs.getLoadCount();
long fetchCount = cs.getFetchCount();
long updateCount = cs.getUpdateCount();
```

### 7.1. Role Is Not a Table Name

`PurchaseOrder.lines` is a collection role; `order_lines` is a table name. The same child table can participate in multiple distinct associations; Hibernate tracks statistics by mapping role.

### 7.2. Discovering Roles at Runtime

```java
for (String role : stats.getCollectionRoleNames()) {
    System.out.println(role);
}
```

Useful for development/testing. When deploying, confirm the method exists in your Hibernate version and restrict exposing metadata via public endpoints.

### 7.3. Pinpointing the Collection Causing N+1

Global `collectionFetchCount` could be rising from `Order.lines`, `Order.shipments`, and `Customer.addresses`. Per-role counters isolate which association triggers excessive fetches.

## 8. Query Execution Statistics

Common methods:

```java
long queryExecutions = stats.getQueryExecutionCount();
long maxQueryTime = stats.getQueryExecutionMaxTime();
```

Reading by query string:

```java
import org.hibernate.stat.QueryStatistics;

String hql =
    "select o from PurchaseOrder o where o.status = :status";

QueryStatistics qs = stats.getQueryStatistics(hql);

long executed = qs.getExecutionCount();
long minTime = qs.getExecutionMinTime();
long avgTime = qs.getExecutionAvgTime();
long maxTime = qs.getExecutionMaxTime();
```

Check query time units and API details for your Hibernate version; traditional APIs use milliseconds, though timing/precision can vary by implementation.

### 8.1. QueryExecutionCount Does Not Count Every SELECT

A service runs one HQL query loading 20 Orders, followed by 20 lazy collection fetches. `queryExecutionCount` may primarily reflect queries explicitly executed by the application, excluding each generated lazy SELECT as an HQL execution.

Therefore, **do not rely on `queryExecutionCount` alone to prevent N+1**.

### 8.2. Query Statistics Keys Must Match

Whitespace, query comments, Criteria-generated query keys, and native SQL can cause the actual key to differ from the string you expect.

Some Hibernate versions offer:

```java
String[] queries = stats.getQueries();

for (String queryKey : queries) {
    QueryStatistics details =
        stats.getQueryStatistics(queryKey);
}
```

Do not expose raw query strings publicly; they may contain schema details or application-constructed literals.

### 8.3. Max Query Time Is Insufficient for Latency Analysis

A high query max time can stem from database locks, network stalls, result hydration, or outliers. To pinpoint the cause, use JDBC tracing and database `EXPLAIN`/slow-query logs.

## 9. Prepared Statement Count: An Especially Useful Metric

```java
long prepared = stats.getPrepareStatementCount();
```

This is the count of JDBC statements Hibernate prepared according to Statistics instrumentation.

### 9.1. One Request Can Prepare Very Many Statements

```text
SELECT purchase_orders         1
SELECT order_lines for #1      1
SELECT order_lines for #2      1
...
SELECT order_lines for #20     1
-------------------------------
Total                          21
```

The `prepareStatementCount` delta in an isolated test may rise accordingly even when the application called only one HQL query.

### 9.2. Not Equal to Successful SQL Executions

- A statement may be prepared yet fail execution or roll back.
- One `PreparedStatement` can accept multiple parameter sets in a JDBC batch.
- The JDBC driver may perform its own statement reuse/caching.
- DB triggers running internal SQL do not appear as Hibernate prepares.
- `JdbcTemplate`/direct JDBC outside Hibernate is excluded from ORM Statistics.
- One SELECT can return many rows.

Name the metric `preparedStatements`, never mislabel it `executedSqlCount`.

### 9.3. Do Not Measure Database Round-Trips with One Counter

JDBC batching, driver protocols, statement reuse, and connection behavior determine actual round-trips. Use JDBC instrumentation/driver/database metrics when exact counts are needed.

## 10. Session, Connection, Flush, and Transaction Statistics

Common counters:

```java
long opens = stats.getSessionOpenCount();
long closes = stats.getSessionCloseCount();
long flushes = stats.getFlushCount();
long connections = stats.getConnectCount();
long transactions = stats.getTransactionCount();
long successfulTransactions =
    stats.getSuccessfulTransactionCount();
```

### 10.1. Sessions Opened Does Not Equal HTTP Requests

One request may use multiple persistence contexts or need no DB access at all. Schedulers also open Sessions. Never infer user traffic directly from the session-open counter.

### 10.2. Flush Is Not Commit

```java
em.persist(order);
em.flush();
em.clear();
```

`flush()` synchronizes pending actions to the DB without committing. `clear()` detaches managed entities; it neither commits nor resets Statistics.

One transaction can have multiple flushes and only one commit. Conversely, Hibernate's automatic flush at commit does not necessarily correspond to an explicit `em.flush()` in code.

### 10.3. High Flush Count Is Not Automatically a Bug

Flushing before a query needing pending changes or per batch chunk can be appropriate. However, flushing after every entity inside a loop can defeat JDBC batching.

Combine `flushCount` with entity update/insert counts, JDBC timings, and transaction duration.

### 10.4. Connection Count Is Not a Connection Leak Detector

A Session may acquire connections lazily or reuse them depending on connection handling mode. Comparing Session open/close and connect counters gives only a signal. Connection pool metrics, leak detection, and tracing are better suited for finding real leaks.

## 11. Second-Level Cache: Hit, Miss, Put

Hibernate L2 cache stores entity/collection state across multiple Sessions when mappings and the cache provider are configured appropriately.

```java
long hits =
    stats.getSecondLevelCacheHitCount();

long misses =
    stats.getSecondLevelCacheMissCount();

long puts =
    stats.getSecondLevelCachePutCount();
```

| Counter | Meaning |
|---|---|
| Hit | Lookup found entry in Hibernate L2 |
| Miss | Lookup did not find a matching entry |
| Put | An entry was placed into L2 |

### 11.1. Distinguishing L1 and L2

If two `em.find(Customer.class, id)` calls happen in the same persistence context, the second can return the managed entity from L1 without consulting L2.

`L2 hit count` is not a counter of every time "a SELECT was avoided."

### 11.2. Hit Rate

\[
\text{Hit rate} =
\frac{\Delta hits}{\Delta hits + \Delta misses}
\]

Calculate only when the denominator is positive and both deltas belong to the same meaningful window.

A 95% hit rate does not guarantee a fast endpoint if cached entities are huge, queries still pull many rows, or invalidation is costly.

### 11.3. Cache Regions

Hibernate provides region-level cache statistics APIs. Class/method names differ between Hibernate 5.x and 6.x/7.x, so do not assume legacy `SecondLevelCacheStatistics` examples apply unchanged to newer releases. Verify region names and APIs against current dependencies.

### 11.4. Tenant Isolation and Authorization

When multi-tenancy is properly configured, L2 cache uses tenant-aware identity mechanisms. However, **a cache hit does not prove the actor is authorized to read the entity**; authorization at the application service layer must still run.

## 12. Query Cache Is Not the L2 Entity Cache

Query cache stores results of queries marked cacheable in a supported configuration; L2 cache stores entity/collection state.

```java
long hits = stats.getQueryCacheHitCount();
long misses = stats.getQueryCacheMissCount();
long puts = stats.getQueryCachePutCount();
```

Simply enabling:

```properties
hibernate.cache.use_query_cache=true
```

does not automatically cache every query. A query may require a hint:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o from PurchaseOrder o
    where o.status = :status
    """, PurchaseOrder.class)
    .setParameter("status", "OPEN")
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

The provider, configuration, and cache region must support it, and the query itself must be cacheable.

### 12.1. A Query Cache Hit Can Still Require Entity State

Depending on query shape and Hibernate version, cached query results may store only entity identifiers; Hibernate still needs to hydrate entities from L2 or the database.

### 12.2. Frequently Mutated Data Reduces Query Cache Effectiveness

If query spaces are constantly invalidated, hit rates drop and overhead increases. Measure hit/miss/put, heap usage, and latency before enabling query caching broadly.

### 12.3. Query Cache Does Not Know External ACLs

User/tenant read permissions may change in an external IAM or application cache. Query cache metrics do not prove results are authorized. Queries/cached views must be scoped and invalidated under separate policies.

## 13. Query Plan Cache Differs from Query Result Cache

Modern Hibernate versions maintain a query plan cache, and Statistics in some versions exposes:

```java
long planHits =
    stats.getQueryPlanCacheHitCount();

long planMisses =
    stats.getQueryPlanCacheMissCount();
```

Three distinct layers:

```text
Hibernate query plan cache
  -> reuses HQL/Criteria interpretation/plan

Hibernate query result cache
  -> reuses results of cacheable queries

Hibernate L2 cache
  -> reuses entity/collection state
```

The database also has its own execution-plan cache, which is distinct from Hibernate's plan cache.

### 13.1. Dynamic Queries Increase Plan Misses

Do not concatenate raw values into HQL strings:

```java
String hql =
    "from PurchaseOrder o where o.status = '" + status + "'";
```

Use parameters:

```java
String hql =
    "from PurchaseOrder o where o.status = :status";

em.createQuery(hql, PurchaseOrder.class)
    .setParameter("status", status)
    .getResultList();
```

This also prevents SQL injection and reduces query shape variants.

## 14. Example Model of Collection N+1

Entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

Child:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;

    private int quantity;

    public int getQuantity() {
        return quantity;
    }
}
```

Service:

```java
@Transactional(readOnly = true)
public List<OrderDto> getOrders(Long customerId) {
    List<PurchaseOrder> orders = em.createQuery("""
        select o
        from PurchaseOrder o
        where o.customer.id = :customerId
        order by o.id
        """, PurchaseOrder.class)
        .setParameter("customerId", customerId)
        .getResultList();

    return orders.stream()
        .map(o -> new OrderDto(
            o.getId(),
            o.getLines().stream()
                .map(OrderLine::getQuantity)
                .toList()
        ))
        .toList();
}
```

Assume 20 Orders, each with an uninitialized lazy collection.

### 14.1. Cold Cache, No Batch Fetching

There may be 1 SELECT for Orders and 20 SELECTs for lines: an N+1 pattern. Numbers are **illustrative**, not guaranteed Hibernate results across all mappings:

| Counter delta | Relative expectation |
|---|---:|
| Prepared JDBC statements | Around 21 |
| Collection fetches | Around 20 |
| Collection loads | Around 20 |
| Query executions | May be only around 1 |
| Entity loads | Around hydrated Orders + OrderLines |

### 14.2. Why Looking Only at `queryExecutionCount` Easily Misses It

The service only runs one HQL query; the rest occur when the mapper invokes `getLines()`. Lazy collection SQL is not necessarily counted as a query execution in HQL statistics.

### 14.3. Reading Alongside SQL Logs

```sql
select ... from purchase_orders where customer_id = ?
select ... from order_lines where order_id = ?
select ... from order_lines where order_id = ?
select ... from order_lines where order_id = ?
```

Query shapes repeating proportionally to the number of root owners are the hallmark of N+1. Statistics raise the alert, while SQL traces confirm the shape.

## 15. Optimizing with `JOIN FETCH`

```java
List<PurchaseOrder> orders = em.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    where o.customer.id = :customerId
    order by o.id
    """, PurchaseOrder.class)
    .setParameter("customerId", customerId)
    .getResultList();
```

Hibernate can hydrate Orders and lines from a single SQL join result.

### 15.1. Which Counters Drop?

Can drop:

- `prepareStatementCount`.
- Separate `collectionFetchCount`.

Not necessarily reduced:

- `collectionLoadCount`, because collections are still initialized.
- `entityLoadCount`, because `OrderLine` entities are still hydrated.
- Total bytes transferred from the DB, if the JOIN multiplies rows.

### 15.2. Cartesian Product

Fetching two to-many collections of the same parent can multiply SQL rows: 10 lines × 20 shipments = 200 SQL rows for one Order. Some bag mappings can throw `MultipleBagFetchException`.

**One SQL statement is not always better than multiple SELECTs.**

### 15.3. Pagination

Collection fetch joins combined with limit/offset can force Hibernate to paginate in memory or emit warnings/errors. For paginated root lists, typically query page IDs first and then fetch associations for those IDs.

## 16. Optimizing with `@BatchSize`

```java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "order")
@BatchSize(size = 20)
private List<OrderLine> lines = new ArrayList<>();
```

When initializing one collection, Hibernate can fetch multiple collections belonging to other pending owners in the persistence context:

```sql
select ...
from order_lines
where order_id in (?, ?, ?, ...);
```

### 16.1. Counter Differences

20 collections may still be loaded, yet the SQL SELECT fetches are grouped into batches. `prepareStatementCount` drops while `collectionLoadCount` may stay around 20.

Do not assume `@BatchSize(20)` guarantees exactly one query for 20 owners. Caching, batch queues, DB `IN` limits, and Hibernate versions can change the SQL count.

### 16.2. JDBC Batching Differs from Batch Fetching

- `hibernate.jdbc.batch_size`: groups DML parameter sets during writes.
- `@BatchSize` or `hibernate.default_batch_fetch_size`: groups lazy loads during reads.

Increasing JDBC batch size **does not fix** N+1 collection SELECTs.

## 17. Optimizing with SUBSELECT Fetching

Mapping:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order")
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines = new ArrayList<>();
```

In suitable use cases, Hibernate can fetch collections for multiple owners using SQL based on a subselect of the original query.

Advantage: reduces separate selects when collections are needed for the entire set of parents.

Risk: may load more collections/elements than the API needs, especially if the parent set is broad. Monitor **prepared statements, collection loads, entity loads, heap, and DB time**, not just reduced SQL count.

## 18. Lazy `@ManyToOne` and the Entity Fetch Counter

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o from PurchaseOrder o
    """, PurchaseOrder.class).getResultList();

for (PurchaseOrder o : orders) {
    System.out.println(o.getCustomer().getName());
}
```

If many distinct Customers are not yet managed/cached, accessing lazy to-one associations can trigger many SELECTs. In that case, `entityFetchCount` and `prepareStatementCount` may rise.

If 100 Orders all reference the same Customer, the L1 identity map may load that Customer only once. Thus actual N+1 behavior depends on distinct targets, caches, and fetch plans.

### 18.1. `JOIN FETCH` for To-One

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.status = :status
    """, PurchaseOrder.class)
    .setParameter("status", "OPEN")
    .getResultList();
```

To-one join fetch usually does not multiply root SQL rows like to-many, though it still hydrates Customer entities. If a DTO only needs `customerId`, a projection may be more efficient.

## 19. EntityGraph and Statistics

JPA `EntityGraph` defines a per-use-case fetch plan:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.status = :status
    """, PurchaseOrder.class)
    .setParameter("status", "OPEN")
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

A graph can reduce lazy fetches along certain ORM paths. However, it does not guarantee a single SQL statement; provider, mapping, and dialect determine the execution plan.

Measure:

- Query execution count.
- Prepared statements.
- Entity fetches/loads.
- Collection fetches if the graph includes to-many associations.
- DTO mapping time, heap, response latency.

Do not flip every association to `EAGER` merely to reduce queries for one endpoint.

## 20. Snapshot Counters: How to Measure in Tests

A simple record:

```java
import org.hibernate.stat.Statistics;

public record StatsSnapshot(
    long prepared,
    long entityLoads,
    long entityFetches,
    long collectionLoads,
    long collectionFetches,
    long queryExecutions
) {
    public static StatsSnapshot capture(Statistics s) {
        return new StatsSnapshot(
            s.getPrepareStatementCount(),
            s.getEntityLoadCount(),
            s.getEntityFetchCount(),
            s.getCollectionLoadCount(),
            s.getCollectionFetchCount(),
            s.getQueryExecutionCount()
        );
    }

    public StatsSnapshot minus(StatsSnapshot before) {
        return new StatsSnapshot(
            prepared - before.prepared,
            entityLoads - before.entityLoads,
            entityFetches - before.entityFetches,
            collectionLoads - before.collectionLoads,
            collectionFetches - before.collectionFetches,
            queryExecutions - before.queryExecutions
        );
    }
}
```

Usage:

```java
StatsSnapshot before = StatsSnapshot.capture(stats);

List<OrderDto> result =
    orderReadService.getOrders(customerId);

StatsSnapshot delta =
    StatsSnapshot.capture(stats).minus(before);
```

### 20.1. Required Conditions

For the delta to reflect the use case:

- No other requests/jobs use the same factory during measurement.
- Fixture setup has completed.
- Persistence context is clean or state is known.
- Cold/warm cache matches the test scenario.
- Statistics are enabled.
- No other test calls `stats.clear()` concurrently.

### 20.2. Why Production Deltas Are Inaccurate for a Single Request

SessionFactory counters are incremented by **all threads**. While thread A captures before/after, thread B may be importing data. Thread A's delta no longer belongs solely to request A.

For per-request measurement, use request-scoped tracing/JDBC instrumentation or a dedicated profiler.

### 20.3. Snapshots Are Not Atomic

Reading six getters sequentially does not produce an atomic snapshot in an active system. For sequential tests this is usually acceptable; for concurrent monitoring, observe metrics as windowed rates.

## 21. Writing Integration Tests to Catch N+1

Spring Boot test example:

```java
@SpringBootTest
class OrderReadStatsTest {

    @Autowired
    EntityManagerFactory emf;

    @Autowired
    OrderReadService service;

    @Test
    void loadsOrdersWithoutOneCollectionQueryPerOrder() {
        Statistics stats = emf
            .unwrap(SessionFactory.class)
            .getStatistics();

        assertThat(stats.isStatisticsEnabled()).isTrue();

        // Fixture was created/committed prior to this test.
        // Service uses a clean persistence context.
        stats.clear();

        List<OrderDto> result =
            service.getOrders(TEST_CUSTOMER_ID);

        assertThat(result).hasSize(20);

        assertThat(stats.getCollectionFetchCount())
            .isLessThanOrEqualTo(2);

        assertThat(stats.getPrepareStatementCount())
            .isLessThanOrEqualTo(5);
    }
}
```

The thresholds `2` and `5` are **illustrative** once you know the fetch strategy, query count, and exact fixtures. They are not default Hibernate limits.

### 21.1. Separate Fixture Setup from Measurement

If a `@Transactional` test creates Orders, leaves entities managed in L1, and then invokes the service, the code can avoid SQL simply because setup already populated associations. The test passes while production still suffers N+1.

Proper approach:

1. Create fixtures in a separate transaction.
2. Commit/flush, closing the setup context.
3. Open a fresh context for the service.
4. Reset/capture counters.
5. Call the service and assert results.
6. Read counters.

### 21.2. Do Not Run Statistics Tests in Parallel on the Same Factory

`Statistics.clear()` resets shared counters. If tests A and B run concurrently, assertions can fail or pass falsely even if production behavior is correct.

### 21.3. Business Results Must Be Correct

Do not let an "optimization" that returns Order IDs while dropping required Lines pass tests merely by lowering query counts. Assert complete, accurate DTOs before asserting performance budgets.

## 22. `Statistics.clear` and Other Clear Operations

```java
stats.clear();
```

resets statistics per Hibernate version semantics.

It is **not equivalent to**:

```java
entityManager.clear();
```

and it is **not equivalent to** evicting the L2 cache.

| Command | Purpose |
|---|---|
| `stats.clear()` | Resets statistics counters |
| `entityManager.clear()` | Detaches managed entities from the persistence context |
| `sessionFactory.getCache().evictAllRegions()` | Evicts cache regions per Hibernate API |

If a test needs a cold L1, clear/open a new `EntityManager`. If a test needs a cold L2, evict the appropriate cache; resetting counters does not remove cached data.

### 22.1. Do Not Clear Statistics Amid Production Traffic

A reset from an admin endpoint can cause metrics exporters to see counters drop unexpectedly, skewing rates. In production, prefer snapshots with windowed deltas and treat process restarts as natural counter resets.

## 23. Warm Cache vs Cold Cache: Two Different Problems

For the same query, Statistics results can vary when:

- L1 already holds the entity.
- L2 entity/collection cache holds data.
- Query cache already holds results.
- Lazy collections are already initialized.
- Batch fetching has other pending owners.

### 23.1. Cold-Cache Test

Reveals the cost of the first request, a new tenant, or post-eviction traffic.

### 23.2. Warm-Cache Test

Shows reuse levels, cache hit behavior, and correctness when data changes.

### 23.3. Cache-Disabled Test

Verifies the fetch plan does not accidentally depend on L2 to avoid N+1.

### 23.4. Do Not Optimize for a Single Case

An endpoint that is fast when cache is warm yet 20x slower when cold can cause p99 spikes after deployments or restarts. Measure both.

## 24. Session Metrics Logging Differs from the Statistics API

Some Hibernate versions provide **Session Metrics** logging via event listeners such as `StatisticalLoggingSessionEventListener`. Logs can include:

```text
Session Metrics {
    time spent acquiring JDBC connections
    time spent preparing JDBC statements
    time spent executing JDBC statements
    time spent executing JDBC batches
    time spent performing flushes
    entities/collections processed during flush
}
```

This is **Session-event**-level information, distinct from cumulative `SessionFactory` counters.

### 24.1. When Is It Useful?

- Finding which Session performs heavy JDBC work.
- Observing flush duration or JDBC execution timing in a test environment.
- Comparing the effect of batching and dirty checking.

### 24.2. Not End-to-End API Tracing

It does not necessarily include HTTP security, JSON serialization, remote calls, or frontend time. To measure API latency, use service metrics/tracing.

### 24.3. Beware of Log Floods

If every request closes a Session and logs full Session Metrics, production logs can explode. Enable selectively, use sampling, or use an appropriate metrics binder.

## 25. Integrating Micrometer/Actuator

Hibernate metrics integrations/binders exist to feed counters into the Micrometer ecosystem depending on your stack version (potentially via Hibernate Micrometer modules and Spring Boot configuration).

Pipeline:

```text
SessionFactory / Statistics
       |
       v
Hibernate metrics binder
       |
       v
Micrometer MeterRegistry
       |
       v
Prometheus / OTLP / Monitoring
       |
       v
Dashboard / Alert
```

### 25.1. Match Library Versions

Module/class/constructor names for metrics binders can differ across Hibernate 5/6/7 and Spring Boot major versions. Check actual dependencies before copying examples from documentation for another version.

### 25.2. Which Metric Groups Should Be Included?

- Entity loads/s, fetches/s, inserts/updates/deletes/s.
- Collection loads/s and fetches/s.
- Prepared statements/s and flushes/s.
- L2/query cache hit/miss rates.
- Query latency via JDBC/APM.
- JVM heap/GC, DB connections/locks, API p95/p99.

### 25.3. Avoid High Cardinality

Never attach raw SQL, HQL with literals, `resourceId`, `userId`, or `tenantId` to unbounded labels. Labels like persistence-unit, finite entity-type, or key collection-roles are much easier to manage.

## 26. Measuring Writes and JDBC Batching

An import:

```java
@Transactional
public void importProducts(List<ProductInput> inputs) {
    int count = 0;

    for (ProductInput input : inputs) {
        em.persist(
            new Product(input.code(), input.name())
        );

        if (++count % 50 == 0) {
            em.flush();
            em.clear();
        }
    }

    em.flush();
}
```

Hibernate JDBC batching configuration might include:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
```

### 26.1. Counters to Inspect

- `entityInsertCount`: ORM entity inserts.
- `flushCount`: flush operations.
- `prepareStatementCount`: JDBC statement preparations.
- Session/JDBC metrics: time preparing and executing batches if instrumentation exists.
- DB metrics: actual round-trips/rows/time.

### 26.2. Batching Can Yield High Entity Inserts with Few Preparations

One prepared statement is reused across multiple parameter sets. This is why `prepareStatementCount` cannot be treated as the number of inserted rows.

### 26.3. IDENTITY and Sequences

`GenerationType.IDENTITY` generally requires an INSERT to obtain the ID and can restrict insert batching. `SEQUENCE` with a pooled optimizer is often more favorable for certain workloads. Check dialect/generator behavior rather than inferring from a single counter.

### 26.4. Batch Size and Transaction Size Differ

A chunk size of 50, a JDBC batch size of 25, and a job-wide transaction are three independent concepts. `flush()/clear()` does not automatically commit each chunk.

## 27. Query Pagination and Load Metrics

Spring Data `Page<T>` typically requires a count query for totals, whereas `Slice<T>` generally avoids exact counts and only checks whether a next page exists.

Changing an endpoint from `List` to `Page` can legitimately add a `COUNT` query.

### 27.1. Count Queries Do Not Load Entities

```java
Long total = em.createQuery("""
    select count(o)
    from PurchaseOrder o
    """, Long.class).getSingleResult();
```

There is one query/statement, yet no `Order` entities are hydrated.

### 27.2. DTO Projections

```java
List<OrderSummary> rows = em.createQuery("""
    select new com.example.OrderSummary(
        o.id, o.status
    )
    from PurchaseOrder o
    """, OrderSummary.class).getResultList();
```

The query returns many DTOs, yet entity load count may remain low because entities are not hydrated.

### 27.3. Collection Fetch Join with Pagination

Fetch-joining a to-many collection in a paginated query can multiply SQL rows and force Hibernate to paginate in memory. Do not try to reduce query counts by fetching the entire graph and paginating in the JVM.

## 28. Statistics Are Not Auditing or Accounting

An application may want to know total invoices issued or orders deleted.

Do not rely on `entityInsertCount`/`entityDeleteCount` because:

- Counters reset on restart or `stats.clear()`.
- They reflect activity of only one `SessionFactory` instance.
- Bulk SQL and external writers are not counted the same way.
- Transaction failures/rollbacks and entity lifecycles have specific semantics.
- Database triggers/cascades can affect multiple rows.
- A counter contains no business identity or audit metadata.

Use database transactional records, audit/outbox tables, or domain reporting queries for business figures.

## 29. Statistics Do Not Measure All Database SQL

SQL that may not appear in a `SessionFactory`'s Statistics:

- Direct `JdbcTemplate` executions.
- Statements emitted internally by stored procedures.
- Database triggers.
- SQL from Flyway/Liquibase.
- Other workers using another data source.
- Reporting services/ETL.
- Manual SQL tooling.
- Queries on a second `SessionFactory`.

Thus a low `getPrepareStatementCount()` does not prove the overall database has low load.

## 30. Diagnosing When Prepared Statements Drop Yet the API Remains Slow

Example before optimization:

```text
Orders = 20
SELECT statements ~21
Total SQL rows ~200
Response latency ~180 ms
```

After fetch-joining multiple collections:

```text
SELECT statements ~1
Total SQL rows ~50,000
Response latency ~700 ms
Heap/GC spikes
```

Numbers represent an illustrative scenario.

### 30.1. Why Is It Worse?

The SQL join multiplies rows, increasing transfer and hydration work even though preparation count dropped.

### 30.2. How to Analyze

- Inspect `entityLoadCount` and `collectionLoadCount`.
- Check SQL result row counts/bytes.
- Measure heap allocations and GC.
- Inspect the database execution plan.
- Consider two-step loading, DTO/aggregate projections, or batch fetching.

### 30.3. The Right Goal

Optimize **end-to-end latency and resource usage with accurate data**, not a single counter.

## 31. Diagnosing When Entity Loads Are Low Yet SQL Count Is High

Code:

```java
for (Long productId : productIds) {
    long count = em.createQuery("""
        select count(o)
        from PurchaseOrder o
        where o.product.id = :productId
        """, Long.class)
        .setParameter("productId", productId)
        .getSingleResult();
}
```

This can run 100 scalar queries while entity load count stays near 0.

An optimization may use `GROUP BY` across the product IDs:

```java
List<Object[]> counts = em.createQuery("""
    select o.product.id, count(o)
    from PurchaseOrder o
    where o.product.id in :productIds
    group by o.product.id
    """, Object[].class)
    .setParameter("productIds", productIds)
    .getResultList();
```

This example assumes a `PurchaseOrder.product` mapping exists in the specific domain model.

## 32. Query Plan/Cache Metrics Do Not Replace Database EXPLAIN

A query with high Hibernate query-plan cache hits can still:

- Scan an entire table without an index.
- Wait on row locks.
- Perform massive sorts.
- Return millions of rows.
- Use an execution plan poorly matched to data distribution.

When slow, analyze:

1. Actual SQL and redacted bind values.
2. Indexes and selectivity.
3. `EXPLAIN`/`EXPLAIN ANALYZE` in an appropriate environment.
4. DB CPU/IO/locks.
5. Network transfer and JDBC result processing.
6. Entity hydration and DTO mapping.

Statistics provide ORM signals, not database query-plan analysis.

## 33. Distinguishing Cold/Warm Cache in Multi-Tenant Testing

A SaaS system has high-traffic tenant A and low-traffic tenant B. Global L2 hit rate can look high thanks to A while B's cold latency remains poor.

### 33.1. Do Not Infer Per-Tenant Counters from Global Statistics

Statistics do not automatically track every metric per tenant. If tenant-specific performance data is needed, use appropriate instrumentation while managing cardinality/privacy—do not add all tenant IDs as metric labels in large systems.

### 33.2. Multi-Tenancy Does Not Replace Authorization

Hibernate multi-tenancy and tenant-aware L2 caches help separate entity identities by tenant. Yet which resources user A may read within the same tenant remains an authorization question.

### 33.3. Do Not Use Hibernate Statistics as Data-Access Audit Evidence

Entity load counts do not identify the actor, resource ID, permission policy, or API response. Security auditing requires its own mechanism.

## 34. Practical Workflow for Diagnosing N+1

1. Seed a sufficiently large dataset, e.g., 30 Orders with distinct Lines and Customers.
2. Enable `hibernate.generate_statistics` in tests.
3. Commit fixtures and open a clean persistence context.
4. Capture `StatsSnapshot` or reset when the test is completely isolated.
5. Call the service and **actually perform DTO mapping**; do not stop right after the root query.
6. Read `entityLoadCount`, `entityFetchCount`, `collectionLoadCount`, `collectionFetchCount`, and `prepareStatementCount`.
7. Enable controlled SQL logs to spot repeated query shapes.
8. Adjust the fetch plan using batch fetch/EntityGraph/to-one fetch join/two-phase queries as appropriate.
9. Re-compare statistics, SQL timings, heap, and response latency.
10. Write a regression test with a query/fetch budget and representative fixtures.

### 34.1. Watch the Slope

If growing Orders from 10 to 100 increases SQL preparations from 11 to 101, the N+1 pattern is much clearer than in a test with only one Order.

### 34.2. Do Not Sacrifice Correctness to Lower Query Counts

A service returning missing child records can boast a low SQL preparation count. Tests must verify complete, accurate data before asserting performance budgets.

## 35. Common Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Forgetting to enable statistics | Counters stay 0 | Verify `isStatisticsEnabled()` |
| Treating entity loads as SQL count | Wrong conclusions | One query can load many entities |
| Treating collection loads as element count | Misjudged data size | One collection holds many elements |
| Looking only at `queryExecutionCount` | Misses lazy N+1 | Check fetch + prepare counts and SQL |
| Treating prepare count as DB round-trips | Wrong under batching/reuse | Use JDBC/DB metrics |
| Treating `entityUpdateCount` as bulk update rows | Wrong business counts | Use `executeUpdate`/DB auditing |
| Calling `stats.clear()` in production requests | Resets factory-wide counters | Use snapshots/rates instead of resets |
| Running parallel tests sharing Stats | Cross-test interference/resets | Isolate or run sequentially |
| Not clearing context after fixture setup | L1 hides N+1 | Use fresh `EntityManager` |
| Testing only warm cache | Cold-start regressions | Measure both cold and warm |
| Cutting SQL by fetch-joining multiple bags | Cartesian product/high heap | Use bounded fetch plans/projections |
| Raising JDBC batch size to fix lazy SELECTs | Wrong mechanism | Use batch fetching for reads |
| Reading role with wrong name | Wrong per-role stats | Discover runtime role names |
| Using raw query strings as metric labels | High cardinality/PII | Use bounded metric labels |
| Assuming cache hit implies read authorization | Security bug | Enforce separate authorization |
| Measuring only SQL count | Misses row volume/GC/locks | Measure latency, DB I/O, allocations |
| Reading factory A for persistence unit B | Wrong conclusions | Pick the right `SessionFactory` |
| Comparing counters across restarts as continuous | Negative/bogus rates | Handle resets properly |
| Enabling full bind logging in production | Leaks secrets/PII | Use sampling/redaction/access control |
| Using Statistics as an audit trail | Data lost on restarts/bulk ops | Use database/domain auditing |

## 36. Exercise 1: One Query, 100 Entities

An HQL query returns 100 newly hydrated Customers.

**Question:** Does `getEntityLoadCount()` definitely increase by 1?

**Explanation:** No. The counter can increase by the number of entity instances (~100), while the SQL SELECT may be just 1.

## 37. Exercise 2: Collection N+1

A query loads 20 Orders, then accesses lazy `lines` for each Order. Cache is cold, with no batch/subselect fetch.

**Question:** Which counters should you inspect?

**Explanation:** `collectionFetchCount`, `collectionLoadCount`, and `prepareStatementCount`; add SQL logs to confirm repeated SELECTs. `queryExecutionCount` may reflect only 1 HQL execution.

## 38. Exercise 3: JOIN FETCH

After adding `left join fetch o.lines`, `collectionFetchCount` drops sharply yet `collectionLoadCount` remains high.

**Question:** Is this a contradiction?

**Explanation:** No. Hibernate still initializes the collections, just without needing many separate collection-fetch SELECTs.

## 39. Exercise 4: Batch Fetching

There are 40 Orders, with `@BatchSize(size=20)` on `lines`.

**Question:** Does `collectionLoadCount` necessarily drop to 2?

**Explanation:** No. 40 collection instances may still be loaded, while SQL SELECT batches decrease; inspect prepared statements and SQL.

## 40. Exercise 5: Warm Cache

First, load Customer#7 from the database and populate L2 cache. Second, open a new `EntityManager` and load the same ID.

**Question:** Must a second SELECT execute?

**Explanation:** Not if Hibernate L2 cache hits with the right mapping/config, though entity materialization in the context may still occur. Cache hit, entity load, and SQL prepare are three separate measurements.

## 41. Exercise 6: Bulk HQL UPDATE

A bulk query updates status for 10,000 Orders.

**Question:** Must `entityUpdateCount` increase by 10,000?

**Explanation:** No. Bulk HQL DML is not per-entity lifecycle updates; use the bulk mutation result or DB metrics for affected row counts.

## 42. Exercise 7: Concurrent Delta

Thread A captures counters and runs a request; thread B concurrently imports 1,000 Products; Thread A captures counters again.

**Question:** Is A's delta accurate per request?

**Explanation:** No. `SessionFactory` statistics are shared counters and can include B's activity.

## 43. Exercise 8: Fixture Skewing the Test

A test creates 20 Orders and Lines in the same persistence context, then calls the service and observes very low SQL counts.

**Question:** Has this test proven there is no N+1?

**Explanation:** Not yet. L1 may already contain the entities/collections; separate setup from measurement and run with a clean context.

## 44. Checklist When Observing SessionFactory

1. Is `hibernate.generate_statistics` enabled on the right `SessionFactory`?
2. Does `isStatisticsEnabled()` return true?
3. Are the figures factory-global, or was per-request instrumentation used?
4. Are there multiple application pods or `EntityManagerFactory` instances?
5. Are concurrent requests/jobs running during measurement?
6. Were fixtures/setup committed and is the persistence context clean?
7. Are L1/L2/query caches cold or warm?
8. Is `entityLoadCount` unusually high relative to the DTOs returned?
9. Does `entityFetchCount` indicate lazy to-one fetches?
10. Does `collectionLoadCount` reflect initialized collections?
11. Does `collectionFetchCount` show signs of N+1?
12. Have you isolated the specific collection role?
13. Does `prepareStatementCount` scale with the number of root owners?
14. Is `queryExecutionCount` missing generated lazy SQL?
15. Do query-specific statistics use the exact query key?
16. Are auto-flushes occurring on read paths?
17. Are entity updates/inserts being confused with bulk DML?
18. Are JDBC batch size and batch fetching distinguished?
19. Are fetch-join queries multiplying SQL rows or paginating in memory?
20. Are cache hit rates interpreted relative to traffic mix?
21. Are there query plan misses caused by dynamic query literals?
22. Have you examined SQL logs, JDBC timings, and DB EXPLAIN alongside counters?
23. Are API latency/heap/GC measured alongside statement counts?
24. Do tests assert business correctness before query budgets?
25. Is `stats.clear()` avoided on concurrent production workloads?
26. Do logs/metrics avoid leaking secrets, raw SQL, or overly granular tenant IDs?
27. Is the statistics API protected from public exposure?
28. Have stats/cache APIs been checked for your Hibernate version?
29. Are regression tests backed by sufficiently large datasets?
30. Are performance conclusions based on end-to-end resource usage rather than a single counter?

## 45. Key Takeaways

- **`SessionFactory.getStatistics()`** reports Hibernate ORM activity at the `SessionFactory` scope; it is not automatically partitioned by request, tenant, or cluster.
- Enable via **`hibernate.generate_statistics=true`** and verify `isStatisticsEnabled()`.
- **Entity load** counts loaded entities; **entity fetch** counts fetch operations per ORM semantics; neither **equals SELECT count**.
- **Collection load** counts collection instances, not elements; **collection fetch** helps detect lazy-loading/N+1 but must be checked against corresponding SQL.
- Per-entity `EntityStatistics` and per-role `CollectionStatistics` pinpoint mappings causing over-fetching.
- **`queryExecutionCount` does not count all SQL** generated by lazy associations, identifier generation, and flushes.
- **`prepareStatementCount` measures JDBC statement preparations by Hibernate**, not rows or round-trips.
- `flushCount` is not commit count; managed writes and bulk DML have different statistical semantics.
- L1, L2, query cache, and query plan cache are distinct mechanisms; hits/misses carry different meanings.
- **`JOIN FETCH`** can reduce separate SELECTs yet still load many entities/collections and multiply SQL rows.
- **Batch fetching** reduces SELECTs on reads; **JDBC batching** optimizes DML writes.
- `Statistics.clear()` resets shared counters; it does not clear the `EntityManager` or L2 cache.
- Statistics tests require a clean context, defined cache state, and no concurrent workload noise.
- Production monitoring requires controlled overhead, bounded metric labels, and protection of query/tenant details.
- To pinpoint slowness, combine Statistics with SQL logs, JDBC tracing, database execution plans, heap profiles, and API latency.

**Conclusion:** Hibernate Statistics answer **how many entities/collections were loaded, how many associations were fetched, how many JDBC statements were prepared, and how caches behaved**. Their greatest value lies in reading the right measurement layer: one SQL statement can hydrate many entities, one collection fetch does not equal one collection element, and one HQL query can trigger numerous lazy SQL loads. Use counters to form hypotheses, verify them with SQL/database metrics, adjust fetch plans or batching per use case, and verify correctness and performance with realistic integration tests.
