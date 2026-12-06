# Avoiding Duplicate Objects When JOIN Results Multiply Rows in JDBC

When mapping SQL query results into Java objects, a common mistake is creating a new parent object **for every row of `ResultSet`**, even when multiple rows describe the same parent record. This bug stands out most clearly when querying `JOIN`s on one-to-many relationships: a customer has multiple orders, a post has multiple comments, or an invoice has multiple line items.

This lesson belongs to the **Record Mapping** chapter of **JDBC**. The goal is to read `ResultSet` using standard APIs, create **one Java object per primary key of the parent record**, attach the right child objects, and avoid duplicating children when a query contains multiple one-to-many relationships. The examples use `DataSource`, `PreparedStatement`, parameterized SQL, `ResultSet`, and Java data structures; no ORM is needed.

## 1. Why does a JOIN create multiple rows for the same record?

Suppose the database has two tables:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    active BOOLEAN NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    order_code VARCHAR(40) NOT NULL
);
```

> The DDL above uses illustrative data types and syntax; it may need adjustment depending on your DBMS. The main relationship to note is `orders.customer_id` referencing `customers.id`.

Suppose the existing data is:

**`customers`**

| id | full_name | active |
| ---: | --- | --- |
| 1 | An | true |
| 2 | Bình | true |

**`orders`**

| id | customer_id | order_code |
| ---: | ---: | --- |
| 101 | 1 | A-01 |
| 102 | 1 | A-02 |

Query:

```sql
SELECT
    c.id AS customer_id,
    c.full_name AS customer_name,
    o.id AS order_id,
    o.order_code AS order_code
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
ORDER BY c.id, o.id;
```

Returns the logical result:

| customer_id | customer_name | order_id | order_code |
| ---: | --- | ---: | --- |
| 1 | An | 101 | A-01 |
| 1 | An | 102 | A-02 |
| 2 | Bình | `NULL` | `NULL` |

Three SQL rows, yet only **two customers**. Information for customer `1` appears twice because this customer has two orders. That is how a one-to-many JOIN result is represented; the `customers` record in the database was not duplicated on its own.

Desired object model:

```text
Customer(id=1, name="An")
  ├── Order(id=101, code="A-01")
  └── Order(id=102, code="A-02")

Customer(id=2, name="Bình")
  └── orders = []
```

The number of `Customer` objects should be **2**, while the number of `ResultSet` rows is **3**. You cannot treat the SQL row count as the number of parent entities.

## 2. Wrong mapping: creating a new parent on every `next()`

The following code has a bug if the goal is to return a list of customers, each containing all of its orders:

```java
List<Customer> customers = new ArrayList<>();

while (rs.next()) {
    Customer customer = new Customer(
            rs.getLong("customer_id"),
            rs.getString("customer_name"));

    long orderId = rs.getLong("order_id");
    if (!rs.wasNull()) {
        customer.addOrder(new Order(
                orderId, rs.getString("order_code")));
    }
    customers.add(customer);
}
```

With the data above, that code produces:

```text
Customer(1) → [Order(101)]
Customer(1) → [Order(102)]  // Customer 1 is created a second time
Customer(2) → []
```

Even if you override `equals()`/`hashCode()` on `Customer` and then call `distinct()` or convert to a `Set`, the problem remains unsolved: the two `Customer(1)` instances hold **two different child lists**. Dropping one object would lose an order. To aggregate accurately, you must reuse the same parent object **while reading row by row**.

## 3. Core solution: a primary key → parent object map

The idea is to maintain an *identity map* scoped to **a single query result mapping**:

```text
Map<customerId, Customer>

Row 1: customerId=1 → absent  → create Customer(1), add Order(101)
Row 2: customerId=1 → present → reuse Customer(1), add Order(102)
Row 3: customerId=2 → absent  → create Customer(2), no Order

Result: [Customer(1), Customer(2)]
```

Steps for each row:

1. Read the parent primary key (e.g., `customer_id`).
2. Look it up in the `Map`. If absent, create the parent object and store it immediately in the `Map`.
3. Read the child key; if the child exists, add it to the child collection of the parent obtained from the `Map`.
4. After iterating through the entire `ResultSet`, return the `Map` values as a list.

`LinkedHashMap` is very useful because it preserves **first-seen order of parent keys**; paired with `ORDER BY`, results stay deterministic. `HashMap` also looks up keys quickly, but does not guarantee iteration order. Primary key values (`long`, `UUID`, or an appropriate composite key) define identity; do not use customer names, which can collide or change.

## 4. Complete example: one-to-many mapping with `DataSource` and `ResultSet`

The following example targets Java 8 or newer. `Customer` is the parent object with a list of `Order`s. The repository opens a connection, runs a `PreparedStatement`, and reads rows in a single pass without issuing extra SQL queries inside the loop:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Customer> findActiveCustomersWithOrders()
            throws SQLException {
        String sql =
                "SELECT c.id AS customer_id, " +
                "c.full_name AS customer_name, " +
                "o.id AS order_id, " +
                "o.order_code AS order_code " +
                "FROM customers c " +
                "LEFT JOIN orders o ON o.customer_id = c.id " +
                "WHERE c.active = ? " +
                "ORDER BY c.id, o.id";

        Map<Long, Customer> customersById = new LinkedHashMap<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setBoolean(1, true);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    long customerId = rs.getLong("customer_id");

                    Customer customer = customersById.get(customerId);
                    if (customer == null) {
                        customer = new Customer(
                                customerId, rs.getString("customer_name"));
                        customersById.put(customerId, customer);
                    }

                    long orderId = rs.getLong("order_id");
                    if (!rs.wasNull()) {
                        customer.addOrder(new Order(
                                orderId, rs.getString("order_code")));
                    }
                }
            }
        }

        return new ArrayList<>(customersById.values());
    }

    public static final class Customer {
        private final long id;
        private final String fullName;
        private final List<Order> orders = new ArrayList<>();

        public Customer(long id, String fullName) {
            this.id = id;
            this.fullName = fullName;
        }

        public long getId() {
            return id;
        }

        public String getFullName() {
            return fullName;
        }

        public List<Order> getOrders() {
            return Collections.unmodifiableList(orders);
        }

        private void addOrder(Order order) {
            orders.add(order);
        }
    }

    public static final class Order {
        private final long id;
        private final String orderCode;

        public Order(long id, String orderCode) {
            this.id = id;
            this.orderCode = orderCode;
        }

        public long getId() {
            return id;
        }

        public String getOrderCode() {
            return orderCode;
        }
    }
}
```

Applied to the sample data, the method returns two `Customer` objects. `Customer(1)` has two `Order` elements, while `Customer(2)` has an empty list.

Key points:

- **Reusing the parent:** `customersById.get(customerId)` is what prevents duplicates; only call `new Customer(...)` when the key is absent.
- **`LEFT JOIN` and `NULL` child key:** if a customer has no orders, `order_id` is SQL `NULL`. `getLong(...)` returns `0` for `NULL`, so you must call **`rs.wasNull()` immediately after reading**. Do not check `orderId != 0`, because `0` is not a general JDBC signal for `NULL`.
- **Clear column names:** aliases `customer_id` and `order_id` prevent confusion when both tables have an `id` column.
- **Resources:** `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` even when a `SQLException` occurs; with a connection pool, `close()` usually returns the connection to the pool.
- **Parameterized SQL:** `?` and `setBoolean(1, true)` illustrate parameter binding. For user-supplied values, never concatenate them directly into SQL strings.
- **Ordering:** `ORDER BY c.id, o.id` together with `LinkedHashMap` returns customers and orders ordered by ID. Without `ORDER BY`, the row order returned by the database is not guaranteed.

> In this **one parent → one child collection** query, each order appears once if `orders.id` is a unique key and no other JOIN multiplies rows. Thus only the parent object needs deduplication. When a query joins another child collection, you must deduplicate **the child objects as well**, as shown next.

## 5. JOINing multiple one-to-many relationships: row multiplication

Suppose each customer has **2 orders** and **3 addresses**. A query joining both collections at once:

```sql
SELECT
    c.id AS customer_id,
    c.full_name AS customer_name,
    o.id AS order_id,
    o.order_code AS order_code,
    a.id AS address_id,
    a.city AS address_city
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
LEFT JOIN customer_addresses a ON a.customer_id = c.id
ORDER BY c.id, o.id, a.id;
```

For a customer with orders `101`, `102` and addresses `201`, `202`, `203`, the result yields **2 × 3 = 6 rows**:

| customer_id | order_id | address_id |
| ---: | ---: | ---: |
| 1 | 101 | 201 |
| 1 | 101 | 202 |
| 1 | 101 | 203 |
| 1 | 102 | 201 |
| 1 | 102 | 202 |
| 1 | 102 | 203 |

If you keep one `Customer(1)` yet add `Order` and `Address` on **every row**, the object will contain six order entries and six address entries, whereas the real data has only two orders and three addresses. That is the case of **duplicating child collections**.

### Deduplicating each child collection by primary key

Maintain a set of seen child keys **per parent and per relationship**:

```java
Map<Long, CustomerAggregate> customersById = new LinkedHashMap<>();
Map<Long, Set<Long>> seenOrderIds = new HashMap<>();
Map<Long, Set<Long>> seenAddressIds = new HashMap<>();

while (rs.next()) {
    long customerId = rs.getLong("customer_id");
    CustomerAggregate customer = customersById.get(customerId);
    if (customer == null) {
        customer = new CustomerAggregate(
                customerId, rs.getString("customer_name"));
        customersById.put(customerId, customer);
    }

    long orderId = rs.getLong("order_id");
    if (!rs.wasNull()
            && seenOrderIds.computeIfAbsent(
                    customerId, id -> new HashSet<>()).add(orderId)) {
        customer.addOrder(new Order(
                orderId, rs.getString("order_code")));
    }

    long addressId = rs.getLong("address_id");
    if (!rs.wasNull()
            && seenAddressIds.computeIfAbsent(
                    customerId, id -> new HashSet<>()).add(addressId)) {
        customer.addAddress(new Address(
                addressId, rs.getString("address_city")));
    }
}
```

This is the **core mapper snippet**, assuming the query above is being read via `ResultSet rs`, `Map`, `Set`, `HashMap`, `HashSet`, and `LinkedHashMap` are imported, and model classes `CustomerAggregate`, `Order`, and `Address` provide the called constructors/methods. Unlike the complete repository example in section 4, this replaces **the data-processing loop** when adding the address relationship; `CustomerAggregate` holds both lists.

`Set.add(id)` returns `true` **only the first time** an ID is seen in the set. Across the six rows:

- `Order(101)` is added only once, even though it appears in three rows.
- `Order(102)` is added only once.
- `Address(201)`, `Address(202)`, and `Address(203)` are each added only once despite appearing twice.

**Never share the same `Set<Long>` across two tables**: `orders.id = 101` and `addresses.id = 101` can easily coexist. Each relationship needs its own identity space. If a primary key is a multi-column composite or data is multi-tenant, the key used in `Map`/`Set` must include all identifying components; do not pick a single column that could collide.

### When you need to store child objects themselves by key

Instead of checking IDs in a `Set<Long>` before creating a child object, you can use a two-level structure:

```java
Map<Long, Map<Long, Order>> ordersByCustomer = new HashMap<>();

Map<Long, Order> children = ordersByCustomer.computeIfAbsent(
        customerId, id -> new LinkedHashMap<>());

if (!children.containsKey(orderId)) {
    children.put(orderId, new Order(orderId, orderCode));
}
```

This snippet assumes `customerId`, `orderId`, and `orderCode` have already been read and **`orderId` has been confirmed not to be SQL `NULL`**. The `Map<customerId, Map<orderId, Order>>` structure also lets you look up the `Order` object later to attach extra attributes or nested child collections of that order when needed. Whichever approach you take, **the identity key and scope of the mapping memory must be explicit**.

## 6. Why don't `DISTINCT` or `GROUP BY` solve mapping by themselves?

A common reflex is to add `DISTINCT`:

```sql
SELECT DISTINCT c.id, c.full_name, o.id, o.order_code
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id;
```

If two rows differ in `o.id`, both are still retained. `DISTINCT` removes **rows whose entire set of selected column values are identical**, rather than collapsing all rows into one `Customer` object. If you select only `DISTINCT c.id, c.full_name`, the result no longer contains order data to build the child list.

`GROUP BY` also changes the meaning of the query: it can compute order counts or an aggregate value per customer, yet it does not automatically turn child rows into a list of Java objects. Some DBMSs support aggregating JSON or arrays in SQL, but that is a different design with its own reading/mapping mechanism and driver dependencies.

**Rule:** eliminate duplicates at the SQL layer when they are truly redundant rows to discard; resolve **object identity** in the mapper when multiple valid rows collectively represent one parent or child entity.

## 7. Special situations to handle carefully

### 7.1. No child rows and `LEFT JOIN`

A parent row with no child records still appears as one row with `NULL` child columns. Do not create `Order(0, null)`; keep the child list empty. With `INNER JOIN`, parent rows without child rows **are excluded from the result**. Choose the JOIN type according to business requirements.

Pay attention to where child conditions are placed:

```sql
-- Keeps the customer even if there are no orders in PAID status.
LEFT JOIN orders o
    ON o.customer_id = c.id AND o.status = 'PAID'

-- If o.status = 'PAID' is placed in WHERE, rows with NULL o.*
-- are filtered out, defeating LEFT JOIN's retention of childless parents.
```

This is a semantic difference in SQL, not a mapper bug.

### 7.2. Consume only the selected columns

Every column should have a unique alias when multiple tables share `id`, `name`, or `created_at`. Calling `rs.getLong("id")` when a query selects two `id` columns is ambiguous and risks reading the wrong one. For `UUID` or string keys, use `getObject(...)`/`getString(...)` appropriately; do not force every key into `long`.

When parent data spans multiple rows, you may read the parent's name only on initial creation. If one parent ID arrives with inconsistent names, investigate the SQL, data, JOIN, or transaction isolation rather than creating another parent to work around it.

### 7.3. `NULL` does not mean ID equals 0

`ResultSet.getLong()` returns `0` when the SQL value is `NULL`. `wasNull()` reports whether **the most recently read column** was `NULL`. Do not read another column between `getLong("order_id")` and `wasNull()`, or the check will apply to the wrong column.

### 7.4. One-to-many and many-to-many

In a many-to-many relationship such as `students ↔ courses`, a JOIN row can correspond to a **link edge** between two entities. You may need a `Map` for students, a `Map` for courses, and a per-student `Set` to avoid adding the same course to a student's list multiple times. Avoid keying by name or display label: two distinct courses can share the same name.

### 7.5. Do not store the mapping `Map` globally

An identity map is meant for aggregating **a single result set**. Keeping it as a local variable inside the repository method avoids mixing data across requests, tenants, or transaction sessions. If application-level caching is needed, design cache invalidation, concurrency, and access scoping separately. A local `HashMap` also introduces no concurrency contention when each call uses its own map.

## 8. Impact on pagination, performance, and transactions

### `LIMIT`/`OFFSET` on a JOIN limits rows

Suppose you need a page of **10 customers** with their order lists. If you write:

```sql
SELECT c.id, c.full_name, o.id, o.order_code
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
ORDER BY c.id, o.id
LIMIT 10 OFFSET 0;
```

`LIMIT 10` limits **10 JOIN rows**, not 10 customers. If the first customer has 12 orders, this page only contains **part** of that customer's orders; the mapper cannot recover rows already discarded by SQL. `LIMIT`/`OFFSET` in the example reflects syntax for DBMSs supporting it; other engines have their own pagination syntax.

A safer strategy:

1. Query the list of **customer IDs** belonging to the page, in a deterministic order; apply pagination at the parent level.
2. Query customers and orders for **only those IDs**, for example using `WHERE c.id IN (?, ?, ...)` with the matching number of placeholders, or a DBMS-supported temporary table / derived relation.
3. Map the JOIN rows with a `Map` and restore the original page order by ID list if needed.

When the ID list is empty, return an empty page rather than generating an invalid `IN ()` clause. For very large ID lists, consider parameter limits, query plans, and DBMS characteristics. Two separate queries can observe different data states under concurrent writes; if the business requires a consistent snapshot, configure an appropriate transaction and isolation level across both queries.

### Joining multiple collections can cause row explosion

If a parent has `m` orders and `n` addresses, joining both child collections typically yields `m × n` rows for that parent when both sets are non-empty. Joining yet another child collection multiplies row counts further, leading to:

- More rows transferred over the network.
- More `ResultSet` iterations and repeated parent values.
- Higher memory consumption for `Map`s, seen-ID sets, and aggregated objects.

For large datasets, it can be more efficient to run **one query fetching the parent list and one query fetching all children for the selected parents**, then assemble by key. This differs from the **N+1 query** mistake: you are not querying children separately per parent. Base the choice on actual sizes, indexes, SQL execution plans, and measurements.

### Object construction timing and connection lifecycle

The mapper above collects all data before closing `ResultSet`/`Connection`, then returns a list of standalone Java objects. Never keep `ResultSet` inside domain objects for use after the connection closes. When running inside a multi-query transaction, use **the same `Connection`** managed by the transaction layer; repository code should not open separate connections per query inside that transaction.

## 9. Testing mapping: check entity counts, not just row counts

With the sample data, basic assertions include:

| Case | JOIN row count | Expected mapped output |
| --- | ---: | --- |
| Customer with 2 orders | 2 | 1 customer, 2 distinct orders |
| Customer with no orders (`LEFT JOIN`) | 1 | 1 customer, empty orders list |
| 1 customer with 2 orders and 3 addresses | 6 | 1 customer, 2 orders, 3 addresses |
| 2 distinct customers sharing the same name | Varies by children | 2 separate parent objects because IDs differ |
| Two child tables sharing numeric ID values | Varies by children | No identity confusion between the two relationships |

Example behavior check after setting up the repository and test data:

```java
List<CustomerRepository.Customer> result =
        repository.findActiveCustomersWithOrders();

// With the sample data: An has 2 orders, Bình has none.
if (result.size() != 2) {
    throw new AssertionError("Expected 2 customers");
}
if (result.get(0).getId() != 1L
        || result.get(0).getOrders().size() != 2) {
    throw new AssertionError("Customer 1 was mapped incorrectly");
}
if (result.get(1).getId() != 2L
        || !result.get(1).getOrders().isEmpty()) {
    throw new AssertionError("Customer 2 was mapped incorrectly");
}
```

This example assumes data has been loaded matching the two sample tables and the query uses `ORDER BY` as in section 4. In standalone tests, seed data inside a test transaction and roll back, or use a dedicated test database so tests do not depend on production data.

### Practice exercises

1. Create `departments` and `employees` tables with a one-to-many relationship. Use `LEFT JOIN` and `LinkedHashMap` to return departments with their employees, including departments with zero employees.
2. Add a `department_locations` table and insert a department with 3 employees and 2 locations. Read the 6 JOIN rows into **one** department containing exactly 3 employees and 2 locations using separate key sets per relationship.
3. Try adding `DISTINCT` in SQL and compare results. Explain why `DISTINCT` cannot replace primary-key object aggregation.
4. Try paginating directly on the JOIN query versus paginating parent IDs before joining. Test the case where one parent has more children than the page size.

## 10. Summary of principles

| Guarantee | How to achieve it in JDBC |
| --- | --- |
| One parent object per parent record | Use a local `Map<ParentId, Parent>` while iterating `ResultSet`. |
| No fake children when `LEFT JOIN` fails to match | Check `NULL` child key with `getXxx()` and `wasNull()` in strict order. |
| No duplicate children when joining multiple relationships | Use `Set<ChildId>` or `Map<ChildId, Child>` **per relationship and per parent**. |
| No identity confusion | Use primary keys or full composite keys, plus unique column aliases. |
| Deterministic results without lost children | Apply `ORDER BY`; paginate at the parent level when full child lists are required. |
| Avoid excessive queries and memory usage | Measure JOIN size; consider loading parents and child sets in a small number of batch queries. |

**Takeaway:** SQL row count equals the number of combinations produced by the JOIN; object count in the Java model must be determined by **entity identity**. When writing a `ResultSet` mapper, create parents by primary key, reuse parents on subsequent rows, and deduplicate each child collection by its own key. This is the foundation for building JDBC data access layers that are accurate, testable, and ready for complex CRUD workflows.
