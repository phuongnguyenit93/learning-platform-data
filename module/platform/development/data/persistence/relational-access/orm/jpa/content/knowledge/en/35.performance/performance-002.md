# Distinguishing SQL Bottlenecks, Fetch-Plan Bottlenecks, and Entity-Management Overhead

A JPA application can be slow even when every line of Java looks very simple:

```java
List<Order> orders = em.createQuery(
    "SELECT o FROM Order o WHERE o.status = :status",
    Order.class
).setParameter("status", OrderStatus.PAID)
 .getResultList();
```

A query like the one above can be slow for **fundamentally different** reasons:

- **SQL/database bottleneck:** A single SQL query takes a long time due to missing indexes, expensive filtering/sorting, poor joins, reading too many rows, lock waits, I/O, or an overloaded server.
- **Fetch-plan bottleneck:** JPA emits too many SQL queries due to lazy relationships (N+1), or a `JOIN FETCH` pulls back a huge number of duplicated rows. The issue lies in **when and how** related data is loaded.
- **Entity-management overhead:** The SQL itself is already quite fast, yet the application remains slow because it instantiates tens of thousands of objects, registers them in the persistence context, manages identity, dirty checking, snapshots, collection wrappers, proxies, flushing, garbage collection, and result mapping.

Beyond these three groups, a request can also be affected by **connection pool, serialization, network, transaction contention, caches, and application code**. Do not label every slow request "slow SQL" or try to cure every slow screen by adding `JOIN FETCH`.

This lesson, **"Distinguishing SQL Bottlenecks, Fetch-Plan Bottlenecks, and Entity-Management Overhead"**, belongs to the **Performance** chapter in the **Data Persistence Relational Access ORM JPA** topic. It builds a diagnostic method grounded in **measured evidence**: pinpointing where time disappears, reading actual SQL and execution plans, spotting N+1/over-fetch, choosing between entities and DTO projections, bounding persistence context size, and verifying optimizations under realistic workloads.

The examples use Java 17+, Jakarta Persistence (`jakarta.persistence`), and relational SQL. Features such as Hibernate `Statistics`, `@BatchSize`, `@Fetch(SUBSELECT)`, JDBC batching, read-only queries, or `StatelessSession` are **provider-specific** and will be noted explicitly. `EXPLAIN` syntax differs across databases: you must use the syntax of the PostgreSQL/MySQL/SQL Server/Oracle engine you deploy on, and never treat one dialect's example as portable SQL.

**Core principle: measure first, classify the root cause, change one group of factors at a time, and re-measure under the same conditions.**

---

## 1. Cost Model of a JPA Request

Total duration can be approximated as:

```text
T_request
  ≈ T_connection_wait
  + T_sql_roundtrips
  + T_database_execution_and_lock_waits
  + T_result_transfer
  + T_jdbc_result_processing
  + T_entity_hydration_and_persistence_context
  + T_business_mapping
  + T_serialization
  + T_other
```

These components can overlap (for example, network transfer and streaming/JDBC processing), so this is **not an exact measurement identity**. The purpose is to know which part you intend to optimize.

For example, three requests all take around 800 ms, yet have different causes:

| Request | SQL count | SQL execution | Rows from DB | JVM work after DB | Suggested diagnosis |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 1 | 680 ms | 40 | 30 ms | One slow SQL/database plan |
| B | 101 | ~480 ms cumulative | 300 | 40 ms | N+1 / fetch plan |
| C | 1 | 35 ms | 100,000 | 570 ms | Hydration, managed entities, serialization/heap |

These numbers are **illustrative only**, not benchmarks or default performance targets.

If you try to fix A with `JOIN FETCH`, the SQL may still be slow. If you try to fix B by adding an index while keeping 101 roundtrips, latency remains high. If you try to fix C with `@BatchSize` when the screen only needs three fields, you still instantiate many unnecessary managed entities.

## 2. Three Cause Categories to Keep Separate

| Category | Common Signals | What to Measure | Usually Appropriate Fix Direction |
| --- | --- | --- | --- |
| SQL/database | Few SQLs yet each is slow; lock waits, sort/spill, large table scan | Query latency, actual plan, buffer/I/O, indexes, row estimates | SQL shape, predicates, indexes, schema, transaction/locks |
| Fetch plan | Many similar SQLs repeating with parent count; or JOIN returns many repeated rows | Statement count, SQL patterns, row count, accessed associations | Selective fetch join, EntityGraph, DTO, batch fetching, split queries |
| Entity management | Fast SQL yet high heap/CPU/GC; slow flush; session holds many objects | Allocation, heap histogram, persistence-context size, flush time | DTO/scalar, paging/chunking, read-only settings, safe flush/clear |
| Outside all three | Connection waits, network, JSON, thread pool | Pool wait, tracing spans, serialization profiles | Pool/load/concurrency/application design |

**A single screen can suffer from multiple bottlenecks simultaneously.** For instance, N+1 produces hundreds of SQL queries; each SQL lacks an index; then the serializer walks a huge graph causing memory pressure. Prioritize by measured contribution.

## 3. Distinguishing Latency, Throughput, and Resources

Different metrics answer different questions:

- **Latency:** how long does a single request take? P50, P95, P99 reflect user experience and tail latency.
- **Throughput:** how many requests/jobs are processed per second at a given load?
- **SQL count:** how many database roundtrips does each use case create?
- **DB execution time:** how long does SQL spend in the database, including waits?
- **Rows read/returned:** how many rows does the DB scan, and how many does it return?
- **Bytes transferred:** how large is the result set?
- **CPU/allocations:** how many objects must Java create/process?
- **Heap/GC:** how much memory do the persistence context and DTO/JSON graph retain?
- **Connection wait:** how long must it wait to acquire a JDBC connection?
- **Lock wait:** is SQL waiting on row/table locks or actually executing?
- **Error/retry rate:** are deadlocks, optimistic conflicts, or timeouts causing repeated work?

A low SQL count does **not** by itself prove speed; a high SQL count does **not** by itself prove you should JOIN every relationship. Actual timings and data sizes determine priorities.

### P95 Differs from the Average

If 95% of requests run in 50 ms and 5% stall for 3 seconds due to lock contention, the average can mask the issue users experience. When evaluating a JPA change, measure P95/P99 under realistic concurrent load, not just a single local run.

---

## 4. Example Data Model

Suppose a sales system:

```text
Customer (1) ───── (N) PurchaseOrder
                         │
                         ├── (N) OrderLine ── (1) Product
                         │
                         └── (1) ShippingAddress
```

An Order has a customer and many lines; each line points to a Product. The "List 20 recent orders" screen only displays:

- Order code/ID.
- Creation timestamp.
- Customer name.
- Total amount.
- Status.

The "Order detail" screen needs:

- The information above.
- List of lines and product names.
- Shipping address.

The two screens have **different fetch plans**. If you use a single default mapping of "always load Customer + Lines + Product + Address", the list screen may over-fetch. If you leave everything lazy without controlling access, the detail screen may suffer N+1.

### Reference Entity Mapping

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    private Instant createdAt;

    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Instant getCreatedAt() { return createdAt; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

```java
@Entity
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Product product;

    private int quantity;
    private BigDecimal unitPrice;

    protected OrderLine() {}

    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}
```

The example omits constructors and unrelated auxiliary fields. Its goal is to illustrate fetch behavior, not a complete domain model with all invariants.

## 5. Start from a Concrete Use Case

Do not optimize an entity class "globally" before knowing which screen is slow.

A use-case description:

```text
API: GET /orders?status=PAID&page=0&size=20

Returns:
- 20 OrderSummary DTOs
- id, createdAt, status, customerName, totalAmount

Not needed:
- OrderLines
- Product details
- ShippingAddress
- Payment events

Realistic load:
- 200 requests/second during peak hours
- Dataset of 2 million Orders
- 500,000 Customers

Observed metrics:
- High P95 latency
- Is DB CPU normal or high?
- SQL count per request?
- Heap allocation per request?
```

These numbers are only an illustrative scenario. However, **data return requirements** are the basis for deciding whether an entity graph or DTO is needed.

If an endpoint only needs five values, any extra data loaded is a cost that must be justified.

## 6. Establish a Baseline Before Changing Code

For an API or batch job, record:

1. Input parameters and page size.
2. Dataset size and distribution of related data.
3. Number of concurrent requests.
4. DB engine/version, indexes, and statistics state.
5. Warm-up/JIT and cache state.
6. JDBC connection pool size/wait.
7. Total SQL statements and per-pattern counts.
8. DB execution time, row counts, and lock waits.
9. JVM CPU/allocations/GC.
10. P50/P95/P99 end-to-end latency.
11. Transaction scope and flush mode.
12. JPA provider version, database driver, and cache configuration.

It is not necessary to enable every metric at high logging verbosity in production. You can use tracing/sampling, profiling in staging, and DB reports to avoid overhead or parameter exposure.

A baseline is a prerequisite to know after a change **what genuinely improved and what degraded**.

---

## 7. Category 1 Bottleneck: A Truly Slow SQL Query

Example JPQL:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :status " +
    "ORDER BY o.createdAt DESC",
    PurchaseOrder.class
).setParameter("status", OrderStatus.PAID)
 .setMaxResults(20)
 .getResultList();
```

The SQL generated by the provider might look roughly like:

```sql
SELECT
    o.id,
    o.status,
    o.created_at,
    o.total_amount,
    o.customer_id
FROM purchase_orders o
WHERE o.status = ?
ORDER BY o.created_at DESC
FETCH FIRST 20 ROWS ONLY;
```

This is illustrative SQL only: paging syntax and columns may differ by dialect/provider, mappings, and inheritance.

If the table has millions of records and lacks an appropriate index, the DB may scan/filter/sort a massive amount of data just to return 20 rows.

### Low SQL Count Yet High Latency

```text
1 SQL / request
DB elapsed: 600 ms
Result: 20 rows
JVM mapping: 5 ms
```

This is usually a **SQL-plan/index/I/O/lock** problem, not N+1 or the overhead of managing 20 entities.

## 8. Read the Real SQL, Not Just JPQL

JPQL is a language over the entity model, whereas the database executes **translated SQL**.

Collect:

- Actual SQL text.
- Bind parameters (only when safe; avoid logging PII/secrets).
- Execution duration.
- Rows returned/fetched.
- Transaction context.
- Indexes actually used.
- Database plan.
- Lock wait duration.
- `JOIN`/`ORDER BY`/`LIMIT`/`OFFSET` structure.

The same JPQL can produce different SQL when:

- Fetch mappings change.
- Inheritance strategies exist.
- Tenant/soft-delete filters exist.
- Pageable sorting is applied.
- Database dialect changes.
- `EntityGraph` is used.
- Eager associations are added.
- Second-level cache or batching is enabled.

**Do not optimize JPQL simply based on how concise the query string looks.** Inspect the SQL that actually runs.

## 9. Analyzing Execution Plans with EXPLAIN

Example on PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    id, status, created_at, total_amount, customer_id
FROM purchase_orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
```

When reading the plan, inspect:

- Scan type: sequential scan, index scan, bitmap scan...
- Estimated rows vs. actual rows.
- Total elapsed time of the execution plan.
- Buffers hit/read (read from cache vs. storage).
- Sort operations, memory/disk spill.
- Join algorithms: nested loop, hash join, merge join.
- Filters and rows removed.
- Loops — is an operation repeated many times?
- Time spent in child nodes.
- Discrepancies between DB estimated statistics and reality.

**`EXPLAIN ANALYZE` actually executes the SQL** on PostgreSQL. Do not run it carelessly with dangerous `UPDATE`/`DELETE` statements in production. For write statements, use a test environment or safe transaction/conditions and understand side effects. MySQL, Oracle, and SQL Server have their own plan syntax and tools.

### Example Query-Driven Index

```sql
CREATE INDEX idx_orders_status_created
ON purchase_orders (status, created_at DESC);
```

This index can be helpful for `WHERE status=? ORDER BY created_at DESC LIMIT 20`, yet there is **no guarantee** the DB will always choose it or that the query will always be fast. It depends on selectivity, cardinality, index-only coverage, statistics, data distribution, write cost, and the planner.

Do not reflexively create an index for every `WHERE` column; indexes slow down writes and consume storage.

## 10. A Slow SQL Due to Lock Wait Does Not Necessarily Lack an Index

Suppose `UPDATE inventory_items` takes 2 seconds. The DB may have located the right row by primary key in under 1 ms, yet had to wait for another transaction holding a lock.

Signs:

- High execution elapsed time, low actual row count.
- Lock wait in DB monitor.
- Slow requests appear in bursts.
- Connection pool stays occupied for a long time.
- Long transactions caused by application logic.
- Increasing deadlock/timeout/retry rates.

The remediation differs from adding an index:

- Shorten transactions.
- Do not make external HTTP/email calls inside a transaction holding locks.
- Design consistent lock ordering.
- Use optimistic locking when appropriate.
- Inspect isolation level and blocking queries.
- Optimize use cases contending on the same row.
- Do not increase connection pool size indefinitely to "fix" lock contention.

A trace distinguishing **DB CPU time** from **time waiting for locks** saves a lot of misdirected optimization.

## 11. OFFSET Pagination Can Be a SQL Bottleneck

For example:

```sql
SELECT *
FROM purchase_orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 200000;
```

At deep pages, the database may have to scan/skip a vast number of rows before returning 20 rows, even with a suitable index.

For UIs requiring traversal in a stable order, consider **keyset/seek pagination**:

```sql
SELECT id, created_at, status, total_amount
FROM purchase_orders
WHERE status = 'PAID'
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND id < :last_id
       )
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

You need matching indexes, paging logic, and tokens matching the sorting/filter context. Keyset suits next/previous navigation, but does not replace all requirements to "jump directly to page 8,000".

**Do not blame slow deep pages on JPA entity overhead when the SQL plan is skipping hundreds of thousands of rows.**

## 12. Batching Writes Is Not a Cure for a Slow SELECT

A batch saving 10,000 Orders emitting 10,000 separate `INSERT`s can be optimized with JDBC batching when the provider, ID generation, and mapping support it. However, this is **not directly related** to a `SELECT` list endpoint scanning a table due to a missing index.

Identify the operation:

- Read query slow → SQL shape/index/fetch/projection.
- Write throughput slow → batch size, flush/clear chunks, transactions, ID strategy.
- Transaction update slow → locks/version checks.
- Heap pressure → entity lifetime/object creation.

Do not mix solutions just because they all share the "JPA performance" label.

---

## 13. Category 2 Bottleneck: Data Fetch Plan

A **fetch plan** is how the ORM decides which associations/attributes are loaded in the same SQL, in secondary SQL, or when code accesses a lazy property.

Concepts:

- `FetchType.LAZY`: a hint/request to defer loading an association per mapping/provider; lazy support for certain mappings depends on enhancement/provider.
- `FetchType.EAGER`: the association must be loaded eagerly per semantics; does not promise a single SQL statement.
- `JOIN FETCH`: instructs the query to fetch the association alongside the query for a specific use case.
- `EntityGraph`: declares a fetch graph / load graph for an operation.
- Batch fetching: the provider groups multiple lazy loads into SQL statements using sets of IDs.
- Subselect fetching: the provider retrieves multiple collections based on the set of parent IDs via its own mechanism.
- DTO projection: returns the exact values needed instead of a managed entity graph.

A model with valid mappings can still have a terrible fetch plan for a given endpoint.

## 14. What Is N+1?

Suppose a query loads 20 Orders:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "ORDER BY o.createdAt DESC",
    PurchaseOrder.class
).setMaxResults(20)
 .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
```

With `customer` lazy, if 20 Orders reference 20 Customers not yet in cache, the provider may run:

```text
SQL 1: SELECT 20 purchase_orders
SQL 2: SELECT Customer for Order #1
SQL 3: SELECT Customer for Order #2
...
SQL 21: SELECT Customer for Order #20
```

Total is roughly **1 + N** SQL statements. If the 20 Orders share 3 Customers and the persistence context/cache reuses entities by ID, there may be fewer than 20 additional SQLs. N+1 is **a pattern dependent on the number of distinct accessed entities/associations**, not a rigid count for every dataset.

### Why Is N+1 Slow Even When Each SQL Is Fast?

Suppose each `SELECT Customer` takes only 2 ms on the DB, yet each roundtrip also includes network, JDBC processing, and queue waits. Twenty repetitions accumulate latency. When P95 network latency is high or the DB pool is busy, the problem becomes much worse.

**N+1 is a fetch-plan/roundtrip issue, not necessarily a single SQL query with a slow execution plan.**

## 15. EAGER Does Not Guarantee Eliminating N+1

JPA defaults `@ManyToOne` and `@OneToOne` to `EAGER` when unspecified. However, `EAGER` means the association must be loaded, **not that the provider is forced to use a JOIN in the same SQL**.

A root entity JPQL query:

```java
SELECT o FROM PurchaseOrder o
```

can be executed by the provider via one SQL loading Orders followed by secondary SQLs loading eager Customers if the query's fetch plan does not specify the corresponding join.

Therefore:

- Changing `LAZY` to `EAGER` is **not a reliable fix for N+1**.
- `EAGER` on mappings can over-fetch across many use cases.
- `EAGER` is harder to "turn off" where only scalar fields are needed.
- Consider defaulting appropriate relationships to `LAZY` and choosing the fetch plan at the query level.
- Inspect the generated SQL on the provider in use.

In particular, default `EAGER` on to-one relationships is a subtle source of extra SQL easily missed when calling repository `findAll`.

## 16. Solution: JOIN FETCH for To-One When Actually Needed

If the list endpoint needs the Customer name:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "JOIN FETCH o.customer " +
    "WHERE o.status = :status " +
    "ORDER BY o.createdAt DESC",
    PurchaseOrder.class
).setParameter("status", OrderStatus.PAID)
 .setMaxResults(20)
 .getResultList();
```

Because `customer` is to-one, joining usually does not multiply each Order into many rows like a collection fetch does. It can eliminate N+1 if data and join semantics match.

However, note:

- `JOIN` is an inner join; if the association is optional, you may need `LEFT JOIN FETCH`.
- Join only data the endpoint genuinely uses.
- SQL may still read many unneeded Customer columns.
- If `Customer` has other eager relations, secondary SQL may still fire.
- Pagination needs inspection of the actual SQL, though to-one fetches are usually easier to paginate than to-many fetches.
- FK/join column indexes and a suitable DB plan are still needed.

### Use LEFT JOIN FETCH for Optional Associations

```java
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.optionalPromotion
WHERE o.id = :id
```

This avoids dropping root rows just because an optional association is absent. Choose inner/outer join according to domain semantics, not solely to reduce SQL count.

## 17. DTO Projection Can Be Better Than JOIN FETCH

If the list only needs five fields:

```java
public record OrderSummary(
    Long id,
    Instant createdAt,
    OrderStatus status,
    String customerName,
    BigDecimal totalAmount
) {}
```

JPQL constructor expression:

```java
List<OrderSummary> rows = em.createQuery(
    "SELECT new com.example.api.OrderSummary(" +
    "  o.id, o.createdAt, o.status, " +
    "  c.displayName, o.totalAmount" +
    ") " +
    "FROM PurchaseOrder o " +
    "JOIN o.customer c " +
    "WHERE o.status = :status " +
    "ORDER BY o.createdAt DESC",
    OrderSummary.class
).setParameter("status", OrderStatus.PAID)
 .setMaxResults(20)
 .getResultList();
```

Potential benefits:

- Selects only columns needed for display.
- Avoids instantiating managed `PurchaseOrder` and `Customer` entities for every row.
- Prevents lazy navigation inside the JSON mapper.
- Reduces memory and dirty-checking overhead.
- Clear API contract.
- The join is a query join fetching scalar values, not a `JOIN FETCH` returning an entity graph.

However:

- DTOs do not automatically have dirty checking or persistence lifecycle.
- The JPQL constructor must point to the exact package/class and parameter types.
- Computed values may need DB aggregation/projection.
- If you need to mutate the entity later, use an appropriate managed entity/query.
- DTO projection will not rescue SQL with a bad plan/index; measure both DB and JVM.

**Data meant purely for reading and display is usually a strong candidate for projection**, though the decision must rest on access patterns and benchmarks.

## 18. Why Not SELECT the Whole Entity and Map It to a DTO?

A common pattern:

```java
List<PurchaseOrder> orders = repository.findAll(...);

return orders.stream()
    .map(this::toSummary)
    .toList();
```

If `toSummary` calls `order.getCustomer().getDisplayName()`:

1. The original query loads entities.
2. The mapper may trigger Customer N+1.
3. The provider must hydrate and manage those entities.
4. DTOs are instantiated alongside them.
5. Entity graphs remain in the persistence context until close/clear.
6. Unnecessary `EAGER` mappings may be pulled in.

It is not always wrong; if subsequent business logic needs managed entities, this direction can make sense. However, if the endpoint only needs a read-only summary, direct projection is usually worth trying.

**Count the objects created**, not just the final DTOs returned.

---

## 19. One-to-Many JOIN FETCH Easily Multiplies Rows

Suppose there are 100 Orders, each with an average of 10 Lines.

```java
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.status = :status
```

A single SQL `JOIN` can return roughly **1,000 rows**, while the Java result contains only 100 unique Order objects. If each Order has 50 Lines, it can return around 5,000 rows.

This is **row multiplication** caused by a one-to-many relationship.

Downsides:

- The DB must join and transfer more rows.
- Order columns repeat on every Line.
- JDBC must read more data.
- The ORM must deduplicate root entity identities and assemble collections.
- Heap allocations increase.
- If multiple collections are joined simultaneously, row counts can cross-multiply.

One query with fewer roundtrips is not necessarily faster if the result set balloons 100-fold.

## 20. Cartesian Explosion When Fetching Two Collections

Suppose each Order has:

- 10 OrderLines.
- 8 AuditEvents.

If you fetch two to-many collections in the same query:

```java
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.auditEvents
WHERE o.id = :id
```

The SQL join can generate **10 × 8 = 80 rows for a single Order**, even though the needed data is only 10 Lines and 8 Events.

Across 100 Orders, row multiplication can become massive. Hibernate may reject fetching multiple bag collections simultaneously with `MultipleBagFetchException` for certain mappings; some mappings still run yet suffer row explosion.

Usually appropriate solutions:

- Do not fetch two to-many collections in one SQL statement.
- Fetch roots/IDs first.
- Batch-load collections on demand.
- Use two queries within the same persistence context when a managed graph is needed.
- Use DTO projections and group aggregation in the service when sizes are bounded.
- Separate summary/detail endpoints.
- Consider pagination and graph bounds.

Do not cure N+1 with a single `JOIN FETCH` over every collection if the result is a Cartesian explosion.

## 21. Pagination + Collection Fetch Join Requires Special Care

For example:

```java
List<PurchaseOrder> page = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "LEFT JOIN FETCH o.lines " +
    "ORDER BY o.createdAt DESC",
    PurchaseOrder.class
).setFirstResult(0)
 .setMaxResults(20)
 .getResultList();
```

Because one Order has multiple lines, limiting to 20 SQL rows does not equate to 20 Orders.

Some providers (such as Hibernate under certain settings) may **paginate in memory**, log a warning, or throw an exception when encountering collection fetch + pagination. This is dangerous because the query may read a huge number of rows before slicing down to 20 root entities.

### Usually Safer Approach: Page IDs First, Then Load Details

Step 1:

```java
List<Long> ids = em.createQuery(
    "SELECT o.id FROM PurchaseOrder o " +
    "WHERE o.status = :status " +
    "ORDER BY o.createdAt DESC, o.id DESC",
    Long.class
).setParameter("status", OrderStatus.PAID)
 .setMaxResults(20)
 .getResultList();
```

Step 2:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT DISTINCT o FROM PurchaseOrder o " +
    "LEFT JOIN FETCH o.lines " +
    "WHERE o.id IN :ids",
    PurchaseOrder.class
).setParameter("ids", ids)
 .getResultList();
```

Things to understand:

- If `ids` is empty, do not execute step 2 (avoids invalid SQL `IN ()`).
- `IN` **does not guarantee preserving the same order** as the page IDs; you must reorder results by ID in Java or appropriate SQL.
- An Order with very many Lines can still produce a large result set.
- If page IDs change concurrently between the two queries, consistency depends on transaction isolation.
- `IN`/bind-parameter list size has database-dependent limits.
- The page count query is a separate query and must be profiled on its own.

This is a **two-phase pattern**, not the only solution. For summary lists, it is usually better to use a DTO projection from the start rather than fetching all Lines.

## 22. EntityGraph: Declaring a Fetch Plan per Use Case

JPA provides entity graphs:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

Map<String, Object> hints = Map.of(
    "jakarta.persistence.fetchgraph",
    graph
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    hints
);
```

For a screen that needs `Customer` without `Lines`, a graph can express fetch intent more cleanly than putting `EAGER` on the mapping.

Distinguish carefully:

- `jakarta.persistence.fetchgraph`: specified attributes are treated as eager; remaining attributes have lazy semantics under fetch graph rules, though the provider may load additional data.
- `jakarta.persistence.loadgraph`: attributes in the graph are fetched eagerly; other attributes follow the mapping's default fetch semantics.
- A graph specifies **what to fetch**, and does not always guarantee **an exact SQL count of one**.
- To-many graphs can still cause row multiplication or secondary selects depending on the provider.
- If a graph is nested across multiple levels, measure SQL and row counts.

Do not treat `EntityGraph` as a prettier syntax for "join everything". It still needs to fit the use case.

## 23. Fetch Plans Should Be Chosen at the Repository Boundary

An application might have operations like:

```java
findSummaryPage(status, pageable)
findOrderDetail(orderId)
findOrderForPaymentUpdate(orderId)
findOrderForReconciliation(orderId)
```

Each operation has different data needs:

| Operation | Data Needed | Suggested Fetch Strategy |
| --- | --- | --- |
| Summary page | Order ID, status, Customer name, total | DTO projection |
| Order detail | Order + Customer + Lines + Product labels | Selective joins, batched loading / split queries |
| Update payment status | One Order and related state | Managed entity, fetch only rule-required relations |
| Export 1 million rows | Scalar/report columns | Streaming/chunked DTO/JDBC |
| Analytics SUM/COUNT | Aggregate values | SQL/JPQL aggregation, do not load 1 million entities |
| Audit recent changes | Event DTOs, IDs | Read-only projection |

Choose the fetch plan based on the **operation's contract**, not merely the relationships declared in the entity model.

## 24. Batch Fetching: Reducing N+1 Without Row-Bloating JOINs

When a lazy collection is accessed for multiple parent IDs, an ORM provider can load them in batches.

For example, Hibernate can use the setting:

```properties
hibernate.default_batch_fetch_size=32
```

or the extension:

```java
@org.hibernate.annotations.BatchSize(size = 32)
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

Idea:

```text
Instead of:
  SELECT lines WHERE order_id = 1
  SELECT lines WHERE order_id = 2
  ...
  SELECT lines WHERE order_id = 32

It can do:
  SELECT lines WHERE order_id IN (1, 2, ..., 32)
```

Benefits:

- Reduces roundtrips.
- Does not necessarily cross-multiply rows of multiple collections in the same `JOIN`.
- Can keep mappings `LAZY` and load only when needed.

Limitations:

- This is Hibernate/provider-specific, not a mandatory JPA API.
- Optimal batch size depends on DB, ID distribution, parameter limits, and workload.
- Does not fix a root query missing an index.
- Can load more associated entities than needed if batch prefetching triggers.
- When the screen only needs Customer name, DTO projection can still be better.

**Batch fetching is an option to reduce SQL count, not proof that everything should stay infinitely lazy.**

## 25. Subselect Fetching

Hibernate has a `FetchMode.SUBSELECT` mechanism for certain collections. When a collection is initialized, the provider can use a subselect based on the parent query to load collections for the related parents.

Concept:

```text
Query 1: Load 20 Orders
Query 2: Load Lines for those Orders via subselect
```

Compared to 21 SQL statements, roundtrips can drop. However:

- Subselect can load more collections than expected.
- Interacts with pagination and session context.
- SQL shape / DB plan must be inspected.
- Hibernate's mapping annotation is not portable to other JPA providers.

Use when there is a clear pattern of "load a group of parents and then access the same collection", not just because the name subselect sounds faster than `JOIN`.

## 26. LAZY Does Not Automatically Guarantee Fewer SQL Queries

A mapper can unintentionally trigger many loads:

```java
OrderSummary toSummary(PurchaseOrder order) {
    return new OrderSummary(
        order.getId(),
        order.getCreatedAt(),
        order.getStatus(),
        order.getCustomer().getDisplayName(),
        order.getTotalAmount()
    );
}
```

If `customer` is `LAZY` and the input collection contains many Orders, this code can be a source of N+1. Similarly:

- JSON serializers.
- `toString()`.
- `equals()`/`hashCode()` accessing associations.
- Logging templates.
- Debuggers invoking getters.
- Mapping frameworks.
- Business rules iterating collections.
- View layer / OSIV.

Thus "mapping `LAZY`" only defines **when loading may be deferred**; the actual fetch plan is determined by **the full usage path of the entity in the request**.

---

## 27. Category 3 Bottleneck: Entity-Management Overhead

When JPA returns a managed entity, the provider typically does much more work than creating a DTO record:

1. Read columns from the JDBC result set.
2. Convert SQL types → Java.
3. Determine entity identity (class + ID + tenant/context metadata).
4. Check if the persistence context already holds a representation for that ID.
5. Instantiate entity/proxy if needed.
6. Hydrate persistent fields.
7. Manage association references / collection wrappers.
8. Record state needed for dirty checking and versioning.
9. Register the entity in the persistence context.
10. Maintain lifecycle/callback hooks.
11. Track changes and prepare flush on transaction end.
12. Retain objects in the heap until context close/detach/clear.

Not every provider stores snapshots in the exact same way: bytecode enhancement, read-only mode, immutable entities, fetch profiles, and provider settings can alter the cost. Yet **a managed entity carries extra responsibilities compared to a read-only scalar/DTO**.

## 28. L1 Identity Map Helps Correctness Yet Consumes Memory

Within a persistence context:

```java
PurchaseOrder a = em.find(PurchaseOrder.class, 42L);
PurchaseOrder b = em.find(PurchaseOrder.class, 42L);

System.out.println(a == b); // Same managed identity.
```

This is an important property for identity consistency. However, batch-loading 200,000 entities can cause the context to hold a vast number of objects along with snapshots/wrappers, even after the application has finished processing the first 199,000 entities.

Signs:

- Heap grows linearly with the number of entities read.
- Frequent Full GCs or high allocation rate.
- Flush/clear becomes progressively slower.
- CPU spent in ORM hydration/dirty checking.
- Actual SQL execution is short.
- Batch throughput degrades over time.

Do not simply increase `-Xmx` and ignore persistence context lifetime.

## 29. Managed Entity vs. DTO Projection

Entity query:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

DTO query:

```java
List<OrderIdAndTotal> totals = em.createQuery(
    "SELECT new com.example.report.OrderIdAndTotal(" +
    "o.id, o.totalAmount) " +
    "FROM PurchaseOrder o",
    OrderIdAndTotal.class
).getResultList();
```

DTO:

```java
public record OrderIdAndTotal(
    Long id,
    BigDecimal totalAmount
) {}
```

For a report needing only ID and total, a DTO query can:

- Select fewer columns.
- Create simple, unmanaged objects.
- Avoid keeping entities in L1.
- Skip dirty checking.
- Avoid lazy associations.
- Save memory/network.
- Serialize cleanly per the API contract.

However, do not take a DTO and call `em.merge(dto)`: a DTO is not a JPA entity. When updates are needed, load the managed entity or use a write command / SQL update with an appropriate concurrency policy.

## 30. When SQL Is Fast Yet the API Is Still Slow

Suppose a trace shows:

```text
SQL SELECT:        40 ms
JDBC result read:  90 ms
Entity hydration: 220 ms
DTO mapping:      110 ms
JSON serialization: 240 ms
GC/other:         100 ms
Total:            800 ms
```

The fix must differ from N+1:

- Reduce rows and columns.
- Use projections.
- Paginate or stream bounded chunks.
- Avoid returning the whole graph.
- Do not serialize managed entities directly.
- Measure allocations and retained heap.
- Remove unnecessary conversion layers.
- Use batches/chunks when exporting.
- Review garbage collector / heap sizing after reducing work.

A good DB plan does not guarantee good end-to-end latency.

## 31. Dirty Checking and Snapshot Overhead

JPA provides a mechanism to detect changes on managed entities so the database is updated on flush. Providers may use:

- Snapshots of loaded state.
- Bytecode enhancement / field interception.
- Dirty flags.
- Version fields.
- Metadata structures and collection change tracking.

If you load 100,000 managed entities just for reading, the provider may still keep/traverse data related to update tracking unless appropriate read-only optimizations are applied.

### Do Not Misunderstand `@Transactional(readOnly = true)`

In Spring:

```java
@Transactional(readOnly = true)
public List<OrderSummary> list() {
    // ...
}
```

this is a **Spring transaction definition/hint**. It can influence flush mode, JDBC connection read-only status, or provider optimizations depending on the stack, yet it is **not a standard JPA guarantee that entities are unmanaged or snapshot-free**.

Measure persistence context allocations and behavior on your actual Spring/Hibernate version instead of assuming an annotation always eliminates all ORM overhead.

## 32. Hibernate Read-Only Query/Session: A Useful Extension

Hibernate provides mechanisms to read entities in read-only mode via its APIs/hints. A common hint via a JPA query:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).setHint(
    "org.hibernate.readOnly",
    true
).getResultList();
```

Hint name and behavior must be verified for your Hibernate version. This is not a standard Jakarta Persistence hint.

Read-only optimization can reduce part of the dirty-checking cost, yet:

- Entities may still reside in the persistence context.
- It does not automatically reduce rows/columns selected.
- It does not fix N+1.
- It is not a way to enforce write permissions.
- Do not use it when you plan to modify the entity and expect the provider to flush changes automatically.
- Do not assume all entity types/collections are optimized identically.

If you only need a few scalar fields, DTO projection is generally a clearer choice than loading read-only managed entities.

## 33. Query Flush Can Consume CPU Even Without Many UPDATEs

On `em.flush()`, the provider must process persistence context state and decide which SQL operations to issue. If the context is very large, flush/dirty-tracking cost can grow even when only a few entities actually changed.

A typical symptom:

```text
Context contains 100,000 entities
Only 10 entities modified
Total SQL UPDATEs: 10
Flush consumes significant CPU/allocations
```

Optimizations may include:

- Keeping transactions/persistence contexts shorter.
- Splitting batches into reasonable chunks.
- Loading only the entities that need modification.
- Using SQL bulk/DTOs for read-only reporting.
- Using provider enhancements once measured to be effective.
- Avoiding accidental graph hydration via `EAGER` fetches.

However, **do not blindly call `clear()` in the middle of a complex business transaction** if pending changes/associations still need management.

## 34. What Do `flush()`, `clear()`, and `detach()` Do?

| Call | Meaning | Risk When Used for Optimization |
| --- | --- | --- |
| `em.flush()` | Synchronizes pending state with DB in the transaction | Does not commit; may issue many SQL statements |
| `em.clear()` | Detaches all managed entities in the context | Unflushed pending changes may be lost |
| `em.detach(entity)` | Detaches a specific entity | Changes after detach are not automatically flushed |
| `em.close()` | Ends the `EntityManager` | Cannot reuse; transaction must be handled properly |
| `em.refresh(entity)` | Reloads managed entity state | Can overwrite pending changes |
| `emf.getCache().evict(...)` | Evicts shared/L2 cache entry | Does not detach L1 managed entities |

When optimizing batches, combine flush/clear **at controlled boundaries**, never as a "memory wipe" trick while unsynchronized data remains.

## 35. Chunked Batch Updates

A conceptual example:

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    int processed = 0;

    for (Long id : idsToUpdate) {
        PurchaseOrder order = em.find(
            PurchaseOrder.class,
            id
        );

        if (order == null) {
            continue;
        }

        order.markReconciled();
        processed++;

        if (processed % 100 == 0) {
            em.flush();
            em.clear();
        }
    }

    em.flush();
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
}
```

This snippet assumes `markReconciled()` exists and the `EntityManager` is closed by the caller; it illustrates chunking, not a universal recipe for all workloads.

Considerations:

- `em.clear()` detaches all entities, not just the current Order.
- If there are unflushed references/collections, clearing at the wrong time breaks the unit of work.
- The transaction still spans the entire loop if you only flush/clear; locks/undo logs can grow.
- For millions of rows, splitting **transactions** into chunks may be more appropriate, though it changes atomicity/retry semantics.
- SQL count can grow if each `find` loads one entity individually; bulk updates can be used when rules permit.
- JDBC batching depends on provider settings and ID strategy.

**Flush/clear reduces L1 footprint but does not automatically reduce SQL count.** It addresses memory/dirty tracking, not the fetch plan itself.

## 36. Bulk JPQL UPDATE Can Avoid Entity Hydration

If the requirement is simply a mass update:

```java
int changed = em.createQuery(
    "UPDATE PurchaseOrder o " +
    "SET o.status = :newStatus " +
    "WHERE o.status = :oldStatus"
).setParameter("newStatus", OrderStatus.ARCHIVED)
 .setParameter("oldStatus", OrderStatus.COMPLETED)
 .executeUpdate();
```

A bulk update can be more efficient than loading each entity and calling setters because it:

- Avoids hydrating thousands of objects.
- Does not hold them in L1.
- Does not run per-entity dirty checking.
- Can send fewer roundtrips.

However, semantics **differ sharply from entity lifecycle updates**:

- Does not invoke `@PreUpdate`/`@PostUpdate` per entity.
- Does not apply per-entity lifecycle Bean Validation.
- Does not automatically handle optimistic `@Version` like managed updates.
- L1 managed entities can become stale.
- May not trigger audit callbacks.
- DB constraints must still protect integrity.
- Update queries can affect more rows than intended.

Do not swap an entity loop for bulk SQL simply because a benchmark is faster if business rules rely on callbacks, version checks, or aggregate invariants. When using bulk updates, compensate explicitly for any semantics you must preserve.

## 37. JDBC Batch Insert and the IDENTITY ID Strategy

With many inserts:

```java
for (int i = 0; i < 10_000; i++) {
    em.persist(new EventLog(...));
}
```

The JPA provider can emit individual `INSERT`s or batch them depending on settings. Hibernate often uses settings like:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

However, ID generation affects batching. With Hibernate and `GenerationType.IDENTITY`, the provider typically needs to `INSERT` early to obtain the generated key, which can restrict or disable insert batching for that mapping. With sequences and an appropriate pooled optimizer, batching can be more effective.

Do not read `hibernate.jdbc.batch_size=50` as a guarantee that every `INSERT` is sent in batches of 50. Verify actual logs/statistics/driver behavior.

### Splitting into Chunks Also Requires Defining Retries

If splitting 10,000 rows into 100 transactions:

- A failed batch may roll back only that batch.
- The job must have checkpoints/idempotency.
- The application must not claim the whole job is atomic if parts have already committed.
- Unique constraints and versioning must remain valid.
- Re-runs after errors must avoid duplicate data.

Performance optimizations must never silently alter transaction correctness.

---

## 38. Separating Hydration Cost from Mapping Cost

A request can involve:

```text
SQL rows
   ↓
JDBC ResultSet
   ↓
Entity hydration + identity management
   ↓
Domain mapping Entity → DTO
   ↓
JSON serialization
```

If SQL is fast yet total request time is slow, measure each step:

- `getResultList()` time: includes SQL + row fetching + hydration.
- `toDto` mapping time: may trigger additional lazy loads!
- Serialization time: may walk nested DTO/entity graphs.
- Allocation/GC.
- Number of managed entities in the persistence context.
- HTTP response bytes.

Measuring "getResultList took 400 ms" is not enough to know whether 400 ms was spent in the DB or in hydration. Combine DB-side timing with a JVM profiler/tracing.

### Example Time Breakdown

```text
DB execution (server measured): 20 ms
JDBC fetch + hydration:        280 ms
Map entities to DTO:           180 ms
Serialize response:            140 ms
Total:                         620 ms
```

Adding a DB index alone is unlikely to yield major gains if 600 of 620 ms happens outside the DB.

## 39. L2 Cache Does Not Replace Fetch Planning

A shared/L2 cache can reduce database reads of entities by ID, yet:

- Does not remove Java object hydration / managed state overhead.
- Does not make JPQL aggregates free.
- Does not guarantee query result sets are cached.
- Does not fix a serializer walking 10,000 nested objects.
- Does not guarantee cache hits under distributed workloads or changing data.
- Carries consistency/invalidation costs.

An N+1 pattern may execute fewer SQL queries in a warm-L2 benchmark, yet still performs many lazy lookups and work. On cold caches or after eviction, the problem returns.

**Do not rely on cache warm-up to mask poorly designed N+1 queries.** Measure both cold and warm cases.

## 40. A Request Can Be Blocked by the Connection Pool, Not SQL

Symptoms:

```text
API latency:          900 ms
Wait for JDBC pool:   750 ms
Execute SQL:           20 ms
Map DTO:               20 ms
Other:                110 ms
```

Adding an index or `JOIN FETCH` will barely help.

Causes of pool waits:

- Transactions held open too long.
- Connection or session leaks.
- Pool size smaller than actual demand.
- DB max connections capped.
- Slow queries holding connections too long.
- Thread concurrency without backpressure.
- Retry storms.

Solutions must be guided by pool metrics and tracing. Increasing pool size can shift the bottleneck to the database or worsen lock contention. **Do not mechanically guess pool size from CPU core count.**

---

## 41. JPA and Database Measurement Tools

A multi-layer toolset:

| Layer | Tools / Info | Used to Find |
| --- | --- | --- |
| HTTP/service | OpenTelemetry spans, Micrometer timers, APM | Latency, fan-out, transaction spans |
| JDBC | Datasource proxy / P6Spy / driver metrics | SQL count, durations, bind values when safe |
| ORM | Hibernate Statistics or provider metrics | Entity load/fetch counts, query count, cache hits |
| JVM | Java Flight Recorder (JFR), async-profiler, heap dump | CPU, allocations, GC, object retention |
| Connection pool | HikariCP / driver pool metrics | Acquire wait, active/idle/pending connections |
| Database | Slow query logs, `pg_stat_statements` / Query Store / Performance Schema | SQL frequency and elapsed time |
| SQL optimizer | `EXPLAIN`/`EXPLAIN ANALYZE`, actual execution plan | Scan, join, sort, row estimates |
| DB concurrency | Lock activity / transaction monitor | Blocking, deadlocks, timeouts |

Specific products are examples; not all tools work identically across all databases.

### Do Not Leave Verbose Logging Unbounded in Production

SQL/bind-parameter logs can contain PII, tokens, or payment data and generate heavy I/O. Use sampling, masking, and proper log access controls; disable or restrict them once diagnosis finishes.

## 42. Hibernate Statistics: A Provider-Specific Example

With Hibernate, statistics can be enabled (config depends on version):

```properties
hibernate.generate_statistics=true
```

An example using the Hibernate API:

```java
org.hibernate.SessionFactory sessionFactory =
    emf.unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics stats =
    sessionFactory.getStatistics();

long beforePrepare = stats.getPrepareStatementCount();

// Run the use case in an isolated EntityManager/transaction.

long afterPrepare = stats.getPrepareStatementCount();

long preparedStatements = afterPrepare - beforePrepare;
```

Understand that:

- Statistics are `SessionFactory`-scoped counters and can be **polluted by concurrent tests/requests**.
- Prepared statement counts do not automatically equal row counts or total database execution time.
- A JDBC batch can have many `execute`/`addBatch` operations while prepare count differs.
- Cache hits change the observed SQL count.
- `stats.clear()` on a shared production factory can erase metrics for other requests; do not call it carelessly.
- Hibernate versions may vary in API/metrics.

For isolated integration tests, statistics are very useful for spotting N+1. In load tests, pair them with per-request metrics / JDBC tracing instead of merely subtracting global counters under concurrency.

## 43. Measuring SQL Count Must Rely on an Isolated Workload

A test:

```java
@Test
void summaryQueryDoesNotHaveCustomerNPlusOne() {
    // Seed 20 Orders with distinct Customers.
    // Close the seeding EntityManager to avoid a warm L1 cache.

    List<OrderSummary> page =
        repository.findOrderSummaryPage(...);

    assertEquals(20, page.size());

    // Assert SQL pattern/count via datasource proxy or
    // provider statistics in an isolated environment.
}
```

If you only assert `page.size() == 20`, N+1 can still exist.

If you want to verify query count:

- Use controlled database/cache state.
- Seed in a separate transaction and close the context.
- Do not run parallel tests sharing the same statistics.
- Do not leave the lazy mapper/serializer outside the measurement scope.
- Measure **both repository + mapper**.
- Check whether SQL count scales with N.
- Do not hardcode an overly brittle exact count if provider setup/metadata queries add unrelated SQL; isolate/normalize patterns.

A strong test compares N=1, 10, 30 and checks whether statement count grows linearly with rows/associations.

## 44. SQL Count Growth Curve Is a Strong Fetch-Plan Signal

Suppose you measure:

| Orders N | SQL statements |
| ---: | ---: |
| 1 | 2 |
| 10 | 11 |
| 30 | 31 |

This is a clear sign of N+1 if the workload has uniform structure and caches are controlled.

After replacing with a projection:

| Orders N | SQL statements |
| ---: | ---: |
| 1 | 1 |
| 10 | 1 |
| 30 | 1 |

However, if you replace it with a two-collection `JOIN FETCH` and result rows jump from 30 to 900, an SQL count of 1 is **not enough to conclude it is faster**. You must measure latency, bytes, row count, and heap.

## 45. Measuring "Rows per Root" to Detect Over-Fetching

A simple calculation:

```text
Root entities requested: 20 Orders
Database result rows:   4,000
Rows per root:          200
```

If fetch-joining multiple to-many relations, this can be a sign of row multiplication.

Comparing strategies:

| Strategy | Roundtrips | SQL rows | JVM objects | When Appropriate |
| --- | --- | --- | --- | --- |
| Lazy N+1 | Very many | Few per SQL | Entities and lazy graph | Tiny datasets / good cache; should not be the default |
| One giant JOIN FETCH | Few | Can be huge from multiplication | Entities + collection dedup | To-one or a single small to-many |
| Split query / batch fetch | A few SQLs | Close to actual data needed | Entities, controllable | Multiple to-many / nested graphs |
| DTO projection | Usually few | Exact columns/rows of query | DTOs, unmanaged | Read-only lists/reports |
| SQL aggregate | Usually few | One or few rows/group | Scalars/DTOs | `COUNT`/`SUM`/`GROUP BY` |

These are general tendencies, not absolute guarantees. Every strategy must be tested on real workloads.

## 46. N+1 Can Hide in EAGER Associations of Secondary Entities

A JPQL list query might never access `Customer` in Java, yet the provider still loads `Customer` because of an `EAGER` mapping.

For example:

```java
@ManyToOne // JPA defaults to EAGER.
private Customer customer;
```

When loading Orders, the provider must satisfy eager state, potentially issuing secondary selects and causing N+1 even though the mapper never calls `getCustomer()`.

Investigate:

- To-one mappings without explicit `LAZY`.
- Default fetch types.
- Entity graphs / load graphs.
- Multiple eager paths.
- Serialization side effects.
- SQL count before the mapper runs.

If SQL count increases **right inside `getResultList()`**, inspect eager fetching / query shape; if it increases only **when the mapper runs**, inspect lazy dereferences.

---

## 47. Entity-Management Cost When Running Large Reports

For example:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

If the table has 500,000 rows, this command can:

- Instantiate hundreds of thousands of managed objects.
- Create many wrapper/proxy/snapshot structures.
- Retain the full result list in heap.
- Consume heap for JDBC processing.
- Prolong transactions and hold connections.
- Trigger full GCs or out-of-memory errors.
- Spend time in dirty checking/flush.

The SQL database is not necessarily slow; the dataset is **too large for the current entity materialization approach**.

Remediation steps:

1. Limit rows/page size.
2. Query projections with only needed columns.
3. Streaming/cursors with appropriate transaction/lifecycle management.
4. Process in chunks, avoiding holding the entire `List` in heap.
5. For updates, use controlled flush/clear.
6. For read-only analytics, consider database aggregation/reporting queries.
7. For very large ETLs, JDBC or provider stateless APIs can fit if domain semantics permit.

## 48. JDBC Streaming and JPA `getResultStream()`

JPA provides streaming:

```java
try (Stream<OrderIdAndTotal> stream =
        em.createQuery(
            "SELECT new com.example.report.OrderIdAndTotal(" +
            "o.id, o.totalAmount) FROM PurchaseOrder o",
            OrderIdAndTotal.class
        ).getResultStream()) {

    stream.forEach(this::writeReportRow);
}
```

However, **`getResultStream()` does not guarantee every provider uses a server-side cursor or constant memory**. An implementation may load the list and then create a stream; when using provider-specific streaming, fetch size, JDBC driver, and transaction configuration remain critical.

When streaming:

- Keep the transaction/`EntityManager`/connection open throughout consumption if the provider requires it.
- Close the `Stream`/resources according to contract.
- Avoid `toList()` on a huge stream if you want to save memory.
- Be cautious of side effects in the consumer if the stream fails midway.
- Do not run long transactions holding unnecessary locks.
- For data consistency, decide on snapshot semantics.
- With a managed entity stream, the persistence context may still retain entities unless detached/cleared/configured with an appropriate provider mode.

Do not swap `getResultList()` for `getResultStream()` and assume memory automatically stays bounded.

## 49. Keyset Batching for Large Exports

Another option: segment by a stable key.

For example:

```sql
SELECT id, total_amount
FROM purchase_orders
WHERE id > :last_id
ORDER BY id
LIMIT :batch_size;
```

After each batch:

1. Process DTO rows.
2. Record/checkpoint `last_id`.
3. Release the list.
4. Start the next batch.
5. Decide consistency rules when rows are inserted/deleted during export.
6. Use a snapshot/high-watermark if needed to avoid reading unintended records.

Benefits: bounded memory, avoids huge managed entity contexts, and avoids deep `OFFSET`. However, data snapshot/ordering and resume semantics must be designed correctly.

## 50. When to Use Hibernate `StatelessSession`

Hibernate provides `StatelessSession`, a separate API without the same first-level persistence context and lifecycle semantics as `EntityManager` managed entities.

It can be useful for ETL/bulk-processing workloads, with trade-offs:

- No dirty checking like a managed `Session`.
- Does not provide the same cascade/lifecycle guarantees.
- Does not manage object graphs automatically like `EntityManager`.
- May bypass interceptor/callback behaviors depending on Hibernate version/contract.
- Requires explicit update/transaction logic.
- Not portable across JPA providers.

Do not recommend `StatelessSession` to cure every slow endpoint. If the domain relies on JPA lifecycle/optimistic invariants, losing managed semantics can be a serious regression.

---

## 51. Finding Bottlenecks in Measurement Order

A practical workflow:

**Step 1.** Measure endpoint p95, throughput, and span breakdown.

**Step 2.** Count SQL statements, grouped by normalized SQL pattern.

**Step 3.** For each pattern, measure executions, total time, average/p95 time, and rows.

**Step 4.** Identify the slowest SQL and the most frequently repeated SQL.

**Step 5.** For slow SQL, read actual execution plans, locks, and I/O.

**Step 6.** For repeated SQL, locate the lazy/eager association and the mapper/serializer trigger.

**Step 7.** For few fast SQLs with a slow request, use JFR/CPU/allocations profiling.

**Step 8.** Choose the minimal optimization addressing the root cause.

**Step 9.** Re-measure with the same dataset, load, cache state, and transaction config.

**Step 10.** Write regression tests for SQL count, fetch size, memory, and correctness where appropriate.

### Decision Flow

```text
Slow JPA request
       │
       ▼
Waiting on JDBC connection pool?
       ├── Yes → inspect pool/transactions/threads/DB capacity
       └── No
             │
             ▼
        How many SQLs?
             │
      ┌──────┴───────────┐
      │                  │
   Few SQLs           Many SQLs
      │                  │
      ▼                  ▼
High SQL server time?   SQL repeats with row/association count?
  ├─ Yes → plan/index     ├─ Yes → N+1 / fetch plan
  │        locks/I/O      └─ No  → find source/loop/pagination
  └─ No
      │
      ▼
Large SQL rows/bytes?
  ├─ Yes → over-fetch, projections, pagination
  └─ No
      │
      ▼
High JVM CPU/allocations/GC?
  ├─ Yes → hydration, L1, dirty checking, mapping, JSON
  └─ No  → trace app code/network/other waits
```

A bottleneck can span multiple branches. Repeat the process after each improvement.

## 52. Three Scenarios with Identical Symptoms Yet Different Fixes

### Scenario A: Slow 900 ms Dashboard, Only One SQL

Observations:

```text
SQL count = 1
DB time = 780 ms
SQL result rows = 20
App CPU = low
```

Hypotheses:

- Missing composite index.
- Bad execution plan due to stale statistics.
- Oversized sort/scan.
- Lock wait.
- Poorly sargable query predicate.

Next step: `EXPLAIN ANALYZE` / database monitor. **Do not add `JOIN FETCH` before knowing the SQL plan.**

### Scenario B: Slow 900 ms Dashboard, 201 SQLs

```text
SQL 1: SELECT 100 Orders
SQL 2..101: SELECT Customers
SQL 102..201: SELECT Lines
```

Hypotheses: N+1 on `Customer` and `Lines`. Fix direction:

- If the dashboard only needs Customer name, use a DTO projection joining Customer.
- If it needs an aggregate count of lines, query `COUNT`/`GROUP BY` or a properly maintained stored total.
- If detail needs Lines, use batch fetching / split query.
- Do not fetch all Lines for a list if the UI does not use them.

### Scenario C: Slow 900 ms Dashboard, One Fast SQL

```text
SQL count = 1
DB execution = 25 ms
Rows = 100,000
Hydration/mapping/JSON = 800 ms
Heap and GC high
```

Hypotheses: oversized materialization misaligned with API contract. Fix direction:

- Pagination.
- DTO.
- SQL aggregation.
- Return fewer fields/rows.
- Bounded streaming/export.
- Do not create managed entities for reports.

Three scenarios share the same p95 yet require fixing **three different root-cause categories**.

## 53. A Slow COUNT Query Does Not Need to Load Entities

Anti-pattern:

```java
long count = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    PurchaseOrder.class
).setParameter("status", OrderStatus.PAID)
 .getResultList()
 .size();
```

This can load thousands of managed Orders just to count them.

Better:

```java
Long count = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    Long.class
).setParameter("status", OrderStatus.PAID)
 .getSingleResult();
```

The benefit is that the DB performs the aggregation and returns a scalar without hydrating full Orders. Still, `COUNT` on very large tables can consume DB I/O; it needs an appropriate plan/index/data distribution.

Do not overuse `COUNT` queries for every infinite-scroll endpoint if total page count is not needed.

## 54. Aggregate SUM/GROUP BY Should Be Computed in the DB When Appropriate

Anti-pattern:

```java
BigDecimal total = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultStream()
 .map(PurchaseOrder::getTotalAmount)
 .reduce(BigDecimal.ZERO, BigDecimal::add);
```

Better:

```java
BigDecimal total = em.createQuery(
    "SELECT COALESCE(SUM(o.totalAmount), 0) " +
    "FROM PurchaseOrder o",
    BigDecimal.class
).getSingleResult();
```

Verify provider type inference for `COALESCE`/numeric literals if type mismatches occur. Alternatively, run `SUM` and handle null explicitly:

```java
BigDecimal sum = em.createQuery(
    "SELECT SUM(o.totalAmount) FROM PurchaseOrder o",
    BigDecimal.class
).getSingleResult();

BigDecimal total = sum == null
    ? BigDecimal.ZERO
    : sum;
```

Key point: do not build a managed entity graph just to compute an aggregate that the database can compute directly.

## 55. Query DISTINCT Does Not Automatically Reduce SQL Row Multiplication

JPQL:

```java
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

can return unique Java `Order` references. However, the database may still process a massive number of join rows. `DISTINCT` can also add sort/hash/dedup overhead depending on generated SQL and provider.

Do not conclude "we added `SELECT DISTINCT` so Cartesian explosion is gone".

Measure:

- Rows returned by the database.
- SQL bytes/result width.
- DB CPU/sort.
- Time to hydrate collections.
- Heap allocation.

With multiple collections, split queries/batch fetching is usually worth trying instead of adding `DISTINCT`.

## 56. Projection and Fetch Plan Can Affect Row Width

Two queries both returning 20 Orders:

```sql
SELECT o.*
FROM purchase_orders o
WHERE o.status = 'PAID'
LIMIT 20;
```

and:

```sql
SELECT o.id, o.created_at, o.status, o.total_amount
FROM purchase_orders o
WHERE o.status = 'PAID'
LIMIT 20;
```

With columns containing large text/JSON/BLOBs, the second query can significantly cut transferred bytes and hydration work. The DB may also be able to use an index-only scan if index and visibility permit, though this is not guaranteed by default.

However, entity mappings with lazy basic attributes (`@Basic(fetch=LAZY)`) are not a reliable portable way to trim columns without provider enhancement. If you want to select exact fields, DTO/scalar projection expresses that clearly.

---

## 57. Regression-Testing N+1 with Sufficiently Diverse Data

A test seeding 20 Orders that all use **the same Customer** can miss a real N+1 because the persistence context only needs to load one Customer.

To detect Customer N+1:

- Seed 20 Orders with 20 distinct Customers.
- Close the seeding context.
- Disable/control L2 cache when testing SQL count.
- Fetch Orders through the API under test.
- Invoke the same mapper/serializer as production.
- Observe SQL count/pattern.
- Compare SQL counts for N=1, 10, 20.
- Ensure no other test warms caches or writes to shared statistics.

Similarly, testing `OrderLines` requires multiple Orders with varying Line counts. A dataset where "each Order has zero Lines" cannot reveal collection-fetching costs.

## 58. Illustrative JUnit Statement-Growth Test

A skeleton:

```java
@Test
void summaryPageShouldNotTriggerNPlusOne() {
    seedTwentyOrdersWithDistinctCustomersAndCommit();

    SqlRecorder recorder = sqlRecorder(); // Custom test helper.
    recorder.clear();

    List<OrderSummary> result =
        orderService.getSummaryPage(
            OrderStatus.PAID,
            0,
            20
        );

    assertEquals(20, result.size());

    List<String> sql = recorder.executedStatements();

    assertFalse(
        hasRepeatedCustomerLookupPattern(sql),
        "Customer lookups should not scale linearly with orders"
    );
}
```

`SqlRecorder` and `hasRepeatedCustomerLookupPattern` are test helpers to implement on top of datasource-proxy/P6Spy/appropriate provider statistics, not built-in standard JPA APIs.

This test should assert a *behavioral performance invariant*, such as no 20 separate Customer `SELECT`s appearing, rather than forcing every provider to emit the exact same SQL string.

## 59. Integration Test for Pagination with Collection Fetch

An important test:

1. Seed at least 50 Orders.
2. Give each Order multiple Lines.
3. Request page size 20.
4. Verify exactly **20 unique Orders** are returned with stable ordering.
5. Inspect actual SQL to verify `LIMIT`/`OFFSET` is applied on root IDs.
6. If Hibernate offers an option to fail on pagination over collection fetch, enable it in appropriate tests.
7. Measure rows fetched and memory as page size grows.
8. Verify root rows are neither dropped nor duplicated.
9. Do not merely assert Java list size while ignoring that the DB read the whole table.
10. Check whether the count query accidentally fetches collections.

A test returning 20 objects while fetching 100,000 SQL rows **still has a performance bug**.

## 60. Memory-Footprint Test for Batches

A 100,000-row batch should measure:

- Peak heap.
- Allocated bytes.
- GC pause/frequency.
- Throughput (rows/s).
- Entity count in persistence context if the provider supports it.
- Database SQL count/time.
- DB transaction duration.
- Flush time per chunk.
- Retry/commit success.

Compare:

A. Load all managed entities into a `List`.

B. DTO projection with paging/streaming.

C. Managed entity chunk processing with flush/clear.

Do not conclude "B is faster" if B skips business updates that A must perform. **Compare only workloads equivalent in data and semantics.**

## 61. Fair Benchmarking Techniques

A sound measurement:

1. Uses the same dataset, indexes, RDBMS version, and driver.
2. Runs sufficient warm-up for JIT/connection pool/caches.
3. Measures cold and warm caches separately if both matter.
4. Ensures equivalent request outputs.
5. Runs multiple iterations and records distribution/p95, not a single sample.
6. Measures production-like concurrency.
7. Does not run debug SQL logging with differing overhead between runs.
8. Checks that no DB background activity/maintenance interferes.
9. Does not include `EntityManagerFactory` bootstrap in steady-state endpoint timings.
10. Resets/isolates counters when measuring SQL count.
11. Verifies actual data cardinality: counts of Customers/Lines/Orders.
12. Checks that optimizer statistics and execution plans do not shift unintentionally.
13. Measures CPU, memory, rows, and SQL alongside latency.
14. Tests correctness: no lost Orders/Lines.
15. Records configuration for reproducibility.

Optimizing against an empty table usually yields results unrepresentative of production.

## 62. Evaluating Read-Replica and Cache Impact

A query may be fast on a read replica yet slow on primary, or vice versa, due to:

- Replica lag / CPU contention.
- Different page cache state.
- Different indexes/statistics.
- Different network path.
- Different transaction isolation/visibility.
- Different cache hit ratio.

When benchmarking, state the DB endpoint and consistency expectations. **Do not route all reads to a replica** to lower primary DB CPU if business logic requires read-your-writes or current inventory.

L2 caching can help infrequently changing reads, yet needs invalidation and metrics. Do not assume a cache solves a poorly planned SQL query under cold caches or rapidly changing data.

---

## 63. Anti-Patterns That Obscure Diagnosis

### Anti-pattern 1: "If the request is slow, add `JOIN FETCH` everywhere"

Can turn N+1 into Cartesian explosion, memory/DB row explosion, or in-memory pagination.

### Anti-pattern 2: "`EAGER` guarantees a single SQL statement"

False. `EAGER` does not mean `JOIN` and can over-fetch.

### Anti-pattern 3: "`LAZY` always issues fewer SQL queries"

False. Lazy accesses inside loops/mappers can trigger N+1.

### Anti-pattern 4: "One SQL means no bottleneck remains"

False. One SQL can perform massive scans/sorts or return millions of rows.

### Anti-pattern 5: "Counting SQL statements is enough"

False. You need DB elapsed time, rows/bytes, allocations, and P95.

### Anti-pattern 6: "Slow SQL just needs another index"

False if the cause is lock waits, network, or result size.

### Anti-pattern 7: "DTO projection is a better kind of entity"

DTOs are unmanaged and have no dirty checking/cascades. Use them for read-only workloads.

### Anti-pattern 8: "Pagination is always safe with collection `JOIN FETCH`"

No. One Order spanning multiple rows means DB paging over the join is not equivalent to paging root entities.

### Anti-pattern 9: "`DISTINCT` removes all duplicate rows at the DB"

Not guaranteed; the database can still process a huge number of joined rows.

### Anti-pattern 10: "Enabling `hibernate.jdbc.batch_size` batches all inserts"

No. ID strategy and provider/driver affect it.

### Anti-pattern 11: "`@Transactional(readOnly=true)` removes all ORM overhead"

Not portable; behavior depends on Spring/provider.

### Anti-pattern 12: "`getResultStream()` always uses constant memory"

No. The provider may materialize the list, and managed entities may remain in L1.

### Anti-pattern 13: "`em.clear()` is a harmless memory cleanup"

No. It detaches entities and can drop unflushed pending changes.

### Anti-pattern 14: "Bulk JPQL `UPDATE` is identical to looping setters on managed entities"

No. Bulk updates bypass standard callbacks/Bean Validation/version semantics and leave L1 stale.

### Anti-pattern 15: "Cache hits mask all N+1 problems"

Cold caches/invalidation expose N+1; caching does not replace fetch planning.

### Anti-pattern 16: "A test using a single Customer ID catches N+1"

No. L1 may load the Customer only once.

### Anti-pattern 17: "Running a benchmark once"

Unreliable due to JIT, caches, DB statistics, and concurrency.

### Anti-pattern 18: "Counting SQL via Hibernate global Statistics in parallel tests"

Easily polluted because counters are `SessionFactory`-scoped.

### Anti-pattern 19: "Enabling bind logging in production has no risk"

Can leak sensitive data and increase I/O.

### Anti-pattern 20: "SQL cost always equals total `getResultList()` time"

No. It also includes JDBC fetching, hydration, and entity management.

### Anti-pattern 21: "Creating an `EntityManagerFactory` per request for isolation"

Wrong in terms of cost and resource management; the factory is normally reused.

### Anti-pattern 22: "DB `SELECT` returning 20 rows means the API only touches 20 rows' worth of work"

A fetch plan or serializer may fire additional SQL after the initial query.

### Anti-pattern 23: "Lazy to-one mappings are enough to fix every repository's SQL"

Not if queries, eager nested paths, or mappers trigger loads.

### Anti-pattern 24: "Adding more connections always boosts throughput"

Not if the DB is bottlenecked on locks/CPU; a larger pool can make it worse.

### Anti-pattern 25: "Shaving time by dropping validation/callbacks without checking semantics"

No. Performance tuning must not break business invariants and transaction correctness.

---

## 64. Practice Exercises

### Exercise 1: Classify Symptoms

A request takes 600 ms, with 1 SQL taking 550 ms and returning 15 rows.

**Answer:** Prioritize SQL/database plan, locks, I/O, and indexes; there is no evidence of N+1 or entity overhead.

### Exercise 2: N+1

10 Orders + 10 distinct Customers; accessing `customer.name` in a loop causes 11 SQLs.

**Answer:** Fetch plan; consider DTO projection or to-one `JOIN FETCH`/`EntityGraph`.

### Exercise 3: Fast SQL Yet High Heap

One `SELECT` of 300,000 Orders takes 40 ms on DB, while the JVM spends 2 seconds hydrating/GCing.

**Answer:** Entity management / over-materialization; paginate, use DTOs, or stream/chunk.

### Exercise 4: EAGER

`@ManyToOne` has no explicit fetch type; a JPQL list query still emits secondary SQLs.

**Question:** Does this contradict `EAGER`?

**Answer:** No. `EAGER` does not mandate a single SQL query.

### Exercise 5: DTO

A summary page only needs Order ID and Customer name.

**Question:** Do we need to instantiate managed `Order` + `Customer`?

**Answer:** Not necessarily. A JPQL constructor DTO projection can select the exact fields.

### Exercise 6: Collection JOIN

100 Orders × 15 Lines; one SQL `JOIN` returns roughly 1,500 rows.

**Question:** Is one SQL guaranteed to be faster than 2 SQLs?

**Answer:** No; you must measure rows/bytes/JVM hydration/latency.

### Exercise 7: Two Collections

An Order has 12 Lines and 10 Events; fetching both to-many collections in one SQL.

**Answer:** Risk of 120 join rows for a single Order; split/batch fetching may be better.

### Exercise 8: Pagination

Page size 20 on a `LEFT JOIN FETCH lines` query.

**Question:** Does this guarantee the DB reads data for only 20 Orders?

**Answer:** No. The provider may paginate in memory or process very many joined rows.

### Exercise 9: DISTINCT

Adding `SELECT DISTINCT o` to a collection fetch.

**Question:** Does it eliminate all row explosion?

**Answer:** No. Unique result entities do not mean the DB/JDBC only processes as many rows as root IDs.

### Exercise 10: EntityGraph

A detail screen needs Customer but not Lines.

**Answer:** A graph with Customer may fit; you still need to inspect actual SQL.

### Exercise 11: Batch Fetch

30 Orders, each with lazy Lines; Hibernate batch fetch size 16.

**Question:** Can N+1 be reduced?

**Answer:** Yes, the provider can batch IDs; actual SQL count and performance must be measured.

### Exercise 12: Slow Query with LIMIT

`WHERE status=? ORDER BY created_at DESC LIMIT 20` takes 800 ms on a large table.

**Answer:** Read the actual plan; inspect composite index/selectivity/sort/locks. Do not start with dirty checking.

### Exercise 13: Deep OFFSET

`OFFSET 1000000 LIMIT 20` is slower than the first page.

**Answer:** Consider keyset pagination and index/order semantics if the use case allows.

### Exercise 14: Lock Wait

An `UPDATE` by primary key takes 3 seconds waiting on a lock.

**Answer:** Inspect transaction duration/lock contention, not just adding indexes.

### Exercise 15: Pool Wait

SQL takes 10 ms; the request waits 900 ms on the pool.

**Answer:** Connection pool / long transactions / concurrency bottleneck, not directly the SQL optimizer.

### Exercise 16: Flush

Context holds 100,000 managed entities, only 10 dirty, and flush burns CPU.

**Answer:** Address entity management overhead, context lifetime, chunking, and read-only projections.

### Exercise 17: Clear

Batch-persisting 100 rows and calling `em.clear()` before `flush()`.

**Question:** What is the risk?

**Answer:** Pending changes on detached entities may not be synchronized as intended. Flush before clear if the design requires it.

### Exercise 18: Bulk UPDATE

Replacing a per-entity loop with a bulk JPQL `UPDATE` runs faster.

**Question:** What must be verified?

**Answer:** Callbacks / Bean Validation / versioning / stale L1 state and business rules.

### Exercise 19: Hibernate Read-Only

`@Transactional(readOnly=true)` on a Spring service.

**Question:** Does this guarantee zero entity-management overhead?

**Answer:** No. Depends on provider/config; entities may still be managed.

### Exercise 20: Streaming

Replacing `getResultList()` with `getResultStream()` followed by `toList()`.

**Answer:** Still materializes the full result, failing the bounded-memory goal.

### Exercise 21: Cache

A warm-L2 benchmark shows low SQL count, while cold cache suffers N+1.

**Answer:** Fix the fetch plan or ensure SLAs under cold cases; L2 does not replace query design.

### Exercise 22: Count

Counting Orders by loading the whole entity list and calling `size()`.

**Answer:** Use `SELECT COUNT(o)` and inspect the DB plan if data is large.

### Exercise 23: Log Security

Enabling SQL parameter logging containing emails/payment tokens in production.

**Answer:** Risk of data exposure and added overhead; use masking/sampling.

### Exercise 24: Regression Test

A test with 20 Orders has only one Customer, SQL count = 2.

**Question:** Has this proven no N+1?

**Answer:** Not yet. Seed distinct Customers and check the growth curve as N increases.

### Exercise 25: Final Strategy Selection

A list endpoint of 20 Orders needs id/status/createdAt/customerName/total without modifying entities; a profiler shows 1 SQL for Orders + 20 Customer `SELECT`s and noticeable allocation.

**Hint:** Try a DTO projection joining Customer for only needed fields, SQL pagination, and a matching index; measure SQL count, DB time, rows, heap, and P95. Do not fetch Lines/Product when the UI does not need them.

---

## 65. JPA Performance Diagnostic Checklist

Before declaring you have found the right bottleneck:

1. Have you identified the exact endpoint/job/use case and required output data?
2. Do you have a P50/P95/P99 and throughput baseline?
3. Have you measured JDBC pool acquisition wait?
4. Did you count SQL statements per request / unit of work?
5. Did you group similar SQL statements by pattern?
6. Is there a single slow SQL statement or hundreds of fast SQL statements?
7. Do you have the actual database execution plan?
8. Did you separate CPU/query time from lock wait?
9. Did you inspect rows scanned vs. returned?
10. Did you check indexes, selectivity, and stale statistics?
11. Did you check deep `OFFSET` and sorting?
12. Do you know every association the mapper/serializer will access?
13. Did you distinguish `EAGER` from `JOIN FETCH`?
14. Did you measure N+1 using distinct foreign keys and controlled caches?
15. Did you watch for `EAGER` to-one nested relations?
16. Are DTO projections used where appropriate for read-only summaries/reports?
17. Did you measure row width / result bytes?
18. Did you avoid fetching multiple to-many collections in a single SQL query?
19. Did you check collection fetch + pagination behavior on the current provider?
20. If using two-phase ID paging, is result ordering preserved?
21. Did you check semantics for concurrent changes between two queries?
22. Are you aware that `EntityGraph` does not guarantee a single SQL statement?
23. Did you evaluate batch/subselect fetching when facing collection N+1?
24. Did you count managed entities, heap allocation, and GC?
25. Did you separate SQL DB time from JDBC hydration/mapping time?
26. Did you bound persistence context lifetime?
27. If flushing/clearing in chunks, are pending changes preserved?
28. Did you test callbacks/versioning/validation when switching to bulk DML?
29. Do you understand how ID generation affects JDBC insert batching?
30. Did you measure both cold and warm L2 cache workloads?
31. Are streams/`EntityManager`s/transactions closed according to their lifecycle?
32. Are you using a production-like database and dataset?
33. Did you avoid logging overhead during benchmarks?
34. Did you trim returned data to match the API contract?
35. Did you profile HTTP/DTO serialization?
36. Do you have tests for SQL count growth and N+1?
37. Do you have tests for pagination correctness and row multiplication?
38. Do you have tests with varying association cardinalities?
39. Are correctness, locking, and transaction semantics preserved after optimization?
40. Did you re-measure fairly after each change?

The checklist does not demand turning on every tool for every request. It helps **accurately classify the root cause before editing code**.

## Conclusion

When a JPA application is slow, distinguish three major categories of causes:

1. **SQL/database bottlenecks:** few SQLs, yet query execution, scans, sorts, I/O, locks, or `OFFSET` are too expensive. Investigate with generated SQL, actual execution plans, indexes/statistics, and DB monitoring.
2. **Fetch-plan bottlenecks:** too many roundtrips from N+1, or too many joined rows from over-fetch/Cartesian explosion. Tune fetch plans per use case using projections, to-one `JOIN FETCH`, `EntityGraph`, batch fetching, or split queries. Do not turn every association into `EAGER`.
3. **Entity-management overhead:** the DB returns data quickly yet Java must hydrate too many managed entities, maintain identity/snapshots/dirty checking, map DTOs, and run GC. For read-only reporting, favor DTO/scalars and bounded pagination; for batch updates, deliberately manage context/flush/clear and transaction chunks.

In addition, **connection pools, serialization, caches, transaction contention, and networking** can cause major latency without belonging solely to one of the three categories.

Keep three key contrasts in mind: **fewer SQLs does not mean fast SQL; one SQL does not mean small data; and fast SQL does not mean a fast request**.

An effective workflow is: **measure total time → count and group SQL → read database plans/row counts → measure Java allocations/hydration → apply one optimization matching the right category → re-run benchmarks and regression tests**. That is how to optimize JPA based on root causes rather than changing annotations by intuition.
