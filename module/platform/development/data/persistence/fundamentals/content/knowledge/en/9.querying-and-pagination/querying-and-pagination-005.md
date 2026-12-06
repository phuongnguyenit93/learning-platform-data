# Filtering at the Data Store vs. Filtering After Fetching

## 1. Same Condition, Two Very Different Filtering Locations

In a Java application, we often want to display a customer's list of orders, taking only paid orders from the last 30 days. Two implementations look deceptively equivalent:

**Approach A — filtering at the data store** (*server-side filtering, predicate pushdown*): send the conditions down to the database so only qualifying rows are read.

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND status = 'PAID'
  AND created_at >= :from_time
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

**Approach B — fetching first and filtering in Java** (*client-side/in-memory filtering*):

```java
List<Order> allOrders = repository.findAll();

List<Order> result = allOrders.stream()
    .filter(o -> o.tenantId().equals(trustedTenantId))
    .filter(o -> o.customerId().equals(customerId))
    .filter(o -> o.status() == OrderStatus.PAID)
    .filter(o -> !o.createdAt().isBefore(fromTime))
    .sorted(Comparator
        .comparing(Order::createdAt)
        .thenComparing(Order::id)
        .reversed())
    .limit(20)
    .toList();
```

The Java snippet assumes records, enums, and imports exist; it illustrates **filtering on an already-loaded collection**, not a recommended repository design.

The two approaches differ in:

- **Data read and network transfer:** Query A can return only the rows to display, whereas B transfers many unrelated rows to the JVM.
- **Memory, CPU, and GC:** B must allocate, traverse, and potentially sort many objects in Java.
- **Indexes and query plans:** A gives the DBMS the chance to use indexes, partition pruning, the query optimizer, and source-side execution.
- **Security and tenant isolation:** A enforces data scope directly in the query; B risks bringing unauthorized records into the application before discarding them.
- **Pagination, total counts, and correctness:** If Java filters **after the database has already applied `LIMIT/OFFSET`**, results can be short or omit rows even though qualifying data exists in the database.
- **Observation point in time:** Filtering in SQL typically runs against a single statement snapshot; fetching in multiple rounds and filtering in Java can mix different read points.
- **Leveraging native capabilities:** Data stores sometimes offer operators, indexes, or analytical engines better suited than constructing full objects.

**Principle:** Push predicates that can be expressed accurately, deterministically, and safely down near the data source **before capping row counts or paginating**. Filter after fetching only with a clear justification, over an appropriately bounded set, and without breaking business or authorization contracts.

This lesson sits in the **Querying and Pagination** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Beyond Java/SQL syntax, choosing where to filter ties into schemas, indexes, transactions, isolation, concurrency control, security, backups, and performance of a persistence application.

## 2. Precise Definitions of Both Filtering Types

### 2.1. Filtering at the Data Store

Filtering at the data store means predicates are **sent to the storage/query engine** so it selects the result set:

```sql
SELECT id, sku, quantity
FROM order_lines
WHERE order_id = :order_id
  AND quantity > 0;
```

The database decides the physical execution: index scan, sequential scan, bitmap scan, post-join filter, or another plan. Writing `WHERE` does not guarantee the engine **always** applies the filter first or touches only the exact rows returned; the optimizer may reorder operations as long as SQL semantics are preserved.

Forms of source-side filtering:

- `WHERE` on columns of a table.
- `JOIN`/`EXISTS`/semi-join when predicates depend on relationships.
- `HAVING` for predicates over aggregated groups.
- Partition pruning or range-key filtering.
- Document queries, key-value lookups by key, search filters, graph traversal predicates.
- Predicate pushdown into supported file formats or storage engines (e.g., certain query engines reading Parquet).

The overarching idea is **avoiding transferring and decoding all data before deciding what to keep in the Java layer**.

### 2.2. Filtering After Fetching

Filtering in Java happens after data has crossed the repository/storage boundary:

```java
List<OrderSummary> fetched = repository.loadRecentOrders(100);

List<OrderSummary> paid = fetched.stream()
    .filter(o -> o.status() == OrderStatus.PAID)
    .toList();
```

Here, `Stream.filter()` processes only elements inside `fetched`. It **does not push predicates down to the DB** if `fetched` is genuinely an already-materialized `List`.

Some abstractions provide Java-Stream-like fluent APIs that translate into server-side queries. Always verify the specific API. With standard `List.stream()`, `filter` runs inside the JVM.

### 2.3. Filtering, Projection, Sorting, and Pagination Are Distinct Operations

A query typically has these logical steps:

```text
Data source
    -> FILTER (WHERE)
    -> Relations/groups (JOIN, GROUP BY when needed)
    -> FILTER groups (HAVING when needed)
    -> Select columns/expressions (SELECT)
    -> SORT (ORDER BY)
    -> SLICE PAGE (LIMIT/OFFSET or cursor)
    -> Transfer data to Java
    -> DTO mapping and presentation
```

This is a model for reasoning, **not a fixed physical order** enforced by the DBMS. The query optimizer may swap or push down many operations provided semantic equivalence is maintained.

Crucially: **filtering before vs. after pagination can change the results**, not just the speed.

## 3. Comparison Across Persistence Criteria

| Criterion | Filtering at the data store | Filtering after fetching |
|---|---|---|
| Execution location | Database / query engine | JVM / application |
| Data transfer | Usually transfers only required results | Transfers rows later discarded in Java |
| JVM CPU and memory | Typically fewer objects | Can increase mapping, allocations, and GC |
| Indexes | Engine can use indexes / filter pushdown | Java cannot directly leverage DB indexes on fetched rows |
| Transaction / snapshot | Single statement with isolation-defined read semantics | May span multiple statements or stale caches |
| Pagination | Can filter before `LIMIT/OFFSET` | Filtering after `LIMIT` easily produces short pages / wrong `hasNext` |
| Count | Can `COUNT(*)` with the same predicate | Counting in Java counts only **fetched rows**, not the source total |
| Permissions / tenant | Can block unauthorized rows at query/RLS level | Unauthorized rows may enter application memory |
| Very complex business rules | Hard to translate accurately when external services are involved | Java can express them more naturally |
| Small datasets | Can still use DB queries | In-memory filtering is often fine if bounded and authorized |
| Observability | `EXPLAIN`, query metrics, index statistics | JVM profiling, allocations, application metrics |
| Primary risks | Wrong query/filter, poor indexes, DB overload | Overfetch, broken pagination, N+1, missing data, and data leaks |

**You cannot conclude "always filter in the database."** A business rule might require a model or algorithm unsupported in the DB or rely on an external API. Still, choosing post-fetch filtering requires **bounding the candidate set**, an accurate pagination strategy, and classifying which predicates can vs. cannot be pushed down.

## 4. Concrete Example: Filtering After LIMIT Corrupts Page Contents

Suppose orders are sorted newest first:

| Position | Order ID | Status |
|---:|---|---|
| 1 | A | NEW |
| 2 | B | PAID |
| 3 | C | CANCELLED |
| 4 | D | PAID |
| 5 | E | PAID |
| 6 | F | NEW |
| 7 | G | PAID |

The API needs **two `PAID` orders per page**.

### 4.1. Wrong Way: Fetch 2 Orders Regardless of Status, Then Filter in Java

```sql
SELECT id, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 2 OFFSET 0;
```

The database returns `[A, B]`. Java filters `status == PAID` and gets `[B]`.

The next page using `OFFSET 2` returns `[C, D]`, and Java filters `[D]`. The UI sees page 1 with one order and page 2 with one order, even though `PAID` orders remain.

If the service assumes "a page shorter than `pageSize` means the last page," it even **stops early**, dropping D, E, and G.

### 4.2. Right Way: Put Status in WHERE Before LIMIT

```sql
SELECT id, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 2 OFFSET 0;
```

The logical set before pagination is `[B, D, E, G]`. Page 1 is `[B, D]`; the next page is `[E, G]`.

```text
WRONG (LIMIT first, Java filter after):
  All:          A B C D E F G
  LIMIT 2:      A B
  Java PAID:      B
  => Page 1 is short even though PAID rows remain.

RIGHT (source filter before LIMIT):
  All:          A B C D E F G
  WHERE PAID:     B D E   G
  LIMIT 2:        B D
  => Page 1 has full 2 rows.
```

### 4.3. `hasNext` Must Also Be Evaluated on the Filtered Set

A common strategy fetches `pageSize + 1` rows. Yet if three probe rows are chosen **before Java filtering**, they do not prove whether another `PAID` row follows.

For example, `LIMIT 3` returns `[A, B, C]`, where only B is `PAID`. You cannot conclude `hasNext=false` for the `PAID` list just because one item remained after filtering; D, E, and G still qualify afterward.

To compute `hasNext` accurately for the PAID list, apply the predicate in the query and then fetch `pageSize + 1` **PAID** rows.

**Principle:** Pagination unit, filter predicates, sorting, and permission checks must stay consistent across fetching `items`, computing `hasNext`, and computing `totalElements`.

## 5. Is Filtering After Loading Everything and Then Applying LIMIT Correct?

Another pattern is having Java load the **entire** dataset in scope and then filter/sort/limit:

```java
List<Order> all = repository.findAllByTenant(trustedTenantId);

List<Order> page = all.stream()
    .filter(o -> o.status() == OrderStatus.PAID)
    .sorted(ORDER_DESC)
    .skip(offset)
    .limit(pageSize)
    .toList();
```

If `all` is genuinely **the entire stable dataset**, containing all records and using comparisons semantically identical to the desired query, the result can be content-equivalent to SQL filtering/sorting/paginating for **a single point in time**.

However, the price paid is:

- Transferring thousands or millions of rows over the network.
- Instantiating every Java object, consuming heap and triggering GC.
- Potentially triggering lazy associations and causing extra SQL/N+1 queries.
- Holding connections and resources open while loading the large dataset.
- Sorting and computing inside the JVM, increasing CPU and memory usage.
- Struggling to bound p95/p99 latency when one tenant grows unusually large.
- If read across multiple round trips, data may mutate between batches, preventing "the whole set" from sharing a single snapshot.

**It may be functionally right yet operationally terrible.** And if the repository actually fetched only the first page, the result is **no longer content-equivalent**.

### 5.1. Comparison Table of the Three Approaches

| Strategy | Accurate filtered set for a page? | Scalability |
|---|---|---|
| SQL `WHERE` + `ORDER BY` + `LIMIT` | Accurate per statement snapshot/semantics | Usually good with proper indexes/queries |
| SQL `LIMIT` then Java `filter` | **Not guaranteed**, since filter runs after slicing | May transfer little data yet return wrong results |
| Load whole tenant → Java filter/sort/limit | Can be accurate if read consistently with matching semantics | Easily wastes RAM, network, CPU, and connections |

When not all filters can be pushed down, you need a **hybrid** strategy with explicit guarantees, covered in a later section.

## 6. Database Filtering and Indexes

Example with PostgreSQL:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELLED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);
```

Common query:

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

An index **worth considering**:

```sql
CREATE INDEX ix_orders_tenant_customer_status_created
ON orders (
    tenant_id, customer_id, status,
    created_at DESC, id DESC
);
```

Equality predicates on `tenant_id`, `customer_id`, and `status` combined with the sort order give the optimizer an effective access path option. This **does not guarantee the DB always picks the index** or reads only 21 physical rows: statistics, data skew, tuple visibility, and plan costs still decide.

### 6.1. Selectivity Shapes Index Benefit

**Selectivity** describes how tightly a filter narrows the dataset. For example:

- `tenant_id = ?` in a multi-tenant store can eliminate most of the table.
- `customer_id = ?` usually narrows orders sharply.
- `status = 'PAID'` may be unselective if 90% of orders are PAID.
- Filtering by a short time window can eliminate many rows.

An index tailored to critical queries can reduce scans, sorts, and network traffic, yet each index increases `INSERT`/`UPDATE` overhead and storage. Do not create indexes for every filter combination simply because the API exposes many search options.

### 6.2. Can the Predicate Use an Index?

A predicate on a bare column makes B-tree usage easier:

```sql
WHERE created_at >= :from_instant
  AND created_at <  :to_instant
```

Whereas an expression on the column:

```sql
WHERE created_at::date = :some_date
```

can make a regular B-tree index on `created_at` far less useful for a range scan, unless an expression index exists or the engine applies a special optimization.

When filtering by **local calendar day**, convert the date range in the business time zone into two instant/timestamp bounds. Never assume one `DATE` equals one UTC day for every user, especially around DST transitions in applicable time zones.

### 6.3. `LIKE` and String Search

```sql
WHERE product_name ILIKE '%headphones%'
```

This may be functionally suitable yet unlikely to use a standard B-tree index effectively due to the leading wildcard. For frequent queries, consider full-text search, trigram indexes, or a dedicated search engine if supported and justified by the workload.

Moving it to Java:

```java
product.name().toLowerCase().contains(searchText)
```

does not automatically improve search accuracy or semantics; it merely shifts filtering cost and can alter character matching rules.

## 7. Beyond WHERE: Filtering by Relationships with JOIN and EXISTS

Many business needs filter by conditions on child records, such as "orders containing SKU X."

**Wrong/poor approach:** Fetch all orders along with all order lines, then:

```java
List<Order> matching = allOrders.stream()
    .filter(o -> o.lines().stream()
        .anyMatch(l -> l.sku().equals(sku)))
    .toList();
```

If `lines()` is a lazy collection, every access can fire extra SQL: **N+1 queries**. If eagerly loaded, network and memory overhead can explode.

Use `EXISTS` in the database:

```sql
SELECT o.id, o.created_at, o.status
FROM orders o
WHERE o.tenant_id = :tenant_id
  AND EXISTS (
      SELECT 1
      FROM order_lines l
      WHERE l.order_id = o.id
        AND l.sku = :sku
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
```

Supporting indexes may include `order_lines(order_id, sku)` or `order_lines(sku, order_id)`, depending on access direction and real selectivity; verify with `EXPLAIN`.

### 7.1. Why Use EXISTS When Checking Only Whether a Match Exists?

`EXISTS` determines whether **an order has at least one matching line** without multiplying parent rows when multiple lines match.

If you use `JOIN`:

```sql
SELECT o.id, o.created_at
FROM orders o
JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id
  AND l.sku = :sku;
```

an order with multiple lines of the same SKU can appear multiple times. This corrupts `LIMIT`, `OFFSET`, and `COUNT(*)` if the pagination unit is **orders**, not **order lines**.

Do not routinely patch every row-multiplying query with `DISTINCT` without checking business intent and cost. When only existence needs checking, `EXISTS` states the intent cleanly.

### 7.2. Filtering by Total Quantity: HAVING

To find "orders with total item quantity greater than 10," aggregate in the database:

```sql
SELECT o.id,
       SUM(l.quantity) AS total_quantity
FROM orders o
JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id
GROUP BY o.id
HAVING SUM(l.quantity) > 10
ORDER BY o.id
LIMIT 20;
```

`WHERE` filters rows before grouping; `HAVING` filters **groups after aggregation**. You cannot arbitrarily replace `HAVING SUM(...) > 10` with `WHERE quantity > 10`: they express different conditions.

If the application only needs to check the total on one already-loaded order, computing in Java is reasonable; when filtering **the entire order set by sum**, pushing aggregation to the DB avoids loading all line items.

## 8. Multi-Tenant Filtering and Security: Not Just a Performance Issue

A dangerous bug:

```java
List<OrderEntity> all = orderRepository.findAll();

return all.stream()
    .filter(o -> o.getTenantId().equals(authenticatedTenantId))
    .toList();
```

Even if the response returns only the right tenant's data, other tenants' orders have **entered the application process**. They can be:

- Accidentally captured by logs, tracers, or exception reports.
- Traversed or serialized before filtering due to a code change.
- Leaked through poorly scoped caches or DTO mappers.
- Retained in heap dumps or unprotected profilers.
- A cause of higher latency and OOM risk at scale.

In multi-tenant systems, scope predicates **must be enforced at a trusted data-access boundary**. SQL should contain `tenant_id = ?` from the authenticated context, or the database should enforce RLS/access policies; service-layer checks may act as defense in depth, not an excuse to load every tenant.

```sql
SELECT id, customer_id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND status = :status;
```

**Important:** a `tenant_id` supplied by the client request is **not inherently trustworthy**. The service must verify the caller has permission to access that tenant. For per-user or per-resource access rather than tenant-wide access, add permission existence checks or appropriate RLS policies.

### 8.1. Row-Level Security in PostgreSQL

PostgreSQL supports **Row-Level Security (RLS)** so the DB enforces per-row access policies. RLS can serve as an important defense layer in multi-tenant systems, but to be safe it requires:

- Enabling and defining policies on the right tables and roles.
- Ensuring the application connection does not have privileges that unintentionally bypass RLS.
- Setting tenant/user context per transaction and resetting it safely before returning connections to the pool.
- Enforcing permissions on reads, writes, and auxiliary tables alike.
- Testing cross-tenant access, roles, and query paths that bypass standard repositories.

Adding `WHERE tenant_id = ?` in SQL does not replace complete authorization; RLS likewise does not automatically know all business rules and must be configured and tested properly.

### 8.2. Counts and hasNext Can Leak Information

If the query fetching `items` filters by permissions, while the `COUNT(*)` or `LIMIT size+1` query runs over a broader set, the response can leak the count of unauthorized resources.

Therefore, **count, items, and hasNext** must share the exact same definition of visible data, even when executed as separate SQL statements.

## 9. Java/JDBC: Repository Example Pushing Filters Down to SQL

Consider the orders table above with `tenant_id`, `customer_id`, `status`, and `created_at`. The API receives validated filter parameters and an authenticated tenant context.

### 9.1. DTOs and Query Request

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record OrderSummary(
    UUID id,
    String status,
    Instant createdAt,
    long totalMinor
) {}

record OrderFilter(
    UUID customerId,
    String status,
    Instant fromInclusive
) {}

record OrderSlice(
    List<OrderSummary> items,
    boolean hasNext
) {}
```

Here `customerId` and `fromInclusive` may be optional; `status` is server-constrained to valid statuses. `OrderSlice` returns only one page and `hasNext`, without promising a total row count.

### 9.2. SQL with Source-Side Filter Predicates

This example uses **optional predicates** via `? IS NULL OR ...` to keep the illustration concise. Under heavy workloads, this pattern does not always yield the best plan; a query builder emitting clauses only for present filters can optimize better.

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = ?
  AND (?::uuid IS NULL OR customer_id = ?::uuid)
  AND (?::text IS NULL OR status = ?::text)
  AND (?::timestamptz IS NULL OR created_at >= ?::timestamptz)
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

Binding each optional filter twice makes parameter indexing error-prone; in production, prefer a query builder or library supporting named parameters and benchmark the query plan.

### 9.3. JDBC Version with Mandatory Filters, Easy to Verify

For a concrete endpoint listing `PAID` orders of a customer starting from a timestamp:

```java
import javax.sql.DataSource;
import java.sql.*;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class PaidOrderRepository {
    private final DataSource dataSource;

    public PaidOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OrderSlice findPaidOrders(
            UUID trustedTenantId,
            UUID customerId,
            Instant fromInclusive,
            int pageSize) throws SQLException {

        if (trustedTenantId == null || customerId == null
                || fromInclusive == null
                || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid filter");
        }

        String sql = """
            SELECT id, status, created_at, total_minor
            FROM orders
            WHERE tenant_id = ?
              AND customer_id = ?
              AND status = 'PAID'
              AND created_at >= ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        List<OrderSummary> fetched = new ArrayList<>();

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {

            ps.setObject(1, trustedTenantId);
            ps.setObject(2, customerId);
            ps.setObject(
                3, OffsetDateTime.ofInstant(
                    fromInclusive, ZoneOffset.UTC));
            ps.setInt(4, pageSize + 1);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    fetched.add(new OrderSummary(
                        (UUID) rs.getObject("id"),
                        rs.getString("status"),
                        rs.getObject(
                            "created_at", OffsetDateTime.class).toInstant(),
                        rs.getLong("total_minor")
                    ));
                }
            }
        }

        boolean hasNext = fetched.size() > pageSize;
        if (hasNext) {
            fetched.remove(fetched.size() - 1);
        }

        return new OrderSlice(List.copyOf(fetched), hasNext);
    }
}
```

This example uses JDBC with PostgreSQL, Java records/text blocks, and `TIMESTAMPTZ` mapping to `OffsetDateTime`. It illustrates only the **first page**, since it does not accept an offset/cursor to continue; a production implementation must add a pagination strategy.

Key points to observe:

1. Tenant, customer, status, and time predicates reside in SQL.
2. It does not run `SELECT * FROM orders`, selecting only display columns.
3. It receives at most `pageSize + 1` **qualifying** rows.
4. It never instantiates objects for rows excluded by the DB filter.
5. `hasNext` is computed over the right result set, not unfiltered rows.
6. It uses a prepared statement instead of concatenating user values into SQL.
7. It does not treat `hasNext` as a guarantee that data will stay unchanged before the next request.

### 9.4. Column Names and Dynamic Sorting

JDBC placeholders `?` bind **values**; they cannot substitute column names, table names, or arbitrary `ORDER BY` expressions. If the API lets users choose sort orders, use an allowlist:

```java
String orderBy = switch (sortKey) {
    case "createdAt" -> "created_at DESC, id DESC";
    case "total"     -> "total_minor DESC, id DESC";
    default -> throw new IllegalArgumentException("Invalid sort key");
};
```

Append only **predefined strings** to SQL; never concatenate unvalidated client input. Ensure suitable indexes exist for each supported sort option.

## 10. Spring Data JPA: Filtering via Repository Instead of `findAll().stream()`

An antipattern:

```java
List<OrderEntity> all = repository.findAll();

List<OrderEntity> paid = all.stream()
    .filter(o -> o.getTenantId().equals(trustedTenantId))
    .filter(o -> o.getStatus() == OrderStatus.PAID)
    .toList();
```

The repository loads every entity before Java filters them, introducing the performance and security risks analyzed earlier.

Replace with a repository method:

```java
import java.util.UUID;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Slice<OrderEntity> findByTenantIdAndStatus(
        UUID tenantId,
        OrderStatus status,
        Pageable pageable
    );
}
```

The service builds a `Pageable` with deterministic ordering:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

PageRequest request = PageRequest.of(
    zeroBasedPage,
    pageSize,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"))
);

Slice<OrderEntity> slice =
    repository.findByTenantIdAndStatus(
        trustedTenantId, OrderStatus.PAID, request);
```

Here the framework translates the criteria into a source query via the mapping/query method rather than loading all entities and calling `Stream.filter`.

**Note:** `Slice` gives the API `hasNext` without demanding `totalElements`, yet with `PageRequest` passed in, it **can still use OFFSET**. Changing the return type from `Page` to `Slice` does not automatically convert pagination into keyset.

### 10.1. JPQL for Complex Conditions

```java
@Query("""
    SELECT o
    FROM OrderEntity o
    WHERE o.tenantId = :tenantId
      AND o.status = :status
      AND o.createdAt >= :fromInclusive
    """)
Slice<OrderEntity> findRecentByStatus(
    @Param("tenantId") UUID tenantId,
    @Param("status") OrderStatus status,
    @Param("fromInclusive") Instant fromInclusive,
    Pageable pageable
);
```

This declaration assumes the required imports, entities, and mappings exist. The JPQL expresses **data-source filtering**, not `Java Stream.filter` over loaded entities.

### 10.2. Optional Conditions: Specifications, Criteria, Querydsl

When many optional filters exist, JPA Criteria, Spring Data Specifications, or a query builder can construct `WHERE` from only the active predicates.

An illustrative `Specification<OrderEntity>`:

```java
import org.springframework.data.jpa.domain.Specification;

Specification<OrderEntity> inTenant(UUID tenantId) =
    (root, query, cb) ->
        cb.equal(root.get("tenantId"), tenantId);

Specification<OrderEntity> isPaid() =
    (root, query, cb) ->
        cb.equal(root.get("status"), OrderStatus.PAID);

Specification<OrderEntity> paidInTenant =
    inTenant(trustedTenantId).and(isPaid());
```

The repository must extend `JpaSpecificationExecutor` or an equivalent API to execute specifications. Even with a builder, **authorization checks remain mandatory**, and generated predicates must be tested.

### 10.3. Avoiding N+1 When Filtering by Collections

Calling `orders.stream().filter(o -> o.getLines()...)` on lazy entities can emit an extra SQL query per order. If the condition is "has a line item with SKU X," use `EXISTS` in JPQL/repositories.

If you need to display multiple lines for **already-paginated orders**, use two steps: query the page of parent IDs, then query details by those IDs and restore the original order. Avoid `JOIN FETCH` on one-to-many collections with uncontrolled pagination: it can multiply rows or force the provider to paginate in memory.

## 11. When Is Filtering in Java Reasonable?

Not every `Stream.filter` is an antipattern. There are valid and necessary cases.

### 11.1. The Dataset Is Already Small and Strictly Bounded

For instance, the database has safely filtered a single shopping cart by `cart_id` and permissions, capped at 100 items. The service can filter items by display rules:

```java
List<CartLine> visibleLines = cart.lines().stream()
    .filter(CartLine::isDisplayable)
    .toList();
```

If each cart holds at most a few dozen items and all items lie within valid access boundaries, cost is tiny and presentation rules change frequently, so filtering in Java can make sense.

**Condition:** Discarded elements must be authorized to load into the application; the fetched set must suffice for the desired result and be genuinely bounded.

### 11.2. Rules Depending on Specialized Computation

Some complex computations do not run cleanly in a database, such as classification using a battle-tested Java algorithm, proprietary library, or model not easily expressed in SQL.

In that case:

1. Push **coarse, selective, and mandatory authorization predicates** down to the data source.
2. Read only the columns needed for the computation.
3. Apply the Java rule over the bounded candidate set.
4. Cap maximum candidates, timeouts, and memory consumption.
5. Clarify the meaning of `pageSize` and `hasNext` after filtering; do not assume one fetch batch yields enough display items.

If you need **exact pagination across the entire dataset by that Java rule**, filtering in Java may require scanning multiple batches or maintaining a read model with a precomputed eligibility field.

### 11.3. Rules Depending on External Services

For example, checking whether a user qualifies for a promotion via an independent policy service. Never call an external service from a SQL query or hold a DB transaction open across network calls.

Options include:

- Storing eligibility in a read model/cache with clear lifecycle and freshness guarantees.
- Using a post-filter step with bounded timeouts and candidate limits.
- Calling the validation service during checkout/order placement rather than relying solely on display filtering.
- If the API promises exact pagination by eligibility, designing a data source that can filter accurately at the relevant point in time and permission scope.

**Caution:** Post-filtering via an external API can return fewer than `pageSize` items even when qualifying records follow. Never report `hasNext=false` merely because the first candidate batch lacked enough matches.

### 11.4. UI Rules After Proper Pagination

Once a screen receives a page of 20 **authorized** orders and simply wants to highlight orders exceeding a threshold, Java/JavaScript can **decorate** the results. If filtering hides items, clarify whether the UI is "hiding within the loaded page" or "paginating the entire filtered set"; those are two different contracts.

## 12. Hybrid Architecture: Push Down Feasible Predicates, Filter the Rest

When part of the criteria can run in the database while another part must run in Java, do not start with `findAll()`.

Suppose the requirement is to find orders that:

- Belong to the current tenant.
- Are within the last 30 days.
- Have status `PAID`.
- Have a `riskScore` computed by a complex Java service.

The first three predicates can be pushed down; the last requires special handling.

```mermaid
flowchart TD
    A["Request to find qualifying orders"]
    B["Validate permissions, tenant, filter, sort"]
    C["SQL WHERE tenant/status/time\nreturns candidates in batches"]
    D["Evaluate Java rule on candidates"]
    E{"Collected size+1\nmatching items?"}
    F["Return page + hasNext"]
    G{"More candidates and\nwithin scan limit?"}
    H["Fetch next batch via cursor"]
    I["Return bounded result\nor hand off to job"]
    A --> B --> C --> D --> E
    E -->|Yes| F
    E -->|No| G
    G -->|Yes| H --> D
    G -->|No| I
```

### 12.1. Do Not Equate "Hit Scan Quota" with "No More Data"

Suppose each request is budgeted to evaluate at most 500 candidates. If after 500 candidates only 15 orders pass the rule while `pageSize` is 20, the service **has no basis** to return `hasNext=false`.

You need an explicit contract, such as:

- Returning a "partial result" along with a continuation token to resume scanning.
- Raising the work budget within controlled limits if SLAs allow.
- Offloading to an asynchronous job to materialize the qualifying set.
- Rejecting overly expensive filter requests with a clear limit/error message.
- Periodically updating a read model so the rule becomes a source-queryable filter.

Never silently turn "quota exceeded" into "no more records."

### 12.2. Cursors Must Track Evaluated Candidates

If filtering a batch of candidates and then fetching the next batch, the cursor should mark **the last candidate evaluated**. However, once `size + 1` **Java-passing records** are collected, be careful not to consume the extra valid item without preserving a way to resume from it on the next page.

A safe design must specify:

- Where the new cursor is anchored.
- Whether the extra valid item is held or re-read.
- Whether the Java rule is deterministic and stable within the pagination window.
- Whether candidate order is total and keys are immutable.
- Whether resuming from the cursor can proceed without skipping qualifying records.
- Whether results can change between requests if the rule calls external APIs.

**Avoid loops like "while items < size fetch batch, then set `hasNext = fetched.size() == batchSize`":** that does not prove at least one *post-Java-filtered* record remains.

## 13. Source Filtering, Offset Pagination, and Keyset Pagination

### 13.1. Offset

```sql
SELECT id, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :size_plus_one OFFSET :offset;
```

The filter conditions sit **before** the window in query semantics. That is the minimum requirement for page size and `hasNext` to reflect the PAID set at read time.

Yet offset still has two limits:

1. **Deep offset** can incur high cost scanning and skipping many rows.
2. **Data mutations** between requests can shift positions and cause duplicates or omissions, even when the query filters properly at the source.

### 13.2. Keyset/Cursor

With descending sort on `created_at, id` (both non-null, unique pair), the query resumes after the last seen item:

```sql
SELECT id, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :size_plus_one;
```

This avoids skipping N rows ahead of the cursor and eliminates many duplicates caused by insertions at the top of the list.

**Keyset does not automatically create an absolute snapshot:** if rows change `status`, `created_at`, or late-arriving data appears behind the cursor, the traversed set can still shift. Keep filter conditions consistent across requests and validate cursor tokens for tenant, filters, sort order, expiration, and integrity.

### 13.3. Watch Out for `WHERE` Placement and SQL Order

Sometimes developers place a filter inside an outer query **after** a subquery has already limited rows:

```sql
SELECT *
FROM (
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = :tenant_id
    ORDER BY created_at DESC, id DESC
    LIMIT 20
) AS first_page
WHERE status = 'PAID';
```

This is **filtering after LIMIT right inside SQL**, producing short pages just like Java post-filtering. Having a condition inside SQL does not automatically make it right: check **operation semantics** and `LIMIT` placement.

Right way:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

## 14. Filtering and COUNT: Counting Which Set?

If the UI needs `totalElements` of PAID orders, the count query must share the exact same predicates:

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

If the list query filters PAID while count counts all tenant orders:

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id;
```

then total describes **a different set**. The API might report "2,000 orders" while the list contains only 120 PAID orders.

If Java filters after loading **20 arbitrary orders**, `paid.size()` is only the PAID count within **the 20 fetched candidates**, not the tenant-wide PAID total.

### 14.1. COUNT After JOIN Also Requires the Right Unit

```sql
SELECT count(*)
FROM orders o
JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id
  AND l.sku = :sku;
```

This can count multiple rows for the same order if it has multiple lines with that SKU. When paginating by **orders**, use `EXISTS` or `COUNT(DISTINCT o.id)` according to intent, rather than summing joined rows and calling it "total orders."

### 14.2. HasNext and Count Are Not the Same Problem

For a "Load more" button, a single query with `LIMIT size+1` after **all source-side filters** usually suffices. If the UI needs "Page 3/80," compute the total per contract—whether exact count, labeled estimate, or snapshot as required.

Omitting `COUNT(*)` saves work in many cases, yet it is no substitute for filtering properly before pagination.

## 15. NULL, String Comparisons, and Data Types: Two Layers Can Yield Different Results

Not every Java predicate maps directly to an equivalent SQL predicate.

### 15.1. NULL in SQL

SQL uses **three-valued logic**: TRUE, FALSE, and UNKNOWN. In `WHERE`, only rows evaluating to TRUE are selected.

```sql
WHERE deleted_at = NULL
```

does not test for null; use:

```sql
WHERE deleted_at IS NULL
```

In Java:

```java
order.deletedAt() == null
```

is a boolean check distinct from writing `column = NULL` in SQL. When translating predicates across layers, clarify **absence**, **null**, and **default values**.

### 15.2. Enums, Case Sensitivity, Diacritics, and Collation

```java
name.toLowerCase(Locale.ROOT).contains("headphones")
```

and:

```sql
WHERE name ILIKE '%headphones%'
```

can yield different result sets due to Unicode case folding, collation, accent handling, and DBMS matching semantics. Never claim two expressions are equivalent without testing against real data and locales.

### 15.3. Decimals and Money

In Java, `BigDecimal.equals()` checks scale as well, whereas `compareTo()` compares numeric value:

```java
new BigDecimal("19.0").equals(
    new BigDecimal("19.00"))       // false

new BigDecimal("19.0").compareTo(
    new BigDecimal("19.00")) == 0   // true
```

For SQL `NUMERIC`, numeric comparisons follow database numeric semantics. If a price filter moves into Java and accidentally uses `equals()` instead of `compareTo()`, results can be wrong even when every row was loaded.

The contract should specify currency, scale, rounding, bounds, and comparison semantics.

### 15.4. Time and Time Zones

Java `Instant` represents an absolute point in time; PostgreSQL `TIMESTAMPTZ` stores an instant as a timezone-aware timestamp. Meanwhile, data like "date of birth" or "local delivery calendar date" should follow **calendar date** and business time zone rules.

If an API filters "orders on April 10 in local time," the application must convert the day into a range:

```sql
WHERE created_at >= :start_instant
  AND created_at <  :end_instant
```

Compute both bounds in the contracted time zone; never assume UTC midnight or simply add 24 hours for every day in regions with daylight saving time.

## 16. Filtering When Data Changes: Snapshots and Transactions

A `SELECT ... WHERE ... ORDER BY ... LIMIT ...` in PostgreSQL under `READ COMMITTED` generally reads a snapshot of committed data as of statement start.

If a repository loads bulk data across multiple SQL statements and filters in Java, each statement under `READ COMMITTED` can see a different snapshot. The materialized candidate set becomes a **composite of multiple read points**.

```mermaid
sequenceDiagram
    participant API as Java API
    participant DB as Primary DB
    participant W as Other writer

    API->>DB: SELECT batch 1
    DB-->>API: A, B, C
    W->>DB: COMMIT status change on D
    API->>DB: SELECT batch 2
    DB-->>API: D, E, F at new snapshot
    Note over API,DB: Java filters a set assembled from multiple reads
```

If the business requires a **fixed set at time T0** (e.g., an audit export), a single ad-hoc query or post-load filter is insufficient. You must design:

- `REPEATABLE READ` snapshot inside a controlled server-side transaction, where appropriate.
- An export job / materialized IDs and, if needed, a content snapshot at the cutoff point.
- A versioning/cursor mechanism per the data contract.
- Reconciliation for counts, errors, duplicates, and retention of exported artifacts.

**Do not keep a transaction open across a multi-minute user pagination session** just to give Java a stable list. Long transactions tie up connections and increase MVCC/vacuum pressure.

### 16.1. DB Filtering Still Does Not Guarantee Multiple Pages Share One Snapshot

Even if every page uses `WHERE status='PAID'`, two separate requests can read different snapshots. If a new order appears at the top or an order is deleted/leaves the filter, offsets can duplicate or skip rows.

Thus there are two separate requirements:

1. **Per-query filtering accuracy:** WHERE applies before LIMIT.
2. **Multi-query browsing consistency:** total ordering, cursor, or snapshot matching the promised level.

Pushing filters down to the DB solves (1) and aids performance; it does not fully solve (2) on its own.

## 17. Source-Side Filtering Has Costs and Limits Too

Optimization is not always "turn every rule into SQL."

### 17.1. Hard-to-Optimize Predicates

For example:

```sql
WHERE very_expensive_function(payload) = true
```

If the function is CPU-intensive, unindexable, and runs over millions of rows, the DB can become a bottleneck. Pushing heavy computation into the database reduces bandwidth while shifting heavy load onto a critical, harder-to-scale-out resource.

Consider alternatives:

- Precomputing a **computed/materialized field** under versioned data rules.
- Building a dedicated read model for querying.
- Batching the work.
- Using a search/analytics engine when suited to the workload.
- Having Java process a small, safely pre-filtered candidate set.

### 17.2. Non-Sargable Predicates

An expression can prevent standard indexes from working effectively. Before adding an expression index or rewriting the query, verify **semantic equivalence** and measure via query plans.

Do not swap `LOWER(name)` for another comparison and accidentally change case-sensitivity rules; verify collation and search requirements.

### 17.3. Large-Scale Filtering and Aggregation

An aggregation query may need to read many rows or execute complex JOINs even if it returns only a few groups. Filtering in the database may still be architecturally right, yet analytical workloads may require replicas, materialized views, columnar stores, or dedicated analytics systems to avoid competing with OLTP transactions.

### 17.4. Remote Storage Does Not Support Arbitrary Predicates

A key-value store primarily designed for key lookups cannot efficiently filter by fields buried inside a blob value. If the application repeatedly fetches huge numbers of keys to filter in Java, it signals a **mismatch between storage model and access pattern**.

Solutions include secondary indexes, read models, redesigning keys, or choosing a different database. Do not try to fix every query by pulling the entire key–value space into the JVM.

## 18. Predicate Pushdown in Other Storage Systems

"Filtering at the source" is not unique to SQL:

| Data source | Potential filtering mechanism | What to check |
|---|---|---|
| Relational database | `WHERE`, `EXISTS`, indexes, partition pruning | Query plan, constraints, isolation, indexes |
| Document store | Field query filters, nested field indexes | Embedded vs. referenced docs, query semantics, transaction scope |
| Search engine | Term/range/filter queries, inverted indexes | Refresh lag, permissions, relevance, and total hits |
| Wide-column store | Partition/clustering keys, query-first schema | Hot partitions, non-key filters, scan cost |
| Graph store | Node/edge property filters, traversal constraints | Traversal depth, supernodes, transaction semantics |
| Columnar/Parquet query engine | Column pruning, predicate pushdown, row-group metadata | Which columns/row groups get skipped, supported filter types |
| Object storage (blobs) | Object key lookup, secondary metadata/index if present | Cannot automatically query arbitrary fields inside bytes |

For instance, a Parquet reader can skip row groups that cannot satisfy a range predicate using stored statistics. Yet if metadata is unhelpful or the format/connector lacks pushdown support, the engine still reads lots of data. Actual pushdown capability depends on the tool, format, and predicate.

**Never assume from a database or format's name that every filter runs cheaply at the source.** Always measure.

## 19. Projection: Reducing Fetched Data Even When Filters Are Right

Filtering in the database is crucial, yet if Java needs only `id` and `status` while the query still runs:

```sql
SELECT *
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
LIMIT 20;
```

the driver transfers unnecessary columns, potentially including large payloads or sensitive data. Select only needed columns:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

**Projection** (*selecting columns*) and **predicates** (*selecting rows*) are two independent optimizations:

- Predicates reduce **the number of rows**.
- Projection reduces **the columns/bytes per row**.
- LIMIT/Keyset caps **the rows per page**.

In Spring Data, interface-based or DTO projections avoid materializing full entities when supported by the query/mapping. Watch out for lazy relations and converters that trigger extra queries.

## 20. JDBC Streaming and Memory Limits

Some assume "just stream `ResultSet` instead of loading a `List` and everything is fine." Streaming reduces **JVM heap usage**, but it does not automatically solve everything:

- The database still executes the query, filtering and sorting per its plan.
- If the query lacks a `WHERE` clause and scans all rows, the network still transfers massive volumes.
- Open `ResultSet`/cursors can hold connections and transactions open for a long time.
- In PostgreSQL JDBC, fetch size, transaction mode, and driver configuration govern cursor-based fetching; never assume `setFetchSize(n)` always changes wire transfer behavior.
- If you need the total across the entire Java-filtered set, you still must evaluate the full set or maintain a derived source.

Streaming works for **controlled batch processing**, provided timeouts, caps, connection management, backpressure, and commit/retry rules are in place.

### 20.1. Java Filtering After Batch Fetching

When processing a large stream of candidates, do not accumulate them all into a `List` to sort. Process sequentially per batch and emit results. However, if the task has side effects, you need idempotency and checkpoints; if the job itself deletes or updates the status of rows it iterates over, `OFFSET page++` can **skip rows**.

A standard strategy for destructive jobs is repeatedly fetching the first qualifying batch or using keyset/`SKIP LOCKED` with explicit boundaries and locking.

## 21. Measuring Cost: DB, Network, Java, and Latency

A useful benchmark separates these components:

| Component | Filtering at the source | Filtering after fetching |
|---|---|---|
| Rows examined by DB | Depends on indexes/plan/filters | Depends on initial query; may have to read far too many |
| Rows transferred over network | Usually close to returned count | Can be vastly higher |
| Java objects created | Fewer with good projection | Many more, including discarded rows |
| Java heap/GC | Usually lower | Can spike sharply |
| DB CPU | Pays predicate evaluation cost | May save some DB math, at higher IO and network cost |
| p95/p99 latency | Good with suitable indexes/plans | Sensitive to large tenants and big fetches |
| Response size | Equals actual returned results | May look identical post-filter despite heavy backend cost |
| Pagination correctness | Straightforward within one statement | Broken if filtering after LIMIT without extra logic |

### 21.1. Data Transfer Illustration

Suppose a tenant has **500,000 orders**, each requiring about **400 bytes** to transfer/map (illustrative figure, excluding protocol/object overhead). If only **1%** pass the filter, loading the whole tenant transfers roughly **200 MB** of raw data before Java keeps **5,000** orders.

If the query only needs one page of 20 orders, `WHERE + LIMIT` drastically shrinks **returned** data. Still, the DB might read many internal rows if indexes are missing or sorting/filtering is complex.

**Do not treat this back-of-the-envelope math as a real benchmark.** Measure bytes transferred, rows read, object allocations, CPU, IO, and p95/p99 on realistic workloads.

### 21.2. PostgreSQL EXPLAIN

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, created_at
FROM orders
WHERE tenant_id = '00000000-0000-0000-0000-000000000001'::uuid
  AND customer_id = '00000000-0000-0000-0000-000000000002'::uuid
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Check:

- Does the plan use an index scan, bitmap scan, or sequential scan?
- Is there a Sort node? How many rows are examined and discarded?
- Buffer hits/reads, heap fetches, execution time?
- Is `LIMIT` applied to the right dataset?
- How do results vary between selective and unselective filters?
- Does the query degrade under high concurrency and write volume?

`EXPLAIN ANALYZE` executes the SELECT and consumes resources; do not run it indiscriminately in production. Also profile Java to measure mapping time, object allocations, GC, and remote call durations.

## 22. Rules for Freshness and Replicated Data

A read model in a search index may already be **pre-filtered** by status yet **lag behind** the primary source. For example, an order was canceled in the database, but the search index has not yet processed the event, so `status=PAID` on the index still matches the order.

In such cases:

- Predicates at the search engine are **source-side filtering on the search engine**, yet that source is a derived replica.
- Critical actions like charging money, reserving stock, or granting access must re-verify against the authoritative source.
- You need outbox/CDC, retries, and index-rebuild mechanisms.
- Track metrics for replication lag, event backlog, and data freshness.
- Enforce permission filtering at the right layer; never rely on stale indexes or late post-filtering to protect sensitive data.

**Filtering at the source does not automatically mean the data is up to date.** Know which source, snapshot, and consistency level are promised.

## 23. Testing to Catch Discrepancies Between Both Filtering Approaches

A test comparing `WHERE` and `stream.filter()` over 10 static rows is insufficient. Test across **datasets with filters, pagination, permissions, and concurrent updates**.

| Scenario | Data/Setup | What to verify |
|---|---|---|
| Filter before LIMIT | Interleaved NEW, PAID; small page size | SQL returns a full page of PAID orders |
| Java filter after LIMIT | Same dataset | Exposes short pages / inaccurate `hasNext` |
| Tied timestamps | Multiple rows sharing `created_at` | Sort has a unique tie-breaker |
| Tenant filtering | Two tenants with the same status | Neither loads nor returns cross-tenant rows |
| Combined filters | tenant + customer + status + date | Count, items, and `hasNext` share the same criteria |
| NULL | Some rows missing fields | SQL and Java follow intended semantics |
| Unicode/collation | Uppercase, accents, special chars | SQL vs. Java comparisons are verified |
| Decimals | `19.0` and `19.00` | No unintended `BigDecimal.equals()` bugs |
| Relation filtering | Order with multiple lines sharing SKU | No duplicated orders / miscounts |
| N+1 | Hundreds of orders with lazy lines | Query count does not scale unboundedly |
| Insert/delete across pages | Mutations before offset | Drift limits and cursor strategy understood |
| Expensive Java rule | Scan quota hit before enough items | Does not falsely report `hasNext=false` |
| Unsuitable DB index | Low-selectivity filter or leading `%` LIKE | Measurement and tuning plan exists |
| Replica data | Lag and split read timestamps | Never promises latest data when unsupported |
| Snapshot export | Concurrent mutations during export | Dataset and contents adhere to cutoff policy |

### 23.1. Test Illustrating the Post-LIMIT Filtering Bug

```java
@Test
void filteringAfterLimitCanProduceShortPage() {
    // Fixture in newest-first order:
    // A=NEW, B=PAID, C=NEW, D=PAID, E=PAID
    List<OrderSummary> firstTwo = fixtures.loadAnyStatus(2, 0);

    List<OrderSummary> wrong = firstTwo.stream()
        .filter(o -> "PAID".equals(o.status()))
        .toList();

    assertEquals(1, wrong.size());

    // Correct repository filters PAID before LIMIT 2.
    List<OrderSummary> correct = fixtures.loadPaid(2, 0);
    assertEquals(2, correct.size());
    assertEquals(
        List.of(fixtures.idOf("B"), fixtures.idOf("D")),
        correct.stream().map(OrderSummary::id).toList()
    );
}
```

This JUnit template assumes fixtures run against a real database with matching sort conditions. Do not substitute mock `List`s for testing query plans and isolation.

### 23.2. Performance Testing

Integration/performance tests should run on sufficiently large datasets with multiple tenants and skewed status distributions.

Compare:

1. `SELECT ... WHERE ... ORDER BY ... LIMIT 20` with a suitable index.
2. Loading the entire tenant followed by Java filter/sort/limit.
3. `LIMIT 20` followed by Java filtering (to prove **non-equivalence of results**).
4. Relationship filtering via SQL `EXISTS` vs. lazy Java collections.
5. Cases where count and `hasNext` diverge under filters.
6. Reading from a read replica under lag, if replicas are used in production.

Measure **correctness** and resources: SQL count, DB rows examined, network bytes, memory allocations, GC, p95/p99, query timeouts, and error rates. A fast filtering approach that drops rows is not a valid optimization.

## 24. Common Misconceptions to Avoid

**"Java Streams are fast, so loading everything and filtering is fine."** Streams make code readable, not free of network transfer, object instantiation, and heap retention costs.

**"Putting `LIMIT 20` first and filtering PAID guarantees up to 20 PAID orders."** Literally "up to," yes—but it fails to return 20 when enough PAID rows exist, breaking `hasNext` and pagination.

**"Having `WHERE` means the DB reads only the returned rows."** No. The optimizer may still scan, join, sort, or traverse indexes to determine the result set.

**"Pushing filters to the DB is always faster."** Not universally. Expensive UDFs, missing indexes, low-selectivity filters, or engines lacking pushdown can overload the DB.

**"Filtering tenants after fetching and before responding is safe enough."** No. Unauthorized data has already entered the application, logs, caches, and internal processing.

**"`findAll().stream().filter(...)` automatically turns into SQL WHERE."** Not with standard `List.stream()`; fluent APIs may look similar while having completely different execution semantics.

**"SQL WHERE and Java predicates always produce identical results."** No, if null handling, time zones, collations, numeric scales, or rule semantics differ.

**"Pushing filters to SQL fixes all pagination bugs when data mutates."** It ensures filtering precedes LIMIT per statement, yet offsets can still drift across requests.

**"Running `COUNT(*)` after fetching 20 rows tells you the total."** Counting over 20 objects tells you only how many matched within **those 20 objects**, not the whole source.

**"Fetching a big batch of candidates guarantees enough matches."** With post-filter rules, fetching any fixed number of candidates does not prove you reached the end of qualifying items.

**"Filtering on a search index guarantees valid business decisions."** Indexes can lag; financial or authorization decisions must verify against the authoritative store.

**"Projection is a micro-optimization; `SELECT *` is fine for convenience."** On rows with JSON/BLOB/PII columns, fetching only needed fields drastically cuts load and leak risks.

## 25. Practice Exercises

### Exercise A — Two Orders of Filtering and Pagination

Orders in sequence are `A(NEW), B(PAID), C(NEW), D(PAID), E(PAID), F(CANCELLED), G(PAID)`, with page size 2.

1. If SQL runs `LIMIT 2 OFFSET 0` over all orders and Java filters PAID, what does page 1 return?
2. If `WHERE status='PAID'` applies before LIMIT, what do page 1 and page 2 return?
3. Why is `hasNext = filtered.size() == pageSize` wrong?
4. Write the `LIMIT size+1` query for the PAID set.

### Exercise B — Date Filtering and Indexes

An `orders(created_at TIMESTAMPTZ)` table has an index on `created_at`. The API must filter orders for a local calendar day.

1. Why might `created_at::date = :day` fail to utilize a regular index effectively?
2. Convert the local day into a `[start, end)` interval in the business time zone.
3. Write the query using range predicates and a suitable index.
4. Explain the risk of naively adding 24 hours on a DST transition day.

### Exercise C — Relationship Filtering and N+1

Need to list the 20 newest orders containing SKU `BOOK-01`.

1. Why can loading 20 orders first and filtering lines return short pages?
2. Why can calling `o.getLines()` on 20 lazy entities emit N+1 SQL queries?
3. Write `EXISTS` against `order_lines` and propose a supporting index.
4. If using JOIN, how do you avoid multiplying rows and miscounting orders?

### Exercise D — Multi-Tenant Security Filtering

An API uses `repository.findAll()` followed by a Stream filtering `tenantId`.

1. Analyze the risk of unauthorized data entering the JVM before filtering.
2. Design a repository enforcing tenant/authorization predicates at the data source.
3. State when Row-Level Security (RLS) should be considered.
4. Write tests ensuring `items`, `count`, and `hasNext` do not leak unauthorized data.

### Exercise E — Business Rules Only Available in Java

A risk engine must run a Java algorithm per order. Among 1,000 candidates, 5% pass, and the API wants 20 orders per page.

1. Which predicates should be pushed down first?
2. Why is fetching 21 candidates and filtering in Java insufficient to compute `hasNext`?
3. Design a candidate-scanning cursor with quotas and timeouts.
4. When quota runs out before collecting 21 passing orders, how should the API represent the result?
5. When should you build a read model with a precomputed eligibility field?

### Exercise F — SQL vs. Java Discrepancies

Need to filter price `>= 19.00` and `deleted_at IS NULL`.

1. What is the difference between `BigDecimal.equals()` and `compareTo()`?
2. Why does SQL `column = NULL` fail to match nulls?
3. Write the corresponding WHERE clause and Java predicate.
4. Test values `19.0`, `19.00`, `18.99`, and null.

### Exercise G — Benchmark Comparison

A tenant has 300,000 orders, 2% `PAID`. The API displays only the 25 newest orders.

1. Compare loading all orders then Java filtering against SQL `WHERE + LIMIT`.
2. Which metrics should be measured across the DB, network, and JVM?
3. Under what conditions must the DB still read/sort many rows despite `LIMIT 25`?
4. Which composite index might fit if the query also filters by tenant?
5. Why can testing on few records lead to wrong conclusions?

### Exercise H — Filtering from a Read Replica

A query filters `status=PAID` on a read replica, while the primary just updated that order's status to `CANCELLED`.

1. Why can the replica still return `PAID`?
2. Does filtering again in Java fix that stale state?
3. Which source must be used when making payment or fulfillment decisions?
4. Which metrics track freshness and replication backlog?

### Exercise I — Offset Deletion Job

A job selects 100 `EXPIRED` rows using `LIMIT 100 OFFSET page*100`, deletes them, and increments `page`.

1. Illustrate how remaining rows shift positions after deletion.
2. Why are some rows skipped even though `WHERE state='EXPIRED'` is valid?
3. Propose repeatedly taking the first batch or using keyset/`SKIP LOCKED`.
4. What constraints are needed for idempotency, transactions, retries, and reconciliation?

## 26. Checklist for Designing Filtering in Java Persistence

1. **Result unit:** Are you filtering orders, line items, documents, events, or groups?
2. **Authoritative source:** Is data coming from primary, replica, cache, search index, or read model?
3. **Permission scope:** Are tenant/user/role constraints applied **before loading sensitive data**?
4. **Predicates:** Which conditions can be expressed accurately by SQL/the query engine?
5. **Semantics:** Do null, enums, money, time zones, and Unicode/collation agree between Java and the store?
6. **Relationships:** Are `EXISTS`/JOINs used properly instead of loading collections and filtering in Java?
7. **Indexes:** Do filters and sorts have fitting indexes, verified by selectivity and `EXPLAIN`?
8. **Projection:** Are you selecting only the columns actually needed?
9. **Ordering:** Is there a total `ORDER BY` with a unique tie-breaker?
10. **Pagination:** Does filtering happen **before `LIMIT/OFFSET`** in query semantics?
11. **HasNext/count:** Are they computed over the exact same filtered set, permissions, and pagination unit?
12. **Offset/keyset:** Are limitations under concurrent data changes documented?
13. **Post-filtering:** If Java filtering is required, are candidate batches bounded with quotas and partial-result rules?
14. **Concurrency:** Do multiple reads require sharing a snapshot/transaction per business goals?
15. **Derived data:** Replicas and search indices can lag; do critical mutations verify against the authoritative source?
16. **Performance:** Have you measured DB CPU/IO, network bytes, object allocations, GC, and p95/p99?
17. **Security:** Are prepared statements, sort allowlists, read authorization, and log redaction in place?
18. **Testing:** Do tests cover filters interleaved with LIMIT, counts, nulls, Unicode, cross-tenant isolation, N+1, concurrent changes, and large datasets?

**Conclusion:** Filtering at the data store narrows the dataset **before network transfer, Java object construction, and pagination**, giving indexes and optimizers room to work while reducing the risk of loading unauthorized records. Filtering in Java remains appropriate for small, already-bounded, authorized sets or rules that cannot be pushed down. However, **filtering after the database applies `LIMIT/OFFSET` is not equivalent to filtering before pagination**. Define the result set and API contract first, push accurate and safe predicates down to the data source, and handle any remaining Java filtering with bounded, tested, and monitored strategies.
