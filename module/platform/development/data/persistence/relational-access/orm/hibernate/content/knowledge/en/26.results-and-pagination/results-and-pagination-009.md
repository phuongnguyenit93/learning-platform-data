# Row Limits, JDBC Fetch Size, and Page Size Are Not the Same Concept

A Hibernate/JPA application may use three numbers side by side:

~~~java
query.setMaxResults(100);
hibernateQuery.setFetchSize(200);
PageRequest pageRequest = PageRequest.of(2, 20);
~~~

On the surface, all three relate to "how many rows are fetched", yet **they answer three different questions**:

- **Row limit** (*result limit*, typically `setMaxResults` or SQL `LIMIT`): at most **how many results** should the query return?
- **JDBC fetch size** (`Statement.setFetchSize` or Hibernate `Query.setFetchSize`): **how many rows is the driver hinted to retrieve per transfer batch** when reading a `ResultSet`?
- **Page size** (*page size*, such as `PageRequest.of(pageNumber, pageSize)`): **at most how many items should each page hold**, along with which page, which order, and whether a total record count is needed?

Confusing these three leads to predictable mistakes: assuming `setFetchSize(100)` returns only 100 results; assuming paginating 20 items means JDBC always fetches 20 rows per round trip; or combining a collection fetch join with `setMaxResults(20)` and discovering Hibernate loaded huge row counts before paginating in memory.

This lesson belongs to the **Results and Pagination** chapter of the *Data Persistence Relational Access ORM Hibernate* module. Examples use Java, Jakarta Persistence, Hibernate ORM, JDBC, Spring Data JPA, and illustrative PostgreSQL SQL. Driver behavior, SQL dialects, and certain APIs vary by version; those differences are noted where relevant.

## 1. Three-Layer Mental Model

Imagine a query matching 100,000 rows in a `products` table.

~~~text
                           DATABASE
                     100,000 matching rows
                                |
             +------------------+------------------+
             |                                     |
     Result limit / OFFSET                  Unbounded query
       (SQL LIMIT 40)                       (100,000 rows)
             |                                     |
       Logical result set                    Logical result set
        at most 40 rows                       100,000 rows
             |                                     |
             +---------------+---------------------+
                             |
                     JDBC ResultSet
                             |
                   fetchSize: hint
                e.g. 10, 50, or 200
              rows per read batch if driver
                supports corresponding mode
                             |
                  Java / Hibernate
                             |
             +---------------+---------------+
             |                               |
      getResultList()                  stream() / scroll()
       materialize list                 incremental handling
             |
          UI Page
       pageSize = 20
~~~

This is a **conceptual diagram**, not a guarantee that every driver always batches strictly by fetch size or that every limit is pushed to SQL in every scenario. In particular, collection fetch joins can cause Hibernate to apply limits in memory.

The three numbers act at different layers:

| Mechanism | Primary layer | Limits total query results? | Defines a page? |
| --- | --- | --- | --- |
| `setMaxResults(40)` | JPA/Hibernate query and usually SQL | Yes, at most 40 query results | Not alone; needs offset/sort for a page |
| SQL `LIMIT 40` | Database SQL | Yes, at most 40 SQL rows | Not alone; needs offset/cursor/sort |
| `Statement.setFetchSize(40)` | JDBC driver/`ResultSet` | **No** | **No** |
| Hibernate `Query.setFetchSize(40)` | Forwards hint to JDBC | **No** | **No** |
| `PageRequest.of(2, 20)` | Spring Data/API pagination | Yes, one page of at most 20 elements | Yes, page 2 with page size 20 |
| SQL `OFFSET 40 LIMIT 20` | Database | At most 20 SQL rows after offset | Represents an offset page with stable sort |

**Rule of thumb:** *Limit decides how many results; fetch size tunes how results are transported; page size decides how the application divides results into pages.*

## 2. Illustrative Data Model

Suppose a `products` table:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    category VARCHAR(60) NOT NULL,
    price NUMERIC(15, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX idx_products_created_id
    ON products(created_at DESC, id DESC);
~~~

Entity:

~~~java
@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private BigDecimal price;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public String getName() {
        return name;
    }
}
~~~

Examples assume standard imports from `jakarta.persistence`, `java.math`, and `java.time`. Additional fields, business constructors, and validation are outside this lesson's scope.

Suppose an unbounded query:

~~~jpql
select p
from Product p
where p.category = :category
order by p.createdAt desc, p.id desc
~~~

matches tens of thousands of products. Depending on the goal, we choose different result limits, fetch sizes, or pagination strategies.

## 3. Limiting Rows with JPA `setMaxResults`

Jakarta Persistence provides:

~~~java
TypedQuery<Product> query = em.createQuery(
    """
    select p from Product p
    where p.category = :category
    order by p.createdAt desc, p.id desc
    """,
    Product.class
);

List<Product> products = query
    .setParameter("category", "BOOK")
    .setMaxResults(100)
    .getResultList();
~~~

`setMaxResults(100)` asks the query to return **at most 100 results**. If only 37 products match, the list contains 37 elements. There is no guarantee that exactly 100 items appear.

Normally, Hibernate translates this limit into the database's limiting clause such as `LIMIT`, `FETCH FIRST`, or an equivalent construct. Illustrative SQL:

~~~sql
SELECT p.*
FROM products p
WHERE p.category = ?
ORDER BY p.created_at DESC, p.id DESC
LIMIT 100;
~~~

Exact SQL depends on the dialect. Hibernate is not required to emit literal `LIMIT 100` on every database.

### `setMaxResults` Does Not Decide Ordering

This is syntactically valid:

~~~java
query.setMaxResults(100);
~~~

Without `ORDER BY`, which 100 products come back depends on execution plans, indexes, data layout, or concurrent changes. There is no default order to rely on.

For business-facing limited results, define an explicit order:

~~~jpql
order by p.createdAt desc, p.id desc
~~~

ID serves as a tie-breaker making ordering deterministic when products share the same `createdAt`.

### Is `setMaxResults(100)` Tied to JDBC Fetch Size?

Not directly. It caps the query's result count. The driver might use fetch size 0, 50, or 500 per configuration while the result limit remains 100. A fetch size larger than the limit does not make the application return 500 results.

## 4. `setFirstResult`: Starting Position in the Result List

JPA supports offsetting the query result:

~~~java
List<Product> products = em.createQuery(
    """
    select p from Product p
    where p.category = :category
    order by p.createdAt desc, p.id desc
    """,
    Product.class
)
.setParameter("category", "BOOK")
.setFirstResult(40)
.setMaxResults(20)
.getResultList();
~~~

Meaning:

- `setFirstResult(40)`: skips the first 40 results in query order.
- `setMaxResults(20)`: returns at most the next 20 results.
- The first result position in JPA is **0-based**, not 1-based.

With a dialect supporting LIMIT/OFFSET:

~~~sql
SELECT p.*
FROM products p
WHERE p.category = ?
ORDER BY p.created_at DESC, p.id DESC
OFFSET 40 ROWS
FETCH NEXT 20 ROWS ONLY;
~~~

This is illustrative SQL; PostgreSQL also supports `LIMIT 20 OFFSET 40`.

The `firstResult + maxResults` pair is typically used to implement offset pagination.

## 5. Calculating Pages: Page Number vs. Page Size

Suppose the system displays 20 products per page, numbered starting at 0:

| Page number | Page size | Offset | 1-based result positions |
| ---: | ---: | ---: | --- |
| 0 | 20 | 0 | 1–20 |
| 1 | 20 | 20 | 21–40 |
| 2 | 20 | 40 | 41–60 |
| 3 | 20 | 60 | 61–80 |
| 4 | 20 | 80 | 81–100 |

Formula:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

For page number 2 and page size 20:

\[
\text{offset} = 2 \times 20 = 40
\]

Java:

~~~java
int pageNumber = 2;
int pageSize = 20;

int offset = Math.multiplyExact(pageNumber, pageSize);

List<Product> page = em.createQuery(
    "select p from Product p order by p.createdAt desc, p.id desc",
    Product.class
)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

`Math.multiplyExact` catches integer overflow when computing `offset` as an `int`. In real applications, validate non-negative `pageNumber`, positive `pageSize`, cap max size, and handle offsets exceeding JDBC/JPA API limits.

**Page size 20 is not fetch size 20.** It only specifies how many items a page requests.

## 6. Page Size in Spring Data JPA

Spring Data uses `Pageable` and `PageRequest` to express pagination requests:

~~~java
Pageable pageable = PageRequest.of(
    2,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
~~~

Meaning:

- Page index is 2, 0-based.
- Page size is 20.
- Sorted by `createdAt DESC`, then `id DESC`.
- Corresponding offset is 40.

Illustrative repository:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    Page<Product> findByCategory(
        String category,
        Pageable pageable
    );
}
~~~

Usage:

~~~java
Pageable pageable = PageRequest.of(
    2,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<Product> page =
    productRepository.findByCategory("BOOK", pageable);

List<Product> items = page.getContent();

int requestedPageSize = page.getSize();
int actualNumberOfElements = page.getNumberOfElements();
long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
boolean hasNext = page.hasNext();
~~~

Key distinctions:

- `page.getSize()` is the **requested page size**.
- `page.getNumberOfElements()` is the **actual number of items on this page**.
- `page.getTotalElements()` is the **total matching elements across the full query**, not the row count on this page.
- `page.getTotalPages()` is total pages given the current size.
- `page.getContent()` holds the entities/projections returned for this page.

If the final page has only 7 items left, `getSize()` can still be 20 while `getNumberOfElements()` is 7.

## 7. `Page`, `Slice`, and `List`: Paginated Return Types Differ

In Spring Data, repositories commonly return three pagination types.

| Return type | Data | Metadata | Count query |
| --- | --- | --- | --- |
| `Page<T>` | Page content | Page number, size, total elements/pages, `hasNext` | May require a total count query |
| `Slice<T>` | Page content | Whether a next page exists, no exact total | Usually avoids counting totals |
| `List<T>` with `Pageable` | List for requested range | No page metadata | Usually avoids counting totals |

Example:

~~~java
Page<Product> findByCategory(
    String category,
    Pageable pageable
);

Slice<Product> findByNameContaining(
    String keyword,
    Pageable pageable
);

List<Product> findByPriceGreaterThan(
    BigDecimal amount,
    Pageable pageable
);
~~~

These three illustrate repository method signatures; in real code, avoid conflicting names/signatures and configure Spring Data properly.

### Why Can `Page` Cost More Than `Slice`?

To learn the total row count, Spring Data may have to execute a count query:

~~~sql
SELECT COUNT(*)
FROM products
WHERE category = ?;
~~~

With large datasets and complex filters, counting can be quite expensive. Spring Data may optimize away the count when total can be inferred, so not every `Page` always issues exactly two queries.

`Slice` usually checks if a next page exists by requesting one element more than `pageSize`, i.e., `pageSize + 1`. When `pageSize = 20`, the infrastructure may request 21 results to compute `hasNext()`, returning at most 20 in `content`.

**The page size is still 20**, even though the internal query reads one extra row to check for a next page.

## 8. The Nature of JDBC Fetch Size

Standard JDBC defines:

~~~java
statement.setFetchSize(200);
~~~

`java.sql.Statement.setFetchSize(int)` merely gives **the JDBC driver a hint**: when more rows are needed for the `ResultSet`, consider fetching around 200 rows at a time.

It **does not** mean:

- `SELECT` at most 200 rows.
- Stop the `ResultSet` after reading 200 rows.
- Automatically split API responses into 200-item pages.
- Automatically append `LIMIT 200` to SQL.
- Guarantee exactly 200 rows arrive in each network packet.
- Cap memory usage to 200 entities.

JDBC leaves it to the driver whether to honor the hint. Some drivers use server-side cursor fetching; others pull the whole result set to the client before application code starts iterating.

### Fetch Size of 0

Per the JDBC API, `setFetchSize(0)` means ignore the hint and use the driver's default behavior. Never read it as "fetch 0 rows".

Example:

~~~java
statement.setFetchSize(0);
// Driver uses its default fetch policy.
~~~

Negative values violate the standard `Statement.setFetchSize` contract; a few drivers have extensions assigning special meaning to specific values for streaming, which are non-portable JDBC behavior.

### Factors Governed by the Driver

- Does it support server-side cursors?
- Does it require an active transaction?
- Must the `ResultSet` be forward-only?
- Must the `Statement` be a prepared statement?
- Does the connection use protocol/settings enabling cursors?
- Does the driver prefetch batches into a client buffer?
- Is the query compatible with cursor/streaming?
- What are row width, network latency, and buffer sizes?

Always verify against your **actual JDBC driver and database**, rather than assuming behavior just from seeing `setFetchSize(200)` in code.

## 9. Practical JDBC: Reading Many Rows with Fetch Size

Plain JDBC example:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         """
         SELECT id, sku, name
         FROM products
         ORDER BY id
         """
     )) {

    statement.setFetchSize(200);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            String sku = rs.getString("sku");
            String name = rs.getString("name");

            consumeProduct(id, sku, name);
        }
    }
}
~~~

Here `consumeProduct` processes one row without accumulating unbounded state. `setFetchSize(200)` does not cap how many times `rs.next()` loops.

If the query matches 100,000 rows and the driver fetches in blocks of 200, the loop still executes **100,000 times**. The driver simply makes multiple transfer batches to supply subsequent rows.

Because fetch size is only a hint, you cannot deduce exact round trips or buffer sizes by dividing 100,000 by 200.

### Why Is Fetch Size Associated with Streaming?

When scanning many rows, a sensible fetch size helps the driver avoid materializing the entire result set on the client at once. However, **streaming only saves memory if reading code, transactions, and the persistence context do not accumulate everything either**.

If the loop pushes every object into an unbounded `ArrayList`, cursor memory savings vanish at the application layer.

## 10. PostgreSQL JDBC: Fetch Size Requires Conditions to Open a Cursor

With the PostgreSQL JDBC driver (*pgJDBC*), incremental cursor fetching has crucial prerequisites:

- The connection must be inside a suitable transaction, usually with **auto-commit disabled**.
- The `Statement`/`ResultSet` must allow forward-only traversal.
- The query must be cursor-compatible—not multiple statements chained in one call.
- Fetch size must be positive for the driver to consider cursor fetching.
- The driver can fall back to fetching the entire result set if cursor conditions are unmet.

Plain JDBC example where the application **manages its own transaction**:

~~~java
try (Connection connection = dataSource.getConnection()) {
    boolean oldAutoCommit = connection.getAutoCommit();

    try {
        connection.setAutoCommit(false);

        try (PreparedStatement statement =
                 connection.prepareStatement(
                     """
                     SELECT id, sku, name
                     FROM products
                     ORDER BY id
                     """,
                     ResultSet.TYPE_FORWARD_ONLY,
                     ResultSet.CONCUR_READ_ONLY
                 )) {

            statement.setFetchSize(200);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    consumeProduct(
                        rs.getLong("id"),
                        rs.getString("sku"),
                        rs.getString("name")
                    );
                }
            }
        }

        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    } finally {
        connection.setAutoCommit(oldAutoCommit);
    }
}
~~~

This illustrates cursor fetching in plain JDBC with simplified connection state restoration. Production code must handle exceptions during rollback/cleanup with a full connection/transaction management policy.

**Never copy `connection.setAutoCommit(false)` into an already-managed Hibernate/Spring transaction.** With Hibernate `Session`, start transactions via `Session.beginTransaction()` or `@Transactional` and let Hibernate/Spring manage the JDBC connection.

### Why Does Auto-Commit Matter?

In PostgreSQL, cursors are scoped to database transactions. If auto-commit closes the transaction immediately when the statement executes, no server-side cursor survives for subsequent block fetches. Thus, setting fetch size without a proper transaction usually **fails to trigger cursor fetching**.

## 11. MySQL Connector/J: Fetch Size Depends on Driver Configuration

MySQL Connector/J has its own streaming and cursor mechanisms. For **cursor-based fetching**, the driver may require:

- `useCursorFetch=true`.
- A positive fetch size on the statement, or a configured default fetch size.
- Server-side prepared statements per Connector/J rules; the driver may enable required mechanisms when cursor fetching is active.
- Exact behavior matching your Connector/J and server version.

Illustrative connection configuration:

~~~properties
jdbc:mysql://localhost:3306/shop?useCursorFetch=true
~~~

Then:

~~~java
try (PreparedStatement statement = connection.prepareStatement(
         "SELECT id, name FROM products"
     )) {

    statement.setFetchSize(200);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Process each row.
        }
    }
}
~~~

Never assume `setFetchSize(200)` alone suffices across all MySQL setups. Connector/J also has row-by-row streaming modes and special fetch-size value extensions that are **non-standard JDBC behavior**, so consult documentation for your exact driver version instead of copying "tricks" from other projects.

### Do Not Assume One Rule Fits Every JDBC Driver

| Driver / Database | What to verify |
| --- | --- |
| PostgreSQL JDBC | Non-auto-commit transaction, forward-only cursor, positive fetch size |
| MySQL Connector/J | Cursor/streaming settings, prepared statements, driver version |
| Oracle JDBC | Row prefetch/fetch size and driver buffering |
| SQL Server JDBC | Buffering/streaming behavior, response buffering, cursor support |
| Other drivers | Specific driver contract for `setFetchSize` |

Exact names and capabilities can change across versions; treat this table as a design checklist, not a claim that every driver works identically.

## 12. Hibernate `setFetchSize` Is a Hint Forwarded to JDBC

Hibernate provides a query API method:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        SelectionQuery<Product> query =
            session.createSelectionQuery(
                """
                select p from Product p
                where p.category = :category
                order by p.id
                """,
                Product.class
            );

        query.setParameter("category", "BOOK");
        query.setFetchSize(200);

        List<Product> products = query.getResultList();

        processProducts(products);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

`org.hibernate.query.SelectionQuery.setFetchSize(200)` passes a **JDBC fetch size hint** down to the statement Hibernate executes. It **does not replace** `setMaxResults`.

Most Hibernate 6.x examples use `SelectionQuery` or `org.hibernate.query.Query`; exact APIs differ across versions. In newer releases, prefer the selection-query API published by the provider.

### Limit and Fetch Size on the Same Query

~~~java
SelectionQuery<Product> query =
    session.createSelectionQuery(
        """
        select p from Product p
        where p.category = :category
        order by p.createdAt desc, p.id desc
        """,
        Product.class
    );

query.setParameter("category", "BOOK");
query.setFirstResult(40);
query.setMaxResults(20);
query.setFetchSize(200);

List<Product> result = query.getResultList();
~~~

For standard root pagination:

- Offset = 40.
- At most 20 results returned in the list.
- JDBC driver receives fetch size hint 200.
- Hint 200 **does not expand** the result size to 200.
- The driver may ignore the hint if conditions do not fit.
- When final SQL has `LIMIT 20`, the database does not fetch 200 rows for that page merely because fetch size is 200.

**Setting fetch size larger than the result limit rarely provides clear benefits** for small pages. Tune based on workload instead of applying one constant everywhere.

## 13. Standard JPA Lacks `Query.setFetchSize`

Standard Jakarta Persistence provides:

~~~java
TypedQuery<Product> query = em.createQuery(
    "select p from Product p order by p.id",
    Product.class
);

query.setFirstResult(40);
query.setMaxResults(20);
~~~

However, `jakarta.persistence.Query` does not define `setFetchSize` as Hibernate's query API does.

When Hibernate is the provider, you can unwrap the query:

~~~java
TypedQuery<Product> jpaQuery = em.createQuery(
    "select p from Product p order by p.id",
    Product.class
);

org.hibernate.query.Query<?> hibernateQuery =
    jpaQuery.unwrap(org.hibernate.query.Query.class);

hibernateQuery.setFetchSize(200);
jpaQuery.setMaxResults(20);

List<Product> result = jpaQuery.getResultList();
~~~

This uses Hibernate's query interface and requires a version supporting `setFetchSize`. `unwrap` is provider-dependent and not portable to EclipseLink or other providers.

### Using a Query Hint

Hibernate also supports a hint:

~~~java
List<Product> result = em.createQuery(
    "select p from Product p order by p.id",
    Product.class
)
.setHint("org.hibernate.fetchSize", 200)
.setMaxResults(20)
.getResultList();
~~~

`org.hibernate.fetchSize` is **Hibernate-specific**, not a standard JPA hint. Confirm against your actual Hibernate version.

### Setting a Default Fetch Size

Hibernate offers a global setting:

~~~properties
hibernate.jdbc.fetch_size=200
~~~

This sets the default JDBC statement fetch size hint for Hibernate-managed queries; it is neither a row limit nor a default API page size.

Note that property names, defaults, and applicability can vary across versions/configurations; test driver behavior whenever cursor fetching is needed.

## 14. Can `setMaxResults` and `setFetchSize` Be Used Together?

Yes. Their semantics are independent.

Example:

~~~java
query.setMaxResults(1000);
query.setFetchSize(100);
~~~

Fitting scenario: a report needs at most 1,000 rows, and the driver supports fetching in 100-row blocks to reduce peak buffering.

Another case:

~~~java
query.setMaxResults(20);
query.setFetchSize(1000);
~~~

Syntactically valid, yet fetch size 1000 normally adds no value when the result set has at most 20 rows. The driver will not fetch an extra 980 rows outside the result limit.

Conversely:

~~~java
query.setFetchSize(10);
~~~

does not impose a total cap of 10 rows. If the query matches 1,000,000 rows and code calls `getResultList()`, the application can still load 1,000,000 elements into a list.

## 15. `getResultList()` Can Exhaust Memory Despite a Small Fetch Size

A dangerous misconception:

~~~java
List<Product> products = session.createSelectionQuery(
    "select p from Product p",
    Product.class
)
.setFetchSize(100)
.getResultList();
~~~

If the query returns 500,000 `Product`s, Hibernate still materializes **500,000 elements** into the Java `List`. For managed entities, the persistence context also holds state, snapshots, and associations/proxies per mapping.

`fetchSize(100)` does not limit how many entities live in the persistence context.

### Where Memory Can Be Consumed

1. **Database server:** cursors, sorts, hash tables, execution state.
2. **JDBC driver:** buffering fetched rows.
3. **Hibernate:** entity materialization, identifiers, snapshots, collection state.
4. **Java application:** `List`, DTOs, maps, caches, or accumulated objects.
5. **JSON/API layer:** response payload built prior to sending.

Shrinking driver fetch buffers does not automatically reduce memory in other layers.

### When to Use `getResultList()`?

Appropriate when the result set is reasonably bounded and needed in memory at once. Unsuitable for scanning millions of entities if you only transform and discard each row.

## 16. Streaming/Scrolling: Combining Fetch Size and Incremental Iteration

For large datasets, Hibernate provides incremental processing APIs such as `stream()` or `scroll()` depending on version.

Hibernate 6.x example:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        SelectionQuery<Product> query =
            session.createSelectionQuery(
                "select p from Product p order by p.id",
                Product.class
            );

        query.setFetchSize(200);
        query.setReadOnly(true);

        try (ScrollableResults<Product> rows =
                 query.scroll(ScrollMode.FORWARD_ONLY)) {

            while (rows.next()) {
                Product product = rows.get();

                exportProduct(product);

                session.detach(product);
            }
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

Import `org.hibernate.ScrollMode`, `org.hibernate.ScrollableResults`, and `org.hibernate.query.SelectionQuery` per your version. In Hibernate 5, `ScrollableResults` differs in return types; this example targets Hibernate 6.x.

Here:

- `setFetchSize(200)` supplies the JDBC hint.
- `scroll(FORWARD_ONLY)` enables incremental processing.
- `setReadOnly(true)` reduces dirty-checking/snapshot overhead for newly loaded entities when supported.
- `session.detach(product)` stops managed entities from accumulating when no longer needed.
- `try-with-resources` closes the scroll cursor before the transaction ends.

**Never assume `setFetchSize` alone turns `getResultList()` into streaming.** You must choose an incremental consumption API.

### Should You Call `session.clear()` in Batches?

Some jobs flush/clear in batches when processing many entities. Remember `clear()` detaches **all** managed entities and discards unflushed edits. When using an active scroll cursor, verify provider lifecycle semantics before calling `clear()` mid-iteration.

For pure read/transform tasks, DTO projections plus incremental consumption are usually simpler than entities + `detach`. For batch writes, design transaction boundaries and flush/clear deliberately.

## 17. `Stream<T>` Does Not Solve Everything Automatically Either

Some Hibernate/JPA APIs support:

~~~java
try (Stream<Product> stream =
         query.getResultStream()) {

    stream.forEach(product -> {
        exportProduct(product);
    });
}
~~~

Streaming APIs can hold JDBC resources open across the stream's lifetime. In Hibernate, `stream()` can leverage cursor scrolling underneath depending on query implementation. However, **never assume**:

- Every JPA provider streams from the DB instead of materializing.
- `stream()` detaches entities automatically.
- Cursors do not need active transactions.
- Streams are safe to use after closing the `Session`.
- Streams can run in parallel over the same `Session`/connection.

Close `Stream`s in the proper scope, avoid slow network I/O inside loops that hold connections open too long, and never pass a Hibernate `Session` or `ResultSet` across unmanaged threads.

## 18. Pagination and Streaming Serve Different Goals

**Pagination** selects one bounded slice of results for a user, typically by page number or cursor.

**Streaming** continuously processes a large result set without materializing everything at once.

| Criterion | Pagination | Streaming |
| --- | --- | --- |
| Primary goal | Select one bounded page | Incrementally process many rows |
| Common uses | UI/API lists, search | Exports, batch reads, migrations |
| Parameters | Page number/size, offset, sort, or cursor | Fetch size, scroll/stream, lifecycle |
| Total rows across workflow | Often one page | Often huge |
| Transaction | Depends on query and isolation | Cursors may require an open transaction |
| Memory | Bounded by small page | Depends on driver and retained managed objects |
| Count query | May be needed for `Page` | Usually no total count needed |

Exporting 2 million records may fit cursor streaming. An API showing 20 results per page fits pagination. If an export must survive restarts and resume cleanly, keyset/chunk pagination often outperforms holding a cursor transaction open for hours.

## 19. Watch Out When Paginating with Collection JOIN FETCH

This is a critical exception to "`setMaxResults(20)` means the database returns 20 rows".

Mapping:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

Query:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    order by o.id
    """,
    PurchaseOrder.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
~~~

An `Order` can have many `OrderLine`s. The SQL `JOIN` multiplies rows:

| order_id | line_id |
| ---: | ---: |
| 1 | 10 |
| 1 | 11 |
| 1 | 12 |
| 2 | 13 |
| 3 | NULL |
| ... | ... |

If the database limited to 20 **joined SQL rows**, it could slice a collection mid-way, preventing Hibernate from returning complete root collections.

Therefore Hibernate may **omit the SQL limit on collection fetches and paginate root results in memory**. The query loads massive row counts even though the resulting Java list holds only 20 `PurchaseOrder`s.

### Fail-Fast Configuration

Hibernate provides:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

When enabled, Hibernate fails loudly instead of silently paginating collection fetches in memory. This is a great safeguard in dev/test and in production when preventing runaway queries.

This setting does not magically turn collection fetch joins into valid SQL pagination. **Redesign the query strategy.**

### Solution: Paginate Root IDs First

Step 1:

~~~java
List<Long> ids = em.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("status", OrderStatus.CONFIRMED)
.setFirstResult(40)
.setMaxResults(20)
.getResultList();
~~~

Step 2:

~~~java
List<PurchaseOrder> fetched;

if (ids.isEmpty()) {
    fetched = List.of();
} else {
    fetched = em.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        left join fetch o.lines
        where o.id in :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
}
~~~

`IN :ids` does not guarantee matching the initial ID page's order. If order matters to the API, reorder in Java by position in `ids` or apply an appropriate `ORDER BY`.

The two queries can observe different snapshots if transaction isolation permits mutations between them. When strong consistency is required, use suitable transaction/isolation settings or another strategy.

**Page size 20 means 20 root entities** in this design, not 20 joined collection rows.

## 20. Are SQL Row Limits and Entity Result Limits Always Identical?

No. For one-row-per-result scalar projections, `LIMIT 20` normally yields up to 20 result elements.

With collection `JOIN FETCH`, one root entity spans multiple SQL rows. With `DISTINCT`, aggregation, multiset/array aggregation, or grouping, the mapping between SQL rows and Java result objects is more subtle.

Example:

~~~jpql
select p.category, count(p)
from Product p
group by p.category
~~~

`setMaxResults(10)` limits **10 category groups in the query result**, not 10 `Product` entities.

So whenever discussing "row limits", ask **what is the result unit?** Root entity, DTO row, aggregate group, or raw SQL row? For ORM collection fetches, logical limits must also avoid slicing collections.

## 21. JDBC `setMaxRows` Is Yet Another Concept

JDBC `Statement` also offers:

~~~java
statement.setMaxRows(100);
~~~

`Statement.setMaxRows` asks JDBC to cap the maximum rows returned in the statement's `ResultSet`. It **differs** from `setFetchSize`:

~~~java
statement.setMaxRows(100);    // Limits JDBC ResultSet rows.
statement.setFetchSize(20);   // Hint to fetch in 20-row batches.
~~~

A statement can set both. Both `setMaxRows` and JPA `setMaxResults` cap results, yet operate at different API layers and push limits down to the server differently across drivers.

In Hibernate/JPA applications, prefer `setMaxResults` so Hibernate/dialect handles limits cleanly. You do not need to drop down to JDBC `Statement` just to call `setMaxRows`.

## 22. `FetchType.LAZY` Is Not JDBC Fetch Size

A common confusion caused by sharing the word "fetch":

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

`FetchType.LAZY` describes **when an association is loaded**.

~~~java
query.setFetchSize(200);
~~~

`setFetchSize(200)` describes **how many rows the JDBC driver is hinted to transfer when needing more `ResultSet` data**.

Two independent mechanisms:

| Mechanism | Question |
| --- | --- |
| `FetchType.LAZY` | When loading `Product`/`Order`, should the association load immediately? |
| `FetchType.EAGER` | Must the association be fetched as part of the fetch plan? |
| JPQL `JOIN FETCH` | Should this query load the joined association? |
| `@BatchSize(size = 20)` | In what batch sizes should Hibernate load lazy associations/proxies? |
| JDBC `setFetchSize(200)` | In what block sizes should the driver fetch `ResultSet` rows? |
| `PageRequest.of(0, 20)` | At most how many items does UI page 0 need? |

For example: a page has 20 orders, each needing a customer. Setting JDBC fetch size 20 does not cure N+1 if `customer` stays `LAZY` and is accessed individually. You need a fetch plan such as to-one `JOIN FETCH` or batch fetching. Conversely, `JOIN FETCH` eliminates N+1 without changing JDBC fetch size.

## 23. `@BatchSize` and JDBC Batch Size Differ from Fetch Size Too

Hibernate provides:

~~~java
@BatchSize(size = 32)
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
~~~

`@BatchSize` controls how Hibernate batches lazy associations/collections into fewer queries. It **does not** set how many rows the JDBC driver reads per round trip.

Meanwhile:

~~~properties
hibernate.jdbc.batch_size=50
~~~

controls **batching of `INSERT`/`UPDATE`/`DELETE` statements** in Hibernate. It is not a JDBC result-set fetch size either.

These three properties:

~~~properties
hibernate.jdbc.fetch_size=200
hibernate.jdbc.batch_size=50
hibernate.default_batch_fetch_size=32
~~~

are completely distinct:

| Setting | Layer | Purpose |
| --- | --- | --- |
| `hibernate.jdbc.fetch_size` | JDBC `SELECT` `ResultSet` | Hint for driver row fetch batch size |
| `hibernate.jdbc.batch_size` | JDBC DML batching | Groups multiple JDBC write statements |
| `hibernate.default_batch_fetch_size` | Hibernate association loading | Batches lazy entity/collection loading |

Never change one setting expecting it to fix every issue containing the word "batch" or "fetch".

## 24. Page Size and Data Payload Size Are Different Quantities

Two pages can both have 20 items yet wildly different network/memory footprints.

**Page A:** 20 DTOs, each containing only ID and name.

**Page B:** 20 `Product` entities, each with 10 fetched associations and a large collection.

Both have `pageSize = 20`, yet Page B can pull thousands of SQL rows and allocate huge object graphs.

Page size alone does not control:

- SQL row width.
- Number of loaded collection elements.
- JSON response byte size.
- JDBC round trips.
- Persistence context heap usage.
- Query or serialization latency.

Control those via query projections, thoughtful fetch plans, DB indexes, API page-size caps, and real measurement.

## 25. Too Small or Too Large Fetch Sizes Can Hurt

For drivers that genuinely fetch in blocks, fetch size trades off round trips against memory.

### Fetch Size Too Small

For instance, `fetchSize = 1` across 100,000 rows:

- May cause huge numbers of network requests for more rows.
- Per-round-trip latency compounds dramatically.
- CPU/network overhead rises.
- Per-block buffer memory is smaller.

### Fetch Size Too Large

For instance, `fetchSize = 50_000`:

- Driver may buffer huge volumes of rows.
- Peak memory rises, especially with wide rows or LOBs.
- Client may pull far more rows than used if breaking early.
- Yields no gain if DB/driver ignores the hint.
- Certain drivers impose limits or special cursor rules.

### Moderate Fetch Size

No single number is universally optimal. Many teams start measuring between a few dozen and a few hundred rows per block, tuning based on row width, latency, throughput, and driver behavior.

**The number 200 in examples is illustrative, not a universal tuning recommendation.**

## 26. Deep OFFSET Pagination Has Its Own Cost

Suppose an application wants page 20,000 with 20 items per page:

\[
\text{offset} = 20{,}000 \times 20 = 400{,}000
\]

SQL:

~~~sql
SELECT id, name, created_at
FROM products
ORDER BY created_at DESC, id DESC
OFFSET 400000
LIMIT 20;
~~~

The database may have to traverse vast amounts of data before isolating the 20 rows for the page, depending on execution plan and indexes.

Raising fetch size from 100 to 500 **does not eliminate the database cost of skipping 400,000 rows**. That is an offset pagination cost, not a `ResultSet` block-transfer issue.

For large feeds/histories with "load next" navigation, use **keyset pagination**.

## 27. Keyset Pagination: Fetching Next After Sort Keys

Suppose the sort order is:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Given a cursor from the last item of the previous page (`lastCreatedAt`, `lastId`), the next-page query is:

~~~sql
SELECT id, name, created_at
FROM products
WHERE created_at < :lastCreatedAt
   OR (
       created_at = :lastCreatedAt
       AND id < :lastId
   )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

This is seek pagination on two `DESC` sort keys. It requires a unique tie-breaker, matching indexes, and explicit `NULL` handling if sort columns are nullable.

Comparison:

| Offset pagination | Keyset pagination |
| --- | --- |
| Accesses page N by number | Accesses next slice by cursor |
| Requires huge offsets at deep pages | Avoids deep-offset row skipping |
| Easily supports "jump to page 100" | Fits "Next" / infinite scroll |
| Prone to page shifts on inserts/deletes | More stable by key, though still needs concurrency semantics |
| Needs stable `ORDER BY` | Needs compatible `ORDER BY` and seek predicate |

Keyset changes **how pages are selected**, not fetch size. Drivers can still use JDBC fetch size independently when reading the `ResultSet`.

## 28. Count Queries Do Not Control Fetch Size

A `Page<Product>` may execute both a data query and a count query:

~~~sql
SELECT id, sku, name, created_at
FROM products
WHERE category = ?
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
~~~

and:

~~~sql
SELECT COUNT(*)
FROM products
WHERE category = ?;
~~~

The count query normally returns one row containing a number, yet the database may scan large index/table ranges to compute it. A JDBC fetch size of 200 does not make the count query count only 200 rows.

Distinguish clearly between:

- **Database work** required to compute results.
- **Rows in the final `ResultSet`**.
- **Driver data transfer batches**.
- **Elements on the UI page**.

A query returning a single aggregate row can still be very expensive. Shrinking page size does not automatically make the count query cheaper if it still counts the entire filtered set.

## 29. Result Limits Are Not Limits on Database Work

Even when a query specifies:

~~~sql
SELECT *
FROM products
ORDER BY price DESC
LIMIT 10;
~~~

the database may have to inspect huge numbers of rows to sort and find the 10 priciest products if a matching index is missing.

`LIMIT` caps **returned** rows, not necessarily how many rows the engine reads from the table.

Similarly:

~~~sql
SELECT DISTINCT category
FROM products
LIMIT 10;
~~~

may need to scan many rows to locate 10 distinct categories depending on plan and indexes.

Never treat `setMaxResults` as a substitute for indexes, selective `WHERE` clauses, smart projections, or `EXPLAIN ANALYZE`.

## 30. Why Doesn't Fetch Size Reduce N+1?

Suppose a page has 20 orders:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
)
.setMaxResults(20)
.getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
~~~

If `customer` is `LAZY` and every order belongs to a distinct customer, this can fire 1 query for 20 orders + 20 queries for customers.

A JDBC fetch size of 200 on the root query **never merges those separate customer queries**. It only affects how the driver fetches rows of each individual `ResultSet` if applicable.

A possible fix:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    """
    select o from PurchaseOrder o
    left join fetch o.customer
    order by o.id
    """,
    PurchaseOrder.class
)
.setMaxResults(20)
.getResultList();
~~~

With a to-one `fetch join` of proper cardinality, root pagination stays clean. With a to-many collection fetch join, recall the in-memory pagination warning in section 19.

To eliminate N+1, fix **the fetch plan and association loading**, not JDBC fetch size.

## 31. Three Numbers Coexisting in One Request

Suppose a REST endpoint receives:

~~~text
GET /products?page=2&size=20
~~~

The application configures:

~~~properties
hibernate.jdbc.fetch_size=200
~~~

The repository returns:

~~~java
Page<Product> result =
    repository.findByCategory(
        "BOOK",
        PageRequest.of(2, 20)
    );
~~~

Break down what happens:

1. Request asks for page 2, at most 20 products.
2. Framework computes offset = 40.
3. Data query normally limits to 20 results per dialect.
4. Driver may receive fetch size hint 200.
5. Since the data query returns at most 20 rows, fetch size 200 never turns the result into 200 items.
6. Returning `Page` may run an extra count query for total elements.
7. Accessing `LAZY` associations afterward can trigger extra queries.
8. If the query fetch-joins a collection, the limit might not be pushed to SQL as expected.

Three separate layers remain independent: **API page size 20, Hibernate result limit 20, JDBC fetch hint 200**.

## 32. Protecting Page Size Input at the API Layer

Never let clients pass unbounded page sizes:

~~~text
GET /products?page=0&size=10000000
~~~

A single request can overwhelm database, heap, and network resources.

Service validation example:

~~~java
public PageRequest normalizePage(
    int pageNumber,
    int requestedSize
) {
    if (pageNumber < 0) {
        throw new IllegalArgumentException(
            "pageNumber must not be negative"
        );
    }

    int defaultSize = 20;
    int maxSize = 100;

    int size = requestedSize <= 0
        ? defaultSize
        : Math.min(requestedSize, maxSize);

    return PageRequest.of(
        pageNumber,
        size,
        Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id")
        )
    );
}
~~~

Numbers 20 and 100 are illustrative API policies. Real systems should define explicitly whether `size <= 0` errors or falls back to default, guard against large `pageNumber` overflows, and bound requests per workload.

This is **API page size control**. It does not replace tuning JDBC fetch size for separate export or streaming queries.

## 33. Measuring Performance at the Right Layer

To pick sound numbers, observe layer-specific metrics.

| Question | Metrics to measure |
| --- | --- |
| Is the query returning too many results? | Result row count, `maxResults`/page size, response size |
| Is the driver reading the `ResultSet` slowly? | JDBC round trips, network latency, fetch size, driver buffering |
| Is the database burning CPU? | Execution plan, rows scanned, sort/hash work, index usage |
| Is heap spiking during exports? | Peak heap, retained entities, `List` size, persistence context size |
| Is the paged API slow? | Data query, count query, serialization, N+1 |
| Is N+1 occurring? | SQL `SELECT` count, fetch plan, batch fetching |
| Is deep pagination slow? | Offset depth, indexes, keyset alternative |
| Is the pool exhausting? | Connection hold time, stream/cursor lifecycle, transaction duration |

Changing fetch size can lower round trips while raising heap. Shrinking page size trims response payloads while leaving count queries slow. Setting a result limit shrinks outputs while the database may still scan/sort huge inputs.

To optimize effectively, identify **where the bottleneck sits** before tweaking numbers.

## 34. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `setFetchSize(100)` returns only 100 results | No; it only hints the driver when reading the `ResultSet` |
| `setMaxResults(100)` makes JDBC fetch in 100-row blocks | No; it limits query results without setting fetch hints |
| Page size 20 means the driver always fetches 20 rows per batch | No; page size is API-level, fetch size is JDBC-level |
| SQL `LIMIT 20` means the database reads only 20 rows | No; it may still scan/sort far more |
| `getResultList()` + small fetchSize equals streaming | No; the `List` can still hold all results |
| `FetchType.LAZY` and JDBC fetch size are the same | No; one controls association loading, one hints `ResultSet` fetching |
| `@BatchSize(20)` equals JDBC `fetchSize` 20 | No; `BatchSize` batches association loading |
| `hibernate.jdbc.batch_size` affects `SELECT` `ResultSet`s | No; it primarily batches DML writes |
| `Page` always executes one `SELECT` | May execute a count query plus association queries |
| `Slice` knows exact total elements | No; it only checks whether a next slice exists |
| `setMaxResults` always pushes limits to SQL | Exceptions exist such as collection fetch pagination |
| Collection `JOIN FETCH` + `LIMIT 20` reads only 20 SQL rows | Hibernate may paginate in memory instead |
| Larger fetch size is always faster | No; trades off round trips, memory, and driver behavior |
| Page 0 is always "page 1" | Spring Data `PageRequest` uses 0-based indexes |
| Fetch size fixes deep `OFFSET` | No; offset is a database selection/cost issue |
| `LIMIT` needs no `ORDER BY` | No; page results become non-deterministic |
| Streams automatically release all entity state | No; you must manage `Session`/persistence context |
| PostgreSQL `fetchSize > 0` always uses a cursor | Requires non-auto-commit transaction and other driver conditions |
| MySQL positive `setFetchSize` always streams | Requires matching driver/cursor configuration |
| Result limit 20 guarantees a lightweight response | Not with wide fetch graphs or large collections |

## 35. Decision Tree for Selecting Mechanisms

~~~mermaid
flowchart TD
    A["Application needs to read data"] --> B{"Needs UI/API pagination?"}
    B -- "Yes" --> C["Set explicit pageSize and order"]
    C --> D{"Needs total result count?"}
    D -- "Yes" --> E["Page + count query when needed"]
    D -- "No" --> F["Slice/List/Window if suitable"]
    E --> G["Limit/offset or keyset to pick page"]
    F --> G
    B -- "No" --> H{"Needs to process a very large dataset?"}
    H -- "No" --> I["setMaxResults if business cap needed"]
    H -- "Yes" --> J["Stream/scroll or chunk pagination"]
    J --> K["JDBC fetchSize per driver and transaction"]
    G --> L{"Collection fetch join?"}
    L -- "Yes" --> M["Avoid direct offset pagination; fetch root IDs first"]
    L -- "No" --> N["Measure SQL and response size"]
    M --> N
    K --> O["Avoid holding all managed entities in memory"]
    O --> N
    I --> N
~~~

The chart emphasizes: **choose page size from product/UI requirements, choose result limit from the query contract, and choose fetch size from the driver and `ResultSet` consumption pattern**.

## 36. Scenario Exercises

### Exercise 1 — Fetch Size 50, Query Returns 10,000 Rows

~~~java
query.setFetchSize(50);
List<Product> list = query.getResultList();
~~~

**Question:** Does the Java list contain at most 50 elements?

**Answer:** No. `fetchSize` does not cap total results. The list can contain 10,000 `Product`s if the query matches 10,000 and has no result limit.

### Exercise 2 — setMaxResults 50, Fetch Size 500

~~~java
query.setMaxResults(50);
query.setFetchSize(500);
~~~

**Question:** Can it return 500 `Product`s?

**Answer:** No, because the result limit is 50. Fetch size 500 is only a driver hint.

### Exercise 3 — PageRequest.of(3, 25)

**Question:** What are the offset and maximum elements?

**Answer:** Offset = 3 × 25 = 75; content has at most 25 items. Page index is zero-based.

### Exercise 4 — Page Size 20 with Only 7 Rows on the Last Page

**Question:** What are `getSize()` and `getNumberOfElements()` typically?

**Answer:** `getSize() = 20`; `getNumberOfElements() = 7`.

### Exercise 5 — PostgreSQL Not Using a Cursor Despite fetchSize 100

**Question:** What is a common cause?

**Answer:** The connection still has `auto-commit` enabled. Cursor-based fetching in pgJDBC generally requires a non-auto-commit transaction, forward-only mode, and a compatible query.

### Exercise 6 — MySQL Not Streaming Despite setFetchSize 100

**Question:** What should be checked?

**Answer:** Connector/J version and settings such as `useCursorFetch=true`, server-side prepared statements, and driver cursor prerequisites.

### Exercise 7 — Using `FetchType.LAZY` to Lower ResultSet Fetch Size

**Question:** Is this valid?

**Answer:** No. `LAZY` controls whether associations load on demand; it does not set JDBC `Statement.setFetchSize`.

### Exercise 8 — Order Page with Collection JOIN FETCH

**Question:** Why does Hibernate read thousands of SQL rows despite limit 20?

**Answer:** Collection joins multiply rows and SQL limits would slice collections. Hibernate may paginate roots in memory. Paginate IDs first, then fetch collections.

### Exercise 9 — Exporting 1 Million Products with getResultList and fetchSize 100

**Question:** Is low memory usage guaranteed?

**Answer:** No. `getResultList()` materializes the whole list; the persistence context can retain huge numbers of managed entities. Use stream/scroll or chunk pagination and manage state.

### Exercise 10 — Slow Deep OFFSET

**Question:** Will raising fetch size from 100 to 1000 reliably fix it?

**Answer:** No. Deep `OFFSET` pays database row-selection/skipping costs. Consider keyset pagination and indexes.

### Exercise 11 — Page with Total 500 Elements, Size 20

**Question:** How many pages exist?

**Answer:** 25 pages if the exact total is 500 and size = 20.

### Exercise 12 — Slice Size 20 While Query Reads 21 Elements

**Question:** Is the page size wrong?

**Answer:** No. Infrastructure may read one extra element to check if a next page exists, while `Slice` content still holds at most 20.

### Exercise 13 — Slow Count Query Despite 10-Item Page

**Question:** Does lowering fetch size speed up the count?

**Answer:** Usually no. The count query returns one scalar yet may scan many rows. Inspect execution plans, indexes, and whether a total count is truly needed.

### Exercise 14 — LIMIT 20 Query Without ORDER BY

**Question:** Is this stable for pagination?

**Answer:** Not guaranteed. Add `ORDER BY` with a unique secondary key.

### Exercise 15 — Hibernate fetchSize vs. batchSize

**Question:** Are `hibernate.jdbc.fetch_size=200` and `hibernate.jdbc.batch_size=50` the same?

**Answer:** No. Fetch size hints `ResultSet` reading; JDBC batch size configures batching of DML write statements.

### Exercise 16 — Paginated Query Without Count

**Question:** Must you always use `Page`?

**Answer:** No. You can return `Slice`/`List`/`Window` depending on API requirements, avoiding unnecessary counts.

## 37. Strategy Recommendations by Scenario

| Scenario | Result limit | JDBC fetch size | Pagination |
| --- | --- | --- | --- |
| Autocomplete with at most 10 suggestions | `setMaxResults(10)` | Usually default suffices | No page numbers needed |
| 20-product list page | At most 20 | Driver default usually suffices | `PageRequest.of(n, 20)` |
| Last page with 7 products | At most 20, actual 7 | Independent | `Page` metadata reflects 7 content items |
| Report capped at 1,000 rows | `setMaxResults(1000)` | Measure suitable hint | Not necessarily paged |
| Exporting 500,000 rows | Avoid unbounded `List` | Measure fetch size for cursor | Stream/scroll/chunk |
| Infinite scroll | Limit per batch | Independent | Keyset/`Window`/`Slice` |
| Order list with to-one customer | Limit on roots | Driver-dependent | Can pair with to-one fetch join |
| Order list with `lines` collection | Paginate root IDs first | Cannot fix multiplication | Two-phase pagination |
| Analytics `COUNT(*)` | Result is one scalar | Negligible | No page needed |
| Lazy collection N+1 | Not the primary issue | Does not cure N+1 | Fetch plan / batch fetching |
| PostgreSQL JDBC cursor | Per use case | Positive hint + transaction | Not necessarily paged |
| MySQL cursor fetching | Per use case | Hint + Connector/J config | Not necessarily paged |

## 38. Summary

**Row limits, JDBC fetch size, and page size are three independent mechanisms, even when used together on the same query.**

- `setMaxResults(n)` or SQL `LIMIT n`: limits the **maximum number of results**, typically to shrink returned data. It does not configure JDBC row prefetching.
- `setFetchSize(n)`: provides a **hint to the JDBC driver** on how many rows to retrieve when more `ResultSet` data is needed. It does not convert a query into `LIMIT`, create pages, or guarantee streaming.
- `PageRequest.of(pageNumber, pageSize)`: expresses the **application's pagination request**. The framework translates it into offset/limit and may add a count query or read one extra row to check for a next page.

When designing Hibernate/JPA queries:

1. Determine **how many results** the use case needs.
2. Specify a **stable `ORDER BY`** whenever limiting or paginating.
3. Use `setFirstResult`/`setMaxResults` or pagination abstractions to select **the exact slice of data**.
4. Never substitute `fetchSize` for a result limit.
5. For large reads, choose **streaming/scrolling or chunk pagination**, while managing transactions and the persistence context.
6. Tune JDBC fetch size only against your **actual driver and database**.
7. Avoid **direct pagination with collection `JOIN FETCH`**, as limits may execute in memory.
8. Distinguish fetch size from **`LAZY`/`EAGER`, batch association loading, and JDBC write batching**.
9. Measure **SQL execution cost, JDBC transport, heap/memory, and API response** separately.

A system can choose **`pageSize = 20`** for the UI, **`setMaxResults = 20`** to limit the page, and **`JDBC fetchSize = 200`** per driver config with zero contradiction. They simply govern different layers of query execution.

## References

- [Hibernate ORM — SelectionQuery API](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/SelectionQuery.html)
- [Hibernate ORM — User Guide, query hints and JDBC fetch size](https://docs.hibernate.org/stable/core/userguide/html_single/)
- [Java JDBC — Statement.setFetchSize](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html)
- [PostgreSQL JDBC — Cursor-based fetching](https://jdbc.postgresql.org/documentation/query/#getting-results-based-on-a-cursor)
- [MySQL Connector/J — JDBC API implementation notes](https://dev.mysql.com/doc/connector-j/en/connector-j-reference-implementation-notes.html)
- [Spring Data JPA — Paging and query methods](https://docs.spring.io/spring-data/jpa/reference/repositories/query-methods-details.html)
