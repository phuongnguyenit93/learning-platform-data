# Repeated Side Effects Caused by Multiple Subscriptions, Retry, or Repeat

A reactive pipeline describes work that will be performed when subscribed to. Therefore, writing a `Mono` or `Flux` expression once does not mean the work inside runs only once. A cold source can re-execute for each Subscriber; `retry` creates a new subscription after an error; `repeat` creates a new subscription after the source completes. If a pipeline contains database writes, payment charges, email sending, or API calls with side effects, re-subscribing can cause those operations to execute multiple times.

This is an easy mistake to make when shifting from imperative to reactive thinking. In imperative code, a method call typically runs immediately and the author can see a single call in the control flow. With Reactor, many methods merely assemble Publishers; work starts when the Publisher is subscribed. The same Publisher may be subscribed from multiple places or multiple times. Designing safely requires understanding assembly, subscription, retry, repeat, hot/cold source lifecycles, and side-effect idempotency.

This lesson belongs to the **Common Pitfalls** chapter of `REACTIVE_PROGRAMMING`. The module teaches reactive thinking via asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. The focus here is identifying duplicated side effects, controlling execution count, and protecting business operations when pipelines are subscribed or re-run.

## A Publisher Can Be Subscribed Multiple Times

Reactive Streams separates describing a data source from consuming it. Calling `map`, `filter`, `flatMap`, or `retryWhen` typically only creates a new Publisher. When a Subscriber arrives, execution begins according to the source's semantics.

With a cold source such as `Mono.fromCallable`, each subscription typically invokes the supplier again:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger calls = new AtomicInteger();

Mono<Integer> source = Mono.fromCallable(calls::incrementAndGet);

source.subscribe(value -> System.out.println("first=" + value));
source.subscribe(value -> System.out.println("second=" + value));

System.out.println("calls=" + calls.get()); // 2
```

Two `subscribe()` calls create two independent subscriptions. `Mono.fromCallable` executes the supplier once per subscription, so the counter increments twice. Storing `source` in a variable and reusing it does not automatically turn a cold source into a shared source.

This is the intended behavior of a cold Publisher. It is useful when each request needs a fresh data query or each Subscriber needs an independent computation. It becomes a bug when the author mistakenly assumes a business operation runs only once because the Publisher variable was declared only once.

## Distinguishing Assembly Time from Subscription Time

When a value is produced directly affects how many times a side effect executes.

### `Mono.just` Evaluates Its Argument Immediately at Assembly Time

```java
import reactor.core.publisher.Mono;

Mono<Receipt> receipt = Mono.just(paymentGateway.charge(command));
```

Java evaluates `paymentGateway.charge(command)` before calling `Mono.just`. The side effect happens immediately at assembly time, even if there is no Subscriber. If `receipt` is later subscribed to multiple times, Reactor replays the same already-created `Receipt` value; it does not call `charge` again itself.

This can cause another serious bug: the payment operation runs before the pipeline is consumed, synchronous exceptions may be thrown right where the Publisher is built, and the operation's lifecycle sits outside the pipeline. `Mono.just` is meant for a value that is already available, immutable, and does not need deferred creation.

### `Mono.fromCallable` Executes the Supplier for Each Subscription

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Receipt> receipt = Mono.fromCallable(
    () -> paymentGateway.charge(command)
).subscribeOn(Schedulers.boundedElastic());
```

The supplier is invoked on subscription. Each subscription can execute a new charge. This brings the synchronous call's result and exceptions into the pipeline, but does not guarantee the side effect happens only once.

If the callable performs blocking I/O, `fromCallable` only places the call inside the subscription lifecycle; it does not magically make I/O non-blocking. You must isolate it on an appropriate scheduler—such as `subscribeOn(Schedulers.boundedElastic())`—while setting timeouts and concurrency bounds aligned with dependency capacity. Switching schedulers does not alter retry semantics either: each resubscription can still invoke the callable again.

### `Mono.defer` Creates a New Publisher for Each Subscription

```java
import reactor.core.publisher.Mono;

Mono<Receipt> receipt = Mono.defer(() ->
    paymentService.charge(command)
);
```

`defer` calls the factory every time a subscription occurs. It is useful when a fresh Publisher must be built from current state, but the factory and inner Publisher can still execute side effects on each subscription. `defer` controls when the Publisher is created; it is not a deduplication or idempotency mechanism.

| Creation Method | Evaluation Timing | On Multiple Subscriptions |
|---|---|---|
| `Mono.just(value)` | Immediately when `just` is called | Replays the same already-created value |
| `Mono.fromCallable(callable)` | When each subscription starts | Calls the callable again per subscription |
| `Mono.defer(factory)` | Calls factory per subscription | Creates and subscribes to a new inner Publisher |
| `Flux.just(values...)` | Evaluates arguments before calling `just` | Replays existing values |
| `Flux.defer(factory)` | Calls factory per subscription | Creates a new `Flux` source per subscription |

Do not pick an API based solely on the word "lazy." Determine when the side effect should run and whether it is allowed to re-run on new subscriptions.

## Multiple `subscribe()` Calls Can Duplicate Side Effects

A common anti-pattern is subscribing manually inside a service and then returning that same Publisher:

```java
Mono<Order> createOrder(CreateOrder command) {
    Mono<Order> result = repository.save(toOrder(command));

    result.subscribe(); // first subscription: saves the order
    return result;      // framework may subscribe a second time
}
```

In Spring WebFlux, the framework subscribes to the Publisher returned by the controller to write the response. The manual subscription inside the service creates a detached execution; the framework's subscription can execute the save operation a second time. Errors from the manual subscription also do not propagate to the caller normally, and the caller loses control over cancellation and job lifecycle.

Return the Publisher so the caller composes it into the pipeline:

```java
Mono<Order> createOrder(CreateOrder command) {
    return repository.save(toOrder(command));
}
```

The controller can compose the result further:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import reactor.core.publisher.Mono;

@PostMapping("/orders")
Mono<ResponseEntity<OrderView>> create(@RequestBody CreateOrder command) {
    return orderService.createOrder(command)
        .map(order -> ResponseEntity.status(201).body(OrderView.from(order)));
}
```

Do not call `subscribe()` inside controllers, services, or repositories just to "trigger" work. Subscribe directly only at an explicitly designed application boundary—such as a worker managing subscription lifecycles or a supervised independent background task—and ensure you hold the `Disposable`, handle errors, and manage cancellation.

### `block()` Also Creates a Subscription

`block()`, `blockOptional()`, `blockFirst()`, and `blockLast()` are synchronous Publisher consumption operations. Calling `block()` twice typically creates two subscriptions:

```java
import reactor.core.publisher.Mono;

Mono<String> result = Mono.fromCallable(this::readAndUpdate);

String first = result.block();
String second = result.block(); // supplier is invoked again
```

Besides blocking the thread, this can repeat side effects. Inside a reactive pipeline, use `map`, `flatMap`, `then`, or an appropriate operator to compose Publishers. If reading a result at a controlled imperative boundary is necessary, verify explicitly that blocking is allowed and whether the Publisher can safely be consumed multiple times.

## `retry` Is a Resubscription, Not Resuming from the Point of Failure

When a Publisher emits `onError`, `retry` or `retryWhen` can resubscribe to the upstream source. Operators and side effects positioned upstream of `retry` will execute again under the new subscription.

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger attempts = new AtomicInteger();

Mono<String> call = Mono.fromCallable(() -> {
    int attempt = attempts.incrementAndGet();
    if (attempt < 3) {
        throw new IllegalStateException("temporary failure");
    }
    return "ok";
}).retry(2);
```

`retry(2)` allows two retry attempts after the initial subscription, so the supplier can run a total of three times. If the supplier sends an email, creates an invoice, or charges money before throwing an error, the operation may already have occurred even though the client saw an error and Reactor retried.

Retry does not know whether the external system already committed the side effect. For example, a payment server may have charged the card, but the response was lost over the network. The client sees a timeout and retries; if the endpoint does not support idempotency, the second call can charge again.

### Side-Effect Placement Relative to `retryWhen` Matters

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

source
    .doOnNext(this::recordAttemptResult)
    .retryWhen(retryPolicy);
```

`doOnNext` is upstream of `retry`, so the callback can run on every attempt. When an attempt fails after emitting some elements, those elements have already been emitted downstream before the error; retry cannot retract them.

```java
import reactor.core.publisher.Flux;

source
    .retryWhen(retryPolicy)
    .doOnNext(this::observeFinalStream);
```

The callback downstream observes elements emitted by the whole Publisher after retry. Still, with `Flux`, if the first attempt emitted `A`, `B` and then errored, and the next attempt emits `A`, `B`, `C`, downstream can still see `A`, `B`, `A`, `B`, `C`. Placing the side effect after `retry` does not automatically remove elements emitted from failed attempts.

If results must be published only once processing completes, design the source around atomically committable units or buffer results before emitting. For a large `Flux`, buffering everything may not fit in memory; in that case, use sequence/version numbers, deduplication, or per-element idempotent handling.

## `Flux.retry` Can Re-Emit Elements Emitted Before the Error

Unlike a `Mono`, which emits at most one value before completing, a `Flux` can emit multiple elements before encountering an error. On retry, a new subscription restarts the source. Elements already emitted from the prior attempt are not erased from downstream.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger subscriptions = new AtomicInteger();

Flux<Integer> unstable = Flux.defer(() -> {
    int attempt = subscriptions.incrementAndGet();
    if (attempt == 1) {
        return Flux.just(1, 2)
            .concatWith(Mono.error(new IllegalStateException("broken connection")));
    }
    return Flux.just(1, 2, 3);
});

StepVerifier.create(unstable.retry(1))
    .expectNext(1, 2, 1, 2, 3)
    .verifyComplete();
```

The result contains `1, 2` twice. This is not a Reactor bug: `retry` re-executes the Publisher, while the first two elements were validly emitted before the error appeared. If a consumer writes each element to a database, records can be duplicated.

Mitigation strategies:

- Attach a stable sequence or event ID so the consumer can recognize already-processed elements.
- Use upserts or unique constraints where appropriate for the business domain.
- Save a checkpoint after successful processing and resume from the checkpoint instead of always reading from the start.
- Split the source into batches with explicit commit boundaries.
- Retry only operations that can be repeated safely; do not retry the whole pipeline if an already-committed portion cannot be rolled back.

## `repeat` Re-Runs the Source After Completion

`repeat` differs from `retry`: `retry` reacts to `onError`, whereas `repeat` reacts to `onComplete`. Each repeat creates a new subscription upstream.

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;

AtomicInteger reads = new AtomicInteger();

Flux<Integer> polls = Mono.fromCallable(reads::incrementAndGet)
    .repeat(2);
```

`repeat(2)` performs two repeats after the initial run, so the supplier can be called three times. This can be used to poll a synchronous source, but if the read operation has side effects such as updating last-access timestamps, writing audit logs, or consuming messages, those side effects repeat as well.

`repeatWhen` lets you control repeat timing using a companion signal Publisher. For example, polling one second apart:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Snapshot> snapshots = Mono.defer(snapshotService::readCurrent)
    .repeatWhen(completions -> completions.delayElements(Duration.ofSeconds(1)));
```

The companion Publisher in `repeatWhen` receives completion signals and decides when to allow the next subscription. You need a stop condition, cancellation, and resource bounds. An unbounded polling stream can keep calling a dependency even when no client is interested anymore if the subscription lifecycle is unmanaged.

### Distinguishing `retry`, `repeat`, and `repeatWhen`

| Operator | Triggered When | Re-Subscribes? | Common Use Case |
|---|---|---|---|
| `retry(n)` | Upstream emits `onError` | Yes, up to `n` retries | Retrying transient errors |
| `retryWhen(companion)` | Companion permits after error | Yes | Backoff, error filtering, deadlines |
| `repeat(n)` | Upstream emits `onComplete` | Yes, up to `n` repeats after first run | Repeating finite sources |
| `repeatWhen(companion)` | Companion permits after completion | Yes | Polling, next read cycle |

Do not use `repeat` for error recovery or `retry` to build a polling loop after completion. Choose the operator based on the terminal signal you want to handle.

## Hot vs. Cold Sources and Sharing Side Effects

Cold sources typically create an execution flow per subscription. Hot sources can emit independently of subscriptions; late Subscribers only receive signals emitted after they join, depending on Publisher type. Sharing a source can reduce upstream calls, but it alters semantics around timing and which subscribers receive data.

### `cache()` Shares Emitted Results

For `Mono`, `cache()` stores the terminal signal and replays it for subsequent Subscribers:

```java
Mono<Config> config = Mono.fromCallable(configClient::load)
    .cache();
```

During the cached Publisher's lifetime, the first subscription triggers the source; subsequent subscriptions receive the cached value or terminal signal instead of invoking the supplier again. This can avoid repeated dependency calls, but it can also cache errors or empty states. If config changes, the cached value may be stale; if a transient error happens on the first attempt, subsequent Subscribers may receive the cached error.

You can set a TTL or per-signal cache policy if supported by your Reactor version. Even so, an in-memory cache on a single instance does not replace a distributed cache or durable store. Each instance has its own cache, and restarts clear it.

For `Flux.cache()`, Reactor can retain emitted elements to replay to new subscribers. If the source is infinite or emits large volumes of data, unbounded caching can retain data on the heap forever. Use it only when replay limits, TTL, and lifecycle are explicitly defined.

### `share()` Multicasts an Active Stream

`share()` lets multiple Subscribers observe a single shared upstream:

```java
Flux<Event> sharedEvents = eventSource()
    .doOnSubscribe(ignored -> metrics.incrementUpstreamSubscriptions())
    .share();
```

When subscribers are present, upstream is connected according to `share`/refCount semantics. Co-active subscribers can receive the same events; late subscribers do not automatically receive past history. When all subscribers cancel, upstream may be disconnected; a subsequent subscription can trigger a new upstream connection. Hence, side effects at the source can still repeat across connection lifecycles.

`share()` is neither an exactly-once guarantee nor an event store. If replay is needed, persist events durably or pick a bounded replay mechanism. If a side effect must execute once system-wide, you need durable coordination and idempotency; do not rely on a shared in-memory `Flux` instance.

### Choosing Between Cold, `cache`, and `share`

| Need | Common Option | Risks to Manage |
|---|---|---|
| Each request needs a fresh query | Cold source | Multiple subscribers mean multiple upstream calls |
| Multiple subscribers need the same immutable result within TTL | `Mono.cache()` | Caching errors/empty, stale data, per-instance cache |
| Multiple clients receive live events together | `share()` or multicast sink | Late subscribers miss events; upstream may reconnect |
| Need event replay and recovery across restarts | Event store or durable broker | Requires cursor, retention, deduplication, and ordering |
| Side effect must commit once per business operation | Durable idempotency/deduplication | Requires stable key and persisted commit outcome |

## Idempotency: Protecting Business Operations Against Repeated Calls

An idempotent operation can be executed multiple times with the same request identifier while leaving the final business state identical to executing it once. Idempotency is especially important for payment APIs, order creation, command dispatch, and at-least-once message consumers.

For example, a client sends `POST /payments` with an `Idempotency-Key`. The server persists the key alongside the processing outcome in a transaction. If a request with the same key arrives again, the server returns the stored result instead of charging again.

```java
import reactor.core.publisher.Mono;

Mono<PaymentResult> charge(ChargeCommand command, String idempotencyKey) {
    return idempotencyService.executeOnce(
        idempotencyKey,
        command,
        () -> paymentGateway.charge(command, idempotencyKey)
    );
}
```

`executeOnce` is a business abstraction responsible for atomically claiming the key, validating the payload, executing the operation, and storing the result so subsequent calls return the same outcome. This is an illustrative API; a real implementation requires a unique constraint or a claim mechanism with an `IN_PROGRESS` state to guard against two concurrent requests with the same key. The transaction and coordination mechanism must align with the external gateway. If the gateway supports an idempotency key, pass the same key to the gateway to protect across the network boundary as well.

An idempotency key must represent a specific business intent and remain stable across retries. Never generate a new UUID inside a `Mono.defer` supplier on each subscription, because every retry would appear as a brand-new request to the target system.

### Idempotency Key and Payload Must Be Consistent

If the same key is sent with a different payload, the server must detect and reject the conflict instead of silently returning the old result. You can store a hash of the canonicalized payload alongside the key. Key retention must outlast the possible retry/replay window; deleting keys too early can allow an old message to trigger the side effect again.

Not every side effect becomes idempotent simply with a key. Sending emails, calling partner systems, or writing files require suitable deduplication or outbox designs. If a dependency does not support idempotency, determine how to reconcile state before retrying.

## Side Effects Inside `doOnNext` and `flatMap`

`doOnNext` is suitable for synchronous observation actions like metrics, logging, or recording a signal. It does not turn a callback into a lifecycle-managed asynchronous task. If the callback calls a blocking API or writes to a database synchronously, it can block the signal-emitting thread.

```java
import reactor.core.publisher.Flux;

events()
    .doOnNext(event -> auditRepository.writeBlocking(event))
    .subscribe();
```

This snippet has two problems: `writeBlocking` can block the thread, and the manual subscription can duplicate if the method is called repeatedly or the Publisher is consumed elsewhere.

If the audit operation has a reactive API, represent it as a Publisher:

```java
import reactor.core.publisher.Flux;

Flux<AuditReceipt> audited = events()
    .concatMap(event -> auditRepository.save(event)
        .map(receipt -> new AuditReceipt(event.id(), receipt.id())));
```

`concatMap` serializes saves in event order and brings save errors into the pipeline. If concurrent writes are allowed, you can use `flatMap` with a concurrency bound, ensuring ordering and capacity are suitable. Upstream retries can still invoke `save` again; the database should have a unique key or upsert by event ID if duplicate processing is disallowed.

Placing a side effect inside `flatMap` makes it part of the pipeline, but does not automatically make it exactly-once. When the subscription is retried or repeated, the inner Publisher can still be invoked again.

## Distinguishing Retries Across Client, Service, and Broker Layers

A single request can be retried at multiple layers simultaneously:

- The client retries because a timeout prevented receiving a response.
- The gateway retries the request to another service.
- The service uses `retryWhen` for a dependency call.
- The broker redelivers a message because the consumer did not acknowledge it.
- A scheduler re-runs a job after a process restart.

If each layer retries three times, the total number of calls to a dependency can be far larger than anticipated. Define an end-to-end retry budget, an overall deadline, and which layer owns retries. Do not retry the same failure independently at every layer without coordination.

With message brokers, at-least-once delivery means a consumer can receive the same message multiple times. Consumers must be idempotent by message ID or business key. A common pattern is an inbox/deduplication table: record the message ID and business state change in the same transaction; a unique constraint prevents duplicate processing. If the consumer commits but acknowledgement is lost, the message is redelivered and the next attempt detects that the ID was already processed.

For multi-service workflows, the Transactional Outbox pattern stores business changes and outgoing events in the same local transaction. A publisher can re-emit outbox entries on failure; consumers still need deduplication. Outbox closes the gap between database commit and message publish; it does not by itself guarantee that every downstream side effect runs only once.

## Designing Controlled Retries

Only retry failures likely to be transient, such as certain connection errors or recoverable load limits. Retries need a count limit, backoff, jitter, a deadline, and error filtering:

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Retry policy = Retry.backoff(3, Duration.ofMillis(200))
    .maxBackoff(Duration.ofSeconds(2))
    .filter(this::isTransientFailure);
```

This policy permits up to three retries after the initial attempt, increasing wait times up to a maximum backoff. In production, consider jitter to prevent many clients from retrying in lockstep. The total deadline must account for both attempt durations and wait intervals between attempts.

Do not retry:

- Validation errors or invalid input data.
- Authentication or authorization errors.
- Business conflicts requiring the client to read fresh state.
- Non-idempotent operations lacking protection mechanisms.
- Permanent errors where retrying only adds load.

Retry is not a cure-all for every `onError`. If a dependency is overloaded, rapid synchronized retries can cause a retry storm. Combine timeouts, circuit breakers, bulkheads, rate limits, and load shedding to keep the system within capacity limits.

## Cancellation Does Not Undo Already-Committed Side Effects

When a client cancels a subscription, Reactor propagates cancellation upstream according to the contracts of the Publisher and operators. This stops work that does not need to continue, but it cannot undo side effects already committed in an external system.

For example, the server sends a payment request and the gateway charges the card; then the client closes the connection. Cancelling the subscription may stop the application from reading the response, but it does not mean the transaction was rolled back. If the client resends the request, an idempotency key is required to prevent a second charge.

When designing side effects:

- Identify the commit point and cancellation capabilities of the dependency.
- Never treat cancellation as proof that the operation did not happen.
- Persist intermediate state so uncertain outcomes can be queried or reconciled.
- Carry the idempotency key consistently across retries.
- Ensure resource cleanup in `doFinally` or an appropriate resource-management API, but do not put assumed rollback logic inside cleanup if the side effect may already have committed.

## Testing Subscription Count and Side Effects

A good test should assert how many times the source is subscribed, how many times the side effect runs, and what data downstream observes. Use `AtomicInteger` or a fake dependency to count calls rather than hitting real services.

### Testing Multiple Subscribers on a Cold Source

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

class SubscriptionCountTest {
    @Test
    void coldSourceRunsOncePerSubscriber() {
        AtomicInteger calls = new AtomicInteger();
        Mono<Integer> source = Mono.fromCallable(calls::incrementAndGet);

        StepVerifier.create(source)
            .expectNext(1)
            .verifyComplete();

        StepVerifier.create(source)
            .expectNext(2)
            .verifyComplete();

        assertEquals(2, calls.get());
    }
}
```

The test verifies that subscribing twice to the same cold Publisher variable runs the supplier twice. If the business requirement is a single shared execution, change the semantics with appropriate caching/sharing or durable result persistence; do not change the assertion merely to make the test pass.

### Testing That Retry Creates New Subscriptions

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RetrySideEffectTest {
    @Test
    void retryRepeatsUpstreamSupplier() {
        AtomicInteger attempts = new AtomicInteger();

        Mono<String> source = Mono.fromCallable(() -> {
            if (attempts.incrementAndGet() < 3) {
                throw new IllegalStateException("temporary");
            }
            return "ok";
        }).retry(2);

        StepVerifier.create(source)
            .expectNext("ok")
            .verifyComplete();

        assertEquals(3, attempts.get());
    }
}
```

This test verifies the initial subscription plus two retries, totaling three supplier executions. For retries with backoff, use virtual time to verify wait intervals without `Thread.sleep`.

### Testing `repeat` After Completion

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RepeatSideEffectTest {
    @Test
    void repeatResubscribesAfterCompletion() {
        AtomicInteger reads = new AtomicInteger();

        Mono<Integer> source = Mono.fromCallable(reads::incrementAndGet)
            .repeat(2);

        StepVerifier.create(source)
            .expectNext(1, 2, 3)
            .verifyComplete();

        assertEquals(3, reads.get());
    }
}
```

`repeat(2)` performs two repeats after the initial run, so the source executes three times. This test helps avoid mistaking the argument `2` for the total subscription count.

### Testing Single Execution with a Simulated Idempotency Store

For business operations, tests should confirm that the same key does not create an extra charge. You can use a fake store/gateway to simulate persisting outcomes:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class FakeIdempotentGateway {
    private final Map<String, String> results = new ConcurrentHashMap<>();
    private final AtomicInteger charges = new AtomicInteger();

    String charge(String key) {
        return results.computeIfAbsent(key, ignored -> {
            int number = charges.incrementAndGet();
            return "receipt-" + number;
        });
    }

    int chargeCount() {
        return charges.get();
    }
}
```

In tests, call with the same key multiple times and verify the receipt is identical while `chargeCount()` remains one. For concurrency tests, execute multiple requests with the same key concurrently and verify only one result is created. This fake illustrates semantics; a production implementation must store keys and results in durable storage with a unique constraint or appropriate atomic claim operation.

### Scenarios That Should Be Tested

- The same Publisher subscribed to twice.
- Controllers and services not creating manual subscriptions duplicating the framework's subscription.
- Retries after pre-commit errors and retries after a side effect may already have committed.
- A `Flux` emitting an element before failing, then retrying and re-emitting the prefix.
- `repeat` after completion with the exact repeat count.
- Two concurrent subscriptions sharing the same idempotency key.
- Two distinct keys not being merged into one transaction.
- Message broker redelivery after consumer commit but before acknowledgement.
- Cancellation occurring before and after the commit point.
- Cache TTL expiration or caching an error according to the defined policy.

## Common Mistakes

**Assuming declaring a Publisher once means the side effect runs only once.** Cold sources normally execute per subscription. Count subscriptions in tests and identify the Publisher's lifecycle.

**Using `Mono.just(callWithSideEffect())` to defer work.** Its argument is evaluated immediately at assembly time. Use `fromCallable` or `defer` if execution must happen at subscription time, and still manage retries and idempotency.

**Using `defer` as a deduplication mechanism.** `defer` invokes its factory on every subscription; it can actually make side effects repeat more easily if the factory performs writes.

**Calling `subscribe()` manually inside a service.** Creates a detached subscription that may run concurrently with the caller's subscription, losing error and cancellation control.

**Calling `block()` multiple times on the same Publisher.** Each `block()` can re-subscribe and execute a cold source again, while also blocking the thread.

**Retrying a non-idempotent write operation.** A timeout can occur after the target system already committed. Use an idempotency key or check state before retrying.

**Assuming retry resumes from the failed element.** Retry resubscribes upstream. With `Flux`, elements emitted before the error can reappear.

**Placing a side effect after `retryWhen` and assuming it cannot repeat.** Elements emitted from a failed attempt can still travel downstream before retry triggers.

**Using `repeat` without a stop condition.** Infinite polling can keep holding resources or calling dependencies when no consumer remains. Manage cancellation and subscription lifecycles.

**Treating `cache()` or `share()` as an exactly-once guarantee.** These are in-memory sharing mechanisms with specific semantics and lifecycles; they do not replace durable idempotency.

**Ignoring errors on background subscriptions.** Manual subscriptions do not propagate errors to a caller like returned pipelines do. If a background worker is needed, manage errors, metrics, cancellation, and restarts explicitly.

**Retrying at every layer without a shared budget.** Clients, gateways, Reactor, and brokers can multiply call counts. Coordinate deadlines and retry policies end-to-end.

## Self-Check

1. Why can the same `Mono.fromCallable` execute its supplier multiple times even though the Publisher was declared only once?
2. How do `Mono.just(call())`, `Mono.fromCallable(call)`, and `Mono.defer(...)` differ in evaluation timing?
3. Why can calling `subscribe()` inside a service cause a save operation to run twice in Spring WebFlux?
4. Does `block()` create a subscription? What happens if you call it twice on a cold source?
5. How many total subscriptions can `retry(2)` create if the source keeps failing before succeeding?
6. Why can `Flux.retry` re-emit elements that were already emitted before an error?
7. How does `repeat(2)` differ from `retry(2)` in terminal signal trigger and execution count?
8. How do `cache()` and `share()` differ regarding replay and upstream lifecycle?
9. Why must an idempotency key remain stable across retries?
10. When are inbox/deduplication or Transactional Outbox needed at the broker boundary?
11. Does cancellation undo side effects already committed in an external system?
12. Which tests confirm actual subscription count, retries, repeats, and side effects?

By treating every subscription as a potential execution, recognizing retry/repeat as mechanisms that create new subscriptions, and protecting business operations with idempotency, you can build safer reactive pipelines. Side effects require clear ownership, lifecycle, and repetition policies; when configured properly, retries recover from transient failures without turning one request into multiple unintended transactions.
