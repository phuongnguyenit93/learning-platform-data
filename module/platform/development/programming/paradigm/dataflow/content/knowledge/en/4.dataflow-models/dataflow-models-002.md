# Task-Based Models and Token-Based Models

In **dataflow programming**, a graph describes units of processing and how data or dependency relationships flow between them. Two common perspectives are the **task-based dataflow model** and the **token-based dataflow model**. Both aim to let work proceed only when required conditions are ready, but they differ in how execution units, firing conditions, and data lifecycles are represented.

This lesson belongs to the **Dataflow Models** chapter of the **DATAFLOW_PROGRAMMING** module. Within this scope, we use both models to design pipelines, join branches, schedule execution, control backpressure, and handle distributed processing; the Java examples use `CompletableFuture` and the Reactive Streams `Flow` API.

> **Core distinction:** In a task-based model, we typically ask "**which task has all its dependencies satisfied to run?**". In a token-based model, we typically ask "**which actor has enough tokens on its input ports to execute its next firing?**". These are two design perspectives, not mutually exclusive API standards: a single runtime can combine both.

## 1. Shared problem: processing orders with a graph

Suppose each order must be validated, priced, risk-assessed, and then the results joined to decide whether to persist the order.

```mermaid
flowchart LR
    S["Input order"] --> V["Validate"]
    V --> P["Price"]
    V --> R["Risk"]
    P --> J["Join"]
    R --> J
    J --> W["Persist"]
```

- `Validate` reads the order information and rejects invalid orders.
- `Price` calculates the price from the validated order.
- `Risk` checks risk based on the same order.
- `Join` waits for the corresponding results of both branches and combines them.
- `Persist` writes the result to storage.

The graph above does not specify whether a single processing run contains **one order**, **a batch of 1,000 orders**, or a **continuous stream of orders**. Nor does it specify how many times a node runs, whether data is buffered in channels, or whether an edge can carry multiple values at once.

Precisely these questions lead to the two ways of modeling execution.

## 2. Task-based dataflow model

### 2.1. Idea and unit of execution

In a task-based model, a **task** is a unit of work that can be dispatched for execution by a scheduler. The graph is typically described by:

- **Node:** a task or a unit of work that produces a result, such as pricing order A42.
- **Edge:** a dependency relationship, such as `Join(A42)` having to wait for `Price(A42)` and `Risk(A42)`.
- **Task result:** data produced by a completed task that can be passed to or accessed by dependent tasks.
- **Scheduler/executor:** the component deciding which thread or worker an eligible task will run on.

In a simple model with a directed acyclic graph (*DAG*), task `t` is ready if all required predecessor tasks have finished in the state required by the contract, such as **succeeded**. If `Pred(t)` is the set of required predecessors, we can write:

\[
ready(t) \iff \forall p \in Pred(t),\; success(p)
\]

This is an **illustrative rule** for tasks requiring all inputs to succeed, not a universal law for every task runtime. Some systems support OR branches, error-handling tasks, conditions, external triggers, or continuing when one branch fails.

### 2.2. What states does a task have?

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Ready: Dependencies satisfied
    Ready --> Running: Scheduled
    Running --> Succeeded: Completed
    Running --> Failed: Error occurred
    Pending --> Cancelled: Cancel
    Ready --> Cancelled: Cancel
    Running --> Cancelled: Cancel / cancellation confirmed
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Moving from `Ready` to `Running` can take time because the executor is out of threads, CPU is busy, concurrency limits are reached, or a worker is experiencing issues. "Dependencies satisfied" **does not guarantee** the task will run immediately, nor that it will succeed.

Some schedulers allow retries and create new execution attempts for the same logical work; the state diagram above only presents a typical task lifecycle.

### 2.3. DAG example for a single order

```text
Validate(A42)
     |
     +--> Price(A42) ----+
     |                   +--> Join(A42) --> Persist(A42)
     +--> Risk(A42) -----+
```

When `Validate(A42)` succeeds, both `Price(A42)` and `Risk(A42)` can become ready concurrently. `Join(A42)` only becomes ready after the results of **both branches** are available. This behavior maps very naturally to `CompletableFuture.thenCombine` or `allOf` in Java.

Here, "the result has been consumed" is usually just a way of saying the next task **uses** the previous task's result. For instance, both `Price` and `Risk` can read the same immutable `Order` object; `Validate`'s result does not vanish merely because one branch read it.

### 2.4. Task granularity

A task can be:

| Granularity | What does one task do? | Consequence |
| --- | --- | --- |
| Very fine | Processes a simple computation | High parallelism opportunity but large scheduling overhead |
| Per-record | Validates a single order | Easy to distribute, but must limit in-flight tasks |
| Per-batch | Validates 500 orders at once | Reduces overhead, may increase latency for the first record in the batch |
| Per-stage | Processes a pipeline segment | Easy to organize, but may reduce load-balancing capability |

**Each task firing once** is a common assumption in a DAG for a specific workflow. In practice, new tasks can be constructed dynamically, failed tasks retried, or the entire DAG re-run for the next batch. Thus, **task-based does not mean the graph is always static**, nor does it mean it is only for one-shot applications.

## 3. Token-based dataflow model

### 3.1. What is a token?

In a token-based model, data is represented by **tokens** moving or appearing on edges/channels. A node is usually called an **actor/operator**; each time the actor satisfies the conditions for receiving tokens, it performs a **firing**.

```mermaid
flowchart LR
    Q1["Input queue: A, B, C"] -->|"token"| F["Filter"]
    F -->|"valid tokens"| Q2["Output queue: A, C"]
```

A token can carry both a **payload** and metadata such as `orderId`, event timestamp, partition key, or processing trace. Depending on the model, a token can also represent a control signal, permission to run, or the presence of a value.

Unlike a DAG describing a single job, the same actor in a token-based pipeline can run **many times**, each time processing a new set of tokens. The actor graph can stay fixed while the number of tokens changes continuously.

### 3.2. Firing rule

An actor only fires when the model's conditions are met. Common conditions include:

1. At least `n` valid tokens are present on each required input port.
2. Matchable tokens are available, such as sharing the same `orderId`.
3. Business conditions (*guards*) evaluate to true, e.g., the order has not been cancelled.
4. Outputs have sufficient capacity or demand if the runtime requires reservation before processing.
5. The scheduler grants execution permission and the actor is still active.

**AND** rules (waiting for all ports) and **OR** rules (accepting from any port) differ fundamentally.

```text
Price(A42) ----->+
                 +----> Join by orderId ----> Decision(A42)
Risk(B51) ------>+

Not enough for Join(A42) or Join(B51) to run:
there is one token on each port, but the keys do not match.
```

If `Risk(A42)` arrives later, `Join(A42)` then has both matching tokens to produce `Decision(A42)`. Unmatched tokens must be held in state or a buffer and governed by timeout, expiration, or late-data handling policies.

### 3.3. Consuming tokens and producing new tokens

Suppose a `Normalize` actor has a **1 in → 1 out** contract:

```text
Before firing:
  input:  [RawOrder(A42), RawOrder(B51)]
  output: []

After first firing:
  input:  [RawOrder(B51)]
  output: [Order(A42)]
```

In a queue model, token `RawOrder(A42)` has been **removed from the input channel**, and a new token `Order(A42)` appears at the output. For a `Filter` actor, a firing may consume one token and **emit no tokens**. For an `ExpandLines` actor, one order can produce multiple tokens representing line items.

A firing is not necessarily an atomic transaction across all inputs and outputs in a real runtime. If a node takes a token and crashes before writing output, whether the token is replayed or lost depends on acknowledgment, storage, and recovery mechanisms.

### 3.4. Consumption/production rates in SDF

**Synchronous Dataflow (SDF)** is a token-based variant in which each firing consumes and emits a **fixed number of tokens** at its ports.

For example:

- Actor `A`: each firing emits 2 tokens.
- Actor `B`: each firing consumes 4 tokens from A and emits 1 token to C.
- Actor `C`: each firing consumes 1 token from B.

```mermaid
flowchart LR
    A["A: +2 tokens"] --> E["Buffer A→B"]
    E --> B["B: -4, +1"]
    B --> F["Buffer B→C"]
    F --> C["C: -1"]
```

For B to run once from an empty buffer, A must run **twice**. Then C runs once. A balanced cycle is `A, A, B, C`.

For an edge where the source emits `p` tokens per firing and the destination consumes `c` tokens per firing, firing counts `r_s` and `r_d` are balanced when:

\[
r_s p = r_d c
\]

In the example above, `2 \times 2 = 1 \times 4` on edge A→B. This is the basis for finding a repeating schedule (*static schedule*) and estimating buffer capacity in SDF.

Not every token-based pipeline is SDF: with `filter`, `flatMap`, keyed joins, or time windows, emitted token counts can depend on data and change between firings. SDF formulas should not be used to conclude that all streams have fixed rates.

## 4. Two perspectives on the same system

Consider three orders `A42`, `B51`, `C63` arriving at different times.

### 4.1. Task-based view

One can create a DAG per order or per batch. When a new order arrives, the system adds tasks:

```text
Validate(A42) --> Price(A42) --+
               \-> Risk(A42) --+--> Join(A42)

Validate(B51) --> Price(B51) --+
               \-> Risk(B51) --+--> Join(B51)

Validate(C63) --> Price(C63) --+
               \-> Risk(C63) --+--> Join(C63)
```

The **unit of tracking** is the task and its completion status. The scheduler answers: "Is `Risk(B51)` ready yet?", "Which dependencies is `Join(A42)` still waiting on?".

This approach suits jobs with clear boundaries, async steps with one-time results, batch processing, or workflows where dependencies are known when creating tasks.

### 4.2. Token-based view

One can create **a fixed set of actors** and let tokens for the three orders pass through:

```mermaid
flowchart LR
    S["Order source"] -->|"A42, B51, C63"| V["Validate"]
    V -->|"Order token"| P["Price"]
    V -->|"Order token"| R["Risk"]
    P -->|"Price token"| J["Keyed join"]
    R -->|"Risk token"| J
    J -->|"Decision token"| K["Sink"]
```

The **units of tracking** are tokens, buffers, and each actor's state. The scheduler or runtime asks: "Which tokens remain on `Price`'s input port?", "Is the output buffer full?", "Where is `Join` waiting for `Risk(A42)`?".

This approach is natural for long-lived event streams, keyed processing, windowing, and operation when producers and consumers run at different speeds.

### 4.3. A processing time example

Suppose `Price(A42)` takes 120 ms and `Risk(A42)` takes 300 ms.

| Event | Task-based | Token-based |
| --- | --- | --- |
| A42 arrives | Create/run `Validate(A42)` | `Order(A42)` enters `Validate` port |
| Validate finishes | Trigger two dependent tasks | Emit A42 token to both branches per broadcast contract |
| Price finishes after 120 ms | `Price(A42)` completes and publishes result | Token `Price(A42)` is emitted to `Join` channel |
| Risk not yet finished | `Join(A42)` lacks dependencies | `Join` is still missing token `Risk(A42)` |
| Risk finishes after 300 ms | `Join(A42)` can run | `Join` has a matching pair of A42 tokens to fire |
| Source emits B51 next | Can create new DAG/tasks concurrently | Token B51 continues through the same actors |

The table assumes both branches start at the same time and ignores overhead and queue wait times; 120 ms and 300 ms are **illustrative examples**. Both models can run in parallel and produce equivalent results if the contracts are sound.

## 5. Core comparison table

| Aspect | Task-based | Token-based |
| --- | --- | --- |
| Activated unit | Task or unit of work | Actor firing when enough tokens arrive |
| Typical condition | Task dependencies are satisfied | Tokens on input ports satisfy firing rule |
| Tracked objects | Tasks, dependencies, futures, completion states | Tokens, channels, buffers, actor state |
| Value passing | Tasks receive dependency results; possibly via futures | Tokens emitted/received via channels or data state |
| Lifecycle | Task has pending/running/completed states | Actor usually lives across many firings; tokens arrive over time |
| Unit of parallelism | Multiple ready tasks | Multiple actors or firings/partitions |
| Buffering level | Usually managed via task queues/results/in-flight limits | Buffers/channels and token waiting state are primary design elements |
| Backpressure | Limit in-flight tasks, executors, queues, semaphores | Demand/credit, bounded channels, block/drop per contract |
| Failures | Task fails; dependent tasks handle per policy | Firing/token fails; error stream, retry, dead-letter, terminal signal |
| Joining branches | `allOf`, `thenCombine`, dependency barriers | `zip`, keyed join, window, firing on sufficient tokens |
| Example APIs | `CompletableFuture`, task DAG schedulers | Actors/channels, `Flow.Publisher/Subscriber`, streaming engines |
| Especially suited for | Batch jobs, single-result workflows, complex dependency DAGs | Event streaming, continuous pipelines, data-driven actors |

**Two misconceptions to avoid:** a task-based model does not require running only once for the entire lifetime of an application; a token-based model does not require running distributed or asynchronously. The two models can also be **nested**: a token-processing actor spawns asynchronous tasks, then emits a token when the tasks complete.

## 6. Scheduling and level of parallelism

### 6.1. Task scheduler

With a DAG, the scheduler can maintain a set of eligible `Ready` tasks and submit them to a thread pool:

```text
Ready queue: [Price(A42), Risk(A42), Validate(B51)]
                       |
                       v
              Executor / workers
                       |
              complete / fail
                       |
              update dependent tasks
```

If `Price(A42)` and `Risk(A42)` do not depend on each other, they can run simultaneously. If the executor only has one thread, they still have to run sequentially even though **the graph allows parallelism**.

**Concurrency is a combined property of the graph, resources, and scheduler**. A diagram with two branches does not automatically speed up execution if both contend for the same DB lock or run on a saturated executor.

Some schedulers prioritize the *critical path*, while others optimize throughput, fairness, or data locality in distributed environments. Schedule choices can change completion times while preserving the same dependency relationships.

### 6.2. Actor scheduler

With token-based actors, the scheduler can pick **enabled** actors (those with enough tokens) and execute one or more firings:

```text
Queue Validate→Price: [A42, B51]
Queue Validate→Risk:  [A42, B51]

Enabled actors: [Price, Risk]
    Price  consumes A42 -> emits Price(A42)
    Risk   consumes A42 -> emits Risk(A42)
    Join   consumes A42 pair -> emits Decision(A42)
```

If an actor has shared state, running two firings concurrently must handle state access safely. One option is to process sequentially per `orderId` key and in parallel across different keys.

### 6.3. Fairness, ordering, and state

Both models must decide:

- Does arrival order need to be preserved per port, per partition, or system-wide?
- Can firings or tasks execute concurrently?
- Does a slow task block subsequent records?
- Should important events be prioritized, starvation bounded, or deadlines enforced?
- In stateful cases, who owns state, who has update rights, and when do results take effect?

For example, two tokens `UpdateBalance(A42, +100)` and `UpdateBalance(A42, -60)` must be ordered according to business rules. If both run concurrently against an unsynchronized mutable variable, either model can produce a race condition.

## 7. Input/output guarantees and stream joining

### 7.1. Describing completion conditions of a task

A task can:

- Return a successful result.
- Complete exceptionally and fail dependent stages.
- Be cancelled or expire.
- Spawn additional tasks if the workflow allows dynamic expansion.
- Have side effects, such as updating a database.

A task result **is not implicitly discarded** when a dependent task reads it; this is especially clear when one `CompletableFuture<T>` has multiple dependent stages.

### 7.2. Describing token cardinality

An actor can have relationships such as:

| Contract | Tokens consumed / emitted | Example |
| --- | --- | --- |
| Map | `1 → 1` | Normalize name |
| Filter | `1 → 0 or 1` | Filter out invalid orders |
| Flat-map | `1 → 0..N` | Split an order into line items |
| Batch | `N → 1` | Group N samples to compute average |
| Fan-out | `1 → multiple branches` | Send the same order to Price and Risk |
| Sink | `1 → 0` | Write results, send separate ack if applicable |

Never assume one input token always produces exactly one output token. With variable-output actors, buffering, timeouts, and termination policies are generally harder to reason about than in a static SDF model.

### 7.3. Keyed joins and windows

A token may arrive late or never arrive. The `Join` input port needs to know:

- **Correlation key:** use `orderId` to match the right order.
- **Join strategy:** wait for all branches, wait for one branch, or update with the latest value.
- **Timeout / window:** how long to keep incomplete elements?
- **Late events:** drop, update the result, or route to a separate handling channel?
- **Duplicate events:** re-emit decision, deduplicate, or amend state?

Suppose `Price(A42)` arrives 15 seconds before `Risk(A42)`. A task-based model can wait on the risk future; a token-based model can hold `Price(A42)` in a keyed buffer. Both must have a policy when `Risk(A42)` never appears.

## 8. Backpressure: where does congestion happen?

Suppose the source rate is `\lambda = 400` orders/second, while the validation step processes only `\mu = 250` orders/second. Under steady load, the backlog grows by:

\[
\Delta Q = (\lambda - \mu)\, t
\]

After 20 seconds, the theoretical backlog increases by `(400 - 250) \times 20 = 3,000` orders if the source is not throttled, nothing is dropped, and capacity is not scaled.

### 8.1. In task-based systems

If you keep creating a `CompletableFuture` and submitting a `Runnable` for every order without limits, pending tasks and memory can grow unboundedly. Common mechanisms include:

- **Bounded executor queue:** limit queued work; when full, require a mechanism to reject or block the source.
- **Semaphore / in-flight limit:** allow only a fixed number of orders to be processed concurrently.
- **Batching:** group work when acceptable for latency requirements.
- **Admission control:** reject or defer inputs when the system is saturated.

Limiting thread count **does not mean** the work queue is also bounded. You must inspect what queue type the executor actually uses and who is responsible for throttling the source.

### 8.2. In token-based systems

Tokens can accumulate in buffers between actors, or in join-waiting state. Common mechanisms include:

- **Demand/credit:** downstream requests how many tokens it wants, and upstream emits only within that limit.
- **Bounded buffer:** buffer has fixed capacity; when full, producer waits or applies an overflow policy.
- **Drop/coalesce/latest:** discard or merge events if losing intermediate states is acceptable.
- **Partitioning:** shard tokens by key to increase throughput.
- **Durable broker:** persist events via a queue, requiring ack, retry, and cleanup rules.

A large queue only absorbs short-term spikes; if the **long-term** input rate exceeds consumption rate, the queue will fill up.

### 8.3. Backpressure differs from business completion acknowledgment

In Reactive Streams, `request(n)` expresses demand to receive more elements. It **does not confirm** that data has been saved to a DB or that business work has committed. In distributed systems, signals for received, processed, acknowledged, and durably stored are distinct levels.

## 9. Java 17 example: task-based with `CompletableFuture`

The code builds a DAG processing **one order**. The pricing and risk branches run independently after validation; `thenCombine` joins them when both succeed.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class TaskBasedDataflow {
    record Order(String id, int quantity) {}
    record Price(String orderId, long amountInCents) {}
    record Risk(String orderId, boolean reviewRequired) {}
    record Decision(String orderId, long amountInCents,
                    boolean reviewRequired) {}

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            CompletableFuture<Order> validate =
                CompletableFuture.supplyAsync(() -> {
                    Order order = new Order("A42", 3);
                    if (order.quantity() <= 0) {
                        throw new IllegalArgumentException("Invalid quantity");
                    }
                    return order;
                }, pool);

            CompletableFuture<Price> price = validate.thenApplyAsync(
                order -> new Price(
                    order.id(),
                    order.quantity() * 1_500L
                ),
                pool
            );

            CompletableFuture<Risk> risk = validate.thenApplyAsync(
                order -> new Risk(
                    order.id(),
                    order.quantity() >= 10
                ),
                pool
            );

            CompletableFuture<Decision> joined =
                price.thenCombine(risk, (p, r) -> {
                    if (!p.orderId().equals(r.orderId())) {
                        throw new IllegalStateException("Order mismatch");
                    }
                    return new Decision(
                        p.orderId(),
                        p.amountInCents(),
                        r.reviewRequired()
                    );
                });

            Decision result = joined
                .orTimeout(5, TimeUnit.SECONDS)
                .join();

            System.out.println(result);
        } finally {
            pool.shutdown();
        }
    }
}
```

Expected output:

```text
Decision[orderId=A42, amountInCents=4500, reviewRequired=false]
```

**Reading as a task graph:**

1. `validate` is the first task, emitting `Order` upon completion.
2. `price` and `risk` depend on `validate`, so neither computes before the order is validated.
3. `price` and `risk` can become ready concurrently; the executor decides which threads run them.
4. `joined` is a task with two required dependencies and only produces `Decision` when both futures succeed.
5. If `validate` fails, success-path stages depending on it do not run; the final result can complete exceptionally.

`CompletableFuture` fits here because each task needs a **one-time result**. This is not a long-lived streaming protocol. `orTimeout` bounds how long we wait for the result but does not automatically cancel I/O already running in background threads. If used for many concurrent orders, admission control must be added to cap active futures, tasks, and connections.

## 10. Java 17 example: token-based with Reactive Streams `Flow`

Java `Flow` models `Publisher<T>` (emits items), `Subscriber<T>` (consumes), and `Subscription` (throttles). `Flow.Processor<T,R>` both receives and emits, making it suitable for describing a **token-transforming actor**.

The simple example below creates an integer token source and a `DoubleActor`. Each time it receives `onNext(n)`, the actor emits `2 × n` via its publisher. The final receiver requests items one at a time with `request(1)`.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class TokenBasedDataflow {
    static final class DoubleActor extends SubmissionPublisher<Integer>
            implements Flow.Processor<Integer, Integer> {
        private Flow.Subscription upstream;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            upstream = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer token) {
            try {
                submit(Math.multiplyExact(token, 2));
                upstream.request(1);
            } catch (RuntimeException failure) {
                upstream.cancel();
                closeExceptionally(failure);
            }
        }

        @Override
        public void onError(Throwable error) {
            closeExceptionally(error);
        }

        @Override
        public void onComplete() {
            close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> source =
                    new SubmissionPublisher<>();
             DoubleActor actor = new DoubleActor()) {

            actor.subscribe(new Flow.Subscriber<Integer>() {
                private Flow.Subscription sub;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    sub = subscription;
                    subscription.request(1);
                }

                @Override
                public void onNext(Integer token) {
                    System.out.println("Received: " + token);
                    sub.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    done.countDown();
                }

                @Override
                public void onComplete() {
                    done.countDown();
                }
            });

            source.subscribe(actor);
            source.submit(1);
            source.submit(2);
            source.submit(3);
            source.close();

            if (!done.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Stream did not finish");
            }
        }
    }
}
```

Expected output:

```text
Received: 2
Received: 4
Received: 6
```

**Reading as a token graph:** the same `DoubleActor` sequentially processes tokens `1`, `2`, `3` and emits `2`, `4`, `6`. It does not create a separate task DAG per token in application code. One `onNext` corresponds to one token processing step; the actor can remain alive for the entire duration the source is active.

**Limitations to understand:** `SubmissionPublisher` has a bounded buffer and `submit` can block when the buffer is full. Using `request(1)` illustrates demand, not a guarantee that each `submit` only runs after the subscriber **durably finishes business work**. The example runs in a single process and does not provide checkpointing, disk replay, or system-wide exactly-once processing. In real applications, cancellation, timeouts, callback errors, buffer management, and actor lifecycles must all be addressed.

### Does token-based have to use `Flow`?

No. `Flow` is a Java API supporting a **demand-driven event transmission protocol**. Token-based dataflow can also be implemented with queues between actors, message channels, actor runtimes, or stream processing engines. Conversely, a token-based engine can use an internal task scheduler to execute individual firings. The difference lies in **how processing conditions are modeled**, not in the library name.

## 11. When the system fails or runs distributed

Regardless of the chosen model, if a task or actor performs I/O, you must distinguish:

- **Input received:** the task has its parameters or the actor has taken the token.
- **Logic processed:** transformation finished, output may have been created.
- **Written/committed:** state or side effect has been durably persisted.
- **Acknowledged:** upstream knows it can drop the work/data from pending storage per contract.

Suppose a worker writes `Decision(A42)` successfully, then crashes before sending an ack. If the source replays A42, the system may write a duplicate unless an **idempotency key** or appropriate transactional mechanism is in place.

| Situation | Task-based typically considers | Token-based typically considers |
| --- | --- | --- |
| Task/firing failure | Task failure and how dependent tasks handle it | Where failed tokens go; whether retry or error channel exists |
| Worker stops mid-way | Reschedule task, save work checkpoint | Token redelivery, restore buffer/actor state |
| Failure after side effect | Is retrying the task safe | Does replaying the token cause duplicate side effects |
| Branch waits forever | Task timeout or future never completes | Token stuck in keyed join/window |
| Work cancellation | Cancel task, future, associated I/O | Cancel subscription, close channel, clean up tokens/state |
| Source too fast | Bounded task queue, in-flight limit | Demand, channel capacity, token buffering |

**Exactly-once** should only be claimed within the scope where the source, state, commit mechanism, and sink actually coordinate to guarantee it. A future or an `onNext` call does not by itself provide an exactly-once guarantee.

## 12. Hybrid model: tasks and tokens working together

In real-world systems, the boundary can look like this:

```mermaid
flowchart LR
    S["Publisher: events"] --> A["Token-receiving actor"]
    A -->|"spawns work"| T1["API-calling task"]
    T1 --> T2["Result-processing task"]
    T2 -->|"emits token"| B["Output publisher"]
    B --> K["Subscriber / Sink"]
```

For example: an actor receives `OrderEvent(A42)`, opens an async job querying the customer profile via `CompletableFuture`, and then emits `EnrichedOrder(A42)` when the future completes.

In a hybrid model, there must be a policy **limiting the number of concurrently running tasks**. If every token immediately triggers an HTTP request with no limit, upstream requests can overwhelm external services even when token output has backpressure.

A possible design:

1. The subscriber only requests more tokens when task slots are available.
2. Each token holds one slot until the asynchronous task completes.
3. Results are emitted downstream according to demand or into a bounded buffer.
4. On error handling, the slot is released; the token is flagged as failed, retried, or routed to a dead-letter channel.
5. If ordering by `orderId` must be preserved, out-of-order completed results are reordered per policy.

This approach combines **expressing dependencies with futures** and **throttling sources with tokens**, but easily goes wrong if future completion is confused with downstream result commitment.

## 13. Which model to choose for your problem?

Start from the nature of the inputs and the unit that needs tracking:

| Scenario | Reasonable starting point | Why |
| --- | --- | --- |
| Processing a file through multiple fixed steps | Task-based DAG | Dependencies between stages are clear |
| Running CI/build: compile → test → package | Task-based DAG | Easy to see finished tasks and waiting tasks |
| Calling two APIs in parallel, joining one result | `CompletableFuture` / task graph | Two one-off results, clear join |
| Receiving continuous sensor events | Token-based streaming | Actor handles many events and needs throttling |
| ETL by time windows or keys | Token-based / stream engine | Needs keyed state, windows, late events |
| Async order pipeline, continuous source | Hybrid model | Streaming in/out, async I/O tasks in between |
| Large-scale iterative graph computation | Depends on runtime; task, token, or hybrid | Dependencies, loops, and state determine the choice |

These are **design suggestions**, not rigid constraints. A sensor-processing system can still run tasks over batches; a work DAG can also be dynamically generated from events.

### Five questions before choosing

1. **What triggers processing?** A dependency completing or one/a set of tokens arriving at ports?
2. **What is the unit to track?** A one-off completed task, a record, a batch, or a window?
3. **Are state and ordering involved?** Is each record independent or must it be joined by key?
4. **What happens when load increases?** Where are task queues or token buffers bounded?
5. **Where are errors, retries, and acknowledgments accounted for?** After logic processing, after output emission, or after commit?

Answering these five questions helps choose the right boundary between a task graph, a token pipeline, and a hybrid mechanism.

## 14. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Task-based is always sequential | Independent tasks can run in parallel |
| Token-based is always faster | Depends on runtime, granularity, load, buffers, and scheduling |
| Task-based cannot be used for streaming | Tasks can be spawned per event/batch or combined with actors |
| Token-based forces every token to fire immediately once | Can wait for multiple tokens, windows, guards, or resources |
| Multiple outgoing arrows mean tokens are physically copied | Broadcast, partitioning, and load balancing have different semantics |
| Same data type means they can be joined | Also need matching correlation key, timing, and error rules |
| `CompletableFuture` handles backpressure automatically | Need to cap in-flight tasks/futures |
| `Flow.request(n)` means n events are committed | Demand is only the capacity to receive more per subscription |
| Token leaving the queue means business work succeeded | Need ack/commit/retry policies and recovery |
| The two models cannot be combined | An actor can spawn tasks, and completed tasks can emit tokens |

## 15. Practice and self-check

### Exercise 1: Reading a task DAG

Given `FetchUser`, `FetchOrders`, and `GenerateReport`. The first two tasks are independent; the report task needs both results. Describe the condition under which `GenerateReport` runs.

*Hint:* `GenerateReport` is only ready after both `FetchUser` and `FetchOrders` complete in the contractually required state (usually success). `thenCombine` or `allOf` in Java can express this dependency.

### Exercise 2: Counting SDF tokens

Actor A emits **3** tokens per firing; actor B consumes **2** tokens from A per firing. Find the smallest positive firing counts `r_A` and `r_B` that balance the edge.

*Hint:* Solve `3r_A = 2r_B`, giving `r_A=2` and `r_B=3`. In this cycle, A emits 6 tokens and B consumes 6 tokens.

### Exercise 3: Out-of-order token arrival

`Price(A42)`, `Price(B51)`, `Risk(B51)`, `Risk(A42)` arrive in that exact order. If `Join` simply takes one token from each port in arrival order, what can go wrong?

*Hint:* It can pair `Price(A42)` with `Risk(B51)`. Use a keyed join on `orderId` to wait for the right pair.

### Exercise 4: Estimating backlog

The source emits 600 events/second; the consumer processes 450 events/second; ignore jitter and assume no drops or throttling. How much does the buffer grow after 12 seconds?

*Hint:* `(600 - 450) \times 12 = 1,800` events. Need backpressure, increased processing capacity, or input admission limits.

### Exercise 5: Designing a hybrid model

A system receives continuous events. For each event, it calls an external API to fetch enrichment data and then emits the result. The API allows at most 20 concurrent requests. What mechanism should be chosen?

*Hint:* Use publisher/subscriber for the event stream, tasks/futures for async requests, and a semaphore or bounded in-flight limit of 20. Only pull new events when resources are available or use bounded buffers; ensure slots are released on both success and error paths.

### Exercise 6: Evaluating a retryable system

A worker writes a record to the database and crashes before sending ack. The event is replayed. Does either the task-based or token-based model automatically prevent duplicate writes?

*Hint:* **Neither model guarantees this automatically.** You need an idempotency key, transactions, or proper commit/reconciliation mechanisms at the side-effect boundary.

## Conclusion

**Task-based dataflow** emphasizes dependencies and **task** lifecycles: a task is scheduled when predecessor conditions are met. **Token-based dataflow** emphasizes the flow of **data elements**: an actor fires when enough tokens and conditions are satisfied, then consumes/emits tokens per contract. Both support parallelism; practical differences lie in work granularity, state representation, load throttling, and error handling.

When building pipelines with `CompletableFuture` or Reactive Streams, explicitly define **firing conditions, input/output data volumes, branch joining rules, resource limits, ordering, and acknowledgment rules**. Those constraints determine whether the system operates correctly when data arrives fast, slow, unevenly, or requires reprocessing.
