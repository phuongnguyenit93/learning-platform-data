# Designing Explainability for Why a Result or Decision Was Produced

In declarative programming, users describe conditions, rules, or desired states while the engine decides how to execute them. Upon receiving a result, they often need to know far more than simply whether the program succeeded: **why did this result appear, which data contributed to it, which rules were applied, which assumptions held, and which version made the decision**.

The capability to answer those questions is called *explainability*. It is especially vital for SQL, data pipelines, rule engines, constraint systems, DSLs, and desired-state controllers. An execution plan describes how the engine intends or chose to carry out the work; an explanation clarifies the meaning of the result and the grounds leading to it. These two artifacts complement each other without replacing one another.

This lesson explains how to design verifiable, traceable explanations: capturing data provenance, rules, and versions; explaining both selected and rejected candidates; connecting explanations to execution traces; and protecting sensitive data when presenting evidence.

## 1. Explainability Answers "Why?"

Suppose a query returns order `ORD-1042` in a "orders requiring review" report. Operators might ask:

- Why did this order appear in the result?
- Which query conditions evaluated to true?
- Which data fields influenced the decision?
- Why did another order not appear?
- Which rule or configuration version was active at execution time?
- If input data changed, would the outcome change?

An explainable system must capture enough context to answer those questions without guessing from the final output.

### 1.1. Distinguishing Related Concepts

| Concept | Primary Question | Example |
| --- | --- | --- |
| Explainability | Why was this result or decision produced? | The order was flagged because its total exceeded the threshold and its country is on the review list. |
| Interpretability | Can humans understand the representation or model? | A decision tree displaying readable conditional branches. |
| Data lineage | Where did data originate and which steps did it pass through? | The `revenue` column was computed from `orders.amount` after filtering status. |
| Execution tracing | Which components did work traverse and how long did it take? | The query traversed scan, filter, join, aggregate, and sink. |
| Auditability | Can we prove who/which version executed what? | Recording actor, timestamp, policy version, input reference, and outcome. |
| Reproducibility | Can the result be recreated from identical context? | Replaying the exact same data snapshot and rule version. |

These concepts reinforce one another. Lineage shows data origins; traces show execution paths; audits preserve evidence; explanations weave them together to explain meaning.

### 1.2. Execution Plans Are Not Business Explanations

SQL `EXPLAIN` can show that a query uses an index scan, hash join, and aggregate. That answers "how does the engine run the query?". It does not explain "why was customer A classified as high risk?".

A business explanation must connect outcomes to:

- Relevant input values.
- Influential transformations and conditions.
- Triggered rules or constraints.
- Effective thresholds, configurations, and versions.
- Reasons why one branch was chosen or another candidate rejected.

Execution plans remain essential for explaining costs, latency, or operational errors. Match the right evidence to the right question.

## 2. Identifying What Needs Explaining

Before designing explanation records, clarify what the system is explaining:

- A row in a query result.
- A computed value in a column.
- A rule engine decision.
- A constraint solver solution.
- A controller-chosen state or reconciliation action.
- An aggregated result from a window or pipeline.

The clearer the explanation scope, the easier it is to determine what data to retain.

### 2.1. Row-Level Explanations

For instance, a row appears because it satisfies `status = 'PAID'` and `amount > 100`.

```text
Order ORD-1042 was included because:
  status = 'PAID'       -> true
  amount = 250.00       -> 250.00 > 100 -> true
```

### 2.2. Column-Level Explanations

A `net_amount` value may be calculated from multiple columns:

```text
net_amount = gross_amount - discount + shipping_fee
```

The explanation must record which input values were read, the formula, and rounding rules. Storing only the final value `217.50` cannot reconstruct the basis.

### 2.3. Decision-Level Explanations

A decision may pick among several actions—for instance, approve, reject, or route to manual review. Explanations must indicate the conditions leading to the selected branch and why alternative branches were not selected.

### 2.4. Aggregate-Level Explanations

A metric like regional revenue may aggregate millions of rows. Instead of embedding every row into one explanation, the system can store lineage to partitions/snapshots, filter rules, aggregation functions, and sample records supporting drill-down investigation.

## 3. Designing a Structured Explanation Record

Do not store only free-form prose such as `Approved because valid`. Persist structured data and render human-readable views for UIs, logs, or APIs.

Conceptual model:

```json
{
  "explanationId": "exp-7f21",
  "decisionId": "decision-1042",
  "subject": {
    "type": "order",
    "id": "ORD-1042"
  },
  "outcome": "MANUAL_REVIEW",
  "reasonCodes": ["AMOUNT_THRESHOLD", "COUNTRY_REVIEW_LIST"],
  "evidence": [
    {
      "field": "amount",
      "valueReference": "orders.amount",
      "observed": "250.00",
      "operator": ">",
      "expected": "200.00"
    },
    {
      "field": "country",
      "valueReference": "orders.country",
      "observed": "XZ",
      "ruleReference": "review-countries-v4"
    }
  ],
  "ruleVersion": "review-policy@4.2.1",
  "inputSnapshot": "orders-snapshot-2026-12-09T10:00Z",
  "evaluatedAt": "2026-12-09T10:02:15Z"
}
```

This schema is illustrative, not a mandatory standard. An explanation record typically needs:

- **Identity:** IDs for explanation, decision, subject, or query.
- **Outcome:** chosen result or action.
- **Reason codes:** stable, documented codes.
- **Evidence:** facts, values, or references influencing the outcome.
- **Rule/plan version:** logic, schema, policy, or DSL version.
- **Input reference:** snapshot, offset, partition, or source data IDs.
- **Time/context:** evaluation timestamp, tenant, actor, or execution context.
- **Links:** references to traces, lineage, logs, or audit records.

### 3.1. Using Stable Reason Codes

Reason codes like `AMOUNT_THRESHOLD` can be localized across languages without changing identifiers. They also simplify grouping statistics, writing tests, and integrating APIs.

Never use raw prose sentences as codes. Wording changes; reason code semantics must be versioned and documented.

### 3.2. Separating Evidence from Conclusions

Evidence consists of input facts or intermediate values. Reasons interpret facts against rules. Outcomes represent final decisions.

Example:

- Evidence: `amount = 250`.
- Rule: `amount > 200`.
- Reason: `AMOUNT_THRESHOLD`.
- Outcome: `MANUAL_REVIEW`.

Collapsing all four into one sentence makes it hard to tell whether errors lie in data, rules, or presentation.

### 3.3. Recording Value Provenance

For each piece of evidence, store source references sufficient to trace back to:

- Table/column or event field.
- File/record/partition/offset.
- Schema version.
- Transformation or expression producing the value.
- Snapshot or read timestamp.

You do not always need to copy sensitive values into explanations. Store references, hashes, masked values, or controlled lookup queries into source storage.

## 4. Data Lineage: Tracing Data Across Transformations

Data lineage describes which sources data came from and which steps shaped the output.

Pipeline example:

```mermaid
flowchart LR
    A[orders.amount] --> C[Filter PAID]
    B[orders.status] --> C
    C --> D[Group by region]
    E[orders.region] --> D
    D --> F[SUM amount]
    F --> G[regional_revenue]
```

Lineage can be captured at multiple granularities:

- **Dataset-level:** which source tables or datasets produced the target dataset.
- **Column-level:** which input columns an output column depends on.
- **Row-level:** which input rows produced an output row.
- **Field/value-level:** which specific input values and expressions computed a value.

Higher granularity increases storage and processing cost. Match granularity to diagnostic questions and audit requirements.

### 4.1. Lineage Does Not Automatically Prove Causality

If `risk_score` depends on `amount` and `country`, lineage shows both fields participated in the calculation. It does not prove either field alone caused a decision when multiple rules or interactions apply.

Stronger causal claims require understanding rule/model semantics and proper *counterfactual* conditions. Avoid conflating "used in computation" with "solely caused the decision".

### 4.2. Lineage for Aggregated Data

For `SUM(amount)` grouped by `region`, outputs depend on the subset of records passing filters and sharing group keys. Explanations can store:

- Dataset snapshot and partition ranges.
- Filter predicates.
- Group keys.
- Aggregate functions and null semantics.
- Input row counts and discarded row counts.
- References to underlying detail data when users hold drill-down permissions.

Even without storing per-record lists, detail sets can be reconstructed from immutable snapshots and query versions.

## 5. Explaining SQL Results: Why Was a Row Selected?

SQL describes desired result sets. Explaining a row requires identifying the predicates, join paths, groups, and aggregates behind it.

Example:

```sql
SELECT o.order_id, o.customer_id, o.amount
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND c.country = 'VN'
  AND o.amount > 200;
```

An explanation for `ORD-1042` might state:

```text
ORD-1042 was returned because:
  orders.status = 'PAID'      -> TRUE
  customers.country = 'VN'    -> TRUE
  orders.amount = 250         -> 250 > 200 -> TRUE
  join customers.id = orders.customer_id -> matched row found
```

### 5.1. Explaining Why a Row Did Not Appear

This is a harder question. A row may be absent because:

- It failed a predicate.
- No match existed in an inner join.
- It was eliminated by `HAVING` post-aggregation.
- It was excluded by `LIMIT` or top-N.
- It was hidden by row-level security or policy filters.
- A predicate evaluated to `UNKNOWN` due to null.

Explanations must pinpoint the exact elimination point. Simply saying "did not match query" fails to help users correct data or refine conditions.

### 5.2. SQL Nulls and Three-Valued Logic

In SQL, predicates evaluate to `TRUE`, `FALSE`, or `UNKNOWN`. `WHERE` retains only `TRUE`.

Example:

```sql
WHERE status <> 'PAID'
```

If `status` is `NULL`, the expression normally yields `UNKNOWN`, excluding the row. Explanations must report that `status` was null and note the applied semantics rather than misleadingly stating `status is not PAID`.

### 5.3. Inner Joins vs. Outer Joins

With inner joins, unmatched rows disappear. With left joins, left-side rows remain with null-padded right-side columns.

When users ask why a row vanished, explanations should show the join key and missing match. If a `WHERE` predicate filters on a right-side column of a left join, it eliminates null-extended rows—an essential distinction in explanations.

### 5.4. Explaining Aggregates

For an output row `region = NORTH, revenue = 150`, show which inputs contributed to the sum, which filters selected them, and whether nulls were ignored.

Do not store only `150` if business rules require transaction-level traceability. Storing lineage via snapshots and expression versions lets you re-query contributing records on demand.

## 6. Provenance: Evidence of Contributing Data

Data provenance describes the source records contributing to an output. For queries, provenance captures the contributing input records or links between input and output records.

For instance, if `regional_revenue` sums three orders `o1`, `o2`, `o3`, provenance can record:

```text
regional_revenue(NORTH, 150)
  <- o1.amount + o2.amount + o3.amount
  where each order.status = 'PAID'
```

### 6.1. Record-Level Provenance

One straightforward method stores contributing record IDs. This is easy to read yet grows large when aggregating millions of rows.

### 6.2. Expression-Based Provenance

For complex queries, provenance can be expressed structurally to capture how data was combined and filtered. Some theoretical frameworks use provenance semirings to model unions and joins.

Intuitively:

- Unions represent alternative sources via addition.
- Joins represent joint dependencies via multiplication.

That mathematical model is advanced; practical implementations must clearly define semantics for duplicates, nulls, aggregates, and non-relational operators.

### 6.3. Provenance Does Not Require Storing Raw Data

Store IDs, offsets, snapshots, or hashes, and retrieve raw data subject to access controls. This curbs duplication and avoids spawning extra stores of sensitive data.

## 7. Explaining Rule Engine Decisions

Rule engines evaluate conditions and fire one or more matching rules. To explain outcomes, capture which rules were tested, which matched, which failed, and how conflicts resolved.

Example:

```text
RULE high_amount_review:
  IF order.amount > 200
  THEN decision = MANUAL_REVIEW

RULE trusted_customer:
  IF customer.trusted = true
  THEN decision = AUTO_APPROVE

RULE default_review:
  IF no previous decision
  THEN decision = MANUAL_REVIEW
```

Suppose an order has amount 250 from a trusted customer. Both of the first two rules match. Outcome depends on priority, salience, agenda strategy, or defined combination rules.

Explanations must record:

- Which rules matched.
- Which rules failed and which conditions failed.
- Applied ordering or priorities.
- Which rule won conflict resolution.
- Which rules were skipped once a decision finalized.

Never explain solely by naming the final rule when multiple rules interacted.

### 7.1. Rule Firing Traces

A rule firing trace captures event sequence:

```text
1. Evaluate high_amount_review
   amount = 250; threshold = 200 -> MATCH
2. Evaluate trusted_customer
   trusted = true -> MATCH
3. Resolve conflict
   priority(high_amount_review) = 100
   priority(trusted_customer) = 50
4. Apply high_amount_review
   outcome = MANUAL_REVIEW
```

Traces explain why one rule beat another when multiple rules matched simultaneously.

### 7.2. Non-Matching Rules Also Explain Decisions

For example, `trusted_customer` might not match because `trusted` is null rather than false. If the engine uses three-valued logic or defaults, record those semantics explicitly.

## 8. Explaining Constraints and Solver Results

Constraint solvers search for solutions satisfying constraints or prove no solution exists in the declared model.

Example:

```text
capacity(workerA) <= 8
capacity(workerB) <= 8
assigned(task1) + assigned(task2) + assigned(task3) <= capacity(workerA)
task1 must run on workerA
task2 must run on workerA
task3 must run on workerA
```

If total task demand exceeds workerA's capacity, the solver reports unsatisfiable.

### 8.1. Unsatisfiable Cores

An *unsatisfiable core* is a subset of constraints sufficient to prove the model has no solution. It helps users locate conflicting constraint groups.

Example explanation:

```text
Cannot schedule all three tasks on workerA because:
  C1: workerA max capacity is 8
  C2: task1 must run on workerA, requires 4
  C3: task2 must run on workerA, requires 3
  C4: task3 must run on workerA, requires 3
  Total demand = 10 > 8
```

An unsatisfiable core is not necessarily minimal unless the solver guarantees minimality. Interfaces must clarify whether the set is merely sufficient to prove conflict or strictly minimal.

### 8.2. Explaining Why a Specific Solution Was Chosen

When multiple feasible solutions exist, selection depends on objective functions or tie-breakers. Explanations should highlight:

- Satisfied mandatory constraints.
- Optimized objective.
- Objective value of the chosen solution.
- Tie-breakers or preference ordering.
- If available, the gap between the best solution and other candidates.

Saying only "solver found a solution" fails to explain why that solution beat alternatives.

### 8.3. Do Not Confuse Infeasible with Timeout

Returning `UNSAT` means the model was proven unsolvable under the declared semantics and assumptions. Timeouts or resource exhaustion mean no solution was found within limits. Keep these two states strictly separate in diagnostics and explanations.

## 9. Explaining Java Stream and Application Pipeline Results

Java Streams transform data through chains of `filter`, `map`, `flatMap`, `distinct`, `sorted`, and reductions. To explain why an element survived or disappeared, trace the stages and conditions acting on it.

Example:

```java
List<Order> flagged = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> order.amount().compareTo(new BigDecimal("200")) > 0)
    .toList();
```

An explanation for `ORD-1042` might read:

```text
filter status == PAID: PASS
filter amount > 200: PASS (250.00 > 200.00)
result: INCLUDED
```

Another order might fail at the first filter. Without pipeline instrumentation, final output hides which stage eliminated an item.

### 9.1. Instrumentation Must Not Alter Semantics

Adding logging or counters inside lambdas can alter side effects, timing, and parallelizability. Prefer:

- Pure predicates evaluated in dedicated explain modes.
- Stage-boundary instrumentation managed by the pipeline.
- Aggregate counters instead of per-record logs when row details are unneeded.
- Bounded sampling or traces for large volumes.

Never re-invoke impure functions solely to build explanations; a second invocation might return different results or trigger duplicate side effects.

### 9.2. Explain Mode vs. Execute Mode

Some systems support an explain mode that captures stage-level decisions while production mode emits minimal metadata. When explain mode re-evaluates a pipeline, ensure identical data and context to the run being explained.

### 9.3. Parallel Streams

In parallel streams, processing order does not necessarily follow encounter order. Explanations should record stage/partition or event IDs rather than inferring decision order from log sequence. Shared mutable state in instrumentation causes races or altered results; use thread-safe collectors or mechanisms.

## 10. Explaining Desired State and Reconciliation Decisions

Declarative controllers compare desired state against observed state and pick actions to converge the system.

Example:

```yaml
service:
  replicas: 3
  image: registry.example/app:v2
```

Observed state currently shows 2 ready replicas. The controller decides to create one more replica.

A helpful explanation:

```text
Desired replicas: 3
Observed ready replicas: 2
Difference: +1
Action: create one replica
Reason: observed state does not satisfy desired replica count
```

If creation fails due to quota, the explanation links the decision to the API error or resource limit:

```text
Action not completed: create replica
Reason: namespace quota exceeded
Requested: 1 CPU
Available quota: 0.5 CPU
```

### 10.1. Desired, Observed, and Action Are Three Distinct Layers

- Desired state is the user-declared goal.
- Observed state is what the controller read from the live system.
- Action is the operation the controller chose to execute.

Explanations should capture all three. Logging only `create replica` leaves operators unaware of the target goal and the observed state at that instant.

### 10.2. Repeated Reconciliation

Controllers run periodically. A reconciliation pass may make no changes if observed state already matches desired state. Explanations should distinguish no-op, retry, update, and rollback passes, tagged with the generation/resource version.

### 10.3. Do Not Confuse Decisions with Success

A controller might decide to create a resource only for the API to reject it. Explanations must separate `planned action`, `attempted action`, and `completed action`. Merging them misleads UIs into reporting "created" when the action failed.

## 11. Counterfactuals: What Would Change the Outcome?

Deeper explanations answer "what if a condition changed—would the result change?". These are *counterfactual explanations*.

Example:

```text
Current outcome: MANUAL_REVIEW
Rule: amount > 200
Observed amount: 250

Counterfactual:
If amount <= 200 and all other conditions remain unchanged,
rule AMOUNT_THRESHOLD would no longer match.
```

Counterfactuals clarify decision boundaries, yet must explicitly state the "all else unchanged" assumption. When rules interact or trigger side effects, changing one field can ripple across other rules.

### 11.1. Minimal Change

Systems may search for the smallest change flipping an outcome—for example, lowering `amount` to 200 or less. "Smallest" requires an explicit metric: numeric delta, changed field count, business cost, or distance in constraint space.

### 11.2. Counterfactuals Are Not Automated Advice

Explanations show what change alters an outcome under the current model. They do not imply that change is legal, feasible, or desirable. UIs must distinguish what-if analysis from recommended actions.

## 12. Why Did a Result Not Appear?

"Why-not explanations" explain why a row, candidate, or action was omitted from outputs.

Common reasons:

- Failed predicate.
- Unmatched join.
- Null producing `UNKNOWN`.
- Constraint eliminating a conflicting candidate.
- Higher-priority rule overriding.
- Policy/authorization hiding results.
- Limit/top-N keeping only a subset.
- Resource or execution failure preventing completion.

SQL example:

```text
Order ORD-1043 did not appear because:
  status = 'PENDING' -> predicate status = 'PAID' failed
  subsequent conditions were not evaluated for this row
```

Constraint example:

```text
Worker B was not selected because:
  task requires 6 CPU
  worker B has 4 CPU remaining capacity
  capacity constraint would be violated
```

### 12.1. Avoid Exhaustive Candidate Evaluation When Costly

Why-not explanations can require testing many rejected candidates. On large datasets, scope evaluations or explain only candidates explicitly queried by the user.

### 12.2. Distinguishing "Rejected" from "Not Evaluated"

An absent candidate may never have been checked if the query cancelled, timed out, or a partition remains unfinished. Never tag `FILTERED_OUT` without evidence that the predicate actually evaluated.

Explanations must distinguish:

- Evaluated and rejected.
- Not evaluated.
- Evaluation failed.
- Result not yet complete.

## 13. Versioning and Reproducing Explanations

Decisions can only be explained accurately when you know which logic and data applied at decision time.

Record relevant versions:

- DSL/query/rule version.
- Schema/catalog version.
- Function/UDF/plugin version.
- Configuration and feature flag versions.
- Model/solver version if applicable.
- Connector/engine version when affecting semantics.
- Input snapshots or source offsets.
- Timezone, locale, and result-affecting context.

### 13.1. Replay Requires Immutable Data and Logic

Recreating an outcome requires point-in-time source data. If a table changed since execution, re-running identical SQL on live tables will not reproduce old decisions.

Use snapshots, event logs, versioned tables, or immutable input references, alongside logic versions and context.

### 13.2. Determinism and Nondeterminism

Random functions, clocks, external APIs, unspecified ordering, or mutable data can cause replays to diverge. When they influence decisions, capture dependency outputs, seeds, or context—or explicitly mark the result non-reproducible.

### 13.3. Explanations Must Match the Original Run

Never re-run rules or queries after the fact and present the output as if it were the original run's trace. If logic or data changed meanwhile, recomputed results may differ.

Distinguish:

- **Recorded explanation:** evidence captured during the actual run.
- **Reconstructed explanation:** rebuilt from saved snapshots and logic versions.
- **Hypothetical explanation:** simulated under modified inputs or rules.

These three carry different evidentiary weight and must be labeled clearly.

## 14. Combining Explanations with Observability

Explanations answer why; logs, metrics, and traces supply operational proof.

A linked architecture:

```mermaid
flowchart TD
    A[Decision / output ID] --> B[Explanation record]
    B --> C[Input lineage]
    B --> D[Rule and version]
    B --> E[Execution trace]
    E --> F[Logs]
    E --> G[Metrics]
    E --> H[Operator/task spans]
```

Share identifiers like `decisionId`, `queryId`, `jobId`, `traceId`, or `correlationId` to navigate smoothly from explanation UIs into logs and traces.

### 14.1. Logs

Logs capture key milestones like rule matches, operator failures, attempted actions, and completed commits. Avoid logging every production record when volumes are high and uncapped.

### 14.2. Metrics

Aggregate metrics detect system anomalies:

- Decision counts by outcome/reason code.
- Rejected record counts by predicate group.
- Rule match and conflict rates.
- Unsatisfiable and timeout constraint counts.
- Reconciliation no-op/success/failure counts.
- Explanation generation success rates.
- Lineage sizes and explanation write overhead.

Aggregate metrics do not replace individual decision evidence, yet they expose trends and guard quality.

### 14.3. Distributed Traces

Traces follow decisions across services, operators, and connectors. Spans can tag rule IDs, operator types, or dataset versions; avoid placing sensitive raw payloads in spans.

## 15. Security and Access Control for Explanations

Explanations can be more sensitive than final outputs because they expose reasons, input fields, policies, and internal thresholds.

Principles:

- Show only evidence the viewer is authorized to see.
- Mask or redact personal info, tokens, and secrets.
- Hide internal rules or security thresholds from unauthorized audiences.
- Tailor explanations differently for end users, support operators, and auditors.
- Audit access to sensitive explanations.
- Enforce retention windows and scope policies.
- Prevent users from editing recorded evidentiary explanation records.

### 15.1. Multi-Level Explanation Detail

End users may need only reason codes and concise summaries. Support staff may need masked field evidence. Authorized auditors may need rule versions and detailed provenance.

Design detail tiers by role and purpose. Never serve one full payload to every caller.

### 15.2. Tamper Resistance

For critical decisions, store append-only audit events, checksums, or record signatures. The goal is detecting unauthorized modifications and proving explanations match original evaluations. Mechanisms must fit the threat model and supplement—never replace—access control.

## 16. Cost and Explanation Collection Strategies

Recording full record-level detail everywhere inflates storage, CPU, and network traffic. Not all workloads warrant equal detail.

Strategies:

- **Always-on summary:** always save outcome, reason codes, versions, and correlation IDs.
- **On-demand detail:** materialize deep lineage only upon investigation request.
- **Sampling:** store deep detail for a percentage of traffic or requests.
- **Selective capture:** capture full detail for high-risk decisions or failures.
- **Aggregated provenance:** store partitions, snapshots, counts, and expressions rather than individual records.
- **Retention tiers:** retain summaries longer and detailed evidence shorter per policy.

If building explanations post-hoc on complaint, ensure source snapshots and logic versions remain retained for reconstruction. Otherwise, capture minimal summaries/evidence right at decision time.

## 17. Testing Explanation Quality

A system can return the right answer yet give wrong or incomplete explanations. Test explanations as first-class parts of the contract.

### 17.1. Testing Reason Codes

For each input fixture, assert:

- Right outcome.
- Right reason codes.
- Evidence points to accurate fields/sources.
- Accurate rule/version metadata.
- Explanations never cite unevaluated conditions.

### 17.2. Testing Lineage

- Every output column maps to accurate source lineage.
- Join lineage preserves record relationships.
- Aggregate lineage matches contributing records.
- Filter lineage captures selection/rejection rules when required.
- Schema and snapshot references remain retrievable.

### 17.3. Testing Why-Not Explanations

Create fixtures covering every elimination path: false predicate, null/unknown, join miss, constraint conflict, policy filter, limit, and incomplete execution. Assert `rejected`, `not evaluated`, `failed`, and `pending` remain distinct.

### 17.4. Testing Counterfactuals

Perturb single inputs deliberately and verify explanations name the exact changed conditions. When rules interact, test simultaneous changes and forbid claiming single-field causality without proof.

### 17.5. Testing Security

- Underprivileged roles cannot view sensitive evidence.
- Secrets never leak into messages, traces, or logs.
- Masking behaves consistently across UI and API.
- Access to controlled explanations generates audit events.

### 17.6. Testing Replay

Replay identical snapshots and versions, comparing outcomes, reason codes, and evidence. When accepted nondeterminism causes divergence, explanations must note the cause and degree of non-reproducibility.

## 18. End-to-End Explanation Design Example

Suppose a pipeline decides which orders require manual review.

Logic specification:

```text
decision review_order(order, customer):
    high_amount = order.amount > 200
    restricted_country = customer.country in REVIEW_COUNTRIES

    if high_amount or restricted_country:
        return MANUAL_REVIEW
    else:
        return AUTO_APPROVE
```

Input:

```json
{
  "order": {
    "id": "ORD-1042",
    "amount": 250.00
  },
  "customer": {
    "id": "CUS-17",
    "country": "VN"
  }
}
```

Suppose `REVIEW_COUNTRIES` does not contain `VN`. Explanation:

```text
Decision: MANUAL_REVIEW

Evidence:
  order.amount = 250.00
  threshold = 200.00
  high_amount = TRUE

  customer.country = VN
  VN in REVIEW_COUNTRIES = FALSE

Reason:
  AMOUNT_THRESHOLD matched

Rule version:
  review-order@3.4

Input snapshot:
  order-event-offset = 918221
  customer-profile-version = 17
```

The explanation shows either condition suffices for `MANUAL_REVIEW`; here, `high_amount` matched. Do not claim both conditions caused the outcome.

Simple counterfactual:

```text
If amount drops to 200.00 or lower,
and country remains VN under the same rule version,
both conditions become false and the outcome becomes AUTO_APPROVE.
```

This assumes no other rules or external policies influence the decision.

## 19. Anti-Patterns in Explainability Design

| Anti-pattern | Issue | Better Approach |
| --- | --- | --- |
| Storing only the outcome | No basis for explanation | Store reason codes, evidence, and versions. |
| Using execution plans as business explanations | Plans show how work ran, not why outputs qualified | Pair rule traces with data provenance. |
| Explaining only selected items | Users cannot see why alternatives were excluded | Support why-not with evaluated/rejected/not evaluated states. |
| Writing free-form prose | Hard to test, translate, and integrate | Store structured explanation records. |
| Re-running logic to explain after the fact | Data/logic may have changed or side effects repeated | Capture evidence at run time or rebuild from snapshots/versions. |
| Logging entire payloads | Expensive and risks exposure | Store references, mask values, and enforce permissions. |
| Omitting rule/schema versions | Old decisions become unreproducible | Version logic and input contexts. |
| Treating lineage as causality | Overstates evidence | Separate dependency from causal claims. |
| Ignoring nulls and unevaluated conditions | Explanations mislead | Record TRUE/FALSE/UNKNOWN and evaluation states. |
| Omitting conflict resolution | Unclear why one rule overrode another | Record priorities, agendas, and branch decisions. |
| Merging planned and completed actions | Reports success when actions failed | Track attempted, completed, and failed separately. |

## 20. Workflow for Building Explainability

When adding explainability to a query, rule engine, or controller, follow these steps:

1. **Define the questions:** do users need to know why outputs appeared, why candidates were excluded, or why actions ran?
2. **Choose granularity:** dataset, column, row, decision, or constraint level.
3. **Define reason codes:** stable, documented, and versioned across semantic changes.
4. **Identify evidence:** input fields, rules, predicates, constraints, and evaluation states.
5. **Design lineage:** sources, transformations, snapshots, schemas, and output references.
6. **Capture execution context:** logic versions, configs, actors, timestamps, and correlation IDs.
7. **Define why-not states:** separate rejected, not evaluated, failed, and pending.
8. **Specify replay/counterfactuals:** document assumptions and separate recorded from hypothetical explanations.
9. **Design permissions:** masking, roles, retention, and access auditing.
10. **Control costs:** summaries, sampling, on-demand detail, or aggregated provenance.
11. **Test thoroughly:** outcomes, reasons, evidence, lineage, security, and replays.
12. **Integrate observability:** link explanations to traces, logs, metrics, and execution plans.

## 21. Connection to Declarative Programming

Declarative programming separates what users want from how engines execute it. That separation grants optimization freedom while leaving users needing evidence to understand outputs.

An explainable system answers two groups of questions:

- **Semantic:** which data and rules make this result or decision valid under the specification?
- **Operational:** which engine, operators, connectors, and dependencies executed the specification, under which versions and states?

SQL lineage traces data origins; rule traces reveal matched conditions; constraint explanations identify conflicting bounds; Java pipeline instrumentation reveals which stage kept or dropped items; desired-state explanations show which actions controllers chose to converge. Linking evidence via IDs and versions empowers users to understand outcomes without guessing.

## Conclusion

Designing explainability starts with the specific questions users need answered. Store outcomes alongside reason codes, evidence, lineage, rule/schema versions, and input references; explain both selected results and rejected candidates; separate dependencies from causal claims; and connect explanations to execution traces for operational verification.

Explanations must reflect the actual execution rather than silently recomputing over newer data or logic. For critical systems, enforce access controls, masking, retention, and audits. When explanations become a structured part of the system contract, declarative results grow easier to inspect, reproduce, and trust.
