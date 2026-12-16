# Observing Intermediate Values Without Accidentally Re-Triggering Computations

In declarative systems, an expression or pipeline may be constructed upfront and evaluated only on demand. A query builder may merely construct a logical plan; a Java Stream usually defers traversing data until a terminal operation; a reactive publisher may start work upon subscription; a workflow engine may execute a node only when dependencies are ready. Consequently, "peeking at a value" is not always as simple as reading an already populated variable.

If a debugger, logger, or observation tool re-invokes an expression just to display its value, the system may execute a query a second time, call a remote service again, consume a stream again, or repeat side effects. The observed result is then both wasteful and potentially different from the first evaluation because data, time, random state, or external state has changed.

The core principle is to distinguish the **specification**, the **in-progress execution**, and the **already computed value**. To observe safely, inspect the specification structure or capture values during the original evaluation itself; if you need to inspect them again later, use a snapshot or materialized result with an explicit lifecycle. Only replay when you intentionally request a re-run and accept the semantics of a new execution.

## 1. Why Can Observation Cause a Program to Run Again?

Consider a DSL:

```java
QuerySpec spec = query("orders")
    .where(eq(column("status"), value("PAID")))
    .select("order_id", "total");
```

`spec` may simply be data describing a query. However, if a debugger evaluates `spec.execute()` to preview results, the inspection action itself performs I/O. If the user clicks refresh in the debug pane, the query may run yet again.

Common scenarios:

- A logger invokes `supplier.get()` to print a lazy value.
- A debugger evaluates a watch expression that invokes a method.
- A `Stream` is consumed by a terminal operation, and the user calls a terminal operation again.
- A cold reactive publisher is subscribed to again and re-runs its source.
- A query object has `collect()` called twice, generating two data reads.
- A lazy-loading getter opens a database query when a debugger expands the object.
- `toString()` iterates a collection, loads data, or calls a remote API.
- A metrics callback reads state via an accessor that has side effects.

Observation can thus alter execution time, invocation counts, I/O volume, and even the very result you are trying to investigate.

## 2. Three Objects to Distinguish: Specification, Execution, and Value

| Object | Meaning | Common Safe Observation Method |
|---|---|---|
| Specification | Intent/structure to be executed | Print AST, logical plan, query text, or metadata |
| Execution | A specific run | Trace/span, execution ID, operator metrics, lifecycle events |
| Materialized value | A value already computed and stored | Read an existing snapshot/result buffer |

One specification can be executed many times. Each execution has an execution ID and may read a different data snapshot. One execution may emit many intermediate values. If you only store the specification without storing results, you cannot assume that "viewing the result" is a pure operation.

### 2.1. Do Not Confuse Inspect with Evaluate

`toString(spec)` should present existing structure. `evaluate(spec)` or `execute(spec)` may perform work. API naming, documentation, and debugger integrations must keep these two actions distinct.

### 2.2. Identifying a Specific Execution

Attaching an execution ID or run ID to every event reveals whether two logs belong to the same run or two separate replays. A specification hash alone cannot identify an execution, because the same specification can run repeatedly with different parameters, snapshots, or contexts.

## 3. Lazy and Deferred Evaluation Change What "Inspecting a Value" Means

Lazy evaluation defers computation until the value is requested. Deferred execution postpones all or part of the work until a boundary such as `execute`, `collect`, `subscribe`, or `commit`.

Java Stream example:

```java
Stream<Order> paid = orders.stream()
    .filter(Order::isPaid)
    .map(this::enrich);
```

Here `filter` and `map` have not traversed any data yet. Calling `count()`, `toList()`, or another terminal operation consumes the pipeline.

If a debugger evaluates `paid.toList()` to display its contents, it consumes the stream. Calling `paid.toList()` afterward is not "re-reading a variable"; a consumed stream cannot be reused and usually throws `IllegalStateException`.

### 3.1. Cold vs. Hot Sources

A cold publisher typically starts a fresh execution for each subscriber. Subscribing a second time may re-read files, re-run queries, or call APIs again. A hot publisher can share one active source across multiple subscribers; a new subscriber may receive only data emitted after it joined.

Therefore, attaching an extra subscriber for debugging is not neutral. It can trigger a new execution, add load, or alter how backpressure propagates to the source.

### 3.2. A Value May Not Exist Yet

With deferred computation, before execution only the expression or plan exists—there is no "intermediate value" yet to read. Debuggers should display `not evaluated`, `pending`, or an equivalent status instead of automatically triggering evaluation to materialize a value.

## 4. Inspecting Structure Instead of Running the Specification

When you want to know what the engine will do, inspect its representation first:

- AST and node types.
- Logical plan after parsing/validation.
- Physical plan selected by the planner.
- Generated SQL or DSL.
- Parameter metadata (with sensitive values masked).
- Capability and effect annotations.
- Dependency graph, operator ordering, and source origins.

This is structural inspection. It reveals which joins, filters, cached nodes, or operators a query selects without reading real data.

### 4.1. Distinguishing Estimated Plans from Actual Execution

Logical/physical plans prior to execution contain estimates: predicted row counts, costs, memory, or partitions. Only actual execution supplies real row counts, elapsed times, and bytes read. Do not execute a query just to obtain actual metrics if your goal is only to understand structure.

### 4.2. Plan Inspection Needs a Clear Contract

An `explain()` API should state explicitly whether it only compiles/plans or may access catalog metadata. Some planners read schemas or statistics; that is still I/O even if the business query has not run. Debugging interfaces should surface that boundary.

## 5. Snapshotting Values at First Evaluation

If you need to inspect intermediate values, the reliable approach is to capture them right when the pipeline naturally computes them:

```text
value = evaluate(expression)
snapshot.record(executionId, nodeId, value)
downstream.consume(value)
```

The snapshot stores the value produced during the current execution. The debugger reads the snapshot without re-invoking `evaluate(expression)`.

### 5.1. Snapshots Must Bind to an Execution and a Node

Each snapshot should carry:

- Execution/run ID.
- Node/operator ID.
- Sequence or partition ID if multiple values exist.
- Timestamp or logical event time.
- Type/schema version.
- Value or serialized representation.
- Completeness status: full, sampled, truncated, or redacted.

Without an execution ID, a viewer might mistake a previous run's snapshot for the current run's data.

### 5.2. Snapshots Are Observation Records, Not a New Source of Truth

Snapshots may be truncated, sampled, or redacted. The UI should clearly indicate completeness. Never use a truncated snapshot to drive business logic or replace primary data sources.

### 5.3. Snapshots Are Not Automatically Immutable

If you store a reference to a mutable object, that object may be mutated after the snapshot is recorded. To observe the exact state at that moment, deep-copy, serialize into an immutable representation, or use versioned values. Shallow-copying a list still retains references to mutable elements.

## 6. Materialization: Compute Once, Read Results Repeatedly

Materialization turns a lazy computation into stored data at an explicit boundary.

Java example:

```java
List<OrderSummary> snapshot = orders.stream()
    .filter(Order::isPaid)
    .map(this::toSummary)
    .toList();

// Can inspect snapshot multiple times without re-running the pipeline.
int size = snapshot.size();
OrderSummary first = snapshot.isEmpty() ? null : snapshot.get(0);
```

The pipeline runs once to produce the list. Subsequent reads of `snapshot` do not re-invoke `filter` or `toSummary`. `Stream.toList()` was added in Java 16; on Java 8–15, use `collect(Collectors.toList())` with the appropriate import.

### 6.1. Costs and Limits of Materialization

Materializing an entire dataset consumes memory, increases time to first element, and is unsuitable for unbounded streams. For large datasets, consider:

- Materializing only the fields needed for observation.
- Sampling or capping record counts.
- Writing snapshots per batch/partition.
- Spilling snapshots to files/object storage with a TTL.
- Using a ring buffer holding the most recent elements.
- Enabling snapshots only for selected executions.

### 6.2. Materializing Does Not Mean Caching Forever

A snapshot may be valid only for the current execution. Define TTLs, quotas, encryption, access controls, and cleanup. Never retain debug data that may contain sensitive information indefinitely.

## 7. Memoization and Caching Differ from Observation Snapshots

Memoization stores the result of a computation so later calls reuse it instead of recomputing. It alters execution semantics by sharing results across cache keys and lifetimes.

Observation snapshots record one value of a single execution for inspection. Caching/memoization aims to optimize or share results across invocations.

| Mechanism | Purpose | Key Question |
|---|---|---|
| Snapshot | Debug/audit one execution | What was the value at this node in which run? |
| Materialization | Create re-readable data | Where is the result stored and for how long? |
| Memoization | Avoid recomputation | Does the cache key cover every dependency? |
| Replay | Re-run a computation | Are inputs and context identical to the prior run? |

### 7.1. Memoize Only When the Cache Key Is Complete

If a result depends on tenant, authorization, schema version, parameters, locale, clock, or data snapshot, the cache key must capture all those dependencies. Omitting tenant or permissions can return another caller's data.

### 7.2. Do Not Cache Volatile Expressions as Pure Functions

`random()`, `currentTime()`, or functions reading external state cannot be memoized arbitrarily. Define the value's scope clearly: single call, single request, single transaction, or full execution.

### 7.3. Memoization Can Suppress Observable Calls

If a function emits an audit event or performs a side effect, a cache hit skips a call that previously occurred. Therefore, an effectful computation must not be treated as pure merely because its return values look identical.

## 8. Tap/Peek Operators: Observing on the Existing Data Path

A tap operator receives the value flowing through a pipeline, records metadata or forwards an observation copy, and passes that exact value downstream.

```text
source
  -> map(transform)
  -> tap(recordSnapshot)
  -> filter(predicate)
  -> sink
```

A well-behaved tap does not add subscriptions, re-invoke upstream stages, or mutate forwarded values. It observes the exact same evaluation.

### 8.1. Taps Must Be Designed as Observers

Callbacks should:

- Receive the already-computed value.
- Never re-invoke producers or suppliers.
- Never mutate shared objects.
- Never block the main processing thread for long.
- Enforce their own size caps, sampling, and backpressure policies.
- Never throw exceptions that alter pipeline outcomes unless explicitly contracted to do so.

### 8.2. Logging Callbacks Can Alter Behavior

If a callback calls `value.toString()` and `toString()` triggers lazy loading or network reads, the tap is no longer purely observational. Use safe serializers/formatters that read only already-present fields with bounded depth and size.

### 8.3. Taps Should Not Retain Long-Lived Mutable References

Pushing a mutable object onto an asynchronous logging queue can cause the logger to see state mutated later on. Create a small immutable event/snapshot right inside the tap, then send that event to the observability system.

## 9. Java Stream: peek Is Not a General Replay or Snapshot Tool

Java Streams provide `peek(Consumer)` to perform an action as elements traverse the pipeline. Example:

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .peek(order -> metrics.increment("paid_order_seen"))
    .map(Order::customerName)
    .toList();
```

In this pipeline, `peek` observes traversed elements en route to the terminal operation. However, `peek` must not be treated as a hook guaranteed to visit every element in every pipeline.

### 9.1. Optimizations Can Skip Stages

Stream implementations are permitted to omit stages or behavioral parameters when the terminal result can still be determined. For example, `count()` on a sized source can compute the count without traversing every element, so intermediate stages like `peek` may never run.

Therefore, do not use `peek` for mandatory business side effects or audit proof that every element was processed. If you need to observe every processed element, instrument a boundary guaranteed by contract or use a collector/terminal logic.

### 9.2. Terminal Operations Consume a Stream Once

```java
Stream<Order> stream = orders.stream().filter(Order::isPaid);

List<Order> firstRun = stream.toList();
// Calling stream.toList() again reuses an already consumed stream.
```

If you need to both retain results and inspect them, materialize once into a collection and read that collection. Never invoke a second terminal operation just to log.

### 9.3. Parallel Streams and Thread Safety

`peek` can be called from multiple threads in a parallel pipeline. Observation counters, collectors, or buffers must be thread-safe and must not rely on callback ordering unless ordering is guaranteed. Excessive synchronization can also distort the performance being measured.

## 10. Reactive Streams: Tapping vs. Subscribing a Second Time

Reactive libraries provide hooks such as `doOnNext`, `doOnEach`, `doOnComplete`, `doOnError`, or `tap` depending on the library. These hooks attach to a single subscription and observe signals from that run.

```java
Flux<Order> observed = source
    .map(this::normalize)
    .doOnNext(order -> snapshotStore.record(order.id(), order.status()));
```

When a subscriber consumes `observed`, the hook receives each passing element. Yet if code calls `subscribe()` a second time or `block()` to "peek at the result", a cold publisher may re-run the source and operator chain.

### 10.1. One Subscriber for the Execution Under Observation

Attach hooks prior to subscribing, then inspect logs/traces from that subscription. Avoid creating a second debug subscriber unless you intend to trigger an extra execution.

### 10.2. Hot Publishers and Multicast

For hot sources, an additional subscriber can alter demand, buffering, or retention policies. If a debug subscriber is slow, it may induce backpressure or fill queues depending on the operator. Choose tap/metrics mechanisms built for fan-out with explicit slow-observer policies.

### 10.3. Observing Signals Without Retaining Sensitive Payloads

Hooks can record execution ID, node ID, type, size, duration, and status alone. Storing entire payloads is not required just to confirm an operator ran.

## 11. SQL: EXPLAIN Is Not EXPLAIN ANALYZE

In SQL, separate plan inspection tools from tools that execute queries to gather actual metrics.

- `EXPLAIN` usually returns the estimated plan without running the business statement.
- `EXPLAIN ANALYZE` usually actually executes the statement and collects real row counts and timings.

PostgreSQL example:

```sql
EXPLAIN
SELECT order_id, total
FROM orders
WHERE status = 'PAID';
```

That statement inspects the intended plan. In contrast:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total
FROM orders
WHERE status = 'PAID';
```

executes the query to collect metrics. Syntax and behavior vary by DBMS. For `INSERT`, `UPDATE`, `DELETE`, or side-effecting functions, analyze may mutate data or trigger external effects. Transaction rollback does not necessarily undo sequences, messages, HTTP calls, or out-of-transaction effects.

### 11.1. Actual Metrics from the Original Run

If you need actual rows/time for an already executed query, prefer reading execution statistics recorded from that execution itself if the engine supports it, rather than re-running the query. Not every DBMS retains full metrics by default; observability must be designed ahead of time.

### 11.2. Query Result Caches and Materialized Views

Reading results from a result cache or materialized view can avoid recomputation, but you must check snapshot/version and freshness. Stale cached results do not accurately represent a fresh execution when data has changed.

## 12. Observing an Operator Without Triggering Downstream Work

Some engines expose operator metrics or debug modes to capture input/output row counts, timing, memory, and spills. This is generally less invasive than re-invoking the entire query.

Example fields to capture:

| Field | Purpose |
|---|---|
| `executionId` | Binds event to a single run |
| `operatorId` | Identifies the node in the plan |
| `inputRows` / `outputRows` | Reveals actual cardinality |
| `duration` | Measures operator elapsed time |
| `bytesRead` / `bytesWritten` | Measures I/O |
| `bufferedItems` | Observes queues/backpressure |
| `errorCount` | Identifies which stage failed |
| `sampledValue` | Bounded/redacted sample payload |

### 12.1. Metrics Do Not Need Payloads

To learn how many rows a filter discarded, input count and output count suffice. You do not need to log every record. Aggregated metrics reduce cost and data-exposure risk.

### 12.2. Instrumentation Overhead

Reading clocks, creating spans, serializing events, and shipping telemetry all consume resources. Measure instrumentation overhead and support sampling or disabling when needed. Never allow unbounded metrics queues to exhaust memory.

## 13. Distributed Tracing and Cross-Stage Correlation

In distributed pipelines, a value can traverse multiple services or workers. Traces and spans link steps within the same execution without re-running the computation.

A trace can capture:

- Source read span.
- Parse/normalize span.
- Filter/join/aggregate span.
- Network exchange span.
- Sink/write span.
- Events for retries, checkpoints, or cancellations.

Each span should carry trace ID, parent span ID, execution ID, and relevant operator/partition IDs. When debugging intermediate values, use node ID and sequence to locate corresponding snapshot events.

### 13.1. Traces Are Not Payload Snapshots

Traces describe timing, relationships, and metadata. They do not inherently carry every element's value. When payloads are needed, enable controlled snapshots separately.

### 13.2. Context Propagation

Trace context must propagate across executor threads, schedulers, message headers, and remote calls. If context is dropped at an async boundary, traces fracture and operators can mistake one execution for multiple runs.

### 13.3. Sampling

You do not have to trace 100% of requests. Head sampling selects upfront; tail sampling retains traces after observing errors or high latency. Regardless of strategy, ensure the policy neither creates traffic spikes nor drops every trace for an important group.

## 14. Debugger Watch Expressions and Side-Effecting Getters

Debuggers can evaluate watch expressions repeatedly when paused at breakpoints or refreshing the UI. The following expressions are unsafe if the methods have side effects:

```java
account.loadTransactions()
repository.findAll()
stream.toList()
publisher.block()
```

They can query databases, consume streams, or subscribe to publishers. Even getters can lazy-load data or compute new values.

### 14.1. Prefer Inspecting Existing Fields

Whenever possible, inspect primitive/immutable fields or snapshots captured by the program. Disable automatic method/`toString()` evaluation in the debugger if your IDE supports that option.

### 14.2. Beware of ORM Lazy Loading

Expanding a collection or invoking `toString()` on an entity can trigger queries while the persistence context is open. A debugger can accidentally cause N+1 queries merely by expanding an object tree. Use projections/DTOs or ORM inspection tools that do not trigger lazy loads.

### 14.3. Do Not Use Getters to Run Commands

Getters should return existing data or perform pure computations. If a method performs I/O, mutates state, or consumes a stream, name it to reflect an action and prevent debuggers from calling it automatically.

## 15. Safe Logging: Log Already-Available Values, Never Call Producers

A dangerous pattern:

```java
logger.debug("result={}", query.execute());
```

Depending on how arguments are evaluated, `query.execute()` runs even when debug logging is disabled, because Java evaluates method arguments before invoking the logger.

Safer pattern:

```java
List<Row> result = query.execute();
logger.debug("resultCount={}", result.size());
```

The query runs explicitly at the intended line; the logger reads only the already-held value. For large datasets, log counts or bounded samples rather than the entire collection.

### 15.1. Logging Guards Do Not Replace Separating Evaluation

```java
if (logger.isDebugEnabled()) {
    logger.debug("result={}", query.execute());
}
```

The guard prevents execution when debug is off, yet when debug is on the query still executes inside the logging block. If the query already ran earlier, log the existing result variable instead of calling the query again.

### 15.2. Lazy Suppliers in Logging Frameworks

Some logging APIs accept a *logging supplier* to defer message construction. Suppliers should only format already-computed values or lightweight metadata. Never place an effectful business computation inside a supplier merely because it is lazy; loggers invoke suppliers depending on level/configuration and may invoke them differently per implementation.

```java
logger.debug("result={}", (Supplier<String>) () -> format(snapshot));
```

Here `snapshot` was materialized earlier; the supplier only formats existing data. Avoid writing suppliers that call `query.execute()`, `repository.findAll()`, or `publisher.block()`.

### 15.3. Bounded Logging

Enforce limits on element counts, object depth, string length, and log rate. Avoid serializing entire object graphs or unbounded streams. Record dropped/truncated counts so readers know the log is partial.

## 16. Observability Can Alter What Is Observed

Instrumentation can introduce observer effects:

- Logging slows threads and alters race timing.
- Debugger pauses cause timeouts or leases to expire.
- Deep-copying snapshots increases memory/GC pressure.
- Metrics locks increase contention.
- Debug subscribers alter backpressure.
- Query analyze adds fresh load to the database.
- Serialization triggers getters and lazy loading.

This is not a reason to abandon observability. It is a reason to measure overhead, pick appropriate instrumentation points, and prefer capturing within the original execution.

### 16.1. Sampling and Ring Buffers

For high-volume data, keep a ring buffer bounded to the most recent events or sample by ratio. When an error occurs, flush the buffer tied to the execution ID. Protect memory and avoid retaining object references too long.

### 16.2. Low-Overhead Counters

If you only need element counts passing through an operator, use counters or aggregated metrics instead of storing every value. For parallel execution, pick thread-safe counters and account for contention costs.

## 17. Observing Sensitive Data and Access Controls

Intermediate values can contain passwords, tokens, personal data, payment details, or tenant data. Snapshots/logs/traces need policies:

- Redact or tokenize sensitive fields before writing.
- Allowlist observable fields.
- Restrict who can view snapshots and trace payloads.
- Encrypt temporary storage and enforce TTLs.
- Never place payloads into metric labels.
- Audit snapshot access and debug artifact downloads.
- Purge snapshots per retention policy.
- Never log secrets in exceptions or query parameters.

A debugging tool might display `customerId`, `recordSize`, and `status` while masking `cardNumber` or access tokens. Masked values must be clearly labeled as redacted rather than displayed as original data.

## 18. Observing Values by Partition and Unbounded Streams

For unbounded streams, "viewing all intermediate values" is impractical. Define clear bounds:

- One execution ID.
- One partition/key.
- One time window.
- One sequence range.
- First/last N elements.
- A percentage sample.

To inspect stateful operators, snapshot state/checkpoints via the engine's native mechanism rather than adding extra source subscriptions.

### 18.1. Event Time vs. Processing Time

Snapshots must specify whether timestamps represent event time or processing time. Events can arrive late; processing-time snapshots do not necessarily reflect business order.

### 18.2. Watermarks and Late Data

When debugging windowed streams, record watermarks and window IDs alongside intermediate values. Otherwise, observers may think events were lost when they are actually waiting on a late-data policy or arrived after window closure.

### 18.3. State Snapshots Differ from Re-Running a Stream

Checkpoints/state snapshots record state and offsets per engine semantics. Restoring from a checkpoint is a controlled recovery process. Re-subscribing from the start just to "inspect state" is a fresh replay and can repeat side effects if sinks are not idempotent.

## 19. Intentional Replay and How to Distinguish It from Passive Observation

Replay helps reproduce bugs, but must be treated as a new execution. To make replays comparable:

- Pin the input dataset or event log revision.
- Pin parameters and schema versions.
- Pin clocks/seeds if logic depends on time or randomness.
- Record engine version and capability profile.
- Isolate sinks or use dry-run/test environments.
- Assign a new execution ID linked to the original run.
- Prevent repeating production side effects using mocks, sandboxes, or idempotency keys.

### 19.1. Replay Cannot Always Reproduce Every Bug

External service state, concurrency, timing, data races, and nondeterministic scheduling can differ from the original run. Saving inputs and traces improves reproducibility without guaranteeing identical physical interleaving.

### 19.2. Dry-Run Must Be Clearly Defined

A dry-run may skip sink writes while still reading data, calling APIs, or creating temporary resources. State explicitly which effects are disabled and which still occur. Never call a dry-run side-effect-free unless proven.

## 20. Error Diagnostics: Linking Errors to Nodes and Observed Values

A useful diagnostic can include:

- Execution ID and specification revision.
- Node/operator ID and source location.
- Input/output types.
- Redacted parameters or value snapshots.
- Partition/key/window if applicable.
- Error code and exception chain.
- Trace/span ID.
- Retry attempt and checkpoint offset.

You do not need to log entire payloads to explain every error. You can record type, size, nullability, range, or controlled samples.

### 20.1. Do Not Re-Evaluate Expressions to Format Error Messages

Avoid:

```java
throw new ValidationException("invalid value: " + expression.evaluate(context));
```

if `evaluate` can re-run a query or cause side effects. Keep the value computed during validation:

```java
Object actual = evaluateOnce(expression, context);
if (!isValid(actual)) {
    throw new ValidationException(format(actual));
}
```

The diagnostic uses the exact `actual` value from the evaluation under check.

## 21. Observation APIs Should Clarify Whether They Trigger Work

API/debugger design can differentiate actions via naming and return types:

| API/Action | Expected Behavior |
|---|---|
| `inspectStructure()` | Reads existing AST/metadata; does not execute |
| `explain()` | Generates/reads plan; states clearly whether catalog access occurs |
| `snapshot()` | Reads a recorded snapshot for a specific execution |
| `materialize()` | Actively executes and stores results |
| `replay()` | Actively creates a new execution from chosen inputs |
| `subscribe()` | Starts/registers signal reception per publisher semantics |
| `collect()` | Consumes source and produces results per API |

UIs can prompt for confirmation before `materialize`, `replay`, or `subscribe` if they may cause I/O or side effects. Warnings should state clearly what the action will run rather than simply saying "refresh".

## 22. Testing to Prove Observation Does Not Re-Run Computation

Tests must verify both observed values and execution counts.

| Test | Verification |
|---|---|
| Inspect AST | Execution counter remains 0 |
| Read snapshot | Producer invocation count does not increase |
| Logging | Query/remote call count does not increase due to message formatting |
| Debug watch | Getter/lazy-load invocations do not increase unexpectedly |
| Tap operator | Each signal is observed within the same subscription; no extra subscription created |
| Java Stream | Source is consumed once; re-reading snapshot does not consume stream |
| Cold publisher | No second subscription caused by debugger/metrics |
| Materialization | Producer runs once; multiple inspections read the same stored result |
| Replay | Fresh execution ID and sandboxed/controlled side effects |
| Snapshot mutability | Recorded values stay unchanged when source objects mutate afterward |
| Sampling/buffer | Memory and retained event limits enforced |
| Redaction | Secrets absent from logs/snapshots/traces |

### 22.1. Using Spies or Fake Producers

Build a producer that increments a counter on every call. Call inspect, format, snapshot lookup, and UI refresh; assert the counter does not rise. Then intentionally invoke execute and assert the counter increments by exactly one.

### 22.2. Testing Side Effects, Not Just Invocation Counts

A method might be called once yet emit two messages or issue multiple internal queries. Tests should count actual boundary effects: database statements, outbound requests, published messages, or file opens.

### 22.3. Testing Concurrency and Slow Observers

For parallel or reactive streams, simulate slow observers and cancellations. Verify that taps neither create unbounded queues, block event loops, nor change the count of processed business elements.

## 23. Common Anti-Patterns

- Calling `execute()` inside `toString()` or log arguments.
- Subscribing a second time merely to view data.
- Calling a second terminal operation on a Java Stream.
- Using `peek` for mandatory business side effects.
- Letting debuggers automatically invoke lazy-loading getters.
- Calling `block()` in watch expressions to inspect publishers.
- Running `EXPLAIN ANALYZE` unaware that it executes the statement.
- Logging entire object graphs or unbounded streams.
- Saving mutable references instead of snapshots.
- Treating caches as snapshots of the current execution.
- Failing to bind snapshots to execution IDs/revisions.
- Replaying against production sinks and duplicating side effects.
- Writing sensitive payloads into traces/metrics.
- Allowing instrumentation queues to grow unbounded or block main threads.

## 24. Checklist for Safe Intermediate Value Observation

1. Is the target object a specification, execution event, or materialized value?
2. Does the inspection API run queries, subscribe, consume, or call remote services?
3. Can debugger/watch expressions invoke methods, getters, or `toString()`?
4. Is the stream/publisher one-shot, cold, or hot; does adding a subscriber start a new execution?
5. Can AST/logical/physical plans be read instead of executing the query?
6. Can already-computed values be snapshotted right at the existing node?
7. Do snapshots include execution ID, node ID, revision, and completeness metadata?
8. Are objects mutable; is a deep copy or immutable representation needed?
9. Should you materialize completely, sample, truncate, or use a ring buffer?
10. Do memoization/cache keys capture all dependencies, tenants, and authorization context?
11. Does tap/peek observe the current signal without subscribing again?
12. Are `peek` or logging hooks contractually guaranteed to run for all elements?
13. Is SQL `EXPLAIN` or `EXPLAIN ANALYZE` used; does the command cause side effects?
14. Is trace context propagated across async/distributed boundaries?
15. Have instrumentation overhead, sampling, and queue limits been measured?
16. Do snapshots/logs/traces enforce redaction, access control, encryption, and TTLs?
17. Do replays have fresh execution IDs, pinned input revisions, and safe sinks?
18. Do tests prove inspect/log/snapshot lookups do not increase producer invocations or side effects?

Safe observation of intermediate values means reading existing structures, capturing values during the natural execution, or reading stored snapshots. Debuggers, loggers, and taps must not re-invoke producers, add extra subscriptions, or re-consume sources. For lazy computations, distinguish inspect, execute, materialize, and replay; for streams, understand lifecycles and one-shot behavior; for SQL, separate plan estimates from actual execution. Binding observations to execution IDs, bounding payloads, measuring instrumentation overhead, and testing invocation counts enables accurate diagnostics without accidentally triggering extra work or duplicate side effects.
