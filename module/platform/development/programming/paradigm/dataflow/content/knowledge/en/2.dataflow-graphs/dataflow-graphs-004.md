# Edges as Dependency Relationships and Transmission Channels

In dataflow programming, a **node** represents a task or transformation; an **edge** connects nodes and specifies what must pass from one task to another. Two ways of reading an edge are particularly important:

- **Dependency relationship:** The target node must wait for a result or signal from the source node before it is allowed to execute.
- **Transmission channel:** The source node emits data and the target node receives data through a communication mechanism, potentially with buffering, ordering rules, capacity limits, and rate control.

The two perspectives are related but **not identical**. In a `CompletableFuture` graph, an edge may simply be a relationship between two future results; there is not necessarily a separate queue or network channel. In a Reactive Streams pipeline, an edge typically corresponds to transmitting **multiple items over time**, accompanied by a mechanism to request how many items can be received.

This lesson belongs to the **Dataflow Graphs** chapter of the `DATAFLOW_PROGRAMMING` module. Understanding edges accurately is foundational for designing pipelines, combining streams, dependency-based scheduling, backpressure, and transferring data between tasks or distributed machines.

## 1. What Does a Directed Edge Mean?

Consider the following order-processing graph:

```mermaid
flowchart LR
    I["Order request"] --> A["A. Read customer info"]
    I --> B["B. Check inventory"]
    A -->|Customer info| C["C. Make decision"]
    B -->|Stock quantity| C
    C -->|Decision| D["D. Return result"]
```

The notation `A → C` can be read as "C needs data produced by A". Similarly, `B → C` means "C needs B's result". Because there is no edge `A → B` or `B → A`, those two tasks **can** run independently. However, C needs both inputs to make a decision, so it must wait for both.

Formally, a graph `G = (V, E)` has a set of nodes `V` and a set of directed edges `E`. For an edge `e = (u, v)`, `u` is the source node and `v` is the target node. An edge can be further annotated with a data label and channel properties.

For example:

```text
(A, C, type = CustomerInfo)
(B, C, type = StockInfo)
(C, D, type = Decision)
```

Here, data type names help catch mismatched outputs and inputs early. However, the diagram does not yet say whether data is copied or shared, how many records are transmitted, whether the channel buffers items, or when the target task is triggered. To operate correctly, we must add **edge semantics**.

### Dependency edges vs. data-transmission edges

| Aspect | Task Dependency Edge | Dataflow Channel Edge |
|---|---|---|
| Primary unit | A condition or completion outcome | One or more items emitted over time |
| Continuation condition | Source task reaches required state | Target task receives items per processing rules |
| Lifetime | Often tied to a single DAG run | May span the entire pipeline lifetime |
| Data storage | May just hold a result inside a future | May require a queue, buffer, or send–receive protocol |
| Rate control | Typically via concurrency/task limits | Typically adds backpressure or queue-control mechanisms |
| Java example | `CompletableFuture.thenCombine` | `Flow.Publisher` → `Flow.Subscriber` |

**Note:** These are two conceptual models for explanation. A concrete system may combine dependencies, data transmission, and control signals on the same edge or across multiple infrastructure layers.

## 2. Edges Impose Constraints, Not a Single Fixed Schedule

Given `A → C` and `B → C`, we do not deduce that "A must run before B". We only know that C cannot produce a valid result while required results from A or B are still missing.

For a **finite Directed Acyclic Graph (DAG)**, a valid schedule must respect the edges: the source node completes its required condition before the target node begins the dependent work. A and B may run sequentially or concurrently depending on resources and the scheduler.

For example, if A takes 100 ms, B takes 250 ms, and C takes 50 ms:

- Running sequentially `A → B → C`: roughly 400 ms.
- Running A and B concurrently, then C: roughly `max(100, 250) + 50 = 300 ms`.

These figures are **idealized estimates** assuming sufficient resources and ignoring scheduling and data-transfer overhead. The gain comes from **not introducing unnecessary ordering constraints**, not because a graph magically makes individual tasks run faster.

Dependency relationships can also involve **side effects**, not just data. For example, sending a confirmation email must not run before the payment transaction has committed successfully. Even if two steps do not directly exchange a data variable, the business constraint must still be expressed via an edge or an explicit coordination mechanism.

## 3. Signals, Tokens, and Node Firing Conditions

In many dataflow models, a value traveling across an edge is called a **token**: a data item or a signal indicating that a condition has occurred. The word "token" here does not necessarily mean a physical object or network packet.

A node with two required inputs typically has an **AND-join** firing condition: it runs only when it receives matching data from both inputs. A node with multiple outputs exhibits **fan-out**, while multiple edges converging into one node exhibit **fan-in**.

```mermaid
flowchart LR
    S["Source S"] --> V["Validate V"]
    V --> A["Branch A"]
    V --> B["Branch B"]
    A --> J["Join J"]
    B --> J
    J --> O["Result O"]
```

- `V → A` and `V → B` are two fan-out edges. You must specify whether A and B both receive the same value, copies, or items routed across branches.
- `A → J` and `B → J` represent fan-in. J must have a rule determining **which result from A pairs with which result from B**.
- For one-shot tasks, one result from each branch may suffice. For unbounded streams, you must clarify pairing by position, correlation key, timestamp, or time window.

Do not assume every node with two incoming edges must wait for **both**. Some operators like `merge` can emit output when **any** input has an item; some operators like `zip` require one item from **each** input. Firing semantics belong to the **operator**, and cannot be determined solely from graph shape.

## 4. When an Edge Is a Channel: What Else Must Be Defined?

Look at a continuous event pipeline:

```mermaid
flowchart LR
    P["Producer<br/>Event source"] -->|"Event"| Q["Buffer / Channel"]
    Q -->|"Event"| C["Consumer<br/>Process and persist"]
```

A data-transmission edge can be implemented via function calls, in-memory buffers, inter-thread queues, message brokers, or network connections. The logical diagram may look identical, yet operational characteristics differ significantly.

| Property to Specify | Design Question |
|---|---|
| **Payload / schema** | Does it carry `Event`, `Order`, or aggregated results? Is the schema versioned? |
| **Multiplicity** | Does each edge carry a single value, multiple values, or an unbounded stream? |
| **Buffer capacity** | At most how many items can wait? Unbuffered, bounded, or unbounded? |
| **Ordering** | Is item order preserved? Per producer, per partition, or globally? |
| **Delivery / fan-out** | Does each item go to one consumer or all subscribers? |
| **Flow control** | How does the consumer signal demand? Does the producer block, wait, drop, or reject load when full? |
| **Completion / error** | How are stream termination and failures detected, propagated, or recovered? |
| **Failure / retry** | When a consumer or connection dies, is data retained and replayed? Can duplicates occur? |

Not every technology supports every property. For example, an in-memory `BlockingQueue` and a durable message broker both "move items from A to B", yet differ in fault tolerance, persistence, and processing acknowledgments.

### Buffers are where branch speeds meet

Suppose a producer generates 100 items/second, while the consumer steadily processes 80 items/second. If every item must be kept, the backlog grows on average by:

```text
100 - 80 = 20 items/second
```

An initially empty buffer with a **capacity of 40 items** can fill up in roughly two seconds under an idealized model, if producer and consumer maintain those rates continuously. The general formula before hitting the limit is:

```text
backlog growth rate ≈ max(0, arrival rate - service rate)
```

When a buffer becomes full, the system needs an explicit policy: make the producer wait, slow it down, reject inputs, drop data according to rules, or scale up consumer capacity. Merely increasing buffer size to postpone filling up can still increase latency and memory usage when arrival rate exceeds processing rate over the long run.

That is why **backpressure** is directly tied to edge design in streaming pipelines.

## 5. Java Example: Dependency Edges with `CompletableFuture`

The following example expresses two independent branches supplying data to a decision node. This is a one-shot task graph, not a continuous event pipeline.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DependencyEdgesDemo {
    record Customer(String id, boolean active) {}
    record Stock(String sku, int available) {}

    static Customer loadCustomer(String id) {
        return new Customer(id, true);
    }

    static Stock loadStock(String sku) {
        return new Stock(sku, 5);
    }

    static String decide(Customer customer, Stock stock) {
        if (!customer.active()) {
            return "Rejected: inactive customer";
        }
        return stock.available() > 0
                ? "Order accepted"
                : "Rejected: out of stock";
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Customer> customer =
                    CompletableFuture.supplyAsync(
                            () -> loadCustomer("KH-01"), pool);

            CompletableFuture<Stock> stock =
                    CompletableFuture.supplyAsync(
                            () -> loadStock("SP-01"), pool);

            // Both results required: Customer -> Decide, Stock -> Decide.
            CompletableFuture<String> decision =
                    customer.thenCombine(stock, DependencyEdgesDemo::decide);

            System.out.println(decision.join());
        } finally {
            pool.shutdown();
        }
    }
}
```

Save as `DependencyEdgesDemo.java`, compile with `javac DependencyEdgesDemo.java`, and run `java DependencyEdgesDemo` (Java 17 or later). Sample output: `Order accepted`.

The edges here have concrete meanings:

- `customer → decision`: `decision` needs the `Customer` result.
- `stock → decision`: `decision` needs the `Stock` result.
- `thenCombine` is a join operation that triggers `decide` only when both futures complete successfully.
- `join()` at the end of the program waits for the graph's result; `join()` must not be placed between the two `supplyAsync` calls, as doing so would eliminate the opportunity for the two branches to run independently.

`CompletableFuture` manages completion state, results, and task failures. It **does not automatically provide** bounded queues, per-item consumer requests, or backpressure for unbounded streams. If one branch fails, the combined future may complete exceptionally; real applications need recovery or error-reporting mechanisms, timeouts, and proper resource management. By default, `thenCombine` may execute the combining function on the thread completing one of the futures, so long-blocking operations should not be placed in callbacks without choosing an appropriate executor.

## 6. Java Example: Multi-Item Channel Edges with Reactive Streams

For continuously emitted data, **Reactive Streams** uses a Publisher → Subscriber model. In Java, `java.util.concurrent.Flow` provides the interfaces:

- `Flow.Publisher<T>`: source emitting items of type `T`.
- `Flow.Subscriber<T>`: receiver of items, errors, and completion signals.
- `Flow.Subscription`: subscription link; the subscriber calls `request(n)` to indicate how many additional items it can receive, or `cancel()` to cancel.

The following example shows a **subscriber regulating its own demand**. It requests one item, finishes processing it, and then requests the next item:

```java
import java.util.concurrent.Flow;

public class OneAtATimeSubscriber
        implements Flow.Subscriber<String> {

    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1); // Initially accept at most one item.
    }

    @Override
    public void onNext(String event) {
        // Illustrative example: synchronous processing directly in callback.
        System.out.println("Processed: " + event);
        subscription.request(1); // Request more only after finishing current item.
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream error: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Source completed");
    }
}
```

This is a subscriber class meant to attach to a `Flow.Publisher<String>`; the class itself does not create an event source. If the publisher follows the Reactive Streams contract, it must not emit more than the remaining demand requested by the subscriber. This approach limits the number of items **permitted to be delivered to the subscriber at a time**, while the publisher may still use an internal buffer depending on its implementation.

With **asynchronous** processing in `onNext`, `request(1)` should only be called after the corresponding work actually finishes or has been placed into a controlled buffer. Calling `request(1)` immediately after pushing work onto an unbounded queue merely shifts the overload point to that queue.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe
    P->>S: onSubscribe(subscription)
    S->>P: request(1)
    P->>S: onNext(event #1)
    Note over S: Process event #1
    S->>P: request(1)
    P->>S: onNext(event #2)
    Note over S: Process event #2
    P-->>S: onComplete (when source ends)
```

**Distinction:** `request(n)` coordinates emission demand toward the subscriber; it does not automatically guarantee durable persistence, exactly-once processing, or recovery from network failures. Those properties require additional mechanisms.

## 7. Fan-Out and Fan-In: Adding One Edge Can Change Semantics

### 7.1. Fan-out does not automatically mean broadcasting copies to all

```mermaid
flowchart LR
    S["Data source"] --> A["Analyze A"]
    S --> B["Store B"]
```

If every record must be processed by **both A and B**, we need broadcast or dedicated delivery to each branch. If only one of the two processes each record for load balancing, we need work distribution across consumers. Both share the same visual drawing of two outgoing edges, yet yield different results.

Passing references to the same mutable object across multiple threads allows branches to interfere with one another. In practice, prefer immutable values, controlled copies, or clear ownership rules.

### 7.2. Fan-in requires an explicit pairing rule

Suppose a system receives two streams:

```text
events:  (order=42, action="created"), (order=43, action="created")
prices:  (order=43, total=500),      (order=42, total=300)
```

Pairing "first item with first item" breaks order correlation. The right rule may be a **keyed join on `orderId`**, requiring waiting state when the two streams arrive asynchronously, and a timeout or expiration policy when one side never arrives.

For timestamped data, you must also decide whether to use event time or ingestion time, maximum acceptable lateness, and how to handle late items. Therefore, simply drawing an arrow into a `Join` node is not enough to ensure meaningful outputs.

## 8. Distributed Graphs: Logical Edges Are Not Always Physical Connections

Within a single-process program, values can pass via callbacks or in-memory references. When nodes run across multiple machines, a single logical edge may traverse serializers, buffers, messaging systems, and the network:

```mermaid
flowchart LR
    A["Task A<br/>Machine 1"] --> S["Serialize"]
    S --> Q["Network / Broker"]
    Q --> D["Deserialize"]
    D --> B["Task B<br/>Machine 2"]
```

In that case, the edge needs additional operational contracts:

1. **Format:** schema compatibility across producer and consumer versions.
2. **Partitioning:** must items sharing the same key reach the same stateful worker?
3. **Ordering:** is order guaranteed per partition, per producer, or across the whole stream?
4. **Failures and redelivery:** can connection loss cause retries, duplicates, data loss, or re-processing?
5. **Latency and size:** how do large payloads, batching, or compression affect throughput and latency?
6. **Resource limits:** what happens when a consumer is slow, the broker is full, or a worker dies?

Distinguish "sent", "received", "durably stored", and "business-processed"; those are distinct milestones. Guarantees like at-most-once, at-least-once, or exactly-once depend on protocols, checkpoints, transactions, and/or task idempotency—**they cannot be inferred solely from an edge on a graph**.

## 9. Feedback Cycles Need State or Initialization Conditions

DAGs simplify scheduling because they have no cycles. However, streaming or control problems may involve feedback:

```mermaid
flowchart LR
    A["Compute A"] --> B["Update B"]
    B -->|"Value for next iteration"| A
```

If A must wait for B and B must wait for A **within the same iteration**, both can wait forever. For a feedback loop to work, the model must distinguish iterations and specify initial conditions: an initial value, state/delay, or a rule indicating which node starts first. A feedback edge therefore typically means "iteration `k`'s output is iteration `k+1`'s input", not two hard dependencies within the same run.

For example, a controller periodically computes a new output from the **previous iteration's state**, then updates state. This is stateful dataflow; you cannot mechanically apply acyclic DAG scheduling rules to loops.

## 10. Common Design Mistakes

| Issue | Consequence | How to Check |
|---|---|---|
| Adding an edge between two independent tasks | Creates false dependencies, lengthens critical path | Ask: "Which result or side effect from the source does the target actually need?" |
| Missing an edge for business ordering | Out-of-order execution, inconsistent state | Explicitly list side-effect and transaction constraints |
| Assuming every edge has a queue | Wrong memory, backpressure, or retry design | Distinguish logical dependency edges from physical transmission channels |
| Using unbounded buffers | Memory and latency grow when consumers slow down | Set in-flight/buffer limits and full-buffer policies |
| Joining streams without keys or windows | Mismatched events, infinite waiting | Define matching rules and state cleanup conditions |
| Assuming fan-out defaults to broadcast | Missing data in some branches | Specify who receives each event |
| Assuming global ordering / exactly-once | Wrong results under retries or multiple partitions | Explicitly document ordering, delivery, retry, and idempotency contracts |
| Omitting state in feedback loops | Deadlock or loops with no starting point | Provide initial tokens/values and distinguish iterations |

## 11. Self-Check Exercise

A sensor-record processing system has the pipeline:

```text
Source S
  ├──> A: anomaly detection
  └──> B: store raw data
A ──> C: send alert
```

The source emits 1,000 records/second. Branch A processes 1,000 records/second, while B handles at most 700 records/second. C must have A's result to generate an alert.

**Questions:**

1. Should an edge `B → C` be added if alerting does not require waiting for raw data persistence?
2. If both A and B must receive **every** record, what semantics does the fan-out need?
3. If B has an initially empty 600-item queue, at what rate does the backlog grow and ideally how long until the queue fills?
4. Does using `CompletableFuture` per record automatically solve B being slower than the source?
5. If B fails, can the system automatically claim each record was written exactly once?

**Suggested answers:**

1. No. Add edges only when there is an actual data dependency or business condition.
2. Broadcast or valid copy delivery to **both branches**, along with a policy when one branch is slow.
3. The backlog grows at roughly `1,000 - 700 = 300` records/second; a 600-item queue fills in about **2 seconds** under a constant-rate model.
4. No. You need task concurrency limits, buffering, and a mechanism to throttle the producer according to the consumer.
5. No. You must specify storage, acknowledgments, retries, idempotency/transactions, and the system's delivery guarantees.

### Key Takeaways

A **dependency edge** answers: "which output or signal must be ready for a task to proceed?". A **data-transmission edge** additionally answers: "how are items sent, buffered, ordered, consumed, and rate-controlled?". When reading or designing a dataflow graph, specify both the **logical semantics** of each edge and the **operational contract** of each channel. That is the basis for accurate scheduling, safe stream coordination, and scaling pipelines without sacrificing correctness.
