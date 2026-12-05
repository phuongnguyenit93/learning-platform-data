# Releasing Resources When Using Stream or Stopping Reads Early in Spring Data Cassandra

## 1. The scenario: needing 10 events from a table with millions of events

A Spring Boot application stores event history using **Spring Data Cassandra**. The UI only needs to display **the 10 newest events** for a tenant on a given day, yet the corresponding partition may hold tens of thousands of events. A developer might write:

~~~java
List<EventRow> all = repository.findAll();
return all.stream().limit(10).toList();
~~~

The code looks readable, yet it may have already **read and instantiated objects for a huge number of rows** before `limit(10)` executes. A Java `Stream` cannot turn back time to undo Cassandra reads that **already occurred**.

An alternative is using a repository returning `Stream<EventRow>` or reading row by row from the Java driver's `ResultSet` and stopping after 10 rows. That raises critical questions:

- Is the data source **truly lazy**, or was a list already materialized?
- When stopping early, is the **next page** still fetched?
- Must `Stream.close()` be called? Does calling it close `CqlSession`?
- Is the Cassandra Java driver's `ResultSet` a server-side cursor needing `close()` like JDBC?
- When an HTTP client disconnects or cancels a `Flux`, does an already-sent request to Cassandra stop immediately?

This lesson belongs to the **Projections and Pagination** chapter, focusing on **releasing resources when using `Stream` or stopping reads early**. It applies to the `SPRING_DATA_CASSANDRA` module: using entity mapping, repositories, `CassandraTemplate`, and CQL while respecting query-driven table design, partition keys, consistency, paging, and distributed performance.

**After this lesson, you will be able to:**

1. Distinguish **server-side limits** from client-side `Stream.limit(...)`.
2. Use `try-with-resources` properly for **Streams holding closeable resources**.
3. Understand that Java driver 4.x `ResultSet` **has no per-result close method**; `CqlSession` is the long-lived resource whose lifecycle must be managed.
4. Stop iterating early without automatically fetching remaining pages, while accounting for **prefetching** and in-flight network requests.
5. Choose projections, `LIMIT`, page size, paging state, and reactive cancellation to match your requirements.
6. Write tests verifying returned row counts, closed resources, and mid-stream error/cancellation scenarios.

## 2. Distinguishing five things commonly called "streaming"

| Concept | What it really is | Guarantees saving Cassandra I/O? |
| --- | --- | --- |
| `List<T>.stream()` | Java Stream reading from an **in-memory List** | **No**: all data may have already been fetched |
| Repository query returning `Stream<T>` | Result stream provided by Spring Data **if supported by the module/version** | **Depends on implementation**; must verify fetching and closing |
| Java driver `ResultSet` | Synchronous result supporting **automatic pagination during iteration** | **May** avoid fetching unneeded pages, subject to buffering/prefetch |
| Driver `AsyncResultSet` | Page-by-page async result with `fetchNextPage()` | Can explicitly choose **not to request the next page** |
| Reactive `Flux<T>` | Publisher supporting subscription/demand/cancellation | Can reduce demand, yet **does not guarantee canceling already-sent requests immediately** |

**A Stream is not a server-side cursor.** Distinguish three layers:

~~~mermaid
flowchart TD
    A[HTTP request / Service] --> B[Repository or Template or CqlSession]
    B --> C[CQL sent to Cassandra]
    C --> D[Result pages already fetched into driver]
    D --> E[Java objects / Stream / Flux]
    E --> F{Consumer still needs data?}
    F -->|Yes| G[Continue reading or fetch next page]
    F -->|No| H[Do not actively fetch remaining pages]
    H --> I[Drop references, close owned resources]
~~~

**Condition for early stopping to pay off:** the application must stop **before** issuing unnecessary fetches. Stopping at `List.stream().limit(10)` after the entire result set has already become a `List` saves none of the preceding fetches.

## 3. Query-driven table first, Stream second

Suppose an API needs the newest events for **one tenant on one day**:

~~~sql
CREATE TABLE events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

| Column | Role | Impact |
| --- | --- | --- |
| `tenant_id` and `event_day` | **Composite partition key** | Both must be specified to read a single partition |
| `occurred_at` | First clustering column, `DESC` | Newer events appear first in the partition |
| `event_id` | Second clustering column, `ASC` | Disambiguates events with identical timestamps |
| `event_type` | Regular column | Can be projected into results |
| `payload` | Regular column, potentially large | No need to transfer when only displaying summaries |

CQL directly serving the top-10 screen:

~~~sql
SELECT event_id, occurred_at, event_type
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 10;
~~~

This is usually **far better** than an unbounded query wrapped in a Stream taking 10 items:

1. `WHERE` pinpoints the exact partition.
2. Clustering order already sorts **newest first**, avoiding loading and sorting in Java.
3. `SELECT` fetches only the **three needed columns**, skipping potentially huge `payload` values.
4. `LIMIT 10` enforces a **total row cap at Cassandra**.

If the screen needs only 10 events, start here. Streams are useful when you need **controlled sequential processing of large result sets**, not as a replacement for server-side limits.

## 4. Projections save data per row, not total row count

**Projection** means choosing only the columns/properties needed by the use case. There are two aspects:

- **CQL-side projection:** `SELECT event_id, occurred_at, event_type` prevents Cassandra and the driver from sending/decoding `payload`.
- **Java-side projection:** maps those columns to a DTO/interface instead of the full entity, depending on Spring Data query/mapping configuration.

Illustrative DTO:

~~~java
import java.time.Instant;
import java.util.UUID;

public record EventSummary(
    UUID eventId,
    Instant occurredAt,
    String eventType
) {}
~~~

When using the Java driver directly, construct `EventSummary` from the selected columns. When using Spring Data repositories, verify your version's projection support and the actual CQL generated; **never assume that returning a Java DTO guarantees the server skipped other columns**.

| Technique | Reduces columns? | Reduces total rows? | Helps lifecycle management? |
| --- | --- | --- | --- |
| `SELECT` only needed columns | **Yes** | No | Indirectly cuts transferred data and object mapping |
| `LIMIT 10` | No | **Yes** | Query finishes after at most 10 rows |
| Page size 100 | No | No | Splits results into fetch batches |
| `Stream.limit(10)` on a `List` | Does not alter CQL | **Not on the server** | Only caps processing of the in-memory `List` |
| Stopping `ResultSet` iteration after 10 rows | No | Not necessarily: first page already fetched | Can avoid fetching unneeded later pages |

**Order of priority:** query-driven table design -> select appropriate columns -> cap rows on the server if known upfront -> then pick Java consumption and closing mechanics.

## 5. Java Stream implements AutoCloseable, yet terminal operations do not close it

In Java, `java.util.stream.Stream<T>` extends `AutoCloseable`, allowing `try-with-resources`:

~~~java
try (Stream<EventSummary> stream = openEventStream()) {
    return stream
        .filter(this::isRelevant)
        .limit(10)
        .toList();
}
~~~

Here `openEventStream()` is an **illustrative method** returning a `Stream`. If the stream registers an `onClose` handler holding real resources, `try-with-resources` guarantees `close()` runs both on normal completion and when an exception is thrown.

**Easy-to-miss detail:** terminal operations such as `count()`, `findFirst()`, `forEach()`, `collect(...)`, and `toList()` **do not automatically call `Stream.close()`**. Even a short-circuiting operation like `limit(10)` or `findFirst()` does not close the stream.

~~~java
Stream<EventSummary> stream = openEventStream();
EventSummary first = stream.findFirst().orElse(null);
// If the underlying stream holds resources, omitting close() can cause leaks.
~~~

For resource-backed streams, always use `try-with-resources` or `finally` with clear ownership rules.

### 5.1. What does Stream.close() actually do?

`close()` marks the stream closed and runs any registered `onClose` handlers. A Java `Stream` itself **has no knowledge** of Cassandra, JDBC, network, or session resources unless the stream source **attaches** cleanup logic.

Pure-Java example illustrating semantics:

~~~java
AtomicBoolean closed = new AtomicBoolean();

try (Stream<Integer> numbers = Stream.of(1, 2, 3)
        .onClose(() -> closed.set(true))) {
    List<Integer> firstTwo = numbers.limit(2).toList();
}

assertTrue(closed.get());
~~~

This snippet needs imports for `AtomicBoolean`, `Stream`, `List`, and assertions. The handler proves `close()` ran; **it does not prove any database resource was released**.

### 5.2. Never return a Stream and close it before the caller consumes it

**Wrong:**

~~~java
public Stream<EventSummary> events() {
    try (Stream<EventSummary> stream = openEventStream()) {
        return stream;
    }
}
~~~

The stream is closed upon exiting `try` before the caller ever iterates over it. When a stream reads from a closeable source, this is an **ownership and lifetime** bug.

A safer pattern is **consuming and closing within the same service scope**, or explicitly documenting that the caller owns and must close the stream:

~~~java
public List<EventSummary> firstTenEvents() {
    try (Stream<EventSummary> stream = openEventStream()) {
        return stream.limit(10).toList();
    }
}
~~~

**For repository streaming:** use this pattern only if Spring Data Cassandra **actually supports `Stream<T>` return types in your project's version** and the stream is wired properly. Spring Data modules do not all share identical streaming, lifecycle, or conversion semantics.

## 6. Repositories returning Stream: verify support and close contracts

A repository method can express intent as:

~~~java
import java.time.LocalDate;
import java.util.UUID;
import java.util.stream.Stream;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    // Example declaration to verify on your Spring Data Cassandra version.
    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1")
    Stream<EventRow> streamForDay(UUID tenantId, LocalDate eventDay);
}
~~~

**This shows desired API shape, not a guarantee that every Spring Data Cassandra version supports repository streaming.** Test repository initialization and execution against a test Cassandra instance to verify: whether the framework accepts `Stream`, whether it fetches lazily, and what `close()` actually cleans up.

If `Stream` return types are supported, keep lifetime explicit in the service layer:

~~~java
public List<EventSummary> firstTen(UUID tenantId, LocalDate day) {
    try (Stream<EventRow> rows =
             repository.streamForDay(tenantId, day)) {
        return rows
            .limit(10)
            .map(row -> toSummary(row))
            .toList();
    }
}
~~~

This snippet assumes Java `Stream.toList()`, defined DTO/entity classes, and a `toSummary(...)` conversion method on the service.

**What you must NOT assume:**

- That the `Stream` is guaranteed to be **lazy**; the framework may have materialized results.
- That `limit(10)` fetches only 10 rows from Cassandra; the driver may have fetched a larger page.
- That closing a repository stream closes `CqlSession`; the shared session must stay alive for other requests.
- That a repository stream can be handed off to another thread and held open arbitrarily; context, mapper, or underlying lifecycles may become invalid.

If your version does not support streaming repositories, **do not force it with casts**. Use `CqlTemplate`, `CqlSession` with `ResultSet`/`AsyncResultSet`, or bounded/paged queries using supported APIs.

## 7. Java driver 4.x ResultSet: no per-result close()

In **DataStax/Apache Cassandra Java driver 4.x**, `CqlSession` is the long-lived resource closed when the application shuts down, whereas synchronous `com.datastax.oss.driver.api.core.cql.ResultSet` **does not have a JDBC-style `close()` method**.

A synchronous query:

~~~java
PreparedStatement ps = session.prepare(
    "SELECT event_id, occurred_at, event_type " +
    "FROM app_ks.events_by_tenant_day " +
    "WHERE tenant_id = ? AND event_day = ?"
);

BoundStatement stmt = ps.bind(tenantId, day)
    .setPageSize(50);

ResultSet result = session.execute(stmt);
~~~

`session` is a `CqlSession` initialized for the target cluster/local datacenter, outliving individual requests. This snippet requires importing driver 4.x CQL types. `setPageSize(50)` configures **page size**, not a total row cap.

### 7.1. Stopping after 10 rows

~~~java
List<EventSummary> summaries = new ArrayList<>();
Iterator<Row> rows = result.iterator();

while (summaries.size() < 10 && rows.hasNext()) {
    Row row = rows.next();
    summaries.add(new EventSummary(
        row.getUuid("event_id"),
        row.getInstant("occurred_at"),
        row.getString("event_type")
    ));
}

return summaries;
~~~

This code sits inside a method returning `List<EventSummary>` and needs imports for `ArrayList`, `Iterator`, `List`, and `Row`. The loop **does not consume remaining rows** and avoids calling `result.all()`.

**Keep in mind:** `session.execute(...)` already received the **first page**. With page size 50, taking 10 rows **does not mean the server sent only 10 rows**. The driver may also **prefetch** the next page depending on timing and settings; stopping iteration avoids further fetches, yet **there is no absolute guarantee that only 10 rows' worth of bytes crossed the wire**.

### 7.2. Never call ResultSet.close() or close the session mid-request

**Invalid API/lifecycle usage:**

~~~java
// Invalid pseudocode - Java driver 4.x ResultSet has no close():
result.close();

// Wrong when session is a shared Spring bean:
session.close(); // Never close the session after every 10-row fetch.
~~~

The snippet above intentionally demonstrates **invalid code and an anti-pattern**—do not copy it to compile.

When remaining pages are unwanted, **stop iterating** and drop references to unused `ResultSet`/`Row`/collections. The driver manages internal pools and buffers; the application closes **`CqlSession` according to its application lifecycle**, never per `ResultSet`.

**Cassandra paging is not a JDBC server cursor:** paging state typically marks a query's continuation position rather than holding a long-lived server-side cursor requiring a `CLOSE` command upon stopping early. Still, in-flight requests/pages and client buffers consume resources until completed or garbage-collected.

## 8. Never call ResultSet.all() when you need only a few rows

Java driver traversal options:

| API / processing style | Behavior | When to use |
| --- | --- | --- |
| `result.one()` | Reads the next single row or `null` when exhausted | Single-row lookups or manual loop reads |
| `for (Row row : result)` | Iterates to completion unless `break` is used | When the full result set is genuinely needed |
| `result.iterator()` + stop condition | Requests subsequent elements only as needed | Sequential processing with early exit |
| `result.all()` | Collects **all remaining rows** into a `List` | Only when row count is strictly bounded and small |
| `StreamSupport.stream(result.spliterator(), false)` | Wraps the iterator in a sequential Java Stream | Usable, yet **adds no driver close mechanism** |

An anti-pattern:

~~~java
List<Row> everyRow = result.all();
List<EventSummary> firstTen = everyRow.stream()
    .limit(10)
    .map(this::toSummary)
    .toList();
~~~

`all()` forces the driver to fetch all remaining pages and materialize every row before `limit(10)` runs. With millions of results, this causes **heap pressure, GC pauses, high latency, and timeouts**.

When you truly want only 10 rows, **`LIMIT 10` in CQL** remains best. If filtering depends on Java-only logic, iterate sequentially, stop as soon as enough items are found, and cap the total rows/range scanned.

## 9. Wrapping ResultSet in a Stream: close() has no magic effect

You can build a Java Stream from a `ResultSet`:

~~~java
import java.util.stream.Stream;
import java.util.stream.StreamSupport;

Stream<Row> rows =
    StreamSupport.stream(result.spliterator(), false);

List<EventSummary> firstTen;
try (rows) {
    firstTen = rows
        .limit(10)
        .map(this::toSummary)
        .toList();
}
~~~

This assumes `result` and `toSummary(...)` exist and Java supports `toList()`. `try-with-resources` closes the **Java Stream**, yet a stream built from `ResultSet.spliterator()` does **not attach a connection-owning close handler**. Therefore:

- `rows.close()` does not become `result.close()`, because driver 4.x `ResultSet` has no such API.
- `rows.close()` must not close the shared `session`.
- Early stopping happens because of the **short-circuit operation and stopping iteration**, not an underlying "cancel all Cassandra work" command.
- Never call `parallel()` on a `ResultSet` backed by paging state and I/O. Sequential traversal keeps consumption and ordering predictable.

This is why you must inspect a Stream's **source and ownership** instead of mechanically reciting "every Stream must be closed to free a connection". Streams backed by plain Java `List`s hold no resources; streams backed by databases or files **may** hold closeable resources.

## 10. Distinguishing LIMIT, page size, paging state, and Stream.limit

| Technique | Where set? | Key effect |
| --- | --- | --- |
| `LIMIT 10` | CQL / server | At most 10 rows for **the entire query** |
| `setPageSize(50)` | Statement / driver | Targets the size of **each fetch batch**; does not cap totals |
| Paging state | Driver / protocol | Continuation marker for a multi-page query |
| `Stream.limit(10)` | Java / client | Stops accepting items after 10; I/O savings depend on whether source is lazy |
| `SELECT` only three columns | CQL / server | Shrinks data per **row** |

Example when wanting the top 10:

~~~sql
SELECT event_id, occurred_at, event_type
FROM app_ks.events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 10;
~~~

Place row limits in **CQL**, not merely in Java. In driver code:

~~~java
PreparedStatement ps = session.prepare(
    "SELECT event_id, occurred_at, event_type " +
    "FROM app_ks.events_by_tenant_day " +
    "WHERE tenant_id = ? AND event_day = ? LIMIT 10"
);

BoundStatement stmt = ps.bind(tenantId, day).setPageSize(10);
ResultSet result = session.execute(stmt);
~~~

When `LIMIT 10` pairs with page size 10, the intent is clear on both sides; **page size remains a fetch option** subject to driver/server runtime behavior.

### 10.1. When multiple pages are needed, do not hardcode LIMIT 10 across all data

A "view the 10 newest events" API can use `LIMIT 10`. A "browse history, 10 events per page" API needs proper **paging design**—typically paging state or cursors—rather than keeping `LIMIT 10` and re-running the query expecting "the next 10 rows".

**`LIMIT` caps total rows of a query**, while **page size** splits that query's rows into fetch chunks. In Cassandra, never rely on SQL-style arbitrary `OFFSET` to jump to page N.

Paging state depends on the query and parameters; if exposed via an API, **bind it to tenant, filters, sort order, and permissions**, never allowing one request's token to be reused for another.

## 11. Async driver: explicitly choosing not to fetch the next page

When using Java driver 4.x `CqlSession.executeAsync(...)`, `AsyncResultSet` isolates each page cleanly. Example of a service reading only the **first page** and nothing more:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public CompletionStage<List<EventSummary>> firstPage(
        UUID tenantId, LocalDate day) {
    BoundStatement query = prepared.bind(tenantId, day)
        .setPageSize(25);

    return session.executeAsync(query).thenApply(page -> {
        List<EventSummary> summaries = new ArrayList<>();
        for (Row row : page.currentPage()) {
            summaries.add(new EventSummary(
                row.getUuid("event_id"),
                row.getInstant("occurred_at"),
                row.getString("event_type")
            ));
        }
        return summaries;
        // Do not call page.fetchNextPage(): process only the first page.
    });
}
~~~

`session` and `prepared` are initialized service fields; `prepared` runs `SELECT ... WHERE tenant_id = ? AND event_day = ?` without a total `LIMIT 25`. Import `UUID`, `LocalDate`, and Spring/driver types per project; this demonstrates Java driver 4.x.

**Advantage:** the code explicitly decides whether to call `fetchNextPage()`. If only the first page is processed, **no subsequent fetch command is ever issued**.

**Limitation:** the initial `executeAsync(...)` already sent the request and received page 1; it cannot be "recalled" merely by skipping the next page. Nor should you assume the returned page size is **always exactly** 25 rows under all query and server conditions.

### 11.1. When reading to completion, cap total work

With multiple pages, a typical flow looks like:

~~~text
executeAsync(statement)
  -> currentPage()
  -> process rows and check quota
  -> still need data + hasMorePages() ?
       YES -> fetchNextPage()
       NO  -> finish and release references
~~~

Never write unbounded recursion just because `hasMorePages()` remains true. APIs should cap row count, processing time, page count, and/or data size. In async processing, manage cancellation, exceptions, and concurrency to avoid accumulating thousands of pages in memory.

## 12. Reactive Flux and cancellation: stopping demand does not immediately cancel I/O

If an application uses **Reactive Spring Data Cassandra** or a publisher wired to the Java driver, results are typically exposed as **`Flux<T>`**. Reactive Streams support **demand/backpressure** and **cancellation**.

Illustrative snippet:

~~~java
Flux<EventSummary> summaries =
    reactiveService.findForDay(tenantId, day)
        .map(this::toSummary)
        .take(10)
        .doFinally(signal -> log.debug("Stream finished: {}", signal));
~~~

This snippet assumes `reactiveService` returns `Flux<EventRow>`, `toSummary`, and a logger, with Reactor `Flux` imported. `take(10)` consumes at most 10 items and then **cancels the upstream subscription** per Reactor semantics.

**What to expect and what NOT to expect:**

- Cancellation signals that the consumer **no longer wants data**, letting the publisher stop fetching/emitting more.
- The publisher/driver **may already hold buffered rows or an in-flight Cassandra request**. Cancellation does not guarantee the server immediately aborts an already-sent request.
- `doFinally(...)` is useful for observing completion, error, or cancel signals. It does not automatically close `CqlSession`.
- Never write `doOnCancel(() -> session.close())` when `session` is a **shared Spring bean**; a single client canceling an HTTP request must not tear down the whole application's cluster connection.
- Actual reactive publisher behavior, backpressure, and lifecycle details depend on your Spring Data Cassandra and driver versions; test in a production-like environment.

### 12.1. Resource ownership in reactive code

If a publisher **creates a dedicated per-subscription resource** (such as an isolated `AutoCloseable`), it must clean up that resource on complete/error/cancel. Reactor provides patterns like `using` or `usingWhen` depending on resource type. However, a shared Spring `CqlSession` is **not a per-subscription resource**, so closing it on cancel is a bug.

Never conflate **disposing a subscription** with **closing all cluster resources**. Draw clear ownership boundaries.

## 13. CqlSession lifecycle in Spring Boot

Proper lifecycle for a typical application:

~~~mermaid
flowchart TD
    A[Spring ApplicationContext starts] --> B[Create 1 or a few intentional CqlSessions]
    B --> C[Repositories / CassandraTemplate / CqlTemplate / services]
    C --> D[Request A]
    C --> E[Request B]
    C --> F[Request C]
    D --> G[Per-request ResultSet / Stream / Flux]
    E --> H[Per-request ResultSet / Stream / Flux]
    F --> I[Per-request ResultSet / Stream / Flux]
    G --> J[Complete / stop early / cancel: clean up request resources]
    H --> J
    I --> J
    J --> K[CqlSession stays alive for subsequent requests]
    K --> L[Spring context shuts down: CqlSession.close()]
~~~

**Ownership rules:**

- **Spring context** owns the `CqlSession` it creates, closing it on application shutdown.
- **Service/request** owns local read structures and must stop consuming when satisfied; if using a supported `Stream` with a close handler, close it when done.
- **The driver** owns connection pools, metadata, and internal buffers; these must never be closed just because one read ended.
- **The application** owns quotas, timeouts, paging, and concurrent request limits.

Never call `CqlSession.builder().build()` per query, and never store unused sessions or results in static collections. If an application connects to multiple keyspaces/sessions, distinguish beans clearly with `@Qualifier` and apply the **same lifecycle rules** to each session.

### 13.1. Manually configured session bean

If configuring a session manually in Spring (instead of relying on auto-configuration):

~~~java
@Bean(name = "eventSession", destroyMethod = "close")
CqlSession eventSession() {
    return CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("dc1")
        .withKeyspace(CqlIdentifier.fromCql("app_ks"))
        .build();
}
~~~

Import `@Bean`, `CqlSession`, `InetSocketAddress`, and `CqlIdentifier` inside an appropriate configuration class. `dc1` is a placeholder DC name—replace it with your actual value. **Do not register a duplicate session bean** if Spring Boot already auto-configures the bean your app uses.

`destroyMethod = "close"` only tells Spring to close the session when the context shuts down. It does **not** ensure every `ResultSet` closes when a Java Stream stops, nor does it create per-request transactions or cursors.

## 14. Safe early stopping: execution checklist

### 14.1. When you know upfront you need at most N rows

1. Specify the **full partition key** and matching clustering order.
2. Project via `SELECT` only the columns you need.
3. Put `LIMIT N` in the CQL query.
4. Pick a reasonable page size relative to N and the workload; avoid huge page sizes.
5. Map at most N rows to DTOs and return; do not use `Stream` to mask query issues.

### 14.2. When you do not know upfront how many rows will be scanned

For example, stopping once **10 valid events** match a complex business rule not easily expressed in CQL:

1. Restrict the **partition/day** and exclude unneeded columns.
2. Pick a moderate page size to avoid overfetching too much per trip.
3. Iterate sequentially; increment the counter only when a row passes the check.
4. Exit the loop immediately once 10 matches are found or the scan/time budget is hit.
5. Never call `all()`, and never retain references to rejected rows.
6. If using a Java Stream with a close handler, close it in `finally`/`try-with-resources`.
7. Emit metrics for rows examined, pages fetched, latency, and early-stop rate.

Example with explicit budget:

~~~java
int examined = 0;
int accepted = 0;
int maxExamined = 500;
List<EventSummary> output = new ArrayList<>();

Iterator<Row> iterator = result.iterator();
while (accepted < 10
        && examined < maxExamined
        && iterator.hasNext()) {
    Row row = iterator.next();
    examined++;
    if (isRelevant(row)) {
        output.add(toSummary(row));
        accepted++;
    }
}
~~~

`isRelevant(...)` and `toSummary(...)` are domain methods. Put quota checks **before** `iterator.hasNext()` so the iterator is not asked for another row once the budget is reached. Note that `hasNext()` can still trigger fetching the next page while below quota; for strict per-fetch control, use the page-based async API and call `fetchNextPage()` only when more data is still needed.

**Important:** filtering many rows in Java is only a bounded workaround for rare conditions. If `isRelevant` is a common access pattern, design a query-driven table or appropriate index instead of routinely scanning 500 rows to find 10.

## 15. Common ways resources are leaked or overconsumed

| Anti-pattern | Impact | How to fix |
| --- | --- | --- |
| `repository.findAll().stream().limit(10)` | Can fetch huge row counts before truncating | Query by partition key with `LIMIT 10` |
| `result.all()` followed by taking a few items | Loads all remaining pages; spikes heap/GC | Iterate row by row or apply server-side `LIMIT` |
| Repository returns `Stream` and caller omits closing | May hold underlying resources longer than needed | Use `try-with-resources` when source stream requires closing |
| Returning `Stream` out of a service after closing it inside | Caller receives an already-closed stream | Consume within owning scope or transfer ownership explicitly |
| Calling `stream.close()` thinking `CqlSession` closed | Confuses lifecycle boundaries | Close session only on `ApplicationContext` shutdown |
| Calling `session.close()` after reading 10 rows | Subsequent requests fail on a closed session | Reuse session across the bean lifecycle |
| Calling `ResultSet.close()` on Java driver 4.x | Method does not exist | Stop iterating, skip further fetches, drop references |
| `Stream.parallel()` over a driver `ResultSet` | Uncontrolled reads and lost ordering | Iterate sequentially or design explicit distributed workers |
| `take(10)` on `Flux` closing shared session in `doFinally` | Tears down the entire app's connection | Cancel subscription only; keep session alive |
| Holding global `List<Row>` / `ResultSet` as a "cache" | Inflates memory and extends data lifetimes | Cache compact DTOs with size caps and TTLs |
| Huge page size to "reduce requests" | Overfetching, high heap, bad tail latency | Benchmark and set a balanced page size |
| No cap on examined rows during Java filtering | Prolonged scans wasting replica/CPU resources | Enforce scan quotas and query-first modeling |

Not every "unclosed Stream" causes a **Cassandra connection leak**. Whether an issue occurs depends on **what resources the Stream source holds and whether it has an `onClose` handler**. Evaluating accurately avoids both extremes: ignoring genuine resource cleanup, or accidentally closing the shared `CqlSession`.

## 16. Errors, timeouts, cancellation, and partial results

### 16.1. Query returns 0 rows

If CQL succeeds with no matching rows, `ResultSet.one()` returns `null` or list APIs return an empty collection. This is a valid empty result.

### 16.2. Error occurs while fetching a subsequent page

Even when page 1 succeeds, a later fetch can fail due to:

- Unavailable replicas/nodes or network slowdowns.
- Request timeouts or exhausted retry policies.
- Incompatible data or codec failures while mapping a later column.
- Request cancellation or exhausted application quotas.

**Never turn errors into empty results as though the whole query finished cleanly.** If the API allows partial responses, design explicit `partial`/cursor/error status contracts; otherwise propagate the error. `try-with-resources` still helps because it invokes close handlers even when an exception interrupts the pipeline.

### 16.3. Cancellation cannot "undo" already-sent data

With async/`Flux`, canceling a subscription or stopping iteration **prevents requesting further data** where supported by the publisher/driver, yet:

- A request already sent to Cassandra may still be executing.
- Received pages may remain in driver buffers until dereferenced.
- An already-dispatched write request is **not rolled back** because the client stopped waiting.
- There is no global "commit/rollback" triggered simply by closing a stream.

Therefore, separate **the decision to stop reading** from **consistency guarantees** for data operations.

## 17. Testing closing and early stopping

### 17.1. Unit test verifying Java Stream closes on early limit

A Cassandra-independent unit test for `try-with-resources`:

~~~java
@Test
void closesStreamEvenWhenLimitStopsEarly() {
    AtomicBoolean closed = new AtomicBoolean(false);
    AtomicInteger visited = new AtomicInteger();

    try (Stream<Integer> stream = Stream.of(1, 2, 3, 4, 5)
            .peek(value -> visited.incrementAndGet())
            .onClose(() -> closed.set(true))) {
        assertEquals(List.of(1, 2), stream.limit(2).toList());
    }

    assertEquals(2, visited.get());
    assertTrue(closed.get());
}
~~~

Uses JUnit 5, `AtomicBoolean`, `AtomicInteger`, `Stream`, and `List` with `Stream.toList()`. This tests **Java Stream semantics**—it neither proves the driver fetched only two rows nor proves a session was closed.

### 17.2. Unit test verifying closing when mapping throws

~~~java
@Test
void closesStreamWhenMappingThrows() {
    AtomicBoolean closed = new AtomicBoolean();

    assertThrows(IllegalStateException.class, () -> {
        try (Stream<Integer> stream = Stream.of(1, 2, 3)
                .onClose(() -> closed.set(true))) {
            stream.map(value -> {
                if (value == 2) {
                    throw new IllegalStateException("Invalid item");
                }
                return value;
            }).toList();
        }
    });

    assertTrue(closed.get());
}
~~~

This demonstrates why a mid-pipeline exception **does not skip cleanup** when ownership scopes are written properly.

### 17.3. Integration tests against Cassandra

Create the keyspace and `events_by_tenant_day` table in a test environment, then:

1. Insert **at least 120 events** into one tenant/day plus a few rows into another tenant/day.
2. Read the top 10 using **CQL `LIMIT 10` with a three-column projection**; verify at most 10 rows arrive in exact clustering order.
3. Read the same partition via the driver with page size 25 and **iterate only 10 rows**; verify 10 DTOs and never call `result.all()`.
4. Read using `AsyncResultSet`; process only `currentPage()` without calling `fetchNextPage()`. Measure/observe actual network requests if tracing/metrics are available.
5. If your project's Spring Data Cassandra version supports repository `Stream<T>`, verify whether the stream reads lazily and whether `close()` triggers cleanup handlers; do not assume JDBC behavior.
6. Test canceling a `Flux` or stopping immediately after 10 rows; observe that demand stops while an already-sent request may still complete.
7. Verify **`CqlSession` stays alive** to serve second and third requests after the earlier stream/result stops.
8. Deliberately make the mapper throw mid-stream and verify the stream/resource handler still runs.
9. Test 0-row results and timeouts/failures on page 2, distinguishing **empty** from **error**.
10. Measure heap, mapped row count, latency, page fetches, replica load, and session/connection counts before and after tests.

**Never run stress tests, node failures, or fault injection against production Cassandra.** Use an isolated test environment, clean up fixtures actively, and keep page sizes and data volume bounded to control costs.

### 17.4. Table of evidence to collect

| Observation | What you CAN conclude | What you must NOT conclude |
| --- | --- | --- |
| `Stream.onClose` ran | The Java stream was closed | That a Cassandra session/connection definitely closed |
| Consumer processed exactly 10 rows | Early-stop logic worked | That Cassandra sent only 10 rows over the network |
| `LIMIT 10` is in the CQL | The query has a 10-row total cap | That the partition/cluster is healthy and always fast |
| `fetchNextPage()` was not called | Code did not actively request the next page | That zero requests are in flight or all buffers were freed instantly |
| A `Flux` emitted cancel | Upstream received the stop-demand signal | That the server query aborted instantly using zero more CPU |
| Session runs the next query cleanly | Shared resource was not mistakenly closed | That no stray object/stream references are retained |

## 18. Operational monitoring and practical optimization

Evaluate an "early stopping" mechanism on both **Cassandra I/O** and **JVM memory pressure**:

- **CQL query shape:** full partition key present, `LIMIT`/projections applied, no `ALLOW FILTERING`.
- **Rows read vs. materialized:** compare driver-received rows against DTOs actually returned by the API.
- **Page size and fetch counts:** page 1 often holds more rows than the consumer uses; overly large page sizes cause overfetching.
- **Latency percentiles:** especially first request, subsequent pages, and behavior during slow nodes.
- **Heap/GC:** avoid `ResultSet.all()` and `collect(toList())` over unbounded streams.
- **`CqlSession`/connection counts:** should remain stable per application topology, never growing per request.
- **Reactive subscriptions:** monitor timeouts, cancellations, and incomplete publishers.
- **Tombstones / partition size:** even a `LIMIT 10` query can be costly on huge partitions or heavily tombstoned data.

**Optimize in order:** fix table model and CQL predicates -> shrink columns/row width -> cap total rows -> tune page size and consumption style -> manage close/cancel -> re-measure. Do not start by converting every repository method into `Stream` hoping I/O savings happen automatically.

## 19. Comprehensive exercise

**Assignment:** implement `GET /tenants/{tenantId}/events?day=2026-11-25&limit=10` returning summaries of the newest events in one partition; also add a task that processes events in the day sequentially and **stops once 10 valid events are found**.

Steps:

1. Create `events_by_tenant_day` per the schema above and seed 120 test events.
2. Write the top-N query with **full tenant/day**, three-column projection, and `LIMIT` bounded by API policy.
3. Use a repository/`CassandraTemplate` for an appropriate entity use case; verify generated CQL against projection goals.
4. Write a Java driver version using `PreparedStatement`, `BoundStatement`, and `ResultSet.iterator()`; stop after 10 DTOs.
5. Compare rows processed by `result.all().stream().limit(10)` vs. stopping the iterator early; measure memory/latency in a test environment.
6. Build a `Stream` with an `onClose` handler proving `try-with-resources` runs both with `limit(...)` and when mapping throws an exception.
7. If repository `Stream<T>` is supported in your Spring Data version, test it and verify close/lazy behavior via integration tests; otherwise use driver pages.
8. Use `AsyncResultSet` to read the first page and **explicitly skip calling `fetchNextPage()`** once enough data is collected.
9. Test a `Flux` with `take(10)`; cancel the subscription and verify the shared session still serves new requests.
10. Hit the endpoint repeatedly, verifying session/connection counts do not grow per request and no handler calls `close()` on the shared session.
11. Simulate a next-page fetch failure or mapper error to verify cleanup and error reporting without turning failures into fake empty lists.
12. Write a short explanation contrasting **`LIMIT`, page size, paging state, Stream limit, and Flux cancellation**.

**Pass criteria:** you know how to **place limits directly in CQL when possible**, **avoid unbounded materialization**, **close resource-backed Streams in the right scope**, **avoid closing the shared `CqlSession`**, and recognize that stopping reads early cannot retroactively undo already-executed I/O.

## 20. Self-check questions

1. Why can `repository.findAll().stream().limit(10)` consume far more memory and network bandwidth than a CQL `LIMIT 10` query?
2. Does `Stream.limit(10)` automatically close the `Stream` after receiving 10 elements?
3. When does `try-with-resources` around a `Stream` have real effect?
4. Does `Stream.close()` close Spring Data Cassandra's `CqlSession` by default?
5. Why must you never call `ResultSet.close()` in Cassandra Java driver 4.x?
6. When stopping `ResultSet` iteration after 10 rows, what may have already been fetched beforehand?
7. How does `ResultSet.all()` differ from a bounded iterator loop?
8. What is the difference between CQL `LIMIT`, driver page size, and paging state?
9. Why is `SELECT event_id, occurred_at, event_type` better than `SELECT *` when building only a summary?
10. Why must a repository method returning `Stream<T>` be verified for support, laziness, and cleanup per version?
11. Why must you never return a `Stream` that was already closed in a service's `try` block?
12. If you create `StreamSupport.stream(result.spliterator(), false)`, does calling `close()` close a Cassandra server cursor?
13. How do `AsyncResultSet.currentPage()` and `fetchNextPage()` help manage early stopping?
14. When `Flux.take(10)` cancels upstream, does it guarantee all in-flight Cassandra requests abort immediately?
15. Why must `doFinally` or `doOnCancel` never close the shared `CqlSession`?
16. If a screen needs to paginate through multi-page history, why can't you keep `LIMIT 10` fixed and expect subsequent calls to return other pages?
17. Why can a `LIMIT 10` query still be slow when a partition has heavy tombstones or overloaded nodes?
18. Which tests prove a stream was closed, and which tests prove Cassandra workload was actually reduced?

**Takeaway:** When you need little data from **Spring Data Cassandra**, **design queries with a valid partition key, tailored projection, and CQL limits** first. With `Stream`, know whether the source is lazy and holds closeable resources; terminal operations do not call `close()`. With the Java driver, **synchronous `ResultSet` has no per-result `close()`**, so stop iterating and skip fetching further pages; **close `CqlSession` only at application shutdown**. With reactive `Flux`, cancellation stops future demand yet does not guarantee immediate recall of already-sent I/O. Managing resource boundaries cleanly is the foundation for safe, efficient distributed paging and data processing.
