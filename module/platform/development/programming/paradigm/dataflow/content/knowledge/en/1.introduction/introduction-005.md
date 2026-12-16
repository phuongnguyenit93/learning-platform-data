# When Is Data Ready to Trigger a Computation?

In **dataflow** programming, a computation is triggered when the data it depends on has arrived and satisfies that computation's input-acceptance rules. We do not need to issue manual commands like "run step B immediately after step A" if dependencies are clearly described in the graph. However, **data arrival**, **readiness to execute**, and **actually being scheduled to run** are three distinct moments in time.

This lesson belongs to the *Introduction* section of **DATAFLOW_PROGRAMMING**. The concepts of data streams, dependency graphs, and firing times will form the foundation for pipeline design, stream joining, scheduling, backpressure, distributed processing, and implementations using `CompletableFuture` or Reactive Streams.

## 1. From Statement Order to Data Readiness

Suppose we need to generate an invoice for an order. The system must have both **order details** and **customer information** to calculate the discount rate. The two data-loading operations can proceed in parallel; the invoice calculation can begin only when both corresponding results are available.

```mermaid
flowchart LR
    S[Receive invoice request] --> A[Load order]
    S --> B[Load customer]
    A --> C[Calculate invoice]
    B --> C
    C --> D[Create notification]
```

Boxes represent **processing nodes** (operators/tasks); arrows represent **data dependencies**. In this example, `Calculate invoice` has two mandatory inputs. If the order finishes loading while the customer has not, the node must still wait. Conversely, once both are ready, it becomes a *runnable* task.

The dataflow perspective lets us express execution **conditions** rather than fixing a single sequence. In many systems, the "graph" can be a DAG (directed acyclic graph); in systems with loops, feedback cycles also require initial state or tokens to avoid waiting forever.

## 2. Three Moments to Distinguish

1. **Data arrival:** a source emits an event, returns a result, or sends an item to a node's input.
2. **Node readiness / firing condition:** the node's rule is satisfied; for example, both mandatory inputs hold values for the same request.
3. **Node execution start (scheduling/execution):** the runtime allocates a processing thread, resources, and permission to emit results to the node. This moment may be later than readiness if the scheduler is busy, queues are full, or downstream lacks demand to receive data.

The condition of a two-input join node keyed by `k` can be described as:

\[
\operatorname{ready}(v,k)=\operatorname{available}(A,k)\land\operatorname{available}(B,k)
\]

This expression **applies only to operations requiring both A and B**. It is not a universal rule for every dataflow operator. A `merge` node, for example, can process immediately when *either* input has an item; a time-window operator may need to wait for a window-close signal.

In addition, "ready" usually refers to **data availability conditions**. A malformed record may satisfy input arrival yet be rejected by business validation when executed. Good design must specify *firing rules*, *validation rules*, and *error-handling rules*.

## 3. Common Firing Rules

Not every node waits for all streams to finish. The exact rule depends on the operator type:

| Node type | When can the node process? | Example |
| --- | --- | --- |
| `map` / single-input transform | When one input item is available and capacity allows | Convert currency for each transaction |
| `merge` / stream union | Whenever any input stream emits an item | Combine logs from two services |
| `zip` | When each input has **one unpaired item** to form a pair | Pair the `i`-th element of A with the `i`-th element of B |
| `combineLatest` | After **each input has emitted at least one value**, after which any new update can trigger | Recompute UI from latest price and exchange rate |
| Keyed `join` | When records **match on the same key** per join condition and time policy | Join orders with customers by `customerId` |
| `allOf` / barrier | When **all required tasks** complete successfully to produce an aggregate result | Wait for three independent checks |
| Streaming window | When the window's emission condition is met: count, processing time, watermark, or system trigger | Aggregate transaction counts in a 1-minute window |

**Note on `zip`:** a pair of items makes sense only if the ordering of the two streams truly corresponds. For data arriving asynchronously by `orderId`, joining by key is usually more accurate than pairing by position. With `combineLatest`, an input value may be the **most recent** rather than produced at the exact same moment; freshness requirements should be made explicit.

### Example: Why Is "Both Streams Have Data" Not Enough?

Suppose two streams return data as follows:

| Time | Order stream | Payment info stream | Can order `O-10` complete? |
| --- | --- | --- | --- |
| 10:00:00 | Receive `O-10` | No data yet | Not yet |
| 10:00:01 | — | Receive payment for `O-11` | Not yet: wrong key |
| 10:00:03 | — | Receive payment for `O-10` | Yes: matching key pair ready |

At 10:00:01, **each stream has data**, yet there is no matching pair to execute the computation for `O-10`. The runtime or application must store pending state by key, manage data time-to-live, and handle cases where the matching record never arrives.

## 4. Batch Dataflow and Continuous Dataflow Have Different Conditions

### Batch Processing or Finite Task DAGs

Each node typically represents a task that produces one result. Downstream nodes wait for the required predecessor tasks to finish. Once nodes A and B have provided their results, C can execute. This model is commonly seen in build systems, parallel computing, workflows, and `CompletableFuture`.

```text
Load data A ───┐
               ├──> Aggregate C ──> Output result D
Load data B ───┘

At t1: A finishes, B not finished  -> C not ready
At t2: A and B finish              -> C ready
At t3: executor picks up task C    -> C actually runs
```

**Completion** here must be understood by status: succeeded, failed, or canceled. If a mandatory input fails, the system typically propagates the error downstream or executes a fallback branch; it should not wait for a successful value that will never exist.

### Streaming Processing

A node can execute **many times**, once per item, per matching pair, or per window. Streams often have no "whole-stream end" because events keep arriving. Therefore, waiting for **the entire stream to end** before running `map` or `merge` defeats the purpose of streaming.

For stateful streaming, you must explicitly define:

- **Trigger unit:** a single event, a pair of events with the same key, or an eligible window?
- **Correlation key:** which data belongs to the same order, user, or session?
- **Time policy:** use *event time* or system *processing time*?
- **Emission:** emit immediately, emit on every update, wait for a watermark, or wait for a specific trigger?

For example, when counting visits in an event-time window `12:00–12:01`, a system might wait for the **watermark** to pass the window end before emitting the main result. A watermark is an estimate of event-time progress; how late events, result updates, and window closing are handled depends on each framework's policy.

## 5. Implementing with `CompletableFuture` in Java

`CompletableFuture` models a result that will appear in the future. Combinators let you describe dependencies without writing polling loops checking "is it done yet?". The Java 17 example below runs two independent loading steps and computes the invoice once **both** complete successfully.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataReadyDemo {
    record Order(String id, String customerId, long amountVnd) {}
    record Customer(String id, boolean vip) {}
    record Invoice(String orderId, long amountVnd) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            // Two independent branches: can run concurrently.
            CompletableFuture<Order> orderReady =
                CompletableFuture.supplyAsync(
                    () -> new Order("O-42", "C-7", 200_000), executor);

            CompletableFuture<Customer> customerReady =
                CompletableFuture.supplyAsync(
                    () -> new Customer("C-7", true), executor);

            // Triggered only when both futures complete successfully.
            CompletableFuture<Invoice> invoiceReady =
                orderReady.thenCombineAsync(customerReady, (order, customer) -> {
                    if (!order.customerId().equals(customer.id())) {
                        throw new IllegalArgumentException("Mismatched customer ID");
                    }
                    long total = customer.vip()
                        ? order.amountVnd() * 90 / 100
                        : order.amountVnd();
                    return new Invoice(order.id(), total);
                }, executor);

            // This step depends only on the result of invoiceReady.
            CompletableFuture<String> messageReady =
                invoiceReady.thenApply(invoice ->
                    "Invoice " + invoice.orderId() + ": "
                    + invoice.amountVnd() + " VND");

            // join() at the end is only for this sample program to wait and print the result.
            System.out.println(messageReady.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Output:

```text
Invoice O-42: 180000 VND
```

The completion times of the two branches may differ, but `thenCombineAsync` guarantees the combining function is submitted for execution only after both required results are ready. There is no manual `while` polling loop and no `join()` inside tasks waiting on one another. When a future fails, the combined future completes in an error state; `exceptionally`, `handle`, or `whenComplete` can be used to implement the appropriate error policy.

Three common operations to distinguish:

| API | Dependency relationship | When is the next step eligible? |
| --- | --- | --- |
| `thenApply(f)` | One result → transform into another result | Previous future completes successfully |
| `thenCombine(other, f)` | Two independent results → one result | Both futures complete successfully |
| `thenCompose(f)` | First result determines the second future | First future produces a value to build the dependent task, then waits for that task to finish |

For example, if you **must read the order first to learn `customerId`** before loading the customer, that is a sequential dependency suited for `thenCompose`, rather than launching the customer query eagerly up front. Using the `Async` variants with an `Executor` also lets you control where work is scheduled; it does not change the required data conditions.

## 6. Streaming: Readiness Also Depends on Downstream Capacity

In Reactive Streams, data signals from upstream and **demand** from downstream both affect whether data is forwarded. The subscriber sends `request(n)` to advertise the maximum number of additional items it is ready to receive. Upstream must respect the requested demand; this is the foundational mechanism of **backpressure**.

```mermaid
flowchart LR
    P[Publisher: produce events] -->|onNext when demand exists| O[Operator: transform]
    O -->|onNext when demand exists| S[Subscriber: write results]
    S -.->|request n| O
    O -.->|request m| P
```

An item may **already have been produced** at the source yet not forwarded to the next step because downstream has not requested more or a buffer queue is full. Therefore, separate the condition "enough data for the computation" from "the system can currently accept or run the computation." Depending on the framework and operators, data may be buffered, upstream slowed down, or a drop/error strategy applied on overload. Do not assume every framework can buffer infinite events.

In real systems, the right question is not only **"has data arrived?"**, but **"has the right data arrived, is it sufficient per the node's rules, and does downstream have capacity to accept the result?"**

## 7. Situations That Cause Computations to Wait or Run Incorrectly

| Situation | Risk | Design approach |
| --- | --- | --- |
| One branch never returns a result | Join node waits forever, holding data in memory | Set timeouts, TTLs, and a missing-data branch |
| Results arrive but with different keys | Mismatched customer, order, or session | Use correlation keys and validate keys before computing |
| Duplicate or out-of-order records | Double processing or overwriting newer state with older values | Define deduplication, ordering, versioning, and idempotency rules |
| Late-arriving events | Wrong window results or changes after emission | Use watermarks, lateness policies, and result updates if needed |
| A computation throws an error | Dependent chain stalls or error propagates | Define retries, fallbacks, dead-letter handling, or failure states |
| Unbounded queue growth | Rising latency, out-of-memory errors | Enforce demand, buffer limits, and resource caps |
| Dependency cycle without initial data | Nodes wait on each other indefinitely | Provide initial tokens/state or redesign the cycle |

Do not use continuous **polling** to check whether data is ready if the runtime already offers completion/callback/subscription mechanisms. Composing futures or subscribing to events usually expresses dependencies more clearly and avoids wasting CPU. In distributed systems, you must also consider duplicate delivery, state persistence, checkpoints, and failure recovery; when data is considered "ready" must align with those recovery policies.

## 8. How to Audit Firing Rules in a Pipeline

Before implementing a processing node, answer these in order:

1. **What are the mandatory inputs?** One item, all branches, or a dataset within a defined interval?
2. **How are they correlated?** Stream position, identifier key, version order, or event time?
3. **What event marks sufficient data?** A new value, future completion, matched key pair, or a watermark crossing a boundary?
4. **What if data never arrives, arrives late, or fails?** How long to wait, fail, skip, or emit provisional results?
5. **Once data is sufficient, can it run immediately?** Does the executor have resources, does downstream have demand, what are the buffer bounds?
6. **How many times is output emitted?** Once for the whole task, once per item, or multiple updates within a window?

When observing a system, you can measure the delay from when the last required piece of data arrives to when the node starts running, processing duration, queue depth, number of records awaiting joins, and timed-out event counts. These metrics help separate **waiting for data** from **waiting for resources**, two causes that require different fixes.

### Practice Exercises

**Question 1.** A and B are two independent futures. A completes at 09:00:01, and B completes at 09:00:04. Can computation C using `A.thenCombine(B, ...)` start before 09:00:04?

*Answer:* No. C only has enough data once both A and B complete successfully. Even though data is sufficient at 09:00:04, when C actually executes still depends on the scheduler.

**Question 2.** Two event streams carry orders and payments. Order `O-1` arrives first, payment `O-2` arrives next. Can the confirmation step for `O-1` be triggered?

*Answer:* No, if confirmation requires a payment matching `orderId`. Order `O-1` must be stored until the payment for `O-1` itself arrives, or a timeout/missing-data policy applies.

**Question 3.** A publisher has data available, but the subscriber has not sent `request(n)` with `n > 0`. May the publisher send `onNext` exceeding granted demand?

*Answer:* No, per the Reactive Streams contract. The source must wait for appropriate demand or apply designed source-control/buffering mechanisms; it must not push items beyond what has been requested.

## Key Takeaways

**Data triggers a computation when it satisfies that computation's own dependency rules.** For batch DAGs, this is typically the completion of predecessor tasks. For streaming, it may be a new item, a same-key pair, a set of latest values, or a window trigger. And even when **data is already sufficient**, actual execution speed still depends on the scheduler, resources, and backpressure. Separating these layers of conditions properly helps you design pipelines that are both semantically sound and operationally stable.
