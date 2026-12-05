# Subscription Cancellation and Limits on Cancelling In-Flight Operations

In **Spring Data Cassandra**, a reactive API returns `Mono<T>` or `Flux<T>` instead of blocking a thread until Cassandra responds. One benefit of Reactive Streams is that **the consumer can cancel the subscription** when data is no longer needed: a user closes a browser tab, a client disconnects, `take(20)` has collected enough items, or a request exceeds its deadline.

However, **cancelling a subscription does not mean cancelling a CQL operation already sent to Apache Cassandra**. Once the driver has put a query onto the network, the coordinator and replicas may continue processing it. Cancelling in Reactor stops delivering subsequent signals to the subscriber, avoids future fetches/prefetches, and frees certain client-side resources; it **is not** a rollback command, not transaction cancellation, and not a guarantee that the server immediately stops reading or writing.

This distinction matters deeply for multi-page queries, hot partitions, tombstone-heavy reads, and mutations like `INSERT`, `UPDATE`, or counter increments: a request may have already changed data even when the HTTP client is no longer waiting for the response.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_CASSANDRA** module. The module covers accessing Apache Cassandra with entity mapping, repositories, `CassandraTemplate`, and CQL; query-driven table design, partition keys, consistency, paging, and performance in distributed systems. Here we focus directly on **"Subscription Cancellation and Limits on Cancelling In-Flight Operations,"** distinguishing which layers can cancel, how to bound resources safely, and how to test realistic expectations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how `Subscription.cancel()` in Reactive Streams differs from request cancellation at HTTP, Java Driver, and Cassandra server layers.
2. Distinguish **before subscription**, **after subscription but before CQL dispatch**, **after CQL dispatch**, and **after the server applies a mutation**.
3. Use Reactor `doOnCancel`, `doFinally`, `take`, `timeout`, and `Flux.defer` with accurate semantics.
4. Spot when a publisher is **cold/lazy** versus when code accidentally triggers an **eager/hot** request prior to subscription.
5. Understand why `take(1)` or `next()` does not guarantee Cassandra read only one row or stopped query execution.
6. Understand the relationship between cancellation, **page size**, `AsyncResultSet.fetchNextPage()`, and backpressure.
7. Write Spring Data `ReactiveCassandraRepository` and WebFlux examples without manual `subscribe()` calls inside services or controllers.
8. Distinguish cancelling reads from cancelling writes; handle indeterminate outcomes, retries, and idempotency.
9. Bound requests via CQL access paths, `LIMIT`, page size, deadlines, rate limits, and concurrency budgets.
10. Build Reactor tests verifying **CANCEL signals**, while knowing the limits of tests when trying to prove the Cassandra server stopped.
11. Monitor cancellation, timeout, and in-flight request metrics without mistaking a signal for proof that server workload vanished.
12. Define an operational policy for downstream disconnects or consumers no longer needing results.

## 2. Running scenario: student activity feed

An application exposes an endpoint showing recent learning activities:

```http
GET /tenants/{tenantId}/students/{studentId}/activities
Accept: text/event-stream
```

A client opens the UI and subscribes to receive activity items. After receiving several events, the user navigates to another screen. The browser closes the connection. Spring WebFlux emits a **cancel** signal down the Reactive chain's subscription.

Assume keyspace `learning` already exists with this read table:

```sql
CREATE TABLE IF NOT EXISTS learning.activities_by_student (
    tenant_id uuid,
    student_id uuid,
    occurred_at timestamp,
    activity_id uuid,
    activity_type text,
    description text,
    PRIMARY KEY ((tenant_id, student_id), occurred_at, activity_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, activity_id ASC);
```

| Column | Role | Impact on streaming / cancellation |
| --- | --- | --- |
| `tenant_id` | Partition key 1 | Enforces tenant scope, locates partition |
| `student_id` | Partition key 2 | Cancelling stream A must never affect query B |
| `occurred_at` | Clustering 1 | Reads newest first within partition |
| `activity_id` | Clustering 2 | Disambiguates events sharing a timestamp |
| `activity_type` | Regular column | Display data |
| `description` | Regular column | Can bloat row size, affecting page size |

Valid query:

```sql
SELECT occurred_at, activity_id, activity_type, description
FROM learning.activities_by_student
WHERE tenant_id = ?
  AND student_id = ?;
```

The query supplies the **full partition key** and uses clustering order. If the product only needs the last seven days of activity, add a valid range predicate on `occurred_at`:

```sql
SELECT occurred_at, activity_id, activity_type, description
FROM learning.activities_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND occurred_at >= ?;
```

**Cancellation does not replace query-driven design.** If a query omits the partition key and uses `ALLOW FILTERING` to scan broadly, a user closing the page after 100 ms does not mean the server immediately halts the expensive read work.

### 2.1. Moments when the UI no longer needs data

Many triggers exist:

- The user navigates away or closes the tab.
- An SSE or HTTP streaming request drops.
- Search input changes and the UI discards the previous query's response.
- `take(10)` has received 10 elements.
- A `timeout(Duration.ofSeconds(2))` pipeline exceeds its window.
- A downstream service decides results are no longer needed.
- The application actively cancels subscriptions during shutdown or task replacement.

These situations can emit the same **cancel signal**, yet **do not necessarily have the same database impact**.

## 3. Four layers to distinguish: Subscriber, Reactor, Driver, Cassandra

```mermaid
flowchart LR
    U["Browser / HTTP client"] --> W["Spring WebFlux handler"]
    W --> R["Reactor Flux / Mono"]
    R --> D["Spring Data Reactive Cassandra / Java Driver"]
    D --> C["Cassandra coordinator"]
    C --> P["Replicas / SSTables"]
    U -. "Disconnects" .-> W
    W -. "cancel subscription" .-> R
    R -. "May stop demand/future fetches" .-> D
    D -. "No guarantee to stop dispatched CQL" .-> C
```

| Layer | Possible action | Must not be inferred |
| --- | --- | --- |
| Browser/HTTP | Client stops receiving responses | Server did not write data |
| WebFlux/Reactor | Subscription cancels; downstream stops receiving `onNext` | All async work has terminated |
| Spring Data/Driver | May stop emitting rows, cancel local future, or skip unneeded page fetches | Coordinator was definitely told "stop" and halted immediately |
| Cassandra coordinator/replicas | May have read, returned a response, or applied a mutation | HTTP cancellation rolled anything back |

**Key separation:** Reactive Streams defines a contract **between publisher and subscriber**. It does not define a rollback mechanism or query-kill protocol in Cassandra.

### 3.1. Which signals belong to Reactive Streams?

A subscription involves:

- `onSubscribe(subscription)`: subscriber receives the subscription handle.
- `request(n)`: requests up to `n` additional element signals via demand.
- `onNext(value)`: an element is emitted.
- `onComplete()`: publisher completes normally.
- `onError(error)`: publisher fails.
- `cancel()`: subscriber no longer wants data.

**Cancel is not a terminal `onComplete` signal sent to the subscriber.** It is a stop request flowing subscriber -> publisher. Code can observe it using Reactor hooks, yet must never treat cancel as "CQL write succeeded."

### 3.2. A signal is not proof the server stopped

A log entry:

```text
reactor.signal = CANCEL
queryId = student-activity-feed-v1
elapsed = 80 ms
```

only proves the pipeline observed cancellation. It **does not prove** the coordinator received a cancel message, does not measure SSTables scanned, and does not guarantee a mutation did not apply.

## 4. Query lifecycle and cancellation points

Divide a request into four phases.

### 4.1. Phase A: before subscription

When a publisher is built **lazy/cold**, no CQL is sent before subscription.

```text
Build Flux/Mono
  |
  +--> Not subscribed yet
          |
          +--> No Cassandra request from a lazy publisher
```

This is where the application controls cancellation most effectively: **never start unnecessary work**.

### 4.2. Phase B: subscribed, before dispatch

After subscription, the framework or driver may be preparing the query, binding statements, waiting on connection/concurrency limits, or scheduling. If cancellation arrives **before the CQL request is written to the wire**, the implementation can skip dispatch.

However, this phase has a race window: cancellation may land right as the driver sends the request. **Never claim** that cancelling before some Java log line proves CQL never left the process.

### 4.3. Phase C: CQL already sent

```mermaid
sequenceDiagram
    participant Client as HTTP client
    participant Web as WebFlux / Reactor
    participant Driver as Cassandra Java Driver
    participant Coord as Cassandra coordinator
    participant Replica as Cassandra replicas

    Client->>Web: Subscribe activity stream
    Web->>Driver: Execute CQL
    Driver->>Coord: Request dispatched
    Coord->>Replica: Read / reconcile data
    Client--xWeb: Disconnect
    Web-->>Driver: Downstream cancellation
    Note over Driver,Coord: No guarantee coordinator stops immediately
    Replica-->>Coord: May still finish read
    Coord-->>Driver: Response may still arrive
    Note over Web: Subscriber cancelled, no longer wants onNext
```

This is a conceptual model, not a claim that request cancellation always translates to a dedicated protocol message. Exact behavior depends on driver, version, transport, and race timing.

### 4.4. Phase D: mutation already applied

If CQL is an `UPDATE` or `INSERT` and replicas received the mutation, **cancelling the subscription does not undo the data**.

```text
T0: Service subscribes to a Cassandra write Mono.
T1: Driver sends UPDATE.
T2: Replicas may already apply UPDATE.
T3: HTTP client disconnects; Reactor cancels.
T4: Application never receives success result.

Never conclude:
  "T3 happened so UPDATE definitely did not execute."
```

This is the foundation for designing retries and idempotency on any write driven by reactive HTTP requests.

## 5. Cold publishers: never execute CQL before subscription

A common bug when bridging async Java Driver calls into Reactor is **starting the `CompletionStage` too early**.

### 5.1. Unintended eager example

```java
// executeAsync runs immediately when creating the stage.
CompletionStage<AsyncResultSet> stage =
    session.executeAsync(statement);

// Even if nobody subscribes to the Mono yet,
// the Cassandra request may already be dispatched.
Mono<AsyncResultSet> result =
    Mono.fromCompletionStage(stage);
```

`Mono.fromCompletionStage(stage)` cannot rewind an already started `stage` back to an unexecuted state. If the HTTP client aborts before subscription after the service already built the stage, database work still occurs.

### 5.2. Use defer to initiate requests upon subscription

```java
import reactor.core.publisher.Mono;

Mono<AsyncResultSet> result =
    Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(statement)));
```

Here `Flux.defer`/`Mono.defer` causes `executeAsync` to run **when a subscriber subscribes**.

Even so, once subscription triggers `executeAsync`, cancelling **does not undo** an already sent request.

### 5.3. Each subscription can trigger a new query

```java
Mono<AsyncResultSet> query = Mono.defer(() ->
    Mono.fromCompletionStage(session.executeAsync(statement)));

query.subscribe();  // Subscription A: query may be sent.
query.subscribe();  // Subscription B: query may be sent again.
```

This code only illustrates semantics; **manual `subscribe()` inside services is discouraged**. Cold publishers generally trigger a fresh execution per subscription.

If using `cache()`, `share()`, or converting to a hot publisher, the relationship between subscribers and database requests changes:

- One subscriber cancelling does not necessarily stop upstream if another subscriber remains active.
- Caches can hold results and resources longer than intended.
- Shared operators have complex lifecycles as HTTP clients come and go.

**Never use `cache()` as a trick to "prevent cancellation"** on mutations or sensitive queries without defining lifetime, user/tenant scoping, and data-leak safeguards.

## 6. Observing cancellation in Reactor

Reactor provides appropriate hooks:

- `doOnCancel(...)`: callback when the subscription receives cancel.
- `doFinally(signalType -> ...)`: callback when the chain at **that position in the pipeline** ends with `COMPLETE`, `ERROR`, or `CANCEL`.
- `doOnError(...)`: callback when an error passes through.
- `doOnComplete(...)`: callback when the source completes normally.

### 6.1. Metrics recording example

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<ActivityDto> events = repository
    .findForStudent(tenantId, studentId)
    .map(this::toDto)
    .doOnCancel(() ->
        metrics.increment("activity.stream.cancelled"))
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            metrics.increment("activity.stream.final.cancel");
        } else if (signal == SignalType.ON_ERROR) {
            metrics.increment("activity.stream.final.error");
        } else if (signal == SignalType.ON_COMPLETE) {
            metrics.increment("activity.stream.final.complete");
        }
    });
```

This lives inside a service class where `repository`, `metrics`, `toDto`, and parameters are defined. In production, use metric names/tags with bounded cardinality—never put student/tenant UUIDs into unbounded labels.

### 6.2. Position of doFinally changes the observed signal

```java
Flux<ActivityDto> source = repository
    .findForStudent(tenantId, studentId)
    .doFinally(signal ->
        record("upstream", signal));

Flux<ActivityDto> firstTen = source
    .take(10)
    .doFinally(signal ->
        record("downstream", signal));
```

When `take(10)` collects enough elements:

- **Upstream** sees `CANCEL` because `take` refuses the 11th item.
- **Downstream after `take`** sees `ON_COMPLETE`, because `take` completed normally after emitting 10 items.

Therefore, **never read a `doFinally(ON_COMPLETE)` counter at the end of a pipeline and conclude Cassandra read the entire query**. An intermediate operator may have actively cancelled upstream once its condition was met.

### 6.3. Never put business logic inside doOnCancel

```java
// Anti-pattern: cancellation does not prove the Cassandra write failed.
.doOnCancel(() -> refundPayment(orderId))
```

A cancellation callback lacks sufficient information to perform business-impacting compensations. If a Cassandra write may have applied or is still running, check source-of-truth state and run an explicit workflow; Reactor callbacks should only perform local cleanup and observability.

## 7. take, next, timeout, and switchMap can cancel upstream

### 7.1. take(n)

```java
Flux<ActivityDto> firstTen = repository
    .findForStudent(tenantId, studentId)
    .take(10);
```

`take(10)` only needs 10 items to complete downstream, so it cancels the upstream subscription once satisfied.

However:

- The driver/Cassandra may already have fetched a **page larger than 10 rows**.
- In-flight CQL requests or page fetches are not guaranteed to stop immediately.
- Remaining un-emitted rows in the page do not mean the server did not read them.
- If the query still uses `ALLOW FILTERING`, `take(10)` does not make scanning/filtering free.

### 7.2. next()

```java
Mono<ActivityDto> first = repository
    .findForStudent(tenantId, studentId)
    .map(this::toDto)
    .next();
```

`next()` takes the first element and discards the rest of the stream. For "fetch a single record" queries, **design CQL/primary keys and server-side `LIMIT 1`** when appropriate rather than running a broad query and relying on `next()` as a default optimization.

### 7.3. timeout

```java
import java.time.Duration;

Flux<ActivityDto> bounded = repository
    .findForStudent(tenantId, studentId)
    .map(this::toDto)
    .timeout(Duration.ofSeconds(3));
```

`timeout` triggers a Reactor timeout error if the source fails to emit within the configured window per operator semantics. It **cancels the upstream subscription**; downstream receives an error, not a database guarantee that nothing executed.

Pair this with proper **driver request timeouts** and **HTTP/API deadlines**. `Flux.timeout` alone does not prove in-flight CQL stopped on the coordinator.

### 7.4. switchMap for new searches

When a user updates filters, `switchMap` drops the previous query's subscription:

```java
Flux<SearchResult> results = searchTerms
    .switchMap(term ->
        searchRepository.find(term));
```

This illustrates a Reactor pattern assuming `searchTerms` and `searchRepository` are defined. The old query may keep running server-side even after downstream switches to the new term.

With Cassandra, supporting arbitrary search still demands **proper access paths**: `switchMap` only orchestrates streams; it does not create indexes or a full-text search engine.

### 7.5. takeUntil and takeWhile

Predicate-based limiting operators also cancel upstream when their condition hits. However, **stopping item emission** does not create a snapshot or a token to resume from an arbitrary position. For multi-request HTTP pagination, use proper paging state/cursors rather than inferring continuation from received item counts.

## 8. WebFlux: what happens when a user closes the connection?

A WebFlux handler returns the publisher directly so the framework manages the subscription.

DTO and repository read path example:

```java
import java.time.Instant;
import java.util.UUID;

public record ActivityDto(
        UUID activityId,
        Instant occurredAt,
        String type,
        String description) {
}
```

The entity and primary key for `activities_by_student` must match the CQL schema, e.g., `ActivityByStudent` and `StudentActivityKey`.

### 8.1. Reactive repository

```java
import java.util.UUID;
import reactor.core.publisher.Flux;

import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ActivityRepository
        extends ReactiveCassandraRepository<
            ActivityByStudent, StudentActivityKey> {

    @Query("""
        SELECT * FROM learning.activities_by_student
        WHERE tenant_id = ?0 AND student_id = ?1
        """)
    Flux<ActivityByStudent> findForStudent(
        UUID tenantId, UUID studentId);
}
```

`@Query` specifies the full partition key. `ReactiveCassandraRepository` supports reactive queries according to your Spring Data Cassandra version; verify package names, DTO mappings, and configuration against your real BOM.

### 8.2. Handler streaming Server-Sent Events

```java
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

@RestController
@RequestMapping("/tenants/{tenantId}/students/{studentId}")
public class ActivityController {

    private final ActivityRepository repository;

    public ActivityController(ActivityRepository repository) {
        this.repository = repository;
    }

    @GetMapping(
        value = "/activities/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<ServerSentEvent<ActivityDto>> stream(
            @PathVariable UUID tenantId,
            @PathVariable UUID studentId) {

        return repository.findForStudent(tenantId, studentId)
            .map(this::toDto)
            .map(dto -> ServerSentEvent.builder(dto).build())
            .doFinally(signal -> {
                if (signal == SignalType.CANCEL) {
                    // Safely record metrics/logs: stream was cancelled.
                }
            });
    }

    private ActivityDto toDto(ActivityByStudent row) {
        return new ActivityDto(
            row.getKey().getActivityId(),
            row.getKey().getOccurredAt(),
            row.getActivityType(),
            row.getDescription()
        );
    }
}
```

This assumes the entity and key expose the matching getters. Production code must add tenant/student **authorization**, row/time bounds, timeouts, and rate limiting. Do not treat this controller snippet as a fully secured API.

When the HTTP client disconnects, WebFlux cancels the associated subscription. Still:

- A CQL page may already have been fetched.
- Network responses may still be processed by the driver.
- There is no guarantee the coordinator halts immediately.
- `doFinally(CANCEL)` is a metric signal, not a database acknowledgment.

### 8.3. Never manually subscribe inside a controller

Wrong:

```java
@GetMapping("/bad")
public Mono<Void> bad() {
    repository.findAll()
        .subscribe(row -> sendSomewhere(row));

    return Mono.empty();
}
```

This anti-pattern skips scoping/authorization and creates a subscription **detached from the HTTP request**. If the client disconnects, the framework holds no reference to that manual `subscribe()` to cancel it cleanly, and errors cannot return to the caller properly.

Right direction: **return the publisher or compose it into the returned publisher** with `flatMap`/`then`; never call `subscribe()` inside a request handler unless deliberately managing an independent background task with explicit ownership.

## 9. Cancellation with async Java Driver and CompletableFuture

Java Driver 4.x exposes:

```java
CompletionStage<AsyncResultSet> stage =
    session.executeAsync(boundStatement);
```

Adaptable into Reactor:

```java
Mono<AsyncResultSet> mono =
    Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(boundStatement)));
```

Some Reactor adapters attempt to propagate cancellation to the future/`CompletableFuture` when the stage supports it. However, **`CompletableFuture.cancel(...)` is not a protocol to kill a Cassandra query**.

### 9.1. What is guaranteed locally

On cancel:

- The subscriber no longer wants results.
- Reactor stops emitting further signals to that subscriber.
- The driver/adapter may mark the local future cancelled or ignore callbacks.
- If the next page has not yet been requested, the implementation can skip calling `fetchNextPage()`.

### 9.2. What is not promised

No promise that:

- Already-sent CQL will roll back.
- The Cassandra coordinator/replicas stopped reading or writing.
- Already-consumed network bandwidth is reclaimed.
- Every query timeout turns into `CancellationException`.
- Zero server CPU/I/O happens after client cancellation.
- Cancelling implies a write definitely failed.

Exact future cancellation behavior depends on driver and Reactor versions. **Never rely on an exception type to decide whether retrying a mutation is safe.**

### 9.3. Watch out for race conditions

```text
T0: executeAsync is called
T1: request is enqueued
T2: downstream cancels
T3: driver sends or already sent request
T4: server processes
```

The relative order of T2 and T3 can flip between runs even with identical Java code. A simple test cannot prove a guarantee that "cancelling before response means the server did nothing."

## 10. Cancellation and result pages

Cassandra returns results across pages. Java Driver 4.x provides:

- `executeAsync(...)` for the first page.
- `AsyncResultSet.currentPage()` for rows currently present.
- `AsyncResultSet.hasMorePages()`.
- `AsyncResultSet.fetchNextPage()` for the next page.

This enables **pragmatic cancellation handling**: if downstream stops before needing page 2, the application can **skip calling `fetchNextPage`**.

### 10.1. Paging diagram

```mermaid
sequenceDiagram
    participant Down as Downstream consumer
    participant Pub as Reactive adapter
    participant Driver as Java Driver
    participant Cas as Cassandra

    Down->>Pub: subscribe + request(n)
    Pub->>Driver: executeAsync()
    Driver->>Cas: Fetch page 1
    Cas-->>Driver: Page 1 rows
    Driver-->>Pub: AsyncResultSet #1
    Pub-->>Down: onNext rows from currentPage()
    Down-->>Pub: cancel()
    Note over Pub,Driver: Can skip fetchNextPage()
    Note over Driver,Cas: Page 1 was already processed/sent
```

At cancellation time, real load reduction comes mainly from **not issuing subsequent page requests**, not pretending page 1 never happened.

### 10.2. Adapter from AsyncResultSet to Flux

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class CassandraRowStream {

    private final CqlSession session;

    public CassandraRowStream(CqlSession session) {
        this.session = session;
    }

    public Flux<Row> read(BoundStatement statement) {
        return Flux.defer(() ->
            Mono.fromCompletionStage(
                session.executeAsync(statement))
            .flatMapMany(this::readPage));
    }

    private Flux<Row> readPage(AsyncResultSet page) {
        return Flux.fromIterable(page.currentPage())
            .concatWith(Flux.defer(() ->
                page.hasMorePages()
                    ? Mono.fromCompletionStage(
                        page.fetchNextPage())
                      .flatMapMany(this::readPage)
                    : Flux.empty()));
    }
}
```

**Why does this example use `defer` twice?**

1. The outer `Flux.defer` ensures `executeAsync` runs on subscription, not eagerly.
2. `Flux.fromIterable(currentPage())` lets downstream consume **rows already fetched in this page**.
3. `concatWith` preserves order: finish the current page before continuing.
4. The continuation `Flux.defer` calls `fetchNextPage` only when downstream actually crosses the page boundary.
5. When `hasMorePages() == false`, the stream completes.

This is an **illustrative adapter**; it does not claim each Reactor `request(1)` makes Cassandra read only one row. The server still fetches a **page** containing many rows.

### 10.3. When take(10) triggers mid-page 1

Suppose page size is 100:

```text
Cassandra returned page 1: 100 rows.
Downstream: .take(10)
Subscriber receives 10 rows then cancels upstream.

Page 2 can be avoided.
You cannot conclude Cassandra read only 10 rows.
```

Thus **page size** and required row count are two separate budgets. When an endpoint only wants 10 rows, prefer `LIMIT 10` in the query if remaining rows will never be needed in follow-up requests.

### 10.4. Cancelling after fetchNextPage was already called

If page 2 is already in flight when downstream cancels:

- The adapter can stop forwarding rows to the subscriber.
- The `CompletionStage`/future can be cancelled locally.
- The Cassandra server may still finish page 2.
- Resource savings may materialize only from **page 3 onward**.

**Never map a "cancelled 5 queries" metric to an assumption of "saved the full cost of 5 queries."** Measure actual server-side read workload.

## 11. Paging state and resuming are not cancellation

A UI with a "Load more" button typically returns **paging state** after page 1 so the client can issue the next request. A normal HTTP request finishing **is not cancellation**.

```text
Request 1:
  executeAsync(query, pagingState=null)
  -> page 1 + nextPagingState
  -> HTTP 200

Request 2:
  executeAsync(same query, pagingState=page1.next)
  -> page 2 + nextPagingState
```

Unlike an SSE stream cancelled mid-flight, this is **intentional pagination**.

### 11.1. Never use cancellation as a cursor

`Subscription.cancel()` provides neither an offset nor a key telling how many rows reached the HTTP client. If a response drops after the client saw 7 out of 20 rows in a page, using a raw paging state pointing to the **next page** naively would skip the 13 undelivered rows.

To resume accurately item-by-item, design:

- An application cursor tracking intra-page buffer/offset;
- or keyset continuation on clustering keys with valid CQL ordering;
- or a workflow checkpoint tied to event IDs/sequences per business contract.

**Never treat arbitrary cancellation as "finished reading all pages."**

### 11.2. Query identity

Paging state is bound to:

- The exact CQL statement.
- Bind values and partition key.
- Time-range and filter predicates.
- Query version, projection, and ordering.
- Tenant/student context and API authorization.

A token from `studentId=A` must never resume a query for `studentId=B`. When downstream cancels and a client retries, re-validate permissions and cursor version rather than treating an old subscription like a suspended transaction.

### 11.3. No point-in-time snapshot

Multiple pages do not form an immutable snapshot. Inserts, updates, deletes, TTLs, and replica consistency can alter results between requests.

Cancelling mid-stream and restarting from the top also **does not reproduce the exact earlier point-in-time dataset**. If business rules demand audit snapshots, build a dedicated snapshot/version/event-ledger model.

## 12. Cancelling reads vs. cancelling writes differs drastically

### 12.1. Read queries

If cancellation arrives after `SELECT` was sent:

- Can reduce subsequent page fetches.
- Downstream avoids mapping/serializing further rows.
- Server may still complete reads, consistency reconciliation, and tombstone scans for the in-flight page.
- No mutation needs rollback, yet already-spent resources are not refunded.

### 12.2. Write queries

If cancellation arrives after `INSERT` or `UPDATE` was sent:

- The mutation may already have applied on one or more replicas.
- The client may never receive an acknowledgment.
- Naive retries can create duplicate event IDs/rows or repeat side effects.
- Cassandra consistency and replication follow their own rules, independent of browser lifecycles.

Example:

```java
Mono<AsyncResultSet> write = Mono.defer(() ->
    Mono.fromCompletionStage(
        session.executeAsync(insertStatement)));
```

If the browser cancels the subscription, **never** log "write failed and does not exist" solely from cancellation. Use outcome verification or reconciliation whenever outcomes are uncertain.

### 12.3. Idempotent writes based on stable keys

An enrollment should carry an `enrollment_id` generated **before sending the request**, kept identical across retries. Generating a fresh UUID on every timeout/cancel makes Cassandra insert a brand-new row.

Likewise, if CQL uses TTLs, re-sending can shift expiration semantics; with write timestamps, concurrent versions interact with LWW. **Idempotency is not just a framework annotation.**

### 12.4. Counter updates are a dangerous example

```sql
UPDATE learning.course_view_counters
SET views = views + 1
WHERE tenant_id = ?
  AND course_id = ?;
```

Counter increments are **not idempotent**. If the request reaches Cassandra, the client cancels/times out, and the client auto-retries, views can increment twice.

Never enable `onErrorRetry`, `retryWhen`, or automatic HTTP retries on counter increments without a strategy meeting your product's accuracy requirements. Even a `COUNTER BATCH` does not give exactly-once semantics.

## 13. timeout: which layer is cancelling?

An application can have multiple timeouts:

| Mechanism | Scope | Does not guarantee |
| --- | --- | --- |
| HTTP client timeout | Client stops waiting for response | Cassandra query never ran |
| Reverse proxy/gateway timeout | Client-server connection closes | Driver stopped the CQL |
| Reactor `timeout(Duration)` | Source missed signal deadline | Server aborted the request |
| Java Driver request timeout | Deadline at the driver request layer | Mutation did not apply |
| Cassandra server-side timeouts | Bounds server work/waiting per config | All replicas rolled back mutations |
| Business deadline | Overall SLA budget for an operation | Subtasks stop automatically unless budget propagates |

### 13.1. Timeout example with clear doFinally placement

```java
Flux<ActivityDto> upstream =
    repository.findForStudent(tenantId, studentId)
        .map(this::toDto)
        .doFinally(signal ->
            metrics.recordUpstreamSignal(signal));

Flux<ActivityDto> response =
    upstream.timeout(Duration.ofSeconds(2))
        .doOnError(TimeoutException.class,
            error -> metrics.increment("activity.timeout"));
```

Import `Duration` and `TimeoutException`. When `timeout` fires, the operator **cancels upstream** and emits `onError` downstream; thus the **upstream** `doFinally` hook observes `CANCEL`, while downstream observes the error.

Never equate `doFinally(CANCEL)` counts with server-side killed queries. They measure two different things.

### 13.2. A deadline must not trigger a retry storm

When many requests time out together, the code below is dangerous:

```java
// Anti-pattern: hot infinite retry while cluster is overloaded.
repository.findForStudent(tenantId, studentId)
    .timeout(Duration.ofMillis(100))
    .retry();
```

If Cassandra is slow, infinite retries pile on extra work, worsening backlogs and p99 latency.

Better policy:

- Set a small retry cap only where retries are genuinely safe.
- Use backoff with jitter and a concurrency cap.
- Never auto-retry non-idempotent writes.
- Monitor `pending requests` and Cassandra overload signals.
- Return a clear API error once the budget expires.
- Apply circuit breakers and load shedding per operational policy.

### 13.3. Cancellation and server-side timeouts complement each other

Cancellation saves work on **parts that have not started yet**. Driver/server timeouts bound work **already dispatched** via their own mechanisms. Paired with `LIMIT`, partition-key restrictions, page size, and concurrency controls, they form complementary defenses rather than substitutes.

## 14. Backpressure differs from cancellation

**Backpressure** lets downstream control how much data to receive at once. **Cancellation** signals that downstream no longer wants data at all.

```mermaid
flowchart TD
    D["Downstream subscriber"] -->|"request(10)"| P["Flux source"]
    P -->|"up to demanded onNext items"| D
    D -->|"next request(10)"| P
    D -.->|"cancel: no longer needed"| P
    P --> F["Driver/Database paging"]
    F --> C["Cassandra"]
```

Keep distinct:

- `request(1)` does not mean the Java Driver sends a CQL request reading only one row.
- Page size means driver/server already process multiple rows per page.
- `limitRate` shapes demand in Reactor without altering CQL `LIMIT`.
- `onBackpressureBuffer` can inflate memory if unbounded.
- `cancel` stops the subscription without guaranteeing cancellation of dispatched CQL.

### 14.1. A slow consumer

```text
Cassandra page fetch: 100 rows
Downstream HTTP: sends 10 rows/sec

If producer keeps fetching pages 2, 3, 4 ... eagerly:
  Buffers grow rapidly.

If producer fetches a new page only when the prior page is consumed:
  Memory and in-flight requests stay manageable.
```

With a `Flux` over the Java Driver, keep page continuation **lazy**; with reactive repositories, verify how your specific version handles paging and prefetching.

### 14.2. Avoid unbounded onBackpressureBuffer

```java
// Anti-pattern when upstream outpaces consumer for long periods.
Flux<ActivityDto> queued =
    source.onBackpressureBuffer();
```

Unbounded buffers pressure the heap. If buffering is needed, configure capacity, an overflow strategy, and evaluate whether dropping items is acceptable (for business events, silent drops are rarely acceptable).

### 14.3. Concurrent request counts

For a list of many students:

```java
Flux<ActivityDto> all = Flux.fromIterable(studentIds)
    .flatMap(id ->
        repository.findForStudent(tenantId, id)
                  .map(this::toDto),
        8
    );
```

`8` is an **illustrative** concurrency value—benchmark it. Never spawn a million in-flight queries just because they are reactive. Cancelling queries may not stop already-sent requests; frequently spawning and cancelling huge bursts still loads Cassandra.

## 15. Bound costs in CQL before thinking about cancel

Cancellation cannot substitute for fundamental controls:

1. **Full partition key** to avoid wide scans.
2. **Clustering restrictions** when only a time window is needed.
3. Valid **`LIMIT`** when only a capped row count is required.
4. Sensible **page size** aligned with row width and SLAs.
5. **Indexes/SAI** only when suited to server version, selectivity, and workload.
6. **Never rely on `ALLOW FILTERING`** on hot paths.
7. **Time buckets/sharding** if partitions grow too large or hot.
8. Multi-layer **request timeouts/deadlines**.
9. **Concurrency limits** by API, tenant, and query type.
10. **Observability** measuring real workload.

### 15.1. Why does LIMIT matter?

If an API only ever wants 20 activity items:

```sql
SELECT occurred_at, activity_id, activity_type
FROM learning.activities_by_student
WHERE tenant_id = ?
  AND student_id = ?
LIMIT 20;
```

CQL caps **total returned rows** before Reactor emits the first item. It acts as a query-side budget, unlike `.take(20)` alone in application code.

Still, `LIMIT 20` **does not guarantee Cassandra inspected only 20 cells or tombstones**. If a read traverses many deletion markers, the query can still be slow.

### 15.2. Page size and LIMIT are not the same

| Configuration | Meaning |
| --- | --- |
| `setPageSize(20)` | Target ~20 rows per fetch batch |
| CQL `LIMIT 20` | At most 20 live rows returned by the query |
| Reactor `take(20)` | Downstream wants at most 20 item signals |
| Reactor `timeout(2s)` | Stops waiting for signals per operator timeout |
| HTTP disconnect | Subscriber/client no longer wants the response |

An API can combine multiple layers simultaneously. Yet **none of them alone proves the server immediately stops all work on cancel**.

## 16. Operators that easily break the HTTP lifecycle link

### 16.1. Manual subscribe

```java
// Wrong when no independent lifecycle manager owns it.
void startRead() {
    repository.findForStudent(tenantId, studentId)
        .subscribe(this::publishEvent);
}
```

This subscription is detached from the caller. If the HTTP request finishes before the source completes, the framework cannot cancel or handle errors as intended.

### 16.2. cache, share, publish, replay

Multicasting/sharing operators let multiple subscribers share an upstream or cache items for late subscribers. When **one** subscriber cancels, upstream may keep running for remaining subscribers; that can be intentional.

For multi-tenant data, however, **cache keys and access checks** must be designed with extreme care. Never put a global `Flux.cache()` over student data queries without strict scoping, expiry, and access control.

### 16.3. Unbounded flatMap

`flatMap` spawns multiple inner subscriptions. Cancelling the outer stream cancels active inner subscriptions, yet Cassandra requests already dispatched by each inner may still be in flight.

Thus, in-flight request volume **prior to cancellation** can still be huge. Bounding concurrency upfront beats hoping cancellation cleans up overload later.

### 16.4. retryWhen and repeat

`retryWhen`/`repeat` create fresh subscriptions to the source. With a cold CQL publisher, each subscription can trigger a **new query execution**.

Never use infinite retries to "recover from cancellation." Cancellation normally means the caller no longer wants the result; retries belong to explicit error policies, not fighting downstream disconnections.

## 17. Reading long results: stop cleanly without blowing memory

A multi-page read pipeline typically needs:

- Row-by-row emission, never `collectList()` on the full stream.
- Lazy next-page fetching driven by real demand.
- Explicit error handling for page N failures.
- Row, page, and deadline caps.
- Checkpoints if resuming is required.
- Never using cancel as a checkpoint.

### 17.1. Item-bounded streaming pattern

```java
Flux<ActivityDto> limited = rowStream
    .read(boundStatement)
    .map(this::toDto)
    .take(500);
```

`take(500)` caps items delivered downstream, yet **is not enough** to guarantee Cassandra read at most 500 rows or halt in-flight page fetches. If you only ever need 500 rows from the server, add `LIMIT 500` in CQL along a valid access path.

### 17.2. Never collectList an unbounded query

```java
// Heap risk if a partition has millions of rows.
Mono<List<ActivityDto>> all =
    repository.findForStudent(tenantId, studentId)
              .map(this::toDto)
              .collectList();
```

Even if the request cancels after a while, the heap may already have accumulated huge amounts of data. For exports, use a **backpressure/checkpoint-capable async sink** instead of a list.

### 17.3. Cancellation when exporting externally

If each row is forwarded to Kafka or object storage, cancelling after page 3 can leave completed side effects behind:

```text
Page 1 -> sink succeeded
Page 2 -> sink succeeded
Page 3 -> sink partially written
Downstream cancels

Never treat the entire export as rolled back.
```

You need event IDs, checkpoints, idempotent sinks, or clear resume semantics from a defined boundary. Cassandra paging state does not create a transaction spanning Cassandra and external sinks.

## 18. Policy table: when cancelled, what to do?

| Situation | Reactive-layer behavior | Recommended application action |
| --- | --- | --- |
| Before subscription | Does not start query if cold | Use `defer` and inspect lifecycles |
| Client closes SSE | Cancels subscription | Record metric; skip further fetches when possible |
| `take(20)` reaches count | Cancels upstream | Use CQL `LIMIT 20` when business logic agrees |
| Reactor `timeout` | Cancels upstream, emits error downstream | Align with driver timeout; return proper HTTP status |
| Read page N in flight | Drops local results | Never claim server aborted immediately |
| Write in flight | Indeterminate outcome | Use stable event IDs and controlled reconciliation/retries |
| Counter increment | May already have incremented | Never blindly retry (non-idempotent) |
| Slow consumer | Low demand | Backpressure plus page and concurrency budgets |
| Multiple subscribers on `share`/`cache` | One cancel may leave upstream running | Govern cache/session/tenant scopes |
| Service shutdown | Disposes subscriptions, closes lifecycle resources | Bounded drain/await for critical writes |
| Hot partition query | Cancel may prevent future fetches | Fix partition/access path; measure p99 |
| Tombstone-heavy query | Client no longer wants rows | Cap query, fix retention/compaction, monitor |

## 19. Observing and accurately measuring cancellation impact

Never build a dashboard showing "cancelled 10,000 queries" and conclude you saved 10,000 CQL executions.

Metrics to correlate:

| Metric | What it tells you |
| --- | --- |
| Subscriptions started/cancelled/completed/errored | Reactor lifecycle breakdown |
| CQL requests dispatched | How many queries actually went out |
| In-flight requests after cancel | Requests still running in the driver |
| Pages fetched per subscription | Whether cancellation prevented future paging |
| Rows emitted vs. rows fetched | Gap between client demand and rows read |
| Driver request latency p95/p99 | Whether Cassandra requests actually got lighter |
| Server read/write latency | True cluster workload |
| Tombstone scans, SSTables per read | Whether queries suffer read amplification |
| Timeout, Unavailable, overloaded errors | Whether the cluster is overloaded |
| Retry count | Whether cancellations/timeouts triggered extra retries |
| CPU, heap, network | Whether resource load actually dropped |
| Write discrepancies / reconciliation | Dispatched mutations with indeterminate outcomes |

### 19.1. Do not put tenant/student IDs into unbounded metric tags

Use a query ID like `activities-by-student-v1` and bounded-cardinality tags. Never use every student UUID as a Prometheus label; time-series count will explode uncontrollably.

### 19.2. Tracking cancellation timestamps

Record timestamps:

```text
subscriptionCreatedAt
queryDispatchedAt
cancelObservedAt
driverResponseAt (if received)
serverDuration / driverLatency (if measured)
```

Some timestamps will be absent if cancellation occurs early or metrics are unavailable. **Never fabricate server completion times** from the `doOnCancel` hook timestamp.

### 19.3. Controlled tracing

Cassandra tracing helps investigate expensive queries, yet tracing adds overhead. Use sampling in tests or carefully controlled production windows, especially when diagnosing tombstone-heavy reads.

Logging a query fingerprint, page number, statement type, latency, and error class is usually far more useful than logging raw CQL with PII-laden bind values.

## 20. Testing cancellation in Reactor: what should you prove?

A good test clearly scopes **expected behavior**:

1. When the subscriber cancels, `doOnCancel` receives the signal.
2. No further `onNext` items reach the cancelled subscriber.
3. An unsubscribed lazy publisher does not execute the query.
4. With a page-by-page adapter, cancelling before page 2 does not actively call `fetchNextPage`.
5. Timeout errors map to `onError` per contract.
6. Non-idempotent writes do not auto-retry.
7. The test **does not** claim the Cassandra server halted just because the cancel hook fired.

### 20.1. Unit testing doOnCancel with StepVerifier

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

class CancellationTest {

    @Test
    void cancellationInvokesHook() {
        AtomicBoolean wasCancelled = new AtomicBoolean();

        TestPublisher<String> publisher =
            TestPublisher.create();

        Flux<String> stream = publisher.flux()
            .doOnCancel(() -> wasCancelled.set(true));

        StepVerifier.create(stream, 1)
            .then(() -> publisher.next("first"))
            .expectNext("first")
            .thenCancel()
            .verify();

        assertThat(wasCancelled).isTrue();
    }
}
```

This test proves **Reactor signal handling**, not that Cassandra received a query-kill command.

### 20.2. Testing laziness with Mono.defer

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicInteger executions = new AtomicInteger();

Mono<String> lazyQuery = Mono.defer(() -> {
    executions.incrementAndGet();
    return Mono.just("ok");
});

assertThat(executions.get()).isZero();

StepVerifier.create(lazyQuery)
    .expectNext("ok")
    .verifyComplete();

assertThat(executions.get()).isEqualTo(1);
```

This is a test body inside a suitable class requiring no `CqlSession`. It proves `defer` postpones source creation until subscription. With a real driver, also verify whether calling `executeAsync` inside `defer` dispatches onto the network as expected.

### 20.3. Testing doFinally placement around take

```java
import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

AtomicReference<SignalType> upstream =
    new AtomicReference<>();

AtomicReference<SignalType> downstream =
    new AtomicReference<>();

Flux<Integer> source = Flux.range(1, 100)
    .doFinally(upstream::set)
    .take(3)
    .doFinally(downstream::set);

StepVerifier.create(source)
    .expectNext(1, 2, 3)
    .verifyComplete();

// Upstream cancels once take receives 3 items.
// Downstream completes normally.
// With doFinally, callback ordering can mean immediate
// state reads require synchronization/awaiting in tests.
```

This example can be extended with Awaitility or bounded waiting before asserting on `AtomicReference`. **Key lesson:** hooks on opposite sides of `take` observe different signals.

## 21. Integration testing against real Cassandra

A mocked `Flux` test cannot validate CQL, partition keys, page size, paging state, replica behavior, or driver cancellation internals. You need **integration tests** against real Apache Cassandra, such as via Testcontainers.

### 21.1. Proper fixture setup

1. Create the `learning` keyspace.
2. Create `activities_by_student` via migration.
3. Seed 50–100 activities for the same `(tenantId, studentId)` with distinct `occurred_at` values.
4. Seed activities for other students and other tenants.
5. Use a small page size, such as 5 or 10, to force multiple pages.
6. Call the repository/adapter and verify rows match partition and clustering order.
7. Test `take(3)` delivers only 3 items to the subscriber.
8. Instrument the adapter to count `fetchNextPage` invocations.
9. When cancelling before needing the next page, verify **code does not eagerly fetch more pages**.
10. Test timeouts, mapper errors, and cancellation while page N is in flight.
11. Measure latency and in-flight requests, not just item counts.
12. Never infer server-side query termination from `doOnCancel` counts.

### 21.2. Testing bounded row emission

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import reactor.test.StepVerifier;

List<ActivityByStudent> emitted = repository
    .findForStudent(tenantId, studentId)
    .take(3)
    .collectList()
    .block(java.time.Duration.ofSeconds(10));

assertThat(emitted).hasSize(3);
```

This is a **test-thread example**: `block(Duration)` is acceptable in integration tests with a timeout, never inside production controllers or reactive event loops.

This test proves the subscriber received three rows (when the fixture has enough rows), **not that Cassandra read strictly three rows**. With a single-node Testcontainers instance, you cannot extrapolate cancellation impact across multi-node coordinators.

### 21.3. Testing HTTP disconnects with WebTestClient

Use `WebTestClient` to subscribe to the SSE endpoint and dispose/cancel the client stream, observing:

- `doFinally(CANCEL)` firing in the WebFlux pipeline.
- Zero additional rows arriving after the client stops.
- Page fetches after cancellation not climbing unboundedly.
- No spurious severe error logs merely because a client closed the connection.

Run with deadlines, finite fixtures, and instrumentation. **Never write tests assuming "the coordinator must stop reading within 100 ms,"** as no such contract exists.

### 21.4. Testing writes with indeterminate outcomes

For a mutation with a stable event ID:

1. Issue a write through a lazy publisher.
2. Simulate cancellation after dispatch and before response completion.
3. Verify the service does not assume the write did not occur.
4. Re-read by primary key or run reconciliation to confirm actual state.
5. Test retries reuse the exact same ID instead of generating a new one.
6. If testing counter increments, confirm the policy **never auto-retries**.
7. Never induce production network failures to test this.

**Limitation:** a simulated cancellation test does not guarantee every production timing race is reproduced. Your policy must hold even when cancellation leaves the final outcome unknowable.

## 22. Real-world scenarios and handling

### Scenario A: user navigates away while loading a feed

- Reactive API streams many activity rows.
- Browser closes the connection after a few dozen items.
- Reactor emits cancel.

**Approach:** never manually subscribe, enforce cursor/page budgets, skip unneeded fetches, and emit metrics. Never claim the server stopped querying immediately.

### Scenario B: autocomplete rapidly changes search terms

- UI emits multiple search terms.
- `switchMap` keeps only the newest term's results.
- Old queries may still have been dispatched.

**Approach:** debounce and distinct at UI/service layers, bound concurrency, and use valid access paths. Cancellation trims unused emissions but does not replace rate limiting.

### Scenario C: take(1) on a large partition

- Query spans millions of rows.
- Java code calls `Flux.next()`.
- Cassandra may still fetch the entire first page and suffer read amplification.

**Approach:** design clustering queries with `LIMIT 1`, supply the partition key, and avoid scans/filters.

### Scenario D: HTTP timeout while writing enrollment

- Client receives no ACK.
- Service may already have sent `INSERT`.
- Browser retries the request.

**Approach:** use a stable `enrollment_id`, idempotency, source-of-truth checks, and unknown-outcome handling. Never equate cancellation with rollback.

### Scenario E: updating view counters

- Increment `views + 1` was sent.
- HTTP disconnects.
- Framework auto-retries.

**Approach:** never blindly retry non-idempotent counter increments; consider event ledgers and dedup/reconciliation when accuracy matters.

### Scenario F: streaming data to a slow sink

- Sink processes 100 rows/s.
- Cassandra fetches very quickly.

**Approach:** backpressure, tuned page size, bounded in-flight requests, and fetching the next page only when the sink is ready. Cancellation only helps when downstream no longer wants data at all.

### Scenario G: tombstone-heavy dataset

- Even `LIMIT 20` takes several seconds.
- Client times out and cancels.
- Server may still finish processing the dispatched read.

**Approach:** inspect tombstone warnings/metrics; fix retention, partitioning, and compaction per workload. Never treat raising page size or adding `take` as a "cure."

### Scenario H: two subscribers share the same Flux

- Subscriber A cancels.
- Subscriber B keeps listening.
- Upstream may stay active.

**Approach:** define hot/cold publisher semantics, tenant isolation, and cache/share lifecycles. One cancellation does not necessarily stop shared resources.

## 23. Anti-patterns and troubleshooting

| Symptom | Common mistake | Fix |
| --- | --- | --- |
| User closes tab yet Cassandra still has load | CQL already sent; cancel is downstream only | Bound queries, pages, deadlines, and concurrency |
| `doFinally(CANCEL)` treated as rollback | Confusing signal metrics with DB outcomes | Separate signal metrics from write reconciliation |
| `take(10)` still fetches many rows | Server fetches by page | Lower page size or use CQL `LIMIT` |
| `next()` on a broad query | Stops downstream too late | Keyed CQL query with `LIMIT 1` |
| Query runs before subscribe | Eager `CompletionStage` creation | Wrap `executeAsync` inside `defer` |
| Service calls `subscribe()` and returns `Mono.empty` | Subscription detached from HTTP lifecycle | Return publisher and compose |
| Cancelling one subscriber doesn't stop upstream | `cache/share` or multiple subscribers | Define explicit sharing/cancel policy |
| `timeout` assumed to mean query died | Timeout is reactive-layer only | Add driver/server timeouts and metrics |
| Client retry after cancel creates duplicates | Missing stable event key | Idempotency and reconciliation |
| Counter increments twice | Retried non-idempotent increment | Never blindly retry; proper event pipeline |
| `onBackpressureBuffer()` spikes heap | Unbounded buffer | Bounded capacity and overflow strategy |
| `flatMap` launches thousands of queries | Unbounded concurrency | Bounded concurrency and rate limiting |
| Page 2 still fetched after cancel | Fetch already started/in-flight | Avoid unbounded prefetch; track request lifecycle |
| Empty page stops pagination | Confusing empty page with end | Check `hasMorePages`/continuation |
| Cutting HTTP mid-page resumes wrongly | Raw paging state lacks intra-page offset | Application cursor with offset or keyset |
| Thinking reactive scans faster | Non-blocking doesn't alter access path | Query-driven design and partition keys |
| Caching `Flux` leaks across tenants | Cache key/scope ignores permissions | Tenant/user scoping and TTLs |
| `StepVerifier` passes while server keeps working | Test only sees local signals | Distinguish unit tests from server metrics |
| `retryWhen` overloads cluster | Retry storm during timeouts | Backoff, caps, circuit breakers |
| Missing data when downstream cancels | Export already wrote partial side effects | Checkpoints and idempotent sinks |

### 23.1. Diagnostic workflow

1. Identify whether the request is a **READ** or **WRITE**.
2. Identify **when** CQL is built: at publisher assembly or on subscribe.
3. Check for manual `subscribe()`, `cache/share`, or eager stages.
4. Place `doOnCancel`/`doFinally` at the right spots to observe signals.
5. Count **dispatched** CQL requests, not just cancelled subscriptions.
6. Inspect page size, `LIMIT`, partition keys, and clustering restrictions.
7. Check in-flight requests, latency, warnings, and server-side metrics.
8. Identify whether timeouts occurred at HTTP, Reactor, driver, or Cassandra layers.
9. For writes, locate the event ID and real state before deciding to retry.
10. Reproduce with Reactor unit tests, then Cassandra integration tests.
11. Adjust concurrency/budgets and re-measure under realistic load.
12. Never promise stronger cancellation than the driver and server actually provide.

## 24. Practice exercises

Given table:

```sql
CREATE TABLE learning.messages_by_conversation (
    tenant_id uuid,
    conversation_id uuid,
    sent_at timestamp,
    message_id uuid,
    sender_id uuid,
    body text,
    PRIMARY KEY ((tenant_id, conversation_id), sent_at, message_id)
) WITH CLUSTERING ORDER BY (sent_at DESC, message_id ASC);
```

Service has a streaming endpoint:

```http
GET /tenants/{tenantId}/conversations/{conversationId}/messages/stream
Accept: text/event-stream
```

And an endpoint creating messages via CQL `INSERT`.

Answer:

1. What is the table's partition key?
2. Why is querying only `WHERE conversation_id = ?` insufficient?
3. When a client closes the SSE connection, which Reactive Streams signal typically fires?
4. Is `Subscription.cancel()` directly a Cassandra rollback command?
5. If a client cancels **before subscribing** to a publisher built with `Flux.defer`, has Cassandra necessarily been called?
6. If `session.executeAsync(...)` runs **before** `Mono.fromCompletionStage(...)`, why can subsequent cancellation rarely stop dispatch?
7. How does `doOnCancel` differ from `doOnComplete`?
8. Why can `doFinally` on opposite sides of `take(5)` observe different signals?
9. When `take(5)` collects enough items, did Cassandra definitely read only 5 rows?
10. How does CQL `LIMIT 5` differ from Reactor `take(5)`?
11. With a page size of 100, how much can `take(5)` reduce page 1's server work?
12. Why must `CompletableFuture.cancel` never be treated as a "server query kill"?
13. With `AsyncResultSet`, what work can cancelling before `fetchNextPage` save?
14. If page 2 is already in flight at cancel time, what can still happen?
15. How does `switchMap` improve search UX, and why can old queries still consume resources?
16. When `Flux.timeout` triggers, does downstream receive `onError` or `onComplete`?
17. Does a Reactor-layer timeout replace the driver request timeout?
18. Why does calling `subscribe()` in a controller complicate lifecycle management?
19. With `cache/share`, does one subscriber cancelling always stop the shared upstream?
20. Does backpressure `request(1)` mean Cassandra reads only one row?
21. Why can `collectList()` defeat the benefits of streaming?
22. When a client cancels after `INSERT` was sent, can you conclude the message does not exist?
23. If an HTTP retry generates a new `message_id`, what bug can occur?
24. Why is retrying a counter increment riskier than retrying an upsert with the same primary key?
25. If a response stops after 7 of 20 fetched rows, is raw paging state enough to resume cleanly from row 8?
26. Does cancellation establish a fixed snapshot across pages?
27. Which metrics separate local cancellation from real server workload?
28. What do `StepVerifier` tests prove, and what can they not prove?
29. Is a single-node Testcontainers instance enough to prove a multi-node coordinator stops immediately on cancel?
30. When a large tenant has a hot partition and many tombstones, is the priority raising `take` or fixing the data model?
31. Why cap concurrency upfront instead of hoping cancellation handles overload?
32. When exporting messages to a sink, does cancelling after page 3 roll back the first two exported pages?
33. Which policies prevent duplicate or lost events when an export resumes?
34. When should you use `ReactiveCassandraRepository` vs. the async driver directly?
35. Which security principles apply when caching/sharing streams by tenant?

**Hint:** `cancel()` is a subscription signal, not a transaction rollback or proof the coordinator halted CQL. `defer` avoids dispatching before subscription; `take`/`timeout` stop consumption while in-flight pages still incur cost. For reads, skip further page fetches when unneeded; for writes, use stable keys and reconciliation. Combine partition-key design, `LIMIT`, page size, rate limiting, driver timeouts, and server metrics.

## 25. Pre-deployment checklist

- [ ] CQL includes full partition key and valid clustering predicates.
- [ ] Reactive Streams cancellation is clearly distinguished from cancelling in-flight CQL.
- [ ] Publishers are built lazily when needed, without dispatching queries prior to subscription.
- [ ] No manual `subscribe()` in handlers/services when HTTP owns the lifecycle.
- [ ] `doOnCancel`/`doFinally` are placed accurately to measure signals.
- [ ] `doFinally(CANCEL)` is never treated as "write not applied" or "server stopped."
- [ ] Team understands `take`/`next` do not cap server-side row reads at exact counts.
- [ ] CQL `LIMIT` is used when business logic needs at most a fixed row count.
- [ ] Page size is tuned to row size, SLAs, and network conditions.
- [ ] Avoid prefetching excessive pages when downstream may cancel.
- [ ] Concurrency, rate limits, and budgets are enforced per request and tenant.
- [ ] Backpressure is not undermined by unbounded buffers.
- [ ] Never `collectList()` large unbounded queries.
- [ ] Timeouts are configured across Reactor, driver, and API with clear semantics.
- [ ] Non-idempotent writes and counter increments are never blindly retried.
- [ ] Mutations carry stable business IDs where idempotency is needed.
- [ ] Indeterminate outcomes after cancel/timeout have a defined handling policy.
- [ ] Cursors or checkpoints exist when exact resumption is required.
- [ ] Raw paging state is never misused as a mid-page offset.
- [ ] Cache/share behavior enforces tenant/user isolation and TTLs.
- [ ] Metric labels have low cardinality and never leak PII.
- [ ] Metrics track both subscriber cancellations and actually dispatched CQL requests.
- [ ] Monitoring covers p95/p99, tombstones, page counts, in-flight requests, and timeouts.
- [ ] `StepVerifier` unit tests cover cancellation and laziness.
- [ ] Real Cassandra integration tests exist while respecting single-node limits.
- [ ] HTTP streaming cancellation and page-N failure tests exist.
- [ ] Cancellation is never used as a substitute for missing access paths.
- [ ] Operational runbook covers client disconnects during writes.

## 26. Key takeaways

**Cancelling a subscription in Reactive Streams means the subscriber no longer wants signals.** Reactor can stop emitting `onNext`, avoid starting new work on lazy sources, and skip fetching unneeded pages. Yet once CQL has been sent by the Java Driver to Cassandra, **there is no general guarantee the coordinator stops immediately**, and cancellation never rolls back an applied mutation.

**Operators like `take`, `next`, `timeout`, and `switchMap` can cancel upstream, yet never replace query design.** Distinguish Reactor demand, rows per Cassandra page, CQL `LIMIT`, and in-flight work. For long streams, enforce backpressure, page sizes, and concurrency limits; for writes, enforce stable business IDs, idempotency, and reconciliation.

**CANCEL signals must be measured as application-layer events, never as proof the server aborted a query.** In Spring Data Cassandra, safety and performance still start with partition keys, clustering, consistency, paging, TTL/tombstones, and query cost. Pair cancellation with server/driver timeouts, observability, and integration tests to protect systems when downstream stops listening.

### References

- [Reactive Streams — Specification](https://www.reactive-streams.org/)
- [Project Reactor Reference — Reactive Programming](https://projectreactor.io/docs/core/release/reference/)
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Project Reactor — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Project Reactor Test — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html)
- [Spring Data Cassandra — Reactive CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/reactive-cassandra-template.html)
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/repositories.html)
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html)
- [Apache Cassandra Java Driver 4 — Paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Apache Cassandra Java Driver 4 — Async Programming](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/async/)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
