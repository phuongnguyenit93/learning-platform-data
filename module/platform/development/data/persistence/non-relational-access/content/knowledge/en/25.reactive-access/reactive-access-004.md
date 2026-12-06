# When Calls Actually Execute and the Risk of Multiple Subscriptions

## 1. One Write Command, Two Effects: What Happened?

Suppose a Java Order Service receives an `OrderPaid` event and persists a timeline entry to MongoDB using a reactive API. The developer wants to log the result, so they manually call `subscribe()`, and then return that same `Mono` to Spring WebFlux:

~~~java
// ANTI-PATTERN: never use in a real write handler.
Mono<OrderEvent> write = reactiveMongoTemplate.insert(event);
write.subscribe(saved -> log.info("Inserted {}", saved.getEventId()));
return write;
~~~

If the `write` source is a **cold publisher**, calling `subscribe()` in the handler creates **one subscription**; when WebFlux processes the response, the framework creates **another subscription**. Because each subscription can launch a new insert operation, the application may attempt to write **twice** even though the source code shows only one `insert(event)` call.

If there is a unique constraint on `eventId`, one write may succeed while the other receives a duplicate-key error. Without a stable identity, two records may be inserted. If the insert were instead a Redis counter increment, both subscriptions could **increment the counter twice** with no duplicate-key error to warn you.

**The problem is not that "Reactor is buggy"**, but the pipeline's execution contract: *when is the work description assembled, when is a consumer subscribed, and does each subscription re-trigger I/O?*

This lesson belongs to the **Asynchronous and Reactive** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores how Java applications access NoSQL across document, key–value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j, while evaluating drivers, queries, consistency, transactions, scaling, and error handling. Here the focus is on **execution timing and execution count** when using `Mono`, `Flux`, `CompletionStage`, or reactive drivers; never treat reactive as a transaction or exactly-once guarantee.

**After this lesson, you will be able to:**

- Distinguish **assembly**, **subscription**, **request/demand**, **I/O**, **emission**, and **terminal signals**.
- Identify **cold/hot sources**, along with the difference between Java `CompletableFuture` and Reactor `Mono.defer`.
- Explain why **each subscription can issue a DB operation** and why `retry`/`repeat` can also re-execute work.
- Avoid misplaced `subscribe()`, `block()`, `toFuture()`, or logging/metrics in a WebFlux service.
- Design reactive access to MongoDB, Redis, Neo4j, and async Cassandra bridges with proper lifecycles.
- Protect write operations using **stable identity, conditional writes, idempotency, transactions, and outbox**.
- Write tests with `StepVerifier`/virtual time to measure exact subscription counts, I/O attempts, and cancellation/retry consequences.

## 2. "Calling a Method" Can Mean Several Things

Consider these steps:

~~~mermaid
sequenceDiagram
    participant H as HTTP Handler
    participant P as Publisher Pipeline
    participant S as Subscriber / WebFlux
    participant D as NoSQL Driver
    H->>P: Assembly: build Mono/Flux
    Note over P: Usually no I/O yet for a cold source
    H-->>S: Return Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(Subscription)
    S->>P: request(n)
    P->>D: Execute DB operation per source/driver
    D-->>P: Result or error
    P-->>S: onNext(value) if present
    P-->>S: onComplete / onError
~~~

This is the **typical model** for a cold source. Exact packet-dispatch timing can depend on driver and demand: some publishers start work on subscribe, others wait for `request(n)`; some **eager/hot** sources can start before any subscriber arrives. Never infer exact execution order from the type name `Mono` or `Flux` alone.

### 2.1. Six Concepts to Keep Separate

| Phase / Concept | What Is Happening | Common Misconception |
|---|---|---|
| **Assembly** | Building/chaining operators: `map`, `flatMap`, `then`, `retry` | "Already executed the DB query" |
| **Subscription** | A subscriber attaches to a publisher, creating an execution chain | "Only one subscription per publisher object" |
| **Demand/`request(n)`** | Subscriber requests a count of signals/items | "Calling subscribe definitely fetched all rows" |
| **I/O** | Driver sends request / runs DB operation | "Every reactive source starts I/O at the same moment" |
| **Emission** | Emits `onNext` and terminal `onComplete`/`onError` | "`Mono<Void>` emits no value so it does nothing" |
| **Cancellation** | Downstream signals it no longer needs signals | "Database definitely rolled back or command never applied" |

### 2.2. `Mono` and `Flux` Do Not Inherently Contain Transactions

`Mono<T>` represents 0–1 values; `Flux<T>` represents 0–N values. They are **signal-stream abstractions**, not types proving the server committed or guaranteeing exactly-once behavior. `Mono<Void>` can execute a delete or write and **emit only `onComplete`**, so never skip subscribing just because it carries "no value."

### 2.3. A Java Method Can Execute Code Yet Return an Unexecuted Pipeline

~~~java
Mono<String> operation() {
    System.out.println("Method called"); // Runs immediately when method is invoked.
    return Mono.fromSupplier(() -> {
        System.out.println("Supplier invoked"); // Runs per subscription.
        return "done";
    });
}
~~~

When calling `Mono<String> p = operation();`, `Method called` prints **immediately**. Subscribing twice normally prints `Supplier invoked` **twice**. Thus "reactive does not run before subscribe" is accurate only for **work properly deferred inside a cold publisher**, not for arbitrary code executed at assembly time.

## 3. Cold Publishers: Each Subscription Runs the Source Again

A **cold publisher** creates a separate sequence of data/work **for each subscriber**. Subscribing twice to the same `Mono` object can invoke the supplier/driver twice.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger attempts = new AtomicInteger();
Mono<Integer> cold = Mono.fromSupplier(attempts::incrementAndGet);

cold.subscribe(v -> System.out.println("First = " + v));
cold.subscribe(v -> System.out.println("Second = " + v));

System.out.println("attempts = " + attempts.get());
// First = 1
// Second = 2
// attempts = 2
~~~

In the synchronous example above, `Mono.fromSupplier` invokes the supplier on every subscription with demand. This is **not Java memoization**.

### 3.1. Cold Does Not Mean "Fast" or "Zero-Cost"

If the supplier performs blocking I/O, every subscription can block a thread. If it calls a reactive driver, every subscription can trigger a DB operation, connection/session activity, or server cursor. "Lazy execution" changes only **timing**, not eliminating cost.

### 3.2. Cold Reads Are Usually Fine; Cold Writes Need Care

`findById` called twice may execute two DB reads and observe two states. For some use cases that is fine. However, `insert`, `INCR`, `CREATE relationship`, publishing messages, or sending email **must never be assumed safe to re-run**.

### 3.3. Developers Do Not Own the Sole Subscriber in Framework Apps

In Spring WebFlux, when a controller returns `Mono<ResponseEntity<?>>` or `Flux<T>`, the framework **consumes the publisher to build the HTTP response**. You usually **do not subscribe manually**. Calling `subscribe()` inside a service creates a **separate execution path** unmanaged by the framework unlike the returned pipeline.

## 4. Hot Publishers, Eager Values, and Sharing Results

A **hot source** can emit data without waiting for subscribers, or share a source across subscribers. Two subscribers may receive different slices, or replay a previously emitted value, depending on the source/operator.

~~~java
import reactor.core.publisher.Mono;

String captured = expensiveValue();
Mono<String> eagerValue = Mono.just(captured);

eagerValue.subscribe(System.out::println);
eagerValue.subscribe(System.out::println);
~~~

`expensiveValue()` runs **before `Mono.just` is created**, because Java must evaluate method arguments. `Mono.just` only retains/replays the **already computed value**, rather than re-running `expensiveValue()` per subscriber.

**Contrast:**

~~~java
Mono<String> lazyValue = Mono.fromSupplier(
    () -> expensiveValue()
);
~~~

Now `expensiveValue()` is called **on every subscribe**, not at assembly time. If `expensiveValue()` has side effects, the second approach **does not guarantee calling it only once**. It merely defers the side effect until subscription time.

### 4.1. Hot/Cold Is Not a Fixed Label per Return Type

Never say "every `Mono` is cold" or "every `Flux` is hot." `Mono.just` eagerly captures, `Mono.defer` is a cold factory, `Mono.cache` memoizes signals, `Flux.share` multicasts within its lifecycle, and `Sinks.Many` can be fed by an independent producer. Behavior must be deduced from the **source/operator** and lifecycle, not the return type.

## 5. Source-Creation Operators: Know When Code Runs

| Reactor Pattern | When User Code Executes | Repetition Characteristic |
|---|---|---|
| `Mono.just(run())` | `run()` executes immediately when building `Mono` | Multiple subscriptions replay the value |
| `Mono.fromSupplier(() -> run())` | Runs at subscribe/demand | Each subscription calls again |
| `Mono.fromCallable(() -> run())` | Runs at subscribe/demand; can throw checked exceptions | Each subscription calls again |
| `Mono.fromRunnable(() -> action())` | Runnable runs on subscription, emits empty complete | Each subscription calls again |
| `Mono.defer(() -> createMono())` | Creates a fresh source `Mono` per subscription | Each subscription rebuilds it |
| `Mono.deferContextual(ctx -> ...)` | Builds source using subscription `Context` | Each subscription gets its own context |
| `Mono.fromFuture(existingFuture)` | Future may **already be running** before wrapping | Subscribing does not restart the `Future` |
| `Mono.fromFuture(() -> startFuture())` | Future is **created per subscription** | Each subscription can call the service again |
| `Mono.cache()` | First subscribe triggers source and caches signal | Subsequent subscribers usually do not resubscribe source |
| `Flux.share()` | Multicasts an active source | Behavior as subscribers arrive/leave depends on lifecycle |

**Note:** `retry`/`repeat`, `cache`, and pooling are operators affecting sources/subscriptions; they are not database transaction policies.

### 5.1. `defer` Fixes Timing, Not Exactly-Once

~~~java
Mono<String> operation = Mono.defer(() -> {
    System.out.println("Construct DB operation now");
    return Mono.just("ok");
});

operation.subscribe();
operation.subscribe();
// Construct DB operation now -> twice.
~~~

`defer` is very useful when each subscriber needs its **own** transaction, context, or resource, yet it **does not prevent duplicate subscriptions**. If "operation" charges money, emits an event, or increments a counter, business-layer idempotency is still required.

## 6. Do Not Confuse Assembly Callbacks with Subscription Callbacks

~~~java
Mono<String> source = Mono.fromSupplier(() -> "value");

System.out.println("Assembly begins");
Mono<String> pipeline = source
    .map(String::toUpperCase)
    .doOnSubscribe(s -> System.out.println("Subscribed"))
    .doOnNext(v -> System.out.println("Received " + v))
    .doFinally(signal -> System.out.println("Finally " + signal));

System.out.println("Assembly ends");
// Until here, no "Subscribed", "Received", or "Finally".
pipeline.subscribe();
~~~

In a cold pipeline, `doOnSubscribe`, `doOnNext`, and `doFinally` attach to one subscription's lifecycle. `doOnSubscribe` can run before the DB finishes; it is **not a write-success notification**. `doOnNext` is a value emission, not a substitute for commit confirmation if the protocol still has cleanup/transaction work to finalize. `doFinally` observes cancel, complete, and error — it serves cleanup/metrics and does not automatically roll back the DB.

### 6.1. `doOnSuccess` and `Mono.empty()`

`Mono.doOnSuccess` can be called with **null** when the `Mono` completes empty. Never write `doOnSuccess(value -> value.getId())` without a null check when empty is possible; and do not equate "Mono completed empty" with "no DB activity occurred."

### 6.2. `Context` and `ThreadLocal`

Reactor `Context` is attached **per subscription**, not automatically behaving like Java `ThreadLocal` across an asynchronous execution flow. If a tenant/trace/correlation ID is read from `ThreadLocal` at assembly time or inside a callback running on another thread, context can be lost or mixed up.

~~~java
import reactor.core.publisher.Mono;

Mono<String> forTenant = Mono.deferContextual(ctx -> {
    String tenantId = ctx.get("tenantId");
    return Mono.just("tenant=" + tenantId);
});

Mono<String> requestScoped = forTenant
    .contextWrite(c -> c.put("tenantId", "T-01"));
~~~

In production, **`tenantId` must be determined from the server-side principal/authorization** and inserted into context by a trusted boundary. `deferContextual` only reads the subscription's context; it does not grant tenant permissions or solve correlation across message brokers.

## 7. `CompletableFuture` Differs from a Cold `Mono`: Work May Already Be Running

Some Java drivers provide async APIs returning `CompletionStage<T>` or `CompletableFuture<T>`. Many `executeAsync(...)` methods **begin scheduling/sending I/O as soon as called**, then return a future representing the result. **Wrapping that future in a `Mono` does not make the already-dispatched call lazy.**

~~~java
import java.util.concurrent.CompletableFuture;
import reactor.core.publisher.Mono;

CompletableFuture<String> started =
    CompletableFuture.supplyAsync(() -> {
        System.out.println("Work is already scheduled");
        return "stored";
    });

Mono<String> observable = Mono.fromFuture(started);
// By this point work may already have started or finished, even without subscribe.
~~~

`Mono.fromFuture(started)` merely observes an **existing future**. When two subscribers subscribe to this `Mono`, both observe the **same future**, without re-invoking the supplier/future. This differs completely from `Mono.defer(() -> Mono.fromFuture(startNewFuture()))`.

### 7.1. How to Create a `Future` per Subscription

~~~java
import java.util.concurrent.CompletableFuture;
import reactor.core.publisher.Mono;

final class AsyncWrites {
    CompletableFuture<String> sendAsync(String key) {
        // Example: call real async SDK here.
        return CompletableFuture.completedFuture("ok:" + key);
    }

    Mono<String> writeOnSubscribe(String key) {
        return Mono.fromFuture(() -> sendAsync(key));
    }
}
~~~

With the `Mono.fromFuture(Supplier<CompletableFuture<T>>)` overload in current Reactor, the supplier is invoked **on every subscribe**. `Mono.fromCompletionStage(Supplier<CompletionStage<T>>)` serves the same purpose for APIs that do not return `CompletableFuture` directly.

### 7.2. Comparing Retry on an Existing `Future` vs a `Future` Supplier

~~~java
CompletableFuture<String> eagerFuture = asyncWrites.sendAsync("K-1");
Mono<String> eager = Mono.fromFuture(eagerFuture);

Mono<String> lazy = Mono.fromFuture(
    () -> asyncWrites.sendAsync("K-1")
);

Mono<String> retriedEager = eager.retry(2);
Mono<String> retriedLazy = lazy.retry(2);
~~~

If the future fails:

- `retriedEager` simply **re-subscribes to the same already-failed Future**; usually no new request is sent. `retry(2)` here is not a real I/O retry.
- `retriedLazy` can **call `sendAsync` again** on each resubscription; if sending a write, idempotency must be evaluated.

**Never mechanically migrate from callbacks/futures to Reactor and tack on `retry` without verifying when the source is created.**

### 7.3. "Real Call Count" Table

| Code Snippet | When Future/Driver Call Is Created | How Many Calls Can Two Subscriptions Make? |
|---|---|---|
| `var f = client.executeAsync(); Mono.fromCompletionStage(f)` | When `executeAsync` is called | **One** already-created call/future |
| `Mono.fromCompletionStage(() -> client.executeAsync())` | Per subscription | **Two** calls |
| `Mono.defer(() -> Mono.fromCompletionStage(client.executeAsync()))` | Per subscription | **Two** calls |
| `Mono.just(client.execute())` | Blocking `execute` right at assembly | **One** call, but already blocked |
| `Mono.fromCallable(() -> client.execute())` | Per subscription | **Two** calls, blocking unless scheduler-shifted |

The snippets in the table are schematic; `executeAsync`/`execute` require driver-specific parameters. **Never assume** every `CompletionStage` starts immediately when constructed, though with typical async Java SDKs, the **client invocation**—not `Mono.fromFuture` subscription—initiates the operation.

## 8. Cassandra: `executeAsync` Is Async, Not a Cold Reactive Publisher

With Apache Cassandra Java Driver 4.x:

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

CompletionStage<AsyncResultSet> stage =
    session.executeAsync(boundStatement);
~~~

Calling `executeAsync` initiates an **asynchronous operation**; the stage represents the result. Wrapping it afterward in `Mono.fromCompletionStage(stage)` does not defer the DB call until subscription.

### 8.1. Lazy Adapter for Cassandra

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import reactor.core.publisher.Mono;

final class CassandraReactiveAdapter {
    private final CqlSession session;

    CassandraReactiveAdapter(CqlSession session) {
        this.session = session;
    }

    Mono<AsyncResultSet> executeLazily(BoundStatement statement) {
        return Mono.fromCompletionStage(
            () -> session.executeAsync(statement)
        );
    }
}
~~~

**Two subscriptions** to the result of `executeLazily(statement)` can send **two requests**. For `SELECT`, that may merely mean extra I/O; for `INSERT`, counter updates, LWTs, or commands with external effects, verify idempotency and write semantics.

### 8.2. One Stage Is Not Multi-Page Results

`AsyncResultSet.currentPage()` returns only the current page. `fetchNextPage()` creates an additional **asynchronous call** when triggered; do not assume wrapping `executeAsync` in `Mono` fetched all rows. When writing a multi-page `Flux`, control request demand, max pages, bytes, timeouts, and concurrent fetches.

### 8.3. Cancellation Does Not Mean Cassandra Transaction Rollback

Canceling a `Mono` observing a `CompletionStage` can stop delivering results downstream and in some cases attempt to cancel the future. That **does not prove** Cassandra did not process the command. A write timeout/cancel after a request reached the server may fall under **UNKNOWN_OUTCOME**; use `eventId`/version and reconciliation instead of blindly re-sending increments.

### 8.4. Concurrency Bounds Are Still Necessary

`flatMap(..., 8)` bounds concurrent inner operations **inside one pipeline**, not automatically bounding 1,000 concurrent HTTP requests across multiple instances. Global/per-tenant admission control, driver throttlers, paging bounds, and pool stream-ID metrics are still needed; creating Futures per subscription does not fix overload by itself.

## 9. Reactive MongoDB: `insert`/`save`/`find` Differ on Re-Subscription

With Spring Data MongoDB's `ReactiveMongoTemplate`, typical reactive operations return `Mono`/`Flux` that **execute upon subscription**. That is a **different access path** from blocking `MongoTemplate`.

### 9.1. An Event Inserted Twice

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("order_events")
public class OrderEvent {
    @Id
    private String eventId;
    private String orderId;
    private String status;

    public OrderEvent() {}

    public String getEventId() { return eventId; }
    public void setEventId(String id) { eventId = id; }
    public String getOrderId() { return orderId; }
    public void setOrderId(String id) { orderId = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
~~~

~~~java
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import reactor.core.publisher.Mono;

final class MongoEventWriter {
    private final ReactiveMongoTemplate template;

    MongoEventWriter(ReactiveMongoTemplate template) {
        this.template = template;
    }

    Mono<OrderEvent> insertEvent(OrderEvent event) {
        return template.insert(event);
    }
}
~~~

~~~java
Mono<OrderEvent> write = writer.insertEvent(event);
write.subscribe();  // Subscription #1: may insert.
write.subscribe();  // Subscription #2: may insert again.
~~~

If `eventId` is stable and mapped as MongoDB `_id`, the second attempt may receive a **duplicate-key error** after the first succeeds; nothing guarantees the two subscriptions are serialized unless code orders them. If an auto-generated ID is used or each attempt generates a fresh ID, two attempts can create **two distinct events**.

### 9.2. `insert` Differs from `save`

`insert` attempts to create a new document; `save` may replace/upsert the document by `_id` and mapping semantics. Using `save` to "avoid duplicate errors" **does not automatically make commands idempotent**: an older snapshot can overwrite newer data, field mappings can change, and full-document replacement can lose concurrent fields.

For event replay, define the intent:

- **Append-only event:** stable ID, unique constraint, handle duplicates by event payload.
- **Latest-state projection:** version guard/conditional update on `sourceVersion`.
- **Counter/aggregate:** each event ID needs dedup or conditional atomic updates, never blindly `save` stale snapshots.

### 9.3. Reactive Queries Can Also Re-Run and Read Different Data

~~~java
Mono<OrderEvent> find =
    template.findById("evt-42", OrderEvent.class);

// Two subscriptions can issue two DB reads,
// not necessarily observing the same document version.
~~~

Do not assume a `Mono<OrderEvent>` stored in a variable is a "fetched immutable value." It is normally a **description of a read**; to share a single snapshot across consumers needing the exact same data, choose sharing/caching with an explicit lifetime.

## 10. Reactive Redis: Two Subscriptions Can Increment a Counter Twice

With `ReactiveRedisTemplate`, key–value operations usually return `Mono`/`Flux`; each subscription to a cold source can re-execute the Redis command.

~~~java
import org.springframework.data.redis.core.ReactiveRedisTemplate;
import reactor.core.publisher.Mono;

final class RedisViewCounter {
    private final ReactiveRedisTemplate<String, String> redis;

    RedisViewCounter(ReactiveRedisTemplate<String, String> redis) {
        this.redis = redis;
    }

    Mono<Long> incrementViews(String key) {
        return redis.opsForValue().increment(key);
    }
}
~~~

~~~java
Mono<Long> increment = counters.incrementViews("views:product:BOOK-01");
increment.subscribe(v -> log.info("views={}", v));
increment.subscribe(v -> log.info("again={}", v));
// Two subscriptions may send two separate INCR commands.
~~~

`INCR` is atomic in Redis **for a single execution**, yet not idempotent when the same business event is processed twice. Atomicity **does not mean exactly-once**.

### 10.1. Redis `SET NX` and Idempotency Need Atomic Design

If you run `SET NX` on a receipt key before `INCR`:

~~~text
SET processed:eventId 1 NX
INCR views:product:BOOK-01
~~~

Two **separate** commands have a crash window: the receipt was written yet the counter did not increment; or in reverse order, the counter incremented without writing the receipt. When both "mark processed" and "increment once" are needed in Redis, use an atomic **Lua script/transaction** within the Redis keyspace/cluster slot supported by your design, alongside receipt TTL/retention.

When Redis is merely a cache/read model, a safer approach is computing counters from the authoritative event ledger or versioned aggregate, then updating cache idempotently.

### 10.2. Redis Pub/Sub Is a Hot Stream with Different Semantics

A `Flux` from Redis Pub/Sub represents messages **arriving from the moment of subscription**, rather than replaying historical events. Two subscribers do not necessarily receive identical past messages; use a shared `Flux`/container if sharing connections/subscriptions. **Never use Pub/Sub as a durable event log guaranteeing replay**, unless backed by durable mechanisms such as Streams or a broker per contract.

## 11. WebFlux: The Framework Subscribes, the Service Returns the Pipeline

For a controller like:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
final class OrderController {
    private final OrderReadService service;

    OrderController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/orders/{id}")
    Mono<ResponseEntity<OrderSummary>> get(@PathVariable String id) {
        return service.find(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
~~~

In WebFlux, **return the publisher** to the framework so it attaches the subscription and produces the HTTP response. `OrderReadService`/`OrderSummary` are service domain interfaces/types, not SDK imports. Never call `service.find(id).subscribe()` in the controller and also return `service.find(id)`; that causes two independent reads.

### 11.1. A Reactive Handler Does Not Make Internal Code Non-Blocking

~~~java
// ANTI-PATTERN: blocking MongoTemplate on the event-loop
Mono<OrderSummary> get(String id) {
    OrderSummary result = blockingRepository.find(id);
    return Mono.just(result);
}
~~~

Blocking I/O already happened **before** `Mono.just` was created. When integrating an unavoidable blocking dependency:

~~~java
Mono<OrderSummary> get(String id) {
    return Mono.fromCallable(() -> blockingRepository.find(id))
        .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic());
}
~~~

This is a temporary isolation workaround for a **blocking dependency**; it does not turn a blocking driver into a reactive database driver, provides no backpressure to the DB, and still requires concurrency limits and timeouts. For MongoDB/Redis where real reactive drivers exist, prefer non-blocking adapters on the critical path.

### 11.2. Never Self-Subscribe to "Make Sure the Write Ran"

~~~java
// ANTI-PATTERN:
Mono<OrderReceipt> submit(OrderCommand command) {
    commandService.execute(command).subscribe(); // detached side effect.
    return commandService.execute(command);      // executes a second time.
}
~~~

If writing must precede returning the response, simply **return one pipeline** finishing after the write/transaction completes:

~~~java
Mono<OrderReceipt> submit(OrderCommand command) {
    return commandService.execute(command);
}
~~~

Never let exceptions from a first manual subscription get logged and ignored while the HTTP response comes from a second subscription with a different outcome.

## 12. Reactive Neo4j: Sessions Have Lifecycles, Not Forever Fields

The Neo4j Java Driver provides reactive APIs for queries and transactions. A query can be **registered to execute** returning a `Publisher`; the publisher describes work, not that the query already finished. When a Neo4j session is created **outside** the reactive pipeline and nobody subscribes, the session can leak resources unnecessarily.

### 12.1. Anti-Pattern: Creating a Session Before Demand Exists

~~~java
// Lifecycle ANTI-PATTERN:
ReactiveSession rxSession =
    driver.session(ReactiveSession.class);

Mono<ReactiveResult> result =
    Mono.fromDirect(rxSession.run("RETURN 1 AS n"));

// No subscriber yet, yet the session is already created.
// No guaranteed cleanup chain tied to completion/cancel.
~~~

Here `ReactiveSession`/`ReactiveResult` belong to Neo4j Java Driver's reactive-streams variant. Newer driver releases also expose `java.util.concurrent.Flow.Publisher` types; **use adapters and namespaces matching your actual version**, never forcing `Flow.Publisher` directly into Reactor when incompatible.

### 12.2. `usingWhen` Pattern Binding Session to Subscription

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.reactivestreams.ReactiveResult;
import org.neo4j.driver.reactivestreams.ReactiveSession;
import org.neo4j.driver.Record;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class ReactiveNeo4jReader {
    private final Driver driver;

    ReactiveNeo4jReader(Driver driver) {
        this.driver = driver;
    }

    Flux<Record> findCustomer(String tenantId, String customerId) {
        return Flux.usingWhen(
            Mono.fromSupplier(() -> driver.session(
                ReactiveSession.class,
                SessionConfig.forDatabase("neo4j")
            )),
            rxSession -> Flux.from(
                rxSession.executeRead(tx ->
                    Mono.fromDirect(tx.run("""
                        MATCH (c:Customer {
                            tenantId: $tenantId,
                            customerId: $customerId
                        })
                        RETURN c.customerId AS id
                        """, Map.of(
                            "tenantId", tenantId,
                            "customerId", customerId
                        )))
                        .flatMapMany(ReactiveResult::records)
                )
            ),
            ReactiveSession::close
        );
    }
}
~~~

**Explanation:**

- `Mono.fromSupplier` creates the session **at subscription time**, rather than when the service method is called.
- `Flux.usingWhen` manages the session inside a resource lifecycle and runs cleanup when the pipeline completes/errors/cancels.
- `executeRead` is Neo4j's **managed read transaction**; final results must be consumed properly and the transaction closed.
- One subscription gets its own session; two subscriptions can create two sessions/queries. That is **fine for reads** when the caller wants two reads; it can be a bug if the same pattern is used to `CREATE` twice.
- `ReactiveResult::records` is consumed **within the transaction scope**, rather than returning a `ReactiveResult` outliving the transaction.

This example is a Reactor skeleton using the **reactive-streams API** documented in current Neo4j manuals. When using the newer `Flow.Publisher` driver line, choose matching modules/adapters and verify `ReactiveSession` signatures before copying.

### 12.3. Do Not Share a Session Across Independent Subscribers

A `ReactiveSession` is not a resource meant for arbitrary concurrent transactions. If two subscribers attach to the same query publisher backed by an externally created session, you risk unsafe concurrent access, premature closing, or pool leaks. Ensure **each unit of work owns its resource scope**, keeping transactions short and concurrency bounded.

### 12.4. Managed Transaction Retries Add Another Repetition Layer

Neo4j managed transactions can automatically retry callbacks on transient errors. If an outer Reactor `retryWhen` also exists, total attempts can exceed expectations. **Never place external side effects** like sending emails, charging money, or incrementing Redis counters inside a retryable callback. Bookmarks/causal consistency also **do not prevent a business command from being applied twice**.

## 13. Operator Chains Can Hide Multiple Subscriptions

Explicit `subscribe()` is not the only cause of repetition. `retry`, `repeat`, certain combinators, or multiple test calls can also create extra subscriptions.

### 13.1. `zip` with the Same Cold Source Twice

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger calls = new AtomicInteger();
Mono<Integer> read = Mono.fromSupplier(calls::incrementAndGet);

Mono<reactor.util.function.Tuple2<Integer, Integer>> both =
    Mono.zip(read, read);

both.subscribe(tuple -> System.out.println(tuple));
// These are two subscriptions to the same cold source.
// calls can equal 2.
~~~

If `read` were an `incrementViews` command instead of a demo supplier, `Mono.zip(increment, increment)` could cause **two counter increments**. To read two independent pieces of data, create two distinct sources; to reuse **one value** in two places, use `map` or `flatMap` on the same emission rather than zipping the same source.

### 13.2. `Mono.when` Does Not Mean "Only Once"

~~~java
Mono<Void> write =
    reactiveMongoTemplate.insert(event).then();

Mono<Void> twice = Mono.when(write, write);
// When subscribing to twice, both branches can subscribe
// to write: two write operations, not "await one operation."
~~~

`Mono.when` awaits **multiple independent sources**, not merging **two references to the same command** expecting it to run once. If one branch fails, other branches may already have started/mutated state; `when` does not turn multiple stores into a distributed transaction.

### 13.3. `toFuture` and `block` Also Create Subscriptions

~~~java
Mono<String> cold = Mono.fromSupplier(() -> "value");

String one = cold.block();                 // One subscription.
String two = cold.block();                 // Another subscription.
var future = cold.toFuture();              // Subscribes to obtain result.
~~~

In WebFlux applications, `block()` can also freeze the event loop or be rejected on non-blocking threads. Use only in tools/tests/allowed boundaries with explicit timeouts, never inside reactive services to "be sure of the result."

### 13.4. Logging Does Not Require Subscribing

**Wrong:**

~~~java
Mono<OrderEvent> saved = template.insert(event);
saved.subscribe(v -> log.info("Saved {}", v.getEventId()));
return saved;
~~~

**Right when merely logging the same pipeline:**

~~~java
return template.insert(event)
    .doOnNext(v -> log.info("Saved {}", v.getEventId()))
    .doOnError(e -> log.warn("Save failed", e));
~~~

`doOnNext` and `doOnError` observe **the pipeline currently being consumed**, without creating an extra subscription. Still, **if that pipeline itself is subscribed multiple times**, logs and I/O still repeat; `doOnNext` is not an exactly-once mechanism or durable audit.

## 14. `retry`, `repeat`, and Resubscription: Know Exactly When Commands Re-Run

### 14.1. `retry` Runs Only When the Source Emits `onError`

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<OrderEvent> saved = Mono.defer(
    () -> reactiveMongoTemplate.insert(event)
);

Mono<OrderEvent> bounded = saved.retryWhen(
    Retry.backoff(2, Duration.ofMillis(100))
        .maxBackoff(Duration.ofSeconds(1))
        .filter(this::isTransientInfrastructureFailure)
);
~~~

`isTransientInfrastructureFailure` is an **application-written adapter method**, not a built-in Reactor API. The example illustrates at most **2 retries after the initial attempt** for errors deemed transient; enforce an overall request deadline and bound SDK-level retries as well.

**Do not mark all errors transient:**

- Duplicate-key errors can signal replays or business conflicts; inspect ID/payload.
- Validation/authorization failures do not self-heal on retry.
- A timeout after sending a write can be an **unknown outcome**, not proof "the prior attempt did not write."
- Redis `INCR` and Cassandra counter updates are unsafe for blind retries.

### 14.2. `repeat` Runs When the Source Completes Successfully

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger count = new AtomicInteger();
Mono<Integer> once = Mono.fromSupplier(count::incrementAndGet);

once.repeat(1).collectList()
    .subscribe(System.out::println); // May print [1, 2].
~~~

`repeat(1)` creates **one additional subscription after completion**, totaling **two attempts** (in the error-free case). If `once` is a write, `repeat` multiplies side effects even when the first run succeeded. Unbounded `repeat()` makes sense only for loops with explicit stop conditions, never for non-idempotent write commands.

### 14.3. Retrying After Timeout Is Riskier Than Retrying Pre-Send Failures

~~~mermaid
sequenceDiagram
    participant C as Reactor subscriber
    participant D as NoSQL server
    C->>D: WRITE eventId=evt-42
    D->>D: Commit succeeds
    D--xC: ACK lost
    Note over C: timeout or connection reset
    C->>D: retry same command
    Note over D: May become a second write
~~~

If the write is a **MongoDB `insert` with a stable `_id`**, the retry may receive a duplicate-key error after the first commit. With an idempotent `SET status=PAID` per key/field, repeating may be less hazardous (though version/ordering still matters). With `INCR` or payment side effects, repeating causes real miscounts or financial damage.

**Rule:** retry reads within deadlines/overload limits; retry writes only with proven idempotency or conditional guards and reconciliation.

### 14.4. Driver-Layer and Reactor-Layer Retries Can Multiply

If the driver retries 3 attempts and Reactor adds `retry(2)`, total calls or network attempts can exceed expectations; do not multiply mechanically since internal policies differ, but measure both **logical operation attempts** and **driver request attempts**. Retry storms can spike load right when Cassandra/Redis/MongoDB are weakest.

## 15. Cancellation and Timeouts: Stopping Result Delivery Does Not Stop DB Writes

A user closes a browser tab or a gateway aborts an HTTP request. WebFlux can propagate cancellation to the publisher. However:

- Canceling before a cold source is subscribed may prevent **starting I/O**.
- Canceling while the driver is processing may stop only **waiting/receiving signals**; the server can still commit.
- `Mono.fromFuture` by default propagates cancellation to `CompletableFuture` depending on overload and future type; that does not guarantee rolling back a dispatched command.
- Some sources/resources may continue running after downstream cancels, requiring proper cleanup, timeouts, and observation.
- With `Mono.cache`, an activated source has different sharing and cancellation semantics from a pure cold publisher.

### 15.1. Timeout Is a Pipeline Signal

~~~java
Mono<OrderReceipt> command = commandService.execute(cmd)
    .timeout(java.time.Duration.ofSeconds(2));
~~~

If timeout occurs after a write request was sent, the subscriber receives a timeout error yet the backend **may have applied the command**. Never return HTTP "definitely not written" without basis. APIs can use `commandId` to return a pending/unknown status, allowing clients to query `GET /commands/{commandId}` and reconcile.

### 15.2. Resource Cleanup Does Not Replace Compensation

`doFinally` and `usingWhen` close sessions/connections, stop consumption, or run cleanup on terminal signals. They **do not automatically roll back across MongoDB, Redis, Cassandra, and Neo4j**. When business compensation is needed, design an explicit saga/workflow with idempotency and versioned conditions.

### 15.3. Future Cancellation and `suppressCancel`

Current Reactor provides `Mono.fromFuture(future, suppressCancel)` or supplier overloads. `suppressCancel=true` stops Reactor from propagating cancellation to the future; it **is not** a "commit guarantee" option, nor does it keep the client observing the result. Use only when you understand the lifecycle and need work to continue beyond the subscriber; for durable commands, place work into a **monitored queue/outbox/workflow** instead of relying on an in-memory future.

## 16. Reactive Transactions: Each Subscription Can Start a New Transaction

Spring supports reactive transactions via `ReactiveTransactionManager` and `TransactionalOperator`, tying transaction context to **Reactor Context/subscription**. Unlike imperative `ThreadLocal` transactions, a reactive pipeline can switch threads while preserving transaction context when composed properly.

### 16.1. A Source Transaction Updating Order and Outbox

~~~java
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

final class ReactiveOrderCommand {
    private final ReactiveMongoTemplate template;
    private final TransactionalOperator tx;

    ReactiveOrderCommand(
        ReactiveMongoTemplate template,
        TransactionalOperator tx
    ) {
        this.template = template;
        this.tx = tx;
    }

    Mono<Order> updateAndEnqueue(Order next, OutboxEvent event) {
        Mono<Order> operation = template.save(next)
            .flatMap(saved ->
                template.insert(event)
                    .thenReturn(saved)
            );

        return tx.transactional(operation);
    }
}
~~~

This is a **Java skeleton**: `Order`/`OutboxEvent` are application/persistence models, `TransactionalOperator` must be configured with `ReactiveMongoTransactionManager`, and the MongoDB deployment topology must support transactions. With versioning, `template.save(next)` should be replaced/guarded by a **conditional update** when concurrent writers exist; transactions alone do not make stale snapshot data valid.

**Key point:** one subscription executes one transaction scope for the chain; a second subscription to the **same `Mono`** can open **another transaction** and re-run both `save` and `insert outbox`. Atomic transactions protect **one attempt**, not exactly-once **across attempts**.

### 16.2. Two Subscriptions Can Duplicate Outbox Entries

If `OutboxEvent` has a stable `eventId` and unique index, a second attempt may be rejected; if `eventId` is generated randomly **per subscription**, two events representing the same command can appear. Generate `commandId`/`eventId` at the **business request boundary** and keep it constant across retries and consumer redeliveries. Never call `UUID.randomUUID()` inside `Mono.defer` for each attempt of a **single command**.

### 16.3. Do Not Put Redis/Neo4j Inside a MongoDB Transaction Expecting Atomicity

~~~java
// ANTI-PATTERN: a MongoDB transaction does not roll back Redis.
return tx.transactional(
    template.save(order)
        .flatMap(saved ->
            redis.opsForValue().increment("orders:paid")
                .thenReturn(saved))
);
~~~

The Redis increment can succeed and then the MongoDB transaction can roll back, or the callback can be retried. Write the outbox inside the MongoDB transaction and let downstream projectors update Redis/Cassandra/Neo4j using `eventId`/version and independent retry mechanisms.

## 17. Backpressure, Concurrency, and the Difference from "Once"

Reactive Streams defines `request(n)` so downstream communicates demand. That is the basis of **backpressure**, yet it is not a promise that the backend receives strictly `n` network requests or that write commands are never re-sent.

### 17.1. `flatMap` Creates Multiple Inner Subscriptions

~~~java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class ParallelOrderReader {
    private final ReactiveOrderReader reader;

    ParallelOrderReader(ReactiveOrderReader reader) {
        this.reader = reader;
    }

    Flux<OrderSummary> readMany(List<String> orderIds) {
        return Flux.fromIterable(orderIds)
            .flatMap(reader::findById, 8);
    }
}
~~~

`ReactiveOrderReader.findById` is an application interface returning `Mono<OrderSummary>`. `flatMap(..., 8)` caps **around eight concurrent inner subscriptions within one pipeline subscription**, depending on behavior and prefetch. If the application serves **100 concurrent HTTP requests**, each can issue up to eight DB operations — far more than eight in total.

### 17.2. Operators Have Different Effects

| Operator | Primary Characteristic | Does Not Automatically Guarantee |
|---|---|---|
| `flatMap(mapper, concurrency)` | Multiple bounded concurrent inner subscriptions | Original output order, global DB limit |
| `concatMap(mapper)` | Processes inner sources sequentially | Exactly-once under retries/HTTP replays |
| `flatMapSequential(mapper, concurrency)` | Can run concurrently while emitting in source order | Eliminating concurrent side effects |
| `limitRate(n)` | Shapes upstream request demand | Cluster-wide total network request cap |
| `publishOn(scheduler)` | Switches execution thread for downstream signals | Turning blocking I/O into non-blocking |
| `subscribeOn(scheduler)` | Schedules subscription and upstream signals | Handling server overload or CAS |
| `buffer(n)` | Collects items into batches | Bounding total memory if downstream is uncontrolled |

If a stream processes ordered events for the same aggregate, `flatMap` can reorder them even if the input list was sorted. Use **per-aggregate partitioning with per-key serialization** or **version guards**; global `concatMap` preserves order at the expense of throughput.

### 17.3. One Subscription to an Outer `Flux` Can Spawn Hundreds of Inner Subscriptions

An HTTP subscriber attached to `Flux<OrderEvent>` does not imply a single DB request: each `flatMap` can trigger a network call, each cursor page can fetch again, and `retry` re-subscribes. Count **subscriptions on actual I/O sources**, not just controller `subscribe` calls.

### 17.4. Global Admission Control

For workloads writing/scanning across many partitions, use:

- Semaphores/admission gates in the Java adapter for logical in-flight operations.
- Driver/connection pool limits, Cassandra driver throttlers.
- Per-tenant quotas, request body size caps, max pages/rows, and deadlines.
- Bounded queues/consumer backpressure toward brokers.
- Monitoring traffic across **all service instances** including retries/speculative attempts.

If a pipeline cancels while a DB request is still running, **do not release the permit prematurely** and immediately admit more work before the backend frees capacity. Resource/permit lifetimes should reflect real requests, not just the downstream observer.

## 18. `cache`, `share`, and `replay`: Sharing a Source Does Not Mean Writing Once Forever

When two subscribers want **the same read result**, Reactor provides sharing operators:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<OrderSummary> readOnceForShortWindow =
    repository.findById("O-1024")
        .cache(Duration.ofSeconds(2));
~~~

Per Reactor documentation, `Mono.cache(Duration)` lets subscribers share cached signals within a TTL window; once empty or expired, the next subscription can re-activate the source. `onComplete(empty)` and `onError` can also be cached depending on overload/TTL.

### 18.1. When Caching a Read Makes Sense

In a workflow reading multiple projection views for **the same aggregate/version and permissions**, if you need the same snapshot, read once and branch via `flatMap`/`map`. `cache` helps when independent subscribers truly need an expensive read and accept explicit lifetime/freshness bounds.

**Never keep a long-lived cached `Mono` in a singleton service if it freezes the first request's tenant/query/authorization.** A `Mono<OrderSummary>` cached by `O-1024` is not automatically safe for another tenant, another user, or mutated state.

### 18.2. `cache` on Writes Is Not Durable Idempotency

~~~java
// ANTI-PATTERN when treating cache as a business correctness boundary:
Mono<PaymentReceipt> payment =
    paymentClient.charge(request).cache();
~~~

This helps **subscribers to the same `Mono` object** share one signal, yet:

- Another request creates a new `Mono` object → can charge again.
- Process restart → in-memory cache vanishes.
- Caching error/empty can serve stale failures to subsequent valid attempts.
- If the producer already ran before assembly, `cache` does not undo the sent request.
- Cancellation/lifecycle differs from cold sources and does not protect distributed commands.

Exactly-once **business effects** require idempotency keys/receipts or conditional state transitions at the owner/partner, not an in-JVM cached `Mono`.

### 18.3. `share`, `publish/refCount`, and Hot Streams

`Flux.share()`, `publish().refCount(n)`, or `Sinks.Many` let multiple subscribers observe **the same active emission source** over a window. Unlike cold queries, late subscribers can **miss past emissions** without replay. For event streams used in rebuilding or recovery, in-memory hot multicasting is insufficient; use durable logs/offsets/retention.

**Pick the operator by the question:** do you want "each subscriber runs its own read," "multiple subscribers share one read," or "multiple subscribers listen to a live event stream"? Never swap operators just to reduce duplicate writes without fixing business invariants.

## 19. Duplicate Events Come from Many Sources, Not Just Double Subscribes

Even if a controller has strictly one subscriber and no `retry`, the **same command** can reach the server twice due to:

1. HTTP client retries after network timeouts.
2. Gateway/load balancer resending idempotent requests per policy.
3. Broker consumer redelivery when crashing before ACK.
4. Scheduled job restarts or worker failovers.
5. Multiple service instances processing the same aggregate/key.
6. Operator resubscriptions inside a reactive pipeline.
7. Driver-level retries/speculative executions.
8. Manual reprocessing/DLQ replay/reindexing.

**Therefore, "verifying subscription count == 1" is not enough to guarantee a business effect happens once.** Each effect needs idempotency/uniqueness/ordering contracts at the authoritative executor.

### 19.1. Distinguishing Three Levels of "Done Once"

| Level | Question | Mechanism |
|---|---|---|
| **One subscription in-process** | Did a code branch invoke the DB adapter twice? | Composition and tests |
| **Applied once in one database** | Can retries/concurrent writers create a second row? | Unique constraints, conditional writes, CAS, LWT |
| **One business effect across systems** | Will a replayed event double-charge/double-credit? | Idempotency keys, receipts, outbox, reconciliation |

A MongoDB transaction protects atomicity of one attempt. Neo4j `MERGE` protects a pattern under proper constraints. Cassandra `INSERT` on the same full primary key has upsert semantics, yet does not protect duplicate **counters**. Redis `INCR` is atomic yet can increment twice. Safeguards must sit at the right layer.

## 20. Side-Effect Map When Subscription Count Changes

| Operation | What Two Executions Usually Cause | Risk Mitigation |
|---|---|---|
| MongoDB `findById` | Two reads, possibly observing two revisions | Share snapshot when needed, bound I/O |
| MongoDB `insert` with stable `_id` | Second may hit duplicate key | Unique ID + classify already-applied |
| MongoDB `save` with same ID | May overwrite newer snapshot or upsert | CAS/`sourceVersion` and optimistic locking |
| Redis `GET` | Two network reads | Cache/compose when suitable |
| Redis `INCR` | Counter increments twice | Event dedup + atomic receipt/increment or source aggregate |
| Redis `SET key value` | Writes same value; TTL/race considerations | Stable value + version guard when needed |
| Cassandra `SELECT` | Two DB requests | Rate-limit/paging, share read within workflow |
| Cassandra `INSERT` with full key | Upsert on same key, may replace payload by timestamp | Stable event ID/time, schema/version policy |
| Cassandra counter update | Can add twice | Avoid blind retries; event-driven reconciliation |
| Cassandra LWT `IF NOT EXISTS` | First applied, second not applied | Parse `wasApplied()`, never treat false as network error |
| Neo4j `CREATE` | Can create duplicate nodes/edges | Stable identity + uniqueness/`MERGE` on sound pattern |
| Neo4j `MERGE` + `ON MATCH SET count=count+1` | Count increments on replay | Receipt/idempotent event accounting |
| External payment/email/API | Can double-charge/double-send | Provider idempotency key/outbox |

**Do not try to turn every operation into a cache hit.** What must be preserved is **business semantics across retries**, not merely the number of network calls.

## 21. An Idempotent Projection Pattern with Authoritative MongoDB and Multiple Read Stores

Suppose Order Service confirms `OrderPaid` in MongoDB with `aggregateVersion=8` and inserts outbox event `evt-42` in the same transaction. Consumers receiving the event can be invoked again due to subscriptions, broker redeliveries, or retries.

~~~mermaid
flowchart LR
    H["HTTP Handler returns one command Mono"] --> M[("MongoDB Order + Outbox")]
    M --> B["Relay / durable broker"]
    B --> C["Reactive projection consumer"]
    C --> R[("Redis cache/status")]
    C --> CA[("Cassandra event timeline")]
    C --> N[("Neo4j graph")]
    C --> S[("Search index")]
    C -. "ACK after safe effect" .-> B
~~~

In real deployments, projection paths may be split into independent consumers; the diagram combines them to show **one authoritative source, multiple replayable targets**.

### 21.1. Java Consumer Returning `Mono` So Caller Controls Subscription

~~~java
import reactor.core.publisher.Mono;

interface IdempotentProjectionPort {
    Mono<Void> apply(OrderEventEnvelope event);
}

final class OrderProjectionHandler {
    private final IdempotentProjectionPort projection;

    OrderProjectionHandler(IdempotentProjectionPort projection) {
        this.projection = projection;
    }

    Mono<Void> handle(OrderEventEnvelope event) {
        return Mono.defer(() -> projection.apply(event))
            .doOnError(ex -> log.warn(
                "Projection failure for event {}", event.eventId(), ex
            ));
    }
}
~~~

`OrderEventEnvelope` is an application record carrying `eventId`/`aggregateVersion`/`aggregateId`; `log` is a configured logger. This is a **skeleton**, omitting the broker adapter/ACK. It demonstrates **not subscribing inside the handler**: the broker/consumer adapter owning execution will **subscribe and ACK only when the pipeline confirms success** per the delivery contract.

### 21.2. Each Projection Store Has Its Own Invariants

| Projection | Safer Idempotent Replay Implementation |
|---|---|
| Redis | `SET` snapshot with `sourceVersion` guard/Lua; avoid blind counter increments |
| Cassandra | Prepared `INSERT` with full primary key and stable event ID/timestamp; never replay counter updates unconditionally |
| Neo4j | `MERGE` node/relationship by immutable key/`eventId`, unique constraints, version guards |
| Search | Stable document ID, external `sourceVersion`, deletion ledger, and conflict reconciliation |

### 21.3. Consumer ACK and Durable Execution

If a consumer **ACKs before the DB write completes**, a crash can lose the effect. If a consumer **ACKs after commit** and crashes before ACKing, the broker can redeliver the event. Therefore, design for **at-least-once delivery + idempotent effects** and maintain responsible cursors/receipts, rather than believing `Mono.then()` creates exactly-once message processing.

## 22. Observability: Counting Subscriptions Differs from Counting Attempts and Commits

A system may report "HTTP requests = 1" while showing "DB statements = 3" due to retries, paging, or multiple inner sources. To diagnose, distinguish:

- **Logical commands** received from users/brokers.
- **Subscriptions** to the command publisher.
- **DB adapter invocations** initiating I/O.
- **Driver network attempts** (including retries/speculative executions).
- **DB acknowledgments/commits** (only when confirmed).
- **Business effects applied** per stable command/event ID.
- **Timeouts, cancellations, errors, duplicate/already-applied outcomes**.

### 22.1. Placement of `doOnSubscribe` Affects Measurements

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger sourceSubscriptions = new AtomicInteger();

Mono<String> source = Mono.defer(() -> Mono.just("ok"))
    .doOnSubscribe(s -> sourceSubscriptions.incrementAndGet());

Mono<String> pipeline = source.retry(2);
~~~

If `source` emits an error and gets retried, a hook **before `retry`** runs on each resubscription. By contrast, `pipeline.doOnSubscribe(...)` placed **after `retry`** typically observes only the outer pipeline subscription, hiding inner source attempts.

Do not count `doOnNext` as a commit: a read can emit many rows; a write returning `Mono<Void>` emits none; callbacks can run on retries and cancellations. Commit metrics must reflect **verified driver/server outcomes**.

### 22.2. Recommended Metrics

| Metric | Purpose |
|---|---|
| `logical_commands_total` | Total commands/requests received by application |
| `source_subscriptions_total` | Resubscriptions at I/O sources requiring monitoring |
| `db_operation_attempts_total` | Actual driver calls per store/operation |
| `driver_retries_total` | Internal retry attempts when supported by SDK |
| `business_effect_applied_total` | Confirmed effects by outcome |
| `already_applied_total` | Detected idempotent replays |
| `unknown_outcome_total` | Writes with uncertain outcomes |
| `publisher_cancel_total` | Pipeline cancellations |
| `publisher_timeout_total` | Subscription timeouts |
| `inflight_db_operations` | Real active load in flight |
| `projection_consumer_lag_seconds` | Read-model lag behind authoritative source |

These names are **application metric suggestions**, not guarantees that Spring/drivers expose them out of the box. Keep labels bounded such as `store`, `operation`, `outcome`, `tenantTier`; never put PII, raw queries, tokens, `eventId`, or `orderId` into Prometheus labels.

### 22.3. Tracing and Reactor Context

Propagate correlation IDs/tenant context through reactive operators and version-appropriate trace hooks. If logs rely on MDC/`ThreadLocal`, verify context-propagation integration so requests sharing an event loop never mix data. **A "subscribe started" log is not proof an HTTP request committed**; record transaction/broker ACK states at the proper boundary.

## 23. Investigation Runbook When the DB Is Called More Than Once

~~~mermaid
flowchart TD
    A["One command yet DB sees multiple operations"] --> B{"Manual subscribe/block/toFuture present?"}
    B -- "Yes" --> C["Remove extra subscription; return/compose in one pipeline"]
    B -- "No" --> D{"retry/repeat/zip/when on same cold source?"}
    D -- "Yes" --> E["Count resubscriptions; classify read/write effect"]
    D -- "No" --> F{"Is Future created eagerly or lazily?"}
    F --> G["Measure actual driver invocations"]
    E --> G
    C --> G
    G --> H{"Did request re-arrive from broker/gateway/client?"}
    H -- "Yes" --> I["Inspect commandId/eventId + consumer ACK"]
    H -- "No" --> J["Inspect driver retries, paging, speculative attempts"]
    I --> K["Verify business effect and reconciliation"]
    J --> K
~~~

**Investigation steps:**

1. Separate counts of **logical commands**, **subscriptions**, **I/O calls**, **network attempts**, and **committed effects**.
2. Search for manually added `subscribe()`, `block()`, and `toFuture()` in controllers, services, loggers, and tests.
3. Check whether `Future` is created before or inside `Mono.fromFuture`/`fromCompletionStage`.
4. Audit `retryWhen`, `repeat`, `zip`, `when`, `flatMap`, and branches sharing one cold publisher.
5. Check whether the driver/SDK has automatic retries and whether multiple concurrent workers/instances exist.
6. Cross-check `eventId`/`commandId` against unique keys/receipts to distinguish multiple attempts from multiple **business effects**.
7. Do not fix the bug by caching every command; fix both **publisher composition** and **business idempotency**.

### 23.1. The Opposite Bug: Zero Subscriptions

If a Java method does:

~~~java
void saveWithoutSubscription(OrderEvent event) {
    reactiveMongoTemplate.insert(event);
    // Not returned, not subscribed: cold source is discarded.
}
~~~

Then normally **no insert executes at all**. This mistake happens easily when developers switch from imperative `MongoTemplate` to `ReactiveMongoTemplate` and still treat the return value like `void`.

**Fix:** return `Mono<OrderEvent>` so the caller/framework owns subscribing; or run commands via a managed consumer/scheduler with a clear owner rather than unowned `subscribe()` in helpers.

### 23.2. Never Use "Fire-and-Forget" When Durable Results Are Required

~~~java
void accept(OrderCommand c) {
    service.write(c).subscribe(); // Errors never reach HTTP/broker ACK boundary.
}
~~~

If work is genuinely meant for the background, use a **durable queue/outbox/job runner** with ACKs, retries, DLQs, timeouts, and shutdown/drain handling. An in-process subscription returning `Disposable` provides no durability; on a JVM crash, the task may vanish while the DB may or may not have committed.

## 24. Unit Tests: `StepVerifier` Reveals Exact Subscription Counts

`reactor-test` provides `StepVerifier` to verify signals and trigger subscriptions in tests. The tests below are **illustrative only**; they were not executed while authoring this content.

### 24.1. Two Subscriptions to a Cold `Mono`

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ColdPublisherTest {
    @Test
    void eachSubscriptionCallsSourceAgain() {
        AtomicInteger sourceCalls = new AtomicInteger();
        Mono<Integer> source =
            Mono.fromSupplier(sourceCalls::incrementAndGet);

        assertEquals(0, sourceCalls.get()); // assembly: not run yet

        StepVerifier.create(source)
            .expectNext(1)
            .verifyComplete();

        StepVerifier.create(source)
            .expectNext(2)
            .verifyComplete();

        assertEquals(2, sourceCalls.get());
    }
}
~~~

Two `StepVerifier.create(...).verifyComplete()` calls perform **two subscriptions**, not just "one test reading a variable twice." This reproduces bugs caused by controllers/loggers self-subscribing.

### 24.2. Eager `Future` vs Lazy `Supplier`

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FutureBoundaryTest {
    @Test
    void eagerFutureIsCreatedOnce() {
        AtomicInteger invocations = new AtomicInteger();
        CompletableFuture<Integer> existing =
            CompletableFuture.completedFuture(invocations.incrementAndGet());
        Mono<Integer> observable = Mono.fromFuture(existing);

        assertEquals(1, invocations.get()); // before subscribe
        StepVerifier.create(observable).expectNext(1).verifyComplete();
        StepVerifier.create(observable).expectNext(1).verifyComplete();
        assertEquals(1, invocations.get());
    }

    @Test
    void lazyFutureIsCreatedPerSubscription() {
        AtomicInteger invocations = new AtomicInteger();
        Mono<Integer> observable = Mono.fromFuture(() ->
            CompletableFuture.completedFuture(
                invocations.incrementAndGet()));

        assertEquals(0, invocations.get());
        StepVerifier.create(observable).expectNext(1).verifyComplete();
        StepVerifier.create(observable).expectNext(2).verifyComplete();
        assertEquals(2, invocations.get());
    }
}
~~~

Because this test uses `completedFuture`, it checks **when the Future is created**, not real network I/O; with real async Cassandra/HTTP clients, instrument `executeAsync` itself.

### 24.3. `retry` Is Resubscription of a Cold Source

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RetrySubscriptionTest {
    @Test
    void retryCreatesSecondAttempt() {
        AtomicInteger attempts = new AtomicInteger();

        Mono<String> unstable = Mono.defer(() -> {
            int n = attempts.incrementAndGet();
            if (n == 1) {
                return Mono.error(
                    new IllegalStateException("temporary failure"));
            }
            return Mono.just("ok");
        });

        StepVerifier.create(unstable.retry(1))
            .expectNext("ok")
            .verifyComplete();

        assertEquals(2, attempts.get());
    }
}
~~~

This illustrates a **valid retry on a demo source**. In production, retries must filter exceptions, apply backoff/deadlines, and evaluate unknown outcomes/idempotency for writes; never attach `retry(1)` indiscriminately to a counter increment.

### 24.4. Cancellation Is Detected, Not Rollback Proven

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CancellationTest {
    @Test
    void cancelSignalsDownstream() {
        AtomicInteger cancellations = new AtomicInteger();
        Mono<String> never = Mono.<String>never()
            .doOnCancel(cancellations::incrementAndGet);

        StepVerifier.create(never)
            .thenCancel()
            .verify();

        assertEquals(1, cancellations.get());
    }
}
~~~

This test confirms only that the **Reactor cancel hook** ran, not that MongoDB/Cassandra/Neo4j rolled back an operation. Observing server impact requires integration tests inspecting authoritative state/transactions.

### 24.5. Why Signal-Checking `StepVerifier` Alone Is Insufficient

An `expectNext("ok")` test can pass even if the DB wrote twice when a mock returns the same response. Combine **attempt counters**, mock client verifications, **integration unique constraints**, and source state checks. For `Mono<Void>` commands, `verifyComplete()` does not tell you how many external events were applied out-of-process.

## 25. Integration and Fault-Testing Matrix for Reactive NoSQL Access

| Scenario | What Must Be Confirmed |
|---|---|
| Build `Mono.fromSupplier` without subscribing | Supplier never ran |
| Subscribe twice to same cold `Mono` | Two source executions |
| `Mono.just(blockingCall())` | Blocking call ran at assembly time |
| `Mono.fromFuture(existingFuture)` | Future is not recreated on subscribe |
| `Mono.fromFuture(() -> future())` | Future is created per subscription |
| `retry(2)` on eager failed `Future` | No new RPC created merely by resubscribing |
| `retry(2)` on future supplier | Can create new RPCs (requires idempotency) |
| `repeat(1)` after completion | Two source subscriptions total |
| `Mono.zip(write, write)` | Two inner subscriptions |
| WebFlux handler manually subscribes then returns `Mono` | Two independent executions |
| Controller returns `Mono` without manual subscribe | Framework consumes pipeline at proper boundary |
| Redis `INCR` subscribed/retried twice | Counter increments multiple times without dedup |
| MongoDB `insert` replay with same `_id` | Duplicate-key and proper event outcome |
| MongoDB `save` stale snapshot | Overwrite risk without version guard |
| Cassandra `executeAsync` stage created before `Mono` | RPC does not wait for subscription |
| Cassandra lazy `fromCompletionStage(Supplier)` | RPC sent upon subscription |
| Cassandra LWT same key | `wasApplied=false` is not a network failure |
| Neo4j session outside pipeline | Risk of unused/unclosed session lingering |
| Neo4j `usingWhen` | Session created/cleaned up per subscription |
| Reactive Mongo transaction subscribed twice | Can create two separate transactions |
| WebFlux cancel mid-DB-write | Cannot claim write did not commit |
| `Mono.cache` on read | Has TTL and can cache errors/empty |
| `Mono.cache` on command | Insufficient replay protection across requests/restarts |
| 100 HTTP requests, `flatMap` concurrency 8 | Total DB calls can reach hundreds |
| Broker redelivery with same `eventId` | Only one business effect applied |
| Source v8 then v7 | Projection never regresses `sourceVersion` |
| Cross-store outbox → Redis/Neo4j/Cassandra | Proper ACK/retry/consistency contract |

### 25.1. What Real Test Environments Must Prove

- A MongoDB test replica set where transactions are tested; verify unique indexes/conditional updates.
- A Redis sandbox/test instance for `INCR`, Lua/script receipts, and reconnects.
- A Cassandra test cluster for async drivers, pagination, post-write timeouts, LWTs, and admission control.
- A Neo4j test instance/cluster for session lifecycles, transaction retries, and duplicate relationships.
- A broker/test fixture or synthetic redelivery for consumer ACKs, crashes, and offsets.

Never run destructive tests or kill clusters in production to demonstrate double subscriptions. The knowledge-authoring step **only writes test plans and examples**, without running any project tests.

## 26. Operational Tuning: Do Not Stop at Fixing Double Subscribe

Fixing code to create only one subscription in an HTTP handler eliminates unnecessary duplicate I/O, yet the system still needs controls for:

- **Timeout budgets** covering HTTP request, acquisition/queueing, driver retries, and DB response.
- **Concurrency ceilings** per store/instance/tenant, not just per-request `flatMap` concurrency.
- **Backpressure** to consumers/brokers; never pull unbounded events and retain `Mono`s in heap.
- **Idempotency** by `commandId`/`eventId` and source data; handling duplicates, stale events, and unknown outcomes.
- **Reactive transaction scope** and accurate commit/ACK timing.
- **Context propagation** for authorization/correlation; avoiding `ThreadLocal` leaks.
- **Resource cleanup** on `onComplete`/`onError`/`cancel`, especially Neo4j sessions/cursors.
- **Reconciliation** against authoritative MongoDB if Redis/Cassandra/Neo4j projections lag or diverge.

### 26.1. Runbook When p99 Spikes After "Going Reactive"

~~~text
1. Compare HTTP logical request count vs source DB attempt count.
2. Search for manual subscribe(), eager/lazy fromFuture, retry/repeat/zip.
3. Measure in-flight calls and queue/pool usage per store.
4. Verify whether the event loop calls block()/blocking MongoTemplate.
5. Check retry storms, hot keys/partitions, and unbounded paging.
6. Compare business effect IDs to spot duplicates or unknown outcomes.
7. Lower fan-out/backpressure, add admission control, and align deadlines.
8. Re-run integration/load tests on representative workloads and monitor p99.
~~~

If removing double subscriptions cuts requests in half yet p99 stays high, the root cause may be DB query/index/partition design, pool waits, or retries. Reactive is **a way of organizing I/O and concurrency**, not a substitute for capacity planning or query design.

## 27. Hands-On Exercises: Find Where Work Starts and How Often It Runs

**Context:** A Java Commerce Service uses Spring WebFlux, with MongoDB storing Orders and a transactional outbox; Redis caches status, Cassandra stores an event timeline, and Neo4j stores purchase relationships. A developer converted the service to reactive to reduce blocked threads, yet after deployment Redis counters climb unusually fast, Cassandra request counts jump, and some Order events appear twice.

### Exercise A — What Prints, and When?

~~~java
Mono<Integer> p = Mono.fromSupplier(() -> {
    System.out.println("SOURCE");
    return 42;
});
System.out.println("ASSEMBLED");
p.subscribe(System.out::println);
p.subscribe(System.out::println);
~~~

**Tasks:** determine output order in this synchronous example, how many times `SOURCE` prints, and how replacing `fromSupplier` with `just(expensiveCall())` changes behavior.

### Exercise B — Double Subscribe in WebFlux

~~~java
Mono<OrderEvent> write = template.insert(event);
write.subscribe(v -> audit.log(v));
return write;
~~~

**Tasks:**

1. Identify the two subscriptions and who owns each.
2. Explain why `audit.log(v)` can run for one subscription while the HTTP response comes from another.
3. Rewrite the pipeline so there is **one** execution path subscribed by WebFlux.
4. If the audit must be durable, where should it be recorded instead of only a `doOnNext` logger?

### Exercise C — Eager Cassandra Future

~~~java
CompletionStage<AsyncResultSet> stage =
    cassandraSession.executeAsync(statement);
Mono<AsyncResultSet> result = Mono.fromCompletionStage(stage);
Mono<AsyncResultSet> retried = result.retry(2);
~~~

**Tasks:** identify when `executeAsync` was invoked; does `retry(2)` send additional Cassandra requests? Write a lazy version using `Mono.fromCompletionStage(() -> ...)` and explain the risk of retrying a counter increment.

### Exercise D — Redis `INCR` and `repeat`

~~~java
Mono<Long> increment = redis.opsForValue().increment("views:BOOK-01");
Mono<Long> twice = increment.repeat(1).next();
~~~

**Tasks:** analyze why adding `repeat(1)` can duplicate side effects, yet `next()` can cancel the chain after the first value and hide the second run in tests. Write a proper test **without `next()`** to count increments accurately. Design idempotency for redelivered events.

### Exercise E — Zipping a Write Source

~~~java
Mono<OrderReceipt> payment = payments.charge(command);
Mono<Tuple2<OrderReceipt, OrderReceipt>> both =
    Mono.zip(payment, payment);
~~~

**Tasks:** why is this an unsafe way to get two copies of a receipt? Contrast when `payments.charge` returns a cold `Mono` vs an already-started eager `Future`. If you want to reuse one receipt across multiple transformations, design a `flatMap`/`map` flow after receiving the receipt without subscribing twice to `charge`.

### Exercise F — Blocking Duplicates Without Masking Errors

MongoDB has unique `eventId`. The first insert succeeds yet the client times out; the retry receives duplicate-key.

**Tasks:** state the conditions under which you may classify `ALREADY_APPLIED`, when you must return `DATA_CONFLICT`, why you cannot catch every duplicate and return success, and a reconciliation strategy against the source document/event payload.

### Exercise G — `TransactionalOperator` and Outbox

~~~java
Mono<Order> transaction = tx.transactional(
    template.save(order)
        .flatMap(saved ->
            template.insert(outbox).thenReturn(saved)
        )
);
~~~

**Tasks:** one subscription can open one transaction; what happens with two subscriptions? Why does a transaction not merge two separate attempts into one? Where must `commandId`/`eventId` be generated, and why must it not be randomly generated inside `Mono.defer` when retrying the same command?

### Exercise H — Reactive Neo4j Session

~~~java
ReactiveSession session =
    driver.session(ReactiveSession.class);
Mono<ReactiveResult> result =
    Mono.fromDirect(session.run("RETURN 1 AS n"));
~~~

**Tasks:** identify the resource lifecycle risks if nobody subscribes or a subscriber cancels. Rewrite using `Flux.usingWhen`/`Mono.fromSupplier`, ensuring the session closes after the query/transaction and each subscription gets its own session.

### Exercise I — 50 HTTP Requests, Each Using `flatMap` 8

Each `GET /orders` calls:

~~~java
return Flux.fromIterable(orderIds)
    .flatMap(reader::findById, 8)
    .collectList();
~~~

**Tasks:** estimate how many DB operations can run concurrently with 50 active requests, contrasting a limit of 8 **per subscription** vs an instance-wide limit; propose admission gates, paging caps, timeouts, and query budgets. If `reader.findById` blocks, is merely changing its return type to `Mono` enough?

### Exercise J — Cancel After Write Dispatch

A `Mono<OrderReceipt>` times out after 2 seconds while MongoDB may have committed at 1.9 seconds with a lost ACK.

**Tasks:** what status should the API return, how should the caller retry, should a compensating `DELETE` run immediately upon cancellation, and why is cancellation not proof of rollback?

### Exercise K — Caching Commands as a "Once" Guarantee

A developer proposes:

~~~java
Mono<PaymentReceipt> chargeOnce =
    payments.charge(cmd).cache();
~~~

**Tasks:** explain its benefit **within a single `Mono` object**, its limits across other requests/processes, how errors/empty are cached, and an idempotency key/provider receipt solution.

### Exercise L — Distinguishing Read Models from the Owner

`OrderPaid` v8 committed in MongoDB, yet Redis cache still shows v7 and Cassandra timeline lacks the event. The WebFlux handler tries to "re-trigger all projectors by subscribing twice."

**Tasks:** explain why double subscribing fails to fix correctness, propose outbox/consumer replay/offsets and version guards, and distinguish projection lag from an unsubscribed reactive publisher.

## 28. Concise Solutions and Decision Matrix

| Exercise | Mandatory Conclusion |
|---|---|
| A | Assembly runs first; supplier runs per subscribe; `just` evaluates its argument immediately |
| B | Remove manual `subscribe()`; return one `Mono`; durable audit lives in source/outbox or a guaranteed-delivery system |
| C | `executeAsync` stage usually already started; retrying the same stage sends no new request; supplier creates a stage per attempt |
| D | `repeat` re-subscribes on complete, yet `next` can cancel early; tests must consume the whole sequence |
| E | `zip(source,source)` creates two subscriptions on a cold source; payment effects need real idempotency |
| F | Compare `eventId` and payload/command contract; duplicate after unknown commit does not always mean success |
| G | One subscription is one transaction attempt; re-subscribing can open another transaction |
| H | Create/close sessions inside a resource-aware pipeline; never hold an eagerly created session |
| I | 50 × 8 can reach around **400** concurrent operations given enough items/demand; a global cap is needed |
| J | Timeout/cancel can leave an unknown outcome; use `commandId`/receipt/reconcile rather than blind compensation |
| K | Cache shares signals only within one lifecycle; it does not stop distributed replays |
| L | Only the owner is truth; projections catch up via outbox, idempotent consumers, and version guards |

### 28.1. Choosing a Pipeline by Intent

~~~mermaid
flowchart TD
    A["A Java API must be used in a reactive pipeline"] --> B{"What type does the API return?"}
    B -- "Cold Publisher from reactive driver" --> C["Compose and return; no extra subscribe"]
    B -- "Eager CompletionStage/Future" --> D["Treat work as started when API was called"]
    B -- "Blocking result" --> E["Switch to reactive driver or defer + boundedElastic"]
    D --> F{"Must recreate per subscription?"}
    F -- "Yes" --> G["fromCompletionStage/fromFuture Supplier"]
    F -- "No" --> H["Observe existing Future; do not expect retry to re-issue request"]
    C --> I{"Can writes repeat via retry/redelivery?"}
    G --> I
    H --> I
    E --> I
    I -- "Yes" --> J["Idempotency key, CAS, receipt, and reconciliation"]
    I -- "No" --> K["Still enforce deadlines, concurrency, and error mapping"]
    J --> L["Measure actual attempts + confirmed effects"]
    K --> L
~~~

### 28.2. Three Rules During Code Review

1. **Pinpoint when real I/O occurs.** What runs before subscription, what runs per subscription, and what does the SDK retry internally?
2. **Determine maximum possible attempts.** One subscription, multiple inner subscriptions, `retry`/`repeat`, broker redelivery, or SDK retries?
3. **Protect the business effect.** After all attempts, does the domain remain valid if one attempt committed while its response was lost?

If you cannot answer those three questions, do not claim the reactive pipeline shares the same semantics as the old imperative implementation.

## 29. Production Implementation Checklist

1. **Assembly:** are functions with side effects at `Mono`/`Flux` construction time identified?
2. **Cold/hot:** is each publisher source's behavior explicit rather than guessed from return types?
3. **Future boundary:** are `fromFuture(existing)` and `fromFuture(Supplier)` used appropriately?
4. **No hidden I/O:** does `Mono.just(blockingCall())` avoid assembly-time blocking on the event loop?
5. **Subscription owner:** do controllers/services return pipelines while WebFlux/broker adapters own subscribing at boundaries?
6. **No manual subscribe:** are there zero `subscribe()` calls for logging/auditing or unowned fire-and-forget?
7. **No block:** are there zero `block()`/`join()` calls on event-loops or driver I/O callbacks?
8. **`Mono<Void>`:** are value-less pipelines still composed/subscribed so work actually runs?
9. **Operator review:** do `zip`/`when` accidentally pass the same cold write twice?
10. **Retry:** does `retryWhen` filter errors properly, bound attempts/backoff/jitter/deadlines, and protect idempotent effects?
11. **Repeat:** is `repeat` restricted to guarded read/polling streams rather than repeating blind writes?
12. **Future retry:** is retrying an eager stage never mistaken for retrying a driver call?
13. **`cache`/`share`:** do `cache`/`share` enforce TTL, scope, security, freshness, and avoid replacing idempotency?
14. **Transactions:** are reactive transaction scopes bound to subscription/Context, recognizing two subscriptions are two attempts?
15. **MongoDB:** are `insert`/`save`, stable `_id`, and `sourceVersion`/unique constraints clearly distinguished?
16. **Redis:** are `INCR`/counter receipts protected from duplication via subscribe, retry, or reconnect?
17. **Cassandra:** do `executeAsync`/`CompletionStage`, paging/LWT/counter idempotency have explicit policies?
18. **Neo4j:** are reactive sessions created/closed in proper lifecycles, and do `CREATE`/`MERGE` avoid unintended duplicates?
19. **Cross-store:** do MongoDB owner/outbox and Redis/Cassandra/Neo4j projections use idempotent consumers?
20. **Cancellation:** is cancel/timeout never treated as proof of rollback or non-dispatch?
21. **UNKNOWN_OUTCOME:** does the API expose `commandId`/receipt/status lookup or reconciliation?
22. **Resource cleanup:** do `usingWhen`/`doFinally` handle complete/error/cancel properly without blind compensation?
23. **Backpressure:** do flux demand/paging, max pages/bytes, and bounded queues match the workload?
24. **Concurrency:** is `flatMap` concurrency never mistaken for a global cap across requests/instances?
25. **Driver capacity:** are throttlers/pool configs, admission gates, and metrics in place?
26. **Context:** are principal/tenant/correlation IDs passed via Reactor Context properly without trusting client-supplied headers?
27. **Observability:** are subscriptions, I/O attempts, SDK retries, commits, already-applied, and cancellations measured separately?
28. **Error taxonomy:** are duplicates, stale updates, conditional-not-met, timeouts, overloads, and authorization kept distinct?
29. **Tests:** do `StepVerifier` tests check 0/1/2 subscriptions, eager/lazy, `retry`/`repeat`, and timeout/cancel?
30. **Integration:** are real MongoDB/Redis/Cassandra/Neo4j, broker redelivery, and concurrent writers tested?
31. **Security:** do logs/metric labels avoid leaking `orderId`, tokens, PII, or sensitive query payloads?
32. **Rollout:** is there a rollback/reconciliation plan when migrating from imperative to reactive and attempt behavior shifts?

## 30. Key Takeaways

**Creating a `Mono` or `Flux` does not necessarily execute I/O.** With cold sources, **subscription** typically triggers work; subscribing again, `retry`, or `repeat` can re-run it. Yet assembly-time Java code, `Mono.just(operation())`, and already-initiated `CompletableFuture`/`CompletionStage` instances can **start work before subscription**. Therefore trace the **actual source**, not merely the return type.

In Spring WebFlux, **compose and return the publisher**, letting the framework or consumer boundary own subscription; never manually `subscribe()` just to log or "make sure it saved." When integrating async Cassandra, use `Mono.fromCompletionStage(() -> session.executeAsync(...))` when per-subscription creation is truly wanted; with reactive Neo4j, tie session creation/closing to `usingWhen`; with reactive MongoDB/Redis, guard against repeated inserts/counters.

**One subscription does not guarantee one business effect.** HTTP retries, broker redeliveries, SDK retries, transaction callback retries, and concurrent workers can all act together. Use **stable `commandId`/`eventId`, unique constraints, conditional writes/version guards, idempotent receipts, transactional outboxes, and reconciliation**. Backpressure, concurrency limits, and timeouts help systems survive load; they do not replace invariants.

A sound reactive design must answer **when I/O starts, who subscribes and consumes results, how many times an operation can run, and what proves the business effect stays valid under repetition**.

### Official Documentation for Version Verification

- [Project Reactor — Hot versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html)
- [Project Reactor — Mono API: defer, fromFuture, cache, retry](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Project Reactor — Flux API: flatMap, usingWhen, repeat](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Spring Framework — WebFlux controller return types](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html)
- [Spring Data MongoDB — Reactive transactions and ClientSession](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html)
- [Spring Data MongoDB — ReactiveMongoTemplate](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-api.html)
- [Spring Data Redis — Reactive Redis support](https://docs.spring.io/spring-data/redis/reference/redis/reactive.html)
- [Apache Cassandra Java Driver 4.x — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
- [Neo4j Java Driver — Reactive query and resource management](https://neo4j.com/docs/java-manual/current/reactive/)
- [Reactive Streams Specification](https://www.reactive-streams.org/)
