# Avoiding Blocking Event-Loop Threads with Synchronous Storage Calls

A Java service built with Spring WebFlux receives hundreds of course lookup requests per second. Because the controller returns **Mono<CourseView>**, the engineering team assumes the endpoint is *non-blocking*. Underneath, however, the service calls the **MongoDB synchronous Java Driver** to load records and waits 250 ms for the database. As connections climb, event-loop threads stall waiting on I/O instead of serving other requests. System-wide latency spikes even though CPU utilization has not reached 100%.

**Core principle: a reactive API does not automatically turn synchronous storage calls into non-blocking operations.** To keep the event loop unblocked, trace the execution path from HTTP controller through repository, driver, connection pool, codec, logging, and transactions down to the storage server. When a synchronous client is unavoidable, isolate it onto a bounded scheduler rather than invoking it directly on the event loop. When a suitable native async/reactive driver exists, prefer that API while still bounding concurrency, backpressure, timeouts, and cancellation.

This lesson belongs to the **Asynchronous and Reactive** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module: examining how Java accesses document, key-value, wide-column, and graph NoSQL stores across MongoDB, Redis, Cassandra, and Neo4j, while evaluating indexes, consistency, transactions, scaling, and error handling. The focus here is not renaming methods to sound "reactive," but **eliminating or isolating blocking I/O on event-handling paths** and designing bounded storage access.

After studying this lesson, you will be able to:

- Identify a **blocking storage** call even when wrapped inside **Mono**, **Flux**, or **CompletableFuture**.
- Read thread execution diagrams for Reactor Netty, **subscribeOn**, and **publishOn**.
- Fix broken patterns like **Mono.just(syncFind())**, **map(x -> syncGet(x))**, **Future.join()**, and **block()** in WebFlux pipelines.
- Isolate synchronous SDKs with **Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())** without mistaking it for true non-blocking I/O.
- Pick the right Java reactive/async drivers for MongoDB, Redis, Cassandra, Neo4j, and related NoSQL stores.
- Bound concurrent calls, batch/page sizes, queues, pools, timeouts, and retries so bottlenecks do not simply shift from the event loop onto the database.
- Verify behavior using **StepVerifier**, integration tests, BlockHound (where compatible), thread dumps, tracing, and metrics.

## 1. The Event Loop Is a Resource That Must Stay Unblocked

In typical **Spring WebFlux on Reactor Netty** deployments, a small pool of **event-loop threads** handles network events across many connections. While a socket has no data ready, the thread switches to handle events for other connections instead of waiting synchronously.

~~~text
Unblocked:
  event loop A
    -> HTTP request R1
    -> start async DB read
    -> HTTP request R2
    -> network callback R3
    -> DB result R1 ready
    -> resume R1

Blocked:
  event loop A
    -> HTTP request R1
    -> synchronous DB read, wait 250 ms
       (cannot process other callbacks while waiting)
    -> R1 receives result
    -> only now handle R2, R3
~~~

Because event-loop threads are scarce, one slow callback impacts many connections. **Database wait time does not vanish when going async**: the difference is whether the calling thread is held hostage during that wait.

### 1.1. Why Looking Only at CPU Utilization Misleads

A process waiting on the network can show **idle CPU alongside very high p99 latency**. Blocked threads burn little CPU while waiting. Observe multiple signals together:

| Symptom | Possible Explanation |
| --- | --- |
| Netty event-loop lag rises | Blocking callback or overly long CPU work on the loop |
| Thread dump shows event loop inside synchronous driver | Synchronous storage call running on the wrong thread |
| Low total CPU, high response p99 | I/O waits, pool queueing, lock waits, or DB latency |
| `boundedElastic` queue grows | Blocking offloaded to workers exceeds capacity |
| Connection pool waits climb | Pool or DB cannot keep up |
| Database query p99 rises | Poor queries/indexes, hot partitions, or cluster load |

**Not every WebFlux deployment uses Netty.** On other servers, thread names, schedulers, and profiling tools differ, yet the rule against holding I/O-handling threads while waiting on storage still applies.

### 1.2. "Blocked Event Loop" Does Not Mean "Broken Database"

If a synchronous query takes 100 ms well within the database's SLA, it is still harmful if executed **directly on the event loop**. Conversely, a 10-second query on a reactive driver avoids tying up an event-loop thread waiting on sockets, yet users still wait 10 seconds and database resources stay busy. Address both **thread scheduling** and **query performance/load limits**.

## 2. Distinguishing Blocking, Asynchronous, and Reactive

| Term | What It Describes | What It Does **Not** Guarantee |
| --- | --- | --- |
| **Blocking I/O** | Calling thread waits for I/O or a resource | Necessarily wrong if isolated on an appropriate worker |
| **Non-blocking I/O** | Does not hold calling thread merely waiting on socket readiness, per implementation | Fast queries or zero-CPU callbacks |
| **Asynchronous** | Result returns later via callback/future/signal | Implementation avoids blocking workers |
| **Reactive** | Coordinates `Publisher`/`Subscriber`, operators, errors/completion, and demand | Every library called inside is non-blocking |
| **Backpressure** | Downstream throttles requested `onNext` counts | Database has not already sent requests or fetched pages |
| **Offloading** | Moving blocking tasks onto a separate pool | Turning it into non-blocking network I/O |
| **Parallel processing** | Multiple CPU tasks running simultaneously | Suitability for blocking I/O |

Example:

~~~java
// Synchronous: caller waits for result.
Course course = syncStore.findById(id);

// Asynchronous on API surface: inspect future implementation.
CompletableFuture<Course> future = asyncStore.findById(id);

// Reactive signal: check whether Publisher and callbacks block.
Mono<Course> publisher = reactiveStore.findById(id);
~~~

You cannot tell whether the second or third line performs non-blocking network I/O from **return types alone**. A **CompletableFuture** can complete from synchronous work on an executor. A **Mono** can hide JDBC or synchronous MongoDB calls inside.

### 2.1. Reactor `Mono`/`Flux` Does Not Own Every Internal API

- **`Mono<T>`** represents 0 or 1 item, then completion or error.
- **`Flux<T>`** represents multiple items via reactive signals.
- Operators **`map`, `flatMap`, `filter`, `doOnNext`, `onErrorResume`** can run any Java code, including blocking calls.
- **`subscribe`** works no magic: sources and callbacks execute on threads determined by sources, schedulers, and operators.
- **`request(n)`** caps signals per the Reactive Streams contract, yet clients/drivers may already have read batches or dispatched queries earlier.

## 3. Four Anti-Patterns to Catch Immediately

### 3.1. `Mono.just(syncCall())` Executes Synchronously Before `Mono` Exists

~~~java
// WRONG in a WebFlux service if called on the event loop.
Mono<Course> findCourse(String id) {
    return Mono.just(syncMongoStore.find(id));
}
~~~

Java must evaluate **syncMongoStore.find(id)** before invoking **Mono.just(...)**. The request blocks right inside **findCourse**, even with no subscriber yet.

**Temporary fix when forced to use a synchronous repository:**

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Course> findCourse(String id) {
    return Mono.fromCallable(() -> syncMongoStore.find(id))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

**Mono.fromCallable** runs the callable only at subscription; **subscribeOn** shifts the source onto **boundedElastic**. The database call still blocks **a worker thread**. If the method can return `null`, **Mono.fromCallable** completes empty per Reactor semantics; the adapter must distinguish business not-found from infrastructure errors.

### 3.2. `Mono.defer()` Defers Execution, Not Thread Switching

~~~java
// STILL RISKS BLOCKING at subscribe time:
Mono<Course> findCourse(String id) {
    return Mono.defer(() ->
        Mono.just(syncMongoStore.find(id)));
}
~~~

**defer** merely postpones source creation until subscription. If subscription occurs on the event loop and the lambda runs sync DB code, the event loop still stalls. Use a **native reactive driver**, or defer via `fromCallable` and offload to the right `Scheduler`.

### 3.3. `map`/`doOnNext` Can Block the Event Loop After Async DB Returns Data

~~~java
Mono<CourseView> view(String id) {
    return reactiveMongoStore.find(id)
        .map(course -> {
            // WRONG: sync Redis GET inside callback.
            String discount = syncRedis.get(
                "discount:" + course.id());
            return new CourseView(course, discount);
        });
}
~~~

A native reactive MongoDB `Publisher` does not make **syncRedis.get()** non-blocking. The callback may run on a thread that must stay responsive. Move **that specific blocking call** onto a dedicated worker:

~~~java
Mono<CourseView> view(String id) {
    return reactiveMongoStore.find(id)
        .flatMap(course ->
            Mono.fromCallable(() ->
                    syncRedis.get("discount:" + course.id()))
                .subscribeOn(Schedulers.boundedElastic())
                .map(discount -> new CourseView(course, discount))
        );
}
~~~

This remains a transitional workaround. When the Redis client offers **async/reactive GET**, prefer that API and compose it instead of holding worker threads for network waits. Beyond **map**, audit callbacks inside **filter, handle, flatMap mappers, doOnNext, doFinally, and onErrorResume**.

### 3.4. `block()`, `Future.get()`, and `join()` Are Synchronous Boundaries

~~~java
// WRONG in an event-loop callback.
Course course = reactiveMongoStore.find(id).block();

// WRONG if CompletableFuture is not finished.
Course course2 = asyncRepository.find(id).join();

// WRONG if on an event loop:
Course course3 = asyncRepository.find(id).get();
~~~

**block/get/join** force the caller to wait when results are not ready; an async driver cannot save a caller performing a synchronous wait. On some Reactor schedulers marked non-blocking, **block()** throws an exception, yet **JDBC, sync MongoDB, and custom blocking calls** are not always intercepted.

When a synchronous result is genuinely needed in a **CLI/migration tool** outside the event loop, `block` can serve as a clear boundary. Never bring this habit into WebFlux controllers/handlers.

## 4. `subscribeOn`, `publishOn`, and Offload Placement

Two easily confused operators:

- **`subscribeOn(scheduler)`:** governs how subscription/upstream source runs per Reactor semantics.
- **`publishOn(scheduler)`:** switches signal execution context for operators appearing after it.

~~~java
Mono<String> example() {
    return Mono.fromCallable(() -> syncStore.findTitle())
        .subscribeOn(Schedulers.boundedElastic())
        .map(String::trim)
        .publishOn(Schedulers.parallel())
        .map(String::toUpperCase);
}
~~~

Here **syncStore.findTitle()** and upstream processing are scheduled via `boundedElastic`; computations after `publishOn` can run on a `parallel` worker. Watch source/worker lifecycles and actual mappings; this does not claim the pipeline always sticks to one single thread.

### 4.1. `publishOn` After `Mono.just` Is Too Late

~~~java
// WRONG: syncStore.find already blocked before publishOn.
return Mono.just(syncStore.find(id))
    .publishOn(Schedulers.boundedElastic());
~~~

Fix by **deferring the synchronous call** and offloading at the source; putting `publishOn` at the end cannot erase waiting that already occurred.

### 4.2. Never Put Blocking I/O on `parallel()`

~~~java
// DO NOT: hold CPU workers waiting on the database.
return Mono.fromCallable(() -> syncStore.find(id))
    .subscribeOn(Schedulers.parallel());
~~~

**Schedulers.parallel()** targets short CPU-bound tasks, not broad blocking I/O pools. Holding these workers delays other CPU tasks. **boundedElastic** is generally suited to **isolate** blocking work, though still bounded by active threads and queues.

### 4.3. Do Not Add `publishOn` or `subscribeOn` at Every Step

A native reactive driver already manages async I/O and returns a `Publisher` without offloading. Adding a `Scheduler` to every operator adds context switching and obscures tracing. Switch schedulers only when isolation, CPU-bound work, or transaction execution contexts genuinely require it, and measure afterward.

### 4.4. Dedicated Workers Do Not Make Everything Safe

A `boundedElastic` pool can saturate if DB calls wait too long. Consider:

~~~text
HTTP concurrency   = 400 requests
Sync DB latency    = 250 ms
DB pool            = 40 connections
boundedElastic     = finite workers + finite pending queue
~~~

If every request needs a connection, concurrent calls exceed the pool and queue up. Offloading shields the event loop better than direct blocking, yet adds zero database throughput. Enforce **driver/DB timeouts, pool sizing, concurrency budgets, rate limiting**, and metrics.

## 5. Checklist to Spot Synchronous Storage Code

| Call Pattern | Can Block Caller? | Remediation |
| --- | --- | --- |
| **MongoCollection.find(...).first()** from sync package | Yes | Reactive MongoDB driver or `boundedElastic` |
| **MongoCursor.next()/hasNext()** synchronous | Yes, especially on `getMore` | Reactive cursor/`Publisher` or offload entire iteration |
| **RedisCommands.get(...)** synchronous Lettuce | Yes | Lettuce async/reactive API |
| **Jedis sync command** | Yes | Suitable async client or bounded isolation |
| **CqlSession.execute(...)** | Yes | `executeAsync(...)` and page management |
| **Neo4j sync Session.executeRead(...)** | Yes | Version-appropriate reactive/async driver API |
| **DynamoDbClient.getItem(...)** | Yes | `DynamoDbAsyncClient` or offload |
| **JDBC executeQuery(...)** | Yes | R2DBC if supported, or blocking pool |
| **Synchronous HTTP `RestTemplate`** | Yes | Non-blocking `WebClient`/async transport |
| **FileInputStream.read/Files.readAllBytes** | Can block | Async file API or isolation |
| **Thread.sleep** | Yes | `Mono.delay` when only a timer is needed |
| **Lock.await/synchronized contention** | Can hold thread | Resolve lock contention |
| **Heavy logging appenders/codecs** | Can hold thread | Limit payloads, async logging/CPU isolation |

**An "Async" name or `CompletableFuture` return type does not prove native non-blocking I/O.** If the implementation fulfills the future by running synchronous calls on an executor, it still blocks workers. Verify **driver implementation and transport**.

## 6. MongoDB: Synchronous Client vs Reactive Streams Client

MongoDB easily causes confusion because both APIs share a class named **MongoCollection**, yet their packages and execution semantics differ.

### 6.1. Synchronous Java Driver

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;

public final class BlockingCourseStore {
    private final MongoCollection<Document> courses;

    public BlockingCourseStore(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    public Document find(String tenantId, String courseId) {
        return courses.find(and(
            eq("tenantId", tenantId),
            eq("courseId", courseId)
        )).first();
    }
}
~~~

In the synchronous API, **first()** can block the thread waiting for MongoDB. **find(...)** may only build an iterable before I/O begins; **iterator(), hasNext(), next()**, and **getMore** are cursor-reading points that block. Never offload only iterable creation and iterate the cursor on the event loop.

### 6.2. Isolating a Synchronous Lookup

~~~java
import org.bson.Document;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class OffloadedCourseStore {
    private final BlockingCourseStore blocking;

    public OffloadedCourseStore(BlockingCourseStore blocking) {
        this.blocking = blocking;
    }

    public Mono<Document> find(
            String authorizedTenantId, String courseId) {
        return Mono.fromCallable(() ->
                blocking.find(authorizedTenantId, courseId))
            .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

**Benefit:** avoids holding the event loop while waiting on the database when invoked properly. **Limits:** a `boundedElastic` worker is still held; requests, connection pools, and deadlines remain finite. Never create a new scheduler or client per request. Authorization must verify the tenant before passing into the adapter; naming a parameter **authorizedTenantId** does not grant permission by itself.

### 6.3. Reactive Streams MongoDB Driver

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
            String authorizedTenantId, String courseId) {
        return Mono.from(courses.find(and(
            eq("tenantId", authorizedTenantId),
            eq("courseId", courseId)
        )).first());
    }

    public Flux<Document> publishedPage(
            String authorizedTenantId, int limit) {
        if (limit < 1 || limit > 100) {
            return Flux.error(
                new IllegalArgumentException("limit 1..100"));
        }
        return Flux.from(courses.find(and(
            eq("tenantId", authorizedTenantId),
            eq("status", "PUBLISHED")
        )).limit(limit).batchSize(50));
    }
}
~~~

**com.mongodb.reactivestreams.client.MongoCollection** returns a `Publisher` from the Reactive Streams driver. Do not wrap a synchronous `MongoCursor` in `Flux`. You still need **indexes, sorting, proper projections/limits, tenant authorization, monitoring, and cleanup/cancellation**. An unindexed query scanning many documents remains slow on the server.

### 6.4. Avoid `Flux.fromIterable` with Synchronous Mongo Cursors

~~~java
// WRONG if iterable is a synchronous find iterable:
var iterable = synchronousCollection.find(filter);
Flux<Document> flux = Flux.fromIterable(iterable);
~~~

**Flux.fromIterable** invokes `iterator.hasNext`/`next` on the subscribing thread; fetching subsequent batches blocks. When forced to use the synchronous driver, **offload the entire cursor loop**, not just construction.

Example bounded small page:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import java.util.ArrayList;
import java.util.List;
import static com.mongodb.client.model.Filters.eq;

public Mono<List<Document>> readBoundedPage(
        MongoCollection<Document> collection,
        String authorizedTenantId) {
    return Mono.fromCallable(() -> {
        List<Document> result = new ArrayList<>(50);
        try (MongoCursor<Document> cursor = collection
                .find(eq("tenantId", authorizedTenantId))
                .limit(50)
                .batchSize(25)
                .iterator()) {
            while (cursor.hasNext()) {
                result.add(cursor.next());
            }
        }
        return result;
    }).subscribeOn(Schedulers.boundedElastic());
}
~~~

This is an **adapter method fragment**, intentionally capping at 50 documents and closing the cursor via `try-with-resources`. Never replace this by loading all records into a `List`. Canceling the `Mono` does not guarantee immediate interruption/abortion of a synchronous query; combine driver socket/request timeouts with cleanup integration tests.

## 7. Redis: Pick Lettuce Async/Reactive Commands

Lettuce exposes synchronous, asynchronous, and reactive interfaces per version. Choosing the right interface determines how Java waits on Redis.

### 7.1. Synchronous Lettuce `GET`

~~~java
import io.lettuce.core.api.StatefulRedisConnection;

String readSync(
        StatefulRedisConnection<String, String> connection,
        String key) {
    return connection.sync().get(key);
}
~~~

Never call this inside **map/doOnNext** of a reactive MongoDB pipeline running on an event loop. If an older SDK must stay temporarily, isolate the callable properly onto `boundedElastic` and bound concurrency.

### 7.2. Asynchronous Lettuce and Reactor

~~~java
import io.lettuce.core.api.async.RedisAsyncCommands;
import reactor.core.publisher.Mono;

public final class AsyncRedisCache {
    private final RedisAsyncCommands<String, String> commands;

    public AsyncRedisCache(
            RedisAsyncCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String key) {
        return Mono.defer(() ->
            Mono.fromCompletionStage(commands.get(key)));
    }
}
~~~

**commands.get** returns a `RedisFuture` with `CompletionStage` semantics; **Mono.defer** defers dispatching the command until subscription. Never replace it with **commands.get(key).get()** on the event loop. Asynchronous I/O comes from Lettuce's transport/implementation, not the `Mono` type.

### 7.3. Reactive Lettuce Commands

~~~java
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;

public final class ReactiveRedisCache {
    private final RedisReactiveCommands<String, String> commands;

    public ReactiveRedisCache(
            RedisReactiveCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String key) {
        return commands.get(key);
    }
}
~~~

Never create a `RedisClient`, connect, authenticate, and close **on every `GET` request** just to return `Mono`. Manage clients/connections per application lifecycle; configure TLS, Redis command timeouts, health checks, and error classification.

### 7.4. Cache Miss Differs from Cache Outage

A `GET` returning no key is a valid cache miss, whereas timeout/credential/connection errors are infrastructure failures:

~~~java
// DANGEROUS: every Redis error is masked as a cache miss.
return cache.get(key)
    .onErrorResume(error -> Mono.empty())
    .switchIfEmpty(mongoStore.find(tenantId, id));
~~~

During a Redis outage, thousands of requests falling back to MongoDB can cause a **cache stampede**. Classify errors, emit metrics, bound fallback concurrency, apply circuit breakers/rate limiters, and ensure the Mongo fallback also uses a reactive driver or proper isolation.

## 8. Cassandra: `executeAsync` Does Not Automatically Stream All Rows

DataStax Java Driver 4.x provides synchronous **CqlSession.execute** and **executeAsync**, which returns a `CompletionStage` for one asynchronous page of results.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> firstPage(
        CqlSession session, String authorizedTenantId) {
    SimpleStatement statement = SimpleStatement.builder(
            "SELECT course_id, title FROM courses_by_tenant " +
            "WHERE tenant_id = ?")
        .addPositionalValue(authorizedTenantId)
        .setPageSize(100)
        .build();

    return Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(statement)));
}
~~~

This is a **method fragment**, not a standalone Java file. **CqlSession** should be managed per application lifecycle. Queries must rely on partition/clustering keys and required consistency; **executeAsync** does not make keyless queries, casual `ALLOW FILTERING`, or hot partitions fast.

### 8.1. `CompletionStage` Does Not Automatically Emit All Rows with Backpressure

**AsyncResultSet.currentPage()** exposes rows currently loaded. **hasMorePages()** tells if more pages exist; **fetchNextPage()** fetches the next page asynchronously. To emit a `Flux` across multiple pages, the application must design:

- When to prefetch the next page and how many pages can be in flight.
- Limits on pages/bytes buffered in memory.
- How to handle downstream demand smaller than page size.
- Cancellation and cleanup when clients disconnect.
- Safe continuation/paging state scoped by tenant/query/limit.
- Mid-stream errors after partial data has been returned.

**Flux.fromIterable(asyncResultSet.currentPage())** emits only the current page's rows; it does not fetch remaining pages. Conversely, calling **fetchNextPage().toCompletableFuture().join()** in a mapper blocks the thread. When coordinating multiple pages with Reactor, avoid promising network reads stop strictly after `request(n)` rows; the driver fetches in pages/batches.

### 8.2. Completion Callbacks Must Also Avoid Blocking

Future completion callbacks may run on internal driver threads. Writing **thenApply(row -> syncHttpClient.get(...))** can stall a sensitive driver thread. Use a native async HTTP client or move synchronous work onto a bounded executor, measuring callback duration and pool usage.

## 9. Neo4j, DynamoDB, and Search Engines: Avoid One Blind Rule

### 9.1. Synchronous Neo4j Driver

~~~java
// Illustrative synchronous Neo4j Java Driver fragment.
try (var session = driver.session()) {
    String title = session.executeRead(tx ->
        tx.run(
            "MATCH (c:Course {tenantId:$tenant, courseId:$id}) " +
            "RETURN c.title AS title",
            org.neo4j.driver.Values.parameters(
                "tenant", tenantId, "id", courseId))
        .single().get("title").asString());
    // Use title at the application layer.
}
~~~

**executeRead** in the synchronous API can hold the thread while waiting for Neo4j; wrapping this fragment in **Mono.just(...)** still blocks. The Neo4j Java Driver supports reactive/async APIs depending on major version; check exact **ReactiveSession/RxSession**, transaction methods, record mapping, and session close/cancel against your actual dependency rather than guessing packages or signatures from the product name.

A reactive API does not make deep graph traversals cheap. Parameterize Cypher queries, cap depth/fan-out, enforce tenant/relationship permissions, and add timeouts and transaction error handling.

### 9.2. DynamoDB Asynchronous Java SDK

~~~java
import reactor.core.publisher.Mono;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public Mono<GetItemResponse> getItem(
        DynamoDbAsyncClient client, GetItemRequest request) {
    return Mono.defer(() ->
        Mono.fromFuture(client.getItem(request)));
}
~~~

**DynamoDbAsyncClient** provides a `CompletableFuture` API over configured async HTTP transport, differing in I/O implementation from **Mono.fromCallable(() -> syncDynamoClient.getItem(...))**. Both remain subject to DynamoDB capacity limits, hot keys, throttling, retries, consistency, and paging. **GetItem** reads only by full key; async does not replace access-path design.

### 9.3. Elasticsearch/OpenSearch Async Clients

Async search transports avoid holding threads waiting on HTTP, yet **never make large wildcard queries or complex aggregations cheaper**. If the client loads 50,000 hits into a `List` and wraps it in **Flux.fromIterable(list)**, memory already holds every result before `Flux` emits an item. Large APIs need **query/page limits, `search_after`/PIT where supported by version, bounded response sizes, and proper streaming/paging adapters**.

Check client/server compatibility, authentication, and cancellation semantics separately for Elasticsearch and OpenSearch; do not assume the two SDKs are interchangeable.

## 10. A Synchronous Wrapper Is a Transitional Workaround with Tradeoffs

When a storage library cannot yet be replaced, a synchronous SDK + `boundedElastic` adapter keeps WebFlux from blocking the event loop, yet does not change the I/O nature.

| Criterion | Native Async/Reactive Driver | Blocking SDK + `boundedElastic` |
| --- | --- | --- |
| Thread waiting on network | Does not hold caller thread just for I/O readiness, per implementation | Worker thread stays held while waiting |
| Signal management | `Publisher`/future provided by driver | `Callable` runs on scheduler |
| DB/connection pool limits | Still apply | Still apply |
| Backpressure | Depends on driver and batching | Sync ops normally cannot pause per demand |
| Cancellation | Depends on driver and operation | May fail to abort blocking work promptly |
| Retry/idempotency | Must be designed | Must be designed |
| Migration effort | May touch repositories, mapping, transactions, tests | Faster to start, adds queue/worker budget |
| I/O-bound scaling | Strong if implemented across the full chain | Further capped by worker count |

**Not every application needs to switch to reactive.** With modest workloads or mostly synchronous dependencies, Spring MVC or Java virtual threads (where suitable) can stay simpler and meet SLAs. Virtual threads can lower blocking-thread overhead under right runtime conditions, yet never convert synchronous protocols into native non-blocking I/O or raise DB throughput indefinitely.

## 11. Concurrency Limits: Offloading Only Moves the Bottleneck

Suppose:

~~~text
HTTP arrivals         400 requests/second
Mongo query latency   250 milliseconds
Expected in-flight    roughly 100 operations in steady state
Mongo connection pool 40 connections
boundedElastic        finite workers and finite pending queue
~~~

**100** is a Little's Law estimate assuming relatively steady arrival rate and service time, not a strict concurrency guarantee. If the Mongo pool holds only 40 connections, excess operations wait or time out. Increasing `boundedElastic` threads can **worsen contention** rather than boost throughput.

### 11.1. `flatMap` Has a Per-Subscription Concurrency Limit

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Course> loadCourses(
        Flux<String> courseIds,
        String authorizedTenantId,
        ReactiveCourseStore store) {
    return courseIds.flatMap(
        id -> store.find(authorizedTenantId, id),
        8
    ).map(doc -> new Course(
        doc.getString("tenantId"),
        doc.getString("courseId"),
        doc.getString("title")));
}
~~~

This is an **illustrative fragment**; **Course.fromDocument** and `Document`-to-domain mapping are project-defined. **flatMap(..., 8)** bounds inner publishers coordinated **at this subscription/operator**. With 100 concurrent HTTP requests, the service can still issue hundreds of DB operations depending on conditions. Global/tenant rate limiters, driver pool bounds, and backpressure are still needed.

### 11.2. `flatMap` Can Reorder Results

With inputs A, B, C, DB lookups can return in C, A, B order:

~~~java
Flux<Document> unordered =
    ids.flatMap(id -> store.find(tenantId, id), 8);

Flux<Document> ordered =
    ids.concatMap(id -> store.find(tenantId, id));
~~~

**concatMap** preserves order yet typically cuts concurrent inner execution. When both concurrency and ordered output are needed, consider **flatMapSequential** with explicit limits, measuring buffers/memory and latency.

### 11.3. `limitRate` Is Not Server-Side `LIMIT`

~~~java
Flux<Document> documents =
    store.readAllReactive(tenantId).limitRate(32);
~~~

**limitRate(32)** regulates upstream demand per Reactor semantics; it does not ensure the database reads only 32 documents total nor prevent the driver from fetching batches >32 by design. To fetch a 32-item page from the database, **set limit/page size in the query** and manage continuation.

### 11.4. `collectList` Can Defeat Streaming

~~~java
// OOM risk if source returns huge document counts.
Mono<java.util.List<Document>> all =
    store.readAllReactive(tenantId).collectList();
~~~

**collectList** retains every item received until completion. If a stream is unbounded or never completes, memory grows indefinitely. **A `Flux` emitted from an eagerly loaded `List` is also not memory-efficient streaming.** Use server-side limited queries for UI pagination, and bounded pages/checkpoints with retry/partial-failure semantics for batch jobs.

### 11.5. `onBackpressureBuffer` Does Not Solve Overload by Itself

~~~java
Flux<CourseEvent> buffered = eventSource
    .onBackpressureBuffer(100);
~~~

This bounds the buffer at one operator, not guaranteeing the whole pipeline holds only 100 items. If the source keeps pushing too fast, the buffer can overflow per overload/version behavior. **Never drop transactions or permission-change events** to relieve overload; use durable brokers, replay, dedup, bounded consumers, and upstream backpressure or admission control.

## 12. Timeouts and Cancellation: Two Points Commonly Overestimated

When an HTTP client disconnects, WebFlux can **cancel** the subscription. Reactor propagates the cancel signal to the driver `Publisher` or future adapter. However:

~~~mermaid
flowchart TD
    A["HTTP client disconnect"] --> B["WebFlux cancels subscription"]
    B --> C["Reactor upstream cancel"]
    C --> D{"Does driver support cancel?"}
    D -- "Yes" --> E["Abort/request stop where possible"]
    D -- "No or too late" --> F["Operation may keep running or committed"]
    E --> G["Clean up cursors, sessions, resources"]
    F --> G
~~~

**Cancel does not mean transaction rollback.** If the database received and committed the write before cancellation arrived, the client may still see an HTTP timeout/disconnect. For non-idempotent writes, reconcile via `operationId`/business keys.

### 12.1. Signal Timeouts Do Not Guarantee Halting Server Queries

~~~java
Mono<Document> timed = store.find(tenantId, courseId)
    .timeout(java.time.Duration.ofSeconds(2));
~~~

Reactor **timeout** bounds waiting for a signal per operator semantics and can cancel upstream on expiry. Yet MongoDB/Redis/Cassandra may still process the sent command. Combine:

- End-to-end **HTTP request deadlines**.
- Appropriate **driver command/socket/request timeouts**.
- **Server query execution limits** where engines/APIs support them.
- **Connection pool acquisition timeouts** under pool contention.
- Proper **cancellation/cleanup** per driver/session lifecycles.
- Clear **error mapping** separating timeout, not-found, business conflict, and access denied.

### 12.2. Blocking Workers Can Stay Stuck After Reactor Timeout

~~~java
Mono<Document> isolated =
    Mono.fromCallable(() -> synchronousStore.find(tenantId, id))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(java.time.Duration.ofSeconds(2));
~~~

Downstream receives `TimeoutException`, yet synchronous I/O running on the worker **may ignore interruption/cancellation**. The worker stays blocked until the driver times out or finishes. Under load, workers "already timed out at the client" lingering busy cause severe saturation. Enforce deadlines **inside the driver and database**, not solely in Reactor.

### 12.3. Read vs Write Differences Under Cancellation

| Operation | If Client Cancels Mid-Flight | What to Do |
| --- | --- | --- |
| **Read by key** | May discard response while query finishes briefly | Timeouts, close cursors/sessions, resource metrics |
| **Scan/large query** | Can keep holding cursors/connections longer | Server limits, bounded pages, cancellation tests |
| **Idempotent upsert by key/version** | May have succeeded despite lost response | Reconcile revision/`operationId` |
| **Increment counter / debit** | Blind retries can duplicate | Conditional writes / idempotency ledger |
| **Cross-store workflow** | One store may commit before another fails | Outbox/saga/reconciliation |

Never turn timeout errors into **Mono.empty()** because an empty page differs completely from an incomplete query. For a partially sent HTTP streaming response, you cannot "rewrite" status 200 into a standard JSON error at the end; use streaming protocols with explicit error frames or paginated endpoints returning complete responses.

## 13. Resource Cleanup: Avoiding Cursor and Transaction Leaks

Reactive code can look tidy without **try-with-resources**, yet driver connections, cursors, and transaction scopes still need management.

### 13.1. Close Synchronous Cursors Inside the Worker

Section 6 used **try (MongoCursor<...>)** to guarantee closing on completion or error. Never open a synchronous cursor on the event loop, offload once, and then run **next()** calls back on an unsuitable thread.

### 13.2. Use `usingWhen` for Asynchronous Resources

Reactor provides **usingWhen** to coordinate resource acquisition, usage, and async cleanup on completion, error, or cancel:

~~~java
// Pseudocode: sessionApi methods all return truly non-blocking Publishers
// matching the engine's lifecycle.
Flux<Course> results = Flux.usingWhen(
    sessionApi.openAsync(),
    session -> sessionApi.queryPublished(session, tenantId),
    session -> sessionApi.closeAsync(session),
    (session, error) -> sessionApi.rollbackAndCloseAsync(session),
    session -> sessionApi.closeAsync(session)
);
~~~

This is **pseudocode**, not a universal API across MongoDB, Cassandra, and Neo4j. Cleanup actions must match semantics: read-only sessions need no rollback, whereas write transactions treat commit and rollback differently. If **closeAsync** actually calls a synchronous close before creating a `Mono`, the event loop can still block.

### 13.3. `doFinally` Is for Metrics, Not Arbitrary Blocking

~~~java
Flux<Document> observed = Flux.from(reactiveCollection.find(
        Filters.eq("tenantId", tenantId)))
    .doFinally(signal -> {
        metrics.recordTermination(signal.name());
    });
~~~

This is a fragment; **reactiveCollection, Filters, and metrics** are adapter objects/imports. **doFinally** records complete, error, and cancel per Reactor `SignalType`, yet callbacks may run on sensitive threads. Keep logic lightweight; never send synchronous HTTP audits or wait on DB connections inside `doFinally`.

### 13.4. Client Lifecycle Differs from Request Lifecycle

Never instantiate a new `MongoClient`, `RedisClient`, `CqlSession`, or Neo4j `Driver` per `getById` call. Clients/session factories manage pools, sockets, and metadata. Use application-scoped clients closed at shutdown per framework lifecycle. Short-lived transactions/sessions must close within request/operation scope; never hold one shared session indefinitely if driver contracts forbid it.

## 14. Retry: One Short Operator Can Multiply Writes

Example:

~~~java
Mono<Course> result = reactiveStore.find(tenantId, id)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            2, java.time.Duration.ofMillis(100)));
~~~

**Retry** typically re-subscribes to the source on errors, issuing new I/O. Not every exception is transient. `ValidationError`, authorization failures, bad query syntax, condition failures, and business conflicts normally **must not retry** the same request.

A classified read version:

~~~java
Mono<Course> result = reactiveStore.find(tenantId, id)
    .retryWhen(
        reactor.util.retry.Retry
            .backoff(2, java.time.Duration.ofMillis(100))
            .jitter(0.5)
            .filter(this::isTransientReadError));
~~~

**isTransientReadError** is an adapter method classifying actual driver exception codes; this is a method fragment. Coordinate with SDK, gateway, and load-balancer retries to maintain a **total retry budget**. If each layer retries 3 times, attempts multiply.

### 14.1. Non-Idempotent Writes Must Never Retry Unconditionally

~~~java
// DANGEROUS if increment lacks dedup/versioning:
return store.incrementAvailableSeats(courseId)
    .retry(3);
~~~

If the first increment committed while the response was lost, retrying increments multiple times. Protections depend on the engine:

- MongoDB: conditional updates/transactions + `operationId` where applicable.
- Redis: idempotent Lua/scripts/operation ledgers where needed; never assume `INCR` is retry-safe.
- Cassandra: idempotent writes or conditional LWTs per requirements; watch counter operations.
- Neo4j: uniqueness/transactions + `operationId` for side effects.
- DynamoDB: condition expressions, transactions/client request tokens within API limits, durable business idempotency.

**Reactive composition provides no distributed transaction** across writes from MongoDB to Redis or Neo4j. Use outbox, saga, or reconciliation per business semantics.

### 14.2. Never Call `subscribe()` Manually to "Kick Off Early"

~~~java
// DANGEROUS: task escapes the HTTP request lifecycle.
public Mono<Course> get(String id) {
    auditReactive.writeAsync(id).subscribe();
    return courseReactive.find(id);
}
~~~

A detached subscription may not cancel when the request cancels, escapes error propagation, misses transaction/context propagation, and bypasses request retry/monitoring contracts. If auditing is a mandatory side effect, compose it inside the `Publisher`; if durable background work is needed outside HTTP, use an outbox/broker/worker with explicit lifecycle.

## 15. Security Context and Transaction Scope Across Thread Hops

In imperative frameworks, many libraries store state in **ThreadLocal**. In reactive pipelines, operations hop threads via driver callbacks, **publishOn**, **subscribeOn**, or async adapters. Never assume transaction/security/audit metadata in `ThreadLocal` follows across every `Scheduler`.

### 15.1. Reactor `Context`

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> trace = Mono.deferContextual(ctx ->
    Mono.just(ctx.getOrDefault("traceId", "missing"))
);

Mono<String> requestFlow =
    trace.contextWrite(Context.of("traceId", "trace-123"));
~~~

Reactor `Context` follows **subscription semantics**, helpful for tracing metadata. Yet putting **`tenantId`** in `Context` does not prove permission. Tenants must originate from authentication/authorization infrastructure; across `CompletionStage` or custom executors, context propagation may require tested bridges.

### 15.2. `TransactionalOperator` Does Not Fix Blocking Calls

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

Mono<OrderResult> update(
        ReactiveOrderStore store,
        TransactionalOperator tx,
        String tenantId, String orderId) {
    return tx.transactional(
        store.markProcessed(tenantId, orderId)
            .thenReturn(new OrderResult(orderId, "PROCESSED"))
    );
}
~~~

This is an **application fragment** with hypothetical **ReactiveOrderStore/OrderResult**, valid only when the store/driver supports reactive transactions. **TransactionalOperator** does not turn a synchronous SDK inside a mapper into non-blocking I/O, nor span transactions across MongoDB, Redis, Cassandra, and Neo4j.

When a transaction retries or cancels, writes may already have committed depending on timing. Check transaction/session APIs, retry semantics, and per-database idempotency. Never repeat external cache updates or emails inside retryable callbacks without deduplication.

## 16. End-to-End Scenario: WebFlux, Redis Cache, and MongoDB

Consider an API:

~~~text
GET /tenants/{tenant}/courses/{courseId}

Tasks:
  1. Authenticate and verify read access for tenant.
  2. Try Redis cache by tenant+courseId.
  3. Cache miss -> read MongoDB using reactive driver.
  4. Build public DTO.
  5. Async cache put with TTL.
  6. Return HTTP response or proper error.
~~~

Diagram:

~~~mermaid
flowchart TD
    A["WebFlux HTTP handler"] --> B["Authorize user and tenant"]
    B --> C["Validate input, limits, deadline"]
    C --> D["Lettuce reactive Redis GET"]
    D --> E{"Cache hit?"}
    E -- "Yes" --> F["Map DTO per contract"]
    E -- "No" --> G["Reactive MongoDB find by tenant+id"]
    G --> H["Async Redis PUT with TTL"]
    H --> F
    F --> I["Mono<CourseView> -> HTTP serialization"]
    D -- "Cache error" --> J["Classify error, metrics, bounded fallback"]
    J --> G
~~~

**Every arrow is a review point.** If the authorizer makes a synchronous HTTP call, the serializer performs disk I/O, cache fallback hits synchronous MongoDB, or logging pushes to a remote server via blocking APIs, the event loop can still block even when both main drivers are reactive.

### 16.1. Application-Layer Interfaces

~~~java
import reactor.core.publisher.Mono;

public record Course(
    String tenantId, String courseId, String title) {}

public record CourseView(
    String courseId, String title) {
    public static CourseView from(Course course) {
        return new CourseView(
            course.courseId(), course.title());
    }
}

public interface ReactiveCourseRepository {
    Mono<Course> find(
        String authorizedTenantId, String courseId);
}

public interface ReactiveCourseCache {
    Mono<CourseView> get(String key);
    Mono<Void> put(String key, CourseView value);
}

public interface CourseAuthorizer {
    Mono<Void> requireReadAccess(String tenantId);
}
~~~

These interfaces define only the **reactive contract**; implementations must genuinely use non-blocking drivers or isolate blocking. Renaming an implementation `ReactiveCourseRepository` creates no execution guarantee.

In a Java project, **each public record/interface above should live in its own identically named source file**; they are grouped here for readability across layers.

### 16.2. Non-Blocking Service Composition with Classified Fallbacks

~~~java
import reactor.core.publisher.Mono;

public final class CourseReadService {
    private final ReactiveCourseCache cache;
    private final ReactiveCourseRepository mongo;

    public CourseReadService(
            ReactiveCourseCache cache,
            ReactiveCourseRepository mongo) {
        this.cache = cache;
        this.mongo = mongo;
    }

    public Mono<CourseView> find(
            String authorizedTenantId, String courseId) {
        String key = "course:" +
            authorizedTenantId + ":" + courseId;

        Mono<CourseView> source = Mono.defer(() ->
            mongo.find(authorizedTenantId, courseId)
                .map(CourseView::from)
                .flatMap(view ->
                    cache.put(key, view)
                        .onErrorResume(
                            CacheWriteFailure.class,
                            error -> Mono.empty())
                        .thenReturn(view)
                )
        );

        return cache.get(key)
            .onErrorResume(
                CacheReadFailure.class,
                error -> Mono.empty())
            .switchIfEmpty(source);
    }
}
~~~

**CacheReadFailure** and **CacheWriteFailure** are application custom exception classes not shown here. Code intentionally falls back only on classified cache errors; never mask database, permission, or schema errors as cache misses. On cache write failures, emit adapter metrics/alerts; returning source data may satisfy SLA without pretending the failure vanished.

**Key construction:** the example key uses delimiters for readability. Production needs **unambiguous ID encoding/normalization**, no PII/raw secrets in keys, tenant isolation, TTLs, and versioning/invalidation policies. Cached values can go stale when content status or permissions change; sensitive endpoints must verify the source of truth.

**Cache stampede:** hundreds of concurrent misses on one key can fire hundreds of Mongo queries. Local memoization, per-key single-flight, bounded fallback concurrency, or request coalescing can help, provided memory/cardinality are watched and permissions/stale content are not retained indefinitely.

### 16.3. WebFlux Controller Authorizing Before Querying

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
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

    @GetMapping("/tenants/{tenant}/courses/{courseId}")
    public Mono<CourseView> get(
            @PathVariable String tenant,
            @PathVariable String courseId) {
        return authorizer.requireReadAccess(tenant)
            .then(Mono.defer(
                () -> service.find(tenant, courseId)))
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND)));
    }
}
~~~

**CourseAuthorizer.requireReadAccess** must be implemented using security infrastructure checking the authenticated principal/tenant membership and returning an error when denied. **Mono.defer** ensures the service is invoked after authorization completes, rather than built beforehand. Production endpoints also need ID validation, rate limits, deadlines, and HTTP exception mapping.

**Never run synchronous authorization lookups on the event loop.** If the authorization provider is a synchronous API, switch to a native async API or offload properly; security frameworks do not make custom application hooks non-blocking automatically.

### 16.4. What If the Repository Still Only Has Synchronous MongoDB?

Swap the `ReactiveCourseRepository` implementation with a temporary adapter:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class LegacyMongoCourseAdapter
        implements ReactiveCourseRepository {
    private final LegacySyncMongoClient legacy;

    public LegacyMongoCourseAdapter(
            LegacySyncMongoClient legacy) {
        this.legacy = legacy;
    }

    @Override
    public Mono<Course> find(
            String authorizedTenantId, String courseId) {
        return Mono.fromCallable(() ->
                legacy.findCourse(
                    authorizedTenantId, courseId))
            .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

**LegacySyncMongoClient** is an illustrative synchronous client abstraction, not a MongoDB driver class. This adapter keeps blocking off the event loop; cap requests, thread queues, connection pools, and timeouts. Never consider migration to a reactive driver complete with this in place.

### 16.5. What If Redis Cache Is Synchronous?

All synchronous Redis GET/PUT branches must be offloaded or replaced with the Lettuce reactive API. A reactive Mongo API paired with synchronous Redis inside **map** will still stall. **Audit every dependency of the service**, not just the "primary database."

## 17. Observing Event-Loop Blocking in Real Environments

### 17.1. Do Not Measure Response Time Alone

High request latency can stem from:

1. Event loop blocked by synchronous DB/HTTP/file/locks.
2. Slow DB queries from missing indexes or hot partitions.
3. Exhausted driver connection pools.
4. Growing `boundedElastic` queues from excessive blocking work.
5. Slow downstream consumers, heavy serialization, or slow clients.
6. Retry storms/throttling stretching attempts.
7. CPU-heavy mappers running on the event loop even without blocking I/O.

Differentiate via metrics:

| Metric / Observation | What It Reveals |
| --- | --- |
| Event-loop task delay / pending tasks | Callbacks not yielding control promptly |
| Thread dump stacks on `reactor-http-nio` | Sync driver, sleep, lock, or heavy CPU on event loop |
| `boundedElastic` active/queued/rejected | Blocking isolation pool overloaded |
| Driver pool acquired/pending connections | Waiting to borrow connections |
| DB query latency, scanned/returned ratio | Poor query plans/indexes |
| Response p50/p95/p99 | User impact as load scales |
| CPU/heap/GC | CPU saturation, buffering, `collectList` |
| Retry attempts/timeouts/cancellations | Unstable dependencies and unknown outcomes |
| Cursor/session counts | Resource leaks on error/cancel |
| Fallback requests/second | Cache outages and stampedes |

**Never conclude from low thread count or low CPU alone.** Native reactive uses threads efficiently across concurrent I/O, yet real throughput/latency still depends on DB, pools, heap, contention, and application logic.

### 17.2. Java Flight Recorder, Thread Dumps, and Distributed Tracing

If event-loop lag climbs, capture thread dumps/JFR/traces safely. Look for stacks showing:

~~~text
reactor-http-nio-...
  -> CourseController.get
  -> CourseReadService.find
  -> LegacyMongoRepository.findById
  -> MongoDB synchronous driver first/next
  -> waiting for socket response
~~~

This is an **illustrative stack**; exact frames depend on JVM/driver. Seeing an event-loop thread inside a synchronous SDK is a strong signal, though confirm via profiling/tracing that it actually waits long rather than relying on one snapshot.

Attach **traceId/queryShape**, per-stage durations, driver pool waits, and DB command timing. Never log raw access tokens, passwords, emails, cache values, or Mongo queries carrying PII. When `ThreadLocal` MDC drops across `Scheduler` shifts, use a context-propagation bridge matching your Reactor/observability stack.

### 17.3. BlockHound: Useful Detection with Limits

**BlockHound** instruments select blocking APIs on threads marked non-blocking. It helps in test/dev when compatible with your JDK, Reactor, and libraries:

- Detects `Thread.sleep` and several improper blocking calls on Reactor schedulers.
- Does not guarantee catching every synchronous storage driver or custom blocking call.
- Blocking on `boundedElastic` is intentional by design and normally not flagged.
- Requires checking version compatibility, instrumentation flags, and false positives.

**Never rely on zero BlockHound warnings to claim the whole system is non-blocking.** Combine code reviews, load tests, thread dumps, and integration tests.

### 17.4. A Realistic Comparison Experiment

~~~text
A. WebFlux -> Mono.just(syncMongo.find(...))
B. WebFlux -> Mono.fromCallable(syncMongo.find(...))
              .subscribeOn(boundedElastic)
C. WebFlux -> reactiveMongoDriver.find(...)
~~~

Using identical data/indexes, ramp concurrency cleanly with proper warm-up and no cache bias. Compare:

- HTTP p50/p95/p99 latency and achieved throughput.
- Event-loop delay, worker active/queued counts.
- Mongo pool wait and server query latency.
- Memory/GC, cancellations, and error rates.

**A** risks stalling the event loop when calls execute there. **B** isolates blocking threads yet remains bounded by worker pools/queues. **C** uses native reactive I/O, though queries still depend on the database. Never claim C beats A/B on every latency metric without benchmarking.

## 18. Testing Reactor: Do Not Test Only Final Values

A service may return the right course in a single-threaded test yet freeze the event loop under load or leak cursors on cancel. Test **onNext/onError/onComplete/cancel, scheduler isolation, driver pagination, timeouts, and connection lifecycles**.

### 18.1. `StepVerifier` Checking Valid Signals

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class SignalsTest {
    @Test
    void completedLookup() {
        Mono<String> found = Mono.just("course-100");
        StepVerifier.create(found)
            .expectNext("course-100")
            .verifyComplete();
    }

    @Test
    void failedLookup() {
        Mono<String> error = Mono.error(
            new IllegalStateException("Mongo unavailable"));
        StepVerifier.create(error)
            .expectErrorMatches(e ->
                e instanceof IllegalStateException &&
                e.getMessage().contains("unavailable"))
            .verify();
    }
}
~~~

**reactor-test** is a test dependency. This test validates signals of a fake source, **not proving non-blocking network I/O**, since `Mono.just` touches no database.

### 18.2. Testing Reactive Streams Demand

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemandTest {
    @Test
    void subscriberControlsDemand() {
        StepVerifier.create(Flux.range(1, 5), 0)
            .thenRequest(2)
            .expectNext(1, 2)
            .thenRequest(3)
            .expectNext(3, 4, 5)
            .verifyComplete();
    }
}
~~~

This is **in-memory `Flux.range`**, not a database source. With the MongoDB Reactive Streams Driver, use instrumentation/network metrics to observe how many documents/batches the driver actually fetches when `request(n)` is smaller than batch size.

### 18.3. Virtual Time for Timeouts and Delays

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class VirtualTimeTest {
    @Test
    void delayCanBeTestedWithoutRealWait() {
        StepVerifier.withVirtualTime(
                () -> Mono.delay(Duration.ofSeconds(10)))
            .thenAwait(Duration.ofSeconds(10))
            .expectNext(0L)
            .verifyComplete();
    }
}
~~~

Virtual time tests timer operators without real-time waits when schedulers are substituted properly. It **does not speed up MongoDB queries** or accurately simulate socket/driver timeouts. Create the publisher inside the supplier after virtual time is installed per `StepVerifier`'s contract.

### 18.4. Testing Offloading to `boundedElastic`

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.*;

class IsolationTest {
    @Test
    void callableRunsOnConfiguredWorker() {
        AtomicReference<Thread> observed =
            new AtomicReference<>();
        Thread testThread = Thread.currentThread();

        Mono<String> call = Mono.fromCallable(() -> {
                observed.set(Thread.currentThread());
                return "ok";
            })
            .subscribeOn(Schedulers.boundedElastic());

        StepVerifier.create(call)
            .expectNext("ok")
            .verifyComplete();

        assertNotNull(observed.get());
        assertNotSame(testThread, observed.get());
    }
}
~~~

This verifies the callable did not run on the test thread in this configuration; avoid asserting only that thread names contain **boundedElastic**, as schedulers may be customized or backed by virtual threads. It also **does not prove** the database call itself is non-blocking—only that execution was offloaded.

### 18.5. Testing Subscription Cancellation

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.*;

class CancellationTest {
    @Test
    void observesCancellationSignal() {
        AtomicBoolean cancelled = new AtomicBoolean();
        Flux<Integer> source = Flux.range(1, 100)
            .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(source, 0)
            .thenRequest(2)
            .expectNext(1, 2)
            .thenCancel()
            .verify();

        assertTrue(cancelled.get());
    }
}
~~~

**This test only verifies Reactor sent cancel**, not that `MongoCursor` closed or the database server aborted the query. With live drivers, measure actual cursor/session closing, pool usage, and server operations after cancellation. If the source finishes before cancel arrives, results differ—design tests with controlled backpressure and timing.

### 18.6. Integration Tests with Real NoSQL Stores

An integration test suite should:

1. Start MongoDB/Redis/Cassandra/Neo4j test instances at matching versions or dedicated test environments.
2. Seed data exceeding **one DB batch/page**, including tenants A/B and documents missing optional attributes.
3. Call the API via reactive/async drivers and measure network round trips, page fetches, and connection pool metrics.
4. Intentionally issue small downstream requests and inspect actual prefetch rather than inferring network behavior from `StepVerifier` over `Flux.range`.
5. Cancel mid-stream and verify cursor/session cleanup within a bounded window.
6. Inject backend latency/timeouts; check event-loop lag, scheduler saturation, and HTTP error mapping.
7. Trigger Redis cache outages; measure fallback concurrency and MongoDB load.
8. Trigger validation/authorization errors; verify **zero retries** on those errors.
9. Test write timeouts with `operationId`, preventing duplicate side effects.
10. Run concurrent requests measuring p95/p99, CPU, heap, queues, and DB pool waits.

Never run destructive fault injection or load tests on production clusters. Emulators or local DBs work for API correctness tests, yet **do not fully reproduce performance, network delays, throttling, or consistency** of managed production services. When evaluating load, use representative environments with quotas and cleanup.

## 19. Troubleshooting Table by Symptom

| Symptom | Investigate First | Typically Helpful Change |
| --- | --- | --- |
| WebFlux p99 high, thread dump in sync MongoDB | Event loop blocked by `first`/`next` | Use reactive driver or `fromCallable + boundedElastic` |
| Already using `boundedElastic` yet p99 stays high | Worker/queue/pool waits or DB query time | Bound concurrency; tune queries/indexes/pools |
| `Flux` starts fast then heap climbs | `collectList`/buffering/prefetch | Bounded pages; never retain entire results |
| Cassandra `executeAsync` yet slow responses | Key queries, page fetches, driver pool | Measure per stage; pagination/limits |
| Redis timeout overloads MongoDB | Unbounded cache fallback | Circuit breaker, single-flight, per-tenant quotas |
| `map()` on reactive Mongo runs long | Synchronous HTTP/Redis in mapper | Compose async source or offload that branch |
| Reactor times out yet workers stay busy | Driver ignores blocking cancel | Socket/request/server timeouts; verify cancel |
| Raising `flatMap` concurrency slows DB | Too many in-flight operations | Lower concurrency, batch, pool/load budgets |
| Results out of order | `flatMap` emits in completion order | `concatMap`/`flatMapSequential` if order needed |
| One retry increments counter twice | Non-idempotent write | `operationId`, conditional versions, reconciliation |
| Transaction context lost after `publishOn` | Relying on `ThreadLocal` | Reactive `Context`/transaction integration |
| 0 items returned when Redis is down | Swallowing all errors as `Mono.empty` | Typed errors and policy-driven fallbacks |
| MongoDB query runs `COLLSCAN` | Missing index despite reactive driver | Create index matching access pattern |
| Netty loop idle while DB p99 high | Bottleneck sits in storage | Optimize queries/partitions/indexes/capacity |

### 19.1. When Not to Touch Scheduler Code Immediately

If event-loop threads are idle while database queries remain slow, sprinkling more `publishOn`/`subscribeOn` will not fix the root cause. Ask:

- Does the query use the right index/partition key?
- Is there an unbounded Query/Scan/graph traversal?
- What are cursor/page lengths and payload byte sizes?
- Is the connection pool waiting or is the server saturated?
- Are retries or cache stampedes multiplying load?
- Are there hot tenants/partitions or shard imbalances?

These are **data modeling, access-path, and storage operations** problems. Reactive only coordinates application-layer I/O.

## 20. Solution Selection Criteria for Java Teams

| Real-World Condition | Option Worth Considering | What Must Be Stated Explicitly |
| --- | --- | --- |
| WebFlux + native reactive driver available | Use reactive driver, compose operators | Queries still carry cost; cancellation semantics need testing |
| WebFlux + unreplaceable legacy sync SDK | `fromCallable`/`defer` + `boundedElastic` | Blocking still holds workers; enforce pools/deadlines |
| Most dependencies are synchronous | MVC/virtual threads may fit better | Migrating to WebFlux is not mandatory at all costs |
| Streaming millions of rows | Server-side paging/cursors, bounded buffers, checkpoints | Partial results, cancel/cleanup, retries |
| Multiple cross-database side effects | Outbox/saga, idempotency/reconciliation | Reactive does not create cross-store atomicity |
| Latency-sensitive caching | Lettuce reactive/async, tight Redis timeouts | Cache stampedes, stale data, quotas |
| High concurrency, low DB capacity | Admission control, per-tenant quotas, pagination | Cannot scale solely by adding threads |
| Writes needing business-level exactly-once | `operationId` + conditional/transaction semantics | Delivery/response timeouts do not mean rollback |

**The goal is data correctness and meeting SLOs within finite resources**, not wrapping every Java method in `Mono`. Benchmark on real workloads before changing architectures; if a mostly synchronous system runs well, a reactive facade layered with schedulers adds complexity without benefit.

## 21. Code Review Checklist: Protecting the Event Loop

Before merging a WebFlux/Reactive endpoint, inspect every layer:

| Area | Mandatory Questions |
| --- | --- |
| **Controller/handler** | Any **`block()`, `Future.get()/join()`, `Thread.sleep()`**? |
| **Authorization** | Does the tenant/permission provider use a synchronous SDK on the loop? |
| **Repository** | Matching **sync or reactive** driver/package per dependencies? |
| **MongoDB** | Are any **`first`, `hasNext`, `next`, `getMore`** calls blocking? |
| **Redis** | Using **Lettuce sync**, **async**, or **reactive commands**? |
| **Cassandra** | Any synchronous **`CqlSession.execute`** or **`fetchNextPage().join()`**? |
| **Neo4j** | Proper session/transaction API for driver major version? |
| **DynamoDB** | Using **`DynamoDbClient`** or **`DynamoDbAsyncClient`**? |
| **Adapter** | If sync I/O remains, is **`Mono.fromCallable`** deferred and offloaded cleanly? |
| **Operator callbacks** | Do `map`/`filter`/`doOnNext`/`onErrorResume` hide synchronous calls? |
| **Scheduler** | Never `parallel()` for blocking; `boundedElastic` capped and monitored? |
| **DB access** | Proper indexes/partition keys/limits/graph bounds for the workload? |
| **Concurrency** | Caps on `flatMap`, connection pools, tenant quotas, and request admission? |
| **Backpressure** | Demand, batch size, prefetch, and buffering properly understood? |
| **Memory** | Any unbounded `collectList`/buffers/caches on long streams? |
| **Order** | Must input order be kept, or may `flatMap` reorder? |
| **Timeouts** | Reactor, driver, pool, server, and end-to-end deadlines aligned? |
| **Cancellation** | Cursor/session cleanup and in-flight work tested? |
| **Retries** | Transient errors only; write idempotency/unknown outcomes handled? |
| **Transactions** | Scoped to right engine, not relying on unpropagated `ThreadLocal`? |
| **Security** | `tenantId` comes from auth, never blindly trusted from raw path params/`Context`? |
| **Observability** | Metrics for p99, event-loop lag, `boundedElastic` queues, DB pool waits, queries? |
| **Verification** | `StepVerifier`, real-driver integration tests, load tests, BlockHound if compatible? |

A thorough review looks beyond the Controller. **A synchronous audit logger or Redis `GET` hidden inside `map` stalls the event loop just like a synchronous database query.**

## 22. Common Misconceptions

**"The controller returns `Mono`, so it cannot block."** False. Java code inside controllers and services can still invoke synchronous drivers.

**"`Mono.just(syncFind())` runs `syncFind` at subscribe time."** False. The argument expression evaluates before `Mono.just`.

**"`Mono.defer(() -> Mono.just(syncFind()))` switches threads automatically."** False. It only defers execution; offloading or a native async driver is still required.

**"`publishOn` at the end of a pipeline fixes earlier blocking."** False. It only shifts context for signals emitted after that operator per Reactor semantics.

**"`subscribeOn(parallel())` works well for synchronous MongoDB queries."** Bad idea. It holds CPU workers waiting on the network.

**"`boundedElastic` makes a sync SDK non-blocking."** False. It only isolates blocking onto bounded worker threads.

**"`CompletableFuture` proves network I/O does not block."** False. The future may wrap synchronous work on an executor.

**"Reactive `MongoCollection` is the same as synchronous `MongoCollection`."** False. Packages, return types, and cursor behavior differ.

**"`Flux.fromIterable(syncMongoFindIterable)` definitely does not block."** False. The iterator fetches database batches synchronously.

**"Both Redis reactive cache miss and Redis timeout can be treated as `Mono.empty`."** False. One is a normal absent key; the other is an infrastructure outage.

**"Cassandra `executeAsync` automatically loads all pages and emits rows strictly per demand."** False. `CompletionStage` is single-page; controlled paging adapters are needed.

**"Async Neo4j queries automatically bound graph traversal."** False. Queries can still expand massively on the server.

**"`DynamoDbAsyncClient` makes non-partition-key queries cheap."** False. Key design and provisioned capacity still govern cost.

**"Reactor backpressure guarantees the database has not processed items beyond `request(n)`."** Not by default. Drivers/servers prefetch, queue, and hold in-flight work.

**"`limitRate(32)` is server `LIMIT 32`."** False. It is a Reactor demand-shaping operator.

**"`collectList` on a large `Flux` is memory-efficient streaming."** False. It collects the whole stream in memory.

**"`flatMap(concurrency=8)` caps the whole service at 8 calls."** False. Concurrency caps apply per operator/subscription and multiply across requests.

**"`timeout(2s)` definitely stops the query on the database."** False. It cancels upstream, yet server/in-flight work may continue.

**"Client cancel before HTTP response means the write did not commit."** False. Reconcile the outcome.

**"`retry(3)` is always safe for `INCR`/counters/payments."** False. Side effects can repeat.

**"Reactor `Context` contains `tenantId`, so the user is authorized."** False. `Context` carries metadata; authorization must be enforced explicitly.

**"Spring reactive transactions automatically combine MongoDB and Redis into one atomic transaction."** False. Transaction scopes belong to individual engines.

**"BlockHound reported nothing, so the entire service is non-blocking."** False. Instrumentation has limits and misses several resource bottlenecks.

**"Fewer Java threads always yield better p99."** Unfounded without measuring DB, pools, queues, CPU, memory, and workload.

## 23. Scenario Exercises

**Question 1 — Blocking controller.** A WebFlux controller returns `Mono.just(mongoSync.find(id))`. What happens before `Mono` is returned?

**Question 2 — Offloading.** Write how to isolate a synchronous MongoDB call onto `boundedElastic`. Is that native non-blocking MongoDB I/O?

**Question 3 — Defer.** Why does `Mono.defer(() -> Mono.just(redisSync.get(key)))` not guarantee event-loop safety?

**Question 4 — Redis callback.** Mongo Reactive Streams Driver returns a `Publisher`, followed by `map(doc -> redisConnection.sync().get(key))`. Where does blocking occur?

**Question 5 — `publishOn`.** Why does placing `publishOn(boundedElastic)` after `Mono.just(syncCall())` fail to rescue the event loop?

**Question 6 — `parallel` pool.** A team uses `subscribeOn(Schedulers.parallel())` for synchronous Cassandra `execute`. What is the risk?

**Question 7 — Mongo packages.** How do the two `MongoCollection` types in `com.mongodb.client` and `com.mongodb.reactivestreams.client` differ?

**Question 8 — Mongo cursor.** Code builds a synchronous `FindIterable` and wraps it in `Flux.fromIterable(findIterable)`. Why can reading subsequent pages still block?

**Question 9 — Redis client lifecycle.** Why must you not run `RedisClient.connect` and close on every HTTP request, even when returning `Mono`?

**Question 10 — Cache outage.** Redis fails, `onErrorResume` returns `Mono.empty`, and every request falls back to MongoDB. What limits/protections are missing?

**Question 11 — `CompletableFuture`.** An async method returns a future backed by a thread pool running synchronous JDBC queries. Can you call this native non-blocking socket I/O?

**Question 12 — Cassandra pages.** `executeAsync` returns one `AsyncResultSet`. Are all rows of the query guaranteed to be returned?

**Question 13 — Row backpressure.** Downstream requests only 1 row while the Cassandra driver already fetched a 100-row page. Can that still conform to Reactive Streams?

**Question 14 — Neo4j.** A reactive API runs an unbounded-depth Cypher traversal. Does reactive avoid high DB latency?

**Question 15 — DynamoDB.** How does `Mono.fromFuture(dynamoAsync.getItem(request))` differ from `Mono.fromCallable(() -> dynamoSync.getItem(request))`?

**Question 16 — `collectList`.** A `Flux` reads 2 million Mongo documents and calls `collectList`. What goes wrong?

**Question 17 — `limitRate`.** Is `limitRate(10)` equivalent to a server-side query limit of 10?

**Question 18 — `flatMap`.** `flatMap(..., 8)` runs inside 200 concurrent HTTP subscriptions. Are total in-flight DB operations capped at 8?

**Question 19 — Order preservation.** Input IDs are A, B, C; output must be A, B, C. Use `flatMap` or `concatMap`? What is the tradeoff?

**Question 20 — Cancellation.** A client disconnects after a funds-transfer request was sent to the DB. Can you declare the transaction did not commit?

**Question 21 — Timeout.** Reactor times out after 2 seconds while a synchronous driver has no socket timeout. What happens to the `boundedElastic` worker?

**Question 22 — Retry.** A counter-increment API times out and retries, incrementing twice. What is needed to prevent this?

**Question 23 — Connection pool.** Offloading is wired properly, yet the Mongo pool has 30 connections while the service fires 500 concurrent queries. Where should you optimize?

**Question 24 — `Context`.** After `publishOn`, code reads `tenantId` from `ThreadLocal` and gets `null`. How do you fix it?

**Question 25 — Authorization.** A user passes an unauthorized tenant into Reactor `Context`. Does `Context` itself protect the query?

**Question 26 — Resource cleanup.** A `Flux` reading a cursor is canceled at item 50 while many server records remain. What must be tested?

**Question 27 — `StepVerifier`.** A test for `Mono.just("ok")` passes. Does that prove the database is non-blocking?

**Question 28 — BlockHound.** BlockHound reports zero blocking calls. Can you assert every call chain is event-loop-safe?

**Question 29 — Observability.** Event loops are idle and `boundedElastic` queues are low, yet MongoDB p99 is very high. Will adding Scheduler workers fix it?

**Question 30 — Production decision.** A project uses mostly synchronous libraries, moderate load, and has no thread bottlenecks. Must it rewrite everything to WebFlux?

### Suggested Answers

1. **mongoSync.find(id)** runs before `Mono.just` receives the result; if the caller is an event loop, it blocks.
2. Use **Mono.fromCallable(() -> mongoSync.find(id)).subscribeOn(Schedulers.boundedElastic())**. This is blocking offload; a worker still waits on the network.
3. **defer** only postpones execution, without choosing another thread. Use async Redis commands or offload the blocking call.
4. The **map** callback invokes synchronous Redis `GET`, blocking the event-loop or driver thread emitting the signal.
5. Blocking occurred before `Mono.just`; `publishOn` shifts only downstream signals afterward.
6. Holds CPU-oriented workers waiting on Cassandra, starving other work; use native `executeAsync` or `boundedElastic` when needed.
7. The synchronous package returns iterables/cursors with blocking calls; the Reactive Streams package returns `Publisher`s with async/reactive execution semantics.
8. `Iterator.hasNext`/`next` can synchronously fetch MongoDB `getMore` directly on the downstream thread, causing stalls.
9. Connect/DNS/TLS/auth and close incur lifecycles and costs, can block, and cause churn; manage clients/connections at application scope.
10. Distinguish cache misses from errors, add metrics, circuit breakers, bounded fallback, rate limiting, single-flight, and DB pool budgets.
11. No. `Future` only represents a later result while synchronous JDBC still holds a worker thread.
12. No. That is one page; check `hasMorePages`/`fetchNextPage` and use a controlled paging adapter.
13. Possibly yes. Reactive Streams limits **`onNext` signals** by demand without forbidding the DB/driver from prefetching pages larger than demand.
14. No. Reactive drivers do not fix Cypher traversal costs; bound depth/fan-out, query time, and index/tenant constraints.
15. `AsyncClient` uses async HTTP transport per implementation; the synchronous wrapper holds a worker thread; both remain bound by capacity/throttling.
16. `collectList` holds all results in heap, risking OOM/GC and latency; use server-side limits/pages and bounded processing.
17. No. `limitRate` shapes demand, not the total items scanned or returned by the database.
18. No. Concurrency limits apply per operator/subscription; total active ops multiply across requests.
19. **concatMap** preserves order with lower concurrency; **flatMapSequential** pairs concurrency with output order, requiring buffer monitoring.
20. No. Cancellation does not roll back committed writes. Use `operationId`, idempotency, and read-back/reconciliation.
21. Downstream timed out while the worker stays stuck waiting on synchronous I/O; queues/workers can saturate. Set driver/socket/server timeouts.
22. Use `operationId`, conditional versions/dedup/appropriate transactions; never blindly retry counter writes.
23. Inspect DB capacity, pool waits, queries/indexes, per-request concurrency, admission control, and page size; adding threads does not create effective DB connections.
24. Use reactive security context / Reactor `Context` and framework propagation bridges; never rely implicitly on `ThreadLocal` across thread hops.
25. No. `Context` only carries data; tenants must be verified by authentication/authorization before filtering DB queries.
26. Observe driver cursor/session closing, whether server operations stop, connection release, memory, and cleanup per driver/version.
27. No. The test only validates in-memory Reactor signals; run integration tests/tracing against real drivers.
28. No. BlockHound has instrumentation limits and may miss blocking calls or queue saturation.
29. Unlikely. The bottleneck may be query plans/indexes/hot partitions/DB capacity. Optimize storage and pools, not just schedulers.
30. No. Evaluate MVC/synchronous or virtual threads, benchmark, and weigh operational complexity; reactive is an engineering choice, not an end in itself.

## Key Takeaways

**To avoid blocking the event loop, change where and how I/O executes, not merely return types.** In WebFlux/Netty, never call synchronous MongoDB, Redis, Cassandra, Neo4j, or HTTP/file APIs directly on the event loop. Use **Mono.fromCallable + `boundedElastic`** strictly as a bounded transitional boundary; where possible, pick **native async/reactive drivers** and verify callbacks, transactions, cursors, and cancellation. Either way, design **indexes/partition keys/query limits, connection pools, bounded concurrency, backpressure, timeouts, retry/idempotency, and tenant authorization**. Prove results with **thread dumps, event-loop metrics, `StepVerifier`, integration tests, controlled fault injection, and load benchmarks**—not framework names or thread counts.
