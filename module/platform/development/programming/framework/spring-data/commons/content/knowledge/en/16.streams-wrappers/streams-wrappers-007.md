# Distinguishing Java Stream, @Async Asynchronous Execution, and Reactive Streams

A repository can return `Stream<Order>`, `CompletableFuture<List<Order>>`, or `Flux<Order>`. All three may appear in data-reading code, yet they do not represent the same execution model.

`Stream` describes a pipeline for iterating over data. `@Async` instructs Spring to dispatch a supported call to an executor. Reactive Streams defines a multi-element exchange protocol with demand, error, and completion signals. Merely seeing the words "stream", "async", or "reactive" is not enough to conclude that a query is non-blocking, parallel, or memory-bounded.

Within the scope of Spring Data Commons, this lesson focuses on return-type contracts and repository usage. Concrete retrieval behavior also depends on modules such as Spring Data JPA, R2DBC, or MongoDB, as well as the driver and project version. You cannot arbitrarily swap return types and expect every data store to execute the same way.

After this lesson, you will be able to:

- Distinguish lazy evaluation, asynchronous execution, parallel execution, and non-blocking I/O.
- Choose a return type according to result cardinality and how the caller receives results.
- Close resources properly when a repository returns a Java `Stream`.
- Recognize that blocking queries still exist behind `@Async`.
- Explain backpressure and the limits of changing a wrapper to `Flux` or `Mono`.
- Place transactions, error handling, and load limits properly according to the execution model.

## 1. Four Questions to Separate

When reading a repository signature, ask four questions:

1. **What shape is the result?** One element, a list, a multi-element stream, or a future result?
2. **When does work begin?** At method invocation, at terminal operation, or upon subscription?
3. **Who executes the work?** The calling thread, an executor worker, or threads coordinated by the source and scheduler?
4. **When waiting on I/O, is a thread blocked?** The answer depends on the actual driver and processing chain.

The corresponding concepts are not synonyms:

| Concept | Meaning | What cannot be inferred |
|---|---|---|
| Lazy | Defers part of the work until needed | Does not guarantee running on another thread |
| Asynchronous | Caller may regain control before the work finishes | Does not guarantee non-blocking I/O |
| Parallel | Multiple pieces of work execute concurrently | Does not guarantee compatibility with database resources |
| Non-blocking I/O | Does not tie up a thread solely waiting for each I/O operation to complete | Does not guarantee the whole application has no blocking steps |
| Backpressure | Consumer can signal demand to regulate element emission | Does not replace query limits or all memory bounds |

A Java `Stream` can be lazy while still running synchronously. An `@Async` query can return a future immediately while still blocking a worker on JDBC. A `Flux` can also emit synchronously on the subscribing thread if the source has no asynchronous boundary.

## 2. High-Level Comparison of the Three Models

| Criterion | Java `Stream<T>` | `@Async` and `CompletableFuture<T>` | Reactive Streams, typically via `Flux<T>` or `Mono<T>` |
|---|---|---|---|
| Primary role | Pipeline for traversing and transforming multiple elements | Represents a completed result after work is dispatched | Protocol emitting elements by demand and lifecycle signals |
| Result shape | Multiple elements via a terminal operation | Single completion with a value or an error | `Mono`: 0 or 1; `Flux`: 0 to many elements |
| Activation mechanism | Lazy pipeline; repository may open resources before traversal | Once the proxy-intercepted call is accepted by the executor | Reactive query sources typically start upon subscription |
| Thread | Usually the calling thread for sequential streams | Configured executor worker | Determined by the source, driver, and scheduler |
| Database I/O | Can be blocking, e.g., JPA/JDBC | Still blocking on the worker | Can be non-blocking when module and driver truly support it |
| Reactive Streams backpressure | No | No | `request(n)` protocol between components |
| Resources | Must close the stream if resource-backed | Managed inside the executing task; future does not replace closing | Source infrastructure manages per subscription, completion, error, and cancellation |
| Transaction | Usually an imperative transaction wrapping consumption | Transaction must be defined on the executing worker thread | Uses a reactive transaction manager and pipeline context |
| Error reporting | Typically throws exception at call or during traversal | Future completes exceptionally; submission can also fail | `onError` signal in subscription, plus possible pipeline-assembly errors |

`CompletableFuture<List<Order>>` is a future outcome containing the entire list. It is not a sequence emitting individual `Order` items with per-element demand.

Reactive Streams is a protocol specification, while Reactor is an implementation library providing `Mono` and `Flux`. Java `Stream` belongs to a different Java API, despite sharing the word "stream".

## 3. Java Stream: A Data Traversal Pipeline, Not Automatic Thread Offloading

### 3.1. Laziness in Intermediate Operations

A typical Java pipeline:

```java
var names = users.stream()
    .filter(User::isActive)
    .map(User::getName);
```

`filter` and `map` do not traverse data merely because the pipeline was declared. A terminal operation such as `forEach`, `collect`, or `toList` triggers the corresponding consumption.

However, with a repository, do not infer that connections and queries begin only at the terminal operation. The repository call may have already created the query, opened a cursor, or prepared resources before returning the stream. Exact timing depends on the module and driver.

### 3.2. Returning Stream from a Repository Does Not Promise Row-by-Row Server Fetching

A module may use a cursor or driver streaming mechanism. The driver may also buffer data, or an unsuitable fetch configuration may load more data than expected.

Therefore:

- The `Stream<T>` type does not guarantee constant memory.
- `stream.limit(100)` is not a guarantee that the database query runs with a 100-row limit.
- `stream.filter(...)` is a Java-side filter, not automatically a query predicate.
- `stream.sorted(...)` may need to retain many elements in memory.

If filtering, ordering, and limits are known upfront, express them in the repository query when appropriate. Then use `Stream` for processing that needs to happen in the application.

### 3.3. Spring Data JPA Example with Transaction and Resource Closing

The example assumes `PurchaseOrder` is a mapped JPA entity with properties `id`, `tenantId`, and `status`. Snippets in this lesson illustrate each module independently; a JPA entity does not automatically become an R2DBC mapping just by changing the repository interface.

```java
import java.util.stream.Stream;
import org.springframework.data.repository.Repository;

public interface OrderStreamRepository
        extends Repository<PurchaseOrder, Long> {

    Stream<PurchaseOrder>
    findByTenantIdAndStatusOrderByIdAsc(
        String tenantId,
        String status
    );
}
```

Consuming inside a service invoked through a Spring proxy:

```java
import java.util.function.Consumer;
import java.util.stream.Stream;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderExportService {
    private final OrderStreamRepository repository;

    public OrderExportService(OrderStreamRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public void export(
            String tenantId,
            String status,
            Consumer<PurchaseOrder> writeRow) {

        try (Stream<PurchaseOrder> orders = repository
                .findByTenantIdAndStatusOrderByIdAsc(
                    tenantId, status)) {

            orders.forEach(writeRow);
        }
    }
}
```

Key points in the example:

- The stream is consumed while the service's transaction is active.
- `try-with-resources` invokes `close()` both on success and on failure.
- `writeRow` runs synchronously within this call scope.
- The service returns after traversal completes; this is not asynchronous.

`readOnly = true` does not mean the query is non-blocking or that the database automatically creates a snapshot under every configuration. Nor does it cap connection hold duration.

If `writeRow` performs slow work, the connection and transaction may stay open for a long time. If the persistence context retains many read entities, memory can still grow. For long jobs, evaluate fetch behavior, entity lifecycle, or switch to appropriate batch/windowed reading.

### 3.4. Do Not Return a Stream Out of a Closed Scope

The following pattern has a broken resource lifecycle:

```java
public Stream<PurchaseOrder> broken(String tenantId, String status) {
    try (Stream<PurchaseOrder> orders = repository
            .findByTenantIdAndStatusOrderByIdAsc(tenantId, status)) {
        return orders;
    }
}
```

The stream is already closed before the caller consumes it. Another error-prone pattern is returning a stream out of a transactional service and iterating over it later in a controller.

Define clearly who owns and closes the stream. Consuming within the same scope that opens the resource is usually much easier to control than passing a stream across multiple layers.

### 3.5. `parallel()` Does Not Turn JDBC into Non-Blocking I/O

`parallel()` asks Java Stream to execute the pipeline in parallel when possible. It does not replace the JDBC driver, create a reactive repository, or make `EntityManager` safe for concurrent use across threads.

Do not use parallel streams as a default way to speed up JPA streams. Splitting work must account for source splittability, transactions, resources, and thread safety of each operation.

A bounded, already-materialized set of DTOs doing independent CPU work is a different problem. Even then, measure whether gains outweigh overhead.

## 4. @Async: Offloading Work to an Executor and Returning a Future Result

### 4.1. Execution Model

With a supported async method invoked through a proxy:

```text
Calling thread
  → Spring proxy
  → submits task to executor
  → receives CompletableFuture

Executor worker
  → executes query
  → waits on I/O if driver is blocking
  → completes future with result or error
```

What changes is which thread waits. The caller does not have to stand still for the entire query, yet a worker thread may still be tied up waiting on the database.

### 4.2. Illustrative Executor Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean(name = "repositoryExecutor")
    public ThreadPoolTaskExecutor repositoryExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("repository-");
        return executor;
    }
}
```

This bean's lifecycle is managed by Spring. Pool and queue sizes are only examples; tune them according to load, query duration, connection pool size, and system limits.

A bounded queue expresses admission limits, but you still need a policy when capacity is exhausted. You cannot grow the pending request queue indefinitely and call that concurrency.

### 4.3. Async Repositories Can Still Use Blocking JPA

Suppose the JPA module in use supports async queries and the following interface projection:

```java
import java.math.BigDecimal;

public interface OrderSummaryView {
    Long getId();
    BigDecimal getTotalAmount();
}
```

Illustrative repository:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.springframework.data.repository.Repository;
import org.springframework.scheduling.annotation.Async;

public interface OrderAsyncRepository
        extends Repository<PurchaseOrder, Long> {

    @Async("repositoryExecutor")
    CompletableFuture<List<OrderSummaryView>>
    findFirst100ByTenantIdAndStatusOrderByIdAsc(
        String tenantId,
        String status
    );
}
```

The signature describes a future containing a list of at most 100 items via derived query. The limit comes from `First100`, not from `CompletableFuture`.

In this model, JPA/JDBC can still block the worker during execution. An async query is not synonymous with a reactive query. Transactions and data-fetching strategies for the method must still be configured as needed; `@Async` does not automatically add a business transaction.

### 4.4. Retrieving Results and Handling Errors

```java
CompletableFuture<List<OrderSummaryView>> future = repository
    .findFirst100ByTenantIdAndStatusOrderByIdAsc(tenantId, status);

future.whenComplete((orders, failure) -> {
    if (failure != null) {
        reportFailure(failure);
    } else {
        display(orders);
    }
});
```

`reportFailure` and `display` are application-defined actions. The callback in the example should be short; do not assume it runs on a UI thread or a dedicated executor.

Points to understand:

- `join()` or `get()` may block the calling thread if the future has not completed.
- Calling `join()` immediately after every invocation can defeat the benefit for that caller.
- Callbacks without the `Async` suffix may run on the thread completing the future, or on the registering thread if already complete.
- Query errors can complete the future exceptionally.
- Task submission failures or invalid arguments can also arise before there is a future to handle.

An error-observing handler like `whenComplete` does not convert a failed outcome into a success. If returning a fallback value, weigh its business meaning; an empty list may mean something very different from a failed query.

### 4.5. Proxy and Transaction Are Two Boundaries to Understand

In standard proxy mode, an internal call to an `@Async` method on the same object may bypass the proxy and fail to dispatch to the executor as expected. Similarly, do not evaluate async behavior by manually calling `new` on a service meant to be Spring-managed.

An imperative transaction bound to the calling thread does not automatically propagate to an async worker. If async work requires a transaction, establish the transaction inside the work executing on the worker.

A clear organization is:

```text
Bean A: @Async method receives request
    ↓ runs on worker
Bean B: @Transactional method loads and processes data
    ↓ completes inside worker
Bean A: completes future with prepared DTO/result
```

This separation also makes proxy boundaries obvious. Do not assume an entity returned via a future retains an active environment for lazy loading on arbitrary threads afterward.

### 4.6. Futures Wrapping a Stream Usually Complicate Lifecycles

`CompletableFuture<Stream<T>>` does not by itself resolve which thread and transaction own the resources, who closes the stream, or when the caller starts iterating.

A worker may complete the future and end its transaction before the caller consumes the stream. Data access would then occur after required resources are no longer valid.

If a finite result is needed, materialize DTOs inside the worker's transaction scope with bounded size. If processing large datasets, consider batches, windows, or a supported streaming mechanism with an explicit lifecycle.

## 5. Reactive Streams: Demand-Driven Element Emission Protocol

### 5.1. Core Components and Signals

The Reactive Streams protocol involves roles such as `Publisher`, `Subscriber`, and `Subscription`:

```text
Subscriber subscribes to Publisher
    ↓
onSubscribe(subscription)
    ↓
Subscriber calls request(n), with n > 0
    ↓
Publisher emits onNext(...) within granted demand
    ↓
onComplete() or onError(...)
```

The subscriber can call `request` multiple times to add demand. It can also call `cancel()` to signal that no more data is needed.

`onComplete` and `onError` are mutually exclusive terminal signals for a subscription; once terminated, no further normal data emissions occur on that subscription.

This mechanism differs from a future: a future represents a single completion, whereas a publisher can represent a sequence of multiple values regulated by demand.

### 5.2. Reactor Provides Mono and Flux

- `Mono<T>` represents the ability to emit 0 or 1 value and complete, or terminate with an error.
- `Flux<T>` represents the ability to emit 0 to many values and complete, or terminate with an error; some sources may be infinite.
- `Mono<List<T>>` is still a single emission containing the whole list, unlike `Flux<T>` which emits individual elements.
- Reactive Streams forbids `null` as a normal element; failing to find a single result is normally represented by empty completion when the method contract permits.

These types do not dictate the execution thread on their own. A `Flux.just(...)` source can emit synchronously upon subscription. Schedulers and I/O sources determine where work runs; having a publisher does not imply spawning another thread.

### 5.3. Reactive Repository Example with R2DBC

The standalone example below assumes `PurchaseOrder` is suitably mapped for R2DBC, with an R2DBC driver and connection configuration:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface OrderReactiveRepository
        extends ReactiveCrudRepository<PurchaseOrder, Long> {

    Flux<PurchaseOrder> findByTenantIdAndStatusOrderByIdAsc(
        String tenantId,
        String status
    );

    Mono<PurchaseOrder> findByTenantIdAndId(
        String tenantId,
        Long id
    );
}
```

Contract meaning:

- The first method can emit multiple orders.
- The second method can emit one order or complete empty when not found, per the single-result query contract.
- Execution and connection management are coordinated by the reactive module and driver.
- `ReactiveCrudRepository` does not turn a JPA repository into a reactive repository.

With typical reactive queries, constructing the pipeline is not the same as consuming results. Only upon subscription does the query source execute via the module's mechanism. Do not generalize this to every publisher: hot sources or pre-started work have different lifecycles.

### 5.4. Returning the Pipeline to the Layer Owning the Subscription

A simple DTO:

```java
import java.math.BigDecimal;

public record OrderView(Long id, BigDecimal totalAmount) {}
```

Building the pipeline:

```java
public Flux<OrderView> paidOrders(String tenantId) {
    return repository
        .findByTenantIdAndStatusOrderByIdAsc(tenantId, "PAID")
        .map(order -> new OrderView(
            order.getId(),
            order.getTotalAmount()
        ));
}
```

This snippet assumes `repository` is `OrderReactiveRepository` and the domain object has the corresponding getters. `map` suits synchronous, short, non-blocking transformations like DTO creation.

In a WebFlux request, the controller can return the publisher for the framework to subscribe to and coordinate signals. Usually you should not manually call `subscribe()` inside a service and return a detached result, as doing so easily disconnects processing from errors, request cancellation, and the main pipeline's transaction.

Do not add `@Async` simply to make a `Flux`-returning method reactive. Combining the two mechanisms requires a specific reason and matching support, not default habit.

### 5.5. Backpressure Is Not SQL LIMIT

A demand of `request(100)` specifies how many elements may be emitted across a protocol boundary. It does not automatically mean `LIMIT 100` was sent to the database.

Similarly, an operator like `limitRate(100)` tunes how data is requested from upstream. It does not replace derived limits, pagination, or filters at the data store.

Between application and server there may be buffers, prefetching, and batch fetching. How much demand propagates down to the driver and affects database resources depends on the implementation.

Reactive backpressure helps coordinate emission and consumption rates, but you still must choose appropriate data bounds, concurrency, and memory limits.

## 6. Changing Wrappers Does Not Change I/O Nature

### 6.1. Wrapping a JPA List in Flux

The following pattern still executes a blocking query before creating the publisher:

```java
Flux<PurchaseOrder> orders = Flux.fromIterable(
    jpaRepository.findAll()
);
```

By Java's expression evaluation order, `findAll()` must return a list to pass into `fromIterable`. By the time the publisher is created, the blocking query has already happened and the list is materialized.

Deferring the call with `defer` can shift start timing, but it does not turn a blocking driver into non-blocking. If executed on an event loop, a blocking call can still stall that thread and impact many other requests.

### 6.2. Isolating Blocking Work When Integration Is Needed

A bridge can look like this:

```java
import java.util.List;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<List<OrderView>> result = Mono
    .fromCallable(() -> blockingOrderReader.loadFirst100(
        tenantId, status
    ))
    .subscribeOn(Schedulers.boundedElastic());
```

Assume `blockingOrderReader` is a service loading a bounded list of DTOs and managing transactions and resources inside its blocking method.

This code defers calling the service until subscription and schedules that work onto a scheduler intended for blocking tasks. Even so:

- The driver is still blocking.
- The full list is still built before `Mono` emits it.
- The connection pool remains a hard limit.
- Load, queues, timeouts, and result sizes still need management.

This is a way to integrate a blocking step into a pipeline when necessary, not proof that the system performs row-by-row reactive queries.

If you subsequently convert that list into a `Flux`, downstream can receive elements one by one on demand, yet loading the entire list upstream has already happened.

### 6.3. Wrapping an Already-Computed Result in a Future Does Not Make It Async

In an imperative service:

```java
return CompletableFuture.completedFuture(loadOrders());
```

`loadOrders()` is evaluated before creating the completed future. Without another executor boundary around it, the caller still waits for loading to finish.

Conversely, inside an `@Async` method genuinely dispatched to a worker by a proxy, using `completedFuture` to return a result already computed by the worker has a different meaning. Determine where the work executes rather than looking only at the future factory method.

## 7. Transactions and Resources Across Models

### 7.1. With Stream: Enclose All Consumption

A transaction wrapping only the stream-creating call and ending before the terminal operation may fail to cover actual data reading.

Align on:

- Where the stream is opened and closed.
- The transaction scope remaining active during traversal.
- When lazy properties are accessed.
- Limits on connection hold time and entities in the persistence context.

A Java `Stream` is normally consumed only once. Do not store it like an arbitrarily re-iterable list.

### 7.2. With Async: Place Scope Inside the Worker

Do not implicitly pass an open stream, `EntityManager`, or thread-bound transaction state to another task.

Instead, pass the necessary input values to the worker, open the read/processing scope there, and return results with a clear lifecycle. For small datasets, DTOs or scalar values cross thread boundaries much more cleanly than entities requiring lazy loading.

Canceling or timing out a future does not guarantee the database query stops immediately. Distinguish caller wait timeouts, task deadlines, and source cancellation/timeout mechanisms.

### 7.3. With Reactive: Transactions Follow the Pipeline and Subscription

Reactive transactions do not assume every step runs on one fixed thread. With Reactor, transaction context can propagate via the pipeline's reactive context.

If a transaction is required, use a reactive transaction manager matching the data source and define the scope with a supported mechanism, such as `TransactionalOperator` or appropriately configured annotations.

Do not assume an imperative JPA transaction manager manages an R2DBC chain simply because both appear in one service. Nor should you expect a manual `subscribe()` launching a separate branch to automatically join the outer chain's transaction.

When a source completes, errors, or is canceled, reactive infrastructure must release resources per its protocol. Server-side cancellation and cleanup may not finish instantaneously; support depends on the driver and operation.

## 8. Errors, Cancellation, and Retries

| Scenario | Java Stream | Async with future | Reactive pipeline |
|---|---|---|---|
| Query failure | May throw on repository call or during traversal | Usually completes exceptionally if error occurs in task | Usually emits `onError` in subscription |
| Element processing failure | Terminal operation may abort with exception | Task or callback may fail | Operators can convert error into terminal signal |
| Resource cleanup | `try-with-resources` for resource-backed streams | Performed inside the task | Handled by source mechanism and subscription lifecycle |
| Consumer no longer needs results | Stop iterating and close stream | Cancellation does not by default abort in-flight I/O | Send cancel; impact on source depends on implementation |
| Retry | Must recreate source and account for prior work | May need to resubmit task, not re-read the same future | Retry may resubscribe and re-execute the source |

Retries can repeat queries and business side effects. For writes, define idempotency and retry conditions; operators or wrappers do not provide exactly-once guarantees.

A `catch` wrapping only `Flux` assembly may not catch errors occurring later during subscription. Handle them in the pipeline or the layer owning the subscription. Conversely, not every error is deferred: input validation or Java expression evaluation can still throw immediately.

Likewise, adding a handler that returns an empty list for every error blurs the distinction between "no data" and "unable to read data".

## 9. Concurrency, Memory, and Load Bounds

### 9.1. Stream Does Not Automatically Bound All Resources

Even when iterating element by element, an application may still hold them in another collection, load many associations, or use stateful buffering operators. Measure actual memory instead of inferring from the return type name.

### 9.2. An Executor Does Not Increase Database Capacity

If an executor has more workers than available database connections or database capacity, many tasks may simply block waiting on resources. Growing queues increase latency and memory holding inputs/requests.

Monitor at least active tasks, queued tasks, connection acquisition wait time, query time, and rejected tasks. Async can free the calling thread to continue other work, but it does not enable the database to execute infinite concurrent queries.

### 9.3. Reactive Can Still Buffer Heavily or Perform Blocking Work

Operations like `collectList()` hold all elements until the source completes. A `flatMap` spawning many inner tasks must be evaluated for concurrency, ordering, and resources; raising concurrency does not automatically increase useful throughput.

Do not place JPA calls, blocking file access, or long lock waits inside a `map` and consider the pipeline non-blocking simply because the outer type is `Flux`.

Backpressure works within the protocol and how components implement it. It does not replace bounded queries, avoiding unbounded collection, and managing auxiliary tasks.

## 10. Choosing a Model by Requirement

| Need | Option to consider | Conditions to maintain |
|---|---|---|
| Synchronous processing from a Stream-capable source | Java `Stream` from repository | Resource closing, proper transaction scope, inspect fetch and memory |
| Offload a bounded blocking task to a worker | `@Async` with future | Bounded executor, error handling, transaction inside task |
| Coordinate multiple finite results imperatively | Futures and corresponding combinators | Avoid accidental blocking, bound load and timeouts |
| Serve high-concurrency I/O on a reactive stack | Reactive repository with matching driver | Non-blocking chain, demand management, transactions, and resources |
| Integrate a blocking library into a reactive app | Isolated bridge on an appropriate scheduler | Still account for threads, connections, and data materialization |
| Scan large datasets with checkpoints | Batch/window or store scanning mechanism | Design resume boundaries, consistency, and replay handling |

You do not have to pick one single model for every module in an application. However, at each boundary specify the data shape, who owns resources, where work executes, and how errors propagate.

For example, a JPA system working well under an imperative model does not automatically benefit from changing every return type to `Flux`. Conversely, a reactive R2DBC application loses its benefits if it frequently calls `block()` or embeds JDBC queries directly on the event loop.

## 11. Common Misconceptions

| Claim | Accurate understanding |
|---|---|
| "Stream means async" | Java Stream describes data traversal; sequential streams typically run synchronously |
| "Lazy means the database hasn't been touched" | The repository may have acquired resources before the terminal operation begins |
| "@Async means non-blocking" | Workers can still be blocked by JDBC or other operations |
| "CompletableFuture creates a thread" | A future is a result abstraction; check where the task is dispatched and executed |
| "Flux always runs on another thread" | Sources can emit synchronously; threading depends on source and scheduler |
| "Flux from List reads the database with backpressure" | The list may already have been fully loaded beforehand |
| "request(100) is LIMIT 100" | Element emission demand differs from store query limits |
| "parallel safely speeds up JPA" | Thread safety, transactions, and resource support must be evaluated separately |
| "Cancel guarantees the query has stopped" | Requesting cancellation and stopping source work are not necessarily instantaneous |
| "Reactive needs no resource management" | Sources, subscriptions, and transactions still have lifecycles to manage |

## 12. Practice Exercises

### Exercise 1: Future Yet the Request Still Waits

A controller calls an async repository and immediately calls `join()` to get the list. Has the query become non-blocking?

**Solution hint:** No. The query may run on a worker, yet the controller thread waits on the future. A blocking driver can still hold the worker. Distinguish offloading work to another thread from how the caller receives the result.

### Exercise 2: Returning a Stream from a Transactional Service

A `@Transactional` service returns a `Stream<PurchaseOrder>`. The controller iterates the stream after the service method returns. What needs to be checked?

**Solution hint:** The transaction and required resources may have already gone out of scope. Identify who owns the stream, keep an active transaction during consumption, and ensure stream closing. Do not look only at the annotation on the stream-creating method.

### Exercise 3: Flux from JPA

A service uses `Flux.fromIterable(jpaRepository.findAll())`. Why does downstream backpressure not prove the JPA query reads row by row on demand?

**Solution hint:** The JPA call is evaluated before creating the `Flux` and has already materialized the list. Downstream can pace emissions from the list, yet upstream querying already occurred under that blocking model.

### Exercise 4: Stream with limit

An application receives a `Stream` from a repository and calls `.limit(10)`. Can we conclude the database processed exactly 10 rows?

**Solution hint:** No. That limit belongs to the Java pipeline. How many rows are queried, fetched, or buffered depends on the module and driver. If query-level limiting is needed, use the limiting mechanism supported by the repository/module and verify its behavior.

### Exercise 5: No Query Appears to Run

A method builds a pipeline from a reactive repository and discards the result, neither returning it to the framework nor subscribing to it. Why might the query not run?

**Solution hint:** Typical reactive query sources execute upon subscription. Let the appropriate layer own and consume the publisher rather than discarding the pipeline or creating detached subscriptions without lifecycle management.

### Exercise 6: Async and Lazy Loading

A worker returns an entity through a future. After the worker finishes, a callback on another thread accesses a lazy association. Should we assume the original caller's transaction protects this operation?

**Solution hint:** No. Imperative transactions do not automatically cross thread boundaries, and the entity's lifecycle may already be detached from required resources. Define a fetch plan or prepare DTOs within an appropriate read scope.

### Exercise 7: Reactive Yet Memory Still Grows

A pipeline reads many records and calls `collectList()` before writing a file. Does backpressure guarantee not holding all the data?

**Solution hint:** No. `collectList()` must accumulate the entire result before emitting the list. Design the consumption step, buffers, and data size according to real requirements.

## 13. Key Takeaways

- Java `Stream`, async tasks, and Reactive Streams address different aspects of receiving and processing data.
- Lazy, asynchronous, parallel, and non-blocking are not interchangeable terms.
- A repository `Stream` must be consumed and closed within an appropriate resource scope; it does not automatically offload work to another thread.
- `@Async` dispatches work via an executor when handled by the corresponding Spring mechanism; it does not alter a blocking driver's nature.
- A future wrapping a list is a single completed result, distinct from a publisher emitting elements by demand.
- Reactive repositories require the corresponding module and driver; swapping wrappers does not turn JPA/JDBC into non-blocking sources.
- Backpressure regulates element emission; it does not replace SQL `LIMIT`, query filters, or all memory bounds.
- Transactions, error handling, cancellation, and resources must follow the actual execution model rather than assumptions drawn from return type names.