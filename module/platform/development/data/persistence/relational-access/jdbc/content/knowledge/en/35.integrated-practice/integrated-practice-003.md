# Mapping Orders with Line Items from a JOIN Result

## 1. Integrated problem: one order, multiple detail lines

In **JDBC**, a `ResultSet` is a flat set of **SQL rows**, whereas a Java application usually wants a **parent–child** object model: each order contains a list of order lines. A single `JOIN` query can return all the data in one SQL round trip, yet the result **does not automatically turn into nested objects**.

For example, order `101` has two items, order `102` has no line items yet, and order `103` has one item. The screen needs:

```text
OrderDetail(101, "DH-101", "Lan")
  ├── Line(1001, "SKU-A", 2, 12.50)
  └── Line(1002, "SKU-B", 1, 5.75)

OrderDetail(102, "DH-102", "Minh")
  └── []                                  <- valid order, no lines yet

OrderDetail(103, "DH-103", "Lan")
  └── Line(1003, "SKU-C", 3, 7.20)
```

Yet a SQL `LEFT JOIN` returns **four rows**: order `101`'s header repeats twice, and order `102` still produces one row with `NULL` values in the child columns. The DAO author must perform **grouping** while preserving order, avoiding duplicate orders, retaining orders with empty child lists, avoiding fake child lines, and preserving monetary precision.

```mermaid
flowchart LR
    A["SQL LEFT JOIN: each row is a parent/child pair"] --> B["ResultSet.next()"]
    B --> C["Map order_id -> mutable accumulator"]
    C --> D["Create parent once per order_id"]
    C --> E["Non-NULL line_id: append line item"]
    D --> F["Immutable OrderDetail"]
    E --> F
    F --> G["List<OrderDetail> for service/API"]
```

This lab combines core JDBC skills: `DataSource`, `Connection`, `PreparedStatement`, parameterized SQL, `ResultSet`, `wasNull()`, `BigDecimal` mapping, resource lifecycles, testing, and pagination. We use **Java 17+** and **PostgreSQL** for runnable examples; the grouping technique applies across relational DBMSs, while `LIMIT` syntax and date/time mapping should be verified per driver.

## 2. Objectives and completion criteria

After studying and implementing the example, you will be able to:

1. Design a `JOIN` query returning one row per order–line-item pair.
2. Use `LEFT JOIN` so orders without items are not dropped.
3. Read a single `ResultSet` and build **one `OrderDetail` per `order_id`**, with each order's own list of lines.
4. Distinguish SQL `NULL` in child columns from Java's numeric `0`.
5. Preserve `DECIMAL` values as `BigDecimal` without using `double` for money.
6. Use `PreparedStatement`, close resources in the proper scope, and avoid N+1 queries.
7. Paginate **parent orders before JOINing**, without slicing off part of a child list.
8. Test orders with zero children, multiple children, empty pages, ordering, monetary amounts, and concurrent updates.

**Exit criterion:** querying a page containing orders `101` and `102` must produce **two `OrderDetail` objects**, with `2` and `0` line items respectively—not three objects just because the JOIN returned three SQL rows.

## 3. Preparing schema and test data

We use three tables: customers `shop_customers`, orders `shop_orders`, and order lines `shop_order_lines`. Relationships:

```text
shop_customers
  customer_id (PK)
       1
       |
       N
shop_orders
  order_id (PK)
       1
       |
       N
shop_order_lines
  line_id (PK), order_id (FK)
```

### 3.1. Creating the tables

```sql
CREATE TABLE shop_customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE shop_orders (
    order_id BIGINT PRIMARY KEY,
    order_number VARCHAR(32) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES shop_customers(customer_id),
    order_status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE shop_order_lines (
    line_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES shop_orders(order_id),
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE INDEX idx_shop_lines_order_id_line_id
    ON shop_order_lines(order_id, line_id);
```

**Why index `(order_id, line_id)`?** The query looks up lines by `order_id` and sorts by `line_id`. This index is generally helpful, though the final choice depends on table size, selectivity, and the actual execution plan (`EXPLAIN`).

### 3.2. Inserting sample data

```sql
INSERT INTO shop_customers(customer_id, full_name)
VALUES (1, 'Lan'), (2, 'Minh');

INSERT INTO shop_orders(
    order_id, order_number, customer_id, order_status, created_at)
VALUES
    (101, 'DH-101', 1, 'PAID',
     TIMESTAMP '2026-04-01 09:00:00'),
    (102, 'DH-102', 2, 'NEW',
     TIMESTAMP '2026-04-02 10:00:00'),
    (103, 'DH-103', 1, 'PAID',
     TIMESTAMP '2026-04-03 11:00:00');

INSERT INTO shop_order_lines(
    line_id, order_id, sku, quantity, unit_price)
VALUES
    (1001, 101, 'SKU-A', 2, 12.50),
    (1002, 101, 'SKU-B', 1,  5.75),
    (1003, 103, 'SKU-C', 3,  7.20);
```

Order `102` **intentionally has no child rows**. This is a mandatory test case to catch accidental `INNER JOIN` usage or incorrect `NULL` handling.

### 3.3. Computing expected results

| Order | Customer | Line items | Total amount across lines |
| --- | --- | ---: | ---: |
| `101 / DH-101` | Lan | 2 | 30.75 |
| `102 / DH-102` | Minh | 0 | 0 |
| `103 / DH-103` | Lan | 1 | 21.60 |

The total is calculated by summing `quantity × unit_price` across lines. With `NUMERIC(18,2)`, Java must use `BigDecimal`; using `double` risks decimal representation drift when adding or subtracting multiple amounts.

## 4. Writing the `LEFT JOIN` query and inspecting the `ResultSet` shape

Query for a single order:

```sql
SELECT
    o.order_id      AS o_id,
    o.order_number  AS o_number,
    o.order_status  AS o_status,
    o.created_at    AS o_created_at,
    c.full_name     AS customer_name,
    l.line_id       AS l_id,
    l.sku           AS l_sku,
    l.quantity      AS l_quantity,
    l.unit_price    AS l_unit_price
FROM shop_orders AS o
JOIN shop_customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN shop_order_lines AS l
    ON l.order_id = o.order_id
WHERE o.order_id = ?
ORDER BY o.order_id, l.line_id;
```

`JOIN shop_customers` is intentionally an `INNER JOIN`, since `customer_id` on an order is `NOT NULL` with a valid foreign key. However, `LEFT JOIN shop_order_lines` is mandatory to keep orders **that have no line items**.

**Why use aliases like `o_id` and `l_id`?** When two tables both have an `order_id` column, `rs.getLong("order_id")` becomes ambiguous if both columns appear in the projection. Aliases clearly separate **parent keys** from **child keys**, keeping the mapper independent of column position.

Result across all three orders (`WHERE` omitted for illustration):

| `o_id` | `o_number` | `customer_name` | `l_id` | `l_sku` | `l_quantity` | `l_unit_price` |
| ---: | --- | --- | ---: | --- | ---: | ---: |
| 101 | DH-101 | Lan | 1001 | SKU-A | 2 | 12.50 |
| 101 | DH-101 | Lan | 1002 | SKU-B | 1 | 5.75 |
| 102 | DH-102 | Minh | `NULL` | `NULL` | `NULL` | `NULL` |
| 103 | DH-103 | Lan | 1003 | SKU-C | 3 | 7.20 |

**Core rule:** one SQL row is **not** one Java order. With `LEFT JOIN`:

- `o_id` is the parent key and is non-`NULL` per schema.
- `l_id` equal to `NULL` means **there is no child line** in that row.
- Non-`NULL` `l_id` means a valid child line exists; `l_quantity` and `l_unit_price` map to that line.

## 5. Target Java model: one parent and an immutable list of children

In this lab, objects returned from the DAO are **read models / DTOs**. They are not ORM entities and do not automatically update the database when mutated in Java.

We use two `record`s (Java 17 or later):

```java
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

public record OrderLineView(
        long id,
        String sku,
        int quantity,
        BigDecimal unitPrice) {

    public BigDecimal lineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}

public record OrderDetail(
        long id,
        String number,
        String status,
        LocalDateTime createdAt,
        String customerName,
        List<OrderLineView> lines) {

    public OrderDetail {
        lines = List.copyOf(lines);
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLineView::lineTotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

**Java packaging note:** the snippet above shows two types. If placed in `OrderLineView.java` and `OrderDetail.java`, each file has one `public record`; do not put two top-level public types in the same Java file. Below, the DAO references both types by these names.

`List.copyOf(lines)` ensures the output cannot be modified via `add/remove` after mapping. We build a **temporary mutable** structure while reading the `ResultSet`, then convert it to an **immutable** object when closing the result set. This is cleaner than exposing a mutable `List` directly inside the returned record.

`LocalDateTime` corresponds to a timezone-less `TIMESTAMP` column in the PostgreSQL example. If you need to represent a global point in time, pick an appropriate SQL and Java type (such as `TIMESTAMPTZ`/`OffsetDateTime` per driver support) and standardize your timezone policy. Never implicitly assume `LocalDateTime` carries a UTC offset.

## 6. Algorithm to map one `ResultSet` into multiple `OrderDetail`s

We need a structure to hold parents already encountered:

```java
Map<Long, MutableOrder> orders = new LinkedHashMap<>();
```

Where:

- **Key** is `order_id`. Two SQL rows with `o_id = 101` must point to the **same accumulator**.
- **Value** is `MutableOrder`, holding parent metadata and the `List<OrderLineView>` under construction.
- `LinkedHashMap` preserves parent order by **first appearance** in the `ResultSet`, matching `ORDER BY o.order_id`.

For each row:

1. Read the parent key and parent attributes from the `ResultSet`.
2. Look up `MutableOrder` by `o_id`. If absent, create it once and put it in the map.
3. Read `l_id` with `getLong` and call `wasNull()` **immediately after that getter**.
4. If `l_id` is SQL `NULL`, **do not add** a line item.
5. If `l_id` is not `NULL`, read `sku`, `quantity`, `unitPrice`, and append an `OrderLineView` to the right order.
6. After exhausting the rows, convert each accumulator into an `OrderDetail` with an immutable copy of its list.

```mermaid
flowchart TD
    A["rs.next()"] --> B{"More rows?"}
    B -- No --> H["Close ResultSet, convert map to immutable List"]
    B -- Yes --> C["Read o_id and parent metadata"]
    C --> D["Get or create MutableOrder by o_id"]
    D --> E["Read l_id; call wasNull() immediately"]
    E --> F{"Is l_id SQL NULL?"}
    F -- Yes --> A
    F -- No --> G["Map OrderLineView; append to parent"]
    G --> A
```

### Why must we use `wasNull()`?

`ResultSet.getLong("l_id")` returns the primitive `long`. When the SQL value is `NULL`, primitive getters return **0**; without calling `wasNull()`, a mapper could mistake “no child line” for a line with `id = 0`.

```java
long lineId = rs.getLong("l_id");
boolean noLine = rs.wasNull(); // Must check IMMEDIATELY after getLong.

if (!noLine) {
    // Map only when a child line is present.
}
```

Do not call `rs.getString("l_sku")` or any other getter **before** checking `wasNull()`, because `wasNull()` reflects the **most recent getter**. If the child key uses a boxed type and the driver supports it, you can use `rs.getObject("l_id", Long.class)` to receive `null` directly; the example uses `wasNull` to highlight the JDBC rule.

## 7. Complete JDBC DAO example

We will write a **read-only** DAO using `DataSource`. It provides two operations:

- `findById(orderId)`: fetches **one order** along with all its line items.
- `findNextPage(lastSeenId, pageSize)`: fetches **one page of orders** and each order's line items in **one SQL query**, avoiding N+1.

To keep the example self-contained, below is `OrderReadDao.java`. The two records `OrderDetail` and `OrderLineView` from Section 5 live in two Java files in the same package.

### 7.1. DAO implementation

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import javax.sql.DataSource;

public final class OrderReadDao {
    private static final int MAX_PAGE_SIZE = 100;

    private static final String ONE_ORDER_SQL = """
            SELECT
                o.order_id AS o_id,
                o.order_number AS o_number,
                o.order_status AS o_status,
                o.created_at AS o_created_at,
                c.full_name AS customer_name,
                l.line_id AS l_id,
                l.sku AS l_sku,
                l.quantity AS l_quantity,
                l.unit_price AS l_unit_price
            FROM shop_orders o
            JOIN shop_customers c
                ON c.customer_id = o.customer_id
            LEFT JOIN shop_order_lines l
                ON l.order_id = o.order_id
            WHERE o.order_id = ?
            ORDER BY o.order_id, l.line_id
            """;

    // Select the page of orders BEFORE LEFT JOINing line items.
    private static final String PAGE_SQL = """
            WITH page AS (
                SELECT order_id
                FROM shop_orders
                WHERE order_id > ?
                ORDER BY order_id
                LIMIT ?
            )
            SELECT
                o.order_id AS o_id,
                o.order_number AS o_number,
                o.order_status AS o_status,
                o.created_at AS o_created_at,
                c.full_name AS customer_name,
                l.line_id AS l_id,
                l.sku AS l_sku,
                l.quantity AS l_quantity,
                l.unit_price AS l_unit_price
            FROM page p
            JOIN shop_orders o ON o.order_id = p.order_id
            JOIN shop_customers c
                ON c.customer_id = o.customer_id
            LEFT JOIN shop_order_lines l
                ON l.order_id = o.order_id
            ORDER BY o.order_id, l.line_id
            """;

    private final DataSource dataSource;

    public OrderReadDao(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<OrderDetail> findById(long orderId)
            throws SQLException {
        if (orderId <= 0) {
            throw new IllegalArgumentException("orderId must be positive");
        }

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(ONE_ORDER_SQL)) {
            ps.setLong(1, orderId);

            try (ResultSet rs = ps.executeQuery()) {
                List<OrderDetail> found = mapAll(rs);
                if (found.isEmpty()) {
                    return Optional.empty(); // Order not found.
                }
                if (found.size() != 1) {
                    throw new SQLException(
                            "Primary key query returned multiple orders");
                }
                return Optional.of(found.get(0));
            }
        }
    }

    public List<OrderDetail> findNextPage(
            long lastSeenId, int pageSize) throws SQLException {
        if (lastSeenId < 0
                || pageSize < 1
                || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                    "Invalid lastSeenId/pageSize");
        }

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(PAGE_SQL)) {
            ps.setLong(1, lastSeenId);
            ps.setInt(2, pageSize);

            try (ResultSet rs = ps.executeQuery()) {
                return mapAll(rs);
            }
        }
    }

    private static List<OrderDetail> mapAll(ResultSet rs)
            throws SQLException {
        Map<Long, MutableOrder> grouped = new LinkedHashMap<>();

        while (rs.next()) {
            long orderId = rs.getLong("o_id");
            String number = rs.getString("o_number");
            String status = rs.getString("o_status");
            LocalDateTime createdAt = rs.getObject(
                    "o_created_at", LocalDateTime.class);
            String customerName = rs.getString("customer_name");

            MutableOrder target = grouped.get(orderId);
            if (target == null) {
                target = new MutableOrder(
                        orderId, number, status, createdAt, customerName);
                grouped.put(orderId, target);
            } else if (!target.sameHeader(
                    number, status, createdAt, customerName)) {
                throw new SQLException(
                        "JOIN rows have inconsistent parent metadata: "
                                + orderId);
            }

            long lineId = rs.getLong("l_id");
            if (rs.wasNull()) {
                // LEFT JOIN: order exists without child lines.
                continue;
            }

            String sku = rs.getString("l_sku");
            int quantity = rs.getInt("l_quantity");
            if (rs.wasNull()) {
                throw new SQLException(
                        "Line item has NULL quantity: " + lineId);
            }
            BigDecimal unitPrice = rs.getBigDecimal("l_unit_price");
            if (sku == null || unitPrice == null) {
                throw new SQLException(
                        "Line item is missing sku/price: " + lineId);
            }

            // In a true 1:N JOIN, a line_id must not repeat within
            // the same order. Fail instead of double-counting data.
            target.addLine(new OrderLineView(
                    lineId, sku, quantity, unitPrice));
        }

        List<OrderDetail> result = new ArrayList<>(grouped.size());
        for (MutableOrder mutable : grouped.values()) {
            result.add(mutable.toDetail());
        }
        return List.copyOf(result);
    }

    // Accumulator used only while ResultSet is open.
    private static final class MutableOrder {
        private final long id;
        private final String number;
        private final String status;
        private final LocalDateTime createdAt;
        private final String customerName;
        private final List<OrderLineView> lines = new ArrayList<>();
        private final Set<Long> seenLineIds = new HashSet<>();

        private MutableOrder(
                long id, String number, String status,
                LocalDateTime createdAt, String customerName) {
            this.id = id;
            this.number = number;
            this.status = status;
            this.createdAt = createdAt;
            this.customerName = customerName;
        }

        private boolean sameHeader(
                String otherNumber, String otherStatus,
                LocalDateTime otherCreatedAt, String otherCustomer) {
            return Objects.equals(number, otherNumber)
                    && Objects.equals(status, otherStatus)
                    && Objects.equals(createdAt, otherCreatedAt)
                    && Objects.equals(customerName, otherCustomer);
        }

        private void addLine(OrderLineView line)
                throws SQLException {
            if (!seenLineIds.add(line.id())) {
                throw new SQLException(
                        "Duplicate line item from JOIN: " + line.id());
            }
            lines.add(line);
        }

        private OrderDetail toDetail() {
            return new OrderDetail(
                    id, number, status, createdAt, customerName, lines);
        }
    }
}
```

### 7.2. What to observe in the code

**No SQL queries inside the `while (rs.next())` loop.** All parent and child rows come from a single `JOIN`. When `o_id` repeats, the DAO reuses the existing accumulator instead of creating a new order object; only an `OrderLineView` is added for rows with a real `l_id`.

`MutableOrder` is kept **private** inside the DAO and only lives until mapping completes. The returned list is an immutable `List<OrderDetail>`; never return an open `ResultSet` from a method after the `Connection` is closed.

The code also checks for anomalous data: parent metadata changing between rows of the same order, `NULL` `quantity` or `unit_price`, or duplicate `line_id` within an order. With the sample schema and query, these should not occur; failing explicitly helps catch unintended JOIN or schema changes.

**Why include `seenLineIds`?** If someone extends the query by JOINing another `1:N` table, each line item may appear multiple times due to a Cartesian product. Duplicate detection prevents the DAO from silently multiplying totals. Still, this is an **alarm**, not an optimization; fix the SQL or split the queries rather than relying on post-JOIN deduplication.

**Ordering note:** `ORDER BY o.order_id, l.line_id` makes parents appear ordered by `order_id` and children by `line_id`. `LinkedHashMap` preserves parent read order; `ArrayList` preserves child order. Never rely on arbitrary table scan order without `ORDER BY`.

### 7.3. Calling the DAO

```java
OrderReadDao dao = new OrderReadDao(dataSource);

OrderDetail one = dao.findById(101L).orElseThrow();
System.out.println(one.number());       // DH-101
System.out.println(one.lines().size()); // 2
System.out.println(one.total());        // 30.75

OrderDetail noLines = dao.findById(102L).orElseThrow();
System.out.println(noLines.lines());    // []
System.out.println(noLines.total());    // 0

System.out.println(dao.findById(999L)); // Optional.empty

List<OrderDetail> firstPage = dao.findNextPage(0L, 2);
System.out.println(firstPage.size());   // 2 orders: 101, 102
```

The caller uses a configured `dataSource`. A CLI program may create a pool once at startup and close it on exit; a web application should inject an application-scoped `DataSource` rather than creating a new pool per request.

## 8. Why not just use a row-by-row `RowMapper<OrderDetail>`?

A `RowMapper<T>` typically turns **one row** into **one `T` object**. Applied mechanically to the `LEFT JOIN` result above:

```java
// WRONG for 1:N if each row creates a separate OrderDetail!
while (rs.next()) {
    OrderDetail order = new OrderDetail(
            rs.getLong("o_id"),
            rs.getString("o_number"),
            rs.getString("o_status"),
            rs.getObject("o_created_at", LocalDateTime.class),
            rs.getString("customer_name"),
            List.of(/* only the single line from the current row */));
    result.add(order);
}
```

Order `101` would appear **twice**, and order `102` could end up with a fake empty line. The proper way is to make the mapping layer **one-to-many aware**: group by parent key, then attach children.

If using **Spring `JdbcTemplate`**, the corresponding callback is typically `ResultSetExtractor<List<OrderDetail>>`, because that callback iterates over the entire `ResultSet` and returns an aggregated structure. `RowMapper<OrderLineView>` remains useful when only a flat list of independent line items is needed. In plain JDBC, `mapAll(ResultSet)` in this example plays that extractor role.

## 9. Dangerous pagination bug: `LIMIT` after a one-to-many `JOIN`

Suppose you want a page of **two orders** and someone writes:

```sql
-- WRONG if you expect LIMIT 2 to mean 2 orders.
SELECT o.order_id, l.line_id
FROM shop_orders o
LEFT JOIN shop_order_lines l ON l.order_id = o.order_id
ORDER BY o.order_id, l.line_id
LIMIT 2;
```

The result is only two rows:

```text
o_id=101, l_id=1001
o_id=101, l_id=1002
```

The program thinks “the page has 2 orders,” but in fact it only got **order `101`**. Worse, if order `101` had three lines and `LIMIT 2` was used, its line items would be **truncated mid-order**. This is a **business correctness bug**, not merely a performance issue.

### Paginate parents first, JOIN children second

`PAGE_SQL` in Section 7 solves this with a CTE:

```sql
WITH page AS (
    SELECT order_id
    FROM shop_orders
    WHERE order_id > ?
    ORDER BY order_id
    LIMIT ?
)
SELECT o.order_id, o.order_number, l.line_id, l.sku
FROM page p
JOIN shop_orders o ON o.order_id = p.order_id
LEFT JOIN shop_order_lines l ON l.order_id = o.order_id
ORDER BY o.order_id, l.line_id;
```

`LIMIT ?` sits **inside** the parent-order selection step. With `pageSize = 2`, the CTE selects `order_id = 101, 102`; the subsequent JOIN returns **three rows**, containing both lines of `101` and one row with `NULL` line columns for `102`. The DAO groups them into **two complete orders**.

**Note:** the abbreviated SQL above intentionally omits joining the customer table and some columns; the runnable code uses `PAGE_SQL` from Section 7. SQL Server and Oracle use different pagination syntax; adapt to your DBMS and test against the real driver.

### Keyset pagination with `order_id`

In this example, `order_id` is unique and increases in selection order. To fetch the next page:

```java
List<OrderDetail> page = dao.findNextPage(0L, 2);

long lastId = page.get(page.size() - 1).id(); // 102
List<OrderDetail> next = dao.findNextPage(lastId, 2);
// Next page contains order 103.
```

Only read `lastId` when the current page is non-empty. The `order_id > ?` predicate avoids deep `OFFSET` scans, though it **does not automatically guarantee a consistent snapshot** if rows are inserted, deleted, or modified between calls. When sorting by a non-unique `created_at`, add a secondary tie-breaker key (such as `order_id`) and update the cursor predicate accordingly—do not merely change `ORDER BY`.

## 10. Comparing a single `JOIN` with two batched queries

Besides a single `LEFT JOIN`, you can:

1. SELECT a page of parent orders.
2. SELECT all child lines for that page using `WHERE order_id IN (?, ?, ...)`.
3. Group children by `order_id` and attach them to the parents.

Example child query:

```sql
SELECT line_id, order_id, sku, quantity, unit_price
FROM shop_order_lines
WHERE order_id IN (?, ?)
ORDER BY order_id, line_id;
```

The `?` placeholders must be generated for a **bounded list of IDs**, and ID values must always be bound via `PreparedStatement.setLong(...)`. Do not build `IN ()` when a page is empty, and never concatenate raw client IDs into SQL. For very large lists, chunking may be necessary due to DBMS/driver bind-parameter limits.

| Criterion | Single parent–child `JOIN` | Two batched parent and child queries |
| --- | --- | --- |
| SQL statements per non-empty page | Usually **1** | Usually **2** |
| Parent metadata repeated over network | Yes: once per child row | No in the child query |
| Ease of parent pagination | Must select parents before JOIN | Very natural: SELECT parent page |
| Mapping | Group JOIN rows by parent key | Build parents first, map children by FK |
| Multiple `1:N` relationships | High risk of row multiplication | Can fetch each relationship in batches |
| Point-in-time consistency | Single SQL sees snapshot per DBMS/isolation | Two SQL queries may observe different states |
| When suitable | One moderate `1:N` relation, single round trip desired | Many children, multiple child collections, or result-size control needed |

**Do not choose a strategy solely by query count.** One JOIN producing millions of repeated metadata rows can consume more network and memory than two clean queries. Conversely, N+1 (**1 parent query + 1 child query per parent**) usually creates excessive round trips and high latency.

### Avoiding “row multiplication” when JOINing multiple child lists

If an order has `5` line items and `4` coupons, a query JOINing **both child tables** can return **20 rows** for a single order due to the `5 × 4` product. Each `line_id` then appears four times and risks being summed repeatedly.

Remedies:

- Split each child collection into its own batched query.
- Use dedicated aggregate queries (`COUNT`, `SUM`) when only statistics are needed.
- Use pre-aggregated subqueries/CTEs or DBMS-specific JSON aggregation when clearly justified, verifying `NULL`s, ordering, and portability.

**Do not just add `DISTINCT` and assume the model is fixed**: it can hide duplicates in some columns while still dropping data or incurring heavy cost.

## 11. Protecting the correctness of mapped data

### 11.1. Empty child rows and SQL `NULL`

With `LEFT JOIN`, an order without children **still produces one parent row**. Add a child line only when `l_id` is not SQL `NULL`. Never use `if (lineId > 0)` as a general null check because ID `0` may be valid in another schema; check `wasNull()` or use a boxed object getter.

### 11.2. Duplicate column names

Both `o.order_id` and `l.order_id` can appear under `SELECT *`. Use `AS o_id`, `AS l_id`, select **explicit columns**, and read by alias rather than `SELECT *`.

### 11.3. Monetary types

`unit_price NUMERIC(18,2)` is read with `rs.getBigDecimal`. Total:

\[
\operatorname{orderTotal}
= \sum_{\text{line item }i}
\left(\operatorname{unitPrice}_i \times \operatorname{quantity}_i\right)
\]

Never use `getDouble` and then construct `BigDecimal` from a binary floating-point value; doing so can introduce unexpected decimal fractions. If the problem involves taxes, discounts, or multiple currencies, **rounding and currency rules** are separate business requirements and must not be inferred from `NUMERIC(18,2)`.

### 11.4. Line ordering

SQL does not guarantee order without `ORDER BY`. When output requires item order as positioned in an order, define an explicit `position` column in the schema and use `ORDER BY position, line_id`; `line_id` here illustrates identifier ordering and **should not be assumed to represent item position in every application**.

### 11.5. Missing FKs or anomalous data

An `INNER JOIN` on customers can drop orders if data violates referential integrity or foreign keys are disabled. The sample schema enforces `FOREIGN KEY`; in systems with legacy data, decide explicitly whether to `LEFT JOIN` customers or fail on missing customers rather than silently dropping orders.

## 12. Connections, transactions, and concurrently changing data

`OrderReadDao` is read-only, so each method borrows a `Connection`, runs one SQL query, finishes mapping, and closes resources with `try-with-resources`. In pooled environments, `Connection.close()` usually returns the handle to the pool rather than closing the physical socket.

**Never return a `ResultSet` or a connection-backed `Stream`** after the DAO closes the connection. If you must stream massive datasets, design a dedicated scope that keeps the connection open for the entire consumption duration with clear time and resource bounds.

### Single SQL JOIN and snapshots

In PostgreSQL, a single standard `SELECT` observes a snapshot according to the transaction isolation level. When grouping from **one `ResultSet` of a single SQL query**, parent metadata and child lines belong to that same query result. However, this **does not mean separate `findById` calls or separate pages** see the same snapshot.

With two queries (parent then child), even on the **same connection** under PostgreSQL `READ COMMITTED`, another transaction can commit changes between the two SELECTs. If business rules demand a consistent snapshot across multiple queries, use a transaction with an appropriate isolation level (such as `REPEATABLE READ` per PostgreSQL semantics) or another versioning/snapshot mechanism; do not assume sharing a connection alone suffices.

### Concurrent reads during updates

An order may have lines added while a service exports a report. Clarify:

- Should results reflect a fixed point in time, or the “latest” state as the API responds?
- Do Page 1 and Page 2 need to share the same snapshot?
- Can orders be deleted, change status, or have prices altered during reads?
- Should displayed totals use the price captured on the line item at order creation or the current product table price?

If historical invoices must be reproducible, store the **captured unit price** in `shop_order_lines` as in the sample schema, rather than joining the products table for current prices.

## 13. Performance and resource limits

For a page of `N` orders with `L_i` lines per order, the `LEFT JOIN` row count is roughly:

\[
R = \sum_{i=1}^{N} \max(1, L_i)
\]

That is, an empty order still produces one SQL row. When `L_i` is large, **capping `pageSize` on parent orders does not cap total JOIN rows**. For example, 100 orders × 1,000 lines each can yield 100,000 result rows and many Java objects.

Mitigations:

1. **Cap page size** at the API/DAO boundary, e.g., at most 100 orders in this lab.
2. Select only necessary columns; avoid pulling large `CLOB/BLOB` values or huge product descriptions into every JOIN row.
3. Verify indexes on `shop_order_lines(order_id, line_id)` and parent key ordering.
4. Consider **separate child-line pagination** if a single order can hold tens of thousands of lines; never silently truncate lines when the API promises the full list.
5. Measure SQL rows returned, Java objects allocated, heap/GC, network bytes, and connection hold time.
6. Use `setFetchSize(...)` if the driver supports appropriate batch fetching, bearing in mind it is **only a hint** and does not reduce total row count.
7. Set SQL/lock timeouts and export quotas. Avoid passing `Statement.setMaxRows(pageSize)` directly to a one-to-many JOIN, as it can **truncate child line items**.

```java
// Optional tuning inside the PreparedStatement scope:
ps.setQueryTimeout(5); // 5 seconds, not the entire HTTP request budget.
ps.setFetchSize(100);  // Hint for fetch batch size, not total row cap.
```

In pgJDBC, server-side cursors / batched fetching also depend on `autoCommit` and `ResultSet` type; do not simply add `setFetchSize` and claim the query is streaming. When strict time/memory limits are required, test on the real driver/DBMS and enforce budgets in the service layer.

## 14. Integration testing on sample data

With a `DataSource` pointing to a test database containing the schema and seed data from Section 3, JUnit 5 can verify the following outcomes. This illustrates test structure; `dataSource` is provided by your project's test fixture or framework.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.List;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;

class OrderReadDaoTest {
    private final DataSource dataSource = TestDatabase.dataSource();
    private final OrderReadDao dao = new OrderReadDao(dataSource);

    @Test
    void oneOrderHasTwoCorrectLines() throws Exception {
        OrderDetail order = dao.findById(101L).orElseThrow();

        assertEquals("DH-101", order.number());
        assertEquals("Lan", order.customerName());
        assertEquals(2, order.lines().size());
        assertEquals(List.of(1001L, 1002L),
                order.lines().stream().map(OrderLineView::id).toList());
        assertEquals(0, order.total().compareTo(
                new BigDecimal("30.75")));
    }

    @Test
    void emptyChildCollectionStillReturnsOrder() throws Exception {
        OrderDetail order = dao.findById(102L).orElseThrow();

        assertEquals("DH-102", order.number());
        assertTrue(order.lines().isEmpty());
        assertEquals(0, order.total().compareTo(BigDecimal.ZERO));
    }

    @Test
    void notFoundIsDifferentFromNoChildren() throws Exception {
        assertTrue(dao.findById(999L).isEmpty());
        assertTrue(dao.findById(102L).isPresent());
    }

    @Test
    void pageLimitAppliesToParents() throws Exception {
        List<OrderDetail> page = dao.findNextPage(0L, 2);

        assertEquals(List.of(101L, 102L),
                page.stream().map(OrderDetail::id).toList());
        assertEquals(2, page.get(0).lines().size());
        assertTrue(page.get(1).lines().isEmpty());

        List<OrderDetail> next = dao.findNextPage(102L, 2);
        assertEquals(List.of(103L),
                next.stream().map(OrderDetail::id).toList());
    }

    @Test
    void pageRejectsInvalidSize() {
        assertThrows(IllegalArgumentException.class,
                () -> dao.findNextPage(0L, 101));
    }
}
```

`TestDatabase.dataSource()` above is a **test fixture provided by the project**, not a standard Java/JDBC API. You can replace it with a `DataSource` injected by Spring Test, Testcontainers, or standalone test configuration. Tests require clean, deterministic data; if sharing a test DB across suites, reset fixtures or use transactions/isolated schemas so outcomes do not depend on execution order.

### Additional scenario test matrix

| Scenario | Expected result |
| --- | --- |
| Nonexistent order | `Optional.empty()` |
| Order with 0 lines | `OrderDetail` exists, `lines=[]` |
| Order with 1 or more lines | Exact line count, no duplicate parent, right `line_id` order |
| Page of 2 orders, first has 2 lines | Returns 2 complete orders without cutting child lines |
| Past last page, no orders remain | Returns `List.of()` |
| Decimal price, quantity ≠ 1 | Exact `BigDecimal` total |
| Child table has `NULL` violating contract | Mapper detects broken data contract |
| Extra `1:N` JOIN duplicates `line_id` | Mapper fails, forcing query fix |
| Order changes between two calls | Result respects chosen isolation/snapshot |
| SQL/driver error mid-read | Does not return partial result as success; JDBC resources closed |
| Small pool under concurrent requests | No leaked handles; borrow/hold times measured |

**Unit testing a mapper with a mock `ResultSet` is insufficient** to verify `LEFT JOIN`, row ordering, PostgreSQL `NUMERIC/TIMESTAMP` types, and query plans. Run integration tests on a real DBMS with at least one multi-line order and one empty order.

## 15. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a new `OrderDetail` per JOIN row | Parent duplicated per child line | Group via `Map<orderId, MutableOrder>` |
| Using `INNER JOIN` on line items | Drops orders with no lines | `LEFT JOIN` and check child key for `NULL` |
| Not checking `wasNull()` immediately after `getLong` | Creates fake child line with ID `0` | Check immediately before any other getter |
| Using `SELECT *` when tables share column names | Reads wrong `order_id`, corrupts mapping | Select explicit columns with parent/child aliases |
| Putting `LIMIT 2` directly after a `1:N` JOIN | Page contains only a few JOIN rows, truncating lines | Paginate parent orders first in a CTE/subquery |
| Using `getDouble` for `NUMERIC(18,2)` | Decimal rounding drift | `getBigDecimal` and explicit rounding rules |
| Omitting `ORDER BY` | Unstable parent/child ordering | Sort by explicit keys |
| Querying child lines in a loop via another DAO | N+1 queries, extra round trips | Single JOIN or two batched `IN` queries |
| JOINing multiple `1:N` relations and silently deduplicating | Cartesian explosion and wrong totals | Split batch fetches, pre-aggregate, fail on duplicates |
| Returning mutable child lists to the service | Service can accidentally mutate mapped collections | `List.copyOf` after mapping |
| Returning `ResultSet` after closing connection | Cursor/statement becomes invalid | Materialize DTOs within JDBC scope |
| Two SELECTs on one `Connection` assumed same snapshot | Can read two different states under `READ COMMITTED` | Choose appropriate isolation/transaction |
| `setMaxRows(pageSize)` on a one-to-many JOIN | Truncates lines of the last order | Limit orders in CTE, cap row counts separately |

## 16. Extension exercises

Starting from the sample schema and DAO, you can extend them with verifiable steps:

1. **Filter by order status:** filter `order_status = ?` in the parent selection step; bind the parameter instead of concatenating raw status strings. Verify subsequent pages apply the same filter.
2. **SQL-computed totals:** compare `SUM(l.quantity * l.unit_price)` from the DBMS with `OrderDetail.total()` and handle empty orders using `COALESCE`.
3. **Add more items to order `103`:** verify the mapper produces one parent and multiple lines without truncating parent pages.
4. **Add fees/discounts:** define rounding rules, application order, and currency; never assume a simple sum covers every invoice.
5. **Two-step query:** fetch the parent page, query children with `IN`, and measure differences in SQL count, row count, bytes transferred, and latency versus the JOIN.
6. **Trigger a multi-child JOIN bug:** add a `shop_order_discounts` table, observe row multiplication, fix it with batched queries, and verify `seenLineIds` no longer flags duplicates.
7. **Apply tenant scope:** add `tenant_id` and filter in the parent selection step from the authenticated context with proper indexes/constraints; never trust a client-supplied tenant ID.

All extensions should be verified with real SQL on a test database, checking **both SQL count and mapped results**. Fewer queries mean nothing if an order loses items or totals get double-counted.

## 17. Pre-production checklist

1. **Schema has explicit primary and foreign keys** for parent/child; indexes support JOINs, filters, and ordering.
2. **SQL uses `LEFT JOIN` when children are optional**, with unambiguous parent/child column aliases.
3. **Distinguish SQL rows from domain objects:** one parent can span multiple JOIN rows.
4. **Group by parent key** using `LinkedHashMap` or an equivalent structure; validate parent metadata consistency.
5. **Add children only when child key is not SQL `NULL`**, checking `wasNull()` at the right moment.
6. **Map types accurately**, especially `BigDecimal` for `NUMERIC` and appropriate date/time types.
7. **Avoid row multiplication across multiple `1:N` JOINs**; detect duplicates and redesign queries when needed.
8. **Paginate parent orders before JOINing children**, without applying a row cap that slices line items.
9. **Parameterize SQL values** via `PreparedStatement` and validate input limits.
10. **Close `ResultSet`, `PreparedStatement`, and `Connection`** with `try-with-resources`; leak no cursors.
11. **Choose appropriate transaction/isolation** if a consistent snapshot across multiple queries or pages is required.
12. **Measure and test** order counts, child counts, empty pages, monetary values, SQL count, memory, query plans, and concurrent updates on a real DBMS.

**Remember:** To map **orders with line items from a JOIN result** in JDBC, treat the `ResultSet` as rows to be **grouped by parent key**, not a ready-made list of order objects. Use `LEFT JOIN` to retain orders without lines, check child keys for `NULL` before adding items, use `BigDecimal` for money, and convert mutable accumulators into immutable DTOs. When paginating, **select the page of orders first and JOIN line items afterward**—avoiding both N+1 queries and truncated line lists within each returned page.
