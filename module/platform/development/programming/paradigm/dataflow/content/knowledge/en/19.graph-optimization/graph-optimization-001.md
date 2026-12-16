# Semantics Preservation When Changing Graph Structure

## Lesson Objectives

In **Dataflow Programming**, a program is represented as a graph of operators and data edges. Graph optimization can fuse multiple operators, eliminate intermediate steps, reorder processing, split a node across multiple workers, or change how branches are wired. These changes can reduce function call counts, serialization passes, intermediate data volume, and latency.

However, a faster graph is not necessarily a correct graph. Two structures can only replace each other when they preserve the behavior that the application is allowed to observe. **Semantics-preserving graph rewrite** is the condition under which the runtime can alter the execution structure without altering results according to the pipeline's contract.

After this lesson, learners can:

- Describe graph semantics in terms of input/output, multiplicity, ordering, state, and side effects.
- Distinguish structural equivalence from observational behavioral equivalence.
- Apply rewrite transformations such as fusion, elimination, pushdown, reordering, and common-subexpression elimination.
- Determine safety conditions for pure operators, stateful operators, and operators with side effects.
- Identify risks related to concurrency, backpressure, cancellation, exceptions, and checkpoints.
- Write rewrite rules with explicit preconditions and postconditions.
- Verify an optimized graph using differential testing, property-based testing, and invariants.
- Evaluate performance gains alongside state, buffer, and network costs after a rewrite.

## 1. Graph Structure and Pipeline Semantics

A dataflow graph can be modeled as:

\[
G = (V, E)
\]

Where:

- V is the set of operators or actors.
- E is the set of data edges between operators.
- Each operator has an input contract, an output contract, and possibly state.
- Each edge can specify data types, ordering, capacity, partitioning, and backpressure mechanisms.

Example:

~~~mermaid
flowchart LR
    S["Source"] --> M["Map: normalize"]
    M --> F["Filter: valid"]
    F --> A["Aggregate"]
    A --> K["Sink"]
~~~

The runtime can transform the graph into another structure:

~~~mermaid
flowchart LR
    S["Source"] --> X["Fused normalize + filter"]
    X --> A["Aggregate"]
    A --> K["Sink"]
~~~

The number of nodes has changed, but the critical question is: given the same input and the same contract, does the new pipeline produce equivalent behavior?

### What Does Observable Behavior Include?

Depending on the application, the following components may belong to its semantics:

| Component | Question to preserve |
|---|---|
| Value | Does the output have the same content and data type? |
| Multiplicity | Does each record appear the exact same number of times? |
| Ordering | Which ordering is guaranteed by the contract? |
| Timing | Do windows, deadlines, watermarks, or event-time change? |
| Error | Which errors are emitted, on which records, and under what rules? |
| Side effect | Do database writes, message sends, or state updates occur the exact same number of times? |
| State | Is the state after each step equivalent? |
| Cancellation | Does downstream cancellation stop or complete upstream under the same contract? |
| Resource/flow control | Do buffers, demand, and backpressure still meet committed limits? |

Not every operational metric must remain identical. CPU time, function call count, or shuffle bytes are usually allowed to change because they are optimization targets. However, if latency or ordering is part of an SLA or business requirement, it becomes a constraint that must be verified.

### Observational Equivalence

Two graphs G1 and G2 are equivalent under a contract C if, for all valid inputs and all initial states permitted by the contract, their observable traces lie within the same set of accepted behaviors:

\[
Traces(G1, C) = Traces(G2, C)
\]

For graphs with concurrency or nondeterminism, two runs do not necessarily have the exact same interleaving. What must be preserved is the set of valid traces under the contract. If the contract only requires the final result, emission order may be free; if the contract requires per-key FIFO ordering, every rewrite must preserve that order.

### Example: Same Values, Different Semantics

Two pipelines can produce the same output list in a single run, yet behave differently when errors occur:

~~~text
Graph A:
  map -> filter -> sink

Graph B:
  fused map-filter -> sink
~~~

If `map` throws an exception on a record, Graph A may record the error at the `map` stage; Graph B may record it at the fused operator. If the contract observes stage/error metadata, the two graphs are not necessarily equivalent. If `map` has side effects, fusion can also change how many times the side effect executes when the runtime retries.

## 2. Foundational Conditions Before Rewriting

Before applying an optimization rule, operators must be described clearly enough:

- **Purity:** Does the operator modify external state or depend on mutable data?
- **Determinism:** Do the same input and state always produce the same output?
- **Totality:** Is the operator's result defined for every valid input, or can it throw?
- **Cardinality:** Does one input produce 0, 1, or multiple outputs?
- **Ordering:** Does the operator preserve input order?
- **Statefulness:** Does the operator retain state across multiple records or firings?
- **Effects:** Does the operator write, send, log, call an API, or emit business-significant metrics?
- **Time dependence:** Does the operator read a clock, timer, watermark, or deadline?
- **Concurrency contract:** Is the operator safe when invoked concurrently?

### Pure and Deterministic Operators

A pure operator depends only on its provided input and produces no observable side effects. If it is deterministic, the same input always yields the same output.

Suitable example:

~~~java
static int normalizePrice(int cents) {
    return Math.max(0, cents);
}
~~~

Impure example:

~~~java
static long nextSequence() {
    return globalCounter.incrementAndGet();
}
~~~

The result of the second function depends on external state and call count. Fusing, duplicating, or eliminating calls can alter the sequence.

### Total and Partial Functions

A total function has a defined result for every input in its domain. A partial function may fail or be undefined for some inputs.

~~~java
static int divide(int a, int b) {
    return a / b; // b = 0 causes ArithmeticException.
}
~~~

Reordering two computations can change which exception surfaces first. Eliminating a computation can remove an exception that would otherwise be observed. If error behavior belongs to the contract, apply a rewrite rule only when it preserves the conditions and order of error emission.

## 3. Fusion: Merging Consecutive Operators

**Operator fusion** combines multiple nodes into a single larger node to reduce intermediate data transfer overhead, allocation, scheduling, and serialization.

Example:

~~~mermaid
flowchart LR
    A["Source"] --> B["Map f"]
    B --> C["Filter p"]
    C --> D["Map g"]
    D --> E["Sink"]
~~~

After fusion:

~~~mermaid
flowchart LR
    A["Source"] --> F["Fused: map f + filter p + map g"]
    F --> E["Sink"]
~~~

In terms of values, the original pipeline:

\[
map(g) \circ filter(p) \circ map(f)
\]

can be executed in a single loop:

~~~text
for each input x:
  y = f(x)
  if p(y):
    emit g(y)
~~~

### When Is Fusion Safe?

Fusion is generally value-safe when:

- The fused operators have compatible semantics and do not require separate boundaries.
- The invocation order of `f`, `p`, and `g` is preserved.
- Operators have no stage-observable side effects, or side effects are preserved accurately.
- Exceptions, cancellation, and retries are handled under an equivalent contract.
- Fusion does not break ordering, state isolation, or resource ownership.

### Performance Benefits

- Reduces intermediate objects and allocations.
- Reduces enqueue/dequeue operations between stages.
- Reduces scheduling and context switching.
- Can eliminate serialization when previous nodes ran in separate processes.
- Increases opportunities for loop optimization and vectorization.

### What Can Fusion Change?

| Change | Risk |
|---|---|
| Removing queue between two nodes | Backpressure and buffering boundaries change |
| Merging two worker stages | Parallelism may decrease or increase depending on scheduler |
| Merging exception boundaries | Error stage and retry scope change |
| Sharing objects instead of serializing | Mutable objects may be modified unexpectedly |
| Merging lifecycles | Resource cleanup/cancellation occurs at a different time |
| Removing old node metrics | Dashboards or alerts relying on stage metrics change |

Fusion must preserve meaningful boundaries. Pure computation can be fused while keeping queues, transactions, or checkpoint barriers at necessary boundaries.

## 4. Elimination: Removing Unnecessary Operators

Graphs often contain identity nodes, redundant projections, or nodes that do not affect outputs. Removing them can reduce overhead.

### Identity Elimination

If an operator returns its exact input and has no side effects:

\[
map(identity)(x) = x
\]

then the identity node can be removed.

~~~mermaid
flowchart LR
    A["Source"] --> I["Identity"]
    I --> B["Next operator"]
~~~

becomes:

~~~mermaid
flowchart LR
    A["Source"] --> B["Next operator"]
~~~

Conditions: identity does not clone objects, does not validate, does not record contract-required metrics, does not change ownership, and does not introduce a synchronization boundary.

### Dead-Node Elimination

A node with no path to any observable output can be removed if it has no side effects that must be preserved:

~~~mermaid
flowchart TD
    S["Source"] --> A["Required transform"] --> O["Output"]
    S --> D["Unused branch"]
~~~

Branch D can only be removed if it does not write audit logs, update state, fire alerts, hold resources, or act as a contract-required subscriber.

### Projection Elimination

If a node selects columns that downstream does not use, unnecessary fields can be dropped earlier. However, keep:

- Fields used as join keys, partition keys, or state keys.
- Fields used for error reporting, auditing, or lineage.
- Fields needed for late corrections or replay.
- Fields required by the output contract.

### Common Subexpression Elimination

If two branches compute the same pure, deterministic expression over the same input, it can be computed once and shared:

~~~mermaid
flowchart TD
    S["Input"] --> F1["Compute f(x)"]
    S --> F2["Compute f(x)"]
    F1 --> A["Branch A"]
    F2 --> B["Branch B"]
~~~

becomes:

~~~mermaid
flowchart TD
    S["Input"] --> F["Compute f(x) once"]
    F --> A["Branch A"]
    F --> B["Branch B"]
~~~

Safety conditions:

- `f` is pure and deterministic.
- Both branches use the same input version and the same context.
- Sharing the output does not introduce out-of-contract mutable aliasing.
- Computing once does not alter error/retry semantics observed by the application.

Do not apply this to functions that read a clock, unseeded random generators, global counters, I/O, or functions depending on mutable state without dedicated semantics.

## 5. Reordering: Changing Operator Order

Reordering changes node execution order to reduce record counts, lower cost, or increase parallelism. This optimization offers major gains, but equivalent transformations must be proven.

### Combining Two Filters

For two pure, total, side-effect-free predicates:

\[
filter(p) \circ filter(q)
= filter(x \mapsto q(x) \land p(x))
\]

If `q` is cheaper and filters out more records, `q` can be evaluated first to reduce how often `p` runs.

However, if a predicate can throw or cause side effects, changing order can change which predicate runs and which error surfaces first. Short-circuiting can also alter call counts.

### Pushing Filter Past Map

Consider:

~~~text
map(f) -> filter(p)
~~~

A value-equivalent formulation is:

~~~text
filter(p composed with f) -> map(f)
~~~

That is, evaluate `p(f(x))` before emitting `f(x)`. However, this can compute `f` twice if the implementation does not retain the result. To preserve error semantics and avoid redundant computation, `f` must be pure, deterministic, and total, or the runtime must materialize `f(x)` once and reuse that value. If `f` has side effects, depends on a clock, or reads mutable state, do not apply this rule without a dedicated contract.

### Predicate Pushdown Past Projection

If a projection drops a column needed by a predicate, the predicate cannot be pushed below the projection unless that field is kept. For example:

~~~sql
SELECT customer_id
FROM orders
WHERE amount > 100;
~~~

Storage can filter by `amount` before emitting only `customer_id`. If projection drops `amount` before filtering, the condition no longer has enough data to evaluate.

### Join Reordering

For inner joins under compatible conditions, join order can be changed to process smaller or more selective relations first:

~~~text
(A JOIN B) JOIN C
~~~

becomes:

~~~text
A JOIN (B JOIN C)
~~~

Relation-wise, the two forms can be equivalent under the same semantics and join conditions. Execution-wise, intermediate cardinalities can differ dramatically.

Do not apply mechanically to outer joins, anti joins, limits, aggregations, or operators with side effects. For outer joins, changing order can alter how NULL-extended rows are produced and therefore change results.

## 6. Aggregate Rewrites and Associativity Laws

Local aggregation or tree aggregation can reduce data sent over the network:

~~~mermaid
flowchart TD
    A["Worker A partial sum"] --> R["Merge"]
    B["Worker B partial sum"] --> R
    C["Worker C partial sum"] --> R
    R --> O["Final sum"]
~~~

Aggregation can be distributed in a tree when state has a suitable merge operation.

### Associativity and Commutativity

To regroup operations while preserving results, we typically need:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

If element order is changed, we also need:

\[
a \oplus b = b \oplus a
\]

For example, non-overflowing integer addition satisfies these laws. However, floating-point numbers have rounding errors, so:

~~~text
(a + b) + c
~~~

can differ from:

~~~text
a + (b + c)
~~~

If bit-for-bit reproducibility is required, do not arbitrarily alter the reduction tree or floating-point addition order. If the contract permits error within a tolerance, define and test that tolerance.

### Average Requires Mergeable State

You cannot simply average partial averages when partitions have different record counts. Instead, pass the pair:

~~~text
(sum, count)
~~~

Merge:

~~~text
merged.sum = left.sum + right.sum
merged.count = left.count + right.count
average = merged.sum / merged.count
~~~

### Min/Max and Distinct

Min/max can merge by taking the min of partial mins under append-only data; if deletions occur, enough state is needed to find the next extremum. Distinct count cannot sum per-partition distinct counts if a value appears across multiple partitions; it requires union sets, reference counts, or sketches with matching semantics.

## 7. Fission and Parallelization

**Fission** splits an operator into multiple replicas to process partitions in parallel:

~~~mermaid
flowchart TD
    S["Input"] --> P["Partition"]
    P --> W1["Worker 1"]
    P --> W2["Worker 2"]
    P --> W3["Worker 3"]
    W1 --> M["Merge"]
    W2 --> M
    W3 --> M
    M --> O["Output"]
~~~

Fission can increase throughput when work is independent and resources suffice. However, examine:

- Does partitioning preserve key affinity?
- Must output preserve input order?
- Is state partitioned by key or shared?
- Can duplicates be emitted during retries or rebalancing?
- Does the merge step become a bottleneck?
- Does backpressure propagate back through each worker?

### Preserving Order After Parallelization

If each record has a sequence number, workers may finish out of order. When the contract requires output order, assign sequence numbers and use a reorder buffer:

~~~text
Input:       1, 2, 3, 4
Completion:  2, 1, 4, 3
Emit:        1, 2, 3, 4
~~~

A reorder buffer needs bounded capacity and a timeout/gap policy. If sequence 1 stalls, results 2..N may be held back, causing head-of-line blocking.

### Stateful Operators Cannot Be Replicated Arbitrarily

If an operator holds a global counter, splitting it into three replicas creates three independent counters. The result no longer equals a single counter.

Fission is safe when:

- State is partitioned by key and each key has a single owner.
- Or the computation has mergeable partial state.
- Or synchronization/transactions preserve state transitions.

## 8. How Graph Changes Affect Errors and Side Effects

A rewrite must inspect error paths, not just success paths.

### Exception Boundaries

Fusing multiple operators can change where exceptions are labeled, retry scopes, and dead-letter handling. For example, a failure in an enrich step might retry enrich alone; after fusion with persist, the runtime might retry the entire chain and repeat earlier steps.

### Side Effects and Exactly-Once Effects

Never eliminate or duplicate operators that write to a database, send email, publish messages, or update external state just because the new graph has fewer nodes.

If a side effect lives inside a fused node and the node retries, an idempotency key or transaction is required to prevent repeated effects. Exactly-once effects depend on the source, checkpoint, sink, and commit protocol; graph rewriting alone does not provide this guarantee.

### Cancellation and Resource Lifecycles

Fusion can alter when files close, connections release, upstreams cancel, or buffers flush. For resources with lifecycles, cleanup rules must be preserved across success, failure, and cancellation.

### Metrics, Tracing, and Auditing

Node elimination can drop metrics or trace spans that operations rely on. Instrumentation can be moved to the fused node, but meaningful metrics/audits must be preserved without double counting.

## 9. State, Feedback, Windows, and Checkpoints During Rewrites

Graphs with state or feedback require stricter conditions than pure graphs:

- Delay elements and initial tokens must preserve position and semantics.
- Window assigners, triggers, watermarks, and allowed lateness must not change unintentionally.
- State keys and partition mappings must remain compatible.
- Checkpoint barriers must cover the right state and in-flight records.
- State migration requires versions and mappings from old nodes to new nodes.
- Retries/replays must not apply state transitions twice.

### Example: Do Not Push Filter Past a Stateful Counter Arbitrarily

Two pipelines:

~~~text
A: filter(valid) -> count
B: count -> filter(valid)
~~~

These are not equivalent if `count` in B observes invalid records as well. B can only be equivalent if the filter after `count` is defined on a separate output and the counter is unaffected by invalid records. Filter placement determines which records affect state.

### Example: Changing Partition Keys

If a stateful operator partitions by `customerId` and a graph rewrite changes it to `orderId`, events for the same customer may route to different state instances. Accumulated per-customer results will be wrong without corresponding repartitioning and state migration.

### Checkpoint Compatibility

A checkpoint from the old graph may store state by old operator IDs, key groups, and schemas. After a rewrite:

- Keep stable operator identities if semantics and state layouts are compatible.
- Provide migration when state schemas or partitions change.
- Do not map old node state to a new node merely because names look similar.
- Test restoring from pre-rewrite checkpoints.
- Have a rollback path if restore or reconciliation fails.

## 10. Rewrite Rules Need Preconditions and Postconditions

Do not write an optimizer rule as just a replacement pattern. Each rule should declare:

1. Input graph pattern.
2. Preconditions on purity, determinism, types, ordering, state, and effects.
3. Replacement graph.
4. Postconditions on outputs, multiplicity, errors, and state.
5. Expected cost and optimization rationale.
6. Non-applicable cases.

### Example Fusion Rule

~~~text
Pattern:
  Map(f) -> Map(g)

Preconditions:
  f and g are pure, deterministic, and share the same type contract
  no observable stage boundary
  no state/side effects that must remain separate

Rewrite:
  Map(g compose f)

Postcondition:
  for every valid input x:
    new output = g(f(x))
  multiplicity and ordering are preserved
~~~

### Example Identity Elimination Rule

~~~text
Pattern:
  X -> Identity -> Y

Preconditions:
  Identity does not clone/mutate/validate
  creates no side effects, metrics, or synchronization contract

Rewrite:
  X -> Y

Postcondition:
  Y receives the exact same objects/values in the same order as before
~~~

### Example Local Aggregation Rule

~~~text
Pattern:
  Partitioned records -> Global aggregate

Preconditions:
  aggregate has valid partial state and merge function
  partition deltas are processed completely without duplicates
  numerical semantics are acceptable

Rewrite:
  Local aggregate -> Merge partial states

Postcondition:
  final result is equivalent to aggregating over the entire input
~~~

## 11. Verifying Graph Rewrites

Do not conclude a rewrite rule is correct from a single passing example. Verify across multiple levels.

### Differential Testing

Run the same inputs through both the original graph and the optimized graph, then compare:

- Output values and multiplicity.
- Ordering if guaranteed.
- Error classes/codes and associated records.
- Final state snapshots.
- Side-effect logs or sink state.
- Watermark/window outputs if present.

For nondeterministic graphs, compare according to contract: for example, result sets or per-key ordering rather than unguaranteed global ordering.

### Property-Based Testing

Generate diverse random inputs including:

- Normal, empty, null, and boundary-value records.
- Duplicates and deletes/retractions.
- Key skew and partition imbalance.
- Out-of-order events and late data.
- Exceptions at each operator.
- Cancellation and retries.

Check invariants rather than matching a single fixed output.

### Metamorphic Testing

If rules are expected to preserve semantics, apply rewrites repeatedly or in different orders and compare results:

~~~text
G
G1 = rewrite_fusion(G)
G2 = rewrite_identity(G1)
G3 = rewrite_reorder(G2)

assert equivalent(G, G1)
assert equivalent(G, G2)
assert equivalent(G, G3)
~~~

### Fault Injection Testing

Intentionally inject failures at:

- Before and after state updates.
- Before and after sink commits.
- Between two fused stages.
- During checkpointing or state migration.
- When queues are full or cancellation occurs.

The goal is to catch rewrites that alter retry scopes, duplicate side effects, or impair recoverability.

## 12. Java 17: Comparing Original and Fused Pipelines

The following example uses pure operations: doubling values, filtering values greater than 10, then adding 1. The optimized version executes the same logic in a single loop without stream stages or intermediate lists.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

public class GraphRewriteDemo {
    static List<Integer> original(List<Integer> input) {
        return input.stream()
            .map(value -> value * 2)
            .filter(value -> value > 10)
            .map(value -> value + 1)
            .toList();
    }

    static List<Integer> fused(List<Integer> input) {
        List<Integer> output = new ArrayList<>();
        for (int value : input) {
            int doubled = value * 2;
            if (doubled > 10) {
                output.add(doubled + 1);
            }
        }
        return List.copyOf(output);
    }

    public static void main(String[] args) {
        List<Integer> input = IntStream.rangeClosed(1, 20)
            .boxed()
            .toList();

        List<Integer> expected = original(input);
        List<Integer> actual = fused(input);

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Graph rewrite changed output: " + expected + " != " + actual
            );
        }

        System.out.println(actual);
    }
}
~~~

Result:

~~~text
[13, 15, 17, 19, 21, 23, 25, 27, 29, 31, 33, 35, 37, 39, 41]
~~~

### Why Is This Example Safe?

- Multiplication, comparison, and addition are deterministic for the input domain used.
- There are no side effects in `map`/`filter`.
- The loop preserves record order.
- Each input yields at most one output and the filter discards the exact same records as the original graph.
- There is no state or external I/O.

### When Is This Fusion No Longer Safe?

- If `map` sends requests or increments a global counter.
- If `filter` reads a clock or mutable configuration that changes between calls.
- If the runtime needs to retry the `map` stage independently, whereas the fused stage retries both.
- If the queue between `map` and `filter` is a contract-required backpressure boundary.
- If `map` can throw and stage/error metadata is an observable output.

## 13. Evaluating Benefits After a Rewrite

A valid rewrite still needs to prove its value. Measure before and after on the same workload:

| Metric | What to observe |
|---|---|
| Throughput | Did records/second increase? |
| End-to-end latency | How did p50, p95, p99 change? |
| CPU time | Did overhead decrease or compute increase? |
| Allocation/GC | Were intermediate objects reduced? |
| Queue depth | Did fusion remove buffers or create new queues? |
| Network/shuffle bytes | Did data transfer decrease? |
| Backpressure time | Are upstream/downstream bottlenecks shifting? |
| Error/retry rate | Did retry scope amplify failure impact? |
| State size/checkpoint time | Did state migration or checkpointing become costlier? |
| Partition skew | Did parallelism create load imbalance? |

### Local Optimization Can Slow Down the Overall System

Fusion can reduce overhead but can also collapse multiple stages onto a single worker, reducing parallelism. Fission can raise throughput of one stage while creating a shuffle/merge bottleneck. Pushdown can cut bytes read while increasing CPU on storage nodes. Every rewrite must be evaluated across the entire pipeline.

### Cost Model

You can estimate:

\[
Cost(G) =
Compute(G) + Network(G) + Queue(G)
 + State(G) + Recovery(G)
\]

A cost model does not need absolute precision. It helps the optimizer prune clearly unfavorable rewrites before benchmarking or running adaptive optimization.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing outputs only on success paths | Missing error/retry semantics changes | Verify errors, side effects, and recovery |
| Fusing operators with side effects | Changing execution count on retries | Keep boundaries or use idempotency/transactions |
| Eliminating nodes with audits/metrics | Losing operational or business data | Move instrumentation and preserve contracts |
| Reordering predicates that can throw | Exceptions occur in different order | Only reorder pure/total predicates or keep order |
| Pushing filter past stateful operator | Records affect state differently | Prove state transitions equivalent |
| Arbitrarily reordering outer joins | Changing NULL-extended rows | Apply dedicated conditional rules |
| Parallelizing stateful nodes without partitioning state | Races or lost updates | Keyed state, single owner, or mergeable state |
| Dropping sequence numbers during fission | Out-of-order output | Sequence numbers and bounded reorder buffer |
| Changing partition key without migrating state | State split or lost | Repartition, checkpoint, and migrate |
| Altering window/checkpoint boundaries | Late events or wrong restores | Preserve watermarks, triggers, and state mappings |
| Optimizing for local metrics | Bottleneck shifts to another stage | Measure end-to-end across the whole graph |
| Having no rollback | Faulty rewrite impacts production long-term | Graph versioning, canarying, and rollback plan |

## 15. Practice Exercises

### Exercise 1 — Verifying Fusion

Given graph `Map(f) -> Filter(p) -> Map(g)`. Write an equivalent fused loop. List the required conditions on purity, ordering, exceptions, and side effects.

### Exercise 2 — Predicate Reordering

Two predicates `p` and `q` each filter out 90% of records. `p` costs 10 microseconds/record, `q` costs 1 microsecond/record. If both are pure and total, which predicate should be evaluated first? What changes if `p` can throw?

### Exercise 3 — Common Subexpression

Two branches both call `calculateTax(order)`. When can it be computed once and shared? Analyze what happens if the function reads tax rates from mutable configuration or writes an audit log.

### Exercise 4 — Aggregate Parallelization

A stream is split into 4 partitions to compute an average. Why can you not take the arithmetic mean of the four partial averages if partition record counts differ? Design mergeable state.

### Exercise 5 — Fission and Ordering

Input sequence 1..6 is processed in parallel and finishes in order 2, 1, 4, 6, 3, 5. Design a way to preserve output order, bound the reorder buffer, and handle sequence 3 never completing.

### Exercise 6 — Rewriting Past Stateful Operators

Compare `filter(valid) -> count` with `count -> filter(valid)`. Provide an input where the two graphs produce different results and explain why a filter cannot be repositioned arbitrarily.

### Exercise 7 — Checkpoint Compatibility

A graph fuses two stateful operators into one new operator. Define the state mapping, operator identity, schema version, and how to test restoring from an old checkpoint.

### Exercise 8 — Differential Testing

Design tests comparing the original graph and the optimized graph under duplicates, deletes, exceptions, cancellation, late events, and retries. Specify what should be compared besides output values.

### Checklist Before Applying a Graph Rewrite

- Which observable contract elements cover value, multiplicity, ordering, error, and timing?
- Are operators pure, deterministic, total, and stateless?
- Does the rewrite alter invocation counts or operator call order?
- Can side effects be duplicated or dropped?
- Do queues, backpressure, cancellation, and resource boundaries change?
- Are state keys, feedback tokens, windows, and watermarks preserved properly?
- Does fission require sequence/reorder buffers or state partitioning?
- Do join/aggregate rewrites preserve bag semantics and multiplicity?
- Can old checkpoints restore or do they need migration/a new version?
- Have differential, property-based, and fault-injection tests fully compared behavior?
- Do benchmarks measure end-to-end latency, network, queues, state, and recovery?
- Are there canarying, graph versioning, and rollback if the rewrite violates the contract?

Semantics preservation is the prerequisite for graph optimization. Fusion, elimination, reordering, aggregation, and parallelization are only safe when preconditions on purity, state, ordering, errors, and side effects hold. Each rewrite rule should explicitly state its conditions and preserved behaviors, then be verified by comparing the original graph against the new graph on both success and failure paths. A good optimization reduces execution cost while keeping intact the contract that downstream consumers and users depend on.
