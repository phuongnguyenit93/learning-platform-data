# Performing CRUD with Parameterized Queries and Generated Keys

In a Java application accessing a relational database, **CRUD** stands for *Create*, *Read*, *Update*, and *Delete* records. With **JDBC**, these four operations are more than four SQL statements: developers must pass values safely using `PreparedStatement`, read data via `ResultSet`, retrieve **database-generated keys** after an `INSERT`, inspect affected row counts, and manage `Connection` and transaction lifecycles.

This integrated practice lab builds a product repository in **plain JDBC** using `DataSource`, `PreparedStatement`, `ResultSet`, `Statement.RETURN_GENERATED_KEYS`, and `Connection.commit()/rollback()`. The scenario involves a products table with an auto-generated primary key and a related tags table—enough to verify **generated keys**, **parameterized CRUD**, and **multi-statement transaction atomicity**.

**Final outcome:** create a product and receive its database-generated ID; query by ID; read a page of data; perform a version-checked update; delete; and test that inserting a product rolls back if tagging fails.

## 1. Learning objectives

After this lesson, you will be able to:

1. Create a schema with an auto-generated primary key, foreign keys, and data constraints.
2. Use `PreparedStatement` and `setString`, `setLong`, `setInt`, and `setBigDecimal` in the right parameter order.
3. Distinguish `executeUpdate()` from `executeQuery()`.
4. Request generated keys with `Statement.RETURN_GENERATED_KEYS` and read them via `getGeneratedKeys()`.
5. Pass the database-generated ID into a child-table INSERT within the **same transaction**.
6. Map a `ResultSet` to a domain object and handle SQL `NULL` properly.
7. Use `version` to prevent updating or deleting records based on stale state.
8. Distinguish 0 or 1 affected rows from `SQLException` errors.
9. Keep result lists bounded without loading the entire table into RAM.
10. Test CRUD and rollback behavior on a real DBMS and driver.

The examples use **Java 8+**. Each environment requires a `DataSource` configured with the appropriate JDBC driver, URL, authentication, and privileges; Java SE only provides the `DataSource` **interface** and does not open connections to any DBMS on its own.

## 2. Schema and data contract

Suppose a product catalog application has the following attributes:

| Attribute | SQL type | Java type | Rules |
| --- | --- | --- | --- |
| `id` | `BIGINT` identity | `long` | DB-generated, never sent by client on create |
| `sku` | `VARCHAR(40)` | `String` | Non-empty, unique |
| `name` | `VARCHAR(150)` | `String` | Non-empty |
| `price` | `DECIMAL(18,2)` | `BigDecimal` | Non-negative, 2 decimal places |
| `quantity` | `INTEGER` | `int` | Non-negative |
| `version` | `BIGINT` | `long` | Defaults to 0; incremented on each successful UPDATE |

A second table stores tags for products, such as `office` or `accessory`. Each product cannot have duplicate tags.

~~~sql
CREATE TABLE catalog_product (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    price DECIMAL(18, 2) NOT NULL CHECK (price >= 0),
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE product_tag (
    product_id BIGINT NOT NULL,
    tag VARCHAR(40) NOT NULL,
    PRIMARY KEY (product_id, tag),
    FOREIGN KEY (product_id)
        REFERENCES catalog_product(id)
        ON DELETE CASCADE
);
~~~

This is an **illustrative schema using common SQL syntax**, suited for DBMSs supporting standard identity columns such as modern PostgreSQL versions. MySQL typically uses `BIGINT AUTO_INCREMENT`; SQL Server uses `BIGINT IDENTITY(1,1)`; SQLite has its own `INTEGER PRIMARY KEY` semantics. Do not assume identical DDL and `CHECK` constraints work the same way across all DBMS versions.

**Why enforce constraints in the DB?** Java validation catches errors early, yet another job, migration, or program can still access the same database. `UNIQUE(sku)`, primary keys, foreign keys, and check constraints preserve data integrity at the source. Conversely, constraints do not replace user authorization checks.

### Entity-relationship diagram

~~~mermaid
erDiagram
    CATALOG_PRODUCT ||--o{ PRODUCT_TAG : contains
    CATALOG_PRODUCT {
        BIGINT id PK
        VARCHAR sku UK
        VARCHAR name
        DECIMAL price
        INTEGER quantity
        BIGINT version
    }
    PRODUCT_TAG {
        BIGINT product_id PK,FK
        VARCHAR tag PK
    }
~~~

`ON DELETE CASCADE` is merely an example policy: when a product is deleted, its tags are removed as well. If you need to preserve history or audit trails, design a separate history table instead of cascade-deleting it.

## 3. PreparedStatement protects values, not string-concatenated SQL

Risky code:

~~~java
String sql = "INSERT INTO catalog_product (sku, name, price, quantity) "
           + "VALUES ('" + sku + "', '" + name + "', "
           + price + ", " + quantity + ")";
~~~

`sku` or `name` might contain quotes, special characters, or untrusted input that alters SQL syntax. The right approach keeps the SQL structure fixed and uses `?` for **values**:

~~~java
String sql = "INSERT INTO catalog_product "
           + "(sku, name, price, quantity) VALUES (?, ?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, sku);
    ps.setString(2, name);
    ps.setBigDecimal(3, price);
    ps.setInt(4, quantity);
    int affected = ps.executeUpdate();
}
~~~

Parameter indexes start at **1**. For date/time, LOB, or `NULL` columns, use getters/setters matching the SQL type and driver support—for example `setNull(index, Types.VARCHAR)` when setting a typed SQL NULL.

`?` placeholders **cannot** replace table or column names:

~~~sql
-- Wrong: a table name is not a bindable value.
SELECT * FROM ? WHERE id = ?;

-- Wrong: a sort column cannot be bound with ?.
SELECT * FROM catalog_product ORDER BY ?;
~~~

If the application must choose a table, column, or sort direction from input, use an **allowlist of fixed SQL fragments**. Never concatenate raw user strings directly into SQL structure.

## 4. Generated keys: from INSERT to getGeneratedKeys

For a database-generated `id` column, the `INSERT` omits `id`:

~~~sql
INSERT INTO catalog_product (sku, name, price, quantity)
VALUES (?, ?, ?, ?);
~~~

JDBC lets you instruct the driver to return generated keys when preparing the statement:

~~~java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Statement;

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO catalog_product "
      + "(sku, name, price, quantity) VALUES (?, ?, ?, ?)",
        Statement.RETURN_GENERATED_KEYS)) {

    ps.setString(1, "KB-100");
    ps.setString(2, "Keyboard");
    ps.setBigDecimal(3, new java.math.BigDecimal("249.90"));
    ps.setInt(4, 12);

    if (ps.executeUpdate() != 1) {
        throw new java.sql.SQLException("INSERT did not affect exactly 1 row");
    }

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new java.sql.SQLException(
                    "Driver did not return a generated key");
        }
        long productId = keys.getLong(1);
        if (keys.wasNull()) {
            throw new java.sql.SQLException(
                    "Generated key was SQL NULL");
        }

        // Use productId within the same transaction.
    }
}
~~~

**Distinguish three steps:**

1. `executeUpdate()` executes a data-modifying operation and returns the reported affected row count.
2. `getGeneratedKeys()` returns a `ResultSet` containing key values supplied by the driver for that statement.
3. `commit()` confirms the transaction. **Obtaining a generated key does not mean the record is committed yet.**

Always read generated keys while the `PreparedStatement` is still open. If no key is returned or the driver produces an invalid result, fail rather than guessing the ID via `SELECT MAX(id)`.

### Why not use MAX(id)?

Another transaction might insert a new row between your INSERT and SELECT MAX, causing MAX to belong to an unrelated product. Under concurrency, you cannot reliably infer the ID of the statement you just executed from the table's maximum value.

### Retrieving keys across drivers/DBMSs

| Approach | When appropriate | Limitations |
| --- | --- | --- |
| `Statement.RETURN_GENERATED_KEYS` | General JDBC approach | Requires driver support and validating returned data |
| `prepareStatement(sql, new String[]{"id"})` | Want to specify exact key column(s) | Support and column-name resolution depend on the driver |
| PostgreSQL `INSERT ... RETURNING id` | SQL dialect returning keys directly | Use `executeQuery()` for statements returning a result set |
| SQL Server `OUTPUT INSERTED.id` | SQL Server-specific | Must account for triggers, SQL syntax, and driver |
| Vendor-specific API | When standard API does not fit | Isolate vendor dependency inside a DAO adapter |

`Connection.getMetaData().supportsGetGeneratedKeys()` reports what the driver advertises, but **a real INSERT test** is still essential. Batch inserts with generated keys are subtler: do not assume the count and order of returned keys match inputs identically across every driver.

## 5. Repository design and transaction boundaries

We will implement a `ProductRepository` that holds a `DataSource`. Each write call will:

1. Acquire a connection.
2. Disable auto-commit before DML.
3. Execute one or more parameterized SQL statements.
4. Check affected rows and generated keys.
5. Commit on completion; attempt rollback on error.
6. Close statements, result sets, and connections with `try-with-resources`.

~~~mermaid
flowchart TD
    A["Validate inputs"] --> B["getConnection + setAutoCommit(false)"]
    B --> C["INSERT product"]
    C --> D["getGeneratedKeys -> productId"]
    D --> E["INSERT product_tag with productId"]
    E --> F{"All operations succeeded?"}
    F -->|Yes| G["commit + return productId"]
    F -->|No| H["rollback + throw error"]
    G --> I["READ/UPDATE/DELETE with generated ID"]
~~~

The crux of multi-table transactions: **all SQL statements must share the same `Connection`**. If inserting the product opens connection A while inserting tags opens connection B, rolling back A cannot undo statements already committed on B.

### Method contract

| Method | Result | Meaning |
| --- | --- | --- |
| `create(...)` | `long` | Database-generated ID, returned only after commit |
| `createWithTags(...)` | `long` | Product and tags commit together or roll back together |
| `findById(id)` | `Optional<Product>` | Empty when no row exists; DB errors still throw `SQLException` |
| `listAfterId(lastId, limit)` | `List<Product>` | Small page, ordered by ascending ID, max 100 rows |
| `update(..., expectedVersion)` | `boolean` | `true` when exactly 1 row updated and committed |
| `delete(id, expectedVersion)` | `boolean` | `true` when exactly 1 row deleted and committed |

For `update`/`delete`, `false` may mean **the ID does not exist or the version does not match**. This lab deliberately does not differentiate the two to avoid an extra pre-check susceptible to race conditions; applications needing distinct error codes require an explicit contract and coordination.

## 6. Complete Java code: ProductRepository

The Java 8+ example below uses only standard JDBC and Java SE libraries. In real projects you might separate `Product` into a model file and the repository into its own class; this lesson keeps them together so the reader can follow the entire data flow.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public static final class Product {
        public final long id;
        public final String sku;
        public final String name;
        public final BigDecimal price;
        public final int quantity;
        public final long version;

        public Product(long id, String sku, String name,
                BigDecimal price, int quantity, long version) {
            this.id = id;
            this.sku = sku;
            this.name = name;
            this.price = price;
            this.quantity = quantity;
            this.version = version;
        }
    }

    private static void requireText(
            String value, String field, int maxLength) {
        if (value == null || value.trim().isEmpty()
                || value.length() > maxLength) {
            throw new IllegalArgumentException(
                    "Invalid " + field);
        }
    }

    private static BigDecimal requirePrice(BigDecimal price) {
        Objects.requireNonNull(price, "price");
        if (price.signum() < 0) {
            throw new IllegalArgumentException(
                    "Price must not be negative");
        }

        try {
            BigDecimal exact =
                    price.setScale(2, RoundingMode.UNNECESSARY);

            if (exact.precision() > 18) {
                throw new IllegalArgumentException(
                        "Price exceeds DECIMAL(18,2)");
            }
            return exact;
        } catch (ArithmeticException scaleError) {
            throw new IllegalArgumentException(
                    "Price has more than 2 decimal places",
                    scaleError);
        }
    }

    private static void requireQuantity(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException(
                    "Quantity must not be negative");
        }
    }

    private static void requireId(long id) {
        if (id <= 0) {
            throw new IllegalArgumentException(
                    "ID must be positive");
        }
    }

    private static void rollbackBestEffort(
            Connection c, Throwable primary) {
        try {
            c.rollback();
        } catch (SQLException rollbackError) {
            primary.addSuppressed(rollbackError);
        }
    }

    // Inserts product using the outer transaction's connection.
    // Helper does NOT commit on its own.
    private static long insertProduct(
            Connection c, String sku, String name,
            BigDecimal price, int quantity) throws SQLException {

        String sql = "INSERT INTO catalog_product "
                   + "(sku, name, price, quantity) "
                   + "VALUES (?, ?, ?, ?)";

        try (PreparedStatement ps = c.prepareStatement(
                sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, sku);
            ps.setString(2, name);
            ps.setBigDecimal(3, price);
            ps.setInt(4, quantity);
            ps.setQueryTimeout(10);

            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                        "INSERT product did not affect exactly 1 row");
            }

            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new SQLException(
                            "No generated key");
                }

                long id = keys.getLong(1);
                if (keys.wasNull() || id <= 0) {
                    throw new SQLException(
                            "Invalid generated key");
                }

                if (keys.next()) {
                    throw new SQLException(
                            "Single-product INSERT returned multiple keys");
                }
                return id;
            }
        }
    }

    // CREATE without tags.
    public long create(String sku, String name,
            BigDecimal price, int quantity) throws SQLException {
        return createWithTags(
                sku, name, price, quantity,
                Collections.<String>emptyList());
    }

    // CREATE with multiple tags; all in one transaction.
    public long createWithTags(
            String sku, String name, BigDecimal price,
            int quantity, List<String> tags) throws SQLException {

        requireText(sku, "sku", 40);
        requireText(name, "name", 150);
        BigDecimal exactPrice = requirePrice(price);
        requireQuantity(quantity);
        Objects.requireNonNull(tags, "tags");

        if (tags.size() > 20) {
            throw new IllegalArgumentException(
                    "At most 20 tags are supported per create");
        }
        for (String tag : tags) {
            requireText(tag, "tag", 40);
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);

            try {
                long id = insertProduct(
                        c, sku, name, exactPrice, quantity);

                if (!tags.isEmpty()) {
                    String sql = "INSERT INTO product_tag "
                               + "(product_id, tag) VALUES (?, ?)";

                    try (PreparedStatement ps = c.prepareStatement(sql)) {
                        ps.setQueryTimeout(10);
                        for (String tag : tags) {
                            ps.setLong(1, id);
                            ps.setString(2, tag);
                            if (ps.executeUpdate() != 1) {
                                throw new SQLException(
                                        "INSERT tag did not affect exactly 1 row");
                            }
                        }
                    }
                }

                c.commit();
                return id;

            } catch (SQLException | RuntimeException failure) {
                rollbackBestEffort(c, failure);
                throw failure;
            }
        }
    }

    // READ one record by generated ID.
    public Optional<Product> findById(long id)
            throws SQLException {
        requireId(id);

        String sql = "SELECT id, sku, name, price, quantity, version "
                   + "FROM catalog_product WHERE id = ?";

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setQueryTimeout(10);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                Product product = mapProduct(rs);
                if (rs.next()) {
                    throw new SQLException(
                            "Primary key returned multiple rows");
                }
                return Optional.of(product);
            }
        }
    }

    // READ multiple records with a small bound.
    public List<Product> listAfterId(long lastId, int limit)
            throws SQLException {
        if (lastId < 0 || limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                    "Invalid lastId/limit");
        }

        String sql = "SELECT id, sku, name, price, quantity, version "
                   + "FROM catalog_product WHERE id > ? "
                   + "ORDER BY id ASC";

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, lastId);
            ps.setMaxRows(limit);
            ps.setQueryTimeout(10);

            List<Product> page = new ArrayList<>(limit);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    page.add(mapProduct(rs));
                }
            }
            return page;
        }
    }

    // UPDATE conditioned on version to prevent lost updates.
    public boolean update(
            long id, long expectedVersion, String newName,
            BigDecimal newPrice, int newQuantity)
            throws SQLException {

        requireId(id);
        if (expectedVersion < 0) {
            throw new IllegalArgumentException(
                    "Invalid version");
        }
        requireText(newName, "name", 150);
        BigDecimal exactPrice = requirePrice(newPrice);
        requireQuantity(newQuantity);

        String sql = "UPDATE catalog_product SET "
                   + "name = ?, price = ?, quantity = ?, "
                   + "version = version + 1 "
                   + "WHERE id = ? AND version = ?";

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);

            try {
                int affected;
                try (PreparedStatement ps = c.prepareStatement(sql)) {
                    ps.setString(1, newName);
                    ps.setBigDecimal(2, exactPrice);
                    ps.setInt(3, newQuantity);
                    ps.setLong(4, id);
                    ps.setLong(5, expectedVersion);
                    ps.setQueryTimeout(10);
                    affected = ps.executeUpdate();
                }

                if (affected < 0 || affected > 1) {
                    throw new SQLException(
                            "Unexpected UPDATE row count");
                }
                c.commit();
                return affected == 1;

            } catch (SQLException | RuntimeException failure) {
                rollbackBestEffort(c, failure);
                throw failure;
            }
        }
    }

    // DELETE only when version still matches.
    public boolean delete(long id, long expectedVersion)
            throws SQLException {

        requireId(id);
        if (expectedVersion < 0) {
            throw new IllegalArgumentException(
                    "Invalid version");
        }

        String sql = "DELETE FROM catalog_product "
                   + "WHERE id = ? AND version = ?";

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);

            try {
                int affected;
                try (PreparedStatement ps = c.prepareStatement(sql)) {
                    ps.setLong(1, id);
                    ps.setLong(2, expectedVersion);
                    ps.setQueryTimeout(10);
                    affected = ps.executeUpdate();
                }

                if (affected < 0 || affected > 1) {
                    throw new SQLException(
                            "Unexpected DELETE row count");
                }
                c.commit();
                return affected == 1;

            } catch (SQLException | RuntimeException failure) {
                rollbackBestEffort(c, failure);
                throw failure;
            }
        }
    }

    private static Product mapProduct(ResultSet rs)
            throws SQLException {
        long id = rs.getLong("id");
        if (rs.wasNull()) {
            throw new SQLException("id was SQL NULL");
        }

        String sku = rs.getString("sku");
        String name = rs.getString("name");
        BigDecimal price = rs.getBigDecimal("price");

        int quantity = rs.getInt("quantity");
        boolean quantityWasNull = rs.wasNull();

        long version = rs.getLong("version");
        boolean versionWasNull = rs.wasNull();

        if (sku == null || name == null || price == null
                || quantityWasNull || versionWasNull) {
            throw new SQLException(
                    "Missing required product column");
        }

        return new Product(
                id, sku, name, price, quantity, version);
    }
}
~~~

### Explaining key design choices

**`insertProduct` takes `Connection` as a parameter.** Thus it participates in `createWithTags`'s transaction instead of opening a separate connection or committing early. This is a prerequisite for rolling back the entire operation if a tag fails.

**`getGeneratedKeys()` is read before commit.** The generated key can already serve as `product_tag.product_id` inside the transaction, yet the method only returns the ID after `commit()` succeeds.

**`BigDecimal` is normalized strictly.** `setScale(2, RoundingMode.UNNECESSARY)` rejects prices that would require rounding; `precision()` checks the decimal limit per the demo schema. Negative prices or quantities are rejected before sending SQL. Exact Unicode/VARCHAR length rules can differ between DBMSs and should be tested on real data.

**`mapProduct` never guesses SQL NULL.** `getLong`/`getInt` are followed by `wasNull()`. For `String` and `BigDecimal`, `null` is checked directly.

**`listAfterId` only creates a bounded list.** `setMaxRows(limit)` caps the rows returned by JDBC but does not guarantee the DB server only reads/sorts `limit` rows. For large workloads, prefer `LIMIT ?` or `FETCH FIRST` per dialect with an appropriate index.

**`update` and `delete` use optimistic locking.** If the record was updated by another transaction after the caller read it, `version` has changed and the command with the old condition affects 0 rows. Never automatically retry and blindly overwrite.

**`rollbackBestEffort` preserves the original error.** If rollback also fails, the rollback exception is added as `suppressed`. If the connection is severely broken, it must not be reused for further work.

**Transaction scope is clearly defined.** This class opens a transaction per write call, which fits a standalone lab. In Spring or a Unit of Work with a transaction manager, let the orchestration layer own commit/rollback; do not embed self-commit inside child DAOs.

## 7. Running the full cycle: create, read, update, delete

Assume `dataSource` is configured and both tables exist:

~~~java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.List;

ProductRepository repository =
        new ProductRepository(dataSource);

// CREATE: database generates id.
long id = repository.createWithTags(
        "KB-100", "Mechanical keyboard",
        new BigDecimal("249.90"), 12,
        Arrays.asList("office", "accessory"));

// READ: fetch by generated key.
ProductRepository.Product original =
        repository.findById(id).get();

// UPDATE: version starts at 0 per schema.
boolean updated = repository.update(
        id, original.version, "Keyboard v2",
        new BigDecimal("259.90"), 10);

if (!updated) {
    throw new IllegalStateException(
            "Record no longer has expected version");
}

// READ: fetch new version after update.
ProductRepository.Product latest =
        repository.findById(id).get();

// READ in small pages, without loading entire table.
List<ProductRepository.Product> page =
        repository.listAfterId(0L, 20);

// DELETE: delete only if version still matches.
boolean deleted = repository.delete(id, latest.version);

boolean missing = !repository.findById(id).isPresent();
~~~

Notes:

- `original.version` is read from the database, not estimated from the number of method calls.
- When `update(...)` returns `false`, the caller must handle the conflict or missing record; do not automatically resend an `UPDATE` without the version condition.
- `deleted=false` is not equivalent to `SQLException`. One is an unmatched predicate, while the other is a data access error.
- `ON DELETE CASCADE` in the demo schema removes child tags when the product is deleted. Without cascade, DELETE may fail due to the foreign key.
- In multi-tenant systems, `WHERE` predicates must include the authenticated tenant/owner scope; this example only illustrates products within a single data scope.

## 8. Reading and updating properly: ResultSet, affected rows, version

### 8.1. READ: `executeQuery` and `Optional`

A `SELECT` returns a `ResultSet` and requires calling `rs.next()`:

~~~java
try (ResultSet rs = ps.executeQuery()) {
    if (!rs.next()) {
        return Optional.empty();
    }
    // Map current record.
}
~~~

Finding zero rows is a **normal data outcome**, unlike a database outage. Do not catch `SQLException` and return `Optional.empty()`, as doing so hides infrastructure failures.

### 8.2. UPDATE: preventing lost updates

Suppose A and B both read product `id=100` with `version=0`:

~~~text
A reads version=0.
B reads version=0.
A updates quantity=11, version increments to 1, and commits.
B attempts to update quantity=9 based on version=0.
~~~

Safe SQL:

~~~sql
UPDATE catalog_product
SET name = ?, price = ?, quantity = ?,
    version = version + 1
WHERE id = ? AND version = ?;
~~~

B will affect **0 rows** if A has already committed and version is 1. Dropping `AND version = ?` lets B overwrite A's change. When you need to distinguish `not found` from `conflict` to return HTTP 404/409, the service layer must define an appropriate contract and race-handling strategy.

Even with identical name/price/quantity, this UPDATE still increments version if the condition matches, making counts more consistent while potentially creating a new version despite unchanged business values. That is a design decision, not a JDBC mandate.

### 8.3. DELETE: protecting modified records

~~~sql
DELETE FROM catalog_product
WHERE id = ? AND version = ?;
~~~

- `affected == 1`, commit succeeds: one record was deleted.
- `affected == 0`: ID does not exist or version has changed.
- `affected > 1`: violates the unique ID assumption; must raise an error.
- `SQLException`: DB, constraint, or connection error; do not turn into `false`.
- Network error at commit: outcome may be indeterminate; do not assume the delete failed.

### 8.4. Paginated READs

`listAfterId(lastId, limit)` uses `WHERE id > ? ORDER BY id ASC` to fetch records after a given ID. Callers take the last ID of the previous page as the checkpoint for the next page.

~~~java
List<ProductRepository.Product> page =
        repository.listAfterId(0L, 50);

if (!page.isEmpty()) {
    long lastId = page.get(page.size() - 1).id;
    List<ProductRepository.Product> next =
            repository.listAfterId(lastId, 50);
}
~~~

This is ID-based keyset pagination. **Pagination does not automatically create a snapshot**: if rows are inserted, deleted, or updated between pages, results can change. Reports needing point-in-time consistency require dedicated isolation/snapshot or export mechanisms.

## 9. Multi-table transactions: generated keys feed child tables

Look at the execution timeline of `createWithTags`:

~~~text
BEGIN
INSERT catalog_product -> generated id = 501
INSERT product_tag(501, "office")
INSERT product_tag(501, "accessory")
COMMIT
~~~

If we replace the second tag with `"office"` again:

~~~text
BEGIN
INSERT catalog_product -> generated id = 502
INSERT product_tag(502, "office")
INSERT product_tag(502, "office")  -- duplicate PRIMARY KEY
ROLLBACK
~~~

A real transaction on a rollback-capable DBMS will **leave neither product 502 nor the inserted tag**, even though the identity generator may have consumed ID 502. The next insert **does not have to** reuse ID 502; gaps in an ID sequence are not bugs.

This explains why the method must read `getGeneratedKeys()` before commit, yet only return the ID after commit succeeds.

### What if each operation opened its own Connection?

~~~java
// Broken atomicity: insertProduct auto-commits on A,
// insertTag uses B; rolling back B cannot undo product on A.
long id = productDao.createWithItsOwnConnection(...);
tagDao.insertWithItsOwnConnection(id, "office");
~~~

Two DAOs that each open their own connection do not form a transaction merely by being called sequentially. In a service spanning multiple DAOs, pass the **same connection** or use a transaction manager so every operation joins the same transaction.

### Is a Savepoint needed here?

The scenario requires “product and all tags succeed together or fail together,” so rolling back the **entire transaction** is appropriate. Savepoints help when a secondary step may fail while business rules still allow committing the primary work; however, you must verify DBMS support and post-error transaction state. A savepoint is not a sub-transaction with an independent commit.

## 10. Caution when COMMIT fails

An important edge case: the database receives `COMMIT` and persists durably, yet the response to the client is lost due to a network error. JDBC may throw `SQLException` even though the database **has committed**.

Consequences:

- A `SQLException` from `commit()` **does not prove** rollback.
- Calling `rollback()` on a broken connection is only best-effort; it cannot undo a completed commit.
- Never automatically retry product creation using a new SKU or operation key, as that can create business duplicates.
- If SKU is the true unique identifier of the product, you can use it to reconcile state, strictly according to the **business contract**.
- For critical operations, design an **idempotency key**, unique constraints, and a verification query over a fresh connection once the database recovers.

Single-statement auto-commit operations can also have an **indeterminate outcome** if the reply is lost. Managing transactions explicitly defines boundaries, but does not by itself eliminate lost-reply ambiguity on commit.

## 11. Integration testing CRUD, generated keys, and rollback

Mocking `Connection` verifies that methods were called, but cannot prove the database actually generates keys or rolls back properly. You need a **test database with the real driver/DBMS**, or at least an integration suite close to production.

### Test matrix

| Scenario | Operation | Expected outcome |
| --- | --- | --- |
| Normal insert | Create new product | Receive ID, `findById` sees matching SKU/price/quantity |
| Generated key | Omit `id` column | Driver returns ID of the newly created row |
| Missing ID | `findById` with nonexistent ID | `Optional.empty()` |
| Duplicate SKU | Two creates with same SKU | Second fails constraint; original not overwritten |
| Successful update | Use current version | Data changes, version increments |
| Stale update | Use old version | Returns `false`, does not overwrite |
| Stale delete | Delete with old version | Returns `false` |
| Successful delete | Delete with current version | Record disappears |
| Insert multiple tags | Product + tags succeed | Both observable after commit |
| Duplicate tag | Two identical tags in one transaction | Both product and uncommitted tag rolled back |
| Bad input | Negative price, negative quantity, blank name | Validation rejects |
| Precision | Price `123.45`, Unicode name | Reads back accurately |
| Small page | `listAfterId` | Ascending order, count within limit |
| Concurrent updates | Same `expectedVersion` | Both cannot overwrite based on the same old version |

### JUnit 5 example

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.Arrays;
import java.util.UUID;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;

final class ProductRepositoryIT {
    // TestDb is a project fixture, NOT part of Java/JDBC.
    // DataSource points to the TEST database/schema with both tables.
    private final DataSource ds = TestDb.dataSource();
    private final ProductRepository repo =
            new ProductRepository(ds);

    @Test
    void fullCrudRoundTrip() throws Exception {
        String sku = "SKU-" + UUID.randomUUID();

        long id = repo.create(
                sku, "Keyboard",
                new BigDecimal("123.45"), 8);

        try {
            ProductRepository.Product before =
                    repo.findById(id).get();

            assertEquals(sku, before.sku);
            assertEquals("Keyboard", before.name);
            assertEquals(0, before.price.compareTo(
                    new BigDecimal("123.45")));
            assertEquals(8, before.quantity);
            assertEquals(0L, before.version);

            assertTrue(repo.update(
                    id, before.version, "New Keyboard",
                    new BigDecimal("130.00"), 6));

            // Old version is no longer valid.
            assertFalse(repo.update(
                    id, before.version, "Overwrite",
                    new BigDecimal("1.00"), 1));

            ProductRepository.Product after =
                    repo.findById(id).get();

            assertEquals("New Keyboard", after.name);
            assertEquals(1L, after.version);

            assertFalse(repo.delete(id, before.version));
            assertTrue(repo.delete(id, after.version));
            assertFalse(repo.findById(id).isPresent());

        } finally {
            cleanupProduct(id);
        }
    }

    @Test
    void duplicateTagRollsBackProduct() throws Exception {
        String sku = "SKU-" + UUID.randomUUID();

        // PRIMARY KEY(product_id, tag) on product_tag
        // causes the second tag INSERT to fail.
        assertThrows(java.sql.SQLException.class,
                () -> repo.createWithTags(
                        sku, "Test mouse",
                        new BigDecimal("50.00"), 2,
                        Arrays.asList("same", "same")));

        // A new connection observes committed data.
        try (Connection c = ds.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT COUNT(*) FROM catalog_product "
                   + "WHERE sku = ?")) {

            ps.setString(1, sku);
            try (ResultSet rs = ps.executeQuery()) {
                assertTrue(rs.next());
                assertEquals(0, rs.getInt(1));
            }
        }
    }

    private void cleanupProduct(long id) throws Exception {
        // Test database only! ON DELETE CASCADE cleans up tags.
        try (Connection c = ds.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "DELETE FROM catalog_product WHERE id = ?")) {
            ps.setLong(1, id);
            ps.executeUpdate();
        }
    }
}
~~~

**Runnability note:** `TestDb.dataSource()` must be supplied by your project via a test database, JDBC driver, and migrations; it is not a built-in JDK class. If the `DataSource` uses framework-managed transactions, adjust the fixture to match the contract in Section 5.

**Cleanup note:** `finally` can throw cleanup errors and mask assertion failures; large test suites should preserve the primary error and attach cleanup exceptions as suppressed. Never run full-table delete commands in shared or production environments.

### Additional cases to add

- Create two products on two separate connections and verify generated IDs against SKUs to detect key mix-ups.
- Test names containing single quotes, Unicode characters, price `0.00`, and invalid scales.
- Test unsupported `getGeneratedKeys` or drivers returning different column names/order; implement verified dialect fallbacks.
- Test unique constraints and SQLState on the real DBMS, **without assuming every class-23 code is a duplicate key**.
- Test true concurrent updates with two connections and timeout-bounded coordination.
- Test network errors around commit and reconciliation workflows, rather than assuming every failure rolled back.
- Test `getConnection()`/query timeouts and pool eviction of dead connections without leaking connections on exceptions.
- Test pagination when there are more rows than the limit to ensure none are skipped or duplicated due to unstable ordering.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating `sku`/`name` directly into SQL | Injection, syntax errors | `PreparedStatement` and `?` |
| Using `?` for table/column names | Invalid SQL semantics | Fixed SQL / allowlist |
| Forgetting `RETURN_GENERATED_KEYS` | Driver may not return keys | Prepare statement with appropriate flag |
| Calling `getGeneratedKeys` after closing statement | Invalid `ResultSet` | Read within statement scope |
| Using `SELECT MAX(id)` | Picks up ID from another transaction | `getGeneratedKeys` or dialect `RETURNING` |
| Returning ID before commit | Caller mistakes uncommitted data as durable | Return after commit |
| Expecting IDs to be contiguous | False errors after rollback | Never treat IDs as gapless counters |
| Using `double` for prices | Binary floating-point inaccuracy | `BigDecimal`/`DECIMAL` |
| Not calling `wasNull()` after primitive getters | Confuses SQL NULL with 0 | Check immediately after getter |
| UPDATE without version under concurrency | Lost updates | `WHERE version=?` and increment version |
| Inserting product/tags on two connections | Partial commit | Single connection/transaction |
| Catching `SQLException` and returning `false`/empty | Masks infrastructure failures | Distinguish missing rows from SQL errors |
| Resetting `autoCommit=true` before rollback | Can commit unintentionally | Finish transaction before resetting |
| Loading entire table into a `List` | Heap exhaustion / heavy GC | Limits, keyset, cursors |
| Retrying INSERT after commit timeout | Duplicate data | Idempotency and reconciliation |
| Testing only with mocks | Fails to prove driver or transaction behavior | Integration tests on real DBMS |

## 13. Self-practice exercises

### Exercise 1 — Insert and read generated keys yourself

Create a `PreparedStatement` for `catalog_product`, bind four values, call `executeUpdate()`, and then call `getGeneratedKeys()`. Check the affected row count, verify the key is not SQL NULL, and use a new connection to read the row after commit.

**Hint:** Use `Statement.RETURN_GENERATED_KEYS` when preparing the statement and read the key before closing the statement.

### Exercise 2 — Why can't `?` replace a table name?

~~~java
PreparedStatement ps = connection.prepareStatement(
        "SELECT * FROM ?");
ps.setString(1, "catalog_product");
~~~

**Question:** What is wrong? If an API needs to pick between two fixed tables, what should you do?

**Hint:** `?` is only a placeholder for **values**; build an allowlist choosing between two fixed SQL queries.

### Exercise 3 — Avoiding precision bugs

Why can `new BigDecimal(0.1)` produce unexpected results? If the column is `DECIMAL(18,2)`, what is a clearer way to construct prices?

**Hint:** Use `new BigDecimal("0.10")` with explicit scale/rounding rules; never construct directly from binary `double` representations.

### Exercise 4 — Lost update

Two requests read `version=4`. A updates successfully and commits version 5. B runs `WHERE version=4`. How many rows does B affect, and what should it do?

**Hint:** 0; return a conflict or reload fresh data rather than blindly overwriting.

### Exercise 5 — Multi-statement rollback

A transaction generates ID 501, creates a product, and inserts one tag successfully; the second tag is a duplicate and fails. After rollback, does the product still exist? Must identity 501 be reused?

**Hint:** The uncommitted product must be rolled back; ID 501 can be skipped because sequences/identities do not roll back like row data.

### Exercise 6 — Conditional delete

The caller holds version 2; someone else updates to 3. What does `DELETE WHERE id=? AND version=2` return? Why not automatically re-delete with version 3?

**Hint:** 0; the record changed, so the user must re-evaluate against the latest data.

### Exercise 7 — Testing real generated keys

Design a test running two INSERTs on two connections, comparing generated IDs and re-read data. Why is this test stronger than `verify(ps).getGeneratedKeys()` on a mock?

**Hint:** It proves the real DBMS/driver returns the ID of the corresponding record and that the transaction committed.

### Exercise 8 — Network failure during commit

`commit()` throws `SQLException` after the client sends the request. Can you conclude the product was not created? What else should you design for retries?

**Hint:** No. You need an idempotency key, a unique constraint, and business-state verification on a new connection after the database recovers.

## 14. Lab completion checklist

- [ ] SQL structure is fixed; all input values are bound via `PreparedStatement`.
- [ ] Identifiers, table names, and `ORDER BY` directions are never bound with `?`.
- [ ] Schema defines an auto-generated primary key and appropriate constraints.
- [ ] INSERT omits the ID column; statement requests `RETURN_GENERATED_KEYS`.
- [ ] `getGeneratedKeys()` is read while the statement is open, and the returned key is validated.
- [ ] Neither `SELECT MAX(id)` nor sequential ID guessing is used.
- [ ] Related INSERTs share the same `Connection` and commit only when all succeed.
- [ ] `ResultSet` is mapped with proper types; SQL NULL is distinguished from defaults.
- [ ] UPDATE/DELETE check affected row counts and version state.
- [ ] Multi-row READs are bounded/paginated without loading everything into RAM.
- [ ] SQL errors are never disguised as “record not found.”
- [ ] Rollback preserves the original error; indeterminate commit outcomes have a reconciliation policy.
- [ ] JDBC resources are closed via `try-with-resources`.
- [ ] Integration tests against the target DBMS/driver cover CRUD, generated keys, unique constraints, rollback, and optimistic locking.
- [ ] Test data is isolated and never touches production environments.

**Conclusion:** A complete **JDBC** CRUD implementation combines **parameterized `PreparedStatement`s**, **`getGeneratedKeys()` for database-generated IDs**, **`ResultSet` for reading data**, and **transactions with rollback** so related writes remain atomic. Checking affected rows, update versions, SQL NULLs, pagination, and running integration tests on a real DBMS/driver turns this DAO/Repository pattern from a basic exercise into a dependable foundation for Java applications accessing relational data.
