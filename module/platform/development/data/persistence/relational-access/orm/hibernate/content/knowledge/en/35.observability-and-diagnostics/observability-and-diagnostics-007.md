# Reading Query Execution Plans from Hibernate-Generated SQL

An order lookup API can look remarkably concise in JPQL:

```java
List<PurchaseOrder> orders = entityManager
    .createQuery("""
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc
        """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.PAID)
    .setMaxResults(50)
    .getResultList();
```

For performance diagnostics, however, the key question is not "does the JPQL look simple?" but rather:

- **Which SQL statements** did Hibernate actually generate?
- What are the actual bind parameter values and SQL types?
- Did the database pick **sequential/table scan**, **index scan**, **nested-loop join**, or **hash join**?
- How many rows did the optimizer estimate, and how many rows did the query actually return?
- Was there a large sort, heavy block reads, or temporary disk spill?
- Is the query slow because of the execution plan, N+1, network, or Hibernate materializing too many entities?
- Does a new index or fetch-plan change genuinely improve latency on production-like data?

**The query execution plan** is generated for the SQL by the **database management system**, not chosen by Hibernate itself. Hibernate translates HQL/JPQL/Criteria/native queries into Dialect-specific SQL, binds parameters via JDBC, and maps results into entities, DTOs, or scalars. Afterward, the optimizer in PostgreSQL, MySQL, Oracle, or SQL Server decides how to execute it.

This lesson presents an end-to-end diagnostic workflow: **Java code → actual SQL → bind parameters → estimated plan → actual plan → metric correlation → optimization and re-measurement**. Main examples use Hibernate ORM with PostgreSQL, while showing equivalent approaches on other databases.

## 1. Asking the Right Question: Which SQL Needs EXPLAIN?

Suppose the application calls a repository method:

```java
List<PurchaseOrder> findByStatusOrderByCreatedAtDesc(
    OrderStatus status,
    Pageable pageable
);
```

Multiple SQL statements may belong to a single call:

1. Primary SQL fetching the order page.
2. Count SQL calculating total pages if the API returns `Page`.
3. SQL fetching `Customer` via lazy associations.
4. SQL fetching order lines.
5. SQL fetching sequences or flushing before the query.
6. SQL triggered by entity listeners, converters, or other application code.

Therefore, **running EXPLAIN on a random SQL statement from logs is not enough**. Pinpoint which SQL consumes the most time, how often it runs, and what data it returns.

Model:

```text
HTTP request / scheduled job
             |
             v
Application service
             |
             v
HQL / JPQL / Criteria / repository
             |
             v
Hibernate SQL generation + bind
             |
             +--> SQL statement #1
             +--> SQL statement #2
             +--> SQL statement #3 ... N+1
             |
             v
JDBC driver / connection
             |
             v
Database optimizer -> execution plan
             |
             v
Rows -> JDBC -> Hibernate hydration -> DTO/JSON
```

**Each SQL statement has its own plan.** Request latency is the sum of multiple parts, of which the execution plan is only one.

## 2. Distinguishing HQL/JPQL, SQL, and the Execution Plan

| Layer | Example | Decided by | What to observe |
|---|---|---|---|
| HQL/JPQL | `from PurchaseOrder o where o.status = :s` | Developer and ORM semantics | Fetch plan, predicates, projections |
| Criteria API | `criteria.where(...); criteria.orderBy(...)` | Developer and ORM semantics | Query AST compiled by Hibernate |
| JDBC SQL | `select ... from purchase_orders where status = ?` | Hibernate Dialect/mapping | Joins, columns, aliases, LIMIT, bind types |
| Execution plan | Index Scan, Hash Join, Sort, Seq Scan | DB optimizer | Estimated/actual rows, cost, I/O, loops |
| Application runtime | Hydration, dirty checking, serialization | Hibernate/JVM/app | Query count, memory, latency, GC |

A single JPQL query can generate different SQL depending on:

- Hibernate major version.
- Database Dialect.
- Entity mappings and inheritance.
- Fetch types, entity graphs, join fetches, batch fetching.
- Pagination/locking modes.
- Filters, soft deletes, tenant predicates.
- Polymorphic queries, composite identifiers.
- Explicit/implicit type conversions.
- Criteria/HQL transformations and optimizations.

Therefore, optimize based on **actual generated SQL** rather than guessing from source code.

## 3. Preparing Sample Data

Examples assume a PostgreSQL schema:

```sql
create table customers (
    id bigint primary key,
    name varchar(200) not null
);

create table purchase_orders (
    id bigint primary key,
    customer_id bigint not null references customers(id),
    status varchar(30) not null,
    created_at timestamp with time zone not null,
    total_amount numeric(19,2) not null
);

create table order_lines (
    id bigint primary key,
    order_id bigint not null references purchase_orders(id),
    product_id bigint not null,
    quantity integer not null
);
```

Corresponding entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(name = "created_at")
    private Instant createdAt;

    @Column(name = "total_amount")
    private BigDecimal totalAmount;

    // getters and domain methods
}
```

In real environments, `status`, `created_at`, and indexes must be verified against deployed migrations. This is only an illustrative schema for discussing plans.

## 4. Step 1 — Enable Hibernate SQL Logging

With Hibernate 6 and a logging framework via Spring Boot:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE

spring.jpa.properties.hibernate.format_sql=true
spring.jpa.properties.hibernate.use_sql_comments=true
```

Example log:

```sql
select
    p1_0.id,
    p1_0.customer_id,
    p1_0.created_at,
    p1_0.status,
    p1_0.total_amount
from
    purchase_orders p1_0
where
    p1_0.status=?
order by
    p1_0.created_at desc
fetch first ? rows only
```

Syntax such as `FETCH FIRST`, `LIMIT`, or `OFFSET` depends on Dialect and Hibernate version. **Never copy an illustrative SQL statement from a tutorial when your code generates different SQL.**

### Hibernate 5 and Hibernate 6 Have Different Logger Categories

- Hibernate 6 normally uses `org.hibernate.orm.jdbc.bind` for JDBC bind values.
- Hibernate 5 commonly used `org.hibernate.type.descriptor.sql.BasicBinder` at TRACE.
- `org.hibernate.SQL` remains the standard category for observing SQL statements.

Category names can vary across minor/major releases. When a logger emits no output, verify Hibernate version, logging backend, and effective config—do not turn TRACE on for the entire JVM just to test.

## 5. Distinguishing `show_sql` from Structured Logging

Hibernate has the property:

```properties
hibernate.show_sql=true
```

Or via Spring Boot:

```properties
spring.jpa.show-sql=true
```

It helps for quick learning, yet normally prints SQL straight to console rather than flowing through structured logging pipelines. For serious diagnostics, prefer `org.hibernate.SQL` with proper level configs and correlation IDs.

### Do Not Enable Bind TRACE Indiscriminately in Production

Bind parameters can contain:

- Emails, addresses, phone numbers.
- Access tokens or secrets if queries filter by them.
- Account numbers, payment details.
- Values belonging to other tenants.
- Sensitive business data.

Bind TRACE in live environments introduces security risks and high log costs. When tracing is required, enable it time-boxed in a controlled environment, redact/mask sensitive values, restrict log access, and follow retention policies.

**To evaluate plans, representative bind values and SQL types suffice—never paste real personal data into tickets.**

## 6. Step 2 — Capture Actual Bind Values and Types

SQL logs contain:

```sql
where status = ?
  and created_at >= ?
limit ?
```

Yet the optimizer may choose entirely different plans when:

- `status='PAID'` covers 80% of rows.
- `status='FAILED'` covers only 0.1% of rows.
- `created_at` spans 1 day vs 5 years.
- Bind type is `varchar`, `timestamp`, or another type.
- The query runs for a massive tenant vs a tiny tenant.

Bind logs in Hibernate 6 may look like (format illustrative):

```text
binding parameter (1:VARCHAR) <- [PAID]
binding parameter (2:TIMESTAMP_UTC) <- [2026-10-01T00:00:00Z]
binding parameter (3:INTEGER) <- [50]
```

Do not rely on exact wording across releases. What matters is capturing:

1. Parameter order.
2. JDBC/SQL type when conversions apply.
3. Representative values or ranges stripped of sensitive data.
4. Null cases.
5. Tenant/schema/database and DB session settings.

### Do Not Mechanically String-Replace `?`

If SQL contains literals with question marks, JSON operators, escape sequences, or varied parameter types, blind `?` string substitution easily builds invalid SQL.

Better: use prepared statements/`EXPLAIN EXECUTE` where supported by the DBMS, or construct a repro SQL statement with carefully verified typed literals—never concatenate raw request input into SQL.

## 7. Step 3 — Check Whether SQL Runs Once or Many Times

Example querying 100 orders:

```java
List<PurchaseOrder> orders =
    em.createQuery("""
        select o from PurchaseOrder o
        order by o.createdAt desc
        """, PurchaseOrder.class)
    .setMaxResults(100)
    .getResultList();

for (PurchaseOrder o : orders) {
    System.out.println(o.getCustomer().getName());
}
```

If `customer` is lazy and not pre-fetched, you may see:

```sql
select ... from purchase_orders order by created_at desc
fetch first ? rows only;

select ... from customers where id = ?;
select ... from customers where id = ?;
select ... from customers where id = ?;
-- ... many more SELECTs
```

A single primary-key customer SELECT may have an ideal plan running in 0.5 ms. Called 100 times, however, network/JDBC/hydration overhead grows large. **Optimizing the index of an individual customer SELECT does not cure N+1.**

Before inspecting plans, determine **statement counts** and total time per statement group.

## 8. Step 4 — Capture SQL via `StatementInspector`

Hibernate provides `org.hibernate.resource.jdbc.spi.StatementInspector` to inspect SQL strings before JDBC preparation/execution.

Test/debug example:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.Queue;

public final class SqlCaptureInspector
        implements StatementInspector {

    private static final Queue<String> SQLS =
        new ConcurrentLinkedQueue<>();

    @Override
    public String inspect(String sql) {
        SQLS.add(sql);
        return sql;
    }

    public static void clear() {
        SQLS.clear();
    }

    public static List<String> snapshot() {
        return List.copyOf(SQLS);
    }
}
```

Configuration (Hibernate property):

```properties
hibernate.session_factory.statement_inspector=com.example.SqlCaptureInspector
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.session_factory.statement_inspector=com.example.SqlCaptureInspector
```

### Important Limitations

- `inspect(String sql)` receives **SQL text**, usually still holding `?` placeholders, **without bind values**.
- The inspector may be shared across Sessions/threads: implementations must be thread-safe.
- Return the original SQL when purely observing; altering strings can change query behavior.
- Never accumulate all SQL indefinitely in a static queue in production.
- Parallel tests require correlation/isolation so test outputs do not mix.
- Direct JDBC paths bypassing Hibernate may bypass the inspector.

For tests, a test/session-scoped collector is cleaner than a global static queue. The snippet simply illustrates the interface.

## 9. Can You Use `datasource-proxy` or P6Spy?

Yes. A JDBC proxy wrapping `DataSource` observes statements, bind parameters, and JDBC timings closer to the driver layer.

Popular tools:

- `datasource-proxy`.
- P6Spy.
- OpenTelemetry JDBC instrumentation or equivalent APM agents.
- Driver/database tracing.
- Built-in Hibernate SQL logs and statistics.

Differences:

| Observation source | Typically sees | Caveats |
|---|---|---|
| `StatementInspector` | SQL text processed by Hibernate | No bind values or DB timing directly |
| Hibernate SQL/bind logging | SQL and JDBC bindings per logger/version | PII risk, log volume |
| JDBC proxy | Statements, bind values, JDBC elapsed time | Overhead, masking, pool integration |
| Database slow-query log | Slow queries on DB | Thresholds, normalized SQL, sampling |
| APM trace | Request → JDBC → downstream spans | Sampling, elapsed time differences |
| Database query statistics | Aggregates per statement/shape | Cannot map to a specific user request without correlation |

Do not stack too many heavy instrumentation layers simultaneously without measuring overhead, or the measurement itself distorts the numbers.

## 10. Step 5 — Choose the Right DBMS to EXPLAIN

Identical HQL can generate different SQL per Dialect. Plan inspection commands also vary:

| Database | Estimated plan | Actual / runtime plan |
|---|---|---|
| PostgreSQL | `EXPLAIN SELECT ...` | `EXPLAIN (ANALYZE, BUFFERS) SELECT ...` |
| MySQL 8 | `EXPLAIN SELECT ...` or `EXPLAIN FORMAT=JSON ...` | `EXPLAIN ANALYZE SELECT ...` on supported versions |
| SQL Server | Estimated execution plan, `SET SHOWPLAN_XML ON` | Actual plan, `SET STATISTICS XML ON` or SSMS |
| Oracle | `EXPLAIN PLAN FOR ...` + `DBMS_XPLAN.DISPLAY` | `DBMS_XPLAN.DISPLAY_CURSOR` with collected runtime stats |
| H2 | `EXPLAIN`/`EXPLAIN ANALYZE` per version | Does not substitute for production DBMS plans |

**An H2 plan does not prove production PostgreSQL will choose the same index or join algorithm.** Reproduce on equivalent DBMS, Dialect, schema, and data statistics.

## 11. PostgreSQL: Reading Estimated Plans

Sample query with safe values:

```sql
EXPLAIN
SELECT
    id, customer_id, created_at, status, total_amount
FROM purchase_orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
ORDER BY created_at DESC
LIMIT 50;
```

Illustrative output:

```text
Limit  (cost=0.43..135.20 rows=50 width=56)
  -> Index Scan using ix_orders_status_created
       on purchase_orders
       (cost=0.43..21605.10 rows=8015 width=56)
       Index Cond: ((status = 'PAID') AND
                    (created_at >= '2026-10-01...'::timestamptz))
```

Numbers are **hypothetical for learning how to read plans**, not real benchmark output.

How to read:

- `Limit`: stops after fetching at most 50 rows per the plan.
- `Index Scan`: scans via `ix_orders_status_created`.
- `Index Cond`: predicates evaluated using the index.
- `cost=...`: optimizer's internal cost units, **not milliseconds**.
- `rows=...`: optimizer's **estimated** row count at the node.
- `width=...`: estimated average row width in bytes per the plan.

A plan with lower cost is not guaranteed to be faster under all conditions; verify runtime and stability across multiple parameter sets.

## 12. PostgreSQL: Reading Actual Plans with ANALYZE

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    id, customer_id, created_at, status, total_amount
FROM purchase_orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

Illustrative output:

```text
Limit  (cost=0.43..90.00 rows=50 width=56)
       (actual time=0.035..0.115 rows=50 loops=1)
  Buffers: shared hit=58
  -> Index Scan using ix_orders_status_created
       on public.purchase_orders
       (cost=0.43..18000.00 rows=10000 width=56)
       (actual time=0.034..0.109 rows=50 loops=1)
       Index Cond: (status = 'PAID'::text)
       Buffers: shared hit=58
Planning Time: 0.410 ms
Execution Time: 0.154 ms
```

### Meaning of Figures

- `actual time=a..b`: measured time at the node to produce the first row and finish all rows, per PostgreSQL instrumentation.
- `actual rows=50`: actual rows emitted by the node per iteration, in PostgreSQL plan formatting.
- `loops=1`: node executed once.
- `Buffers: shared hit=58`: blocks found in PostgreSQL shared buffers; **each hit is not free**.
- `Planning Time`: planner overhead.
- `Execution Time`: plan execution time on the DB server.

**`EXPLAIN ANALYZE` executes the real query.** For SELECT it is usually safe; for UPDATE/DELETE/INSERT it mutates data and fires triggers. Never run `EXPLAIN ANALYZE` on production DML without explicit impact controls.

## 13. Estimated Rows and Actual Rows Are Different Concepts

Example:

```text
Hash Join  (cost=... rows=100)
           (actual time=... rows=150000 loops=1)
```

The optimizer estimated 100 rows, while 150,000 actually appeared. Large misestimates can push the DB into poor join algorithms or insufficient sort/hash memory.

Common causes:

- Stale table/column statistics.
- Heavily skewed data distribution.
- Correlated predicates where the optimizer assumes independence.
- Data types / bind casts altering selectivity.
- Correlated conditions across multiple tables.
- Temporary tables or freshly loaded data not yet analyzed.
- Parameter-sensitive plans: bind values with vastly different selectivity.

Do not immediately "force an index." First determine why estimates drifted, update statistics if appropriate, and test multiple parameter sets.

## 14. `rows` and `loops`: Read Correctly

In PostgreSQL `EXPLAIN ANALYZE`, `actual rows` on a node is normally the average rows **per execution/loop**, while `loops` gives execution count. Total processed rows approximate `rows × loops`.

Example:

```text
Index Scan using pk_customers
  (actual time=0.01..0.02 rows=1 loops=5000)
```

One index lookup returning 1 row is fast, yet it executed 5,000 times. In a nested loop join, this can be fine if outer rows are few; if outer rows are huge, total random I/O climbs.

Never read `rows=1` and assume minimal work when `loops=5000`.

Also never naively sum `actual time` across child nodes: node times usually include descendant work, so understand inclusive vs exclusive timing in the plan tree.

## 15. Common Scan Nodes

| Node | Interpretation | When to pay attention |
|---|---|---|
| `Seq Scan` / table scan | Sequentially reads large table portions | Large table, low selectivity, or missing index |
| `Index Scan` | Uses index to locate rows then fetches heap/table data | Selective filter needing non-index columns |
| `Index Only Scan` | Serves query primarily from index | Check heap fetches and visibility map |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | Collects row locations then reads heap in page order | Medium/large results spanning many pages |
| `Parallel Seq Scan` | Multiple workers scan together | Not automatically a "bad plan" |
| `CTE Scan` / `Subquery Scan` | Reads intermediate result | Inspect materialization and pushdown filters |

A sequential scan is **not always a problem**:

- The table has only 30 rows.
- The query returns most of the table.
- Sequential I/O beats scattered random index lookups.
- Cache/buffers are already warm.
- The optimizer correctly estimated an index isn't worthwhile.

Judge using **rows processed, I/O, total latency, and actual data**, rather than labeling "Seq Scan = bug."

## 16. Index Scan Does Not Guarantee Speed

Suppose there is an index:

```sql
create index ix_orders_status
on purchase_orders (status);
```

If `status='PAID'` matches 90% of the table, the index incurs massive random heap accesses. A sequential scan can be faster.

If the query requires `ORDER BY created_at DESC LIMIT 50`, a composite index can help:

```sql
create index ix_orders_status_created
on purchase_orders (status, created_at desc);
```

Still, **never add indexes purely by reading WHERE and ORDER BY**. Consider:

- `status` selectivity.
- Row count and `created_at` distribution.
- Additional filter predicates.
- Query projection.
- Write overhead and index size.
- Index maintenance and VACUUM/ANALYZE behavior.
- Other query shapes sharing the workload.

An index accelerating one query can slow down INSERT/UPDATEs and bloat database storage.

## 17. Distinguishing `Index Cond` and `Filter`

PostgreSQL example:

```text
Index Scan using ix_orders_status_created
  Index Cond: (status = 'PAID')
  Filter: (total_amount > 1000000)
  Rows Removed by Filter: 50000
```

- `Index Cond`: predicates used to traverse the index.
- `Filter`: remaining predicates applied after fetching candidate rows.
- `Rows Removed by Filter`: rows discarded at the node by the filter.

If huge numbers of rows are discarded after index lookup, review index columns, data distribution, and predicate design—though there is no rule that every `Filter` must fit into an index.

For example, `(status, created_at)` cannot efficiently filter `total_amount > ...` without appropriate column ordering/index structure.

## 18. Join Algorithms: Nested Loop, Hash Join, and Merge Join

JPQL:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    join fetch o.customer c
    where o.status = :status
    """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

Illustrative SQL:

```sql
select
    o.id, o.status, o.customer_id,
    c.id, c.name
from purchase_orders o
join customers c on c.id = o.customer_id
where o.status = ?;
```

The database may choose:

**Nested Loop:** scans outer rows and probes inner matches per outer row; effective when outer is small and inner has a selective index.

**Hash Join:** builds a hash table from one input and probes it with the other; suits larger datasets when enough memory exists.

**Merge Join:** takes two inputs sorted by join key (via index or sort) and merges them; fits pre-ordered inputs or workloads needing sorted output.

No single join type is universally "best." A nested loop on 20 rows is blazingly fast; a nested loop on 10 million outer rows with expensive inner lookups crawls. A hash join can fly or spill heavily to disk if memory runs short.

## 19. Reading the Plan Tree via Parent-Child Relationships

Hypothetical example:

```text
Hash Join
  Hash Cond: (o.customer_id = c.id)
  -> Seq Scan on purchase_orders o
       Filter: (status = 'PAID')
  -> Hash
       -> Seq Scan on customers c
```

Read as:

1. Database scans `customers` and builds a hash table on `id`.
2. Database scans `purchase_orders` and filters by status.
3. Hash Join matches `o.customer_id = c.id`.
4. Parent node receives joined rows.

Indentation forms an **operator tree**, not top-to-bottom SQL clause order. PostgreSQL plans usually read naturally from leaves/inner nodes upward.

When a parent node is slow, check its descendants first; a `Hash Join` reporting 500 ms may owe most of its time to a child `Seq Scan`.

## 20. Reading Sorts and Disk Spill Risks

```text
Sort
  Sort Key: o.created_at DESC
  Sort Method: external merge  Disk: 120000kB
  -> Seq Scan on purchase_orders o
```

This shows the sort did not fit in memory and spilled to external disk merge sort.

Factors to inspect:

- How many rows does the query sort before `LIMIT`?
- Can an index supply the required order directly?
- Is PostgreSQL `work_mem` appropriate for the workload?
- Are many concurrent sorts allocating memory simultaneously?
- Is `ORDER BY` actually required by the API?
- Can rows be filtered/limited earlier without changing semantics?

Never raise server-wide `work_mem` recklessly for one spilling query: a single query can run multiple sort/hash nodes across concurrent sessions, risking memory exhaustion.

## 21. `LIMIT` Can Be Fast, Large `OFFSET` Can Be Expensive

A query:

```sql
select *
from purchase_orders
where status = 'PAID'
order by created_at desc, id desc
limit 50 offset 100000;
```

The database may still traverse huge row counts just to discard 100,000 rows and return 50. `LIMIT 50` does not mean only 50 rows are read.

Keyset pagination approach:

```sql
select *
from purchase_orders
where status = 'PAID'
  and (
        created_at < :last_created_at
        or (
            created_at = :last_created_at
            and id < :last_id
        )
      )
order by created_at desc, id desc
limit 50;
```

In PostgreSQL with compatible key comparisons, row-value comparison works:

```sql
where status = :status
  and (created_at, id) < (:last_created_at, :last_id)
order by created_at desc, id desc
limit 50
```

This holds only when sort directions, null semantics, data types, and cursor handling align. A candidate composite index:

```sql
create index ix_orders_status_created_id
on purchase_orders (status, created_at desc, id desc);
```

**Never replace `OFFSET` with keyset pagination without ensuring deterministic ordering**: ordering by `created_at` alone is non-deterministic on duplicate timestamps. A tie-breaker like `id` is usually essential.

## 22. Entity Projections vs DTO Projections Generate Different SQL

Loading full entities:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o from PurchaseOrder o
    where o.status = :status
    """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

Hibernate fetches all mapped columns required by entity state/load plans. If the API only displays ID, status, and total amount, use a DTO projection:

```java
public record OrderSummary(
    Long id,
    OrderStatus status,
    BigDecimal totalAmount
) {}
```

```java
List<OrderSummary> rows = em.createQuery("""
    select new com.example.OrderSummary(
        o.id, o.status, o.totalAmount
    )
    from PurchaseOrder o
    where o.status = :status
    """, OrderSummary.class)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

Projections cut selected columns, JDBC transfer, and entity hydration/dirty-checking overhead. They can also unlock better optimizer choices such as index-only scans when covering indexes exist.

However, do not force one DTO query through excessive joins merely to avoid entities; measure SQL and plans for both designs.

## 23. N+1 Does Not Appear Inside a Single Execution Plan

Suppose:

```text
1 query loading 100 orders: 15 ms
100 queries loading customer: 0.8 ms each
JDBC + network + hydration overhead: many extra ms

Total request: >100 ms
```

`EXPLAIN` on each customer SELECT shows:

```text
Index Scan using customers_pkey
  rows=1 ...
```

That plan is not defective. The problem is **round-trip multiplicity**.

ORM-level remedies:

- `JOIN FETCH` for required to-one associations.
- `@EntityGraph` to declare fetch plans on repository methods.
- Batch fetching via `@BatchSize` or global batch fetch size.
- DTO projections with necessary joins.
- Avoid touching lazy associations in serializers/`toString`/mappers.
- Design APIs to return only required data rather than whole graphs.

**Fix query multiplicity before tuning individual sub-plans** when N+1 is the root cause.

## 24. To-Many Join Fetch with Pagination Is a Separate Trap

JPQL:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select distinct o
    from PurchaseOrder o
    join fetch o.lines
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .setMaxResults(50)
    .getResultList();
```

Combining a collection fetch join with pagination can force Hibernate to paginate in memory, warn, or fail depending on version/config. SQL rows multiply by line count, so a SQL-level `LIMIT` cannot reliably yield 50 parent orders.

A useful Hibernate setting in tests:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

Where supported, it fails fast instead of silently loading huge row sets.

### Alternative Pattern

1. Query a page of parent IDs in deterministic order.
2. Fetch parent/details for those IDs using `IN` or batch fetching.
3. Re-sort to preserve the original page order if the fetch query loses ordering.
4. Return DTOs/projections with API-appropriate collection items.

Never inspect only the parent SELECT plan while ignoring how a collection join multiplies SQL rows.

## 25. Inspecting Count Queries Generated by Spring Data JPA

A repository returning `Page<PurchaseOrder>` may emit:

```sql
select ... from purchase_orders
where status=?
order by created_at desc
limit ? offset ?;
```

and:

```sql
select count(*)
from purchase_orders
where status=?;
```

On very large tables, `count(*)` can be expensive, especially with complex predicates.

When the API does not need a total count, `Slice` or keyset/cursor pagination can skip the count query depending on Spring Data version and design.

When an exact count is required, **inspect the count query's plan separately**—never assume an index tuned for the content query also speeds up the count.

## 26. Parameter Sniffing and Database-Side Plan Caches

A `PreparedStatement` with SQL:

```sql
select *
from purchase_orders
where status = ?;
```

can execute with:

```text
PAID: 85% rows
FAILED: 0.1% rows
```

The optimizer may pick different optimal plans for each value, yet plan caching, parameter sniffing, and generic plan behavior vary across DBMSs and drivers.

In PostgreSQL, prepared statements can switch between **custom plans** and **generic plans** depending on statistics and plan cache heuristics. MySQL, SQL Server, and Oracle each have distinct plan-cache/parameter-sensitivity mechanics.

Thus, `EXPLAIN` with literal `status='FAILED'` may not reproduce the actual plan used by a server-prepared JDBC `PreparedStatement` running a cached generic plan.

Check:

- Are server-side prepared statements actually used?
- Driver prepare threshold and execution count.
- Representative parameter values.
- DB session settings.
- Plan cache / query store metadata.
- Differences between first execution and repeated executions.

Do not tweak Hibernate's query plan cache when the issue lies in the database optimizer's prepared plan cache.

## 27. PostgreSQL: `PREPARE` and `EXPLAIN EXECUTE`

To approximate `PreparedStatement` behavior:

```sql
PREPARE find_orders(text, timestamptz) AS
SELECT id, status, created_at
FROM purchase_orders
WHERE status = $1
  AND created_at >= $2
ORDER BY created_at DESC
LIMIT 50;

EXPLAIN (ANALYZE, BUFFERS)
EXECUTE find_orders(
    'PAID',
    TIMESTAMPTZ '2026-10-01 00:00:00+00'
);

DEALLOCATE find_orders;
```

This illustrates session-level probing. Type `text` in `PREPARE` must match actual column/cast types; custom enums or `varchar` may require different types.

Results can still diverge from the app if the driver/server picks generic vs custom plans based on execution history or different session settings. For sensitive diagnostics, record JDBC driver version, prepare threshold, and DB configuration.

### Data Safety

Use only anonymized/synthetic values preserving production-like selectivity. Never paste real user secrets or tokens into console query history.

## 28. PostgreSQL `EXPLAIN (FORMAT JSON)`

For machine-readable plans instead of text parsing:

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT id
FROM purchase_orders
WHERE status='PAID'
ORDER BY created_at DESC
LIMIT 50;
```

Output is a JSON plan structure containing fields such as `Plan`, `Node Type`, `Actual Rows`, `Plans`, and `Execution Time` depending on options/version.

Benefits:

- Savable as benchmark artifacts.
- Easy to compare plan shapes in CI.
- Structured inspection of nodes, row estimates, and timings.
- Avoids fragile regexes on changing text formats.

Note that JSON plans include estimated costs, actual timings, and version-dependent fields. Never snapshot raw JSON and assert byte-for-byte identity across builds. Performance tests need clear thresholds and baselines rather than brittle plan-format matching.

## 29. PostgreSQL: `BUFFERS` and I/O

Example:

```text
Buffers: shared hit=3000 read=1200
```

- `shared hit`: blocks already present in PostgreSQL shared buffers.
- `shared read`: blocks read into shared buffers, from either OS page cache or physical disk depending on cache layers.
- `temp read/written` (when present): temporary blocks, typically indicating sort/hash spills.
- `local`: local buffers used in operations like temp tables.

Do not translate `read=1200` directly into "1,200 physical disk seeks"; the OS cache often serves reads.

`EXPLAIN (ANALYZE, BUFFERS, I/O timing)` depends on I/O timing settings by PostgreSQL version (e.g., `track_io_timing`). If disabled or unsupported, detailed I/O timings will be absent.

Interpret reads/hits alongside latency, concurrency, and working set; a cold-cache first run can differ dramatically from a warm second run.

## 30. PostgreSQL: Inspecting Rows Removed by Filter

Illustrative plan:

```text
Seq Scan on purchase_orders
  Filter: ((status = 'PAID') AND (total_amount > 1000000))
  Rows Removed by Filter: 850000
  (actual rows=150000 loops=1)
```

This reveals the query scanned a large volume of rows to produce its output.

Still, adding an index is not automatically the right fix:

- Does the query return 15% of the table?
- Is pagination applied?
- Was the table recently VACUUM/ANALYZEd?
- Does it scan wide columns or only IDs?
- Can the query join a smaller table to filter earlier?
- Would a partial index fit a stable predicate?
- Does a new index impose heavy write maintenance?

Form a concrete hypothesis—"an index on `(status, created_at)` avoids scanning/sorting for the `LIMIT 50` query"—rather than "there's a Seq Scan, so add an index."

## 31. SQL Server: Reading Execution Plans

SQL Server provides graphical estimated/actual plans in SQL Server Management Studio and supporting tools.

Estimated plan as XML:

```sql
SET SHOWPLAN_XML ON;
GO

SELECT TOP (50)
    id, status, created_at
FROM dbo.purchase_orders
WHERE status = 'PAID'
ORDER BY created_at DESC;
GO

SET SHOWPLAN_XML OFF;
GO
```

`SHOWPLAN_XML` returns estimated plans **without executing the SELECT** while enabled. `GO` is a client-tool batch separator, **not a T-SQL statement sent via JDBC**.

For actual plans, use SSMS "Include Actual Execution Plan" or:

```sql
SET STATISTICS XML ON;

SELECT TOP (50)
    id, status, created_at
FROM dbo.purchase_orders
WHERE status='PAID'
ORDER BY created_at DESC;

SET STATISTICS XML OFF;
```

In SQL Server, check estimated vs actual row counts, logical reads, memory grants, spills, key lookups, missing index suggestions, and parameter sniffing. Treat missing index suggestions as hints, not unconditional DDL mandates.

If your app runs Microsoft SQL Server, do not attempt PostgreSQL's `EXPLAIN (ANALYZE, BUFFERS)`.

## 32. SQL Server: `STATISTICS IO` and Query Store

Example:

```sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT TOP (50)
    id, status, created_at
FROM dbo.purchase_orders
WHERE status = 'PAID'
ORDER BY created_at DESC;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
```

This reports logical reads, CPU time, and elapsed time. SQL Server **Query Store** also tracks plans and runtime metrics over time on supported versions/configs.

When a query degrades only after a deployment, comparing historical plans and parameter distributions often helps more than immediately editing entity annotations.

Remember DB tool timings can diverge from end-to-end request latency due to network, application work, and concurrency.

## 33. MySQL: `EXPLAIN FORMAT=JSON` and `EXPLAIN ANALYZE`

MySQL statement:

```sql
EXPLAIN FORMAT=JSON
SELECT id, status, created_at
FROM purchase_orders
WHERE status='PAID'
ORDER BY created_at DESC
LIMIT 50;
```

JSON plans show access type, chosen key, estimated rows, cost details, and nodes per MySQL version.

On supported MySQL 8.0 releases:

```sql
EXPLAIN ANALYZE
SELECT id, status, created_at
FROM purchase_orders
WHERE status='PAID'
ORDER BY created_at DESC
LIMIT 50;
```

`EXPLAIN ANALYZE` **executes the SELECT** and prints runtime stats. Do not assume output formats or options match PostgreSQL.

Common MySQL EXPLAIN indicators:

- `type` (access type).
- `possible_keys`, `key`.
- Estimated `rows`.
- `Extra` flags like `Using filesort` / `Using temporary`.
- Join order and `filtered` percentage.

`Using filesort` does not necessarily mean disk spilling; it is MySQL terminology for sorting rows outside direct index order, which uses memory or disk depending on size.

## 34. Oracle: Estimated and Actual Plans

Oracle can use:

```sql
EXPLAIN PLAN FOR
SELECT id, status, created_at
FROM purchase_orders
WHERE status='PAID'
ORDER BY created_at DESC
FETCH FIRST 50 ROWS ONLY;

SELECT *
FROM TABLE(DBMS_XPLAN.DISPLAY);
```

This is primarily an estimated plan under current EXPLAIN context. For runtime statistics of an executed cursor, Oracle offers `DBMS_XPLAN.DISPLAY_CURSOR`, subject to privileges, SQL ID/cursor availability, statistics collection, and version.

Illustrative snippet:

```sql
SELECT *
FROM TABLE(
    DBMS_XPLAN.DISPLAY_CURSOR(
        NULL, NULL, 'ALLSTATS LAST'
    )
);
```

Do not assume this automatically displays the cursor for your Hibernate query: locate the exact SQL ID/child cursor and confirm runtime statistics were collected.

Oracle terms like `TABLE ACCESS FULL`, `INDEX RANGE SCAN`, `NESTED LOOPS`, `HASH JOIN`, `BUFFER GETS`, and `A-Rows`/`E-Rows` share conceptual meaning yet must be read per Oracle documentation for your deployed version.

## 35. PostgreSQL: Index Only Scan and Heap Fetches

An index covering all query columns may enable:

```text
Index Only Scan using ix_orders_status_created
  (actual rows=50 loops=1)
  Heap Fetches: 0
```

However, a PostgreSQL `Index Only Scan` does not guarantee zero heap touches. Due to MVCC visibility checks, it may still perform heap fetches depending on the visibility map.

If `Heap Fetches` is high, index-only gains shrink. Inspect `VACUUM`/visibility map state, query projections, `INCLUDE` columns, and table write rates.

PostgreSQL covering index example:

```sql
create index ix_orders_status_created_cover
on purchase_orders (status, created_at desc, id desc)
include (total_amount);
```

This is only an **index candidate**. It does not automatically cover every entity field, and `INCLUDE` columns enlarge index size and write cost. Benchmark before deploying.

## 36. Partial Indexes: Helpful When Matched to Workload

PostgreSQL example when the system frequently queries pending orders:

```sql
create index ix_orders_pending_created
on purchase_orders (created_at desc, id desc)
where status='PENDING';
```

A partial index stores only rows matching `status='PENDING'`. It stays compact and fast when queries target that subset.

However, a `PreparedStatement` using `status=?` may behave differently when the planner chooses a generic plan and cannot prove the predicate at planning time. Thus a fast literal `PENDING` query does not guarantee Hibernate's bound query always uses the partial index.

Before adopting one, verify plans under **actual JDBC preparation mechanics and real parameter distributions**. Never hardcode status literals into queries solely to force an index when the domain needs dynamic statuses.

## 37. Functions/Casts on Indexed Columns

Query:

```sql
select *
from customers
where lower(email) = lower(?);
```

A standard index on `email` usually cannot satisfy `lower(email)` directly as desired. Depending on the DBMS, use an expression/function-based index or a pre-normalized column.

PostgreSQL example:

```sql
create index ix_customers_lower_email
on customers (lower(email));
```

Or store a normalized column before persisting, if domain rules permit.

Also watch for:

- Implicit casts from JDBC bind types.
- Database collations and case-insensitive types.
- `LIKE '%term%'` and B-tree index eligibility.
- Arithmetic/function calls on date columns.
- ORM converter mappings and enum strategies.

Never conclude "Hibernate refuses to use the index" when SQL operators, casts, or database statistics actually drive the choice.

## 38. Watch Out for Date Ranges

A business requirement:

> Find orders from November 15.

Might be written with a function:

```sql
where date(created_at) = date '2026-11-15'
```

Depending on DBMS and indexes, wrapping the column in a function can block efficient index usage or shift timezone comparison semantics.

A range predicate is usually clearer:

```sql
where created_at >= :startInclusive
  and created_at < :endExclusive
```

With `Instant` and `TIMESTAMP WITH TIME ZONE`, the application must convert business timezone boundaries accurately to UTC `Instant`s. Never treat a local calendar date as UTC midnight if business rules follow a local organization timezone.

The plan can then use an efficient range scan; verify with `EXPLAIN` without sacrificing temporal correctness.

## 39. Statistics and `ANALYZE`

Database optimizers rely on statistics:

- Row counts and table sizes.
- Column histograms / most common values.
- Correlations.
- Distinct value counts.
- Index statistics.
- Extended/multivariate statistics on supported DBMSs.

In PostgreSQL:

```sql
ANALYZE purchase_orders;
```

collects table statistics. Running `ANALYZE` in production must follow operational policies and account for overhead/locking on your DBMS/version.

### Signs Statistics Need Review

- `estimated rows=10` while `actual rows=500000`.
- Plans degrade right after a bulk import.
- One tenant has a radically different distribution from a sample tenant.
- Planner picks nested loop on huge sets.
- Sort/hash memory is severely underestimated.

Never "fix" bad row estimates by throwing more indexes at the table. Stale statistics or skewed distributions may be the real culprit.

## 40. Multi-Tenancy Affects Execution Plans

With a shared table carrying a tenant predicate:

```sql
select id, created_at
from purchase_orders
where tenant_id = ?
  and status = ?
order by created_at desc
limit 50;
```

A candidate index:

```sql
create index ix_orders_tenant_status_created
on purchase_orders (tenant_id, status, created_at desc);
```

Yet tenant A has 100 orders while tenant B has 10 million orders. Optimal plans can differ sharply between them.

With schema-per-tenant, each schema maintains separate statistics and row counts, so identical SQL produces different plans. With database-per-tenant, pools, server settings, and engine versions may also vary.

When reproducing a query:

1. Pick the **right tenant**.
2. Target the matching schema/database.
3. Verify connection role and `search_path`.
4. Ensure `EXPLAIN` does not hit the wrong schema.
5. Keep cross-tenant sensitive data out of reports.
6. Account for tenant-aware caches or Row-Level Security (RLS) if active.

Never benchmark on a 500-row schema and assume the plan holds for a 50-million-row tenant.

## 41. The Optimizer Cannot Know Business Constraints Unless Expressed in the Schema

An application knows `order_code` is unique, yet the database lacks a unique constraint. The optimizer may lack cardinality guarantees for effective join estimation.

Example:

```sql
alter table purchase_orders
add constraint uk_orders_order_code unique (order_code);
```

Constraints and indexes alter both semantics and optimizer metadata, not just performance. Never add a unique constraint unless data and business rules genuinely enforce uniqueness.

Foreign keys also protect referential integrity, while optimizer-specific effects should be verified empirically. A poor query plan sometimes stems from **missing schema constraints or statistics**, not a bad HQL operator.

## 42. Lock Waits Cannot Be Explained by Node Cost Alone

A query has a clean plan:

```text
Index Scan on purchase_orders ...
Execution Time: 2 ms
```

yet in production the request stalls for 15 seconds. Causes may include:

- Transaction waiting on row/table locks.
- Pool waiting for a connection.
- Network latency.
- Application thread queues.
- JVM GC pauses.
- Disk I/O contention.
- Replication lag or failover.
- Large slow serialization.
- APM span covering waits that `EXPLAIN` cannot reproduce.

Correlate with DBMS lock/wait views: PostgreSQL `pg_stat_activity`/`pg_locks`, SQL Server DMVs/Query Store, Oracle wait events, or MySQL Performance Schema per version and privileges.

**An execution plan describes how the DB expects/actually executed SQL during that run; it does not replace full-stack latency tracing.**

## 43. Reading Hibernate Statistics for the ORM Picture

Enable:

```properties
hibernate.generate_statistics=true
```

Spring Boot:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Example:

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();

long preparedStatements =
    statistics.getPrepareStatementCount();

long entityLoads =
    statistics.getEntityLoadCount();

long collectionFetches =
    statistics.getCollectionFetchCount();

long queryExecutions =
    statistics.getQueryExecutionCount();
```

Key imports:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
```

Hibernate Statistics APIs/semantics can vary by version. Counters typically aggregate across the `SessionFactory`, not solely the active request.

They help answer:

- How many prepared statements?
- How many entities/collections did Hibernate load?
- Is there an N+1?
- How did L2 cache hit/miss behave?
- Are query execution counts or latencies rising?

**Hibernate statistics do not replace `EXPLAIN`**, as they lack DB operator trees, row estimates, buffer reads, and sort spills.

## 44. Hibernate Query Plan Cache Differs from DB Execution Plan Cache

Hibernate can cache the **compilation/interpretation of an HQL/JPQL/Criteria query** into an SQL execution plan model. Meanwhile, the database caches SQL execution plans.

| Cache type | Where it lives | What it caches |
|---|---|---|
| Hibernate query interpretation/plan cache | JVM / Hibernate ORM | Query structure/mapping/SQL generation plan |
| JDBC PreparedStatement caching | Driver / connection pool | Prepared statement objects/handles |
| Database execution plan cache | DBMS | Optimizer plan and metadata per SQL/parameter context |
| Hibernate L2 cache | ORM / cache provider | Entity/collection state |
| Hibernate query result cache | ORM / cache provider | Query results per cache rules |

A Hibernate query plan cache hit **does not prove the database needs no SQL optimization**, nor that the DB plan is good. Similarly, an L2 hit may skip sending SQL to the DB, leaving no new plan to measure for that read.

Be explicit about which layer's "plan cache" you mean.

## 45. Never Run `EXPLAIN ANALYZE` Unconditionally on Production DML

PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
UPDATE purchase_orders
SET status='CANCELLED'
WHERE created_at < now() - interval '2 years';
```

**This executes the actual UPDATE**, even though it prints the plan instead of rows. Effects include:

- Mutating rows.
- Firing triggers.
- Generating WAL and acquiring locks.
- Invoking functions with side effects.
- Touching external systems if special triggers/extensions exist.

Wrapping in a transaction with `ROLLBACK` in a controlled environment limits data mutation, yet **rollback does not undo external side effects, sequence advances, or lock/load impact**. Never treat it as a "safe preview" in production.

For DML, inspect estimated `EXPLAIN` first, test on a production-like staging copy, and strictly govern any actual-plan measurement.

## 46. Reliable Benchmarking Process

A valid measurement compares **before and after** under equivalent conditions.

| Factor | Must control |
|---|---|
| Data volume | Production-like row counts and distributions |
| Tenant | Target tenant/schema, or small and large samples |
| Bind parameters | Multiple representative selectivity cases |
| DB version | Engine, optimizer, statistics, configuration |
| Connection | Pool/driver/session settings |
| Cache | Cold/warm cache explicitly stated |
| Concurrency | Matching session counts and throughput |
| SQL shape | Hibernate-generated SQL before/after |
| Plan | Estimated and actual `EXPLAIN` |
| ORM overhead | Query counts, hydration, GC, serialization |
| Metrics | p50/p95/p99 latency, throughput, I/O |
| Regression risk | Other queries slowed by index/schema changes |

Never decide based on a single fastest run. Run multiple repetitions, separate warm-up, and measure variance.

### Avoid Misleading Microbenchmarks

Running the same SELECT a thousand times against a tiny test database puts all pages in cache. A new index looks "faster," yet production still suffers lock waits, writes, and concurrent scans. Experiments must mirror real workloads.

## 47. Using `pg_stat_statements` to Decide Which Queries Matter

In PostgreSQL, `pg_stat_statements` (when installed and enabled) aggregates call counts, durations, rows, and I/O by normalized SQL statement.

It identifies:

- Most frequently called query shapes.
- Queries with highest cumulative execution time.
- Queries with notable mean/max latency.
- Queries with abnormal row or buffer counts.

Example query to find costly statements:

```sql
select
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    query
from pg_stat_statements
order by total_exec_time desc
limit 20;
```

Column/metric names vary slightly across PostgreSQL extension versions; verify permissions and avoid exposing raw query text/bind details. It aggregates by normalized query and does not provide individual request traces or every parameter value.

**Prioritize fixing queries driving the highest total system cost**, not solely the rarest query with the highest single-run latency.

## 48. Optimize by Hypothesis, Not Guesswork

Example after reading a plan:

```text
Query:
  WHERE status = 'PAID'
  ORDER BY created_at DESC
  LIMIT 50

Observation:
  Seq Scan ~5M rows
  Sort ~3M rows
  Execution Time ~850 ms

Hypothesis:
  Index (status, created_at DESC)
  can support filter/order and stop early.
```

Workflow:

1. Record baseline SQL + parameters.
2. Save the plan and metrics.
3. Test the index in staging.
4. Run `ANALYZE`/stats maintenance if needed.
5. Re-run `EXPLAIN` and request benchmarks.
6. Compare rows, buffer reads, sorts, and latency.
7. Measure INSERT/UPDATE overhead.
8. Check impact on other query shapes.
9. Deploy only if gains and trade-offs are acceptable.

Never change multiple variables at once—index, fetch join, data type, pagination, and Hibernate version—making it impossible to isolate what helped or regressed.

## 49. Practical Case: Query Slow Due to Sorting

**Initial code:**

```java
List<PurchaseOrder> latest = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.PAID)
    .setMaxResults(50)
    .getResultList();
```

**Illustrative SQL:**

```sql
select o.id, o.customer_id, o.created_at, o.status, o.total_amount
from purchase_orders o
where o.status=?
order by o.created_at desc
limit ?;
```

**Before plan (hypothetical):**

```text
Limit
  -> Sort
       Sort Key: created_at DESC
       Sort Method: top-N heapsort
       -> Seq Scan on purchase_orders
            Filter: status='PAID'
            Rows Removed by Filter: 800000
```

**Hypothesis:** many rows pass through filter/sort; a composite index may cut work.

```sql
create index ix_orders_status_created
on purchase_orders (status, created_at desc);
```

**After plan (hypothetical):**

```text
Limit
  -> Index Scan using ix_orders_status_created
       Index Cond: status='PAID'
```

Even when the after plan looks clean, measure actual execution time, buffer reads, query row count, and INSERT/UPDATE cost. If `status='PAID'` is too common and the query lacks a small `LIMIT`, the planner may still prefer `Seq Scan`.

## 50. Practical Case: Good Plan Yet Slow API

**Symptom:** API returning 100 orders takes 1.5 seconds.

**Main SQL:** `EXPLAIN` shows an Index Scan taking 2 ms.

**Logs:** 1 SELECT orders + 100 SELECT customers + 100 SELECT shipping addresses.

**Cause:** N+1 when the DTO mapper accesses lazy relationships.

**Remediation:**

- Identify fields the API actually needs.
- Use projections or fetch plans for required to-one associations.
- Batch fetch if a wide join is undesirable.
- Avoid fetch-joining multiple to-many collections at once.
- Test statement counts before/after.
- Inspect `EXPLAIN` on the new SQL to ensure the join plan did not degrade unacceptably.

**Lesson:** a healthy main SQL plan is only part of the picture; a **request-level SQL inventory** reveals the root cause.

## 51. Practical Case: Skewed Metrics Across Parameters

**Symptom:** `EXPLAIN` on a developer's machine uses an index, yet production is consistently slow.

**Difference:**

```text
Developer:
  status='FAILED'  (0.1% orders)

Production:
  status='PAID'    (85% orders)
```

The optimizer chooses an index for the rare value and a sequential scan for the common value. Both choices can be rational.

When both execute via `PreparedStatement`, plan caching adds generic vs custom plan effects. Test both rare and common values rather than picking only a "nice" parameter.

In multi-tenant systems, likewise compare large tenants against small tenants.

## 52. Practical Case: Count Query Dominates

Spring Data repository returning `Page`:

```java
Page<PurchaseOrder> page =
    orderRepository.findByStatus(
        OrderStatus.PAID,
        pageable
    );
```

SQL fetching 20 rows takes 3 ms; SQL `count(*)` with multiple joins takes 900 ms.

**Wrong fix:** adding an index that only optimizes the page content SQL.

**Right approach:**

- Capture both content query and count query.
- `EXPLAIN` both statements separately.
- Check whether the count SQL contains unnecessary joins.
- Consider an explicit custom `countQuery` if the repository query is complex.
- If the UI does not need total pages, consider `Slice`/cursor-based APIs.
- If exact totals are mandatory, benchmark indexes/schemas suited for counting.
- Never swap in approximate counts when the business contract requires exact totals.

## 53. Practical Case: JOIN Inflates Row Count

Entity:

```java
@Entity
public class PurchaseOrder {

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
```

Fetch join query:

```java
select distinct o
from PurchaseOrder o
join fetch o.lines
where o.status = :status
```

If each order averages 30 lines, 1,000 orders produce roughly 30,000 SQL rows before Hibernate deduplicates parent entities. The plan may show heavy join rows and sort/hash work.

Consider:

- Querying parent IDs then fetching lines in batches.
- Querying aggregate counts when the API only needs summaries rather than full lines.
- DTO projections at the appropriate line/parent granularity.
- Caching collections only when lifecycle and invalidation are well managed.
- Avoiding to-many fetch-join pagination as a way to fetch 50 SQL parents.

**Hibernate returning 1,000 entity instances does not mean the database transferred only 1,000 SQL rows.**

## 54. Practical Case: Implicit Cast in `WHERE`

Java:

```java
query.setParameter("id", idAsString);
```

If the DB column `id` is `bigint` while the query/binding introduces a cast on the column or type mismatch, optimizer/index usage can change. Hibernate's type system normally binds properly when using typed entity properties, yet native queries, custom functions, and converters can cause casts.

Steps:

1. Check actual SQL for `CAST(column AS ...)`.
2. Check JDBC bind type.
3. Verify database column type.
4. Inspect converter/enum mappings.
5. Use Java types matching the property mapping.
6. Re-run plans with properly typed parameters.
7. Never cast every field to string just to "silence errors" at the API.

A cast on a **parameter** does not necessarily defeat an index, whereas a cast/function on an **indexed column** often alters the access path. Inspect actual SQL and plans.

## 55. Index Experiments Must Flow Through Migrations

Candidate index in staging:

```sql
create index ix_orders_status_created
on purchase_orders(status, created_at desc);
```

When promoting to production:

- Author a Flyway/Liquibase migration.
- Pick index creation options suited to your DBMS and locking/downtime constraints.
- Estimate index build resource usage.
- Monitor replication lag if applicable.
- Plan rollback / drop-index scripts.
- Never rely on `hibernate.hbm2ddl.auto=update` to "auto-create indexes" as a release mechanism.
- Measure impact on writes and maintenance.

PostgreSQL offers `CREATE INDEX CONCURRENTLY`, which has special transaction rules; do not drop it into a default migration if your migration tool wraps migrations in transactions—use the tool/DBMS-supported mechanism.

## 56. Execution Plans Across Multiple Connections/Sessions

The same query can get different plans when:

- Sessions use different `search_path`.
- Transaction isolation differs.
- Database statistics change.
- DB session parameters differ.
- Queries hit primary vs read replica.
- Server versions differ.
- Temp tables exist or lack `ANALYZE`.
- JDBC `PreparedStatement`s are cached.
- Tenant schemas have differing indexes.
- Connection roles enforce Row-Level Security policies.

When capturing a plan for diagnostics, record at least:

```text
DBMS/version:
Database/schema/tenant:
Hibernate/version/Dialect:
JDBC driver:
Exact SQL:
Bind values/types (redacted):
Schema/index version:
EXPLAIN mode:
Plan output:
Execution/DB I/O metrics:
Number of SQL statements in request:
Approximate data size and concurrency:
```

This "reproduction context" prevents others from guessing why a ticket's plan differs from production.

## 57. Query Hints, Optimizer Hints, and Locking

Hibernate/JPA supports query hints, timeouts, fetch sizes, and lock modes. Some SQL Dialects also support optimizer hints. These can alter SQL, plans, or JDBC handling.

Example:

```java
query.setHint("jakarta.persistence.query.timeout", 2000);
```

A timeout hint controls timeout behavior per provider/integration; it **does not force the optimizer to pick a better plan**.

Likewise, query cache hints affect ORM caching, not the database execution plan directly.

Use optimizer-specific hints only when you understand the regression, have benchmark evidence, and verified behavior on your DBMS/version. Locking a plan with a hint may help today and backfire when data distribution shifts.

`PESSIMISTIC_WRITE` can append `FOR UPDATE` or Dialect-specific locking SQL, altering blocking behavior. Always read plans under the actual locking mode.

## 58. Slow-Query Logging in Hibernate and the Database

Some Hibernate releases can log SQL queries exceeding a time threshold (slow-query logger) via properties such as `hibernate.log_slow_query` in supported versions.

DBMSs also provide slow statement logs or query monitoring. Precision and scope differ:

- Hibernate/JDBC loggers measure JDBC execution time.
- Database metrics measure server processing/waits per their own definitions.
- APM measures end-to-end spans, potentially including network/pool time.
- User request latency includes service logic, serialization, and downstream calls.

When numbers disagree, inspect **which interval is being measured**. Never declare one source "wrong" solely because it differs from another.

Verify exact logger categories, property names, and threshold semantics for your Hibernate version before production use.

## 59. Analyzing Plans in Priority Order

When inspecting an actual plan, walk through:

1. **Total time**: planning vs execution, JDBC span, end-to-end latency.
2. **Rows/loops**: which node reads far more data than needed?
3. **Estimate errors**: where do estimated vs actual rows diverge sharply?
4. **I/O**: shared reads/hits, temp spills, logical reads.
5. **Join strategy**: high-loop nested loops, hash/sort memory, merge inputs.
6. **Sort/aggregate**: over how many rows, and does it spill to disk?
7. **Filters**: pushed into index scans or applied post-fetch?
8. **Pagination**: do `LIMIT`/`OFFSET` avoid reading excessive rows?
9. **Projection**: are unnecessary columns fetched?
10. **Concurrency**: lock waits, plan cache, and parameter sensitivity.

A strong analysis doesn't merely name every node—it states a **testable hypothesis** explaining where cost comes from and how to reduce it.

## 60. End-to-End 10-Step Workflow

```mermaid
flowchart TD
    A["Start from slow request"] --> B["Trace SQL count and query latency"]
    B --> C["Capture Hibernate-generated SQL"]
    C --> D["Capture bind types + representative values"]
    D --> E["Reproduce on target DBMS/schema/tenant"]
    E --> F["EXPLAIN estimated + actual (SELECT)"]
    F --> G["Read rows/loops/scan/join/sort/I-O"]
    G --> H{"Root cause in SQL plan or ORM?"}
    H -->|SQL plan| I["Index / statistics / query shape hypothesis"]
    H -->|ORM/query count| J["Fetch plan / projection / pagination hypothesis"]
    I --> K["Benchmark before/after"]
    J --> K
    K --> L["Regression tests + migration + monitoring"]
```

Walkthrough:

1. Locate endpoints/jobs with abnormal latency or DB load.
2. Collect all invoked SQL, counts, and timings.
3. Pick statements with the highest total cost.
4. Capture SQL text and safe bind values/types.
5. Set up an environment matching schema, tenant, and data distribution.
6. Read estimated plans, then actual plans for SELECTs.
7. Identify nodes scanning excessive rows/I/O/sorts or showing estimate errors.
8. Separate SQL optimizer issues from N+1/hydration/network issues.
9. Test one hypothesis at a time across multiple benchmark runs.
10. Roll out via reviewed migrations/configs and monitor for regressions.

## 61. Self-Guided Practice Exercise

Suppose 5 million orders exist with distribution:

```text
PAID:      4.2 million
FAILED:    30 thousand
PENDING:  770 thousand
```

The API runs two queries:

```sql
-- Query A
select id, status, created_at
from purchase_orders
where status = 'FAILED'
order by created_at desc
limit 20;

-- Query B
select id, status, created_at
from purchase_orders
where status = 'PAID'
order by created_at desc
limit 20;
```

Perform:

1. Measure `EXPLAIN (ANALYZE, BUFFERS)` for A and B on large synthetic data with matching skew.
2. Record estimated/actual rows, scan node, sort, and execution time.
3. Create candidate index `(status, created_at DESC)` in staging.
4. Re-capture both plans.
5. Measure INSERT/UPDATE throughput before and after adding the index.
6. Test via prepared statement with bind parameters.
7. Run 100 concurrent requests and observe tail latency.
8. Answer: **did the index improve overall workload, or only a rare case?**

There is no requirement that "Index Scan wins." Valid findings include Query A improving dramatically, Query B improving slightly, or the index failing to justify write maintenance cost in that workload.

## 62. Common Mistakes When Reading Plans

### "JPQL is short, so the DB must be fast"

False. Hibernate can generate many joins, subqueries, or statements due to fetch plans and mappings.

### "If an index exists, it will definitely be used"

False. The optimizer may pick `Seq Scan` for common values or when the index does not fit predicates/ordering.

### "`Cost=1000` means 1,000 ms"

False. Cost is an internal optimizer cost model unit, not a time unit.

### "`EXPLAIN` returned a plan, so the real query was measured"

Not with plain `EXPLAIN` on most DBMSs. You need an actual-plan tool like `EXPLAIN ANALYZE` or actual execution plans.

### "Query returned only 50 rows, so it only touched 50 rows"

False if large `OFFSET`, sorts, or joins/filters scanned many rows beforehand.

### "`Index Scan rows=1` means negligible work"

Check `loops`: 1 row × 100,000 loops is substantial work.

### "Every Sort uses disk"

No. Check Sort Method and disk/temp metrics.

### "MySQL `Using filesort` proves disk spill"

False. The term indicates a sorting algorithm, requiring runtime/temp-file evidence to confirm disk usage.

### "`EXPLAIN ANALYZE UPDATE` is a read-only operation"

False. It executes DML, mutating data and triggering side effects.

### "Hibernate Statistics alone is enough"

No. ORM counters do not replace DB plan nodes, row estimates, and I/O metrics.

### "Main SQL has a clean plan, so DB cannot slow the API"

False. N+1, count queries, lock waits, pool waits, or network overhead may dominate.

### "An H2 plan matches PostgreSQL"

No. Optimizers, SQL Dialects, statistics, and index methods differ.

### "One bind value represents all cases"

False under data skew and parameter-sensitive plans.

### "Performance can be fixed solely with `@BatchSize`"

False if the root cause is a huge sort/scan; conversely, indexes do not fix N+1.

## 63. Checklist Before Concluding

- Have you captured **actual Hibernate-emitted SQL**, not just JPQL?
- Do you know whether the query executes 1 or N times?
- Are there secondary count or audit queries?
- Do you have representative bind values/types with sensitive data redacted?
- Are DBMS, Dialect, schema/tenant, and driver exact?
- Did you distinguish estimated vs actual plans?
- On actual plans, did you inspect rows, loops, I/O, and sort spills?
- Did you compare estimated vs actual cardinality?
- Did you check for stale statistics or data skew?
- Did you check parameter-sensitive / generic prepared plans?
- Did you inspect locks, pool waits, and network latency?
- Did you distinguish parent entity counts from joined SQL row counts?
- Is there pagination over a to-many fetch join?
- Are excessive columns or oversized entity graphs fetched?
- Can keyset pagination replace deep `OFFSET` if semantics permit?
- Were baseline and candidate benchmarked under identical conditions?
- Was the write overhead of any new index measured?
- Was `EXPLAIN ANALYZE` avoided on production DML?
- Are there integration/performance regression tests on the target DBMS?
- Is there a migration and rollback plan for indexes/schema?
- Is post-deploy monitoring in place alongside a documented hypothesis?

## 64. Summary: Reading a Plan Means Reading Database Behavior, Not Just ORM Code

To **read query execution plans from Hibernate-generated SQL**, always separate three concerns:

**First, what did Hibernate actually do?** HQL/JPQL/Criteria pass through mappings, fetch plans, filters, pagination, and Dialect to produce SQL. SQL logs, bind traces, `StatementInspector`, JDBC proxies, and Hibernate Statistics reveal statement shapes, execution counts, bind types, and ORM cost.

**Second, how did the database execute the SQL?** `EXPLAIN`/actual plans expose access paths, join algorithms, sorting, row estimates, actual rows, loops, and I/O. Inspect plans on the **target DBMS, data, tenant, parameters, and configuration**; never extrapolate from a tiny H2 database to production.

**Third, which change actually improves the workload?** Indexes, statistics, query rewrites, projections, fetch plans, pagination, and connection/transaction tuning all carry trade-offs. N+1 requires reducing query count; massive scans/sorts require reviewing indexes/selectivity/statistics; lock/pool waits require full-stack visibility. A pretty plan alone does not prove an endpoint is fast or stable.

Summary of practical rules:

1. **Capture actual SQL and bind context before running `EXPLAIN`.**
2. **Separate estimated plans from actual plans**, remembering `ANALYZE` executes the query.
3. **Read `rows × loops`, estimate errors, buffers, and sort spills**, not merely scan node names.
4. **Never assume `Seq Scan` is bad or `Index Scan` is good** without checking selectivity and workload.
5. **Separate N+1/query-count problems from single-query plan problems.**
6. **Check count queries, collection fetch joins, `OFFSET`, and projections**, as they often dominate runtime.
7. **Understand generic/custom prepared plans and parameter skew**, especially across tenants.
8. **Cross-check DB execution time against JDBC/APM/request latency** to avoid optimizing the wrong layer.
9. **Keep bind logging controlled**, preventing PII/secret leakage.
10. **Benchmark on production-like data and preserve evidence**, shipping changes through reviewed migrations and configs.

A thorough diagnostic workflow concludes with concrete evidence: "Which SQL was slow, why did the plan process so much data, which change reduced rows/I/O/round-trips, and how did overall performance change afterward?" Once you can answer those questions, Hibernate ceases to be a query-performance "black box," and SQL tuning becomes measurable, reproducible, and verifiable.
