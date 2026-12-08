# Source Creation

## Deferring Source Creation Until Subscription

In reactive programming, declaring a pipeline and actually producing data for that pipeline happen at two different points in time. If querying, reading configuration, or computing a value occurs immediately when assembling the pipeline, the application may perform work even when no subscriber needs the result. You can also accidentally reuse a stale value across multiple subscriptions.

Deferred source creation means invoking the data-producing function only when a subscription reaches the source. In Project Reactor, **Mono.defer** and **Flux.defer** accept a factory to create a Publisher at subscription time. APIs such as **Mono.fromSupplier** and **Mono.fromCallable** also defer invoking the supplier or callable, which fits when the operation itself produces a value rather than another Publisher.

### 1. Assembly time vs. subscription time

Reactor distinguishes two points in time:

- **Assembly time:** the program calls operators to assemble a Publisher. We describe the steps to be performed.
- **Subscription time:** a Subscriber subscribes. The Publisher starts consumption according to the source's semantics, and deferred factories are invoked.

Example:

~~~java
import reactor.core.publisher.Mono;

Mono<String> greeting =
    Mono.just("Xin chào")
        .map(String::toUpperCase);

greeting.subscribe(System.out::println);
~~~

Here, the value passed to **Mono.just** has already been created before the pipeline is subscribed to. The operators themselves are assembled prior to subscription, and the **just** source holds the already-computed value.

If you need to create the value at the moment each subscriber subscribes, use a deferred factory:

~~~java
import java.time.Instant;

import reactor.core.publisher.Mono;

Mono<String> greeting =
    Mono.defer(() -> Mono.just("Xin chào " + Instant.now()));

greeting.subscribe(System.out::println);
greeting.subscribe(System.out::println);
~~~

Each subscription invokes the supplier inside **defer**, so the timestamp is read at each subscription. Two subscribers can receive two different values. This is a clear way to express data that depends on execution time, current configuration, or state when the consumer starts.

### 2. Problems with creating data too early

Consider a service that reads customer information:

~~~java
import reactor.core.publisher.Mono;

Mono<Customer> customer =
    Mono.just(repository.findById(customerId));
~~~

The **repository.findById** call executes immediately when the expression creating the Publisher is evaluated. Even if there is no subscriber yet, the query has already run. If multiple components hold the **customer** variable, all of them may receive the same previously loaded object, even if the database data has changed.

Another problem is synchronous exceptions. If **findById** throws an error when called, the exception can escape before a Mono is even created. In that case, the subscriber does not receive an **onError** signal from the pipeline because the error occurred outside the pipeline.

You can defer the call with **Mono.defer**:

~~~java
import reactor.core.publisher.Mono;

Mono<Customer> customer =
    Mono.defer(() -> Mono.just(repository.findById(customerId)));
~~~

Now the repository call happens only when there is a subscription. If the factory throws an exception while creating the Publisher, Reactor converts that exception into an error signal for the subscriber. However, if the repository method can return **null**, passing null into **Mono.just** will still produce an error. For a synchronous call that may return null, **Mono.fromCallable** usually expresses the intent better.

### 3. Mono.defer and Flux.defer

**Mono.defer** takes a supplier that creates a new Mono for each subscription:

~~~java
import reactor.core.publisher.Mono;

Mono<Order> order =
    Mono.defer(() -> orderClient.findOrder(currentOrderId()));
~~~

Each subscriber invokes the factory to obtain its corresponding Publisher. This is useful when **findOrder** returns a Mono and calling that method needs to be deferred until subscription time.

**Flux.defer** works similarly for multi-element streams:

~~~java
import java.util.Set;

import reactor.core.publisher.Flux;

Flux<String> enabledFeatures =
    Flux.defer(() -> {
        Set<String> features = featureRepository.loadEnabledFeatures();
        return Flux.fromIterable(features);
    });
~~~

Each subscription reloads the feature list and creates a Flux from the new result. If the data source changes between two subscriptions, the second subscriber can receive the updated list. If **loadEnabledFeatures** is a blocking call, it must be wrapped and dispatched on an appropriate scheduler; **defer** only defers invocation timing and does not turn a blocking operation into a non-blocking one.

The factory must return a valid Publisher. **defer** does not automatically turn a hot publisher into a cold publisher. If the factory always returns the same shared hot source, subscribers still join that hot source and may miss signals emitted before they subscribed.

### 4. Choosing between just, defer, fromSupplier, and fromCallable

These APIs differ in input type and evaluation timing:

| API | Input | When work is invoked | How the result is represented |
| --- | --- | --- | --- |
| **Mono.just(value)** | An existing value | Value is created before calling just | Emits that exact value for each subscriber |
| **Mono.defer(factory)** | Factory returning a Mono | Factory runs when each subscriber subscribes | Uses the Publisher created by the factory |
| **Flux.defer(factory)** | Factory returning a Publisher/Flux | Factory runs when each subscriber subscribes | Uses the stream created by the factory |
| **Mono.fromSupplier(supplier)** | Supplier returning a value | Supplier runs on subscription | Emits one value; completes empty if null |
| **Mono.fromCallable(callable)** | Callable returning a value and able to throw a checked exception | Callable runs on subscription | Emits value, completes empty if null, or emits onError if it throws |

Example with a lazily generated value:

~~~java
import java.util.UUID;

import reactor.core.publisher.Mono;

Mono<String> requestId =
    Mono.fromSupplier(() -> UUID.randomUUID().toString());
~~~

The supplier is invoked per subscription, so each subscriber receives a new request ID. If you want the factory to return a more complex Mono, such as calling a reactive client, use **Mono.defer**:

~~~java
import reactor.core.publisher.Mono;

Mono<Response> response =
    Mono.defer(() -> apiClient.fetch(buildRequest()));
~~~

If you need to wrap a synchronous call that may throw an error:

~~~java
import reactor.core.publisher.Mono;

Mono<Customer> customer =
    Mono.fromCallable(() -> legacyRepository.findCustomer(customerId));
~~~

**fromCallable** converts exceptions thrown inside the callable into **onError**. If the callable returns null, the Mono completes without emitting an element. For blocking operations, add an appropriate scheduler, such as **subscribeOn(Schedulers.boundedElastic())**, so event-processing threads are not blocked:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customer =
    Mono.fromCallable(() -> legacyRepository.findCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

The scheduler handles where execution occurs; **fromCallable** handles deferral and converting exceptions into signals. These two responsibilities complement each other.

### 5. The factory runs once per subscription, not per request

A **defer** factory is invoked when a subscription reaches the source. It is not invoked again each time a Subscriber calls **request(n)**. Demand controls how many elements the Publisher is allowed to emit; subscription controls a single consumption pass; the factory creates the source for that pass.

Example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Flux;

AtomicInteger creations = new AtomicInteger();

Flux<Integer> numbers =
    Flux.defer(() -> {
        creations.incrementAndGet();
        return Flux.range(1, 5);
    });
~~~

If a subscriber requests two elements and then requests three more, the factory still runs only once during that subscription. If a second subscriber subscribes, the factory runs one more time. This distinction is important when the factory opens a connection, creates a cursor, or initializes an expensive task.

### 6. Each subscription can receive an independent source

An application may store a Publisher variable and reuse it in multiple places:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;

AtomicInteger loads = new AtomicInteger();

Mono<Configuration> configuration =
    Mono.defer(() -> {
        loads.incrementAndGet();
        return configurationClient.fetchCurrent();
    });

configuration.subscribe(this::configureDashboard);
configuration.subscribe(this::configureWorker);
~~~

With a cold source recreated in the factory, each subscription calls **fetchCurrent** separately. This is suitable if each consumer needs to read the latest state when it starts. However, if two consumers must share the same result or querying the source is expensive, executing twice may be undesirable.

When a single result needs to be shared, you can cache the Publisher:

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;

Mono<Configuration> cachedConfiguration =
    Mono.defer(() -> configurationClient.fetchCurrent())
        .cache(Duration.ofMinutes(1));
~~~

The first subscriber triggers the factory and the source; subsequent subscribers within the cache validity window receive the cached signal. This policy changes the semantics from a fresh read per subscriber to sharing a cached result. Choose the TTL according to freshness requirements and understand that caching may also store error or completion signals.

### 7. Defer and retry: each retry attempt can create a new source

Retry re-subscribes to upstream when an error occurs. If the source is created with **defer**, the factory is called again on each new subscription:

~~~java
import java.util.UUID;

import reactor.core.publisher.Mono;

Mono<String> result =
    Mono.defer(() -> {
        String attemptId = UUID.randomUUID().toString();
        return remoteClient.call(attemptId);
    })
    .retry(2);
~~~

In the example, each attempt can generate a new attempt ID. That is useful when the ID tracks individual attempts. However, if the ID is an idempotency key that must remain the same for the same business request, generate the ID outside **defer** and reuse it inside the factory:

~~~java
import java.util.UUID;

import reactor.core.publisher.Mono;

String idempotencyKey = UUID.randomUUID().toString();

Mono<Receipt> receipt =
    Mono.defer(() -> remoteClient.submit(order, idempotencyKey))
        .retry(2);
~~~

Retry can repeat side effects. Use it only when the operation is safe to repeat, has an idempotency key, or has a reconciliation mechanism. **defer** helps recreate the Publisher on each attempt, but does not by itself guarantee that the request is safe to execute multiple times.

### 8. Reading per-subscriber context data

In a multi-tenant service, the same pipeline can be subscribed to in different contexts. **deferContextual** allows reading the Reactor Context at subscription time and creating a Publisher based on that context:

~~~java
import reactor.util.context.Context;
import reactor.core.publisher.Mono;

Mono<String> tenantName =
    Mono.deferContextual(context ->
        Mono.just(context.get("tenantId"))
    );

tenantName
    .contextWrite(Context.of("tenantId", "tenant-a"))
    .subscribe(System.out::println);
~~~

The factory reads **tenantId** from the current subscription's Context. Another subscriber can supply a different tenant without storing the tenant ID in a shared mutable variable. This fits metadata such as tenant, correlation ID, or routing information managed in Reactor Context.

Context is not a global store and does not automatically propagate to callback APIs outside Reactor. When leaving a reactive pipeline to call a library that does not integrate with Context, pass metadata using the mechanism supported by that library.

### 9. Deferred source creation and resource management

A deferred factory may create resources such as connections, cursors, or listeners. If a source holds a resource, tie its release to the subscription lifecycle to handle completion, errors, and cancellation.

For synchronous resources, Reactor provides **using**; for opening or closing resources asynchronously, it provides **usingWhen**. Conceptual example:

~~~java
import reactor.core.publisher.Mono;

Mono<Result> result =
    Mono.usingWhen(
        connectionFactory.create(),
        connection -> connection.queryReactive(),
        connection -> connection.closeReactive()
    );
~~~

The resource factory is activated only when there is a subscription. Reactor orchestrates closing the resource across completion, error, and cancellation branches. The names and return types in the example represent an application's connection API; when implementing, use the exact Publisher types provided by your connection factory and close method.

Do not open a connection at assembly time and only defer using it. If no subscriber ever subscribes, the opened resource may remain unused while still held. Nor should you share a mutable resource object across multiple subscriptions if it is not designed for concurrent sharing.

### 10. Testing source creation timing

You can use **AtomicInteger** to verify that a factory has not run at assembly time and only runs upon subscription:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

AtomicInteger factoryCalls = new AtomicInteger();

Mono<Integer> deferred =
    Mono.defer(() -> {
        factoryCalls.incrementAndGet();
        return Mono.just(42);
    });

assertEquals(0, factoryCalls.get());

StepVerifier.create(deferred)
    .expectNext(42)
    .verifyComplete();

assertEquals(1, factoryCalls.get());
~~~

This test verifies that declaring the deferred source has not yet invoked the factory; subscription triggers it. If subscribed to a second time, the call count increments to two for a cold source created anew for each subscriber.

You can test multi-subscription behavior:

~~~java
StepVerifier.create(deferred)
    .expectNext(42)
    .verifyComplete();

assertEquals(2, factoryCalls.get());
~~~

In a complete test, place this check after the first verification and ensure no other subscription shares the counter. For sources involving time or schedulers, you can use virtual time when you need to verify emission timing without real waiting.

### 11. Common design mistakes

| Writing pattern or assumption | Consequence | How to handle |
| --- | --- | --- |
| Calling a query in the argument to **Mono.just** | Query runs at assembly time | Use **fromCallable** or **defer** |
| Using **defer** where the factory returns the same hot publisher | Does not create a new cold source; subscribers still join the shared hot source | Clarify whether sharing or a separate source is needed |
| Thinking the factory runs on every **request(n)** | Misunderstands the subscription lifecycle | The factory runs when subscription reaches the source; demand only controls element count |
| Using **fromCallable** for blocking I/O on an event loop | Event-processing threads can still be blocked | Use **subscribeOn(Schedulers.boundedElastic())** or a non-blocking API |
| Using retry while regenerating the idempotency key | One business operation may be treated as multiple distinct requests | Create a stable key outside the factory if business logic requires it |
| Deferring resource creation without managing cleanup | Can leak resources on error or cancellation | Use **using** or **usingWhen** appropriately |

### 12. Selection principles

When designing a source, determine:

- Is the value already available at assembly time or must it be read at subscription time?
- Does each subscriber need an independent source or should they share a single execution?
- Does the factory produce a value or another Publisher?
- Can a synchronous call throw an error or return null?
- Is the operation blocking and which scheduler does it require?
- Does retry regenerate identifying data or repeat side effects?
- Does the source open a resource that must be closed on completion, error, or cancellation?

For a value already available, **Mono.just** is the simple choice. For a value that needs lazy generation, consider **fromSupplier** or **fromCallable**. When a factory must return a Publisher, use **Mono.defer** or **Flux.defer**. If the source depends on each subscriber's Context, use **deferContextual**. Then clearly determine sharing, retry, scheduler, and cleanup policies.

In the REACTIVE_PROGRAMMING module, deferred source creation is foundational to understanding cold publishers and subscriptions. It ensures a pipeline produces data only when a consumer exists, recreates the source per subscription when needed, routes errors into the proper signal channel, and binds resource lifecycles to subscriptions. Combining these mechanisms properly makes **Mono**/**Flux** pipelines more predictable and controllable.
