# Distinguishing Specification Errors, Data Errors, Tool Errors, and False Assumptions

When a declarative program returns an unexpected result, the cause does not necessarily sit in the query or configuration snippet you just wrote. The result may be wrong because business requirements were specified incompletely or inconsistently; input data is wrong, missing, or stale; the engine, compiler, or execution tool has a bug; or the author relied on an invalid assumption about data types, ordering, purity, time, or system state.

These four root-cause categories often produce identical symptoms. An SQL query returning zero orders could stem from a wrong filter, NULL values in a column, unexpected collation, or reading a lagging database replica. A Java Stream dropping elements could stem from a faulty predicate, missing source data, unsafe shared state, or falsely assuming parallel streams preserve completion order. A constraint solver reporting no solution could stem from genuinely conflicting requirements, out-of-domain inputs, mismatched units, or mistaking a timeout for infeasibility.

Effective debugging starts by pinning down what was observed, what was expected, and what evidence separates competing hypotheses. This article explains how to classify these four error sources, follow a layered investigation process across declarative systems, leverage logs/metrics/traces/plans to inspect engines, minimize reproductions, and document verifiable conclusions.

## 1. Four Root-Cause Categories to Distinguish

Use these four categories to guide investigations:

| Category | Nature | Diagnostic Question |
|---|---|---|
| Specification error | Conditions, rules, or desired results are specified wrongly, incompletely, or inconsistently | Is the system doing exactly what was written, while what was written disagrees with business intent? |
| Data error | Inputs are wrong, missing, duplicated, stale, mistyped, or violate data contracts | Did the engine receive the right data and right data version? |
| Tool/engine error | Parser, compiler, optimizer, runtime, connector, database, or tool config behaves wrongly | Given identical spec and inputs, did the tool honor its documented semantics? |
| False assumption | An implicit premise about types, order, time, state, or side effects does not hold | What are we assuming without evidence or contractual guarantees? |

### 1.1. Classify Causes, Not Symptoms

Messages like timeout, no rows returned, unsatisfied, or NullPointerException are symptoms. They do not uniquely identify the error category. For instance, a timeout might reflect a slow tool, unusually large data, a non-selective specification, or a false assumption about cardinality.

### 1.2. An Incident Can Involve Multiple Causes

A column believed to be NOT NULL containing NULL may be a data error. If an optimizer trusts stale NOT NULL metadata and eliminates a null check, there is also a tool or metadata contract error. If developers merely "assumed" the column was non-null without schema enforcement, a false assumption is involved too.

Avoid forcing every incident into a single label prematurely. Record direct causes, contributing conditions, and the control gaps that let the issue slip through.

## 2. Start with Expected and Actual

Before reading code or editing queries, write down explicitly:

- **Expected:** what output must appear per requirements?
- **Actual:** what output actually appeared?
- **Input:** which data, schemas, configs, and contexts were used?
- **Execution:** which engine, version, optimizer passes, and execution mode ran?
- **Observation:** where was the result observed—logs, database, API, dashboard, or system state?

Example:

~~~text
Expected:
Orders with status READY and total > 0 appear in the processing list.

Actual:
Order O-1042 does not appear.

Input evidence:
O-1042 has status = READY, total = 250000.

Execution evidence:
Query ran on read replica at 10:04 UTC, service version 3.8.

Observation:
Query returned 0 rows for order_id O-1042.
~~~

Writing this down prevents altering expressions before knowing whether the data even reached the engine.

### 2.1. Expected Must Come from an Authoritative Contract

When two business documents describe conflicting rules, do not pick whichever is convenient. Identify the rule owner, contract version, and effective date. "I think the system should work that way" is not a strong enough oracle.

### 2.2. Actual Must Be Measured at the Right Boundary

A dashboard might refresh slowly; an API might cache responses; a database might query a replica. Measure outputs directly at the boundary where the failure is suspected, while recording intermediate layers.

## 3. Specification Errors: The System Obeys the Code, Yet Violates Intent

Specification errors arise when declarative expressions fail to reflect business requirements or technical contracts.

Common forms:

- Missing or extra conditions.
- Using AND instead of OR, or vice versa.
- Confusing > with >=.
- Forgetting NULL cases.
- Mixing up inclusive/exclusive boundaries.
- Mixing up units, currencies, or timezones.
- Overlooking duplicates or ordering.
- Undefined precedence rules.
- Contradictory constraints.
- Incompletely declared desired states.

### 3.1. Example: Wrong Boundary Operator

Requirement: orders totaling 100,000 or more qualify for review. Specification written:

~~~sql
WHERE total > 100000
~~~

Orders of exactly 100,000 get excluded. The database executes the query faithfully; the bug is writing > instead of >= in the specification.

### 3.2. Example: Confusing AND and OR

Requirement: process orders if the customer is VIP or holds a valid coupon. Specification:

~~~text
isVip AND hasValidCoupon
~~~

requires both conditions to be true simultaneously. If either condition suffices, the right expression is OR. This is a specification logic bug, not an optimizer bug.

### 3.3. Example: Specification Missing a NULL Policy

Requirement says "select confirmed orders only", without defining whether NULL status means unconfirmed, unknown, or corrupt data. SQL status = 'CONFIRMED' excludes NULL rows because the comparison evaluates to UNKNOWN. That follows SQL rules, yet may leave the business question unresolved.

### 3.4. Example: Contradictory Specifications

~~~text
quantity >= 1
quantity <= 0
~~~

No quantity satisfies both conditions. A solver reporting infeasible accurately reflects a contradictory specification.

### 3.5. Confirming Specification Errors

1. Rewrite the requirement in plain business prose independent of query syntax.
2. Construct small examples right on boundaries.
3. Compute expected results by hand or via approved decision tables.
4. Compare business conditions against the actual AST, query, or config.
5. Clarify ambiguous phrasing with the domain owner.

Never tweak specifications solely to fit current output. Prove which output is right under the contract.

## 4. Data Errors: Right Specification, Contract-Violating Inputs

Data can fail contracts in many ways:

- Missing records or missing fields.
- NULLs where fields are assumed required.
- Duplicate keys or duplicate events.
- Out-of-domain values.
- Inconsistent encoding or normalization.
- Wrong timezone timestamps or clock skew.
- Inconsistent units.
- Stale data or lagging replicas.
- Schema drift between producers and consumers.
- Late or out-of-order events.

### 4.1. Inspecting Data at Sources and Post-Transformations

Do not inspect only the final table. Trace:

1. What did the producer emit?
2. What did ingestion receive?
3. How did parsers/schemas transform it?
4. Did transformations drop or alter values?
5. What did the sink write?

If 10,000 events shrink to 9,800, find which exact step dropped 200 events and why.

### 4.2. Checking Data Quality with Invariants

Example:

~~~sql
SELECT COUNT(*) AS invalid_count
FROM orders
WHERE order_id IS NULL
   OR total < 0
   OR status NOT IN ('READY', 'PENDING', 'CANCELLED');
~~~

This query illustrates validation only. If status is nullable, NOT IN alone will not catch NULL rows due to SQL UNKNOWN semantics; add OR status IS NULL if NULLs must be counted.

### 4.3. Reconciling Counts and Keys

Useful checks:

- Counts by partition or time window.
- Distinct key counts.
- NULL counts per field.
- Duplicates by business key.
- Min/max timestamps.
- Rejected record counts.
- Dead-letter queue counts.
- Batch checksums or aggregates.

Matching total counts do not prove datasets are identical. One record can vanish while another duplicates. Combine counts with keys, checksums, and value distributions.

### 4.4. Distinguishing Bad Data from Late Data

An event absent at query time may still be in flight rather than lost. In streaming systems, examine event time, ingestion time, watermarks, and allowed lateness before declaring data loss.

## 5. Tool Errors: Parsers, Compilers, Optimizers, and Runtimes

Tool errors happen when technical infrastructure breaks its contract.

Examples:

- Parsers rejecting valid syntax.
- Compilers emitting wrong expressions.
- Optimizers applying non-equivalent rewrites.
- Runtimes mishandling parallel execution.
- Connectors dropping fields.
- Database engines returning wrong results due to bugs.
- Schema registries serving wrong schema versions.
- Tools running unexpected configurations or versions.

### 5.1. Separating Application Bugs from Engine Bugs

Build the smallest standalone reproduction possible. If a query fails in production yet passes on a tiny fixture, compare schemas, data, configs, and execution plans. If the exact same query, snapshot, and context yield different outputs between optimized and unoptimized execution, suspicion falls heavily on the optimizer.

### 5.2. Checking Versions and Configuration

Record:

- Application build/version.
- Database/engine version.
- Driver and connector versions.
- Optimizer flags.
- SQL dialect or DSL version.
- Schema version.
- Timezone/locale.
- Execution mode (sequential/parallel, batch/stream).

A bug fixed in a newer release still bites if an environment runs an older binary.

### 5.3. Reproducing via Simpler Execution Paths

When suspecting the optimizer:

- Run the same expression with optimizations disabled if supported.
- Compare execution plans.
- Disable individual rewrite passes.
- Run a reference evaluator.
- Reduce the query to the single suspect transformation.

If two paths diverge on identical inputs and semantics, that is strong evidence of a compiler/optimizer bug.

### 5.4. Distinguishing Tool Bugs from Designed Limits

Timeouts, memory limits, unsupported operators, or rate limits can represent proper configured behavior. Call it a bug only when the tool violates its contract or documented guarantees. When demands exceed designed limits, the issue may lie in specifications, sizing, or assumptions.

## 6. False Assumptions: Unverified Implicit Premises

False assumptions are often hardest to spot because they never appear explicitly in queries or code.

Examples:

- "This field is never NULL."
- "These two predicates can be reordered because they are plain Booleans."
- "Streams always execute sequentially."
- "Events always arrive in order."
- "The database reads writes immediately."
- "One key has only one event."
- "This function has no side effects."
- "The solver always returns the same solution."
- "Submitting desired state means the system converged."
- "The host machine timezone matches the business timezone."

### 6.1. Assumptions About Purity

Functions used inside maps, filters, or optimizer rewrites might read clocks, randomness, databases, or mutate state. Call counts and evaluation order can then alter outputs.

Declare function volatility/purity explicitly in metadata or APIs. Never assume purity from a function name.

### 6.2. Assumptions About Ordering

SQL guarantees no row order without ORDER BY. Parallel streams guarantee no task completion order. Brokers may guarantee order within a partition yet not globally.

When order matters, make it explicit in the contract and verify it at the proper boundary.

### 6.3. Assumptions About Consistency

A successful write does not guarantee every read replica sees it immediately. Caches can serve stale entries. Desired-state controllers can need multiple reconciliation cycles before actual state converges.

Identify consistency models, convergence windows, and authoritative state sources.

### 6.4. Turning Assumptions into Verifiable Contracts

If an optimization assumes a field is NOT NULL, check schema metadata. If a pipeline requires ordered events, verify partitioning and sequence numbers. If a function must be pure, design interfaces prohibiting effects or assert call counts in tests. Contractualized assumptions are far easier to verify than assumptions kept only in developers' heads.

## 7. Initial Diagnostic Decision Table

| Observation | First Hypothesis to Check | Helpful Evidence |
|---|---|---|
| Results always wrong in the same way | Wrong specification or mapping | Business examples, AST, query, expected table |
| Only certain records are wrong | Edge-case data or NULL/type assumptions | Raw inputs, schema, rejected records |
| Optimized differs from unoptimized | Optimizer/compiler bug or violated assumption | Same snapshot, plans, rewrite traces |
| Fails only under parallel execution | Race, shared mutable state, or order assumption | Thread traces, deterministic replay |
| Fails right after deploy or upgrade | Version/config/schema drift | Build ID, engine version, config diff |
| Fails only within a time window | Timezone, clock, watermark, or stale replica | Timestamps, clock offsets, watermarks, lag |
| Solver reports infeasible | Contradictory constraints or out-of-domain data | Constraint set, input bounds, unsat core |
| Desired state has not become actual state | Reconcile not converged or tool/permission failure | Desired/observed diff, controller events |

This table guides next investigative steps; it does not replace root-cause verification.

## 8. Evidence-Driven Investigation Workflow

A repeatable workflow:

1. Record expected, actual, and impact scope.
2. Capture input snapshot, schema, configuration, and tool versions.
3. Locate the first boundary where data or outputs diverge from expectations.
4. Validate the specification independently of implementation.
5. Validate data quality and lineage.
6. Disable or isolate optimizer/tool paths if possible.
7. Enumerate hidden assumptions and seek confirming/refuting evidence.
8. Minimize the example for reliable reproduction.
9. Separate direct causes from contributing conditions.
10. Fix the proper layer, add a regression test, and re-verify.

~~~mermaid
flowchart TD
    A["Unexpected result"] --> B["Capture expected / actual / context"]
    B --> C["Find first boundary where output diverges"]
    C --> D{"Specification matches business contract?"}
    D -->|"No"| S["Specification error"]
    D -->|"Yes"| E{"Input data satisfies schema and invariants?"}
    E -->|"No"| DATA["Data error"]
    E -->|"Yes"| F{"Same input differs across tool paths or versions?"}
    F -->|"Yes"| TOOL["Tool / engine error"]
    F -->|"No"| G["List and test hidden assumptions"]
    G --> H{"An assumption is false?"}
    H -->|"Yes"| ASSUME["False assumption"]
    H -->|"No"| I["Expand evidence; inspect interacting causes"]
    S --> J["Fix contract and add regression case"]
    DATA --> J
    TOOL --> J
    ASSUME --> J
    I --> C
~~~

### 8.1. Locating the First Diverging Boundary

Suppose a source emits 1,000 events, the parser receives 1,000, the filter passes 820, and the sink writes 818. The failure likely lives in the filter or sink. Measuring counts and key sets at every boundary narrows the search. Checking only final totals will never reveal where two events vanished.

### 8.2. Holding Context Constant During Comparisons

Two comparison runs must share identical data, clocks, timezones, configurations, and schema versions. Otherwise, differences may come from context drift rather than the variable under investigation.

## 9. Debugging Specifications with Examples and Decision Tables

Declarative specifications are compact, so a single operator or predicate can swing many cases.

### 9.1. Writing Decision Tables

Example order acceptance policy:

| VIP | Valid Coupon | Result |
|---|---|---|
| false | false | Reject |
| true | false | Accept |
| false | true | Accept |
| true | true | Accept |

From this table, the rule is:

~~~text
isVip OR hasValidCoupon
~~~

If both being true should apply only one discount, add an explicit precedence policy. Eligibility criteria and discount selection strategy are separate parts of the specification.

### 9.2. Testing Boundaries

For threshold total >= 100000, test at least:

- 99,999;
- 100,000;
- 100,001;
- NULL if the field is nullable.

For half-open intervals [start, end), test events exactly at start, immediately before end, and exactly at end.

### 9.3. Checking Contradictions

For constraints, try finding a satisfying assignment by enumerating a small domain or running a simple independent solver. When no solution exists, pinpoint conflicting constraints rather than loosening bounds blindly.

## 10. Debugging Data with Lineage and Profiling

Data must be traceable from producer to consumer.

### 10.1. Data Lineage

Record where each field originates, which transformations touched it, and where it lands. For example, total is derived from item subtotal, discount, and tax; when totals go wrong, lineage points straight to the math needing inspection.

### 10.2. Profiling

Monitor data distributions:

- Null rates.
- Distinct counts.
- Min/max values.
- Histograms.
- Duplicate rates.
- Late-event rates.
- Schema version distributions.

Sudden shifts in distributions often reveal a buggy producer deploy or upstream data change.

### 10.3. Raw vs. Normalized Values

Retain or retrieve both raw values and normalized values within retention limits. If " ready " normalizes to "READY", verify whether normalization actually ran and whether it discarded critical information.

### 10.4. Never Log Sensitive Data

Observability needs detail for troubleshooting without logging passwords, tokens, payment details, or unnecessary personal data. Use pseudonymous IDs, field allowlists, redaction, and controlled access.

## 11. Debugging SQL and Query Engines

When queries return wrong results or slow down, examine both semantics and execution plans.

### 11.1. Inspecting Actual Queries and Parameters

An application can emit valid SQL yet bind wrong parameters, data types, or timezones. Log sanitized query templates and redacted parameter metadata, not just the high-level DSL.

### 11.2. Using EXPLAIN

EXPLAIN reveals the planned execution strategy; EXPLAIN ANALYZE (where supported and safe) reports actual counts and timings. Compare estimated rows with actual rows to catch cardinality errors.

### 11.3. Checking Predicates and NULLs

WHERE keeps only rows evaluating to TRUE. FALSE and UNKNOWN are discarded. Check NULLs before blaming the optimizer for dropping rows.

### 11.4. Checking Joins

Verify join keys, data types, collations, duplicates, and join types. Switching INNER JOIN to LEFT JOIN or moving predicates between WHERE and ON changes semantics.

### 11.5. Distinguishing Slow Queries from Wrong Queries

Poor query plans cause performance issues even when outputs are right. Wrong queries can run blazingly fast. Track these two outcomes separately in incident reviews.

## 12. Debugging Java Streams and Pipelines

Java Streams express operations over a data source. When results diverge from expectations, check semantics of sources, intermediate operations, and terminal operations.

### 12.1. Confirming Sources and Encounter Order

Collections may have encounter order; HashSet typically guarantees no order. forEach on parallel streams offers no execution-order guarantees. When ordering matters, select ordered sources/operations and use forEachOrdered where semantically right.

### 12.2. Checking Side Effects in Lambdas

Unsafe example:

~~~java
List<Order> accepted = new ArrayList<>();

orders.parallelStream()
        .filter(order -> {
            if (isValid(order)) {
                accepted.add(order);
                return true;
            }
            return false;
        })
        .toList();
~~~

A shared ArrayList gets mutated concurrently across threads. Keep lambdas pure and collect results from the terminal operation:

~~~java
List<Order> accepted = orders.parallelStream()
        .filter(this::isValid)
        .toList();
~~~

### 12.3. Streams Are Single-Use

After a terminal operation runs, never reuse the same Stream object. Create a fresh stream from the source or materialize data when reuse is required.

### 12.4. Checking Short-Circuiting and Lazy Evaluation

Intermediate operations execute only when pulled by a terminal operation. limit, findFirst, and anyMatch can stop early, so not every mapper or predicate runs on every element.

## 13. Debugging Constraint and Rule Engines

When solvers or rule engines yield surprising results, separate model correctness from search/execution behavior.

### 13.1. Infeasible, Timeout, and Unknown Differ

- **Infeasible/unsatisfiable:** the engine proved no solution exists in the model.
- **Timeout/unknown:** the engine neither found a solution nor proved infeasibility within limits.
- **Feasible:** at least one constraint-satisfying solution was found.
- **Optimal:** an objective-optimizing solution was found satisfying the solver's optimality proof criteria.

Never interpret a timeout as "the specification has no solution".

### 13.2. Checking Units and Variable Domains

If one constraint expects milliseconds while an input variable supplies seconds, the model is syntactically valid yet semantically broken. Document units, scales, domains, and conversions.

### 13.3. Using Unsat Cores or Conflict Explanations

When supported by the solver, inspect the conflicting subset of constraints. Check which business rule, data row, or auto-generated constraint introduced the conflict.

### 13.4. Rule Firing and State Mutation

For rule engines, log rule IDs, activations, before/after facts, and trigger reasons. If multiple rules write the same field, inspect priority and conflict-resolution policies. Agenda order must never become an implicit business rule.

## 14. Debugging DSLs and Compilers

DSLs typically transform source text through multiple stages:

~~~text
Source
  -> Lexer
  -> Parser
  -> AST
  -> Semantic validation
  -> Optimizer
  -> Evaluator / SQL compiler
  -> Runtime result
~~~

### 14.1. Distinguishing Lexical, Syntax, and Semantic Errors

- Lexical: invalid characters or literals.
- Syntax: tokens fail to form valid grammar constructs.
- Semantic: missing fields, incompatible types, or disallowed operators.

### 14.2. Inspecting ASTs Before and After Optimization

Capture human-readable AST/IR dumps. If the pre-optimization AST is right while the post-rewrite AST is wrong, narrow down which pass altered nodes or metadata.

### 14.3. Checking Source Maps and Diagnostic Spans

Errors can report misleading positions if offsets/columns diverge across Unicode, newlines, or source transformations. Separate real syntax bugs from diagnostic-mapping bugs.

### 14.4. Never Execute DSLs via General Eval

Allowlist permitted nodes, fields, operators, and functions strictly. Allowing arbitrary host method or object access expands both failure modes and execution privileges beyond the defined language.

## 15. Debugging Desired-State and Reconciliation Systems

In desired-state systems, users declare target state; controllers observe actual state and act to converge the system toward desired state.

~~~text
Desired state
     |
     v
Controller / reconciler
     |
     v
Actual state
     |
     +---- observe diff ----+
                           |
                           +--> reconcile again
~~~

### 15.1. Divergence Between Desired and Actual Is Not Automatically a Bug

The controller may be waiting on schedulers, networks, quotas, or dependencies. Inspect progress conditions, retries, statuses, and convergence time.

### 15.2. Distinguishing Drift from Tool Bugs

Drift is the gap between desired config and actual state. Drift can stem from manual edits, controllers not having run, missing permissions, or unavailable dependencies. Inspect events and reconcile logs before concluding.

### 15.3. Reconciles Must Be Idempotent

Controllers run repeatedly. If the same desired state spawns extra resources on each cycle, actions are non-idempotent or lack existing-resource lookup keys.

### 15.4. Checking Permissions and Scopes

A controller can parse desired state accurately yet lack permissions to modify resources. Separate authorization errors from specification errors; logs should name the resource, operation, and appropriately redacted principal.

## 16. Observability: Logs, Metrics, Traces, and Diagnostics

Observability lets you infer internal state from external signals.

### 16.1. Structured Logs

Logs should include structured fields:

- timestamp;
- service/build/version;
- correlation id or trace id;
- operation/query id;
- source/partition/offset;
- rule id or optimizer pass;
- status/error code;
- duration;
- input/output/rejected counts;
- schema/config version.

Do not cram everything into unsearchable free-form strings.

### 16.2. Metrics

Metrics expose trends and scale:

- input/output/rejected counts;
- error rates by error code;
- query latency and rows scanned;
- optimizer pass counts/fallback counts;
- stream lag, watermark lag, late-event counts;
- state size, checkpoint duration;
- solver duration, status, and explored nodes;
- desired/actual drift counts and reconcile retries.

### 16.3. Distributed Tracing

Traces follow a request across services, queues, databases, and workers. Spans record timing, dependencies, and failures, separating delays in producers, networks, engines, and sinks.

### 16.4. Diagnostics and Explain Outputs

Diagnostics provide targeted explanations close to specific expressions or rules. EXPLAIN outputs, AST dumps, solver unsat cores, and desired/actual diffs are specialized evidence formats.

### 16.5. Cardinality and Observation Overhead

Never place arbitrary order IDs, customer IDs, or raw queries into high-cardinality metric labels. Use bounded label sets for metrics, and keep per-request details in controlled logs and traces.

## 17. Choosing Observability Signals Matched to Questions

| Question | Signals to Inspect |
|---|---|
| Which specification actually ran? | Normalized DSL/SQL source, AST, config version |
| Was data lost between stages? | Input/output counts, key samples, lineage, reject reasons |
| What did the optimizer rewrite? | Rewrite traces, plans, before/after AST/IR |
| Where is the query slow? | EXPLAIN ANALYZE, spans, rows scanned, wait times |
| Where are events delayed? | Event time, ingestion time, watermarks, partition lag |
| Why did the solver find no solution? | Constraint set, domains, unsat core |
| Why has desired state not converged? | Desired/actual diff, controller conditions, retries/events |
| Does it fail only under concurrency? | Thread/partition traces, shared state, execution mode |

Do not collect every verbose log by default. Start from the diagnostic question, pick the minimal signals distinguishing competing hypotheses, and dial up detail during active reproduction.

## 18. Minimizing Examples for Stable Reproduction

Bugs in large systems are hard to dissect amidst massive datasets and stages. Shrink the problem until only the minimal failing example remains.

### 18.1. Minimizing Data

- Reduce row or event counts.
- Retain failing keys.
- Retain boundary values.
- Drop unrelated fields.
- Pin schemas and versions.

### 18.2. Minimizing Specifications

- Remove predicates one by one.
- Remove joins or transformations one by one.
- Disable optimizer passes individually.
- Reduce constraint counts.
- Simplify the AST.

### 18.3. Freezing Context

Freeze clocks, random seeds, timezones, locales, schema versions, configurations, and data snapshots. For streams, pin source offsets and event sequences. For solvers, pin models, bounds, seeds, and solver versions.

### 18.4. Comparing Two Execution Paths

Run reference/unoptimized and optimized engines on identical inputs. If only one path fails, focus investigation there. If both fail, examine the specification, data, and oracle.

### 18.5. Saving Minimized Reproductions

A strong bug report pairs a small input, source expression, context, expected/actual outputs, and a reproduction command. Avoid submitting dashboard screenshots or giant logs stripped of correlation IDs.

## 19. Root-Cause Analysis Without Patching Symptoms

With evidence in hand, separate:

- **Direct cause:** which step generated the wrong output?
- **Contributing conditions:** why did that step see unusual inputs or context?
- **Detection gaps:** why did tests/monitoring miss it?
- **Blast radius:** which datasets or workloads were affected?

Example: a query drops NULL rows because the spec omitted NULL semantics. The direct cause is WHERE retaining only TRUE; the contributing condition is a nullable schema; the detection gap is missing NULL test cases. A proper fix updates the contract, data validation, and regression tests.

### 19.1. Avoid Workarounds That Hide Bugs

Adding COALESCE, infinite retries, looser constraints, or higher timeouts can silence symptoms while altering semantics or masking root causes. Before deploying any workaround, verify whether the new behavior meets requirements.

### 19.2. Fixing the Right Layer

- Specification error: clarify requirements, update expressions, and add business tests.
- Data error: fix producers/ingestion, backfill, or quarantine bad records.
- Tool error: build a reproduction, pin/upgrade versions, file a bug, or apply a verified workaround.
- False assumption: codify premises into schemas/contracts/configs and update code for real-world cases.

### 19.3. Checking Side Effects of Fixes

Changing a query can spike rows scanned; relaxing a filter can pass extra events; loosening a constraint can expand the search space. Check correctness, performance, resource usage, and downstream impacts.

## 20. Incident Documentation Template

Use this structure in issues or post-incident reports:

~~~text
Title:
Unexpected result in <query / pipeline / rule / reconciler>

Expected:
<Contractual outcome and concrete example>

Actual:
<Observed outcome>

Scope:
<Version, workload/partition, and time range>

Input and context:
<Snapshot or fixture, schema version, config, clock/timezone>

Execution:
<Engine/version, optimizer flags, plan/AST, sequential/parallel>

Evidence:
<Logs, traces, metrics, query plans, unsat core, desired/actual diff>

Root cause:
<Specification / Data / Tool / False assumption / Combination>

Contributing conditions:
<Conditions enabling the failure>

Fix:
<Change applied at the proper layer>

Regression:
<Reproduction test, expected result, and how to run>

Impact and recovery:
<Affected data scope, backfill/rollback if required>
~~~

## 21. Common Investigation Mistakes

- **Treating error messages as conclusions:** error messages are single clues, not root causes.
- **Editing queries before verifying requirements:** risks matching current data while breaking business intent.
- **Inspecting only final outputs:** misses the boundary where events vanished or mutated.
- **Ignoring schemas/versions:** producers and consumers may use mismatched contracts.
- **Comparing runs with mismatched inputs:** creates false positives in differential debugging.
- **Overlooking NULLs and duplicates:** obscures SQL/bag semantics bugs.
- **Assuming ordering:** SQL, parallel streams, brokers, and rule agendas carry different contracts.
- **Treating timeouts as infeasible:** confuses tool limits with model correctness.
- **Equating desired state with actual state:** forgets reconcile cycles and convergence delays.
- **Logging too little or too much:** lacks correlation for investigation or explodes costs, cardinality, and exposure.
- **Retrying instead of fixing bad data:** repeating invalid inputs does not make them valid.
- **Discarding reproductions:** bugs return without fixtures ready to catch them.

## 22. Operational Workflow for Anomalous Results

When an incident arrives, work through these steps:

1. Identify the wrong output, timing, and blast radius.
2. Document expected vs. actual against authoritative contracts.
3. Capture input snapshots, schema/config versions, and execution metadata.
4. Trace counts/keys/values across boundaries to locate the first divergence.
5. Verify specifications using examples and decision tables.
6. Check data quality, freshness, duplicates, NULLs, and timestamps.
7. Compare engine paths, versions, plans, ASTs, or solver statuses.
8. Audit assumptions around purity, ordering, consistency, clocks, and uniqueness.
9. Minimize reproductions and separate direct from contributing causes.
10. Fix the right layer, add regression tests, and verify downstream impacts.
11. Monitor post-fix metrics and confirm recovery.

~~~mermaid
flowchart TD
    A["Incident detected"] --> B["Expected vs actual"]
    B --> C["Capture snapshot and versions"]
    C --> D["Trace data across boundaries"]
    D --> E["Validate specification"]
    E --> F["Validate data"]
    F --> G["Inspect tool and execution"]
    G --> H["Test hidden assumptions"]
    H --> I["Minimize reproduction"]
    I --> J["Root cause and scoped fix"]
    J --> K["Regression test and monitor"]
~~~

## 23. Self-Check Exercises

### Exercise 1: Specification Error or Data Error?

A query filtering status = 'READY' omits an order. Raw records show status as ready with a trailing space. List the evidence needed to distinguish missing data normalization from a specification that failed to define case/whitespace rules.

### Exercise 2: Optimizer Bug or False Assumption?

A query returns one result with the optimizer disabled and a different result with it enabled. Pin inputs/context and outline the steps to isolate rewrite passes, NULL semantics, and function volatility.

### Exercise 3: Infeasible or Timeout?

A constraint solver returns UNKNOWN after 10 seconds. Why can you not conclude no solution exists? What information must be saved to reproduce it?

### Exercise 4: Ordering Bug in a Stream

A pipeline uses parallelStream and writes results into a shared ArrayList. Classify the cause, explain the failure mechanism, and propose a corrected rewrite.

### Exercise 5: Unconverged Desired State

A manifest requests three replicas, yet the system shows only two. Identify which signals distinguish a controller that has not reconciled yet, insufficient quota, missing permissions, and a faulty selector spec.

### Exercise 6: Selecting Observability

A stream drops events between a broker and a sink. Design log, metric, and trace fields sufficient to locate the failing partition/offset without logging sensitive raw payloads.

### Exercise 7: Minimizing a Reproduction

A five-table join fails on production data. Describe how to shrink tables, rows, fields, and conditions to build the smallest reproducible fixture.

### Exercise 8: Root Cause and Regression

A field assumed NOT NULL actually contains NULL. Separate the direct cause, contributing conditions, and test gaps; propose fixes at each layer.

## 24. Summary

Unexpected declarative outcomes can originate from faulty specifications, faulty data, faulty execution tools, or false implicit assumptions. Symptoms like empty queries, timeouts, solver failures, or unconverged desired state do not pinpoint the cause on their own. Define expected vs. actual, hold inputs and context steady, and locate the first boundary where outputs diverge from the contract.

Use decision tables to validate specifications; schemas, lineage, and profiling to validate data; versions, plans, ASTs, and differential execution to investigate tools; and explicit contracts and targeted tests to expose assumptions. Logs, metrics, traces, and diagnostics should carry correlation IDs, versions, and boundaries while safeguarding sensitive data. Once a root cause is confirmed, fix the proper layer, store a minimal reproduction, and add regression tests so the bug stays fixed.
