# Reading Results with getResultStream and Managing Related Resources

When learning JPQL, we usually start with `getResultList()`: executing a query and receiving a `List<T>` containing the results. Since JPA 2.2 (and in Jakarta Persistence), the query API has also provided `getResultStream()` to expose results as a Java `Stream<T>`.

Example:

```java
try (Stream<Book> books = entityManager.createQuery(
        "SELECT b FROM Book b WHERE b.published = true",
        Book.class
    ).getResultStream()) {

    books.forEach(book -> System.out.println(book.getTitle()));
}
```

The syntax looks simple, yet three important realities must be understood thoroughly:

1. **A `Stream` is a Java result-processing API, not an automatic guarantee of row-by-row database streaming.** A JPA implementation may materialize the full list first and return `List.stream()`; some providers may offer dedicated cursor-based streaming.
2. **A stream may hold live resources during traversal**, such as JDBC `ResultSet`, `Statement`, and `Connection` via the provider. Reaching the end of iteration is not always enough to release every resource in every scenario.
3. **A stream depends on the lifecycle of the query, persistence context, and transaction.** Returning a stream beyond the scope of its `EntityManager` or transaction and consuming it later can cause errors, lose unread rows, hold connections too long, or leak resources.

This lesson, **"Reading Results with getResultStream and Managing Related Resources"**, belongs to the **JPQL Basics** chapter under **Data Persistence Relational Access ORM JPA**. We examine API semantics, compare with `getResultList()`, write proper `try-with-resources` code, control transactions and connections, apply pagination and projections, reason about memory, exceptions, testing, and make sound design choices for large queries.

The examples use `jakarta.persistence` with Java 17+. Legacy JPA 2.2 projects use `javax.persistence`; `getResultStream()` was introduced in JPA 2.2 and does not apply directly to earlier JPA versions.

## 1. Why Did JPQL Add Stream-Based Result Reading?

Consider the JPQL query:

```java
TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b " +
    "WHERE b.published = true " +
    "ORDER BY b.id",
    Book.class
);
```

The traditional approach:

```java
List<Book> books = query.getResultList();

for (Book book : books) {
    process(book);
}
```

`getResultList()` returns a `List`, which works well when you need to:

- Reuse the same results multiple times in memory.
- Check the element count via `size()`.
- Access elements by index.
- Return a list of DTOs from an API.
- Handle small or already paginated result sets.

However, if the application simply wants to process results in a pipeline:

```java
try (Stream<Book> books = query.getResultStream()) {
    books.filter(Book::isPublished)
         .map(Book::getTitle)
         .forEach(System.out::println);
}
```

then `Stream` cleanly expresses a **pipeline** of transformations and a terminal operation.

Operations such as `filter`, `map`, `flatMap`, `findFirst`, `anyMatch`, `forEach`, and `collect` belong to the **Java Stream API**, not JPQL. Keep the two layers distinct:

```text
JPQL                                  Java Stream
SELECT b FROM Book b ...             .map(Book::getTitle)
            │                        .filter(...)
            ▼                        .forEach(...)
Database / JPA provider ───────────► Java results
```

**`getResultStream()` does not magically turn JPQL into a portable SQL cursor contract.** It simply exposes a JPA query's results through the Java `Stream` API, with concrete implementation left to the provider.

## 2. Sample `Book` Entity

Let us use an entity with an ID, title, category, and publication flag.

```java
package com.example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, length = 60)
    private String category;

    @Column(nullable = false)
    private boolean published;

    protected Book() {}

    public Book(String title, String category, boolean published) {
        this.title = title;
        this.category = category;
        this.published = published;
    }

    public Long getId() { return id; }

    public String getTitle() { return title; }

    public String getCategory() { return category; }

    public boolean isPublished() { return published; }
}
```

Illustrative DDL:

```sql
CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    category VARCHAR(60) NOT NULL,
    published BOOLEAN NOT NULL
);
```

Actual DDL syntax varies across PostgreSQL, MySQL, SQL Server, and other databases; this table is shown simply to clarify the JPQL. The `getResultStream()` examples assume a mapped entity and an active `EntityManager`.

## 3. How Do `getResultList()` and `getResultStream()` Differ?

### Reading with a List

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b WHERE b.published = true",
    Book.class
).getResultList();

for (Book book : books) {
    System.out.println(book.getTitle());
}
```

To the application, `List` is an already materialized collection upon method return; code can iterate over it multiple times. For entity queries, returned `Book` instances can be managed within the persistence context.

### Reading with a Stream

```java
try (Stream<Book> books = em.createQuery(
        "SELECT b FROM Book b WHERE b.published = true",
        Book.class
    ).getResultStream()) {

    books.map(Book::getTitle)
         .forEach(System.out::println);
}
```

To the application, `Stream` represents a **single-use** processing pipeline supporting `map`, `filter`, and Java `Stream` terminal operations.

### Comparison

| Criterion | `getResultList()` | `getResultStream()` |
| --- | --- | --- |
| Return type | `List<T>` | `Stream<T>` |
| Reusable results? | Normally iterable multiple times | Stream can be consumed only once |
| Processing style | Loops, Collection API | Stream pipeline and terminal operations |
| Guaranteed row-by-row DB reading? | No | **Also no** |
| Usable with `map`/`filter`? | Yes, via `list.stream()` | Directly on the returned stream |
| Can hold live JDBC resources upon return? | Provider normally completes query before returning `List` | **Yes, possibly**, depending on provider and stream implementation |
| Needs `try-with-resources` on result itself? | `List` is not `AutoCloseable` | **Strongly recommended**, since `Stream` is `AutoCloseable` |
| Pushes `stream.limit(n)` down to SQL row limit? | Not directly applicable | No guarantee of SQL pushdown |
| Suitable for small/paginated sets | Yes | Yes, though may offer no real benefit |
| Suitable for large datasets | Needs pagination/batching | Can help, but requires checking provider/cursor/memory |

A sound mental model: `getResultStream()` is a **result-handling API**, not a performance guarantee.

## 4. Most Important Point: `Stream` Does Not Guarantee JDBC Streaming

In JPA 2.2, `getResultStream()` has a default implementation equivalent in spirit to:

```java
default Stream<T> getResultStream() {
    return getResultList().stream();
}
```

This describes **default semantics**, not necessarily the exact code inside every provider. A JPA provider may override it to supply specialized behavior such as reading from a JDBC cursor or scrollable result set.

This creates two possible execution paths:

### Path A: Provider Materializes the List First

```text
Database
    │
    ▼
SELECT fetches results
    │
    ▼
Provider builds full List<Book>
    │
    ▼
List.stream()
    │
    ▼
Java pipeline
```

If a query returns 500,000 `Book` entities, the provider may already allocate the full list before your code calls `.limit(10)`.

```java
try (Stream<Book> books = query.getResultStream()) {
    books.limit(10).forEach(this::process);
}
```

In this case, `limit(10)` only caps **10 elements processed in Java**—it does not change how many rows the provider fetched from the database.

### Path B: Provider Supports Incremental Reading

```text
Database cursor / JDBC ResultSet
             │
             ▼
Provider reads rows on demand
             │
             ▼
Stream<Book>
             │
             ▼
Java pipeline
```

This can avoid materializing the whole result list in Java, at the cost of holding SQL resources open until the stream is consumed and closed.

Even then, behavior still depends on:

- Whether the JDBC driver supports appropriate cursors/fetch sizes.
- Whether a transaction is active.
- How the provider converts `ResultSet` rows into entities.
- Whether the persistence context retains every managed entity read so far.
- Whether the query has collection fetch joins or mappings that force extra materialization.
- Caching, pagination, driver buffering, and transaction isolation.

**Never equate "Java Stream is lazy" with "the database only reads as many rows as the Java pipeline consumes."** Those are two separate layers without guaranteed cross-layer optimization.

## 5. Reading Safely with `try-with-resources`

Because `Stream<T>` extends `BaseStream<T, ?>` and `BaseStream` implements `AutoCloseable`, always wrap it in `try-with-resources`.

```java
try (Stream<Book> stream = em.createQuery(
        "SELECT b FROM Book b " +
        "WHERE b.published = true " +
        "ORDER BY b.id",
        Book.class
    ).getResultStream()) {

    stream.forEach(book -> {
        System.out.println(book.getId() + ": " + book.getTitle());
    });
}
```

Upon exiting the `try` block, Java calls `stream.close()`, even if a terminal operation throws an exception. If the provider attaches `ResultSet`/statement/cursor cleanup to stream closure, resources are released promptly.

### Why Not Just Call `forEach()`?

```java
Stream<Book> books = query.getResultStream();

books.forEach(this::process);
```

This runs without immediate syntax errors in many setups, yet **fails to ensure the application closed the stream**. Java `Stream` is not required to invoke `close()` automatically when a terminal operation completes.

If the provider holds a JDBC cursor, leaving the stream unclosed can prolong holding:

- `ResultSet`.
- `PreparedStatement`.
- JDBC connection or connection pool lease.
- Server-side database cursors and transaction resources.

Some providers or drivers might clean up when reaching the end of the cursor, but never write code depending on non-portable cleanup—especially under exceptions or short-circuit operations.

### Does `stream.close()` Replace `EntityManager.close()`?

No. They manage distinct resource scopes:

```text
EntityManager / persistence context / transaction
              │
              └── Query
                    │
                    └── Result Stream
                          │
                          └── May hold JDBC cursor

Closing Stream: cleans up resources tied to the result stream.
Closing EntityManager: terminates application-managed EntityManager/context.
Commit/Rollback: terminates the transaction.
```

Ensure **all three boundaries** are properly managed: stream, persistence context, and transaction.

## 6. Complete Pattern with an Application-Managed `EntityManager`

In a resource-local environment, a safe read pattern looks like this:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

public final class BookReader {

    private final EntityManagerFactory emf;

    public BookReader(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public List<String> readPublishedTitles() {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            List<String> titles;

            try (Stream<String> stream = em.createQuery(
                    "SELECT b.title FROM Book b " +
                    "WHERE b.published = true " +
                    "ORDER BY b.id",
                    String.class
                ).getResultStream()) {

                titles = stream.toList();
            }

            em.getTransaction().commit();
            return titles;
        } catch (RuntimeException ex) {
            if (em.getTransaction().isActive()) {
                try {
                    em.getTransaction().rollback();
                } catch (RuntimeException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
```

Flow:

1. Create `EntityManager`.
2. Begin an appropriate transaction for the provider/driver.
3. Build the typed JPQL query.
4. Obtain the stream inside `try-with-resources`.
5. **Consume the stream before the transaction or context ends.**
6. Close the stream even if an exception occurs.
7. Commit on full success; roll back on failure.
8. Close `EntityManager` in `finally`.
9. Return safely materialized data to the caller.

This example intentionally opens a transaction even for a read, because cursor streaming in some providers/drivers requires an active transaction. While JPA permits many read queries outside a transaction, **never assume every streaming/cursor mechanism keeps working after the context or connection closes**.

### A Note on Memory

Here, `stream.toList()` still materializes the **entire list of Strings**. That is fine for bounded or small results, not for processing huge datasets in constant memory.

If your goal is processing rows incrementally without keeping everything in heap, process records inside the `try` block and write to a bounded sink, or use pagination/batching.

## 7. Never Return a `Stream` from a Method That Already Closed Its `EntityManager`

Common anti-pattern:

```java
public Stream<Book> findBooks() {
    EntityManager em = emf.createEntityManager();

    try {
        return em.createQuery(
            "SELECT b FROM Book b",
            Book.class
        ).getResultStream();
    } finally {
        em.close();
    }
}
```

The method closes `EntityManager` before the caller consumes the stream. If the provider reads incrementally or lazily loads associations, traversal fails because underlying resources are already closed.

Another anti-pattern in Spring:

```java
@Transactional(readOnly = true)
public Stream<Book> findBooks() {
    return repository.findAllAsStream();
}
```

If the transaction belongs only to this method, it may end as soon as the method returns—before the caller even consumes the stream. `@Transactional` on a method **returning a stream** does not keep the transaction alive while callers traverse the results later.

### Two Clean Solutions

**Solution A: Consume and close within the same method/transaction**

```java
@Transactional(readOnly = true)
public List<BookSummary> findSummaries() {
    try (Stream<Book> books = repository.streamPublishedBooks()) {
        return books.map(
            b -> new BookSummary(b.getId(), b.getTitle())
        ).toList();
    }
}
```

The method returns a materialized DTO list rather than a stream tied to an open transaction. Still, for very large results, add pagination to avoid building giant in-memory lists.

**Solution B: Process inside a callback receiving the stream**

A service API can accept a consumer function:

```java
public void withPublishedBooks(Consumer<Stream<Book>> consumer) {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        try (Stream<Book> books = em.createQuery(
                "SELECT b FROM Book b WHERE b.published = true",
                Book.class
            ).getResultStream()) {

            consumer.accept(books);
        }

        em.getTransaction().commit();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

The callback contract must require **consuming the stream strictly inside the callback** without retaining or returning the stream for later use. In larger codebases, prefer per-row or DTO callbacks so `Stream` objects never leak across layer boundaries.

## 8. `try-with-resources` with Short-Circuit Operations

A Java stream does not always consume every element. Operations that stop early include:

- `findFirst()`.
- `findAny()`.
- `anyMatch(...)`.
- `allMatch(...)`.
- `noneMatch(...)`.
- `limit(n)` paired with a terminal operation.

Example:

```java
Optional<Book> first;

try (Stream<Book> books = em.createQuery(
        "SELECT b FROM Book b WHERE b.category = :category " +
        "ORDER BY b.id",
        Book.class
    ).setParameter("category", "JAVA")
     .getResultStream()) {

    first = books.findFirst();
}
```

`findFirst()` may consume only part of the result set. With a provider backed by a JDBC cursor, unread rows can remain open on the driver/server. `try-with-resources` closes the stream as soon as it is no longer needed.

### Why `findFirst()` Alone Is Not Enough for SQL Optimization

```java
query.getResultStream().findFirst();
```

There is no guarantee the provider pushes `findFirst()` down to SQL as `LIMIT 1`. Under a `getResultList().stream()` implementation, every matching row may already have been loaded.

When you only want one row, constrain it at the JPA query level:

```java
Optional<Book> first;

TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b " +
    "WHERE b.category = :category " +
    "ORDER BY b.id",
    Book.class
);
query.setParameter("category", "JAVA");
query.setMaxResults(1);

try (Stream<Book> books = query.getResultStream()) {
    first = books.findFirst();
}
```

`setMaxResults(1)` expresses the query limit to JPA; the provider generates an appropriate SQL/pagination strategy instead of relying on Java `Stream.limit(1)`.

## 9. `Stream.limit(n)` Does Not Replace `setMaxResults(n)`

Compare these two snippets:

**Limiting in the Java pipeline:**

```java
try (Stream<Book> books = em.createQuery(
        "SELECT b FROM Book b ORDER BY b.id",
        Book.class
    ).getResultStream()) {

    books.limit(20).forEach(this::processBook);
}
```

**Limiting in the JPA query:**

```java
TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b ORDER BY b.id",
    Book.class
);
query.setMaxResults(20);

try (Stream<Book> books = query.getResultStream()) {
    books.forEach(this::processBook);
}
```

In the second snippet, `setMaxResults(20)` tells the provider to limit the query results. In the first snippet, `limit(20)` is a Java-side step; it may stop iteration early if the provider streams incrementally, yet it does not guarantee reducing how many rows the DB or driver materializes.

### Same for `filter` and `sorted`

```java
stream.filter(book -> book.getCategory().equals("JAVA"));
stream.sorted(Comparator.comparing(Book::getTitle));
```

Both execute in Java after JPA has already produced elements. They do not magically turn into JPQL `WHERE` or `ORDER BY` clauses.

Prefer:

```java
"SELECT b FROM Book b " +
"WHERE b.category = :category " +
"ORDER BY b.title"
```

so the database filters and sorts using appropriate indexes and execution plans.

**The primary optimization for large queries is reducing data at the query/database layer, not shifting work into Java Streams.**

## 10. Paginating with JPQL Instead of Unbounded Reading

One reliable way to bound memory on large datasets is **pagination**:

```java
int pageSize = 100;
int offset = 0;

while (true) {
    TypedQuery<Book> query = em.createQuery(
        "SELECT b FROM Book b " +
        "WHERE b.published = true " +
        "ORDER BY b.id",
        Book.class
    );

    List<Book> page = query
        .setFirstResult(offset)
        .setMaxResults(pageSize)
        .getResultList();

    if (page.isEmpty()) {
        break;
    }

    for (Book book : page) {
        processBook(book);
    }

    offset += page.size();
}
```

This illustrates the concept. If `processBook` mutates data, manage flush/clear and transaction boundaries carefully; also remember record counts can change between pages.

### Offset Pagination and Changing Data

When concurrent transactions modify rows, `OFFSET` can skip or duplicate items if rows are inserted, deleted, or reordered between page queries.

For scanning monotonically by ascending key, **keyset pagination** is often better:

```java
Long lastId = 0L;
int batchSize = 100;

while (true) {
    List<Book> batch = em.createQuery(
        "SELECT b FROM Book b " +
        "WHERE b.published = true " +
        "AND b.id > :lastId " +
        "ORDER BY b.id",
        Book.class
    ).setParameter("lastId", lastId)
     .setMaxResults(batchSize)
     .getResultList();

    if (batch.isEmpty()) {
        break;
    }

    for (Book book : batch) {
        processBook(book);
    }

    lastId = batch.get(batch.size() - 1).getId();
}
```

Keyset pagination also relies on assumptions: sort keys must be stable, filters must be well-defined, and concurrent modifications still need appropriate consistency handling. Do not treat it as an immutable database-wide snapshot.

### When Do You Still Need `getResultStream()`?

If a query already uses `setMaxResults(100)`, calling `getResultList()` and iterating is often clearer and entirely sufficient. `getResultStream()` is never mandatory; the best API is the one that makes the operation's **lifecycle and cost** clearest.

## 11. Projections and DTOs: Reducing Managed Entities

When querying:

```java
SELECT b FROM Book b
```

JPA normally returns managed `Book` entities, causing the persistence context to track their identity and snapshots. When scanning huge numbers of entities, heap usage can still climb even if the provider streams the `ResultSet`.

If the application only needs IDs and titles, consider projections.

### Scalar Projections

```java
try (Stream<String> titles = em.createQuery(
        "SELECT b.title FROM Book b " +
        "WHERE b.published = true " +
        "ORDER BY b.id",
        String.class
    ).getResultStream()) {

    titles.forEach(this::writeTitle);
}
```

This avoids creating managed `Book` instances per row because only a scalar attribute is selected. The provider may still buffer results in its own way, yet entity-management overhead is typically much lower.

### JPQL Constructor Expression Projections

DTO definition:

```java
package com.example.dto;

public final class BookSummary {

    private final Long id;
    private final String title;

    public BookSummary(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
}
```

JPQL:

```java
TypedQuery<BookSummary> query = em.createQuery(
    "SELECT NEW com.example.dto.BookSummary(b.id, b.title) " +
    "FROM Book b " +
    "WHERE b.published = true " +
    "ORDER BY b.id",
    BookSummary.class
);

try (Stream<BookSummary> summaries = query.getResultStream()) {
    summaries.forEach(summary ->
        System.out.println(
            summary.getId() + ": " + summary.getTitle()
        )
    );
}
```

`NEW com.example.dto.BookSummary(...)` is a **JPQL constructor expression**, avoiding loading full `Book` entities and unnecessary columns.

A DTO created via constructor projection **is never a managed entity**, even when carrying columns copied from an entity. Keep DTOs and entity objects distinct downstream.

### Why Not Just Stream Entities and Map to DTOs in Java?

```java
try (Stream<Book> books = entityQuery.getResultStream()) {
    books.map(b -> new BookSummary(b.getId(), b.getTitle()))
         .forEach(this::processSummary);
}
```

While functional, the provider may still have to construct and manage each `Book` before mapping runs. JPQL constructor projections express exact data needs directly.

## 12. The Persistence Context Can Grow in Memory Even While JDBC Streams

This pitfall is easy to overlook:

```text
JDBC ResultSet reads incrementally
           │
           ▼
JPA provider creates managed Book instances
           │
           ▼
Persistence context holds entity identity / state
           │
           ▼
Previously processed Book entities remain managed
           │
           ▼
Memory usage keeps growing
```

`getResultStream()` can reduce row buffering in the provider/driver under certain setups, yet it **does not automatically evict processed entities from the persistence context**.

Example:

```java
try (Stream<Book> books = query.getResultStream()) {
    books.forEach(book -> processBook(book));
}
```

If hundreds of thousands of `Book` entities become managed, the context can retain massive numbers of objects and dirty-checking snapshots. Even if `processBook()` drops references, the provider still retains them to uphold identity and dirty checking.

### Should You Call `em.clear()` Every 100 Rows Mid-Stream?

Do not make that a blanket habit.

```java
AtomicInteger counter = new AtomicInteger();

try (Stream<Book> books = query.getResultStream()) {
    books.forEach(book -> {
        processBook(book);

        if (counter.incrementAndGet() % 100 == 0) {
            em.clear(); // Not portable as a general rule!
        }
    });
}
```

`clear()` detaches all managed entities; invoking it while the provider actively holds a result stream or cursor can interact unpredictably with lazy associations, managed object graphs, caches, flushes, query execution, and provider-specific internals. Some combinations happen to work while others fail or alter semantics.

For large batch processing, clearer strategies are:

- Query scalar/DTO projections instead of managed entities.
- Paginate so each batch has an explicit context/transaction boundary.
- Flush/clear **between completed batches**, not arbitrarily mid-cursor.
- Use verified provider read-only, stateless, or scrollable result APIs when explicitly required.
- Bound transaction and job work size.

No single `getResultStream()` setup guarantees constant memory across every provider.

## 13. Transaction Lifecycle Affects JDBC Cursors

When a provider returns a stream backed by a JDBC cursor, it may need the connection and transaction held open throughout consumption.

Correct lifecycle order:

```text
begin transaction
    │
    ▼
create query
    │
    ▼
getResultStream
    │
    ▼
consume stream completely or stop early
    │
    ▼
close stream
    │
    ▼
commit/rollback transaction
    │
    ▼
close EntityManager
```

Broken lifecycle order:

```text
begin transaction
getResultStream
commit
close EntityManager
return stream
caller consumes stream  ← may fail / resources already closed
```

### Are Transactions Mandatory for `SELECT` Queries?

Standard JPA permits many read queries outside transactions where appropriate. However, **true JDBC cursor streaming** often requires an active transaction depending on the database, driver, and provider. For instance, certain PostgreSQL cursor/fetch-size optimizations require autocommit disabled, and MySQL has its own streaming constraints.

Therefore, when scanning many rows via `getResultStream()`:

- Never assume "read queries" automatically stream optimally without a transaction.
- Keep the transaction and context alive for the entire consumption.
- Never drag transactions out just to trickle results over the network to a slow client.
- Test on the **exact database and JDBC driver** used in production.

A long-running read transaction can hold snapshots, locks, or DB resources depending on isolation and engine settings, even without any `UPDATE`.

## 14. Connection Pools and Resource Leak Risks

Web applications rely on connection pools. Suppose a pool has 10 connections, and each request opens a data stream without closing it:

```text
Request 1 ─► Stream A ─► JDBC Connection 1 held open
Request 2 ─► Stream B ─► JDBC Connection 2 held open
...
Request 10 ─► Stream J ─► JDBC Connection 10 held open

Request 11 ─► blocks waiting for connection, may time out
```

If the implementation holds connections until streams close, failing to close streams—or holding them too long—can exhaust the pool.

Common symptoms:

- New requests stall waiting for connections.
- Connection acquisition timeouts.
- Active connection counts climb without dropping.
- Database shows lingering server-side cursors or long-running transactions.
- System degrades despite low CPU usage.
- Failures appear only after many requests, making single-call tests miss them.

**Using `try-with-resources` is a defensive resource-management practice, not proof that the provider uses a cursor.**

### Do Not Rely on the Garbage Collector

An abandoned stream may eventually be garbage collected, yet Java GC provides no timely guarantee for closing scarce JDBC resources under business load. Database resources are finite; establish explicit closing boundaries.

Likewise, never rely on pool leak-detection timeouts to forcibly reclaim connections held by poorly scoped application streams.

## 15. Exceptions Thrown During Stream Traversal

Errors on a stream can arise at multiple stages:

1. Creating the query.
2. Calling `getResultStream()`.
3. Starting the terminal operation.
4. Fetching the next row in the provider.
5. Materializing entities or converting values.
6. Lazy-loading an association inside the consumer.
7. Throwing inside `map`/`forEach` consumer code.
8. Closing the stream or cursor.

Example:

```java
try (Stream<Book> books = query.getResultStream()) {
    books.forEach(book -> {
        if (book.getTitle() == null) {
            throw new IllegalStateException("Invalid book title");
        }
        processBook(book);
    });
}
```

If `processBook` throws an exception, `try-with-resources` still triggers `close()` upon exiting scope.

### Exceptions May Not Occur at the `getResultStream()` Line

If the provider defers reading rows, SQL or mapping failures may surface only when the consumer invokes `forEach`, `findFirst`, or `toList`. Wrapping only `getResultStream()` in `try-catch` without enclosing traversal is insufficient.

Broken example:

```java
Stream<Book> books;

try {
    books = query.getResultStream();
} catch (PersistenceException ex) {
    handle(ex);
    return;
}

// Failures can occur down here:
books.forEach(this::processBook);
```

Enclose **creation, consumption, and closing** of the stream inside appropriate error-handling and transaction boundaries.

### When the Transaction Fails

If a `PersistenceException` or database error marks the transaction rollback-only or unusable, never keep reading from the stream or reusing the context as if healthy. Stop iterating, close the stream, roll back via the transaction manager, and end the failed unit of work.

## 16. Read-Only Stream Pattern with Spring

In Spring, a service can manage the transaction boundary:

```java
@Service
public class BookReportService {

    private final BookRepository bookRepository;

    public BookReportService(BookRepository bookRepository) {
        this.bookRepository = bookRepository;
    }

    @Transactional(readOnly = true)
    public void exportTitles(Consumer<BookSummary> consumer) {
        try (Stream<BookSummary> rows =
                bookRepository.streamPublishedSummaries()) {

            rows.forEach(consumer);
        }
    }
}
```

The repository can declare:

```java
public interface BookRepository
        extends JpaRepository<Book, Long> {

    @Query(
        "SELECT NEW com.example.dto.BookSummary(b.id, b.title) " +
        "FROM Book b WHERE b.published = true ORDER BY b.id"
    )
    Stream<BookSummary> streamPublishedSummaries();
}
```

This is a **Spring Data JPA** example, not raw Jakarta Persistence API. Annotations and interfaces such as `@Service`, `@Transactional`, `@Query`, and `JpaRepository` require Spring libraries.

Design notes:

- The service method defines the transaction boundary.
- The repository returns a stream, while **the service consumes it inside the transaction**.
- The service closes the stream before the transaction finishes.
- Never return the stream directly up to the controller.
- `readOnly = true` is a framework/transaction-manager hint and policy—**not a portable JPA guarantee that the stream holds a cursor or that entities cannot be modified**.

### Why Shouldn't a Controller Return `Stream<Book>`?

Dangerous example:

```java
@GetMapping("/books")
public Stream<Book> books() {
    return service.findBooksAsStream();
}
```

The HTTP framework typically serializes the response after the service method returns—when the transaction and query resources have already closed. Furthermore, returning raw entities exposes internal fields and risks lazy-loading errors and circular references.

Return paginated DTOs, or use dedicated streaming export mechanisms with explicitly managed transaction and lifecycle scopes.

## 17. Do Not Arbitrarily Use Parallel Java Streams with JPA Entities

Standard JPA `EntityManager` and persistence contexts are not thread-safe for concurrent application access. Thus:

```java
try (Stream<Book> books = query.getResultStream()) {
    books.parallel().forEach(book -> {
        processWithEntityManager(book); // Thread-safety hazard!
    });
}
```

is not a safe general pattern.

Even if Java Streams parallelize in-memory collections, the JPA provider may be:

- Reading sequentially from a JDBC cursor.
- Registering managed entities in a single persistence context.
- Lazy-loading associations inside the consumer.
- Holding one connection and transaction bound to a single thread/context.
- Relying on internal state structures unsafe for parallel traversal.

Adding `.parallel()` does not safely parallelize SQL execution.

If you truly need parallel processing:

1. Fetch partitions of IDs or standalone DTOs from the DB.
2. Assign each partition to a worker with its **own independent `EntityManager` and transaction** if persistence access is needed.
3. Never share an `EntityManager` across threads.
4. Design locking and idempotency for concurrent updates.
5. Cap concurrency to match connection pool and database capacity.

For pure Java CPU work over already materialized DTOs, parallel processing may be safer, though overhead and ordering still matter.

## 18. A Stream Can Be Consumed Only Once

Broken example:

```java
Stream<Book> books = query.getResultStream();

long count = books.count();
books.forEach(System.out::println); // IllegalStateException.
```

Once a terminal operation like `count()` consumes the stream, `forEach()` cannot run on that same stream. A Java `Stream` is not a reusable collection.

If you need multiple aggregates or passes:

- Run a dedicated database aggregate query.
- Materialize a bounded list and reuse it.
- Execute a new query.
- Compute all needed metrics in a single pass.

### Computing Totals in One Pass

```java
LongSummaryStatistics stats;

try (Stream<Long> ids = em.createQuery(
        "SELECT b.id FROM Book b WHERE b.published = true",
        Long.class
    ).getResultStream()) {

    stats = ids.mapToLong(Long::longValue)
               .summaryStatistics();
}
```

This uses `LongSummaryStatistics` to compute count/min/max/sum over IDs solely to illustrate a single-pass summary terminal operation. For database aggregations, JPQL `COUNT`, `MIN`, `MAX`, and `SUM` avoid transmitting every row altogether.

**Never stream every row just to count records.** Use an aggregate query when counting:

```java
Long count = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.published = true",
    Long.class
).getSingleResult();
```

## 19. `findFirst()` vs. `getSingleResult()`

Both can retrieve one item, yet their semantics differ.

### `getSingleResult()`

```java
Book book = em.createQuery(
    "SELECT b FROM Book b WHERE b.id = :id",
    Book.class
).setParameter("id", 42L)
 .getSingleResult();
```

Per JPA rules, `getSingleResult()` throws `NoResultException` when absent and `NonUniqueResultException` when multiple match. Newer Jakarta Persistence also adds nullable single-result variants where supported, though our focus here is `getResultStream()`.

### `findFirst()` on a Stream

```java
Optional<Book> first;

TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b " +
    "WHERE b.category = :category ORDER BY b.id",
    Book.class
);
query.setParameter("category", "JAVA");
query.setMaxResults(1);

try (Stream<Book> stream = query.getResultStream()) {
    first = stream.findFirst();
}
```

`findFirst()` returns `Optional.empty()` on an empty stream and selects the first element by encounter order. It does not assert that the underlying dataset contains at most one match.

If domain rules require "there can be only one Book with this code," enforce unique constraints, query predicates, and non-unique handling. Calling `findFirst()` on a multi-row query silently masks duplicates.

### Role of `ORDER BY`

Without `ORDER BY`, which row arrives "first" from the database is unstable. Whenever `findFirst()` expresses a business selection, declare deterministic ordering in JPQL:

```java
"SELECT b FROM Book b ORDER BY b.id ASC"
```

Combine with `setMaxResults(1)` when you only need one row.

## 20. What Problems Can Streaming a `JOIN FETCH` Query Cause?

Suppose `Book` has an `authors` or `reviews` collection:

```java
SELECT b FROM Book b
LEFT JOIN FETCH b.reviews
```

A `Book` with 30 reviews can produce 30 SQL rows for the same root `Book`. Combining streaming with collection fetch joins introduces extra complications:

- Root entities may require deduplication.
- The provider may need to buffer/group multiple rows to assemble collections.
- Ordering, `DISTINCT`, and pagination follow special rules.
- True one-root-at-a-time streaming is rarely straightforward.
- Calling Java `Stream.limit(10)` does not ensure only 10 Books are read from the DB when each Book spans many `JOIN` rows.

**Never assume collection fetch join + `getResultStream` equals constant-memory big-data processing.**

When processing many Books along with related collections:

- Query a page of IDs first.
- Fetch needed associations in batches.
- Use DTO projections or dedicated queries.
- Avoid mixing collection fetch joins with naive pagination.
- Measure actual SQL counts, memory footprint, and ordering.

### N+1 Can Still Happen Inside the Consumer

```java
try (Stream<Book> books = bookQuery.getResultStream()) {
    books.forEach(book -> {
        System.out.println(book.getPublisher().getName());
    });
}
```

If `publisher` is an unloaded lazy association, every iteration can trigger an extra query. Using `Stream` does not solve N+1.

Choose an appropriate fetch plan—`JOIN FETCH` for to-one associations, entity graphs, batch fetching, or DTO projections—without turning every association `EAGER` and over-fetching data.

## 21. Query Flushing and Interaction with Pending Changes

`getResultStream()` executes a query and remains subject to JPA flush rules.

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("New Title");

try (Stream<Book> stream = em.createQuery(
        "SELECT b FROM Book b WHERE b.title = :title",
        Book.class
    ).setParameter("title", "New Title")
     .getResultStream()) {

    stream.forEach(this::processBook);
}

em.getTransaction().commit();
```

Under `FlushModeType.AUTO` with an active transaction, the provider must ensure pending changes affecting query results are visible per JPA semantics—commonly by flushing before executing the read query.

Consequently, `UNIQUE`, `NOT NULL`, foreign key, or optimistic locking errors can surface **when calling `getResultStream()` or consuming the stream**, before execution ever reaches `commit()`.

### Does `COMMIT` Guarantee No Flush Before Streaming?

Do not treat `FlushModeType.COMMIT` as an absolute ban on SQL writes before commit. With `COMMIT`, pending changes are simply not guaranteed to be reflected in pre-commit queries as with `AUTO`. The provider may still issue SQL earlier due to ID generation, explicit flushes, or internal behavior.

Example:

```java
query.setFlushMode(FlushModeType.COMMIT);
```

only sets the query's flush mode; it does not make the stream read-only or guarantee zero database writes before commit.

### Streams and Rollback-Only Transactions

If an exception in the consumer or provider leaves the transaction unable to commit, stop consuming, close the stream, roll back, and discard the context. Never reuse the stream or stale entity graph to retry inside the broken transaction.

## 22. Fetch Size: Driver Hint, Not Result Limit

Some providers and JDBC drivers support **fetch size**—the number of rows the driver is hinted to retrieve per round trip. This is completely different from `setMaxResults()`.

- **`setMaxResults(n)`:** caps total query results returned.
- **Fetch size:** advises the driver/provider how many rows to transfer per batch from the result set.
- **Java `Stream.limit(n)`:** caps elements consumed by the Java pipeline without guaranteeing SQL row limits.
- **DML batch size:** groups write statements, unrelated to read fetch size.

Conceptual contrast:

```text
Query has 50,000 matching rows
             │
             ├── setMaxResults(100) → requests at most 100 results total
             │
             └── fetchSize(100)     → may transfer 100 rows per trip,
                                      still potentially reading all 50,000
```

Jakarta Persistence does not define a standard portable `Query.setFetchSize(int)` across all providers. Hibernate and other ORMs offer extension hints/APIs, while JDBC provides `Statement.setFetchSize(int)`. When using a provider-specific hint:

- Verify your exact provider and version.
- Verify whether the JDBC driver honors the hint.
- Check database transaction, autocommit, and cursor prerequisites.
- Do not copy the hint to another provider expecting equivalent behavior.
- Validate memory and connection behavior with integration tests.

Never assume a magic number like "fetch size 100 guarantees streaming"—end-to-end behavior depends on the full JPA-to-JDBC-to-DB pipeline.

## 23. When Should You Use JDBC Instead of JPQL Streams?

If you need to scan millions of rows under tight memory and throughput budgets, JPA entity streaming may not be the right tool.

Options by use case:

| Requirement | Generally Appropriate Approach |
| --- | --- |
| Display 20–100 `Book`s | JPQL + `setMaxResults` + `getResultList` |
| Read a few thousand DTOs in one pass | JPQL constructor projection + `Stream`/`List` |
| Bounded CSV export with clear transaction | JPQL `Stream` with `try-with-resources`, or pagination |
| Scan massive rows selecting few columns | DTO/scalar projection, JDBC cursor, or batching |
| Strict low-level memory/connection control | Raw JDBC with explicit `ResultSet`/`Statement`/`Connection` management |
| Bulk updates | Batch updates in explicit transactions, bulk JPQL DML, or JDBC batching |
| Parallel/distributed processing | Partition by ID/keyset ranges with separate context/transaction per worker |
| Long-lived consistent snapshot | Dedicated transaction isolation/snapshot strategy, not `Stream` alone |

JDBC grants direct control over fetch size, cursors, and row mapping at the cost of managing connections, SQL, transactions, and mapping yourself. No single tool wins everywhere; choose based on data volume and consistency needs.

## 24. Safer CSV Export Example vs. Returning a Stream to a Controller

Suppose we need to export published books to CSV. Goals:

- Query only IDs and titles.
- Consume the stream inside a transaction.
- Close the stream before closing `EntityManager`.
- Never return a live JPA stream outside the service.
- Respect caller ownership of the writer.

Pattern:

```java
public void exportPublishedBooks(
        EntityManagerFactory emf, Writer output) throws IOException {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        try (Stream<BookSummary> rows = em.createQuery(
                "SELECT NEW com.example.dto.BookSummary(b.id, b.title) " +
                "FROM Book b WHERE b.published = true ORDER BY b.id",
                BookSummary.class
            ).getResultStream()) {

            Iterator<BookSummary> iterator = rows.iterator();

            while (iterator.hasNext()) {
                BookSummary row = iterator.next();

                output.write(Long.toString(row.getId()));
                output.write(",");
                output.write(escapeCsv(row.getTitle()));
                output.write("\n");
            }
        }

        em.getTransaction().commit();
    } catch (IOException | RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            try {
                em.getTransaction().rollback();
            } catch (RuntimeException rollbackEx) {
                ex.addSuppressed(rollbackEx);
            }
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

This snippet assumes a helper `escapeCsv(String)` to quote/escape commas, double quotes, and newlines per CSV conventions. That belongs to output formatting, not JPA.

### Why Use `Iterator` on the Stream?

`Stream.iterator()` is a special terminal operation enabling a traditional loop, which cleanly accommodates checked `IOException` throws inside the loop body. Calling:

```java
rows.forEach(row -> output.write(...));
```

cannot throw checked `IOException` directly out of a `Consumer` lambda without wrapping or handling inside the lambda.

Even when iterating via `iterator()`, keep the stream inside `try-with-resources`.

### Limitations of Writing CSV Directly Inside a DB Transaction

If `output` writes directly to a slow HTTP response or network sink, the DB transaction and JDBC cursor stay held open for the entire transfer. If the client disconnects mid-download, `IOException` exits the loop, closes the stream, and rolls back the transaction, yet partial bytes already sent cannot be retracted.

For large or high-reliability exports, consider:

- Paginating and writing to a controlled temporary file or object storage.
- Running an asynchronous export job decoupled from HTTP request threads.
- Using appropriate snapshot or version boundaries.
- Letting clients download the completed artifact once ready.
- Supporting resume, retries, or idempotency where needed.

**Never keep a JDBC cursor open waiting on a client's download bandwidth.**

## 25. Managing Writer, HTTP Response, and Transaction Ownership

In `exportPublishedBooks(...)`, `Writer output` is **passed in by the caller**, so the method should not close it unless the API contract explicitly transfers ownership. Conversely, the JPA stream is created inside the method, so the method must close it.

This follows **resource ownership**:

| Resource | Typically Created By | Should Be Closed By |
| --- | --- | --- |
| Application-managed `EntityManager` | Service/repository method | That same method, in `finally` |
| `Stream<T>` from `getResultStream()` | Method executing query | Consumption scope, via `try-with-resources` |
| JDBC `ResultSet` inside provider | JPA provider | Provider, via stream close/lifecycle |
| Pooled JDBC `Connection` | ORM / transaction manager | ORM / manager returned to pool per lifecycle |
| Caller-supplied `Writer` | Caller | Caller, unless contract transfers ownership |
| HTTP response stream | HTTP framework | Managed by framework contract |
| Spring container-managed `EntityManager` | Framework | Never call `em.close()` manually in app code |

Mixing up ownership leads to two opposite bugs: **failing to close resources you own**, or **closing resources managed elsewhere**.

In container-managed JPA, never call `em.close()` manually as in resource-local code. Even there, still close streams opened by your own query calls within the consumption scope.

## 26. Testing That Streams Are Properly Closed

Stream leaks rarely show up in a single-iteration unit test. A practical verification strategy:

1. Execute a streaming query inside a transaction.
2. Read partially and exit early.
3. Ensure `try-with-resources` wraps the stream.
4. Repeat many times against a small connection pool.
5. Verify subsequent requests/queries still acquire connections cleanly.
6. Monitor active/idle connections and cursors if exposed by the provider or DB.
7. Test scenarios where the consumer throws mid-traversal.

### Testing Close Mechanics with a Java Stream Hook

To observe Java's `close()` behavior directly:

```java
@Test
void tryWithResourcesCallsCloseOnShortCircuit() {
    AtomicBoolean closed = new AtomicBoolean(false);

    try (Stream<Integer> values = Stream.of(1, 2, 3)
            .onClose(() -> closed.set(true))) {

        assertEquals(1, values.findFirst().orElseThrow());
    }

    assertTrue(closed.get());
}
```

This tests **Java `Stream` mechanics**, not whether a JPA provider closes JDBC connections. It demonstrates why `try-with-resources` works reliably with short-circuit operations.

### Integration Test with a Real Provider

An integration test can seed multiple `Book` rows and run:

```java
for (int attempt = 0; attempt < 100; attempt++) {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        try (Stream<Book> books = em.createQuery(
                "SELECT b FROM Book b ORDER BY b.id",
                Book.class
            ).getResultStream()) {

            books.findFirst(); // Short-circuit early.
        }

        em.getTransaction().commit();
    } finally {
        em.close();
    }
}
```

This requires a proper schema/data fixture plus error/rollback handling if exception paths are also tested. Never just assert "no exception thrown": inspect pool metrics or acquire connections under a tight pool cap, since some providers materialize lists and may not hold cursors for long anyway.

### Testing Mid-Traversal Exceptions

```java
@Test
void exceptionWhileConsumingStillClosesStream() {
    AtomicBoolean closed = new AtomicBoolean(false);

    assertThrows(IllegalStateException.class, () -> {
        try (Stream<Integer> values = Stream.of(1, 2, 3)
                .onClose(() -> closed.set(true))) {

            values.forEach(value -> {
                if (value == 2) {
                    throw new IllegalStateException("stop");
                }
            });
        }
    });

    assertTrue(closed.get());
}
```

Again, this pure Java test verifies `AutoCloseable` mechanics. Confirming JDBC resource cleanup requires integration tests against your actual provider and driver.

## 27. Do Not Mistake `try-with-resources` for a Cure-All for Performance

Example:

```java
try (Stream<Book> books = em.createQuery(
        "SELECT b FROM Book b",
        Book.class
    ).getResultStream()) {

    List<Book> all = books.toList();
}
```

The stream closes cleanly. Yet memory usage can still spike sharply because:

- The provider might materialize a `List` first.
- `toList()` creates a collection holding every element.
- The persistence context may retain every managed `Book`.
- Accessing lazy associations can still cause N+1 queries.
- The SQL result set itself may be huge.

Separate three distinct goals:

1. **Resource safety:** closing streams, transactions, and contexts.
2. **Memory control:** projections, batching, pagination, not retaining all objects.
3. **SQL efficiency:** DB-side filtering/sorting, indexes, fetch plans, avoiding N+1.

`try-with-resources` solves only the first goal. It does not automatically solve the other two.

## 28. Common Mistakes

### Mistake 1: Failing to Close the Stream

```java
query.getResultStream().forEach(this::processBook);
```

Lacks an explicit closing boundary. Always use `try-with-resources` since the stream may hold JDBC resources.

### Mistake 2: Closing `EntityManager` Before Consuming the Stream

```java
Stream<Book> stream = query.getResultStream();
em.close();
stream.forEach(this::processBook);
```

The provider may require a live context and connection. Consume first, close afterward.

### Mistake 3: Returning a Stream to the Controller Layer

The transaction can end before the HTTP/JSON serializer reads elements. Return processed DTOs or build dedicated streaming endpoints with explicit lifecycles.

### Mistake 4: Believing `Stream` Always Uses Less Memory Than `List`

Default implementations may simply call `getResultList().stream()`. Check your provider and use projections/pagination.

### Mistake 5: Using `stream.limit(10)` Instead of `setMaxResults(10)`

`limit` runs in Java and does not guarantee SQL limits rows to 10. Use query-level limits when only a few results are needed.

### Mistake 6: Using `stream.filter(...)` Instead of `WHERE`

Java filtering can happen after the DB returns rows. Put expressible conditions into JPQL `WHERE`.

### Mistake 7: Using `parallel()` on Managed Entities

Persistence contexts and `EntityManager` instances are not thread-safe for arbitrary sharing. Never parallelize cursor queries without an explicit multi-context design.

### Mistake 8: Forgetting a Transaction When the Provider Requires Server-Side Cursors

Some drivers need an active transaction or autocommit disabled. Never assume every `SELECT` stream works outside a transaction.

### Mistake 9: Not Closing the Stream After `findFirst()`

Short-circuit operations stop before exhausting the cursor; underlying JDBC resources still need explicit cleanup.

### Mistake 10: Consuming One Stream Twice

A Java `Stream` can be used only once. To iterate again, run a fresh query or materialize a bounded collection.

### Mistake 11: Streaming Full Entities Into a Massive Persistence Context

JDBC streaming does not automatically detach entities. Use DTO/scalar projections or explicit batch/context boundaries.

### Mistake 12: Calling `em.clear()` Arbitrarily Mid-Stream

Can interfere with managed state, lazy associations, and provider cursors. Do not treat it as a universal portable pattern; prefer pagination and clean batch boundaries.

### Mistake 13: Swallowing Mid-Stream Exceptions and Continuing the Same Transaction

The transaction may be marked rollback-only. Stop, close resources, and fail/roll back cleanly.

### Mistake 14: Testing Only Result Values Without Checking Pools or Cursors

A test returning 10 `Book`s does not prove JDBC resources closed properly. Monitor resource lifecycles under load and early termination.

### Mistake 15: Extending Transactions with Slow Consumers

Writing directly to slow network sinks inside a stream callback keeps DB connections occupied too long. Prefer export jobs, temporary storage, or paging.

### Mistake 16: Assuming `stream.close()` Commits the Transaction

`stream.close()` only closes the stream per Java/provider contracts. Commit/rollback and `EntityManager` lifecycle must be handled separately.

## 29. JPQL API Selection Matrix

| Requirement | Recommendation |
| --- | --- |
| Fetching a small list | `getResultList()` |
| Fetching one entity by ID | `find()` |
| Fetching a single unique result, expecting exactly one | `getSingleResult()` with exception handling |
| Possibly empty, only want the first match | `setMaxResults(1)` then `getResultStream().findFirst()`, closing the stream |
| Single-pass traversal of moderate volume | `getResultStream()` with `try-with-resources` |
| Processing hundreds of thousands of rows | DTO projection, paging/batching, or verified provider-specific cursor |
| Computing only `COUNT`/`SUM`/`AVG` | JPQL aggregate rather than streaming all entities |
| Large CSV export | Query projection + explicit resource lifecycle; consider batch/export jobs |
| Multi-threaded processing | Partition work so each worker has its own context and transaction |
| Fine-grained JDBC cursor control | Consider provider API or raw JDBC with explicit lifecycle |
| Returning HTTP JSON | Paginated DTOs, never a live JPA stream to a controller |

Pragmatic rule: **the best API is the one that makes data volume and completion boundaries explicit**, not the one whose name sounds like "streaming."

## 30. Practice Exercises

### Exercise 1: Understanding `getResultStream`

```java
try (Stream<Book> books = em.createQuery(
        "SELECT b FROM Book b",
        Book.class
    ).getResultStream()) {

    books.forEach(this::processBook);
}
```

**Question:** Which resource does `try-with-resources` protect here?

**Answer:** It calls `Stream.close()` when leaving the block. If the provider attaches cursor/`ResultSet`/statement cleanup to stream closure, those resources are freed promptly. Transaction and `EntityManager` lifecycles still need separate management.

### Exercise 2: Java-Side Limit

```java
query.getResultStream().limit(10).forEach(this::processBook);
```

**Question:** Does this guarantee the DB only reads 10 rows?

**Answer:** No. The provider may materialize the entire `List` first. Set `setMaxResults(10)` on the query to limit results at the JPA level.

### Exercise 3: Returning a Stream from a Service

```java
public Stream<Book> list() {
    try (EntityManager em = emf.createEntityManager()) {
        return em.createQuery(
            "SELECT b FROM Book b",
            Book.class
        ).getResultStream();
    }
}
```

**Question:** What is the risk?

**Answer:** The method returns a stream after `EntityManager` has already closed. When callers consume it, the query, cursor, and lazy associations may no longer be valid. Consume within the resource scope and return materialized DTOs/lists or use a well-scoped callback.

### Exercise 4: Java-Side Filter

```java
try (Stream<Book> books = query.getResultStream()) {
    books.filter(b -> b.getCategory().equals("JAVA"))
         .forEach(this::processBook);
}
```

**Question:** If you only want Books in category `"JAVA"`, what should change?

**Answer:** Move the predicate into JPQL `WHERE b.category = :category` so the database filters rows before sending them to Java.

### Exercise 5: Short-Circuiting

```java
Optional<Book> first = stream.findFirst();
```

**Question:** Do you still need to close the stream?

**Answer:** Yes. `findFirst()` may not exhaust the cursor; use `try-with-resources` and a query-level limit when you only need one row.

### Exercise 6: Query Stream and the JPA Persistence Context

A query stream reads 500,000 managed `Book` entities and runs `forEach`.

**Question:** Is heap memory guaranteed to stay flat?

**Answer:** No. The persistence context can retain entity instances and snapshots. Consider scalar/DTO projections, pagination, explicit batch/context boundaries, or verified provider-specific APIs.

### Exercise 7: Parallel Stream

```java
books.parallel().forEach(b -> b.getPublisher().getName());
```

**Question:** Why is this dangerous?

**Answer:** It can trigger lazy loading on the same `EntityManager`/persistence context from multiple threads, whereas a JPA `EntityManager` is not thread-safe. To parallelize, split into separate work units with dedicated contexts and transactions.

### Exercise 8: Exhausted Connection Pool

A service opens a stream, calls `findFirst()`, and discards the reference without closing. After many requests, the connection pool runs dry.

**Question:** Where should the fix go?

**Answer:** Close the stream with `try-with-resources`, ensure transactions and `EntityManager` instances close properly, and inspect pool metrics along with driver/provider behavior. Never simply bump pool size to hide a leak.

### Exercise 9: CSV Export

A method receives a caller-created `Writer` and opens a JPA `Stream`.

**Question:** What should the method close?

**Answer:** Close the `Stream` and `EntityManager` owned by the method and finish its transaction; do not close the caller's `Writer` unless the contract transfers ownership. Handle `IOException` properly so transactions and cursors are not left open.

### Exercise 10: Bulk Statistics

An application wants to count published Books, yet streams every `Book` and calls `.count()`.

**Question:** What is a better approach?

**Answer:** Use JPQL `SELECT COUNT(b) FROM Book b WHERE b.published = true` so the database computes the aggregate, reducing rows transferred and objects instantiated.

### Exercise 11: Where to Catch Errors?

A provider reads a cursor incrementally; a SQL or mapping error triggers at row 500.

**Question:** Since `getResultStream()` returned without failing, can the rest still fail?

**Answer:** Yes. Errors can surface during terminal traversal. Wrap the full traversal, close the stream, and roll back/close the context whenever an error fails the transaction.

### Exercise 12: N+1 While Streaming Entities

The consumer calls `book.getPublisher().getName()` on every Book, triggering extra `SELECT` queries.

**Question:** Does streaming fix N+1?

**Answer:** No. Design an appropriate fetch plan, JPQL `JOIN FETCH` for to-one associations, or DTO projection, and verify generated SQL.

## 31. Checklist Before Putting `getResultStream` into Production

Before shipping a streaming query to production, ask yourself:

1. **Do you truly need a `Stream`?** Would a paginated `List` be clearer?
2. **Does your JPA version support `getResultStream()`?** JPA 2.2 / Jakarta Persistence?
3. **Does the provider back streams with a `List` or a JDBC cursor?** Do docs/integration tests confirm it?
4. **Who owns the stream?** Is `try-with-resources` or explicit close in place?
5. **Does the transaction stay active throughout consumption?**
6. **Can `EntityManager` close before iteration finishes?**
7. **Is the stream ever returned to a controller or caller outside the transaction?**
8. **Are there early-exit operations like `findFirst`/`limit`/`anyMatch`?** Is close still guaranteed?
9. **Does the query constrain data in SQL/JPA?** Use `WHERE`, `ORDER BY`, and `setMaxResults` as needed.
10. **Does the query return managed entities or DTOs/scalars?** Could the context bloat memory?
11. **Are there collection fetch joins or lazy N+1 issues?**
12. **Are provider-specific fetch-size or cursor hints needed?** Verified on the real driver/DB?
13. **Is `parallel()` or multi-thread context sharing used?** If so, redesign.
14. **Could the consumer stall on slow network or file I/O?** How long will the transaction hold a connection?
15. **Can mid-traversal exceptions occur?** Are rollback and cleanup complete?
16. **Are pool active/idle counts, cursors, and timeouts monitored?**
17. **Have short-circuiting, consumer errors, and large queries been tested?**
18. **Is snapshot consistency needed across batches?** If so, what is the isolation and paging strategy?
19. **Is the stream consumed only once?** If multiple passes are needed, is there another strategy?
20. **Do callers receive safe DTOs rather than live JPA entities or cursors?**

This checklist prevents the misconception that replacing `getResultList()` with `getResultStream()` automatically saves memory and avoids connection leaks.

## Conclusion

**`getResultStream()` exposes JPQL results as a Java `Stream`, yet it does not guarantee incremental JDBC streaming.** The API's default behavior may simply back the stream with `getResultList().stream()`, while specific providers may employ cursors or proprietary streaming. Thus, performance and memory footprint must always be evaluated against your actual provider, JDBC driver, and database.

The consistent rule is to **consume and close the `Stream` within the same live transaction and persistence context scope**. Use `try-with-resources`, never return an open stream outside the service, never close `EntityManager` prior to consumption, and handle exceptions raised during traversal. Closing the stream does not replace commit/rollback or closing `EntityManager`; each resource has its own owner and lifecycle.

When the goal is reducing load, start with **JPQL `WHERE`/`ORDER BY`, `setMaxResults`, DTO/scalar projections, and pagination**. Do not treat Java `limit`, `filter`, or `parallel()` as automatic substitutes for SQL optimization or context management. For very large datasets, consider batching or verified JDBC/provider-specific cursors and explicitly test connection retention, heap usage, and consistency.

The most important questions when using this API are: **"When are results loaded, what resources does the stream hold, who closes it, and do the query and transaction stay alive until consumption completes?"** Answering those four questions accurately makes using `getResultStream()` clear, safe, and effective.
