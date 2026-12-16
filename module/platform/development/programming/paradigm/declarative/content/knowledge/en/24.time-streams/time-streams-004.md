# Stream Operators, Intermediate State, and Composability

A data stream is a sequence of elements processed as they appear or as the system reads them from a source. We commonly describe a stream by chaining operators such as `map`, `filter`, `flatMap`, `group`, `window`, and `aggregate`. Each operator accepts a stream or value, applies a rule to the data, and produces output for the next step. This style lets us focus on the desired transformations rather than writing loops and managing element retrieval step by step.

However, not every operator looks only at the current element. `map` and `filter` typically process each element independently; `distinct` must remember previously seen values; `aggregate` must retain an accumulator; `window` must retain elements belonging to open windows. The intermediate state of these operators affects memory, latency, parallelism, failure recovery, and how steps compose.

To compose pipelines correctly, you need to understand what data types each operator accepts and produces, what state it retains, whether it preserves order, and how much data it needs before emitting results. This article presents operator categories, state models, conditional composition rules, differences between bounded and unbounded streams, and how to test and optimize pipelines without altering semantics.

## 1. Model of a Stream and an Operator

A stream can be viewed as a sequence of elements:

\[
S = (x_1, x_2, x_3, \ldots)
\]

A stream-transforming operator has the conceptual form:

\[
T : Stream<A> \rightarrow Stream<B>
\]

For example, the `map` operator takes a function from `A` to `B` and applies it to each element:

\[
map(f)(S) = (f(x_1), f(x_2), f(x_3), \ldots)
\]

The `filter` operator takes a predicate and keeps elements satisfying the condition:

\[
filter(p)(S) = (x_i \mid p(x_i) = true)
\]

This is a logical model. A real engine may process in batches, event by event, by partition, or in parallel; it may defer execution until a terminal operation is called or sufficient data arrives in a window.

### 1.1. Bounded and unbounded streams

- **Bounded stream:** has a defined endpoint, such as an in-memory list or a finite file read to completion.
- **Unbounded stream:** continues emitting data, such as sensors, logs, transaction events, or message queues.

An operation like sorting the entire stream needs to know all elements, making it suitable for bounded streams or bounded windows. An operation like `map` can process each element as soon as it arrives and generally suits unbounded streams.

### 1.2. Operators do not necessarily emit one element per input

`map` typically produces one output per input. `filter` may produce fewer outputs. `flatMap` may produce zero, one, or many outputs per element. `aggregate` may consume many inputs and emit only one result.

Therefore, when combining operators, do not assume element counts are preserved.

## 2. Classifying Operators by Role

A pipeline can be divided into groups:

| Group | Common operators | Purpose |
|---|---|---|
| Source | `from`, `read`, `subscribe` | Create a stream from a collection, file, broker, or API |
| Transform | `map`, `flatMap`, `cast` | Change the shape or count of elements |
| Selection | `filter`, `takeWhile`, `dropWhile` | Select elements based on conditions |
| Combination | `concat`, `merge`, `zip`, `join` | Combine multiple streams |
| Sorting & deduplication | `sorted`, `distinct` | Establish order or remove duplicate elements |
| Aggregation | `count`, `sum`, `reduce`, `collect` | Fold multiple elements into a result |
| Time-based | `window`, `debounce`, `timeout` | Group or control events over time |
| Sink | `collect`, `write`, `publish`, `subscribe` | Observe or write results |

Exact names and semantics depend on the API. For example, Java Stream provides `sorted` and `distinct`, whereas a distributed stream engine may provide windows, watermarks, checkpoints, and state stores.

## 3. Stateless and Stateful Operators

An important distinction is whether an operator needs to remember data from prior processing steps.

### 3.1. Stateless operators

A stateless operator processes each element based solely on that element and fixed context. It does not need to retain a history of earlier elements.

Example:

~~~java
events.stream()
        .map(Event::amount)
        .filter(amount -> amount.signum() > 0)
        .toList();
~~~

Each event is mapped to its amount; each amount is checked independently. If the mapping function and predicate are pure, the engine can process elements individually, batch them, or execute them in parallel within the limits of the API.

### 3.2. Stateful operators

A stateful operator needs to retain information across multiple elements or across a time interval.

Examples:

- `distinct` stores the set of seen values;
- running sum stores the current total;
- `count` stores the number of received elements;
- `groupBy` stores per-key state;
- `window` stores elements or aggregates for open windows;
- a join between two streams stores data waiting for the other side.

Stateful operators increase memory overhead and may require expiration, checkpointing, or recovery mechanisms.

### 3.3. An operator can both receive data and update state

A per-customer counter may receive an event, update that customer's counter, and emit the new count:

~~~text
keyBy(customerId)
  -> update count for customer
  -> emit customerId and count
~~~

The result for the current event depends on previous events with the same key. That is the operator's intermediate state.

## 4. Intermediate State of an Operator

We can describe a stateful operator as:

\[
(input, state) \rightarrow (output, newState)
\]

Example of running sum:

\[
(x, s) \rightarrow (s+x, s+x)
\]

Where `s` is the sum before receiving element `x`. The operator emits the new total and stores the new total as state for the next step.

### 4.1. State must have a clear meaning

For every piece of state, document:

- what the state represents;
- when it is created;
- which events update it;
- when it is deleted;
- where it can be recovered from;
- whether it has a size limit.

Without knowing when state terminates, a pipeline can grow memory without bound.

### 4.2. Keyed state

A global aggregate maintains one state for the entire stream. A keyed aggregate maintains multiple states:

~~~text
customer-A -> count = 12
customer-B -> count = 4
customer-C -> count = 27
~~~

The number of keys can grow over time. Consider TTL, eviction, or rules to close keys when no further relevant data is expected.

### 4.3. State does not have to be a copy of every event

A window can retain all events or retain only an accumulator such as `count`, `sum`, `min`, and `max`. If an aggregation can be updated incrementally, storing an accumulator usually saves memory. If individual events need to be queried again or late events handled, keeping raw data may be necessary.

## 5. `map`: Transforming Each Element

`map` applies a function to every element:

~~~java
List<BigDecimal> amounts = events.stream()
        .map(Event::amount)
        .toList();
~~~

### 5.1. Composition condition for `map`

If `f` transforms `A` to `B` and `g` transforms `B` to `C`, we can chain:

\[
map(g)(map(f)(S))
\]

and it is equivalent to:

\[
map(g \circ f)(S)
\]

Specifically, a pipeline:

~~~java
stream.map(f).map(g)
~~~

can be replaced by:

~~~java
stream.map(x -> g.apply(f.apply(x)))
~~~

The element-wise results are equivalent if both `f` and `g` are deterministic on the input domain, have no observable side effects, and do not alter ordering or exception handling.

### 5.2. `map` can change the data type

~~~java
Stream<Event> events = ...;
Stream<Money> totals = events.map(Event::amount);
~~~

The output type of the preceding step must match the input type of the following step. Explicit types help catch mismatches at compile time.

### 5.3. Do not hide I/O inside `map`

If `map` calls a remote service to look up each element, it is no longer a pure transformation. You then need to account for concurrency limits, timeouts, retries, caching, and error handling. Express I/O as an explicit effect step so pipeline semantics remain easy to reason about.

## 6. `filter`: Selecting Elements by Predicate

`filter` retains elements satisfying a predicate:

~~~java
events.stream()
        .filter(event -> event.amount().signum() > 0)
        .filter(event -> event.status() == Status.CONFIRMED)
        .toList();
~~~

### 6.1. Two pure filters can be combined

For pure predicates `p` and `q`:

\[
filter(q)(filter(p)(S)) = filter(x \rightarrow p(x) \land q(x))(S)
\]

The final set of elements is identical if both predicates evaluate against the same snapshot and have no side effects. The ordering of `p` and `q` can affect cost, because a cheaper or more selective predicate can eliminate many elements earlier.

### 6.2. Short-circuiting and errors

When combining predicates with `AND`, the right-hand side might not be invoked if the left-hand side is false. If a predicate has side effects or throws exceptions, reordering can change observable behavior.

### 6.3. `filter` is not full validation

`filter` drops elements that fail the condition. If you need to report why each element was rejected, use a classification step returning accepted and rejected outcomes, or collect diagnostics separately.

## 7. `flatMap`: Expanding One Element into Many

`flatMap` maps each element to a substream and concatenates the substreams:

~~~java
orders.stream()
        .flatMap(order -> order.items().stream())
        .toList();
~~~

An order has multiple items; `flatMap` creates a flat stream containing all items across all orders.

### 7.1. `map` vs. `flatMap`

`map` would produce `Stream<List<Item>>` if the function returns a list. `flatMap` flattens it into `Stream<Item>`.

### 7.2. Composing `flatMap`

For functions returning streams, `flatMap` can chain nested pipelines without creating multi-level nested streams. Composition laws hold only when mapping functions have deterministic semantics and opening/closing of substreams is properly managed.

### 7.3. Substream ordering

For sequential streams with an encounter order, `flatMap` typically concatenates elements according to source order and each substream's order. With unordered sources or parallel processing, do not assume task completion order.

## 8. `distinct` and `sorted`: Operations Requiring State or Lookahead

### 8.1. `distinct`

`distinct` removes duplicate elements. To know whether an element has appeared before, the operator must remember previous values.

~~~java
events.stream()
        .map(Event::customerId)
        .distinct()
        .toList();
~~~

For bounded streams, the value set can be kept until the end of the pipeline. For unbounded streams with infinitely many distinct customer IDs, state can grow indefinitely without a scope or expiration policy.

### 8.2. `sorted`

`sorted` typically needs to inspect all input data before emitting the first element in global order. Hence, it requires buffering and is unsuitable for sorting an entire unbounded stream.

If you only need the top N, use a dedicated top-N algorithm or operator maintaining a bounded data structure instead of sorting everything. Results still require defining a stable tie-breaker.

### 8.3. Swapping positions can change the result

~~~java
stream.distinct().limit(10)
~~~

differs from:

~~~java
stream.limit(10).distinct()
~~~

The first takes up to the first 10 distinct values; the second examines only the first 10 elements and then deduplicates them. This is a semantic difference, not merely a performance difference.

## 9. `reduce` and `aggregate`

`reduce` combines multiple elements into a single value:

\[
reduce : (S, A) \rightarrow S
\]

Example sum:

~~~java
BigDecimal total = events.stream()
        .map(Event::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

### 9.1. Identity and associativity

For a combining operation ⊕ and identity element `e`:

\[
e \oplus x = x,\quad x \oplus e = x
\]

If the combining operation is associative:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

the engine can split data into partitions, compute partial results, and combine them without changing semantics.

### 9.2. Parallel reduction

Parallel reduction is safe only when the accumulator/combiner obeys the API's contract. Subtraction is not associative, so regrouping can yield different results:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

Do not use parallel `reduce` with an arbitrary combiner merely because the code compiles.

### 9.3. Mutable reduction and collectors

When accumulating into a mutable collection, Java Stream typically uses `collect` with a `Collector` instead of `reduce`. A `Collector` specifies a supplier, accumulator, combiner, and finisher; these components must satisfy the rules for parallel `collect` to be safe.

## 10. Windows: Creating Bounded Scopes on Unbounded Streams

Windows split a stream into groups of elements by time or count. This turns an unbounded stream into bounded aggregation units.

### 10.1. Tumbling window

Tumbling windows have fixed duration and do not overlap:

~~~text
|------ W1 ------|------ W2 ------|------ W3 ------|
0               5               10              15 minutes
~~~

For example, computing revenue every 5 minutes. Each event belongs to one window based on the chosen timestamp.

### 10.2. Sliding window

Sliding windows have a separate size and slide step, so windows can overlap:

~~~text
|------ W1 ------|
       |------ W2 ------|
              |------ W3 ------|
~~~

For example, total revenue over the last 10 minutes, updated every minute. A single event can belong to multiple windows.

### 10.3. Session window

Session windows group consecutive activity for a key. A sufficiently long quiet gap ends the session. If a new event arrives within the allowed gap, the window can be extended or merged with a previous session.

### 10.4. Windows are stateful

The engine must retain state for open windows, decide when to close them, emit results, and clean up state. With overlapping windows, a single event can enter multiple states.

## 11. Event Time and Processing Time in Temporal Operators

An event typically has at least two timestamps:

- **Event time:** when the event actually occurred per the data timestamp.
- **Processing time:** when the system processes the event.

The two timestamps can differ due to slow networks, queue backlogs, retries, or devices sending buffered data late.

### 11.1. Clock choice affects window semantics

With processing-time windows, events are grouped by when the system receives/processes them. With event-time windows, events are grouped by when the event occurred. The same event can land in different windows depending on the clock.

### 11.2. Watermarks

A watermark is a progress signal indicating the engine believes most event times prior to a threshold have arrived. It lets the engine decide when to close event-time windows, even though very late events may still appear afterward.

A watermark is a progress estimate, not absolute proof that no older events remain.

### 11.3. Late events

Events arriving after a window has already emitted results can be:

- ignored;
- sent to a side output;
- used to update emitted results if corrections are permitted;
- processed within an allowed lateness interval.

This policy is part of the pipeline semantics and must be explicitly documented.

## 12. Keyed Streams and Partitions

`keyBy` or `groupByKey` partitions a stream by key:

~~~text
Event(customer=A) -> partition A
Event(customer=B) -> partition B
Event(customer=A) -> partition A
~~~

Events with the same key are typically processed against the same state to update counts, balances, or business state.

### 12.1. Keys determine state scope

If aggregating by customer, state must be partitioned by customer. If keys are unstable or have too many distinct values, the system can accumulate massive state.

### 12.2. Partitioning and ordering

A system may guarantee ordering within a partition or by key, but not necessarily global order across all partitions. If business logic requires per-account ordering, partition by account and verify the broker/engine semantics.

### 12.3. Changing keys

If an event changes an entity's key, old state and new state must be migrated or updated under clear rules. Otherwise, events for the same entity may end up scattered across two separate states.

## 13. Joins Between Streams

Joins combine data from two streams by key or condition. Over unbounded streams, the engine cannot retain every event forever without limits.

Example:

~~~text
OrderCreated(customerId, orderId)
PaymentReceived(customerId, orderId, amount)
  -> join by orderId
  -> OrderWithPayment
~~~

### 13.1. Joins require two-sided state

The engine buffers events waiting for the other side. When a matching event arrives, it produces a result and can delete the consumed state.

### 13.2. Temporal joins

A temporal join may require two events to occur within an allowed time range. Time bounds help limit state and discard stale non-matching candidates.

### 13.3. Handling missing counterpart events

If payment never arrives, the order can remain in waiting state. Timeouts or expiry are needed to emit unmatched results, raise alerts, or clean up state.

## 14. Composing Operators by Data Types

Each operator has input and output types. We can view a pipeline as a chain of functions:

\[
Stream<A> \xrightarrow{T_1} Stream<B>
\xrightarrow{T_2} Stream<C>
\]

Valid composition requires `T1`'s output type to be compatible with `T2`'s input type.

Example:

~~~java
Function<Event, Money> toAmount = Event::amount;
Predicate<Money> positive = amount -> amount.signum() > 0;
Function<Money, BigDecimal> toDecimal = Money::value;
~~~

The stream can be described as:

~~~java
events.stream()
        .map(toAmount)
        .filter(positive)
        .map(toDecimal)
        .toList();
~~~

### 14.1. Types clarify contracts

If a step returns `Result`, `Optional`, `Either`, or `CompletionStage`, the next step must understand that wrapper. You cannot treat `Result<Order, Error>` as `Order` without handling the error branch.

### 14.2. Do not lose error information when composing

A `map` can transform a success value while preserving the error. A `flatMap` can chain a subsequent step that may fail. Choose the right combinator so errors flow intentionally through the pipeline.

## 15. Composition Laws and Conditions of Applicability

Not every transformation can be freely reordered or fused. Useful laws include:

| Law | Condition | Meaning |
|---|---|---|
| `map(g)` after `map(f)` = `map(g ∘ f)` | Pure functions, same error semantics | Two `map` operations can be fused |
| `filter(p)` after `filter(q)` = `filter(p AND q)` | Pure predicates over the same snapshot | Conditions can be combined |
| `flatMap` is associative | Stream-producing functions have stable semantics | Nested pipeline grouping can change |
| Parallel `reduce` | Identity and combiner satisfy the laws | Can be partitioned |
| Moving `filter` before/after `map` | Only when an equivalent predicate is derived | Cannot be swapped arbitrarily |
| Swapping `limit` and `sorted` | Not equivalent in general | Changes the retained element set |
| Swapping `window` and `aggregate` | Depends on window semantics | Can alter aggregation scope |

### 15.1. Fusing `map`

~~~java
stream.map(f).map(g)
~~~

can be fused into:

~~~java
stream.map(x -> g.apply(f.apply(x)))
~~~

This can reduce intermediate layers or help the compiler optimize. However, if `f` or `g` has side effects, fusion can change invocation timing or frequency.

### 15.2. Fusing `filter`

~~~java
stream.filter(p).filter(q)
~~~

can be expressed as:

~~~java
stream.filter(x -> p.test(x) && q.test(x))
~~~

The logical result is equivalent for pure predicates. Short-circuiting still holds: `q` is invoked only when `p` is true.

### 15.3. `map` and `filter` do not automatically commute

~~~java
stream.map(f).filter(q)
~~~

filters on the transformed value. Reordering to `filter` before `map` requires a predicate `p` on the input type such that:

\[
p(x) = q(f(x))
\]

If no equivalent predicate exists, swapping order alters the result.

## 16. Composition Can Alter Buffering and Latency

Two pipelines equivalent in final output can differ in how much data they must retain before emitting results.

Example:

~~~java
stream.filter(p).map(f)
~~~

can typically process element-by-element and emit early. However:

~~~java
stream.sorted().filter(p)
~~~

must buffer to sort before emitting results.

### 16.1. Streaming operators vs. blocking operators

- **Streaming operators:** can emit output upon receiving local input, such as `map` or `filter`.
- **Blocking operators:** must wait for more data, such as full `sorted` or certain aggregates waiting for windows to close.

### 16.2. Pipeline latency

Output latency depends on the slowest operator, buffering, window duration, watermarks, backpressure, and downstream dependencies. When early results are needed, check which operator is forcing the pipeline to wait.

### 16.3. Materialization boundaries

Some engines create state or runtime resources upon subscription/execution. Placing boundaries between pipelines can affect subscription sharing, caching, and backpressure. Understand the library's semantics rather than assuming every operator is a pure transformation over a collection.

## 17. Backpressure and Consumption Rate

In reactive systems, producers can emit faster than consumers process. Backpressure is the mechanism regulating how much data is requested or sent downstream.

Strategies can include:

- consumer requesting a specific number of elements;
- bounded buffers;
- dropping elements by policy;
- retaining only the latest element;
- slowing down the producer if the source supports it;
- spilling overflow to storage.

### 17.1. Unbounded buffers are a risk

If a producer continuously outpaces a consumer, the queue grows steadily and can exhaust memory. A logically correct pipeline can still fail due to uncontrolled rates.

### 17.2. Dropping also alters semantics

If events are dropped, downstream aggregates or results can be wrong. Dropping is only appropriate when business logic tolerates data loss, such as certain telemetry reporting latest state.

### 17.3. Backpressure is not retry

Backpressure adjusts rate. Retry handles a failed execution. The two mechanisms solve different problems and may both be necessary.

## 18. State Lifecycle: TTL, Checkpoints, and Recovery

Stateful operators must manage state lifecycle.

### 18.1. TTL and eviction

TTL specifies that state expires after a period or when untouched. Eviction removes state by policy when memory must be bounded. If evicted too early, late-arriving events may no longer have sufficient state to be processed accurately.

### 18.2. Checkpoints

Checkpoints save state snapshots and source progress positions. When a worker fails, the engine can restore from a checkpoint and continue.

### 18.3. Replay

Some sources allow re-reading events from saved offsets. Replay enables recovery but can cause events to be reprocessed. Operators and sinks need appropriate semantics to avoid unintended duplicate writes.

### 18.4. Exactly-once is a whole-pipeline property

State checkpointing alone does not guarantee exactly-once external side effects. Source, engine, state store, and sink must coordinate via transactions, idempotency keys, two-phase commit, or equivalent mechanisms. Exact terminology and guarantees depend on the specific platform.

## 19. Side Effects and Terminal Operations

A declarative pipeline usually only describes transformations until a terminal operation or subscription starts execution.

Java Stream example:

~~~java
Stream<Event> pipeline = events.stream()
        .filter(Event::isValid)
        .map(Event::normalize);

List<Event> result = pipeline.toList();
~~~

Intermediate operations like `filter` and `map` are typically lazy. Terminal operations like `toList` trigger traversal.

### 19.1. Do not use `peek` for business logic

`peek` is primarily useful for observation/debugging. Do not put database writes, email sending, or business state mutations in `peek` because invocation counts can depend on the terminal operation, short-circuiting, or optimizations.

### 19.2. Terminal operations consume a Java Stream

Once a terminal operation has consumed a stream, do not reuse the same stream object. If you need to run again, create a new stream from the source or materialize data appropriately.

### 19.3. Effects belong in explicit positions

Writing results, publishing messages, or calling APIs should be explicit effect steps with retry, timeout, idempotency, and error-handling policies. Do not hide side effects inside `map`/`filter`.

## 20. Integrated Example: Computing Customer Revenue

Suppose a source emits `OrderPaid`:

~~~java
record OrderPaid(
        String orderId,
        String customerId,
        BigDecimal amount,
        Instant occurredAt) {
}
~~~

Goal: compute each customer's total revenue in each 5-minute event-time window.

Conceptual pipeline:

~~~text
OrderPaid events
  -> validate required fields
  -> key by customerId
  -> assign event-time timestamp
  -> tumbling window of 5 minutes
  -> sum amount per customer and window
  -> emit RevenueSummary
~~~

### 20.1. Stateless transformations

Validating structure, normalizing customer IDs, and converting amounts to `Money` can process each event independently if context is fixed.

### 20.2. Stateful operations

Windowing and summing retain state by customer and window. When the watermark passes the window end, the engine can emit `RevenueSummary` and clean up state according to allowed lateness.

### 20.3. Late events

If an `OrderPaid` has an `occurredAt` falling in the 10:00–10:05 window but arrives after the window has emitted, the pipeline needs a late-event policy. For example, updating the summary within 2 minutes of allowed lateness and emitting a correction, or routing the event to a side output.

### 20.4. Output contract

~~~json
{
  "customer_id": "C-1024",
  "window_start": "2026-12-09T10:00:00Z",
  "window_end": "2026-12-09T10:05:00Z",
  "revenue": "450000.00",
  "currency": "VND"
}
~~~

Outputs should carry clear window identifiers and time semantics so consumers know what interval the summary represents.

## 21. Testing Operators and Pipelines

Testing individual operators and composition properties catches bugs early.

### 21.1. Unit tests for operators

- `map` produces the right values;
- `filter` retains the right elements;
- `flatMap` flattens in the right order;
- `distinct` deduplicates per defined equality;
- `aggregate` uses the right identity and combiner;
- `window` assigns events to the right windows.

### 21.2. Property tests for composition

For pure functions:

- `map(f).map(g)` is equivalent to `map(g compose f)`;
- `filter(p).filter(q)` is equivalent to `filter(p AND q)`;
- sequential and parallel `reduce` yield the same result if the combiner obeys the laws.

Do not apply these laws to functions with side effects or mutable data without further analysis.

### 21.3. Time-based tests

Do not use real sleeps if you can inject a clock or use a test scheduler. Test:

- events just before/after window boundaries;
- advancing watermarks;
- late-arriving events;
- allowed lateness;
- session gaps;
- timeouts and state cleanup.

### 21.4. Recovery tests

Simulate restarts from checkpoints, event replay, and sink write failures. Verify state and outputs are neither lost nor duplicated beyond the published semantics.

### 21.5. Backpressure tests

Create a producer faster than the consumer, and verify bounded buffers and overflow policies behave as designed.

## 22. Optimizing Pipelines Without Changing Results

An engine can optimize a pipeline by:

- fusing consecutive `map` steps;
- combining `filter` predicates;
- pushing filters close to the source (predicate pushdown);
- projecting only required fields (projection pushdown);
- partitioning aggregates and merging;
- executing independent branches in parallel;
- selecting smaller state representations.

### 22.1. Predicate pushdown

If the source supports queries, filters can be pushed down to the database or broker to reduce network traffic. Do this only when source semantics match the DSL predicates, especially regarding `NULL`, numeric types, collation, and time zones.

### 22.2. Projection pushdown

If a pipeline only needs `amount` and `customerId`, avoid reading large payloads containing many other fields. Projection reduces I/O and memory.

### 22.3. Conditional reordering

Two pure filters can be reordered so the cheaper or more selective predicate runs first. Never reorder across a stateful or effectful operator without proving equivalence.

### 22.4. Fusion

An engine can fuse multiple transformations into a single traversal to reduce intermediate objects. Fusion is safe only when preserving order, error behavior, short-circuiting, and side effects per pipeline semantics.

## 23. Common Design Mistakes

- **Treating every operator as stateless:** `distinct`, `aggregate`, `window`, and `join` require state.
- **Not bounding per-key state:** growing key counts cause continuous memory growth.
- **Sorting an entire unbounded stream:** the operator can never complete.
- **Swapping `limit` and `distinct`:** changes the output element set.
- **Swapping `filter` across `map` arbitrarily:** the predicate may inspect different types or semantics.
- **Reducing with non-associative operations:** parallel execution gives different results.
- **Using side effects in `map`/`filter`/`peek`:** call frequency and timing are unstable.
- **Confusing event time with processing time:** events are placed in wrong business windows.
- **Treating watermarks as absolute guarantees:** older events can still arrive after the watermark.
- **Omitting TTL or cleanup:** state is never released.
- **Using unbounded buffers:** fast producers exhaust memory.
- **Dropping events without business evaluation:** aggregates miss data.
- **Assuming global ordering:** partitions may only guarantee per-key ordering.
- **Assuming checkpoints alone ensure exactly-once:** sinks and external side effects must also coordinate.
- **Using sleep in time-based tests:** tests become slow and flaky.

## 24. Pipeline Design Process

When building a pipeline, follow these steps:

1. Identify the source, event types, and whether the stream is bounded or unbounded.
2. Document the input/output types of each operator.
3. Classify operators as stateless or stateful.
4. For stateful operators, specify keys, state schema, TTL, and cleanup.
5. Choose event time or processing time for temporal operations.
6. Define windows, watermarks, and late-event policies.
7. Identify which operators require buffering or blocking.
8. Place side effects at explicit sinks or effect boundaries.
9. Verify composition laws before fusing or reordering.
10. Design backpressure, checkpoints, replay, and idempotency.
11. Test operators, composition properties, time semantics, and recovery.
12. Optimize only when output semantics are proven unchanged.

~~~mermaid
flowchart TD
    A["Stream source and event schema"] --> B["Stateless transforms"]
    B --> C["Key / partition"]
    C --> D["Stateful operator"]
    D --> E["Window and time policy"]
    E --> F["Aggregate / join"]
    F --> G["Validated output"]
    G --> H["Effectful sink"]
    D -. "checkpoint / TTL" .-> I["State lifecycle"]
    E -. "watermark / lateness" .-> J["Time semantics"]
    H -. "retry / idempotency" .-> K["Delivery semantics"]
~~~

## 25. Self-Check Exercises

### Exercise 1: Classify operators

Classify `map`, `filter`, `distinct`, `sorted`, `reduce`, and `window` as stateless or stateful. Explain what state each operator must retain.

### Exercise 2: `map` law

For `stream.map(f).map(g)`, state the conditions under which they can be fused into a single `map`. What changes if `f` writes business logs?

### Exercise 3: `filter` and `map`

Given a `map`-then-`filter` pipeline, determine the equivalent predicate on the input to swap the order without changing the element set.

### Exercise 4: Parallel `reduce`

Why can addition use parallel reduction while subtraction cannot be used arbitrarily? Explain the roles of identity and associativity.

### Exercise 5: Windows

Compare tumbling, sliding, and session windows. Choose suitable types for computing 5-minute revenue and user session activity.

### Exercise 6: Event time

An event occurs at 10:02 but arrives at the system at 10:09. Analyze the results under event time vs. processing time; describe a late-event policy.

### Exercise 7: State lifecycle

Design TTL and cleanup for state counting orders per customer. What happens if TTL is shorter than how late events can arrive?

### Exercise 8: Backpressure and recovery

A producer is five times faster than the consumer. Propose a buffer/backpressure policy and a way to ensure the sink does not write duplicates when replaying after a checkpoint.

## 26. Key Takeaways

Stream operators describe transformations, filters, combinations, and aggregations over data arriving over time. `map`, `filter`, and many element-wise transformations can be stateless; `distinct`, `reduce`, `group`, `window`, and `join` usually require intermediate state. State must have a clear scope, key, lifecycle, and recovery policy.

Operators can only be composed or reordered when data types and semantics are compatible. Laws like `map` fusion, `filter` combination, and parallel `reduce` require conditions on purity, identity, associativity, and side effects. For unbounded streams, windows, event time, watermarks, late events, backpressure, TTL, and checkpoints are integral parts of pipeline semantics. Optimization is safe only when it preserves the results, errors, and side effects observable by consumers.
