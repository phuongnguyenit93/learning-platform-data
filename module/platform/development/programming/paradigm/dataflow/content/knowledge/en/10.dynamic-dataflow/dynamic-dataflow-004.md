# Repeated Activation and Tagging of Computations

## 1. Why Does a Node Need to Be Activated Multiple Times?

In **Dataflow Programming**, a processing node is activated when the input data it needs becomes ready. With small graphs and finite data, we can view each node as a computation that runs once. In real systems, however, the same logic must typically process **many requests, many records, or many loop iterations** over the lifetime of the program.

For example, a `CalculatePrice` node may be invoked for thousands of orders. Computations can run concurrently, finish in different orders, and follow different processing branches. If results are identified solely by the node name `CalculatePrice`, the system cannot tell which order or activation a result belongs to.

**Repeated activation (firing)** is the execution of an actor or processing node multiple times as new sets of input data satisfy its firing conditions. **Tagging** is attaching metadata that identifies the context of an activation, such as workflow ID, request ID, iteration count, or processing branch. This allows results from branches to be matched accurately even when they run in parallel.

```mermaid
flowchart LR
    input["New requests"] --> actor["Actor: CalculatePrice"]
    actor --> a["Activation A<br/>tag = (run-1, A)"]
    actor --> b["Activation B<br/>tag = (run-1, B)"]
    actor --> c["Activation C<br/>tag = (run-1, C)"]
    a --> out["Tagged results"]
    b --> out
    c --> out
```

The key point is that **a single actor definition can be reused for many activations**, but each activation must have data and state belonging to its own context. One activation completing must never lose or overwrite another activation's data.

In the **DATAFLOW_PROGRAMMING** module, this view complements the graph and pipeline model: dependencies still determine when a computation can run, while tags distinguish **which dataset is flowing through the same graph**.

## 2. Distinguishing Node, Activation, and Iteration

The following three concepts should not be used interchangeably:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Actor/node** | Definition of processing logic and input/output ports. | `CalculatePrice` accepts an order and returns a price. |
| **Activation/firing instance** | A specific execution of an actor with a particular input/context set. | Calculating the price for order `O-101` in workflow run `R-7`. |
| **Iteration** | One step in a repeated sequence of the same computation or workflow. | The 4th update step of an optimization algorithm. |

An actor can have many pending or running activations. One activation can spawn multiple child activations. A workflow can loop through many iterations, and each iteration can involve multiple distinct actors.

Example:

```text
Workflow run R-7
  Activation A: ValidateOrder, tag=(R-7, A)
  Activation B: CalculatePrice, tag=(R-7, B)
  Activation C: CheckStock, tag=(R-7, C)
  Activation D: Recalculate, tag=(R-7, iteration=2)
```

**A tag is not an actor name.** The actor describes what work to do; the tag describes the context of a specific execution. Multiple activations can share the same actor, yet must carry different tags if they belong to different requests or iterations.

### 2.1. Firing rules in a tagged multi-activation graph

In a tagged dataflow model, an actor usually fires only when it has enough input tokens **belonging to a compatible context**. For example, a `Join` actor needs a price token and a stock token for the same order:

```mermaid
flowchart LR
    p["Price(tag=R1/A)"] --> j["Join"]
    s["Stock(tag=R1/A)"] --> j
    j --> d["Decision(tag=R1/A)"]
    p2["Price(tag=R1/B)"] --> j2["Join"]
    s2["Stock(tag=R1/B)"] --> j2
    j2 --> d2["Decision(tag=R1/B)"]
```

Activation A's join must never take A's price and combine it with B's stock. Therefore, in addition to checking "enough tokens arrived," the system must check **whether the tags match according to the join rule**.

Specific rules depend on the model and runtime. Some systems use exact tag matching; others use hierarchical tags, windows, or custom matching rules. When designing, specify compatibility rules explicitly rather than assuming every tag is a simple string.

## 3. What Is a Tag and What Information Should It Contain?

A **tag** is metadata attached to a token or activation to identify its execution context. A tag does not have to be a single field; it can be a composite structure.

A tag for order processing might look like:

```text
tag = {
  workflowRunId: "run-2026-001",
  activationId:  "act-00042",
  businessKey:   "order-901",
  iteration:     2,
  branch:        "pricing"
}
```

Meaning of each field:

- **workflowRunId:** identifies an overall workflow execution.
- **activationId:** identifies a specific activation, preventing confusion between two executions of the same actor.
- **businessKey:** identifies a business entity such as an order, account, or device.
- **iteration:** loop count or step version within the same workflow.
- **branch:** branch label when a workflow creates multiple branches with independent lifecycles.

Not every application needs every field. A good tag holds **the exact information needed for matching, tracing, and lifecycle management**, avoiding large payloads or secrets inside metadata.

### 3.1. Distinguishing tag, business key, and partition key

These three keys can hold the same value in simple cases, yet serve different purposes:

| Type | Question answered | Example |
| --- | --- | --- |
| **Business key** | Which business entity does the data belong to? | `customerId=C-10`. |
| **Activation tag** | Which execution/iteration does the data belong to? | `(runId=R-1, activation=42, iteration=3)`. |
| **Partition key** | Which partition/worker is the data routed to? | `hash(customerId) mod P`. |

Two updates for the same customer can share `customerId` while having different `activationId` values. They may route to the same partition for per-customer state management, but **must not merge results of two activations into one computation** unless business logic requires it.

Conversely, a single activation may traverse multiple partitions if the graph is distributed and has shuffle/exchange stages. Thus, tags should not be equated with execution location.

### 3.2. Within what scope should a tag remain stable?

A tag must be created when an activation starts and propagated along relevant edges. When a branch produces a result for that activation, it must preserve or derive the tag per contract. When starting a child activation or new iteration, the runtime or coordinating actor generates a new tag related to the parent tag.

Example:

```text
Parent tag: (run=R-7, activation=A)

Children:
  (run=R-7, activation=A/price)
  (run=R-7, activation=A/stock)

Iteration:
  (run=R-7, activation=A, iteration=1)
  (run=R-7, activation=A, iteration=2)
```

A tag must be stable enough for branches to correlate, yet must not be reused across two independent computations that could overlap in existence. Reusing a tag too early can cause late results from an earlier run to match the new run by mistake.

## 4. Repeated Activation and Reentrancy

An actor is called **reentrant** when the same processing definition can be used concurrently by multiple activations without executions interfering with one another. This is typically achieved when:

- Input data is passed via parameters or tokens instead of shared global variables.
- Temporary variables and activation-private state are allocated per invocation.
- If shared state exists, ownership and synchronization are explicitly designed.
- Results are emitted together with the corresponding tag.

For instance, a pure function `calculateTotal(order)` can be invoked concurrently for many orders if it mutates neither inputs nor shared state. By contrast, an actor storing a mutable `currentOrder` field across all activations is unsafe when two runs interleave.

```java
// Dangerous pattern: shared state across all activations.
final class UnsafeCalculator {
    private String currentOrderId;

    int calculate(String orderId, int quantity, int unitPrice) {
        currentOrderId = orderId;
        int total = quantity * unitPrice;
        // Another activation could overwrite currentOrderId here.
        System.out.println("order=" + currentOrderId);
        return total;
    }
}
```

Fix by avoiding shared temporary fields:

```java
record PriceResult(String orderId, int total) {}

final class SafeCalculator {
    PriceResult calculate(String orderId, int quantity, int unitPrice) {
        return new PriceResult(orderId, quantity * unitPrice);
    }
}
```

In the second example, each call's data lives in local variables and the result is returned as a value object. If a tag is needed, include it in the input/output records rather than storing "current activation" in an actor field.

**Reentrancy does not automatically mean thread-safety.** An actor may share no temporary fields yet still call a non-thread-safe database client or cache. All dependencies and side effects must be evaluated.

## 5. Tagging Across Fan-Out, Fan-In, and Join

When a token splits into multiple branches, each branch must preserve the context of the root activation. When merging, the operator matches tags to guarantee results belong to the same run.

For example, an order activation with tag `T` splits into price and stock branches:

```mermaid
flowchart LR
    order["Order(tag=T)"] --> split["Fan-out"]
    split --> price["Price task"]
    split --> stock["Stock task"]
    price --> pr["PriceResult(tag=T)"]
    stock --> sr["StockResult(tag=T)"]
    pr --> join["Join by tag"]
    sr --> join
    join --> decision["Decision(tag=T)"]
```

Rules:

1. On fan-out, the activation's tag is copied or derived according to a defined rule.
2. Each branch emits results carrying only the tag of the input it processed.
3. Join combines only results with compatible tags.
4. When an activation completes or is cancelled, waiting tokens bearing that tag must be released or handled per error policy.
5. A result arriving late after the activation closes must be identified as stale/late and never accidentally matched into a new activation.

### 5.1. Exact match vs. hierarchical match

**Exact match** requires the entire tag to be equal. This is easy to check when branches of the same activation preserve the identical tag.

**Hierarchical match** allows a parent tag to relate to multiple child tags. For example, parent activation `R/A` spawns two children `R/A/price` and `R/A/stock`. The join waits for the declared child set to complete rather than requiring identical child tags.

Do not arbitrarily drop parts of a tag during comparison. Dropping `iteration` can match iteration 1 with iteration 2; dropping `tenantId` can mix data between two tenants. Matching rules must specify which fields participate in matching and which serve tracing only.

### 5.2. Dynamic fan-out with variable branch count

In dynamic dataflow, an activation can create a data-dependent number of branches, such as an order having 1, 3, or 20 line items. The join cannot wait for a fixed branch count when the count is unknown ahead of time.

A contract typically needs:

- A parent tag identifying the activation.
- A distinct ID for each child.
- Expected child count or a **fan-out complete** signal.
- Error/timeout policies for missing children.
- A join completion condition once all children finish.

Without a signal indicating fan-out has finished creating children, the join may wait forever because it cannot know whether another branch has yet to be created.

## 6. Tags in Loops and Iterative Computations

Some problems iterate until a stopping condition is reached: optimization, state propagation, graph analysis, convergence calculation, or policy-driven retries. Tags distinguish data across iterations.

Suppose an algorithm updates `x` according to:

\[
x_{n+1}=f(x_n).
\]

Each iteration has its own tag:

```text
(run=R1, iteration=0) -> x0
(run=R1, iteration=1) -> x1
(run=R1, iteration=2) -> x2
...
```

When computing `x_{n+1}`, the input must belong to iteration `n`; the output must be tagged with iteration `n+1`. If a slow computation from iteration 2 finishes after the workflow has reached iteration 5, it must not overwrite the current result.

```mermaid
flowchart LR
    x0["x0<br/>tag n=0"] --> f1["f"]
    f1 --> x1["x1<br/>tag n=1"]
    x1 --> f2["f"]
    f2 --> x2["x2<br/>tag n=2"]
    x2 --> check{"Converged?"}
    check -->|"No"| f3["f / next iteration"]
    f3 --> xn["x(n+1)"]
    xn --> check
    check -->|"Yes"| done["Final result"]
```

Iteration tags do not replace convergence conditions. They only identify which step a result belongs to. The algorithm still needs:

- An initial value and a rule to create the first iteration.
- Continuation or stopping conditions.
- An iteration cap to prevent infinite loops.
- Policies when an iteration fails or times out.
- Rules for handling late results from older iterations.

### 6.1. Sequential loops vs. parallel loops

If `x_{n+1}` depends on `x_n`, iterations of **the same chain** must respect that dependency. Iteration 5 cannot run before required data from iteration 4 is available.

However, multiple independent chains can run in parallel:

```text
Run A: A0 -> A1 -> A2 -> A3
Run B: B0 -> B1 -> B2 -> B3
Run C: C0 -> C1 -> C2 -> C3
```

Each run carries its own tag, and each iteration has its own sequence number. If runs share reentrant actors with isolated inputs/states, the scheduler can interleave or execute chains concurrently.

### 6.2. Nested iterations and hierarchical tags

A workflow may have an outer loop over retry attempts and an inner loop over optimization steps:

```text
tag = (runId, retryAttempt, iteration)

(R1, retry=0, iteration=0)
(R1, retry=0, iteration=1)
(R1, retry=1, iteration=0)
(R1, retry=1, iteration=1)
```

When retrying the whole workflow, distinguish **retry attempt** from **algorithm iteration**. Incrementing only `iteration` risks misinterpreting a late result from an old attempt as a valid result for the new attempt.

## 7. Java 17 Example: Tagging Computations and Joining by Activation

The example below creates two activations for the same actor logic. Each activation carries its own tag; price and stock branches run asynchronously and are then joined by tag.

```mermaid
flowchart TB
    A["Order A<br/>tag=(run-1, activation-1)"] --> P1["Price"]
    A --> S1["Stock"]
    B["Order B<br/>tag=(run-1, activation-2)"] --> P2["Price"]
    B --> S2["Stock"]
    P1 --> J1["Join by tag A"]
    S1 --> J1
    P2 --> J2["Join by tag B"]
    S2 --> J2
```

**Java 17+** code, savable as `TaggedActivationDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class TaggedActivationDemo {
    record Tag(String runId, String activationId, int iteration) {}
    record Tagged<T>(Tag tag, T value) {}
    record Order(String orderId, String sku, int quantity) {}
    record Price(long cents) {}
    record Stock(boolean available) {}
    record Decision(String orderId, long totalCents, String status) {}

    static <T> CompletableFuture<Tagged<T>> submit(
            Tag tag, java.util.function.Supplier<T> action,
            ExecutorService executor) {
        return CompletableFuture.supplyAsync(
                () -> new Tagged<>(tag, action.get()), executor);
    }

    static CompletionStage<Tagged<Decision>> process(
            Tagged<Order> input, ExecutorService executor) {
        Tag tag = input.tag();
        Order order = input.value();

        CompletableFuture<Tagged<Price>> price = submit(
                tag,
                () -> new Price(order.quantity() * priceFor(order.sku())),
                executor);

        CompletableFuture<Tagged<Stock>> stock = submit(
                tag,
                () -> new Stock(stockAvailable(order.sku())),
                executor);

        return price.thenCombine(stock, (p, s) -> {
            // Contract guard: combine only results from the same activation/iteration.
            if (!p.tag().equals(s.tag())) {
                throw new IllegalStateException("Mismatched activation tags");
            }
            String status = s.value().available() ? "READY" : "OUT_OF_STOCK";
            Decision decision = new Decision(
                    order.orderId(), p.value().cents(), status);
            return new Tagged<>(tag, decision);
        });
    }

    static long priceFor(String sku) {
        return switch (sku) {
            case "SKU-A" -> 500L;
            case "SKU-B" -> 800L;
            default -> throw new IllegalArgumentException("Unknown SKU");
        };
    }

    static boolean stockAvailable(String sku) {
        return !sku.equals("SKU-B");
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            List<Tagged<Order>> activations = List.of(
                    new Tagged<>(
                            new Tag("run-1", "activation-1", 0),
                            new Order("O-101", "SKU-A", 2)),
                    new Tagged<>(
                            new Tag("run-1", "activation-2", 0),
                            new Order("O-102", "SKU-B", 1)));

            List<CompletableFuture<Tagged<Decision>>> futures =
                    activations.stream()
                            .map(a -> process(a, pool).toCompletableFuture())
                            .toList();

            CompletableFuture.allOf(
                    futures.toArray(CompletableFuture[]::new)).join();

            futures.stream()
                    .map(CompletableFuture::join)
                    .sorted((a, b) -> a.tag().activationId()
                            .compareTo(b.tag().activationId()))
                    .forEach(System.out::println);
        } finally {
            pool.shutdown();
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

Expected output:

```text
Tagged[tag=Tag[runId=run-1, activationId=activation-1, iteration=0], value=Decision[orderId=O-101, totalCents=1000, status=READY]]
Tagged[tag=Tag[runId=run-1, activationId=activation-2, iteration=0], value=Decision[orderId=O-102, totalCents=800, status=OUT_OF_STOCK]]
```

**What the example demonstrates:**

1. `process` is the same logic definition invoked for multiple activations.
2. Each call carries a distinct `Tag`; price and stock branches preserve the tag when returning results.
3. `thenCombine` joins two results within the same activation; the tag check catches mistakes if later code accidentally cross-joins.
4. Two activations can finish in an order different from creation order; results are still identified accurately by tag.
5. Input/output values are records, avoiding shared mutable `currentActivation` fields.

**Limitations:** this is a finite asynchronous orchestration example using `CompletableFuture`, not a general-purpose dynamic dataflow runtime. It lacks dynamic-count fan-out, keyed state, backpressure for unbounded streams, checkpointing, or full cancellation propagation. `allOf` merely waits for futures to finish; it does not provide an automatic system-wide tag-matching protocol.

## 8. Tags in Reactive Streams and Continuous Streams

In a continuous stream, each item can carry a tag in its payload or metadata:

```java
record StreamTag(
        String sourceId,
        String activationId,
        long sequence,
        int iteration) {}

record TaggedEvent<T>(StreamTag tag, T payload) {}
```

For example, each device sends a series of measurements with its own sequence; each analysis request creates a new activation; each algorithm loop carries its own iteration. Subscribers can use tags to:

- Identify which events belong to the same request.
- Drop or isolate late results.
- Join parallel branches.
- Trace latency from input to output.
- Detect duplicates by event/activation ID.

```mermaid
flowchart LR
    source["Publisher<TaggedEvent>"] --> route["Route / key by"]
    route --> branch1["Transform A"]
    route --> branch2["Transform B"]
    branch1 --> join["Join by activation tag"]
    branch2 --> join
    join --> sink["Subscriber"]
    sink -. "request(n)" .-> source
```

Tags and backpressure solve two different problems. Tags identify **which context an element belongs to**; `request(n)` throttles **how many more elements may be emitted**. A properly tagged stream can still exhaust memory if downstream is slow.

### 8.1. Tags do not replace sequence numbers or event time

- **Sequence number** indicates relative order of events within a source or partition.
- **Event time** indicates the business timestamp when the event occurred.
- **Activation tag** indicates which computation/workflow run the event belongs to.

A tag can include both sequence and event time, yet must preserve their distinct meanings. Do not use timestamps as unique IDs if multiple events can share a timestamp or clocks across machines are unsynchronized.

### 8.2. Multiple producers and tag origin

If multiple producers create activations, local counters like `1,2,3` can collide across machines. Global tags require namespaces, source IDs, UUIDs, or coordinator-issued IDs. If an ID is used for deduplication across restarts, it must remain stable across replays per contract.

## 9. Managing Activation and Tag Lifecycles

Tags are only useful when the system knows **when they are created, propagated, terminated, and reclaimed**.

### 9.1. Starting an activation

Graph entry points generate an activation ID unique within the chosen scope. When a request is retried, decide whether it continues the same activation or starts a new retry attempt. The latter should carry a tag distinguishing attempts so old results are not misattributed.

### 9.2. Propagation across edges

Map/filter operators usually preserve the input element's tag. Operators that spawn children, batch, window, or join may derive new tags. The contract must specify whether the output tag:

- Preserves the input tag.
- Creates a child tag linked to the parent.
- Merges multiple input tags into a result tag.
- Generates a new tag for a subsequent workflow run.

Actors should not invent arbitrary IDs without a common correlation rule.

### 9.3. Completion, timeout, and cancellation

When an activation finishes, the runtime must release:

- Tokens waiting to be joined by that tag.
- Temporary buffers and state of the activation.
- Timers/timeouts and callbacks that are no longer needed.
- Child subscriptions or futures per cancellation policy.

On timeout or cancellation, the tag can be recorded as terminal so late results are dropped or routed to a dead-letter path. Deleting state without retaining terminal markers long enough can let a late result recreate an already-ended activation.

### 9.4. Retention and cardinality

In systems with millions of activations, keeping a `tag → state` map forever causes memory leaks. You need:

- TTL for pending activations.
- Cap on concurrent activations.
- State cleanup when joins finish.
- Limit on children per activation.
- Caps on iterations and execution duration.
- Metrics for active, completed, timed-out, cancelled, and late-result activations.

Retention must be long enough to accommodate required latency and replay, yet never infinite. For workflows needing auditing, persist state history to durable storage and free hot RAM state.

## 10. Error Handling, Retries, and Late Results

An activation may have multiple branches. If the price branch succeeds while the stock branch fails, specify whether the activation fails entirely or may return a partial result. Tags identify which activation failed, but **do not decide the error policy themselves**.

| Scenario | Behavior to specify |
| --- | --- |
| A branch fails before emitting a result | Fail-fast, retry that branch, or fall back? |
| A branch fails after partial emission | Are emitted results kept? Is replay allowed? |
| Retrying a branch | Reuse the same activation tag or increment an attempt ID? |
| Re-running the entire workflow | Are results from the old run accepted? |
| Result arrives after timeout | Drop, log for audit, or send to compensation? |
| Duplicate results arrive with the same tag | Deduplicate by event/result ID or handle idempotently? |

### 10.1. Distinguishing activation ID and attempt ID

Suppose request `R-100` must retry calling the inventory service:

```text
workflowRun = R-100
activation = stock-check
attempt = 1  -> timeout
attempt = 2  -> success
```

If both attempts share a tag with no distinguishing rule, a late success from attempt 1 could race with attempt 2. A safer structure:

```text
Tag = (runId, activationId, attemptId, iteration)
```

The acceptance policy can require that **only the active attempt may commit**. An older attempt may still finish physically, yet must not overwrite the accepted result.

### 10.2. Tags alone do not guarantee exactly-once

Tags help detect duplicate records, but end-to-end exactly-once requires coordinating:

- Stable event/activation IDs.
- Source checkpoints or offsets.
- Consistently restored state.
- Sinks with suitable transactions or idempotency.
- Commit/ack and replay rules.

If an actor sends an email or calls a payment API and times out before receiving a response, a retry can duplicate the side effect even when the tag is unchanged. An idempotency key or transaction protocol suited to the target service is needed.

## 11. Tags and Dynamic Graph Expansion

In dynamic dataflow, the graph does not need all nodes fixed before execution. One activation can create additional tasks from data: each order line creates a check, each file creates a processing branch, or each node in a graph spawns subsequent nodes.

Example of a document analysis activation creating one child per page:

```mermaid
flowchart TB
    doc["Document tag=R1/D1"] --> split["Split pages"]
    split --> p1["Page 1<br/>tag=R1/D1/P1"]
    split --> p2["Page 2<br/>tag=R1/D1/P2"]
    split --> p3["Page 3<br/>tag=R1/D1/P3"]
    p1 --> collect["Collect page results"]
    p2 --> collect
    p3 --> collect
    collect --> result["Document result<br/>tag=R1/D1"]
```

The hard part is the **child-set completion condition**. The collector must know how many children were created or receive a fan-out completion signal. Simply counting received results is insufficient: after receiving two results, the collector cannot tell if a third child is slow or does not exist.

A contract can use:

```text
FanOutStarted(parentTag)
ChildCreated(parentTag, childTag)
ChildCompleted(parentTag, childTag, result)
FanOutClosed(parentTag)
```

After `FanOutClosed`, the collector knows no new children will be created; once all children finish or are handled under error policies, it can close the parent activation.

For inputs that can generate huge numbers of children, bound concurrency and apply backpressure; do not create millions of futures or tasks at once just because the graph supports dynamic expansion.

## 12. Common Tag Types and Selection

| Tag type | Structure | Use case | Limitation |
| --- | --- | --- | --- |
| **Correlation ID** | Single ID per request/workflow. | Cross-service tracing and log aggregation. | A workflow with many sub-activations needs additional child IDs. |
| **Activation ID** | Unique ID of one actor execution. | Distinguishing concurrent calls. | Does not express iterations or parent/child relations. |
| **Iteration tag** | `(runId, iteration)`. | Iterative algorithms and feedback loops. | Retry attempts need a separate field. |
| **Hierarchical tag** | Path `(parent, child, ...)`. | Dynamic graph expansion, nested fan-out/fan-in. | Can grow long; requires depth limits and canonicalization. |
| **Composite tag** | Tuple of IDs/sequences/partitions. | Correlating data across multiple context dimensions. | Matching rules must be defined precisely. |
| **Event tag** | `(sourceId, sequence)` or event ID. | Deduplication, ordering, and replay. | Does not replace workflow activation IDs. |

No single tag format fits every runtime. Choose based on uniqueness scope, durability requirements, metadata size, and how components must match.

## 13. Observability and Debugging Activations

When an actor runs thousands of times, a log line saying only `CalculatePrice started` is not enough to diagnose failures. Logs, metrics, and traces should attach appropriate identifying fields:

```text
workflow.run_id
activation.id
activation.parent_id
activation.iteration
activation.attempt
business.key
branch.name
```

Example trace:

```text
run=R-100 activation=A-7 iteration=0
  -> PriceLookup started
  -> StockLookup started
  -> PriceLookup completed
  -> StockLookup timeout
  -> activation marked FAILED
  -> StockLookup retry attempt=2
  -> activation completed
```

Useful metrics:

- Number of running activations and activations waiting for sufficient inputs.
- Time from activation creation until firing readiness.
- Execution time by actor, tag type, or branch.
- Number of timed-out, cancelled, or retried activations.
- Number of late or unmatched results.
- Average/maximum child count per activation.
- Buffer occupancy and waiting token counts by tag.

Avoid putting tags containing sensitive data directly into log/metric labels if they cause high cardinality or expose secrets. Normalized IDs, sampling, or controlled trace attributes can be used instead.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using actor name as activation ID | Results from multiple runs get mixed. | Create a separate activation ID per run. |
| Using business key as the sole tag | Two updates to the same order can mis-match. | Combine business key with run/activation/iteration IDs. |
| Dropping tag propagation in a branch | Join cannot find results or must guess provenance. | Define tag propagation at every operator. |
| Omitting iteration from matching rules | Old-round results match with new round. | Match on composite tag including iteration. |
| Retrying without incrementing attempt or winner policy | Late results overwrite current results. | Distinguish attempts and check the accepted attempt. |
| Actor uses mutable field for current activation | Concurrent runs overwrite state. | Use local state, immutable messages, or dedicated owners. |
| Dynamic fan-out emits no close signal | Collector waits forever unsure if all children were created. | Use child counts or a fan-out-closed signal. |
| Retaining tags/state indefinitely | Memory leaks and rising cardinality. | TTLs, terminal states, cleanup, and in-flight caps. |
| Treating tags as an exactly-once guarantee | Side effects can still repeat on retry. | Idempotency, transactions, and checkpoints. |
| Spawning too many activations at once | Queues and executors overload. | Admission control, bounded queues, and backpressure. |

## 15. Activation and Tag Design Process

### Step 1 — Define the unit of computation

Decide whether an activation represents a request, record, batch, window, or iteration. Do not use the same name for different scopes.

### Step 2 — Choose unique identifiers

Define the uniqueness scope of run IDs and activation IDs. With multiple producers, ensure IDs do not collide across machines or tenants. If replay is required, specify which IDs must remain stable.

### Step 3 — Define the tag schema

List fields needed for matching, tracing, retries, iterations, and parent/child links. Keep only necessary metadata, and define serialization and versioning when tags cross process boundaries.

### Step 4 — Specify propagation and matching

For each operator, state whether tags are preserved, derived, merged, or created anew. For joins, specify exact vs. hierarchical matching, which fields must match, and which are excluded from matching.

### Step 5 — Define firing and completion rules

Specify input readiness conditions, handling of optional branches, dynamic fan-out, close signals, timeouts, and errors. Define when an activation becomes terminal.

### Step 6 — Isolate state

Prefer immutable inputs/outputs and activation-local state. If keyed shared state exists, assign ownership, update ordering, and synchronization. Verify whether actors are reentrant.

### Step 7 — Bound resources

Set limits on concurrent activations, child counts, iterations, buffers, lifetimes, and retries. Propagate backpressure or admission control to sources where possible.

### Step 8 — Test and observe

Test out-of-order completions, duplicate tags, missing children, timeouts, retries, late results, cancellations, and restarts. Include appropriate tags in traces to follow an activation across the entire graph.

## 16. Practice Exercise: Multi-Line Order Analysis

**Scenario:** A workflow receives an order and splits it into multiple line items to check price and inventory in parallel. The number of line items varies by order. Each line may be retried if the inventory service times out. Finally, the workflow aggregates results to decide whether the order can be confirmed.

**Tasks:**

1. Design tags for the workflow run, order-processing activation, each line item, and inventory-check attempts.
2. Draw the dynamic fan-out graph by line-item count, two price/stock branches per line, and the result collector.
3. Define how the collector knows all children have been created and when it can complete.
4. If attempt 1 times out yet returns a late result after attempt 2 succeeds, which result is accepted?
5. If one line item fails permanently, does the whole workflow fail or return a partial result? Give reasoning.
6. Set bounds for concurrent line processing, timeouts, retries, and tag-state retention time.

**Design Hints:**

```mermaid
flowchart TB
    order["Order<br/>tag=(runId, orderActivation)"] --> split["Dynamic fan-out"]
    split --> l1["Line child 1"]
    split --> l2["Line child 2"]
    split --> ln["Line child N"]
    l1 --> price1["Price + Stock"]
    l2 --> price2["Price + Stock"]
    ln --> pricen["Price + Stock"]
    price1 --> collect["Collector by parent tag"]
    price2 --> collect
    pricen --> collect
    close["Fan-out closed"] --> collect
    collect --> result["Order decision"]
```

A tag schema could be `(runId, orderActivationId, lineId, branch, attempt)`. Each line child retains a relationship to the parent activation; price and stock branches of the same line share the line/activation identifier for joining. The collector receives the fan-out-closed signal and waits for children to complete or be marked failed per policy.

For inventory retries, attempt 2 can be designated the active attempt. Late results from attempt 1 must be discarded or stored for audit, never committing over attempt 2. If business rules require every line to be in stock, a single failed line can move the order to a review state; if partial fulfillment is allowed, the result must explicitly show which lines succeeded/failed.

An operational configuration needs bounded concurrency, child limits, per-branch timeouts, retries with backoff, idempotency keys, and state TTLs. Once the parent activation is terminal, all pending child state must be released.

## 17. Takeaways

**Repeated activation** allows the same actor to process many datasets over time or concurrently. **Tags** distinguish the context of each computation, carrying correlation across fan-out/fan-in, loops, retries, and dynamic graph expansion. A tag can contain run ID, activation ID, business key, iteration, attempt, and parent/child relationships as needed.

For the graph to execute correctly, define **when activations are created, how tags propagate and match, who owns state, what completion criteria apply, and how late results are handled**. Tags do not automatically provide thread safety, backpressure, exactly-once semantics, or resource bounds; those properties still require explicit runtime contracts and mechanisms.
