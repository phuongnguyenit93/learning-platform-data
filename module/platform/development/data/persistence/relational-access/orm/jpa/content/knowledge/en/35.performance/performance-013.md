# Distinguishing Result-Stream APIs from How Providers Actually Load Data

A JPA query returning one million records can consume large amounts of memory. Seeing `getResultList()` return a `List`, developers frequently replace it with `getResultStream()` because `Stream` in Java suggests sequential, lazy, element-by-element processing. However, **returning `Stream<T>` does not guarantee the database sends only part of the result at a time, that the provider avoids materializing the full result set, or that the persistence context stops accumulating entities**.

What must be separated are **three independent layers**:

1. **Java-layer API:** `getResultStream()`, `getResultList()`, `Stream.map/filter/limit`, and `Stream.close()`.
2. **JPA provider/ORM:** Hibernate or another provider deciding whether to build a list first or use scrolling/cursors, hydrating entities/DTOs, managing the identity map, batch loading, and flushing/dirty checking.
3. **JDBC driver and database:** `ResultSet`, `fetchSize`, server-side cursors, wire protocols, transactions/autocommit, prefetching, and connection hold duration.

An API named "stream" only describes how **the caller consumes results**; it is insufficient to infer the underlying mechanics at the two layers below.

This lesson moves from core principles, Spring/JPA/Hibernate examples, and PostgreSQL/MySQL specifics to keyset/chunk pagination, SQL verification, telemetry, and memory experiments. Extension details are explicitly marked **Hibernate-specific**; JDBC cursor behavior depends on driver, database, version, and settings and must always be measured on your real system.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the *Java Stream API* from a *database cursor/streaming result set*.
2. Explain why `Query.getResultStream()` does not automatically lower heap usage.
3. Understand the conceptual default implementation `getResultList().stream()` that can exist at the JPA spec layer.
4. Know how providers like Hibernate override streaming using scrollable results.
5. Explain `JDBC fetch size` as a hint for receiving rows rather than SQL `LIMIT`.
6. Recognize the roles of JDBC drivers, autocommit, transactions, and server-side cursors.
7. Identify when `ResultSet.TYPE_FORWARD_ONLY` is insufficient to prove incremental reading.
8. Write consumers using `try-with-resources` to close `Stream`s reliably.
9. Ensure `EntityManager`/transactions/connections live long enough for consumption.
10. Avoid returning `Stream<Entity>` across boundaries where the persistence context closes.
11. Distinguish fetch size, JDBC batching, Hibernate `@BatchSize`, and JPQL `setMaxResults`.
12. Understand the risks of `collect(toList)`, `sorted()`, `distinct()`, `groupingBy()`, and `parallel()` on huge streams.
13. Push `WHERE`, `ORDER BY`, `LIMIT`, and aggregations down to the database when suitable.
14. Understand why streaming entities can still bloat the **first-level cache/persistence context**.
15. Know when to choose DTO/scalar projections instead of managed entities.
16. Use Hibernate `scroll(ScrollMode.FORWARD_ONLY)` when needing a more explicit cursor API.
17. Choose persistence-context controls such as read-only mode, `detach`/`clear`, or `StatelessSession` when fitting.
18. Separate one streaming query from multiple lazy N+1 queries.
19. Avoid `JOIN FETCH` over multiple collections inflating SQL row counts inside a stream.
20. Apply keyset pagination or chunked processing to bound data, memory, and connection lifetimes.
21. Understand why keyset pagination does not yield snapshot consistency across multiple transactions.
22. Evaluate large exports/reports and the danger of holding DB connections during slow HTTP downloads.
23. Design integration tests that uncover provider materialization and driver buffering.
24. Measure peak heap, GC, JDBC rows, SQL counts, fetch round trips, and transaction duration.
25. Choose appropriately among `List`, `Stream`, `scroll`, pagination, DTOs, and JDBC.

---

## 2. Scenario: Exporting a Huge Order List

Suppose an application must export 2 million orders:

```text
purchase_orders
  id
  order_code
  created_at
  status
  grand_total
  version
```

Loading everything eagerly:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o ORDER BY o.id",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    export(order);
}
```

Issues:

- Can hold a huge list in heap.
- ORM can manage vast numbers of entity instances and snapshots inside the persistence context.
- Not every response/export needs all columns of an entity.
- Accessing associations inside the loop can trigger secondary SQL queries.
- A single transaction/connection stays open for the entire export if designed carelessly.

A developer switches to:

```java
try (Stream<PurchaseOrder> stream = em.createQuery(
        "SELECT o FROM PurchaseOrder o ORDER BY o.id",
        PurchaseOrder.class
    ).getResultStream()) {

    stream.forEach(this::export);
}
```

This improves **how the consumer is written**, yet proves neither that rows stream incrementally from the database nor that heap remains flat.

---

## 3. Three Layers Along the Data Path

```text
                       APPLICATION CODE
                Query.getResultStream()
                       Stream.forEach()
                              |
                              v
                         JPA PROVIDER
                  Hibernate / EclipseLink / ...
                      Query execution plan
               Entity hydration, persistence context
                 List or scroll/result iterator
                              |
                              v
                          JDBC DRIVER
                PreparedStatement + ResultSet
                  fetchSize / cursor / buffering
                              |
                              v
                           DATABASE
                     SQL execution plan
                   server cursors / result rows
                              |
                              v
                        NETWORK / JVM
                Rows/batches crossing connection
```

Each layer controls different decisions:

| Layer | Typical Decisions | What It Does Not Guarantee |
|---|---|---|
| Java Stream | Consumer traversal, intermediate/terminal ops | Does not force DB cursors |
| JPA provider | List vs. scroll, entity/DTO hydration, session state | Does not stop JDBC driver buffering |
| JDBC driver | Fetch/prefetch, wire protocol, cursor handling | Does not clear ORM first-level cache |
| Database | Query execution, sorts/aggregates, locks/snapshots | Does not treat Java `Stream.limit()` as SQL `LIMIT` |
| Transaction | Isolation, connection lifetime, commit/rollback | `readOnly` does not set fetch size automatically |

**Conclusion:** To know whether genuine streaming occurs, inspect **both the implementation and observed execution behavior**.

---

## 4. How Do `getResultList()` and `getResultStream()` Differ?

JPA provides:

```java
List<PurchaseOrder> list =
    query.getResultList();
```

and, since JPA 2.2:

```java
Stream<PurchaseOrder> stream =
    query.getResultStream();
```

### 4.1. Contract of `getResultList()`

Results are returned as a Java list. From the caller's perspective, all list elements are ready in memory. Providers may optimize internally, yet large result lists induce substantial memory pressure, especially with managed entities.

### 4.2. Contract of `getResultStream()`

Returns a `java.util.stream.Stream` for iterating over results. **The JPA standard does not compel every provider to use server-side cursors or constant heap** merely because the return type is `Stream`.

A conceptual default implementation can simply be:

```java
default Stream<?> getResultStream() {
    return getResultList().stream();
}
```

Hence if a provider lacks a dedicated streaming implementation, **the entire list can be materialized before the caller reads the first element**.

### 4.3. Providers May Override

In matching versions, Hibernate implements streams via scrollable results. Even then, this neither guarantees the DB driver transmits incrementally nor prevents persistence context growth.

### 4.4. Do Not Infer Performance from Return Types

```java
Stream<T> != server-side cursor guarantee
List<T>   != always worst possible strategy
```

A query bounded to 20 rows returning a `List` is usually safer and simpler than a multi-hour stream.

---

## 5. "Lazy" in Java Does Not Mean "Lazy" in the Database

Java Streams distinguish two operation families.

**Intermediate operations** compose a pipeline:

```java
stream
    .filter(row -> row.isActive())
    .map(row -> row.getId());
```

**Terminal operations** drive execution:

```java
stream.forEach(this::process);
stream.count();
stream.collect(Collectors.toList());
```

However, pipeline laziness says nothing about **when the provider ran the SQL and fetched rows**.

### 5.1. Straightforward Example

```java
Stream<PurchaseOrder> stream =
    query.getResultList().stream();
```

The Java Stream has not been consumed yet, while the entire list already finished loading inside `getResultList()`.

### 5.2. Conversely, When a Provider Uses Cursors

A cursor-backed stream can defer entity hydration per row until terminal consumption advances. Even then, the driver may prefetch batches and the database may already have sorted or aggregated the entire dataset before emitting row one.

### 5.3. Three Distinct Meanings of "Lazy"

| Term | Meaning |
|---|---|
| Java Stream lazy evaluation | Intermediate operations run only when driven by a terminal operation |
| JPA lazy association fetching | Associations/proxies/collections load on access per fetch plan |
| JDBC incremental fetching | Driver receives results in chunks instead of buffering everything |

An app can have a lazy Java Stream with **zero** incremental JDBC fetching—or have streaming JDBC rows while accessing lazy associations triggers N+1 queries.

---

## 6. JDBC `ResultSet`: The Critical Bridge

JDBC exposes `PreparedStatement` and `ResultSet`:

```java
try (PreparedStatement ps = connection.prepareStatement(
         "SELECT id, order_code FROM purchase_orders ORDER BY id",
         ResultSet.TYPE_FORWARD_ONLY,
         ResultSet.CONCUR_READ_ONLY)) {

    ps.setFetchSize(200);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            String code = rs.getString("order_code");
            process(id, code);
        }
    }
}
```

The code expresses the intent of **forward-only, row-by-row traversal over a `ResultSet`**.

### 6.1. Forward-Only Does Not Guarantee Server Cursors

`TYPE_FORWARD_ONLY` describes traversal direction; it does not force drivers to leave unbuffered rows on the server. Drivers can still buffer the entire result set client-side depending on config and DB protocol.

### 6.2. `fetchSize` Is Not SQL `LIMIT`

`ps.setFetchSize(200)` is a **hint** telling the driver how many rows to retrieve per round trip when supported.

It **does not limit total rows returned**. If 2 million rows match and the consumer drains the stream, all 2 million rows traverse the wire.

### 6.3. Drivers Interpret Hints Differently

JDBC fetch size is a hint whose effect depends on driver, mode, and database. Some drivers require non-autocommit transactions or extra flags to engage cursors; others apply independent prefetch defaults.

### 6.4. SQL Plans Still Affect `ResultSet` Streaming

Even with incremental fetching, an SQL query with an unindexed `ORDER BY`, `DISTINCT`, or `GROUP BY` can force the database to sort, hash, or materialize data before returning row one.

**Low client heap does not mean the database avoided heavy memory or temp-disk spills.**

---

## 7. `setMaxResults`, `fetchSize`, and `Stream.limit()` Differ

All three look like "only take 100," yet their semantics diverge sharply.

### 7.1. JPA `setMaxResults(100)`

```java
query.setMaxResults(100);
```

Caps query results to at most 100 entries under JPA semantics. Providers usually translate this to SQL `LIMIT`/`FETCH FIRST` dialect clauses where supported.

### 7.2. Hibernate/JDBC Fetch Size 100

```java
query.unwrap(org.hibernate.query.Query.class)
     .setFetchSize(100);
```

Hints **how many rows the JDBC driver pulls per round trip**, without capping total rows.

### 7.3. Java `Stream.limit(100)`

```java
try (Stream<PurchaseOrder> stream =
         query.getResultStream()) {
    stream.limit(100).forEach(this::process);
}
```

This is a Java Stream operator. If the provider materialized a full list, `limit(100)` saves zero initial load work. Even with an incremental cursor, short-circuiting stops **client-side** consumption after 100 items, while the driver/database may already have executed work or prefetched rows ahead.

### 7.4. Comparison Table

| Limiter | Layer | Cuts Total Logical Rows Returned? | Cuts Rows per Fetch Batch? |
|---|---|---|---|
| SQL `LIMIT 100` | Database | Yes | Does not govern fetch batches |
| JPA `setMaxResults(100)` | JPA / SQL dialect | Usually yes | Not directly |
| JDBC `setFetchSize(100)` | JDBC driver | No | Potentially, per driver |
| Java `stream.limit(100)` | Client stream pipeline | Caps downstream reads only; DB savings uncertain | No |
| SQL `WHERE id > :cursor` | Database | Bounds matching result set by predicate | No |
| Java `stream.filter(predicate)` | Client | Not automatically | No |

---

## 8. PostgreSQL JDBC: Cursors Require Specific Settings

With the PostgreSQL JDBC driver, cursor-backed incremental fetching typically requires conditions such as:

- Connection **not in autocommit mode** for cursor fetching inside a transaction.
- Suitable forward-only statement/result-set types.
- Positive fetch size.
- Query/result execution falling into cursor-eligible driver paths.
- Matching driver/server versions and driver connection properties.

Conceptual pure JDBC illustration:

```java
connection.setAutoCommit(false);

try (PreparedStatement ps = connection.prepareStatement(
        """
        SELECT id, order_code
        FROM purchase_orders
        ORDER BY id
        """,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {

    ps.setFetchSize(200);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            process(rs.getLong(1), rs.getString(2));
        }
    }
}

connection.commit();
```

### 8.1. Why Does Autocommit Matter?

In PostgreSQL JDBC's cursor design, if each statement auto-commits immediately, cursors cannot stay open across fetches as intended, forcing the driver into full buffering instead.

### 8.2. Never Toggle Autocommit Directly on Spring-Managed Connections

In Spring/JPA apps, transaction managers and pools control autocommit. Never grab a pooled connection and arbitrarily call `setAutoCommit(false)` or `commit()` inside a framework-managed transaction.

### 8.3. Does `@Transactional(readOnly=true)` Guarantee Streaming?

No. An active transaction satisfies the transaction prerequisite, yet **never configures fetch sizes, cursor modes, or bypasses ORM entity management**. Check driver and provider configurations explicitly.

### 8.4. Always Verify Driver Behavior Empirically

One misconfiguration can make PostgreSQL JDBC buffer millions of rows silently beneath a `Stream`. Measure allocations, DB cursors, network fetches, or JDBC instrumentation rather than trusting annotations.

---

## 9. MySQL/MariaDB: Streaming Mechanics Differ from PostgreSQL

MySQL and MariaDB JDBC drivers implement buffering, streaming, and cursor fetching differently by driver, version, and URL properties.

For example, with **MySQL Connector/J**, commonly used mechanisms include:

- Cursor-based fetching requiring properties like `useCursorFetch` alongside matching fetch sizes and prepared statement behavior.
- A driver-specific unbuffered streaming result-set mode in certain versions activated via a special fetch-size sentinel value—non-portable beyond that driver.

### 9.1. Do Not Copy PostgreSQL Recipes Blindly

Simply setting `setFetchSize(200)` inside a transaction **does not guarantee** MySQL Connector/J behaves like PostgreSQL JDBC cursors.

### 9.2. Unbuffered Streaming Restricts Connection Reuse

Some MySQL streaming modes demand draining or closing the active `ResultSet` before issuing any other statement on the same connection. That breaks catastrophically if iterating the stream triggers lazy-loading child queries (N+1) on the shared connection.

### 9.3. Checklist to Verify

- Driver name and exact version.
- JDBC URL flags.
- Prepared statement mode.
- Positive fetch size vs. driver-specific sentinel.
- Autocommit and transaction requirements.
- Can other queries execute on the same connection while the stream stays open?
- Is the full result set buffered anywhere?
- Does `Stream.close()` release server/driver cursor handles promptly?

### 9.4. Oracle, SQL Server, and Other DBMSs

Drivers carry distinct `row prefetch` and buffering rules. Never assume all DBMSs implement server-side cursors identically or expose one portable "enable streaming" switch.

---

## 10. Hibernate: `getResultStream()` and Scrollable Results

Hibernate ORM provides APIs supporting scrollable result traversal.

In matching Hibernate versions, `getResultStream()` builds on `ScrollableResults` rather than `getResultList().stream()`.

### 10.1. Conclusions Must Still Separate Layers

Even when Hibernate uses scroll:

1. SQL still runs on the DB.
2. The JDBC driver may still buffer or prefetch.
3. Hibernate still hydrates rows.
4. For entity results, the persistence context still accumulates managed instances.
5. Lazy associations still trigger extra SQL.
6. Connections and result sets stay held open throughout traversal.

### 10.2. What Does "True Streaming" Mean?

Always specify which layer is verified:

- **Application memory bounded**: peak heap stays bounded relative to total rows.
- **ORM incremental hydration**: entities/DTOs are hydrated row-by-row rather than all up front.
- **JDBC incremental fetching**: driver fetches batches instead of buffering the entire set.
- **Database cursor usage**: DB/driver uses server-side cursors or protocol paging.
- **Operationally safe**: connections/transactions avoid excessive holds, and cancellation cleans up cleanly.

Avoid vague yes/no labels like "true streaming" without naming criteria.

---

## 11. Setting Hibernate Fetch Size from a JPA Query

A Hibernate-API approach:

```java
TypedQuery<OrderExportRow> jpaQuery = em.createQuery(
    """
    SELECT NEW demo.dto.OrderExportRow(
        o.id,
        o.orderCode,
        o.grandTotal
    )
    FROM PurchaseOrder o
    ORDER BY o.id
    """,
    OrderExportRow.class
);

jpaQuery.unwrap(org.hibernate.query.Query.class)
        .setFetchSize(200);
```

`setFetchSize` here is a Hibernate extension; standard JPA has no portable `TypedQuery.setFetchSize` method.

### 11.1. 200 Is Not Mandatory

Values like 50, 100, 200, 500, or 1,000 are starting points to benchmark. Optimal sizes depend on row width, network RTT, driver, DBMS, heap, and throughput goals.

### 11.2. Overly Small Fetch Sizes

Multiply network round trips and cursor-control overhead, hurting throughput.

### 11.3. Overly Large Fetch Sizes

Enlarge driver buffers and peak memory ahead of slow consumers.

### 11.4. Do Not Confuse with `@BatchSize`

Hibernate `@BatchSize(size = 32)` batches lazy proxy/collection loads by ID groups. `Query.setFetchSize(200)` passes a JDBC fetch-size hint for one result set. They solve entirely different problems.

---

## 12. Comparing Three Confusing "Batch" Terms

| Term | Target | Example |
|---|---|---|
| JDBC result fetch size | Rows driver pulls per batch if supported | `setFetchSize(200)` |
| Hibernate batch fetching | Groups entity/collection lazy loads by IDs to cut N+1 | `@BatchSize(32)` |
| JDBC write batching | Groups parameterized `INSERT`/`UPDATE`/`DELETE` DML | `hibernate.jdbc.batch_size=50` |

Setting:

```properties
hibernate.jdbc.batch_size=50
```

does nothing to make `SELECT getResultStream()` receive 50 rows at a time; it governs write DML batching.

---

## 13. Keeping Transactions Alive While Streams Are Consumed

With cursor-backed streams, rows arrive **after `getResultStream()` returns**. Thus traversal must execute while the persistence context, transaction, and connection remain open.

### 13.1. Wrong: Returning a Stream from a Method Closing EntityManager

```java
Stream<PurchaseOrder> findOrders() {
    EntityManager em = emf.createEntityManager();

    try {
        return em.createQuery(
            "SELECT o FROM PurchaseOrder o",
            PurchaseOrder.class
        ).getResultStream();
    } finally {
        em.close();
    }
}
```

The caller gets a `Stream` backed by an already closed `EntityManager`. Iterating a cursor-backed stream afterward fails.

### 13.2. Wrong: Returning a Stream Outside the Service Transaction

```java
@Transactional(readOnly = true)
public Stream<PurchaseOrder> openStream() {
    return repository.streamAll();
}
```

Once the service method returns, the Spring transaction proxy finishes the transaction. Consuming the stream downstream hits closed resources.

### 13.3. Safer: Consume the Stream *Inside* the Transaction Boundary

```java
@Transactional(readOnly = true)
public void consumeOrders(Consumer<PurchaseOrder> consumer) {
    try (Stream<PurchaseOrder> rows = repository.streamAll()) {
        rows.forEach(consumer);
    }
}
```

Assumes a Spring Data repository declaring `streamAll()`; ensure callers hit the Spring proxy and the consumer runs strictly while the transaction stays active.

### 13.4. Valid Resource Lifetimes Can Still Harm Operations

A slow consumer doing network/file I/O holds the transaction and DB connection open for minutes or hours. Chunked processing often proves safer operationally.

---

## 14. Always Close Resource-Backed Streams

`Stream` extends `BaseStream`, implements `close()`, and fits `try-with-resources`.

```java
try (Stream<OrderExportRow> rows =
         query.getResultStream()) {
    rows.forEach(this::writeExportRow);
}
```

### 14.1. Why Must You Close It?

Cursor-backed streams hold JDBC `ResultSet`s and ORM scroll handles that `close()` releases. Even when a provider uses list-backed streams today, closing keeps code safe across provider upgrades or config changes.

### 14.2. Terminal Operations Are Not Guaranteed to Close

Exhausting `forEach` is not a universal contract guaranteeing `Stream.close()` across all implementations. Early-exit ops like `limit(100)`, `findFirst()`, or `anyMatch()` easily leak cursors without explicit closure.

### 14.3. Exceptions Must Also Close Streams

If a consumer throws:

```java
try (Stream<OrderExportRow> rows =
         query.getResultStream()) {
    rows.forEach(row -> {
        if (row.id() == null) {
            throw new IllegalStateException("Invalid row");
        }
    });
}
```

`try-with-resources` closes the stream cleanly, while transaction managers handle rollback/cleanup per policy.

### 14.4. Closing the Stream Differs from Closing the EntityManager

In resource-local JPA, `EntityManager`, `EntityTransaction`, and `Stream` have independent lifecycles. `Stream.close()` does not replace `EntityManager.close()` or transaction commit/rollback.

---

## 15. Why Avoid `parallel()` on JPA Result Streams?

Java lets you write:

```java
stream.parallel().forEach(this::process);
```

Yet JPA `EntityManager` and Hibernate `Session` **are not thread-safe** for concurrent multi-thread access across a shared persistence context, connection, or cursor.

### 15.1. Risks

- Forward-only cursors do not support concurrent traversal safely.
- Multiple threads collide touching lazy associations/sessions.
- Ordering disappears.
- Races corrupt shared mutable state.
- Thread-local transaction/security contexts fail to propagate automatically.
- JDBC connections/`ResultSet`s suffer unsafe concurrent calls.

### 15.2. Safe Way to Parallelize Processing

Fetch immutable **detached DTO** batches cleanly along transaction boundaries, then pass those DTO batches into an independent worker pool/executor with bounded queues, backpressure, and per-worker transactions—never share live JPA streams/cursors across threads.

### 15.3. Parallel Streams Do Not Speed Up Database Fetching

Even after materialization, parallel stream forks add overhead. Benchmark before introducing concurrency.

---

## 16. Java Stream Operators Can Retain the Entire Dataset

Even over a genuine database cursor, consumer pipelines can destroy streaming memory bounds.

### 16.1. `collect(toList)`

```java
List<OrderExportRow> all;
try (Stream<OrderExportRow> rows =
         query.getResultStream()) {
    all = rows.collect(Collectors.toList());
}
```

The `all` list retains every row, growing heap linearly with N regardless of JDBC batching.

### 16.2. `toList()`

```java
List<OrderExportRow> all =
    stream.toList();
```

Likewise materializes the full result in memory.

### 16.3. `sorted()`

```java
stream.sorted(Comparator.comparing(
    OrderExportRow::orderCode));
```

Sorting is stateful and commonly buffers most or all elements before emitting item one. For large datasets, **push `ORDER BY` to SQL** whenever possible.

### 16.4. `distinct()`

```java
stream.distinct()
```

Retains seen elements in memory to deduplicate, growing state with unique cardinality.

### 16.5. `groupingBy()`

```java
stream.collect(Collectors.groupingBy(
    OrderExportRow::status));
```

Retains all grouped items in Maps/Lists—requiring `O(N)` memory.

### 16.6. `count()` and `max()`

While not buffering every element, both must **drain the entire database result**. When you need only `COUNT` or `MAX`, issue `SELECT COUNT(...)` or `MAX(...)` directly in SQL.

---

## 17. Push Filtering, Sorting, and Aggregation Down to SQL

### 17.1. Filtering in Java

```java
query.getResultStream()
    .filter(o -> "PAID".equals(o.getStatus()))
    .forEach(this::export);
```

Without a DB predicate, the database and driver transmit all rows only for Java to discard non-`PAID` ones.

### 17.2. Filtering in JPQL

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.id
```

Lets the database use indexes and shrink network transfer.

### 17.3. Sorting in Java

```java
stream.sorted(comparing(PurchaseOrder::getCreatedAt))
```

Buffers results in heap.

### 17.4. Sorting in the DB

```jpql
ORDER BY o.createdAt, o.id
```

Delegates ordering to the database; check `EXPLAIN` to confirm indexes support the sort efficiently.

### 17.5. Counting

Replace:

```java
long count = query.getResultStream().count();
```

with:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :status
```

when only totals are needed and query semantics allow.

---

## 18. Example Entity for Practice

Define a compact entity:

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "grand_total",
            nullable = false, precision = 19, scale = 2)
    private BigDecimal grandTotal;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            String orderCode,
            Instant createdAt,
            String status,
            BigDecimal grandTotal) {
        this.orderCode = Objects.requireNonNull(orderCode);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.status = Objects.requireNonNull(status);
        this.grandTotal = Objects.requireNonNull(grandTotal);
    }

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public Instant getCreatedAt() { return createdAt; }
    public String getStatus() { return status; }
    public BigDecimal getGrandTotal() { return grandTotal; }
    public long getVersion() { return version; }
}
```

The code uses database-generated `Long` IDs; exact identity mechanics and schema depend on dialect/migrations.

### 18.1. Export-Friendly DTO

```java
package demo.dto;

import java.math.BigDecimal;

public record OrderExportRow(
    Long id,
    String orderCode,
    BigDecimal grandTotal
) {}
```

This is a **DTO**, not a managed entity. Constructing it via a JPQL constructor expression avoids placing `PurchaseOrder` instances into the persistence context for each row when querying scalar DTO fields.

---

## 19. Example Service Streaming DTOs Inside a Transaction

Spring/JPA/Hibernate example showing a stream consumed *within* the service.

```java
package demo.service;

import demo.dto.OrderExportRow;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.TypedQuery;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Objects;
import java.util.function.Consumer;
import java.util.stream.Stream;

@Service
public class OrderStreamService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public void exportRows(
            Consumer<OrderExportRow> consumer) {

        Objects.requireNonNull(consumer);

        TypedQuery<OrderExportRow> query = em.createQuery(
            """
            SELECT NEW demo.dto.OrderExportRow(
                o.id,
                o.orderCode,
                o.grandTotal
            )
            FROM PurchaseOrder o
            WHERE o.status = :status
            ORDER BY o.id
            """,
            OrderExportRow.class
        );

        query.setParameter("status", "PAID");

        query.unwrap(org.hibernate.query.Query.class)
             .setFetchSize(200);

        try (Stream<OrderExportRow> rows =
                 query.getResultStream()) {
            rows.forEachOrdered(consumer);
        }
    }
}
```

### 19.1. Which Parts Belong to JPA vs. Hibernate?

- `TypedQuery` and `getResultStream()`: standard JPA API.
- `@Transactional` and `@Service`: Spring.
- `unwrap(org.hibernate.query.Query.class).setFetchSize(200)`: Hibernate-specific.
- Whether cursor rows actually fetch incrementally: driver/database-specific.

### 19.2. Why a DTO?

The query picks three required columns and instantiates `OrderExportRow` directly without managed `PurchaseOrder` entities, cutting persistence-context overhead across many workloads.

### 19.3. Why Pass a `Consumer` Instead of Returning `Stream`?

The service owns transaction boundaries and stream closure; callers never worry about keeping cursors or the `EntityManager` open.

### 19.4. Critical Limitation

If the `Consumer` streams slow network responses, calls external APIs, or writes gigantic outputs, it **holds the DB connection and transaction open long**. For massive files or slow clients, see chunked processing below.

---

## 20. Hibernate `scroll(ScrollMode.FORWARD_ONLY)`

When finer cursor control than `getResultStream()` is desired, Hibernate exposes `ScrollableResults`.

Hibernate 6-style API example:

```java
import org.hibernate.ScrollMode;
import org.hibernate.ScrollableResults;
import org.hibernate.Session;

Session session = em.unwrap(Session.class);

try (ScrollableResults<OrderExportRow> cursor =
         session.createQuery(
             """
             SELECT NEW demo.dto.OrderExportRow(
                 o.id,
                 o.orderCode,
                 o.grandTotal
             )
             FROM PurchaseOrder o
             ORDER BY o.id
             """,
             OrderExportRow.class
         )
         .setFetchSize(200)
         .scroll(ScrollMode.FORWARD_ONLY)) {

    while (cursor.next()) {
        OrderExportRow row = cursor.get();
        process(row);
    }
}
```

### 20.1. Why `FORWARD_ONLY`?

Sequential one-pass exports need neither random access nor backward scrolling, fitting forward-only DB/driver cursors cleanly.

### 20.2. `ScrollableResults` Still Guarantees Nothing Alone

- Drivers can still prefetch or buffer.
- SQL may still perform blocking sorts.
- Entity queries still inflate the persistence context.
- Connections and transactions must still stay active during traversal.

### 20.3. APIs Evolve Across Hibernate Versions

Signatures for `ScrollableResults.get()`, `get(int)`, generics, and query creation changed across Hibernate generations. The snippet aligns with Hibernate 6; for Hibernate 5 or specific versions, check exact project signatures.

### 20.4. `scroll` Is a Provider Extension

Standard JPA has no portable `TypedQuery.scroll(...)` equivalent. When multi-provider portability matters, stick to standard JPA APIs or isolate provider-specific adapters.

---

## 21. Entity Streaming Can Still Bloat the Persistence Context

Consider streaming managed entities:

```java
try (Stream<PurchaseOrder> rows =
         em.createQuery(
             "SELECT o FROM PurchaseOrder o ORDER BY o.id",
             PurchaseOrder.class
         ).getResultStream()) {

    rows.forEach(this::export);
}
```

The JPA persistence context maintains entity identity and state snapshots. Iterating millions of entities accumulates managed instances causing heavy memory pressure, even if JDBC pulls 200 rows per batch.

### 21.1. "Not Holding a `List`" Is Not Enough

If the ORM session retains 1 million managed entities, you merely shifted memory from the `List` into the **first-level cache**.

### 21.2. Hibernate Read-Only Mode

Hibernate offers read-only query/session modes that reduce dirty-checking/snapshot overhead on loaded entities depending on mappings:

```java
query.unwrap(org.hibernate.query.Query.class)
     .setReadOnly(true);
```

This is a **provider optimization hint**, not turning entities into DTOs, not clearing persistence-context identity maps, and not automatically reclaiming heap.

### 21.3. Spring `@Transactional(readOnly=true)`

Certain Spring + Hibernate integrations translate read-only transactions into flush/read-only optimizations, yet never assume it auto-detaches entities or forces cursor streaming. Verify actual setup.

### 21.4. DTO Projections Are Usually Simpler

When exporting CSV columns (`id`, `orderCode`, `grandTotal`), selecting directly into a DTO eliminates unnecessary entity lifecycle management.

---

## 22. Detaching and Clearing While Streaming Entities

One tactic to curb persistence-context growth is detaching processed entities:

```java
try (Stream<PurchaseOrder> rows =
         em.createQuery(
             "SELECT o FROM PurchaseOrder o ORDER BY o.id",
             PurchaseOrder.class
         ).getResultStream()) {

    rows.forEach(order -> {
        writeToExport(order);
        em.detach(order);
    });
}
```

### 22.1. Requires Testing Against Your Provider

Detaching entities mid-cursor can interact subtly with proxies, fetch plans, collection loading, listeners, and ORM internal state. With rich object graphs, never assume stream+detach is unconditionally portable or safe.

### 22.2. Never Detach Before Reading Needed Attributes

If `writeToExport(order)` accesses an unloaded `LAZY` association post-detach, `LazyInitializationException` occurs. Extract needed data first or prefer DTO queries free of lazy paths.

### 22.3. `clear()` Has Broader Blast Radius

`em.clear()` detaches **every** entity in the persistence context, not solely the current row. Use it only when owning the whole context; otherwise it drops unflushed pending writes or detaches unrelated managed references.

### 22.4. Never Call `clear()` Carelessly Inside Write Transactions

Clearing modified managed entities before flushing loses their updates. For read-only exports, avoid mutating entities; for batch writes, follow structured flush/clear batch workflows.

---

## 23. Hibernate `StatelessSession`: Another Option

Hibernate provides `StatelessSession` without standard stateful persistence contexts or automatic dirty checking.

### 23.1. Why Can It Help?

Batch processing often needs neither identity maps, dirty checking, nor managed entity graphs, so stateless access trims overhead.

### 23.2. Major Trade-Offs

`StatelessSession` diverges sharply from `EntityManager` on lifecycles, cascades, persistence contexts, interceptors/events, and Hibernate-version behaviors. Never swap `EntityManager` for `StatelessSession` expecting identical JPA lifecycle callbacks, cascades, or lazy loading.

### 23.3. Unnecessary When DTO Queries Suffice

When exporting selected columns, JPQL/native DTO projections over cursors or pages are simpler and effective.

### 23.4. Dedicated APIs Need Proof-of-Concept Verification

Verify domain semantics and measure heap/throughput separately before adopting `StatelessSession`; it is a Hibernate-specific design choice, not standard JPA.

---

## 24. Watch Out for `LAZY` Associations While Streaming

Consider:

```java
try (Stream<PurchaseOrder> rows = query.getResultStream()) {
    rows.forEach(o -> {
        System.out.println(o.getCustomer().getName());
    });
}
```

If `customer` is a lazy `@ManyToOne` left un-fetched:

- Emits N+1 secondary selects.
- The streaming cursor already holds an open result set.
- Drivers/connections may fail attempting concurrent queries on the active streaming connection.
- Per-row network round trips crush throughput.

### 24.1. Fetch Exactly What the Consumer Needs in the Query

When `customerName` is needed, join it inside a DTO projection:

```jpql
SELECT NEW demo.dto.OrderWithCustomerRow(
    o.id,
    o.orderCode,
    c.name
)
FROM PurchaseOrder o
JOIN o.customer c
ORDER BY o.id
```

This illustrative query assumes a `customer` association on `PurchaseOrder` and matching `OrderWithCustomerRow`; Section 18's minimal entity omitted `customer`.

### 24.2. To-One Joins Normally Do Not Multiply Parent Rows

With valid `@ManyToOne` or `@OneToOne` mappings, each Order links to at most one Customer row, avoiding Cartesian multiplication like independent to-many collections.

### 24.3. Multi-Collection `JOIN FETCH` Remains Dangerous

Streaming does not prevent row multiplication. Fetch-joining `lines` and `shipments` creates dozens or hundreds of rows per Order, and Hibernate can throw `MultipleBagFetchException` on multiple bags.

### 24.4. Avoid Nested Queries Inside Cursor Loops Unless Driver Support Is Confirmed

When child records are genuinely needed, read pages/chunks by ID and load each association with bounded batch queries instead of firing lazy queries per streamed row.

---

## 25. Streams Combined with Collection `JOIN FETCH` Often Misalign

Query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.id
```

produces many JDBC rows per parent Order. The ORM must collect child members and deduplicate root parent objects.

### 25.1. Why Is Per-Parent Streaming Hard?

When each parent holds hundreds of children, one complete root parent cannot hydrate until all its joined rows arrive. Provider grouping/scrolling mechanics constrain how entity graphs stream.

### 25.2. Paging Over Collection Fetch Joins Is Harder Still

SQL row limits slice right through a parent's child rows. Hibernate warns, falls back to in-memory pagination, or fails when configured guardrails are enabled.

### 25.3. Practical Resolution

- Page parent IDs using keyset pagination.
- Query children via `WHERE parent_id IN (:ids)`.
- Assemble DTOs cleanly.
- Hold only one bounded chunk/page in memory.
- Release resources between pages.

### 25.4. Never Confuse `Stream` with "Good Fetch-Graph Design"

Fixing SQL shape and join cardinality almost always helps far more than swapping `List` for `Stream`.

---

## 26. Keyset Pagination: Explicit Resource Bounds

Instead of keeping a single cursor open endlessly, read bounded chunks:

```text
SELECT next 500 rows WHERE id > lastId ORDER BY id
          |
          v
Process 500 DTO rows
          |
          v
Release objects / transaction
          |
          v
Repeat with new lastId
```

### 26.1. Why Keyset Helps

- Every query stays physically bounded.
- Neither `ResultSet` nor DB connections stay pinned across the entire export.
- Memory scales strictly with chunk size, never total table size.
- Progress checkpoints cleanly at the last processed ID.
- Avoids huge `OFFSET` scan costs on most DBMSs given matching indexes/predicates.

### 26.2. Requires a Stable Sort Key

Using ascending ID:

```jpql
SELECT NEW demo.dto.OrderExportRow(
    o.id,
    o.orderCode,
    o.grandTotal
)
FROM PurchaseOrder o
WHERE o.id > :lastId
ORDER BY o.id
```

with `setMaxResults(500)`.

### 26.3. Keyset Does Not Automatically Create a Point-in-Time Snapshot

Concurrent inserts appear on later pages; concurrent deletes disappear mid-run. When exports need exact point-in-time snapshots, use transaction snapshots, high-water marks, or materialized export snapshots.

---

## 27. Java Keyset Example Reading DTO Chunks

```java
package demo.service;

import demo.dto.OrderExportRow;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.TypedQuery;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.function.Consumer;

@Service
public class OrderChunkReader {

    @PersistenceContext
    private EntityManager em;

    /**
     * Illustrates reading page by page within one transaction.
     * For long exports, consider a separate transaction per page.
     */
    @Transactional(readOnly = true)
    public void exportByKeyset(
            Consumer<OrderExportRow> consumer) {

        long lastId = 0L;
        final int pageSize = 500;

        while (true) {
            TypedQuery<OrderExportRow> query =
                em.createQuery(
                    """
                    SELECT NEW demo.dto.OrderExportRow(
                        o.id, o.orderCode, o.grandTotal
                    )
                    FROM PurchaseOrder o
                    WHERE o.id > :lastId
                    ORDER BY o.id
                    """,
                    OrderExportRow.class
                );

            List<OrderExportRow> page = query
                .setParameter("lastId", lastId)
                .setMaxResults(pageSize)
                .getResultList();

            if (page.isEmpty()) {
                break;
            }

            for (OrderExportRow row : page) {
                consumer.accept(row);
            }

            lastId = page.get(page.size() - 1).id();

            if (page.size() < pageSize) {
                break;
            }
        }
    }
}
```

### 27.1. Simple Pattern, Yet Still One Long Transaction

Even though each query reads 500 rows, `@Transactional` wraps the whole loop so one transaction spans the entire export. That caps result materialization size, yet **still leaves connection/transaction lifetimes long** on massive exports.

### 27.2. Improvement for Massive Exports

Move `fetchNextPage(lastId, size)` into a separate transactional service method returning a slim DTO List, then process output **after the page transaction commits and closes**. Call via a Spring bean proxy or `TransactionTemplate` to avoid self-invocation.

### 27.3. Never Combine Page Queries with Collection `JOIN FETCH`

Keep page queries as scalar/DTO projections or root IDs. When child collections are needed, fetch them per page ID list in separate bounded queries.

---

## 28. Per-Page Transactions: A Pragmatic Model

Diagram:

```text
Export coordinator
    |
    +--> Transaction 1:
    |       fetch 500 OrderExportRows
    |       commit/close connection
    |
    +--> write 500 rows to file
    |
    +--> Transaction 2:
    |       fetch next 500 OrderExportRows
    |       commit/close connection
    |
    +--> write next 500 rows to file
    |
    +--> ...
```

### 28.1. Benefits

- Slow file writers/networks never hold DB connections idle.
- Peak memory stays bounded by page size and output buffer.
- Checkpoints enable resuming after crashes.
- Short transaction, lock, and MVCC snapshot durations.

### 28.2. Trade-Offs

- Lacks one single consistent snapshot across the entire export.
- Requires policies for concurrent inserts, updates, and deletes during export.
- Each page demands a stable deterministic order/cursor.
- Needs checkpointing and idempotency across retries.
- More SQL round trips than one continuous cursor.

### 28.3. When Snapshot Consistency Outweighs Throughput

Financial or audit exports requiring an exact consistent cut must use snapshot transactions, replicas/copies, or versioned materialized export tables rather than naively breaking into per-page transactions.

---

## 29. Comparing Offset, Keyset, and Cursors

| Approach | Caller Memory | Continuous Connection Hold? | Paging / Resume | Drawbacks |
|---|---|---|---|---|
| Full `getResultList()` | Usually high | Query duration | Hard to checkpoint once preloaded | Holds entire result |
| Cursor-backed `getResultStream()` | Low if DTO + driver match | Yes during traversal | Early stop needs close; resume non-trivial | Cursor/session lifetime |
| Hibernate `scroll()` | Potentially low | Yes during traversal | Explicit cursor API | Provider-specific |
| Offset pages | Bounded per page | Can release each page | Easy page numbers | Deep `OFFSET` expensive; concurrent drift |
| Keyset pages | Bounded per page | Can release each page | Resumes by last key | Requires stable order & snapshot policy |
| Materialized snapshot/export table | Depends on reader | Can chunk | Easy reproducibility | Snapshot build & storage overhead |
| Native/JDBC cursor | Potentially low | Yes | Lower-level than paging | Driver-specific settings |

Choose based on **memory, connection lifetime, consistency, complexity, and resumability**—not API names alone.

---

## 30. Hibernate Query Cache and Streams

Some applications enable query caches or second-level entity caches.

### 30.1. Query Cache Does Not Make Streams Free

Caching alters how entity IDs/results load and can skip SQL under hit rules, yet never guarantees incremental JDBC cursors or zero materialization.

### 30.2. Entity Cache vs. Query Cache

- Persistence context (L1): session-scoped managed identity and state.
- Second-level cache (L2): shared cached entity/collection state across sessions per provider.
- Query cache: cached query-result identifiers or scalars keyed by query/parameters/settings.

Never infer data-loading streaming behavior from cache hits.

### 30.3. Benchmark Cold vs. Warm Separately

Running List first cold and Stream second warm tricks you into thinking Stream beat List due to benchmark ordering. Reset/isolate caches, query plans, and page sizes when comparing.

---

## 31. Fetch Size and Row Width

Two queries reading 1 million rows transfer wildly different byte volumes:

```sql
SELECT id, order_code
FROM purchase_orders;
```

versus:

```sql
SELECT *
FROM purchase_orders;
```

When rows embed huge `TEXT`/`BLOB` fields, a 200-row batch easily spans tens of megabytes.

### 31.1. Projection Is Optimization Step One

When exports need only ID, code, and total, project strictly those three fields into a DTO.

### 31.2. No Universal "Best Fetch Size"

For 100-byte rows, 1,000-row batches make sense. For 500 KB rows, 1,000-row batches blow up memory in most JVMs. Measure row widths and buffers.

### 31.3. DB Sorts and Hashes Also Consume Memory

Streaming a query with `ORDER BY nonindexed_expression` still forces heavy database sorting before emitting row one. Inspect execution plans.

---

## 32. JDBC Network Round Trips

Suppose 100,000 rows fetched in batches of 100:

```text
100,000 / 100 = 1,000 fetch batches (approx.)
```

At batch size 1,000:

```text
100,000 / 1,000 = 100 fetch batches (approx.)
```

Actual round trips vary by wire protocol, driver prefetching, and optimizations.

### 32.1. Why Tiny Fetch Sizes Drag Performance

Every fetch batch pays network RTT and server/driver overhead. Fetching 1 row at a time destroys throughput.

### 32.2. Why Huge Fetch Sizes Bloat Memory

Drivers buffer batches alongside hydrated Java objects and cursor buffers. Slow consumers pin large prefetched buffers on heap longer.

### 32.3. Benchmark Both Throughput and Heap

Pick fetch sizes using:

```text
rows / second
peak used heap
GC pause
database CPU
network bytes
number of fetch round trips
connection held time
```

Never decide from SQL count alone.

---

## 33. Streams Are Not Reactive Backpressure

`java.util.stream.Stream` is a synchronous pull/push pipeline API. It **does not** provide reactive-streams `Publisher` backpressure, non-blocking scheduling, or asynchronous I/O.

### 33.1. Terminal Operations Block Threads

`stream.forEach(...)` runs synchronously on the calling thread in normal sequential pipelines. When DB fetches stall, the thread blocks.

### 33.2. Reactive Database Access Is a Different Model

R2DBC and reactive drivers use completely distinct APIs and non-blocking protocols—not simply returning `Stream` instead of `List` over JPA. Traditional JDBC performs blocking I/O; a Java `Stream` cannot make blocking sockets non-blocking.

### 33.3. Pairing with Queues Requires Explicit Bounds

When a producer reads DB rows for parallel file-writer workers, use explicitly bounded queues/backpressure so fast DB reads do not flood heap.

---

## 34. Servlet HTTP Streaming and Transaction Boundaries

Example Spring MVC streaming endpoint:

```java
@GetMapping("/exports/orders")
public StreamingResponseBody export() {
    return outputStream -> {
        // Write to outputStream
    };
}
```

### 34.1. Critical Warning

`StreamingResponseBody` callbacks execute asynchronously *after* the controller method returns. You cannot open a JPA `Stream` inside a controller transaction and hand it directly into the callback.

### 34.2. Never Pace DB Cursors by HTTP Client Download Speed

Slow or stalled HTTP clients hold database queries, cursors, and connections open for dozens of minutes, starving pools app-wide.

### 34.3. Safer Patterns

- Generate exports asynchronously via chunked background jobs.
- Write completed exports to temporary files/object storage with access control and retention TTLs.
- Let clients download finished files over dedicated HTTP file streaming.
- For tiny exports, read bounded DTO pages cleanly within strict timeouts.
- If streaming directly from DB to HTTP, explicitly engineer transaction, thread, resource lifetime, and client cancellation cleanup.

### 34.4. "HTTP Response Streaming" Differs from "JDBC Streaming"

HTTP streaming chunks outgoing response bytes; JDBC streaming fetches DB rows incrementally. Connecting them never automatically creates end-to-end reactive backpressure.

---

## 35. Connection Pool Exhaustion

Suppose a 20-connection pool sees:

```text
20 long export requests
  each holds 1 connection for 5 minutes
  => pool starves all other requests
```

Even at 10 MB heap per request, the entire service times out.

### 35.1. Metrics to Watch

- Active, idle, and pending connections.
- Connection acquisition wait latency.
- Transaction duration.
- Long-running cursor/statement counts.
- Request durations and cancellations.
- DB lock and transaction ages.
- Heap and GC metrics.

### 35.2. Rate Limits and Concurrency Caps

Cap concurrent exports, isolate export connection pools, or queue jobs. Never let unbounded HTTP requests pin DB cursors indefinitely.

### 35.3. Clean Closure on Client Cancellation

Ensure client disconnects or mid-stream consumer exceptions invoke `try-with-resources` closure and transaction cleanup reliably. Test cancellation paths, not just happy paths.

---

## 36. Transaction Isolation When Scanning Millions of Rows

Long-running `SELECT` queries inside open transactions pin database snapshots depending on engine and isolation mode.

### 36.1. Operational Risks

In MVCC engines, very long read transactions block dead-tuple vacuuming/purging and bloat storage/undo logs.

### 36.2. `READ COMMITTED` vs. `REPEATABLE READ`

Visibility stability across cursors or chunked queries depends strictly on DB engine, isolation level, and cursor snapshot rules.

### 36.3. Never Infer Isolation from `readOnly`

`@Transactional(readOnly=true)` does not automatically enable `REPEATABLE READ` or export-wide repeatable snapshots.

### 36.4. Multi-Transaction Pagination Has Snapshot Risks Too

Stable-ID keysets avoid `OFFSET` skipping while still observing concurrent inserts/updates/deletes occurring between page queries.

---

## 37. When an Exact Snapshot Is Mandatory

Requirement: "Export orders exactly as of 00:00 UTC."

Options:

1. Use an appropriate DB snapshot transaction, accepting connection/snapshot costs once benchmarked.
2. Materialize matching IDs and snapshot payloads into a staging/export table.
3. Query temporal/history/event tables as-of the cutoff timestamp if supported.
4. Read from an isolated reporting store or replica synchronized cleanly to business cutoffs.
5. Enforce a high-water mark for strictly append-only immutable data.

### 37.1. Never Confuse an ID High-Water Mark with a Full Snapshot

`WHERE id <= maxIdAtStart` excludes newly inserted IDs, yet **fails to freeze updates or deletes** on older rows.

### 37.2. Let Requirements Drive Design

"Best-effort daily dumps" often tolerate per-page reads. Financial audits demand point-in-time consistency designed explicitly upfront.

---

## 38. Batch Updates vs. Streaming Reads: Distinct Use Cases

Streaming reads to build CSVs do not mutate DB state, unlike:

```text
Read 1 million Products
Update category
Save back to database
```

### 38.1. Never Apply Read-Only Optimizations to Write Paths

If `@Transactional(readOnly=true)` or Hibernate read-only query mode is enabled, entity edits may silently skip dirty checking/flushing. Explicitly verify transaction and persistence modes.

### 38.2. Batch Writes Need Periodic `flush/clear`

Common Hibernate/JPA write loop:

```text
for each batch of IDs:
  open transaction
  load bounded number of managed entities
  modify
  flush
  clear
  commit
```

This is **bounded batch processing**, usually better structured via page transactions than opening one giant read-write cursor stream.

### 38.3. Avoid Carelessly Updating the Same Table While Iterating an Open Cursor

Depending on DB/driver/isolation, flushing writes while an active read cursor spans the same table risks locking conflicts, phantom churn, or cursor/connection errors. ID pages in per-batch transactions simplify reasoning.

### 38.4. Write Batching Differs from Read Fetch Size

Never expect raising `hibernate.jdbc.batch_size` to lower batch-update read memory; you still need bounded pages, entity counts, and `flush`/`clear`.

---

## 39. Streaming from Spring Data JPA Repositories

Spring Data JPA supports repository query methods returning `Stream<T>` in supported versions.

Example:

```java
package demo.repository;

import demo.dto.OrderExportRow;
import demo.domain.PurchaseOrder;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.stream.Stream;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        SELECT NEW demo.dto.OrderExportRow(
            o.id,
            o.orderCode,
            o.grandTotal
        )
        FROM PurchaseOrder o
        WHERE o.status = :status
        ORDER BY o.id
        """)
    Stream<OrderExportRow> streamByStatus(
        @Param("status") String status);
}
```

### 39.1. Repository Streams Still Require Open Transactions

Consume inside a transactional service method and close the stream:

```java
@Transactional(readOnly = true)
public void exportPaid(
        Consumer<OrderExportRow> consumer) {
    try (Stream<OrderExportRow> rows =
             repository.streamByStatus("PAID")) {
        rows.forEachOrdered(consumer);
    }
}
```

### 39.2. Spring Data Enforces Active Transactions

Calling a streaming repository method without an active transaction commonly triggers Spring Data exceptions over resource lifetime. Fix transaction boundaries properly—never strip `close()` or switch relations to `EAGER`.

### 39.3. Provider Behavior Still Governs

Returning `Stream` from Spring Data never forces server cursors alone; provider, driver, transaction, and fetch-size settings must all align.

### 39.4. Never Stream Into MVC Views

Controllers and JSON serializers frequently execute past transaction boundaries. Consume streams via service-level callbacks or DTO pagination instead.

---

## 40. When Is Fetching a `List` Still Better?

Avoid premature streaming everywhere.

Example:

```java
List<OrderExportRow> page = em.createQuery(
    """
    SELECT NEW demo.dto.OrderExportRow(
        o.id, o.orderCode, o.grandTotal
    )
    FROM PurchaseOrder o
    ORDER BY o.id
    """,
    OrderExportRow.class
).setMaxResults(50)
 .getResultList();
```

### 40.1. Why Is This Sound?

- Strictly capped at 50 rows.
- Zero cursors held past query completion.
- Easy to test, map, and serialize.
- Transactions close fast.
- Minimal resource-leak exposure.

### 40.2. You Do Not Need a DB Stream Just to Call `forEach`

`page.forEach(this::process)` works cleanly on small pages. Even `page.stream()` in-memory is totally fine once DB results are strictly bounded.

### 40.3. Match APIs to Data Size and Lifecycle

Streaming shines when processing linear floods of rows where providers and drivers stream incrementally. For compact reads, `List` wins on simplicity and operational safety.

---

## 41. Nuances of `DISTINCT` When Streaming Entities

Query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
ORDER BY o.id
```

must eliminate parent duplicates introduced by joining children.

### 41.1. SQL `DISTINCT` May Force Sort/Hash Blocking

Databases often build hash sets or sorts before returning deduplicated rows; JDBC streaming cannot remove that DB step.

### 41.2. Java `Stream.distinct()` Buffers Unbounded State

`stream.distinct()` retains seen items in memory and further depends on entity/proxy `equals`/`hashCode` correctness.

### 41.3. Prevent Multiplication at the Source When Filtering Parents

Use `EXISTS` to check "Order has at least one matching Line":

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :prefix
)
ORDER BY o.id
```

This example assumes an `OrderLine` entity referencing `order` (absent from Section 18's minimal entity). Shaping queries accurately beats fighting duplicate rows with Java `Stream.distinct()`.

---

## 42. How to Verify Whether the Provider Truly Fetches Incrementally

Do not rely on method names or stack traces; gather **observable evidence**.

### 42.1. Measure Time to First Row

Across a huge result set, compare:

- Time from `getResultStream()` call to terminal invocation.
- Time until element one arrives.
- Total time to drain the result set.

List-backed providers finish loading everything before returning the `Stream`. Cursor-backed streams distribute hydration across traversal—though DB sorts and driver prefetching also affect time-to-first-row, so never rely on timing alone.

### 42.2. Measure Peak Heap Scaling

Run 10,000, 100,000, and 1,000,000 DTO rows with identical code, tracking peak live heap and allocation profiles:

```text
Rows        10k      100k      1m
Peak heap   ? MB     ? MB      ? MB
```

If heap grows linearly with N while the consumer keeps nothing, buffering or materialization is happening at some layer.

### 42.3. Inspect JDBC/Driver Settings

Record exact JDBC URL flags, fetch size, autocommit/transaction mode, provider version, and driver version. Instrument JDBC calls to verify fetch batches and cursor operations.

### 42.4. Check Persistence Context Growth

Compare `SELECT o` entity streams against `SELECT NEW ...` DTO streams. Linear memory growth on entities paired with flat memory on DTOs implicates the first-level cache.

### 42.5. Inspect SQL Row Counts

Joined queries can emit far more SQL rows than Java entities. Use JDBC proxies or DB metrics rather than measuring Java `List.size()` alone.

---

## 43. An Integration Test Checking Data Correctness Does Not Measure Memory

JUnit example:

```java
@Test
void stream_returns_expected_rows() {
    List<Long> ids = new ArrayList<>();

    try (Stream<OrderExportRow> rows =
             em.createQuery(
                 """
                 SELECT NEW demo.dto.OrderExportRow(
                     o.id,
                     o.orderCode,
                     o.grandTotal
                 )
                 FROM PurchaseOrder o
                 ORDER BY o.id
                 """,
                 OrderExportRow.class
             )
             .getResultStream()) {

        rows.forEach(row -> ids.add(row.id()));
    }

    assertEquals(expectedIds, ids);
}
```

### 43.1. What Does This Test Prove?

- JPQL DTO constructor expression maps accurately.
- Stream traverses matching query rows.
- `try-with-resources` closes the stream cleanly.
- Result ordering aligns with `ORDER BY id`.

### 43.2. What Does This Test **Not** Prove?

- Does not prove JDBC uses a server-side cursor.
- Does not prove peak heap stays bounded.
- Does not prove Hibernate avoided pre-materialization.
- Does not prove the driver avoided buffering.
- Does not prove production DBMS behavior matches.

This is a **functional test**; pair it with instrumented memory and fetch tests to verify streaming mechanics.

---

## 44. Testing Whether Fetch Size Takes Effect

An integration experiment:

1. Seed at least 100,000 DTO rows in the DB.
2. Execute the exact same JPQL `SELECT`.
3. Hold transaction and driver configuration constant.
4. Run with default fetch size.
5. Run with `setFetchSize(50)`.
6. Run with `setFetchSize(500)`.
7. Run with `setFetchSize(5_000)`.
8. Have the consumer discard rows without retaining them.
9. Record peak heap, throughput, fetch round trips, and latency.
10. Verify identical processed row counts across all runs.

### 44.1. What If Metrics Do Not Change?

The driver may be ignoring fetch size under current settings, DB sort/work may mask transfer latency, or instrumentation misses that layer. Do not rush to claim "`fetchSize` never works."

### 44.2. Test Against the Target DBMS

H2, PostgreSQL, and MySQL drivers/transaction rules diverge. H2 tests never verify PostgreSQL server-side cursors.

### 44.3. Re-Benchmark After Upgrades

Hibernate, JDBC driver, and DBMS upgrades alter buffering/cursor defaults; record exact versions in every report.

---

## 45. Testing Connection and Resource Lifetimes

Observe the lifecycle sequence:

```text
BEGIN transaction
open Stream
consume some rows
close Stream
finish transaction
release connection
```

### 45.1. Early Cancellation

```java
try (Stream<OrderExportRow> rows =
         query.getResultStream()) {
    rows.limit(10).forEach(this::process);
}
```

Even after reading only 10 rows, the stream closes cleanly. Inspect connection-pool active counts and DB cursors via instrumentation.

### 45.2. Exception Mid-Stream

Throw an exception from the consumer at row 10. Confirm `try-with-resources` closes the stream and the transaction manager rolls back and releases connections cleanly.

### 45.3. Do Not Misread Active Connections Before Commit as Leaks

A healthy transaction retains its connection until transaction completion even after `Stream.close()`. Verify pool active counts return to zero *after* the transaction commits/rolls back.

---

## 46. Testing List-Backed vs. Cursor-Backed Implementations

Extract a reader adapter interface:

```java
public interface OrderReader {
    void forEachOrder(Consumer<OrderExportRow> consumer);
}
```

Compare implementations:

1. List-backed: `getResultList().forEach(...)`.
2. JPA stream: `getResultStream()` with `try-with-resources`.
3. Hibernate scroll: `scroll(FORWARD_ONLY)`.
4. Keyset pages: `setMaxResults(pageSize)` / `id > lastId`.

### 46.1. Hold Workload Constant

- Exact same `SELECT`/projection.
- Exact same `ORDER BY`.
- Exact same row count.
- Exact same DB/driver/settings.
- Exact same data/cache state.
- Exact same consumer work.

### 46.2. Collect Metrics

- Total rows processed.
- Peak heap.
- Allocation rate.
- GC pauses.
- Total duration.
- Query/fetch round trips.
- Connection hold duration.
- DB execution stats.

### 46.3. Never Pick Solely by Throughput

A cursor may run faster while pinning connections for minutes. Keyset pagination may run slightly slower while freeing resources between chunks, keeping concurrent traffic healthier.

---

## 47. Simple Heap Measurements and Their Limits

In quick local checks, people sometimes read:

```java
Runtime runtime = Runtime.getRuntime();

long used =
    runtime.totalMemory() - runtime.freeMemory();

System.out.println("Heap used: " + used);
```

### 47.1. Not an Exact Profiler

GC scheduling, heap resizing, JIT compilation, background threads, and concurrent activity make instantaneous readings noisy. Never invoke `System.gc()` once and conclude A uses less memory than B.

### 47.2. Better Tooling

Use JFR (Java Flight Recorder)/JMC, async-profiler, heap dumps, GC logs, and isolated benchmark harnesses locally; track aggregate metrics and percentiles in production.

### 47.3. Observe Scaling with N

If 10× more rows causes 10× higher peak live heap, something buffers everything. Also remember JVM heap is not all memory: driver native buffers, DB RAM, and OS caches contribute too.

---

## 48. Why Can a Cursor-Backed Stream Still Run Slowly?

Common causes:

- SQL performs multi-million-row sorts or hashes.
- Missing DB indexes for `WHERE`/`ORDER BY`.
- Wide rows containing large LOBs.
- Fetch size too tiny, multiplying round trips.
- CPU-heavy consumer logic.
- Slow file/network writes in the consumer.
- High WAN/network latency to DB.
- N+1 lazy queries during scrolling.
- Entity hydration/dirty-checking snapshots.
- Row multiplication from to-many joins.
- Cache, plan, or stats shifts between runs.
- DB lock/I/O contention.

### 48.1. Streams Do Not Fix Bad Query Plans

Run `EXPLAIN (ANALYZE, BUFFERS)` on PostgreSQL test DBs when permitted, checking scanned rows, index usage, sorts, and temp disk spills. Use equivalent tools on other DBMSs.

### 48.2. Streaming Never Shrinks Total Bytes If All Rows Are Consumed

When exporting all 2 million rows, every row still crosses the wire eventually. Incremental fetching buys **bounded memory** and **earlier time-to-first-row**, not fewer total rows.

---

## 49. A Quantitative Illustration

Consider 1,000,000 rows, ~300 bytes each for selected fields.

Theoretical minimum raw payload:

```text
1,000,000 × 300 bytes ≈ 300 MB
```

Excluding wire protocol framing, Java Strings/objects, object headers, references, JDBC buffers, alignment, metadata, and entity snapshots.

### 49.1. List-Backed Result

Retains Java objects for all 1 million rows simultaneously; peak heap can easily exceed raw payload several times over.

### 49.2. DTO Cursor, Fetch Size 500, Non-Retaining Consumer

Conceptually keeps only buffers for current batches/rows at once—**provided it is genuinely cursor-backed and no layer buffers everything**.

### 49.3. Entity Cursor Retaining Persistence Context

Even fetching 500 rows at a time from JDBC, the persistence context retains all hydrated entities, driving heap growth linearly with N.

### 49.4. Chunked 500 DTO Pages

Memory per chunk stays sharply bounded, trading extra round trips and weaker cross-chunk snapshot semantics relative to one long-lived cursor.

---

## 50. Choosing Fetch Plans for Real Needs

| Need | Usually Suitable Strategy | Caution |
|---|---|---|
| 20-order page | `getResultList()` + `setMaxResults(20)` | Simple and safe |
| JSON summary endpoint | DTO projection | Skips managed entity overhead |
| Fast 10,000-row export | DTO `Stream`/`scroll` or keyset pages | Verify driver cursor behavior |
| Long multi-million-row export | Keyset/chunks in background job | Plan snapshots and resume |
| Linear read-only algorithm | Cursor/stream inside transaction | Watch connection hold duration |
| Mutate millions of entities | Batched ID pages + `flush/clear` | Do not use `readOnly` |
| Multiple to-many associations | Split queries per page | Prevent Cartesian explosions |
| Count/summary reports | SQL `COUNT`/`GROUP BY` | Never stream entities just to count |
| Must swap ORM providers frequently | Portable JPA DTO pages | Hibernate APIs reduce portability |
| Fine-grained cursor control | Provider/JDBC native APIs | Driver-specific semantics |
| Strict point-in-time snapshot | Snapshot transactions/read models | Carries operational cost |
| Slow HTTP client | Build export file by chunk then serve | Never pin DB connections to clients |

---

## 51. Common Mistakes

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Switched `List` to `Stream` yet heap stays huge | Provider uses list-backed stream | Verify provider, use DTO pages/scroll |
| Heap grows linearly streaming entities | Persistence context keeps entities | Use DTOs, read-only/detach/bounded chunks |
| `fetchSize=100` yet driver buffers all | Incompatible driver mode/autocommit | Check driver/DB cursor settings |
| Stream fails after service returns | Transaction/`EntityManager` closed | Consume strictly inside transaction |
| Connection leak after `findFirst`/`limit` | Forgot to close `Stream` | Use `try-with-resources` |
| Slow stream despite low heap | Too many round trips / DB sort / slow consumer | Benchmark fetch sizes & SQL plans |
| SQL count = 1 yet huge latency | Multi-collection `JOIN FETCH` | Split fetches, project DTOs |
| N+1 while streaming entities | `LAZY` access inside loop | Join to-one/project, batch/chunk |
| MySQL errors on nested queries | Streaming mode locks connection | Never run nested SQL on active streaming conn |
| `@BatchSize` doesn't change fetch rounds | Association batching, not JDBC fetch size | Configure query `fetchSize` |
| `hibernate.jdbc.batch_size` misses `SELECT`s | Write DML batching setting | Configure read fetch settings |
| `Stream.limit(100)` does not cut DB work | Client-side limit after prefetch/load | Use `setMaxResults`/SQL `LIMIT` |
| `Stream.sorted` exhausts memory | Stateful full-input sorting | Use SQL `ORDER BY` or bounded batches |
| `collect(toList)` bloats heap | Materializes full results | Process incrementally via `forEach` |
| `Stream.parallel` breaks `Session` | `Session`/`EntityManager` not thread-safe | Read sequentially, parallelize detached DTOs |
| DTO query still runs slowly | Bad plan/index/wide rows/buffering | Run `EXPLAIN` and instrument |
| `readOnly=true` still grows heap | Read-only does not detach/clear L1 | Use DTOs or bounded chunks |
| HTTP export starves connection pool | DB cursor paced by slow client | Background chunk export to file/storage |
| Passes on H2 yet fails on PostgreSQL | Driver/cursor/dialect differences | Test directly on target DB |
| Time to first row lags badly | DB sort/aggregate or eager loading | `EXPLAIN` + profile |
| File export misses/duplicates rows | Concurrent edits across chunks | Stable keys & snapshot policies |
| Keyset export mixes in new inserts | Missing snapshot/high-water mark | Define freshness/snapshot rules |
| Fewer queries yet transferred bytes soar | Join multiplication / wide rows | Measure rows and network bytes |
| Connection stays active after `Stream.close()` | Surrounding transaction still open | Check transaction boundary |
| Compile errors on Hibernate `scroll` | Signatures vary by Hibernate version | Check your Hibernate API version |
| Need exact past state yet stream sees live state | No temporal snapshot semantics | Design audit history/snapshots |

---

## 52. Practice Lab A — Separating Stream API from Lists

1. Seed 10,000 `OrderExportRow` records.
2. Call `getResultList()` then `list.stream()`.
3. Measure when the query completes vs. when the Java `Stream` object is created.
4. Compare against `getResultStream()`.
5. Record exact provider and version.
6. Observe heap allocation.
7. Explain why the `Stream` return type alone proves nothing about cursors.
8. Test `Stream.limit(10)` on both variants.

---

## 53. Practice Lab B — JDBC Fetch Size on the Target Database

1. Boot PostgreSQL or your production-like DBMS.
2. Populate a 100,000-row table.
3. Open a forward-only `PreparedStatement`.
4. Benchmark fetch sizes 0/default, 50, 500, and 5,000.
5. Configure transaction/autocommit properly for the driver.
6. Record time to first row, total runtime, and peak heap.
7. Verify batching behavior via JDBC/DB instrumentation.
8. Test a differing autocommit configuration in an isolated trial.
9. Explain why JDBC fetch size never caps total row count.
10. Never mutate autocommit directly on framework-managed connections.

---

## 54. Practice Lab C — Hibernate `getResultStream` and `scroll`

1. Seed 100,000 `PurchaseOrder`s.
2. Stream managed entities.
3. Stream DTO projections.
4. Traverse via Hibernate `ScrollableResults FORWARD_ONLY`.
5. Keep fetch size constant at 200.
6. Drain all rows without retaining references.
7. Compare peak heap and execution counts.
8. Test Hibernate's read-only query hint.
9. Observe first-level cache behavior.
10. Verify deterministic resource cleanup.

---

## 55. Practice Lab D — Stream Lifecycle

1. Open a JPA `Stream` inside an active transaction.
2. Drain completely and close.
3. Open a `Stream`, apply `limit(10)`, and close.
4. Open a `Stream` and throw an exception in the consumer at row 10.
5. Observe transaction rollback and cleanup.
6. Try iterating an opened `Stream` after closing `EntityManager`.
7. Explain why returning `Stream` across service boundaries is hazardous.
8. Inspect connection pool active counts *after* transaction end.
9. Do not mistake connections still inside an active transaction for leaks.

---

## 56. Practice Lab E — Memory-Heavy Stream Operations

On the exact same query result:

1. `forEachOrdered` without retaining rows.
2. `collect(toList)`.
3. `sorted` by `orderCode`.
4. `distinct` over a high-cardinality field.
5. `groupingBy` status.
6. `count()`.
7. Compare peak heap and CPU.
8. Push sorting into SQL `ORDER BY`.
9. Push grouping/counting into DB `GROUP BY`/`COUNT`.
10. Contrast stateful vs. stateless stream operators.

---

## 57. Practice Lab F — Filtering in Java vs. SQL

1. Seed 1 million Orders with 1% `PAID`.
2. Query all rows and call `stream.filter(status=PAID)`.
3. Query with `WHERE status='PAID'`.
4. Record JDBC row counts, DB plans, and heap usage.
5. Add an index for `status` if warranted by workload.
6. Compare total transferred bytes.
7. Try `Stream.limit(100)` after the Java filter.
8. Try SQL `WHERE` + `setMaxResults(100)`.
9. Document conclusions on predicate pushdown.

---

## 58. Practice Lab G — N+1 Inside Streaming Cursors

1. Map lazy to-one `Order → Customer`.
2. Stream 1,000 Orders.
3. Access `Customer.name` inside the loop.
4. Record SQL query counts.
5. Try provider batch fetching.
6. Try JPQL DTO projection joining `Customer.name`.
7. Measure fetch mechanics and driver constraints.
8. Verify identical logical outputs.
9. Avoid nested queries on active MySQL streaming connections when unsupported.
10. Explain why streaming cursors never cure N+1 automatically.

---

## 59. Practice Lab H — First-Level Cache Growth

1. Stream managed `PurchaseOrder` entities in a transaction.
2. Profile heap at 10k, 50k, and 100k rows.
3. Repeat with DTO projections.
4. Test Hibernate read-only query mode.
5. Test `detach` in a safe read-only loop.
6. Test page-sized transactions.
7. Compare entity loads and memory usage.
8. Never call `clear` mid-batch across pending unflushed writes.
9. Document benefits and limits of `StatelessSession`.

---

## 60. Practice Lab I — Keyset Pagination

1. Seed Orders with ascending IDs.
2. Query `WHERE id > :lastId ORDER BY id`.
3. Set `setMaxResults(500)`.
4. Process 500 DTO rows and advance `lastId`.
5. Loop until empty.
6. Assert every ID processes exactly once on static data.
7. Verify full 500-row pages and a partial trailing page.
8. Simulate concurrent `INSERT`/`DELETE` operations.
9. Add high-water mark or snapshot policies if needed.
10. Compare connection hold times against cursor streams.

---

## 61. Practice Lab J — HTTP Exports and Slow Clients

1. Build a streaming HTTP CSV export endpoint.
2. Wire a live DB cursor directly inside the HTTP write callback.
3. Simulate a throttled slow reader client.
4. Observe active pool connections and transaction durations.
5. Enforce concurrent export limits.
6. Implement a chunked background export writing temp files first.
7. Serve downloads afterward from storage.
8. Compare pool utilization and overall throughput.
9. Test mid-download client aborts and resource cleanup.
10. Discuss snapshot consistency and file retention policies.

---

## 62. Practice Lab K — Provider Portability

1. Execute the identical JPQL DTO query on JPA Provider A.
2. Run on Provider B if supported by your project.
3. Document `getResultStream()` underlying implementation behavior.
4. Test resource closure.
5. Inspect JDBC fetch-size support and cursor requirements.
6. Compare memory and latency.
7. Never assume another provider implements Hibernate `scroll()`.
8. Document every adapter and provider dependency clearly.
9. Pick bounded DTO paging as a portable fallback when required.

---

## 63. Practice Lab L — Fair Benchmarking

1. Pin a specific DBMS and exact version.
2. Seed 10k, 100k, and 1m rows.
3. Select identical projected columns.
4. Warm up JVM and queries systematically.
5. Compare `List`, JPA `Stream`, Hibernate `Scroll`, and keyset pages.
6. Record fetch sizes, driver properties, autocommit, and transaction settings.
7. Measure peak heap, GC, total time, first-row latency, bytes, round trips, and pool utilization.
8. Separate warm vs. cold caches.
9. Test both light CPU consumers and slow file-I/O consumers.
10. Report trade-offs rather than declaring a single universal "winner."

---

## 64. Production Checklist Before Shipping Streaming Queries

| Question | What to Verify |
|---|---|
| Do you genuinely need every row? | If not, use `WHERE`/`LIMIT`/paging |
| Do you genuinely need managed entities? | DTO projections may suffice |
| Which JPA provider and exact version? | Know its `getResultStream` internals |
| Stream-backed or list-backed? | Back with observed telemetry |
| JDBC driver and version? | Verify cursor/fetch flags |
| Is `fetchSize` applied at the right layer? | Hibernate Query / JDBC hint |
| Does `fetchSize` actually take effect? | Instrument and measure |
| Does transaction lifetime cover traversal? | Match cursor lifetime |
| Does autocommit align with driver rules? | Critical on PostgreSQL |
| Are connections/result sets closed reliably? | Use `try-with-resources` |
| Handled early exits and exceptions? | Verify cleanup |
| Any `Stream` returned past tx boundary? | Never |
| Is `parallel()` called? | Avoid with JPA `Session` |
| Is `collect(toList)` called? | Avoid on large streams |
| Used Java `sorted`/`distinct`/`groupingBy`? | Check stateful memory cost |
| Are SQL `WHERE`/`ORDER BY` pushed down? | Predicate pushdown |
| Any massive full scans or DB sorts? | Check `EXPLAIN` |
| Any unneeded LOBs or wide columns? | Slim projections |
| Any lazy associations touched in loop? | Eliminate N+1 |
| Any multi-collection `JOIN FETCH`? | Avoid row multiplication |
| Returning entities bloating L1 cache? | DTOs, read-only, detach, or pages |
| Any overly long transactions? | Watch pools, locks, MVCC |
| Could HTTP clients drain slowly? | Decouple DB export from download |
| Need crash recovery/resumption? | Keyset checkpoints |
| Strict snapshot/consistency rules? | Isolation or materialized read models |
| Keyset sort key stable and unique? | Include unique tie-breaker |
| Can concurrent writers mutate rows mid-export? | Define explicit policy |
| Tested on production-matching DBMS? | Never rely only on H2 |
| Measured heap and GC pauses? | Profile runs |
| Measured SQL rows and bytes transferred? | Look past SQL count |
| Monitored pool active/wait metrics? | Check connection pressure |
| Tested mid-stream cancellation? | Verify cleanup |
| Benchmarked cold vs. warm separately? | Keep A/B fair |
| Concurrency/rate limits on exports? | Protect pool and DB |
| Verified full data accuracy? | Functional correctness |
| Would simple `List` fit small results? | Avoid over-engineering |

---

## 65. Common Misconceptions

### 65.1. "`getResultStream` always reads one row at a time from the DB"

False. Providers can materialize a list first, and drivers prefetch batches or buffer full result sets.

### 65.2. "`Stream<T>` automatically uses low heap"

False. `collect(toList)`, stateful ops, ORM persistence contexts, and driver buffers can still consume vast memory.

### 65.3. "Hibernate `scroll` guarantees a DB server-side cursor"

False. Hibernate delegates to JDBC/drivers, which control actual row retrieval mechanics.

### 65.4. "JDBC `fetchSize=100` means the query returns only 100 rows"

False. It hints batch fetch chunking, not SQL `LIMIT`.

### 65.5. "`Stream.limit(100)` equals `setMaxResults(100)`"

False. One filters downstream in Java; the other bounds the JPA query pushdown into SQL.

### 65.6. "`Connection.setAutoCommit` has nothing to do with cursors"

False. It directly governs PostgreSQL JDBC cursor behavior—though never override it directly inside framework transactions.

### 65.7. "`readOnly=true` automatically detaches entities"

False. Read-only hints do not empty the identity map by default.

### 65.8. "DTO streams and entity streams behave identically in memory"

False. Entities accumulate in the persistence context, whereas scalar DTO projections carry no managed entity lifecycle.

### 65.9. "Finishing `Stream.forEach` guarantees resources closed"

False. Always use `try-with-resources`.

### 65.10. "You can return a `Stream` to controllers and iterate anytime"

False. Transactions, `EntityManager`s, and `ResultSet`s close before controllers/serializers consume them.

### 65.11. "`Stream.parallel()` speeds up SQL queries"

False. JPA `Session`s are not thread-safe; parallelizing live cursor consumption breaks correctness.

### 65.12. "`Stream.filter` translates into SQL `WHERE`"

False. Java filters run client-side after fetching rows; move predicates into JPQL to shrink DB output.

### 65.13. "`Stream.sorted` takes almost zero memory"

False. Sorting the full stream is stateful and buffers large datasets.

### 65.14. "`Stream.count()` beats `SELECT COUNT`"

False. `Stream.count()` can scan and pull every row; SQL `COUNT` belongs in the DB.

### 65.15. "`BatchSize` and `fetchSize` are the same setting"

False. One batches lazy association loading; the other hints JDBC result fetching.

### 65.16. "`hibernate.jdbc.batch_size` speeds up streaming `SELECT`s"

False. That setting batches DML writes, not `SELECT` result fetching.

### 65.17. "A streaming query cannot hit N+1"

False. Touching lazy associations inside per-row consumers triggers N+1 queries.

### 65.18. "Joining multiple collections uses less data because it's one query"

False. Row multiplication inflates transferred rows massively.

### 65.19. "Low peak heap automatically means great overall performance"

False. Long cursors can exhaust pools, amplify round trips, strain DB snapshots, and stall other requests.

### 65.20. "Keyset pages always yield an exact consistent snapshot"

False. Concurrent writes across separate page transactions create mixed-time views.

### 65.21. "R2DBC reactive is just JPA `getResultStream()`"

False. Reactive drivers use non-blocking protocols; traditional JPA/JDBC streams still block on I/O.

### 65.22. "H2 tests suffice to validate PostgreSQL cursors"

False. Drivers, wire protocols, and transaction rules differ completely.

### 65.23. "`SQL count = 1` is the best performance KPI"

False. Measure rows, row widths, heap, runtime, GC, and pool saturation.

### 65.24. "One quick benchmark holds across all versions/frameworks"

False. Behavior varies with provider, driver, DBMS, data, query shape, settings, and versions.

---

## 66. Review Questions

1. Why does returning `Stream<T>` not guarantee a server-side cursor?
2. How does JPA's `getResultStream()` API contract differ from `getResultList()`?
3. What default fallback can a provider use to implement `getResultStream()`?
4. Which internal mechanism can Hibernate use instead of a list-backed stream?
5. What layers sit between a Java `Stream` and physical database rows?
6. Does JDBC `ResultSet.TYPE_FORWARD_ONLY` guarantee incremental network fetches?
7. Does `Statement.setFetchSize(200)` restrict SQL output to 200 rows?
8. How does `setMaxResults(200)` differ from `fetchSize`?
9. Why might `Stream.limit(200)` still materialize the entire dataset?
10. Why is `Stream.filter` not equivalent to SQL `WHERE`?
11. Why can Java `sorted()` destroy bounded-memory streaming?
12. How does `collect(toList)` inflate heap?
13. When counting rows, should you use `Stream.count()` or SQL `COUNT`?
14. Must streams still be closed after `forEach`?
15. Why is `try-with-resources` essential for early exits?
16. What happens to resources if the consumer throws an exception?
17. What fails if `EntityManager` closes before draining the `Stream`?
18. Why avoid returning a `Stream` out of a `@Transactional` method for external consumption?
19. What transaction boundaries do Spring Data streaming repositories require?
20. Why doesn't Spring's `readOnly` hint automatically guarantee JDBC streaming?
21. Which autocommit condition do PostgreSQL JDBC cursors normally require?
22. Why must you avoid calling `setAutoCommit` directly inside Spring transactions?
23. Do MySQL JDBC streaming/cursor flags mirror PostgreSQL?
24. Why avoid firing lazy N+1 queries while a MySQL streaming `ResultSet` is open?
25. Is Hibernate `Query.setFetchSize` a portable JPA API?
26. How does Hibernate `@BatchSize` differ from JDBC fetch size when handling N+1?
27. Does `hibernate.jdbc.batch_size` control reads or writes?
28. Why can entity streaming bloat the first-level cache?
29. Which overheads do DTO projections eliminate?
30. When is Hibernate `Query.setReadOnly` appropriate?
31. Does read-only mode strip entities from the persistence context?
32. What limitations apply to detaching entities mid-cursor loop?
33. Why is calling `em.clear()` risky inside transactions with pending writes?
34. How does Hibernate `StatelessSession` differ from regular `EntityManager`/`Session`?
35. What advantages does `ScrollMode.FORWARD_ONLY` offer?
36. Why check Hibernate version before using `ScrollableResults` code?
37. Why are parallel `Stream`s unsafe on `EntityManager`s?
38. Why does multi-collection `JOIN FETCH` still multiply rows inside a `Stream`?
39. When should parent existence filters move into `EXISTS`?
40. What predicate pattern does ascending-ID keyset pagination use?
41. How does keyset pagination release connections between pages?
42. Why does keyset pagination not guarantee export-wide snapshot consistency?
43. How does offset pagination diverge from keyset at huge table sizes?
44. Why can streaming DB cursors directly to slow HTTP clients exhaust connection pools?
45. Does `StreamingResponseBody` preserve the controller's transaction automatically?
46. How does HTTP streaming differ from JDBC streaming?
47. When should exports write to files/object storage via background chunks?
48. How do long DB cursors impact MVCC and transaction lifetimes?
49. Why does `readOnly` not mean `REPEATABLE READ`?
50. What options exist when strict point-in-time snapshots are required?
51. Why can 300 MB of raw payload consume well over 300 MB of JVM heap?
52. How do L1 caches and JDBC buffers differ?
53. How does an unindexed `ORDER BY` hurt time-to-first-row?
54. What are the downsides of overly large fetch sizes?
55. What are the downsides of overly small fetch sizes?
56. Which tools measure peak memory and GC in the JVM?
57. How do you verify a driver truly uses cursors and incremental fetching?
58. Why do functional `Stream` tests fail to prove performance?
59. Which variables must stay constant in benchmarks?
60. When does a simple `List` of 50 DTO rows beat complex streaming?
61. Which warning signs indicate moving from cursors to chunked pagination?
62. How should cancellation and resource cleanup be tested?
63. When must database extraction decouple from HTTP file downloads?
64. Why is SQL statement count alone an insufficient metric?
65. Design an experiment over 100,000 Orders comparing list-backed, cursor-backed, and keyset strategies covering correctness and resource metrics.

---

## 67. Quick Summary Table

| Question | Short Answer |
|---|---|
| Does `getResultStream()` guarantee server cursors? | **No** |
| Can JPA providers return list-backed `Stream`s? | **Yes** |
| Can Hibernate use `scroll`? | **Yes**, depending on version/path |
| Does Hibernate `scroll` force drivers to stream? | **No** |
| What is JDBC `fetchSize`? | A hint controlling fetch batch counts |
| Does `fetchSize` cap total rows? | **No** |
| What is JPA `setMaxResults` for? | Capping query result counts |
| Does `Stream.limit` equal SQL `LIMIT`? | **Not automatically** |
| Do `Stream.sorted`/`collect` hold large datasets? | **Yes, potentially** |
| Are streamed entities kept in L1 cache? | **Yes, potentially** |
| What does DTO projection save? | Managed entity lifecycle overhead |
| Is a transaction needed while iterating cursors? | Usually yes per provider/driver |
| Must `Stream` be closed? | **Yes**, especially cursor-backed ones |
| Safe to return `Stream` past closed EM boundaries? | **No** |
| `Stream.parallel` over JPA cursors? | **Avoid** |
| Does PostgreSQL autocommit matter? | **Yes** for cursor fetching |
| Do drivers and DBMSs differ? | **Yes** |
| Is `@BatchSize` equal to JDBC `fetchSize`? | **No** |
| Does `Stream` cure N+1 automatically? | **No** |
| Does `Stream` cure `JOIN` row multiplication? | **No** |
| Are small `List` queries fine? | **Often ideal** |
| Must long exports pin connections? | Not always; prefer keyset pages |
| Does keyset paging guarantee snapshots? | **No** |
| Does HTTP streaming equal JDBC streaming? | **No** |
| What proves behavior? | SQL, driver traces, heap, GC, pools, latency |
| What should you optimize first? | Query shape, projections, and fetched fields |

### Final Decision Diagram

```text
                  NEED TO READ MANY JPA RESULTS
                               |
                               v
                      How many rows needed?
                          /           \
                 Small, bounded     Very large
                        |               |
                        v               v
                getResultList()      Need Managed Entities?
                + DTO projection         /          \
                                       YES           NO
                                        |             |
                                        v             v
                                Weigh lifecycle    DTO/scalar
                                / L1 cache costs   projection
                                        |             |
                                        +------+------+
                                               |
                                               v
                                 Need processing inside one
                                 long cursor / transaction?
                                      /           \
                                    YES            NO
                                     |              |
                                     v              v
                               JPA Stream /      Keyset pages
                               Hibernate scroll  + short transactions
                                     |              |
                                     v              |
                            Verify provider         |
                            + JDBC cursor mode      |
                            + fetchSize             |
                                     |              |
                                     v              v
                              close resources   checkpoint pages
                              manage EM/tx      bounded memory
                                     |              |
                                     +-------+------+
                                             |
                                             v
                                Measure heap, SQL rows,
                                connection hold times,
                                 throughput, errors
                                             |
                                             v
                                Satisfies correctness,
                                 consistency, and
                                stable operations?
```

**Closing principle:** `getResultStream()` provides only a **Java result-iteration API**. Whether rows actually stream incrementally depends on your JPA provider, JDBC driver, database, fetch size, transaction setup, and how the consumer operates on the `Stream`. Even with real cursors, hydrating managed entities inflates the persistence context, Java operators like `collect(toList)`/`sorted()` materialize full results, and long-lived streams can starve connection pools. Start by **querying strictly needed data with SQL projections, predicates, and ordering**; for huge datasets, weigh cursor-backed DTO processing against **bounded keyset/chunk transactions** matching consistency, heap, and connection-hold constraints. Finally, **verify through measurements** on your actual provider, driver, and DBMS—never infer performance from the word "Stream" in an API name.
