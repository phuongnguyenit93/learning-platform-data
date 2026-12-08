# collect: Collecting into Data Structures and Memory Limits

## collect turns a stream into a single aggregated result

In Project Reactor, `Flux<T>` represents a sequence that can emit multiple elements over time. The `collect...` operators consume those elements, place them into a data structure or accumulator, and emit the aggregated result as a `Mono`. For example, `collectList()` turns a `Flux<Order>` into a `Mono<List<Order>>`; `collectMap()` builds a `Map`; `collectMultimap()` groups multiple values by key.

This is convenient when you need a complete result to return from an API, generate a report, build an index, or perform computations over a finite dataset. However, collecting has an important characteristic: the operator must accumulate data until the source completes before emitting the resulting structure. If the source is large or never terminates, the collection can grow continuously and exhaust memory.

In the `REACTIVE_PROGRAMMING` module, using `Mono` and `Flux` is not just about chaining operators. You also need to consider source lifecycle, demand, backpressure, and the amount of data held in memory. Therefore, when choosing `collect`, determine clearly whether the data is finite, what the maximum number of elements is, how large each element can be, and whether the entire result needs to be retained.

The examples use `record` to keep data models concise; `record` has been available since Java 16. `List.copyOf` has been available since Java 10. If your project uses an older Java version, substitute regular data classes and corresponding list-copying utilities.

## Commonly used collect operators

| Operator | Return type | Accumulation behavior | Memory notes |
|---|---|---|---|
| `collectList()` | `Mono<List<T>>` | Keeps all elements in emission order | Grows with total number of elements |
| `collectSortedList()` | `Mono<List<T>>` | Keeps all elements and then sorts them | Must retain all data before emitting the result |
| `collectMap(keyExtractor)` | `Mono<Map<K,T>>` | Stores one value per key | Grows with the number of distinct keys; duplicate keys overwrite |
| `collectMultimap(keyExtractor)` | `Mono<Map<K, Collection<T>>>` | Stores multiple values per key | Total number of values still grows with source elements |
| `collect(supplier, accumulator)` | `Mono<C>` | Uses an application-supplied structure and accumulator function | Memory bounds depend on accumulator logic |

These operators emit a single result only when the source completes normally. If the source emits an error before completing, the error is propagated downstream and no completed collection is emitted. For an empty source, `collectList()` emits an empty `List`; it does not complete with `Mono.empty()`.

## Collecting all elements with collectList

`collectList()` is a simple choice when you need to retain all elements of a finite source:

```java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<List<String>> allNames = Flux.just("An", "Bình", "Chi")
    .map(String::toUpperCase)
    .collectList();
```

When a subscriber subscribes, `Flux` emits each name; `collectList()` appends each name to an internal list. Only after the source emits `onComplete` does the operator emit the `List<String>` to the `Mono`'s subscriber. The list preserves the order in which elements were emitted.

For a finite source whose size is known and controlled, this approach is easy to read. For instance, loading a bounded page of data from a repository and converting it into a list can be appropriate. Conversely, do not apply `collectList()` directly to a long-lived event stream, an unbounded message consumer, or an unbounded `Flux.interval`.

```java
// Dangerous if orders is unbounded or potentially very large:
Mono<List<Order>> everyOrder = orderEvents.collectList();
```

In this case, the list is not emitted until the source completes. If the source runs indefinitely, it never completes and the list keeps accumulating. Backpressure does not solve this problem: even if the source respects demand, `collectList()` continues requesting and storing all elements needed to build the final list.

## Collecting into a Map with collectMap

`collectMap` builds a mapping from key to value. The application provides a key-extraction function and can optionally provide a function to map an element to a value:

```java
import java.util.Map;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record User(String id, String name) {}

Mono<Map<String, User>> usersById = userSource
    .collectMap(User::id);
```

If you only want to keep part of the data as the value, you can pass both functions:

```java
Mono<Map<String, String>> namesById = userSource
    .collectMap(User::id, User::name);
```

If multiple elements share the same key, the later value emitted for that key replaces the earlier value. Thus, `collectMap` is suitable when each key needs only one representative value, such as the latest record in a batch. It is not suitable if you need to keep every record with duplicate keys.

`collectMap` reduces the number of retained objects compared to `collectList` when many elements have duplicate keys, but it does not bound the number of keys by itself. If the source has millions of distinct keys, the `Map` can still grow very large. Bound the number of keys, paginate the source, or process in batches if the data is not guaranteed to be small.

## Collecting multiple values per key with collectMultimap

`collectMultimap` stores multiple values for a single key. For example, grouping order lines by order ID:

```java
import java.util.Collection;
import java.util.Map;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record OrderLine(String orderId, String sku, int quantity) {}

Mono<Map<String, Collection<OrderLine>>> linesByOrder = orderLines
    .collectMultimap(OrderLine::orderId);
```

Unlike `collectMap`, all lines sharing the same `orderId` are retained in the corresponding collection. This is convenient for reporting or per-group processing, but the total number of retained elements still equals the number of source elements. If the source is very large, `collectMultimap` can consume more memory than `collectMap` because it does not deduplicate values with the same key.

Only collect everything with `collectMultimap` when the source is finite and group sizes are bounded. If you need to process each group as data continues arriving, consider `groupBy` or `window` combined with bounded group processing; do not wait for the entire source to finish to build a map if business logic can process incrementally.

## Collecting and sorting with collectSortedList

`collectSortedList()` accumulates all elements and then sorts them before emitting the list. It can use natural ordering or take a comparator:

```java
import java.util.Comparator;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<List<OrderLine>> sortedLines = orderLines
    .collectSortedList(Comparator.comparing(OrderLine::sku));
```

This operator is not a streaming sort that can emit an element as soon as it sees a smaller value. To guarantee global order, it must know all the data before emitting the list. As a result, memory grows with the number of elements and sorting time also grows with the dataset size.

If the data is too large to hold in memory, paginate and sort at the database layer, use an external sort algorithm, or process in locally ordered windows if business rules allow. Sorting each batch is not equivalent to globally sorting the entire source.

## Customizing the accumulation structure with collect

When built-in operators do not match the desired result format, `collect(containerSupplier, accumulator)` lets you create a data structure and define how each element is added. The supplier creates the container for the subscription; the accumulator updates the container as elements arrive:

```java
import java.util.ArrayList;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<List<String>> normalizedNames = Flux.just("An", "Bình", "Chi")
    .collect(
        ArrayList::new,
        (List<String> result, String name) -> result.add(name.trim().toUpperCase())
    );
```

A separate container is created for each subscription. Do not use a static `ArrayList` or a shared collection in the supplier, because multiple subscriptions could write to the same structure and mix data. The accumulator should also be a synchronous, concise update and avoid blocking I/O.

`collect` does not limit capacity automatically. If the accumulator keeps adding elements, the collection grows without bound. To enforce a limit, check before adding and clearly define what happens when the threshold is exceeded: emit an error, drop elements, evict old data, or spill to off-heap/external storage. Do not silently drop data if business rules require completeness.

## Bounding the number of elements before collect

A simple way to protect `collectList()` is to limit the number of elements before collecting. If business rules allow at most `maxItems` elements and must fail with an error when the source exceeds the limit, you can take up to `maxItems + 1` to detect the overflow condition:

```java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<List<Event>> collectAtMost(Flux<Event> source, int maxItems) {
    if (maxItems < 0) {
        return Mono.error(new IllegalArgumentException("maxItems must be non-negative"));
    }

    return source
        .take((long) maxItems + 1L)
        .collectList()
        .flatMap(items -> items.size() > maxItems
            ? Mono.error(new IllegalStateException("Element count exceeded limit"))
            : Mono.just(List.copyOf(items)));
}
```

If the source has no more than `maxItems` elements, the list is returned. If there are more elements, the operator reads up to element `maxItems + 1`, after which `take` cancels upstream and the function emits an error instead of silently returning a truncated list. With `maxItems = 0`, an empty source returns an empty list; a source with elements will fail as exceeding the limit.

This limit protects element count, not exact byte count. If an `Event` can contain a very large payload, even a few hundred elements can occupy substantial memory. When a byte limit is needed, the application must estimate payload sizes, check the total size in the accumulator, or bound individual payload sizes at the ingestion layer.

If the business requirement is simply to take at most `maxItems` and accept discarding the rest, you can use `source.take(maxItems).collectList()`. Make this policy explicit because `take` cancels upstream after the threshold and the returned list is partial data, not the whole source.

## Processing in batches with buffer instead of collecting everything

When a source can be large or long-lived, it is usually better to process bounded groups. `buffer(batchSize)` collects up to `batchSize` elements into a `List`, emits that list downstream, and continues collecting the next group:

```java
import reactor.core.publisher.Flux;

Flux<Integer> savedBatchSizes = events
    .buffer(500)
    .concatMap(batch -> repository.saveAll(batch)
        .thenReturn(batch.size()), 1);
```

Each batch contains at most 500 elements. `concatMap` processes one batch at a time, waiting for the save operation to complete before moving to the next batch. This prevents creating a surge of concurrent save operations and allows references to processed batches to be released before continuing. `saveAll` in the example is assumed to return `Mono<Void>`; `thenReturn` emits the number of saved elements after the operation completes.

If the source rate is low, waiting for 500 elements can force the first batch to wait a long time. `bufferTimeout(maxSize, maxTime)` emits a batch when either the maximum size is reached or the time window expires:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux<Integer> savedCounts = events
    .bufferTimeout(500, Duration.ofSeconds(1))
    .concatMap(batch -> repository.saveAll(batch)
        .thenReturn(batch.size()), 1);
```

In this example, a batch has at most 500 elements and a partial batch is emitted when the time window expires. This balances batch size and latency. It still does not guarantee a byte limit if individual elements vary in size. When the source completes, `buffer(500)` and `bufferTimeout(...)` can also emit a final batch with fewer than 500 elements before the completion signal; elements in the final batch are not dropped just because the group is not full.

Do not put `collectList()` after a batched pipeline if the goal is to release data batch by batch:

```java
// Re-collects all batches into one large list, losing the memory-bounding benefit:
Mono<List<List<Event>>> allBatches = events.buffer(500).collectList();
```

Save, send, or aggregate each batch and emit only small results such as the count of successful records, batch IDs, or statistics. If all detailed results must be returned, consider pagination or persisting results to a data store instead of keeping everything in RAM.

## Using window to process inner streams

`window(maxSize)` splits the source into inner `Flux` streams, each window containing at most the specified number of elements. Unlike `buffer`, `window` emits an inner publisher instead of an already collected `List`. This enables processing elements in the window with its own pipeline without creating a collection upfront:

```java
import reactor.core.publisher.Flux;

Flux<Integer> processedCounts = events
    .window(500)
    .concatMap(window -> window
        .collectList()
        .flatMap(batch -> repository.saveAll(batch)
            .thenReturn(batch.size())), 1);
```

Here, each window has at most 500 elements; only the current window is collected into a list and persisted. `concatMap` serializes window processing. However, `collectList()` inside a window still retains up to one window in memory; increasing the window size also increases required memory.

`window` is useful when you need to apply reactive operators to each subgroup, such as counting, filtering, or combining events within an interval. `buffer` is usually simpler when you just need a collection to send to a bulk API. Both require finite window sizes if you want to control accumulated data.

## Reduce: keeping only the aggregated result instead of every element

If the goal is computing a sum, count, maximum, or small statistic, there is no need to collect every element into a list. `reduce` holds a single accumulated value and updates it as new elements arrive:

```java
import java.math.BigDecimal;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record PaymentStats(long count, BigDecimal total) {}

Mono<PaymentStats> stats = payments.reduce(
    new PaymentStats(0, BigDecimal.ZERO),
    (current, payment) -> new PaymentStats(
        current.count() + 1,
        current.total().add(payment.amount()))
);
```

Here, the accumulator only holds a count and a total amount, so memory depends on the size of the stats object rather than the number of payments. `reduce` emits one result only after the source completes. On an empty source, the overload with an initial value emits that initial value.

If you need to emit the accumulated state after each element, `scan` can emit intermediate values. Use an immutable accumulator or explicitly manage copying if state can be observed at multiple points in time. Avoid emitting the same mutable collection and continuing to mutate it, as a subscriber could observe modified contents after the signal was emitted.

## Backpressure does not automatically bound collection size

A common misconception is thinking that because Reactive Streams has backpressure, `collectList()` will automatically keep memory low. Backpressure regulates how many elements are allowed to be emitted across a subscription; it does not impose a limit on the total number of elements an accumulating operator must hold. `collectList()` continues requesting and storing data until the source completes.

Similarly, `limitRate(100)` tunes the upstream `request` batches, but it does not cause `collectList()` to hold only 100 elements. If the source emits 100,000 elements and downstream requests the final result, the collection can still contain all 100,000 elements.

To assess actual memory usage, account for:

- The number of elements held in the collection by `collect`.
- Average and peak sizes of individual elements.
- Buffers or prefetch of operators before and after the collection point.
- The number of batches or inner publishers that may be waiting due to concurrency.
- Queues in external clients, drivers, or event sources.

`buffer(500)` limits each list to 500 elements, but if downstream is slow and many batches are queued, total memory can still grow. Use `concatMap` with controlled prefetch, bounded concurrency, and backpressure-respecting sources to keep active batches predictable. If the source is hot or an adapter cannot pause emission, add an explicit overflow policy such as drop, latest, error, or a bounded queue.

## Choosing how to collect based on data characteristics

| Problem | Approach | Bounds to define |
|---|---|---|
| Small finite set, need to return all elements | `collectList()` | Element count and total data size |
| Need one value per key | `collectMap()` | Number of distinct keys and duplicate-key handling rule |
| Need to keep all values per key | `collectMultimap()` | Number of keys and total values across groups |
| Need to sort an entire finite set | `collectSortedList()` | Dataset size that can fit in RAM |
| Need a custom accumulation structure | `collect(supplier, accumulator)` | Capacity limit and overflow rules in the accumulator |
| Need to process large data in batches | `buffer(size)` or `bufferTimeout(size, time)` | Batch size, wait time, and pending batch count |
| Need to process each group as a publisher | `window(size)` | Window size and window processing concurrency |
| Only need summary metrics | `reduce()` or `count()` | Size of the accumulated state |

## Pre-collect verification checklist

Before collecting a `Flux` into a collection, answer the following questions:

1. Is the source guaranteed to complete? For a long-lived event stream, full `collect` will never emit a result.
2. What is the maximum number of elements? If unbounded, add a cap, paginate, or process in batches.
3. How large can each element be? Bounding element count does not mean bounding bytes.
4. Do you truly need to keep every element? If you only need sums, counts, or statistics, use `reduce`/`count`.
5. Does the data need group-by-group processing? Use `buffer` or `window` with finite sizes.
6. How many batches or inner publishers can be active concurrently? Limit concurrency and prefetch to control queues.
7. What happens when the limit is exceeded? Choose to emit an error, drop elements according to policy, evict old data, or write to external storage.

`collect` is useful when the aggregated result has a predictable size. When data can be large or keeps arriving, choose bounded accumulation, split into batches to process and release incrementally, or retain only a small summary state. Managing collections alongside demand, buffers, and concurrency helps Reactor pipelines avoid unbounded memory growth while preserving business data semantics.
