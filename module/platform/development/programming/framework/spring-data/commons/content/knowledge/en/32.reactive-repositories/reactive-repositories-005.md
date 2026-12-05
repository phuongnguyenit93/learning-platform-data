# Execution Timing When Subscription Starts

When calling a reactive repository, the returned value is typically a `Mono<T>` or `Flux<T>`, not an already-available query result. With cold publishers commonly provided by reactive repositories, the data access operation is triggered when a subscription occurs, and then progresses according to the reactive protocol and driver implementation.

This is different from saying every line of Java waits until subscription. Method arguments, constructors, input validation, and imperative code written directly inside a method can still run immediately during pipeline assembly.

This lesson belongs to the **Reactive Repositories** chapter of the **SPRING_DATA_COMMONS** module. The focus is on the execution lifecycle of reactive repository and CRUD abstractions, how to compose data operations, and the limits to consider based on the actual store, driver, and transaction manager.

## 1. Four Milestones to Distinguish

Consider:

```java
Mono<Product> result = products.findById("p-01");
```

Do not interpret that line as having already returned a `Product`. It returns a publisher describing how to obtain the result.

| Milestone | What Can Happen |
| --- | --- |
| Java method invocation | Evaluating arguments, running inline method code, validating input, or branching |
| Pipeline assembly | Combining sources with operators and creating the resulting publisher |
| Subscription | Connecting the subscriber to the pipeline, registering the subscription, and starting the source lifecycle |
| Data access and signal emission | Driver performs work per its implementation; emits data, completes, or errors |

With a reactive repository using cold publishers, merely holding a `Mono` variable is not enough to complete a read or write operation. However, the exact moment the driver acquires a connection, sends a statement, or receives a response depends on the module and driver.

### 1.1. An Example That Only Builds a Pipeline

```java
public Mono<Product> load(String id) {
    System.out.println("Building load pipeline");

    return products.findById(id)
            .doOnNext(product ->
                    System.out.println("Received: " + product.id()));
}
```

When calling:

```java
Mono<Product> pending = load("p-01");
```

the line `Building load pipeline` runs immediately because it is direct Java code inside the method. The `doOnNext` callback only runs when the pipeline is subscribed to and actually receives an element.

If the product is not found, the `Mono` can complete empty; in that case there is no `onNext`, so the callback above does not print the received-product message.

### 1.2. Laziness Has a Scope

It is accurate to say the data operation of a cold publisher is deferred until subscription. It is inaccurate to say the entire Java method returning a publisher is lazy.

For example:

```java
Mono<Product> pending = products.findById(validateAndNormalize(rawId));
```

`validateAndNormalize(rawId)` is called before `findById` receives its argument. If that function throws an exception, the error can occur before any subscription takes place.

Even a repository method itself may detect invalid input eagerly. Do not assume every error is turned into `onError` after subscription.

## 2. Spring Data Commons Abstractions and Store Capabilities

A basic repository can be declared as:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public interface ProductRepository
        extends ReactiveCrudRepository<Product, String> {
}
```

Domain model used in the examples:

```java
import org.springframework.data.annotation.Id;

public record Product(@Id String id, String name) {

    public Product withName(String newName) {
        return new Product(id, newName);
    }
}
```

The examples assume the read data already exists and `Product` is mapped appropriately for the chosen store. Repository configuration, collection/table setup, driver, and new-entity detection rules must be added in a real practice project.

`ReactiveCrudRepository` provides a shared contract for operations such as:

```java
Mono<Product> findById(String id);
Flux<Product> findAll();
Mono<Product> save(Product product);
Mono<Void> deleteById(String id);
```

The signatures above illustrate the return types when substituting `Product` and `String` for the generics; the actual interface declares generics and corresponding overloads.

Spring Data Commons does not by itself turn a blocking driver into a non-blocking one. You need a store module and driver supporting reactive access, such as an appropriate reactive integration for MongoDB or R2DBC.

Changing the return type of a JPA call to `Mono` does not automatically turn JDBC/JPA into non-blocking data access.

### 2.1. Cold Publisher Is an Assumption to Understand Properly

With cold publishers, each subscription starts a fresh execution according to the source. This is the standard model for the reactive data access operations used in this lesson.

However, a `Mono` or `Flux` type alone does not prove a source is cold. A repository fragment can return a publisher that is cached via `cache`, shared, or created from another source.

When writing a repository extension component, declare the contract clearly: whether data is fetched anew per subscriber, replayed from a cache, or coming from an already active stream.

## 3. Subscription, Demand, and Signals

An interaction can be visualized as:

```text
Build pipeline
     |
     | subscribe
     v
Subscriber receives onSubscribe(subscription)
     |
     | request(n)
     v
Source may emit onNext according to demand
     |
     +--> onComplete
     |
     +--> onError
```

This is a signal model, not a diagram guaranteeing the exact ordering of each network command or connection acquisition.

### 3.1. Subscription Differs from Requesting Elements

`subscribe` establishes the relationship with the subscriber. `request(n)` expresses demand to receive data.

Convenience overloads such as `subscribe(value -> ...)` typically request data with unbounded demand. A custom subscriber can control demand explicitly.

Do not infer that having a subscription means all results have already been read. Nor should you infer that zero demand guarantees the driver has not yet acquired a connection or sent any command. Reactive Streams regulates data emission by demand; how much internal work is deferred depends on the source and driver.

Terminal signals such as `onComplete` or `onError` are not data elements and may arrive without a preceding positive element request.

### 3.2. Mono and Flux Have Different Cardinalities

| Type | Successful Element Count | Repository Example |
| --- | --- | --- |
| `Mono<Product>` | Zero or one | `findById`, `save` |
| `Flux<Product>` | Zero to many | `findAll` |
| `Mono<Void>` | Emits no business value | `deleteById` |

A `Mono<Product>` completing empty is still a valid subscription and valid outcome for a query finding no data. Having no `onNext` does not mean the pipeline failed to run.

With `Mono<Void>`, do not use `doOnNext` to confirm the operation completed:

```java
products.deleteById(id)
        .doOnNext(ignored -> System.out.println("Deleted"));
```

This publisher has no elements to pass to the callback. If you need to continue after the source completes successfully, use a completion-based operator:

```java
Mono<String> result = products.deleteById(id)
        .thenReturn("Delete operation completed");
```

The result above expresses completion of the operation; it does not by itself prove that a record definitely existed beforehand or that an outer transaction has already committed.

### 3.3. Observing Milestones with Operators

```java
Mono<Product> operation = products.findById("p-01")
        .doOnSubscribe(subscription ->
                System.out.println("Subscribed"))
        .doOnRequest(amount ->
                System.out.println("Requested: " + amount))
        .doOnNext(product ->
                System.out.println("Value: " + product.id()))
        .doOnError(error ->
                System.out.println("Error: " + error.getClass().getSimpleName()))
        .doFinally(signal ->
                System.out.println("Finished with: " + signal));
```

This declaration still only builds a pipeline. The observation callbacks run as signals flow when the publisher is consumed.

Do not read a `Subscribed` line as proof that SQL was sent or a document was saved. It indicates that a subscription passed through that observation point in the pipeline.

## 4. Who Actually Subscribes?

### 4.1. Spring WebFlux Typically Manages Subscriptions at the HTTP Boundary

A controller can return the publisher directly:

```java
@GetMapping("/products/{id}")
public Mono<Product> find(@PathVariable String id) {
    return products.findById(id);
}
```

The example uses Spring Web annotations and assumes the controller is configured in a WebFlux application. In the HTTP handling flow, the framework consumes the returned publisher and coordinates the subscription and response writing.

The controller does not need to call `subscribe()` just to start the query. Returning the publisher to the framework preserves error propagation, cancellation, and request context.

### 4.2. Building a Pipeline and Discarding It Does Not Schedule Background Work

An incorrect service example:

```java
public Mono<Void> remove(String id) {
    products.deleteById(id);
    return Mono.empty();
}
```

The delete publisher is discarded. The returned publisher simply completes empty and is not composed with the delete operation.

The right form is:

```java
public Mono<Void> remove(String id) {
    return products.deleteById(id);
}
```

For typical cold publishers, the delete operation will participate in the caller's subscription to the returned result.

### 4.3. Other APIs That Also Trigger Subscriptions

| Operation | Subscription-Related Meaning |
| --- | --- |
| Calling `subscribe(...)` | Creates a subscription directly |
| Calling `block()` on Mono | Subscribes and blocks the thread waiting for the result |
| Calling `toFuture()` on Mono | Subscribes to bridge the result into a future |
| Returning a publisher to WebFlux | Framework manages consuming the publisher at the HTTP boundary |
| Running verification with StepVerifier | Test tool subscribes to observe signals |
| Calling `map`, `flatMap`, `collectList` | Normally only builds a new pipeline; not yet a subscription |

Do not insert `block()` to log a result and then still return that same cold publisher. When the framework subscribes afterward, it can trigger a second data access.

## 5. Composing Operations So Subscription Follows the Right Path

### 5.1. `map` Transforms Values; It Does Not Flatten Nested Publishers

Consider:

```java
Mono<Mono<Product>> nested = products.findById(id)
        .map(product -> products.save(product.withName(newName)));
```

The `map` callback returns a `Mono<Product>`, so the outer result is `Mono<Mono<Product>>`.

When subscribing to the outer publisher, you may simply receive the inner publisher as a value. `map` does not subscribe to that publisher to execute the save.

To include the save operation's result in the same chain, use `flatMap`:

```java
Mono<Product> renamed = products.findById(id)
        .flatMap(product -> products.save(product.withName(newName)));
```

Here, when the source emits a product, `flatMap` incorporates the save publisher as part of the pipeline. You do not need to call `subscribe()` manually inside the callback.

If the query completes empty, the `flatMap` callback is not invoked and no save runs. When business rules require signaling an error, declare it explicitly:

```java
public Mono<Product> rename(String id, String newName) {
    return products.findById(id)
            .switchIfEmpty(Mono.error(new IllegalArgumentException(
                    "Product not found: " + id
            )))
            .flatMap(product ->
                    products.save(product.withName(newName)));
}
```

The example updates an existing product. Handling concurrent updates requires a version or concurrency mechanism appropriate to the store, which is not solved by `flatMap` alone.

### 5.2. `doOnNext` Is for Observation, Not Composing a New Reactive Operation

An example that easily drops the write operation:

```java
Mono<Product> result = products.findById(id)
        .doOnNext(product ->
                products.save(product.withName(newName)));
```

`doOnNext` takes an observation callback. The publisher returned by `save` is discarded; it does not become an awaited step in the chain.

Replace it with `flatMap` when the next operation depends on the previous element. Do not "fix" it by calling `subscribe()` inside `doOnNext`, because doing so creates an independent subscription branch.

### 5.3. `then` Chains by Completion

If the first operation returns `Mono<Void>` or you only care that it completes:

```java
Mono<Product> result = products.deleteById(oldId)
        .then(products.findById(replacementId));
```

This means waiting for the delete operation to complete successfully and then subscribing to the read step. If the delete step errors, the subsequent step is not executed along this success chain.

Note the distinction: the method `products.findById(replacementId)` in the example is called when Java evaluates the argument to `then`. However, with typical cold repository publishers, the read work is triggered upon subscribing to that step after the first step completes.

If invoking the publisher-creating factory itself also needs to be deferred:

```java
Mono<Product> result = products.deleteById(oldId)
        .then(Mono.defer(() -> products.findById(replacementId)));
```

This is the difference between **deferring subscription to a publisher** and **deferring the call that creates the publisher itself**.

## 6. `defer`, Eagerly Captured Values, and Blocking Work

### 6.1. `Mono.just` Takes an Already-Computed Value

```java
Mono<Product> result = Mono.just(loadFromBlockingClient(id));
```

`loadFromBlockingClient(id)` runs before `Mono.just` is called. If that method performs blocking data access, that work already ran during the assembly phase.

Changing the return type to `Mono` does not undo execution that has already happened.

Similarly:

```java
Instant createdAt = clock.instant();
Mono<Instant> time = Mono.just(createdAt);
```

`time` holds a value captured when building the pipeline. Subsequent subscribers can receive that same value.

### 6.2. `Mono.defer` Invokes a Factory per Subscription

```java
Mono<Product> result = Mono.defer(() -> {
    System.out.println("Creating source for this subscription");
    return products.findById(id);
});
```

The factory is invoked for each subscription. It is useful when you need to:

- Select a source based on state at execution time.
- Generate data per actual invocation.
- Avoid running publisher-creation or validation code too early.
- Recreate a mutable object rather than sharing it across multiple subscribers.

If the factory itself performs a blocking operation before returning the publisher, that operation still blocks on the thread executing the factory. `defer` defers timing; it does not turn a blocking algorithm into a non-blocking one.

### 6.3. Fallbacks May Need a Lazy Factory

```java
Mono<Product> result = products.findById(id)
        .switchIfEmpty(Mono.defer(() -> loadFallback(id)));
```

`loadFallback` is an application method returning `Mono<Product>`. With `defer`, it is only called when the fallback branch is subscribed to after the primary source completes empty.

If written as:

```java
.switchIfEmpty(loadFallback(id))
```

Java invokes `loadFallback(id)` to evaluate the argument right at assembly time. If that method only creates a cold publisher, I/O may still not run yet, but any direct Java code inside the method can already execute.

Do not use `defer` everywhere out of habit. Use it when the contract requires sampling values or constructing the source at subscription time.

### 6.4. `fromCallable` Defers the Call but Does Not Switch Threads

```java
Mono<Product> result = Mono.fromCallable(() ->
        loadFromBlockingClient(id));
```

The callable runs when the source is subscribed to, but is not automatically moved to a thread intended for blocking I/O.

If integrating a legacy blocking API is unavoidable, you need an appropriate adapter and scheduler, usually designed at an integration boundary. That is a different scenario from using a genuinely reactive repository and driver.

Do not wrap every reactive repository call in `fromCallable`, because the repository already returns a publisher to compose into the chain.

## 7. Multiple Subscriptions Can Cause Multiple Data Accesses

### 7.1. Reusing a Variable Does Not Mean Reusing Results

```java
Mono<Product> lookup = products.findById("p-01");

lookup.subscribe(product -> System.out.println("A: " + product.id()));
lookup.subscribe(product -> System.out.println("B: " + product.id()));
```

With typical cold sources, these are two subscriptions and can result in two query executions. There is no guarantee that both see the same data snapshot if data changes in between.

Similarly, creating a write-publisher variable and subscribing twice can trigger two writes:

```java
Mono<Product> write = products.save(product);

write.subscribe();
write.subscribe();
```

The exact outcome depends on entity state, ID, version, insert/update semantics, and the store. Do not assume repeated `save` calls are always safe or always produce only one record.

### 7.2. Do Not Subscribe Yourself and Return the Same Pipeline to the Caller

An approach unsuitable for a request-serving service:

```java
public Mono<Product> rename(String id, String name) {
    Mono<Product> result = products.findById(id)
            .flatMap(product -> products.save(product.withName(name)));

    result.subscribe();
    return result;
}
```

The `subscribe` call in the service starts one execution branch. When WebFlux or the caller consumes the returned publisher, a second branch can run.

Beyond duplicating the operation, the self-subscribed branch detaches errors, cancellation, and transaction context from the main call.

The proper form is to construct the chain and return it:

```java
public Mono<Product> rename(String id, String name) {
    return products.findById(id)
            .flatMap(product -> products.save(product.withName(name)));
}
```

A component at the system boundary may still manage subscriptions explicitly, but it must then own the full lifecycle, errors, and cancellation. That is a specific responsibility, not a step to add to every service.

### 7.3. `retry` Is a Source of Resubscription

```java
Mono<Product> operation = products.findById(id)
        .flatMap(product -> products.save(product.withName(newName)))
        .retry(2);
```

`retry(2)` allows up to two re-subscriptions after an error, in addition to the initial attempt. The portion of the source upstream of `retry` can execute multiple times.

Do not assume receiving `onError` proves the store has not written anything. For example, an error can occur while reading the response, or after a write at another downstream step. Retry can repeat an effect that already took place.

You must determine:

- Which errors are retryable.
- Whether the entire use case or only a segment is re-subscribed.
- Whether each attempt gets its own transaction as expected.
- Whether the operation is idempotent or has duplicate protection.
- Whether the entity and optimistic version need to be reloaded.

`repeat` can also create new subscriptions, but is driven by successful completion, so do not confuse it with retrying on error.

### 7.4. Caching Changes the Execution Contract

```java
Mono<Product> sharedResult = products.findById(id).cache();
```

`cache` on a `Mono` can replay the result or terminal signal of one execution to subsequent subscribers. With forms that do not configure expiration, also consider retention of empty signals or errors.

This is an intentional change to the source lifecycle, not an automatic fix for duplicate subscriptions.

Before caching, evaluate:

- Is stale data acceptable?
- Does the cache key cover tenant, user, and parameters?
- Could an error be retained longer than intended?
- Does the cache live for one request, one instance, or longer?

In-memory caching does not provide durable idempotency across restarts or across multiple application instances.

## 8. Subscription Does Not Mean Creating a New Thread

A pipeline does not inherently receive a dedicated thread per subscription.

- A synchronous source can emit signals immediately on the thread calling `subscribe`.
- A reactive driver can receive results via an event loop or its own I/O mechanism.
- Scheduler operators shift execution boundaries according to their contract.

`subscribeOn` is not an immediate launch command when declaring the operator. The publisher still must be subscribed to. `publishOn` likewise does not create a subscriber on its own and does not make a blocking call that already ran during assembly lazy.

When inspecting logs, seeing the next line on a different thread does not prove there is a different transaction, a new query, or a different subscriber. Observe both signals and context accurately.

In reactive paths, avoid using `block()` on an event loop just to make code look sequential. Compose dependencies with operators and let the boundary component manage the subscription.

## 9. Reactive Transactions Also Require an Executed Chain

### 9.1. Transactions Surround Work Within the Pipeline

With a compatible store and `ReactiveTransactionManager`, you can use `TransactionalOperator` to define transaction boundaries:

```java
public Mono<Product> renameInTransaction(String id, String newName) {
    Mono<Product> work = products.findById(id)
            .switchIfEmpty(Mono.error(new IllegalArgumentException(
                    "Product not found: " + id
            )))
            .flatMap(product ->
                    products.save(product.withName(newName)));

    return transactions.transactional(work);
}
```

In the example, `transactions` is a `TransactionalOperator` created from the reactive transaction manager of the resource in use. All read and write operations are composed inside `work`.

For pipelines managed by the operator, the transaction is established during the execution phase of subscription. Merely creating and returning the publisher is not enough to complete the transaction.

Declarative `@Transactional` can also be used with compatible reactive infrastructure. Choose the right transaction manager and invoke through an appropriate proxy mechanism; annotations do not give transaction support to a store that lacks it.

### 9.2. Subscribing Internally Can Detach Work from the Transaction

An unsuitable example:

```java
Mono<Void> work = Mono.fromRunnable(() -> {
    products.save(product).subscribe();
});

return transactions.transactional(work);
```

`work` only describes calling `subscribe()` for a separate branch. It does not await completion of the save operation as a dependent part of the same chain.

As a result, the outer chain's transaction may finish without enclosing the write operation as the author intended. Errors and cancellation of the inner branch also do not automatically become errors and cancellation of the outer branch.

The appropriate composition form:

```java
return transactions.transactional(products.save(product)).then();
```

The save publisher participates directly in the managed boundary, and the caller subscribes to the final result.

### 9.3. `onNext` Is Not Proof of Commit

In a multi-step pipeline, a repository can emit a value before the enclosing transaction completes. A `doOnNext` placed inside the transaction only observes data passing through that point.

Do not trigger irreversible external side effects just because `save` emitted an entity and infer the transaction is guaranteed to commit. Inspect transaction boundaries, operator placement, and appropriate post-commit handling mechanisms.

When `retry` is present, its position relative to the transaction boundary determines which portion is re-executed. If each attempt must run in a fresh transaction, design and verify that; do not assume every placement of `retry` is equivalent.

### 9.4. Per-Subscriber Metadata Needs an Appropriate Context

Reactive transactions and metadata such as tenant or correlation ID typically need to travel through the pipeline's context. Do not assume a `ThreadLocal` read at assembly time will hold for all subscribers or remain present when the driver returns data.

If data is needed at subscription time, mechanisms such as Reactor Context and `deferContextual` can be used per application design. The source of tenant or principal must still be authenticated; placing a value in context does not by itself grant access permissions.

This is especially important when caching or sharing publishers. A publisher depending on subscriber context should not be turned into a shared result across multiple users without an explicit contract.

## 10. Demand, Backpressure, and Cancellation

### 10.1. Demand Is Not a Query-Language `LIMIT`

A subscriber requesting one element does not mean the database definitely performs work corresponding to only one row.

The driver may use batching, cursors, fetch sizes, or its own buffers. Backpressure regulates data flow between reactive components, while query efficiency still depends on predicates, indexes, and store mechanics.

If you need to limit results at the data store, use query mechanisms or APIs supported by the module. Do not replace that solely with expectations about `request` counts.

Similarly, `collectList()` gathers elements into memory as the pipeline runs. It does not perform pagination and does not initiate the query when called.

### 10.2. Cancellation Is a Separate Signal

A subscription can be cancelled when:

- The client disconnects.
- An operator times out or only needs part of the result.
- The caller explicitly disposes the subscription.
- A branch in the chain is no longer needed.

Cancellation can cause the source to stop emitting data, close cursors, or release resources according to driver capabilities. However, it is not proof that commands already sent to the data store did not run.

In particular, for write operations:

- The command may already have reached the server.
- Data may already have committed outside a rollbackable transaction.
- The client not receiving a result does not prove the operation never happened.

If a managed reactive transaction is active, the infrastructure handles termination or rollback per its contract. Do not treat cancellation as a universal undo mechanism for all effects already performed.

### 10.3. Limiting a Flux Does Not Guarantee Identical Store-Side Work

```java
Flux<Product> first = products.findAll().take(1);
```

After the first element, `take(1)` can cancel upstream because it has enough results. This is pipeline behavior, not a universal guarantee that every store's query is rewritten into a single-record lookup limit.

If the problem requires a specific ordered element, declare conditions, ordering, and limits supported by the module. Do not rely on whatever first element happens to arrive from `findAll()`.

### 10.4. Completion, Error, and Cancel Should Be Observed Separately

`doFinally` lets you observe the termination reason, including cancellation. Do not log a generic message such as `Saved successfully` inside this callback without checking the signal.

A chain terminating due to cancellation or error has a different meaning from one completing successfully. Even successful completion of an inner publisher must be interpreted properly within an outer transaction boundary.

## 11. Verifying with a Controlled Practice Exercise

The test examples below are meant for learners to implement in a project. A real reactive store or a suitable test double is required; they do not represent execution outputs of this document.

### 11.1. Verifying the Factory Is Called at Subscription

Suppose the repository already contains product `p-01`:

```java
AtomicInteger sourceFactories = new AtomicInteger();

Mono<Product> operation = Mono.defer(() -> {
    sourceFactories.incrementAndGet();
    return products.findById("p-01");
});

assertEquals(0, sourceFactories.get());

StepVerifier.create(operation)
        .expectNextMatches(product -> "p-01".equals(product.id()))
        .expectComplete()
        .verify(Duration.ofSeconds(5));

assertEquals(1, sourceFactories.get());
```

The example uses `AtomicInteger`, `Duration`, test library assertions, and `reactor.test.StepVerifier`. Dependencies and fixture data must be configured in the project.

`StepVerifier.create` prepares the test scenario; the verification call performs the subscription and observes signals. The factory inside `defer` has not run yet when merely creating the `operation` variable.

If a second verification also uses `operation`, the factory counter increments again for this source. That helps illustrate the difference between a publisher variable and an already-computed result.

### 11.2. Counting the Right Thing to Measure

A counter inside the factory measures how many times the factory is called. `doOnSubscribe` measures how many subscriptions pass that operator point. Neither by itself proves the actual number of network commands.

When checking I/O, combine driver observation, query logs, or store measurement tools in a practice environment. Distinguish these counts:

```text
Number of repository method calls
Number of times the source-creating factory runs
Number of subscriptions passing an operator point
Number of actual data access operations
Number of successful commits
```

They are related but do not necessarily stay equal. Caching, retries, transactions, batching, and multiple subscribers can change that relationship.

### 11.3. Comparing Scenarios

| Scenario | What to Observe |
| --- | --- |
| Create Mono and never use it | No subscription to that cold repository operation |
| Return Mono from a WebFlux controller | Framework coordinates subscription when handling the response |
| Call `subscribe` twice on a cold source | Two executions of the source per its contract |
| Use `map` returning a Mono | Nested publisher exists without automatically flattening the operation |
| Use `flatMap` | Inner publisher is composed into the execution chain |
| Use `doOnNext` on an empty Mono | Callback does not run even though the source completed |
| Use `retry` after a read/write chain | Upstream portion may be re-subscribed |
| Use `cache` | Subsequent subscribers may receive retained signals |
| Cancel after sending a write operation | Do not conclude data is unchanged solely from cancellation |
| Wrap the chain in a transaction operator | Observe the transaction alongside completion and errors of the composed work |

When testing write operations, use explicit test data and fixture cleanup policies. Do not use the accidental count of remaining records as the sole proof of subscription counts.

## 12. Diagnosing Common Errors

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Calling repository but data does not change | Publisher was not subscribed to or was discarded | Return or compose the publisher into the chain the caller consumes |
| Controller returns success too early | Service returns `Mono.empty()` instead of the real operation | Return the original publisher or use `then` with proper dependency |
| Result is a Mono inside a Mono | Used `map` to call an operation returning a publisher | Use `flatMap` when flattening and awaiting the result is needed |
| `save` inside `doOnNext` does not run as expected | Save publisher was discarded | Compose the operation using an appropriate operator |
| Query or write runs twice | Self-subscribing, blocking, or multiple subscribers | Establish subscription ownership at the boundary |
| Time/metadata retains stale values | Value was captured at assembly time | Use a subscription-time factory or context when needed |
| Only completion received with no `doOnNext` log | Empty source or `Mono<Void>` type | Observe the completion signal properly |
| Duplicate writes after network error | Retry creates a new subscription | Design retry together with idempotency and transactions |
| Event loop thread blocked | Blocking API or `block()` inside reactive path | Remove blocking or place an appropriate adapter at the boundary |
| Wrong tenant seen across thread switches | Relying on thread-bound data or wrongly sharing publishers | Propagate context and check cache scope |
| `onNext` received but data ultimately rolled back | Outer transaction had not finished yet | Observe the true commit boundary |

When debugging, attach a correlation ID to a single processing flow and log assembly, subscription, signal, and transaction milestones clearly. Avoid logging entire entities or credentials merely to trace a pipeline.

## 13. Self-Guided Exercises

1. Create a reactive repository reading data from a supported store; return a `Mono` without subscribing and observe the difference between direct Java logs and logs inside operators.
2. Invoke a cold pipeline with two separate verifications, then explain why one variable can lead to two executions.
3. Implement a product-rename use case with `flatMap`; compare it with a version using `map` and a version discarding `save` inside `doOnNext`.
4. Use `Mono.defer` to capture a timestamp per subscription; compare with a timestamp captured via `Mono.just`.
5. Design a retryable error and identify precisely which segment will be re-subscribed, rather than merely adding `retry` to pass a test.
6. Wrap a read/write chain in a reactive transaction; observe the difference between emitted elements and committed transactions.
7. Cancel a multi-element query, then explain why drawing conclusions about cancellation requires considering the driver and store.

For each pipeline, identify: **who subscribes, which source executes, where re-subscription can occur, and which signal proves what**.

## 14. Key Takeaways

- Reactive repositories usually return a work description; cold publishers require a subscription to enter the execution lifecycle.
- Direct Java code and argument evaluation can still execute during the assembly phase.
- Subscription, demand, I/O, `onNext`, completion, and commit are distinct milestones.
- Use `flatMap` and `then` to compose operations; do not discard publishers or manually subscribe inside callbacks to simulate sequential chains.
- `defer` defers source creation until subscription; it does not switch threads or make blocking I/O non-blocking.
- Multiple subscribers, `block`, `retry`, and `repeat` can create extra executions.
- Caching changes the result-sharing contract and must be evaluated alongside stale data, errors, tenant context, and lifecycle.
- Let WebFlux or a boundary component manage subscriptions where appropriate; services return the composed chain.
- Data access, transaction, and cancellation capabilities ultimately depend on the actual reactive store, driver, and configuration.