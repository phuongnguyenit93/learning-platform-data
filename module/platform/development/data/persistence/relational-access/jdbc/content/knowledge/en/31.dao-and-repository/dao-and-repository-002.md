# Designing Contracts for Returning One, Many, or Zero Objects in JDBC

A DAO or Repository method does more than execute SQL. It must also make clear **what the caller receives** when a query returns one row, many rows, or zero rows. When the contract is ambiguous, different developers interpret `null`, empty lists, `Optional.empty()`, and exceptions differently, leading to `NullPointerException`, silently ignored data, or treating a database outage as "not found."

For example, even when looking up products, three use cases may require three different return contracts:

- A detail page looking up a product by ID: the product **may or may not exist**, fitting `Optional<Product>`.
- Listing products by category: **0, 1, or many products** may come back, fitting `List<Product>`.
- Processing a validated order referencing a required product: if the product is missing, that is a **business error**, fitting a `Product` object or throwing `ProductNotFoundException`.

This lesson belongs to the **DAO and Repository** chapter of the JDBC module. It focuses on designing meaningful return contracts, implementing them with `DataSource`, `PreparedStatement`, and `ResultSet`, distinguishing "no rows" from "SQL NULL column", handling unexpected result counts, safeguarding resources and transactions, and testing 0/1/many-row scenarios.

## 1. Start from result cardinality

**Cardinality** here means the number of rows a read operation is *allowed* to return according to business rules. Decide on cardinality **before** choosing the Java return type.

| Query Contract | Valid Row Count | Suggested Return Type | When 0 Rows | When Exceeding Limit |
|---|---:|---|---|---|
| Find optional object by key | 0 or 1 | `Optional<T>` | `Optional.empty()` | Invariant error if more than 1 row actually returned |
| Get required object | Exactly 1 | `T` | Meaningful "not found" exception | Uniqueness violation exception |
| Find all matching objects | 0 to N | `List<T>` | Empty list | All valid rows, or paginate if large |
| Check existence | `true` or `false` | `boolean` | `false` | No need to map the full object |
| Count objects | One count value | `long` | `0` if no rows match | Unrelated to row count of aggregate `ResultSet` |
| Fetch one page | 0 to page limit | `Page<T>` / dedicated result type | Page with empty `items` | Need to advance to next page |
| Run update/delete command | Affected row count | `int` or dedicated business outcome | Usually `0` affected rows | Command-dependent; may indicate invariant error |

This table does not mean every repository must support all of these types. **Each method should have one clear contract.** Its name and return type should help callers tell "not found" apart from "data access failure."

### 1.1. Decision table for 0, 1, and 2+ rows

| Actual SQL Result | `findById(): Optional<Product>` | `getRequiredById(): Product` | `listByCategory(): List<Product>` |
|---|---|---|---|
| 0 rows | `Optional.empty()` | Throws `ProductNotFoundException` | `List.of()` or another empty list |
| 1 row | `Optional.of(product)` | Returns `product` | Single-element list |
| 2+ rows | **Invalid** if contract is at-most-one; must fail | **Invalid**; do not silently pick the first row | Multi-element list |
| JDBC error | Propagate/translate exception per policy | Propagate/translate exception per policy | Propagate/translate exception per policy |

**Do not turn `SQLException` into `Optional.empty()` or an empty list.** Connection failures, missing tables, and SQL syntax errors are not empty-data cases; masking errors causes the UI to display "not found" even when the system is broken.

## 2. Three concepts easily confused

Distinguish **no rows**, **a row with a `NULL` column**, and **a row with an empty value**.

Suppose we run:

```sql
SELECT id, sku, parent_product_id
FROM catalog_products
WHERE id = ?;
```

Three different outcomes:

1. **No rows:** `rs.next()` returns `false` on the first call. There is no `Product` to map.
2. **A row where `parent_product_id IS NULL`:** `rs.next()` is `true`. Return a valid `Product` whose `parentProductId == null`, not `Optional.empty()`.
3. **A row with an empty text column:** `rs.next()` is `true`, and the column value may be `""`. Business rules determine whether an empty string is valid. Some DBMSs (notably Oracle for standard character strings) have different empty-string semantics; verify on your target DBMS.

```text
ResultSet.next()
      |
      +-- false --------------------> No object
      |                                   Optional.empty()
      |                                   or List.of()
      |
      +-- true ---------------------> One row exists
                                         |
                                         +-- nullable column: SQL NULL
                                         |         -> Java null field
                                         |
                                         +-- non-null column
                                                   -> Java value
```

Do not use `Optional<Product>` to represent "product exists but price column is NULL." The outer `Optional` describes **presence of the whole object**, whereas per-attribute nullability is part of the data model contract.

### 2.1. Reading nullable numeric columns properly

With `ResultSet.getLong(...)`, JDBC returns `0L` when the SQL column is `NULL`. Therefore check `wasNull()` **immediately after** the read:

```java
long rawParentId = rs.getLong("parent_product_id");
Long parentId = rs.wasNull() ? null : rawParentId;
```

Do not write:

```java
// Wrong: cannot tell real 0 from SQL NULL.
Long parentId = rs.getLong("parent_product_id");
```

You can use `rs.getObject("parent_product_id", Long.class)` on drivers that properly support typed getters, though conversion behavior should be tested with the actual JDBC driver. Using `getLong` + `wasNull` clearly illustrates the nullable-primitive pitfall.

### 2.2. `COUNT(*)` still returns one row

`SELECT COUNT(*) FROM catalog_products WHERE category = ?` **does not return zero rows** when no products match, as long as there is no `GROUP BY`. It returns **one row** with value `0`.

```java
try (ResultSet rs = ps.executeQuery()) {
    if (!rs.next()) {
        throw new SQLException("COUNT(*) did not return a row as expected");
    }
    long total = rs.getLong(1); // May be 0.
}
```

With `GROUP BY`, an aggregate query can **return zero rows** if no groups match. Do not build a naive helper assuming "no entities means no ResultSet row" and apply it blindly to every SQL query.

## 3. Choosing return types from business meaning

### 3.1. `Optional<T>` for queries returning at most one object

Example:

```java
Optional<Product> findById(long id) throws SQLException;
Optional<Product> findBySku(String sku) throws SQLException;
```

Callers are forced to consider the missing-data branch instead of receiving an unexpected `null`.

```java
Optional<Product> found = repository.findById(100L);

found.ifPresent(product ->
        System.out.println("SKU: " + product.sku()));

Product product = repository.findById(100L)
        .orElseThrow(() -> new ProductNotFoundException(100L));
```

**Do not call `optional.get()` without checking**, because it throws a context-free `NoSuchElementException`. If absence is normal, use `ifPresent`, `map`, `orElse`, or `isEmpty`. If absence is an error, use `orElseThrow` with a suitable exception.

`Optional<T>` is generally suited **as a method return type**; it does not need to be used for entity fields or every method parameter. Never return `null` from a method declared to return `Optional<T>`: that breaks the very null-avoidance contract.

### 3.2. `T` for a required object

Example:

```java
Product getRequiredById(long id) throws SQLException;
```

This method promises to **return an object or explain why it cannot**. When the product is not found, it can throw a domain exception like `ProductNotFoundException`.

Do not throw `SQLException` merely to signal a non-existent ID: the database is working normally and the SQL is valid. `SQLException` is for data access errors or DBMS/driver failures.

Another option is having the service call `Optional<Product>` and decide what is required. In many projects this keeps the repository simpler; there is no obligation to create both `findById` and `getRequiredById` unless both are needed.

### 3.3. `List<T>` for 0-to-many results

Example:

```java
List<Product> listByCategory(String category) throws SQLException;
```

No matching data must produce an **empty** list, never `null`. That lets callers safely write:

```java
for (Product product : repository.listByCategory("books")) {
    System.out.println(product.sku());
}
```

Without adding:

```java
// Should not be needed when the repository honors its contract:
if (products != null) {
    for (Product product : products) {
        // ...
    }
}
```

An empty list represents a **valid query result**. Depending on design, the repository can return `List.copyOf(items)` so callers cannot structurally mutate the list, or return a new mutable list; document the choice clearly in the API.

### 3.4. `Page<T>` and `Stream<T>` are not drop-in replacements for `List<T>`

If a query can return hundreds of thousands of records, `List<T>` keeps all mapped data in memory. In that case you need **pagination** or a streaming abstraction with an explicit resource lifecycle.

However, returning `Stream<Product>` from a DAO is **not automatically safer** than `List<Product>`: if the stream still depends on a closed `ResultSet` and connection, consuming it later will fail. If true streaming is needed, the API must explicitly delegate `ResultSet`/`Connection` closing or accept a callback executed while the scope stays open.

## 4. Expressing the contract through method names

Method names should signal result cardinality and missing-data handling:

| Example Name | Matching Contract | Avoiding Misunderstanding |
|---|---|---|
| `findById` | `Optional<Product>` | Does not assume the ID always exists |
| `getRequiredById` | `Product` or not-found exception | Does not return `null` when missing |
| `findBySku` | `Optional<Product>` if SKU is unique | Must have unique constraint or rule for 2+ rows |
| `listByCategory` | `List<Product>` | Empty category is not an error |
| `existsById` | `boolean` | No need to SELECT all columns and map Product |
| `countByCategory` | `long` | 0 is a valid count |
| `findPageByCategory` | `Page<Product>` | Distinguishes "empty page" from "more pages exist" |
| `deleteById` | `boolean` or affected row count | 0 deleted rows is not necessarily a SQL error |

A method named `findOneByCategory` that leaves unspecified what happens when two products share a category is error-prone. Without a uniqueness constraint, pick one of two clear intents:

- **At most one:** check for more than one row and fail the contract if found.
- **Pick one among many:** use a meaningful name like `findLatestByCategory` and specify `ORDER BY ...` per business criteria with a row limit.

**Do not use `LIMIT 1` to hide duplicate-data bugs** when business logic requires a single unique record.

## 5. Schema and model used in this lesson

We build a DAO/Repository reading products from `catalog_products`. The DDL uses common relational SQL; in real deployments data types or syntax may need DBMS-specific adjustments.

```sql
CREATE TABLE catalog_products (
    id                BIGINT PRIMARY KEY,
    sku               VARCHAR(64) NOT NULL UNIQUE,
    category          VARCHAR(80) NOT NULL,
    price             DECIMAL(12, 2) NOT NULL CHECK (price >= 0),
    parent_product_id BIGINT NULL,
    CONSTRAINT fk_product_parent
        FOREIGN KEY (parent_product_id)
        REFERENCES catalog_products(id)
);

INSERT INTO catalog_products
    (id, sku, category, price, parent_product_id)
VALUES
    (100, 'JDBC-BOOK', 'books', 120000.00, NULL),
    (101, 'JAVA-BOOK', 'books', 85000.00, 100),
    (102, 'JDBC-MUG',  'gifts', 40000.00, NULL);
```

From this data:

- `id=100` returns one product.
- `id=999` returns no product.
- `category='books'` returns **two** products.
- `category='unknown'` returns an **empty list**.
- `parent_product_id` of product 100 is SQL NULL; the product still **exists**.
- `sku` has `UNIQUE`, so `findBySku`'s at-most-one contract is enforced by the DB.

### 5.1. Java model

The example uses Java 17+ for `record`:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record Product(
        long id,
        String sku,
        String category,
        BigDecimal price,
        Long parentProductId) {

    public Product {
        if (id <= 0) {
            throw new IllegalArgumentException("ID must be positive");
        }
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(category, "category");
        Objects.requireNonNull(price, "price");

        if (sku.isBlank() || category.isBlank()
                || price.signum() < 0) {
            throw new IllegalArgumentException(
                    "Invalid product details");
        }
    }
}
```

`parentProductId` is `Long`, not primitive `long`, to represent SQL NULL. In this example the model cannot be instantiated without ID, SKU, category, or price; those fields also have schema constraints.

### 5.2. Business exception for required objects

```java
public final class ProductNotFoundException
        extends RuntimeException {

    public ProductNotFoundException(long productId) {
        super("Product not found id=" + productId);
    }
}
```

This is a design choice, not a built-in JDBC exception. In an HTTP API, the service can turn a missing product into a 404 response when appropriate; in another workflow, it might be a referential validation error or an event to handle. **Repositories should not hardcode HTTP status codes into the data layer.**

## 6. Complete example: Repository with a consistent contract

The class below uses `javax.sql.DataSource` and standard JDBC APIs. Each read method opens a logical `Connection`, closes `PreparedStatement` and `ResultSet` via `try-with-resources`, and returns **mapped Java objects** rather than live JDBC resources.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class JdbcProductRepository {
    private static final String COLUMNS =
            "id, sku, category, price, parent_product_id";

    private final DataSource dataSource;

    public JdbcProductRepository(DataSource dataSource) {
        this.dataSource =
                Objects.requireNonNull(dataSource, "dataSource");
    }

    /** Contract: 0 or 1 object. */
    public Optional<Product> findById(long id) throws SQLException {
        requirePositiveId(id);

        String sql = "SELECT " + COLUMNS
                + " FROM catalog_products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                return readAtMostOne(rs);
            }
        }
    }

    /** Contract: one object or business error. */
    public Product getRequiredById(long id) throws SQLException {
        return findById(id).orElseThrow(
                () -> new ProductNotFoundException(id));
    }

    /** Contract: 0 or 1; sku column has DB UNIQUE constraint. */
    public Optional<Product> findBySku(String sku)
            throws SQLException {

        requireNonBlank(sku, "sku");

        String sql = "SELECT " + COLUMNS
                + " FROM catalog_products WHERE sku = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setString(1, sku);

            try (ResultSet rs = ps.executeQuery()) {
                return readAtMostOne(rs);
            }
        }
    }

    /** Contract: empty list or multiple objects; never null. */
    public List<Product> listByCategory(String category)
            throws SQLException {

        requireNonBlank(category, "category");

        String sql = "SELECT " + COLUMNS
                + " FROM catalog_products "
                + "WHERE category = ? ORDER BY id";

        List<Product> products = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setString(1, category);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    products.add(mapProduct(rs));
                }
            }
        }

        // Return snapshot list without exposing internal mutable list.
        return List.copyOf(products);
    }

    /** Contract: true if at least one matching row exists. */
    public boolean existsById(long id) throws SQLException {
        requirePositiveId(id);

        String sql =
                "SELECT 1 FROM catalog_products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    /** Contract: count of matching rows, including 0. */
    public long countByCategory(String category)
            throws SQLException {

        requireNonBlank(category, "category");

        String sql = "SELECT COUNT(*) "
                + "FROM catalog_products WHERE category = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setString(1, category);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                            "COUNT(*) did not return a row as expected");
                }

                return rs.getLong(1);
            }
        }
    }

    /**
     * Reads at most one object.
     *
     * If the result set has 2+ rows, data/SQL violates the contract;
     * do not silently pick the first row.
     */
    private static Optional<Product> readAtMostOne(ResultSet rs)
            throws SQLException {

        if (!rs.next()) {
            return Optional.empty();
        }

        Product first = mapProduct(rs);

        if (rs.next()) {
            throw new SQLException(
                    "Query violated at-most-one product contract");
        }

        return Optional.of(first);
    }

    private static Product mapProduct(ResultSet rs)
            throws SQLException {

        long id = rs.getLong("id");
        String sku = rs.getString("sku");
        String category = rs.getString("category");
        BigDecimal price = rs.getBigDecimal("price");

        long rawParentId = rs.getLong("parent_product_id");
        Long parentProductId =
                rs.wasNull() ? null : rawParentId;

        return new Product(
                id, sku, category, price, parentProductId);
    }

    private static void requirePositiveId(long id) {
        if (id <= 0) {
            throw new IllegalArgumentException("ID must be positive");
        }
    }

    private static void requireNonBlank(
            String value, String field) {

        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    field + " must not be blank");
        }
    }
}
```

`Product`, `ProductNotFoundException`, and `JdbcProductRepository` can be placed in separate Java files within the same package. The sample targets Java 17+; SQL statements use common constructs that should be verified and adjusted if your DBMS has specific rules.

### 6.1. Why does `readAtMostOne(...)` call `next()` twice?

Reading one object does not prove the query returned **at most one** row:

```java
if (rs.next()) {
    return Optional.of(mapProduct(rs));
}
return Optional.empty();
```

The snippet above **silently ignores** a second row if duplicates exist or the SQL does not guarantee uniqueness. In the sample repository, calling `rs.next()` a second time detects the 2+ row condition and throws `SQLException` indicating a data-contract violation.

For `findById`, the primary key prevents 2+ rows as long as the database enforces constraints properly. For `findBySku`, the `UNIQUE` constraint provides the same protection. The extra check is a defensive safeguard and **does not replace database unique constraints**.

On large tables or to prevent the driver from fetching extra rows, you can cap the query to read **at most two rows** while verifying "at most one," though syntax such as `LIMIT 2`, `FETCH FIRST 2 ROWS ONLY`, or other variants varies by DBMS. Even with a limit, still check whether a second row was received.

### 6.2. Why return `List.copyOf(products)`?

For `listByCategory`, the returned value is a list fully mapped before closing JDBC resources. `List.copyOf(...)` creates a list that **forbids adding or removing elements**, preventing callers from accidentally mutating the repository's snapshot.

However, an unmodifiable list **does not automatically make child objects immutable**. Here `Product` is a `record` whose field types in this example have appropriate immutable semantics. If `Product` holds mutable objects, callers can still mutate child state unless the model protects it too.

Not every repository has to return an immutable list; what matters is a **consistent contract** where API consumers know whether they may mutate the returned list.

### 6.3. Why shouldn't every method `catch(SQLException)` and return empty?

Example:

```java
// WRONG APPROACH:
public Optional<Product> findById(long id) {
    try {
        // ... query DB
    } catch (SQLException error) {
        return Optional.empty(); // Masks infrastructure failures!
    }
}
```

When the database loses connectivity, the caller receives `Optional.empty()` and may conclude the product does not exist, even though the real outcome is **inability to access data**. The repository here declares `throws SQLException` to stay transparent.

In larger applications, `SQLException` can be wrapped into a dedicated infrastructure exception such as `DataAccessException`, but it must **preserve the cause**, SQLSTATE, and error category for observability—never turning it into "not found" or an empty list.

## 7. Using the Repository in the service layer

Suppose you need to render a product detail page from a URL. Not finding the product is a valid query result:

```java
Optional<Product> found = repository.findById(100L);

if (found.isPresent()) {
    Product product = found.get();
    System.out.println("Details: " + product.sku());
} else {
    System.out.println("Product not found");
}
```

It can be written more concisely with `ifPresentOrElse(...)` when no return value is needed:

```java
repository.findById(999L).ifPresentOrElse(
        product -> System.out.println(product.sku()),
        () -> System.out.println("Not found")
);
```

In an order-creation workflow, the product may be required to exist:

```java
Product product = repository.getRequiredById(100L);

// Additional inventory, pricing, status checks...
System.out.println("Verified SKU " + product.sku());
```

If the ID does not exist, `getRequiredById` throws `ProductNotFoundException`. **Do not use this method on a search/listing flow where "no data" is normal.**

For categories:

```java
List<Product> books = repository.listByCategory("books");

if (books.isEmpty()) {
    System.out.println("Category has no products yet");
} else {
    for (Product product : books) {
        System.out.println(product.sku());
    }
}
```

An empty list describes a **valid SQL result**, not "the query timed out." If a timeout occurs, the method must preserve its separate error path.

## 8. "Not found," "unauthorized," and "exists but unavailable" are not the same

`Optional.empty()` fits when data **does not exist under the query criteria**, but it should not be overloaded to collapse every business state.

For example, an ordering service may encounter:

- Product does not exist.
- Product exists but is discontinued.
- Product exists but the user lacks permission to view it.
- Product exists but is out of stock.
- Cannot check because the database is temporarily unavailable.

A repository can return `Optional<Product>` from `findById`, leaving the service to decide whether it can be purchased. If the system needs to distinguish multiple states, use a strongly typed business outcome model such as a status enum or sealed interface instead of overloading `Optional.empty()` for everything.

From a security standpoint, some APIs intentionally **hide** resource existence from unauthorized users and return the same external response. That is a **service/API presentation policy**, not a license for the repository to treat SQL errors as absent data.

## 9. SQL NULL across different result types

### 9.1. `Optional<Product>` does not express "a row with a NULL column"

In the sample repository:

```java
return Optional.of(new Product(
        id, sku, category, price, parentProductId));
```

If `parentProductId == null`, `Optional.of(product)` still contains **one product**. Do not write:

```java
// Wrong semantics: missing parent does not mean missing product.
if (parentProductId == null) {
    return Optional.empty();
}
```

If an entire row violates domain model requirements, report a data error or represent the invalid state explicitly rather than silently treating it as "not found."

### 9.2. `LEFT JOIN` can have an outer row with no inner row

Example:

```sql
SELECT p.id AS product_id,
       p.sku,
       parent.id AS parent_id
FROM catalog_products p
LEFT JOIN catalog_products parent
    ON parent.id = p.parent_product_id
WHERE p.id = ?;
```

If the product exists without a parent, the query still returns **one row** with `parent_id = NULL`. That is not 0 rows. If a JOIN produces multiple child rows per product, the SQL row count can exceed the parent entity count; the mapper must then **group/deduplicate** as needed instead of applying `readAtMostOne` directly to the raw result set.

### 9.3. Empty strings, empty lists, and zero values

These are valid values depending on the schema:

- String `""` differs from Java `null` in many DBMSs.
- `List.of()` means zero entities, not one entity with an empty attribute list.
- `0` is a valid integer; do not treat ID or count 0 as "SQL NULL" without checking `wasNull()` properly.
- `BigDecimal.ZERO` is a zero monetary amount, distinct from no row.

Good return contracts save callers from guessing what special values mean.

## 10. Choosing the right behavior when a query returns more rows than expected

Suppose a team wants "a single configuration record per tenant," yet the database lacks `UNIQUE(tenant_id)`. Three design choices exist with different meanings:

| Approach | When 2 records share a tenant | Assessment |
|---|---|---|
| `SELECT ... LIMIT 1` and return first | Hides duplicate data | Unsuitable if business logic demands uniqueness |
| Read up to 2 records; throw if second exists | Detects data violation | Suitable for protecting the read contract |
| Add `UNIQUE(tenant_id)` and still check row count | Rejects duplicates on write | Best when uniqueness is a data invariant |

If the requirement is "fetch the latest record," you can write:

```sql
SELECT id, sku, category, price, parent_product_id
FROM catalog_products
WHERE category = ?
ORDER BY id DESC
FETCH FIRST 1 ROW ONLY;
```

This standard SQL form is supported by several DBMSs; equivalents such as `LIMIT 1` vary by product. **What matters is defining the sort criterion explicitly** and naming the method to convey "latest" rather than "unique."

Without `ORDER BY`, "the first row" of a multi-row set has **no guaranteed business ordering**. Query plans, indexes, or DBMS versions can change which row comes back first.

## 11. Multi-object lists need ordering and bounds

`List<Product>` works well for 0 to N rows, but two issues arise in real systems.

### 11.1. Ordering must come from SQL

`ResultSet` yields rows in whatever order the query permits. If a repository promises "sorted by ascending ID," the SQL must include:

```sql
SELECT id, sku, category, price, parent_product_id
FROM catalog_products
WHERE category = ?
ORDER BY id ASC;
```

Do not rely on physical table order or index order. Without `ORDER BY`, the DBMS **does not guarantee result ordering**, even if small test datasets consistently look ordered.

### 11.2. Do not materialize unbounded lists

A `List<Product>` of 20 rows is convenient. A query returning 2 million products can exhaust JVM memory, hold connections too long, and saturate bandwidth. For listing APIs, define page limits, filters, and sorting.

`Statement.setMaxRows(int)` is not synonymous with an efficient pagination strategy; depending on the driver, the DBMS may still process a large volume of data. Mechanisms like `LIMIT/OFFSET`, `FETCH FIRST`, or keyset pagination must be designed for the target DBMS and matching indexes.

## 12. Page contract: empty results differ from "no more pages"

When a large list needs pagination, a method can return:

```java
import java.util.List;

public record Page<T>(
        List<T> items,
        boolean hasNext) {

    public Page {
        items = List.copyOf(items);
    }
}
```

Meaning:

- `items.isEmpty()`: this page has no rows.
- `hasNext == true`: based on the query at that moment, more rows remain after this page.
- `hasNext == false`: no next page was observed under the current query.

Do not equate "last page has 0 rows" with "repository failed." Under concurrent mutations, pagination does not automatically provide an immutable snapshot across requests.

### 12.1. Keyset pagination example on PostgreSQL

The following uses PostgreSQL/MySQL-style `LIMIT ?`, which is not portable SQL across all DBMSs. With ascending IDs, fetch **`pageSize + 1` rows** to determine whether a next page exists.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public Page<Product> listPageByCategory(
        String category, long afterId, int pageSize)
        throws SQLException {

    requireNonBlank(category, "category");

    if (afterId < 0 || pageSize <= 0 || pageSize > 100) {
        throw new IllegalArgumentException(
                "Invalid cursor or pageSize");
    }

    String sql = "SELECT " + COLUMNS
            + " FROM catalog_products "
            + "WHERE category = ? AND id > ? "
            + "ORDER BY id ASC LIMIT ?";

    List<Product> rows = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setString(1, category);
        ps.setLong(2, afterId);
        ps.setInt(3, pageSize + 1);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                rows.add(mapProduct(rs));
            }
        }
    }

    boolean hasNext = rows.size() > pageSize;

    List<Product> visible = hasNext
            ? rows.subList(0, pageSize)
            : rows;

    return new Page<>(visible, hasNext);
}
```

**This snippet is an additional method** placed inside `JdbcProductRepository` from Section 6, reusing the declared `COLUMNS`, `dataSource`, `mapProduct`, and `requireNonBlank`; import `Page` if the classes live in different packages.

The caller takes the `id` key of the **last item in `page.items()`** as `afterId` for the next page, only when `hasNext` is `true`:

```java
Page<Product> page = repository.listPageByCategory(
        "books", 0L, 20);

for (Product product : page.items()) {
    System.out.println(product.sku());
}

if (page.hasNext() && !page.items().isEmpty()) {
    long nextAfterId =
            page.items().get(page.items().size() - 1).id();

    // Use nextAfterId for the next call.
}
```

This paginates by `id` and does not fit UIs sorting by price or date without a corresponding cursor and tie-breaker. Keyset pagination must also account for concurrent inserts/deletes and the desired cross-page consistency level.

### 12.2. Do not return `ResultSet` to "save memory" accidentally

Example to avoid:

```java
public ResultSet findAllUnsafe() throws SQLException {
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(
                 "SELECT id, sku FROM catalog_products")) {

        return ps.executeQuery();
        // Here ps and connection are closed before the caller reads.
    }
}
```

`ResultSet` depends on its statement and connection. Once closed, the caller cannot rely on `rs.next()` working. The straightforward fix is mapping data **before** closing resources and returning `List<T>`, or defining an explicit streaming API that requires the caller to close the scope.

For large datasets, prefer **pagination** or a row-processing callback inside an open JDBC scope rather than returning a raw `ResultSet` outside the DAO.

## 13. Write commands also need a contract when no row matches

Although this lesson focuses on query results, write CRUD methods must also distinguish "no rows affected" from database errors.

Example deleting a product by ID:

```java
public boolean deleteById(long id) throws SQLException {
    requirePositiveId(id);

    String sql = "DELETE FROM catalog_products WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setLong(1, id);

        int count = ps.executeUpdate();

        if (count == 0) {
            return false;
        }
        if (count == 1) {
            return true;
        }
        throw new SQLException(
                "DELETE by primary key affected more than one row");
    }
}
```

This is an **additional method** on `JdbcProductRepository`. It runs as a single DML statement/connection using `DataSource`-provided auto-commit, like the read methods shown above.

Here the `boolean` contract means:

- `true`: one product was deleted.
- `false`: no product matched the ID.
- `SQLException`: a data access error or row-count invariant violation occurred.

Some applications choose **idempotent deletion** returning `void`, treating absence as the target state already achieved. Pick a policy and name the method accordingly instead of varying it ad hoc.

If `DELETE` involves foreign key constraints or triggers, outcomes and errors also depend on schema. `executeUpdate() == 0` does not prove the object never existed; a concurrent operation may have deleted it earlier.

### 13.1. Return row count or return object after a write?

Multiple valid contracts exist:

| Operation | Return Type | Interpretation |
|---|---|---|
| `updatePrice(id, price)` | `boolean` | Whether exactly one row was updated |
| `updatePrice(id, price)` | `int` | How many rows were affected |
| `insert(product)` | `Product` | Saved object after obtaining needed generated values |
| `insert(product)` | `long` | Generated ID, if schema/driver supports it and API promises it |
| `save(product)` | Rich result | Separates created/updated/conflict if business logic needs it |

**Never assume `executeUpdate()` returns an ID**: per the JDBC contract, it returns the affected row count; generated keys require `getGeneratedKeys()` or a DB-specific mechanism. Generated key and batch update-count behavior can vary by driver, so integration testing is necessary.

## 14. Separating data access errors from absent results

A well-designed repository needs a **separate error channel** for situations where a query cannot execute.

| Situation | Is it "no data"? | Handling |
|---|---|---|
| Valid `SELECT` returns 0 rows | Yes | `Optional.empty()` / `List.of()` / `false` per contract |
| `SELECT` returns a row with a `NULL` column | No | Map nullable field properly |
| `COUNT(*)` returns 0 | Not 0 rows; it is a count of 0 | Return `0L` |
| Duplicate key on INSERT | No | Constraint error; handle in business logic or report SQL error |
| Database connection lost | No | Preserve exception and recover per policy |
| SQL syntax error / missing table | No | Report error; do not mask as empty |
| Deadlock / serialization failure | No | Handle transaction and bounded retry |
| Timeout error | No | Distinguish timeout, transaction state, and commit outcome |
| Insufficient read permissions | No | Authorization/exception; do not arbitrarily return empty |
| Query promising 0/1 returns 2+ | No | Invariant error or schema/SQL misconfiguration |

### 14.1. SQL exceptions and domain exceptions

One design can declare:

```java
Optional<Product> findById(long id) throws SQLException;

Product getRequiredById(long id)
        throws SQLException, ProductNotFoundException;
```

In this example `ProductNotFoundException` is an **unchecked exception**, so listing it in `throws` is optional and usually unnecessary. Showing both here only highlights two distinct error paths:

- `SQLException`: data could not be retrieved due to SQL/driver/database issues or a technical contract violation.
- `ProductNotFoundException`: SQL succeeded, but the business-required entity does not exist.

If the application wraps JDBC errors in an unchecked `DataAccessException`, preserve `cause` and diagnostic details. Never turn a network failure into `ProductNotFoundException`.

### 14.2. Do not retry automatically on every exception

A connection drop during commit can leave the write outcome **unknown**: the database may have committed even though the client received no response. Do not blindly retry order-creation or accounting commands just because a method threw `SQLException`.

Use idempotency keys, clear transaction boundaries, and reconciliation workflows where needed. This is why "returning `Optional.empty()` on error" is especially dangerous: it erases the very signal that an infrastructure failure needs handling.

## 15. Return contracts must match transaction boundaries

In the `JdbcProductRepository` example, each method opens its own connection. For independent queries, that is simple and common with a pool.

However, if a service needs to **read a product and then decrement stock in the same transaction**, calling two repository methods that each open their own connection will not place them in a shared transaction.

```text
Approach that does NOT guarantee the same transaction:

service
  ├── repo.findById(100)     -> Connection A, query
  └── repo.decrement(100)    -> Connection B, update

Two connections do not share a transaction merely by coming
from the same DataSource.
```

Two common designs exist:

1. **Pass a service/unit-of-work-owned `Connection`** to internal DAO methods; the DAO does not close the caller's connection.
2. Use a **transaction manager / Unit of Work** so all operations enlist in the proper transaction, typically via a framework-managed DataSource.

Direct JDBC transaction boundary example:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        String sql = "UPDATE catalog_products SET price = ? WHERE id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, new java.math.BigDecimal("99000.00"));
            ps.setLong(2, 100L);

            if (ps.executeUpdate() != 1) {
                throw new ProductNotFoundException(100L);
            }
        }

        // Run additional SQL on the SAME connection if needed.
        connection.commit();

    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This snippet sits inside a method holding `DataSource dataSource`; `ProductNotFoundException` is the class from earlier. Business/transaction logic belongs in a service or transaction boundary class, rather than letting child DAOs commit partway through.

**Consistency boundary:** two independent `findById` and `listByCategory` calls can observe data at two different points in time. If an API must return a total count together with a list page **in the same snapshot**, design an appropriate transaction/isolation level or accept that the total count may shift as concurrent transactions write.

## 16. Testing 0/1/many contracts on a real DBMS

Unit testing mapping logic verifies `mapProduct` and `Optional` branches. However, SQL, `UNIQUE` constraints, `DECIMAL` types, `NULL` handling, and transactions must be verified against a **real JDBC driver/DBMS**.

A minimal test suite should cover:

| Test Case | Fixture | Expectation |
|---|---|---|
| Missing ID | No row with ID 999 | `findById(999).isEmpty() == true` |
| Exactly one ID | Row with ID 100 | `Optional` containing Product ID 100 |
| Required but missing | No row with ID 999 | `getRequiredById(999)` throws `ProductNotFoundException` |
| Empty category | No rows with category `unknown` | `listByCategory("unknown").isEmpty() == true` |
| Multi-row category | Two rows with category `books` | List has 2 items in `ORDER BY id` order |
| Nullable column | ID 100 with NULL parent | Product exists, `parentProductId() == null` |
| Non-null column | ID 101 with parent 100 | Product has `parentProductId() == 100L` |
| Lookup by unique SKU | `sku='JDBC-BOOK'` | Exactly one Product |
| Count | Category with no rows | `countByCategory(...) == 0L` |
| Exists | Non-existent ID 999 | `existsById(999) == false` |
| SQL/driver failure | Bad connection or missing schema in lab | Throws error, **does not** return empty |
| Delete missing ID | No matching ID | `deleteById` returns `false` |
| `UNIQUE` constraint | Attempt duplicate SKU INSERT | DB rejects; does not turn into `Optional.empty()` |

JUnit Jupiter example (test methods inside a class configured with `repository` and `catalog_products` fixture):

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void distinguishesMissingSingleFromEmptyCollection()
        throws Exception {

    assertTrue(repository.findById(999L).isEmpty());

    List<Product> missingCategory =
            repository.listByCategory("unknown");
    assertNotNull(missingCategory);
    assertTrue(missingCategory.isEmpty());

    assertThrows(ProductNotFoundException.class,
            () -> repository.getRequiredById(999L));
}

@Test
void readsOneAndManyResults() throws Exception {
    Product one = repository.findById(100L).orElseThrow();

    assertEquals("JDBC-BOOK", one.sku());
    assertNull(one.parentProductId());

    List<Product> books =
            repository.listByCategory("books");

    assertEquals(2, books.size());
    assertEquals(100L, books.get(0).id());
    assertEquals(101L, books.get(1).id());
    assertEquals(Long.valueOf(100L),
            books.get(1).parentProductId());
}
```

These tests only hold if the fixture creates the schema and data from Section 5 using a `DataSource` pointing to a **test database**. In CI you can use Testcontainers or an isolated lab DB; never run destructive DDL/tests on production.

### 16.1. Testing the 2+ row branch for "at most one" queries

Because `catalog_products` has `PRIMARY KEY` and `UNIQUE(sku)`, you cannot intentionally insert two rows with the same ID or SKU and expect the DB to accept them. To test `readAtMostOne`:

- Mock `ResultSet` so both the first and second `next()` calls return `true`, and assert `SQLException` is thrown. This is a **unit test of cardinality-checking logic**, not a DB integration test.
- Or create a test query on a **non-unique column** with multiple rows and apply the equivalent helper (if design allows) to verify violation detection.

**Never drop a unique constraint in production just to seed duplicate test data.** Detecting 2+ rows is a defensive check; the primary rule remains enforcing proper data constraints in the database.

### 16.2. Do not check return values while forgetting resources

Tests should also confirm:

- `Connection` is returned to the pool after mapping finishes.
- `PreparedStatement`/`ResultSet` are closed in both 0-row and non-empty branches.
- Exceptions inside the mapper do not leak connections.
- The API never leaks a `ResultSet` past a closed scope.
- Queries using `ORDER BY` produce deterministic ordering.
- Parameterized SQL with special characters does not alter statement structure.

When using a connection pool, an integration test against a real pool catches lifecycle bugs that simple mocks miss.

## 17. Common design mistakes

| Flawed or Ambiguous Design | Consequence | Improvement |
|---|---|---|
| `Product findById(...)` returns `null` when missing | Callers easily hit `NullPointerException` | `Optional<Product>` for 0/1, or domain exception for required |
| `List<Product> list(...)` returns `null` on no rows | Every caller must null-check | Always return an empty list |
| Catching all `SQLException` and returning empty | Hides downtime, schema/SQL errors | Keep data access errors on a separate channel |
| `Optional.of(null)` | Immediate `NullPointerException` | Only call `Optional.of(product)` with a valid object |
| Checking `rs.getLong(...) == 0` for SQL NULL | Confuses real 0 with NULL | Call `wasNull()` immediately after getter |
| Calling `rs.next()` only once on a unique query | Silently drops duplicate rows | `UNIQUE` constraint + check for second row |
| Using `LIMIT 1` to "fix" duplicate data | Masks invariant bugs | Enforce uniqueness or pick proper name/tie-breaker |
| Returning raw `ResultSet` from a DAO that closed its connection | Caller cannot read it | Map inside scope and return model/list |
| Unbounded large lists | High memory usage, holds connections too long | Paginate or use resource-managed streaming |
| Missing `ORDER BY` when UI expects order | Result order shifts arbitrarily | Sort explicitly in SQL |
| Using `getRequiredById` for optional lookup screens | Treats "not found" as an error | Use `findById` and handle empty normally |
| Treating count 0 as "ResultSet has no rows" | Wrong for `COUNT(*)` without `GROUP BY` | Understand SQL aggregate cardinality |
| DAO opens new connection inside multi-step transaction | Operations fall outside same transaction | Pass context/connection or use transaction manager |
| Using `CONCUR_UPDATABLE` just to return objects | Complex and driver-dependent | Read with `CONCUR_READ_ONLY` and use explicit SQL UPDATE |
| Treating "unauthorized" as "non-existent" in every layer | Hides or leaks wrong info | Separate repository semantics from service auth policy |

## 18. Checklist before publishing a DAO/Repository contract

1. Does the method return **at most one**, **required one**, **many**, **count**, **existence**, or a **page**?
2. Is the **0-row** case handled via `Optional.empty()`, `List.of()`, `false`, `0L`, or a domain exception?
3. For **at-most-one** queries, does the DB enforce uniqueness via primary key/unique constraint or sufficiently strong query conditions?
4. If SQL returns **more rows than expected**, does the code raise an error instead of silently ignoring extra rows?
5. Are `NULL` columns, empty strings, zero values, and **no rows** clearly distinguished?
6. Does `SQLException` keep its own error channel rather than being turned into absent data?
7. Is SQL parameterized via `PreparedStatement`, with `ORDER BY` whenever the API promises ordering?
8. Do large result sets have page limits or resource-managed streaming?
9. Are `ResultSet`, `PreparedStatement`, and `Connection` closed in the right scope before returning Java objects?
10. Do multi-step operations share a transaction/connection with a clear owner for `commit`/`rollback`?
11. When deleting/updating 0 rows, does the contract clearly separate "no matching data" from execution failures?
12. Have **0, 1, and 2+ row** cases, nullable columns, SQL errors, transactions, and resource cleanup been tested against a real driver when needed?

## Key takeaways

- **`Optional<T>`** represents an object that **may be absent** (0 or 1), never a way to mask SQL errors.
- **`T` or a domain exception** fits when business logic **requires** an object to exist.
- **`List<T>`** represents 0 to many objects; **when no rows match, return an empty list, never null**.
- A row with a **SQL NULL column is still a row**; `ResultSet.next()` tells whether a row exists, and `wasNull()` reads nullable numeric columns safely.
- **Uniqueness belongs in DB constraints**; the repository should check and fail if an "at-most-one" contract is violated.
- **JDBC errors, timeouts, dropped connections, and SQL constraint violations** form a distinct error path, not a not-found state.
- **Never return a `ResultSet` past its lifecycle**; map rows into models/lists before closing statements and connections.
- For large lists, **stable-ordered pagination** beats unbounded materialization; for multi-step transactions, share **the same connection/transaction**.

Designing clear return contracts makes a JDBC repository **easy to call, easy to test, and hard to misuse**: API consumers know when they receive an object, when they get an empty collection, and when they must handle a genuine failure. That forms the foundation for building clear CRUD business logic over drivers, `DataSource`, and relational databases.
