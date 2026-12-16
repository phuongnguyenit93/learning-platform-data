# Consuming Input Data and Emitting Output Data in Dataflow

In **dataflow** programming, data moves across graph edges, while nodes perform work when data and resource conditions are satisfied. Yet "a node runs when it has data" is only an intuitive description: an actual system must know **how many elements each run takes from inputs, how many elements it produces at outputs, and at what point elements are handed off**.

This lesson belongs to the **Execution Semantics** chapter of the **DATAFLOW_PROGRAMMING** module. It clarifies how to implement a pipeline from a dependency graph, covering scheduling, stream joins, load throttling (backpressure), and distributed processing; Java examples use `CompletableFuture` and `java.util.concurrent.Flow` (Reactive Streams).

After this lesson, you will be able to:

- Distinguish between **available** data, **consumed** data, and **emitted** data.
- Determine when a node is triggered (`firing rule`) and count input/output tokens per run.
- Analyze single-read, streaming-read, fan-in, fan-out, buffering, and backpressure cases.
- Describe completion, error, cancellation, and retry behavior without conflating all dataflow runtimes.
- Apply these concepts to Java `CompletableFuture` and Reactive Streams.

## 1. Execution Units: Nodes, Ports, Tokens, and Firings

A dataflow graph has **nodes/actors** (processing units), **input ports** (receiving ports), **output ports** (emitting ports), and **edges/channels** (connecting links). Data traveling on channels is typically called a **token**, **record**, **message**, or **event**, depending on the model.

| Term | Meaning in execution semantics |
| --- | --- |
| Token | A unit of data that can be received, processed, and emitted; for instance, an order |
| Input port | A receiving point with a defined data type and firing rule |
| Output port | A point publishing one or more output tokens, or completion/error signals |
| Channel/buffer | A place that transports or stores tokens not yet processed by the target node |
| Firing | One logical execution of a node when its firing condition is met |
| Consumption | The node using or claiming processing rights over input tokens for one firing |
| Production/emission | The node creating and publishing tokens to outputs/downstream |
| Scheduler | The component choosing which node runs, when, and on which resources |

**Important note:** in queue-based token-passing models, "consumption" usually means removing a token from the queue. With a `CompletableFuture<T>`, a completed value can be observed by **multiple** dependent stages; accessing that value does not "erase" the future's result. Interpret consumption according to **each model's contract**, rather than assuming every API physically removes data after a single read.

### Example Order Processing Graph

```mermaid
flowchart LR
    S["Source: RawOrder"] -->|"1 RawOrder"| V["Validate"]
    V -->|"1 Order"| P["Calculate price"]
    V -->|"1 Order"| R["Check risk"]
    P -->|"1 Price"| J["Join"]
    R -->|"1 Risk"| J
    J -->|"1 Decision"| O["Persist"]
```

For each order, `Validate` produces one valid result for both `Calculate price` and `Check risk` to use. `Join` needs the price and risk result for the **same** `orderId` before emitting a decision; simply pairing any two tokens that arrive first can yield wrong results.

## 2. The Consume-and-Emit Cycle at a Node

In classical token-based modeling, one firing can be understood in five steps:

1. **Check conditions:** are there enough tokens on required ports? Are guards/business conditions true?
2. **Select and claim tokens:** bind the input token set to the execution turn; depending on the runtime, tokens may be removed from buffers immediately or reserved before running.
3. **Execute:** apply the transformation function, validate data, and update internal state if any.
4. **Create output tokens:** determine the count, payload, key, and corresponding output ports.
5. **Publish results:** place tokens into target channels, or wait for resources/demand if outputs cannot be accepted yet.

For a stateful node, this can be written as:

```text
(inputs, state) ──fire──> (outputs, newState)
```

This is **logical semantics**. The runtime may batch operations, execute asynchronously, or split across steps; whether consumption and emission are an atomic transaction depends on the framework and system design. You cannot infer from a diagram that when a node fails, all inputs automatically return to their queues.

### Token State Over Time

Consider a `Normalize` node receiving one `RawOrder` token and emitting one `Order` token:

```mermaid
sequenceDiagram
    participant QI as Input buffer
    participant N as Normalize
    participant QO as Output buffer
    QI->>QI: rawOrder(A42) ready
    N->>QI: Claim one token
    QI-->>N: rawOrder(A42)
    Note over N: Validate and normalize
    N->>QO: Emit order(A42)
    Note over QO: Token waits for next node
```

If `Normalize` takes 50 ms, the output token only becomes available after processing finishes, unless the node is designed to emit incrementally. If processing fails, the node must have an explicit rule: signal an error, route to an error port, retry, or return a fallback result.

### "Having Data" Does Not Equal "Being Fired"

A node may still not run despite having a token because:

- The node requires **enough tokens across multiple ports** or a set of tokens sharing a correlation key.
- The node has an unsatisfied **guard**, such as an invalid order.
- The scheduler has not allocated CPU/threads yet, is enforcing a concurrency limit, or prioritizes another node.
- The output port/downstream buffer is full, requiring a wait for space or demand.
- The node is waiting on I/O, cancelled, failed, or has ended its lifecycle.

It helps to separate three questions: **is there enough data to run, is it allowed to run, and has it actually run yet**.

## 3. Rules for Taking Input Tokens

Not every node with two input ports waits for both ports. The firing rule must be explicitly designed.

| Rule | When does the node run? | Use case |
| --- | --- | --- |
| `all-of` / AND | Every required port has a matching token | Joining price and risk assessment results |
| `any-of` / OR | A token is present on a selected port | Receiving events from multiple sources |
| `guarded` | Matching tokens are present **and** guard condition is true | Letting only valid orders proceed |
| `batch(k)` | At least `k` tokens matching the grouping rule are present | Grouping 3 samples to compute an average |
| `keyed join` | Tokens sharing the same correlation key are present | Pairing `price(A42)` with `risk(A42)` |
| `window` | A window meets its closing/emission condition | Aggregating data over time |
| `source trigger` | Timer, user request, or external callback triggers | Periodic sensor reading node |

In some models, multiple ports having tokens are selected by order or priority. Other models allow multiple firings simultaneously. If ordering has business significance, document it in the contract rather than relying on incidental thread scheduling.

### Examples of AND, OR, and Keyed Join

```text
price(A42) ────────┐
                   ├── Join(orderId=A42) ──> decision(A42)
risk(B51) ─────────┘
```

There is one token on **each port**, yet `Join` **has not fired for A42 or B51** because the keys do not match. Only when `risk(A42)` arrives does the system have a complete pair for A42. Unmatched records must be held with bounded limits, accompanied by a timeout or late-record policy.

If `Join` is replaced with `Merge`, each arriving token can become an independent output token; that is **OR** semantics, not combining two values. With `zip`, two streams are typically paired positionally by order; with `combineLatest`, new results use the latest value from each stream once all streams have emitted a first value. `zip`, `combineLatest`, and keyed join are not equivalent.

## 4. Consumption Rate and Production Rate: The SDF Model

In **Synchronous Dataflow (SDF)**, each firing of an actor has a **fixed** number of tokens consumed/produced per port. Suppose:

- Node `A` has no input ports; each firing emits **1 token**.
- Node `B` needs **3 tokens** from `A`; each firing produces **1 token**.
- Node `C` receives and processes **1 token** from `B` per firing.

```mermaid
flowchart LR
    A["A: emits 1 / firing"] -->|"buffer AB"| B["B: takes 3, emits 1 / firing"]
    B -->|"buffer BC"| C["C: takes 1 / firing"]
```

Initially both buffers are empty. One valid execution schedule is:

| Step | Node running | Buffer `A→B` after step | Buffer `B→C` after step | Meaning |
| --- | --- | ---: | ---: | --- |
| 0 | None yet | 0 | 0 | Neither B nor C has enough inputs |
| 1 | A | 1 | 0 | B has only received 1/3 tokens |
| 2 | A | 2 | 0 | B is still not ready |
| 3 | A | 3 | 0 | B now has 3 tokens |
| 4 | B | 0 | 1 | B consumes 3, emits 1 |
| 5 | C | 0 | 0 | C consumes the result |

The repeating schedule `A, A, A, B, C` has firing counts `(3, 1, 1)`. It returns edge token counts back to their initial state when ignoring external sources/sinks. Such firing counts are called a **repetition vector** for this simple SDF subgraph.

### Token Balance Equation

For an edge from A to B, if A produces `p` tokens per firing and B consumes `c` tokens per firing, then for token counts not to grow or shrink unboundedly over a cycle, execution counts `r_A` and `r_B` must satisfy:

\[
r_A \times p = r_B \times c
\]

In the example above: `3 × 1 = 1 × 3`. For an edge currently holding `q` waiting tokens, after completed operations:

\[
q_{\mathrm{after}} = q_{\mathrm{before}} + \mathrm{produced} - \mathrm{consumed}
\]

It is mandatory that `q ≥ 0`; if a bounded buffer has capacity `K`, then `q ≤ K` is required. When a node emits more tokens than remaining capacity, the runtime must wait, reject, apply an overflow policy, or use space reservation per contract.

**Consequence:** buffer `A→B` must be able to hold **at least 3 tokens** if B only starts once all three tokens are present and A must emit three tokens for B to run. With capacity 2 and no alternative exchange mechanism, A can block on the third token while B waits for the third token: the whole pipeline stalls. This is an example of deadlock caused by incompatible buffer configuration and execution schedules.

### How SDF Differs from Variable Token Counts

A filter node typically takes 1 event but may emit **0 or 1** event depending on a condition. A `flatMap` node can take 1 event and emit **0, 1, or many** events. Such nodes have **dynamic production rates**, so they do not conform to the simple SDF model with fixed token counts on every firing.

SDF helps analyze scheduling and memory in static graphs; real-world streaming pipelines may use dynamic dataflow models, process networks, or engines with different firing mechanisms. Do not impose SDF equations as guarantees across all Reactive Streams libraries.

## 5. Emitting Output Data: Once, Never, or Many Times

One firing can yield different output cardinalities depending on its contract.

| Emission style | Example | Notes |
| --- | --- | --- |
| `map`: 1 in → 1 out | Normalize order | Can fail, so an error contract is needed |
| `filter`: 1 in → 0 or 1 out | Keep only valid orders | Missing output can be normal behavior |
| `flatMap`: 1 in → many out | Split order into multiple line items | Must define ordering and completion conditions |
| `aggregate`: many in → 1 out | Group 3 samples to average | Requires state waiting for full group |
| `split`: 1 in → multiple output ports | One order goes to pricing and risk check | Data can be broadcast or routed |
| `sink`: 1 in → 0 data outputs | Write database/log | Side effects, ack, and retries must be explicit |
| `source`: 0 data inputs → tokens | Timer, HTTP callback, sensor | Has its own trigger and rate policy |

A graph showing two arrows leaving one output does not guarantee both branches receive every token. You must explicitly choose **broadcast** (each branch receives the same logical data), **partition** (key-based routing), or **load balancing** (assigning each token to one worker). When broadcasting to multiple nodes, use **immutable** data so two branches do not mutate the same shared object.

### Consume First or Emit First?

In pure computation, one can picture `f(x) = y`: take input, compute, then emit output. In asynchronous systems, a node can:

- Claim a token, emit partial results, and complete the remaining parts later.
- Hold tokens in internal state for windowed processing.
- Signal an error after having already produced **some** prior outputs.
- Process inputs asynchronously, keeping multiple firings active at the same time.

Therefore, to prevent misunderstandings, the contract should state **when an input is considered finished**, **whether partial results may be emitted**, and **how errors after partial output emission** are represented.

## 6. Buffering, Backpressure, and Rate Control

Suppose a data source emits 200 records/second, while a processing node only consumes 150 records/second. If rates remain unchanged, the backlog grows on average by:

\[
(200 - 150)\times 60 = 3{,}000\ \text{records/minute}
\]

Ignoring variance, the system will accumulate data unless there is a throttling strategy or increased processing capacity. In dataflow, a node can be **input-ready yet unable to emit output** because downstream is too slow.

```mermaid
flowchart LR
    S["Fast source"] --> Q["Bounded queue"]
    Q --> W["Slow processing node"]
    W --> O["Output"]
    Q -.->|"buffer near full / throttle signal"| S
```

Common strategies include:

1. **Demand/credit-based backpressure:** consumer requests a count, and producer emits no more than that per protocol.
2. **Bounded buffering:** hold a limited amount to absorb short bursts; when full, an overflow policy is required.
3. **Concurrency limits:** allow only a fixed number of firings or I/O requests in flight at once.
4. **Drop/coalesce/latest:** discard, merge, or keep only the newest event; only suitable if business logic tolerates data loss.
5. **Durable queues/brokers:** decouple source and sink speeds, at the cost of managing storage, retries, and acknowledgements.

**Do not equate backpressure with an unbounded buffer.** A buffer only delays when the problem hits; if long-term input speed exceeds output speed, any finite buffer will eventually fill up.

### Fairness and Ordering

A scheduler might prioritize nodes that just got enough data, high-priority nodes, or nodes with long-waiting outputs. That decision affects **latency** and fairness. Do not assume ready nodes will run in diagram order, or that earlier events finish first when concurrent processing is active.

If ordering matters, specify the guarantee scope: per **subscription**, per **key (partition)**, or **system-wide**. Ordering across two parallel branches does not synchronize naturally.

## 7. Single Result in Java: `CompletableFuture`

For workflows where each stage produces **one final result**, `CompletableFuture<T>` is a concise way to express data dependencies:

- `thenApply(f)`: once `T` succeeds, compute `R`.
- `thenCompose(f)`: from `T`, start async work returning `CompletableFuture<R>`, then flatten into `CompletableFuture<R>`.
- `thenCombine(other, f)`: wait for two futures to succeed, then combine their results.
- `allOf(...)`: create a barrier waiting for all futures to complete, though it returns `CompletableFuture<Void>`.
- `exceptionally(...)`, `handle(...)`: handle failure branches or general completion results.

A future completes at most once (normally, exceptionally, or cancelled). **Attaching multiple dependent stages to the same future does not consume away the original value**; each stage can receive the same logical result.

### Java 17 Example: Inputs and Outputs of a Pipeline

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class FutureExecution {
    record Order(String id, int quantity) {}
    record Price(String orderId, long amountInCents) {}
    record Risk(String orderId, boolean needsReview) {}
    record Decision(String orderId, long amountInCents,
                    boolean needsReview) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            // Source emits one Order when source work completes.
            CompletableFuture<Order> source = CompletableFuture.supplyAsync(
                () -> new Order("A42", 3), executor
            );

            // Validate logically consumes one Order, emits valid Order.
            CompletableFuture<Order> validated = source.thenApply(order -> {
                if (order.quantity() <= 0) {
                    throw new IllegalArgumentException("Quantity must be > 0");
                }
                return order;
            });

            // Two nodes both read the output of validated (fan-out).
            CompletableFuture<Price> price = validated.thenApplyAsync(
                order -> new Price(order.id(), order.quantity() * 1500L),
                executor
            );
            CompletableFuture<Risk> risk = validated.thenApplyAsync(
                order -> new Risk(order.id(), order.quantity() > 10),
                executor
            );

            // Join runs only when both futures succeed.
            CompletableFuture<Decision> decision = price.thenCombine(
                risk,
                (p, r) -> {
                    if (!p.orderId().equals(r.orderId())) {
                        throw new IllegalStateException("Mismatched orderId");
                    }
                    return new Decision(p.orderId(),
                        p.amountInCents(), r.needsReview());
                }
            );

            System.out.println(
                decision.orTimeout(5, TimeUnit.SECONDS).join()
            );
        } finally {
            executor.shutdown();
        }
    }
}
```

Example output:

```text
Decision[orderId=A42, amountInCents=4500, needsReview=false]
```

**Port interpretation:** `source` outputs `Order`; `validated` takes `Order` and emits validated `Order`; two branches emit `Price` and `Risk`; `decision` has two logical inputs and emits one `Decision` after receiving both. The `orderId` field is checked to illustrate the correlation rule when joining.

**Important semantics:**

- If `validated` fails, dependent pricing/risk stages do not run their success handlers; the error can propagate to the final future.
- `orTimeout` completes the associated future exceptionally upon expiry, but **does not automatically guarantee stopping background threads or I/O**.
- `thenApplyAsync` submits work to an executor; `thenApply` may run on the thread that completed the prior future. Graph dependencies do not imply a fixed CPU schedule.
- `CompletableFuture` alone does not provide demand/backpressure for streams of millions of concurrent orders. To bound load, limit in-flight tasks, queue sizes, and executor resources.

## 8. Event Streams in Java: Reactive Streams and `Flow`

For **continuous** consumption and emission pipelines, Java standardizes the Reactive Streams protocol via:

| API | Role |
| --- | --- |
| `Flow.Publisher<T>` | Source emitting a stream of `T` elements |
| `Flow.Subscriber<T>` | Sink consuming `T` elements |
| `Flow.Subscription` | Connection providing `request(n)` and `cancel()` |
| `Flow.Processor<T,R>` | Node that both consumes `T` and emits `R` |

A subscriber first receives `onSubscribe(subscription)`, then calls `request(n)` to declare **demand**. The publisher may only send `onNext` within the remaining demand; `request(n)` requests **n more** elements, not a restart from the first token. Calling `request` with `n ≤ 0` violates the protocol and triggers an error signal. `onError` or `onComplete` are terminal signals for the subscription; no valid `onNext` can follow them.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(x1)
    P->>S: onNext(x2)
    Note over P: Wait for new demand before emitting more
    S->>P: request(1)
    P->>S: onNext(x3)
    P->>S: onComplete()
```

### Java 17 Example: A Node Actually Receiving and Emitting via `Flow.Processor`

This example has an input port of type `Integer`, doubles each number, and emits via an output port of type `Integer`. The processor requests another element after forwarding the current element to downstream subscribers. The final consumer also requests one element at a time.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowExecution {
    static class DoubleStage extends SubmissionPublisher<Integer>
            implements Flow.Processor<Integer, Integer> {
        private Flow.Subscription upstream;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            upstream = subscription;
            upstream.request(1);
        }

        @Override
        public void onNext(Integer value) {
            try {
                submit(Math.multiplyExact(value, 2));
                upstream.request(1);
            } catch (Throwable failure) {
                upstream.cancel();
                closeExceptionally(failure);
            }
        }

        @Override
        public void onError(Throwable failure) {
            closeExceptionally(failure);
        }

        @Override
        public void onComplete() {
            close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> source =
                    new SubmissionPublisher<>();
             DoubleStage stage = new DoubleStage()) {

            stage.subscribe(new Flow.Subscriber<Integer>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    s.request(1);
                }

                @Override
                public void onNext(Integer value) {
                    System.out.println("Output: " + value);
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable failure) {
                    failure.printStackTrace();
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    finished.countDown();
                }
            });

            source.subscribe(stage);
            source.submit(1);
            source.submit(2);
            source.submit(3);
            source.close();

            if (!finished.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Stream did not finish");
            }
        }
    }
}
```

Expected output:

```text
Output: 2
Output: 4
Output: 6
```

`DoubleStage` receives three tokens `1, 2, 3` and sequentially publishes `2, 4, 6`. For a single subscription, calls to a subscriber are serialized by the protocol; having multiple threads or multiple subscribers still requires checking ordering and shared state.

**Limitations of the example:** `SubmissionPublisher` uses a bounded buffer and `submit` may block when full; it is not a distributed checkpointed processing engine, and the `request(1)` strategy mainly serves to make demand mechanics visible. Production code should handle shutdown, cancellation, timeouts, downstream errors, concurrency limits, and appropriate buffer monitoring. Java `Flow` is a foundational set of interfaces; operators like `zip`, `window`, `flatMap`, or keyed joins typically require other libraries/engines with explicit semantics.

## 9. When Is a Token Considered Finished?

For in-memory processing, a node might treat a token as "done" when the handler returns. For distributed pipelines or those with side effects, at least three states must be distinguished:

1. **Received:** the node/worker received the token, but has not necessarily succeeded in processing it.
2. **Processed:** business processing of the token succeeded, potentially creating outputs.
3. **Acknowledged/committed:** the system recorded progress or acknowledged so the source does not redeliver per policy.

```text
message received
  → process logic
  → write output / perform side effect
  → commit progress or ack
```

Actual order can vary by engine. If acking happens **before** durable processing and the worker crashes, the record can be lost. If processing succeeds but the worker crashes **before ack**, the record can be redelivered. Thus, "received input" does not automatically mean "output exists exactly once."

### Processing and Redelivery Guarantees

- **At-most-once:** tries to avoid duplicate processing, but messages can be lost on failure.
- **At-least-once:** prioritizes not losing accepted data per contract, but may reprocess; side effects require idempotency.
- **Exactly-once:** meaningful only within the declared guarantee scope, usually requiring coordination of checkpoints, state, sources, and sinks/transactions; it is not the default result of a simple queue.

In the order processing example, use `orderId` or an `idempotencyKey` so that if the same event is redelivered, writing the decision does not accidentally create two orders or charge twice.

### Errors, Termination, and Cancellation

A node can emit control signals distinct from business data:

| Situation | What needs to be specified |
| --- | --- |
| Invalid data | Drop with reason, emit to an error port, or fail the whole pipeline? |
| Transient I/O error | How many retries, what backoff, and how to handle already-received tokens? |
| Timeout waiting for input | Fail, use default, or route record to a late/timeout branch? |
| Source completes | When does a joining node clean up pending waiting tokens? |
| Consumer cancels | How are subscriptions, buffers, state, and background tasks released? |
| Error after partial output | Compensate, deduplicate, or allow partial results? |

Specifically in Reactive Streams, `onError` and `onComplete` are terminal signals of a subscription. Specifically in `CompletableFuture`, exceptional completion can be observed via `handle`, `exceptionally`, or raise `CompletionException` when calling `join()`. These two mechanisms should not be treated as one uniform error API.

## 10. Ordering, Parallelism, and Internal State

### Sequential vs. Concurrent Processing

Two firings of the same actor can be:

- **Sequential:** the next firing begins after the previous firing finishes, convenient when the actor holds mutable state.
- **Concurrent:** multiple firings are in flight, increasing throughput but requiring race condition, completion order, and resource limit management.
- **By partition/key:** events with the same `orderId` process sequentially, while different `orderId` values can run concurrently.

For instance, two events `Deposit(100)` and `Withdraw(80)` might both read balance=0 if shared state is unsynchronized, producing an incorrect result. A stateful node needs a state consistency policy (single-threaded actor, key partitioning, locks, transactions, or another mechanism).

### Event Time vs. Processing Time

An event may be created at `t_event` but only reach the node at `t_process`. When a node windows events, you must know whether windows are based on **event time** or **processing time**. If events arrive late, you may wait for a watermark, update earlier results, or route to a late-event stream. Rules for emitting output upon window closure are part of execution semantics.

### Cycles and Initial Tokens

```mermaid
flowchart LR
    X["Update state"] -->|"new state"| Y["Evaluate"]
    Y -->|"feedback"| X
```

If both `Update state` and `Evaluate` wait for a token from the other node without an **initial (seed) token**, the scheduler may find no node eligible to run. For feedback loops, you must define initial state/seed tokens, delays, termination conditions, and iteration bounds. Some frameworks only allow directed acyclic graphs (DAGs), while others permit constrained feedback.

## 11. Verifying a Pipeline with Consume/Emit Scenarios

Consider the system:

```text
OrderSource --Order--> Validate --Order--> Price  --Price--┐
                                \--> Risk   --Risk---┤ Join --> Sink
                                                         (by orderId)
```

Before implementing, document each stage's contract:

| Node | Input/firing | Output/successful firing | Failure/termination condition |
| --- | --- | --- | --- |
| `OrderSource` | Trigger from source | 1 `Order` | Source closes or loses connection |
| `Validate` | 1 `Order` | 1 `ValidatedOrder` or error port | Business validation fails |
| `Price` | 1 `ValidatedOrder` | 1 `Price` | Price cannot be calculated |
| `Risk` | 1 `ValidatedOrder` | 1 `Risk` | I/O timeout or service error |
| `Join` | `Price` + `Risk` with same `orderId` | 1 `Decision` | Timeout or missing branch |
| `Sink` | 1 `Decision` | Emits no data, provides ack/status | DB write fails |

A valuable set of test scenarios:

1. **Happy path:** order A42 goes through both branches, producing one decision with the right key.
2. **Out-of-order arrival:** Risk arrives before Price; Join still pairs them properly.
3. **Concurrent multi-key arrival:** Price(A42), Risk(B51), Price(B51), Risk(A42); strictly no cross-key mismatching.
4. **Missing result:** Risk(A42) never arrives; timer/timeout cleans up waiting state and emits error info.
5. **Overload:** source is faster than `Price`; verify bounded buffers, demand, or in-flight limits.
6. **Duplicate retry:** Sink receives `Decision(A42)` again; write is idempotent.
7. **Task cancelled:** releases resources, produces no new outputs violating the contract.
8. **Stream completion:** account for unmatched records, without hanging indefinitely.

### Metrics Worth Observing

Track **tokens received/consumed/emitted** per port; **queue depth**, **in-flight firings**, input/output rates, data wait time, processing latency, error/timeout/retry counts, dropped tokens, and pending join counts. Propagating `traceId`/`orderId` helps correlate one input with multiple outputs or explain why an output did not appear.

## 12. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| Having an input token means the node definitely runs | May need more ports, guards, or resources | Write explicit firing rules |
| Consumption means deleting data in every framework | Futures can be observed by multiple stages | Consumption is per-runtime semantics |
| One input always yields one output | Filter, flatMap, batch, sink have different cardinalities | Specify input/output counts per firing |
| Fan-out means splitting tokens evenly | Broadcast and partition yield different results | Define distribution strategy |
| Having a queue solves overload | Finite queues fill up if inflow exceeds outflow | Use backpressure and in-flight limits |
| Emitted output means durable processing | Crashes can occur before commit or ack | Define durability/ack boundaries |
| Parallel scheduling always preserves order | Tasks can finish out of order | Choose per-key ordering guarantees |
| `CompletableFuture` already has backpressure | Futures represent results, not continuous source throttling | Add concurrency limits |
| `Flow.request(1)` means business work is done | Demand only says subscriber is ready for more | Separate demand, processing, and commit |

## 13. Self-Practice

**Exercise 1 — Token counting.** Node A emits 2 tokens per firing; node B takes 4 tokens and emits 1 token; node C takes 1 token. Starting from empty buffers, how many firings of A are needed for B to run the first time, and how many firings per node make up a minimal balanced cycle?

*Suggested answer:* A needs to run **2 times** to produce 4 tokens; B runs **1 time**, C runs **1 time**. One balanced cycle has vector `(2, 1, 1)`.

**Exercise 2 — Choosing an intake rule.** A node updates a dashboard whenever **either** the temperature or humidity stream gets a new value, using the latest value from both streams. Choose keyed join, `zip`, `merge`, or `combineLatest`?

*Suggested answer:* `combineLatest`, after both streams have provided at least one value. Keyed join is for matching records by key, `zip` pairs sequentially, and `merge` just interleaves events.

**Exercise 3 — Backlog growth.** A source produces 320 tokens/second, while the target node processes only 250 tokens/second. After 30 seconds, how much does the backlog grow if nothing is dropped, throttled, and rates stay constant?

*Suggested answer:* `(320 - 250) × 30 = 2,100` tokens. You need source throttling, increased capacity, or bounded buffers with an overflow policy.

**Exercise 4 — CompletableFuture.** Function `fetchDetails(Order)` returns `CompletableFuture<Details>`. If `orderFuture` has type `CompletableFuture<Order>`, use `thenApply` or `thenCompose` to obtain `CompletableFuture<Details>`?

```java
CompletableFuture<Details> details =
    orderFuture.thenCompose(this::fetchDetails);
```

*Explanation:* `thenCompose` flattens an asynchronous task. Using `thenApply` here would produce `CompletableFuture<CompletableFuture<Details>>`.

**Exercise 5 — Duplicate data.** A worker successfully saves `Decision(A42)` to the DB, but crashes before sending an ack. The message broker redelivers A42. State one way to prevent duplicate writes.

*Suggested answer:* Use a stable idempotency key, such as `orderId=A42` with a unique constraint or appropriate upsert/transaction; when re-receiving the event, you can detect the result was already written.

## Key Takeaways

**Dataflow execution semantics lie in firing conditions, how tokens are consumed, and how output tokens are emitted.** With SDF, fixed input/output rates allow static schedule and buffer sizing calculation; with dynamic dataflow and Reactive Streams, you additionally need cardinality rules, event joining, demand, and backpressure. `CompletableFuture` models one-shot result dependencies well, whereas `Flow` expresses continuous consume/emit protocols. For a pipeline to run correctly when concurrent or distributed, always clearly specify correlation keys, ordering, state, errors, processing acknowledgements, and overload policies.
