# Grouping Multiple Rows into a One-to-Many Relationship in JDBC

## Learning objectives

When using **JDBC** to access a relational database, `ResultSet` results are always flat rows: each `rs.next()` call advances to one row. Meanwhile, Java models often want a parent object containing multiple child objects—for example, an `Order` containing a `List<OrderItem>`. This lesson in the **Record Mapping** chapter explains how to group multiple SQL rows into a **one-to-many** relationship using standard JDBC APIs, covering `DataSource`, `PreparedStatement`, `ResultSet`, resource management, and error handling.

After this lesson, you will be able to:

- Recognize why a `JOIN` repeats a parent record's data across multiple rows.
- Group rows by **parent primary key**, creating exactly one parent object and attaching its child objects.
- Preserve parents **without children** when using `LEFT JOIN`; handle `NULL` in the child key accurately.
- Write a Java mapper with proper resource management, parameterized SQL, and deterministic result ordering.
- Analyze common risks: losing parents via wrong filters, duplicate children, N+1 queries, broken pagination, and memory cost.

## 1. Why does one parent object appear across multiple rows?

Suppose an order-management application has two tables:

- `orders(id, customer_id, order_code)`: each row is an order.
- `order_items(id, order_id, sku, quantity)`: each row is an item; `order_id` is a foreign key referencing `orders.id`.

An order can have **0, 1, or many** items. This relationship can be visualized as:

```mermaid
erDiagram
    orders ||--o{ order_items : contains
    orders {
        bigint id PK
        bigint customer_id
        varchar order_code
    }
    order_items {
        bigint id PK
        bigint order_id FK
        varchar sku
        integer quantity
    }
```

Suppose a `LEFT JOIN` query returns the following rows:

| order_id | order_code | item_id | item_sku | item_quantity |
| ---: | --- | ---: | --- | ---: |
| 101 | ORD-101 | 501 | KEYBOARD-01 | 2 |
| 101 | ORD-101 | 502 | MOUSE-02 | 1 |
| 102 | ORD-102 | `NULL` | `NULL` | `NULL` |
| 103 | ORD-103 | 503 | MONITOR-03 | 1 |

There are **4 SQL rows**, yet the domain data contains only **3 orders**:

```json
[
  {
    "id": 101,
    "orderCode": "ORD-101",
    "items": [
      { "id": 501, "sku": "KEYBOARD-01", "quantity": 2 },
      { "id": 502, "sku": "MOUSE-02", "quantity": 1 }
    ]
  },
  { "id": 102, "orderCode": "ORD-102", "items": [] },
  {
    "id": 103,
    "orderCode": "ORD-103",
    "items": [
      { "id": 503, "sku": "MONITOR-03", "quantity": 1 }
    ]
  }
]
```

Key point: **one `ResultSet` row does not necessarily correspond to one parent object**. The first and second rows share `order_id = 101` and must contribute to the same `Order` object. The row with `item_id = NULL` still represents a valid order, just with an empty `items` list.

If you loop through `ResultSet` and create `new Order(...)` on every row, the application creates two orders with ID 101; if you take only the first row per order, the application drops items.

## 2. Fetching data with `LEFT JOIN` and column aliases

Query for a single customer:

```sql
SELECT
    o.id         AS order_id,
    o.order_code AS order_code,
    i.id         AS item_id,
    i.sku        AS item_sku,
    i.quantity   AS item_quantity
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.id
WHERE o.customer_id = ?
ORDER BY o.id, i.id;
```

Explanation of choices:

1. **`LEFT JOIN`** preserves parent rows even when no child rows exist. Using `INNER JOIN` would omit orders without items.
2. **`WHERE o.customer_id = ?`** filters parents by a parameter bound via `PreparedStatement`. Never concatenate input data directly into SQL strings.
3. **`AS order_id` and `AS item_id`** avoid colliding `id` columns; do not use `SELECT *` when mapping data across multiple tables.
4. **`ORDER BY o.id, i.id`** defines parent and child order. `LinkedHashMap` during mapping preserves the encounter order of each parent, while child lists preserve insertion order.
5. **`i.id`** is the child's primary key. When no child row exists, its SQL value is `NULL`, allowing detection of the empty-list case.

When filtering items, pay attention to **where the condition is placed**. For example, fetching only items with positive quantity while still displaying orders that have no matching items:

```sql
SELECT o.id AS order_id, i.id AS item_id
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.id
   AND i.quantity > 0
WHERE o.customer_id = ?;
```

Placing `i.quantity > 0` in `WHERE` instead of `ON` eliminates rows where `i` is `NULL`; as a result, parents without matching children are dropped. If the business goal is **only to fetch orders that have matching items**, filtering by the child is a different intent and should be expressed clearly with `EXISTS` or `INNER JOIN`.

## 3. Algorithm for grouping rows by parent key

We need two structures:

- `Map<Long, MutableOrder>`: looks up already-created orders by `order_id`.
- `List<OrderItem>` inside each `MutableOrder`: collects children in result order.

For each `rs.next()`:

1. Read `order_id` and look up the parent object in the `Map`.
2. If not present yet, create an accumulator/builder object and put it into the `Map`.
3. Read `item_id`. If it is **not SQL `NULL`**, create an `OrderItem` and append it to the parent's list.
4. After reading the entire `ResultSet`, convert the accumulators into Java DTOs/records to return.

```mermaid
flowchart TD
    A["rs.next(): read one row"] --> B["Look up parent in Map by order_id"]
    B --> C{"Parent exists?"}
    C -->|No| D["Create parent with empty items list"]
    C -->|Yes| E["Reuse existing parent"]
    D --> F["Read item_id"]
    E --> F
    F --> G{"Is item_id SQL NULL?"}
    G -->|No| H["Create OrderItem and add to items"]
    G -->|Yes| I["Keep current items"]
    H --> J{"More rows?"}
    I --> J
    J -->|Yes| A
    J -->|No| K["Convert parents to List of Order"]
```

**The grouping key must be a stable unique identifier.** Do not group by `order_code` if uniqueness is not guaranteed, and certainly not by customer name or row position. If the primary key spans multiple columns, use a composite key representing all of them.

Using `LinkedHashMap` preserves parent order by first appearance. `HashMap` also supports fast key lookups but does not guarantee iteration order. Child list order depends on SQL's `ORDER BY` rather than relying on incidental database output order.

## 4. Complete Java example: mapping `Order` and `OrderItem`

This example uses **Java 17+**, `record` for output data, `DataSource` to obtain connections, `PreparedStatement` for parameterized queries, and `ResultSet` for sequential reading. Tables are assumed to have primary and foreign keys as in section 1, along with appropriate constraints on required columns.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<Order> findByCustomerId(long customerId) throws SQLException {
        String sql = """
            SELECT
                o.id         AS order_id,
                o.order_code AS order_code,
                i.id         AS item_id,
                i.sku        AS item_sku,
                i.quantity   AS item_quantity
            FROM orders AS o
            LEFT JOIN order_items AS i
                ON i.order_id = o.id
            WHERE o.customer_id = ?
            ORDER BY o.id, i.id
            """;

        Map<Long, MutableOrder> byOrderId = new LinkedHashMap<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    long orderId = rs.getLong("order_id");

                    MutableOrder order = byOrderId.get(orderId);
                    if (order == null) {
                        order = new MutableOrder(
                            orderId,
                            rs.getString("order_code")
                        );
                        byOrderId.put(orderId, order);
                    }

                    long itemId = rs.getLong("item_id");
                    // Must check immediately after getLong("item_id").
                    if (!rs.wasNull()) {
                        order.items.add(new OrderItem(
                            itemId,
                            rs.getString("item_sku"),
                            rs.getInt("item_quantity")
                        ));
                    }
                }
            }
        }

        List<Order> result = new ArrayList<>(byOrderId.size());
        for (MutableOrder row : byOrderId.values()) {
            result.add(new Order(
                row.id,
                row.orderCode,
                List.copyOf(row.items)
            ));
        }
        return List.copyOf(result);
    }

    private static final class MutableOrder {
        final long id;
        final String orderCode;
        final List<OrderItem> items = new ArrayList<>();

        MutableOrder(long id, String orderCode) {
            this.id = id;
            this.orderCode = orderCode;
        }
    }

    public record Order(long id, String orderCode, List<OrderItem> items) {
    }

    public record OrderItem(long id, String sku, int quantity) {
    }
}
```

### Why use a temporary accumulator class?

`record` works well as an output object because it represents a clear data record, yet an inner list can still be mutated if a shared `ArrayList` is kept. The example builds the result through `MutableOrder` and then uses `List.copyOf(...)` to return a list that **cannot be modified via its list API**. `OrderItem` itself is a record, so elements expose no directly mutable fields either.

This separates two phases: **stateful data accumulation** while reading rows, followed by **publishing completed data** to the application layer. If a project targets Java 8 or Java 11, replace `record` with ordinary DTO classes and Java text blocks with concatenated SQL strings; the grouping algorithm stays identical.

### Distinguishing SQL `NULL` from `0`

`ResultSet.getLong("item_id")` returns `0` when the SQL column is `NULL`, so the code **must not** use `if (itemId != 0)` to detect whether a child row exists. You must call `rs.wasNull()` **immediately after** the corresponding getter before reading another column; alternatively, use a wrapper type with `getObject("item_id", Long.class)` if the driver supports it as expected.

A `LEFT JOIN` row with `item_id = NULL` must create or retain the parent with an empty child list. **Never create a fake `OrderItem`** with ID 0 or all-`null` fields.

In this example, `item_quantity` is assumed `NOT NULL` when a child row exists. If that column can genuinely be `NULL`, use `Integer` together with `getObject` or `wasNull()` to distinguish empty values from quantity 0. Similarly, if the parent primary key is unexpectedly `NULL`, treat it as corrupt data or a broken query rather than silently grouping multiple rows under key 0.

### Resources and query errors

`try-with-resources` automatically closes `ResultSet`, `PreparedStatement`, and `Connection` even if mapping throws `SQLException`. The method returns results **after finishing all reads**, so nothing depends on an already closed `ResultSet`. `throws SQLException` lets callers decide how to handle, log, or translate failures into application errors; avoid catching exceptions and returning a partial list as though the query succeeded.

`DataSource` may be backed by a connection pool; the method does not assume a single connection shared across calls. If consistency across **multiple** queries is required, consider transactions and DBMS-specific isolation levels rather than expecting `try-with-resources` to provide a consistent snapshot on its own.

## 5. Verifying results and edge cases

With the data from section 1, the return value should look like:

| order_id | `items` size | Expected `item_id` values |
| ---: | ---: | --- |
| 101 | 2 | 501, 502 |
| 102 | 0 | None |
| 103 | 1 | 503 |

Cases to verify in integration tests:

| Data in DB | Expected result |
| --- | --- |
| Customer has no orders | Empty `List`, no fake `Order` |
| Order has 0 items | `Order` still returned with `items=[]` |
| Order has 1 item | 1 `Order` containing 1 `OrderItem` |
| Order has many items | 1 `Order` containing all items in order |
| Multiple orders share `order_code` with different keys | Still two distinct parents if primary keys differ |
| Row has a non-nullable column returning `NULL` | Detect data/schema mismatch; do not silently build bad DTO |

A one-to-many relationship does not imply every order always has at least one item. In `LEFT JOIN` queries, a parent row with `NULL` child columns is valid data and must be handled explicitly.

## 6. Why can duplicate children be added?

With just `orders` and `order_items`, if `order_items.id` is the primary key and the `JOIN` condition is accurate, each item appears once in the result above. However, when you `JOIN` **another to-many relationship** such as `order_coupons`, **row multiplication** can occur.

For example, suppose an order has **2 items** and **3 coupons**. Joining both child tables simultaneously can produce **2 × 3 = 6 rows** for the same order; naively appending an `OrderItem` on every row duplicates each item three times.

```sql
-- Illustrates row multiplication risk when joining two independent child sets.
SELECT o.id, i.id AS item_id, c.id AS coupon_id
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.id
LEFT JOIN order_coupons c ON c.order_id = o.id
WHERE o.id = ?;
```

Two common solutions:

**Approach A — Deduplicate by child key.** Inside each accumulator object, keep a `Set<Long> seenItemIds`; add an element only when `seenItemIds.add(itemId)` returns `true`:

```java
// Illustrative addition inside MutableOrder when the query risks row multiplication.
final java.util.Set<Long> seenItemIds = new java.util.HashSet<>();

// After reading itemId and confirming it is not SQL NULL:
if (order.seenItemIds.add(itemId)) {
    order.items.add(new OrderItem(itemId, sku, quantity));
}
```

You must deduplicate by **child primary key**, not SKU (two distinct line items can share the same SKU). This snippet illustrates a variant added to `MutableOrder`, not standalone runnable code without context.

**Approach B — Split queries per child collection.** Query the parent and each child table with separate queries, then attach by foreign key. This is often cleaner and reduces intermediate rows when there are multiple independent child lists.

SQL `DISTINCT` is not guaranteed to solve the problem: when `coupon_id` differs, each `(order_id, item_id, coupon_id)` tuple remains unique even though `item_id` repeats.

## 7. Performance: single JOIN, N+1, or two queries?

### 7.1. Single JOIN for one child collection

In the typical case with one one-to-many relationship and moderate data volume, **a single JOIN query** as in the main example is straightforward: fetch everything needed and group in a single pass.

Suppose there are `P` orders and `C` total items. With a `LEFT JOIN` to one child table, total returned rows are roughly `C + P0`, where `P0` is the number of orders with no items. Application-side grouping time averages **O(number of returned rows)** because `HashMap`/`LinkedHashMap` lookups are average constant time; result memory scales with the number of retained parents and children.

In exchange, each item drags repeated parent columns across the wire. For parents with many children and wide columns, repeated data can become significant. Select only the columns genuinely needed.

### 7.2. Avoiding N+1 queries

The following pattern creates **N+1 queries**: one query fetches N parents, and then each parent triggers another query for its children:

```java
// Problematic pattern for performance when N is large:
List<Order> orders = loadOrders(customerId); // 1 query
for (Order order : orders) {
    loadItemsForOrder(order.id());            // N more queries
}
```

Many database round-trips can cost more than a single `JOIN`. When a `JOIN` is inconvenient, an alternative is **loading parents in a batch, then loading children for the whole set of parent keys**:

```sql
SELECT id, order_code
FROM orders
WHERE customer_id = ?
ORDER BY id;

-- Once the needed IDs are known (e.g., 101, 102, 103):
SELECT id, order_id, sku, quantity
FROM order_items
WHERE order_id IN (?, ?, ?)
ORDER BY order_id, id;
```

The application must generate the exact number of `?` placeholders for the parent keys and bind each via `PreparedStatement`, handle an empty parent list separately, and chunk into batches when the DBMS limits `IN` parameter counts. Use a `Map<orderId, OrderBuilder>` to attach each child to its parent. When consistency across concurrent transactions is needed between the two reads, use a read transaction with appropriate DBMS isolation.

### 7.3. Be careful with pagination

Do not apply `LIMIT 10` directly to an `orders LEFT JOIN order_items` query and interpret it as "10 orders": SQL limits **10 JOIN rows**, which may include only part of the tenth order's items.

A common approach is:

1. Select a **page of parent keys** using a deterministic `ORDER BY` and your DBMS's pagination strategy.
2. Fetch all child rows for **precisely those parents in the page**, using either a second query or a JOIN against the paginated parent key set.
3. Group the data with the algorithm from section 3.

For very large datasets, consider page size, network latency, memory limits, and driver streaming/fetch-size capabilities. `setFetchSize(...)` is only a hint to the driver; actual execution depends on the DBMS, and if you ultimately build a `List<Order>` for everything, the application still holds the entire result structure in memory.

### 7.4. Indexes and ordering

Helpful indexes typically include `orders(customer_id, id)` and `order_items(order_id, id)` to support filtering, joins, and sorting; actual effectiveness must be verified against database execution plans. Do not rely on a DBMS "usually returning rows in primary-key order"; whenever list order matters to business logic, specify `ORDER BY` explicitly.

## 8. Design mistakes and how to fix them

| Problematic approach | Consequence | Fix |
| --- | --- | --- |
| Creating a new `Order` on every `rs.next()` | Parents are duplicated | Use a `Map` keyed by parent key |
| Grouping by display code or customer name | Different parents get merged | Use PK/unique identifier key |
| Using `INNER JOIN` when childless parents are needed | Empty orders disappear | Use `LEFT JOIN` |
| Checking `itemId != 0` to infer non-`NULL` | Confuses SQL `NULL` with real data or vice versa | Call `wasNull()` right after the getter |
| Reading another column before calling `wasNull()` | Checks the wrong last column | Check immediately after `getLong("item_id")` |
| Filtering child in `WHERE` of a `LEFT JOIN` | Parents without matching children vanish | Put condition in `ON` when parents must be kept |
| Joining multiple child tables and adding every row | Duplicate children from Cartesian product | Deduplicate by PK or split queries |
| Applying pagination to JOIN rows | Slices off part of a child collection | Paginate parents first |
| Running a query per parent for children | N+1 database round-trips | JOIN or batch query |
| Returning `ResultSet` outside connection scope | Cannot safely read once resources close | Finish mapping before returning |
| Catching `SQLException` and returning partial list | Mistakes incomplete data for success | Propagate failure to caller |

## 9. Practice exercises

1. Given three rows `(order_id=7, item_id=61)`, `(7, 62)`, and `(8, NULL)`, describe the number of `Order`s and the number of `OrderItem`s in each list. **Answer:** two `Order`s; order 7 has two children, order 8 has an empty list.
2. Change `LEFT JOIN` to `INNER JOIN` in section 1's example. **Result:** order 102 disappears because it has no matching items.
3. Write a condition selecting only items with `quantity >= 2` while still keeping orders that have no matching items. **Hint:** put the condition on `i` in the `ON` clause.
4. An order has 2 items and 4 coupons. How many rows can joining both child tables simultaneously produce, and why must you not add each `item_id` once per row? **Answer:** up to 8 rows; each item repeats across every coupon.
5. You need to display 20 orders with all items for each order: explain why `LIMIT 20` on the JOIN query can fail to satisfy this, and describe how to paginate parents first.

## Conclusion

Mapping a one-to-many relationship in JDBC requires **identifying the parent accurately by key**, **accumulating children across rows**, and **explicitly handling `NULL` child rows**. `ResultSet` supplies rows one by one; Java logic decides when to create a parent and when to only append a child. Using `PreparedStatement`, column aliases, appropriate `LEFT JOIN`s, explicit `ORDER BY`, and `try-with-resources` keeps mapping readable, safe, and predictable. When data grows large or involves multiple child relationships, choosing between a JOIN and batched queries depends on intermediate row counts, pagination needs, and the consistency guarantees your application requires.
