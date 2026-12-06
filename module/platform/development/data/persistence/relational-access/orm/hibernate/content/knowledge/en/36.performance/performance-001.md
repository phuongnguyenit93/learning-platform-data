# Creating Representative Benchmark Datasets and Access Patterns for Real-World Scenarios

## 1. Why Does Benchmarking Hibernate with a Few Dozen Records Often Lead to Wrong Conclusions?

A query on a local database with 20 customers and 50 orders may run in a few milliseconds. However, when the application serves millions of orders, hundreds of tenants, and many concurrent requests, the same query can:

- Switch from an index lookup to a large scan.
- Read thousands of rows before filtering.
- Generate N+1 queries when traversing associations.
- Retain a large Persistence Context and consume heap memory.
- Contend for the connection pool, row locks, or index pages.
- Exhibit sharply higher p95/p99 latency even while the average time remains low.

The reason is that small datasets usually do not reflect the **scale, distribution, correlations, and contention level** of production. Access patterns are also often overly simplified: calling only `findById`, whereas real users search, paginate, load relationships, update records, and export reports.

For example:

```text
Local:
  20 customers
  50 orders
  1 user
  1 query pattern

Production-like test:
  100,000 customers
  2,000,000 orders
  100 tenants
  200 concurrent virtual users
  read + write + pagination + relation loading
```

The numbers above are illustrative only. The dataset and test load must be based on the actual scale, behavior, and service objectives of the system being evaluated.

**This lesson explains how to create representative benchmark data and workloads to meaningfully evaluate Hibernate ORM.** The focus covers data modeling, reproducible seeding, simulating realistic access paths, controlling concurrency, measuring SQL/database/ORM behavior, and interpreting results without confusing benchmarks, load tests, and functional tests.

## 2. Start from the Performance Question, Not from the Seed Script

Before generating data, define the technical decision that the measurement needs to support.

| Question | What Needs to Be Measured |
|---|---|
| Is an index on (tenant_id, created_at) needed? | Query latency, rows scanned, execution plan |
| Should a DTO projection be used instead of an entity graph? | SQL count, bytes/rows read, heap allocation, latency |
| Does JOIN FETCH improve N+1? | Query count, result row multiplication, memory, p95 |
| Should offset or keyset pagination be used? | Latency by page depth, query plan |
| Is batch size 25 or 100 more suitable? | Throughput, round trips, memory, transaction duration |
| Is a connection pool of 20 sufficient? | Connection acquisition wait, active/pending, DB saturation |
| Should import transactions be split into chunks? | Commit time, locks, rollback cost, memory |
| Does a large tenant affect small tenants? | Per-tenant latency, queue wait, fairness |

A good benchmark must indicate **what decision will be made based on the results**. If the question is not yet clear, it is very easy to generate millions of records while measuring a query that does not represent the problem.

## 3. Distinguish Between Types of Measurements

Three types of tests are often grouped together under the term performance test:

| Type | Goal | Characteristics |
|---|---|---|
| Microbenchmark | Compare a small operation | Tightly controlled, few components, avoids measuring unrelated overhead |
| Integration performance test | Measure an application + Hibernate + DB path | Includes mapping, transaction, SQL, driver, and real data |
| Load/stress test | Measure the system under many concurrent users/tasks | Includes arrival rate, concurrency, think time, queueing, and saturation |

For example:

- Comparing two ways of mapping a DTO can be a microbenchmark.
- Measuring `OrderService.searchOrders()` against PostgreSQL with 2 million rows is an integration performance test.
- Simulating 300 users searching and updating Orders for 15 minutes is a load test.

Do not use JMH results on in-memory collections to conclude that a Hibernate/SQL query is faster in production. Conversely, do not use an end-to-end load test to conclude the exact cost of a Java getter.

## 4. Model Realistic Workloads

A workload is the set of operations the system executes with specific proportions, order, and concurrency levels.

Example for an order management application:

```text
45%: Search order list by tenant, status, and time
20%: View order details with customer and order lines
15%: Create a new order
10%: Update status/payment
 5%: Look up a single order by ID
 5%: Daily summary report
```

Proportions must be calculated consistently per request or per transaction. When telemetry is available, use aggregated/anonymized production metrics to determine the real distribution.

Attributes to record:

- Read/write ratio.
- Number of operations per request.
- Number of entities/collections loaded.
- Page size and page depth.
- Cache hit/miss ratio.
- Ratio of small/large tenants.
- Concurrent users and request arrival rate.
- Frequency of rare but heavy operations such as export/import.
- Think time between operations.
- Number of retries, conflicts, and transaction rollbacks.

Do not use “every endpoint is called once” as a workload model. Production has uneven distributions, and hot flows appear far more frequently than other flows.

## 5. Select Representative Hibernate Access Patterns

First, list the paths from use cases to repositories/EntityManager.

| Access Pattern | Example | What to Observe |
|---|---|---|
| Primary-key lookup | find(Order.class, id) | Cache, index lookup, entity hydration |
| Unique-key lookup | Search by order number | Unique index, query plan |
| Search/filter | Tenant + status + date range | Predicate selectivity, composite indexes |
| Pagination | Page 1, page 1000 | OFFSET cost, sort, keyset |
| To-one loading | Order → Customer | Lazy secondary select, join/fetch |
| To-many loading | Order → Lines | N+1, row multiplication, collection size |
| Aggregate/projection | Daily count/sum | DB aggregation vs entity loading |
| Insert | Create Order and Lines | ID strategy, batching, cascade |
| Update | Change status | Dirty checking, optimistic locking |
| Bulk DML | Expire many records | SQL count, persistence-context synchronization |
| Batch import | Import thousands of rows | Flush/clear, batch size, transaction size |
| Export | Read many pages of DTOs | Streaming, memory, connection lifetime |

Choose several use cases that dominate the load and several high-risk use cases. There is no need to simulate every repository method if they do not drive a performance decision.

## 6. Representative Data Is More Than “Enough Rows”

Two datasets with the same one million rows can still produce very different performance.

```text
Dataset A:
  1,000,000 orders
  every customer has exactly 10 orders
  status uniformly distributed
  created_at uniformly distributed

Dataset B:
  1,000,000 orders
  5% of customers create 70% of orders
  80% of orders belong to 2 popular statuses
  60% of data is concentrated in the last 30 days
```

Dataset B usually reflects systems with hot customers, popular statuses, and more concentrated recent data. A query that runs well on a uniform distribution may be slow when a few tenants/customers account for most of the data.

### Dimensions to Model

**Volume:** specify row counts per table, not just the total count:

| Table | Target Row Count (Example) |
|---|---:|
| tenants | 100 |
| customers | 100,000 |
| products | 20,000 |
| orders | 2,000,000 |
| order_lines | 6,000,000 |
| payments | 1,800,000 |

**Cardinality and selectivity:** status has few values; email is nearly unique; tenant_id has cardinality depending on the number of organizations; created_at has many values. A query for a common status can return far more rows than an ID query.

**Skew/hot keys:** some large tenants, customers with many orders, best-selling products, or a few IDs accessed repeatedly. Do not use uniform randomness for every foreign key.

**Correlations:** recent orders may mostly be in NEW/PROCESSING status; large tenants may have a higher PAID ratio; new customers have short histories. If each column is randomized independently, the dataset may produce combinations that do not exist in reality.

**Time distribution:** multi-year data where most queries read the last 30 days; create recent data, old data, peak periods, and low-traffic intervals.

**NULLs and boundary values:** nullable fields, strings near length limits, Unicode/diacritics, large/small amounts, start/end of month dates, empty or very large collections.

## 7. Create Datasets in Multiple Size Tiers

| Tier | Scale | Goal |
|---|---|---|
| Smoke | A few hundred rows | Verify seed, mapping, and query correctness |
| Small | Thousands to tens of thousands | Debug SQL and functionality |
| Medium | Hundreds of thousands | Expose N+1, index, and heap behavior |
| Large | Production-like or larger | Evaluate query plans, throughput, storage |

Every developer does not need to run the large dataset on every unit test. However, conclusions about production performance must be based on a dataset large enough to expose the issue being evaluated.

Projected scale can be used to test 6–12 months of growth, the largest tenant, peak events, backfills, or historical reporting. Clearly state whether a dataset is current-scale or projected-scale.

## 8. Create Reproducible Data

A benchmark must be runnable again with the same data, or you must know exactly how the data was generated.

Record the dataset metadata in the report:

```text
dataset_version = orders-perf-v3
seed = 20261115
tenants = 100
customers = 100000
orders = 2000000
order_lines = 6000000
generator_version = git-sha-or-release
db_engine = PostgreSQL
db_version = ...
```

If run A uses different hot customer keys than run B, queries may choose different plans or hit different caches. When comparing two access approaches, keep the dataset, indexes/schema, DB version/configuration, workload mix, warmup protocol, and concurrency/arrival rate identical. Change only one main factor at a time.

Avoid uncontrolled randomness. Use a fixed PRNG seed or deterministic ID/value generation formulas. If the generator changes, increment the dataset version.

## 9. Production Data: Anonymize Before Use

Do not copy raw personal/sensitive production data onto developer machines or unauthorized benchmark environments.

You can use synthetic data, masking/tokenization, pseudonymization with controlled mapping, or extract only aggregate statistics.

Anonymization must preserve the measurement characteristics needed:

- If every email is replaced with the same string, unique indexes and selectivity are no longer representative.
- If every customer name is short, string storage/index behavior may differ from production.
- If masking gives every tenant the same number of records, tenant skew is lost.

The goal is to preserve **data shape and statistical relationships needed for measurement**, while removing identifying information according to security policies. Do not store secrets, access tokens, passwords, or real payment details in seed files/logs.

## 10. Example Schema for the Order Dataset

A simplified schema:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    display_name VARCHAR(160) NOT NULL,
    email VARCHAR(254) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL,
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
```

In a strictly tenant-isolated system, foreign keys and unique keys should reflect tenant scope if the domain/schema requires it. The simplified schema above is for illustrating relationships only.

## 11. Seeding with SQL: Fast and Capable of Generating Large Datasets

With PostgreSQL, `generate_series` is convenient for creating rows in bulk without instantiating millions of Java entities.

Create customers:

```sql
INSERT INTO customers (
    id, tenant_id, display_name, email, created_at
)
SELECT
    n,
    'tenant-' || LPAD((1 + ((n - 1) % 100))::text, 3, '0'),
    'Customer ' || n,
    'customer-' || n || '@example.test',
    TIMESTAMP '2022-01-01'
        + ((n % 1400) * INTERVAL '1 day')
FROM generate_series(1, 100000) AS n;
```

Create orders:

```sql
INSERT INTO orders (
    id, tenant_id, customer_id, status,
    total_amount, created_at, updated_at
)
SELECT
    n,
    'tenant-' || LPAD((1 + ((n - 1) % 100))::text, 3, '0'),
    1 + ((n * 7919) % 100000),
    CASE
        WHEN n % 100 < 55 THEN 'PAID'
        WHEN n % 100 < 75 THEN 'NEW'
        WHEN n % 100 < 90 THEN 'SHIPPED'
        ELSE 'CANCELLED'
    END,
    ((1000 + ((n * 37) % 500000))::numeric / 100),
    TIMESTAMP '2024-01-01'
        + ((n % 730) * INTERVAL '1 day'),
    TIMESTAMP '2024-01-01'
        + ((n % 730) * INTERVAL '1 day')
        + INTERVAL '1 hour'
FROM generate_series(1, 2000000) AS n;
```

The example generates data deterministically by ID and with a simple status/time distribution. It does not perfectly simulate business correlations or skew; adjust the formulas for the real domain.

### Intentionally Creating Hot Customers

Replace the customer ID with a skewed formula:

```sql
CASE
    WHEN n % 10 < 7
        THEN 1 + ((n * 7919) % 5000)
    ELSE 1 + ((n * 7919) % 100000)
END
```

Roughly 70% of rows go to the first 5,000 customers in the example. This is a simple, reproducible way to create a hot-key group; define hot groups according to business facts if statistics are available.

### Creating Order Lines

```sql
INSERT INTO order_lines (
    id, order_id, product_id, quantity, unit_price
)
SELECT
    (o.id - 1) * 3 + line_no,
    o.id,
    1 + ((o.id * 31 + line_no * 17) % 20000),
    1 + ((o.id + line_no) % 5),
    (1000 + ((o.id * 13 + line_no * 7) % 100000))::numeric / 100
FROM orders o
CROSS JOIN generate_series(1, 3) AS line_no;
```

This snippet creates exactly three lines per Order. If production has a distribution of 1–20 lines/order with some very large orders, generate that distribution instead of fixing it at 3.

After bulk seeding, run `ANALYZE` to update planner statistics:

```sql
ANALYZE customers;
ANALYZE orders;
ANALYZE order_lines;
```

Creating indexes after bulk insert can save seeding cost; however, the final benchmark must have the exact schema/indexes of the target measurement environment.

## 12. Seeding with Java/Hibernate: When Measuring the ORM Write Path Itself

SQL seeding is suitable when you want to generate data quickly. However, if you need to evaluate entity listeners/cascades, ID generation, Hibernate batching, dirty checking, mappings, and converters, seeding through the ORM can be a separate workload.

You do not always need Hibernate to create every performance dataset. Distinguish **data preparation** from **operation being measured**.

Example batch seeder:

```java
@Service
public class CustomerSeedChunk {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void insertRange(long fromId, long toId) {
        for (long id = fromId; id < toId; id++) {
            Customer customer = new Customer(
                id,
                tenantFor(id),
                "Customer " + id,
                "customer-" + id + "@example.test"
            );
            entityManager.persist(customer);

            if ((id - fromId + 1) % 500 == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        entityManager.flush();
        entityManager.clear();
    }

    private String tenantFor(long id) {
        return "tenant-" + (1 + ((id - 1) % 100));
    }
}
```

Coordinator:

```java
@Component
public class DatasetSeeder implements CommandLineRunner {

    private final CustomerSeedChunk chunk;

    public DatasetSeeder(CustomerSeedChunk chunk) {
        this.chunk = chunk;
    }

    @Override
    public void run(String... args) {
        long total = 100_000;
        long chunkSize = 5_000;

        for (long start = 1; start <= total; start += chunkSize) {
            chunk.insertRange(
                start,
                Math.min(total + 1, start + chunkSize)
            );
        }
    }
}
```

This is a skeleton example: the `Customer` constructor must match the actual model; the ID strategy must allow assigning IDs as above; the tenant format must be consistent. `CustomerSeedChunk` is a separate Spring bean so calls through the proxy open a transaction for each chunk.

### Why Flush and Clear?

- `flush()` pushes pending inserts/updates to the DB within the current transaction.
- `clear()` detaches managed entities from the Persistence Context, avoiding holding hundreds of thousands of objects in the heap.
- Chunk transactions limit lock hold times and rollback costs.

`clear()` does not commit. The transaction still ends according to the boundary of the `insertRange` method.

### JDBC Batching

With Hibernate, you can configure:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

Actual batching capability also depends on ID generation, dialect, driver, and SQL shape. For example, `IDENTITY` can restrict insert batching compared to sequence/table strategies. Measure SQL/round trips rather than just looking at configured properties.

## 13. Use a Deterministic Generator Instead of Hardcoding a Few Records

A Java generator can use `SplittableRandom` with a fixed seed:

```java
SplittableRandom random = new SplittableRandom(20261115L);

int statusBucket = random.nextInt(100);
String status =
    statusBucket < 55 ? "PAID" :
    statusBucket < 75 ? "NEW" :
    statusBucket < 90 ? "SHIPPED" :
    "CANCELLED";
```

If the generator runs in parallel or splits into chunks, derive a seed for each chunk from the base seed + chunk ID so execution order does not alter the entire dataset.

Avoid unrealistic generators: every record having the same timestamp; every foreign key uniformly distributed; all orders having the same number of lines; every tenant having the same scale; no NULLs/boundary states; no historical data.

A good generator describes **distribution rules**, not just a sequence of IDs.

## 14. Verify the Dataset After Seeding

Do not start benchmarking immediately after the script finishes. Check that the dataset has the intended shape.

```sql
SELECT COUNT(*) FROM customers;
SELECT COUNT(*) FROM orders;
SELECT COUNT(*) FROM order_lines;

SELECT status, COUNT(*)
FROM orders
GROUP BY status
ORDER BY status;

SELECT tenant_id, COUNT(*)
FROM orders
GROUP BY tenant_id
ORDER BY COUNT(*) DESC;

SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
ORDER BY order_count DESC
LIMIT 20;

SELECT MIN(created_at), MAX(created_at)
FROM orders;
```

These statistics confirm total rows, status ratios, tenant skew, hot customers, and the time range. If the data does not match assumptions, the benchmark may be technically valid yet fail to answer the question being measured.

## 15. Prepare Indexes Matching the Workload

Indexes directly affect the query plan. The benchmark dataset must be created with indexes matching production or the candidate designs being compared.

```sql
CREATE INDEX ix_orders_tenant_status_created
ON orders(tenant_id, status, created_at DESC, id DESC);

CREATE INDEX ix_orders_customer_created
ON orders(customer_id, created_at DESC);

CREATE INDEX ix_order_lines_order
ON order_lines(order_id);
```

Do not add every possible index just to make a benchmark fast. Every index consumes storage, increases INSERT/UPDATE/DELETE cost, and may not even be chosen by the optimizer.

Compare schema/index candidates on the same dataset and workload, recording the specific migrations and DDL.

## 16. Access Pattern: Primary-Key Lookup

```java
@Transactional(readOnly = true)
public OrderView getOrder(long orderId) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class,
        orderId
    );
    return toView(order);
}
```

Measure multiple scenarios:

- Existing/non-existing ID.
- L1 Persistence Context hit.
- L2 cache hit/miss if enabled.
- Warm/cold database buffer cache.
- Small tenant/large tenant.
- Entity with to-one/collection associations.

If the benchmark calls `find()` repeatedly with the same ID on the same EntityManager, subsequent calls may only return the object from the first-level cache without sending SQL. To measure database lookup, use a new Persistence Context for each unit of work or query many IDs following an appropriate distribution. Measuring cache hits should be a separate scenario.

## 17. Access Pattern: Search with Common Predicates

```java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByTenantIdAndStatusAndCreatedAtBetween(
        String tenantId,
        OrderStatus status,
        Instant from,
        Instant to,
        Pageable pageable
    );
}
```

Representative query:

```sql
SELECT *
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
  AND created_at < ?
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

The dataset needs tenants with few rows and tenants with very many rows, common and rare statuses, and short and long date ranges. If you only test a tenant/status with 10 rows, you cannot evaluate the query plan when the predicate returns hundreds of thousands of rows.

## 18. Access Pattern: Pagination and Page Depth

Offset pagination:

```sql
SELECT *
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 0;
```

Deep page:

```sql
SELECT *
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 500000;
```

The DB may have to scan/skip a large number of rows before returning the page.

| Page | Offset if Size Is 50 |
|---:|---:|
| 1 | 0 |
| 10 | 450 |
| 100 | 4,950 |
| 1,000 | 49,950 |
| 10,000 | 499,950 |

Do not measure only the first page and conclude that pagination scales well.

Keyset pagination:

```sql
SELECT *
FROM orders
WHERE tenant_id = :tenantId
  AND (
      created_at < :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND id < :lastId
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Keyset pagination requires a stable cursor and an appropriate index. The dataset must have many rows with identical timestamps to test the ID tie-breaker. Keep tenant, filter, ordering, and page size identical when comparing offset with keyset.

## 19. Access Pattern: Loading Entity Graphs and Measuring N+1

```java
@Entity
public class PurchaseOrder {
    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines;
}
```

```java
List<PurchaseOrder> orders = repository.findRecentOrders(...);

for (PurchaseOrder order : orders) {
    order.getCustomer().getDisplayName();
    order.getLines().size();
}
```

If each Order triggers additional queries for Customer and Lines, the statement count can grow rapidly.

The dataset needs many orders per page, customers shared across multiple orders, varying numbers of lines, and some orders with large collections. If all Orders have only one line and a single customer, N+1 and row multiplication are harder to observe clearly.

Compare separately:

1. Lazy loading as in the original code.
2. JOIN FETCH for to-one.
3. EntityGraph.
4. Batch fetching.
5. DTO projection for screens needing only a few fields.

Do not compare only query count. Join-fetching collections can reduce query count while multiplying row count due to Cartesian multiplication, increasing bytes transferred and heap hydration.

## 20. Access Pattern: DTO Projection Instead of Entity Graph

If a list screen only needs ID, order number, customer name, and total:

```java
public record OrderListRow(
    Long id,
    String orderNumber,
    String customerName,
    BigDecimal totalAmount,
    Instant createdAt
) {}
```

```java
@Query("""
    select new com.example.orders.OrderListRow(
        o.id,
        o.orderNumber,
        c.displayName,
        o.totalAmount,
        o.createdAt
    )
    from PurchaseOrder o
    join o.customer c
    where o.tenantId = :tenantId
      and o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<OrderListRow> searchRows(
    String tenantId,
    OrderStatus status,
    Pageable pageable
);
```

DTO projections typically avoid hydrating the full entity graph and do not require dirty checking for read-only data. However, the query still needs appropriate indexes, pagination, and a join plan.

Measure DB query time, rows/columns returned, entity hydration count, heap allocation/GC, and total service latency. Do not assume projections are always faster; measure on the corresponding dataset and use case.

## 21. Access Pattern: Aggregate in the Database or in Java?

```sql
SELECT status, COUNT(*), SUM(total_amount)
FROM orders
WHERE tenant_id = ?
  AND created_at >= ?
GROUP BY status;
```

Compare this with loading all Orders and computing in Java. With large datasets, aggregating in the DB usually avoids transferring thousands/millions of entities to the JVM.

The dataset must be large enough and have realistic status/tenant/date distributions. Measure both DB CPU and application heap, not just method duration.

## 22. Access Pattern: Inserts and Write Transactions

```java
@Transactional
public long createOrder(CreateOrderCommand command) {
    PurchaseOrder order = new PurchaseOrder(...);

    for (CreateOrderLine line : command.lines()) {
        order.addLine(new OrderLine(...));
    }

    entityManager.persist(order);
    return order.getId();
}
```

Measure ID generation strategy, inserts/transaction, JDBC batch size, cascade behavior, flush/commit duration, index/FK write cost, and contention on hot rows.

Create a workload with varying request sizes: some orders with 1 line, most with 2–5, and some with 50–100 lines. If every order has 3 lines, the benchmark will not reflect tail cases.

## 23. Access Pattern: Updates and Optimistic Locking

A workload may include updating different rows, multiple users updating the same Order, updating status/timestamp, and updating counters or hot inventory rows.

If the entity has `@Version`, introduce intentional conflicts:

```java
@Version
private long version;
```

Measure optimistic locking failures, retry count, transaction duration, lock waits, and request success rate. Do not only run updates on completely disjoint IDs if production frequently has multiple users concurrently updating a few hot resources.

## 24. Access Pattern: Batch Import and Flush/Clear

```java
@Transactional
public void insertChunk(List<ImportRow> rows) {
    int count = 0;

    for (ImportRow row : rows) {
        entityManager.persist(map(row));

        if (++count % 500 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }
}
```

Compare chunk sizes of 100, 500, and 1,000 along with appropriate JDBC batch sizes. Measure rows/second, transaction duration, heap/GC, DB WAL/redo, connection occupancy, lock contention, and failure/rollback cost.

Do not measure only total import time; a giant transaction may appear fast on a small dataset yet cause rollback and recovery problems when data is large.

## 25. Access Pattern: Bulk DML

```java
int updated = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :expired
    where o.tenantId = :tenantId
      and o.status = :new
      and o.createdAt < :cutoff
    """)
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("new", OrderStatus.NEW)
    .setParameter("tenantId", tenantId)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Bulk DML can be efficient because it avoids hydrating each entity, but:

- It bypasses per-entity lifecycle callbacks/cascades.
- The Persistence Context may hold stale state.
- Intentional clear/refresh is needed after DML.
- Tenant predicates must be explicit.
- Envers/entity listeners do not necessarily record per-row changes the way managed updates do.

A benchmark must measure all semantics that need to be preserved, rather than comparing a bulk query that skips validation/auditing against a full managed update and concluding the faster one can always replace the other.

## 26. Simulating Read/Write Ratios

Suppose the workload is:

```text
70% read:
  30% search page
  20% detail with associations
  10% lookup by ID
  10% report aggregate

30% write:
  15% create order
  10% update status
   5% import/update batch
```

Proportions must be calculated consistently per request or per transaction. A search request may issue multiple SQL statements; do not confuse 70% read requests with 70% SQL statements.

Read-heavy workloads can be bounded by cache/DB reads. Write-heavy workloads can be bounded by WAL, indexes, locks, and commits. Mixed workloads create contention between reads and writes. Run each group separately to find limits, then run the mixed workload to observe interactions.

## 27. Concurrency and Arrival Rate

Two ways to describe load:

- **Concurrency:** the number of active virtual users/operations at the same time.
- **Arrival rate:** the number of requests starting per second.

A system can maintain 100 concurrent users while having different arrival rates depending on response time and think time.

Example scenario:

```text
Warm-up:      2 minutes
Load 1:       20 users for 3 minutes
Load 2:       50 users for 5 minutes
Load 3:      100 users for 5 minutes
Load 4:      200 users for 5 minutes
Soak:        100 users for 30 minutes
```

This is an example plan. User counts and durations must be based on target traffic, SLAs, and environment capacity.

Observe saturation when throughput stops increasing despite rising concurrency, p95/p99 increases rapidly, connection wait increases, DB CPU/IO reaches limits, queue backlog grows continuously, or errors/timeouts rise.

## 28. Think Time and User Journey Sequence

A real user does not send 100 requests/second without pausing. They open the list page, wait for results, open Order details, inspect Customer/Lines, update status, and switch pages.

Simulating a user journey with think time produces a more realistic workload.

To test capacity at a defined arrival rate, an open workload model (request start frequency independent of latency) can be used to avoid coordinated omission. A closed workload model simulates a fixed number of users waiting for responses before thinking/submitting again, which fits user journeys.

Neither model is always right. Capacity planning often requires arrival rates; user experience simulation may need closed journeys. State the load model clearly and use a tool that supports histogram/latency correction when appropriate.

## 29. Warm-Up: JVM, Hibernate, and Database Caches

The first run usually differs from subsequent runs because:

- JVM JIT has not yet optimized code.
- Class loading/metadata initialization.
- Hibernate query plan/cache initialization.
- Connection pool is not yet populated.
- Database buffer cache is not warm.
- Filesystem cache and index pages have not been read yet.

Split into phases:

```text
1. Prepare:
   seed dataset, build indexes, ANALYZE

2. Warm-up:
   run workload without recording into primary measurements

3. Measurement:
   run long enough and record metrics

4. Cooldown:
   finish, collect logs and DB state
```

Do not clear caches between every run if production also runs with warm caches. If measuring cold-start/cold-cache, create a separate scenario with a controlled reset procedure.

Distinguish Hibernate first-level cache (Session), second-level cache, query cache, database buffer cache, OS filesystem cache, and application cache/Redis/CDN. The report must clearly state which caches are enabled and which state is being measured.

## 30. Do Not Measure Data Seeding Inside Query Benchmarks

A benchmark searching Orders should not include creating 2 million rows, building indexes, running `ANALYZE`, starting the Spring context, or waiting for Hikari pool startup, unless the question is specifically provisioning/migration performance.

```text
Provision DB
  -> Run migrations
  -> Seed dataset
  -> Verify dataset
  -> Warm-up
  -> Measure access workload
```

If seeding runs inside every measurement loop, the results no longer represent the latency of the access pattern of interest.

## 31. Choose a Database Matching the Target Environment

H2 is useful for many unit/integration tests, but it does not replace the production DB for benchmarking:

- Different query optimizer.
- Different index types and expression indexes.
- Different SQL dialect.
- Different locking/MVCC.
- Different transaction behavior.
- Different JSON, arrays, sequences, and pagination syntax.
- Different JDBC driver and connection behavior.

If production uses PostgreSQL 16, benchmark query plans on the same major version of PostgreSQL and a configuration close to target. If production uses MySQL/Oracle/SQL Server, use the corresponding engine/version.

Testcontainers can help spin up real vendor DBs for automated tests, though container resources must still be adequately provisioned and compared against production with notes.

## 32. Measure Hibernate Statistics

Hibernate provides a Statistics API to observe ORM activity.

Configuration:

```properties
hibernate.generate_statistics=true
```

Retrieving statistics:

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.setStatisticsEnabled(true);

statistics.clear();

// Run a defined workload.

long statements = statistics.getPrepareStatementCount();
long entityLoads = statistics.getEntityLoadCount();
long entityFetches = statistics.getEntityFetchCount();
long collectionFetches = statistics.getCollectionFetchCount();
long flushes = statistics.getFlushCount();
```

Imports:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
```

Other counters that may be useful depending on version: entity insert/update/delete, collection load/recreate/remove/update, query execution count/time, second-level cache hit/miss/put, and optimistic failure count.

Statistics are usually SessionFactory-wide counters and can be affected by multiple threads. When measuring a specific workload, reset when no other workload is running, use an isolated test environment, take before/after snapshots, and exclude seed/warmup from measurements.

Statistics assist ORM diagnostics, but do not replace DB metrics.

## 33. Count SQL Statements and Detect N+1

Example:

```text
Load page of 50 Orders:
  1 query for Orders
  50 queries for Customer
  50 queries for OrderLines
Total ~101 statements
```

This is the N+1 pattern that can occur when each Order loads lazy to-one and collection associations individually.

Using an appropriate fetch plan can reduce statement counts. However, a query joining multiple collections can multiply rows:

```text
50 Orders × average 5 lines × average 2 adjustments
= up to 500 joined row combinations
```

This is just an illustration of the multiplicative effect. Depending on the mapping, fetching two collections simultaneously may also be rejected by Hibernate or create a very large Cartesian product.

Do not only count queries. A single SQL statement can read 1 million rows and be slower than 20 small index-lookup queries. Measure statement count, DB execution time, rows returned/rows scanned, network bytes, entity/collection hydration, and heap/GC.

## 34. Measure Database Query Plans

On PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, total_amount, created_at
FROM orders
WHERE tenant_id = 'tenant-001'
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-01-01'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Observe Seq Scan vs. Index Scan, estimated rows vs. actual rows, Sort/Incremental Sort, Rows Removed by Filter, shared hit/read buffers, and execution time.

`EXPLAIN ANALYZE` **executes the query**. With SELECT, it still generates load and can warm caches; do not run it arbitrarily in production. With DML, the statement is actually executed and has side effects, so a transaction rollback or a dedicated test environment is needed for analysis.

If the optimizer estimates 100 rows while actual is 500,000, the plan may pick an unsuitable join strategy/index. Run `ANALYZE` after seeding and examine statistics/column correlations when needed.

## 35. Use the Dataset to Test Index Candidates

Suppose the query is:

```sql
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
ORDER BY created_at DESC, id DESC
```

Test candidate indexes:

```sql
-- Candidate A
CREATE INDEX ix_orders_tenant
ON orders(tenant_id);

-- Candidate B
CREATE INDEX ix_orders_tenant_status_date
ON orders(tenant_id, status, created_at DESC, id DESC);

-- Candidate C
CREATE INDEX ix_orders_tenant_date
ON orders(tenant_id, created_at DESC, id DESC);
```

Compare query plans, latency across selectivities, index size, insert/update throughput, write amplification, and cache footprint.

Do not pick an index just because it makes one read query fastest; the system also has writes and many other query patterns.

## 36. Measure Connection Pool and Transaction Behavior

With HikariCP, monitor active/idle/pending connections, connection acquisition time, connection usage/hold time, and timeout count.

Example:

```text
HTTP requests: 100 concurrent
Worker jobs:   20 concurrent
Hikari max:    30

If requests/workers hold connections for a long time:
  pending threads increase
  latency increases
```

An endpoint with 900 ms total latency might break down as:

```text
Connection acquisition: 500 ms
SQL execution:           100 ms
Entity hydration:        150 ms
Business logic/response: 150 ms
```

Optimizing SQL will not fix 500 ms spent waiting for a connection. Break down latency by component before choosing a fix.

Long transactions can hold JDBC connections, row/table locks, MVCC snapshots, and a Persistence Context with many managed entities. In write benchmarks, measure begin-to-commit duration, lock waits/deadlocks, hot rows, and rollback duration.

## 37. Metrics to Collect

| Category | Metrics |
|---|---|
| User experience | p50, p90, p95, p99 latency; error rate |
| Throughput | requests/sec, transactions/sec, rows/sec |
| Hibernate | statement count, entity/collection fetches, flushes, cache hits |
| JVM | heap, allocation rate, GC pause, CPU, threads |
| Connection pool | active/idle/pending, acquisition wait, usage time |
| Database | CPU, memory, I/O, buffer hit, query plan, locks, deadlocks |
| Storage/logging | table/index size, WAL/redo, replication lag |
| Multi-tenant | latency/error/backlog per tenant, hot-tenant share |

An average of 40 ms can hide a group of requests taking 2 seconds. For UI/APIs, tail latency affects user experience and timeouts far more than the average value. At minimum, reports should include p50/p95/p99, throughput, and error rate over the same measurement window.

## 38. Do Not Use Query Execution Time as Total Endpoint Latency

A Hibernate request may involve:

```text
HTTP routing/authentication
  -> connection acquisition
  -> SQL execution
  -> result transfer
  -> entity hydration
  -> lazy association loading
  -> business logic
  -> JSON serialization
```

Fast SQL does not guarantee a fast endpoint if there is N+1, an overly large entity graph is hydrated, the serializer triggers lazy loading, GC runs long, threads wait for connections, or lock waits occur.

Measure both service-level latency and lower layers to locate bottlenecks.

## 39. Warm/Cold Cache States Must Be Named Explicitly

| Scenario | L1 | L2 | DB Buffer Cache | Meaning |
|---|---|---|---|---|
| Fresh Session, warm DB | Miss | Depends on config | Warm | Normal query after DB has been active |
| Same Session repeat | Hit | Irrelevant | Not necessarily queried | First-level cache behavior |
| New Session, L2 hit | Miss | Hit | May skip DB read | ORM second-level cache |
| New Session, L2 disabled, cold DB | Miss | Off | Cold/controlled | Cold database read |
| New Session, L2 disabled, warm DB | Miss | Off | Warm | Database cache path |

Do not call all repeated runs cold benchmarks. If the buffer cache is still warm, it is a warm DB.

## 40. Compare Hibernate Paths Fairly

Suppose comparing A: entity + lazy associations; B: JOIN FETCH; C: DTO projection.

Keep constant:

1. Dataset/version/indexes.
2. Tenant/status/date filters.
3. Page size and sort.
4. Cache policy.
5. User concurrency/arrival rate.
6. Warmup and measurement duration.
7. DB/JVM resource limits.

Record separately for each path: `statement_count`, `rows_returned`, `p95_latency`, `heap_delta`. If path B returns 10 times as many joined rows while using fewer statements, looking only at query count will lead to the wrong conclusion.

## 41. Compare Before/After Across Multiple Runs

A single benchmark run can be affected by background DB maintenance, JVM JIT/GC, cache warmup, container CPU throttling, or other workloads.

Run a separate warm-up, execute multiple measurement runs, record distribution and variation appropriately, compare median and tail latency, and keep the environment stable. Do not discard outliers without reason and evidence.

If one run is 5% better while natural variance is 15%, there is not yet solid evidence that the change truly improved performance.

## 42. Measure Seeding and Provisioning Separately If That Is the Goal

Some use cases genuinely need to measure creating a new tenant, schema migration, initial import, index rebuilds, or backfills.

```text
Measure provisioning:
  DB creation
  migrations
  initial seed
  index build
  analyze

Measure runtime access:
  warmup
  read/write workload
  latency/throughput
```

Do not merge the two results into a single application performance number.

## 43. Avoid Coordinated Omission When Generating Load

A load generator that sends the next request only after the previous request finishes can slow down its sending rate when the server slows down. When that happens, it sends fewer requests during the system's worst period and can report overly optimistic latencies.

An open workload model sends requests at a fixed arrival rate, testing the system under incoming pressure independent of response time. A closed workload model simulates a fixed number of users waiting for a response before thinking/submitting again.

Neither model is always right: capacity planning often needs arrival rates; user experience simulation may need closed journeys. State the load model clearly and use tools that support histogram/latency correction where appropriate.

## 44. Measure Hot-Tenant Behavior and Fairness

If all 100 tenants have exactly 1,000 orders, the system can look artificially balanced.

```text
10 large tenants: 60% of total orders
30 medium tenants: 30% of total orders
60 small tenants: 10% of total orders
```

Measure p95 latency by tenant tier, queue wait, DB query time, connection usage, and hot index/row contention. If large tenants increase latency for small tenants, examine fairness, partitioning, workload isolation, or quotas.

## 45. Test Recent and Historical Data

A table might contain:

```text
2022: archived/historical records
2023: moderate activity
2024: moderate activity
2025: high activity
2026: current hot range
```

Screen queries usually read only the last 30 days, while reports may read all 4 years. Include recent operational queries, historical range queries, archive lookups if supported by the application, and data retention/partition pruning.

If you seed only one week of data, you cannot evaluate multi-year historical queries.

## 46. Test Nulls, Missing Associations, and Data Skew

Several cases affect query and ORM behavior:

- Optional to-one associations may be null.
- Collections may be empty or very large.
- Child rows may be soft-deleted.
- Some statuses are rare.
- Timestamps may collide.
- Some values have large lengths.

These cases affect join cardinality, fetch strategy, serialization, index selectivity, and query planner estimates. Do not seed overly clean data and expect production to have the same latency.

## 47. Run Benchmarks on Testcontainers or an Equivalent Database

Testcontainers can spin up the same database vendor for integration tests:

```java
@Testcontainers
class OrderPerformanceIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    // Configure datasource, run migrations, seed and measure.
}
```

This is a skeleton example; it requires Testcontainers dependencies and proper datasource configuration.

Limitations of container benchmarks:

- Container CPU/memory limits may differ from production.
- Storage layer and I/O differ.
- Database config may not yet match production.
- A local container does not simulate network latency/replication.

Testcontainers is good for reproducing DB semantics and catching performance regressions in a controlled manner. Final capacity planning requires an environment close to production.

## 48. Record the Environment for Meaningful Comparisons

Every report should record:

```text
Application:
  git commit / build version
  Java version
  Hibernate version
  Spring version
  JVM flags / heap

Database:
  engine and exact version
  CPU / RAM
  storage class
  connection pool settings
  indexes / schema migration version
  cache settings

Dataset:
  generator version
  seed
  row counts
  cardinality/skew summary

Workload:
  read/write mix
  arrival rate / virtual users
  think time
  warmup / measurement duration
  cache state
```

Missing environment details make a latency number hard to reproduce or compare across days.

## 49. Example Benchmark Report

Suppose measuring three ways to load a page of 50 Orders:

| Metric | Lazy Associations | Join Fetch | DTO Projection |
|---|---:|---:|---:|
| SQL statements/request | 101 | 1 | 1 |
| Result rows from DB | 350 | 250 | 50 |
| p50 (ms) | 42 | 35 | 24 |
| p95 (ms) | 110 | 96 | 61 |
| Heap allocation (KB/request) | 480 | 720 | 120 |

The numbers above are **purely illustrative**, not universal Hibernate benchmark results.

Interpretation:

- Join fetch reduces statements but can increase rows/hydration.
- DTO projection returns the exact rows needed for the list and reduces entity allocation.
- Lazy loading causes many round trips.
- Behavior at other page depths, cache states, and write paths still needs checking.

Do not choose DTOs based solely on an illustrative table; replace it with measurements from your own application.

## 50. Interpreting Results When p95 Is Better but Throughput Is Lower

One option may restrict concurrency more, hold connections longer, reduce throughput while serving fewer requests, or return fast results for some requests while queueing the rest.

Therefore, do not view p95 in isolation. Evaluate achieved throughput, latency distribution, error/timeout rate, resource utilization, queue/backlog growth, and fairness across tenants/operations.

A stable system must sustain both throughput and latency at the target load, not just make a few requests fast.

## 51. Benchmark Datasets Must Have a Lifecycle and Reset Strategy

Write workloads modify data. If the next run uses the same DB, Orders may already have transitioned from NEW to PAID, jobs may have completed, stock decreased, unique keys already exist, and cache state will differ.

Reset approaches:

- Recreate database from migrations + seed.
- Restore snapshot.
- Use a separate schema/database per run.
- Create a dedicated partition/tenant namespace if appropriate.
- Reset state using a controlled idempotent script.

Clearly note whether reset time is outside or inside the measurement window. If resetting is expensive and not the target of measurement, do not include it in request latency.

## 52. Separate Data Seeding from Measured Data Access

A seed runner can warm up the DB cache, occupy the connection pool, generate WAL/redo, contend for I/O, or leave planner statistics stale if not analyzed.

After seeding:

1. Wait for seeding activity to finish.
2. Commit all seed transactions.
3. Create/rebuild indexes if required by the plan.
4. Run analyze/statistics updates.
5. Verify row counts/distributions.
6. Close seed connections.
7. Start warmup/measurement according to protocol.

Do not run the seeder concurrently with the load generator unless specifically measuring ingest + read contention.

## 53. Common Mistakes When Preparing Measurements

| Mistake | Consequence |
|---|---|
| Dataset too small | Optimizer picks a different plan; index/N+1 issues stay hidden |
| Artificially uniform data distribution | Does not simulate hot keys or tenant skew |
| Benchmarking only `findById` | Misses search, associations, pagination, aggregates, and writes |
| Measuring on H2 when production uses PostgreSQL/MySQL | Different dialect, planner, locks, and indexes |
| Reusing the same EntityManager in every loop iteration | L1 cache skips DB queries on subsequent iterations |
| Not seeding historical data | Misses range/partition/index behavior |
| Every entity has the same number of child rows | Does not simulate tail cases |
| Not separating warmup | Mixes cold start with steady state |
| Reporting only average latency | Hides p95/p99 and slow requests |
| Counting only SQL statements | A single query might scan millions of rows |
| Seeding via ORM and counting seed time in endpoint benchmark | Mixes provisioning and runtime access |
| Using unfixed randomness | Dataset differs across runs |
| Measuring only aggregate latency across tenants | Fails to detect hot tenants impacting small tenants |
| Not resetting write state | Subsequent runs do not share initial conditions |
| Ignoring query plans | Unclear whether time is in scan, sort, join, lock, or network |
| CPU-bound load generator | Server looks idle because generator cannot send enough load |
| Not distinguishing closed/open workloads | Coordinated omission makes reports overly optimistic |
| Copying real un-anonymized data | Security and compliance risks |

## 54. Process for Executing a Reproducible Benchmark

```mermaid
flowchart TD
    A["Define performance question"] --> B["List access patterns and workload mix"]
    B --> C["Design data shape: volume, skew, cardinality, time"]
    C --> D["Create seeded/versioned generator"]
    D --> E["Provision DB with matching engine/version + migrations"]
    E --> F["Seed data and indexes"]
    F --> G["Verify row counts and distributions"]
    G --> H["Warm up JVM/Hibernate/DB per protocol"]
    H --> I["Run workload with defined concurrency/arrival rate"]
    I --> J["Collect latency, throughput, ORM, JVM, DB metrics"]
    J --> K["Inspect query plans and identify bottlenecks"]
    K --> L["Change one factor and rerun"]
    L --> M["Save dataset/workload/environment manifest"]
```

This workflow ensures results can be reproduced and explained by another team.

## 55. Practice Exercise 1: Creating a Skewed Dataset

Create a Customers/Orders schema with:

- 100 tenants.
- 100,000 customers.
- 2 million orders.
- 5 statuses.
- Data spanning 2 years.
- 70% of orders concentrated in 5% of customers.
- Some tenants having significantly more data than others.

Requirements:

1. Write a deterministic SQL seed using formulas or a fixed seed.
2. Create candidate indexes.
3. Run `ANALYZE`.
4. Query `GROUP BY tenant_id, status, customer_id`.
5. Compare actual distribution against targets.
6. Record the dataset version and generator seed.

## 56. Practice Exercise 2: Comparing N+1 vs. Fetch/Projection

Create 50 Orders on a page, each Order having a Customer and varying numbers of Lines.

1. Load Orders then lazily access Customer/Lines.
2. Use EntityGraph for to-one.
3. Use appropriate JOIN FETCH.
4. Use DTO projection.
5. Measure statement count, result rows, p95, and heap allocation.
6. Test page sizes 20, 50, and 100.
7. Test an Order with 100 lines.

Explain why the lowest query count does not always mean the lowest total cost.

## 57. Practice Exercise 3: Offset vs. Keyset

Seed at least 1 million Orders with many rows sharing the same `created_at`.

1. Measure pages 1, 100, 1,000, and 10,000 with offset.
2. Measure keyset pagination with cursor `(created_at, id)`.
3. Use identical tenant/status/filter/order.
4. Inspect `EXPLAIN (ANALYZE, BUFFERS)`.
5. Compare index candidates.
6. Verify no duplicate/skipped rows when moving pages by cursor.

## 58. Practice Exercise 4: Read/Write Mixed Load

```text
70% read:
  search, detail, lookup, aggregate

30% write:
  create, update status, import chunks
```

1. Run each group separately to establish a baseline.
2. Run the mixed workload at 20/50/100/200 virtual users.
3. Record p50/p95/p99, throughput, and errors.
4. Monitor Hikari pending/active.
5. Monitor DB CPU, I/O, locks, and WAL.
6. Find the saturation point.
7. Run a 30-minute soak test and observe backlog/GC.

## 59. Practice Exercise 5: Warm/Cold Cache and Hibernate Statistics

1. Enable Hibernate statistics.
2. Run `find` multiple times within the same EntityManager.
3. Run with the same ID in a new EntityManager.
4. Toggle L2 cache on/off.
5. Run warm DB and cold DB under controlled conditions.
6. Measure statement count, entity loads, and cache hits/misses.
7. Distinguish which calls actually issue SQL.

## 60. Practice Exercise 6: Batch Writes and Transaction Size

Seed/import 100,000 rows:

1. Batch size 25/50/100.
2. Chunk transactions of 100/500/1,000/5,000.
3. Periodic flush/clear.
4. Compare IDENTITY and SEQUENCE if mapping permits.
5. Measure rows/sec, transaction duration, heap/GC, and DB log volume.
6. Trigger an error mid-chunk and measure rollback/retry.

Do not measure only total elapsed time; verify recovery capability and connection usage.

## 61. Practice Exercise 7: Tenant Skew and Fairness

Create 10 large tenants accounting for 60% of data, 30 medium tenants for 30%, and 60 small tenants for 10%.

1. Run the mixed workload concurrently across all tiers.
2. Measure latency per tenant.
3. Measure queue wait and connection acquisition.
4. Increase load on one large tenant.
5. Observe whether small tenants are affected.
6. Test per-tenant quotas or queue partitioning.

## 62. Self-Check Questions

1. Why can a small dataset cause the query plan to differ from production?
2. How do cardinality and selectivity affect the optimizer?
3. Why is skewed/hot-key data important?
4. Why should correlations between `status` and `created_at` be simulated?
5. Why does a deterministic seed help compare two access approaches fairly?
6. Why must anonymization preserve data distribution?
7. When is seeding with SQL faster than seeding with Hibernate?
8. When is it necessary to seed through the ORM?
9. Why is `flush()` different from `commit()`?
10. Why is `clear()` needed when seeding hundreds of thousands of entities?
11. What dataset characteristics are needed to expose N+1?
12. Why can `JOIN FETCH` on a collection increase returned row count?
13. Why is offset pagination usually slow at deep pages?
14. What makes a keyset pagination cursor stable?
15. Why can aggregating in the DB reduce hydration cost?
16. Why is bulk DML not equivalent to managed entity updates?
17. Why should warm-up be separated from measurement?
18. How does first-level cache differ from second-level cache?
19. Why is H2 insufficient to conclude PostgreSQL performance?
20. What information do p95/p99 add over average latency?
21. How does connection acquisition wait differ from SQL execution time?
22. Why should a workload mix be measured instead of each endpoint in isolation?
23. How do a closed workload model and an open workload model differ?
24. How can coordinated omission distort a latency report?
25. Why must write state be reset between runs?
26. Why benchmark a hot tenant and small tenants at the same time?
27. Does `EXPLAIN ANALYZE` execute the query?
28. Why is counting SQL statements alone insufficient?
29. When should provisioning/migration be measured separately?
30. What information should a dataset manifest store?

**Hints:** (1) index/scan/selectivity differ; (2) row estimates and plan choice; (3) reflects uneven traffic; (4) avoids unrealistic data; (5) keeps identical inputs; (6) preserves shape while protecting PII; (7) fast bulk rows; (8) need to measure ORM lifecycle/batching; (9) flush pushes SQL, commit ends transaction; (10) shrinks Persistence Context; (11) multiple parents and associations; (12) join multiplies rows; (13) DB skips many rows; (14) includes unique tie-breaker; (15) avoids loading entities; (16) bypasses lifecycle/dirty checking; (17) excludes JIT/cache initialization; (18) Session scope vs. cross-session cache; (19) different engine semantics; (20) tail latency; (21) waiting for connection vs. executing SQL; (22) contention and ratios; (23) fixed users vs. fixed arrival rate; (24) does not send enough requests when server is slow; (25) identical initial conditions; (26) exposes fairness issues; (27) yes; (28) a query may scan millions of rows; (29) when provisioning is the target; (30) version/seed/row counts/DB/workload/cache/environment.

## 63. Key Principles to Remember

1. **Start from the performance question and access patterns**, then design the dataset.
2. **Representative data includes volume, cardinality, skew, correlations, time distribution, NULLs, and relationship sizes**, not just total row count.
3. **Use a deterministic seed and dataset version** for reproducibility and fair comparison.
4. **Preserve distributions and relationships when anonymizing**; do not use real sensitive data outside permitted scope.
5. **Separate data preparation from the operation being measured.** Seeding/migration/index builds belong in the measurement only when they are the target.
6. **Simulate real access paths:** ID lookup, search, pagination, to-one/to-many, aggregates, inserts, updates, bulk DML, and batch jobs.
7. **Create skew/hot keys and varying tenant sizes** to expose contention and fairness problems.
8. **Measure multiple page depths, cache states, and collection sizes**, not just the first-page happy path.
9. **Keep DB engine/version close to production**; H2 does not replace PostgreSQL/MySQL/Oracle benchmarks.
10. **Combine Hibernate statistics with JVM, connection pool, and DB metrics**; statement count alone is insufficient.
11. **Record p50/p95/p99, throughput, and error rate** together with concurrency/arrival rate.
12. **Separate warm-up from measurement and describe the cache state.**
13. **Inspect query plans, actual rows, and buffers** to understand what SQL is doing.
14. **Reset data and write state between runs** to maintain identical initial conditions.
15. **Save the environment, dataset manifest, and workload profile** so other teams can reproduce results.

A Hibernate measurement is only meaningful when it simulates both the **data shape** and **how the application actually uses the data**. A large dataset with the wrong distribution can still mislead; a workload with many users calling a single simple query also fails to reflect the system. Build a reproducible dataset, select dominant access patterns, keep measurement conditions stable, and observe ORM, JVM, connection pool, and database simultaneously. Only then can the results soundly guide fetch strategies, indexes, batching, pagination, or transaction design.

### Official References

- [Hibernate ORM User Guide — Batch processing](https://docs.hibernate.org/orm/current/userguide/html_single/#batch)
- [Hibernate ORM User Guide — Fetching](https://docs.hibernate.org/orm/current/userguide/html_single/#fetching)
- [Hibernate ORM Javadocs — Statistics](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/stat/Statistics.html)
- [Hibernate ORM Javadocs — SessionFactory](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/SessionFactory.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [PostgreSQL Documentation — EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
- [PostgreSQL Documentation — ANALYZE](https://www.postgresql.org/docs/current/sql-analyze.html)
- [PostgreSQL Documentation — INSERT](https://www.postgresql.org/docs/current/sql-insert.html)
- [Spring Boot Reference — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [OpenJDK JMH](https://github.com/openjdk/jmh)
