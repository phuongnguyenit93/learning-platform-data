# Evaluating Memory, Connection Counts, and Behavior Under Concurrent Load

A Hibernate application that runs smoothly for a few test users is not guaranteed to withstand production load. As concurrency rises, problems typically surface across three interconnected resource groups:

- **Memory:** How many entities, dirty-checking snapshots, collections, and query results is a Session holding? Is the JVM allocating too many objects or running GC constantly?
- **Connections:** Are there enough JDBC connections for the workload? How long do requests wait on the pool? Are connections held too long inside transactions?
- **Concurrent behavior:** Do concurrent reads and writes trigger lock contention, deadlocks, optimistic-lock failures, connection starvation, or steep latency spikes?

Sound evaluation requires observing Hibernate, the JVM, the connection pool, and the database together. Increasing heap size or raising connection counts in isolation often just shifts the bottleneck to another layer.

This lesson belongs to the **Performance** chapter of the *Data Persistence Relational Access ORM Hibernate* module. It targets Hibernate ORM 6.x/7.x, JDBC, HikariCP, and Spring Boot, focusing on measurement, reading metrics, designing load tests, and choosing evidence-backed optimizations.

## 1. Three Resource Groups and Their Relationships

~~~text
HTTP / message / batch requests
              |
              v
       Application threads
              |
              v
       Transaction boundary
              |
              v
        Hibernate Session
      /       |          \
     v        v           v
 L1 cache  Action queue  Fetch state
     \        |           /
      \       v          /
       JDBC connection pool
              |
              v
          Database
       /      |       \
   CPU/IO   Locks    Buffer cache
~~~

Inside a request:

1. An application thread holds the request's stack and objects.
2. The Session holds the persistence context and managed entity/collection state.
3. Hibernate handles SQL generation, dirty checking, and the action queue.
4. The transaction needs a JDBC connection when executing database work.
5. The database handles SQL, locks, indexes, I/O, and transaction logs.
6. When the transaction ends, the connection returns to the pool; the Session closes or releases per its scope.

A request can retain heap memory over a long window while holding a JDBC connection for only part of that time, depending on connection handling mode and transaction boundaries. Conversely, a slow transaction can hold a connection while waiting on locks or application code, exhausting the pool even while application CPU sits idle.

## 2. Minimum Metric Set

| Tier | Metric | Question |
| --- | --- | --- |
| JVM | Heap used/committed/max | Is heap climbing steadily or nearing limits? |
| JVM | Allocation rate, GC pause | Are object churn and GC hurting latency? |
| JVM | Thread count, blocked threads | Are threads blocked or waiting excessively? |
| Hibernate | Entity load/fetch counts | How many entities is the ORM loading? |
| Hibernate | Query executions, prepared statements | Is there N+1 or repeated querying? |
| Hibernate | Flush count, L2 cache hits/misses | Are flushes or caching behaving abnormally? |
| Pool | Active, idle, pending | Are requests queued waiting for connections? |
| Pool | Acquire time, usage time | How long does borrowing and holding a connection take? |
| Database | Active sessions, CPU, I/O | Which DB resource is saturated? |
| Database | Lock waits, deadlocks | What are transactions contending over? |
| Application | Throughput, p50/p95/p99 | What latency do users experience? |
| Application | Error/timeout rate | At what load level does the system fail? |

Metrics must share aligned time windows and timestamps. A single point-in-time snapshot of heap or pool state rarely suffices to explain root causes.

## 3. Sessions and the Persistence Context Consume Memory

A Hibernate **Session** is more than a thin JDBC connection wrapper. It manages the persistence context (first-level cache, L1), identity map, entity state, collection state, and pending flush actions.

When loading an entity, Hibernate may retain:

- The entity instance on the heap.
- An entry describing the entity and its managed status.
- Snapshots or state needed for dirty checking.
- Collection wrappers and collection snapshots.
- Proxy or bytecode-enhanced state if used by mappings.
- Pending insert/update/delete actions in the action queue.
- Cross-entity object references via associations.
- Query result lists or application-held DTOs/objects.

Example:

~~~java
List<Order> orders = session.createSelectionQuery(
    "from Order o",
    Order.class
).getResultList();
~~~

If this returns 200,000 `Order` instances, the Session can retain every managed instance and its tracking state. The application also holds the result `List`, so entities cannot be garbage-collected merely by finishing a loop iteration.

### Memory Scales with Managed Objects

~~~text
Heap used
  = application objects
  + Session/persistence context
  + managed entity state
  + collection state
  + query results
  + caches
  + JDBC/driver buffers
  + framework/runtime overhead
~~~

No single bytes-per-entity number applies universally across mappings. An entity with a few scalar fields looks very different from one with eager associations and large collections. Measure via heap profiling on realistic data.

## 4. L1 Cache Belongs to the Session

Inside one Session, the same entity identity is generally represented by a single managed instance:

~~~java
Product first = session.find(Product.class, 42L);
Product again = session.find(Product.class, 42L);

assert first == again;
~~~

Hibernate returns the same instance without querying the database again.

Benefits:

- Avoids reloading an already-managed entity.
- Supports dirty checking.
- Preserves identity semantics within a unit of work.
- Coordinates cascades and association state.

Costs:

- Loaded entities can stay on the heap until detach/clear/close and all external references vanish.
- Long-lived Sessions can accumulate thousands or millions of managed objects.
- Large collections can pin entire object graphs.
- Dirty checking across too many managed entities turns flushes into CPU hotspots.

**Sessions must be short-lived, typically matching one unit of work / transaction**, never singletons or Sessions kept alive all day.

## 5. Dirty Checking and Snapshot State

Hibernate must detect mutations on managed entities to emit UPDATEs during flush. Depending on mappings, bytecode enhancement, and read-only mode, Hibernate uses snapshots or state tracking.

~~~java
Product product = session.find(Product.class, 42L);
product.setName("Updated name");

transaction.commit();
~~~

On flush, Hibernate identifies modified entities and generates the corresponding SQL.

When a Session holds 100,000 managed entities, flushing inspects substantial state—consuming CPU, allocations, SQL preparation, and DB work.

Never keep thousands of entities loaded just to update a few records. Use narrow queries, DTOs, or batch/chunk processing.

### Read-Only Mode

For read-only workflows, consider:

~~~java
session.setDefaultReadOnly(true);
~~~

or per query:

~~~java
query.setReadOnly(true);
~~~

Read-only mode can cut snapshot/dirty-checking work depending on mapping and Hibernate version. It is a usage contract: do not mutate read-only objects expecting Hibernate to persist them. Verify exact behavior in your Hibernate version, particularly alongside bytecode enhancement and associations.

Read-only mode is not a database lock and does not replace transaction isolation.

## 6. Flush Does Not Free the Persistence Context

Distinguish clearly:

- **flush()** synchronizes pending changes down to the database.
- **clear()** detaches all entities from the persistence context.
- **close()** ends the Session and releases lifecycle resources.
- **commit()** completes the transaction; generally triggers a flush per flush mode/contract.

**Calling `flush()` does not make the Session forget loaded or persisted entities.**

Insufficient example:

~~~java
for (int i = 0; i < 100_000; i++) {
    session.persist(new Product("SKU-" + i));
    if (i % 50 == 0) {
        session.flush();
    }
}
~~~

Even with periodic flushes, the persistence context still retains all 100,000 `Product` instances.

For batch inserts, combine `flush()` and `clear()`:

~~~java
int batchSize = 50;

for (int i = 0; i < products.size(); i++) {
    session.persist(products.get(i));

    if ((i + 1) % batchSize == 0) {
        session.flush();
        session.clear();
    }
}

session.flush();
session.clear();
~~~

After `clear()`, entities in the Session are detached. Unflushed changes would be lost on `clear()`, so **flush before clear** whenever pending edits must be persisted.

### `flush`/`clear` Does Not End the Transaction

When one million rows still sit inside a single transaction:

- DB transaction logs / undo retention can balloon.
- Locks stay held longer.
- The JDBC connection remains tied up.
- Rollback can be slow.
- Replication/cleanup can be impacted.

Where business rules allow, commit chunk by chunk using separate transactions/Sessions. If whole-job atomicity is mandatory, budget for the large transaction cost or redesign using staging tables, checkpoints, and idempotent chunks.

## 7. Chunked Batch Inserts

Native Hibernate example:

~~~java
void insertChunk(
        SessionFactory sessionFactory,
        List<ProductInput> chunk) {

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        try {
            int count = 0;

            for (ProductInput input : chunk) {
                session.persist(
                    new Product(input.sku(), input.name())
                );

                if (++count % 50 == 0) {
                    session.flush();
                    session.clear();
                }
            }

            session.flush();
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
~~~

`ProductInput` is an illustrative input DTO. The caller slices data into chunks and invokes the method per chunk.

| Single transaction for the whole batch | One transaction per chunk |
| --- | --- |
| Whole-batch atomicity | Each chunk commits independently |
| Rollback can be huge | Retries and checkpoints are easier |
| Long-held connections and locks | Shorter resource hold per chunk |
| Large transaction logs | More commits |
| Hard to resume on failure | Can resume from committed chunks |

If chunk 1 commits and chunk 2 fails, you cannot rely on full-batch rollback. Design idempotency, unique keys, and checkpointing.

## 8. JDBC Batching Differs from Fetch Size

Two often-confused concepts:

- **JDBC batch size:** groups multiple DML statements for batched driver submission.
- **JDBC fetch size:** hints to the driver how many rows to fetch per trip when reading a result set.

JDBC batching settings:

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
~~~

`hibernate.jdbc.batch_size` lets Hibernate group compatible INSERT/UPDATE statements into JDBC batches. A value of 50 is just an illustrative starting point; tune and measure against your driver and database.

### Identifier Generators Matter

With `IDENTITY` ID generation, Hibernate typically must execute each `INSERT` immediately to read the generated key, preventing standard insert batching. Sequence-based generators generally batch much better, subject to DBMS and schema support. Never switch ID strategies without verifying migrations, portability, and semantics.

`hibernate.jdbc.batch_versioned_data` governs batching for version-checked UPDATEs/DELETEs. Defaults and behavior vary by version and dialect; never toggle it blindly based on an outdated example.

## 9. Reading Large Datasets: Avoid Materializing Full Lists

~~~java
List<AuditRecord> records = session.createSelectionQuery(
    "from AuditRecord order by id",
    AuditRecord.class
).getResultList();
~~~

This query can retain all rows in the `List` plus managed entity state in the Session.

Alternatives:

1. DTO projections when entity lifecycle / dirty checking is unneeded.
2. Keyset pagination to process page by page.
3. Scrolling/streaming with proper resource closing.
4. Chunked batch reads across short Sessions.
5. Native/JDBC streaming for direct result-set control.

DTO projection example:

~~~java
List<ProductRow> rows = session.createSelectionQuery(
    """
    select new com.example.ProductRow(p.id, p.sku, p.name)
    from Product p
    order by p.id
    """,
    ProductRow.class
).getResultList();
~~~

`ProductRow` is a DTO with a matching constructor. DTOs skip managed entity registration, cutting persistence-context overhead.

### Streams Must Be Closed

~~~java
try (Stream<Product> stream = session.createSelectionQuery(
        "from Product p order by p.id",
        Product.class
    ).getResultStream()) {

    stream.forEach(this::process);
}
~~~

Closing the `Stream` frees underlying resources. However, **never assume every provider/driver truly streams without buffering**. Check Hibernate version, driver fetch behavior, JDBC fetch size, and heap profiles. Streams can still pressure memory if entities stay retained in the Session or application references accumulate.

## 10. Scrolling and JDBC Fetch Size

When reading huge volumes, Hibernate scroll APIs or forward-only JDBC result processing can fit.

~~~java
query.setFetchSize(500);

try (ScrollableResults<Product> results =
         query.scroll(ScrollMode.FORWARD_ONLY)) {

    while (results.next()) {
        Product product = results.get();
        process(product);
    }
}
~~~

`ScrollableResults` generic/return signatures differ across Hibernate major versions; check your project's API. This snippet illustrates the concept rather than guaranteeing compilation across versions.

Fetch size is a **hint to the JDBC driver**, not a hard heap limit. Drivers and databases interpret it differently; some drivers require specific transaction/cursor modes for genuine streaming.

When scrolling entities, the persistence context still accumulates read entities. `flush`/`clear` by chunk if modifying data within lifecycle limits, or switch to scalars/DTOs/JDBC when managed entities are unnecessary.

## 11. Pagination: Offset vs. Keyset

Offset pagination:

~~~java
List<Product> page = session.createSelectionQuery(
    "from Product p order by p.id",
    Product.class
)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

Works well for small page counts or arbitrary page jumping in UIs. Large offsets force the DB to scan/skip many rows, and concurrent writes between pages can cause duplicates or skipped items.

Keyset pagination:

~~~java
List<Product> page = session.createSelectionQuery(
    """
    from Product p
    where p.id > :lastId
    order by p.id
    """,
    Product.class
)
.setParameter("lastId", lastSeenId)
.setMaxResults(pageSize)
.getResultList();
~~~

Keyset uses the last row values from the prior page as a cursor. Requires deterministic ordering and a complete cursor. When sorting across multiple columns such as `(createdAt, id)`, include all columns in the cursor and tuple/compound predicate.

Keyset excels for batch exports and infinite scroll; it does not replace offset in every UI.

## 12. N+1 Queries and Memory Pressure

Fetching 100 `Order`s followed by lazy-loading each `Order`'s `Customer` separately triggers:

~~~text
1 query fetching Orders
100 queries fetching Customer
-----------------------------
101 SQL executions
~~~

N+1 multiplies round trips, statement preparation, connection hold time, transaction duration, entity hydration, and object allocations.

Options:

- Fetch joins where appropriate.
- EntityGraphs.
- Batch fetching via `@BatchSize` or `hibernate.default_batch_fetch_size`.
- DTO projections.
- Dedicated queries for needed associations.

Example:

~~~java
@OneToMany(mappedBy = "order")
@BatchSize(size = 32)
private List<OrderLine> lines;
~~~

Or:

~~~properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
~~~

Batch fetching consolidates lazy loads into fewer queries. Measure batch sizes carefully; overly large values create wide `IN` lists and memory spikes.

### Collection Fetch Joins and Pagination

Fetch-joining a to-many collection multiplies SQL result rows. Combining collection fetch joins with pagination causes well-known problems; Hibernate may paginate in memory or warn/fail depending on config and version.

Enable:

~~~properties
spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

to catch this early. Alternatives include paging IDs first then fetching associations for that ID slice, or using DTO queries.

## 13. Caches and Memory Costs

| Cache | Scope | Purpose | Cost |
| --- | --- | --- | --- |
| L1 persistence context | Single Session | Identity map, dirty checking | Grows with managed entities |
| L2 entity cache | SessionFactory / cache provider | Reuses entity state | Heap / off-heap / remote cache |
| Collection cache | Cache provider | Collection membership/state | Entries and invalidation |
| Query cache | Cache provider | Query result metadata | Memory + invalidation |
| Application cache | Application | DTO/domain result cache | App-managed |

L2 caching does not automatically improve performance. On frequently mutated or rarely re-read data, caching adds memory and invalidation overhead without meaningfully cutting DB load.

Nor does the query cache simply cache arbitrary SQL. It requires configured cache regions and invalidation. Caching every query inflates memory and churn.

Cache only queries with repetitive access patterns, suitable data stability, and measured hit gains. Configure explicit capacity bounds, expiry, and eviction on the provider.

## 14. Measuring Off-Heap and Total Process Memory

Process memory covers more than Java heap:

~~~text
Process memory
  = Java heap
  + Metaspace
  + Thread stacks
  + Direct/native buffers
  + JDBC driver/native allocations
  + JIT/code cache
  + JVM/native overhead
~~~

Heap can stay healthy while the container hits OOM from direct buffers, thread stacks, or native allocations.

Monitor:

- Post-GC heap used and long-term trend.
- Old-generation occupancy.
- Allocation rate.
- GC pause p95/p99.
- GC cycle frequency.
- Live objects and retained sizes in heap dumps.
- Thread count and stack footprint.
- Direct buffer pool usage.
- Container RSS / cgroup memory.
- JDBC driver buffers on large result sets.

Use Java Flight Recorder (JFR), heap dumps, and profilers to trace retention. Never call rising warm-up heap a memory leak; check post-GC baselines across extended workload cycles.

## 15. Hibernate Statistics

Enable statistics:

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Read metrics:

~~~java
Statistics statistics = sessionFactory.getStatistics();

long entityLoads = statistics.getEntityLoadCount();
long entityFetches = statistics.getEntityFetchCount();
long queryExecutions = statistics.getQueryExecutionCount();
long preparedStatements = statistics.getPrepareStatementCount();
long flushes = statistics.getFlushCount();
~~~

Additional useful counters depending on Hibernate version:

- `getSecondLevelCacheHitCount()`
- `getSecondLevelCacheMissCount()`
- `getSecondLevelCachePutCount()`
- `getConnectCount()`
- `getOptimisticFailureCount()`
- Per-query statistics when enabled.

Statistics are `SessionFactory`-wide counters, not automatic per-HTTP-request dashboards. In multi-tenant apps, do not infer single-tenant behavior from global counters without added instrumentation.

Statistics carry overhead; enable deliberately for benchmarks/observability and check runtime cost. Reset between isolated benchmark phases for clean baselines.

## 16. Combining Hibernate, JVM, and Database Metrics

Slow queries can originate at several tiers:

~~~text
Application:
  Thread pool queueing?
  CPU / serialization?

Hibernate:
  N+1?
  Too many managed entities?
  Flush / dirty checking?

Connection pool:
  Waiting for connection?
  Connection held too long?

Database:
  Slow execution plan?
  Lock wait?
  I/O saturation?
~~~

Never blame "Hibernate is slow" from endpoint latency alone. Decompose into:

- Request queue time.
- Session/transaction setup.
- Connection acquisition time.
- SQL execution time.
- Result fetch/hydration time.
- Application processing.
- Flush/commit time.
- Serialization/network.

Tracing/Micrometer/OpenTelemetry can correlate requests with JDBC spans. Avoid putting tenant IDs or sensitive SQL parameters into high-cardinality metric labels.

## 17. What Does the Connection Pool Do?

Opening fresh JDBC connections is costly: network handshake, authentication, TLS, server session setup, and resource allocation. Connection pools pre-maintain reusable connections across transactions.

~~~text
Hibernate / JDBC
       |
       v
Connection pool
  |     |      |
  C1    C2     C3 ...
       |
       v
Database
~~~

Pools track:

- Active connections: currently checked out.
- Idle connections: waiting ready.
- Pending/waiting threads: queued for a connection.
- Maximum pool size.
- Minimum idle.
- Acquisition timeout.
- Connection usage duration.
- Leak detection / validation metrics.

In Spring Boot, HikariCP is typically the default pool when present. Never create a new pool per Session.

## 18. A Session Does Not Always Hold a Connection for Its Entire Lifetime

Hibernate supports connection handling modes and can delay acquiring a JDBC connection until SQL actually needs execution. Release timing depends on transaction mode, provider, and configuration.

- Opening a Session does not automatically mean checking out a connection immediately.
- An active transaction executing SQL generally holds a connection per its handling mode.
- Connections return to the pool on transaction completion or per configured release mode.
- Never assume Session open/close timing equals connection checkout/return timing.

Measure live pool metrics rather than guessing from open Session counts.

## 19. Pool Size Should Not Equal Thread Count

Having 200 application worker threads does not mean the DB should receive 200 connections from that instance.

If the database handles roughly 30 concurrent transactions efficiently for the current workload, opening more connections adds context switching, lock contention, per-session DB memory, and higher latency.

Pool size is a decision about **database capacity and connection hold time**, not application max thread count.

## 20. Estimating Concurrency with Little's Law

Little's Law:

\[
L = \lambda \times W
\]

Where:

- \(L\): average concurrent requests/transactions occupying the resource.
- \(\lambda\): average throughput (transactions/second).
- \(W\): average resource hold time (seconds).

Hypothetical example:

- Database throughput: 80 transactions/second.
- Average connection hold time: 0.15 seconds.

\[
L = 80 \times 0.15 = 12
\]

Roughly 12 connections are busy on average. This is **not a direct formula for maximum pool size**. Factor in bursts/variance, tail transaction latency, DB headroom, instance count, and competing workloads.

If connection hold time jumps to 1 second instead of 0.15 seconds:

\[
L = 80 \times 1 = 80
\]

Pool pressure multiplies even at identical throughput. Cutting connection hold time usually beats simply raising pool size.

## 21. System-Wide Connection Budget

~~~text
12 application instances
maximumPoolSize = 20 each

Potential pool connections:
12 × 20 = 240
~~~

The database also reserves connections for migrations, admin/monitoring, background workers, reporting, and sibling services.

| Component | Instances | Pool max/instance | Potential total |
| --- | ---: | ---: | ---: |
| API service | 8 | 15 | 120 |
| Worker service | 3 | 8 | 24 |
| Reporting service | 2 | 5 | 10 |
| Migration/admin reserve | — | — | 10 |
| Planned total | | | 164 |

Illustrative numbers only. Compare total pool potential against real DB `max_connections` and safety reserve. Autoscaling can spike total connections unexpectedly.

## 22. HikariCP Configuration

Spring Boot example:

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 30000
      max-lifetime: 1700000
      idle-timeout: 600000
      validation-timeout: 5000
      leak-detection-threshold: 60000
~~~

Do not copy these figures blindly across systems. Align with DB/network idle timeouts, replica count, DB connection limits, transaction durations, and pool telemetry.

Monitor:

- Active.
- Idle.
- Pending.
- Maximum.
- Acquisition time.
- Usage time.
- Timeout count.

When Pending climbs steadily and Active hugs max, the pool is under pressure. Root causes include slow SQL, lock waits, leaks, or overly long transactions holding connections; raising `maximum-pool-size` often misses the real cause.

Leak detection thresholds help surface long-held connections in diagnostics, though overly tight thresholds trigger false positives—and leak detection logs warnings rather than closing leaked connections automatically.

## 23. Connection Acquisition Timeouts

When the pool is exhausted, threads wait until a connection frees up or timeout expires.

~~~yaml
spring:
  datasource:
    hikari:
      connection-timeout: 30000
~~~

On timeout, the pool throws an exception. Do not inflate timeouts to several minutes to mask saturation; request threads stay blocked longer and queueing cascades outward.

Diagnose:

1. Is Active hitting max?
2. Are Pending threads climbing?
3. Is Usage time increasing?
4. Did SQL duration or lock waits jump?
5. Are transactions staying open without running SQL?
6. Is there a connection leak or unclosed resource?
7. Does summed max pool size across replicas exceed DB capacity?

## 24. Connection Leaks and Overly Long Transactions

With raw JDBC, always use try-with-resources:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "select id from products where sku = ?"
         )) {

    statement.setString(1, sku);

    try (ResultSet resultSet = statement.executeQuery()) {
        // Read results.
    }
}
~~~

With Hibernate/Spring, let the framework manage connections; never borrow connections directly from the `DataSource` and forget to close them.

Long transactions also tie up connections without being leaks:

~~~java
@Transactional
public void processOrder(Long id) {
    Order order = repository.findById(id).orElseThrow();

    callSlowRemoteApi();
    performMoreDatabaseWork(order);
}
~~~

Never call remote APIs or wait on user I/O inside a database transaction unnecessarily. Read data, run off-DB work, then open a brief transaction to persist changes—accounting for consistency and optimistic locking if data can mutate in between.

## 25. Pool Starvation with Nested Transactions

Failure scenario:

- N threads start outer transactions.
- Each thread holds one connection.
- Each thread invokes `REQUIRES_NEW`, requesting a second connection.
- No idle connections remain in the pool.
- Inner transactions block waiting for connections while outer transactions cannot progress.

This deadlocks the pool into connection starvation depending on pool sizing and concurrency.

Review transaction propagation, avoid holding outer connections needlessly, minimize nested `REQUIRES_NEW` patterns, bound worker concurrency, and ensure pool headroom for actual nested needs.

Do not "solve" it by growing the pool infinitely.

## 26. Database Capacity Is the Ultimate Ceiling

A pool can offer 100 connections while the database only serves ~25 concurrent transactions efficiently for that workload.

When the DB saturates:

- CPU spikes.
- I/O queues build.
- Lock waits and deadlocks climb.
- Query p95/p99 spikes.
- Buffer cache hit ratios drop.
- Transaction log / WAL pressure rises.
- Connection usage times lengthen.
- Pool Pending climbs in lockstep.

When pool Active is high and DB CPU or locks are already saturated, raising max pool size usually makes matters worse. Tune queries/indexes, shorten transactions, bound concurrency, or scale DB capacity instead.

## 27. Sessions Are Not Thread-Safe

Hibernate `Session` is not thread-safe. Never share a single `Session` or `EntityManager` across multiple threads.

Incorrect:

~~~java
@Component
public class SharedRepositoryHelper {

    private Session session;

    public void initialize(Session session) {
        this.session = session;
    }

    public Product load(Long id) {
        return session.find(Product.class, id);
    }
}
~~~

Two concurrent requests can corrupt the same persistence context, transaction, and JDBC resources.

Correct pattern:

- One Session/EntityManager per unit of work.
- Explicit transaction boundaries.
- Share `SessionFactory` safely across threads.
- Never pass a `Session` across threads.
- Never store managed entities in singleton application state.
- Map to DTOs/value objects before passing data outward.

## 28. Optimistic Locking with `@Version`

When two transactions update the same entity concurrently, optimistic locking catches lost updates:

~~~java
@Entity
public class Inventory {

    @Id
    private Long id;

    private int available;

    @Version
    private long version;
}
~~~

Both transactions read version 5:

~~~text
Transaction A: read version 5
Transaction B: read version 5

A updates row where version = 5
  -> version becomes 6

B updates row where version = 5
  -> affected rows = 0
  -> optimistic lock failure
~~~

Hibernate/JPA throws `OptimisticLockException` or a matching wrapper.

Optimistic locking fits scenarios where conflicts are relatively infrequent. It does not auto-retry safely; retries must verify business idempotency and confirm input data remains valid.

## 29. Pessimistic Locking and Lock Contention

Hibernate/JPA supports lock modes such as `PESSIMISTIC_WRITE`:

~~~java
Inventory inventory = entityManager.find(
    Inventory.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

The database locks the row until transaction end. This serializes critical updates at clear costs:

- Concurrent transactions block waiting.
- Lock durations track transaction duration.
- Deadlocks occur if lock acquisition order varies.
- Throughput drops on hot rows.
- Connections remain held while waiting on locks.

Use pessimistic locks selectively where business semantics require them and contention has been measured. Never lock all entities just to avoid handling optimistic-lock exceptions.

If transaction A locks row 1 then row 2 while B locks row 2 then row 1, deadlocks occur. Acquiring rows in a deterministic order reduces some deadlocks, though it cannot prevent every deadlock pattern.

## 30. Isolation Levels and Concurrency

| Isolation | General meaning |
| --- | --- |
| READ UNCOMMITTED | May read uncommitted changes depending on DB |
| READ COMMITTED | Each statement observes committed data |
| REPEATABLE READ | Snapshot / row stability depending on DB |
| SERIALIZABLE | Strict isolation; can induce serialization failures/retries |

Hibernate relies on the isolation semantics provided by JDBC and the database. Never assume identically named isolation levels enforce identical guarantees across different database engines.

Choose isolation based on business invariants rather than throughput alone. Raising isolation requires testing lock waits, serialization failures, and retry handling.

## 31. Flush Modes and SQL Emitted Inside Transactions

Hibernate may flush before certain queries so those queries see relevant pending edits.

~~~java
session.persist(new Product("NEW-1"));

List<Product> products = session.createSelectionQuery(
    "from Product p where p.sku like 'NEW-%'",
    Product.class
).getResultList();
~~~

Depending on flush mode and touched query spaces, Hibernate may flush the pending `INSERT` ahead of the `SELECT`.

This can surprise latency if a Session accumulates heavy pending work. Avoid interleaving massive writes and queries in one Session without understanding flush behavior.

Never alter flush mode solely to suppress SQL without verifying consistency consequences.

## 32. Matching Techniques to the Bottleneck

| Optimization | Solves | Does not solve |
| --- | --- | --- |
| JDBC batching | Cuts DML round trips | Does not shrink managed entity count |
| Batch fetching | Mitigates N+1 | Does not optimize arbitrary query plans |
| Fetch join | Loads associations in one SQL | Can multiply rows and break pagination |
| DTO projection | Avoids unneeded entity state | No dirty checking / lifecycle |
| Flush/clear | Caps persistence-context growth | Does not commit transactions |
| Pagination | Bounds chunk size | Deep OFFSET still costs DB work |
| L2 cache | Cuts DB reads on suitable data | Memory and invalidation costs remain |

Never flip every switch at once. Isolate the bottleneck first.

## 33. Commonly Tuned Hibernate Settings

Spring Boot example:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        generate_statistics: true
        jdbc:
          batch_size: 50
          fetch_size: 200
        order_inserts: true
        order_updates: true
        default_batch_fetch_size: 32
        query:
          fail_on_pagination_over_collection_fetch: true
~~~

Numbers 50/200/32 are illustrative; confirm property bindings and Hibernate version compatibility.

- `generate_statistics`: turns on Hibernate statistics.
- `jdbc.batch_size`: JDBC DML batching.
- `jdbc.fetch_size`: JDBC fetch hint.
- `order_inserts`/`order_updates`: sorts DML to maximize batch grouping.
- `default_batch_fetch_size`: batched lazy loading.
- `fail_on_pagination_over_collection_fetch`: catches pagination paired with collection fetch joins.

Never leave SQL bind-parameter `TRACE` logging enabled permanently in production; it logs sensitive values and incurs heavy I/O overhead.

## 34. Micrometer and Connection Pool Metrics

Spring Boot Actuator / Micrometer expose JVM, HikariCP, and datasource metrics depending on dependencies and configuration.

A practical dashboard tracks:

- Hikari active / idle / pending / max connections.
- Connection acquisition duration.
- Connection usage duration.
- JVM heap used / max.
- GC pauses and allocation rate.
- Thread pool active / queue depth.
- HTTP request p95/p99 and error rates.
- Hibernate statistics.
- DB active sessions / locks / slow queries.

Avoid attaching raw tenant IDs as metric labels across unbounded tenant counts. Use sampled logs/traces or tenant tiers instead.

## 35. SQL Logging and Execution Plans

In development environments:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Logger names and binding output depend on Hibernate version. Bind logs expose sensitive data; do not leave them enabled broadly in production.

When a query runs slowly:

1. Capture real SQL and bind types/values safely.
2. Run `EXPLAIN` or capture the DB execution plan.
3. Inspect indexes, cardinality, and selectivity.
4. Inspect join order, sorts, scans, and temp spills.
5. Check lock waits and transaction duration.
6. Cross-check ORM hydration and object allocations.
7. Compare p95/p99 before and after changes.

A query with fast DB execution yet slow endpoint latency may be hydrating tens of thousands of entities or serializing a huge graph.

## 36. Designing Reliable Load Tests

Load tests must reflect real workloads rather than hammering a single query in an infinite loop.

Specify read/write mix, query mix, result sizes, hot rows, tenant/data skew, transaction lengths, background batch jobs, cache states, replica counts, pool config, and realistic DB table sizes/indexes.

Test datasets must be large enough for execution plans, caches, and locks to mirror production. A 1,000-row table does not behave like a 100-million-row production table.

## 37. Load Test Phases

~~~text
Warm-up
   |
   v
Ramp-up: gradually increase concurrent users
   |
   v
Steady state: hold target load
   |
   v
Peak/spike: surge rapidly above normal
   |
   v
Soak: sustain load for extended duration
   |
   v
Recovery: drop load and observe stabilization
~~~

| Phase | Purpose |
| --- | --- |
| Warm-up | Warm JIT, connection pools, and caches |
| Ramp-up | Find where latency begins climbing |
| Steady state | Measure sustained throughput |
| Spike | Test burst handling and queueing |
| Soak | Surface memory/connection leaks and cache growth |
| Recovery | Verify pool/heap/queues return to normal |

Exclude warm-up intervals from benchmark results. Record duration, concurrency, and workload profile for every phase.

## 38. Throughput and Latency Percentiles

Track at minimum: transactions per second, p50, p95, p99, error/timeout rates, queue/wait times, and successful DB commits per second.

Mean latency hides tail latency. When p50 sits at 40 ms while p99 spikes to 4 seconds, a slice of users suffers terrible responsiveness.

~~~text
Concurrency increases
      |
      v
Throughput rises toward saturation point
      |
      v
DB / locks / pool saturate
      |
      v
Latency and errors climb
      |
      v
Throughput plateaus or drops
~~~

Locate the saturation inflection point rather than testing only arbitrary peak concurrency.

## 39. Soak Tests Catch Long-Horizon Failures

A 5-minute test can miss retained Session/entity references in caches, uncleaned `ThreadLocal`s, rare connection leaks, unbounded cache growth, pool churn, climbing GC pressure, DB log/replication lag, or growing job backlogs.

Run sustained steady load long enough to track **post-GC heap**, active connections, cache sizes, thread counts, and queue depths. Heap stabilizing after warm-up looks very different from heap climbing monotonically.

## 40. Hot Spots and Data Skew

Load tests accessing uniform random IDs fail to reproduce hot rows. Production often exhibits:

- One hot inventory row updated by many buyers.
- One contended account balance.
- One giant tenant generating most traffic.
- One parent entity holding a massive collection.
- Hot unique keys or sequences.
- Background batch scans colliding with live API writes.

Model realistic skewed distributions in tests and track lock waits, deadlocks, optimistic failures, and p99.

## 41. Coordinating Thread Pools and Connection Pools

An application can run 200 worker threads over a 20-connection Hikari pool. When each DB unit holds one connection, at most ~20 DB operations execute concurrently from that pool.

That ratio is not inherently wrong—remaining threads may handle CPU work or async I/O—but if all 200 threads sit blocked waiting for a connection, queueing and stack memory rise with zero throughput gain.

Distinguish app worker concurrency, concurrent transactions, checked-out connections, DB capacity, async executor queues, and threads blocked on the pool.

Overly wide worker pools holding threads waiting for DB connections increase heap/stack pressure. Apply admission control / backpressure rather than simply enlarging every pool.

## 42. Lock Waits and Deadlocks

Transactions waiting on row/table locks can keep holding JDBC connections. Connection usage time climbs, active pool connections rise, pending requests accumulate, and endpoint latency spikes even with low app CPU.

Inspect DB wait events and deadlock logs. Identify blocking transactions, locking SQL, and row access order.

Mitigations include:

- Shortening transaction duration.
- Accessing/updating rows in consistent order.
- Adding targeted indexes to shrink scanned/locked rows.
- Reducing hot-spot contention.
- Using optimistic locking where appropriate.
- Applying pessimistic locking selectively.
- Retrying deadlocks/serialization failures with backoff when operations are idempotent.

Never blindly retry arbitrary exceptions; side effects could repeat.

## 43. Optimizing Write Throughput

For batch writes:

1. Enable appropriate JDBC batching.
2. Verify whether the ID generator permits batching.
3. Consider `order_inserts` / `order_updates`.
4. `flush`/`clear` per chunk to bound L1.
5. Limit transaction duration where business semantics permit.
6. Audit indexes/constraints for write amplification.
7. Measure lock waits and WAL/transaction-log throughput.
8. Use bulk DML where semantics allow.

Bulk updates can outperform entity-by-entity loops while bypassing callbacks/dirty checking and leaving managed entities stale. Manage persistence contexts and caches carefully afterward per Hibernate semantics.

## 44. Optimizing Read Throughput

- Pick DTO projections when managed entities are unnecessary.
- Narrow selected columns instead of loading wide graphs.
- Use pagination/keyset pagination for large datasets.
- Fix N+1 via batch fetching or explicit fetch plans.
- Align indexes with actual execution plans.
- Avoid wide collection fetch joins.
- Use read-only transactions/hints when semantically valid.
- Consider L2/query caches for hot, rarely mutated reads.
- Never keep a Session open across remote calls or slow serialization.

`@Transactional(readOnly=true)` does not guarantee database read-only enforcement on its own. Spring/Hibernate can optimize flushing/dirty checking depending on config; DB-level enforcement is separate.

## 45. Open Session in View and Resource Lifetimes

Open Session in View (OSIV) keeps the persistence context alive through controller/view rendering in certain Spring Boot configurations.

While convenient for lazy loading, it extends Session lifetimes past service transactions, triggers lazy SQL during serialization, pins entity graphs longer, and makes query counts unpredictable.

For performance-critical APIs, it is usually cleaner and easier to measure when service transactions load needed data, map DTOs, and close the Session before serialization begins.

Never turn off OSIV blindly if the application currently relies on out-of-service lazy loading; fix fetch plans and DTOs first.

## 46. Diagnosing Pool Saturation

| Observation | Likely cause | Next step |
| --- | --- | --- |
| Active near max, Pending rising, low DB CPU | Connections held too long, leak, or tx waiting on app | Inspect usage times and traces |
| Active near max, high DB CPU | DB query/CPU saturation | Check plans, indexes, DB capacity |
| Active near max, high lock waits | Transaction contention | Check blockers, lock order, durations |
| High Pending yet low Active | Connection creation/validation/network failure | Check pool logs and network |
| Connection timeouts while DB has headroom | Pool too small, leak, or slow acquisition | Inspect acquisition/usage metrics |
| Low Active yet slow requests | App/CPU/network/serialization bottleneck | Trace end-to-end |
| High pool churn | Lifetime/idle/network resets | Review pool lifecycle settings |

These are diagnostic heuristics, not automatic verdicts. Correlate pool metrics with DB wait events and request traces.

## 47. Diagnosing Memory Pressure

| Symptom | Possible cause | Direction |
| --- | --- | --- |
| Heap scales linearly with rows processed | L1 context or full result List retained | Chunking, DTOs, `flush`/`clear` |
| Steady heap yet heavy GC pauses | Allocation churn or heap sizing | JFR, allocation profiles |
| Post-GC heap climbs endlessly | Retained references / cache leak | Heap dump, dominator tree |
| Memory jumps after enabling L2 cache | Oversized cache regions | Bounds / expiry / eviction |
| Streaming still uses heavy heap | Driver/provider buffering or retained app refs | Inspect fetch behavior |
| Thread count spikes | Weak queueing / backpressure | Cap concurrency |
| Container OOM despite spare heap | Native/direct/thread memory | RSS, NMT, direct buffers |
| Flush CPU climbs over time | Too many managed entities | Chunk clears, shorter Sessions |

## 48. Illustrative Baseline Configuration

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 30000

  jpa:
    properties:
      hibernate:
        generate_statistics: true
        jdbc:
          batch_size: 50
          fetch_size: 200
        order_inserts: true
        order_updates: true
        default_batch_fetch_size: 32
        query:
          fail_on_pagination_over_collection_fetch: true
~~~

This is an illustrative starting baseline, not a universal production template. Before adopting:

- Total the connection budget across all replicas.
- Compare against DB `max_connections` and reserve.
- Verify Hibernate and JDBC driver versions.
- Run a baseline load test.
- Watch heap/GC/pool/DB metrics.
- Change one setting group at a time.
- Record latency, throughput, and error rates.

Do not leave statistics and verbose SQL logging enabled indefinitely without measuring overhead.

## 49. Workflow for Investigating a Slow Endpoint

Suppose `GET /orders` p99 jumps from 300 ms to 3 seconds under rising concurrency:

1. **Verify latency:** check p50/p95/p99, throughput, errors, and whether workload shifted.
2. **Inspect pool:** active/max/pending/acquisition/usage. Are requests queued on connections?
3. **Inspect database:** query timings, CPU, lock waits, I/O, deadlocks.
4. **Inspect Hibernate:** statement counts, entity loads/fetches, flush counts. Is there N+1?
5. **Inspect JVM:** post-GC heap, allocations, GC pauses, blocked threads.
6. **Inspect query plans:** indexes, joins, sorts, cardinality estimates.
7. **Form hypothesis:** e.g., N+1 is inflating connection usage duration.
8. **Change one variable:** enable batch fetching or switch to DTO projection.
9. **Re-run the same workload:** compare p95/p99, throughput, memory, and DB CPU.
10. **Keep the change if overall metrics improve** and correctness holds.

Never raise Hikari `maximum-pool-size` merely because Pending is high before knowing what the database is actually doing.

## 50. Reproducible Benchmark Report

| Field | What to record |
| --- | --- |
| Commit/build | Application version |
| JVM | Version, heap limits, GC |
| Hibernate | Version and key settings |
| JDBC driver | Vendor/version |
| Database | Version, CPU/RAM, connection limit |
| Pool | Provider, max/min, timeouts |
| Dataset | Row counts, skew, indexes |
| Workload | Read/write mix, query mix |
| Concurrency | Users/workers/transactions |
| Warm-up | Duration and cache priming strategy |
| Measurement | Duration / steady-state window |
| Results | Throughput, p50/p95/p99, errors |
| Resources | Heap, GC, pool, DB |
| Changes | Settings altered |
| Notes | Limits, anomalies, test environment |

Archive reports to compare over time. Never compare two benchmarks with different datasets, cache states, DB resources, or concurrency profiles without stating those differences.

## 51. Choosing Techniques by Symptom

| Issue | Technique to consider |
| --- | --- |
| Heap grows during batch inserts | Chunked `flush`/`clear`, chunked transactions |
| Many read-only entities never updated | DTO projections, read-only entities |
| N+1 | Batch fetching, EntityGraphs, selective fetch joins |
| Many DML round trips | JDBC batching |
| Large exports | Keyset pagination, scroll / JDBC streaming |
| High pool Pending | Cut connection hold time, query/lock tuning, DB capacity |
| Too many concurrent DB sessions | Bound pools/workers, backpressure |
| Optimistic failures | Review conflict rate, retry semantics, data model |
| Deadlocks | Lock order, transaction length, targeted indexes |
| Growing L2 cache memory | Region bounds/expiry, cache only high-value data |
| High query p99 | Execution plans, DB waits, hydration, GC |

## 52. Anti-Patterns to Avoid

**One Session shared across the entire application:**

~~~java
static Session session;
~~~

`Session` is not thread-safe and the persistence context bloats endlessly.

**Flushing without clearing:** `flush()` alone does not release managed entities.

**One transaction for an unbounded batch:** holds locks, connections, and transaction logs too long even if L1 is cleared.

**Enlarging the pool to cure every latency spike:** when the DB is saturated, more connections worsen contention.

**Creating a pool per request or per Session:** causes massive connection churn and resource exhaustion.

**Fetch-joining all collections:** multiplies rows, bloats heap, and breaks pagination.

**Enabling L2 cache on every entity:** caching adds memory and invalidation overhead; not all data enjoys good reuse.

**Calling remote APIs inside transactions:** ties up DB connections and locks while waiting on external networks.

**Sharing Sessions across threads:** corrupts persistence context and transaction semantics.

**Watching average latency alone:** hides tail latency and p99 pain.

## 53. Pre-Production Performance Checklist

- Representative read/write workload and production-like dataset prepared.
- Baseline captured for throughput, p50/p95/p99, and error rates.
- Post-GC heap, allocations, GC pauses, and container RSS monitored.
- Entity load/fetch counts, query counts, flush counts, and prepared statements tracked.
- Pool active/idle/pending, acquisition/usage durations, and timeouts tracked.
- DB CPU, I/O, lock waits, deadlocks, and active sessions monitored.
- Sessions/EntityManagers short-scoped and never shared across threads.
- Batch jobs use `flush`/`clear` and defined transaction chunking policies.
- Large reads avoid unbounded materialization.
- JDBC batch size and fetch size tuned on the real driver.
- N+1 and collection-fetch pagination guarded.
- Summed replica pool caps fit comfortably inside DB connection budget.
- Worker concurrency aligned with pool and DB capacity.
- Transactions never hold connections across remote network calls.
- Optimistic/pessimistic locking aligned with business invariants.
- L2/query/app caches bounded and monitored.
- Load tests cover warm-up, ramp-up, steady state, spikes, and soak phases.
- Hot rows, tenant skew, and concurrent background jobs included in testing.
- Benchmark report documents environment and exact settings.
- Every tuning step compared against an identical workload.

## 54. Summary

Evaluating Hibernate under load requires observing **heap/persistence context, connection pools, transactions, and database concurrency together**.

1. Sessions retain the L1 persistence context, managed entities, collection state, and dirty-checking metadata; long-lived Sessions bloat the heap.
2. `flush()` sends pending changes to the DB but does **not** free managed objects; call `clear()` after `flush()` when processing chunks.
3. Long transactions still retain locks, connections, and transaction log resources even when the persistence context is cleared.
4. DTO projections, keyset pagination, scrolling/fetch sizes, and batch chunking suit large datasets.
5. JDBC batch size differs from JDBC fetch size; `IDENTITY` ID generation can inhibit insert batching.
6. Size connection pools around DB capacity and connection hold time, not raw application thread count.
7. Summed max pool sizes across all replicas must stay within the database connection budget.
8. Correlate pool pending/active counts against SQL durations, lock waits, and connection leaks.
9. `Session` is not thread-safe; give each unit of work its own persistence context.
10. Optimistic/pessimistic locking and isolation levels trade throughput against correctness invariants.
11. Observe Hibernate statistics, Micrometer, JVM profiling, and DB metrics together.
12. Load tests require realistic datasets plus warm-up, ramp, steady, spike, and soak phases.
13. Track p95/p99 latency—never average latency alone.
14. Tune one hypothesis at a time and compare on identical workloads.
15. Never treat throwing heap, pool size, or cache at a problem as a cure-all.

The objective is not polishing an isolated metric. The objective is keeping **latency, throughput, memory, and correctness steady at the concurrency the system must actually serve**.

## References

- [Hibernate ORM 6.6 User Guide — Batch processing](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
- [Hibernate ORM 7.2 User Guide — Batch processing and fetching](https://docs.hibernate.org/orm/7.2/userguide/html_single/)
- [Hibernate ORM 7.2 Javadocs — Statistics](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/stat/Statistics.html)
- [Hibernate ORM 6.6 Javadocs — Session](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Session.html)
- [Hibernate ORM 7.2 Javadocs — Session](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/Session.html)
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby)
- [HikariCP — Pool sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)
- [Spring Boot — Metrics and Actuator](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — JVM metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html)
- [Java Flight Recorder — Oracle documentation](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf)
- [PostgreSQL — Monitoring database activity](https://www.postgresql.org/docs/current/monitoring.html)
