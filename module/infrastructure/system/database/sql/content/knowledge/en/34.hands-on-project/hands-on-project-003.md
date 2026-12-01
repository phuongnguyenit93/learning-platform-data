# Querying Orders with Filtering, Sorting, and Stable Pagination

An order management screen typically allows users to choose a status, date range, customer, amount range, enter a keyword, change the sort column, and navigate across multiple pages. The initial query might look very simple:

```sql
SELECT *
FROM orders;
```

However, once the table grows to millions of orders, multiple users search concurrently, and orders are continuously created or updated, an under-designed query causes many problems:

- Users paginate and see duplicate or skipped orders.
- Rows sharing the same `created_at` swap order between two queries.
- Sort parameters are concatenated directly into SQL, creating an injection vulnerability.
- Date filters miss transactions near the end of the day.
- Joining with line-item tables makes a single order appear multiple times.
- `COUNT(*)` counts joined detail rows instead of orders.
- Large `OFFSET` values force the database to read and discard huge numbers of rows.
- A second request sees new rows that shift page boundaries.

The lesson **“Querying Orders with Filtering, Sorting, and Stable Pagination”**, part of the **Hands-on Project** chapter in the **Database SQL** module, builds an end-to-end search pipeline from schema to SQL, JDBC, and API design. The main examples use PostgreSQL; comparison sections explain how to write pagination in MySQL, SQL Server, SQLite, and Oracle.

After this lesson, you will know how to:

1. Design optional filters while safely binding parameters.
2. Define exact date/time ranges with explicit timezones.
3. Permit only whitelisted sort fields.
4. Establish deterministic ordering with a unique tie-breaker.
5. Choose between `LIMIT/OFFSET` and keyset/cursor pagination.
6. Avoid JOINs that duplicate orders and miscount totals.
7. Handle data changing while a user paginates.
8. Design indexes, inspect execution plans, and implement a JDBC repository.

> **Most important rule:** A stable result page requires a *total order*. If sorting by `created_at`, add a unique key such as `order_id` as a tie-breaker. Pagination cannot be stable if the database is allowed to return tied rows in an arbitrary order.

## 1. Problem Statement and Query Contract

Suppose the admin screen has the following filters:

| Parameter | Meaning | Example |
|---|---|---|
| `status` | Order status | `PAID` |
| `customerId` | Customer | `1024` |
| `createdFrom` | Start timestamp, inclusive | `2026-11-01T00:00:00+07:00` |
| `createdTo` | End timestamp, exclusive | `2026-12-01T00:00:00+07:00` |
| `minAmount` | Minimum total amount | `100.00` |
| `maxAmount` | Maximum total amount | `5000.00` |
| `keyword` | Order keyword | `INV-2026` |
| `sort` | Sort field and direction | `createdAt,desc` |
| `pageSize` | Maximum rows per page | `25` |
| `page` or `cursor` | Page position | `0` or next token |

A request searching for paid orders in November, priced between 100 and 5000, sorted newest first:

```text
GET /orders?status=PAID
    &createdFrom=2026-11-01T00:00:00%2B07:00
    &createdTo=2026-12-01T00:00:00%2B07:00
    &minAmount=100
    &maxAmount=5000
    &sort=createdAt,desc
    &pageSize=25
    &page=0
```

At the API layer, standardize these rules:

- Whether `page` starts at 0 or 1; pick one convention and document it clearly.
- Cap `pageSize` with a maximum limit, e.g. 100.
- Give `createdFrom` and `createdTo` explicit inclusive/exclusive semantics.
- Accept only supported `sort` values.
- When using a cursor, bind the cursor to its corresponding filters and sort order.
- Derive tenant/user scope from the authenticated context; never trust an arbitrary `tenantId` from the query string.

## 2. Hands-on Schema

The examples use PostgreSQL. `created_at` is an absolute instant (`TIMESTAMPTZ`) and `order_id` is a unique key. These two attributes establish stable ordering.

### 2.1. Customers Table

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_name VARCHAR(160) NOT NULL,
    email VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, customer_id)
);
```

### 2.2. Orders Table

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(40) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14,2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_orders_tenant_number
        UNIQUE (tenant_id, order_number),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers(tenant_id, customer_id),
    CONSTRAINT ck_orders_status
        CHECK (status IN (
            'PENDING', 'PAID', 'PROCESSING',
            'SHIPPED', 'DELIVERED', 'CANCELLED'
        )),
    CONSTRAINT ck_orders_amount
        CHECK (total_amount >= 0)
);
```

The design uses a composite foreign key `(tenant_id, customer_id)` so an order belongs to a customer in the same tenant. Queries must still filter by tenant; foreign keys do not replace authorization.

### 2.3. Order Items Table

```sql
CREATE TABLE order_items (
    order_item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14,2) NOT NULL CHECK (unit_price >= 0)
);
```

One order can have multiple line items. This matters when filtering by product: directly joining `orders` with `order_items` can cause an order to appear multiple times.

### 2.4. Sample Data

```sql
INSERT INTO customers
    (customer_id, tenant_id, customer_name, email)
VALUES
    (101, 1, 'An Nguyen', 'an@example.test'),
    (102, 1, 'Binh Tran', 'binh@example.test'),
    (103, 1, 'Chi Le', 'chi@example.test'),
    (201, 2, 'Customer Other Tenant', 'other@example.test');

INSERT INTO orders
    (order_id, tenant_id, customer_id, order_number,
     status, total_amount, currency_code, created_at)
VALUES
    (1001, 1, 101, 'INV-2026-001', 'PAID',       250.00, 'VND', '2026-11-14 09:00:00+07'),
    (1002, 1, 102, 'INV-2026-002', 'PENDING',    120.00, 'VND', '2026-11-14 09:00:00+07'),
    (1003, 1, 101, 'INV-2026-003', 'SHIPPED',    900.00, 'VND', '2026-11-13 15:30:00+07'),
    (1004, 1, 103, 'INV-2026-004', 'CANCELLED',   75.00, 'VND', '2026-11-12 08:10:00+07'),
    (1005, 1, 102, 'INV-2026-005', 'PAID',      1250.00, 'VND', '2026-11-11 11:20:00+07'),
    (2001, 2, 201, 'INV-OTHER-001', 'PAID',      999.00, 'VND', '2026-11-14 10:00:00+07');

INSERT INTO order_items
    (order_item_id, order_id, product_id, product_name, quantity, unit_price)
VALUES
    (1, 1001, 501, 'Keyboard', 1, 250.00),
    (2, 1002, 502, 'Mouse',    2,  60.00),
    (3, 1003, 501, 'Keyboard', 2, 450.00),
    (4, 1003, 503, 'Cable',    1,  20.00),
    (5, 1005, 504, 'Monitor',  1, 1250.00);
```

Orders `1001` and `1002` share the same `created_at`. With only `ORDER BY created_at DESC`, the database has no obligation to return those two rows in the same order across executions.

## 3. Optional Filters

Users may populate only a subset of filters. There are two common ways to construct the SQL query.

### 3.1. Nullable Parameter Predicates

```sql
SELECT
    o.order_id,
    o.order_number,
    o.status,
    o.total_amount,
    o.created_at
FROM orders AS o
WHERE o.tenant_id = $1
  AND ($2 IS NULL OR o.status = $2)
  AND ($3 IS NULL OR o.customer_id = $3)
  AND ($4 IS NULL OR o.created_at >= $4)
  AND ($5 IS NULL OR o.created_at < $5)
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT $6 OFFSET $7;
```

This uses PostgreSQL positional parameters. It is concise, readable, and expresses optional filters clearly.

However, predicates like:

```sql
($2 IS NULL OR o.status = $2)
```

can make it harder for the optimizer to pick an optimal plan across all parameter combinations. Depending on the DBMS, prepared statements may use generic or custom plans; on large tables with highly selective filters, benchmark on real workloads.

### 3.2. Controlled Dynamic SQL

Another option is adding predicates only when a filter has a value:

```sql
SELECT
    o.order_id,
    o.order_number,
    o.status,
    o.total_amount,
    o.created_at
FROM orders AS o
WHERE o.tenant_id = $1
  AND o.status = $2
  AND o.created_at >= $3
  AND o.created_at < $4
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT $5 OFFSET $6;
```

If a request has no `status`, the application omits `AND o.status = ...`. Values are still bound as parameters.

Dynamic SQL **does not mean concatenating user input directly into SQL strings**. Only concatenate fixed SQL fragments controlled by code; every value must use placeholders.

### 3.3. Why Must the Tenant Filter Always Be Present?

Queries in the examples always include:

```sql
WHERE o.tenant_id = $1
```

Tenant ID must come from the authenticated principal/session. If an API allows passing an arbitrary `tenantId` and the query trusts it, a user can read another tenant's orders.

Even if `order_id` is a hard-to-guess UUID or a large integer, it does not replace authorization. Enforce permissions on every data scope.

## 4. Date/Time Filters and Timezones

Date filtering is a frequent source of bugs because columns store instants while the UI sends calendar dates.

### 4.1. Using Half-Open Intervals

To retrieve all orders in November 2026 in Vietnam time, use:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
```

This interval includes the start of the month and excludes the exact start of the next month.

### 4.2. Why Avoid BETWEEN for End Dates?

Do not write:

```sql
WHERE created_at BETWEEN
      TIMESTAMP '2026-11-01 00:00:00'
  AND TIMESTAMP '2026-11-30 23:59:59';
```

Timestamps with fractional microseconds after `23:59:59` may be missed. Varying column precisions across DBMSs also make guessing the “last second of the day” fragile.

With a half-open interval:

```sql
created_at >= start_instant
AND created_at < end_instant
```

there is no need to guess the database's finest timestamp resolution.

### 4.3. Constructing Instants from Local Dates

If the UI sends the date `2026-11-14` and the business domain interprets it in `Asia/Ho_Chi_Minh`, the application constructs:

```java
LocalDate day = LocalDate.parse("2026-11-14");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

OffsetDateTime from = day.atStartOfDay(zone).toOffsetDateTime();
OffsetDateTime to = day.plusDays(1)
    .atStartOfDay(zone)
    .toOffsetDateTime();
```

Then bind `from` and `to` to the `TIMESTAMPTZ` query. Do not rely on the default timezone of the JVM or database session.

### 4.4. Avoid Wrapping Columns in Date Functions

```sql
-- Typically unfavorable for standard indexes on created_at:
WHERE DATE(created_at) = DATE '2026-11-14'
```

Beyond performance issues, for timezone-aware timestamps the resulting date depends on which timezone converts the instant into a calendar date. Computing bounds in the business timezone and comparing the column directly is both clearer and more index-friendly.

### 4.5. Open Start and Open End Bounds

If only `createdFrom` is supplied, use:

```sql
created_at >= ?
```

If only `createdTo` is supplied, use:

```sql
created_at < ?
```

Do not silently impose an implicit default end date unknown to the user; document any defaults in the API contract.

## 5. Filtering by Status, Amount, and Keyword

### 5.1. Status

```sql
AND o.status = $2
```

If the user selects multiple statuses:

```sql
AND o.status = ANY($2::varchar[])
```

This is PostgreSQL syntax. A more portable approach generates the matching number of placeholders in `IN (?, ?, ...)` without concatenating raw values into SQL.

If the status list is empty, define explicit semantics:

- No status filter applied.
- Or empty result because the user explicitly selected “no statuses”.

Never let an empty list accidentally produce invalid SQL or drop security filters.

### 5.2. Amount Range

```sql
AND o.total_amount >= $2
AND o.total_amount < $3
```

If business rules require an inclusive upper bound, `<=` can be used. Keep UI and API consistent. For money, use `BigDecimal` in Java and `NUMERIC/DECIMAL` in the database.

### 5.3. Prefix Keyword

```sql
AND o.order_number LIKE $2
```

The application can bind `"INV-2026%"`. If users can enter literal `%` or `_` characters, escape wildcards and specify `ESCAPE` explicitly.

### 5.4. Substring Search

```sql
AND o.order_number ILIKE $2
```

`ILIKE` is a PostgreSQL extension and is not portable. MySQL, SQL Server, and Oracle have their own collations or functions. Patterns like `%keyword%` generally cannot use a standard B-tree index efficiently; consider full-text, trigram indexes, or a dedicated search service as needed.

### 5.5. Filtering Products in an Order Without Duplicating Orders

To find orders containing product `501`, you do not need to JOIN directly and then apply DISTINCT:

```sql
SELECT o.order_id, o.order_number, o.status
FROM orders AS o
WHERE o.tenant_id = $1
  AND EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.order_id
        AND i.product_id = $2
  );
```

`EXISTS` verifies at least one matching item exists, while each order appears only once.

## 6. Sorting Must Be Safe and Deterministic

Sorting is more than putting `ORDER BY` on a user-selected column. For accurate pagination, ordering must be deterministic and cannot become a SQL injection vector.

### 6.1. Do Not Bind Column Names with Placeholders

The following does not do what you expect:

```sql
SELECT *
FROM orders
ORDER BY ?;
```

Parameters represent **values**, not identifiers. Drivers typically treat `?` as a constant expression rather than substituting a column name.

### 6.2. Do Not Concatenate Sort Strings Directly from Requests

Never do this:

```java
String sql = "SELECT ... ORDER BY " + request.sort();
```

A user could send arbitrary SQL in place of a column name or sort direction. `PreparedStatement` does not protect concatenated identifiers.

### 6.3. Use a Whitelist

Java:

```java
enum OrderSort {
    CREATED_AT,
    TOTAL_AMOUNT,
    ORDER_NUMBER
}

enum SortDirection {
    ASC,
    DESC
}
```

Map enums to fixed SQL fragments:

```java
String sortExpression = switch (sort) {
    case CREATED_AT -> "o.created_at";
    case TOTAL_AMOUNT -> "o.total_amount";
    case ORDER_NUMBER -> "o.order_number";
};

String directionSql = switch (direction) {
    case ASC -> "ASC";
    case DESC -> "DESC";
};
```

Only hardcoded strings from application code enter the SQL. If parsing the sort parameter fails, return a validation error or fall back to a documented default.

### 6.4. Add a Unique Tie-Breaker

Unstable:

```sql
ORDER BY o.created_at DESC
```

More stable:

```sql
ORDER BY o.created_at DESC, o.order_id DESC
```

`created_at` may have ties, whereas `order_id` is the primary key, making the overall order deterministic within a snapshot.

When sorting by amount:

```sql
ORDER BY o.total_amount DESC, o.order_id DESC
```

When sorting by order number:

```sql
ORDER BY o.order_number ASC, o.order_id ASC
```

The tie-breaker direction must be specified. Never arbitrarily flip the tie-breaker direction between requests sharing a cursor.

### 6.5. Deterministic Order Does Not Mean Data Cannot Change

`ORDER BY created_at DESC, order_id DESC` guarantees a deterministic ordering for the dataset queried at that moment. If a new order is inserted or an order is deleted between two requests, the underlying dataset has changed. Deterministic ordering alone does not provide a consistent snapshot across multiple HTTP requests.

## 7. NULLs in ORDER BY

If a sort column is nullable, NULL placement varies across DBMSs and sort directions.

### 7.1. PostgreSQL

```sql
ORDER BY shipped_at DESC NULLS LAST, order_id DESC
```

PostgreSQL supports `NULLS FIRST`/`NULLS LAST`.

### 7.2. MySQL and SQLite

NULL ordering follows each DBMS's own semantics; for explicit behavior, use a sort expression:

```sql
ORDER BY
    CASE WHEN shipped_at IS NULL THEN 1 ELSE 0 END ASC,
    shipped_at DESC,
    order_id DESC
```

### 7.3. SQL Server

SQL Server does not support `NULLS LAST` syntax in `ORDER BY`; use an equivalent `CASE`:

```sql
ORDER BY
    CASE WHEN shipped_at IS NULL THEN 1 ELSE 0 END ASC,
    shipped_at DESC,
    order_id DESC
```

### 7.4. Cursors with Nullable Sort Keys

Keyset pagination on nullable columns is trickier because comparisons against NULL yield UNKNOWN. Whenever possible:

- Choose a `NOT NULL` sort key, such as `created_at`.
- Or encode the null-rank into both the ordering and the cursor.
- Write separate seek predicates for the NULL and non-NULL branches.

Do not write `shipped_at < ?` and expect it to automatically include NULL rows.

## 8. LIMIT/OFFSET Pagination

Offset pagination is the familiar approach, well-suited for UIs that require jumping directly to an arbitrary page number.

### 8.1. Formula

With a 0-based page index:

\[
\text{offset} = \text{page} \times \text{pageSize}
\]

For example, `page=3`, `pageSize=25`:

\[
3 \times 25 = 75
\]

The database skips the first 75 rows and returns the next 25 rows.

### 8.2. PostgreSQL

```sql
SELECT
    o.order_id,
    o.order_number,
    o.status,
    o.total_amount,
    o.created_at,
    c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.tenant_id = o.tenant_id
   AND c.customer_id = o.customer_id
WHERE o.tenant_id = $1
  AND o.deleted_at IS NULL
  AND o.status = $2
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT $3 OFFSET $4;
```

`LIMIT` is the maximum number of rows; `OFFSET` is the number of rows skipped.

### 8.3. Computing Offset Safely

Prevent integer overflow:

```java
long offset = Math.multiplyExact((long) page, pageSize);
```

Validate `page >= 0`, `pageSize >= 1`, and `pageSize <= MAX_PAGE_SIZE`. Never accept a `pageSize` of millions from clients.

### 8.4. COUNT for Total Results

```sql
SELECT COUNT(*)
FROM orders AS o
WHERE o.tenant_id = $1
  AND o.deleted_at IS NULL
  AND o.status = $2;
```

The count query must use the **exact same filter predicates** as the page query. Omit `ORDER BY`, `LIMIT`, and `OFFSET`.

### 8.5. Two Queries May Observe Different Snapshots

If the count and page select run in separate transactions/requests, data can change between them. The UI might display `total=101` while the page was read from a 102-row dataset. For standard search screens, minor drift is acceptable; if strict count-and-page consistency is required, decide on the isolation/snapshot mechanism and its cost.

## 9. Pagination Syntax Across DBMSs

| DBMS | Common Syntax |
|---|---|
| PostgreSQL | `LIMIT n OFFSET m` |
| MySQL | `LIMIT m, n` or `LIMIT n OFFSET m` |
| SQLite | `LIMIT n OFFSET m` |
| SQL Server | `ORDER BY ... OFFSET m ROWS FETCH NEXT n ROWS ONLY` |
| Oracle 12c+ | `ORDER BY ... OFFSET m ROWS FETCH NEXT n ROWS ONLY` |

### 9.1. SQL Server

```sql
SELECT
    o.order_id,
    o.order_number,
    o.status,
    o.total_amount,
    o.created_at
FROM dbo.orders AS o
WHERE o.tenant_id = @tenant_id
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC, o.order_id DESC
OFFSET @offset ROWS
FETCH NEXT @page_size ROWS ONLY;
```

SQL Server requires `ORDER BY` when using `OFFSET/FETCH`.

### 9.2. MySQL

```sql
SELECT
    o.order_id,
    o.order_number,
    o.status,
    o.total_amount,
    o.created_at
FROM orders AS o
WHERE o.tenant_id = ?
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT ? OFFSET ?;
```

Or:

```sql
LIMIT offset_value, row_count
```

In the comma-separated form, the parameter order is offset first, count second.

### 9.3. SQLite

```sql
SELECT order_id, order_number, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ? OFFSET ?;
```

### 9.4. Oracle 12c+

```sql
SELECT
    order_id,
    order_number,
    status,
    total_amount,
    created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, order_id DESC
OFFSET :offset ROWS
FETCH NEXT :page_size ROWS ONLY;
```

On older Oracle versions, patterns using `ROWNUM` or analytic `ROW_NUMBER()` are common. Do not use 12c+ syntax if deploying on an older release.

## 10. OFFSET Drift When Data Changes

Suppose descending order:

```text
Page 1 (pageSize=3)
100  99  98

Page 2
97   96  95
```

A user reads Page 1. Before requesting Page 2, a new order `101` is created at the top:

```text
New order:
101 100 99 98 97 96 95
```

Querying Page 2 with `OFFSET 3` returns:

```text
98 97 96
```

Order `98` is duplicated because its positional offset shifted.

If a row before the offset is deleted, the next page can skip a row. Therefore:

- Stable `ORDER BY` resolves ties/nondeterminism within a single snapshot.
- `OFFSET` remains sensitive to inserts, deletes, and updates occurring before the offset position across requests.
- For frequently changing tables and deep pagination, keyset pagination is generally more suitable.

## 11. Keyset Pagination (Seek Pagination)

Keyset pagination uses the **values of the last row on the current page** as a bookmark to locate subsequent rows, instead of counting rows to skip.

Suppose the ordering is:

```sql
ORDER BY created_at DESC, order_id DESC
```

First page:

```sql
SELECT
    order_id, order_number, status, created_at
FROM orders
WHERE tenant_id = $1
  AND deleted_at IS NULL
ORDER BY created_at DESC, order_id DESC
LIMIT $2;
```

Suppose the last row on the page has:

```text
created_at = 2026-11-14 09:00:00+07
order_id   = 1001
```

### 11.1. Predicate for the Next Page

Because the order is descending, subsequent rows must be **smaller** than the cursor key pair:

```sql
SELECT
    order_id, order_number, status, created_at
FROM orders
WHERE tenant_id = $1
  AND deleted_at IS NULL
  AND (
      created_at < $2
      OR (
          created_at = $2
          AND order_id < $3
      )
  )
ORDER BY created_at DESC, order_id DESC
LIMIT $4;
```

This is a lexicographic condition across the two sort columns.

### 11.2. Why Must order_id Be Included?

Two orders can share the exact same `created_at`. If the cursor stores only the timestamp, the predicate:

```sql
created_at < $cursor_created_at
```

would skip other orders sharing that timestamp that appeared after the last row on the page. Adding `order_id` as a tie-breaker establishes an exact boundary:

```sql
created_at < cursor_time
OR (created_at = cursor_time AND order_id < cursor_id)
```

### 11.3. Row-Value Comparison in PostgreSQL

For non-NULL columns sharing the same descending direction, PostgreSQL allows a concise form:

```sql
AND (created_at, order_id) < ($2, $3)
```

This is equivalent to left-to-right tuple comparison. The explicit `OR` form is easier to port and explain across multiple DBMSs.

### 11.4. First Page Has No Cursor

Do not add a seek predicate on the first page. Never use dummy cursors such as a 1970 timestamp or ID 0, as they may inadvertently filter out valid data.

### 11.5. Fetching One Extra Row to Detect hasNext

If page size is 25, fetch 26 rows:

```sql
LIMIT 26
```

If 26 rows are returned:

- Return the first 25 rows.
- `hasNext = true`.
- Build the next cursor from row 25, i.e., the last row **returned**.

If at most 25 rows are returned:

- Return all of them.
- `hasNext = false`.

Never build the cursor from the discarded 26th row; doing so would skip that row on the next page.

## 12. Keyset with Ascending Order and Multiple Columns

For:

```sql
ORDER BY created_at ASC, order_id ASC
```

the next-page predicate flips to:

```sql
created_at > $cursor_time
OR (
    created_at = $cursor_time
    AND order_id > $cursor_id
)
```

For mixed sort directions:

```sql
ORDER BY total_amount DESC, created_at ASC, order_id ASC
```

the next-page predicate must reflect each column's direction:

```sql
total_amount < $amount
OR (
    total_amount = $amount
    AND created_at > $created_at
)
OR (
    total_amount = $amount
    AND created_at = $created_at
    AND order_id > $order_id
)
```

Every preceding column must equal the cursor value before comparing the next column. Descending columns use `<`; ascending columns use `>`.

### 12.1. Avoid Building Cursor Predicates from User Strings

The application should construct predicates from a whitelisted sort enum. Never accept arbitrary `ASC`/`DESC` strings from tokens or query parameters and concatenate them directly.

### 12.2. Cursors Must Retain All Sort Keys

If sorting by three columns, the cursor needs the values of all three columns. Do not store only the ID if the ID alone does not reflect the active sort order.

## 13. Keyset When the Sort Key Is Nullable

Suppose you want:

```sql
ORDER BY shipped_at DESC NULLS LAST, order_id DESC
```

The ordering splits into two groups:

1. Rows with non-NULL `shipped_at`, descending.
2. Rows with `shipped_at IS NULL`, descending by `order_id`.

The cursor must track which group it is currently in.

### 13.1. Cursor in the Non-NULL Timestamp Group

The next page includes:

- Rows with `shipped_at` smaller than the cursor timestamp.
- Rows with equal timestamp and smaller ID.
- All NULL rows, due to NULLS LAST.

```sql
WHERE
    shipped_at < $cursor_time
    OR (shipped_at = $cursor_time AND order_id < $cursor_id)
    OR shipped_at IS NULL
```

### 13.2. Cursor Already in the NULL Group

Only remaining NULL rows with smaller IDs qualify:

```sql
WHERE shipped_at IS NULL
  AND order_id < $cursor_id
```

### 13.3. Recommendation

If an API needs simple cursors, prefer a `NOT NULL` sort key like `created_at`. If sorting a nullable column is required, define null ordering explicitly, implement both predicate branches, and test both thoroughly.

## 14. Offset vs. Keyset: Choosing Based on Requirements

| Criterion | LIMIT/OFFSET | Keyset/cursor |
|---|---|---|
| Jump straight to page 50 | Easy | Unnatural; requires sequential traversal or landmarks |
| Deep pages | Can be slow due to skipping many rows | Typically efficient with matching index |
| Inserts before current position | Can cause duplicates/skips | Far less boundary drift |
| Requires deterministic order | Yes | Yes |
| Requires stable sort keys | Recommended | Critical |
| Displaying total page count | Easy with COUNT | Often unnecessary or expensive |
| “Load more” API | Usable | Ideal fit |
| Strict snapshot reporting | Needs separate snapshot | Needs separate snapshot |

### 14.1. Choose OFFSET When

- Table size is moderate.
- Users need to jump to arbitrary page numbers.
- Users mostly view early pages.
- Data changes infrequently during a search session.
- Total pages and total count are required.

### 14.2. Choose Keyset When

- Tables are large and pagination goes deep.
- Building infinite scroll or “Load more” UIs.
- Sort keys are deterministic and stable.
- Avoiding the cost of skipping many rows is critical.
- Users primarily step sequentially from page to page.

### 14.3. Supporting Both

An API can use offset pagination for admin screens that require jump-to-page, while using cursor pagination for mobile feeds or long order histories. There is no need to force every endpoint into one pagination style.

## 15. Stable Pagination Does Not Equal Cross-Request Snapshots

This is an important distinction to grasp.

### 15.1. Deterministic Order

```sql
ORDER BY created_at DESC, order_id DESC
```

Every row has a deterministic position when querying a single snapshot.

### 15.2. Stable Page Boundary

A keyset cursor anchors boundaries using the last row's sort keys. New inserts ahead of the cursor do not push existing rows onto different pages the way `OFFSET` does.

### 15.3. Snapshot Consistency

If an existing order's `created_at` or `total_amount` (the active sort column) is updated between requests, that row can move across the cursor boundary. Keyset pagination cannot prevent movement if the sort key itself mutates.

To guarantee an exact snapshot across multiple pages, another mechanism is needed:

- Holding a transaction/snapshot open for the duration of reading (usually unsuitable for multi-minute HTTP sessions).
- Snapshot/as-of queries if supported by the DBMS and designed into the system.
- Materializing the result ID list at the start of pagination.
- Using immutable data and cursors on creation keys if business semantics permit.

### 15.4. Use Immutable Sort Keys

For order history, `created_at` and `order_id` change far less often than `updated_at`, `status`, or `total_amount`. If the goal is browsing orders by creation time, use:

```sql
ORDER BY created_at DESC, order_id DESC
```

rather than sorting on frequently updated columns.

### 15.5. Do Not Hold Transactions Open Across User Think Time

Keeping a database transaction open while a user reads a page, thinks, or clicks Next ties up connections, snapshots, and resources. For standard web UIs, use keyset/cursor pagination or materialized snapshots when necessary, instead of spanning transactions across multiple HTTP requests.

## 16. JOINs and the Risk of Duplicating Orders

To display customer info alongside orders, joining `customers` is a many-orders-to-one-customer relationship:

```sql
SELECT
    o.order_id,
    o.order_number,
    c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id;
```

Each order matches at most one customer via a unique key, so no duplication occurs.

Conversely:

```sql
SELECT o.order_id, i.product_id
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id;
```

each order can appear multiple times because it has multiple items.

### 16.1. Why Can LIMIT After a JOIN Be Wrong?

If an order has 10 items, it occupies 10 rows in the joined set. `LIMIT 25` might represent only a handful of orders rather than 25 orders.

### 16.2. Use EXISTS When Filtering Only by Items

```sql
SELECT
    o.order_id,
    o.order_number,
    o.status,
    o.created_at
FROM orders AS o
WHERE o.tenant_id = $1
  AND EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.order_id
        AND i.product_id = $2
  )
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT $3;
```

### 16.3. Pre-Aggregate Items Before Joining

If you need to display the item count:

```sql
SELECT
    o.order_id,
    o.order_number,
    item_summary.item_count
FROM orders AS o
LEFT JOIN (
    SELECT order_id, COUNT(*) AS item_count
    FROM order_items
    GROUP BY order_id
) AS item_summary
    ON item_summary.order_id = o.order_id
WHERE o.tenant_id = $1
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT $2;
```

The subquery returns at most one row per order, preventing fan-out duplication.

### 16.4. Counting Orders Accurately

If a one-to-many JOIN is unavoidable, you can use:

```sql
COUNT(DISTINCT o.order_id)
```

but it is cleaner to filter with `EXISTS` or count directly from orders before joining details. `DISTINCT` can be expensive and mask a query design flaw.

## 17. Count, hasNext, and Total Pages

A search page typically needs:

- `items`: the orders on the page.
- `pageSize`.
- `hasNext`.
- Optionally `totalElements` and `totalPages`.

### 17.1. Count with Matching Filters

```sql
SELECT COUNT(*)
FROM orders AS o
WHERE o.tenant_id = $1
  AND o.deleted_at IS NULL
  AND ($2 IS NULL OR o.status = $2)
  AND ($3 IS NULL OR o.customer_id = $3)
  AND ($4 IS NULL OR o.created_at >= $4)
  AND ($5 IS NULL OR o.created_at < $5);
```

Do not include `ORDER BY`, `LIMIT`, or `OFFSET` in the count query.

### 17.2. Count and Page Queries Must Share Identical Semantics

If the page query filters products with `EXISTS`, the count query must apply the exact same `EXISTS`. If one query enforces the tenant filter and the other omits it, displayed totals could leak counts of another tenant's data.

### 17.3. COUNT(DISTINCT) When Joining Multiple Rows

```sql
SELECT COUNT(DISTINCT o.order_id)
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = $1
  AND i.product_id = $2;
```

### 17.4. Is `COUNT(*) OVER()` Convenient?

PostgreSQL:

```sql
SELECT
    o.order_id,
    o.order_number,
    COUNT(*) OVER() AS total_count
FROM orders AS o
WHERE o.tenant_id = $1
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT $2 OFFSET $3;
```

Advantage: the count and page rows are computed in the same statement/snapshot. Drawbacks:

- The database still has to compute the total matching rows, which can be expensive.
- If the page returns zero rows, there is no row carrying `total_count`.
- It does not resolve JOIN fan-out by itself.

### 17.5. Not Every Screen Needs a Total Count

With keyset pagination, fetching `pageSize + 1` rows to compute `hasNext` is often enough. Avoid running an expensive `COUNT(*)` solely to display total pages if the product does not require it.

## 18. Keyset Cursors and API Tokens

Clients should not send arbitrary cursor strings that the server blindly trusts. A cursor might contain:

```json
{
  "version": 1,
  "sort": "createdAtDesc",
  "createdAt": "2026-11-14T09:00:00.123456+07:00",
  "orderId": 1001,
  "filterHash": "..."
}
```

This is an illustrative payload, not a token format to expose verbatim.

### 18.1. What Should a Cursor Contain?

- Format version for future upgrades.
- Whitelisted sort name.
- All sort keys of the last returned row.
- Sort/tie-breaker direction.
- Filter fingerprint if the cursor is valid only for the same filters.
- Optionally a snapshot/as-of marker if the architecture supports it.

Tenant and access rights must still come from the server-side authenticated principal—never trust a tenant inside the token.

### 18.2. Signing Tokens

If a client can tamper with a cursor, it could jump to arbitrary boundaries or alter filters. A common approach:

1. Serialize the payload.
2. Base64URL encode it.
3. Compute an HMAC with a server secret.
4. Return `payload.signature`.
5. On receipt, verify the signature using constant-time comparison.
6. Validate version, sort, filter fingerprint, and data types.

HMAC detects tampering, though it does not encrypt the payload. If the cursor contains sensitive data, use server-side opaque tokens or authenticated encryption.

### 18.3. Never Embed SQL in Cursors

Cursors must carry only structured data and defined metadata—never ORDER BY clauses, table names, or SQL expressions that a client might alter.

### 18.4. Filter Changes Invalidate Old Cursors

If page 1 filters `status=PAID` and on the next request the client changes to `status=PENDING` while reusing the old cursor, the boundary no longer applies to the same dataset. Compare the filter hash and reject mismatched cursors.

## 19. Index Design for Order Search

A typical query:

```sql
WHERE tenant_id = ?
  AND deleted_at IS NULL
  AND status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 25;
```

Consider the index:

```sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
```

### 19.1. Why Do tenant and status Come First?

Equality predicates are generally placed ahead of sort keys in a composite B-tree index so the database narrows down to the matching tenant and status, then scans in timestamp/ID order.

### 19.2. When status Is Optional

A query without `status` may not efficiently leverage an index starting with `(tenant_id, status, ...)` to satisfy `ORDER BY created_at`. Consider a separate index:

```sql
CREATE INDEX idx_orders_tenant_created
ON orders (
    tenant_id,
    created_at DESC,
    order_id DESC
);
```

Do not mechanically create every index combination. Choose based on query frequency, cardinality, selectivity, and write overhead.

### 19.3. Partial Index for Non-Deleted Orders

PostgreSQL:

```sql
CREATE INDEX idx_orders_active_tenant_created
ON orders (tenant_id, created_at DESC, order_id DESC)
WHERE deleted_at IS NULL;
```

If most queries filter `deleted_at IS NULL`, a partial index can be smaller than a full index. Other DBMSs offer filtered/partial indexes with their own syntax and restrictions.

### 19.4. Index by Customer

```sql
CREATE INDEX idx_orders_tenant_customer_created
ON orders (
    tenant_id,
    customer_id,
    created_at DESC,
    order_id DESC
);
```

Useful when queries routinely filter by tenant and customer and sort by creation time.

### 19.5. Index for order_items

```sql
CREATE INDEX idx_order_items_product_order
ON order_items (product_id, order_id);
```

Can accelerate `EXISTS` lookups by `product_id` and order linkage. If queries mostly start from an order and inspect items, the index column order may need to be `(order_id, product_id)`.

### 19.6. Sorting by Different Columns

If users can sort by `total_amount`, the index `(tenant_id, created_at, order_id)` cannot satisfy:

```sql
ORDER BY total_amount DESC, order_id DESC
```

A dedicated index may be required:

```sql
CREATE INDEX idx_orders_tenant_amount
ON orders (tenant_id, total_amount DESC, order_id DESC);
```

Create it only when the workload demonstrates a need. Every index adds INSERT/UPDATE/DELETE overhead and storage cost.

## 20. Inspecting Execution Plans

PostgreSQL:

```sql
EXPLAIN
SELECT
    order_id, order_number, status, total_amount, created_at
FROM orders
WHERE tenant_id = 1
  AND deleted_at IS NULL
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 25;
```

In a test environment, you can run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...;
```

`ANALYZE` actually executes the query. While safer for SELECTs than DML, it still consumes resources; avoid running it carelessly on production during peak hours.

Observe:

- Is an appropriate index scan used?
- Is there an expensive sort over thousands/millions of rows?
- How many rows are filtered out?
- Do estimated rows diverge sharply from actual rows?
- Does a large OFFSET scan a huge number of rows?
- Does a JOIN multiply rows before LIMIT?

SQL Server uses Actual/Estimated Execution Plans and IO/time statistics; MySQL uses `EXPLAIN`/`EXPLAIN ANALYZE` depending on version; SQLite uses `EXPLAIN QUERY PLAN`; Oracle uses execution plans and runtime statistics.

## 21. Implementing Dynamic Filters in JDBC

The example below uses Java JDBC and PostgreSQL. Goals:

- Tenant is always required.
- Add predicates only for populated filters.
- Bind all user values.
- Pick sort columns exclusively from a whitelisted enum.
- Always include the `order_id` tie-breaker.
- Enforce bounds on page size and offset.

### 21.1. Filter Model

```java
import java.math.BigDecimal;
import java.time.OffsetDateTime;

public record OrderSearchFilter(
    String status,
    Long customerId,
    OffsetDateTime createdFrom,
    OffsetDateTime createdTo,
    BigDecimal minAmount,
    BigDecimal maxAmount,
    String orderNumberPrefix
) {}
```

### 21.2. Sort Enums

```java
public enum OrderSort {
    CREATED_AT,
    TOTAL_AMOUNT,
    ORDER_NUMBER
}

public enum SortDirection {
    ASC,
    DESC
}
```

### 21.3. Query Builder

```java
import java.util.ArrayList;
import java.util.List;

public record SqlQuery(String sql, List<Object> parameters) {}

public static SqlQuery buildOrderSearch(
        long tenantId,
        OrderSearchFilter filter,
        OrderSort sort,
        SortDirection direction,
        int pageSize,
        long offset) {

    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid pageSize");
    }
    if (offset < 0) {
        throw new IllegalArgumentException("Invalid offset");
    }

    StringBuilder sql = new StringBuilder("""
        SELECT
            o.order_id,
            o.order_number,
            o.status,
            o.total_amount,
            o.currency_code,
            o.created_at,
            c.customer_name
        FROM orders AS o
        JOIN customers AS c
          ON c.tenant_id = o.tenant_id
         AND c.customer_id = o.customer_id
        WHERE o.tenant_id = ?
          AND o.deleted_at IS NULL
        """);

    List<Object> parameters = new ArrayList<>();
    parameters.add(tenantId);

    if (filter.status() != null && !filter.status().isBlank()) {
        sql.append(" AND o.status = ?");
        parameters.add(filter.status());
    }

    if (filter.customerId() != null) {
        sql.append(" AND o.customer_id = ?");
        parameters.add(filter.customerId());
    }

    if (filter.createdFrom() != null) {
        sql.append(" AND o.created_at >= ?");
        parameters.add(filter.createdFrom());
    }

    if (filter.createdTo() != null) {
        sql.append(" AND o.created_at < ?");
        parameters.add(filter.createdTo());
    }

    if (filter.minAmount() != null) {
        sql.append(" AND o.total_amount >= ?");
        parameters.add(filter.minAmount());
    }

    if (filter.maxAmount() != null) {
        sql.append(" AND o.total_amount <= ?");
        parameters.add(filter.maxAmount());
    }

    if (filter.orderNumberPrefix() != null
            && !filter.orderNumberPrefix().isBlank()) {
        sql.append(" AND o.order_number LIKE ? ESCAPE '!' ");
        parameters.add(escapeLike(filter.orderNumberPrefix()) + "%");
    }

    String sortColumn = switch (sort) {
        case CREATED_AT -> "o.created_at";
        case TOTAL_AMOUNT -> "o.total_amount";
        case ORDER_NUMBER -> "o.order_number";
    };

    String sortDirection = switch (direction) {
        case ASC -> "ASC";
        case DESC -> "DESC";
    };

    String tieDirection = sortDirection;

    sql.append(" ORDER BY ")
       .append(sortColumn).append(" ")
       .append(sortDirection)
       .append(", o.order_id ")
       .append(tieDirection)
       .append(" LIMIT ? OFFSET ?");

    parameters.add(pageSize);
    parameters.add(offset);

    return new SqlQuery(sql.toString(), List.copyOf(parameters));
}

private static String escapeLike(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}
```

The `LIKE` clause above requires declaring the matching escape character in SQL:

```sql
AND o.order_number LIKE ? ESCAPE '!'
```

The example uses `!` as the escape character to avoid differences in backslash handling across languages and SQL configurations. The helper must escape `!` itself first, before escaping `%` and `_`.

In this example, the tie-breaker uses the same direction as the primary sort column. This contract must stay consistent with the keyset predicate if switching to cursor pagination.

### 21.4. Binding Parameters

```java
try (PreparedStatement statement =
        connection.prepareStatement(query.sql())) {

    for (int i = 0; i < query.parameters().size(); i++) {
        statement.setObject(i + 1, query.parameters().get(i));
    }

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long orderId = result.getLong("order_id");
            String orderNumber = result.getString("order_number");
            String status = result.getString("status");
            BigDecimal total = result.getBigDecimal("total_amount");
            OffsetDateTime createdAt =
                result.getObject("created_at", OffsetDateTime.class);
        }
    }
}
```

`setObject` works across many JDBC 4.2 types, though exact mappings depend on the driver. Typed setters (`setLong`, `setBigDecimal`, `setObject` with explicit SQL type) can be used for tighter control.

### 21.5. Validating Filter Ranges

Before querying:

```java
if (filter.createdFrom() != null
        && filter.createdTo() != null
        && !filter.createdFrom().isBefore(filter.createdTo())) {
    throw new IllegalArgumentException(
        "createdFrom must be earlier than createdTo"
    );
}

if (filter.minAmount() != null
        && filter.maxAmount() != null
        && filter.minAmount().compareTo(filter.maxAmount()) > 0) {
    throw new IllegalArgumentException(
        "minAmount must not exceed maxAmount"
    );
}
```

This validation improves API feedback. The database still needs proper constraints and query predicates.

## 22. JDBC Keyset Pagination

Keyset example ordered by `created_at DESC, order_id DESC`.

### 22.1. Next-Page SQL

```sql
SELECT
    o.order_id,
    o.order_number,
    o.status,
    o.total_amount,
    o.created_at
FROM orders AS o
WHERE o.tenant_id = ?
  AND o.deleted_at IS NULL
  AND (
      o.created_at < ?
      OR (
          o.created_at = ?
          AND o.order_id < ?
      )
  )
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT ?;
```

Cursor parameters:

1. `tenantId`.
2. `lastCreatedAt`.
3. `lastCreatedAt` a second time.
4. `lastOrderId`.
5. `pageSize + 1`.

### 22.2. Java Skeleton

```java
public record OrderCursor(
    OffsetDateTime createdAt,
    long orderId
) {}

public record OrderPage<T>(
    List<T> items,
    boolean hasNext,
    OrderCursor nextCursor
) {}
```

After reading rows:

```java
int fetchSize = pageSize + 1;
List<OrderRow> rows = executeKeysetQuery(fetchSize, cursor);

boolean hasNext = rows.size() > pageSize;

if (hasNext) {
    rows.remove(rows.size() - 1); // Remove extra row.
}

OrderCursor nextCursor = rows.isEmpty()
    ? null
    : new OrderCursor(
        rows.get(rows.size() - 1).createdAt(),
        rows.get(rows.size() - 1).orderId()
    );
```

The next cursor is built from the last row **returned**, not from the discarded extra row.

### 22.3. Preserving Timestamp Precision

PostgreSQL timestamps typically store microsecond precision. Do not construct a cursor from a display-formatted timestamp truncated to seconds or milliseconds if the stored value carries microseconds. Use the full-precision value retrieved from `ResultSet` when re-binding.

### 22.4. Validating Filters/Sort Against the Cursor

If a cursor was generated for:

```text
status=PAID
sort=createdAt,desc
tenant=1
```

then the next request must maintain the same filter and sort. If the client changes `status=PENDING`, the server should reject the stale cursor or start a fresh query from page one.

## 23. API Response and Cursor Contract

An offset response might look like:

```json
{
  "items": [],
  "page": 0,
  "pageSize": 25,
  "totalElements": 138,
  "totalPages": 6,
  "hasNext": true
}
```

A cursor response might look like:

```json
{
  "items": [],
  "hasNext": true,
  "nextCursor": "opaque-signed-token"
}
```

### 23.1. Do Not Send Both page and cursor

Offset and keyset serve different use cases. An API can expose separate endpoints/contracts or a `paginationMode` parameter, but avoid mixing `page=20` with a cursor whose combined semantics are unclear.

### 23.2. Server-Side Page Size Cap

Example:

```java
int effectiveSize = Math.min(Math.max(requestedSize, 1), 100);
```

If a request passes 0 or a negative number, returning a validation error is often preferable to silently clamping; the key is an explicit contract.

### 23.3. A Cursor Is Not an Authorization Token

A valid cursor only encodes the next position in a query. Every request must still:

- Authenticate the user.
- Check permissions.
- Derive tenant scope from the server-side principal.
- Re-apply all security filters.

Never allow tenant A's cursor to read tenant B's data.

## 24. Running Count and Page Queries in the Same Transaction

If the product requires `totalElements` to match the exact same snapshot as the page rows within a single request, you can execute both count and page queries under an appropriate transaction isolation level.

PostgreSQL:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM orders
WHERE tenant_id = 1
  AND deleted_at IS NULL;

SELECT order_id, order_number, created_at
FROM orders
WHERE tenant_id = 1
  AND deleted_at IS NULL
ORDER BY created_at DESC, order_id DESC
LIMIT 25 OFFSET 0;

COMMIT;
```

Under PostgreSQL semantics, both statements inside a `REPEATABLE READ` transaction observe the same snapshot. However, this only holds the snapshot for a single request; it does not span across to a subsequent Page 2 request.

### 24.1. Snapshot Cost

Long-running read transactions hold snapshots open, hindering vacuum from reclaiming old row versions and tying up connections. Never leave a transaction open while returning a response to the user and waiting for them to click Next.

### 24.2. When Strict Consistency Is Not Needed

For standard admin screens, you can:

- Run the count separately.
- Run the page query separately.
- Accept minor shifts in total count as new data arrives.
- Compute `hasNext` via `pageSize+1`.

Let product requirements dictate consistency levels rather than defaulting to the highest isolation level.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `ORDER BY created_at` without tie-breaker | Ordering of tied timestamps is nondeterministic | Add a unique key |
| Taking ORDER BY straight from request | SQL injection | Whitelist enum/identifiers |
| Using `ORDER BY ?` to bind column names | Sorts by constant/unexpected behavior | Pick fixed SQL fragments |
| Unbounded OFFSET | Deep pages become very slow | Page size cap, keyset |
| Unvalidated page/pageSize | Integer overflow or huge requests | Validate and use `Math.multiplyExact` |
| Using BETWEEN with 23:59:59 | Misses fractional seconds | Half-open range `[from,to)` |
| Wrapping timestamp column in DATE() | Hurts index usage, depends on zone | Bind two instants |
| Relying on implicit JVM timezone | Results vary across environments | Explicit business timezone |
| Joining order_items before LIMIT | One order repeats, fewer orders per page | Use EXISTS or pre-aggregate |
| `COUNT(*)` after one-to-many JOIN | Counts items instead of orders | Use EXISTS or COUNT DISTINCT |
| Count query missing tenant/filters | Wrong totals or data leak | Share predicate builder |
| Cursor storing only timestamp | Skips rows sharing timestamps | Store timestamp + unique ID |
| Cursor built from rounded values | Boundary mismatch | Keep full DB precision |
| Keyset sorting on mutable columns | Rows shift across cursor | Use immutable sort keys when possible |
| Treating keyset as a snapshot | Updates/deletes still cause drift | Snapshot/as-of/materialized IDs if needed |
| Cursor unbound to filters | Next page queries different dataset | Include filter fingerprint |
| Trusting tenant inside cursor/request | Cross-tenant data access | Derive tenant from principal |
| Nullable sort without defined NULL order | Cursor duplicates/skips rows | NULLS FIRST/LAST and split predicates |
| Taking cursor from extra `pageSize+1` row | Skips a row on next page | Build cursor from last returned row |
| Always running `COUNT(*)` for feeds | Unnecessary cost | Derive `hasNext` from extra fetched row |
| Creating too many composite indexes | Slows INSERT/UPDATE, wastes disk | Index based on actual workload |
| Running EXPLAIN ANALYZE DML in prod | Actually mutates data | Use test env or controlled rollback |
| Holding transaction open across UI clicks | Ties up connections/snapshots | Stateless/cursor pagination |

## 26. Practice Exercises

These exercises use the `customers`, `orders`, and `order_items` schema from Section 2. The primary SQL dialect is PostgreSQL unless another DBMS is stated.

### Exercise 1 — Basic Filter

Write a query retrieving orders for tenant `1`, not soft-deleted, with status `PAID`.

### Exercise 2 — Optional Filters

Write a PostgreSQL query with optional `status` and `customer_id` filters, where NULL disables the filter.

### Exercise 3 — Date Range

Write a predicate fetching all orders on 14/11/2026 in `Asia/Ho_Chi_Minh` using a half-open interval. Why avoid `23:59:59`?

### Exercise 4 — Amount Range

Filter orders with `total_amount` from 100 inclusive to 500 exclusive.

### Exercise 5 — Deterministic Sorting

Write an `ORDER BY` clause for newest orders first. Why must `order_id` be included?

### Exercise 6 — Sort Whitelist

A user sends `sort=totalAmount,desc`. Describe how to map it safely to SQL and explain why `ORDER BY ?` does not substitute column names.

### Exercise 7 — OFFSET

Given `page=4`, `pageSize=25`, compute the offset. Write the PostgreSQL query to fetch that page.

### Exercise 8 — SQL Server Pagination

Write SQL Server syntax to fetch 25 rows starting from offset 50, with deterministic ordering.

### Exercise 9 — MySQL Pagination

Write two equivalent LIMIT forms for offset 50, row count 25.

### Exercise 10 — Descending Keyset

Given `ORDER BY created_at DESC, order_id DESC` and cursor `(created_at=..., order_id=1002)`, write the predicate for the next page.

### Exercise 11 — Ascending Keyset

Write the next-page predicate for `ORDER BY created_at ASC, order_id ASC`.

### Exercise 12 — Tied Timestamps

Two orders share a timestamp. Why can a timestamp-only cursor skip an order? How do you add a tie-breaker?

### Exercise 13 — Page Size + 1

With page size 25, how many rows should the query fetch to detect `hasNext`? Which row supplies the cursor?

### Exercise 14 — OFFSET Drift

Page 1 fetches 3 rows. A new row is inserted at the top before Page 2 is requested with OFFSET 3. What can happen?

### Exercise 15 — Keyset and Concurrent Updates

Does keyset guarantee a strict snapshot if `created_at`/sort keys can be updated? Name solutions when a strict snapshot is required.

### Exercise 16 — One-to-Many JOIN

An order has 5 items. Why can joining `orders` with `order_items` before LIMIT result in fewer orders per page than expected?

### Exercise 17 — EXISTS

Write a query fetching orders of tenant 1 containing product `501`, with each order appearing only once.

### Exercise 18 — COUNT

Why can `COUNT(*)` on a JOIN of `orders` and `order_items` miscount orders? Write the fix.

### Exercise 19 — NULL Ordering

Write `shipped_at DESC NULLS LAST, order_id DESC` for SQL Server without using `NULLS LAST` syntax.

### Exercise 20 — Nullable Cursor

If the cursor is already inside the `shipped_at IS NULL` group under NULLS LAST ordering, what condition does the next-page predicate need?

### Exercise 21 — Indexing

Propose a PostgreSQL index for a query filtering tenant/status, soft-delete, and sorting by created_at/order_id.

### Exercise 22 — Optional Status Filter

Why might `(tenant_id, status, created_at, order_id)` not be optimal for a query without a status filter? Propose a companion index.

### Exercise 23 — Cursor Token

Name at least five components a cursor token should include and how to prevent client tampering.

### Exercise 24 — JDBC

Write a `PreparedStatement` skeleton for a query with tenant + status + pageSize + offset. Why must sort fragments not be bound as values?

### Exercise 25 — Consistency

An API requires `totalElements` from the exact same snapshot as the page rows within one request. Propose a PostgreSQL transaction/isolation setting and state its cost.

<details>
<summary>Answer Hints and Solutions</summary>

**Exercise 1:**

```sql
SELECT order_id, order_number, status, total_amount, created_at
FROM orders
WHERE tenant_id = 1
  AND deleted_at IS NULL
  AND status = 'PAID';
```

**Exercise 2:**

```sql
SELECT *
FROM orders
WHERE tenant_id = $1
  AND deleted_at IS NULL
  AND ($2 IS NULL OR status = $2)
  AND ($3 IS NULL OR customer_id = $3);
```

**Exercise 3:**

```sql
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
```

A half-open interval captures all fractional seconds before the start of the next day without needing to guess precision.

**Exercise 4:**

```sql
WHERE total_amount >= 100
  AND total_amount < 500
```

**Exercise 5:**

```sql
ORDER BY created_at DESC, order_id DESC
```

Timestamps can tie; the primary key provides a unique secondary ordering.

**Exercise 6:** Map enum `TOTAL_AMOUNT` to the fixed string `"o.total_amount"` and enum `DESC` to `"DESC"`. `?` binds values only, not identifiers.

**Exercise 7:** Offset `4 * 25 = 100`.

```sql
SELECT *
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC, order_id DESC
LIMIT 25 OFFSET 100;
```

**Exercise 8 — SQL Server:**

```sql
SELECT *
FROM dbo.orders
WHERE tenant_id = @tenant_id
ORDER BY created_at DESC, order_id DESC
OFFSET 50 ROWS FETCH NEXT 25 ROWS ONLY;
```

**Exercise 9 — MySQL:**

```sql
LIMIT 50, 25
```

or:

```sql
LIMIT 25 OFFSET 50
```

**Exercise 10:**

```sql
created_at < $cursor_time
OR (created_at = $cursor_time AND order_id < $cursor_id)
```

**Exercise 11:**

```sql
created_at > $cursor_time
OR (created_at = $cursor_time AND order_id > $cursor_id)
```

**Exercise 12:** Rows with identical timestamps cannot be distinguished by cursor time alone; add `order_id` as a tie-breaker and store both values in the cursor.

**Exercise 13:** Fetch 26 rows. If 26 return, return 25 and set `hasNext=true`; build the cursor from the 25th returned row, not the 26th row.

**Exercise 14:** The new row shifts existing rows down by one slot; OFFSET 3 may return the last row of Page 1 again, causing a duplicate.

**Exercise 15:** No. If a sort key mutates, the row can move past the cursor. Use immutable sort keys, snapshot/as-of queries, or materialize the ID set when cross-page snapshots are required.

**Exercise 16:** One order produces 5 joined rows and consumes 5 LIMIT slots. The page may contain fewer than 25 distinct orders. Use `EXISTS` or aggregate before joining.

**Exercise 17:**

```sql
SELECT o.order_id, o.order_number, o.status
FROM orders o
WHERE o.tenant_id = 1
  AND EXISTS (
      SELECT 1
      FROM order_items i
      WHERE i.order_id = o.order_id
        AND i.product_id = 501
  )
ORDER BY o.created_at DESC, o.order_id DESC;
```

**Exercise 18:** Each item creates a joined row. Use `COUNT(DISTINCT o.order_id)` or `EXISTS` to count directly against `orders`.

**Exercise 19 — SQL Server:**

```sql
ORDER BY
    CASE WHEN shipped_at IS NULL THEN 1 ELSE 0 END ASC,
    shipped_at DESC,
    order_id DESC
```

**Exercise 20:**

```sql
WHERE shipped_at IS NULL
  AND order_id < $cursor_id
```

Since we are already in the NULLS LAST group, subsequent rows are only NULL rows with smaller IDs.

**Exercise 21:**

```sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC, order_id DESC)
WHERE deleted_at IS NULL;
```

This is one candidate; verify with execution plans and actual workloads.

**Exercise 22:** When `status` is not filtered, an index with `status` in the middle cannot directly deliver global `created_at` order for the tenant. You may need:

```sql
CREATE INDEX idx_orders_tenant_created
ON orders (tenant_id, created_at DESC, order_id DESC)
WHERE deleted_at IS NULL;
```

**Exercise 23:** Version, full sort keys, sort direction, filter fingerprint, tie-breaker; sign with HMAC or use server-side opaque tokens to detect tampering.

**Exercise 24:**

```java
String sql = """
    SELECT order_id, order_number, status, created_at
    FROM orders
    WHERE tenant_id = ?
      AND status = ?
      AND deleted_at IS NULL
    ORDER BY created_at DESC, order_id DESC
    LIMIT ? OFFSET ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setString(2, status);
    ps.setInt(3, pageSize);
    ps.setLong(4, offset);
}
```

Sort fragments are identifiers/directions, not values; select them from a whitelist.

**Exercise 25:** Execute count and page queries in a `REPEATABLE READ` transaction on PostgreSQL so they share a snapshot. The cost is holding snapshots/connections longer and potentially impeding vacuum if transactions linger; keep them scoped to short requests.

</details>

## 27. Implementation Checklist

Before shipping order search to production, verify:

1. **Data scope:** tenant/user scope is always present and derived from the authenticated principal.
2. **Filters:** all values are bound via PreparedStatement; optional filters have explicit semantics.
3. **Date/time:** use instants and `[from,to)` ranges; business timezone is specified.
4. **Sort:** column names and sort directions are whitelisted.
5. **Ordering:** a unique tie-breaker is always included.
6. **Pagination:** choose OFFSET or keyset per requirements; page size is capped.
7. **Cursor:** includes all sort keys, is bound to filters/sort, and is signed or stored opaquely.
8. **JOIN:** do not duplicate orders before LIMIT; use EXISTS/aggregates where appropriate.
9. **Count:** uses matching filters and tenant scope; does not count item rows instead of orders.
10. **Consistency:** decide whether drift across pages is acceptable or snapshots are required.
11. **Indexes:** aligned with equality filters, sort keys, and workload; verified with execution plans.
12. **Observability:** monitor latency, rows scanned, count duration, page depth, and query timeouts.

## 28. Conclusion

Order querying combines filtering, sorting, pagination, data security, and performance. A syntactically valid query is not enough; it must return the right set of orders, in the right order, with accurate page boundaries, and strictly within the caller's authorized scope.

```text
Request filters
      │
      ▼
Validate + tenant scope
      │
      ▼
Build predicates with bound values
      │
      ▼
Whitelist sort + unique tie-breaker
      │
      ▼
OFFSET or keyset predicate
      │
      ▼
Index-supported query plan
      │
      ▼
One row per order + consistent response
```

Remember four principles:

1. **Filter accurately:** always enforce tenant scope; use half-open intervals for timestamps; bind all values.
2. **Sort deterministically:** whitelist sort expressions and add a unique key as a tie-breaker.
3. **Pick the right pagination:** OFFSET works well for jumping to pages; keyset fits deep pagination and shifting feeds, though neither automatically gives cross-request snapshots.
4. **Keep one row per order:** avoid one-to-many JOINs before LIMIT; use EXISTS or pre-aggregation and count the right entity.

When these four pieces are designed together, search screens behave predictably even as data grows, users search concurrently, and orders are continuously created or updated.
