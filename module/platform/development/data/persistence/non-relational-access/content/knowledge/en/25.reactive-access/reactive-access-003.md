# Choosing Synchronous or Reactive Clients Based on Application Processing Flows

The **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module examines how Java applications access NoSQL data models: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). When implementing an API, batch job, or event stream, developers must choose **how to communicate with the datastore**: wait for the result on the calling thread (synchronous), receive the result asynchronously, or process a stream of data using the reactive model. Each choice brings contracts around threads, latency, concurrency, backpressure, transactions, and error handling.

In the **Asynchronous and Reactive** chapter, the direct question is not "Is Reactive newer and faster?" but rather:

> **How much concurrent pending I/O does the application processing flow require, does it return one or multiple elements, what threading model does the framework use to manage requests, is the driver genuinely non-blocking, and what load-control/transaction protocol is appropriate?**

A REST endpoint looking up an Order by ID can use synchronous Java very effectively. A WebFlux system maintaining tens of thousands of I/O-waiting connections can benefit from **end-to-end reactive** if every waiting operation avoids blocking the event loop. A simple batch job might choose a sync driver with Java 21 virtual threads instead of building complex reactive pipelines. No single choice fits every application.

Lesson objectives:

- Distinguish **blocking synchronous**, **asynchronous/future-based**, and **Reactive Streams**; do not equate "asynchronous" with "has backpressure."
- Choose clients for **MVC, WebFlux, scheduled jobs, multi-store fan-out, streaming, CPU-heavy workloads**, and operational limits.
- Know where `Mono`, `Flux`, and `CompletionStage` fit; understand **cold publishers**, subscription, cancellation, schedulers, and demand.
- Use appropriate clients for MongoDB, Redis, Cassandra, and Neo4j without accidentally turning the event loop into a blocking thread.
- Set clear boundaries for **timeouts, retries, idempotency, transactions, consistency, and indeterminate commit outcomes**.
- Design benchmarks and tests for semantics, functionality, concurrency, backpressure, and service degradation.

Examples target Java 17/21, Spring MVC or Spring WebFlux, Project Reactor, and the respective Java drivers. Exact driver APIs can change across versions; verify the **exact** dependency/server versions before applying code. Examples use MongoDB, Redis, Cassandra, and Neo4j as **stores that can coexist**, without claiming a single cross-store transaction across all four when using reactive.

## 1. A Problem Rooted in a Real Processing Flow

Suppose an e-commerce application exposes an endpoint:

~~~text
GET /tenants/{tenantId}/orders/{orderId}/overview

1. Authenticate actor and tenant.
2. Read Order from MongoDB.
3. Read cache status and rate-limit hints from Redis.
4. Read recent OrderEvents from Cassandra.
5. Read the Customer -> Order -> Courier graph in Neo4j.
6. Apply business policy, map DTO, and return JSON.
~~~

Here:

- `Order` is the authoritative entity in MongoDB; finding no Order after a successful query can mean `NotFound`.
- Redis cache may lack the key even when the Order exists; a cache miss is **not** `Order NotFound`.
- Cassandra event history and Neo4j relationships may be **lagging** read models; a missing event or edge does not prove the transaction did not occur.
- If a request performs a mutation (placing an order, reserving inventory, granting permissions), choosing reactive does not replace **authoritative source, version/conditional writes, and idempotency** controls.

Two implementations can both be functionally correct:

~~~text
A. Imperative / synchronous
HTTP thread
  -> mongo.findById (wait)
  -> redis.get (wait)
  -> cassandra.execute (wait)
  -> neo4j.executeRead (wait)
  -> build DTO -> return

B. Reactive / non-blocking
HTTP event loop
  -> subscribe pipeline
  -> MongoDB publisher ------+
  -> Redis publisher --------+--> combine results
  -> Cassandra async --------+
  -> Neo4j publisher --------+
  -> map DTO -> write HTTP response on demand
~~~

Model B can execute **independent** I/Os concurrently, but doing so requires concurrency limits, handling empty/error results, and identifying **where data dependencies lie**. If Neo4j may only be read after confirming the Order belongs to the tenant, do not blindly fan out and leak information before authorization.

## 2. Three Access Models to Distinguish

### 2.1. Synchronous (Synchronous/Blocking)

~~~java
OrderRecord order = orderDao.findById(tenantId, orderId);
String cachedStatus = redisDao.getStatus(tenantId, orderId);
return mapView(order, cachedStatus);
~~~

At the API level, `findById` returns only after the operation finishes or fails. The calling Java thread **waits**; with traditional synchronous drivers it can block during I/O. Advantages include linear logic, readable stack traces, clear `try/catch`, and straightforward use in Spring MVC and legacy Java libraries.

Disadvantage: if each request holds a **platform thread** while waiting on the network, high concurrency can increase thread counts, stack memory, context switching, and queueing. However, **blocking does not always mean slow**; many applications achieve strong throughput/SLAs with sync clients and bounded concurrency.

### 2.2. Future/CompletionStage-Based Asynchronous

~~~java
CompletionStage<OrderRecord> orderStage =
    orderDao.findByIdAsync(tenantId, orderId);

CompletionStage<OrderView> viewStage =
    orderStage.thenApply(this::mapView);
~~~

The call returns a **handle to a future result** without necessarily making the calling thread wait. Code composes callbacks/stages for subsequent processing. `CompletionStage<T>` represents **a single result or error**; by itself it provides no demand/backpressure protocol for millions of elements.

Important: an "async" API might use a genuinely non-blocking driver, or simply offload a blocking function onto a thread pool. **A method named `findAsync` is not enough to prove no blocking I/O remains.**

### 2.3. Reactive Streams

~~~java
Mono<OrderRecord> oneOrder = repository.findById(orderId);

Flux<OrderEvent> events =
    repository.findEventsByOrderId(orderId);
~~~

In Reactor:

- **`Mono<T>`** represents 0–1 values, completion, or error.
- **`Flux<T>`** represents 0–N values, completion, or error.
- A `Publisher` is subscribed to by a `Subscriber` (`subscribe`); the subscription has **demand** via `request(n)` per the Reactive Streams contract.
- Operators `map`, `flatMap`, `filter`, `timeout`, and `retryWhen` compose processing and lifecycle control.

Reactive Streams describes a **stream and demand protocol**, not forcing all inner code to be non-blocking. A `Flux` built from blocking I/O on an event-loop thread will still stall the event loop. Conversely, a `CompletionStage` from a native async driver can be completely non-blocking even without Reactor.

### 2.4. Comparison Table

| Criterion | Sync/blocking | Async/Future | Reactive (Mono/Flux) |
| --- | --- | --- | --- |
| Result type | `T` / exception | `CompletionStage<T>` | `Publisher<T>`, `Mono<T>`, `Flux<T>` |
| Waiting for I/O | Calling thread usually waits | Caller gets a handle, need not wait | Subscriber/operator threads must not block if pipeline is non-blocking |
| Handling 0–N elements | Iterator/Collection/Stream | Needs separate paging/streaming API | `Flux` + demand |
| Standard Reactive Streams backpressure | No | Not built in | Yes at protocol-compliant Publisher/Subscriber boundaries |
| Composition complexity | Low for linear flows | Moderate, callback/exception chaining | Can be high, requires operator/scheduler understanding |
| Legacy blocking SDK interop | Direct | Via executor or async SDK | Via `boundedElastic` adapter, with limits |
| Debugging/stack traces | Usually intuitive | Callback-chain based | Needs observability/assembly hints/context |
| Transaction context | Usually thread/imperative framework | Must follow async API/context | Must use reactive transaction context |
| Best suited for | MVC, scripts, linear jobs | Single-result async calls | WebFlux, streams, coordinated multi-I/O |

Do not choose by counting occurrences of the keyword "async" in documentation. **Measure the workload**, check native drivers, framework threading models, and server limits.

## 3. I/O-Bound and CPU-Bound Differ

If a request spends most of its time **waiting for MongoDB, Redis, or Neo4j responses**, optimizing thread usage while waiting helps the server handle more concurrent requests. If a request spends most of its time **compressing data, hashing, parsing images, or processing graphs inside the JVM**, switching to reactive does not increase CPU capacity.

~~~text
I/O-bound request
  CPU: authorize/map     [###]
  Wait DB:              [------------]
  CPU: serialize                      [##]

CPU-bound request
  CPU: complex transform [###############]
  Wait DB:                               [-]
~~~

For I/O-bound workloads, many requests can **wait concurrently**. For CPU-bound workloads, core count remains the primary limit, and running thousands of CPU-heavy callbacks on the event loop can slow down the entire service.

### 3.1. Little's Law and Requests In Flight

In steady state, the **average work in progress** approximates:

\[
L \approx \lambda W
\]

Where `L` is the average number of requests/work items in flight, `λ` is throughput, and `W` is the time each item spends in the system. This is an estimation rule for reasoning about concurrency/latency, **not a formula proving reactive is faster**.

If an application receives many I/O requests and each waits long on the network, in-flight counts can be high. Sync on platform threads requires enough threads or queues; reactive can use fewer threads when I/O is truly non-blocking. Yet **DB connection pools, coordinator counts, Redis servers, MongoDB throughput, and resource quotas** still bound overall capacity.

### 3.2. Do Not "Fix" a Slow DB by Increasing Concurrency Infinitely

~~~text
1000 HTTP requests
  -> 1000 reactive subscriptions
       -> 1000 MongoDB queries
            -> connection pool queue
                 -> DB overload
~~~

Fewer threads do not mean the database can absorb infinite load. Cap in-flight operations, bulkheads, buffer sizes, timeouts/deadlines, and real backpressure to recipients; inspect both server metrics and client metrics.

## 4. Choose by Processing Flow, Not by Trend

| Application Flow | Default Option Worth Considering | Why |
| --- | --- | --- |
| Spring MVC CRUD, low latency, moderate concurrency | **Sync client** | Simpler code, easier transactions/debugging |
| Spring MVC with heavy blocking I/O, Java 21 | **Sync + virtual threads** or async per benchmark | Cuts waiting thread cost; avoids full-stack reactive |
| Spring WebFlux with non-blocking request path | **Native reactive client** | Avoids blocking event loop and composes `Mono`/`Flux` naturally |
| Single-value lookup with existing native async SDK | **CompletionStage** or `Mono` bridge | Avoids forcing every layer into reactive |
| Event/changelog streaming with demand/flow-control | **Reactive Streams/Flux** if driver supports | Multi-element transport, lifecycle/cancellation/backpressure |
| Bounded-concurrency batch ETL/CLI | **Sync/virtual threads or async** | Easy chunk/checkpoint control; reactive only if beneficial |
| Fan-out across 3–4 independent I/O sources | Async composition, `Mono.zip`, virtual threads, or structured orchestration | Overlaps latency, but requires limits and error control |
| CPU-intensive transformation | Bounded CPU pool/controlled parallelism | Keeps event loop unblocked; changing clients adds no cores |
| Legacy driver with blocking API only | Sync/virtual threads; reactive bridge with bounded scheduler | `Mono.fromCallable` does not make the DB driver non-blocking |
| Sensitive distributed transaction/commit | Choose by **authority/transaction semantics** first | `Mono`/`Flux` gives no cross-store atomicity |

### 4.1. Four Questions Before Switching Clients

1. Is the **entry point** thread-per-request, virtual-thread-per-task, or event-loop?
2. **Does the client truly have native non-blocking I/O?** Or is it a reactive wrapper running blocking work on a scheduler?
3. Is the **returned data** a single item, a bounded list, or a long-lived stream needing demand?
4. Which **business guarantees** are mandatory: exact `NotFound`, tenant ACL, transactions, idempotency, paging consistency, rollback, deadlines?

Answer these before selecting an API/driver. Rewriting an entire codebase from imperative to reactive just to remove one `.block()` rarely fixes the real bottleneck.

## 5. Spring MVC with Synchronous Clients: A Clear Linear Path

A Spring MVC application can use synchronous `MongoTemplate`:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import java.util.UUID;

record OrderView(String orderId, String status) {}

final class SynchronousOrderReader {
    private final MongoTemplate mongo;

    SynchronousOrderReader(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    OrderView read(String authorizedTenantId, String orderId) {
        Query query = Query.query(
            Criteria.where("_id").is(orderId)
                .and("tenantId").is(authorizedTenantId)
        );
        OrderDoc doc = mongo.findOne(query, OrderDoc.class);
        if (doc == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found");
        }
        return new OrderView(doc.getId(), doc.getStatus());
    }
}
~~~

`OrderDoc` is a project MongoDB entity class; the example assumes `getId()`, `getStatus()`, and `tenantId` mapping. In a real application, `authorizedTenantId` must come from a verified security context. Never let the client supply an arbitrary tenant and treat a scoped query as authorization.

Advantages: an HTTP handler/controller calls `reader.read(...)`, throws standard Java exceptions, relies on framework resource closing, and tests easily. A sync driver typically uses a pool, yet **each request waiting on I/O still occupies an execution thread** (unless a virtual-thread arrangement is configured).

### 5.1. When Sync Remains a Good Choice

- Concurrent request volume is modest, DB queries are fast, and SLOs are clear.
- Most dependencies are already blocking/imperative; switching to reactive complicates every layer.
- Workflows involve multiple state transitions needing clear transactions without a suitable native reactive client.
- Operations has good monitoring for thread pools and DB pools; benchmarks show no thread exhaustion.

**Never call sync code inside a WebFlux event loop inadvertently.** Calling the same `MongoTemplate.findOne` inside a reactive handler on the Netty event loop can block the thread serving many other requests.

## 6. Spring WebFlux: Returning `Mono` Without Blocking the Event Loop

With Spring Data MongoDB reactive, `ReactiveMongoOperations` can be used:

~~~java
import org.springframework.data.mongodb.core.ReactiveMongoOperations;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

final class ReactiveOrderReader {
    private final ReactiveMongoOperations mongo;

    ReactiveOrderReader(ReactiveMongoOperations mongo) {
        this.mongo = mongo;
    }

    Mono<OrderView> read(
            String authorizedTenantId, String orderId) {
        Query query = Query.query(
            Criteria.where("_id").is(orderId)
                .and("tenantId").is(authorizedTenantId)
        );
        return mongo.findOne(query, OrderDoc.class)
            .map(doc -> new OrderView(doc.getId(), doc.getStatus()))
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Order not found")));
    }
}
~~~

A WebFlux controller can return `Mono<OrderView>` directly; the framework registers a subscriber and writes the HTTP response when signals arrive. The controller **does not** need to call `subscribe()` or `block()`.

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

interface AuthorizedTenantResolver {
    // Implementation reads authenticated principal/Reactive SecurityContext.
    Mono<String> currentTenantId();
}

@RestController
final class OrderController {
    private final ReactiveOrderReader reader;
    private final AuthorizedTenantResolver tenantResolver;

    OrderController(ReactiveOrderReader reader,
                    AuthorizedTenantResolver tenantResolver) {
        this.reader = reader;
        this.tenantResolver = tenantResolver;
    }

    @GetMapping("/orders/{orderId}")
    Mono<OrderView> get(
            @PathVariable String orderId) {
        return tenantResolver.currentTenantId()
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "No authenticated tenant")))
            .flatMap(tenantId -> reader.read(tenantId, orderId));
    }
}
~~~

The controller snippet illustrates the **return type and authentication boundary**; `AuthorizedTenantResolver` must be genuinely implemented by the application via principal/`ReactiveSecurityContextHolder` or an equivalent authentication mechanism, never taking an arbitrary tenant from the client. If unauthenticated, the pipeline ends with 401 instead of querying the store under a default tenant. This avoids assuming a `ThreadLocal` is preserved across async hops.

### 6.1. `Mono.empty` Is Not a Database Error

`mongo.findOne(...)` completing with no document yields `Mono.empty()`; a query timeout, network failure, or codec mismatch terminates with an **error signal**. `switchIfEmpty` here only maps **empty to NotFound**; it does not swallow infrastructure errors.

Wrong:

~~~java
return mongo.findOne(query, OrderDoc.class)
    .onErrorResume(error -> Mono.empty()); // WRONG: error becomes fake 404.
~~~

Right is classifying errors and preserving semantics:

~~~java
return mongo.findOne(query, OrderDoc.class)
    .switchIfEmpty(Mono.error(
        new OrderNotFoundException(orderId)));
~~~

In practice, `OrderNotFoundException` is a domain/service exception mapped by the API layer to an appropriate HTTP status; if needed, 503 for unavailable and 500 for mapping bugs, never turning every exception into 404.

### 6.2. WebFlux Does Not Require Every Application Layer to Be Reactive

A program might use WebFlux for streaming while still holding a legacy blocking SDK. Isolate blocking work onto the proper scheduler **or** replace it with a native reactive driver. A Spring MVC app can also call a native async service. Draw **boundaries where needed**, avoiding adapters that both block and convert types just for syntactic uniformity.

## 7. Difference Between True Non-Blocking and Wrapping Blocking Code

This is a common anti-pattern:

~~~java
Mono<OrderRecord> load(String orderId) {
    // Sync function runs IMMEDIATELY when load(...) is called,
    // even before any Reactor subscriber exists.
    return Mono.just(blockingOrderDao.findById(orderId));
}
~~~

`Mono.just(...)` takes an **already computed value**. Hence `blockingOrderDao.findById` runs immediately on the thread calling the method. If that is the WebFlux event loop, the event loop is blocked **before any operator/scheduler can act**.

### 7.1. Move Blocking Calls into a Lambda Executed at Subscribe Time

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<OrderRecord> loadBlockingSafely(String orderId) {
    return Mono.fromCallable(
            () -> blockingOrderDao.findById(orderId))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

This pattern:

1. **Defers** the blocking call until subscription occurs.
2. Runs the blocking call on a scheduler with managed workers/queues (`boundedElastic`), avoiding blocking the default event loop.
3. Emits one value, completes empty if `Callable` returns `null` per Reactor `Mono.fromCallable` semantics, or emits an error if the callable throws.

**However, this is not native non-blocking I/O.** A thread in `boundedElastic` **still waits** on the sync driver. Under thousands of blocked tasks, the pool/queue remains bounded and can reject work or increase latency. Use this bridge when the driver cannot be replaced immediately, alongside measurements and bulkheads, rather than treating `subscribeOn(boundedElastic)` as an excuse to skip capacity planning.

### 7.2. `subscribeOn` and `publishOn` Are Not Interchangeable

~~~java
Mono.fromCallable(() -> blockingDao.load(id))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::toView);
~~~

`subscribeOn` determines the scheduler used to subscribe/start upstream, so it is typically placed near a blocking source (semantically, even though its chain position is flexible). `publishOn` switches **downstream signals** onto a scheduler, useful for isolating subsequent processing; it does not ensure an upstream blocking source was shifted properly.

~~~java
Mono.fromCallable(() -> blockingDao.load(id))
    .publishOn(Schedulers.boundedElastic());
// Warning: publishOn AFTER the source does not ensure
// execution of the callable runs on boundedElastic.
~~~

If CPU-intensive work is needed after a publisher, use an appropriate scheduler/bounded executor and measure thread-switching overhead. Never confuse `Schedulers.parallel()` with a pool for blocking I/O; keep event loops and parallel workers clear of long blocking network waits.

### 7.3. `block()` Is a Deliberate Blocking Boundary

~~~java
OrderRecord order = repository.findById(id).block();
~~~

In a **CLI/test/bootstrap running on an allowed blocking thread**, `block()` can be a pragmatic boundary, provided proper **timeout/lifecycle** controls exist. On a WebFlux event loop or inside a reactive operator, `block()` can cause errors or starvation/deadlock.

Wrong:

~~~java
return repository.findById(id)
    .map(order -> reactiveRedis.get("order:" + id).block());
~~~

Better:

~~~java
return repository.findById(id)
    .flatMap(order ->
        reactiveRedis.get("order:" + id)
            .map(cached -> combine(order, cached)));
~~~

If Redis lacks the key, `get` can complete empty and `map` will not run. Explicitly define a **cache miss fallback** in the composition instead of just replacing `block` with `flatMap` and accidentally returning empty for an existing Order.

### 7.4. Subtle Ways Reactive Pipelines Get Broken

- `Thread.sleep(...)` for retries or waiting on TTL inside a pipeline.
- `synchronized` wrapping a database/network I/O wait.
- `Future.get()/join()` inside callbacks running on the event loop.
- File I/O, JDBC, DNS resolution, or heavy crypto directly on the event loop.
- Calling `subscribe()` manually in a controller and returning 200 before the write completes.
- Using `Mono.just(blockingCall())` instead of a lazy source.
- Using `onErrorContinue` to swallow data/transaction errors and make an API complete missing elements.
- Using unbounded `onBackpressureBuffer()` on streams where the producer outpaces the consumer.

Common thread: **thread, error, or data contracts** were unintentionally altered.

## 8. Java 21 Virtual Threads: A Third Option Between Blocking and Reactive

**Virtual threads** (Java 21) let Java create many imperative execution threads at lower cost than platform threads for blocking I/O workloads supporting park/unmount. They **do not make a sync driver reactive** and add no Reactive Streams backpressure.

Batch example reading multiple Order IDs with a blocking driver:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

List<String> ids = List.of("O-101", "O-102", "O-103");

try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<OrderRecord>> tasks = new ArrayList<>();
    for (String id : ids) {
        tasks.add(executor.submit(
            () -> blockingOrderDao.findById(id)));
    }
    List<OrderRecord> orders = new ArrayList<>();
    for (Future<OrderRecord> task : tasks) {
        orders.add(task.get());
    }
    // Process data after collecting results or errors.
}
~~~

`ExecutorService` in the example is a Java 21 feature; real methods need `try/catch` for checked exceptions. This simple pattern allows multiple network waits to overlap **while keeping imperative code**. However:

- Virtual threads do not increase DB connections, MongoDB server capacity, or Redis throughput.
- Spawning unbounded virtual threads can generate **too many in-flight DB queries**; use semaphores/bulkheads or pool limits and deadlines.
- Locking, native/legacy libraries, and certain operations may **pin carrier threads** or behave differently across JDKs/drivers; measure on real workloads.
- Cancellation, interruption, timeouts, and cleanup still require handling; `Future.get()` waits for a result and does not design idempotency.
- Virtual threads have no demand contract for `Flux`/Reactive Streams streaming.

### 8.1. Where Do Virtual Threads Fit?

A Java 21 Spring MVC app using the MongoDB synchronous driver and Neo4j synchronous driver can adopt virtual threads for request execution, if supported by the framework/container/config, to cut waiting-thread cost. In a WebFlux pipeline already built on an event loop, wrapping every step in a virtual-thread executor **adds no automatic benefit** if native reactive drivers are already non-blocking.

### 8.2. Bound Concurrency Even with Virtual Threads

~~~java
import java.util.concurrent.Semaphore;

Semaphore dbSlots = new Semaphore(32); // illustrative number only

OrderRecord callBounded(String id)
        throws InterruptedException {
    dbSlots.acquire();
    try {
        return blockingOrderDao.findById(id);
    } finally {
        dbSlots.release();
    }
}
~~~

This is a simple **bulkhead** keeping at most 32 concurrent blocking calls for that path; the number must be sized to DB pools, SLAs, and topology. If multiple service instances share the same DB, 32 slots per instance can still exceed cluster capacity. A semaphore does not replace queues, deadlines, fairness, or metrics.

### 8.3. Do Not Treat Virtual Threads as Proof Every Transaction Is Safe

A Neo4j transaction on a virtual thread still must close `Session` properly, use write locks/CAS when mutating concurrent relationships, and avoid non-idempotent side effects during retries. A Cassandra counter increment or Redis `INCR` timing out after commit still has an uncertain outcome. **Java's concurrency model does not determine database correctness.**

## 9. MongoDB: Synchronous Driver or Reactive Streams Driver?

The MongoDB Java ecosystem offers distinct options:

| Need | Typical Choice | Characteristics |
| --- | --- | --- |
| Sync CRUD in MVC | `com.mongodb.client.MongoClient`, `MongoTemplate` | Blocking API, thread-per-operation |
| End-to-end WebFlux | Reactive Streams driver, Spring Data `ReactiveMongoTemplate` | `Publisher`; avoids blocking event loop when used correctly |
| Async single-result in a Future stack | Corresponding async API or verified adapter | Completes via callback/future; Reactor optional |
| Change streams/streaming | Native reactive publisher with demand/limits | Long-lived lifecycle, resume tokens/checkpoints |

### 9.1. Synchronous Mongo Java Driver

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

MongoClient client = MongoClients.create(mongoUri);
MongoCollection<Document> orders =
    client.getDatabase("commerce").getCollection("orders");

Document order = orders.find(and(
    eq("tenantId", authorizedTenantId),
    eq("_id", orderId)
)).first(); // blocking: one document or null
~~~

`MongoClient` must be created and managed per application lifecycle, **never recreated per request**; the driver manages connection pools. The code omits `try-with-resources` assuming the client is managed by dependency injection and closed at app shutdown. If the query finds no document, that is a **completed lookup returning null**; if MongoDB times out, the exception must **not** be mapped to null.

### 9.2. Reactive Streams MongoDB Java Driver + Reactor

~~~java
import com.mongodb.reactivestreams.client.MongoClient;
import com.mongodb.reactivestreams.client.MongoClients;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Mono;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

MongoClient reactiveClient = MongoClients.create(mongoUri);
MongoCollection<Document> orders =
    reactiveClient.getDatabase("commerce")
                  .getCollection("orders");

Mono<Document> orderMono = Mono.from(
    orders.find(and(
        eq("tenantId", authorizedTenantId),
        eq("_id", orderId)
    )).first()
);
~~~

This is a **reactive `MongoClient` from a different package** than the sync client. `Mono.from(Publisher)` consumes the native reactive `Publisher`; the Mongo driver handles I/O in its own model. Do not call `block()` inside a WebFlux handler. The client should likewise be created once, configured with server selection/connection pools/timeouts/TLS/authentication, and closed properly on shutdown.

### 9.3. Large Document Queries Need Pagination/Limits

~~~java
import reactor.core.publisher.Flux;
import static com.mongodb.client.model.Filters.eq;

Flux<Document> orderEvents = Flux.from(
    reactiveClient.getDatabase("commerce")
        .getCollection("order_events")
        .find(eq("tenantId", authorizedTenantId))
        .batchSize(100)
);
~~~

`batchSize(100)` adjusts documents per cursor batch, **not** meaning the stream returns at most 100 documents. If the collection is large, a subscriber can consume unboundedly per query. Keyset/time ranges, bounded amounts, indexes, maximum response sizes, client cancellation, and MongoDB cursor cleanup are necessary.

Never call `Flux.collectList()` unconditionally on a query that could return millions of documents; it collects everything into RAM, erasing streaming benefits. When using MongoDB change streams, persist the **resume token** and handle redelivery rather than treating cancel/resubscribe as business exactly-once.

### 9.4. MongoDB Transactions and Reactive Do Not Alter Deployment Prerequisites

MongoDB multi-document transactions depend on server topology/configuration and supported versions; reactive transactions typically require properly managed driver sessions/contexts. Spring Data offers `ReactiveMongoTransactionManager` and `TransactionalOperator`. Never use a sync transaction object inside a reactive chain or expect `ThreadLocal` to preserve the MongoDB session across Reactor scheduler shifts.

If a write is sent to the server and `Mono.timeout` triggers, client-side cancellation **does not** prove MongoDB rolled back. Ambiguous transaction/commit outcomes and retryable writes must be handled per driver spec using operation IDs and business logic.

## 10. Redis Lettuce: Sync, Async, and Reactive on the Same Connection

Lettuce provides synchronous, asynchronous, and reactive API groups. A Lettuce connection is not identical to MongoDB's `MongoClient`; manage clients, stateful connections, codecs, and pools according to workload, paying attention to transactions or connection-scoped state.

### 10.1. Client/Connection Setup

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

RedisClient redisClient =
    RedisClient.create("redis://localhost:6379");

StatefulRedisConnection<String, String> connection =
    redisClient.connect();

// In a real app, create/close within lifecycle:
// on shutdown: connection.close(); redisClient.shutdown();
~~~

The example uses local Redis without TLS/auth purely for learning. Production needs authentication, TLS where applicable, retry/timeout/topology, Redis Cluster/Sentinel configuration, and secret management. Never create `RedisClient` per request.

### 10.2. Synchronous API

~~~java
String key = "shop-a:order:O-101:status";
String value = connection.sync().get(key); // blocking
~~~

On a cache miss, Redis `GET` returns nil and the corresponding Java API usually returns `null`. Nil does not automatically mean the source Order does not exist, especially when Redis is a cache with TTL/failover.

### 10.3. Asynchronous API

~~~java
import io.lettuce.core.RedisFuture;

RedisFuture<String> future = connection.async().get(key);
future.thenAccept(value -> {
    // value can be null if the key does not exist.
    System.out.println(value);
});
~~~

`RedisFuture` supports completion-stage composition; an async command may be dispatched immediately upon calling the API rather than waiting for a Reactor subscription. Never call `future.get()` on an event loop and claim the app is non-blocking.

### 10.4. Reactive API

~~~java
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;

RedisReactiveCommands<String, String> redis =
    connection.reactive();

Mono<String> statusMono =
    redis.get(key); // one value or empty if nil
~~~

The Lettuce reactive API uses Reactor types in corresponding versions, easing composition of `GET`, `SET`, hashes, or other commands in a WebFlux pipeline. However, `Mono` expresses only a single result: **Redis server does not automatically apply Reactive Streams backpressure to every push/pubsub/stream consumption flow**. When events arrive faster than processed, the application must still bound in-flight items, buffers, consumer groups, and checkpoint/ack handling.

### 10.5. Coordinating Cache Hit/Miss with MongoDB

~~~java
Mono<OrderView> loadOrderWithCache(
        String cacheKey, String tenantId, String orderId) {

    Mono<OrderView> cached = redis.get(cacheKey)
        .map(this::decodeOrderView);

    Mono<OrderView> fromSource = Mono.defer(
        () -> mongoOrderReader.read(tenantId, orderId)
    );

    return cached.switchIfEmpty(fromSource);
}
~~~

`switchIfEmpty` runs the fallback source only when Redis **returns no value**. If a Redis outage produces an error, do not turn errors into misses unless there is an explicit degradation policy with timeouts and the cache is never used as the authorization authority.

**Important:** the example does not handle stale cache/ACL automatically. For Orders containing sensitive data, verify the caller is authorized on the current request, scope keys by tenant, and maintain clear data/expiry contracts. If a user loses permissions while stale data stays in cache, a cache hit must **not** bypass authorization.

### 10.6. Do Not Share a Connection Carrying Transaction State Inadvertently

Redis `MULTI/EXEC`, `WATCH`, and certain blocking commands attach state to a connection. While a Lettuce connection can be shared concurrently for ordinary commands, **do not run multiple independent transactions concurrently on a single shared connection** assuming command queues will not interleave. Use dedicated connections/proper transaction abstractions and test concurrency instead of assuming "reactive API" makes any command group atomic.

### 10.7. Cache Miss Is Not Database NotFound

~~~text
Redis GET -> Mono.empty()
   |
   v
MongoDB read -> Mono<Order>
   |
   +-- Order found: return view, optionally update cache
   +-- completes empty: Order NotFound
   +-- timeout: infrastructure error
~~~

If you use `Mono.zip(orderMono, cacheMono)` when `cacheMono` is empty, the entire `zip` result can complete empty **even when the Order exists**. This is a common composition bug; when cache is optional, use a fallback or represent absence as a concrete value (see Section 13).

## 11. Cassandra: Synchronous, `CompletionStage`, and Reactive Paging

Java Driver 4.x has sync and async APIs, and some versions include a Reactive Streams API. For projects using Reactor, you can start from **native async** and adapt to `Mono` without blocking threads:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import reactor.core.publisher.Mono;

PreparedStatement select = cassandra.prepare(
    "SELECT status, version FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement statement = select.bind(tenantId, orderId);

Mono<AsyncResultSet> firstPage = Mono.defer(() ->
    Mono.fromCompletionStage(cassandra.executeAsync(statement))
);
~~~

Here `cassandra` is an application-managed `CqlSession`. The CQL query assumes proper schema and full partition key; if the key is missing or the query pattern is wrong, reactive **does not** fix data or performance. `Mono.defer` ensures `executeAsync` **is called only on subscription**, not before the pipeline is subscribed.

### 11.1. Reading One Row from the First Page

~~~java
Mono<String> status = firstPage.flatMap(page -> {
    var it = page.currentPage().iterator();
    if (!it.hasNext()) return Mono.empty();
    return Mono.just(it.next().getString("status"));
});
~~~

This snippet is valid only when the key query returns **at most one row** and `status` is guaranteed non-null by the domain. If the column is nullable, `Mono.just(null)` throws an exception; check `row.isNull("status")` and define a domain result for "row exists with null status." If the query returns multiple rows or `hasMorePages()`, this example **reads only the first page** and must not be treated as the entire result.

### 11.2. `AsyncResultSet` Paging Does Not Automatically Become a Full-Stream `Flux`

With async Cassandra:

~~~java
CompletionStage<AsyncResultSet> stage =
    cassandra.executeAsync(statement);
~~~

`AsyncResultSet.currentPage()` returns the rows already fetched for a single page; `hasMorePages()` and `fetchNextPage()` drive subsequent pages. Converting the first page to `Mono` **does not automatically turn all pages into a backpressured `Flux`**. When building a `Flux` over pages:

- Read `currentPage` with bounded row counts and memory.
- Fetch the next page only when downstream still has demand and budget.
- Bound total rows, byte size, concurrent fetches, and request deadline.
- Handle cancellation, page fetch failures, and driver resources.
- Never write unbounded recursive `subscribe()` loops without checkpoints.

Some driver versions support native reactive execution; check exact Reactive Streams interfaces per version and the driver's backpressure level. Never copy one API example across all 4.x drivers assuming `Publisher` is always provided with identical types.

### 11.3. When Is Cassandra Sync Better?

An imperative microservice reading a single partition with `CqlSession.execute` in Spring MVC can be simpler. If main latency comes from server/quorum and current throughput suffices, switching to Reactor only adds operator and debugging overhead. If the app already uses WebFlux with many paginated queries across partitions, native async/reactive can reduce I/O-waiting threads, yet **hot partitions, consistency levels, LWT, and backpressure** remain the primary constraints.

### 11.4. Reactive Does Not Turn LWT into a Multi-Partition Transaction

A Cassandra conditional update `IF version = ?` can be called via sync/async/reactive APIs, yet the result must still inspect `[applied]`. A driver timeout after dispatching a write leaves the outcome indeterminate; never automatically retry a counter increment just because the pipeline has `retryWhen`. Choosing `Publisher` **adds no isolation, atomicity, or exactly-once guarantees**.

## 12. Neo4j: Choose the API Based on How You Query the Graph

Neo4j Java Driver supports synchronous, asynchronous, and reactive APIs whose exact names and support vary by version. Spring Data Neo4j also provides reactive repositories for Spring WebFlux. A graph query may return **one customer**, **one path**, or **many relationships**; client selection should follow cardinality and transaction semantics.

### 12.1. Synchronous Neo4j Java Driver in MVC

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

String lookupCourier(Driver driver,
        String tenantId, String orderId) {
    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx -> {
            var result = tx.run("""
                MATCH (o:Order {
                  tenantId: $tenantId, orderId: $orderId
                })
                OPTIONAL MATCH (o)-[:ASSIGNED_TO]->(c:Courier)
                RETURN c.courierId AS courierId
                """, Map.of(
                    "tenantId", tenantId,
                    "orderId", orderId));
            if (!result.hasNext()) {
                throw new IllegalArgumentException(
                    "ORDER_NOT_FOUND");
            }
            var value = result.single().get("courierId");
            return value.isNull() ? null : value.asString();
        });
    }
}
~~~

If an Order has multiple Courier links, `single()` throws because the query returns multiple rows; this should be **detected as a data-integrity issue**, not masked with `LIMIT 1`. A `null` Courier means the Order exists without the optional relationship; 0 records means the root Order was not found within the tenant scope. Graph projection lag cases still depend on the Order's authoritative source.

### 12.2. Spring Data Neo4j Reactive Repository

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;
import reactor.core.publisher.Mono;

interface OrderGraphRepository
        extends ReactiveNeo4jRepository<OrderNode, String> {

    @Query("""
        MATCH (o:Order {
          tenantId: $tenantId, orderId: $orderId
        })
        RETURN o
        """)
    Mono<OrderNode> findForTenant(
        @Param("tenantId") String tenantId,
        @Param("orderId") String orderId);
}
~~~

`OrderNode` is an entity mapped with Spring Data Neo4j annotations/IDs; the code assumes proper node identity design. `ReactiveNeo4jRepository` needs a compatible **reactive configuration/driver/version** and must not share an imperative transaction manager expecting context to migrate across threads automatically.

If the query saves relationships, use corresponding reactive transaction semantics and verify versions/locks/unique constraints. `Mono<OrderNode>` completing **does not** guarantee "Neo4j wrote together with MongoDB," even when both services use Reactor.

### 12.3. When Does a Graph Stream Fit Reactive?

- Long-running queries/jobs returning many paths/nodes with pagination or bounded path expansion.
- Pipelines combining graph candidate IDs with Redis/MongoDB (with verified tenant and authority checks).
- Server pushing a bounded stream of results that downstream can process incrementally.

Never call `collectList()` on the whole graph assuming "reactive solved memory"; bound depth, relationship types, record counts, and query plans, inspect read queries with `EXPLAIN/PROFILE`, and monitor memory/DB hits.

### 12.4. Graph Transaction Callbacks Can Retry

With Neo4j managed `executeWrite` or its reactive equivalent, a callback may be retried on transient failures. Never send emails or charge payments inside the callback. If a linked mutation times out after commit, use an operation ID/decision ledger to distinguish whether it committed. Reactive `timeout` can cancel the subscriber **but does not confirm the server rolled back**.

### 12.5. Role Table for Each Driver

| Store | Sync Path | Async/Reactive Path | What Does Not Change |
| --- | --- | --- | --- |
| MongoDB | `MongoClient`, `MongoTemplate` | Reactive Streams driver, `ReactiveMongoTemplate` | Write concern, transactions, indexing, source consistency |
| Redis | Lettuce `sync()` | Lettuce `async()`, `reactive()` | Atomic commands/Lua, cache misses, TTL, failover |
| Cassandra | `CqlSession.execute` | `executeAsync`, reactive API per driver version | Partition keys, CL/LWT, paging, indeterminate writes |
| Neo4j | `Session.executeRead/Write` | Native async/reactive, Spring Data reactive | Graph cardinality, transactions/locking, tenant scope |

**Do not pick all four reactive clients just to make the dependency table look uniform.** Identify which paths genuinely need non-blocking streaming or I/O overlap, which own authority/transactions, and what your team can operate.

## 13. Composing Multiple I/Os: Sequential, Parallel, and Data Dependencies

When an HTTP request needs data from multiple stores, **independent queries can overlap**, while queries depending on another's result must preserve order.

~~~text
Authorization -> MongoDB Order
                       |
                       +-- Redis cache status
                       +-- Cassandra recent events
                       +-- Neo4j customer graph
                                      |
                                      v
                                 Combine DTO
~~~

If the Order is missing or belongs to another tenant, do not kick off queries to Redis/Neo4j/Cassandra that might leak data. First verify identity/authority; then fan out **authorized** and bounded branches.

### 13.1. `flatMap` for Dependencies; `zip` for Independent Branches

~~~java
import java.util.Optional;
import reactor.core.publisher.Mono;

Mono<OrderOverview> overview(
        String authorizedTenantId, String orderId) {

    return mongoOrderReader.read(authorizedTenantId, orderId)
        .flatMap(order -> {
            Mono<Optional<String>> cachedStatus =
                redis.get(cacheKey(authorizedTenantId, orderId))
                    .map(Optional::of)
                    .defaultIfEmpty(Optional.empty());

            Mono<java.util.List<OrderEvent>> events =
                cassandraEvents.recentForOrder(
                    authorizedTenantId, orderId, 30)
                    .collectList();

            Mono<Optional<CourierView>> courier =
                neo4jReader.findCourier(
                    authorizedTenantId, orderId)
                    .map(Optional::of)
                    .defaultIfEmpty(Optional.empty());

            return Mono.zip(cachedStatus, events, courier)
                .map(tuple -> new OrderOverview(
                    order, tuple.getT1(),
                    tuple.getT2(), tuple.getT3()));
        });
}
~~~

`OrderOverview`, `OrderEvent`, `CourierView`, `cacheKey`, and the repositories are illustrative application types; the snippet focuses on composition. **Do not sprinkle `Optional` everywhere just for style**: here it turns "possibly absent value" into **a concrete emission**, preventing an empty `Mono.empty()` branch from making `zip` complete empty.

### 13.2. The `Mono.zip` Trap When an Optional Source Is Empty

~~~java
Mono<OrderRecord> order = mongoOrderReader.read(tenant, id);
Mono<String> cache = redis.get(cacheKey);

// If cache is Mono.empty(), zip can complete empty:
Mono<Tuple2<OrderRecord, String>> combined =
    Mono.zip(order, cache);
~~~

In that case, the Order still exists, yet the client may receive an empty pipeline and mistake it for `NotFound`. **Never use `zip` as an automatic nullable join.** Convert optional branches into `Optional<T>`, a domain value, or handle cache miss via `switchIfEmpty` before zipping. For repositories emitting errors, `zip` cancels the other branches; design cleanup and outcomes accordingly.

### 13.3. `flatMap` for Concurrency, `concatMap` for Order

~~~java
Flux<OrderView> results = Flux.fromIterable(orderIds)
    .flatMap(
        id -> mongoOrderReader.read(tenantId, id),
        16 // at most 16 concurrent subscriptions to inner publishers
    );
~~~

`flatMap` can emit elements **out of input order** because lookup latencies differ. The number 16 is a **concurrency limit within that operator**, not a cluster-wide limit. If processing order must be preserved and contention reduced:

~~~java
Flux<OrderView> inOrder = Flux.fromIterable(orderIds)
    .concatMap(id -> mongoOrderReader.read(tenantId, id));
~~~

`concatMap` executes inner publishers sequentially in input order, which can lower throughput. `flatMapSequential` allows overlap while emitting in original order at the cost of internal buffering; test with large datasets and skewed latencies.

### 13.4. Avoid Exponential Fan-Out

Suppose a request looks up 50 customers; each customer queries 20 orders, and each order calls three stores. Unbounded:

~~~text
50 customers
  x 20 orders/customer
  x 3 downstream calls/order
  = 3000 downstream operations/request
~~~

Reactive can fire 3,000 operations very rapidly. That does not prove the app is scalable; it can overwhelm Redis/MongoDB/Cassandra/Neo4j. Use **batch lookups**, per-request and global concurrency limits, avoid N+1 patterns, controlled caching, and appropriate query data models.

### 13.5. `Mono.zip` Does Not Create a Cross-Store Transaction

~~~text
Mono.zip(
  mongo.update(...),
  redis.set(...),
  neo4j.createRelationship(...)
)
~~~

All three writes can start concurrently; if Redis fails after MongoDB commits, `zip` returns an error **without rolling back MongoDB**. Never substitute composition operators for transaction coordination. For multi-store decisions, rely on authority, outbox/idempotency, saga/compensation, and reconciliation.

## 14. Backpressure: Who Gets to Request How Many Elements?

Reactive Streams standardizes how a `Subscriber` requests `n` signals from a `Publisher` via `Subscription.request(n)`. The goal is to prevent a producer from emitting faster than a consumer can accept **at the Reactive Streams boundary**, though end-to-end flow control still depends on each source and adapter.

~~~text
Publisher                    Subscriber
   |--- onSubscribe ---------->|
   |<----- request(10) --------|
   |------ onNext(item 1) ---->|
   |            ...            |
   |------ onNext(item 10) --->|
   |<----- request(10) --------|
   |------ ... ---------------->|
   |------ onComplete -------->|
~~~

This does not mean a driver never prefetches bytes/rows into memory: network buffers, MongoDB/Cassandra cursor pages, driver queues, and Reactor operators can maintain internal prefetch. Backpressure is **a protocol and upstream pressure signal**, not a guarantee of O(1) memory in all scenarios.

### 14.1. Three Distinct Limits

| Limit | Example | What It Protects |
| --- | --- | --- |
| **Subscriber demand** | `request(n)`, `limitRate(n)` | Signal flow across a boundary |
| **Concurrent I/O** | `flatMap(..., 16)`, semaphore/bulkhead | Number of concurrent database requests |
| **Dataset bound** | CQL `LIMIT`, Mongo `limit`, time buckets | Total permitted records/scans |

Missing any one of the three can still cause overload. `limitRate(64)` only regulates upstream demand; it does **not** bound total rows like `take(64)` or a database query limit; and `take(64)` may cancel after 64 items while prefetched bytes already exist.

### 14.2. Handling a Bounded Stream with Explicit Limits

~~~java
import reactor.core.publisher.Flux;

Flux<OrderEvent> events = cassandraEvents
    .eventsByOrder(authorizedTenantId, orderId)
    .take(500)
    .limitRate(64);
~~~

This caps **elements emitted to the subscriber** at 500; better still is designing the query/Cassandra partition/time ranges so you **do not read excessive data only to truncate it**. For unbounded streams (change feeds/pubsub), `take` may be a use-case stop decision, provided cursor/subscription closing and checkpointing are defined.

### 14.3. Unbounded Buffering Is a Hazard

~~~java
// Anti-pattern with an unbounded producer:
Flux<OrderEvent> unsafe = incomingEvents
    .onBackpressureBuffer();
~~~

If downstream stays slower indefinitely, the buffer can grow until RAM is exhausted. Use **bounded buffers with explicit overflow policies**; never "drop for speed" on business-critical events like `PaymentCaptured` or `InventoryReserved`. For events needing at-least-once delivery, use a durable broker, consumer groups/acks, replay, and failure handling rather than relying on Reactor's in-memory buffer.

### 14.4. Error/Completion Signals Differ from Business Messages

A reactive `Publisher` has `onNext`, `onError`, and `onComplete`. `onComplete` means the publisher stream ended normally, **not** proof that the entire Order workflow committed. `onError` propagates an error through the pipeline, not guaranteeing all upstream writes rolled back. And an `onNext("Saved")` emitted before database commit can mislead clients.

### 14.5. Backpressure Over Streaming HTTP

Spring WebFlux can serve Server-Sent Events (SSE) or streaming JSON to slow clients. When a client disconnects, the subscription is usually canceled; upstream can observe this signal and release resources. Yet **HTTP cancellation is not a transaction rollback**. If a stream performs a `PaymentEvent` creation, commit/decide before emitting the confirmation event.

### 14.6. Brokers and Reactive Streams Do Not Share Identical Guarantees

Redis Pub/Sub does not guarantee replay for disconnected subscribers; Redis Streams have IDs, consumer groups, and acknowledgments per their own mechanism. Cassandra paging has page tokens; MongoDB change streams have resume tokens. **`Publisher`/`Flux` is only a consumption interface**; it does not give all sources the same delivery semantics. For business events, specify explicitly: at-most-once, at-least-once, replay, duplicate handling, and checkpoints.

## 15. Timeout, Retry, and Circuit Breaker: Safety Depends on the Operation

Converting a statement from `blockingDao.load()` to `Mono` or `CompletionStage` does not solve network errors, consistency, or retries. For a read operation, retries can be relatively safe with bounded attempts; for a mutation with side effects, automatic resubscription/retry can **re-execute the mutation**.

### 15.1. Bounded Retry Only for Transient and Replay-Safe Failures

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<OrderView> readOrderWithPolicy(
        String tenantId, String orderId) {
    return mongoOrderReader.read(tenantId, orderId)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofMillis(500))
                .filter(this::isTransientReadFailure)
        )
        .timeout(Duration.ofSeconds(2));
}
~~~

`isTransientReadFailure` is an application predicate identifying **transient infrastructure errors** by driver exception class/error code, not `return true` for everything. The example allows **at most two retries after the first attempt** under the retry policy. Placing `timeout` after `retryWhen` limits **the entire pipeline duration** rather than strictly each attempt's timeout; enforce remaining deadlines separately from the HTTP request or outer workflow.

Do not retry:

- Business `NotFound`/`PermissionDenied`/`VersionConflict`.
- Bad queries, schema/codec errors, invalid input.
- Non-idempotent writes when it is unknown whether the server applied them.
- Prolonged downstream outages where exponential fan-out amplifies load.

### 15.2. Retries Create New Subscriptions

With many cold Publishers, `retryWhen` **re-subscribes upstream**, which can re-run the database query. Example:

~~~java
Mono<String> unsafeWrite = reactiveRedis.incr("global-counter")
    .map(String::valueOf)
    .retry(3); // WRONG: INCR may increment multiple times.
~~~

`INCR` is atomic on Redis, yet re-running the command **is not idempotent**. If the response is lost after incrementing, the command can increment twice when the caller wanted once. Dedicated operation IDs/decision records and correctness design are required, not merely swapping `retry(3)` for `retryWhen(...)`.

### 15.3. Error Transformation Must Be Meaningful

~~~java
return redis.get(key)
    .onErrorResume(error -> Mono.empty());
~~~

This can make sense **only when** Redis is purely a cache and policy permits treating certain transient cache failures as cache misses before falling back to the source. If reading authorization tokens or quotas from Redis, an error must never turn into "nothing happened" in a way that drops permissions or permits unauthorized requests. Moreover, the code above swallows **all errors**, including bugs/config issues, hindering monitoring.

Better:

~~~java
return redis.get(key)
    .onErrorResume(
        this::isTransientCacheFailure,
        error -> fallbackToCatalog(tenantId, orderId));
~~~

`fallbackToCatalog` must be authorized to read and return valid domain state. Never turn a MongoDB database timeout into `NotFound` or an HTTP 200 carrying fabricated data.

### 15.4. Timeout Is a Client-Observed Result, Not Proof of Rollback

~~~text
Client subscribes to write Publisher
        |
        v
Database receives write
        |
        +-- commit succeeds
        |
        +-- response lost / timeout at client
                |
                v
           Reactor emits TimeoutException

Outcome at database: MAY HAVE COMMITTED.
~~~

`Mono.timeout` can cancel the subscription. How cancellation affects driver/network/server depends on timing and API; even when the driver sends a cancel, the server may already have committed. For payments, inventory reservations, LWTs, graph relationship updates, or counters, design a **stable operation ID, an Indeterminate result, and a reconciliation path** rather than blind retries.

### 15.5. Total Duration and Retry Amplification

Suppose the controller retries 3 times, the service retries 3 times, and the Redis adapter retries 3 times: total downstream attempts can reach **27** for a single request. Adding high `flatMap` concurrency can trigger a retry storm on an overloaded system. Pick **one layer responsible for retries**, an overall deadline and budget, backoff+jitter, and circuit breakers/bulkheads where appropriate.

## 16. Reactive Transactions: Context and Boundaries Are Mandatory

In imperative Spring transactions, many designs pass transaction context via thread-bound state. In reactive transactions, pipelines can switch threads; the framework needs a **reactive transaction manager and Reactor context** so operations join the right transaction.

### 16.1. MongoDB-Only Reactive Transaction Example

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

final class ReactiveOrderCommandService {
    private final TransactionalOperator mongoTx;
    private final ReactiveMongoOrderAdapter orders;

    ReactiveOrderCommandService(
            TransactionalOperator mongoTx,
            ReactiveMongoOrderAdapter orders) {
        this.mongoTx = mongoTx;
        this.orders = orders;
    }

    Mono<OrderRecord> moveToReserved(
            String tenantId, String orderId,
            long expectedVersion) {

        Mono<OrderRecord> operation =
            orders.conditionalTransition(
                tenantId, orderId,
                expectedVersion, "RESERVED");

        return mongoTx.transactional(operation);
    }
}
~~~

This snippet works only when `mongoTx` is backed by **ReactiveMongoTransactionManager** and `orders.conditionalTransition` shares the same database/resource/transaction context compatibly. `ReactiveMongoOrderAdapter` is a lesson abstraction, not a Spring Data built-in. The key point is that the transaction manages **the subscribed `Publisher`** and commits/rolls back on completion/error signals.

Never put imperative `@Transactional` on a `Mono`-returning method assuming a thread-local transaction stays alive until the `Publisher` executes. Verify the active transaction manager; calling `subscribe()` inside a transactional service can execute work outside the framework-managed boundary.

### 16.2. Transactions Do Not Automatically Span Other Stores

~~~java
return mongoTx.transactional(
    mongoOrders.updateOrder(orderId)
        .then(redisCache.set(cacheKey, value))
);
~~~

Placing `Redis SET` inside a MongoDB reactive transaction **does not enroll Redis in the MongoDB commit**. If MongoDB rolls back, the already-executed Redis `SET` can persist. Instead:

1. Commit the authoritative source alongside an event/outbox if guarantees require it.
2. Sync Redis/Cassandra/Neo4j as replayable/idempotent projections.
3. Handle lag and reconcile when consumers fail.

Reactive composition is only **execution orchestration**, not a two-phase commit protocol.

### 16.3. A Common Mistake: Inserting Blocking Calls Mid-Transaction

~~~java
return reactiveMongoTx.transactional(
    reactiveOrders.update(orderId)
        .map(result -> {
            // WRONG if sync Neo4j driver runs on event loop:
            blockingNeo4jDao.updateRelationship(orderId);
            return result;
        })
);
~~~

This both risks blocking the event loop and lacks atomicity across Neo4j and MongoDB. When coordination is needed, design a command workflow/outbox/saga with an authoritative source and recovery policy.

### 16.4. Completion Signal Is Not Identical to Commit Acknowledgment

Depending on driver/transaction manager, `onComplete` of a **transactional `Publisher`** normally reflects success at the managed boundary, yet a network failure right at commit can leave the client outcome **indeterminate**. Never emit `onNext("APPLIED")` before persistence/commit is confirmed per contract; never send HTTP 200 early just because `subscribe()` was called.

### 16.5. Context Carries Transactions/Sessions, Not Arbitrary `ThreadLocal`s

Reactor schedulers can switch threads between operators. Never use a mutable singleton field or custom `ThreadLocal<OrderTransaction>` assuming its value remains valid in every callback. Use standard transaction abstractions and pass identity/version/business context explicitly.

## 17. Cancellation and Resource Lifecycle: Stopping Reads Does Not Guarantee Stopping Writes

In reactive pipelines, a subscriber can cancel due to client disconnect, timeout, `take(n)`, or downstream errors. Cancellation signals **downstream no longer wants data**, not an order to roll back all already-applied effects.

### 17.1. Cancellation at the HTTP Layer

~~~text
HTTP client disconnects
        |
        v
WebFlux cancels subscription
        |
        +--> MongoDB cursor may be closed
        +--> Cassandra page fetching may stop
        +--> Redis command may already be sent
        +--> Neo4j transaction may already be committed
~~~

Exact outcomes depend on driver/server/protocol and timing. In tests, check whether cursors, connections, subscriptions, and memory are released properly. **Never** assume `doFinally(CANCEL)` proves a write rolled back.

### 17.2. `doFinally` for Cleanup/Metrics, Not Business Commits

~~~java
import reactor.core.publisher.SignalType;
import reactor.core.publisher.Flux;

Flux<OrderEvent> stream = eventReader.stream(tenantId, orderId)
    .doFinally(signal -> {
        // Telemetry/cleanup only; SignalType.CANCEL
        // is not proof of rollback.
        metrics.recordTermination(signal);
    });
~~~

To clean up a resource opened specifically for a subscription, use `usingWhen`/resource scope or async close APIs with proper semantics; avoid closing an application-wide shared connection when one subscriber cancels. For streaming transactions/cursors, inspect driver cleanup and server resource limits.

### 17.3. Cold vs Hot Publishers

A cold publisher typically recreates work for every subscriber:

~~~java
Mono<OrderRecord> cold = Mono.defer(
    () -> repository.findById(orderId));

// Two subscriptions can trigger two DB operations:
cold.subscribe();
cold.subscribe();
~~~

In a WebFlux controller, **do not manually call `subscribe()`** just to "kick off" a query; the framework manages one subscription per HTTP response. For mutating Publishers, subscribing twice can trigger **two write attempts**.

A hot/shared stream (such as Pub/Sub) behaves differently: subscribers receive ongoing elements rather than replaying all past history. `share()`, `publish()`, `cache()`, and `replay()` have distinct semantics and are not a silver bullet for consistency.

### 17.4. Reactor's `cache()` Is Not an Authoritative Data Cache

~~~java
Mono<OrderView> cachedMono =
    mongoOrderReader.read(tenantId, orderId).cache();
~~~

`Mono.cache()` can retain success/empty/error signals and reuse them across subscribers depending on operator configuration. It lacks permission revocation, data mutation invalidation, versioning, proper TTLs, or multi-user cache keys. Using `cache()` unconditionally in a singleton service with sensitive data can serve stale state; define lifecycle and scope strictly.

## 18. Security Context and Logging Across Async Boundaries

A multi-tenant application must ensure every request queries only its authorized tenant. In sync flows, code reads the principal from request context and calls the DAO. In reactive flows, execution can hop across threads; **default `ThreadLocal`/MDC does not always propagate across every operator**.

### 18.1. Reactor Context for Subscription-Scoped Data

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<OrderView> loadOrderFromContext(String orderId) {
    return Mono.deferContextual(ctx -> {
        String tenantId = ctx.get("authorizedTenantId");
        return mongoOrderReader.read(tenantId, orderId);
    });
}

// Illustrative only: authorizedTenant is derived after authentication.
Mono<OrderView> result = loadOrderFromContext(orderId)
    .contextWrite(
        Context.of("authorizedTenantId", authorizedTenant));
~~~

Subscription-scoped `Context` is a tool for propagating information through a reactive chain. **Never accept a client-claimed tenant and put it in `Context` named `"authorizedTenantId"`**; it must be authenticated from security principals/policies first. In reactive Spring Security, use the corresponding security context mechanism rather than inventing an out-of-band `ThreadLocal`.

### 18.2. Structured Logs and Tracing

Logs should capture:

- Correlation/trace ID; service/operation name and backend type.
- Query shape/statement name; never log raw secrets or PII.
- Per-call latency for MongoDB/Redis/Cassandra/Neo4j, retries, queue waits, cancellations.
- Tenant group/partition per security policy; never use raw IDs as high-cardinality metric labels.
- Source version/operation ID for access-controlled reconciliation.

MDC may not propagate automatically across scheduler thread hops; use proper context-propagation bridges or log from explicitly scoped values. Never inspect `Thread.currentThread().getName()` to infer request identity or transaction ownership.

### 18.3. A Reactive Chain Is Not a Security Boundary

A pipeline can be re-subscribed/retried, or a request canceled after roles/ACLs change. Enforce current permission checks where sensitive data is read or mutations occur per your threat model, rather than relying on `subscribe` having originated from a once-authenticated HTTP request.

## 19. Choose Models by Metrics, Not Just Thread Count

A benchmark comparing sync, virtual threads, and reactive is meaningful only with **matching access patterns, datasets, consistency, pool sizes, and failure policies**. If one version runs three queries sequentially while another fans out via `Mono.zip`, you are comparing **orchestration strategies**, not just blocking vs non-blocking.

### 19.1. Test Scenario Matrix

| Scenario | Sync platform threads | Sync virtual threads | Native reactive |
| --- | --- | --- | --- |
| Read one Order by ID, low latency | Simple baseline | May be comparable; measure | Adds operator overhead, fewer waiting threads |
| 5 independent backend calls, high I/O latency | Sequential or thread pool | Easy overlap with executor | `zip`/`flatMap` overlap |
| 10,000 mostly waiting HTTP connections | May need many platform threads/queues | Can lower waiting-thread cost | Can use few event-loop threads if end-to-end non-blocking |
| CPU-heavy JSON compression/crypto | Depends on CPU pool | Depends on CPU pool | No core advantage, risks blocking loop |
| Streaming many rows/events | Clear iterator/cursor, holds thread | Cheap thread, still lacks demand protocol | `Flux`/backpressure/cancellation may fit |
| Blocking-only driver | Native, low complexity | Often worth testing | `boundedElastic` bridge, still holds worker threads |
| Multi-write transaction with strict rules | Can be simple in imperative API | Same correctness boundary | Needs reactive transaction manager/context |
| Multi-store saga/outbox | Demands idempotency/recovery | Same demands | Same demands; composition is not atomic |

Never equate "reactive uses fewer threads" with "reactive responds faster." When the DB is already saturated, raising concurrent in-flight work can **worsen p99 latency** even if Java CPU drops.

### 19.2. Minimum Benchmark Conditions

1. Fix **Java version, heap, GC, machine/container quotas, driver versions**, and network topology.
2. Use identical datasets, keys, query shapes, consistency levels/driver options, and cache hit rates.
3. Warm up adequately before sampling; separate connection startup from steady state.
4. Ramp offered load in a controlled manner from low concurrency toward saturation.
5. Measure throughput, p50/p95/p99 latency, request timeouts/errors, retry counts, in-flight counts, and queue depths.
6. Monitor CPU, heap/off-heap, thread/carrier threads, event-loop lag, GC, driver pool utilization, and coordinator/Redis server load.
7. Test **a slow backend**, **a disconnected backend**, **client disconnects**, and bounded request deadlines.
8. Run enough repeated samples; never conclude from one chart or one request.

With WebFlux, enable appropriate **event-loop blocking detection**/profiling and inspect stack traces; with virtual threads, measure pinning, scheduler/carrier behavior, and connection pools. A Reactor pipeline can use very few threads while holding hundreds of MB of pending buffers if backpressure/paging is wrong.

### 19.3. Metrics to Track Side by Side

| Metric | Interpretation |
| --- | --- |
| `http_in_flight` / p99 latency | Request volume and total wait time |
| `backend_in_flight` per store | Pending operations per database |
| `db_pool_wait_ms` | Whether load exceeds connection pool |
| `event_loop_blocked_ms` | Whether blocking work runs on event loop |
| `bounded_elastic_queue_depth` | Whether blocking bridge work is accumulating |
| `virtual_thread_count`/pinning | Actual virtualization overhead |
| `reactive_buffer_size`/drops | Overflows or dropped events |
| `page_fetch_count` / rows received | Excessive fetching/scanning |
| `transaction_retry_total` | Transient errors, side-effect replay risk |
| `indeterminate_write_total` | Uncertain commits needing reconciliation |
| `source_version_lag` | Projection/cache lag, unrelated to sync/reactive |
| `authorization_failures` | Pipeline correctness and security |

Metric names are **application suggestions**, not guaranteed built-in exporter names in every driver. Never put raw order IDs, user IDs, or operation IDs into unbounded metric labels.

### 19.4. Final Decision Table for a Java Team

| Current Situation | Sound Decision |
| --- | --- |
| MVC app using blocking Mongo/Neo4j meeting SLAs | **Keep sync**; optimize queries, indexes, data model, and pools first |
| MVC with heavy I/O-bound requests running short on threads, Java 21 | **Benchmark virtual threads** with bounded backend concurrency |
| WebFlux with native Mongo/Redis reactive drivers and many I/O waits | **Keep pipeline non-blocking**, never insert `.block()` |
| WebFlux with only one sync Cassandra/Neo4j library | Try **native async** or isolate with `boundedElastic`; measure queues, do not hide blocking |
| Batch reading millions of events with slow consumer | **Publisher/backpressure + bounded paging**, durable checkpoints where needed |
| Transaction must uphold business invariant | Pick **authority and locking/conditional write** first, then pick API |
| System suffers stale projections, cross-tenant bugs, duplicate writes | Fix **consistency/security/idempotency** before optimizing thread model |

## 20. Testing Reactive Semantics with Reactor Test

Unit tests using only mocks can verify composition logic, yet cannot prove a native driver is non-blocking, cleans up connections, obeys timeout semantics, or exerts backpressure to the server. Test at multiple layers.

### 20.1. `StepVerifier` Checking Emissions, Empty, and Errors

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveOrderReaderTest {

    @Test
    void foundEmitsOrderAndCompletes() {
        Mono<OrderView> result =
            Mono.just(new OrderView("O-101", "NEW"));

        StepVerifier.create(result)
            .expectNextMatches(
                view -> "O-101".equals(view.orderId())
                        && "NEW".equals(view.status()))
            .verifyComplete();
    }

    @Test
    void missingOrderIsNotTheSameAsDatabaseTimeout() {
        Mono<OrderView> missing =
            Mono.error(new OrderNotFoundException("O-404"));

        StepVerifier.create(missing)
            .expectError(OrderNotFoundException.class)
            .verify();

        Mono<OrderView> failed =
            Mono.error(new IllegalStateException("DB unavailable"));

        StepVerifier.create(failed)
            .expectError(IllegalStateException.class)
            .verify();
    }
}
~~~

`OrderNotFoundException` is an application-defined domain exception. These tests are **signal-checking templates**, not a standalone compile/run suite without `reactor-test` and domain types. In real tests, wire up `ReactiveOrderReader` instead of only testing `Mono.just`; the goal here is showing how `StepVerifier` distinguishes completion from errors.

### 20.2. Testing Lazy Subscription

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicInteger executions = new AtomicInteger();
Mono<String> cold = Mono.defer(() -> {
    executions.incrementAndGet();
    return Mono.just("O-101");
});

assertEquals(0, executions.get()); // only assembled pipeline

StepVerifier.create(cold).expectNext("O-101").verifyComplete();
assertEquals(1, executions.get());

StepVerifier.create(cold).expectNext("O-101").verifyComplete();
assertEquals(2, executions.get()); // each subscription is one run
~~~

Repeat similarly with a mocked native async driver to prove code **does not send network requests before subscription** when using `Mono.defer`. If a write `Publisher` is subscribed twice, the test must observe two write attempts or an active idempotency mechanism, rather than assuming Reactor prevents duplicates.

### 20.3. Testing Demand/Backpressure

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> source = Flux.range(1, 10);

StepVerifier.create(source, 0)
    .thenRequest(3)
    .expectNext(1, 2, 3)
    .thenRequest(7)
    .expectNextCount(7)
    .verifyComplete();
~~~

This test proves `Flux.range` honors demand, **not** that a MongoDB cursor or Redis pubsub provides end-to-end backpressure. To evaluate a driver, write integration tests with large row counts and slow downstreams, tracking page fetches/buffers/bytes and verifying cancellation releases resources.

### 20.4. Verifying Event Loop Is Not Blocked

Create a WebFlux endpoint hitting real MongoDB/Redis/Neo4j in test containers; under load verify:

- No `Thread.sleep`/`Future.get()`/`block()` on event-loop threads.
- Blocking detectors/profilers (appropriate tools for Reactor/JDK) record no unexpected blocking I/O.
- p99 latency of unrelated endpoints does not spike because one slow query runs on the event loop.
- `boundedElastic` bridges have bounded queues/threads and do not swallow errors on saturation.

Do not mistake "HTTP responses still arrive" for "the event loop is unblocked." An endpoint can work for a single test user yet cause starvation under load.

### 20.5. Testing Concurrency and Output Ordering

For `Flux.fromIterable(ids).flatMap(load, 16)`:

1. Instrument active concurrent `load` operations.
2. Assert it never exceeds 16 **within that pipeline**.
3. Make calls complete out of input order; `flatMap` may emit out of order.
4. If the contract requires strict ordering, test `concatMap` or `flatMapSequential`.
5. Measure buffer memory when the first query is very slow while subsequent ones are fast.

### 20.6. Testing Caching and Fallbacks

- Redis `Mono.empty` → falls back to MongoDB.
- Redis timeout → falls back **only per policy**; records metric.
- MongoDB empty → `Order NotFound`; **not** masked/lost by `zip` with optional cache.
- MongoDB timeout → infrastructure error; never transformed into `NotFound`.
- Cached Order belonging to another tenant or stale ACL → rejected.
- Concurrent cache-miss requests → assess cache stampede/single-flight/budget rather than assuming reactive prevents it.

### 20.7. Testing Cancellation After Write

Staging fault test:

~~~text
T0 create write Publisher
T1 subscribe and send mutation with operationId=op-7
T2 server may commit
T3 client times out/cancels before receiving response
T4 look up decision by operationId at authority
T5 confirm no double write on retry/recovery
~~~

Never run unconditional `retryWhen` on Redis increments or Cassandra counters. For Mongo/Neo4j conditional writes, test expected version/transaction state and unknown-commit semantics properly.

### 20.8. Multi-Store Test Matrix

| Store | Mandatory Test Cases |
| --- | --- |
| MongoDB | Sync vs native reactive mapping, empty vs timeout, cursor/page limits, transaction/commit ambiguity |
| Redis | Sync/async/reactive GET, nil vs error, TTL, atomic commands, connection-scoped transactions, cancellation |
| Cassandra | Full partition key, consistency level, async page boundaries, LWT `[applied]`, timeout/unknown write |
| Neo4j | Optional edge vs missing root, reactive mapping, duplicate relationships, transaction retries/version CAS |
| Cross-store | Source authority vs projection lag, ACL scope, deadlines, outbox/replay, idempotency, and reconciliation |

A `StepVerifier` unit test on a `Mono` does not replace these tests. The worker only drafts content at STEP 4; implementing/running tests and dedicated QA belong to subsequent verification steps.

## 21. Client Selection and Migration Strategy by Application Boundary

You do not need to convert an entire system to reactive all at once. A practical path starts by **measuring bottlenecks**, picking an appropriate I/O-bound endpoint, testing an alternative implementation, and preserving business invariants.

### 21.1. Phase 1 — Map the Call Graph

~~~text
HTTP GET /orders/{id}
  |
  +-- Auth (JWT verification, policy)       CPU / optional I/O
  +-- MongoDB Order                         blocking / reactive?
  +-- Redis cache                           blocking / reactive?
  +-- Cassandra recent events               blocking / async?
  +-- Neo4j Courier graph                   blocking / reactive?
  +-- JSON serialization                    CPU
~~~

For each edge, record:

- Is the call blocking, and is a native async/reactive API available?
- Average/p95/p99 latency, timeout/deadline, retry policy.
- Which dependencies must run after auth/Order, and which can fan out.
- Does it return 0–1 or N values, and what is the cursor/paging lifecycle?
- Is there source-of-truth/transaction/mutation involved, and how do rollback/cancel behave?
- Who owns the connection/session/transaction and when does it close?

Do not judge by `Reactive*` class names without inspecting the real implementation and SDK.

### 21.2. Phase 2 — Clean Up Semantics Before Optimizing

Ensure:

1. MongoDB missing Order differs from MongoDB timeout.
2. Redis cache miss differs from source `NotFound`.
3. Cassandra/Neo4j projection lag never becomes a false business outcome.
4. Tenant/ACL is verified and not lost across scheduler switches.
5. Writes carry operation IDs/conditional writes and an unknown-commit reconciliation path.
6. HTTP deadlines and retry budgets are consistent.

If the imperative version maps every exception to `null` or lacks idempotency, moving to Reactor will only make those bugs **harder to debug**.

### 21.3. Phase 3 — Evaluate Options on the Same Endpoint

- **Option A:** keep sync MVC, optimize indexes/queries/caching first.
- **Option B:** Java 21 virtual threads + sync driver, keep concurrency budgets.
- **Option C:** WebFlux/native reactive drivers, compose publishers, and preserve context.
- **Option D:** native async driver + `CompletionStage`, viable when returning a single result without streaming.

Measure using identical fixtures/load, network delays, and fault injection. Pick the option whose **correctness, maintainability, operability, and performance** meet SLAs; there is no requirement to force one model on every service.

### 21.4. Phase 4 — Controlled Migration

~~~text
Legacy endpoint
  |
  +-- Instrument latency/errors
  |
  +-- Add integration tests for business outcomes
  |
  +-- Introduce new data-access interface
  |
  +-- Implement native async/reactive adapter
  |
  +-- Canary route limited traffic
  |
  +-- Compare responses, throughput, p99, and DB load
  |
  +-- Promote if all correctness and SLO gates pass
  |
  +-- Roll back if cancellation/retry/backpressure breaks
~~~

Do not convert repository classes to `Mono` while the implementation still runs `Mono.just(blockingCall())` and claim you migrated to non-blocking. If a blocking dependency remains, **make it explicit in the architecture** and isolate/budget it.

### 21.5. Migration Acceptance Gates

| Gate | Must Verify |
| --- | --- |
| **Correctness parity** | Identical inputs/authority states yield identical outputs; timeouts never turn into empty |
| **Security parity** | Tenant/ACL verified properly across scheduler hops and retries |
| **Transaction parity** | Commit/rollback, version CAS, idempotency match backend guarantees |
| **Resource lifecycle** | Sessions, cursors, connections, subscriptions closed on complete/error/cancel |
| **Demand/concurrency** | Within in-flight budget; buffers do not grow unboundedly |
| **Latency & throughput** | p95/p99, error/timeout rates meet SLA under realistic load |
| **Fallback** | Search/cache outages do not corrupt authoritative source or fail-open auth |
| **Observability** | Traces/metrics for scheduler queues, backend retries, unknown commits |
| **Rollback plan** | Path back to sync route if canary fails gates |

### 21.6. Choices to Avoid

- Converting every DAO to `Mono` and calling `.block()` in service/controller layers.
- Creating a `Session`/`MongoClient` per element emitted by a `Flux`.
- Using unbounded `parallel()`/`flatMap` to "maximize throughput."
- Firing a fire-and-forget `subscribe()` on a write and returning HTTP 200.
- Retrying every `onError`, including business conflicts, validation errors, or non-idempotent payment writes.
- Storing a shared service-wide `Mono.cache()` for tenant-scoped data without auth scoping.
- Assuming a MongoDB reactive transaction covers Redis, Cassandra, and Neo4j.
- Wrapping bad `SELECT`/`MATCH` data models in reactive and expecting queries to become cheap.

## 22. Scenario Exercise: Choosing Clients per Processing Path

A Java platform has four flows:

~~~text
Flow A: GET /orders/{id}
  MongoDB single document + Redis cache

Flow B: GET /orders/{id}/overview
  MongoDB Order + Cassandra recent events + Neo4j Courier

Flow C: GET /orders/{id}/events/stream
  Long-lived event stream, slow HTTP clients

Flow D: POST /orders/{id}/reserve
  Inventory conditional write + Order state + outbox
~~~

The system currently uses Spring MVC, the MongoDB sync driver, and the Neo4j sync driver. Redis already uses Lettuce; Cassandra uses Java Driver 4.x. The team plans to add WebFlux and Java 21. **Not all four flows are required to be reactive.**

### 22.1. Task 1: Determine Return Types and Execution Models

For each flow, choose one or more options: sync `T`, `CompletionStage<T>`, `Mono<T>`, `Flux<T>`, virtual threads. Explain:

- Does the entry point use thread-per-request or event loop?
- Does the path have native non-blocking drivers?
- Is data cardinality 0–1 or 0–N?
- Which backend is authoritative, and which are caches/projections?
- Is backpressure, explicit cursor/ack, or a single response needed?
- Expected concurrency, latency budget, and database constraints?

A reasonable choice could be **A sync, B async, C Flux, D sync/transaction** if existing transaction managers/domains fit. If the whole service is already WebFlux native reactive, **A/B could also use Mono**. Grading emphasizes rationale and evidence, not the count of `Mono`/`Flux` usages.

### 22.2. Task 2: Build Two Implementations of Flow A

1. Write synchronous `MongoTemplate.findOne` with tenant scoping.
2. Write reactive `ReactiveMongoOperations.findOne` returning `Mono<OrderView>`.
3. Redis cache misses must fall back to MongoDB; cache errors need an explicit policy.
4. Write tests: Order missing; cache miss; MongoDB timeout; wrong tenant; stale cache.
5. Measure latency and CPU/threads/pool utilization under identical load without skipping warm-up or indexes.

### 22.3. Task 3: Flow B with Bounded Fan-Out

~~~text
Authorized tenant
  -> MongoDB Order exists?
      |-- no  -> NotFound
      |-- yes -> Mono.zip(
                   Redis optional cache,
                   Cassandra recent events capped at 30,
                   Neo4j optional Courier
                 )
              -> DTO
~~~

Verify:

- Cassandra has no events yet ⇒ returns `events=[]`, does not make the Order disappear.
- Neo4j has no Courier ⇒ valid nullable/optional Courier.
- Redis key missing ⇒ does not cause `Mono.zip` to complete empty.
- MongoDB timeout ⇒ infrastructure error, not `NotFound`.
- Cross-tenant Courier link ⇒ unauthorized data never returned.
- Total downstream calls and concurrency stay within budget.

### 22.4. Task 4: Flow C and Backpressure

1. Pick a concrete event source: Redis Streams, Cassandra paging, MongoDB change stream, or a broker with matching guarantees.
2. Write `Flux<OrderEvent>` with max in-flight/buffers, per-request limits, and checkpoints if replay is needed.
3. Use `StepVerifier` requesting `n` items at a time and verify the publisher honors demand in tests.
4. Simulate slow SSE clients, disconnects, and reconnections.
5. Answer: does `cancel()` free driver cursor/stream resources? Which events were acked/committed? On reconnect, are there duplicates or losses?
6. Never use `onBackpressureDrop` on payment/order-state events if business requires lossless delivery.

### 22.5. Task 5: Flow D with Proper Transactions and Retries

1. Define source-of-truth for Inventory/Order and the invariant "never over-reserve stock."
2. Record reservations via conditional writes/transactions with an idempotency key.
3. If two requests race for the last item, at most one reservation commits per rule.
4. Test client timeout **after server commit**, look up decision by operation ID, and do not deduct stock twice.
5. Prove `Mono.timeout`, `retryWhen`, virtual threads, and `CompletionStage` **do not replace** database transaction boundaries.
6. If Redis/Cassandra/Neo4j need updates afterward, design an outbox/idempotent consumer and measure lag.

### 22.6. Task 6: Performance and Recovery Testing

Execute the same workload using:

| Variant | API/Entry Point | What to Measure |
| --- | --- | --- |
| A | Spring MVC + sync Mongo/Neo4j drivers | Platform threads, p99 latency, pool wait |
| B | Spring MVC + Java 21 virtual threads | Carrier/pinning, concurrency budget, p99 |
| C | WebFlux + native reactive Mongo/Redis, Cassandra async | Event-loop lag, scheduler queues, DB in-flight |
| D | WebFlux + `boundedElastic` bridge for legacy blocking driver | `boundedElastic` queue/threads, event-loop responsiveness |

All variants must share **identical data models, timeout policies, query counts, business outcomes, and authorization**; if orchestration differs (fan-out vs sequential), report that impact separately. Benchmark with warm-up, ramping load, a slowed downstream, and mixed read/write workloads.

### 22.7. Bug-Hunt Exercise: Find and Fix

Inspect the following snippet:

~~~java
Mono<OrderView> broken(String id) {
    return Mono.just(blockingMongoDao.find(id))
        .flatMap(order -> {
            redis.reactive().incr("global-counter")
                .retry(5)
                .subscribe(); // fire and forget mutation
            return neo4jReactiveReader.findCourier(id)
                .map(c -> new OrderView(id, c.status()));
        })
        .onErrorResume(error -> Mono.empty());
}
~~~

List at least eight issues:

1. `blockingMongoDao.find` executes eagerly when `broken` is called.
2. Running on a WebFlux event loop can block the entire server.
3. `Mono.just(null)` throws when the Order is absent, lacking a clear `NotFound` contract.
4. `INCR` is non-idempotent yet retried blindly.
5. Manual `subscribe()` prevents the transaction/HTTP response from awaiting the mutation and hinders cancellation/reconciliation.
6. No tenant scope/authorization on Mongo/Neo4j calls.
7. An empty optional Neo4j Courier turns the whole pipeline empty even though the Order exists.
8. `onErrorResume -> Mono.empty` swallows database outages and schema errors.
9. No timeout/budget/operation ID for the mutation.
10. Cross-store writes lack an authority/transaction boundary.

Rewrite according to your chosen model, with an **authoritative Order source**, Redis only for caching if needed, optional Courier explicitly represented, and mutations moved to a separate command flow with idempotency/conditional writes.

### 22.8. Grading Rubric

| Criterion | Passing Bar |
| --- | --- |
| Distinguishing sync/async/reactive | Accurately explains blocking, futures, and publishers/backpressure |
| Choosing entry point | Does not block WebFlux event loop; recognizes sync/virtual threads can also be valid |
| Handling optional/empty | Distinguishes cache miss, `Order NotFound`, and missing Courier |
| Load limits | Enforces concurrency/page/byte/deadline budgets; no unbounded buffers |
| Error semantics | Timeouts do not become `NotFound`; retries do not catch everything |
| Transactions | Reactive transactions match context/backend; never claims cross-store atomicity |
| Idempotency | Cancellation/timeout after commit does not auto-replay non-idempotent writes |
| Security | Tenant/ACL never lost across async schedulers/contexts |
| Performance evidence | p95/p99, in-flight, pool waits, and load measured fairly |
| Failure testing | Tests subscriber cancel, driver errors, index/projection lag, and unknown commits |

## 23. Summary and References

**Sync clients** suit clear imperative flows, moderate CRUD/batch jobs, or workloads prioritizing simplicity, especially when performance already meets targets. **Native asynchronous clients** wait for single results without necessarily holding threads. **Reactive clients** shine in non-blocking I/O-bound pipelines, multi-item streams, and backpressure—but only when the entire path honors lifecycle, scheduling, and demand.

**Java 21 virtual threads** help blocking code serve many I/O tasks with lower thread cost, yet do not expand database capacity, provide Reactive Streams backpressure, or improve transaction semantics. `Mono.fromCallable(...).subscribeOn(boundedElastic)` is an isolation adapter for blocking calls, **not a native non-blocking database driver**.

When combining MongoDB, Redis, Cassandra, and Neo4j, preserve these boundaries:

- **A successful authoritative entity read returning no row** differs from **a cache miss, a missing optional relationship, and a database timeout**.
- **`Mono.zip` and `flatMap` do not create distributed transactions**; writes commit/roll back independently.
- **Retries and resubscriptions can re-execute side effects**; timeouts/cancellations after a write do not prove rollback.
- **Backpressure does not replace dataset limits**; driver buffers, cursor paging, and database pools still require bounds.
- **Tenant security, versioning/CAS, and source-of-truth** must be enforced in reactive pipelines just as strictly as in imperative code.
- **Lower thread counts alone do not prove superiority**; compare p95/p99 latency, throughput, memory, connection saturation, failures, and maintainability.

### Official Technical References for Version Verification

- [Reactive Streams Specification](https://www.reactive-streams.org/): `Publisher/Subscriber/Subscription` protocol and backpressure.
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Mono`, `Flux`, operators, schedulers, and retries.
- [Reactor FAQ — Wrapping a synchronous blocking call](https://projectreactor.io/docs/core/release/reference/faq.html#faq.wrap-blocking): `Mono.fromCallable` and `boundedElastic`.
- [Spring WebFlux Reference](https://docs.spring.io/spring-framework/reference/web/webflux.html): reactive web server, execution, and WebFlux integration.
- [Spring Data MongoDB Reference](https://docs.spring.io/spring-data/mongodb/reference/): synchronous/reactive operations and transactions.
- [MongoDB Java Reactive Streams Driver](https://www.mongodb.com/docs/languages/java/reactive-streams-driver/current/): MongoDB native reactive publishers.
- [Lettuce Reference — Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/): Redis sync/async/reactive command models.
- [Apache Cassandra Java Driver 4.x — Asynchronous API](https://apache.github.io/cassandra-java-driver/4.19.0/core/async/): async results and paging.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sync/async/reactive models, sessions, transactions.
- [Spring Data Neo4j Reference](https://docs.spring.io/spring-data/neo4j/reference/): reactive repositories and graph mapping.
- [Java 21 Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): virtual threads and limitations.

**Final takeaway:** *Choose clients according to how your application receives requests, waits on I/O, streams multiple elements, handles load, and commits decisions—never solely because of the word "reactive" in an API. A sound pipeline must be fast enough while preserving the exact meaning of data, errors, permissions, and transactions.*
