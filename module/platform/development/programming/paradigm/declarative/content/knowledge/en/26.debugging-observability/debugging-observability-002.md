# Tracing Back from Incorrect Results to Input Data and Specification Conditions

## 1. Why Is Backward Tracing Needed?

In declarative programming, the author describes the desired result, relationship, or state. The engine chooses how to execute that specification. When a result is wrong, looking only at the declarative statement is often insufficient to identify the cause: the bug may lie in input data, type interpretation, a join operation, inference rules, missing constraints, or stale observed state.

Backward tracing starts from a specific incorrect result and walks back through transformations to determine:

- Which rows, events, facts, or states produced the result?
- Which conditions retained, filtered out, or transformed the data?
- Which specification version and configuration did the engine use?
- Which operator altered the counts or values?
- At which step did the incorrect result first appear?

The goal is to turn a broad observation like "the revenue report is wrong" into a verifiable path from the output back to the inputs and rules that produced it.

## 2. Identifying the Exact Type of Incorrect Result

Before opening logs or editing queries, classify the failure:

| Failure Type | Symptom | First Question |
| --- | --- | --- |
| Missing result | A row or entity that should exist is absent | Was it dropped by a filter, join, or source? |
| Extra result | A row is returned that should not be | Which condition allowed the row through? |
| Duplicate result | An entity appears multiple times | Did a join or source duplicate rows? |
| Wrong value | The row is right, but numbers or fields are wrong | Are the calculation, cast, or source data wrong? |
| Wrong order | The result set is right, but ordering is wrong | Is there an ORDER BY or deterministic tie-breaker? |
| Stale result | Output does not reflect recent changes | Are snapshots, caches, watermarks, or reconciliation lagging? |
| Unstable result | Same input produces changing output | Is there nondeterminism, clock drift, or undefined ordering? |

Classification guides you to the right evidence. A missing row requires tracing elimination conditions; an inflated sum requires inspecting join relationships and aggregate group membership.

## 3. Locking Down the Output Contract Before Tracing

Explicitly record expected output versus actual output:

- Identifying key of the result.
- Incorrect field or metric.
- Expected value and actual value.
- Applicable point in time or time window.
- Whether duplicates are allowed.
- Whether ordering is required.
- Whether the output is a snapshot, changelog, or current state.

Example:

~~~text
Output key: customer_id = C-42, month = 2026-11
Expected revenue: 12,500
Actual revenue:   18,750
Difference:        6,250
~~~

Do not start by reading entire log files. A specific output key and concrete discrepancy narrow the tracing scope.

## 4. Reproducing the Bug Under Identical Execution Conditions

A result can only be meaningfully compared if you know the conditions under which it was generated. Capture the execution envelope:

- Specification or query version.
- Schema version.
- Input snapshot, transaction ID, or source offsets.
- Engine, compiler, and connector versions.
- Runtime configuration and feature flags.
- Timezone, locale, and collation.
- Clock or event-time context.
- Bound parameters, redacted if sensitive.
- Optimizer/execution plan ID if available.

If a query ran on yesterday's snapshot and is compared against today's data, the discrepancy may simply come from newer data rather than a logic bug.

A reliable reproduction must preserve the same inputs and semantics, not merely copy the query text.

## 5. Distinguishing Data Lineage, Provenance, and Distributed Tracing

These three concepts are related but answer different questions:

| Concept | Question | Example |
| --- | --- | --- |
| Data lineage | Which sources and transformations did data pass through? | The revenue table is built from orders and payments |
| Data provenance | Exactly which inputs contributed to a specific output? | Which orders make up customer C-42's total? |
| Distributed tracing | Which services and components did a request traverse, and how long did it take? | API calls query service, database, and cache |

Lineage usually describes data flow at the dataset or operator level. Provenance drills down to the specific rows, events, facts, or input groups that produced an output. Distributed tracing describes the path and timing of execution across processes.

A good debugging system links all three using execution IDs, query IDs, and stable record identifiers.

## 6. Model for Tracing Output Back to Input

A query plan can be viewed as a dependency graph:

~~~text
Source A       Source B
    \             /
     \           /
       Join
         |
       Filter
         |
      Aggregate
         |
       Project
         |
        Output
~~~

When a value in Output is wrong, trace backward:

1. Identify the output row and group key.
2. Identify the operator directly producing the output.
3. Retrieve the input rows to that operator.
4. Check which conditions and computations the operator applied.
5. Continue tracing backward to the source records.

For a multi-branch pipeline, trace every branch contributing to the result. Inspecting only one source can miss the branch that duplicated or altered values.

## 7. Stable Identifiers Are the Foundation of Tracing

Each layer should preserve linkable identifiers:

- Request ID.
- Execution ID or query ID.
- Trace ID and span ID.
- Source table, partition, and offset.
- Primary key or event ID.
- Operator ID.
- Output key.
- Specification version.

Do not use row sequence numbers from a single scan as long-lived identifiers. Scan order can change when the optimizer picks a different plan or index, or when data is reorganized.

If a source lacks a primary key, establish a stable identity mechanism or a well-defined composite key.

## 8. Recording Reproducible Execution Context

A useful debug record might contain:

~~~json
{
  "executionId": "exec-8f21",
  "specificationId": "monthly-revenue",
  "specificationVersion": "17",
  "schemaVersion": "orders-v5",
  "snapshotId": "snapshot-2026-11-30",
  "engineVersion": "query-engine-4.2",
  "timezone": "Asia/Ho_Chi_Minh",
  "outputKey": {
    "customerId": "C-42",
    "month": "2026-11"
  }
}
~~~

This schema is illustrative. Avoid placing entire payloads or personal data in logs when an access-controlled reference or hash suffices to locate the snapshot.

## 9. Tracing Whether a Predicate Retained or Rejected a Row

Given a filter:

~~~sql
WHERE status = 'PAID'
  AND total >= 100
~~~

A row-level trace might record:

~~~text
row_id = O-104
status = PAID       -> TRUE
total >= 100        -> FALSE
filter result       -> REJECTED
~~~

This explains why the row does not appear. To debug a missing row, find the first condition that caused it to be excluded.

For an unexpected extra row, record which predicate evaluated to TRUE or which condition failed to run as expected.

You do not need to log every row in production. You can enable sampling, key-scoped debug mode, or rerun against a small snapshot.

## 10. Three-Valued SQL Logic in Predicate Traces

SQL predicates evaluate to TRUE, FALSE, or UNKNOWN. WHERE retains a row only when the result is TRUE.

Example:

~~~sql
WHERE cancelled_at IS NULL
  AND payment_status = 'PAID'
~~~

If payment_status is NULL:

~~~text
cancelled_at IS NULL       -> TRUE
payment_status = 'PAID'    -> UNKNOWN
TRUE AND UNKNOWN           -> UNKNOWN
WHERE decision             -> REJECTED
~~~

If a trace only logs "false", you lose the critical information that the condition was unknown due to NULL.

Predicate debugging must preserve truth values and nullability, especially when comparing SQL with Java or a two-valued Boolean DSL.

## 11. Tracing Implicit Casts and Type Coercion

An expression can look right yet evaluate on a different type than the author intended:

~~~sql
WHERE account_code = 42
~~~

If account_code is text, the database might cast the literal to text or cast the column to numeric depending on the dialect and type resolution rules. Those two behaviors differ in errors, index usage, and compared values.

The trace should reveal:

- Declared column type.
- Literal or parameter type.
- Inserted casts.
- Post-cast type.
- Comparison outcome.
- Error or overflow rules, if any.

If a local evaluator differs from a remote database, compare expressions after type resolution rather than comparing source text alone.

## 12. Tracing NULL, Missing, and Default Values

A field can be:

- Absent from the payload.
- Present with a null value.
- Assigned a default value by the schema or application.
- Coerced to null by an unsafe parse operation.

Traces must retain value origin:

~~~text
field = discount_rate
source = event payload
presence = MISSING
default applied = 0
effective value = 0
~~~

If a default value is injected at the ingestion layer, downstream consumers may be unable to distinguish missing original data from an actual 0 value.

Record explicitly where defaults are applied and under which schema version.

## 13. Tracing a JOIN Missing or Duplicating Rows

Joins are a common source of missing or inflated results:

~~~sql
SELECT o.id, p.payment_id
FROM orders AS o
JOIN payments AS p
  ON p.order_id = o.id;
~~~

For each order, examine:

- How many payments match?
- Are any rows unmatched?
- Do join keys contain nulls or implicit casts?
- Does the join condition use the right keys?
- Is the join one-to-one, one-to-many, or many-to-many?

An order with three payment records produces three joined rows. That is valid under join semantics, but wrong for reporting intent if the author assumed one payment per order.

Do not paper over duplicates with DISTINCT before understanding why the join produced them. DISTINCT can mask relationship bugs and drop valid data.

## 14. Using Cardinality to Spot Operators Skewing Row Counts

Record row counts at boundaries:

~~~text
Scan orders:       10,000
Filter orders:     2,000
Join customers:    2,000
Join payments:     2,450
Aggregate groups:    180
Output:              180
~~~

If row counts jump unexpectedly at a join, inspect key cardinality on both sides. If rows vanish before aggregation, examine filters and join types.

Counts must correspond to the same snapshot and plan. Counts collected across different runs can mislead you when data is changing.

## 15. Tracing Aggregates Back to Group Members

An aggregate output such as:

~~~text
customer_id = C-42
SUM(total) = 18,750
~~~

needs a way to identify the contributing rows:

~~~text
group key: C-42
member rows:
  O-101 -> 5,000
  O-102 -> 6,250
  O-103 -> 7,500
sum = 18,750
~~~

If the total is wrong, check:

- Were rows added or missing?
- Were rows multiplied by a join?
- Were NULLs ignored in SUM?
- Were casts or rounding applied?
- Were duplicate events summed twice?
- Was the group key normalized consistently?

For large datasets, you do not need to log every member list. You can use lineage tokens, audit tables, or recompute on a small subset filtered by output key.

## 16. Tracing COUNT, AVG, MIN, and DISTINCT

Different aggregates require different evidence:

| Aggregate | Trace Evidence to Inspect |
| --- | --- |
| COUNT(*) | Input row set after filters/joins |
| COUNT(column) | Rows with non-NULL values for that column |
| SUM | Values, numeric types, and every contributing row |
| AVG | Sum, count of included items, and NULL handling |
| MIN/MAX | Candidate values and extreme values |
| COUNT DISTINCT | Equality/collation rules and the set of unique values |

COUNT(*) and COUNT(column) differ when column contains NULLs. COUNT DISTINCT can differ between a database and Java if equality or collation rules diverge.

In SQL, SUM and AVG usually ignore NULL values; if all input values are NULL, the result may be NULL. A group with zero rows and a group with rows whose values are all NULL are also two distinct cases to separate when inspecting outputs.

## 17. Tracing GROUP BY and Group Keys

A row can land in the wrong group if group keys are normalized differently than expected:

- Whitespace trimming.
- Case folding.
- Unicode normalization.
- Timezone conversion.
- Numeric or string casts.
- Null grouping.

For example, customer_code values "c42", "C42", and "C42 " can collapse into one group or split into three depending on normalization and collation.

Traces should display both the original key value and the normalized key. If grouping is wrong, compare these two values before investigating SUM or COUNT.

## 18. Tracing ORDER BY, LIMIT, and Pagination

If the result set is right in content but wrong in which rows are selected, check:

- Is ORDER BY complete?
- Are there ties among rows?
- Does NULL ordering differ by dialect?
- Is LIMIT applied before or after filtering?
- Does pagination use a stable sort key?
- Did data change between pages?

ORDER BY created_at DESC does not produce a unique order if multiple rows share the same timestamp. When deterministic results are required, add a tie-breaker key such as id.

Traces must capture the plan and actual sort keys. Never infer order from physical table storage order.

## 19. Tracing Time and Snapshots

Wrong results by day or month often involve:

- Event time versus processing time.
- Session or database timezone.
- Inclusive/exclusive time boundaries.
- Timestamp precision.
- Snapshot isolation.
- Late events or watermarks.

For time-range conditions, record values after timezone conversion:

~~~text
input timestamp: 2026-11-30T17:30:00Z
business timezone: Asia/Ho_Chi_Minh
local timestamp: 2026-12-01T00:30:00+07:00
reporting month: 2026-12
~~~

If a report uses UTC while users expect local dates, rows may fall into a different month even though arithmetic is bug-free.

## 20. Using EXPLAIN to See How the Engine Executes a Specification

EXPLAIN reveals the plan chosen by the optimizer:

~~~sql
EXPLAIN
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Look for:

- Scan type and source.
- Pushed predicates.
- Residual filters.
- Join order and join type.
- Estimated rows.
- Aggregate strategy.
- Sort, limit, and exchange operators.
- Partition pruning or index access.

A logical query describes semantics; the physical plan shows how the engine expects to realize those semantics.

## 21. EXPLAIN ANALYZE and Actual Metrics

EXPLAIN ANALYZE typically executes the query and reports actual rows, timing, or operator statistics depending on the database.

Compare:

~~~text
Operator             Estimated rows    Actual rows
Scan orders              100,000          900,000
Filter paid               20,000           18,000
Join customer             20,000           18,000
~~~

Large gaps between estimated and actual counts can cause the optimizer to pick poor plans. They can also indicate stale statistics or skewed data distributions.

EXPLAIN ANALYZE can actually execute the query and generate load. For functions with side effects or data-modifying statements, run it only when you understand the behavior and environment.

## 22. Query IDs and Database Diagnostics

Propagating a query ID from the application to the database links:

- Request logs.
- Application traces.
- Database statement logs.
- Query plans.
- Slow query reports.
- Lock/wait events.

If the database generates its own query ID, store the mapping between the application execution ID and the database query ID.

Sensitive parameters should be redacted. When reproduction is needed, store references to encrypted parameter sets or safe fixtures rather than logging secrets directly.

## 23. Tracing Java Stream Pipelines

A Java Stream is a lazy pipeline. Intermediate operations normally execute only when a terminal operation pulls data:

~~~java
List<Order> result = orders.stream()
    .filter(Order::isPaid)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .map(this::toSummary)
    .toList();
~~~

When output is missing rows, inspect each stage:

- Does the source contain the order?
- What does isPaid return?
- Does comparing total use the right type and scale?
- Does map return null or drop fields?
- Does the terminal operation limit the result?

You can debug with breakpoints inside predicates/mappers or run individual stages on a small fixture.

## 24. Be Careful Using peek for Debugging

peek can help observe elements flowing through a pipeline:

~~~java
orders.stream()
    .peek(order -> log.debug("source id={}", order.id()))
    .filter(Order::isPaid)
    .peek(order -> log.debug("paid id={}", order.id()))
    .toList();
~~~

However, do not rely on peek for business logic or mandatory side effects. Pipelines can short-circuit, some stages may not be evaluated as a reader expects, and per-element logging can significantly alter timing.

For hard-to-reproduce bugs, prefer breakpoints, test fixtures, bounded wrapper instrumentation, or pure evaluators callable standalone.

## 25. Checking Predicates and Comparators in Java

A predicate should have dedicated tests for:

- Boundary values.
- Nulls.
- Numeric types and precision.
- Timezones.
- Enums and unknown states.
- Missing or malformed data.

Comparators also require consistency checks: if a < b and b < c then a < c; if two elements compare equal, is a tie-breaker defined?

If a pipeline uses parallelStream, do not assume execution order or log order matches a sequential stream. Side effects touching shared state can introduce race conditions.

## 26. Tracing Logical Results with Proof Trees

In logic programming, a result is derived from facts and rules. A proof tree shows which premises yielded a conclusion:

~~~text
eligible(alice)
       |
       +---- employee(alice)
       |
       +---- trained(alice)
       |
       +---- available(alice, MON)
~~~

If a conclusion is wrong, trace back through each fact:

- Which source supplied the fact?
- Is there a version or effective timestamp?
- Which rule was applied?
- Are there alternative derivation branches?
- Does a negated fact actually hold false, or was it merely not found?

A proof tree explains why a conclusion was derived. It does not by itself prove that the source data is accurate.

## 27. Closed-World vs. Open-World Assumptions in Logic Tracing

Under a closed-world assumption, a fact absent from the knowledge base is usually treated as false for query purposes.

Under an open-world assumption, not finding a fact only means it is unknown. It does not prove the proposition false.

Example:

~~~text
trained(alice) not found
~~~

This does not necessarily mean Alice is untrained if the source dataset has not synced yet.

When debugging rules, document whether the system uses a closed-world or open-world assumption, along with the completeness of the fact sources.

## 28. Tracing Which Rule Fired

A rule engine should emit trace records containing:

- Rule ID and version.
- Matched input facts.
- Variable bindings within the rule.
- Guard conditions.
- Derived conclusions.
- Retracted facts or conclusions, if any.

Example:

~~~text
Rule: R-ELIGIBLE-03
Bindings:
  person = ALICE
  shift = MON
Matched:
  trained(ALICE) = true
  available(ALICE, MON) = true
Derived:
  eligible(ALICE, MON)
~~~

If an ineligible person still appears, check whether another rule can derive the same conclusion and which rule priority or conflict resolution applied.

## 29. Negative Conditions and Absence of Evidence

Negative conditions can be subtle to trace:

~~~text
eligible(Person) if employee(Person)
  and not blocked(Person)
~~~

If blocked(Person) is absent from data, the rule may conclude eligible depending on engine semantics. Yet if the blocked source is out of sync, that conclusion may conflict with reality.

Traces should distinguish:

- Fact blocked was checked and absent in the snapshot.
- The source was never read.
- The source returned an error.
- The source has not finished syncing.

Never silently turn a source read failure into "fact absent".

## 30. Tracing Constraint Solvers Using Model and Constraint IDs

A solver normally returns an assignment satisfying constraints. When the result violates business intent, inspect:

- Which decision variables were returned?
- Are variable domains accurate?
- Which constraints attach to each decision?
- Were those constraints enabled in this scenario?
- Do auxiliary variables affect the encoding?
- Were objectives and tie-breakers applied?

A valid model only proves it satisfies the model sent to the solver. It does not prove the model includes every business rule.

Attaching constraint IDs to source locations lets you trace from an invalid assignment back to the exact DSL or policy line.

## 31. Model Witnesses and Counterexamples

If a result is claimed valid yet violates an invariant, preserve the model witness:

~~~text
assigned[MON] = AN
available[AN, MON] = false
~~~

This is a counterexample to the invariant "an assigned worker must be available".

An independent evaluator can validate models:

~~~text
for each returned assignment:
  assert all business invariants hold
~~~

If the solver returns a model violating an invariant, the bug may lie in encoding, domains, result mapping, or the evaluator itself. If the model satisfies all encoded constraints, the specification likely omits or misstates a constraint.

## 32. Tracing UNSAT with Unsat Cores

When no solution exists, an unsat core can identify a subset of constraints sufficient to create a contradiction:

~~~text
C-AVAIL-01: An unavailable on Monday
C-MANDATORY-02: An must work Monday
~~~

The core narrows down the cause, though it is not necessarily minimal and does not automatically decide which requirement should change.

Link every constraint to:

- A stable ID.
- Business description.
- Source file and line.
- Owner.
- Version.
- Scenario or feature flag.

A domain owner can then decide whether to fix data, adjust requirements, or revise policy.

## 33. Tracing Objectives and Optimal Solutions

If the solver returns an unexpected solution, inspect:

- Was the objective included in the model?
- Is minimize versus maximize oriented correctly?
- Do units and weights share a consistent scale?
- Are there priority/lexicographic objectives?
- Did the solver prove optimality or merely return an incumbent?
- Do multiple solutions share the same objective value?

Record the objective value, best bound, and optimality status if provided by the solver. Do not assume the first returned solution is optimal.

## 34. Tracing Source Maps in a DSL

When a DSL compiles to an IR or plan, maintain mappings:

~~~text
DSL source span
      |
      v
AST node
      |
      v
Typed IR node
      |
      v
Logical operator
      |
      v
Physical operator
~~~

If a predicate fails in the physical plan, source maps let you display the original DSL expression, file, and line.

Mappings must survive normalization, inlining, rewriting, and lowering. An operator synthesized from multiple source expressions should retain the set of source locations rather than a single arbitrary one.

## 35. Tracing After Optimizer Rewrites

An optimizer may:

- Push filters down to scans.
- Reorder joins.
- Merge or split projections.
- Eliminate redundant expressions.
- Select indexes or connector pushdowns.
- Convert aggregates into incremental plans.

When results are wrong, compare:

1. Source specification.
2. Logical plan before optimization.
3. Logical plan after optimization.
4. Physical plan.
5. Actual query or request sent to the backend.

If the pre-optimization plan is right but the post-rewrite plan is wrong, suspect the optimizer or backend semantics. If both are wrong, inspect the source specification and data first.

## 36. Tracing Desired-State Reconciliation

In a desired-state system, the controller compares desired state against observed state:

~~~text
Desired specification ---> Reconciliation ---> Planned actions ---> External system
                                  ^                                      |
                                  |                                      v
                                  +------------- Observed state <--------+
                                  |
                                  v
                           Status/conditions
~~~

Observed state is read from the external system and fed into reconciliation; planned actions are sent back to that system. The controller also publishes status/conditions from comparing desired versus observed state. After the target system changes, the controller re-reads observed state on the next cycle.

If a resource fails to reach its desired state, the trace should show:

- Which spec generation is being processed?
- What observed state did the controller read?
- What differences were detected?
- Which actions were planned?
- What did the external API return?
- Did the next reconciliation observe the change?

A stale status may not reflect a newer spec. Compare the spec generation against the observed generation or reconciled version.

## 37. Desired State: Distinguishing Drift from Specification Errors

Example:

~~~text
Desired replicas = 4
Observed replicas = 2
~~~

This could be:

- Drift caused by manual operator changes.
- Controller has not run yet.
- Controller ran, but the external API failed.
- Resource is still initializing.
- Policy or quota blocks increasing replicas.
- New spec generation has not been reconciled yet.

When observed state differs from desired state, do not immediately assume the specification is wrong. Trace reconciliation actions and target system responses.

## 38. Desired State: Idempotency and Reconcile Loops

Reconciliation usually runs repeatedly. Identical desired and observed states should yield consistent plans, and previously succeeded actions should not be reapplied harmfully.

Traces should record:

- Reconcile ID.
- Resource key.
- Desired generation.
- Observed resource version.
- Planned operation.
- Operation result.
- Retry count and error category.
- Updated condition/status.

If every reconciliation creates a brand-new resource, identity keys or idempotency logic may be broken.

## 39. Tracing Event-Time and Stream Outputs

For streaming queries, incorrect output can stem from:

- Duplicate or lost events.
- Mis-parsed event timestamps.
- Watermarks advancing too quickly.
- Dropped late events.
- Wrong window boundaries.
- Premature state cleanup.
- Upsert changelogs summed as appends by a consumer.

A trace for a window output should link:

- Window start/end.
- Group key.
- Source partition/offset or event ID.
- Event time and ingestion time.
- Watermark at emission time.
- Trigger type.
- Output mode (append/upsert/retract).

If results change after corrections, consumers must recognize updates for the same key rather than treating them as new transactions.

## 40. Distributed Tracing: Linking Requests Across Services

A distributed trace typically consists of multiple spans:

~~~text
HTTP request
   |
   +-- API handler
   |
   +-- DSL compiler
   |
   +-- Query engine
   |      |
   |      +-- Database
   |      |
   |      +-- Remote connector
   |
   +-- Result serializer
~~~

Trace context connects spans belonging to the same request. Each span should carry an operation name, duration, status, and helpful attributes such as query ID or operator ID.

Distributed traces show where a request went and where it slowed down. They do not by themselves prove which rows produced a result; link traces with data lineage or provenance.

## 41. Logs, Metrics, and Traces Complement Each Other

| Signal | Answers | Example |
| --- | --- | --- |
| Logs | Did a specific event or error occur? | Predicate evaluation failed |
| Metrics | How often and at what scale does an issue occur? | Rejected rows spiked |
| Traces | Where did an execution go and how long did it take? | Connector span accounted for 80% of latency |
| Lineage/provenance | Which data produced the result? | Which source IDs belong to an output group |

Do not substitute one telemetry signal for all others. Metrics reveal trends but are rarely enough to pinpoint a culprit row; detailed logs locate rows but are hard to aggregate into trends.

## 42. Designing Useful Spans and Attributes

An operator span can record:

~~~text
span.name = "aggregate.customer_revenue"
execution.id = "exec-8f21"
operator.id = "agg-07"
input.rows = 2450
output.rows = 180
duration.ms = 42
spec.version = "17"
~~~

Attributes should have controlled cardinality. Never put customer IDs or raw SQL parameters into metric labels, as that can spawn millions of time series and leak data.

When you need to look up a specific customer, use access-controlled logs or trace events rather than metric labels.

## 43. Sampling and Debug Mode

Recording full row-level traces in production is typically resource-intensive and may contain sensitive data.

Strategies:

- Request-based sampling.
- Error-based sampling.
- Debug mode scoped by execution ID.
- Storing only lineage tokens for key outputs.
- Recording aggregate counts by default and row details on demand.
- Capping record counts and retention periods.

Debug mode should have a TTL, storage caps, and access controls. Avoid leaving full-data tracing enabled for long periods.

## 44. Correlation IDs Do Not Prove Causality

Two logs sharing a correlation ID usually belong to the same request or execution context. That alone does not prove a specific record caused an incorrect output.

To prove data contribution, you need:

- Source identity.
- Operator lineage.
- Join/group membership.
- Predicate outcomes or transformation evidence.
- Version and snapshot context.

Correlation helps locate related events. Provenance proves data relationships.

## 45. Narrowing Bugs by Bisecting the Pipeline

When a pipeline has many operators, use binary isolation:

1. Compare intermediate output mid-pipeline against expected intermediate results.
2. Determine whether the first half or second half first diverges.
3. Keep halving the suspect region.
4. Stop at the first operator that corrupts the result.

Example:

~~~text
Source -> Filter -> Join -> Aggregate -> Project
                 ^
       output after Join is already wrong
~~~

There is no need to debug Project or Aggregate before fixing the identified Join error.

This technique works best when operators can be rerun against the same snapshot or intermediate results are captured.

## 46. Creating a Minimal Reproduction

Once the faulty region is isolated, minimize the dataset while keeping the failure condition intact:

- Retain only relevant source rows.
- Keep duplicates or NULLs triggering the bug.
- Keep relevant join keys.
- Preserve exact schemas and types.
- Preserve timezones and timestamp boundaries.
- Preserve specification versions.

A small reproduction is easy to read, runs quickly, and can become a regression test.

Do not delete duplicates or normalize data before understanding whether they are the root cause.

## 47. Using Differential Execution to Spot Discrepancies

If two equivalent execution paths exist, compare them on the same input:

~~~text
Same input snapshot
       |
       +------------------+
       |                  |
       v                  v
Reference evaluator   Optimized engine
       |                  |
       v                  v
Expected output       Actual output
       |                  |
       +---------+--------+
                 |
                 v
          Compare by key
~~~

Examples:

- Query before and after optimizer rewrites.
- SQL backend and Java evaluator.
- DSL interpreter and compiled backend.
- Desired-state planner and reference diff implementation.

Compare by key and duplicate/ordering semantics. Comparing row counts alone can miss two distinct sets that happen to have equal cardinality.

## 48. Building Regression Tests from the Trace Path

Once the cause is found:

1. Retain the minimal failing input.
2. Record expected output or invariants.
3. Record relevant specification/schema versions.
4. Run the test through the public execution path.
5. Verify both output and essential diagnostics.
6. Keep the test after fixing to prevent recurrence.

Tests should validate business behavior. Avoid locking down an entire physical plan if the optimizer is allowed to change plans while preserving semantics.

## 49. Debug by Hypothesis, Not Random Log Reading

Each investigation cycle should include:

- Observation: what is wrong and what evidence confirms it?
- Hypothesis: which operator, input, or condition could cause it?
- Discriminating test: what data or trace can falsify the hypothesis?
- Result: was the hypothesis confirmed or eliminated?
- Next step: which area should be narrowed next?

Example:

~~~text
Observation:
  revenue is 25% too high

Hypothesis:
  one-to-many join duplicates order totals

Test:
  compare order IDs and payment match counts before aggregation

Evidence:
  some orders have 2 payment rows
~~~

A good hypothesis can be falsified by a clear test.

## 50. Common Observability Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Logging only final output | Unknown which operator erred | Attach operator IDs and intermediate counts |
| Omitting snapshots/versions | Cannot reproduce | Record the execution envelope |
| Using row numbers as identity | Trace breaks when plan changes | Use stable keys |
| Logging only TRUE/FALSE | Loses UNKNOWN state | Record SQL truth values |
| Logging full payloads | Data leakage and high cost | Redact, sample, use references |
| Using DISTINCT to hide duplicates | Masks join bugs | Check cardinality and join keys |
| Viewing only distributed traces | Knows latency, not source rows | Link provenance |
| Trusting solver models blindly | Constraints may be missing | Verify invariants independently |
| Treating desired/observed mismatch as spec error | Misses controller or external API failures | Trace reconciliation |
| Using side-effecting peek | Debugging alters behavior | Use breakpoints or pure instrumentation |

## 51. Protecting Data in Traces and Provenance

Row-level provenance can contain personal data, financial data, or internal rules.

Design requires:

- Redacting or tokenizing sensitive fields.
- Scoping access permissions by execution and dataset.
- Setting retention limits.
- Auditing debug data access.
- Avoiding logging secrets or credentials.
- Separating tracing metadata from payloads where possible.
- Deleting or anonymizing according to data policy.

An output can be traced using source IDs and snapshot references without copying raw payloads into logs.

## 52. End-to-End Tracing Workflow

A workflow applicable to SQL, Java Streams, logic engines, constraints, and desired state:

1. Record the output key, expected value, and actual value.
2. Capture execution ID, specification version, and input snapshot.
3. Classify as missing, extra, duplicate, wrong value, stale, or wrong order.
4. Inspect the logical/physical plan or reconciliation plan.
5. Measure cardinality at operator boundaries.
6. Trace backward from output to member rows, events, facts, or observed state.
7. Check predicates, types, NULLs, time, and join semantics.
8. Pinpoint the first operator causing divergence.
9. Create a minimal reproduction and differential test.
10. Fix the specification, data, or engine at the actual cause.
11. Add a regression test and retain necessary execution evidence.

Do not change multiple layers simultaneously. Editing the query, data, and optimizer together makes it hard to identify which change actually resolved the bug.

## 53. End-to-End Example: Revenue Doubled by a JOIN

### Specification

Requirement: calculate total revenue of paid orders per customer:

~~~sql
SELECT
    o.customer_id,
    SUM(o.total) AS revenue
FROM orders AS o
JOIN payments AS p
  ON p.order_id = o.id
WHERE p.status = 'SUCCEEDED'
GROUP BY o.customer_id;
~~~

### Input Data

~~~text
orders:
id    customer_id    total
O-1   C-42            100
O-2   C-42            200

payments:
payment_id    order_id    status
P-1           O-1         SUCCEEDED
P-2           O-1         SUCCEEDED
P-3           O-2         SUCCEEDED
~~~

### Expected Result per Business Intent

If each order should be counted once when it has at least one successful payment:

~~~text
C-42 -> 300
~~~

### Actual Result

The join produces:

~~~text
O-1, 100, P-1
O-1, 100, P-2
O-2, 200, P-3
~~~

SUM(o.total) becomes 400 because O-1 is multiplied into two rows.

### Trace Evidence

- Source orders has two orders.
- Source payments has two successful payments for O-1.
- Join key order_id forms a one-to-many relationship.
- Aggregate sums total over the joined rows.
- Divergence starts at the join, not at SUM.

### Fixing the Specification to Match Intent

If you only need to check for the existence of a successful payment, use EXISTS:

~~~sql
SELECT
    o.customer_id,
    SUM(o.total) AS revenue
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM payments AS p
    WHERE p.order_id = o.id
      AND p.status = 'SUCCEEDED'
)
GROUP BY o.customer_id;
~~~

Now each order contributes once. If the business truly intends to count per payment, define revenue by payment amount and specify partial/refund rules rather than summing order total repeatedly per payment.

## 54. Trace Review Checklist

Before concluding a root cause, verify:

- Are the output key and expected result clear?
- Do execution ID and snapshot match?
- Are specification/schema/engine versions recorded?
- Are stable source IDs preserved through the pipeline?
- Have all input branches been traced?
- Do predicate traces distinguish TRUE/FALSE/UNKNOWN?
- Are type coercions, NULLs, missing values, and defaults recorded?
- Are join cardinality and group membership verified?
- Are timezones, event times, watermarks, and snapshots aligned?
- Does the optimized plan differ from the logical specification?
- Do rule/constraint IDs map back to source locations?
- Does desired generation match observed generation?
- Do traces link requests across services?
- Does provenance prove input contribution?
- Do a minimal reproduction and regression test exist?
- Do logs avoid exposing sensitive data?

## Conclusion

Tracing an incorrect result requires moving from a specific output back to the inputs and conditions that produced it. Pin the snapshot and specification version, find the first operator distorting cardinality or values, and leverage lineage, provenance, query plans, proof trees, solver diagnostics, or reconciliation traces as appropriate for the engine.

Distributed tracing shows where a request traveled; data lineage shows where datasets came from; provenance identifies which rows, events, or facts contributed to an output. Combining these traces with predicate truth values, type resolution, join membership, aggregate inputs, and source maps leads to evidence-backed root causes. Once fixed, keep a minimal reproduction and regression test so correctness holds across future changes to specifications and execution plans.
