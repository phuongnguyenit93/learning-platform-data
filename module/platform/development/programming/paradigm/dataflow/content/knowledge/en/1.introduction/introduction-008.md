# Distinguishing Dataflow from Control-Flow Charts and Architecture Diagrams

In software design, three diagrams can all use rectangles and arrows while answering **three different questions**:

- **Control-flow chart:** which step does the program execute next, and what condition decides the execution branch?
- **Dataflow graph:** what data does each task need in order to run, how is data transformed, and how are results from branches combined?
- **Architecture diagram:** what components make up the system, where do they communicate, and where is data stored?

These are three perspectives that can describe **the same system**, not three names for the same diagram. In the dataflow programming model, a task triggers once its required inputs and dependencies are ready. Understanding the distinction helps you design pipelines, leverage concurrent execution, identify synchronization points, and analyze backpressure more accurately.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize whether a diagram describes **control flow**, **data dependencies**, or **system structure**.
2. Read the meaning of nodes and edges in each diagram type, even when they look visually similar.
3. Draw all three diagrams from the same problem and explain which parts can run concurrently and which need synchronization.
4. Choose the right perspective when analyzing pipelines, `CompletableFuture`, Reactive Streams, processing failures, or throughput limits.

## 2. Three Perspectives and the Meaning of Arrows

| Criterion | Control-flow chart | Dataflow graph | Architecture diagram |
| --- | --- | --- | --- |
| Primary question | **Which statement runs next?** | **Which output depends on which input?** | **Which component communicates with which component?** |
| Nodes typically represent | Statements, operations, decisions, loops | Data sources, transformations, tasks, result combiners | Applications, services, queues, databases, infrastructure |
| Edges typically represent | Transfer of control to the next step | Data/events or dependency allowing the next task to run | Connections, protocols, call direction, or message flow direction |
| Branching | `if/else`, `switch` decisions, alternate paths | Data fan-out, stream filtering/routing, or tasks consuming a shared input | One component connecting to multiple other components |
| Merging | Control branches reconverging into the same flow | Fan-in: one task needing multiple results or multiple input streams | Multiple connections converging on one component |
| Time focus | Step order and transition conditions | When data/dependencies become ready; completion order may vary | Boundaries, deployment, communication; usually does not specify execution timing |
| Use when | Explaining algorithms, branching business logic, tracing path bugs | Designing pipelines, async/parallel execution, dependencies, backpressure | Designing services, networking, storage, integration, and deployment |

**The same arrow `A → B` can carry three different meanings:**

- In a control-flow chart: after executing `A`, the program may proceed to `B`.
- In dataflow: `B` consumes `A`'s output or must wait for a dependency from `A` to finish.
- In an architecture diagram: component `A` communicates with `B` across a designed boundary, such as HTTP or events on a broker.

An arrow connecting two services is **not enough** to assert they execute sequentially. Similarly, two nodes connected by an arrow in a dataflow graph **do not necessarily** reside on two different machines or services.

## 3. One Problem, Three Diagrams

Suppose a system receives purchase orders. Before confirming, it must know that the order is valid, in stock, and passes a risk check. The confirmation result is saved and an audit event is emitted.

### 3.1. Control-Flow Chart: Sequential Decision Branches

This is **one sequential implementation** of the business workflow:

```mermaid
flowchart TD
    A([Start]) --> B[Receive order]
    B --> C{Order valid?}
    C -- No --> X[Reject order]
    C -- Yes --> D[Check inventory]
    D --> E{In stock?}
    E -- No --> X
    E -- Yes --> F[Check risk]
    F --> G{Check passed?}
    G -- No --> X
    G -- Yes --> H[Confirm order]
    H --> I[Save and record result]
    X --> Z([End])
    I --> Z
```

Read this diagram by **path of control**: the `No` branch jumps to rejection handling; the `Yes` branch leads to the next step. This drawing clearly expresses check order and early-rejection policy, yet it does not show whether checking inventory and checking risk *strictly* depend on each other or are merely coded to run one after another.

### 3.2. Dataflow Graph: True Dependencies Between Tasks

If inventory checking and risk assessment both need only **a valid order**, the two checks can be independent branches. The diagram below focuses on the **valid-order processing path**; invalid orders are returned separately as rejections by `Validate input`.

```mermaid
flowchart LR
    A[/Order/] --> B[Validate input]
    B -- Valid order --> C[Look up inventory]
    B -- Valid order --> D[Assess risk]
    B -- Order data --> E[Join results]
    C -- Stock status --> E
    D -- Risk outcome --> E
    E --> F[Confirm decision]
    F -- Result --> G[(Save order)]
    F -- Event --> H[/Audit stream/]
```

Meaning of the relationships:

1. `Validate input` produces valid data for two **fan-out** branches: `Look up inventory` and `Assess risk`.
2. Neither branch has a direct dependency edge to the other, so they *can* be scheduled concurrently if the runtime allows. Dataflow does not automatically guarantee they run on two threads or two machines.
3. `Join results` is the **fan-in** point: it must have all required data before deciding. When processing per order, results with **the same order ID** must be joined, avoiding pairing one order's stock status with another order's risk assessment.
4. The decision output branches to storage and the audit stream. If the system requires the storage transaction to succeed *before* emitting the event, an **additional dependency** must be modeled (for example via a transactional outbox); the current diagram does not express that guarantee.

One detail to read carefully: the two edges entering `Join results` express a **data condition**, not that `Look up inventory` must complete before `Assess risk`. For invalid orders, the validation task can terminate early without emitting data to either branch.

### 3.3. Architecture Diagram: Components and Communication Boundaries

One way to deploy the workflow above across multiple services can be sketched as:

```mermaid
flowchart LR
    U[Web or Mobile] -->|HTTPS| API[API Gateway]
    API -->|HTTP| O[Order Service]
    O -->|API| I[Inventory Service]
    O -->|API| R[Risk Service]
    O -->|Write data| DB[(Order Database)]
    O -->|Publish| MQ[(Event Broker)]
    MQ -->|Consume| AU[Audit Consumer]
```

This figure shows which component owns which responsibility and where communication happens. It **does not claim** whether Order Service calls Inventory before Risk or calls both concurrently. To answer that question, inspect the dataflow, sequence diagram, or implementation code. Conversely, the dataflow graph in Section 3.2 can still execute **inside a single application**; there is no requirement to split into microservices.

> **Rule for reading diagrams:** Ask first: "Does a rectangle here represent a *statement*, a *data-transformation task*, or a *deployment component*?" Only then interpret the arrows.

## 4. Why Dataflow Changes How You Think About Execution

### 4.1. Statement Order and Dependency Order Are Not Identical

In sequential imperative style:

```java
Inventory inventory = checkInventory(order);
Risk risk = assessRisk(order);
Decision decision = decide(order, inventory, risk);
```

`assessRisk` starts after `checkInventory` according to line order, even though the risk result does not use inventory data. A dataflow diagram clarifies that both tasks depend only on `order`, while `decide` depends on both results. This creates an **opportunity for asynchronous or parallel execution**.

Java 17 example using `CompletableFuture` (self-contained, compilable and runnable):

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class OrderDataflow {
    record Order(String id, int quantity) {}
    record Inventory(boolean available) {}
    record Risk(boolean approved) {}
    record Decision(boolean accepted) {}

    // Simulated functions; a real system might call APIs or databases.
    static Inventory checkInventory(Order order) {
        return new Inventory(order.quantity() <= 10);
    }

    static Risk assessRisk(Order order) {
        return new Risk(!order.id().isBlank());
    }

    public static void main(String[] args) {
        Order order = new Order("ORD-42", 3);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Inventory> inventory =
                CompletableFuture.supplyAsync(() -> checkInventory(order), executor);
            CompletableFuture<Risk> risk =
                CompletableFuture.supplyAsync(() -> assessRisk(order), executor);

            CompletableFuture<Decision> decision = inventory.thenCombine(
                risk,
                (stock, score) -> new Decision(stock.available() && score.approved())
            );

            System.out.println(decision.join()); // Decision[accepted=true]
        } finally {
            executor.shutdown();
        }
    }
}
```

Here, `supplyAsync` creates two tasks that can run independently on the executor; `thenCombine` constructs `Decision` only when **both futures complete successfully**. Which task finishes first does not alter the dependency relationship. If either future fails, the combined future completes exceptionally as well; a real application must have appropriate timeouts, error handling, task cancellation, and/or fallback policies.

Do not equate dataflow with multithreading: a scheduler may run nodes on one thread, multiple threads, or multiple machines. **The graph states what must come first; the runtime decides when and where to execute.**

### 4.2. Dataflow Does Not Eliminate Conditions or Loops

Control-flow charts typically depict `if`, `while`, and `for` using branching/looping blocks. In dataflow, conditions can live **inside an operator** or decide **which output is emitted**:

```text
Order -> validate -> filter(valid orders) -> enrich -> persist
                  \-> rejected-order stream
```

Loops in stream processing can appear as a source emitting consecutive events; dataflow systems supporting feedback can also have back-edges. Hence **not every dataflow graph is a DAG** (directed acyclic graph). Many batch or one-shot future pipelines are designed as DAGs to make dependencies easy to determine, whereas stateful/feedback stream models require specifying progress rules explicitly.

### 4.3. A Single Event Differs from an Unbounded Stream

`CompletableFuture<T>` typically describes one eventual asynchronous result; `Flow.Publisher<T>` in Reactive Streams describes **many items emitted over time**. Both can express dataflow relationships, but their concerns differ:

| Aspect | Future for a single result | Continuous event stream |
| --- | --- | --- |
| Input | One task or set of results | Sequence of events/records |
| Joining two branches | `thenCombine`, `allOf`, etc. waiting on futures | `merge`, `zip`, `join`, etc. with item, time, or key matching rules |
| Ordering | Completion dependency relationships | Event ordering, streams arriving out of sync |
| Load throttling | Futures **do not provide automatic demand-based backpressure** | Reactive Streams uses `request(n)` to signal item demand |
| Operational concerns | Timeouts, errors, executors, resources | Buffers, producer/consumer rates, backpressure, state, late data |

For example, a producer emits 10,000 events/second while the consumer handles only 1,000 events/second: a connection in an architecture diagram does not say what will happen, whereas streaming dataflow forces us to ask whether items are **buffered, blocked, throttled, batched, or dropped** per policy. Backpressure lets downstream report capacity to upstream; actual effectiveness also depends on operators, libraries, and system boundaries. Without proper throttling, queues can swell, raising latency or exhausting memory.

## 5. Common Misinterpretations When Analyzing Diagrams

| Common misconception | Accurate understanding |
| --- | --- |
| "If it has arrows, it is dataflow." | Control-flow charts and architecture diagrams also use arrows. Read **the meaning of the edges**. |
| "Two parallel branches on the diagram definitely run in parallel." | They are only **potentially data-independent**; runtime, resources, and configuration determine actual execution. |
| "Service A calling Service B means B's output is always a prerequisite for A's next step." | Architectural links only show communication channels. Dependencies must be verified via data, protocols, and execution logic. |
| "Fan-in is just connecting two lines." | A dataflow join must state **which inputs it waits for**, which key/time window it matches by, and how missing data is handled. |
| "A dataflow graph must be a DAG." | DAGs are common, though some streaming/iterative dataflows have state and feedback. |
| "Using `CompletableFuture` solves backpressure." | Futures support async result composition, not demand control for continuous streams. |
| "An architecture diagram is enough to find every bottleneck." | It identifies involved services/channels; task graphs, throughput, queues, latency, and resources are needed to conclude. |

In terms of notation, all three examples in Section 3 use Mermaid `flowchart`, yet **drawing syntax does not determine the model type**. The model type is determined by the semantics assigned to nodes, edges, conditions, and time. In team documentation, note these semantics clearly so readers do not misinterpret them.

## 6. Choosing a Diagram Based on the Question to Answer

Start from the technical question you are answering:

| Question | Preferred diagram | What else is needed for deeper conclusions |
| --- | --- | --- |
| Why was an order rejected on this branch? | Control-flow chart | Business rules, conditions, and test data |
| Which task must wait for which task? | Dataflow graph | Exact inputs/outputs, fan-in points, emission conditions |
| Can two checks be processed independently? | Dataflow graph | Resources and executor bounds to conclude true parallel execution |
| Which service owns the database and publishes events? | Architecture diagram | API contracts, permissions, transaction boundaries |
| Why does the pipeline slow down as load grows? | Dataflow graph combined with architecture diagram | Emit/consume rate metrics, queue depth, backpressure, CPU/I/O |
| Which services does one real request traverse over time? | Sequence diagram | Distributed traces and service call outcomes |

To avoid confusion, complete these three sentences before drawing: **"My nodes represent…", "My arrows mean…", "I want the reader to infer…"**. If you want to show both system links and dataflow dependencies, use **two clearly annotated diagrams** linked by task/service names, rather than overloading two indistinguishable meanings onto one arrow.

## 7. Practice Exercise

**Scenario.** A service accepts images and generates thumbnails. Before saving the result, it must (a) verify file format, (b) decode the image, and then (c) concurrently generate a thumbnail and compute a content hash. Final metadata contains the hash, thumbnail path, and file ID. The worker writes metadata to a database; another process sends a notification via a message broker.

Do three things on your own:

1. Draw a **control-flow chart** covering valid/invalid files; mark where decoding errors must be handled.
2. Draw a **dataflow graph** with two branches `thumbnail` and `hash` after decoding; mark the **fan-in** point requiring both pieces of data to create metadata. State why the two branches can complete in either order.
3. Draw an **architecture diagram** with API, image worker, object storage, database, message broker, and notification consumer. Label which links are API calls, data storage, or event publish/consume.

**Self-check hints:** the control-flow chart must show error branches; the dataflow graph must have edges `decode → thumbnail`, `decode → hash`, with both outputs entering the metadata creation step; the architecture diagram must show component boundaries. If the notification **may only be sent after metadata is saved successfully**, add a dependency or reliable event-publishing mechanism for that requirement.

## 8. Key Takeaways

When reading a diagram, identify **what nodes represent and what arrows mean** before inferring order or degree of parallelism:

- **Control flow** explains *where control goes and why it branches*.
- **Dataflow** explains *where data goes, what a task needs to run, and how results combine*.
- **Architecture** explains *which components exist, where boundaries lie, and how they connect*.

Combining these three views properly bridges business design with pipeline and deployment design, especially when explaining scheduling, fan-out/fan-in, asynchronous programming, and backpressure.
