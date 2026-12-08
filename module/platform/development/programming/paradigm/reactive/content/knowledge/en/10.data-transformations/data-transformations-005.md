# Indexing Elements and Combining Data with Positional Information

In a reactive stream, sometimes values alone are not enough for business processing. You may need to know which position an element occupies in the stream, pair the first element of one source with the first element of another source, or preserve the original position when filtering and processing asynchronously. Reactor provides `index()` to attach a sequence index to each element and `zip`/`zipWith` to combine sources by emission order.

This lesson belongs to the **Data Transformations** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is on adding positional metadata and combining data by position while preserving the proper semantics of each stream.

After this lesson, you can:

- Number `Flux` elements with `index()` and use zero-based indices.
- Choose where to place `index()` to keep original indices or renumber after filtering.
- Combine streams in matching order using `zip` or `zipWith`.
- Understand behavior when one source is shorter, slower, or emits no data.
- Distinguish position within a single subscription from durable data identifiers.
- Test ordering, indices, and pairing with `StepVerifier`.

## 1. Why Is Positional Information Needed?

Suppose a stream contains orders. An application may need to number rows when exporting a report, attach sequence numbers for displayed results, or pair each order with a stream of supplementary information already prepared in the exact same order. In those cases, position is metadata of the element.

However, position is not the same as a business identifier. Index `0` may refer to the first element of a single subscription, but it does not prove that it is the same order on a later run. If the source changes order or adds elements, positions also change.

The two main operations in this lesson are:

| Operation | Purpose | Reactor Operator |
|---|---|---|
| Attach position to each element | Turns a value `T` into a pair of index and value | `index()` |
| Pair sources by emission position | Combines the n-th element of one source with the n-th element of another source | `zip`, `zipWith` |

## 2. Numbering Elements with `index()`

`Flux.index()` emits a `Tuple2<Long, T>` for each upstream element. The first component is a zero-based index starting from `0`; the second component is the original value.

```java
Flux<String> names = Flux.just("An", "Bình", "Chi");

Flux<Tuple2<Long, String>> numbered = names.index();
```

The resulting stream is equivalent in data to:

| Index | Value |
|---:|---|
| 0 | An |
| 1 | Bình |
| 2 | Chi |

You can read the two components using `getT1()` and `getT2()`:

```java
numbered.subscribe(tuple -> {
    long position = tuple.getT1();
    String name = tuple.getT2();

    System.out.println(position + ": " + name);
});
```

`index()` numbers elements in the order the operator receives them. It does not need to collect the entire `Flux` into a list before emitting results. As each element passes through the operator, the corresponding index is attached to that element.

### Converting Tuples into Explicitly Named Types

In business code, tuples with `getT1()` and `getT2()` can sometimes be hard to read. You can map them into a record that describes the meaning of the two fields:

```java
record Numbered<T>(long position, T value) {}

Flux<Numbered<String>> numberedNames = Flux.just("An", "Bình", "Chi")
    .index()
    .map(tuple -> new Numbered<>(tuple.getT1(), tuple.getT2()));
```

A record makes field names express their meaning more clearly and makes subsequent pipeline steps easier to read:

```java
numberedNames
    .doOnNext(item -> log.info(
        "Line {}: {}", item.position() + 1, item.value()
    ))
    .subscribe();
```

In this example, `position()` still starts at `0`; `1` is added only when displaying to users. This approach keeps zero-based indexing consistent throughout data processing and avoids mixing technical indices with display sequence numbers.

## 3. Indexing Before or After Filtering?

The placement of `index()` in the pipeline determines what the index represents. Placing `index()` before `filter` preserves positions in the original source. Placing it after `filter` renumbers the remaining elements starting from `0`.

```java
Flux<String> source = Flux.just("A", "B", "C", "D");

// Keep original positions in the source.
Flux<Tuple2<Long, String>> originalPositions = source
    .index()
    .filter(tuple -> !tuple.getT2().equals("B"));

// Renumber after removing B.
Flux<Tuple2<Long, String>> compactPositions = source
    .filter(value -> !value.equals("B"))
    .index();
```

The two results differ:

| Value | `index()` before `filter` | `index()` after `filter` |
|---|---:|---:|
| A | 0 | 0 |
| C | 2 | 1 |
| D | 3 | 2 |

Choose according to business meaning:

- **Keep original position:** use when you need to trace an element back to its position in the input data, for example reporting which line of an import file had an error.
- **Renumber:** use when you need to number the resulting list after filtering, for example displaying the order of selected items.

This principle also applies to operators that change element cardinality. If `flatMap` produces multiple results from a single element, placing `index()` before `flatMap` attaches the position of the source element; placing it after `flatMap` numbers each flattened result.

## 4. Combining Data by Position with `zipWith`

`zipWith` combines two Publishers by pairing elements in emission order: the first element of source A with the first element of source B, the second with the second, and so on.

```java
record Order(String id, long amount) {}
record DeliveryWindow(String slot) {}
record PlannedDelivery(Order order, DeliveryWindow window) {}

Flux<Order> orders = Flux.just(
    new Order("O-101", 120_000),
    new Order("O-102", 250_000)
);

Flux<DeliveryWindow> windows = Flux.just(
    new DeliveryWindow("09:00-11:00"),
    new DeliveryWindow("13:00-15:00")
);

Flux<PlannedDelivery> plan = orders.zipWith(
    windows,
    PlannedDelivery::new
);
```

Results paired by position:

| Position | Order | Delivery Window |
|---:|---|---|
| 0 | O-101 | 09:00-11:00 |
| 1 | O-102 | 13:00-15:00 |

`zipWith` does not look for a common key between two elements. It only pairs by emission order. Therefore, the example above is valid when the two sources have been prepared so that corresponding positions carry the same business association.

### Combining an Index with Another Stream

You can also attach a sequence number to the primary source and then combine it with metadata at the same position:

```java
record IndexedOrder(long position, Order order) {}
record ExportRow(long position, Order order, String region) {}

Flux<ExportRow> rows = orders
    .index()
    .zipWith(regions, (indexed, region) -> new ExportRow(
        indexed.getT1(),
        indexed.getT2(),
        region
    ));
```

Here, `regions` must emit corresponding regions in the exact same order as `orders`. If data must be matched by `orderId`, use that key to look up or join at an appropriate layer rather than relying on position.

### Using `zip` for Multiple Sources

`Flux.zip` combines multiple Publishers simultaneously. The result is typically a tuple containing one element from each source:

```java
Flux<Tuple3<Order, Customer, DeliveryWindow>> fullPlan = Flux.zip(
    orders,
    customers,
    windows
);
```

If you want a domain type, you can map the tuple:

```java
record DeliveryPlan(Order order, Customer customer, DeliveryWindow window) {}

Flux<DeliveryPlan> plans = Flux.zip(orders, customers, windows)
    .map(tuple -> new DeliveryPlan(
        tuple.getT1(),
        tuple.getT2(),
        tuple.getT3()
    ));
```

`Mono.zip` can also combine single results, such as fetching a customer profile and account limit and then constructing a DTO. With `Mono`, if one source completes empty, the combination cannot form a complete tuple and also completes empty; if one source signals an error, the error is propagated downstream. With `Flux.zip`, pairing continues until a complete tuple can no longer be formed, typically when one source completes and has no buffered elements left to pair.

## 5. What Happens When Sources Have Different Lengths?

`zip` only emits a result when one element is available from every source. Once a source completes, no further pairs can be formed after that source's buffered elements are exhausted. Consequently, the result typically has as many elements as the shortest source.

```java
Flux<String> products = Flux.just("Book", "Pen", "Bag");
Flux<Integer> quantities = Flux.just(2, 5);

Flux<String> lines = products.zipWith(
    quantities,
    (product, quantity) -> product + " x " + quantity
);
```

The output has only two lines:

```text
Book x 2
Pen x 5
```

`Bag` has no corresponding quantity so no pair is formed. If business rules require keeping all products, explicitly define a default value for missing parts or normalize the data before zipping. Do not assume `zip` fills in default values automatically.

Several cases to distinguish:

| Scenario | Behavior to remember |
|---|---|
| One source is empty | No complete tuple can be formed; the zip result completes without emitting elements. |
| One source errors | The zip result terminates with an error. |
| One source never emits | Cannot pair if that source emits nothing; the pipeline can wait indefinitely without a timeout or cancellation. |
| One source is slow | Faster sources may have to wait for the corresponding element; `zip` can buffer arriving elements in an internal queue. |
| One source is shorter | Once no more elements remain to pair, `zip` completes and cancels the remaining sources per operator semantics. |

When sources have very different emission rates or one source may go silent for a long time, consider timeouts, prefetch limits, and buffering policies. `zip` is suited when you need tuples synchronized by position; it is not a tool for correlating events by time or by business key.

## 6. Emission Order and Asynchronous Operators

`index()` numbers elements in the order they pass through the operator's position. If asynchronous processing follows and allows out-of-order completion, the observed output order may differ from the index order.

Example:

```java
Flux<IndexedResult> results = source
    .index()
    .flatMap(tuple -> asyncLookup(tuple.getT2())
        .map(value -> new IndexedResult(tuple.getT1(), value)));
```

`flatMap` allows inner Publishers to run concurrently. An element with index `5` may complete before an element with index `4`. The index still indicates the source position, but the emission order of results may differ from source order.

If you need to run concurrently while preserving output order according to the source, consider `flatMapSequential`:

```java
Flux<IndexedResult> orderedResults = source
    .index()
    .flatMapSequential(tuple -> asyncLookup(tuple.getT2())
        .map(value -> new IndexedResult(tuple.getT1(), value)), 8);
```

`flatMapSequential` can subscribe to and execute multiple inner Publishers concurrently, while emitting results in the order of inner Publishers in the source. If you need tasks executed strictly one at a time, `concatMap` is another option, at the cost of no concurrency between inner Publishers.

Do not use indices to mask out-of-order data. If business rules require sorting by timestamp, sequence number from the source system, or a specific key, use that data field and define rules for handling late-arriving data.

## 7. Position Is Per-Subscription Metadata, Not a Durable ID

`index()` creates indices per subscription. When the pipeline is subscribed to again, numbering restarts from the beginning. If the source is cold and replays the same data, positions may match; if the source changes, positions also change.

Example:

```java
Flux<Tuple2<Long, String>> indexed = Flux.just("A", "B").index();

indexed.subscribe(System.out::println);
indexed.subscribe(System.out::println);
```

Each subscriber receives its own numbering starting from `0`. This is useful for per-run processing, but insufficient for generating transaction IDs, message IDs, or long-term storage keys.

Use:

- `index()` for relative position within a single emission sequence or processing run.
- Business IDs such as `orderId` and `customerId` for record identification.
- Source-issued sequence numbers when stable ordering across retries, partitions, or multiple runs is needed.
- Timestamps together with tie-breaking rules when ordering events chronologically.

If you need to report which line in an import file failed, the index can be suitable information for that import run. If you need to update that same order tomorrow, use the order ID, not position `17`.

## 8. Backpressure and the Cost of Combining Sources

`index()` is a one-to-one transformation: each received element produces one element with an added index. It does not need to collect the entire stream into memory. Downstream demand continues propagating through the operator according to Reactor's backpressure mechanism.

`zip` must wait for one element from each source to form a tuple. Therefore, if one source is faster than another, elements from the faster source may be held in an internal queue until the corresponding element arrives. For sources with a large speed mismatch, pay attention to prefetch and buffer capacity.

Some operational principles:

- Do not pair two sources by position if they do not share the same ordering rule and positional semantics.
- Avoid zipping a fast, unbounded source with a source that may stop emitting indefinitely without a timeout or cancellation policy.
- Keep appropriate concurrency and prefetch limits when branches involve asynchronous processing.
- Measure latency, queued element counts, and timeouts when a pipeline depends on multiple sources.
- If data can be matched by a key, prefer an explicit key rather than implicit synchronization by position.

## 9. Testing Numbering and Combining Data

`StepVerifier` helps verify indices, ordering, and behavior when one source is shorter.

### Testing `index()`

```java
StepVerifier.create(Flux.just("A", "B", "C").index())
    .assertNext(tuple -> {
        assertThat(tuple.getT1()).isEqualTo(0L);
        assertThat(tuple.getT2()).isEqualTo("A");
    })
    .assertNext(tuple -> {
        assertThat(tuple.getT1()).isEqualTo(1L);
        assertThat(tuple.getT2()).isEqualTo("B");
    })
    .assertNext(tuple -> {
        assertThat(tuple.getT1()).isEqualTo(2L);
        assertThat(tuple.getT2()).isEqualTo("C");
    })
    .verifyComplete();
```

Assertions inside `assertNext` can use AssertJ or whichever assertion library the project uses. If not using AssertJ, replace with equivalent checks from your testing framework.

### Testing `zipWith` When One Source Is Shorter

```java
StepVerifier.create(
        Flux.just("Book", "Pen", "Bag")
            .zipWith(Flux.just(2, 5), (name, quantity) -> name + quantity)
    )
    .expectNext("Book2", "Pen5")
    .verifyComplete();
```

The test confirms that only two pairs are produced because the `quantity` source has only two elements.

### Testing Positions After Filtering

```java
StepVerifier.create(
        Flux.just("A", "B", "C")
            .filter(value -> !value.equals("B"))
            .index()
    )
    .expectNextMatches(tuple -> tuple.getT1() == 0L && tuple.getT2().equals("A"))
    .expectNextMatches(tuple -> tuple.getT1() == 1L && tuple.getT2().equals("C"))
    .verifyComplete();
```

Add tests for the case where `index()` precedes `filter` if the application needs to preserve original positions. For asynchronous pipelines, also explicitly test whether the output must preserve order or only carry the source index along.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming indices start at `1` | Off-by-one errors when indexing arrays or matching data. | `index()` starts at `0`; add `1` only at the display layer if needed. |
| Placing `index()` after `filter` while expecting original positions | Remaining elements are renumbered. | Place `index()` before `filter` to keep source indices. |
| Using `zipWith` to join by ID | Two elements at the same position may belong to different entities. | Join by business key or look up by ID. |
| Assuming `zip` waits for the longest source | Shorter source prevents forming further pairs. | Normalize lengths or define a policy for missing entries. |
| Using `flatMap` and assuming output preserves order | Inner Publishers may complete out of order. | Use `flatMapSequential` or `concatMap` when ordering must be preserved. |
| Using index as a durable identifier | Position can change across subscriptions or when the source changes. | Use a stable ID provided by business logic or the data source. |

## 11. Operator Selection Checklist

Before introducing positional information or combining multiple sources into a pipeline, check:

- Should the index represent the original position or the position after filtering?
- Should the position be zero-based or converted to a 1-based display number?
- Do the two sources have the same ordering and the same number of elements?
- If one source is empty, errors, never emits, or is shorter, what is the expected result?
- Will asynchronous processing alter the output order?
- Is the position only used within a single subscription, or is a durable identifier needed?
- Are buffer sizes and prefetch suitable when sources run at different speeds?
- Have filtering, pairing, shorter-source, and ordering cases been tested?

When you understand `index()` and `zipWith` accurately, you can attach positions to individual elements, combine data in intentional order, and maintain traceability in `Flux` pipelines. The key is always giving positions clear business meaning while controlling the length, speed, and ordering of the sources involved in the combination.
