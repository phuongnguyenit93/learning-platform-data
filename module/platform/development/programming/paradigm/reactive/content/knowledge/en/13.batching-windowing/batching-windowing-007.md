# groupBy: Grouping by Key and Managing Group Lifecycle

In an event stream, elements often belong to different entities or business types. For instance, a payment system receives events from many accounts interleaved together. When you need to sum totals per account, process each event type separately, or maintain per-key state, you need to split the stream into groups.

Project Reactor provides the **groupBy** operator to group elements by a key. The operator emits a **Flux<GroupedFlux<K, T>>**: each **GroupedFlux** represents a group with key **K** and contains the corresponding elements **T**.

What matters is not just how groups are created. Each group has its own lifecycle tied to the source stream, and the application must consume the groups for backpressure to work properly. If too many groups are created or some groups are neglected, the pipeline can accumulate data, lose throughput, or stall.

The `PaymentEvent`, `AccountTotal`, `AccountBalance`, and `AccountResult` types in the examples are application-defined domain types. The illustrative snippets assume the necessary imports and services are declared.

## 1. groupBy creates inner streams by key

Suppose a source emits payment events from multiple accounts in interleaved order:

~~~java
Flux<PaymentEvent> payments = Flux.just(
    new PaymentEvent("ACC-01", new BigDecimal("100")),
    new PaymentEvent("ACC-02", new BigDecimal("50")),
    new PaymentEvent("ACC-01", new BigDecimal("25")),
    new PaymentEvent("ACC-03", new BigDecimal("80")),
    new PaymentEvent("ACC-02", new BigDecimal("10"))
);
~~~

If you want to handle each account's events separately, you can group by `accountId`:

~~~java
Flux<GroupedFlux<String, PaymentEvent>> groups =
    payments.groupBy(PaymentEvent::accountId);
~~~

The result is an outer stream containing **GroupedFlux** objects. When the source encounters key `ACC-01` for the first time, `groupBy` emits the group carrying that key. When it encounters `ACC-02`, it emits the second group; when it encounters `ACC-03`, it emits the third group. Subsequent events with an already seen key are routed into the corresponding group.

~~~mermaid
flowchart LR
    S["PaymentEvent stream"] --> G["groupBy(accountId)"]
    G --> A["Group ACC-01"]
    G --> B["Group ACC-02"]
    G --> C["Group ACC-03"]
    A --> A1["100, 25"]
    B --> B1["50, 10"]
    C --> C1["80"]
~~~

`groupBy` does not sort elements by key. Groups are emitted when their keys first appear in the source. Within each group, elements maintain their relative order as emitted by the source. Result order across groups later depends on how downstream consumes and combines the groups.

## 2. GroupedFlux and the group's key

**GroupedFlux<K, T>** is an inner Publisher carrying key `K` and emitting elements of type `T` belonging to that group. You can retrieve the key via **key()**:

~~~java
payments
    .groupBy(PaymentEvent::accountId)
    .flatMap(group ->
        group.doOnNext(event ->
            log.info("Account {} received {}", group.key(), event.amount())
        )
    );
~~~

In this example, each group is consumed once. `group.key()` indicates which account the events in the group belong to.

Several important characteristics:

- Each key creates a separate group when that key first appears.
- Elements with the same key are routed into the same group for the lifetime of that subscription.
- `GroupedFlux` provides standard `Flux` operators such as `map`, `filter`, `reduce`, `scan`, and `flatMap`.
- A group is a single-subscriber (unicast) Publisher; each group should have only one Subscriber.
- `GroupedFlux` is not a pre-collected list. It is an inner stream that can continue emitting elements over time.

Keys must be stable and have consistent `equals`/`hashCode`. Prefer non-null keys such as an account ID, customer code, or event-type enum. If you use a mutable object as a key and later mutate fields affecting `equals`/`hashCode`, grouping may no longer behave as expected.

## 3. Grouping and then aggregating data

A common use case is calculating total amounts per account. For each group, we use `reduce` to sum the payments:

~~~java
record AccountTotal(String accountId, BigDecimal total) {}

Flux<AccountTotal> totals = payments
    .groupBy(PaymentEvent::accountId)
    .flatMap(group ->
        group.map(PaymentEvent::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add)
            .map(total -> new AccountTotal(group.key(), total)),
        3
    );
~~~

Each `reduce` consumes its entire group and emits a total when the group completes. Argument `3` on `flatMap` limits the number of concurrently subscribed groups. This example assumes the source has at most three distinct accounts; if there can be more groups, adjust concurrency so all groups can be consumed.

When the source completes, the groups complete, the `reduce` operations emit their totals, and the `totals` stream completes once the inner Publishers complete. The order of totals is not guaranteed because `flatMap` emits results as groups complete.

If you instead need to update state whenever an event arrives, you can use `scan` rather than waiting for the group to complete:

~~~java
record AccountBalance(String accountId, BigDecimal balance) {}

Flux<AccountBalance> runningBalances = payments
    .groupBy(PaymentEvent::accountId)
    .flatMap(group ->
        group.map(PaymentEvent::amount)
            .scan(BigDecimal.ZERO, BigDecimal::add)
            .map(balance -> new AccountBalance(group.key(), balance)),
        3
    );
~~~

`scan` emits the accumulated value after each element. With a long-lived non-completing source, `reduce` will not yet emit a final total; `scan` is more suitable if downstream needs continuously updated state.

## 4. Choosing keys and transforming values in groupBy

The basic overload accepts a key-selector function:

~~~java
Flux<GroupedFlux<K, T>> groups =
    source.groupBy(value -> keyOf(value));
~~~

You can simultaneously transform elements before putting them into groups using the overload with `valueMapper`:

~~~java
Flux<GroupedFlux<String, BigDecimal>> amountsByAccount =
    payments.groupBy(
        PaymentEvent::accountId,
        PaymentEvent::amount
    );
~~~

In this example, groups are still created by `accountId`, but elements inside each group are `BigDecimal` instead of `PaymentEvent`. This is useful when subsequent steps only need part of the data and do not need to retain the full source object.

Reactor also provides an overload accepting `prefetch`:

~~~java
Flux<GroupedFlux<String, PaymentEvent>> groups =
    payments.groupBy(PaymentEvent::accountId, 32);
~~~

`prefetch` controls how many elements `groupBy` requests ahead from the source Publisher to manage routing into groups. It is not the maximum number of groups, nor is it a limit on the total number of elements that can reside across the entire pipeline.

You can combine key selector, value mapper, and prefetch:

~~~java
Flux<GroupedFlux<String, BigDecimal>> amountsByAccount =
    payments.groupBy(
        PaymentEvent::accountId,
        PaymentEvent::amount,
        32
    );
~~~

Choose `prefetch` based on what the source can supply and how fast groups can consume. A larger prefetch can improve throughput in some scenarios, but it also increases the amount of requested data that may be buffered in the pipeline.

## 5. Lifecycle of a group

A group is created when `groupBy` encounters the first element with the corresponding key. Thereafter, elements with the same key are emitted into that group. A group exists for the lifetime of the source and ends when the source ends:

- If the source Publisher emits `onComplete`, active groups also complete.
- If the source Publisher emits `onError`, active groups terminate with the error.
- If downstream cancels the outer subscription, consumption of the source and related groups are cancelled along with that subscription's lifecycle.
- A group does not complete on its own simply because there are temporarily no new elements with its key.

For example, an unbounded event source can keep emitting events for `ACC-01` and `ACC-02`. The two corresponding groups remain open as long as the source has not ended. An account emitting no events for several minutes does not mean that account's group has completed.

~~~mermaid
stateDiagram-v2
    [*] --> NotCreated
    NotCreated --> Active: first element of key appears
    Active --> Active: element with same key
    Active --> Completed: source onComplete
    Active --> Failed: source onError
    Active --> Cancelled: subscription cancelled
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

This directly affects operators used inside a group. `reduce` emits its result only after the group completes. With a continuous source, if periodic results are needed, create time windows inside each group or choose a different stateful processing model.

## 6. Emitted groups must be consumed

When `groupBy` emits a `GroupedFlux`, downstream must subscribe to and consume that group. If a group is created without being consumed, elements destined for that group may have to wait in an internal queue. When queues are not drained, backpressure can propagate back to the source and slow down or stall the entire pipeline.

A common consumption pattern is `flatMap`:

~~~java
Flux<PaymentEvent> allEvents = payments
    .groupBy(PaymentEvent::accountId)
    .flatMap(group -> group, 32);
~~~

This example merges the groups back into one event stream. Groups are subscribed to and consumed concurrently, with a concurrency limit of `32`. Because `flatMap` merges as elements arrive, global ordering across accounts is not preserved; relative order within each group is still maintained.

If each group needs separate processing:

~~~java
Flux<AccountTotal> totals = payments
    .groupBy(PaymentEvent::accountId)
    .flatMap(group ->
        group.reduce(BigDecimal.ZERO, (sum, event) -> sum.add(event.amount()))
            .map(total -> new AccountTotal(group.key(), total)),
        32
    );
~~~

Concurrency must be high enough that groups can be consumed. If the source can create more active groups than downstream allows subscribing to, unsubscribed groups may hold data and prevent the source from emitting enough elements for active groups to finish.

Avoid mechanically using `concatMap` to consume groups of a long-lived source:

~~~java
// Can stall if the first group never completes.
Flux<PaymentEvent> events = payments
    .groupBy(PaymentEvent::accountId)
    .concatMap(group -> group);
~~~

`concatMap` waits for the current group to complete before subscribing to the next group. If the source is a continuous stream and the first group does not complete, other groups are never subscribed to. Their data can pile up, causing upstream backpressure. Only use this sequential approach when group lifetimes are finite and waiting per group is appropriate.

## 7. Cardinality: the number of distinct keys

Cardinality is the number of distinct keys that `groupBy` encounters in a stream. This is a critical design factor:

- **Low and bounded cardinality:** e.g., grouping by a few order statuses or event types. `groupBy` is usually appropriate.
- **Moderate, bounded cardinality:** e.g., grouping by a controlled set of active accounts. `groupBy` can be used with concurrency high enough to consume the groups.
- **High or unbounded cardinality:** e.g., grouping by random request IDs on a long-lived stream. The number of groups can grow continuously, increasing memory and management overhead.

`groupBy` maintains state to route elements to groups by key. If the source continually introduces new keys, the number of groups can grow over time. On a non-completing source, groups may also never finish to release their lifecycle. Therefore, do not use `groupBy` on keys with unbounded cardinality without a bounding or restructuring strategy.

Options when cardinality is too high:

- Normalize keys into a finite set, if business rules allow.
- Partition data into a fixed number of partitions, then process each partition.
- Use `window` if the actual goal is splitting by time or element count.
- Use an external state store with TTL if per-key state must be kept long-term.
- Process event by event with `scan` or a bounded stateful model instead of creating a long-lived group for every key.

Do not treat `prefetch` as a way to bound cardinality. Prefetch only controls how many elements are requested ahead from the source; it does not limit how many distinct keys can appear.

## 8. groupBy and backpressure

Backpressure operates across Publisher–Subscriber boundaries. With `groupBy`, there is an extra distribution layer: the outer Subscriber receives group objects, while each group's Subscriber receives elements belonging to that key.

Scenarios to watch out for:

- If downstream does not request more groups, `groupBy` may stop emitting new groups.
- If a group has been emitted but not subscribed to, elements for that group may be buffered.
- If a group is subscribed to but consumes slowly, data for that group can accumulate in queues.
- If the number of concurrent groups exceeds consumption capacity, undrained groups can stall upstream.

Therefore, `groupBy` needs a clear consumption strategy. With a finite, known key set, you can set concurrency equal to or greater than the maximum number of concurrently active groups. If cardinality is large or varies uncontrollably, consider a different model rather than simply raising concurrency.

Higher concurrency is not free either. It can run many groups simultaneously, increasing I/O operations, memory, and load on target services. Choose limits based on real capacity and measure active group count, queue depth, latency, and throughput.

## 9. Distinguishing groupBy, buffer, and window

All three operators split a stream into smaller parts, but their splitting criteria differ:

| Operator | Splitting criterion | Output type | Lifecycle |
|---|---|---|---|
| groupBy | Key of each element | GroupedFlux<K, T> | Groups are tied to keys and typically end when the source ends. |
| buffer(n) | Element count | List<T> | Emits a list when full or when the source ends. |
| bufferTimeout(n, duration) | Count or time | List<T> | Emits a batch when size or timeout is reached. |
| window(n) | Element count | Flux<Flux<T>> | Each window is an inner Publisher with defined boundaries. |
| windowTimeout(n, duration) | Count or time | Flux<Flux<T>> | Window closes when size or timeout is reached. |

Example:

~~~java
Flux<GroupedFlux<String, PaymentEvent>> byAccount =
    payments.groupBy(PaymentEvent::accountId);

Flux<List<PaymentEvent>> batches =
    payments.buffer(100);

Flux<Flux<PaymentEvent>> windows =
    payments.windowTimeout(100, Duration.ofSeconds(1));
~~~

Use `groupBy` when you need per-entity or per-key processing. Use `buffer` when you need to send a group of elements in a single call. Use `window` when you need to split into inner Publishers by count or time. If the goal is summing per account per minute, you can combine grouping by account with a time window inside each group, while accounting for group count and source lifecycle.

## 10. Error handling inside groups

Errors from the source Publisher are propagated to active groups and the outer stream. Groups terminate due to the error instead of completing normally. If an error arises within the processing logic specific to one group, you can handle it on the inner Publisher to decide whether that error affects other groups.

For example, if you want to isolate an error while summing for a specific account and record that account's failure:

~~~java
Flux<AccountResult> results = payments
    .groupBy(PaymentEvent::accountId)
    .flatMap(group ->
        group.reduce(BigDecimal.ZERO, (sum, event) -> sum.add(event.amount()))
            .map(total -> AccountResult.success(group.key(), total))
            .onErrorResume(error ->
                Mono.just(AccountResult.failure(group.key(), error))
            ),
        32
    );
~~~

This handling only catches errors arising inside the group's processing branch. If the source Publisher itself emits `onError`, all groups are affected by the source error; placing `onErrorResume` inside each group does not turn a terminated source into one that keeps emitting.

If retries are needed, determine whether retry applies to the shared source or to a group's individual operation. Retrying the source can recreate the entire stream and all groups; retrying a per-group operation only repeats that work. Retry scope must align with business idempotency.

## 11. Testing grouping with StepVerifier

You can test group contents by collecting each group into a list and aggregating the results:

~~~java
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void groupBySplitsEvenAndOddNumbers() {
    Mono<Map<Integer, List<Integer>>> grouped =
        Flux.range(1, 6)
            .groupBy(number -> number % 2)
            .flatMap(group ->
                group.collectList()
                    .map(values -> Map.entry(group.key(), values)),
                2
            )
            .collectMap(Map.Entry::getKey, Map.Entry::getValue);

    StepVerifier.create(grouped)
        .expectNext(Map.of(
            1, List.of(1, 3, 5),
            0, List.of(2, 4, 6)
        ))
        .verifyComplete();
}
~~~

The test verifies that the key `1` group contains odd numbers and the key `0` group contains even numbers. A `Map` is used for comparison because the completion order of group collections is not guaranteed when using `flatMap`.

You can also test key extraction and the value mapper:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void groupByExtractsKeyAndTransformsValue() {
    StepVerifier.create(
            Flux.just("ant", "apple", "bee")
                .groupBy(
                    word -> word.charAt(0),
                    String::length
                )
                .flatMap(group ->
                    group.map(length -> group.key() + ":" + length),
                    2
                )
                .collectList()
        )
        .expectNextMatches(values ->
            values.containsAll(List.of("a:3", "a:5", "b:3"))
                && values.size() == 3
        )
        .verifyComplete();
}
~~~

Additional scenarios to test:

- An empty source creates no groups and completes normally.
- Multiple elements with the same key enter the right group in source order.
- A new key creates a new group upon first appearance.
- Source completion completes all groups.
- A source error terminates active groups with an error.
- Downstream cancellation propagates to the source and active groups.
- Concurrency is sufficient to consume all groups within the expected cardinality limit.

## 12. groupBy design checklist

Before introducing `groupBy` into a pipeline, answer these questions:

1. Is the key stable, non-null, and backed by proper `equals`/`hashCode`?
2. Is the number of distinct keys bounded or predictable?
3. Is every group subscribed to and consumed exactly once?
4. Is concurrency sufficient to drain concurrently active groups?
5. Can groups live long because the source does not complete?
6. Do you need a final aggregation per group with `reduce`, or continuous updates with `scan`?
7. Do you need time-based bounds via `window` instead of keeping key-based groups?
8. Do error and cancellation policies release running work?

`groupBy` is useful when you need to split a stream into key-based inner streams for independent state or business processing. In return, the application must manage group consumption, cardinality, and lifecycles. When combining `GroupedFlux` with `flatMap`, `reduce`, `scan`, backpressure, and `StepVerifier` testing purposefully, Reactor pipelines can process many entities concurrently while keeping clear data boundaries.
