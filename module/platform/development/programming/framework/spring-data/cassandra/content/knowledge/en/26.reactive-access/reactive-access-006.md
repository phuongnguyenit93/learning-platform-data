# Concurrency Limits, Prefetch, and Downstream Demand

## 1. Why can reactive access still overload Cassandra?

In **Spring Data Cassandra**, an application can read Apache Cassandra using `ReactiveCassandraRepository`, `ReactiveCassandraTemplate`, and Java Driver-backed reactive APIs. Results are typically expressed as **Reactor `Mono<T>` or `Flux<T>`** instead of blocking a thread while awaiting each query.

However, **not blocking a thread** and **not generating excessive work for Cassandra** are two different problems. Consider an HTTP endpoint accepting a list of 2,000 article IDs:

```java
return Flux.fromIterable(articleIds)
    .flatMap(repository::findById);
```

This tiny snippet can fire queries across many partitions with higher parallelism than intended; actual load also depends on Reactor version, downstream demand, how requests are subscribed, timeouts, and the driver. If every HTTP request does this, total in-flight queries across the system can climb rapidly.

Conversely, setting limits too tight forces completely independent queries to wait on each other, driving up **tail latency** even while the cluster has spare capacity.

To design an effective reactive API, distinguish:

1. **Downstream demand (*backpressure*):** how many items has downstream requested via `request(n)`?
2. **Concurrency limit (*concurrency*):** at most how many inner publishers or queries are active simultaneously?
3. **Prefetch:** how many elements does an operator proactively request ahead from upstream/inner publishers to keep the pipeline fed?
4. **Cassandra page size:** how many rows per page does the driver fetch from the server?
5. **Business bounds:** is an endpoint allowed to request thousands of partitions or millions of rows regardless of reactive piping?

```mermaid
flowchart LR
    A["HTTP client"] --> B["WebFlux / Flux"]
    B --> C["Downstream demand request(n)"]
    C --> D["Reactor operators<br/>flatMap concurrency / prefetch"]
    D --> E["Spring Data Cassandra reactive"]
    E --> F["Java Driver request / paging"]
    F --> G["Cassandra partitions / replicas"]
    G --> F
    F --> E
    E --> D
    D --> B
```

**Key message:** `request(10)` does not mean Cassandra reads strictly 10 cells on disk; `prefetch(10)` does not mean the driver page size is 10; `flatMap(..., 8)` does not impose a limit of eight queries across the **entire application**.

## 2. Reactive Streams: demand and the `request(n)` signal

Reactive Streams defines four classic roles:

| Component | Role |
| --- | --- |
| `Publisher<T>` | Source capable of emitting items, errors, or completion |
| `Subscriber<T>` | Receiver of items and lifecycle signals |
| `Subscription` | Channel controlling `request(n)` and `cancel()` |
| `Processor<T, R>` | Both consumes and emits items; in Reactor usually handled via operators |

Conceptual flow:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>P: request(1)
    P-->>S: onNext(item 3)
    P-->>S: onComplete()
```

`request(n)` expresses **the number of requested items**, not:

- The number of bytes in a `payload` column or large collection.
- The number of Cassandra partitions touched.
- The exact number of CQL network requests sent.
- The number of physical rows or tombstones Cassandra must scan to return data.
- A transaction, consistent snapshot, or write-rate commitment.

A `Row` carrying 10 KB or 5 MB still counts as **one** item on a Reactor stream. Therefore, pair backpressure with **projections**, row/partition size bounds, TTL/retention, and query-driven table design.

### 2.1. How do `Mono` and `Flux` differ?

`Mono<T>` emits **at most one** element; `Flux<T>` emits **0 to many** elements. With Cassandra:

- `findById(UUID)` on a reactive repository typically returns `Mono<Entity>`.
- A partition-scoped list query returns `Flux<Entity>`.
- `Mono.empty()` / an empty `Flux` represents no results, **distinct** from `Timeout`, `Unavailable`, or mapping errors.
- Two `Flux` streams can complete asynchronously while still bounded by downstream emission speed, prefetch, and internal buffers.

In Reactor, a pipeline usually **starts executing only when subscribed**; Spring Data Cassandra publishers are generally designed to initiate I/O upon subscription. Never call `subscribe()` manually inside a service just to "kick off a query": that detaches the query from the caller's HTTP lifecycle, error handling, and backpressure.

### 2.2. Backpressure does not guarantee row-by-row reading at every layer

A driver or data source may already have **fetched a page** or buffered rows before downstream requests more. Reactor operators can also prefetch items. Thus, `request(n)` enforces the Reactive Streams signaling contract according to implementation capabilities, **not a one-to-one mapping between `request(1)` and a single network packet**.

## 3. Example schema: reading the right partition before tuning concurrency

Suppose a system looks up articles by ID and lists a customer's events for a day:

```sql
-- Use SimpleStrategy/RF=1 only in a single-node local learning environment.
CREATE KEYSPACE IF NOT EXISTS reactive_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS reactive_lab.articles_by_id (
    article_id uuid PRIMARY KEY,
    author_id uuid,
    title text,
    status text,
    updated_at timestamp
);

CREATE TABLE IF NOT EXISTS reactive_lab.events_by_customer_day (
    customer_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((customer_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Two baseline read paths:

```sql
SELECT article_id, title, status
FROM reactive_lab.articles_by_id
WHERE article_id = ?;

SELECT occurred_at, event_id, event_type
FROM reactive_lab.events_by_customer_day
WHERE customer_id = ? AND day_bucket = ?
LIMIT 100;
```

The first query supplies the full primary key `article_id`. The second supplies the full composite partition key `(customer_id, day_bucket)` and selects only the columns needed for listing; clustering columns provide ordering within the partition.

Conversely:

```sql
-- Does not magically become valid or efficient just because the app uses Flux.
SELECT * FROM reactive_lab.articles_by_id
WHERE status = 'PUBLISHED';
```

If the table lacks a proper access path by `status`, you need a workload-evaluated index or a **query-driven read model**. Reactive streams and backpressure do not alter CQL rules, partition keys, or multi-partition scan costs.

### 3.1. What happens when a request reads many partitions?

If you need articles for 100 distinct IDs, the service can execute 100 independent lookups—a fan-out controllable with `flatMap(concurrency)`. However, if the API needs *"an author's 100 newest articles,"* fetching a list of all IDs and fanning out is likely the wrong design: build an `articles_by_author_day` table with matching partition/clustering keys, then issue one narrow query with paging.

**Never use concurrency to fix a flawed data model.** Dropping from 100 concurrent queries to eight only slows down how fast load is generated; it does not reduce the number of partitions read.

## 4. Reactive configuration and entities in Spring

A Spring Boot application using reactive Spring Data Cassandra includes these starters:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra-reactive</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

To run locally with Cassandra:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1:9042
    local-datacenter: datacenter1
    keyspace-name: reactive_lab
    schema-action: none
```

`datacenter1` is an **example**; replace it with your real local datacenter name. In production, configure replication, profiles, consistency, TLS, and credentials per environment; never copy `SimpleStrategy`/RF=1 onto a multi-DC cluster.

### 4.1. Entity by primary key

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("articles_by_id")
public class ArticleById {

    @PrimaryKey("article_id")
    private UUID articleId;

    @Column("author_id")
    private UUID authorId;

    @Column("title")
    private String title;

    @Column("status")
    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    protected ArticleById() {}

    public UUID getArticleId() { return articleId; }
    public String getTitle() { return title; }
    public String getStatus() { return status; }

    // Constructors, setters, and other accessors as needed by the project.
}
```

Repository:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveArticleRepository
        extends ReactiveCassandraRepository<ArticleById, UUID> {
}
```

A lookup:

```java
Mono<ArticleById> article = repository.findById(articleId);
```

`findById` returns `Mono.empty()` when no row exists, while connection failures or timeouts produce an **error signal**. In a reactive Spring Data Cassandra setup, avoid calling synchronous `CassandraRepository` inside `Mono.just(repository.findById(...))`: that **runs the blocking repository before the publisher is even created**. Even `Mono.fromCallable(...).subscribeOn(boundedElastic())` merely moves blocking work to another thread pool rather than achieving native reactive I/O.

### 4.2. ReactiveCassandraTemplate

The template API can read by key with a query:

```java
import java.util.UUID;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.data.cassandra.core.ReactiveCassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class ArticleTemplateReader {
    private final ReactiveCassandraTemplate template;

    public ArticleTemplateReader(ReactiveCassandraTemplate template) {
        this.template = template;
    }

    public Mono<ArticleById> find(UUID articleId) {
        Query query = Query.query(
            Criteria.where("article_id").is(articleId)
        );
        return template.selectOne(query, ArticleById.class);
    }
}
```

Specific overloads and option setters depend on the Spring Data Cassandra version in your Spring Boot BOM. Do not copy `Pageable` or `MongoTemplate` idioms straight from other datastores into Cassandra; for tables with clustering rows, design queries and paging around CQL.

## 5. Three easily confused concepts: demand, concurrency, prefetch

| Term | Primarily controls | Scope | Does not guarantee |
| --- | --- | --- | --- |
| Downstream demand `request(n)` | Number of items the subscriber wants | Per subscription and operator chain | Exact byte count or CQL network request count |
| `flatMap(mapper, concurrency, prefetch)` | Number of active inner publishers and upfront demand on inner publishers | Usually **per subscription** | Global QPS limit across all HTTP requests |
| `limitRate(highTide, lowTide)` | Reshapes/splits demand sent upstream | One segment of the pipeline | Stopping I/O already initiated upstream |
| Driver page size | Target rows per page returned/fetched by Cassandra | Driver statement/session/request | Capping total rows or eliminating index scan cost |
| CQL `LIMIT n` | Maximum rows returned by the query | One CQL query | Reading strictly `n` cells on disk or `n` packets |
| Rate limit / admission control | Requests accepted/processed per interval or in-flight count | API, tenant, service, or resource key | Creating snapshots or transactions in Cassandra |

**Rule of thumb:** tune demand/prefetch to regulate the **flow of items**; tune concurrency/admission control to bound **in-flight work**; design CQL `WHERE`/`LIMIT`, partitions, projections, and paging to bound **Cassandra's workload**.

## 6. How does `flatMap(..., concurrency, prefetch)` work?

Reactor provides the overload:

```java
Flux<R> output = source.flatMap(
    value -> publisherFor(value),
    8,   // concurrency
    1    // prefetch
);
```

Explanation:

- **`concurrency=8`**: up to roughly eight **inner publishers** are subscribed concurrently for one subscription to this `flatMap` stage. When each inner is a `Mono` reading a partition, this usefully caps concurrent lookups in that stage.
- **`prefetch=1`**: small initial demand requested ahead from each inner publisher by the operator. When the inner is a **`Mono` emitting at most one item**, varying prefetch generally **matters much less for memory/data volume** than when the inner is a multi-item `Flux`.
- These parameters **do not** globally cap Cassandra requests across the whole system: 100 concurrent HTTP requests, each with `concurrency=8`, can still yield hundreds of in-flight lookups.
- `flatMap` outputs may **emit out of input order** because Cassandra requests finish at different times.

### 6.1. Example: bounded multi-ID lookup

```java
import java.util.List;
import java.util.UUID;
import reactor.core.publisher.Flux;

public Flux<ArticleById> findMany(
        List<UUID> ids,
        ReactiveArticleRepository repository) {

    if (ids.size() > 100) {
        return Flux.error(
            new IllegalArgumentException("No more than 100 IDs")
        );
    }

    return Flux.fromIterable(ids)
        .flatMap(repository::findById, 8, 1);
}
```

In this example:

1. Input has at most 100 IDs, setting an upper bound on **partitions** queried.
2. `flatMap(..., 8, 1)` avoids subscribing to all 100 `Mono`s simultaneously from one downstream subscription.
3. If an ID does not exist, `findById` returns `Mono.empty()` and emits no entity; output count may be smaller than input IDs.
4. Output **is not guaranteed to match ID order**.
5. `findById` uses the primary key and never forces a full-table scan.

The numbers 8 and 100 are **illustrative values**, not universal defaults. Pick real values by measuring p95/p99 latency, RF, node count, background load, connection capacity, and concurrent subscriptions.

### 6.2. Do not set concurrency to "expected record count"

An anti-pattern:

```java
return Flux.fromIterable(ids)
    .flatMap(repository::findById, ids.size());
```

For large lists, this fires queries to many partitions simultaneously. Raising concurrency can lower single-request latency for small batches, but excessive concurrency overwhelms coordinators, replicas, and the driver—especially with concurrent clients.

### 6.3. Why isn't this a global bulkhead?

Suppose each HTTP request permits eight lookups, and the app handles 500 concurrent requests. Theoretical in-flight work on this path alone reaches **500 x 8 = 4,000** tasks, excluding retries, other APIs, and page fetches.

To enforce **service-wide bounds**, add admission control, bulkheads, or rate limiters coordinating across subscriptions and instances as needed. Never call a blocking `Semaphore.acquire()` inside a driver callback to "throttle" work: it stalls threads; use non-blocking coordinators, bounded queues, or API gateway limits.

## 7. `flatMap`, `concatMap`, and `flatMapSequential`: order vs. latency

An API sometimes must preserve input ID order—for instance, a UI sends `A, B, C` and expects the response in the same order.

```java
Flux<ArticleById> unordered = Flux.fromIterable(ids)
    .flatMap(repository::findById, 8, 1);

Flux<ArticleById> sequential = Flux.fromIterable(ids)
    .concatMap(repository::findById);

Flux<ArticleById> orderedParallel = Flux.fromIterable(ids)
    .flatMapSequential(repository::findById, 8, 1);
```

| Operator | Inner subscription | Output order | Trade-off |
| --- | --- | --- | --- |
| `flatMap` | Multiple inners concurrently | **Not guaranteed** to match source | Less waiting across items |
| `concatMap` | Sequential per source | **Preserved** | Higher latency as each lookup waits on the previous |
| `flatMapSequential` | Concurrent up to `concurrency` | **Preserved** matching inner source order | Must **buffer** results from earlier-finishing inners |

**No single operator fits every use case.** When ID order matters to the business contract, consider `flatMapSequential`; when order does not matter, `flatMap` is simpler and can cut critical-path latency.

If an ID is missing, the output of all three snippets will **omit that element**, preserving order only among **emitted elements**. If the API must return one slot per ID including `NOT_FOUND`, map each lookup into a `Found/NotFound` wrapper DTO so `Mono.empty()` does not drop the position.

## 8. What is prefetch and when does it matter?

Prefetch is the mechanism where an operator **requests ahead** a number of items to keep the pipeline fed without stalling between items. With an inner `Flux`, `flatMap(..., concurrency, prefetch)` can pull from multiple inner streams simultaneously and buffer early items.

Visualization:

```text
Source: 10 buckets / partitions
flatMap concurrency = 4
prefetch per inner = 16

           inner bucket A -> up to several items requested/buffered
           inner bucket B -> up to several items requested/buffered
           inner bucket C -> up to several items requested/buffered
           inner bucket D -> up to several items requested/buffered

Downstream receives per demand, not necessarily at each source's speed.
```

These numbers illustrate the **operator request/prefetch mechanics**, not a hard memory cap of `4 x 16` rows for the whole pipeline. Additional buffers, row sizes, Cassandra pages, and in-flight requests all contribute to memory usage.

### 8.1. High prefetch: potentially higher throughput, higher memory risk

```java
Flux<EventSummary> stream = Flux.fromIterable(buckets)
    .flatMap(bucket -> readEvents(bucket), 4, 32);
```

`readEvents(bucket)` is an illustrative function returning `Flux<EventSummary>` for a single partition. When downstream is slow, each inner can have many items requested or queued in buffers. If `EventSummary` is large, high prefetch creates significant memory pressure.

### 8.2. Low prefetch: tighter control, potential starvation

```java
Flux<EventSummary> stream = Flux.fromIterable(buckets)
    .flatMap(bucket -> readEvents(bucket), 4, 2);
```

Small prefetch reduces item accumulation in many cases, but can trigger more frequent upstream demand cycles and hurt throughput if sources or callbacks have non-trivial latency.

**Measure instead of guessing:** optimal prefetch depends on whether the inner is `Mono` or `Flux`, item size, subscriber speed, Cassandra paging, and fan-out width. Never crank up `prefetch` thinking "Cassandra will query faster": it does not change partition keys, matching row counts, or indexes.

### 8.3. Prefetch is not `pageSize`

```text
Reactor flatMap prefetch = 16  -> regulates demand between operators.
Cassandra driver page size=128 -> target row count per fetched page.
CQL LIMIT 100                  -> caps total rows returned by the query.
```

A `Flux` can be populated by the driver page by page, and a page can hold more rows than the subscriber just requested. Therefore, never assume `prefetch=1` forces the driver to issue one network request per row or eliminates buffering altogether.

To shrink payloads, select **only needed columns** instead of `SELECT *`, scope queries by partition/bucket, and use paging/cursors suited to your Spring Data Cassandra and driver versions.

## 9. `limitRate`: reshaping demand, not capping all I/O

Reactor provides:

```java
Flux<ArticleById> result = source
    .limitRate(32);
```

`limitRate(highTide)` shapes how downstream requests translate into upstream request batches; the `limitRate(highTide, lowTide)` overload controls the replenishment threshold. Never interpret `limitRate(32)` as a **global cap of 32 Cassandra queries across the app**.

Example:

```java
Flux<ArticleById> result = Flux.fromIterable(ids)
    .limitRate(16)
    .flatMap(repository::findById, 8, 1);
```

Two mechanisms operate here:

- `limitRate(16)` shapes demand sent up to the **source of IDs**.
- `flatMap(..., 8, 1)` bounds how many inner publishers are subscribed concurrently in that stage.

Placement of `limitRate` matters: placing it after an operator that already issued many requests or spawned branches cannot "recall" upstream work already started. To bound real CQL load, tune `flatMap` and add service-level bulkheads/rate limits across concurrent subscriptions.

### 9.1. `take(n)` does not make an unbounded query free either

```java
return repository.findAll()
    .take(20);
```

This snippet emits at most 20 entities downstream and cancels, yet **`findAll()` can correspond to an undesirable full-table scan**. Cassandra and the driver may already have done work or fetched pages before cancellation. Never use `take(20)` to justify full-table scans in production.

Instead, use **CQL `WHERE` targeting a partition, valid `LIMIT`, and controlled page size**, then layer `.take(...)` as an extra Reactor-side safeguard if desired.

## 10. Driver paging: coordinating with Flux demand

A CQL query with `LIMIT 100` is not guaranteed to arrive in a single network packet. The Java Driver can use paging to fetch chunks incrementally, and Reactive Spring Data Cassandra integrates with `Publisher<Row>`/Reactor per the driver/framework implementation.

### 10.1. Distinguishing three limits

| Construct | Actual scope |
| --- | --- |
| `WHERE customer_id=? AND day_bucket=?` | Restricts which **partition** is read |
| `LIMIT 100` | Caps **total rows CQL can return** |
| Driver page size 25 | Target **rows per page/fetch** |
| `Flux.take(10)` | Caps **items forwarded downstream** |
| `flatMap(concurrency=4,prefetch=8)` | Caps/requests demand across **inner publishers** |

A query can specify `LIMIT 100`, driver page size 25, and downstream `.take(10)`. You cannot deduce from those numbers that Cassandra read strictly 10 physical rows. Still, when the client needs at most 10 and the query supports it, **setting `LIMIT 10` in CQL** is the clearer optimization.

### 10.2. Partition and page CQL example

```sql
SELECT occurred_at, event_id, event_type
FROM reactive_lab.events_by_customer_day
WHERE customer_id = ?
  AND day_bucket = ?
LIMIT 100;
```

This query targets one partition in clustering order. `payload` is omitted to save bytes; if `payload` is huge, `request(1)` still means one item, not one MB. When listing multiple days, select `day_bucket` values explicitly and combine in the application service rather than using broad filtering.

In WebFlux, if an API returns one page per HTTP request, design an **opaque cursor/paging state** tied to the statement and parameters instead of fetching 100 rows and calling `skip(offset)` to mimic offset pagination. Paging state is not a reusable offset across altered filters or queries.

### 10.3. Driver page-size configuration example

The Java Driver supports execution profiles and request options for page size; reference HOCON snippet:

```hocon
datastax-java-driver {
  basic.request {
    page-size = 128
  }
}
```

Verify that the `CqlSession` used by Spring Data Cassandra **actually loads the driver config** and is not overridden by query-specific options. This is a **driver** setting, not Reactor `prefetch`. `128` is illustrative; tune for row width, server fetch latency, client memory, query latency, and SLOs.

## 11. Backpressure with fast producers and slow subscribers

When downstream processes slower than data arrives, Reactor offers several strategies:

- **Reduce demand or prefetch:** slows buffering when upstream honors backpressure.
- **Cap concurrency:** reduces how many sources generate items simultaneously.
- **Bounded buffer:** holds a limited burst when upstream cannot decelerate instantly.
- **Drop/latest/error:** only when business rules tolerate losing items or signaling overload.
- **Propagate backpressure to source:** if every hop honors demand, a slow downstream naturally throttles upstream emission.

### 11.1. `onBackpressureBuffer` is not an infinite safety net

```java
return fastPublisher
    .onBackpressureBuffer(256)
    .flatMap(this::processEvent, 8);
```

`fastPublisher` and `processEvent` are illustrative. A bounded buffer protects better than an unbounded one, yet **256 is an item count, not 256 bytes**. If each item carries a large payload, memory consumption can still be substantial. When the buffer fills, understand the overflow/error behavior of the Reactor overload you chose and emit appropriate responses and metrics.

**Never add drop policies to payments, inventory deductions, or mandatory audit writes** just to shed load. `onBackpressureDrop` or `onBackpressureLatest` only fit signals **explicitly allowed to be dropped or coalesced** (e.g., UI telemetry/previews) under a clear contract.

### 11.2. Hot sources differ from cold Cassandra reads

A `Flux` reading Cassandra starts querying upon subscription driven by demand/driver paging. By contrast, a hot source from a message bus, WebSocket, or external producer may **keep emitting** regardless of subscriber demand. If the source lacks backpressure support, tacking `.limitRate(10)` onto the end will not automatically slow the external producer. Put **rate limiting, bounded buffers, or overflow policies** right at the ingestion boundary.

## 12. `publishOn`, `subscribeOn`, and blocking in pipelines

Do not equate reactive with throwing work onto random threads.

```java
return repository.findById(id)
    .map(this::toDto);
```

If `toDto` is lightweight, no scheduler switch is needed. If heavy CPU work is required:

```java
return repository.findById(id)
    .publishOn(reactor.core.scheduler.Schedulers.parallel())
    .map(this::expensiveCalculation);
```

This illustrates **offloading CPU-bound work**. In real apps, `Schedulers.parallel()` is a shared pool; bound workloads and queues when transformations or payloads are heavy rather than blindly offloading trivial mappings.

For an unavoidable synchronous library call:

```java
return Mono.fromCallable(() -> blockingLegacyCall(id))
    .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic());
```

This **isolates blocking work** onto an appropriate scheduler—it **does not** turn a synchronous Cassandra API into native reactive I/O. `boundedElastic` still has bounded threads and queues, and excessive blocking calls can exhaust it. For Cassandra, prefer `ReactiveCassandraRepository`/`ReactiveCassandraTemplate` over wrapping synchronous `CassandraRepository.findById` in a scheduler.

### 12.1. `publishOn` prefetch is a separate knob

```java
return source
    .publishOn(reactor.core.scheduler.Schedulers.parallel(), 32)
    .map(this::cpuTransform);
```

Here `32` is **`publishOn`'s prefetch**, not `flatMap` concurrency or driver page size. Operators can maintain internal queues between upstream and the target scheduler, so stacked `publishOn` calls or large prefetches also affect memory and latency.

### 12.2. Strictly avoid `.block()` inside WebFlux streams

Anti-pattern:

```java
return Flux.fromIterable(ids)
    .map(id -> repository.findById(id).block());
```

`block()` stalls the thread on I/O, can be rejected by Reactor on non-blocking threads, and breaks natural backpressure. Use `.flatMap(repository::findById, concurrency, prefetch)` for async coordination; never manually `subscribe()` and push results into a shared list.

## 13. HTTP/WebFlux: does backpressure reach the client?

Example endpoint accepting an ID list with validation:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Flux;

@RestController
public class ArticleController {

    private final ReactiveArticleRepository repository;

    public ArticleController(ReactiveArticleRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/articles/by-ids")
    public Flux<ArticleCard> byIds(@RequestParam List<UUID> ids) {
        if (ids.isEmpty() || ids.size() > 50) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid number of article IDs"
            );
        }
        return Flux.fromIterable(ids)
            .flatMap(repository::findById, 8, 1)
            .map(a -> new ArticleCard(a.getArticleId(), a.getTitle()));
    }
}

record ArticleCard(UUID articleId, String title) {}
```

**Key contracts:**

- The endpoint caps requests at 50 IDs; pick the cap according to capacity and SLOs.
- Enforce **tenant/authorization** checks before returning data, not just UUID format validation.
- Results may arrive **out of input ID order** and omit missing rows.
- Return `Flux` so WebFlux owns subscription, lifecycle, and error handling; never call `.block()` or `.subscribe()` in the controller.
- A JSON array response passes through encoders, network buffers, proxies, and client libraries; never assume every Reactor `request(1)` maps directly to the HTTP client reading one row over TCP.

For time-ordered event streaming, **Server-Sent Events (SSE)** with an appropriate media type can work, provided you design disconnect handling, slow-consumer policies, bounded buffers, and authorization. Never use HTTP streaming as an excuse to skip `LIMIT`, partition keys, or tenant quotas.

## 14. Asynchronous does not turn queries into transactions

An endpoint might read two tables and combine them:

```java
Mono<OrderDetail> detail = detailRepository.findById(orderId);
Mono<ViewStats> stats = statsRepository.findById(orderId);

return Mono.zip(detail, stats)
    .map(tuple -> toOverview(tuple.getT1(), tuple.getT2()));
```

This is a **structural example**: `OrderDetail`, `ViewStats`, `toOverview`, and both repositories represent domain types. `Mono.zip` coordinates two independent `Mono`s; if either completes empty, `zip` can complete empty without invoking the mapper, so handle missing branches explicitly if fallback is desired.

Two Cassandra read models can be updated at different times. `zip`, `flatMap`, `flatMapSequential`, and `thenCombine` do not create **an ACID snapshot across tables**, do not lock partitions, and do not eliminate replication/projection lag between them.

### 14.1. Writes require ordering and idempotency

When step B must run only after step A succeeds:

```java
return updateSourceOfTruth(orderId)
    .then(updateReadModel(orderId));
```

This is a **structural template** with two hypothetical `Mono<Void>` functions: Reactor `then(...)` ensures the second step is subscribed after the first completes normally. Even so, if step A succeeds and step B times out, **A does not automatically roll back**. Use workflows, stable request IDs, retries, and reconciliation per business requirements.

For `+1` counters, list appends, or non-idempotent operations, blind `retryWhen` after timeouts can cause duplicate side effects. Demand, concurrency, and prefetch controls **do not replace a retry policy**.

## 15. Timeouts, retries, and cancellation in Reactive Cassandra

### 15.1. Deadlines on `Mono` and `Flux`

Single query:

```java
return repository.findById(id)
    .timeout(java.time.Duration.ofSeconds(2));
```

`Mono.timeout(Duration)` bounds how long downstream waits for the `Mono` per Reactor semantics; if exceeded, downstream receives a timeout error. **Never assume the server cancelled the work or the mutation did not apply**.

On `Flux`, `timeout(Duration)` commonly enforces **timeout until the first item and maximum gap between subsequent items**, not always a **total deadline for the whole stream**. When an endpoint needs a total deadline for a response page, design a finite aggregation, HTTP-boundary cancellation/deadline, or explicit timer—**never `collectList()` unboundedly** just to apply `Mono.timeout`.

### 15.2. Retrying a `Flux` can replay items

```java
Flux<ArticleById> stream = source
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            2, java.time.Duration.ofMillis(100)
        )
    );
```

This is an **operator illustration**, not a universal retry policy for every query. On retry, Reactor **re-subscribes to the source**; if items were already emitted before the error, the subscriber can **receive items again** from the fresh subscription. With Cassandra paging, state and data can also shift between retries.

The application must decide:

- Is the query an **idempotent read** or does it trigger side effects?
- Which errors merit retry (`Unavailable`, transient overload timeout) and which do not (`invalid query`, mapping bug, authorization)?
- Are there a **total deadline**, max attempts, and jitter?
- Is **deduplication by primary key/event ID** needed if the stream replays?
- Does re-reading a page still match the **paging state and query parameters**?

Never retry LWTs, counters, or multi-step writes as if they were harmless `SELECT`s. Downstream cancellation when a client disconnects stops further demand, yet **does not guarantee an already-sent network request rolled back**.

## 16. `onBackpressure*` cannot fix hotspots or bad table design

A viral article creates a **hot partition** even if the API is reactive and uses `flatMap(concurrency=4)`. If every request reads or updates the same partition, client-side concurrency tuning does not change which replica set bears the load.

Remediation in priority order:

1. Define **partition keys** matching queries and bounding partition size.
2. Cap **IDs/days/buckets** requested per API call and bytes returned.
3. Enforce proper CQL `WHERE`, `LIMIT`, projections, and server paging.
4. Set **per-subscription concurrency** for fan-out, and **global admission control** where needed.
5. Tune prefetch and buffers to item size and subscriber speed.
6. Keep CPU/blocking work out of callbacks and isolate onto bounded schedulers.
7. Introduce **caches/read models/bucketing/sharding** when metrics show hotspots, and measure the new design's fan-out.
8. Monitor latency, timeouts, queues, and driver/replica pressure to iterate.

Merely slapping on `limitRate`, `onBackpressureBuffer`, or `Schedulers.boundedElastic` to mask a wide CQL scan **does not make the query cheaper**.

## 17. Measurement: know what you are bounding

| Metric group | Question answered |
| --- | --- |
| HTTP request rate, active subscriptions | How many pipelines are currently active? |
| In-flight Cassandra requests | Is real concurrency actually under control? |
| Outstanding demand / request patterns in debug | How are operators requesting more items? |
| Prefetch/queue/buffer occupancy | Are items piling up and causing memory pressure? |
| Driver page fetch count / rows per query | Are multiple pages fetched even when UI shows one page? |
| CQL results and bytes returned | Are projections/payload trims working? |
| p50/p95/p99 query and end-to-end latency | Did raising concurrency help p99 or just add load? |
| Timeouts, overloads, retries/cancellations | Are there overload or retry-storm symptoms? |
| Hot partitions, partitions per request | Is the bottleneck in the data model or Reactor? |
| Scheduler threads/queues | Are callbacks blocking or CPU-heavy? |
| GC/heap/allocations | Are prefetch/buffers inflating memory? |

Exact metric names depend on Spring Boot, Micrometer, Reactor, Java Driver, and your monitoring stack. Never attach raw UUIDs, emails, or tokens as high-cardinality metric labels; use query families, anonymized tenant groups, and selective logs/traces.

### 17.1. What signals that concurrency is too high?

A benchmark may show `flatMap` 4 -> 8 lowering mean latency, while 8 -> 32 pushes p99, timeouts, and queues up together. That indicates exceeding useful cluster capacity or hitting a hotspot. The goal is not maximum concurrency, but **sustaining target throughput within SLOs with headroom for replica failures**.

### 17.2. What signals that prefetch is too high?

If upstream emits faster than downstream consumes, heap/buffer occupancy climbs noticeably at `prefetch=128` while p95/p99 barely improves over `prefetch=16`, then high prefetch brings no gain. Control for **item size** and inner publisher count during tests, since both strongly drive memory.

## 18. Testing demand with `StepVerifier`

Reactor Test provides `StepVerifier` to control requested items. Test dependency:

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 18.1. Requesting items in controlled steps

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemandTest {

    @Test
    void requestsTwoItemsInTwoSteps() {
        Flux<Integer> source = Flux.just(10, 20, 30);

        StepVerifier.create(source, 0)
            .thenRequest(1)
            .expectNext(10)
            .thenRequest(1)
            .expectNext(20)
            .thenRequest(1)
            .expectNext(30)
            .verifyComplete();
    }
}
```

`StepVerifier.create(source, 0)` sets **initial request = 0**, then explicitly issues `thenRequest(1)` step by step. This verifies Reactive Streams semantics in Reactor—**it does not prove the driver fetched strictly three rows or three network packets**.

### 18.2. Observing demand via `doOnRequest`

```java
Flux<Integer> stream = Flux.range(1, 10)
    .doOnRequest(n -> System.out.println(
        "upstream requested " + n
    ))
    .limitRate(3);

StepVerifier.create(stream, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
```

`doOnRequest` here is solely for learning how to inspect demand during debugging. Never log every request signal of every subscription in production, as logging adds heavy overhead and alters timing. Note that `limitRate` **reshapes upstream demand**, so logged numbers need not match each `thenRequest` one-for-one.

## 19. Testing concurrency and output ordering

### 19.1. Using manually controlled publishers

To prove `flatMap(..., concurrency=2)` never subscribes to more than two inners simultaneously, create pending `Mono`s backed by `Sinks.One`/`CompletableFuture` and count active inner subscriptions.

Procedure:

1. Create `Flux.just(idA, idB, idC, idD)`.
2. Stub `findById` to return controllable `Mono`s, recording subscribe and completion events.
3. Subscribe through `flatMap(mapper, 2, 1)`.
4. Assert at most two **inners are active** initially.
5. Complete `idB` before `idA`; with `flatMap`, results arrive as `B, A`.
6. Once an inner finishes, a new one can be subscribed; active count never exceeds two at any instant.
7. Repeat with `flatMapSequential(..., 2, 1)` to verify source-ordered emission.
8. Fail one inner; inspect error propagation, sibling behavior, and cancellation/cleanup.

Tests should use **deterministic completion signals** rather than flaky `Thread.sleep`. Testing only `Mono` inners does not exercise `prefetch` effects fully: add multi-item inner `Flux` cases to observe buffering and reordering.

### 19.2. Integration tests with real Cassandra

On local Cassandra:

- Create the schema and seed several distinct `articles_by_id` rows.
- Use `ReactiveCassandraRepository.findById` inside `flatMap`, verifying accurate reads and ensuring errors are not turned into `Mono.empty()`.
- On `events_by_customer_day`, seed many clustering rows and measure CQL `LIMIT`, page size, and items received with `.take(n)`.
- Test a read model with a large `payload` column; compare memory/bytes returned when selecting `payload` vs. only required columns.
- Run multi-ID fan-out tests, measuring in-flight requests and p95/p99 as `concurrency` varies.
- Simulate slow downstream consumption under small vs. large prefetch while tracking buffers and heap.

**Multi-replica tests:** verifying failover, consistency, or network latency requires a cluster with representative RF and topology. A single RF=1 Cassandra container cannot verify `LOCAL_QUORUM` behavior when a replica goes down.

### 19.3. Testing cancellation and timeouts

1. Subscribe to a multi-page source, request a few items, then `cancel`.
2. Verify the operator stops emitting items downstream and releases resources per contract.
3. Never claim cancelling a stage rolled back a previously sent Cassandra mutation.
4. Inject a timeout `Mono` error and confirm the endpoint does not falsely return `404 Not Found`.
5. Inject an error mid-`Flux` after partial emission: check whether retries duplicate items and how API/dedup handles it.
6. Test overload paths: full queues must fail or reject cleanly rather than growing unbounded buffers.

## 20. Common anti-patterns

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| `flatMap(repo::findById)` on a huge uncapped list | Explodes concurrent lookups | Cap input IDs and use `flatMap(..., concurrency, prefetch)` |
| Believing `concurrency=8` is a global limit | Concurrent subscriptions multiply total load | Service-level bulkheads / admission control |
| Setting `prefetch=128` assuming Cassandra gets faster | Wastes RAM without cutting I/O | Benchmark inner `Flux`, item size, and page size |
| Treating `request(1)` = one physical CQL row read | Misunderstands driver paging and buffering | Separate demand from pages/bytes |
| Using `.take(20)` on `findAll()` instead of narrow queries | Triggers wide scans or prefetching | Partition-key CQL + `LIMIT` |
| Using `concatMap` everywhere even when parallelizable | High latency from serialization | `flatMap` when order is unnecessary |
| Using `flatMap` when output order must match input | Results arrive out of expected order | `flatMapSequential` or `concatMap` |
| `collectList()` on large/unbounded sources | Accumulates everything on heap | Bounded pages/cursors or streaming |
| Unbounded `onBackpressureBuffer()` | OOM when downstream slows | Bounded buffer + overflow policy |
| `onBackpressureDrop` on payments/audit | Loses critical business data | Durable queues / source backpressure |
| `.block()` in WebFlux | Stalls threads, hurts throughput | Compose with `flatMap`, `zip`, `then` |
| `subscribe()` in services for "background execution" | Loses request lifecycle and error handling | Return the Publisher to the caller |
| `subscribeOn(boundedElastic())` to "fix" sync queries | Only relocates blocking I/O | True reactive repository/template |
| `retryWhen` over an entire `Flux` after partial emission | Duplicates already-emitted results | Narrow retry scope / dedup, handle paging |
| Thinking Future timeout rolled back Cassandra writes | Write may already have applied | Treat outcome as unknown; idempotency/reconciliation |
| Raising concurrency to fix a hot partition | Replicas remain overloaded on the same key | Redesign partitions/buckets/shards or rate-limit |
| Zipping read models and assuming an ACID snapshot | Data may reflect different timestamps | Sync workflows and eventual-consistency design |

## 21. Practice exercises

**Exercise 1 — Distinguish three limits.** Explain why `request(10)`, `flatMap(concurrency=10, prefetch=10)`, and driver `page-size=10` are not the same mechanism. Give an example where Cassandra still processes more than 10 cells even though downstream only receives 10 entities.

**Exercise 2 — Reading multiple IDs.** Write a reactive repository keyed by `article_id`, then build `findMany(ids)` capped at 100 IDs with `flatMap(..., 8, 1)`. Handle missing IDs without turning timeouts into `404`.

**Exercise 3 — Result ordering.** Given three IDs `A, B, C`, Cassandra returns `B`, then `C`, then `A`. Compare the outputs of `flatMap`, `concatMap`, and `flatMapSequential`; choose the right one for a UI requiring input ID order.

**Exercise 4 — Hot source.** A WebSocket producer emits 10,000 events/s while downstream processes 1,000/s. Does `limitRate(100)` guarantee the producer slows down? Propose a bounded buffer, overflow policy, and overload response.

**Exercise 5 — Prefetch.** With four inner `Flux` streams and 200 KB items, compare memory pressure at prefetch 4 vs. 64. Why can't you claim memory equals strictly `concurrency x prefetch x itemSize`?

**Exercise 6 — Paging.** A CQL query reads an `events_by_customer_day` partition with `LIMIT 100`, driver page size 25, and downstream `.take(10)`. At which layers do these limits act? If you only ever need 10 rows, how should CQL change?

**Exercise 7 — Global bulkhead.** A server handles 400 concurrent HTTP requests, each allowing up to eight inner lookups. Estimate max in-flight requests for this path alone and propose a service/tenant-wide admission control mechanism.

**Exercise 8 — Blocking.** A developer writes `Flux.fromIterable(ids).map(id -> repository.findById(id).block())`. Analyze the deadlock/throughput risks and rewrite it with `flatMap`.

**Exercise 9 — Demand with StepVerifier.** Create `Flux.range(1,5)`, `StepVerifier.create(source,0)`, request 2 then 3 items, and verify all items and completion. Attach `doOnRequest` to observe demand batches.

**Exercise 10 — Concurrency test.** Use `Sinks.One` or controllable `Mono`s to prove `flatMap(...,2,1)` never keeps more than two active inners; then compare emission order with `flatMapSequential`.

**Exercise 11 — Retry after page failure.** A `Flux` emits 20 events and then times out; `retryWhen` re-subscribes from the beginning. Which events might the API emit twice? Propose a cursor/dedup strategy using primary keys.

**Exercise 12 — Read model.** An endpoint needs an author's 50 latest articles. Compare issuing thousands of `findById` calls against an `articles_by_author_day` table with partition and clustering keys. Why can schema changes matter more than raising concurrency?

**Exercise 13 — Metrics.** Design a benchmark varying `concurrency` (4/8/16/32) and `prefetch` (1/8/32) with constant dataset and RF. Choose metrics that expose p99 degradation, heap growth, and retry storms.

**Exercise 14 — Failure semantics.** When a client cancels a subscription while Cassandra is processing a counter increment, can you conclude the counter was not incremented? Explain how to distinguish cancellation, timeouts, applied outcomes, and idempotency.

### Self-check questions

1. Does `request(n)` control item count or bytes/network requests?
2. When is `Mono` better suited than `Flux` for a Cassandra query?
3. What do `flatMap` concurrency and prefetch act upon?
4. Why does inner `Mono` prefetch matter less than on a long inner `Flux`?
5. What does `flatMapSequential` trade off to preserve output order?
6. Is `limitRate` application-wide or scoped to shaping pipeline demand?
7. What are the differences between `LIMIT`, page size, and `.take(n)`?
8. Why does Reactive Streams backpressure not replace partition key design?
9. What happens when many HTTP subscriptions each run with `concurrency=8`?
10. Is `onBackpressureDrop` safe for payment events?
11. When should you use `publishOn`, and why avoid overusing `boundedElastic`?
12. Why can `.block()` inside a WebFlux callback cause stalls?
13. Does `Mono.zip` automatically create a transaction across two Cassandra tables?
14. Does a downstream timeout or cancellation prove the server stopped a mutation?
15. Why can retrying an entire `Flux` after partial emission duplicate data?
16. What do `StepVerifier` tests prove, and what still requires real Cassandra?
17. If p50 improves while p99 worsens as concurrency rises, which metrics should you inspect?
18. When is a global bulkhead needed instead of `flatMap(concurrency)` alone?

## Conclusion

In **Spring Data Cassandra reactive**, **downstream demand** (`request(n)`), **concurrency limits** (`flatMap(..., concurrency, prefetch)`), and **prefetch** govern Reactor streams at distinct scopes. They help avoid subscribing to too many queries or buffering excessive items, yet **they are not equivalent to Cassandra page size, CQL `LIMIT`, or total bytes/partitions read**. `flatMap` enables parallelism while potentially reordering results, `concatMap` preserves order through serialization, and `flatMapSequential` preserves order through buffering. Set **per-request input and fan-out caps, global admission control across concurrent subscriptions, partition-key CQL, narrow projections, and bounded paging**, while handling errors, cancellations, and retries per Cassandra semantics. A sound reactive system is not merely *non-blocking*—it enforces **intentional backpressure, bounded resources, accurate data semantics, and stable p95/p99 latency** under real load.
