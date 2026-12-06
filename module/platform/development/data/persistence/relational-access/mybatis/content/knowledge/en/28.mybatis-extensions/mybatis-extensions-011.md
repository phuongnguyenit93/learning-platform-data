# Verifying Compatibility and Overhead of Extensions

A MyBatis extension may work with a simple mapper yet fail when encountering dynamic SQL, caching, batching, multiple plugins, or a different JDBC driver version. It may also preserve exact results while significantly increasing latency, memory allocation, or database query counts.

Therefore, deciding to ship an extension into an application requires two bodies of evidence: **behavior remains accurate across the supported scope** and **overhead stays within an acceptable budget**. Seeing the application start cleanly or one test query return properly is not enough to prove either.

This lesson builds a verification approach for `Interceptor` plugins, `TypeHandler`s, `ObjectFactory`, and related extension points in Java applications using MyBatis to write SQL, map results, and manage data-access flows.

## 1. Identify What the Component Extends

Before writing tests or benchmarks, write down the extension's contract:

| Component | Contract to preserve or intentionally alter |
|---|---|
| Observing `Interceptor` | Results, exceptions, execution count, and transactions stay intact; adds logs/metrics |
| SQL-modifying `Interceptor` | SQL and parameters change per policy; caching, pagination, and mapping stay consistent |
| `TypeHandler` | Converts Java/JDBC values accurately across nulls, value domains, and supported dialects |
| `ObjectFactory` | Instantiates right types, constructors, and collections; never shares mutable objects |
| `ObjectWrapperFactory` | Accesses properties, collections, and special types per contract |
| `LanguageDriver` | Generates valid SQL and bindings for supported declaration forms |
| Custom Cache | Stores, retrieves, and invalidates within proper scope; never leaks data across isolated contexts |

Do not apply the exact same “results must be identical to when extension is off” criterion to every type. A tenant plugin is designed to narrow data, whereas a timing plugin is designed to leave data untouched.

Comparison baselines must be expressed in concrete behavior. For example:

```text
Observing plugin:
  Same inputs -> same results and same write effects.

Tenant plugin:
  Returns exact rows of current tenant;
  other tenants never appear, even when cache is reused.

Currency TypeHandler:
  Writing then reading preserves exact unit, precision, and defined null rules.
```

## 2. Compatibility Has Multiple Layers

### 2.1. API and Initialization Compatibility

Does the extension compile and load cleanly? Do the methods it calls still exist with matching signatures? Are required classes and configurations present at runtime?

For instance, a plugin declaring wrong parameter types in `@Signature` can fail during proxy creation. An extension accessing an internal field via reflection can break when class structure or visibility changes.

### 2.2. Behavioral Compatibility

Compiling cleanly does not prove mappings, transactions, and caches retain their semantics. A minor shift in when `BoundSql` is built or in internal call paths can make a plugin miss calls, run twice, or observe data at a different stage.

### 2.3. Inter-Component Compatibility

Extensions also interact with other plugins, existing mappers, logging, datasources, transaction managers, and integration libraries. Two extensions that work individually can fail together due to ordering or assumptions about intermediate data.

### 2.4. Operational Compatibility

An extension must also stay stable under load, during failures, when connection pools near saturation, and over long runtimes. Not leaking `ThreadLocal`, holding connections, or accumulating unbounded memory are part of the operational contract.

## 3. Build a Support Matrix Before Verifying

List the axes your application actually uses:

| Axis | Values to consider |
|---|---|
| Java | Runtime version, module/reflection rules, and proxy mechanics |
| MyBatis | Running version and planned upgrade versions |
| Integration | MyBatis-Spring, Spring Boot, and how `SqlSessionFactory` is created |
| JDBC driver | Deployed driver and version |
| Database | Vendor, version, and SQL features actually used |
| Executor | `SIMPLE`, `REUSE`, `BATCH` if used by the application |
| Query shapes | Static SQL, dynamic SQL, XML mappers, annotations, or custom language drivers |
| Result shapes | Scalars, DTOs, constructor mapping, nested mappings, cursors |
| Cache | Uncached test paths, local cache, namespace cache if enabled |
| Extension chain | Individual extensions and realistic combinations |
| Application topology | Single or multiple datasources/factories, Spring-managed transactions or not |

You do not necessarily run the Cartesian product of every value. Pick real deployment combinations and combinations with high interaction risk.

For example, if a pagination plugin rewrites SQL and the application targets two vendors, test on both vendors with dynamic SQL and caching supported by the application. An in-memory mock database only covers checks independent of vendor syntax or driver quirks; it does not prove pagination works on the target database.

Conclusions must remain bound to the tested scope, such as “verified across deployment setups A and B”, rather than “compatible with every MyBatis and database”.

## 4. Establish a Comparable Baseline

The baseline is the configuration without the extension, or a direct implementation with equivalent behavior already verified as correct.

For an observation plugin, run the same mappers with the plugin off and on. For an SQL-modifying plugin, a mapper lacking tenant conditions is not a valid business baseline. You can use a reference mapper with explicit tenant conditions for comparison.

Prepare data capable of exposing bugs:

- Matching and non-matching rows.
- `null`, empty strings where the database distinguishes them, Unicode, and boundary values.
- Multiple tenants or permission groups if the extension enforces data scope.
- One-to-many relationships where parents repeat across joined rows.
- Enough rows to test multiple pages and empty pages.

When comparing lists positionally, SQL needs a deterministic `ORDER BY`. When ordering is not part of the contract, compare by key and content instead of treating natural return order as stable.

Uniform test data can hide bugs. Two tenants sharing identical order names will make cache leaks harder to spot than two tenants with distinct contents and business keys designed to catch mix-ups.

## 5. Unit-Level Contract Verification

This level tests logic separable from a database:

| Extension | High-value checks |
|---|---|
| Observing interceptor | Calls `proceed` once, returns original result, never swallows exceptions |
| Statement filter | Matches exact namespace/ID, does not accidentally match similar prefixes |
| TypeHandler | Conversion rules, value domains, null handling, invalid inputs |
| ObjectFactory | No-arg/parameterized constructors, exact types, independent instances, keeps default collections |
| SQL transformer | Supported SQL structures and explicitly rejected cases |
| Extension config | Valid settings, missing settings, out-of-range values, error messages |

For `ObjectFactory`, do not test only `create(type)` while ignoring the overload taking `constructorArgTypes` and `constructorArgs`. A factory dropping constructor arguments may break only when a mapper switches to immutable DTOs.

For `TypeHandler`s calling JDBC methods returning primitives, test SQL `NULL` detection per the JDBC contract. Reading `0` cannot automatically be distinguished from `NULL` after a primitive numeric read without checking properly.

Mocks help verify interactions, yet a mocked `PreparedStatement` easily accepts behavior a real driver handles differently. Unit tests do not replace database tests.

## 6. Integration Tests Must Exercise Real MyBatis Flows

Construct `SqlSessionFactory`, mappers, and test schemas matching realistic deployment settings. Verify final outputs and database effects.

A foundational checklist includes:

1. Single-row, multi-row, and zero-row queries.
2. Insert/update/delete with affected row counts matching the application contract.
3. Dynamic SQL with multiple conditional branches, `foreach`, `bind`, and null values.
4. `TypeHandler` and constructor mappings on real DTOs.
5. SQL errors or type-conversion errors propagating cleanly outward.
6. Commit and rollback preserving expected data states.
7. Extensions registered only on intended factories and statement scopes.

If enabled via Spring Boot, include at least one test using that exact registration mechanism. Manually adding an extension to `Configuration` in a unit test does not prove application beans or XML settings load properly.

Also verify instance counts and the live interceptor list. Registering the same plugin via both a bean and XML can execute logic twice even when each mechanism works individually.

## 7. Verifying Consistency of SQL, Parameters, and Cache

An SQL-transforming plugin must keep related parts semantically aligned:

```text
Final SQL
  + placeholder order
  + ParameterMapping
  + parameter values
  + additional parameters
  + RowBounds/pagination
  + relevant cache keys
  -> collectively represent one business query
```

Concrete checks:

| Scenario | Bug to catch |
|---|---|
| `foreach` generating multiple parameters | Dropping additional parameters when creating a new `BoundSql` |
| Conditional branches changing placeholder count | Parameter mappings shifting out of alignment |
| Same query, different tenant | Cache key failing to distinguish data scope |
| Same query, different page | Cache or pagination returning inconsistent results |
| Count query paired with pagination | Total count not using the same filters as data query |
| SQL with subqueries, CTEs, or UNION if supported | String-replacement rewrite breaking structure |

A meaningful tenant test sequence looks like:

```text
Session configured for the scenario:
  Read orders of tenant A.
  End session/transaction per the cache mechanism under test.
  Read the same business query key for tenant B.
  Compare against reference mapper with explicit tenant condition.
  Re-read tenant A to confirm results stay accurate.
```

Actively configure conditions so the cache layer under test is exercised. Testing local cache usually requires calls within the relevant session scope; testing namespace cache requires registration, commits, and usage boundaries matching that mechanism.

Seeing a tenant condition in SQL logs does not prove cache correctness. A cache hit can return data without reaching JDBC.

## 8. Cache, Batching, Reuse, and Cursors Need Dedicated Scenarios

### 8.1. Cache

A plugin at `Executor.query` can run when results come from cache. A plugin at `StatementHandler.prepare` may not run during that same call.

Thus, verifying a plugin ran and verifying the database received SQL are two distinct checks. Metrics must use names reflecting the observed layer.

### 8.2. Batching

A write mapper call with a batch executor may only queue the command into the batch. Database errors and actual affected row counts may only appear at flush time.

Tests must cover flushing and proper transaction boundaries, not stop when the mapper returns normally. Also test multi-statement batches, mid-batch errors, and rollback behavior under actual settings.

### 8.3. Statement Reuse

With reused statements, prepare count does not equal execute count. Extensions attaching state at prepare must prove that state is never misapplied to later binds or executions.

### 8.4. Cursors and Large Datasets

Cursor creation time excludes full consumption time. Test iteration, closing cursors, and errors mid-iteration.

An extension materializing an entire result into a list for logging destroys streaming benefits and spikes memory. Test with data large enough to surface this change.

## 9. Verifying Transactions Against Completed State

A test wrapped in an auto-rollback transaction isolates data conveniently, yet does not always test real commit behavior.

Cases to distinguish:

| Observation point | What does it prove? |
|---|---|
| Mapper returns normally | That call path threw no error by return time |
| Batch flush succeeds | Flushed operations passed that stage cleanly |
| Commit succeeds | Transaction passed commit in the runtime environment |
| Re-reading in an appropriate post-commit scope | Data persisted as expected |
| Rolling back and re-reading | Unintended changes did not survive |

An audit plugin must never commit connections on its own merely because audit logging succeeded. Nor should a `TypeHandler` open side transactions to enrich values.

If an extension calls another mapper during processing, also test recursion, nested transactions, locking, and errors from the side call. Those effects are part of the extension's contract, not details to ignore because they are labeled “audit”.

## 10. Verifying Multi-Plugin Chains

MyBatis wraps plugins according to registration order. When plugins use standard wrapping and intercept the same method, the plugin registered last sits outermost and runs its before-hook first.

Example:

```text
Registration: A, B

B.before
  A.before
    target
  A.after
B.after
```

Yet this rule alone cannot predict the full flow order when A intercepts `Executor.query` and B intercepts `StatementHandler.prepare`. Those are two different objects and two different phases.

When testing combinations, record events with statement IDs and correlation IDs, then verify:

- Which plugin sees SQL before and after transformation?
- Which processing work does a timing plugin include?
- If one plugin rejects the call, are inner plugins skipped properly?
- If one plugin throws an exception, how are outer `finally` blocks and contexts handled?
- Do secondary queries issued by an extension re-enter the chain and loop?

Do not try random permutations and pick one that “doesn't error”. Order must derive from data dependencies and defined contracts, then be verified via final outcomes.

## 11. Testing Concurrency and Resource Lifecycles

Extensions are typically shared objects in configuration. Fields like `currentStatement`, `currentTenant`, `startTime`, or `currentConnection` easily mix data across threads.

Effective concurrency tests use distinct inputs:

```text
Thread 1: tenant A, statement X, result A-X
Thread 2: tenant B, statement X, result B-X
Thread 3: tenant A, statement Y, result A-Y
```

Cross-check results, log contexts, and resources after completion. If using `ThreadLocal`, test nested calls and thread reuse after failed calls.

Warning signs to monitor in soak runs:

- Connections not returned to the pool.
- Cursors or statements staying open past expected lifecycles.
- Internal maps/caches growing unboundedly per statement or parameter.
- Log/metric queues growing faster than consumption.
- Threads contending on a shared lock inside the extension.
- Request objects retained via fields, callbacks, or thread-locals.

Increasing heap or pool size only masks symptoms temporarily. Identify which component retains resources and fix its close/clear contract.

## 12. Defining Which “Overhead” to Measure

Extension overhead can surface in many places:

| Metric group | Examples |
|---|---|
| Latency | Mapper/service duration, p50, p95, p99 |
| Throughput | Completed operations per second at target load |
| CPU | SQL parsing, reflection, conversion, log formatting |
| Memory | Per-operation allocation, retained heap, GC pressure |
| Database | Query count, rows read, query plan, server time |
| Pool/connections | Connection wait time, active connections |
| Secondary I/O | Log volume, network traffic for metrics or audit |
| Operational complexity | Debuggability, configuration, error handling |

Do not measure only time inside `intercept`. A plugin may add tiny local overhead while issuing extra count or audit queries elsewhere. Total cost must include that impact.

Similarly, a `TypeHandler` that looks fast on one small value may allocate heavily when reading millions of JSON values. Measure at sizes and volumes matching production load.

## 13. Separating Microbenchmarks and End-to-End Benchmarks

### 13.1. Microbenchmarks

Use focused benchmarks to answer narrow questions, such as:

- How much CPU and allocation does converting one value take?
- What is SQL parsing cost across supported statement sizes?
- How does instantiating DTOs with a custom factory compare to the default factory?

A proper JVM benchmarking tool manages warmup, multiple iterations, and optimizations like dead-code elimination. Never measure by running one short loop and dividing elapsed time.

Consume outputs to prevent dead-code elimination. Also keep large data setup, console printing, or app startup outside the measured section when the question only concerns a conversion.

### 13.2. End-to-End Benchmarks

Use real databases and integrations to measure mappers or services across representative read/write, caching, transaction, and concurrency scenarios.

End-to-end tests reveal net impact, though isolating causes is harder. Combine them with profiling and microbenchmarks when explaining why costs increased.

Microbenchmark numbers do not replace end-to-end benchmarks. Conversely, a slow database query can mask extension overhead, making end-to-end tests too insensitive to spot CPU or allocation regressions.

## 14. Designing Controlled On/Off Comparisons

A practical procedure:

1. Fix application version, schema, dataset, database, driver, and pool settings.
2. Prepare baseline and extension-enabled setups with identical business behavior.
3. Warm up JVM, connection pools, and relevant caches per scenario.
4. Run multiple iterations at equal load and identical result consumption.
5. Alternate run order or interleave trials to reduce environmental drift.
6. Record latency, throughput, errors, and relevant resource metrics.
7. Inspect variance across trials, not just one mean value.

State explicitly whether caches are warm or cold, whether data is already cached in the database, and whether startup costs are included.

For write operations, reset datasets or use equivalent datasets across runs. If a later run inserts into a noticeably larger table or hits different lock contention, differences are not solely due to the extension.

Never enable debug logging on baseline and disable it with the extension or vice versa, unless logging is the variable under study. Log destinations and backpressure also affect numbers.

Running two variants simultaneously against the same database or constrained resources causes mutual interference. When choosing that design, understand and document resource-sharing effects.

## 15. Reading Measurements Using Both Absolute and Relative Differences

For a latency metric computed identically:

```text
Absolute difference = enabled value - baseline value

Relative difference (%)
  = absolute difference / baseline value × 100
```

Illustrative numbers, not actual MyBatis benchmarks:

| Scenario | Baseline | Extension enabled | Difference |
|---|---:|---:|---:|
| Short query, p50 | 2.0 ms | 2.3 ms | +0.3 ms; +15% |
| Long query, p50 | 200.0 ms | 200.3 ms | +0.3 ms; +0.15% |
| Short query, p95 | 5.0 ms | 6.0 ms | +1.0 ms; +20% |

Looking only at percentages can make tiny costs look huge or trivialize cumulative costs. Looking only at averages misses tail-latency degradation.

The difference between two p95 numbers is the difference between two measured distributions, not proof that “every request pays exactly 1 ms more”. Multiple iterations and variance data are needed to judge whether a delta is stable or within noise.

Read throughput and load level alongside latency. An option showing flat latency because it processes fewer successful requests is not proof of equivalent performance.

## 16. Commonly Overlooked Sources of Overhead

### 16.1. Formatting Logs Even When Logs Are Dropped

Concatenating SQL strings and serializing full parameters can consume resources before the logging framework discards the message. Check lazy logging mechanisms or appropriate log-level guards.

Large payloads and sensitive data also make logs an I/O and data-governance burden. Emit only fields needed for observation goals.

### 16.2. Repeated SQL Parsing

Parsing identical SQL structures on every invocation increases CPU usage. If caching parsed results, design keys properly and bound cache size; an unbounded cache keyed on dynamic SQL trades CPU cost for a memory leak.

### 16.3. Global Locks and High-Cardinality Metrics

A global synchronization lock inside a plugin bottlenecks concurrency. Metrics tagged with raw parameter values or user IDs explode time-series cardinality.

Measuring under concurrent load surfaces these issues; single-threaded benchmarks easily miss them.

### 16.4. Materializing Results and Secondary Queries

Draining cursors to log, copying entire lists, or issuing extra queries per row can cost far more than the hook itself.

Count queries, rows, and allocations to separate extension processing cost from cost caused by altered data-access plans.

## 17. Acceptance Criteria Must Be Set Upfront

Separate correctness criteria from overhead budgets:

```text
Mandatory behavior:
- No cross-tenant data leaks.
- No unintended rollback changes.
- No dropped constructor arguments or dynamic SQL parameters.
- No unintended duplicate write executions.

Performance budget:
- Latency and throughput limits at target load.
- Limits on allocations, retained heap, and extra queries if applicable.
- Clear behavior when log/metric sinks slow down or fail.
```

Concrete thresholds must come from application requirements and baseline measurements, never copied from a generic percentage rule across systems.

Severe correctness bugs like wrong tenant data or broken transactions are unacceptable regardless of speed. Conversely, a functionally correct extension still needs optimization or scope narrowing if it blows resource budgets.

For observation plugins, sampling or trimming captured fields can be considered if observation goals remain satisfied. For mandatory policies like tenant isolation, never randomly bypass enforcement just to win a benchmark.

## 18. Upgrading Versions with a Targeted Regression Suite

When upgrading MyBatis, drivers, Java, or integrations, re-run paths touching the extension:

1. Load configuration and verify extensions register properly.
2. Run contract and critical mapper tests.
3. Exercise dynamic SQL, caching, batching, constructors, or cursors touched by the extension.
4. Check plugin combinations and effective order.
5. Re-run representative measurements with the same methodology.

Prioritize testing components relying on reflection over internal classes or assumptions about overload call paths. Those dependencies receive weaker stability guarantees than public application APIs.

A bug absent at startup may appear only when a rare dynamic SQL branch triggers. Pair smoke tests with identified high-risk scenarios.

If an extension uses external libraries, record versions of both the extension and its dependencies in verification evidence. Conclusions for one version combination do not automatically carry over to a new one.

## 19. Documenting Results So Others Can Evaluate Them

A concise yet sufficient report can follow this structure:

| Item | Required content |
|---|---|
| Scope | What the extension does; which statements/types/factories it covers |
| Environment | Java, MyBatis, integration, driver, database, and key settings |
| Behavior | Tested contracts, outcomes, and uncovered boundaries |
| Data/load | Dataset size, parameter distribution, concurrency, warm/cold cache |
| Measurement method | Warmup, iterations, duration, collection and result consumption |
| Measurements | Latency distributions, throughput, errors, relevant CPU/memory/query counts |
| Comparison | Delta from baseline and variance across trials |
| Decision | Which criteria passed or failed; remaining risks or limits |

Never write “zero overhead” merely because one measurement detected no difference. A more accurate phrasing is that differences did not exceed observed variance within the described benchmark scenario.

Nor treat a laptop benchmark as a production commitment. It helps catch clear regressions, while real capacity decisions need evidence matching target environments and operational goals.

## 20. Symptom-Based Diagnosis

| Symptom | Where to check first |
|---|---|
| Starts cleanly yet one mapper fails | Signatures, overloads, constructors, or untested dynamic SQL branches |
| Fails only when cache is enabled | Transformation timing, cache keys, and data scoping |
| Fails only with batching | Flush/commit, early return values, and multi-operation state |
| Fails only with multiple plugins | Ordering, side queries, intermediate mutations, and recursion |
| Latency rises while CPU stays low | Connection waits, log I/O, extra queries, or database locks |
| CPU and allocations rise | SQL parsing, parameter serialization, reflection, or copying results |
| p99 degrades under higher concurrency | Shared locks, queues, pools, and GC |
| Heap grows over time | Unbounded internal caches, `ThreadLocal`, or retained results/requests |
| Benchmark swings widely | Warmup, cache state, mutating data, or shared resources |

Start from a reproducible scenario, verify data correctness first, and optimize second. Optimizing an extension that violates its contract only makes bugs harder to see without fixing the root cause.

## 21. Application Principles

A production-worthy extension needs clear support boundaries, verifiable contracts, and overhead measured with sound methodology. Start with a trustworthy baseline, test real MyBatis interactions, and use measurements to explain net impact.

Keep evidence tied to tested versions and configurations. Whenever the extension or underlying platform changes, re-run risky paths instead of extrapolating from stale results. This discipline extends MyBatis while preserving explainability of SQL, Java results, and application transaction behavior.
