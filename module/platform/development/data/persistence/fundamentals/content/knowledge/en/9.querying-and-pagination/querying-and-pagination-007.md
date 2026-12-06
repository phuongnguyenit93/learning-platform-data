# Offset Pagination and Its Limits When Data Changes

## 1. The Problem: Page 1 Is Right, Yet Page 2 Can Still Be Wrong

A Java API displaying a list of orders typically returns up to 20 records at a time. When the user clicks "Next page," the application increments the `page` parameter and runs a SQL query with `LIMIT` and `OFFSET`. This approach is intuitive, supports jumping to specific page numbers, and often works well for small, rarely changing lists.

However, while the user is viewing the first page, the system may concurrently:

- Insert a new order.
- Delete or hide an old order.
- Change status from `NEW` to `PAID`, moving an order into or out of the filter.
- Update a sort column such as `updated_at`.
- Lag while replicating data to a read replica or search engine.

When that happens, **`OFFSET` measures position inside *each query's current result*, without remembering the list the user previously saw**. The next page can repeat a record from the prior page, skip a record, or report a different total page count.

For example, with 3 orders per page sorted newest first:

```text
At T1:   [A, B, C, D, E, F]
Page 1:  LIMIT 3 OFFSET 0  -> [A, B, C]

A new order X appears at the head of the list.

At T2:   [X, A, B, C, D, E, F]
Page 2:  LIMIT 3 OFFSET 3  -> [C, D, E]
```

Record **C appears twice**. There is no SQL syntax bug; `LIMIT 3 OFFSET 3` faithfully did its job at T2, yet the expectation of "continuing cleanly from page 1" was broken.

This lesson focuses on **offset/limit** pagination in persistence, its limitations under mutating data, its impact on correctness and performance, Java/PostgreSQL implementation, and when to switch to **keyset/cursor pagination** or a controlled consistent dataset.

> **Principle to remember:** `ORDER BY` defines the order of *each query result*; `LIMIT/OFFSET` cuts a slice at the current position; neither mechanism freezes data across multiple HTTP requests.

## 2. Defining `LIMIT`, `OFFSET`, and Page Numbers

In PostgreSQL:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :page_size
OFFSET :offset;
```

- `LIMIT`: Caps the **maximum number of rows** returned.
- `OFFSET`: Skips that many leading rows from the sorted query result.
- `ORDER BY`: Defines the ordering so "skip N rows" has a clear meaning.
- `WHERE`: Defines the qualifying row set; every page must apply the **same filter** to continue the same list.

With **1-based** page numbers, the standard formula is:

```text
offset = (pageNumber - 1) * pageSize

pageNumber = 1, pageSize = 20  => OFFSET 0,  LIMIT 20
pageNumber = 2, pageSize = 20  => OFFSET 20, LIMIT 20
pageNumber = 3, pageSize = 20  => OFFSET 40, LIMIT 20
```

Frameworks such as Spring Data index pages internally starting from **0**, so define the conversion cleanly at the API boundary.

**Never compute offset with that formula before validating `pageNumber` and `pageSize`.** Negative pages, zero page sizes, huge limits, or unbounded page numbers can trigger errors, exhaust resources, or overflow `int` arithmetic.

### 2.1. `OFFSET` Is Not an ID or a Timestamp

`OFFSET 1000` means skipping 1,000 **rows in the current query's result set**. It does not mean:

- Skip the 1,000 smallest order IDs.
- Start after ID 1000.
- Fetch data "older than" a certain timestamp.
- Resume by identity after the previous page's last record.

Consequently, changes near the top of the list shift the positions of rows behind them, even when those underlying rows did not change.

## 3. Minimum Requirement: Deterministic and Stable Ordering

If you write:

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
LIMIT 20 OFFSET 20;
```

then **no order is guaranteed**. The database is free to pick any execution plan—index scan, heap scan, or parallel scan—and return order can vary between executions.

Adding `ORDER BY created_at DESC` helps, yet is **still insufficient** when multiple records share the same creation timestamp:

```text
created_at = 10:00:00.000  -> A, B, C share the timestamp
```

Sorting only by `created_at` leaves the order among A, B, and C undefined in SQL. If the tied group straddles a page boundary, one run can place A on page 1 while another places A on page 2.

### 3.1. Use a Unique Secondary Key

```sql
ORDER BY created_at DESC, id DESC
```

When `id` is unique and `created_at` is valid, the pair `(created_at, id)` forms a **total order** for the result set.

| Sort approach | Deterministic order? | Immune to data changing between pages? |
|---|---|---|
| No `ORDER BY` | No | No |
| `ORDER BY created_at DESC`, with timestamp ties | Not fully | No |
| `ORDER BY created_at DESC, id DESC`, unique ID | Yes, for a given data state | **No** |
| `ORDER BY updated_at DESC, id DESC` | Yes at each instant | **No**; rows can also jump as `updated_at` changes |

Deterministic ordering solves "results jittering even when data is static." It **does not** eliminate positional drift caused by inserts, deletes, or edits between requests.

### 3.2. Nulls, Collations, and Sort Modes

If a sort column allows `NULL`, specify `NULLS FIRST` or `NULLS LAST` per requirements, and design cursors accordingly if using keyset.

When sorting text, collation, accent/case sensitivity, and comparison rules affect order. For dates and times, store and compare with an appropriate type such as `TIMESTAMPTZ` rather than sorting formatted date strings.

When an API accepts `sort=...`, **allow selection only from a designed allowlist of fields**; never concatenate user-supplied column names or `ORDER BY` expressions directly into SQL.

## 4. Demonstrating Bugs Under Mutating Data

To see clearly, assume an initial newest-first list with `pageSize = 3`.

### 4.1. INSERT at the Head: Duplicate Records

```text
T1: [A, B, C, D, E, F]
    Page 1 OFFSET 0  -> [A, B, C]

T2: insert X at the head
    [X, A, B, C, D, E, F]
    Page 2 OFFSET 3  -> [C, D, E]
```

**C is duplicated** because after adding X, C moved from third place to fourth place. Starting page 2 at offset 3 puts C right at the top of the page.

### 4.2. DELETE Before the Boundary: Skipped Records

```text
T1: [A, B, C, D, E, F]
    Page 1 OFFSET 0  -> [A, B, C]

T2: delete A
    [B, C, D, E, F]
    Page 2 OFFSET 3  -> [E, F]
```

**D is skipped**: at T1, D was right after C; once A is deleted, D shifts from fourth to third place, so `OFFSET 3` skips D.

Seeing page 2 return 2 items (since only 5 rows remain) does not mean the user saw all 5 rows. The user saw A, B, C, E, and F, yet **never saw D**.

### 4.3. UPDATE on Sort Field: A Row Moves by Itself

Suppose sorting by `updated_at DESC`. Record E is modified after page 1 loads, moving E to the top:

```text
T1: [A, B, C, D, E, F]
    Page 1 -> [A, B, C]

T2: update E, E jumps to the head
    [E, A, B, C, D, F]
    Page 2 OFFSET 3 -> [C, D, F]
```

C can repeat. Although E was never seen on page 1, it now sits *before* page 2's offset window and disappears from this traversal.

Changing **filtered attributes** creates similar effects. Viewing `status = 'NEW'` orders while one transitions to `PAID` drops that order from the set and shifts all trailing positions up.

### 4.4. Concurrent Changes Can Overlap

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as Java API
    participant DB as PostgreSQL
    participant JOB as Other writer

    UI->>API: GET /orders?page=1&size=3
    API->>DB: ORDER BY ... LIMIT 3 OFFSET 0
    DB-->>API: A, B, C
    API-->>UI: A, B, C
    JOB->>DB: INSERT X / DELETE A / UPDATE E
    DB-->>JOB: COMMIT
    UI->>API: GET /orders?page=2&size=3
    API->>DB: ORDER BY ... LIMIT 3 OFFSET 3
    DB-->>API: Shifted result set
    API-->>UI: Possible duplicates or omissions
```

The write operations can still be **correct, atomic, and committed**. Pagination drift comes from stitching together independent queries over different data states, not from the database violating ACID.

## 5. What Does "Correct" Mean for a Continuously Changing List?

Before picking a solution, ask what users and the business expect.

| Need | Appropriate promise | Is offset/limit enough? |
|---|---|---|
| Admin list supporting page jumps, tolerating live shifts | "Shows the latest slice at each query's point in time" | May suffice if communicated clearly and sorted deterministically |
| Continuous "Load more" feed | "Continue after the last viewed record" | Usually warrants cursor/keyset |
| Financial report export | "No duplicates, no gaps, reconcilable to a data cutoff" | Usually insufficient when every page runs a fresh query |
| Iterate to update every matching row | "Every target row is processed per policy" | Offset often skips rows if the job modifies/deletes the filtered set |
| Small, rarely changing table | Prioritizes simplicity and page jumping | Offset can be a reasonable choice |
| Product search with lagging index | Freshness disclosed per engine/index | Must also account for replica lag and search semantics |

A "live" list changing over time **cannot simultaneously reflect every latest update and guarantee clean traversal of a fixed set** without defining cutoffs, ordering, and scope explicitly.

### 5.1. Business Correctness vs. Browsing Experience

Seeing an order twice in an admin UI may merely be a minor annoyance. Yet if an automated job **charges money**, **sends emails**, or **deletes records** twice based on offset pages, the exact same bug becomes a severe business incident.

Operations with side effects require **idempotency, transaction boundaries, locking, and reconciliation**, not just UI pagination tweaks.

## 6. PostgreSQL Schema and Offset Query Example

Suppose an orders table:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELLED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);
```

To list `PAID` orders for a tenant, newest creation time and descending `id`:

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :size
OFFSET :offset;
```

An index that can support this query pattern:

```sql
CREATE INDEX ix_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
```

This is **one illustrative index choice**. If common queries omit `status` or support multiple sort orders, analyze the actual workload and query plans before selecting indexes.

This index also carries write cost: whenever `status` updates or new orders arrive, the database must maintain the index; every additional index increases IO and can affect write latency.

### 6.1. `LIMIT/OFFSET` Does Not Enforce Access Control

The `WHERE tenant_id = ?` predicate must bind the **tenant from the authenticated context**, never trusting raw client input. In complex systems, add row-level security and database-level authorization policies.

A query with `LIMIT 20` missing a tenant filter still returns 20 records belonging to someone else. Limiting row counts **does not replace authorization checks**.

### 6.2. Use `EXPLAIN` to Inspect Actual Queries

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = '00000000-0000-0000-0000-000000000001'::uuid
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 10000;
```

`EXPLAIN ANALYZE` executes the `SELECT` statement to measure it and generates database load; use an appropriate environment/load window and avoid running it casually during peak production hours. The UUID above is merely syntactic illustration.

Inspect:

- Does the query use the expected index?
- Does it sort a large intermediate set?
- How many rows are read before returning the final 20 rows?
- How do execution time, buffer hits/reads, and IO scale as `OFFSET` grows?
- Are filter predicates selective and applied early?

## 7. The Cost of Deep OFFSET

With `LIMIT 20 OFFSET 100000`, the database typically has to examine and discard a large number of rows to skip 100,000 rows before returning 20. An index helps establish order, yet **does not turn skipping N rows into a free direct jump to position N** in general SQL queries.

Actual complexity depends on the engine and plan, though cost typically grows with `offset + limit`, especially when sorting, complex filtering, or slow storage access is required.

| Page (size 20) | Offset | Preceding rows to skip |
|---:|---:|---:|
| 1 | 0 | 0 |
| 10 | 180 | 180 |
| 100 | 1,980 | 1,980 |
| 1,000 | 19,980 | 19,980 |
| 10,000 | 199,980 | 199,980 |

Actual internal rows processed can be much higher due to filters, joins, or execution plans. This table only illustrates **offset distance**, not specific timings or page reads.

### 7.1. High OFFSET Is Separate from Data Mutation

Even if the dataset is completely immutable, `OFFSET 200000` can still be expensive. Conversely, `OFFSET 20` can still produce duplicates or omissions when inserts/deletes happen near the top of the list.

Thus there are **two distinct reasons** to consider switching to cursor/keyset:

1. Avoiding deep-scan offset overhead.
2. Avoiding positional shifts caused by mutations **ahead of the cursor**.

Keyset still has its own caveats when sort/filter fields change; do not promise it as an absolute snapshot.

### 7.2. Short Final Pages Can Happen Without Errors

With `LIMIT 20 OFFSET 100` on 107 qualifying rows, returning 7 rows is normal. Yet in a continuously changing list, a short page can also result from rows just being deleted or leaving the filter. Applications should not infer that every preceding item was cleanly visited merely because "the last page was shorter than `pageSize`."

## 8. Java/JDBC: Implementing Bounded Offset Safely

A Java example using JDBC to read a page of paid tenant orders requires these decisions:

- API uses 1-based page numbers; repository converts to 0-based offset.
- `size` stays within a valid range, e.g., 1–100 (this bound is only a configuration example).
- Never use plain `int` without guarding against arithmetic overflow when calculating offset.
- Tenant filter comes from the authenticated context.
- `ORDER BY created_at DESC, id DESC` provides deterministic ordering.
- Fetch **`size + 1`** rows to detect whether a next page exists without requiring `COUNT(*)`.
- Do not attempt to hold a long transaction open from page 1 until the user clicks page 2.

### 8.1. Result DTOs

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record OrderRow(
    UUID id,
    String status,
    Instant createdAt,
    long totalMinor
) {}

record OffsetPage<T>(
    int pageNumber,
    int pageSize,
    List<T> items,
    boolean hasNext
) {}
```

`hasNext` indicates that at execution time, more than `pageSize` records existed **past the queried offset**. It does not guarantee the next page will still look identical when the client makes the follow-up request.

### 8.2. JDBC Repository

```java
import javax.sql.DataSource;
import java.sql.*;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class OrderPageRepository {
    private final DataSource dataSource;

    public OrderPageRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OffsetPage<OrderRow> listPaidOrders(
            UUID trustedTenantId, int pageNumber, int pageSize)
            throws SQLException {

        if (trustedTenantId == null) {
            throw new IllegalArgumentException("Tenant is required");
        }
        if (pageNumber < 1 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        long offset = Math.multiplyExact(
            (long) pageNumber - 1L, (long) pageSize);
        int fetchSize = pageSize + 1;

        String sql = """
            SELECT id, status, created_at, total_minor
            FROM orders
            WHERE tenant_id = ? AND status = 'PAID'
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?
            """;

        List<OrderRow> rows = new ArrayList<>();

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {

            ps.setObject(1, trustedTenantId);
            ps.setInt(2, fetchSize);
            ps.setLong(3, offset);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    rows.add(new OrderRow(
                        (UUID) rs.getObject("id"),
                        rs.getString("status"),
                        rs.getObject(
                            "created_at", OffsetDateTime.class).toInstant(),
                        rs.getLong("total_minor")
                    ));
                }
            }
        }

        boolean hasNext = rows.size() > pageSize;
        if (hasNext) {
            rows.remove(rows.size() - 1);
        }

        return new OffsetPage<>(
            pageNumber, pageSize, List.copyOf(rows), hasNext);
    }
}
```

The example assumes Java records/text blocks, PostgreSQL JDBC support for mapping `TIMESTAMPTZ` to `OffsetDateTime`, and no additional complex tenant policies. The code focuses on persistence; controllers must standardize HTTP error mapping, authorization, timeouts, rate limits, and configured caps.

**Why not return 100,000 rows immediately if the client passes that `size`?** Unbounded page sizes easily trigger memory-heavy, bandwidth-heavy, slow queries, creating a denial-of-service risk. Caps must be enforced on the server.

**Why use `long offset`?** Even when `pageNumber` and `pageSize` are `int`s, multiplying them in `int` overflows on large pages. Real applications should still impose a **maximum offset cap** to prevent expensive deep pagination, even when arithmetic does not overflow.

### 8.3. API and Response Contract

Example:

```http
GET /api/orders?status=PAID&page=2&size=20
```

Response shape:

```json
{
  "page": 2,
  "size": 20,
  "hasNext": true,
  "items": [
    {
      "id": "5e729fab-6af1-447a-921c-8ca6e4bde312",
      "status": "PAID",
      "createdAt": "2026-04-10T09:30:00Z",
      "totalMinor": 1990
    }
  ]
}
```

The JSON merely illustrates structure; in real data, when `size=20` and `hasNext=true`, `items` normally holds 20 elements. The sample is shortened for readability.

An offset-based API should clearly document:

- Whether `page` is 1-based or 0-based.
- Whether sort columns are fixed or client-selectable.
- Whether filters must remain identical across page transitions.
- That `hasNext`/`total` may change as data changes.
- Maximum supported page depth or when to switch to cursors/exports.
- That records across multiple calls **do not form a consistent snapshot** unless a dedicated mechanism is provided.

## 9. Spring Data: Page, Slice, and Deterministic Ordering

With Spring Data JPA, a repository can return `Slice`:

```java
import java.util.UUID;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Slice<OrderEntity> findByTenantIdAndStatus(
        UUID tenantId, OrderStatus status, Pageable pageable);
}
```

Service calling with a sort containing a unique key:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

int zeroBasedPage = requestedPage - 1; // validate requestedPage >= 1
Sort order = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));
PageRequest pageable = PageRequest.of(
    zeroBasedPage, requestedSize, order);

Slice<OrderEntity> slice = repository.findByTenantIdAndStatus(
    trustedTenantId, OrderStatus.PAID, pageable);
```

`PageRequest` uses **zero-based** page numbers and its `offset` can grow deep. When backed by a matching index, early pages are efficient; yet deep-offset costs and drift still apply.

**`Page<T>` and `Slice<T>` differ:**

| Type | Typical information | Costs to watch |
|---|---|---|
| `Page<T>` | Item list, total elements, total pages, current page | Often requires a count query; depends on optimizations and implementation |
| `Slice<T>` | Item list, indicator of whether a next page exists | Usually fetches one extra row to compute `hasNext`, typically avoiding a total count |
| Cursor / custom keyset result | Item list + next/previous cursor | Requires composite-sort-key seek queries and token serialization |

`Slice` does not solve mutating data on its own: it can still use offset from the `Pageable` passed in. To avoid deep pages or positional shifts, you need a **true keyset query**, not just a different return type.

### 9.1. N+1 Queries When Rendering Results

Paginating 20 `OrderEntity` instances and then accessing `order.getLines()` in a loop can emit N+1 queries when mapped lazily. Depending on queries and fetch strategy, using projections or a separate query fetching lines for **the page's order IDs** is often more predictable.

Exercise particular caution with fetch joins on one-to-many collections during pagination: joins multiply rows, applying `LIMIT` to joined rows rather than parent entities, or causing the ORM to paginate in memory depending on provider and configuration.

A common pattern:

1. Query a page of **order IDs** with a deterministic `ORDER BY`.
2. Read details/lines for those selected IDs in a second query.
3. Merge results in **the original page's ID order**, never assuming `WHERE id IN (...)` preserves input order.
4. If a consistent snapshot across both queries is needed, choose appropriate transaction isolation.

This is a separate concern from offset drift, yet without handling it, an API returning 20 orders can emit dozens of SQL statements.

## 10. COUNT(\*) and Total Pages When the Dataset Changes

UIs showing "Page 2/150" usually require the total row count:

```sql
SELECT count(*)
FROM orders
WHERE tenant_id = :tenant_id AND status = 'PAID';
```

Given positive `totalCount` and `size`:

```text
totalPages = ceil(totalCount / size)
```

However, `COUNT(*)` and the `items` query can observe **two different snapshots** under `READ COMMITTED` when another transaction commits in between. Then:

- `totalCount` says 101 rows exist, yet the last page has fewer items than expected.
- The UI displays 6 pages, yet after deletions page 6 is empty.
- A new record can increase total pages while the client is browsing.

**A total count is point-in-time information, not a contract promising a fixed row set for future pages.**

### 10.1. Is an Exact Count Needed Every Time?

| Approach | Pros | Cons |
|---|---|---|
| Filtered `COUNT(*)` | Exact row total at a read point | Can be expensive on large sets; can disagree with list snapshot |
| `LIMIT size + 1` | No total needed; determines `hasNext` for current query | Does not support jumping to "last page" or displaying total |
| Approximate/cached count | Fast, low load | Must disclose approximation, staleness, and scope |
| Snapshot / materialized list | Total and pagination consistent over one dataset | Must store target set, manage quotas, permissions, TTL, and lifecycle |

A small admin table may need an exact count; feeds and infinite scroll usually do not. Do not run expensive counts on every request merely because a UI component happens to have a "total pages" box by default.

### 10.2. Counting and Fetching Within One Transaction

In PostgreSQL, executing `COUNT(*)` and `SELECT page` inside a `REPEATABLE READ` transaction allows both queries to read from the same consistent snapshot **within that transaction**. This helps when you want total and items consistent inside **a single HTTP response**.

It does **not** make page 2 in a subsequent HTTP request share the same snapshot if that request opens a new transaction. Holding a transaction open across user clicks is not standard practice: it pins connections, retains old snapshots, and can hinder cleaning up old row versions.

## 11. Isolation, MVCC, and Understanding Consistency Properly

### 11.1. `READ COMMITTED` in PostgreSQL

At `READ COMMITTED` isolation, each `SELECT` statement generally obtains a snapshot of committed data as of when that statement begins. Two consecutive `SELECT`s can observe different commits, **even when executed inside the same READ COMMITTED transaction**.

```text
T1: SELECT page 1       -> snapshot S1
Other writer: COMMIT INSERT X
T1: SELECT page 2       -> snapshot S2
```

Running two offset queries can still encounter drift. Wrapping them in `BEGIN/COMMIT` while staying at `READ COMMITTED` does not automatically give both queries a fixed snapshot.

### 11.2. `REPEATABLE READ` Inside One Transaction

In PostgreSQL `REPEATABLE READ`, queries within the same transaction read from the same transaction snapshot per DBMS MVCC rules, while still seeing changes made by that transaction itself.

If the entire multi-page traversal runs **inside one open transaction**, query results will not be shifted by transactions committing after the snapshot started; however, keeping transactions open across multiple HTTP requests is rarely operationally sound.

**Do not propose "open one transaction from page 1 to page 100 while waiting for the user"** because it:

- Holds a pool connection for a long time.
- Pins old snapshots, increasing MVCC/vacuum pressure.
- Risks timeouts, client disconnects, or session switches.
- Makes load balancing across instances and server restarts hard to handle.
- Fails the "always shows latest data" expectation of live lists.

When browsing a fixed dataset is required, design explicit snapshot/export or supported cursor mechanisms rather than assuming isolation alone solves long browser sessions.

### 11.3. Reading from Lagging Replicas

An API reading page 1 from replica R1 and page 2 from replica R2 with different replication lag can observe differing datasets even with no new primary writes *between the two HTTP requests*.

If the application promises read-your-writes or deals with sensitive state, choose appropriate read sources/replicas and consistency policies. Keyset alone does not solve replica lag or event-ordering issues either.

### 11.4. Pagination Consistency Differs from Transaction Integrity

An order-creation transaction can commit cleanly and accurately, yet a pagination API can still skip orders due to ordering shifts between reads. Conversely, a stable page snapshot does not prove order writes protected inventory properly.

Separate the two goals:

- **Write correctness:** ACID transactions, constraints, isolation, idempotency.
- **Traversal correctness:** Filters and total order, data cutoffs, continuation after last row, handling mutations.

## 12. Keyset/Cursor Pagination: Continuing by Key Instead of Position

For a list sorted by `created_at DESC, id DESC`, the alternative is **keyset pagination**. Instead of counting N rows to skip, the client sends the key pair of the last received row.

First page:

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :size_plus_one;
```

Suppose the last row on the page is:

```text
created_at = 2026-04-10T09:30:00Z
id = 5e729fab-6af1-447a-921c-8ca6e4bde312
```

Next page:

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :size_plus_one;
```

In PostgreSQL, tuple comparison `(created_at, id) < (...)` compares left to right, working cleanly when **both sort keys are descending**, non-null, and unique as a pair.

For mixed sort directions, nullable fields, or complex collations, construct an explicit lexicographic predicate; do not copy a single `<` operator blindly across every sort.

### 12.1. Illustration of an Insert Before the Cursor

```text
Page 1 at T1: [A, B, C]
Cursor:       key of C

T2 inserts X newer than A:
[X, A, B, C, D, E, F]

Page 2 keyset: seeks keys AFTER C
               -> [D, E, F]
```

X does not shift the starting position of the next page, so C does not repeat due to an insert ahead of the cursor. This is a major advantage over `OFFSET 3`.

### 12.2. Illustration of a Delete Before the Cursor

```text
Page 1 at T1: [A, B, C]
T2 deletes A:
[B, C, D, E, F]

Page 2 keyset after C -> [D, E, F]
```

D still appears, because the query does not skip "the first three rows of the new set"; it continues after **C's key**.

### 12.3. Yet Keyset Is Not an Immutable Snapshot

Keyset avoids many **pre-cursor positional shift** bugs, yet:

- If a row's sort field changes, that row can jump to the already-visited or unvisited side.
- If a row leaves the `status = 'PAID'` filter, it stops appearing in subsequent pages.
- A newly inserted row with a timestamp **older than the cursor** (late-arriving data, backfill) can appear on later pages.
- If the sort key is non-unique or unstable, duplicates or omissions can still happen.
- Replica lag and asynchronous index updates can also alter results.

With **immutable** sort keys, keyset gives smooth continuation behavior. For "the exact set at time T0," use a cutoff/snapshot or fixed ID set.

## 13. Cursor Design: Not Just Base64-Encoded Offset

A cursor typically carries fields such as:

```json
{
  "v": 1,
  "lastCreatedAt": "2026-04-10T09:30:00Z",
  "lastId": "5e729fab-6af1-447a-921c-8ca6e4bde312",
  "sort": "createdAt_desc_id_desc",
  "filterFingerprint": "hash-of-validated-query",
  "expiresAt": "2026-04-10T10:30:00Z"
}
```

This is an **illustrative payload**, not a complete token. In production you should:

- Generate cursors on the server after validating filters and sorting.
- Bind the tenant/user scope or access conditions to the token and **re-check permissions** on every request.
- Sign with HMAC or use a random token backed by server-side lookup to prevent client tampering.
- Include a version and expiration time to ease format evolution and avoid eternal tokens.
- Cap length, decode safely, and return clear errors for invalid/expired tokens.
- Never put secrets or sensitive data inside a plain **base64** payload, because base64 **is not encryption**.
- Never treat a cursor as authorization proof or skip tenant filters in SQL.

### 13.1. Filters Must Stay Unchanged When Continuing

A cursor generated for `status=PAID`, sorted `createdAt DESC`, must not be reused when the client switches to `status=NEW` or sorts by `updatedAt`. The server should reject mismatched cursors or restart from page 1.

If allowing filter changes, the clearest behavior is usually **resetting the cursor**, rather than silently applying an old cursor to a different set.

### 13.2. Previous Page with Keyset

When sorting `created_at DESC, id DESC`, to fetch rows **before** the first row of the current page, query with the reversed operator and **ASC order to grab the nearest rows**:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND (created_at, id) > (:first_created_at, :first_id)
ORDER BY created_at ASC, id ASC
LIMIT :size;
```

Then **reverse the result list** before displaying in DESC order. Backward navigation and arbitrary page jumps in keyset require dedicated UI/token design; they do not come as naturally as numeric page offsets.

## 14. Java/JDBC: Keyset Query Sketch

A repository can accept a server-verified cursor:

```java
record OrderCursor(
    java.time.Instant lastCreatedAt,
    java.util.UUID lastId
) {}

record CursorSlice<T>(
    java.util.List<T> items,
    OrderCursor nextCursor,
    boolean hasNext
) {}
```

SQL when a cursor is present:

```sql
SELECT id, status, created_at, total_minor
FROM orders
WHERE tenant_id = ?
  AND status = 'PAID'
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

Java binding example:

```java
import java.sql.*;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.UUID;

// orderCursor has been verified and bound to the API filter/tenant.
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setObject(1, trustedTenantId);
    ps.setObject(
        2, OffsetDateTime.ofInstant(
            orderCursor.lastCreatedAt(), ZoneOffset.UTC));
    ps.setObject(3, orderCursor.lastId());
    ps.setInt(4, pageSize + 1);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Map rows and extract created_at, id from the last row
            // actually returned to the client, not the extra (N+1)th row.
        }
    }
}
```

This snippet illustrates PostgreSQL tuple binding, not a complete class. Handle the cursor-less first page via a separate SQL statement **without the after-cursor predicate**, or via tested branching. Never pass `NULL` into a tuple comparison expecting it to skip the filter automatically.

To emit `nextCursor` accurately, fetch up to `pageSize + 1` rows; if the extra row is present, return only `pageSize` rows and encode **the keys of the last returned row**. Do not anchor the cursor on the probe row, as that would skip it on the next page.

## 15. When a Truly Consistent Dataset Is Required

There are tasks where even keyset is not enough:

- Exporting statements for point-in-time financial reconciliation.
- Issuing documents for a period-close list.
- Jobs processing every record of a set defined at start time.
- Generating an audit list of "exact PAID orders at end of day."
- Repeatedly traversing data with reproducible identical results.

### 15.1. Holding a Snapshot in a Short Transaction

For a **short** server-side job, you can use a `REPEATABLE READ` transaction and a server-side cursor or multiple queries in the same transaction to read one snapshot. Account for timeouts, pool capacity, memory, and MVCC impact.

This fits time-bounded server-side batch jobs, **not** web pages left open for tens of minutes waiting for users to click Next.

### 15.2. Materializing the ID Set

One approach is creating an **export job**:

1. Record filter, tenant, requester, and policy cutoff marker.
2. Within an appropriate transaction/snapshot, determine the list of IDs and **order** to export.
3. Persist `(job_id, ordinal, item_id)` into a job table or protected staging file, along with job version.
4. Paginate by `job_id` and materialized ordinal, rather than offsetting over the live mutating table.
5. When reading details, clarify whether you need a **full content snapshot** or just an **ID-list snapshot**. If exact values at T0 are required, store the content/version at capture time or use versioned reads.
6. Enforce TTLs, permissions, encryption, quotas, and cleanup policies on job artifacts.

A stable ID list prevents **shifts due to inserts/deletes**, yet the underlying rows can still be deleted or modified after job creation. If an exact T0 report is required, storing IDs alone is insufficient.

### 15.3. High-Water Marks and Their Limits

For append-only data with immutable ordering, you can record an upper bound like `max(sequence_id)` or start timestamp and read only records within that bound.

Example:

```sql
SELECT id, sequence_id, payload
FROM append_only_events
WHERE tenant_id = :tenant_id
  AND sequence_id <= :high_water_sequence
  AND sequence_id < :last_sequence
ORDER BY sequence_id DESC
LIMIT :size;
```

This example assumes `sequence_id` is stable and follows suitable allocation rules; the first page without `last_sequence` uses a separate query branch.

**A high-water mark does not automatically produce a true snapshot across all systems.** IDs/sequences may be allocated before transaction commit, late-committing transactions can appear behind the mark, rows may be deleted/edited, and filter rules may change. To guarantee "the exact committed set at T0," verify ID allocation/commit semantics and actual capture mechanics.

## 16. Offset and Bulk Tasks: Bugs When Mutating the Paginated Set

A very dangerous antipattern:

```java
for (int page = 0; ; page++) {
    List<Session> sessions = repository.findExpired(page, 100);
    if (sessions.isEmpty()) break;
    sessions.forEach(repository::delete);
}
```

Suppose 300 expired sessions exist initially:

```text
Page 0: OFFSET 0 LIMIT 100   -> fetches first 100 rows
Deletes those 100 rows.

200 rows remain; old rows 101..300 shift up.
Page 1: OFFSET 100 LIMIT 100 -> fetches old rows 201..300

Old rows 101..200 are SKIPPED.
```

**Your own job mutated the result set, invalidating subsequent offsets.** Never increment offset while deleting or transitioning rows out of the filter as you process them.

### 16.1. Processing Repeatedly from the Head in Batches

One option is always fetching the **leading batch** of still-qualifying records, then deleting or transitioning them inside a transaction:

```sql
WITH batch AS (
    SELECT id
    FROM sessions
    WHERE state = 'EXPIRED'
    ORDER BY expires_at, id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
DELETE FROM sessions AS s
USING batch AS b
WHERE s.id = b.id
RETURNING s.id;
```

Repeat until no qualifying rows remain, with timeouts, retries, and load caps. Because deleted rows leave the set, **do not increment OFFSET** between batches.

When multiple workers run concurrently, `FOR UPDATE SKIP LOCKED` prevents lock contention on already-claimed rows, though it does not guarantee strict order or starvation-freedom; monitor backlog and handle rows skipped for too long.

### 16.2. Keyset Processing for Stable Scans

When simply reading and processing records along an immutable key, keyset works well. Yet if the processing itself changes sort or filter columns, check the exact invariant: a row changing position can cross the cursor. For destructive or financial processing, enforce **command idempotency** and source-side state markers.

## 17. Paginating Over JOINs and Aggregates

### 17.1. Joining Collections Multiplies Rows

Suppose each order has multiple lines:

```sql
SELECT o.id, l.sku
FROM orders o
JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenant_id
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20 OFFSET 0;
```

`LIMIT 20` caps **20 joined rows**, **not 20 distinct orders**. A single order with 15 lines can eat up most of the page.

The common fix is **paginating the parent table first**, then fetching details:

```sql
WITH page_ids AS (
    SELECT id, created_at
    FROM orders
    WHERE tenant_id = :tenant_id
    ORDER BY created_at DESC, id DESC
    LIMIT :size OFFSET :offset
)
SELECT p.id, p.created_at, l.sku, l.quantity
FROM page_ids AS p
LEFT JOIN order_lines AS l ON l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.line_no;
```

This query limits the number of **parent orders** before joining. After joining, output row counts may exceed `size` since each order has multiple lines. If reading details requires a consistent snapshot across steps, set appropriate transaction boundaries.

### 17.2. `DISTINCT` Does Not Automatically Fix Broken Pagination

Adding `DISTINCT` to a JOIN query neither creates a total order nor prevents drift. Sometimes it masks a row-multiplying query pattern while making the query slower.

Identify the true pagination unit: **order, line item, customer, or aggregated group**. Only then choose the query and sort keys.

### 17.3. Aggregated Data

With `GROUP BY`, each output row represents a group rather than a source record. If groups are created or removed as underlying data changes, offsets can still shift. For stable group pagination, specify group keys and read-point consistency clearly.

## 18. Dynamic Sort/Filter and Query Safety

An API allowing:

```http
GET /orders?page=3&size=25&sort=createdAt,desc&status=PAID
```

must enforce:

- **Sort field allowlist:** e.g., `createdAt`, `totalMinor`; never accept arbitrary SQL expressions.
- **Unique tie-breaker:** append `id` at the end if the primary sort column is non-unique.
- **Sort consistency across pages:** if the user changes sort order, reset to page 1 or issue a fresh cursor.
- **Filters and permissions:** enforce tenant, row visibility, and statuses consistently.
- **Time zones:** convert date filters into instant intervals in the business time zone where required.
- **Nulls:** specify null ordering clearly and keep cursor logic consistent.
- **Mutable fields:** sorting by `updatedAt` carries higher drift risk than immutable `createdAt`.
- **Indexes:** you cannot optimize every sort/filter combination; design around real query patterns and traffic.

In Spring, `Sort.by(...)` using property names validated against an allowlist is far safer than concatenating raw input into SQL. Still, constrain query combinations and enforce authorization.

## 19. Pagination in Distributed Systems and Search Engines

When data is replicated:

```mermaid
flowchart LR
    WRITE["Java write service"] --> PRIMARY[("Primary DB")]
    PRIMARY --> REPLICA[("Read replica")]
    PRIMARY --> OUTBOX["CDC / outbox"]
    OUTBOX --> SEARCH[("Search index")]
    UI["Pagination API"] --> REPLICA
    UI --> SEARCH
```

Two pages may be served by systems reflecting commits from **different points in time**. Beyond inserts/deletes, there are also:

- Replica lag and load balancing routing requests to different replicas.
- Search refresh lag before new documents become visible.
- Search relevance scores changing as the index evolves.
- Reindexing or schema migrations altering ordering or membership.
- TTL/retention policies expiring records across sources at different times.

For deep pagination in search engines, many engines offer mechanisms like **search-after**, **point-in-time (PIT)**/snapshots, or bounded-lifetime scrolls. Exact APIs, guarantees, and costs vary by product; verify against your specific engine version. Never run unbounded deep offsets assuming snapshot stability.

### 19.1. Never Use a Search Index as a Transactional Source of Truth

For example, the UI finds a product listed in stock, yet by checkout inventory is gone. Search indexes can lag behind the primary source; inventory checks and updates must be guarded inside the authoritative database or inventory service.

Search pagination solves **browsing experience**, not transactional concurrency control.

## 20. Decision Process for Choosing a Pagination Strategy

Use the following questions as a practical decision tree:

```mermaid
flowchart TD
    A["List needing pagination"]
    B{"Need to jump to\narbitrary page numbers?"}
    C{"Large dataset or\nfrequently changing?"}
    D["Offset/limit + total order\n+ size/offset caps"]
    E["Keyset/cursor\n+ composite index"]
    F{"Need exact dataset\nat a single point in time?"}
    G["Snapshot/export job\nor materialized dataset"]
    H["Define consistency explicitly\nand test concurrency"]

    A --> F
    F -->|Yes| G
    F -->|No| B
    B -->|Yes| C
    B -->|No| E
    C -->|No| D
    C -->|Yes| H
    H --> D
    H --> E
```

The diagram does not claim offset is "wrong" or keyset is "always right." Jumping to page 500 in a rapidly changing dataset cannot simultaneously guarantee without extra state:

- Exact page 500 of a fixed snapshot,
- Always seeing the very latest data,
- And cheap stateless execution.

When requirements conflict, choose priorities, materialize snapshots, or constrain features.

### 20.1. Quick Selection Table

| Requirement | Initial recommendation | Accompanying conditions |
|---|---|---|
| Small list, page jumping is primary | Offset/limit | Total ORDER BY, limit/offset caps, tolerate drift |
| Chronological infinite scroll feed | Keyset/cursor | Stable sort key, suitable index, protected token |
| List with constantly changing status | Bounded cursor or refresh mode | Do not promise snapshot; document filter-exit behavior |
| Report requiring a fixed list | Materialized export/snapshot | Persist data cutoff, permissions, and file lifecycle |
| Large-scale purge/scan job | Leading batch or keyset on stable key | Transactions/idempotency, never increment offset after delete |
| Search-engine-backed data | Search-after/PIT where engine supports | Refresh, tokens, and snapshot lifecycle |

## 21. Measuring Performance and Quality

Useful metrics to monitor:

| Metric | What it reveals |
|---|---|
| `pagination_request_count` by mode | Share of offset, cursor, and export requests |
| `pagination_offset_bucket` | Offset depth distribution; alerts on excessive offsets |
| `query_latency_p95/p99` | Paginated query latency under real load |
| `page_size_distribution` | Whether clients request oversized pages |
| `rows_examined_vs_returned` | How many rows the query processes to return N results |
| `count_query_latency` | Cost of computing totals and page counts |
| `cursor_validation_failures` | Invalid, expired, mismatched-filter, or unauthorized tokens |
| `pagination_duplicate_observed` in tests/safe telemetry | Signals of duplicate-row experiences |
| `replica_lag_seconds` | How far read sources lag behind the primary |
| `export_backlog` and snapshot build time | Responsiveness of consistent reporting |

Avoid putting order IDs, emails, or raw cursors into metric labels. Log correlation IDs, query groups, page sizes, depth buckets, and durations without storing unnecessary sensitive payloads.

### 21.1. Benchmark the Real Workload

Compare at minimum offsets 0, 100, 10,000, and 100,000 over **sufficiently large data**, with matching filters and indexes. Measure cold and warm caches, realistic concurrency, and production-like write rates.

When testing keyset, test a cursor at the corresponding deep position—never compare "page 1 keyset" against "page 10,000 offset." Record p95/p99, returned rows, IO, and CPU, and verify **correctness under concurrent data changes**.

## 22. Testing Pagination Under Concurrent Writes

A test suite should not merely verify page 1 returns 20 rows on a frozen database. Simulate scenarios that trigger drift.

| Scenario | Action | What to verify |
|---|---|---|
| Missing ORDER BY | Two queries with identical filter | Do not rely on incidental order |
| Tied timestamps | Multiple records sharing `created_at` | Sort by `created_at, id` is consistent |
| INSERT before offset | Read page 1, insert newer record, read page 2 | Offset can duplicate; keyset does not duplicate on pre-cursor insert |
| DELETE before offset | Read page 1, delete seen record, read page 2 | Offset can skip the following row |
| UPDATE sort field | Change `updated_at` of an unseen row | Both offset and keyset can be affected depending on new position |
| Filter change | Page 1 `PAID`, page 2 `NEW` | Must reset pagination, reject old cursor |
| Tenant swap | Client tampers with parameter or cursor | Never views another tenant's resources |
| Oversized `size` | `size=1000000` | Server rejects or clamps per policy |
| Negative page or huge offset | `page=-1` or extreme page number | Validated; prevents overflow and runaway scans |
| Count and list under concurrent writes | Commit between two SELECTs | Do not promise shared snapshot under READ COMMITTED |
| One-to-many JOIN | One order with multiple lines | Bounds order count, not joined row count |
| Replica lag | Switch read sources across pages | Freshness observed and handled per contract |
| Self-deleting job per page | Delete 100 rows then OFFSET 100 | Avoid skips by always processing the leading batch |
| Restore/snapshot | Re-read data at a cutoff | Verify counts, contents, and versions per requirements |

### 22.1. JDBC/SQL Test Simulating an INSERT Between Two Pages

Assume a fixture seeds six records ordered `A,B,C,D,E,F` with page size 3:

```java
@Test
void offsetCanRepeatAfterNewRecordInsertedAtFront() {
    List<String> page1 = fixtures.queryOrderLabels(3, 0);
    assertEquals(List.of("A", "B", "C"), page1);

    fixtures.insertNewest("X");

    List<String> page2 = fixtures.queryOrderLabels(3, 3);
    assertEquals(List.of("C", "D", "E"), page2);
    assertTrue(page1.contains(page2.get(0)));
}
```

This is a **conceptual test template**: `fixtures` must run against real SQL, independent transactions, and deterministic timestamps/IDs. It is not claiming offset must return those exact labels for every dataset; the goal is creating a controlled write schedule to reproduce the phenomenon.

### 22.2. Comparison Test for Keyset

```java
@Test
void keysetContinuesAfterLastSeenKeyWhenNewerRecordInserted() {
    var first = fixtures.queryFirstKeysetPage(3);
    assertEquals(List.of("A", "B", "C"), first.labels());

    fixtures.insertNewest("X");

    var second = fixtures.queryNextKeysetPage(3, first.nextCursor());
    assertEquals(List.of("D", "E", "F"), second.labels());
}
```

Tests must verify the fixture's filter, sort, cursor keys, and snapshot assumptions. Also add tests for **UPDATE on sort/filter fields**, since keyset is not promised to eliminate all duplicates or omissions under arbitrary mutations.

### 22.3. Point-in-Time Snapshot Test

For fixed-report requirements:

1. Seed initial data.
2. Create a snapshot/export job at the defined cutoff.
3. Commit inserts, deletes, and updates in another transaction.
4. Paginate through the materialized set.
5. Verify **the ID set and contents** match the snapshot policy.
6. Verify job completion cleans up temporary data per retention rules without leaking data.

If only IDs are materialized, tests must explicitly note that detail contents can change; do not equate "stable ID set" with "immutable value snapshot."

## 23. Common Design Mistakes

**"Having LIMIT makes every query fast."** Deep `OFFSET` can force the database to process huge numbers of rows before returning a small page.

**"`ORDER BY created_at` suffices for stable pagination."** When timestamps tie, a unique tie-breaker like `id` is needed; even then, concurrent writes cause offset drift.

**"Two pages hitting the same database always see the same data."** Each HTTP request usually runs in its own transaction/snapshot; replicas and isolation also affect freshness.

**"`READ COMMITTED` inside one transaction reads a fixed snapshot."** In PostgreSQL, separate statements under READ COMMITTED can see different snapshots.

**"`REPEATABLE READ` solves web pagination lasting tens of minutes."** Holding transactions open long carries serious operational risks; design proper snapshots, cursors, or exports.

**"Keyset guarantees zero duplicates or omissions regardless of mutations."** It only avoids positional drift from pre-cursor changes; sort/filter updates and late arrivals can still cause anomalies.

**"`COUNT(*)` returns the total, so page counts are fixed."** Totals can change; count/list may use different snapshots, and future requests may see different sets.

**"Switching `Page` to `Slice` already uses keyset."** `Slice` can still run offset queries from `Pageable`; you must write an explicit cursor/keyset query.

**"Putting `LIMIT 20` on a JOIN returns 20 orders."** LIMIT applies to joined rows; paginate the parent table first before fetching collections.

**"An expiration cleanup job using `page++` is right."** Deleting earlier rows shifts remaining rows up; incrementing OFFSET skips records.

**"Base64 cursors cannot be tampered with."** Base64 is encoding, not signing or encryption; protect tokens and re-check authorization.

**"Search/replica copies can paginate just like the primary with zero lag."** Account for replication lag, refresh intervals, and engine-specific consistency.

## 24. Practice Exercises

### Exercise A — Duplicates from INSERT

Initial list `[A,B,C,D,E,F,G]`, page size 3.

1. What does offset page 1 return?
2. If X is inserted at the head before page 2 is read, what does page 2 return?
3. Which record repeats?
4. If using a cursor with C's key pair, what predicate should the next page use?

### Exercise B — Omissions from DELETE

List `[A,B,C,D,E,F]`; page 1 returned `[A,B,C]`. Then B is deleted.

1. Write the new list.
2. What does `LIMIT 3 OFFSET 3` return?
3. Which unseen row was skipped?
4. How does a cursor "after C" help here?

### Exercise C — Sorting by `updated_at`

An API sorts by `updated_at DESC, id DESC`. After page 1 loads, a record on page 4 is updated and jumps to the top of the list.

Analyze the difference between offset and keyset. Explain why **neither** guarantees the user sees every record exactly once when the sort field can change.

### Exercise D — Multi-Tenant List Query

Write a PostgreSQL query paginating `PAID` orders for one tenant with `ORDER BY created_at DESC, id DESC`, limit 25, and offset for `pageNumber = 4`. Propose a suitable index and describe how to enforce tenant authorization and page-size bounds.

### Exercise E — Month-End Report Export

A report must list the exact qualifying orders at the closing cutoff. Data continues mutating while 100 pages are downloaded.

Explain why offset or keyset alone is insufficient and design an export job fixing the ID/content set, transaction/snapshot cutoff, reconciliation, authorization, and temporary data cleanup.

### Exercise F — Expired Session Cleanup Job

There are 1,000 `EXPIRED` sessions. A job fetches `LIMIT 100 OFFSET page*100` and deletes the fetched rows.

Illustrate why it can skip rows, write a non-incrementing batch-deletion strategy, and describe handling multiple workers, lock contention, and retries.

### Exercise G — Spring Data and N+1

A repository returns `Page<OrderEntity>` with size 20, and the service accesses each order's `lines` collection. Analyze:

1. When does this trigger 1 + N queries?
2. Why is `JOIN FETCH` on a collection dangerous with pagination?
3. How do you paginate parent IDs first and then fetch lines by ID?
4. How does the count query affect latency?

### Exercise H — Offset Bounds and Performance

An API accepts `page=2_000_000`, `size=100`.

1. Compute the offset via the formula.
2. Why can `int` be unsuitable in general?
3. What limits should the server enforce even when using `long`?
4. When should you propose switching to cursors or exports?

### Reasoning Guide

For each exercise, walk through this sequence:

1. **What is the pagination unit?** Order, line item, group, or event?
2. **Can the dataset mutate?** INSERT, DELETE, soft delete, filter/sort UPDATE, replication lag?
3. **Is the ordering total?** Are there a unique tie-breaker and null handling?
4. **What is the UX/correctness promise?** Live list, sequential browsing, or exact snapshot?
5. **Which technique fits?** Bounded offset, keyset/cursor, or fixed ID/content snapshot.
6. **Where do correctness and security live?** Tenant, permissions, transactions, isolation, retries, idempotency.
7. **How to measure and test?** p95/p99, deep offset, concurrent writers, snapshot/restore.

## 25. Pre-Production Pagination Checklist

1. Have you established a **total** sort order including a unique secondary key like `id`?
2. Are filters and tenant scope applied consistently across every page, using a trusted tenant identity?
3. Are page number and size validated, bounded, protected against overflow, and capped against deep offsets?
4. Does the API clarify that `hasNext` and `totalCount` reflect only data at query time?
5. Have you tested concurrent `INSERT` before a page, `DELETE` before a page, and `UPDATE` on sort/filter columns?
6. If using `COUNT(*)`, have you weighed its cost and potential snapshot divergence from the list query?
7. Have you inspected indexes matching filters/sorts with `EXPLAIN` and benchmarked under realistic load?
8. Does pagination across `JOIN`s preserve the **parent unit** rather than slicing joined rows?
9. In Spring Data, have you distinguished `Page`, `Slice`, and genuine keyset queries?
10. When using cursors, are tokens, filters, tenant, sort, version, expiration, and invalid cursors handled properly?
11. Is everyone aware keyset does not create a snapshot when sort/filter fields mutate?
12. For consistent reports, are snapshot cutoffs/materialized datasets and cleanup jobs in place?
13. Do bulk jobs avoid incrementing offset after deleting or changing status on traversed rows?
14. Do replicas and search indexes have clear lag, freshness, and engine-specific pagination contracts?
15. Have you measured tail latency, deep offsets, scanned rows/IO, count queries, and concurrent load?
16. Have you tested export recovery, access controls, and retention for temporary snapshot data?

**Conclusion:** `LIMIT/OFFSET` is simple and useful when jumping pages over small datasets or when a shifting live list is acceptable. However, offset describes **position within the current result**, so mutations between requests can cause duplicates or omissions. Always enforce a total order, bound queries, and clarify promised consistency. For efficient sequential browsing, consider keyset/cursor pagination; for an exact point-in-time dataset, build a verified snapshot or export workflow. Sound pagination is an integral part of sound persistence design, not just multiplying page numbers by page size.
