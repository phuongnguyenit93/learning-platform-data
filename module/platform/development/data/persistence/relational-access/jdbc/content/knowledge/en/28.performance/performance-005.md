# Avoiding the N+1 Query Pattern in DAOs

## 1. What Is N+1 and Why Does It Slow Down JDBC Applications?

In a Java application using **JDBC**, the **DAO** (*Data Access Object*) layer typically uses `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` to query a relational database, map rows into Java objects, and return them to the service layer. If a DAO loads a list of records and then **runs a separate query for each record** to fetch related data, the program can fall into the **N+1 queries** pattern.

For example, a page showing **50 orders**, each with its *order lines*:

```text
SELECT list of 50 orders                      -> 1 query
for (each order) {
    SELECT order lines WHERE order_id = ?     -> 1 query/order
}

Total SQL statements = 1 + 50 = 51 queries.
```

With 500 orders, the SQL count can climb to **501**, even though the user action is still "view one list". The problem is not necessarily that any individual SQL statement is slow, but **too many round-trips to the database**, repeated statement preparations and executions, resource allocation, data transfer, and transaction tracking.

An illustrative latency example: if each DBMS request-response has an average overhead of **10 ms**, 51 sequential trips alone can cost roughly **510 ms** of overhead, before counting execution, row transfer, mapping, and other work. Two queries might drop that idealized overhead to **20 ms**. This is an illustration, **not a benchmark prediction**; actual gains depend on network, DBMS, data size, and query plans.

**Lesson goal:** detect N+1 in plain JDBC DAOs, choose among `JOIN`, grouped `IN` queries, SQL aggregation, and pagination, and thus reduce DBMS round-trips **without breaking result correctness**.

## 2. How Does N+1 Arise in a DAO?

N+1 commonly appears when a list-loading method reuses a DAO method designed to load only a single entity:

```mermaid
flowchart TD
    A["HTTP GET /orders"] --> B["OrderDao.findPage()"]
    B --> C["1 SQL: load N orders"]
    C --> D["for each Order"]
    D --> E["OrderLineDao.findByOrderId(id)"]
    E --> F["1 separate SQL"]
    F --> D
    D --> G["Return N orders and line lists"]
```

With relational data, common associations leading to this pattern include:

- **One-to-many (`1:N`):** an order has many order lines; a customer has many addresses.
- **Many-to-one (`N:1`):** a list of orders where each order calls a DAO to fetch customer details.
- **Aggregates:** for each product, running `COUNT(*)` for order counts or stock totals.
- **Hierarchical data:** reading one level and calling a DAO to fetch children for each node.
- **Mapper/helper layer:** a `mapRow(...)` method quietly calls another repository to enrich data, hiding N+1 from the loop in the service layer.

N+1 is **not solely an ORM or lazy-loading issue**. A DAO written entirely with `PreparedStatement` can still produce N+1 if its data-reading algorithm issues queries per row.

## 3. Database Example: Orders and Order Lines

The examples run on **PostgreSQL**; some SQL such as `LIMIT ?` also works on MySQL, though you should not assume every example runs unchanged on SQL Server or Oracle. We have three tables:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE order_lines (
    line_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(18,2) NOT NULL CHECK (unit_price >= 0)
);

CREATE INDEX idx_order_lines_order_line
    ON order_lines (order_id, line_id);

INSERT INTO customers (customer_id, full_name)
VALUES (1, 'Minh'), (2, 'Lan');

INSERT INTO orders (order_id, customer_id, created_at)
VALUES
    (101, 1, TIMESTAMP '2026-01-01 09:00:00'),
    (102, 2, TIMESTAMP '2026-01-02 10:00:00'),
    (103, 1, TIMESTAMP '2026-01-03 11:00:00');

INSERT INTO order_lines
    (line_id, order_id, product_name, quantity, unit_price)
VALUES
    (1001, 101, 'Bàn phím', 1, 250.00),
    (1002, 101, 'Chuột', 2, 100.00),
    (1003, 102, 'Màn hình', 1, 1200.00);
```

Order `101` has two lines, `102` has one line, and `103` **has no lines yet**. This empty child-list case matters: an anti-N+1 solution must still return order `103`, rather than accidentally turning the query into an `INNER JOIN` that drops it.

In the application layer, the returned data can take this shape:

```text
OrderWithLines(101, "Minh", [Bàn phím, Chuột])
OrderWithLines(102, "Lan",  [Màn hình])
OrderWithLines(103, "Minh", [])
```

## 4. A DAO Structure That Is Easy to Write Yet Causes N+1

A very common organization separates:

- `OrderDao.findPage(...)` loads a list of orders.
- `OrderLineDao.findByOrderId(orderId)` loads lines for **one** order.
- The service calls `findByOrderId` for each order in the list.

```java
// Example structure causing N+1; DAOs/DTOs are defined elsewhere.
List<OrderHeader> orders = orderDao.findPage(lastSeenId, 50);

List<OrderWithLines> result = new ArrayList<>();
for (OrderHeader order : orders) {
    List<OrderLine> lines =
            orderLineDao.findByOrderId(order.id());
    result.add(new OrderWithLines(
            order.id(), order.customerName(), lines));
}
```

Each `findByOrderId` call typically executes:

```sql
SELECT line_id, order_id, product_name, quantity, unit_price
FROM order_lines
WHERE order_id = ?
ORDER BY line_id;
```

Number of SQL queries for a page of `N` orders:

\[
Q(N) = 1 + N
\]

If `findByOrderId` also calls `DataSource.getConnection()` and closes its connection per order, the program adds many extra **connection borrow/return** cycles. A connection pool lowers the cost of opening physical connections, but **does not eliminate the 50 SQL executions**.

Even when reusing **one `Connection` and one `PreparedStatement`** across the loop, the algorithm remains N+1: one prepared statement executed repeatedly via `executeQuery()` still generates many round-trips to the DBMS.

## 5. Approach 1: Use `JOIN` to Fetch Data in One Query

For relationships that combine cleanly, a SQL `JOIN` is the first option to evaluate:

```sql
SELECT
    o.order_id,
    c.full_name,
    l.line_id,
    l.product_name,
    l.quantity,
    l.unit_price
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS l
    ON l.order_id = o.order_id
WHERE o.order_id > ?
ORDER BY o.order_id, l.line_id;
```

Here:

- `JOIN customers` fetches the customer name in the same query, avoiding an extra lookup per order.
- `LEFT JOIN order_lines` keeps orders **with no order lines**; the `l.*` columns are SQL `NULL` in that case.
- An order with multiple lines appears multiple times in `ResultSet`, **one result row per order–line pair**.

With the sample data, `ResultSet` has four rows:

| `order_id` | `full_name` | `line_id` | `product_name` |
| --- | --- | --- | --- |
| 101 | Minh | 1001 | Bàn phím |
| 101 | Minh | 1002 | Chuột |
| 102 | Lan | 1003 | Màn hình |
| 103 | Minh | `NULL` | `NULL` |

During mapping, you must **group rows sharing the same `order_id` into one parent object**. One way uses `LinkedHashMap<Long, MutableOrder>` to preserve order and append children row by row:

```java
// Illustrative code inside a ResultSet loop;
// MutableOrder is an application class aggregating parent + child list.
Map<Long, MutableOrder> grouped = new LinkedHashMap<>();

while (rs.next()) {
    long orderId = rs.getLong("order_id");
    String customerName = rs.getString("full_name");

    MutableOrder order = grouped.computeIfAbsent(
            orderId,
            id -> new MutableOrder(id, customerName));

    long lineId = rs.getLong("line_id");
    if (!rs.wasNull()) {  // LEFT JOIN may yield no child row.
        order.addLine(new OrderLine(
                lineId,
                orderId,
                rs.getString("product_name"),
                rs.getInt("quantity"),
                rs.getBigDecimal("unit_price")));
    }
}
```

The snippet illustrates the **grouping algorithm**, not a standalone Java class: `MutableOrder` and `OrderLine` must be declared in your application code. Reading `full_name` **before the lambda** is intentional because JDBC getters throw checked `SQLException`, which cannot be called directly inside `computeIfAbsent` without exception handling.

Key point: `JOIN` avoids N+1 **but repeats parent data on every row of `ResultSet`**. Fewer SQL trips can still be heavy when a one-to-many relation has many children.

### Warning: Paginating Over a One-to-Many `JOIN`

This is an easy bug that corrupts data:

```sql
-- DO NOT use for "10 orders" when joining multiple order_lines!
SELECT o.order_id, l.line_id
FROM orders o
LEFT JOIN order_lines l ON l.order_id = o.order_id
ORDER BY o.order_id
LIMIT 10;
```

`LIMIT 10` here caps **10 post-JOIN rows**, not **10 orders**. If one order has 10 lines, the page may contain **only one order** and can even truncate its child list mid-way.

With PostgreSQL, you can **select the page of orders first**, then join order lines:

```sql
WITH selected_orders AS (
    SELECT o.order_id, c.full_name
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_id > ?
    ORDER BY o.order_id
    LIMIT ?
)
SELECT p.order_id, p.full_name,
       l.line_id, l.product_name, l.quantity, l.unit_price
FROM selected_orders p
LEFT JOIN order_lines l ON l.order_id = p.order_id
ORDER BY p.order_id, l.line_id;
```

This selects **`pageSize` parent orders** before expanding into child lines. Even so, returned volume can still be large if one order has very many lines. Moreover, CTE efficiency and execution plans depend on DBMS and version; inspect the actual `EXPLAIN`.

## 6. Approach 2: Load Parents and Children in **Two Grouped Queries**

For paginated lists with a one-to-many relationship, **batch fetching via `IN`** is often easier to control:

1. Query 1 fetches **up to N parent orders**, joining customers because a many-to-one relation does not multiply order rows.
2. Collect the page's `order_id` values into a list.
3. Query 2 fetches **all order lines for those orders** with `WHERE order_id IN (?, ?, ...)`.
4. Group lines by `order_id` in a `Map` and attach them to each order; orders without lines get an empty list.

```mermaid
flowchart LR
    A["Query 1: N orders + customer"] --> B["N order_ids"]
    B --> C["Query 2: WHERE order_id IN (...)"]
    C --> D["Map order_id -> List<OrderLine>"]
    D --> E["Assemble exact N OrderWithLines"]
```

In this case, the SQL query count **does not scale directly with N**:

\[
Q(N) =
\begin{cases}
1 & N = 0 \\
2 & N > 0 \text{ and fits within the ID list limit}
\end{cases}
\]

If exceeding the DBMS/driver parameter limit requires splitting into `k` chunks, total queries become `1 + k`, still typically much lower than `1 + N` with reasonable chunk sizes.

## 7. Complete JDBC Code: N+1-Free DAO with Keyset Pagination

The example below uses **Java 17+**, a `DataSource` configured with a PostgreSQL driver, the schema from section 3, and parameterized `PreparedStatement`s. It pages orders using `order_id > lastSeenOrderId` (*keyset pagination*) and queries order lines **at most once** for a non-empty page.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import javax.sql.DataSource;

public final class OrderPageDao {
    public record OrderLine(
            long lineId,
            long orderId,
            String productName,
            int quantity,
            BigDecimal unitPrice) {}

    public record OrderWithLines(
            long orderId,
            String customerName,
            List<OrderLine> lines) {}

    private record OrderHeader(long id, String customerName) {}

    private final DataSource dataSource;

    public OrderPageDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderWithLines> findNextPage(
            long lastSeenOrderId, int pageSize) throws SQLException {
        if (lastSeenOrderId < 0) {
            throw new IllegalArgumentException("lastSeenOrderId must be >= 0");
        }
        if (pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException(
                    "pageSize must be in range 1..200");
        }

        // Same Connection for both queries.
        try (Connection connection = dataSource.getConnection()) {
            List<OrderHeader> headers =
                    loadHeaders(connection, lastSeenOrderId, pageSize);

            if (headers.isEmpty()) {
                // Avoid executing an empty IN () query.
                return List.of();
            }

            Map<Long, List<OrderLine>> linesByOrder =
                    loadLinesForPage(connection, headers);

            List<OrderWithLines> result =
                    new ArrayList<>(headers.size());

            // Preserve the page's parent order sequence.
            for (OrderHeader order : headers) {
                result.add(new OrderWithLines(
                        order.id(),
                        order.customerName(),
                        List.copyOf(linesByOrder.get(order.id()))));
            }
            return List.copyOf(result);
        }
    }

    private static List<OrderHeader> loadHeaders(
            Connection connection, long lastSeenId, int limit)
            throws SQLException {
        String sql = """
                SELECT o.order_id, c.full_name
                FROM orders o
                JOIN customers c
                    ON c.customer_id = o.customer_id
                WHERE o.order_id > ?
                ORDER BY o.order_id
                LIMIT ?
                """;

        List<OrderHeader> headers = new ArrayList<>();
        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            ps.setLong(1, lastSeenId);
            ps.setInt(2, limit);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    headers.add(new OrderHeader(
                            rs.getLong("order_id"),
                            rs.getString("full_name")));
                }
            }
        }
        return headers;
    }

    private static Map<Long, List<OrderLine>> loadLinesForPage(
            Connection connection, List<OrderHeader> headers)
            throws SQLException {
        // Placeholder count comes from headers.size().
        // NEVER concatenate order_id values directly into SQL.
        String placeholders = String.join(
                ",", Collections.nCopies(headers.size(), "?"));

        String sql = "SELECT line_id, order_id, product_name, "
                + "quantity, unit_price FROM order_lines "
                + "WHERE order_id IN (" + placeholders + ") "
                + "ORDER BY order_id, line_id";

        Map<Long, List<OrderLine>> grouped = new HashMap<>();
        for (OrderHeader order : headers) {
            grouped.put(order.id(), new ArrayList<>());
        }

        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            for (int i = 0; i < headers.size(); i++) {
                ps.setLong(i + 1, headers.get(i).id());
            }

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    long orderId = rs.getLong("order_id");

                    List<OrderLine> destination =
                            grouped.get(orderId);
                    if (destination == null) {
                        throw new SQLException(
                                "Order line does not belong to selected page");
                    }

                    destination.add(new OrderLine(
                            rs.getLong("line_id"),
                            orderId,
                            rs.getString("product_name"),
                            rs.getInt("quantity"),
                            rs.getBigDecimal("unit_price")));
                }
            }
        }
        return grouped;
    }
}
```

**Note on building the `IN` string:** The dynamic SQL string joins only `?` placeholders generated by the program, **never concatenating `orderId` values from data**. All ID values are bound via `PreparedStatement.setLong(...)`, preventing SQL injection and formatting bugs. Lists of varying lengths generate SQL strings with different `?` counts; cap page size to avoid excessive SQL variations and exceeding DBMS bind parameter limits.

Invocation example:

```java
OrderPageDao dao = new OrderPageDao(dataSource);

List<OrderPageDao.OrderWithLines> page =
        dao.findNextPage(0L, 50);

for (OrderPageDao.OrderWithLines order : page) {
    System.out.printf(
            "Order %d, customer=%s, lineCount=%d%n",
            order.orderId(), order.customerName(), order.lines().size());
}
// Sample data output:
// Order 101, customer=Minh, lineCount=2
// Order 102, customer=Lan,  lineCount=1
// Order 103, customer=Minh, lineCount=0
```

For the three-order page and sample data, the DAO runs **two `executeQuery()` calls**, not four. When the page is empty, only the parent query runs, avoiding `WHERE order_id IN ()` which is invalid syntax on many DBMSs.

### Why Does the Example Share One `Connection`?

- Both queries serve a single business call, avoiding redundant pool borrow/return operations between them.
- If a **consistent snapshot** is needed, both can run in one read-only transaction with an appropriate isolation level; a single `Connection` **does not create a stable snapshot** when auto-commit is enabled.
- A connection can be reused from the service layer if transaction boundaries belong to the service/transaction manager; in that case, give the DAO an overload accepting `Connection` instead of having each repository open its own connection.

**Do not assume sharing a connection fixes all race conditions.** Under PostgreSQL `READ COMMITTED`, two `SELECT` statements can observe different snapshots if concurrent transactions commit in between. If a new line is inserted after the parent query and before the child query, it can appear on the returned page. When the app needs an immutable dataset, define the isolation level and snapshot semantics for your exact DBMS.

## 8. Choosing `JOIN` vs. Grouped Queries

No single SQL solution fits every relationship:

| Strategy | Typical Query Count | Strengths | Trade-offs |
| --- | --- | --- | --- |
| **Single `JOIN`** for many-to-one | 1 | No row multiplication per order when FKs are right; simple mapping | Must choose proper join type and indexes |
| **Single `LEFT JOIN`** for orders and lines | 1 | Fetches all data in one trip | Repeats parent columns on every row; awkward post-join pagination |
| **Parent query + `IN` for children** | 2 for non-empty page | Clean parent pagination, no repeated parent columns | Two DB trips; placeholder list, Java grouping |
| **Parent query + `k` child chunks** | 1 + k | Bounds `IN` size, controls memory/driver limits | More round-trips on very large pages |
| **Aggregate SQL `COUNT/SUM`** | 1 or 2 | Transfers only summary data actually needed | Does not retrieve individual child details |
| **Child query per parent** | 1 + N | Easy to write if there are only a few parents | Usually creates N+1 and latency scaling with page size |

**One JOIN is not always cheaper than two queries.** If an order has thousands of lines or you join multiple one-to-many relations, returned row counts swell and parent columns repeat. The goal is **minimizing total cost** across SQL, network, memory, and mapping—not minimizing query counts just for aesthetics.

### Avoiding "Cartesian Explosion" When Joining Multiple Child Sets

Suppose an order has:

- **8** order lines;
- **6** discount coupons;
- **5** shipment records.

A single `JOIN` across all three one-to-many sets on `order_id` can generate **8 × 6 × 5 = 240** intermediate rows for **a single order**, even though there are only **19** distinct child records.

Solutions:

- Split into separate grouped queries per relation: orders, order lines, coupons, shipments.
- Only join one-to-one/many-to-one relations whose output row counts stay bounded.
- If only summaries are needed, pre-aggregate in SQL before joining: `GROUP BY order_id` or aggregated subqueries/CTEs.

## 9. If You Only Need Counts or Totals, Do Not Fetch All Child Rows

An order listing screen sometimes shows only **line count** and **total value**, without line details. In that case, an aggregate query can be cheaper than fetching every line:

```sql
SELECT
    o.order_id,
    c.full_name,
    COALESCE(t.line_count, 0) AS line_count,
    COALESCE(t.total_amount, 0) AS total_amount
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
LEFT JOIN (
    SELECT
        order_id,
        COUNT(*) AS line_count,
        SUM(quantity * unit_price) AS total_amount
    FROM order_lines
    GROUP BY order_id
) t ON t.order_id = o.order_id
WHERE o.order_id > ?
ORDER BY o.order_id
LIMIT ?;
```

This is an illustrative PostgreSQL query returning one row per order on the page. However, depending on the query plan, the DBMS may aggregate many order lines **outside the page** before joining. For large datasets, select the page of orders first in a CTE and aggregate only lines matching that page; check `EXPLAIN (ANALYZE, BUFFERS)` in a test environment with representative data.

If the business frequently queries order totals, maintaining a consistently updated total column or a summary table can help, at the trade-off of keeping write paths accurate.

## 10. Parameter Limits and `IN` List Sizing

The second-query `IN (?, ?, ...)` pattern must respect practical constraints:

1. **Maximum bind parameters** vary by DBMS, driver, and protocol. Never assume every database accepts tens of thousands of `?` placeholders.
2. Some DBMSs impose specific limits on `IN` expression size or SQL statement length.
3. Queries with too many IDs can also slow down parse/optimize time or pull too many child rows into heap.
4. Always guard against `IN ()` when the page is empty.

Example chunking an ID list into groups of at most 500 items (illustrative; pick size per DBMS and real measurements):

```java
int chunkSize = 500;
for (int from = 0; from < orderIds.size(); from += chunkSize) {
    int to = Math.min(from + chunkSize, orderIds.size());
    List<Long> ids = orderIds.subList(from, to);

    // Call batch-fetch DAO once for this ids chunk.
    // Do not issue a separate query per id.
}
```

With PostgreSQL, you can sometimes use `WHERE order_id = ANY (?)` passing a `java.sql.Array` via `Connection.createArrayOf(...)`, or use a temporary table for very large lists. Those options are **dialect- and driver-specific**; do not force `ARRAY` APIs onto MySQL or SQL Server if support differs.

With a page capped at 200 orders as in section 7, the parameter count is already **bounded at the API layer**. If you must process hundreds of thousands of orders, iterate page by page rather than building one gigantic `IN`.

## 11. Pagination, Ordering, and Mutating Data

Cutting query counts is one thing; returning the right parents and children is another.

### 11.1. Keyset Pagination

The pattern in section 7 uses:

```sql
SELECT ...
FROM orders o
WHERE o.order_id > ?
ORDER BY o.order_id
LIMIT ?;
```

This is *keyset pagination*. To fetch the next page, pass `lastSeenOrderId` as the **ID of the last order on the previous page**, not the number of child rows read. When the sort key is non-unique, include a deterministic tie-breaker in `ORDER BY` and the cursor predicate.

### 11.2. Parents Must Not Vanish When They Have No Children

If order `103` has no lines, the DAO must return `lines = []`. With a single SQL JOIN, use `LEFT JOIN` and check whether `line_id` is SQL `NULL`. With two queries, initialize an empty list for **every ID on the page** before populating child lines.

### 11.3. Consistency Between Two Queries

Two independent queries can observe different states if another transaction commits modifications in between. If you need a consistent snapshot, run both inside a read-only transaction with suitable isolation, such as `REPEATABLE READ` in PostgreSQL:

```java
int oldIsolation = connection.getTransactionIsolation();
boolean oldAutoCommit = connection.getAutoCommit();

// Principle pattern: set isolation before running transaction SQL.
connection.setTransactionIsolation(
        Connection.TRANSACTION_REPEATABLE_READ);
connection.setReadOnly(true);
connection.setAutoCommit(false);

try {
    // SELECT parent page and SELECT child batch on the SAME Connection.
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
} finally {
    // In production code, restore connection/pool state safely
    // only after confirming the transaction has ended.
}
```

The snippet illustrates **transaction principles**, not a complete production method: the app must restore `readOnly`, `isolation`, and `autoCommit` to their pre-borrow values and handle uncertain commit/cleanup failures. Never copy it into production without those safeguards. `REPEATABLE READ` and snapshot semantics depend on the DBMS; PostgreSQL only allows changing certain transaction properties before the first query executes.

Across pages read in **separate transactions**, even keyset pagination does not guarantee an immutable point-in-time snapshot across an entire export. If a strict point-in-time report is needed, use a dedicated snapshot, export, or versioning mechanism.

## 12. Do `fetchSize`, Connection Pools, and Batch DML Solve N+1?

Several useful JDBC optimizations **do not replace fixing the query algorithm**:

| Technique | What It Helps With | Eliminates N+1? |
| --- | --- | --- |
| `Statement.setFetchSize(100)` | Hint for rows fetched per trip within **one `ResultSet`** | **No**; still N `executeQuery()` calls |
| Pooled `DataSource` | Cuts physical connect overhead and bounds concurrent connections | **No**; still N SQL statements |
| Reusing `PreparedStatement` | Avoids recreating statement objects, may aid parse/plan per driver/DBMS | **No** if still executed per ID |
| `PreparedStatement.addBatch()/executeBatch()` | Groups write/update operations into batches | **Not automatically** usable to merge `SELECT`s returning multiple `ResultSet`s |
| `JOIN` or `IN` batch fetch | Loads related rows in one or a few queries | **Yes**, when designed properly |
| SQL aggregate | Computes totals inside DBMS instead of transferring all child rows | **Potentially**, if UI needs only totals |

For instance, `ps.setFetchSize(50)` can reduce memory when scanning a huge `ResultSet` on a supporting driver. Yet if a loop opens 50 separate `ResultSet`s of a few rows each, `fetchSize` cannot fix N+1.

`addBatch` is primarily meant for repeated `INSERT`/`UPDATE`/`DELETE` operations, not as a portable tool to combine multiple `SELECT` calls into one ID-grouped result.

## 13. Measuring and Proving That N+1 Was Eliminated

A performance change should be confirmed by **actual query counts** and **business output**, not just one fast run on a developer laptop.

### 13.1. Counting SQL Statements per Request

For a page of `N` orders:

| Parent Orders | N+1 DAO | Two-Query DAO |
| ---: | ---: | ---: |
| 0 | 1 | 1 |
| 1 | 2 | 2 |
| 10 | 11 | 2 |
| 50 | 51 | 2 |
| 200 | 201 | 2 |

These counts assume each child fetch runs one SQL with no hidden side queries. Measure via statement logging, a JDBC monitoring proxy, DAO-layer metrics, or DBMS monitoring tools.

**Clear N+1 signature:** `SELECT` counts grow nearly linearly with parent count. If raising page size from 10 to 100 increases statements from 11 to 101, examine the fetching strategy.

### 13.2. Measuring Latency and Resource Consumption

Track:

- SQL statement count and `executeQuery()` count per request.
- **p50/p95/p99** latency as page size increases.
- Round-trips to DBMS, server execution time, CPU, and I/O.
- Returned rows, network bytes transferred, and heap allocated while materializing objects.
- `active/pending` connections and connection hold duration per request.
- Query plans and index effectiveness on foreign keys (`order_lines.order_id`).

DBMS `EXPLAIN` / `EXPLAIN ANALYZE` explains slow SQL, yet must be paired with app-level observation: **50 fast queries** can still cause high p95 due to combined network and pool overhead.

Do not conclude from a single measurement: include warm-up, representative data, concurrency, and network topology close to production. A very wide `JOIN` might use fewer round-trips yet burn more DBMS CPU/memory; compare total cost.

## 14. Correctness Testing When Optimizing DAOs

Replacing N+1 with batch fetching can alter ordering or misassign relations if mapping is sloppy. Integration tests should cover:

| Case | Expectation |
| --- | --- |
| Empty page | One parent query, no `IN ()` call, returns `[]` |
| Order with zero lines | Returns order with `lines=[]` |
| Order with multiple lines | No duplicated parent order objects, lines in proper order |
| Multiple orders with distinct lines | Never attaches lines from order A to order B |
| Same customer across multiple orders | Accurate name without per-order customer queries |
| Lines with decimal money | Exact `BigDecimal`, never converted through `double` |
| Page size outside API bounds | Rejects invalid input, avoids oversized `IN` lists |
| Page 1 and page 2 | No duplicates or gaps from broken join/cursor mapping |
| Data changes between the two SELECTs | Output matches chosen isolation semantics |
| One-to-many JOIN with `LIMIT` | Test catches truncated child lists |
| SQL count for `N = 1, 10, 50` | Two-query DAO does not scale to `1 + N` queries |
| SQL exception in child query | Connection/statement/result set close cleanly; never returns partial results as success |

The final check is **comparing the entire output structure** between old and new implementations on a fixed dataset while confirming SQL counts drop as intended. Use integration tests against a real DBMS to verify query plans, parameter limits, and transaction/driver behavior.

## 15. Common N+1 Optimization Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating ID list directly into SQL | SQL injection risk, formatting bugs, poor plan reuse | Generate `?` placeholders, bind IDs with `setLong` |
| Using `INNER JOIN` when children may be absent | Drops orders with zero lines | Use `LEFT JOIN` or grouped child fetch |
| Applying `LIMIT` right after a one-to-many JOIN | Truncates child lines, shrinks parents per page | Paginate parents before joining |
| Adding `DISTINCT` to "fix N+1" | Does not cut loop queries, can hide mapping bugs | Fix fetching strategy rather than slapping on `DISTINCT` |
| Joining multiple `1:N` relations simultaneously | Cartesian row explosion | Fetch each relation in separate grouped queries |
| Failing to initialize empty lists for each parent | Returns `null` or omits childless parents | Pre-populate `Map` with all parent keys mapped to `[]` |
| Building a huge `IN` list | Hits bind limits or degrades query plan | Chunk/page IDs or use DB-specific mechanisms |
| Switching to batching while opening new connections per child chunk | Connection churn, possible inconsistency | Share suitable connection/transaction |
| Assuming one connection guarantees a snapshot | Data can shift between two `SELECT`s | Set explicit isolation when needed |
| Raising only `fetchSize` or pool size | Does not reduce N SQL executions | Fix query structure first |
| Fetching all child rows when only totals are needed | Transfers wasted data and bloats heap | Aggregate in SQL and project needed columns only |

## 16. Implementation Checklist

Before marking a JDBC DAO free of N+1:

1. **Identify exact loading needs:** which relations and fields does one screen/API require?
2. **Count actual queries:** as parent count grows, does SQL count scale like `1 + N`?
3. **Inspect loops and mappers:** are there `executeQuery()` or DAO calls hidden inside `for` loops?
4. **Pick the right strategy:** `JOIN` for non-multiplying relations; `LEFT JOIN` or batch fetch for one-to-many; SQL aggregation when only totals are needed.
5. **Protect parent pagination:** never accidentally cap post-JOIN child rows.
6. **Parameterize `IN`:** generate only `?` placeholders, never concatenate values; handle empty pages and parameter limits.
7. **Map completely:** childless parents remain present, children map to the right parent in deterministic order.
8. **Maintain transaction consistency as needed:** sharing a `Connection` alone is not enough when snapshots across multiple `SELECT`s matter.
9. **Verify indexes and plans:** especially child-table foreign keys and filter predicates.
10. **Measure multiple dimensions:** SQL count, p95, DB CPU, network, heap, and connection hold time; avoid optimizing a single metric blindly.
11. **Test edge cases and concurrency:** empty pages, large 1-to-N fan-out, multiple relations, concurrent updates between `SELECT`s.

**Key takeaway:** N+1 in JDBC happens when a DAO reads **a list of parents and queries children individually for each parent**. Connection pools, `PreparedStatement` reuse, and `fetchSize` do not change the `1 + N` nature. Design queries around **sets**: an appropriate `JOIN`, a page-scoped `IN` fetch for children, or DBMS-side aggregation—while safeguarding pagination, mapping accuracy, and transaction isolation. Good performance reduces total cost **while still returning accurate data**.
