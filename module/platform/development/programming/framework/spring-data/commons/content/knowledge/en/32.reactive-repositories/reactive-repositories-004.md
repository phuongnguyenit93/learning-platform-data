# Separating the Reactive Contract from Non-Blocking Driver I/O

A method returning `Mono<Order>` describes how the caller receives the result. It is not enough to conclude that when querying the database, the application does not hold a thread waiting on I/O. Likewise, changing `List<Order>` to `Flux<Order>` does not automatically change how the driver opens connections, sends statements, or reads data.

In the **Reactive Repositories** section of **Spring Data Commons**, three layers must be distinguished: the repository contract, pipeline execution, and the I/O capabilities of the actual module/driver. Making this distinction correctly helps you choose repositories, extend queries, and integrate shared abstractions without attributing identical capabilities to every data store.

## 1. What Does the Reactive Contract Describe?

Spring Data Commons provides reactive repository abstractions. For example, `ReactiveCrudRepository<T, ID>` describes CRUD operations using Reactor reactive types:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public interface OrderRepository
        extends ReactiveCrudRepository<Order, String> {

    Flux<Order> findByStatus(String status);
}
```

Here, `Order` is a domain type mapped according to a specific module. The derived query `findByStatus` only works when that module supports parsing and executing the corresponding query.

The return types express conventions about the result stream:

| Type | Meaning About Element Count | Does Not Guarantee by Itself |
|---|---|---|
| `Mono<T>` | Zero or one element, or terminates with an error | Internal work uses non-blocking I/O |
| `Flux<T>` | Zero, one, or many elements, or terminates with an error | Driver reads row-by-row without buffering |
| `Publisher<T>` | Contract emitting signals per Reactive Streams | Execution mechanism is an event loop or a waiting thread |

Reactive repositories let callers compose operations with `map`, `flatMap`, `switchIfEmpty`, or other operators. They help express data, error, completion, and cancellation signals under a unified model.

However, interfaces in Commons are not database drivers. A persistence module must provide the repository implementation and connect it to appropriate data access infrastructure. You cannot merely switch a JPA repository to `ReactiveCrudRepository` and assume Spring Data JPA will generate a reactive implementation.

## 2. Three Independent Questions to Answer

Whenever you encounter an API returning `Mono` or `Flux`, ask three questions:

1. **Contract:** By what protocol are results represented and composed?
2. **Execution:** When does work run, on which threads, and where do blocking operations occur?
3. **Resources:** Do the module, driver, connection pool, and I/O path genuinely support non-blocking operation?

The following example wraps a blocking call in a reactive shell:

```java
Mono<Order> result = Mono.fromCallable(() -> legacyGateway.load(id));
```

Suppose `legacyGateway.load(id)` calls synchronous JDBC. When the callable executes, the thread running it still waits for the query to finish. The publisher defers execution, but the internal I/O remains blocking.

Conversely, an R2DBC repository with a suitable driver can receive I/O results asynchronously without tying up a dedicated thread just to wait for each socket operation. Even so, a custom mapping function inside the pipeline can still call a blocking API and compromise the characteristics of the entire processing path.

An application can have reactive contracts on every signature while still containing blocking I/O across multiple layers. To draw conclusions about a processing path, you must examine all layers together.

## 3. Blocking, Asynchronous, and Non-Blocking Are Not Synonymous

### 3.1. Blocking I/O

In a blocking model, a call does not return until a result or error is ready. The calling thread is occupied while waiting for the operation.

JDBC and standard JPA access paths follow this synchronous execution model. The fact that the database management system processes the statement on another machine does not automatically make the application-side call non-blocking.

### 3.2. Asynchronous by Offloading to a Worker

You can offload a blocking task to an executor and immediately return a handle representing the result. The caller does not wait in place, yet a worker thread is still occupied while the I/O takes place.

Conceptually equivalent flow:

```text
Request-receiving thread:
    hands off work to worker
    continues serving other work

Worker:
    calls JDBC
    waits for JDBC to return
    forwards result to pipeline
```

This is a useful integration technique, but the number of tasks that can wait concurrently remains tied to the worker count, connection pool, and queue capacity.

### 3.3. Non-Blocking I/O

A proper non-blocking I/O path does not require holding a thread just to wait for each network operation to complete. The infrastructure is notified when progress occurs and resumes processing ready work.

That does not mean:

- Zero threads are used.
- No connection pool is needed.
- The database processes queries algorithmically faster.
- There are no queues or resource limits.
- All CPU work in the pipeline is automatically balanced evenly.

An unindexed query can still be slow even with a non-blocking driver. Heavy CPU computation running on an event loop can still stall many other requests.

## 4. Roles of Commons, Modules, and Drivers

```mermaid
flowchart TD
    A[Reactive controller or service] --> B[Repository contract in Commons]
    B --> C[Spring Data module implementation]
    C --> D[Client API and driver]
    D --> E[Connection protocol to data store]
    E --> F[Data store executes query]
```

Each layer has a distinct responsibility:

| Layer | Primary Responsibility | What to Check |
|---|---|---|
| Commons | Repository interfaces, metadata, and shared contracts | Return types and operation composability |
| Spring Data module | Mapping, query derivation, persistence, and repository integration | Is there a reactive implementation for this store type? |
| Driver/client | Sending commands, receiving results, managing I/O per its API | Is the access path used non-blocking? |
| Connection pool | Limiting and allocating connections | When connections run out, how does it wait, time out, and apply backpressure? |
| Data store | Statement execution, locks, transactions, and storage | What resources does the query consume, and can it block on locks? |

Examples of how to read the architecture:

- **Spring Data JPA + JDBC:** the standard persistence path is imperative and blocking.
- **Spring Data JDBC + JDBC driver:** switching to a different mapping abstraction does not turn JDBC into non-blocking I/O.
- **Spring Data R2DBC + suitable R2DBC driver:** provides a reactive relational access path; requires proper driver, pool, and transaction configuration.
- **Reactive repository of a document store:** requires using the module's reactive integration and appropriate client; the same data store may offer both imperative and reactive APIs.

Relational databases are not inherently forced into blocking access, nor are non-relational stores automatically non-blocking. The capability resides in the client/driver path being used alongside module support.

Other capabilities are not automatically uniform across both API styles either: derived queries, projections, auditing, transactions, pagination, and update styles must be verified against the specific module. Commons provides shared abstractions rather than forcing every implementation to support the exact same behavior set.

## 5. Three Ways to Wrap a Blocking API and What Each Means

Suppose `legacyGateway.load(id)` is a blocking call returning `Order`.

### 5.1. Mono.just Does Not Defer Argument Evaluation

```java
Mono<Order> order = Mono.just(legacyGateway.load(id));
```

Java must evaluate `legacyGateway.load(id)` before invoking `Mono.just(...)`. Therefore:

1. The blocking call executes immediately on the current thread.
2. Only then is the result placed into `Mono`.
3. If the call throws an exception, the error occurs before creating the publisher, contrary to what the author may expect.

Attaching `subscribeOn(...)` afterward cannot turn back time to relocate a call that already executed.

If the source returns `null`, `Mono.just(...)` is also not a valid way to represent that element. Missing data must be translated into an empty signal or an error per the application's contract.

### 5.2. fromCallable Defers Execution but Does Not Switch Threads

```java
Mono<Order> order = Mono.fromCallable(() -> legacyGateway.load(id));
```

The call is placed inside a callable, so it does not run when assembling the pipeline. When subscription triggers the callable, it can still run on the thread handling the subscription unless an appropriate scheduler boundary is set.

If that thread is an event loop serving many connections, JDBC can hold this thread while waiting, slowing down other requests as well. Lazy execution and non-blocking are two different properties.

### 5.3. fromCallable Combined with boundedElastic Acts as a Bridge

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<OrderDto> loadLegacyOrder(String id) {
    return Mono.fromCallable(() -> legacyService.loadOrderDto(id))
            .subscribeOn(Schedulers.boundedElastic());
}
```

Here, `legacyService.loadOrderDto(id)` represents an imperative unit of work. A scheduler meant for potentially blocking tasks helps isolate the call from the event loop in normal flows.

Understand the exact level of guarantee:

- A worker thread can still be blocked while waiting for the driver.
- The scheduler has resource limits; excess load must wait or be rejected per configuration.
- The connection pool still has its own limits.
- Pipeline timeout or cancellation does not guarantee an in-flight JDBC call stops immediately.
- If the callable returns `null`, `Mono.fromCallable` completes empty; handle the not-found state according to the desired contract.

If using JPA, perform the access and DTO conversion within an appropriate imperative/transactional boundary. Do not return an under-initialized entity and let lazy loading silently invoke JDBC on the event loop later.

This bridge is suitable during incremental system migration or when a library only exposes a synchronous API. It does not turn an old driver into a non-blocking driver.

## 6. subscribeOn and publishOn Cannot Fix Every Blocking Path

`subscribeOn` affects where subscription and its associated upstream source work execute. `publishOn` switches signal processing downstream of its boundary to another scheduler.

The following example still leaves the blocking call upstream of the signal-switching boundary:

```java
Mono.defer(() -> Mono.just(legacyGateway.load(id)))
        .publishOn(Schedulers.boundedElastic())
        .map(this::toDto);
```

In this example, the `defer` supplier is called upon subscription upstream of `publishOn`. The blocking call runs to construct the inner publisher before the result signal switches to another scheduler. For blocking sources, the `fromCallable(...).subscribeOn(...)` pattern clearly expresses the intent to isolate blocking work; do not rely on a scheduler-switching operator's name while overlooking where the source executes.

Conversely, attaching `subscribeOn` to a driver that already uses asynchronous I/O does not mean all network-handling threads inside the driver are moved onto that scheduler. The driver has its own execution mechanism and event loop; Reactor schedulers do not rewrite the driver's I/O internals.

When deciding on schedulers, identify the exact work segment:

| Work Segment | Appropriate Way to Reason |
|---|---|
| Blocking library call | Isolate within a bounded worker boundary |
| Small mapping, no I/O | Can run directly in the pipeline |
| Heavy CPU computation | Needs a CPU budget and suitable scheduler; do not hold the event loop long |
| Truly reactive driver | Keep the pipeline composed; avoid unnecessary scheduler boundaries |

You do not need to switch every operator to another thread. Every thread hop has overhead and does not by itself improve capacity.

## 7. A Composed Reactive Repository Pipeline

Suppose `OrderRepository` is implemented by a valid reactive module, and `Order.confirmed()` only applies in-memory domain rules and returns a new state:

```java
import reactor.core.publisher.Mono;

Mono<Order> confirm(String id) {
    return repository.findById(id)
            .switchIfEmpty(Mono.error(
                    new IllegalArgumentException("Order not found")))
            .map(Order::confirmed)
            .flatMap(repository::save);
}
```

The processing path preserves the publisher from the repository all the way to the caller. There is no `block()` call turning the result into a synchronous value mid-pipeline.

However, right signatures alone are not enough. If `Order.confirmed()` calls a synchronous SDK over the network, the pipeline still has a blocking segment inside `map`. If `save` is a custom repository fragment using JDBC internally, that fragment must be evaluated separately.

A service should generally return the publisher so the layer owning the request or task lifecycle performs the subscription. Calling `subscribe()` manually inside a service and immediately returning success can detach the write operation from the caller's error handling, cancellation, and transaction flow.

Also do not assume every publisher is always cold or that every subscription behaves identically. With typical cold data-access publishers, a new subscription can perform a new operation. Calling `block()` for an interim read and then letting the framework subscribe again can trigger two queries or two writes, depending on the publisher.

## 8. Backpressure Is Not a Certificate of Non-Blocking I/O

Reactive Streams allows the receiver to request elements via demand. That mechanism regulates element emission, but does not prove the driver is non-blocking.

An adapter could:

1. Run a blocking JDBC query.
2. Read the entire result set into a `List`.
3. Emit elements from that list according to demand.

At the final layer, element emission may be paced. Yet the query already blocked and the entire dataset may already reside in memory beforehand.

An example to read carefully:

```java
Flux<Order> orders = Flux.fromIterable(legacyRepository.findAll());
```

The `findAll()` call is still evaluated before `Flux.fromIterable` receives the collection. Even if deferred with `defer`, a blocking driver does not change its nature.

### 8.1. Application-Side Demand Differs from Data Store Reads

With reactive drivers, inspect actual capabilities regarding cursors, batching, fetching, buffering, and wire protocols. Not every `request(n)` maps to "the database only performs work for n rows".

For example:

```java
repository.findByStatus("CONFIRMED")
        .limitRate(64);
```

`limitRate(64)` adjusts requests between publisher segments. It does not automatically add `LIMIT 64` to the query, does not replace pagination, and does not guarantee the driver keeps at most 64 records in memory.

### 8.2. collectList Changes the Memory Profile

```java
Mono<java.util.List<Order>> all = repository.findAll().collectList();
```

The pipeline may still use non-blocking I/O, yet `collectList()` must accumulate elements before emitting the final `List`. For large datasets, memory pressure remains.

If business logic needs stream processing, keep the `Flux` form until an appropriate consumer. If a finite set is needed, bound it using query conditions, pagination, or chunked reading supported by the module. Do not infer that a multi-element publisher always implies constant-memory streaming.

## 9. Non-Blocking Still Needs Concurrency Control and Connection Pools

A reactive driver does not make the connection count infinite. When the pool runs out of connections, requests may wait according to pool mechanics, time out, or fail. Waiting without holding a thread still consumes memory, retains task state, and affects latency.

Example with a finite set of IDs:

```java
Flux<Order> loadOrders(java.util.List<String> ids) {
    return Flux.fromIterable(ids)
            .flatMap(repository::findById, 8);
}
```

The parameter `8` limits how many inner publishers this operator subscribes to concurrently. It is not an application-wide global limit and does not guarantee total connections stay at or below 8 when multiple other requests arrive.

Also keep in mind:

- `flatMap` does not preserve result order like sequential processing.
- One inner publisher does not necessarily map 1-to-1 to a single connection in every implementation.
- Buffering and prefetching in other layers still affect resources.
- Increasing concurrency beyond the data store's capacity can increase queuing and latency instead of throughput.

If ordering is required or only one operation should run at a time, choose an operator matching that requirement. Do not use `parallel()` or increase workers merely because a method returns `Flux`.

## 10. Transactions Must Match the Execution Model Too

In standard imperative paths, transaction resources are typically bound to a thread. In reactive paths, transactions must propagate via the execution pipeline's context rather than assuming all work stays on one thread.

With suitable reactive transaction infrastructure, you can apply `TransactionalOperator`:

```java
import org.springframework.transaction.reactive.TransactionalOperator;

Mono<Order> confirmInTransaction(
        String id,
        TransactionalOperator transaction) {

    Mono<Order> work = repository.findById(id)
            .switchIfEmpty(Mono.error(
                    new IllegalArgumentException("Order not found")))
            .map(Order::confirmed)
            .flatMap(repository::save);

    return transaction.transactional(work);
}
```

The example assumes the repository participates in the proper reactive transaction manager and resources managed by the operator. Wrapping a publisher does not create a shared transaction across arbitrary drivers or data stores invoked inside.

Inferences to avoid:

- Wrapping a JDBC call in `Mono` does not make it join a reactive transaction automatically.
- Placing an imperative transaction on a method that constructs a publisher does not prove that transaction remains active when the publisher runs later.
- Switching work to another scheduler does not automatically move thread-bound resources along with it.
- A reactive transaction does not automatically span multiple databases or an HTTP call.

If a blocking bridge must be used, keep the entire blocking unit of work and its imperative transaction inside a clearly designed boundary, such as invoking a transactional proxy directly inside the callable. Do not span an imperative persistence context across multiple reactive steps running on arbitrary threads.

## 11. Timeout, Cancellation, and Retry Must Be Understood at the Right Layer

### Timeout

A timeout operator can stop waiting for a result and emit an error downstream. That alone does not prove the server-side statement stopped. A query timeout or cancellation mechanism supported by the driver and data store may be needed.

### Cancellation

Cancellation is a signal requesting no further data. The driver may release resources or send a cancel request according to its capabilities. Processing is not always instantaneous, and a server-side side effect may already have occurred.

For blocking calls offloaded to a worker, do not assume cancelling a subscription safely interrupts the running operation. The synchronous API and driver must genuinely support the corresponding interruption.

### Retry

Retry typically involves re-subscribing. If the publisher performs a write operation, re-subscribing can perform the write again. Non-blocking behavior does not provide idempotency or exactly-once write guarantees.

Therefore, retry design must account for error types, transactions, business locks, and duplicate-execution protection. An application-side timeout does not prove the previous operation failed to commit.

## 12. How to Evaluate a Data Access Path

You can start by mapping the processing flow briefly:

```text
Request
    → authentication and context retrieval
    → service
    → repository or custom fragment
    → client/driver
    → connection pool
    → data store
    → mapping and result handling
    → response
```

For each segment, identify:

1. Is the API imperative, asynchronous, or reactive?
2. Does the work perform network, file, synchronized lock, or any blocking operations?
3. Does the work run on an event loop, worker, or dedicated executor?
4. What limits the number of in-flight tasks and held resources?
5. On error, cancellation, or timeout, what releases the resources?

When evaluating via runtime observation, do not look solely at thread names or method signatures. A worker waiting on I/O and an event loop processing results can coexist in a hybrid application. Connect those observations to the exact calls and drivers.

Useful signals include:

| Signal | What Can Be Identified |
|---|---|
| Thread dump or profiler | Whether call paths hold threads inside blocking APIs |
| Event loop latency | Whether blocking work or heavy CPU stalls shared processing |
| Active connections and pool waiters | Whether the bottleneck lies in connection resources |
| Scheduler queues and pending tasks | Whether a blocking bridge is overloaded |
| Memory and accumulated elements | Whether too much is read or buffered |
| Throughput, tail latency, and errors under representative load | Whether the design meets real-world targets |

Fast responses in a low-load benchmark do not prove a non-blocking I/O path. Conversely, a non-blocking path can be slow due to queries, locks, or server resources. Evaluate execution mechanics and operational efficiency as two related but distinct aspects.

## 13. Common Design Mistakes

| Claim or Practice | Problem | How to Handle |
|---|---|---|
| "It returns Mono so it must be non-blocking" | Return type does not determine I/O mechanism | Check the implementation and driver |
| Using `Mono.just(blockingCall())` | Call runs before the publisher is constructed | Use a deferred source and scheduler boundary if a bridge is needed |
| Using only `fromCallable` on an event loop | Deferred, but blocking work is not isolated | Move blocking work to a bounded worker |
| Using `boundedElastic` and calling it a reactive driver | Worker still waits on I/O | Describe this accurately as a blocking bridge |
| Switching a JPA repository to a reactive interface | Module does not provide a matching implementation | Choose a supported stack or keep an explicit adapter |
| Adding `block()` in a WebFlux service | Holds a thread and breaks composability | Return the publisher and compose with operators |
| Calling `subscribe()` and returning success immediately | Detaches results, errors, and transactions from the request | Let the lifecycle-owning layer subscribe |
| Using `collectList()` on unbounded data | Memory grows even if I/O is non-blocking | Bound queries or process as a stream |
| Increasing concurrency arbitrarily | Pool and data store still have limits | Choose a concurrency budget and measure under load |
| Thinking timeout means the query did not write | The write may already have occurred | Design timeout, retry, and idempotency per layer |

## 14. Self-Check Exercises

### Scenario 1: Repository Returns Mono but Calls JPA Internally

A custom repository fragment uses `Mono.fromCallable(() -> jpaRepository.findById(id))` without configuring a scheduler.

**Analysis:** The API represents the result as a publisher and defers the call. JPA remains a blocking path; if the callable executes on the event loop, the event loop is still held. Isolate the imperative unit of work or switch to a persistence path that genuinely supports reactive access per requirements.

### Scenario 2: Non-Blocking Driver Used, but Synchronous SDK Called Inside map

An R2DBC repository returns `Mono<Order>`, and then `map` calls a synchronous shipping SDK over the network.

**Analysis:** The query portion may be non-blocking, yet the pipeline has blocking I/O at the SDK call. Use a corresponding non-blocking API or place a bounded bridge around that segment; do not attribute the database driver's properties to every dependency.

### Scenario 3: Flux Emits by Demand After Reading a Full List

An adapter runs `findAll()` via JDBC and then converts the `List` into a `Flux`.

**Analysis:** Element emission may follow demand, yet the query still blocked and memory was already allocated for the full result. Downstream backpressure does not alter the past execution at the source.

### Scenario 4: Reactive Pool Runs Out of Connections

The application uses a non-blocking driver, yet many requests wait to acquire connections and latency spikes sharply.

**Analysis:** Non-blocking I/O does not eliminate pool limits. Evaluate connection hold duration, long transactions, concurrency, timeouts, and data store capacity. Adding more threads does not create additional query capacity.

### Scenario 5: Timeout After a Write Operation

A client does not receive a result before timeout, so the application retries the write publisher.

**Analysis:** The previous write might not have run yet, might still be running, or might already have committed. Reactive types do not resolve that uncertainty. You need request-identifier keys, idempotency rules, and appropriate reconciliation.

When choosing a reactive repository, keep two conclusions separate: **reactive contracts enable signal-stream composition; non-blocking I/O depends on the module implementation, driver, and entire processing path.** Schedulers can isolate a blocking point, and backpressure can regulate element flow; each mechanism solves a specific problem and must be applied within its proper scope.