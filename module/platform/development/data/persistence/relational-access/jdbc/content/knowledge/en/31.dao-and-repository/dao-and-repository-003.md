# Separating SQL, Parameter Binding, and Result Mapping in DAOs and Repositories

When a Java application accesses a relational database via **JDBC**, a single data-access method often has to do three things: **define the SQL statement to run**, **bind values to placeholders**, and **map `ResultSet` rows into Java objects**. If all three responsibilities are mixed inside one long block of code, even changing an alias, adding a column, or reordering `?` placeholders easily introduces subtle bugs.

This lesson belongs to the **DAO and Repository** chapter of the **JDBC** module. We organize code using `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` along clear boundaries to practice parameterized SQL, CRUD, SQL-to-Java type mapping, resource management, and transaction coordination when multiple operations must succeed together.

> **Key idea:** Separate the **SQL statement** (what data to access), the **binder** (assigning values to `?` placeholders), and the **row mapper** (reading one result row) from the **DAO/Repository** (orchestrating access and the JDBC lifecycle). This is a code organization pattern, **not a set of mandatory JDBC interfaces**; only interfaces like `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` belong to the standard JDBC API.

## 1. The problem with methods that mix responsibilities

Consider an example commonly seen when a project starts small:

```java
public Product findProduct(DataSource dataSource, long id)
        throws SQLException {

    Connection connection = dataSource.getConnection();
    PreparedStatement ps = connection.prepareStatement(
            "SELECT product_id, sku, display_name, unit_price, stock "
            + "FROM product WHERE product_id = " + id);

    ResultSet rs = ps.executeQuery();

    if (rs.next()) {
        return new Product(
                rs.getLong("product_id"),
                rs.getString("sku"),
                rs.getString("display_name"),
                rs.getBigDecimal("unit_price"),
                rs.getInt("stock"));
    }
    return null;
}
```

This snippet has several concerning flaws:

- It concatenates `id` into the SQL instead of binding with `?`. For a validated `long`, injection risk in this specific expression is low, but the **habit of concatenating data into SQL** creates vulnerabilities when applied to string inputs.
- It never closes `ResultSet`, `PreparedStatement`, or `Connection`. Under a connection pool, handles can remain held indefinitely, stalling other requests.
- The `SELECT` statement and column names are embedded in the method; changing projections or aliases forces edits across multiple Java locations.
- The rule converting a `ResultSet` row to `Product` lives inside the query method. Adding `findBySku` or `findAll` tends to duplicate mapping logic.
- The missing-record case has no clear contract: returning `null` makes it easy for callers to forget null checks.

A better version goes beyond `try-with-resources` by **separating decisions** so each piece is easier to verify, reuse, and change.

## 2. How do DAO and Repository differ?

A **DAO** (*Data Access Object*) focuses on encapsulating data-source operations: running queries and updates, iterating cursors, and mapping results. A **Repository** is a domain-layer design concept: it exposes an interface to find and store entities or aggregates in business terms, shielding callers from persistence mechanics.

In a small JDBC application, a `JdbcProductRepository` class often serves as both the DAO and the Repository implementation. There is no need to create two classes just for the names; what matters is that **the business layer does not directly manipulate `ResultSet` or assemble SQL**.

| Component | Primary Responsibility | Should Not Take On |
|---|---|---|
| `Product` | Represents domain data/object. | Opening connections, holding SQL strings, or reading `ResultSet`. |
| `ProductRepository` | Declares operations callers need: find, insert, update. | SQL statement details or driver connection APIs. |
| `ProductSql` | Holds SQL statements and alias/placeholder contracts. | Borrowing connections or deciding transaction boundaries. |
| `ProductBinder` | Binds `PreparedStatement` parameters per each SQL contract. | Concatenating user input into SQL or reading `ResultSet`. |
| `ProductRowMapper` | Maps the **current row** of a `ResultSet` to a `Product`. | Calling `rs.next()`, `commit()`, or holding a connection. |
| `JdbcProductRepository` | Coordinates `DataSource`, statements, binders, mappers, and CRUD results. | Complex business rules unrelated to data access. |
| Service / transaction boundary | Coordinates multiple operations, checks invariants, decides commit/rollback. | Duplicating SQL, mapping, or depending on column names unnecessarily. |

Read flow diagram:

```mermaid
flowchart TD
    A["Service calls ProductRepository.findById(id)"] --> B["JdbcProductRepository"]
    B --> C["ProductSql.FIND_BY_ID"]
    B --> D["DataSource.getConnection()"]
    D --> E["Connection.prepareStatement(sql)"]
    B --> F["ProductBinder.bindFindById(ps, id)"]
    F --> E
    E --> G["executeQuery() -> ResultSet"]
    G --> H["ProductRowMapper.map(rs)"]
    H --> I["Product"]
    I --> A
    G --> J["try-with-resources: close ResultSet / Statement / Connection"]
```

**Clear boundaries do not mean every SQL statement needs its own class.** For a DAO with a single short query, keeping a SQL constant and a private mapper in the same class can be perfectly fine. We split them into multiple classes here so each responsibility is visible as the system grows.

## 3. Sample database: `product` table and data contract

Consider the `product` table:

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    stock INTEGER NOT NULL,
    CONSTRAINT ck_product_price CHECK (unit_price >= 0),
    CONSTRAINT ck_product_stock CHECK (stock >= 0)
);
```

This is illustrative SQL using common types and constraints. Actual `CHECK` enforcement, DDL syntax, and data types must be verified against your target DBMS; the example is not intended as a universal migration running unmodified everywhere.

| SQL Column | SQL Type | Expected Java Field | Notes |
|---|---|---|---|
| `product_id` | `BIGINT` | `long id` | Primary key; use `setLong/getLong`. |
| `sku` | `VARCHAR(40)` | `String sku` | Non-`NULL`, unique value. |
| `display_name` | `VARCHAR(120)` | `String name` | Display name. |
| `unit_price` | `DECIMAL(12,2)` | `BigDecimal price` | Avoid `double` for money. |
| `stock` | `INTEGER` | `int stock` | Non-negative and non-`NULL`. |

We will implement four main operations: find a product by ID, list in-stock products, insert a new product, and update price.

### Step one: a Java model free of JDBC

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class Product {
    private final long id;
    private final String sku;
    private final String name;
    private final BigDecimal price;
    private final int stock;

    public Product(
            long id,
            String sku,
            String name,
            BigDecimal price,
            int stock
    ) {
        if (id <= 0 || stock < 0) {
            throw new IllegalArgumentException("Invalid ID or stock");
        }

        this.id = id;
        this.sku = Objects.requireNonNull(sku, "sku");
        this.name = Objects.requireNonNull(name, "name");
        this.price = Objects.requireNonNull(price, "price");

        if (price.signum() < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }

        this.stock = stock;
    }

    public long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public int getStock() {
        return stock;
    }
}
```

`Product` does not import `java.sql.*`. That allows testing domain rules or formatting without a database. In Java 17+, a `record` can represent an immutable DTO; the example uses a regular class so it applies across Java versions.

**Note:** Constructor validation only checks a few basic invariants. Length bounds on `sku`, `unit_price` precision, and `sku` uniqueness still must be enforced by the schema and appropriate application logic. Java-side validation **does not replace** database constraints.

## 4. Separating SQL: defining projections and placeholder ordering

`ProductSql` holds all SQL statements for the example and defines stable result aliases so the row mapper does not depend on physical column names.

```java
public final class ProductSql {
    private ProductSql() {
    }

    static final String COLUMNS =
            "product_id AS id, "
            + "sku, "
            + "display_name AS name, "
            + "unit_price AS price, "
            + "stock";

    static final String FIND_BY_ID =
            "SELECT " + COLUMNS
            + " FROM product WHERE product_id = ?";

    static final String FIND_IN_STOCK =
            "SELECT " + COLUMNS
            + " FROM product WHERE stock >= ? ORDER BY product_id";

    static final String INSERT =
            "INSERT INTO product "
            + "(product_id, sku, display_name, unit_price, stock) "
            + "VALUES (?, ?, ?, ?, ?)";

    static final String UPDATE_PRICE =
            "UPDATE product SET unit_price = ? WHERE product_id = ?";

    static final String DECREASE_STOCK =
            "UPDATE product SET stock = stock - ? "
            + "WHERE product_id = ? AND stock >= ?";
}
```

`?` is a **value placeholder**, not a placeholder for a column name, table name, or entire SQL clause. `ProductSql.FIND_BY_ID` has exactly **one** placeholder; `INSERT` has **five** placeholders in a fixed order.

### Alias contract for ResultSet

Read queries use the projection:

```sql
SELECT
    product_id AS id,
    sku,
    display_name AS name,
    unit_price AS price,
    stock
FROM product
WHERE product_id = ?;
```

Thus `ResultSet` exposes the **column labels**: `id`, `sku`, `name`, `price`, `stock`. The mapper reads by these labels instead of mixing `product_id`, `display_name`, and `unit_price` with Java field names.

If the schema later renames `display_name`, you can update the SQL to keep emitting the `name` alias without modifying the mapper. This illustrates a **contract between SQL projection and mapping**, though not every schema change can be hidden behind aliases.

### Parameter contract must be explicit

| SQL Constant | `?` Positions | Bound Values |
|---|---|---|
| `FIND_BY_ID` | 1 | `productId` |
| `FIND_IN_STOCK` | 1 | `minimumStock` |
| `INSERT` | 1, 2, 3, 4, 5 | `id, sku, name, price, stock` |
| `UPDATE_PRICE` | 1, 2 | `newPrice, productId` |
| `DECREASE_STOCK` | 1, 2, 3 | `quantity, productId, quantity` |

In JDBC, parameters are **1-indexed**, not 0-indexed. If someone reorders columns in `INSERT` or predicates in `UPDATE` and forgets to update the binder, the SQL may still run while writing wrong data. Therefore, **SQL and binder must be treated as a single contract**, even when placed in separate components for clarity.

## 5. Separating parameter binding: `ProductBinder`

The binder receives an already-prepared `PreparedStatement` and assigns values with `setXxx(...)`. It **never** borrows a connection or executes SQL itself.

```java
import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class ProductBinder {
    private ProductBinder() {
    }

    static void bindFindById(
            PreparedStatement ps,
            long productId
    ) throws SQLException {
        ps.setLong(1, productId);
    }

    static void bindFindInStock(
            PreparedStatement ps,
            int minimumStock
    ) throws SQLException {
        ps.setInt(1, minimumStock);
    }

    static void bindInsert(
            PreparedStatement ps,
            Product product
    ) throws SQLException {
        ps.setLong(1, product.getId());
        ps.setString(2, product.getSku());
        ps.setString(3, product.getName());
        ps.setBigDecimal(4, product.getPrice());
        ps.setInt(5, product.getStock());
    }

    static void bindUpdatePrice(
            PreparedStatement ps,
            BigDecimal newPrice,
            long productId
    ) throws SQLException {
        ps.setBigDecimal(1, newPrice);
        ps.setLong(2, productId);
    }

    static void bindDecreaseStock(
            PreparedStatement ps,
            int quantity,
            long productId
    ) throws SQLException {
        ps.setInt(1, quantity);
        ps.setLong(2, productId);
        ps.setInt(3, quantity);
    }
}
```

`bindDecreaseStock(...)` binds `quantity` **twice**—once for the subtraction expression and once for the `stock >= ?` predicate. Reusing one value in two places **does not** mean JDBC duplicates parameters automatically: each `?` requires its own `setXxx` call at the matching index.

### Benefits of a dedicated binder

- A multi-parameter `INSERT` no longer clutters connection lifecycle management in the DAO.
- When placeholder order changes, there is one clear place to inspect index mapping.
- `bindInsert` can be reused across operations sharing the same contract, including when adding `addBatch()`.
- Null/type/validation checks can happen right before binding if the SQL contract requires them.
- Prevents string concatenation of user input into SQL, mitigating **SQL injection** in value positions.

Still, **avoid over-abstraction**. A separate binder class for `SELECT id FROM product WHERE id = ?` can be unnecessary in a tiny app. As queries multiply, separating binders helps code reviews focus on binding correctness.

## 6. Separating result mapping: `RowMapper<T>`

A row mapper converts the **current row** of a `ResultSet` into a Java object. It **never calls `rs.next()`** and never closes `ResultSet`, because cursor iteration and closing belong to the DAO owning the result.

`RowMapper` below is a **custom interface defined for this lesson**; it is not part of standard JDBC. Some frameworks ship an interface with the same name whose contract may differ.

```java
import java.sql.ResultSet;
import java.sql.SQLException;

@FunctionalInterface
public interface RowMapper<T> {
    T map(ResultSet rs) throws SQLException;
}
```

Mapper for `Product`:

```java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductRowMapper implements RowMapper<Product> {
    @Override
    public Product map(ResultSet rs) throws SQLException {
        return new Product(
                rs.getLong("id"),
                rs.getString("sku"),
                rs.getString("name"),
                rs.getBigDecimal("price"),
                rs.getInt("stock")
        );
    }
}
```

The labels `id`, `sku`, `name`, `price`, and `stock` match `ProductSql.COLUMNS`. `ResultSet.getBigDecimal("price")` returns `BigDecimal`, fitting the `DECIMAL(12,2)` column.

### Why doesn't the mapper call `rs.next()`?

Because the DAO can reuse the same mapper for single-row and multi-row queries:

```java
// Single row:
if (rs.next()) {
    Product product = mapper.map(rs);
}

// Multiple rows:
while (rs.next()) {
    products.add(mapper.map(rs));
}
```

If the mapper called `next()` itself, outer loops could **skip rows** or read from the wrong cursor position. The mapper contract should be: **"the cursor is already on a valid row; read this one row without advancing the cursor."**

### Do not use column positions without good reason

`rs.getLong(1)` can be quick and handy in dynamic result-processing code, but when a projection's column order changes, positional reads easily misread columns. For concrete DTOs/Repositories, meaningful aliases are generally much easier to maintain:

```java
long id = rs.getLong("id");        // Matches projection contract.
String name = rs.getString("name");
```

Do not confuse `ResultSetMetaData.getColumnName()` with `getColumnLabel()`. `getXxx(String)` getters look up the **column label**; `AS` aliases act as the SQL output names. In `JOIN` queries, assign unique aliases such as `customer_id` and `order_id` to prevent label collisions.

## 7. Defining the Repository interface

The service layer generally only needs **business operations**, without knowing how SQL queries are written. We declare:

```java
import java.math.BigDecimal;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;

public interface ProductRepository {
    Optional<Product> findById(long productId) throws SQLException;

    List<Product> findInStock(int minimumStock) throws SQLException;

    void insert(Product product) throws SQLException;

    boolean updatePrice(long productId, BigDecimal newPrice)
            throws SQLException;
}
```

Here `Optional.empty()` indicates **no matching row found**. That is a normal outcome, distinct from query or connectivity errors represented by `SQLException`.

**Why does the interface still declare `throws SQLException`?** This is a direct JDBC example keeping the raw exception type so learners can see where errors originate. In larger layered architectures, `SQLException` can be translated into a custom persistence exception or classified at the adapter boundary; the UI layer should not parse driver-specific SQLState values. Pick one consistent error policy, and **never catch all SQL errors to return `Optional.empty()` or `false`**.

## 8. Implementing the Repository: coordinating the three responsibilities

`JdbcProductRepository` uses a `DataSource` injected via its constructor. Each method borrows a `Connection`, prepares a statement, binds parameters, executes it, and closes resources.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcProductRepository implements ProductRepository {
    private final DataSource dataSource;
    private final RowMapper<Product> mapper = new ProductRowMapper();

    public JdbcProductRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public Optional<Product> findById(long productId)
            throws SQLException {
        if (productId <= 0) {
            throw new IllegalArgumentException("productId must be positive");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     ProductSql.FIND_BY_ID)) {

            ProductBinder.bindFindById(ps, productId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                Product found = mapper.map(rs);

                // Not strictly required since primary key guarantees uniqueness;
                // extra check catches broken query contracts.
                if (rs.next()) {
                    throw new SQLException(
                            "Query findById returned more than one row");
                }

                return Optional.of(found);
            }
        }
    }

    @Override
    public List<Product> findInStock(int minimumStock)
            throws SQLException {
        if (minimumStock < 0) {
            throw new IllegalArgumentException(
                    "minimumStock cannot be negative");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     ProductSql.FIND_IN_STOCK)) {

            ProductBinder.bindFindInStock(ps, minimumStock);

            try (ResultSet rs = ps.executeQuery()) {
                List<Product> products = new ArrayList<>();
                while (rs.next()) {
                    products.add(mapper.map(rs));
                }
                return products;
            }
        }
    }

    @Override
    public void insert(Product product) throws SQLException {
        Objects.requireNonNull(product, "product");

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     ProductSql.INSERT)) {

            ProductBinder.bindInsert(ps, product);

            int count = ps.executeUpdate();
            if (count != 1) {
                throw new SQLException(
                        "INSERT expected one row but got " + count);
            }
        }
    }

    @Override
    public boolean updatePrice(
            long productId,
            BigDecimal newPrice
    ) throws SQLException {
        Objects.requireNonNull(newPrice, "newPrice");

        if (productId <= 0 || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid input");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     ProductSql.UPDATE_PRICE)) {

            ProductBinder.bindUpdatePrice(ps, newPrice, productId);

            int count = ps.executeUpdate();
            if (count == 0) {
                // Record does not exist, not a SQLException.
                return false;
            }
            if (count != 1) {
                throw new SQLException("UPDATE affected unexpected row count");
            }
            return true;
        }
    }
}
```

### The result of separating responsibilities

In `findById`:

- `ProductSql.FIND_BY_ID` decides **what to query**.
- `ProductBinder.bindFindById(...)` decides **which parameter binds to which placeholder**.
- `mapper.map(rs)` decides **how a row becomes a `Product`**.
- `JdbcProductRepository` decides **resource borrowing/closing, ResultSet iteration, row-count checks, and return handling**.

In `insert` and `updatePrice`, there is no regular `ResultSet` for a mapper; `executeUpdate()` returns the **affected row count** per the JDBC API. Checking `count` catches anomalies instead of assuming that no exception means exactly one row was updated.

### Is every operation already inside a transaction?

The methods above **do not call `setAutoCommit(false)`**, so they rely on the auto-commit mode configured on the borrowed connection. With a typical `DataSource` setup (`autoCommit=true`), each single DML statement commits according to JDBC rules. If a pool or framework provides connections with auto-commit disabled and no transaction manager active, merely calling `executeUpdate()` without committing will **not suffice**.

Therefore, this interface works well for learning separation of concerns and single operations **when the DataSource auto-commit contract is clear**. For business flows requiring multiple SQL statements to be atomic, design an explicit transaction boundary (see Section 12); **do not call two Repository methods that each open separate connections and expect one transaction**.

## 9. Reading by alias, handling SQL NULL, and data types

A large share of mapper bugs stem from differences between SQL and Java types. In the current schema, `product_id` and `stock` are `NOT NULL`, so primitive getters like `getLong/getInt` work. If optional fields are added, reading logic must change.

### Nullable INTEGER columns

Suppose there is a `reorder_level INTEGER NULL` column. Calling `rs.getInt("reorder_level")` returns `0` for both an actual `0` and SQL `NULL`. Call `wasNull()` **immediately after the getter**:

```java
int rawLevel = rs.getInt("reorder_level");
Integer reorderLevel = rs.wasNull() ? null : rawLevel;
```

For `String` or `BigDecimal`, getters typically return Java `null` when the SQL column is `NULL`:

```java
String note = rs.getString("note");
BigDecimal discount = rs.getBigDecimal("discount");
```

Do not silently convert `NULL` to zero or an empty string if the business needs to tell "missing data" apart from "zero."

### Binding SQL NULL with the right type

When a `VARCHAR` or `INTEGER` parameter is nullable, you can write:

```java
import java.sql.Types;

// Illustrative snippet; ps has matching placeholders and has not executed yet.
if (note == null) {
    ps.setNull(1, Types.VARCHAR);
} else {
    ps.setString(1, note);
}

if (reorderLevel == null) {
    ps.setNull(2, Types.INTEGER);
} else {
    ps.setInt(2, reorderLevel);
}
```

This snippet illustrates a SQL statement with **two placeholders** and is not part of `ProductSql.INSERT` in the main example. Do not drop it verbatim into `bindInsert` for a schema whose five columns are all `NOT NULL`. `setObject(index, null, sqlType)` is also an option when supported appropriately by the driver.

### Dates, times, and decimals

- For SQL `DECIMAL/NUMERIC`, use `setBigDecimal/getBigDecimal` and verify precision/scale. Avoid `double` for money.
- For `DATE`, use `getDate(...).toLocalDate()` or `getObject(..., LocalDate.class)` when supported by the JDBC driver.
- For `TIMESTAMP` and absolute instants, determine column types, timezone semantics, DBMS session behavior, and Java mapping. Never assume every `TIMESTAMP` is UTC.
- For large `BLOB/CLOB` values, unconditionally calling `getBytes/getString` in a mapper can spike memory; consider streaming or dedicated APIs where appropriate.

**The mapper is where type conversion rules become visible.** If a driver has specific quirks, write tests directly against the mapper rather than discovering issues in the UI.

## 10. SQL injection: bind values, allowlist identifiers

`PreparedStatement` passes **values** safely via placeholders:

```java
String sql = "SELECT product_id AS id, sku, "
        + "display_name AS name, unit_price AS price, stock "
        + "FROM product WHERE sku = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    ps.setString(1, skuFromRequest);

    try (ResultSet rs = ps.executeQuery()) {
        // Use ProductRowMapper matching the SELECT aliases.
    }
}
```

Even if `skuFromRequest` contains quotes or SQL-like fragments, the driver treats it strictly as a **parameter value**, never as executable SQL syntax.

**You cannot** use placeholders for column names, table names, or sort directions:

```sql
-- Not how to bind a column name:
SELECT * FROM product ORDER BY ?;
```

The `?` here represents a **value**, not a column identifier. If the UI allows choosing a sort column, enforce an allowlist:

```java
String orderBy;
switch (sortKey) {
    case "name":
        orderBy = "display_name";
        break;
    case "price":
        orderBy = "unit_price";
        break;
    default:
        throw new IllegalArgumentException("Invalid sort column");
}

String sql = "SELECT product_id AS id, sku, "
        + "display_name AS name, unit_price AS price, stock "
        + "FROM product ORDER BY " + orderBy + " ASC";
```

The example only concatenates **application-selected constant strings**. Never concatenate `sortKey`, raw user input, or arbitrary SQL expressions directly into a query.

## 11. Conditional updates: SQL and binder working together

A safe stock-decrement operation must put the **non-negative** rule directly inside the `UPDATE`:

```sql
UPDATE product
SET stock = stock - ?
WHERE product_id = ? AND stock >= ?;
```

The binder can do:

```java
ProductBinder.bindDecreaseStock(ps, quantity, productId);
int affected = ps.executeUpdate();
```

With `product_id` as the primary key:

- `affected == 1`: a row matched the condition and was updated.
- `affected == 0`: the product does not exist or had insufficient stock when the DBMS evaluated the condition.
- Any other unexpected value: inspect the DBMS/driver contract and business rules.

Do not do:

```text
SELECT stock first
-> if stock >= quantity in Java
-> UPDATE stock = precomputed value
```

without concurrency control. Two transactions can read the same initial stock, causing lost updates or overselling. `UPDATE ... WHERE stock >= ?` lets the DBMS check and modify in **one SQL operation**, under the DBMS's locking/isolation semantics.

Separating SQL into `ProductSql` and binding into `ProductBinder` does not compromise the atomicity of the `UPDATE`. What matters is having tests verify both components always agree on placeholder order.

## 12. Multi-DAO transactions: who owns the Connection?

This must be designed upfront. If a service writes:

```java
repository.updatePrice(101L, newPrice);
reservationRepository.insert(reservation);
```

and **each method calls `dataSource.getConnection()`**, the operations can run on **two separate connections and two separate transactions**. If the second fails, the first `UPDATE` may already have committed and cannot be undone by rolling back the second connection.

Three main patterns exist:

| Pattern | Connection/Transaction Boundary | When Appropriate? |
|---|---|---|
| Each DAO method borrows a connection | Scope of one SQL statement, usually auto-commit | Simple single-statement CRUD with no multi-SQL atomicity needed. |
| Service/Unit of Work acquires one `Connection` and passes it to DAOs | Service owns transaction; DAO only executes | Plain JDBC with multi-step flows requiring atomicity. |
| Framework/transaction manager coordinates | Framework binds connection to transaction context | Applications with a properly configured transaction infrastructure. |

A lightweight design can add **DAO methods accepting a caller-supplied `Connection`**. Such methods **must not close a connection** they do not own; they only close statements/result sets they create.

### Example internal operation accepting Connection

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class ProductCommands {
    private ProductCommands() {
    }

    public static boolean decreaseStock(
            Connection connection,
            long productId,
            int quantity
    ) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (PreparedStatement ps = connection.prepareStatement(
                ProductSql.DECREASE_STOCK)) {

            ProductBinder.bindDecreaseStock(ps, quantity, productId);
            return ps.executeUpdate() == 1;
        }
    }
}
```

This method **does not** call `connection.close()`, `commit()`, or `rollback()` because it does not own the transaction. It executes just its single SQL write.

### Example service coordinating two atomic SQL statements

Suppose alongside `product` there is:

```sql
CREATE TABLE stock_reservation (
    reservation_id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT fk_stock_reservation_product
        FOREIGN KEY (product_id) REFERENCES product(product_id)
);
```

The service must decrement stock and insert the reservation using **the same connection**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ReservationService {
    private final DataSource dataSource;

    public ReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean reserve(
            long reservationId,
            long productId,
            int quantity
    ) throws SQLException {
        if (reservationId <= 0 || productId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid input");
        }

        // Complete non-DB validation before borrowing a Connection.
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                boolean available = ProductCommands.decreaseStock(
                        connection, productId, quantity);

                if (!available) {
                    connection.rollback();
                    return false;
                }

                String insertSql = "INSERT INTO stock_reservation "
                        + "(reservation_id, product_id, quantity) "
                        + "VALUES (?, ?, ?)";

                try (PreparedStatement insert =
                             connection.prepareStatement(insertSql)) {
                    insert.setLong(1, reservationId);
                    insert.setLong(2, productId);
                    insert.setInt(3, quantity);

                    if (insert.executeUpdate() != 1) {
                        throw new SQLException("Unable to create reservation");
                    }
                }

                connection.commit();
                return true;

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

The sample focuses on illustrating **transaction ownership**. In a real project, the reservation SQL should also be extracted into `ReservationSql` and a corresponding binder; avoid turning the service into a repository of inline SQL as statement counts grow.

**Do not put `commit()` inside `ProductCommands.decreaseStock`**, as doing so prevents the service from rolling back both operations if inserting the reservation fails. If a framework manages transactions, do not manually commit or roll back on a framework-owned connection.

### Note on commit failures and retries

If `commit()` throws `SQLException` due to a lost connection, the commit outcome can be **unknown**: the DBMS may have committed without the client receiving the response. Do not immediately retry a reservation request solely because an exception was thrown. You need idempotency via `reservation_id` or a business key plus a status reconciliation step before deciding to retry.

## 13. Using mappers for complex multi-table queries

Separating mappers pays off even more with `JOIN` queries, though they easily introduce **duplicate column labels**:

```sql
SELECT p.product_id, r.reservation_id, p.product_id
FROM product p
JOIN stock_reservation r ON r.product_id = p.product_id;
```

Although valid SQL, a label-based mapper may not know which column it gets when two columns share a name/alias. Select only needed columns and give each a unique alias:

```sql
SELECT
    p.product_id AS product_id,
    p.display_name AS product_name,
    r.reservation_id AS reservation_id,
    r.quantity AS reserved_quantity
FROM product AS p
JOIN stock_reservation AS r
    ON r.product_id = p.product_id
WHERE r.reservation_id = ?;
```

For this result, define a dedicated read-model DTO:

```java
public final class ReservationView {
    public final long reservationId;
    public final long productId;
    public final String productName;
    public final int quantity;

    public ReservationView(
            long reservationId,
            long productId,
            String productName,
            int quantity
    ) {
        this.reservationId = reservationId;
        this.productId = productId;
        this.productName = productName;
        this.quantity = quantity;
    }
}
```

Mapper:

```java
RowMapper<ReservationView> reservationViewMapper = rs ->
        new ReservationView(
                rs.getLong("reservation_id"),
                rs.getLong("product_id"),
                rs.getString("product_name"),
                rs.getInt("reserved_quantity")
        );
```

**Do not force every `JOIN` result into `Product`** when the projection holds fields from another entity. A repository can return dedicated read DTOs for queries/reports while keeping domain entities separate for write operations.

### Result sets with multiple rows per entity

For example, joining one product with many reservations returns **one row per reservation**, not one row per product. A one-row-to-one-Product mapper would create **duplicate Product instances**. Building one-to-many aggregates requires grouping by key (`Map<Long, ...>`) or splitting queries; that belongs at a higher level than a simple `RowMapper<T>`.

## 14. Testing the three separated parts

Separating responsibilities only helps if you verify that **SQL, binder, and mapper share the same contract**. There are three test groups:

1. **SQL + binder contract tests:** run actual `INSERT/UPDATE/SELECT` statements on a test database; verify placeholder counts and binding order.
2. **Mapper tests:** construct rows with known values and verify `ProductRowMapper` reads the right aliases, decimal types, and `NULL`s.
3. **Repository integration tests:** use a real `DataSource` to verify find/insert/update, missing rows, constraints, and connection cleanup.

In direct JDBC, **integration tests on a test DB** usually give a much more reliable signal than mocking every `setInt(1, ...)` call. Mocks verify Java interactions, but cannot prove SQL actually works on the DBMS.

### Short test scenario with known data

Assume the `product` schema exists with an empty fixture:

```java
// productRepository is JdbcProductRepository backed by test DataSource.
Product input = new Product(
        101L,
        "BOOK-A",
        "JDBC Book",
        new java.math.BigDecimal("129.90"),
        4
);

productRepository.insert(input);

Product loaded = productRepository.findById(101L)
        .orElseThrow(() -> new AssertionError("Missing product"));

if (!"BOOK-A".equals(loaded.getSku())) {
    throw new AssertionError("Binder or mapper wrong SKU");
}
if (loaded.getPrice().compareTo(
        new java.math.BigDecimal("129.90")) != 0) {
    throw new AssertionError("Wrong DECIMAL price");
}

boolean changed = productRepository.updatePrice(
        101L, new java.math.BigDecimal("149.50"));

if (!changed) {
    throw new AssertionError("UPDATE did not find product");
}
```

This illustrates the test idea rather than a standalone `@Test` file: `productRepository` and the database fixture must be initialized by your test framework. In real tests, also assert reading back the updated price, verify `Optional.empty()` for a missing ID, test duplicate `sku`, and isolate transactions so data does not leak across tests.

### Verifying schema and aliases

When changing projections or column names, you can run `ProductSql.FIND_BY_ID` with a non-existent ID and inspect `ResultSetMetaData` even when 0 rows return:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             ProductSql.FIND_BY_ID)) {

    ProductBinder.bindFindById(ps, 9999L);

    try (ResultSet rs = ps.executeQuery()) {
        java.sql.ResultSetMetaData md = rs.getMetaData();

        String[] expected = {"id", "sku", "name", "price", "stock"};
        if (md.getColumnCount() != expected.length) {
            throw new SQLException("Wrong projection column count");
        }

        for (int i = 1; i <= expected.length; i++) {
            String actual = md.getColumnLabel(i);
            if (!expected[i - 1].equalsIgnoreCase(actual)) {
                throw new SQLException(
                        "Wrong alias at column " + i + ": " + actual);
            }
        }
    }
}
```

This is a **projection contract test**, not a substitute for testing with populated rows. Correct aliases alone do not prove parameter types or mapped values are right; both checks work together.

### Testing multi-statement rollback

On a test database supporting transactions:

1. Seed `product(101, ..., stock = 4)`.
2. Call `ReservationService.reserve(...)` with an existing reservation ID to trigger a primary-key error at `INSERT`.
3. Verify `SQLException` propagates out.
4. Open a fresh connection and read `stock` again; it must still be `4` after rollback.
5. Verify no new reservation was added.

When testing on H2, remember H2 does not fully represent PostgreSQL, MySQL, or Oracle on locks, isolation, SQL types, and syntax. DBMS/driver-specific behaviors need integration tests on the target DB.

## 15. Exceptions and return contracts

A good Repository distinguishes **valid results** from **system failures**:

| Scenario | Illustrative Representation | What to Avoid |
|---|---|---|
| Lookup ID not found | `Optional.empty()` | Throwing "database broken" for a normal case. |
| `UPDATE` matches no rows | `false` when `affected == 0` | Treating `0` rows as a successful data change. |
| DB rejects duplicate SKU | `SQLException` (or classified repository exception) | Catching and returning generic `false` with no cause. |
| Mapper reads wrong label/column type | `SQLException` or conversion failure | Catching and returning a Product filled with default values. |
| Dropped connection, deadlock, timeout | `SQLException` with appropriate SQLState/vendor code | Infinite retries or assuming the transaction had no effect. |
| `commit()` loses response | Commit outcome may be unknown | Re-issuing writes without idempotency/reconciliation. |

In large systems, `SQLException` can be translated into project-defined types such as `DataAccessException`, `DuplicateKeyException`, or `OptimisticLockFailure`, but **classification must rely on SQLState/vendor codes and business context**, not guesswork over arbitrary `SQLException.getMessage()` text.

### Do not swallow errors in the mapper

Wrong:

```java
try {
    return new Product(...);
} catch (SQLException e) {
    return new Product(0, "", "", BigDecimal.ZERO, 0);
}
```

Besides violating `id > 0` validation in this example, this hides query/mapping errors and fabricates fake data. Mappers should **rethrow `SQLException`** so the DAO/service can roll back, log, and respond properly.

### Who logs SQL errors?

Usually log at an **error-handling boundary with full context**, rather than logging the same exception repeatedly in the binder, mapper, DAO, and service. Record operation name (`findById`, `updatePrice`), SQLState, DBMS error code, and trace ID; avoid logging secrets or personal data. Parameterized SQL helps avoid logging sensitive bind values when diagnosing statements.

## 16. Performance: separate concerns without adding round trips

Layering Java helpers adds negligible overhead compared to SQL execution. However, how a Repository structures queries affects network round trips, memory, and connection hold times.

### Avoid N+1 queries

Listing 1,000 products and calling `findById` or querying reservations separately for each product can trigger thousands of round trips. Remedies depend on the data:

- SQL `JOIN` or queries over key batches.
- Batch-fetching related records and grouping by key in Java.
- Dedicated read-model projections instead of loading full entities when unneeded.
- Stable-ordered pagination for listing views.
- Separate mappers for complex projections instead of misusing a simple entity mapper.

### Do not default to returning `List<Product>` for huge datasets

`findInStock` in our example returns `List<Product>`, so memory grows with row count. That fits small or business-bounded lists. For millions of rows, consider:

- Dialect-appropriate parameterized pagination in SQL.
- Streaming `ResultSet` rows inside a callback while the connection remains open.
- Using `setFetchSize(...)` as a driver hint, not as a row-count limit.
- Keyset pagination/checkpoints for resumable long-running jobs.

**Never return a `ResultSet` outside the Repository and close the connection before the caller reads it.** That breaks resource ownership. Any streaming API must make connection/cursor lifetime explicit or run callbacks inside a repository-owned scope.

### Batch inserts reuse the same binder

`ProductBinder.bindInsert(...)` can be reused in a `PreparedStatement` batch:

```java
// products is a batch list of Product; connection is open.
try (PreparedStatement ps = connection.prepareStatement(
        ProductSql.INSERT)) {

    for (Product product : products) {
        ProductBinder.bindInsert(ps, product);
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
    // Inspect SUCCESS_NO_INFO / EXECUTE_FAILED and transaction handling.
}
```

With batching, pick batch sizes suited to your driver/DBMS, handle `BatchUpdateException`, and wrap the batch in a transaction when all-or-nothing semantics are required. `addBatch()` does not replace the binder: each parameter set must still be bound before adding it to the batch.

## 17. Common mistakes when separating SQL, binder, and mapper

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating request values into `WHERE` instead of binding | SQL injection, quote errors, poor plan reuse. | Use `?` and `setXxx`. |
| Changing placeholder order without updating binder | Writes to wrong columns or SQL type errors. | Maintain index contract table; integration test. |
| Mapper calls `rs.next()` | Misaligned cursor, can skip first row. | Mapper reads current row only; DAO drives cursor. |
| Mapper calls `rs.close()` | DAO cannot iterate further; broken lifecycle. | DAO owns `ResultSet`. |
| Mapper uses physical column names when SQL defines aliases | `SQLException` column label not found. | Read using projection aliases. |
| Two `JOIN` columns share the name `id` | Mapper may pick the wrong ID. | Use unique aliases. |
| Treating SQL `NULL` as 0 without checking | Loses nullability information. | Call `wasNull()` right after primitive getters. |
| Repository catches all `SQLException` and returns empty | Cannot distinguish missing rows from broken DB. | Return `Optional.empty()` only after a successful empty query. |
| Each DAO opens its own connection when service expects one transaction | First step commits even if later steps fail. | Service/manager owns shared transaction and connection. |
| DAO calls `commit()` while caller orchestrates transaction | Breaks multi-step atomicity. | Clearly define who owns commit/rollback. |
| Repository returns `ResultSet` tied to a closing connection | Caller errors or connection leaks. | Return DTO/List or lifecycle-bounded streaming callback. |
| Over-engineered generic class for every SQL query | Hard-to-follow abstraction without real deduplication. | Start with simple SQL + binder + mapper. |
| Assuming `updatePrice` succeeded because no exception was thrown, ignoring count | Zero rows may have been modified. | Check `executeUpdate()`. |
| Testing only with mocked `ResultSet` | Misses SQL dialect, constraints, and real parameter indexes. | Integration test with test DB and defined schema. |
| Putting SQL in services and mappers in controllers | Breaks data boundaries, hard to test and maintain. | Keep JDBC details in DAO/Repository. |

## 18. Practice exercises

### Exercise 1 — Refactor a mixed-responsibility method

Take a `findProductBySku(...)` method that puts SQL, binding, and mapping in one block and refactor it into:

- `ProductSql.FIND_BY_SKU`.
- `ProductBinder.bindFindBySku(...)`.
- `ProductRowMapper.map(rs)`.
- `JdbcProductRepository.findBySku(...)`.

Verify that an SKU containing quotes is bound as data rather than concatenated into SQL. When no row matches, return `Optional.empty()`; on SQL failure, never return a fake empty result.

### Exercise 2 — Verify parameter ordering in INSERT

Create the `product` schema and insert `id=101, sku='BOOK-A', price=129.90, stock=4`. Read it back via `findById` to verify every field. Then intentionally swap `setString(2, ...)` and `setString(3, ...)` in a separate test and observe the silent data corruption that can happen even when SQL throws no exception.

### Exercise 3 — Change projection while keeping aliases stable

Rename a physical column in a test schema or create a matching view, then update only `ProductSql.COLUMNS` so it still emits `id/name/price` aliases. Confirm `ProductRowMapper` needs no edits when the contract stays intact. If an alias changes, write a failing test demonstrating the mapping contract broke.

### Exercise 4 — Test nullability

Add a `reorder_level INTEGER NULL` column and update the mapper to return `Integer` instead of `int`. Insert one row with `reorder_level = NULL` and one with `reorder_level = 0`; use `wasNull()` to prove the two states are not confused.

### Exercise 5 — Share a Connection across two DAOs

Implement `ReservationRepository.insert(Connection, ...)` without closing the connection, and coordinate it with `ProductCommands.decreaseStock(...)` inside one service transaction. Intentionally trigger a duplicate reservation ID failure on the second step; verify stock rolls back. Compare with a version where each DAO opens its own auto-commit connection.

### Exercise 6 — Batching with the binder

Given a list of 100 `Product` instances, call `ProductBinder.bindInsert(...)` before each `addBatch()`. Inspect `executeBatch()` and row counts after commit; trigger a duplicate SKU error and roll back the entire batch. Identify when splitting batches into chunks becomes necessary.

### Exercise 7 — Bounding large results

Run `findInStock(0)` on a large table and measure heap usage. Design an additional paginated method with a stable `ORDER BY product_id`, or a streaming callback keeping the connection in a short controlled scope. Explain why `setFetchSize(100)` alone does not stop `List<Product>` from growing in memory.

## 19. Self-check questions

**1. Why separate `ProductSql` from `ProductBinder`?**

Because SQL defines query structure and placeholder positions, while the binder defines values and types assigned to each slot. Separating them clarifies inspection and testing, though the index contract between both must still be maintained.

**2. Why shouldn't `RowMapper.map(rs)` call `rs.next()`?**

Because it only maps the current row into an object. The DAO controls iteration, allowing the same mapper to serve single-row and multi-row queries without skipping rows.

**3. Does `rs.getString("name")` read a Java field name or a physical SQL column?**

It reads the **`ResultSet` column label**. SQL `display_name AS name` supplies the label `name`; the getter has no knowledge of Java field names outside the mapper code.

**4. Why is `getBigDecimal("price")` better than `getDouble("price")` for `DECIMAL(12,2)`?**

Because `BigDecimal` represents base-10 decimals accurately, avoiding binary floating-point rounding errors of `double` in monetary calculations.

**5. Why does `findById` return `Optional.empty()` while connection failures throw an exception?**

No row found is a valid outcome of a successful query. A broken connection is an execution failure; returning empty would mislead callers into thinking the product does not exist.

**6. Do two Repository methods called inside one service automatically share a transaction?**

No. If each method borrows its own auto-commit connection, they can run as two independent transactions. They must share a connection or use a transaction manager with an explicit binding mechanism.

**7. Why does `ProductBinder.bindDecreaseStock` bind `quantity` twice?**

Because the `UPDATE` statement uses that value at two placeholders: the subtraction `stock - ?` and the predicate `stock >= ?`. JDBC does not automatically link two placeholders.

**8. When should you create a new read model/mapper?**

When the projection differs significantly (for instance, a `JOIN` returning both reservation and product fields), a `ProductRowMapper` expecting only `Product` labels no longer fits the contract.

## 20. Checklist before shipping a DAO/Repository

- **SQL:** Are SQL statements centralized or clearly organized, with stable projection aliases and no careless `SELECT *`?
- **Parameters:** Are all request values bound via `PreparedStatement`; do binders match placeholder count, order, and types?
- **Dynamic identifiers:** Do dynamic table/column/sort names pass through an allowlist rather than direct input concatenation?
- **Mapper:** Does it read only the **current row** of `ResultSet` without driving the cursor or closing resources?
- **SQL/Java types:** Are `BigDecimal` for decimals, `wasNull()` for nullable primitives, and proper date/time and LOB handling in place?
- **Outcomes:** Does the code distinguish `Optional.empty()` / 0 update count from `SQLException`, without swallowing data errors?
- **Resources:** Are `ResultSet`, `PreparedStatement`, and `Connection` closed with `try-with-resources` by their respective owners?
- **Transactions:** Is it clear which service/DAO/manager owns the connection and `commit()/rollback()`, avoiding accidental split transactions in atomic workflows?
- **Performance:** Are N+1 queries avoided, large lists bounded, and connections held strictly for their intended lifetime?
- **Testing:** Have SQL, binders, mappers, constraints, rollbacks, and alias contracts been integration-tested against a test database with a defined schema and real DBMS/driver where needed?
- **Maintainability:** Do the separated classes genuinely make the code easier to change and test, rather than adding hollow abstraction layers?

**Remember:** In JDBC, **the DAO/Repository orchestrates data access**, **SQL defines the query**, **the binder assigns the right values to `?`**, and **the row mapper turns a `ResultSet` row into a Java object**. Keep the contract aligned across projections, aliases, placeholders, and types; close resources at the owner; and place transaction boundaries at the layer with full business context. Separating these three responsibilities makes CRUD operations, parameterized queries, and error handling cleaner, easier to test, and safer as systems evolve.
