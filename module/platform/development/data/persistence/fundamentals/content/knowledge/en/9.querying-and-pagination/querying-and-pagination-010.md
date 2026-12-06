# Trade-offs Between Counting Total Records and Only Checking for the Next Page

## 1. Two Distinct Questions Inside One Pagination API

When building a list of orders, customers, or transaction histories in a Java application, we usually return a bounded slice of records on screen. Alongside the items, the API may need to include pagination metadata.

There are two very different questions:

1. **How many total records match the filter?** For example: "18,426 `PAID` orders found."
2. **Are there any more records immediately after the current page?** For example: "Can click *Load more*."

The first question is **total count**. The second is **checking for a next page** (`hasNext`). Both can be implemented in SQL, yet they differ sharply in the amount of data examined, the information provided, and their stability under concurrent writes.

For instance, an API returns 20 customer orders. A table UI showing **"Page 3/127"** requires the total page count; an infinite-scroll UI with a **"Load more"** button usually only needs to know whether a 21st order exists after the current 20.

SQL to count everything:

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

To check for a next page with page size 20, you can fetch **21 rows**:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 21 OFFSET :offset;
```

If 21 rows come back, the API returns only the first 20 and sets `hasNext = true`. If 0 to 20 rows come back, `hasNext = false` at **that query's point in time**.

We do not need to know whether the total is 21, 200, or 2 million. Conversely, with `hasNext` alone, we **do not know the exact total record count** or what the last page number is.

> **Core mindset:** Choose the query strategy from the **UX and business contract**. Do not run `COUNT(*)` merely because a pagination library includes a `totalElements` field, and do not replace total counts with `hasNext` when a report genuinely requires an exact number.

This lesson belongs to the **Querying and Pagination** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. Strategy choices also connect to schemas, indexes, transactions, isolation, replica reads, tenant data security, and Java performance tuning.

## 2. Terminology and Output Contracts

| Term | Meaning | Information provided |
|---|---|---|
| **Page size** | Maximum elements returned to the client | Caps page payload size |
| **Offset** | Rows skipped in the current result | Starting position in the query result |
| **Page number** | API-defined page index (0-based or 1-based) | Relative page position |
| **Total count** | Number of rows/objects matching the count predicate | Dataset scale at count time |
| **Total pages** | Pages derived from total count and page size | Enables jumping to the last page |
| **Has next** | At least one item follows the returned slice at this read | Drives "Load more" visibility |
| **Cursor** | Continuation marker after a previously read key | Resumes browsing without deep offset scans |
| **Snapshot** | A consistent data state per the chosen read mechanism | Can guarantee consistency within a defined scope |

Example response with a total count:

```json
{
  "page": 3,
  "size": 20,
  "totalElements": 2529,
  "totalPages": 127,
  "items": []
}
```

This is an **illustrative shape**; the `items` array is abbreviated. With static data and 1-based `page`, page 3 would contain 20 real items.

Response with `hasNext` only:

```json
{
  "page": 3,
  "size": 20,
  "hasNext": true,
  "items": []
}
```

The second approach deliberately **makes no promise about total counts**. Fields like `totalElements` or `totalPages` should not be filled with guesses unless the API explicitly defines them as estimates.

### 2.1. What Information Is Truly Required?

Ask:

- Does the UI actually need to display "Found 2,529 results"?
- Do users need to jump straight to page 120?
- Is this an admin table with complex filters, a continuous scroll feed, or an export workflow?
- Will users accept approximate or asynchronously calculated counts?
- Is there an audit or business rule requiring **an exact count at a specific cutoff point**?
- Does the underlying data change rapidly while users browse?

If the UI only has a "Load more" button, `totalElements` may be **expensive yet unused**. If an audit screen must report the exact transaction count for a closed period, returning only `hasNext` **fails the business requirement**.

## 3. Comparing COUNT and hasNext

| Criterion | Total count via `COUNT(*)` | Next-page check only |
|---|---|---|
| Question answered | How many rows match the filter in total? | Does at least one row follow the current page? |
| API fields | `totalElements`, `totalPages`, and implied `hasNext` at count time | `items`, `hasNext`, optionally cursor |
| Database work | Must count all qualifying rows per query semantics | Can stop after finding `size + 1` rows **with a suitable access path** |
| As row counts grow large | Counting can get expensive despite returning one number | Output is bounded, though deep offsets/sorts/filters can still be expensive |
| When data changes | Total can drift between requests | `hasNext` can also differ when the client loads the next page |
| Suitable UIs | Lists needing totals, page jumps, certain reports | Infinite scroll, "Load more," tables without totals |
| Primary limits | Extra query/count cost; total can diverge from items | No total or last-page jump; does not fix drift by itself |
| Security notes | Counts can leak the scale of restricted data | Rows and continuation signal must still enforce permissions |

**Table takeaway:** It is not universally "COUNT is slow, hasNext is fast." You must consider **query plans, indexes, filters, data skew, isolation, and DBMS capabilities**. Still, when the UI does not need totals, dropping a separate count query eliminates unnecessary work.

## 4. Computing totalElements and totalPages

A PostgreSQL count query:

```sql
SELECT count(*) AS total_elements
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status;
```

When `pageSize > 0`:

```text
totalPages = ceil(totalElements / pageSize)

Examples:
totalElements = 101, pageSize = 20
totalPages    = 6

totalElements = 100, pageSize = 20
totalPages    = 5

totalElements = 0, pageSize = 20
totalPages    = 0  (per the chosen API contract)
```

Some UIs/frameworks adopt different conventions for **empty sets**. Agree upfront whether the API reports `totalPages = 0`, "1 empty page," or another rule; do not leave the frontend guessing between conflicting rules.

### 4.1. Avoiding Integer Truncation and Overflow

Do not write:

```java
int pages = (int) Math.ceil(totalElements / pageSize);
```

If both operands are integers, integer division executes **before** `Math.ceil`, truncating the fractional remainder.

Use integer arithmetic with `long`:

```java
static long totalPages(long totalElements, int pageSize) {
    if (totalElements < 0 || pageSize <= 0) {
        throw new IllegalArgumentException("Invalid pagination values");
    }
    if (totalElements == 0) {
        return 0L;
    }
    return 1L + (totalElements - 1L) / pageSize;
}
```

This formula avoids adding `totalElements + pageSize - 1`, which could overflow on huge totals. Still validate `pageSize`, page numbers, and conversions to framework types.

### 4.2. COUNT Measures the Filtered Set, Not Automatically the Whole Table

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

This result **differs from**:

```sql
SELECT count(*) FROM orders;
```

If the API shows tenant orders, count only within that tenant and visible permissions. Even a table-wide number without row details can leak business activity outside authorized boundaries.

## 5. `COUNT(*)`, `COUNT(column)`, and `COUNT(DISTINCT ...)`

Even before analyzing performance, verify **what is being counted**.

| Expression | Meaning in SQL | Misinterpretation risk |
|---|---|---|
| `COUNT(*)` | Counts qualifying result rows | Not parent object count if JOIN multiplies rows |
| `COUNT(column)` | Counts non-`NULL` values of `column` | Can be smaller than `COUNT(*)` |
| `COUNT(DISTINCT column)` | Counts distinct non-NULL values | Can incur extra distinct/hash/sort cost |
| `COUNT(DISTINCT parent.id)` after JOIN | Counts distinct parents present in joined set | Must align with filter semantics and pagination unit |
| `EXISTS (...)` | Confirms at least one matching row exists | Does not yield total count |

Example:

```sql
SELECT count(*), count(discount_code)
FROM orders
WHERE tenant_id = :tenant_id;
```

If 20 out of 100 orders lack a `discount_code`, the first expression returns **100** while the second returns **80**.

### 5.1. One-to-Many JOINs Can Miscount

Suppose `orders` has order A with three lines and order B with two lines:

```sql
SELECT count(*)
FROM orders o
JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id;
```

This counts **5 joined rows**, not 2 orders. When the UI paginates **orders**, the intended total is **2**.

You could count distinct orders:

```sql
SELECT count(DISTINCT o.id)
FROM orders o
JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id;
```

Yet if the join exists merely to filter for orders containing a given SKU, `EXISTS` directly expresses the counted unit:

```sql
SELECT count(*)
FROM orders o
WHERE o.tenant_id = :tenant_id
  AND EXISTS (
      SELECT 1
      FROM order_lines l
      WHERE l.order_id = o.id
        AND l.sku = :sku
  );
```

This avoids multiplying order rows in the logical count set. Final performance still depends on the optimizer, data, indexes, and `EXPLAIN`.

### 5.2. LEFT JOIN and Missing Child Rows

```sql
SELECT count(*)
FROM orders o
LEFT JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id;
```

An order with zero lines still contributes **one row after LEFT JOIN** with NULLs on the right. An order with five lines contributes five rows. Thus this sum is **neither an order count nor a true line-item count**. Pick the right expression or rewrite the query.

## 6. Checking hasNext via `LIMIT size + 1`

With page size `size = 20`, instead of running both `SELECT items` and `SELECT count(*)`, the repository can run one query:

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 21 OFFSET :offset;
```

Handling:

1. Read up to **21** rows.
2. If **21** rows arrive, return the first **20** and set `hasNext = true`.
3. If **0–20** rows arrive, return all and set `hasNext = false`.
4. Never return the 21st row in the current page; it serves solely as **proof that more rows follow** and belongs to the next page.

```text
pageSize = 3

Case A: query returns [A, B, C, D]
API returns           [A, B, C]
hasNext               true
D stays for the next page.

Case B: query returns [A, B]
API returns           [A, B]
hasNext               false

Case C: query returns []
API returns           []
hasNext               false
```

**Do not set `hasNext = (items.size() == pageSize)`.** A page containing exactly 20 items could be the final page; to know whether a 21st item exists, probe one extra row or use another verified signal.

### 6.1. HasNext Is Not a Prophecy

Suppose the current query sees 21 rows and sets `hasNext=true`. Before the user clicks next, rows may be deleted or leave the filter; the follow-up request can return an empty page.

Conversely, when `hasNext=false`, another writer can insert rows after the read point or alter ordering. Therefore describe it accurately:

> `hasNext` indicates that **at this read**, at least one row follows the page—not a promise that the next page will stay intact until the client calls again.

### 6.2. `LIMIT size + 1` Still Has Costs

Never assume the database touches only `size + 1` physical rows and stops:

- Filters may discard many rows before finding 21 matches.
- `ORDER BY` may sort a huge set if a suitable index is missing.
- Deep `OFFSET` still skips many rows before returning the page.
- JOINs/aggregations may process large volumes to build each page item.
- Running against replicas, search indexes, or slow storage adds its own characteristics.

The primary saving is **skipping a separate full-set count query** when the UI does not use totals. The page query itself must still be optimized.

## 7. To Get hasNext Right, Paginate the Right Unit and Order

`LIMIT 21` on a JOIN query does not automatically mean 21 **orders**.

For example, if an order has ten lines, the query:

```sql
SELECT o.id, l.sku
FROM orders o
JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id
ORDER BY o.created_at DESC, o.id DESC
LIMIT 21;
```

caps 21 **joined rows**. `hasNext=true` at the joined-row level can trigger even when fewer than 20 orders are displayed, and one order can be split across pages.

When the pagination unit is orders, select **order IDs** first:

```sql
WITH page_ids AS (
    SELECT o.id, o.created_at
    FROM orders o
    WHERE o.tenant_id = :tenant_id
      AND o.status = 'PAID'
    ORDER BY o.created_at DESC, o.id DESC
    LIMIT :size_plus_one
)
SELECT p.id, p.created_at, l.sku, l.quantity
FROM page_ids p
LEFT JOIN order_lines l ON l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.line_no;
```

To compute `hasNext` properly, the repository must count **distinct order IDs in `page_ids`**, not post-JOIN rows. Alternatively, pick IDs in query one and load details for only the displayed IDs in query two.

### 7.1. Total Order

When two orders share `created_at`, `ORDER BY created_at DESC` alone leaves their relative order unguaranteed. Appending a unique key like:

```sql
ORDER BY created_at DESC, id DESC
```

makes the order deterministic at a read point.

**Deterministic order does not freeze the dataset across requests.** `INSERT`, `DELETE`, and updates to sort/filter fields can still shift offset positions.

### 7.2. HasNext and Filters Must Share the Exact Logical Query

If the items query filters `status = 'PAID'` while the count query omits status, totals and count-derived `hasNext` will be wrong. With `LIMIT size+1`, the filter sits in the same query, reducing this class of mismatch.

Ensure subsequent pages preserve **tenant, filters, and sort order** per contract. When the user changes filters, reset to page 1 or start a fresh cursor.

## 8. Cost of COUNT in PostgreSQL

`SELECT count(*) FROM orders` looks simple, yet is not always an O(1) metadata lookup.

PostgreSQL uses MVCC. Each transaction can see **a different set of row versions**, so the visible row count in one transaction's snapshot may differ from another's. A single metadata counter cannot deliver an **exact count** for every snapshot, especially under concurrent writes.

To count visible rows accurately, the database must do work proportional to the dataset per its execution plan. It may choose:

- A sequential scan over the table.
- An index scan, bitmap scan, or other plan.
- An index-only scan if index definitions and visibility allow.
- More complex plans when counting across JOINs, filters, `DISTINCT`, or aggregations.

**Index-only scans do not always avoid heap checks.** In PostgreSQL, the visibility map, vacuum state, and recent writes affect how often heap fetches still occur.

### 8.1. Full-Table Counts vs. Filtered Counts

```sql
SELECT count(*) FROM orders;
```

may require scanning massive amounts of data. With selective filters:

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

a matching index can narrow the data examined. Never declare every `COUNT(*)` slow or fast universally; evaluate against real data and query plans.

### 8.2. Can One Index Serve Both List and Count?

An index built for the list query:

```sql
CREATE INDEX ix_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
```

can assist:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

and can also support the count filter:

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

Yet the two queries have different goals. The page query wants to **quickly read a sorted leading slice**; the count query must **evaluate the entire qualifying set**. An index that makes page 1 fast does not turn counting into a constant-time metadata read.

### 8.3. Using EXPLAIN Properly

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*)
FROM orders
WHERE tenant_id = '00000000-0000-0000-0000-000000000001'::uuid
  AND status = 'PAID';
```

Measure alongside:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, status
FROM orders
WHERE tenant_id = '00000000-0000-0000-0000-000000000001'::uuid
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

`EXPLAIN ANALYZE` **actually runs the query**. Pick an appropriate environment and window to avoid unwanted load on production.

Observe:

- Execution time and variance across runs.
- Total rows read vs. discarded by filters.
- Buffer hits, reads, and heap fetches if any.
- Whether deep sorts or scans occur.
- Whether count or list dominates CPU/IO.
- Endpoint p95/p99 under concurrent load.

**Choose the strategy based on real workloads**, not because `COUNT(*)` looks shorter than `SELECT`.

## 9. Deep Offset: hasNext Does Not Rescue Deep-Page Scans

Suppose `size=20` and a user jumps to page 10,001 (1-based):

```text
offset = (10001 - 1) * 20 = 200000
```

Even though the query returns only 21 rows, the database still normally has to process the matching positions to skip 200,000 ordered rows.

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 21 OFFSET 200000;
```

Dropping the count removes the total-count query, yet **does not eliminate deep-offset cost**. If users browse sequentially, keyset/cursor pagination is often a better fit.

### 9.1. Table Illustrating Positional Cost

| Page, size 20 | Offset | Rows preceding page |
|---:|---:|---:|
| 1 | 0 | 0 |
| 10 | 180 | 180 |
| 100 | 1,980 | 1,980 |
| 1,000 | 19,980 | 19,980 |
| 10,001 | 200,000 | 200,000 |

This table only illustrates the logical number of skipped rows, not exact IO or timings: those depend on engine, plan, index, filters, and contention.

### 9.2. When Is Offset Acceptable?

Offset has value because it:

- Supports jumping to specific page numbers.
- Maps cleanly to URLs and table UIs.
- Fits bounded, rarely changing lists.
- Can perform well for small pages, shallow offsets, and matching indexes.

Bound `size` and consider capping maximum offset or page number. Even an API returning only `hasNext` must not allow offsets in the millions without resource controls.

## 10. Java/JDBC: A Repository Returning Slice Without COUNT

Suppose PostgreSQL has:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0)
);

CREATE INDEX ix_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
```

To return a list of `PAID` orders, we use `LIMIT size + 1` and a response carrying only `hasNext`.

### 10.1. Result Data Definitions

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

record OffsetSlice<T>(
    int pageNumber,
    int pageSize,
    List<T> items,
    boolean hasNext
) {}
```

The example uses 1-based `pageNumber` in the API. `OffsetSlice` omits `totalElements` because this API **does not compute totals**.

### 10.2. Query Implementation

```java
import javax.sql.DataSource;
import java.sql.*;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class OrderSliceRepository {
    private final DataSource dataSource;

    public OrderSliceRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OffsetSlice<OrderSummary> findPaidOrders(
            UUID trustedTenantId, int pageNumber, int pageSize)
            throws SQLException {

        if (trustedTenantId == null) {
            throw new IllegalArgumentException("Tenant is required");
        }
        if (pageNumber < 1 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid page values");
        }

        long offset = Math.multiplyExact(
            (long) pageNumber - 1L, (long) pageSize);

        // Illustrative resource policy; adjust to actual workload.
        if (offset > 10_000L) {
            throw new IllegalArgumentException(
                "Deep offset is not supported; use a cursor");
        }

        int fetchLimit = Math.addExact(pageSize, 1);

        String sql = """
            SELECT id, status, created_at, total_minor
            FROM orders
            WHERE tenant_id = ? AND status = 'PAID'
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?
            """;

        List<OrderSummary> fetched = new ArrayList<>();

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {

            ps.setObject(1, trustedTenantId);
            ps.setInt(2, fetchLimit);
            ps.setLong(3, offset);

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

        return new OffsetSlice<>(
            pageNumber, pageSize, List.copyOf(fetched), hasNext);
    }
}
```

In this example:

- The repository runs **one data query**, with no `COUNT(*)`.
- `trustedTenantId` must come from authentication/authorization, never trusting a client-supplied tenant parameter.
- SQL uses parameter binding and sorting with a unique tie-breaker.
- `pageSize` is capped to prevent oversized fetches.
- `long offset` and `Math.multiplyExact` prevent uncontrolled `int` multiplication overflow.
- An illustrative offset ceiling prevents overly deep scans.
- Fetching `pageSize + 1` rows uses the trailing item solely as the `hasNext` signal and **excludes it from `items`**.

**Limitations:** `hasNext` describes data at query time, without guaranteeing the next page remains unchanged. Reads remain subject to replica lag, tenant permissions, soft-delete rules, and configured isolation.

### 10.3. Returning Fewer Than pageSize Rows

If the query returns 12 rows when `pageSize = 20`, `hasNext=false`. Yet on continuously changing data, you cannot infer "these are the last 12 rows of a session-wide snapshot." Set clear API expectations.

## 11. Java/JDBC: When Returning totalCount Is Genuinely Required

Another response shape:

```java
record CountedPage<T>(
    int pageNumber,
    int pageSize,
    long totalElements,
    long totalPages,
    List<T> items
) {}
```

A repository might execute:

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

and:

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :size OFFSET :offset;
```

Filter and tenant conditions must agree on **the exact business dataset**, even if the list query projects fewer columns. Any visibility rules or soft-delete filters must apply identically to both count and list.

### 11.1. JDBC Count Helper

```java
long countPaidOrders(
        Connection connection, UUID trustedTenantId)
        throws SQLException {

    String sql = """
        SELECT count(*)
        FROM orders
        WHERE tenant_id = ?
          AND status = 'PAID'
        """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setObject(1, trustedTenantId);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("COUNT returned no row");
            }
            return rs.getLong(1);
        }
    }
}
```

This helper uses a caller-managed connection. Fetching the list can share that connection, yet **sharing a connection does not automatically share a snapshot** under `READ COMMITTED`.

### 11.2. Should Count and List Share One Transaction?

If the API guarantees **total and items reflect the same snapshot**, in PostgreSQL you can place both `SELECT` statements inside **one `REPEATABLE READ` transaction**.

```java
try (Connection c = dataSource.getConnection()) {
    c.setTransactionIsolation(
        Connection.TRANSACTION_REPEATABLE_READ);
    c.setReadOnly(true);
    c.setAutoCommit(false);

    try {
        long total = countPaidOrders(c, trustedTenantId);
        List<OrderSummary> items =
            loadPaidPage(c, trustedTenantId, pageSize, offset);

        c.commit();
        // Build CountedPage from total and items.
    } catch (SQLException | RuntimeException error) {
        try {
            c.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

This is a sketch: `loadPaidPage` must be implemented and use **that exact connection**; isolation and read-only settings are configured before executing queries. Verify pool/driver behavior and how connections reset when returned to the pool.

In PostgreSQL `REPEATABLE READ`, multiple reads in **the same transaction** share a consistent snapshot per DBMS semantics. This aligns total and items within **one HTTP response**. It does **not** preserve the same snapshot for page 2 in a subsequent HTTP request if that request starts a new transaction.

**Never keep a read transaction open for minutes across browser clicks just to keep total page counts frozen in the UI.** Long transactions consume connections and retain MVCC snapshots, potentially impairing vacuuming and old-version cleanup.

### 11.3. `READ COMMITTED` Can Cause Total and Items to Disagree

In PostgreSQL, `READ COMMITTED` typically gives **each SELECT statement its own snapshot of committed data** as of statement start.

```mermaid
sequenceDiagram
    participant API as Java API
    participant DB as PostgreSQL
    participant W as Other worker

    API->>DB: COUNT(*) WHERE status='PAID'
    DB-->>API: total = 100
    W->>DB: INSERT new PAID order
    W->>DB: COMMIT
    API->>DB: SELECT ... LIMIT 20 OFFSET 80
    DB-->>API: Items from newer snapshot
    Note over API,DB: total and items do not necessarily share a read point
```

Nothing forces the count and list statements to observe the same state if another commit lands between them, even while each individual statement remains consistent under its isolation level.

**Single-response consistency** and **cross-page consistency across requests** are distinct requirements. Never use one promise to imply the other.

## 12. Spring Data: Distinguishing `Page<T>` and `Slice<T>`

In Spring Data, these two return types express different API contracts:

| Result type | Returned information | Typical query behavior |
|---|---|---|
| `Page<T>` | Items, total elements, total pages, page metadata | May execute a count query; framework occasionally optimizes count away when deducible |
| `Slice<T>` | Items, page metadata, `hasNext` | Typically fetches one extra item to determine next page; omits total |
| `Window<T>` with scrolling | Items and continuation position for scrolling API | Can use offset or keyset depending on API and scroll type |
| Custom cursor DTO | Items, next cursor, `hasNext` | Requires application-designed keyset queries, tokens, and validation |

Never claim **every** `Page<T>` call always emits exactly two SQL statements. Spring Data can skip or customize counts depending on repository, query, and version. What matters is that **`Page` carries a total-count contract**, forcing the framework to obtain or derive a total when required.

### 12.1. Repository Returning `Page`

```java
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Page<OrderEntity> findByTenantIdAndStatus(
        UUID tenantId, OrderStatus status, Pageable pageable);
}
```

Service:

```java
Pageable pageable = PageRequest.of(
    zeroBasedPage,
    requestedSize,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"))
);

Page<OrderEntity> page = repository.findByTenantIdAndStatus(
    trustedTenantId, OrderStatus.PAID, pageable);

long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
boolean hasNext = page.hasNext();
```

When users genuinely need totals, this contract is convenient. Yet where count queries are expensive, evaluate the cost before defaulting every API to `Page`.

### 12.2. Repository Returning `Slice`

```java
import java.util.UUID;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderSliceRepository
        extends JpaRepository<OrderEntity, UUID> {

    Slice<OrderEntity> findByTenantIdAndStatus(
        UUID tenantId, OrderStatus status, Pageable pageable);
}
```

Usage:

```java
Slice<OrderEntity> slice = repository.findByTenantIdAndStatus(
    trustedTenantId, OrderStatus.PAID, pageable);

List<OrderEntity> items = slice.getContent();
boolean hasNext = slice.hasNext();
```

`Slice` is a natural fit when only `hasNext` and page metadata are needed without total counts.

**Do not confuse `Slice` with keyset.** Passing an offset-based `PageRequest` still causes the `Slice` query to use `OFFSET`, inheriting positional pagination's costs and drift.

### 12.3. Custom Queries with JOINs

When a Spring Data repository uses `@Query` with JOINs or complex filters, an auto-derived count query can:

- Do far more work than expected.
- Miscount units when JOIN multiplies rows if poorly structured.
- Trigger syntax errors on complex queries the framework cannot derive cleanly.

In those cases, provide an explicit `countQuery` and measure its query plan. For example, in JPQL listing `OrderEntity` instances with a line item matching a SKU:

```java
@Query(
    value = """
        select o
        from OrderEntity o
        where o.tenantId = :tenantId
          and exists (
              select 1
              from OrderLineEntity l
              where l.order = o and l.sku = :sku
          )
        """,
    countQuery = """
        select count(o)
        from OrderEntity o
        where o.tenantId = :tenantId
          and exists (
              select 1
              from OrderLineEntity l
              where l.order = o and l.sku = :sku
          )
        """
)
Page<OrderEntity> findBySkuAndTenant(
    @Param("tenantId") UUID tenantId,
    @Param("sku") String sku,
    Pageable pageable
);
```

This abbreviated example assumes entity mappings exist. Apply validated sort/tenant inputs and check corresponding indexes. The count query must represent **the exact same order set** as the items query, not just the same starting table.

### 12.4. JPA Fetch Join and Pagination

If you fetch-join a one-to-many collection while paginating, joined rows can miscount **parent objects** per page or cause the ORM to paginate in memory depending on implementation.

Common pattern:

1. Paginate **parent IDs** with filters and sorting.
2. Fetch details/collections for only those visible IDs.
3. Reassemble in the chosen page order.
4. When counting, count **parents**, not joined rows.
5. If both queries need a shared snapshot, pick appropriate isolation/transactions.

Neither `Page` nor `Slice` fixes a row-multiplying query design automatically.

## 13. `COUNT(*) OVER()`: Can One SQL Query Fetch Both Total and Items?

PostgreSQL supports window functions. You can write:

```sql
SELECT id,
       status,
       created_at,
       count(*) OVER () AS total_elements
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :size OFFSET :offset;
```

Every returned row carries the post-filter total count. Because it executes in a single statement, total and items share the statement snapshot in PostgreSQL.

**However, there are trade-offs:**

- The window count may force processing the entire qualifying row set before producing the total, losing "early stop after top rows."
- It repeats the same `total_elements` value on every row in the page.
- If `OFFSET` goes past the end and the query returns **0 rows**, no row is returned to carry the total.
- Complex queries with JOINs/aggregations still require getting the counting unit right.
- One statement is not automatically cheaper than two statements; inspect actual plans and latency.

Therefore, do not blindly replace every `count + list` pair with `count(*) OVER()` without benchmarking. It can help when a shared snapshot is desired and costs are measured/acceptable, yet it is **not a universal default optimization**.

## 14. Exact Counts, Approximate Counts, and Maintained Counters

Beyond the two main choices, sometimes **approximate numbers** or **externally maintained totals** fit better.

### 14.1. Approximate Totals from Statistics

Estimates can come from:

- Database table statistics.
- Query planner row estimates.
- Periodically cached counts.
- Search engines with configurable hit-counting modes or thresholds.

For instance, PostgreSQL `pg_class.reltuples` estimates total table rows from statistics—it is **not an exact count at the current snapshot**, and cannot directly reflect arbitrary tenant/status filters.

Never label an `estimatedTotal` field as `totalElements` if the UI or business will interpret it as exact.

### 14.2. Pre-Maintained Counters

A count-heavy system might maintain a summary table:

```sql
CREATE TABLE order_status_counts (
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL,
    total BIGINT NOT NULL CHECK (total >= 0),
    PRIMARY KEY (tenant_id, status)
);
```

When creating `PAID` orders or changing statuses, the system updates the counter.

Decisions required:

- Is the counter updated **in the same DB transaction** as the source mutation, or asynchronously?
- On a `PAID → CANCELLED` transition, is one bucket decremented and the other incremented atomically once?
- If an event arrives twice or out of order, can the counter double-count?
- Is there a backfill/reconciliation path from source records to detect drift?
- Does one counter row per large tenant become a **hot row / lock contention** bottleneck?
- If caching counters, are staleness and TTL acceptable?

**Pre-maintained counters are not free.** They shift cost from read time to write time and consistency operations. If counts govern money or permissions, enforce proper transactions and invariants rather than trusting an eventually consistent metric cache.

### 14.3. Scheduled or On-Demand Counting

You can return items/`hasNext` immediately, then compute the total via a separate request or asynchronous job:

```json
{
  "items": [],
  "hasNext": true,
  "total": {
    "kind": "PENDING"
  }
}
```

Once the job completes:

```json
{
  "total": {
    "kind": "ESTIMATE",
    "value": 18000,
    "asOf": "2026-04-10T09:00:00Z"
  }
}
```

This API is conceptual; clearly define `PENDING`, `ESTIMATE`, `EXACT`, `asOf` timestamps, permissions, and TTLs. Never pass off yesterday's total as the live total of a currently mutating list.

## 15. Data Changing Between Pages

Whether you choose total count or `hasNext`, **OFFSET across multiple HTTP requests** can still duplicate or skip records when the dataset mutates.

Assume page size 3:

```text
At time T1:
[A, B, C, D, E, F]
Page 1 -> [A, B, C]
hasNext -> true

At time T2: INSERT X at head
[X, A, B, C, D, E, F]

Page 2 (OFFSET 3):
[C, D, E]
```

C appears twice. Computing `COUNT(*)` or skipping it **does not prevent this bug**.

Deleting A between requests:

```text
T1: [A, B, C, D, E, F]
Page 1 -> [A, B, C]

T2: [B, C, D, E, F]
Page 2 (OFFSET 3) -> [E, F]

D is skipped.
```

### 15.1. Both Total and hasNext Reflect Only the Read Point

In a live-data application:

- `totalElements = 100` may hold at T1 and become 99 at T2.
- `hasNext = true` may hold at T1 while the next page is empty at T2.
- `hasNext = false` may hold at T1 while new data arrives moments later.
- Both can observe different datasets if queries hit different replicas.

Therefore, the contract must specify **whether a snapshot is required**. Changing how counts work does not raise isolation levels.

## 16. Combining Keyset Pagination with hasNext

For feeds or order histories, the goal is usually "read after the last seen record," not "jump to page 500." Keyset pagination substitutes **sort key pairs** for offset.

First page:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :size_plus_one;
```

Suppose the last row returned to the client is `(created_at=T, id=I)`. Next page:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :size_plus_one;
```

In PostgreSQL, with both sort columns **descending**, non-NULL, and unique as a pair, the tuple predicate selects rows **after** the last seen key.

Workflow:

1. Read `size + 1` rows.
2. Return only `size` rows.
3. Set `hasNext = true` if the probe row exists.
4. Build `nextCursor` from **the last returned row**, not the extra probe row.
5. When the client sends the cursor, validate token, tenant, filters, and sort order before running the next query.

```mermaid
flowchart TD
    A["Keyset query LIMIT size+1"]
    B{"More than size rows?"}
    C["Return size rows and hasNext=true"]
    D["Build cursor from last returned row"]
    E["Return all rows and hasNext=false"]
    F["No full COUNT query needed"]
    A --> B
    B -->|Yes| C --> D --> F
    B -->|No| E --> F
```

### 16.1. Benefits

- No need to run `COUNT(*)` for "Load more."
- No need to skip N rows via deep `OFFSET`.
- When new records arrive **ahead** of the cursor, the next page still resumes cleanly after the seen key.
- Suits feeds, timelines, and lists ordered by stable keys.

### 16.2. Limitations That Must Be Stated Clearly

Keyset **does not** create an immutable snapshot:

- If a row mutates its sort key and crosses the cursor, it can be skipped or duplicated.
- If a row leaves the filter, it disappears from traversal.
- Late-written data with sort keys **behind the cursor** can still appear.
- With nullable fields, mixed sort directions, or complex collations, the simple tuple predicate fails.
- Does not support arbitrary page-N jumps via multiplication like offset.

A **total, unique, and maximally immutable** order keeps keyset predictable. For an exact point-in-time dataset, build a dedicated snapshot/export mechanism.

## 17. Cursors Are Also Part of the Security Contract

A cursor may contain:

```json
{
  "version": 1,
  "lastCreatedAt": "2026-04-10T09:30:00Z",
  "lastId": "2c3d1c61-00c1-43c8-8c31-a248efc66518",
  "sort": "createdAt_desc_id_desc",
  "filterFingerprint": "hash-of-validated-filter",
  "expiresAt": "2026-04-10T10:30:00Z"
}
```

This is an illustrative payload, **not yet a secure token**. When implementing:

- Never trust client-modified cursors.
- Use HMAC/signatures or server-side opaque tokens to protect integrity.
- Bind cursors to tenant scope, filters, sort order, and contract version.
- Re-check authorization on every request; tokens do not substitute for permissions.
- Enforce TTLs, length caps, and error handling for invalid/expired tokens.
- Never place secrets in plain `base64`-encoded tokens: base64 is not encryption.
- If tokens contain sensitive metadata, encrypt them properly or keep state server-side.

**HasNext never permits leaking the existence of unauthorized records.** A `LIMIT size+1` probe must apply the exact same authorization filters as the items query.

## 18. When Exact Counting at a Cutoff Is Required

Some workflows need more than UI totals:

- Period transaction reconciliation reports.
- Verifying total imported/exported record counts.
- Checking "all records in this batch have been processed."
- Generating audit trails.
- Exporting lists committed to zero skips or duplicates as of a chosen cutoff.

In these cases, you cannot replace `COUNT(*)` with `hasNext` and claim the business requirement is met.

### 18.1. Snapshot for Short Jobs

If a server-side batch fits in a short transaction, PostgreSQL `REPEATABLE READ` or an equivalent snapshot mechanism lets counts and data reads share one point in time.

Yet long transactions strain connections/MVCC/vacuum and complicate failure handling. Never hold transactions open across multi-page web user sessions.

### 18.2. Materializing the Processing List

An approach for large exports:

1. Record `job_id`, filters, tenant, creator, cutoff marker, and access permissions.
2. Materialize **IDs and ordering** using a consistent snapshot/strategy.
3. If exact **T0 field values** are needed, snapshot contents or versioned reads too, not IDs alone.
4. Record `expectedCount` from the fixed job set, not from live table counts at varying times.
5. Export or process by `job_id`, with idempotency and progress checkpoints.
6. Reconcile `processedCount` against `expectedCount`, categorizing errors/skips.
7. Enforce authorization, encryption, and retention on job/export artifacts.

**Counting an unfixed set accurately does not guarantee every record is processed once.** You still need proper transactions, locking, idempotency, and reconciliation.

### 18.3. A Snapshot Is Not Always "Current Data"

When a user freezes a report at T0, events occurring at T1 should not sneak into the report. Conversely, an operational list screen typically wants the latest data. Those are **two different products/contracts**, so do not force every web page onto report-style snapshots.

## 19. Total Counts with Distributed Systems and Replicas

When list and count queries hit different sources:

```mermaid
flowchart LR
    API["Java API"] --> P[("Primary DB")]
    P --> R1[("Replica R1")]
    P --> R2[("Replica R2")]
    API --> C["Count cache / analytics"]
    API --> R1
    API --> R2
```

Sources can observe different commits because:

- Asynchronous replicas have not replayed recent writes.
- Count caches update on a schedule and are stale.
- Load balancing routes list to R1 and count to R2.
- Search indexes have not refreshed recent documents.
- TTL/soft delete/retention sweeps run across stores at different times.

A response could display `totalElements = 100` from a 10-minute-old cache alongside 20 brand-new primary rows. This may be **acceptable if explicitly marked approximate/lagged**, yet must never be misrepresented as an exact count matching the list snapshot.

When critical flows need read-your-writes or financial reporting, pick appropriate sources and consistency levels instead of trusting unverified count caches.

## 20. Privacy and Information Disclosure via Counts

Totals sometimes reveal sensitive information even when item details are withheld:

- How many cases exist for a customer or group.
- How many orders are under investigation, frozen, or pending review.
- Whether a user exists inside a sensitive filtered cohort.
- Activity scale of another tenant.
- Account counts within a protected segment.

**Counting is also a data read.** It must enforce the same tenant and authorization rules as item queries. For small sensitive cohorts, policies may require suppressing or rounding totals.

Replacing counts with `hasNext` reduces exposed magnitude yet **does not waive permission checks**. A boolean "does more data exist?" still leaks existence signals.

If a caller is barred from reading resource X, ensure neither count nor `hasNext` accidentally includes X via a broader filter.

## 21. Caching Totals and Staleness/Inconsistency Risks

A common optimization caches counts:

```text
Key: count:orders:tenant-42:status-PAID
Value: 18426
TTL: 60 seconds
```

This cuts load for repeated filter combinations, yet requires checking:

- Does the cache key encode full **tenant/filter/scope/permissions**?
- If user permissions differ, can they safely share one count cache?
- How is invalidation handled on insert, delete, or status change?
- On `PAID → CANCELLED`, are both buckets decremented/incremented properly?
- Is a 60-second TTL acceptable to the business?
- On synchronized cache misses, can the DB survive a stampede of count queries?
- Are stampede protection, timeouts, and fallbacks implemented?

Do not cache arbitrary dynamic filter combinations if key cardinality explodes or caches retain sensitive counts too long. When exact T0 accuracy is mandatory, TTL caching cannot guarantee correctness.

### 21.1. UI Adaptations

UI can display:

- "**More than 1,000** results found."
- "**About 18k** orders," labeled "estimated."
- "**Total hidden**; scroll to load more."
- "**18,426 orders finalized** as of 09:00" on snapshot reports.

These labels are **product contracts**, not purely technical API tweaks. Product stakeholders must sign off when switching from exact totals to estimates or omitting totals.

## 22. Measuring Costs Accurately Between the Two Strategies

Instead of debating "Page vs. Slice in the abstract," measure in practice:

| Metric | What it reveals |
|---|---|
| `count_query_latency_p95/p99` | How much time counting costs under load |
| `list_query_latency_p95/p99` | Where page queries slow down |
| `count_queries_per_request` | Whether API runs unneeded counts |
| `rows_examined_vs_returned` | How many rows the DB touches per returned page |
| `buffer_reads`, CPU, IO | Resource footprint of counts vs. lists |
| `offset_depth_distribution` | Whether users frequently open very deep pages |
| `page_size_distribution` | Whether requests fetch oversized slices |
| `cache_hit_ratio` for totals | Whether count caching actually helps |
| `replica_lag` | Whether read-source lag splits counts from items |
| `has_next_disagreement` in tests/telemetry | Signals that lists shift between user requests |
| `export_reconciliation_failures` | Whether exact-count jobs reconcile cleanly |

Measure at minimum:

1. Page 1 with selective filters.
2. Page 1 with filters matching millions of rows.
3. Deep pages using offset.
4. Queries with JOINs/`EXISTS`.
5. Production-like concurrent write rates.
6. Cold/warm caches and lagging replicas.
7. Tenants spanning tiny to massive data sizes.

**Benchmarks must compare matching workloads and guarantees.** A `hasNext`-only query beating an exact-count query does not mean they are functionally equivalent.

## 23. Performance with Complex Filters and Search

In a search API, filters may combine many conditions:

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND total_minor >= :min_total
  AND created_at >= :from_time
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

Matching count:

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND total_minor >= :min_total
  AND created_at >= :from_time;
```

Both queries share identical predicates, yet count must total **every matching row**, whereas the list query can stop early once it finds 21 matches along a suitable access path. For a filter forcing a wide scan before finding matches, even `LIMIT 21` can be expensive.

In search engines, accuracy and cost of total hits follow engine-specific rules and thresholds. Understand your engine's contract: total hits may be exact, lower-bounded, or estimated depending on parameters. When mapping to a Java API, **never reuse the `totalElements` name while discarding accuracy metadata**.

### 23.1. Pagination Triggering Expensive Sorts

Even without `COUNT(*)`, if `ORDER BY` lacks a supporting index, the database may sort a huge intermediate set to pick the top 21. A plan showing `Sort` or `Top-N heapsort` can still examine many source rows.

Hence **dropping counts is one optimization lever**, not a replacement for proper indexes, schemas, and query predicates.

## 24. Counting Before Writing Is a Different Problem

A developer might write:

```text
SELECT COUNT(*) FROM sessions WHERE state='EXPIRED';
Then: DELETE FROM sessions WHERE state='EXPIRED';
```

and assume the deleted row count **equals** the earlier count.

That is unguaranteed under concurrent writers unless transactions/isolation lock down the target set. In PostgreSQL `READ COMMITTED`, each statement sees a separate committed state.

Especially in deletion jobs:

```java
for (int page = 0; ; page++) {
    List<Session> batch = repository.findExpired(page, 100);
    if (batch.isEmpty()) break;
    batch.forEach(repository::delete);
}
```

After deleting 100 sessions on page 0, remaining rows shift up; `OFFSET 100` on the next iteration **skips** a batch of rows.

A safer pattern usually **repeatedly grabs the leading batch** of qualifying rows, with locking, idempotency, and transactions:

```sql
WITH candidates AS (
    SELECT id
    FROM sessions
    WHERE state = 'EXPIRED'
    ORDER BY expires_at, id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
DELETE FROM sessions s
USING candidates c
WHERE s.id = c.id
RETURNING s.id;
```

For destructive jobs, **actual DELETE row counts**, errors, and remaining rows are what must be reconciled; prior counts serve only as rough context. Distinguish:

- **COUNT for UI display.**
- **COUNT for estimating workload.**
- **COUNT for verifying completion over a fixed target set.**

These three goals demand different accuracy, transaction, and audit-trail guarantees.

## 25. Common Design Mistakes

**"Every list API must return `totalElements`."** No. If the UI only needs "Load more," counting may add cost without value.

**"Without totals, indexes aren't needed."** False. `LIMIT size+1` still filters and sorts; missing indexes remain expensive.

**"`LIMIT 21` guarantees the database inspects only 21 physical rows."** False. Filters, sorts, joins, aggregates, and offsets can still scan many rows.

**"`hasNext=true` guarantees the next call will return items."** False. Data can mutate before the next request.

**"`hasNext=false` means no more rows will ever exist."** False. It applies only to the current read point.

**"`Page` always runs two SQL queries, `Slice` always runs one."** Never assume; actual SQL depends on queries, framework versions, lazy loading, and optimizations.

**"Counting after a JOIN counts parent objects."** False if JOIN multiplies rows; align pagination and counting units.

**"`COUNT(*)` is an O(1) metadata lookup in PostgreSQL."** False for exact MVCC snapshot counts.

**"`COUNT(*) OVER()` is always fast because it is one query."** False. Window counts can force scanning the whole set and return nothing when a page is empty.

**"Same connection means same snapshot."** Not necessarily; PostgreSQL `READ COMMITTED` takes a fresh snapshot per statement.

**"Accurate counts on page 1 prevent page 2 duplicates/skips."** False. Offsets still shift on inserts, deletes, and updates.

**"Cached approximate counts work for financial reconciliation."** Not when business rules require exact point-in-time figures.

**"Omitting totals removes data-leak risks."** False. Items and `hasNext` must still enforce tenant and permission boundaries.

**"Keyset eliminates all issues when data changes."** False. Sort/filter values can mutate; keyset is not an immutable snapshot.

## 26. Practice Exercises

### Exercise A — Choosing the API Contract

An activity feed displays 15 events and a "Load more" button. There is no jump-to-page-N control.

1. Should `COUNT(*)` run on every request?
2. Write a query fetching 16 rows and explain how `hasNext` is computed.
3. As the dataset grows rapidly, how do offset and keyset compare?
4. What should the UI show if the next page comes back empty despite the previous page saying `hasNext=true`?

### Exercise B — Admin Table Needing the Last Page

An admin screen shows "Page 4/72" and allows jumping straight to page 72.

1. Why is `hasNext` alone insufficient?
2. How is `totalPages` computed for `totalElements=1423, pageSize=20`?
3. If count and list run against two different snapshots, how can the UI look inconsistent?
4. When should you consider exact counts, cached counts, or feature limits?

### Exercise C — JOIN Inflating the Total

There are 2 orders: A has 3 lines, B has 4 lines. A query joins `order_lines` and runs `COUNT(*)`.

1. What is the total if counting joined rows?
2. What is the right total for an order-paginated UI?
3. Write `COUNT(DISTINCT o.id)` or use `EXISTS` when filtering by SKU.
4. Why might `LIMIT 21` after the JOIN not yield 21 orders?

### Exercise D — Comparing Query Plans

Across 2 million orders spanning many tenants, one tenant has 500,000 `PAID` orders.

1. Write the tenant-and-status count query.
2. Write the first-page query with `LIMIT 21` sorted by `created_at DESC, id DESC`.
3. Propose a composite index and explain why the list query can stop earlier than count.
4. What should you check in `EXPLAIN (ANALYZE, BUFFERS)`?

### Exercise E — Single-Response Consistency

An API runs `COUNT(*)` and gets 100; another transaction commits a new `PAID` order; then the API fetches a page with `LIMIT/OFFSET`.

1. Can PostgreSQL `READ COMMITTED` let the two queries see different snapshots?
2. Within one request, how does `REPEATABLE READ` help?
3. Does it stabilize page 2 on the next HTTP request?
4. Why avoid holding a DB transaction open for 30 minutes across browser interactions?

### Exercise F — Pre-Maintained Counters

A team wants to store `order_status_counts` per tenant for fast totals.

1. Which `INSERT`, `DELETE`, and status-transition operations must update the counter?
2. Can duplicate event processing cause counter drift?
3. How do transactional counters differ from asynchronous counters?
4. How do you reconcile drift and avoid hot-row contention for huge tenants?

### Exercise G — Search API with Estimated Totals

A search service returns "about 10,000 results," yet an audit report requires exact figures.

1. Should the estimate populate `totalElements`?
2. Design metadata distinguishing `EXACT`, `ESTIMATE`, and `asOf` timestamps.
3. When exact counts are required, which source and snapshot are trustworthy?
4. How do you avoid leaking counts belonging to other tenants?

### Exercise H — Keyset + hasNext

A timeline sorts by `(created_at DESC, id DESC)`, size 10.

1. How many rows does page 1 fetch?
2. Which key pair becomes the cursor?
3. Write the PostgreSQL tuple predicate for the next page.
4. If an old row updates `created_at`, does keyset still guarantee no skips?
5. What protections should wrap the cursor token?

### Exercise I — Export Requiring Row-Count Verification

An export needs the exact 500,000 qualifying orders as of the closing cutoff while new transactions continue arriving.

1. Why can running `COUNT(*)` first followed by dynamic offset pagination produce a count/item mismatch?
2. Design a snapshot/materialized export job.
3. If only IDs are stored, can row contents still change?
4. How do you reconcile `expectedCount`, `processedCount`, and processing errors?
5. How must retention and access control for the export be managed?

## 27. Guide to Answering Architecture Questions

For any new API, walk through these decisions in order:

1. **Goal:** Display totals, jump pages, or simply load next?
2. **Unit:** Paginating orders, line items, customers, events, or aggregated groups?
3. **Query:** Are filters, tenant scope, sort order, tie-breaker, and indexes clear?
4. **Payload:** Do we need `totalElements`/`totalPages`, or `items`/`hasNext`/cursor?
5. **Cost:** Does counting scan huge sets, JOINs, or DISTINCT? Does listing hit deep offsets?
6. **Freshness:** Must total and items share a snapshot? Can subsequent requests see new writes?
7. **Correctness:** For exports/batches, must the target set be frozen and processed idempotently?
8. **Security:** Do counts, items, cursors, and caches enforce proper permissions and tenant scope?
9. **Operations:** Are timeouts, size/offset caps, metrics, retries, and benchmarks in place?
10. **Testing:** Have you simulated cross-request inserts/deletes/updates and count/list snapshot skew?

## 28. Pre-Production Checklist

1. Have you confirmed the UI **truly needs a total count** rather than just "Load more"?
2. When returning totals, do fields distinguish `EXACT` from `ESTIMATE` and include timestamps where needed?
3. Does `COUNT(*)` enforce the exact same filters, tenant scope, soft deletes, and permissions as the items query?
4. With JOINs, does counting measure the right **pagination unit** rather than joined rows?
5. Does the list query have a total `ORDER BY` with a unique tie-breaker?
6. When only `hasNext` is needed, do you fetch `size + 1` and omit the extra probe element?
7. Are page size, offset, and overflow checks enforced in Java?
8. When using Spring, did you pick `Page` or `Slice` intentionally and inspect the generated SQL?
9. Have you distinguished offset `Slice` from genuine keyset/cursor pagination?
10. Do count and list need the same snapshot within an HTTP response, and is isolation configured accordingly?
11. Have you avoided holding transactions open across multiple user page clicks?
12. If using `COUNT(*) OVER()`, have you measured full-set scan costs and handled empty-page cases?
13. If caching or maintaining counters, have you handled invalidation, concurrency, replays, and reconciliation?
14. Are count and `hasNext` protected against leaking unauthorized or cross-tenant data?
15. Have you tested mutations between page 1 and page 2 and understood offset/keyset limitations?
16. For exact reports, have you pinned the dataset, snapshot contents, and reconciliation pipeline?
17. Have you measured p95/p99, CPU/IO, index scans, deep offsets, and count query ratios?
18. Have you tested count 0, exact multiples of size, full last page, partial last page, and past-the-end pages?

**Conclusion:** `COUNT(*)` and `hasNext` are not two equivalent ways to write SQL; they answer **two different product questions**. Total counts provide exact scale at the chosen query/cutoff at potentially substantial cost. Checking for a next page via `LIMIT size + 1` suffices for sequential browsing, avoiding full-set counting while omitting total page counts and without freezing data. Choose your strategy from business requirements, combining deterministic ordering, indexes, authorization, isolation, mutation handling, and realistic load testing to build Java persistence that is both accurate and efficient.
