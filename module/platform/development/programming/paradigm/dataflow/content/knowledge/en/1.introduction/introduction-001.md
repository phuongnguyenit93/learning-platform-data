# What Is Dataflow Programming?

> **Core Idea:** In dataflow programming, a computation executes when **the input data it depends on is ready**. A program is described as a network of processing steps and data streams connecting them, rather than simply as a sequence of instructions running from top to bottom.

## 1. Why Think in Terms of Dataflow?

Consider an order quotation service. After validating an order, the system needs to:

- Calculate the discounted price.
- Look up the shipping fee based on address and weight.
- Combine the two results to return the total amount.

The shipping fee does not need to wait for the discount calculation, and vice versa. However, the total calculation step **must** wait for both. If you only think in terms of the order of lines of code, it is easy to write two independent operations sequentially and increase wait time. If you think in terms of **dependencies**, you immediately see which parts can run concurrently and which parts must synchronize.

That is the problem **dataflow programming** helps express: modeling work based on what data is required, how data is transformed, and the conditions under which results can proceed.

After this lesson, learners will be able to:

1. Explain dataflow programming using the concepts of **node**, **edge**, **data**, and **dependency**.
2. Read and sketch a simple dataflow graph with parallel branches and join points.
3. Distinguish dataflow from sequential instruction organization, and understand its relationship to asynchronous programming and Reactive Streams.
4. Identify the benefits, limitations, and common mistakes when applying dataflow.

## 2. What Is Dataflow Programming?

**Dataflow programming** is a programming model in which a program is represented as a **graph of computational operations and the data dependencies between them**. An operation can start or produce new output once its required inputs are available. The output of one operation becomes the input for another.

A dataflow graph typically has the following components:

| Component | Meaning | Example in the quotation system |
| --- | --- | --- |
| **Node / operator** | A data transformation, computation, or processing step | Validate order, calculate discount |
| **Edge / connection** | A path carrying values or representing a dependency | Validated order → calculate shipping fee |
| **Input** | A value that a node needs to do its work | Delivery address, order subtotal |
| **Output** | A value a node produces for the next step | Shipping fee, discounted price |
| **Fan-out** | A single result received by multiple nodes | Validated order used for two calculations |
| **Fan-in / join** | A step requiring results from multiple branches | Total = discounted price + shipping fee |

A **directed graph** is the natural representation: arrows indicate the direction of data or dependency from the producer node to the consumer node. For a finite task without loops, the nodes usually form a **DAG** (*Directed Acyclic Graph*).

~~~mermaid
flowchart TD
    A["Input order"] --> B["Validate order"]
    B --> C["Calculate discounted price"]
    B --> D["Calculate shipping fee"]
    C --> E["Aggregate quote"]
    D --> E
    E --> F["Return result"]
~~~

In the diagram:

- **B** must complete before **C** and **D** because both need the validated order.
- **C** and **D** do not depend on each other, so they *can* execute concurrently if the runtime and resources allow.
- **E** can only build the quote when **both C and D** have produced their results.
- **F** uses the result of **E**; there is no need to know in advance whether C or D will finish first.

An important characteristic is that **a dependency does not mean a fixed chronological order**. The graph only states which step needs data from which step. The scheduler decides when and where to execute ready nodes.

## 3. Execution Mechanism: Nodes Activate When Data Is Ready

The processing flow can be understood in four steps:

1. **Receive data:** Source nodes receive inputs from users, files, queues, events, or a previous computation.
2. **Check dependencies:** The runtime determines which nodes have all required inputs according to the graph's rules.
3. **Trigger computation:** Ready nodes are scheduled for execution. They may run on the same thread, another thread, or another machine depending on the implementation.
4. **Emit output:** Results are passed to downstream nodes; nodes that now have sufficient data can proceed to run.

In some classical dataflow models, data moving along edges is conceptualized as **tokens**. When a node receives enough required tokens, it can *fire*, consuming input tokens and producing output tokens. This is a useful mental model; **not** every dataflow library implements tokens or executes with this exact mechanism.

Example with an order having an original price of 500,000 VND, a 10% discount, and a shipping fee of 20,000 VND:

| Node | Required data | Illustrative result |
| --- | --- | --- |
| Validate | Input order | Validated order |
| Discount | Validated order | 450,000 VND |
| Shipping | Validated order | 20,000 VND |
| Aggregate | 450,000 and 20,000 VND | **470,000 VND** |

The system does not need to wait for the discount branch to finish before **starting** the shipping calculation. The condition that must be preserved is that the final addition runs only when both numbers are available. If the shipping fee depends on the discounted price (for example, free shipping when the discounted price reaches a threshold), you must **add an edge** from the discount node to the shipping node; at that point, the two branches are no longer independent.

### What Does the Graph Express and What Does It Not Guarantee Automatically?

The graph expresses **data dependencies**. It does not automatically guarantee:

- That independent nodes will definitely run in parallel; this depends on the scheduler, executor, resources, and implementation.
- That all functions are pure; a node can still call APIs, read databases, or mutate state.
- That the system automatically has retries, timeouts, backpressure, or distributed execution capability.
- That the results of nodes with side effects will have a fixed order if that constraint is not expressed in the graph.

These capabilities must be designed and configured according to the framework in use.

## 4. Comparison with Other Program Organization Styles

Traditional imperative style typically emphasizes **which statement runs first and which runs next**:

~~~java
Order order = validate(input);
int discountedPrice = calculateDiscountedPrice(order);
int shippingFee = calculateShippingFee(order);
int total = discountedPrice + shippingFee;
~~~

The code above runs sequentially in the order expressions are evaluated, even though the two middle computations do not depend on each other. Dataflow thinking describes the relationships:

~~~text
                   +--> calculateDiscountedPrice --+
validate(input) ---|                              +--> sum
                   +--> calculateShippingFee ------+
~~~

| Aspect | Control-flow / sequential organization | Dataflow organization |
| --- | --- | --- |
| Focus | Statement order and control branches | Values, transformations, and data dependencies |
| Continues processing when | Control flow reaches the statement | Required inputs are ready |
| Concurrency | Often must be expressed via separate threads/tasks | Independent nodes expose concurrency opportunities directly in the graph |
| Observability | By call stack and call order | By node, edge, wait time, queue, and data stream |
| Hard part | Manually coordinating multiple asynchronous branches | Managing lifecycle, backpressure, errors, and state between nodes |

The two ways of thinking **can coexist**: the body of each dataflow node can still be ordinary imperative code. Many libraries express dependencies using function-call APIs rather than visual diagrams.

Dataflow is also related to, but not identical to, the following concepts:

- **Event-driven programming:** Emphasizes reacting to events that occur; an event can serve as input to a dataflow graph, but not every event-processing system has an explicit dependency graph.
- **Reactive programming:** Emphasizes reacting to changes and streams of values over time. Many reactive pipelines have a dataflow structure, but a dataflow computation that runs only **once** is also valid.
- **Functional programming:** Pure functions make nodes easier to test and run in parallel; dataflow does not require all nodes to be pure functions.
- **Asynchronous programming:** Provides a way to do work without blocking at every step; dataflow adds a map of **which step depends on which result**.
- **ETL/DAG orchestration:** Data-processing pipelines and workflows often use dependency DAGs. Not every DAG orchestrator is an element-level dataflow execution environment.

## 5. Three Common Dataflow Organization Patterns

### 5.1. Transformation Chain (Pipeline)

Data flows sequentially through steps, with each step transforming the output of the previous one:

~~~text
Receive record → Normalize → Validate → Map → Write data
~~~

Pipelines are easy to design and monitor; stages can still run concurrently on **different records** if the architecture permits.

### 5.2. Branch and Merge (Fan-out/Fan-in)

One input leads to multiple independent computations, and their results are then combined:

~~~text
                     ┌→ Risk prediction ──┐
Transaction → Normalize ┤                   ├→ Decision
                     └→ Limit check ──────┘
~~~

This pattern is useful when total latency can approach that of the slowest branch plus merge cost, rather than the sum of all branches. However, that still depends on thread counts, I/O limits, resource contention, and coordination overhead.

### 5.3. Continuous Data Stream (Streaming Dataflow)

Unlike a graph that processes one input and terminates, streaming nodes can process **many elements continuously**:

~~~text
Continuous events → Filter → Group → Windowed aggregation → Alert
~~~

Here you must also consider data arrival rate, buffering, event ordering, late arrivals, time windows, and how consumption demand is propagated back toward the source (**backpressure**).

A streaming graph may require **state** (for example, total requests within 1 minute); it is not simply a set of independent pure function calls.

## 6. Java Example: Building a Dependency Graph with CompletableFuture

`CompletableFuture` in Java lets you express a result that will appear in the future and attach operations to run when that result completes. This is a way to implement **a small-scale asynchronous dependency graph**, well suited for getting familiar with dataflow thinking.

The example below uses Java 17+ and a bounded thread pool; the values are illustrative only and do not include real-world currency rounding rules:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowDemo {
    record Order(String id, int subtotal, String destination) {}
    record Quote(int discountedPrice, int shippingFee, int total) {}

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            Order order = new Order("A-100", 500_000, "HCM");

            // Source node: emits the order only after validation succeeds.
            CompletableFuture<Order> validated =
                CompletableFuture.supplyAsync(
                    () -> validate(order), pool);

            // Two nodes depending on validated, independent of each other.
            CompletableFuture<Integer> discounted =
                validated.thenApplyAsync(
                    DataflowDemo::calculateDiscountedPrice, pool);

            CompletableFuture<Integer> shipping =
                validated.thenApplyAsync(
                    DataflowDemo::calculateShippingFee, pool);

            // Join node creates Quote only when both branches complete.
            CompletableFuture<Quote> quote =
                discounted.thenCombine(shipping, (price, fee) ->
                    new Quote(price, fee, price + fee));

            // Wait once at the program boundary to retrieve the result.
            System.out.println(quote.join());
            // Quote[discountedPrice=450000, shippingFee=20000, total=470000]
        } finally {
            pool.shutdown();
        }
    }

    static Order validate(Order order) {
        if (order.subtotal() < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
        return order;
    }

    static int calculateDiscountedPrice(Order order) {
        return order.subtotal() - order.subtotal() / 10;
    }

    static int calculateShippingFee(Order order) {
        return "HCM".equals(order.destination()) ? 20_000 : 40_000;
    }
}
~~~

Reading the example as a graph:

1. `supplyAsync` creates the validation node. Subsequent steps can receive its result only when this step succeeds.
2. Two `thenApplyAsync` calls create **two branches depending on the same result** and submit work to the specified executor.
3. `thenCombine` expresses the **join point**: when both futures succeed, the combining function receives both values and creates a `Quote`.
4. `join` blocks the calling thread at the end of the example to read the result; the graph beforehand does not force steps to wait sequentially.

If validation or either branch fails, `quote` normally completes with an error as well; `join()` may throw `CompletionException`. In a real application, you need explicit error policies such as returning an error message, enforcing timeouts, using fallback data, or canceling tasks that are no longer useful.

**Note:** `CompletableFuture` does not automatically provide **backpressure for a multi-element stream**, nor does it guarantee that two branches execute at the exact same instant. If one branch performs long-blocking I/O, a bounded executor can run out of threads; you must choose an appropriate execution model and resource limits.

## 7. From a Single Result to Reactive Streams

Dataflow is not only about chaining computations that return a single value. With long-lived event streams, each node can receive and emit many items over time. For example:

~~~text
Order source → Filter valid orders → Compute amount → Group by minute → Dashboard
~~~

A new challenge appears: **the source emits 10,000 events/second, while the write step can only process 500 events/second**. If the source keeps pushing without limit, buffers can grow indefinitely and exhaust memory.

**Backpressure** is the mechanism by which the consumer signals its capacity or demand for data, allowing the source or intermediate stages to regulate the amount of data in flight. In the **Reactive Streams** specification, the receiver expresses demand via `Subscription.request(n)`; this request grants permission to deliver at most `n` subsequent elements under the demand mechanism. It is **not synonymous** with an exact rate limit of `n` items per second.

Main roles:

| Role | Responsibility |
| --- | --- |
| `Publisher<T>` | Emits data to subscribers according to the protocol |
| `Subscriber<T>` | Receives subscription, data, error, and completion signals |
| `Subscription` | Manages demand via `request(n)` and cancellation via `cancel()` |
| `Processor<T, R>` | Acts as both an input subscriber and an output publisher |

Pseudocode example showing the consumer actively requesting one item at a time:

~~~text
onSubscribe(subscription):
    save(subscription)
    subscription.request(1)

onNext(item):
    process(item)
    subscription.request(1)   // request another after finishing processing

onError(error):
    record(error)

onComplete():
    finish()
~~~

In Java, `java.util.concurrent.Flow` provides the corresponding interfaces. Libraries such as Project Reactor implement pipeline operators and manage demand more conveniently; actual backpressure capability still depends on the source, operators, buffers, and how external systems are integrated.

When receiving data from a source that cannot be slowed down (for example, hardware devices or externally pushed messages), the system must also decide **how much to buffer, load-shed, drop, sample, persist to a queue, or fail**. Backpressure alone cannot solve every overload situation.

## 8. Scheduling, Parallelism, and Distribution

The graph provides information for the scheduler to identify which nodes are ready to run. Three levels are common:

- **Single process:** Steps can share one or more threads, executors, or event loops.
- **Multiple workers within the same system:** Nodes or data can be split into independent tasks and results gathered.
- **Multiple machines:** The system must transfer data over the network, partition work, manage state, and recover when workers fail.

For example, 100,000 records can be processed by multiple replicas of a normalization node, and then results grouped by customer key. However, the per-key aggregation node must preserve synchronization/consistency rules. Adding more workers does not always improve speed: data transfer overhead, load distribution, contention at join points, and I/O limits can become bottlenecks.

With a **finite DAG**, a node usually waits for its dependencies to finish before executing. With **streaming**, multiple nodes stay active continuously and coordinate on a per-item, per-batch, or windowed basis. These two scheduling modes should not be conflated.

### Can There Be Loops in Dataflow?

Yes. Not every dataflow graph is a DAG. Systems with feedback loops are used for iterative computation, signal processing, or state updates. However, a dependency cycle **without an initial value, delay, or progress rule** can cause all nodes to wait on one another and prevent the system from making progress.

~~~text
Previous state --------+
                       |
                       v
New input --------> Update state --------> Current output
                       |
                       +----> State for next iteration
~~~

In this model, the initial state and the boundary between two updates must be clearly defined.

## 9. Benefits When Applied in the Right Place

**Makes dependencies explicit.** Diagrams show which data produces which data, which steps are waiting, and where results are merged.

**Exploits independent work.** Nodes without direct dependencies have the opportunity to be scheduled concurrently, reducing completion time when sufficient resources are available.

**Easy to compose and replace individual steps.** When node inputs and outputs are well defined, you can swap a fee calculation algorithm or insert a new validation step while still understanding the impact on the rest of the graph.

**Fits pipelines and data systems well.** ETL, event processing, signal analysis, AI/ML pipelines, and workflows naturally have dependency relationships.

**Supports stage-level monitoring.** You can measure processing time, input wait time, backlog size, errors, and throughput at each node.

These benefits must be weighed against the costs of building or using a scheduler, coordinating multiple steps, tracing failures, and operations.

## 10. Challenges and Common Mistakes

| Situation | Risk | Approach |
| --- | --- | --- |
| Launching too many tasks at once | Exhausting threads, connections, or memory | Limit concurrency, queues, and resource pools |
| Uncontrolled rate mismatch in a stream | Data backlog, rising latency, overload | Backpressure, bounded buffers, overload policies |
| Missing an actual dependency edge | Reading unready data or producing wrong results | Draw and verify dependency relationships before implementing |
| Node with side effects re-runs on retry | Sending emails or charging money twice | Idempotency keys, deduplication, appropriate transactions |
| One branch errors or never completes | Join point waits forever or fails | Timeouts, propagation, fallbacks, cancellation |
| Sharing mutable state across nodes | Race conditions, execution-order-dependent results | Prefer immutable data; synchronize only when truly needed |
| Feedback loop missing an initial value | Deadlock or no forward progress | Define initial state and iteration boundaries |
| Chaining too many tiny nodes | Complexity, overhead, and hard debugging | Choose a granularity appropriate to per-step cost |

One point to remember: **dataflow does not automatically make a system fault-tolerant or consistent**. If a distributed graph processes messages at least once, a node may run more than once; avoiding duplicate side effects requires additional design. Similarly, when multiple branches modify shared resources, the actual execution order can differ across runs.

## 11. When Should You Use It?

Dataflow is especially well suited when a problem involves **multiple data transformations**, **clear dependency branches**, or **continuous data streams**:

- **Data analytics:** Read → clean → transform → aggregate → export report.
- **Order processing:** Validate → calculate price and shipping in parallel → aggregate quote.
- **Observability systems:** Ingest metrics/logs → filter → compute over windows → trigger alerts.
- **Multimedia processing:** Decode → extract features → process → encode output.
- **Distributed systems:** Split independent tasks across workers and combine results.

For a short function with a few sequential steps and no need for scaling, direct imperative code is usually easier to read. Use a graph when **the value of expressing dependencies and coordinating execution** outweighs the added complexity.

## 12. Thought Exercise: Turning Requirements into a Graph

**Problem:** A service receives registration profiles, validates the format, and then **concurrently** checks whether the account already exists and checks the age requirement. Only when both checks succeed does it create the account and send the result.

Identify the nodes, edges, join condition, and which parts can run in parallel.

<details>
<summary>Suggested solution</summary>

~~~mermaid
flowchart TD
    A["Receive profile"] --> B["Validate format"]
    B --> C["Check duplicate account"]
    B --> D["Check age requirement"]
    C --> E["Aggregate check results"]
    D --> E
    E --> F{"Both passed?"}
    F -->|Yes| G["Create account"]
    F -->|No| H["Return rejection reason"]
    G --> I["Return account creation result"]
~~~

The two check nodes can run concurrently after format validation passes. The join point requires **both results**, while the decision to create the account must also evaluate pass/fail outcomes; "completed" is different from "business-rule succeeded." If account creation writes to a database, you must enforce a uniqueness constraint at the storage layer to handle concurrent duplicate requests as well.

</details>

### Quick Self-Check

1. **Do two nodes with the same input always run in parallel?** No. They may be data-independent, but execution still depends on resources and scheduling.
2. **When does a join node run?** When it has all required inputs according to its contract; in the quotation example, when both calculations complete successfully.
3. **Why do streaming pipelines need backpressure?** To limit data backlog when emission rate exceeds consumption capacity, alongside other load-limiting measures.
4. **Is every dataflow graph a DAG?** No. Dataflow can contain feedback loops, but requires explicit state, initialization, and progress mechanisms.

## 13. Key Terms to Remember

| Term | Quick reminder |
| --- | --- |
| **Dataflow** | Flow of values through transformations according to dependencies |
| **Node / operator** | A computation or processing step |
| **Edge** | A connection carrying data or representing a dependency |
| **DAG** | Directed acyclic graph; common for finite tasks |
| **Fan-out / fan-in** | Branching work out / merging results back together |
| **Scheduler** | Component that chooses when and where ready nodes run |
| **Backpressure** | Mechanism coordinating consumption demand to prevent sources from emitting too fast |
| **Stateful operator** | A node that maintains state across multiple inputs |

## 14. Conclusion

Dataflow programming organizes a program around the question: **"What data does this step need in order to run?"** Graphs of nodes and edges make transformations, dependencies, independent branches, and join points explicit. On that foundation, you can build one-shot pipelines with `CompletableFuture` or continuous data streams using Reactive Streams–oriented APIs.

When moving to real-world systems, you also need to solve scheduling, resource limits, backpressure, error handling, state, and consistency. **Understanding the dependency graph accurately is the first step** toward designing dataflow systems that can be operated and scaled reliably.
