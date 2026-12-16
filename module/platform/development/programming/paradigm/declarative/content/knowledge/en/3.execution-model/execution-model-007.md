# Data Dependencies and Task Graphs Instead of Explicit Statement Order

In imperative programs, authors typically express processing as a sequence of statements: do A, then B, then C. This order is natural when steps genuinely depend on one another. Yet in many problems, several tasks are independent and can run in any order as long as required data or conditions are ready. If we specify only **which task needs the result of which task**, the engine can construct a dependency graph, choose a valid execution order, and exploit concurrency.

This is a key perspective of the execution model in declarative programming. The author focuses on describing relationships among data, conditions, and tasks. The engine analyzes those relationships to schedule execution. Consequently, execution order can adapt flexibly to inputs, resources, and current state while outputs still adhere to declared semantics.

## 1. From Statement Sequences to Dependency Relationships

### What Does Statement Order Say?

Consider a quote-generation process:

```java
Customer customer = loadCustomer(customerId);
Inventory inventory = loadInventory(productId);
Price price = calculatePrice(customer, productId);
Quote quote = createQuote(customer, inventory, price);
```

Looking at the code, `loadCustomer` appears before `loadInventory`. Yet if those two data loads are independent, their textual order in code is not necessarily a business requirement. Calculating the price needs customer details; creating the quote needs customer, inventory, and price. The true relationships can be described as:

```text
loadCustomer ───────> calculatePrice ──────┐
      |                                    |
      └────────────────────────────────────┤
                                           v
loadInventory ────────────────────────> createQuote
```

In this graph, `calculatePrice` depends on `loadCustomer`; `createQuote` can start only once all three inputs are ready. `loadCustomer` and `loadInventory` do not depend on each other, so they can run concurrently. Writing a rigid sequential chain can accidentally force the engine to wait for an unrelated operation to finish before starting another.

### What Is a Task Graph?

A task graph (or dependency graph) represents units of work and the required relationships among them. A graph typically contains:

- **Nodes (vertices):** a task, transformation, computation step, resource, or observable state.
- **Edges:** dependency relationships between two nodes. An edge `A → B` usually means B requires data, a result, or a condition provided by A.
- **Source nodes:** tasks needing no results from any other task in the graph.
- **Sink nodes:** tasks producing final results or states the caller cares about.

When a task dependency graph has no cycles, it forms a Directed Acyclic Graph (DAG). A DAG expresses a partial order: certain tasks must precede others, while tasks without a dependency path between them can be ordered flexibly.

Crucially, an edge expresses **a precondition required for correct execution**, not merely textual position in a snippet. The engine can choose one concrete schedule among many valid schedules.

### Total Order vs. Partial Order

A sequence of statements creates a total order: A before B, B before C, C before D. A dependency graph only requires order between related pairs of tasks.

For example, if A and B are independent and C needs both, all of the following schedules are valid:

```text
Schedule 1: A → B → C
Schedule 2: B → A → C
Schedule 3: A and B run concurrently; once both finish, C runs
```

These schedules are different linearizations of the same partial order. They may differ in completion time while preserving dependency constraints and intended results.

## 2. Types of Dependencies to Identify

Not every edge in a graph carries the same meaning. When designing a model, distinguish dependency types so the engine has enough information to schedule safely.

### Data Dependencies

This is the most common type: task B needs a value produced by A.

```text
read file → parse data → normalize → write output
```

Without the input data, parsing cannot produce valid results. Data dependency edges clearly identify who produces data and who consumes it.

### Control Dependencies

A task runs only when a condition or check result permits it.

```text
validate order
       |
       v
   order valid?
    /     \
  Yes      No
  |         |
charge    reject
```

Both branches need not run together. The engine needs to know which branch activates based on the condition outcome. Control dependencies frequently appear in workflows, rule engines, and branching pipelines.

### Resource Dependencies and Read/Write Conflicts

Two tasks may pass no data directly between each other yet still cannot run concurrently because both modify the same resource. For example, two tasks updating the same file, the same database record, or the same exclusive device.

In read/write analysis, three conflict patterns arise:

- **Read after write (RAW):** B needs to read the new value written by A. A must finish writing before B reads.
- **Write after read (WAR):** A needs to read the old value before B overwrites it.
- **Write after write (WAW):** two writes to the same location require a clear ordering or merge mechanism.

These relationships are critical when an engine schedules parallel execution. If conflicts go undeclared or undetected, execution schedules can cause race conditions, lost updates, or order-dependent results.

### Order and Time Dependencies

Some workflows impose timing constraints: task B can start only after a timestamp, after a wait duration expires, or after an event occurs. This is a temporal relationship, not simply output data.

For instance, sending a payment reminder must happen after an invoice is issued and after a grace period. The specification must clarify timestamps, time zones, cancellation conditions, and late-event handling.

## 3. How Does an Engine Execute a DAG?

### Building the Graph

The engine first identifies nodes and edges from a query, pipeline, configuration, or workflow. An edge should be added only for genuine requirements: input data, control conditions, or resource constraints. Adding unnecessary edges restricts concurrency; omitting mandatory edges risks incorrect execution.

### Finding Ready Nodes

In a DAG, a node can start once all its mandatory dependencies have finished or supplied sufficient data under the engine's semantics. A common algorithm tracks remaining unfinished dependencies (remaining in-degree):

1. Place nodes with zero unfinished dependencies into a ready queue.
2. Pick a node according to the scheduling policy and execute it.
3. When the node finishes, update the status of nodes consuming its output.
4. Enqueue any node whose preconditions are now met.
5. Continue until all required nodes complete or an error is detected.

This is the core idea behind topological sort and many task schedulers. A valid topological ordering guarantees every node appears after its dependencies. A single DAG may admit many topological orderings.

### Scheduling on Real Resources

When multiple nodes are ready, the engine decides which runs first and where. It may consider:

- CPU cores, memory, devices, or concurrency limits.
- Estimated cost and expected runtime.
- Critical path: the longest dependency chain determining minimum completion time in certain models.
- Priority, deadlines, fairness, and data locality.
- Data transfer costs across machines, processes, or storage regions.

Ready task count reflects potential parallelism. Yet having many independent nodes does not mean the system should always run all of them simultaneously: resources are finite, and spawning too many concurrent tasks can increase contention and coordination overhead.

### Illustrative Execution Schedule Diagram

```mermaid
flowchart TD
    A[Load customer profile] --> C[Calculate price]
    B[Load inventory] --> D[Create quote]
    C --> D
    A --> D
```

`A` and `B` can begin independently. `C` waits for `A`; `D` waits for `A`, `B`, and `C`. If `A` takes a long time, `B` can still finish meanwhile. The engine does not have to idle a thread merely because an earlier textual line has not completed.

### A Graph Does Not Automatically Mean Parallel Execution

A graph expresses feasibility and constraints. Whether execution actually runs in parallel depends on the engine, configuration, data size, resources, and policies. An engine may run a valid sequential schedule on a small machine, or distribute multiple nodes across multiple workers when resources allow.

Additionally, some engines process in streaming fashion: a consumer node can start receiving data as soon as a producer emits its first chunk, without waiting for the entire upstream task to finish. In that case, edges represent data streams, and backpressure, buffering, and item ordering rules become vital.

## 4. Dependency Graphs Across Declarative Models

### SQL: Query Plans as Operator Graphs

SQL authors describe desired data, filter predicates, joins, and aggregations. The database parses the query into a logical representation and picks a physical plan. The plan typically consists of operators like scan, filter, join, aggregate, and sort connected by data flow.

Example:

```sql
SELECT c.region, SUM(o.total_amount) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID'
GROUP BY c.region;
```

A plan might read `orders`, filter paid orders, join with `customers`, and group by region. The optimizer can reorder joins or push filters closer to the data source if the transformation preserves results. The author does not dictate exact physical operator order; the engine chooses based on semantics and cost estimates.

That does not mean the engine can reorder anything freely. A transformation is valid only if it preserves SQL semantics, including `NULL` handling, join rules, duplicate rows, requested ordering, and transaction boundaries. If the query specifies `ORDER BY`, the engine must guarantee that order even though it may pick a different sort algorithm.

### Java Stream: Pipelines Expressing Transformation Dependencies

A Stream pipeline describes data transformation steps:

```java
List<String> result = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(Order::customerName)
    .distinct()
    .sorted()
    .toList();
```

Operations have data dependencies: `map` receives elements passing `filter`; `distinct` receives customer names; `sorted` sorts deduplicated names. Intermediate operations are typically executed lazily when a terminal operation like `toList()` runs.

However, a pipeline is not always turned into a DAG where every operation runs independently. Many operations process elements in streams, while `sorted` and `distinct` may require state or observing multiple elements. `parallelStream()` allows parallel execution when appropriate, yet results and performance depend on encounter order, collector characteristics, side effects, and data splitting/merging overhead.

If business logic requires initial encounter order, choose order-preserving operations. If order is unnecessary, consider dropping order constraints for more flexibility. Do not use side effects inside `map` or `filter` to implicitly control ordering, as that obscures dependencies and breaks under parallel execution.

### Logic and Constraints: Dependencies in Inference and Search

In logic programming, we declare facts and rules. One rule may depend on conclusions inferred by another rule. The engine builds dependency relationships among clauses and applies unification, constraint propagation, or search strategies to derive results.

Example:

```text
eligible(X) :- member(X), active(X), not suspended(X).
priority(X) :- eligible(X), high_value(X).
```

Rule `priority(X)` depends on `eligible(X)` and `high_value(X)`; `eligible(X)` depends on membership, active status, and non-suspension. The engine reasons from these relationships rather than the textual order of rules in a file.

In constraint programming, variables are linked through constraints. When one variable's domain narrows, the engine can propagate consequences to other variables. A single constraint can affect multiple variables in reverse; hence constraint graphs represent bidirectional relationships and are not necessarily DAGs. The engine uses propagation, branching, and backtracking to find solutions.

When recursive rules or dependency graphs contain cycles, the engine needs proper semantics such as fixed-point computation, iterating until no new information emerges, or search strategies. One cannot simply apply topological sort to a cyclic graph assuming every node runs once.

### DSLs and Workflows: Declaring Execution Conditions

A workflow DSL can describe tasks and dependency conditions:

```yaml
tasks:
  fetch_customer:
    action: load_customer
  fetch_inventory:
    action: load_inventory
  calculate_price:
    action: calculate_price
    needs: [fetch_customer]
  create_quote:
    action: create_quote
    needs: [fetch_customer, fetch_inventory, calculate_price]
```

This illustrates the structure, not mandatory syntax of a specific engine. The `needs` field expresses dependencies; the workflow engine can run the two independent data loads concurrently and wait for all inputs before creating the quote.

A well-designed DSL must define edge semantics clearly: does a dependency wait for the predecessor to start, finish, succeed, or merely emit an event? It must also define handling when a task fails, retries, cancels, or is skipped.

### Desired State: Relationships Between Resources and State

In a desired-state model, users declare the target end state—for instance, a service needs three replicas and depends on a network configuration. A controller observes actual state, detects unready resources, and adjusts them according to dependency relationships.

For example, an application can become ready only after configuration is created, secrets are ready, and storage is reachable. These relationships guide controllers toward a sensible adjustment order. However, desired state is typically maintained continuously via reconciliation loops rather than a one-shot DAG. When a resource changes or is deleted, the controller may have to recompute dependencies.

## 5. When Can Execution Order Change?

The engine may reorder execution only if observable results remain compliant with semantics. Two tasks can be swapped when no data, control, resource, or side-effect dependency forces a specific order.

### Cases Usually Safe to Schedule Flexibly

- Two independent read queries from separate data sources.
- Two pure computations reading immutable inputs and producing separate outputs.
- Two pipeline branches sharing no mutable state.
- Joins reorderable when transformations are equivalent and SQL semantics permit.
- Independent build tasks running concurrently once their inputs are ready.

### Cases Requiring Order Preservation

- Step B needs a new value produced by A.
- Two tasks write to the same resource and the result depends on write order.
- A notification task must run only after a transaction commits.
- A computation depends on encounter order or requires ordered output.
- External side effects exist such as sending emails, charging payments, or calling non-idempotent APIs.

For example, `validateOrder` and `calculateTax` can run concurrently if both only read immutable order data. `chargePayment` must wait until the order is validated and final amount calculated. `sendConfirmation` must wait until the payment transaction succeeds. Looking only at step names without declaring these conditions risks incorrect scheduling.

### Side Effects Increase Dependencies

A pure function produces identical output for identical input and mutates no external state. Such functions are easy to reorder, parallelize, and test. By contrast, functions reading/writing global state, updating files, writing databases, or calling external services introduce hidden dependencies.

If a workflow has two steps updating the same account balance, you must specify serialization, transactions, locks, or atomic updates. Declaring two steps independent does not make them safe to run concurrently.

## 6. Cycles, Iteration, and Fixed Points

DAGs fit work with acyclic dependencies. Yet not every declarative model is purely a DAG.

A cycle in a graph can mean two things:

1. **Modeling error:** A waits for B, B waits for C, and C waits for A; no step can start. In ordinary task workflows, this is usually an error that must be caught before execution.
2. **Intentional iteration:** results from the current round become inputs to the next round until a stopping condition or fixed point is reached.

For example, a page-ranking or dependency-scoring system may iterate to update scores until values stabilize. The engine must define the starting point, update rule, convergence condition, and iteration limit.

In desired-state controllers, repeated reconciliation loops are normal: observe actual state, compute diff, apply changes, and re-observe. The goal is convergence toward desired state. If controllers repeatedly overwrite each other or the target keeps shifting, the system may oscillate instead of converging.

Therefore, do not assume every cycle is wrong. Determine whether the model supports recursion or iteration, and how termination semantics are defined. A simple DAG scheduler does not automatically understand loop semantics.

## 7. Failures, Retries, and Schedule Determinism

When a node fails, dependent nodes usually wait, are skipped, or switch to error-handling branches. How failures are handled is part of the execution specification.

### Error Propagation and Retry Policies

An engine may support:

- Halting tasks dependent on a failed node.
- Running an error-handling branch or compensation task.
- Retrying after backoff delays up to a maximum count.
- Continuing unaffected independent branches.
- Canceling tasks no longer needed once the target result is satisfied.

Retries can cause side effects to happen multiple times. For instance, if a payment request reached the gateway yet the response was lost, retrying the same operation could charge twice. Such tasks require idempotency keys, transaction status checks, or deduplication mechanisms.

### Deterministic Results and Completion Order

When multiple nodes run in parallel, completion order can vary across runs. If each node produces an independent result and the combiner is associative, the engine can merge results in various orders. Yet if operations are order-sensitive or involve rounding, results can differ.

For example, integer addition without overflow is associative. Floating-point addition can vary slightly depending on summation order. If exact reproducibility is required, the specification must prescribe aggregation strategy or acceptable tolerance.

Similarly, if output is a list, element order must be specified explicitly. Parallel execution does not automatically guarantee completion order matches input order. You may need sequence indices, a final sort, or an API preserving encounter order.

### Observing the Graph in Operations

To understand why a workflow is slow or stuck, inspect:

- Which nodes are waiting and which dependencies remain unfinished.
- Which nodes are running, on which workers, and consuming what resources.
- Wait times, execution durations, retry counts, and failure reasons.
- The critical path and bottleneck nodes.
- Which nodes could not trigger because a conditional branch was not taken.

In SQL, inspect the execution plan; in workflows, inspect DAG runs and per-task logs; in controllers, inspect reconciliation events and resource statuses. Visibility into dependencies enables better diagnosis than looking solely at a final error line.

## 8. Designing Reliable Task Graphs

### Step 1: Identify Units of Work

Break processes into nodes with clear inputs, outputs, and responsibilities. Avoid overly coarse nodes that hide progress, yet also avoid over-splitting to the point where coordination cost exceeds actual work.

### Step 2: Declare All True Dependencies

For each node, identify required data, required conditions, accessed resources, and possible side effects. Capture hidden dependencies from shared state. Do not rely on line order in configuration to implicitly express mandatory prerequisites.

### Step 3: Distinguish Completion Dependencies from Data-Ready Dependencies

In batch processing, B may have to wait for A to finish completely. In streaming, B can consume data as soon as A emits chunks. The specification must clarify synchronization points, buffer sizes, backpressure policies, and late-data handling if they affect outputs.

### Step 4: Validate Cycles and Paths

For workflows requiring a DAG, check for cycles before execution. Identify unreachable nodes, nodes with no path to final outputs, and unnecessary dependencies. For iterative models, define convergence conditions, iteration caps, and non-convergence handling.

### Step 5: Define Scheduling Policies

Specify concurrency limits, priorities, timeouts, retries, cancellation, error handling, and fairness. If tasks require exclusive resources, declare resource limits to avoid contention. Do not maximize parallelism blindly; balance throughput, latency, and cost.

### Step 6: Test Both Results and Schedules

Test final results, data invariants, mandatory ordering, and error behavior. Deliberately slow down one branch to verify independent branches still progress; fail one node to test error propagation; run repeatedly to uncover undeclared order dependencies. Measure actual timings and compare with the expected critical path.

## 9. Common Misconceptions

**"A dependency graph always determines a single order."** Incorrect. A DAG usually admits multiple topological orders. The engine picks a suitable schedule among them.

**"Two nodes with no direct edge between them can always run concurrently."** Not necessarily. They may contend on a shared resource or share side effects not modeled as edges.

**"Declaring a graph means the engine automatically runs in parallel."** Incorrect. The graph indicates which tasks can become ready; resources and scheduling policies determine actual parallelism.

**"Every dependency graph must be a DAG."** Incorrect. One-shot task workflows usually require DAGs, whereas recursive inference, constraints, and reconciliation can involve cycles with iterative or fixed-point semantics.

**"Statement order alone suffices to describe dependencies."** Not always. Textual order can impose redundant constraints hiding independent work; conversely, hidden side effects can create dependencies not safely captured by current ordering.

**"Completion order equals result order."** Incorrect. Under concurrent execution, nodes may complete in varying orders. If output order matters, declare and enforce it explicitly.

## 10. Self-Check Questions

1. In the quote-generation flow, why can loading customer profiles and loading inventory run concurrently, while creating the quote must wait for required results?
2. Distinguish data dependencies, control dependencies, and resource dependencies with one example each.
3. Why can a DAG have multiple valid topological orders? What must those schedules preserve?
4. A workflow contains a cycle. How do you distinguish a dependency bug from intentional iterative computation?
5. Why can two tasks writing to the same resource be unsafe to run in parallel even when they exchange no data directly?
6. If a workflow sending a payment times out and retries, what mechanism is needed to avoid executing the side effect twice?
7. In Java Stream or SQL, which output ordering requirements must be expressed explicitly?

View a declarative program as a set of semantically meaningful dependency relationships. When those relationships are fully described, the engine can select flexible schedules, run independent work concurrently, and handle failures safely while upholding the results demanded by the specification.
