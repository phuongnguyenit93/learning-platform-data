# Reading Results with Stream or ScrollableResults and Resource-Closing Responsibilities

In Hibernate applications, not every query returns just a few dozen records. A CSV export report, data synchronization job, validation task, or large dataset processing job may need to read tens of thousands or millions of rows. Calling `getResultList()` and loading the entire result into a `List` can consume excessive memory and put heavy pressure on garbage collection.

Hibernate offers two notable sequential reading approaches:

- **`Stream<T>`:** uses the Java Stream API via `Query#getResultStream()` (JPA) or `Query#stream()` (Hibernate). Suitable for pipelines that traverse results in order, filter/process each element, and close resources with `try-with-resources`.
- **`ScrollableResults<T>`:** Hibernate's cursor API, obtained via `Query#scroll(...)`. Suitable when you want explicit control over the loop, cursor position, and timing of row processing. This is a **Hibernate-specific API**, not portable standard JPQL.

Example using Java Stream:

~~~java
try (Stream<Book> stream = entityManager.createQuery(
        "select b from Book b order by b.id", Book.class
    ).getResultStream()) {

    stream.forEach(book -> exportBook(book));
}
~~~

Example using Hibernate `ScrollableResults`:

~~~java
Session session = entityManager.unwrap(Session.class);

Query<Book> query = session.createQuery(
    "select b from Book b order by b.id",
    Book.class
);

try (ScrollableResults<Book> cursor =
         query.scroll(ScrollMode.FORWARD_ONLY)) {

    while (cursor.next()) {
        Book book = cursor.get();
        exportBook(book);
    }
}
~~~

**Key takeaway:** `Stream` and `ScrollableResults` are **result consumption mechanisms**, not guarantees that the database sends only one row at a time over the network or that Hibernate keeps only one object in memory. How the JDBC driver fetches rows, along with transactions, the persistence context, caches, and application processing code, determines actual efficiency. Furthermore, both `Stream` and scroll cursors can hold `ResultSet`, `Statement`, JDBC connections, or DB cursors open until closed.

> **Scope:** Examples use Hibernate ORM 6.x, Jakarta Persistence (`jakarta.persistence`), and Java 17+. Hibernate 5 commonly uses `javax.persistence` and has some differences in the `ScrollableResults` API, notably the return type of `get()`. Spring examples are noted separately. Cursor mechanics, fetch size, and transactions vary across JDBC drivers and DBMSs; API names alone are not enough to prove true database-level streaming.

## 1. Introductory Scenario: Exporting Hundreds of Thousands of Records

Suppose an application manages orders and needs to export orders chronologically. Simple entity:

~~~java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public OrderStatus getStatus() { return status; }
}
~~~

Using `getResultList()`:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.createdAt >= :from
    order by o.id
    """,
    PurchaseOrder.class
)
.setParameter("from", from)
.getResultList();

for (PurchaseOrder order : orders) {
    writeCsvRow(order);
}
~~~

Problem: `getResultList()` materializes the results as an in-memory collection in the application. With large row counts, memory is consumed by:

1. The `List` of references.
2. Entity objects and their property objects.
3. Hibernate's first-level cache/persistence context and associated metadata.
4. The JDBC driver if it buffers many rows.
5. Temporary objects created during CSV formatting, mapping, or related collections.

Replacing `List` with `Stream` or `ScrollableResults` enables **element-by-element consumption** and can support incremental JDBC fetching when the driver is configured properly. However, it introduces additional **resource lifecycle management**.

## 2. Three Ways to Read Results and Their Goals

| Reading approach | Primary API | Usage pattern | Key considerations |
|---|---|---|---|
| List | `getResultList()` | `List<T>` holding all query results. | Simple, but can consume substantial RAM. |
| Java Stream | `getResultStream()` or `stream()` | `Stream<T>` for sequential consumption. | Must be closed; transaction/context must stay active; provider might materialize eagerly. |
| Hibernate scroll | `scroll(ScrollMode...)` | Cursor `ScrollableResults<T>`, `next()`, `get()`. | Hibernate-specific API, must be closed; mode behavior depends on driver. |

**No single approach is best in all situations.**

- For lists of a few dozen rows, `getResultList()` is usually simple, sufficient, and keeps query resources short-lived.
- For long reports, stream/scroll can reduce memory while processing row by row.
- For systems needing chunking, retries, checkpoints, and avoiding long-held transactions, **pagination/keyset pagination** is often better than keeping a cursor open too long.
- When only a few fields are needed, use DTO/scalar projections instead of hydrating full entities.

## 3. A Java Stream Does Not Equal JDBC Streaming

`java.util.stream.Stream` is an interface describing sequential or parallel pipeline operations over data. It has **no inherent knowledge** of JDBC, `ResultSet`, or connection pools.

Two very different implementations can sit behind it:

~~~text
Approach A: materialize eagerly
DB -> JDBC -> List containing all rows -> list.stream() -> consumer

Approach B: read through a cursor
DB -> JDBC ResultSet / cursor -> Hibernate Stream -> consumer
~~~

Jakarta Persistence provides `getResultStream()`. At the API level, a provider may implement it on top of `getResultList().stream()` or optimize it to read via a JDBC cursor. Hibernate supports cursor-backed streaming for appropriate queries, yet actual fetching at the JDBC/DB layer still depends on the driver, configuration, and query.

**Therefore, simply switching from `getResultList().stream()` to `getResultStream()` does not guarantee reduced memory.** Verify actual provider behavior and underlying resources.

## 4. getResultList().stream() vs. getResultStream()

A common anti-pattern when trying to optimize memory:

~~~java
List<PurchaseOrder> all = query.getResultList();

try (Stream<PurchaseOrder> stream = all.stream()) {
    stream.forEach(this::process);
}
~~~

By the time `all.stream()` is called, `all` already holds the entire result set; closing the stream does not release that list.

Better API usage:

~~~java
try (Stream<PurchaseOrder> stream = query.getResultStream()) {
    stream.forEach(this::process);
}
~~~

In Hibernate ORM 6.x, a Hibernate query can back the stream with a cursor. Even so, **fetch size, transactions, and the persistence context** must still be considered. Returning a `Stream` from the API only defines the interface; it says nothing about how much data is buffered inside the JDBC driver.

## 5. JPA API: TypedQuery.getResultStream()

Since JPA 2.2/Jakarta Persistence, `Query` and `TypedQuery` provide `getResultStream()`.

~~~java
TypedQuery<PurchaseOrder> query =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.id
        """,
        PurchaseOrder.class
    );

query.setParameter("status", OrderStatus.SHIPPED);

try (Stream<PurchaseOrder> results = query.getResultStream()) {
    results.forEach(order -> {
        exportOrder(
            order.getId(),
            order.getOrderNumber(),
            order.getCreatedAt()
        );
    });
}
~~~

Points to keep in mind:

- `TypedQuery<PurchaseOrder>` makes the element type explicit.
- Query parameters are bound in the standard JPA way.
- Stream consumption happens while the `EntityManager`, required transaction, and JDBC resources remain active.
- `try-with-resources` calls `close()` upon exiting the block, even if an exception occurs mid-consumption.
- Do not retain `PurchaseOrder` references in another collection if the goal is reducing memory.

### Why Not Just Call forEach?

~~~java
query.getResultStream().forEach(this::process); // Avoid this
~~~

Writing it this way **does not explicitly close the stream**. In Hibernate, the stream can hold a JDBC cursor/`ResultSet` open. Always write:

~~~java
try (Stream<PurchaseOrder> stream = query.getResultStream()) {
    stream.forEach(this::process);
}
~~~

Even if a current provider holds no external resources in its `Stream`, explicit closing is a safer resource-management contract across provider or version upgrades.

## 6. Hibernate Session: Query.stream()

When working directly with Hibernate:

~~~java
import org.hibernate.Session;
import org.hibernate.query.Query;
import java.util.stream.Stream;

Session session = entityManager.unwrap(Session.class);

Query<PurchaseOrder> query = session.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.createdAt >= :from
    order by o.id
    """,
    PurchaseOrder.class
);

query.setParameter("from", from);

try (Stream<PurchaseOrder> stream = query.stream()) {
    stream.forEach(this::exportOrder);
}
~~~

`Session.createQuery()` is a Hibernate API. `Query.stream()` typically uses scrollable results underneath. Do not treat this stream as a `parallelStream()`; Hibernate `Session` and JDBC `ResultSet` are not safe for concurrent multi-threaded consumption.

### When You Already Have an EntityManager

There is no need to open a new `Session`; unwrap the active `Session`:

~~~java
Session session = entityManager.unwrap(Session.class);
~~~

With a Spring/JTA-managed `EntityManager`, **do not close the framework-managed Session/EntityManager yourself** just because you unwrapped it. You **must close the stream/cursor**, while the `EntityManager`/transaction lifecycle belongs to its owner.

## 7. What Is ScrollableResults?

`org.hibernate.ScrollableResults<T>` is a cursor-style interface for iterating over query results. It lets you navigate rows and fetch the current element.

~~~java
import org.hibernate.ScrollMode;
import org.hibernate.ScrollableResults;
import org.hibernate.Session;
import org.hibernate.query.Query;

Session session = entityManager.unwrap(Session.class);

Query<PurchaseOrder> query = session.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
);

try (ScrollableResults<PurchaseOrder> cursor =
         query.scroll(ScrollMode.FORWARD_ONLY)) {

    while (cursor.next()) {
        PurchaseOrder order = cursor.get();
        exportOrder(order);
    }
}
~~~

Two key operations:

- `next()`: advances to the next row; returns `false` when exhausted.
- `get()`: retrieves the result at the current position.

**Version note:** In Hibernate 6, `ScrollableResults<R>#get()` typically returns `R` matching the typed query. Hibernate 5 documentation and apps may use `Object[]` or different retrieval methods. Do not copy older code into Hibernate 6 without checking the version API.

## 8. ScrollMode.FORWARD_ONLY

Hibernate defines `ScrollMode` to specify cursor movement behavior. For sequential exports, `FORWARD_ONLY` is usually the first choice:

~~~java
try (ScrollableResults<PurchaseOrder> cursor =
         query.scroll(ScrollMode.FORWARD_ONLY)) {

    while (cursor.next()) {
        process(cursor.get());
    }
}
~~~

`FORWARD_ONLY` declares the intent to move strictly from start to finish without backward navigation.

Potential benefits:

- Matches standard forward-only JDBC cursors.
- Drivers and databases can optimize better than cursors requiring random access.
- Easy-to-read loop that can break early when a condition is met.

It does not guarantee that every driver uses a server-side cursor or that every `next()` makes a single network round trip. A driver may still buffer part or all of the result set.

## 9. SCROLL_INSENSITIVE and SCROLL_SENSITIVE

Other modes you may encounter:

| Mode | Conceptual intent | Notes |
|---|---|---|
| `FORWARD_ONLY` | Sequential forward movement. | Usually best for processing large row counts. |
| `SCROLL_INSENSITIVE` | Allows navigation without reflecting external changes per cursor semantics. | JDBC/DB may emulate it or lack full support. |
| `SCROLL_SENSITIVE` | Allows navigation intending to observe certain external changes. | Support and visibility depend on JDBC driver, DB, and isolation. |

When `previous()`, `first()`, `last()`, or positional jumps are required, verify what your interface/provider version and JDBC `ResultSet` type actually support.

**Never use `SCROLL_SENSITIVE` as a real-time data synchronization mechanism.** Isolation levels, transaction snapshots, and cursor capabilities can prevent new updates from being reflected.

## 10. When Are Stream and ScrollableResults Executed?

When calling:

~~~java
Query<PurchaseOrder> query =
    session.createQuery("from PurchaseOrder", PurchaseOrder.class);
~~~

Hibernate normally only builds the query object. Upon obtaining the `Stream` or `ScrollableResults`, the provider may prepare/execute SQL and open resources. A terminal operation on the `Stream` iterates over the data; the cursor may already be open from stream creation time.

~~~text
createQuery()
   |
   v
setParameter(), setFetchSize(), setReadOnly()
   |
   v
getResultStream() / stream() / scroll()
   |
   v
JDBC Statement + ResultSet may be opened
   |
   v
iterate element by element
   |
   v
close() Stream/ScrollableResults
   |
   v
ResultSet/Statement/cursor released per provider
~~~

Do not defer consumption until after the `EntityManager` is closed or the required transaction has ended. Likewise, do not return a lazy `Stream` from a completed HTTP request expecting it to still access the database.

## 11. Which Resources Can Be Held Open?

A JDBC-backed stream/cursor may hold:

1. **JDBC `ResultSet`** — pointer to result rows.
2. **JDBC `Statement`/`PreparedStatement`** — statement still executing or in use.
3. **JDBC `Connection`** — connection borrowed from the pool, potentially held until reading finishes.
4. **Database cursor/server-side resources** — depending on driver and DBMS.
5. **Database transaction/snapshot** — especially when the cursor requires an open transaction.
6. **Hibernate `Session`/persistence context** — tracking identity and entity state throughout iteration.

Closing the stream/cursor releases query-level resources. It does not automatically close the `EntityManager`, commit/rollback the transaction, or clear entities from the persistence context.

### Closing Responsibility by Owner

| Resource | Who is typically responsible? |
|---|---|
| `Stream<T>` returned by Hibernate/JPA query | Code receiving the stream: `try-with-resources`. |
| `ScrollableResults<T>` | Code receiving the cursor: `try-with-resources`. |
| Application-managed `EntityManager` | Code creating the EM closes it when done. |
| Container/Spring-managed `EntityManager` | Container/framework closes it per scope. |
| Manually opened Hibernate `Session` | Code opening the `Session` closes it. |
| Directly opened JDBC connection | Code owning the connection closes/returns it to pool. |
| Manual transaction `begin()` | Managing code commits/rolls back appropriately. |

Rule: **Whoever creates or takes ownership of a `Closeable` resource must have a clear closing point**, unless ownership is transferred intentionally per documented API contract.

## 12. try-with-resources Is the Preferred Pattern

Java `try-with-resources` works with `AutoCloseable`:

~~~java
try (Stream<PurchaseOrder> stream = query.getResultStream()) {
    stream.forEach(this::process);
}
~~~

When the block exits normally or throws an exception, Java invokes `stream.close()`. Same with `ScrollableResults`:

~~~java
try (ScrollableResults<PurchaseOrder> results =
         query.scroll(ScrollMode.FORWARD_ONLY)) {

    while (results.next()) {
        process(results.get());
    }
}
~~~

Advantages over manual closing:

- Cannot forget to close on early `return`.
- Cannot forget to close when an exception is thrown.
- Makes the resource's active scope visually clear.
- Java handles suppressed exceptions if both processing and `close()` fail.

## 13. Manual Closing with finally When Required

If an API or flow prevents using `try-with-resources`, use `finally`:

~~~java
ScrollableResults<PurchaseOrder> results =
    query.scroll(ScrollMode.FORWARD_ONLY);

try {
    while (results.next()) {
        process(results.get());
    }
} finally {
    results.close();
}
~~~

Still, `try-with-resources` is shorter and less error-prone. Avoid:

~~~java
ScrollableResults<PurchaseOrder> results =
    query.scroll(ScrollMode.FORWARD_ONLY);

while (results.next()) {
    process(results.get());
}

results.close(); // Skipped if process throws an exception!
~~~

That pattern risks holding `ResultSet`/connections open until the framework or pool cleans them up, exhausting the pool under concurrent requests.

## 14. Partial Consumption Must Still Close

Applications do not always read to the end:

~~~java
try (Stream<PurchaseOrder> stream = query.getResultStream()) {
    Optional<PurchaseOrder> firstLargeOrder =
        stream.filter(order -> isLarge(order))
              .findFirst();
}
~~~

`findFirst()` can short-circuit early. The JDBC `ResultSet` and related resources still need closing. `try-with-resources` ensures closing whether read completely or partially.

Similarly, with a cursor:

~~~java
try (ScrollableResults<PurchaseOrder> cursor =
         query.scroll(ScrollMode.FORWARD_ONLY)) {

    while (cursor.next()) {
        PurchaseOrder order = cursor.get();
        if (isTarget(order)) {
            break;
        }
    }
}
~~~

Exiting the loop early does not replace `close()`.

## 15. Do Not Return a Stream Out of a Finished Transaction

An error-prone Spring example:

~~~java
@Transactional(readOnly = true)
public Stream<PurchaseOrder> loadOrders() {
    return entityManager.createQuery(
        "from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    ).getResultStream();
}
~~~

If the caller consumes the stream **after the method returns**, the method's transaction may already be over, leaving connections/cursors invalid or lifecycles misaligned. Callers may also forget to close the stream.

### Better Pattern: Consume Inside the Transaction

~~~java
@Transactional(readOnly = true)
public void exportOrders(CsvWriter writer) {
    TypedQuery<PurchaseOrder> query = entityManager.createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    );

    try (Stream<PurchaseOrder> stream = query.getResultStream()) {
        stream.forEach(order -> writer.write(
            order.getId(),
            order.getOrderNumber()
        ));
    }
}
~~~

The stream is opened, consumed, and closed **before the transactional method ends**. `CsvWriter` is an illustrative component; if it owns an `OutputStream`/`Writer`, its resource must also be closed by its respective owner.

### Watch Out for Spring Self-Invocation

If one method in the same class directly calls another `@Transactional` method under standard Spring proxy mode, the transaction interceptor may not run. Ensure the transaction spans the actual lifecycle via proper service structure.

## 16. Spring Data JPA Returning Stream<T>

A Spring Data JPA repository can declare a query method returning `Stream<T>`:

~~~java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.id
        """)
    Stream<PurchaseOrder> streamByStatus(
        @Param("status") OrderStatus status
    );
}
~~~

Consuming service:

~~~java
@Service
public class OrderExportService {
    private final OrderRepository repository;

    public OrderExportService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public void exportShipped(CsvWriter writer) {
        try (Stream<PurchaseOrder> stream =
                 repository.streamByStatus(OrderStatus.SHIPPED)) {

            stream.forEach(order -> writer.write(order));
        }
    }
}
~~~

Per Spring Data JPA, query methods returning `Stream` must be closed and typically require a surrounding transaction during consumption depending on the provider. Never consume the `Stream` in a controller after the service transaction has ended.

**Do not assume `@Transactional(readOnly = true)` stops memory growth on its own**; the `EntityManager` can still track read entities and the JDBC driver can still buffer rows.

## 17. What Does @Transactional(readOnly = true) Actually Help With?

In Spring, `@Transactional(readOnly = true)` is a **hint/transaction context definition**. When integrated with Hibernate, Spring/Hibernate configuration may adjust flush mode or default read-only behavior to reduce dirty-checking overhead where appropriate.

However:

- It does not replace `Stream.close()`.
- It does not automatically create a server-side cursor.
- It does not limit JDBC fetch size.
- It does not evict entities from the first-level cache.
- It does not always guarantee the database rejects every `INSERT`/`UPDATE`/`DELETE`.
- It does not make a long-running read transaction cheap.

When reading solely for export without mutating entities, combine a read-only transaction, read-only query, fetch size, and an appropriate `Session` management strategy.

## 18. What Is Fetch Size?

`fetchSize` is a **hint** to the JDBC driver indicating how many rows to fetch per batch. It is not a `limit` and **does not change the total number of rows the query returns**.

In Hibernate:

~~~java
Session session = entityManager.unwrap(Session.class);

Query<PurchaseOrder> query = session.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
);

query.setFetchSize(200);

try (Stream<PurchaseOrder> stream = query.stream()) {
    stream.forEach(this::process);
}
~~~

Conceptually:

~~~text
Total results: 100,000 rows

fetchSize = 200 (hint)
   |
   +--> driver may fetch ~200 rows/batch
   +--> application processes them
   +--> driver fetches next batch
   +--> ...
~~~

`fetchSize` is neither a contract that the Java heap holds only 200 entities nor a fixed per-network-packet row count. A driver may ignore the hint or use another mechanism.

### Fetch Size vs. setMaxResults

| API | Purpose |
|---|---|
| `setFetchSize(200)` | Hints how the driver fetches rows in batches. |
| `setMaxResults(200)` | Limits total query results returned to the application. |
| `setFirstResult(200)` | Skips leading rows for offset pagination. |

To read an **entire** large set, fetch size can help. To retrieve only **200 rows**, use a result limit.

## 19. Fetch Size by JDBC Driver

No single streaming configuration works identically across every DB.

### PostgreSQL JDBC

With the PostgreSQL JDBC driver, cursor-based fetching typically requires **auto-commit disabled / an open transaction**, a forward-only `ResultSet`, and a positive fetch size. When auto-commit is enabled, the driver may fetch the entire result set instead of fetching incrementally via a cursor.

Therefore:

~~~java
@Transactional(readOnly = true)
public void exportOrders() {
    Query<PurchaseOrder> query = session.createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    );
    query.setFetchSize(500);

    try (Stream<PurchaseOrder> stream = query.stream()) {
        stream.forEach(this::process);
    }
}
~~~

In Spring, a transaction must actually be active while the stream is consumed. Never call `setAutoCommit(false)` manually on a Spring/JTA-managed connection; let the transaction manager handle it.

### MySQL Connector/J

Some MySQL Connector/J streaming/cursor modes require **specific driver properties and fetch-size configurations**. Depending on version, cursor-based fetching may require `useCursorFetch` combined with a positive fetch size and server-side prepared statements; legacy streaming behaviors also exist.

Do not copy a magic fetch-size value blindly across drivers. Read the documentation for your exact Connector/J version and verify actual memory and round trips.

### Oracle, SQL Server, and Other DBs

Drivers differ in row prefetch/buffering, cursor support, and fetch-size semantics. Some modes do not actually use server-side cursors; some cursors hold transactions/locks open longer.

**Rule:** `setFetchSize` is a hint; real effectiveness must be measured on your exact combination of **Hibernate version + JDBC driver + connection settings + database + transaction mode**.

## 20. Query.setReadOnly(true) in Hibernate

When reading solely for export:

~~~java
Query<PurchaseOrder> query = session.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
);

query.setReadOnly(true);
query.setFetchSize(200);
~~~

In Hibernate, `setReadOnly(true)` instructs the query to handle loaded entities under read-only semantics where applicable, reducing snapshot and dirty-checking overhead.

Still, distinguish carefully:

- A **read-only query** does not remove entities from the persistence context.
- It does not create a read-only database transaction by itself.
- It does not guarantee associations loaded through other paths are also read-only.
- If an entity was already in the `Session`, read-only state and dirty checking depend on the specific entity/context state.
- If code tries to mutate entities marked read-only, dirty-checking updates may not occur as expected.

Use this when the domain flow is truly **read-only**. Do not set read-only on a query whose consumer expects to mutate managed entities and have Hibernate flush changes.

## 21. The First-Level Cache Can Still Grow Unbounded

This is a critical trap: incremental JDBC fetching does not mean the Hibernate `Session` holds only one entity.

~~~text
JDBC ResultSet: fetches in batches
        |
        v
Hibernate hydrates entity
        |
        v
Persistence Context retains managed entities by identity
        |
        v
As more rows are read, managed entity count can keep growing
~~~

If you stream 500,000 entities within a single `Session` without managing the persistence context, memory can still grow substantially.

Approaches:

1. Use projections/scalars/DTOs instead of entities when entity lifecycle is unnecessary.
2. In long loops, call `session.clear()` periodically when safe.
3. Call `session.detach(entity)` after processing each entity if you only want to release that entity's state.
4. Use `StatelessSession` when appropriate for your requirements and semantics.
5. Split into smaller pages or shorter transactions.

Choose based on ownership, lazy loading, caching, and pipeline behavior; do not call `clear()` mechanically.

## 22. Example: Scrolling and Clearing Periodically

A common pattern for batch reads:

~~~java
Session session = entityManager.unwrap(Session.class);

Query<PurchaseOrder> query = session.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
);

query.setReadOnly(true);
query.setFetchSize(250);

int processed = 0;

try (ScrollableResults<PurchaseOrder> cursor =
         query.scroll(ScrollMode.FORWARD_ONLY)) {

    while (cursor.next()) {
        PurchaseOrder order = cursor.get();

        exportOrder(
            order.getId(),
            order.getOrderNumber(),
            order.getCreatedAt()
        );

        processed++;

        if (processed % 250 == 0) {
            session.clear();
        }
    }
}
~~~

`session.clear()` detaches **all** managed entities in the `Session` and discards unflushed pending changes. This pattern fits when the `Session` is dedicated to a read-only task, no other entities need to stay managed, and code only uses data already read before clearing.

### Risks of Calling clear()

- An uninitialized lazy association can throw `LazyInitializationException` if accessed after detachment.
- Unflushed changes on other managed entities will be lost.
- Java references to entities still exist as detached objects; avoid retaining them in long-lived collections.
- Complex fetch plans or result mappings must be verified with cursors, especially with collection joins.
- Never call `clear()` in a `Session` shared with other business flows.

If isolation is needed, open a separate transaction/`Session` for the export or switch to a DTO projection.

## 23. Detaching Individual Entities Instead of Clearing the Whole Session

When you only want to evict processed records:

~~~java
try (ScrollableResults<PurchaseOrder> cursor =
         query.scroll(ScrollMode.FORWARD_ONLY)) {

    while (cursor.next()) {
        PurchaseOrder order = cursor.get();

        exportOrder(order);
        session.detach(order);
    }
}
~~~

Advantage: does not wipe the entire persistence context. However, loaded associations and other entities may still stay managed, so `detach(order)` does not guarantee releasing all related data. If code keeps references to `order` elsewhere, heap usage can still grow.

Do not detach before code accesses needed lazy associations. A cleaner design is selecting only scalar fields required for export, reducing the need to load full entities.

## 24. Using Projections to Reduce Entity Management

If only ID, order number, and creation timestamp are needed instead of `PurchaseOrder`:

~~~java
record OrderExportRow(
    Long id,
    String orderNumber,
    LocalDateTime createdAt
) {}

Query<OrderExportRow> query = session.createQuery(
    """
    select new com.example.reporting.OrderExportRow(
        o.id, o.orderNumber, o.createdAt
    )
    from PurchaseOrder o
    order by o.id
    """,
    OrderExportRow.class
);
~~~

In an HQL constructor expression, the DTO class must have a matching constructor, and the fully qualified name must refer to the actual class. Java records provide a matching canonical constructor.

~~~java
query.setFetchSize(200);

try (Stream<OrderExportRow> stream = query.stream()) {
    stream.forEach(row -> csvWriter.write(
        row.id(),
        row.orderNumber(),
        row.createdAt()
    ));
}
~~~

DTO results are not managed as entities, reducing persistence context and dirty-checking overhead. However, JDBC buffering, `Stream` resources, and temporary objects created by the consumer still require management.

## 25. Native SQL Can Also Be Read with Stream/Scroll

Native queries can be used when database-specific SQL is required:

~~~java
Session session = entityManager.unwrap(Session.class);

NativeQuery<Object[]> query = session.createNativeQuery(
    """
    SELECT
        o.id AS order_id,
        o.order_number AS order_number
    FROM purchase_order o
    WHERE o.created_at >= :fromTime
    ORDER BY o.id
    """,
    Object[].class
);

query.setParameter("fromTime", fromTime);
query.setFetchSize(200);

try (Stream<Object[]> stream = query.stream()) {
    stream.forEach(columns -> {
        Number id = (Number) columns[0];
        String number = (String) columns[1];
        writeCsvRow(id.longValue(), number);
    });
}
~~~

Support for typed native results/query overloads, scalar conversions, and `Object[]` shapes varies across Hibernate versions and dialects. In production code, use explicit scalar or DTO mappings if needed to avoid manual casts.

When a native query only `SELECT`s a few scalar columns, Hibernate does not need to turn each row into a managed entity, making it well suited for long exports.

## 26. Do Not Use Java Stream Operations That Re-Materialize Everything

Some terminal or intermediate operations force retaining many elements in memory:

~~~java
try (Stream<PurchaseOrder> stream = query.stream()) {
    List<PurchaseOrder> all = stream.toList();
    // Still materializes the entire result set into a List.
}
~~~

Similarly, operations like:

- `sorted()` in Java after fetching.
- `distinct()` when it must track seen values.
- `collect(groupingBy(...))`.
- `collect(toList())`.
- `toArray()`.

can increase memory substantially depending on dataset size.

**Push filters, `ORDER BY`, `DISTINCT`, and appropriate aggregates down into SQL/HQL** so the DB handles them. For exports, stream each row directly to a `Writer`/`OutputStream` instead of accumulating a large collection.

## 27. Query ORDER BY Matters When Streaming

If exporting chronologically or by ID:

~~~sql
select o
from PurchaseOrder o
order by o.createdAt asc, o.id asc
~~~

Without `order by`, the database does not guarantee row order. When multiple orders share `createdAt`, adding a unique tie-breaker `id` produces deterministic ordering.

For jobs with checkpoint/resume support, deterministic ordering is essential to know how far processing has progressed. However, sorting can force the database to run large sorts or hold DB-side state. Matching indexes for filters and sorts avoid unnecessary cost; check execution plans.

Do not call `stream.sorted(...)` when `order by` in HQL can do it; Java-side sorting consumes JVM memory.

## 28. Stream vs. Pagination

| Aspect | Long-lived Stream/Scroll | Pagination |
|---|---|---|
| Query resource hold time | Potentially the entire job. | Each page runs a shorter query. |
| Transaction | Usually must stay open during cursor consumption. | Can be split into short transactions. |
| Mid-job retry | Needs custom checkpoints; old cursor may be lost. | Easy with keyset cursor or page token. |
| Memory if handled well | Can be low. | Bounded by page size. |
| Snapshot consistency | Depends on transaction isolation/cursor. | Can vary between pages if data changes. |
| Complexity | Resource closing, driver behavior, L1 cache. | Choosing pagination strategy, stable order. |

Streaming suits linear jobs that are not excessively long in environments with controlled connections/transactions. Pagination suits long-running, retryable jobs, or systems needing connection-pool fairness across concurrent requests.

## 29. Offset Pagination and Its Limits

Reading page by page:

~~~java
int pageSize = 500;
int offset = 0;

while (true) {
    List<OrderExportRow> page = session.createQuery(
        """
        select new com.example.reporting.OrderExportRow(
            o.id, o.orderNumber, o.createdAt
        )
        from PurchaseOrder o
        order by o.id
        """,
        OrderExportRow.class
    )
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();

    if (page.isEmpty()) {
        break;
    }

    page.forEach(this::exportRow);
    offset += page.size();
}
~~~

Each query returns at most `pageSize` DTO rows, making memory easier to bound if references are not retained. However, deep `OFFSET` values pay a cost skipping rows. Moreover, rows inserted or deleted between pages can cause duplicates or skipped rows.

## 30. Keyset Pagination for Long-Running Jobs

If IDs increase monotonically, an easily checkpointed approach:

~~~java
long lastId = 0L;
int pageSize = 500;

while (true) {
    List<OrderExportRow> page = session.createQuery(
        """
        select new com.example.reporting.OrderExportRow(
            o.id, o.orderNumber, o.createdAt
        )
        from PurchaseOrder o
        where o.id > :lastId
        order by o.id asc
        """,
        OrderExportRow.class
    )
    .setParameter("lastId", lastId)
    .setMaxResults(pageSize)
    .getResultList();

    if (page.isEmpty()) {
        break;
    }

    for (OrderExportRow row : page) {
        exportRow(row);
        lastId = row.id();
    }

    // Can persist checkpoint lastId once the batch is confirmed.
}
~~~

Keyset pagination avoids deep `OFFSET` costs and resumes cleanly after crashes. Still, it **does not automatically provide an immutable snapshot**: rows inserted/updated/deleted mid-run can still affect results. If a consistent snapshot is needed, design appropriate transaction isolation, cutoff timestamps/versions, or snapshot/export strategies.

If IDs can be negative or non-monotonic, do not start at 0 by default; use a nullable cursor or domain-appropriate marker.

## 31. Long-Lived Transactions When Streaming

Cursors typically require the database connection and transaction to stay open throughout consumption. For exports lasting tens of minutes, this can:

- Hold a connection pool slot for a long time.
- Hold a transaction snapshot open for a long time.
- Increase database pressure (e.g., MVCC cleanup/vacuum in PostgreSQL depending on isolation and active snapshots).
- Risk timeouts, network drops, or cursor termination.
- Increase lock contention if the query uses lock clauses.
- Starve other requests waiting for connections in small pools.

Do not try to solve every large job with a multi-hour `Stream`. When work can be partitioned, use keyset pagination with short transactions, checkpoints, and retries.

### Reading from a Snapshot

If the business requires "orders as of time T", define the snapshot criterion explicitly. A `REPEATABLE READ` transaction on supporting DBs can provide an intra-transaction snapshot, but holding transactions open long has costs. Another approach is creating a snapshot/export job with a cutoff, revision, or staging table. Weigh consistency, resource usage, and retryability—not just RAM.

## 32. Do Not Use parallel() on a Query Stream

Wrong approach:

~~~java
try (Stream<PurchaseOrder> stream = query.stream()) {
    stream.parallel().forEach(this::process);
}
~~~

Hibernate `Session`/JPA `EntityManager` are not thread-safe; standard JDBC `ResultSet`/cursors are likewise unsafe for multi-threaded access over the same query stream.

Even though Java `Stream` lets you switch the pipeline to parallel, processing entities tied to the same `Session` across threads causes race conditions, broken lazy loading, and invalid JDBC access.

If parallel processing is desired:

1. Read data into **immutable, Session-independent DTOs** in moderate batches.
2. Close the cursor/transaction or separate ownership cleanly.
3. Hand DTO batches to worker threads.
4. Each worker opens its own transaction/`EntityManager` if DB access is needed.
5. Throttle concurrency/backpressure to avoid exhausting CPU, memory, and connection pools.

Never share a `Session` across threads.

## 33. Avoiding Uncontrolled Lazy Loading in Loops

Example:

~~~java
try (Stream<PurchaseOrder> stream = query.stream()) {
    stream.forEach(order -> {
        String customerName = order.getCustomer().getName();
        writeCsvRow(order.getId(), customerName);
    });
}
~~~

If `customer` is `LAZY`, every row can trigger an extra `SELECT`, causing N+1 queries. Over 100,000 rows, this can become 100,001 SQL statements or more.

Options:

- Use a projection joining the exact columns needed for export.
- Use entity graphs/batch fetching if suitable and tested.
- For to-one associations, consider `join fetch` in the query when it does not multiply cardinality.
- For collection fetch joins, **avoid combining them arbitrarily with stream/scroll**, because result rows multiply, collection assembly is complex, and Hibernate versions impose restrictions.

DTO join example:

~~~java
record OrderCustomerRow(Long id, String customerName) {}

Query<OrderCustomerRow> query = session.createQuery(
    """
    select new com.example.reporting.OrderCustomerRow(
        o.id, c.name
    )
    from PurchaseOrder o
    join o.customer c
    order by o.id
    """,
    OrderCustomerRow.class
);
~~~

Keep projections focused on the data being processed without triggering lazy loading after entities are detached.

## 34. Why Collection Fetch Joins Do Not Mix Well with Stream/Scroll

Suppose an order has multiple detail lines:

~~~sql
select distinct o
from PurchaseOrder o
join fetch o.lines
order by o.id
~~~

At the SQL level, each `PurchaseOrder` can span multiple rows corresponding to each `OrderLine`. Hibernate must aggregate rows into collections, handle identity/deduplication, and ensure each parent collection is complete.

A row-by-row forward-only cursor **does not** naturally equate to a stream of fully hydrated parent entities with all child rows. Hibernate may disallow or warn on combinations of stream/scroll with collection fetch joins; newer versions may restrict this further.

Safer approaches for exports:

- Query flat DTO rows (`orderId`, `lineId`, `sku`, ...) and group in order inside the consumer with bounded memory.
- Use keyset pagination on parent IDs and query children in batches.
- Avoid holding full parent + collection graphs for hundreds of thousands of parents.

## 35. Handling Exceptions While Reading

Row 10,000 might cause the consumer to throw an exception:

~~~java
try (Stream<PurchaseOrder> stream = query.stream()) {
    stream.forEach(order -> {
        if (invalid(order)) {
            throw new IllegalStateException("Invalid order " + order.getId());
        }
        exportOrder(order);
    });
}
~~~

`try-with-resources` still invokes `stream.close()` when an exception is thrown. Still, business questions remain:

- Will the transaction roll back? Depends on transaction manager, exception type, and rollback rules.
- Must partially written CSV/files/external output be deleted?
- From which row can retries resume without duplicates?
- Must the `Writer`/`OutputStream` be closed?
- If the JDBC driver disconnected, is the `Session` still usable?

Never keep using a `Session` after a serious JDBC/Hibernate exception without handling transaction/`Session` lifecycle per provider guidance. Usually you must roll back and terminate the unit of work.

## 36. Closing a Stream Does Not Equal Rollback/Commit

Application-managed transaction example:

~~~java
EntityManager em = entityManagerFactory.createEntityManager();

try {
    em.getTransaction().begin();

    TypedQuery<PurchaseOrder> query = em.createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    );

    try (Stream<PurchaseOrder> stream = query.getResultStream()) {
        stream.forEach(this::exportOrder);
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
~~~

In this example:

- The inner `try` closes the `Stream`.
- `commit()`/`rollback()` settles the transaction.
- `em.close()` closes the application-managed `EntityManager`.

If closing the `Stream` throws an exception, `catch`/`finally` still executes cleanup. Production code should handle exceptions if rollback/close itself fails, yet **ownership across the three resources remains distinct**.

With container-managed or Spring-managed `EntityManager`, do not call `em.close()` yourself; let the framework close it per scope.

## 37. Closing Resources in Reverse Order When Opening a Session Manually

When opening a Hibernate `Session` and transaction manually:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        Query<PurchaseOrder> query = session.createQuery(
            "select o from PurchaseOrder o order by o.id",
            PurchaseOrder.class
        );
        query.setFetchSize(200);
        query.setReadOnly(true);

        try (ScrollableResults<PurchaseOrder> cursor =
                 query.scroll(ScrollMode.FORWARD_ONLY)) {

            while (cursor.next()) {
                exportOrder(cursor.get());
            }
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.getStatus().canRollback()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

This illustrates that the transaction spans cursor consumption, the cursor closes before `commit`, and the `Session` closes last. Transaction status check APIs may vary across Hibernate versions; in production, use the method/status enum matching your chosen version.

Never leave a `Session` open outside a `try` block without a clear owner responsible for closing it.

## 38. Closing Streams in REST Exports

Suppose a Controller returns a streaming HTTP response. In some frameworks, the response-writing callback executes **after the controller/service transaction has already ended**.

Easy mistake:

~~~java
@Transactional(readOnly = true)
public Stream<PurchaseOrder> getOrdersForResponse() {
    return repository.streamByStatus(OrderStatus.SHIPPED);
}
~~~

Returning a `Stream` directly risks the cursor outliving the transaction.

Safer designs:

- Start the transaction **when the callback actually executes** if the framework supports it and you control the lifecycle.
- Or export in batches via a service, each batch in a short transaction, writing to the response writer with backpressure.
- Ensure the `Stream`/cursor closes in the same callback where it is opened.
- Stop reading and close resources if the client disconnects; never hold connections waiting indefinitely on a slow output stream.

Spring pseudocode example:

~~~java
StreamingResponseBody body = outputStream -> {
    // Call a service that manages its own transaction and stream inside the callback.
    exportService.writeCsvTo(outputStream);
};
~~~

Ensure `exportService.writeCsvTo()` executes with an active transaction while consuming the query; Spring proxy/invocation paths must be configured properly. Do not open a JDBC stream inside a controller method and return it after the transaction closes.

## 39. Backpressure: Slow Consumers Hold Connections Open

Even if Hibernate fetches rows efficiently, if the consumer works slowly:

~~~java
stream.forEach(order -> {
    remoteApi.send(order);  // Can take hundreds of ms per row.
});
~~~

the DB connection/cursor stays held open while waiting on the network. This easily exhausts the pool when multiple tasks run concurrently.

Solutions:

1. Decouple **batched DB reads** from remote API calls.
2. Push DTO batches into a bounded queue.
3. Close the DB cursor/transaction before executing slow external work whenever possible.
4. Use an outbox or job queue when delivery guarantees are needed.
5. Persist checkpoints for retries rather than holding transactions open for hours.

Never use an unbounded queue to "solve" holding cursors open: that merely trades connection exhaustion for a JVM `OutOfMemoryError`.

## 40. JDBC Timeouts and Mid-Stream Cancellation

Large reads are vulnerable to:

- Statement/query timeouts.
- Network/socket timeouts.
- Transaction timeouts.
- Connection pool max-lifetime/idle timeouts.
- DB server cursor timeouts and session termination.
- Client cancellation.

Hibernate `Query` provides a query timeout configuration API in supporting versions, or JPA query hints can be used depending on provider:

~~~java
query.setTimeout(60); // Hibernate Query API: unit is usually seconds.
~~~

Do not confuse this with `jakarta.persistence.query.timeout`, which is normally defined in **milliseconds** in JPA hints; enforcement depends on provider, driver, and database.

On timeout or cancellation, `try-with-resources` must still close the cursor/`Stream`. The transaction may need to roll back. Never assume an open stream remains usable after a JDBC exception.

## 41. Streams and Connection Pool Management

An application has a pool of 10 JDBC connections. If 10 concurrent exports each hold a connection for 20 minutes, other requests may block even when CPU is idle.

To avoid this:

- Limit concurrent streaming jobs.
- Enforce maximum job/connection durations and monitor them.
- Use pagination if each job runs long.
- Use a dedicated worker pool/datasource or scheduling when appropriate.
- Offload large reports to queue-managed background jobs when the product allows.
- Observe connection acquisition time, active/idle pool metrics, DB active sessions, and open cursor counts.

Saving heap via streaming can **trade off against connection hold time**. Optimize both application and DB, not just a single resource.

## 42. Counting Rows and Showing Progress

When displaying a progress bar, do not force a `Stream` to iterate everything solely to count:

~~~java
long count = query.getResultStream().count();
~~~

`count()` is a terminal operation that consumes the `Stream`; the stream still must be closed, and the DB/JDBC/ORM must read all results instead of leveraging `COUNT(*)`.

If you need a total record count, run a separate aggregate query:

~~~java
Long total = entityManager.createQuery(
    """
    select count(o)
    from PurchaseOrder o
    where o.status = :status
    """,
    Long.class
)
.setParameter("status", OrderStatus.SHIPPED)
.getSingleResult();
~~~

Then run the `Stream` query with the same predicate to process rows. Note that total `COUNT` and exported row count can differ if data changes between the two queries; that depends on isolation/snapshot behavior.

Report progress in batches rather than logging every row:

~~~java
long processed = 0;
try (ScrollableResults<PurchaseOrder> cursor =
         query.scroll(ScrollMode.FORWARD_ONLY)) {
    while (cursor.next()) {
        exportOrder(cursor.get());
        processed++;
        if (processed % 1000 == 0) {
            reportProgress(processed);
        }
    }
}
~~~

## 43. Does Reading Everything Mean Every Row Was Processed Correctly?

Not necessarily. During exports or syncs:

- A row may be read while writing to a file or remote API fails.
- The consumer may throw an exception after generating partial output.
- The app may crash after row N before saving a checkpoint.
- Retries may re-read rows sent earlier.
- Concurrent changes may alter the snapshot between retries.

Thus, `Stream`/`ScrollableResults` **only solves the result-reading mechanism**; it does not provide exactly-once processing, a transactional outbox, or resumable exports by itself.

For retryable jobs, use idempotent writes, unique-key checkpoints, clear batch boundaries, and verify transactions at each step.

## 44. Decision Flow: Stream, Scroll, or Pagination?

~~~mermaid
flowchart TD
    A["Need to read many results"] --> B{"Small set, RAM sufficient?"}
    B -- "Yes" --> C["getResultList()"]
    B -- "No" --> D{"Need checkpoints/retries, very long job?"}
    D -- "Yes" --> E["Keyset pagination + batches"]
    D -- "No" --> F{"Need explicit cursor control?"}
    F -- "Yes" --> G["ScrollableResults + FORWARD_ONLY"]
    F -- "No" --> H["Query Stream"]
    G --> I["Transaction + fetchSize + readOnly"]
    H --> I
    I --> J["try-with-resources"]
    J --> K["Choose DTO / clear / detach as needed"]
    K --> L["Measure memory, connections, DB cursors"]
~~~

Choose based on **job duration, retryability, transaction hold time, memory, consistency, and cursor control needs**.

## 45. Complete Example: HQL Stream Exporting CSV with DTOs

Suppose you have declared:

~~~java
package com.example.reporting;

public record OrderCsvRow(
    Long id,
    String orderNumber,
    LocalDateTime createdAt,
    OrderStatus status
) {}
~~~

Spring service example:

~~~java
@Service
public class OrderCsvExportService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public void exportSince(LocalDateTime from, Writer target) {
        Session session = entityManager.unwrap(Session.class);

        Query<OrderCsvRow> query = session.createQuery(
            """
            select new com.example.reporting.OrderCsvRow(
                o.id, o.orderNumber, o.createdAt, o.status
            )
            from PurchaseOrder o
            where o.createdAt >= :from
            order by o.id asc
            """,
            OrderCsvRow.class
        );

        query.setParameter("from", from);
        query.setFetchSize(250);
        query.setReadOnly(true);

        try (Stream<OrderCsvRow> stream = query.stream()) {
            stream.forEach(row -> writeCsvRow(target, row));
        }

        // Writer is owned by caller, so do not close it here.
    }

    private void writeCsvRow(Writer target, OrderCsvRow row) {
        try {
            target.write(row.id().toString());
            target.write(',');
            target.write(escapeCsv(row.orderNumber()));
            target.write(',');
            target.write(row.createdAt().toString());
            target.write(',');
            target.write(row.status().name());
            target.write('\n');
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    private String escapeCsv(String value) {
        String escaped = value.replace("\"", "\"\"");
        return "\"" + escaped + "\"";
    }
}
~~~

Pattern highlights:

- DTO projection avoids hydrating full managed entities.
- `setFetchSize(250)` is only a hint to the JDBC driver.
- The `Stream` is opened, read, and closed inside the transaction.
- The `Writer` belongs to the caller; the service does not close it.
- Quote escaping in CSV formats fields containing commas, quotes, or newlines per standard CSV rules.

**CSV injection note:** If CSV fields originate from user input and are opened in spreadsheet software, cells starting with formula characters (`=`, `+`, `-`, `@`) may be evaluated by the spreadsheet app. Standard CSV escaping does not prevent formula injection; apply a dedicated encoding/sanitization policy when exporting untrusted data for Excel/Sheets.

## 46. Complete Example: Scrolling and Managing the Entity Context

~~~java
@Service
public class OrderAuditService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public long auditAll(Long minId) {
        Session session = entityManager.unwrap(Session.class);

        Query<PurchaseOrder> query = session.createQuery(
            """
            select o
            from PurchaseOrder o
            where o.id >= :minId
            order by o.id asc
            """,
            PurchaseOrder.class
        );

        query.setParameter("minId", minId);
        query.setReadOnly(true);
        query.setFetchSize(200);

        long total = 0;

        try (ScrollableResults<PurchaseOrder> cursor =
                 query.scroll(ScrollMode.FORWARD_ONLY)) {

            while (cursor.next()) {
                PurchaseOrder order = cursor.get();

                checkInvariant(order);
                total++;

                if (total % 200 == 0) {
                    session.clear();
                }
            }
        }

        return total;
    }

    private void checkInvariant(PurchaseOrder order) {
        // Read only already-hydrated scalar properties.
    }
}
~~~

This pattern assumes a dedicated transaction/`Session` for auditing with no pending writes to keep. Calling `session.clear()` in a persistence context shared with other operations can discard unflushed edits; in that case, isolate the `Session`, use projections, or detach selectively.

If the audit runs very long, switch to keyset pagination and batched transactions instead of holding one cursor open.

## 47. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Connection pool gradually exhausts | `Stream`/`ScrollableResults` not closed; export holds connection too long. | `try-with-resources`; limit concurrency; paginate. |
| `LazyInitializationException` | `Stream` consumed after `Session`/transaction closed, or entity detached. | Consume within valid scope; use DTOs for required data. |
| RAM still grows despite stream | Driver buffers rows or Hibernate first-level cache retains entities. | Fetch size/driver config; DTOs; detach/clear; paginate. |
| `OutOfMemoryError` on `collect(toList())` | Materialized the whole `Stream`. | Process row by row; do not collect all. |
| Query unusually slow | N+1 lazy loading or huge sort/missing index. | Projections, query plan, indexes, avoid collection fetch joins. |
| Results differ between runs | Missing stable `ORDER BY` or mutating data. | Add tie-breaker and suitable snapshot/checkpoint. |
| JDBC cursor closes unexpectedly | Transaction ended before consumer. | Keep transaction active while reading. |
| `setFetchSize()` does not lower memory | Driver ignores hint; auto-commit/config mismatch. | Check exact JDBC driver docs and measure. |
| `clear()` discards edits | `Session` had unflushed dirty entities. | Do not clear a `Session` with writes to keep; isolate read-only `Session`. |
| Row processing failure leaks connection | `close()` not inside `finally`/`try-with-resources`. | Close resources on all exit paths. |
| `parallel()` stream fails randomly | `Session`/`ResultSet` not thread-safe. | Iterate sequentially; parallelize detached DTO batches. |
| Report runs for hours | Cursor/transaction open too long; slow consumer. | Keyset pagination + checkpoint; never call remote APIs inside cursor. |

## 48. Debugging and Performance Measurement

Do not stop at seeing `Stream` or `ScrollableResults` in code; measure:

- Peak heap / retained memory and managed entity entry counts.
- Total rows consumed.
- Transaction open duration and JDBC connection hold duration.
- Connection pool active/idle/wait metrics.
- Network round trips / fetch batches if exposed by driver/DB.
- Query execution plan, index usage, and sort cost.
- SQL statement count caused by lazy loading.
- Consumer processing time per batch.
- Open `ResultSet`/cursors in the DB (using DB observability tools).
- Timeout/cancellation and retry rates.

Hibernate provides SQL logging and statistics; logger names depend on version. For Hibernate 6/Spring Boot:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Bind logging can expose sensitive data; enable selectively. SQL logs alone do not prove how many rows the JDBC driver buffered; use profilers, JDBC metrics, and database monitoring to verify true streaming.

## 49. Testing Resource-Closing Responsibilities

Important integration test scenarios:

1. Read an entire `Stream` inside `try-with-resources` and assert results.
2. Call `findFirst()` or `break` early, verifying closing still executes.
3. Have the consumer throw an exception mid-way and verify no connections leak.
4. Read inside an active transaction and test outside-transaction behavior per driver config.
5. Test `setFetchSize` against a production-like DB.
6. Measure memory across 10,000, 100,000, and 1,000,000 rows (using appropriate test data).
7. Compare entity streaming, DTO streaming, and pagination.
8. Verify `clear()`/`detach()` does not discard pending writes.
9. Test lazy associations and collection fetch joins.
10. Run concurrent exports under a constrained connection pool to observe blocking.

**Use a production-like database** when outcomes depend on cursor behavior. In-memory H2 does not necessarily reflect PostgreSQL/MySQL/Oracle JDBC fetching or transaction requirements.

## 50. Practice Exercises

### Exercise 1 — Comparing getResultList and getResultStream

Write two versions of the same query fetching orders by ID: one using `getResultList()`, one using `getResultStream()` with `try-with-resources`. Run on a large dataset and observe memory rather than guessing from API names.

### Exercise 2 — ScrollableResults FORWARD_ONLY

Use `query.scroll(ScrollMode.FORWARD_ONLY)`. Count rows read and close the cursor with `try-with-resources`. Test breaking early when hitting a target ID.

### Exercise 3 — Transaction Scope

In Spring, write a `@Transactional(readOnly=true)` service method that consumes a `Stream` inside the method. Then try returning the `Stream` out of the service and explain the risk of premature connection/transaction closure.

### Exercise 4 — Fetch Size on a Real Driver

Use PostgreSQL JDBC or your target driver. Compare `fetchSize=0`, 100, and 1000 (within an appropriate transaction), measuring peak memory, network, and resource usage. Note that drivers may not treat fetch size as a hard cap.

### Exercise 5 — First-Level Cache

Query a large entity set via cursor and measure memory. Next, enable `setReadOnly(true)` and batch `session.clear()` in a read-only `Session`; observe the difference. Explain the risk of calling `clear()` when the `Session` holds pending changes.

### Exercise 6 — DTO Projection

Replace the entity result with a record DTO containing only ID, order number, and `createdAt`. Stream DTOs to CSV. Explain why this reduces persistence context overhead.

### Exercise 7 — Lazy Associations

Inside the consumer, access a lazy association. Enable SQL logging to spot N+1 queries. Replace with an appropriate `JOIN` projection and compare SQL statement counts.

### Exercise 8 — Stream vs. Keyset Pagination

Design a 3-million-row export job supporting retries and checkpoint resume. Explain why pagination can beat holding a transaction/cursor open for hours.

### Exercise 9 — Exceptions and Cleanup

Have the consumer throw an exception on row 25. Confirm `try-with-resources` closes the cursor/`Stream`; distinguish JDBC cleanup, transaction rollback, and output file cleanup.

### Exercise 10 — Concurrency

Run multiple concurrent exports against a small pool and observe connection acquisition wait times. Propose concurrency limits and batch splitting.

## 51. Pre-Use Checklist for Stream or ScrollableResults

**API**

- [ ] Using genuine `getResultStream()`/`stream()` or `scroll()`, not `getResultList().stream()` when avoiding list materialization.
- [ ] Identified whether JPA-portable API or Hibernate-specific API is used.
- [ ] Stream/cursor has an explicit `try-with-resources` scope.
- [ ] Not returning a `Stream` outside its transaction/lifecycle without clear ownership.

**JDBC / Transaction**

- [ ] Transaction remains active throughout reading if required by driver/cursor.
- [ ] Verified whether the driver actually fetches incrementally.
- [ ] Fetch size is configured and measured; not confused with `setMaxResults()`.
- [ ] Not holding connections open during slow consumer network calls.
- [ ] Timeouts/cancellations and cleanup paths are defined.

**Memory / Lifecycle**

- [ ] Selecting only required fields; considered DTO projection.
- [ ] Entity read-only behavior is clearly defined.
- [ ] First-level cache cannot grow unbounded, or safe `clear`/`detach` strategy exists.
- [ ] Not accumulating results with `toList()` or `groupingBy()` when streaming is intended.
- [ ] Not calling `parallel()` on a `Session`/cursor stream.
- [ ] No N+1 queries from lazy associations.
- [ ] Not arbitrarily mixing scroll/stream with collection fetch joins.

**Correctness**

- [ ] Stable `ORDER BY` when ordering matters.
- [ ] Checkpoints/retries in place for long, interruptible jobs.
- [ ] Isolation/snapshot semantics understood if data mutates during reads.
- [ ] Resource owners clear: `Stream`, cursor, EM/`Session`, transaction, and output `Writer`.
- [ ] Integration tests run against the production-equivalent database and driver.

## 52. Frequently Asked Questions

**1. Does a Stream close automatically when `forEach()` finishes?**  
Do not rely on that. Java `Stream` terminal operations do not guarantee calling `close()`. Hibernate/JPA query streams can hold JDBC resources, so always use `try-with-resources` even when reading to completion.

**2. Is `stream.limit(100)` the same as SQL `LIMIT 100`?**  
No. `limit(100)` is a Java `Stream` operation; Hibernate/DB may already have executed the query and opened a cursor for a large set. If you only need 100 rows, use `query.setMaxResults(100)` or SQL `LIMIT`/`OFFSET`.

**3. Does `fetchSize=500` mean Hibernate only keeps 500 entities?**  
No. Fetch size is a JDBC hint; the first-level cache can still retain hydrated entities. Use DTOs, read-only mode, `detach`/`clear`, or pagination as needed.

**4. If `@Transactional(readOnly=true)` is present, do I still need to close the Stream?**  
Yes. Transaction boundaries and `Stream.close()` are separate responsibilities. Relying on transaction end to clean up keeps the `ResultSet` open longer than necessary.

**5. Can a Spring Data Repository return a Stream?**  
Yes, if supported by the repository/provider, provided the caller closes the `Stream` and consumes it inside an active transaction/context. Never return it out of a service transaction to consume in an arbitrary controller.

**6. Can I parallelize with `parallel()`?**  
Do not do this on a stream tied to a Hibernate `Session` or JDBC `ResultSet`. `Session` is not thread-safe. Extract independent DTO batches and give each worker its own transaction/`Session`.

**7. Should I always use `scroll` instead of `stream`?**  
No. `Stream` is convenient for sequential pipelines; `ScrollableResults` is convenient for explicit loop/cursor control. Both require resource management. For long jobs needing retries, pagination may be better.

**8. Why does OOM still happen when using `ScrollableResults`?**  
The driver may be buffering results, the first-level cache may retain entity objects, the consumer may retain references, or the query may fetch large associations. Measure each layer instead of blaming `ScrollableResults`.

**9. Does closing a Stream commit the transaction?**  
No. Closing query result resources and committing/rolling back a transaction are distinct actions. With application-managed transactions, commit/rollback explicitly; with Spring/JTA, the framework manages transaction scope.

**10. What if the client cancels a CSV download?**  
Export code should stop the consumer, close the `Stream`/cursor, and clean up transaction and output resources. In HTTP streaming models, design explicitly when callbacks run and who owns the transaction.

## 53. Summary

~~~mermaid
flowchart TD
    A["Querying many rows"] --> B{"Can paginate/retry?"}
    B -- "Long job, needs checkpoint" --> C["Keyset pagination in batches"]
    B -- "Needs continuous cursor scan" --> D{"Which API?"}
    D -- "Java pipeline" --> E["Stream<T>"]
    D -- "Cursor control" --> F["ScrollableResults<T>"]
    E --> G["Active Transaction / EntityManager"]
    F --> G
    G --> H["Fetch size + driver configuration"]
    H --> I["DTO or read-only + L1 cache strategy"]
    I --> J["Sequential processing, no parallel"]
    J --> K["try-with-resources: close"]
    K --> L["Commit/rollback + close Session if owned"]
~~~

**`Stream` and `ScrollableResults` are not merely two iteration syntaxes.** They represent choices about **JDBC result lifecycles, transaction/connection hold durations, and persistence context memory management**.

Safe patterns to remember:

~~~java
try (Stream<MyRow> stream = query.getResultStream()) {
    stream.forEach(this::processOneRow);
}
~~~

or:

~~~java
try (ScrollableResults<MyRow> cursor =
         query.scroll(ScrollMode.FORWARD_ONLY)) {
    while (cursor.next()) {
        processOneRow(cursor.get());
    }
}
~~~

Close resources explicitly, consume within an active transaction/session scope, configure fetch size for your actual driver, and avoid accumulating entire result sets in memory. When jobs run too long or require retries, consider keyset pagination to shorten connection hold times and build resumable processing.
