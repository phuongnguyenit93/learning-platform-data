# Creating Native Queries and Binding Parameters in Hibernate

**Native queries** allow an application to run **raw database SQL** through Jakarta Persistence or Hibernate. Unlike HQL/JPQL (which query by entity names and Java properties), native SQL queries directly against **table names, column names, views, and SQL syntax** understood by the database.

Example:

~~~java
List<?> rows = entityManager.createNativeQuery(
    """
    SELECT id, title, price
    FROM book
    WHERE status = :status
      AND price >= :minPrice
    ORDER BY price ASC, id ASC
    """
)
.setParameter("status", "PUBLISHED")
.setParameter("minPrice", new BigDecimal("100000"))
.getResultList();
~~~

In this example, `book`, `title`, and `price` are **actual table/column names** in the database, while `:status` and `:minPrice` are **parameters bound by Hibernate**. Note: named parameters in native SQL are supported by Hibernate, but **are not guaranteed to be portable across all JPA providers**. If your system requires high portability, check how positional parameters are used by the target provider.

Core skills covered in this lesson:

- Creating native SELECT and native INSERT/UPDATE/DELETE queries.
- Binding parameters with proper types without concatenating raw input into SQL.
- Reading scalar results, entity results, and DTO/projection results.
- Handling `IN` lists, NULL values, and special data types.
- Understanding differences between native SQL and the entity lifecycle/persistence context.
- Sorting, pagination, and preventing SQL injection.
- Testing queries against a real database.

> **Version scope:** Examples use Hibernate ORM 6.x, Jakarta Persistence (`jakarta.persistence`), and Java 17+ for text blocks/records. Hibernate 5 typically uses `javax.persistence`. APIs under `org.hibernate.query.NativeQuery` are explicitly noted as Hibernate-specific. Illustrative SQL leans toward PostgreSQL; details for `RETURNING`, booleans, UUIDs, JSON, casts, and pagination vary by DBMS/dialect.

## 1. How Does Native SQL Differ from HQL/JPQL?

Suppose we have a Java entity:

~~~java
@Entity
@Table(name = "book")
public class Book {
    @Id
    private Long id;

    @Column(name = "book_title")
    private String title;

    @Column(name = "unit_price")
    private BigDecimal price;
}
~~~

**HQL/JPQL** references entities and properties:

~~~sql
select b
from Book b
where b.price >= :minimum
order by b.title
~~~

**Native SQL** references physical tables and columns:

~~~sql
SELECT b.id, b.book_title, b.unit_price
FROM book b
WHERE b.unit_price >= :minimum
ORDER BY b.book_title
~~~

| Criterion | HQL/JPQL | Native SQL |
|---|---|---|
| Queried target | Entities, Java properties, associations. | Tables, columns, views, SQL expressions. |
| Query translation | Hibernate translates HQL/JPQL into SQL. | Hibernate sends raw SQL to the DB, optionally handling parameters/pagination. |
| Portability | Relatively high when using standard JPQL. | Depends on DBMS syntax and data types. |
| Result mapping | Close to the entity model. | Can return scalars, object arrays, entities, or DTOs when configured. |
| DB-specific features | May be limited or require HQL extensions. | Can use CTEs, window functions, hints, JSON operators, DB functions, etc. per DB. |
| Safety | Requires parameter binding. | Also requires parameter binding; raw SQL is not safe on its own. |
| Lifecycle | SELECT can return managed entities; bulk JPQL DML bypasses entity callbacks. | Native DML bypasses entity lifecycle/cascade callbacks. |

**Using native SQL does not automatically make queries faster than HQL.** A simple HQL query is usually translated by Hibernate into equivalent SQL. Native SQL is useful when you need specific SQL control or DBMS features that HQL cannot express conveniently.

## 2. Running Example Model

Suppose we have these tables:

~~~sql
CREATE TABLE author (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);

CREATE TABLE book (
    id BIGINT PRIMARY KEY,
    isbn VARCHAR(20) NOT NULL UNIQUE,
    book_title VARCHAR(300) NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    status VARCHAR(30) NOT NULL,
    author_id BIGINT REFERENCES author(id),
    published_at TIMESTAMP NULL
);

CREATE INDEX ix_book_status_price ON book(status, unit_price);
CREATE INDEX ix_book_author ON book(author_id);
~~~

And the entity:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "book")
public class Book {
    @Id
    private Long id;

    @Column(name = "isbn", nullable = false, unique = true)
    private String isbn;

    @Column(name = "book_title", nullable = false)
    private String title;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    private BookStatus status;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "author_id")
    private Author author;

    @Column(name = "published_at")
    private LocalDateTime publishedAt;

    // Constructors and getters/setters omitted.
}

public enum BookStatus {
    DRAFT, REVIEW, PUBLISHED, ARCHIVED
}
~~~

This lesson distinguishes clearly:

- `Book.title` in HQL corresponds to `book.book_title` in native SQL.
- `Book.price` corresponds to `book.unit_price`.
- `Book.author` is a Java association; native SQL accesses `author_id` and explicitly decides JOINs.
- `BookStatus.PUBLISHED` is a Java enum, while the `status` column stores strings because of `EnumType.STRING`.

When your database schema differs from the example, you must change the **table/column names in SQL** rather than using Java field names directly.

## 3. Core JPA API: EntityManager.createNativeQuery()

Jakarta Persistence defines the common overloads:

~~~java
Query createNativeQuery(String sqlString);

Query createNativeQuery(
    String sqlString,
    Class resultClass
);

Query createNativeQuery(
    String sqlString,
    String resultSetMapping
);
~~~

SELECT example:

~~~java
Query query = entityManager.createNativeQuery(
    """
    SELECT b.id, b.book_title
    FROM book b
    WHERE b.status = :status
    ORDER BY b.id
    """
);

query.setParameter("status", "PUBLISHED");

List<?> rows = query.getResultList();
~~~

`getResultList()` returns the results of a SELECT query. For a native query without configured mapping, the JPA provider/JDBC driver determines the Java types of scalar columns.

### Conceptual Execution Flow

~~~mermaid
flowchart TD
    A["Application builds SQL string"] --> B["EntityManager.createNativeQuery"]
    B --> C["setParameter: bind values"]
    C --> D["getResultList / getSingleResult / executeUpdate"]
    D --> E["Hibernate/JDBC prepares statement"]
    E --> F["Database executes SQL"]
    F --> G["JDBC ResultSet / row count"]
    G --> H["Hibernate maps scalar / entity / DTO"]
    H --> I["Application uses results"]
~~~

When `createNativeQuery()` is called, do not assume the SQL has executed yet. Execution typically happens when `getResultList()`, `getSingleResult()`, or `executeUpdate()` is invoked.

## 4. Native SELECT Returning a Single Column

Example querying a list of ISBNs:

~~~java
List<?> rawIsbns = entityManager.createNativeQuery(
    """
    SELECT isbn
    FROM book
    WHERE status = :status
    ORDER BY isbn
    """
)
.setParameter("status", "PUBLISHED")
.getResultList();

for (Object raw : rawIsbns) {
    String isbn = (String) raw;
    System.out.println(isbn);
}
~~~

When selecting a **single scalar column**, each element is normally a Java value corresponding to the column, **not** a one-element `Object[]`. The type may be `String`, `Integer`, `Long`, `BigDecimal`, `Timestamp`, etc., depending on the SQL type, JDBC driver, Hibernate, and mapping.

Do not cast based on untested assumptions. In particular, integer columns and aggregate results can have different Java types across dialects/drivers.

## 5. Native SELECT Returning Multiple Columns

~~~java
List<?> rows = entityManager.createNativeQuery(
    """
    SELECT id, book_title, unit_price
    FROM book
    WHERE status = :status
    ORDER BY id
    """
)
.setParameter("status", "PUBLISHED")
.getResultList();

for (Object row : rows) {
    Object[] columns = (Object[]) row;

    Number idNumber = (Number) columns[0];
    Long id = idNumber.longValue();

    String title = (String) columns[1];
    BigDecimal price = (BigDecimal) columns[2];

    System.out.printf("%d | %s | %s%n", id, title, price);
}
~~~

Key points:

1. Element order in `Object[]` corresponds to column order in SELECT.
2. SQL aliases do not automatically create DTOs.
3. Scalar types can be influenced by the driver/dialect.
4. Changing column order in SQL without updating array-reading code will mis-map values.

For multiple columns and serious application logic, use a result mapping or DTO rather than passing `Object[]` across services.

## 6. Binding Named Parameters

Hibernate supports `:parameterName` in native SQL:

~~~java
Query query = entityManager.createNativeQuery(
    """
    SELECT id, book_title
    FROM book
    WHERE status = :status
      AND unit_price >= :minPrice
    ORDER BY id
    """
);

query.setParameter("status", "PUBLISHED");
query.setParameter("minPrice", new BigDecimal("150000"));

List<?> rows = query.getResultList();
~~~

Explanation:

- `:status` and `:minPrice` are placeholders managed by Hibernate.
- `setParameter("status", ...)` passes a **value**, not a SQL syntax fragment.
- JDBC binds values with appropriate types instead of concatenating literals into the SQL string.
- A named parameter can be repeated in SQL if supported by the Hibernate parser/version and the query is structured properly.

**Portability:** JPA does not guarantee named parameters are supported in all native query implementations. The example above relies on Hibernate. If switching providers, check the target provider's documentation and typically use standard positional parameters supported by that provider.

## 7. Binding Positional Parameters

For native SQL, JDBC-style positional markers are typically `?`:

~~~java
Query query = entityManager.createNativeQuery(
    """
    SELECT id, book_title
    FROM book
    WHERE status = ?
      AND unit_price >= ?
    ORDER BY id
    """
);

query.setParameter(1, "PUBLISHED");
query.setParameter(2, new BigDecimal("150000"));

List<?> rows = query.getResultList();
~~~

In JPA parameter binding, **positions typically start at 1**, not 0. Do not confuse this with `Object[]` array indices when reading results, because Java arrays are 0-indexed.

Some providers/versions support `?1`, `?2` in native SQL; specific support varies, so use the syntax confirmed by your Hibernate/JPA provider and JDBC dialect. Do not mix `?`, `?1`, and `:name` arbitrarily within the same query.

### Named vs. Positional?

| Criterion | Named parameter | Positional parameter |
|---|---|---|
| Example | `:status` | `?` |
| Readability in long queries | High | Lower. |
| Maintenance when reordering conditions | Usually easier. | Error-prone if indices are not updated. |
| Hibernate native query support | Yes. | Yes, per supported syntax. |
| Portability across JPA providers | Not guaranteed. | Usually the more portable option, per API/provider. |

## 8. What Can Be Bound as Parameters?

Binding is appropriate for **data/value expressions**:

~~~sql
WHERE status = :status
  AND unit_price >= :minPrice
  AND published_at < :cutoff
~~~

Binding **cannot** replace table names, column names, SQL keywords, or ORDER BY directions:

~~~sql
SELECT * FROM :tableName          -- Wrong idea: table name is not a value
ORDER BY :sortColumn              -- Does not sort by the bound column name
ORDER BY unit_price :direction    -- ASC/DESC cannot be bound as a value
~~~

If dynamic table/column/sorting is genuinely needed, select from a **fixed allowlist** defined by the application rather than concatenating raw user input.

## 9. Avoiding SQL Injection: Values Must Be Bound

Unsafe:

~~~java
String sql =
    "SELECT * FROM book WHERE isbn = '" + userInput + "'";

List<?> rows = entityManager.createNativeQuery(sql).getResultList();
~~~

If the input contains quotes or special SQL characters, it can alter the query logic, cause errors, or enable SQL injection.

Safer:

~~~java
List<?> rows = entityManager.createNativeQuery(
    "SELECT * FROM book WHERE isbn = :isbn"
)
.setParameter("isbn", userInput)
.getResultList();
~~~

Parameter binding separates data from SQL syntax. However, binding **does not** handle all business concerns automatically: you still need value validation, access control, result limits, query timeouts, and handling of wildcard characters.

### LIKE Needs Wildcard Escaping for Literal Searches

~~~sql
SELECT id, book_title
FROM book
WHERE book_title LIKE :pattern ESCAPE '!'
~~~

Helper:

~~~java
static String containsLiteralPattern(String input) {
    String value = input
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");

    return "%" + value + "%";
}
~~~

Then:

~~~java
query.setParameter(
    "pattern",
    containsLiteralPattern(keyword)
);
~~~

Thus, `%` and `_` entered by the user are treated as literal characters rather than wildcards. Case sensitivity and collation behavior still depend on the database.

## 10. Dynamic ORDER BY Using an Allowlist

When an API lets the client choose a sort field:

~~~java
String orderColumn = switch (sortField) {
    case "title" -> "b.book_title";
    case "price" -> "b.unit_price";
    case "date" -> "b.published_at";
    default -> "b.id";
};

String orderDirection = descending ? "DESC" : "ASC";

String sql = """
    SELECT b.id, b.book_title, b.unit_price
    FROM book b
    WHERE b.status = :status
    ORDER BY %s %s, b.id ASC
    """.formatted(orderColumn, orderDirection);

Query query = entityManager.createNativeQuery(sql);
query.setParameter("status", "PUBLISHED");
~~~

This snippet is safe only because `orderColumn` comes from an allowlist and `orderDirection` is derived from an application boolean. Never replace `switch` by inserting `sortField` directly into SQL.

Adding `b.id` as a tie-breaker stabilizes ordering when multiple records share the same sort value. If the default `sortField` is `id`, ORDER BY may list the ID twice; that is redundant but does not alter semantics.

## 11. Binding Lists for IN with Hibernate NativeQuery

A common need is searching by multiple IDs:

~~~sql
SELECT b.*
FROM book b
WHERE b.id IN (:ids)
~~~

Hibernate `NativeQuery` supports binding collections via `setParameterList()`:

~~~java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = entityManager.unwrap(Session.class);

NativeQuery<Book> query = session.createNativeQuery(
    """
    SELECT b.*
    FROM book b
    WHERE b.id IN (:ids)
    ORDER BY b.id
    """,
    Book.class
);

query.setParameterList("ids", List.of(10L, 20L, 30L));

List<Book> books = query.getResultList();
~~~

Hibernate performs appropriate expansion/binding into JDBC placeholders. Never concatenate a raw list into a string `"10,20,30"` and splice it into SQL.

### Empty Collections

Do not assume `IN (:ids)` with an empty collection behaves identically across all Hibernate versions and dialects. Decide up front:

~~~java
if (ids.isEmpty()) {
    return List.of();
}
~~~

This is the right choice when the business rule is “return only the supplied IDs.” If an empty collection means “do not filter by ID,” omit the `IN` predicate when building the query. Those are two different semantics.

### NULL in IN/NOT IN

`NOT IN` has a SQL three-valued logic trap when the list contains `NULL`. Non-matching rows can still be filtered out because the condition evaluates to UNKNOWN. Do not allow null values into an exclusion list without explicit semantics; in many existence checks, `NOT EXISTS` is better.

### Very Large Lists

Each DBMS has different limits and costs for the number of bind parameters or SQL statement size. For tens or hundreds of thousands of IDs, consider temp tables, table-valued parameters, bulk loading plus JOIN, or controlled batching. Do not assume an enormous `IN` list is always optimal.

## 12. Numeric Types: Integer, Long, BigDecimal, and Aggregates

Native SQL can return different numeric types depending on the JDBC driver:

~~~java
Object raw = entityManager.createNativeQuery(
    "SELECT COUNT(*) FROM book"
).getSingleResult();

long count = ((Number) raw).longValue();
~~~

Casting through `Number` is usually more flexible than hard-casting to `Long` when no scalar mapping is declared. Watch conversions and ranges: `longValue()` can drop fractional parts or overflow if the data does not fit; for `COUNT`, an integer value is normally expected.

For currency:

~~~java
query.setParameter(
    "minPrice",
    new BigDecimal("125000.00")
);
~~~

Do not bind prices as `double` when the domain requires decimal precision. `NUMERIC(15,2)` paired with `BigDecimal` is usually more appropriate for money.

### COUNT with GROUP BY

~~~sql
SELECT status, COUNT(*) AS total
FROM book
GROUP BY status
ORDER BY status
~~~

Multi-column results are normally `Object[]`, where `total` may have different numeric types depending on mapping/driver. Convert deliberately or declare an explicit scalar type with Hibernate APIs.

## 13. Hibernate-Specific: addScalar() to Declare Result Types

Hibernate provides `NativeQuery.addScalar()` to describe scalar columns:

~~~java
Session session = entityManager.unwrap(Session.class);

NativeQuery<Long> query = session.createNativeQuery(
    "SELECT COUNT(*) AS total FROM book",
    Long.class
);

query.addScalar("total", Long.class);

Long total = query.getSingleResult();
~~~

Depending on the Hibernate version/API overload, `resultClass` may not be needed when using `addScalar`. The example illustrates a query returning one column aliased `total` expected as `Long`. If using Hibernate 5 or another API version, use the corresponding `NativeQuery` overload.

Benefits include:

- Controlling the Java type of scalar columns.
- Avoiding unnecessary type inference from JDBC metadata.
- Clarifying the query's result aliases/structure.

With multiple scalar columns:

~~~java
NativeQuery<?> query = session.createNativeQuery(
    """
    SELECT b.id AS book_id, b.book_title AS title
    FROM book b
    WHERE b.status = :status
    """
);

query.addScalar("book_id", Long.class);
query.addScalar("title", String.class);
query.setParameter("status", "PUBLISHED");

List<?> rows = query.getResultList();
~~~

Scalar order and result shape must be handled per the mapping/version in use. If an explicit DTO type is needed, use a result set mapping or transformer.

## 14. Binding Booleans and Enums: Understand the Physical Column

Native SQL operates on database representations and does not always know entity field mappings automatically.

For a `status VARCHAR` column storing enum names:

~~~java
query.setParameter("status", BookStatus.PUBLISHED.name());
~~~

If you bind `BookStatus.PUBLISHED` directly, Hibernate may infer the Java type/enum binding contextually, but native SQL does not always have entity attribute metadata to determine the SQL representation as HQL does. Therefore, for native queries, bind the schema-matching representation (such as the enum name) or supply an explicit Hibernate/JDBC type if needed.

For booleans, the DB may store a real `BOOLEAN`, 0/1 numbers, characters, or another representation depending on DBMS/mapping. Do not assume Java `true` is always `1` in the database.

If a SQL query relies on a mapping converter like `AttributeConverter`, verify whether native scalar parameters apply the converter; do not assume Hibernate applies converters when the SQL does not reference an attribute path with type metadata.

## 15. Binding Dates/Times, Timezones, and JDBC Types

Native SQL example:

~~~sql
SELECT b.*
FROM book b
WHERE b.published_at >= :fromTime
  AND b.published_at < :toTime
ORDER BY b.published_at
~~~

With Hibernate 6 and `java.time` types, you can bind:

~~~java
query.setParameter(
    "fromTime",
    LocalDateTime.of(2026, 1, 1, 0, 0)
);
query.setParameter(
    "toTime",
    LocalDateTime.of(2026, 2, 1, 0, 0)
);
~~~

Distinguish clearly:

- `LocalDate` represents a date without time.
- `LocalDateTime` contains no timezone/offset.
- `Instant` represents a point on the timeline.
- `OffsetDateTime` includes an offset.
- `TIMESTAMP` and `TIMESTAMP WITH TIME ZONE` columns have different semantics across DBMSs.

Native queries do not automatically fix mismatches if the application uses one timezone while the DB stores data in another. UTC/zone storage conventions and bound types must be consistent.

If the driver/provider cannot infer a parameter's type, use a type-aware binding overload or convert to the corresponding JDBC type per the API in use. Avoid passing datetimes as text strings and relying on implicit SQL casts.

## 16. Binding NULL: Why Is Explicit Typing Sometimes Required?

A commonly seen optional filter:

~~~sql
WHERE (:isbn IS NULL OR b.isbn = :isbn)
~~~

This is convenient, but **not always portable in native SQL**: some DBs/drivers struggle to infer a type for a NULL placeholder without type metadata. PostgreSQL, for instance, may report that it cannot determine the data type of a parameter in certain expressions.

Practical solutions:

1. If the filter is present, add `b.isbn = :isbn` and bind the string.
2. If absent, omit the predicate from the SQL.
3. If NULL must be bound, use type binding suited to the API/dialect or an appropriate SQL `CAST`.

Dynamic predicate example:

~~~java
StringBuilder sql = new StringBuilder(
    "SELECT b.* FROM book b WHERE 1 = 1"
);

if (isbn != null) {
    sql.append(" AND b.isbn = :isbn");
}

sql.append(" ORDER BY b.id");

Query query = entityManager.createNativeQuery(sql.toString(), Book.class);

if (isbn != null) {
    query.setParameter("isbn", isbn);
}
~~~

Adding/omitting predicates in source code is safe as long as you concatenate only **fixed** application-defined SQL strings and never insert raw user input.

## 17. Creating Native Queries That Return Managed Entities

You can instruct Hibernate/JPA to map SQL rows into `Book` entities:

~~~java
Query query = entityManager.createNativeQuery(
    """
    SELECT b.*
    FROM book b
    WHERE b.status = :status
    ORDER BY b.id
    """,
    Book.class
);

query.setParameter("status", "PUBLISHED");

List<?> raw = query.getResultList();

for (Object item : raw) {
    Book book = (Book) item;
    // book is the result entity mapped by Hibernate.
}
~~~

If you need the Hibernate typed API:

~~~java
Session session = entityManager.unwrap(Session.class);

NativeQuery<Book> query = session.createNativeQuery(
    """
    SELECT b.*
    FROM book b
    WHERE b.status = :status
    ORDER BY b.id
    """,
    Book.class
);

query.setParameter("status", "PUBLISHED");

List<Book> books = query.getResultList();
~~~

**Important:** Entity mapping requires the columns Hibernate needs to hydrate the entity, especially the **primary key**, discriminator (for inheritance), and columns required for entity/subclass mappings. `SELECT b.*` is often a starting choice when one table holds the needed entity columns. For complex entities, secondary tables, formulas, inheritance, or multi-table mappings, you must verify sufficient columns/aliases for Hibernate.

### Managed or Detached?

Within an active persistence context, a native query returning entities via ORM mapping normally returns **managed entities** (unless configured otherwise via query/EM settings). Hibernate still applies the identity map: the same entity key in a persistence context references the same managed instance.

This does **not** mean all associations are automatically fetched; lazy loading and fetch plans still depend on the mapping and query configuration.

## 18. Do Not Select Missing Columns When Mapping Entities

Error-prone example:

~~~java
entityManager.createNativeQuery(
    "SELECT id, book_title FROM book",
    Book.class
);
~~~

If `Book` has persistent properties like `price`, `status`, or FKs that Hibernate needs to hydrate, omitting columns can cause column-not-found errors, incomplete state, or mapping/provider-dependent behavior.

If you only need ID and title, use a **scalar/DTO projection**:

~~~java
List<?> rows = entityManager.createNativeQuery(
    "SELECT id, book_title FROM book"
).getResultList();
~~~

Do not force a few-column row into a full entity when the entity mapping requires more columns.

## 19. JOINs and Native Entity Result Mapping

Native SQL can JOIN to filter:

~~~java
NativeQuery<Book> query = session.createNativeQuery(
    """
    SELECT b.*
    FROM book b
    JOIN author a ON a.id = b.author_id
    WHERE a.full_name LIKE :pattern
    ORDER BY b.id
    """,
    Book.class
);

query.setParameter("pattern", "Nguyen%");
List<Book> books = query.getResultList();
~~~

`SELECT b.*` avoids alias collisions when both tables share `id`, `created_at`, or identical column names. This query **does not automatically mean fetch-joining the `Author` association** like `JOIN FETCH` in HQL. It joins to filter SQL rows and maps `b.*` into `Book`.

With one-to-many relationships, JOINs can multiply SQL rows and produce duplicate root entities. If the goal is simply checking child existence, `EXISTS` is usually clearer. If multiple entities must be mapped per row, use `@SqlResultSetMapping` or an appropriate Hibernate-specific API.

## 20. Mapping Results to DTOs with @SqlResultSetMapping

When a query aggregates multiple columns and you want a strongly typed DTO:

~~~java
public record BookSummary(
    Long id,
    String title,
    Long reviewCount
) {}
~~~

Declare the result set mapping on a managed entity (for example, `Book`):

~~~java
@SqlResultSetMapping(
    name = "BookSummaryMapping",
    classes = @ConstructorResult(
        targetClass = BookSummary.class,
        columns = {
            @ColumnResult(name = "book_id", type = Long.class),
            @ColumnResult(name = "title", type = String.class),
            @ColumnResult(name = "review_count", type = Long.class)
        }
    )
)
@Entity
@Table(name = "book")
public class Book {
    @Id
    private Long id;
    // Other properties...
}
~~~

SQL needs aliases matching the mapping:

~~~sql
SELECT
    b.id AS book_id,
    b.book_title AS title,
    COUNT(r.id) AS review_count
FROM book b
LEFT JOIN review r ON r.book_id = b.id
GROUP BY b.id, b.book_title
ORDER BY b.id
~~~

Execution:

~~~java
Query query = entityManager.createNativeQuery(
    """
    SELECT
        b.id AS book_id,
        b.book_title AS title,
        COUNT(r.id) AS review_count
    FROM book b
    LEFT JOIN review r ON r.book_id = b.id
    GROUP BY b.id, b.book_title
    ORDER BY b.id
    """,
    "BookSummaryMapping"
);

List<?> rows = query.getResultList();

for (Object row : rows) {
    BookSummary summary = (BookSummary) row;
}
~~~

Notes:

- The order and types of `@ColumnResult` must be compatible with the constructor/record canonical constructor.
- `@SqlResultSetMapping` is a JPA API, but conversion of `COUNT` to `Long` should be verified for your provider/dialect.
- SQL aliases must match `@ColumnResult(name=...)`.
- DTO results are **not managed entities** and are not dirty-checked as entities.

## 21. Named Native Queries for Reusing SQL

JPA allows declaring `@NamedNativeQuery`:

~~~java
@NamedNativeQuery(
    name = "Book.findPublishedNative",
    query = """
        SELECT b.*
        FROM book b
        WHERE b.status = :status
        ORDER BY b.id
        """,
    resultClass = Book.class
)
@Entity
@Table(name = "book")
public class Book {
    @Id
    private Long id;
    // ...
}
~~~

Executing with Hibernate:

~~~java
List<?> books = entityManager.createNamedQuery(
    "Book.findPublishedNative"
)
.setParameter("status", "PUBLISHED")
.getResultList();
~~~

**Portability warning:** Named native SQL with `:status` is Hibernate-supported; another provider may support only positional markers. If the application might switch JPA providers, verify parameter syntax and result mappings.

Named native queries organize static queries, avoid duplicating SQL strings, and can have metadata checked by the provider at startup. They do not replace testing SQL against the actual dialect and schema.

## 22. Native Queries via the Hibernate Session API

When Hibernate-specific features are needed:

~~~java
Session session = entityManager.unwrap(Session.class);

NativeQuery<Book> query = session.createNativeQuery(
    "SELECT b.* FROM book b WHERE b.status = :status",
    Book.class
);

query.setParameter("status", "PUBLISHED");

List<Book> books = query.getResultList();
~~~

Common Hibernate-specific capabilities:

| API/Mechanism | Purpose |
|---|---|
| `Session.createNativeQuery(sql, Book.class)` | Create a native query with an entity result class. |
| `NativeQuery.addScalar(...)` | Explicitly describe scalar columns/Java types. |
| `NativeQuery.setParameterList(...)` | Bind a collection for an IN predicate. |
| `NativeQuery.addSynchronizedEntityClass(...)` | Declare entity query spaces for auto-flush and cache synchronization. |
| `NativeQuery.addSynchronizedQuerySpace(...)` | Declare SQL tables/query spaces affected by the query. |
| `Query.setTupleTransformer(...)` | Transform tuples into other objects per the appropriate Hibernate API. |

Method names/overloads can differ between Hibernate 5 and 6, especially for type mapping, transformers, and result mapping APIs. If the application wants to depend only on JPA, prefer `EntityManager` and `@SqlResultSetMapping` whenever they meet requirements.

## 23. Native INSERT, UPDATE, DELETE

Native DML typically uses `executeUpdate()`:

~~~java
int changed = entityManager.createNativeQuery(
    """
    UPDATE book
    SET unit_price = :newPrice
    WHERE id = :bookId
    """
)
.setParameter("newPrice", new BigDecimal("180000"))
.setParameter("bookId", 42L)
.executeUpdate();
~~~

Write operations must run inside a transaction:

~~~java
@Transactional
public int updateBookPrice(Long id, BigDecimal price) {
    return entityManager.createNativeQuery(
        """
        UPDATE book
        SET unit_price = :price
        WHERE id = :id
        """
    )
    .setParameter("price", price)
    .setParameter("id", id)
    .executeUpdate();
}
~~~

`@Transactional` here illustrates Spring transaction management. In an application-managed `EntityManager` environment, use `EntityTransaction.begin()/commit()` accordingly; in JTA, use container transactions.

### INSERT

~~~java
int inserted = entityManager.createNativeQuery(
    """
    INSERT INTO book (
        id, isbn, book_title, unit_price, status
    )
    VALUES (
        :id, :isbn, :title, :price, :status
    )
    """
)
.setParameter("id", 99L)
.setParameter("isbn", "978-1-0000-0000-1")
.setParameter("title", "Hibernate Native SQL")
.setParameter("price", new BigDecimal("150000"))
.setParameter("status", "DRAFT")
.executeUpdate();
~~~

The example uses an explicit ID to focus on binding. In a real application, you must follow DB ID generation, constraints, and schema rules. Do not manually insert IDs into identity columns if the schema forbids it.

### DELETE

~~~java
int deleted = entityManager.createNativeQuery(
    "DELETE FROM book WHERE id = :id"
)
.setParameter("id", 42L)
.executeUpdate();
~~~

Do not assume `executeUpdate()` always returns the exact count of affected entity objects. JDBC row counts depend on the statement/driver; cascade deletes via FKs/triggers are typically not counted as root rows directly affected by the DML statement.

## 24. SQL RETURNING, UPSERT, CTE: DB-Specific Features

PostgreSQL supports:

~~~sql
UPDATE book
SET unit_price = :price
WHERE id = :id
RETURNING id, unit_price
~~~

Because `RETURNING` yields a result set, calling `getResultList()` or a provider-specific mutation API must be compatible with your Hibernate version/dialect. Do not assume every database supports `RETURNING` or every JPA method handles it like a regular SELECT.

PostgreSQL UPSERT example:

~~~sql
INSERT INTO book (id, isbn, book_title, unit_price, status)
VALUES (:id, :isbn, :title, :price, :status)
ON CONFLICT (isbn)
DO UPDATE SET
    book_title = EXCLUDED.book_title,
    unit_price = EXCLUDED.unit_price
~~~

This example illustrates a database-specific feature; if code must support MySQL/SQL Server/Oracle as well, different SQL strategies are needed. Use native queries when the benefit of controlling DB features outweighs the cost of reduced portability.

## 25. Native DML Does Not Trigger Entity Lifecycle Callbacks

The statement:

~~~sql
UPDATE book SET unit_price = 180000 WHERE id = 42
~~~

is not equivalent to:

~~~java
Book book = entityManager.find(Book.class, 42L);
book.setPrice(new BigDecimal("180000"));
~~~

When modifying a managed entity, Hibernate dirty checking and entity lifecycle callbacks can run per mapping. Native UPDATE goes **straight through SQL**, does not call setters/domain methods, and does not automatically run `@PreUpdate` or entity listeners per row. Native DELETE also does not propagate JPA's `CascadeType.REMOVE` to individual entities.

If the DB has `ON DELETE CASCADE`, the database may still delete child rows via the FK action, but Java callbacks on children do not run due to DB cascades.

If an entity uses optimistic locking (`@Version`), native UPDATE does not automatically perform Hibernate's entity version check/increment. To protect against lost updates, you must explicitly add `WHERE version = :expectedVersion` and update the version consistently, or use the ORM lifecycle. Do not ignore the version column simply because you are using native SQL.

## 26. The Persistence Context Can Become Stale After Native DML

Suppose:

~~~java
Book book = entityManager.find(Book.class, 42L);

entityManager.createNativeQuery(
    "UPDATE book SET unit_price = :price WHERE id = :id"
)
.setParameter("price", new BigDecimal("250000"))
.setParameter("id", 42L)
.executeUpdate();

System.out.println(book.getPrice());
~~~

`book` may still hold the price **before** the native UPDATE, because SQL changed the DB row while Hibernate did not automatically synchronize managed entities already in the first-level cache.

Options:

- `entityManager.refresh(book)` to reload the state of an existing entity.
- `entityManager.detach(book)` if that instance no longer needs to be managed.
- `entityManager.clear()` to detach all managed entities (be careful with pending changes).
- End the transaction/`EntityManager` and open a new unit of work.

### Watch Out for Pending Changes

If there are unflushed modifications on managed entities before native SQL runs, execution ordering can produce unpredictable outcomes. You can call `entityManager.flush()` at an appropriate time before native DML while a transaction is active to send pending SQL to the DB; then run the native DML and decide on refresh/clear.

`clear()` does not flush automatically; it can discard unsent changes. Do not call `clear()` unconditionally in a service when multiple entities are being modified.

## 27. Auto-Flush and Synchronized Query Spaces

Native SQL is a text string; Hibernate cannot always infer the exact tables/query spaces involved, especially with complex SQL. Auto-flush behavior during native queries also depends on whether Hibernate is bootstrapped via `EntityManager` or `Session`, flush mode, Hibernate version, and query synchronization declarations.

With Hibernate APIs you can declare related entities/tables:

~~~java
NativeQuery<Book> query = session.createNativeQuery(
    "SELECT b.* FROM book b WHERE b.id = :id",
    Book.class
);

query.addSynchronizedEntityClass(Book.class);
query.setParameter("id", 42L);

Book result = query.getSingleResult();
~~~

Or query space:

~~~java
query.addSynchronizedQuerySpace("book");
~~~

Conceptual effects:

- Provides information about tables/entities accessed by the query.
- Helps Hibernate determine when pending changes need auto-flushing before the query.
- Supports query cache invalidation/synchronization when configured appropriately.

Do not treat query-space declarations as a guarantee that Hibernate will automatically update all managed objects after a native UPDATE. Auto-flushing **before** a query and refreshing the first-level cache **after** native DML are two separate things.

## 28. Second-Level Cache and Query Cache

Native UPDATE/DELETE bypasses the individual entity lifecycle. If Hibernate second-level cache is enabled, entity/collection cache entries may need to be invalidated/evicted via Hibernate mechanisms or manually, especially when SQL is executed by another service or external JDBC.

- For native SQL run through Hibernate, Hibernate may invalidate cache regions based on synchronized query spaces/configuration.
- If a query does not clearly declare affected tables, invalidation may be broad or not match application expectations, depending on version.
- For SQL executed **outside Hibernate**, the database does not know about Hibernate cache regions and does not notify applications automatically.
- The `EntityManager` first-level cache is distinct from the second-level cache; invalidating L2 does not automatically update objects already loaded in another persistence context.

When correctness depends on caching, test native DML with L1/L2/query caches enabled in a production-like configuration. Do not extrapolate cache synchronization from a toy example.

## 29. Paginating Native Queries

You can use the API instead of manually concatenating `LIMIT`/`OFFSET`:

~~~java
List<?> rows = entityManager.createNativeQuery(
    """
    SELECT id, book_title, unit_price
    FROM book
    WHERE status = :status
    ORDER BY unit_price ASC, id ASC
    """
)
.setParameter("status", "PUBLISHED")
.setFirstResult(20)
.setMaxResults(10)
.getResultList();
~~~

Hibernate translates pagination into the DB dialect's syntax when supported. Certain complex native SQL queries or special statements may not support pagination rewriting; verify the generated SQL.

**Always have a deterministic ORDER BY** when paginating. `ORDER BY unit_price ASC` alone is insufficient when multiple books share the same price. Add `id` as a unique tie-breaker so the order is unambiguous.

### Offset and Keyset

For large lists, deep OFFSETs can be costly because rows must be skipped. Keyset pagination can use a predicate:

~~~sql
SELECT id, book_title, unit_price
FROM book
WHERE status = :status
  AND (
      unit_price > :lastPrice
      OR (unit_price = :lastPrice AND id > :lastId)
  )
ORDER BY unit_price ASC, id ASC
~~~

This case assumes `unit_price` is non-NULL and the cursor carries the price/ID of the last row on the previous page. If sort keys can be NULL or users change sort order while paging, design the cursor/predicate accordingly.

## 30. Native SQL with JOINs, Aggregates, and Subqueries

A reporting query often needs stronger SQL than a simple entity query:

~~~sql
SELECT
    a.id AS author_id,
    a.full_name AS author_name,
    COUNT(b.id) AS book_count,
    COALESCE(SUM(b.unit_price), 0) AS total_price
FROM author a
LEFT JOIN book b
    ON b.author_id = a.id
   AND b.status = :status
GROUP BY a.id, a.full_name
HAVING COUNT(b.id) >= :minimumBooks
ORDER BY book_count DESC, a.id ASC
~~~

The condition `b.status = :status` is placed in `ON` so authors without matching books are preserved before `HAVING` is applied. Moving that condition to `WHERE` would turn the `LEFT JOIN` into a filter excluding authors without matching books.

For reports, DTO/scalar result mapping is usually more appropriate than mapping aggregated rows to an entity. In particular, `COUNT`/`SUM` have JDBC type and null semantics that need explicit handling.

## 31. PostgreSQL Casts and Colons in SQL

Some databases have special syntax such as PostgreSQL casts:

~~~sql
SELECT :value::date
~~~

Hibernate's native named-parameter parser also uses `:`; depending on version/parser, `::` adjacent to a parameter can confuse parsing. A clearer alternative:

~~~sql
SELECT CAST(:value AS DATE)
~~~

Similarly, some PostgreSQL JSON/array operators use `?`, `?|` or `?&`, which can conflict with how parsers detect positional placeholders. If a query uses DB-specific operators, check the Hibernate dialect/parser and consider supported equivalent SQL functions.

Do not blindly escape colons or question marks using an unverified general rule; escaping/parser techniques vary by Hibernate version and dialect.

## 32. Native SQL and Converters, UUID, JSON, LOB

In HQL, Hibernate has entity attribute metadata to infer JDBC mappings. With native SQL:

- UUIDs may be stored as `uuid`, `binary(16)`, `char(36)`, or another type.
- JSON may be `jsonb`, `json`, CLOB/VARCHAR, or a custom type.
- Enums may be strings, integers, or native DB enums.
- LOBs may require stream/driver-specific binding.
- `AttributeConverter` may not be applied automatically to parameters of a scalar native SQL query not tied to an attribute mapping.

If `setParameter("value", object)` fails type inference, select the appropriate Hibernate/JDBC type or convert to the schema-expected representation. Do not fix it by calling `toString()` on everything, which can lose format, timezone, or corrupt byte arrays.

Native result mapping for JSON/custom columns should also be tested against the corresponding Hibernate APIs; sometimes returning scalar `String`/`PGobject` or using an entity attribute mapping with an appropriate custom type is best.

## 33. Native Queries in Spring Data JPA

Spring Data JPA enables:

~~~java
public interface BookRepository extends JpaRepository<Book, Long> {

    @Query(
        value = """
            SELECT b.*
            FROM book b
            WHERE b.status = :status
            ORDER BY b.id
            """,
        nativeQuery = true
    )
    List<Book> findByStatusNative(@Param("status") String status);
}
~~~

Here `nativeQuery = true` specifies raw SQL; the query uses physical tables/columns. Named parameters in Spring Data repositories are bound via Spring Data/Hibernate integration; portability still depends on the provider.

Native DML:

~~~java
@Modifying
@Query(
    value = """
        UPDATE book
        SET unit_price = :price
        WHERE id = :id
        """,
    nativeQuery = true
)
int updatePriceNative(
    @Param("id") Long id,
    @Param("price") BigDecimal price
);
~~~

Call repository mutation methods inside an appropriate transaction. `@Modifying` marks it as a modifying query, but does not cause entity callbacks or dirty checking to run per row. If the persistence context already holds the corresponding `Book`, stale state still occurs; Spring Data offers flush/clear options on modifying queries, though you must understand pending changes before enabling them.

## 34. Transactions, Isolation, and Locking

Native queries do not create transaction boundaries automatically. SELECTs may run inside or outside a transaction depending on the framework; UPDATE/DELETE/INSERT generally require an active transaction.

Example:

~~~java
@Transactional
public void increasePrice(Long id, BigDecimal increment) {
    entityManager.createNativeQuery(
        """
        UPDATE book
        SET unit_price = unit_price + :increment
        WHERE id = :id
        """
    )
    .setParameter("increment", increment)
    .setParameter("id", id)
    .executeUpdate();
}
~~~

Adding to price directly in the DB avoids a Java read-modify-write for a single column, but does not solve all business rules and concurrency needs on its own. If price limits or version checks are needed, add appropriate WHERE predicates or use optimistic locking.

`SELECT ... FOR UPDATE` is SQL row-locking syntax across many DBs, though details, permissions, isolation, and behavior with JOINs/subqueries vary. Use it only with a clear transaction strategy; do not hold long transactions waiting on remote HTTP calls.

## 35. Practice Pattern: Safe Dynamic Filters

Suppose an API accepts `status`, `minPrice`, `maxPrice`, and `keyword`. Instead of building SQL with many nullable parameters:

~~~sql
WHERE (:status IS NULL OR status = :status)
~~~

you can add conditions only when values are present:

~~~java
public List<?> searchNative(
        String status,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        String keyword,
        int limit) {

    StringBuilder sql = new StringBuilder("""
        SELECT b.id, b.book_title, b.unit_price
        FROM book b
        WHERE 1 = 1
        """);

    if (status != null) {
        sql.append(" AND b.status = :status");
    }
    if (minPrice != null) {
        sql.append(" AND b.unit_price >= :minPrice");
    }
    if (maxPrice != null) {
        sql.append(" AND b.unit_price <= :maxPrice");
    }
    if (keyword != null && !keyword.isBlank()) {
        sql.append(" AND LOWER(b.book_title) LIKE :pattern ESCAPE '!'");
    }

    sql.append(" ORDER BY b.unit_price ASC, b.id ASC");

    Query q = entityManager.createNativeQuery(sql.toString());

    if (status != null) {
        q.setParameter("status", status);
    }
    if (minPrice != null) {
        q.setParameter("minPrice", minPrice);
    }
    if (maxPrice != null) {
        q.setParameter("maxPrice", maxPrice);
    }
    if (keyword != null && !keyword.isBlank()) {
        q.setParameter(
            "pattern",
            containsLiteralPattern(keyword.toLowerCase(Locale.ROOT))
        );
    }

    return q
        .setMaxResults(Math.max(1, Math.min(limit, 100)))
        .getResultList();
}
~~~

`containsLiteralPattern` was defined in the LIKE/ESCAPE section. Here every SQL fragment appended to the query is a **developer-controlled constant**, while user values are always bound. The query includes an ORDER BY with a tie-breaker, caps the result count, and omits predicates when filters are null.

In real applications, keyword normalization must account for database locale/collation. `Locale.ROOT` is only a Java-side normalization convention; DB case/accent matching logic may not be strictly equivalent.

## 36. Mapping with JPA and Hibernate: Which Should You Choose?

| Desired Result | Usually Chosen API |
|---|---|
| Single scalar value like COUNT | `EntityManager.createNativeQuery(sql)` + `Number`, or Hibernate `addScalar`. |
| Few columns without entity lifecycle | `Object[]` for short demos; `@SqlResultSetMapping`/DTO for larger codebases. |
| Full entity | `createNativeQuery(sql, Book.class)`; ensure all required columns are selected. |
| Typed entity result with Hibernate | `Session.createNativeQuery(sql, Book.class)`. |
| Binding a collection for IN | Hibernate `NativeQuery.setParameterList`. |
| Reusable named SQL | `@NamedNativeQuery` and named query APIs. |
| Native UPDATE/DELETE | `executeUpdate` inside a transaction; handle cache/context. |
| Highly DB-specific SQL features | Native SQL, with integration tests on the target DBMS. |

Prefer HQL/JPQL if the query can be expressed cleanly against the entity model, as it reduces coupling to the physical schema. Native SQL is appropriate when DBMS SQL features offer clear benefits or measured optimizations are required.

## 37. Common Errors and Troubleshooting

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `SQLGrammarException` / syntax error | Java field name used in native SQL, or syntax from another dialect. | Verify physical table/column names and run SQL on the real DB. |
| Named parameter not bound | Forgot `setParameter` or misspelled name. | Match placeholder names and bindings. |
| Could not determine parameter type | NULL/custom type missing type metadata. | Bind explicit type or add predicate only when value is present. |
| Column not found when mapping entity | SELECT missing columns/aliases Hibernate expects. | SELECT all required columns or switch to scalar/DTO. |
| `ClassCastException` | Wrong assumption about scalar type. | Check JDBC type, use `Number`/`addScalar`/result mapping. |
| Empty IN list error | Hibernate/DB handles empty collections differently. | Define semantics up front; omit/replace predicate. |
| Slow query | Function on column, missing index, huge IN, deep sort/offset. | Run EXPLAIN/ANALYZE and adjust schema/query. |
| Stale entity values after native UPDATE | Persistence context not synchronized. | `refresh`/`clear` within scope after handling pending changes. |
| Native DELETE does not invoke `@PreRemove` | Native DML bypasses entity lifecycle. | Use ORM remove if callbacks are needed, or design DB/outbox audit. |
| SQL injection on dynamic sort | Concatenating column name/direction from raw user input. | Allowlist identifiers and bind values. |
| Encoding/Unicode/collation mismatch | Driver, schema, or collation differs from expectations. | Check DB encoding, parameter binding, and test real data. |
| Query works on PostgreSQL but fails on MySQL | SQL contains `::`, `RETURNING`, `ON CONFLICT`, or vendor JSON syntax. | Isolate dialect-specific SQL or use portable features. |

## 38. Debugging SQL and Parameter Binding

When a native query returns unexpected results, check:

1. Actual SQL string after the application composes **fixed** fragments.
2. Table/column/alias names matching the deployed schema.
3. Named/positional placeholders and every `setParameter`.
4. Java types/SQL JDBC types and null handling.
5. Transactions, flush order, and isolation.
6. Entity result mapping, column counts/aliases/DTO constructors.
7. ORDER BY, LIMIT/OFFSET, and returned row counts.
8. Affected tables/query spaces and cache invalidation.
9. SQL execution plan with representative data.

With Hibernate 6 in Spring Boot, you can enable logging:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Logger names may differ across Hibernate versions. Bind logging can contain sensitive data; do not turn it on arbitrarily in production. Real execution metrics should be measured with database `EXPLAIN/ANALYZE` or proper monitoring tools rather than counting log lines.

## 39. Testing Native Queries Against the Target Database

Native SQL depends on schema and dialect, making integration tests especially important. With PostgreSQL in production, use a PostgreSQL test database (for example via Testcontainers), rather than relying solely on H2 emulation.

At minimum, test:

- Single-column and multi-column scalar SELECTs.
- Entity mappings with full primary key and attribute columns.
- DTO constructor mappings, especially `COUNT`, `SUM`, and aliases.
- Named/positional bindings, NULLs, and IN collections.
- `LIKE` with literal `%` and `_` characters.
- Enum, decimal, timestamp, and timezone columns.
- Deterministic ORDER BY, row limits, and pagination.
- Native UPDATE/DELETE with transaction rollback and persistence context behavior.
- DB-specific SQL features, casts, JSON/UUID if used.
- Cache behavior when L2 cache is enabled and across multiple persistence contexts.

### Example SELECT Result Test

~~~java
@Test
void nativeQueryFiltersByStatus() {
    List<?> rows = entityManager.createNativeQuery(
        """
        SELECT id
        FROM book
        WHERE status = :status
        ORDER BY id ASC
        """
    )
    .setParameter("status", "PUBLISHED")
    .getResultList();

    // Fixture data controls expected IDs.
    // assertEquals(...) per test framework.
}
~~~

Test with fixtures containing contrasting values: different statuses, non-contiguous IDs, NULLs, titles containing wildcards, and multiple rows sharing the same sort key. This uncovers queries that only pass accidentally on overly simple data.

## 40. Practice Exercises

1. Create a native query returning all published books priced above 100,000, sorted by price and ID.
2. Write one query using named parameters and an equivalent query using positional parameters.
3. Return a single `isbn` column, then return three columns (`id`/`title`/`price`) and read the results.
4. Use `createNativeQuery(sql, Book.class)` to fetch a list of managed `Book` entities.
5. Write a DTO for book counts per author using `@SqlResultSetMapping`.
6. Fetch books by a list of IDs using `NativeQuery.setParameterList`; define empty-list handling.
7. Search for titles containing literal `%` or `_` without treating them as wildcards.
8. Write a dynamic ORDER BY allowing only `title`, `price`, and `date`.
9. Write a native price UPDATE and observe a `Book` entity already loaded in the same persistence context.
10. Write an UPDATE with a version check to protect optimistic concurrency.
11. Execute a native DELETE in a transaction, then roll back and verify the row still exists.
12. Compare the SQL plan of a `LOWER(book_title)` condition against a direct predicate and corresponding index.
13. Test native queries containing PostgreSQL `CAST`, `RETURNING`, or `ON CONFLICT` against an actual PostgreSQL test database.
14. Enable bind parameter logging in a test environment and verify bound values have the expected types.

### Hint for the Version Check Exercise

~~~sql
UPDATE book
SET unit_price = :newPrice,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion
~~~

Assume the real schema has a `version` column and matching optimistic locking mapping. If `executeUpdate()` returns 0, the row may not exist or the version may have changed; the application must handle it as an optimistic concurrency conflict rather than assuming the update succeeded.

## 41. Pre-Production Checklist for Native Queries

**SQL and Schema**

- SQL uses exact physical table, column, and alias names.
- DB-specific syntax is used only when the system accepts dialect coupling.
- Query does not select unnecessary sensitive data or large columns.
- Indexes, JOIN cardinality, and execution plans are evaluated against workload.

**Parameters and Security**

- All user values are bound; raw values are never concatenated into SQL.
- Dynamic table/column/sort identifiers come from an allowlist.
- Literal `LIKE` inputs escape wildcards.
- Null/empty collections and type bindings have clear semantics.
- Appropriate row limits, query limits, and pagination are enforced.

**Results and Lifecycle**

- Scalar/DTO/entity mapping is explicitly defined.
- Entity results include all required columns and primary key.
- Native DML runs inside an appropriate transaction.
- Persistence context is refreshed/cleared/detached when needed.
- Optimistic locking, callbacks, and cache invalidation are not overlooked.
- Non-ORM delete paths and foreign key constraints are accounted for.

**Testing**

- Tested against a database dialect matching production.
- Tested with NULLs, Unicode, enums, decimals, dates/times, and empty lists.
- Tested deterministic ordering and pagination.
- Tested rollback, stale entities, and concurrency where critical.
- Bind parameter logging does not expose sensitive data.

## 42. Summary

~~~mermaid
flowchart TD
    A["Need to query data"] --> B{"Can HQL/JPQL express it?"}
    B -- "Yes" --> C["Prefer HQL/JPQL"]
    B -- "No / need DBMS SQL" --> D["Create native query"]
    D --> E["Choose EntityManager or Session"]
    E --> F["Define SQL with table/column names"]
    F --> G["Bind parameters safely"]
    G --> H{"What is the result?"}
    H -- "Scalar" --> I["Object / Number / addScalar"]
    H -- "Entity" --> J["Result class with full columns"]
    H -- "DTO" --> K["SqlResultSetMapping"]
    H -- "DML" --> L["executeUpdate in transaction"]
    I --> M["Test on target DB"]
    J --> M
    K --> M
    L --> N["Sync context/cache if needed"]
    N --> M
~~~

**Native queries** are a tool for running real SQL when you need syntax control or database-specific capabilities. The right sequence is **write SQL against the physical schema -> create query -> bind data via parameters -> choose appropriate result mapping -> execute in the needed transaction -> handle persistence context/cache -> test on a real DB**.

The most important takeaway is not memorizing `createNativeQuery()`, but distinguishing **value binding** from dynamic SQL identifiers, **scalar results** from **managed entities**, and **native DML** from **entity lifecycle operations**. Once those boundaries are clear, you can use native SQL flexibly while preserving safety, consistency, and maintainability in a Hibernate application.
