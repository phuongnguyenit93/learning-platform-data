# Reducing Data Transfer Through Column Projection and Result Limiting

## Learning Objectives

After this lesson, learners can:

1. Explain why **selecting the right columns** and **limiting the right number of rows** reduce data transfer across database, Java application, and client.
2. Distinguish `SELECT *`, projections, DTOs, aggregate queries, and loading full entities through an ORM.
3. Design queries with `WHERE`, `ORDER BY`, `LIMIT`, `OFFSET`, or **keyset pagination** tailored to business requirements.
4. Distinguish database-side `LIMIT` from `Statement.setMaxRows()`, `setFetchSize()`, streaming, and limiting after data has entered the Java heap.
5. Write JDBC/JPA repositories returning only needed fields while controlling page sizes, `Connection` lifecycles, and security boundaries.
6. Measure row counts, bytes, query counts, latency, and execution plans to prove an optimization helps without altering business outcomes.

This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module teaches persistence principles in Java: data modeling, schemas, queries and indexes, transactions and isolation, concurrency control, connection failures, security, backups, and performance optimization. In this context, shrinking payloads saves more than bandwidth: it reduces connection hold times, object allocation costs, memory pressure, and the risk of exposing sensitive fields unnecessarily.

## 1. An API Needs Only 20 Rows—Why Load the Whole Table?

Suppose an API displays the **20 newest orders** for a tenant. The UI needs only:

- Order ID.
- Created timestamp.
- Total amount.
- Status.

Yet the `Order` entity in the DB also holds internal notes, addresses, shipping details, JSON payloads, audit metadata, and multiple associations. A common anti-pattern looks like this:

~~~java
// Illustrative code showing an inefficient approach.
List<OrderEntity> all = orderRepository.findAll();

return all.stream()
        .filter(o -> o.getTenantId().equals(tenantId))
        .sorted(Comparator.comparing(OrderEntity::getCreatedAt)
                .reversed())
        .limit(20)
        .map(this::toSummary)
        .toList();
~~~

Where `findAll()` actually loads all rows, several problems emerge:

- Every order—including other tenants' orders—is read from the DB before Java filters.
- Columns unused by the screen are still read and transferred over the wire.
- The application allocates entities and child objects only to discard most of them.
- Filtering and paginating in Java causes DB-returned rows to grow with table size.
- Mapping entities to DTOs may trigger extra SQL via lazy associations (*N+1*).
- Serializing directly risks returning excess data or leaking sensitive fields.

**Core optimization principle:** Push filtering, column selection, sorting, and result limiting down to the appropriate processor—typically the database—and construct DTOs only for the data genuinely needed.

## 2. Data Path and Cost Breakdown

A query travels through multiple layers:

~~~text
PostgreSQL
  ├── Locate and process matching rows
  ├── Read pages/indexes, filter, join, sort
  └── Encode the SELECTed columns
            |
            | TCP/TLS + database wire protocol
            v
       JDBC driver
            |
            | convert data into Java values/objects
            v
       Repository / Service
            |
            | instantiate DTOs, map, and serialize
            v
       HTTP response / JSON
            |
            v
       Web/mobile client
~~~

Trimming columns and rows helps both DB → Java and Java → HTTP paths, yet their costs are not identical. A repository reading tiny rows can still be slow if the service issues extra follow-up queries; conversely, a SQL query returning few bytes may still be slow if DB CPU or I/O scans/sorts millions of records.

| Cost type | Mechanism | How to measure |
| --- | --- | --- |
| DB → Java bytes | Row count × actual selected column data, plus protocol overhead | Network bytes, row count, value sizes; measure at driver/host if available |
| DB time | Scans, joins, sorts, aggregates, index lookups, lock or I/O waits | `EXPLAIN (ANALYZE, BUFFERS)`, DB metrics |
| Java heap and GC | Entity objects, strings, byte arrays, collections, object graphs | Allocation profiling, heap/GC metrics |
| Request latency | Pool waits, querying, data transfer, serialization, network | End-to-end p50/p95/p99 tracing |
| HTTP bytes | DTO JSON, pagination metadata, response compression | Response body size and wire bytes |
| Security | Unneeded fields still read or serialized | DTO/authorization reviews, payload tests |

### 2.1. An Illustrative Calculation

Suppose a table holds 10,000 orders. If a read path accidentally pulls an average of **2 KiB/row**, row payload entering the application sits around **20 MiB** before protocol framing and Java object overhead.

If the screen needs only 20 rows, each DTO holding about **100 bytes of field data**, the field payload for one page is roughly **2,000 bytes**. This is an **order-of-magnitude estimate**, not a benchmark: string lengths, encoding, data types, nulls, protocol framing, row alignment, compression, and serializers can shift real totals considerably.

Saving bytes generally eases CPU/GC/network pressure; however, **it does not guarantee DB latency drops proportionally**. The DB may still scan or sort huge row sets without a matching index.

## 3. Select Only Needed Columns: Projection Instead of `SELECT *`

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE orders (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id         BIGINT NOT NULL,
    customer_id       BIGINT NOT NULL,
    status            VARCHAR(24) NOT NULL,
    total_amount      NUMERIC(14, 2) NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    shipping_address  TEXT,
    internal_note     TEXT,
    provider_payload  JSONB
);
~~~

Over-fetching approach:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Better for a list page:

~~~sql
SELECT id, created_at, total_amount, status
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

In the second query, the DB avoids transmitting `shipping_address`, `internal_note`, `provider_payload`, and unrelated columns. For large values stored out-of-line (such as PostgreSQL's TOAST mechanism), projection can avoid part of the work reading/decompressing wide values; actual savings still depend on the plan and DB execution.

### 3.1. Benefits of Projection

- **Fewer bytes:** skips sending large text, JSON, or rarely used fields.
- **Fewer objects:** Java skips instantiating full entities when only summaries are required.
- **Clearer API contracts:** DTOs explicitly state what the screen receives.
- **Lower sensitive-data risk:** un-selected columns cannot accidentally be serialized by that read path.
- **Can enable index-only scans:** if selected columns reside inside an index and DB visibility conditions allow.

Selecting fewer columns **does not replace authorization checks**. If a tenant must not view another tenant's orders, the query must still filter by tenant and the service layer must authenticate and authorize access.

### 3.2. What Projection Does Not Automatically Fix

A query selecting just four columns can still be slow if:

- `WHERE` lacks selectivity and lacks an index.
- `ORDER BY` must sort huge numbers of rows.
- A `JOIN` multiplies rows unexpectedly.
- Each DTO triggers an extra follow-up query.
- The screen genuinely needs data from multiple sources fetched via N+1 loops.
- Clients request all pages in one unbounded request.

**Trimming columns is one lever, not a substitute for execution-plan analysis.**

## 4. Limit Rows at the Database, Not After Materialization

These two snippets carry vastly different costs.

**Paginating after loading everything:**

~~~java
// Anti-pattern for large datasets.
List<OrderEntity> allOrders = repository.findAll();
List<OrderEntity> page = allOrders.stream()
        .skip(1000)
        .limit(20)
        .toList();
~~~

**Paginating inside the DB:**

~~~sql
SELECT id, created_at, total_amount, status
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 1000;
~~~

In the second example, the DB returns at most 20 rows. Understand precisely: `LIMIT 20` **caps returned rows**, not the rows the DB must inspect. With `OFFSET 1000`, the DB may have to locate and discard 1,000 preceding rows. Without a matching index, the DB can still read/sort a large set.

### 4.1. Never Use `LIMIT` Without Ordering

~~~sql
-- Do not use for pagination expecting stable semantics.
SELECT id, total_amount
FROM orders
WHERE tenant_id = ?
LIMIT 20;
~~~

Without `ORDER BY`, the DB makes no promise which 20 rows are picked, even if previous runs "seemed ordered by ID." Physical layout, index scans, or query plans can change.

When defining "newest" by `created_at`, include a deterministic **tie-breaker** for identical timestamps:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Since `id` is unique here, `(created_at, id)` defines a deterministic order over a static dataset. It **does not freeze a snapshot across requests** under concurrent inserts, updates, or deletes.

### 4.2. Always Cap Page Size on the Server

Never blindly trust `limit` from URLs:

~~~text
GET /orders?limit=1000000000
~~~

Even with `LIMIT ?`, an enormous limit yields an enormous response. Enforce a maximum page size per API type with explicit validation.

Example:

~~~java
int pageSize = Math.max(1, Math.min(requestedPageSize, 100));
~~~

This illustrates **clamping** into 1..100. Real APIs may return HTTP 400 for out-of-range values rather than silently adjusting them; either way, enforce a clear contract so callers cannot request unbounded payloads.

## 5. OFFSET Pagination: Simple Yet Costly on Large Data

For numbered page jumps, e.g., page 51 of size 20:

~~~sql
SELECT id, created_at, total_amount, status
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 1000;
~~~

**Pros:** easy to understand, supports jumping to arbitrary page numbers, works well on small datasets or mostly static reports.

**Limitations:**

1. Higher `OFFSET` forces the DB to walk past more rows before returning the page.
2. Concurrent inserts at the top of the list between calls can cause **duplicates or skipped records** across OFFSET pages.
3. Complex filters/sorts consume extra CPU and sort memory.
4. When APIs also return `totalElements`, an extra `COUNT(*)` can be expensive on large tables.

Two-request example:

~~~text
T0: List ordered by ID descending: 10,9,8,7,6,5
    Page 1 (LIMIT 3 OFFSET 0): 10,9,8

T1: ID 11 is inserted at the top.
    New list: 11,10,9,8,7,6,5
    Page 2 (LIMIT 3 OFFSET 3): 8,7,6

Result: ID 8 appears twice.
~~~

OFFSET is not wrong; it simply has trade-offs that must be acknowledged. When users browse "newest" feeds and step forward sequentially, **keyset pagination** is usually a better fit.

## 6. Keyset Pagination: Anchoring Pages by the Last Key

Keyset (cursor-based) pagination records the position of the last returned row and asks for rows **coming after** it in the same sort order.

First page:

~~~sql
SELECT id, created_at, total_amount, status
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

Suppose the last row of page 1 has `created_at = 2026-11-22T10:00:00Z` and `id = 501`. Next page:

~~~sql
SELECT id, created_at, total_amount, status
FROM orders
WHERE tenant_id = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

In PostgreSQL, tuple comparison `(created_at, id) < (?, ?)` selects rows strictly after the cursor when **both keys are descending**, assuming non-NULL keys that are not mutated after issuing the cursor. The cursor must store the **exact `created_at` and `id` of the last row** returned on the previous page.

### 6.1. Why Is Keyset Usually Faster Than Deep OFFSET?

With an index whose prefix covers `tenant_id` and order `created_at DESC, id DESC`, the DB can seek directly past the cursor instead of skipping thousands or millions of rows on deep pages. Actual gains still depend on selectivity, query plan, indexes, page size, and heap fetches.

Keyset fits "next / load more" UIs. It does not directly support jumping straight to "page 500" without intermediate cursors.

### 6.2. What Keyset Does Not Automatically Guarantee

- **No multi-request snapshot.** Deletions, mutated sort keys, or concurrent changes still require defined client behavior.
- If `created_at` can change, rows can jump positions. For order lists, `created_at` is normally immutable.
- Nullable sort keys require specialized tuple comparisons and `NULLS FIRST/LAST` handling.
- Dynamic filters require tying cursors to **the exact filter and sort order** so cursors are not reused across mismatched queries.
- Cursors must never bypass tenant authorization. The server validates tenant identity and applies filters on every page.
- When exposing cursors to clients, check whether raw values reveal sensitive data; consider encoding or signing opaque cursor tokens per API contract.

### 6.3. `LIMIT pageSize + 1` to Detect a Next Page

A common technique:

1. Accept server-bounded `pageSize`.
2. Query up to `pageSize + 1` rows.
3. If **more than `pageSize`** rows return, at least one row exists beyond this page in that query's snapshot.
4. Return only the first `pageSize` rows and build the cursor from the **last returned row**, never from the extra lookahead row.
5. Avoid running an extra `COUNT(*)` just to answer "is there a next page?"

Note: underlying data can change before the next request; `hasNext` reflects the state at query time, not a guarantee that the next page will remain non-empty.

## 7. Java 17 + JDBC: Fetching Only Three Columns and One Page

An illustrative complete repository returning DTOs rather than entity graphs. For clarity, the response contains `id`, `createdAt`, and `totalAmount`; if the API needs `status`, add that exact column and field rather than reverting to `SELECT *`.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderPageRepository {
    public record OrderSummary(
            long id, Instant createdAt, BigDecimal totalAmount) {}

    public record Cursor(Instant createdAt, long id) {}

    public record Page(
            List<OrderSummary> items, Cursor nextCursor) {}

    private final DataSource dataSource;

    public OrderPageRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Page listRecent(long tenantId, Cursor cursor, int requestedSize)
            throws SQLException {

        // Page capped at 100 rows; fetch +1 row to detect next page.
        int size = Math.max(1, Math.min(requestedSize, 100));

        String firstPageSql = """
            SELECT id, created_at, total_amount
            FROM orders
            WHERE tenant_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        String nextPageSql = """
            SELECT id, created_at, total_amount
            FROM orders
            WHERE tenant_id = ?
              AND (created_at, id) < (?, ?)
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        String sql = cursor == null ? firstPageSql : nextPageSql;
        List<OrderSummary> fetched = new ArrayList<>(size + 1);

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, tenantId);

            if (cursor == null) {
                statement.setInt(2, size + 1);
            } else {
                statement.setTimestamp(
                        2, Timestamp.from(cursor.createdAt()));
                statement.setLong(3, cursor.id());
                statement.setInt(4, size + 1);
            }

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    fetched.add(new OrderSummary(
                            rs.getLong("id"),
                            rs.getTimestamp("created_at").toInstant(),
                            rs.getBigDecimal("total_amount")));
                }
            }
        }

        boolean hasNext = fetched.size() > size;
        List<OrderSummary> items = List.copyOf(
                fetched.subList(0, Math.min(fetched.size(), size)));

        if (!hasNext) {
            return new Page(items, null);
        }

        OrderSummary last = items.get(items.size() - 1);
        return new Page(
                items, new Cursor(last.createdAt(), last.id()));
    }
}
~~~

Example assumptions:

- PostgreSQL has the `orders` table defined above, with `created_at` `NOT NULL` and immutable during paging.
- `DataSource` is application-configured; each invocation properly borrows and returns a `Connection`.
- There is no need to keep the `ResultSet` or `Connection` open after returning `Page`.
- `tenantId` must come from an authenticated, authorized context; never accept an unchecked client-supplied tenant ID.
- The query enforces **deterministic ordering and a hard limit**, preventing a single request from loading millions of rows.
- `Cursor` is shown as a record; production APIs may use signed tokens validating format version and active filters.
- `TIMESTAMPTZ` and driver timestamp mapping must be tested for timezone/precision fidelity with the active provider.

If business logic demands a consistent snapshot across multiple requests, build an explicit snapshot or materialized export; this simple repository serves point-in-time ordered pages per SELECT.

### 7.1. Why Not Return `ResultSet` to the Controller?

`ResultSet` is tied to `PreparedStatement` and `Connection`. Returning it to the HTTP layer allows controllers or serializers to hold connections open while slow clients read, exhausting the connection pool or accessing closed resources.

Mapping needed rows into compact DTOs **inside the repository** and closing `ResultSet` and `Connection` before returning is straightforward to manage. Streaming huge row sets can suit batch exports, yet demands dedicated lifecycle contracts for cancellation, backpressure, transactions, and resources.

## 8. JDBC `fetchSize`, `setMaxRows`, and SQL `LIMIT` Are Not the Same

This is a frequent point of confusion.

| Tool | Scope of effect | What not to infer |
| --- | --- | --- |
| SQL `LIMIT` | Caps query output rows per DBMS semantics | Does not guarantee DB scans only that many rows |
| `OFFSET` | Skips rows in ordered results | Does not eliminate cost of scanning skipped rows |
| `Statement.setMaxRows(n)` | Asks JDBC to cap rows delivered by `ResultSet`, per driver contract | Does not replace query tuning or force engine scan reduction |
| `Statement.setFetchSize(n)` | Hints how many rows the driver should fetch per batch | Does not limit total rows of the query |
| ORM `setMaxResults(n)` | Caps results per ORM API, normally translated to SQL | Does not prove generated SQL or collection-fetch paging is efficient |
| `stream().limit(n)` after `findAll()` | Truncates Java objects after loading source | Does not shrink rows loaded from the DB |

With PostgreSQL JDBC, server-side cursor batch fetching typically requires conditions such as **non-autocommit mode on the connection** and a positive fetch size, alongside driver constraints. Check documentation and verify against your actual driver version. `setFetchSize(100)` **does not turn a million-row SELECT into a 100-row SELECT**.

Example using fetch size for row-by-row processing:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try (PreparedStatement statement =
                 connection.prepareStatement(
                         "SELECT id, total_amount FROM orders " +
                         "WHERE tenant_id = ? ORDER BY id")) {
        statement.setLong(1, tenantId);
        statement.setFetchSize(200);

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                // Process each row without accumulating everything in heap.
                consumeRow(rs.getLong(1), rs.getBigDecimal(2));
            }
        }
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

`consumeRow(...)` is an undefined application helper here; the snippet illustrates resource/transaction structure, not a standalone compilable class. Long read transactions hold snapshots, affect vacuum/connection pools, and consume processing time, so chunk or use dedicated export pipelines for massive datasets.

**Takeaway:** Use `LIMIT` when business needs only a small page. Use batch fetching/streaming when **business genuinely must traverse many rows**, while actively bounding resource usage.

## 9. Projection in JPA, Hibernate, and Spring Data JPA

With an ORM, you can work with DTOs without loading full entities.

Suppose `OrderEntity` is a JPA entity mapping `id`, `tenantId`, `createdAt`, and `totalAmount`.

Define the record:

~~~java
package com.example.dto;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderSummary(
        Long id, Instant createdAt, BigDecimal totalAmount) {}
~~~

JPQL constructor projection query:

~~~java
var query = entityManager.createQuery(
        """
        SELECT new com.example.dto.OrderSummary(
            o.id, o.createdAt, o.totalAmount)
        FROM OrderEntity o
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderSummary.class);

var summaries = query
        .setParameter("tenantId", tenantId)
        .setMaxResults(20)
        .getResultList();
~~~

This is a **DTO projection**: it avoids `SELECT o` materializing every entity column and avoids retaining a managed entity graph just to return an API response. Verify constructor signatures, `Instant` mapping, generated SQL, and returned bytes with your active provider.

### 9.1. When Spring Data JPA Returns `Page` or `Slice`

Spring Data JPA supports pagination via `Pageable` and result types `Page<T>` or `Slice<T>`, depending on repository method and setup.

- `Page<T>` is designed to provide total item/page counts. It **may fire an additional count query**, depending on the query and framework.
- `Slice<T>` fits when the UI only needs to know if a next page exists without total counts.
- Query derivation and interface/class projections reduce boilerplate, yet always verify **actual generated SQL**, column counts, and fetch behavior.
- Collection `JOIN FETCH` combined with pagination can cause row multiplication or trigger in-memory paging depending on provider; never blindly assume `setMaxResults(20)` limits DB reads accurately.

If the UI only shows a "Load more" button, running an expensive `COUNT(*)` just to render total page counts may be unnecessary.

### 9.2. Never Use Partial DTOs to Overwrite Entities

Projections serve the **read path**. Never populate a detached entity from a partial DTO containing only `id` and `status` and invoke `merge()` without accounting for missing fields; merging may cause unintended overwrites depending on mapping.

Write paths need dedicated designs with optimistic versioning, conditional updates, transactions, and DB invariants. Trimming `SELECT` columns never removes data requirements for write-side business decisions.

## 10. Joins and N+1: Fewer Columns Can Still Yield Too Many Rows or Queries

Suppose the system also stores line items in this table:

~~~sql
CREATE TABLE order_items (
    id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

An index on `order_items(order_id)` is a candidate to measure when frequently fetching or counting items per order; PostgreSQL does not automatically index referencing foreign-key columns.

Consider an order list page needing **item counts** per order. An inefficient pattern:

~~~text
SELECT 20 orders
for each order:
    SELECT COUNT(*) FROM order_items WHERE order_id = ?
=> 1 + 20 SQL calls if each order fires a separate query
~~~

An aggregate query can eliminate round trips:

~~~sql
SELECT o.id,
       o.created_at,
       o.total_amount,
       COUNT(i.id) AS item_count
FROM (
    SELECT id, created_at, total_amount
    FROM orders
    WHERE tenant_id = ?
    ORDER BY created_at DESC, id DESC
    LIMIT ?
) AS o
LEFT JOIN order_items AS i ON i.order_id = o.id
GROUP BY o.id, o.created_at, o.total_amount
ORDER BY o.created_at DESC, o.id DESC;
~~~

This query limits **parent orders before joining**, returns only four fields per order, and never loads items into Java. `COUNT(i.id)` yields `0` for itemless orders thanks to `LEFT JOIN`.

Even one SQL statement might still read vast `order_items` rows if orders contain huge item lists. Compare options using plans and workloads: batched `IN (...)`, maintained aggregates, or read models may fit better depending on case.

### 10.1. Join Fan-Out and `SELECT DISTINCT`

A query like:

~~~sql
SELECT o.id, o.created_at, i.id, i.quantity
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC
LIMIT 20;
~~~

returns **20 JOIN rows**, not necessarily 20 orders. An order with 10 items consumes 10 rows; the UI might receive only a handful of distinct orders. Blindly slapping on `DISTINCT` rarely solves the underlying pagination issue and adds sort/hash overhead.

When 20 full orders with all items are needed, paginate **order IDs first**, then fetch items for those IDs, or use another verified loading strategy. Define semantics under concurrent updates between the two queries, particularly under `READ COMMITTED`.

## 11. Indexes Supporting Filtering, Sorting, and Projection

To support newest-orders queries per tenant:

~~~sql
CREATE INDEX idx_orders_tenant_recent
ON orders (tenant_id, created_at DESC, id DESC);
~~~

This index targets `tenant_id = ?` filtering and `created_at DESC, id DESC` ordering. PostgreSQL can use an index scan to retrieve rows already in order without sorting the whole dataset; **the planner still retains freedom to pick another plan** based on statistics, table size, and cost estimates.

If queries frequently read only `total_amount` alongside the indexed keys, consider a covering index:

~~~sql
CREATE INDEX idx_orders_tenant_recent_cover
ON orders (tenant_id, created_at DESC, id DESC)
INCLUDE (total_amount);
~~~

**These two `CREATE INDEX` statements are alternatives to compare**, not necessarily both created together in production. Wider indexes increase disk usage, WAL traffic, and INSERT/UPDATE overhead.

PostgreSQL can execute an **index-only scan** when all needed columns live in the index and visibility-map/MVCC conditions allow. Adding `INCLUDE` **does not guarantee** avoiding all heap reads. If `status` is also selected without being in the index, heap reads remain necessary; inspect the real plan.

### 11.1. Inspecting Queries with EXPLAIN

In a suitable test environment:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Check:

- `actual rows` per node and total output rows.
- Whether `Index Scan`, `Index Only Scan`, `Seq Scan`, or `Sort` appears.
- `Buffers: shared hit/read`, execution time, and accuracy of row estimates.
- For index-only scans, whether `Heap Fetches` is large.
- Differences with and without `provider_payload`/wide columns in SELECT.
- Behavior differences between small tenants and massive tenants.

`EXPLAIN ANALYZE` **actually runs the statement**; for `SELECT` here it is read-only yet still consumes resources. With write statements, be even more careful since execution alters data. Never conclude "an index scan is always better than a seq scan": on tiny tables or low-selectivity queries, sequential scans can be faster.

### 11.2. Counting Rows Differs from Counting Bytes

`EXPLAIN` reveals extensive database execution details, yet does not directly report exact "TCP bytes transmitted to the application" in every scenario. Evaluating end-to-end payload requires combining:

1. Returned row count and selected columns.
2. Application/driver or network measurements in test environments.
3. Decoding and DTO allocation time.
4. HTTP response bytes and JSON serialization time.
5. Total latency under concurrent load.

PostgreSQL plans estimate `width`; **estimated width is not measured on-the-wire bytes**. Actual wire sizes depend on data types, wire protocol, and encoding.

## 12. Shrinking Payloads While Preserving Consistency

Projections and pagination must preserve business semantics.

### 12.1. Paginating Under Concurrent Writes

A "newest orders" list rarely needs an immutable snapshot spanning minutes of user browsing. Keyset pagination avoids duplicates from head inserts, yet if status, timestamps, or sort keys mutate, rows can still shift or be skipped.

If accounting reports require a point-in-time snapshot, use an appropriate DB transaction/snapshot or materialized export rather than assuming separate HTTP page calls see identical state. Even within one PostgreSQL `READ COMMITTED` transaction, two separate `SELECT`s can observe different snapshots if other transactions commit in between.

### 12.2. Projections Must Include Enough Data for Decisions

In the UI, ID and status may suffice. During **order placement**, however, decrementing stock requires DB-enforced conditions:

~~~sql
UPDATE products
SET stock = stock - ?
WHERE tenant_id = ?
  AND id = ?
  AND stock >= ?;
~~~

Never rely on a cached or previously read stock DTO to compute balances in Java while dropping concurrency controls. Trimming columns in read queries is never an excuse to omit versions, constraints, or conditions in write transactions.

### 12.3. Multi-Tenancy and Sensitive Data

The server must:

- Verify tenant identity from authentication credentials and permissions.
- Enforce `tenant_id` in DB queries whenever tables are shared.
- Never allow requests to pick arbitrary sensitive fields just because an endpoint supports dynamic projections.
- Use an **allowlist** for permitted fields/sort keys; bind parameters do not replace SQL identifier validation when constructing dynamic `ORDER BY` clauses.
- Avoid logging large payloads containing PII/secrets; restrict telemetry to safe metadata.
- Audit API serializers so DTOs never leak internal fields unintentionally.

For example, `ORDER BY ?` in a `PreparedStatement` **cannot bind a SQL column name** as an identifier: `?` binds literal values, not column names. For dynamic sorting, map validated choices (such as `createdAt`, `totalAmount`) to server-defined SQL expressions.

## 13. API Responses Also Need Bounds

Even if a repository reads just 20 rows, a response can still bloat if services attach nested associations, event histories, or huge metadata.

Example response design:

~~~json
{
  "items": [
    {
      "id": 501,
      "createdAt": "2026-11-22T10:00:00Z",
      "totalAmount": "250000.00"
    }
  ],
  "nextCursor": "opaque-signed-page-token"
}
~~~

The contract should clarify:

- Maximum element count in `items`.
- Exact fields returned and their JSON types/formats.
- That `nextCursor` may be `null` when no further pages remain.
- That cursors bind to tenant, filters, sort order, and expiry if needed.
- Deterministic ordering and behavior when rows are inserted/deleted between calls.
- Total page or export time limits for bulk API consumers.

HTTP compression such as gzip/br reduces JSON wire bytes, yet **eliminates neither DB-to-Java transfer of unneeded columns nor the need to cap results**. Compression also consumes CPU; measure against real workloads and configurations.

## 14. When Should You Stop Trying to Shrink Payloads Further?

Misguided optimization can slow the system or break correctness:

- Selecting only `id` and then running per-ID `SELECT`s for more fields → N+1.
- Reading the same row repeatedly instead of taking one appropriately sized projection for the use case.
- Forcing `LIMIT 20` onto a full-export job → incomplete business output.
- Using keyset pagination on frequently mutated sort keys without defined behavior → skipped rows.
- Splitting one consistent query into multiple unsynchronized queries → mismatched data.
- Dropping conflict/version columns from write paths → lost updates.
- Selecting all columns from the DB and hiding fields only in the JSON serializer → DB → Java waste remains.
- Adding covering indexes with every column solely for index-only scans → heavy write amplification, WAL growth, and storage bloat.

**Question before optimizing:** What data does the caller need to complete a **correct** action, not merely render a screen? Strip excess only after securing required data.

## 15. A Reproducible Measurement Procedure

An experiment should compare at least three variants:

- **A — baseline:** `SELECT *`/loading full entities and paginating in Java.
- **B — SQL projection + LIMIT:** reading only required fields per page.
- **C — projection + suitable keyset/index:** testing deep page traversal.

For a fair comparison:

1. Prepare production-like test data: small tenants, large tenants, variable text/JSON lengths, realistic `created_at` skew.
2. Fix page sizes, filters, sort orders, concurrent requests, and warm/cold cache states.
3. Verify identical query semantics: row counts, ordering, tenant isolation, exact DTO values.
4. Capture DB plans via `EXPLAIN (ANALYZE, BUFFERS)` for each SQL variant.
5. Measure SQL counts, DB → app bytes (if instrumented), allocation/GC, connection hold times, and HTTP response bytes.
6. Measure p50/p95/p99 across concurrency levels rather than a single isolated run.
7. Test pagination during concurrent inserts/deletes; decide whether duplicates/skips are acceptable or snapshots are required.
8. Measure INSERT/UPDATE overhead and storage size if indexes were added for projections.
9. Document before/after results and assumptions without relying on overly brief runs.

Reporting template:

| Metric | A: baseline | B: projection + LIMIT | C: keyset + index |
| --- | --- | --- | --- |
| SQL statements/request | Measure actual | Measure actual | Measure actual |
| Rows DB → Java | Measure | Measure | Measure |
| DB transfer bytes | Measure if telemetry exists | Measure | Measure |
| Heap allocation/request | Measure | Measure | Measure |
| HTTP response bytes | Measure | Measure | Measure |
| DB execution p95 | Measure | Measure | Measure |
| API p95/p99 | Measure | Measure | Measure |
| Write throughput after index addition | Baseline | Compare | Compare |

Never invent "10x faster" numbers without running actual benchmarks. Aim for a measurable hypothesis backed by real data.

## 16. Common Pitfalls

**"`SELECT *` is convenient, and it only returns 20 rows anyway."** If rows hold large JSON/text blobs or PII, payloads can still be huge; projections prevent this.

**"Using `stream().limit(20)` in Java means the DB only sends 20 rows."** If upstream materializes the whole table, Java-side limiting happens too late.

**"`setFetchSize(50)` is the same as `LIMIT 50`."** Fetch size hints driver batching, not maximum total rows.

**"`setMaxRows(50)` always optimizes the DB as well as SQL `LIMIT`."** The driver may cap delivered JDBC rows without ensuring the engine avoids full scans/sorts.

**"With `LIMIT`, `ORDER BY` isn't needed."** Unordered pagination has no deterministic stability.

**"High `OFFSET` costs the same as page 1."** The DB may have to walk and discard vast numbers of rows before reaching deep pages.

**"Keyset guarantees an unchanging snapshot."** Keyset anchors position by sort keys, not an immutable set across requests.

**"Selecting fewer columns guarantees an index-only scan."** Depends on index coverage, MVCC/visibility maps, and query plans.

**"Fewer SQL queries are always faster."** One oversized JOIN query can cost far more than a few lean queries; inspect fan-out and bytes.

**"Converting entities to DTOs in the controller cuts DB transfer."** If full entities were selected before mapping, DB → Java transfer was never reduced.

**"Letting clients pick any field makes the API flexible."** Without allowlists and authorization, dynamic selection exposes sensitive data or enables heavy queries.

**"Shrinking response size requires no transaction checks."** Splitting queries or dropping conflict-check fields can break business consistency.

## 17. Practice Exercises

**Exercise 1 — Fixing `SELECT *`.** An API needs the 30 newest orders with `id`, `status`, and `total_amount`, yet the repository runs `SELECT * FROM orders` and filters tenant in Java. Write SQL with `WHERE`, `ORDER BY`, and `LIMIT`, and explain network, heap, and security benefits.

**Exercise 2 — Comparing payloads.** Given 5,000 rows averaging 1.5 KiB each, while one page needs only 25 rows × 80 bytes of field data, estimate baseline vs. projection logical payloads and list overheads that cause actual wire bytes to differ.

**Exercise 3 — OFFSET vs. keyset.** A UI sorts by `created_at DESC, id DESC` with page size 20. Write an OFFSET query for page 51 and a keyset query using the last row cursor of page 50. Evaluate performance, page jumping, and behavior under concurrent inserts.

**Exercise 4 — JDBC.** Contrast `LIMIT`, `setMaxRows`, `setFetchSize`, and `ResultSet.next()`. How does resource management for a 10-million-row export differ from a 20-row list API?

**Exercise 5 — JPA/Hibernate.** A method returns `List<OrderEntity>` and the serializer traverses item associations. Write a JPQL constructor projection returning `OrderSummary`; define needed UI fields and how to measure N+1/query count on a cold cache.

**Exercise 6 — Covering indexes.** For tenant filtering and sorting by `created_at`, propose an index on `(tenant_id, created_at DESC, id DESC)`. Measure `EXPLAIN (ANALYZE, BUFFERS)` before/after. Does adding `INCLUDE(total_amount)` make every query index-only? Why or why not?

**Exercise 7 — Security boundaries.** An endpoint lets clients pass `fields=id,totalAmount,internalNote` and `sort=...`. Design field/sort allowlists, tenant authorization, page-size caps, and response validation to prevent leaks.

**Exercise 8 — Optimization choices.** API A displays 20 products, API B exports an entire dataset in batch, and API C checks inventory before checkout. Pick fitting combinations of projection, LIMIT, keyset, streaming, and transactions/conditional UPDATE for each, explaining why one pattern does not fit all three.

## Key Takeaways

**To reduce data transfer, select the right columns and the right rows directly at the database**: use projections/DTOs instead of `SELECT *` when few fields are needed, filter by tenant in the DB, include deterministic `ORDER BY` tie-breakers, and apply server-enforced `LIMIT` caps. For deep traversal, prefer keyset pagination over large `OFFSET`; when only checking whether another page exists, `LIMIT pageSize + 1` avoids unnecessary count queries.

In Java persistence, distinguish SQL limits from fetch sizes, avoid materializing full entities before filtering, inspect ORM-generated SQL, and measure both database execution plans and end-to-end bytes/latency. **Payload reduction is valuable only when it preserves semantics, transaction boundaries, and data access controls.**
