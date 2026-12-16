# Reviewing Explainability, Testability, and Reproducibility of Results

## 1. Why Review These Three Capabilities?

Declarative programming describes desired results, relationships, or states; the engine decides how to execute them. This separates intent from step-by-step execution, while creating a design requirement: reviewers must understand why the system produced a result, verify that the result matches semantics, and reproduce the result when investigating or changing engines.

The three capabilities are interrelated:

- **Explainability:** The ability to trace from intent and data to the result, identifying which rules or transformations had an effect.
- **Testability:** The ability to supply controlled inputs, verify semantics with an oracle, and detect deviations.
- **Reproducibility:** The ability to re-run the same specification on the same data context and configuration to obtain equivalent results.

A system with extensive logs yet no saved versions or snapshots remains hard to reproduce. A system with passing tests that cannot explain a critical decision remains hard to review. A query with a clean execution plan but no independent expected result has not proven correctness.

## 2. Scope of a Design Review

The review must inspect the specification, data, engine, and output together:

| Component | Review Question |
| --- | --- |
| Intent/specification | Is business intent described clearly and unambiguously? |
| Data contract | Are schemas, nulls, units, keys, and semantics defined? |
| Engine | Are execution semantics and the optimizer understood? |
| Extension/connector | Are external functions and sources clear on versions, permissions, and side effects? |
| Output | Does the result have clear identity, ordering, and meaning? |
| Evidence | Are suitable traces, witnesses, plans, or provenance available? |
| Tests | Do independent oracles and representative fixtures exist? |
| Replay | Can the exact snapshot and execution context be restored? |

Do not review solely from source text. A short specification can produce a complex plan, invoke multiple connectors, or depend on data with unclear semantics.

## 3. Distinguishing Explainability, Testability, and Reproducibility

These three concepts answer three distinct questions:

| Capability | Core Question | Typical Evidence |
| --- | --- | --- |
| Explainability | Why did this result appear? | Rule trace, query plan, provenance, model witness |
| Testability | Does the result match the contract? | Expected output, invariants, properties, contract tests |
| Reproducibility | Can it be re-run under identical conditions? | Snapshots, specification versions, engine/config manifests |

A trace is not an expected result. An expected result is not an execution manifest. A manifest alone also does not prove correctness. A good design links all three forms of evidence via stable execution IDs and versions.

## 4. Asking Review Questions Along the Path from Intent to Output

Execution can be viewed as a chain:

~~~text
Business intent
      |
      v
Declarative specification
      |
      v
Resolved model / logical plan
      |
      v
Optimized / physical execution
      |
      v
Result or state transition
      |
      v
Evidence, tests and replay manifest
~~~

At each boundary, the reviewer must ask:

- What meaning is preserved?
- What information is normalized or discarded?
- Can we trace back to source locations or input identities?
- Can the transformation step be tested independently?
- Which versions and configurations affect the result?

If a transformation step cannot be observed or verified, that is a gap in the design.

## 5. Multi-Layered Explainability

Explainability is not just a single summary sentence at the end. Consider at least four layers:

1. **Intent:** Which requirement is the system trying to satisfy?
2. **Semantics:** Which conditions, data types, rules, and constraints are in effect?
3. **Execution:** Which plan or rule path did the engine choose?
4. **Outcome:** Which inputs contributed to the output, and which invariants does the result satisfy?

Not every user needs all four layers. Business users need understandable reasons; engineers need plans and diagnostics; auditors need verifiable identities, versions, and evidence.

## 6. Explanations Must Match the Recipient's Question

A useful explanation answers a concrete question:

- Why was this row excluded?
- Why does this total have this value?
- Why did the solver pick this assignment?
- Why has desired state not converged yet?
- Why did the query slow down after a schema change?
- Why did results change between two runs?

Do not dump the entire internal plan to every user. Provide detail suited to the role while keeping an execution ID to drill deeper when authorized.

## 7. Distinguishing Logical Plans from Physical Plans

The logical plan expresses transformations according to query semantics. The physical plan expresses how the engine intends to execute those transformations.

Example:

~~~text
Logical:
  Scan Orders
  Filter status = PAID
  Group by customer_id
  Sum total

Physical:
  Partitioned Scan
  Predicate Pushdown
  Partial Aggregate
  Exchange
  Final Aggregate
~~~

Reviews must confirm the physical plan preserves the semantics of the logical plan. Optimization may reorder or change operator implementations, but must not alter the result set defined by the contract.

## 8. SQL: Explaining via Query Plans and Semantics

For SQL, reviewers should inspect:

- Effective projections and predicates.
- Join keys and join types.
- Grouping and aggregates.
- NULL semantics.
- Type coercion.
- Ordering and pagination.
- Estimated/actual cardinality.
- Indexes, partition pruning, and connector pushdown.

Example:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

`EXPLAIN` shows how the engine expects to run the query. `EXPLAIN ANALYZE` can provide actual measurements, though it typically executes the query; check side effects and load before using it in production.

## 9. SQL: Do Not Assume Ordering Unless Requested

A query without `ORDER BY` guarantees no output order. Physical order, indexes, or plans may change between runs.

If results are paginated or compared across snapshots, a stable order is required:

~~~sql
SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 100;
~~~

Tie-breaking with a stable key prevents two rows with the same timestamp from shifting arbitrarily. The review must also clarify how `NULL`s are sorted and whether collation has any effect.

## 10. SQL: NULL and Three-Valued Logic

SQL predicates yield `TRUE`, `FALSE`, and `UNKNOWN`. `WHERE` retains a row only when the condition is `TRUE`.

Example:

~~~sql
WHERE payment_status <> 'FAILED'
~~~

If `payment_status` is `NULL`, the expression returns `UNKNOWN` and the row is excluded. Reviewers must confirm whether that matches business intent.

Tests should have separate cases for `NULL`, missing at ingestion, empty values, and invalid values. Do not collapse them into a single "no data" state.

## 11. SQL: Reviewing Joins and Aggregates

An incorrect sum may come from a join multiplying rows rather than from `SUM`.

Reviewers must check:

- Expected cardinality of each relation.
- Are keys unique?
- Is the join one-to-one or one-to-many?
- How does `COUNT(*)` differ from `COUNT(column)` with `NULL`s?
- Is `DISTINCT` masking duplicates?
- Do group keys involve normalization or collation?

Create a small fixture with one order having multiple payments to verify semantics. If the intent is merely checking whether a successful payment exists, `EXISTS` often expresses intent more clearly than joining and stripping duplicates with `DISTINCT`.

## 12. Java Stream: Reviewing Pipelines and Purity

Java Stream describes a transformation pipeline. Reviewers must recognize:

- Intermediate operations are typically lazy.
- Terminal operations trigger the pipeline.
- Are predicates/mappers pure or side-effecting?
- Do collectors have the right semantics?
- Is encounter order preserved?
- Does parallel execution alter behavior?

Example:

~~~java
List<OrderSummary> summaries = orders.stream()
    .filter(Order::isPaid)
    .map(this::toSummary)
    .toList();
~~~

Pure predicates and mappers enable independent testing, easier reasoning, and reduced dependence on execution order.

## 13. Java Stream: Parallelism and Ordering

Parallel streams can process elements in different orders. On an ordered stream, terminal operations like `forEachOrdered` can preserve encounter order, though this may hurt performance.

Reviews must determine:

- Does the result depend on order?
- Is the collector associative and suitable for parallelism?
- Is there shared mutable state?
- Are there race conditions or side effects?
- Does the comparator have a stable tie-breaker?

Do not use logging order as evidence of business ordering. If order matters, model it explicitly in the data and operations.

## 14. Logic Programming: Explaining via Proofs or Derivations

In logic programming, conclusions are derived from facts and rules. An explainable system should reveal:

- Which facts were used.
- Which rule ID/version fired.
- Variable bindings.
- The inference branch producing the conclusion.
- Which facts were negated or absent under engine semantics.

Example:

~~~text
eligible(alice)
  <- employee(alice)
  <- trained(alice)
  <- available(alice, MON)
~~~

A proof trace explains why the engine inferred `eligible(alice)`. It does not prove source facts are accurate; the source and validity window of facts must still be verified.

## 15. Logic: Checking Closed-World Assumptions and Negation

A rule such as:

~~~text
eligible(Person) if employee(Person)
  and not blocked(Person)
~~~

may rely on negation-as-failure: failing to find `blocked(Person)` suffices to fire the rule under engine semantics.

Reviews must ask whether the `blocked` source is complete and synchronized. If the source failed or has not loaded, "fact not found" should not automatically be treated as "fact is false" when the system requires open-world semantics.

Tests must distinguish an absent fact, an unready source, and a source access error.

## 16. Constraint Solvers: Explaining Status and Witnesses

For constraint solvers, important output is not only the assignment. Explicitly record:

- `SAT`: a SAT solver found a model satisfying the formula; `FEASIBLE` typically indicates an optimization solver found a valid solution.
- `UNSAT/INFEASIBLE`: no solution exists under the submitted model.
- `OPTIMAL`: the solver proved the solution achieves the optimal objective under the model.
- `UNKNOWN/TIMEOUT`: no conclusion reached within the allocated budget.

A model witness shows a concrete assignment. Reviewers should validate witnesses using an independent evaluator to confirm critical business invariants.

## 17. Constraint Solvers: Explaining Optimality and Unsatisfiability

If there is an objective, distinguish the best incumbent found so far from a proven optimal solution. Record the objective value, bound, and solver status if the engine provides them.

If `UNSAT`, an unsat core can isolate conflicting constraints. A core is not necessarily minimal and does not decide which requirement should change.

Every constraint should have a stable ID, business description, and source location so reviewers can trace back to the original specification.

## 18. DSLs: Preserving Links from Source to Execution

DSLs are typically parsed and compiled through multiple representations:

~~~text
DSL source
    |
    v
AST
    |
    v
Typed IR
    |
    v
Logical plan
    |
    v
Physical plan
~~~

Reviews need source maps or metadata to trace an operator in a plan back to the DSL expression, file, and line. When the compiler normalizes or rewrites, mappings must retain multiple source locations if one operator originates from several expressions.

A reviewable DSL should have a clear grammar, early type checking, and diagnostics pointing to exact locations.

## 19. Desired State: Explaining Diffs and Reconciliation

A desired-state system must report:

- Which desired generation/version is being applied?
- When was observed state read?
- What differences were detected?
- Which actions were planned?
- Did the actions succeed?
- Which reconciliation confirmed the target state was met?

Example:

~~~text
Desired replicas: 4
Observed replicas: 2
Difference: +2 replicas
Action: request scale-up
Result: accepted
Next observation: replicas = 4
Condition: Ready
~~~

A `Ready` status must reflect observed state confirmed under the semantic contract, not merely that a change request was submitted.

## 20. Testability Starts with Clear Boundaries

A testable design usually separates pure interpretation and decision logic from adapters performing I/O:

~~~text
Input data + specification
          |
          v
Pure evaluation / planning
          |
          v
Decision or execution plan
          |
          v
Adapters: database, API, filesystem, broker
~~~

The pure core can be tested with fixtures without databases or networks. Adapters are tested separately for contracts and failure behavior.

Do not mock everything to the point where tests merely verify the implementation called the right mocks. Integration tests are needed to prove adapters truly interact properly with external systems.

## 21. Test Seams and Dependency Injection

A test seam is a boundary allowing a dependency to be swapped with a fixture or test implementation.

Explicitly control dependencies such as:

- Clock.
- Random generator.
- Data sources.
- Connectors.
- Function registries.
- Solver backends.
- External APIs.
- Desired-state stores.

Dependency injection lets tests replace dependencies without changing semantics. Do not pass a large service object carrying broad permissions when an evaluator only needs a small read-only interface.

## 22. Building Independent Test Oracles

An oracle determines the correct output for a given input. A weak oracle can replicate the exact same bug as the implementation.

Oracle sources include:

- Expected results validated by the domain owner.
- A simple reference evaluator.
- Business invariants.
- Manual calculation on small fixtures.
- Reconciled results from a trusted system.

Do not simply run the same implementation twice and compare outputs. For a query optimizer, compare the optimized plan against an independent reference evaluator or a plan with the tested rewrite disabled.

## 23. Golden Tests and Snapshot Tests

Golden tests store reviewed inputs and expected outputs. They are useful for complex output structures or compiler-generated IRs.

Control the following:

- Version fixtures.
- Normalize ordering when order has no meaning.
- Strip random timestamps or identifiers from snapshots.
- Review diffs whenever expected outputs change.
- Never auto-accept new snapshots just to make tests pass.

Snapshot tests show that output changed; they do not by themselves determine whether that change is right or wrong.

## 24. Property-Based Testing

Property-based testing generates many inputs to verify general invariants.

Example for filtering:
- Every output element comes from the input; under bag semantics, an element's multiplicity does not increase through filtering.
- Every output element satisfies the predicate.
- No element is duplicated if semantics are set-based.
- Encounter order is preserved if the API guarantees ordered behavior.

For desired state:
- When observed state equals desired state, the planner generates no mutating actions.
- Applying a plan successfully and reconciling again does not keep generating the same action.

Properties should be stated in terms of semantics rather than copying the internal algorithm directly.

## 25. Metamorphic Testing

Metamorphic testing checks relationships across multiple runs when full expected outputs are hard to know beforehand.

Examples:
- Permuting inputs does not change the result of an order-independent aggregation using an appropriately associative operation; for floating-point, compare within a defined tolerance.
- Adding a row that fails the predicate does not change filter output.
- Converting units to another unit and normalizing back must preserve values within allowed error.
- Running a second reconciliation after reaching desired state produces no further mutations.

Applicability conditions must be specified. Input permutation must not be expected to preserve output if a query has `LIMIT` without stable ordering.

## 26. Differential Testing

Differential testing compares two implementations or two execution paths on the same inputs:

- Interpreter vs. compiled DSL.
- SQL backend vs. reference evaluator.
- Sequential Stream vs. parallel Stream.
- New solver encoding vs. reference encoding.
- Optimizer enabled vs. disabled.
- Old vs. new controller version.

Compare by output keys, `NULL` semantics, duplicates, and ordering. Comparing only row counts lets differing outputs with equal cardinality slip through.

## 27. Mutation Testing

Mutation testing intentionally introduces small changes into specifications or implementations to check whether tests catch deviations.

Example mutations:
- Change `>=` to `>`.
- Drop a predicate.
- Change `INNER JOIN` to `LEFT JOIN`.
- Drop a constraint.
- Flip minimize/maximize.
- Alter a unit conversion factor.
- Remove a tenant security predicate.

If the suite still passes, tests may lack boundary cases or have a insufficiently independent oracle.

Not every mutation is syntactically valid; distinguish equivalent mutants from mutants that alter semantics.

## 28. Model-Based Testing for Desired State

For controllers, build a simple model describing expected state transitions:

~~~text
Observed != Desired
       |
       v
Plan action
       |
       v
Apply action
       |
       v
Observe again
       |
       v
Desired == Observed?
   |             |
  yes            no
   |             |
  Ready       Reconcile again
~~~

Test scenarios:
- Action succeeds.
- Action temporarily fails.
- Action succeeds, but observation is delayed.
- External actor mutates state.
- Spec changes between two reconciliation loops.
- Controller restarts after dispatching an action.

Test models must include eventual consistency and retries rather than assuming external systems update instantaneously.

## 29. Testing Determinism

A deterministic system produces identical contract-defined results for identical inputs and execution context.

Common sources of nondeterminism:
- Current time.
- Randomness.
- Unordered collections.
- Concurrent races.
- Floating-point reduction order.
- Changing external APIs.
- Different database snapshots.
- Locale, timezone, or collation.
- Solver seeds or heuristics.

Reviews must specify which sources are allowed to be nondeterministic and which must be pinned or recorded.

## 30. Floating-Point and Operation Ordering

Floating-point addition is not associative in practice due to rounding:

~~~text
(a + b) + c
~~~

can differ from:

~~~text
a + (b + c)
~~~

Parallel aggregation may group additions differently from sequential execution. When the domain requires exact monetary figures, use decimal/fixed-point types with explicit scale and rounding policies.

When floating-point is appropriate, tests should use a domain-defined tolerance instead of unnecessary bitwise comparisons.

## 31. Clock, Timezone, and Randomness

Do not let reproducible logic read a global clock or generate unseeded randomness directly.

Instead, inject:
- Clock or evaluation timestamp.
- Timezone and calendar policy.
- Random seed or random source.
- Locale/collation where relevant.

For instance, an "overdue" rule needs the evaluation timestamp and deadline timezone. Recording only the date a test ran is insufficient to reproduce boundary-of-day decisions.

## 32. Hermetic Tests and External Dependencies

Hermetic tests do not depend on uncontrolled external services.

To build stable tests:
- Use fixtures or version-pinned test containers/services.
- Stub clocks and external APIs when testing pure logic.
- Write dedicated contract tests for adapters.
- Control the schema, collation, and timezone of test databases.
- Do not depend on mutating production data.
- Do not use production credentials in tests.

Tests verifying real integrations still need an integration environment; the goal is pinning dependencies so results can be understood and reproduced.

## 33. Data Snapshots and Transaction Boundaries

The same query on two different snapshots can yield different results even if the specification did not change.

Replay manifests should identify:
- Snapshot ID or transaction timestamp.
- Source partitions and offsets.
- CDC watermark.
- Isolation level.
- Read timestamp if supported by the database.
- External data sources and corresponding versions.

If multiple sources lack a shared snapshot, document the consistency boundary and replay limitations. Do not claim exact reproducibility when source data was only captured roughly around the same time.

## 34. Execution Manifests for Replay

A minimal manifest may include:

~~~yaml
execution_id: exec-20261209-0042
specification:
  id: monthly-revenue
  version: 7
  hash: sha256:...
inputs:
  orders_snapshot: orders-snap-20261208
  payments_offset: partition-set-1842
runtime:
  engine_version: 4.2.1
  connector_versions:
    orders: 2.3.0
    payments: 1.8.4
  function_library: 5.1.0
settings:
  timezone: Asia/Ho_Chi_Minh
  locale: vi-VN
  random_seed: 481516
~~~

The manifest should include factors that genuinely affect system semantics. Do not put secrets or raw credentials in manifests; use access-controlled references.

## 35. Version Functions, Connectors, and Optimizers Too

Specification version alone is insufficient. Results can change when:
- Function implementations change.
- Connectors change parsing or pushdown behavior.
- Database collations change.
- Optimizer rewrites change.
- Solver versions or seeds change.
- Schema registry resolutions change.

Replays must pin versions or record the exact implementations used. If an external component cannot be pinned, document the limitation and retain sufficient input/response evidence for investigation.

## 36. Reproducibility Does Not Mean Keeping the Same Physical Plan

An optimizer can pick a different physical plan while preserving semantics. A replay can be considered equivalent if outputs and published guarantees match, even if operator ordering or parallelism differs.

Distinguish:
- **Bitwise reproducibility:** Identical output bytes.
- **Semantic reproducibility:** Equivalent output under the contract.
- **Operational reproducibility:** Reconstructing the execution path closely enough to analyze performance or failures.

Reviews must specify which guarantee is actually required. Do not demand bitwise equality if outputs include timestamps or meaningless order; equally, do not accept semantic drift just because row counts match.

## 37. Replays Must Control Side Effects

Re-running a read query carries far less risk than re-running write commands or request-sending functions.

Replay modes must:
- Disable or stub write side effects.
- Use idempotency keys if commands must be invoked.
- Route outputs to an isolated sink.
- Keep external calls in mock/recorded-response mode when appropriate.
- Distinguish dry-run from apply.
- Explicitly document whether replay can mutate external state.

Never replay a production workflow just to reproduce a bug if it could resend payments, notifications, or create duplicate resources.

## 38. Designing Tests for Side Effects and Transactions

For operations with side effects, test:
- Authorization to perform the action.
- Number of times the action is invoked.
- Idempotency on retry.
- Transaction boundaries.
- Outbox/inbox behavior.
- Compensation when a step fails.
- Outcome when a timeout occurs after an external system received the request.

Do not assume a timeout means the request was not processed. Tests must include ambiguous external outcomes where reconciliation establishes final state.

## 39. Failure Injection and Resilience Testing

A reviewable design enables fault simulation at boundaries:
- Source timeouts.
- Connectors returning invalid data.
- UDF timeouts.
- Solvers returning `UNKNOWN`.
- Database transaction rollbacks.
- Brokers delivering duplicates.
- Controller restarts.
- Policies changing between prepare and execute.

Tests confirm the system reports accurate status, releases resources, and resumes or recovers per contract.

## 40. Performance Also Needs Explainability and Reproducibility

When reviewing performance, record:
- Input size and data distribution.
- Query/spec version.
- Physical plan.
- Estimated and actual cardinality.
- CPU, memory, spill, and network.
- Concurrency and workload class.
- Warm/cold cache state.
- Engine/connector version.

A benchmark without input distribution or cache state is hard to compare across versions. Never draw scalability conclusions from a single latency number.

## 41. Testing Boundary Data and Realistic Distributions

Fixtures should cover:
- Empty input.
- Single record.
- Duplicate keys.
- `NULL` and missing values.
- Min/max values.
- Unicode and collation.
- Timestamps on timezone/daylight policy boundaries.
- Unknown enums.
- Skewed cardinality.
- Late-arriving data.
- Malformed schema records.
- Multiple tenants.

Small fixtures keep tests fast; representative datasets verify behavior under realistic skew and cardinality. Both serve distinct roles.

## 42. Security and Privacy in Explainability

Explainability can inadvertently leak data:
- Values of excluded rows.
- Sensitive join keys.
- Predicates containing secrets.
- Constraints exposing internal policies.
- Solver witnesses containing personal data.
- Replay manifests referencing restricted data.

Designs need role-based access control, data redaction, retention limits, and audited evidence access. High-level reasons can be exposed to end users while keeping row-level provenance restricted to authorized roles.

## 43. Designing Structured Diagnostics

Diagnostics should expose machine-readable fields:
- Error/warning code.
- Execution ID.
- Specification ID/version.
- Source location.
- Operator/function ID.
- Input/source reference.
- Expected/actual type or state.
- Retryability.
- Suggested next investigation step.

A "query failed" message is insufficient. At the same time, do not return raw stack traces or sensitive payloads to unauthorized callers.

## 44. Reviewing the Test Pyramid and Risk-Based Coverage

A test suite may include:

| Layer | Purpose |
| --- | --- |
| Unit | Predicates, pure functions, transformations |
| Property/model | Invariants and state transitions |
| Contract | Schemas, APIs, events, and consumer expectations |
| Integration | Databases, connectors, solvers, brokers |
| Replay | Identical snapshots and manifests |
| Acceptance | Results matching business requirements |
| Performance/resilience | Load, timeouts, and recovery |

Do not judge quality solely by line coverage. A test can execute every line without verifying the right invariants or having a trustworthy oracle.

## 45. Reviewing Acceptance Criteria Before Implementation

Acceptance criteria should be measurable:
- Given fixture X, output must equal Y under semantics Z.
- Every output row must have source lineage or an appropriate source rationale.
- Solver solutions must satisfy published invariants.
- Once desired state is reached, subsequent reconciliations produce no new mutations.
- Identical manifests and snapshots must produce semantically equivalent outputs.
- On connector timeout, execution must return a status distinguishable from an empty result.
- When policy denies access, no data is returned and no side effects occur.

Avoid criteria like "works correctly", "easy to debug", or "stable" without stating how to verify them.

## 46. Design Review Scorecard

Each dimension can be scored by maturity level:

| Level | Meaning |
| --- | --- |
| 0 — None | No mechanism or evidence |
| 1 — Manual | Possible, but depends on operators |
| 2 — Structured | Basic IDs, versions, tests, and documentation exist |
| 3 — Automated | CI gates, replay, or integrated diagnostics exist |
| 4 — Verified | Independent oracles, failure tests, and periodic audits exist |

Evaluate separately:
- Explainability.
- Testability.
- Reproducibility.
- Determinism.
- Side-effect control.
- Operational diagnostics.

Scores help spot gaps, not replace risk-based decisions. A system handling money or sensitive policies requires stronger evidence than a low-impact internal report.

## 47. Signs a Design Is Hard to Review

Re-examine when:
- A query depends on hidden clocks or randomness.
- Functions inside predicates have side effects.
- Operators, rules, or constraints lack stable IDs.
- It is impossible to tell which source snapshot was used.
- Tests only check the parser or row counts.
- Golden snapshots are auto-updated without review.
- Solver output does not distinguish feasible from optimal.
- A desired-state controller does not record reconciled generations.
- The optimizer can drop security/business predicates without invariant tests.
- Replays can write data or invoke real external APIs.
- There is no consumer inventory before deleting a field.

These are signals to investigate, not automatically bugs in every case. Reviewers must assess impact and compensating evidence.

## 48. Review Process from Start to Decision

A review session can proceed in order:

1. Read intent and acceptance criteria.
2. Inspect data contracts and semantics.
3. Walk through the logical model/plan.
4. Inspect execution, side effects, and external dependencies.
5. Verify explainability evidence.
6. Check test seams and oracles.
7. Check replay manifests and determinism.
8. Evaluate failure, security, and resource behavior.
9. Record risks, owners, and acceptance conditions.
10. Reach a decision: approve, approve with conditions, or revise.

Every finding needs severity, evidence, impact, owner, and verification method after remediation.

## 49. Synthesis Example: Reviewing a Revenue Report

Specification:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Questions the reviewer asks:

- Is `total` pre-tax or post-tax?
- Is currency uniform?
- Are there refunds or partial payments?
- How is `NULL` status handled?
- At what point is the `orders` snapshot fixed?
- Does `customer_id` include tenant scope?
- Is the result ordered or just a set?
- Can `revenue` trace back to member order IDs?
- Are there fixtures with duplicates, refunds, and `NULL`s?
- Is there an independent reference calculation?

An acceptance test can use a small fixture:

~~~text
Orders:
O1, C1, PAID, 100.00 USD
O2, C1, PAID,  50.00 USD
O3, C1, REFUNDED, 20.00 USD

Expected:
C1 -> 150.00 USD
~~~

This fixture is only valid if the business contract states refunded orders are excluded from revenue and all totals share the same currency and tax semantics. If the business allows partial refunds or multiple currencies, expand the model and expected outputs instead of silently assuming them away.

## 50. Synthesis Example: Reviewing a Shift-Assignment Solver

The model has `assigned[day]` variables and availability, coverage, and rest-time constraints.

Reviewers should require:
- Every constraint has an ID and business description.
- Every returned assignment can be checked by an independent evaluator.
- `UNSAT` includes diagnostics or unsat cores if supported by the backend.
- `OPTIMAL` is distinguished from `FEASIBLE`.
- Objectives and weights have clear units and priorities.
- Seeds, solver versions, and time budgets are recorded.
- Fixtures cover zero, one, and multiple solutions.
- When input availability changes, which properties/invariants must always hold?

A valid assignment according to the model is insufficient if the model omits rest-between-shifts constraints. Reviews must cross-check the model against business policies with owner sign-off.

## 51. Synthesis Example: Reviewing a Desired-State Controller

Desired state requests `replicas=4`. The controller observes `replicas=2` and generates a scale-up action.

Reviewers must verify:
- Which spec version and generation were read?
- Which resource version does the observed state carry?
- Is the action idempotent?
- Does retrying after a timeout trigger duplicate scale-ups?
- When an external actor changes replicas back to 3, does the controller reconcile again?
- When the spec changes to `replicas=5` mid-action, is the stale action prevented from being misapplied?
- After reaching 4, is the next reconciliation a no-op?

Tests should simulate API timeouts after receiving requests, controller restarts, and delayed observed state. That verifies both explainability and recoverability.

## 52. Final Checklist

Before approving a design, verify:

- Are intent and semantics expressed unambiguously?
- Do input/output contracts have versions and owners?
- Can results be explained at levels appropriate for users and operators?
- Do queries/rules/constraints/desired-state specs have stable IDs or source mappings?
- Is there witness, provenance, plan, or reconciliation evidence?
- Do independent oracles and measurable acceptance criteria exist?
- Do tests cover `NULL`, missing, duplicate, boundary, and unknown values?
- Are property, metamorphic, or differential tests used where appropriate?
- Are clocks, randomness, timezones, locales, and ordering controlled?
- Are snapshots and external dependencies reproducible?
- Do manifests record specification, schema, engine, connector, and function versions?
- Do replays prevent unintended side effects?
- Are there tests for failures, timeouts, retries, and cancellation?
- Are security and privacy of diagnostics and evidence protected?
- Do performance benchmarks record workload and input distributions?
- Is there an owner for each finding and pre-release condition?

## Conclusion

A declarative design is reviewable when others can understand the intent, trace the path to the result, verify semantics via an independent oracle, and re-run it inside a defined execution context. SQL needs query semantics and plans; Java Stream needs pure pipelines and clear ordering; logic needs proof traces; constraint solvers need witnesses alongside optimality status; DSLs need source mappings; desired-state controllers need diffs and reconciliation evidence.

Treat explainability, testability, and reproducibility as architectural properties from day one. Stable IDs, versioned contracts, pure evaluation boundaries, test fixtures, independent oracles, and replay manifests make results verifiable. When this evidence is tied to acceptance criteria and review ownership, design decisions can be evaluated, explained, and maintained across engine or data changes.
