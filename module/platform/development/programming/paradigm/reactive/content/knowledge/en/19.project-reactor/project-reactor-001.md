# `Mono` and `Flux`: Representing Zero-to-One and Zero-to-Many Elements

Project Reactor provides two most commonly used Publisher types: `Mono<T>` and `Flux<T>`. Both represent a reactive data source, but differ in the number of elements the source can emit: `Mono<T>` emits at most one element, whereas `Flux<T>` can emit from zero to many elements. Choosing the right type makes method signatures clearly express data cardinality, makes pipeline composition easier to understand, and helps readers recognize empty, multi-result, or error cases.

`Mono` and `Flux` belong to Project Reactor, a reactive library in the Java ecosystem. They implement the Reactive Streams contract through `Publisher`, so data is transmitted using `onNext`, `onError`, and `onComplete` signals and regulated by demand. The REACTIVE_PROGRAMMING module covers asynchronous event streams, the Publisher–Subscriber contract, and backpressure, and then practices composing operators, schedulers, error handling, and pipeline testing in Java. This lesson focuses on how to represent zero-to-one and zero-to-many element sources in Reactor.

## What Is Cardinality?

Cardinality describes the number of elements that a source can emit. For Reactor types:

| Type | Cardinality | Interpretation |
|---|---:|---|
| `Mono<T>` | 0 or 1 | Can emit one value and then complete, complete empty, or terminate with an error |
| `Flux<T>` | 0 to N | Can emit zero, one, or many elements, and then complete or error |

Both types can emit errors. An error is a terminal signal, not an element of type `T`. A `Mono<T>` does not emit two values; a `Flux<T>` has no fixed cardinality bound in the Java type.

```text
Mono<T>
  0 elements:  | onComplete
  1 element:   | onNext(T) | onComplete
  error:       | onError

Flux<T>
  0 elements:  | onComplete
  1 element:   | onNext(T) | onComplete
  many:        | onNext(T1) | onNext(T2) | ... | onComplete
  error:       | onNext(T1) | ... | onError
```

`Mono` and `Flux` do not describe a synchronous value that is already available; they describe a Publisher that can emit signals in the future when subscribed to and given demand. A source can execute synchronously or asynchronously. Cardinality does not determine the execution thread, the emission timing, or whether data is computed immediately.

## `Mono<T>`: Zero or One Element

`Mono<T>` is suitable for operations that return at most one result: finding a customer by ID, loading configuration, validating a token, obtaining the result of a computation, or performing an operation that only needs to signal completion.

### Creating a Mono with a Value

`Mono.just(value)` emits exactly one value and then completes:

```java
import reactor.core.publisher.Mono;

Mono<String> greeting = Mono.just("Hello Reactor");
```

The value passed into `just` must be non-`null`. Java evaluates the argument before calling `Mono.just`, so if the expression producing the value has side effects, that expression runs immediately when the pipeline is assembled:

```java
Mono<Profile> profile = Mono.just(repository.loadProfile("user-42"));
```

`repository.loadProfile` is invoked immediately on the declaration line. If you need to defer a synchronous call, you can use `Mono.fromCallable`; if you need to create a separate Publisher per subscription, use `Mono.defer`. These two APIs are covered in depth in the lesson on value creation timing.

### Empty Mono

`Mono.empty()` completes without emitting `onNext`:

```java
Mono<Profile> profile = repository.findById("missing-id");
```

A lookup method can return `Mono.empty()` when no record exists. This is a valid result, not an error. Downstream can handle it using `switchIfEmpty`:

```java
Mono<Profile> profile = repository.findById(id)
    .switchIfEmpty(Mono.error(new ProfileNotFoundException(id)));
```

`switchIfEmpty` only runs the fallback Publisher when the source completes without emitting an element. If the source emits an error, the error still propagates downstream along the error path.

### Error Mono

`Mono.error(error)` creates a Publisher that terminates with `onError`:

```java
Mono<Profile> profile = Mono.error(
    new IllegalArgumentException("invalid profile id")
);
```

An error is not considered a `Profile` value. Errors can be transformed or recovered from using operators such as `onErrorMap`, `onErrorResume`, and `retry` depending on application policy.

### `Mono<Void>` for Completion-Only Operations

An operation such as saving a record, sending a notification, or deleting data sometimes does not need to return a business object. In that case, `Mono<Void>` represents a Publisher that only cares about the terminal signal:

```java
Mono<Void> saveAudit = auditRepository.save(entry).then();
```

`Mono<Void>` typically completes without emitting `onNext`. It can still terminate with an error. You should not call `block()` just to wait for completion inside a running reactive pipeline; compose with `then`, `thenReturn`, or appropriate operators to keep the flow asynchronous.

### Representing Nullable Values

Reactive Streams does not allow `null` as an `onNext` element. If a legacy API can return `null`, use `Mono.justOrEmpty` to convert `null` into an empty Mono:

```java
Profile found = legacyRepository.findOrNull(id);
Mono<Profile> profile = Mono.justOrEmpty(found);
```

`Mono.justOrEmpty(Optional<T>)` can also convert `Optional.empty()` into an empty Mono and `Optional.of(value)` into a single-element Mono. This approach represents absence without introducing `null` into the pipeline.

## `Flux<T>`: Zero or Many Elements

`Flux<T>` is suitable for result lists, event streams, paginated data reads, or values emitted over time. A Flux can complete immediately with no elements, emit one element, or emit indefinitely until canceled.

### Creating a Flux from Existing Values

`Flux.just` emits arguments in order:

```java
import reactor.core.publisher.Flux;

Flux<String> statuses = Flux.just(
    "CREATED", "PAID", "PACKED", "SHIPPED"
);
```

`Flux.fromIterable` converts an `Iterable` into a Flux:

```java
import java.util.List;

List<Order> orders = loadOrdersFromMemory();
Flux<Order> orderStream = Flux.fromIterable(orders);
```

The source above iterates over a list already in memory. It does not automatically turn loading the list into asynchronous I/O, nor does it make a large collection streaming if the collection has already been loaded in full beforehand.

`Flux.range(start, count)` emits a sequence of consecutive integers, useful for examples, pagination, or index generation:

```java
Flux<Integer> pages = Flux.range(0, 5);
```

The result is `0, 1, 2, 3, 4`. `count` is the number of elements to emit, not the ending value.

### Empty, Error, and Non-Emitting Flux

The following sources have different semantics:

```java
Flux<String> empty = Flux.empty();
Flux<String> failed = Flux.error(new IllegalStateException("source failed"));
Flux<String> never = Flux.never();
```

- `Flux.empty()` emits `onComplete` immediately with no elements.
- `Flux.error(error)` emits `onError` and terminates.
- `Flux.never()` emits no `onNext`, `onComplete`, or `onError`; the subscription remains active until canceled.

`never()` is useful in certain compositions or tests, but is generally not a normal business data source. When a pipeline appears to wait forever, check whether the source might never emit a terminal signal.

### Flux from Events or Asynchronous Sources

A Flux can represent events emitted over time, such as periodic ticks:

```java
import java.time.Duration;

Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));
```

`interval` emits incrementing numbers periodically and continues until canceled. Asynchronous sources must be consumed according to an appropriate lifecycle; do not use `blockLast()` on an event loop or request-serving thread to wait for an infinite Flux.

## Comparing `Mono` and `Flux` Across Business Scenarios

| Need | Typical Suitable Type | Example Signature |
|---|---|---|
| Find one customer by ID | `Mono<Customer>` | `Mono<Customer> findById(String id)` |
| Find a list of orders | `Flux<Order>` | `Flux<Order> findByCustomer(String customerId)` |
| Calculate a total amount | `Mono<BigDecimal>` | `Mono<BigDecimal> calculateTotal(String orderId)` |
| Observe status events | `Flux<OrderEvent>` | `Flux<OrderEvent> events(String orderId)` |
| Perform an operation returning no data | `Mono<Void>` | `Mono<Void> deleteById(String id)` |
| Read a configuration that may not exist | `Mono<Config>` | `Mono<Config> findConfig(String key)` |

Do not choose `Mono` just because you currently think the source usually returns one element if the contract allows multiple results. Conversely, do not use `Flux` for a single value if `Mono` expresses the cardinality more accurately. The return type is part of the API contract and helps callers know how to handle empty or multi-element results.

## Combining `Mono` and `Flux`

Both types can be composed together because both are Publishers. The chosen operator determines the cardinality of the result.

### Converting Mono to Flux

`mono.flux()` converts a Mono into a Flux with at most one element:

```java
Mono<Customer> customer = customerRepository.findById(id);
Flux<Customer> customerStream = customer.flux();
```

This is a cardinality conversion: if the Mono emits a customer, the Flux emits that customer; if the Mono is empty, the Flux is also empty. No extra elements are created.

### Taking the First Element of a Flux as a Mono

`flux.next()` creates a Mono that emits the first element of the Flux and then cancels the upstream subscription:

```java
Mono<Order> firstOrder = orderRepository.findByCustomer(customerId)
    .next();
```

If the Flux is empty, the resulting Mono is also empty. If the Flux has multiple elements, only the first element is kept. Use this when the business requirement is genuinely to take the first element; do not use it to hide the fact that an API should return a list.

### Ensuring a Flux Has Exactly One Element

`single()` converts a Flux into a Mono but requires the source to have exactly one element. If the source is empty or has more than one element, the resulting Mono emits an error:

```java
Mono<Order> exactlyOne = orderRepository.findByExternalId(externalId)
    .single();
```

If the source can be empty but must not have more than one element, `singleOrEmpty()` allows 0 or 1 element and still reports an error if there is more than one:

```java
Mono<Order> zeroOrOne = orderRepository.findByExternalId(externalId)
    .singleOrEmpty();
```

This difference is important when checking uniqueness. `next()` silently takes the first element; `singleOrEmpty()` verifies that the source does not emit more than one element.

### Collecting Multiple Flux Elements into One Mono

`collectList()` gathers the elements of a Flux into a `List` and emits the list when the source completes:

```java
import java.util.List;

Mono<List<Order>> allOrders = orderRepository.findByCustomer(customerId)
    .collectList();
```

The result type is `Mono<List<Order>>`: the Mono emits exactly one list, even when the list is empty. This differs from an empty Flux, which emits no elements at all. `collectList()` must retain elements until the source completes, so it is unsuitable for infinite sources or sources of unbounded size.

### Expanding from One Mono to Many Elements

`flatMapMany` lets you take a value from a Mono and turn it into a Flux:

```java
Flux<Order> orders = customerRepository.findById(customerId)
    .flatMapMany(customer -> orderRepository.findByCustomer(customer.id()));
```

If the customer Mono is empty, the mapper is not called and the resulting Flux completes empty. If a customer is present, the orders Publisher is subscribed to and emits 0 to many orders.

## Choosing Operators by Desired Cardinality

Operators can preserve, reduce, or expand cardinality:

| Operator | Input | Typical Output Cardinality | Meaning |
|---|---|---|---|
| `map` | `Mono<T>` or `Flux<T>` | Preserves element count | Transforms each element into a value |
| `filter` | `Mono<T>` or `Flux<T>` | May reduce | Drops elements that do not match the predicate |
| `flatMap` | Publisher of `T` | Depends on inner Publisher | Each element can produce a Publisher of 0..N elements |
| `next` | `Flux<T>` | `Mono<T>` 0..1 | Takes the first element |
| `singleOrEmpty` | `Flux<T>` | `Mono<T>` 0..1 | Asserts there is no more than one element |
| `collectList` | `Flux<T>` | `Mono<List<T>>` | Collects all elements before emitting a single list |
| `then` | `Mono<T>` or `Flux<T>` | `Mono<Void>` | Discards values, cares only about completion or error |

For example, `map` does not turn a Flux into a Mono just because the mapper returns an object. If the source has 100 elements, `map` can emit 100 transformed elements. To get a single aggregated result, use `reduce` or `collectList`; to get the first element, use `next`; to verify exactly one element, use `single` or `singleOrEmpty`.

## Backpressure and Demand in Mono and Flux

Because both `Mono` and `Flux` conform to Reactive Streams, a Subscriber controls how much data is allowed to be emitted via `request(n)`. `Mono` has at most one element, so demanding at most one element is enough to receive the value; `Flux` can have many elements and continues emitting according to demand.

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5).subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(2);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println(value);
        request(1);
    }
});
```

The Subscriber starts by requesting two elements, then requests one more element after each item is processed. This is how explicit demand is expressed. Convenience `subscribe` overloads usually request unbounded demand, so if you need to regulate data volume, use a controlled Subscriber or design appropriate backpressure operators.

Backpressure controls the number of elements emitted, not automatically the rate per second. If a source is push-only and cannot stop based on demand, the adapter needs a bounded buffer or overflow policy. When converting a `Flux` to a `Mono` with `next()`, Reactor cancels upstream after the first element so it does not keep consuming the rest.

## Subscribing and the Publisher Lifecycle

Declaring a `Mono` or `Flux` usually only builds the pipeline; the source begins executing according to the Publisher's semantics when subscribed to. Without a Subscriber, many lazy sources perform no work. Upon subscribing, the Subscriber receives `onSubscribe`, requests demand, and then receives data or terminal signals.

```java
Flux<Integer> pipeline = Flux.range(1, 3)
    .map(value -> value * 10);

// The pipeline has been assembled; there is no subscriber at this point.
pipeline.subscribe(System.out::println);
```

Each subscription to a cold source typically creates an independent execution. A hot source can emit data on its own lifecycle, so a late Subscriber may miss previously emitted elements. The cardinality of `Mono`/`Flux` does not by itself indicate whether a source is hot or cold.

In reactive applications, prefer composing Publishers with operators instead of calling `block()`. The methods `block`, `blockFirst`, and `blockLast` can be useful in tests or at controlled imperative boundaries, but calling them on an event loop or inside a pipeline can block threads and defeat the benefits of the non-blocking model.

## Testing Cardinality with `StepVerifier`

`StepVerifier` lets you verify element counts and terminal signals. Tests for Mono can check a single value, empty completion, or error:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class MonoCardinalityTest {
    @Test
    void monoEmitsOneValue() {
        StepVerifier.create(Mono.just("ready"))
            .expectNext("ready")
            .verifyComplete();
    }

    @Test
    void monoCanCompleteEmpty() {
        StepVerifier.create(Mono.empty())
            .verifyComplete();
    }
}
```

Tests for Flux verify multiple elements in order:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class FluxCardinalityTest {
    @Test
    void fluxEmitsManyValues() {
        StepVerifier.create(Flux.range(1, 3))
            .expectNext(1, 2, 3)
            .verifyComplete();
    }
}
```

Include tests for edge cases: an empty Flux, an error Mono, `next()` canceling after the first element, `singleOrEmpty()` failing when two elements are present, and `collectList()` emitting an empty list rather than completing empty. These tests confirm that the API expresses the exact cardinality intended by the business domain.

## Common Misconceptions

**Assuming Mono always has a value.** Mono can emit 0 or 1 element; `Mono.empty()` is a valid case.

**Assuming Flux always has many elements.** Flux can also be empty or emit only one element. It simply allows 0..N cardinality.

**Assuming Mono and Flux dictate synchronous vs. asynchronous execution.** The two types describe cardinality. A source can emit synchronously on the subscribing thread or asynchronously on another scheduler.

**Using `next()` when uniqueness must be verified.** `next()` takes the first element and cancels the rest. Use `singleOrEmpty()` if you need to detect when more than one result exists.

**Using `collectList()` for an infinite source.** The list will keep accumulating elements and can cause unbounded memory growth. Use batching/windowing or element-by-element processing instead.

**Passing `null` into `Mono.just`.** Reactive Streams does not allow `null` in `onNext`. Use `justOrEmpty` or represent absence with an explicit data type.

**Calling `block()` inside a pipeline.** Blocking can occupy processing threads and cause deadlocks or reduced throughput. Compose Publishers with operators and only block at controlled imperative boundaries.

**Assuming no source runs without subscribing.** Many Reactor sources are lazy, but Java expressions passed to `just` or Publisher-creating calls may already be evaluated at assembly time. Distinguish creating a Publisher from executing the source.

## Self-Check

1. How do the cardinalities of `Mono<T>` and `Flux<T>` differ?
2. Why is `Mono.empty()` a valid result even though it emits no `onNext`?
3. What different terminal signals do `Flux.empty()`, `Flux.error(...)`, and `Flux.never()` have?
4. When should you use `Flux.next()` and when should you use `singleOrEmpty()`?
5. Why does `collectList()` produce `Mono<List<T>>` and why can it be dangerous with an infinite source?
6. What does `Mono<Void>` represent, and why can it still terminate with an error?
7. Does cardinality determine whether a source is hot/cold or which thread it runs on?
8. How is backpressure expressed when a Subscriber consumes a multi-element Flux?

By choosing `Mono` for zero-to-one sources and `Flux` for zero-to-many sources, API signatures clearly express how many results can appear. Pairing the right cardinality with operators such as `next`, `singleOrEmpty`, `collectList`, and `flatMapMany` keeps Reactor pipelines readable, testable, and faithful to their data contracts.
