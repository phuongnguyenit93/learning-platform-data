# Push, Pull, and Demand Propagation Between Steps

A declarative program describes results, transformations, or a desired state. At runtime, the engine must turn that description into a concrete sequence of activities across components: a data source produces elements, intermediate steps filter or transform them, and a final step consumes the results. A key question of the execution model is **which side decides when the next step runs and when data moves forward**.

Three common patterns exist:

- **Push:** the data-producing step proactively sends elements to the receiving step.
- **Pull:** the consuming step asks the preceding step to supply an element when needed.
- **Hybrid:** data flows downstream, while demand signals or processing credits can travel upstream; the system coordinates in both directions to regulate speed.

These patterns appear in SQL engines, Java Streams, event-processing systems, Reactive Streams, data pipelines, and workflow DSLs. They do not alter the declarative meaning of the program, yet they directly affect latency, throughput, memory usage, load control, processing order, and error handling.

## 1. Distinguishing Data Flow from Control Flow

In a pipeline, data usually moves from a source through transformation steps to a consumer. We call this direction **upstream to downstream**:

```text
Data source -> Filter -> Transform -> Aggregate -> Consumer
```

Control flow answers which step is permitted or requested to run. In a pull model, request signals typically travel from downstream back upstream. In a simple push model, the source can emit data on its own without waiting for a per-element request. In a hybrid model, demand, credit, or readiness signals propagate backward to regulate the source.

Therefore, do not equate "data direction" with "control direction." Data can flow forward while requests flow backward. This is the foundation of backpressure in stream-processing systems.

## 2. Push Model

In the push model, the producer proactively emits data whenever new data arrives or its turn to process comes. The consumer registers to receive data and provides a handler, callback, or listener. When the producer emits an element, it invokes the consumer or places the element into a queue for later processing.

```text
Producer --item--> Stage A --item--> Stage B --item--> Consumer
```

For example, an order-event service can emit a notification whenever an order is paid. Subscribers listen for events and update metrics, send notifications, or record history. The producer does not need to know what logic each subscriber executes.

### Characteristics

- The producer decides when to emit data.
- The consumer reacts when data arrives, usually via callbacks, listeners, or handlers.
- Components can operate decoupled in time if a queue or broker sits between them.
- Data can be emitted continuously without the consumer polling item by item.

Push fits naturally occurring events such as state changes, device alerts, broker messages, or sensor readings. Consumers can receive updates immediately when events happen, reducing detection latency.

### Risks When Producer Outpaces Consumer

Suppose a source emits 10,000 events per second while the consumer can process only 2,000 events per second. If the system keeps accepting every event into an unbounded queue, queued data grows continuously. Memory can run out, latency climbs, and stale events are processed too late to remain valuable.

Common mitigations include:

- Using bounded queues with an explicit policy when full.
- Slowing down or pausing the producer if the protocol supports it.
- Dropping events under an explicit policy, such as keeping only the latest value per key.
- Batching multiple events together to reduce per-item overhead.
- Scaling consumers or partitioning data when work can run in parallel.

Each choice has different semantics. Dropping events may be acceptable for continuous status telemetry, yet usually unacceptable for financial transactions or business commands requiring complete processing. Scaling consumers also cannot solve every case if a final downstream step remains the bottleneck.

## 3. Pull Model

In the pull model, the consumer proactively requests the next element when ready to process it. The producer generates or returns data only in response to that request. A request may ask for one element, a batch, or a page of data.

```text
Consumer --next()--> Stage B --next()--> Stage A --next()--> Source
Consumer <--item----- Stage B <--item----- Stage A <--item----- Source
```

Here, requests flow backward from consumer to source; items return forward. The consumer can stop requesting once it has enough data, encounters an error, or cancels.

### Characteristics

- The consumer controls the request rate.
- The producer typically generates elements only on demand, avoiding unneeded computation or loading.
- Pressure from the consumer propagates backward through preceding steps.
- Sequential implementations generally make it easy to bound the number of in-flight items.

Pull fits cases where the consumer knows how much data it needs, such as reading a file line by line, iterating with an iterator, paginating queries, or taking only a slice of results.

### Iterator Example

An iterator typically provides two basic operations: checking whether more elements exist and fetching the next element. The consumer drives the loop:

```java
Iterator<Order> iterator = orders.iterator();

while (iterator.hasNext()) {
    Order order = iterator.next();
    process(order);
}
```

The consumer calls `hasNext()` and `next()` when ready. If `process` is slow, the loop does not request the next element until the current one finishes. This is a simple pull model, easy to reason about and keeping active in-flight data small.

However, pull does not automatically guarantee good performance. A remote data source might incur many network round-trips for single-item pulls; repeatedly checking an empty source causes polling overhead; and a slow consumer can stall the entire pipeline. Choose appropriate batch sizes, wait mechanisms, and source access patterns.

## 4. Propagating Requests Through Multiple Steps

A pipeline usually consists of multiple chained steps. When the final step requests data, that request can propagate backward through intermediate steps to the source. Each step only requests enough data to produce its next output.

Pipeline example:

```text
Orders -> Filter(PAID) -> Map(to summary) -> Take(20) -> Client
```

The client needs at most 20 summaries. `Take(20)` asks upstream steps for elements until 20 matching items arrive. `Filter` may have to read more than 20 input orders because some orders are not `PAID`. Once enough results are collected, the final step can stop requesting and cancel or close the source.

This illustrates that input items read do not necessarily equal output items produced. A filter may discard many elements; a flat-map may emit multiple outputs from one input; an aggregate may need to read the entire source before emitting its first result.

### Pull and Push Pipelines

```mermaid
flowchart TD
    C[Consumer] -->|next / demand| B[Take 20]
    B -->|next| M[Map]
    M -->|next| F[Filter PAID]
    F -->|next| S[Source]
    S -->|item| F
    F -->|accepted item| M
    M -->|mapped item| B
    B -->|result| C
```

The diagram illustrates a pull pipeline: the consumer initiates the request; each operator requests data upstream; results flow downstream. A push engine can perform the same transformations by having the source emit elements and invoke downstream operators in turn. Both approaches yield the same logical result, yet their load characteristics and coordination differ.

## 5. Examples in SQL Engines

SQL is a declarative language: the query describes the result set, while the database engine selects a physical plan. One traditional execution organization is the iterator model, often called Volcano-style execution.

In the iterator model, each physical operator exposes an interface akin to `open()`, `next()`, and `close()`:

- `open()` initializes the operator and its child inputs.
- `next()` returns the next row or signals end of data.
- `close()` releases resources.

A parent operator calls `next()` on a child operator when it needs the next row. For example, `Limit` pulls rows from `Sort`, `Sort` pulls rows from `Scan`, and rows travel back up the operator tree. With `LIMIT 10` and a plan that does not need to sort all data, the engine can stop reading the source once enough rows are gathered.

Example query:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
LIMIT 10;
```

The planner may select a plan where the limit operator pulls from a filter and table access operator. Without an ordering clause, the engine does not guarantee which 10 matching rows are picked. `LIMIT` bounds returned row count, while physical access is decided by the engine.

### When an Operator Needs All Data

Not every operator can emit output after receiving one row. `Sort` typically must collect input rows and sort them before knowing which row comes first. `Hash Aggregate` may need to read the entire input to finalize groups. Such operators are commonly called blocking operators.

Conversely, filters, projections, or certain joins can process row by row and stream outputs incrementally depending on the algorithm and plan. The difference between pipelined operators and blocking operators directly affects time to first row, memory usage, and early termination.

### Push-Based and Vectorized Execution

Some engines use a push model where child operators push rows or batches up to parent operators. Some use vectorized execution: instead of calling `next()` per row, an operator processes a batch of many rows at once. Batch processing reduces function-call overhead and uses CPU caches more effectively.

In practice, engines can combine multiple strategies. Therefore, you cannot deduce the physical execution model solely from SQL syntax. Check engine documentation, execution plans, and runtime metrics to see how a specific query executes.

## 6. Java Stream: Lazy Pipelines and Traversal Timing

Java Stream lets you express transformations declaratively:

```java
List<String> names = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(Order::customerName)
    .distinct()
    .limit(20)
    .toList();
```

Intermediate operations such as `filter`, `map`, `distinct`, and `limit` form a pipeline. They typically do not traverse data when invoked. A terminal operation such as `toList()` triggers traversal.

In a sequential stream, the source is usually traversed via a `Spliterator`; elements flow through the pipeline stages when the terminal operation demands them. You can think of the terminal consumer as driving data retrieval from the source while stages apply transformations per element. This lazy model avoids allocating intermediate collections per step.

`limit(20)` can stop traversal as soon as 20 output elements are produced, even if the source holds many more elements. If `filter` rejects many elements, traversal continues until 20 matching elements are found or the source is exhausted.

### Parallel Streams

With `parallelStream()`, the runtime can split the source into parts and process them across multiple tasks. Splitting usually relies on the `Spliterator`'s ability to partition; parts are processed concurrently and combined. This coordination model differs from a sequential pull loop.

Order-sensitive operations such as `findFirst`, `forEachOrdered`, or certain combiners can constrain parallelism. Operations that do not need to preserve encounter order give the runtime greater freedom. When using parallel streams, ensure transformations do not rely on side effects over shared state and satisfy associativity requirements of the collector or reduction.

## 7. Reactive Streams: Data Flows Downstream, Demand Flows Upstream

In asynchronous processing, a consumer cannot simply call `next()` synchronously and block for results. Reactive Streams defines a protocol enabling a subscriber to tell a publisher how many elements it can receive.

The core roles are:

- `Publisher`: emits data.
- `Subscriber`: receives data.
- `Subscription`: connects both sides, allowing element requests and cancellation.
- `Processor`: both receives and emits data, typically representing an intermediate stage.

A subscriber calls `request(n)` to signal readiness to receive up to `n` elements under the subscription. The publisher emits elements via `onNext`; on completion, it calls `onComplete`; on failure, it calls `onError`. The subscriber can call `cancel()` to stop further delivery.

```java
public void onSubscribe(Subscription subscription) {
    this.subscription = subscription;
    subscription.request(32);
}

public void onNext(Order order) {
    process(order);
    subscription.request(1);
}
```

This code illustrates the demand idea: the subscriber requests an initial batch and requests more as each item finishes processing. A real implementation must handle synchronization, request bounds, errors, and subscription lifecycle according to the Reactive Streams specification.

### Backpressure

Backpressure is the mechanism ensuring emission speed does not exceed the capacity declared by downstream consumers. Under a demand protocol, subscribers can request one item at a time or in batches. The publisher emits only within remaining unfulfilled demand. Throttling signals propagate backward through processors so sources know to slow down or pause.

Backpressure bounds in-flight data inside the pipeline, yet does not solve every problem on its own:

- If the source cannot pause, the system still needs buffering, durable storage, or a drop policy.
- If an operator requires all data, such as sort or aggregate, it can still require large memory.
- If a consumer remains slower than the arrival rate long term, end-to-end latency still grows even when memory is bounded.
- If multiple subscribers share a single source, distribution and throttling policies must be explicitly defined.

Backpressure is a contract about how much data may be forwarded, not a guarantee that the system will always meet a specific latency target.

## 8. Hybrid Models: Batching, Buffering, and Credit

Push and pull are two ends of a design spectrum. Production systems often combine them:

- The consumer signals demand or grants credits.
- The producer pushes data whenever data is available and credits remain.
- Intermediate stages group elements into batches for efficient processing.
- Bounded buffers absorb short-term speed mismatches.
- When a buffer nears capacity, throttling signals propagate back to slow upstream stages.

For example, a log-analytics pipeline might receive events from a broker in batches of 500 records. Workers process each batch, persist results, and commit offsets only after successful storage. If the target store slows down, workers reduce concurrent in-flight batches or pause pulling new batches. This coordinates broker push, batched pull, and ack/credit mechanisms for load control.

### Bounded Buffers and Policies When Full

Bounded buffers make resource limits explicit. When full, the system needs a defined policy:

| Policy | Behavior | Suitable When |
|---|---|---|
| Block or reduce demand | Stop accepting more until space opens | Producer can be throttled and no data may be lost |
| Reject | Refuse new item or batch | Caller can retry or handle errors |
| Drop newest | Discard newly arriving data | New data matters less than queued data |
| Drop oldest | Discard oldest queued data to keep newest | Only latest state matters, such as telemetry |
| Spill to disk | Write queued data to durable/temporary storage | Data must be kept and extra I/O and latency are acceptable |

The policy must match the semantics of the data. No single option suits every pipeline.

## 9. Cancellation, Errors, and Side Effects Between Steps

When a consumer no longer needs data, stopping the pipeline must propagate upstream. In pull, the consumer stops calling `next()` and closes the iterator or source resource if supported. In push, the subscriber cancels the subscription or detaches the listener. In hybrid pipelines, cancel signals travel backward through stages to halt producers, release buffers, and abort pending work.

Errors also require an explicit contract:

- Source errors: unreadable file, lost connection, or unavailable broker.
- Transformation errors: malformed data or exceptions thrown by mapping logic.
- Consumer errors: failure to persist results or downstream service rejection.
- Cancellation or timeout errors: work terminated before completion.

A pipeline may abort entirely on a single item failure, skip bad items under a policy, or route failures to a dead-letter branch. Distinguish retryable errors from data errors that retries cannot fix. If a step produced side effects before failing, retrying can repeat side effects; thus idempotency keys, transactions, or compensation mechanisms are needed.

Do not assume callbacks, operators, or subscribers always execute on the same thread or in registration order. The runtime may use thread pools, event loops, or different schedulers. If side effects depend on order, express that order in the contract and test under concurrent load.

## 10. Choosing a Model by Problem Characteristics

| Need | Typically Suitable Model | Points to Evaluate |
|---|---|---|
| Read data piece by piece on user demand | Pull | Page size, access latency, and resource cleanup |
| React immediately when new events arrive | Push | Emission rate, queueing, and slow-consumer behavior |
| Asynchronous multi-stage stream processing | Hybrid with backpressure | Demand, buffers, cancellation, and error propagation |
| Data queries capable of early termination | Pull or iterator pipeline | Blocking operators, `LIMIT`, and physical plan |
| High-volume batch processing | Batched push/pull | Batch size, memory, throughput, and retries |
| Maintaining desired state | Controller/reconciler combining events or polling | Reconcile frequency, convergence latency, retries, and idempotency |

When choosing a model, answer these questions:

1. Who knows best when data is needed: producer or consumer?
2. Can the producer pause or slow down when downstream is overloaded?
3. What is the maximum number of in-flight items and where do buffers live?
4. Does the pipeline contain steps that must read all data before emitting output?
5. Can the source stop early once the first sufficient results are found?
6. How are cancellation and errors propagated across stages?
7. Is processing order part of the business requirement?
8. Could retries duplicate side effects or lose data?

## 11. Testing and Observing the Execution Model

Testing a declarative pipeline must verify both results and data-exchange behavior. Useful checks include:

- Measure time from input availability to first output (time to first result).
- Measure throughput, percentile latency, and queued item counts in each buffer.
- Simulate a producer faster than the consumer to confirm backpressure or buffer policies work.
- Cancel the pipeline mid-way and verify sources, connections, threads, and resources are released.
- Inject errors in a stage to verify error propagation, retries, and duplicated side effects.
- Test memory bounds with large inputs and blocking operators.
- Run under varying concurrency levels to expose race conditions or hidden order dependencies.

Metrics should be attached per stage to pinpoint bottlenecks. Measuring only total elapsed time obscures whether source reads are slow, transformations are CPU-bound, buffers are congested, or consumers cannot keep up with writes. Traces can link items or batches across stages; logs should carry correlation IDs to trace individual executions.

## Conclusion

Push lets the producer drive emission; pull lets the consumer drive requests; hybrid pairs downstream data flow with upstream demand, credit, or throttling signals. The right mechanism depends on who controls pace, whether the source can stop, memory bounds, latency targets, and side-effect semantics. Understanding how steps exchange data and requests enables building declarative pipelines that are operable, testable, and resource-bounded.
