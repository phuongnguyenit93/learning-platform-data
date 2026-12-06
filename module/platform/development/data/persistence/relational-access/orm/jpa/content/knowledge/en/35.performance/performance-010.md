# Combining Database Indexes with Real-World JPQL Predicates

In a JPA application, a short JPQL query does not guarantee a fast database query:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId " +
    "AND o.status = :status " +
    "ORDER BY o.createdAt DESC, o.id DESC",
    PurchaseOrder.class
).setParameter("tenantId", tenantId)
 .setParameter("status", OrderStatus.PAID)
 .setMaxResults(20)
 .getResultList();
```

When a table holds millions of rows, the database must locate the right tenant, filter by status, sort chronologically, and return only the 20 latest orders. A composite index like the following may fit:

```sql
CREATE INDEX idx_order_tenant_status_created_id
ON purchase_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

However, **having an index does not guarantee the database will use it or that the query will run fast**. A JPQL query can be transformed by fetch graphs, soft-delete filters, tenant predicates, paging, and mappings. The database also picks plans based on statistics, predicate selectivity, I/O costs, and data distributions. Therefore, index design must start from **actual SQL and actual execution plans**, not just Java property names.

The lesson **"Combining Database Indexes with Real-World JPQL Predicates"**, part of the **Performance** chapter in **Data Persistence Relational Access ORM JPA**, covers:

- Reading JPQL and Criteria API queries and comparing them with provider-generated SQL.
- Analyzing equality, range, `IN`, `NULL`, `LIKE`, functions, `JOIN`, `ORDER BY`, and pagination predicates.
- Choosing single-column, composite, partial, expression, unique, and covering indexes.
- Understanding the equality-prefix-range-sort guideline and index limitations.
- Using `EXPLAIN`/`ANALYZE`, actual rows, buffer reads, and metrics for verification.
- Distinguishing index tuning from N+1 queries, over-fetching, and entity hydration cost.
- Designing migrations, benchmarks, integration tests, and regression monitoring.

Examples use Java 17+, Jakarta Persistence 3.x, and relational SQL. PostgreSQL is used for advanced index examples; MySQL, SQL Server, Oracle, or other databases have their own syntax, statistics, and optimizers. **Do not treat PostgreSQL-specific index features as part of standard JPQL/JPA.**

---

## 1. From JPQL to Data: Where Does the Index Sit?

```text
Application service
     │
     ▼
JPQL / Criteria API / Repository
     │
     ▼
JPA provider
  - Entity/property → table/column
  - Fetch graphs, joins, tenant filters
  - Bind parameters, paging, SQL dialect
     │
     ▼
JDBC query
     │
     ▼
Database query planner
  - Chooses index scan vs. table scan
  - Chooses join order/algorithm
  - Estimates row counts, sort cost
  - Handles I/O, memory, lock waits
     │
     ▼
Rows / ResultSet
     │
     ▼
JPA hydration, managed entities or DTOs
     │
     ▼
Mapper / JSON response
```

Indexes directly help the database access, filter, sort, and join rows efficiently. They **do not automatically eliminate** N+1 SQL statements emitted by the ORM, shrink a `JOIN FETCH` over two collections into a small result set, or remove the cost of instantiating 100,000 managed entities.

Before creating an index, distinguish the bottleneck.

| Symptom | What to Investigate First | Tools |
| --- | --- | --- |
| One SQL takes 800 ms yet returns 20 rows | Query plan, index, sort, locks/I/O | Actual `EXPLAIN`, slow query metrics |
| 101 SQL statements per request | N+1, fetch plan | SQL counts and tracing |
| SQL takes 20 ms yet request takes 900 ms | Result transfer/hydration/JSON/GC | JDBC timings, JVM profiler |
| Request waits 700 ms for connection | Pool/transaction/threads | Connection pool metrics |
| Page 1 is fast, page 5000 is slow | `OFFSET`, sort/index | Per-page plans, keyset benchmark |
| Only large tenants are slow | Data skew, selectivity, plan caching | Per-tenant data distribution |

**A single request can suffer multiple bottlenecks simultaneously.** Fixing SQL indexing while leaving N+1 intact may fail to cut latency as hoped.

## 2. Define a Real Query Before Optimizing

Example endpoint:

```text
GET /tenants/7/orders?status=PAID&size=20

Requirements:
- Show only Orders belonging to tenant 7
- Only status PAID
- Only non-soft-deleted Orders
- Newest orders first
- When two Orders share createdAt, use id as tie-breaker
- Return id, createdAt, status, totalAmount, customerName
```

We need to measure:

1. SQL sent by JPA, including extra `JOIN`s and filters.
2. Rows examined vs. returned by the database.
3. Execution time of each SQL statement.
4. SQL count from queries, mapping, and serialization.
5. Total request latency P50/P95/P99.
6. Order/Customer counts per tenant.
7. Existing indexes and DB statistics.
8. Table read/write workload balance.

**Do not optimize an abstract JPQL string without knowing its data contract and real load.**

## 3. Entities and Schema Used Throughout

A multi-tenant order model:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_no", nullable = false, length = 40)
    private String orderNo;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private Long version;

    protected PurchaseOrder() {}

    // Constructors, getters, business methods...
}
```

Customer:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "email", nullable = false)
    private String email;

    @Column(name = "display_name")
    private String displayName;

    protected Customer() {}
}
```

Logical schema:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    display_name VARCHAR(160)
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    order_no VARCHAR(40) NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(14,2) NOT NULL,
    deleted_at TIMESTAMP,
    version BIGINT NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(14,2) NOT NULL,
    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

The DDL above only illustrates tables and constraints. Exact auto-generated IDs, timestamps, precision, and migrations must match your real DB/dialect.

**Note:** JPQL uses Java property names `tenantId` and `createdAt`; SQL uses `tenant_id` and `created_at`. When creating indexes, always use **actual database column names**, never Java property names.

---

## 4. A Repeatable Optimization Workflow

```text
1. Pick the slow endpoint/job
          ↓
2. Capture actual SQL and bind types/parameters safely
          ↓
3. Measure SQL count + DB execution time + row counts
          ↓
4. Classify equality/range/join/sort/paging
          ↓
5. Inspect actual query plan and existing indexes
          ↓
6. Propose one or a few candidate indexes
          ↓
7. Create the index in a representative environment
          ↓
8. Measure before/after for both SELECT and INSERT/UPDATE/DELETE
          ↓
9. Test data accuracy, tenant scope, sort, and pagination
          ↓
10. Deploy migration and monitor for regressions
```

Improvements must rest on **quantitative changes**, not merely seeing the query planner mention the new index.

## 5. Read Generated SQL, Not Just JPQL

JPQL:

```java
"SELECT o FROM PurchaseOrder o WHERE o.status = :status"
```

can generate more SQL than expected due to:

- Inheritance/discriminator mappings.
- `FetchType.EAGER` on relationships.
- Tenant filters or soft-delete predicates.
- `EntityGraph`/`JOIN FETCH`.
- Pagination and sorting added by Spring Data.
- Predicates appended via Criteria API.
- SQL dialect/casts required for parameter types.
- `JOIN` clauses generated when traversing association paths.

Even `findAll()` with no explicit `JOIN` in Java can trigger extra SQL queries to load `EAGER` associations. An index on Orders will not fix 20 extra `SELECT` queries against Customers.

### Tools for Capturing SQL

You can use Hibernate SQL logging, datasource-proxy, P6Spy, JDBC tracing, APM, or DB-side slow query logs. Hibernate `Statistics` (provider-specific) exposes statement/query counts and cache hits. DB-side views like PostgreSQL `pg_stat_statements` pinpoint SQL patterns consuming the most cumulative time.

Protect parameters: never enable bind parameter logging carrying emails, tokens, PII, or payment data in production without masking and proper access controls.

## 6. A Slow Query Is Not Always Caused by Missing Indexes

Other causes include:

- Waiting on row/table locks.
- Waiting to acquire a JDBC connection.
- Database CPU/memory saturation.
- Large sorts spilling to disk.
- Slow network connections.
- Returning excessive bytes/rows.
- Heavy entity hydration and oversized persistence contexts.
- Latency compounding across N+1 SQL statements.
- Cold vs. warm cache variance.
- Large `OFFSET`.
- Prepared/generic plans ill-suited for a skewed tenant.

Create indexes only when actual plans and row counts show database access/searching/sorting is a major contributor.

---

## 7. Which Predicates Fit B-Tree Indexes?

B-trees typically suit exact lookups, range scans, and ordered reads:

| SQL Predicate | B-Tree Usability | Notes |
| --- | --- | --- |
| `column = ?` | Usually good | Depends on selectivity/data |
| `column IN (?, ?)` | Can be good | Many values may need merge/sort |
| `column >= ? AND column < ?` | Usually good | Range scan |
| `ORDER BY column LIMIT 20` | Can be good | When prefix/filter/sort align |
| `column IS NULL` | Possible | Varies by DB/index type/selectivity |
| `column LIKE 'abc%'` | Possible | Depends on collation/operator class |
| `column LIKE '%abc%'` | Standard B-tree rarely fits | Needs another search index at scale |
| `LOWER(column) = ?` | Raw-column index may not match | Expression index/collation |
| `DATE(timestamp_col) = ?` | Can lose range optimization | Often rewritten into a range |
| `column <> ?` | Often little benefit | If most rows match |

This is guidance, not a guarantee. Optimizers may choose a Seq Scan on small tables or low-selectivity filters.

## 8. Sargability: Predicates That Help the DB Target Index Ranges

A predicate friendly to a timestamp index:

```sql
WHERE created_at >= :from
  AND created_at < :to
```

A predicate often unfriendly to a raw timestamp index:

```sql
WHERE DATE(created_at) = :date
```

With the JPQL query:

```java
"WHERE FUNCTION('date', o.createdAt) = :date"
```

the provider invokes a DB function, forcing the DB either to evaluate it over many rows or rely on a matching expression index.

Replacing it with:

```java
"WHERE o.createdAt >= :from " +
"AND o.createdAt < :to"
```

is portable and typically much better suited to range indexes.

If the DB already has an expression index on `DATE(created_at)`, plans can differ; measure rather than declaring every function predicate slow.

## 9. Converting Business Dates to Half-Open Ranges

Example filtering a date in Vietnam timezone:

```java
LocalDate day = LocalDate.of(2026, 11, 15);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = day
    .atStartOfDay(zone)
    .toInstant();

Instant end = day
    .plusDays(1)
    .atStartOfDay(zone)
    .toInstant();
```

JPQL:

```java
"WHERE o.createdAt >= :start " +
"AND o.createdAt < :end"
```

With `[start, end)`, adjacent days never overlap at midnight boundaries. This also avoids error-prone `23:59:59.999` literals tied to timestamp precision.

`Instant` mapping, timezone/column types, and JDBC configuration must agree on the system's timestamp storage convention; never assume every SQL `TIMESTAMP` column defaults to UTC.

## 10. Separate Single-Column Indexes Are Not Necessarily Optimal

Suppose:

```sql
CREATE INDEX idx_orders_tenant ON purchase_orders(tenant_id);
CREATE INDEX idx_orders_status ON purchase_orders(status);
CREATE INDEX idx_orders_created ON purchase_orders(created_at);
```

Query:

```sql
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Some DBs can combine multiple indexes via bitmap/index merges, yet sorting, row fetches, and overhead remain. One properly ordered composite index is often faster for hot queries.

However, never drop existing indexes or add composite indexes purely by intuition; inspect the whole workload and plans.

---

## 11. Composite Indexes and Column Order

Candidate:

```sql
CREATE INDEX idx_orders_tenant_status_date_id
ON purchase_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

Query:

```sql
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

can benefit:

1. Fixes `tenant_id` equality.
2. Narrows `status` equality.
3. Walks rows already ordered by `created_at`/`id`.
4. Stops after 20 rows if plan, filters, and visibility allow.

In composite B-trees, leading columns carry major weight. Yet DB engines have skip-scans, bitmaps, index merges, and other paths; "leftmost prefix" is a **practical heuristic**, not an identical law across every RDBMS.

## 12. Equality Before Range/Sort: A Common Guideline

For:

```sql
WHERE tenant_id = 7
  AND status = 'PAID'
  AND created_at >= :start
  AND created_at < :end
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

the index `(tenant_id, status, created_at DESC, id DESC)` is a sensible candidate.

Pattern:

```text
Equality columns
     ↓
Range / ORDER BY column
     ↓
Tie-breaker
     ↓
Covering columns when appropriate
```

This is not an absolute formula. Ordering between two equality columns can depend on how often query variants omit one of them, selectivity, and engine behavior.

## 13. Putting Range Too Early Reduces Utility of Trailing Columns

Compare:

```sql
-- Candidate A
(tenant_id, created_at DESC, status)

-- Candidate B
(tenant_id, status, created_at DESC)
```

For `tenant_id = ? AND status = ? AND created_at >= ?`, Candidate B is usually worth testing because `status` equality narrows keys before scanning the date range.

For `tenant_id = ? ORDER BY created_at DESC` **without filtering `status`**, Candidate A may suit better.

The "best" index for query A is not necessarily best for query B. Weigh query frequency against write overhead before maintaining both indexes.

## 14. Indexing for Equality + ORDER BY

Query listing one tenant's orders:

```java
String jpql =
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId " +
    "ORDER BY o.createdAt DESC, o.id DESC";
```

Candidate:

```sql
CREATE INDEX idx_orders_tenant_created_id
ON purchase_orders (
    tenant_id,
    created_at DESC,
    id DESC
);
```

The tenant equality column precedes the two sort columns.

**Do not assume `(tenant_id, status, created_at)` covers tenant-wide ordering**, because without a fixed `status`, entries are grouped by `status` ahead of `created_at`.

## 15. Predicate Order Written in JPQL Is Not Index Order

Two JPQL/SQL filters:

```sql
WHERE tenant_id = 7 AND status = 'PAID'
```

and:

```sql
WHERE status = 'PAID' AND tenant_id = 7
```

are semantically equivalent for pure predicates. The optimizer chooses the access path; writing `tenantId` first in a JPQL string does not force the DB to "scan in that order."

What matters is **column order inside the index definition** and the actual execution plan.

## 16. Multi-Column ORDER BY and Tie-Breakers

If sorting only by:

```java
"ORDER BY o.createdAt DESC"
```

multiple Orders sharing the exact same timestamp can shift order across runs, causing duplicate or skipped rows during pagination.

Add a tie-breaker:

```java
"ORDER BY o.createdAt DESC, o.id DESC"
```

The index can include both `created_at` and `id` in matching directions.

Details of `ASC`/`DESC`, backward index scans, mixed ordering, and `NULLS FIRST`/`LAST` vary by engine. Do not reflexively create duplicate `ASC` and `DESC` indexes; check the plan because B-trees can often be scanned backward.

## 17. LIMIT/OFFSET and Index Limits

JPQL using:

```java
query.setFirstResult(200000);
query.setMaxResults(20);
```

Even with a matching index avoiding a huge sort, the database still typically must **scan and skip a vast number of index entries** before returning 20 rows.

If screens browse sequentially page by page, **keyset pagination** is worth testing.

Keyset-style SQL:

```sql
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND (
       created_at < :lastCreatedAt
       OR (
           created_at = :lastCreatedAt
           AND id < :lastId
       )
  )
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
```

Candidate index `(tenant_id, created_at DESC, id DESC)` supports both filtering and ordering. Optimizers handle `OR` predicates differently; verify the actual plan on your target DB/driver.

## 18. Writing Portable Keyset JPQL

```java
String jpql =
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId " +
    "AND (" +
    "  o.createdAt < :lastCreatedAt " +
    "  OR (" +
    "    o.createdAt = :lastCreatedAt " +
    "    AND o.id < :lastId" +
    "  )" +
    ") " +
    "ORDER BY o.createdAt DESC, o.id DESC";

List<PurchaseOrder> page = em.createQuery(
    jpql, PurchaseOrder.class
).setParameter("tenantId", tenantId)
 .setParameter("lastCreatedAt", lastCreatedAt)
 .setParameter("lastId", lastId)
 .setMaxResults(pageSize)
 .getResultList();
```

The first page needs a query without the cursor predicate. The cursor must share the exact same tenant/filter/sort scope and be protected against cross-tenant reuse. Sort columns need clean handling for nulls and concurrent updates.

Keyset does not satisfy every "jump to arbitrary page N" requirement, yet often greatly improves deep ordered browsing.

---

## 19. Unique Indexes for Exact Lookups

JPQL:

```java
PurchaseOrder order = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId " +
    "AND o.orderNo = :orderNo",
    PurchaseOrder.class
).setParameter("tenantId", tenantId)
 .setParameter("orderNo", orderNo)
 .getSingleResult();
```

If business rules mandate unique order numbers per tenant, enforce a constraint:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT uq_orders_tenant_no
UNIQUE (tenant_id, order_no);
```

Most DBs back `UNIQUE` with an index. Thus one unique key enforces data integrity while accelerating lookups. Avoid creating an extra non-unique index on the exact same columns when the unique index already covers it unless measurements justify a difference.

`getSingleResult()` does not enforce uniqueness in the database. Without a real `UNIQUE` constraint, concurrent writers can insert duplicate `orderNo` values.

## 20. Multi-Value `IN` and ORDER BY

JPQL:

```java
"WHERE o.tenantId = :tenantId " +
"AND o.status IN :statuses " +
"ORDER BY o.createdAt DESC"
```

An index `(tenant_id, status, created_at DESC)` helps look up each status, yet with multiple `statuses`, the index groups by `status` first. The DB may need to **merge or sort** to establish global `createdAt` order.

If queries select nearly all statuses and latest-first order dominates, `(tenant_id, created_at DESC, id DESC)` may fit better.

Overly long `IN` lists can also add bind-variable, planner, and SQL-text overhead and hit DB limits. Handle empty collections cleanly so you never generate unportable `IN ()` SQL.

## 21. Low Cardinality and Status Selectivity

Suppose 80% of Orders have `status = PAID`. A standalone index:

```sql
CREATE INDEX idx_orders_status
ON purchase_orders(status);
```

may rarely help `WHERE status='PAID'` since most rows match; the DB may choose a table scan.

Yet when combined with tenant equality, sorting, and `LIMIT`, a composite index `(tenant_id, status, created_at DESC, id DESC)` can still perform well.

**Selectivity is a property of predicates against real data**, not just individual columns. A status rare in tenant A may be the majority in tenant B.

## 22. Per-Tenant Data Skew

Example:

```text
Tenant A:       500 Orders
Tenant B: 8,000,000 Orders
Tenant C:    35,000 Orders
```

The same SQL and index can behave completely differently per tenant:

- Different row counts.
- Different `PAID`/`CANCELLED` ratios.
- Different Customer/Order cardinalities.
- Different planner estimates.
- Different parameter sniffing/generic plan behavior per DB.
- Partitioning/extended statistics effects.

Benchmarking only on Tenant A fails to represent Tenant B. With prepared statements, verify whether cached/generic plans work across skewed parameters.

## 23. Safe and Properly Typed Bind Parameters

Use:

```java
query.setParameter("tenantId", tenantId);
query.setParameter("status", status);
```

instead of concatenating inputs into query strings:

```java
// Avoid: SQL/JPQL injection and plan fragmentation.
String jpql =
    "SELECT o FROM PurchaseOrder o WHERE o.orderNo = '"
    + userInput + "'";
```

Binding preserves type semantics and defends against injection. Still ensure Java types match mapped property/DB column types; implicit casts around indexed columns can defeat index usage.

If SQL generates `CAST(order_no AS BIGINT) = ?` while `order_no` is `VARCHAR`, fix the type mismatch or JPQL function before adding indexes.

---

## 24. Optional Filters and the OR Trap

Convenient JPQL:

```java
"WHERE o.tenantId = :tenantId " +
"AND (:status IS NULL OR o.status = :status)"
```

Some DBs struggle to produce one optimal prepared plan serving both "status present" and "status absent." `OR` predicates can distort selectivity estimates and access paths.

You can use separate query variants or the Criteria API to emit only active predicates:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

List<Predicate> predicates = new ArrayList<>();

predicates.add(
    cb.equal(root.get("tenantId"), tenantId)
);

if (status != null) {
    predicates.add(
        cb.equal(root.get("status"), status)
    );
}

cq.where(predicates.toArray(Predicate[]::new));
cq.orderBy(
    cb.desc(root.get("createdAt")),
    cb.desc(root.get("id"))
);

List<PurchaseOrder> page = em.createQuery(cq)
    .setMaxResults(20)
    .getResultList();
```

Include matching `jakarta.persistence.criteria.*` and `java.util.*` imports.

Never assume `OR` is always slow. For hot queries, **compare SQL/plans across both parameter shapes** before deciding.

## 25. Soft Deletes and `IS NULL`

JPQL:

```java
"WHERE o.tenantId = :tenantId " +
"AND o.status = :status " +
"AND o.deletedAt IS NULL " +
"ORDER BY o.createdAt DESC, o.id DESC"
```

You could use a composite index including `deleted_at`:

```sql
CREATE INDEX idx_orders_active_filter
ON purchase_orders(
    tenant_id, deleted_at, status, created_at DESC, id DESC
);
```

Yet if most rows are undeleted, `deleted_at` has low selectivity. PostgreSQL supports partial indexes:

```sql
CREATE INDEX idx_active_orders_status_date
ON purchase_orders(
    tenant_id, status, created_at DESC, id DESC
)
WHERE deleted_at IS NULL;
```

The index tracks only active rows, cutting size and maintenance. However:

- This is PostgreSQL-specific.
- Query predicates must be explicit enough for the optimizer to prove partial-index match.
- Queries searching deleted rows cannot use this index.
- If nearly all rows are active, size savings may be modest.
- Measure query/write costs and per-tenant distribution.
- Parameterized predicates can affect implication proofs.

## 26. When Is a Partial Index Appropriate?

Often worth testing when:

- Only a small subset of rows is queried frequently.
- The filter predicate is stable, such as `deleted_at IS NULL`.
- Hot queries consistently include that exact filter.
- The database supports filtered/partial indexes with matching semantics.
- Full historical data does not need the same index for other use cases.

Never treat a partial index as a replacement for security constraints or application soft-delete filtering. If a query omits the predicate, deleted data can still be read; indexes do not govern access control.

## 27. `NULL` and Comparison Semantics

In SQL:

```sql
WHERE deleted_at IS NULL
```

differs from:

```sql
WHERE deleted_at = NULL
```

Because `NULL` obeys three-valued logic, write `IS NULL` in JPQL/SQL matching intent.

How indexes handle null keys/`IS NULL` varies by engine and index type. Even inside composite indexes, null distributions and statistics affect planner choices.

---

## 28. `LIKE` Prefix vs. Contains

Search patterns:

| Search | Predicate | Does Standard B-Tree Usually Help? |
| --- | --- | --- |
| Exact code | `code = 'ABC123'` | Yes |
| Starts-with | `code LIKE 'ABC%'` | Possible, depends on collation/operator class |
| Contains | `name LIKE '%board%'` | Usually no with default B-tree |
| Case-insensitive exact | `LOWER(email)=...` | Expression/generated column/collation |
| Case-insensitive contains | DB-specific search | Trigram/full-text/search engine |

Do not create a plain B-tree index on `productName` and assume contains search `'%term%'` is optimized.

On PostgreSQL, the `pg_trgm` extension and trigram indexes can fit contains/`ILIKE` patterns; other DBs offer their own full-text/indexing features. Account for language, accents, Unicode, and business search semantics.

## 29. `LOWER(column)` May Require an Expression Index

JPQL:

```java
"SELECT c FROM Customer c " +
"WHERE c.tenantId = :tenantId " +
"AND LOWER(c.email) = :normalizedEmail"
```

Generated SQL may be:

```sql
WHERE tenant_id = ?
  AND LOWER(email) = ?
```

An index on raw `email` does not necessarily support the expression. PostgreSQL supports:

```sql
CREATE INDEX idx_customers_tenant_lower_email
ON customers(
    tenant_id,
    LOWER(email)
);
```

If business rules require case-insensitive uniqueness:

```sql
CREATE UNIQUE INDEX uq_customers_tenant_lower_email
ON customers(
    tenant_id,
    LOWER(email)
);
```

Define canonicalization, Unicode normalization, collation, and email rules explicitly. `LOWER` alone does not resolve all multilingual equivalence subtleties. If the application normalizes differently from the DB expression index, uniqueness can diverge.

## 30. `ORDER BY LOWER(name)` Differs from `ORDER BY` Raw Column

JPQL:

```java
"ORDER BY LOWER(c.displayName)"
```

An index on raw `display_name` may not match the expression sort order. Consider expression indexes, generated sort columns, or appropriate DB collations.

However, adding an index solely to speed up sorting on a rarely visited screen may not pay off. Measure sort nodes, memory/disk spills, and query frequency.

---

## 31. Joining Customer and Searching by Email

JPQL:

```java
"SELECT o FROM PurchaseOrder o " +
"JOIN o.customer c " +
"WHERE o.tenantId = :tenantId " +
"AND c.tenantId = :tenantId " +
"AND LOWER(c.email) = :email " +
"ORDER BY o.createdAt DESC"
```

The DB may benefit from:

```sql
CREATE INDEX idx_customers_tenant_lower_email
ON customers(tenant_id, LOWER(email));

CREATE INDEX idx_orders_customer_created
ON purchase_orders(customer_id, created_at DESC);
```

Yet index selection also depends on join order:

- Find the Customer by email first, then that Customer's Orders?
- Or scan the tenant's newest Orders and probe Customer?
- Is email selective/unique?
- How many Orders does one Customer have?
- Do soft-delete/tenant filters apply on the join?
- How do `LIMIT`/`ORDER BY` steer join strategies?

Indexes on both tables can help, yet blindly "indexing every join key" is not always worth the write overhead.

## 32. Foreign Keys Do Not Automatically Create Indexes on Child Tables

```sql
FOREIGN KEY (customer_id) REFERENCES customers(id)
```

enforces referential integrity, yet **not every RDBMS automatically creates a secondary index on the child referencing column**. PostgreSQL, for instance, does not create an index on a child foreign-key column by default.

Thus `purchase_orders(customer_id)` can aid:

- Querying Orders by Customer.
- Parent-to-child joins.
- Certain referential integrity checks when deleting/updating parents.
- Avoiding table scans in matching workloads.

On small tables or rare queries, it might still be unnecessary. Let **actual plans and workloads** decide.

## 33. Ordering `tenant` and `customer` in Composite Indexes

Two candidates:

```sql
(tenant_id, customer_id, created_at DESC)
(customer_id, created_at DESC)
```

The first suits tenant-scoped queries, especially if customer IDs are unique only within a tenant or workloads filter by tenant prefix. The second can suffice when customer IDs are globally unique and queries always start from customer.

**Never drop the tenant predicate in JPQL just to fit an index**: that is a security/tenant-isolation defect. Pick indexes serving mandatory predicates rather than altering authorization scope.

## 34. `JOIN` Differs from `JOIN FETCH`

JPQL filtering by Customer:

```java
"SELECT o FROM PurchaseOrder o " +
"JOIN o.customer c " +
"WHERE c.email = :email"
```

JPQL loading Customer alongside Order:

```java
"SELECT o FROM PurchaseOrder o " +
"JOIN FETCH o.customer " +
"WHERE o.tenantId = :tenantId"
```

Both can emit a SQL `JOIN`, yet:

- `JOIN` filters using the association.
- `JOIN FETCH` asks to populate the association in the entity graph.
- `JOIN FETCH` widens selected columns and hydration work.
- To-many `JOIN FETCH` can multiply SQL rows.
- Indexes help `JOIN` locate rows, without reducing managed-entity overhead.
- A DTO projection joining `Customer.name` may fit list endpoints better.

Design indexes for SQL execution; design fetch plans for actually needed data.

## 35. Do Not Try to Cure N+1 Only with Indexes

Example:

```java
List<PurchaseOrder> orders = loadTwentyOrders();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
```

With lazy associations, this can emit 1 Order SQL + 20 Customer SQLs. Each Customer `SELECT` uses the PK index quickly, yet 21 round trips still accumulate latency.

Proper N+1 fixes:

- DTO projection joining `Customer.name`.
- Selective to-one `JOIN FETCH`.
- `EntityGraph` tailored to the use case.
- Provider-specific batch fetching.

Adding an index on Orders will not collapse 20 Customer SQLs into one.

## 36. Do Not Try to Cure Cartesian Explosions with Indexes

JPQL fetching two to-many collections:

```java
"SELECT DISTINCT o FROM PurchaseOrder o " +
"LEFT JOIN FETCH o.lines " +
"LEFT JOIN FETCH o.auditEvents"
```

If an Order has 10 Lines and 8 AuditEvents, joined SQL can return ~80 rows for one root Order. Even with great indexes on `order_id` in both child tables, row multiplication persists.

Consider split queries, batch fetching, selective DTO projections, or fetching only truly needed collections. `DISTINCT` on root entities does not stop the database from multiplying joined rows first.

---

## 37. Covering Indexes and DTO Projections

A list endpoint needing only:

```sql
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

PostgreSQL candidate:

```sql
CREATE INDEX idx_orders_summary_cover
ON purchase_orders(
    tenant_id, status, created_at DESC, id DESC
)
INCLUDE (total_amount);
```

When an index holds all columns a query needs, the optimizer **may** pick an index-only scan. However, PostgreSQL's visibility map/heap rules mean index-only scans still sometimes visit the heap.

Distinguish:

- Key columns support searching and sorting.
- `INCLUDE` columns carry extra payload to cover projections without providing search ordering.
- `INCLUDE` widens the index and increases write cost.
- Entity queries (`SELECT o`) normally need more columns than DTOs.
- DDL `INCLUDE` syntax is not portable across every database.

**Slim projections and covering indexes complement each other**, yet verify with actual plans.

## 38. `SELECT entity` vs. `SELECT DTO` Create Different Index Needs

An entity query:

```java
"SELECT o FROM PurchaseOrder o WHERE o.tenantId = :t"
```

must read all basic mapped columns and hydrate managed entities. A DTO query:

```java
"SELECT new com.example.api.OrderSummary(" +
"o.id, o.createdAt, o.totalAmount) " +
"FROM PurchaseOrder o WHERE o.tenantId = :t"
```

can read fewer columns and skips registering managed entities in the persistence context. Depending on workload, this trims network traffic, heap, and dirty checking.

However, DTOs lack JPA lifecycle and dirty checking for updates. For writes, use domain services with managed entities or bulk DML governed by clear concurrency policies.

---

## 39. Inspect Execution Plans Before Creating Indexes

PostgreSQL `SELECT` example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Inspect:

- Seq Scan, Index Scan, Index Only Scan, or Bitmap Heap Scan?
- How do `Index Cond` and `Filter` differ?
- Estimated rows vs. actual rows?
- Sort nodes, sort methods, disk spills?
- Buffers hit/read?
- Heap fetches in Index Only Scan?
- Join strategy and loop counts?
- Child node timings?
- Are far more rows scanned than the 20 returned?
- Are lock waits occurring outside the query plan?

Never see `Index Scan` and stop checking. An index scan traversing millions of entries can still be expensive.

## 40. Distinguishing `Index Cond` from `Filter`

An illustrative plan:

```text
Index Scan using idx_orders_tenant_created
  Index Cond: (tenant_id = 7)
  Filter: (status = 'PAID')
```

It may walk a tenant range and filter `status` afterward. Another candidate:

```text
Index Scan using idx_orders_tenant_status_date
  Index Cond: ((tenant_id = 7) AND (status = 'PAID'))
```

can narrow the index scan range further.

Still inspect **Rows Removed by Filter**, buffer reads, and execution time. A predicate appearing under `Filter` does not automatically mean the plan is broken; an alternative index might carry higher overall cost.

## 41. Misestimated Row Counts and Statistics

If the plan shows:

```text
Estimated rows = 100
Actual rows    = 800000
```

the optimizer misjudged cardinality. Possible reasons:

- Stale statistics.
- Per-tenant data skew.
- Correlation between tenant and status.
- Expressions lacking statistics.
- Prepared/generic plans.
- Unusual query parameters.
- Sampling/histogram limits.

Consider updating statistics (PostgreSQL `ANALYZE`), extended statistics on supporting engines, query rewrites, or index/partitioning strategies. Never force indexes blindly while estimates remain off.

## 42. Seq Scan Is Sometimes the Right Choice

If 90% of rows are `PAID`:

```sql
SELECT *
FROM purchase_orders
WHERE status = 'PAID';
```

a table scan can beat thousands of random index-to-heap lookups. On tiny tables, a sequential scan can also beat index startup overhead.

Never turn "100% Index Scans" into a performance goal. The goal is **overall latency and resource efficiency** under real workloads.

## 43. `EXPLAIN ANALYZE` Is Not Strictly Read-Only

In PostgreSQL, `EXPLAIN ANALYZE` **actually executes the statement**. For `SELECT` this is generally safe under controlled load, whereas for `UPDATE`/`DELETE`/`INSERT` it modifies real data.

Never run:

```sql
EXPLAIN ANALYZE DELETE FROM purchase_orders ...;
```

in production without understanding execution side effects. Use test/staging or approved transaction/tooling controls, noting that even rollbacks may leave external side effects or sequence increments intact.

---

## 44. Complete Example: Listing a Tenant's Paid Orders

DTO:

```java
public record OrderSummary(
    Long id,
    Instant createdAt,
    OrderStatus status,
    BigDecimal totalAmount
) {}
```

JPQL:

```java
String jpql =
    "SELECT new com.example.api.OrderSummary(" +
    "o.id, o.createdAt, o.status, o.totalAmount" +
    ") FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId " +
    "AND o.status = :status " +
    "AND o.deletedAt IS NULL " +
    "ORDER BY o.createdAt DESC, o.id DESC";

List<OrderSummary> page = em.createQuery(
    jpql, OrderSummary.class
).setParameter("tenantId", tenantId)
 .setParameter("status", OrderStatus.PAID)
 .setMaxResults(20)
 .getResultList();
```

PostgreSQL candidate index:

```sql
CREATE INDEX idx_active_orders_tenant_paid_list
ON purchase_orders(
    tenant_id,
    status,
    created_at DESC,
    id DESC
)
INCLUDE (total_amount)
WHERE deleted_at IS NULL;
```

Why?

- Tenant equality.
- Status equality.
- Partial predicate matches the active-only query.
- Sort aligns with `createdAt`/`id`.
- `INCLUDE` covers `totalAmount` for the projection.

Still, **this is only a candidate**. If 99.9% of Orders are active, partial saves little; if the provider adds another `JOIN`, the SQL plan changes; if visibility maps miss, index-only scans are not guaranteed. Measure with realistic datasets, parameters, and traffic.

## 45. When the Endpoint Omits the Status Filter

Query variant:

```java
"WHERE o.tenantId = :tenantId " +
"AND o.deletedAt IS NULL " +
"ORDER BY o.createdAt DESC, o.id DESC"
```

The status-list index puts `status` in the middle, making it less ideal for sorting across the whole tenant.

Another candidate:

```sql
CREATE INDEX idx_active_orders_tenant_date
ON purchase_orders(
    tenant_id,
    created_at DESC,
    id DESC
)
WHERE deleted_at IS NULL;
```

Should you keep both? Weigh:

- Frequency of both endpoints.
- Latency vs. SLAs.
- Index storage footprint.
- `INSERT`/`UPDATE` rates.
- Existing indexes and redundant prefixes.
- Whether dynamic/generic query plans interact cleanly.

Avoid indexing every predicate combination when only specific patterns are hot.

## 46. Finding Customer by Email Then Fetching Orders

JPQL:

```java
String jpql =
    "SELECT new com.example.api.CustomerOrderView(" +
    "o.id, o.createdAt, c.displayName) " +
    "FROM PurchaseOrder o JOIN o.customer c " +
    "WHERE o.tenantId = :tenantId " +
    "AND c.tenantId = :tenantId " +
    "AND LOWER(c.email) = :email " +
    "ORDER BY o.createdAt DESC, o.id DESC";
```

Candidates:

```sql
CREATE INDEX idx_customer_email_tenant
ON customers(tenant_id, LOWER(email));

CREATE INDEX idx_order_customer_date
ON purchase_orders(customer_id, created_at DESC, id DESC);
```

Check:

- Is email unique within a tenant?
- Does the DB use the expression index?
- Does join order start at Customer or Order?
- Are tenant filters applied cleanly on both tables?
- How many Orders per Customer?
- Does SQL include soft-delete filters?
- Does business logic require `LEFT JOIN`?
- Is the result a DTO or managed entity graph?

Never expect a JPQL constructor expression to cure a bad database join plan automatically.

## 47. Indexing for Total-Amount Ranges

JPQL:

```java
"WHERE o.tenantId = :tenantId " +
"AND o.totalAmount >= :min " +
"ORDER BY o.totalAmount DESC, o.id DESC"
```

Candidate index:

```sql
CREATE INDEX idx_order_tenant_amount_id
ON purchase_orders(
    tenant_id, total_amount DESC, id DESC
);
```

This differs from the tenant/status/date index. A single B-tree key order cannot simultaneously optimize arbitrary `ORDER BY` clauses on unrelated columns.

When two range predicates coexist (date and amount), evaluate which range is more selective or carries the critical sort, consider index combinations, or rewrite the query. Never build 15-column composite indexes trying to cover every UI filter.

## 48. Indexing for Aggregate/Count Queries

Misdirected:

```java
long count = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId",
    PurchaseOrder.class
).setParameter("tenantId", tenantId)
 .getResultList()
 .size();
```

Better:

```java
Long count = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId " +
    "AND o.status = :status",
    Long.class
).setParameter("tenantId", tenantId)
 .setParameter("status", OrderStatus.PAID)
 .getSingleResult();
```

A composite index prefix `(tenant_id, status)` can help count queries. Still, counting millions of rows carries cost depending on DB MVCC/visibility/index-only scans.

Never hydrate millions of Orders just to compute `COUNT` or `SUM` when the database can aggregate directly.

---

## 49. What Does `@Table(indexes=...)` Mean?

JPA supports metadata:

```java
@Entity
@Table(
    name = "purchase_orders",
    indexes = @Index(
        name = "idx_orders_tenant_status_created",
        columnList = "tenant_id, status, created_at"
    )
)
public class PurchaseOrder {
    // ...
}
```

However:

- `columnList` uses SQL column names.
- Metadata may be used by DDL generation; it does not alter existing production schemas by itself.
- Standard annotations cannot express all PostgreSQL partial, expression, or `INCLUDE` indexes.
- Index sort directions and dialect capabilities must be checked.
- If schemas are managed via Flyway/Liquibase, migrations are the source deployed.
- Indexes can duplicate existing PK/`UNIQUE` indexes.

**Never mistake a Java entity annotation for an index actually deployed and used in production.**

## 50. Migrations and Online Index Creation

A PostgreSQL migration:

```sql
CREATE INDEX idx_orders_tenant_status_date
ON purchase_orders(
    tenant_id, status, created_at DESC, id DESC
);
```

On large tables, evaluate:

- Build duration.
- Locking/online DDL semantics.
- CPU/I/O pressure.
- Replication/WAL volume.
- Disk space.
- Failure/retry/cleanup plans.
- Query planner statistics.
- Rolling deployments.

PostgreSQL offers `CREATE INDEX CONCURRENTLY`, which **cannot run inside a normal transaction block**; migration tooling must be configured explicitly when using it. SQL Server/MySQL have different online DDL flags and limitations.

Never roll out a massive index build during peak traffic merely because test environments created it instantaneously.

## 51. Indexes Carry Write and Storage Costs

Every extra index adds database maintenance during:

- Order `INSERT`s.
- Order `DELETE`s.
- `UPDATE`s to indexed columns.
- Status/soft-delete updates.
- Vacuum/maintenance and replication.
- Engine-specific page splits/fragmentation.

An index shaving 20 ms off a rare report while noticeably slowing hot writes may not be worth keeping.

Measure both:

- Query latency and read frequency.
- `INSERT`/`UPDATE` throughput and latency.
- Index storage size.
- Buffer cache hit ratios.
- Maintenance overhead.
- Effects on concurrent workloads.

**Index tuning optimizes the whole system, not adding as many indexes as possible.**

## 52. Redundant and Overlapping Indexes

Example:

```sql
CREATE INDEX idx_a ON purchase_orders(tenant_id);
CREATE INDEX idx_b ON purchase_orders(tenant_id, status);
CREATE INDEX idx_c ON purchase_orders(
    tenant_id, status, created_at DESC
);
```

`idx_c` shares prefixes of `idx_a`/`idx_b` and can serve similar queries. Still, do not claim `idx_a`/`idx_b` are automatically redundant: narrower indexes fit more keys per page, serve different frequencies, or reflect PK/unique semantics or engine quirks.

Before dropping:

1. Check usage metrics and actual plans.
2. Benchmark hot `SELECT` paths.
3. Verify integrity constraints and FK support.
4. Measure storage/write savings.
5. Monitor for regressions post-rollout.

Specifically, never drop a `UNIQUE` constraint solely because a non-unique composite index shares its leading columns.

## 53. Inspecting Actual Indexes in PostgreSQL

```sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE tablename = 'purchase_orders'
ORDER BY indexname;
```

Check whether each index has:

- Correct schema/table.
- Key order.
- `ASC`/`DESC` and collation.
- `INCLUDE` columns.
- Partial predicates.
- Unique flag.
- Valid status.
- No excess redundant indexes.

This is a PostgreSQL-specific catalog view; other databases have their own system catalogs.

---

## 54. Benchmarking Before and After Adding an Index

Before modifying indexes, run the exact relevant `SELECT`:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = 7
  AND status = 'PAID'
  AND deleted_at IS NULL
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Record:

- Planning/execution time.
- Actual vs. estimated rows.
- Index/table scan type.
- Buffers hit/read.
- Sort method and memory/disk spills.
- Row width and rows removed by filter.
- Query parameters and dataset size.

After the index migration, measure **the exact same SQL, parameters, and comparable data state**. Never conclude from a single run since warm caches, JIT, DB background activity, and concurrency skew numbers.

## 55. Benchmarking Across Multiple Tenants and Filter Combinations

Data setup should include:

- Small, medium, and large tenants.
- Both common and rare `PAID` ratios.
- Narrow and wide date ranges.
- Page 1 and deep pages.
- Customers with few vs. many Orders.
- Realistic soft-deleted ratios.
- Large JSON/text columns if the entity maps them.
- Rows with tied `createdAt` timestamps.
- A dataset large enough that the optimizer avoids small-table plans unlike production.

Compare cold and warm caches when appropriate, keeping DB, driver, and index versions consistent.

## 56. Testing Correctness After Rewriting JPQL

When rewriting a query to match an index better, preserve:

- Tenant scope.
- Authorization.
- Soft-delete rules.
- Exact statuses.
- Exact timezone/time boundaries.
- No duplicate/missing roots across `JOIN`s.
- Stable sort order.
- Pagination semantics.
- Null behavior.
- Concurrent update consistency.

A query can run faster yet **leak cross-tenant data** if a developer drops the tenant predicate. Never trade correctness or security for speed.

## 57. Integration Testing Result Ordering

JUnit pseudocode example:

```java
@Test
void pageHasStableOrderAndCorrectTenant() {
    seedTwoTenantsAndDuplicateTimestamps();

    List<OrderSummary> page =
        service.listPaidOrders(7L, 20);

    assertEquals(expectedIds, page.stream()
        .map(OrderSummary::id)
        .toList());

    // Verify expectedIds all belong to tenant 7
    // and contain no soft-deleted orders.
}
```

Fixtures and helpers must be wired per your actual codebase. The test's goal is proving JPQL rewrites never alter business behavior.

## 58. Should Tests Assert Specific Index Names in Plans?

A test checking:

```text
EXPLAIN ... → Index Scan using idx_xyz
```

can flake whenever:

- Dataset is small.
- DB statistics shift.
- Optimizer version updates.
- Cache/parameters vary.
- Seq Scan is genuinely cheaper.
- The planner picks another valid index.

Separate test layers:

1. Functional integration tests: assert exact data correctness.
2. SQL-count/fetch-plan tests: catch N+1 regressions.
3. Schema migration tests: verify indexes actually exist.
4. Performance benchmarks: latency/buffers/rows on representative data.
5. Plan monitoring: flag suspicious shifts rather than brittle exact plan-text failures.

Do not turn "must use index X" into the sole criterion of performance.

## 59. SQL Count Growth Tests Separate N+1 from Indexing

Seed:

```text
1 Order + 1 Customer       → 2 SQL
10 Orders + 10 Customers  → 11 SQL
30 Orders + 30 Customers  → 31 SQL
```

This signals N+1 when cache effects are isolated.

If after switching to a DTO projection:

```text
1 Order    → 1 SQL
10 Orders  → 1 SQL
30 Orders  → 1 SQL
```

it signals fetch-plan improvement. Still measure rows, bytes, latency, and heap; one giant SQL `JOIN` can perform worse than several small SQLs.

SQL-count tests do not replace inspecting actual execution plans for index selection.

---

## 60. Common Practical Mistakes

### Mistake 1: Indexing every field appearing in `WHERE`

Ignores composite column order, query shapes, and write overhead.

### Mistake 2: Assuming three single-column indexes always equal one composite index

Not true for many access patterns, especially equality + sort.

### Mistake 3: Relying on JPQL predicate order to determine index order

DB optimizers do not simply follow source-text predicate ordering.

### Mistake 4: Indexing a low-cardinality status column and expecting automatic speedups

Low selectivity often favors scans over index lookups.

### Mistake 5: Ignoring tenant data skew

A plan fast on small tenants can crawl on hot tenants.

### Mistake 6: Applying `LOWER`/`DATE`/`CAST` to indexed columns without checking plans

Functions/casts can disable raw-column indexes.

### Mistake 7: Using a B-tree for contains searches like `LIKE '%x%'`

Needs search capabilities suited to your database engine.

### Mistake 8: Using optional `OR` predicates everywhere without benchmarking

Query shapes can cause suboptimal plans; dynamic predicates are worth testing.

### Mistake 9: Omitting tie-breakers in pagination

Rows sharing identical timestamps lack deterministic order.

### Mistake 10: Adding only indexes to cure deep `OFFSET`

`OFFSET` still skips rows; evaluate keyset pagination where suitable.

### Mistake 11: Expecting a `(tenant, status, date)` index to optimize queries omitting `status`

Middle columns can prevent index-ordered tenant-wide sorting.

### Mistake 12: Assuming foreign keys auto-index child columns

Not every RDBMS creates child FK indexes automatically.

### Mistake 13: Confusing `JOIN FETCH` with index optimization

Fetch plans and indexes solve problems at different layers.

### Mistake 14: Thinking `DISTINCT` eliminates Cartesian explosions

The database may still construct and scan multiplied joined rows first.

### Mistake 15: Tuning one `SELECT` while ignoring serializer N+1

Measure the entire request, including mappers and JSON serialization.

### Mistake 16: Assuming covering indexes guarantee index-only scans

Depending on DB visibility/cost, heap fetches may still happen.

### Mistake 17: Assuming Java `@Index` means production has the index

Production schemas come from migrations.

### Mistake 18: Adding an index duplicating a unique constraint

Increases write/storage maintenance often with zero benefit.

### Mistake 19: Assuming `Seq Scan` always means the planner is wrong

Sequential scans can be optimal on tiny tables or low selectivity.

### Mistake 20: Assuming `Index Scan` always means the query is fast

An index scan walking millions of entries can still be slow.

### Mistake 21: Running `EXPLAIN ANALYZE` on DML carelessly

It executes the statement and modifies data.

### Mistake 22: Benchmarking only 100 rows

Fails to reflect 10-million-row production plans.

### Mistake 23: Benchmarking only one tenant or filter value

Misses selectivity shifts and data skew.

### Mistake 24: Skipping write-workload tests after adding new indexes

`INSERT`/`UPDATE`/`DELETE` may slow down noticeably.

### Mistake 25: Dropping tenant filters to make an index easier to use

Introduces critical security/isolation vulnerabilities.

---

## 61. Exercise 1 — Composite Index

JPQL:

```java
"WHERE o.tenantId = :t AND o.status = :s " +
"ORDER BY o.createdAt DESC, o.id DESC"
```

**Hint:** Candidate `(tenant_id, status, created_at DESC, id DESC)`. Measure plans with representative tenant/status distributions.

## 62. Exercise 2 — Omitting Status

JPQL:

```java
"WHERE o.tenantId = :t " +
"ORDER BY o.createdAt DESC"
```

**Answer:** An index placing `status` in the middle is not ideal. Inspect `(tenant_id, created_at DESC, id DESC)`.

## 63. Exercise 3 — Dates

JPQL uses `FUNCTION('date', createdAt) = :day`.

**Answer:** Try a half-open range `>= :start AND < :end` matching an index on the raw timestamp, handling timezone conversions accurately.

## 64. Exercise 4 — Unique Order Number

Rule: `orderNo` is unique per tenant.

**Answer:** DB `UNIQUE(tenant_id, order_no)`, which typically also backs exact lookups via an index on most engines.

## 65. Exercise 5 — `LIKE` Contains

`name LIKE '%book%'` on a massive table.

**Answer:** A plain B-tree rarely helps; consider DB-specific full-text, trigram, or dedicated search indexes.

## 66. Exercise 6 — `LOWER` Email

JPQL compares `LOWER(c.email) = :email`.

**Answer:** Evaluate an expression index or normalized column/collation and align canonicalization rules cleanly.

## 67. Exercise 7 — `IN` Over Multiple Statuses

Query `status IN ('PAID','SHIPPED') ORDER BY createdAt DESC`.

**Answer:** An index `(status, created_at)` may require merging/sorting across groups; test plans against real data distributions.

## 68. Exercise 8 — Child FK

`OrderLines` has FK `order_id` without an index.

**Answer:** Consider indexing `order_lines(order_id)` if frequently loading lines by order; FKs do not auto-index child tables on every DB.

## 69. Exercise 9 — N+1

20 Orders cause 20 Customer `SELECT`s.

**Answer:** This is a fetch-plan issue; use a DTO joining Customer, fetch join, or batch fetching rather than just adding indexes on Orders.

## 70. Exercise 10 — Collection Joins

An Order has 12 Lines and 10 Events; `JOIN FETCH` both.

**Answer:** Risks ~120 joined rows per Order. Indexes do not fix row multiplication.

## 71. Exercise 11 — Soft Deletes

99% of queries filter `deletedAt IS NULL`; 70% of rows are soft-deleted.

**Answer:** Partial index `WHERE deleted_at IS NULL` is worth testing on supporting DBs; measure plan, size, and write costs.

## 72. Exercise 12 — Covering

Endpoint needs only `id`, `createdAt`, `totalAmount`.

**Answer:** Indexing filter/sort keys with `INCLUDE (total_amount)` opens index-only scan opportunities on PostgreSQL, though visibility rules still apply.

## 73. Exercise 13 — Low-Selectivity Status

80% of records are `PAID`.

**Answer:** A standalone status index rarely helps; composite `(tenant, status, sort, limit)` may work well.

## 74. Exercise 14 — Deep OFFSET

Page 5,000 is slow despite an index matching the sort.

**Answer:** Keyset pagination can eliminate skip overhead when sequential browsing fits the UX.

## 75. Exercise 15 — `Index Cond` vs. `Filter`

Plan shows `Index Cond tenant_id=?` while `status` sits in `Filter` discarding many rows.

**Answer:** Consider a composite index placing `tenant` and `status` before `date`; compare actual buffers and timings.

## 76. Exercise 16 — `Seq Scan`

An index exists, yet a query retrieving 90% of the table picks `Seq Scan`.

**Answer:** Likely rational; compare runtime and cost instead of forcing index usage blindly.

## 77. Exercise 17 — Data Skew

Small tenants take 5 ms; large tenants take 800 ms.

**Answer:** Inspect per-tenant distributions, statistics, plan caching, indexes, and sort/limit behavior under heavy workloads.

## 78. Exercise 18 — Migrations

Java has `@Table(indexes=...)` yet production lacks the index.

**Answer:** Needs a proper migration, schema verification, and rollout plan. Java annotations do not create indexes on deployed production DBs.

## 79. Exercise 19 — Redundant Indexes

Table already has `UNIQUE(tenant_id, order_no)`; someone plans to add `INDEX(tenant_id, order_no)`.

**Answer:** Usually redundant; do not add without measured justification.

## 80. Exercise 20 — Safe EXPLAIN

A developer runs `EXPLAIN ANALYZE DELETE ...` on production.

**Answer:** Dangerous because it executes the DML; run only in controlled environments/procedures.

## 81. Exercise 21 — Correctness After Rewrites

A query runs faster after dropping the tenant predicate.

**Answer:** Unacceptable; breaks isolation/security. Optimizations must preserve accurate results and access control.

## 82. Exercise 22 — Performance Tests

A plan flips from `Index Scan` to `Seq Scan` after a DB upgrade while latency improves.

**Answer:** Do not assume a regression automatically; evaluate latency, buffers, and actual telemetry instead of brittle plan-text assertions.

## 83. Exercise 23 — Write Costs

A new index speeds up a rare report yet slows frequent `UPDATE`s noticeably.

**Answer:** Evaluate overall workload, consider narrower/partial indexes, read replicas, materialized views, or dropping the index.

## 84. Exercise 24 — Two-Phase Fetch

Paginating root Orders then `JOIN FETCH`ing Lines by IDs.

**Answer:** Preserve initial ID ordering (`IN` does not guarantee order), handle empty ID lists cleanly, and verify transaction consistency and cardinality.

## 85. Exercise 25 — Synthesis

List the 20 latest `PAID` Orders in a tenant, needing only id, date, Customer name, total; currently hitting Customer N+1 and scanning/sorting many rows.

**Hint:** Write a DTO projection joining Customer filtering tenant/status/soft-delete, ordering by date/id, consider `purchase_orders(tenant_id, status, created_at DESC, id DESC)` plus Customer indexes if needed; measure SQL counts, actual plans, rows/bytes, heap, and P95. Do not load Lines if unused.

---

## 86. Checklist for Designing Indexes for JPQL

Before deciding to create or retain an index:

1. Did you identify the hot endpoint/query and real inputs?
2. Do you have baseline P50/P95/P99 and call frequencies?
3. Did you separate database bottlenecks from N+1 and hydration costs?
4. Do you have the actual generated SQL?
5. Do you know bind parameter types and representative values?
6. Are tenant/soft-delete/other filters appended automatically?
7. Did you distinguish Java property names from SQL column names?
8. Did you inspect the actual execution plan?
9. Do you know estimated vs. actual rows and buffer reads?
10. Do you know whether the query sorts, spills to disk, or waits on locks?
11. Which predicates are equality checks?
12. Which predicates are range checks?
13. Are there large `IN` lists?
14. Are there optional `OR` predicates?
15. Are there functions/casts wrapping indexed columns?
16. Is `LIKE` prefix-only or contains?
17. Are there `NULL`/soft-delete predicates?
18. Is tenant/status data skewed?
19. Does `ORDER BY` include a stable tie-breaker?
20. Is `OFFSET` too deep?
21. Does composite key order align with equality prefix and sort?
22. Are there existing overlapping PK/`UNIQUE`/other indexes?
23. Do child FK columns need indexes?
24. Do `JOIN` queries have indexes on the selective/target side?
25. Is there an N+1 requiring fetch-plan fixes?
26. Is `JOIN FETCH` over collections multiplying rows?
27. Can an entity query become a DTO projection?
28. Is a covering/index-only scan genuinely beneficial?
29. Does the DB support partial/expression indexes?
30. Do partial predicates match actual generated SQL?
31. Are collation/timezone/Unicode rules aligned?
32. Are there prepared/generic plan caching pitfalls?
33. Do benchmarks test small, medium, and large tenants?
34. Do tests cover narrow vs. wide date ranges and varied statuses?
35. Are dataset size, indexes, and statistics production-like?
36. Did you measure both cold and warm caches?
37. Did you factor in `INSERT`/`UPDATE`/`DELETE` write overhead?
38. Did you factor in disk, maintenance, and replication costs?
39. Is the index tracked inside managed schema migrations?
40. Is there an online creation, locking, and rollback plan?
41. Did you verify the deployed index in DB catalogs?
42. Did you test tenant isolation and authorization?
43. Did you test sort stability, paging, and `NULL` semantics?
44. Are benchmarks decoupled from brittle plan-text assertions?
45. Did you re-measure end-to-end API latency after adding the index?

This checklist helps engineering teams pick **fewer indexes with clear measured impact**, rather than indexing every single line of JPQL conditions.

## Conclusion

**Effective database indexing for JPQL begins with executed SQL and real workloads, not entity annotations or Java property names.**

Core takeaways:

- Capture generated SQL, bind types, actual execution plans, and row counts before picking indexes.
- For composite B-trees, equality prefixes before ranges/sorts are strong candidates; still inspect predicate variants, data skew, and optimizer plans.
- `IN`, `IS NULL`, `LIKE`, functions like `LOWER`/`DATE`, `ORDER BY`, and pagination alter index usability.
- Rewriting timestamp filters as half-open ranges keeps date boundaries exact while preserving index range scans.
- Unique indexes serve integrity and lookups; partial/expression/covering indexes solve specific problems and carry RDBMS dependencies.
- FK and `JOIN` indexing must consider both sides of the plan; N+1 and Cartesian explosions are **fetch-plan issues**, unfixable by indexes alone.
- `@Table(indexes=...)` is mapping metadata, not proof an index exists in production; use migrations and catalog verification.
- Indexes can speed reads while costing writes, storage, and maintenance; benchmark the whole workload.
- Query optimizations must never alter results, tenant isolation, transaction semantics, or pagination correctness.

Remember the workflow: **JPQL → actual SQL → predicates and actual plan → candidate index → before/after benchmarks → correctness tests → controlled migration**. Following this workflow turns indexing into evidence-based engineering rather than guesswork configuration.
