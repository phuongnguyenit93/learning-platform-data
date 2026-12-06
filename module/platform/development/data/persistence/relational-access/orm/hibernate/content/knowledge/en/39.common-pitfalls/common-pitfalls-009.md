# Fetch Joining Multiple Collections Without Measuring Row Multiplication

Hibernate allows loading associations alongside the root entity using JPQL/HQL fetch joins. This technique is very useful for avoiding N+1 queries: instead of loading a list of orders and then running another SELECT per collection, the application can retrieve the orders and collection in a single SQL statement.

The problem arises when a single query fetch-joins **multiple to-many associations simultaneously**. Each collection can contain multiple elements per root entity. When collections are JOINed in the same result set, the SQL row count can grow as the product of their cardinalities. A screen needing 100 orders, 800 order lines, 300 payments, and 400 tags can cause the database to return thousands of rows repeating order data and related elements.

This performance pitfall is hard to spot if you look only at SQL statement count. A single SQL statement can produce an enormous result set, transfer massive amounts of data over the network, and force Hibernate to process vast numbers of rows just to assemble a much smaller object graph.

This lesson belongs to the **Common Pitfalls** chapter of Data Persistence Relational Access ORM Hibernate. The goal is to understand when fetch-joining multiple collections multiplies row counts, how to measure actual cardinality, and how to choose a fetch plan that keeps the N+1 avoidance benefit without causing unintended Cartesian multiplication.

---

## 1. What Problem Does Fetch Join Solve?

Suppose there are two entities:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;
}
~~~

If loading 100 orders and then accessing the `lines` collection:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    int count = order.getLines().size();
}
~~~

With default lazy loading, the application may emit:

~~~text
1 SELECT purchase_orders
100 SELECT order_lines WHERE order_id = ?
------------------------------------------
101 SQL statements
~~~

This is an N+1 pattern. Fetch-joining one collection can solve it:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    order by o.id
    """, PurchaseOrder.class)
    .getResultList();
~~~

Conceptual SQL:

~~~sql
SELECT o.id, ..., l.id, ...
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
ORDER BY o.id;
~~~

Instead of one query for orders and many queries for lines, the database executes a single join and returns a result set containing orders alongside line data.

**Fetch-joining a single collection is often a reasonable choice when element counts and returned data volume are bounded.** That does not mean fetch-joining more associations is better.

## 2. Why Do Multiple Collections Multiply Row Counts?

Suppose the `Order` entity has three independent collections:

~~~java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@OneToMany(mappedBy = "order")
private List<Payment> payments;

@ManyToMany
@JoinTable(name = "order_tags")
private Set<Tag> tags;
~~~

A query fetching all simultaneously:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    left join fetch o.payments
    left join fetch o.tags
    where o.organizationId = :organizationId
    """, PurchaseOrder.class)
    .setParameter("organizationId", organizationId)
    .getResultList();
~~~

Conceptual join SQL:

~~~sql
SELECT o.*, l.*, p.*, t.*
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN payments p ON p.order_id = o.id
LEFT JOIN order_tags ot ON ot.order_id = o.id
LEFT JOIN tags t ON t.id = ot.tag_id
WHERE o.organization_id = ?;
~~~

For a single order with 8 lines, 3 payments, and 4 tags, the SQL join can generate:

\[
8 \times 3 \times 4 = 96
\]

rows for **one order**.

Each row carries the order columns, one line, one payment, and one tag. Hibernate must read all these rows and assemble them into an object graph containing 1 order, 8 lines, 3 payments, and 4 tags.

### 2.1. Estimation Formula

For the \(i\)-th root entity, suppose \(k\) collections are `LEFT JOIN FETCH`ed. Let \(c_{ij}\) be the element count of the \(j\)-th collection on root \(i\).

Approximate joined row count:

\[
R_i \approx \prod_{j=1}^{k}\max(1,c_{ij})
\]

Total rows:

\[
R \approx \sum_{i=1}^{N}
\prod_{j=1}^{k}\max(1,c_{ij})
\]

Using `max(1, c)` accounts for `LEFT JOIN` still producing at least one row for the root when a collection is empty. This is an estimation model for independent joins; predicates, association filters, duplicate link rows, and dependent relationships can shift actual cardinality.

### 2.2. Quantitative Example

Suppose there are 100 orders, and on average each order has:

| Collection | Average element count |
| --- | ---: |
| Lines | 8 |
| Payments | 3 |
| Tags | 4 |

If all collections are non-empty, estimated joined rows:

\[
100 \times 8 \times 3 \times 4 = 9.600
\]

Whereas the approximate count of distinct business objects is only:

- 100 orders.
- 800 lines.
- 300 payments.
- 400 tags.

In total, 1,600 distinct entity instances, yet the result set has 9,600 rows. Columns are duplicated across every line-payment-tag combination.

If a single order has 20 lines, 8 payments, and 12 tags, that single order alone can produce:

\[
20 \times 8 \times 12 = 1.920
\]

rows.

**Average cardinality can hide a few very large parents.** When investigating, measure median, p95, p99, and maximum element counts per collection per root, not just table-wide averages.

### 2.3. Empty Collections Still Produce Rows

With `LEFT JOIN`, an order without payments still appears. In the estimation, an empty collection counts as a branch with one null-extended row:

~~~text
Order A: lines=8, payments=0, tags=4
Rows ≈ 8 × max(1,0) × 4 = 32
~~~

Using `INNER JOIN FETCH` instead of `LEFT JOIN FETCH` can exclude roots that lack a matching association. That is a difference in data semantics, not just a performance tweak.

## 3. Visualizing Cartesian Multiplication

~~~mermaid
flowchart TD
    O["Order #42"] --> L["8 lines"]
    O --> P["3 payments"]
    O --> T["4 tags"]
    L --> X["SQL join creates combinations"]
    P --> X
    T --> X
    X --> R["8 × 3 × 4 = 96 rows"]
    R --> H["Hibernate assembles object graph"]
    H --> G["1 Order + 8 Lines + 3 Payments + 4 Tags"]
~~~

The join does not create 96 business orders. It creates 96 **combinations of joined rows** to represent three collections at the same time.

That is why the row count in the SQL result set and the entity instance count in the persistence context are two very different quantities.

## 4. Distinguishing To-One and To-Many Fetch Joins

Not every fetch join multiplies rows.

### 4.1. To-One Associations

Example:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToOne(fetch = FetchType.LAZY)
private ShippingAddress shippingAddress;
~~~

Each order references at most one customer and one shipping address per mapping cardinality. Joining these to-one associations usually does not multiply rows by child counts.

Fetching one collection alongside several to-one associations generally keeps the row count close to that single collection fetch, although column count and per-row payload size grow.

### 4.2. To-Many Associations

~~~java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@ManyToMany
private Set<Tag> tags;
~~~

Each root can have many rows on the collection side. Each new to-many join can multiply the existing rows.

### 4.3. Comparison Table

| Fetch pattern | Typical row count impact |
| --- | --- |
| One root + multiple to-one | Usually keeps one row per root if joins do not introduce extra duplicates beyond mapping |
| Root + one to-many | Scales with collection element count |
| Root + two to-many | Scales with the product of the two collections' cardinalities |
| Root + three to-many | Scales with the product of all three collections' cardinalities |
| One to-many + multiple to-one on root/child | Does not necessarily multiply rows further, yet increases payload/columns |
| Multiple dependent to-many | Can still grow sharply; measure actual SQL |

Note: data violating constraints, join tables with duplicate links, or custom join predicates can generate more rows than the object model's cardinality expects.

## 5. One SQL Query Can Be Worse Than Several Small Queries

Suppose there are 100 orders, averaging 8 lines and 3 payments.

### Option A: one query fetching both collections

~~~sql
SELECT o.*, l.*, p.*
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN payments p ON p.order_id = o.id
WHERE o.organization_id = ?;
~~~

Estimated 100 × 8 × 3 = 2,400 rows.

### Option B: three separate queries

~~~sql
SELECT o.*
FROM purchase_orders o
WHERE o.organization_id = ?;

SELECT l.*
FROM order_lines l
JOIN purchase_orders o ON o.id = l.order_id
WHERE o.organization_id = ?;

SELECT p.*
FROM payments p
JOIN purchase_orders o ON o.id = p.order_id
WHERE o.organization_id = ?;
~~~

Approximate rows transferred:

~~~text
100 orders + 800 lines + 300 payments = 1,200 rows
~~~

Option B incurs three round-trips instead of one, yet transfers roughly half as many rows in this example. With low RTT and large payloads, three queries can outperform a huge join query. With very high RTT, consider batching or another fetch plan.

**The goal is not minimizing SQL count at all costs. The goal is optimizing total cost: round-trips + database work + bytes transferred + hydration + memory.**

## 6. Costs of Row Multiplication

### 6.1. Database Execution

The database must execute joins, materialize combinations, handle sorts/distinct if present, and read required columns. The query planner may choose hash join, nested loop, or merge join depending on statistics and indexes.

### 6.2. Network Transfer

Each joined row repeats columns of the root and other associations. If the root has wide text/JSON columns, payload expands noticeably even though the application only needs one copy of the root object.

### 6.3. JDBC Processing

The driver must decode every row, translate protocol messages, and feed the `ResultSet` to Hibernate. A result set of hundreds of thousands of rows creates overhead even when the database execution plan looks fast.

### 6.4. Hibernate Hydration and Collection Assembly

Hibernate must read every row, resolve entity identities, reuse entity instances in the persistence context, recognize already-seen collection elements, and construct association state. Row duplication increases processing work.

### 6.5. Memory and Garbage Collection

The persistence context may retain entity/collection state; query results may hold root references; drivers may buffer rows depending on fetch mode. Large payloads also add allocation and GC pressure.

### 6.6. One SQL Statement Does Not Mean Little Work

Statement count is a necessary metric for catching N+1, yet insufficient for evaluating a fetch plan. You must also measure row counts, bytes, unique roots, unique children, and processing time at every tier.

## 7. Why Does DISTINCT Not Eliminate Row Explosion?

A query is often written as:

~~~jpql
select distinct o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
~~~

The SQL rows contain distinct column combinations:

~~~text
order_id | line_id | payment_id
---------+---------+-----------
42       | 1       | 10
42       | 1       | 11
42       | 2       | 10
42       | 2       | 11
~~~

These rows differ because `line_id`/`payment_id` differ. SQL `DISTINCT` cannot collapse them into a single row while still carrying all child data needed by Hibernate to hydrate both collections.

Hibernate can deduplicate root entity references when constructing entity query results. Deduplication behavior differs across Hibernate generations; Hibernate 6 automatically deduplicates root entity results from join fetches in many cases, whereas legacy code often included JPQL `DISTINCT`. However, deduplicating root objects **does not eliminate the rows the database already returned and Hibernate already had to read**.

Therefore:

- `DISTINCT` can keep the returned root entity list free of duplicates.
- `DISTINCT` does not solve Cartesian multiplication.
- `DISTINCT` can force the database to perform extra sorting/hashing depending on SQL and plan.
- `DISTINCT` should not be used as a bandage for an overly broad fetch plan.

Inspect actual SQL and Hibernate version behavior rather than assuming `DISTINCT` has the same effect at every layer.

## 8. MultipleBagFetchException

Hibernate can throw:

~~~text
org.hibernate.loader.MultipleBagFetchException:
cannot simultaneously fetch multiple bags
~~~

This error typically appears when a query tries to fetch-join multiple associations mapped by Hibernate with bag semantics simultaneously.

### 8.1. What Is a Bag?

A `List` without `@OrderColumn` is typically treated by Hibernate as a bag: an unordered collection that can contain duplicate elements and stores no persistent index position. This differs semantically from an indexed list.

Example:

~~~java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@OneToMany(mappedBy = "order")
private List<Payment> payments;
~~~

Both can be bag roles. Fetch-joining both simultaneously can be rejected by Hibernate because it cannot safely assemble multiple bags that way.

### 8.2. Does Switching List to Set Solve It?

Changing `List` to `Set` can avoid `MultipleBagFetchException` in some cases because the collections no longer have bag semantics. However, SQL still generates multiplied rows. If an order has 8 lines and 3 payments, joining both collections still returns 24 rows.

Furthermore, `Set` changes semantics:

- Disallows duplicate elements per `equals`/`hashCode`.
- Does not guarantee ordering like `List`.
- Requires stable `equals`/`hashCode` design across the entity lifecycle.
- Can alter API/domain behavior.

**Do not change `List` to `Set` just to silence the exception.** First decide the collection semantics that fit the business domain; then design a fetch plan to control cardinality.

### 8.3. Does Adding @OrderColumn Solve It?

`@OrderColumn` turns a `List` into an indexed list per mapping and can lift the bag-fetch restriction. However, it does not eliminate Cartesian multiplication. Joining multiple to-many collections simultaneously still multiplies row counts.

Use `@OrderColumn` when element position is domain data that must be persisted, not as a performance trick.

## 9. Pagination Combined with Collection Fetch Join

Another common mistake:

~~~java
List<PurchaseOrder> page = entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
~~~

If the database applies `LIMIT 50` directly to joined rows, it can slice right through an order's collection and return incomplete lines. Hibernate must honor pagination semantics on root entities, so with a collection fetch join it often has to paginate in memory or emit a warning.

### 9.1. Consequences

- The database may return all matching joined rows.
- Hibernate hydrates large amounts of data before slicing root pages.
- P95/P99 latency spikes as roots and collections grow.
- Application memory usage increases.
- Root pagination results look right while performance is poor.

### 9.2. Fail-Fast Configuration

In Hibernate, you can configure:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

When the application inadvertently combines pagination with a collection fetch, this setting forces an early failure instead of silently paginating in memory. Verify the exact property name against your project's Hibernate version.

### 9.3. Do Not Confuse Root Pagination with Child Pagination

If a page needs 50 orders, `LIMIT 50` on joined rows does not equal 50 orders. One order with 20 lines occupies 20 rows. Pagination must be determined on root IDs first.

## 10. Measure Row Counts Before Choosing a Fetch Plan

Do not decide solely from SQL text or statement count. Measure at least:

- Root row count.
- Unique root ID count.
- Unique element count of each collection.
- Total joined result rows.
- Rows per root, especially p95/p99/max.
- Bytes returned if telemetry is available.
- Database execution time and buffers.
- JDBC/client-observed time.
- Hibernate entity/collection load counts.
- Peak heap/allocation for heavy workloads.

### 10.1. Counting Rows of a Joined Query

With the example schema:

~~~sql
SELECT COUNT(*) AS joined_rows
FROM purchase_orders o
LEFT JOIN order_lines l
    ON l.order_id = o.id
LEFT JOIN payments p
    ON p.order_id = o.id
LEFT JOIN order_tag_links ot
    ON ot.order_id = o.id
LEFT JOIN tags t
    ON t.id = ot.tag_id
WHERE o.organization_id = :organization_id;
~~~

Count unique roots:

~~~sql
SELECT COUNT(DISTINCT o.id) AS unique_orders
FROM purchase_orders o
WHERE o.organization_id = :organization_id;
~~~

Count unique children per separate collection:

~~~sql
SELECT COUNT(*)
FROM order_lines l
JOIN purchase_orders o ON o.id = l.order_id
WHERE o.organization_id = :organization_id;
~~~

Do the same for `payments` and `tags`. Compare `joined_rows` against unique root/child counts to observe the multiplication factor.

### 10.2. Estimating Cardinality Before Running Large Queries

PostgreSQL example:

~~~sql
SELECT
    percentile_cont(0.50) WITHIN GROUP (ORDER BY line_count) AS p50,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY line_count) AS p95,
    percentile_cont(0.99) WITHIN GROUP (ORDER BY line_count) AS p99,
    MAX(line_count) AS max_lines
FROM (
    SELECT o.id, COUNT(l.id) AS line_count
    FROM purchase_orders o
    LEFT JOIN order_lines l ON l.order_id = o.id
    WHERE o.organization_id = :organization_id
    GROUP BY o.id
) x;
~~~

On other databases, use equivalent percentile/analytic functions or export distributions to compute them. Measuring each collection individually is step one; then measure the actual joined query because cardinalities can be correlated.

### 10.3. Averages Are Not Enough

Suppose 99 orders have 2 lines while one order has 2,000 lines. The average looks acceptable, yet a request containing that outlier order still returns an enormous payload.

If multiple collections' cardinalities are correlated (for example, large orders tend to have both many payments and many tags), the product of averages can underestimate tail rows. Measure across real roots and inspect the per-root row distribution.

## 11. Using EXPLAIN to Understand Database Work

In PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, l.id, p.id, t.id
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN payments p ON p.order_id = o.id
LEFT JOIN order_tag_links ot ON ot.order_id = o.id
LEFT JOIN tags t ON t.id = ot.tag_id
WHERE o.organization_id = 'org-42';
~~~

Inspect actual rows at join nodes, loops and rows per loop, join algorithms, shared buffer hits/reads, sort/hash memory and spills, execution time, and estimated vs. actual rows.

### 11.1. Actual Rows at a Node Can Be Multiplied by Loops

In `EXPLAIN`, a node may execute across multiple loops. When reading output, understand that actual rows represent the average row count per loop in certain formats/versions; total work must factor in loops. Do not read one number while ignoring nested-loop repetition.

### 11.2. EXPLAIN ANALYZE Executes the Query

For large SELECTs, it still consumes real resources. Do not run a query generating millions of rows against peak-hour production just to measure. Use staging/representative data or safe bounds; plain `EXPLAIN` without `ANALYZE` yields an estimated plan cheaply, though without actual rows/times.

### 11.3. Plans Do Not Measure Full Java Cost

Database execution time excludes full JDBC decoding, network transfer, Hibernate hydration, and serialization. Compare server plans against client-observed query duration and request duration.

## 12. Measuring at the JDBC/Hibernate Layer

### 12.1. Hibernate Statistics Are Helpful, Yet Do Not Replace a Row Counter

You can enable:

~~~properties
hibernate.generate_statistics=true
~~~

Read counters such as:

~~~java
Statistics statistics = sessionFactory.getStatistics();

long queryExecutions = statistics.getQueryExecutionCount();
long entityLoads = statistics.getEntityLoadCount();
long entityFetches = statistics.getEntityFetchCount();
long collectionFetches = statistics.getCollectionFetchCount();
long collectionLoads = statistics.getCollectionLoadCount();
long preparedStatements = statistics.getPrepareStatementCount();
~~~

These numbers clarify query counts and Hibernate entity/collection loads. They **do not directly report how many JDBC rows were read**. Statistics are typically `SessionFactory`-scoped, so counters can be polluted by concurrent requests.

### 12.2. JDBC Proxies or Instrumentation

To measure `ResultSet` rows, use JDBC instrumentation/a `DataSource` proxy capable of counting how many times `ResultSet.next()` returns `true`, or a custom wrapper in tests. Record alongside SQL fingerprints and request/trace context.

A measurement record should capture:

~~~text
request_id
sql_fingerprint
execute_elapsed_ms
result_rows_read
result_bytes (if provided by driver/telemetry)
database_server_time (if available)
~~~

Do not log sensitive raw bind values. Ensure instrumentation adds negligible overhead and does not flood production logs.

### 12.3. SQL Logs Show Only Query Shape

Hibernate SQL `DEBUG` shows which joins were generated, yet a SQL line does not say whether the result set had 200 rows or 2 million rows. Combine SQL logging with row counters, DB plans, and traces.

### 12.4. Trace Spans

A trace can show a very long JDBC span without explaining row counts. If instrumentation exposes rows-fetched/returned attributes, use them; otherwise add safe metrics at the JDBC boundary. Avoid placing high-cardinality parent IDs or tenant IDs in metric labels.

## 13. Fetch Join One Collection, Batch Fetch the Rest

This is often a well-balanced approach.

Suppose you need orders with lines, payments, and tags. Fetch-join `lines` (the primary collection) and leave the other two lazy with batch fetching:

~~~java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    @BatchSize(size = 32)
    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<Payment> payments = new ArrayList<>();

    @BatchSize(size = 32)
    @ManyToMany(fetch = FetchType.LAZY)
    private Set<Tag> tags = new HashSet<>();
}
~~~

Query:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    where o.organizationId = :organizationId
    order by o.id
    """, PurchaseOrder.class)
    .setParameter("organizationId", organizationId)
    .getResultList();
~~~

When code accesses `payments`/`tags`, Hibernate can group multiple collection owners into SELECTs per batch size instead of one query per order.

### 13.1. default_batch_fetch_size

You can configure a default batch fetch size:

~~~properties
hibernate.default_batch_fetch_size=32
~~~

Or use `@BatchSize` on specific associations/entities. Appropriate batch sizes depend on DB parameter limits, owner counts, drivers, and workloads.

### 13.2. Batch Fetch Is Not One Giant Collection Fetch Join

Batch fetching typically issues queries shaped like:

~~~sql
SELECT ...
FROM payments
WHERE order_id IN (?, ?, ?, ...);
~~~

Rows scale with the total payment elements for a group of orders, not the product `payments × lines` within the same result set.

### 13.3. Evaluate Query Count After Batching

Batch fetching can emit a few queries instead of one. Measure batch counts, `IN` placeholder counts, total rows, total bytes, latency, DB parameter limits, and memory. Do not pick an oversized batch size without measuring.

## 14. Using SUBSELECT Fetching for Certain Collections

Hibernate has `FetchMode.SUBSELECT`:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines;
~~~

When a collection is initialized for one owner within a group of entities loaded by an eligible query, Hibernate can load the collection for that entire group of owners using one secondary query with a subselect instead of one query per owner.

### 14.1. When Is It Useful?

- A query loads a group of parents.
- Most parents in the group will need the same collection.
- You want to avoid N+1 without joining all collections in a single result set.
- Collection cardinality is manageable.

### 14.2. Limitations

- It is Hibernate-specific behavior.
- The secondary query may load collections for more owners than code actually accesses.
- Scope depends on query/`Session` state.
- Not optimal for every pagination/query shape.
- Requires verifying actual SQL and transaction/session lifetimes.

`SUBSELECT` still transfers child rows, yet does not multiply them by rows of other collections inside the same joined result set.

## 15. Splitting into Separate Queries in the Same Persistence Context

A straightforward strategy:

1. Query root entities.
2. Query fetch the first collection.
3. Query fetch the second collection.
4. Keep root entities in the same persistence context so Hibernate wires associations onto the same managed instances.

Example:

~~~java
@Transactional(readOnly = true)
public List<PurchaseOrder> loadOrderGraph(String organizationId) {
    List<PurchaseOrder> orders = entityManager.createQuery("""
        select o
        from PurchaseOrder o
        where o.organizationId = :organizationId
        order by o.createdAt desc, o.id desc
        """, PurchaseOrder.class)
        .setParameter("organizationId", organizationId)
        .getResultList();

    if (orders.isEmpty()) {
        return orders;
    }

    List<Long> ids = orders.stream()
        .map(PurchaseOrder::getId)
        .toList();

    entityManager.createQuery("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.lines
        where o.id in :ids
        """, PurchaseOrder.class)
        .setParameter("ids", ids)
        .getResultList();

    entityManager.createQuery("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.payments
        where o.id in :ids
        """, PurchaseOrder.class)
        .setParameter("ids", ids)
        .getResultList();

    return orders;
}
~~~

The example assumes each fetch query joins only one collection. Because root objects are already managed, subsequent queries initialize collections on the same instances in the persistence context.

### 15.1. Root Ordering Can Change

`IN (:ids)` queries do not guarantee preserving the original ID order. Keep the first root list as the returned list, or re-sort explicitly by the chosen sort key.

### 15.2. IN List Size Limits

If a page contains thousands of IDs, an overly long `IN` list can exceed database/driver limits or yield poor query plans. Chunk the list or use batch fetching. Different databases have different parameter limits.

### 15.3. Consistency Between Queries

Multiple queries within the same transaction do not automatically share the same snapshot at every isolation level. Under `READ COMMITTED`, each statement can observe a different snapshot depending on the database. If the graph needs a consistent snapshot, choose appropriate isolation/transaction semantics and evaluate the cost.

### 15.4. Watch Filters and Tenant Predicates

The second fetch query must keep all required security/data-scope conditions. Never assume that having an ID list from the first query lets subsequent queries drop tenant/business constraints arbitrarily. IDs and persistence contexts must belong to the proper transaction/tenant.

## 16. Two-Phase Pagination: Root IDs First, Collections Afterward

When an endpoint returns a page of orders and needs one or more collections, do not apply pagination directly on a collection fetch join.

### Phase 1: fetch paginated root IDs

~~~java
List<Long> ids = entityManager.createQuery("""
    select o.id
    from PurchaseOrder o
    where o.organizationId = :organizationId
      and o.status = :status
    order by o.createdAt desc, o.id desc
    """, Long.class)
    .setParameter("organizationId", organizationId)
    .setParameter("status", OrderStatus.OPEN)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

### Phase 2: load roots and one collection

~~~java
List<PurchaseOrder> fetched = entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    where o.id in :ids
    """, PurchaseOrder.class)
    .setParameter("ids", ids)
    .getResultList();
~~~

### Phase 3: load additional collections via separate queries or batches

~~~java
entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.payments
    where o.id in :ids
    """, PurchaseOrder.class)
    .setParameter("ids", ids)
    .getResultList();
~~~

Preserve ID order:

~~~java
Map<Long, PurchaseOrder> byId = fetched.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
~~~

### 16.1. Beware of Roots Being Deleted Between Phases

If transaction isolation does not hold a stable snapshot, a root can be deleted or change state between the ID query and fetch query. Decide semantics: skip missing roots, retry, or use stronger isolation.

### 16.2. Page Totals and Sort Stability

If the API needs a total count, run a dedicated count query. Sorting must include a stable tie-breaker like `createdAt, id`; sorting solely on non-unique timestamps makes page boundaries unstable.

## 17. DTO Projections for Read APIs

If a screen only displays summaries, loading the entire entity graph is unnecessary.

~~~java
public record OrderSummary(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal total,
    long lineCount,
    BigDecimal paidAmount
) {}
~~~

Query:

~~~java
List<OrderSummary> rows = entityManager.createQuery("""
    select new com.example.api.OrderSummary(
        o.id,
        o.orderNumber,
        o.status,
        o.totalAmount,
        count(distinct l.id),
        sum(p.amount)
    )
    from PurchaseOrder o
    left join o.lines l
    left join o.payments p
    where o.organizationId = :organizationId
    group by o.id, o.orderNumber, o.status, o.totalAmount
    """, OrderSummary.class)
    .setParameter("organizationId", organizationId)
    .getResultList();
~~~

**Warning:** The aggregate query above still joins two to-many collections and can multiply rows before aggregating. `count(distinct l.id)` avoids double-counting lines, yet `sum(p.amount)` can still be multiplied by the number of lines. For accurate reports, use correlated subqueries, aggregate subqueries/CTEs, or separate per-collection queries merged afterward.

Example using aggregate subqueries per root:

~~~sql
SELECT
    o.id,
    o.order_number,
    o.status,
    o.total_amount,
    (
        SELECT COUNT(*)
        FROM order_lines l
        WHERE l.order_id = o.id
    ) AS line_count,
    (
        SELECT COALESCE(SUM(p.amount), 0)
        FROM payments p
        WHERE p.order_id = o.id
    ) AS paid_amount
FROM purchase_orders o
WHERE o.organization_id = :organization_id;
~~~

The optimizer may decorrelate subqueries or pick another plan depending on the DB. Check `EXPLAIN` and add proper indexes.

### 17.1. Projections Avoid Hydrating Unneeded Graphs

DTO projections fetch only fields/aggregates needed for the screen. If the UI needs line details, call a separate endpoint/query for lines when the user expands an order.

### 17.2. Do Not Use EntityGraph Simply for Convenience

JPA `EntityGraph` describes a fetch graph, yet the provider can implement it via joins or secondary selects. `EntityGraph` does not guarantee avoiding Cartesian multiplication. Inspect generated SQL and actual row counts.

## 18. EntityGraph and Fetch Profiles

Example:

~~~java
EntityGraph<PurchaseOrder> graph =
    entityManager.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");
graph.addSubgraph("lines");
~~~

Then apply the graph to a query/`find` via JPA hints or repository annotations.

`EntityGraph` is useful for declaring data to load per use case without altering default mapping fetch settings. However, if the graph contains multiple to-many associations, the provider may generate multiple joins or multiple queries depending on implementation.

Treat `EntityGraph` as a **fetch plan request**, not a promise that SQL will have low cardinality. Measure SQL, result rows, and query count just like explicit fetch joins.

Hibernate Fetch Profiles must likewise be evaluated against actual SQL; changing how fetching is declared does not eliminate row multiplication on its own.

## 19. Mapping Collections: List, Set, Bag, and Ordering

Choosing a Java collection type must reflect domain semantics.

| Collection | Typical meaning | Key considerations |
| --- | --- | --- |
| `List` + no `OrderColumn` | Bag semantics in many Hibernate mappings | May hit `MultipleBagFetchException` when fetching multiple bags |
| `List` + `OrderColumn` | Indexed list, position persisted | Adds index column and ordering maintenance cost |
| `Set` | Disallows duplicates per `equals`/`hashCode` | Does not guarantee order; still suffers Cartesian multiplication |
| `SortedSet` | Ordered set | Comparator and entity lifecycle must stay stable |
| `Map` | Keyed association | Key semantics and fetch behavior must be checked |

### 19.1. Do Not Change Semantics Solely to Optimize SQL

If business logic allows the same tag to appear multiple times in a collection, converting `List`/bag to `Set` can lose data/meaning. If line order is a business rule, persist a real order column or sort key.

### 19.2. `equals`/`hashCode` Affects `Set`

Entities often have generated IDs assigned after persist. Unstable `equals`/`hashCode` can break `Set` behavior when IDs change or entities move from transient to persistent. Design identity semantics before picking `Set`.

### 19.3. `OrderBy` Differs from `OrderColumn`

- `OrderBy` requests sorting by a property when loading; it does not store position indexes.
- `OrderColumn` persists each element's position in the collection.

Neither eliminates Cartesian multiplication when joining multiple collections.

## 20. Cases Where Actual Cardinality Exceeds Expectations

- Many-to-many join tables contain duplicate rows due to missing unique constraints.
- Association joins use under-constrained join predicates.
- Soft-delete/filter predicates apply inconsistently across joins.
- Tenant predicates are missing on a join path.
- Child relations contain legacy data violating invariants.
- A single root has an unusually huge collection.
- Fetch-joining pulls in extra collections indirectly via nested associations.
- Inheritance mappings introduce extra joins/columns.
- Secondary joins or `@Formula` mappings complicate the plan.

### 20.1. Verify Database Constraints

Many-to-many link tables should usually have an appropriate unique constraint on the foreign-key pair when the domain disallows duplicate links:

~~~sql
ALTER TABLE order_tag_links
ADD CONSTRAINT uk_order_tag UNIQUE (order_id, tag_id);
~~~

Add the constraint only after checking duplicate data and domain semantics. Constraints prevent future duplicate links, yet do not fix multiplication across lines, payments, and tags.

### 20.2. Tenant Scoping

In multi-tenant models, every query must preserve tenant boundaries. A join with a bad predicate can not only inflate row counts, but also mix out-of-scope data. Fetch optimization must never weaken tenant isolation.

## 21. Strategy for Selecting Fetch Plans by Use Case

| Use case | Fetch plan to consider |
| --- | --- |
| Order detail, one order, one small collection | Join-fetch that collection |
| Order detail, multiple small collections | Compare split queries vs. join one collection + batch |
| Paginated order list | Page root IDs first; load collections via batch/separate queries |
| Report needing only totals/counts | DTO/scalar aggregate queries |
| Many roots accessing one lazy collection | Batch fetch or `SUBSELECT` |
| Very large collection | Dedicated query, pagination/streaming for child rows |
| Multiple to-one associations | Fetch join generally carries low row-multiplication risk |
| Graph with multiple high-cardinality to-many | Avoid simultaneous joins; split the fetch plan |

No single fetch strategy is optimal for every entity. Choose based on root count, cardinality distribution, displayed data, RTT, database capacity, and transaction consistency.

## 22. Benchmarking Fetch Strategies

Build a representative dataset:

~~~text
Orders: 1,000
Lines/order: median 5, p95 20, max 300
Payments/order: median 1, p95 4, max 20
Tags/order: median 3, p95 8, max 30
~~~

Compare:

1. Fetch-joining one collection.
2. Fetch-joining two collections.
3. Fetch-joining one collection + batch-fetching the rest.
4. Root query + split fetch queries.
5. DTO projection/aggregates.
6. Equivalent `EntityGraph` if used by the app.

### 22.1. Metrics to Record

| Metric | Why it matters |
| --- | --- |
| SQL statement count | Catches N+1/round-trips |
| Joined rows read | Measures row multiplication directly |
| Unique root IDs | Reveals business result size |
| Unique child IDs per collection | Reveals actual entity count |
| Bytes transferred | Measures repeated payload |
| DB execution time | Cost on the database |
| JDBC elapsed time | Client/driver/transfer cost |
| Hibernate hydration time | ORM graph-assembly cost |
| Heap allocation/peak heap | Memory pressure |
| GC pauses | Runtime impact |
| HTTP p95/p99 | Real-world latency |
| Connection usage | Impact on pool |

### 22.2. Control Variables

Hold database version, indexes, data distribution, JVM, driver, pool, concurrency, transaction isolation, and cache state constant. Run warm-ups, repeat runs, and measure percentiles.

Do not benchmark with 10 tiny orders and conclude a query is safe for production with millions of orders and a few massive tenants.

### 22.3. Include Tail Cardinality

Add extreme fixtures: one root with hundreds/thousands of children, empty collections, one heavily skewed association, and multiple associations simultaneously at high cardinality. These are usually the cases that degrade p99.

## 23. Example Test Counting Joined Rows

You can write an integration test against a real database to compare row counts:

~~~java
long joinedRows = ((Number) entityManager.createNativeQuery("""
    select count(*)
    from purchase_orders o
    left join order_lines l on l.order_id = o.id
    left join payments p on p.order_id = o.id
    where o.organization_id = :org
    """)
    .setParameter("org", organizationId)
    .getSingleResult())
    .longValue();

long rootCount = entityManager.createQuery("""
    select count(o)
    from PurchaseOrder o
    where o.organizationId = :org
    """, Long.class)
    .setParameter("org", organizationId)
    .getSingleResult();

assertThat(joinedRows).isGreaterThanOrEqualTo(rootCount);
~~~

This test is not a full benchmark. It simply demonstrates join cardinality on the fixture. To verify each collection, add separate counts and check unique child ID counts.

### 23.1. Do Not Hard-Code One Ratio for All Datasets

An assertion like `joinedRows < rootCount * 10` is only valid if that is a justified business/performance budget. If legitimate collection cardinality can exceed it, the test becomes flaky or incentivizes distorting data semantics.

Base budgets on actual SLOs and business bounds.

## 24. Helpful Configuration and Logs When Investigating

Enable SQL logging in local/test:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
~~~

In some Hibernate versions, bind logging categories differ. Enable bind logging only when needed with test data; bind values can contain PII/secrets.

Combine observation sources:

- Hibernate SQL logs: inspect join shapes.
- Hibernate Statistics: query/entity/collection counts.
- JDBC instrumentation: rows fetched and elapsed times.
- Database `EXPLAIN`: actual join cardinality, loops, buffers.
- Application traces: request duration and query spans.
- JVM profiler/JFR: allocation, hydration, and GC.
- Dataset SQL: per-parent cardinality distributions.

Do not leave SQL TRACE enabled indefinitely in production; logging volume and bind data can introduce overhead or leak information.

## 25. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Fetch-joining all collections just to have one SQL query | Cartesian row multiplication | Fetch one collection, then batch/split the rest |
| Looking only at SQL count | Overlooks rows and bytes | Measure joined rows/result size |
| Using `DISTINCT` to fix row explosion | SQL still returns all child combinations | Change the fetch plan |
| Changing `List` to `Set` to silence `MultipleBagFetchException` | Alters domain semantics while row multiplication remains | Keep proper collection semantics, split queries |
| Adding `OrderColumn` just to dodge bag exception | Increases write/index maintenance, does not stop multiplication | Use only when persistent ordering is required |
| Paginating directly with collection fetch | Hibernate may paginate in memory | Page root IDs first |
| Using `EntityGraph` assuming no Cartesian join | Provider may still join multiple to-many | Measure actual SQL |
| Using average cardinality | Misses hot roots/tail | Measure p95/p99/max |
| Measuring only DB execution | Ignores network/JDBC/hydration | Measure client-observed rows and latency |
| Aggregate query with two to-many joins | `COUNT`/`SUM` can be multiplied incorrectly | Separate subqueries/aggregates |
| Splitting queries while dropping tenant predicates | Can read out of scope | Preserve security/data predicates |
| Splitting queries without considering isolation | Graph can read from different snapshots | Choose transaction semantics |
| Oversized batch size | `IN` list/parameters/memory spike | Benchmark and chunk |
| `SUBSELECT` on every collection | May load too many owners | Pick per access pattern |
| Testing only with empty collections | Fails to catch multiplication | Seed representative and extreme cardinalities |

## 26. Workflow for Fixing a Slow Fetch Join

### Step 1 — Identify the needed graph

List the root and associations genuinely needed for the response/use case. Classify to-one vs. to-many.

### Step 2 — Read the SQL generated by Hibernate

Count joins, map each join to its collection, and verify join conditions include all keys/tenant/filter predicates.

### Step 3 — Measure root and collection cardinalities

Collect root counts, unique children per collection, and p50/p95/p99/max elements per root.

### Step 4 — Measure joined rows

Run an equivalent count query or JDBC row instrumentation in a safe environment. Compare rows against unique entity counts.

### Step 5 — Read the database plan

Use appropriate `EXPLAIN`/`ANALYZE` to inspect actual rows, loops, join algorithms, buffers, and estimates.

### Step 6 — Pick a testable change

For instance, drop one collection fetch join and replace it with batch fetching or a separate query.

### Step 7 — Compare under the same workload

Measure statement count, rows, bytes, DB time, hydration, heap, and p95/p99. Confirm data/ordering/tenant semantics are unchanged.

### Step 8 — Add a regression test

Build a fixture with multiple collections and one high-cardinality root. Assert query count/row budgets if budgets are defined.

## 27. Checklist Before Merging a Fetch Plan

- [ ] Identified the root entity and associations needed by the use case.
- [ ] Distinguished to-one from to-many.
- [ ] Counted how many to-many collections are joined in the same statement.
- [ ] Estimated the cardinality product per root.
- [ ] Measured p50/p95/p99/max collection sizes.
- [ ] Measured actual joined rows and unique root/child counts.
- [ ] Measured payload/bytes or client-observed result processing.
- [ ] Checked Hibernate version and `MultipleBagFetchException`.
- [ ] Not using `DISTINCT` as a row-multiplication fix.
- [ ] Not changing `List`/`Set` semantics just to silence exceptions.
- [ ] Checked for pagination-over-collection-fetch.
- [ ] Evaluated batch fetching, `SUBSELECT`, or split queries.
- [ ] Checked actual `EntityGraph` SQL.
- [ ] Preserved tenant/security predicates in every query.
- [ ] Defined isolation/consistency when splitting across multiple queries.
- [ ] Tested with extreme cardinalities and empty collections.
- [ ] Measured p95/p99 and memory under representative concurrency.
- [ ] Documented the fetch plan and cardinality bounds in code review.

## 28. Practice Exercises

### Exercise 1 — Compute row multiplication

A query loads 80 orders. Each order averages 6 lines, 2 payments, and 5 tags. Estimate joined rows if fetching all three collections at once.

### Exercise 2 — Empty collection

An order has 10 lines, 0 payments, and 3 tags. With `LEFT JOIN FETCH`, estimate joined rows. Why does an empty collection still not make the root disappear?

### Exercise 3 — To-one vs. to-many

Explain why fetch-joining `customer` (`ManyToOne`) alongside `lines` (`OneToMany`) generally poses less row-multiplication risk than fetching `lines` alongside `payments`.

### Exercise 4 — DISTINCT

For an order with two lines and two payments, list the four row combinations. Why can't SQL `DISTINCT` collapse them into one row while still hydrating both collections?

### Exercise 5 — MultipleBagFetchException

An entity has two `List` associations without `OrderColumn`. Hibernate throws `MultipleBagFetchException`. State the cause and two resolution strategies that do not alter collection semantics.

### Exercise 6 — Switching List to Set

Switching two `List`s to `Set`s stops `MultipleBagFetchException`. Why must row counts still be measured? State `equals`/`hashCode` risks.

### Exercise 7 — OrderColumn

Explain the difference between `OrderColumn` and `OrderBy`. Why does adding `OrderColumn` not eliminate Cartesian multiplication?

### Exercise 8 — Pagination

A query uses `setMaxResults(20)` with a collection fetch join. Why isn't database `LIMIT 20` rows equivalent to 20 root entities? Describe two-phase pagination.

### Exercise 9 — Batch fetching

Write mapping/configuration to batch-fetch `payments` for a group of orders. Explain the SQL shape emitted when the collection is accessed.

### Exercise 10 — SUBSELECT

When is `FetchMode.SUBSELECT` appropriate? Name two limitations to measure.

### Exercise 11 — Split queries

Describe querying root entities and then querying `lines` and `payments` separately within the same persistence context. Why should the initial root list be used to preserve ordering?

### Exercise 12 — Consistency

Three queries execute inside a `READ COMMITTED` transaction. Why might graph data come from different statement snapshots on some databases? When is stronger isolation needed?

### Exercise 13 — Aggregate double counting

An order has 3 lines and 2 payments. A query joins both and runs `SUM(payment.amount)`. Why can the sum be tripled? State how to fix it.

### Exercise 14 — EXPLAIN

A join node shows very high actual rows and a nested loop with many iterations. Which additional metrics should you inspect to assess row multiplication and plan cost?

### Exercise 15 — Hibernate Statistics

`getEntityLoadCount()` is 100 while the JDBC result set has 9,000 rows. Do these numbers contradict? Explain.

### Exercise 16 — Hot parent

99 orders have 2 lines, yet one order has 2,000 lines, 10 payments, and 8 tags. Why can average cardinality underestimate p99? Design a test fixture.

### Exercise 17 — EntityGraph

An `EntityGraph` requests `lines` and `payments`. Why can't you assume the provider will run two separate SELECTs? How do you verify?

### Exercise 18 — Tenant predicate

A phase-two fetch query loads a collection filtering only by root IDs. Which tenant/security conditions must be ensured? Why isn't an ID list a substitute for authorization?

### Exercise 19 — Measuring rows

Propose three ways to measure joined rows: SQL count, `EXPLAIN` actual rows, and JDBC `ResultSet` instrumentation. What limits does each have?

### Exercise 20 — Benchmark

Design a benchmark comparing one query fetching two collections, fetching one + batching one, and split queries. List at least eight metrics.

### Exercise 21 — Multiple collections on a detail page

A detail page needs lines, payments, shipment events, and tags. Choose a fetch plan and explain which collection should be joined and which should be queried separately/batched.

### Exercise 22 — Code review

A PR adds `left join fetch` for three collections to reduce 3 SQL statements to 1. Write the questions a reviewer must require the author to answer before approving.

### Suggested Answers

- **Exercise 1:** 80 × 6 × 2 × 5 = 4,800 rows, assuming uniform cardinalities and non-empty collections.
- **Exercise 2:** 10 × max(1,0) × 3 = 30 rows; `LEFT JOIN` retains the root with null-extended payment columns.
- **Exercise 3:** To-one adds at most one related row per root; to-many produces multiple rows and multiple to-many joins multiply together.
- **Exercise 4:** Two lines × two payments yields four pairs; each row differs in line/payment IDs, so SQL `DISTINCT` keeps all of them.
- **Exercise 5:** Two bag roles fetched simultaneously; fetch one collection and batch/split the other, or use DTO projection.
- **Exercise 6:** `Set`s still join by the product of cardinalities; `Set` alters duplicate/order semantics and requires stable `equals`/`hashCode`.
- **Exercise 7:** `OrderColumn` persists the index; `OrderBy` sorts by property on load. Neither removes multiplication across collections.
- **Exercise 8:** `LIMIT` cuts joined rows rather than roots; query page IDs first and then load collections by IDs.
- **Exercise 9:** Use `@BatchSize(size=...)` or `hibernate.default_batch_fetch_size`; SQL typically uses `WHERE order_id IN (...)`.
- **Exercise 10:** Useful when a query loads a group of owners and many owners need the collection; verify owner scope and excess rows loaded.
- **Exercise 11:** Keep root entities managed; separate collection fetch queries initialize collections on the same instances. `IN` does not guarantee order.
- **Exercise 12:** `READ COMMITTED` can create per-statement snapshots; repeatable snapshot isolation is needed if the graph must reflect a single point in time.
- **Exercise 13:** Each payment repeats per line; aggregate via subqueries/CTEs or separate queries.
- **Exercise 14:** Loops, buffers, estimated vs. actual rows, execution time, bytes, and JDBC/hydration metrics.
- **Exercise 15:** No. Many SQL rows can represent the same root/child entity; `entityLoadCount` counts entity loads, not JDBC rows.
- **Exercise 16:** The tail root produces 2,000 × 10 × 8 = 160,000 rows on its own; test extreme roots and p95/p99.
- **Exercise 17:** `EntityGraph` is a fetch plan request; the provider can join or emit secondary selects. Inspect SQL logs/traces and measure result rows.
- **Exercise 18:** Keep tenant predicates/authorization in every query; IDs are not proof of permission.
- **Exercise 19:** `COUNT(*)` measures cardinality yet runs the join itself; `EXPLAIN` gives actual plan rows yet requires accounting for loops; JDBC wrapper counts client-read rows yet adds instrumentation overhead.
- **Exercise 20:** SQL count, joined rows, unique IDs, bytes, DB time, JDBC time, hydration, heap, GC, p95/p99, and connection usage.
- **Exercise 21:** Possibly join one small/primary collection such as lines; batch or separately query payments/events/tags based on access patterns and cardinality; use DTOs for summaries.
- **Exercise 22:** Request cardinality distributions, estimated/actual rows, payload size, `MultipleBag` behavior, pagination, tenant predicates, consistency, alternatives, and benchmark evidence.

---

## Summary

**Fetch-joining multiple collections can reduce SQL statement count while multiplying row counts by the product of cardinalities.** A single SQL statement is not automatically an efficient fetch plan.

1. To-one fetch joins rarely cause row multiplication; multiple to-many joins are the primary risk.
2. Estimate rows as the product of each collection's element count per root; measure p95/p99/max because averages hide hot parents.
3. `DISTINCT` can deduplicate root references in entity results, yet does not remove distinct joined rows at the database/JDBC level.
4. `MultipleBagFetchException` indicates mapping/querying multiple bag fetches; switching `List` to `Set` can alter domain semantics and still does not eliminate Cartesian multiplication.
5. Do not paginate directly over a collection fetch join; fetch paginated root IDs first and then fetch collections via separate queries/batches.
6. Measure SQL rows, unique entity counts, bytes, database plans, JDBC time, Hibernate hydration, and memory.
7. Consider fetching one collection, batch fetching, `SUBSELECT`, split queries, or DTO projections depending on use case and consistency requirements.

**Before adding a to-many fetch join, know how many elements each root has in each collection and what the total joined row count will be.**
