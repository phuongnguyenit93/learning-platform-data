# Limitations of Page, Total Page Counts, and Random Page Access

## Learning objectives

After this lesson, you will be able to:

- Distinguish **`Page<T>`**, **`Slice<T>`**, and **cursor-based pagination**; explain why a page 1, 2, 3, ... model does not map directly to how Cassandra traverses data.
- Explain the differences between **total elements (`totalElements`)**, **total pages (`totalPages`)**, **rows per page (`pageSize`)**, and Apache Cassandra Java Driver's **paging state**.
- Understand why `COUNT(*)` and **random page access** are usually expensive in Cassandra; know when to measure, avoid, or design auxiliary tables.
- Use Spring Data Cassandra's `Slice` and `CassandraPageRequest` for a "Next" experience instead of requesting page number + offset like relational SQL.
- Build cursor APIs via the driver's `AsyncResultSet`/`PagingState` or clustering-key seek/keyset, understanding the pros and cons of each approach.
- Design query-driven tables with partition keys, clustering order, and time buckets to optimize list reads, while handling bucket transitions, concurrent updates, consistency, timeouts, and memory bounds.
- Propose practical UI and API contracts when users ask for "last page", total pages, or jumping to any arbitrary page.
- Test cursors, paging state, filter changes, inserts/deletes between reads, and failure scenarios in a distributed Cassandra cluster.

This lesson belongs to the **Projections and Pagination** chapter of **SPRING_DATA_CASSANDRA**. The goal of the module is accessing Apache Cassandra via Spring Data Cassandra with entity mapping, repositories, `CassandraTemplate`, and CQL—while designing tables around queries, partition keys, consistency, paging, and performance. In this lesson, "projection" refers to selecting which columns/data types to return, and "pagination" covers retrieving a slice of a result set without forcing Cassandra to scan or load everything.

> **Core takeaway:** Cassandra is optimized for **queries knowing the partition key and scanning in clustering order**. It has no general-purpose offset operation equivalent to `OFFSET 100000 LIMIT 20` across the entire dataset. Consequently, in many applications, **`Slice` + cursor/next token** is a far more reliable contract than `Page` with total page counts and a "jump to any page" button.

## 1. What does Page mean in Spring Data?

In systems backed by Spring Data JPA/RDBMS, the UI typically renders:

~~~text
Search results: 4,726 records
Page 1 / 237      [1] [2] [3] ... [237]
Per page: 20      [Previous page] [Next page]
~~~

To render this UI accurately, the application needs at least:

1. The subset of records matching the requested page.
2. **Total record count** matching the filter (`totalElements`).
3. **Total page count** derived from total count and page size (`totalPages`).
4. A way to jump directly to the element starting at the requested page's offset.

Spring Data Commons defines these conceptual interfaces:

| Result type | Usually contains | Limitations / notes |
|---|---|---|
| `List<T>` | List of read records | No built-in "has next page" metadata |
| `Slice<T>` | Current contents + whether a next page exists | Does not require knowing total rows or total pages |
| `Page<T>` | Slice contents + `totalElements` and `totalPages` | Requires/supplies total row count; does not magically make the database jump to an offset |
| Cursor API | Contents + `nextCursor` / `hasMore` | Supports sequential traversal; does not inherently know "page 237" |

In Spring Data Commons, `Page<T>` extends `Slice<T>` and adds total metadata. `Page.getTotalElements()` and `Page.getTotalPages()` can only return meaningful values if the data layer **actually knows** the total.

### 1.1. The total-page formula looks simple, yet obtaining its input is hard

Given an exact count `N` of elements and page size `S > 0`:

~~~text
totalPages = ceil(N / S)
~~~

For example, 4,726 records with `S = 20` yields 237 pages. Yet if `N` is only an estimate or continuously changing, `totalPages` is merely a **point-in-time estimate**, not a permanent truth.

Do not conflate:

- **Page number**: a UI concept.
- **Offset**: skipping `(pageNumber * pageSize)` records before reading the target slice.
- **Paging state**: an internal token allowing Cassandra to **resume the same query** from where it stopped.
- **Clustering key cursor**: the last key value used to seek forward via `WHERE` predicates.

### 1.2. Diagram from UI to Cassandra

~~~mermaid
flowchart TD
    A["UI wants page 100 / 237"] --> B{"Totals and offset available?"}
    B -->|Relational SQL| C["COUNT + OFFSET / index"]
    B -->|Cassandra| D["No general-purpose OFFSET"]
    D --> E["Slice / paging state: next page"]
    D --> F["Keyset cursor by clustering key"]
    D --> G["Dedicated index/checkpoint table if jumping needed"]
    E --> H["UI: Load more / Next page"]
    F --> H
    G --> I["UI: Jump to timestamp or checkpoint"]
~~~

Just because an API returns a Java `PageImpl<T>` object does not mean the database supports offsets. `PageImpl` is merely a Java wrapper holding data and metadata; query capability and metadata accuracy are still governed by **data model, algorithm, and counting strategy**.

## 2. Why doesn't Cassandra support arbitrary numbered page access?

Apache Cassandra distributes partitions by token across nodes. Within **one partition**, rows are organized by clustering columns; across different partitions, there is no single global linear order you can index by a table-wide offset.

Example table for an order history screen:

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

This table is optimized for the question:

> "Fetch the newest orders for **customer A in November 2026**."

Matching query:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Knowing the full `(customer_id, month_bucket)`, Cassandra locates the exact partition and reads in clustering order. However, if you want "page 100", there is no general-purpose CQL command like:

~~~sql
-- NOT Cassandra paging syntax:
SELECT *
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
OFFSET 1980 LIMIT 20;
~~~

Cassandra does not interpret offsets like relational SQL. Common ways to reach deeper data are **stepping forward with paging state** across earlier pages, or using **clustering-key seek conditions** when the schema and access path allow.

### 2.1. Why is there no table-wide order?

~~~text
Partition A = (customer_id=A, month_bucket=2026-11)
  2026-11-25 10:00, order X
  2026-11-24 09:00, order Y
  ...

Partition B = (customer_id=A, month_bucket=2026-10)
  2026-10-31 20:00, order M
  2026-10-30 18:00, order N
  ...

Partition C = (customer_id=B, month_bucket=2026-11)
  2026-11-25 11:00, order P
  ...
~~~

Inside each partition, Cassandra maintains clustering order. However, it **does not automatically merge** partitions A, B, and C into a cluster-wide list with jumpable row positions 0, 1, 2, ...

Consequently:

- `ORDER BY created_at DESC` cannot arbitrarily sort every row cluster-wide.
- The partition key must be constrained per CQL rules to use clustering order effectively.
- To traverse multiple buckets, the service must select buckets, coordinate ordering, and manage cursors itself.
- Adding `pageSize=20` only tunes each fetch round trip; it does not create a table-wide positional index.

## 3. Page, Slice, and the practical limits of Spring Data Cassandra

In Spring Data Commons, methods may declare `Page<T>`, `Slice<T>`, or `List<T>` depending on the store module. **Do not assume every Spring Data JPA pagination capability carries over unchanged to Cassandra.**

| Expectation | RDBMS mindset | Reality in Cassandra |
|---|---|---|
| "Give me page 10" | `PageRequest.of(9, 20)` -> offset 180 | Cassandra has no general-purpose `OFFSET`; needs prior pages' cursor or key seek |
| "Return `totalElements`" | Count query may leverage plan/index | Large count queries can scan many rows/partitions and be very costly |
| "Return `totalPages`" | `ceil(totalElements / size)` | No reliable total without counting or maintaining an explicit aggregate |
| "Next page" | New offset or keyset | Maps naturally to paging state/cursor |
| "Previous page" | Backward offset | Requires keeping a cursor stack or designing reverse seek |
| "Last page" | Compute final offset | No fast general-purpose way without a precomputed total/boundary |
| "Load 20 more" | Sequential query | Fits Cassandra's model well |

### 3.1. Why prefer Slice?

`Slice<T>` provides useful methods/behaviors:

- `getContent()`: current page data.
- `hasNext()`: whether more data can be read.
- `nextPageable()`: describes the next request when supported by the module.
- `getNumberOfElements()`: row count placed in the current slice.

It does not require computing `totalElements` or `totalPages`, aligning directly with driver paging state.

In Spring Data Cassandra, advancing pages uses **`CassandraPageRequest`** rather than arithmetic offsets. Specific `Slice`, `Pageable`, and factory APIs can vary across versions; verify against your dependencies when implementing.

### 3.2. Repository example returning Slice

Suppose an entity directly maps the four primary key fields:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "month_bucket",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private String monthBucket;

    @PrimaryKeyColumn(
        name = "created_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public OrderByCustomerMonth() {
    }

    // Appropriate getters, setters, and constructors...
}
~~~

The repository can declare a method returning `Slice`:

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.data.repository.query.Param;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface CustomerOrderRepository
        extends CassandraRepository<OrderByCustomerMonth, MapId> {

    @Query(
        "SELECT * FROM orders_by_customer_month " +
        "WHERE customer_id = :customerId " +
        "AND month_bucket = :monthBucket"
    )
    Slice<OrderByCustomerMonth> findMonth(
        @Param("customerId") UUID customerId,
        @Param("monthBucket") String monthBucket,
        Pageable pageable
    );
}
~~~

**Composite key note:** this example uses `MapId` for an entity declaring multiple `@PrimaryKeyColumn` fields directly. If you model the key using `@PrimaryKeyClass` and a `@PrimaryKey` field, use that key class as the repository ID type. Never replace the composite primary key with a single `UUID`; verify the exact API and mapping on your Spring Data Cassandra version.

Usage example based on `CassandraPageRequest`:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Pageable pageable = CassandraPageRequest.first(20);

Slice<OrderByCustomerMonth> slice =
    repository.findMonth(customerId, "2026-11", pageable);

List<OrderByCustomerMonth> content = slice.getContent();

if (slice.hasNext()) {
    Pageable nextPageable = slice.nextPageable();

    // Query next using nextPageable and the EXACT SAME initial filters:
    Slice<OrderByCustomerMonth> nextSlice =
        repository.findMonth(customerId, "2026-11", nextPageable);
}
~~~

The core idea is starting at the **first** page and advancing via the state returned in the result, rather than passing `PageRequest.of(50, 20)` to jump to page 51. Verify the exact `CassandraPageRequest`/query execution APIs against your chosen Spring Data Cassandra version.

### 3.3. Do not promise Page<T> with default total page counts

Many JPA tutorials show:

~~~java
Page<Order> page = repository.findAll(PageRequest.of(9, 20));
int totalPages = page.getTotalPages();
long totalRows = page.getTotalElements();
~~~

**Do not copy this pattern mechanically to Cassandra.** Most Cassandra access paths lack matching direct offset jumps and do not return counts naturally with the result. Some versions/repository methods may not support `Page<T>` as expected; even if you construct `PageImpl<T>` manually, the total page count is only as accurate as what you **compute and guarantee yourself**.

A better design: a "Load more" or "Next page" UI backed by `Slice`/cursors; if the business genuinely needs totals, build a separate counting mechanism and document its semantics and accuracy clearly.

## 4. Why are COUNT(*) and total page counts expensive?

CQL provides a count syntax:

~~~sql
SELECT COUNT(*)
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?;
~~~

For **a single partition with the full partition key**, Cassandra can count matching rows by reading/scanning that partition's data; however, the cost still scales with the data scanned, tombstones, I/O, and replica state. It is not free metadata automatically maintained for every predicate.

As for a table-wide count:

~~~sql
-- Can be extremely costly and prone to timeouts on large tables:
SELECT COUNT(*) FROM orders_by_customer_month;
~~~

this may scan across many partitions and nodes, becoming very slow and causing operational strain. Never run large table counts on every list request.

### 4.1. COUNT and Page can multiply the cost of every screen

Suppose an endpoint serves 1,000 requests/second and on every call:

1. Runs a query fetching 20 rows for the current page.
2. Runs a second `COUNT(*)` query with the same predicates.
3. Computes `totalPages`.
4. Returns JSON to the UI.

Even if fetching 20 rows is fast, `COUNT(*)` may read vastly more rows—and re-run on every page turn. Consequently, a "Page 1 / 237" UI can cost far more database resources than a "Load more" list.

### 4.2. Totals can shift between reading rows and counting

Under concurrent writes or deletes:

~~~text
T0: SELECT fetches 20 rows
T1: 5 new orders arrive
T2: COUNT(*) returns total at a different read time
T3: API returns Page whose content and total do not share a snapshot
~~~

Cassandra does not provide multi-statement transactional snapshot isolation across an entire read workflow like a high-isolation relational database. Consistency levels such as `LOCAL_QUORUM` control replica responses, not merging two independent queries into an atomic snapshot.

Therefore, even a successful count query may not reflect **the exact same logical moment** as the page contents. Total values also depend on replication lag, concurrent writes, and request timing.

### 4.3. Maintaining separate totals when truly required

If the product must show "About 12,000 orders", practical options include:

| Strategy | Strengths | Limitations |
|---|---|---|
| Omit total | Fast, simple, ideal for infinite scroll | No "last page" button or exact total |
| Per-partition count when small | Simple within tight bounds | Costly on large partitions; still snapshot-skewed |
| Maintain aggregate table `orders_count_by_customer_month` | Fast total reads | Must update, deduplicate, backfill, and reconcile |
| Periodic/estimated total | Fits dashboards tolerant of approximate values | Laggy; must label as estimated/as-of |
| CQL Counter | Optimized increments/decrements | Non-idempotent retries risk double-counting |
| Dedicated analytics/search system | Suits multi-dimensional filtering/aggregation | Sync complexity and eventual consistency contract |

If maintaining totals yourself, never assume ordinary `INSERT`/`UPDATE` statements always add a new row. Upserting the same primary key can overwrite an existing row. Incrementing a counter `+1` on every retry risks **double counting**. Design events, idempotency keys, reconciliation, and total definitions (deleted rows? statuses? cluster-wide?) upfront.

### 4.4. TotalPages may only be estimated metadata

If a report provides `estimatedTotal=4726` with `pageSize=20`, you can display "about 237 pages", yet **you must not** promise users they can jump straight to page 237 without scanning or seeking. Having a total number does not magically create an offset lookup mechanism.

Name API fields transparently:

~~~json
{
  "items": [],
  "pageSize": 20,
  "hasMore": true,
  "nextCursor": "opaque-token",
  "estimatedTotal": 4726,
  "totalAsOf": "2026-11-25T00:00:00Z"
}
~~~

This JSON illustrates an **API contract**, not live output. If you have no pipeline updating estimated totals, omit both `estimatedTotal` and `totalAsOf`.

## 5. Driver paging state: moving forward, not jumping randomly

The Java Driver lets Cassandra return results page by page; later pages are retrieved using state supplied by the server/driver.

~~~mermaid
sequenceDiagram
    participant Client as HTTP Client
    participant API as Spring Boot API
    participant D as Java Driver
    participant C as Cassandra

    Client->>API: GET /orders?month=2026-11
    API->>D: Query with full partition key, pageSize=20
    D->>C: SELECT ...
    C-->>D: rows + paging state
    D-->>API: Current page
    API-->>Client: items + nextCursor
    Client->>API: GET /orders?cursor=...
    API->>D: Resume same query with state
    D->>C: Fetch next page
    C-->>D: rows + next paging state
    API-->>Client: items + new nextCursor
~~~

### 5.1. Page size is neither total rows nor API page number

Java Driver example:

~~~java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement prepared = session.prepare(
    "SELECT order_id, created_at, status " +
    "FROM orders_by_customer_month " +
    "WHERE customer_id = ? AND month_bucket = ?"
);

BoundStatement bound = prepared
    .bind(customerId, "2026-11")
    .setPageSize(20)
    .setIdempotent(true);
~~~

If the query matches 1,000 rows, `pageSize=20` does **not** restrict results to 20 rows. It is the target row count per fetch round trip. When code iterates synchronously over `ResultSet`, the driver automatically fetches subsequent pages:

~~~java
for (Row row : session.execute(bound)) {
    // May trigger fetching subsequent pages.
    process(row);
}
~~~

Therefore, never take a `ResultSet` and convert all rows into a `List` if the API only needs 20 items.

### 5.2. AsyncResultSet exposes each page explicitly

Java Driver 4.x supports `AsyncResultSet` to process one page at a time:

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

session.executeAsync(bound).thenAccept(page -> {
    for (Row row : page.currentPage()) {
        UUID orderId = row.getUuid("order_id");
        // Map rows belonging to the current page.
    }

    if (page.hasMorePages()) {
        // When allowed to load more, call page.fetchNextPage()
        // and handle the CompletionStage along with async errors.
    }
});
~~~

This clarifies the distinction:

- `currentPage()`: rows **currently buffered** for the current page.
- `hasMorePages()`: whether more pages can be fetched.
- `fetchNextPage()`: requests the next page using state.

Never fetch in an unbounded loop when downstream has not finished processing. Enforce backpressure, concurrency bounds, timeouts, and cancellation.

### 5.3. Paging state is an opaque token

**Paging state is not a "page index"** and must never be edited or decoded arbitrarily in application code. To resume properly, supply the state with **the exact same query, bound values, and related options** per the driver contract.

When issuing cursors to clients:

- Prevent clients from altering the token or partition key to read another user's data.
- Sign/protect cursors server-side or store state on the server to prevent tampering; enforce tenant/authorization bindings too.
- Set cursor lifetimes and policies for handling schema, query, or permission changes.
- Never confuse a paging state token with a snapshot: rows can still be inserted, deleted, or updated between requests.
- Avoid unnecessarily logging raw tokens alongside PII.

### 5.4. Why can't you get "page 100" from the initial paging state?

Paging state is produced by the preceding page; obtaining the state leading to page 100 typically requires **stepping through intermediate states** or storing valid checkpoints beforehand. Cassandra provides no function computing "the state of page N" solely from `N` and `pageSize`.

If a UI must support Back/Next, a straightforward pattern is keeping a **stack of cursors** on client or server for the browsing session: cursor for page 1, page 2, ... Stepping back to a previously visited page reuses the saved cursor or corresponding seek condition. When data changes, replaying old cursors still requires accounting for consistency and expiration.

## 6. Seek/keyset pagination using clustering columns

If an application needs cursors **explainable by keys** and sequential paging inside a sorted partition, you can use **keyset pagination**—querying with "key less/greater than the last key of the prior page" instead of offsets.

With the declared table:

~~~sql
PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC)
~~~

First page:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 21;
~~~

If the UI displays 20 rows, the application can fetch **21 rows** to determine `hasMore`, return 20, and keep the key of the **20th row** as the continuation marker.

The next page can be expressed via a tuple clustering range predicate:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
  AND (created_at, order_id) < (?, ?)
LIMIT 21;
~~~

Because both clustering columns are `DESC`, the tuple `(created_at, order_id)` **less than** the last boundary matches rows appearing after that boundary in the sort order. When designing mixed `ASC`/`DESC` orderings or other data types, verify the exact tuple restriction syntax and comparison operators supported by your Cassandra version; never copy `<` mechanically.

### 6.1. Why do you need a unique sort key?

Suppose you use only `created_at` and two orders share the same timestamp:

~~~text
2026-11-25T10:00:00Z | order A
2026-11-25T10:00:00Z | order B
2026-11-25T09:59:59Z | order C
~~~

If the cursor carries only `created_at`, `created_at < lastCreatedAt` can **skip an order** with the same timestamp that was not displayed yet. Including `order_id` in the clustering key and cursor creates a deterministic total order.

In our sample table, the cursor should carry:

~~~json
{
  "customerId": "11111111-1111-4111-8111-111111111111",
  "monthBucket": "2026-11",
  "lastCreatedAt": "2026-11-25T10:00:00Z",
  "lastOrderId": "22222222-2222-4222-8222-222222222222",
  "pageSize": 20
}
~~~

This is only the **logical payload**. Before sending it to clients, wrap it as a **signed opaque cursor** or store the state server-side. `customerId` and `monthBucket` must also be checked against user permissions; signing the token does not replace authorization.

### 6.2. Paginating with LIMIT + 1

Algorithm pattern for page size `S = 20`:

1. Query up to `S+1` rows within the target partition.
2. If at most 20 rows arrive, display all of them with `hasMore=false` for this read.
3. If 21 rows arrive, return only 20 and set `hasMore=true`.
4. Extract the key of the **last returned row**, not the 21st lookahead row.
5. The next page uses a **strict** seek predicate on that key to avoid repeating the last returned row.
6. Never use an offset number to "skip" rows prior to the marker.

Step 4 is critical: if the cursor takes the 21st row's key even though that row was **not** returned to the client, the next query starting after it will **skip that row**.

### 6.3. When is keyset better than paging state?

| Criterion | Driver paging state | Seek/keyset by clustering key |
|---|---|---|
| Goal | Resume a CQL query via internal state | Resume from a sort-key boundary |
| Cursor design | Opaque, generated by driver/server | Key/timestamp payload managed by application |
| Needs dedicated sort keys? | Still needs valid schema/query | Needs stable, unique keys and valid CQL restrictions |
| Jumping to a specific timestamp | Not built-in | Can use matching time/clustering ranges |
| Spanning multiple buckets | Needs extra logic | Needs bucket coordination + seek |
| Changing query/filters | State usually becomes invalid | Cursor must also bind filters/contract |
| Long-lived reusability | Coupled to driver/schema/state; avoid promising | Often more durable if keys/contract stay stable, though still affected by live mutations |
| Security | Prevent client edits | Sign payload; verify tenant/permissions |

Keyset is no cure-all for a query lacking a partition key. Both approaches require query-driven tables and evaluation of concurrent updates.

## 7. "Jump to any page" differs from "go to any timestamp"

Users may ask:

> "Show me **page 100** of my order history."

Before implementing, clarify what they truly want:

- An unchanging ordinal position in a huge record set?
- Orders around a **specific date**?
- Orders with a given `order_id`, `created_at`, or status?
- A frozen report with fixed row numbering?

If the need is "find orders from March last year", a **date/month filter UI** is far better than a page-100 button. Queries by `month_bucket` or clustering ranges directly locate the target slice of data.

### 7.1. Four strategies for random access

| Approach | Fits | Trade-offs |
|---|---|---|
| No jumping; Next/Back only | Feeds, timelines, live lists | UI lacks arbitrary page numbers |
| Jump to timestamp/bucket | Time-ordered history | Requires proper clustering/bucketing and picker UI |
| Periodic key checkpoints | Relatively stable datasets needing jumps near page N | Must build/maintain auxiliary index; drifts as data mutates |
| Materialized snapshot/report | Exports, formal reports needing fixed totals/row numbers | Snapshot generation and storage costs; separate "as-of" SLA |

Never implement jump-to-page like this:

~~~text
for (int i = 0; i < targetPage; i++) {
    fetchNextPage();
}
~~~

on every request and treat it as scalable. Cost grows linearly with page depth, multiplying round trips and server load. This may work for small offline tasks, yet it is unsuitable for interactive APIs jumping to deep pages frequently.

### 7.2. Checkpoints do not solve mutating data by themselves

Suppose you record "start key of page 100" at 09:00. By 10:00, 200 new rows are inserted ahead of it; the checkpoint still points to **a key boundary**, yet it is no longer **page 100** counted from the newest data.

If strict, stable page numbers are mandatory, define **snapshots/as-of points**, rebuild checkpoints per dataset version, or accept that page numbers are approximate. That is a business requirement, not a bug in `CassandraPageRequest`.

## 8. Inserts and deletes between reads: what can go wrong?

### 8.1. New data inserted at the head of the list

Page 1 at 10:00:

~~~text
T100, T099, T098, T097, T096
Cursor = T096
~~~

At 10:01, a new order `T101` arrives. If page 2 uses a keyset seek cursor `created_at < T096`, it resumes cleanly after the old boundary. This keeps backward scrolling steady, though **T101 will not appear** in the ongoing traversal—which is often the desired infinite-scroll behavior.

With offsets, page 2 could **duplicate** rows from page 1 because inserting a new row at the top shifted every offset down.

### 8.2. Rows deleted before the prior marker

When rows before a boundary are deleted, offsets can cause rows to be **skipped** as ordinals shift. Key-based seek is generally less sensitive to mutations **before the boundary**, yet it still provides no snapshot/transaction: inserts, deletes, TTL expirations, or key changes in the unread region can still affect subsequent pages.

### 8.3. Changing a clustering key creates a different logical row

If `created_at` or `order_id` is part of the primary key, changing it is not an in-place column update. Cassandra treats a new primary key as a distinct row address; old rows and other read models must be handled explicitly.

Therefore:

- Use immutable event-creation keys whenever possible.
- Do not place a frequently mutated column like `status` in a timeline's clustering key merely to sort by it.
- If rows must move across tables/buckets, build controlled update/delete and reconciliation flows.
- Define duplicate/missing item handling in cursor contracts when concurrent mutations are permitted.

### 8.4. Consistency level does not create a multi-page snapshot

`LOCAL_QUORUM` enforces a replica quorum within the local DC; it does not create a snapshot across `page1 -> page2 -> page3`. Over requests separated by several seconds, data state can evolve.

If business rules require an exact "data as of 00:00 on Nov 25" report, build a dedicated snapshot/materialization pipeline with an explicit contract instead of expecting ordinary Cassandra pagination to freeze the dataset.

## 9. Paginating across multiple buckets or partitions

`orders_by_customer_month` puts `month_bucket` in the partition key to bound partition size:

~~~text
(customer A, 2026-11) -> November orders, sorted DESC
(customer A, 2026-10) -> October orders, sorted DESC
(customer A, 2026-09) -> September orders, sorted DESC
~~~

If the UI shows chronological history across multiple months, there are two patterns:

**Sequential bucket traversal:** Drain the newest month with a cursor, then advance to the prior month. The application cursor stores `month_bucket` plus the state/lastKey within that bucket. This is straightforward when bucket time ranges do not overlap and bucketing rules are exact.

**Multi-partition merge:** When data spans partitions/shards whose timestamps can interleave, the service fetches leading rows from each source and merges them in global order. The cursor must track progress for **each source**, while bounding parallel fan-out, bytes, and processing time.

No single driver paging state automatically turns queries across multiple buckets into a globally ordered merge. Application code must orchestrate that.

### 9.1. Choosing buckets based on load

| Choice | Pros | Trade-offs |
|---|---|---|
| Single `customer_id` | Simple queries | Partitions can grow unbounded / become hot |
| `(customer_id, month_bucket)` | Caps partition per month | Multi-month history requires coordination |
| `(customer_id, day_bucket)` | Smaller partitions | More requests/partitions for long histories |
| Additional shard key | Spreads heavy write load | More complex cursors and merging |

Pick buckets based on partition size, write rate, row width, request rate, and UI patterns—not just calendar labels. Very active users may need daily/sharded buckets, while low-activity users work fine with monthly buckets.

### 9.2. Projections and payload size limits

For list views, select only UI-required columns:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Avoid `SELECT *` if rows contain unused UDTs, collections, or large payloads. Spring Data interface projections/DTOs help shape the Java return type, yet **do not automatically guarantee Cassandra reads only a subset of columns** across every API/version. Inspect actual CQL and use explicit column selection when optimizing.

When rows are wide, shrinking page size lowers peak memory per fetch while increasing round trips. Measure p95/p99, page count, bytes, and server latency.

## 10. Designing a Cassandra-friendly REST contract

### 10.1. Recommended endpoint

~~~http
GET /customers/{customerId}/orders?month=2026-11&limit=20
~~~

Returns:

~~~json
{
  "items": [
    {
      "orderId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
      "createdAt": "2026-11-25T10:00:00Z",
      "status": "PAID",
      "totalAmount": "150000.00"
    }
  ],
  "limit": 20,
  "hasMore": true,
  "nextCursor": "opaque-signed-token"
}
~~~

Next request:

~~~http
GET /customers/{customerId}/orders?month=2026-11&limit=20&cursor=opaque-signed-token
~~~

Contract details:

- `limit` is clamped server-side to an allowed range (e.g., 1-100 based on benchmarks).
- `cursor` is bound to `customerId`, `month`, sort order, filters, page size, and access rights.
- `nextCursor` appears only when more readable data remains.
- Do not promise `totalPages` without a dedicated total-tracking mechanism.
- Return `400` for malformed/invalid cursors, `403` when unauthorized for the partition, or appropriate contract status codes.
- Never allow a caller to swap a cursor onto a different customer ID without authorization.

### 10.2. Why prefer "Load more" / infinite scroll?

Order timelines, notifications, and event feeds are typically viewed newest-first. Users care far more about jumping to a **date/time window** than "page 845". The UI can:

- Show the newest items with a **Load more** button.
- Offer month/year filtering.
- Display "Showing the 20 most recent orders" instead of "Page 1 / 237".
- If stats are needed, display an **as-of estimated count** separately from the list.
- Support stepping back through already visited pages via a client-side cursor history.

This is not a downgrade; it is an interface aligned with distributed storage that eliminates costly counts and deep offsets.

### 10.3. When the business truly demands Page

Suppose back-office operations strictly require "Total 12,473 results" and "jump to page 300". You can architect a dedicated workflow:

1. User submits filters to create an identified **report job** with an as-of timestamp.
2. The job materializes results in deterministic order with an explicit snapshot/reconciliation strategy.
3. Store a manifest, total record count, block/page checkpoints, or downloadable file format.
4. Back-office pages through the **report's** checkpoints rather than hitting Cassandra with offsets directly.
5. Expire and clean up reports; clarify that total pages belong to the **report snapshot**, not live state.

This approach consumes more resources yet provides an honest contract. If a user simply wants to locate a specific order, adding filters by ID, time, or status is far cheaper than building a massive numbered-page engine.

## 11. Notes on cursor security and data versioning

A cursor can accidentally become an authorization bypass if users tamper with `customerId` or `tenantId`. Store at least:

- Schema/query/cursor version to reject stale tokens after logic changes.
- Partition identity, filters, and sort order.
- Last key or opaque paging state, plus page size.
- Issued-at and expiration timestamps if required by the contract.
- HMAC/signature or server-side state to prevent arbitrary token tampering.
- Re-check authorization on **every request**, not just page 1.

A signed cursor still exposes readable fields if merely Base64-encoded. If tokens carry sensitive metadata, encrypt them or store state server-side instead of only signing. Avoid logging sensitive raw cursors in observability systems unnecessarily.

When CQL/filter/sort changes or a deployment breaks driver/schema compatibility, report that the cursor has expired and ask the client to restart from page 1. Never try forcing an old paging state onto a new query.

## 12. Operations: performance, consistency, and resource limits

| Signal | Question to answer |
|---|---|
| p50/p95/p99 per page | Which pages are slow—early ones or deep in the partition? |
| Request timeouts, unavailable | Missing replicas, slow nodes, or overly broad queries? |
| Pages fetched per API call | Is code accidentally consuming the entire `ResultSet`? |
| Payload size and rows/page | Does page size fit row width, UDTs, and collections? |
| Partition size / hot keys | Are any partitions oversized or experiencing skewed traffic? |
| Tombstones / compaction | Are TTLs or deletes causing heavy tombstone scans? |
| Pool in-flight / retries / speculative attempts | Is the driver adding extra requests that overload nodes? |
| Invalid/expired cursor rate | Are clients changing filters/tokens, deploys invalidating tokens, or TTLs too short? |
| Cross-table projection lag | Does the list view lag behind the detail table? |
| COUNT cost / aggregate freshness | Are totals too expensive or too stale? |

### 12.1. Choosing the right consistency level

In an `RF=3` single-DC keyspace, `LOCAL_QUORUM` typically requires two replicas to respond; `LOCAL_ONE` requires one and may return staler data. Yet **neither** guarantees that a count and pages read seconds apart form a transactional snapshot.

If `orders_by_id` updates immediately while `orders_by_customer_month` is updated asynchronously by a projector, the list can lag even when queried at `LOCAL_QUORUM`. That is **read-model synchronization lag**, distinct from replica consistency.

### 12.2. Bounding page size and backpressure

Never let clients pass `limit=1000000` and drain an entire partition. Bound:

- Maximum page size matching row width and p99 targets.
- Request deadlines and total pages/bytes per call.
- Concurrent exports or long scans.
- Retry and speculative execution budgets for idempotent reads.
- Partition fan-out count per request.
- Memory allocated while mapping rows to entities/DTOs and serializing JSON.

If an API must export millions of rows, use a backpressure-aware job or stream—never buffer everything into a `List` in RAM to return one giant HTTP JSON response.

## 13. Practice: designing a proper paginated API

### 13.1. Problem statement

An e-commerce application requires:

- Viewing order history per customer, newest first.
- Returning at most 20 orders per call.
- A "Load more" button plus the ability to revisit already viewed pages.
- Filtering by month.
- No requirement for exact real-time total order counts.
- When needed, a separate dashboard shows estimated daily order counts.

### 13.2. Step 1 — Use a query-driven table

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

Ensure `created_at` and `order_id` are immutable, and compute `month_bucket` consistently per timezone/business rules. If monthly partitions grow too large, evaluate daily buckets or controlled sharding.

### 13.3. Step 2 — Initial query

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 21;
~~~

Read up to 21 rows to return 20 and determine `hasMore`. If your code uses Spring Data `Slice`, rely on the module's `hasNext`/cursor mechanism; there is no need to manually query 21 rows if the framework already manages lookahead/paging.

### 13.4. Step 3 — Key-based cursor

Take `(lastCreatedAt, lastOrderId)` from the last **returned** row, then query the next page:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
  AND (created_at, order_id) < (?, ?)
LIMIT 21;
~~~

Test with rows sharing the same timestamp; never build boundaries using only `created_at`. If using Java Driver paging state instead of keyset, keep the query and bound values intact and pass state through the proper API.

### 13.5. Step 4 — Set limits and error contracts

- Clamp `limit` server-side.
- Sign cursors or store them server-side with expiry and version.
- Reject cursors mismatching customer, month, or filters.
- If a cursor becomes invalid after a deployment, return a specific error prompting a reload from page 1.
- Prevent leaking another tenant's data if a user alters the URL.

### 13.6. Step 5 — Test scenarios

| Test case | What to observe |
|---|---|
| Customer has 0 orders | `items=[]`, `hasMore=false` |
| Customer has exactly 20 orders | No bogus cursor returned when exhausted |
| Customer has 21 orders | Page 1 has 20, page 2 has 1 |
| Multiple orders sharing a timestamp | No duplicates or omissions thanks to `order_id` tie-breaker |
| New order inserted after page 1 | Keyset cursor continues from old boundary; define policy for new orders |
| Order deleted prior to cursor boundary | Avoids offset-shift bugs; verify result |
| Month/filter changed while sending old cursor | Rejected or instructed to restart |
| Customer A's cursor used for Customer B | Rejected via auth/partition binding |
| Querying across two buckets | Clean bucket transition without reusing the same paging state |
| Replica down at RF3/`LOCAL_QUORUM` | Check availability, p99, and retries |
| Very large partition | Measure latency/tombstones; consider tighter bucketing |
| UI requests page 100 directly | Appropriate UX or dedicated report/checkpoint, never deep scanning in-request |

## 14. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "If `Page<T>` exists, Cassandra has `OFFSET` too." | A Java interface does not add database offset jumping |
| "`totalPages` is free metadata." | Requires total row count, meaning costly counting or maintaining aggregates |
| "`COUNT(*)` is as fast as reading one value." | Can scan many rows/partitions, very expensive on large datasets |
| "`pageSize=20` means only 20 rows total are fetched." | Page size targets rows per fetch; totals are bounded by CQL `LIMIT` or app logic |
| "`LIMIT 20` is enough to get page 2." | Needs cursor/state or seek predicates; `LIMIT` only caps total rows |
| "Paging state holds a page number we can compute." | Opaque token for resuming a query, not an offset |
| "`PageRequest.of(100,20)` jumps straight to page 101." | Cassandra lacks general-purpose random-access offsets |
| "A timestamp-only cursor is good enough." | Duplicate timestamps can skip rows; a deterministic tie-breaker is needed |
| "Page 100 today has the same rows tomorrow." | Inserts/deletes shift positions; define as-of semantics |
| "`LOCAL_QUORUM` makes pages 1-10 a snapshot." | CL does not create multi-request transactions |
| "Pages from two months share one paging state." | Each query/bucket needs its own progress and merge logic |
| "A small projection guarantees Cassandra reads fewer columns." | Must verify actual CQL and column selection |
| "Incrementing a counter on every upsert yields an exact total." | Retries/upserts do not always mean new rows; counters can double-count |
| "Base64-encoding a cursor is secure enough." | Base64 is just an encoding; protect tokens and enforce authorization |
| "To jump deep, fetch through all prior pages in the HTTP request." | Cost scales with depth, causing timeouts and unpredictable load |

## 15. Self-check questions

**Question 1.** Why can't `Page.getTotalPages()` be derived directly from a Cassandra `Slice`?

*Hint:* `Slice` only knows its current contents and whether another slice follows; it holds no total row count.

**Question 2.** Does Cassandra support general `OFFSET 1000 LIMIT 20` like relational SQL?

*Answer:* No. Use paging state/cursors or properly designed keyset seek queries.

**Question 3.** Why can `SELECT COUNT(*)` on a large table severely hurt p99 latency?

*Hint:* Counting may scan vast numbers of rows and tombstones; it is not free metadata.

**Question 4.** What is the difference between `LIMIT 20`, `pageSize=20`, and `hasMore`?

*Hint:* Maximum total rows of the query, target rows per fetch round trip, and whether more data remains to read.

**Question 5.** Why can a cursor containing only `created_at` drop rows when orders share a timestamp?

*Hint:* You need a unique tie-breaker clustering key, such as `order_id`.

**Question 6.** When seeking in `created_at DESC, order_id DESC` order, why must you record the **last returned row** instead of the lookahead row?

*Hint:* Using the unreturned lookahead row as the boundary would skip it on the next read.

**Question 7.** What does `CassandraPageRequest` help support?

*Hint:* Advancing pages via continuation state, not jumping to arbitrary offsets.

**Question 8.** If the list table updates more slowly than the detail table, does raising CL synchronize the two tables?

*Hint:* No; that is application-level projection lag.

**Question 9.** When the UI genuinely requires an exact total as of a point in time, what architecture should you consider?

*Hint:* A snapshot/materialization/report job with explicit versioning and checkpoints.

**Question 10.** Why shouldn't you trust total page counts under concurrent inserts and deletes?

*Hint:* Counting and reading page contents happen at different times with no cross-request transactional snapshot.

**Question 11.** If a cursor embeds customer ID and bucket, is signing the token alone enough to prevent cross-tenant reads?

*Hint:* No. Authorization must be checked on every request.

**Question 12.** Why can raising page size from 20 to 10,000 make an API slower?

*Hint:* Payload size, memory allocation, and decoding overhead grow—on top of tombstones, hot partitions, and network transfer.

## 16. Production checklist

- **Valid access pattern:** table, partition key, and clustering order match the list read path.
- **Right API contract:** favor Next/Back/hasMore with `Slice`/cursors; add totals only with a clear data source.
- **No offset assumptions:** page numbers are UI metadata, not random-access addresses in Cassandra.
- **Stable cursors:** use paging state on identical queries or keysets with full tie-breakers.
- **Token protection:** sign/encrypt or store server-side; verify tenant and filters on every request.
- **Handle change:** versioned/expiring cursors and clear contracts for concurrent inserts/deletes or schema changes.
- **Resource bounds:** cap page size, bytes, concurrency, bucket fan-out, deadlines, and retries/speculation.
- **Minimal projections:** select only columns needed for the list and verify actual CQL.
- **Record totals:** if counting is required, measure cost; aggregates/counters need idempotency and reconciliation.
- **Multiple partitions:** explicit bucket-traversal/merge rules; never expect automatic global ordering.
- **Observability:** monitor p95/p99, pages/fetch, timeouts, unavailable errors, tombstones, partition size, and projection lag.
- **Boundary testing:** 0/20/21 rows, duplicate timestamps, invalid cursors, concurrent inserts/deletes, lagging read models, multi-DC.
- **UX documentation:** clearly state whether lists are live or as-of, totals are estimated or exact, and what page-jumping capabilities exist.

## References

- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): paging, `CassandraPageRequest`, repositories, and query operations.
- [Spring Data Commons – Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html): semantics of `Page`, `Slice`, `Pageable`, and metadata.
- [Apache Cassandra Java Driver 4.x – Paging](https://apache.github.io/cassandra-java-driver/4.19.0/core/paging/): `ResultSet`, `AsyncResultSet`, paging state, and fetch-next-page.
- [Apache Cassandra CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): `SELECT`, `LIMIT`, primary keys, clustering order, and restrictions.
- [Apache Cassandra Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html): query-driven table design, partitioning/bucketing, and distributed system limits.

## Conclusion

**`Page<T>`, total page counts, and random page access** are familiar conveniences in relational databases, yet they are neither free nor directly aligned with Cassandra's access model. A `Slice<T>` or cursor tells you how to **read forward**, whereas `Page<T>` demands a total row count, and page-jump buttons require positional offset addressing that Cassandra does not provide generally.

In **SPRING_DATA_CASSANDRA**, prioritize **partition-key queries, deterministic clustering order, `CassandraPageRequest`/paging state or keyset seeks**, and "Load more" APIs. If the business genuinely requires totals and page jumping, design dedicated aggregates, checkpoints, or versioned snapshot/report workflows with explicit SLAs. Ultimately, combine control over consistency, paging, projections, and cursor security with continuous performance monitoring and testing against mutating data so your paginated APIs hold up in a distributed Cassandra cluster.
