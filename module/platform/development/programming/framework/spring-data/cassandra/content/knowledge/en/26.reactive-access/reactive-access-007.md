# Reading by Page and Avoiding Buffering Full Results in Memory

In **Spring Data Cassandra**, queries returning `Flux<T>` create the impression that every row is processed "one by one" and the application will never run out of memory. That is **not automatically true**. A `Flux` can still be collected into a `List` with `collectList()`, retained by `cache()` or `sort()`, or read faster than downstream can handle. Moreover, **Apache Cassandra paging**, **Reactor backpressure**, and **HTTP API pagination** are three distinct layers.

This lesson belongs to the **Reactive Access** chapter of the `SPRING_DATA_CASSANDRA` module: using Spring Data Cassandra with entity mapping, repositories, `ReactiveCassandraTemplate`, and CQL queries, while keeping read paths efficient through partition keys, clustering order, consistency, and resource limits. We will use a concrete access pattern to explain reading rows page by page, building a cursor-based API, handling slowness/cancellation, and avoiding accidentally materializing full result sets on the heap.

Examples target **Java Driver 4**, **Project Reactor**, and matching Spring Data Cassandra versions. Exact API names and paging support may vary across versions; verify against your actual Spring Data and driver dependencies.

## 1. Three concepts often lumped together as "pagination"

| Mechanism | Unit controlled | What it solves | What it **does not** automatically solve |
| --- | --- | --- | --- |
| **Cassandra driver paging** | CQL page fetches via page size and paging state | Prevents the driver from fetching the entire result set in one network round trip | Does not ensure the API returns only one page or prevent the app from collecting all pages |
| **Reactor backpressure** | Subscriber `request(n)` demand on `Flux` | Helps cooperative publishers honor demand and avoid overwhelming downstream | Does not make a query missing a partition key efficient or make an unbounded stream finite |
| **API pagination** | One page of data returned to a client plus a continuation cursor | Bounds HTTP response size and defines how to fetch the next page | Does not appear automatically from returning `Flux`; needs a cursor contract and access checks |

One more independent concept: **CQL `LIMIT`** caps the **total rows** the query returns, whereas **page size** is the size of each fetch batch the driver requests. Both numbers may happen to be equal, yet they mean different things.

```mermaid
flowchart TB
    HTTP["HTTP GET /events?cursor=..."] --> API["Service: page contract and tenant auth"]
    API --> Q["CQL: full partition key + predicates"]
    Q --> DB[("Cassandra replicas")]
    DB --> PG["Driver: currentPage + paging state"]
    PG --> RX["Reactor Publisher: Mono / Flux"]
    RX --> M["Map Row -> DTO"]
    M --> RESP["One API page and nextCursor"]
    RX -. "Do not collectList the entire result set" .-> GUARD["Bound row count and memory"]
```

**Principle:** saving memory requires controlling **how many rows are loaded, retained, buffered, and processed concurrently** at every layer. A `Flux` return type alone is not proof of safety.

## 2. Start from a query-driven Cassandra table

Suppose a telemetry system needs to view the 50–100 newest events of a device, belonging to a tenant, on **one UTC day**. Table:

```sql
CREATE TABLE events_by_device_day (
    tenant_id    text,
    device_id    text,
    event_day    date,
    occurred_at  timestamp,
    event_id     uuid,
    event_type   text,
    payload      text,
    PRIMARY KEY ((tenant_id, device_id, event_day),
                 occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

In this schema:

- `(tenant_id, device_id, event_day)` is the **composite partition key**, locating the replicas holding one event bucket.
- `occurred_at` and `event_id` are **clustering columns**, ensuring deterministic ordering within the partition when multiple events share a timestamp.
- `payload` can be large; list views typically need only `occurred_at`, `event_id`, and `event_type`, so **SELECT only needed columns**.
- `event_day` must be computed using the **exact same UTC rule** by both writers and readers. Multi-day queries usually require coordinating **multiple partitions**.

Valid query:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?;
```

Query unsuitable for this schema:

```sql
-- Missing partition key; returning Flux cannot fix this.
SELECT * FROM events_by_device_day
WHERE event_type = 'ALARM';
```

Never add `ALLOW FILTERING` just to make a cluster-wide scan execute. If the product needs an `event_type` feed across devices, design a **query-driven read model** or evaluate a cluster-supported index with clear bounds.

**Fan-out costs do not vanish with reactive:** `Flux` only models Java-side stream processing; it does not make Cassandra read fewer partitions or perform global sorting.

## 3. `Flux` can be lazy, yet the pipeline can still eat memory

In Project Reactor, a publisher from a reactive repository is typically an operation description **activated when a subscriber subscribes**. This lets you compose steps without blocking at declaration time.

Example:

```java
Flux<EventEntity> stream = repository.findByKeyTenantIdAndKeyDeviceIdAndKeyEventDay(
        tenantId, deviceId, day);

// Stream does not need to become a List to pass to further processing.
Mono<Void> finished = stream
        .map(this::toSummary)
        .concatMap(this::sendToAsyncProcessor)
        .then();
```

This assumes `toSummary` returns a DTO and `sendToAsyncProcessor` returns `Mono<Void>`. `concatMap` processes sequentially without holding the **entire list** in Java. At runtime, operator prefetch/buffers, driver page sizes, and downstream speed still matter; **never assume memory is strictly constant**.

A dangerous pipeline:

```java
Mono<List<EventEntity>> allEvents =
        repository.findByKeyTenantIdAndKeyDeviceIdAndKeyEventDay(
                tenantId, deviceId, day)
            .collectList(); // Buffers every emitted row into one List.
```

`collectList()` retains **every item** emitted upstream until completion. If a partition holds millions of events or the query spans many pages, heap usage grows continuously. Likewise avoid `collectMap()`, `sort()`, unbounded `cache()`, and unbudgeted `buffer()` on large streams.

### `block()` does not make code safer

```java
// Never use on WebFlux event-loop request threads:
List<EventEntity> events = repository.findByKeyTenantIdAndKeyDeviceIdAndKeyEventDay(
        tenantId, deviceId, day).collectList().block();
```

This snippet has **two problems**: buffering every row into a list and blocking the executing thread. In WebFlux applications, blocking on the event loop degrades concurrent request capacity. If a blocking library is unavoidable, isolate it on an appropriate scheduler and cap concurrency, though for Cassandra the better fix is genuine async/reactive APIs.

## 4. Backpressure is not a CQL `LIMIT`

Reactive Streams lets a subscriber propagate `request(n)` demand upstream. Reactor operators such as `limitRate` shape item demand patterns at the stream layer. However:

1. **The driver still fetches CQL pages**; requesting a few items in Reactor can still require reading a full fetch page from Cassandra.
2. **`limitRate(32)` is not equivalent to CQL `LIMIT 32`** and does not guarantee the cluster processes only 32 rows.
3. `take(50)` cancels the subscription after 50 items; with prefetching/page fetches, some network work may already have occurred.
4. Unbounded `onBackpressureBuffer()` **pushes pressure onto the heap**, the exact problem this lesson avoids.
5. `flatMap` with excessive concurrency multiplies in-flight requests and buffered objects; `concatMap` preserves order with different throughput characteristics.

Example of async processing with bounded concurrency:

```java
public Mono<Void> processEvents(Flux<EventSummary> input) {
    return input
            .flatMap(summary -> processor.process(summary), 8)
            .then();
}
```

`processor.process(...)` is assumed to return `Mono<Void>`. The `8` is the **concurrency cap** on this operator, not a cap on rows returned by Cassandra. When clustering order must be preserved, choose `concatMap` or an intentional ordered concurrency strategy; `flatMap` can finish **out of order**.

## 5. Reactive repositories: convenient, but inspect the query shape

Spring Data Cassandra provides a reactive repository interface for non-blocking queries:

```java
import java.time.LocalDate;
import reactor.core.publisher.Flux;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventRepository
        extends ReactiveCassandraRepository<EventEntity, EventKey> {

    // Derived query example using composite key fields.
    Flux<EventEntity> findByKeyTenantIdAndKeyDeviceIdAndKeyEventDay(
            String tenantId, String deviceId, LocalDate day);

    // Explicit total row cap in CQL for small previews.
    @Query("SELECT * FROM events_by_device_day " +
           "WHERE tenant_id = ?0 AND device_id = ?1 " +
           "AND event_day = ?2 LIMIT 50")
    Flux<EventEntity> findPreview(
            String tenantId, String deviceId, LocalDate day);
}
```

`EventEntity` and `EventKey` are defined in Section 6. `findPreview` returns `Flux`, yet its CQL includes **`LIMIT 50`**, capping total query output at 50 rows. `findBy...` sets no row limit; if a client subscribes and drains it completely, the system can read an entire large partition across many fetch pages.

**When does `Flux` fit?** When the service processes items incrementally or streams a bounded dataset. **When is an explicit page API needed?** When the client receives one page and explicitly requests the next, or when strict memory and cursor control is required.

Never assume a reactive repository returning `Flux` automatically generates `Page<T>` or an HTTP `nextCursor`. Never use `Pageable` like SQL `OFFSET` in Cassandra: Cassandra uses **paging state** and has no cheap general-purpose large offset mechanism.

`ReactiveCassandraTemplate` is another option when queries must be constructed via mapping APIs rather than fixed repository methods. It still emits results reactively, yet **do not assume the template or repository API automatically exposes paging state suitable for HTTP cursors**. When you need exact control over a single fetch page and continuation token, write a read adapter using `CqlSession.executeAsync(...)` as shown in Section 8, while standard entity reads/writes continue using repositories or templates. Both patterns can coexist cleanly in one service with clear interface boundaries.

## 6. Entity mapping and DTOs for small data pages

The entity must map the full primary key per schema:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private UUID eventId;

    public EventKey() {}
    // Add constructors, getters/setters, equals(), and hashCode().
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class EventEntity {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public EventEntity() {}
    // Add constructors and getters/setters.
}
```

These are two **mapping skeletons**, not complete source files. CQL `timestamp` normally maps to Java `Instant`, `event_day date` to `LocalDate`, and `uuid` to `UUID`. When `Instant` is part of a clustering key, keep timestamp precision normalization consistent between writers and readers so key values never mismatch.

List APIs should not return the raw entity if `payload` holds large or sensitive data. Use a lean DTO:

```java
import java.time.Instant;
import java.util.UUID;

public record EventSummary(
        Instant occurredAt,
        UUID eventId,
        String eventType) {}
```

Explicitly listing columns in CQL reduces network transfer and Java object allocations. **Switching an entity to a DTO while still running `SELECT *` does not guarantee Cassandra payload reduction**; inspect generated queries and measure.

## 7. One Cassandra page is not one HTTP page

Java Driver 4 allows setting `pageSize` on a statement. Example:

```java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement stmt = SimpleStatement.builder(
        "SELECT occurred_at, event_id, event_type " +
        "FROM events_by_device_day " +
        "WHERE tenant_id = ? AND device_id = ? AND event_day = ?")
        .addPositionalValues(tenantId, deviceId, day)
        .setPageSize(100)
        .build();
```

`setPageSize(100)` hints the fetch chunk size to the server and driver. It **does not** restrict the CQL query to 100 rows total. If the application keeps calling `fetchNextPage()` until exhausted, the entire result set will still be transferred, just across multiple fetches.

Conversely:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
LIMIT 100;
```

`LIMIT 100` caps the **total** rows returned. If you need the next page after those 100 rows, re-running the same `LIMIT 100` query will not yield a new page. You need a **valid paging state bound to the query** or a schema-compatible keyset pagination mechanism.

### Why might a fetched page contain fewer than 100 items?

Page size controls fetch batching, not a guarantee that "every response contains exactly 100 rows." Fewer rows can arrive because the dataset ended or due to server/protocol behavior, tombstones, resource caps, and execution limits; the application must never treat a **short page (< 100)** as definitive end-of-data if the driver reports more pages remain.

**Rely solely on the paging state / `hasMorePages()` flag and your API contract** to determine whether more pages exist—never use `items.size() < pageSize` as a universal termination check.

## 8. Java Driver 4 + Reactor: returning exactly one fetch page

When an API needs **one page at a time**, use `CqlSession.executeAsync(...)` and adapt `CompletionStage` into `Mono`. This retrieves `AsyncResultSet.currentPage()` **without automatically fetching every page**.

Example reader for one partition:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.PagingState;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Mono;

public final class EventPageReader {
    private static final String CQL =
            "SELECT occurred_at, event_id, event_type " +
            "FROM events_by_device_day " +
            "WHERE tenant_id = ? AND device_id = ? AND event_day = ?";

    private final CqlSession session;

    public EventPageReader(CqlSession session) {
        this.session = session;
    }

    // nextState is internal only; never expose it directly as an API cursor.
    public record PageSlice(
            List<EventSummary> items, PagingState nextState) {}

    public Mono<PageSlice> readPage(
            String tenantId, String deviceId, LocalDate day,
            PagingState pagingState) {

        if (tenantId == null || tenantId.isBlank()
                || deviceId == null || deviceId.isBlank()
                || day == null) {
            return Mono.error(new IllegalArgumentException(
                    "Missing partition key"));
        }

        return Mono.defer(() -> {
            SimpleStatement stmt = SimpleStatement.builder(CQL)
                    .addPositionalValues(tenantId, deviceId, day)
                    .setPageSize(100)
                    .build();

            if (pagingState != null) {
                stmt = stmt.setPagingState(pagingState);
            }

            return Mono.fromCompletionStage(session.executeAsync(stmt))
                    .map(this::mapCurrentPage);
        });
    }

    private PageSlice mapCurrentPage(AsyncResultSet rs) {
        List<EventSummary> items = new ArrayList<>();
        for (Row row : rs.currentPage()) {
            items.add(new EventSummary(
                    row.getInstant("occurred_at"),
                    row.getUuid("event_id"),
                    row.getString("event_type")));
        }

        PagingState next = rs.hasMorePages()
                ? rs.getExecutionInfo().getSafePagingState()
                : null;
        return new PageSlice(List.copyOf(items), next);
    }
}
```

**Key points of this example:**

1. `Mono.defer(...)` defers **statement construction and dispatch** until the publisher is subscribed; creating `Mono` alone fires no request.
2. `executeAsync` uses the Java Driver's asynchronous path; **never call blocking `session.execute`** on the event loop.
3. `currentPage()` maps only the **page currently in the result set**, without looping `fetchNextPage()` through everything.
4. `hasMorePages()` indicates whether continuation is possible. `PagingState` is extracted from the execution info of the **just-executed page**; subsequent calls must use the **exact same query shape and bind values**.
5. `PageSlice` holds a **small list sized by page size**, never buffering all pages; memory still depends on row size and concurrent requests.
6. Specific driver/Spring versions may differ in safe paging state representation and re-application support; test `getSafePagingState()`/`setPagingState(...)` on your exact project versions.

`PagingState` in this example is an **internal object between reads**. Never return raw `PagingState` or unauthenticated Base64 to clients as a freely editable token. The next section covers a safer contract.

## 9. Designing a cursor API bound to query and tenant

API example:

```text
GET /tenants/{tenantId}/devices/{deviceId}/events
    ?day=2026-11-25&pageSize=100&cursor=...

{
  "items": [
    { "occurredAt": "2026-11-25T10:25:00Z",
      "eventId": "550e8400-e29b-41d4-a716-446655440000",
      "eventType": "TEMP_HIGH" }
  ],
  "nextCursor": "<opaque-signed-token-or-null>"
}
```

This is a **contract illustration**, not a live cluster response. A cursor carrying paging state must bind:

| Context/token attribute | Why it must be preserved |
| --- | --- |
| Authenticated `tenantId` | Prevents using tenant A's cursor to query tenant B |
| `deviceId`, `day` | Ensures the cursor belongs to the **original partition/filter** |
| Query version / projection version | CQL or column changes can render paging state incompatible |
| `pageSize` and related options | Prevents applying a cursor to an untested fetch contract |
| Driver paging state | Resumes the exact position of the executed query |
| Issue / expiration timestamp | Reduces risk of replaying very old tokens |
| Tamper-evident signature | Stops clients from altering server-trusted attributes |

At minimum, tokens must be **cryptographically signed** and bound to the active user/tenant/permissions; encrypt them as well if metadata should not be visible. Upon receiving a cursor:

1. Authenticate principal, tenant, and device access permissions.
2. Verify signature, expiration, and `pageSize` bounds.
3. Verify query identity, bind values, and policy match the original request.
4. Restore paging state using the driver API and verify statement compatibility.
5. If the token is tampered, expired, or mismatched, return an explicit client error—**never fall back to a full-table scan**.

Never support `page=10000` or SQL `OFFSET 100000` directly: Cassandra has no cheap large-offset scan equivalent to relational databases. Paging state is also not a durable row identifier and can become unusable across topology, data, or query changes.

## 10. Streaming multiple pages sequentially on the server

Sometimes a service does not return pages to an HTTP client, but instead processes many events inside a job. You can combine the driver async API with Reactor to emit rows incrementally without `collectList`ing everything.

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<EventSummary> streamPartition(
        CqlSession session, String tenantId,
        String deviceId, LocalDate day) {

    return Flux.defer(() -> {
        SimpleStatement stmt = SimpleStatement.builder(
                "SELECT occurred_at, event_id, event_type " +
                "FROM events_by_device_day " +
                "WHERE tenant_id = ? AND device_id = ? AND event_day = ?")
                .addPositionalValues(tenantId, deviceId, day)
                .setPageSize(128)
                .build();

        return Mono.fromCompletionStage(session.executeAsync(stmt))
                .expand(rs -> rs.hasMorePages()
                        ? Mono.fromCompletionStage(rs.fetchNextPage())
                        : Mono.empty())
                .concatMapIterable(AsyncResultSet::currentPage)
                .map(row -> new EventSummary(
                        row.getInstant("occurred_at"),
                        row.getUuid("event_id"),
                        row.getString("event_type")));
    });
}
```

This illustrates **chaining page fetches** using `expand`. It does not mean Reactor guarantees strictly one page is ever in memory at any instant: `expand` has internal prefetch/queue behavior and cancellation semantics to verify for your Reactor version, and downstream may buffer further. If you need a **hard guarantee on in-flight pages**, build an explicit demand-driven fetch loop or reuse `readPage` from Section 8 inside a page-budgeted worker.

Inside a job:

```java
return streamPartition(session, tenantId, deviceId, day)
        .concatMap(summary -> asyncSink.write(summary))
        .then();
```

`asyncSink.write` is assumed to return `Mono<Void>`. The pipeline processes elements without holding every event in a `List`, yet still needs **runtime budgets, total row/partition caps, and parallel-job limits**. If cancelled mid-stream, pages already pre-fetched by the driver still consume resources; never treat cancellation as rollback or instant I/O halt.

## 11. Keyset pagination vs. driver paging state

Beyond Cassandra's internal paging state, some APIs use a **keyset cursor**: storing the clustering key components of the last item on the page to resume from there.

In `events_by_device_day`, clustering order is `occurred_at DESC, event_id DESC`. Storing only `occurred_at` risks **duplicates or skipped events** when multiple events share a millisecond. You need both `occurred_at` and `event_id`, along with tenant/device/day:

```text
Illustrative keyset cursor:
{
  "tenant": "tenant-a",
  "device": "device-7",
  "day": "2026-11-25",
  "lastOccurredAt": "2026-11-25T10:25:00Z",
  "lastEventId": "550e8400-e29b-41d4-a716-446655440000"
}
```

Do not naively take the example and write `WHERE occurred_at < ? OR event_id < ?` as in relational SQL. **CQL has strict rules for clustering ranges, ordering, and tuple comparisons**. Verify exact syntax against your key structure, clustering order, and Cassandra version.

| Mechanism | Advantages | Limitations |
| --- | --- | --- |
| **Paging state** | Exact CQL execution resumption point; fits sequential pagination of the same query | Bound to query/options; must protect token and handle stale state |
| **Clustering-key keyset** | Expresses position at the data level with explicit tie-breaker | Range syntax and order must be valid; updates/deletes can shift the result set |
| **Page-number OFFSET** | Familiar from SQL | No low-cost general mechanism in Cassandra |

For a "next page" API over a stable partition, paging state is a natural fit. For multi-partition feeds or long-lived cursors, evaluate keyset pagination and read-model design carefully.

## 12. Paging does not create an immutable snapshot when data changes

Suppose a client fetches page 1 at 10:00 and page 2 at 10:03 while writers keep inserting newer events at the head of the partition or deleting older ones. Cassandra **does not provide a fixed transactional snapshot across requests just because the client reuses the same paging state**.

Consequences to test for:

- Newer events may appear at the top of the list after page 1 was returned; the client will not necessarily see them when advancing an older cursor.
- Deleted or TTL-expired events can shrink or shift items in later pages.
- When merging/filtering across partitions, combining streams can produce **duplicates or gaps** without global ordering rules and checkpoints.
- Raising consistency level does not turn multi-page pagination into a snapshot transaction.

For dashboards, this is often acceptable. For **reports requiring exact repeatability**, define a cutoff/watermark, immutable source data, or a dedicated snapshot pipeline rather than trying to tweak page size.

## 13. Multiple days and partitions: controlling fan-out

A service might want the 100 newest events across **7 days**. Because the schema partitions by day, the service must query up to 7 daily partitions (or more buckets depending on sharding).

**No single paging state** automatically merges separate queries into one globally sorted feed. You must decide:

1. Is reading day by day in priority order acceptable before moving to the prior day?
2. What page size and max row budget apply per partition?
3. How many requests/pages may run in flight concurrently?
4. When merging multiple days, what is the tie-breaker? Sort by `occurred_at + event_id` or another business order?
5. Must the API cursor track positions for **each partition**, or should another read model eliminate fan-out?

A dangerous pattern:

```java
// DO NOT do this when 7 partitions may hold millions of events.
Mono<List<EventSummary>> everything = Flux.fromIterable(days)
        .flatMap(day -> repository
                .findByKeyTenantIdAndKeyDeviceIdAndKeyEventDay(
                        tenantId, deviceId, day)
                .map(this::toSummary))
        .collectList();
```

This both fires **many concurrent queries** (via `flatMap`) and buffers every row from multiple days in memory. If you need a weekly top 100, design a **bounded merge** or a weekly tenant/device feed read model with sensibly sized buckets; measure read cost rather than relying on a giant `List`.

**No one-line code tweak replaces partition modeling:** increasing page size, calling `parallel()`, or swapping `List` for `Flux` never turns a fan-out query into a single-partition lookup.

## 14. Avoiding unbounded buffers and managing concurrency

Reactor operators can heavily impact memory:

| Operator / habit | Risk | Better alternative |
| --- | --- | --- |
| `collectList()` | Retains every item until completion | Process item by item, or collect **one bounded fetch page** |
| `buffer()` with no args | Can accumulate arbitrarily many items | `buffer(n)` with small `n` and bounded upstream |
| `sort()` | Must hold entire dataset to sort | Rely on Cassandra clustering order and bound the dataset |
| `cache()` on large `Flux` | Pins many items in memory | Cache DTOs/summaries with TTL and capacity bounds |
| Unbounded `onBackpressureBuffer()` | Dumps backlog onto heap | Bounded buffer, lower concurrency, or source throttling |
| Unbounded `flatMap` | Too many concurrent inner subscriptions/in-flight calls | `flatMap(mapper, concurrency)` with explicit budget |
| `block()` on WebFlux event loop | Stalls threads, inflates tail latency | True reactive/async APIs; isolate unavoidable blocking |
| Manual `subscribe()` in services | Detaches lifecycle, error, and cancellation tracking | Return `Mono`/`Flux` to the caller |

In HTTP APIs, enforce a **server-side max `pageSize`**—never trust a client sending `pageSize=1000000`. Cap concurrency per user/tenant, control timeouts, monitor average row bytes, and limit connection hold times. Even 100 rows with multi-megabyte payloads consume huge memory: page size is only part of the budget.

### What backpressure cannot guarantee

Backpressure relies on upstream publisher cooperation. A driver-to-Reactor bridge may prefetch to sustain throughput, and operators maintain internal queues. To evaluate real behavior, **measure heap usage and actual fetch counts** with a deliberately slow downstream instead of looking only at `Flux` or `request(1)`.

## 15. Timeouts, mid-pagination errors, and recovery

Suppose page 1 succeeded, and page 2 times out or a replica becomes unavailable:

- **Never re-fetch from page 1 and skip 100 rows** to simulate offsets.
- Never assume an old cursor remains valid if schema, query shape, or filters changed.
- Never return an empty page with `nextCursor=null` when the real cause is an **incomplete read error**; clients will mistakenly think data ended.
- On retry, ensure the **exact same query, bind values, tenant permissions, and cursor**; with live mutable data, results may still shift.
- Distinguish `timeout`/unavailable from "no rows," and emit metrics tagged by page index, request ID, and query version.

In Reactor, use `onErrorResume` only when a **valid fallback policy** exists. Dangerous example:

```java
// SEMANTICALLY WRONG: turns a Cassandra error into the final page.
return pageReader.readPage(tenantId, deviceId, day, state)
        .onErrorReturn(new EventPageReader.PageSlice(
                List.of(), null));
```

Return an intelligible API error, let clients retry with the prior cursor when permitted, or return an explicit partial-result contract. **A read failure does not prove the partition is out of rows.**

## 16. Testing the hard parts of reactive paging

A test merely asserting `Flux.take(10)` returns 10 entities proves neither absence of prefetching nor bounded buffers. Combine logic tests, integration tests, and fetch-path measurements:

| Scenario | What to verify |
| --- | --- |
| Single partition with 250 events, page size 100 | Iterating pages yields 250 events with no duplicates/gaps on a **static** dataset |
| Partition with only 37 events | One page of 37 items and **no next cursor** |
| Page has fewer than `pageSize` items yet `hasMorePages=true` | Service does not prematurely terminate pagination |
| Tenant A cursor passed to Tenant B | Rejected, never silently re-bound |
| Tampered, wrong-version, or expired cursor | Explicitly rejected; never falls back to full scan |
| Slow downstream consumer | Heap and in-flight pages stay within budget |
| Subscriber cancels mid-page | Does not emit corrupt data; already-sent I/O may still finish |
| Query missing partition key | Rejected in design/tests; never adds `ALLOW FILTERING` |
| Concurrent inserts/deletes between pages | Contract does not promise a global snapshot |
| Page 2 read failure | Never returns `next=null` as if exhausted |
| Multiple days/partitions | Concurrent requests and merge/fan-out remain bounded |

### StepVerifier for a single page

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void firstPageHasBoundedItems() {
    StepVerifier.create(
            reader.readPage("tenant-a", "device-7",
                    java.time.LocalDate.of(2026, 11, 25), null))
        .assertNext(page -> {
            assertTrue(page.items().size() <= 100);
            // Test nextState using a fixture with more than 1 page.
        })
        .verifyComplete();
}
```

This is a **test method fragment** inside an integration test class with `reader` wired to a real `CqlSession` and Cassandra fixture. Asserting one page's upper bound is not enough on its own. Add tests iterating all pages over static data to check primary-key completeness, plus fault-injection tests for mid-pagination errors.

### Measuring memory and page fetches

In a small but representative load test:

1. Populate a partition with enough data to span **multiple fetch pages**, not just one.
2. Throttle downstream consumption deliberately; observe heap, GC, subscription count, fetch calls, and p95/p99 latency.
3. Compare page-by-page processing against full `collectList()`; both must read the **same dataset**.
4. Step page size across multiple values and measure throughput, bytes, and memory—never pick by guesswork.
5. Use realistic concurrent request counts, since each request holds its own page and DTOs.
6. Test cancellation, timeouts, and tampered cursors/schemas to confirm zero resource leaks and zero bogus pages.

Never run intentional heap- or network-exhaustion experiments on a production cluster. Mocked `Flux` tests validate operators, yet **never accurately simulate driver paging, Cassandra topology, or I/O costs**.

## 17. Common mistakes and fixes

| Mistake | Consequence | Appropriate fix |
| --- | --- | --- |
| Assuming `Flux` means heap can never fill | Operators can still buffer/collect unboundedly | Guard `collectList`, `sort`, `cache`, concurrency, and page size |
| Assuming `setPageSize(100)` caps total rows at 100 | App can still fetch until exhausted | `LIMIT` for total cap; paging state for next page |
| Running `LIMIT 100` again for "page 2" | Repeats the first page | Paging state or keyset cursor matched to the query |
| Using `items.size()<pageSize` to detect end | Short pages can occur while more data exists | Check `hasMorePages` |
| Exposing raw paging state in unprotected URLs | Cursors get tampered or reused across tenants | Signed tokens checking identity, query, and expiry |
| Faking `OFFSET` by reading and skipping N rows | Cost scales linearly with N | Cassandra paging/keyset and query design |
| `flatMap` all days then `collectList` | Fan-out and heap explode | Bound partitions/requests and use bounded merges |
| `block()` on WebFlux event loop | Cuts concurrent request capacity | Use true async/reactive APIs |
| Swallowing page-2 error and returning empty page | Clients lose data thinking feed ended | Distinguish errors from end-of-data |
| Increasing page size to fix slow queries | Can worsen bytes/heap/tombstone cost | Inspect query, partitions, TTLs, and replica latency |
| Assuming cancelling `Flux` stops Cassandra I/O instantly | Dispatched fetches may still complete | Measure cancellation and cap in-flight requests |
| Returning raw entities containing `payload` | Exposes internal fields and transfers huge blobs | Projections/DTOs and explicit column selection |

## 18. Checklist for implementing reactive paged APIs

1. **Lock down the query shape:** full partition key, clustering order, and number of buckets touched.
2. **Shape output payloads:** DTOs containing only needed API fields and cursor data.
3. **Separate the three limits:** CQL `LIMIT`, fetch `pageSize`, API `pageSize`.
4. **Never collect entire results:** avoid unbounded `collectList`/buffers; collect at most **one bounded page**.
5. **Stay genuinely async/reactive:** no blocking calls on the WebFlux event loop.
6. **Control execution:** one page -> `currentPage` -> next paging state, never fetching everything for one HTTP response.
7. **Secure cursors:** sign and bind tenant, filters, query version, expiration, and page size.
8. **Cap resources:** max page size, timeouts, in-flight pages, per-tenant concurrency, and bytes per row.
9. **Separate errors from end-of-data:** never turn timeouts or unavailable errors into fake empty pages.
10. **Never promise snapshots:** data can change between pages; multi-partition feeds need explicit contracts.
11. **Measure in practice:** heap, GC, fetch counts, p95/p99, bytes, tombstones, replica latency, and cancellations.
12. **Test both integration and faults:** short pages, last page, invalid tokens, cancellation, timeouts, multi-bucket, and slow consumers.

## 19. Scenario exercises

**Scenario A — `collectList` on `Flux`.** A developer replaces `List<EventEntity>` with `Flux<EventEntity>`, yet the controller calls `collectList()` to return an entire 2-million-row partition. Is this memory-safe streaming?

**Suggested answer:** No. `collectList()` still retains all rows in a `List`; `Flux` only changed the upstream type. Bound the query, return pages, or process elements through a non-collecting pipeline.

**Scenario B — Page size vs. total rows.** CQL has no `LIMIT`, the driver uses `setPageSize(100)`, and the service calls `fetchNextPage()` until done. Total rows = 250,000. Can the service end up loading all 250,000 rows?

**Suggested answer:** Yes, if it keeps fetching all pages. Page size only chunks fetches without capping totals; bound page count, `LIMIT`, or streaming contracts.

**Scenario C — Short page.** Page size is 100, yet the first page returns only 71 rows while `AsyncResultSet.hasMorePages()` is `true`. Should pagination stop?

**Suggested answer:** No. Never infer completion from page item count; rely on the driver's paging state flag and API contract.

**Scenario D — Cross-tenant cursor.** A client gets `nextCursor` for tenant A and edits the URL to tenant B. Should the server run the query for B with A's cursor?

**Suggested answer:** No. Cursors must be signed and bound to tenant/filter/query, with authorization re-verified on every call.

**Scenario E — Page 2 timeout.** The service catches a timeout and returns `items=[]; nextCursor=null` so the client sees no error. What is the problem?

**Suggested answer:** It corrupts semantics: the client assumes all data was read. Return an explicit error or documented partial-result contract preserving the valid cursor for retry.

**Scenario F — Multiple days.** An API wants "100 newest events this week," queries seven daily partitions with `flatMap`, `collectList`s everything, then sorts and takes 100. Is this optimal?

**Suggested answer:** No. It fans out and buffers far too many rows before picking top K. Bound per-partition reads, use a bounded merge, or design a multi-day feed read model.

**Scenario G — Backpressure.** A service calls `limitRate(16)` and claims Cassandra will never fetch more than 16 rows at once. Is that true?

**Suggested answer:** No. `limitRate` shapes Reactor item demand, whereas CQL page size, driver fetches, and prefetch have their own mechanics. Measure actual fetches and memory.

**Scenario H — Mutating data between pages.** Page 1 is read at 10:00 and page 2 at 10:03 while writers insert and delete events. Can the API guarantee a consistent 10:00 feed snapshot?

**Suggested answer:** Not from paging state alone. Point-in-time consistent snapshots require dedicated cutoff/watermark rules, immutable data, or a snapshot workflow.

## Conclusion

**Reading by page and avoiding buffering full results in memory** in Spring Data Cassandra requires coordinating **partition modeling**, **Java Driver fetch page size**, **Reactor demand/backpressure**, and **API pagination contracts**. `Flux` alone does not guarantee low memory usage; `collectList`, buffers, or fan-out can erase reactive benefits. Likewise, `setPageSize(n)` does not mean total results are capped at `n`.

Follow the sequence: **design CQL around full partition keys -> SELECT only needed columns -> cap page size and concurrency -> read `currentPage`/persist paging state -> secure cursors by tenant and query -> handle cancellation, timeouts, and live data shifts -> measure heap, fetches, and p95/p99**. For batch jobs, stream within strict budgets; for HTTP endpoints, return **true pages** rather than a `Flux` that quietly gets collected into memory.
