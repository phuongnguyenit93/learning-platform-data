# `scan`: Emitting Accumulated State After Each Element

In many data streams, each new element needs to be combined with state computed from preceding elements. For example, a dashboard may want to display increasing total revenue, an inventory tracker needs to know the remaining stock after each transaction, or a log processor may want to emit the number of events read so far. Reactor has the `scan` operator to produce and emit the accumulated state after each element, rather than returning only the final result.

This lesson belongs to the **Batching and Windowing** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is how `scan` maintains state across signals, chooses an initial value, and coordinates with batching/windowing.

After this lesson, you will be able to:

- Use `scan` to emit accumulated results after each element of a `Flux`.
- Distinguish between `scan` with a seed, `scan` without a seed, and `scanWith`.
- Explain why `scan` differs from `reduce` and `collect`.
- Place `scan` before or after filtering operators to control the meaning of the state.
- Reset state for each batch or window.
- Test seed values, accumulation order, errors, and cancellation with `StepVerifier`.

## 1. From individual events to running state

Suppose a stream records the amounts of transactions:

```java
Flux<Long> amounts = Flux.just(120_000L, 80_000L, 50_000L);
```

If we want to know the total amount after each transaction, we need to add each new value to the existing total. With `scan`, we can write:

```java
Flux<Long> runningTotals = amounts
    .scan(0L, Long::sum);
```

The emitted output is:

```text
0
120000
200000
250000
```

The value `0` is the seed, i.e., the initial state. Then, each upstream element produces a new state by applying the accumulator to the current state and the newly received element.

With `scan(seed, accumulator)`, the process can be visualized as follows:

```text
Seed = 0
       |
       v
  + 120000  ---> 120000
       |
       v
  +  80000  ---> 200000
       |
       v
  +  50000  ---> 250000
```

`scan` emits the seed state first, and then emits each updated state. Therefore, if the business logic only needs the state after each input element, you can skip the seed with `skip(1)`:

```java
Flux<Long> totalsAfterEachTransaction = amounts
    .scan(0L, Long::sum)
    .skip(1);
```

In that case, the output is `120000`, `200000`, `250000`.

## 2. `scan` with a seed

The seed is the initial state that the accumulator uses before receiving the first element. Choose the seed based on business meaning, not just data type.

```java
Flux<Integer> inventoryChanges = Flux.just(5, -2, 4, -1);

Flux<Integer> stockLevels = inventoryChanges
    .scan(10, (currentStock, change) -> currentStock + change);
```

Result:

| Emission order | State | Meaning |
|---:|---:|---|
| 0 | 10 | Initial stock (seed). |
| 1 | 15 | Received 5. |
| 2 | 13 | Issued 2. |
| 3 | 17 | Received 4. |
| 4 | 16 | Issued 1. |

The accumulator has the form `(state, element) -> newState`. In the inventory example, `currentStock` is the previous state, and `change` is the new event. The returned value becomes the state for the next computation and is also emitted downstream.

### Using a structured state type

When the state consists of multiple fields, model it with a record or class rather than combining separate loose values.

```java
record SalesState(long transactionCount, long totalAmount) {
    static SalesState initial() {
        return new SalesState(0, 0);
    }

    SalesState add(long amount) {
        return new SalesState(
            transactionCount + 1,
            totalAmount + amount
        );
    }
}

Flux<SalesState> states = amounts
    .scan(SalesState.initial(),
        (state, amount) -> state.add(amount));
```

An immutable record ensures each step creates a new state. Subscribers can observe an emitted state without worrying about the accumulator continuing to mutate that same object after emission.

If you want to emit only the states after transactions, skip the seed:

```java
Flux<SalesState> statesAfterTransactions = amounts
    .scan(SalesState.initial(), SalesState::add)
    .skip(1);
```

Note: `skip(1)` drops the first element emitted by `scan`, which is the seed. If upstream is empty, `scan` with a seed still emits the seed and then completes; after `skip(1)`, the result will be empty.

## 3. `scan` without a seed

The `scan(BiFunction)` overload does not take a separate initial state. The first element of the source becomes the initial state and is emitted as is. Subsequent elements are combined with the current state.

```java
Flux<Integer> values = Flux.just(3, 5, 2);

Flux<Integer> cumulative = values
    .scan(Integer::sum);
```

Result:

```text
3
8
10
```

Here there is no `0` at the beginning. `3` is both the first element of the source and the first accumulated state. The seedless overload is appropriate when the first input value is already a valid state to begin computing from.

Comparing the two approaches:

| Source | Usage | Result |
|---|---|---|
| `Flux.just(3, 5, 2)` | `scan(Integer::sum)` | `3, 8, 10` |
| `Flux.just(3, 5, 2)` | `scan(0, Integer::sum)` | `0, 3, 8, 10` |
| `Flux.empty()` | `scan(Integer::sum)` | Empty, no seed to emit. |
| `Flux.empty()` | `scan(0, Integer::sum)` | `0`, then completes. |

When using the overload with a seed, remember that the seed is also an output element. This affects the number of elements downstream receives and must be accounted for in `StepVerifier`, `skip`, `take`, or other stream composition operators.

## 4. `scanWith`: creating a new seed for each subscription

`scan(seed, accumulator)` receives a specific seed object at pipeline assembly time. If the seed is mutable and reused across multiple subscriptions, those subscriptions risk sharing the same initial state object.

`scanWith` accepts a supplier to create the seed when a subscription starts:

```java
Flux<SalesState> states = amounts
    .scanWith(SalesState::initial, SalesState::add);
```

The supplier is invoked for each subscription, giving each subscriber its own initial state. This is the right choice when the seed needs to be created dynamically or is a mutable object with a per-subscription lifecycle.

An example with a mutable accumulator to illustrate the seed lifecycle:

```java
final class MutableCounter {
    private long count;

    void increment() {
        count++;
    }

    long value() {
        return count;
    }
}

Flux<Long> counts = Flux.just("A", "B", "C")
    .scanWith(MutableCounter::new, (state, ignored) -> {
        state.increment();
        return state;
    })
    .map(MutableCounter::value);
```

In practice, prefer immutable state like the record in the previous section. The mutable example only serves to show why a supplier creating a separate seed is needed; do not emit the same mutable object and then continue mutating it, because a subscriber might hold a reference to the object and see values modified later.

## 5. How does `scan` differ from `reduce` and `collect`?

All three operators can maintain state while consuming a source, but they emit different results.

```java
Flux<Integer> source = Flux.just(1, 2, 3, 4);

Flux<Integer> eachState = source.scan(0, Integer::sum);
Mono<Integer> finalState = source.reduce(0, Integer::sum);
Mono<List<Integer>> allValues = source.collectList();
```

| Operator | Output | Emission timing |
|---|---|---|
| `scan` | `Flux` of intermediate states | After the seed and after each element. |
| `reduce` | `Mono` of a single final result | When the source completes normally. |
| `collectList` | `Mono<List<T>>` containing the elements | When the source completes normally. |

For `source` above:

- `eachState`: `0, 1, 3, 6, 10`.
- `finalState`: `10`.
- `allValues`: `[1, 2, 3, 4]`.

If you need to update a dashboard after each transaction, `scan` fits because downstream receives progressive states. If you only need the final total to save a report, `reduce` is usually cleaner. If you need to collect all elements into a list, use `collectList`; note that it retains all elements in memory until the source completes.

## 6. Placing `scan` before or after `filter`?

Like other transformations, the position of `scan` in the pipeline changes the meaning of the state.

```java
Flux<Integer> changes = Flux.just(10, -3, 7, -2);

// Compute state from all events, then emit only positive states.
Flux<Integer> positiveStates = changes
    .scan(0, Integer::sum)
    .filter(state -> state > 0);

// Drop negative events first, then accumulate.
Flux<Integer> positiveChangesOnly = changes
    .filter(change -> change > 0)
    .scan(0, Integer::sum);
```

The results differ:

| Operator placement | Result | Meaning |
|---|---|---|
| `scan` then `filter` | `10, 14, 12` | The state still includes negative changes; only non-positive states are hidden from the output. |
| `filter` then `scan` | `0, 10, 17` | Negative events are excluded from the calculation, so the state does not reflect all transactions. |

In the second example, the seed `0` is still emitted by `scan` before receiving positive elements. If you want to emit state only after each retained change, you can add `skip(1)`.

Determine whether you want to exclude events from the calculation or merely hide certain states from downstream. These are two different requirements.

## 7. Using `scan` in batching and windowing

`scan` maintains state across the entire subscription. If the state needs to be reset for each batch or each time window, place a `scan` inside each inner Publisher created by `window`.

For example, split events into batches of 3 elements and compute a separate running total for each batch:

```java
Flux<Integer> values = Flux.just(2, 4, 1, 5, 3, 2, 7);

Flux<Integer> batchTotalsProgress = values
    .window(3)
    .concatMap(batch -> batch
        .scan(0, Integer::sum)
        .skip(1));
```

Result:

```text
2
6
7
5
8
10
7
```

State starts over from `0` in each window. With the first batch `[2, 4, 1]`, the states are `2, 6, 7`; the next batch `[5, 3, 2]` produces `5, 8, 10`; the final element `7` produces state `7` in the last window.

If you want to emit only the final sum of each batch, you can use `reduce` inside each window:

```java
Flux<Integer> batchTotals = values
    .window(3)
    .concatMap(batch -> batch.reduce(0, Integer::sum));
```

The difference is that `scan` emits progress within each batch, while `reduce` only emits the final result after the batch completes. `concatMap` processes the windows sequentially; if you use another combining operator, explicitly determine whether windows are allowed to be processed concurrently.

## 8. Ordering, concurrency, and backpressure

The `scan` accumulator depends on the order in which the operator receives elements. If upstream is a source with a deterministic order, the state is computed in that order. If upstream combines multiple sources with `merge`, elements may interleave based on arrival time; the accumulated result reflects the actual observed order.

Example:

```java
Flux<Event> merged = Flux.merge(sourceA, sourceB);

Flux<State> states = merged
    .scan(State.empty(), State::apply);
```

If business ordering matters, include a sequence number or sort key in the events and reorder them at an appropriate boundary before computing state. Do not assume `scan` automatically imposes a global order on concurrent sources.

`scan` is an element-by-element state transformation that emits progressive results; it does not buffer the entire stream. Downstream demand still participates in regulating the subscription according to the Reactive Streams contract. However, the accumulator is called for every upstream element processed, so keep the computation brief and avoid blocking I/O inside the accumulator.

Do not use the accumulator to perform unrepeatable or uncontrolled side effects. Retries or multiple subscriptions can re-run the computation. Keep the accumulator pure whenever possible, and place side effects in an explicit location such as `doOnNext` or in a separate processing step with a retry/idempotency policy.

### Errors in the accumulator

If the accumulator throws an exception, the pipeline terminates with `onError`. States already emitted before the error were still observed by downstream; no further states follow the error.

```java
Flux<Integer> safeDivision = Flux.just(100, 2, 0, 5)
    .scan(1, (state, divisor) -> state / divisor);
```

The example above can error upon encountering division by `0`. If this is a recoverable business case, validate the data inside the accumulator or move validation into an explicit step before updating state. Do not swallow exceptions broadly, as that can corrupt the accumulated state.

## 9. Testing `scan` with StepVerifier

`StepVerifier` verifies both the seed and each intermediate state.

### Testing scan with a seed

```java
StepVerifier.create(
        Flux.just(1, 2, 3).scan(0, Integer::sum)
    )
    .expectNext(0, 1, 3, 6)
    .verifyComplete();
```

### Testing scan without a seed

```java
StepVerifier.create(
        Flux.just(1, 2, 3).scan(Integer::sum)
    )
    .expectNext(1, 3, 6)
    .verifyComplete();
```

### Testing an empty source

```java
StepVerifier.create(
        Flux.<Integer>empty().scan(10, Integer::sum)
    )
    .expectNext(10)
    .verifyComplete();

StepVerifier.create(
        Flux.<Integer>empty().scan(Integer::sum)
    )
    .verifyComplete();
```

This test clarifies the difference between the seeded and seedless overloads. With the seeded overload, the initial state is emitted even when upstream is empty; the seedless overload has no element to initialize the state.

### Testing per-window reset

```java
StepVerifier.create(
        Flux.just(1, 2, 3, 4)
            .window(2)
            .concatMap(window -> window.scan(0, Integer::sum).skip(1))
    )
    .expectNext(1, 3, 3, 7)
    .verifyComplete();
```

The two windows respectively produce running totals `1, 3` and `3, 7`. The test confirms that the seed is reset when moving to a new window.

### Testing errors and cancellation

```java
StepVerifier.create(
        Flux.just(1, 2, 0, 4)
            .scan(100, (state, value) -> state / value)
    )
    .expectNext(100, 100, 50)
    .expectError(ArithmeticException.class)
    .verify();
```

When you need to verify that cancellation stops the source, you can attach `doOnCancel` to upstream or use `TestPublisher` to control emission in tests.

## 10. Common mistakes

| Incorrect practice | Consequence | Resolution |
|---|---|---|
| Forgetting that the seed is emitted | Downstream receives an extra initial-state element. | Use `skip(1)` if you only need states after input elements. |
| Using `scan` when only the final sum is needed | Emits many unnecessary intermediate states. | Use `reduce` for a single final result. |
| Using seedless `scan` when an independent initial state is needed | No state to emit when the source is empty. | Use the overload with a seed. |
| Sharing a mutable seed across multiple subscribers | State may be unintentionally shared. | Prefer immutable state or use `scanWith` to create a separate seed. |
| Placing `filter` on the wrong side of `scan` | Unintentionally drops events from calculation or only hides states. | Decide clearly whether filtering applies to inputs or output states. |
| Assuming `scan` orders merged sources | State depends on actual arrival order, which may vary across runs. | Use sequence numbers and explicit ordering rules if needed. |
| Performing blocking I/O in the accumulator | Blocks the signal-processing thread and slows down the pipeline. | Only compute state in the accumulator; separate I/O into a step with an appropriate scheduler. |

## 11. Checklist before using `scan`

- What is the initial state, and should the seed be emitted downstream?
- Should `scanWith` be used to create a separate seed for each subscription?
- Does the accumulator create a new state or mutate an already emitted object?
- Do you need to emit every intermediate state or only the final result?
- Where are `filter`, `flatMap`, `merge`, or `window` placed relative to `scan`?
- Is the upstream element order stable and aligned with the business meaning?
- Should state reset per subscription, per batch, or per window?
- Do tests cover the seed, empty source, errors, cancellation, and ordering?

`scan` is well suited when downstream needs to observe evolving state after each event. Choosing the seed carefully, placing operators in the right positions, and controlling input order keep the accumulated state clear and meaningful. When only the final result is needed, choose `reduce`; when state needs to reset per batch or window, place `scan` inside each inner stream so each group has its own state lifecycle.
