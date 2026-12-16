# Reading Error Messages by Analysis, Planning, or Execution Phase

A declarative specification can look concise yet pass through multiple phases before producing a result. The engine must read syntax, resolve names and types, check constraints, build a logical plan, choose a physical plan, and only then execute against real data and resources. Errors can appear in any phase; the same line in a specification is sometimes only the symptom site of a root cause residing in a schema, optimizer, connector, or runtime.

To debug effectively, first identify **which phase raised the error**, then read the code, location, related objects, and root cause. Analysis errors usually require fixing the specification or schema; planning errors typically relate to execution capability, metadata, or operator selection; runtime errors usually require inspecting actual data, resources, permissions, connections, and system state.

This lesson builds a phase-based approach to reading diagnostics across the lifecycle of a declarative program, using SQL, DSL, and Java Stream examples while showing how to combine error messages with execution plans, logs, metrics, and traces.

## 1. Viewing Errors Through the Specification Lifecycle

A declarative pipeline typically passes through the following sequence of steps:

```mermaid
flowchart TD
    A[Source text / configuration] --> B[Lexing and parsing]
    B --> C[Name, type and semantic analysis]
    C --> D[Logical plan construction]
    D --> E[Optimization and physical planning]
    E --> F[Runtime execution]
    F --> G[Output / side effects]
```

These can be grouped into three major phases:

1. **Analysis:** checking the syntax, names, types, schema, and semantics of the specification.
2. **Planning:** translating the specification into a logical plan, optimizing it, and selecting a suitable physical plan/operator.
3. **Execution:** reading data, running operators, calling connectors, allocating resources, and writing outputs.

Classifying by phase narrows the search space. If the parser reports a missing `}`, you do not start by increasing memory. If the planner reports that no suitable operator exists, modifying input data may not solve it. If a query is already running and fails while reading record 50,000, the cause may be a specific data value or an I/O error.

### 1.1. The Reporting Phase Is Not Always Where the Root Cause Lives

A type analysis error can be caused by an incorrectly declared source schema. A planner error can be caused by a connector failing to advertise a required capability. A runtime error can originate from a syntactically valid configuration that has wrong permissions or a wrong endpoint.

Therefore, distinguish between:

- **Failure phase:** the phase where the engine detects and reports the error.
- **Root cause:** the underlying condition that actually caused the operation to fail.
- **Failure location:** the position in the source, plan, or runtime context where the error is observed.

These three concepts can coincide, but you should not assume they are always identical.

## 2. Reading the Structure of a Diagnostic

A good error message usually contains several components:

| Component | Question to Answer |
| --- | --- |
| Phase/category | Does the error belong to parse, analysis, planning, or execution? |
| Error code | Is there a stable code to look up documentation or search logs? |
| Severity | Is it an error, warning, or informational message? |
| Primary location | Which file, line, column, or expression should be inspected? |
| Object/context | Which table, field, function, operator, partition, or task is involved? |
| Message | What failed to satisfy the contract? |
| Cause/related info | What actual type, value, dependency, or underlying error is involved? |
| Suggested action | Should we fix the source, schema, plan, configuration, or environment? |
| Correlation/trace ID | Which logs and traces can this diagnostic be linked to? |

Example:

```text
orders.dsl:8:14: error[DSL-ANALYSIS-021]: Field `custmer_id` not found.
  8 | group by custmer_id
    |              ^^^^^^^^^^
  context: source `orders`, schema version `17`
  note: The closest field is `customer_id`.
  help: Check field names in the schema of source `orders`.
```

The message indicates the phase, code, location, field name, schema context, and next step to verify. This is far more actionable than a generic sentence like `Invalid query`.

### 2.1. Error Codes Matter More Than Memorizing Exact Wording

Messages can be translated, rephrased, or reformatted depending on the CLI/IDE/API. A stable error code makes it possible to look up documentation, search issues, group logs, and write tests.

When debugging, record both the code and the message. Do not search only by a single English phrase online, because the same wording can be used by multiple engine versions for different causes.

### 2.2. Primary Location and Related Location

The primary location is usually where the user can make a direct fix. Related locations can point to where a referenced schema, function, variable, or configuration is declared.

For example, a column reference error may point to the expression `customer_region`, while also providing the schema location where valid columns are declared. If an error is caused by two duplicate declarations, the primary location may be the second declaration and the related location the first one.

### 2.3. Reading the Cause Chain in Order

An exception can wrap another error:

```text
QueryExecutionException
  caused by ConnectorException
    caused by SocketTimeoutException
```

The outer layer indicates that the overall operation failed; the inner layer is usually closer to the technical cause. However, the deepest exception is not always the business-meaningful root cause. Read the entire cause chain, messages, context, and timing of occurrence.

## 3. Errors in the Analysis Phase

Analysis determines whether the specification is valid according to grammar, symbols, types, and semantics. Many engines perform these steps before accessing real data.

Common error categories:

- Lexical: invalid characters or literals.
- Syntax: tokens do not match the grammar.
- Name resolution: table, column, variable, or function not found.
- Type checking: incompatible input/output types.
- Semantic validation: violation of domain or configuration constraints.
- Authorization analysis: current identity lacks permissions under early policy checks.

### 3.1. Lexical and Syntax Errors

DSL example:

```text
pipeline sales {
    source "orders.csv"
    where amount >
}
```

The parser expects an expression after `>` but encounters `}`. The diagnostic should indicate the expected token and the position where the parser cannot continue:

```text
error[DSL-PARSE-003]: Missing expression after operator `>`.
  expected: expression
  found: `}` at line 3, column 24
```

Check the token immediately before the reported error position. Parsers sometimes detect a problem at the next token, even though the actual mistake is a missing comma or bracket earlier on.

### 3.2. Name Resolution Errors

SQL example:

```sql
SELECT customer_id, total_amount
FROM orders;
```

If table `orders` does not have column `total_amount`, the engine may report:

```text
ERROR: column "total_amount" does not exist
```

Verification steps:

1. Confirm that the right database, schema, and table are being referenced.
2. Check column spelling and case-sensitivity rules.
3. Verify the schema version or view definition.
4. Check aliases: the column may belong to another alias or exist only in a different scope.
5. If using a dynamic schema, confirm that metadata has been refreshed.

Do not add a column to a table just because a message reports a missing name. The query may simply be pointing to the wrong schema or alias.

### 3.3. Type Checking Errors

Example:

```sql
SELECT amount + 'free' FROM orders;
```

If `amount` is Decimal and `'free'` is String, the addition may be rejected. Read both the actual type and expected type, then determine which conversions are permitted.

Do not cast arbitrarily just to get a query past analysis. A cast can lose data, produce nulls, or defer an error from analysis to runtime.

### 3.4. Semantic Validation Errors

A specification can be grammatically and type-valid yet still violate domain conditions:

```yaml
retry:
  max-attempts: 0
```

If the contract requires at least 1 attempt, this is a configuration value error. Look up the documented bounds and confirm whether the setting is overridden by another environment or profile.

### 3.5. Schema Mismatch

An analysis error can arise because the schema registry or catalog does not match the actual data. For instance, a DSL references `event_time: Timestamp`, while the catalog records `event_time: String`.

Compare:

- The schema seen by the engine.
- The actual schema at the source.
- The schema version or registry subject.
- Inference and conversion rules.
- Metadata cache and refresh timing.

If a schema changes after the pipeline is compiled, the error may only surface during replanning or execution. Recording the schema version helps narrow down the cause.

## 4. Errors in the Planning Phase

After analysis, the engine typically creates a logical plan, then optimizes it and selects a physical plan. Planning errors occur when the engine cannot produce a valid execution plan or an optimization step fails to satisfy preconditions.

Common causes:

- No suitable operator or strategy exists.
- A connector does not support the requested operation.
- Required metadata, statistics, or partition information is missing.
- Planner parameters or resource limits are invalid.
- A rewrite cannot be applied due to semantics or capabilities.
- No execution path can be found that satisfies constraints.

### 4.1. Distinguishing Logical Plans from Physical Plans

A logical plan describes operations and data relationships. A physical plan chooses concrete implementations such as table scan, index scan, hash join, sort-merge join, or remote scan.

Logical plan example:

```text
Aggregate by customer_id
        |
Filter status = 'PAID'
        |
Scan orders
```

The physical plan might use an index scan and hash aggregate. If the database lacks an index, that normally does not make the query invalid; the optimizer can choose a table scan. However, if a connector does not implement a required operator, the planner may report that no execution strategy is available.

### 4.2. Reading "No Physical Operator" Messages

Example:

```text
PlanningException: no execution strategy for operation `MERGE` on source `legacy_csv`
```

Do not rush to change the `MERGE` syntax. Check:

1. Does connector `legacy_csv` support this operation?
2. Does the running connector version support it?
3. Does the operation require transactions, keys, or unconfigured capabilities?
4. Can the operation run in the engine layer instead of being pushed down?
5. Is there a safe supported alternative plan?

A "no strategy" message is usually a capability/planner issue, not necessarily a data error.

### 4.3. Reading Estimated Cardinality and Statistics

The optimizer uses statistics to estimate row counts, record width, selectivity, and cost. If estimates are far off, the plan can be suboptimal even when valid.

Example:

| Operator | Estimated rows | Actual rows |
| --- | ---: | ---: |
| Scan orders | 1,000,000 | 980,000 |
| Filter status = PAID | 12,000 | 410,000 |
| Join customers | 14,000 | 495,000 |

A filter estimate much lower than reality can lead the planner to choose a nested loop or allocate insufficient memory. Inspect stale statistics, histograms, data skew, column correlation, or parameter sensitivity.

### 4.4. Cost Estimates Are Not Runtime Guarantees

Cost is an internal estimate used to compare plans. Do not read `cost=1200` as 1,200 ms unless the engine explicitly defines the unit that way.

Consult the engine documentation to understand cost units, estimated rows, startup cost, and total cost. Only the actual plan reveals observed time, row counts, and resource usage.

### 4.5. A Rejected Rewrite Is Not Necessarily a Bug

The optimizer may decline to apply predicate pushdown or join reordering because it cannot prove semantic equivalence. Preserving the logical plan and choosing a different execution strategy may be the correct behavior.

If a plan is slow, investigate why a rewrite was not applied, but do not force-enable a rewrite when connector support, null semantics, or side-effect conditions are not met.

## 5. Errors in the Execution Phase

Execution begins when the engine actually runs operators, reads data, invokes connectors, processes records, and writes outputs. A specification can pass analysis and planning yet still fail when encountering real data or runtime environmental conditions.

Common error groups:

- Data conversion or validation failures.
- Missing files, tables, or objects.
- Permission denied or expired credentials.
- Network timeouts, connection resets, or service unavailability.
- Out of memory, disk full, spill failures, or quota exceeded.
- Task/worker failures, lost executors, or checkpoint failures.
- Deadlocks, lock timeouts, or transaction conflicts.
- Sink write failures or commit failures.

### 5.1. Data Errors Surfacing at Runtime

Example:

```sql
SELECT CAST(raw_amount AS DECIMAL(12, 2))
FROM imported_orders;
```

Analysis may accept the syntax and result type, but a record containing `raw_amount = 'unknown'` causes the cast to fail when that record is read.

Look for:

- Which partition, file, or record caused the failure.
- The input value after appropriate redaction.
- Source and target data types.
- Cast policy: fail, return null, quarantine, or skip.
- Number of records processed before the failure.

If the engine supports a safe cast, it may be used when business semantics allow. Do not turn every error into null, as that can hide corrupted data.

### 5.2. Connector and I/O Errors

A query may plan successfully yet fail at runtime to read a file because:

- The path resolved differently than expected.
- The file was moved or not yet published.
- The service account lacks permissions.
- Tokens or credentials expired.
- Network/DNS/TLS errors occurred.
- The remote endpoint is rate-limited or unavailable.

Read the cause chain and connector context. Distinguish path configuration errors from transient connectivity failures; the two cases require different fixes.

### 5.3. Resource Errors

`OutOfMemoryError`, `MemoryLimitExceeded`, `Disk quota exceeded`, or spill failures indicate that resources exceeded limits or could not be allocated further.

Inspect:

- Which operator holds large state or buffers.
- Peak memory, allocation rate, and GC behavior.
- Partition count and largest partition size.
- Whether there is data skew or an oversized join build side.
- Whether spill is enabled and temp storage has free space.
- Whether concurrency causes multiple queries to contend for the same resources.

Increasing heap or memory limits can be part of a solution, but first determine whether the plan generates unnecessary intermediate data.

### 5.4. Output Write and Commit Errors

If execution finishes processing data but the sink fails during commit, you must know whether output may have been partially written.

Key questions:

- Does the sink support transactions or atomic commits?
- Can it be retried without creating duplicates?
- At what point were checkpoints or offsets committed?
- Are there temporary outputs or staging files needing cleanup?
- Can the entire job be safely rerun?

Do not automatically retry a write operation without understanding idempotency and partial commit semantics.

## 6. The Same Issue Can Manifest Across Multiple Phases

A common case is schema inconsistency:

1. The parser reads `event_time`.
2. Analysis consults an outdated catalog and assumes the field has type Timestamp.
3. The planner builds a valid projection and window operator.
4. Runtime reads a new record where `event_time` is a malformed string.
5. Casting fails while processing a partition.

The failure phase is execution, but the root cause is schema drift or data violating the contract. Simply tuning retries or increasing timeouts will let the error recur.

Another example is a missing connector capability:

- Analysis accepts `MERGE` syntax.
- The planner finds no strategy for the current connector.
- Execution never starts.

This is a planning failure; hunting for bad records or reading runtime stack traces will not help much.

## 7. Reading Execution Plans to Locate Errors and Slowdowns

An execution plan is the map of operators the engine intends to run or has already run. When runtime errors or poor performance happen, the plan helps pinpoint which part is active.

Information to examine:

- Operator tree and parent/child relationships.
- Estimated rows and actual rows.
- Loop or invocation counts.
- Input and output rows/bytes.
- Join strategy, sort, aggregate, and exchange/shuffle.
- Actual time, wait time, and blocking behavior.
- Memory peak, spill, disk I/O, and network transfer.
- Which partition or task failed.

### 7.1. SQL EXPLAIN

`EXPLAIN` usually displays the estimated plan without executing the query. Example:

```sql
EXPLAIN
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Use it to understand the scan, filter, join, and aggregate choices the optimizer expects to make. Syntax and detail levels depend on the database.

### 7.2. SQL EXPLAIN ANALYZE

`EXPLAIN ANALYZE` or its equivalent typically runs the query and collects actual metrics. It helps compare estimated rows against actual rows and identify expensive operators.

Note: this statement may actually execute the operation. For DML, side-effecting functions, or heavy queries, use a safe environment and understand transaction semantics before running it.

### 7.3. Reading Plans Top-Down and Bottom-Up

Read from the root to understand the final output and stages; read from the leaves to see data sources and initial record volumes. For each node, ask:

- How many rows does it receive?
- How many rows does it emit?
- How much time/resources does it consume?
- Is there an unusual discrepancy between estimated and actual counts?
- Does the node spill, retry, or wait?

The node with the largest elapsed time is not always the root cause; it may simply be waiting on a child node or impacted by an upstream operator.

## 8. Reading Java Stack Traces and Java Stream Errors

Java Streams are generally lazy: intermediate operations such as `map` and `filter` only describe the pipeline; terminal operations such as `collect`, `toList`, `count`, or `reduce` trigger execution.

Example:

```java
Stream<Integer> parsed = rawValues.stream()
    .map(Integer::parseInt);

List<Integer> values = parsed.toList();
```

If a string cannot be parsed as a number, the exception appears on the `toList()` call line, even though the failing expression lives inside the `map` lambda.

When reading a stack trace:

1. Read the first exception type and message.
2. Check `Caused by` if the exception is wrapped.
3. Find the first frame belonging to application code.
4. Check which lambda or method reference is executing.
5. Identify the terminal operation that triggered the pipeline.
6. Locate the failing input record, if it can be safely reproduced.

Example:

```text
NumberFormatException: For input string: "unknown"
  at Integer.parseInt(...)
  at OrderMapper.lambda$parseAmounts$0(OrderMapper.java:42)
  at java.util.stream.ReferencePipeline$3$1.accept(...)
  at java.util.stream.ReferencePipeline.toList(...)
  at OrderMapper.parseAmounts(OrderMapper.java:45)
```

Frame `OrderMapper.java:42` is where the mapper invokes parsing; `toList()` triggers the pipeline at line 45. Do not conclude that `toList()` corrupted the data just because it appears in the outer application frame.

### 8.1. Parallel Streams Make Stack Traces Harder to Read

With `parallelStream()`, exceptions may originate from worker threads or be wrapped in another exception. Execution order is not fixed, and the first failing record can vary across runs.

When investigating, try reproducing with a sequential stream if the computation is pure and switching modes does not alter the relevant semantics. If the error occurs only in parallel mode, check shared mutable state, thread safety, race conditions, and combiner/collector contracts.

### 8.2. Lambdas Should Not Obscure Context

If an exception only states `Invalid value`, add safe context such as record ID, field name, source partition, or correlation ID. Do not log the entire record if it contains sensitive data.

## 9. Reading Errors in DSLs and Desired-State Configurations

DSLs and declarative configurations typically undergo multiple validation layers:

- Parsing the file and configuration schema.
- Resolving resource or extension IDs.
- Validating types, ranges, and cross-field relationships.
- Building a plan or dependency graph.
- Reconciling desired state against observed state.
- Calling APIs or executing actions.

Desired-state configuration example:

```yaml
service:
  replicas: 3
  image: registry.example/app:v2
```

Errors can occur at different stages:

| Phase | Error Example | Where to Check |
| --- | --- | --- |
| Parse | Bad YAML indentation or wrong scalar type | Line/column position, YAML syntax. |
| Analysis/validation | `replicas` must be a positive integer | Schema and constraints. |
| Planning | Resource dependency or provider not found | Registry, plugins, capabilities, and versions. |
| Execution/reconcile | API server rejects request or image pull fails | Permissions, endpoints, image, quota, and actual state. |

### 9.1. Desired State Differs from Observed State

In a reconciliation system, the desired configuration may be valid while the actual system fails to reach that state due to quotas, permissions, missing dependencies, or insufficient resources.

Distinguish:

- **Desired state:** the declared target state.
- **Observed state:** the state the system currently has.
- **Reconciliation result:** the outcome of attempting to move observed state toward desired state.

A status message like `3 replicas desired, 2 available` is not necessarily a parse or planner error. It indicates the controller has not yet converged. Inspect events, conditions, retry counts, and the reason why the resource is not ready.

### 9.2. Reconcile Loops Can Repeat

A controller may retry periodically. If the error is transient, retries may succeed; if the error is misconfiguration or missing permissions, continuous retries only create noise.

Inspect retry/backoff settings, last transition time, condition reasons, and event history to see whether the error is making progress or looping indefinitely.

## 10. Distinguishing Deterministic, Transient, and Systemic Errors

This classification determines whether to retry.

| Category | Characteristics | Examples | Typical Handling |
| --- | --- | --- | --- |
| Deterministic/input | Same input and conditions usually fail again | Syntax, type, invalid data cast | Fix source/schema/data; retries will not help. |
| Transient | May resolve on its own after a short interval | Brief network timeout, temporary throttling | Retry with backoff, caps, and idempotency. |
| Systemic/capacity | Multiple requests or tasks affected simultaneously | Disk full, exhausted pool, quota depleted | Fix dependency/resources; avoid retry storms. |
| Permission/configuration | Missing privileges or wrong configuration | Access denied, wrong endpoint | Fix policy/credentials/config; retry only after fixing. |
| Data-dependent | Fails only on specific records/partitions | Parsing an anomalous value | Isolate records, quarantine, or fix data. |

A timeout is not automatically transient. If the endpoint is wrong or the service is down, infinite retries solve nothing. Similarly, an `OutOfMemoryError` may require reducing load or fixing the plan rather than immediate retries.

## 11. Step-by-Step Error Investigation Workflow

When encountering a diagnostic, follow this sequence:

1. **Record the incident:** timestamp, request/job ID, engine version, and environment.
2. **Identify the phase:** analysis, planning, or execution.
3. **Read the code and location:** locate the specific source range or operator/task.
4. **Read the full cause chain:** identify the underlying exception and outer wrappers.
5. **Gather context:** schema version, connector, parameters, partition, and user/service identity.
6. **Minimize reproduction:** trim the query or fixture while preserving the failure.
7. **Check against the contract:** grammar, types, capabilities, resource limits, and side effects.
8. **Choose the remediation:** fix source, schema, plan, config, data, or environment.
9. **Verify:** rerun with the same input and inspect results/side effects.
10. **Document:** add a regression test or documentation if the error could recur.

Avoid changing multiple parameters at once. If you modify schema, indexes, timeouts, and parallelism simultaneously, it becomes very hard to tell which factor actually resolved the problem.

## 12. Using Logs, Metrics, and Traces to Complement Error Messages

An error message is usually only a single snapshot. Observability connects that event to the broader execution.

### 12.1. Logs

Logs should record contextual events:

- Timestamp and severity.
- Error code/category.
- Job/query/request ID.
- Operator, task, partition, or connector.
- Retry attempt and failure cause.
- Engine/connector version.
- Correlation or trace ID.

Logs must not record passwords, tokens, or full sensitive payloads. Use identifiers, field names, and redacted values when necessary.

### 12.2. Metrics

Metrics show whether an error is isolated or widespread:

- Error counts by phase and error code.
- Query/job failure rates.
- Retry counts and retry exhaustion.
- Task restarts and executor losses.
- Queue depth and backpressure.
- CPU, memory, GC, spill, disk, and network.
- Connector latency and connection pool wait time.
- Reconciliation success/failure and time-to-converge.

Counting errors by code is usually far more useful than grouping every exception into a single `failure` bucket.

### 12.3. Distributed Tracing

Traces can connect a request from the API through the planner, workers, connectors, and sink. Spans reveal where time is spent, which dependency is slow, and how errors propagate across services.

When investigating, use the trace ID from the diagnostic or log to open the right trace. Do not assume the longest span is the root cause if it is merely waiting on a downstream child span.

### 12.4. Correlation IDs Must Propagate End-to-End

A single query can spawn many tasks across multiple workers. If each worker logs only its local ID without a shared query/job ID, aggregating events becomes difficult. Maintain correlation IDs from specification intake through output emission.

## 13. Anti-Patterns When Reading Errors

| Anti-pattern | Why It Fails | Better Approach |
| --- | --- | --- |
| Reading only the first message line | Misses cause chain and context | Read error code, location, notes, and full wrapped causes. |
| Assuming all errors are runtime | Risks adjusting the wrong resource | Classify the failure phase first. |
| Immediately adding indexes on planner errors | Indexes cannot fix missing operators/capabilities | Read the plan and planner diagnostics. |
| Turning all cast errors into null | Masks corrupted data | Identify offending records, policies, and business rules. |
| Retrying every exception | Causes retry storms on deterministic errors | Classify transient vs. input vs. systemic failures. |
| Raising timeouts for every slow query | Hides bad cardinality or poor plans | Inspect actual plans, queues, and profiles. |
| Checking only one worker's logs | Loses distributed context | Use job IDs, trace IDs, and partition context. |
| Looking only at the deepest stack frame | May miss business-level causes | Read outer wrappers and context together. |
| Logging entire payloads | Risks data exposure | Redact and retain minimal diagnostic data. |
| Changing multiple variables at once | Prevents identifying the true cause | Make controlled changes and re-measure. |

## 14. End-to-End Example: Order Aggregation Query Failure

Query:

```sql
SELECT c.region, SUM(CAST(o.raw_amount AS DECIMAL(12, 2))) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID'
GROUP BY c.region;
```

Suppose the query passes analysis and planning but fails during execution:

```text
QueryExecutionException: stage 4 failed
  caused by DataConversionException:
  cannot cast value "unknown" to DECIMAL(12,2)
  source: orders/partition-17/record-8841
```

Analysis:

1. **Phase:** execution, because an operator is processing actual records.
2. **Operator:** cast inside the projection/aggregate input.
3. **Probable root cause:** `raw_amount` data violates the schema/contract.
4. **Context:** partition 17, record 8841.
5. **Not the direct cause:** join strategy or missing index, unless separate evidence indicates otherwise.

Remediation path:

- Confirm whether the record is valid under source rules.
- If `unknown` is valid data representing a missing amount, model that state explicitly.
- If it is corrupt data, quarantine it or fix it upstream.
- If business rules allow skipping records, record counts and audit logs; never drop silently.
- Add tests for conversion and edge-case data.
- Rerun on a small fixture to verify output and processed record counts.

If instead the query reported `column c.region does not exist`, that would be an analysis/name-resolution issue. If the planner reported that the connector does not support aggregate pushdown, that would be a planning/capability issue. The same query can yield different errors depending on the environment and phase.

## 15. When to Retry, Roll Back, or Stop?

The decision depends on the error category and side-effect state.

| Situation | Typically Appropriate Action |
| --- | --- |
| Parse/type/semantic error | Stop; fix the specification or schema. |
| Unsupported operator/capability | Choose a supported execution path or change the design. |
| Temporary network timeout before side effects | Retry with backoff and caps. |
| Sink timeout after sending commit | Verify commit/idempotency status before retrying. |
| Partial file output | Identify staging/atomic rename/cleanup; avoid arbitrary overwrites. |
| Invalid data record | Quarantine, fail, or handle per documented policy. |
| Resource exhaustion | Reduce concurrency, fix the plan, justify resource increases, or split the workload. |
| Permission denied | Fix permissions or identity; retry only after policy updates. |

Do not reflexively roll back or retry without knowing transaction boundaries. An external operation may have succeeded even though the client timed out.

## 16. Testing and Preventing Recurrence

Once you identify the root cause, translate your findings into appropriate tests:

- Parse error: test grammar and source ranges.
- Name/type error: test schemas, scopes, and type contracts.
- Planning error: test connector capabilities and logical-to-physical planning.
- Runtime data error: test boundary records, nulls, conversions, and malformed inputs.
- Resource failure: test limits, skew, and concurrency in a controlled environment.
- Retry/commit failure: test idempotency, partial commits, and recovery.
- Reconciliation failure: test desired/observed state, retry/backoff, and conditions.

### 16.1. Minimal Reproduction

A good reproduction contains:

- The minimal specification that still triggers the error.
- Relevant schemas and configurations.
- A small data fixture or redacted records.
- Engine/connector versions.
- Expected behavior and actual diagnostic output.

There is no need to attach full production datasets if a few synthetic records reproduce the failure.

### 16.2. Regression Tests

When fixing a bug, keep the fixture to verify the error does not return. For planner bugs, capture the logical plan, metadata conditions, and expected plan at an appropriate abstraction level. Avoid brittle tests tied too tightly to raw execution plan text formatting if that formatting is not a stable API.

### 16.3. Testing Observability

Verify that the error code, phase, correlation ID, and metrics are emitted when the failure occurs. A fixed bug that remains unobservable in production can still cause significant trouble if it recurs.

## 17. Checklist for Reading an Error Message

When encountering a new error, answer these questions:

1. What are the error code and phase?
2. Did the engine stop during analysis, planning, or execution?
3. Does the primary location point to source, schema, plan, or task?
4. Which specific object failed: field, function, operator, connector, partition, or sink?
5. What root error is in the cause chain?
6. Is the error deterministic, transient, data-dependent, or systemic?
7. Is there a schema, config, or version mismatch?
8. Are there execution plans, actual metrics, or traces to cross-check?
9. Have any side effects or partial commits already occurred?
10. Can a minimal reproduction and regression test be created?

## 18. Connection to Declarative Programming

In declarative programming, the author describes the desired result or state; the engine handles analysis, planning, and execution. Because many steps happen inside the engine, an error message must supply enough context for users to understand which part of the contract was violated.

Classifying errors by phase bridges three perspectives:

- **Specification:** are grammar, schema, types, constraints, and configuration valid?
- **Planning:** does the engine have a suitable execution strategy and a sound plan?
- **Operations:** do the data, dependencies, permissions, and resources permit execution?

Logs, metrics, traces, and execution plans supply supporting evidence for diagnostics. When error codes, phases, and correlation IDs are preserved end-to-end, operators can trace from an initial message directly to the operator, worker, and dependency actually causing the failure.

## Conclusion

Reading errors by analysis, planning, or execution phase pinpoints the right area to investigate. Analysis errors typically involve syntax, names, types, schemas, or constraints; planning errors involve logical/physical plans, statistics, and connector capabilities; execution errors involve real data, I/O, permissions, resources, workers, and sinks.

Read the error code, source location, context, and entire cause chain; distinguish failure phase from root cause; use execution plans, logs, metrics, and traces to verify; classify the error before retrying; and build a minimal reproduction and regression test. This approach reduces guesswork and preserves the correctness of declarative specifications in both development and production.
