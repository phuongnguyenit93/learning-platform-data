# Counting, Checking Existence, and Stream-Wide Condition Checks

In the **Batching and Windowing** chapter, this lesson covers how to aggregate information from a reactive stream without collecting all elements into a list. Common questions include: how many elements there are, whether the stream has any elements, whether it contains a specific value, whether at least one element satisfies a condition, and whether all elements satisfy a condition.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Reactor's aggregation operators answer those questions with a resulting publisher while preserving the pipeline's error propagation and subscription cancellation capabilities.

## 1. From multi-element Flux to a single-result Mono

A `Flux<T>` can emit zero, one, or many elements. When you need to count or check conditions across the whole stream, Reactor typically returns a `Mono` holding the aggregated result:

| Question | Operator | Return type |
|---|---|---|
| How many elements are there? | `count()` | `Mono<Long>` |
| Does the stream have at least one element? | `hasElements()` | `Mono<Boolean>` |
| Does the stream contain this value? | `hasElement(value)` | `Mono<Boolean>` |
| Does any element satisfy the condition? | `any(predicate)` | `Mono<Boolean>` |
| Do all elements satisfy the condition? | `all(predicate)` | `Mono<Boolean>` |

These operators do not return a result immediately when assembling the pipeline. They return a result publisher; the `Mono`'s value is only emitted once upstream processing provides enough information to conclude.

Example:

```java
Mono<Long> numberOfOrders =
    orderRepository.findAll()
        .count();

Mono<Boolean> hasOrders =
    orderRepository.findAll()
        .hasElements();
```

Both are reactive pipelines. Do not call `block()` to retrieve the result in the middle of another pipeline; instead, chain with `map`, `flatMap`, `filter`, or return the `Mono` to the caller.

## 2. Counting elements with count

`count()` counts the elements emitted by upstream and returns a `Mono<Long>`. The result is emitted after the source completes normally.

```java
Mono<Long> count =
    Flux.range(1, 5)
        .count();
```

Upon subscribing, `count` emits `5L` and then completes. The result type is `Long`, not `Integer`.

You can count after filtering to answer a specific business question:

```java
Mono<Long> paidOrderCount =
    orderRepository.findAll()
        .filter(Order::isPaid)
        .count();
```

The pipeline only counts paid orders. Each element is checked by `filter`; elements that do not match the condition are not counted.

Another example is counting records in a given state:

```java
Mono<Long> activeUserCount =
    userRepository.findAll()
        .filter(User::isActive)
        .count();
```

### count requires the source to complete

To know the total element count, `count()` must reach the end of the source. For a finite stream, that happens after the last element. For a never-completing source like `Flux.interval(...)`, `count()` likewise does not emit a final count unless there is an operator that bounds or cancels the source.

```java
Mono<Long> firstTenTicks =
    Flux.interval(Duration.ofSeconds(1))
        .take(10)
        .count();
```

Here `take(10)` limits the source to ten elements, so `count()` can emit the result after ten ticks are received and the source terminates.

Do not use `count()` just to check whether a stream has any elements. If you only need to know whether at least one element exists, `hasElements()` can conclude early after the first element.

### Counting is not the same as collecting

`count()` only keeps the count, whereas `collectList()` keeps the elements in a list. When data is large, counting is usually much more memory-efficient:

```java
Mono<Long> total = events.count();

// Only use when you genuinely need to keep all elements:
Mono<List<Event>> allEvents = events.collectList();
```

Both must wait for the source to complete to emit the final result. However, `collectList()` stores every element, whereas `count()` only needs a counter.

## 3. Checking whether a stream has elements with hasElements

`hasElements()` returns a `Mono<Boolean>` indicating whether upstream emitted at least one element.

```java
Mono<Boolean> hasAnyEvent =
    eventRepository.findRecentEvents()
        .hasElements();
```

- If upstream emits at least one `onNext`, the result is `true`.
- If upstream completes without emitting any elements, the result is `false`.
- If upstream emits an error before a conclusion can be reached, the error is propagated downstream rather than converted to `false`.

Example with finite sources:

```java
Mono<Boolean> nonEmpty = Flux.just("A", "B").hasElements();
Mono<Boolean> empty = Flux.<String>empty().hasElements();
```

`nonEmpty` emits `true`; `empty` emits `false`.

This operator can stop upstream early. Upon receiving the first element, Reactor already knows the answer is `true`, so there is no need to read the remaining elements. The upstream subscription is cancelled once enough information is available to conclude.

This is very useful with expensive sources or long streams. However, if upstream has side effects tied to traversing every element, `hasElements()` does not guarantee that side effects on the remaining elements will run. Only use it when the question is truly "does any element exist?".

## 4. Checking for a specific value with hasElement

`hasElement(value)` checks whether upstream emits an element equal to the passed value. Comparison uses the data type's `equals` rule.

```java
Mono<Boolean> containsAdmin =
    Flux.just("USER", "EDITOR", "ADMIN")
        .hasElement("ADMIN");
```

The result is `true`. If no element equals `"ADMIN"`, the publisher returns `false` after the source completes.

You can check for a product SKU:

```java
Mono<Boolean> productExists =
    productRepository.findAll()
        .map(Product::sku)
        .hasElement(requestedSku);
```

If a matching SKU is found, Reactor can conclude immediately and cancel the upstream subscription. If not found, it must continue until the source completes before concluding `false`.

Note the distinction:

- `hasElements()` asks whether the stream has any elements at all.
- `hasElement(value)` asks whether the stream has an element equal to that exact value.

For custom objects, make sure `equals` is properly defined if using `hasElement` for content comparison. If you need to check a single property or a complex rule, `any(predicate)` is usually more appropriate.

## 5. Checking whether at least one element satisfies a condition with any

`any(predicate)` emits `true` if at least one element makes the predicate return `true`. If the source completes with no matching element, it emits `false`.

```java
Mono<Boolean> hasOverdueOrder =
    orderRepository.findAll()
        .any(Order::isOverdue);
```

If an overdue order is found, Reactor can conclude immediately. Subsequent elements do not need to be read to answer this question.

Example checking if any order exceeds a value threshold:

```java
Mono<Boolean> hasLargeOrder =
    orderRepository.findAll()
        .any(order ->
            order.total().compareTo(new BigDecimal("10000000")) > 0
        );
```

The predicate in `any` is a synchronous function taking an element and returning a Boolean. If the condition requires calling an asynchronous service, do not call `block()` inside the predicate; switch to an asynchronous pipeline and combine results as needed.

On an empty stream, `any` returns `false`, because no element exists that satisfies the condition:

```java
Mono<Boolean> anyOnEmpty =
    Flux.<Integer>empty()
        .any(value -> value > 0);
```

The result is `false`.

## 6. Checking whether all elements satisfy a condition with all

`all(predicate)` checks every element of upstream. The result is `true` if every element makes the predicate return `true`; if an element fails the condition, the result is `false`.

```java
Mono<Boolean> allOrdersPaid =
    orderRepository.findAll()
        .all(Order::isPaid);
```

If there is one unpaid order, the result is `false`. If every order is paid and the source completes, the result is `true`.

Example checking whether all scores fall within a valid range:

```java
Mono<Boolean> allScoresValid =
    scoreRepository.findAll()
        .all(score -> score >= 0 && score <= 100);
```

### Empty sources and vacuous truth

An important point: `all(predicate)` returns `true` if the source is empty. No element violates the condition, so the proposition "all elements satisfy the condition" is considered true.

Meanwhile, `any(predicate)` on an empty source returns `false`, because no element satisfies the condition.

| Operator | Empty source | Meaning |
|---|---:|---|
| `count()` | `0L` | No elements to count |
| `hasElements()` | `false` | No elements exist |
| `hasElement(value)` | `false` | Value not found |
| `any(predicate)` | `false` | No element satisfies the condition |
| `all(predicate)` | `true` | No element violates the condition |

If business rules require "there must be at least one record and all records must be valid", using `all` alone is not enough. Combine it with an existence check:

```java
Mono<Boolean> nonEmptyAndAllValid =
    records.hasElements()
        .flatMap(hasRecords -> {
            if (!hasRecords) {
                return Mono.just(false);
            }

            return records.all(this::isValid);
        });
```

This example assumes `records` is a cold publisher that can be re-subscribed to perform two passes. If the source can only be consumed once or re-subscribing causes side effects, share or redesign the source so data is not accidentally read twice. Another option is to aggregate both pieces of information in a single pass using `reduce` or `collect` with an appropriate accumulator state.

### all can also conclude early

Upon encountering the first element that fails the predicate, the result is definitely `false`; Reactor does not need to keep reading to answer. Thus `all` can cancel upstream early just like `any`, with the opposite stopping condition:

- `any` stops when it finds an element satisfying the condition.
- `all` stops when it finds an element not satisfying the condition.

If no decisive element appears, both must wait for the source to complete.

## 7. Comparing checks and choosing the right operator

Some questions can be expressed in multiple ways, but the operator choice affects how much data is traversed and the semantics of the pipeline.

| Goal | Suitable expression | Behavior |
|---|---|---|
| Count all elements | `flux.count()` | Traverses until the source completes |
| Only know whether elements exist | `flux.hasElements()` | Can stop at the first element |
| Find a value equal to an object | `flux.hasElement(value)` | Can stop when the value is found |
| Check if an element satisfies a predicate | `flux.any(predicate)` | Can stop at the first true result |
| Check if all elements satisfy a predicate | `flux.all(predicate)` | Can stop at the first false result |

Avoid writing `count().map(count -> count > 0)` just to check if a source has elements. That must wait to count the entire stream, whereas `hasElements()` can answer immediately upon receiving the first element.

Similarly, when checking an existence condition, `any(predicate)` expresses the intent more directly than filtering and collecting all elements:

```java
// Directly answers whether an element satisfying the condition exists
Mono<Boolean> hasInvalidRecord =
    records.any(record -> !record.isValid());

// No need to hold a list just to check whether the list is empty
Mono<Boolean> hasRecords =
    records.hasElements();
```

If you need a list of matching elements for further processing, then `filter` combined with `collectList()` is the right choice. If you only need a Boolean or a number, use the corresponding aggregation operator.

## 8. Errors, cancellation, and sources with side effects

These aggregation operators still follow the Reactive Streams contract:

- If upstream emits `onError` before the aggregation concludes, the resulting `Mono` emits the error.
- Once enough information is available to conclude early, `hasElements`, `hasElement`, `any`, and `all` may cancel the upstream subscription.
- `count()` requires the source to complete to emit the total count; if the source errors, the count is not emitted as a complete result.
- If downstream cancels the resulting `Mono` before a conclusion is reached, cancellation propagates back upstream to the extent the publisher supports it.

For example, if an event stream logs or updates a counter on each element, an existence check may stop the stream before subsequent elements are processed. Do not put mandatory side effects that must run for every element into a pipeline that later uses short-circuiting operators.

With sources that have side effects or can only be consumed once, think carefully before creating multiple aggregations on the same publisher variable. Each subscription may trigger a new read on a cold publisher. If you need multiple statistics from a single read, design a state aggregation in a single pass rather than subscribing separately for each question.

## 9. Combining multiple conditions in a single pass

When you need several pieces of information from the same stream, you can accumulate a statistics object using `reduce`. For example, needing both the total number of orders and whether there is an overdue order:

```java
record OrderSummary(long count, boolean hasOverdue) {}

Mono<OrderSummary> summary =
    orderRepository.findAll()
        .reduce(
            new OrderSummary(0L, false),
            (current, order) -> new OrderSummary(
                current.count() + 1,
                current.hasOverdue() || order.isOverdue()
            )
        );
```

Each element updates the accumulated state. When the source completes, `reduce` emits one `OrderSummary`. On an empty source, the initial value is emitted: `count = 0` and `hasOverdue = false`.

This approach works well when multiple metrics must be computed from a single read. On the other hand, the accumulation logic must be designed carefully so state updates properly and contains no unintended side effects.

If you only need one simple result, do not build a complex accumulator. Using `count`, `hasElements`, `any`, or `all` is easier to read.

## 10. Testing with StepVerifier

`StepVerifier` helps verify Boolean values, counts, and completion signals. Empty-source cases are especially important because `all` has different rules from `any`.

```java
StepVerifier.create(Flux.range(1, 5).count())
    .expectNext(5L)
    .verifyComplete();

StepVerifier.create(Flux.<Integer>empty().count())
    .expectNext(0L)
    .verifyComplete();

StepVerifier.create(Flux.just("A", "B").hasElements())
    .expectNext(true)
    .verifyComplete();

StepVerifier.create(Flux.<String>empty().hasElements())
    .expectNext(false)
    .verifyComplete();

StepVerifier.create(Flux.just("A", "B", "C").hasElement("B"))
    .expectNext(true)
    .verifyComplete();

StepVerifier.create(Flux.range(1, 5).any(value -> value > 4))
    .expectNext(true)
    .verifyComplete();

StepVerifier.create(Flux.range(1, 5).all(value -> value > 0))
    .expectNext(true)
    .verifyComplete();

StepVerifier.create(Flux.range(1, 5).all(value -> value < 5))
    .expectNext(false)
    .verifyComplete();

StepVerifier.create(Flux.<Integer>empty().any(value -> value > 0))
    .expectNext(false)
    .verifyComplete();

StepVerifier.create(Flux.<Integer>empty().all(value -> value > 0))
    .expectNext(true)
    .verifyComplete();
```

You can also test upstream errors:

```java
StepVerifier.create(
        Flux.<Integer>error(new IllegalStateException("source failed"))
            .count()
    )
    .expectErrorMessage("source failed")
    .verify();
```

None of these aggregation operators automatically turns a source error into a default value. If you want a recovery policy, chain `onErrorResume` or `onErrorReturn` after the aggregation and apply it only to the appropriate error types.

## 11. Common mistakes

- **Using `count()` to check existence.** Counting must traverse until the source completes; use `hasElements()` if you only need to know whether any element exists.
- **Confusing `hasElements()` with `hasElement(value)`.** One operator checks if the stream is non-empty, while the other searches for a specific value.
- **Confusing `any` with `all`.** `any` requires at least one matching element; `all` requires no failing element.
- **Forgetting empty-source semantics.** `any` returns false whereas `all` returns true when there are no elements.
- **Assuming checks always traverse the entire source.** `hasElements`, `hasElement`, `any`, and `all` can cancel upstream as soon as the result is determined.
- **Subscribing multiple times to a single-use source.** Each aggregation may create a new subscription; verify source characteristics before reusing it.
- **Ignoring upstream errors.** Aggregations do not automatically treat errors as false, zero, or empty; errors continue propagating downstream.
- **Using aggregations instead of collecting data.** If you need to process elements after filtering, use `filter` and the appropriate operator rather than taking only a Boolean.

## 12. Practice exercise

An order management system needs to compute statistics on a stream of `Order` from a repository. Write publishers to answer the following questions:

1. How many orders are in the stream?
2. Do any orders exist?
3. Are any orders in the `CANCELLED` status?
4. Does any order have a total amount greater than 10 million VND?
5. Are all orders in the `PAID` status?
6. If the source is empty, what are the results of question 3 and question 5? Why?
7. If the source emits an error after some elements, how does each aggregation respond?
8. If you need both the total number of orders and a flag indicating whether there is an overdue order in the same pass, design an accumulated state using `reduce`.

Use `StepVerifier` to test non-empty sources, empty sources, true conditions, false conditions, and upstream errors. For checks that can conclude early, explain when the upstream subscription is cancelled and what impact that has on per-element work.

Choose the operator that matches the question you want to answer: `count` to count everything, `hasElements` to check non-emptiness, `hasElement` to find a specific value, `any` to find at least one element matching a condition, and `all` to confirm no element violates a condition.
