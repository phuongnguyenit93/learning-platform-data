# `concat` and `merge`: Sequential Concatenation or Merging Multiple Sources

A reactive pipeline often needs data from multiple Publishers: a customer profile from one service, transaction history from another service, or events from multiple devices. When combining sources, we must decide whether data is emitted source by source sequentially or interleaved as the sources emit signals. In Project Reactor, `concat` and `merge` address these two distinct needs.

`concat` consumes each source in order: the current source must complete before the next source is subscribed. `merge` subscribes to multiple sources and forwards elements downstream as they arrive, so elements from different sources may interleave. Choosing the right operator affects data ordering, subscription timing, errors, resources, and concurrency capability.

This topic belongs to the **Stream Composition** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking via asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; it also practices Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When composing streams, determine whether business order is mandatory, whether sources can run concurrently, and what should happen if one source fails.

## Two ways to combine multiple Publishers

Suppose we have two sources A and B:

```text
Source A:  A1 ───── A2 ───── A3 ──|
Source B:  B1 ── B2 ──────────────|
```

With `concat`, all elements of A are emitted first, followed by B:

```text
concat:   A1 ───── A2 ───── A3 ── B1 ── B2 ──|
```

With `merge`, elements are forwarded as they arrive from the sources:

```text
merge:    A1 ── B1 ── B2 ── A2 ───── A3 ──|
```

The `merge` diagram merely illustrates one possible interleaving. The relative order between A and B depends on each source's emission timing, execution schedule, and processing speed. Without explicit synchronization rules, you should not rely on a fixed interleaving order.

| Criterion | `concat` | `merge` |
|---|---|---|
| Source subscription | Subscribes one after another; next source starts when previous completes | Subscribes to sources so they can emit concurrently |
| Order across sources | Preserves source order | Interleaved by signal arrival time |
| Active sources | Typically only one source is consumed at a time | Multiple sources can be active simultaneously |
| When first source is slow or non-terminating | Subsequent sources must wait | Other sources can still emit |
| Suitable use cases | Dependent steps or when explicit source order is required | Independent sources that can be consumed interleaved |

## Concatenating sources sequentially with `Flux.concat`

`Flux.concat` takes multiple Publishers and creates a Flux that emits elements of each source one after another. The second source is subscribed only after the first source completes; the third source is subscribed only after the second source completes, and so on.

```java
import reactor.core.publisher.Flux;

Flux<String> first = Flux.just("validate", "authorize");
Flux<String> second = Flux.just("charge", "send-receipt");

Flux<String> workflow = Flux.concat(first, second);

workflow.subscribe(System.out::println);
```

Output:

```text
validate
authorize
charge
send-receipt
```

Source order is clearly preserved. This is suitable when business steps must run sequentially, such as only starting to charge after validation and authorization complete. In the example, `Flux.just` is a synchronous, finite source; with asynchronous sources, the sequential subscription rule still applies.

### Using `concatWith` to append another source

When you already have a Flux and want to append another Publisher at the end, you can use `concatWith`:

```java
Flux<String> events = Flux.just("CREATED", "PAID")
    .concatWith(Flux.just("PACKED", "SHIPPED"));
```

`concatWith` expresses sequential concatenation right at the pipeline declaration site. It is useful when combining a primary stream with an additional source, such as emitting records read from cache first and then reading from a fallback source. Ensure waiting for the first source to complete matches business requirements.

### `concat` with `Mono` and `Flux`

`Mono<T>` is also a Publisher, so it can be concatenated with `Flux<T>` if element types are compatible:

```java
Mono<String> currentStatus = loadCurrentStatus();
Flux<String> statusHistory = loadStatusHistory();

Flux<String> allStatuses = Flux.concat(currentStatus, statusHistory);
```

If `currentStatus` completes without emitting an element, `concat` moves on to `statusHistory`. If the Mono emits a value, that value is emitted before the history. The return type is `Flux` because the combined stream can contain multiple elements.

## What happens if a source in `concat` errors?

By default, an error from the currently consumed source terminates the entire `concat` chain. Subsequent sources that have not yet been subscribed will not run:

```java
Flux<String> sequence = Flux.concat(
    Flux.just("step-1"),
    Flux.error(new IllegalStateException("step-2 failed")),
    Flux.just("step-3")
);
```

The Subscriber receives `step-1`, then receives `onError`. `step-3` is not subscribed. This is generally the right behavior for workflows where later steps depend on the successful outcome of earlier steps.

If you want to continue consuming the remaining sources before forwarding the error downstream, Reactor provides the `concatDelayError` variant:

```java
Flux<String> sequence = Flux.concatDelayError(
    Flux.just("step-1"),
    Flux.error(new IllegalStateException("step-2 failed")),
    Flux.just("step-3")
);
```

With the delayed-error policy, subsequent sources are still consumed; the error is forwarded downstream after the sources have been processed. Only use this approach if continuing after an error is safe. For example, if `step-2` is a mandatory authorization step, running `step-3` after that step fails can violate business rules.

## Merging sources with `Flux.merge`

`Flux.merge` combines multiple Publishers and forwards elements as they are emitted. Sources are subscribed so they can operate simultaneously; elements from a faster source can appear before elements from a slower source:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux<String> prices = Flux.interval(Duration.ofMillis(300))
    .map(tick -> "price-" + tick)
    .take(3);

Flux<String> alerts = Flux.interval(Duration.ofMillis(500))
    .map(tick -> "alert-" + tick)
    .take(3);

Flux<String> marketFeed = Flux.merge(prices, alerts);

marketFeed.subscribe(System.out::println);
```

The two `interval` sources emit on their own schedules. `merge` forwards incoming signals from both sources into a single Flux. The result can interleave `price-0`, `alert-0`, `price-1`, or another order depending on emission timing and scheduling. Do not test this asynchronous example by expecting a fixed interleaving order.

`merge` preserves emission order within each individual source: if one Publisher emits `A1` then `A2`, downstream will not receive `A2` before `A1` from that same Publisher. What is not guaranteed is the relative order between different sources.

### Using `mergeWith` to combine an additional Publisher

Similar to `concatWith`, `mergeWith` combines the current Flux with another Publisher in a merged fashion:

```java
Flux<String> notifications = emailNotifications()
    .mergeWith(pushNotifications());
```

If email and push notifications emit independently, elements are forwarded as they arrive. If business rules require the email group first and then push notifications, `mergeWith` is unsuitable; use `concatWith` or another coordination rule.

## `merge` does not automatically create parallelism

`merge` allows multiple Publishers to be active and merges their signals. However, that does not mean all CPU computations in those sources automatically run on multiple threads. If the sources are synchronous and run on the subscribing thread, merging them does not create a thread pool or increase the number of CPU cores used.

To run work on another scheduler, explicitly configure the sources or execution boundaries:

```java
Flux<Result> combined = Flux.merge(
    loadCustomers().subscribeOn(Schedulers.boundedElastic()),
    loadInvoices().subscribeOn(Schedulers.boundedElastic())
);
```

The example assumes two methods returning Publishers that have blocking work needing isolation. `subscribeOn` shifts starting the subscription of each source onto an appropriate scheduler; `merge` combines results as they arrive. For CPU-bound computations, consider `Schedulers.parallel()` and split work into independent parts. Do not switch schedulers mechanically: every boundary has overhead, and external sources still have their own connection or concurrency limits.

## Subscription timing and impact on hot sources

The difference between `concat` and `merge` is especially important when a source is a hot Publisher or represents a continuously emitting callback.

With `concat`, the second source is not subscribed until the first source completes. If the second source is hot and emits events prior to subscription time, those events can be missed. `concat` does not automatically retain history of a hot source.

With `merge`, sources are subscribed early so they can emit interleaved. This reduces the wait before subscribing to the second source, though it does not guarantee receiving events emitted before the subscription is actually established. If historical data is needed, the source must support replay or event storage.

For example, concatenating a continuous state stream after an initial data-loading task can miss state changes that occurred while the initial task was running. If losing events is unacceptable, subscribe to the event stream early, buffer data temporarily, or design a synchronization mechanism between the snapshot and the event stream. This issue cannot be solved simply by swapping operator names.

## Error handling when merging sources

By default, `merge` forwards an error from any source downstream and cancels the remaining sources. This is fail-fast behavior:

```java
Flux<String> combined = Flux.merge(
    Flux.just("A1", "A2"),
    Flux.error(new IllegalStateException("source B failed")),
    Flux.just("C1", "C2")
);
```

Once the failing source is observed, the Subscriber receives `onError`; remaining source subscriptions are cancelled. Some elements from other sources may already have been emitted before the error is handled, since sources operate concurrently. Do not rely on the exact ordering of elements around the error moment.

If you want to keep receiving data from other sources and delay the error until they complete, you can use `mergeDelayError`:

```java
Flux<String> combined = Flux.mergeDelayError(
    32,
    Flux.just("A1", "A2"),
    Flux.error(new IllegalStateException("source B failed")),
    Flux.just("C1", "C2")
);
```

The first parameter is the prefetch used for each source in this overload. `mergeDelayError` continues consuming the remaining sources before reporting the error; if multiple sources error, Reactor can aggregate the errors. The delayed policy is useful when each source is independent and results from remaining sources still carry value. For data requiring global consistency, decide clearly whether partial results may be returned or the whole operation must fail.

Errors can be handled individually for each source prior to merging:

```java
Flux<String> combined = Flux.merge(
    loadPrimaryFeed()
        .onErrorResume(error -> fallbackPrimaryFeed()),
    loadSecondaryFeed()
        .onErrorResume(error -> Flux.empty())
);
```

Here, errors from the primary feed fall back to an alternative feed; errors from the secondary feed turn into an empty stream. When handling errors before `merge`, policies are attached to each source and do not necessarily terminate the entire stream. Only swallow errors with `Flux.empty()` when business logic permits losing that source's data.

## Backpressure when combining multiple sources

`concat` and `merge` are both Reactive Streams operators and coordinate demand with upstream. However, the way they consume sources differs:

- `concat` focuses demand on the source currently being consumed; subsequent sources only participate when the preceding source completes.
- `merge` must coordinate demand across multiple sources and may hold pending elements from each source in internal queues. Prefetch and the number of active sources affect how much data may be buffered temporarily.

If there are many fast-emitting sources, `merge` can create pressure on downstream and consume memory for pending elements. Limit the number of concurrently merged sources when the source list is large, control prefetch/concurrency on related operators, and choose appropriate buffering policies. Backpressure does not replace limiting connection counts or in-flight work outside the pipeline.

With push-only sources that do not support demand, the adapter needs a bounded buffer or explicit drop/latest/error policy. Otherwise, merging multiple sources merely turns rate mismatches into growing queues.

## Composing dynamically created Publishers

In applications, a list of Publishers may be created from a set of IDs or query results. When you need to concatenate a stream of Publishers sequentially, you can use `Flux.concat` over a Publisher emitting inner Publishers. When you need to merge inner sources, you can use `Flux.merge`:

```java
Flux<Flux<Event>> feeds = accountIds()
    .map(this::eventsForAccount);

Flux<Event> sequential = Flux.concat(feeds);
Flux<Event> interleaved = Flux.merge(feeds);
```

`sequential` subscribes to each feed after the previous feed completes. `interleaved` subscribes to the feeds so they can emit interleaved. With a large number of accounts, do not open all sources simultaneously by default. Use an overload with a concurrency limit or `flatMap` with an appropriate concurrency when you need to bound concurrently active inner Publishers.

If each inner source emits indefinitely, `concat` will never move to the next source. This may be the right behavior if the first source has absolute priority, yet it is usually unsuitable when monitoring multiple continuous streams. `merge` fits multiple independent long-lived sources better, with explicitly designed resource bounds.

## Testing `concat` and `merge` with `StepVerifier`

With `concat`, output order is part of the expected contract, so tests can assert the exact sequence of elements:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CompositionTest {
    @Test
    void concatEmitsSourcesInSequence() {
        Flux<Integer> result = Flux.concat(
            Flux.just(1, 2),
            Flux.just(3, 4)
        );

        StepVerifier.create(result)
            .expectNext(1, 2, 3, 4)
            .verifyComplete();
    }
}
```

With `merge` over asynchronous sources, do not expect a specific interleaving order. If you only care that all elements appear, assert the count and set of values:

```java
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

class MergeCompositionTest {
    @Test
    void mergeEmitsValuesFromBothSources() {
        Flux<String> result = Flux.merge(
            Flux.just("A", "B"),
            Flux.just("C", "D")
        );

        StepVerifier.create(result)
            .recordWith(HashSet::new)
            .expectNextCount(4)
            .consumeRecordedWith(values ->
                assertEquals(Set.of("A", "B", "C", "D"), values)
            )
            .verifyComplete();
    }
}
```

The example uses synchronous sources to check the set of elements without depending on interleaving order. With asynchronous sources, you can use `TestPublisher`, virtual time, or test schedulers to control emission timing. Also test cases where one source errors, one source never completes, downstream cancels, and one source emits faster than the other.

If business ordering between sources truly matters, express that order with `concat` or with data carrying sequence/timestamp fields and an intentional sorting step. Do not write tests that force `merge` to always produce an order its contract does not guarantee.

## Common design mistakes

**Using `concat` for multiple sources that never complete.** The first source can occupy the stream forever, causing subsequent sources to never be subscribed. For independent long-lived event sources, consider `merge`.

**Using `merge` when a fixed business order is needed.** Sources can interleave according to emission timing. If step B must only run after step A completes, use `concat` or a sequential workflow.

**Assuming `merge` automatically creates parallelism.** It combines multiple Publishers but does not automatically move all work onto separate threads. Control schedulers at the right sources or boundaries where needed.

**Assuming `merge` guarantees order across sources.** It preserves internal order within each source, but does not enforce interleaving order across independent sources.

**Forgetting hot sources when using `concat`.** Subsequent sources are not yet subscribed while earlier sources are running, so early-emitted events can be missed without replay or storage.

**Delaying errors without reviewing business semantics.** `concatDelayError` and `mergeDelayError` allow other sources to continue, yet partial results may be invalid if steps depend on each other.

**Merging too many sources at once.** `merge` can create many active subscriptions and internal queues. Limit concurrency, prefetch, and source resources according to realistic load.

## Self-check

1. Given two sources A and B, when does `concat(A, B)` subscribe to B? What happens if A never completes?
2. Why can `merge(A, B)` emit `B1` before `A1` even though A is passed first?
3. What kind of ordering does `merge` preserve, and what kind of ordering does it not guarantee?
4. If the second source is a hot Publisher and is only subscribed after the first source completes, what data can be missed?
5. Compare the default error behavior of `concat` and `merge` with their delay-error variants.
6. Why does merging multiple Publishers not automatically make CPU computations run in parallel?
7. When testing `merge` with asynchronous sources, why should you assert the set of values or count instead of a fixed interleaving order?

Once you distinguish sequential concatenation from merging, you can choose `concat` to preserve source order and completion conditions, or choose `merge` to consume independent sources as they emit, while controlling errors, demand, and resources in your Reactor pipeline.
