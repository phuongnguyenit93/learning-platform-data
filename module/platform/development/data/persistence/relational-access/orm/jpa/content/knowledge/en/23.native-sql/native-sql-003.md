# Reading Results as Scalar Values and Object[] Arrays

In JPA, JPQL queries typically return entities, a single property, a DTO projection, or a result type explicitly declared via `TypedQuery<T>`. However, when using **native SQL** through `EntityManager.createNativeQuery(...)`, the application works more directly with columns returned by the database/JDBC driver. When no explicit result mapping is declared, a common convention applies:

- **Selecting one column:** each row is a **scalar value** such as `String`, `Number`, `BigDecimal`, `Date`, `Timestamp`, or a corresponding Java type converted by the provider.
- **Selecting multiple columns:** each row is usually an **`Object[]`**, with elements ordered according to the columns in the `SELECT` list.
- **Selecting an entity and declaring a result mapping:** the provider can return an entity or another DTO/mapped type, rather than `Object[]`.

Example:

```java
Query namesQuery = em.createNativeQuery(
    "SELECT title FROM books ORDER BY id"
);

List<?> names = namesQuery.getResultList();

Query rowsQuery = em.createNativeQuery(
    "SELECT id, title, price FROM books ORDER BY id"
);

List<?> rows = rowsQuery.getResultList();
```

With `namesQuery`, each element is normally a `title` value. With `rowsQuery`, each element is normally an `Object[]` consisting of three columns: `id`, `title`, and `price`. However, **the exact Java type of each column and certain details of result shape cannot be inferred absolutely from SQL syntax alone**. They depend on result mapping, JPA provider, JDBC driver, database system, and SQL types.

The lesson **“Reading Results as Scalar Values and Object[] Arrays”**, part of the **Native SQL** chapter in the **Data Persistence Relational Access ORM JPA** module, focuses on reading data accurately, safely, and maintainably. We will compare scalars with `Object[]`, handle numeric/date/nullable types, convert to DTOs, limit direct casts, use `@SqlResultSetMapping` when explicit mapping is needed, and test against a real database.

Examples use the `jakarta.persistence` package. For legacy JPA projects, the corresponding package is `javax.persistence`.

## 1. How Does Native SQL Differ from JPQL?

JPQL operates on the **entity model**:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b WHERE b.published = true",
    Book.class
).getResultList();
```

`Book` here is the entity name, while `published` is the mapped Java property.

Native SQL operates on the **database schema**:

```java
Query query = em.createNativeQuery(
    "SELECT id, title, price FROM books WHERE published = true"
);

List<?> rows = query.getResultList();
```

The names `books`, `id`, `title`, `price`, and `published` are actual SQL table/column names. Native queries are interpreted by the database according to its dialect.

| Criterion | JPQL | Native SQL |
| --- | --- | --- |
| Names in query | Entities and mapped properties | Tables, columns, views, SQL expressions |
| Dialect dependency | Compiled by JPA provider | Specific database's SQL |
| Entity results | Usually natural with `SELECT b` | Requires selecting appropriate columns and mapping |
| Single-field results | Java field type from mapping | Type returned by provider/JDBC |
| Multi-field results | `Object[]`, Tuple, DTO projection by query | Usually `Object[]` without explicit mapping |
| Type safety | `TypedQuery<T>` is usually more convenient | Untyped `Query` in common native APIs |
| Advanced SQL | Limited by JPQL/Criteria | Can use database-specific capabilities |
| Type conversion risk | Tied to entity mapping | Must watch JDBC/driver/dialect types |

Native SQL is useful for queries leveraging window functions, CTEs, views, JSON operators, vendor functions, or SQL expressions inconvenient in JPQL. In return, the application takes more responsibility for **result formatting and data conversion**.

## 2. Illustrative Schema and Data

Suppose a table stores books:

```sql
CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    price DECIMAL(14, 2) NOT NULL,
    category VARCHAR(60) NOT NULL,
    published BOOLEAN NOT NULL,
    published_at TIMESTAMP NULL
);
```

Data:

| id | title | price | category | published | published_at |
| ---: | --- | ---: | --- | --- | --- |
| 101 | Java cơ bản | 150000.00 | JAVA | true | 2025-03-01 09:00:00 |
| 102 | JPA thực hành | 275000.50 | JAVA | true | 2025-04-10 14:30:00 |
| 103 | SQL nâng cao | 320000.00 | DATABASE | false | null |

`BOOLEAN` and `TIMESTAMP` syntax as well as ID generation vary by database. In these examples, only the presence of the corresponding columns and types matters.

An entity may exist for JPA to manage the table:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private boolean published;

    private LocalDateTime publishedAt;

    protected Book() {}

    public Long getId() { return id; }

    public String getTitle() { return title; }

    public BigDecimal getPrice() { return price; }
}
```

Note that the entity may need `@Column(name = "published_at")` if the naming strategy does not automatically translate `publishedAt` to `published_at`; the example merely illustrates the relationship between table and entity.

**When a native query returns scalars or Object[], each result does not become a managed Book entity.** Only queries with suitable entity mappings provide entity objects participating in the JPA lifecycle.

## 3. Creating Native Queries with `EntityManager`

Common call:

```java
Query query = em.createNativeQuery(
    "SELECT title FROM books WHERE published = true"
);
```

`createNativeQuery(String sql)` typically returns `Query` rather than `TypedQuery<String>` as in JPQL typed queries. Therefore, when reading results, consider using `List<?>` to avoid assuming the wrong type when no specific mapping is declared.

```java
List<?> results = query.getResultList();
```

The `Query` object supports:

- `setParameter(...)` to bind parameters according to provider/native query capabilities.
- `setFirstResult(...)` and `setMaxResults(...)` for pagination.
- `getResultList()` to retrieve multiple results.
- `getSingleResult()` to retrieve one result with corresponding exception semantics.
- `executeUpdate()` for data-modifying SQL statements when appropriate and inside a required transaction.

**Calling `createNativeQuery(...)` does not mean the query has executed.** Execution happens when invoking appropriate terminal methods like `getResultList()`, `getSingleResult()`, or `executeUpdate()`.

## 4. SELECT One Column: Scalar Results

Query selecting only book titles:

```java
Query query = em.createNativeQuery(
    "SELECT title FROM books ORDER BY id"
);

List<?> results = query.getResultList();

for (Object value : results) {
    String title = (String) value;
    System.out.println(title);
}
```

Typical output:

```text
Java cơ bản
JPA thực hành
SQL nâng cao
```

When a query has no special mapping, **each element in the list is usually a single value**, not a one-element `Object[]`.

Therefore, the following code can be wrong:

```java
// Wrong when the provider returns each row as String:
for (Object row : results) {
    Object[] columns = (Object[]) row;
}
```

On a provider returning `String` for a single-column SELECT, that cast throws `ClassCastException`.

### Do Not Equate SQL Types with Java Types Absolutely

For `VARCHAR`, many providers/drivers return `String`. However, for numeric, date/time, JSON, UUID, enum, or special columns, the Java type can depend on the driver and mapping.

If the query has an attached `@SqlResultSetMapping` or custom scalar mapping configuration, the result shape may differ from the default reading pattern. Check **the query's own result mapping contract** before casting.

### Single-Column Query Using `List<?>`

A cautious approach:

```java
List<?> values = em.createNativeQuery(
    "SELECT title FROM books ORDER BY id"
).getResultList();

for (Object value : values) {
    if (!(value instanceof String title)) {
        throw new IllegalStateException(
            "Unexpected title column type: " +
            (value == null ? "null" : value.getClass().getName())
        );
    }

    System.out.println(title);
}
```

This code uses Java pattern matching for `instanceof`, suitable for Java 17. On older Java versions, replace it with an `instanceof` check and manual cast.

Explicit type checking is helpful when the query lives in a repository with strict data contracts; it produces a clear error instead of letting `ClassCastException` surface deep inside business logic.

## 5. SELECT Multiple Columns: Each Row Is Usually `Object[]`

Query:

```java
Query query = em.createNativeQuery(
    "SELECT id, title, price FROM books ORDER BY id"
);

List<?> results = query.getResultList();
```

A row typically looks like:

```text
Object[] row
├── row[0] -> id
├── row[1] -> title
└── row[2] -> price
```

Reading code:

```java
for (Object result : results) {
    Object[] row = (Object[]) result;

    Object idValue = row[0];
    Object titleValue = row[1];
    Object priceValue = row[2];

    System.out.println(
        idValue + " | " + titleValue + " | " + priceValue
    );
}
```

Element order matches the **expression order in SELECT**:

```sql
SELECT id, title, price FROM books;
```

differs from:

```sql
SELECT title, price, id FROM books;
```

With the second query:

```text
row[0] = title
row[1] = price
row[2] = id
```

**`Object[]` is a positional structure, not a `Map<String, Object>` keyed by column name.** SQL aliases can help document the query or configure mappings, but by themselves they do not turn an array into key-based access.

### Result Shape Illustration Table

| SELECT | Common Shape Without Explicit Mapping |
| --- | --- |
| `SELECT title` | One scalar per row |
| `SELECT id` | One numeric scalar per row |
| `SELECT COUNT(*)` | One numeric scalar |
| `SELECT id, title` | `Object[]` of length 2 |
| `SELECT id, title, price` | `Object[]` of length 3 |
| `SELECT id, COUNT(*) ... GROUP BY id` | `Object[]` of length 2 |
| `SELECT b.*` with multiple columns | Usually `Object[]` if no result class/mapping declared |
| `SELECT b.*` with `Book.class` result class | `Book` entity if mapping and columns match |
| Query with `@SqlResultSetMapping` | Follows declared mapping; may not be default scalar/Object[] |

When receiving an array, understand clearly that it represents **one row** of the query, not the entire result set.

## 6. Two Easily Confused Container Levels: List and Object[]

Multi-column native query results usually have this structure:

```text
List<?> results
   │
   ├── Object[] row 1
   │      ├── [0] id
   │      ├── [1] title
   │      └── [2] price
   │
   ├── Object[] row 2
   │      ├── [0] id
   │      ├── [1] title
   │      └── [2] price
   │
   └── Object[] row 3
          ├── [0] id
          ├── [1] title
          └── [2] price
```

A common way to read it:

```java
List<?> rows = em.createNativeQuery(
    "SELECT id, title, price FROM books"
).getResultList();

for (Object element : rows) {
    Object[] columns = (Object[]) element;

    System.out.println(columns.length); // Usually 3.
}
```

Do not write:

```java
Object[] allRows = (Object[]) query.getResultList();
```

because `getResultList()` returns a `List`, not an array containing all rows.

Also avoid writing:

```java
List<Object[]> rows =
    (List<Object[]>) query.getResultList();
```

and treating it as a runtime validation of element types. Due to type erasure, casting a List does not inspect individual elements. If the query actually returns scalars, failure occurs when fetching an element and casting it to `Object[]`.

A safer approach in multi-provider code is keeping `List<?>` and checking each row's shape before converting.

## 7. Checking Array Length and Type Before Reading

When a repository relies on exactly three columns, write an explicit contract:

```java
List<?> rawRows = em.createNativeQuery(
    "SELECT id, title, price FROM books ORDER BY id"
).getResultList();

for (Object rawRow : rawRows) {
    if (!(rawRow instanceof Object[] columns)) {
        throw new IllegalStateException(
            "Expected Object[] result for three-column query"
        );
    }

    if (columns.length != 3) {
        throw new IllegalStateException(
            "Expected 3 columns, got " + columns.length
        );
    }

    // Read and convert each column here.
}
```

When a query changes from:

```sql
SELECT id, title, price FROM books
```

to:

```sql
SELECT id, title, category, price FROM books
```

the array check detects that the shape contract changed. Without checking, old code might grab `columns[2]` (now the category String) and attempt to cast it to BigDecimal, or worse, silently assign data to the wrong field of the same type.

### Why Direct Casting Is Not Enough

```java
Long id = (Long) columns[0];
BigDecimal price = (BigDecimal) columns[2];
```

Both casts can fail if the provider returns `BigInteger`, `Integer`, or another `Number` type for ID, or returns a number with an unexpected type for the price column. Distinguish **correct column position** from **the Java type actually returned by the provider**.

## 8. Numeric Types: Do Not Assume Native BIGINT Becomes Java Long

Suppose:

```sql
SELECT id FROM books;
```

An SQL `BIGINT` column may be represented by `Long` in JDBC/providers on many systems, yet native scalar mapping can also return `BigInteger`, `BigDecimal`, or another `Number` type depending on provider/dialect/driver and SQL expressions.

This is a common anti-pattern:

```java
Long id = (Long) query.getSingleResult();
```

If the runtime value is `BigInteger`, the cast throws `ClassCastException` even if the numeric value fits within Long range.

A more flexible way:

```java
Object raw = query.getSingleResult();

if (!(raw instanceof Number number)) {
    throw new IllegalStateException("Expected numeric ID");
}

long id = number.longValue();
```

This handles various `Number` types, though `longValue()` can **lose fractional parts or overflow** in certain situations. For ID keys requiring absolute precision, control the conversion.

### Range-Checked Conversion to long

```java
static long toLongExact(Object raw, String column) {
    if (!(raw instanceof Number number)) {
        throw new IllegalArgumentException(
            column + " must be numeric"
        );
    }

    if (number instanceof BigDecimal decimal) {
        return decimal.longValueExact();
    }

    if (number instanceof BigInteger integer) {
        return integer.longValueExact();
    }

    if (number instanceof Byte ||
        number instanceof Short ||
        number instanceof Integer ||
        number instanceof Long) {
        return number.longValue();
    }

    // For Float/Double, do not assume automatic exactness;
    // require a clearer contract if the query truly returns these types.
    throw new IllegalArgumentException(
        "Unsupported numeric type for exact ID: " +
        number.getClass().getName()
    );
}
```

If the schema ID is BIGINT and the driver returns Float/Double, that warrants investigation rather than silent truncation.

### Count and Sum Are Also Numbers

```java
Object rawCount = em.createNativeQuery(
    "SELECT COUNT(*) FROM books"
).getSingleResult();

long count = toLongExact(rawCount, "count");
```

`COUNT(*)` results are commonly integer numbers. The specific Java type may differ; hence converting from `Number` or using explicit result mapping is more resilient than hard-casting to `Long`.

## 9. `BigDecimal`, `DECIMAL`, and Monetary Amounts

For prices, use exact types like `BigDecimal` in Java and `DECIMAL`/`NUMERIC` in the database.

Example:

```sql
SELECT price FROM books WHERE id = ?;
```

A driver/provider commonly returns `BigDecimal` for a `DECIMAL` column. Still, to make the code's contract explicit:

```java
Object rawPrice = em.createNativeQuery(
    "SELECT price FROM books WHERE id = ?"
).setParameter(1, 101L)
 .getSingleResult();

BigDecimal price;

if (rawPrice instanceof BigDecimal decimal) {
    price = decimal;
} else if (rawPrice instanceof BigInteger integer) {
    price = new BigDecimal(integer);
} else if (rawPrice instanceof Number number) {
    price = new BigDecimal(number.toString());
} else {
    throw new IllegalStateException("Unexpected price type");
}
```

Be cautious: if `Number` is actually `Double` or `Float`, precision may already have been lost at the JDBC/query layer before converting to BigDecimal; `new BigDecimal(number.toString())` cannot recover lost precision.

Therefore, for monetary data:

- Declare `DECIMAL`/`NUMERIC` with sufficient precision and scale in the DB.
- Avoid casting money columns to `FLOAT`/`DOUBLE` in SQL.
- Consider `@ColumnResult(type = BigDecimal.class)` or an appropriate provider mapping.
- Write integration tests verifying fractional decimals and large boundaries.
- Never use `Double` to compute business monetary values.

### Reusable Conversion Helper

```java
static BigDecimal toDecimal(Object raw, String column) {
    if (raw instanceof BigDecimal decimal) {
        return decimal;
    }

    if (raw instanceof BigInteger integer) {
        return new BigDecimal(integer);
    }

    if (raw instanceof Byte ||
        raw instanceof Short ||
        raw instanceof Integer ||
        raw instanceof Long) {
        return BigDecimal.valueOf(((Number) raw).longValue());
    }

    throw new IllegalArgumentException(
        column + " requires an exact decimal-compatible value"
    );
}
```

This helper intentionally rejects `Float`/`Double` to avoid hiding precision bugs in monetary scenarios. For scientific statistics where approximate numbers are acceptable, a separate helper using `doubleValue()` can match that data contract.

## 10. Single COUNT or SUM Result via `getSingleResult()`

Counting example:

```java
Query query = em.createNativeQuery(
    "SELECT COUNT(*) FROM books WHERE published = ?"
);

query.setParameter(1, true);

Number total = (Number) query.getSingleResult();
long count = total.longValue();
```

This is a concise, typically sensible pattern for common COUNTs when knowing the provider returns `Number`. To guard against overflow, use the exact helper above.

### SUM Can Return Null

```sql
SELECT SUM(price) FROM books WHERE category = 'DOES_NOT_EXIST';
```

With no matching rows, `SUM` normally returns `NULL` (unlike `COUNT`, which returns 0). Therefore:

```java
Object raw = em.createNativeQuery(
    "SELECT SUM(price) FROM books WHERE category = ?"
).setParameter(1, "DOES_NOT_EXIST")
 .getSingleResult();

BigDecimal total = raw == null
    ? BigDecimal.ZERO
    : toDecimal(raw, "totalPrice");
```

**Do not write `((Number) result).longValue()` for every aggregate** because some aggregates return null, some need fractional parts, and some return different result types.

### `COALESCE` at the SQL Level

You can use:

```sql
SELECT COALESCE(SUM(price), 0) FROM books;
```

However, literal `0` can make the result type depend on database type coercion. When exact BigDecimal is required, use a dialect-appropriate SQL cast or a result mapping specifying the output type.

## 11. Difference Between Single Row and Multiple Rows

Two primary reading methods:

```java
List<?> rows = query.getResultList();
```

and:

```java
Object one = query.getSingleResult();
```

### `getResultList()`

- Returns a list of rows/results.
- If there are no rows, normally returns an empty List.
- With multi-column SELECT, each element is usually `Object[]`.
- With single-column SELECT, each element is usually a scalar.

### `getSingleResult()`

- Returns **one result** according to the query's mapping.
- If there is no result, throws `NoResultException`.
- If there is more than one result, throws `NonUniqueResultException`.
- With multi-column SELECT, the result is usually **one `Object[]`**.
- With single-column SELECT, the result is usually a single scalar.

Example:

```java
Object raw = em.createNativeQuery(
    "SELECT id, title FROM books WHERE id = ?"
).setParameter(1, 101L)
 .getSingleResult();

Object[] columns = (Object[]) raw;
```

When only one row is needed without throwing an exception if missing, limit the query with `setMaxResults(1)` and inspect whether the List is empty:

```java
List<?> rows = em.createNativeQuery(
    "SELECT id, title FROM books WHERE published = ? " +
    "ORDER BY id"
).setParameter(1, true)
 .setMaxResults(1)
 .getResultList();

if (!rows.isEmpty()) {
    Object[] columns = (Object[]) rows.get(0);
}
```

Use `setMaxResults(1)` to limit **at the query level**, rather than loading all rows and taking `rows.get(0)` when only the first element is desired.

### Caution with ORDER BY

If a query lacks `ORDER BY` and uses `setMaxResults(1)`, “the first row” has no stable meaning under business requirements. Add an explicit ordering, usually with an ID column as a tie-breaker.

## 12. Null Columns: Non-Null Row but Array Elements Can Be Null

Suppose:

```sql
SELECT id, title, published_at
FROM books
ORDER BY id;
```

`published_at` for Book #103 is null. With `Object[]` results:

```java
Object[] row = (Object[]) raw;

Object idValue = row[0];       // Non-null if PK is valid.
Object titleValue = row[1];    // Non-null per schema.
Object publishedAt = row[2];   // Can be null.
```

Do not write:

```java
Timestamp value = (Timestamp) row[2];
LocalDateTime dateTime = value.toLocalDateTime();
```

if the column allows nulls. Instead:

```java
Object value = row[2];

LocalDateTime publishedAt = null;

if (value instanceof Timestamp timestamp) {
    publishedAt = timestamp.toLocalDateTime();
} else if (value instanceof LocalDateTime dateTime) {
    publishedAt = dateTime;
} else if (value != null) {
    throw new IllegalStateException(
        "Unsupported timestamp result: " +
        value.getClass().getName()
    );
}
```

The difference between `java.sql.Timestamp` and `java.time.LocalDateTime` depends on the driver, JDBC mapping, and provider. Do not assume native scalar date/time values are already converted to the exact Java type used by the entity.

### Outer Joins Produce Nullable Columns

Even if `authors.name` is `NOT NULL`, when a query uses `LEFT JOIN` on a Book with no Author, the Author-side column in the result set can still be null:

```sql
SELECT b.id, b.title, a.name
FROM books b
LEFT JOIN authors a ON a.id = b.author_id;
```

Therefore, nullability of an `Object[]` element depends on **the query result**, not solely the DDL of the source column.

## 13. Handling Date/Time, Timestamps, and Timezones

Native SQL with `DATE`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, and temporal functions can return different Java types.

Example:

```sql
SELECT published_at FROM books WHERE id = ?;
```

In practice you may encounter:

- `java.sql.Timestamp`.
- `java.time.LocalDateTime`.
- `java.sql.Date` for SQL DATE.
- `java.time.LocalDate` in supporting mappings.
- `OffsetDateTime` or other types for specialized timezone columns.

Do not conflate two concepts:

- **LocalDateTime:** local calendar date-time, carrying no offset on its own.
- **Instant/OffsetDateTime:** represents or relates to an absolute point in time/offset.
- **JDBC Timestamp:** an intermediate type with semantics varying by SQL column and driver.

### Example Converting DATE

```java
static LocalDate toLocalDate(Object raw) {
    if (raw == null) {
        return null;
    }

    if (raw instanceof LocalDate date) {
        return date;
    }

    if (raw instanceof java.sql.Date sqlDate) {
        return sqlDate.toLocalDate();
    }

    throw new IllegalArgumentException(
        "Unexpected SQL DATE type: " + raw.getClass().getName()
    );
}
```

### Do Not Arbitrarily Cast Timezones

If an SQL column has timezone semantics, know what the database stores and what the driver returns before deciding whether to convert `Timestamp` to `Instant` or `OffsetDateTime`. Arbitrarily calling `atZone(ZoneId.systemDefault())` can alter the meaning of an instant across servers.

Recommendation: define the application's timezone policy, SQL column type, and specific conversion mapping; write integration tests for offsets, DST, and historical data when business logic depends on exact time.

## 14. SQL Booleans Might Not Become Java Booleans

Query:

```sql
SELECT published FROM books WHERE id = ?;
```

returns `Boolean` on many systems. However, databases without a native boolean column or SQL using `CASE WHEN ... THEN 1 ELSE 0 END` can cause JDBC to return `Integer`, `Short`, or another numeric type.

Example:

```java
Object raw = em.createNativeQuery(
    "SELECT published FROM books WHERE id = ?"
).setParameter(1, 101L)
 .getSingleResult();
```

Do not assume:

```java
Boolean published = (Boolean) raw;
```

unless the contract on the specific DB/provider has been verified.

For a query returning a numeric flag, establish clear mapping rules:

```java
static boolean fromZeroOne(Object raw) {
    if (raw instanceof Boolean value) {
        return value;
    }

    if (raw instanceof Number number) {
        long n = number.longValue();
        if (n == 0L) return false;
        if (n == 1L) return true;
    }

    throw new IllegalArgumentException(
        "Expected boolean or numeric 0/1"
    );
}
```

This helper is only suitable when the business/SQL contract explicitly states the flag is boolean or numeric 0/1. Do not use it for general numeric columns. If numbers could have fractional parts, check exactness instead of `longValue()` to avoid turning `1.5` into `1`; for strict flag mappings, prefer SQL casts/mappings and dedicated tests.

## 15. Reading Object[] with a Central Conversion Function

If business code scatters:

```java
Long id = ((Number) row[0]).longValue();
String title = (String) row[1];
BigDecimal price = (BigDecimal) row[2];
```

across multiple controllers and services, changing a query forces edits in many places. Centralize row decoding in the repository or a dedicated mapper.

Example DTO:

```java
public record BookRow(
    long id,
    String title,
    BigDecimal price
) {}
```

Mapper:

```java
public final class BookRowMapper {

    private BookRowMapper() {}

    public static BookRow from(Object raw) {
        if (!(raw instanceof Object[] row)) {
            throw new IllegalArgumentException(
                "Expected an Object[] row"
            );
        }

        if (row.length != 3) {
            throw new IllegalArgumentException(
                "Expected 3 columns, got " + row.length
            );
        }

        long id = toLongExact(row[0], "id");

        if (!(row[1] instanceof String title)) {
            throw new IllegalArgumentException(
                "title must be a String"
            );
        }

        BigDecimal price = toDecimal(row[2], "price");

        return new BookRow(id, title, price);
    }

    // toLongExact(...) and toDecimal(...)
    // are the helpers from earlier sections.
}
```

Repository:

```java
public List<BookRow> findBookRows(EntityManager em) {
    List<?> rawRows = em.createNativeQuery(
        "SELECT id, title, price FROM books ORDER BY id"
    ).getResultList();

    return rawRows.stream()
        .map(BookRowMapper::from)
        .toList();
}
```

Thus:

- The repository knows the SQL and column positions.
- The mapper handles type checks and conversions.
- The DTO represents validated output.
- The service/controller layers never need to know which field `row[2]` is.
- When SELECT changes, shape errors are caught in one place.

**DTOs help leave the `Object[]` world as early as possible.** This reduces fragility in unmapped native SQL.

## 16. Why Are Records/DTOs Better Than Passing `Object[]` Across Layers?

Suppose a service receives:

```java
Object[] row
```

There is no way to tell from the signature:

- Is `row[0]` an ID or a title?
- Can `row[2]` be null?
- Does ID return Long or BigInteger?
- Does price use DECIMAL or float?
- Has column order changed?
- Which JOIN produced duplicate rows?

With a DTO:

```java
public record BookRow(
    long id,
    String title,
    BigDecimal price
) {}
```

the contract is far clearer. Callers can write:

```java
BookRow row = repository.findById(id);

System.out.println(row.title());
```

instead of:

```java
Object[] row = repository.findById(id);

System.out.println((String) row[1]);
```

DTOs also support:

- Validation at the data boundary.
- Stable serialization.
- Unit testing mappers independently of business logic.
- Refactoring field names.
- Passing results to APIs without dragging managed entity state along.
- Avoiding confusion over dirty checking/cascade when entities leave the persistence context.

However, a DTO only solves Java result clarity; it does not automatically prevent SQL injection, transaction issues, null conversion errors, or poor query performance if the repository is poorly written.

## 17. Using `@SqlResultSetMapping` to Describe Results More Clearly

When a native query is reused often and has a stable shape, JPA supports `@SqlResultSetMapping`.

There are three key result mapping groups:

- `@EntityResult`: maps data to an entity.
- `@ColumnResult`: maps a scalar column.
- `@ConstructorResult`: constructs an object via constructor.

Example DTO:

```java
public class BookReportRow {

    private final Long id;
    private final String title;
    private final BigDecimal price;

    public BookReportRow(
            Long id, String title, BigDecimal price) {
        this.id = id;
        this.title = title;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public BigDecimal getPrice() { return price; }
}
```

Declare the mapping on a JPA-scanned entity, such as `Book`:

```java
@SqlResultSetMapping(
    name = "BookReportMapping",
    classes = @ConstructorResult(
        targetClass = BookReportRow.class,
        columns = {
            @ColumnResult(name = "book_id", type = Long.class),
            @ColumnResult(name = "book_title", type = String.class),
            @ColumnResult(name = "book_price", type = BigDecimal.class)
        }
    )
)
@Entity
@Table(name = "books")
public class Book {
    // Entity fields as in previous examples.
}
```

Query:

```java
Query query = em.createNativeQuery(
    "SELECT id AS book_id, " +
    "title AS book_title, " +
    "price AS book_price " +
    "FROM books ORDER BY id",
    "BookReportMapping"
);

List<?> raw = query.getResultList();

List<BookReportRow> rows = raw.stream()
    .map(BookReportRow.class::cast)
    .toList();
```

Now each row under the expected mapping is a `BookReportRow`, not `Object[]`. SQL aliases must match the names declared in `@ColumnResult`.

### Notes on `@ConstructorResult`

- The constructor must accept parameters in the **exact order** and types described by the mapping.
- `type = Long.class` asks the provider to perform the corresponding conversion if supported.
- Do not assume the annotation can turn any arbitrary SQL value into any Java type.
- Detailed type conversion support may depend on the provider/JDBC driver.
- DTO constructor projection does not make the object a managed entity.
- If the target class is an entity, result lifecycle has specific rules; do not use constructor mapping as a substitute for returning managed entities by design.

This approach reduces `row[0]`/`row[1]`/`row[2]` boilerplate, though actual mapping should be tested with the real provider.

## 18. `@ColumnResult` for Scalars with a Desired Type

If a query returns an aggregated count:

```sql
SELECT COUNT(*) AS total_books FROM books;
```

you can define a mapping:

```java
@SqlResultSetMapping(
    name = "BookCountMapping",
    columns = @ColumnResult(
        name = "total_books",
        type = Long.class
    )
)
```

And use it:

```java
Query query = em.createNativeQuery(
    "SELECT COUNT(*) AS total_books FROM books",
    "BookCountMapping"
);

Object total = query.getSingleResult();
```

The intent is for the JPA provider to return the scalar converted to `Long` per the declared mapping. However, still verify the actual type on the target database/provider, as dialects can affect conversion and an invalid mapping can fail at runtime.

### When Is Explicit Mapping Worth It?

- Native queries used long-term in production.
- Stable schema/SQL with many columns.
- Critical monetary, timestamp, or numeric types.
- Wanting DTOs instead of `Object[]` in business code.
- Avoiding repeated casts across multiple repositories.
- Projects with integration tests and controlled provider/version.

For very short one-off queries, converting `Object[]` to a DTO with an explicit mapper is sometimes simpler than adding mapping annotations. There is no single choice for every query.

## 19. Native Result Mapping to Entities vs. Scalars/Object[]

If you want native SQL to return a JPA-managed `Book` entity, there is an overload:

```java
Query query = em.createNativeQuery(
    "SELECT id, title, price, category, " +
    "published, published_at " +
    "FROM books WHERE id = ?",
    Book.class
);

Book book = (Book) query
    .setParameter(1, 101L)
    .getSingleResult();
```

When mapping matches appropriately, the result is a Book entity, not Object[].

### Why Must All Required Columns Be Selected?

The JPA provider needs enough columns to hydrate the entity per its mapping, especially the ID and required mapped fields. Selecting missing columns or mismatched aliases can cause errors, invalid values, or non-portable behavior.

For example:

```java
em.createNativeQuery(
    "SELECT id, title FROM books",
    Book.class
);
```

should not be treated as a portable way to build a partial Book entity with only a couple of fields. If only ID and title are needed, use a **scalar/DTO projection**.

### Watch Out for First-Level Cache

Native queries mapping to managed entities are still governed by the persistence context identity map. If a Book with the same ID is already managed in the context, the provider must follow lifecycle/identity semantics; do not assume a native query always overwrites current managed state with every DB value.

To get the latest data after bulk SQL or external updates, consider `refresh()` or a fresh context under an appropriate transaction/cache policy.

## 20. What Role Do SQL Aliases Play with Object[]?

Query:

```sql
SELECT
    b.id AS book_id,
    b.title AS book_title,
    b.price AS book_price
FROM books b;
```

When reading as plain `Object[]`:

```java
Object[] row = (Object[]) result;

Object id = row[0];
Object title = row[1];
Object price = row[2];
```

Aliases `book_id`, `book_title`, `book_price` **do not create a `row.get("book_id")` API** because arrays have no keys.

Aliases are useful when:

- Queries join multiple tables with overlapping column names.
- Using `@SqlResultSetMapping` to reference columns via `@ColumnResult(name = "...")`.
- Making SQL readable with clear column contracts.
- Returning data to database/query tools.
- Configuring provider-specific alias-based mappings.

If the application strongly needs name-based result access rather than positional access, use DTO mapping, `Tuple` when suitably supported by provider/API, or JDBC `ResultSet.getObject("alias")`; do not assume a native `Object[]` carries alias metadata.

## 21. `SELECT *` Is a Risk for Positional Mapping

Fragile example:

```java
List<?> rows = em.createNativeQuery(
    "SELECT * FROM books"
).getResultList();
```

Followed by:

```java
Object[] row = (Object[]) rows.get(0);

Long id = ((Number) row[0]).longValue();
String title = (String) row[1];
```

If the schema changes column order or adds columns, index-based code becomes hard to control. `SELECT *` ordering depends on database schema/table expansion; when code depends on column count and position, schema changes can break the contract.

Better:

```sql
SELECT id, title, price
FROM books
ORDER BY id;
```

And use a mapper that validates shape.

**For native `Object[]` results in production code, explicitly list columns and keep a stable order.**

Furthermore, selecting only the columns the application actually needs reduces IO and prevents accidentally returning sensitive columns from large tables.

## 22. Multi-Table JOIN Queries and Duplicate Column Names

Suppose there is an `authors` table:

```sql
CREATE TABLE authors (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);
```

Books have `author_id`. Query:

```sql
SELECT
    b.id AS book_id,
    b.title AS book_title,
    a.id AS author_id,
    a.name AS author_name
FROM books b
JOIN authors a ON a.id = b.author_id
ORDER BY b.id;
```

A row typically contains:

```text
row[0] = book_id
row[1] = book_title
row[2] = author_id
row[3] = author_name
```

Mapper:

```java
public record BookAuthorRow(
    long bookId,
    String bookTitle,
    long authorId,
    String authorName
) {}

static BookAuthorRow mapBookAuthor(Object raw) {
    if (!(raw instanceof Object[] row) || row.length != 4) {
        throw new IllegalArgumentException(
            "Expected a four-column BookAuthor row"
        );
    }

    return new BookAuthorRow(
        toLongExact(row[0], "bookId"),
        (String) row[1],
        toLongExact(row[2], "authorId"),
        (String) row[3]
    );
}
```

The String casts here rely on the contract of the two `VARCHAR NOT NULL` columns. If using LEFT JOIN where `author_name` can be null, update the mapper accordingly.

### Distinguish One Book from One JOIN Row

If a Book has many Reviews:

```sql
SELECT b.id, b.title, r.id, r.rating
FROM books b
JOIN reviews r ON r.book_id = b.id;
```

a Book with 10 Reviews can appear in 10 distinct `Object[]` elements. This is the **SQL JOIN row count**, not 10 distinct Book entities.

When one row per Book is wanted, use aggregation, `DISTINCT`, window functions, or business-appropriate grouping. Do not collect `Object[]` rows by index assuming result rows are always unique per Book ID.

## 23. Multi-Column Aggregates: GROUP BY Returns `Object[]`

Example aggregating book counts and total price by category:

```sql
SELECT
    category,
    COUNT(*) AS book_count,
    SUM(price) AS total_price
FROM books
GROUP BY category
ORDER BY category;
```

A result:

```text
Object[] row
  [0] category     -> String
  [1] book_count   -> Number
  [2] total_price  -> Number/BigDecimal or null in other cases
```

DTO:

```java
public record CategoryStats(
    String category,
    long bookCount,
    BigDecimal totalPrice
) {}
```

Mapper:

```java
static CategoryStats mapCategoryStats(Object raw) {
    if (!(raw instanceof Object[] row) || row.length != 3) {
        throw new IllegalArgumentException(
            "Expected 3-column category stats"
        );
    }

    if (!(row[0] instanceof String category)) {
        throw new IllegalArgumentException("Invalid category");
    }

    long bookCount = toLongExact(row[1], "bookCount");

    BigDecimal totalPrice = row[2] == null
        ? BigDecimal.ZERO
        : toDecimal(row[2], "totalPrice");

    return new CategoryStats(
        category,
        bookCount,
        totalPrice
    );
}
```

Query:

```java
List<?> rows = em.createNativeQuery(
    "SELECT category, COUNT(*) AS book_count, " +
    "SUM(price) AS total_price " +
    "FROM books GROUP BY category ORDER BY category"
).getResultList();

List<CategoryStats> stats = rows.stream()
    .map(MyMapper::mapCategoryStats)
    .toList();
```

`MyMapper` here is a placeholder class holding the illustrative helpers; replace it with your project's actual class.

An SQL expression like `AVG(price)` may return a type with a different scale from the price column. Thus, numeric contracts must consider **the SQL output expression**, not just the original DDL.

## 24. Empty Results, One Null Row, and Null Aggregates

Three distinct situations:

**A. No matching rows:**

```sql
SELECT id FROM books WHERE id = -1;
```

`getResultList()` returns an empty List; `getSingleResult()` usually throws `NoResultException`.

**B. One row exists, but the selected column is null:**

```sql
SELECT published_at FROM books WHERE id = 103;
```

One row exists, and the scalar value can be null. When `getResultList()` is used, the list can contain a single null element if allowed by the mapping.

**C. Aggregate returns null over an empty set:**

```sql
SELECT SUM(price) FROM books WHERE id < 0;
```

The SQL aggregate `SUM` usually returns one row containing null, rather than zero rows. `getSingleResult()` can return null in this case.

Comparison:

| Situation | Meaning |
| --- | --- |
| `getResultList().isEmpty()` | No result rows |
| A `null` element in the List | Result row exists, scalar column is null |
| `Object[]` with a null element | Multi-column result row, some columns are null |
| `SUM(...) == null` | Aggregate had no non-null values to sum |
| `COUNT(...) == 0` | One scalar row with count equal to 0 |

Do not use `Optional.of(result)` if result may be null; use `Optional.ofNullable(...)` per contract. And never call `row[2].toString()` on a nullable SQL column.

## 25. Native SQL Parameters: Bind Values, Do Not Concatenate User Strings

An unsafe example:

```java
String sql =
    "SELECT id, title FROM books WHERE category = '" +
    userInput +
    "'";
```

If `userInput` contains special SQL characters, the application may be vulnerable to SQL injection. Use parameter binding:

```java
Query query = em.createNativeQuery(
    "SELECT id, title FROM books WHERE category = ?"
);

query.setParameter(1, category);
List<?> rows = query.getResultList();
```

In this example, `1` is the first parameter position under the JPA positional parameter API. In native SQL, exact support for positional/named parameters and marker syntax can depend on version/provider; when portability is needed, verify the JPA/provider contract and use common positional binding.

### Named Parameters in Native SQL

Some providers allow:

```java
Query query = em.createNativeQuery(
    "SELECT id FROM books WHERE category = :category"
);
query.setParameter("category", category);
```

However, **named parameters in native SQL are not a portable choice across all JPA providers under traditional standard rules**; many applications use them via Hibernate extensions or specific environments. Do not assume this syntax works identically to JPQL across all providers.

If your project explicitly supports named parameters in native SQL, you may use them per provider docs; if portability is required, use appropriate positional binding.

### Cannot Parameterize Arbitrary Table/Column/ORDER BY Names

`setParameter` binds **values**, not SQL identifiers:

```java
// Cannot set the sort column using a parameter:
"SELECT id FROM books ORDER BY ?"
```

A bound value does not portably become a column name. For dynamic sorting, use a whitelist:

```java
String orderBy = switch (sortField) {
    case "title" -> "title";
    case "price" -> "price";
    default -> "id";
};

String sql =
    "SELECT id, title, price FROM books ORDER BY " +
    orderBy +
    " ASC";
```

Here `orderBy` comes strictly from a developer-defined constant set, not arbitrary SQL strings from a request.

Similarly, bound page size and permit only approved business columns/filters.

## 26. Paginating Object[] Results with JPA Query

For a large list:

```java
Query query = em.createNativeQuery(
    "SELECT id, title, price FROM books ORDER BY id"
);

List<?> rows = query
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
```

`setFirstResult` and `setMaxResults` apply at the JPA Query level. The provider handles pagination appropriately for the database/dialect; do not assume the exact SQL is `LIMIT/OFFSET` on every RDBMS.

Then map each row:

```java
List<BookRow> books = rows.stream()
    .map(BookRowMapper::from)
    .toList();
```

### Why Is ORDER BY Needed?

Without an order, a result page has no stable sequence. Concurrent modifications can also cause offset pagination to repeat or skip rows.

For large batch scans, keyset pagination is often suitable:

```sql
SELECT id, title, price
FROM books
WHERE id > ?
ORDER BY id;
```

with `setMaxResults(batchSize)`.

At the end of a batch, take the last ID as the next cursor. If IDs change or filters are unstable, a dedicated consistency policy is still required; keyset pagination does not automatically resolve every race condition.

### Do Not Fetch All Rows Just to Take a Few

```java
List<?> rows = query.getResultList();
Object first = rows.get(0);
```

is inefficient if the query has millions of records. Use `setMaxResults(1)`, clear WHERE predicates, and a stable ORDER BY.

## 27. Native Queries and `getResultStream()`

In supporting JPA versions, a native `Query` can return results via `getResultStream()`:

```java
try (Stream<?> stream = em.createNativeQuery(
        "SELECT id, title, price FROM books ORDER BY id"
    ).getResultStream()) {

    stream.map(BookRowMapper::from)
          .forEach(this::processBookRow);
}
```

However:

- Streams **do not guarantee** every provider reads rows lazily from a JDBC cursor; a default implementation may simply call `getResultList().stream()`.
- If the provider opens a cursor/ResultSet, the stream can hold open connections/statements.
- Use `try-with-resources` to close the stream.
- Consume the stream **while the transaction/persistence context remains valid**; do not return the stream outside and close the EntityManager before iterating.
- A Java `stream.limit(10)` does not guarantee fewer SQL rows; use `setMaxResults(10)` on the JPA Query.
- Even with scalars and `Object[]`, the pipeline still needs mappers and validation just like reading a List.

Even though each element is a DTO/array instead of a managed entity, JDBC cursor and transaction lifecycle still require careful handling.

## 28. Native SQL and Flushing Before Reading Data

JPA maintains a persistence context holding managed entities. Suppose:

```java
Book book = em.find(Book.class, 101L);
book.changePrice(new BigDecimal("199000.00"));
```

followed by native SQL:

```java
Object price = em.createNativeQuery(
    "SELECT price FROM books WHERE id = ?"
).setParameter(1, 101L)
 .getSingleResult();
```

The value on the Java object has changed, yet the SQL `UPDATE` may remain pending until flush. When a query runs under an appropriate flush mode, the provider must honor synchronization semantics. **Exact native SQL behavior and provider table/dependency analysis can vary**.

If business logic requires the native query to observe changes made in the same transaction, a clear choice is an explicit flush beforehand:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 101L);
book.changePrice(new BigDecimal("199000.00"));

em.flush();

Object rawPrice = em.createNativeQuery(
    "SELECT price FROM books WHERE id = ?"
).setParameter(1, 101L)
 .getSingleResult();

em.getTransaction().commit();
```

`flush()` is not commit. Write SQL may have executed, yet the transaction can still roll back, and other transactions do not automatically see uncommitted data depending on isolation.

### What If Native SQL Updates Data Outside the Persistence Context?

```java
em.createNativeQuery(
    "UPDATE books SET price = ? WHERE id = ?"
).setParameter(1, new BigDecimal("199000.00"))
 .setParameter(2, 101L)
 .executeUpdate();
```

Bulk native DML modifies the database directly; a managed Book in the context may retain the old price. Returning scalars/`Object[]` from a native query does not cause the provider to synchronize managed state.

When mixing native bulk SQL with entity operations, define clear boundaries for `flush()`, `clear()`, `refresh()`, or fresh contexts per use case; do not invoke them haphazardly while pending changes exist.

## 29. Why Are Native Object[] Results Not Dirty-Checked?

A result:

```java
Object[] row = (Object[]) query.getSingleResult();

row[1] = "Edited Title";
```

merely mutates an element of a Java array. JPA **does not manage `Object[]` as an entity** and performs no dirty checking to update `books.title`.

To update data, you must:

- Load a managed Book and invoke domain methods so dirty checking applies.
- Or run a bulk JPQL/native SQL UPDATE inside a transaction.
- Or run a workflow converting a DTO into a command applied to a managed entity.

Similarly, a `BookRow` record built from `Object[]` is just a DTO, not a managed Book. Never call `em.merge(bookRow)` as if it were an entity.

### Contrast with Native Entity Results

```java
Book book = (Book) em.createNativeQuery(
    "SELECT id, title, price, category, " +
    "published, published_at FROM books WHERE id = ?",
    Book.class
).setParameter(1, id)
 .getSingleResult();
```

If Book is managed by the provider in the context, persistent changes on Book can be synchronized via dirty checking.

Therefore, **result type does not only affect how you cast; it affects lifecycle and how the application is allowed to modify data**.

## 30. Distinguishing Object[] from `Tuple` and `Map`

JPA provides `Tuple` for certain queries, especially Criteria/JPQL, allowing element access by alias/index per query semantics. However:

```java
List<?> rows = em.createNativeQuery(
    "SELECT id, title FROM books"
).getResultList();
```

does not automatically return `Tuple`. Nor does it automatically return `Map<String,Object>`, even if the SQL includes aliases.

If a provider has a native query API returning `Tuple`/`Map` by alias, that can be a convenient extension; verify the exact method and provider version. **Do not cast `Object[]` to `Tuple` or `Map` just because columns are aliased**.

Comparison:

| Structure | Access | Type Safety | When to Use |
| --- | --- | --- | --- |
| Single scalar | Direct value | Depends on runtime type | Selecting one column |
| `Object[]` | `row[index]` | Low; prone to index drift | Unmapped multi-column native SELECT |
| `Tuple` | Alias/index via API | Can be clearer | Criteria/JPQL or provider native support |
| DTO/record | `row.title()` | Clear after mapping | Repository/service boundary |
| Entity | Getters + JPA lifecycle | Follows entity mapping | When managed state/associations are needed |
| `Map<String,Object>` | Key by alias | Depends on extension | Provider-specific transformation |

In long-lived applications, **DTOs or explicit result mappings** usually provide a cleaner boundary when multiple layers read results.

## 31. Integration Testing Against Real Database/Provider

A native query may run fine on H2 yet return different Java types on PostgreSQL, MySQL, or a newer driver. Therefore, tests must check **both runtime values and runtime types**.

JUnit example:

```java
@Test
void readsThreeColumnsAsBookRow() {
    EntityManager em = emf.createEntityManager();

    try {
        List<?> rows = em.createNativeQuery(
            "SELECT id, title, price " +
            "FROM books WHERE id = ?"
        ).setParameter(1, existingBookId)
         .getResultList();

        assertEquals(1, rows.size());

        BookRow row = BookRowMapper.from(rows.get(0));

        assertEquals(existingBookId.longValue(), row.id());
        assertEquals("Java cơ bản", row.title());

        assertEquals(
            0,
            row.price().compareTo(
                new BigDecimal("150000.00")
            )
        );
    } finally {
        em.close();
    }
}
```

The test assumes a fixture with `Book #existingBookId` seeded beforehand. Use `BigDecimal.compareTo` to compare numeric values without accidentally depending on scale as `equals()` does.

Tests should cover:

| Test | Goal |
| --- | --- |
| SELECT one VARCHAR | Returns scalar String, not Object[] |
| SELECT three columns | Object[] has expected column count/order |
| BIGINT ID | Conversion does not hard-depend on `Long` |
| COUNT | Returns number without overflowing on realistic data |
| SUM DECIMAL | Preserves fractional digits |
| SUM empty set | Handles null properly |
| Nullable TIMESTAMP | Null preserved, no method calls on null |
| LEFT JOIN | Right-hand columns can be null |
| Multi-row JOIN | Row count not mistaken for entity count |
| Constructor mapping | Aliases/types/constructor align |
| Native entity mapping | Required columns sufficient to hydrate entity |
| SQL parameters | Input not concatenated into SQL |
| Pagination | Row count and ORDER BY stable |
| No rows | `getResultList()` empty, `getSingleResult()` throws |
| Native bulk DML | Context may be stale, transaction explicit |

If tests run in parallel, use isolated fixture IDs/unique keys so tests do not interfere with each other.

### Tests Should Verify Runtime Types When Switching Drivers

During migration, you can log **data types** without logging sensitive values:

```java
for (Object raw : rows) {
    if (raw instanceof Object[] columns) {
        for (int i = 0; i < columns.length; i++) {
            Object value = columns[i];

            log.debug(
                "native result column {} Java type: {}",
                i,
                value == null
                    ? "null"
                    : value.getClass().getName()
            );
        }
    }
}
```

The goal is verifying the provider contract after upgrades. Do not turn this logging into production code running over every row of large queries, and never log sensitive financial/personal data.

## 32. Testing Mappings When Schema Changes

A change like:

```sql
ALTER TABLE books ADD COLUMN isbn VARCHAR(20);
```

does not necessarily break an explicitly listed query:

```sql
SELECT id, title, price FROM books;
```

However, if code uses `SELECT *`, column count or order may change depending on the DB/schema. So during migrations:

1. Identify native queries depending on the altered table.
2. Check whether they use `SELECT *`.
3. Verify aliases and column order in SELECT.
4. Run mapper tests from SQL to DTO.
5. Check aggregate/expression types if CASTs or functions were added.
6. Check new nullability and default values.
7. Check whether native queries using `@SqlResultSetMapping` still match aliases.
8. If queries return entities, verify all required mapped fields remain present.

The subtlest failure is when **SQL still runs but the meaning of an index in `Object[]` shifted**. Exact fixture-value tests catch bugs that “no-exception” tests miss.

## 33. Performance and Memory Considerations

When calling:

```java
List<?> rows = em.createNativeQuery(
    "SELECT id, title, price FROM books"
).getResultList();
```

the provider may materialize all rows in memory. If the table has millions of rows, the volume of `Object[]` arrays and scalar objects is huge even without managed entities.

Therefore:

- Use `WHERE` to narrow the result set.
- Use `setMaxResults`/pagination when only one page is needed.
- Select only needed columns rather than `SELECT *`.
- Use SQL aggregates for COUNT/SUM instead of loading every row into Java.
- Consider ID-based pagination for batch scans.
- Avoid building a second giant DTO List right after materializing a giant `Object[]` List unnecessarily.
- With streams/cursors, measure memory and connection lifecycle on the real provider.
- Keep transactions short enough for the workload, avoiding holding JDBC cursors too long.

Cost comparison:

```text
SELECT * → more columns → more objects / bytes transferred

SELECT id, title
WHERE published = true
ORDER BY id
Provider-specific LIMIT
→ less data, simpler mapper
```

**`Object[]` can be lighter than managed entities**, yet it does not make an unbounded query free in memory.

## 34. Common Mistakes and How to Fix Them

### Mistake 1: Casting Scalar to Object[]

```java
Object[] row = (Object[]) em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
).setParameter(1, id)
 .getSingleResult();
```

Single-column queries usually return String. Read the scalar appropriately or declare an explicit result mapping.

### Mistake 2: Casting Multiple Columns to String

```java
String title = (String) em.createNativeQuery(
    "SELECT id, title FROM books WHERE id = ?"
).setParameter(1, id)
 .getSingleResult();
```

Multi-column queries usually return `Object[]`. Access the right index `row[1]` and convert per contract.

### Mistake 3: Assuming Every BIGINT Is Long

```java
Long id = (Long) row[0];
```

Can encounter `BigInteger`/`BigDecimal` or another Number type. Use mappings and exact conversion helpers.

### Mistake 4: Using `longValue()` for Monetary Prices

```java
long price = ((Number) row[2]).longValue();
```

Truncates decimals like `275000.50`. Use BigDecimal with proper precision/scale.

### Mistake 5: Reading Columns in the Wrong Order

```sql
SELECT title, id, price FROM books;
```

while the mapper still reads `row[0]` as ID. Pin the SELECT order and test result shapes.

### Mistake 6: Not Checking Array Length

Adding a column to the query leaves the mapper reading outdated indices. Verify column count contracts and map via DTOs.

### Mistake 7: Not Handling Nulls

`row[2].toString()` throws `NullPointerException` on nullable columns. Model nullable fields explicitly.

### Mistake 8: Treating `SUM` Like `COUNT`

`SUM` on an empty set returns null, whereas `COUNT` usually returns 0. Handle according to aggregate semantics.

### Mistake 9: Assuming SQL Aliases Become Map Keys

`Object[]` is still read by index; for alias mapping, use `@SqlResultSetMapping` or another supporting API.

### Mistake 10: `SELECT *` in Long-Lived Queries

Schema migrations can change column counts/order. List fields explicitly.

### Mistake 11: Returning Object[] Over HTTP

Clients/app layers do not know what each index means. Map to a named-field DTO first.

### Mistake 12: Assuming Mutating Object[] Updates the DB

`Object[]` is unmanaged. Use managed entities or explicit SQL UPDATEs.

### Mistake 13: Leaving Large Queries Unbounded

`getResultList()` can exhaust memory. Use SQL filters, pagination, and batching.

### Mistake 14: SQL Injection from String Concatenation

Use parameter binding for values; whitelist identifiers and dynamic ORDER BY clauses.

### Mistake 15: Mixing Native SQL UPDATEs and Managed Entities Without Context Control

The context can become stale after bulk SQL. Use proper flush/refresh/clear boundaries.

### Mistake 16: Assuming Native Queries Behave Identically Across Databases

Dialects, aggregate numerics, timestamps, booleans, JSON, UUIDs, and named parameter support vary. Test on the production provider/driver.

## 35. Practice Exercises

### Exercise 1: Reading One Column

```java
Object row = em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
).setParameter(1, 101L)
 .getSingleResult();
```

**Question:** What is the typical shape of `row`?

**Answer:** A scalar, usually `String`. Do not cast to `Object[]` by default.

### Exercise 2: Reading Three Columns

```sql
SELECT id, title, price FROM books;
```

**Question:** In a standard Object[], where is price located?

**Answer:** `row[2]`. `row[0]` is ID, `row[1]` is title. Perform appropriate type conversion.

### Exercise 3: BIGINT

The runtime value of `row[0]` is `BigInteger`, yet code runs:

```java
Long id = (Long) row[0];
```

**Question:** Why is this wrong and how do you fix it?

**Answer:** BigInteger is not Long; the cast throws ClassCastException. Use range-checked Number conversion or map the result column to Long where supported by the provider.

### Exercise 4: COUNT

```java
Object count = em.createNativeQuery(
    "SELECT COUNT(*) FROM books"
).getSingleResult();
```

**Question:** Should you always cast to Long?

**Answer:** No. Numeric Java types depend on provider/driver. Handle as Number or use explicit mapping, watching for overflow.

### Exercise 5: SUM on an Empty Set

```sql
SELECT SUM(price) FROM books WHERE category = 'UNKNOWN';
```

**Question:** What can the result be?

**Answer:** A null scalar. If 0 is needed, handle it in Java or use COALESCE with explicit type mapping.

### Exercise 6: Nullable Column

```sql
SELECT id, published_at FROM books ORDER BY id;
```

**Question:** Why could `((Timestamp) row[1]).toLocalDateTime()` fail?

**Answer:** `published_at` can be null, or the Java type might not be Timestamp. Handle nulls and actual runtime types.

### Exercise 7: Changing SELECT Order

The query changes from:

```sql
SELECT id, title, price FROM books;
```

to:

```sql
SELECT price, title, id FROM books;
```

**Question:** Is the old mapper still safe?

**Answer:** No. `Object[]` indices shifted. Update the mapper and integration tests; better yet, keep the SELECT contract stable.

### Exercise 8: Native JOIN

```sql
SELECT b.id, b.title, a.name
FROM books b JOIN authors a ON a.id = b.author_id;
```

**Question:** Can a single Book produce multiple Object[] rows when joining a collection?

**Answer:** Yes. Each row reflects an SQL join row; never equate row count with unique Book entities.

### Exercise 9: DTO Mapping

**Task:** Write a DTO for `SELECT id, title, price`.

**Suggested Answer:** Use `record BookRow(long id, String title, BigDecimal price)`, with a mapper validating array length and Number conversion before constructing the DTO.

### Exercise 10: SqlResultSetMapping

**Question:** What problem does `@ConstructorResult` eliminate?

**Answer:** It lets the provider map scalar columns by alias and declared type into a DTO constructor, reducing manual indexing/casting boilerplate. Types and constructors still need testing against the real DB/provider.

### Exercise 11: Transactions and Stale Data

A service modifies a managed Book and then runs a native scalar SELECT without flushing.

**Question:** Can Book's getter differ from the SQL result?

**Answer:** Yes, depending on transaction/flush mode/provider. If the native SELECT must read pending changes reliably within the transaction, consider an explicit flush.

### Exercise 12: No Results

`getSingleResult()` on a query searching for a nonexistent ID.

**Question:** Why shouldn't you assume it returns null?

**Answer:** Under standard JPA semantics, it throws `NoResultException`. Use `getResultList()` and check emptiness, or a version-appropriate result-or-null API if available.

### Exercise 13: SQL Injection

```java
String sql = "SELECT id FROM books WHERE category='" + input + "'";
```

**Question:** How to fix?

**Answer:** Use placeholders and `setParameter`. If dynamic ORDER BY is required, whitelist application-defined column names instead of concatenating input directly.

### Exercise 14: SELECT *

**Question:** Why is `SELECT *` hard to maintain when Java reads Object[]?

**Answer:** Code depends on schema column count and order. Adding or reordering columns shifts indices. Specify SELECT fields explicitly and test the mapper.

### Exercise 15: Object[] Does Not Update DB

```java
Object[] row = (Object[]) query.getSingleResult();
row[1] = "New Title";
```

**Question:** Does an automatic SQL UPDATE occur?

**Answer:** No. This is just a Java array; dirty checking applies to managed entities, not plain Object[] arrays.

## 36. Checklist When Reading Native SQL Results

Before deploying a native query returning scalars or Object[], verify:

1. **Does SELECT have one column or multiple columns?** What is the expected result shape?
2. **Does the query have a result class or `@SqlResultSetMapping`?** If yes, follow that contract instead of assuming default scalar/Object[].
3. **Are column count and order explicitly listed?** Avoid `SELECT *`.
4. **Are alias names clear and stable?** Especially when using `@ColumnResult`.
5. **Is `Object[]` length checked before accessing indices?**
6. **What is the actual numeric type?** Long/Integer/BigInteger/BigDecimal?
7. **Is exact integer conversion needed?** IDs, COUNTs, and large quantities?
8. **Is BigDecimal used for money?** Avoid unexpected rounding/truncation.
9. **Can columns or aggregates be null?** SUM, LEFT JOIN, published_at?
10. **What timezone semantics apply to DATE/TIMESTAMP?** Which conversion policy is required?
11. **Are booleans returned as Boolean or numeric flags?** Is mapping clear?
12. **Can the query return multiple rows for the same entity due to JOINs?**
13. **Is `getResultList()` used when 0–n rows are valid and `getSingleResult()` only when exactly one is expected?**
14. **How are missing results handled?** Empty list / exception / null aggregate?
15. **Is `Object[]` mapped to a DTO right inside the repository?**
16. **Does the query have pagination and a stable ORDER BY?**
17. **Are parameters bound instead of concatenating input into SQL?**
18. **Are dynamic sorts/identifiers whitelisted?**
19. **Does the native query depend on DB-specific types/dialects?** Has it been tested on a production-equivalent DB?
20. **Are native DML and managed entities mixed?** Is stale context controlled?
21. **If using streams, are the stream closed and EntityManager/transaction managed?**
22. **Could DTO/native results be mistaken for managed entities?**
23. **Could schema migrations alter shapes/types/aliases?**
24. **Do integration tests assert critical runtime values and types?**
25. **Does SQL read only necessary columns without exposing sensitive data?**

A reliable native SQL repository is one with **clear result shape and type conversion contracts**, not merely one whose SQL runs without error.

## Conclusion

When using `EntityManager.createNativeQuery(...)` without declaring a special result mapping, **single-column queries typically return scalar values, while multi-column queries typically return each row as an `Object[]` following the SELECT order**. This is the fundamental convention for reading results, yet never hard-assume each scalar's Java type from SQL types without accounting for the provider/JDBC driver.

For numeric columns, distinguish `Number`, `Long`, `BigInteger`, and `BigDecimal`; for money, avoid precision-losing conversions. For temporal and nullable fields, handle `null` and actual Java types explicitly. For multi-column queries, validate element count, keep SELECT order stable, and **map `Object[]` to a DTO early** so business code stays decoupled from indices.

When results are complex or require a strict contract, use `@SqlResultSetMapping`, `@ColumnResult`, and `@ConstructorResult`, or specify a result class to receive entities when managed state is genuinely needed. Native scalar/DTO results do not participate in dirty checking merely because they carry data from an entity table.

Finally, test against the real database/provider: **result shape, runtime types, nullability, and SQL dialect are all part of the data contract**. The four key questions are: **“How many columns does SQL select? What shape does JPA return per row? What are each column's type and nullability? Which layer is responsible for turning it into a meaningful DTO?”**. Answering these keeps native SQL in JPA safe, accurate, and maintainable.
