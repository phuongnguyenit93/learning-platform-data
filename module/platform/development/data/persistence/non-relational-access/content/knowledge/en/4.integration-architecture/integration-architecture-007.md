# Choosing Synchronous, Asynchronous, or Reactive Access by Execution Flow

## 1. The Architectural Question to Solve

When a Java application accesses MongoDB, Redis, Cassandra, or Neo4j, developers typically encounter three API styles:

- Call a method and **wait for it to return data**.
- Submit an operation and **receive the result later** via a callback or `CompletionStage`.
- Declare **a data stream and transformations** using `Publisher`, `Mono`, or `Flux`, then trigger processing when subscribed.

These three styles correspond to **synchronous**, **asynchronous**, and **reactive** access. They can serve the same business need, yet differ in how they occupy threads, structure control flow, propagate errors, manage load, and introduce complexity. No style is faster in every situation.

In the **Integration Architecture** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, the goal is not merely knowing driver APIs. You must choose an access model fitting the **end-to-end execution flow**, read/write characteristics, latency, throughput, transactions, consistency, scalability, and error handling. The examples below sit inside a Java application with application and adapter/repository layers.

After this lesson, you will be able to explain:

1. How synchronous, asynchronous, and reactive access differ in **completion timing, result representation, and resource usage**.
2. Why `CompletableFuture` does not guarantee non-blocking execution and `Flux` does not automatically create end-to-end backpressure across every data source.
3. When to keep repositories synchronous, use async clients, or build a full reactive pipeline.
4. What conditions must be checked for timeouts, cancellation, transactions, retries, and load pressure.
5. How to choose drivers and API models for MongoDB, Redis, Cassandra, and Neo4j based on measured evidence.

## 2. Three Models Are Three Completion Contracts

### 2.1. Synchronous: Call and Receive the Result

~~~java
OrderView order = orderStore.findById(orderId);
~~~

Typically, the call returns only once a result is ready or throws an exception. With a **blocking database API**, the calling thread waits for I/O. This style has linear control flow, is easy to read and debug, and fits many HTTP request-response flows.

However, **synchronous** (one step completes before the next starts) and **blocking** (a thread is held while waiting) are distinct properties. A system can process HTTP requests sequentially in a synchronous style even if the adapter internally performs async I/O and awaits the result; conversely, a business flow can run sequentially via `thenCompose` without holding a thread while I/O waits.

### 2.2. Asynchronous: Receive a Handle to a Future Result

~~~java
CompletionStage<OrderView> pending = orderStore.findByIdAsync(orderId);
pending.thenAccept(order -> render(order));
~~~

The call returns before the operation finishes and provides a **completion signal**. In Java, `CompletionStage<T>` or `CompletableFuture<T>` typically represents **a single result or an error**. Follow-up steps are attached using `thenApply`, `thenCompose`, `handle`, `whenComplete`, and so on.

Crucially, `CompletableFuture.supplyAsync(() -> blockingDriver.find(...))` merely **offloads blocking onto another thread**; it does not turn the driver into non-blocking I/O. That can still be useful if backed by a well-bounded executor, yet it still consumes threads while waiting on the database.

### 2.3. Reactive: Declare a Pipeline with Stream Signals

~~~java
Mono<OrderView> pending = orderStore.findByIdReactive(orderId);
Mono<OrderView> response = pending.map(this::decorate);
~~~

`Mono<T>` represents zero or one value, completing empty or with an error. `Flux<T>` represents a sequence of zero to many values, either finite or continuous. In Project Reactor, typical pipelines **do not execute until subscribed**; frameworks like Spring WebFlux usually perform subscription on behalf of controllers.

Reactive Streams defines a **request(n)** protocol allowing subscribers to signal demand for more items. This supports **backpressure** provided the source and intermediate stages actually honor it. Never assume every driver, broker, or external API slows down properly according to `request(n)` without verifying.

### 2.4. Direct Comparison on Repository Contracts

| Criterion | Synchronous (commonly blocking) | Asynchronous | Reactive |
|---|---|---|---|
| Result | `T`, `Optional<T>`, or exception | `CompletionStage<T>`, callback | `Mono<T>`, `Flux<T>`, `Publisher<T>` |
| When call returns | After operation finishes | Returns a handle to future completion | Usually returns a pipeline description |
| Natural result count | Single call / already-fetched collection | Primarily one completion; composable across multiple | 0..1 or 0..N, including long-lived streams |
| Thread waits on I/O | Yes, if API is blocking | Not necessarily; depends on driver and implementation | Avoidable if the entire I/O path is non-blocking |
| Composition | `try/catch`, sequential calls | `thenCompose`, `allOf`, `handle` | `map`, `flatMap`, `concatMap`, `onErrorResume` |
| Load management | Bounded executor/pool, queues, timeouts | In-flight limits, queues, executors | Demand, bounded concurrency, prefetch, backpressure |
| Complexity | Low to moderate | Moderate, grows when composing many tasks | Higher if team is unfamiliar with pipelines, transactions, and tracing |

**Async is not synonymous with reactive.** A `CompletionStage` models a single future result; a `Publisher` additionally defines multi-item emission, subscriber demand, completion, and subscription cancellation. Meanwhile, “event-driven” messaging via Kafka/Redis Streams/brokers is a separate architectural concern: having independent messages and consumers **does not compel** Java code to use Reactor.

## 3. What Happens to Threads in Each Model

~~~mermaid
flowchart TB
    subgraph S["Synchronous with blocking driver"]
        S1["HTTP worker thread"] --> S2["Call repository"]
        S2 --> S3["Wait for database I/O on that thread"]
        S3 --> S4["Process result and return response"]
    end
    subgraph A["Asynchronous with non-blocking driver"]
        A1["HTTP handler"] --> A2["Initiate async operation"]
        A2 --> A3["Handler thread can return to pool"]
        A2 --> A4["I/O completion callback"]
        A4 --> A5["Continue processing result"]
    end
    subgraph R["Reactive end-to-end"]
        R1["HTTP handler creates Publisher"] --> R2["Framework subscribes"]
        R2 --> R3["Driver emits data per demand"]
        R3 --> R4["Operators transform / bound demand"]
        R4 --> R5["Framework writes response / stream"]
    end
~~~

The diagram illustrates orchestration models rather than prescribing which exact thread runs each callback. In reactive code, **operators do not run on separate threads by default**; `publishOn` and `subscribeOn` affect scheduling per framework rules. Java virtual threads can also allow blocking code to handle higher concurrency in some applications, yet they do not remove connection pool limits, database capacity bounds, or library pinning/blocking behavior.

**Real bottlenecks are usually shared resources:** database connections, RAM for results, deserialization CPU, disk I/O, network, concurrent queries, and queues. Reducing waiting threads improves concurrency density, not infinite database throughput.

### 3.1. Example Concurrency Capacity Calculation

Suppose a steady-state system completes 2,000 reads/second, and each operation remains in the measured boundary for 75 ms on average.

\[
N \approx \lambda W = 2,000 \times 0.075 = 150
\]

By Little's Law, roughly **150 operations are in flight in the system on average**. With a blocking driver, concurrent operations may be capped by workers and connections. With async/reactive, fewer threads may be parked waiting, yet **150 operations still occupy resources in the driver and database**. This relates steady-state averages; it does not predict p99 latency or give an exact pool-size formula.

If traffic jumps from 2,000 to 10,000 operations/second while the database can complete only 3,000, queues will grow or requests will be rejected. Switching to `Flux` does not erase that limit; you need **admission control, bounded concurrency, and backpressure**.

## 4. Choosing by Business Flow Rather Than Framework Name

### 4.1. When Synchronous Often Fits Best

Consider an internal admin API handling a few hundred requests/s, where each request reads one record by ID, checks permissions, and updates an aggregate via a straightforward transaction. Spring MVC + synchronous repositories fit well because:

- Sequential code mirrors business sequencing directly.
- Transactions, exception handling, tracing, and debugging follow familiar call stacks.
- The team already has operational and testing practices for synchronous paths.
- Real traffic meets SLOs with appropriate pool and connection settings.

Optimization should start with **keys/indexes, round-trip counts, payload size, timeouts, and pools**. Picking reactive just to shave a few milliseconds off an already fast query rarely solves the real problem.

### 4.2. When Asynchronous Helps

A use case needs to query multiple **independent** stores to assemble a composite view. Using an async client allows I/O calls to overlap, then merges results once all finish.

For example: fetching stock from one service and reference pricing from a cache in the same request. If the two reads are independent, `thenCombine` can lower wait latency compared to sequential calls. However:

- Verify which parts are **truly independent**; if data must reflect the same consistent point in time, parallel reads may be wrong for the business.
- Every branch needs a timeout and error classification.
- Concurrency must be bounded; spawning unbounded futures can overload systems.
- If both branches are blocking and offloaded to separate pools, measure net gains after accounting for thread and queue overhead.

### 4.3. When Reactive Helps

Reactive fits when the **execution path** involves heavy non-blocking I/O, high concurrency, or **streaming** data processing:

- HTTP streaming/SSE/WebSockets pushing continuous updates.
- Consuming a MongoDB change stream or event source exposing a Publisher.
- Querying multi-page datasets, processing incrementally, and streaming results instead of buffering everything in RAM.
- A WebFlux service already running reactive end-to-end with adapters backed by matching reactive drivers.

These scenarios **can** also be solved with async or other event-driven architectures; reactive shines when Publisher contracts and backpressure bring tangible benefits and the team can handle cancellation, errors, and pipeline observability.

### 4.4. Selection Guide Table

| Requirement / constraint | Initial preference | Verify before committing |
|---|---|---|
| Simple CRUD, moderate load, linear transactions | **Synchronous** | p99, pools, query plans, and operability |
| Multiple independent I/O calls merged into one result | **Async** | Whether driver is truly non-blocking or uses worker pools, in-flight bounds |
| HTTP streaming or long-lived change streams | **Reactive/streaming** | Demand, cancellation, resume tokens, durability, and backlogs |
| Large batch workloads needing bounded concurrency | **Bounded async** or **reactive** | Useful ops/sec, memory, partial failures, retries |
| HTTP and repository layers already fully reactive | **Reactive end-to-end** | Zero hidden blocking, transaction/context propagation |
| Dependent on an SDK with blocking-only APIs | **Synchronous** or bounded-scheduler bridge | Queues, timeouts, worker capacity; never block event loops |
| Post-commit event emission and read-model updates | **Event-driven**, consumer internal style sync/async/reactive | Outbox, delivery semantics, idempotency, ordering, replay |

These are **starting points**, not rigid mandates. An application can use synchronous repositories for commands and reactive read models for another stream if boundaries are cleanly designed and thoroughly tested.

## 5. Choosing Drivers/APIs for Each NoSQL Store

A database can have multiple client styles. What matters is choosing the right **API, library version, needed features, and execution model**.

| Datastore | Synchronous | Asynchronous | Reactive/streaming | Design notes |
|---|---|---|---|---|
| **MongoDB** | MongoDB Java Sync Driver, Spring Data `MongoTemplate` | Async interfaces/callbacks depending on driver and API generation; bridge if needed | MongoDB Reactive Streams Driver, Spring Data `ReactiveMongoTemplate` | Keep sync and reactive clients clearly separated; check transactions/sessions, change streams, pools, and read/write concerns |
| **Redis** | Jedis or Lettuce sync API, Spring Data Redis | Lettuce async API (`RedisFuture` / `CompletionStage`) | Lettuce reactive API, Spring Data Reactive Redis | Redis commands are fast, yet hot keys, eviction, and cache misses still impact p99 |
| **Cassandra** | Java Driver with `CqlSession.execute` | `CqlSession.executeAsync` returning `CompletionStage<AsyncResultSet>` | Reactive APIs or Reactor adapters depending on driver/library | Prepared statements, paging, partition keys, consistency levels, and in-flight limits |
| **Neo4j** | Neo4j Java Driver sync API | Async APIs per driver version and chosen abstraction | Neo4j reactive API or Spring Data Neo4j reactive repositories | Manage transaction/session lifecycles properly; consume full results and measure graph traversal costs |

Exact features vary by **driver version**. During implementation, consult API documentation for your exact version and Spring Framework/Boot integration support; the table highlights technological directions rather than guaranteeing every method exists in every release.

### Architectural Boundaries Should Expose Completion Contracts

Example for the same need to read an order:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletionStage;
import reactor.core.publisher.Mono;

record OrderView(String orderId, String status) {}

interface BlockingOrderReader {
    Optional<OrderView> findById(String orderId);
}

interface AsyncOrderReader {
    CompletionStage<Optional<OrderView>> findById(String orderId);
}

interface ReactiveOrderReader {
    Mono<OrderView> findById(String orderId);
}
~~~

These three separate ports illustrate **semantics**; you do not create all three in every project. `Optional.empty()` represents not-found in sync/async APIs; `Mono.empty()` corresponds to it in reactive. I/O errors must remain I/O errors rather than being converted into “not found.”

If a controller returns `Mono<ResponseEntity<OrderView>>`, a port returning `Mono<OrderView>` integrates more directly. If a command handler executes synchronous transactions with `MongoTemplate`, choosing a blocking port can be simpler with fewer conversions.

## 6. Java Example: Synchronous Access with MongoDB

This illustration uses Spring Data MongoDB with `MongoTemplate` and an entity mapped to a collection. Calling `findById` is **blocking**; the method returns only when a result or error arrives.

~~~java
import java.util.Optional;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("orders")
record OrderDocument(@Id String id, String status) {}

final class MongoBlockingOrderReader implements BlockingOrderReader {
    private final MongoTemplate template;

    MongoBlockingOrderReader(MongoTemplate template) {
        this.template = template;
    }

    @Override
    public Optional<OrderView> findById(String orderId) {
        OrderDocument doc = template.findById(
            orderId, OrderDocument.class
        );
        return Optional.ofNullable(doc)
            .map(row -> new OrderView(row.id(), row.status()));
    }
}
~~~

Advantages: short control flow; exceptions propagate naturally up the call stack. Drivers and connection pools should be **created once and managed via dependency injection**, never instantiating a new `MongoClient` per request.

An application serving 5,000 requests/s with a blocking driver can still perform well if thread pools, database resources, and queries are sized properly. If connection wait queues grow, optimizing `_id` lookups or pool sizes often helps more than switching to reactive.

**Transaction note:** for multiple MongoDB operations needing atomicity together, transactions must be managed via properly configured sessions/transaction managers. Calling two `save` commands sequentially in a Java method **does not automatically place them in one transaction**.

## 7. Java Example: True Asynchronous Access via Redis Lettuce

Lettuce provides async commands returning `RedisFuture` (compatible with `CompletionStage`). The following reads an order summary by key, handles empty values, and maps to a business result:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletionStage;
import io.lettuce.core.api.async.RedisAsyncCommands;

final class RedisAsyncOrderStatusReader {
    private final RedisAsyncCommands<String, String> commands;

    RedisAsyncOrderStatusReader(
        RedisAsyncCommands<String, String> commands
    ) {
        this.commands = commands;
    }

    CompletionStage<Optional<OrderView>> findById(String orderId) {
        String key = "order:status:" + orderId;
        return commands.get(key).thenApply(raw ->
            Optional.ofNullable(raw)
                .map(status -> new OrderView(orderId, status))
        );
    }
}
~~~

Here `commands.get(key)` initiates an async operation via the client. `thenApply` runs when the result arrives, without needing a dedicated thread parked waiting on Redis. Manage the Lettuce connection as a shared dependency aligned with application configuration.

**Combining independent I/O operations** can use `thenCombine`:

~~~java
CompletionStage<Optional<OrderView>> fromCache =
    cacheReader.findById(orderId);
CompletionStage<Optional<String>> fromOtherSource =
    sourceReader.findSummaryAsync(orderId);

CompletionStage<String> combined = fromCache.thenCombine(
    fromOtherSource,
    (cached, summary) -> cached.map(OrderView::status)
        .or(() -> summary)
        .orElse("UNKNOWN")
);
~~~

This snippet is valid **only if the two sources do not need to be read at the same consistent point in time**. Never use a cached summary to make business decisions on payments, permissions, or inventory when an authoritative source must be consulted.

### 7.1. Where Do Async Chains Commonly Go Wrong?

`thenApply` transforms a value directly upon completion; `thenCompose` fits when the next step also returns a `CompletionStage`. Avoid calling `join()`/`get()` inside async orchestration, as that turns the caller into a blocking wait point.

In particular:

- **Timeouts** on a Future are typically client-side decisions. Completing exceptionally or cancelling does not guarantee the server command was aborted; a write command may already have been applied.
- **Retries** are safe only after classifying errors and verifying idempotency. Never auto-retry counter increments, transfers, or new-record creates lacking deduplication keys.
- **CPU-heavy callbacks** can stall driver callback threads or event loops. Offload heavy CPU work to dedicated executors and bound queues.
- **Fanning out many Futures** must bound in-flight operations. Creating 100,000 futures does not equate to usefully executing 100,000 commands simultaneously.

Lettuce `RedisAsyncCommands` is an example of an async client, yet **not every method returning a Future uses non-blocking I/O**; always verify how the driver executes it.

## 8. Java Example: Reactive Access with Spring Data MongoDB

Suppose an API uses Spring WebFlux and queries orders from MongoDB through `ReactiveMongoTemplate`. The adapter returns `Mono<OrderView>`:

~~~java
import java.time.Duration;
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import reactor.core.publisher.Mono;

final class MongoReactiveOrderReader implements ReactiveOrderReader {
    private final ReactiveMongoTemplate template;

    MongoReactiveOrderReader(ReactiveMongoTemplate template) {
        this.template = template;
    }

    @Override
    public Mono<OrderView> findById(String orderId) {
        return template.findById(orderId, OrderDocument.class)
            .map(doc -> new OrderView(doc.id(), doc.status()))
            .timeout(Duration.ofMillis(300));
    }
}
~~~

With the MongoDB Reactive Streams Driver underneath, the pipeline avoids blocking the HTTP event loop waiting for results. `Mono.empty()` signals no matching order; `timeout` emits an error once the duration elapses, yet **does not prove the database stopped executing**.

The controller can translate it directly into an HTTP response:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
final class OrderController {
    private final ReactiveOrderReader reader;

    OrderController(ReactiveOrderReader reader) {
        this.reader = reader;
    }

    @GetMapping("/orders/{id}")
    Mono<ResponseEntity<OrderView>> get(
        @PathVariable("id") String id
    ) {
        return reader.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
~~~

The framework subscribes to the returned `Mono`. **Never call `subscribe()` manually inside a service** to spawn unmanaged “background” tasks: doing so loses error handling, tracing, transaction context, and completion signaling back to callers.

The snippets in sections 5–8 are fragments for comparison; real integration requires declaring dependencies, configuring drivers/beans, validating input data, and mapping exceptions to appropriate HTTP statuses.

### 8.1. Distinguishing Mono and Flux

`Mono<OrderView>` represents at most one order, fitting `findById`. A list query can return `Flux<OrderView>`, allowing incremental consumption:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import reactor.core.publisher.Flux;

Flux<OrderView> recentOrders(
    ReactiveMongoTemplate template,
    String customerId
) {
    Query query = Query.query(
        Criteria.where("customerId").is(customerId)
    )
        .with(Sort.by(Sort.Direction.DESC, "createdAt"))
        .limit(100);

    return template.find(query, OrderDocument.class)
        .map(doc -> new OrderView(doc.id(), doc.status()));
}
~~~

This example assumes the `orders` collection has `customerId`, `createdAt`, and a supporting index; real entities must declare/map all required fields. `limit(100)` keeps result sizes finite. When stable pagination is required, add a tie-breaker key (such as `_id`) to the sort and design an appropriate cursor.

`Flux` **does not make queries cheaper by itself**. The database still performs all work needed to filter/sort; the driver fetches in batches and maintains buffers. Measure memory, bytes fetched, time-to-first-item, and total completion time.

## 9. Backpressure: Controlling Flow When Producers Outpace Consumers

Suppose a MongoDB change stream or event stream emits items faster than projections can be written to Cassandra. If the consumer keeps pulling unboundedly and holding every item in RAM, queues grow and memory exhausts.

Reactive Streams allows subscribers to **request specific item counts**, and Reactor offers operators to bound in-flight work:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record OrderEvent(String eventId, String orderId, String status) {}

interface ReactiveProjectionWriter {
    // Adapter must guard against duplicate writes by eventId or version.
    Mono<Void> upsertIdempotently(OrderEvent event);
}

final class ProjectionPipeline {
    private final ReactiveProjectionWriter writer;

    ProjectionPipeline(ReactiveProjectionWriter writer) {
        this.writer = writer;
    }

    Flux<OrderEvent> apply(Flux<OrderEvent> events) {
        return events.flatMap(
            event -> writer.upsertIdempotently(event)
                .thenReturn(event),
            16, // max concurrent inner publishers
            1   // prefetch per inner publisher
        );
    }
}
~~~

Here `flatMap` permits concurrent writes and may emit results **out of input order**. If per-aggregate ordering matters, partition/key streams or use `concatMap`/keyed dispatch where appropriate. `flatMapSequential` preserves emission order at the cost of buffering and other trade-offs.

**The limit of 16** bounds only concurrent inner publishers inside the pipeline; it does not automatically mean the broker, socket, or database shares that bound. Verify:

- Does the source honor demand, or does it keep pushing into an internal queue?
- Does the writer driver have its own connection/in-flight request bounds?
- How are buffers, prefetch, concurrency, and overflow policies configured?
- If the consumer crashes, where are offsets/resume tokens/acks durably stored?
- If a write partially completes before disconnect, are retries idempotent?

**Never use unbounded `onBackpressureBuffer()` as a default fix.** An unbounded buffer merely shifts the bottleneck from throughput into RAM exhaustion; establish limits, rejection policies, or durable backlogs at the broker/source.

### 9.1. Query Result Streams Differ from Event Streams

Two forms easily confused:

1. **Streaming query results:** data already sits in the database; client receives batches/items—e.g., querying orders as `Flux<OrderView>`. The stream has an end.
2. **Change/event streams:** client receives continuous changes over time—e.g., MongoDB change streams or Redis Streams consumers. The stream may be unbounded and requires durable consumption checkpoints to resume after failures.

For change streams, **subscription alone does not replace a checkpoint/resume-token strategy**. If a stream feeds durable projections, define when progress is committed relative to when projection writes succeed.

## 10. Transactions and Consistency Across Flows

### 10.1. Transaction Boundaries

In traditional Java, a synchronous transaction can be managed via JDBC or a thread-bound transaction manager. With MongoDB, Neo4j, or transaction-capable stores, use a **transaction/session compatible with your chosen driver and execution model**.

Reactive stacks often store transaction context in **Reactor Context** rather than `ThreadLocal`. Therefore:

- Do not assume `@Transactional` backed by an imperative transaction manager automatically covers reactive operations.
- Use reactive transaction managers/operators matching the store and Spring configuration.
- Never spawn detached subscriptions inside a transaction pipeline; doing so detaches work from the intended transaction context.
- For Cassandra, understand exact atomicity/consistency semantics and lightweight transactions when using conditional writes; do not assume JDBC-style multi-row ACID behavior.
- For Redis, individual commands have per-command atomicity, while multi-command transactions/scripts follow Redis semantics; async/reactive APIs do not create cross-store transactions.

**Asynchronous does not mean distributed transactions.** Writing MongoDB and then sending to a broker or updating Redis are two independent outcomes without a coordination protocol. To emit events post-commit, use transactional outbox and idempotent consumers.

### 10.2. Parallel Reads Can Violate Business Invariants

Suppose a dashboard combines balance and credit limit. Running two async queries in parallel shortens wait time, yet if both figures must reflect **the exact same snapshot**, diverging update times across sources can produce inconsistent views. Design snapshots/versions or read paths backed by a consistent authoritative source.

Execution models **do not determine** write concern, read concern, consistency level, isolation, or data versioning. Those guarantees come from the storage engine, topology, operation configuration, and business contracts.

## 11. Timeouts, Cancellation, Retries, and Errors: Defined by Business Outcomes

### 11.1. Distinguish States First

| Situation | Meaning of outcome | Handling approach |
|---|---|---|
| Data not found | Query completed, no matching record | `Optional.empty()`, `Mono.empty()`; return 404 per API |
| Timeout | Client received no completion within budget | Unknown whether server executed command; observe and handle conditionally |
| Connection lost | Client cannot reach server | Bounded retry with backoff if safe; verify state when needed |
| Update/version conflict | Data changed or condition no longer holds | Return conflict, refresh data, or prompt user retry |
| Overload | Pools/queues/concurrency exceeded | Backpressure, rate limiting, fail fast, or controlled degradation |
| Type/schema mismatch | Adapter cannot map data | Emit data error, manage migrations; do not retry infinitely |

**Cancellation** signals lack of further interest in the result; it does not reliably roll back a command already sent to the database. If an HTTP client closes its connection mid-order-write, the server may still commit.

### 11.2. Retries Must Rely on Idempotency

A risky example:

~~~text
Client -> increment view count with Redis INCR -> timeout
Client -> retry INCR                            -> view count may increment twice
~~~

To avoid this bug, introduce an event ID/command ID with deduplication, or switch to conditional operations with verifiable outcomes. For read-only queries, retries are usually simpler yet still need overall timeouts, attempt caps, and protection against retry storms during outages.

When using Reactor, `retryWhen` or `onErrorResume` **must not swallow all exceptions to return default data**. Classify transient errors, cap retry counts, apply backoff, and preserve diagnostic details. With `CompletionStage`, handle exceptional completions and bind them to the request lifecycle.

### 11.3. Multi-Layer Timeouts Need a Shared Budget

Suppose an API has a 500 ms SLA and runs two sequential database commands. Setting a 500 ms timeout on each command lets total latency exceed the budget. Propagate a **deadline or remaining budget** from the API through the application to adapters when supported by your stack.

In distributed systems, separate:

- **Server operation timeout** (where supported by driver/database).
- **Client request deadline / read timeout**.
- **Connection acquisition timeout**.
- **End-to-end API timeout**.

Each behaves differently; merely raising timeouts to “fix” p99 increases in-flight wait queues and resource exhaustion.

## 12. Preventing Hidden Blocking in Reactive Code

A dangerous bug is calling a blocking repository straight on the HTTP event loop:

~~~java
// Wrong: blockingStore.findById(...) executes immediately right here:
Mono<Optional<OrderView>> wrong =
    Mono.just(blockingStore.findById(orderId));
~~~

`Mono.just` accepts an **already computed value**, so the DB call executes eagerly before the pipeline is even assembled. If this code runs on an event loop, it blocks the event loop.

If the driver cannot yet be replaced, build a bounded bridge:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Optional<OrderView>> bridged = Mono.fromCallable(
        () -> blockingStore.findById(orderId)
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

This **offloads blocking I/O onto a suitable scheduler**, still consuming a worker thread while waiting on the database and subject to scheduler capacity/queue bounds. Monitor queued tasks, timeouts, and database pressure. Never treat this as equivalent to a true reactive driver.

Similarly, calling `.block()` or `.toFuture().join()` inside a WebFlux pipeline breaks non-blocking execution at that point. Crossing between reactive and imperative worlds should happen at **explicit boundaries**, with full awareness of scheduling, transactions, and error propagation.

Heavy CPU-bound conversions or large cryptographic operations can also stall event loops even without I/O. Profile before shifting schedulers: thread switches are not free, and each scheduler serves a specific purpose.

## 13. Observability, Testing, and Performance Evaluation

### 13.1. Compare Models Against Equivalent Business Outcomes

To compare sync, async, and reactive fairly, hold constant:

- **Same workload:** read/write ratio, hot keys, payload sizes, key distributions, operations per request, and cache hit/miss ratios.
- **Same data constraints:** freshness, read/write concern, consistency levels, durability, and equivalent transactional guarantees.
- **Same latency scope:** API and repository p50/p95/p99; measure *completed* throughput, not merely submitted requests.
- **Same topology:** node counts, regions, networking, TLS, replicas, and comparable instance sizes.
- **Same failure scenarios:** node loss, timeouts, disconnects, slow consumers, retries, and overload.

Never compare an in-memory Redis cache hit against a durable MongoDB transaction and conclude “async is faster than sync.”

### 13.2. Particularly Useful Metrics

| Metric | Why it matters |
|---|---|
| API and repository **p95/p99** | Distinguishes user experience from I/O time |
| **Completed RPS**, error rate | Measures successfully finished work |
| **In-flight requests/operations** | Reveals concurrency pressure |
| **Queue length, pool acquisition time** | Detects client/driver saturation |
| **Event-loop delay and blocked threads** | Exposes hidden blocking in reactive stacks |
| **Buffer/prefetch, backlog, oldest message age** | Spots producers outpacing consumers |
| **Retry/timeout/cancel counts** | Flags retry storms and misconfigured deadlines |
| **Database execution, scan/index usage, returned size** | Pinpoints root causes in query paths |

When instrumenting, use bounded tags like `operation`, `database`, and `outcome`; avoid `userId` or `orderId` tags that explode cardinality and risk data leaks. In async/reactive paths, trace contexts jump threads; integrate proper context propagation rather than relying implicitly on `ThreadLocal`.

### 13.3. Test Behavior, Not Just Outputs

Beyond checking return values, verify:

1. **Timeouts and cancellation:** when clients abort, do connections or tasks leak?
2. **Error propagation:** 404 differs from exceptions, and exceptions are never swallowed.
3. **Bounded concurrency:** when 10,000 events arrive quickly, concurrent work stays bounded.
4. **Ordering/idempotency:** consumers handle duplicate or out-of-order events properly per domain rules.
5. **Transaction scope:** operations requiring a shared transaction truly use the right manager/session/context.
6. **Replay/stream restart:** mid-stream failures resume/checkpoint cleanly.

With Reactor, `StepVerifier` helps assert signal ordering, empty results, errors, and completion. With `CompletionStage`, test success/failure completions and timeouts. Load tests need tools generating representative **arrival rates**, tracking tail latency, and avoiding coordinated omission.

## 14. A Practical Decision Process

~~~mermaid
flowchart TD
    A["Describe use case and access pattern"] --> B{"Long-lived multi-item stream or true streaming?"}
    B -- "Yes" --> C{"Does source/driver support Publisher and proper demand?"}
    C -- "Yes" --> D["Evaluate reactive end-to-end"]
    C -- "No" --> E["Evaluate streaming/consumer with bounded queue and checkpoints"]
    B -- "No" --> F{"Many independent I/Os or high concurrency?"}
    F -- "Yes" --> G{"Non-blocking client and bounded in-flight available?"}
    G -- "Yes" --> H["Evaluate async or reactive fitting current architecture"]
    G -- "No" --> I["Keep synchronous or bridge with bounded executor"]
    F -- "No" --> J["Prefer simple synchronous design"]
    D --> K["Benchmark against SLOs, correctness, failures, and ops"]
    E --> K
    H --> K
    I --> K
    J --> K
    K --> L["Select option meeting requirements at right cost"]
~~~

First, agree on **business contracts** before debating APIs:

1. How many read/write operations occur? Single-record lookup, multi-record query, or continuous stream?
2. How accurate and fresh must results be? Which steps must a transaction cover?
3. Where are SLAs/SLOs measured; what p99 is required under peak load?
4. How long may each call wait? Who handles retries, cancellation, and idempotency?
5. Is the current bottleneck threads waiting on I/O, connections, the database, the network, or the query itself?
6. Which model can the team reliably operate and debug?

Change execution models only when doing so solves a real bottleneck or supports a specific processing flow.

## 15. Comprehensive Exercise

**Context:** A Java e-commerce platform has four components:

- **MongoDB:** authoritative orders store; API creates orders and updates statuses.
- **Redis:** order summary cache by `orderId`; 30-second TTL.
- **Cassandra:** high-throughput behavioral event ingestion stored by `customerId` and time range.
- **Neo4j:** user–product relationship path queries for recommendations.

Assumed requirements: order-read API must respond within 150 ms at p99 under 2,000 RPS peak load; order updates must enforce state transition rules; behavioral events arrive in bursts and may be processed with a few minutes of lag; UI displays order changes immediately after the user clicks save.

**Tasks:**

1. Choose sync, async, or reactive for **four access paths**: updating order status; reading order cache; ingesting/batching behavioral events; streaming dashboard updates. Justify choices and state conditions that would change them.
2. Trace controller → application → port → adapter → driver → database and mark start/end timing points to measure p99.
3. Describe handling when Redis times out after sending GET, when a Cassandra consumer finishes writing before acking, and when a MongoDB update commits but the HTTP client disconnects.
4. Design a concurrency/backpressure limit for event ingestion to avoid unbounded queues.
5. Name **three technical metrics** distinguishing “thread starvation” from “overloaded database” and “slow consumer.”

**Conditional solution hints:**

- **Order updates:** a synchronous command handler with clear transactions/sessions is a sensible starting point. Reactive transactions can work if the whole app is reactive and the driver supports exact semantics. Both need versioning/idempotency and an authoritative source.
- **Redis cache:** a simple sync read path may be fast enough; Lettuce async helps if the API fans out multiple I/Os and runs short on waiting threads. Cache misses need source fallback with explicit timeouts/budgets.
- **Cassandra event ingest:** use async with bounded in-flight requests or reactive with bounded concurrency; if backed by a broker, ensure checkpoints, retries, duplicate-event handling, backlog monitoring, and suitable partitioning.
- **Dashboard streaming:** `Flux`/SSE or an equivalent streaming mechanism helps if continuous updates occur. Handle subscription cleanup, reconnect resumption, and client push-rate limits.
- **Immediate post-update display:** the client can use the committed state returned by the command, or read the authoritative source / wait until projections reach the required version. Never assume Redis has synced instantly.

These proposals must be validated under realistic loads, indexes, payload sizes, transaction/consistency levels, and actual driver resources.

## 16. Key Takeaways

**Synchronous** suits linear business flows and is often the right choice when it meets load targets. **Asynchronous** coordinates I/O work without parking a thread per operation when the driver is genuinely non-blocking. **Reactive** adds stream contracts, demand signaling, transformations, and streaming control, while requiring end-to-end handling of backpressure, cancellation, and context.

Choose an access model based on **business semantics, workload shape, real driver support, operability, and measured data**. MongoDB, Redis, Cassandra, and Neo4j offer different access mechanisms, yet the core principle holds across all of them: read/write paths must preserve correctness, bound resources, surface errors faithfully, and meet the latency, throughput, scalability, and cost needs of the Java application.
