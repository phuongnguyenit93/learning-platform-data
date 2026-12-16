# Drawing Control Flow and Treating It as a Data Dependency Graph

## Learning Objectives

After this lesson, learners can:

- Distinguish between a control-flow graph (CFG), a data dependency graph (DDG/DFG), a call graph, and a workflow diagram.
- Explain why a "execute next" arrow differs from a "value passed to" edge.
- Identify real dependencies between computations versus steps that merely happen to sit next to each other in code.
- Convert a sequential code snippet into an appropriate data dependency graph.
- Represent conditions, branches, merges, and loops without losing semantics.
- Distinguish data dependency, control dependency, ordering dependency, and side-effect dependency.
- Avoid creating false dependencies that deprive a pipeline of parallelism.
- Avoid omitting hidden dependencies that cause race conditions or nondeterministic results.
- Use CompletableFuture to demonstrate two independent branches and a result-combining step.
- Verify a graph by checking inputs/outputs, side-effect ordering, and conditional branches.

In **Dataflow Programming**, a graph describes computations and the data relationships between them. A node typically represents an operation; an edge represents a value or token that a source node supplies to a target node. A node can become ready to run when its required inputs are available and its execution conditions are satisfied.

A common design mistake is drawing steps in the order they appear in a program and calling that diagram a dataflow graph. Such a diagram usually describes only **control flow**: which step runs first, which branch is taken, and where the program proceeds next. It does not tell you which operation needs a value produced by which operation, which two computations are independent, or which nodes can run in parallel.

Both graph types can describe the same program and complement each other. A CFG answers "which block can the program transfer to next?". A DFG answers "which values does an operation need, and where do those values come from?". Confusing these two questions can cause a graph to introduce false dependencies, omit real dependencies, or execute branches with the wrong semantics.

## 1. Distinguishing Diagram Types

| Diagram type | What nodes typically represent | What edges typically represent | Primary question |
| --- | --- | --- | --- |
| Control-flow graph (CFG) | Basic blocks or control points | Possible transitions between blocks | Where can the program execute next? |
| Data dependency graph (DDG/DFG) | Computations, operators, or stages | Values/tokens passed from producer to consumer | Which data does an operation need, and who produces it? |
| Call graph | Functions or methods | One function calling another | Where can the code call into? |
| Workflow/process diagram | Business steps or human/system tasks | Process sequence or conditions | How does the business process unfold? |
| Execution trace | Actual events over time | Observed event ordering | What happened during this run? |

### 1.1. Control-flow graph

A CFG describes basic blocks and control-transfer edges. Edges can be:

- Fall-through: continuing to the next sequential block.
- Conditional branch: taking one of the branches depending on a condition.
- Unconditional jump: transferring directly to another block.
- Loop back-edge: jumping back to an earlier block to iterate.
- Exception edge: transferring to a handler when an exception occurs according to the compiler/runtime model.

A CFG is concerned with possible execution paths. It does not necessarily record every value passed between computations.

### 1.2. Data dependency graph

A DFG describes operations and their input/output data. An edge typically carries a typed value, collection, message, token, or reference.

For example, a total calculation depends on two values:

```mermaid
flowchart LR
    A["Load price"] --> P["Calculate total"]
    B["Load tax"] --> P
    P --> C["Total"]
```

The two nodes Load price and Load tax do not have a data dependency on each other. When there are no side effects or resource constraints forcing sequential execution, they can run concurrently. The Calculate total node is only ready once it has received both inputs.

### 1.3. A call graph is not a dataflow graph

If method A calls method B, the call graph has an edge A → B. However, this edge does not say which values B receives from A, or whether two other methods can run independently. A call graph can describe code structure relationships, whereas a DFG describes the dependencies of a specific computation.

### 1.4. A workflow diagram may only be a sequence

A diagram like "receive order → validate → calculate price → send email" is useful for business logic, but the arrows may only indicate process ordering. To use it as a DFG, you must identify which data is passed through each step and which steps genuinely require the output of the preceding step.

## 2. Example: Sequential Code Does Not Imply Sequential Dependencies

Consider the Java snippet:

```java
Customer customer = loadCustomer(customerId);
Inventory inventory = loadInventory(sku);
Quote quote = calculateQuote(customer, inventory);
return quote;
```

When reading in line-by-line order, we see:

1. Load customer.
2. Load inventory.
3. Calculate quote.

That is the execution order of this imperative code. However, the actual data relationships are:

- calculateQuote needs customer.
- calculateQuote needs inventory.
- loadCustomer does not need the result of loadInventory.
- loadInventory does not need the result of loadCustomer.

If the two read operations access independent sources and can run concurrently, the DFG looks like:

```mermaid
flowchart TD
    CID["customerId"] --> LC["loadCustomer"]
    SKU["sku"] --> LI["loadInventory"]
    LC --> C["customer"]
    LI --> I["inventory"]
    C --> CQ["calculateQuote"]
    I --> CQ
    CQ --> Q["quote"]
```

The CFG of the sequential code may show a block calling loadCustomer before loadInventory, and then calculateQuote. The DFG shows that the two load operations are simply inputs to calculateQuote, so they are data-independent.

### 2.1. When is parallel execution allowed?

Only when the following conditions are satisfied:

- There is no data dependency between the two operations.
- There are no side effects requiring a specific order.
- There is no unsynchronized shared mutable state.
- Downstream resources have sufficient capacity to handle concurrent execution.
- The called API supports concurrency and has appropriate timeouts/cancellation.

If loadCustomer and loadInventory share a non-thread-safe transaction/session, or if one operation must happen after the other for business reasons, that dependency must be represented explicitly. You cannot conclude independence solely from method parameters.

### 2.2. False dependencies eliminate parallelism

If you draw:

```mermaid
flowchart LR
    A["loadCustomer"] --> B["loadInventory"]
    B --> C["calculateQuote"]
```

you have asserted that loadInventory must wait for loadCustomer. This is a false dependency if inventory does not use customer. A scheduler will not be permitted to run the two load operations concurrently under that graph.

### 2.3. Missing dependencies cause incorrect results

If you draw calculateQuote as receiving only inventory and forget the edge from customer, the graph fails to express the full inputs of the computation. A runtime might execute the node before all required data is available, or readers may misunderstand the node's contract.

## 3. Edges in a DFG Must State Their Meaning Clearly

An unlabeled arrow explains nothing on its own. Before calling a diagram a DFG, specify whether each edge represents:

- Value dependency: the consumer needs a value produced by the producer.
- Collection/stream dependency: the consumer receives items emitted by upstream.
- Control token: the consumer is only triggered upon receiving a control token.
- Ordering constraint: an operation must occur after another operation.
- Resource/lifecycle dependency: an operation needs a resource created or opened earlier.

These edge types have different semantics. If all of them are drawn as unlabeled arrows, readers can easily misinterpret them.

### 3.1. Naming and typing data

Instead of:

```text
Node A → Node B
```

write explicitly:

```text
loadCustomer ── Customer ──> calculateQuote
loadInventory ── Inventory ──> calculateQuote
```

Edge names make it clear which value the consumer needs and enable type/schema checks at boundaries.

### 3.2. Distinguishing data dependency and control dependency

A data dependency states that one value is used to compute another value. A control dependency states that a condition determines which operation is executed.

For example:

```java
if (isValid(order)) {
    result = calculate(order);
} else {
    result = reject(order);
}
persist(result);
```

The isValid condition decides which branch runs. Both calculate and reject produce a value that can become result, but both are not necessarily executed.

A DFG can represent conditions using a predicate/gate/select node or a control token. You must preserve the semantics of running only the selected branch if the original code has lazy branching and side effects.

## 4. Representing Conditional Branches with Correct Semantics

A CFG describes branching with two control edges from a conditional block:

```mermaid
flowchart TD
    START["Start"] --> CHECK{"isValid?"}
    CHECK -->|true| CALC["calculate"]
    CHECK -->|false| REJECT["reject"]
    CALC --> MERGE["merge result"]
    REJECT --> MERGE
    MERGE --> SAVE["persist"]
```

A DFG needs to describe values as well:

```mermaid
flowchart TD
    ORDER["order"] --> VALID["isValid"]
    ORDER --> CALC["calculate"]
    ORDER --> REJECT["reject"]
    VALID --> SELECT{"select by predicate"}
    CALC --> SELECT
    REJECT --> SELECT
    SELECT --> RESULT["result"]
    RESULT --> SAVE["persist"]
```

The DFG above depicts a predicate selecting one output. It does not mean calculate and reject are always executed concurrently. The runtime needs a conditional/gating operator or a lazy branch mechanism so that only the valid branch is activated.

### 4.1. The eager evaluation mistake

If you write:

```java
Result accepted = calculate(order);
Result rejected = reject(order);
Result result = isValid(order) ? accepted : rejected;
```

both calculate and reject have already executed before selecting result. If reject writes an audit entry or calculate calls a billing service, the side effect of the unselected branch still occurs.

### 4.2. Keeping branches lazy

In CompletableFuture, you can wait for the predicate before creating the future for the selected branch:

```java
CompletableFuture<Result> result =
    validateAsync(order, executor)
        .thenCompose(valid -> valid
            ? calculateAsync(order, executor)
            : rejectAsync(order, executor));
```

The thenCompose callback creates/composes the future of the chosen branch only after validate completes. This preserves branch-selection semantics and avoids executing the other branch.

### 4.3. Merge does not imply concurrent execution

Two branches may be alternative branches, not two data sources that must be awaited simultaneously. A merge in a CFG/DFG must state clearly whether it means:

- Selecting one branch based on a predicate.
- Waiting for both branches and combining them.
- Accepting the first successful result.
- Merging multiple items from both streams.

These merge types have different semantics and failure behaviors.

## 5. Loops and Feedback Are Not Simple Ordering Edges

A CFG typically represents a loop with a back-edge:

```mermaid
flowchart TD
    INIT["initialize"] --> CHECK{"condition?"}
    CHECK -->|true| BODY["loop body"]
    BODY --> UPDATE["update state"]
    UPDATE --> CHECK
    CHECK -->|false| DONE["done"]
```

For dataflow, you must determine where the state value for the next iteration comes from. A loop can be represented using a feedback edge, an iteration operator, a loop-carried dependency, or a state transition.

### 5.1. Loop-carried dependency

In:

```java
int total = 0;
for (int value : values) {
    total += value;
}
```

Each iteration depends on the total from the previous iteration if a sequential accumulator is used. You cannot remove this dependency edge and let every addition write to the same total concurrently.

If addition is associative and state is partitioned/localized appropriately, parallel reduction can be used: each partition computes a partial sum and then merges them. This is a different algorithm from a sequential shared accumulator.

### 5.2. Feedback in a stream graph

A streaming graph can contain a cycle:

```mermaid
flowchart LR
    SRC["Input stream"] --> PROC["Process"]
    PROC --> OUT["Output"]
    PROC --> FB["Feedback / state"]
    FB --> PROC
```

A cycle requires semantics for buffers, delays, event time, termination, and state. Not every runtime allows connecting cycles directly; a dedicated feedback operator may be required.

### 5.3. A DAG is only the common case for finite computation

A finite computation without feedback is often represented as a DAG so a scheduler can determine ready nodes. However, general dataflow can be a graph with cycles for feedback, iterative computation, or stream processing. You should not impose "a DFG is always a DAG" on every system.

## 6. Side Effects Create Dependencies Not Visible Through Values

Two operations may pass no data to each other yet still require ordering because of side effects:

```java
writeAuditRecord(orderId);
chargePayment(orderId);
```

If business rules require the audit record to be written before charging payment, an ordering constraint must be represented. If no such requirement exists and the two operations are independent, they can run in parallel, though error handling/compensation must be addressed.

### 6.1. Shared mutable state

Two nodes updating the same map, counter, or object can have a hidden dependency. If the graph does not describe state access, the scheduler may run them concurrently and create a race.

### 6.2. Database transaction/session

A connection or transaction context may not support concurrent use. Two queries that appear data-independent may still have to be serialized due to client or transaction constraints.

### 6.3. Rate limits and resource limits

Two data-independent API calls may still contend for the same quota, connection pool, or semaphore. This is a resource dependency, not a value dependency. It can be handled with a limiter/scheduler rather than pretending one call needs the other call's output.

### 6.4. Per-key ordering

A stream may allow parallel processing across different keys while preserving order within the same key. The graph needs partitioned/keyed state and an ordering contract; it does not necessarily have to serialize the entire stream.

### 6.5. Clocks and randomness

If a node reads a clock or random source independently on each execution, replay can produce different results. When deterministic replay is required, pass the timestamp/seed as an explicit input or record the values used.

### 6.6. Exceptions and cancellation

A dependency graph must define what happens when upstream fails or a branch is cancelled:

- Are dependent consumers cancelled?
- Do independent branches continue?
- Are partial results allowed to be emitted?
- Can already-sent side effects be rolled back, or do they require reconciliation?

Do not assume data edges alone determine all error propagation.

## 7. Separating Real Dependencies from Code Appearance Order

Consider the following code:

```java
Config config = loadConfig();
Customer customer = loadCustomer(customerId);
Inventory inventory = loadInventory(sku);
Price price = calculatePrice(config, customer, inventory);
Audit audit = createAudit(customer, price);
return new Response(price, audit);
```

Input/output analysis:

| Operation | Required inputs | Produced output |
| --- | --- | --- |
| loadConfig | config source | config |
| loadCustomer | customerId | customer |
| loadInventory | sku | inventory |
| calculatePrice | config, customer, inventory | price |
| createAudit | customer, price | audit |
| Response | price, audit | response |

DFG:

```mermaid
flowchart TD
    CS["config source"] --> LC["loadConfig"]
    CID["customerId"] --> CU["loadCustomer"]
    SKU["sku"] --> INV["loadInventory"]
    LC --> CFG["config"]
    CU --> CUSTOMER["customer"]
    INV --> INVENTORY["inventory"]
    CFG --> PRICE["calculatePrice"]
    CUSTOMER --> PRICE
    INVENTORY --> PRICE
    CUSTOMER --> AUDIT["createAudit"]
    PRICE --> AUDIT
    PRICE --> RESP["Response"]
    AUDIT --> RESP
```

loadConfig, loadCustomer, and loadInventory can be independent if there are no hidden side-effect/resource constraints. calculatePrice waits for all three. createAudit waits for customer and price. Response waits for price and audit.

This is a data dependency graph. Even though imperative code writes the three load statements consecutively, that does not automatically create data dependencies among them.

## 8. From Code to DFG: Practical Procedure

1. **Identify outputs:** what final values or side effects must the end nodes produce?
2. **List operations:** break the computation into nodes with clear inputs/outputs.
3. **Record each node's inputs:** parameters, state, config, streams, or resources.
4. **Find producers:** for each input, identify the node or source that produces it.
5. **Draw value edges:** connect producers to consumers and attach data names/types.
6. **Identify conditional branches:** represent predicates, gates/selects, and lazy/eager semantics.
7. **Identify loops/state:** record loop-carried dependencies, feedback, keys, and state transitions.
8. **Identify side effects:** specify ordering, transactions, idempotency, and compensation.
9. **Identify hidden dependencies:** shared state, rate limits, connections/sessions, clocks, and randomness.
10. **Check independent nodes:** if there is no dependency, can they run concurrently or not?
11. **Check failure/cancellation:** which node failure affects which nodes?
12. **Cross-check code and graph:** every input/output and semantic behavior must be accounted for.

### 8.1. Questions to inspect each edge

For each edge A → B, ask:

- Which specific value does B receive from A?
- If the edge is removed, does B still have enough inputs to run?
- Is this edge a data, control, ordering, or resource dependency?
- Can it be replaced by another dependency with clearer meaning?
- Does any edge exist only because the code was written sequentially?

If you cannot answer which value/token or constraint the edge carries, it may be a control-flow arrow mislabeled as a data dependency.

### 8.2. Questions to inspect independent nodes

For two nodes A and B with no dependency path between them:

- Do they have conflicting side effects?
- Do they access shared mutable state?
- Do they share a transaction/session?
- Do they contend for a limited resource?
- Is there a business ordering requirement?

If all answers are no, a scheduler can treat them as candidates for parallel execution. If any is yes, model the constraint or resource policy.

## 9. Java 17: Representing a DFG with CompletableFuture

The example below has two independent sources. Each source is launched separately, and the results are then combined using thenCombine:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class DataDependencyExample {
    record Customer(String id, String tier) {}
    record Inventory(String sku, int available) {}
    record Quote(Customer customer, Inventory inventory) {}

    interface CustomerService {
        Customer load(String customerId);
    }

    interface InventoryService {
        Inventory load(String sku);
    }

    static CompletableFuture<Quote> quoteAsync(
        String customerId,
        String sku,
        CustomerService customers,
        InventoryService inventory,
        Executor executor
    ) {
        CompletableFuture<Customer> customerFuture =
            CompletableFuture.supplyAsync(
                () -> customers.load(customerId),
                executor
            );

        CompletableFuture<Inventory> inventoryFuture =
            CompletableFuture.supplyAsync(
                () -> inventory.load(sku),
                executor
            );

        return customerFuture.thenCombine(
            inventoryFuture,
            Quote::new
        );
    }
}
```

The two futures do not depend on each other's results. thenCombine constructs Quote only after both complete. The executor must have enough workers and the services must allow concurrent calls; otherwise, the logical graph is independent, but runtime execution may still be constrained by resources.

### 9.1. Comparison with a sequential chain

The following snippet creates an artificial dependency between the two loads:

```java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(
        () -> customers.load(customerId),
        executor
    );

CompletableFuture<Quote> quote =
    customer.thenCompose(loadedCustomer ->
        CompletableFuture.supplyAsync(
            () -> inventory.load(sku),
            executor
        ).thenApply(loadedInventory ->
            new Quote(loadedCustomer, loadedInventory)
        )
    );
```

In this graph, inventory is only started after customer completes. If the two services are independent, chaining increases the critical path and reduces parallelism opportunities.

### 9.2. Conditions for thenCombine to be appropriate

thenCombine is appropriate when the final result requires both futures. If one branch fails, the combined future typically completes exceptionally; a separate policy is needed if fallback or partial results are desired.

Do not use thenCombine just because you want to "run in parallel". First verify that the two operations are genuinely independent and their side effects can happen concurrently.

## 10. Java 17: Representing Control Dependencies and Lazy Branches

The following code waits for validation before launching exactly one branch:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class ConditionalDataflow {
    record Order(String id) {}
    record Result(String status) {}

    interface OrderService {
        boolean isValid(Order order);
        Result calculate(Order order);
        Result reject(Order order);
        Result persist(Result result);
    }

    static CompletableFuture<Result> process(
        Order order,
        OrderService service,
        Executor executor
    ) {
        return CompletableFuture.supplyAsync(
                () -> service.isValid(order),
                executor
            )
            .thenCompose(valid -> CompletableFuture.supplyAsync(
                () -> valid
                    ? service.calculate(order)
                    : service.reject(order),
                executor
            ))
            .thenApplyAsync(service::persist, executor);
    }
}
```

Validation is a control dependency: the predicate decides the branch. persist depends on the resulting value of the chosen branch. calculate and reject are alternative operations; only one branch is invoked.

If calculate/reject perform blocking I/O, the executor must be configured appropriately. If persist has side effects requiring idempotency, retrying the future does not by itself guarantee the side effect happens only once.

## 11. Common Mistakes When Reading/Drawing Graphs

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Connecting nodes in code line order | Describes control flow, not value dependencies | List inputs/outputs of each operation |
| Assuming A precedes B means B depends on A | Textual order does not prove dependency | Check whether B uses A's output |
| Omitting an edge because two nodes run on different threads | Thread placement does not erase data dependencies | Draw edges by input/output; the scheduler decides threads |
| Chaining two independent operations | Creates a false dependency and reduces parallelism | Use fan-out and then join when needed |
| Drawing two conditional branches as always-running tasks | Loses lazy-branch and side-effect semantics | Use predicate/gate/select |
| Using select after eager-executing both branches | Side effects of the unselected branch still occur | Launch only the selected branch |
| Ignoring loop-carried state | Races or wrong results under parallel execution | Model feedback/reduction |
| Assuming a DFG is always a DAG | Cannot represent feedback/iteration | Use cycles/iteration operators with defined semantics |
| Ignoring shared mutable state | Hidden dependencies and data races | Partition state, lock, or use atomic operators |
| Ignoring transaction/resource limits | Data-independent nodes still cannot run concurrently | Add resource policies or ordering constraints |
| Treating a call graph as a DFG | Call relations do not specify data inputs | Attach value edges and schemas |
| Treating an execution trace as a static graph | A single run shows only one execution schedule | Distinguish possible graphs from observed traces |
| Not describing error/cancellation | Graph leaves upstream failure behavior undefined | Document failure propagation and cleanup policies |
| Not annotating data types on edges | Hard to spot mismatches/schema errors | Name and type every edge |

## 12. Debugging a Suspicious Diagram

When looking at a diagram with sequential arrows, check:

### 12.1. Does the arrow mean "then next" or "data from here"?

If A → B only means B runs after A, it is a control/order edge. If B needs a specific output of A, it is a data dependency. If both meanings apply, document both or separate the edge types.

### 12.2. Is any node waiting for data it does not need?

If B does not use A's output yet the graph forces B to wait for A, the dependency may be false. Verify side-effect/resource constraints before removing it.

### 12.3. Can any node run before its inputs are ready?

If a producer → consumer edge is missing, the graph may allow a node to run too early or consume stale values.

### 12.4. Is any branch running unnecessarily?

Check whether the graph models predicates/gating or simply connects both branches into a merge. If both branches are eager-executed, unintended side effects may occur.

### 12.5. Is there unmodeled state?

Check global counters, mutable caches, transactions, deduplication maps, sequence numbers, and buffer pools. Shared state must have ownership or synchronization semantics.

### 12.6. Does the trace match the graph?

An actual trace may show two nodes running concurrently or one node waiting a long time. Cross-check the trace against the dependency graph to determine:

- When a node is actually ready.
- Whether a node is blocked by a dependency or by a resource.
- At which boundaries queues/backpressure exist.
- Whether retries or cancellation altered the schedule.

A trace is evidence of one run; it does not replace graph analysis and other possible schedules.

## 13. Testing to Verify the Graph

A correct graph must test both dependencies and independence.

### 13.1. Test dependencies

Hold producer A incomplete and verify consumer B has not run if B needs A's output. Only once A completes is B allowed to proceed.

### 13.2. Test independent branches

Use a latch to hold two source tasks at their starting point. Verify both can be submitted and overlap when the executor has sufficient workers. Do not use sleep to guess timing.

### 13.3. Test branch selection

For predicate true/false:

- Only the selected branch is invoked.
- The other branch produces no side effects.
- The result is passed to merge/persist correctly.
- A predicate error is not treated as false unless the contract specifies a fallback.

### 13.4. Test loop semantics

Compare sequential results and parallel reduction when the operation permits. For feedback state, verify each iteration uses the exact state from the previous iteration.

### 13.5. Test hidden dependencies

Run multiple tasks using the shared state/resource. Check invariants, races, transaction boundaries, rate limits, and per-key ordering.

### 13.6. Test failure propagation

Inject failures at each node and verify downstream dependents are cancelled/failed/fallen back per contract; whether independent branches continue must also be defined.

## 14. Checklist Before Calling a Diagram a DFG

- Every node has an identified operation and inputs/outputs.
- Every edge carries a clearly named value/token or constraint.
- No edge exists merely because two lines of code sit next to each other.
- Every consumer input has a producer or external source.
- Predicates and branch semantics are represented explicitly.
- Alternative branches are not mistaken for always-running concurrent branches.
- Loop-carried state and feedback are described.
- Side effects, ordering, and transaction constraints are recorded.
- Shared mutable state and resource limits are not omitted.
- Semantics exist for errors, cancellation, and retries.
- The graph shows which nodes are independent and eligible to run in parallel.
- Execution traces are used to verify runtime behavior, not to replace the static graph.

## 15. Practice Exercises

### Exercise 1: Reading dependencies

Code snippet:

```java
Customer c = loadCustomer(id);
Inventory i = loadInventory(sku);
return quote(c, i);
```

1. What call order does the CFG show?
2. Which data edges does the DFG have?
3. Under what conditions can the two load operations run in parallel?

### Exercise 2: Spotting false dependencies

A diagram has A → B → C. C uses outputs of A and B; B does not use A's output.

1. Which edge may be a false dependency?
2. What does a more appropriate DFG look like?
3. Why does chaining reduce parallelism?

### Exercise 3: Lazy branches

A snippet computes both acceptedResult and rejectedResult and then uses a ternary operator to select one.

1. Why can this cause unintended side effects?
2. How should the predicate be represented?
3. Which CompletableFuture operator should be used to create the branch after the predicate completes?

### Exercise 4: Loop-carried dependency

A loop updates total = total + value.

1. Why can't every iteration write to the same total concurrently?
2. When can parallel reduction be used?
3. Which combine semantics need to be checked?

### Exercise 5: Hidden dependency

Two nodes do not use each other's output, but both write to a mutable map.

1. Are they completely independent?
2. What errors can occur?
3. Give two ways to model/fix this.

### Exercise 6: Resource dependency

Two queries are data-independent but share a non-thread-safe database session.

1. Can the data DFG have no edge between the two queries?
2. Why should they still not run concurrently?
3. Where should the constraint be expressed?

### Exercise 7: Reading a trace

A trace shows node B starting 500 ms after node A, yet the DFG has no edge A → B.

1. What causes could explain the wait?
2. Should a data edge be added immediately?
3. Which metrics/traces should be inspected?

### Exercise 8: Evaluating a graph

A graph has two true/false branches connected to a merge, but no predicate node.

1. What information is missing from the graph?
2. If both branches have side effects, what is the risk?
3. How do you fix the graph to preserve lazy branching?

### Reference Answers

- **Exercise 1:** The CFG of the imperative code calls loadCustomer, then loadInventory, then quote. The DFG has id → loadCustomer → c and sku → loadInventory → i; both c and i feed into quote. They can run in parallel if the two services are independent, the APIs support concurrent calls, no non-thread-safe transaction/session is shared, and resources are sufficient.
- **Exercise 2:** A → B may be a false dependency because B does not use A's output. The DFG is A → C and B → C. Chaining forces B to wait for A unnecessarily, lengthening the critical path.
- **Exercise 3:** Both computations may already have called services/written logs/updated the database before selection. The predicate must drive a gate/select. Use thenCompose to create the future for the selected branch after the predicate completes.
- **Exercise 4:** Each iteration reads state written by the previous iteration, creating a loop-carried dependency. Parallel reduction fits when the operation can split into partial results and merge correctly. Check associative/commutative semantics, overflow, and floating-point rounding.
- **Exercise 5:** No; the shared map is hidden shared state. Lost updates, corruption, or visibility issues can occur. Use partition-local maps and then merge, a concurrent map with atomic operations, or serialize access with a lock.
- **Exercise 6:** The data DFG may have no edge between the two queries, but a resource constraint still limits concurrency. A non-thread-safe session can corrupt protocol or transaction state. Use separate connections/sessions, a pool/limiter, or an ordering constraint in the resource scheduler.
- **Exercise 7:** B may have waited for an executor slot, queue, semaphore, rate limit, resource, or an unmodeled upstream readiness condition. Do not add a data edge based solely on timestamps. Inspect queue wait, scheduler delay, thread states, resource metrics, and input readiness.
- **Exercise 8:** The predicate/control dependency is missing. If both branches run eagerly, the unselected branch's side effects still occur. Add a predicate and a conditional/gating operator to activate only the selected branch, then merge the output.

## Summary

A control-flow graph describes control transfer paths; a data dependency graph describes which values an operation needs and where those values come from. Code line order, call graphs, workflow arrows, or execution traces do not by themselves prove data dependencies. When drawing a DFG, identify each node's inputs/outputs, name and type edges, and separate data dependencies from control, ordering, and resource constraints. Two independent computations can run in parallel if no side effects or shared resources force serialization; conditional branches must preserve lazy semantics; loops must model state/feedback. Finally, cross-check the graph against traces and test dependencies, branches, shared state, cancellation, and failures. A useful DFG must pinpoint exactly what must wait for data, what can run independently, and what conditions constrain execution.
