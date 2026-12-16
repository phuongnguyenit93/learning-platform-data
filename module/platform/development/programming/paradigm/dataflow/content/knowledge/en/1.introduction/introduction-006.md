# The Role of the Runtime in Orchestrating the Graph

In **dataflow programming**, a program is described as a **data-dependency graph**: each node represents a computation or task, and edges represent data that must flow from one node to another. The graph states *what depends on what*, but by itself it does not decide which task runs first, which thread it runs on, how many tasks can run in parallel, or what to do when a task fails. That is the job of the **executor/runtime** and the **scheduler**.

Within the scope of an introduction to dataflow programming, this lesson explains how a runtime takes a graph, tracks ready data, triggers nodes, allocates resources, and passes results along. These ideas form the foundation for pipeline design, stream joining, rate throttling (backpressure), distributed processing, as well as implementations with `CompletableFuture` and Reactive Streams.

## 1. The Graph Describes Dependencies; the Runtime Turns Dependencies into Work

Consider an order quotation workflow:

- **A:** load order details.
- **B:** look up inventory using the SKU already present in the request.
- **C:** confirm sufficient stock, requiring results from **A** and **B**.
- **D:** calculate shipping fee, requiring only the result from **A**.
- **E:** build quote, requiring results from **C** and **D**.

```mermaid
flowchart LR
    A["A. Load order"] --> C["C. Confirm stock"]
    B["B. Look up inventory"] --> C
    A --> D["D. Calculate shipping fee"]
    C --> E["E. Build quote"]
    D --> E
```

This is a **directed acyclic graph (DAG)**. Nodes A and B can start independently; C must wait for both A and B; D can start as soon as A finishes, even if B is not yet done; E must wait for C and D. There is no mandatory requirement for C to run before D or vice versa.

**Core rule:** a node is **ready** only when its mandatory inputs are available. Being *ready* differs from *running*: the runtime may not yet have allocated CPU, threads, connections, or other resources to start that node.

If each node runs exactly once and all dependencies must finish, the scheduling algorithm can rely on a topological order of the DAG. With continuous-stream dataflow, a node can be triggered multiple times for different data items; the runtime must track readiness **per item, per key, or per computation instance**, depending on the model.

## 2. Key Components Inside a Runtime

| Component | Responsibility | Question to solve |
| --- | --- | --- |
| Graph representation | Stores nodes, edges, input types, and dependency rules | Which node needs results from which node? |
| State tracker | Records input data, outputs, and node states | Does the node have enough data yet? |
| Scheduler | Selects eligible tasks and decides allocation order | Which node gets priority to run next? |
| Task queue | Holds work waiting for resources | How many tasks are waiting? |
| Executor / worker | Actually runs functions, computations, or I/O calls | Which thread, process, or machine does it run on? |
| Result propagation | Wakes up dependent nodes when data completes | How is the result delivered to the next node? |
| Monitoring & error handling | Tracks duration, timeouts, failures, cancellation, and retries | Should the graph continue, stop, or recover? |

The terms **scheduler**, **executor**, and **runtime** are sometimes used interchangeably. In this lesson, the *scheduler* decides which task should run, the *executor* is the mechanism supplying resources to execute tasks, and the *runtime* is the overarching system managing the graph, state, schedule, and results.

A typical processing cycle:

1. The runtime receives the graph and input data; identifies nodes that are already ready.
2. The scheduler places ready nodes into a queue according to priority policies and resource limits.
3. The executor picks up tasks, runs them, and reports success or failure.
4. The runtime stores results, updates dependency edges, and identifies newly eligible nodes.
5. The process repeats until the graph completes, is canceled, fails, or continues handling new events.

```mermaid
flowchart TD
    I["New input / result"] --> T["Update dependency state"]
    T --> R{"Node has enough data?"}
    R -- "No" --> W["Continue waiting"]
    R -- "Yes" --> Q["Ready queue"]
    Q --> S["Scheduler picks task"]
    S --> X["Executor runs task"]
    X --> O{"Outcome"}
    O -- "Success" --> P["Emit result to downstream nodes"]
    P --> T
    O -- "Failure" --> F["Handle error / retry / stop"]
```

## 3. Lifecycle of a Node and Trigger Timing

For a one-shot DAG, the runtime may use the following state model:

| State | Meaning |
| --- | --- |
| `WAITING` | Mandatory dependency data is not yet complete |
| `READY` | Data is complete, waiting for resource allocation |
| `RUNNING` | Task is being executed by a worker |
| `SUCCEEDED` | Valid result produced; downstream nodes can be woken up |
| `FAILED` | Task failed and error-handling policy must apply |
| `CANCELLED` | Task was canceled according to runtime policy |

A common state transition is `WAITING → READY → RUNNING → SUCCEEDED`. Failures may lead to `FAILED`, retries, or terminating an entire branch; exact states depend on the framework. With event streams, multiple activations of the same node can exist concurrently, so a single global state cannot represent all items.

For node C in the example, the runtime must ensure both `order` and `inventory` are available before invoking the stock-check function. A completing alone is **not enough** to trigger C. Conversely, D must not be forced to wait for B because D does not depend on B. A sound orchestrating runtime honors both properties: **never run too early** and **never wait on nonexistent dependencies**.

Nodes with multiple inputs are often called **joins** or **synchronization points**. Join semantics must be explicitly defined: wait for all inputs, wait for any input, match items by key, or join by time window. Do not assume all stream-merging operations share the same rule.

## 4. Why Dependency-Based Scheduling Creates Parallelism

Suppose the individual processing times of A, B, C, D, and E are 30, 50, 20, 15, and 10 ms respectively. Executed sequentially, total computation time is **125 ms**. When A and B run concurrently, D starts after A, C starts after both A and B, and E starts after C and D; with infinite resources and ignoring scheduling overhead, the ideal minimum time is:

```text
A: 0 ───────── 30 ms ── D: 30 ── 45 ms
B: 0 ───────────────── 50 ms ── C: 50 ── 70 ms
                                      E: 70 ── 80 ms
```

The **critical path** is the dependency chain determining the earliest completion time: in this example B → C → E, lasting **80 ms**. Parallel execution lowers wait time from 125 down to an ideal 80 ms; however, adding workers cannot shorten the critical path without changing how tasks or dependencies are structured.

In real systems, duration is also affected by worker count, queue wait times, CPU contention, I/O, data transfer, and varying load. Hence, **the number of ready nodes does not equal the number of running nodes**, and theoretical parallelism does not guarantee proportional speedup.

### Common Scheduling Policies

| Scheduling approach | Best suited when | Trade-offs to consider |
| --- | --- | --- |
| FIFO on `READY` queue | Simple systems, equal priorities | Long tasks can delay short tasks |
| Priority by importance / deadline | Certain pipelines require low latency | Easy to starve low-priority work |
| Work stealing | Multiple workers have local queues | Reduces worker idle time, but adds coordination cost |
| Resource- or tenant-based limits | Need to protect CPU, memory, APIs, or tenants | Must balance fairness with throughput |
| Data-locality placement | Distributed graphs, large datasets | Cuts network transfer but may unbalance load |

**The scheduler selects work; the executor supplies execution capacity.** A runtime may have a single shared scheduler alongside multiple executors: a thread pool dedicated to I/O, a pool dedicated to CPU, or workers on different machines. Adding more threads for CPU-bound tasks usually does not help beyond core count; I/O tasks must be bounded so they do not exhaust threads and connections.

## 5. Implementing a DAG with Java `CompletableFuture`

`CompletableFuture` lets you express dependencies through future combinators. The example below uses Java 17 or higher and two executor pools to illustrate the A–E graph. The code simulates data lookups with simple functions; in a real application, `fetchOrder` and `fetchInventory` would call a datastore or external service.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowExecutorDemo {
    record Order(String id, String sku, int quantity) {}
    record Inventory(String sku, int available) {}
    record Reservation(String orderId, int quantity) {}
    record Quote(String orderId, int quantity, int shippingFee) {}

    static Order fetchOrder(String orderId) {
        return new Order(orderId, "SKU-01", 2);
    }

    static Inventory fetchInventory(String sku) {
        return new Inventory(sku, 10);
    }

    static Reservation reserve(Order order, Inventory inventory) {
        if (!order.sku().equals(inventory.sku())
                || inventory.available() < order.quantity()) {
            throw new IllegalStateException("Insufficient stock");
        }
        return new Reservation(order.id(), order.quantity());
    }

    static int calculateShipping(Order order) {
        return 20_000;
    }

    static Quote buildQuote(Reservation reservation, int shippingFee) {
        return new Quote(
                reservation.orderId(), reservation.quantity(), shippingFee);
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        ExecutorService cpuPool = Executors.newFixedThreadPool(2);

        try {
            // A and B are independent because order ID and SKU come from the initial request.
            CompletableFuture<Order> a = CompletableFuture.supplyAsync(
                    () -> fetchOrder("ORD-001"), ioPool);
            CompletableFuture<Inventory> b = CompletableFuture.supplyAsync(
                    () -> fetchInventory("SKU-01"), ioPool);

            // C runs only when both A and B complete successfully.
            CompletableFuture<Reservation> c = a.thenCombineAsync(
                    b, DataflowExecutorDemo::reserve, cpuPool);

            // D depends on A, no need to wait for B or C.
            CompletableFuture<Integer> d = a.thenApplyAsync(
                    DataflowExecutorDemo::calculateShipping, cpuPool);

            // E is a join point, requiring both C and D.
            CompletableFuture<Quote> e = c.thenCombineAsync(
                    d, DataflowExecutorDemo::buildQuote, cpuPool);

            System.out.println(e.join());
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
```

Output on success:

```text
Quote[orderId=ORD-001, quantity=2, shippingFee=20000]
```

Save the code as `DataflowExecutorDemo.java`, then run `javac DataflowExecutorDemo.java` and `java DataflowExecutorDemo` with JDK 17 or higher.

Points to observe:

- `supplyAsync(..., ioPool)` **submits an initial task** to the executor.
- `thenApplyAsync(..., cpuPool)` declares **a branch depending on a single result** and asks the executor to run the follow-up action.
- `thenCombineAsync(other, ..., cpuPool)` declares **a two-result join point**: the combining function runs only when both futures complete successfully.
- `join()` waits for the final result on the `main` thread; errors are reported via `CompletionException` (in case of exceptional completion). Dependent callbacks receive the exceptional completion state instead of running normally.

**Distinguish dependencies from execution threads:** chaining `thenApply` (without `Async`) makes no promise to switch to a new thread; the callback may execute on the thread that completed the future or another thread triggering completion. `Async` variants with an executor specify clearly where work is submitted, yet still do not guarantee a strict order between independent branches.

One crucial difference: if fetching inventory actually needs the SKU returned by A, B is **no longer independent**. You must then declare the new dependency, for example:

```java
CompletableFuture<Inventory> b = a.thenCompose(
        order -> CompletableFuture.supplyAsync(
                () -> fetchInventory(order.sku()), ioPool));
```

`thenCompose` chains a computation returning a `CompletableFuture` into a single dependency flow; as a result, the runtime does not start querying inventory before knowing the SKU. Accurate dependency design is a prerequisite for correct runtime scheduling.

The example above illustrates only a **one-shot DAG**. By itself, `CompletableFuture` does not provide bounded queues, per-item backpressure, distributed checkpoints, or exactly-once processing guarantees. Those requirements need additional mechanisms.

## 6. Runtimes for Continuous Streams and Reactive Streams

In an event pipeline, the graph may stay fixed while nodes are triggered continuously:

```text
Event source → Decode → Validate → Enrich data → Write result
          1, 2, 3, ... items flowing through the same graph
```

The runtime must answer additional questions: how many items a node can process concurrently, whether ordering across items is preserved, which key results are joined by, and what happens when input rate outpaces output rate.

In **Reactive Streams**, `Publisher` emits data, `Subscriber` receives data, and `Subscription.request(n)` expresses **demand** for up to `n` additional items. A compliant Publisher must honor outstanding demand. For example, a subscriber can request five items first, then request more after processing them. This is the essential mechanism for coordinating rates across stages.

However, **Reactive Streams does not automatically create multiple threads or distribute work across multiple CPUs**. Which executor or scheduler is used depends on the implementing library and the operators chosen. Also distinguish demand throttling from concurrency limits: a system may need both.

### Backpressure Protects the Graph from Overload

Suppose a source generates **1,000 events/second** while the slowest processing node completes only **800 events/second**. Without throttling, the queue builds up by an average of **200 events/second**, or roughly **12,000 events after one minute** under steady load. Memory can grow until the system becomes unstable.

The runtime needs one or a combination of measures:

- **Propagate demand upstream:** ask the source to slow down to match actual processing capacity.
- **Bounded queues:** cap waiting items; when full, define waiting, rejection, durable spillover, or policy-based dropping behavior.
- **Limit concurrency:** prevent opening too many I/O calls or consuming excessive memory.
- **Batching, partitioning, or adding workers:** raise throughput when resources and ordering constraints permit.

No single policy fits every case: a data source may not support slowing down; dropping events may be unacceptable; durable queues add latency and cost.

## 7. Failures, Timeouts, Cancellation, and Retries

A failing node can affect every node depending on its result. The runtime must explicitly define:

| Situation | Possible behavior | Guarantee required |
| --- | --- | --- |
| Node returns an error | Propagate error, use fallback value, or stop branch | Do not emit fake success results |
| I/O exceeds deadline | Timeout, cancel request, bounded retries | Do not hold resources indefinitely |
| Worker stops | Reassign task to another worker or recover from checkpoint | Account for whether the task may already have produced side effects |
| User cancels pipeline | Stop accepting new work, propagate cancel signal | Release resources and handle in-flight tasks |
| One branch fails while another is running | Wait, cancel, or use partial results per contract | Consistent policy, avoiding unpredictable outcomes |

Retrying a task **does not mean** guaranteeing once-only execution. If a node already called a payment API successfully yet lost the response, re-running can create a duplicate transaction. For operations with side effects, consider **idempotency keys**, state checks, transactions, or deduplication mechanisms. In distributed systems, *at-least-once*, *at-most-once*, or *exactly-once* guarantees must be evaluated across both the data path and side effects, not from the scheduler alone.

In Java, `CompletableFuture.cancel(...)` does not guarantee stopping a running task or interrupting the executing thread; you need cancellation mechanisms suited to the I/O library and resources in use. For pipelines with timeouts, also configure limits at the network or database call layer rather than relying solely on a timeout on the outer future.

## 8. When the Graph Runs Across Multiple Machines

In distributed dataflow, the runtime must decide **which node runs on which worker**, transfer data across the network, and recover when workers disconnect. The dependency graph remains foundational, yet each edge may become a network transfer or a state read/write.

Important design decisions include:

- **Data locality:** move computation to where data lives, or ship data to other workers for load balancing?
- **Key-based partitioning:** keep items with the same key on the same processing unit if they share state or ordering requirements.
- **State management:** store in memory, in a database, or via snapshots/checkpoints for recovery.
- **Recovery:** replay inputs, rerun failed nodes, or restart part of the graph; account for potential duplicate side effects.
- **Synchronization and ordering:** handle late messages, out-of-order events, or uneven worker speeds.

For graphs with **feedback cycles** (for example, computing cumulative sums), edges cannot always be processed like a one-shot DAG. The runtime needs to define initial state, seed tokens, or iteration steps; if every node in a cycle waits for data from its predecessor with no initial value, the entire cycle can deadlock.

## 9. Measuring and Diagnosing Orchestration

A graph's latency usually comes from more sources than function execution time alone. Useful metrics include:

| Metric | Diagnostic meaning |
| --- | --- |
| Time waiting for data readiness | Which dependency is creating a bottleneck or which source is slow? |
| Time in `READY` queue | Are workers scarce, concurrency capped, or priorities starved? |
| Node execution time | Which computation, I/O, or external resource is slow? |
| Queued / running task counts | Is backlog growing or nearing limits? |
| End-to-end graph latency and critical path | Which branch dictates actual completion time? |
| Error, timeout, retry, cancellation rates | Is the runtime stable or are retry loops amplifying load? |
| Requested / pending items in streaming pipelines | Are source rate and consumer capacity balanced? |

For example: a **long `READY` queue** alongside short per-node processing times usually points to worker scarcity or resource limits; **long wait times for data** usually indicate an upstream branch issue. Adding threads to an executor will not fix a dependency on the critical path or a slow upstream service.

Common design mistakes include: blocking with `join()` inside a worker of a small pool when the awaited tasks also use that same pool; spawning unbounded futures from an input stream; confusing completion order with emission order; and letting multiple nodes write to shared state without synchronization rules. All of these relate directly to how the runtime coordinates dependencies and resources.

## 10. Check Your Understanding

1. If A → C and B → C, can C start immediately when A finishes? **No**, if both are mandatory inputs.
2. If A → D and B is unrelated to D, does D need to wait for B? **No**; only actual dependencies and resource availability matter.
3. There are four `READY` nodes, but the executor has only two workers. At most how many tasks can execute concurrently on that executor? **Two**, assuming each task occupies one worker and there is no extra execution mechanism.
4. Why is `thenCombineAsync` useful? Because it expresses a join point for two futures and dispatches the combining operation to an executor once results are ready.
5. Why is backpressure needed? So that data emission rates do not cause downstream queues and resources to grow without bound.
6. Does adding workers always reduce DAG latency? **No**; the critical path, resource limits, and coordination overhead still remain.

Key takeaway after this lesson: **the graph specifies data relationships, while the runtime turns those relationships into validly ordered execution, exploiting parallelism within resource limits and handling streams, failures, and overload**. When designing pipelines, specify dependencies accurately, choose appropriate execution policies, and measure both wait time and run time to pinpoint real bottlenecks.
