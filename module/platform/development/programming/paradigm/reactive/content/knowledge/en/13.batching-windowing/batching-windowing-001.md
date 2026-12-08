# `reduce`: Aggregating Results After the Source Completes

In **REACTIVE_PROGRAMMING**, `Flux` represents a stream that can emit multiple elements over time, while `Mono` represents a result with at most one element. When you need to compute a sum, count records, find the maximum value, or produce a summary from the entire stream, you can use Reactor's `reduce` operator.

`reduce` receives each element from upstream, updates an accumulated value, and only emits the final result when the source completes normally. Therefore, the result of `Flux.reduce(...)` is a `Mono`: it holds a single aggregated value after processing the entire source, or can be empty depending on the overload and the source state.

## 1. How reduce accumulates data

You can think of `reduce` as a fold operation over the elements of a stream. At each step, the operator takes the current accumulated value and the next element, and produces a new accumulated value.

```text
Source:      2 ---- 4 ---- 6 ---- onComplete
              \      \      \
Value:         0 ->  2 ->  6 -> 12
                              |
                              v
                         Mono(12)
```

With a seed of `0`, the addition is performed sequentially:

1. Start with the accumulator at `0`.
2. Receive `2`: compute `0 + 2`, the new accumulator is `2`.
3. Receive `4`: compute `2 + 4`, the new accumulator is `6`.
4. Receive `6`: compute `6 + 6`, the new accumulator is `12`.
5. When the source emits `onComplete`, `reduce` emits `12` and then completes the resulting `Mono`.

In Reactor:

```java
Mono<Integer> total = Flux.just(2, 4, 6)
    .reduce(0, Integer::sum);
```

`Integer::sum` is the accumulator function: it takes the current accumulator and the new element, and returns the next accumulator. `reduce` does not emit `2`, `6`, or `12` as intermediate elements to downstream; downstream only receives the final result `12`.

## 2. Two ways to use reduce: with seed and without seed

Reactor provides two common forms:

```java
// With an initial value (seed).
Mono<Integer> withSeed = Flux.just(2, 4, 6)
    .reduce(0, Integer::sum);

// Without a seed; the first element becomes the initial accumulator.
Mono<Integer> withoutSeed = Flux.just(2, 4, 6)
    .reduce(Integer::sum);
```

An important difference appears when the source is empty:

| Source | `reduce(seed, accumulator)` | `reduce(accumulator)` |
|---|---|---|
| Has elements | Accumulate from seed and emit result | Use first element as accumulator and accumulate |
| Empty and completes | Emit seed and complete | Complete empty (`Mono.empty()`) |
| Emits error | Terminate with error | Terminate with error |

Example:

```java
Mono<Integer> emptyWithSeed = Flux.<Integer>empty()
    .reduce(0, Integer::sum);       // emits 0

Mono<Integer> emptyWithoutSeed = Flux.<Integer>empty()
    .reduce(Integer::sum);          // Mono.empty()
```

Choose the overload according to business semantics. If the sum of an empty set is defined as `0`, use a seed of `0`. If having no elements means "no result", the seedless overload allows representing that with `Mono.empty()`.

## 3. Aggregating a business value

The accumulator does not have to be the same data type as the source elements. For example, a stream of orders can be reduced into a total amount and an order count:

```java
record OrderSummary(BigDecimal total, long count) {}

Mono<OrderSummary> summary = orders.reduce(
    new OrderSummary(BigDecimal.ZERO, 0),
    (current, order) -> new OrderSummary(
        current.total().add(order.total()),
        current.count() + 1
    )
);
```

Each `Order` element updates a new `OrderSummary`. After the source completes, downstream receives a single summary. You can continue transforming the result using standard operators:

```java
Mono<BigDecimal> averageOrderValue = summary
    .filter(result -> result.count() > 0)
    .map(result -> result.total()
        .divide(BigDecimal.valueOf(result.count()), 2, RoundingMode.HALF_UP));
```

Here, `filter` excludes the case with no orders before computing the average. Because `summary` uses a seed, an empty source produces `OrderSummary(BigDecimal.ZERO, 0)`; the `filter` condition turns that case into `Mono.empty()`.

Prefer an immutable accumulator as in the example above: each step returns a new value. This prevents multiple subscriptions or other parts of the application from accidentally sharing and mutating the same accumulated object.

## 4. Using reduceWith when the accumulator needs to be created per subscription

If the accumulator is a mutable object, such as an `ArrayList`, a new instance must be created for each subscription. Reactor has `reduceWith`, which accepts a `Supplier` to create the seed when a subscription starts:

```java
Mono<List<String>> collected = names.reduceWith(
    ArrayList::new,
    (items, name) -> {
        items.add(name);
        return items;
    }
);
```

The `ArrayList::new` supplier creates a separate accumulator for each subscription. This avoids sharing a single mutable seed across multiple subscriptions. However, if the goal is simply to collect all elements into a list, `collectList()` expresses the intent more clearly:

```java
Mono<List<String>> allNames = names.collectList();
```

`reduceWith` is suitable when you need to define a custom accumulator type and update rules. `collectList`, `collectMap`, or specialized collect operators are usually more readable when the result structure is already standard.

## 5. Reduce only emits the result when the source completes

The most important aspect of `reduce` is when it emits the result. It must know there are no more elements before emitting the final value. Therefore, `reduce` is suited for finite sources or sources with a well-defined completion condition.

```java
Flux<Integer> finite = Flux.range(1, 5);

Mono<Integer> sum = finite.reduce(0, Integer::sum);
```

The `Flux.range` source emits five elements and then completes, so `sum` can emit `15`.

With an unbounded source such as `Flux.interval`, without a stopping condition, `reduce` cannot emit a final result:

```java
Mono<Long> neverFinalized = Flux.interval(Duration.ofSeconds(1))
    .reduce(0L, Long::sum);
```

The source keeps emitting so the accumulator keeps changing, while the resulting `Mono` keeps waiting for `onComplete`. If you want to aggregate a finite segment of the source, bound it before reducing:

```java
Mono<Long> firstTenTicks = Flux.interval(Duration.ofSeconds(1))
    .take(10)
    .reduce(0L, Long::sum);
```

`take(10)` causes upstream to terminate after ten elements; after that, `reduce` emits the sum. If the Subscriber cancels before the source completes, the aggregation does not emit a final value. Cancellation also propagates the stop request upstream to the extent the source supports it.

## 6. Distinguishing reduce from scan and collect

These operators can all accumulate data, but their purposes and outputs differ:

| Operator | Output | When does it emit? | Use cases |
|---|---|---|---|
| `reduce` | `Mono<A>` | One result after the source completes | Sum, min/max, final statistics |
| `scan` | `Flux<A>` | Emits the accumulator after each element | Tracking running totals or progress state |
| `collectList` | `Mono<List<T>>` | One list after the source completes | Need to keep all elements to process together |
| `collectMap` | `Mono<Map<K,V>>` | One map after the source completes | Grouping elements by key |

Example comparing `reduce` and `scan`:

```java
Flux<Integer> source = Flux.just(1, 2, 3);

Mono<Integer> finalTotal = source.reduce(0, Integer::sum);
// Result: 6

Flux<Integer> runningTotals = source.scan(0, Integer::sum);
// Result: 0, 1, 3, 6
```

`scan` emits the accumulated state step by step, whereas `reduce` only emits the final sum. If you need to update a UI or metrics by progress, `scan` may be more appropriate. If you only need the final result, `reduce` avoids emitting intermediate values.

`collectList` keeps every element in memory until the source completes. `reduce` can use nearly constant memory if the accumulator only keeps a fixed summary metric, such as a count or a sum. Actual memory usage depends on the accumulator type: if the accumulator itself retains all elements, `reduce` can also consume memory proportional to the source size.

## 7. Behavior when the source errors or does not complete

`reduce` only produces a final result upon receiving `onComplete`. Other cases have specific behaviors:

- **Empty source:** the overload with a seed emits the seed; the seedless overload completes empty.
- **Source emits error:** the resulting `Mono` terminates with `onError`; a partial accumulator is not emitted as a successful result.
- **Source does not complete:** the accumulator continues to be updated, but no final value is emitted.
- **Subscriber cancels:** the pipeline stops via the cancellation mechanism; there is no final aggregated result.

If you want to recover from errors, you need to explicitly decide whether partial data is acceptable. For example, placing `onErrorResume` before `reduce` can replace a source error with a fallback Publisher and then aggregate that Publisher. Placing `onErrorResume` after `reduce` handles errors of the entire aggregation. The two positions represent two different policies.

Do not assume by default that the current accumulator is a valid result when the source fails. If the business logic requires partial aggregation, represent that explicitly with a data structure carrying a completion/error status or a tested recovery policy.

## 8. Notes on ordering, numeric computation, and side effects

`reduce` processes elements in the order of signals emitted by upstream. For integer addition, the order does not change the mathematical result unless overflow occurs. For non-commutative or non-associative operations such as subtraction, ordering directly affects the result.

```java
Mono<Integer> subtraction = Flux.just(10, 3, 2)
    .reduce((left, right) -> left - right);
// Computed in order: (10 - 3) - 2 = 5
```

With bounded integer types, a sum can overflow. Choose a data type with a sufficient range, check for overflow, or use `BigInteger`/`BigDecimal` when business rules require it. With floating-point numbers, rounding errors can appear when summing many values.

The accumulator should focus on computing the new value. Avoid sending emails, writing to a database, or mutating external state inside the accumulator function. Side effects may be re-executed when the Publisher is subscribed to multiple times or when the pipeline is retried. If an asynchronous operation is part of the business logic, bring that Publisher into the pipeline using an appropriate composition operator before or after the aggregation step as required.

## 9. Testing reduce with StepVerifier

`StepVerifier` helps verify the final value and the completion signal:

```java
StepVerifier.create(Flux.range(1, 5).reduce(0, Integer::sum))
    .expectNext(15)
    .verifyComplete();
```

Testing an empty source for both overloads:

```java
StepVerifier.create(Flux.<Integer>empty().reduce(0, Integer::sum))
    .expectNext(0)
    .verifyComplete();

StepVerifier.create(Flux.<Integer>empty().reduce(Integer::sum))
    .verifyComplete();
```

Testing errors confirms that a partial accumulator is not emitted as a successful result:

```java
StepVerifier.create(
        Flux.concat(
            Flux.just(1, 2),
            Flux.<Integer>error(new IllegalStateException("source failed"))
        )
            .reduce(0, Integer::sum)
    )
    .expectErrorMessage("source failed")
    .verify();
```

For a non-terminating source, limit the observation time and cancel the subscription so the test terminates:

```java
StepVerifier.create(Flux.<Integer>never().reduce(0, Integer::sum))
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(100))
    .thenCancel()
    .verify();
```

In a project, also test multiple subscriptions if the accumulator is mutable, overflow if the value range is bounded, and recovery policies if the source can emit errors.

## 10. When to choose reduce?

- Use `reduce(seed, accumulator)` when you need a single result and have a clear default value for an empty source.
- Use `reduce(accumulator)` when you need a result starting from the first element and want to represent an empty source with `Mono.empty()`.
- Use `reduceWith` when you need to create a separate accumulator per subscription, especially with mutable accumulators.
- Use `scan` when you need to emit intermediate accumulated states.
- Use `collectList` or other collect operators when you need to retain all elements or group into a standard structure.
- Bound unbounded sources with `take`, a stopping condition, or a window before using `reduce` if a final result is needed.
- Keep the accumulator pure, guard against overflow, and separately test empty sources, errors, and cancellation.

`reduce` is a stream-ending aggregation: it consumes elements, updates an accumulator, and emits a single result only when the source Publisher completes normally. Understanding the seed, empty state, errors, and differences from `scan` helps you choose the right operator, control memory, and produce results with clear meaning in a Reactor pipeline.
