# Reactive Libraries Do Not Automatically Make Every Operation Non-Blocking

A Java API uses **Spring WebFlux** and returns **Mono&lt;Course&gt;** from a controller method. Seeing the word *reactive*, the development team assumes the service has become **non-blocking**. Inside the service, however, a repository still calls the **MongoDB synchronous driver** and spends 300 ms waiting on the network. Under higher load, event-loop threads get held up; unrelated requests also start slowing down. Merely changing the return type from **Course** to **Mono&lt;Course&gt;** did not change the nature of the I/O operation.

The core lesson is a single principle: **reactive is a model for coordinating data streams and signals; non-blocking is a property of how an operation waits and makes progress.** A chain using Reactor, RxJava, or Reactive Streams can contain blocking calls. Likewise, an API returning **CompletableFuture** might execute a blocking call on a thread pool. For a system to genuinely avoid holding event-loop threads while waiting on a database, you must examine the **driver, transport, scheduler, serialization, mapping, transaction, and entire call chain**.

This lesson belongs to the **Asynchronous and Reactive** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores how Java accesses document, key-value, wide-column, and graph NoSQL models via MongoDB, Redis, Cassandra, and Neo4j, along with read/write design, indexes, consistency, transactions, scaling, and error handling. We will distinguish native reactive/async drivers from synchronous clients, how to use Reactor safely, and the limits that do not vanish when switching to reactive programming.

After this lesson, you will be able to:

- Distinguish **synchronous**, **asynchronous**, **non-blocking**, **reactive**, **backpressure**, and **parallelism**.
- Pinpoint exact **blocking** calls in a call chain instead of relying on method names or **Mono/Flux** types.
- Explain why **Mono.just(blockingCall())** and **map(x -&gt; blockingCall(x))** can still stall the event loop.
- Wrap an unavoidable blocking operation with **Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())**, understanding it as an **isolation technique**, not true non-blocking I/O.
- Use reactive drivers for MongoDB or async drivers for Redis/Cassandra, distinguishing drivers from Publisher adapters.
- Understand **publishOn/subscribeOn**, demand/backpressure, bounded concurrency, timeout, cancellation, and resource cleanup.
- Design multi-page or multi-item result processing without heap overflow or queue overload.
- Test and measure **event-loop blocking**, thread pool saturation, connection pools, latency, error propagation, and cancellation.

## 1. A Reactive Call Can Still Block

Consider two nearly identical snippets:

~~~java
Course findCourse(String id) {
    return blockingRepository.findById(id); // waits for I/O on the current thread
}
~~~

~~~java
Mono<Course> findCourse(String id) {
    Course course = blockingRepository.findById(id);
    return Mono.just(course);
}
~~~

The second snippet returns **Mono**, yet **findById** already executed before the Mono was created. If this method runs on a Netty event-loop thread, that thread remains blocked for the entire database call.

A temporary fix:

~~~java
Mono<Course> findCourse(String id) {
    return Mono.fromCallable(
            () -> blockingRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

Here the call is **deferred until subscription** and scheduled onto a pool suited for blocking tasks. It **still blocks a worker thread** while waiting for the database. The difference is that it does not block the event loop if the chain is structured properly. The better solution, when available, is a **true asynchronous/reactive driver**.

### 1.1. Data Path Diagram

~~~mermaid
flowchart TD
    A["WebFlux controller returns Mono"] --> B{"Which I/O does the repository use?"}
    B -- "Synchronous driver" --> C["findById: holds thread until I/O finishes"]
    B -- "Reactive/async driver" --> D["Driver manages I/O asynchronously"]
    C --> E{"Which thread does it run on?"}
    E -- "Netty event loop" --> F["Can stall the event loop"]
    E -- "boundedElastic worker" --> G["Isolates blocking; worker is still held"]
    D --> H["Publisher/CompletionStage signals result"]
    G --> I["Reactor emits signal"]
    H --> I
~~~

The diagram does not mean **every** action of a reactive driver cannot block. Initial connections, DNS, TLS, codecs, data conversion, user-written callbacks, or native dependencies can incur cost and some blocking depending on the implementation. Measure the **entire real flow**.

## 2. Defining Terms Accurately

| Term | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Synchronous** | Caller typically waits for the result before proceeding | Everything is unscalable |
| **Asynchronous** | Result arrives later via callback, future, or signal | Execution holds no thread anywhere |
| **Blocking I/O** | Calling thread is held while waiting for I/O or a resource | Necessarily a bug if placed on a dedicated pool |
| **Non-blocking I/O** | Does not hold the calling thread just to wait for socket readiness per I/O mechanism | All CPU/mapping/callbacks automatically never block |
| **Reactive** | Coordinates streams/events using Publisher/Subscriber, operators, signals | Underlying I/O is definitely non-blocking |
| **Backpressure** | Downstream signals demand to limit items from a protocol-compliant Publisher | Database or queue always reduces work instantaneously per demand |
| **Concurrency** | Multiple tasks making progress over overlapping time | They execute simultaneously across multiple CPUs |
| **Parallelism** | Multiple tasks literally running at the same instant | Necessary for every I/O-bound request |

### 2.1. "Not Blocking a Thread" Does Not Mean "Zero Waiting"

Network latency, queueing, lock contention, pool waits, rate limits, and database query execution time still exist. Non-blocking primarily changes **how waiting threads are managed**, not turning a 300 ms query into 3 ms.

### 2.2. Reactive Streams Is a Protocol Between Publisher and Subscriber

With **Publisher&lt;T&gt;**, a subscriber receives **onSubscribe**, may call **request(n)**, then receives at most as many `onNext` signals as demanded, and finally **onComplete** or **onError**; the subscriber may also **cancel**. Reactor **Mono** and **Flux** are two types providing additional operators on top of Reactive Streams:

- **Mono&lt;T&gt;**: 0 or 1 value, then completion or error.
- **Flux&lt;T&gt;**: 0 to many values, then completion or error.
- Not all Publishers support identical scheduling, cancellation, and resource semantics.

A Reactor operator itself may be non-blocking, yet a callback passed into that operator can call a synchronous SDK, sleep, perform file I/O, or acquire locks. **The `Publisher` type does not inspect or rewrite the nature of calls inside callbacks.**

## 3. The Event Loop and Why Blocking There Is Especially Dangerous

In a WebFlux deployment using Reactor Netty, **the number of event-loop threads is usually small**, with each thread serving many connections and handling I/O events. If a callback on the event loop waits 300 ms on a synchronous MongoDB query, that event loop cannot advance any other callbacks during that wait.

~~~text
Event loop A:
  request 1 -> blocking DB wait 300 ms
  request 2 -> cannot be processed during wait
  request 3 -> waiting for callback
  ...

Worker pool for blocking:
  event loop A -> schedule task -> continues handling other events
  worker X     -> blocking DB wait 300 ms
  task done    -> emits result back to Reactor chain
~~~

**Offloading blocking to a worker pool reduces impact on the event loop**, yet each pending operation still occupies a worker, and the pool/queue is finite. If concurrent requests exceed worker or DB pool capacity, latency, queueing, rejections, or timeouts still occur.

### 3.1. Two Common Limits

A service has:

~~~text
Netty event loops          = small count configured by runtime
boundedElastic workers     = capped, with queue
MongoDB JDBC-like pool     = finite connection pool
MongoDB synchronous driver = holds worker waiting for query
~~~

Increasing `boundedElastic` workers does not scale database capacity linearly. If the connection pool has only 50 connections and the DB is already saturated, pushing 500 parallel blocking operations can increase queueing, context switching, and timeouts.

### 3.2. Why Servlet MVC Does Not Mean "Inferior"

A Spring MVC application with synchronous drivers can be an appropriate choice for moderate load and simpler code. Thread-per-request or virtual threads (where supported) have different tradeoffs. **The goal of reactive is not "as few threads as possible" at any cost**, but managing concurrency/demand and I/O to match the workload.

Java virtual threads can enable many concurrent blocking tasks at lower thread cost under suitable conditions, yet **blocking APIs do not turn into a native non-blocking protocol**, and DB/pool limits still apply. Do not claim reactive always has lower latency than MVC/virtual threads without benchmarking.

## 4. Blocking Indicators to Check in a Java Call Chain

| Operation | Blocking Risk | How to Evaluate |
| --- | --- | --- |
| **Thread.sleep(...)** | Blocks current thread | Use non-blocking delay if only a timer is needed |
| **Mono.block() / Flux.blockFirst()** | Blocks caller waiting for signal | Never call on event loop |
| **Future.get()/join()** | May block caller | Use Publisher/CompletionStage composition |
| **Synchronous MongoDB client.find().first()** | Synchronous I/O wait | Reactive MongoDB driver or boundedElastic |
| **JDBC executeQuery()** | Blocking I/O per standard JDBC API | R2DBC where supported or isolate blocking |
| **Redis synchronous commands** | May block caller | Lettuce async/reactive commands or isolate |
| **Cassandra synchronous execute()** | Caller waits for query | executeAsync and non-blocking adapter |
| **FileInputStream.read()/Files.readAllBytes()** | Synchronous file I/O | Bounded I/O pool or verified async API |
| **RestTemplate synchronous call** | Blocking HTTP | Async/non-blocking HTTP client |
| **Large JSON codec/CPU processing** | Can hold CPU too long without waiting on I/O | Measure CPU/event-loop, offload CPU-heavy work if needed |
| **synchronized/Lock wait** | Can hold thread waiting on lock | Fix contention; do not wrap in Mono to hide it |
| **Slow synchronous logging appender** | Can block writing to console/file/network | Configure async/queued logging and measure tail latency |

A method named **getAsync**, **findReactive**, or returning **CompletableFuture** is not enough to classify it. You must know the **implementation**: does it run a synchronous method on a thread pool, use non-blocking sockets, or return a future already completed after blocking I/O?

### 4.1. Three Review Levels

1. **API surface:** return type `Mono`, `Flux`, `CompletionStage`, or blocking value?
2. **Execution semantics:** where does the I/O actually run, does it hold a thread while waiting, and which queue/pool manages it?
3. **Operational semantics:** does demand/backpressure reach the driver, does cancellation abort the query, and how are timeouts/retries/memory/connection pools bounded?

Checking only level 1 easily creates a "reactive facade" over a system that still blocks underneath.

## 5. Most Common Reactor Mistakes

### 5.1. `Mono.just` Does Not Make an Expression Lazy

~~~java
// WRONG: the database call runs before Mono.just is invoked.
Mono<Course> getById(String id) {
    return Mono.just(blockingStore.find(id));
}
~~~

If **blockingStore.find(id)** takes 300 ms, `getById` also takes that long before returning a `Mono`. No subscriber exists yet, but I/O already ran.

Replace with:

~~~java
Mono<Course> getById(String id) {
    return Mono.fromCallable(
            () -> blockingStore.find(id))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

**Mono.fromCallable** defers the call until subscription, while **subscribeOn** picks the `Scheduler` executing the subscription/source when subscribed per Reactor semantics.

### 5.2. `Mono.defer` Defers Building the Publisher

~~~java
// Use when a Mono-returning method needs to be invoked at subscribe time.
Mono<Course> getById(String id) {
    return Mono.defer(() -> reactiveStore.find(id));
}
~~~

If **reactiveStore.find(id)** itself returns a lazy publisher, `defer` is sometimes optional; however, it is useful when the publisher-creating method has side effects or must read data/configuration at subscription time.

**Mono.defer does not make internal blocking I/O non-blocking.** If the lambda inside `defer` calls `blockingStore.find` followed by `Mono.just`, blocking simply moves from assembly time to subscription time and still risks blocking the event loop.

### 5.3. `map` Runs Its Callback on the Thread Handling the Signal

~~~java
Mono<CourseView> view(String id) {
    return reactiveRepository.find(id)
        .map(course -> {
            // WRONG if this method blocks:
            String price = legacyHttpClient.fetchPrice(course.id());
            return new CourseView(course.id(), price);
        });
}
~~~

**map** does not allocate another thread for its callback. If the driver emits `onNext` on the event loop or another sensitive thread, a blocking callback there will stall it. Likewise, **doOnNext**, **filter**, **handle**, **flatMap mapper**, and **onErrorResume** can all run blocking code if placed inside them.

To temporarily use a blocking call inside a mapping branch, create a separate `Publisher` with a `Scheduler`:

~~~java
Mono<CourseView> view(String id) {
    return reactiveRepository.find(id)
        .flatMap(course ->
            Mono.fromCallable(() ->
                    legacyHttpClient.fetchPrice(course.id()))
                .subscribeOn(Schedulers.boundedElastic())
                .map(price -> new CourseView(
                    course.id(), price))
        );
}
~~~

Here a blocking branch is isolated. If a list of thousands of courses all trigger concurrent HTTP calls, concurrency limits, connection pools, and rate limiting are still needed; `fromCallable/boundedElastic` does not create that budget automatically.

### 5.4. `block()` Is a Mandatory Review Boundary

~~~java
// WRONG in a WebFlux controller / event-loop callback:
Course course = reactiveRepository.find(id).block();
return Mono.just(course);
~~~

**block()** makes the caller wait for completion. Reactor even detects and rejects certain blocking calls on threads marked non-blocking (depending on Scheduler/runtime), yet **you must not rely solely on exceptions** to protect the system: other blocking calls, such as JDBC or sleep, are not necessarily intercepted automatically.

**`block()` is not forbidden in every context**: at an explicit synchronous entry point like a command-line program or a migration tool not running on an event loop, `block` may fit the contract. Inside a reactive pipeline, however, **compose** using `map`/`flatMap`/`zip` instead of blocking and re-wrapping in `Mono`.

## 6. `subscribeOn` Differs from `publishOn`, and Scheduler Name Alone Is Not Enough

**subscribeOn** affects scheduling of the subscription process/upstream source; **publishOn** switches the execution context of signals for operators appearing after it in the chain. Operator placement and how the source emits signals matter greatly.

~~~java
Mono<String> example() {
    return Mono.fromCallable(() -> {
            // Blocking call on boundedElastic worker.
            return blockingStore.findTitle();
        })
        .subscribeOn(Schedulers.boundedElastic())
        .map(String::trim)
        .publishOn(Schedulers.parallel())
        .map(String::toUpperCase);
}
~~~

**parallel()** suits many short CPU-bound tasks; **boundedElastic()** is designed to host bounded blocking tasks. Do not use a single `Scheduler` for every kind of work. Placing **publishOn(parallel())** after a blocking source does not cure the blocking that occurred before `publishOn`.

### 6.1. A Very Common Mistake

~~~java
// WRONG: synchronous DB call runs before Mono is created.
return Mono.just(blockingStore.find(id))
    .publishOn(Schedulers.boundedElastic());
~~~

By the time **publishOn** could shift the signal onto the pool, **blockingStore.find(id)** has already completed on the calling thread.

### 6.2. Do Not Use `parallel()` for Blocking I/O

~~~java
// DO NOT: block the CPU worker pool with a synchronous DB call.
return Mono.fromCallable(() -> blockingStore.find(id))
    .subscribeOn(Schedulers.parallel());
~~~

If the CPU pool is held waiting on the database, short computation tasks are also delayed. **boundedElastic** is a temporary workaround for blocking I/O, yet it remains finite. For high throughput, switching to a native asynchronous driver is usually preferable.

### 6.3. A Scheduler Does Not Replace Deadlines and Pool Controls

Even when requests are properly isolated:

~~~text
Request rate       = 500/s
DB average latency = 200 ms
Work-in-flight     ~= 100 operations (estimated by Little's Law)
DB connection pool = 30 connections
~~~

If 100 concurrent operations need 30 connections, queueing will happen. Measure latency distributions, connection counts, pool waits, and DB capacity rather than simply adding worker threads. The number 100 here is a relatively steady-state estimate, not a hard limit or throughput guarantee.

## 7. Choosing a Driver: A New API Layer Does Not Fix an Old Implementation

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java can connect to MongoDB, Redis, Cassandra, and Neo4j using libraries with differing characteristics. Determine the exact **driver type and calls** at runtime.

| Engine | Example Possibly-Blocking Call | Async/Reactive Direction | What to Verify |
| --- | --- | --- | --- |
| **MongoDB** | Synchronous Java Driver **MongoCollection.find(...).first()** | MongoDB Reactive Streams Java Driver, Spring Data Reactive MongoDB | Exact client package, cursor, driver lifecycle, backpressure |
| **Redis** | Lettuce synchronous commands or synchronous Jedis API | Lettuce async **RedisFuture**, Lettuce reactive API | Connection pool, startup, timeout, command queue, serialization |
| **Cassandra** | Java Driver **CqlSession.execute(...)** | **executeAsync(...)** returning CompletionStage; Reactor adapter | Paging state, query fan-out, connection pool, callback/mapping |
| **Neo4j** | Session.executeRead/executeWrite with synchronous driver API | Neo4j Java Driver reactive API per version, or appropriate async API | Transaction scope, streaming records, close/cancel, query cost |
| **DynamoDB** | AWS SDK v2 **DynamoDbClient.getItem(...)** | **DynamoDbAsyncClient** returning CompletableFuture | NIO HTTP provider, connection/credential setup, retry/throttling |
| **Elasticsearch/OpenSearch** | Synchronous HTTP search client | Version-compatible async transport/client | Client/server compatibility, response size, query execution |
| **SQL if also integrated** | Synchronous blocking **JDBC** | **R2DBC** via supporting driver | Transaction context, connection pool, semantics differing from JDBC |

**Note:** a product's name alone does not determine its API. For instance, **MongoCollection** exists in different packages; the synchronous one returns documents/cursors while the reactive one returns **Publisher**. For Cassandra, an async completion stage does not automatically produce a **Flux** with tight per-row backpressure. For Neo4j, **RxSession/ReactiveSession** APIs and transaction methods differ across major versions; avoid copying examples mismatched to your dependency.

### 7.1. Checklist Before Calling It "Native Non-Blocking"

- Does the I/O path yield control while the socket waits, or hold a worker thread?
- Does client/connection creation block, and is a client accidentally created per request?
- Do convert/map callbacks perform I/O or heavy CPU work?
- Is the `Publisher` tied to DB cursor/page fetch **demand**?
- Does canceling the subscription stop fetching/close the cursor/session, or merely drop the consumer?
- Can the query load all results into memory before emitting `onNext`?
- Where are limits on connections, in-flight operations, page size, queues, and timeouts configured?
- Do overloads and API names match the **actual dependency version** running?

## 8. MongoDB: Synchronous Java Driver vs Reactive Streams Driver

### 8.1. Synchronous Client Example

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;

public final class SyncCourseStore {
    private final MongoCollection<Document> courses;

    public SyncCourseStore(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    public Document find(String tenantId, String courseId) {
        return courses.find(and(
            eq("tenantId", tenantId),
            eq("courseId", courseId)
        )).first(); // synchronous API: may wait for I/O on caller.
    }
}
~~~

Calling **first()** on the synchronous API can hold the thread while waiting on the database. Returning **Mono.just(store.find(...))** does not change that.

### 8.2. Reactive Streams MongoDB Driver Example

~~~java
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;
import static com.mongodb.client.model.Filters.*;

public final class ReactiveCourseStore {
    private final MongoCollection<Document> courses;

    public ReactiveCourseStore(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    public Mono<Document> find(
            String tenantId, String courseId) {
        return Mono.from(courses.find(and(
            eq("tenantId", tenantId),
            eq("courseId", courseId)
        )).first());
    }

    public Flux<Document> publishedCourses(String tenantId) {
        return Flux.from(courses.find(and(
            eq("tenantId", tenantId),
            eq("status", "PUBLISHED")
        )).limit(100));
    }
}
~~~

Both classes use **MongoCollection** but belong to **two different packages**. In the reactive example, **Mono.from(Publisher)** takes at most one result; **Flux.from(Publisher)** emits multiple documents. It does not automatically guarantee:

- Indexes on `tenantId`/`courseId`/`status` have been created.
- Queries are sufficiently bounded; `limit(100)` is an illustrative policy.
- `tenantId` passed **authorization** before querying.
- Downstream callbacks perform no blocking work.
- All cursor/session cleanups satisfy requirements on cancel/timeout; verify with your driver version and tests.

Never use **Flux.fromIterable(syncFindIterable)** as a substitute for the native driver and call it non-blocking I/O. An `Iterable` can invoke synchronous `cursor.next()` on the subscribing thread.

### 8.3. Spring Data Reactive MongoDB

With Spring Data Reactive MongoDB:

~~~java
import org.springframework.data.mongodb.repository.ReactiveMongoRepository;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;

public interface ReactiveCourseRepository
        extends ReactiveMongoRepository<CourseDocument, String> {

    Mono<CourseDocument> findByTenantIdAndCourseId(
        String tenantId, String courseId);

    Flux<CourseDocument> findByTenantIdAndStatus(
        String tenantId, String status);
}
~~~

**CourseDocument** is a project-defined domain document class with appropriate field mappings. Reactive repositories must be configured to use **Reactive Mongo infrastructure/driver**, not merely changing return types on a synchronous repository and casting. Also cap the cardinality of methods returning `Flux`; finding by status can emit a huge number of items. Consider paginated/sorted queries, backpressure, and server-side limits per the specific API.

### 8.4. A Reactive Query Can Still Be Slow

If MongoDB has to `COLLSCAN` millions of documents due to a missing index, a non-blocking driver does not make the query fast. Worker threads may stay freer, yet connections/DB remain busy and requests still suffer high latency. Measure query plans, **batchSize**, number of documents, p95/p99 latency, and buffer pressure. Avoid calling unbounded **collectList()** on a `Flux` returning millions of documents.

## 9. Redis: Lettuce Synchronous, Asynchronous, and Reactive Interfaces

Redis serves fast key-value queries, yet a network round trip still takes waiting time. Depending on client and method, the Java caller may be blocked.

### 9.1. Synchronous Lettuce Command

~~~java
import io.lettuce.core.api.StatefulRedisConnection;

String readSync(
        StatefulRedisConnection<String, String> connection,
        String key) {
    return connection.sync().get(key); // synchronous command
}
~~~

If called inside an event-loop callback, this command can hold the thread while waiting for Redis.

### 9.2. Asynchronous Lettuce + Reactor Adapter

~~~java
import io.lettuce.core.api.async.RedisAsyncCommands;
import reactor.core.publisher.Mono;

public final class RedisCourseCache {
    private final RedisAsyncCommands<String, String> commands;

    public RedisCourseCache(
            RedisAsyncCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String cacheKey) {
        return Mono.defer(() ->
            Mono.fromCompletionStage(commands.get(cacheKey))
        );
    }
}
~~~

**commands.get(cacheKey)** returns a `RedisFuture` per Lettuce's async API; adapting to `CompletionStage`/`Mono` allows continuing a Reactor pipeline. **Mono.defer** defers dispatching the command until subscription. Asynchrony comes from **Lettuce async commands and its network transport implementation**, not from the mere existence of `Mono`.

Never call **RedisClient.connect()** on every `GET` request and expect connecting to be non-blocking because the result is wrapped in `Mono`. Establishing connections, DNS/TLS, and credentials have their own lifecycle/costs. Initialize the client and manage connections according to application lifecycle.

### 9.3. Reactive Lettuce Commands

Lettuce also provides a reactive API for many commands (version-dependent):

~~~java
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;

public final class RedisReactiveCache {
    private final RedisReactiveCommands<String, String> commands;

    public RedisReactiveCache(
            RedisReactiveCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String key) {
        return commands.get(key);
    }
}
~~~

Just because a command returns `Mono` does not mean Redis will handle 100,000 GET/second under all conditions. Bound in-flight commands, cache key cardinality, payload size, connection health, and Redis server throughput. A slow subscriber may not stop **Redis server-side work** item-by-item, especially once commands are dispatched.

### 9.4. Cache Miss, Timeout, and Fallback

Redis **GET** can return no value, which adapters usually represent as `Mono.empty` or a converted null per API. Never use **onErrorResume(e -> Mono.empty())** for all errors, because:

- A cache miss is a valid result.
- Timeout/network/credential errors need distinct metrics.
- Falling back to MongoDB can cause a **cache stampede** if Redis goes down.
- A synchronous MongoDB fallback inside `flatMap` reintroduces blocking into the pipeline.

Proper fallback must classify errors, limit concurrency/retries, and use the right driver on the source-of-truth read path.

## 10. Cassandra: `CompletableFuture` Is Not Automatically a Row-Backpressured Publisher

In Java Driver 4.x, **CqlSession.execute(...)** is the synchronous API, while **executeAsync(...)** returns a completion stage for one asynchronous page of results.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> queryFirstPage(
        CqlSession session, String tenantId) {
    SimpleStatement statement = SimpleStatement.builder(
            "SELECT course_id, title FROM courses_by_tenant "
            + "WHERE tenant_id = ?")
        .addPositionalValue(tenantId)
        .setPageSize(100)
        .build();

    return Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(statement)));
}
~~~

This snippet uses the **CompletionStage** returned by the async Java Driver; **subscribeOn(boundedElastic)** is unnecessary if the `executeAsync` path is truly asynchronous I/O under the configured driver/runtime. **Mono.defer** ensures the operation is initiated when a subscriber attaches. Still:

- **Session** must be created/managed per application lifecycle; initial connections and credentials can be costly.
- **SimpleStatement** must use a valid partition key; queries outside the key can fail or be very expensive.
- **executeAsync** returns one page; it does not automatically produce a `Flux` of all rows with full backpressure.
- Row mapping, fetching next pages, cancellation, and timeouts/retries must follow explicit rules.
- Completion callbacks may run on driver threads; do not place heavy blocking work inside them.

### 10.1. Asynchronous Pagination

In Java Driver 4.x, **AsyncResultSet.currentPage()** exposes rows of the current page and **fetchNextPage()** can return a `CompletionStage` for the next page:

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<Row> streamPages(Mono<AsyncResultSet> firstPage) {
    return firstPage
        .expand(page -> page.hasMorePages()
            ? Mono.fromCompletionStage(page.fetchNextPage())
            : Mono.empty())
        .concatMapIterable(AsyncResultSet::currentPage);
}
~~~

This is an **illustrative pattern**: **expand** may proactively query subsequent pages before downstream finishes consuming every row of the current page, depending on semantics/prefetch. Therefore, **do not claim this is streaming from Cassandra with strict per-row backpressure**. For large jobs or when memory and I/O must be bounded, design a cursor/paging adapter with **bounded prefetch**, avoiding fetching the next page prematurely, supporting stop-on-cancel, and persisting paging state if resumption is required.

**Cassandra paging state is not an arbitrary token a client can reuse on another query**; if an HTTP API exposes continuation, bind it to tenant/query/page size and validate permissions/format/version.

## 11. Neo4j, DynamoDB, and Search Clients: Read Semantics Accurately

### 11.1. Neo4j

The Neo4j Java Driver provides synchronous and reactive/async APIs depending on version. With the synchronous API:

~~~java
try (var session = driver.session()) {
    return session.executeRead(tx ->
        tx.run(
            "MATCH (c:Course {tenantId:$tenantId, courseId:$id}) "
                + "RETURN c.title AS title",
            org.neo4j.driver.Values.parameters(
                "tenantId", tenantId, "id", id))
        .single().get("title").asString()
    );
}
~~~

This is a **synchronous fragment** using existing `driver`, `tenantId`, and `id` variables, not a reactive driver. Wrapping the whole fragment in **Mono.just(...)** still blocks. With native reactive Neo4j APIs, choose the exact **ReactiveSession/RxSession** type and transaction API matching your major version, convert the `Publisher` to `Mono`/`Flux`, perform non-blocking mapping, and manage session/transaction close/cancel.

**Neo4j queries with large path expansions** can still be slow even if Java does not hold a waiting thread. Bound depth, fan-out, result count, deadlines, tenant/path boundaries, and indexes according to workload. A reactive driver does not allow skipping permission checks on intermediate nodes or relationships.

### 11.2. DynamoDB AsyncClient

With AWS SDK for Java 2.x:

~~~java
import reactor.core.publisher.Mono;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public Mono<GetItemResponse> getItemAsync(
        DynamoDbAsyncClient client, GetItemRequest request) {
    return Mono.defer(() ->
        Mono.fromFuture(client.getItem(request)));
}
~~~

**DynamoDbAsyncClient.getItem** returns **CompletableFuture**. With an async HTTP provider supporting non-blocking I/O, the caller does not block on the socket like synchronous `DynamoDbClient`. However:

- Credentials/region/HTTP client bootstrap may have their own behavior.
- Retries/throttling can still prolong latency.
- `GetItem` by full key, GSIs, and `Query` paging still obey DynamoDB limits.
- Future completion does not mean a multi-system business transaction has completed.
- Mapping responses, parsing large payloads, and verifying signatures inside callbacks still consume CPU.

Never write **Mono.just(client.getItem(request).join())**: `join` waits on the future and blocks the caller.

### 11.3. Elasticsearch/OpenSearch Async Transport

A search client having async methods or future responses coordinates HTTP I/O asynchronously. Yet heavy Query DSL, deep pagination, or large wildcards/fuzzy/aggregations still consume CPU/heap on the search cluster. If Java turns a large JSON response into a **List** of hundreds of thousands of hits before emitting a `Flux`, the pipeline **is no longer memory-efficient streaming** despite invoking the HTTP client asynchronously.

What matters is **API pagination + response limits + backend query budget**, not merely async method names. When replacing Elasticsearch with OpenSearch, check client/server compatibility, auth, cancellation, and transport behavior.

## 12. Backpressure: Downstream `request(n)` Does Not Control All Resources

Reactive Streams describes **demand** between `Publisher` and `Subscriber`. The `Subscriber` can request at most `n` items, and a protocol-compliant `Publisher` must not emit `onNext` exceeding that demand. At the database layer, however, a dispatched query may already be running; the client may have read a batch or page; connection pools, socket buffers, and queues still require separate management.

~~~mermaid
flowchart LR
    A["Subscriber request(n)"] --> B["Reactor operators"]
    B --> C["Reactive driver Publisher"]
    C --> D["Client/page/network buffers"]
    D --> E["NoSQL server query"]
    E --> D
    D --> C
    C --> B
    B --> F["Subscriber onNext"]
~~~

### 12.1. Different Levels of Limits

| Layer | What to Bound | If Ignored |
| --- | --- | --- |
| HTTP/API | pageSize, byte size, request timeout | Client demands all data |
| Reactor | demand, concurrency, prefetch, buffering | Heap/queues grow when downstream is slow |
| Driver | batch size, in-flight requests, connections | Pool/transport overloaded |
| NoSQL server | page/read/write limits, query timeout, cost | High CPU, disk, network, and hot partitions |
| Worker | blocking task count / queue | `boundedElastic` saturation |
| Cross-system | retries, rate limit, tenant quota | Retry storm, noisy neighbor |

**Backpressure does not replace any row in this table.** A publisher might honor `request(n)`, yet if the source preloaded the entire dataset into a `List`, heap is already occupied.

### 12.2. `collectList` Can Break Streaming

~~~java
// Dangerous with unbounded results:
Mono<java.util.List<Course>> all =
    reactiveStore.findAll().collectList();
~~~

**collectList** retains items in memory until the source completes. With 5 million documents or a never-ending stream, this becomes a memory hazard/hang even with a native reactive source. When the UI needs 20 items, place limits at the **query/database** and API; do not use `collectList` as a substitute for pagination.

~~~java
// Safer example when source is already query-bounded:
Mono<java.util.List<Course>> page =
    reactiveStore.findPublishedPage(tenantId, 50)
        .collectList();
~~~

`findPublishedPage` is an illustrative abstraction and **must genuinely use server-side limit/cursor paging**. Calling **take(50)** alone on a source that eagerly fetches millions of items may not cut database cost.

### 12.3. `limitRate` Is a Demand-Shaping Tool, Not a Query `LIMIT`

~~~java
Flux<Course> courses =
    reactiveStore.findAll()
        .limitRate(32);
~~~

**limitRate** reshapes how downstream demand is requested upstream per Reactor semantics; it is **not a server-side `LIMIT 32`** and does not reduce total result rows if the subscriber consumes to completion. If the source fetches in large batches, the network/driver can still prefetch more than the downstream request chunk depending on implementation.

### 12.4. `onBackpressureBuffer` May Just Shift Congestion to the Heap

~~~java
Flux<Event> events = fastEventSource
    .onBackpressureBuffer(100);
~~~

This is an item-count-bounded buffer at that operator, not a guarantee that the entire pipeline holds at most 100 items. When the source emits too fast, the buffer can overflow according to operator/version semantics. Using an unbounded buffer can grow memory indefinitely. Pick an explicit overflow policy: is dropping valid or not, error, upstream backpressure, or rate limiting at the source.

**Never drop financial writes, permission changes, or events requiring full processing** just to avoid backpressure. For such domains, use a broker/queue with retention, checkpoints, retries, and recovery mechanisms.

## 13. `flatMap` Concurrency, Ordering, and Load Levels

An API receives 500 course IDs and needs to fetch metadata for each course. Using unrestricted **flatMap** on a large source can put many requests in flight simultaneously. Reactor `flatMap` provides a **concurrency** overload to cap this:

~~~java
Flux<Course> loadCourses(
        Flux<String> ids, ReactiveCourseStore store) {
    return ids.flatMap(
        id -> store.find("org-42", id),
        8
    );
}
~~~

**8** is the concurrency limit at this operator, not automatically a global limit across all HTTP requests. If 100 concurrent requests open `flatMap` with 8, the database may see hundreds of concurrent operations (depending on other factors). Additional controls are needed at the service, driver pool, rate limiter, or tenant quotas.

### 13.1. `flatMap` Can Reorder Results

~~~java
Flux<Course> unordered = ids.flatMap(
    id -> reactiveStore.find(tenantId, id),
    8
);
~~~

Queries return at different times; results may not preserve the original ID order. If that order is required:

~~~java
Flux<Course> ordered = ids.concatMap(
    id -> reactiveStore.find(tenantId, id)
);
~~~

**concatMap** processes inner publishers in order and usually does not allow multiple inner publishers to progress concurrently like `flatMap`; this reduces fan-out but can increase latency. When you need concurrency while preserving output order, consider **flatMapSequential** with clear bounds and measure memory/latency.

### 13.2. Prefetch Differs from Concurrency

Reactor operators can prefetch upstream/inner streams using their own strategies. Concurrency bounds the number of inner publishers coordinated simultaneously; prefetch affects demand/buffering. Never assume **flatMap(..., 8)** means the entire pipeline holds strictly 8 items in memory. Check overload/version details and measure heap when items carry large payloads.

### 13.3. When Should You Batch Instead of N Queries?

Before tuning `flatMap`, ask whether you can:

- Query MongoDB with a bounded **IN** list instead of 100 Get/Find calls?
- Use Redis **MGET** or pipelining per appropriate contract?
- Design Cassandra tables by access pattern to query one partition instead of arbitrary fan-out?
- Use DynamoDB **BatchGetItem** with unprocessed keys/retry instead of per-ID `GetItem`?
- Use Neo4j **UNWIND $ids** for multiple lookups in one bounded query?

Batches also have size, item-count, and cost limits; never create unbounded batches. A reactive API does not cure an inefficient N+1 query design.

## 14. Cancellation: Not an Absolute Kill Switch at the Database

When an HTTP client closes the connection, a subscription may be **canceled**. The outcome of cancellation depends on each layer:

~~~text
HTTP client disconnect
   -> WebFlux downstream cancel
   -> Reactor subscription cancel
   -> driver publisher/future cancellation (if supported)
   -> network command in flight?
   -> database server query already dispatched?
~~~

An operation may already have committed/written before cancellation arrives. A completed future may have nothing left to cancel. A blocking thread executing a method unresponsive to interruption continues until I/O times out. Therefore:

- **Cancel is not a transaction rollback.**
- **Cancel does not guarantee the query stopped running on the DB.**
- **Cancel does not prove a write did not happen.**
- **Cancel does not replace server-side time limits/deadlines.**
- Driver/resource cleanup must be verified per version and API style.

### 14.1. Timeout Limits Waiting for Signals, Not Necessarily Stopping Source Work

~~~java
Mono<Course> timed =
    reactiveStore.find(tenantId, id)
        .timeout(java.time.Duration.ofSeconds(2));
~~~

**timeout** produces an error if the source fails to signal in time per operator semantics and can cancel upstream. Yet the database may keep running. If business rules require queries not to consume resources beyond 2 seconds, combine **driver request timeouts**, **server execution timeouts** where supported, connection deadlines, and the overall API deadline.

### 14.2. Timeout on a Blocking Wrapper

~~~java
Mono<Course> timedBlocking =
    Mono.fromCallable(() -> blockingStore.find(id))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(java.time.Duration.ofSeconds(2));
~~~

Downstream may receive a timeout after 2 seconds, yet the worker can remain stuck waiting on driver I/O if it does not support effective cancellation/interruption. This risks **filling the worker pool with overdue tasks**. Reactor's timeout alone does not replace the synchronous MongoDB driver's timeout.

### 14.3. `doFinally` to Observe Completion, Error, and Cancellation

~~~java
Flux<Course> monitored = reactiveStore.findPublished(tenantId)
    .doFinally(signalType -> {
        metrics.recordTermination(signalType.toString());
    });
~~~

**metrics** is an application-defined abstraction. **doFinally** sees termination signals such as `complete`, `error`, or `cancel` per Reactor; it is a suitable place to record metrics or perform lightweight cleanup callbacks, and **must not hold long-blocking session-closing calls** if the callback runs on the event loop.

### 14.4. `usingWhen` for Asynchronous Resources

When resources such as async sessions/transactions require async close/rollback, Reactor offers **usingWhen** to coordinate acquisition, usage, and cleanup across `complete`/`error`/`cancel`:

~~~java
// Pseudocode: sessionApi.open/close/rollback all return Publisher.
Flux<Row> rows = Flux.usingWhen(
    sessionApi.open(),
    session -> sessionApi.query(session, tenantId),
    session -> sessionApi.close(session),
    (session, err) -> sessionApi.rollbackAndClose(session),
    session -> sessionApi.close(session)
);
~~~

This is **pseudocode**; `sessionApi` and `Row` are not universal APIs across every driver. If `session.close` actually blocks, offload cleanup to `boundedElastic` or use another driver API; wrapping in `Mono`/`Flux` does not make close non-blocking. Verify rollback semantics and read-only/write scope per database.

## 15. Retries in a Reactive Pipeline Can Amplify Load

A transient error can be retried, yet the **retry** operator does not automatically know whether a command is idempotent:

~~~java
Mono<Course> read = reactiveStore.find(tenantId, id)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            2, java.time.Duration.ofMillis(100))
    );
~~~

This example retries on errors per the `Retry` policy, but **does not filter error types**. Never apply it as-is to charging money or incrementing counters. Production must filter exception classes explicitly:

~~~java
Mono<Course> read = reactiveStore.find(tenantId, id)
    .retryWhen(
        reactor.util.retry.Retry
            .backoff(2, java.time.Duration.ofMillis(100))
            .filter(this::isTransientReadFailure)
    );
~~~

**isTransientReadFailure** is an adapter-implemented business predicate that understands the actual driver's exception codes. Never retry validation, syntax, unauthorized, or business conflict errors.

### 15.1. Cold Publishers and Side Effects on Retry

Many Publishers are **cold**: each new subscription can trigger a new I/O call. Retries typically re-subscribe. Therefore:

~~~java
// Do not use for non-idempotent operations without deduplication.
Mono<Void> charge = billingAdapter.charge(orderId, amount)
    .retry(3);
~~~

An attempt that committed while its response timed out can cause the retry to charge again. With DynamoDB, MongoDB, Cassandra, or Neo4j, you need **stable `operationId`, business keys/conditions, appropriate transactions/consistency, and unknown-outcome reconciliation**, rather than trusting Mono retry to prevent duplicate effects.

### 15.2. Hot vs Cold and `cache()`

~~~java
Mono<Course> source = reactiveStore.find(tenantId, id);
Mono<Course> shared = source.cache();
~~~

**cache()** can retain terminal signals/values and share them among multiple subscribers per Reactor semantics; it can also hold stale data or errors longer than desired. Never use unbounded `cache()` for data containing permissions or rapidly changing prices. If caching is needed, design TTL, invalidation, tenant scope, and memory bounds.

Conversely, calling **source.subscribe()** manually inside a service method while returning a different `Mono` detaches work from the HTTP lifecycle and cancellation. Prefer **returning the Publisher for the framework to subscribe** and composing all work inside the chain.

## 16. Reactive Transactions and `ThreadLocal` Are Not Automatically Compatible

In imperative code, transaction or security contexts may bind to **ThreadLocal**. In a reactive pipeline, execution can hop threads via `publishOn`/`subscribeOn`, driver callbacks, and different schedulers. **You cannot assume a thread-bound transaction/context automatically follows every operator.**

### 16.1. Spring Reactive Transactions

When using Spring reactive transaction infrastructure with a supporting driver, transaction context is usually managed via **Reactor Context** rather than purely a `ThreadLocal`; developers must compose operations within the reactive transaction scope.

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<OrderResult> transfer(
        ReactiveStore store,
        TransactionalOperator operator,
        String tenantId, String fromId, String toId) {
    return operator.transactional(
        store.debit(tenantId, fromId)
            .then(store.credit(tenantId, toId))
            .thenReturn(new OrderResult("OK"))
    );
}
~~~

This is an **application example of a transaction pattern**, not a transaction supported across every NoSQL store. **ReactiveStore** and **OrderResult** are project abstractions. MongoDB multi-document transactions, Redis `MULTI/EXEC`, Cassandra lightweight transactions, Neo4j transactions, and DynamoDB `TransactWriteItems` have different scopes and limits. You cannot wrap a MongoDB debit and a Cassandra credit in one `TransactionalOperator` and claim cross-database atomicity.

### 16.2. Blocking Inside a Transaction Callback Still Blocks

~~~java
return operator.transactional(
    reactiveStore.find(tenantId, id)
        .map(course -> {
            legacyAuditClient.writeSync(course.id()); // blocking
            return course;
        })
);
~~~

**TransactionalOperator** does not turn **legacyAuditClient.writeSync** into non-blocking I/O nor make an external audit system part of the transaction. Separate external side effects into an idempotently designed flow/outbox, or if blocking is unavoidable, isolate, bound, and clearly document its semantics.

### 16.3. Reactor Context Is Not Security Authorization

~~~java
Mono<String> trace = Mono.deferContextual(ctx ->
    Mono.just(ctx.getOrDefault("traceId", "unknown"))
);

Mono<String> traced = trace.contextWrite(
    reactor.util.context.Context.of("traceId", "trace-123")
);
~~~

**Reactor Context** propagates subscription-scoped metadata. However, a **`tenantId` string in Context** does not itself prove the user is authorized to access that tenant. Context must be populated by authenticated security infrastructure and permissions verified before the DB request. When bridging to `CompletableFuture`, non-Reactor callbacks, or custom schedulers, context propagation may require explicit bridging; do not rely implicitly on `ThreadLocal`/MDC.

### 16.4. Cancellation and Transactions

If downstream cancels before a transaction finishes, the framework/driver must roll back/clean up per actual semantics. Yet when a client receives a timeout, do not assume the database did not commit. For non-idempotent writes, design read-back/reconciliation by `operationId`. Never place external side effects (sending email, third-party payments) inside retryable transaction callbacks.

## 17. End-to-End API: Combining MongoDB and Redis Without Blocking the Event Loop

Suppose a catalog uses **MongoDB as source-of-truth**, **Redis as cache**, and a **WebFlux controller** returning **Mono&lt;CourseView&gt;**. A sound flow:

~~~mermaid
flowchart TD
    A["GET /tenants/{tenant}/courses/{id}"] --> B["Authentication + authorization"]
    B --> C["Validate tenantId/courseId"]
    C --> D["Lettuce async/reactive GET tenant-scoped key"]
    D --> E{"Cache hit?"}
    E -- "Yes" --> F["Small deserialize, map DTO"]
    E -- "No" --> G["Mongo reactive find by tenant + courseId"]
    G --> H["Bounded / TTL async cache put"]
    H --> F
    F --> I["Mono<CourseView> to WebFlux"]
    D -- "Redis error" --> J["Circuit breaker + controlled fallback"]
    J --> G
~~~

**Two key points:**

1. Truly **async/reactive Redis/Mongo APIs** avoid holding the event loop while waiting on sockets, yet deserialization/mapping and authorization code can still burn CPU or block if a developer inserts other I/O.
2. A Redis outage causing many concurrent cache misses/fallbacks can trigger a **cache stampede** on MongoDB. Bound concurrency, deadlines, and circuit breakers; never use an unconditional **onErrorResume** on all errors to flood the DB with thousands of requests.

### 17.1. Service Composition Sketch

~~~java
import reactor.core.publisher.Mono;

public final class CourseReadService {
    private final CourseCache cache;
    private final CourseRepository repository;

    public CourseReadService(
            CourseCache cache, CourseRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    public Mono<CourseView> find(
            String authorizedTenantId, String courseId) {

        String cacheKey = "course:"
            + authorizedTenantId + ":" + courseId;

        Mono<CourseView> source = Mono.defer(() ->
            repository.find(authorizedTenantId, courseId)
                .map(CourseView::from)
                .flatMap(view ->
                    cache.put(cacheKey, view)
                        .onErrorResume(
                            CacheWriteException.class,
                            err -> Mono.empty())
                        .thenReturn(view)
                )
        );

        return cache.get(cacheKey)
            .switchIfEmpty(source)
            .onErrorResume(
                CacheReadException.class,
                err -> source
            );
    }
}
~~~

This is an **application skeleton**; `CourseCache`, `CourseRepository`, `CourseView`, and exception classes are domain abstractions not defined here. **cache.get/put** must be truly async Publishers, and `repository` must use the reactive MongoDB driver. **source** uses `Mono.defer` so the Mongo query does not execute during assembly. This logic intentionally falls back only on classified cache read errors; it does not mask authentication, decoding, database, or business validation errors.

**Note:** in practice, `onErrorResume` on `cache.put` should avoid swallowing alarming errors; at least record appropriate metrics/logs. If `cacheKey` concatenates raw IDs containing delimiters, use unambiguous encoding and avoid raw PII. TTL, stale values, invalidation, and cache key versioning belong in the cache adapter.

### 17.2. Endpoint at the WebFlux Boundary

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public final class CourseController {
    private final CourseReadService service;
    private final CourseAuthorizer authorizer;

    public CourseController(
            CourseReadService service,
            CourseAuthorizer authorizer) {
        this.service = service;
        this.authorizer = authorizer;
    }

    @GetMapping("/tenants/{tenant}/courses/{id}")
    public Mono<CourseView> get(
            @PathVariable String tenant,
            @PathVariable String id) {
        return authorizer.requireReadAccess(tenant)
            .then(service.find(tenant, id));
    }
}
~~~

This is also a skeleton: **CourseAuthorizer.requireReadAccess** must check the principal, tenant membership, and read permission and return a `Mono` reflecting the decision; not a function that always completes. **service.find** only builds a Publisher when the controller is called; cache/repository inside must be lazy and cause no I/O before authorization. Missing data must map to HTTP 404 per application rules; dependency errors must never be converted into 404.

Production also needs input validation, deadlines, typed error mapping, trace context, rate limiting, metrics, and service client lifecycle configuration. Do not equate WebFlux with every middleware, logging filter, and security adapter being non-blocking; review them all.

### 17.3. When to Choose Synchronous Architecture Over a Reactive Pipeline

If most libraries (JDBC, legacy SDKs, file system) are synchronous and current throughput is moderate, **Spring MVC + synchronous clients + bounded workers/virtual threads** can be easier to maintain than layers of reactive facades and scheduler shifts. When adopting WebFlux to handle many I/O-bound requests, invest in **native async clients**, end-to-end chain control, and team training.

A responsible engineering decision relies on **concurrent request volume, I/O types, latency, DB capacity, heap, thread utilization, business complexity, and debuggability**, not on framework names.

## 18. Observability: Proving Which Operation Is Blocking

### 18.1. Production Symptoms

| Signal | What It May Indicate |
| --- | --- |
| Event-loop p95 task delay increases | A callback is holding the event loop long, or CPU contention |
| Thread dump shows `reactor-http-nio` inside synchronous driver | Likely blocking I/O on the event loop |
| `boundedElastic` active tasks/queue grow | Too many blocking wrappers or slow downstream |
| Connection pool wait increases | Driver/DB pool is the bottleneck |
| MongoDB/Cassandra query p99 rises | Query/index/hot partition/cluster overload |
| Retry attempts rise alongside timeouts | Retry storm or infrastructure failure |
| Many in-flight subscriptions | Unbounded fan-out, slow downstream |
| Heap grows with record count | Unbounded `collectList`/buffer/prefetch |
| Cancellations rise while DB ops stay high | Source work is not being canceled accordingly |
| 5xx/429 responses increase | Overload, queue exhaustion, rate limiting |
| Many sessions/cursors remain open | Resource cleanup/lifecycle bug |

**Do not judge good or bad by thread count alone.** Native async may use fewer threads yet add queue/network/DB time, whereas synchronous with well-sized pools can meet SLAs. Measure **throughput, p50/p95/p99 latency, CPU, heap, in-flight count, queue depth, resource leaks, and errors** together.

### 18.2. Java Flight Recorder, Thread Dumps, and Tracing

JFR/async-profiler/thread dumps reveal CPU hotspots, lock contention, stacks waiting on I/O, and which thread executes callbacks. For Reactor/Netty, trace stages:

~~~text
HTTP incoming
  -> authorize
  -> cache GET
  -> Mongo find
  -> deserialize/map
  -> response encode
~~~

Attach trace IDs to metrics/logs safely and measure duration per stage. **Never log raw Mongo query parameters, Redis values, session tokens, tenant secrets**, or sensitive payloads to debug reactive scheduling. Propagate tracing context via Reactor Context and connector adapters properly; `ThreadLocal` MDC is not guaranteed across scheduler shifts.

### 18.3. BlockHound and Blocking Detection Tools

**BlockHound** can instrument and detect certain blocking operations on threads marked non-blocking in a Reactor environment. It is a **useful tool in test/dev**, not proof that every blocking call is detected:

- Requires Java/JVM instrumentation, library, and BlockHound version compatibility.
- Can produce false positives or miss unrecognized blocking calls.
- If blocking happens on `boundedElastic`, the tool may not flag it as an error, yet the pool can still saturate.
- Do not enable instrumentation in production without evaluating overhead and compatibility.

An illustrative test can call **BlockHound.install()** in test bootstrap and deliberately place **Thread.sleep** inside a callback running on a Reactor parallel event-like worker, expecting detection. Verify setup against your project's JDK and Reactor version. More important are **API review and measuring runtime behavior**.

### 18.4. Load Testing Multiple Implementations

Create endpoints with the same query and data shape:

~~~text
A. WebFlux -> Mono.just(syncMongo.find(...))
B. WebFlux -> ReactiveMongoDriver.find(...)
C. WebFlux -> Mono.fromCallable(syncMongo.find(...))
              .subscribeOn(boundedElastic())
~~~

Measure across concurrency levels against the same MongoDB backend/dataset/index/query, with warm-up phases and avoiding cache bias. Expected architectural behavior:

- **A** risks holding event-loop threads when the sync call executes there.
- **B** can utilize I/O threads more efficiently, though performance still depends on driver/DB.
- **C** avoids holding the event loop via a worker pool, bounded by worker/queue/connection pools.

Do not assume **B always beats A and C in absolute latency**: it depends on connection counts, scheduler/callback overhead, serialization, CPU, and workload. Benchmark before choosing.

## 19. Testing Reactor and Checking Composition Bugs

### 19.1. `StepVerifier`: Verify Signals, Not Only Final Values

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveSignalsTest {
    @Test
    void emitsOneCourseAndCompletes() {
        Mono<String> publisher = Mono.just("course-42");
        StepVerifier.create(publisher)
            .expectNext("course-42")
            .verifyComplete();
    }

    @Test
    void propagatesErrors() {
        Mono<String> failed = Mono.error(
            new IllegalStateException("db unavailable"));

        StepVerifier.create(failed)
            .expectErrorMatches(error ->
                error instanceof IllegalStateException
                    && error.getMessage().contains("unavailable"))
            .verify();
    }
}
~~~

**reactor-test** is a separate test dependency. `StepVerifier` verifies `onNext`/`onError`/`onComplete` and includes tools for request/cancellation. It **does not prove a real MongoDB driver is non-blocking**, since `Mono.just` performs no I/O.

### 19.2. Testing Reactive Streams Demand

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemandTest {
    @Test
    void subscriberRequestsInBatches() {
        StepVerifier.create(Flux.range(1, 5), 0)
            .thenRequest(2)
            .expectNext(1, 2)
            .thenRequest(3)
            .expectNext(3, 4, 5)
            .verifyComplete();
    }
}
~~~

This test illustrates demand on **Flux.range**, not proof that Redis/Mongo/Cassandra performs the same number of network reads. To verify drivers, instrument query counts, page fetches, connection usage, and cancellation in integration tests.

### 19.3. Virtual Time for Timers

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class VirtualTimeTest {
    @Test
    void testsDelayWithoutRealWaiting() {
        StepVerifier.withVirtualTime(
                () -> Mono.delay(Duration.ofSeconds(10)))
            .thenAwait(Duration.ofSeconds(10))
            .expectNext(0L)
            .verifyComplete();
    }
}
~~~

**Virtual time** makes delay/timeout tests fast and deterministic when operators properly use the virtual scheduler; it **does not speed up real I/O** or make a synchronous DB call non-blocking. Pass a supplier so the publisher is created after the virtual scheduler is set up per `StepVerifier`'s contract.

### 19.4. Testing Which Scheduler a Blocking Wrapper Runs On

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class BlockingIsolationTest {
    @Test
    void blockingTaskIsOffloaded() {
        AtomicReference<String> name = new AtomicReference<>();

        Mono<String> result = Mono.fromCallable(() -> {
                name.set(Thread.currentThread().getName());
                return "ok";
            })
            .subscribeOn(Schedulers.boundedElastic());

        StepVerifier.create(result)
            .expectNext("ok")
            .verifyComplete();

        assertNotNull(name.get());
        assertTrue(name.get().contains("boundedElastic"));
    }
}
~~~

This test relies on the **runtime Scheduler thread name** for illustration and may need adjustment in environments using a VirtualThread-backed `boundedElastic` or a custom `Scheduler`. It proves only that the task was scheduled differently from the calling line in the test configuration; it **does not prove internal I/O is native non-blocking**, measure throughput, or guarantee production event-loop safety.

### 19.5. Integration Tests for Drivers and Cancellation

Real tests should:

1. Use MongoDB/Redis/Cassandra/Neo4j test instances or dedicated test environments matching driver versions.
2. Seed data larger than one page, including different tenants, missing records, and type-mismatched items.
3. Run a **reactive find**, verifying results and tenant scoping.
4. Simulate a **slow downstream** or small `request(n)`; observe actual page/network fetches.
5. Cancel after a few items; measure cursor/session/connection cleanup and how long the query keeps running.
6. Exercise Reactor timeouts and server/driver timeouts, verifying the connection pool does not leak.
7. Induce throttling/transient failures; verify retries are bounded and business errors are not retried.
8. Generate concurrent requests, measuring queues, p95/p99 latency, heap, `boundedElastic`, and DB pool usage.
9. Ensure no `block()` or synchronous client calls occur in event-loop callbacks.
10. Verify transaction/write idempotency upon response timeout or client disconnect.

Run these tests in controlled test environments; **never use production clusters to deliberately induce locks, timeouts, or connection saturation**. Do not alter QA scripts or module structure from this lesson; dedicated QA is handled separately.

## 20. Architectural Decision Table for a Java Service

Choose access patterns based on requirements rather than concluding "using Reactor is enough":

| Context | Viable Direction | Key Conditions |
| --- | --- | --- |
| Synchronous Java service, moderate load, stable driver | Synchronous MVC/imperative | Threads/pools/DB capacity and timeouts clear |
| WebFlux needing many concurrent MongoDB reads | Reactive MongoDB driver / Spring Data Reactive | Entire call chain free of blocking; proper queries/indexes/paging |
| WebFlux forced to call legacy synchronous SDK | `fromCallable + boundedElastic` | Isolation workaround; bounded queue/concurrency/deadline, replacement plan |
| Redis cache with Lettuce | Async/reactive commands | Connection lifecycle, cache stampede, fallback |
| Cassandra by partition key across many pages | `executeAsync/CompletionStage` + paging adapter | Backpressure/prefetch/cancel do not come free from futures |
| DynamoDB `GetItem`/`Query` | `DynamoDbAsyncClient` | NIO transport, throttling, pagination, business key |
| Large Neo4j traversal | Reactive driver per version | Bounded graph expansion, transactions, resource cleanup |
| Heavy blocking I/O on Java supporting virtual threads | MVC/virtual threads worth benchmarking | Blocking API keeps its semantics; DB pools and external systems still bound |
| Multi-million row batch export | Streaming/paging with checkpoints and bounded buffering | Never `collectList` everything; clear cancellation/partial-failure handling |

**Data correctness comes before API style.** A well-indexed partition-key query with explicit limits on a synchronous driver can be far more reliable than a `Flux` emitting millions of items from a poorly designed query. Reactive does not replace data modeling and does not fix hot partitions.

### 20.1. Overall Resource Budget Must Be Consistent

Example API policy:

~~~text
GET /courses?tenantId=...

authorization:  must be checked before DB
maxPageSize:    100 documents
maxInFlight:    bounded per service and tenant
DB deadline:    1.5 s
API deadline:   2 s
driver pool:    finite and instrumented
retry:          transient read errors only, bounded total attempts
buffer:         capped, never collectList entire history
cancel:         attempt cleanup, never claim DB rolled back
~~~

Numbers are illustrative and must reflect actual SLOs, p95/p99, DB throughput, and deployment topology. **An API deadline is not an absolute guarantee that the server query stopped immediately**, so configure timeouts appropriately across layers.

## 21. Code Review Checklist for Reactive Data Access

- Are the exact **driver and API package names** used at runtime verified?
- Is the I/O call genuinely async/non-blocking or merely wrapped in `Mono`/`CompletableFuture`?
- Is there any **Mono.just(blockingCall())**, **Future.join()**, or **block()** on the event loop?
- Do **map/filter/doOnNext/flatMap/onErrorResume** contain synchronous I/O, sleep, or heavy CPU?
- Are unavoidable synchronous SDKs properly **deferred + boundedElastic**?
- Are `Scheduler`s chosen accurately for blocking I/O vs CPU-bound work?
- Are `boundedElastic`, connection pools, and queues bounded and monitored?
- Is MongoDB using **com.mongodb.reactivestreams.client** or the synchronous package?
- Does Redis use Lettuce async/reactive commands properly without connecting per request?
- Is Cassandra `executeAsync` adapted properly with controlled pagination/prefetch?
- Are Neo4j transactions/cursors closed properly per driver version?
- Does `DynamoDbAsyncClient` have HTTP transport/credentials/timeouts configured properly?
- Do queries enforce tenant authorization, indexes, partition/graph bounds, and limits?
- Are there any unbounded **collectList**, caches, or buffers on large streams?
- Does `flatMap` have a concurrency budget and output ordering matching business needs?
- Is downstream backpressure properly understood relative to driver batching/network?
- Do cancellation, timeout, and error paths clean up sessions/cursors/connections?
- Is **cache miss** separated from **cache outage** without turning errors into 404?
- Do retries classify transient vs validation/business/authorization errors?
- Do writes/retries/unknown commit outcomes have idempotency keys and reconciliation?
- Are transactions scoped to the right engine without mixing `ThreadLocal` and Reactor Context?
- Are there no manual `subscribe()` calls for work that must live/die with the request?
- Are there `StepVerifier` unit tests and integration tests measuring I/O/paging/cancel/timeout?
- Are there metrics for event-loop latency, worker queues, DB pool waits, heap, and p99?
- Are sync/async/reactive benchmarked on the same dataset and workload?

## 22. Misconceptions to Eliminate

**"Returning `Mono` means non-blocking."** False. `Mono` only represents a signal; `Mono.just(syncCall())` executes `syncCall` immediately and can block.

**"Mono.defer automatically turns synchronous I/O into asynchronous."** False. It defers building the `Publisher`/running the lambda; if the lambda calls a blocking method, it still blocks when executed.

**"subscribeOn(boundedElastic) turns a database operation into non-blocking I/O."** False. It isolates blocking onto a finite worker thread, which remains held while waiting.

**"publishOn after `Mono.just` fixes earlier blocking."** False. Blocking already happened before `publishOn` received any signal.

**"map automatically runs on a different thread."** False. The callback runs on the thread emitting the signal unless explicitly shifted or determined by the source.

**"parallel() always makes I/O faster."** False. Blocking CPU workers delays other CPU tasks.

**"Having a `CompletableFuture` guarantees socket I/O does not block any thread."** Not necessarily. The future may result from blocking work on an executor; inspect the implementation.

**"A reactive driver makes an unindexed query fast."** False. Query plan, server workload, shards/partitions, and network remain limits.

**"Backpressure reduces database-queried items to exact `request(n)`."** Not by default. Drivers may fetch pages/batches, maintain queues, and have work already dispatched.

**"limitRate(20) equals database `LIMIT 20`."** False. `limitRate` shapes demand, not the total result limit on the server.

**"collectList is a convenient way to avoid losing items on large streams."** False. It retains all results in heap, risking OOM/hangs.

**"flatMap preserves input order by default."** False. Inner publisher results may arrive out of order; use `concatMap` or `flatMapSequential` if order matters.

**"flatMap concurrency=8 means at most 8 DB calls service-wide."** False. The limit applies only per operator/subscription; concurrent requests multiply it.

**"Canceling a subscription means the DB rolled back."** False. The query/write may already have executed/committed; cleanup depends on driver/version.

**"timeout(2s) definitely stops the MongoDB query on the server after 2 seconds."** False. Signal timeout may cancel upstream, but does not guarantee aborting server work.

**"retry(3) is always safe because reactive drivers handle idempotency."** False. Retrying can repeat non-idempotent writes, creating duplicates or double-incrementing counters.

**"Spring reactive transactions guarantee atomicity across MongoDB and Redis."** False. Transaction scope is governed by the engine/driver and does not become a distributed transaction.

**"Reactor Context has `tenantId`, so no authorization is needed."** False. Metadata does not prove permission.

**"BlockHound reported no errors, so there is no blocking."** False. The tool has limited instrumentation/compatibility scope and does not detect every blocking call or resource bottleneck.

**"Fewer threads always means higher throughput."** Unfounded. Measure throughput, p99, DB pools, CPU, memory, and error budgets.

## 23. Scenario Exercises

**Question 1 — `Mono.just`.** A WebFlux controller calls **Mono.just(syncMongo.find(id))**. When does waiting on MongoDB happen and why is this not non-blocking?

**Question 2 — `fromCallable`.** Rewrite Question 1 to defer the call to subscription time and isolate it on `boundedElastic`. Has it become native non-blocking I/O?

**Question 3 — `defer`.** Does **Mono.defer(() -> Mono.just(syncMongo.find(id)))** avoid blocking the event loop?

**Question 4 — `map` callback.** A reactive Mongo source emits documents, followed by **map(doc -> syncRedis.get(doc.key()))**. Where can blocking occur?

**Question 5 — `subscribeOn`/`publishOn`.** Why does **Mono.just(syncCall()).publishOn(boundedElastic)** not fix blocking?

**Question 6 — `parallel`.** A team moves a synchronous database call onto **Schedulers.parallel()**. What is the risk?

**Question 7 — Reactive driver.** Two classes share the name **MongoCollection**, one imported from `com.mongodb.client`, the other from `com.mongodb.reactivestreams.client`. What differences must be verified?

**Question 8 — Lettuce.** A service creates a `RedisClient`, connects, runs synchronous `GET`, and closes it per request while returning `Mono`. Why can the API still be slow/blocking?

**Question 9 — `CompletableFuture`.** A method named `getAsync` returns `CompletableFuture`, yet calls synchronous JDBC on an executor inside. Is that true non-blocking I/O?

**Question 10 — Cassandra.** Using `executeAsync` returns `AsyncResultSet`. Can you conclude all rows of the query are streamed with backpressure?

**Question 11 — Cassandra paging.** The driver returns a first page of 100 rows while downstream only calls `request(1)`. How much data may already have been fetched?

**Question 12 — `collectList`.** An API reads 5 million course documents and calls `collectList`. What risks exist despite the reactive Mongo driver?

**Question 13 — `limitRate`.** Setting `limitRate(10)` on a `Flux` returning an entire table: does it turn the query into a server `LIMIT 10`?

**Question 14 — Fan-out.** `flatMap(id -> asyncGet(id), 8)` runs across 200 concurrent HTTP requests. Are total in-flight requests capped at 8?

**Question 15 — Ordering.** A user provides IDs A, B, C and expects results in that exact order. Use `flatMap` or `concatMap`? What is the tradeoff?

**Question 16 — `cancel`.** A client closes the HTTP connection while a `PutItem` is in flight. Is it certain `PutItem` did not commit?

**Question 17 — `timeout`.** Reactor times out at 2 seconds, yet a synchronous driver lacks a socket timeout and ignores interruption. What can happen to workers?

**Question 18 — Retry write.** A POST uses `retry(3)` on a balance increment operation. After an initial timeout, the balance is incremented twice. What design is missing?

**Question 19 — Cache outage.** Redis fails; `onErrorResume` hits MongoDB on every request and overloads the DB. What controls are needed?

**Question 20 — Transaction.** A reactive pipeline writes Neo4j and MongoDB inside one Java method and claims an ACID cross-database transaction. Is that true?

**Question 21 — `ThreadLocal`.** A request switches threads after `publishOn`; code reads `tenantId` from an old `ThreadLocal` and gets `null`. What should be done?

**Question 22 — Reactor Context.** An HTTP client sends an arbitrary `tenantId` and the app places it into `Context`. Is authorization satisfied?

**Question 23 — `StepVerifier`.** A test for `Mono.just("ok")` finishes fast. Is that sufficient proof database access is non-blocking?

**Question 24 — BlockHound.** BlockHound raises no warnings in tests. Can you conclude no synchronous I/O exists?

**Question 25 — Driver selection.** Why does `DynamoDbAsyncClient.getItem` have different semantics from `Mono.fromCallable(() -> DynamoDbClient.getItem(...))`?

**Question 26 — Performance.** A WebFlux endpoint has high p99; thread dumps show idle event loops while MongoDB query p99 is slow. What should you inspect instead of adding Scheduler workers?

**Question 27 — Cursor cleanup.** A `Flux` reading hundreds of thousands of rows is canceled at row 50; why verify driver cursor/session cleanup?

**Question 28 — Streaming vs paging.** An Elasticsearch async client loads 50,000 hits into a `List` and wraps it in `Flux.fromIterable(list)`. Does `Flux` save memory here?

### Suggested Answers

1. **syncMongo.find** runs immediately when creating the `Mono`; the caller is held while waiting for I/O, posing a hazard to the event loop.
2. Use **Mono.fromCallable(() -> syncMongo.find(id)).subscribeOn(Schedulers.boundedElastic())**. This offloads blocking I/O, not true non-blocking socket I/O.
3. No. `defer` merely defers the lambda to subscription time; `syncMongo.find` still blocks the thread running the lambda unless isolated.
4. Inside the **map** callback receiving the document; if running on a driver/event-loop thread, synchronous Redis `GET` can stall it.
5. Because **syncCall()** already ran before `Mono.just` received the value; `publishOn` only shifts downstream signals afterward.
6. **parallel** targets CPU tasks; blocking DB calls tie up CPU workers and slow down other operators.
7. Synchronous `MongoCollection` returns results/cursors via a blocking API; reactive `MongoCollection` returns a `Publisher` with distinct demand/cancel semantics; verify package/runtime.
8. Connect/DNS/TLS and synchronous `GET`/close can block, churn connections, and waste round trips; manage client/connection lifecycles and use async/reactive commands where needed.
9. Not necessarily. It might use an executor to run blocking JDBC; `Future` represents a deferred result rather than guaranteeing non-blocking I/O.
10. No. `executeAsync` returns a page; a paging adapter and demand/cancel logic must be designed explicitly.
11. An entire page may have been fetched per page size and driver buffering even if downstream requested only one row; measure and use bounded paging.
12. **collectList** retains every item in heap, risking OOM, GC pressure, and increased latency; use query/page limits and bounded streaming jobs.
13. No. `limitRate` alters the upstream request pattern, not SQL/NoSQL server `LIMIT`.
14. No. `concurrency=8` applies per subscription/operator and multiplies across concurrent requests; global/tenant rate limiters and pool budgets are needed.
15. **concatMap** preserves order, typically reducing parallelism; **flatMapSequential** can combine concurrency with output ordering per Reactor semantics.
16. No. Cancellation does not confirm rollback; the write may have committed, requiring read-back and idempotency/`operationId`.
17. Downstream receives a timeout while the worker stays stuck waiting on the driver, filling the `boundedElastic` queue/pool; driver/socket/server deadlines are needed.
18. Use an `operationId`/dedup/conditional version or appropriate transaction, and reconcile unknown commit outcomes; never retry unconditionally.
19. Circuit breaker, bounded fallback concurrency, cache stampede prevention, rate limits, error classification, and metrics.
20. No. Each datastore has its own transaction scope; use saga/outbox/reconciliation for cross-system workflows.
21. Use reactive `Context` or framework-supported security context propagation instead of implicitly relying on `ThreadLocal` across scheduler hops.
22. No. Context carries metadata; real authentication and authorization are required before setting an authorized `tenantId`.
23. No. The test only verifies Reactor signals of an in-memory source; integration tests with the real driver, thread observation, paging/timeouts/load are required.
24. No. BlockHound has limited instrumentation/compatibility scope and does not detect every blocking call or resource bottleneck.
25. `AsyncClient` uses asynchronous transport/`CompletionStage` per client; the `fromCallable` wrapper still holds a worker thread during synchronous `GetItem`. Both remain subject to DynamoDB capacity/throttling.
26. Inspect query plans/indexes/partitions, MongoDB server load, connection pool wait, batch size, network/timeouts, and concurrency; idle schedulers do not fix a slow DB.
27. Upstream cancellation may need to kill cursors/close sessions; otherwise resources may linger until timeout. Verify per driver/version and cancel/error/complete signals.
28. No. The `List` already held 50,000 hits before `Flux` emitted anything; async transport does not change memory footprint. Use server-side pagination/`search_after` and bounded page processing.

## Key Takeaways

**An API returning `Mono`, `Flux`, or `CompletableFuture` does not automatically make its internal I/O non-blocking.** Examine the **driver and entire call chain**: is Publisher creation lazy, does a synchronous SDK block the event loop, do callbacks wait on files/DB/network, and which `Scheduler` executes them? **Mono.fromCallable + `boundedElastic`** isolates blocking tasks when the driver cannot yet be replaced; **native async/reactive drivers** eliminate holding a worker solely to wait on the network per their implementation. Both still require **server-side limits, proper queries/indexes, connection pools, concurrency caps, backpressure, timeouts, cancellation, idempotency, and resource cleanup**. Evaluate using **integration tests, thread dumps, BlockHound where compatible, `StepVerifier`, metrics, and load benchmarks**, not framework names or thread counts.
