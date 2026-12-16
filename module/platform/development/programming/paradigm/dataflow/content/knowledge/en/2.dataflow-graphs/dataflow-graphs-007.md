# Fan-Out, Fan-In, and Multi-Input Nodes in Dataflow Graphs

> **Core Focus:** In a dataflow graph, **fan-out** sends a node's output to multiple processing branches, while **fan-in** brings results from multiple branches together into one place. When a node has **multiple inputs**, the most important task is defining **which inputs it requires, by what rule they are combined, and when it is allowed to run**.

This lesson sits in the **Dataflow Graphs** section of the dataflow programming paradigm. It builds the foundation for designing pipelines, joining streams, task scheduling, backpressure, and distributed processing, while connecting to implementations using `CompletableFuture` and Reactive Streams.

## 1. Real-World Problem: One Request, Multiple Processing Steps

Suppose an e-commerce service needs to calculate a price quote and decide whether to accept an order. After order validation, the system must:

1. Compute the item total after discount.
2. Compute the shipping fee.
3. Check order eligibility rules.
4. Produce the final result only when **all three** results are ready.

The three middle steps all use the validated order and can execute independently. The final step must wait for outputs from all three.

~~~mermaid
flowchart TD
    A["Order"] --> B["Validate"]
    B --> C["Calculate discount"]
    B --> D["Calculate shipping fee"]
    B --> E["Check eligibility"]
    C --> F["Combine results"]
    D --> F
    E --> F
    F --> G["Quote / reject"]
~~~

There are two spots in this graph to read closely:

- The **Validate** node has **one output used by three nodes**. That is **fan-out**.
- The **Combine results** node requires **three inputs**. That is **fan-in** with a multi-input node.

Branches C, D, and E have the **opportunity** to run concurrently, though the graph alone does not guarantee true parallel execution: that still depends on the executor, scheduler, I/O, and available resources.

### Learning Objectives

After this lesson, you will be able to:

- Draw graphs with explicit fan-out, fan-in, and input ports.
- Distinguish **broadcast**, **partition**, **merge**, **zip**, **combine latest**, and **keyed join**.
- Specify firing conditions for multi-input nodes, even when data arrives asynchronously.
- Implement fan-out and fan-in nodes using Java `CompletableFuture`.
- Identify bugs involving mismatched record pairing, missing inputs, buffer growth, error handling, and out-of-order execution in distributed setups.

## 2. Concepts to Distinguish

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Fan-out** | Which branches receive a given output? | Validated order goes to three calculations |
| **Fan-in** | Which branches feed data into a single node? | Item price, shipping fee, and check result go into the aggregator |
| **Multi-input node** | Which inputs are required to produce a valid output? | Quote only when both item price and shipping fee exist |
| **Merge** | How are item streams combined into one stream? | Events from two sources emitted together to one processor |
| **Join / correlation** | Which items across two streams belong to the same entity? | Pair payment and shipment with matching `orderId` |
| **Barrier / all-of** | When have all required branches completed? | Run final step once three tasks all finish |

In a directed graph, **edges** represent data flow or dependencies, and **nodes** represent processing operations. Two nodes receiving input from the same source **does not mean** they depend on each other.

Distinguish **graph shape** from **processing rules**. Seeing two arrows enter a node is not enough to tell whether it is addition, positional pairing, picking latest values, or keyed correlation. The rule must be specified explicitly.

## 3. Fan-Out: One Result, Multiple Consumers

### 3.1. Broadcast: every branch receives the same item

With **broadcast**, each input item is delivered to all branches that need it:

~~~mermaid
flowchart LR
    A["Data X"] --> B["Broadcast"]
    B --> C["Branch 1 receives X"]
    B --> D["Branch 2 receives X"]
    B --> E["Branch 3 receives X"]
~~~

If the source emits three items `X1, X2, X3`, in an ideal broadcast model:

| Source Item | Branch 1 | Branch 2 | Branch 3 |
| --- | --- | --- | --- |
| `X1` | `X1` | `X1` | `X1` |
| `X2` | `X2` | `X2` | `X2` |
| `X3` | `X3` | `X3` | `X3` |

**Use case:** a transaction event is sent simultaneously to fraud detection, analytics aggregation, and business audit logging.

**Watch out for mutable data:** two branches receiving **the same object reference** does not mean each branch gets an independent copy. If one branch mutates a shared object, another branch may observe unintended state. Safe approaches are passing immutable data, creating copies when needed, or defining explicit data ownership.

### 3.2. Partition: each item goes to one chosen branch

**Partitioning** (routing) also splits a stream, but **does not send every item to every branch**. Instead, each item is routed to an appropriate branch by a rule.

~~~mermaid
flowchart LR
    A["Order"] --> B{"Region?"}
    B -->|"North"| C["North Worker"]
    B -->|"Central"| D["Central Worker"]
    B -->|"South"| E["South Worker"]
~~~

For instance, if `order.region == "South"`, the order routes to the South branch. In an exclusive partitioning model, each order goes to only one branch at this routing step.

In distributed processing, `hash(orderId) % N` may select the worker. When the same key always routes to the same partition under a fixed configuration, records for that key are easier to process in order; however, **never assume** the system automatically guarantees global ordering or preserves the mapping when partition count changes.

### 3.3. How does broadcast differ from partition?

| Property | Broadcast | Partition |
| --- | --- | --- |
| Each item goes to | Multiple or all receiving branches | One branch chosen by a rule |
| Purpose | Share one piece of data across multiple processing types | Distribute load or route by data attributes |
| Example | Run risk check and fee calculation concurrently | Route orders by region |
| What to control | Copy/emit cost, slow branches, shared mutable data | Load skew, hot keys, per-partition ordering |

**Note:** Attaching two subscribers to two **cold streams** can cause the source to execute **twice**, depending on the library and declaration. Therefore, to broadcast a **single source read**, pick an explicit sharing/multicasting mechanism and understand subscription lifecycles; drawing two arrows alone does not prove the source is shared.

## 4. Fan-In: Multiple Paths Converging on One Node

Fan-in is the shape of **multiple incoming edges reaching one node**. There are at least two common semantic groups:

1. **Combining results of finite tasks:** a node waits for required results and computes a new output—for example, taking both item subtotal and shipping fee to add them.
2. **Combining multi-item streams:** a node continuously receives data from multiple sources under a specific rule, such as `merge`, `zip`, `combineLatest`, or keyed `join`.

Do not conflate these two groups. A node combining results of three independent computations usually needs **all three values** once; a `merge` node over two streams typically **emits immediately** as each item arrives.

### 4.1. Merge: interleaving items from multiple streams

~~~mermaid
flowchart LR
    A["Source A"] --> M["Merge"]
    B["Source B"] --> M
    M --> O["Combined event stream"]
~~~

Given stream A with `A1, A2` and stream B with `B1, B2`, one **possible** output is:

~~~text
A1 → B1 → B2 → A2
~~~

`Merge` preserves items from both streams without **pairing A1 with B1**. When both sources run concurrently, the interleaving order usually depends on arrival timing and execution scheduling. Some libraries guarantee per-source ordering, yet you should not assume this across every implementation or concurrent setup.

**Use when:** multiple sources emit the same event type and a downstream processor can handle each event independently.

### 4.2. Zip: pairing items by position

**Zip** waits for the *i*-th item from **each** source to create the *i*-th pair:

~~~text
A:    A1 ---- A2 ---- A3
B:       B1 ---- B2
Zip: (A1,B1) (A2,B2)
~~~

If one source has only two items, a standard two-source zip produces only **two pairs**. Depending on the library, leftover unmatched items from the longer source may be discarded or cancelled when the shorter source completes.

**Use when:** items in two streams already share **positional alignment**. `Zip` is **unsuitable** if items can be dropped or arrive in different orders across sources when you expect correlation by `orderId`.

### 4.3. Combine latest: pairing the most recent values

**Combine latest** emits once **every source has produced at least one item**, and thereafter typically emits a new combination whenever any source updates, using the latest values from the other sources.

Suppose events occur in this sequence:

| Time | Source A | Source B | Emitted Combined Value |
| --- | --- | --- | --- |
| `t1` | `A1` | None yet | Nothing emitted |
| `t2` | `A2` | None yet | Nothing emitted |
| `t3` | — | `B1` | `(A2, B1)` |
| `t4` | — | `B2` | `(A2, B2)` |
| `t5` | `A3` | — | `(A3, B2)` |

There is no `(A1, B1)` pair because by the time `B1` arrived, A's latest value was already `A2`.

**Use when:** representing current state, such as combining slider position with display settings or latest sensor readings. If computations must match **exact records by ID**, use a keyed join or another correlation mechanism.

### 4.4. Keyed join: pairing records belonging to the same entity

Suppose the system receives two streams:

~~~text
Payments:  (orderId=17, PAID)   (orderId=18, PAID)
Shipments: (orderId=18, READY)  (orderId=17, READY)
~~~

Positional `zip` would pair the **wrong orders**. A correct join must use the condition:

~~~text
payment.orderId == shipment.orderId
~~~

The desired output is:

~~~text
(orderId=17, PAID, READY)
(orderId=18, PAID, READY)
~~~

In continuous streams, joins typically retain **pending state** to match when the counterpart arrives. If events can be delayed or never arrive, set wait bounds (window/TTL) and specify how to handle late events, duplicates, and memory eviction.

### 4.5. All-of / barrier: waiting for all branches before continuing

~~~mermaid
flowchart LR
    A["Task A"] --> J["Barrier: A and B and C"]
    B["Task B"] --> J
    C["Task C"] --> J
    J --> O["Next step"]
~~~

A **barrier** commonly appears in finite work graphs. The downstream node fires only when all required dependencies reach readiness under the contract.

For example, Java's `CompletableFuture.allOf(a, b, c)` returns a future that completes once all source futures complete; if any future fails, the combined future may complete exceptionally. It **does not** automatically collect typed results; values must be retrieved individually after the barrier succeeds.

### 4.6. Race / first result is not the same as an all-inputs join

Sometimes you only need the first result from two redundant sources:

~~~text
Region A API ─┐
              ├→ Pick first completed result
Region B API ─┘
~~~

This is a **first-completed** policy, distinct from a barrier waiting on every branch. In Java, `CompletableFuture.anyOf(a, b)` completes with whichever future **finishes first**—whether success **or error**; it neither automatically picks "first successful result" nor cancels the remaining future. Explicit prioritization, error handling, and cancellation logic are required if you want that behavior.

## 5. When Does a Multi-Input Node Fire?

Consider a node with input ports `price`, `shippingFee`, and `approved`:

~~~mermaid
flowchart LR
    P["price: 450000"] --> N["Assemble quote"]
    S["shippingFee: 20000"] --> N
    A["approved: true"] --> N
    N --> Q["Quote(total=470000)"]
~~~

For the quote node, the contract might read:

~~~text
Inputs:
  price: Integer
  shippingFee: Integer
  approved: Boolean

Ready when:
  price, shippingFee, and approved are all present,
  and all belong to the same order

Output:
  approved = true  → Quote(price + shippingFee)
  approved = false → Rejected(reason)
~~~

Questions to answer **before writing code**:

1. **Which ports are required?** Are all three ports mandatory, or is one optional?
2. **What defines one input set?** Matched by position, same `orderId`, same timestamp, or latest value?
3. **When does it fire?** Once a full set arrives, whenever any value updates, or when a batch/window closes?
4. **What happens after firing?** Consumed once, retained as latest, or reusable for recomputation?
5. **What if an input is missing or fails?** Keep waiting, time out, drop the record, return a partial result, or fail everything?
6. **What if inputs arrive too fast?** What bounded buffer, demand mechanism, drop policy, or concurrency limit applies?

For finite tasks, "all inputs ready" usually means **the futures completed successfully**. For a stream, it may mean **a matched pair by key**, **aligned items by position**, or **initial values from all sources**. Multiple arrows entering a node do not determine this rule on their own.

## 6. Java 17 Example: Fan-Out and Fan-In with `CompletableFuture`

Goal: after validation, run three independent calculations; the combining node produces a quote only once both monetary amounts and the eligibility check are available. This example uses `int` for sample amounts; real monetary systems must choose appropriate currency representations and rounding rules.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FanOutFanInDemo {
    record Order(String id, int subtotal, String region) {}
    record Charges(int discountedPrice, int shippingFee) {}
    record Quote(String orderId, int discountedPrice,
                 int shippingFee, int total) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        try {
            Order input = new Order("ORD-17", 500_000, "HCM");

            // Shared source: emits Order only after validation.
            CompletableFuture<Order> validated =
                CompletableFuture.supplyAsync(
                    () -> validate(input), executor);

            // Fan-out: all three independent nodes receive validated's result.
            CompletableFuture<Integer> discounted =
                validated.thenApplyAsync(
                    FanOutFanInDemo::discount, executor);

            CompletableFuture<Integer> shipping =
                validated.thenApplyAsync(
                    FanOutFanInDemo::shippingFee, executor);

            CompletableFuture<Boolean> approved =
                validated.thenApplyAsync(
                    FanOutFanInDemo::checkEligibility, executor);

            // Fan-in 1: waits for two Integer inputs.
            CompletableFuture<Charges> charges =
                discounted.thenCombine(
                    shipping, Charges::new);

            // Fan-in 2: waits for Charges and Boolean.
            CompletableFuture<Quote> result =
                charges.thenCombine(approved, (cost, isApproved) -> {
                    if (!isApproved) {
                        throw new IllegalStateException("Order rejected");
                    }
                    return new Quote(
                        input.id(),
                        cost.discountedPrice(),
                        cost.shippingFee(),
                        cost.discountedPrice() + cost.shippingFee()
                    );
                });

            System.out.println(result.join());
            // Quote[orderId=ORD-17, discountedPrice=450000,
            //       shippingFee=20000, total=470000]
        } finally {
            executor.shutdown();
        }
    }

    static Order validate(Order order) {
        if (order.subtotal() < 0 || order.id().isBlank()) {
            throw new IllegalArgumentException("Invalid order");
        }
        return order;
    }

    static int discount(Order order) {
        return order.subtotal() - order.subtotal() / 10;
    }

    static int shippingFee(Order order) {
        return "HCM".equals(order.region()) ? 20_000 : 40_000;
    }

    static boolean checkEligibility(Order order) {
        return order.subtotal() <= 5_000_000;
    }
}
~~~

Reading the code's dependency graph:

~~~mermaid
flowchart TD
    V["validated"] --> D["discounted"]
    V --> S["shipping"]
    V --> A["approved"]
    D --> C["charges"]
    S --> C
    C --> R["result"]
    A --> R
~~~

- `validated` produces one `Order` result that is **fanned out** to three operations.
- `discounted` and `shipping` form a two-input join node via `thenCombine`, returning `Charges`.
- `result` is the next join node: produces `Quote` only when `Charges` exists and `approved == true`.
- `join()` blocks only where the final result is retrieved; it does not serialize the independent branches.
- In this example, all steps share **the same order** because they all depend on one `validated` instance. For a multi-order stream, you must correlate by `orderId` when joining.

**Limitations to remember:** `thenApplyAsync` submits work to an executor; it does not guarantee all three functions start simultaneously. `thenCombine` joins **one result per future**, not a `merge` of multi-item streams. If any future fails, dependent futures can complete exceptionally, and `join()` can throw `CompletionException`. Handle errors, timeouts, and in-flight tasks according to application needs.

### What if there are four or more inputs?

You can chain multiple `thenCombine` nodes, group values into `record` types, or use `CompletableFuture.allOf` to wait for all futures and then read each branch's value. Choose a structure that keeps **input ports and data types clear**, avoiding deeply nested chains that are hard to read.

Conceptual example:

~~~java
CompletableFuture<Void> ready =
    CompletableFuture.allOf(futureA, futureB, futureC);

CompletableFuture<Result> result = ready.thenApply(ignored ->
    combine(futureA.join(), futureB.join(), futureC.join()));
~~~

Here `combine` represents an application-defined business function, while `futureA`, `futureB`, and `futureC` are previously created futures. `allOf` acts as a barrier; only after the barrier succeeds are the three results read.

## 7. Moving from Futures to Reactive Streams

A `CompletableFuture` usually represents **one value available in the future**. Reactive Streams represents a source emitting **multiple values over time** alongside a data-demand protocol (*demand*).

Several stream-combining operations commonly appear in reactive libraries such as Project Reactor:

~~~java
// Project Reactor API illustration (requires reactor-core dependency).
Flux<String> first = Flux.just("A1", "A2");
Flux<String> second = Flux.just("B1", "B2");

// Merge: emits items from both sources into one combined stream.
Flux<String> merged = Flux.merge(first, second);

// Zip: pairs the i-th item of first with the i-th item of second.
Flux<String> paired = Flux.zip(
    first, second, (a, b) -> a + "/" + b);
~~~

This example assumes `reactor.core.publisher.Flux` is imported. `paired` produces `A1/B1`, `A2/B2`; the interleaving order from `merged` depends on source emission and scheduler execution. The snippet shows **the operators**; actual emission still requires subscribing/consuming according to the library's lifecycle.

When multiple sources need to combine their latest states, use the **combine latest** operator; when events carry `orderId`, use **keyed correlation/join**, typically with a window or temporary state store. Never pick `zip` just because there are two sources.

### Backpressure when one node receives multiple sources

Suppose two sources feed a single `merge` node:

~~~text
Source A: 8,000 events/sec ─┐
                            ├→ Merge → Consumer: 2,000 events/sec
Source B: 4,000 events/sec ─┘
~~~

If the input rate remains 12,000 events/second while downstream processes 2,000 events/second, queued data grows at **10,000 events/second** without load control. This illustrative calculation assumes constant rates and no dropped items.

A safe design should consider:

- **Demand:** how many items can downstream request? In Reactive Streams, `Subscription.request(n)` expresses how many additional items may be delivered; it is **not** a per-second rate limit.
- **Buffer:** at most how many pending items can each branch hold? Unbounded buffers can exhaust memory.
- **Slow branch:** in `zip`/`join`, a fast source can pile up many values if the other source lags or stops emitting.
- **Fairness:** if source A produces far more events, do we need priority or quotas so source B is not starved?
- **Unpausable sources:** when upstream is an independent push source, use alternatives like bounded buffers, durable queues, controlled dropping, or overload rejection.

**Backpressure is part of the operational contract**, not an automatic feature created just by drawing multiple input arrows. Actual load control depends on the publisher, operators, and external-source integration.

## 8. Risks When Merging Branches

### 8.1. Missing inputs and hanging at the join

If an order has a shipping fee yet discount calculation never finishes, a strict aggregator can **wait forever**. Therefore, define deadlines and fallback outcomes: timeouts, errors, business-approved defaults, or request cancellation.

An optional value should be modeled explicitly—such as `Optional<Discount>` or a "no discount applied" state—rather than letting the node wait on an item that will never arrive.

### 8.2. Pairing the wrong entities

Two streams running at different speeds do not guarantee that the *i*-th items belong to the same order. Positional pairing when records carry `orderId` can produce **cross-order quotes or states**. Explicitly define keys and handle missing, duplicate, or late records.

### 8.3. Errors, cancellation, and side effects

One branch failing can fail the join point, yet sibling branches **do not necessarily stop on their own**. If branches already wrote to a database or sent notifications, cancelling a future cannot undo side effects. When retries are needed, design **idempotent** tasks or deduplication mechanisms.

### 8.4. Completion order does not equal input order

Fan-out branches can finish in different orders across runs. If the business requires ordering, add explicit constraints, key partitioning, or sequence-number re-ordering. Never infer completion order from node positions in a diagram.

### 8.5. Load skew and bottlenecks

Suppose three branches take 40 ms, 80 ms, and 300 ms and run in parallel after validation. The join node must wait for **the 300 ms branch**; with small coordination overhead, waiting time is close to **300 ms**, not `40 + 80 + 300 = 420 ms`. However, under resource contention or queuing, actual duration also includes scheduling wait, network overhead, and combining cost. Total graph latency is governed by the **critical path**, resource limits, and bottlenecks.

## 9. Multi-Branch Graph Design Process

1. **List the final outputs.** Example: `Quote(orderId, discountedPrice, shippingFee, total)`.
2. **Trace dependencies backward.** What data is needed to build `Quote`? Which branches are genuinely independent?
3. **Choose the fan-out type.** Broadcast one value to multiple computations, or partition records to spread load?
4. **Specify join conditions.** Wait for all futures, merge individual events, positional zip, latest state, or keyed join?
5. **Define each port's contract.** Data type, key, required/optional, time bounds, and reliability.
6. **Design error and overload paths.** Timeouts, cancellation, retries, concurrency limits, buffers, backpressure, late-event handling.
7. **Test with skewed scenarios.** Have branch B finish before A; drop C; send duplicate keys; stop one source early.

A good diagram should state at least **node names**, **data on edges**, **correlation keys** where applicable, and **join firing rules**. That lets readers understand both the graph's shape and its behavior.

## 10. Practice Exercise: Synchronizing Payment and Inventory

**Requirement:** A system receives two independent event streams:

- Payment: `PaymentConfirmed(orderId, paidAt)`.
- Inventory: `StockReserved(orderId, reservedAt)`.

Only when **both** events for **the same** `orderId` have appeared does the system emit `OrderReady(orderId)`. Either stream may arrive late; events sometimes arrive duplicated.

Answer:

1. Is this fan-out, fan-in, or both?
2. Can positional `zip` be used to pair them?
3. What state must be stored per `orderId`?
4. What should happen to an order that has payment without stock reservation?
5. How do you prevent emitting `OrderReady` twice when an event is redelivered?

<details>
<summary>Suggested solution</summary>

This is **fan-in** between two streams with a **join keyed by `orderId`**. Do not use positional `zip` because the two streams can have different orders or missing items.

~~~mermaid
flowchart TD
    P["PaymentConfirmed(orderId)"] --> J["Join by orderId"]
    S["StockReserved(orderId)"] --> J
    J --> G{"Both states present?"}
    G -->|"Yes, not emitted yet"| R["OrderReady(orderId)"]
    G -->|"No"| W["Store state, keep waiting"]
~~~

For each `orderId`, state can include `paymentConfirmed`, `stockReserved`, last updated timestamp, and a `readyEmitted` flag. When both conditions are true and not yet emitted, emit the result and mark it emitted (or use appropriate durable storage/idempotency).

Set a **TTL/timeout** on pending state; events arriving after the deadline must have a clear policy. In distributed systems that replay after failures, an in-memory flag alone is **insufficient** to prevent duplicate emissions across restarts. Use unique keys, an outbox, or durable deduplication as needed.

</details>

### Self-Check Questions

1. **Are fan-out and partition the same?** No. Broadcast delivers the same item to multiple branches; partitioning routes each item to one chosen branch.
2. **Does merging two streams wait for one item from each?** Typically no; it can emit each item individually as it arrives.
3. **Does `zip` automatically correlate by `orderId`?** No; `zip` pairs by position, not business keys.
4. **When does `combineLatest` emit?** Once every source has emitted at least one value, and then on source updates per operator semantics.
5. **When should you use `thenCombine`?** When combining results of two `CompletableFuture` instances after both are ready.
6. **Why are fan-in nodes prone to bottlenecks?** They may have to wait for slow branches, buffer unmatched data, and absorb combined load from multiple sources.

## 11. Terms to Remember

| Term | Brief Meaning |
| --- | --- |
| **Fan-out** | One node providing output to multiple branches |
| **Broadcast** | The same item delivered to multiple branches |
| **Partition** | Routing each item by a rule |
| **Fan-in** | Multiple branches feeding data into one node |
| **Merge** | Combining items from multiple streams without requiring pairing |
| **Zip** | Pairing items across streams by position |
| **Combine latest** | Combining the most recent current values |
| **Keyed join** | Pairing items sharing the same business key |
| **Barrier / all-of** | Waiting for all required dependencies to finish |
| **Correlation key** | Key identifying items belonging to the same entity |
| **Backpressure** | Mechanism coordinating allowed incoming volume with consumption capacity |
| **Critical path** | Dependency path determining minimum completion time |

## 12. Summary

**Fan-out** answers "where does a single result go?", while **fan-in** answers "where do multiple results meet?". For **multi-input nodes**, a complete design requires defining **which items belong to the same set**, **when the node fires**, and **how missing, failed, late, or overloaded cases are handled**.

In finite task graphs, `CompletableFuture.thenCombine` and `allOf` are direct tools for joining dependencies. In continuous data streams, distinguish `merge`, `zip`, `combineLatest`, and keyed `join`, while paying close attention to buffering and backpressure. These form the foundation for designing dataflow pipelines that can be scheduled, scaled, and distributed in a controlled way.
