# Fusing Transformation Steps and Reducing Intermediate Structures

A declarative program often describes data passing through multiple transformations: filtering, mapping, projecting columns, joining, grouping, sorting, or aggregating. This style makes intent clear, but if the engine allocates a new data structure after every step, the cost of allocation, copying, and memory reads/writes can exceed the cost of the actual computation.

Transformation fusion (fusion) combines multiple adjacent processing steps into a single execution unit to reduce creating and traversing intermediate data. A pipeline of filter, map, and aggregate can execute in a single pass; a query plan can fuse scan, filter, and projection into one operator; a compiler can fuse two loops over the same array when semantics do not change.

Fusion is more than deleting a temporary variable. The engine must prove that combining steps preserves observable order, error handling, NULL behavior, side effects, and arithmetic results. Over-fusing can also increase register pressure, reduce parallelism, make code harder to optimize, or eliminate necessary boundaries such as sort, checkpoint, or network exchange.

This lesson explains how to identify intermediate structures, common forms of fusion, applicability conditions, performance trade-offs, and testing practices so the engine optimizes without altering results.

## 1. Where do intermediate structures appear?

A transformation step may allocate a new structure for the next step to consume. Example:

~~~java
List<String> names = new ArrayList<>();
for (Customer customer : customers) {
    if (customer.isActive()) {
        names.add(customer.getName().trim());
    }
}
~~~

If the program splits into multiple collections:

~~~java
List<Customer> active = customers.stream()
    .filter(Customer::isActive)
    .toList();

List<String> rawNames = active.stream()
    .map(Customer::getName)
    .toList();

List<String> normalized = rawNames.stream()
    .map(String::trim)
    .toList();
~~~

Each toList allocates a collection and subsequent steps traverse the data again. Splitting into steps can be readable, debuggable, and reusable, yet introduces extra allocations and memory traffic.

### Types of intermediate structures

- Temporary collections: List, Set, or Map created between steps.
- Arrays or buffers: data copied to another memory region.
- Temporary tuples/records: objects allocated solely to pass a few values.
- Iterators or wrappers: stacked adapter layers around the same data source.
- Materialized relations: an operator's output stored as a temporary table.
- Intermediate messages or events: data serialized and deserialized between steps.
- AST/IR nodes: structures created by a compiler to represent expressions before lowering to executable form.

Not every intermediate structure is wasteful. A buffer may be needed for sorting, a snapshot may be needed for consistency, and a materialized result may be reused multiple times. Distinguish structures that exist purely due to implementation details from those carrying meaning or forming required boundaries.

## 2. What is fusion?

Fusion combines two or more transformations into a single execution unit, typically to reduce data traversals, operator calls, or materialized data volume.

Example pipeline:

~~~text
source
  -> filter(active)
  -> map(normalizeName)
  -> map(toSearchKey)
  -> collect
~~~

Can be executed as a single loop:

~~~java
List<String> keys = new ArrayList<>();
for (Customer customer : customers) {
    if (!customer.isActive()) {
        continue;
    }

    String normalized = customer.getName().trim();
    keys.add(normalized.toLowerCase(Locale.ROOT));
}
~~~

The filter, normalize, and lowercase steps still exist conceptually. The engine merely combines them so each record flows through one pipeline rather than creating multiple collections.

### Fusion does not mean dropping every step

Fusion usually preserves each transformation's logic while changing how they execute. Some transformations can be fused; others require materialization or synchronization boundaries.

For example, sorting must inspect many elements to determine global order. You cannot always fuse sorting into an independent per-record calculation. An engine may still pipeline reading and parsing, yet require a buffer or external sort at the sort boundary.

## 3. Common types of fusion

| Type | What it combines | Typical benefit |
|---|---|---|
| Loop fusion | Multiple loops over the same index domain | Fewer passes and array reads/writes |
| Map/filter fusion | Map and filter operations in a pipeline | Avoids intermediate collections |
| Operator fusion | Multiple query operators into one runtime operator | Reduces dispatch and buffering |
| Pipeline fusion | Connects producer and consumer into one pipeline | Reduces materialization and increases streaming |
| Expression fusion | Multiple expressions into one expression or kernel | Reduces temporary objects and call overhead |
| Stream fusion | Combines stream stages into a single traversal | Reduces queues, wrappers, or context switches |

Names and levels of support vary across compilers, query engines, and stream frameworks. What matters is understanding the fused unit and the conditions for preserving semantics.

## 4. Loop fusion

Loop fusion combines loops sharing the same iteration domain or having compatible dependency relationships.

### Example of two independent loops

~~~java
for (int i = 0; i < values.length; i++) {
    normalized[i] = values[i] * scale;
}

for (int i = 0; i < values.length; i++) {
    squared[i] = normalized[i] * normalized[i];
}
~~~

Can be fused:

~~~java
for (int i = 0; i < values.length; i++) {
    double value = values[i] * scale;
    normalized[i] = value;
    squared[i] = value * value;
}
~~~

The fused version reads values once, keeps value in a local variable, and writes two outputs. It eliminates one traversal and can improve locality.

### Safety conditions

Before fusing, verify:

- Both loops share the same iteration domain or can align domains.
- No dependency forces the second loop to need the entire output of the first loop.
- No aliasing causes output writes to affect inputs of other iterations.
- Exception and side-effect ordering does not change observably.
- Overflow, floating-point rounding, or precision semantics do not change.

If the first loop writes to an array read by the second loop, fusion can be safe when each iteration depends only on the same index. If the second loop reads from other indices or depends on prior iterations, deeper dependency analysis is required.

### Loop fission can also be beneficial

Loop fission splits one loop into multiple loops. It is not the opposite that is always bad. Splitting a loop can:

- Enable vectorization of individual computations.
- Increase parallelism.
- Reduce register pressure.
- Improve cache-friendly memory access patterns.
- Allow skipping a phase if its result goes unused.

Compilers must weigh both fusion and fission based on target architecture, data, and dependencies. Never apply fusion as a mandatory rule.

## 5. Map/filter fusion in Java Stream

Java Stream lets you express pipelines:

~~~java
List<String> result = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::getName)
    .map(name -> name.trim().toLowerCase(Locale.ROOT))
    .filter(name -> !name.isEmpty())
    .toList();
~~~

Intermediate operations like filter and map are lazy. When a terminal operation like toList is called, the pipeline executes over the data. For ordinary pipelines, Stream avoids creating a new List after every filter/map; stages cooperate during traversal.

This resembles fusion: data flows through stages without materializing collections at each step.

### Stateful operations introduce different boundaries

Operations such as sorted or distinct may need to retain state or buffer many elements. Limit, skip, and certain other operations have semantics tied to traversal order or state.

Example:

~~~java
List<String> topNames = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::getName)
    .sorted()
    .limit(20)
    .toList();
~~~

Filter and map can process elements one by one, whereas sorted typically needs to collect and sort candidates before knowing the first 20 elements in order. Never assume every stage can execute as a stateless transformation.

### Parallel Streams

Parallel Streams split data into chunks for parallel processing and combine results. Fusion must not violate reduction associativity, encounter order, or collector constraints. A non-associative reduce can produce different results under different chunk groupings.

Never use shared mutable state inside lambdas as a substitute for reduction. Doing so introduces race conditions and schedule-dependent results.

## 6. Operator fusion in query engines

A query plan may consist of separate operators:

~~~text
Project(name, total)
  Filter(status = "PAID")
    Scan(orders)
~~~

If the physical engine supports it, the scan operator can read required columns, evaluate predicates, and emit only output fields. Then separate filter and project operators are unnecessary.

### Why is fusing operators helpful?

- Reduces dispatch calls between operators.
- Avoids writing and re-reading intermediate buffers.
- Reduces temporary row/tuple allocations.
- Enables vectorized execution.
- Pushes conditions closer to the data source.

### Logical plans vs. physical operators

The logical plan should keep transformations distinct so semantics stay clear and the optimizer can analyze easily. The physical planner decides how to fuse them into a concrete operator or pipeline.

For example, the logical plan still has Scan, Filter, and Project. The physical plan may instantiate one fused scan operator doing all three. Thus logical explain shows intent while physical explain shows execution strategy.

### Do not fuse across every operator

Sort, aggregate, join, window, exchange, and sink can introduce required boundaries. Some operators stream; some block; some hold large state. The physical planner must know which operators can pipeline and which must materialize.

## 7. Pipeline fusion and materialization

Pipeline execution passes data directly from producer to consumer. If operator A produces a batch and operator B processes it immediately, the engine avoids writing the batch to a global collection and re-reading it.

~~~mermaid
flowchart TD
    subgraph Materialized
      A1[Scan] --> B1[Write temporary buffer]
      B1 --> C1[Read buffer]
      C1 --> D1[Filter]
      D1 --> E1[Write another buffer]
      E1 --> F1[Read buffer]
      F1 --> G1[Project]
    end
    subgraph Pipelined
      A2[Scan] --> B2[Filter]
      B2 --> C2[Project]
      C2 --> D2[Consumer]
    end
~~~

Pipelining reduces memory traffic, though it does not eliminate all buffering. Small buffers may be needed to coordinate batches, handle asynchrony, or provide backpressure.

### Blocking and streaming operators

Streaming operators emit output as they receive input. Blocking operators need much or all input before producing output.

| Operator | Typical behavior | Why materialization may be needed |
|---|---|---|
| Filter | Streaming | Usually unnecessary |
| Project | Streaming | Usually unnecessary |
| Map | Streaming | Usually unnecessary |
| Sort | Blocking | Needs global ordering across dataset |
| Hash aggregate | Stateful/blocking per group | Needs hash table or per-group state |
| Hash join | Build/probe | Must retain build side |
| Window | May need partition/order buffers | Needs frames and ordering |
| Network exchange | Streaming or buffered | Needs queues and partitioning |

Actual characteristics depend on implementation and query. For example, top-k can use a heap to avoid a full sort; aggregation can stream if input is already grouped by key.

### Materialization can be the right choice

Materializing a result can help when:

- The result is consumed multiple times.
- A consistent snapshot is needed.
- Checkpoints are needed for fault recovery.
- Two parallel pipelines need decoupling.
- A downstream step requires random access or global ordering.
- Network or process boundaries require serialization.

Fusion eliminates only unnecessary intermediate structures. It should not erase meaningful boundaries for consistency, recovery, or reuse.

## 8. Expression fusion and temporary object elimination

An expression can allocate multiple intermediate objects:

~~~java
double result = Math.sqrt(
    Math.pow(x, 2) + Math.pow(y, 2)
);
~~~

A compiler can inline or transform this into direct computation if semantics stay identical:

~~~java
double result = Math.sqrt(x * x + y * y);
~~~

This example illustrates expression structure only. For floating-point numbers, Math.pow and multiplication do not always share identical rounding, overflow, underflow, or edge-case behavior. A compiler must not alter operations based purely on real-number algebra when the language demands strict floating-point semantics.

### Scalar replacement

A small object may be allocated solely to hold a few fields. If the object does not escape its scope and the compiler proves how it is used, it can replace the object with scalar values in registers or stack slots.

This technique is called scalar replacement and often pairs with escape analysis. It lowers allocations and garbage collection pressure without modifying source code.

### Common subexpression elimination

If the same pure expression is evaluated repeatedly, a compiler or optimizer can compute it once and reuse it:

~~~text
price * taxRate + shipping
price * taxRate - discount
~~~

The price * taxRate part can be shared if operands remain unchanged and the expression is non-volatile. If the expression reads the clock, random sources, mutable state, or calls side-effecting functions, merging can change results.

Common subexpression elimination and fusion are related yet distinct: CSE eliminates duplicate computations; fusion merges steps to cut intermediate structures and execution overhead.

## 9. Stream fusion in reactive and event pipelines

An event-processing pipeline might look like:

~~~text
source
  -> decode
  -> filter
  -> map
  -> enrich
  -> sink
~~~

If each stage creates a separate queue, wrapper, or task, scheduling and context-switching costs can grow large. A framework can fuse stateless stages inside the same runtime loop.

### Benefits

- Fewer queues and wrappers.
- Less context switching.
- Fewer event envelope allocations.
- Higher throughput when stages are small.
- Backpressure maintained within a controlled pipeline.

### Boundaries that should not be fused

An async boundary may be preserved to:

- Separate CPU-bound and I/O-bound workloads.
- Isolate failures.
- Bound concurrency.
- Balance load.
- Buffer when producer and consumer speeds diverge.
- Provide checkpoint or durability boundaries.

Fusing all stages into one event loop cuts overhead yet can let a slow stage block the entire pipeline. Measure throughput, tail latency, and backpressure, not just operator counts.

## 10. Semantics-preservation conditions

Fusion is valid only when observable results and behavior remain within the program's contract.

### Evaluation order

If two steps have side effects, fusing or reordering them can change side-effect ordering. Do not move logging calls, message sends, or state updates across a boundary if semantics require the original order.

### Exceptions and short-circuiting

A later expression may be evaluated only when an earlier step allows it. For instance, a filter drops records before a map calls a throwing function. Fusion must preserve evaluation guards and never eagerly run the function on filtered-out records.

### NULL and three-valued logic

In SQL, predicates can return TRUE, FALSE, or UNKNOWN. Fusing filters, substituting expressions, or pushing predicates to connectors must preserve these exact semantics.

### Volatile functions

Functions reading time, randomness, or external state can return different values across calls. CSE or fusion must not arbitrarily reduce invocation counts or alter invocation timing if observable.

### Floating-point and overflow

Computer floating-point addition is not associative. Changing addition order or fusing reductions can alter results due to rounding. Integer overflow also depends on language and data types. Optimizers must honor defined arithmetic semantics.

### Ordering and stability

If a DSL promises encounter order, fusion and parallelization must preserve order or vary only within permitted bounds. A stable sort has different semantics from an unstable sort when keys tie.

## 11. Fusion and vectorization

Fusion often pairs well with vectorized execution. Instead of invoking an operator per record, the engine can apply multiple transformations over a batch:

~~~text
for each batch:
  load columns
  evaluate predicate vector
  select matching rows
  compute projected values
  pass compacted batch to next operator
~~~

Predicate evaluation and projection can run in one loop over a columnar batch. This cuts dispatch overhead and improves SIMD utilization.

However, fusion can enlarge kernels, increase register pressure, or complicate code generation. Sometimes splitting kernels yields better locality and parallelism.

## 12. Fusion in compilers and query optimizers

Fusion can happen at several stages:

| Stage | Mechanism | Example |
|---|---|---|
| Source/API level | Developer writes one traversal instead of multiple collections | Combining filter and map in one loop |
| DSL/IR level | Rewrites logical expressions or pipelines | Fusing map/filter stages |
| Physical planning | Selects a fused operator | Scan + filter + project |
| Code generation | Generates one kernel for multiple operators | Vectorized fused loop |
| Runtime adaptation | Merges stages when workload fits | Fused stream operator |

The optimizer should keep the logical plan clear enough for semantic analysis. The physical planner decides operator fusion based on backend and runtime capabilities.

Not every engine has separate layers. A small interpreter may fuse while compiling an AST into closures or bytecode. What matters is being able to explain where fusion happens and verify semantics afterward.

## 13. When should you avoid fusion?

Fusion can hurt when:

- Independent stages can run in parallel and fusion destroys concurrency.
- A stage needs a large buffer or random access.
- A checkpoint/recovery boundary is required.
- Results are reused across multiple consumers.
- One slow stage causes head-of-line blocking.
- An oversized kernel increases register pressure or instruction cache misses.
- Error isolation requires boundaries between stages.
- A step has side effects with a distinct ordering contract.

For example, consider a pipeline with image decoding, resizing, and uploading. Fusing decode and resize in one worker saves buffering, whereas upload is slow I/O and may need a separate queue so CPU workers do not block waiting on the network.

### Fusion and fission are two tools

A strong optimizer both fuses and splits:

- Fuse small computations to cut dispatch overhead.
- Split stages to run in parallel.
- Fuse filter with scan when the source supports it.
- Keep materialization when reuse or checkpoints are needed.
- Split an overly large kernel to relieve register pressure.

The goal is choosing execution boundaries with lower cost, not minimizing operator counts.

## 14. Evaluating costs and benefits

A simple cost model:

~~~text
totalCost =
  computeCost
  + allocationCost
  + memoryTraffic
  + dispatchCost
  + synchronizationCost
  + networkCost
~~~

Fusion usually cuts allocation, memory traffic, and dispatch. Yet it can raise compute cost via duplicated work, higher register pressure, or reduced parallelism.

Metrics to measure:

- Throughput: records/second or requests/second.
- Latency: median, p95, and p99.
- Allocation rate and GC pauses.
- Peak memory and spill volume.
- CPU cycles, cache misses, and branch misses if profiling is available.
- Bytes read/written and network transfer.
- Queue depth and backpressure duration.
- Compile/plan time if fusion increases code generation overhead.

Never evaluate from one tiny run. Use representative data, warm-up, multiple iterations, and separate benchmark setup from measurement.

## 15. Example pipeline fusion decision

Suppose a report needs to:

1. Read orders.
2. Keep paid orders.
3. Compute net amount.
4. Group by customer.
5. Sum totals.

An implementation allocating a collection after every step:

~~~java
List<Order> paid = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();

List<OrderAmount> amounts = paid.stream()
    .map(order -> new OrderAmount(
        order.customerId(),
        order.total() - order.discount()
    ))
    .toList();

Map<String, BigDecimal> totals = amounts.stream()
    .collect(Collectors.groupingBy(
        OrderAmount::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            OrderAmount::netAmount,
            BigDecimal::add
        )
    ));
~~~

A Stream pipeline avoids temporary collections for intermediate operations when written as one pipeline:

~~~java
Map<String, BigDecimal> totals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            order -> order.total().subtract(order.discount()),
            BigDecimal::add
        )
    ));
~~~

Here filter and net-amount calculation execute during traversal into the collector. The collector still holds per-customer state to sum totals; that is essential aggregation state, not a redundant intermediate collection.

At very large scale, a query engine may use hash aggregation or distributed aggregation. Consider customer cardinality, memory budget, partial aggregation feasibility, and addition semantics.

## 16. Testing correctness after fusion

A fused implementation should be checked against a simple, clear reference implementation.

### Differential testing

Run the same inputs through:

- The unfused pipeline.
- The fused pipeline.

Compare results, errors, ordering, and side effects per contract. For floating-point numbers, define tolerance if semantics allow approximation; never invent tolerance to hide disallowed changes.

### Property-based testing

Generate data with:

- Empty collections.
- Single elements.
- NULL or missing values.
- Boundary values.
- Duplicate keys.
- Varied input orders.
- Functions that can throw exceptions.
- Skewed data or very large batches.

Verify the fused result matches the reference pipeline without exceeding resource limits.

### Side-effect boundary tests

Count function invocations, write ordering, emitted messages, and committed transactions. Fusion must not alter observations promised by the DSL.

### Cancellation and failure tests

Cancel mid-pipeline, fail a connector, or simulate memory pressure. Verify buffers release cleanly, no partial output is published as successful, and retries do not duplicate side effects.

## 17. Benchmarking and profiling

Benchmarks must answer a specific question: which costs does fusion reduce, and does it raise any other costs?

A workflow:

1. Select representative workloads, including small and large datasets.
2. Record the pre-fusion baseline.
3. Warm up runtime/JIT if applicable.
4. Run multiple iterations and record latency distributions.
5. Measure allocations, GC, memory, and throughput.
6. Profile CPU to locate dispatch, branch, or cache bottlenecks.
7. Enable fusion and repeat under identical conditions.
8. Verify correctness via differential tests.
9. Compare p95/p99, not only averages.

For Java, JMH is suitable for microbenchmarks with controlled warm-up and forks. For query engines, use explain/analyze and datasets large enough to reflect I/O, memory, and network. Never infer production performance from a toy loop.

## 18. Common design mistakes

**Fusing every stage into one giant function.** Code becomes hard to test and explain. Keep logical stages distinct; fuse only during physical execution when beneficial.

**Deleting every intermediate collection.** Some collections serve as snapshots or reused results. Eliminate only unnecessary structures.

**Assuming map/filter are always stateless.** Functions can read the clock, randomness, or mutable state. Classify volatility and preserve call counts.

**Fusing across sort or aggregate without checking semantics.** These operators may require global state or ordering. Pipeline only what can stream.

**Ignoring NULL and exception order.** Algebraic rewrites can break under three-valued logic or throwing functions.

**Benchmarking only small inputs.** Allocation and memory traffic may stay hidden. Use representative data and measure peak memory.

**Equating fewer operators with faster execution.** An oversized fused kernel can hurt parallelism and raise register pressure. Measure on the target runtime.

**Letting fusion break backpressure.** If producers outpace consumers, queues can grow unbounded. Keep bounded buffers and cancellation.

## 19. Fusion decision workflow

For each pair or group of stages, ask:

1. Is an intermediate structure allocated solely to transfer data between two steps?
2. Can stages process per record or per batch without needing the entire input?
3. Are there data dependencies across iterations or stages?
4. Are there side effects, exceptions, volatile functions, or ordering contracts?
5. Are NULL, overflow, precision, and collation preserved?
6. Is materialization needed for reuse, checkpoints, random access, or consistency?
7. Does fusion hurt parallelism or increase memory/register pressure?
8. Can equivalence be tested against a reference implementation?
9. Do benchmarks show measurable gains on realistic workloads?

If validity is unproven, keep the existing boundary. If valid but benefit is unclear, measure before enabling by default.

## 20. Checklist before enabling fusion in production

- The logical plan preserves the meaning of every transformation.
- Fusion occurs only between stages with compatible semantics.
- Side effects and function volatility are identified.
- NULL, exception, ordering, and numeric semantics are preserved.
- Required materialization boundaries remain intact.
- Buffers are bounded and backpressure is controlled.
- Memory spills and cleanup are verified.
- Parallelism and register pressure are measured.
- Fused and unfused implementations have differential tests.
- Property-based tests cover edge cases.
- Benchmarks use representative workloads and data.
- Explain/profiling surfaces the fused operator and its benefits.
- A toggle exists to disable fusion for investigation or rollback.

## 21. Self-check questions

1. What is an intermediate structure and when is it truly necessary?
2. How does fusion differ from common subexpression elimination?
3. Which dependencies and aliasing checks does loop fusion require?
4. Why can Java Stream avoid temporary collections between intermediate operations?
5. Which operations typically create materialization boundaries?
6. How do filter pushdown and operator fusion differ?
7. Why do NULL, exceptions, and volatile functions affect fusion validity?
8. When can loop fission outperform loop fusion?
9. Why do fused pipelines still need backpressure and memory budgets?
10. What do differential tests and benchmarks each verify?

Fusing transformation steps can reduce allocations, memory traffic, and coordination overhead, yet helps only when steps can combine without changing semantics. Keep the logical model clear so the optimizer recognizes fusion opportunities, let the physical engine select suitable execution boundaries, and rely on benchmarks and tests to prove gains. A strong engine does not remove every intermediate structure; it removes only those adding no value for semantics, consistency, reuse, or recovery.
