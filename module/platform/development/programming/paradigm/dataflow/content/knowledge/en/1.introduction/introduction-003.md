# Computation Nodes, Data Edges, and Data Items

In **dataflow programming**, a program is described as a graph: data flows through transformations, and dependencies between transformations determine when work can proceed. The three concepts that form this graph are the **computation node**, the **data edge**, and the **data item/token**. Understanding these three concepts clearly helps you read and design pipelines, join processing branches, identify parallelism opportunities, and spot issues early such as bottlenecks or mismatched data joins.

For example, when processing an order, we can validate the input data, calculate the item subtotal and shipping fee on two branches, and then merge the results to compute the total. We care about **which computation depends on which computation's result**, rather than simply listing a sequence of statements executed in a fixed order.

## Learning Objectives

After this lesson, you will be able to:

- Identify nodes, edges, and data items in a dataflow graph; explain the distinct role of each component.
- Interpret the conditions under which a node executes, especially when a node has multiple inputs.
- Distinguish the static dependency graph from the actual data values produced at runtime.
- Recognize scenarios involving branching, merging, sequential passing, buffering, and backpressure.
- Map a simple graph to `CompletableFuture` in Java without confusing a single future with a multi-element data stream.

## 1. The Big Picture: The Graph and the Flowing Data

We commonly denote a dataflow graph as \(G = (V, E)\), where:

- \(V\) is the set of **nodes**: data sources, transformations, join nodes, storage sinks, etc.
- \(E\) is the set of **directed edges**: relationships indicating which node's output or readiness signal is used by which node.
- **Data items** are the actual values created and consumed as the graph runs. They are **not** a third element of the formula \(G = (V, E)\): a single edge can carry many data items over time.

```mermaid
flowchart LR
    A["Order source"] -->|"Order #42"| B["Validate data"]
    B -->|"Valid order #42"| C["Calculate subtotal"]
    B -->|"Valid order #42"| D["Calculate shipping fee"]
    C -->|"Subtotal #42"| E["Join results and compute total"]
    D -->|"Shipping #42"| E
    E -->|"Result #42"| F["Save / emit result"]
```

In this diagram, the rectangles are **nodes**, the arrows are **edges**, and labels like `Order #42` illustrate **data items** traveling along edges. Those labels are just an example for one processing pass: the edge from `Order source` to `Validate data` remains the same edge as orders `#43`, `#44`, and so on pass through.

| Component | Answers the question | Example | Pitfall to avoid |
| --- | --- | --- | --- |
| **Computation node** | *What is processed?* | `Calculate subtotal` | A node does not necessarily correspond to one thread or one server. |
| **Data edge** | *Where do results depend and travel?* | `Validate → Calculate subtotal` | A logical edge is not necessarily a socket or a physical queue. |
| **Data item** | *Which concrete value is being processed?* | `{orderId: 42, subtotal: 240000}` | A data item does not mean a single byte, a database row, or a single thread execution. |

## 2. Computation Nodes: Where Data Is Transformed

A **computation node** is a unit of work with inputs, processing rules, and outputs. For a simple single-input node, we can picture:

\[
y = f(x)
\]

For a node with multiple inputs:

\[
z = g(x, y)
\]

The notation above describes the standard computation case. In a streaming system, a node can also receive many items over time, emit **0, 1, or more** items per input item, or retain state across invocations.

### Common Node Types

| Node type | Role | Example |
| --- | --- | --- |
| **Source** | Produces or ingests data into the graph | Read logs, consume events from a queue, load a CSV file |
| **Transform / map** | Applies a computation to an input | Normalize names, compute `quantity × unitPrice` |
| **Filter** | Keeps or drops certain items | Pass through only valid orders |
| **Split / route** | Directs data to one or more processing paths | Route events by type; send the same order to two calculations |
| **Join / combine** | Coordinates results from multiple inputs | Match subtotal and shipping fee by `orderId` |
| **Aggregate / stateful** | Accumulates information across multiple items | Count orders per minute |
| **Sink** | Outputs results outside the graph | Write to a table, send notifications, write a report |

A node can be **stateless** (its output depends only on the current input data) or **stateful** (depends on previously processed items as well). For example, `subtotal = quantity × unitPrice` is usually stateless, whereas total revenue over the last 5 minutes requires storing state or using a windowing mechanism.

### When Does a Node Run?

An important property of dataflow is that **input readiness** creates the opportunity to execute. In a simple model:

1. `Calculate subtotal` takes a valid order as input; once it receives an order, it can start calculating.
2. `Calculate shipping fee` also receives that order; if the two calculations do not depend on each other, they **can** run concurrently.
3. `Join results` needs both the subtotal and the shipping fee **for the same order** before it can compute the total.

This does not mean every framework runs immediately as soon as a value appears. The system may still be constrained by execution scheduling, resources, buffer capacity, or data-matching rules. **Having all dependencies satisfied is a data condition; having CPU/threads to run is an operational condition.**

## 3. Data Edges: Dependencies and Pathways

A **directed edge** `A → B` indicates that `B` needs a result, data, or completion signal from `A`. At the design level, an edge answers two questions: **which output of `A` connects to which input of `B`**, and **what contract must that input satisfy**.

Depending on the model, an edge may have characteristics such as:

- **Data type:** e.g., `Order`, `ValidatedOrder`, `Money`, `OrderTotal`.
- **Ordering:** data on the same channel may or may not preserve order, depending on the system.
- **Buffering:** an edge may correspond to a bounded buffer/queue, an unbounded one, or no explicit queue.
- **Transfer mode:** pushing data (`push`), pulling data (`pull`), passing a future value (`future`), or transporting over a network.
- **Error/completion rules:** data, errors, and stream completion may be represented separately; exact behavior is determined by the API.

**A logical edge is not by default a network stream or a queue.** For instance, `CompletableFuture` expresses dependencies between stages, while Reactive Streams models a stream of items with a receiver-driven item request mechanism. The same arrow in an architecture diagram can be implemented using very different mechanisms.

### One Edge, Many Items

Suppose the edge `Source → Validate` receives items in sequence:

```text
Time          t0                 t1                 t2
Edge A → B    Order(#42)        Order(#43)        Order(#44)
```

The graph has **one edge `A → B`**, not three edges. `#42`, `#43`, `#44` are three data items arriving at different times. Thanks to this distinction, we can draw a pipeline once and use it to process millions of events.

### Edges and Backpressure

If a source pushes 200 orders/second while the next node can steadily process only 150 orders/second, the backlog can grow by about 50 orders/second without limits or throttling. After 60 seconds, the number of pending items can grow by roughly **3,000 orders**, assuming the rates persist. The system needs an explicit policy: slow down the emitter (backpressure), bound the pending count, scale up capacity, or have an appropriate rejection/persistence strategy.

An arrow in a diagram is not enough to claim the system has backpressure. That is a property of **the edge's protocol and implementation**.

## 4. Data Items: Actual Values Flowing Through the Graph

A **data item** is an element that nodes send, receive, or process. Depending on the system, documentation may call it a *value*, *item*, *record*, *message*, *event*, or *token*. These terms are closely related but not always synonymous:

| Term | Common meaning | Note |
| --- | --- | --- |
| **Value / item** | A value or one element of a stream | Can be a number, string, object, or complex structure |
| **Token** | A unit passed/consumed under dataflow semantics | In some models, available token counts determine whether a node can *fire* |
| **Record** | A record containing fields | Not necessarily a database row |
| **Message / event** | A message or event tied to a transmission/delivery process | Often carries metadata, though the exact contract depends on the system |
| **Batch** | A group of items processed as a unit | One batch may contain many records; it should not automatically be treated as a single individual token in every model |

For example, data items along the edges of the order pipeline may have different types:

```text
Order          = {orderId: "ORD-42", quantity: 2, unitPrice: 120000, shippingFee: 15000}
SubtotalResult = {orderId: "ORD-42", subtotal: 240000}
ShippingResult = {orderId: "ORD-42", shippingFee: 15000}
OrderTotal     = {orderId: "ORD-42", total: 255000}
```

Here `orderId` is the **correlation key** used to join the two branches correctly. If one branch processes order `ORD-42` slower than `ORD-43`, joining "whichever result arrives first from each branch" could produce an incorrect total. The join node must have an appropriate matching rule: by key, by position, by time window, or by well-defined semantics.

In real systems, a data item may also carry `eventId` for deduplication, `timestamp` for event-time processing, schema version, or tracing context. These fields are useful in distributed execution but are not always required in introductory examples.

### Tokens Are Not a Promise of "Once-Only Computation"

In classical dataflow models, a node can *fire* when it receives enough required tokens on its input ports, consuming input tokens and emitting new tokens. However, receiving a token **does not guarantee** that external side effects happen exactly once. If retries occur after failures, a record may be reprocessed; you must design idempotency and delivery guarantees according to application requirements.

## 5. Branching, Merging, and Consumption Rules

### Branching (Fan-out)

In the order diagram, `Validate data` has two outgoing edges. The two calculations need the same order, though they only use different fields.

```mermaid
flowchart TD
    A["ValidatedOrder #42"] --> B["Calculate subtotal"]
    A --> C["Calculate shipping"]
    B --> D["Subtotal #42"]
    C --> E["Shipping #42"]
```

Do not assume every fan-out automatically duplicates items to all receivers. There are at least two distinct needs:

- **Broadcast:** both `B` and `C` must receive `Order #42`.
- **Work distribution:** `B` *or* `C` processes `Order #42` to share load.

If both branches need the same data to compute two complementary results, broadcast or two independent dependencies accurately reflect the intent. If they are two workers doing the same job, work distribution may be more appropriate. This behavior depends on the API and channel wiring.

### Merging (Fan-in / Join)

A join node must know *which input goes with which input*. In the example:

\[
\mathrm{total}(id) = \mathrm{subtotal}(id) + \mathrm{shippingFee}(id)
\]

The condition for computing correctly is that both `subtotal(id)` and `shippingFee(id)` are present for the **same** `id`.

```mermaid
flowchart LR
    S1["Subtotal(ORD-42) = 240000"] --> J["Join by orderId"]
    S2["Shipping(ORD-42) = 15000"] --> J
    J --> R["Total(ORD-42) = 255000"]
```

When moving from a single order to a continuous stream, you must also decide how to handle late arrivals, a missing branch, duplicates, or timeouts. That is the responsibility of the join contract and operational policy, not something to infer merely from the drawing.

## 6. A Pass Through the Graph: Step-by-Step Example

Consider order `ORD-42` with quantity `2`, unit price `120,000` VND, and shipping fee `15,000` VND. Assume inputs are validated and monetary amounts are stored as integers representing **VND**, avoiding binary floating-point rounding errors.

| Step | Node | Incoming data | Outgoing data |
| --- | --- | --- | --- |
| 1 | Source | Order request | `Order(ORD-42, 2, 120000, 15000)` |
| 2 | Validate | `Order` | `ValidatedOrder(ORD-42, …)` if valid |
| 3a | Calculate subtotal | `ValidatedOrder` | `Subtotal(ORD-42, 240000)` |
| 3b | Calculate shipping | `ValidatedOrder` | `Shipping(ORD-42, 15000)` |
| 4 | Join and add | Two results with the same `orderId` | `OrderTotal(ORD-42, 255000)` |
| 5 | Sink | `OrderTotal` | Persist or display total |

Steps `3a` and `3b` are data-independent and thus **potentially parallel**. However, `4` must wait for both results. If step `3b` takes 100 ms and `3a` takes 10 ms, the join cannot complete before `3b` finishes. Actual duration also depends on scheduling overhead, resource contention, and implementation details.

Notably, if there are 10,000 orders, the diagram **does not need to be drawn 10,000 times**. Usually there is a single logical structure, while each order is a set of data items passing through that structure. Some systems may dynamically create graphs or tasks at runtime; that detail does not change the distinction among the three core components.

## 7. Implementing a Small Graph with `CompletableFuture` in Java

`CompletableFuture` is well suited to illustrate dataflow for **a single asynchronous computation producing a single result**. The following example uses Java 17+, creating two independent branches from the same order and joining them when both have results.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class OrderDataflowDemo {
    record Order(String id, int quantity, long unitPrice, long shippingFee) {}
    record Amount(String orderId, long value) {}
    record Invoice(String orderId, long subtotal, long shippingFee, long total) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            // Source: one data item is one Order.
            CompletableFuture<Order> order = CompletableFuture.completedFuture(
                    new Order("ORD-42", 2, 120_000L, 15_000L));

            // Two nodes sharing an input, independent of each other.
            CompletableFuture<Amount> subtotal = order.thenApplyAsync(
                    o -> new Amount(o.id(), Math.multiplyExact((long) o.quantity(), o.unitPrice())),
                    executor);

            CompletableFuture<Amount> shipping = order.thenApplyAsync(
                    o -> new Amount(o.id(), o.shippingFee()),
                    executor);

            // Join node runs only when both futures complete normally.
            CompletableFuture<Invoice> invoice = subtotal.thenCombine(shipping, (s, f) -> {
                if (!s.orderId().equals(f.orderId())) {
                    throw new IllegalStateException("Mismatched order join");
                }
                return new Invoice(
                        s.orderId(), s.value(), f.value(), Math.addExact(s.value(), f.value()));
            });

            System.out.println(invoice.join());
            // Invoice[orderId=ORD-42, subtotal=240000, shippingFee=15000, total=255000]
        } finally {
            executor.shutdown();
        }
    }
}
```

In the code:

- `thenApplyAsync` creates a **transformation node** and connects the dependency from the future holding `Order` to the result future; the executor allows the two branches to be scheduled on different threads.
- `thenCombine` creates a **join node** requiring both results. If one future completes with an error, `invoice` also fails to produce a normal result; `join()` will throw the corresponding exception wrapped in `CompletionException` in the case of exceptional completion.
- `Order`, `Amount`, and `Invoice` are the **data item types** carried across dependencies; each instance is a concrete value.
- A `CompletableFuture<T>` completes **once** with a single `T` value or an exception. It does not represent an unbounded stream of `T` and does not provide per-item backpressure.

If you need to process **a stream of many orders** where the receiver actively requests how many items it can handle, look into `java.util.concurrent.Flow` or Reactive Streams–compliant libraries. In that model, `Publisher` emits multiple `onNext(item)` signals, `Subscriber` requests via `Subscription.request(n)`, and `onError`/`onComplete` mark errors/completion. For batch-processing graphs or process networks, edges and tokens may be defined differently.

## 8. Data Contracts Determine Whether the Graph Is Correct

In real implementations, a connection on a diagram should correspond to a verifiable contract. Use these questions during design or review:

| Question | Why does it matter? | Example |
| --- | --- | --- |
| What **types** does a node accept/emit? | Avoids mismatched types or units | `unitPrice` is an integer amount in VND, not a floating-point dollar figure |
| Do items have a **correlation key**? | Joins data from multiple branches accurately | `orderId` used for both subtotal and shipping |
| Is the edge **broadcast or work-distribution**? | Determines which items each consumer receives | Two calculations for the same order require broadcast |
| Does **order** need to be preserved? | Avoids wrong assumptions under parallel execution | Result `#43` may return before `#42` |
| Is the node **stateful**? | Determines concurrency handling and state storage | Windowed event counting requires storing state |
| What if input is **errored/missing/duplicate**? | Prevents hung joins, wrong numbers, or duplicate writes | Set timeouts, emit errors, deduplicate per requirements |
| What if output rate is **slower than input rate**? | Prevents unbounded buffer growth | `request(n)`, concurrency limits, or bounded queues |

Two very common mental traps to avoid:

1. **"An arrow means reliable data transmission is already in place."** An arrow only describes a logical relationship; ordering, retries, backpressure, delivery guarantees, and stream closing must be implemented separately.
2. **"Two branches guarantee parallel execution."** Data independence creates the *possibility* of parallelism, but the system may still execute sequentially due to a single-threaded executor, resource limits, or the scheduler.

## 9. Self-Check

**Question 1.** In the graph `A → B → C`, 1,000 events flow sequentially from `A` through `B` to `C`. How many logical edges are there, and how many input data items are there if each event is represented by one item?

**Answer:** There are **2 edges** (`A → B`, `B → C`) and **1,000 input items**. The number of output items at `B`/`C` depends on whether nodes transform, filter, or duplicate items.

**Question 2.** `subtotal(ORD-42)` arrives before `shipping(ORD-41)`. Should the join node add these two values together because they arrived close in time?

**Answer:** **No**. They must be joined according to the defined rule—in this example, matching `orderId`. Arrival timing does not establish that two items belong to the same order.

**Question 3.** Why is a diagram with two independent branches insufficient to prove the two branches will run on two threads?

**Answer:** A graph represents **data dependencies**, not thread counts or scheduler policies. Potential parallelism becomes actual parallel execution only with appropriate mechanisms and resources.

**Question 4.** If a producer continuously emits 500 items/second while the consumer processes 400 items/second, what issue should be checked first?

**Answer:** Check the **backpressure or buffer-bound policy**, because the backlog can grow by 100 items/second if unthrottled. Also evaluate processing capacity, concurrency limits, and overload behavior.

## Key Takeaways

- **Nodes** describe work; **edges** describe dependencies/pathways; **data items** are the concrete values appearing at runtime.
- The graph usually stays fixed while many items flow through over time; **the number of edges does not grow with the number of items**.
- A join node must wait for the **exact** required set of inputs, especially when multiple events run interleaved.
- Dataflow enables concurrency, pipelining, and distribution, but parallelism, ordering, error handling, and backpressure are implementation decisions that must be designed explicitly.

From these three components, you can move on to dataflow graphs, execution semantics, scheduling, data channels, and APIs like `CompletableFuture` or Reactive Streams without conflating **graph shape** with **how the system actually executes**.
