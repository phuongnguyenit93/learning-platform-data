# Inspecting Execution Plans and Identifying Unexpected Operations

Declarative programming lets you describe the desired result, condition, or state. The engine decides how to execute that specification. Consequently, when a query is slow, a Stream executes more times than expected, a solver searches for too long, or a controller repeatedly updates a resource, reading the source code alone is rarely enough to explain the behavior.

You need to observe all three layers:

1. **Specification:** what is the author requesting, and under what semantics?
2. **Plan:** which operators, algorithms, ordering, and resources does the engine intend to use?
3. **Execution:** what did the runtime actually read, compute, retry, write, or invoke?

An execution plan provides evidence of how the engine intends or decided to organize the work. Runtime metrics, logs, and traces show what actually happened. Comparing these two layers lets you spot unexpected operations such as full scans, join cardinality explosions, sorts spilling to disk, repeated function calls, Stream pipelines traversed multiple times, excessive solver backtracking, or controllers continuously reconciling the same resource.

This lesson explains how to read execution plans, combine plans with telemetry, and investigate discrepancies between specifications and runtime behavior. Examples span SQL, Java Streams, constraint solving, DSLs, and desired-state configuration.

## 1. Three Layers to Observe

Bugs are often hard to locate when declarative intent, engine plans, and runtime behavior are conflated.

~~~text
          DECLARATION
     What result is requested?
               |
               v
       LOGICAL / ABSTRACT PLAN
    Which operations express the intent?
               |
               v
        PHYSICAL EXECUTION PLAN
    Which algorithms and access paths?
               |
               v
          RUNTIME BEHAVIOR
   What was read, computed, retried, written?
               |
               v
       OBSERVABLE OUTCOME
       Result, latency, effects, errors
~~~

### 1.1. Specification

A specification can be:

- An SQL query.
- A Java Stream pipeline.
- A rule or constraint model.
- A DSL expression.
- A YAML manifest describing desired state.

At this layer, confirm whether the specification reflects business intent: are filter conditions missing, do joins duplicate rows, are nulls handled properly, is ordering required, or do policies inadvertently create dependency cycles?

### 1.2. Logical Plan

The logical plan expresses operations relatively independent of concrete algorithms:

- Relation scan.
- Filter.
- Project.
- Join.
- Aggregate.
- Sort.
- Limit.
- Map or reduce.
- Constraint propagation.
- Reconciliation.

Logical plans help verify that the engine understood the intent properly. If a predicate disappears while lowering a DSL into a plan, investigate the parser, resolver, or optimizer rewrites.

### 1.3. Physical Plan

The physical plan specifies how work is carried out:

- Sequential scan or index scan.
- Nested-loop, hash, or merge join.
- Sort or top-N.
- Hash aggregate or stream aggregate.
- Parallel workers.
- Buffering or materialization.
- Solver branching heuristics.
- Controller API calls and retry strategies.

Physical plans highlight choices that can consume excessive time, I/O, or memory.

### 1.4. Runtime Behavior

Runtime reveals what actually happened:

- How many rows or events were read.
- How many rows were discarded.
- How many times a function was called.
- Whether retries or duplicates occurred.
- How many bytes were written.
- Whether cache hits, spills, timeouts, or backpressure occurred.
- Whether a resource was updated repeatedly.

Plans and runtime telemetry should be read together. A reasonable-looking plan can still be slow due to data skew, lock contention, network latency, or external dependencies.

## 2. Start from Observable Questions

Do not start by editing the query or sprinkling logging everywhere. Identify the specific symptom first.

Examples:

- An endpoint returns correct results, but p95 latency spikes.
- A query reads millions of rows despite needing only a few dozen.
- A Stream calls an API multiple times even though the source has a single element.
- A solver finds valid solutions, but search time grows exponentially.
- A controller keeps writing the exact same configuration.
- One event triggers two notifications.
- A policy expression occasionally evaluates to UNKNOWN or raises a null error.
- A deployment creates extra resources outside the manifest.

Each symptom should be framed using measurable signals:

| Symptom | Signals to Collect |
|---|---|
| Slow query | Plan, actual rows, buffers, wait events, latency |
| Stream executes multiple times | Traversal count, callback count, source characteristics |
| Solver searches too long | Branches, conflicts, propagations, search depth |
| DSL function called repeatedly | Function invocation count, expression trace |
| Controller writes repeatedly | Reconcile count, diff, API write count |
| Event processed redundantly | Event ID, attempt, offset, inbox result |
| Wrong result | Input snapshot, plan version, decision trace |

Define the scope: a single request, tenant, partition, policy version, or the whole service. Clear scope prevents drawing conclusions from unrelated traffic.

## 3. SQL: Reading Execution Plans

SQL describes the desired output. The database optimizer transforms the query into a logical plan and then a physical plan.

Example:

~~~sql
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Intent:

- Select orders belonging to customer 42.
- Keep only PAID status.
- Return selected columns.
- Sort newest first.
- Limit to 20 rows.

One physical plan might use a composite index; another might scan the table, filter, and sort. Reading the SQL alone cannot tell you which one the engine chose.

### 3.1. EXPLAIN and EXPLAIN ANALYZE

EXPLAIN generally shows the planned strategy without running the full query. EXPLAIN ANALYZE executes the query and attaches runtime metrics on engines that support it.

PostgreSQL-style example:

~~~sql
EXPLAIN
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

To measure execution and buffer usage:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

Option names, formats, and effects vary across databases. EXPLAIN ANALYZE actually executes the statement. For DML, some engines perform real writes; measure only inside rolled-back transactions or safe environments once you understand the semantics.

### 3.2. Estimated Rows vs. Actual Rows

A plan node may report:

- Estimated rows: row count predicted by the optimizer.
- Actual rows: actual rows per execution loop.
- Loops: number of times the node was invoked.
- Rows removed by filter: count of discarded rows.
- Buffers: pages/cache blocks read or hit.
- Execution time: measured time for the node or subtree depending on engine conventions.

In PostgreSQL, the actual rows field in EXPLAIN ANALYZE usually represents the average rows per loop; to estimate total rows emitted by the node, account for loops as well. Formats and interpretations may differ in other engines.

Illustrative example:

~~~text
Index Scan on orders
  estimated rows: 25
  actual rows: 240000
  loops: 1
~~~

A wide discrepancy indicates optimizer misestimation. Possible reasons include stale statistics, data skew, column correlations, or parameter sensitivity.

A misestimate at an early node propagates upward, leading the optimizer to pick poor join algorithms, join orders, or memory grants.

### 3.3. Finding the First Node with a Large Discrepancy

Read the plan bottom-up from the leaf scans toward the root. Locate the first node where actual rows diverge sharply from estimates. That node is usually where misestimation originates, while parent nodes amplify it.

Do not look solely at total execution time. Check:

- Does any node read far too many rows?
- Is a filter applied after data has already passed through a join?
- Are sorts or hashes spilling to disk?
- Is a nested loop iterating hundreds of thousands of times?
- Does a scan fail to use an index?
- Do parallel workers suffer from skew where one worker does most of the work?

### 3.4. Plan Nodes and Costs

Cost in a plan is typically an internal comparison unit used by the optimizer, not milliseconds. Do not sum costs and treat them as elapsed time.

Actual times also require careful reading: some formats report inclusive subtree time, while others report per-worker or per-loop values. Read your engine's documentation and inspect the appropriate runtime fields.

## 4. Identifying Unexpected SQL Operations

### 4.1. Sequential Scans on Large Tables

A sequential scan is not always wrong. If a query needs most of the table, scanning sequentially can outperform index lookups. However, if a query needs only a few rows from a huge table, check:

- Can the predicate use an index?
- Is the column wrapped in a function?
- Is there an implicit cast?
- Do collations/operator classes match?
- Are statistics up to date?
- Is the query truly selective?

### 4.2. Nested Loops with Over-Invoked Inner Sides

Nested loops can be efficient when the outer input is small and the inner side has an indexed lookup. They become problematic if the outer input is large or the inner side is scanned repeatedly.

In the plan, inspect loops and actual rows on the inner node. An inner scan returning 100 rows across 500,000 loops can perform tens of millions of row checks.

### 4.3. Hash Join or Sort Spills

Hash joins and sorts require memory. When data exceeds the memory grant, the engine may spill to disk. Signals include:

- Hash batches greater than one.
- Sort method using external merge.
- Rising temp reads/writes.
- Execution time growing steeply with cardinality.

Raising memory arbitrarily can cause concurrent queries to exhaust RAM. First determine whether estimates are wrong, the query generates oversized intermediate results, or the memory budget is misconfigured.

### 4.4. Join Cardinality Explosions

If a key repeats on both sides, a join produces the Cartesian product of matches per key. For instance, if each customer has 20 orders and 10 tags, joining those two independent collections yields 200 rows per customer.

Verify uniqueness assumptions, join predicates, and real cardinalities. Sometimes a query needs EXISTS/semi-join instead of joining all rows.

### 4.5. Unexpected Sorts

ORDER BY, DISTINCT, GROUP BY, or merge joins can require sorting. Inspect sort nodes, input row counts, memory usage, and spills. If an index already provides the desired order, the optimizer may avoid sorting, though index maintenance overhead must also be weighed.

### 4.6. LIMIT Does Not Guarantee Reading Few Rows

LIMIT 20 only caps returned rows. If the engine must scan and sort millions of rows before picking the top 20, total work remains large.

Check whether the plan uses top-N, index order, or early termination. If filters are not pushed below sorts, investigate rewrites and indexes.

### 4.7. Repeatedly Evaluated Functions or Subqueries

An expression may be evaluated per row. Correlated subqueries or expensive scalar functions can be called repeatedly. Inspect plan nodes, loop counts, and function statistics if exposed by the engine.

Do not assume the optimizer always materializes or caches expression results. If a function has side effects, re-evaluating or eliminating it can even alter semantics; avoid side effects in predicates.

## 5. Comparing Plans Across Versions

Plan regressions occur when the same query or workload receives a different plan and performance degrades.

Possible causes:

- Data growth or distribution shifts.
- Updated statistics.
- Indexes added, dropped, or altered.
- Database upgrades.
- Changed optimizer settings.
- Different parameters.
- Schema or collation changes.
- Differences in concurrency and caching.

### 5.1. Capturing Baselines

For critical queries, record:

- Query fingerprint or normalized SQL.
- Schema/index version.
- Engine version.
- Parameter classes or representative values.
- Plan hash or normalized plan.
- Estimated/actual rows.
- Buffers, spills, loops.
- Latency percentiles.
- Timestamp and workload context.

Avoid storing sensitive literals or personal data inside plan artifacts.

### 5.2. Context-Aware Comparisons

Two different plans do not automatically indicate a regression. A new plan might be better suited for newer data. Comparisons require roughly matching parameter classes, data sizes, cache states, and concurrency.

### 5.3. Plan Diffs Should Focus on Operators

A useful plan diff highlights meaningful structural changes:

| Before | After | Investigation Question |
|---|---|---|
| Index scan | Sequential scan | Did selectivity or statistics change? |
| Nested loop | Hash join | Did cardinality estimates change? |
| No sort | External sort | Was index ordering lost or memory reduced? |
| 1 loop | 100k loops | Did correlated execution appear? |
| 200 rows | 2M rows | Did join/filter semantics change? |

Avoid raw text-only plan diffs, as costs, aliases, or formatting can change without impacting performance.

## 6. Java Streams: Observing Lazy Pipelines

A Java Stream is a declarative pipeline consisting of a source, intermediate operations, and a terminal operation. Intermediate operations like filter, map, and sorted are generally lazy; they do not run until a terminal operation runs.

~~~java
long count = orders.stream()
    .filter(order -> order.total().signum() > 0)
    .map(Order::customerId)
    .distinct()
    .count();
~~~

To measure how many checks a pipeline performs, you can instrument appropriate boundaries while being mindful of side effects.

### 6.1. peek Is Not an Audit Contract

peek is often used to observe elements passing through a pipeline:

~~~java
orders.stream()
    .peek(order -> log.debug("order={}", order.id()))
    .filter(this::eligible)
    .toList();
~~~

Do not treat peek as a business mechanism or mandatory audit hook. Some pipelines can optimize operations based on the terminal operation; never assume every intermediate callback runs for every element in all situations.

When reliable auditing is required, log at business boundaries with clear semantics rather than relying on an intermediate callback.

### 6.2. Counting Callbacks in Tests

Counters in tests can measure predicate invocation counts:

~~~java
AtomicInteger calls = new AtomicInteger();

long count = values.stream()
    .filter(value -> {
        calls.incrementAndGet();
        return value > 10;
    })
    .count();
~~~

This is a controlled testing or diagnostic technique. The counter is mutable state and must not become a business side effect inside parallel streams.

### 6.3. Terminal Operations Drive Execution

Terminal operations like count, collect, reduce, forEach, findFirst, and anyMatch trigger pipeline execution. Two terminal operations cannot treat the same Stream object as two independent reads; Streams are generally one-shot.

If two outputs are needed, construct a fresh Stream from a re-traversable source or explicitly materialize the data.

### 6.4. Short-Circuiting and Processed Element Counts

anyMatch, allMatch, noneMatch, findFirst, and limit can stop early. Predicates might not be invoked for every element.

Do not write tests asserting that callback counts equal source size when the terminal operation permits short-circuiting.

### 6.5. Parallel Streams Alter Observed Ordering

Parallel streams can execute callbacks concurrently. Logs may appear out of encounter order; mutable shared state can race; forEach does not guarantee order like forEachOrdered.

When ordering or side effects matter, choose appropriate collectors/operations or process sequentially. Parallelism does not inherently reduce the volume of data traversed.

Stream behavioral parameters should be stateless and non-interfering: do not modify the source during traversal and do not depend on shared mutable state. Violating these rules can make results or ordering depend on how the runtime splits work.

### 6.6. Stream Pipelines Traversed Multiple Times

If the source is a collection and code calls stream() repeatedly, each pipeline traverses the collection again. If the source is an I/O stream or single-pass iterator, reopening it may be invalid or trigger extra side effects.

Count source creations, terminal operations, and supplier invocations to detect unexpected traversals.

## 7. Constraint Solvers: Inspecting Search, Propagation, and Failure Reasons

A constraint model defines variables, domains, and conditions. The solver uses propagation, branching, backtracking, learning, or optimization search to find solutions.

Even a short model can produce a huge search tree. To debug it, inspect solver traces or statistics rather than reading the constraint list alone.

Useful signals:

- Variable counts and domain sizes.
- Constraint counts by type.
- Propagation counts.
- Branch/decision counts.
- Conflict or backtrack counts.
- Search depth.
- Solutions found.
- Bounds and incumbents in optimization.
- Time spent per phase.
- High-impact constraints or variables.

### 7.1. Branching Explosions

If the solver explores too many combinations, check:

- Do variables have unnecessarily wide domains?
- Were critical constraints actually added to the model?
- Do symmetric variables create equivalent solutions?
- Is the variable ordering heuristic appropriate?
- Is constraint propagation strong enough?
- Can the problem be decomposed into independent subproblems?

### 7.2. Constraints Not Applied

A common bug is constructing a constraint without adding it to the model or attaching it to the wrong scope. When outputs violate rules, inspect the compiled model and constraint count rather than only the source builder.

### 7.3. Unsat Cores and Conflict Explanations

Some solvers provide an unsat core or the set of constraints involved in a contradiction. This is valuable evidence, though not always the minimal conflicting set.

Tag each constraint with an ID and declaration origin so you can identify which policy, file, or line produced it.

### 7.4. Solver Traces Can Grow Very Large

Do not enable full traces in production without sampling or caps. Collect aggregate counters first, then enable detailed tracing for a targeted model or request.

### 7.5. First Solution vs. Optimal Solution

A solver can find a feasible solution quickly yet spend a long time proving optimality. Distinguish:

- Time to first feasible solution.
- Time to prove optimality.
- Best objective so far.
- Lower/upper bounds.
- Remaining gap.
- Stop reason: optimal, feasible, timeout, cancelled, or infeasible.

Do not interpret timeout as infeasible.

## 8. DSLs: Tracing from Source to AST and Execution Plan

A DSL can compile through multiple layers:

~~~text
DSL source
    |
Lexer / Parser
    |
AST
    |
Name resolution / Type checking
    |
Logical plan
    |
Optimizer rewrites
    |
Physical plan
    |
Evaluator / Runtime
~~~

When results are wrong or unexpected operations appear, identify which layer introduced the issue.

### 8.1. Parse Trees and ASTs

If the source:

~~~text
order.total > 100 and order.status == "PAID"
~~~

parses into a tree with unintended precedence, the bug lies prior to execution. Use an AST pretty-printer to inspect the parsed structure.

### 8.2. Resolved Symbols and Types

A name can accidentally resolve to a same-named field in another scope. Print symbol IDs, source spans, and inferred types to verify the compiler chose the intended binding.

### 8.3. Logical Plans Before and After Rewrites

Capture or print the logical plan before optimization and after each rewrite group. If a filter vanishes or a join predicate shifts, you can isolate the rewrite responsible.

### 8.4. Physical Plans and Operator Metrics

For each operator, collect:

- Input rows.
- Output rows.
- Invocation count.
- Processing time.
- Queue/wait time.
- Memory usage.
- Spill bytes.
- Retry count.
- Error count.
- Cancellation status.

Metrics must use low-cardinality labels; never use user IDs, order IDs, or raw expressions as metric labels.

### 8.5. Source Mapping

Each AST node and plan operator should preserve a source span or mapping back to the source declaration. When runtime reports a costly operator, users can trace back to the DSL expression that generated it.

### 8.6. Function Call Traces

The function registry can record function ID, version, invocation count, duration, and error class. Do not log raw arguments if they may contain PII or secrets.

If a function is marked pure, the engine may cache or reorder calls per contract. Traces should distinguish cache hits, actual invocations, and retries.

## 9. Desired State: Observing Reconciliation and Drift

In a desired-state system, the user declares a target state. The controller continuously observes actual state and takes actions to drive the system closer to desired state.

~~~text
Desired state
      |
      v
Compare with actual state
      |
      v
Compute diff
      |
      v
Plan actions
      |
      v
Apply changes
      |
      v
Observe actual state again
      |
      +----> Reconcile until converged
~~~

A controller can generate unexpected actions if diff logic is flawed, defaulting differs, or actual state mutates continuously.

### 9.1. Desired State vs. Actual State

When seeing a resource updated repeatedly, compare:

- Desired spec after defaulting/admission.
- Actual object read from the API.
- Status written by the controller.
- Fields managed by other controllers.
- Resource version or generation.
- Owner references and managed fields, if available.

If a controller compares volatile fields like timestamps or fields updated by another system, the diff never clears and triggers a reconcile loop.

### 9.2. Reconciliation Loops

Multiple reconciliations are not necessarily a bug; controllers are typically designed to retry and converge. The issue arises when the exact same diff never disappears or when an action causes changes that re-trigger the controller endlessly.

Track:

- Reconcile count per resource.
- Last successful reconcile.
- Retry/backoff.
- Error class.
- Diff size.
- API write count.
- Observed generation vs. current generation.
- Condition transitions.
- Queue depth.

### 9.3. Distinguishing Legitimate Retries from Infinite Loops

Retries due to temporary API unavailability can be valid. Repeated reconciliation because the controller writes an unstable field and then diffs against that same field is likely a bug.

Use diff explanations to show precisely which field causes the resource to be seen as out of sync with desired state.

### 9.4. Avoid Overwriting Unowned Fields

When multiple controllers or operators manage the same object, define field ownership. A controller must not overwrite fields owned by users or other controllers unless permitted by contract.

### 9.5. Idempotent Reconciliation

Reconciliation actions should be safe to rerun. Instead of creating a new resource every time, the controller should identify resources by stable identity and patch only differences. External effects such as sending notifications still require separate deduplication.

## 10. Observability: Logs, Metrics, and Traces

The three telemetry pillars reinforce one another:

| Signal | Question Answered | Example |
|---|---|---|
| Logs | What happened? | Query timeout, retry, type error |
| Metrics | How much happened and how is it trending? | p95 latency, rows scanned, retry count |
| Traces | Which components did a request pass through? | API → query → broker → consumer → DB |

### 10.1. Structured Logs

Structured logs enable filtering and aggregation:

~~~json
{
  "timestamp": "2026-12-09T10:15:30Z",
  "level": "WARN",
  "service": "order-query",
  "operation": "loadRecentOrders",
  "trace_id": "trace-abc",
  "plan_hash": "plan-42",
  "duration_ms": 840,
  "rows_read": 250000,
  "rows_returned": 20,
  "reason": "high_scan_volume"
}
~~~

This example illustrates a schema, not a mandatory format. Never log raw SQL parameters, access tokens, or customer data unnecessarily.

### 10.2. Metrics

Useful metrics:

- Request rate.
- Error rate.
- Latency p50/p95/p99.
- Rows read/returned.
- Cache hits/misses.
- Buffer reads.
- Sort/hash spills.
- Stream records in/out.
- Consumer lag.
- Retry counts.
- Checkpoint duration/failures.
- Solver branches/conflicts.
- Reconcile counts.
- External API call counts.

Pick metrics based on the diagnostic question. Avoid creating metrics keyed by every unique ID, as high cardinality overwhelms monitoring infrastructure.

### 10.3. Distributed Tracing

A trace can connect spans:

~~~text
HTTP request
  |
  +-- Build query
  |
  +-- Database execution
  |
  +-- Publish event
        |
        +-- Consume event
              |
              +-- Update projection
              |
              +-- Call external API
~~~

Traces reveal whether time is spent in the database, queue wait, consumer processing, or external services.

Not every traced message links automatically. Propagate trace context through headers or metadata and preserve correlation IDs across retries.

### 10.4. Sampling

Full tracing of every request can be expensive. You can use head sampling, tail sampling, or conditional sampling triggered by errors or high latency.

Ensure critical traces are not lost due to overly aggressive early sampling. In some systems, tail sampling retains slow or failing traces after observing the full set of spans.

### 10.5. Correlation IDs and Identity

One request can emit many events and undergo retries. Distinguish:

- Trace ID: a single execution/request trace.
- Correlation ID: groups activities belonging to one business flow.
- Event ID: identifies a logical event.
- Attempt ID: a single retry attempt.
- Aggregate ID/version: entity and change sequence.
- Plan/policy version: version of the executed specification.

Do not overload a single ID for every purpose. Trace IDs can change across retries, whereas event IDs must remain stable for deduplication.

## 11. Combining Plans and Telemetry to Spot Unexpected Behavior

A practical workflow:

1. Identify the problematic request or workload.
2. Collect source/policy versions and safe input context.
3. Capture the logical plan and physical plan.
4. Collect actual metrics and traces.
5. Compare estimates against actuals.
6. Find the first operator with a discrepancy.
7. Identify generated side effects or I/O.
8. Inspect retries, concurrency, and state.
9. Create a minimal reproduction.
10. Change one assumption or setting in a controlled way.
11. Re-measure and verify semantics remained intact.

### 11.1. Example: Query Returns 20 Rows After Reading 250,000 Rows

The plan may show an index scan on customer_id while the status filter is applied after reading many rows. Inspect composite indexes, selectivity, statistics, and projections.

Do not look solely at the 20 returned rows. Low rows returned does not imply low rows examined.

### 11.2. Example: Stream Callback Runs Multiple Times

Check:

- How many terminal operations exist?
- Is the source recreated?
- Is a stream collected and then streamed again?
- Is a parallel stream involved?
- Are retries happening at the layer invoking the pipeline?
- Is the callback inside a short-circuiting operation?

Use counters in tests to verify invocation counts. Do not rely on production side-effect logs as absolute proof.

### 11.3. Example: Controller Updates a Resource Continuously

Compare the desired/actual diff on each reconcile. If only a timestamp or a field mutated by an admission webhook differs, fix ownership/normalization or compare semantic fields. Do not add sleeps to hide a loop.

### 11.4. Example: Solver Is Slow Yet Finds Solutions

Check time to first solution and time to optimality. If the solver finds a feasible solution quickly and spends most of its time proving optimality, adjust stopping criteria or objective bounds if business rules permit.

## 12. Analyzing Unexpected Side Effects

A declarative specification often focuses the reader on the final output. Yet the engine or functions can produce observable side effects.

Common side effects:

- Reading databases or files.
- Calling networks/APIs.
- Writing logs/audits.
- Sending notifications.
- Updating caches.
- Writing resources.
- Committing offsets.
- Creating transactions.
- Retrying requests.
- Triggering other controllers.

### 12.1. Separating Evaluation from Execution Actions

An expression such as:

~~~text
customer.isEligible and order.total > threshold
~~~

should return a value. It must not silently charge a card or send an email.

Actions belong in workflow/command steps with explicit contracts for retries, timeouts, idempotency, and authorization.

### 12.2. Function Purity

A pure function produces identical output for identical input and creates no side effects. If a function reads a clock, random generator, environment, or remote state, its output depends on external context.

Mislabeled purity can cause the optimizer to cache, drop, or reorder the function and alter behavior.

### 12.3. Counting Effects at the Right Boundary

To count API calls or database writes, instrument at the adapter/client boundary. Do not merely count how many times the evaluator encounters a CallExpr, because caches, retries, or wrappers can make external call counts differ from logical evaluation counts.

### 12.4. Retries Need Attempt Identity

Log the logical operation ID alongside the attempt number. When investigating duplicates, determine whether:

- The same event was redelivered.
- The client retried after a timeout.
- The broker performed redelivery.
- The runtime replayed from a checkpoint.
- The controller retried reconciliation.
- The user submitted the request twice.

Each cause calls for a different fix.

## 13. Reproducibility and Snapshots When Debugging

Declarative results can depend on input data, schemas, reference data, clocks, locales, optimizer versions, or runtime settings.

To reproduce a bug, save sufficient context:

- Source or policy version.
- Schema/type version.
- Engine/compiler version.
- Input snapshot or dataset fixture.
- Function registry version.
- Timezone and evaluation time.
- Runtime configuration.
- Plan hash.
- Relevant feature flags.
- Seed if randomized heuristics are used.

You do not need to save full production data. You can build a redacted fixture that preserves distributions, nullability, cardinality, and relationships needed for reproduction.

### 13.1. Deterministic Replay

Replay reproduces results only when semantics-affecting dependencies are fixed. If a function reads live pricing tables or current time, the same event may yield a different result.

Pass time and reference data in a versioned context, or save the required snapshots.

### 13.2. Plan Reproducibility

An optimizer can pick different plans when statistics, parameters, or versions change. For comparisons, record both the plan and environment. Do not permanently pin a plan based on one short benchmark if data and workloads evolve.

### 13.3. Redaction and Privacy

Input snapshots and traces can hold PII, tokens, or business secrets. You must:

- Mask sensitive fields.
- Restrict access permissions.
- Enforce retention limits.
- Audit access to diagnostic artifacts.
- Avoid logging credentials or full payloads indiscriminately.
- Use synthetic fixtures when possible.

## 14. Debugging DSLs and Compiler Pipelines

When a DSL produces wrong results, break errors down by stage.

| Stage | Question | Artifacts to Inspect |
|---|---|---|
| Parse | How was source interpreted structurally? | Tokens, AST |
| Resolve | Which symbols were names bound to? | Symbol table |
| Type check | Which types were inferred? | Typed AST, diagnostics |
| Lowering | Which logical operators was the DSL lowered to? | Logical plan |
| Optimization | Which rewrites occurred? | Plans before/after |
| Physical planning | Which algorithms were chosen? | Physical plan |
| Runtime | How much work did operators perform? | Metrics, traces |
| Sink/effect | How many writes/calls occurred? | Adapter logs, idempotency store |

### 14.1. AST Diff

If the same source produces different ASTs across two compiler versions, inspect grammar, precedence, reserved words, and parser settings.

### 14.2. Typed AST

If identically named fields resolve incorrectly, check scopes, namespaces, schema versions, and symbol bindings. Diagnostics should report source spans and inferred types.

### 14.3. Plan Rewrite Traces

Each rewrite can log its rule ID, input plan hash, and output plan hash. When a plan is wrong, disable individual rules in a test environment to pinpoint the faulty transformation.

Do not turn on verbose optimizer tracing across all of production if it emits excessive volume or exposes queries.

### 14.4. Differential Execution

If you have both a reference interpreter and an optimized engine, run the same AST/context through both and compare values, errors, and effect traces semantically. This reveals optimizer passes that alter results.

## 15. Observability for Stream Runtimes

Stream processing requires monitoring throughput, lag, state, and recovery.

Useful metrics:

- Records in/out per operator.
- Consumer lag.
- Watermark lag.
- Event-time latency.
- Processing-time latency.
- Backpressure duration.
- Checkpoint duration and failures.
- State size.
- RocksDB/local state reads/writes if applicable.
- Restart/recovery count.
- Retry/DLQ count.
- Duplicate event count.
- Sink commit latency.

### 15.1. Backpressure

If a downstream operator or sink slows down, upstream stages experience backpressure. Overall throughput drops even though the source still has data.

Identify the bottleneck operator via per-operator metrics and traces. Causes can include sink I/O, serialization, hot keys, state access, or external API rate limits.

### 15.2. Hot Keys and Partition Skew

A high-volume key can concentrate onto a single partition or worker. Cluster-wide CPU may appear low while one worker nears 100%.

Monitor records per partition, bytes, state size, and processing latency. Consider key design, salting, or two-stage aggregation where semantics allow.

### 15.3. Slow Checkpoints

Checkpoint duration can grow due to large state, slow storage, barrier alignment, or backpressure. Distinguish checkpoint timeouts from processing errors; increasing intervals does not solve every cause.

### 15.4. Stalled Watermarks

An idle partition with no new events or skewed event timestamps can stall watermark progression. Windows fail to close and state keeps growing.

Monitor watermarks per source/partition and verify idle partition policies, timestamp extraction, and clock skew.

## 16. Observing Optimizer Effects Without Breaking Semantics

To understand the optimizer, compare plans or run queries on controlled fixtures.

You can observe:

- Filter pushdown.
- Projection pruning.
- Join reordering.
- Constant folding.
- Common subexpression elimination.
- Index selection.
- Parallelism.
- Materialization.
- Cache hits.

Never inject side effects into expressions just to check whether the optimizer invokes them. A side-effecting expression invalidates equivalence for transformations.

Use explain outputs, operator metrics, function invocation counters in tests, or boundary trace instrumentation.

### 16.1. Disabling the Optimizer to Investigate

Some engines let you disable a group of rewrites or run a reference interpreter. Use this in test environments to isolate issues. Do not treat unoptimized plans as the right production baseline; the goal is to verify semantics.

### 16.2. Optimizer Traces Can Expose Data

Query text, literals, schemas, and policies can be sensitive. Protect plan artifacts as operational data; do not paste them wholesale into public issues.

## 17. Case Study: Dashboard Query Suddenly Turns Slow

Suppose a dashboard shows a customer's 20 most recent orders. After a deploy, p95 latency jumps from 120 ms to 2.4 seconds.

### 17.1. Observing Symptoms

Metrics show:

- Request rate is nearly unchanged.
- Rows returned remains around 20.
- Rows read increased sharply.
- Buffer reads increased.
- Database CPU increased.
- Zero application errors.

### 17.2. Comparing Plans

Plan before deploy:

~~~text
Limit
  Index Scan using customer_status_created_idx
    Index condition: customer_id = ?
    Filter: status = 'PAID'
~~~

Plan after deploy:

~~~text
Limit
  Sort
    Bitmap Heap Scan
      Bitmap Index Scan
        Index condition: customer_id = ?
      Filter: status = 'PAID'
~~~

The new plan reads many rows and sorts them before returning 20 rows.

### 17.3. Investigating the Cause

Inspection shows that the status distribution shifted and statistics did not capture the correlation between customer_id and status. The optimizer overestimated matching rows and switched to a different access path.

### 17.4. Verification

- Refresh statistics in a test environment.
- Rerun EXPLAIN ANALYZE with representative parameters.
- Compare estimated/actual rows.
- Measure p95 latency and buffer reads.
- Check write overhead if adding a composite index.

### 17.5. Conclusion

Do not jump to conclusions merely because a plan changed. Verify that the new plan is the culprit via actual metrics and benchmarks. If adding an index, evaluate storage and write throughput impact as well.

## 18. Case Study: DSL Triggers Unexpected API Calls

Policy:

~~~text
allow when
    customer.active
    and riskService.score(customer.id) < 30
~~~

The author expects riskService to be called only when customer.active is true.

### 18.1. Checking Semantics

If AND short-circuits left-to-right, the right-hand side is not evaluated when customer.active is false. However, if the optimizer reorders predicates or the evaluator uses eager evaluation, call counts can differ.

### 18.2. Observing the Function Registry

Count:

- Logical expression evaluations.
- Cache hits.
- Actual riskService invocations.
- Retries.
- Timeouts.
- Calls per policy version.

If the function is marked pure yet actually calls a rate-limited or audited remote API, the purity contract is wrong.

### 18.3. Fixing the Design

Separate remote lookups into a snapshot-fetching step with explicit timeouts and caching policies. The DSL reads riskScore from context only. If an external capability must be invoked directly, mark its effect, forbid optimizer reordering, and define retry/idempotency rules.

### 18.4. Testing

Test active true/false cases, timeouts, cache hits, retries, and errors. Assert external call counts match the contract, not only the Boolean result.

## 19. Case Study: Desired-State Controller Fails to Converge

The manifest requests replicas = 3, yet the controller keeps updating the deployment.

### 19.1. Comparing Diffs

On every reconciliation, desired and actual differ only on annotation field lastCheckedAt. The controller writes a fresh timestamp, and the next reconciliation sees a difference again.

### 19.2. Determining Field Ownership

If the timestamp is status/observation metadata, exclude it from spec equality comparisons. If a field is owned by a webhook or another controller, respect that ownership.

### 19.3. Observing the Loop

Metrics show high reconcile counts and high API writes while generation remains unchanged. Logs repeat the same diff path.

### 19.4. Fixing and Verifying

Normalize comparisons to ignore volatile fields or move metadata into status properly. After fixing, verify:

- Reconcile count drops.
- API write count drops.
- Desired/actual spec converges.
- The controller still detects real drift.
- Retries on API errors still function.

## 20. Checklist for Investigating Unexpected Operations

- [ ] Define the symptom using a concrete metric or output.
- [ ] Record source, schema, policy, and engine versions.
- [ ] Capture the logical plan and physical plan.
- [ ] Collect actual rows, loops, bytes, duration, and errors.
- [ ] Find the first node with an estimate/actual discrepancy.
- [ ] Check for full scans, repeated lookups, join explosions, and sort/hash spills.
- [ ] Check Stream terminal operations, lazy evaluation, and traversal counts.
- [ ] Check solver branches, conflicts, propagation, and stop reasons.
- [ ] Check DSL AST, symbol bindings, rewrite traces, and function calls.
- [ ] Check desired/actual diffs, field ownership, and reconcile loops.
- [ ] Correlate logs, metrics, and traces with appropriate IDs.
- [ ] Separate logical retries from actual external invocations.
- [ ] Check side effects, transactions, and idempotency.
- [ ] Build a reproduction with a redacted input snapshot.
- [ ] Re-measure after changes on a representative workload.
- [ ] Verify outputs and observable effects still preserve semantics.

## 21. Repeatable Debugging Process

1. **Describe the unexpected behavior.** State expected behavior and observed behavior.
2. **Narrow the scope.** One query, policy, partition, request, or resource.
3. **Collect versions.** Source, schema, engine, config, and plan version.
4. **Inspect the specification.** Predicates, nulls, ordering, cardinality, and side effects.
5. **Inspect the logical plan.** Confirm the engine understood the request accurately.
6. **Inspect the physical plan.** Identify costly access paths and algorithms.
7. **Cross-check telemetry.** Rows, calls, retries, latency, memory, I/O.
8. **Trace to the origin.** Source span, operator ID, trace span, or resource diff.
9. **Create a reproduction fixture.** Preserve key distributions and data relationships.
10. **Change one factor.** A single index, rewrite, config, or heuristic.
11. **Re-measure.** Same workload and representative parameters.
12. **Verify semantics.** Outputs, errors, ordering, and side effects.
13. **Record a baseline.** Store relevant plans/metrics to catch regressions.

## 22. Key Takeaways

A declarative specification tells the engine what result to achieve. The logical plan shows how operations are structured; the physical plan shows which algorithms and access paths the engine selected; runtime telemetry shows how data and side effects actually flowed through the system.

To detect unexpected operations, combine execution plans with actual metrics, logs, and traces. SQL requires actual rows, loops, buffers, and spills; Java Streams require understanding laziness/short-circuiting and traversal counts; solvers require search statistics and conflict explanations; DSLs require tracing from source through AST and rewrites to operators; desired-state controllers require diffs, ownership, and reconciliation metrics.

**Never infer runtime behavior from source code or estimated plans alone.** Measure at execution boundaries, trace operators back to the original specification, retain sufficient context to reproduce, and verify that every change preserves semantics along with permitted side effects.
