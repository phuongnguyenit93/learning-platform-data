# Starting from a Small Verifiable Design

Selecting an execution model for a dataflow system should not begin with the question “which framework should we use?”. The first question is **how does data traverse the graph, what are the load characteristics, and what must the system guarantee when slowdowns, failures, or restarts occur?** A finite batch pipeline, an asynchronous task chain, and a continuous stream with backpressure have different requirements. Picking an overly simple model can fail under load; picking an overly complex model inflates operational costs before there is evidence the system needs it.

The safe approach is to start with the smallest graph that accurately models business logic, define contracts for each node and edge, and verify with data and measurements. Only when a concrete limitation appears—such as independent I/O needing concurrency, a continuous source needing backpressure, or state needing multi-worker recovery—should you introduce the corresponding mechanism.

This lesson belongs to the **Model Selection** chapter of the `DATAFLOW_PROGRAMMING` module. It provides a process for choosing among sequential processing, `CompletableFuture`, `Flow`/Reactive Streams, and distributed runtimes; how to determine workloads, latency, ordering, state, delivery guarantees, and resource budgets; and how to build a small graph, write contracts, set acceptance criteria, and scale based on evidence. Java 17 examples use an order-processing pipeline to compare three execution approaches and illustrate when each fits.

## 1. Starting from Data and Business Requirements

A dataflow graph represents processing nodes and dependencies between them. A node receives inputs, performs a transformation or side effect, and emits outputs. Edges determine where data is sent and the transfer mechanism between two nodes.

Before picking an execution model, describe the workload with answerable questions:

| Attribute | Questions to Specify | Impact on Selection |
| --- | --- | --- |
| Source lifecycle | Is the source finite or continuous? Is there a clear end-of-source? | Batch loop, async tasks, or stream subscription |
| Arrival rate | How many items/second? Are there bursts? | Capacity, concurrency, and backpressure |
| Payload | Average, P95/P99 size, and variance? | Memory budgets and byte-bounded queues |
| Processing | CPU-bound, I/O-bound, or mixed? | Threading and executors |
| Latency | Target P50/P95/P99? | Queueing and concurrency levels |
| Ordering | Required across the whole graph, per key, or not required? | Sequential, partitioned, or parallel workers |
| State | Do nodes retain state by key/window? | State stores, TTLs, checkpoints |
| Fan-out/fan-in | How many outputs per input? Must multiple branches be awaited? | Buffers, join semantics, and critical paths |
| Failures | Are retries, replay, DLQs, or idempotency needed? | Delivery guarantees and recovery |
| Deployment | Is one process enough? Is horizontal or multi-region scaling required? | In-process or distributed runtime |

Do not replace these facts with vague statements like “needs high performance”. Record initial estimates or ranges, then verify with representative benchmarks.

### 1.1. Distinguishing Three Workload Types

**Finite Computation**

Example: reading a list of files, validating a batch, generating a report, and terminating. Inputs are bounded with a clear completion point. A sequential loop is usually a strong baseline; `CompletableFuture` helps when multiple independent I/O calls exist.

**Continuous Stream**

Example: receiving messages from a broker or events from devices. The source may go quiet and later resume emitting data. You must distinguish no-data from completion, and manage demand, buffers, and shutdown. `Flow`/Reactive Streams fits when contracts require propagating backpressure across stages.

**Distributed Stateful Processing**

Example: aggregating by key across partitions, handling event-time windows, recovering state after worker failures, or scaling horizontally. A single process may fall short; a distributed runtime offering checkpoints, partitioning, state management, and recovery becomes valuable.

### 1.2. A Small Yet Clear Requirement

Example order-processing pipeline:
- Receive `OrderEvent`.
- Validate `orderId`, `customerId`, and amount.
- Normalize data.
- Look up customer information.
- Build `EnrichedOrder`.
- Write results to a sink.

Initially, there are no requirements for windows, event-time joins, cross-cluster replay, or millions of events per second. Thus, the first graph only needs a straight processing path to verify business logic and per-step costs.

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> E["Enrich customer"]
    E --> K["Order sink"]
~~~

Do not add brokers, distributed schedulers, state stores, or multiple workers before specific requirements demand them.

## 2. Selecting an Execution Model Based on the Nature of Work

The models below are not mutually exclusive. A graph can use sequential processing for validation, `CompletableFuture` for finite I/O, and `Flow` at a boundary receiving a continuous stream.

| Model | Suitable When | Benefits | Costs / Pitfalls |
| --- | --- | --- | --- |
| Sequential / synchronous | Small batches, simple logic, sufficient throughput | Easy to read, debug, and test; clear ordering | One slow operation blocks subsequent ones |
| `CompletableFuture` | Finite tasks with async dependencies or independent I/O | Composes dependencies, controlled parallelism | Requires managing executors, concurrency, exceptions, and cancellation |
| `Flow` / Reactive Streams | Continuous streams requiring demand and backpressure | Explicit subscription contracts and flow control | Requires understanding demand, terminal signals, operators, and schedulers |
| Distributed stream runtime | Needs partitioning, state, checkpoints, replay, and horizontal scale | Manages execution across workers | Higher complexity in operations, schema evolution, state migration, and debugging |

### 2.1. When Sequential Processing Is a Good Choice

Start sequentially if:
- Inputs are finite and bounded in size.
- Requests must execute in order.
- Dependencies do not require concurrency.
- Baseline measurements show latency/throughput meet targets.
- The team needs to verify business logic first.

Sequential does not mean poor design. It is the baseline that reveals the real cost of each transformation without noise from scheduling or race conditions.

### 2.2. When CompletableFuture Fits

Use `CompletableFuture` when a computation has a finite result, yet steps wait on I/O or depend on each other:
- Calling multiple independent services and combining results.
- Loading metadata and pricing in parallel.
- Calling databases/HTTP without holding blocking threads.
- Chaining steps with explicit dependencies.

`thenApply` transforms results synchronously when the prior stage finishes; `thenCompose` chains a future created from the prior result to avoid nested futures; `allOf` waits for multiple futures to finish. They do not automatically enforce concurrency limits or backpressure on an unbounded stream.

### 2.3. When Flow or Reactive Streams Fits

Use `Flow` when a source emits continuously and consumers must signal how much data they can accept:
- `request(n)` expresses demand.
- `onNext` emits items.
- `onError` terminates with an error.
- `onComplete` terminates normally.
- `cancel` stops the subscription.

Backpressure allows downstream to throttle upstream via demand, but works only if every adapter and queue along the path is bounded. If a connector buffers unbounded items before feeding `Flow`, the graph can still exhaust memory.

### 2.4. When a Distributed Runtime Is Needed

Consider a distributed runtime when there is evidence of one or more requirements:
- Throughput exceeds what a single process/host can handle after reasonable optimization.
- Key partitioning and stateful processing across workers are needed.
- Runtime-backed checkpointing/recovery semantics are needed.
- Event-time windows, watermarks, and late-event policies are needed.
- Replay, state restoration, or cross-worker fault tolerance is needed.
- Horizontal scaling by partition or tenant is needed.

A distributed runtime does not make logic more correct on its own. Contracts for schemas, ordering, idempotency, event time, and failures still rest on the application.

## 3. Selection Process: From a Small Graph to the Right Model

Follow this sequence.

### Step 1 — Write an End-to-End Data Path

Describe the source, transformations, and sink as a simple graph. Each node should perform a single verifiable task. Do not add fan-out or state unless business rules require them.

### Step 2 — Write Contracts for Every Node and Edge

For each node, specify:
- Input schema and output schema.
- Validity conditions and possible errors.
- Whether it has side effects.
- Whether it holds state.
- Whether it can run in parallel.
- Whether ordering must be preserved.
- Timeouts and resource budgets.

For each edge, specify:
- Passing object references or serialized bytes.
- Queue capacity in items and bytes.
- Behavior when full: block, suspend, reject, or spill.
- Whether ordering is guaranteed.
- Whether retries/replay apply.
- Who owns the packet after handoff.

### Step 3 — Pick the Simplest Model That Satisfies Contracts

- If sequential execution meets latency and throughput, keep the sequential baseline.
- If independent I/O is the bottleneck, try `CompletableFuture` with bounded executors and concurrency limits.
- If the source is continuous and needs demand-based flow control, try `Flow`/Reactive Streams.
- If distributed stateful partitioning, checkpoints, and recovery are needed, evaluate a distributed runtime.

Choose based on measured requirements, not the number of built-in framework features.

### Step 4 — Set Acceptance Criteria Before Optimizing

Examples:
- 10,000 valid inputs produce exactly 10,000 outputs.
- Invalid inputs are rejected or routed to DLQ per policy.
- Zero duplicate outputs within the idempotency-key scope.
- Ordering preserved by `orderId` or chosen partition key.
- P95 end-to-end latency below target at specified arrival rate.
- Queues stay within capacity and heap does not grow unboundedly.
- When the sink slows down, producers are throttled or receive overload responses per policy.
- When the source fails, the graph reports failure and recovers from checkpoints/offsets per contract.

Acceptance criteria must specify load, test duration, payload distribution, and environment.

### Step 5 — Add One Layer of Complexity at a Time

Example progression:
1. One source, one transform, one sink.
2. Add validation and error paths.
3. Measure stage latency and throughput.
4. Add an I/O call.
5. Run bounded parallel I/O if baseline demonstrates benefit.
6. Add bounded queues/backpressure if the source is continuous.
7. Add state/windows when business rules require them.
8. Move to distributed execution when partition/recovery/scale requirements prove it necessary.

After each step, rerun the same acceptance criteria to see which changes add value and which costs rise.

## 4. Worked Example: Order Processing Pipeline

Suppose initial requirements are:
- Input is a finite batch of order events.
- Each order needs validation and normalization.
- Customer lookup is HTTP/database I/O.
- Results must preserve input order in the report.
- The sink writes to a result list in this example.
- If a lookup fails, the batch must fail; retries are not in the initial version.

Decisions:
1. Write a sequential baseline to verify business rules.
2. Measure customer lookup time and overall latency.
3. If lookups dominate runtime and orders are independent, move lookups to `CompletableFuture` with concurrency limits.
4. If the source later becomes a continuous event stream, place `Flow` at the source boundary and maintain demand until processing finishes.
5. Move the graph to a distributed runtime only when partitioning/checkpointing/horizontal scaling requirements arise.

### 4.1. Sequential Baseline in Java 17

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record OrderEvent(
    String orderId,
    String customerId,
    long amountCents
) {}

record Customer(String customerId, String tier) {}

record EnrichedOrder(
    String orderId,
    String customerId,
    String customerTier,
    long amountCents
) {}

final class SequentialOrderPipeline {
    static List<EnrichedOrder> run(
            List<OrderEvent> events,
            java.util.function.Function<String, Customer> customerLookup) {
        List<EnrichedOrder> output = new ArrayList<>();

        for (OrderEvent event : events) {
            validate(event);

            String orderId = event.orderId().trim();
            String customerId = event.customerId().trim();

            Customer customer = Objects.requireNonNull(
                customerLookup.apply(customerId),
                "customer not found: " + customerId
            );

            output.add(new EnrichedOrder(
                orderId,
                customerId,
                customer.tier(),
                event.amountCents()
            ));
        }

        return List.copyOf(output);
    }

    private static void validate(OrderEvent event) {
        Objects.requireNonNull(event, "event");

        if (event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (event.customerId() == null || event.customerId().isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (event.amountCents() < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }
    }
}
~~~

This baseline is straightforward to verify:
- Each input goes through validation before lookup.
- Outputs are appended in exact input order.
- A lookup failure stops the batch per current policy.
- No hidden concurrency or queues exist in the pipeline.

To test, pass a mock lookup returning deterministic customers per ID. Verify output count, record contents, and ordering. Measure the baseline before changing execution models.

## 5. Moving to CompletableFuture for Independent I/O

If customer lookups are slow and orders do not depend on one another, I/O can overlap. Use an appropriate executor and bound concurrent tasks. Never spawn millions of futures simultaneously for a huge batch.

The example below assumes:
- `validateAndNormalize` is short CPU work.
- `customerClient.findByIdAsync` returns a future without blocking the calling thread.
- The client enforces in-flight request limits and connection pool bounds.
- Batches have bounded size; for large batches, use small windows/batches to bound in-flight futures.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;

record NormalizedOrder(
    String orderId,
    String customerId,
    long amountCents
) {}

interface AsyncCustomerClient {
    CompletableFuture<Customer> findByIdAsync(String customerId);
}

final class AsyncOrderPipeline {
    static CompletableFuture<EnrichedOrder> enrich(
            OrderEvent event,
            AsyncCustomerClient customerClient) {
        NormalizedOrder normalized = validateAndNormalize(event);

        return customerClient.findByIdAsync(normalized.customerId())
            .thenApply(customer -> new EnrichedOrder(
                normalized.orderId(),
                normalized.customerId(),
                customer.tier(),
                normalized.amountCents()
            ));
    }

    static CompletableFuture<List<EnrichedOrder>> enrichBatch(
            List<OrderEvent> events,
            AsyncCustomerClient customerClient) {
        List<CompletableFuture<EnrichedOrder>> futures = events.stream()
            .map(event -> enrich(event, customerClient))
            .toList();

        CompletableFuture<Void> all = CompletableFuture.allOf(
            futures.toArray(CompletableFuture[]::new)
        );

        return all.thenApply(ignored ->
            futures.stream()
                .map(CompletableFuture::join)
                .toList()
        );
    }

    private static NormalizedOrder validateAndNormalize(OrderEvent event) {
        if (event == null
                || event.orderId() == null
                || event.orderId().isBlank()
                || event.customerId() == null
                || event.customerId().isBlank()
                || event.amountCents() < 0) {
            throw new IllegalArgumentException("invalid order event");
        }

        return new NormalizedOrder(
            event.orderId().trim(),
            event.customerId().trim(),
            event.amountCents()
        );
    }
}
~~~

`allOf` waits for all futures to finish. Once all complete normally, `join` collects results in the order of the original futures list, preserving batch output order even if lookups finish out of order.

This example creates one future per element, so it fits only when batch size is already bounded. For large batches or continuous sources, bound in-flight futures using semaphores, bounded executors, batch windows, or a backpressure-enabled stream model. Do not use `parallelStream` or the common pool as a substitute for a concurrency policy.

### 5.1. Executor Decisions

If the client is genuinely asynchronous, do not wrap the call in `supplyAsync` merely to “make it async” twice. If the client is blocking:
- Use a dedicated executor for blocking I/O.
- Set explicit thread counts and queue capacities.
- Set timeouts and connection pool limits.
- Handle rejections when the executor is overloaded.
- Do not block event-loop or callback threads.

CPU-bound transforms should use an executor tuned for CPU work. Do not share a single unbounded pool for CPU, blocking I/O, and arbitrary callbacks.

### 5.2. Cancellation and Failures

A `CompletableFuture` can complete normally, exceptionally, or be cancelled. Determine:
- Does one failed lookup fail the entire batch?
- Are partial results permitted?
- Which errors trigger retries?
- Does a timeout actually abort the underlying HTTP request?
- If the caller cancels the batch, are child requests cancelled?
- If the sink wrote partial results, how is rollback/compensation handled?

`CompletableFuture.cancel` does not automatically guarantee halting underlying I/O. Client adapters must support real cancellation or clearly document that limitation.

## 6. Choosing Flow When the Source Is Continuous and Needs Backpressure

If orders arrive continuously from a broker rather than in finite batches, source and processor need a stream contract. The minimal example below shows a subscriber requesting the next item only after handling the current one.

~~~java
import java.util.concurrent.Flow;

final class OrderSubscriber implements Flow.Subscriber<OrderEvent> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(OrderEvent event) {
        try {
            validate(event);
            process(event);
        } catch (RuntimeException error) {
            subscription.cancel();
            onProcessingFailure(error);
            return;
        }

        // Request only after this item has been handled.
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        onSourceFailure(error);
    }

    @Override
    public void onComplete() {
        flushAndDrain();
    }

    private void validate(OrderEvent event) {
        if (event == null || event.amountCents() < 0) {
            throw new IllegalArgumentException("invalid order");
        }
    }

    private void process(OrderEvent event) {
        // Transform and hand off to the next stage.
    }

    private void onProcessingFailure(Throwable error) {
        // Apply a defined failure policy.
    }

    private void onSourceFailure(Throwable error) {
        // Recover or fail the graph.
    }

    private void flushAndDrain() {
        // Flush accepted work before closing downstream resources.
    }
}
~~~

The subscriber processes sequentially and requests the next item after finishing the current one. This keeps demand low and easy to verify, yet limits concurrency to one item. If offloading processing to an executor, request more items only according to available in-flight slots; requesting immediately after enqueueing unboundedly into an executor breaks backpressure at the adapter.

### 6.1. Flow Does Not Automatically Solve Every Stream Problem

You must still define:
- Queue capacity in items and bytes.
- Policies when buffers fill.
- Ordering by key/partition.
- Retries and duplicate handling.
- Distinguishing source completion from idle/timeouts.
- Sink durability and offset commits.
- Cancellation and graceful shutdown.
- Schedulers for blocking I/O.

`Flow` is a contract for controlling data flow within a process or across compatible components. It does not inherently provide distributed checkpoints, durable replay, or multi-machine state recovery.

## 7. When to Move from In-Process to Distributed?

Do not move to distributed execution simply because a graph has many nodes. Many nodes in one process still run well if resources and failure models fit.

Consider distributed execution when clear requirements exist:

| Need | Mechanisms to Consider |
| --- | --- |
| Scale throughput by partition | Partition keys, parallel workers, rebalancing |
| State larger than single-process memory | State backends, TTLs, snapshots/checkpoints |
| Recovery after worker/host failure | Durable source offsets and checkpoints |
| Event-time windows across partitions | Watermarks, late-event policies, state cleanup |
| Replaying historical ranges | Retention, offset resets, deterministic processing |
| Tenant/resource isolation | Quotas, schedulers, and deployment boundaries |
| Multi-region or disaster recovery | Replication, consistency, and recovery objectives |

Before migrating, measure the single-process baseline and pinpoint whether the bottleneck is CPU, I/O, memory, queueing, or dependencies. Distributed execution adds networking, serialization, coordination, partial failures, and operational overhead. It pays off only when distributed requirements outweigh those costs.

### 7.1. Transitions Do Not Eliminate Contracts

When an edge becomes a network boundary, add:
- Schema versions and compatibility.
- Serialization formats and maximum payload sizes.
- Authentication/authorization.
- Delivery semantics and deduplication.
- Timeouts, retries, DLQs.
- Network partition and partial-failure behavior.
- Trace context and correlation IDs.

Do not assume object handoff inside a JVM shares the same semantics as message handoff via a broker.

## 8. Verifying the Design with Measurements

A small design is valuable only when success criteria are observable.

### 8.1. Minimum Metrics

| Metric | Meaning |
| --- | --- |
| Offered rate | How many items/second the source wants to emit |
| Accepted rate | How many items/second the graph accepts |
| Completed rate | How many items/second the sink finishes |
| End-to-end latency | From source acceptance to sink completion |
| Stage duration | Compute or I/O time of each node |
| Queue depth / bytes | Backlog held in buffers |
| In-flight | Items accepted but not yet completed |
| Rejection / drop | Items rejected or dropped per policy |
| Errors / retries | Failures and retry counts |
| Resource usage | CPU, heap, GC, threads, connections, and network |

Use histograms to inspect P50/P95/P99. Averages can hide tail latency when downstream occasionally slows down.

### 8.2. Measure at the Right Boundaries

- Compute time: starts when node logic actually executes, ends when logic returns.
- Queue residence: from successful enqueue to dequeue.
- Admission wait: from when the producer attempts to send until the buffer accepts.
- I/O duration: per client contract, distinguishing local send from remote ACK.
- End-to-end: from source acceptance to sink completion/commit per business definition.

Do not add parallel spans as if they ran sequentially. For fan-out/fan-in, end-to-end latency is usually governed by the critical path.

### 8.3. Load and Slow-Sink Testing

Run at least these scenarios:
1. Source and sink at equal speeds.
2. Source faster than sink.
3. Burstily slow sink.
4. Small payloads and large payloads.
5. One hot partition/key.
6. Dependency timeouts or errors.
7. Source reconnect and replay.
8. Shutdown while in-flight work remains.

Observe queues, memory, and latency. If backlog grows continuously while completed rate stays below offered rate, increasing buffer size merely delays overload.

## 9. Signals Indicating the Model Should Change

| Observed Signal | What to Verify | Potentially Suitable Change |
| --- | --- | --- |
| Threads blocked long in HTTP/DB | I/O dominates wall time | Async clients or `CompletableFuture` |
| Many independent tasks waiting on same dependency | Can overlap without breaking ordering | Bounded concurrency |
| Queue growing continuously | Consumer service rate < arrival rate | Backpressure, admission control, or higher sink capacity |
| Continuous source without demand contract | Buffers grow or producers go unthrottled | `Flow`/Reactive Streams |
| State must survive process restarts | State currently lives only in heap | Checkpoints/state backends |
| Single host saturates throughput after profiling | CPU/partitioning is the true bottleneck | Partitioning and distributed workers |
| Ordering needed only per key | Global serialization limits throughput | Per-key partitioning and ordered lanes |
| Retries cause duplicate side effects | Non-idempotent sink | Idempotency keys / transactional sinks |

Change models when a signal is confirmed by metrics or business requirements. Never switch just because a queue occasionally fills or a microbenchmark looks faster.

## 10. Choices That Prematurely Complicate Designs

### 10.1. Picking Frameworks Before Defining Contracts

Without knowing whether the source is bounded or unbounded, what ordering applies, and what completion means, frameworks are hard to configure correctly. Write contracts first so technology choices follow requirements.

### 10.2. Making Every Node Asynchronous

A short CPU transform does not necessarily need a `CompletableFuture`. Creating futures for tiny operations adds scheduling and allocation overhead. Keep nodes synchronous when fast and non-blocking.

### 10.3. Using Unbounded Queues to “Absorb Bursts”

Unbounded queues convert overload into memory growth. Choose bounded queues and specify block, reject, spill, or drop behavior per business contract.

### 10.4. Increasing Concurrency While Ignoring Ordering

Multiple workers can finish in a different order from inputs. If business rules require per-key ordering, partition by key or use ordered merges. Never assume concurrency preserves order.

### 10.5. Retrying Every Exception

Retrying validation or authorization errors will not recover. Retrying transient errors without limits can trigger retry storms. Classify errors, bound attempts/deadlines, and use idempotency for side effects.

### 10.6. Introducing a Distributed Runtime Before Measuring

Distributed runtimes add serialization, networking, coordination, and operations. If a single process already meets SLAs, that complexity yields no proportional return yet.

### 10.7. Benchmarking One Node and Extrapolating to the Entire Graph

Compute-only benchmarks exclude queues, schedulers, serialization, downstream I/O, and sinks. Measure nodes to isolate their costs, then run integration/end-to-end tests to validate interactions.

## 11. A Verifiable Design Roadmap

| Stage | Graph / Model | What Must Be Proven Before Advancing |
| --- | --- | --- |
| 1. Baseline | Source → validate → transform → sink, sequential | Correct logic, clear ordering, repeatable baseline metrics |
| 2. Dependency | Add one I/O node | Known I/O duration, timeouts, and error semantics |
| 3. Concurrency | `CompletableFuture` or bounded executors | Throughput rises while preserving in-flight bounds and required order |
| 4. Continuous input | `Flow`/Reactive Streams | Demand, bounded buffers, and slow-sink behavior work properly |
| 5. Stateful processing | Per-key state/windows | Contracts for state size, TTL, watermarks, and recovery |
| 6. Distributed | Partitions/checkpoints/workers | Measured scale or recovery meets requirements |

Not every project needs to traverse all six stages. Stop at the simplest stage that satisfies requirements.

### 11.1. Recording Architectural Decisions

A short decision record should capture:
- Context and workload.
- Options considered.
- Key contracts: ordering, completion, delivery, state.
- Selected model and rationale.
- Measurements justifying the choice.
- Known limitations.
- Signals that will trigger re-evaluation.

Decision records help the team understand why a graph uses `CompletableFuture` at one boundary and `Flow` at another.

## 12. Self-Practice Exercises

**Exercise 1 — Small Batch.**

A job reads 200 records from a file, runs lightweight CPU transforms, and writes a report. There is no concurrency requirement yet. Which model should you start with?

*Hint:* Sequential pipeline. Measure baseline first; add concurrency only if a specific bottleneck is confirmed.

**Exercise 2 — Independent I/O.**

A request must call three independent services and combine the results. Which model fits?

*Hint:* `CompletableFuture` can overlap the three calls and merge via `allOf`/`thenCombine`; set timeouts and system-level concurrency limits.

**Exercise 3 — Continuous Stream.**

A source can emit events all day, sometimes staying quiet for minutes. The sink is slow. Which semantics are required?

*Hint:* `Flow`/Reactive Streams, demand, bounded buffers, idle distinguished from completion, cancellation, and terminal signals.

**Exercise 4 — Horizontal Scale.**

A customer-keyed aggregation must keep state across partitions and recover after worker restarts. Why is `CompletableFuture` alone insufficient?

*Hint:* Partitioning, durable state/checkpoints, replay, and recovery semantics are needed; evaluate a distributed stream runtime.

**Exercise 5 — Ordering.**

After adding multiple workers, outputs no longer match input order. Business rules require ordering only within the same account. How can this be designed?

*Hint:* Partition by account key and process sequentially within each partition; allow partitions to run in parallel.

**Exercise 6 — Backlog.**

A source emits 5,000 items/second while the sink completes 3,000 items/second over an extended period. Will increasing queue capacity provide a sustainable fix?

*Hint:* No. Backlog still grows by 2,000 items/second; throttle, increase service capacity, or change admission policies.

**Exercise 7 — Benchmark.**

A transform microbenchmark runs twice as fast after optimization, yet end-to-end latency does not budge. What must be checked?

*Hint:* Check whether the transform sits on the critical path; I/O, queueing, scheduling, or the sink may dominate latency.

**Exercise 8 — Technology Decision.**

A team wants to move the whole pipeline to a distributed engine even though the current workload runs fine on one process. What evidence is needed before deciding?

*Hint:* Scale requirements, state/checkpoint/recovery needs, throughput ceilings, availability, and operational costs; measure baseline and compare total cost.

## 13. Pre-Lockdown Model Checklist

**Workload and Contracts**
1. Is the source finite or continuous?
2. Are arrival rates, bursts, and payload sizes estimated?
3. Are CPU, I/O, and state costs categorized?
4. Is ordering needed graph-wide or only per key?
5. Do completion, failure, retry, and cancellation have clear semantics?
6. Are delivery guarantees and idempotency clear?

**Execution and Resources**
7. Has the sequential model been measured as a baseline?
8. Does `CompletableFuture` bound executors and in-flight counts?
9. Does `Flow` maintain demand and bounded buffers end-to-end?
10. Do queue capacities account for bytes when payload sizes vary?
11. Are timeouts, rejection, and overload policies in place?
12. Do fan-out/fan-in stages have ordering and completion semantics?

**Verification and Operations**
13. Do acceptance criteria include concrete measurements and loads?
14. Are latency histograms, throughput, and queue metrics collected?
15. Are slow-sink, failure, retry, replay, and shutdown tests present?
16. Does a distributed runtime address requirements unsolvable in a single process?
17. Are operational costs and debugging capabilities factored in?
18. Are there a decision record and re-evaluation triggers?

## Conclusion

Choose an execution model from workloads, contracts, and measurements. A small graph with a source, a few transformations, and a sink suffices to verify schemas, ordering, errors, and initial costs. Keep sequential processing if it meets targets; use `CompletableFuture` for finite asynchronous dependencies; use `Flow`/Reactive Streams when continuous streams require demand and backpressure; evaluate a distributed runtime when partitioning, state, checkpoints, recovery, or horizontal scale are genuinely required.

Scale incrementally and keep acceptance criteria across every change. When queues, latency, in-flight work, errors, and resource usage are all measured at clear boundaries, model decisions become explainable, testable, and adaptable based on evidence.
