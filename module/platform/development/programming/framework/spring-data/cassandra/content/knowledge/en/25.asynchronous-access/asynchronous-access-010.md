# Bridging Between CompletableFuture and Reactor at Explicit Boundaries

In **Spring Data Cassandra** applications, one layer sometimes uses the **asynchronous Java Driver** with `CompletionStage`/`CompletableFuture`, while the HTTP or business layer uses **Project Reactor** with `Mono`/`Flux`. Another component may require returning `CompletableFuture` to stay compatible with non-Reactor Java libraries. You can convert between these types, yet **converting types does not automatically ensure a sound execution lifecycle**.

The crucial distinction is that **a `CompletableFuture` task has usually already started before being handed to the caller**, whereas **a Reactor publisher is normally a lazy execution recipe** triggered only upon subscription. Creating a future too early can execute CQL before request validation; subscribing multiple times can dispatch the same mutation multiple times; timing out and retrying without checking idempotency can double-increment a counter.

This lesson belongs to the **Asynchronous Access** chapter of the **SPRING_DATA_CASSANDRA** module. We will design **explicit conversion boundaries**, combining `CqlSession.executeAsync`, Spring Data reactive repositories/templates, `Mono.fromCompletionStage`, `Mono.toFuture`, asynchronous paging, error management, and testing. The goal is to uphold **partition key, consistency, paging, and performance control** principles even when APIs bridge between two async models.

## 1. When Does an Application Need Conversion?

A real-world architecture might look like:

~~~text
              WebFlux Controller
                 Mono / Flux
                     |
                     v
               Reactive Service
                     |
          +----------+----------+
          |                     |
          v                     v
  ReactiveCassandraRepository   Adapter to Java library
  ReactiveCassandraTemplate     CompletionStage / CompletableFuture
          |                     |
          +----------+----------+
                     |
                     v
              Cassandra cluster
~~~

Or a system has legacy Spring MVC/Java SDK components using `CompletableFuture`, while a newer internal service uses `ReactiveCassandraTemplate`.

The design principle is **converting once at the boundary between two API contracts**, rather than repeatedly flipping `Mono → Future → Mono` inside every method, which obscures subscriptions, cancellation, tracing, and Cassandra request counts.

| Layer | Natural Contract | Recommended Direction |
| --- | --- | --- |
| Java Driver 4.x async | `CompletionStage<AsyncResultSet>` | Convert to `Mono` in the adapter when services use Reactor |
| Spring Data Cassandra reactive | `Mono<T>`, `Flux<T>` | Keep Reactor throughout reactive services/controllers |
| Java libraries accepting only `CompletionStage<T>` | `CompletionStage<T>` | Convert from `Mono` via `toFuture()` at the boundary |
| Synchronous Spring Data Cassandra | Java values or `Optional<T>` | Never pretend it is non-blocking; use reactive APIs or isolate blocking |
| Multi-row batch/stream processing | `Flux<T>` or async pages | Design page counts, backpressure, and load bounds explicitly |

## 2. Differences Between CompletionStage, CompletableFuture, Mono, and Flux

| Type | Role | Key Characteristics to Remember |
| --- | --- | --- |
| `CompletionStage<T>` | Contract for an async result and continuation steps | May already be running; does not require a concrete `CompletableFuture` |
| `CompletableFuture<T>` | An implementation of `Future` and `CompletionStage` | Can complete, fail, or cancel; `get()/join()` are blocking |
| `Mono<T>` | Publisher of 0 or 1 value | Typically cold/lazy; empty completion is a valid state |
| `Flux<T>` | Publisher of 0..N values | Supports demand/backpressure along the pipeline |

**Two critical differences:**

1. `CompletionStage` is not a publisher with `request(n)`. Once a future is created, downstream Reactor **cannot throttle already-started DB requests** using backpressure.
2. `Mono.empty()` and `CompletableFuture.completedFuture(null)` can map to **the same empty completion signal** in Reactor. If business logic distinguishes *not found* from *succeeded with null*, use an explicit result type like `Optional<T>` or a record.

**Changing a return type does not turn a blocking call into non-blocking I/O.** `Mono.just(template.selectOne(...))` still executes the synchronous query before creating the publisher. We will see how to avoid that pitfall shortly.

## 3. Sample Data: Reading Events Within a Partition

Suppose an API fetches events for one tenant by day, newest first:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS activity_ks.events_by_tenant_day (
    tenant_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id DESC
);
~~~

This schema uses **partition key `(tenant_id, event_day)`** and clustering columns `event_time`, `event_id`. The example shows datacenter `dc1` with RF=3; real clusters must use appropriate topology/replication and manage schemas via migrations.

List queries should select only required columns:

~~~sql
SELECT event_time, event_id, event_type
FROM activity_ks.events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?;
~~~

Here the full partition key is present with no `ALLOW FILTERING`. **Switching from synchronous to asynchronous does not suddenly make a query missing a partition key efficient**. If a single day holds too many events, revisit smaller buckets, paging, projections, and partition sizing.

## 4. Async Java Driver Returns CompletionStage

Java Driver 4.x provides `CqlSession.executeAsync(...)` returning `CompletionStage<AsyncResultSet>`. Asynchronous execution does not mean callers spawn a dedicated thread per request.

~~~java
import java.time.LocalDate;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class EventDriverClient {
    private final CqlSession session;
    private final PreparedStatement query;

    public EventDriverClient(CqlSession session) {
        this.session = session;
        this.query = session.prepare("""
            SELECT event_time, event_id, event_type
            FROM activity_ks.events_by_tenant_day
            WHERE tenant_id = ? AND event_day = ?
            """);
    }

    public CompletionStage<AsyncResultSet> executeFirstPage(
            UUID tenantId, LocalDate day, int fetchSize) {
        if (fetchSize < 1 || fetchSize > 100) {
            throw new IllegalArgumentException("fetchSize out of range");
        }
        BoundStatement statement = query.bind(tenantId, day)
                .setPageSize(fetchSize);
        return session.executeAsync(statement);
    }
}
~~~

This method **starts dispatching the statement when called**, returning a stage that completes later. In practice, failures can occur **synchronously** (e.g., validation or type-binding errors) or **asynchronously** via a failed stage.

`AsyncResultSet` represents **the current page of data**, not necessarily all results. To read the next page, use `hasMorePages()` and `fetchNextPage()`; never assume one `executeAsync` returns every row in the partition.

## 5. Wrong Approach: Creating the Future Before Creating the Mono

The following converts types while losing laziness:

~~~java
CompletionStage<AsyncResultSet> started =
        eventClient.executeFirstPage(tenantId, day, 25);

Mono<AsyncResultSet> mono =
        Mono.fromCompletionStage(started);
~~~

On the first line, the Cassandra request already started **before any subscriber existed**. Inside a controller or service method, this can fire requests prematurely; wrapping the same stage in another Mono later will not fire a fresh request on re-subscribe, nor can it **defer** an already-dispatched request.

Another bug:

~~~java
Mono<CompletionStage<AsyncResultSet>> wrong =
        Mono.just(eventClient.executeFirstPage(tenantId, day, 25));
~~~

This emits the **stage object itself** as a value without awaiting `AsyncResultSet`; downstream must unwrap an extra async layer. `Mono.just(...)` also invokes the Cassandra call before the publisher is subscribed.

## 6. CompletionStage → Mono: Use a Supplier at the Boundary

Prefer the overload taking `Supplier<CompletionStage<T>>`:

~~~java
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> firstPage(
        UUID tenantId, LocalDate day, int fetchSize) {
    return Mono.fromCompletionStage(
        () -> eventClient.executeFirstPage(
            tenantId, day, fetchSize
        )
    );
}
~~~

On **Reactor versions supporting the supplier overload**, this keeps the driver call inside **subscription time**:

~~~text
Controller creates Mono
      |
      | (no executeAsync yet)
      v
Subscriber subscribes
      |
      v
Supplier invoked -> executeAsync(...)
      |
      v
Stage completes -> Mono onNext/onComplete
                or Mono onError
~~~

An explicit alternative:

~~~java
public Mono<AsyncResultSet> firstPageDeferred(
        UUID tenantId, LocalDate day, int fetchSize) {
    return Mono.defer(() ->
        Mono.fromCompletionStage(
            eventClient.executeFirstPage(
                tenantId, day, fetchSize
            )
        )
    );
}
~~~

`Mono.defer(...)` achieves the same goal: **creating a fresh stage per subscription**. Do not stack both defer layers for the same purpose.

### Each Subscription Can Send a Fresh CQL Request

~~~java
Mono<AsyncResultSet> page = firstPage(tenantId, day, 25);

page.subscribe();   // First Cassandra request
page.subscribe();   // Second Cassandra request
~~~

This is an important consequence of cold publishers. For **idempotent SELECTs**, multiple subscriptions merely spend extra I/O; for **counter increments or side-effecting INSERTs**, multiple subscriptions can trigger unwanted duplicate effects.

Never call `subscribe()` inside a service and also return the `Mono` for the controller to subscribe again. The controller/WebFlux runtime owns subscription control for an HTTP request.

## 7. From AsyncResultSet to a Single-Page Mono

Example DTO:

~~~java
import java.time.Instant;
import java.util.UUID;

public record EventSummary(
    UUID eventId,
    Instant eventTime,
    String eventType
) {}
~~~

Intentionally returning **only the first page**:

~~~java
import java.util.ArrayList;
import java.util.List;
import reactor.core.publisher.Mono;
import com.datastax.oss.driver.api.core.cql.Row;

public Mono<List<EventSummary>> listFirstPage(
        UUID tenantId, LocalDate day, int fetchSize) {

    return Mono.fromCompletionStage(() ->
        eventClient.executeFirstPage(tenantId, day, fetchSize)
    ).map(result -> {
        List<EventSummary> items = new ArrayList<>();
        for (Row row : result.currentPage()) {
            items.add(new EventSummary(
                row.getUuid("event_id"),
                row.getInstant("event_time"),
                row.getString("event_type")
            ));
        }
        return List.copyOf(items);
    });
}
~~~

This method fetches one page and **deliberately ignores subsequent pages**, as the name `listFirstPage` states in its contract. For public paginated APIs, return paging state/cursors too rather than letting clients believe all data was returned.

Mapping code executes during response processing; perform only lightweight transforms, **never running blocking I/O or CPU-heavy work** on driver callback/event-loop threads.

## 8. From CompletionStage<AsyncResultSet> to a Multi-Page Flux

If you need to process all rows (within **bounded scope**), chain pages using `fetchNextPage()`:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public Flux<EventSummary> streamEvents(
        UUID tenantId, LocalDate day, int fetchSize) {

    return Mono.fromCompletionStage(() ->
        eventClient.executeFirstPage(tenantId, day, fetchSize)
    )
    .expand(result ->
        result.hasMorePages()
            ? Mono.fromCompletionStage(result::fetchNextPage)
            : Mono.empty()
    )
    .concatMapIterable(AsyncResultSet::currentPage)
    .map(row -> new EventSummary(
        row.getUuid("event_id"),
        row.getInstant("event_time"),
        row.getString("event_type")
    ));
}
~~~

**Limitation of this example:** it traverses all pages if downstream keeps requesting items. `expand` illustrates page chaining; never use it directly to dump unbounded history to clients. For paginated APIs, **return one page per request alongside a protected continuation cursor**.

`Flux` supports publisher-level backpressure, yet **does not guarantee each downstream `request(1)` issues strictly one row-level Cassandra request**. The driver fetches in pages, buffers rows, and next-page requests depend on operators/prefetching. Measure memory, in-flight page fetches, and cap row/partition limits.

A pipeline with a business cap can apply `take(maxItems)`, though **`take()` does not replace bounding query/partition size or cancelling already-sent requests**.

## 9. Mono and Flux from Reactive Spring Data Cassandra

If you already have the **Spring Data reactive stack**, you usually do not need `CompletableFuture` at all just to talk to Cassandra:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra-reactive</artifactId>
</dependency>
~~~

Reactive repository:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import reactor.core.publisher.Mono;

public interface ReactiveEventRepository
        extends ReactiveCassandraRepository<EventRow, EventKey> {
}

public Mono<EventRow> findByFullKey(
        EventKey key, ReactiveEventRepository repository) {
    return repository.findById(key);
}
~~~

`EventKey` is a composite key class mapped to the primary key of `events_by_tenant_day`; `EventRow` is the corresponding entity. Align constructors/mapping with the real table using `@PrimaryKeyClass`, `@PrimaryKeyColumn`, and `@PrimaryKey` as covered in entity mapping lessons.

`ReactiveCassandraTemplate` likewise returns reactive publishers through its API:

~~~java
import org.springframework.data.cassandra.core.ReactiveCassandraTemplate;
import reactor.core.publisher.Mono;

public Mono<EventRow> load(
        ReactiveCassandraTemplate template, EventKey key) {
    return template.selectOneById(key, EventRow.class);
}
~~~

**Never convert `Mono` to a Future and back to `Mono`** between a repository and WebFlux controller. A pure Reactor chain preserves unified subscription, context, cancellation, and error propagation.

## 10. Reactor → CompletableFuture at Java Library Boundaries

When an external Java API **requires returning `CompletionStage` or `CompletableFuture`**, use `Mono.toFuture()`:

~~~java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.NoSuchElementException;
import reactor.core.publisher.Mono;

public CompletableFuture<EventRow> findAsFuture(
        EventKey key, ReactiveEventRepository repository) {

    return repository.findById(key)
        .switchIfEmpty(Mono.error(
            new NoSuchElementException("Event not found")
        ))
        .toFuture();
}
~~~

**Crucial detail:** `toFuture()` **subscribes immediately** to execute the publisher. It does not return a “lazy future” waiting for someone to subscribe; calling it triggers the reactive query toward completion.

If the upstream `Mono` emits a value, the future succeeds with that value. If upstream errors, the future fails. If upstream completes empty without `switchIfEmpty`, the future can complete with `null`, which easily confuses Java layers between success and not-found.

An API allowing optional results can return `CompletionStage<Optional<EventRow>>`:

~~~java
public CompletableFuture<Optional<EventRow>> findOptional(
        EventKey key, ReactiveEventRepository repository) {
    return repository.findById(key)
        .map(Optional::of)
        .defaultIfEmpty(Optional.empty())
        .toFuture();
}
~~~

Remember to import `java.util.Optional`. Using `Optional` makes the API contract explicitly separate “no row found” from query execution failures.

## 11. Flux → Future: Never Materialize Unboundedly

`Flux<T>` can emit many items, whereas `CompletableFuture<T>` carries **only one result**. Before converting, define the **single desired result**.

~~~java
// Want at most 25 events.
CompletableFuture<List<EventSummary>> pageFuture =
    eventFlux
        .take(25)
        .collectList()
        .toFuture();
~~~

Or take just the first element:

~~~java
CompletableFuture<EventSummary> firstFuture =
    eventFlux.next()
        .switchIfEmpty(Mono.error(
            new NoSuchElementException("No event found")
        ))
        .toFuture();
~~~

Never write `eventFlux.collectList().toFuture()` on an unbounded stream just to “convert Flux to a future”. That can retain huge row counts in heap and drain every Cassandra page. On infinite streams, the future may never complete.

**Result counts and stream termination** must be part of the conversion boundary's API contract.

## 12. Null Values, Mono.empty, and CompletionStage<Void>

A `Mono<T>` never emits `onNext(null)`; absence of a value is represented by **empty completion**. Conversely, `CompletableFuture<T>` can succeed with `null`:

~~~java
CompletableFuture<String> future =
    CompletableFuture.completedFuture(null);

Mono<String> publisher = Mono.fromCompletionStage(() -> future);
// Completes empty; does not emit a null String.
~~~

| State | Meaning to Define at Boundary |
| --- | --- |
| `Mono<EventRow>` emits an item | Record found |
| `Mono.empty()` | Not found, not a DB error |
| `Mono.error(ex)` | Failure requiring error response/logging |
| `CompletionStage<Optional<EventRow>>` | Presence/absence explicitly typed |
| `CompletionStage<Void>` | Care only about completion/failure |

Converting a write command to a completion-only signal:

~~~java
public Mono<Void> write(BoundStatement statement) {
    return Mono.fromCompletionStage(
        () -> session.executeAsync(statement)
    ).then();
}
~~~

`then()` discards `AsyncResultSet` after completion without **swallowing errors**. If you must check whether a conditional `IF` update applied, never call `then()` before inspecting `[applied]`.

Never use `onErrorResume(ex -> Mono.empty())` to turn every Cassandra failure into “no row”; that disguises timeouts and unavailable errors as missing data.

## 13. Propagating Errors Between Both Async Models

When a `CompletionStage` fails, Reactor emits `onError`:

~~~java
public Mono<EventRow> loadEvent(UUID id) {
    return Mono.fromCompletionStage(
        () -> legacyEventClient.loadAsync(id)
    ).switchIfEmpty(Mono.error(
        new NoSuchElementException("Event not found")
    ));
}
~~~

`legacyEventClient.loadAsync(id)` is a hypothetical API returning `CompletionStage<EventRow>`. A stage can fail with driver exceptions; across some Future boundaries, errors arrive wrapped in `CompletionException` or `ExecutionException`. Classify the real root cause rather than treating all errors identically.

The reverse direction:

~~~java
CompletableFuture<EventRow> future =
    reactiveRepository.findById(key)
        .switchIfEmpty(Mono.error(
            new NoSuchElementException("Event not found")
        ))
        .toFuture();
~~~

`Mono.error` fails the future instead of returning a bogus `EventRow`. If callers invoke `join()`/`get()`, they must handle the corresponding wrapper exceptions.

**Never call `join()` or `get()` inside a WebFlux event loop or Cassandra driver callback.** Both block threads and degrade request handling.

## 14. Cancellation Is Not a Cassandra Rollback

Reactor supports **cancel** signals—e.g., when an HTTP client disconnects or a pipeline receives enough items. `CompletableFuture` supports `cancel(...)`. Yet a Cassandra mutation may already have reached the coordinator before the client stopped waiting.

~~~text
HTTP client closes connection
       |
       v
Reactor subscriber cancels
       |
       v
Adapter stops caring about result
       |
       v
Cassandra request may continue executing on replicas
~~~

**There is no guarantee that cancelling a subscriber or future rolls back `INSERT/UPDATE/DELETE`.** For SELECTs, cancellation can skip subsequent page fetches, though already-dispatched requests may still consume resources. Cancellation propagation from Reactor to a future depends on overloads and implementations; supported Reactor versions provide `Mono.fromFuture(future, true)` to **suppress cancellation** toward the future, which is not a server-transaction control mechanism.

For critical writes, use **stable command IDs**, controlled retry policies, post-ambiguous status checks, and reconciliation. Specifically, counter increments **are non-idempotent** and easily double-count if clients retry after timeouts or cancellation.

## 15. Reactor Timeouts vs. Driver Timeouts

Example bounding observation time of one page:

~~~java
import java.time.Duration;

public Mono<List<EventSummary>> readWithTimeout(
        UUID tenantId, LocalDate day) {
    return listFirstPage(tenantId, day, 25)
        .timeout(Duration.ofSeconds(2));
}
~~~

Reactor's `timeout` bounds **how long the subscriber awaits signals**. It emits an error and cancels upstream, yet cannot prove the Cassandra query stopped. The driver also maintains its own request timeouts and retry policies.

| Layer | Role |
| --- | --- |
| HTTP deadline | Bounds client request duration |
| Reactor `timeout` | Bounds pipeline signal wait time |
| Java Driver timeout | Bounds Cassandra requests per driver config |
| Bounded concurrency | Caps in-flight requests |
| Retry deadline | Prevents runaway retry chains |

Thresholds must align with latency SLAs; two seconds is illustrative only. A query timed out in Reactor may still consume Cassandra resources, so monitor **in-flight requests**, overload, and fresh retries.

## 16. Retries Create Fresh Subscriptions: Idempotency Is Mandatory

With a supplier `Mono.fromCompletionStage(() -> executeAsync(...))`, `retryWhen(...)` re-subscribes and can **issue a new CQL request**. Only apply this pattern to **idempotent read queries**:

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

public Mono<List<EventSummary>> readRetryable(
        UUID tenantId, LocalDate day) {
    return listFirstPage(tenantId, day, 25)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientReadFailure));
}
~~~

`isTransientReadFailure(Throwable)` is an application-implemented predicate recognizing genuinely retryable errors. Never retry invalid CQL syntax, schema errors, or authorization failures.

**Never blindly copy retry patterns onto non-idempotent mutations**, such as:

~~~java
Mono.fromCompletionStage(() -> counterDao.addOneAsync(...))
    .retryWhen(Retry.backoff(3, Duration.ofMillis(100)));
~~~

If the first `+1` succeeded in Cassandra while its response dropped, the next attempt increments again. Apply the same scrutiny to list appends, LWTs, external side effects, and write timestamps/TTLs under concurrent writes.

Even for SELECTs, excessive retries amplify load on struggling clusters. Cap attempts, total deadlines, and apply backoff.

## 17. Blocking CassandraTemplate Does Not Become Non-Blocking by Wrapping in Mono

**Broken** example:

~~~java
public Mono<EventRow> wrong(EventKey key) {
    return Mono.just(
        blockingRepository.findById(key).orElseThrow()
    );
}
~~~

`findById` runs **before subscription**, blocking the calling thread—potentially a WebFlux event loop.

When forced to integrate a **blocking** API before migrating to reactive:

~~~java
import reactor.core.scheduler.Schedulers;

public Mono<EventRow> loadFromBlockingRepository(EventKey key) {
    return Mono.fromCallable(() ->
        blockingRepository.findById(key)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .flatMap(Mono::justOrEmpty);
}
~~~

Here the repository returns `Optional<EventRow>`; `boundedElastic` isolates blocking off the event loop using managed threads. **I/O remains blocking**, making this a transitional measure. Prefer `ReactiveCassandraRepository`/`ReactiveCassandraTemplate` or Java Driver async bridged at the adapter whenever possible.

Avoid `CompletableFuture.supplyAsync(blockingCall)` on the unmanaged common pool, `subscribeOn(Schedulers.parallel())` for blocking I/O, or calling `block()/join()` mid-pipeline in Reactor.

## 18. Reactor Context Does Not Follow CompletionStage Callbacks Automatically

Reactor carries **Context** per subscription, whereas Java `CompletionStage` may run callbacks on different threads. `ThreadLocal`, MDC, and security contexts are not guaranteed to survive without proper context propagation.

Example reading tenant from a **trusted post-authentication context** and passing it explicitly to the driver:

~~~java
public Mono<AsyncResultSet> readFromContext(LocalDate day) {
    return Mono.deferContextual(ctx -> {
        UUID tenantId = ctx.get("authenticatedTenantId");
        return Mono.fromCompletionStage(() ->
            eventClient.executeFirstPage(tenantId, day, 25)
        );
    });
}
~~~

Never accept a client-supplied tenant, stuff it into Context, and pretend that performs authorization. Likewise, never use a mutable singleton variable to “hold the current thread's requestId”.

For tracing/logging:

- Pass authorized tenant/correlation IDs into adapters as explicit parameters.
- Use official tracing and context-propagation support across Reactor/Future boundaries.
- Never assume `ThreadLocal.get()` inside `thenApply` reflects the original request.
- Log only necessary metadata, avoiding sensitive payloads and raw paging state.

## 19. Backpressure, Page Size, and Concurrency Are Three Distinct Things

| Mechanism | What It Controls |
| --- | --- |
| Reactor backpressure | Downstream demand signaled to publishers |
| Java Driver `setPageSize(n)` | Expected fetch chunk size per Cassandra round-trip |
| `flatMap(mapper, concurrency)` | Number of concurrent inner publishers/requests in a pipeline step |
| Rate limits / request deadlines | Total client-generated workload |
| Partition keys | Data placement and serving replicas |

Example reading across multiple tenants with **at most eight concurrently subscribed publishers**:

~~~java
Flux<List<EventSummary>> pages =
    Flux.fromIterable(authorizedTenantIds)
        .flatMap(tenantId ->
            listFirstPage(tenantId, selectedDay, 25),
            8
        );
~~~

Assume `authorizedTenantIds` and `selectedDay` are already authorized and scoped. `flatMap` does not guarantee input ordering in outputs; if order matters, consider `concatMap` or post-sorting.

**Never create thousands of Futures upfront and wrap them in Flux.** Requests already fired before backpressure could act. To regulate load, put `executeAsync` inside a supplier/defer and bound concurrency **where requests are created**.

Small page sizes do not replace partition/bucket design; supply full partition keys, narrow projections, time bounds, and cursors for paginated APIs instead of materializing everything.

## 20. Place Conversion Boundaries at Adapters, Not Every Method

Clean layering:

~~~text
WebFlux Controller      Mono<EventPage>
        |
Reactive Service        Mono<EventPage>
        |
EventReaderAdapter      Mono<AsyncResultSet>
        |  [Stage -> Mono exactly once]
EventDriverPort         CompletionStage<AsyncResultSet>
        |
Java Driver             Cassandra
~~~

Example:

~~~java
public interface EventDriverPort {
    CompletionStage<AsyncResultSet> loadPage(
        UUID tenantId, LocalDate day, int fetchSize);
}

public final class ReactorEventAdapter {
    private final EventDriverPort port;

    public ReactorEventAdapter(EventDriverPort port) {
        this.port = port;
    }

    public Mono<AsyncResultSet> loadPage(
            UUID tenantId, LocalDate day, int fetchSize) {
        return Mono.fromCompletionStage(() ->
            port.loadPage(tenantId, day, fetchSize)
        );
    }
}
~~~

Assume `CompletionStage`, `Mono`, `AsyncResultSet`, `UUID`, and `LocalDate` imports are included. The port knows nothing about Reactor, and the reactive service stays decoupled from driver future/executor mechanics.

If the entire path uses `ReactiveCassandraTemplate`, avoid converting through `CompletableFuture` in the middle. Conversely, non-Reactor Java libraries can accept `Mono.toFuture()` right at the SDK boundary.

## 21. Testing Laziness with StepVerifier

A crucial unit test: **no request starts before subscription**.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AsyncBoundaryTest {
    @Test
    void stageStartsOnlyOnSubscription() {
        AtomicInteger calls = new AtomicInteger();

        Mono<String> publisher = Mono.fromCompletionStage(() -> {
            calls.incrementAndGet();
            return CompletableFuture.completedFuture("ok");
        });

        assertEquals(0, calls.get());

        StepVerifier.create(publisher)
            .expectNext("ok")
            .verifyComplete();

        assertEquals(1, calls.get());
    }
}
~~~

If a future is created upfront and passed to `fromCompletionStage(future)`, `calls` increments **before** `StepVerifier`. Subscribing twice to the same cold Mono invokes the supplier twice; write separate tests to guard against duplicate mutations on shared pipelines.

### Testing Error Propagation

~~~java
@Test
void futureFailureBecomesMonoError() {
    CompletableFuture<String> failed = new CompletableFuture<>();
    failed.completeExceptionally(
        new IllegalStateException("Mock database failure")
    );

    StepVerifier.create(Mono.fromCompletionStage(() -> failed))
        .expectError(IllegalStateException.class)
        .verify();
}
~~~

This tests the bridge with a simulated failure. Against real Cassandra, exception classes may differ; check your driver/version translation behavior.

## 22. Testing Reactor → CompletableFuture

`toFuture()` **subscribes immediately**. Example:

~~~java
@Test
void toFutureTriggersSubscription() {
    AtomicInteger calls = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        calls.incrementAndGet();
        return Mono.just("ready");
    });

    assertEquals(0, calls.get());

    CompletableFuture<String> result = source.toFuture();

    assertEquals("ready", result.join());
    assertEquals(1, calls.get());
}
~~~

`join()` appears here only in a **test with an immediately completing `Mono.just`**. Never use it as a pattern to block futures on production event loops.

Additional scenarios to test:

- `Mono.empty()` and nullable/`Optional` contracts when creating futures.
- `Mono.error(...)` and Java callers receiving the exception.
- Cancelling the future from Java callers and checking how reactive subscriptions behave on your version.
- Whether two `toFuture()` calls on the same cold publisher trigger two subscriptions.
- Ensuring a `cache()`d publisher is never shared across tenants or requests with changing authorization/data.

## 23. Cassandra Integration Tests and Observability

With a version-matched Cassandra test cluster:

1. Seed more than one page of test data inside **a small partition**.
2. Verify the adapter does not invoke `executeAsync` before subscription (using a spy/mocked port).
3. Fetch only the first page; verify values and clustering order match CQL.
4. Use `fetchNextPage()` in a multi-page pipeline and verify all rows when **no concurrent writes/deletes occur**.
5. Switch tenant/day; never reuse paging state for different statements/bind values.
6. Simulate stage failures and assert `Mono.onError`.
7. Cancel a SELECT, monitor in-flight requests, and confirm awareness that cancellation does not always stop already-sent I/O.
8. Test bounded SELECT timeouts/retries and count supplier invocations.
9. Verify `flatMap(..., 8)` keeps application-level requests within expected bounds.
10. Test reactive repositories/templates with composite-key entities.
11. Test `Mono → CompletableFuture` across value, empty, error, and cancel cases.
12. For retryable mutations, use stable primary keys/command IDs and verify idempotency.

**Never benchmark by measuring how fast `executeAsync` returns a stage.** That mostly measures request initiation; real latency runs until the future/publisher completes.

| Metric | Key Question |
| --- | --- |
| Requests per subscription | Is Cassandra hit twice due to duplicate subscriptions? |
| Cassandra in-flight requests | Are futures created too eagerly or exceeding caps? |
| P50/P95/P99 read latency | Are hot partitions or overload occurring? |
| Page count / bytes / rows | Is Flux accidentally draining full history? |
| Subscriber timeouts/cancellations | Are clients disconnecting while queries keep running? |
| Driver timeouts/unavailable/retries | Which layer produced the timeout? |
| `boundedElastic` saturation | Is blocking I/O sneaking onto reactive hot paths? |
| Duplicate commands | Are retries causing duplicate writes or counter increments? |

## 24. Common Mistakes When Bridging Future and Reactor

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| `Mono.just(executeAsync(...))` | Starts eagerly; emits stage instead of result | `Mono.fromCompletionStage(() -> executeAsync(...))` |
| Creating Future first then wrapping in Mono | Loses laziness | Supplier overload or `Mono.defer` |
| `subscribe()` in service then returning Mono | Can trigger double execution | Return publisher to controller/framework |
| Calling `join()`/`block()` in WebFlux | Blocks event loop | Compose with `flatMap`/`then` |
| Unbounded `Flux.collectList().toFuture()` | Bloats heap and fetches too many pages | Enforce clear caps/cursors |
| Retrying counter updates with `retryWhen` | Double-counts after timeouts | Avoid blind retries; use ledger/reconciliation |
| Treating cancellation as rollback | Cassandra writes may still apply | Handle uncertain outcomes explicitly |
| Converting all errors to `Mono.empty()` | Masks DB failures | Separate empty from errors |
| `Mono.just(blockingRepository.findById(...))` | Runs blocking eagerly | Reactive API or `fromCallable` + `boundedElastic` |
| Assuming ThreadLocal/MDC follows Futures | Loses tenant/trace context | Context propagation or explicit parameters |
| Pre-creating thousands of Futures | Backpressure cannot stop already-sent requests | Defer creation and bound concurrency |
| Treating page size as total row cap | Query can still have subsequent pages | Explicit cursor/page contract or `fetchNextPage` |
| Unscoped `cache()` | Stale results or cross-user leakage | Key/tenant/TTL-scoped caching |
| Flipping Future ↔ Mono across many layers | Hard to track subscriptions/errors | Single adapter at boundary |

## 25. Pre-Production Checklist

- [ ] Every API boundary has a clear contract: `CompletionStage`, `CompletableFuture`, `Mono`, or `Flux`.
- [ ] Driver stages are created via supplier/`defer` whenever pipelines require lazy execution.
- [ ] Understood that `toFuture()` subscribes immediately and may start CQL requests.
- [ ] Never using `Mono.just` with blocking calls or side-effecting async calls.
- [ ] Zero `block()`/`join()` calls on WebFlux event loops or driver callbacks.
- [ ] Explicit rules defined for empty/null/Optional, errors, and cancellation.
- [ ] Reactor timeouts and driver timeouts fit within the request's overall budget.
- [ ] Retries depend on statement and business-command idempotency, never applied blindly.
- [ ] CQL prepared/bound cleanly and includes partition keys matching access patterns.
- [ ] Page size, narrow projections, row/partition limits, and cursors configured where needed.
- [ ] Bounded concurrency enforced when reading multiple partitions/tenants.
- [ ] No reliance on `ThreadLocal` across completion callbacks without propagation.
- [ ] `CqlSession`/prepared statements reused rather than created per request.
- [ ] Publishers never cached across tenants or requests lacking scoping/authorization.
- [ ] Bidirectional bridge tests cover subscription counts, cancellation, empty, and failure.
- [ ] Metrics track in-flight counts, p95/p99, page counts, timeouts, retries, and duplicate commands.

## 26. Exercises and Self-Check Questions

**Exercise A – Lazy Execution.** Build a `Mono<List<EventSummary>>` from `executeAsync` and use an `AtomicInteger` to prove CQL **does not start before subscription**. Subscribe twice to observe two supplier invocations.

**Exercise B – Reverse Conversion.** Create a Java SDK method returning `CompletionStage<Optional<EventRow>>` backed by `ReactiveEventRepository.findById`. Test found, not-found, and exception cases without `block()`.

**Exercise C – Paging.** Seed 120 events in one partition with fetch size 25. Compare an endpoint returning a single page/cursor against a `Flux` traversing multiple pages. Explain why their resource footprints differ.

**Exercise D – Retries.** Propose retry policies for a partition-keyed SELECT and a `+1` counter UPDATE. Explain why both cannot share the same default `retryWhen`.

**Exercise E – Bounded Concurrency.** Design a pipeline reading across 1,000 authorized tenants with max concurrency 8 and measure in-flight Cassandra requests.

### Self-Check

**Question 1.** Why does the supplier overload of `Mono.fromCompletionStage` preserve laziness?

**Answer:** The supplier runs only on subscription. Passing an already-created stage means the task started earlier.

**Question 2.** Does `Mono.toFuture()` wait for another subscriber?

**Answer:** No. It subscribes immediately to drive the future to completion.

**Question 3.** Can `Mono.empty()` automatically be treated as a “not found” exception?

**Answer:** No. Use `switchIfEmpty(Mono.error(...))` or an explicit `Optional.empty()` contract.

**Question 4.** Does cancelling a subscriber guarantee rolling back a Cassandra UPDATE?

**Answer:** No. The mutation may already have reached replicas; applications must handle uncertain outcomes.

**Question 5.** Why can `collectList().toFuture()` be dangerous?

**Answer:** It can materialize the entire Flux in memory and fetch many pages, even when an API only needs one page.

**Question 6.** Does `fromCallable(...).subscribeOn(boundedElastic())` make a blocking `CassandraTemplate` truly non-blocking?

**Answer:** No. It isolates blocking I/O off the event loop; the underlying I/O remains blocking.

**Question 7.** Why can retrying a supplier-backed Mono resend the CQL statement?

**Answer:** Retrying creates a fresh subscription; the supplier calls `executeAsync` again. Safety depends on idempotency.

**Question 8.** Why shouldn't you rely on `ThreadLocal` inside `CompletionStage.thenApply`?

**Answer:** Callbacks may run on a different thread; pass data explicitly or configure context propagation.

---

**Key Takeaway:** Both `CompletionStage`/`CompletableFuture` and Reactor `Mono`/`Flux` handle asynchrony, yet **differ in execution lifecycle**. Convert **Stage → Mono** with a supplier or `Mono.defer` when laziness is needed, convert **Mono → Future** via `toFuture()` right at the Java boundary, and avoid repeatedly flipping types across services. When accessing Cassandra, **cancellation is not rollback, backpressure cannot throttle an already-started Future, and retries can re-execute mutations**. Partition keys, paging, consistency, timeouts, idempotency, and concurrency limits must still match the workload.
