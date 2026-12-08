# `defer` and `fromCallable`: Choosing When Values Are Created

In a reactive pipeline, when a function is called can be just as important as the value it returns. A call to read a database, get the current time, or generate a transaction ID may need to run separately for each Subscriber. If invoked too early while assembling the pipeline, the application may hold onto a stale value, perform side effects even when no one has subscribed, or fail to re-run the work on retry.

Project Reactor provides `Mono.defer`, `Flux.defer`, and `Mono.fromCallable` to control this timing. `defer` postpones creating the Publisher until subscription time; `fromCallable` postpones invoking a synchronous function that produces a single value. The two APIs are related but serve different needs: choosing or creating a source at subscribe time versus computing a value when the source is requested.

This topic belongs to the **Project Reactor** chapter of REACTIVE_PROGRAMMING. The module builds reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; it also practices Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When selecting an API, distinguish assembly, subscription, and demand, and determine whether each Subscriber should share a single value or trigger a fresh execution.

## Three Moments in a Publisher's Lifecycle

When writing a Reactor pipeline, three phases can be distinguished:

1. **Assembly time:** the code creating the operator chain and Publisher executes. For example, `Mono.just(loadProfile())` calls `loadProfile()` immediately when the expression is evaluated.
2. **Subscription time:** a Subscriber subscribes to the Publisher. Operators like `defer` can run a factory to create a Publisher for that subscription.
3. **Request time:** the Subscriber requests data via Subscription. With `Mono.fromCallable`, the Callable is invoked when the subscription requests a value; with convenience `subscribe` overloads, demand is typically requested immediately, so these two moments can happen close together.

```text
Assembly                 Subscription                 Request
   |                          |                           |
   | build pipeline           | subscribe                 | request(n)
   |------------------------->|-------------------------->|
   |                          | defer factory runs        | fromCallable runs
   |                          | creates inner Publisher   | emits onNext / onComplete
```

Not every Publisher performs work at all three stages. The diagram highlights the milestones to distinguish so you understand why a call might run immediately at declaration, upon subscribe, or upon demand.

## `Mono.just`: Argument Evaluated Immediately at Assembly

`Mono.just(value)` takes an already computed value. Java evaluates the argument before calling `just`, so the value-producing function runs immediately when the expression executes:

```java
import java.time.Instant;

Mono<Instant> capturedAtAssembly = Mono.just(Instant.now());
```

`Instant.now()` has already been called before `Mono.just` returns. Every Subscriber receives the exact same `Instant` stored inside the Mono, even if subscribing seconds later.

Similarly, the following example calls `loadProfile` at assembly time:

```java
Mono<Profile> profile = Mono.just(repository.loadProfile("user-42"));
```

If `loadProfile` is a blocking call, it blocks the thread assembling the pipeline. If the function throws an exception, the exception occurs before the `Mono` is created; an `onErrorResume` placed after `Mono.just` cannot catch that error because there is no Publisher yet to emit the signal.

`Mono.just` is suitable when the value is already available and you want to replay that same value to each Subscriber. It is not a way to defer a computation.

## `Mono.fromCallable`: Deferring a Value-Producing Call

`Mono.fromCallable(callable)` takes a `Callable` and creates a Mono capable of emitting the value returned by the Callable. The Callable is not called at assembly time; it is called when the subscription has demand to retrieve the value. Each independent subscription executes its own Callable.

```java
import reactor.core.publisher.Mono;

Mono<Profile> profile = Mono.fromCallable(
    () -> repository.loadProfile("user-42")
);
```

The declaration above builds the pipeline without calling `repository.loadProfile`. Only when a Subscriber requests a value does the Callable perform the call. If there are two independent Subscribers, the Callable can run twice and each run can receive different data.

### Callable Returning null

If the Callable returns `null`, `Mono.fromCallable` completes without emitting `onNext` (equivalent to an empty Mono). Reactive Streams does not allow `null` as an `onNext` element.

```java
Mono<Profile> optionalProfile = Mono.fromCallable(
    () -> legacyRepository.findOrNull("user-42")
);
```

If the profile is not found and the legacy API returns `null`, the Mono completes empty. You can make the not-found case explicit using `switchIfEmpty`:

```java
Mono<Profile> profile = Mono.fromCallable(
        () -> legacyRepository.findOrNull("user-42")
    )
    .switchIfEmpty(Mono.error(new ProfileNotFoundException("user-42")));
```

This helps downstream distinguish a valid result from a missing record. If `null` has no valid meaning in the legacy API contract, convert it into an explicit data type rather than silently completing empty.

### Exceptions from Callable Become `onError`

If the Callable throws an exception, Reactor turns that exception into the Mono's `onError` signal:

```java
Mono<Profile> profile = Mono.fromCallable(
        () -> repository.loadProfile("user-42")
    )
    .onErrorResume(RepositoryUnavailableException.class,
        error -> loadProfileFromCache("user-42"));
```

Unlike a call placed inside `Mono.just(...)`, the exception here occurs during Publisher execution and can therefore be handled by recovery operators such as `onErrorResume`, `onErrorMap`, or retry.

`Callable` is allowed to throw checked exceptions, so `fromCallable` is useful when wrapping synchronous Java APIs that throw checked errors. Recover only from error types with a clear policy; do not turn every infrastructure error into an empty result if the business logic needs to know the operation failed.

## `Mono.defer`: Creating a Separate Publisher per Subscription

`Mono.defer(supplier)` takes a Supplier that returns a Mono. The Supplier is invoked when a subscription occurs; the returned Publisher becomes the source for that subscription.

```java
import reactor.core.publisher.Mono;

Mono<Config> config = Mono.defer(() -> {
    String tenant = tenantContext.currentTenant();
    return configRepository.loadForTenant(tenant);
});
```

`tenantContext.currentTenant()` and the repository's Publisher-creating call run at subscribe time. Each subscription can read the current tenant and create the corresponding Publisher for that tenant. If you wrote `Mono<Config> config = configRepository.loadForTenant(tenantContext.currentTenant())`, reading the tenant and creating the Publisher would happen as soon as the expression is evaluated; if creating the Publisher has side effects or depends on changing state, that timing may be too early.

### The `defer` Factory Runs Once per Subscription

`defer` does not invoke the Supplier every time downstream requests another element. It invokes the Supplier to obtain a Publisher when the subscription starts; the inner Publisher manages demand and emits data according to its own contract.

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger created = new AtomicInteger();

Mono<String> requestScoped = Mono.defer(() ->
    Mono.just("publisher-" + created.incrementAndGet())
);
```

Two independent Subscribers create two different inner Monos, and can therefore receive `publisher-1` and `publisher-2`. Within a single subscription, the Supplier is not called again for each `request(1)`.

If the `defer` Supplier throws an exception while creating the Publisher, Reactor converts the exception into `onError` for that subscription. If the Supplier returns `null` instead of a Publisher, that is a contract violation; return `Mono.empty()` when you want to represent no result.

## How Do `defer` and `fromCallable` Differ?

| Criterion | `Mono.fromCallable` | `Mono.defer` |
|---|---|---|
| Input | A Callable producing a value `T` | A Supplier producing a Publisher `Mono<T>` |
| Key timing | Callable is invoked when the subscription has demand for the value | Supplier is invoked when the subscription starts |
| Outcome | Mono emits a value, completes empty if Callable returns `null`, or emits an error | Uses the Publisher returned by the Supplier; that Publisher determines data and lifecycle |
| Suitable use case | Wrapping a synchronous call or computation that may throw checked exceptions | Dynamic source selection, creating a new Publisher per Subscriber, deferring factory calls |
| Per subscription | Executes its own Callable when demand arrives | Invokes its own Supplier to create a Publisher for the subscription |

Both APIs can be combined when both layers of deferral are needed:

```java
Mono<Result> result = Mono.defer(() -> {
    Request request = requestContext.currentRequest();
    return Mono.fromCallable(() -> blockingClient.execute(request));
});
```

`defer` reads the request and chooses how to construct the Publisher at subscription time. `fromCallable` wraps the synchronous call, executing when the inner Mono receives demand. This structure is useful when the factory depends on the Subscriber, while the value-producing operation is a synchronous call.

## `Flux.defer` for Multi-Element Sources

`Flux.defer` follows the same principle as `Mono.defer`, except the Supplier returns a multi-element `Publisher`:

```java
import java.util.List;
import reactor.core.publisher.Flux;

Flux<String> lines = Flux.defer(() -> {
    List<String> currentLines = fileService.readCurrentLines();
    return Flux.fromIterable(currentLines);
});
```

In this example, `readCurrentLines()` is called when each subscription starts. If you created a `List` beforehand and used `Flux.fromIterable(list)`, the list would already be read at assembly time and Subscribers would iterate over that same list. For large files or infinite sources, do not load all contents into a `List`; use an appropriate streaming API and manage resources according to the subscription lifecycle.

`Flux.defer` is also useful when the source depends on changing parameters or needs a new cursor per Subscriber. However, creating a new source does not guarantee fresh data if the factory itself reads from a cache or the inner Publisher shares stored results.

## Placing `subscribeOn` Correctly for Blocking Callables

`fromCallable` defers the call, but does not automatically make it asynchronous. Without specifying a scheduler, the Callable usually runs on the thread performing the request—often the thread calling `subscribe` with an immediate-request subscriber. If the Callable invokes JDBC, a blocking file library, or a synchronous HTTP client, it can block the event loop or request-handling thread.

For blocking calls, offload the source to `Schedulers.boundedElastic()` using `subscribeOn`:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Profile> profile = Mono.fromCallable(
        () -> blockingRepository.loadProfile("user-42")
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn` controls where the subscription starts and where the Callable source executes. `boundedElastic` is designed for potentially blocking tasks and has resource bounds. `fromCallable` remains a synchronous call inside the worker; it does not turn JDBC into a non-blocking API.

Do not use `Schedulers.parallel()` for long-running blocking calls because it can occupy workers meant for CPU work. Also avoid creating a new scheduler per request; use an appropriate managed scheduler or create a component-level scheduler with an explicit lifecycle.

`publishOn` has a different role: it switches downstream processing starting from where the operator is placed. If you place `publishOn` after `fromCallable`, the Callable invocation can still run before that boundary on the request thread. To isolate the source call itself, use `subscribeOn`.

## Impact on Retry and Resubscribe

Because `fromCallable` and `defer` re-execute per subscription, they generally work well with retry. Each retry creates a new subscription to the source; the Callable is invoked again and the `defer` factory is invoked again.

```java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

Mono<String> retried = Mono.fromCallable(() -> {
        int attempt = attempts.incrementAndGet();
        if (attempt < 3) {
            throw new IOException("temporary failure");
        }
        return "success";
    })
    .retry(2);
```

The Callable executes up to three times: the initial attempt and two retries. Upon succeeding on the third attempt, the Mono emits `success`. If you used `Mono.just(call())`, the `call()` invocation already happened before the `retry` operator was attached to the Publisher; retry cannot re-run an already evaluated Java expression.

With `defer`, each resubscribe can choose a new Publisher:

```java
Mono<Response> response = Mono.defer(() -> {
    Endpoint endpoint = endpointSelector.nextEndpoint();
    return httpClient.get(endpoint);
}).retry(2);
```

Each subscription calls `endpointSelector.nextEndpoint()` again and creates a Publisher for the chosen endpoint. This is useful when switching endpoints or building a new request per attempt. However, retries can repeat side effects; for write operations or payments, ensure idempotency keys and a controlled retry policy.

If a Publisher is cached via `cache()` or a sharing mechanism that retains signals, later subscriptions may receive the cached signal instead of re-executing the source. Therefore, the laziness of `defer`/`fromCallable` does not mean every subscription in every pipeline always re-invokes the work; inspect where cache/share operators are placed.

## Choosing the API by Scenario

| Scenario | Suggested Pattern | Reason |
|---|---|---|
| Value is already available, shared by all Subscribers | `Mono.just(value)` | Value is already computed and can be replayed |
| Call a synchronous function to produce a new value on demand | `Mono.fromCallable(this::load)` | Defers the call and converts exceptions into `onError` |
| Choose a Publisher based on current tenant or request | `Mono.defer(() -> selectSource())` | Factory runs separately for each subscription |
| Flux source needs to be recreated for each Subscriber | `Flux.defer(this::createSource)` | Creates a new Publisher at subscription time |
| Wrap a blocking call in Reactor | `Mono.fromCallable(this::blockingCall).subscribeOn(boundedElastic())` | Lazy and isolates the execution thread |
| Select source dynamically and run a synchronous call inside | `Mono.defer(() -> Mono.fromCallable(...))` | Controls both source selection timing and Callable invocation timing |

A simple rule of thumb is to ask: "Do I already have the value, or do I have a function that produces the value?" If you already have the value, `just` is usually appropriate. If you have a Callable that produces a value, use `fromCallable`. If you need to create or select a Publisher per Subscriber, use `defer`.

## Testing Execution Timing

Tests should verify that the function does not run before subscription, runs the expected number of times matching the number of subscriptions, and only runs when demand is sent if demand is manually controlled.

### Testing `fromCallable` Running Separately per Subscriber

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

class LazySourceTest {
    @Test
    void callableRunsOncePerSubscription() {
        AtomicInteger calls = new AtomicInteger();
        Mono<Integer> source = Mono.fromCallable(calls::incrementAndGet);

        assertEquals(0, calls.get());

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

The test proves assembly does not invoke the Callable and each complete subscription triggers one call. The verifier requests data upon starting verification, so the Callable executes during the test.

### Testing `defer` Creating a New Publisher per Subscription

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DeferSourceTest {
    @Test
    void supplierRunsForEachSubscription() {
        AtomicInteger factories = new AtomicInteger();
        Mono<String> source = Mono.defer(() ->
            Mono.just("source-" + factories.incrementAndGet())
        );

        assertEquals(0, factories.get());

        StepVerifier.create(source)
            .expectNext("source-1")
            .verifyComplete();

        StepVerifier.create(source)
            .expectNext("source-2")
            .verifyComplete();

        assertEquals(2, factories.get());
    }
}
```

The test verifies that the Supplier is called once per subscription, and each call produces an inner Mono carrying a distinct value.

### Distinguishing Subscription Time and Request Time

With `fromCallable`, you can create a Subscriber that has not requested data yet to verify the Callable has not been invoked. `StepVerifier` lets you start with zero demand:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

AtomicInteger calls = new AtomicInteger();
Mono<Integer> source = Mono.fromCallable(calls::incrementAndGet);

StepVerifier.create(source, 0)
    .then(() -> assertEquals(0, calls.get()))
    .thenRequest(1)
    .expectNext(1)
    .verifyComplete();
```

The Subscriber has subscribed but has not requested an element yet, so the Callable has not run. When `thenRequest(1)` sends demand, the Callable runs and emits the result. This is a useful test technique when you need to prove value creation depends on demand.

## Common Design Mistakes

**Calling a function inside `Mono.just`.** The argument is evaluated before `just` is called; side effects or blocking happen at assembly time. Use `fromCallable` if you need to defer a synchronous call.

**Confusing `defer` with `fromCallable`.** `defer` defers creating a Publisher; `fromCallable` defers a Callable producing a value. If you already have a Publisher to select per Subscriber, use `defer`.

**Assuming `fromCallable` automatically runs asynchronously.** The Callable still runs synchronously on the requesting thread without an appropriate scheduler. Use `subscribeOn` to isolate blocking work.

**Placing `publishOn` and expecting it to offload an upstream Callable.** `publishOn` only affects downstream from its position onward. Use `subscribeOn` for a Callable source that needs to switch threads.

**Assuming `defer` invokes the Supplier on every `request(n)`.** The Supplier runs to create the Publisher at subscription time; subsequent demand is handled by the inner Publisher.

**Assuming every subscription always re-invokes the source.** `cache` or sharing mechanisms that retain signals can cause later subscriptions to receive cached results. Check the placement of cache/share operators.

**Retrying a non-idempotent side effect.** `fromCallable` and `defer` can re-execute when retry resubscribes. Ensure idempotency keys, retry limits, and handling for ambiguous prior outcomes.

**Failing to distinguish null from an error.** A Callable returning `null` produces an empty Mono; a Callable throwing an exception produces `onError`. Choose an explicit representation so downstream does not mistake "no data" for "operation failed."

## Self-Check

1. Why does `Mono.just(repository.load(id))` call the repository before there is a Subscriber?
2. At what point does `Mono.fromCallable` invoke the Callable, and what happens if the Callable returns `null`?
3. What does `Mono.defer` defer? Is the Supplier invoked again for each `request(1)`?
4. When should you use `defer` instead of `fromCallable`, and when can both be combined?
5. Why does `fromCallable` not automatically make a blocking call asynchronous? How does `subscribeOn` help?
6. Why can retry re-invoke a Callable or a `defer` factory, yet cannot recompute an argument passed to `Mono.just`?
7. How do you test that a Callable only runs after the Subscriber sends demand?

Once you distinguish assembly, subscription, and request, you can choose `just` for already-available values, `fromCallable` for deferred synchronous calls, and `defer` for Publishers that must be created per subscription. Choosing the right timing helps pipelines avoid premature side effects, support retries properly, and maintain clear execution boundaries in Project Reactor.
