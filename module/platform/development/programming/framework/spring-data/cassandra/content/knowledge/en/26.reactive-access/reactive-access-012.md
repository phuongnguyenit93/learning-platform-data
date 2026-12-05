# WebFlux Integration and Verifying a Non-Blocking Path

**Spring WebFlux** provides a Reactive Streams-based HTTP processing model, typically representing a single asynchronous result with `Mono<T>` and a sequence of results with `Flux<T>`. **Reactive Spring Data Cassandra** lets applications read and write Cassandra through those publishers instead of blocking HTTP request threads waiting for the database.

However, **returning `Mono` or `Flux` is not enough to prove an API is non-blocking**. If a controller calls synchronous `CassandraTemplate`, `CqlSession.execute(...)`, `block()`, a synchronous HTTP client, or blocking file I/O directly inside the Reactor chain, the system can still stall the event loop. Non-blocking behavior must hold **across the entire path**: authentication -> controller -> service -> repository/template -> Java Driver -> response serialization.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_CASSANDRA** module. The goal is to build a WebFlux API reading events by partition key, use `ReactiveCassandraRepository` and `ReactiveCassandraTemplate` with accurate semantics, handle backpressure/timeouts/errors, and verify everything using `StepVerifier`, `WebTestClient`, integration tests, and blocking-detection tools. Examples target Spring Boot 3.x, Spring Data Cassandra 4.x, Reactor, and Java Driver 4.x; always check exact APIs and signatures against your project's dependencies.

## 1. What does "non-blocking" mean in WebFlux?

Target execution path:

~~~text
HTTP GET /v1/tenants/{tenantId}/events?day=...
                 |
                 v
          WebFlux handler
                 |
                 v
     Reactive access policy (Mono<Void>)
                 |
                 v
       EventService (Flux<DTO>)
                 |
                 v
    ReactiveCassandraRepository
                 |
                 v
     Cassandra asynchronous driver
                 |
                 v
       Coordinator / replicas
                 |
          async completion
                 |
                 v
     WebFlux writes HTTP response
~~~

Along this path, the event-loop thread never waits on Cassandra I/O via `Future.get()` or `block()`. While I/O is pending, the thread serves other tasks; Reactor delivers results or error signals once the driver completes.

**Distinguish three concepts:**

| Concept | Practical definition |
| --- | --- |
| **Non-blocking I/O** | Does not tie up a thread merely waiting for out-of-process I/O |
| **Asynchronous** | Work completes later via callback/publisher; does not automatically guarantee non-blocking at every step |
| **Backpressure** | Subscriber signals data demand; does not mean each `request(1)` triggers one network request or reads one row from Cassandra |

WebFlux excels for high-concurrency I/O-bound workloads, yet does not make heavy CPU work lighter and cannot fix Cassandra queries missing a partition key or scanning millions of tombstones.

## 2. Start with a query-driven Cassandra table

Suppose the application displays a tenant's event history for a day. The table is shaped for this exact access pattern:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS activity_ks.events_by_tenant_day (
    tenant_id   uuid,
    event_day   date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    status      text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, event_id DESC
);
~~~

- `(tenant_id, event_day)` is the **composite partition key**: daily history queries must supply both values.
- `occurred_at` and `event_id` are **clustering columns**: guaranteeing newest-first ordering and disambiguating events with identical timestamps.
- `payload` can be large, so list views select only small display columns; detail APIs look up by **full primary key**.
- `dc1: 3` is an illustrative replication setting; real topologies must have sufficient nodes and proper operations.

List CQL:

~~~sql
SELECT tenant_id, event_day, occurred_at, event_id,
       event_type, status
FROM activity_ks.events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 100;
~~~

This query needs no `ALLOW FILTERING` because it supplies the full partition key. **Reactive does not mean cheap**: if a tenant/day is a hot partition, holds millions of tombstones, or has huge payloads, requests can still be slow and strain replicas.

## 3. Dependencies and Spring Boot configuration

With Maven, include the WebFlux and reactive Spring Data Cassandra starters:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-cassandra-reactive</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Spring Boot manages starter/driver versions through dependency management; never mix incompatible standalone versions. Illustrative configuration:

~~~yaml
spring:
  cassandra:
    contact-points: cassandra-dc1.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: activity_ks
    schema-action: none
~~~

`schema-action: none` assumes keyspaces and tables are provisioned by migrations beforehand. For production, add TLS, authentication, pooling, timeouts, observability, and secret management suited to your environment.

**Do not accidentally include `spring-boot-starter-web` and assume WebFlux remains the active HTTP runtime**. When both MVC and WebFlux are on the classpath, Spring Boot defaults to MVC unless explicitly configured otherwise. Verify the actual runtime and request path, especially with transitive dependencies.

## 4. Entity mapping and composite key class

Reactive Spring Data Cassandra shares the same entity and primary-key mapping metadata as synchronous access:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructors, getters/setters, and equals/hashCode.
}

@Table("events_by_tenant_day")
public class EventRow {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("status")
    private String status;

    @Column("payload")
    private String payload;

    // Constructors, getters/setters.
}
~~~

These are two illustrative Java classes (place them in separate Java files when implementing). Add accessors and constructors so Spring Data mapping works cleanly. `Instant` maps to CQL `timestamp`; `event_day` maps to `date`. Java property names need not match CQL column names when annotated with `@Column`/`@PrimaryKeyColumn`.

**Never encode TTLs or consistency levels into class names expecting Cassandra to infer them**. Those belong to schema, CQL, driver, and per-operation options—not reactive mapping magic.

## 5. ReactiveCassandraRepository and return types

Example repository querying a single partition:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import reactor.core.publisher.Flux;

public interface EventRepository
        extends ReactiveCassandraRepository<EventRow, EventKey> {

    @Query("""
        SELECT tenant_id, event_day, occurred_at, event_id,
               event_type, status
        FROM events_by_tenant_day
        WHERE tenant_id = ?0 AND event_day = ?1
        LIMIT 100
        """)
    Flux<EventRow> findRecent(UUID tenantId, LocalDate day);
}
~~~

Explanation:

- `ReactiveCassandraRepository<EventRow, EventKey>` provides reactive operations such as `findById(key)`, `save(row)`, and `deleteById(key)` per interface/version.
- `findRecent(...)` returns `Flux<EventRow>` rather than `List<EventRow>`. Upon subscription, the driver runs the query and emits rows through the publisher.
- `LIMIT 100` caps the **total rows** for this illustrative query; it is not full cursor pagination.
- `SELECT` omits `payload` for the list view, cutting network/decoding bytes. Because unselected fields on the mapped entity are missing, never pass a partially loaded entity back into `save()` expecting omitted columns to stay untouched.

Some versions or mapping paths may require explicit projection types (DTO/interface). When using interface projections, verify property mapping on your version; the snippet above lists columns explicitly to illustrate minimizing transferred bytes.

### When Mono vs. Flux?

| Need | Reactor type to return |
| --- | --- |
| Lookup one event by full key | `Mono<EventRow>`, possibly empty |
| Read multiple events in a partition | `Flux<EventRow>` |
| Save an entity and return saved instance | `Mono<EventRow>` |
| Delete and only signal completion | `Mono<Void>` |
| Asynchronous access-control check | `Mono<Void>` or `Mono<Decision>` |

`Flux` does not mean "dump the whole table." Cassandra queries must still obey keys, limits, paging, and load-control policies.

## 6. Reactive service: chaining streams instead of calling subscribe

Define an API DTO:

~~~java
import java.time.Instant;
import java.util.UUID;

public record EventSummary(
        UUID eventId,
        Instant occurredAt,
        String eventType,
        String status) {

    public static EventSummary from(EventRow row) {
        return new EventSummary(
            row.getKey().getEventId(),
            row.getKey().getOccurredAt(),
            row.getEventType(),
            row.getStatus()
        );
    }
}
~~~

To stop clients from passing another tenant's ID or cursor, the service enforces authorization **before querying the database**. Assume an async policy interface:

~~~java
import java.util.UUID;
import reactor.core.publisher.Mono;

public interface ReactiveTenantAccess {
    // Mono<Void> completes if authorized;
    // Mono.error(...) when denied.
    Mono<Void> requireRead(UUID tenantId);
}
~~~

Service:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class EventService {
    private final EventRepository repository;
    private final ReactiveTenantAccess access;

    public EventService(
            EventRepository repository,
            ReactiveTenantAccess access) {
        this.repository = repository;
        this.access = access;
    }

    public Flux<EventSummary> recent(
            UUID tenantId, LocalDate day) {

        return access.requireRead(tenantId)
            .thenMany(Flux.defer(
                () -> repository.findRecent(tenantId, day)))
            .map(EventSummary::from);
    }

    public Mono<EventSummary> one(EventKey key) {
        return access.requireRead(key.getTenantId())
            .then(Mono.defer(
                () -> repository.findById(key)))
            .map(EventSummary::from);
    }
}
~~~

**Key point:** `thenMany(Flux.defer(...))` ensures the authorization publisher **completes successfully** before invoking the repository upon subscription. `Flux.defer` also prevents invoking data-access methods eagerly during pipeline assembly. In real systems, `requireRead` must extract the current principal from WebFlux/Spring Security authentication, verify tenant/role permissions, and fail appropriately—never trusting raw client-supplied IDs.

**Never call `subscribe()` here.** WebFlux is the subscriber at the HTTP boundary. Calling `subscribe()` inside a service detaches database work from the HTTP response, drops errors, breaks backpressure/cancellation, and complicates testing.

## 7. Integrating a REST controller with WebFlux

The controller simply **returns the publisher**, never blocking for results:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/v1/tenants/{tenantId}/events")
public class EventController {
    private final EventService service;

    public EventController(EventService service) {
        this.service = service;
    }

    @GetMapping
    public Flux<EventSummary> recent(
            @PathVariable UUID tenantId,
            @RequestParam
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
            LocalDate day) {

        return service.recent(tenantId, day);
    }
}
~~~

Example request:

~~~http
GET /v1/tenants/550e8400-e29b-41d4-a716-446655440000/events?day=2026-11-25
Authorization: Bearer <access-token>
Accept: application/json
~~~

Returns a JSON array:

~~~json
[
  {
    "eventId": "106bf315-e3c0-4fcb-8b5d-5f480bdf0353",
    "occurredAt": "2026-11-25T08:30:00Z",
    "eventType": "ORDER_PAID",
    "status": "PROCESSED"
  }
]
~~~

When the repository emits `Flux.empty()`, the endpoint returns an empty list `[]` with HTTP 200. When a detail endpoint returns `Mono.empty()`, explicitly map empty to HTTP 404 via `switchIfEmpty(...)` instead of leaving controller behavior implicit.

**Security:** clients can change `tenantId` in the URL; that is **no proof** they may read that tenant. `ReactiveTenantAccess` is mandatory here, backed by the authenticated principal on every request.

## 8. The full non-blocking chain: what can break it?

| Layer | Right approach | Anti-pattern |
| --- | --- | --- |
| WebFlux controller | Return `Mono`/`Flux` directly | `return service.recent(...).collectList().block()` |
| Authorization | Async `Mono<Void>` permission check | Blocking JDBC user lookup on the event loop |
| Service | `flatMap`, `concatMap`, `then`, `onErrorMap` | `Future.get()`, `join()`, `Thread.sleep()` |
| Cassandra | `ReactiveCassandraRepository`, `ReactiveCassandraTemplate` | Synchronous `CassandraTemplate` on the event loop |
| Java Driver | Async/reactive API | Synchronous `CqlSession.execute(...)` on the event loop |
| Other HTTP clients | `WebClient` | Synchronous `RestTemplate` on the event loop |
| File/legacy APIs | Non-blocking APIs or isolated onto `boundedElastic` | Blocking I/O directly inside `map` |
| Observability | Reactor Context, async instrumentation | Long-blocking logs/metrics or broken `ThreadLocal` reliance |

Code **never** to put in a WebFlux handler:

~~~java
// WRONG: blocks the request-serving thread.
List<EventRow> rows = repository.findRecent(tenantId, day)
    .collectList()
    .block();

// WRONG: adapts publisher to Future and blocks synchronously.
List<EventRow> rows2 = repository.findRecent(tenantId, day)
    .collectList()
    .toFuture()
    .get();

// WRONG: synchronous CassandraTemplate inside the HTTP path.
EventRow row = cassandraTemplate.selectOneById(
    key, EventRow.class
);
~~~

All three snippets can stall request threads on a non-blocking scheduler. Even if small local dev tests appear to "work," concurrent load spikes latency, triggers timeouts, and starves the event loop.

### Using map does not automatically make code non-blocking

~~~java
return repository.findRecent(tenantId, day)
    .map(row -> {
        Thread.sleep(100);  // WRONG; illustrates thread blocking.
        return EventSummary.from(row);
    });
~~~

This only illustrates the bug; real Java code with `Thread.sleep` would also have to handle `InterruptedException`. `map` runs synchronously on the signal-emitting thread. If the transform blocks, event-loop or driver threads stall.

## 9. Reactor operators: picking the right stream composition

| Operator | Purpose | Common mistake |
| --- | --- | --- |
| `map` | Synchronous, lightweight value transform | Calling blocking I/O inside the lambda |
| `flatMap` | Chains async publishers | Unbounded fan-out to Cassandra/HTTP |
| `concatMap` | Chains sequentially, preserving signal order | Using everywhere needlessly, hurting throughput |
| `flatMapSequential` | Bounded parallel execution with ordered output | Forgetting to cap concurrency/prefetch |
| `then`/`thenMany` | Runs next step after prior completes | Running next step before authorization succeeds |
| `onErrorResume` | Intentional error recovery | Swallowing Cassandra outages as empty lists |
| `timeout` | Bounds wait time in the pipeline | Assuming timeout rolled back a server mutation |
| `retryWhen` | Policy-driven retries | Blindly retrying counters/LWTs/non-idempotent mutations |
| `doOn...` | Signal observation, metrics/logging | Heavy business side effects that may re-run |

When issuing multiple independent database calls, bound concurrency:

~~~java
Flux<EventSummary> result = Flux.fromIterable(days)
    .flatMap(
        day -> service.recent(tenantId, day),
        3  // at most 3 concurrent day queries
    );
~~~

This **does not preserve global chronological order** across partitions/days; `flatMap` can interleave results. If an API needs strict newest-first ordering across days, design a bucketed merge/paging strategy around clustering keys. Never omit fan-out limits just because reads are reactive.

## 10. ReactiveCassandraTemplate and keyed operations

When you need more query flexibility than repositories offer, `ReactiveCassandraTemplate` provides publisher-based Cassandra operations.

Example looking up one entity by **full primary key**:

~~~java
import org.springframework.data.cassandra.core.ReactiveCassandraTemplate;
import reactor.core.publisher.Mono;

public final class EventLookup {
    private final ReactiveCassandraTemplate template;

    public EventLookup(ReactiveCassandraTemplate template) {
        this.template = template;
    }

    public Mono<EventRow> byId(EventKey key) {
        return template.selectOneById(key, EventRow.class);
    }
}
~~~

Verify the `selectOneById` signature, query options, and bean wiring for your running Spring Data Cassandra version. The point is **not dropping back to synchronous templates just because custom queries are needed**.

For multi-row queries, the reactive template supports `Query` selection with entity mapping. When you need fine control over page size, consistency level, or paging state, use the corresponding Spring Data API or async Java Driver at the adapter layer—never blocking APIs.

## 11. Async Java Driver when specialized queries are needed

Occasionally you need direct `CqlSession` access for specialized CQL or paging. In Java Driver 4.x, distinguish:

~~~java
// Blocking: never call on the WebFlux event loop.
ResultSet blocking = session.execute(boundStatement);

// Async: CompletionStage<AsyncResultSet>.
CompletionStage<AsyncResultSet> pending =
    session.executeAsync(boundStatement);
~~~

Adapt the async result into a Reactor publisher:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<EventSummary> firstDriverPage(
        BoundStatement statement) {
    return Mono.fromCompletionStage(
            () -> session.executeAsync(statement))
        .flatMapMany(result ->
            Flux.fromIterable(result.currentPage()))
        .map(row -> new EventSummary(
            row.getUuid("event_id"),
            row.getInstant("occurred_at"),
            row.getString("event_type"),
            row.getString("status")
        ));
}
~~~

This assumes `session` is a Spring-managed `CqlSession` bean and `statement` is a valid bound statement. Passing a supplier to `fromCompletionStage(() -> ...)` starts the request upon subscription rather than at publisher assembly time.

**Intentional limitation of this snippet:** `currentPage()` reads only **the first received page**. Traversing further pages requires handling `hasMorePages()`/`fetchNextPage()` **asynchronously**, honoring backpressure, capping pages, and restoring paging state against the exact same query. Never call `.all()` or blocking `.get()` to force-fetch everything.

In standard application code, prefer `ReactiveCassandraRepository` or `ReactiveCassandraTemplate` to avoid writing boilerplate paging and row-mapping code needlessly.

## 12. When an unavoidable blocking library cannot be replaced yet

If you must call a legacy blocking I/O library, **isolate** it onto the scheduler designed for blocking work:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<LegacyRecord> legacy = Mono.fromCallable(
        () -> legacyBlockingClient.loadRecord(id))
    .subscribeOn(Schedulers.boundedElastic());
~~~

`boundedElastic` has finite capacity and exists for **unavoidable blocking edges**, not as a cure-all for every pipeline. It still holds threads waiting on I/O and queues up under heavy load. Enforce timeouts, concurrency caps, and a migration plan to replace blocking dependencies with non-blocking APIs.

For Cassandra, **never pick synchronous `CassandraTemplate` wrapped in `boundedElastic` when `ReactiveCassandraTemplate` is available**. That wastes threads and adds unnecessary complexity.

**`subscribeOn`** selects the scheduler at the source of the chain, while **`publishOn`** switches the signal-processing thread downstream of the operator. Never sprinkle these operators just to feel "async" without knowing which call actually blocks.

## 13. Backpressure and Cassandra paging are not the same mechanism

When a subscriber requests `request(n)`, Reactor coordinates **signal demand**, whereas Cassandra and the driver read data in **network pages (fetch/page size)**. Both mechanisms cooperate, yet **are not one-to-one**.

~~~text
Client / HTTP subscriber
     request(10)
         |
         v
Reactor Flux<EventRow>
         |
         v
Spring Data reactive adapter
         |
         v
Cassandra Driver (data pages with own fetch size)
         |
         v
Cassandra replicas
~~~

A single driver fetch can receive more rows than the subscriber currently requested. Rows can buffer inside the driver or framework; **never claim `request(1)` equals one row read over the wire**.

Design points:

1. **Queries still need partition keys and sensible bounds.** Reactive never makes cluster scans free.
2. **Paging state** binds to CQL shape and parameters; public cursor APIs need authentication/authorization, expiry, and tamper protection.
3. **`LIMIT` caps total rows**, unlike fetch page size. `LIMIT 100` ensures the query returns at most 100 rows overall.
4. **Page size and backpressure** manage resource usage; they do not shrink oversized partitions.
5. If the HTTP client disconnects, Reactor emits a **cancel signal**. A query already dispatched to Cassandra may still run on replicas; cancellation is not rollback.

### When not to load everything into memory

~~~java
// Streaming path; emits items per publisher signals.
Flux<EventSummary> items =
    service.recent(tenantId, day);

// Materializing into a list: retains every emitted result until completion.
Mono<List<EventSummary>> all =
    service.recent(tenantId, day).collectList();
~~~

`collectList()` is a valid operator and **does not call `block()`**, yet it **buffers all emitted results in memory**. Use it only for strictly bounded, known-size datasets; never use it in place of cursors/page sizes for huge datasets.

## 14. JSON arrays, NDJSON, and Server-Sent Events

A controller returning `Flux<EventSummary>` with `application/json` is serialized by WebFlux into a **JSON array**. Depending on codecs, buffers, and clients, never promise each event flushes instantaneously as the database emits a row.

When an API truly needs **item-by-item streaming**, consider **NDJSON** or **Server-Sent Events (SSE)**:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import reactor.core.publisher.Flux;

@GetMapping(produces = MediaType.APPLICATION_NDJSON_VALUE)
public Flux<EventSummary> stream(
        @RequestParam LocalDate day,
        @PathVariable UUID tenantId) {
    return service.recent(tenantId, day);
}
~~~

This is a **method sketch** belonging inside the controller from Section 7 that declares the path and `service` field; unify imports and validation when implementing. NDJSON emits **one JSON object per line** rather than a single JSON array. Cap emission rate, connection duration, payload size, and enforce request authentication.

SSE fits when the server pushes continuous updates. However, **Cassandra does not turn a `SELECT` query into a real-time change stream**; continuous push feeds usually need a dedicated event source/queue rather than unbounded Cassandra polling.

## 15. Reactive writes: side effects happen only on subscribe

Example creating an event:

~~~java
public Mono<EventRow> create(EventRow event) {
    // Caller/controller subscribes via WebFlux.
    return repository.save(event);
}
~~~

`repository.save(event)` returns a publisher. With standard reactive publishers, execution triggers upon subscription. Never call `subscribe()` inside the service and immediately return HTTP 201, because the database write may not have finished and errors detach from the response.

A write endpoint:

~~~java
@PostMapping
public Mono<ResponseEntity<EventSummary>> create(
        @RequestBody Mono<CreateEventRequest> request) {
    return request
        .flatMap(service::createAuthorized)
        .map(saved -> ResponseEntity
            .status(HttpStatus.CREATED)
            .body(EventSummary.from(saved)));
}
~~~

This is a **sketch** illustrating publisher composition: `CreateEventRequest`, `createAuthorized`, routes, and authorization must be defined per business requirements. Accepting a direct DTO instead of `Mono<DTO>` works too for small bodies; what matters is keeping the service and database flow non-blocking.

**Reactive writes do not alter Cassandra semantics:** standard `save` acts as an upsert by primary key. Timeouts never prove a mutation failed. Retries require stable IDs/timestamps and genuine idempotence. Reactive transactions do not turn multiple Cassandra tables into SQL transactions with global isolation or rollback.

## 16. Handling timeouts, retries, and errors intentionally

A read chain with a timeout:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Flux;

public Flux<EventSummary> recentWithDeadline(
        UUID tenantId, LocalDate day) {

    return recent(tenantId, day)
        .timeout(Duration.ofSeconds(3))
        .doOnError(TimeoutException.class,
            ex -> metrics.recordReadTimeout());
}
~~~

`metrics` is an illustrative metrics service to define during implementation. Reactor's `timeout` bounds waiting inside the publisher; on `Flux` it can apply to **gaps between signals**, not necessarily an **overall HTTP request deadline**. For overall deadlines, coordinate request/gateway deadlines and driver timeouts consistently.

**Never treat timeouts as rollbacks.** A dispatched Cassandra query may still complete on the server after the client stops waiting—critical for writes.

Example retry **strictly for idempotent read queries**:

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Flux<EventSummary> retryingRead = service.recent(tenantId, day)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientReadFailure)
    );
~~~

`isTransientReadFailure` is an application-defined predicate inspecting exception type and recoverability—**never retry all exceptions**. Balance Reactor retries against Java Driver and gateway retry policies to avoid request storms.

For writes:

- Counter increments and list appends are **not idempotent by default**.
- LWT/`IF` writes must distinguish `applied=false` on retry from an earlier attempt that succeeded before a dropped response.
- Replaying TTLs or new write timestamps can change expiration/LWW outcomes.
- Never retry syntax, schema, validation, or authorization errors.

**Dangerous anti-pattern:**

~~~java
// WRONG: Cassandra outages turn into "no events found."
return repository.findRecent(tenantId, day)
    .onErrorResume(error -> Flux.empty());
~~~

Returning an empty list while the database is unreachable misleads users and reconciliation jobs. Distinguish **not found** from **query failure**, return appropriate HTTP status codes, and record metrics.

## 17. Securing WebFlux and Reactor Context

HTTP requests must pass reactive authentication/authorization before reading a tenant's partition. With reactive Spring Security:

- Validate Bearer tokens/cookies via WebFlux-compatible security filters.
- Extract the principal from the **reactive security context**, never trusting a raw `tenantId` in URLs or headers as authorization.
- Re-check permissions **on every request**, including retries after timeouts.
- Avoid blocking ACL libraries on the event loop; use reactive clients for external DB/HTTP checks.
- Never leak sensitive identity details into logs or traces carelessly.

**`ThreadLocal` does not follow a Reactor chain automatically** across thread hops. To carry request IDs, trace IDs, or context across async boundaries, use **Reactor Context** and compatible observability bridges rather than inferring from thread names.

Example attaching a request ID to Reactor Context:

~~~java
Mono<EventRow> operation = repository.findById(key)
    .contextWrite(context -> context.put("requestId", requestId));
~~~

`contextWrite` makes the context accessible to subscribers/upstream via operators like `deferContextual`. It **does not turn `requestId` into a CQL bind parameter**, does not replace tracing framework propagation, and does not enforce authorization.

## 18. Verifying the non-blocking path across multiple levels

A realistic test strategy covers at least four layers:

| Test layer | Tool | What it proves | What it does not prove |
| --- | --- | --- | --- |
| **Publisher unit tests** | `StepVerifier` | Data/complete/error signals, subscription order, security gates | Real driver does not block |
| **Controller tests** | `WebTestClient` | Routes, binding, JSON, HTTP statuses, WebFlux subscribes to Publisher | Real Cassandra/driver works |
| **Blocking detection** | BlockHound (where compatible) | Known blocking calls on non-blocking threads/schedulers | Every possible blocking source is caught |
| **Integration / load tests** | Test Cassandra cluster + WebFlux + metrics | Real access path, timeouts, paging, latency, thread behavior | Every production edge case automatically |

**The goal is end-to-end verification**, not running one unit test with `StepVerifier.create(Flux.just(...))` and declaring the app non-blocking.

## 19. StepVerifier: testing publishers, events, and subscriptions

Test the service with mocked repositories/policies and `PublisherProbe` to confirm the Cassandra read publisher **is not subscribed until the WebFlux/service subscriber actually subscribes**.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

class EventServiceTest {
    @Test
    void recentSubscribesAndMapsRows() {
        UUID tenant = UUID.randomUUID();
        LocalDate day = LocalDate.of(2026, 11, 25);
        UUID id = UUID.randomUUID();

        EventRepository repository = mock(EventRepository.class);
        ReactiveTenantAccess access = mock(ReactiveTenantAccess.class);
        EventRow row = mock(EventRow.class);
        EventKey key = mock(EventKey.class);

        when(row.getKey()).thenReturn(key);
        when(key.getEventId()).thenReturn(id);
        when(key.getOccurredAt()).thenReturn(
            Instant.parse("2026-11-25T08:30:00Z"));
        when(row.getEventType()).thenReturn("ORDER_PAID");
        when(row.getStatus()).thenReturn("PROCESSED");
        when(access.requireRead(tenant)).thenReturn(Mono.empty());

        PublisherProbe<EventRow> probe =
            PublisherProbe.of(Flux.just(row));
        when(repository.findRecent(tenant, day))
            .thenReturn(probe.flux());

        EventService service = new EventService(repository, access);
        Flux<EventSummary> publisher = service.recent(tenant, day);
        probe.assertWasNotSubscribed();

        StepVerifier.create(publisher)
            .assertNext(dto -> assertEquals(id, dto.eventId()))
            .verifyComplete();

        probe.assertWasSubscribed();
        verify(access).requireRead(tenant);
        verify(repository).findRecent(tenant, day);
    }
}
~~~

This test verifies **service-level composition, lazy subscription, and mapping**. It **does not prove real Cassandra is non-blocking**, because the repository is mocked and the probe emits in-memory data. That is why integration tests and blocking detection in the following sections are essential.

### Testing authorization blocks DB queries

Because the service uses `Flux.defer`, you can prove that when authorization denies access, the repository is never touched:

~~~java
when(access.requireRead(tenant))
    .thenReturn(Mono.error(
        new org.springframework.security.access.AccessDeniedException(
            "Access denied")));

StepVerifier.create(service.recent(tenant, day))
    .expectError(
        org.springframework.security.access.AccessDeniedException.class)
    .verify();

verifyNoInteractions(repository);
~~~

This snippet is **an addition for a new test case** where `tenant`, `day`, `repository`, `access`, and `service` are initialized beforehand; include the Spring Security dependency if using `AccessDeniedException`, or substitute an equivalent internal exception if Spring Security is absent.

## 20. WebTestClient: testing HTTP endpoints

`WebTestClient` tests WebFlux requests and responses without converting publishers into blocking lists in the controller.

~~~java
import static org.mockito.Mockito.*;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;

class EventControllerTest {
    @Test
    void returnsJsonFromReactiveService() {
        UUID tenant = UUID.randomUUID();
        LocalDate day = LocalDate.of(2026, 11, 25);
        UUID eventId = UUID.randomUUID();

        EventService service = mock(EventService.class);
        when(service.recent(tenant, day)).thenReturn(Flux.just(
            new EventSummary(
                eventId,
                Instant.parse("2026-11-25T08:30:00Z"),
                "ORDER_PAID",
                "PROCESSED"
            )));

        WebTestClient client = WebTestClient
            .bindToController(new EventController(service))
            .build();

        client.get()
            .uri("/v1/tenants/{tenantId}/events?day={day}",
                 tenant, day)
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$[0].eventId")
            .isEqualTo(eventId.toString());
    }
}
~~~

This tests **routing, argument binding, HTTP status, and JSON serialization** at the controller slice. `bindToController` does not load full security filters or real application configuration; add tests for **missing tokens, wrong-tenant tokens, driver errors, and latency** using a full application context.

If using `@WebFluxTest`, remember it is a **test slice**; custom Cassandra and security beans may not load unless explicitly wired. Check Spring Boot test dependencies for your project version.

## 21. BlockHound: catching hidden blocking calls

**BlockHound** is an optional tool that detects known blocking calls running on threads marked non-blocking. Standalone smoke test:

~~~java
import org.junit.jupiter.api.Test;
import reactor.blockhound.BlockHound;
import reactor.blockhound.BlockingOperationError;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingDetectionTest {
    @Test
    void catchesSleepOnNonBlockingScheduler() {
        // In a real test suite, install BlockHound once early.
        BlockHound.install();

        Mono<String> blocking = Mono.fromCallable(() -> {
            Thread.sleep(10); // Intentional to prove block detection.
            return "done";
        }).subscribeOn(Schedulers.parallel());

        StepVerifier.create(blocking)
            .expectError(BlockingOperationError.class)
            .verify();
    }
}
~~~

This example **intentionally puts `Thread.sleep` inside a test**, never production code. BlockHound must be initialized early and compatible with your JDK, Reactor, and agent instrumentation. Newer JDKs may require JVM flags or build-plugin configuration; if BlockHound cannot install, **never interpret skipped tests as proof of a non-blocking path**.

### What BlockHound does not replace

- Does not measure real Cassandra endpoint performance.
- Does not guarantee catching every blocking library, native call, or CPU-bound stall.
- Does not prove a query uses a valid partition key or replicas are healthy.
- Does not replace profiling, async thread dumps, runtime metrics, and load testing.

**Never use naive thread-name checks** like `Thread.currentThread().getName().contains("reactor")` to declare everything non-blocking. Reactor legitimately hops schedulers; what matters is detecting **actual blocking I/O** on non-blocking threads.

## 22. Integration testing against real Cassandra

After unit and controller tests, test the full path:

~~~text
WebTestClient / real HTTP
    -> WebFlux filters/security
    -> EventController
    -> EventService
    -> ReactiveCassandraRepository / Template
    -> Async Driver
    -> Cassandra test cluster
    -> Response
~~~

Use Testcontainers Cassandra or a managed test cluster. Procedure:

1. **Start the test cluster**, create keyspace/tables with exact CQL schema, and seed fixtures across multiple tenants/days.
2. Boot the app with WebFlux/reactive configuration pointing at the test cluster; verify local datacenter, credentials, and schema action.
3. Send requests from an authorized tenant; assert HTTP 200, JSON, clustering order, and zero cross-tenant leakage.
4. Send requests for an unauthorized tenant; assert 403 (or 404 policy) and **no wrong-partition queries**.
5. Exercise missing rows, connection errors, timeouts, slow replicas, and expired TTL data.
6. Inspect driver metrics, Netty event-loop latency, request concurrency, and thread dumps under rising load.
7. Test cancellations, timeouts, and retries, confirming zero `block()`/`get()` calls on the event loop.

**Mocking `Mono.just(...)` never replaces integration tests**. And even passing integration tests do not prove zero blocking under every production load pattern, network fault, huge payload, or auxiliary library.

### What should a real-environment test measure?

| Metric | Why it is needed |
| --- | --- |
| HTTP p50/p95/p99 latency | Exposes tail latency as concurrency grows |
| Event-loop execution delay/stall | Detects threads held too long |
| Cassandra driver in-flight requests | Reveals connection/host saturation |
| Driver request timeouts/unavailable/retries | Shows when the service is overloading the cluster |
| Active subscriptions and cancellations | Tracks abnormal client/API disconnects |
| BoundedElastic active/queued tasks | Reveals legacy blocking work spilling onto the scheduler |
| Partition counts, page sizes, row payloads | Keeps query cost and memory bounded |
| JVM heap, GC, CPU | Separates blocking I/O from CPU or allocation pressure |

Never log access tokens, sensitive cursors, or full personal data just to debug slow requests. Use controlled request IDs and tracing to correlate events.

## 23. Avoid drawing wrong conclusions during load tests

Suppose WebFlux holds strong throughput at 100 concurrent requests yet spikes latency at 5,000 requests. Root causes can include:

- **Hot partitions** in Cassandra; thousands of requests contending on the same replica set.
- **Driver throttling/queuing**; connections or max in-flight requests hitting limits.
- **Hidden blocking calls** in security, logging, or caching middleware missed by unit tests.
- **CPU-bound JSON serialization**, huge payloads, or `collectList()` heap bloat.
- **Tombstone scanning** from TTLs/deletes slowing down reads.
- **Unbounded fan-out** from `flatMap` across many days.
- **Retry storms** when Cassandra times out or a host fails.

Target fixes using measurements: optimize partition keys/buckets, projections, paging, concurrency caps, timeouts, caching, pooling, tracing, or replace blocking libraries. **Growing thread pools will not make a hot Cassandra partition disappear**; sprinkling `publishOn` will not speed up a slow query either.

## 24. Common anti-patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning `Mono.just(cassandraTemplate.selectOneById(...))` | Synchronous DB call executes before publisher assembly | Use `ReactiveCassandraTemplate` or a real async adapter |
| Calling `block()` in a controller | Blocks request thread, risks stalling event loop | Return the publisher to WebFlux |
| Calling `subscribe()` in a service | Side effects detach from HTTP lifecycle, losing error/cancel tracking | Chain with `flatMap`/`then` and return the publisher |
| Calling `Thread.sleep()` in `map` | Blocks signal-emitting thread | Use non-blocking timers or isolated scheduler for legacy code |
| Thinking infinite `Flux` reads are safe | Overloads heap, driver, network, and partitions | Bound queries, page sizes, concurrency, and cursors |
| Skipping security before repository calls | Risk of reading another tenant's data | Enforce reactive authorization before querying and bind properly |
| Using `onErrorResume(... Flux.empty())` for all errors | Disguises outages as empty data | Classify errors and return appropriate HTTP status codes |
| Retrying every database error | Amplifies outages; repeats non-idempotent writes | Filter predicates by error type and write semantics |
| `collectList()` on millions of rows | Buffers all rows in memory, blows heap | Pagination/streaming with row limits |
| Using sync `CassandraTemplate` despite reactive API | Wastes threads, limits scalability | Use `ReactiveCassandraTemplate` |
| Testing only `Flux.just(...)` and claiming non-blocking | Exercises no real driver path | `WebTestClient` + integration + BlockHound/metrics |
| Confusing `LIMIT` with page size | Cannot read past total limit even with paging state | Separate cursor/fetch-size contracts clearly |
| Using `@Transactional` expecting multi-table ACID | Cassandra CQL lacks general SQL transactions | Design LWT/idempotency/reconciliation when needed |

## 25. WebFlux + Reactive Cassandra deployment checklist

- [ ] Active HTTP runtime is genuinely WebFlux under the deployed configuration.
- [ ] Cassandra dependencies use the reactive starter and reactive repositories/templates.
- [ ] Entities and primary keys match CQL; queries supply complete partition keys.
- [ ] List endpoints use lean projections, row limits, tuned page sizes, and bounded date/bucket ranges.
- [ ] Controllers/services return `Mono`/`Flux` without calling `block()`, `join()`, or detached `subscribe()`.
- [ ] Authorization/tenant validation runs before queries using an authenticated principal.
- [ ] Zero synchronous `CassandraTemplate`, JDBC, `RestTemplate`, or blocking filesystem I/O on the event loop.
- [ ] Legacy blocking code is strictly isolated on `boundedElastic` with concurrency caps and timeouts.
- [ ] Backpressure/concurrency limits are configured, distinguishing driver paging from Reactive Streams demand.
- [ ] Error mapping, timeouts, and retries match read/write semantics.
- [ ] Cancellations and timeouts are never treated as rollbacks of Cassandra mutations.
- [ ] Services are tested with `StepVerifier`/`PublisherProbe` and controllers with `WebTestClient`.
- [ ] Denied authorization paths are tested to ensure zero DB queries and no cross-tenant access.
- [ ] Real Cassandra integration tests, blocking instrumentation, and metrics are verified.
- [ ] Monitoring tracks p95/p99, event-loop stalls, in-flight requests, retries, memory, and tombstones.

## 26. Self-check questions

**Question 1.** Does a controller returning `Flux<EventRow>` prove the entire API is non-blocking?

**Answer:** No. If services, security filters, or templates perform blocking I/O, the path still stalls the event loop. Verify the entire chain.

**Question 2.** Why shouldn't you call `subscribe()` directly inside a service?

**Answer:** WebFlux must manage the subscription tied to the HTTP lifecycle. Manual `subscribe()` forks a detached flow that breaks error propagation, cancellation/backpressure, and response coordination.

**Question 3.** What is the key difference between `ReactiveCassandraRepository` and `CassandraRepository`?

**Answer:** Reactive repositories return `Mono`/`Flux` publishers over asynchronous I/O paths; synchronous repositories execute calls returning values directly that can block the calling thread.

**Question 4.** Can wrapping `CassandraTemplate.selectOneById(...)` inside `Mono.just(...)` make it non-blocking?

**Answer:** No. The argument to `Mono.just(...)` evaluates eagerly before the publisher is formed. Use `ReactiveCassandraTemplate` or a genuine async adapter.

**Question 5.** Does `StepVerifier` with a mocked repository prove the Cassandra driver does not block?

**Answer:** No. It only tests publisher signals and composition in memory. Integration tests and blocking detection/metrics are needed to evaluate the driver and middleware.

**Question 6.** Does reactive backpressure mean `request(1)` fetches strictly one row over the network?

**Answer:** No. The driver fetches pages and buffers rows; signal demand does not map 1:1 to Cassandra network requests.

**Question 7.** When a client cancels or Reactor times out a write, can you conclude the mutation never reached Cassandra?

**Answer:** No. The coordinator or replicas may already have processed the request before the client stopped waiting. Retries require idempotency and reconciliation.

**Question 8.** What should you do when forced to use a blocking file or HTTP library?

**Answer:** Prefer replacing it with a non-blocking API; if impossible for now, isolate it inside `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` with strict concurrency limits and timeouts.

**Question 9.** Why does `LIMIT 100` in CQL not replace cursor pagination?

**Answer:** It caps total rows returned by that query, offering no way to continue to row 101. Cursors need continuation state/keys and query-scope validation.

**Question 10.** When a WebFlux API is slow, should you immediately increase event-loop threads?

**Answer:** Not by default. Measure blocking calls, driver saturation, hot partitions, payload size, CPU, GC, tombstones, fan-out, and retries first to fix the real bottleneck.

---

**Remember:** integrating **Spring WebFlux + reactive Spring Data Cassandra** means keeping **a non-blocking execution path from HTTP all the way to the async Cassandra driver**, not merely changing method signatures to `Mono` or `Flux`. Use `ReactiveCassandraRepository`/`ReactiveCassandraTemplate`, compose pipelines with Reactor operators, enforce tenant authorization before querying, bound partitions/paging/concurrency, never block the event loop, and never retry Cassandra mutations lacking idempotency. To verify rigorously, combine **`StepVerifier` for signals**, **`WebTestClient` for HTTP**, **BlockHound/profiling for blocking**, and **integration/load tests against real Cassandra**—no single test substitutes for end-to-end verification.
