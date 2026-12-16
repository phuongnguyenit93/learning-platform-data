# Expanding One Input into Multiple Outputs with `flatMap`

> **Key idea:** `flatMap` applies a transformation to **each input element**, where each element can produce **zero, one, or multiple output elements**. Then, the inner collections/streams are **flattened** into a single output stream. In dataflow, this is a useful transformation pattern when the number of results depends on the data content.

This lesson belongs to the **Transformations** chapter of the **DATAFLOW_PROGRAMMING** module. We will read `flatMap` through dependency graphs and token flows, practice with Java Stream and Project Reactor, and examine its consequences for ordering, concurrency, backpressure, errors, and distributed processing. The goal is not only to remember syntax but to understand **how many elements each element turns into, where the results go, and when downstream can process them**.

## 1. Problem: One Order Has Multiple Product Line Items

Suppose a source receives orders:

~~~text
Order(101, items=[A, B])
Order(102, items=[])
Order(103, items=[C, D, E])
~~~

The warehouse team needs to process **individual product line items**, rather than entire orders. We want:

~~~text
Line(101, A)
Line(101, B)
Line(103, C)
Line(103, D)
Line(103, E)
~~~

Order 101 produces **2** lines, order 102 produces **0** lines, and order 103 produces **3** lines. A regular `map` can turn each order into **a list**; `flatMap` goes further, emitting the elements **inside the lists** onto the same stream.

~~~mermaid
flowchart LR
    A["Order 101"] --> F["flatMap: extract items"]
    B["Order 102"] --> F
    C["Order 103"] --> F
    F --> X1["Line 101/A"]
    F --> X2["Line 101/B"]
    F --> X3["Line 103/C"]
    F --> X4["Line 103/D"]
    F --> X5["Line 103/E"]
~~~

In the diagram, the edges from `flatMap` to each `Line` illustrate **the number of emitted results**. In a streaming API, the `Line` items usually travel **sequentially over the same output edge** to the downstream node; the system does not necessarily create five physical channels.

### Learning Objectives

After this lesson, you will be able to:

1. Interpret `flatMap` as a **0..N** (*zero-to-many*) operation and distinguish it from `map`, `filter`, and `flatten`.
2. Write `flatMap` with Java Stream to turn a list of objects into a stream of detail records.
3. Use `Flux.flatMap` to connect inner streams, and distinguish `flatMap`, `concatMap`, and `flatMapSequential` in asynchronous processing.
4. Explain why expanding data can increase traffic, use buffers, and create backpressure requirements.
5. Handle correlation keys, per-branch errors, concurrency limits, and output ordering.

## 2. Core Semantics: Map Then Flatten

Suppose a source provides elements of type `A`. The transformation function:

\[
f: A \rightarrow \operatorname{Collection}(B)
\]

can return **a collection** of arbitrary size for each `A`. In streaming variants, the return value is usually `Stream<B>` or `Publisher<B>`.

Two distinct steps:

1. **Map:** apply `f` to each element. The initial result is **a stream of collections/inner streams**.
2. **Flatten:** emit the elements inside each collection/inner stream into a single shared output stream according to the operator's semantics.

~~~text
Input:      [a1, a2, a3]
                 |
map(f):     [[b1,b2], [], [b3,b4,b5]]
                 |
flatten:    [b1, b2, b3, b4, b5]
~~~

For **ordered collections and sequential processing**, you can think of it as:

\[
\operatorname{flatMap}(S,f)
= \operatorname{flatten}(\operatorname{map}(S,f)).
\]

This expression shows the essence of **mapping then flattening one level**. With asynchronous `flatMap` in reactive libraries, **inner streams can run concurrently and interleave elements**: the results are still flattened, though the order does not necessarily match sequential list concatenation.

**Important:** `flatMap` does **not** automatically mean parallel execution, does not automatically skip every empty/null element the same way across all libraries, and does not automatically provide distribution or retries. Always read the contract of the specific API.

## 3. Comparing `map`, `filter`, `flatten`, and `flatMap`

| Operation | Typical Transformation Function | Output Count per Input | Purpose |
| --- | --- | --- | --- |
| `map` | `A -> B` | Typically exactly **1** | Transform value/type |
| `filter` | `A -> boolean` | **0 or 1** | Keep or drop elements by condition |
| `flatten` | `Collection<Collection<B>> -> Collection<B>` | Depends on inner collections | Remove one level of nesting |
| `flatMap` | `A -> Stream<B>` / `A -> Publisher<B>` | **0..N** | Produce multiple elements and merge them into a shared stream |
| `groupBy` | `A -> key` | Depends on groups | Group by key, often producing sub-streams/groups |
| `reduce` | `Stream<B> -> R` | Usually 1 result per finite reduction | Aggregate multiple elements |

Example:

~~~text
Data: [1, 2, 3]

map(x -> [x, -x]):
    [[1, -1], [2, -2], [3, -3]]

flatMap(x -> [x, -x]):
    [1, -1, 2, -2, 3, -3]

filter(x -> x % 2 == 1):
    [1, 3]

map(x -> x * 10):
    [10, 20, 30]
~~~

`flatMap` can act as a filter if the function returns an empty stream for elements that fail a condition. However, when you only want to drop elements, `filter` **expresses intent more clearly** and is usually easier to optimize/read. Similarly, when there is always a single result, `map` is usually simpler than `flatMap`.

### Distinguishing Result Expansion from Broadcast

The following two graphs differ in meaning:

~~~text
Broadcast an Order:
                        ┌→ Risk Check(Order)
Order ─→ fan-out ───────┤
                        └→ Calculate Fee(Order)

flatMap an Order:
Order ─→ extract line items ─→ Line A, Line B, Line C
~~~

**Broadcast/fan-out** supplies the same element to **multiple processing branches**. **`flatMap`** uses the contents of one element to **generate a set of outputs** and emit those outputs. Complex designs may use both: broadcast an order to two types of analysis, and have each branch use `flatMap` to expand internal data.

## 4. Modeling `flatMap` with a Dataflow Graph

An order processing pipeline:

~~~mermaid
flowchart LR
    O["Order stream"] --> V["validate"]
    V --> F["flatMap: Order -> Line*"]
    F --> P["priceLine"]
    P --> G["groupBy orderId"]
    G --> A["sum"]
    A --> R["Quote stream"]
~~~

Rules of the `flatMap` node:

- **Input:** one `Order` token.
- **Processing:** extract the list of line items, applying any required conditions/transformations.
- **Output:** emit `k` `Line` tokens, where `k >= 0` and may vary across orders.
- **Downstream:** receives each `Line` on the next edge; the aggregation step needs to know **which order each line item belongs to**.

Because the number of output tokens depends on the data, this variant is **a transformation with a dynamic emission rate**. It cannot be assumed to be an SDF (*Synchronous Dataflow*) actor with a fixed output rate on its outgoing edge. If a problem always produces exactly three elements and this is guaranteed for all inputs, the actor can still be modeled with a suitable fixed rate; **the API name `flatMap` does not dictate the underlying model of computation**.

### Emitting Multiple Elements Alone Is Not Enough

If downstream needs to compute the **total amount per order**, it must distinguish lines of order 101 from order 103. Emitting only `"A"`, `"B"`, `"C"` while **losing `orderId`** makes accurate aggregation difficult.

Outputs should carry the key:

~~~text
Line(orderId=101, sku=A)
Line(orderId=101, sku=B)
Line(orderId=103, sku=C)
~~~

When working across multiple streams, correlation keys are also useful for joins, partitioning, and per-order ordering.

## 5. Java 17: `flatMap` on a Finite Stream

Java `Stream.flatMap` accepts a function returning a `Stream<R>` for each element; inner streams are flattened into the resulting stream. Standalone runnable example on Java 17:

~~~java
import java.util.List;

public class FlatMapOrdersDemo {
    record Order(long id, List<String> skus) {}
    record Line(long orderId, String sku) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(101, List.of("A", "B")),
            new Order(102, List.of()),
            new Order(103, List.of("C", "D", "E"))
        );

        // Map Order -> Stream<Line>, then flatten into Stream<Line>.
        List<Line> lines = orders.stream()
            .flatMap(order ->
                order.skus().stream()
                    .map(sku -> new Line(order.id(), sku))
            )
            .toList();

        lines.forEach(System.out::println);
    }
}
~~~

With the input list and an **ordered sequential** stream as shown, the output is:

~~~text
Line[orderId=101, sku=A]
Line[orderId=101, sku=B]
Line[orderId=103, sku=C]
Line[orderId=103, sku=D]
Line[orderId=103, sku=E]
~~~

Detailed explanation:

1. `orders.stream()` creates a stream of `Order`s, each order appearing once.
2. `order.skus().stream()` creates an **inner** stream of SKUs within an order. Order 102 produces an empty stream.
3. `map(sku -> new Line(...))` preserves `orderId` and turns each SKU into a `Line`.
4. `flatMap` merges the contents of the inner streams into a shared `Line` stream.
5. `toList()` is a **terminal operation** that triggers execution of the finite pipeline and collects results.

### What Happens If `map` Is Used Instead?

~~~java
var nested = orders.stream()
    .map(order ->
        order.skus().stream()
            .map(sku -> new Line(order.id(), sku))
            .toList()
    )
    .toList();
~~~

`nested` is a `List<List<Line>>`, containing three sublists corresponding to the three orders (the sublist for order 102 is empty). That is appropriate if you **want to preserve group boundaries**, but not when downstream needs **a flat stream of line items**.

### Does Java Stream Automatically Run in Parallel?

No. `stream()` in the example is **sequential**. To execute in parallel, you must use an appropriate mechanism such as `parallelStream()`; then results and parallelism depend on the source, operators, collector, and thread-safety of the functions.

**Do not switch to `parallelStream()` just because you are using `flatMap`.** With blocking I/O, side effects, or order-sensitive operations, sharing `ForkJoinPool` and resource contention can make performance or correctness unpredictable.

## 6. `flatMap` in Reactive Streams: One Element Produces a `Publisher`

In the reactive Java ecosystem, `Flux.flatMap` (Project Reactor) applies a mapper to obtain an **inner `Publisher`** for each source element, subscribes to them, and flattens elements emitted by those Publishers.

Minimal example with Project Reactor (`reactor-core`):

~~~java
import reactor.core.publisher.Flux;
import java.util.List;

public class ReactorFlatMapDemo {
    record Order(long id, List<String> skus) {}
    record Line(long orderId, String sku) {}

    public static void main(String[] args) {
        Flux<Order> orders = Flux.just(
            new Order(101, List.of("A", "B")),
            new Order(102, List.of()),
            new Order(103, List.of("C", "D", "E"))
        );

        Flux<Line> lines = orders.flatMap(order ->
            Flux.fromIterable(order.skus())
                .map(sku -> new Line(order.id(), sku))
        );

        lines.collectList()
            .doOnNext(System.out::println)
            .block();
    }
}
~~~

In this example, every inner `Flux` is synchronous and finite. The result contains the five corresponding `Line`s, but you should not infer from a synchronous example that **all asynchronous `flatMap` pipelines preserve input order across orders**.

Differences compared to Java Stream:

| Java Stream | Project Reactor `Flux` |
| --- | --- |
| Typically represents synchronous processing of a finite sequence | Can represent finite or long-lived asynchronous streams |
| `flatMap` takes an inner `Stream` | `flatMap` takes an inner `Publisher` |
| Encounter order of an ordered stream is defined by the API under compliant processing | `Flux.flatMap` can **interleave** elements from multiple inner Publishers |
| Terminal operation like `toList()` triggers processing | Subscription/consumer triggers signal flow |
| No Reactive Streams demand protocol | Publisher/Subscriber coordinate via `request(n)` when protocol-compliant |

For `Mono`, `Mono.flatMap` flattens an inner `Mono` (**0 or 1** result, not 1-to-many expansion). When a `Mono`'s mapper produces **multiple elements**, use `Mono.flatMapMany` to obtain a `Flux`; API selection depends on **result cardinality/type**, not just the name `flatMap`.

## 7. Ordering When `flatMap` Runs Asynchronously

Suppose a source sequentially emits requests `1, 2, 3`, each needing to call a different service:

~~~text
Request 1 ──────────────── finishes last
Request 2 ─────── finishes middle
Request 3 ─── finishes first
~~~

`Flux.flatMap` can subscribe to/process inner Publishers **concurrently**, then emit data as each inner produces results. The output may be `3, 2, 1` even though the source emitted `1, 2, 3`.

Illustrative example with `Mono.delay`:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;

Flux<Integer> source = Flux.just(1, 2, 3);

Flux<String> unordered = source.flatMap(i ->
    Mono.delay(Duration.ofMillis((4 - i) * 100L))
        .map(tick -> "done-" + i)
);

// May emit done-3, done-2, done-1;
// actual scheduling and latency depend on the scheduler.
~~~

Do not assume `flatMap` always reverses order: it **allows results to interleave**; the exact order depends on the inner Publishers, scheduler, and emission timing.

### `flatMap`, `concatMap`, and `flatMapSequential`

| Reactor Operator | Inner Publisher Handling | Output Order | Typical Trade-offs |
| --- | --- | --- | --- |
| `flatMap` | Can process multiple inners concurrently | May **interleave** as elements become ready | Good throughput for independent tasks; unpredictable order |
| `concatMap` | Processes inners **sequentially**, waiting for the previous inner to complete | Follows source order and each inner's order | Higher latency if one inner is slow or never completes |
| `flatMapSequential` | Can subscribe to multiple inners eagerly, but emits in outer source order | Preserves outer source grouping order | Must buffer early inner results; susceptible to head-of-line blocking |

~~~java
Flux<String> keptInOrder = source.concatMap(i ->
    Mono.delay(Duration.ofMillis((4 - i) * 100L))
        .map(tick -> "done-" + i)
);

Flux<String> concurrentlyOrdered = source.flatMapSequential(i ->
    Mono.delay(Duration.ofMillis((4 - i) * 100L))
        .map(tick -> "done-" + i)
);
~~~

These are two **different orchestration strategies**. If business logic requires preserving order emission order or keyed state updates, define the required ordering semantics **before choosing an operator**. Multiple streams across multiple partitions do not automatically have a global order.

### Special Reminder: Flattened Results Can Still Carry Keys

If each order generates a set of line items and asynchronous `flatMap` interleaves lines from multiple orders, **position/order does not identify which order a line belongs to**. Attaching `orderId` to every output element preserves the ability to group accurately by key.

## 8. `flatMap`, Asynchronous Tasks, and `CompletableFuture`

`CompletableFuture` expresses a **single asynchronous result**, not a multi-element stream. It has a conceptually similar mechanism for **flattening nested structures**, but **with different result cardinality**:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> initial =
    CompletableFuture.completedFuture(10);

// Result remains CompletableFuture<CompletableFuture<Integer>>.
CompletableFuture<CompletableFuture<Integer>> nested =
    initial.thenApply(x ->
        CompletableFuture.completedFuture(x * 2)
    );

// thenCompose flattens one level of Future.
CompletableFuture<Integer> flattened =
    initial.thenCompose(x ->
        CompletableFuture.completedFuture(x * 2)
    );

System.out.println(flattened.join());  // 20
~~~

`thenCompose` avoids Future-inside-Future: `A -> CompletableFuture<B>` is composed into `CompletableFuture<B>`. It does **not** automatically turn one element into multiple events.

If you want to call an async API per order and emit **individual line items**, you can:

1. Use `CompletableFuture` to fetch `List<Line>` for each order.
2. After the futures complete, flatten the lists using `Stream.flatMap`.
3. Or use `Flux.flatMap` to connect async Publishers and emit line items continuously with demand/backpressure.

When choosing an approach, consider concurrency limits, memory for holding results, error handling, and whether consumers need elements early as each branch completes.

## 9. Calculating Output Cardinality and Operational Cost

Suppose a source emits `N` elements. Each element `i` expands into `k_i` elements, with `k_i >= 0`. The total number of results is:

\[
M = \sum_{i=1}^{N} k_i.
\]

Example:

| Source Element | `k_i` | Results |
| --- | ---: | --- |
| Order 101 | 2 | A, B |
| Order 102 | 0 | None emitted |
| Order 103 | 3 | C, D, E |
| **Total** | **5** | **5 line items** |

**Consequence:** A downstream consumer must process `M` elements, not just `N` source elements. If each input event expands to 12 events on average, a source of 500 events/second can generate roughly **6,000 results/second** on the output edge, assuming steady average rates and no filtering.

If `k_i` varies widely or is unbounded, a single element can trigger a massive **burst**. This affects:

- **Memory:** is the entire result list held before emission, or are elements emitted incrementally?
- **Throughput:** can downstream keep up with the total new token rate?
- **Latency:** does one input with many outputs stall subsequent inputs?
- **Load balancing:** can a "hot" key produce far more results than other keys?
- **Buffering at join points:** downstream join operators may have to wait for remaining outputs.

### Concurrency Limits in Reactor `flatMap`

`Flux.flatMap` provides overloads to specify **concurrency** and **prefetch**:

~~~java
Flux<Integer> source = Flux.range(1, 1000);

Flux<Integer> expanded = source.flatMap(
    i -> Flux.range(i * 10, 3),
    8,  // concurrency: limits active inner Publishers at once
    4   // prefetch: initial demand per inner per Reactor's contract
);
~~~

In this example, `Flux.range(i * 10, 3)` generates 3 numbers for each `i`. `concurrency = 8` caps the number of concurrently active inner Publishers, **not** the maximum total elements buffered across the system. `prefetch = 4` affects demand/requests and how the operator manages inners; actual memory usage still depends on downstream, queues, and processing speed.

If the mapper creates I/O tasks or long-lived publishers, choose concurrency considering connection limits, memory, CPU, and bottleneck potential.

## 10. Backpressure When One Input Expands into Many Outputs

Consider a pipeline:

~~~text
Source: 500 Orders/s → flatMap (avg 12 Lines/Order)
                     → 6,000 Lines/s → downstream: 2,000 Lines/s
~~~

Under steady emission, results arrive at downstream faster than it can process by roughly **4,000 Lines/second**. Without throttling the source or bounding in-flight items, queues/buffers can grow.

**Backpressure** allows consumers to signal element demand, regulating emission rates accordingly. In the Reactive Streams protocol, `Subscription.request(n)` grants permission to receive up to `n` **additional** elements per demand; it does **not** represent `n` elements/second.

For `flatMap` with inner sources, the runtime must coordinate **downstream** demand, demand placed on **inner Publishers**, and the number of **active inners**. Decisions to make:

1. **Can outputs be streamed incrementally?** `Flux.fromIterable(list)` can work with elements on demand; having the mapper eagerly construct a huge list can still consume excessive memory.
2. **Do inner sources honor demand?** An adapter wrapping a push-based API may not be able to slow down the external sender, even if the internal Publisher has a demand contract.
3. **What is the concurrency cap?** Opening too many simultaneous queries can exhaust connections or queues.
4. **What is the maximum buffer size?** Should fast sources wait, drop, spill to a durable queue, or error when thresholds are exceeded?
5. **Is ordering required?** `flatMapSequential` may have to buffer results from fast-completing inners while waiting on the first inner.

### Backpressure Does Not Replace Business Logic Limits

If an invalid input record generates **millions of elements**, even if downstream consumes strictly at demand rate, CPU cost, task count, and processing duration can still become excessive. Applications also need limits like `maxItemsPerInput`, timeouts, validation, quotas, or explicit rejection policies.

## 11. Error Handling and Anomalous Data

### 11.1. One Failing Inner Publisher Can Affect the Whole Stream

In the reactive model, an inner Publisher emitting an error can cause `flatMap` to fail the entire pipeline and cancel other subscriptions under the operator's default contract. If you want **each failing order recorded individually**, handle errors at the appropriate boundary instead of failing the entire stream.

Reactor pseudocode illustrating **per-inner error handling**:

~~~java
// Assumes orders is Flux<Order>; lookupLines returns Mono<List<Line>>.
Flux<Line> lines = orders.flatMap(order ->
    lookupLines(order)
        .onErrorResume(error -> {
            logFailure(order.id(), error);
            return Mono.just(List.of()); // Produce no Lines for failing order.
        })
        .flatMapMany(Flux::fromIterable)
);
~~~

This code is an **integration sketch**: `lookupLines` and `logFailure` represent application functions, not built-in APIs. Turning an error into an empty list means **business output for that order is lost**; only do this if permitted. In real systems, you can emit a `Failure(orderId, reason)` to a dedicated channel so failures are not silently dropped.

You can use error-delaying policies in operators like `flatMapDelayError`, but understand that it **does not fix corrupted data** and may continue consuming resources until the remaining sources complete.

### 11.2. Empty Results Must Have Clear Semantics

`flatMap(order -> Flux.empty())` could mean:

- An order with no line items: valid state, produces no output.
- An order filtered out because it did not meet a condition.
- An order that failed and had its error "swallowed" with no output.

These three cases are **business-distinct**, yet all manifest as **0 output tokens**. If downstream needs to count failed orders, represent status explicitly or count/record failures at the right place.

### 11.3. Retries and Side Effects

If the mapper calls an external service or writes to a database, retries can re-execute side effects. To prevent duplicate processing, use idempotency keys, deduplication, or transactions as required. `flatMap` does not guarantee *exactly-once* merely because results are emitted into a single stream.

When cancelling a subscription, external I/O tasks do not necessarily stop immediately; Publisher cancellation and external system cancellation must be verified against the specific library/adapter.

## 12. State, Ordering, and Correlation After Expansion

### 12.1. Preserving Keys

Example:

~~~text
Input:
  Order 101: [A, B]
  Order 102: [C]

Output (may interleave):
  Line(101,A), Line(102,C), Line(101,B)
~~~

Even when lines interleave, the `orderId` key still allows downstream to sum accurately per order or route to the corresponding partition.

### 12.2. Knowing When an Order Has Finished Emitting Results

This is a challenge of **flattened streaming**: after seeing `Line(101,A)`, downstream **does not know** whether order 101 has more lines without group-end metadata or an expected count. Design options:

- Carry `lineCount` in input metadata and line items; downstream knows how many to expect.
- Emit an explicit **per-order completion signal** on a related channel (requires designing ordering/correlation).
- Perform aggregation inside each order's **inner Publisher** before flattening.
- For unbounded data, use windows, timeouts, and appropriate checkpoint/state mechanisms.

If you need one aggregate result per order and the order record already holds the full list, sometimes **there is no need to flatten across the entire pipeline**: summing inside a `map` is simpler.

### 12.3. Example of Aggregating Directly Inside Each Group

~~~java
// orders: Flux<Order>, where each Order's skus contains all line items.
// When only the line count is needed, not individual Lines:
Flux<String> counts = orders.map(order ->
    "order=" + order.id() + ", count=" + order.skus().size()
);
~~~

This keeps **one output per input**, making completion detection much easier. Use `flatMap` only when downstream genuinely needs to process **each expanded element**.

## 13. When Is `flatMap` Useful and When Should It Be Avoided?

| Scenario | Is `flatMap` Appropriate? | Notes |
| --- | --- | --- |
| Split an order into individual SKU lines | **Yes** | Preserve `orderId` if aggregation/join is needed |
| Split a sentence into tokens | **Yes** | One sentence can yield 0..N words |
| Call an API per ID and receive a list of results | **Yes** | Bound concurrency, timeouts, and error handling |
| Filter invalid orders | Possible, but **`filter` is clearer** | Avoid forcing a mapper to return empty streams needlessly |
| Convert VND price to USD for each line | Usually **`map`** | 1 element becomes 1 element |
| Sum total amount of an Order already holding all items | Usually **`map`/internal reduce** | No need to flatten and re-group |
| Need exact input order with async inners | **`concatMap`** or order-preserving design | Accept throughput/latency trade-offs |
| Inner Publisher may be unbounded | Consider carefully | `concatMap` may never move to the next inner; `flatMap` may keep many long-lived inners |

A well-designed transformation has a clear contract: **max element count, data types, keys, errors, ordering, and cancellation behavior**. This matters more than shortening syntax.

## 14. Hands-On Exercise: Splitting Purchase Events into Line Details

**Problem:** A system receives three events:

~~~text
Purchase(id=20, quantities=[2, 1])
Purchase(id=21, quantities=[])
Purchase(id=22, quantities=[3])
~~~

Each number in `quantities` must become an `ItemQuantity(purchaseId, quantity)` record. Downstream wants to compute **total item quantity per `purchaseId`**.

**Tasks:**

1. Write the `flatMap` output for the three events.
2. State the type of the mapper function and explain why plain `map` creates a nested structure.
3. Write Java Stream code to flatten the data.
4. Suppose each event expands into at most 100 records and the source emits 1,000 events/second. In the worst case, how many records/second must downstream be ready to handle?
5. If `Flux.flatMap` calls an asynchronous API to retrieve purchase lines, can we infer that all lines of Purchase 20 will appear before lines of Purchase 22? What data must be carried to aggregate correctly?

<details>
<summary>Solution Hint</summary>

Expected output when processing ordered collections sequentially:

~~~text
ItemQuantity(20, 2)
ItemQuantity(20, 1)
ItemQuantity(22, 3)
~~~

Purchase 21 produces **zero elements**. The corresponding mapper has type `Purchase -> Stream<ItemQuantity>`, whereas `map` to `List<ItemQuantity>` produces a nested collection.

~~~java
record Purchase(int id, List<Integer> quantities) {}
record ItemQuantity(int purchaseId, int quantity) {}

List<Purchase> purchases = List.of(
    new Purchase(20, List.of(2, 1)),
    new Purchase(21, List.of()),
    new Purchase(22, List.of(3))
);

List<ItemQuantity> result = purchases.stream()
    .flatMap(purchase ->
        purchase.quantities().stream()
            .map(qty -> new ItemQuantity(purchase.id(), qty))
    )
    .toList();
~~~

This snippet is an **illustrative method body** using `java.util.List` in a Java 17 context. The maximum total outputs under the given bound is **1,000 × 100 = 100,000 records/second**. This is the **worst case**, not the average rate.

With asynchronous `Flux.flatMap`, outputs can **interleave across Purchases**. Keep `purchaseId` on every record and aggregate by key. If you need to know **when all records of each Purchase have arrived**, design a group completion contract, expected counts, or aggregate directly inside the inner Publisher.

</details>

### Quick Self-Check

1. **Can one element emit 0 results through `flatMap`?** Yes, when the mapper returns an empty stream/Publisher.
2. **Does `flatMap` always execute in parallel?** No; Java Stream is sequential by default, and Reactive Streams depends on the operator, source, and scheduler.
3. **Why can asynchronous `flatMap` reorder results?** Inner Publishers emit data at different times and can interleave.
4. **What to choose if source order is needed with async inners?** Consider `concatMap` or `flatMapSequential` depending on concurrency and memory requirements.
5. **Does `CompletableFuture.thenCompose` expand 1 element into multiple tokens?** No; it flattens a nested Future for a single result.
6. **Why are correlation keys important?** When data from multiple inputs interleaves, keys allow joining and aggregating by the right entity.

## 15. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **flatMap** | Maps each element to a sub-collection/sub-stream and flattens the results |
| **0..N expansion** | Each input can generate zero or many outputs |
| **Inner Publisher** | Publisher created by the mapper from a source element |
| **Flatten** | Removes one level of nesting and emits the inner elements |
| **Concurrency** | Number of processing branches that can remain active simultaneously |
| **Prefetch** | Initial lookahead demand configured by certain operators |
| **Backpressure** | Mechanism coordinating sent data volume with consumer capacity |
| **Correlation key** | Key used to join/aggregate by the right entity |
| **Resequencing** | Restoring order by sequence number or source contract |
| **Head-of-line blocking** | A slow branch delaying later results when preserving order |

## 16. Conclusion

`flatMap` is a foundational tool when **one input element can produce 0, 1, or many output elements**. In Java Stream, it flattens inner streams into an ordered stream per the source/operator contract. In Project Reactor, `Flux.flatMap` also lets inner Publishers execute asynchronously and **interleave results**, offering throughput gains while requiring clear understanding of ordering and resources.

To use `flatMap` properly in a dataflow graph, specify **the possible token count, correlation keys, required ordering, concurrency limits, backpressure, error policy, and group completion semantics**. When these are well defined, you can scale a pipeline from a simple collection transformation to continuous, parallel, or distributed data processing while preserving business semantics.
