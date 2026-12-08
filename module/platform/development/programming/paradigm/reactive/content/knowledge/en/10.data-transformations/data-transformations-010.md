# Choosing Operators by Output Cardinality, State, and Terminal Signals

In Reactor, a `Mono` or `Flux` pipeline is constructed by chaining operators to transform, filter, combine, and control signals. Many operators produce results that look similar in simple examples, yet differ in output element count, internal state, processing order, and how they behave when the source completes or emits an error. Choosing the right operator helps the pipeline clearly express business intent and control memory cost, concurrency, and subscription lifecycle.

This lesson belongs to the `REACTIVE_PROGRAMMING` module, where learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; they also use `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is reading transformation requirements through three questions: how many outputs does each input element produce, does the operator need to retain state across elements, and what happens to `onComplete`, `onError`, or cancel signals.

## 1. Reading Transformation Requirements Before Choosing an Operator

When designing a step in a pipeline, determine how many outputs can be generated from a single input and how many outputs the entire stream produces.

| Transformation Shape | Outputs per Input | Common Operators | Business Example |
|---|---:|---|---|
| One-to-one | Exactly one if the mapper succeeds | `map` | Normalize a record into a DTO. |
| One-to-zero-or-one | 0 or 1 | `filter`, `handle` | Drop invalid or ineligible records. |
| One-to-many | 0 to many | `flatMap`, `concatMap`, `flatMapSequential` | Expand each order into multiple line items. |
| Many-to-one | One aggregated result after source completes | `reduce`, `collectList`, `count` | Compute sum, collect list, or count records. |
| Many-to-many by group | One result per group or window | `buffer`, `window`, `groupBy` | Process by batch, by time interval, or by key. |
| Observation only | Does not change output count | `doOnNext`, `doOnError`, `doFinally` | Log, measure duration, or update metrics. |
| Wait for completion only | Drops elements, preserves completion/error semantics | `then`, `thenReturn`, `thenMany` | Wait for a save to finish before running the next step. |

Output cardinality is a useful classification dimension, but it is not enough on its own to decide. You also need to check whether the operator retains data across invocations, runs inner publishers concurrently, and forwards or alters terminal signals.

## 2. One-to-One: Using `map` for Synchronous Transformations

`map` receives a value `T` and transforms it into a value `R`. For each incoming `onNext`, the mapper produces one corresponding output value. The operator does not need to keep state across elements.

```java
Flux<Order> orders = orderRepository.findAll();

Flux<OrderSummary> summaries = orders
    .map(order -> new OrderSummary(
        order.id(),
        order.total(),
        order.status()
    ));
```

Choose `map` when the transformation completes immediately inside the mapper call and does not return another `Publisher`. Examples include changing data types, normalizing strings, computing derived fields, or constructing output objects.

`map` does not accept `null` as a reactive element. If data may be absent, represent that case with `Mono.empty()`, `filter`, or an explicit result type such as `Optional` and handle it further. Do not use `map` to call an asynchronous API returning `Mono` or `Flux`, because doing so produces nested publishers like `Flux<Mono<R>>`.

If the mapper throws an exception, the error is turned into an `onError` signal and the pipeline terminates on that error branch, unless a recovery operator follows. `map` does not automatically catch errors to continue with the next element.

## 3. One-to-Zero-or-One: `filter` and `handle`

### `filter`: keep or discard elements

`filter` takes a predicate. If the predicate returns `true`, the element is passed downstream; if it returns `false`, the element is discarded. One input element therefore produces zero or one output element.

```java
Flux<Order> payableOrders = orders
    .filter(order -> order.total().signum() > 0)
    .filter(order -> order.status() == OrderStatus.CONFIRMED);
```

`filter` is appropriate when the decision is simply to keep or drop each element. It does not retain business state across elements. If all elements are discarded, downstream receives `onComplete` without receiving any `onNext`. Consequently, the result can be an empty `Flux`.

For `Mono`, `filter` can also turn a valued `Mono` into `Mono.empty()` when the predicate is not satisfied. Keep this in mind if subsequent operators require data to be present.

### `handle`: filter and transform in one step

`handle` combines the decision to emit or drop an element with transforming the value. Its callback receives the input value and a `SynchronousSink`; the callback may call `next` at most once per input element, or not call it to drop that element. The callback may also complete the stream or emit an error.

```java
Flux<ValidOrder> validOrders = orders.handle((order, sink) -> {
    if (order.id() == null) {
        return;
    }

    if (order.total().signum() < 0) {
        sink.error(new IllegalArgumentException("Negative order total"));
        return;
    }

    sink.next(new ValidOrder(order.id(), order.total()));
});
```

Choose `handle` when per-element logic has multiple branches and needs to both validate conditions and construct a new value. If only filtering, `filter` is easier to read; if only transforming, `map` is clearer. `handle` is not a way to emit multiple elements from one input. When one input must produce multiple results, use a flattening operator such as `flatMap`.

## 4. One-to-Many: Choosing How to Flatten Inner Publishers

When transforming an element returns a `Publisher`, you need to flatten the inner publisher into the main stream. This is when operators such as `flatMap`, `concatMap`, or `flatMapSequential` are used.

### `flatMap`: process inner publishers concurrently

`flatMap` invokes the mapper for each source element, subscribes to the inner publishers, and merges their results. One source element can produce zero, one, or many output elements. Inner publishers can run concurrently, so results may interleave by emission timing.

```java
Flux<OrderLine> lines = orders.flatMap(order ->
    orderLineRepository.findByOrderId(order.id())
);
```

If each order has multiple line items, each `Order` element can produce multiple `OrderLine` elements. If an inner publisher is empty, that source element produces no output.

You can cap the number of concurrently running inner publishers and the prefetch amount:

```java
Flux<InventoryResult> checks = orders.flatMap(
    order -> inventoryClient.check(order),
    8,  // max concurrency
    4   // prefetch from each inner publisher
);
```

`concurrency` limits how many inner publishers are concurrently subscribed to. `prefetch` controls how many elements are requested ahead from each inner publisher. These two parameters affect throughput and in-flight queued data; they do not automatically bound every queue outside the pipeline.

### `concatMap`: process sequentially and preserve order

`concatMap` also maps each element to an inner publisher, but processes the current inner publisher until completion before moving to the next source element. Results preserve source order.

```java
Flux<Receipt> receipts = orders.concatMap(order ->
    receiptService.create(order)
);
```

Choose `concatMap` when operations depend on order or must not run concurrently, such as sequentially writing changes to the same account. In return, a slow inner publisher delays processing subsequent source elements.

### `flatMapSequential`: concurrent yet preserves source order

`flatMapSequential` allows subscribing to and executing inner publishers concurrently, while emitting results in the order of the source elements. If the second inner publisher finishes before the first inner publisher, the second result may have to wait in a buffer.

```java
Flux<EnrichedOrder> enriched = orders.flatMapSequential(
    order -> enrichmentService.enrich(order),
    6,
    2
);
```

Choose this operator when you need concurrency while still preserving output order. Account for the amount of data that may be buffered when an earlier inner publisher is slower than later ones.

### `switchMap`: keep only the result of the latest request

`switchMap` converts each source element into an inner publisher and switches to the newest inner publisher when a new source element arrives. The subscription to the previous inner publisher is cancelled. Late results from the old inner publisher are no longer forwarded downstream.

```java
Flux<SearchResult> results = searchQueries
    .debounce(Duration.ofMillis(250))
    .switchMap(query -> searchService.search(query));
```

This is a suitable choice for autocomplete search as the user keeps typing keywords: results from an old query are no longer useful once a newer query exists. Do not use `switchMap` for operations that must complete, such as recording transactions or processing audit events, because the previous inner publisher can be cancelled whenever the source emits a new element.

### Comparing Flattening Operators

| Operator | Inner Publishers | Result Order | Effect When a New Source Element Arrives |
|---|---|---|---|
| `flatMap` | Can run concurrently. | By arrival timing; can interleave. | Continues subscribing to new inner publishers within concurrency limit. |
| `concatMap` | Processed sequentially. | In source order. | Waits for the previous inner publisher to complete. |
| `flatMapSequential` | Can run concurrently. | In source order. | May buffer early-arriving results while waiting for earlier ones. |
| `switchMap` | Only the latest inner publisher remains active. | Follows the current inner publisher. | Cancels the previous inner publisher when switching to the new one. |

## 5. Many-to-One: Aggregating with `reduce`, `scan`, and `collectList`

When aggregating multiple elements into a single result, decide whether results should be emitted continuously or only after the source completes.

### `reduce`: emit only the final result

`reduce` combines source elements using an accumulator and emits only the final accumulated value when the source completes.

```java
Mono<BigDecimal> total = orderLines
    .map(OrderLine::subtotal)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

With the seeded overload above, an empty source still produces one result equal to the seed (`BigDecimal.ZERO`). With unseeded `reduce(accumulator)`, an empty source produces `Mono.empty()` because there are no elements to accumulate.

`reduce` is suitable when downstream only needs the final result, such as a grand total, maximum value, or an end-of-stream summary object. Because it waits for the source to complete, it does not emit intermediate results.

### `scan`: emit every accumulated state

`scan` also uses an accumulator, but emits each accumulated state as soon as it is computed. With the seeded overload, the seed is emitted first, followed by the accumulated values after each source element.

```java
Flux<BigDecimal> runningTotals = orderLines
    .map(OrderLine::subtotal)
    .scan(BigDecimal.ZERO, BigDecimal::add);
```

If subtotals are `10`, `15`, `5` in order, `scan` emits `0`, `10`, `25`, `30`. This is the right choice when a UI needs to show a running total or a pipeline needs to observe accumulated state over time.

### `collectList`: gather all elements into a list

`collectList` collects every element of a `Flux` into a `List` and emits that list as a `Mono<List<T>>` when the source completes.

```java
Mono<List<OrderLine>> allLines = orderLines.collectList();
```

On an empty source, `collectList` emits an empty list and completes. It therefore differs from unseeded `reduce`, which completes without emitting a value.

`collectList` must retain all elements before emitting a result. Do not use it on an infinite stream or an unboundedly large stream, because the list will keep growing and consuming memory. For large datasets, process in batches with `buffer(n)` or persist/write incrementally.

### Choosing an Aggregation Approach

| Operator | Emitted Values | Emission Timing | Empty Source |
|---|---|---|---|
| `reduce(seed, accumulator)` | One final value | When source completes | Emits seed. |
| `reduce(accumulator)` | At most one final value | When source completes | `Mono.empty()`. |
| `scan(seed, accumulator)` | Seed and accumulated states | After each accumulation step | Emits seed then completes. |
| `collectList()` | One list containing all elements | When source completes | Emits empty list. |
| `count()` | One count | When source completes | Emits `0`. |

## 6. Grouping and Batching: `buffer`, `window`, and `groupBy`

When multiple elements need to be processed in groups, choose an operator based on the output group representation.

### `buffer`: gather elements into collections

`buffer(n)` collects up to `n` elements into a list and emits that list. Each output is a collection, so the number of outputs is typically smaller than the number of input elements.

```java
Flux<List<Event>> batches = events.buffer(100);

batches.concatMap(batch -> batchRepository.saveAll(batch));
```

With time-based overloads, `buffer(Duration)` collects elements over a time interval. Size and time limits can be combined when flushing on whichever comes first is needed. Consider leftover elements at the end of the stream: when the source completes, a partially filled buffer with elements is still emitted as a final batch.

### `window`: split into inner streams

`window(n)` splits the source into inner `Flux` streams, each window containing up to `n` elements. Unlike `buffer`, the output element is an inner publisher, not an already-collected collection.

```java
Flux<Flux<Event>> windows = events.window(100);

windows.concatMap(window ->
    window.collectList().flatMap(batchRepository::saveAll)
);
```

`window` is suitable when each group should be processed using reactive operators without necessarily collecting all elements into a collection at the grouping step. However, windows still need to be consumed; creating too many windows or processing them concurrently without limits can still accumulate work.

### `groupBy`: group by key

`groupBy` creates a `GroupedFlux` for each distinct key. Example:

```java
Flux<GroupedFlux<String, OrderEvent>> byCustomer =
    orderEvents.groupBy(OrderEvent::customerId);

byCustomer.flatMap(group ->
    group.concatMap(this::updateCustomerState)
);
```

Each group has its own stream, allowing sequential processing per customer while different customers can be processed concurrently. The number of distinct keys can grow large, so control the group count and how they are consumed. Do not hold every `GroupedFlux` indefinitely or leave a group unsubscribed while the source keeps emitting data.

## 7. Transforming Signals When the Source Is Empty or Terminates

Some operators are chosen not for ordinary output cardinality, but for how they handle the absence of elements.

### `defaultIfEmpty`: provide a default value

`defaultIfEmpty(value)` emits a default value if the source completes without emitting any elements.

```java
Mono<User> user = userRepository.findById(userId)
    .defaultIfEmpty(User.anonymous());
```

This operator only handles empty completion. If the repository emits `onError`, the error still propagates downstream; `defaultIfEmpty` is not an error-catching mechanism.

### `switchIfEmpty`: switch to an alternative source

`switchIfEmpty` subscribes to an alternative publisher if the original source completes with no elements.

```java
Mono<Product> product = productRepository.findById(id)
    .switchIfEmpty(productApi.fetchById(id));
```

The alternative publisher is only used when the first source is empty. If the fallback API call needs to be created lazily, wrap it in `Mono.defer` to avoid eager execution during pipeline assembly.

### `take`: limit element count and terminate early

`take(n)` forwards at most the first `n` elements and then completes downstream. Once enough elements have been received, the operator cancels the upstream subscription to stop requesting further data.

```java
Flux<Event> firstEvents = eventSource.take(10);
```

`take` is useful when only a sample or bounded number of elements is needed. Cancelling upstream is a control signal from downstream; it is neither `onComplete` nor `onError` sent from upstream. Ensure the source handles cancellation to stop resources and background work.

## 8. Terminal Signals: Completion, Error, and Cancellation

Reactive Streams defines a signal sequence consisting of `onSubscribe`, zero or more `onNext` signals, and then at most one terminal signal: `onComplete` or `onError`. After a terminal signal, the publisher must not send any further data signals for that subscription.

Cancel plays a different role: the subscriber calls `cancel()` on the subscription to request stopping data delivery. Cancel is not a downstream terminal signal; nor does the publisher send `onComplete` just to acknowledge cancellation. In Reactor, you can observe termination cases with appropriate operators.

| Operator | What It Observes | Does It Recover the Stream? |
|---|---|---|
| `doOnComplete` | Source completes normally. | No. |
| `doOnError` | Source emits an error. | No. |
| `doOnCancel` | Downstream cancels the subscription. | No. |
| `doFinally` | Terminates via complete, error, or cancel. | No. |
| `onErrorMap` | Converts one exception into another. | No, the stream still errors. |
| `onErrorResume` | Switches to a fallback publisher on error. | Can continue via the alternative publisher. |
| `onErrorReturn` | Replaces the error with a fallback value. | Yes, if emitting the fallback value succeeds. |
| `retry` | Resubscribes to the source on error. | Retries using a new subscription. |

Lifecycle observation example:

```java
Flux<Event> observed = eventSource
    .doOnComplete(() -> log.info("Source completed"))
    .doOnError(error -> log.error("Source failed", error))
    .doOnCancel(() -> log.info("Subscription cancelled"))
    .doFinally(signalType -> log.info("Finished with {}", signalType));
```

`doFinally` is useful when releasing or recording state after any kind of termination. If you need to tear down resources belonging to a callback-based source, register cleanup right where the source is created, such as `Flux.create` with `sink.onDispose`.

### `then`, `thenReturn`, and `thenMany`: caring only about completion

`then()` ignores source elements and returns a `Mono<Void>` that completes when the source completes. If the source errors, the error is forwarded.

```java
Mono<Void> saveAll = orderRepository.saveAll(events)
    .then();
```

`thenReturn(value)` also ignores source elements, but emits a fixed value after the source completes normally:

```java
Mono<String> result = auditRepository.write(record)
    .thenReturn("AUDIT_RECORDED");
```

`thenMany(publisher)` waits for the preceding source to complete before subscribing to the next publisher:

```java
Flux<Notification> notifications = auditRepository.write(record)
    .thenMany(notificationService.sendFor(record));
```

If the preceding source emits an error, the subsequent publisher is not subscribed to unless the error has been recovered. The `then...` operators are useful when completion ordering matters, while values from the previous step do not need to pass to the next step.

## 9. Error Handling: Distinguishing Observation, Error Mapping, and Retry

An error is a terminal signal. The chosen operator determines whether the error is observed, transformed, replaced by another result, or triggers a resubscription to the source.

### Observing errors does not mean recovering

`doOnError` is used to log or update metrics. After the callback, the error still travels downstream:

```java
Mono<Profile> profile = profileRepository.findById(id)
    .doOnError(error -> metrics.increment("profile.lookup.failed"));
```

If you want to change the exception type while keeping the error branch, use `onErrorMap`:

```java
Mono<Profile> profile = profileRepository.findById(id)
    .onErrorMap(DatabaseException.class,
        error -> new ProfileLookupException(id, error));
```

### Using a fallback publisher on error

`onErrorResume` replaces the failing source with another publisher:

```java
Mono<Profile> profile = profileRepository.findById(id)
    .onErrorResume(RepositoryUnavailableException.class,
        error -> profileCache.findById(id));
```

The fallback publisher must match the result type and business policy. Do not turn every error into default data if doing so masks validation errors, data errors, or programming bugs.

### `retry`: resubscribe to the source

`retry(n)` attempts to resubscribe to upstream on error, up to the specified retry policy. This is a fresh execution of the retried source segment. Therefore, side effects before the error may already have occurred and may repeat upon resubscription.

```java
Mono<PaymentStatus> status = paymentClient.check(paymentId)
    .retryWhen(Retry.backoff(3, Duration.ofMillis(200))
        .filter(this::isTransientFailure));
```

Only retry errors that are likely transient, and consider the idempotency of the operation. For operations that debit funds or create orders, use idempotency keys or reconciliation mechanisms to avoid duplicate execution when it is uncertain how far the previous call got in an external system.

### Empty and Error are two distinct states

A publisher completing without emitting data (`onComplete` without `onNext`) is not an error. `defaultIfEmpty` and `switchIfEmpty` handle the empty case; `onErrorResume` handles terminal errors. Mixing the two cases can cause a pipeline to return the wrong fallback result or hide real errors.

## 10. Stateful Operators vs. Stateless Operators

Another criterion is whether an operator must retain information across elements.

| Category | Examples | Retained State | Things to Watch Out For |
|---|---|---|---|
| Per-element stateless | `map`, `filter`, `handle` | Does not need previous element history to process the current element. | Often easy to parallelize at appropriate boundaries; mappers must still be thread-safe if accessing external state. |
| Accumulating | `scan`, `reduce`, `count` | Accumulated value or counter. | `reduce` waits for source completion; `scan` emits step-by-step state. |
| Deduplicating | `distinct`, `distinctUntilChanged` | Set of seen keys or the previous value. | Memory can grow with the number of distinct keys. |
| Grouping/buffering | `buffer`, `window`, `groupBy` | Pending elements, open groups, or open windows. | Need bounds on size, group count, and consumption. |
| Asynchronous composition | `flatMap`, `flatMapSequential`, `switchMap` | Inner subscriptions, concurrency, and possibly pending results. | Need to define ordering, prefetch, and cancellation policy. |

### `distinct` and `distinctUntilChanged`

`distinct()` forwards only elements whose key has not appeared previously within the subscription scope. It must track seen keys, so memory grows with the number of distinct keys.

```java
Flux<String> uniqueCustomerIds = orderEvents
    .map(OrderEvent::customerId)
    .distinct();
```

`distinctUntilChanged()` only removes elements repeated consecutively according to a key or comparator. It only needs to remember the immediately preceding value/key:

```java
Flux<Status> statusChanges = orderEvents
    .map(OrderEvent::status)
    .distinctUntilChanged();
```

For the status sequence `NEW, NEW, PAID, PAID, SHIPPED`, `distinctUntilChanged` emits `NEW, PAID, SHIPPED`. `distinct` also emits each distinct value only once across the entire subscription, so it could drop a valid status if that status reappears after a different status. Choose according to the business definition of duplicate.

## 11. Combining Operators in an End-to-End Example

Suppose a service receives order events. Each event must be validated, enriched with customer information, recorded in an audit log, and finally have its status updated. Each step has different cardinality and termination requirements.

```java
Flux<OrderResult> results = orderEvents
    .filter(event -> event.orderId() != null)
    .distinct(OrderEvent::eventId)
    .flatMap(event -> customerService.find(event.customerId())
        .map(customer -> new EnrichedOrder(event, customer)),
        8,
        4
    )
    .concatMap(enriched -> auditService.write(enriched)
        .then(orderService.apply(enriched))
    )
    .onErrorResume(RecoverableOrderException.class,
        error -> recoveryService.record(error).then(Mono.<OrderResult>empty())
    );
```

Reading the pipeline step by step:

1. `filter` drops events missing `orderId`; each remaining event produces at most one output.
2. `distinct` drops `eventId` values already seen in the subscription; the operator retains a key set to detect duplicates.
3. `flatMap` loads the customer asynchronously with bounded concurrency; an event may produce no output if the lookup is empty.
4. `concatMap` writes the audit entry and then updates the order for each element in the order emitted by the previous step.
5. `onErrorResume` recovers only `RecoverableOrderException` by recording the error and turning it into an empty publisher; other errors still terminate the pipeline.

The example assumes methods return the corresponding `Mono`/`Flux` types and that the domain types are already defined. In a real system, explicitly decide how long `distinct` retains keys, whether global ordering across the whole stream is required or only per order, and whether the audit operation is idempotent under retries.

## 12. Operator Selection Process

Before writing a pipeline, walk through this sequence:

1. **Determine cardinality:** does one input produce one, zero-or-one, many, or contribute to an aggregated result?
2. **Determine state:** does the transformation look only at the current element, or does it need to remember the previous value, seen keys, counters, or open groups?
3. **Determine execution:** can inner publishers run concurrently? Must results preserve source order? Can older work be cancelled when a new request arrives?
4. **Determine empty handling:** is an empty source a valid result, does it need a default value, an alternative source, or should `Mono.empty()` be preserved?
5. **Determine error handling:** should errors only be observed, remapped, replaced by a fallback publisher, or safely retried?
6. **Determine terminal signals and cancellation:** when the source completes, errors, or the subscriber cancels, which resources must be closed and which inner publishers must stop?
7. **Determine resources:** does the operator hold buffers, prefetch, key sets, or accumulated lists? Where must size or concurrency limits be applied?

A few quick selection rules:

- Synchronous one-value-to-one-value transformation: `map`.
- Keep or drop individual elements: `filter`; need conditional emission and transformation together: `handle`.
- Call asynchronous inner publishers: `flatMap`; need sequential execution: `concatMap`; need concurrency while preserving order: `flatMapSequential`; need only the latest result: `switchMap`.
- Need final accumulated result: `reduce`; need each accumulated state: `scan`; need a final list: `collectList`.
- Need batch, window, or keyed group processing: `buffer`, `window`, `groupBy`.
- Need to handle empty sources: `defaultIfEmpty` or `switchIfEmpty`; need to handle errors: `onErrorResume`, `onErrorMap`, or `retry` according to semantics.
- Only need to run the next step after the source completes: `then`, `thenReturn`, or `thenMany`.

## 13. Testing Cardinality and Terminal Signals

`StepVerifier` helps verify output element counts, ordering, and terminal signals. Example testing that `filter` can produce an empty stream:

```java
StepVerifier.create(Flux.just(2, 4, 6).filter(value -> value % 2 != 0))
    .verifyComplete();
```

Testing seeded `reduce` on an empty source:

```java
StepVerifier.create(Flux.<Integer>empty().reduce(0, Integer::sum))
    .expectNext(0)
    .verifyComplete();
```

Testing `collectList` on an empty source:

```java
StepVerifier.create(Flux.<Integer>empty().collectList())
    .expectNext(List.of())
    .verifyComplete();
```

Testing an error replaced by a fallback publisher:

```java
StepVerifier.create(
        Mono.<String>error(new IllegalStateException("temporary"))
            .onErrorResume(error -> Mono.just("fallback"))
    )
    .expectNext("fallback")
    .verifyComplete();
```

Testing a pipeline should cover important branches, not just normal data cases:

- Input elements present and producing outputs matching expected cardinality.
- Empty source and all elements filtered out.
- Mapper or inner publisher emitting an error.
- Inner publisher completing empty.
- Multiple inner publishers completing in different orders.
- Cancellation occurring while inner publishers or data are pending.
- Buffers, groups, or accumulated lists reaching expected bounds.
- Retries not repeating unintended side effects.

When testing stateful operators, verify that state is reinitialized for each subscription if required. Avoid placing a shared mutable accumulator outside the pipeline and accidentally sharing it across multiple subscribers.

## 14. Practical Conclusion

Operators should be chosen according to the output contract the business step must fulfill. Cardinality tells you how many elements a single element can produce; state tells you what data the operator must keep across emissions; terminal signals tell you whether the pipeline continues, completes, recovers, or stops when the source is empty, errors, or is cancelled.

When these three dimensions are determined upfront, choosing `map`, `filter`, `flatMap`, `reduce`, `scan`, `buffer`, `then`, or error-handling operators becomes well-founded. As a result, pipelines are easier to read, easier to test, and easier to tune for concurrency, backpressure, and resource usage when running in asynchronous environments.
