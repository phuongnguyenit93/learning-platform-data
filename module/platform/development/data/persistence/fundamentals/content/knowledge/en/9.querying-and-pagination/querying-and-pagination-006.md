# Limiting Results to Control Memory and Processing Time

In the **Querying and Pagination** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a read query must not only return **the right rows**, it must also return **the right amount of data within a defined time and resource budget**. A Java endpoint fetching a few dozen records usually behaves fine, yet accidentally reading millions of rows can fill the heap, spike GC pauses, hold database connections open too long, saturate bandwidth, and slow down concurrent transactions.

**Limiting results** is not merely slapping on `LIMIT 100`. It encompasses the authorized query scope, rows per response, row width, pagination mechanism, indexes, timeouts, JDBC buffering, concurrency limits, and safe mechanisms for full-dataset exports. The design must align with Java persistence boundaries, querying/indexing, transactions, isolation, consistency, security, backups, and operational needs across the module.

**Learning Objectives**

- Distinguish **rows returned**, **rows processed by the database**, and **bytes held in application memory**.
- Bound scope and page size using `LIMIT`, `ORDER BY`, keyset pagination, and validated parameters.
- Identify trade-offs between `OFFSET` and cursor/keyset at scale or under concurrent writes.
- Use JDBC to load data in pages or streams without accidentally materializing the entire result set.
- Design timeouts, byte caps, access controls, and safe large-export pipelines.
- Test p95/p99 latency, memory/GC, deep scans, cross-page consistency, and connection failures.

## 1. The Problem: Returning an Unbounded List

Suppose an e-commerce platform lets customers view their orders:

~~~java
// Antipattern: unbounded row count, risking heavy heap consumption.
List<Order> orders = orderRepository.findAllByCustomerId(customerId);
return orders;
~~~

If a customer has only 10 orders, the flaw stays hidden. Yet if an enterprise account has 2 million orders and each Java object (fields, structure, and object overhead) averages 1 KiB, the data alone takes roughly **2 GiB** before counting serialization, response buffers, ORM tracking, and temporary copies.

These estimates are purely illustrative: actual object sizes depend on the JVM, object model, references, ORM library, and data. The key point is that **application memory grows with total materialized rows**, while query time, JSON serialization, and network transfer scale with the actual data processed.

An unbounded query path can trigger a cascade of failures:

1. The database must read, sort, or join a huge dataset.
2. Pool connections are held for extended durations; other requests wait.
3. The driver/ORM may buffer rows or build a massive object graph.
4. Java heap, GC, and response buffers suffer pressure; the server slows, times out, or throws `OutOfMemoryError`.
5. Hundreds of MB are sent to the client even if the UI displays only 20 items.
6. Long read transactions can pin snapshots and impede vacuuming old row versions in MVCC DBMSs.

**Do not wait for an OOM before imposing limits.** How many rows may be returned and how results are read form part of the API contract.

## 2. Three Layers of Limits to Distinguish

| Layer | Question to control | Common tools |
| --- | --- | --- |
| **Business scope** | Who may see what data, over what time window and statuses? | `tenant_id`, `customer_id`, permissions, date ranges, bounded filters |
| **Query work** | How many rows/bytes must the DB locate, filter, join, and sort? | Indexes, partitioning, selective predicates, query plans, `LIMIT` |
| **Application payload** | How many rows/bytes are transferred, buffered, and serialized? | Projection, page size, fetch size, streaming, timeouts, byte caps |

For instance, a `SELECT *` with `LIMIT 100` returns only 100 rows, yet if each row carries a 10 MB BLOB, the response still approaches 1 GB. Conversely, a `GROUP BY` over 200 million rows returns only 20 groups yet still scans huge volumes before producing the result.

**Rule:** bounding row count, bounding row size, and bounding *query work* are three separate problems. `LIMIT` directly addresses only the first, and sometimes allows the database to stop reading early when paired with an appropriate execution plan.

## 3. Sample Data Model and Deterministically Ordered Query

SQL examples use PostgreSQL based on an orders table:

~~~sql
CREATE TABLE sales_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('CREATED', 'PAID', 'SHIPPED', 'CANCELLED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    currency CHAR(3) NOT NULL
);

-- Supports listing a tenant's orders by timestamp and tie-breaker key.
CREATE INDEX idx_order_tenant_created_id
ON sales_order (tenant_id, created_at DESC, order_id DESC);
~~~

In this example, `created_at` is treated as **immutable after creation** and `order_id` is unique. Tenant-filtering predicates must receive the tenant from the authenticated identity, **never** trusting an arbitrary tenant ID sent by the client.

Newest-orders list query:

~~~sql
SELECT order_id, created_at, status, total_minor, currency
FROM sales_order
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
LIMIT :page_size;
~~~

The `:parameter` syntax is illustrative; in raw JDBC use `?` and bind parameters. The index above can let the DB locate tenant rows in order without sorting the entire result set, **depending on the execution plan and table statistics**.

### 3.1. Why Does ORDER BY Need a Unique Secondary Key?

Suppose three orders share the exact same `created_at` down to microsecond precision. With only `ORDER BY created_at DESC`, the order among those three rows is **undefined**. During pagination, they can swap places between queries and cause duplicates or omissions.

Adding `order_id DESC` establishes a **total order** over the filtered set:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

Do not rely on the "natural" order of an index, insertion order, or primary key if the query omits `ORDER BY`. The database is free to return rows in a different order whenever execution plans or data conditions change.

### 3.2. Mandatory Scope and Valid Page Sizes

An illustrative API policy:

| Property | Illustrative value | Why |
| --- | --- | --- |
| Default page size | 20 rows | Fits list UIs |
| Max page size | 100 rows | Blocks `size=10000000` requests |
| Min page size | 1 row | Avoids negative, 0, and unexpected math |
| Report history window | e.g., max 90 days for sync API | Curbs overly broad queries; longer ranges use exports |
| Bytes per response | Capped at API/gateway | Prevents oversized rows even with small row counts |
| Timeout | Aligned with measured SLOs | Stops one request from monopolizing resources |

These are **hypothetical parameters**, not universal standards. Pick thresholds based on record width, SLOs, client behavior, and load test measurements.

Validate values before passing them to JDBC; never concatenate `LIMIT` from unvalidated request strings. Java example:

~~~java
static int validatePageSize(Integer requested) {
    int size = requested == null ? 20 : requested;
    if (size < 1 || size > 100) {
        throw new IllegalArgumentException("page size must be from 1 to 100");
    }
    return size;
}
~~~

You can choose either a *clamp* (cap at max) or *reject* (return error) policy; document and enforce it consistently. Request rate limits and concurrency caps remain necessary: 1,000 valid requests of 100 rows each still impose heavy load.

## 4. OFFSET/LIMIT Pagination: Simple, With Known Limits

Pages 1, 2, 3 correspond to offsets 0, 20, 40:

~~~sql
SELECT order_id, created_at, status, total_minor, currency
FROM sales_order
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
LIMIT :page_size OFFSET :offset;
~~~

For page size `S` and 1-based page numbers, offset is `(pageNumber - 1) * S`. In Java, use a wide integer type, check for overflow, and cap page numbers/offsets on synchronous endpoints.

**Advantages:**

- Easy to understand: the client requests page 5.
- Helpful when datasets are small, rarely change, or the UI needs to jump straight to a page.
- Fits many bounded internal admin tables.

**Limitations:**

- At deep offsets, the database still typically walks through and skips preceding rows. `LIMIT 20 OFFSET 1000000` does not mean only 20 rows are processed.
- Each page is a separate query, so inserts or deletes between reads shift row positions.
- `COUNT(*)` for total page counts can become expensive, especially over broad filters.

### 4.1. OFFSET Causes Duplicates or Omissions When Data Changes

Suppose the newest-first list is:

~~~text
Before new record:       [A, B, C, D, E, F]
Page 1, size=3:          [A, B, C]

New order X prepended:   [X, A, B, C, D, E, F]
Page 2 with OFFSET 3:    [C, D, E]
~~~

`C` appeared on both pages. If a leading row is deleted, a row on the next page can be skipped. A deterministic `ORDER BY` **does not prevent position shifts between two queries**.

For continuously updating streams (news feeds, payment histories, live orders), **keyset/cursor pagination** is usually more suitable.

## 5. Keyset Pagination: Continuing After the Last Row

Instead of telling the database "skip the first 10,000 rows," the client passes the sort keys of **the last displayed row**:

~~~sql
-- First page
SELECT order_id, created_at, status, total_minor, currency
FROM sales_order
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
LIMIT :size_plus_one;
~~~

The next page uses PostgreSQL's **tuple comparison**:

~~~sql
SELECT order_id, created_at, status, total_minor, currency
FROM sales_order
WHERE tenant_id = :tenant_id
  AND (created_at, order_id) < (:last_created_at, :last_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT :size_plus_one;
~~~

Because both keys are sorted **descending** and non-null, the `<` tuple comparison matches this seek order. With mixed sort directions, nullable values, or special collations, the predicate must be written explicitly. Do not blindly copy the tuple predicate for every sort style.

**Example:** a list sorted by `(created_at DESC, order_id DESC)` has keys `(12:00, 109)`, `(12:00, 108)`, `(11:59, 110)`, `(11:58, 120)`. If page 1 returns the first two rows, the cursor is `(12:00, 108)`; the next query resumes at `(11:59, 110)` without repeating the second row.

### 5.1. Why Fetch `size + 1`?

If the page size is `S = 20`, query up to **21** rows:

- 21 rows returned → return the first 20 rows, `hasNext = true`; build the cursor from **the last returned row**, not the 21st row.
- 20 or fewer rows returned → return all and set `hasNext = false` for this query state.

This avoids running a `COUNT(*)` just to check whether a next page exists. However, `hasNext` does not guarantee data will still be there on the next request if rows are deleted or permissions/filters change.

### 5.2. Conditions for Keyset to Work Properly

1. Use a **deterministic order with a unique tie-breaker**: `created_at DESC, order_id DESC`.
2. Cursor fields must come from readable rows; a cursor must never jump across tenants or other filters.
3. Sort fields should be **immutable** during pagination. If `status`, rank score, or `updated_at` can change, rows can cross boundaries and duplicate or disappear.
4. All pages must keep the same filters, sort order, and authorization rules.
5. Indexes must match the leading filter and sort order; verify actual plans instead of guessing from SQL alone.

**Limitation:** keyset eliminates deep-offset scanning and top-insertion shifts, **but does not provide a consistent multi-request snapshot**. Updates and deletes on changing data mean pages still may not represent a fixed point-in-time dataset.

## 6. Cursors in APIs: Continuation Markers, Not Access Grants

An API may return:

~~~json
{
  "items": [
    {"orderId": 103, "status": "PAID"},
    {"orderId": 102, "status": "SHIPPED"}
  ],
  "hasNext": true,
  "nextCursor": "opaque-token-from-server"
}
~~~

**Public cursors should be opaque tokens**, never raw SQL fragments or arbitrary filter strings. Logical token contents might include:

~~~json
{
  "v": 1,
  "sort": "created_at_desc_order_id_desc",
  "lastCreatedAt": "2026-11-20T09:30:00Z",
  "lastOrderId": 102,
  "filterFingerprint": "hash-of-canonical-filters",
  "scope": "tenant-scoped",
  "issuedAt": "2026-11-20T09:30:10Z"
}
~~~

This is a **logical description**, not a raw JSON token to hand directly to clients. The server should sign/MAC the token or use an opaque ID backed by server-side metadata; encrypt if contents must remain hidden. On receiving a cursor, validate signature, expiration, version, filter fingerprint, tenant, and current permissions. Never trust a client-tampered `lastOrderId` if doing so could leak data or trigger expensive queries.

A cursor **grants no authorization**: the API must check tenant/actor rights on every request. Handle corrupt, expired, or schema-incompatible tokens with clear error responses prompting the client to restart from the beginning.

## 7. Java/JDBC: Returning a Bounded Page

The Java 17+ example below uses JDBC with the `sales_order` schema above. It assumes the API layer already authenticated the tenant, verified the cursor token, and checked page size; the repository accepts a trusted internal `OrderCursor`.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import javax.sql.DataSource;

record OrderRow(long orderId, Instant createdAt,
                String status, long totalMinor, String currency) {}

record OrderCursor(Instant createdAt, long orderId) {}

record OrderPage(List<OrderRow> items, boolean hasNext,
                 OrderCursor nextCursor) {}

public final class OrderPageRepository {
    private final DataSource dataSource;

    public OrderPageRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OrderPage fetch(UUID tenantId, int pageSize, OrderCursor cursor)
            throws SQLException {
        if (tenantId == null || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("invalid tenant or page size");
        }

        boolean nextPage = cursor != null;
        String seek = nextPage
                ? "AND (created_at, order_id) < (?, ?) "
                : "";
        // Append only fixed SQL fragments chosen by server; never client input.
        String sql = """
                SELECT order_id, created_at, status, total_minor, currency
                FROM sales_order
                WHERE tenant_id = ?
                """ + seek + """
                ORDER BY created_at DESC, order_id DESC
                LIMIT ?
                """;

        List<OrderRow> rows = new ArrayList<>(pageSize + 1);
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setQueryTimeout(10);  // Limit depends on driver
            int pos = 1;
            statement.setObject(pos++, tenantId);
            if (nextPage) {
                statement.setObject(pos++,
                        OffsetDateTime.ofInstant(
                                cursor.createdAt(), ZoneOffset.UTC));
                statement.setLong(pos++, cursor.orderId());
            }
            statement.setInt(pos, pageSize + 1);

            try (ResultSet result = statement.executeQuery()) {
                while (result.next()) {
                    rows.add(new OrderRow(
                            result.getLong("order_id"),
                            result.getTimestamp("created_at").toInstant(),
                            result.getString("status"),
                            result.getLong("total_minor"),
                            result.getString("currency")
                    ));
                }
            }
        }

        boolean hasNext = rows.size() > pageSize;
        if (hasNext) {
            rows.remove(rows.size() - 1); // Probe row, not returned.
        }
        OrderCursor nextCursor = null;
        if (hasNext && !rows.isEmpty()) {
            OrderRow last = rows.get(rows.size() - 1);
            nextCursor = new OrderCursor(last.createdAt(), last.orderId());
        }
        return new OrderPage(List.copyOf(rows), hasNext, nextCursor);
    }
}
~~~

**What the example guarantees:** the SQL includes `LIMIT pageSize + 1`; Java never loads the entire order set into a `List`; ordering has a tie-breaker; tenant is bound; the cursor clause is server-constructed; connection/statement/result set close via try-with-resources. With 100 rows per page, the temporary list holds at most 101 DTOs.

**What is omitted here:** HTTP cursor token verification/decoding, order-level authorization, HTTP/JSON responses, rate limiting, per-row byte caps, metrics, and error mapping. Results are not a multi-page snapshot. Verify `TIMESTAMPTZ` binding with your JDBC driver and time zone configuration. `setQueryTimeout(10)` is a statement-level hint dependent on driver support, not a strict wall-clock guarantee that every operation finishes in 10 seconds.

### 7.1. Projection: Do Not SELECT \*

The example selects only the five display columns. If a table holds order detail JSON or large embedded documents, `SELECT *` can cause every page to consume heavy memory and bandwidth even with `LIMIT 20`.

Use compact DTOs for lists; load heavy details only when opening a specific order. For one-to-many relations, avoid unconditional fetch joins that multiply returned rows; **paginate on parent IDs first, then load children for that exact parent set**, or use another verified query strategy.

## 8. Fetch Size and Streaming: Distinct from Page Size

These three concepts are not synonymous:

| Setting | Purpose | Does it prevent the query from returning too many rows? |
| --- | --- | --- |
| `LIMIT` / keyset page size | Caps rows in **one result page** | Yes, at the query output level (does not bound internal DB work) |
| `setFetchSize(n)` | Hints to driver how many rows to fetch per batch | **No**; the full query can still span millions of rows |
| `setMaxRows(n)` | Asks JDBC to cap rows in `ResultSet` per driver support | Does not replace SQL `LIMIT`, query plans, or authorization |

For list endpoints, prefer **bounded pages**. When you genuinely must process all rows (exports, authorized migrations, batch computations), use streaming or checkpointed multi-page iteration.

### 8.1. PostgreSQL JDBC Streaming Example

In PostgreSQL JDBC, to enable cursor/batched fetching on eligible queries, you normally must **disable auto-commit** and set a positive fetch size. This example merely illustrates sequential processing without piling rows into a `List`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderExportReader {
    private final DataSource dataSource;

    public OrderExportReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void forEachOrder(UUID tenantId, java.util.function.Consumer<String> sink)
            throws SQLException {
        String sql = """
                SELECT order_id, status
                FROM sales_order
                WHERE tenant_id = ?
                ORDER BY created_at DESC, order_id DESC
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setReadOnly(true);
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement statement = connection.prepareStatement(
                        sql, ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {
                    statement.setObject(1, tenantId);
                    statement.setFetchSize(200);
                    statement.setQueryTimeout(60);

                    try (ResultSet result = statement.executeQuery()) {
                        while (result.next()) {
                            String line = result.getLong("order_id")
                                    + "," + result.getString("status");
                            sink.accept(line); // Process row-by-row; never accumulate.
                        }
                    }
                }
                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
~~~

This example omits proper CSV escaping, destination I/O handling, auditing, and row caps; it simply demonstrates **a non-accumulating read loop**. For real CSV output, use a standard CSV encoder, escape commas/quotes/newlines, and guard against formula injection if opened in spreadsheets.

**Operational risk:** a cursor reading millions of rows still holds a connection and transaction open and can pin a snapshot for a long time, pressuring MVCC/VACUUM in PostgreSQL. `fetchSize=200` shrinks per-batch transfer/buffering, yet **does not turn a multi-hour export into a cheap query**. For large exports, consider background jobs, keyset chunking, checkpoints, time limits, storing the output in object storage, and returning job status to the client.

### 8.2. ORMs Can Materialize More Than Expected

ORM mechanisms like JPA/Hibernate can retain entities in the persistence context, make dirty-checking copies, or trigger lazy relationships during JSON serialization. `Page<Entity>`, `List<Entity>`, or streaming repositories do not guarantee bounded memory on their own.

Ways to mitigate the risk:

- Use projections/DTOs containing only needed fields.
- Enforce page sizes in the query, never `findAll()` followed by `subList()` in Java.
- In long batch jobs, flush/clear the persistence context periodically where appropriate; understand transaction behavior.
- Avoid N+1: 20 orders each loading 10 child queries still causes over 200 round trips.
- Inspect the actual SQL emitted by the ORM: collection fetch joins combined with pagination can fall back to in-memory pagination or require different query plans depending on provider version and settings.

## 9. LIMIT Does Not Always Reduce Work Inside the Database

A query with `LIMIT 20` can still be very slow if the database must process a huge set before identifying the top 20 rows:

~~~sql
SELECT customer_id, SUM(total_minor) AS gross_minor
FROM sales_order
WHERE tenant_id = :tenant_id
GROUP BY customer_id
ORDER BY gross_minor DESC
LIMIT 20;
~~~

To find **the top 20 customers by total spend**, the database typically must read and aggregate data across many customers before picking the top 20. An index `(tenant_id, created_at DESC, order_id DESC)` built for chronological lists does not optimize this query.

Another example:

~~~sql
SELECT order_id, created_at
FROM sales_order
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

If very few orders have `status = 'PAID'` across a huge table, an index ordered solely by tenant and time may have to scan many rows before finding 50 matches. You might **consider** an index:

~~~sql
CREATE INDEX idx_order_tenant_status_created_id
ON sales_order (tenant_id, status, created_at DESC, order_id DESC);
~~~

This is a workload-driven decision, not a mandate to create every illustrative index in the same database. Indexes add storage and write costs; inspect `EXPLAIN (ANALYZE, BUFFERS)` in a test environment with representative data, examining scans, rows removed, sorts, buffers, and timings. `EXPLAIN ANALYZE` **executes the query**, so exercise caution with mutating statements and production load.

### 9.1. LIMIT After a JOIN Can Slice the Wrong Unit

Suppose an order has 10 lines. Joining `sales_order` with `order_line` and applying `LIMIT 20` means 20 **joined rows**, not necessarily **20 orders**. Even the last order's lines can be truncated mid-order.

A safer approach when returning 20 parents with children:

1. First query 20 `order_id`s with filters and deterministic order.
2. Query children via `WHERE order_id IN (...)` or join against that bounded parent set.
3. Assemble children by parent ID, preserving order and capping child counts if needed.
4. Bound total rows and bytes across both parent and child sets to avoid a single parent with unbounded children.

If the two queries require a consistent snapshot, choose appropriate transaction isolation or a combined query shape; two separate statements under `READ COMMITTED` can observe different points in time.

## 10. COUNT(\*), totalPages, and the "Last Page" Problem

Many endpoints return:

~~~json
{
  "items": [],
  "page": 42,
  "size": 20,
  "totalElements": 12345678,
  "totalPages": 617284
}
~~~

To return an accurate `totalElements`, the server normally runs `COUNT(*)` across the entire qualifying set, which can be costlier than fetching a single page. When data changes concurrently, the count can also diverge from the list in the same response unless both queries share a snapshot.

**Options:**

- **Omit total count:** for infinite scroll, return only `items`, `hasNext`, and `nextCursor`.
- **Compute count on demand:** e.g., when clicking "Show total results" or in separate reports, with appropriate timeouts and caching.
- **Use an estimate:** clearly label it as an estimate rather than displaying it as exact.
- **Maintain summary/counter tables:** requires careful update, repair, and reconciliation design.

Avoid running a fresh `COUNT(*)` on **every page** merely because a library defaults to returning `Page`. For use cases that only need to know whether more items exist, `Slice` or `size+1` is usually cheaper.

## 11. Cross-Page Consistency and Mutating Data

Each paginated request typically runs in its own transaction. While data is inserted, updated, and deleted, **there is no automatic guarantee that all pages describe a single snapshot** without extra mechanisms.

| Requirement | Typically suitable approach | Trade-off |
|---|---|---|
| List UI tolerating live updates | Keyset + immutable ordering | May miss changes outside the cursor; not a fixed snapshot |
| Report needing an exact point-in-time set | Transaction snapshot / `as_of` strategy, or immutable export source | Holding snapshots long is costly; requires session and time management |
| Exporting millions of records | Background job + chunk/keyset + checkpoints or consistent snapshot | More complex pipeline; must persist progress state |
| Official financial reporting | Cutoff boundary, business definitions, and reconciliation | Accepts latency or storage cost for cutoff datasets |

You can pass an **upper bound** from the first page to later pages, e.g., `created_at <= :as_of`, to stop newer records from entering at the head. Even so, that condition is **insufficient** for a fixed snapshot if backdated inserts, updates, or deletes occur. To guarantee the entire result set stays invariant, use an appropriate snapshot or versioned data mechanism and account for its retention cost.

Client clocks are not reliable cutoff markers. If freshness SLAs apply, define the authoritative time source, time zone, and allowable skew.

## 12. Timeouts, Query Cancellation, and Resource Protection

Result limits must pair with **time** and **concurrency** limits:

- **API timeouts:** stop requests exceeding SLOs; propagate cancellation safely when clients disconnect.
- **Statement timeouts in JDBC/DBMS:** abort runaway queries; cancellation behavior depends on driver/database and is not an exact stopwatch.
- **Connection-pool timeouts and pool size:** prevent thousands of requests from piling onto connections; monitor pool wait times.
- **Rate limits and concurrency caps:** stop a single user from launching hundreds of heavy report queries concurrently.
- **Filter-width limits:** reject overly wide date ranges or unsupported sorts on synchronous APIs.
- **Row and byte caps:** restrict large fields, related entity counts, generated JSON, and response sizes.
- **Asynchronous exports:** run jobs in dedicated worker pools, enforce quotas, expose job status, and expire result files.

Never retry timed-out queries endlessly. If timeouts stem from bad plans or saturated resources, immediate client retries trigger *retry storms*. Use bounded backoff, classify transient errors, tune queries and indexes, and apply admission control.

### 12.1. Query APIs Must Defend Against Abuse

Users can send `size=999999999`, `offset=-1`, sort by unindexed columns, or tamper with cursors. The API should:

1. Enforce an **allowlist** for sort fields and directions; column names/`ORDER BY` cannot be bound as data values, so never concatenate raw client input into SQL.
2. Bind all filter values via prepared statements to prevent SQL injection.
3. Cap `pageSize`, offset depth, query duration, and total bytes.
4. Enforce tenant/owner access and field-level read permissions for sensitive columns.
5. Validate cursor tokens (scope, filter fingerprint, TTL, integrity).
6. Record metrics and audit logs appropriately without logging PII or sensitive cursors.

Result limits are both a performance requirement and a **defense against resource exhaustion**. Yet they never replace authorization: returning 20 rows belonging to another tenant remains a critical violation.

## 13. Connection Errors, Retries, and Pagination State

A read-only page query can be retried on transient connection drops, with important distinctions:

| Situation | Risk | Handling |
|---|---|---|
| Timeout before any results arrive | Unknown how long the DB executed | Cap retries, apply backoff, inspect plans and load |
| Response severed mid-JSON | Client holds incomplete data | Treat page as invalid; re-fetch using old cursor or restart |
| Data changed between retries | Retried page differs from first attempt | Accept per UI contract or use snapshot/`as_of` |
| Expired cursor or mismatched filter | Continues in wrong scope | Return clear error, ask client to restart pagination |
| Export processed chunks before failing | Risk of duplicate or missing chunks | Checkpoint by last key and version/snapshot; make writes idempotent |

Once an **HTTP response has started streaming partially**, the server cannot retroactively "switch to an error status code" after headers were sent. Synchronous endpoints should therefore keep pages small enough to construct bounded responses before sending, while large exports should use streaming protocols with dedicated error handling or asynchronous jobs that publish completed files only after finishing.

If only **committed** data within a transaction must be visible, use an appropriate isolation level and read source. Reading from a lagging replica can hide newly written records even with the right page size. Read-your-writes after writing must be addressed explicitly.

## 14. Practical Query Optimization and Monitoring

Key metrics to track:

| Metric | Signal |
|---|---|
| `rows_returned`, `bytes_returned` | Actual volume sent to clients |
| `rows_scanned` / `rows_removed_by_filter` | How much extra data the query reads vs. returns |
| `sort_spill`, temp bytes, I/O wait | Sorts/JOINs spilling past memory onto disk |
| p50/p95/p99 query and API latency | Typical latency and tail degradation under load |
| JDBC pool wait, active connections | Requests waiting on connections or pinning them too long |
| JVM heap, GC pauses, allocation rate | Whether too many objects/JSON payloads are materialized |
| Page size/offset/cursor depth | Which queries trigger deep scans |
| Timeout, cancellation, retry rates | Signs of overload or poor query plans |
| Export duration, backlog, bytes per job | How large jobs impact the transactional store |

Testing must match **production data distributions**: many old orders, a few huge tenants, skewed status counts, tied timestamps, and peak traffic queries. Benchmarking on 10,000 rows with a warm cache proves nothing about performance at hundreds of millions of rows.

### 14.1. When Does LIMIT Make an API Dramatically Faster?

For example, `WHERE tenant_id = ? ORDER BY created_at DESC, order_id DESC LIMIT 20` can often stop early when backed by a matching index and selective predicates. Conversely, `ORDER BY SUM(...) DESC LIMIT 20` must aggregate first and rarely gets rescued by `LIMIT` alone.

Always inspect **the execution plan**: index scan vs. full scan, whether sorts are avoided, actual rows read, rows filtered out, temporary memory, and total time. If results are huge, switch requirements to summary reports or export workflows instead of just raising timeouts.

## 15. Case Study: Overloaded Order History API

A Java service on PostgreSQL shows these symptoms (hypothetical numbers):

- The `sales_order` table holds **85 million** rows; one large tenant has **4 million** orders.
- `GET /orders` runs `SELECT *`, returning all tenant orders in a `List<Entity>`.
- When that customer opens the page, p99 jumps from 300 ms to 8 seconds; Java heap spikes and the connection pool exhausts.
- The team adds `LIMIT 100`, yet queries sorting by total amount remain very slow.
- Product requires the UI to load 30 orders at a time; finance needs full exports spanning up to 24 months.
- New orders continue arriving while users scroll the list.

**Redesign tasks:**

1. Identify at least five causes of latency/heap growth across SQL, JDBC, ORM, and JSON responses.
2. Write the first-page and next-page queries ordered by `created_at DESC, order_id DESC` with `LIMIT 31`.
3. Propose an API returning `items`, `hasNext`, and `nextCursor`; specify what cursor claims must be verified.
4. Explain why `OFFSET 3000000` is costly and can duplicate/drop rows under writes.
5. Explain why `SUM(total_minor) GROUP BY customer_id ORDER BY SUM(...) DESC LIMIT 100` remains slow.
6. Split the 24-month export into a job with quotas, checkpoints, permission checks, and result files; note snapshot consistency trade-offs.
7. Propose at least eight metrics and six test cases.

**Reference solution outline:** use compact DTOs, an index aligned with tenant and sort order, keyset pagination with a unique tie-breaker, and `pageSize+1` fetching. The UI fetches bounded pages without calling `COUNT(*)` on every page. Heavy aggregation queries can move to summary tables or an analytics warehouse if workload requires; never rely on `LIMIT` to speed up arbitrary `GROUP BY`s. Exports should run via dedicated jobs with resource caps, streaming/chunked file writes, and atomic publication on completion. Test cross-page inserts/deletes, tied timestamps, tampered cursors, cross-tenant access, timeouts, wide rows, export retries, and output reconciliation.

## 16. Implementation Checklist

- [ ] Every list API enforces **default and max page sizes** validated on the server.
- [ ] Appropriate tenant/permission scopes, filters, and time/byte limits are applied.
- [ ] Paginated queries always have deterministic `ORDER BY` with a unique tie-breaker.
- [ ] Choice between `OFFSET` and keyset reflects depth, access pattern, and data volatility.
- [ ] Cursors are validated for scope, sort/filter match, expiration, and integrity.
- [ ] `LIMIT size+1` is used when checking for a next page without forcing `COUNT(*)`.
- [ ] Only required columns are selected; avoid BLOBs and unexpected row-multiplying JOINs.
- [ ] Indexes and execution plans are verified instead of assuming `LIMIT` makes DB work cheap.
- [ ] Java/JDBC avoids accumulating whole result sets; understands `LIMIT`, fetch size, and streaming.
- [ ] Large exports use dedicated pipelines with quotas, checkpoints, recovery, and consistent sources as needed.
- [ ] Timeouts, rate limits, concurrency caps, and sound retry policies exist.
- [ ] Tests cover concurrent mutations/snapshots, tied tie-breakers, connection failures, and multi-tenant isolation.
- [ ] Metrics track rows/bytes/heap/GC/p95/p99/connection pools with scaling plans ready.

**Takeaway:** Limiting results is a **resource contract** for read operations. `LIMIT` determines how many rows one query returns, while true performance and memory usage depend on data scope, indexes, JOINs/sorts/groups, row width, JDBC/ORM buffering, and concurrent requests. For resilient Java applications, combine **deterministic ordering, proper pagination, lean projections, multi-layered limits, and dedicated export pipelines**, verified through measurements and concurrency testing.
