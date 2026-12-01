# Synchronous, Asynchronous, or Reactive APIs According to Driver Capabilities

## 1. One NoSQL Query Has Three Ways to Be Written in Java — Not Three Different Databases

A Java application needs to read a customer profile by key:

~~~text
GET /customers/cus-42
       |
       v
Java application
       |
       v
NoSQL database (MongoDB / Cassandra / DynamoDB / Redis)
~~~

The same business requirement can be implemented using three API styles:

~~~java
// Synchronous style - illustrative example:
Customer customer = repository.findById("cus-42");

// Asynchronous style - illustrative example:
CompletionStage<Customer> future =
    repository.findByIdAsync("cus-42");

// Reactive style - illustrative example:
Mono<Customer> publisher =
    repository.findByIdReactive("cus-42");
~~~

These three signatures **do not automatically grant the same driver capabilities**, nor do they **automatically change data consistency**. They express how **Java code awaits results, composes work, manages resources, handles errors, and regulates data flow**. Consistency, transactions, durability, and query conditions still depend on the NoSQL engine, the specific API, and request configuration.

This is the lesson **"Synchronous, Asynchronous, or Reactive APIs According to Driver Capabilities"** in the **"Java Integration"** chapter of the **NoSQL Database** module.

### What Will You Be Able to Do After This Lesson?

1. Distinguish *synchronous/blocking*, *asynchronous*, *non-blocking*, and *reactive* within their exact scopes.
2. Read driver documentation to tell which APIs are natively supported vs wrapped on top of another library.
3. Write Java with `ResultSet`/`Document`, `CompletionStage`/`CompletableFuture`, and `Publisher`/`Mono`/`Flux`.
4. Analyze threads, connection pools, network I/O, cancellation, deadlines, and retries across all three models.
5. Understand Reactive Streams demand/backpressure and lazy subscription pitfalls.
6. Choose connection styles for request/response, streaming, batch/CDC, and virtual-thread applications.
7. Avoid turning sync into "fake async" via an unbounded executor.
8. Avoid calling `.block()` on an event loop and avoid blocking inside I/O callbacks.
9. Test data correctness, zero resource leaks, and recovery after failover or timeouts.
10. Make technical decisions backed by measurements rather than assuming "reactive is always faster."

---

## 2. Four Terms Commonly Confused

| Term | What it describes | What must **not** be inferred |
|---|---|---|
| **Synchronous** | Call returns a result or throws an exception directly on completion | All I/O runs on one exact OS thread |
| **Blocking** | Calling thread cannot do other useful work while waiting | The database stopped executing when the thread was interrupted |
| **Asynchronous** | Result arrives later via callback, future, or event | The entire execution path is non-blocking |
| **Non-blocking I/O** | Waiting on I/O without dedicating a thread per waiting operation | Automatic backpressure, retries, or concurrency limits |
| **Reactive** | Publisher/subscriber interfaces and stream transforms; usually with demand, cancellation, and error signals | Every operator/source is non-blocking or every side effect is safe to retry |

A `CompletableFuture<T>` API may be backed by native asynchronous network I/O, **or** by a thread pool running synchronous calls. The future signature alone does not reveal how the library uses threads internally.

A `Mono<T>` API may wrap a native reactive NoSQL connection, or wrap blocking code via `boundedElastic()`. In the second case, you merely **relocated where blocking occurs** without making the network I/O non-blocking.

### 2.1. Synchronous from the Caller's Viewpoint

~~~java
Document document = collection.find(eq("_id", id)).first();

// The next line runs only once the operation above returns a result
// or throws an exception.
process(document);
~~~

Java calls and waits for the result. Control flow is linear and `try/catch/finally` is easy to follow, yet the thread stays occupied while slow I/O waits.

### 2.2. Asynchronous from the Caller's Viewpoint

~~~java
CompletionStage<Document> stage = findDocumentAsync(id);

stage.thenAccept(document -> {
    process(document);
});

// Caller can continue doing other work.
~~~

`stage` represents a future result. The caller does not wait immediately, though which thread runs `process` depends on upstream completion and callback chaining.

### 2.3. Reactive Under the Subscription Model

~~~java
Mono<Document> mono = findDocumentReactive(id);

Mono<String> response = mono.map(document ->
    document == null
        ? "NOT_FOUND"
        : document.getString("name")
);
~~~

Building the pipeline does not necessarily send a query yet. With many reactive drivers and *cold* Reactor sources, execution starts only upon **subscription**. However, never assume every publisher is cold or that every subscription is safe to repeat; check each publisher's contract.

---

## 3. Diagram of the Three Execution Styles

~~~mermaid
flowchart TD
    A["Incoming request"] --> B{"Chosen API style"}
    B --> C["Sync / blocking call"]
    B --> D["Async Future / callback"]
    B --> E["Reactive Publisher"]
    C --> F["Thread waits for result"]
    D --> G["Completion emitted later"]
    E --> H["Subscriber pulls data via demand"]
    F --> I["Map DB result -> API response"]
    G --> I
    H --> I
~~~

### 3.1. The Same SQL/CQL/Document Query Does Not Imply Identical APIs

A NoSQL driver may offer:

- Sync and async APIs, yet no official reactive API.
- Reactive APIs for cursors/streams while admin operations remain sync.
- Dedicated publishers for paginated operations.
- A framework "reactive repository" wrapping an underlying driver.
- An async API returning `Future` without true server-side cancellation.

**Read the capability matrix for your exact driver version** before designing your architecture.

### 3.2. Never Decide Based Solely on Framework Name

Running Spring WebFlux does not turn a synchronous driver reactive. Conversely, a Spring MVC application can still leverage asynchronous APIs or virtual threads where appropriate. HTTP framework style and NoSQL driver style are related decisions, not identical ones.

---

## 4. Synchronous APIs: Simple, Useful, and Bounded

Synchronous repository-layer example:

~~~java
public Customer loadCustomer(String id) {
    Customer customer = repository.findById(id);
    if (customer == null) {
        throw new CustomerNotFoundException(id);
    }
    return customer;
}
~~~

### 4.1. Benefits

- Linear control flow reading like standard Java.
- `try/catch/finally` and transaction boundaries are straightforward.
- Works with libraries/products offering only blocking APIs.
- Easy step-by-step debugging in small apps and sequential batch jobs.
- With Java virtual threads, compatible blocking I/O scales cleanly in **thread allocation** without callback chains.

### 4.2. Trade-Offs

- Every request waiting on I/O occupies a platform thread (under traditional thread-per-request).
- Fixed thread pools can saturate when database latency climbs.
- Slow queries cause HTTP workers and connection acquisition queues to back up.
- A `for` loop fetching keys one by one slows sequential workloads.
- Temptation to inflate thread counts instead of bounding in-flight queries.

### 4.3. Sync Is Not Automatically Slow

At 50 requests/s with 10 ms DB p99, a simple service, and an appropriately sized pool, a sync API meets SLOs cleanly with lower complexity.

Never rewrite an entire codebase to reactive merely because the NoSQL backend ships a reactive driver. **First prove that capacity, latency, or composition is actually constrained.**

### 4.4. A Blocked Thread Does Not Mean Busy CPU

A thread waiting on network I/O consumes minimal CPU, yet still occupies scheduling slots, stack memory, and a pool slot. When thousands of requests wait concurrently, thread and queue management still matter.

---

## 5. Asynchronous APIs: Results as Future Values

Java provides `Future<T>`, `CompletionStage<T>`, and `CompletableFuture<T>`:

- `Future.get()` is **blocking** wait.
- `CompletionStage` models completion chaining, combining, and transforming results.
- `CompletableFuture` implements both `Future` and `CompletionStage`, and can be completed programmatically.
- Drivers may return `CompletionStage<T>`, `CompletableFuture<T>`, `RedisFuture<T>`, or custom future types.

Example:

~~~java
CompletionStage<Customer> customerStage =
    repository.findByIdAsync("cus-42");

CompletionStage<String> nameStage =
    customerStage.thenApply(Customer::displayName);
~~~

### 5.1. Do Not Call `.get()` Right After Every Async Call

Defeats the goal of freeing the caller:

~~~java
Customer customer = repository
    .findByIdAsync("cus-42")
    .toCompletableFuture()
    .get(); // Blocking.
~~~

This is acceptable at an **intentional blocking boundary**, such as a CLI entry point or test. Inside an event loop or WebFlux handler, it is counterproductive.

### 5.2. `thenApply` vs `thenCompose`

`thenApply` transforms a value synchronously:

~~~java
CompletionStage<String> name =
    findCustomerAsync(id)
        .thenApply(Customer::displayName);
~~~

`thenCompose` chains an operation that **also returns a stage**:

~~~java
CompletionStage<Order> order =
    findCustomerAsync(id)
        .thenCompose(customer ->
            findLatestOrderAsync(customer.id())
        );
~~~

Using `thenApply` on a stage-returning call produces `CompletionStage<CompletionStage<Order>>` instead of flattening the stages.

### 5.3. `thenCombine` for Two Independent Calls

~~~java
CompletionStage<CustomerView> view =
    findCustomerAsync(id)
        .thenCombine(
            findPreferencesAsync(id),
            (customer, preferences) ->
                new CustomerView(customer, preferences)
        );
~~~

Both calls can execute concurrently, improving latency over sequential calls while **increasing DB in-flight load**. Never launch tens of thousands of stages in parallel without bounds.

### 5.4. `CompletableFuture.allOf` Does Not Collect Results Automatically

~~~java
CompletableFuture<Void> all =
    CompletableFuture.allOf(
        customerFuture,
        preferencesFuture
    );
~~~

It tracks combined completion only; extract individual future values once `all` completes. When one stage fails, define explicit rollback, cancellation, or fallback rules—never assume the remaining futures are automatically canceled.

---

## 6. Native Async Differs from Wrapping Sync in `supplyAsync`

Example wrapping a blocking call:

~~~java
ExecutorService blockingPool =
    Executors.newFixedThreadPool(16);

CompletableFuture<Document> future =
    CompletableFuture.supplyAsync(
        () -> syncCollection.find(eq("_id", id)).first(),
        blockingPool
    );
~~~

Externally the API looks asynchronous to the caller, yet **a worker thread still blocks on the NoSQL query**.

### 6.1. When Is a Wrapper Acceptable?

- Only a blocking driver exists.
- Needs integration into another async pipeline.
- Volume is bounded and uses a **bounded** executor.
- Thread overhead is accounted for in capacity planning.
- Must isolate blocking calls away from an event loop.

### 6.2. When Should It Not Be the Default Strategy?

- Expecting tens of thousands of concurrent I/O waits.
- Creating ad-hoc executors everywhere.
- Using executors with unbounded queues.
- Queries can hang without driver/socket timeouts.
- Running long blocking tasks on the ForkJoin `commonPool`.
- Believing wrapping sync in a future makes the network driver native non-blocking.

### 6.3. When the Driver Offers Native Async

Evaluate native async via the driver's docs and capability matrix: it typically uses event-driven I/O with proper paging, cancellation, and callbacks—avoiding one blocked thread per pending I/O. Still, **native async does not provide infinite throughput**; the database remains bound by CPU, IOPS, and quorum limits.

---

## 7. Watch Callback Threads and Blocking Inside Callbacks

A callback may execute on whichever thread completes the future—including a driver or I/O event-loop thread, depending on the library.

Avoid:

~~~java
dbFuture.thenApply(document -> {
    Thread.sleep(5_000); // Blocking inside callback.
    return heavyCalculate(document);
});
~~~

when you do not know which thread runs the callback.

### 7.1. Use a Dedicated Executor for CPU-Heavy Work

~~~java
ExecutorService cpuExecutor =
    Executors.newFixedThreadPool(4);

CompletionStage<Report> report =
    dbFuture.thenApplyAsync(
        document -> buildCpuIntensiveReport(document),
        cpuExecutor
    );
~~~

Notes:

- Executors must have bounded queues and admission control.
- CPU-heavy work differs from blocking I/O; size pools per workload.
- `thenApplyAsync` does not make the prior DB query native non-blocking.
- Callback exceptions propagate into the failed stage per `CompletableFuture` semantics.

### 7.2. `whenComplete`, `handle`, `exceptionally`

~~~java
CompletionStage<Document> observed =
    dbFuture.whenComplete((value, error) -> {
        recordLatencyAndOutcome(error);
    });

CompletionStage<Document> recovered =
    dbFuture.exceptionally(error -> {
        return safeFallbackForRead(error);
    });
~~~

`whenComplete` suits telemetry and cleanup; `exceptionally` or `handle` can turn an error into a fallback. **Never turn every write timeout into "success"** via `exceptionally`.

### 7.3. Preserve Context Across Callbacks

`ThreadLocal`-based tracing, security contexts, transaction contexts, and MDC do not travel automatically across async boundaries. Use driver/framework-supported context propagation and test it—never rely on `ThreadLocal` alone as the source of tenant authorization.

---

## 8. Reactive Streams: Multi-Value Streams and Demand Control

Reactive Streams follow:

~~~text
Publisher<T>
     |
     | subscribe
     v
Subscriber<T>
     |
     | request(n)
     v
onNext(T)... onComplete() / onError(Throwable)
~~~

Some Java APIs use `org.reactivestreams.Publisher<T>`, while Java 9+ also defines `java.util.concurrent.Flow.Publisher<T>`. These two interfaces live in **different packages/namespaces**; never assume direct assignment without an adapter.

### 8.1. Four Core Interfaces

- `Publisher<T>`: data producer per protocol.
- `Subscriber<T>`: data consumer.
- `Subscription`: lets the subscriber call `request(n)` and `cancel()`.
- `Processor<T, R>`: both subscriber and publisher when needed.

### 8.2. What Is Demand?

If a subscriber requests 10 elements, a compliant Reactive Streams publisher must not emit more than the granted demand.

~~~text
Subscriber: request(2)
Publisher:  onNext(row-1)
Publisher:  onNext(row-2)

Subscriber: request(1)
Publisher:  onNext(row-3)
~~~

**Backpressure is an element-emission protocol**; it does not mean the database or network stops all work the instant a subscriber pauses requesting.

### 8.3. `Mono` and `Flux`

In Project Reactor:

- `Mono<T>` represents 0 or 1 result.
- `Flux<T>` represents 0 to many results.

Example:

~~~java
Mono<Customer> one = findCustomerReactive(id);
Flux<Order> many = findOrdersReactive(customerId);
~~~

`Mono` and `Flux` are Reactor abstractions, **not mandatory return types for every reactive NoSQL driver**.

### 8.4. Errors Are Terminal Signals

A stream ends on `onComplete` or `onError`. Never expect more items after `onError`. To retry or resubscribe, verify whether the source is cold or hot, its idempotency, and the effect of a fresh subscription.

---

## 9. Cold Publishers, Hot Publishers, and the Double-Subscribe Trap

Many query publishers are *cold*: they describe work, and every subscription may **re-execute the query**.

~~~java
Mono<InsertOneResult> insert =
    Mono.from(reactiveCollection.insertOne(document));

// With a cold publisher from the driver, each subscription
// may trigger the operation again.
insert.subscribe();
insert.subscribe();
~~~

If the operation is an insert or creation, two subscriptions send **two attempts**—causing duplicate-key errors or duplicated side effects depending on IDs and retry contracts.

### 9.1. Never Call `.subscribe()` Casually Inside Services

Wrong in a WebFlux handler:

~~~java
public Mono<Void> handle(Command command) {
    repository.save(command).subscribe();
    return Mono.empty();
}
~~~

The handler returns success before `save` completes; save errors escape the response pipeline, and cancellation/context are lost.

Architecturally sound:

~~~java
public Mono<Void> handle(Command command) {
    return repository.save(command).then();
}
~~~

The framework/boundary subscribes to the returned pipeline properly.

### 9.2. `.cache()` Is Not a Universal Guard for Writes

Reactor's `.cache()` shares emitted signals across subscribers per its semantics, yet does not replace database-level idempotency. In-memory caches have finite lifecycles/TTLs and do not protect against process crashes or retries from another client.

### 9.3. Cold vs Hot Depends on the Source

Change streams and pub/sub behave differently from query publishers. Hot sources keep emitting even when slow subscribers fall behind and require buffering, dropping, or replay policies. Never apply identical assumptions to MongoDB `find`, Redis Pub/Sub, and Kafka consumers.

---

## 10. Backpressure Does Not Automatically Solve Every Overload

Suppose a reactive query produces 100,000 rows while the subscriber processes 100 rows/s.

When backpressure is respected, the publisher slows downstream emissions. Still, limits remain:

- The DB server may have already executed part of the query.
- Cursors and connections stay occupied.
- Internal prefetch/batching still buffers items.
- Some push sources cannot pause upstream emissions.
- Operators like `publishOn`, `flatMap`, and `buffer` maintain their own queues/prefetch.
- A slow subscriber can hold transactions or cursors open too long.
- Cancellation may arrive late or fail to undo committed work.

### 10.1. `flatMap` Needs Bounded Concurrency

Dangerous for capacity:

~~~java
Flux.fromIterable(ids)
    .flatMap(id -> repository.findByIdReactive(id));
~~~

With a large upstream and unchecked concurrency/prefetch, it fires more simultaneous DB calls than the cluster can handle. Bounded form:

~~~java
Flux.fromIterable(ids)
    .flatMap(
        id -> repository.findByIdReactive(id),
        16 // max concurrent inner publishers
    );
~~~

This is **one local pipeline bound**; still account for concurrent pipelines, driver pools, and cluster-wide limits.

### 10.2. `concatMap` for Sequential Processing

~~~java
Flux.fromIterable(commands)
    .concatMap(repository::applyReactive);
~~~

Useful when operations must remain ordered within **one stream**. It does not provide global serialization across multiple JVM instances or partition consumers.

### 10.3. `collectList()` Defeats Streaming Benefits

~~~java
Mono<List<Order>> all =
    repository.findAllReactive().collectList();
~~~

This buffers the entire stream into memory. Over 10 million orders, it triggers severe memory pressure or OOM. Use paging, bounded batching, streaming sinks, or server-side aggregation instead.

### 10.4. `onBackpressureBuffer()` Is Not Automatically Safe

An unbounded buffer with a fast producer still exhausts memory. Choose bounded capacities and overflow policies matching business rules; dropping events is permitted only when the contract allows loss.

---

## 11. How to Identify Which Models a Driver Supports

Never choose a library by guessing from artifact names or old blog posts. Verify:

1. **Official client/driver family** and supported versions.
2. **Sync API** for point reads, writes, transactions, and bulk ops.
3. **Async API** for single operations, paging, streams, and transactions.
4. **Official Reactive API** vs Spring/Reactor adapters.
5. **Return types**: `T`, `CompletionStage<T>`, `Publisher<T>`, `Mono<T>`, `Flux<T>`.
6. **I/O model**: native event-driven vs blocking offload.
7. **Resource lifecycles**: clients, sessions, connections, publishers, cursors.
8. **Thread safety** of clients, sessions, and connections.
9. **Cancellation semantics**: local subscription cancel vs server-side cancellation.
10. **Retry and idempotency policies**: what the driver retries automatically and how to configure it.
11. **Transaction and consistency support** per API.
12. **Pagination semantics**: single-page fetch vs automatic multi-page continuation.
13. **Backpressure semantics** on `Publisher`.
14. **Tracing, context, and security integration**.
15. **Compatibility** with JDK, Spring version, and event-loop runtime.

### 11.1. API Style Reference Table

| NoSQL system / Java library | Sync | Async | Reactive / Publisher | Notes |
|---|---|---|---|---|
| MongoDB Java driver | Sync client API | Depends on chosen driver family/API; do not assume sync client provides async | MongoDB Reactive Streams Java driver | Sync and reactive use distinct client types |
| Apache Cassandra Java Driver 4.x | `CqlSession.execute` | `executeAsync` → `CompletionStage` | `executeReactive` → Reactive Streams publisher | Check paging and backpressure APIs |
| AWS SDK for Java v2 – DynamoDB | `DynamoDbClient` | `DynamoDbAsyncClient` → future | Paginators/SDK publishers; enhanced async API | Publishers exist on specific pagination paths, not Flux on every op |
| Redis Lettuce | `sync()` | `async()` → `RedisFuture` | `reactive()` with Reactor types | One client/connection exposes multiple command interfaces |
| Redis Jedis | Primarily sync in common usage | Check exact version/features | No default Lettuce-style reactive API | Do not mix capabilities across libraries |
| Elasticsearch Java API Client | `ElasticsearchClient` | `ElasticsearchAsyncClient` | Framework/adapter integrations | Check version, bulk streaming, and transport |
| Spring Data NoSQL | Blocking repository/template per module | Bridging/async per module | `ReactiveMongoRepository`, reactive templates on supported modules | Framework APIs do not add missing driver capabilities |

This is a **conceptual orientation table**, not a complete inventory of every release. Always verify exact packages, artifact names, and features in the official docs for your version.

---

## 12. MongoDB Java: Sync Client

With the synchronous MongoDB Java driver:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

public final class SyncMongoExample {

    public static void main(String[] args) {
        String uri = "mongodb://localhost:27017";

        try (MongoClient client = MongoClients.create(uri)) {
            MongoCollection<Document> customers =
                client.getDatabase("shop")
                    .getCollection("customers");

            Document customer = customers
                .find(eq("_id", "cus-42"))
                .first();

            System.out.println(customer);
        }
    }
}
~~~

### 12.1. Characteristics

- `find(...)` builds a sync query iterable.
- `.first()` executes the fetch for the first document and blocks on I/O.
- Returns `Document` or `null`.
- Driver manages pools and topology internally per configuration.
- Never create a fresh `MongoClient` per HTTP request.

### 12.2. Resource Ownership

`MongoClient` is shared across the application lifecycle and closed on shutdown. Closing the client after each request destroys pooling, adds handshake overhead, and causes bottlenecks.

### 12.3. Cursors and Large Queries

~~~java
try (var cursor = customers.find(eq("tenantId", tenantId))
        .batchSize(200)
        .iterator()) {

    while (cursor.hasNext()) {
        process(cursor.next());
    }
}
~~~

Iterating a cursor avoids loading all documents into a list. Still, cursors hold server resources, network batches, and timeouts—always close them cleanly and bound query scopes.

---

## 13. MongoDB Java Reactive Streams: `Publisher` and Reactor Adapter

MongoDB's reactive driver uses distinct client types from the sync driver:

~~~java
import com.mongodb.reactivestreams.client.MongoClient;
import com.mongodb.reactivestreams.client.MongoClients;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Mono;

import static com.mongodb.client.model.Filters.eq;

public final class ReactiveMongoExample {

    private final MongoClient client;
    private final MongoCollection<Document> customers;

    public ReactiveMongoExample(String uri) {
        client = MongoClients.create(uri);
        customers = client.getDatabase("shop")
            .getCollection("customers");
    }

    public Mono<Document> findCustomer(String id) {
        return Mono.from(
            customers.find(eq("_id", id)).first()
        );
    }

    public void shutdown() {
        client.close();
    }
}
~~~

### 13.1. What `Mono.from(...)` Does

It adapts an `org.reactivestreams.Publisher` into a Reactor `Mono` for 0/1-item sources. It **does not alter query semantics** or turn writes into transactions.

### 13.2. Multiple Documents

~~~java
Flux<Document> findByTenant(
        MongoCollection<Document> collection,
        String tenantId) {

    return Flux.from(
        collection.find(eq("tenantId", tenantId))
            .batchSize(100)
    );
}
~~~

Batch/query bounds and deadlines remain mandatory. `batchSize(100)` does not cap **total returned documents**—it governs fetch batch size per driver/server semantics.

### 13.3. Never Create `MongoClient` Inside `Mono.defer` Per Request

Opening a new client per subscription without structured cleanup leaks connections and resources. Manage `MongoClient` via DI, application singleton, or managed bean and close it on shutdown.

### 13.4. Reactive Writes

~~~java
Mono<?> write =
    Mono.from(
        customers.insertOne(
            new Document("_id", "cus-42")
                .append("name", "An")
        )
    );
~~~

If the pipeline is subscribed twice, the insert may execute twice; enforce stable `_id`s and business idempotency per contract. Never assume `Mono` makes `insertOne` exactly-once.

### 13.5. Spring Data MongoDB

In Spring Data Reactive MongoDB, use `ReactiveMongoTemplate` or reactive repositories returning `Mono`/`Flux`. These framework APIs require the reactive driver and matching config. Never inject a synchronous `MongoTemplate`, wrap it in `.block()`/`.subscribeOn()`, and claim the entire stack is reactive.

---

## 14. Cassandra Java Driver: Sync, Async, and Reactive in One Family

In Apache Cassandra Java Driver 4.x, `CqlSession` exposes all three execution styles.

### 14.1. Synchronous

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraSync {

    public static Row readById(
            CqlSession session,
            PreparedStatement query,
            String id) {

        ResultSet rows =
            session.execute(query.bind(id));

        return rows.one();
    }
}
~~~

`CqlSession` is reused across the application lifecycle; preparing/executing requires proper keyspace, datacenter, connection, and permission config.

### 14.2. Asynchronous

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public CompletionStage<Row> readOneAsync(
        CqlSession session,
        PreparedStatement query,
        String id) {

    return session.executeAsync(query.bind(id))
        .thenApply(AsyncResultSet::one);
}
~~~

`AsyncResultSet` is paginated: `currentPage()` returns the current page, and `fetchNextPage()` retrieves the next page when available. **Never mistake `executeAsync()` for "loaded every row of the query."**

### 14.3. Reactive

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ReactiveRow;
import reactor.core.publisher.Flux;

public Flux<ReactiveRow> readReactive(
        CqlSession session,
        PreparedStatement query,
        String id) {

    return Flux.from(
        session.executeReactive(query.bind(id))
    );
}
~~~

The reactive path manages demand and paging automatically per API. Check exact types and behavior in your driver version; this example highlights the distinction among `ResultSet`, `CompletionStage<AsyncResultSet>`, and `Publisher`.

### 14.4. Do Not Confuse Paging

With async:

~~~java
CompletionStage<AsyncResultSet> first =
    session.executeAsync(query.bind(id));

CompletionStage<AsyncResultSet> second =
    first.thenCompose(page ->
        page.hasMorePages()
            ? page.fetchNextPage()
            : CompletableFuture.completedFuture(page)
    );
~~~

This fetches **only the next page if present**, not the entire dataset. Multi-page consumption needs bounded iteration, batching, and cancellation.

### 14.5. Consistency Levels Do Not Change by API Style

A `LOCAL_QUORUM` request sent via sync vs async/reactive shares the same consistency contract when statement options match. Reactive never turns eventual reads into strong reads, nor does it speed up LWT conditional updates.

### 14.6. Driver Callbacks and Request Classes

Hitting a hot partition with hundreds of concurrent calls overwhelms the same Cassandra replicas regardless of API style. Enforce limits per keyspace/table/statement class and monitor driver throttling, speculative execution, and retry policies.

---

## 15. DynamoDB with AWS SDK for Java v2: Sync Client

DynamoDB synchronous client:

~~~java
import java.util.Map;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public final class DynamoSync {

    public static void main(String[] args) {
        try (DynamoDbClient client = DynamoDbClient
                .builder()
                .region(Region.AP_SOUTHEAST_1)
                .build()) {

            GetItemRequest request = GetItemRequest.builder()
                .tableName("Customers")
                .key(Map.of(
                    "customerId",
                    AttributeValue.builder()
                        .s("cus-42")
                        .build()
                ))
                .build();

            GetItemResponse response =
                client.getItem(request);

            System.out.println(response.item());
        }
    }
}
~~~

Region, credentials, and endpoints here are illustrative, not hardcoded production values. Supply credentials via the provider chain with least privilege.

---

## 16. DynamoDB Async Client: `CompletableFuture`

AWS SDK for Java v2 provides `DynamoDbAsyncClient` for asynchronous operations:

~~~java
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public final class DynamoAsync {

    public static CompletableFuture<GetItemResponse> read(
            DynamoDbAsyncClient client,
            String customerId) {

        GetItemRequest request = GetItemRequest.builder()
            .tableName("Customers")
            .key(Map.of(
                "customerId",
                AttributeValue.builder()
                    .s(customerId)
                    .build()
            ))
            .build();

        return client.getItem(request);
    }

    public static void main(String[] args) {
        try (DynamoDbAsyncClient client =
                DynamoDbAsyncClient.builder()
                    .region(Region.AP_SOUTHEAST_1)
                    .build()) {

            read(client, "cus-42")
                .thenAccept(result ->
                    System.out.println(result.item())
                )
                .join(); // Only at the CLI boundary to wait for the result.
        }
    }
}
~~~

### 16.1. `.join()` at a CLI Differs from `.join()` in an Event Loop

In `main`, waiting before closing the client is intentional. Inside a WebFlux/Netty event loop, `.join()` blocks request handling and causes stalls.

### 16.2. Async Paginators and `Publisher`

For SDK-supported paginated calls, `queryPaginator(...)` returns an `SdkPublisher<QueryResponse>`, which integrates with Reactive Streams:

~~~java
import reactor.core.publisher.Flux;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

public Flux<QueryResponse> queryPages(
        DynamoDbAsyncClient client,
        QueryRequest request) {

    return Flux.from(
        client.queryPaginator(request)
    );
}
~~~

Never confuse a **multi-page publisher** with `CompletableFuture<QueryResponse>` returning **one page**. One page holds many items; a query can span many pages.

### 16.3. DynamoDB Enhanced Async Client

AWS SDK v2 includes enhanced async APIs for table/item mapping and paginated queries. However, one API returning a publisher **does not mean every DynamoDB method returns `Flux`/`Mono`**, or that transactions, queries, and conditionals share identical semantics.

### 16.4. Retries and Throttling

DynamoDB enforces throttling, capacity units, and partition/index limits. The SDK retries automatically within policy; factor SDK retries into your overall retry budget. Switching from sync to async does not increase capacity on a hot partition.

---

## 17. Redis Lettuce: One Library, Three Command Modes

Lettuce cleanly illustrates three command interfaces:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import io.lettuce.core.api.async.RedisAsyncCommands;
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;

public final class LettuceModes {

    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                client.connect()) {

            RedisCommands<String, String> sync =
                connection.sync();

            RedisAsyncCommands<String, String> async =
                connection.async();

            RedisReactiveCommands<String, String> reactive =
                connection.reactive();

            String immediate =
                sync.get("customer:42");

            RedisFuture<String> future =
                async.get("customer:42");

            Mono<String> publisher =
                reactive.get("customer:42");

            // Illustrates return types only.
            // Never call block()/join() inside an HTTP event loop.
            System.out.println(immediate);
            System.out.println(future.isDone());
            System.out.println(publisher);
        } finally {
            client.shutdown();
        }
    }
}
~~~

### 17.1. Async Commands Return `RedisFuture`

Lettuce's `RedisFuture` integrates with `CompletionStage` per library APIs. Unlike a Redis Stream feed, it represents completion of a **single command**.

### 17.2. Reactive Commands Build Subscription Pipelines

`reactive.get(key)` returns a Reactor-compatible publisher. Compose it in the pipeline and let the framework subscribe—never call `.block()` inside a reactive handler.

### 17.3. Connection Thread Safety and Blocking

Some Lettuce connection interfaces support concurrent use, yet always read documentation regarding thread safety, blocking commands, transactions, and pub/sub. **A shared connection does not mean every command or pipeline can safely share that same connection in all scenarios.**

### 17.4. Redis Is Often Server-Side Bottlenecked

A slow Lua script or hot key stalls callers whether they use sync, async, or reactive. Never "fix" server-side contention by piling 10,000 more in-flight commands onto Redis.

---

## 18. A REST API Using Spring MVC with a Synchronous Driver

Traditional request/response path:

~~~java
@RestController
@RequestMapping("/customers")
public final class CustomerController {

    private final CustomerRepositorySync repository;

    public CustomerController(
            CustomerRepositorySync repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public ResponseEntity<Customer> find(
            @PathVariable String id) {

        Customer customer = repository.findById(id);

        if (customer == null) {
            return ResponseEntity.notFound().build();
        }

        return ResponseEntity.ok(customer);
    }
}
~~~

`Customer` and `CustomerRepositorySync` are abstract illustrative types; Spring MVC imports are omitted to focus on API style.

### 18.1. Why Is This Still a Reasonable Choice?

For moderate-traffic services whose teams know Spring MVC, with clear consistency/transaction needs and stable sync drivers, this is straightforward to test and operate.

### 18.2. Bounds Still Required

- HTTP executor threads or virtual-thread mode.
- Connection pool sizing.
- Max in-flight DB calls.
- Query timeouts and deadlines.
- Bounded queues.
- Retries and idempotency.
- Never run full-table scans on latency-sensitive requests.

### 18.3. One Request Is Not Always One Query

`findById()` may trigger secondary lookups, cache misses, or multiple read models. Measure actual DB call counts, not just HTTP request counts.

---

## 19. Spring WebFlux with a Reactive Repository

An appropriate controller when the repository truly provides a reactive API:

~~~java
@RestController
@RequestMapping("/customers")
public final class ReactiveCustomerController {

    private final CustomerRepositoryReactive repository;

    public ReactiveCustomerController(
            CustomerRepositoryReactive repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<Customer>> find(
            @PathVariable String id) {

        return repository.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(
                ResponseEntity.notFound().build()
            );
    }
}
~~~

### 19.1. Never Call `.subscribe()` Inside the Handler

WebFlux subscribes at the boundary. Services return `Mono` or `Flux` so callers compose cleanly and propagate errors and cancellation.

### 19.2. Never Call `.block()` to Revert to Sync

Wrong:

~~~java
@GetMapping("/{id}")
public Customer find(@PathVariable String id) {
    return repository.findById(id).block();
}
~~~

In an event-loop model, `.block()` throws runtime errors or stalls throughput. If code must block, choose a fitting boundary architecture or isolate it on a bounded scheduler.

### 19.3. Never Pass Transaction Context via `ThreadLocal`

Reactive transaction contexts travel via reactive context/protocol hooks rather than blocking transaction managers' `ThreadLocal`s. For Spring reactive transactions, use `ReactiveTransactionManager`, `TransactionalOperator`, or annotations supported by your exact module and version.

### 19.4. `Flux` Does Not Automatically Guarantee Browser Streaming

HTTP servers may buffer or serialize responses; network backpressure and content types matter. For true streaming responses, pick appropriate media types and streaming serialization rather than collecting everything upfront.

---

## 20. What If Only a Sync Driver Exists in a WebFlux App?

A transitional approach isolates blocking work onto a bounded scheduler:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<Customer> findCustomer(String id) {
    return Mono.fromCallable(
            () -> blockingRepository.findById(id)
        )
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

### 20.1. Exact Meaning

- Reactor schedules execution of the callable onto a scheduler designed for bounded blocking work per configuration.
- The worker thread still blocks on the DB call.
- It does not convert a blocking JDBC/NoSQL driver into native non-blocking I/O.
- Active task counts and scheduler queues still require capacity management.
- Transaction contexts and thread affinity must be evaluated separately.

### 20.2. When Should You Use This?

When integrating a blocking library into a reactive pipeline at a small boundary with predictable concurrency and clear budgets.

### 20.3. When Should You Switch Drivers?

If most requests hit the database under high concurrency and non-blocking I/O is an architectural requirement, a native reactive driver fits better. Benchmark the full workload and verify feature parity before migrating.

### 20.4. Do Not Offload CPU-Heavy Work to `boundedElastic` Out of Convenience

CPU-bound workloads belong on a CPU-sized scheduler. Blocking I/O and CPU-bound tasks need distinct thread pools.

---

## 21. Java Virtual Threads: Still Sync, Without One Platform Thread Per Request

Java 21 introduces virtual threads. Familiar blocking code can run on virtual threads:

~~~java
import java.util.concurrent.Executors;

public final class VirtualThreadDemo {

    public static void main(String[] args) throws Exception {
        try (var executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            var future = executor.submit(
                () -> blockingRepositoryCall("cus-42")
            );

            System.out.println(future.get());
        }
    }

    static String blockingRepositoryCall(String id) {
        // Use a real synchronous NoSQL driver here.
        return "customer:" + id;
    }
}
~~~

### 21.1. What Improves?

When waiting on virtual-thread-friendly I/O, the scheduler unmounts the virtual thread from its carrier platform thread—greatly reducing platform-thread consumption for large numbers of concurrent blocking tasks.

### 21.2. What Does Not Improve?

- The database does not gain extra disk IOPS.
- Hot partitions do not split automatically.
- Driver connection pools do not grow automatically.
- Network quotas do not increase automatically.
- Unindexed queries remain slow.
- Retry storms still amplify load.

### 21.3. Never Use "One Virtual Thread Per Request" as a Rate Limiter

Virtual threads being lightweight **does not mean** they consume zero memory or downstream resources. Still enforce semaphores, bulkheads, and bounded admission.

### 21.4. Pinning and Native/Blocking Operations

Certain native blocking calls or `synchronized` blocks across JDK/driver versions can affect scheduling and pinning. Behavior evolves across JDK releases; profile with Java Flight Recorder and benchmark on your target JDK rather than relying on outdated assumptions.

### 21.5. Virtual Threads or Reactive?

If you value linear control flow, mature sync drivers, and I/O-wait-heavy workloads, virtual threads keep code simple. If you need long-lived streams, demand/backpressure, and an end-to-end reactive pipeline from HTTP to driver, reactive APIs fit better. **Neither wins universally.**

---

## 22. Connection Pools, Sessions, and Transport Resources

Regardless of API style, drivers still manage:

- TCP/TLS connections or channels.
- Authentication and credentials.
- Server discovery and topology metadata.
- Request IDs and correlation.
- Connection pooling / multiplexing.
- Buffers.
- Server-side cursor/stream handles.
- Retries, backoff, and heartbeats.
- Timeouts.
- Metrics and tracing.

### 22.1. Pool Size Is Not a Universal Concurrency Ceiling Across Drivers

One connection may multiplex many requests; conversely, one operation may touch multiple connections in fan-out or quorum calls. Setting pool size to 50 does not prove only 50 requests execute concurrently.

### 22.2. Create Clients Once Per Lifecycle

Avoid:

~~~java
public Customer find(String id) {
    try (var client = createDatabaseClient()) {
        return query(client, id);
    }
}
~~~

inside every HTTP request when the driver client is designed to be shared and reconnecting is expensive. Use application-scoped beans and close on shutdown.

### 22.3. Reactive Cursors Are Still Resources

A slow `Flux` holds cursors and connections open. On client disconnect, trigger cancellation and cleanup per driver/framework contracts—never assume every server reclaims resources instantaneously.

### 22.4. Async Futures Also Need Lifecycle Management

Never `close()` the client immediately after calling `executeAsync()` while operations remain in flight unless the API explicitly drains them. Graceful shutdown plans must account for in-flight operations and deadlines.

---

## 23. Bound Concurrency to Avoid Self-Inflicted Database Overload

In sync APIs, thread-pool exhaustion becomes visible quickly. In async/reactive code, it is dangerously easy to fire too many concurrent calls because callers return immediately.

~~~text
10,000 incoming requests
   |
   +--> 10,000 futures created
   |
   +--> all hit the same hot partition
   |
   +--> DB throttles / times out
   |
   +--> retries multiply load
~~~

### 23.1. Three Distinct Bounds

| Bound | Unit | Purpose |
|---|---|---|
| Rate limit | Requests/s | Regulates arrival rate |
| Concurrency limit | In-flight operations | Prevents saturation |
| Bounded queue | Queued tasks | Prevents latency from turning into memory blow-up |

### 23.2. Global vs Per-Shard

NoSQL engines suffer from hot keys and hot partitions. A global service limit still lets one tenant monopolize permits. Consider:

- Global DB permits.
- Per-tenant / per-key budgets.
- Query-class bulkheads.
- Separate read vs write limits.
- Background vs foreground isolation.

### 23.3. Reactive Demand Differs from Database Concurrency

`request(1)` throttles how fast one publisher emits items, yet **does not limit** how many query publishers are subscribed concurrently. Combine `flatMap(..., concurrency)`, application admission control, and driver throttling.

### 23.4. Unbounded Queues Are a Common Trap

When DB throughput cannot keep up, unbounded queues simply hold expired requests. Rejecting early when queues fill protects goodput; not every request should "wait until it eventually succeeds."

---

## 24. Timeouts, Deadlines, and Cancellation

A single NoSQL request can involve:

- HTTP deadline.
- Connection acquisition timeout.
- Socket read/write timeout.
- Driver request timeout.
- Database server query timeout.
- Transaction timeout.
- Reactor `.timeout(...)`.
- `CompletableFuture.orTimeout(...)`.

### 24.1. Deadlines Must Flow Top-Down

~~~text
HTTP end-to-end budget: 500 ms
Authentication:           30 ms
Queue wait:               50 ms
Serialization:            10 ms
Remaining for DB + reply: 410 ms
~~~

Giving the DB driver a 5-second timeout when the HTTP request only has 410 ms left keeps the server working on already-abandoned requests.

### 24.2. `orTimeout` Does Not Cancel the Remote DB Operation

~~~java
CompletableFuture<GetItemResponse> future =
    client.getItem(request);

future.orTimeout(300, TimeUnit.MILLISECONDS);
~~~

`orTimeout` completes the `CompletableFuture` exceptionally. **Never assume the remote request stopped or the DB write definitely did not commit.** Verify SDK cancellation semantics and backend operations.

### 24.3. Reactive `.timeout` Does Not Roll Back Writes Either

~~~java
Mono<Void> save = repository.save(command)
    .timeout(Duration.ofMillis(300))
    .then();
~~~

Timeouts and cancellations stop observing the pipeline. Once the write reached the server, its outcome may be `UNKNOWN`.

### 24.4. Write Timeouts Need Idempotency

If a write commits yet the ACK is lost, retrying with a new ID creates duplicate orders, double inventory deductions, or double charges. Use stable request IDs, conditional writes/transactions, and authoritative outcome verification.

### 24.5. Server Resource Cleanup

Some drivers cancel cursors/streams on subscription cancel, while other server operations run to completion per protocol. Read exact behavior, monitor pending requests, and enforce layered timeouts.

---

## 25. Retries, Driver Retries, and Reactive Resubscription

Retries can happen at multiple layers:

~~~text
Gateway
  -> Application service
      -> HTTP/Reactive pipeline
          -> NoSQL driver retry
              -> Replica redirect/retry
~~~

If every layer retries 3 times, worst-case amplification multiplies rapidly.

### 25.1. Assign One Primary Owner for Retries

Do not let the gateway, Spring Reactor `.retryWhen`, custom future loops, and the SDK driver simultaneously replay non-idempotent writes without sharing an overall retry budget.

### 25.2. Conditional Read Retries

~~~java
Mono<Document> read = repository.findByIdReactive(id)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientReadFailure)
    );
~~~

This **illustrative snippet** assumes a helper `isTransientReadFailure`. It lacks an overall deadline/retry budget. Classify errors per driver and never retry validation or conflict failures.

### 25.3. Retrying a Publisher Means Resubscribing

Reactive `retry` typically resubscribes to the upstream source. On a cold write publisher, it **re-sends** the operation. `retry(3)` is not an exactly-once mechanism.

### 25.4. Retrying Futures Means Creating a Fresh Attempt

A failed future does not "re-run" when attaching `thenApply` or `join`. To retry an async call, invoke a supplier creating a **new attempt** carrying the same business request ID, within deadline and retry budgets.

### 25.5. Idempotent Statements Do Not Guarantee No Lost Updates

`SET key = value` may be state-idempotent in isolation, yet still faces timestamps, races with concurrent writers, consistency, TTLs, and side effects. Never label an operation idempotent based solely on HTTP verb or update syntax.

---

## 26. Bounding Async Requests with a Java `Semaphore`

A simple pattern to cap active `CompletionStage` operations:

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class AsyncGate {

    private final Semaphore permits;

    public AsyncGate(int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException(
                "maxInFlight must be positive"
            );
        }
        permits = new Semaphore(maxInFlight);
    }

    public <T> CompletionStage<T> call(
            Supplier<? extends CompletionStage<T>> operation) {

        Objects.requireNonNull(operation);

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new IllegalStateException(
                    "DB concurrency capacity exhausted"
                )
            );
        }

        try {
            CompletionStage<T> stage =
                Objects.requireNonNull(operation.get());

            return stage.whenComplete((value, error) -> {
                permits.release();
            });
        } catch (Throwable failure) {
            permits.release();
            throw failure;
        }
    }
}
~~~

### 26.1. What This Example Covers

- Never blocks a thread waiting for a permit.
- Rejects immediately when permits are exhausted.
- Releases the permit when the returned stage completes.
- Releases if the supplier throws synchronously.
- Avoids unbounded internal queues inside the gate.

### 26.2. What Production Code Must Add

- Handling `Error`s and returning typed overload exceptions.
- Metrics for rejections and active permits.
- Global budgets across application instances.
- Per-tenant / per-key fairness.
- Deadlines/timeouts on the underlying operation.
- Handling local timeout/cancellation releasing permits early while remote DB work still runs.
- Circuit breakers and retry budgets.
- Graceful shutdown.

**Crucial caveat:** if a wrapper future completes early via timeout/cancellation while the remote operation keeps running, releasing the permit immediately lets actual in-flight DB calls exceed `maxInFlight`. Bind permits to the **actual request lifecycle** where signaled by the driver, or reserve headroom in your budget.

---

## 27. Reactive Example with Bounded Fan-Out

An app needs to load 1,000 customer profiles by ID:

~~~java
import reactor.core.publisher.Flux;

public Flux<Customer> loadCustomers(
        Iterable<String> ids) {

    return Flux.fromIterable(ids)
        .flatMap(
            id -> reactiveRepository.findById(id),
            12
        );
}
~~~

### 27.1. Concurrency `12` Is Per Subscription

If 100 HTTP requests run this pipeline concurrently, total theoretical in-flight DB calls far exceed 12. Enforce service-wide and tenant-level budgets.

### 27.2. Never Use One Giant List to Bypass Pagination

If a client needs 100 pages, use API paging/cursors instead of streaming everything. Reactive streaming regulates element delivery—not missing indexes or overly broad scans.

### 27.3. Preserving Order

`flatMap` emits items as inner publishers complete, not necessarily in input ID order. When input order matters, evaluate `flatMapSequential` or `concatMap` with their respective semantics and memory costs.

### 27.4. Concurrent Reads Are Not a Transaction Snapshot

If records mutate during parallel reads, results reflect different points in time. Snapshot/transactional consistency comes from the NoSQL engine—never from using `Flux` or `Mono`.

---

## 28. Handling Large Streams: Paging, Buffering, and Memory Limits

A query returning 2 million documents averaging 2 KiB holds a logical payload of roughly:

\[
2\,000\,000\times2\text{ KiB}
\approx3.81\text{ GiB}.
\]

Collecting into `List<Document>` blows past heap limits plus Java object overhead.

### 28.1. Synchronous Streaming

Use a cursor, process batch by batch, and close resources cleanly.

### 28.2. Paginated Async

Use `AsyncResultSet.fetchNextPage()` or the equivalent paginator, **bound concurrent pages/items**, and checkpoint long jobs.

### 28.3. Reactive Streams

Use `Flux`/`Publisher` with demand, `limitRate`/batching where appropriate, and incremental processing. Calling `collectList()` still causes memory blow-up.

### 28.4. Some Queries Do Not Belong in Interactive APIs

Exporting millions of records belongs in async jobs with durable checkpoints, object storage, and access controls—never keep an HTTP request holding a cursor open for 30 minutes simply because the driver is reactive.

### 28.5. Cross-System Backpressure

When streaming from NoSQL into Kafka or an external API, backpressure works end-to-end only when producer, buffers, consumer, and transport are all bounded. An infinitely slow sink always forces a backlog somewhere.

---

## 29. Transactions and Sessions: Check Feature Parity

Transaction semantics depend on the database and driver API.

### 29.1. MongoDB

Provides sync `ClientSession` and reactive session/transaction APIs depending on driver family. Reactive transactions must propagate session/context properly across the pipeline; never expect a blocking session inside a reactive chain to work cleanly.

### 29.2. Cassandra

Regular writes, batches, and LWTs have distinct scopes and semantics. `executeReactive` does not turn a group of CQL statements into a cross-partition ACID transaction. Inspect consistency and isolation rules separately.

### 29.3. DynamoDB

`TransactWriteItems` carries DynamoDB-specific scope and item limits. `DynamoDbAsyncClient.transactWriteItems(...)` returns a future, yet async execution does not alter the service's atomicity guarantees.

### 29.4. Redis

`MULTI`/`EXEC`, Lua scripts, and command blocks carry specific semantics. Never interleave transaction state on a shared connection just because async/reactive APIs let you pipeline commands fast.

### 29.5. Cross-Service Transactions

No Java API style creates a single transaction spanning NoSQL, a message broker, and a payment provider. Use outboxes, idempotency, sagas/compensation, and reconciliation.

---

## 30. Query Consistency Does Not Depend on `Mono` or `Future`

Comparison table:

| Question | What determines it |
|---|---|
| Does a read see a just-ACKed write? | Read/write consistency, session tokens, routing |
| Does a write survive failover? | Durability, write concern, replication protocol |
| Is a conditional update atomic? | Database operation / transaction scope |
| How far can two replicas lag? | Replication/repair and workload |
| Does the client get a direct value or future? | Sync/async API |
| Can the client pull batches incrementally? | Cursor/publisher/paging API |
| How many DB calls are in flight? | Admission control, concurrency caps, driver pool |

**The same CQL `LOCAL_QUORUM` query run via sync vs async is governed by Cassandra's consistency contract**, not Java's return type.

---

## 31. Cancellation and In-Flight Writes

Suppose:

~~~text
T0: API receives POST /orders.
T1: Reactive pipeline sends conditional write.
T2: NoSQL commits.
T3: HTTP client disconnects.
T4: Publisher receives cancel or timeout.
~~~

Never conclude:

~~~text
Reactive cancel => Database rolled back.
~~~

### 31.1. Maintain an `UNKNOWN` State

When the client receives no ACK and cannot verify, treat the outcome as `UNKNOWN` until verified against authoritative state or an idempotency ledger.

### 31.2. Resend with the Same Request ID

On retry, preserve the same `orderId`/`idempotencyKey`. Use `insert-if-absent`, conditional updates, or engine transactions so duplicate business effects never occur.

### 31.3. Never Send Emails Inside `doOnNext` Before Commit Evidence

`doOnNext` may fire on intermediate emissions before the full workflow commits. Trigger external side effects only past commit boundaries or via outbox/idempotency.

### 31.4. `doFinally` Is Only a Local Lifecycle Hook

~~~java
pipeline.doFinally(signal -> recordTermination(signal));
~~~

It handles local cleanup/telemetry on complete/error/cancel; it cannot roll back an already-committed remote write.

---

## 32. Error Handling and Exception Propagation Compared

| Scenario | Sync | Async | Reactive |
|---|---|---|---|
| Database returns error | Throws exception on call | Stage completes exceptionally | `onError` |
| Caller-side timeout | Exception/timeout | Future timeout/error | Terminal error/cancel per operator |
| Query finds nothing | `null`/empty `Optional` per API | Future of `null`/`Optional` | Empty publisher/`Mono` per API |
| Multiple rows | Iterator/cursor | Async pages/stages | Publisher/`Flux` |
| Cleanup | `try/finally`, `try-with-resources` | `whenComplete`/lifecycle | `doFinally`, `usingWhen` per resource |
| Retries | Controlled loop/policy | Supplier creates fresh attempts | Resubscribe via retry operator |
| Cancellation | Interrupt / driver-specific | Future cancel / driver-specific | Subscription cancel / driver-specific |
| Direct return to caller | `T` | `CompletionStage<T>` | `Publisher<T>`/`Mono<T>` |

### 32.1. `CompletionException` and `ExecutionException`

Calling `.join()`/`.get()` wraps causes in wrapper exceptions. Never lose the underlying cause when classifying driver errors—distinguish transient errors, conflicts, validation errors, and unknown commit outcomes accurately.

### 32.2. Reactive `onErrorResume` Must Classify Errors

~~~java
Mono<Customer> result =
    repository.findByIdReactive(id)
        .onErrorResume(
            TemporaryReadException.class,
            error -> loadFromSafeCache(id)
        );
~~~

Fall back only for permitted error classes and safe data sources. Never turn authorization errors into anonymous data or write timeouts into fake successes.

### 32.3. Empty vs Error

`Mono.empty()` signals "record not found"; `Mono.error()` signals a failure. Using `.defaultIfEmpty(...)` to mask timeouts corrupts the contract. Keep typed not-found distinct from transport errors.

---

## 33. Monitoring Tailored to Each API Style

### 33.1. Sync

- Active request threads.
- Thread pool queue depth and queue wait.
- Connection acquisition wait.
- Driver request latency.
- Server read/write latency.
- Timeouts and interrupted requests.

### 33.2. Async

- In-flight stages and underlying requests.
- Completion latency.
- Callback executor queue depth.
- Driver event-loop saturation.
- Number of retained futures.
- Cancellations, timeouts, and unreconciled writes.
- Unobserved exceptions.

### 33.3. Reactive

- Active subscriptions count.
- Demand, prefetch, and buffer occupancy.
- Started vs completed requests.
- Cancel/error/complete rates.
- Stream lifetimes.
- `flatMap` concurrency.
- Event-loop blocking and slow callbacks.
- Backpressure overflows.
- Cursor/server resource age.

### 33.4. Backend Metrics Needed Across All Styles

- Queries per shard/partition.
- Network I/O and connection pools.
- Database CPU, memory, and disk IOPS.
- Replica lag and compaction.
- p95/p99 and timeout rates.
- Retries per logical request.
- Throttling and rejected capacity.
- Correctness and invariant violations.

### 33.5. Separate Offered Load from Goodput

An async driver may issue 20,000 attempts/s while only 5,000 logical requests/s actually succeed due to retries. Never judge an architecture by attempted throughput alone.

---

## 34. Choosing a Model by Workload

| Workload | Sync | Async | Reactive | Suggested choice |
|---|---|---|---|---|
| Small CLI tool | Great fit | Unneeded complexity | Usually unnecessary | Sync |
| Moderate Spring MVC CRUD | Good fit | Useful for fan-out | If stack is already reactive | Measure first |
| High-concurrency I/O API | Platform threads can be costly | Fits native async | Fits if end-to-end | Async/reactive/virtual threads |
| Single-item point lookup | Simple | One future | One `Mono` | Match codebase |
| Multi-million-row paginated query | Cursor loop | Async pagination | Demand streaming | Match lifecycle/backpressure |
| Change streams / CDC | Blocking cursor per API | Callback/async streams | Publisher is often natural | Stream-focused |
| Background batch | Sync with bounded workers | Bounded futures | `Flux` with concurrency cap | All three viable |
| Sequential business transaction | Easy to read | Complex async chaining | Context needs care | Match transaction support |
| CPU-heavy processing | Not directly tied | Offload CPU | Dedicated scheduler | Never run CPU work on I/O event loops |
| Virtual-thread HTTP service | Stylistically natural | Still usable | Not required | Bounded sync works well |

Never pick solely by requests/second. Factor in **I/O wait ratio, fan-out, query size, transaction needs, memory, deployment footprint, driver support, and team expertise**.

---

## 35. Choose by Driver Capability, Not Syntax Preference

Recommended decision flow:

~~~mermaid
flowchart TD
    A["Define workload + SLO"] --> B{"What does the driver support?"}
    B --> C["Sync"]
    B --> D["Native async"]
    B --> E["Reactive publisher"]
    C --> F{"Are in-flight load & thread model acceptable?"}
    F -->|Yes| G["Sync / virtual threads"]
    F -->|No| H["Evaluate bounded offload or switch driver"]
    D --> I["CompletionStage + bounded concurrency"]
    E --> J["Publisher + demand + bounded fan-out"]
    G --> K["Benchmark + correctness tests"]
    H --> K
    I --> K
    J --> K
~~~

### 35.1. Different Drivers in One Application Can Use Different Styles

One service might use the sync MongoDB driver for an admin CLI, the async DynamoDB SDK for its API, and the reactive MongoDB driver for streaming. Still avoid duplicate clients, conflicting transitive versions, and splitting one transaction across two driver families lacking shared context.

### 35.2. Metrics That Must Be Measured

- End-to-end p95/p99.
- Logical goodput (requests/s).
- Memory/GC.
- CPU/threads.
- Connections.
- Database QPS and throttling.
- Error and retry rates.
- Failover recovery.
- Developer complexity and testability.

### 35.3. Avoid Overly Thin "Universal NoSQL Repository" Abstractions

Forcing `Flux<T>` over Redis `GET`, MongoDB transactions, DynamoDB paginators, and Cassandra LWT without surfacing each engine's consistency, transaction, and ordering semantics hides risk. Standardize at **business boundaries** while keeping critical engine knobs transparent.

---

## 36. Migrating from Sync to Async: One Boundary at a Time

Roadmap:

1. Baseline current state: thread/connection waits, p99, throughput.
2. Pick one representative I/O-bound endpoint.
3. Verify feature parity in the native async API.
4. Separate the repository interface for async results.
5. Refactor service composition from call–wait to `thenCompose`/`thenCombine`.
6. Bound in-flight operations.
7. Wire end-to-end deadline propagation.
8. Classify errors and retries per idempotency contracts.
9. Add failure/timeout/cancellation tests.
10. Benchmark with identical data, queries, and consistency settings.
11. Canary with a clear rollback plan.
12. Expand only when measured gains outweigh complexity.

### 36.1. Never Change Only the Return Type

Wrong:

~~~java
CompletionStage<Customer> findAsync(String id) {
    return CompletableFuture.completedFuture(
        syncRepository.findById(id)
    );
}
~~~

This queries the database **synchronously before** returning an already-completed future, so the caller still blocks on I/O. It is not asynchronous execution.

### 36.2. Native Async Is More Than Changing Method Signatures

Review:

- Transaction/session context.
- Exception unwrapping.
- Resource lifecycles.
- Callback execution threads.
- Connection pools.
- Paging.
- Retry strategies.
- Concurrency/race tests.

### 36.3. Avoid All-or-Nothing Rewrites

Keep stable endpoints synchronous, starting with high-I/O-wait or streaming paths. Migrating boundary by boundary lowers risk and makes gains measurable.

---

## 37. Migrating from Async to Reactive: Watch Stream Semantics

`CompletionStage<List<T>>` differs from `Publisher<T>`:

~~~text
CompletionStage<List<Row>>:
  One completion delivering the entire List.

Flux<Row>:
  Multiple onNext signals driven by subscription and demand.
~~~

### 37.1. When Reactive Adds Clear Value

- Reading large cursors/streams.
- Continuous source → transform → sink pipelines.
- Explicit demand and backpressure.
- HTTP streaming endpoints.
- Integrating into existing reactive pipelines.

### 37.2. When It Is Only a Single-Item `Mono<T>`

Differences from `CompletionStage<T>` lie mainly in **composition, context, and lifecycle** rather than huge throughput jumps. Benchmark first.

### 37.3. Observable Contract Changes

When a method switches from future to `Publisher`:

- Callers must subscribe.
- Sources may be lazy.
- Each subscription can re-run the operation.
- Cancellation follows the subscription.
- Errors are terminal signals.
- Context propagation differs.
- Resource cleanup follows the reactive lifecycle.

Do not slap `Mono.fromFuture` on everything and assume identical semantics; consider **eager future creation vs lazy publisher creation**.

### 37.4. `Mono.fromFuture` Is a Useful Adapter—With Caveats

~~~java
Mono<GetItemResponse> mono =
    Mono.fromFuture(
        dynamoAsyncClient.getItem(request)
    );
~~~

Here `getItem(request)` is invoked before `Mono` is created, starting the DB call **eagerly**. To defer execution until subscription, pass a supplier form per your Reactor API version—especially critical for retries and resubscriptions.

---

## 38. Unit Testing Sync, Async, and Reactive Semantics

### 38.1. Sync Test

~~~java
@Test
void readsExistingCustomer() {
    Customer customer =
        syncRepository.findById("cus-42");

    assertEquals("cus-42", customer.id());
}
~~~

### 38.2. Async Test

~~~java
@Test
void asyncReadCompletesWithCustomer() {
    Customer customer = asyncRepository
        .findByIdAsync("cus-42")
        .toCompletableFuture()
        .orTimeout(1, TimeUnit.SECONDS)
        .join();

    assertEquals("cus-42", customer.id());
}
~~~

Blocking at the **test boundary** with a timeout is intentional. Never copy `.join()` mechanically into service handlers.

### 38.3. Reactive Test with `StepVerifier`

~~~java
@Test
void reactiveReadEmitsOneCustomer() {
    StepVerifier.create(
            reactiveRepository.findById("cus-42")
        )
        .assertNext(customer ->
            assertEquals("cus-42", customer.id())
        )
        .verifyComplete();
}
~~~

`StepVerifier` belongs to `reactor-test`. Wire appropriate test dependencies and imports alongside injected or fake repositories.

### 38.4. Testing `Mono.empty()`

When a lookup finds no record:

~~~java
StepVerifier.create(
        reactiveRepository.findById("missing")
    )
    .verifyComplete();
~~~

Ensure valid empty results stay distinct from network or authorization failures.

### 38.5. Testing Subscription Counts

For cold publishers, assert that one business request triggers the exact expected number of attempts. Subscribing inside a service while the controller also subscribes causes double writes.

---

## 39. Testing Backpressure, Cancellation, and Thread Blocking

An advanced test suite should include:

| Test | Scenario | Expected oracle |
|---|---|---|
| B01 | Subscriber requests 1 item | Never emits above granted demand per protocol |
| B02 | Slow subscriber | Buffers stay within policy |
| B03 | `flatMap` concurrency = 8 | At most 8 concurrent inner subscriptions per pipeline |
| B04 | 50 concurrent pipelines | Cluster-wide concurrency budget respected |
| B05 | Client cancels before subscribe | Cold operation never executes unexpectedly |
| B06 | Client cancels mid-stream read | Cursor cleans up per driver contract |
| B07 | Client cancels after write sent | Never assumes definite rollback; outcome handled |
| B08 | Subscribing twice to a write | Idempotency/deduplication holds |
| B09 | Callback runs CPU-heavy work | I/O event loop remains unblocked |
| B10 | Future callback throws | Stage completes exceptionally |
| B11 | Driver timeout followed by retry | Retry budget and same request ID preserved |
| B12 | Query returns millions of rows | Never buffers unboundedly on the heap |
| B13 | Publisher errors mid-stream | Partial-result contract behaves cleanly |
| B14 | Quorum timeout / failover | Consistency and outcome semantics preserved |
| B15 | Application shutdown | In-flight policies and resource cleanup succeed |

### 39.1. BlockHound or Equivalent Tools

Tools detecting blocking calls on non-blocking threads help in compatible setups. Check JDK/reactive runtime compatibility and never treat one tool pass as proof all I/O is non-blocking.

### 39.2. Virtual Time for Backoff Tests

Reactor Test virtual-time utilities verify scheduler-driven sequences without real I/O. Never use virtual time to claim a real DB driver completed network I/O within an exact millisecond count.

### 39.3. Test Real Data in Staging

Integration tests must cover query paths, indexes, page sizes, and failover against the real engine. In-memory mock publishers cannot replicate connection pools, cursor timeouts, or server cancellation.

---

## 40. Fair Benchmarking Across All Three Models

A flawed benchmark can make reactive look "10x faster" simply because:

- Sync ran 1 worker while reactive ran 200 concurrent calls.
- Sync used strong read concern while reactive used eventual reads.
- The reactive query had an index while sync lacked one.
- One side kept connections warm while the other recreated clients.
- One side materialized all rows while the other fetched 10.
- One side retried aggressively while the other did not.
- One measured full client latency while the other measured time-to-first-element.

### 40.1. Standardize the Experiment

Hold constant:

1. Dataset, indexes, and partition distribution.
2. Query semantics and consistency/durability options.
3. Cluster topology, network, and availability zones.
4. Pre-warmed connection pools.
5. Offered load and request mix.
6. Deadlines and retry policies.
7. Number of app instances.
8. Batch and page sizes.
9. CPU and memory limits.
10. Metrics and success definitions.

### 40.2. Measure Three Latency Tiers

- **Time to first result.**
- **Time to last result / full completion.**
- **End-to-end response latency** for a logical user request.

Reactive streaming may emit the first row early while total stream duration is longer; never cite time-to-first-row to claim the whole report finishes faster.

### 40.3. Useful Throughput (Goodput)

If A drives 8,000 DB attempts/s with 3,000 retries of timed-out calls while B drives 6,000 attempts/s with 5,500 logical successes, B achieves superior goodput.

### 40.4. P99 and Tail Latency Under Degradation

Benchmark under:

- Hot partitions.
- Compaction.
- Replica lag.
- Network jitter.
- Failover.
- Throttling.
- Slow subscribers.

Healthy-state benchmarks alone never prove resilience under failure.

---

## 41. Scenario 1: Choosing an API for a Small CRUD Backend

Problem:

~~~text
Spring MVC service
300 requests/s
1-2 point lookups per request
Database p99 = 20 ms
Team knows blocking Java well
No long-lived streams
~~~

**Sensible choice:** start with the synchronous driver, connection pooling, deadlines, indexes, and concurrency limits; enable virtual threads if the JDK/runtime fits and measurements confirm gains.

No need to rewrite into Reactor merely because MongoDB offers a reactive client.

Things to test:

- End-to-end p99.
- Thread counts and connection waits.
- Query/index usage.
- Failure behavior and retries.
- Behavior when one replica slows down.

---

## 42. Scenario 2: Thousands of I/O Calls Across Many Keys

Problem:

~~~text
API receives a batch of 500 IDs.
10 application instances.
Some keys are very hot.
Backend offers an async API.
~~~

Never fire `500 × 10 = 5,000` concurrent requests on every burst without bounds.

Design:

- Use batch/chunk APIs where supported.
- Enforce semaphores / total in-flight caps.
- Apply per-key / per-tenant limits.
- Propagate deadlines.
- Compose `CompletionStage`s without blocking.
- Retry only classified failures.
- Define explicit partial-result semantics.
- Track attempted vs successful logical lookups.

If results must stream incrementally with strict backpressure, reactive fits better; otherwise native async futures with bounded batching work cleanly.

---

## 43. Scenario 3: CDC / Change Streams and a Slow Downstream

Pipeline:

~~~text
MongoDB change stream / NoSQL CDC
        |
        v
Java transformer
        |
        v
Search index / Kafka / analytics
~~~

If downstream handles 1,000 events/s while upstream emits 5,000/s:

- Local bounded queues fill rapidly.
- Reactive backpressure regulates stages supporting demand.
- Broker/CDC log retention must be sized for lag.
- Snapshot, replay, and checkpoint contracts must be clear.
- Consumers must be idempotent per event ID.
- Never call `.collectList()` on an unbounded stream.
- On restarts, distinguish duplicate vs missed events.
- If log retention expires, rebootstrap/rebuild per protocol.

**Reactive APIs model streams cleanly**, yet do not magically add search-index capacity or infinite backlog storage.

---

## 44. Scenario 4: Critical Writes During Failover

Problem:

~~~text
POST /reserve-seat
Leader/primary switches mid-DB write.
HTTP client times out.
Client retries.
~~~

Safe implementation:

1. Preserve `reservationId`/`idempotencyKey`.
2. Use conditional updates, CAS, or engine transactions.
3. Never treat timeouts as uncommitted.
4. Verify outcomes from the authoritative store.
5. Bound retries with backoff and jitter.
6. Never send payments or emails from intermediate publisher emissions.
7. Use an outbox for downstream events when needed.
8. Monitor `UNKNOWN` requests awaiting reconciliation.

This holds **equally for sync, async, and reactive**. Java API style never replaces business correctness.

---

## 45. Scenario 5: Integrating a Sync Library into a Reactive App

A third-party library offers only synchronous Redis operations or synchronous filesystem calls, and a WebFlux app must call it.

Approach:

- Isolate onto a bounded scheduler/executor.
- Enforce realistic deadlines and timeouts inside the library.
- Cap concurrency.
- Never block Netty event-loop threads.
- Propagate context, transactions, and tenant identity carefully.
- Monitor queued task counts.
- Migrate to a native async/reactive library if volume grows.

Document clearly in an ADR that this is **blocking offload**, not end-to-end native reactive.

---

## 46. Exercise 1: Classify the Code Snippets

For each snippet, classify as caller-blocking, native async, or reactive, and note risks.

~~~java
// A
var doc = syncCollection.find(eq("_id", id)).first();

// B
var future = asyncClient.getItem(request);

// C
var doc = asyncClient.getItem(request).join();

// D
var stage = CompletableFuture.supplyAsync(
    () -> syncRepository.load(id)
);

// E
var mono = Mono.from(reactiveCollection.find(eq("_id", id)).first());

// F
var value = reactiveRepository.findById(id).block();

// G
var flux = Flux.from(ids)
    .flatMap(reactiveRepository::findById, 8);

// H
reactiveRepository.save(command).subscribe();
return Mono.empty();
~~~

Hints:

- A: sync/blocking.
- B: async; caller does not block.
- C: caller-blocking.
- D: blocking offload, not native async DB I/O.
- E: reactive adapter.
- F: blocking boundary; dangerous on an event loop.
- G: reactive fan-out locally bounded at 8.
- H: fire-and-forget lifecycle bug losing errors and commit evidence.

---

## 47. Exercise 2: Compute In-Flight Load via Little's Law

Given a steady-state service:

~~~text
Throughput: 1,200 requests/s
Mean DB execution latency: 25 ms
~~~

1. What is the average number of in-flight DB operations?
2. If latency rises to 200 ms while throughput stays 1,200/s, what is average in-flight?
3. Is a 50-connection pool enough if the driver does not multiplex?
4. If sustainable DB throughput simultaneously drops to 800/s, why can't steady-state Little's Law promise the system keeps up?
5. Under async/reactive, does raising max in-flight from 50 to 500 guarantee higher throughput?
6. Which queue wait, throttling, and retry metrics should you monitor?

Hints:

\[
L=1200\times0.025=30
\]

and if steady-state throughput held at that rate:

\[
L=1200\times0.2=240.
\]

You cannot infer p99 from the mean.

---

## 48. Exercise 3: Rewrite Async Composition

Initial code:

~~~java
Customer customer = repository.findById(id);
Preferences prefs = preferencesRepo.findByCustomerId(id);
Orders orders = ordersRepo.findRecentByCustomerId(id);

return new CustomerDashboard(customer, prefs, orders);
~~~

Requirements:

1. Rewrite using `CompletionStage` without calling `.get()`/`.join()` in the service.
2. Run the three calls in parallel if independent and consistency permits.
3. Use `thenCombine` or `allOf` with clear error handling.
4. Bound overall request concurrency.
5. Propagate deadlines.
6. If preferences fail and fallback is permitted, handle that branch separately.
7. If customer does not exist, never return a successful dashboard mixing tenant data.
8. Add failover and timeout tests.

---

## 49. Exercise 4: Streaming 1 Million Documents

An admin API exports 1 million documents from MongoDB:

~~~text
Each document ~ 4 KiB
JVM heap 2 GiB
Network destination slower than DB source
~~~

Compare:

- Sync cursor.
- Async pagination where supported by the driver API.
- Reactive `Flux` driven by downstream demand.
- Collecting into `List<Document>`.
- Batch checkpoints.
- Cursor TTL and cancellation.
- Tenant filtering and auditing.
- Async export job vs HTTP streaming.

Estimate approximate logical payload size:

\[
1\,000\,000\times4\text{ KiB}
\approx3.81\text{ GiB}.
\]

Excluding Java object overhead, buffering everything into a 2 GiB heap is hazardous.

---

## 50. Exercise 5: Protecting Reactive Writes Against Duplicate Subscriptions

Given:

~~~java
Mono<InsertOneResult> save =
    Mono.from(collection.insertOne(doc));

save.subscribe();
save.subscribe();
~~~

1. With a cold publisher, what can happen?
2. If `_id` is generated fresh per attempt, what is the risk?
3. If `_id` is stable and unique, how should a duplicate-key exception be interpreted?
4. Should `.cache()` alone guard a payment?
5. How do request IDs and an idempotency ledger help?
6. If a timeout occurs after commit before ACK, what outcome should be returned?
7. How do you fix a WebFlux handler so it never calls `.subscribe()` casually?

---

## 51. Exercise 6: Driver Capability Matrix

Build your own table for the **exact library versions you use**:

- MongoDB Java Driver.
- Apache Cassandra Java Driver.
- AWS SDK v2 DynamoDB.
- Lettuce.
- Redis Jedis if used by your project.

For each driver, fill in:

~~~text
Supported JDK:
Sync API:
Async API:
Reactive API:
Future/Publisher types:
Paging/streaming:
Transactions:
Consistency/write concern:
Cancellation:
Retries:
Connection pooling:
Metrics/tracing:
Known limitations:
~~~

Never extrapolate from one library's API to another, and never cite old blog posts as proof for current releases.

---

## 52. Exercise 7: Staging Overload Testing

Scenario:

~~~text
5 application instances
Each receives 300 req/s
DB p99 increases from 30 ms to 900 ms
Gateway retries 2 attempts
Driver retries 3 attempts
One hot partition receives 40% operations
~~~

Design:

1. Bounded global concurrency.
2. Per-hot-partition budgets.
3. Retry ownership and attempt budgets.
4. Backoff and jitter.
5. Separating reads from non-idempotent writes.
6. Sync thread-pool, async callback, and reactive subscription metrics.
7. HTTP 429/503 responses on admission rejection.
8. Cancellation handling for unknown write outcomes.
9. Gradual traffic recovery.
10. Comparing all three API styles under identical consistency/read/write options.

Never inject destructive faults into production outside approved procedures.

---

## 53. Exercise 8: Spot the Transaction Context Trap

A Spring WebFlux service has:

~~~java
@Transactional
public Mono<Void> confirmOrder(String orderId) {
    blockingRepository.updateOrder(orderId);
    return reactivePublisher.publishOrderEvent(orderId);
}
~~~

Tasks:

1. Identify which part blocks.
2. Which transaction manager does `@Transactional` bind to here?
3. Are the DB update and event publish atomic?
4. Can the event publish even if the DB rolls back?
5. If the client cancels the `Mono`, might the DB update have already executed?
6. Rewrite using a local transaction + outbox or recoverable workflow.
7. Use a reactive transaction manager/context when using reactive storage.
8. Test a crash after DB commit before publishing.

---

## 54. Runbook When an API Change Degrades Performance

### Step 1 — Confirm What Changed

- Which driver version and API family changed?
- Sync → async, sync → reactive, or only a framework wrapper?
- Did queries, read concern, consistency, and indexes stay identical?
- Did codecs or serialization change?
- Did pool sizing, max in-flight, or retry policies change?

### Step 2 — Locate the Bottleneck

- JVM threads or event-loop blocking?
- Executor queues or connection acquisition waits?
- Reactive buffers or prefetch?
- Server QPS/IOPS?
- Hot keys, repair, or compaction?
- Retry amplification?

### Step 3 — Shed Load Safely

Lower concurrency, batch sizes, and background jobs; enforce request deadlines and fail fast on excess load. Never create unbounded queues just to keep acceptance rates artificially high.

### Step 4 — Verify Functional Correctness

- Do queries still enforce keys and tenants?
- Are async pages fetched completely?
- Are reactive streams subscribed twice anywhere?
- Did cancellations/timeouts cause lost or duplicate writes?
- Do transaction/session contexts hold?
- Are GSI/secondary reads behaving as expected?
- Are event side effects idempotent?

### Step 5 — Recover per Plan

Roll back the driver/API if compatible with current data and active transactions, or tune limiters, pools, and deadlines. Never force schema/data rollbacks blindly.

### Step 6 — Verify SLOs

Measure end-to-end p95/p99, goodput, actual DB attempts, retry rates, memory/GC, in-flight subscriptions, and active connections once stabilized.

### Step 7 — Document Findings

Separate "unsuitable driver model" from "missing index," "undersized pool," "hot partition," or "retry storm." A misapplied async migration does not mean all async APIs are bad.

---

## 55. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Async is always non-blocking I/O." | It may be blocking offload |
| "Reactive is always faster than sync." | Depends on workload, overhead, driver, and capacity |
| "`CompletableFuture` automatically starts a background thread." | It is a completion primitive, not a thread spawner |
| "`supplyAsync(syncCall)` is a native async driver." | A worker thread still blocks on I/O |
| "`thenApply` always runs on a separate thread." | It may run on the completing thread |
| "Callbacks can block freely." | Blocking can stall I/O/event loops |
| "`.get()` and `.join()` don't block." | Both wait synchronously for completion |
| "WebFlux turns a blocking driver reactive." | Needs native reactive or bounded offload |
| "Creating a `Mono` runs the DB query." | Cold publishers are typically lazy |
| "Subscribing twice just reads a publisher cache." | Cold sources may execute twice |
| "Calling `.subscribe()` in a service is enough." | Risks detaching errors, cancellation, and lifecycle |
| "Backpressure bounds total DB requests." | It throttles emissions, not concurrent subscriptions |
| "`Flux.collectList()` fits large streams." | Buffers everything on the heap |
| "Virtual threads scale DB throughput infinitely." | DB IOPS, partitions, and pools remain finite |
| "Pool 50 means at most 50 in-flight requests." | Depends on multiplexing and driver behavior |
| "Canceling a reactive write rolls it back." | Remote writes may already have committed |
| "`orTimeout` cancels the server call." | Future timeout does not guarantee remote cancel |
| "Retrying a publisher guarantees exactly-once." | It resubscribes and re-executes |
| "Async removes the need for CAS/idempotency." | Correctness belongs to storage/business contracts |
| "Cassandra reactive turns CQL into transactions." | Consistency/transaction semantics remain unchanged |
| "DynamoDB paginator returns one item." | It emits pages |
| "Lettuce reactive and Jedis are identical." | Driver capabilities differ |
| "`Mono.empty()` means a DB error occurred." | Often represents a valid not-found |
| "Reactive transactions use JDBC `ThreadLocal`." | Reactive contexts/managers follow distinct semantics |
| "Async results automatically load all rows." | Many APIs return one page at a time |
| "Increasing fan-out lowers latency for free." | Raises DB concurrency and network load |
| "Servers need no queue limits with async drivers." | Async still builds memory and backlog |
| "Changing return types finishes migration." | Requires lifecycle, context, timeout, and test updates |
| "Time-to-first-row is full query latency." | Measure full completion |
| "Benchmarks with differing consistency are still fair." | Keep queries and consistency identical |

---

## 56. Pre-Selection Checklist for Java APIs

- [ ] Verified official sync/async/reactive support for your driver version.
- [ ] Distinguished native async from blocking offload wrappers.
- [ ] Documented exact return types (`T`, `CompletionStage`, `Publisher`).
- [ ] Understood cold vs hot publishers and subscription semantics.
- [ ] Zero `.block()`/`.join()` calls inside event loops.
- [ ] Callbacks run no blocking or CPU-heavy work on I/O threads.
- [ ] Client and session lifecycles properly managed.
- [ ] Pool sizes, multiplexing, and in-flight limits measured.
- [ ] Global, per-tenant, and per-key concurrency budgets designed.
- [ ] Queues and backpressure buffers bounded.
- [ ] Pagination, batch sizes, and total-result limits defined.
- [ ] Large streaming datasets never buffered onto the heap.
- [ ] End-to-end deadlines propagated down to the driver.
- [ ] Cancellations and timeouts never mistaken for rollbacks.
- [ ] Retry budgets, driver retries, and idempotency coordinated.
- [ ] Transactions, consistency, and write concerns match business needs.
- [ ] Context propagation for auth, tenant, and tracing verified.
- [ ] Resource cleanup verified across complete, error, and cancel.
- [ ] Dashboards track JVM threads, event loops, memory/GC, and DB metrics.
- [ ] Integration tests cover failover, throttling, large results, and duplicate subscriptions.
- [ ] Benchmarks compare identical queries, indexes, consistency, and datasets.
- [ ] Canary, rollback, and `UNKNOWN`-write reconciliation plans ready.
- [ ] Team knows how to debug errors in futures and reactive signals.

---

## 57. Summary

When connecting Java to a NoSQL system, choosing among synchronous, asynchronous, or reactive APIs must start from **actual driver capabilities** and **workload characteristics**—not from whichever framework is currently fashionable.

Core takeaways:

1. **Sync** suits linear control flow and straightforward debugging; manage thread models and concurrency.
2. **Async** frees callers at the invocation point, yet `CompletableFuture` alone does not prove native non-blocking I/O.
3. **Reactive** models streams via `Publisher`/`Subscriber` and demand; ideal for streaming when subscriptions, buffers, and cancellation are well understood.
4. **Backpressure does not replace admission or concurrency limits.** Many concurrent subscribers or a hot partition still overload the DB.
5. **Never block event loops** with `.join()`, `.get()`, or `.block()`; keep blocking offloads bounded.
6. **Virtual threads are a practical option for synchronous code**, yet add zero capacity to the database.
7. **Paging, transactions, consistency, and durability are governed by the driver and NoSQL engine**, not by returning `Mono` or `Future`.
8. **Retries, resubscriptions, and cancellations can leave writes with unknown outcomes**; stable IDs, idempotency, conditional writes, and reconciliation remain mandatory where business logic demands them.
9. **Verify resource lifecycles on complete, error, and cancel**; cursors, connections, and streams do not become leak-proof just because code is reactive.
10. **Decide with controlled measurements**: goodput, p99, memory, threads, backend capacity, overload behavior, and correctness.

**Key takeaway: "Synchronous, asynchronous, and reactive are three ways to coordinate I/O and results in Java. Choose what the driver genuinely supports and your system operates most safely; never confuse an API that does not block its caller with a database freed from load, latency, and correctness limits."**
