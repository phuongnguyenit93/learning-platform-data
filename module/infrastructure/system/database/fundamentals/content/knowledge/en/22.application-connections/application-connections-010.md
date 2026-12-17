# Pagination Limits, Result Sizes, and Data Transfer Volume

A transaction history page displays only 25 rows, yet the transactions table holds tens of millions of records. If the application loads every transaction and then slices 25 rows for display, the database, network, application server, and browser all process massive unnecessary data. Even if the application caps the row count, if each row carries a multi-megabyte JSON document, responses can still become huge and slow.

When an application connects to a database, performance depends on the entire data path: **how many rows the query selects, how many columns each row holds, how data is read and serialized, how many bytes cross the network, and how fast the client consumes results**. Pagination, page size limits, result limits, and transfer volume controls keep this path bounded.

This lesson belongs to the **Application Connections** chapter of module **DATABASE_FUNDAMENTALS**. Examples use PostgreSQL and web APIs, though the same principles apply to desktop applications, background services, reporting, and other database management systems.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why applications should avoid loading large unpaged result sets into memory.
2. Distinguish `OFFSET`/`LIMIT` pagination from keyset/seek pagination.
3. Design deterministic sort orders with unique tie-breaker keys.
4. Choose page sizes and enforce server-side maximum limits.
5. Distinguish returned row counts from payload size in bytes.
6. Reduce data transfer by projecting only required columns and avoiding N+1 queries.
7. Understand the impact of `COUNT`, `JOIN`, concurrent mutations, and indexes.
8. Distinguish API page pagination from database cursors, streaming, and batch processing.
9. Design secure cursor tokens and keep filters consistent across pages.
10. Measure performance using `EXPLAIN`, statistics, and real response sizes.

## 2. Why Limit Result Sets?

Suppose the transactions table has 8 million rows. The application needs to show the 25 most recent transactions for one account. If the query fetches every row and slices the array in application code, the system must:

- Read and transmit millions of rows from the database.
- Decode data types in the driver.
- Allocate memory for unneeded objects.
- Serialize and discard most of the data.
- Push large byte volumes over the internal network.
- Hold connections longer and slow down other requests.

Even when the database reads quickly, the application still has to receive and process the payload. Bottlenecks can appear in the network, driver, garbage collector, JSON serialization, or client.

### 2.1. Limit results directly in SQL

Simple example:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

The database needs to return at most 25 rows for this query. The application never loads the entire history just to trim it down.

### 2.2. Limiting row count does not guarantee byte limits

Two queries both returning 25 rows can transfer vastly different data volumes:

| Result | Rows | Data per row | Estimated raw payload |
|---|---:|---:|---:|
| Transaction list | 25 | 150 bytes | 3,750 bytes |
| Profiles with attachments | 25 | 500 KB | 12.5 MB |
| Results with large JSON blobs | 25 | 2 MB | 50 MB |

These are illustrative estimates excluding protocol overhead, JSON keys, field names, and encoding. Designs therefore need both **row limits** and **byte/payload limits**.

### 2.3. Layered protective limits

A resilient API enforces limits across multiple layers:

- SQL caps the rows and columns retrieved.
- Backend validates page size, filters, and sort fields.
- Drivers read results in controlled chunks.
- API enforces response size caps or splits heavy content into separate endpoints.
- Reverse proxies/gateways enforce appropriate request/response limits.
- Clients fetch incrementally on demand instead of pulling unbounded datasets.

Never rely solely on the UI to limit results. Callers can pass huge page sizes or invoke APIs directly.

## 3. Pagination with OFFSET and LIMIT

A familiar pagination pattern uses `LIMIT` to bound row count and `OFFSET` to skip prior pages' rows.

### 3.1. Basic syntax

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25 OFFSET 0;
```

Second page:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25 OFFSET 25;
```

Page three uses `OFFSET 50`, and so on.

- `LIMIT` caps how many rows to return.
- `OFFSET` specifies how many rows to skip before returning results.
- `ORDER BY` establishes result order.

### 3.2. Always use a deterministic ORDER BY

Without `ORDER BY`, the database guarantees no row order. Two runs of the same `SELECT` can yield different orders due to query plans, vacuum, data edits, or internal storage changes.

Even with `ORDER BY` on a non-unique column, ordering among tied rows remains non-deterministic.

Example sorting only by timestamp:

```sql
ORDER BY occurred_at DESC
```

If multiple transactions share the same timestamp, the database can order tied rows differently across requests. Add a unique key as a secondary tie-breaker:

```sql
ORDER BY occurred_at DESC, transaction_id DESC
```

This tie-breaker stabilizes total ordering, provided sort keys do not mutate in ways that shift rows across pages.

### 3.3. Advantages of OFFSET/LIMIT

- Easy to understand and implement.
- Fits UIs with page numbers, page-jump buttons, and jumping directly to a page.
- Combines easily with varied filters.
- Integrates smoothly with pagination libraries and reports.
- First and shallow pages perform acceptably when backed by proper indexes.

### 3.4. Drawbacks at large OFFSETs

Suppose a user requests page 20,000 with page size 25:

```sql
SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25 OFFSET 499975;
```

The database still has to locate and step past hundreds of thousands of preceding rows before returning 25 rows. Even though only 25 rows cross the wire, server traversal cost grows with `OFFSET`.

Large `OFFSET`s can cause:

- Reading or scanning huge numbers of entries only to discard them.
- Higher CPU and I/O consumption.
- Rising latency on deep pages.
- Concurrent deep-page requests contending for resources.
- Unstable pages when rows are inserted or deleted between calls.

Proper indexes reduce sort and lookup costs, yet they do not make skipping hundreds of thousands of rows free.

### 3.5. Concurrent data changes between pages

Suppose page 1 returned the 25 newest rows. Before the client fetches page 2, 5 new transactions are inserted at the top of the list. When the client requests `OFFSET 25`, those 5 new rows occupy positions 1–5, pushing rows already viewed on page 1 down into page 2 as duplicates.

Conversely, if rows prior to `OFFSET` are deleted, the next page shifts upward and skips rows the user never saw.

This happens because each HTTP request typically runs in a separate snapshot. Multi-request pagination does not inherently share one long-lived consistent snapshot.

## 4. Keyset / Seek Pagination

Keyset pagination uses the key values of the last row on the current page as a bookmark for the next page. Instead of asking the database to skip 500,000 rows, the query seeks rows directly following that known boundary in sort order.

### 4.1. Example with two sort keys

Assume sort order is:

```sql
ORDER BY occurred_at DESC, transaction_id DESC
```

First page:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Suppose the last row of page 1 has:

- `occurred_at = 2026-12-10 09:30:00+00`
- `transaction_id = 88001`

The next page filters for pairs strictly less than that boundary:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
  AND (occurred_at, transaction_id)
      < (TIMESTAMPTZ '2026-12-10 09:30:00+00', 88001)
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

In PostgreSQL, row-value comparison cleanly expresses the continuation predicate for two non-null columns sorted both `DESC`. Adjust operators when mixing sort directions or handling nullable columns.

### 4.2. Why keyset usually scales better on deep pages

The query seeks directly to the key range starting after the previous page's boundary. With a matching B-tree index aligned to the filter and sort order, the database seeks to that region and reads only the bounded row slice.

Example index:

```sql
CREATE INDEX account_transactions_page_idx
ON account_transactions (
    account_id,
    occurred_at DESC,
    transaction_id DESC
);
```

The index leads with `account_id` for equality filtering, followed by timestamp and ID matching the sort order. Keyset does not magically make every query fast—additional filters, statistics, selectivity, and fetched payload still matter—but it eliminates linear `OFFSET` scanning overhead on matching access paths.

### 4.3. Pagination keys must be stable

Cursor columns should:

- Form a deterministic, unique combined order.
- Rarely or never mutate after creation.
- Have consistent data types and comparison rules.
- Handle `NULL` explicitly if nullable.
- Be backed by an appropriate index.

Sorting by a mutable `updated_at` lets rows jump backward or forward between pages when updated. When browsing creation history, `(created_at, unique_id)` is usually far more stable.

### 4.4. Nullable columns and mixed sort directions

Row comparisons with `NULL` can evaluate to `UNKNOWN`. If cursor columns can be `NULL`, explicitly define `NULLS FIRST`/`NULLS LAST` and craft matching continuation predicates rather than blindly applying `<`.

Mixing `ASC` and `DESC` columns—for example `priority ASC, created_at DESC, id DESC`—requires branched predicates or boolean expansion matching each column's direction. Always test the exact query and index against your sort directions.

### 4.5. Keyset does not automatically create a fixed snapshot

Keyset avoids `OFFSET` drift from inserts at the top of the list, yet it still does not freeze all pages in one snapshot:

- New rows whose keys fall before the cursor will not appear in subsequent pages.
- New rows whose keys fall after the cursor may appear.
- Rows deleted before being reached will vanish.
- Rows whose sort keys mutate can jump past the cursor, causing duplicates or omissions.

If an application requires traversing an immutable point-in-time dataset, use a dedicated snapshot/export job or fixed watermark rather than expecting separate HTTP requests to share one database snapshot.

## 5. Choosing OFFSET vs. Keyset

| Criterion | OFFSET/LIMIT | Keyset/seek |
|---|---|---|
| Implementation simplicity | Simple | Requires cursor encoding and seek predicates |
| Jumping to arbitrary pages | Convenient | Hard; suited for sequential navigation |
| Early pages | Fast with proper indexes | Fast with proper indexes |
| Deep pages | Expensive due to skipping discarded rows | Generally stable with matching indexes |
| Inserts/deletes between requests | Can duplicate or skip due to shifted offsets | Resilient to head inserts, though not a snapshot |
| Cursor state | Optional | Must carry last row's boundary keys |
| Best-fit use cases | Small admin tables, numbered pages, small sets | Feeds, histories, large list APIs |

No single pattern fits every screen. If users need to jump straight to page 347, `OFFSET` is easier. If users scroll sequentially through massive histories, keyset is generally superior.

## 6. Choosing Page Sizes and Maximum Limits

Page size is the maximum rows requested per call. It directly governs:

- Rows the database must fetch.
- Bytes sent over the network.
- Driver and application memory allocation.
- Serialization duration.
- Client rendering time.
- Request and connection hold durations.

### 6.1. Small vs. large page sizes

| Page size | Pros | Cons |
|---:|---|---|
| 10–25 | Small payloads, snappy UI rendering | More round trips when scanning large sets |
| 50–100 | Fewer requests, fits admin grids | Larger payloads and processing time |
| 500–1,000 | Suitable for small batches | Memory heavy, slower, higher load |
| Tens of thousands | Useful in controlled background jobs | Unsuitable as a default for interactive APIs |

These are illustrative ranges, not strict rules. Ideal page size depends on row width, SLAs, network, driver behavior, and client capabilities.

### 6.2. Enforce defaults and server-side ceilings

Example API handling `page_size`:

```text
DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100

requested = parse_integer(query.page_size, default=DEFAULT_PAGE_SIZE)
page_size = clamp(requested, min=1, max=MAX_PAGE_SIZE)
```

The backend should:

- Apply a default when missing.
- Reject or clamp negative/invalid numbers.
- Enforce a server-controlled ceiling.
- Never trust clients to obey limits on their own.
- Apply tighter ceilings for heavy endpoints.
- Log/alert on abusive callers repeatedly requesting massive sizes.

You may return HTTP `400` on out-of-range sizes or clamp per your API contract. Consistency and documentation matter most.

### 6.3. Never let clients request unlimited rows

Avoid patterns allowing clients to fetch everything by passing huge `page_size` values or omitting `limit`. Backends must always enforce bounds, even when export features exist.

Large exports belong in dedicated authenticated, scoped, throttled workflows with progress tracking and temporary output storage.

### 6.4. Cap deep page depth

With `OFFSET`, you can cap maximum offset or page number. If users need deeper records, offer filtered searches, date ranges, or keyset cursors.

Capping deep pages is not merely an optimization—it prevents accidental or malicious clients from triggering expensive database scans.

## 7. Limiting Transfer Volume by Bytes

Row count alone does not reflect response size. A single row can contain long text, JSON blobs, binary images, or attachments.

### 7.1. Select only required columns

Avoid:

```sql
SELECT *
FROM customer_documents
WHERE customer_id = 501
LIMIT 25;
```

If the UI only displays ID, creation date, and status, write:

```sql
SELECT document_id, created_at, document_status
FROM customer_documents
WHERE customer_id = 501
ORDER BY created_at DESC, document_id DESC
LIMIT 25;
```

`SELECT *` pulls unneeded heavy or sensitive columns. Explicit column projection cuts I/O, network bytes, decoding cost, and accidental data exposure.

### 7.2. Separate metadata from heavy content

If rows store PDF files or multi-megabyte JSON payloads, list endpoints should return only metadata:

```sql
SELECT document_id, file_name, content_type, byte_size, created_at
FROM customer_documents
WHERE customer_id = 501
ORDER BY created_at DESC, document_id DESC
LIMIT 25;
```

Fetch heavy payloads via a separate detail/download endpoint by document ID with its own authorization and size limits. For large files, prefer object storage and pre-signed expiring URLs over streaming files through list APIs.

### 7.3. Never truncate structured data arbitrarily

Slicing a text or JSON string mid-payload corrupts formatting and alters meaning. When previews are needed:

- Provide a dedicated truncated preview field.
- Include `has_more` or `content_available` flags.
- Serve full content from a detail endpoint.
- For binary assets, use HTTP range requests or streaming.
- Never truncate identifiers, keys, or exact numeric values.

### 7.4. Enforce response body budgets

Backends can enforce byte budgets on responses. When results exceed the budget:

- Reduce page size row counts.
- Drop non-essential fields.
- Move heavy blobs to download endpoints.
- Return an explicit error if a single record exceeds policy.
- Emit response size metrics.

Distinguish serialized JSON payload size from raw database row size: JSON expands payloads with repeated key names, escaping, and stringified numbers.

## 8. Fetching One Extra Row to Detect More Pages

APIs commonly need to indicate whether another page exists. A simple technique is requesting `page_size + 1` rows.

For `page_size = 25`, query up to 26 rows:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 26;
```

Backend logic:

```text
has_more = rows.length > page_size
items = rows[0:page_size]

if has_more:
    next_cursor = cursor_from(items[-1])
else:
    next_cursor = null
```

Return only 25 rows to the client. The 26th row only determines `has_more`.

With keyset pagination, build `next_cursor` from the **last row actually returned** (`items[-1]`), not the discarded 26th row—otherwise the next request will skip that 26th row.

This `limit + 1` trick also works with `OFFSET` to set `has_more`, though large-offset traversal costs still remain.

## 9. Total Row COUNT and Its Performance Impact

Some UIs display "Page 1 of 2,340" or "58,421 results." Getting exact totals usually requires running `COUNT`:

```sql
SELECT COUNT(*)
FROM account_transactions
WHERE account_id = 501;
```

`COUNT` can be costly when predicates match large sets. On huge tables, counting every matching row can cost far more than fetching one small page.

### 9.1. COUNT(*) OVER()

You can compute the total alongside rows:

```sql
SELECT
    transaction_id,
    occurred_at,
    amount,
    COUNT(*) OVER () AS total_count
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

While convenient, a window count often forces the engine to scan/process the entire filtered set before emitting the first page, erasing much of `LIMIT`'s early-stop benefit. On large datasets, benchmark carefully rather than assuming it is cheaper than two queries.

### 9.2. Alternatives

- Return only `has_more` without an exact total.
- Run `COUNT` separately only when users explicitly request it.
- Cache counts briefly when slight staleness is acceptable.
- Use planner/statistical estimates for dashboards not needing exact totals.
- Narrow search scopes by date range or mandatory business filters.

Avoid computing exact totals on every list request unless the UI truly requires it.

## 10. Pagination with JOINs and One-to-Many Data

A classic mistake is joining a parent table to a child table and applying `LIMIT` directly. If one order has multiple line items, `LIMIT 25` returns only partial slices of a few orders.

Example:

```sql
SELECT o.order_id, o.ordered_at, i.item_id, i.product_name
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
WHERE o.customer_id = 501
ORDER BY o.ordered_at DESC, o.order_id DESC
LIMIT 25;
```

Here, `LIMIT 25` caps **joined output rows**, not 25 orders. An order with 10 line items consumes 10 of those 25 slots.

### 10.1. Paginate the parent table first

Select the page of parent IDs first, then fetch child rows for those IDs:

```sql
WITH page_orders AS (
    SELECT order_id, ordered_at
    FROM orders
    WHERE customer_id = 501
    ORDER BY ordered_at DESC, order_id DESC
    LIMIT 25
)
SELECT
    p.order_id,
    p.ordered_at,
    i.item_id,
    i.product_name
FROM page_orders p
LEFT JOIN order_items i ON i.order_id = p.order_id
ORDER BY p.ordered_at DESC, p.order_id DESC, i.item_id;
```

The outer query can return more than 25 rows due to line items, yet exactly 25 parent orders are paginated. If child counts per parent can explode payload sizes, return parent metadata first and paginate or lazy-load child items separately.

### 10.2. Aggregate child data

If the list only needs item counts or totals, aggregate instead of returning every child row:

```sql
SELECT
    o.order_id,
    o.ordered_at,
    COUNT(i.item_id) AS item_count
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.order_id
WHERE o.customer_id = 501
GROUP BY o.order_id, o.ordered_at
ORDER BY o.ordered_at DESC, o.order_id DESC
LIMIT 25;
```

Optimal SQL and plans depend on schema, indexes, and data distribution. Verify query semantics so `LEFT JOIN` and aggregation behave as intended.

## 11. Avoiding N+1 Queries When Loading Pages

Suppose a page lists 25 orders. The application runs 1 query to load orders, then fires 1 query per order to fetch each customer or item list—totaling 26 round trips for a single page.

This is the **N+1 query pattern**, multiplying network round trips and connection hold times.

Mitigations:

- `JOIN` needed related columns in one controlled query.
- Use a batched `WHERE id IN (...)` query for the page's IDs.
- Configure ORM eager loading while verifying the generated SQL.
- Aggregate or paginate child data separately.
- Avoid wide Cartesian joins that multiply rows or repeat huge parent columns.

One giant `JOIN` is not automatically better than two batched queries; if a join produces massive intermediate rows or duplicates large blobs, a parent query + batched child query can outperform it. Measure round trips, row counts, and transferred bytes.

## 12. API Cursors vs. Database Cursors

The word "cursor" appears at two distinct layers.

### 12.1. API cursor tokens

An API cursor is an opaque token encoding the continuation boundary in a list, for example:

```json
{
  "last_occurred_at": "2026-12-10T09:30:00Z",
  "last_transaction_id": 88001
}
```

The client receives the token in a response and echoes it in the next request. Tokens may be encrypted or signed to prevent tampering.

A cursor token should bind:

- Last row sort keys.
- Filter or query fingerprint.
- Token format version.
- Watermark or snapshot boundary if applicable.
- Tenant or permission scope if required by design.

Never embed secrets or unnecessary PII inside tokens. Base64 is encoding, not encryption or tamper protection. HMAC signatures detect tampering without hiding payload contents.

### 12.2. Database cursors

Drivers can use server-side cursors or fetch sizes to read results incrementally instead of loading everything into client RAM. In PostgreSQL, SQL cursors typically live inside a transaction:

```sql
BEGIN;

DECLARE transaction_cursor NO SCROLL CURSOR FOR
SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC;

FETCH FORWARD 100 FROM transaction_cursor;
FETCH FORWARD 100 FROM transaction_cursor;

CLOSE transaction_cursor;

COMMIT;
```

Database cursors fit controlled batch processing or exports. However, they keep a transaction and usually a connection open throughout traversal. Long transactions retain snapshots, impede PostgreSQL tuple cleanup, and occupy pool connections.

### 12.3. Do not confuse the two cursors

| Characteristic | API cursor | Database cursor |
|---|---|---|
| Lives in | API/client protocol | Database session |
| Purpose | Marks boundary for next page | Fetches result set chunks incrementally |
| Holds a transaction? | Not necessarily | Usually yes |
| Can be stateless? | Yes, if token encodes needed boundary | No, standard SQL cursors are stateful |
| Best suited for | Feeds, large list APIs | Backend batching/exports/streaming |
| Main risks | Forged tokens, filter mismatches, drifting rows | Long transactions, held connections |

For interactive APIs, keyset cursor tokens let each HTTP request execute inside its own short transaction. For large backend exports, server-side cursors work well if duration, cancellation, and connections are tightly managed.

## 13. Streaming and Backpressure

Streaming transmits data incrementally instead of buffering the entire result set before sending a giant HTTP response.

### 13.1. Benefits

- Cuts peak backend memory usage.
- Improves time-to-first-byte.
- Supports large data exports and pipelines.
- Pairs cleanly with batched driver fetching.

### 13.2. Backpressure

If a client reads slower than the database produces rows, the backend must apply backpressure: pause reading from the driver or bound internal buffers. Reading everything into RAM before writing to HTTP achieves HTTP-level streaming without saving server memory.

### 13.3. Risks of long connections and transactions

Streaming directly from a database cursor to an HTTP client ties up the database connection as long as the user takes to download. If the network stalls or the client hangs:

- Connections stay pinned for long durations.
- Transactions and snapshots linger open.
- Pools exhaust when multiple clients download concurrently.
- Queries keep running on the DB even after clients disconnect unless cancellation propagates to the driver.

For very large exports, run an asynchronous background job to generate a file in storage and let the client download it separately. This decouples DB query duration from user download speed.

## 14. Maintaining Consistency Across Pages When Data Changes

Each paginated API call typically runs in its own transaction, meaning page 1 and page 2 can observe different database states.

### 14.1. Transaction snapshots

In PostgreSQL, `REPEATABLE READ` holds a consistent snapshot within one transaction. However, holding a single transaction open across multiple HTTP requests or user reading pauses is unsuitable because connections and snapshots remain held far too long.

### 14.2. Fixed data watermarks

One approach pins an upper boundary such as `created_at <= as_of` or max ID at start time:

```sql
SELECT MAX(transaction_id) AS high_watermark
FROM account_transactions
WHERE account_id = 501;
```

Subsequent pages enforce `transaction_id <= high_watermark` to exclude rows inserted after the watermark. This only works when keys grow monotonically and semantics allow it; it does not freeze updates or deletes on older rows.

### 14.3. Export snapshots

If reporting requires an exact point-in-time dataset, build a controlled snapshot/export workflow: bounded transactions, staging tables, database snapshots, or reporting replicas. Weigh storage cost, runtime, and snapshot retention limits.

Never promise users that multi-page interactive APIs represent an immutable snapshot unless the backend explicitly guarantees it.

## 15. Indexes Supporting Pagination

Pagination performs well only when filter predicates and sort orders have efficient access paths.

Example:

```sql
SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
  AND (occurred_at, transaction_id)
      < (TIMESTAMPTZ '2026-12-10 09:30:00+00', 88001)
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Candidate index:

```sql
CREATE INDEX account_transactions_page_idx
ON account_transactions (
    account_id,
    occurred_at DESC,
    transaction_id DESC
);
```

### 15.1. Design principles

- Place equality filter columns first in composite B-tree indexes.
- Follow with cursor and sort columns in exact matching order and directions.
- Include the unique tie-breaker column in the order.
- Add `INCLUDE` columns only for frequently fetched fields with measured benefit.
- Avoid creating a separate index for every minor query variation when existing indexes suffice.

### 15.2. Measuring execution plans

Inspect with:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Check scan types, estimated vs. actual row counts, buffer hits/reads, timings, sort nodes, and discarded rows. Compare shallow `OFFSET`, deep `OFFSET`, and keyset queries on realistic data volumes.

Do not declare victory just because you see `Index Scan`. An index scan can still touch huge numbers of rows or heap pages; sequential scans are sometimes faster depending on selectivity.

## 16. Query Limits and Resource Protection

Pagination also defends the system against runaway queries and abuse.

### 16.1. Validate filters and sort keys

- Allow sort keys only from a predefined allowlist.
- Never interpolate client-supplied column names directly into SQL.
- Bind filter values, cursors, and limits via parameters.
- Cap filter counts, search string lengths, and date ranges.
- Enforce tenant/account scope from authenticated server context.
- Never let cursor tokens bypass authorization filters.

Column names and SQL keywords cannot be bound as value parameters. Map API sort keys to fixed SQL expressions rather than concatenating arbitrary text.

### 16.2. Timeouts and query cancellation

Even a small page size can run slow if filters lack indexes or involve complex joins. Layer timeouts appropriately:

- Database `statement_timeout`.
- Application/gateway request timeout.
- Service-to-service call deadlines.
- Cancellation propagation down to the driver when clients disconnect.
- Concurrency caps on heavy exports.

PostgreSQL example:

```sql
BEGIN;

SET LOCAL statement_timeout = '3s';

SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;

COMMIT;
```

Three seconds is illustrative only. Tune timeouts to your SLAs and workloads rather than copying blindly. If `statement_timeout` triggers inside an explicit transaction, the transaction enters an aborted state and must roll back before reusing the connection.

### 16.3. Rate limits and concurrency limits

Rate-limiting rapid sequential page requests per client or API key protects the database from scraping or buggy client loops. For exports, enforce queues, worker limits, and per-tenant quotas.

Never inflate interactive `page_size` limits to replace proper export workflows. Interactive endpoints need tight, predictable bounds.

## 17. Paginated API Response Pattern

Keyset response example:

```json
{
  "items": [
    {
      "transaction_id": 88025,
      "occurred_at": "2026-12-10T09:35:00Z",
      "amount": "125000.00",
      "status": "POSTED"
    }
  ],
  "page_size": 25,
  "has_more": true,
  "next_cursor": "eyJ2IjoxLCJ0cyI6Li4ufQ.signature"
}
```

A well-defined API contract clarifies:

- `page_size` is an upper bound, not a guarantee of full pages.
- `has_more` signals whether additional records may exist.
- `next_cursor` is valid only with the exact same filters and sort order.
- Expired or tampered cursors return clear errors.
- Filters and sorts must not silently mutate between pages.
- Concurrent writes may change subsequent results unless snapshot semantics are explicitly promised.

For `OFFSET`, responses may include `page`, `page_size`, and `total_count` when page numbers are genuinely required. With keyset, exact total page counts generally do not apply.

## 18. Testing Pagination and Data Volumes

Testing goes beyond checking row counts. Verify ordering, continuity, payload bytes, resource usage, and behavior under concurrent writes.

### 18.1. Ordering and boundary tests

- Insert multiple rows sharing identical timestamps.
- Verify unique tie-breakers produce stable ordering.
- Traverse all pages end-to-end and verify zero duplicates or gaps.
- Test `page_size` of `1`, default, max, and above max.
- Test first cursor, last cursor, malformed cursors, and tampered cursors.

### 18.2. Concurrent mutation tests

While a client iterates through pages, insert and delete rows from another session. Verify behavior matches the API contract. Keyset avoids `OFFSET` head-insert drift without creating an immutable snapshot.

### 18.3. Byte and memory tests

Measure:

- Returned row counts.
- Actual serialized JSON payload sizes.
- Bytes read from the DB and transferred over the network.
- Peak backend memory usage.
- Decode/serialization durations.
- Time-to-first-byte and total response latency.
- Held connection counts.

Include records with oversized fields in test data to verify byte caps actually trigger.

### 18.4. Concurrency load tests

Simulate concurrent users paginating, hitting deep pages, applying low-selectivity filters, and running exports. Watch latency percentiles, pool saturation, CPU, I/O, and query timeouts.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Loading everything and slicing in backend | Excessive DB/network/memory waste | SQL `LIMIT` and server-side page sizes |
| Missing `ORDER BY` | Non-deterministic page order | Always sort explicitly |
| `ORDER BY` on non-unique column | Tied rows shift across pages | Add a unique key tie-breaker |
| Very large `OFFSET` | Scans and discards huge row counts | Use keyset or cap page depth |
| Limiting only row count | Massive payloads via JSON/BLOB/TEXT columns | Column projection, byte limits, separate endpoints |
| Using `SELECT *` | Reads and exposes unneeded columns | Project explicit columns |
| Exact `COUNT` on every request | Scans large sets just to render one page | `has_more`, cached counts, or on-demand counts |
| `LIMIT` after one-to-many `JOIN` | Returns partial parent records | Paginate parent IDs first, then fetch children |
| N+1 queries | High round trips and held connections | Controlled `JOIN`, batch queries, or verified eager loads |
| Streaming holding long transactions | Ties up connections and snapshots | Background export jobs or bounded fetches |
| Cursor token unbound from filters | Next page shifts dataset unexpectedly | Bind filter/sort fingerprint into token |
| Trusting client to cap `page_size` | Client requests massive pages | Validate and clamp on the server |
| Not canceling queries on client disconnect | DB keeps wasting work | Propagate cancellations and deadlines |
| Ignoring response byte metrics | Row counts mask bloated payloads | Track response sizes and memory |

## 20. Process for Designing a List API

### Step 1. Identify UI/caller requirements

Do users need random page jumps or continuous scrolling? Is an exact total count required? Do they need full documents or preview summaries?

### Step 2. Define dataset scope and ordering

Lock down tenant/account filters, business predicates, sort order, and unique tie-breakers. Never allow clients to bypass authorization scopes.

### Step 3. Select the pagination model

- `OFFSET`/`LIMIT` for moderate lists needing page jumping.
- Keyset for feeds or massive datasets traversed sequentially.
- Database cursors or export jobs for large batch processing.

### Step 4. Define page size and byte budgets

Set defaults, maximums, response byte budgets, and per-field limits. Provide detail endpoints when items exceed list payload caps.

### Step 5. Design SQL and indexes

Apply projection, filters, ordering, and limits in the database. Create indexes tailored to real queries, then verify with `EXPLAIN ANALYZE`.

### Step 6. Define cursor and response contracts

Ensure tokens capture boundary keys and bind filters/sorts. Specify `has_more`, invalid token errors, end-of-list behavior, and mutation semantics.

### Step 7. Measure and monitor

Track latency, returned rows, payload bytes, query duration, buffer reads, pool usage, timeouts, and client cancellations. Tune based on real telemetry.

## 21. Self-Check Exercises

### Exercise 1. Why avoid loading all data?

A table has 2 million rows; the UI shows 20 rows.

**Question:** Why shouldn't the backend `SELECT` everything and slice the first 20?

**Answer:** Doing so forces the database, driver, network, and backend to process massive unneeded data. Use `WHERE`, `ORDER BY`, and `LIMIT` in SQL to trim results at the source.

### Exercise 2. ORDER BY with tie-breaker

A query sorts by `created_at DESC`, and many rows share the same timestamp.

**Question:** What must be added so page ordering is deterministic?

**Answer:** Add a unique key, such as `id DESC`, to establish a deterministic total order among tied `created_at` rows.

### Exercise 3. Deep OFFSET

Page size is 50; a client requests page 10,000.

**Question:** What issue does `OFFSET`/`LIMIT` hit?

**Answer:** `OFFSET` is `499,950`. The database must step past nearly half a million rows only to discard them before returning 50 rows. Keyset pagination suits deep sequential traversal better.

### Exercise 4. Keyset cursor

Sort order is `occurred_at DESC, transaction_id DESC`. The last row on the page has timestamp `T` and ID `900`.

**Question:** What is the continuation condition in PostgreSQL if both columns are non-null?

**Answer:** Use `(occurred_at, transaction_id) < (T, 900)` with the matching `ORDER BY` and `LIMIT`. Build the cursor from the last row actually returned.

### Exercise 5. Client-supplied page size

A client sends `page_size = 1,000,000`.

**Question:** What must the backend do?

**Answer:** Validate the integer and enforce a server-side ceiling—rejecting or clamping per API contract. Never trust client UI limits.

### Exercise 6. Row limit vs. byte limit

An API returns 10 rows, each carrying 4 MB of JSON.

**Question:** Why can `page_size = 10` still overload the system?

**Answer:** Raw payload size is already ~40 MB before overhead. Use column projection, previews, byte budgets, and separate endpoints for heavy payloads.

### Exercise 7. COUNT(*) OVER()

A query needs only 20 rows yet adds `COUNT(*) OVER()` to return an exact total.

**Question:** Why can this slow down the query?

**Answer:** The window count may process the entire matching row set before emitting the page, negating `LIMIT`'s early-stop advantage. Consider `has_more` or cached/separate counts where suitable.

### Exercise 8. One-to-many JOIN

An order has 8 `order_items`. A query `JOIN`s orders and items with `LIMIT 25`.

**Question:** What does `LIMIT 25` actually cap?

**Answer:** It caps 25 joined rows, not 25 orders. Paginate the parent orders table first, then load child items for that page of orders.

### Exercise 9. API cursor vs. database cursor

An API returns `next_cursor` to the client. Does the database connection have to stay open between the two HTTP requests?

**Answer:** No. An API cursor token encodes the boundary keys used in a fresh keyset query on the next request. Database cursors are session-bound and hold transactions/connections open.

### Exercise 10. Streaming

A backend streams database query rows straight to a browser over a slow connection.

**Question:** What risks must be managed?

**Answer:** Connections and transactions can remain held long, pools can exhaust, snapshots linger, and queries keep running if clients disconnect without cancellation propagation. Use backpressure, cancellation, timeouts, or background export jobs.

### Exercise 11. Data changes between pages

A client uses `OFFSET`. While paginating, 5 new rows are inserted at the top of the list.

**Question:** What can happen on the next page?

**Answer:** Row positions shift down, causing rows seen on the previous page to reappear. Keyset is less vulnerable to head inserts, though it still does not freeze a snapshot.

### Exercise 12. Multiple choice

Which statement is most accurate?

A. `LIMIT 25` guarantees the response will not exceed 25 KB.

B. Keyset pagination always guarantees a consistent snapshot across all requests.

C. Pagination requires a deterministic `ORDER BY`, backend-enforced limits, and attention to payload byte size.

D. Base64-encoded cursor tokens are automatically encrypted and tamper-proof.

**Answer:** **C**. A confuses row counts with bytes; B confuses keyset with snapshots; D confuses encoding with encryption/signing.

## 22. Summary

Pagination and result limits ensure applications fetch only the data needed per interaction. True efficiency depends on row counts, row widths, query plans, driver reading modes, and network payload volume.

- **OFFSET/LIMIT** is simple and fits moderate lists or numbered page jumping, but deep pages get costly and shift under concurrent writes.
- **Keyset pagination** seeks from the previous page's boundary keys, fitting large feeds and histories when backed by stable orders and indexes.
- **ORDER BY must be deterministic**, usually needing a unique key as a tie-breaker.
- **Page sizes must be enforced server-side** with hard ceilings; row limits do not replace byte budgets.
- **Project only needed columns**, separate heavy blobs, prevent N+1 queries, and avoid exact `COUNT` unless necessary.
- **API cursors differ from database cursors.** SQL cursors and streaming hold transactions/connections open; restrict them to controlled batches with cancellation.
- **Measure both query execution and transfer volume.** Track `EXPLAIN`, buffers, latency, payload bytes, memory, and connection pool metrics.

Design from real client needs: sequential scrolling vs. page jumping, exact totals vs. `has_more`, per-row byte weight, and tolerance for concurrent mutations. Choosing the right pagination strategy, page size, byte budget, indexes, and API contract ensures the database works only as needed and the application transfers only useful data.
