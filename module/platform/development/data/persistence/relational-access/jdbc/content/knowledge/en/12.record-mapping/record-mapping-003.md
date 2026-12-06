# Mapping Result Rows into Domain Objects

## 1. From SQL data rows to Java objects

When using **JDBC**, SQL statements return a `ResultSet`: a set of rows with database-defined columns and data types. Meanwhile, Java application business logic typically operates on objects such as `SalesOrder`, `Customer`, or `OrderItem`. **Record mapping** is the process of reading columns from a `ResultSet` row, converting them to appropriate Java types, and constructing an object that represents the data or rules of the domain.

For example, a SQL row with `id = 1001`, `total_amount = 240.50`, and `status = 'PAID'` is converted into a `SalesOrder` object with `id` of type `long`, `totalAmount` of type `BigDecimal`, and `status` of enum type `OrderStatus`.

A common structure:

```mermaid
flowchart LR
    A["SQL SELECT"] --> B["JDBC PreparedStatement"]
    B --> C["ResultSet: rows/columns"]
    C --> D["mapRow(ResultSet) function"]
    D --> E["Domain object"]
    E --> F["Business service"]
```

Mapping must address more than simply calling `getString()`:

- Reading the right columns and data types, avoiding precision loss during conversion.
- Handling SQL `NULL` values alongside required properties in the Java model.
- Turning stored values like the string `'PAID'` into domain concepts like `OrderStatus.PAID`.
- Constructing valid objects that satisfy domain invariants.
- Handling cases where a single object is assembled from multiple `JOIN` result rows.
- Keeping JDBC responsibilities within the data access layer so business code does not depend directly on `ResultSet`.

In this article, we use standard JDBC APIs such as `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. The Java examples use `record` (Java 17+) to represent immutable objects; on older Java versions, you can substitute classes with constructors and getters.

## 2. Creating sample data and a domain model

Suppose the application has an orders table:

```sql
CREATE TABLE sales_orders (
    id               BIGINT PRIMARY KEY,
    customer_id      BIGINT NOT NULL,
    total_amount     DECIMAL(14, 2) NOT NULL,
    status           VARCHAR(20) NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    note             VARCHAR(500),
    assigned_user_id BIGINT
);
```

Sample data rows:

| id | customer_id | total_amount | status | created_at | note | assigned_user_id |
|---|---|---|---|---|---|---|
| 1001 | 21 | 240.50 | `PAID` | `2026-11-10 14:20:00` | `Giao giờ hành chính` | `8` |
| 1002 | 21 | 90.00 | `NEW` | `2026-11-11 08:05:00` | `NULL` | `NULL` |

In Java, define the status type and the order object:

```java
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.Objects;

enum OrderStatus {
    NEW, PAID, CANCELLED
}

record SalesOrder(
        long id,
        long customerId,
        BigDecimal totalAmount,
        OrderStatus status,
        LocalDateTime createdAt,
        String note,
        Long assignedUserId
) {
    public SalesOrder {
        if (id <= 0 || customerId <= 0) {
            throw new IllegalArgumentException("ID must be positive");
        }
        Objects.requireNonNull(totalAmount, "totalAmount");
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(createdAt, "createdAt");
        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException("totalAmount must be >= 0");
        }
        if (assignedUserId != null && assignedUserId <= 0) {
            throw new IllegalArgumentException("assignedUserId must be positive");
        }
    }
}
```

The model choices are intentional:

- `BigDecimal` preserves monetary amounts as exact decimals; `double` can introduce floating-point rounding errors.
- `OrderStatus` restricts statuses to valid business values.
- `LocalDateTime` fits an illustration of a SQL `TIMESTAMP` column *without timezone information*. If the database stores absolute instants or `TIMESTAMP WITH TIME ZONE`, standardize on `Instant`/`OffsetDateTime` and timezone handling with the driver.
- `note` and `assignedUserId` may be `null` because their corresponding SQL columns allow `NULL`. `Long` is used instead of `long` for an optional ID.
- The `record` constructor validates constraints; an object cannot be created with a negative total or a missing status.

This is a **simple domain model**, independent of JDBC column names. In complex applications, value objects such as `OrderId`, `Money`, or domain factory methods can enforce deeper rules.

## 3. Reading a row from `ResultSet`

A query selects the required columns and assigns explicit aliases:

```sql
SELECT o.id AS order_id,
       o.customer_id,
       o.total_amount,
       o.status,
       o.created_at,
       o.note,
       o.assigned_user_id
FROM sales_orders o
WHERE o.id = ?;
```

`AS order_id` gives the result column a stable label, which is especially helpful when later `JOIN`ing another table that also has an `id` column.

Here is the mapping function for **exactly one current row**:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.math.BigDecimal;

final class OrderRowMapping {
    private OrderRowMapping() {}

    static SalesOrder mapOrder(ResultSet rs) throws SQLException {
        long id = rs.getLong("order_id");
        long customerId = rs.getLong("customer_id");
        BigDecimal totalAmount = rs.getBigDecimal("total_amount");
        String statusText = rs.getString("status");
        Timestamp createdTimestamp = rs.getTimestamp("created_at");
        String note = rs.getString("note");

        // Reading nullable BIGINT column: call wasNull() immediately after getLong().
        long assignedRaw = rs.getLong("assigned_user_id");
        Long assignedUserId = rs.wasNull() ? null : assignedRaw;

        if (totalAmount == null || statusText == null
                || createdTimestamp == null) {
            throw new SQLException("Required sales_orders column is NULL");
        }

        final OrderStatus status;
        try {
            status = OrderStatus.valueOf(statusText);
        } catch (IllegalArgumentException e) {
            throw new SQLException("Unknown order status: " + statusText, e);
        }

        try {
            return new SalesOrder(
                    id,
                    customerId,
                    totalAmount,
                    status,
                    createdTimestamp.toLocalDateTime(),
                    note,
                    assignedUserId
            );
        } catch (IllegalArgumentException e) {
            throw new SQLException("Invalid sales order data for id=" + id, e);
        }
    }
}
```

**`mapOrder` does not call `rs.next()`.** It assumes the `ResultSet` cursor is positioned on a valid row. Iterating over rows is the repository's responsibility, allowing a single mapping function to be reused across single-record queries, list queries, and `JOIN` results.

The `id` and `customer_id` columns are declared `NOT NULL`. In this example, the constructor checks that they are positive. If an actual schema allows an ID of 0 or another ID format, validation rules must follow the real data contract.

## 4. Writing a repository with `DataSource` and `PreparedStatement`

A repository handles querying and `ResultSet` iteration; `SalesOrder` knows nothing about connections, SQL statements, or column names. Example:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

final class OrderRepository {
    private final DataSource dataSource;

    OrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    Optional<SalesOrder> findById(long id) throws SQLException {
        String sql = """
                SELECT o.id AS order_id, o.customer_id, o.total_amount,
                       o.status, o.created_at, o.note, o.assigned_user_id
                FROM sales_orders o
                WHERE o.id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet rs = statement.executeQuery()) {
                return rs.next()
                        ? Optional.of(OrderRowMapping.mapOrder(rs))
                        : Optional.empty();
            }
        }
    }

    List<SalesOrder> findByCustomerId(long customerId) throws SQLException {
        String sql = """
                SELECT o.id AS order_id, o.customer_id, o.total_amount,
                       o.status, o.created_at, o.note, o.assigned_user_id
                FROM sales_orders o
                WHERE o.customer_id = ?
                ORDER BY o.created_at DESC, o.id DESC
                """;

        List<SalesOrder> orders = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    orders.add(OrderRowMapping.mapOrder(rs));
                }
            }
        }
        return orders;
    }
}
```

From a SQL row, `findById` returns `Optional<SalesOrder>`; if no row exists, it returns `Optional.empty()`. `findByCustomerId` uses `while (rs.next())` to add objects sequentially to the list, so no matches yield an empty list.

Notes:

1. `rs.next()` moves the cursor from before the first row to the next row. Never read columns before `next()` succeeds.
2. `PreparedStatement#setLong` binds SQL parameters safely by type; never concatenate input values into SQL strings.
3. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` on completion or error. If `DataSource` manages a pool, `Connection.close()` usually returns the connection to the pool.
4. Queries list only required columns rather than relying on `SELECT *`, reducing impact when table column order changes.
5. If multiple statements must participate in the same transaction, the repository must accept or share **a single `Connection`** managed by the transaction coordinator; operations running on two independent connections cannot be rolled back together.

## 5. Data type reference table and `NULL` handling

| SQL column type | Typical JDBC read call | Recommended Java type | Points to note |
|---|---|---|---|
| `BIGINT NOT NULL` | `rs.getLong("id")` | `long` | `getLong()` returns `0` on SQL `NULL`; know the column constraint. |
| `BIGINT NULL` | `getLong()`, then `wasNull()` | `Long` | Do not confuse `NULL` with numeric `0`. |
| `VARCHAR` | `rs.getString("name")` | `String` | Returns `null` if SQL is `NULL`. |
| `DECIMAL(p,s)` | `rs.getBigDecimal("amount")` | `BigDecimal` | Avoid going through `double` for financial data. |
| `INTEGER` | `rs.getInt("quantity")` | `int` or `Integer` | For nullable columns, check `wasNull()`. |
| `DATE` | `rs.getDate("due_date")` | `LocalDate` via `toLocalDate()` | Check for null before converting. |
| `TIMESTAMP` | `rs.getTimestamp("created_at")` | `LocalDateTime` via `toLocalDateTime()` | Agree on a timezone convention with the DBMS/driver. |
| `BOOLEAN` | `rs.getBoolean("active")` | `boolean` or `Boolean` | Check `wasNull()` if the column is nullable. |

Example handling `BIGINT NULL`:

```java
long value = rs.getLong("assigned_user_id");
Long assignedUserId = rs.wasNull() ? null : value;
```

`wasNull()` indicates whether **the most recently read column** had SQL `NULL`. Therefore, do not insert a `getString()`, `getInt()`, or any other column read between `getLong()` and `wasNull()`. Another option is `rs.getObject("assigned_user_id", Long.class)` if the driver supports that type mapping as expected; verify this with your actual driver/DBMS.

Example safely converting `DATE`:

```java
java.sql.Date sqlDate = rs.getDate("due_date");
java.time.LocalDate dueDate =
        sqlDate == null ? null : sqlDate.toLocalDate();
```

`getTimestamp()` returns `java.sql.Timestamp` or `null`. In `OrderRowMapping`, we check for null before calling `toLocalDateTime()`. If a timestamp column represents a global instant, choose a timezone convention and apply it consistently across the JDBC, domain, and API layers. `LocalDateTime` itself carries no offset or timezone information.

## 6. Mapper responsibilities and domain invariants

Applications commonly need two kinds of models:

- **Read model / DTO:** shaped close to SQL results, useful for lists or reports. It might contain only `id`, `status`, and `totalAmount` without loading full data.
- **Domain object:** represents a meaningful business concept and its invariants. For example, `SalesOrder` rejects negative totals or invalid statuses.

A mapper translates **storage representation** into **domain representation**. It should be responsible for reading columns, converting types, checking nulls, and calling constructors/factories. Decisions such as "send an email when an order is paid" or "can this order be cancelled" belong in the business layer, not inside the mapper.

When the `status` column contains `'UNKNOWN_VALUE'`, `OrderStatus.valueOf(...)` throws `IllegalArgumentException`. The mapping example above converts this into a `SQLException` containing the column details and root cause, so the data access layer reports that database data does not match the model. Production code can use a dedicated mapping exception; what matters is **not silently turning unknown values into a default status**.

Similarly, if a `NOT NULL` column unexpectedly returns null due to dirty data, schema drift, or a faulty query, detect the failure early instead of building an invalid object. Depending on application policy, legacy data recovery cases may require a separate read model with looser acceptance rules.

**Mapper function structure should stay simple:**

```java
static DomainType mapRow(ResultSet rs) throws SQLException {
    // 1. Read columns from the current row.
    // 2. Handle NULLs and convert types.
    // 3. Construct and return a valid domain object.
    // Do not call next(), open Connections, or write data.
    throw new UnsupportedOperationException("Structure illustration");
}
```

The snippet above only illustrates structure; `OrderRowMapping.mapOrder` in section 3 is a complete implementation.

## 7. When an object is mapped from multiple `JOIN` rows

One `ResultSet` row usually maps to one object when querying a single table. However, a **one-to-many** `JOIN` repeats the parent object's data across multiple rows.

Suppose an order items table is added:

```sql
CREATE TABLE order_items (
    id         BIGINT PRIMARY KEY,
    order_id   BIGINT NOT NULL,
    sku        VARCHAR(50) NOT NULL,
    quantity   INTEGER NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL,
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES sales_orders(id)
);
```

Order `1001` with two items returns two rows when `JOIN`ed:

| order_id | status | item_id | sku | quantity |
|---|---|---|---|---|
| 1001 | PAID | 501 | KEYBOARD | 1 |
| 1001 | PAID | 502 | MOUSE | 2 |

If you call `mapOrder(rs)` and add to a list on every `rs.next()`, the application creates **two `SalesOrder` objects with the same ID 1001**. That does not accurately represent one order having multiple items.

We can keep `SalesOrder` as the order object while introducing a structure holding its items:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record OrderItem(
        long id,
        long orderId,
        String sku,
        int quantity,
        BigDecimal unitPrice
) {
    public OrderItem {
        if (id <= 0 || orderId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item IDs/quantity");
        }
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Negative unit price");
        }
    }
}

record OrderDetails(SalesOrder order, List<OrderItem> items) {
    public OrderDetails {
        Objects.requireNonNull(order, "order");
        items = List.copyOf(items);
    }
}
```

The query uses `LEFT JOIN` to **keep orders that have no items yet**:

```sql
SELECT o.id AS order_id,
       o.customer_id,
       o.total_amount,
       o.status,
       o.created_at,
       o.note,
       o.assigned_user_id,
       i.id AS item_id,
       i.sku AS item_sku,
       i.quantity AS item_quantity,
       i.unit_price AS item_unit_price
FROM sales_orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.customer_id = ?
ORDER BY o.id, i.id;
```

Each row carries parent data and at most one item. When there is no item, the columns from `i` are `NULL`. The following code merges rows with the same `order_id` into **one** `OrderDetails`:

```java
// Additional imports:
// java.util.Map, java.util.LinkedHashMap, java.util.ArrayList,
// java.util.List, java.math.BigDecimal
// and add the following method/helper class to OrderRepository.

List<OrderDetails> findDetailsByCustomerId(long customerId)
        throws SQLException {
    String sql = """
            SELECT o.id AS order_id, o.customer_id, o.total_amount,
                   o.status, o.created_at, o.note, o.assigned_user_id,
                   i.id AS item_id, i.sku AS item_sku,
                   i.quantity AS item_quantity,
                   i.unit_price AS item_unit_price
            FROM sales_orders o
            LEFT JOIN order_items i ON i.order_id = o.id
            WHERE o.customer_id = ?
            ORDER BY o.id, i.id
            """;

    Map<Long, OrderBuilder> grouped = new LinkedHashMap<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                long orderId = rs.getLong("order_id");
                OrderBuilder builder = grouped.get(orderId);
                if (builder == null) {
                    builder = new OrderBuilder(OrderRowMapping.mapOrder(rs));
                    grouped.put(orderId, builder);
                }

                long itemId = rs.getLong("item_id");
                boolean missingItem = rs.wasNull();
                if (!missingItem) {
                    OrderItem item = new OrderItem(
                            itemId,
                            orderId,
                            rs.getString("item_sku"),
                            rs.getInt("item_quantity"),
                            rs.getBigDecimal("item_unit_price")
                    );
                    builder.items.add(item);
                }
            }
        }
    }

    List<OrderDetails> details = new ArrayList<>();
    for (OrderBuilder builder : grouped.values()) {
        details.add(new OrderDetails(builder.order, builder.items));
    }
    return details;
}

private static final class OrderBuilder {
    private final SalesOrder order;
    private final List<OrderItem> items = new ArrayList<>();

    private OrderBuilder(SalesOrder order) {
        this.order = order;
    }
}
```

In the snippet above:

1. `LinkedHashMap` keyed by `order_id` ensures parent data is initialized only once per order while preserving iteration order.
2. `rs.getLong("item_id")` followed by `rs.wasNull()` distinguishes a `LEFT JOIN` row with no item from a row with an actual item.
3. Each item is added to the corresponding builder. The final item list is immutable thanks to `List.copyOf` in `OrderDetails`.
4. The method returns an empty list when no orders exist; an order without items still appears with an empty `items` list.

**Do not conclude that every `JOIN` can be mapped one-object-per-row.** If a query joins two separate one-to-many relationships, row counts can multiply; in that case, deduplicate child records by ID or split the queries appropriately. For large result sets, grouping into a `Map` incurs memory cost proportional to the number of retained objects.

## 8. Common mapping errors

| Error | Cause | Fix |
|---|---|---|
| `SQLException: Column ... not found` | Column label differs from name used in `get...("...")`. | Use explicit aliases aligned with the mapper. |
| Reading wrong `id` in a `JOIN` | Multiple tables have `id`, query uses `SELECT *`. | `SELECT o.id AS order_id, i.id AS item_id` and read by alias. |
| `NULL` treated as `0` or `false` | Reading nullable column with `getLong/getInt/getBoolean` without checking. | Call `wasNull()` right after the read. |
| Inaccurate money values | Using `double` for `DECIMAL`. | Use `BigDecimal` end-to-end across reading and money math. |
| `NullPointerException` on timestamp column | Calling `toLocalDateTime()` when `getTimestamp()` returns null. | Check for null before converting, identify required columns. |
| List missing rows | Using a single `if (rs.next())` in a multi-row query. | Use `while (rs.next())` for lists. |
| Duplicate parent objects | One-to-many relationship repeats parent rows. | Group by parent key, append child records to a list. |
| Invalid enum | DB value is not in the Java enum. | Validate and throw a clear mapping error; manage data migrations. |
| Cannot access result after return | `ResultSet` was closed alongside `Connection`. | Map into Java objects before closing resources. |
| Many small queries causing slowness | Looping over parents and querying details per parent (N+1). | Consider `JOIN` with grouping or fetching children by ID set. |

A subtle mistake is **leaking infrastructure concerns into domain objects**, such as storing `ResultSet`, `Connection`, or SQL column names inside `SalesOrder`. `ResultSet` is tied to connection and cursor lifecycles and should not leave the repository. The mapper function should return an object holding all data needed for its use case.

## 9. Performance and design decisions

**Manual mapping** over `ResultSet` gives tight control over types, queries, and invariants, while requiring SQL and mapping code to stay synchronized. A centralized mapping function like `OrderRowMapping.mapOrder` avoids duplicating column-reading logic across repositories.

Some principles:

- **Select the right data:** only `SELECT` needed columns; for summary lists, consider a small read model instead of always building full aggregates.
- **Bound row counts:** paginate large datasets; `getFetchSize()`/`setFetchSize()` is a hint to the driver whose behavior must be verified in practice.
- **Avoid N+1:** instead of fetching 100 orders and running 100 item queries, consider one `JOIN` query or two queries by ID set merged in Java.
- **Watch `JOIN` size:** an order with many items produces many rows repeating parent columns. Large datasets may make grouped separate queries more efficient.
- **Preserve invariants:** always use appropriate constructors/factories. Do not bypass domain validation just to force invalid data into objects.
- **Structure errors:** `SQLException` reflects DB access/reading failures; mapping or domain rule violations should report clear causes and be handled at the appropriate layer. Avoid logging sensitive personal data in error messages.

**When to use a hand-written mapper?** When using plain JDBC, the model is reasonably sized, and fine-grained mapping control is desired. As a system grows, you may consider mapping libraries or an ORM, yet regardless of tool you must still understand the same fundamentals: nulls, types, multi-row relationships, domain validity, and query cost.

## 10. Verification exercises

On a test database, follow these steps:

1. Create `sales_orders` with two rows like the sample table, one row having `note` and `assigned_user_id` set to `NULL`. Read with `findById()`; verify required fields, `BigDecimal` values, and nullable `Long`.
2. Query a non-existent ID; verify `Optional.empty()`. Query by `customer_id = 21`; verify a two-element list in the exact `ORDER BY` sequence.
3. Insert two `order_items` for order `1001`, and zero items for order `1002`. Call `findDetailsByCustomerId(21)`; verify two `OrderDetails` objects with item counts of 2 and 0 respectively.
4. Intentionally insert a `status` value not present in `OrderStatus` in your test environment; verify the mapper fails clearly rather than falling back to a default status.
5. Test nullable `assigned_user_id`; confirm `NULL` does not turn into ID `0`. Then try a mismatched alias to observe the JDBC column-lookup error.

### Self-assessment

- Why should the `rs.next()` loop live outside `mapOrder`?
- If `assigned_user_id` returns `NULL`, why is `getLong()` alone insufficient?
- Why is `BigDecimal` better suited than `double` for `DECIMAL(14, 2)`?
- Why can a `LEFT JOIN` produce multiple rows for one order while still requiring **one** parent object?
- Should order status validation live in the domain or in SQL code? What is the mapper's responsibility when data is invalid?

### Key takeaway

In JDBC, `ResultSet` is the data representation at the database access layer; **the domain object is the representation the application uses to solve business problems**. A good mapper reads the right row, converts types accurately, handles `NULL`s, constructs valid objects, and leaves query control, connection lifecycle, and result iteration to the repository. When a query involves a one-to-many relationship, intentionally group multiple rows into an appropriate object structure instead of assuming every SQL row always corresponds to one parent object.
