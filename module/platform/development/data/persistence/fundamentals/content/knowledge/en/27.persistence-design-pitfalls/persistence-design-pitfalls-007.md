# Loading All Data to Filter or Paginate in Memory

## 1. A Page Displays 20 Orders, Yet Java Loads 200,000 Orders

A Java API serves a **"Paid Orders"** page. The client asks for the 20 most recent orders for a tenant. Instead of letting PostgreSQL filter and limit, the application calls `findAll()`, loads every order, and uses a Java Stream:

```java
// ANTI-PATTERN ILLUSTRATION — do not use in production APIs.
List<OrderEntity> all = orderRepository.findAll();

List<OrderEntity> page = all.stream()
        .filter(o -> tenantId.equals(o.getTenantId()))
        .filter(o -> "PAID".equals(o.getStatus()))
        .sorted(Comparator.comparing(OrderEntity::getCreatedAt)
                .reversed())
        .skip(40)
        .limit(20)
        .toList();
```

The returned result has 20 items, yet **the database may have sent hundreds of thousands of rows** across the network, the JVM allocated hundreds of thousands of objects, and memory had to hold a massive list just for a small page.

With 10 API instances and 100 concurrent requests each loading the same huge dataset, the application can also strain **connection pools, heap, garbage collection, network bandwidth, and database CPU**. What initially looks like a UI pagination issue can escalate into a system-wide outage.

This topic belongs to the **Design Pitfalls** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module: learning to place persistence boundaries so Java fetches only needed data, understanding queries, indexes, transactions, isolation, tenant security, and performance measurement. This lesson distinguishes **database-side filtering/pagination**, **intentional filtering on small bounded datasets**, and **streaming processing**—three approaches with very different resource contracts.

> **Principle:** When an API needs a small page from durable storage, push filters, sorting, and page limits expressible in SQL down to the database. Never load the entire dataset just for Java to decide which few elements to keep.

## 2. How Does "In-Memory Pagination" Differ From Database Pagination?

Suppose the dataset holds `N` orders; the API needs `P` orders per page where `P ≪ N`.

| Aspect | Load Everything Then Filter in JVM | Filter and Paginate in Database |
| --- | --- | --- |
| Data database must examine | Often must read large portions or all of N | Depends on indexes, planner, and selectivity |
| Rows sent over JDBC | Typically all N | Typically at most P (or P+1 to check next page) |
| Java objects allocated | Potentially O(N) objects/entities | Roughly O(P) rows/DTOs per result |
| Sorting | Potentially O(N log N) in JVM | Executed by DB, can leverage indexes to avoid sorting |
| Scope security | Risks loading other tenants into process memory | Authorization predicates enforced in SQL/RLS |
| Application memory | Grows with N, plus ORM/collection overhead | Scales primarily with P and displayed fields |
| When N grows 10× | API memory and latency degrade proportionally | Can remain stable with proper indexes and queries |

"Filtering in the database" **does not guarantee queries are always fast**. Filtering on an unindexed expression or requesting deep pages via `OFFSET` still forces PostgreSQL to scan, compute, or skip many rows. Even so, returning just one page avoids transferring excess data over JDBC and allocating hordes of JVM objects.

Estimating network transfer cost:

\[
\text{bytes over network} \approx \text{rows returned} \times \text{average row size}
\]

For example, assuming 200,000 orders averaging 1 KiB of selected columns per row: transferring all rows is roughly **200 MiB**, even before protocol, Java object, string, and ORM overhead. Returning 20 orders is roughly **20 KiB** of row payload under the same assumption. This is an **illustrative calculation**, not a real benchmark; row width, caching, encoding, query plans, and JVM heap can alter actual measurements substantially.

## 3. Data Model Used Throughout

Using PostgreSQL with a multi-tenant orders table. All IDs use UUIDs, and timestamps are non-null for deterministic ordering:

```sql
-- Create only in a test database.
CREATE TABLE demo_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total NUMERIC(18, 2) NOT NULL CHECK (total >= 0),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);

-- Supports general listing per tenant.
CREATE INDEX ix_demo_orders_tenant_recent
ON demo_orders(tenant_id, created_at DESC, id DESC);

-- Supports listing per tenant + status.
CREATE INDEX ix_demo_orders_tenant_status_recent
ON demo_orders(tenant_id, status, created_at DESC, id DESC);
```

Suppose the API has two use cases:

1. `GET /orders?status=PAID&page=2&size=20`: display one page, **newest first**, optionally needing total page count.
2. `GET /orders/feed?status=PAID&cursor=...`: load next 20 orders after the last mark, without needing total page count.

`tenant_id` must come from the **authenticated principal/session**, never trusting a self-declared request parameter. Having globally unique primary key `id` provides a tie-breaker when multiple orders share the same `created_at`. If a real system uses a composite primary key `(tenant_id, id)`, all queries/constraints/indexes must be adjusted accordingly.

The indexes in this example are **candidates based on query patterns**, not advice to add both indexes to every table. Indexes increase INSERT/UPDATE, WAL, storage, and maintenance costs; measure workloads before deploying.

## 4. Dissecting the `findAll()` Then `filter/skip/limit` Anti-Pattern

```java
// Avoid: unbounded query with no predicates and no limit.
List<OrderEntity> orders = orderRepository.findAll();

long totalPaid = orders.stream()
        .filter(o -> tenantId.equals(o.getTenantId()))
        .filter(o -> "PAID".equals(o.getStatus()))
        .count();

List<OrderEntity> page = orders.stream()
        .filter(o -> tenantId.equals(o.getTenantId()))
        .filter(o -> "PAID".equals(o.getStatus()))
        .sorted(Comparator.comparing(OrderEntity::getCreatedAt)
                .thenComparing(OrderEntity::getId).reversed())
        .skip(1_000)
        .limit(20)
        .toList();
```

This snippet causes several simultaneous issues:

- `findAll()` typically issues a query without `WHERE`/`LIMIT`; depending on provider, it hydrates huge numbers of managed entities along with relations/metadata.
- Two `stream()` passes iterate through the collection in the JVM to compute both `totalPaid` and `page` instead of using DB optimizations.
- `sorted()` must examine items before `skip()`; `.limit(20)` **does not** cause the DB fetch to retrieve only 20 rows.
- `LAZY` associations accessed inside mappers/serializers can trigger **N+1 queries**, compounding the outage.
- Large entity lists remain tracked by the JPA persistence context for dirty checking; calling `clear()` afterward reduces object retention, yet **does not fix the fetch-all design**.
- Data belonging to other tenants enters the application process before filtering, increasing exposure risk in logs, traces, heap dumps, or bugs.
- A single request can throw `OutOfMemoryError`, cause GC pauses, or hold connections too long if a transaction wraps list processing.

**Syntax note:** `Stream.skip()` and `Stream.limit()` are not SQL pagination. Placing them on an **already fetched** list cannot send criteria back to the database to shrink transferred rows.

### Dangerous Variant: Finding One Record After Loading Everything

```java
// Do not use this to look up a key in a large database.
Optional<OrderEntity> found = repository.findAll().stream()
        .filter(o -> orderId.equals(o.getId()))
        .findFirst();
```

Given a primary key, use `findById(orderId)` or query `WHERE tenant_id = ? AND id = ?`. To check **existence**, use an `EXISTS` query instead of fetching rows to filter. For counts, use scoped `COUNT(*)` instead of loading all objects.

## 5. Pushing Filtering, Sorting, and Limits Down to SQL

For page three (`page=2` if zero-indexed), size 20, status `PAID`:

```sql
SELECT id, status, total, created_at
FROM demo_orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
```

Key takeaways:

1. `WHERE` eliminates rows outside the tenant/status before building application results.
2. `ORDER BY created_at DESC, id DESC` guarantees deterministic ordering even when two orders share timestamps.
3. `LIMIT` caps **returned** rows; with a good query plan, the DB reduces work required.
4. `OFFSET` skips rows **after ordering**; it is not free on very deep pages.
5. Projections fetch only `id/status/total/created_at`, avoiding unnecessary payloads.

Placeholder `:tenant_id` uses named-parameter syntax from libraries/tools; plain JDBC uses `?`. Never concatenate `tenantId`/`status` strings directly into SQL.

### Counting Total Rows Is a Separate Query

If the UI requires total matching orders:

```sql
SELECT COUNT(*)
FROM demo_orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

The **exact same filter predicates** must appear in both page and count queries. Counting the whole table or forgetting tenant scope gives wrong page totals and leaks information about other organizations' data.

`COUNT(*)` over a large predicate still carries cost; returning one integer does not make it "free". If the UI does not genuinely need total page counts, return just `hasNext` by fetching `size + 1` rows.

## 6. JDBC: Server-Side Pagination, Parameter Binding, Small DTOs

Java 17+ example against PostgreSQL via `DataSource`. The repository accepts parameters already validated at the API layer, caps page size, and returns a compact DTO. This code can live in a Java class with appropriate package/DI wiring:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderPageRepository {
    private final DataSource dataSource;

    public record OrderRow(
            UUID id, String status, BigDecimal total, Instant createdAt) {}

    public OrderPageRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderRow> findPaidPage(
            UUID authenticatedTenantId, Instant fromInclusive,
            Instant untilExclusive, int page, int requestedSize)
            throws SQLException {
        if (authenticatedTenantId == null
                || fromInclusive == null || untilExclusive == null
                || !fromInclusive.isBefore(untilExclusive)
                || page < 0 || requestedSize < 1 || requestedSize > 100) {
            throw new IllegalArgumentException("Invalid page/filter");
        }

        long offset = Math.multiplyExact((long) page, requestedSize);
        if (offset > 10_000L) {
            throw new IllegalArgumentException(
                    "Deep pagination requires a cursor");
        }

        String sql = """
            SELECT id, status, total, created_at
            FROM demo_orders
            WHERE tenant_id = ? AND status = ?
              AND created_at >= ? AND created_at < ?
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?
            """;

        List<OrderRow> result = new ArrayList<>(requestedSize);
        try (Connection c = dataSource.getConnection();
             PreparedStatement st = c.prepareStatement(sql)) {
            st.setObject(1, authenticatedTenantId);
            st.setString(2, "PAID");
            st.setTimestamp(3, Timestamp.from(fromInclusive));
            st.setTimestamp(4, Timestamp.from(untilExclusive));
            st.setInt(5, requestedSize);
            st.setLong(6, offset);
            try (ResultSet rs = st.executeQuery()) {
                while (rs.next()) {
                    result.add(new OrderRow(
                        (UUID) rs.getObject("id"),
                        rs.getString("status"),
                        rs.getBigDecimal("total"),
                        rs.getTimestamp("created_at").toInstant()
                    ));
                }
            }
        }
        return result;
    }
}
```

Benefits of this approach:

- All request values are **bound** via `PreparedStatement`, avoiding arbitrary text concatenation.
- API bounds `requestedSize` and `OFFSET` depth, preventing pages requesting millions of rows.
- `Math.multiplyExact` with `long` prevents integer overflow; when policy thresholds are exceeded, switch to cursors.
- Hydrates at most 100 `OrderRow` instances instead of 200,000 entities.
- `try-with-resources` closes result sets, statements, and connections even on exceptions.

**Do not assume `setReadOnly(true)` automatically routes queries to a read replica**; connection routing depends on the `DataSource`/proxy. A SQL `SELECT` must still run on a source matching the freshness required by business rules.

## 7. JPA/Hibernate: Avoid `findAll()` and Pick Fetch Plans per Use Case

Spring Data JPA supports `Pageable` for in-query pagination. Assuming the application entity has `id`, `tenantId`, `status`, `total`, and `createdAt`, a DTO keeps only UI-needed fields:

```java
package com.example.persistence;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderSummary(
        UUID id, Instant createdAt, String status, BigDecimal total) {}
```

Spring Data repository:

```java
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    @Query(
        value = """
            SELECT new com.example.persistence.OrderSummary(
                o.id, o.createdAt, o.status, o.total)
            FROM OrderEntity o
            WHERE o.tenantId = :tenantId AND o.status = :status
            ORDER BY o.createdAt DESC, o.id DESC
            """,
        countQuery = """
            SELECT COUNT(o)
            FROM OrderEntity o
            WHERE o.tenantId = :tenantId AND o.status = :status
            """
    )
    Page<OrderSummary> findSummaries(
            @Param("tenantId") UUID tenantId,
            @Param("status") String status,
            Pageable pageable);
}
```

Calling from a service:

```java
int pageNumber = 2;  // Validated >= 0 at API.
int pageSize = 20;   // Validated 1..100 at API.

Page<OrderSummary> page = repository.findSummaries(
        authenticatedTenantId,
        "PAID",
        org.springframework.data.domain.PageRequest.of(pageNumber, pageSize));
```

This is an interface example; `OrderEntity`, package configuration, schema migrations, and Spring Data dependencies must exist in the application. The query uses a fixed `ORDER BY` to prevent clients picking arbitrary columns. Align sorting strategies if `Pageable` `Sort` is permitted; never let client-supplied sorts accidentally alter/override query logic with uncontrolled expressions.

`Page<T>` may issue an additional count query to build total elements depending on content and Spring Data optimizations. If total counts are unneeded, consider `Slice<T>` with an appropriate repository method; `Slice` typically reads enough to determine whether a next page exists without counting all rows.

**Never serialize JPA entities directly to JSON** letting serializers traverse multiple `LAZY` relations. That can trigger N+1 queries, DB overload, or expose unintended fields. Use purpose-built projections/DTOs and fetch plans.

## 8. Paginating Lists With Child Relations: Avoid Collection `JOIN FETCH` With `LIMIT`

Another version of over-fetching is trying to "fix N+1" by collection fetch-joining directly in a `Pageable` query:

```java
// ANTI-PATTERN for collection + pagination.
List<OrderEntity> orders = entityManager.createQuery(
        """
        SELECT o FROM OrderEntity o
        LEFT JOIN FETCH o.lines
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderEntity.class)
    .setParameter("tenantId", authenticatedTenantId)
    .setMaxResults(20)
    .getResultList();
```

One order can have many line items, so JOIN produces **multiple SQL rows per order**. Applying `LIMIT 20` directly to joined rows does not reliably return 20 orders. Hibernate may log warnings or paginate **in memory** after loading many rows, bringing back the original pitfall in disguise.

### Safer Two-Step Strategy

**Step 1 — Select parent page IDs:** fetch only 20 IDs scoped by tenant with stable ordering.

```sql
SELECT id
FROM demo_orders
WHERE tenant_id = :tenant_id AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
```

**Step 2 — Load parents/children belonging to that exact ID set** using a batched query or fetch join **without collection pagination**:

```sql
SELECT o.id, o.status, o.total,
       l.id AS line_id, l.sku, l.quantity
FROM demo_orders AS o
LEFT JOIN demo_order_lines AS l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id
  AND o.id IN (:page_order_ids);
```

Here `demo_order_lines` is an illustrative table if the app manages line items; the Section 3 schema omitted this table. Real systems need proper FKs and indexes on `order_id`, plus tenant predicates in join queries when data/keys require extra scoping.

**Step 3 — Re-order by the page ID list** in Java, since `IN (...)` **does not preserve ordering** of passed IDs. When JOIN returns multiple rows per order, group via maps to build clean DTOs while preserving orders with zero lines.

This strategy typically runs **2–3 SQL statements**, while step two touches at most 20 orders. Measure fan-out; if a single order has thousands of line items, paginate the child relation separately rather than loading all lines just because the parent count is small.

## 9. `OFFSET` Pagination: Reasonable for Shallow Pages, Costly for Deep Pages

Query pattern:

```sql
SELECT id, status, total, created_at
FROM demo_orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :page_size OFFSET :offset;
```

With `page_size = 20`:

| Page (0-based) | OFFSET | Meaning |
| ---: | ---: | --- |
| 0 | 0 | First 20 orders |
| 1 | 20 | Skip first 20 orders |
| 10 | 200 | Skip 200 orders |
| 1,000 | 20,000 | Skip 20,000 orders |
| 10,000 | 200,000 | Skip 200,000 orders |

Even with an index on `(tenant_id, created_at DESC, id DESC)`, the database may still have to **traverse skipped results** before emitting the target 20 rows. The query does not send 200,000 rows to Java, yet DB scan/skip work grows with depth.

This makes `OFFSET` suited primarily for:

- Admin screens with bounded page counts and jump-to-page-number needs.
- Moderate datasets where users view only the first few pages.
- Static snapshot reports needing simple numbered pagination.

Never allow clients to pass `page=999999999` forcing huge DB `OFFSET` scans. Enforce **max page size, max depth, and timeouts**, and consider cursor/keyset pagination for large results.

## 10. Keyset (Seek) Pagination: Continuing After the Last Record

Instead of telling the database "skip 200,000 rows", a cursor says **"fetch the next 20 rows after the last seen sort-key pair"**.

First page:

```sql
SELECT id, status, total, created_at
FROM demo_orders
WHERE tenant_id = :tenant_id AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

Suppose the last record returned to the client has:

```text
last_created_at = 2026-11-22T08:30:00Z
last_id         = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
```

Next page:

```sql
SELECT id, status, total, created_at
FROM demo_orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

PostgreSQL supports left-to-right **tuple/row comparisons**; when both columns are `NOT NULL` and both `DESC`, `(created_at, id) < (...)` corresponds to "coming after" the last pair in descending order. If sorting mixes `ASC/DESC`, uses `NULLS FIRST/LAST`, or complex expressions/collations, never copy this condition mechanically: derive the exact comparison matching the chosen order.

### Why Do We Need Secondary Key `id`?

Many rows can share identical `created_at` down to stored timestamp precision. If the cursor stores only `created_at`, rows sharing the last item's timestamp can **be skipped** on the next page. The `(created_at, id)` pair establishes total order when `id` is unique.

### Returning `hasNext` via `size + 1`

With page size 20, fetch up to 21 rows:

- 21 rows returned: return 20, `hasNext = true`, new cursor derived from the **20th returned row**.
- Up to 20 rows returned: `hasNext = false`.
- Zero rows: return empty list; emit no new cursor.

`hasNext` only reflects remaining rows **per that query's snapshot/observed state**. Later writes/deletes can alter the next page. Publish feed semantics clearly; keysets do not inherently provide an immutable snapshot across multiple requests.

## 11. A Cursor Is More Than a Timestamp or ID

A production API cursor should encode **query context**, not merely an ID:

```json
{
  "v": 1,
  "sort": "created_at_desc_id_desc",
  "filter": {
    "status": "PAID",
    "before": "2026-12-01T00:00:00Z"
  },
  "lastCreatedAt": "2026-11-22T08:30:00Z",
  "lastId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
}
```

This is an **illustrative decoded payload**. The API can encode it into an opaque token and HMAC-sign it to detect tampering; never embed secrets/keys inside cursors. Every attribute, limit, and tenant must remain **bound to the authenticated identity and current query policy**.

Essential rules:

1. **Never trust client-edited cursors:** validate token signature, version, value types, expiration, and filters.
2. **Never use cursor tenant to replace authentication:** active tenant comes from the principal; cursor must match tenant/scope.
3. **Do not change filters between pages** while reusing an old cursor: switching from `PAID` to `NEW` makes the sequence nonsensical.
4. **Do not lose time precision:** parsing/serializing timestamps must preserve DB precision to avoid dropping/skipping rows.
5. **Cap page sizes and cursor lifetimes:** prevent clients reusing tokens from outdated schemas/configs indefinitely.
6. **Version the format:** when changing sort keys or indexes, plan cursor migration rather than mis-decoding old cursors.

An opaque token **does not guarantee security** if it is merely Base64; that is encoding, not signing or encryption. If a cursor would contain sensitive fields, avoid putting readable client-decodable values inside the payload.

## 12. Filtering and Sorting Must Rest on Clear Business Contracts

### Filter in the Right Place

Avoid:

```java
// Loads everything then finds tenant; security scope applied too late.
repository.findAll().stream()
        .filter(o -> tenantId.equals(o.getTenantId()))
        .filter(o -> o.getTotal().compareTo(minTotal) >= 0)
        .toList();
```

Replace with:

```sql
SELECT id, total, created_at, status
FROM demo_orders
WHERE tenant_id = :authenticated_tenant_id
  AND total >= :min_total
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
```

With the `total` predicate, the tenant/time index from the sample schema may not be optimal. Query plans and selectivity dictate whether an extra index or column reordering is warranted. **Never create indexes for every optional filter** before measuring workloads.

### Sorting Must Be Stable

`ORDER BY created_at DESC` is insufficient when multiple orders share timestamps. Adding `id DESC` as a tie-breaker makes paging deterministic; however, **inserts/deletes/updates between requests** can still cause `OFFSET` duplicates/gaps.

When supporting multiple sort fields, enforce an API **allowlist**: `createdAt`, `total`, `id` per contract. Never let clients pass raw SQL `ORDER BY` or arbitrary column names concatenated into query text. Bind parameters protect only **values**, never column names or SQL keywords.

### Nulls, Collations, and Case Sensitivity

If a sortable column is nullable, explicitly specify `NULLS FIRST/LAST` and match the cursor predicate. Text sorting depends on collation/locale; Java `Comparator` ordering and PostgreSQL `ORDER BY` do not necessarily agree. Good practice keeps **one ordering authority**, typically the DB under the chosen collation.

Filters like `lower(email) LIKE ...` or `ILIKE` may need expression/trigram indexes depending on search style. Do not pull data into the JVM simply because SQL filters need tuning; settle semantics and query plans first.

## 13. Indexes Supporting Queries: Why Column Order Matters

For the query:

```sql
SELECT id, status, total, created_at
FROM demo_orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

A strong candidate index:

```sql
CREATE INDEX ix_demo_orders_tenant_status_recent
ON demo_orders(tenant_id, status, created_at DESC, id DESC);
```

In a PostgreSQL B-tree, the first two columns filter via **equality predicates** narrowing the index range, while trailing `created_at DESC, id DESC` can satisfy the query's ordering directly, avoiding large sorts.

If the system frequently lists **all statuses**, `(tenant_id, created_at DESC, id DESC)` is also valuable. Choosing one, both, or another index depends on query frequency, selectivity, write cost, and storage. Covering indexes with `INCLUDE` can reduce heap fetches in index-only scans, though index-only scans are never guaranteed due to the MVCC visibility map and actual queries.

**B-trees do not solve every filter.** Free-form JSON/text `contains` searches or geospatial distance queries often need dedicated tools/indexes. What matters is **placing set-oriented logic in the DB layer**, rather than dragging entire tables into the JVM to avoid query design.

### Measure With `EXPLAIN` Before Concluding

```sql
-- Test DB example only; substitute matching parameter values.
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, total, created_at
FROM demo_orders
WHERE tenant_id = '11111111-1111-4111-8111-111111111111'::uuid
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

`EXPLAIN ANALYZE` **executes the query** to measure; `SELECT` is read-only yet still consumes resources. Inspect:

- `Index Scan`/`Bitmap Heap Scan`/`Seq Scan` relative to table size and selectivity.
- `Sort`/`top-N heapsort` and memory, and whether the index already satisfies ordering.
- `actual rows`, `loops`, `Buffers: shared hit/read`, and actual execution time.
- `rows removed by filter` or heavy scanning despite a small `LIMIT`.
- Gaps between **estimated rows and actual rows** (stale stats misleading the planner).

An unused new index is not automatically a DB bug: on tiny tables or when most rows match, a sequential scan can be cheaper. Measure against representative data, statistics, and load; never force indexes or over-index just to see a line in a query plan.

## 14. New Mistake: Calling Streaming and Believing You Paginated

After noticing `findAll()` consumes excessive heap, some switch to `stream()` or JDBC `fetchSize` yet still process everything:

```java
// STILL WRONG if only 20 rows are needed while reading the whole large set.
try (Stream<OrderEntity> rows = repository.streamAllOrders()) {
    List<OrderEntity> page = rows
            .filter(o -> tenantId.equals(o.getTenantId()))
            .sorted(Comparator.comparing(OrderEntity::getCreatedAt))
            .skip(100_000)
            .limit(20)
            .toList();
}
```

Streaming **can reduce JVM buffering** when configured properly, yet:

1. It can still force the DB to scan and **transfer huge row counts** before knowing which items qualify.
2. Java `sorted()` on a stream must retain/buffer elements, negating streaming benefits.
3. JPA streaming and persistence contexts can still hold managed entities, or drivers can materialize results depending on settings.
4. Connections/result sets may stay open **for the entire processing duration**, raising pool occupancy and pinning transactions/snapshots.
5. Closing a stream never recovers wasted DB/network time.

**Streaming is a sequential data-transfer technique**, not a replacement for database pagination when an API needs one page.

### JDBC Fetch Size With PostgreSQL

In pgJDBC, cursor-based fetching normally requires a connection inside a transaction (e.g., `autoCommit=false`), an appropriate forward-only result set, and `fetchSize > 0`; exact behavior depends on driver, statement, and settings.

```java
// Suitable only for sequential jobs that MUST read the whole dataset.
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    c.setReadOnly(true);
    try (PreparedStatement st = c.prepareStatement(
            """
            SELECT id, status, total, created_at
            FROM demo_orders
            WHERE tenant_id = ?
            ORDER BY created_at, id
            """,
            ResultSet.TYPE_FORWARD_ONLY,
            ResultSet.CONCUR_READ_ONLY)) {
        st.setObject(1, authenticatedTenantId);
        st.setFetchSize(500);
        try (ResultSet rs = st.executeQuery()) {
            while (rs.next()) {
                // Process row-by-row in batches; do not accumulate all into a list.
                processOneRow(rs);
            }
        }
    }
    c.commit();
}
```

`processOneRow` is an illustrative job method, not a standard JDBC API. Large jobs need error handling, checkpoints, and strategies to avoid long-running transactions/snapshots. `setReadOnly(true)` does not auto-route to read replicas; source routing must be configured externally.

For paginated APIs, prefer `WHERE + ORDER BY + LIMIT`/cursors to **reduce processed rows right at the DB**.

## 15. When Is In-Memory Filtering Still Reasonable?

Not every `filter()` call is a bug. It fits when the **dataset is already small and strictly bounded**, or filtering touches only already-fetched data:

- Filtering a 20-item config list loaded at startup that does not grow with user data.
- Filtering 20 DTOs **already paginated by SQL** for a purely presentational rule, noting it can yield **fewer than 20 items** and does not represent an exact filtered page.
- Formatting transformations, display labeling, or small calculations on a bounded set.
- Analyzing a result set with tested, enforced resource caps.
- Offline batch processing **genuinely needing every item**, using streaming/checkpoints/backpressure rather than normal API requests.

Reasonable example:

```java
List<OrderRow> page = repository.findPaidPage(
        tenantId, fromInclusive, untilExclusive, 0, 20);

List<OrderCard> cards = page.stream()
        .map(o -> new OrderCard(
                o.id(), o.status(), formatForDisplay(o.total())))
        .toList();
```

Here Java **transforms a 20-row DB-bounded result**, rather than deciding filtering/pagination across the whole database. `OrderCard`/`formatForDisplay` illustrate presentation-layer helpers.

**Subtlety:** applying an extra `filter()` **after** SQL `LIMIT 20` for a condition belonging to the query contract can return 7 items even when 100 qualifying items sit in later rows. When **"20 matching items"** are required, filters must apply **before the limit** in the query (or use a properly designed continuation scan).

## 16. Consistency When Data Changes Between Pages

Consider two requests:

```text
T0  Page 1, LIMIT 20 OFFSET 0 -> O1..O20
T1  A new order O0 is inserted at the top of the list
T2  Page 2, LIMIT 20 OFFSET 20 -> O20..O39
                                         ^
                     O20 reappears due to shifted positions
```

Even with flawless PostgreSQL execution, positional **`OFFSET`** can return duplicates or miss items across requests as the dataset mutates.

Keyset pagination reduces "position shift from new rows inserted ahead of cursor", because it seeks by **sort keys**. Still, keyset does not provide an eternal snapshot: orders may be deleted, `status` changed, or `created_at` updated; rows can enter or leave positions relative to the cursor. Define the feed contract clearly:

| Business Requirement | Strategy to Consider |
| --- | --- |
| Live-updating list tolerating mutating sets | Keyset + stable sort keys, idempotent client handling |
| Jumping to page 10 in small/medium tables | Bounded `OFFSET`, indexes, and stable ordering |
| Report requiring a fixed snapshot | Transaction snapshot within one pass or dedicated export/named snapshot |
| Scanning all orders in batch | Keyset/checkpoint by stable key, or bounded streaming handling concurrent updates |
| List whose sort key changes often | Consider immutable sort keys, data snapshots, or explicit mutation-handling policies |

Under PostgreSQL `READ COMMITTED`, each normal `SELECT` sees a per-statement snapshot; the `COUNT` query and page query can observe different row totals under concurrent commits. If both must share the **exact same snapshot within one request**, a `REPEATABLE READ` transaction can fit—weighing longer snapshot hold times, MVCC retention, and load. Holding a DB transaction open across **multiple HTTP requests** is rarely a viable architecture.

## 17. Count, Slice, and Total Pages: Do Not Count Unless Needed

UIs often request "Page 2 / 50,000 pages", pushing repositories to run:

```sql
SELECT COUNT(*) FROM demo_orders
WHERE tenant_id = :tenant_id AND status = 'PAID';
```

Exact counts can traverse many index/heap entries depending on visibility and query plans, especially on large tables with dynamic filters. Returning a single integer **does not mean tiny DB work**.

Options:

- **Page + exact count:** use when product genuinely needs page numbers and data/performance allow it.
- **Slice + `hasNext`:** fetch `size + 1` rows to detect more pages without counting all rows.
- **Estimates or deferred counts:** only when UI accepts "about N results", clearly labeled non-exact.
- **Precomputed aggregates:** when business rules frequently require counts; design freshness and concurrency on the summary table.

**Never use `findAll().size()` instead of `COUNT`.** That ships massive data and objects into Java just to obtain one number.

If caching counts, state TTL/staleness explicitly. Never mix counts across tenants/filters or assume cached snapshots match every page under continuous writes.

## 18. Multi-Tenant Boundaries and Input Safety

Fetch-all-filter-in-Java is not just a performance bug; it is a **data-access boundary bug**. Omitting tenant scope in the query lets unauthorized data enter process memory before filtering.

A secure API layer needs:

1. Derive `tenantId` from the authenticated identity and current permissions.
2. Bind `tenantId` into **every data and count query**, including child fetches by ID set.
3. Validate `page >= 0`, `1 <= size <= maxPageSize`, and depth/budget caps.
4. Accept filters/sorts only from an **allowlist**; never concatenate SQL text from input.
5. Validate cursors/filters/tenants across pages; use integrity-protected tokens where needed.
6. Never emit DTOs/entities containing secret fields or other tenants' metadata.
7. Re-verify authorization on detail ID lookups, even with hard-to-guess UUIDs.

PostgreSQL **Row-Level Security (RLS)** can add defense in depth when properly designed and operated, yet never replaces scoped queries and tests. An application role bypassing RLS or mis-setting session tenant variables remains vulnerable.

With two-step pagination, scoping `pageIds` by tenant while **forgetting tenant in step two** becomes dangerous if IDs ever arrive from untrusted inputs or keys are not globally unique. Enforce access boundaries on every authoritative data path.

## 19. Cascading Impact on Heap, GC, Connection Pool, and Database

An endpoint returning only 20 DTOs can still burn huge resources when built wrong:

```mermaid
flowchart LR
    DB["PostgreSQL reads huge row set"] --> NET["Transfers heavy bytes over JDBC"]
    NET --> ORM["Hydrates many entities / collections"]
    ORM --> HEAP["Bloated heap / persistence context"]
    HEAP --> GC["GC pauses / latency spikes"]
    GC --> POOL["Requests hold connections longer"]
    POOL --> WAIT["Pool pending / timeouts"]
    WAIT --> RETRY["Client retries amplify load"]
    RETRY --> DB
```

This feedback loop can turn a bad query into a **retry storm and pool exhaustion**. Not every request traverses the exact chain; it depends on transaction boundaries, resources, pool behavior, and timeouts.

Observability should separate layers:

| Layer | Metrics / Traces | Question |
| --- | --- | --- |
| API | p50/p95/p99 latency, request size, page/size distributions | Are deep pages or broad filters driving slowdowns? |
| JDBC | Rows fetched, bytes, query span time | How many rows did DB send for a 20-item request? |
| ORM | Entity load count, collection fetch count, persistence context | Is there over-hydration or N+1? |
| JVM | Heap after GC, allocation rate, GC pauses, OOM | Are large entity lists pressuring memory? |
| Pool | Active, pending, acquire time, connection hold time | Are requests holding connections too long? |
| PostgreSQL | Actual rows, buffers, sort/temp I/O, CPU, query frequency | Are query plans and indexes appropriate? |
| Security | Tenant scope, query audits, returned/logged payloads | Any cross-tenant reads or field leaks? |

Never put individual `orderId`/`tenantId` values into high-cardinality **metric labels**; keep trace IDs in access-controlled logs with normalized query templates.

## 20. A Verifiable Before/After Measurement

Design a benchmark on a test database containing:

- 200,000 orders distributed across tenants, with one tenant having enough rows for pages 1, 100, and 1,000.
- `NEW/PAID/CANCELLED` statuses, with duplicate timestamps in clusters to exercise tie-breakers.
- Some rows with large payloads/child relations to measure over-fetching.
- Explicit JPA/DB cache settings; distinguish cold vs. warm runs.

Compare the same data and identical business outputs across options:

| Approach | Rows Sent Over JDBC | Objects Held in Java | Notes |
| --- | --- | --- | --- |
| `findAll()` + filter/sort/skip | Potentially 200,000 | Very large | Unacceptable for large list APIs |
| `WHERE` + `LIMIT 20 OFFSET 0` | Max 20 | ~20 DTOs | Strong candidate for early pages |
| `WHERE` + `LIMIT 20 OFFSET 200,000` | Max 20 | ~20 DTOs | DB may still traverse many skipped rows |
| Keyset with valid cursor | Max 21 when fetching `size+1` | ~21 DTOs | Avoids deep `OFFSET` cost; index/filter dependent |
| Streaming then JVM filter/sort | Potentially huge | Potentially still huge if sorting | Does not solve request pagination |

**Never treat the above as measured benchmark outputs.** Collect SQL traces and `EXPLAIN (ANALYZE, BUFFERS)`, measure p95/p99, row/byte counts, allocation/GC, CPU, pool waits, and response correctness.

A useful empirical report looks like:

```text
Use case: GET /orders?status=PAID&size=20
Rows matching filter: [measured]
SQL calls: [measured]
Rows returned by DB: [measured]
Rows returned by API: [measured]
DB time p95: [measured]
API time p95: [measured]
Allocated bytes/request: [measured]
Tenant + filter + sort correctness: PASS/FAIL
Concurrent update/pagination tests: PASS/FAIL
```

Never compare results only on 10 orders: at tiny scale, anti-patterns can look faster by skipping query overhead while hiding how they collapse when data grows a thousandfold.

## 21. Regression Testing: Stopping Anyone From Reintroducing `findAll()`

### Test Exact Counts, Ordering, and Tenant Isolation

Seed test PostgreSQL with tenant A having 45 `PAID` orders and 10 `NEW` orders; tenant B having 30 `PAID` orders. Deliberately create multiple orders sharing `created_at` with distinct `id`s.

Query tenant A pages with `size=20`:

1. Page 0 has exactly 20 A/`PAID` orders.
2. Page 1 has the next 20 orders, no overlap with page 0.
3. Page 2 has 5 orders, zero tenant B or `NEW` records.
4. Order matches `created_at DESC, id DESC`, including equal timestamps.
5. Total count equals 45 if API requires exact count.
6. Oversized `size`, negative `page`, or tampered cursors are rejected.

### Test Query Count and Returned Row Counts

In integration tests, use a proxy datasource or Hibernate statistics to ensure a page triggers expected SQL counts. Yet **counting SQL queries alone is insufficient**: a `SELECT * FROM demo_orders` is also **one query** yet can return the whole table.

Tests should therefore verify:

- SQL contains contracted `WHERE`/`LIMIT` or cursor predicates.
- Rows **returned by JDBC** match page size, not just the final list size.
- Zero `N+1` queries when mappers touch child relations.
- On larger datasets, heap/rows/latency do not scale linearly with total `N` at fixed page size.

### Test Data Changing Between Two Pages

1. Fetch page one (`size=20`) and save cursor from the last item.
2. Insert a new order with `created_at` newer than all prior orders.
3. Fetch next page with the cursor; verify no duplicate from position shifting.
4. Test a row with identical timestamp and smaller/larger ID; verify tie-breaking.
5. Change `status` or delete a row between requests; document accepted semantics.
6. Compare against `OFFSET` to observe the difference.

This tests the **pagination contract under concurrent changes**, not claiming keyset guarantees a fixed snapshot.

### Illustrative Structural Test With Spring Data

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;

// Fixture setup in isolated PostgreSQL test created 45 PAID orders for tenant A.
@Test
void listShouldReturnOnlyRequestedTenantPage() {
    Page<OrderSummary> result = repository.findSummaries(
        tenantA, "PAID", PageRequest.of(2, 20));

    assertThat(result.getContent()).hasSize(5);
    assertThat(result.getTotalElements()).isEqualTo(45);
    assertThat(result.getContent()).allMatch(
            row -> "PAID".equals(row.status()));
}
```

This is an **illustrative test method**: `repository`, `tenantA`, fixtures, and test dependencies belong in the real test class. Verify tenant isolation via fixture ID lists or query scoping; the example `OrderSummary` DTO omits `tenantId`. To prove zero cross-tenant leakage, assert returned IDs against the allowed ID set rather than checking `status` alone.

## 22. Designing Pagination APIs and Resource Limits

An operable API needs clear contracts:

| Attribute | Recommended Rule |
| --- | --- |
| `size` | Moderate default, hard maximum (e.g., 100 depending on product) |
| `page` | Clear 0-based or 1-based numbering; avoid off-by-one bugs |
| `sort` | Allowlisted options only; tie-breaker on unique key |
| `filter` | Executed in DB, bound parameters, tenant-scoped |
| `totalCount` | Returned only when needed; state whether exact or estimated |
| `hasNext` | Fetch `size+1` or matching metadata |
| `cursor` | Opaque, verified for integrity, version, tenant/filter/sort, and expiry |
| `timeout` | Coordinated API/DB overall deadline; no infinite retries |
| `deep paging` | Use cursors, cap offset, or provide dedicated export endpoints |
| `export` | Separate job with checkpoints, streaming/batching, and authz; never force list APIs to dump whole tables |

An `/orders/export` endpoint may legitimately export millions of rows; that is a **different goal** from a paginated list API. Exports belong in authorized, quota-limited background jobs or backpressured/checkpointed streams, never by letting users send `size=999999999` on list endpoints.

If clients ask to jump straight to the "last page" of a rapidly changing set, clarify count/snapshot costs; not every data model supports cheap, stable "last page" semantics.

## 23. Step-by-Step Fix for an Endpoint Loading Whole Tables

1. **Identify current behavior:** find unbounded `findAll`/`getResultList`, `stream.filter`, `skip/limit`, or mappers loading collections.
2. **Document UI contract:** tenant/permission scope, filters, ordering, page size, count/`hasNext`, tolerable staleness.
3. **Capture baseline metrics/queries:** data volume, SQL, rows returned, latency, heap, GC, pool usage.
4. **Build server-side queries:** `WHERE + ORDER BY + LIMIT/OFFSET` or keyset; project only needed columns.
5. **Select indexes and check plans:** measure index scans, sorts, rows examined, buffers, and latency on representative data.
6. **Handle child relations separately:** DTOs for lists, fetch join for details, or parent-ID paging then child fetch; never collection fetch-join directly with pagination.
7. **Check consistency/security:** tenant on all queries, matching filter in count, tie-breakers, concurrent change handling, cursor integrity.
8. **Cap resources:** max page size, deep-offset policy, timeouts, and retry budgets.
9. **Test and roll out gradually:** compare old/new outputs on fixtures, load test, watch p95/p99 and error rates.
10. **Monitor post-deploy:** alert on regressions in rows fetched/request, allocations, pool pending, deep-page queries, and N+1.

Code migration may require changing the response shape: from `List<OrderEntity>` to `Page<OrderSummary>` or `Slice<OrderSummary>`. Never cling to a "return all orders" contract just to avoid frontend edits; introduce a new paginated endpoint and migrate clients in phases.

## 24. Common Mistakes

1. **"Stream `limit(20)` makes the DB send only 20 rows."** False when Stream runs on a list already returned by `findAll()`.
2. **"The query runs only one SELECT, so it must be optimal."** One SELECT can still return hundreds of thousands of rows.
3. **"With an index, loading everything is still fast."** Indexes do not prevent Java from allocating objects or networks from transferring rows.
4. **"Switching the list to `Stream` fixes it."** Streams can still read all rows, hold connections open, and buffer during sorts.
5. **"`OFFSET 1,000,000` with an index is free."** The DB may still scan/skip massive row counts.
6. **"Timestamp alone suffices as a cursor."** Duplicate timestamps cause skipped rows.
7. **"`IN (ids)` preserves page order."** SQL guarantees no order without an appropriate `ORDER BY`.
8. **"Collection `JOIN FETCH` with `Pageable` always paginates in SQL."** ORMs can silently paginate in memory or warn/fail.
9. **"Computing count via `findAll().size()` saves a query."** Trades huge data and object allocations for one integer.
10. **"Rows carry `tenantId`, so filtering tenant in Java is enough."** Unauthorized data already entered process memory before filtering.
11. **"`ORDER BY created_at` gives absolute order."** Equal timestamps need a tie-breaker.
12. **"Page and count under `READ COMMITTED` always share one snapshot."** Two SELECTs can observe different commits.
13. **"Keyset guarantees never duplicating/skipping rows on updates."** Mutating sort/filter fields still affects feeds.
14. **"Bind parameters work for `ORDER BY` column names too."** Parameters bind only values; column names must come from allowlists.
15. **"Filtering after `LIMIT` still yields 20 matching items."** Fewer items may remain even when later rows match.
16. **"List APIs can serve exports via huge page sizes."** Controlled export workflows belong separately.
17. **"Adding `@Transactional(readOnly=true)` prevents fetch-all automatically."** Transaction hints do not rewrite unbounded queries.
18. **"Reducing JVM objects means reducing DB work."** Streaming and batching can lower JVM heap while still scanning/fetching everything.

## 25. Self-Check Exercises

**Question 1.** An endpoint calls `findAll()` loading 80,000 orders then `stream().filter(...).skip(40).limit(20)`. How many orders may have traveled from DB to JVM, and why does returning 20 items not prove efficiency?

**Question 2.** A PostgreSQL query needs the newest `PAID` orders for tenant A, page 2 (0-based), size 25. Write the core SQL clauses: `WHERE`, `ORDER BY`, `LIMIT`, `OFFSET`.

**Question 3.** Two orders share the same `created_at`. When paginating by `ORDER BY created_at DESC` using only timestamp as cursor, what can go wrong?

**Question 4.** A page query `LIMIT 20 OFFSET 100000` returns only 20 rows. Why can PostgreSQL still take a long time?

**Question 5.** Why can `@OneToMany JOIN FETCH` paired with `setMaxResults(20)` cause the ORM to load too many rows or produce wrong pages?

**Question 6.** The UI does not need total order count, only a "Next page" button. How can the `COUNT(*)` query be eliminated?

**Question 7.** An app filters tenant only after receiving all rows in Java. Name two risks beyond latency.

**Question 8.** A JPA Stream reads all orders, Java calls `sorted()`, and takes the last 20 elements. Why might streaming fail to lower memory or DB time?

**Question 9.** An API accepts raw `ORDER BY` strings from clients and concatenates them into SQL. What should replace this?

**Question 10.** You fetch page one via `OFFSET`, then someone inserts a new order at the top. Can the next page repeat a record? How does keyset improve this?

**Question 11.** `COUNT(*)` filters only by status without tenant, while the page `SELECT` includes tenant. What is the consequence?

**Question 12.** Which queries can an index `(tenant_id, status, created_at DESC, id DESC)` help? Should indexes immediately be added for every filter combination?

**Question 13.** A report must export 2 million orders. Should it load 2 million entities into one `List` or split into a checkpointed streaming/chunking job?

**Question 14.** With descending cursor `(created_at, id)`, what condition selects rows after the cursor when both columns are `NOT NULL`?

**Question 15.** A display filter "only orders matching X" runs **after** SQL `LIMIT 20`. Why can the page end up underfilled even when plenty of matching orders exist in the DB?

**Question 16.** An endpoint dropped from 100,000 entities down to 20 DTOs, yet p99 remains high. Besides row count returned, what metrics or causes should be checked?

**Answer Hints:**

1. Up to **80,000 rows/entities** were transferred/hydrated; `limit(20)` trims the final list only after `findAll()` finished.
2. `WHERE tenant_id = :tenant AND status='PAID' ORDER BY created_at DESC, id DESC LIMIT 25 OFFSET 50`.
3. Rows sharing timestamps can be skipped or duplicated; a unique secondary tie-breaker key like `id` is required.
4. The DB may still scan past 100,000 skipped rows despite transferring only the final 20.
5. Joins multiply child rows; physical `LIMIT` applies to joined rows, forcing the ORM to load many rows and paginate in memory.
6. Fetch up to `size+1` rows, return `size`, and derive `hasNext` from whether the extra row exists.
7. Risk of **cross-tenant reads** and data leaks in logs/heap dumps; also risk of OOM/GC pauses.
8. Streams still scan/fetch huge row sets; `sorted` requires buffering/sorting, and JPA contexts may retain entities and keep connections open long.
9. Allowlist sort fields/directions and construct SQL from controlled mappings; bind filter values.
10. **Yes.** Positional `OFFSET` shifts; keyset continues from the last seen sort key, avoiding duplicates from prepended inserts.
11. Total page count is wrong and can leak volume information about other tenants.
12. Queries filtering by tenant + status ordered by time/ID; create indexes only after measuring query patterns, write cost, and plans.
13. Use a streaming or key-chunked job with backpressure, checkpoints, and bounded resources.
14. `(created_at, id) < (:last_created_at, :last_id)` alongside `ORDER BY created_at DESC, id DESC`.
15. Because X did not participate in choosing the 20 DB rows; rows matching X beyond `LIMIT` were never examined.
16. `EXPLAIN`/buffers, sorts/temp I/O, count queries, deep `OFFSET`, lock waits, N+1, GC, pool waits, network, and caches.

## Conclusion

**Loading entire datasets to filter or paginate in memory** is a persistence design pitfall often masked by small responses or small-data tests. It shifts set-oriented work the database can optimize onto the JVM, inflating network transfer, object allocations, heap/GC pressure, connection hold times, and cross-tenant exposure risks.

In **DATA_PERSISTENCE_FUNDAMENTALS**, design queries around **access scope, predicates, deterministic ordering, result bounds, indexes, and consistency**. Use `WHERE + ORDER BY + LIMIT` for shallow pages, **keyset/cursors** for feeds or deep pages, DTO projections to avoid over-fetching, and two-step pagination for child relations. Separate **list APIs** from **export jobs**; streaming is no substitute for early filtering. Finally, verify using SQL traces, JDBC row counts, query plans, concurrent load, and tests covering tenants, ordering, and mutations across pages.
