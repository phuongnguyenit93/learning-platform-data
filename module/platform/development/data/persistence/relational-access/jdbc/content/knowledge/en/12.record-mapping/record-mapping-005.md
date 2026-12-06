# Mapping Joined Results with Absent Child Objects in JDBC

## 1. The problem to solve

When a Java application uses **JDBC** to access a relational database, `PreparedStatement` executes a SQL query and `ResultSet` returns flat data rows. However, Java models often contain parent–child relationships: a customer **may** have an optional profile; an order **may** have multiple line items or none at all.

When a query uses `LEFT JOIN`, the parent table row is still returned when no matching child record exists. In that case, the child table columns in `ResultSet` receive SQL `NULL`. The mapping logic must decide **whether to instantiate a child object or not** before reading the child's other attributes.

Example with an optional customer–profile relationship:

| `customer_id` | `customer_name` | `profile_id` | `profile_phone` | Correct interpretation |
|---:|---|---:|---|---|
| 10 | An | `NULL` | `NULL` | Customer An exists; **has no** profile |
| 11 | Bình | 81 | `NULL` | Customer Bình has profile 81; phone number **not yet provided** |
| 12 | Chi | 82 | 0912345678 | Customer Chi has profile 82 and a phone number |

The first two states are not equivalent: **having no child object** is different from **having a child object where one of its properties is `NULL`**.

This lesson belongs to the **Record Mapping** chapter of the JDBC module, focusing on using `ResultSet`, SQL joins, connection management via `DataSource`, parameterized queries, and error handling when building Java objects. After this lesson, you will be able to:

1. Distinguish a missing parent record, a parent missing a child, and a parent with nullable child columns.
2. Map a `LEFT JOIN` to an optional child object in a **1–0..1** relationship.
3. Group multiple SQL rows into a parent object containing a list of children in a **1–0..N** relationship.
4. Avoid creating "phantom" child objects, dropping parents when children are absent, duplicating parents/children, or corrupting `NULL` states.
5. Design SQL, Java code, and test cases that keep mapping maintainable.

## 2. Understanding `LEFT JOIN` semantics accurately

Suppose the customer–profile relationship looks like:

```text
customers                  customer_profiles
---------                  -----------------
id (PK)                    id (PK)
name                       customer_id (FK, UNIQUE)
                           phone (nullable)

customers (1) ---------- (0..1) customer_profiles
```

Query:

```sql
SELECT c.id    AS customer_id,
       c.name  AS customer_name,
       p.id    AS profile_id,
       p.phone AS profile_phone
FROM customers c
LEFT JOIN customer_profiles p
       ON p.customer_id = c.id
WHERE c.id = ?
```

- If the customer does not exist, the query returns **0 rows**.
- If the customer exists without a profile, the query returns **1 row** with non-`NULL` `customer_id` and `profile_id` equal to `NULL`.
- If the customer has a profile, `profile_id` is non-`NULL`; `profile_phone` may still be `NULL` if that column allows it.

`LEFT JOIN` preserves left-side rows and appends right-side columns when a match exists. It never synthesizes an "empty" row representing a non-existent customer.

### Why check the child object's key?

To determine whether a child table row exists, check a **non-nullable primary key** of the child table selected in the SQL query (for example, `p.id AS profile_id`). Do not infer existence from `phone`, `description`, `date_of_birth`, or any nullable business attribute.

| Condition in `ResultSet` | Conclusion |
|---|---|
| `profile_id IS NULL` | No profile row matched the `LEFT JOIN` |
| `profile_id IS NOT NULL`, `profile_phone IS NULL` | Profile exists; `phone` field has no value yet |
| No `rs.next()` | No result row, either because the customer does not exist or was filtered out |

**Prerequisite:** `profile_id` genuinely comes from a key column on the child table that cannot be `NULL` in a valid child row. If the query does not select the key, add the key or an explicit existence marker rather than guessing existence from nullable attributes.

## 3. Mapping a 1–0..1 relationship: create the child only when the key is present

With Java 17+, you can represent the result using `record`:

```java
public record ProfileView(long id, String phone) {}

public record CustomerView(long id, String name, ProfileView profile) {}
```

Here, `CustomerView` follows the convention that `profile == null` means the customer **has no** profile. That is a DTO design choice, not a mandatory JDBC rule. If the application wants clearer expression, the service layer API can use a presence/absence wrapper such as `Optional<ProfileView>` consistently.

### 3.1. Single-row mapper

The following example assumes `ResultSet` has already been moved to a valid row via `rs.next()`:

```java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class CustomerRowMapper {
    public record ProfileView(long id, String phone) {}
    public record CustomerView(long id, String name, ProfileView profile) {}

    public static CustomerView map(ResultSet rs) throws SQLException {
        long customerId = rs.getLong("customer_id");
        if (rs.wasNull()) {
            throw new SQLException("Missing customer_id key");
        }

        long profileId = rs.getLong("profile_id");
        boolean hasProfile = !rs.wasNull(); // check immediately after getLong

        ProfileView profile = hasProfile
                ? new ProfileView(
                        profileId,
                        rs.getString("profile_phone"))
                : null;

        return new CustomerView(
                customerId,
                rs.getString("customer_name"),
                profile
        );
    }
}
```

**Note on `rs.wasNull()`:** `ResultSet.getLong(...)` returns `0` when the SQL value is `NULL`, which looks like a valid `long` value that might exist in data. Therefore, call `rs.wasNull()` **immediately after the getter just called** to see whether that read encountered SQL `NULL`. You cannot rely on `profileId == 0` alone.

In the `hasProfile == false` branch, the code skips creating `ProfileView` altogether. In the other branch, `phone` may be `null`, yet `ProfileView` is still created because the profile row genuinely exists.

### 3.2. Distinguishing a non-existent customer

After binding parameters and executing the query, the caller of the mapper must check first:

```java
try (ResultSet rs = statement.executeQuery()) {
    if (!rs.next()) {
        return Optional.empty(); // customer not found
    }

    CustomerRowMapper.CustomerView customer = CustomerRowMapper.map(rs);
    return Optional.of(customer);
}
```

This snippet illustrates **the result-reading portion** of a method returning `Optional<CustomerRowMapper.CustomerView>`; `statement` is an already prepared `PreparedStatement`, and `java.util.Optional` must be imported. For a unique-key query, data constraints must guarantee at most one profile per customer. If the relationship is actually 1–N, reading only the first row will **drop child records**; you must apply the grouping technique in the next section.

### 3.3. Never create a "default profile" to mask absence

The following code has a bug:

```java
// Wrong: creates ProfileView even when LEFT JOIN matched no child row.
ProfileView profile = new ProfileView(
        rs.getLong("profile_id"),
        rs.getString("profile_phone")
);
```

When `profile_id = NULL`, `getLong` returns `0`; `ProfileView(0, null)` becomes a **phantom object**. This bug can propagate into saving data, displaying incorrect statuses, or breaking business checks that test `profile != null`.

## 4. Mapping a 1–0..N relationship: group rows by parent, add only real children

With an order and multiple line items, `LEFT JOIN` can yield **multiple SQL rows for the same parent**. If an order has no line items yet, there is still one result row with `NULL` in the line-item columns.

Example:

| `order_id` | `order_code` | `line_id` | `line_product_name` | Desired outcome |
|---:|---|---:|---|---|
| 501 | OD-501 | 901 | Keyboard | Order 501 contains line 901 |
| 501 | OD-501 | 902 | Mouse | Order 501 also contains line 902 |
| 502 | OD-502 | `NULL` | `NULL` | Order 502 exists, line list is **empty** |

You cannot create a new `OrderView` for **every** SQL row: doing so produces two orders with ID 501. Nor can you unconditionally add a `LineView`: doing so gives order 502 a fake line item.

### 4.1. Table schema and parameterized SQL

Suppose the application has two tables:

```sql
CREATE TABLE orders (
    id          BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code  VARCHAR(40) NOT NULL
);

CREATE TABLE order_lines (
    id           BIGINT PRIMARY KEY,
    order_id     BIGINT NOT NULL REFERENCES orders(id),
    product_name VARCHAR(200) NOT NULL,
    quantity     INTEGER NOT NULL,
    unit_price   DECIMAL(18, 2) NOT NULL
);
```

Query fetching a customer's orders along with their optional line items:

```sql
SELECT o.id            AS order_id,
       o.order_code    AS order_code,
       li.id           AS line_id,
       li.product_name AS line_product_name,
       li.quantity     AS line_quantity,
       li.unit_price   AS line_unit_price
FROM orders o
LEFT JOIN order_lines li ON li.order_id = o.id
WHERE o.customer_id = ?
ORDER BY o.id, li.id
```

`?` is bound via `PreparedStatement.setLong`, safely parameterizing `customer_id`. Clear column names and aliases also prevent the mapper from reading the wrong column when both tables have an `id` column.

### 4.2. Complete example with `DataSource` and `ResultSet`

The following reads data using standard JDBC APIs, keeps each order once in a `LinkedHashMap`, adds a line item only when `line_id` is present, and returns immutable child lists:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class OrderQueryService {
    public record LineView(
            long id,
            String productName,
            int quantity,
            BigDecimal unitPrice
    ) {}

    public record OrderView(
            long id,
            String code,
            List<LineView> lines
    ) {}

    private static final class OrderAccumulator {
        final long id;
        final String code;
        final List<LineView> lines = new ArrayList<>();

        OrderAccumulator(long id, String code) {
            this.id = id;
            this.code = code;
        }

        OrderView toView() {
            return new OrderView(id, code, List.copyOf(lines));
        }
    }

    private final DataSource dataSource;

    public OrderQueryService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderView> findOrdersForCustomer(long customerId)
            throws SQLException {
        String sql = """
                SELECT o.id            AS order_id,
                       o.order_code    AS order_code,
                       li.id           AS line_id,
                       li.product_name AS line_product_name,
                       li.quantity     AS line_quantity,
                       li.unit_price   AS line_unit_price
                FROM orders o
                LEFT JOIN order_lines li ON li.order_id = o.id
                WHERE o.customer_id = ?
                ORDER BY o.id, li.id
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);

            try (ResultSet rs = statement.executeQuery()) {
                Map<Long, OrderAccumulator> byOrderId =
                        new LinkedHashMap<>();

                while (rs.next()) {
                    // Parent table is on the left side of LEFT JOIN.
                    long orderId = rs.getLong("order_id");
                    if (rs.wasNull()) {
                        throw new SQLException("Missing order_id");
                    }

                    OrderAccumulator order = byOrderId.get(orderId);
                    if (order == null) {
                        order = new OrderAccumulator(
                                orderId,
                                rs.getString("order_code")
                        );
                        byOrderId.put(orderId, order);
                    }

                    // Child table is on the right side of LEFT JOIN: may be absent.
                    long lineId = rs.getLong("line_id");
                    boolean hasLine = !rs.wasNull();
                    if (!hasLine) {
                        continue;
                    }

                    int quantity = rs.getInt("line_quantity");
                    if (rs.wasNull()) {
                        throw new SQLException(
                                "line_quantity is NULL at line_id=" + lineId);
                    }

                    String productName = rs.getString("line_product_name");
                    BigDecimal unitPrice = rs.getBigDecimal("line_unit_price");
                    if (productName == null || unitPrice == null) {
                        throw new SQLException(
                                "Order line missing data at line_id=" + lineId);
                    }

                    order.lines.add(new LineView(
                            lineId,
                            productName,
                            quantity,
                            unitPrice
                    ));
                }

                List<OrderView> result = new ArrayList<>();
                for (OrderAccumulator order : byOrderId.values()) {
                    result.add(order.toView());
                }
                return result;
            }
        }
    }
}
```

#### Algorithm walkthrough

1. **Read each SQL row:** `while (rs.next())`.
2. **Find or create parent:** use `order_id` as the key in `LinkedHashMap`. Order 501 appears across multiple SQL rows but gets only one `OrderAccumulator`.
3. **Check child key:** read `line_id` and call `wasNull()` immediately. If `NULL`, keep the parent and skip creating a line item.
4. **Create child when present:** read line-item fields, reject invalid `NULL`s per table contract, and append `LineView` to the parent.
5. **Package result:** convert each accumulator into an `OrderView` and use `List.copyOf` to prevent unintended modification of child lists.

`DataSource` provides connections; `try-with-resources` guarantees `ResultSet`, `PreparedStatement`, and `Connection` are closed when done or when `SQLException` occurs. Transaction and connection management belong to the application's data-layer design; the mapper can be extracted out of the query class if multiple methods need to reuse it.

**With the sample data:** the result consists of two `OrderView` objects, where order 501 has two `LineView`s and order 502 has `lines = []`. If no orders match `customer_id`, the result is an empty list of orders.

### 4.3. Why do 1–N results usually use an empty list?

In a 1–N relationship, `lines = []` expresses "the order has **0** lines", whereas `lines = null` typically forces extra null checks before loops and count operations. For a 1–0..1 relationship, a `profile = null` field is a natural way to express that the child object does not exist yet.

| Relationship | Typical Java representation | When child is absent |
|---|---|---|
| 1–0..1 | `CustomerView(..., ProfileView profile)` | `profile == null` or an agreed optional representation |
| 1–0..N | `OrderView(..., List<LineView> lines)` | `lines.isEmpty()` |
| Missing parent record | Return type at query layer | `Optional.empty()` for single-parent queries, or `List.of()` for multi-parent queries |

Do not confuse **missing parent**, **missing child**, and **child with a `NULL` property**: these three states carry distinct business meanings.

## 5. Common mistakes when joining tables

### 5.1. Putting child filter conditions in `WHERE`

Consider the requirement to fetch **all orders**, along with any line items where `quantity > 0`. The following query is prone to error:

```sql
-- Wrong if you want to keep orders with no matching line items.
SELECT o.id AS order_id, li.id AS line_id
FROM orders o
LEFT JOIN order_lines li ON li.order_id = o.id
WHERE o.customer_id = ?
  AND li.quantity > 0
```

When there are no line items, `li.quantity` is `NULL`, `li.quantity > 0` does not evaluate to `TRUE`, and the parent row is dropped from the result. For the requirement above, place the child condition inside `ON`:

```sql
SELECT o.id AS order_id, li.id AS line_id
FROM orders o
LEFT JOIN order_lines li
       ON li.order_id = o.id
      AND li.quantity > 0
WHERE o.customer_id = ?
```

Now an order with no matching lines is still returned with `line_id = NULL`. If the business requirement is **only fetch orders that have matching lines**, filtering in `WHERE` may be intentional; choose based on actual semantics.

### 5.2. Checking every child column for `NULL`

Do not write logic like "if `phone` is `null` then there is no profile". An existing profile can legitimately lack a phone number. Checking the child key (or a clearly designed existence flag) is far more consistent and prevents dropping valid objects.

If the child table uses a **composite key**, make sure the query selects all key components and build matching detection logic accordingly. Never use an arbitrary nullable attribute as an existence key.

### 5.3. Failing to handle `NULL` from primitive getters

`getLong`, `getInt`, and `getBoolean` return default primitive values when reading SQL `NULL`; `wasNull()` reports whether the most recent read was `NULL`. When nullability must be preserved, use wrapper types like `Long` and corresponding conversion logic. `getObject(column, Long.class)` can be useful when the driver supports that conversion, though you should still test against your actual driver and SQL types.

### 5.4. Duplicating children when joining multiple 1–N relationships

Example:

```sql
SELECT o.id, li.id AS line_id, note.id AS note_id
FROM orders o
LEFT JOIN order_lines li ON li.order_id = o.id
LEFT JOIN order_notes note ON note.order_id = o.id
```

If an order has 2 line items and 3 notes, the result can contain **6 rows** for that order. The simple mapper above would add the same `LineView` multiple times if applied unchanged to this query.

You can handle this by:

- Tracking seen keys **per parent and per child type** (e.g., `Set<Long> lineIds` and `Set<Long> noteIds`) before appending to each list.
- Splitting into separate queries for parents, line items, and notes by ID set and assembling in Java, especially when multiple 1–N joins cause an excessively large Cartesian product.
- Considering aggregate queries or DBMS-specific result structures, provided you understand how they map and driver support.

The rule **"group parents by key and create children when the child key is present"** still holds; with multiple joins, add child deduplication if the join generates multiple rows for the same child.

### 5.5. Confusing aliases or column names

Tables often share field names like `id`, `name`, or `created_at`. Writing `SELECT o.id, li.id` and calling `rs.getLong("id")` easily leads to reading the wrong column. Use specific aliases like `order_id` and `line_id` and read consistently by alias.

`ResultSetMetaData` can inspect column labels in dynamic queries, yet it cannot automatically decide that `line_id = NULL` means "do not create `LineView`"; parent–child rules belong in the mapper or data contract.

## 6. Designing around business requirements

### Is the child genuinely optional, or is the record invalid?

A relationship allowing zero children is a valid data state—for instance, a customer who has not created a profile, or a draft order with no items added yet. Model this explicitly using `null`, `Optional`, or an empty list as appropriate.

Conversely, when `line_id` **is present** yet `line_quantity` is `NULL` despite a `NOT NULL` schema constraint, that signals dirty data or a broken query contract. The mapper should raise an error rather than dropping the child or substituting `quantity = 0`.

### Distinguishing filtered children from having no children

An order that has line items in the database—all filtered out by a condition in `ON`—will appear as an order with **0 matching lines**. The DTO then describes **the subset selected by the query**, not an assertion that the order has zero lines anywhere in the database. Method names and API documentation should reflect that scope, such as `findOrdersWithPositiveQuantityLines`.

### One query or multiple queries?

| Approach | When appropriate | Points to watch |
|---|---|---|
| One `LEFT JOIN` reading parent and children | Moderate list sizes, single 1–N relationship, want to avoid multiple round-trips | Repeats parent columns per row; requires grouping and absent-child handling |
| Query parents, then query children by **ID set** | Multiple child collections, paginated parents, avoiding row multiplication across multiple 1–N joins | Must stitch by key and consider transactional consistency |
| Query each parent then each child individually | Very few parents or special requirements | With many parents, prone to the **N+1 query** problem, increasing DB round-trips |

For large result sets, holding all `OrderView` objects in memory costs memory proportional to parent and child counts. You can paginate parents, process in batches, or stream result rows. Applying `LIMIT` directly on a 1–N join limits **post-join SQL rows**, which can slice a single order's item list in half. To paginate parents, typically select the page of parent keys first and then fetch their corresponding children.

## 7. Testing the mapping

Test against a database and driver close to production, because data-type behavior, nullability, and metadata depend on SQL/driver implementation. Minimal test cases:

| Case | Input data | Expectation |
|---|---|---|
| No parent | No customer/order matches `WHERE` | `Optional.empty()` or empty list |
| Parent present, child absent | Customer without profile; order without lines | Parent still present; `profile = null` or `lines = []` |
| Child present, nullable attribute | Profile exists with `phone = NULL` | `ProfileView` created, `phone = null` |
| Parent with one child | One order with one line | One parent, one child |
| Parent with many children | One order with multiple lines | One parent, all children, no duplicate parent |
| Interleaved parents | Multiple orders for the same customer | Lines grouped under the right `order_id` |
| Filtered children while keeping parent | All lines fail the `ON` condition | Parent retained, zero matching children |
| Multiple 1–N relationships | Rows multiplied by multiple `LEFT JOIN`s | No duplicate children when deduplication is in place |
| Abnormal data | Child key present, required field is `NULL` | Fails appropriately without creating incomplete object |

When testing, assert on **Java object structure and values**, not just SQL row counts. For example, two SQL rows sharing `order_id = 501` must produce **one** `OrderView` containing **two** lines. Also try reordering columns in `SELECT` while keeping aliases intact to confirm the mapper relies on labels rather than column indices.

## 8. Takeaways and practice

When handling a `ResultSet` from a `LEFT JOIN`, proceed in order:

1. Identify which table is the **parent** and verify the query conditions actually preserve parent rows.
2. Check whether any result rows exist. Zero rows differs from a parent with zero children.
3. Use a **non-nullable key of the child table** to determine if a child row exists in the result; call `wasNull()` immediately after primitive getters.
4. For 1–0..1, create a child object when the key is present; otherwise represent absence per the DTO contract.
5. For 1–0..N, group parents by key and append children only when the child key has a value; use an empty list when no children exist.
6. When joining multiple child collections or paginating, guard against duplicate children and sliced child lists.

**Practice exercise:** extend the order example to return only lines with `quantity > 1` while still keeping orders that have no matching lines. Try moving the condition from `ON` to `WHERE` and explain why the parent count changes. Next, add an `order_notes` relationship, reproduce duplicated `LineView` entries, and use a per-order `Set<Long>` to avoid adding the same line multiple times. Most importantly, test the case where a child exists but **one child attribute is `NULL`**: never confuse it with an absent child.
