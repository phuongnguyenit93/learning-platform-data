# Building Queries from Application Read Requirements

A Java endpoint receiving a request to "show the 20 most recent paid orders" does not just need a working `SELECT` statement. It must also return the right orders belonging to an authorized user, fetch only the fields used by the UI, sort deterministically, paginate without missing records, and meet appropriate latency targets as data grows. If you start by picking a table and writing `SELECT *`, you easily introduce authorization, performance, and consistency decisions into the application haphazardly.

In the **Querying and Pagination** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson walks through the process **from application read requirements to API contracts, SQL query shapes, indexes, and Java/JDBC implementation**. The content connects to foundational concepts in data modeling, transactions, isolation levels, connection management, security, and performance tuning in the persistence layer.

**Core principle:** a good query is designed backward from the information the user needs to see, with clear semantics and access boundaries; only then do you choose the SQL and measure how the database executes it.

## 1. Turning Read Requirements into a Testable Contract

Suppose a multi-tenant order management application has three requirements:

| Requirement | What does the caller need to see? | Access condition | Result shape |
| --- | --- | --- | --- |
| Order list by status | Order ID, status, creation time, total amount | Only orders belonging to the authenticated tenant | Bounded page, sorted newest first |
| Single order details | Order information and product line items | Tenant authorized to view the order | One parent object with a list of child lines |
| Revenue report | Total amount and paid order count by day | Authorized tenant/time range | Aggregated rows by day, not all individual orders |

Before writing SQL, you need to answer at least the following questions:

1. **Read target:** a list, a single detail record, an aggregation, a search, or a bulk export?
2. **Who can read:** which tenant, order owner, role, or project scope? Where does a trustworthy tenant ID come from?
3. **Required fields:** does the screen need email, shipping address, payment data, or just a few summary fields?
4. **Filter conditions:** mandatory or optional status, date range, keywords, amount limits, only non-deleted orders?
5. **Ordering:** newest by `created_at` or most recently updated by `updated_at`? How are two records with equal timestamps distinguished?
6. **Volume:** maximum rows per request; is there a need to jump to page 10,000 or export?
7. **Data freshness:** must read-after-write see one's own results; is reading from a replica/cache with lag allowed?
8. **Semantics when data changes:** when a new order arrives between two page fetches, does the API require a fixed snapshot or accept a changing list?
9. **Operational targets:** p95/p99 latency, number of queries per request, memory and connection limits, impact on the DB under frequent calls?

A pre-defined contract helps prevent SQL from returning "the right data types" but **the wrong business meaning**. For example, "most recent orders" by `created_at` is not equivalent to "most recently changed orders" by `updated_at`.

### Choosing Measurable Questions

For a list endpoint, you can write the requirement as:

> Return at most 50 orders with the requested status, belonging only to the authenticated tenant, sorted by `created_at DESC, order_id DESC`. The client can request the next page using a cursor; the response contains no sensitive customer information and does not require an exact total order count.

This specification is clear enough to design the query and tests. The number 50 is an **illustrative limit**; a real system must choose the value based on row size, traffic, and SLOs.

## 2. Sample Data Model: Orders and Line Items

This lesson uses PostgreSQL for examples; the ideas around projection, filtering, joins, and pagination apply to other database engines, though index syntax, optimizer behavior, and isolation semantics must be verified against the actual engine.

```sql
CREATE TABLE orders (
    order_id      BIGINT PRIMARY KEY,
    tenant_id     BIGINT NOT NULL,
    customer_id   BIGINT NOT NULL,
    status        VARCHAR(20) NOT NULL
                  CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    total_amount  NUMERIC(18, 2) NOT NULL CHECK (total_amount >= 0),
    created_at    TIMESTAMPTZ NOT NULL,
    version       BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE TABLE order_items (
    item_id       BIGINT PRIMARY KEY,
    order_id      BIGINT NOT NULL REFERENCES orders(order_id),
    product_sku   VARCHAR(80) NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0)
);
```

Some sample data to reason about:

```text
orders
order_id | tenant_id | status | total_amount | created_at
---------+-----------+--------+--------------+----------------------
101      | 10        | PAID   | 125.50       | 2026-11-01 09:30 UTC
102      | 10        | PAID   |  42.00       | 2026-11-01 09:31 UTC
103      | 10        | PAID   |  70.00       | 2026-11-01 09:31 UTC
104      | 10        | PENDING|  15.00       | 2026-11-01 09:32 UTC
201      | 20        | PAID   | 890.00       | 2026-11-01 09:33 UTC
```

Here `order_id` is a global key and `tenant_id` is the access boundary. In another system, a key might only be unique **within each tenant**; in that case, the schema, primary key, indexes, and query conditions must use the `(tenant_id, order_id)` pair accordingly. Do not infer key structure from field names without checking the data contract.

**Sample data does not automatically reflect production.** In practice, you must consider large/small tenant distributions, items per order, status selectivity, the ratio of new/old orders, soft deletes, and the amount of data that fits in cache.

## 3. From UI Questions to SELECT, WHERE, and Projection

The list UI needs the order ID, status, amount, and creation timestamp. Fetch only those fields:

```sql
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

The conditions have clear reasons:

- `tenant_id = ?` is the **data isolation condition**; the tenant ID must come from verified authentication/authorization information, never blindly trusting a query string sent by the client.
- `status = ?` reflects the selected filter. The backend must restrict the set of valid values and state transition rules at the appropriate layer.
- `SELECT` has an explicit column list to avoid loading unneeded fields such as email, address, internal metadata, or large payloads.
- `ORDER BY created_at DESC, order_id DESC` describes a deterministic order when multiple orders share the same timestamp.
- `LIMIT ?` caps the amount of data per request; you still need an API-layer cap to prevent a user from requesting millions of records.

**Why avoid `SELECT *` in list APIs?** A table may later gain a large JSON column or sensitive information. `SELECT *` can increase network traffic, RAM, deserialization overhead, and leak data via DTOs/logs. Explicit projection keeps the API contract more stable as the schema evolves.

### Fetching Only Needed Fields Does Not Mean Ignoring Correctness

A screen might display `total_amount` stored according to a business invariant. If the total amount needs to be calculated from details, you must clearly choose **the source of truth and calculation method**: read a consistently maintained total column, or aggregate items according to tax/promotion rules. Do not arbitrarily switch to `SUM(quantity * unit_price)` and assume it equals the paid total.

When displayed values require currency formatting, keep `NUMERIC` in the DB and `BigDecimal` in Java; placing commas, currency symbols, and locales is the responsibility of the presentation layer, not string concatenation in SQL.

## 4. Expanding Filter Conditions Without Turning Queries into SQL Injection

Suppose an API can filter by:

- Mandatory order status.
- Creation start date (optional).
- End date, **excluding** the end boundary (*half-open interval*).
- Authenticated tenant user.

The SQL statement when a full time range is present:

```sql
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
  AND created_at < ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

The `[from, to)` condition makes boundaries unambiguous and makes it easy to chain contiguous time windows; there is no need to guess "end of day 23:59:59.999..." across potentially varying timestamp precisions. Convert user-selected dates in a **specified time zone** into two UTC timestamps before binding.

A controlled way to build queries is using **fixed query shapes** (with/without filters), or dynamically assembling the `WHERE` clause from a **whitelisted set of columns/operators**, while **values are always bound using `PreparedStatement`**. Never concatenate arbitrary column names, sort directions, or SQL expressions from user input.

Example to **avoid**:

```java
// Dangerous: userInput can alter the SQL structure.
String sql = "SELECT * FROM orders WHERE status = '" + userInput + "'";
```

Use instead:

```java
String sql = """
    SELECT order_id, status, total_amount, created_at
    FROM orders WHERE tenant_id = ? AND status = ?
    ORDER BY created_at DESC, order_id DESC LIMIT ?
    """;
// ps.setLong(1, authorizedTenantId);
// ps.setString(2, status.name());
// ps.setInt(3, boundedPageSize);
```

**`PreparedStatement` protects bound values**; it does not automatically sanitize an arbitrary SQL fragment concatenated beforehand. If sorting options are allowed, map choices like `NEWEST` or `AMOUNT_DESC` to **server-predefined** SQL strings. Always include a unique secondary key when deterministic pagination is needed.

## 5. List Queries Differ from Detail Queries

For a `GET /orders/{orderId}` endpoint, the UI needs both the header and the product line items. There are two common strategies:

**One JOIN returning multiple rows:**

```sql
SELECT o.order_id, o.status, o.total_amount,
       i.item_id, i.product_sku, i.quantity, i.unit_price
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.order_id
WHERE o.tenant_id = ?
  AND o.order_id = ?
ORDER BY i.item_id;
```

An order with three items produces three result rows, repeating the header. Java must group by `order_id`, handle orders without items (item columns are NULL), and avoid accidentally creating three separate order DTOs. A JOIN fits when the number of items per order is bounded and the row count is reasonably predictable.

**Two purpose-specific queries:**

```sql
-- Query 1: fetch header; verify tenant against the authoritative source.
SELECT order_id, status, total_amount, created_at, version
FROM orders
WHERE tenant_id = ? AND order_id = ?;

-- Query 2: fetch items, still constraining tenant via the parent.
SELECT i.item_id, i.product_sku, i.quantity, i.unit_price
FROM order_items i
JOIN orders o ON o.order_id = i.order_id
WHERE o.tenant_id = ? AND o.order_id = ?
ORDER BY i.item_id;
```

Two separate queries avoid repeating the header multiple times and make DTO mapping convenient, but you must consider **consistency levels**: if a writer modifies items between the two SELECTs under `READ COMMITTED`, the header and items may reflect two different snapshots.

If the endpoint requires both parts to be consistent at the same PostgreSQL point in time, you can read them **within the same `REPEATABLE READ READ ONLY` transaction**, using one connection for a short duration. If the API only needs approximate data and tolerates changes between the two operations, document the contract clearly instead of arbitrarily applying long transactions "to be safe."

### Avoiding Row Multiplication When Joining Multiple One-to-Many Relationships

Suppose an order has 5 items and 4 payment attempts. Joining both child tables simultaneously can produce **5 × 4 = 20 rows** for a single order. Applying `SUM(i.quantity * i.unit_price)` over that joined set can multiply the item total by 4.

Solutions depending on the requirement:

- Fetch the two collections separately and assemble the DTO.
- Aggregate items and payments in **separate subqueries/CTEs before joining**.
- Use `EXISTS` to filter for existence, rather than joining just to check whether a child row exists.
- Do not apply `LIMIT 20` on a one-to-many JOIN and assume it means 20 orders; it may be 20 **multiplied rows**.

Example filtering for orders containing a specific SKU without duplicating orders:

```sql
SELECT o.order_id, o.status, o.total_amount, o.created_at
FROM orders o
WHERE o.tenant_id = ?
  AND o.status = 'PAID'
  AND EXISTS (
      SELECT 1
      FROM order_items i
      WHERE i.order_id = o.order_id
        AND i.product_sku = ?
  )
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT ?;
```

`EXISTS` accurately expresses the question "is there at least one matching line item?"; the query planner can convert it into a semi-join and use indexes depending on data and statistics.

## 6. Aggregations for Reports: Let the DB Handle Grouping Correctly

A dashboard page might need the daily count and total amount of paid orders, without loading all orders into the JVM and counting them manually.

```sql
SELECT (created_at AT TIME ZONE 'UTC')::date AS order_day_utc,
       COUNT(*) AS paid_orders,
       SUM(total_amount) AS paid_amount
FROM orders
WHERE tenant_id = ?
  AND status = 'PAID'
  AND created_at >= ?
  AND created_at < ?
GROUP BY (created_at AT TIME ZONE 'UTC')::date
ORDER BY order_day_utc;
```

The example fixes **days in UTC**; if the report uses dates in the tenant's time zone, an authenticated time zone must be applied and normalized consistently. Do not use `created_at::date` without knowing how the session time zone affects date assignment for `TIMESTAMPTZ`.

Filtering time on the **raw column** `created_at` helps some B-tree/range indexes work more effectively than applying a function to the column in `WHERE`. Even so, grouping by day itself has a cost and may require an aggregate table or read model for very heavy workloads.

**Decision required by the contract:** is `PAID` the *current* status, or do you want revenue by **payment timestamp**? If cash flow by payment date is required, `orders.created_at` may be the **wrong data field**. In that case, use `paid_at` or a ledger/event with the proper semantics, rather than trying to fix it by indexing an unrelated column.

## 7. ORDER BY Must Produce a Deterministic Order

Suppose two orders `102` and `103` share `created_at = 2026-11-01T09:31:00Z`. Query:

```sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 10 AND status = 'PAID'
ORDER BY created_at DESC;
```

It is **non-deterministic** whether order `102` or `103` comes first when timestamps tie. The database may change the order due to index scans, parallel execution, VACUUM, or plan changes.

Add a unique secondary key:

```sql
ORDER BY created_at DESC, order_id DESC
```

In the sample data, the order is **103 → 102 → 101**. This is an essential foundation of pagination, especially keyset/cursor pagination.

**Do not rely on accidental PRIMARY KEY or heap order.** SQL guarantees no order without `ORDER BY`. If the API allows sorting by a nullable field, you must specify both `NULLS FIRST/LAST` and a secondary key to ensure proper cursor semantics.

## 8. OFFSET/LIMIT: Simple, But Understand Its Limits

With a page size of 20:

```sql
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 40;
```

This query fetches the third page (1-based page numbering) in the **current data state**. It is convenient for screens with page numbers or small lists.

However, there are two issues:

1. **Deep pages:** the database often still has to find and walk through many rows before `OFFSET` to skip them. A suitable index can help, but it does not eliminate the cost of skipping N rows.
2. **Data changing between requests:** if a new order is inserted at the top of the list after the client fetches page one, `OFFSET 20` for page two may **duplicate** an already-seen order. If a record is deleted, the client may also **skip** an order.

Example with a page size of 2 records:

```text
Initially:          [105, 104] [103, 102] [101]
Client gets page 1:  105, 104
Insert order 106:   [106, 105] [104, 103] [102, 101]
Client OFFSET 2:     104, 103  -> 104 appears a second time
```

`OFFSET/LIMIT` is **not wrong** if the contract accepts a shifting list or requires jumping to a specific page number. However, it should not be the default for *infinite scroll* on very large tables or for exports that must not drop or duplicate records.

## 9. Keyset/Cursor Pagination: Continuing After the Last Row's Key

With ordering `created_at DESC, order_id DESC`, instead of counting "skip 20 rows," the next page asks: **"Give me the rows following the key pair of the previous page's last row."**

First page:

```sql
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

Next page using cursor `(last_created_at, last_order_id)`:

```sql
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND (created_at, order_id) < (?, ?)
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

PostgreSQL supports tuple comparisons like this. With both columns sorted **DESC**, the `<` operator selects keys that come after the cursor. Written explicitly, the equivalent is:

```sql
AND (
    created_at < ?
    OR (created_at = ? AND order_id < ?)
)
```

Benefits: the database can resume from the matching key position using an index instead of scanning past many skipped rows, and new orders with keys greater than the cursor **do not shift the boundaries of already-fetched pages**.

### The Cursor Must Contain All Sort Keys

Using only `created_at` as the cursor can **skip** orders with the same timestamp. Given the data:

```text
Order:       (09:31,103), (09:31,102), (09:30,101)
Page 1 has:  (09:31,103)

If the cursor is only timestamp 09:31 and page 2 filters created_at < 09:31:
  -> order 102 is skipped.

If the cursor includes (09:31,103):
  -> page 2 fetches (09:31,102), then (09:30,101).
```

In a real API, the cursor should be an **opaque token** with a defined version/format, carrying all keys and the filter scope. It can be encrypted and HMAC-signed to detect tampering; **Base64 is neither a signature nor secure encryption**. You must bind the cursor to the tenant and accepted filters/sorts, or validate those fields separately when handling the request; otherwise, a client could reuse a cursor from another query and receive an invalid page.

### Keyset Does Not Automatically Create an Immutable Snapshot Across HTTP Requests

If `created_at` is immutable and there are no deletes/updates changing membership, keyset generally avoids duplicates caused by new orders inserted at the top. However, if an order changes status between pages, is deleted, or has its sort column updated, a result can disappear or shift position. Keyset **does not guarantee a complete export from a fixed snapshot** under arbitrary concurrent modifications.

When an export exact to a single point in time is needed, a different design is required: a consistent snapshot with controlled transaction age, an appropriate watermark/snapshot version, or immutable data with a dedicated snapshot/export mechanism. Do not keep a database transaction open for hours between HTTP requests just to preserve a cursor.

## 10. Java/JDBC Implementation: From Request to Page DTO

The following Java 17+ example implements the order list by status contract. It uses PostgreSQL, an application-managed `DataSource`, two fixed query shapes (first page and subsequent pages), `PreparedStatement`, and the **fetch `pageSize + 1`** technique to detect whether a next page exists without needing `COUNT(*)`.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OrderListReader {
    public enum Status { PENDING, PAID, CANCELLED }

    public record OrderSummary(
            long orderId, Status status,
            BigDecimal totalAmount, OffsetDateTime createdAt) {}

    public record Cursor(OffsetDateTime createdAt, long orderId) {
        public Cursor {
            Objects.requireNonNull(createdAt, "createdAt");
            if (orderId <= 0) {
                throw new IllegalArgumentException("invalid orderId");
            }
        }
    }

    public record Page(List<OrderSummary> items, Cursor nextCursor) {
        public Page {
            items = List.copyOf(items);
        }
    }

    private static final String FIRST_PAGE_SQL = """
        SELECT order_id, status, total_amount, created_at
        FROM orders
        WHERE tenant_id = ? AND status = ?
        ORDER BY created_at DESC, order_id DESC
        LIMIT ?
        """;

    private static final String NEXT_PAGE_SQL = """
        SELECT order_id, status, total_amount, created_at
        FROM orders
        WHERE tenant_id = ? AND status = ?
          AND (created_at, order_id) < (?, ?)
        ORDER BY created_at DESC, order_id DESC
        LIMIT ?
        """;

    private final DataSource dataSource;

    public OrderListReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Page listByStatus(
            long authorizedTenantId, Status status,
            Cursor cursor, int pageSize) throws SQLException {
        if (authorizedTenantId <= 0 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                    "invalid tenant or pageSize");
        }
        Objects.requireNonNull(status, "status");

        String sql = cursor == null ? FIRST_PAGE_SQL : NEXT_PAGE_SQL;
        List<OrderSummary> fetched = new ArrayList<>();

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, authorizedTenantId);
            ps.setString(2, status.name());
            int nextParameter = 3;
            if (cursor != null) {
                ps.setObject(nextParameter++, cursor.createdAt());
                ps.setLong(nextParameter++, cursor.orderId());
            }
            ps.setInt(nextParameter, pageSize + 1);
            ps.setQueryTimeout(5); // seconds; depends on driver/DB

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    fetched.add(new OrderSummary(
                            rs.getLong("order_id"),
                            Status.valueOf(rs.getString("status")),
                            rs.getBigDecimal("total_amount"),
                            rs.getObject(
                                    "created_at", OffsetDateTime.class)));
                }
            }
        }

        boolean hasNext = fetched.size() > pageSize;
        List<OrderSummary> visible = fetched.subList(
                0, Math.min(pageSize, fetched.size()));
        Cursor nextCursor = null;
        if (hasNext) {
            OrderSummary lastVisible = visible.get(visible.size() - 1);
            nextCursor = new Cursor(
                    lastVisible.createdAt(), lastVisible.orderId());
        }
        return new Page(visible, nextCursor);
    }
}
```

Example call from the service layer after **tenant authorization**:

```java
// authorizedTenantId comes from the verified security context.
var page1 = reader.listByStatus(
        authorizedTenantId, OrderListReader.Status.PAID, null, 2);

if (page1.nextCursor() != null) {
    var page2 = reader.listByStatus(
            authorizedTenantId, OrderListReader.Status.PAID,
            page1.nextCursor(), 2);
}
```

Meaningful design decisions:

- **Do not create a pool per request.** `DataSource` lives with the application, while `Connection` is borrowed and returned inside `try-with-resources`.
- **Do not accept an arbitrary tenantId as authorization.** The parameter is named `authorizedTenantId` to remind callers that the authentication/authorization layer must determine this scope. The method itself **does not replace permission checks**.
- **Do not concatenate SQL from user input.** `Status` is an enum and values are bound. Providing dynamic sorting/filtering requires separate whitelisted query shapes.
- **Do not hold every row in RAM.** Each request receives at most `pageSize + 1` rows and returns at most `pageSize`.
- **Do not run a full-table COUNT to know if a next page exists.** The extra row at the end serves as the signal for another page.
- **Do not treat a 5-second timeout as a 5-second latency guarantee.** Connection pool wait time, network, or HTTP have separate timeouts; drivers/DBs may implement statement cancellation differently.
- **Do not assume a cursor token is secure just because it is a Java record.** The controller must encrypt/verify the token and protect tenant, filter, and sort boundaries before calling the repository.

The code uses `OffsetDateTime` for `TIMESTAMPTZ` because PostgreSQL JDBC supports this type. The cursor must preserve the **exact timestamp precision** returned by the database; if the controller truncates to milliseconds while the DB keeps microseconds, the next page may skip or duplicate records.

## 11. Choosing Indexes from WHERE and ORDER BY Patterns, Not Endpoint Names

For the list query:

```sql
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, order_id DESC
```

A **candidate index** on PostgreSQL:

```sql
CREATE INDEX idx_orders_tenant_status_recent
ON orders (tenant_id, status, created_at DESC, order_id DESC)
INCLUDE (total_amount);
```

Reasoning for the column order:

1. `tenant_id` and `status` are equality predicates, narrowing down the row group.
2. `created_at DESC` and `order_id DESC` match the read order and cursor.
3. `total_amount` in `INCLUDE` can allow the index to cover the list projection in some scenarios; `INCLUDE` columns are **not** search keys.

However, this index is not automatically the best:

- For small tables or low-selectivity predicates, the planner may choose a sequential scan.
- Indexes increase INSERT/UPDATE/DELETE cost, buffer cache usage, and storage size.
- `INCLUDE` makes the index wider; *index-only scan* also depends on the visibility map, data, and plan.
- If the workload primarily filters by `created_at` without `status`, a different key order may be more suitable.
- For `EXISTS` by SKU, you might need an index on `order_items(order_id, product_sku)` or another option depending on actual selectivity; do not conclude by intuition.
- Indexes on write-heavy tables must be deployed with appropriate migrations to avoid unexpected long locks or downtime.

Candidate index for reading items by parent:

```sql
CREATE INDEX idx_order_items_by_order
ON order_items (order_id, item_id);
```

This is an example of an **additional index**, not a rule that "every foreign key must have this exact index." Review existing indexes, query ratios, and maintenance costs before creating one.

### Measure the Query Plan Instead of Guessing

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = 10 AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Read `actual rows`, estimates, scan type, sorts, `Buffers: shared hit/read`, and execution time. Test across large and small tenants and production-like data distributions. One fast query run after warming the cache does not prove the query meets p99 under real load.

**Note:** `EXPLAIN ANALYZE` **executes the statement**; this SELECT example is suitable for measuring in a controlled environment. Do not run it carelessly on production UPDATE/DELETE statements just to "inspect the plan," as they modify data.

## 12. Data Freshness and Read Transaction Boundaries

Correct SQL does not guarantee **correct read semantics** when concurrent transactions are writing.

### Read-After-Write

After writing an order and committing on the primary, a SELECT from an asynchronous read replica may not yet see the order due to replication lag. For payment confirmation screens, read from a sufficiently consistent source (typically the primary or a system-guaranteed read-after-write mechanism) rather than concluding "the order vanished" from a lagging replica.

### Multiple Queries for One View

If a detail page reads the header and then items using two queries, PostgreSQL `READ COMMITTED` typically gives a new snapshot **per statement**. A writer committing between them can cause the header and items to reflect different points in time. For views requiring a single consistent image, use a short read transaction at `REPEATABLE READ`; this is a per-use-case decision, not a reason to keep a transaction open for the entire user session.

### Total Counts and Lists Can Also Diverge

Two queries:

```sql
SELECT COUNT(*) FROM orders WHERE tenant_id=? AND status=?;
SELECT ... FROM orders
WHERE tenant_id=? AND status=?
ORDER BY created_at DESC, order_id DESC LIMIT ?;
```

if run at two different moments can return `total=100` while the first page already sees 101 records in the filter range. If the UI does not truly need an exact page count, avoid forcing an expensive COUNT onto every request. If an exact count from the same snapshot is needed, design the appropriate transaction/isolation or reporting model and accept its cost.

### Cache Is Not a Source of Truth for Invariants

A cache can serve read pages that tolerate stale data, but cached stock or order status values should not be used to make reservation or payment decisions while bypassing DB transaction constraints. You need a contract for freshness/TTL/invalidation and fallback; a cache miss on a large page can trigger a query cascade to the DB.

## 13. Use-Case Testing: Correct Data First, Performance Second

A solid integration test suite needs **fixtures containing edge cases**:

| Test case | Simulated data | What to prove |
| --- | --- | --- |
| Tenant isolation | Tenants 10 and 20 both have PAID orders | Tenant 10's query never returns tenant 20's orders |
| Tie-breaking | Multiple orders with the same `created_at` | Pagination neither drops nor duplicates on tied timestamps |
| Last page | Record count not divisible by page size | `nextCursor=null` when no more data remains |
| Filter | Mixed PAID/PENDING/CANCELLED | Only rows matching the status are returned |
| Missing order | Non-existent order ID or different tenant | No details leaked via unauthorized queries |
| One-to-many JOIN | Orders with multiple items, orders with zero items | No duplicated parent objects or fabricated NULL items |
| Concurrency | Insert new order between two page reads | Distinguish keyset limitations from immutable snapshots |
| Timestamp precision | Two records separated by microseconds | Cursor rounding does not corrupt boundaries |
| Large dataset | Many tenants, hot/cold distribution | Query plan/latency meets SLOs under load |

Example test data to prove ordering:

```sql
-- Run only on a test database with a dedicated schema.
INSERT INTO orders (
    order_id, tenant_id, customer_id, status,
    total_amount, created_at, version)
VALUES
    (101, 10, 501, 'PAID', 125.50, '2026-11-01T09:30:00Z', 0),
    (102, 10, 502, 'PAID',  42.00, '2026-11-01T09:31:00Z', 0),
    (103, 10, 501, 'PAID',  70.00, '2026-11-01T09:31:00Z', 0),
    (104, 10, 501, 'PENDING', 15.00, '2026-11-01T09:32:00Z', 0),
    (201, 20, 601, 'PAID', 890.00, '2026-11-01T09:33:00Z', 0);
```

The illustrative JUnit 5 snippet below assumes a `DataSource` connected to a test database seeded with the above fixture and `reader` constructed from `OrderListReader`:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;

class OrderListReaderIT {
    // DataSource and migration/fixture are prepared
    // in @BeforeEach or the project's test container.
    private final OrderListReader reader = createReaderFromTestDataSource();

    @Test
    void pagesPaidOrdersWithoutCrossTenantLeakOrTies() throws Exception {
        var first = reader.listByStatus(
                10L, OrderListReader.Status.PAID, null, 2);
        assertEquals(
                List.of(103L, 102L),
                first.items().stream()
                     .map(OrderListReader.OrderSummary::orderId)
                     .toList());
        assertNotNull(first.nextCursor());

        var second = reader.listByStatus(
                10L, OrderListReader.Status.PAID,
                first.nextCursor(), 2);
        assertEquals(
                List.of(101L),
                second.items().stream()
                      .map(OrderListReader.OrderSummary::orderId)
                      .toList());
        assertNull(second.nextCursor());
    }

    private static OrderListReader createReaderFromTestDataSource() {
        // Replace with the DataSource fixture of the project under study.
        throw new UnsupportedOperationException(
                "Test database/fixture must be provided");
    }
}
```

This snippet illustrates the **assertions to implement**, not an immediately standalone runnable test (the DataSource helper method is a placeholder). When integrating into CI, use real PostgreSQL/Testcontainers, reset fixtures between tests, configure the connection pool, and check driver versions. Do not use a different embedded DB and assume PostgreSQL index plans or isolation behave identically.

A performance test should also verify **SQL count per request**: ORM lazy loading can cause N+1 (1 SELECT for 50 orders followed by 50 SELECTs for items), making individual queries fast while the API crawls under load.

## 14. Common Mistakes When Designing from Read Requirements

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Starting with `SELECT *` and returning entities directly from the API | Over-fetching columns, data leaks, schema-coupled contracts | Define projection/DTO from screen requirements |
| Trusting client-supplied `tenant_id` without authorization | Cross-tenant data access | Derive scope from security context, enforce in DB and tests |
| Sorting only by non-unique timestamps | Next page duplicates/drops rows on tied values | Add a unique tie-breaker; cursor includes all sort keys |
| Deep OFFSET for infinite scroll | Skips many rows; pages shift on inserts/deletes | Use keyset when the use case allows |
| Joining multiple collections then applying `LIMIT` | Row multiplication; LIMIT counts items instead of orders | Paginate parent first, use EXISTS, or run separate child queries |
| Running `COUNT(*)` on every page fetch | Extra read load when only checking for more pages | Fetch `pageSize + 1` or maintain a separate summary |
| Building SQL from user-sent sort names | SQL injection or uncontrolled sorting | Whitelist query shapes and bind values |
| Using a replica for strict read-after-write | Newly committed writes missing due to replication lag | Read from an authoritative source or use a consistency token mechanism |
| Aggregating amounts with wrong semantics | Dashboard is "valid SQL" but business-wrong | Verify source, timestamp, and calculation rules |
| Testing only that it runs on a few rows | Production plans differ; N+1 or hot tenants go unnoticed | Measure representative workloads and edge cases |

## 15. Practice Exercises

### Exercise 1: Starting from the UI

A screen displays only order ID, status, and creation date. A developer writes `SELECT * FROM orders` and serializes the entire entity, including address and payment data.

**Question:** how should the contract and query change?

**Suggested answer:** define a three-field DTO, add tenant/authorization scoping and an explicit column list; apply bounded pagination and deterministic `ORDER BY`. Do not return sensitive data just because the entity has those fields.

### Exercise 2: Missing Orders with the Same Timestamp

Three orders are sorted by `(created_at DESC, order_id DESC)`:

```text
(09:31,103), (09:31,102), (09:30,101)
```

The client fetches page size 1 and sends a cursor containing only `09:31`. Why can order 102 be lost? Write the correct cursor condition.

**Answer:** if using `created_at < '09:31'`, row 102 with the same timestamp is excluded. The cursor must include both `created_at` and `order_id`: `(created_at, order_id) < (?, ?)` for DESC/DESC ordering.

### Exercise 3: JOIN Breaks Pagination

Each order has 6 items. A query joins `orders` with `order_items` and applies `LIMIT 12`. Is the result guaranteed to contain 12 orders?

**Answer:** no. It might contain only 2 orders and 12 item rows. If 12 orders are required, paginate the parent table by key first, then fetch items for the orders in that page; or design an appropriate two-step query or CTE.

### Exercise 4: Aggregating by the Correct Date

A dashboard requires revenue by the **tenant's payment date**. A developer groups by `orders.created_at::date` on a database with an arbitrary session time zone. What is wrong?

**Answer:** you need a field with the exact **payment** semantics (such as `paid_at` or a ledger event), specify the tenant's time zone, and use stable time boundaries. Order creation date is not automatically the payment collection date.

### Exercise 5: Choosing a Pagination Method

An internal report needs to jump directly to page 7 on a small list, whereas a large order feed needs continuous "Load more" with new data arriving frequently.

**Answer:** `OFFSET/LIMIT` can fit a small report needing page numbers; keyset/cursor usually fits a large sequential feed. Both must have deterministic `ORDER BY`. If a fixed snapshot is required, keyset alone is not enough.

### Exercise 6: Indexing by Use Case

A critical query has `WHERE tenant_id=? AND status=? ORDER BY created_at DESC, order_id DESC LIMIT 50`. A developer proposes creating four independent single-column indexes on those four columns.

**Answer:** evaluate a composite index `(tenant_id, status, created_at DESC, order_id DESC)` because it aligns with both filtering and sorting, then measure with `EXPLAIN (ANALYZE, BUFFERS)` and check write costs. Do not assume more indexes always means faster execution.

### Exercise 7: Written Data Does Not Appear Immediately

An API just ran `COMMIT` for a new order on the primary, then queried a read replica and saw the list page missing that order. Can you conclude the INSERT failed?

**Answer:** no. Asynchronous replicas can lag. For mandatory read-after-write, read from a source with appropriate guarantees and verify commits/receipts; do not retry creating the order with a new ID just because the replica has not caught up yet.

### Exercise 8: Same SQL, Wrong Permissions

An API allows passing `tenant_id=20` via a query parameter, and the backend plugs that value directly into `WHERE` even though the user belongs to tenant 10. The SQL still uses `PreparedStatement`. Is it safe?

**Answer:** no. Parameter binding prevents SQL structure injection, **not unauthorized data access**. The backend must resolve the tenant from the authenticated identity/security context, enforce authorization policies, apply the predicate, and test cross-tenant access.

### Checklist for Designing Queries from Read Requirements

- Have you defined the **use case, DTO shape, access permissions, filter conditions, sort order, and maximum row limit**?
- Does every `WHERE` clause originate from the business contract, especially tenant/owner boundaries?
- Does the projection select only necessary columns without accidentally exposing PII or internal entities in responses?
- Do JOIN/EXISTS/aggregate queries operate on the right **data granularity** (orders, line items, payments) without row multiplication or miscounting?
- Is the ordering deterministic with a unique tie-breaker, and does the cursor carry all keys while preserving timestamp precision?
- Did you choose OFFSET or keyset based on navigation style, scale, and concurrent mutations?
- Does the Java query bind values safely, cap page size, use `try-with-resources`, and avoid N+1 or pool leaks?
- Are indexes proposed from actual filters/sorts and verified with `EXPLAIN` on representative data?
- Does read consistency across primary/replica/cache and across multiple statements match the requirements?
- Do integration tests cover cross-tenant access, tied timestamps, filters, last page, concurrent inserts, and large datasets?

**Conclusion:** Building queries from read requirements is the process of **turning a UI requirement into a testable data contract**: who can see what, which fields, how it is filtered and sorted, how much is read, and how consistent it needs to be. From that contract, you design `SELECT`/`WHERE`/`JOIN`/`ORDER BY`/pagination, implement JDBC, and evaluate indexes, query plans, and transactions. By preserving permission boundaries, deterministic ordering, and representative test data, the Java persistence layer returns **the right data, at the right time, and at an appropriate cost**, rather than merely running a SQL statement that looks valid.
