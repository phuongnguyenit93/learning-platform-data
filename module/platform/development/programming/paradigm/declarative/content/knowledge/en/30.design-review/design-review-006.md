# Evaluating Optimization Authority and Control Delegated to the Executor

In declarative programming, authors describe desired results, rules, or states; the engine decides many of the underlying execution steps. A query optimizer may reorder joins, the Java runtime may split a pipeline into multiple tasks, a constraint solver may pick search heuristics, a DSL engine may rewrite expressions, and a desired-state controller may retry and reconcile resources.

This delegation provides flexibility and performance, while raising a design question: how far can the engine decide on its own, and which limits must remain with the specification or external systems? Granting too little authority limits optimization. Granting too much allows a rewrite or retry to alter semantics, bypass access controls, consume unbounded resources, or cause unexpected side effects.

Design evaluation must separate three layers. The specification owns business meaning and invariants. The optimizer is free to choose equivalent execution strategies as long as that meaning is preserved. The executor runs the plan within granted operational, security, and resource limits. This boundary applies to SQL, Java Stream, logic/constraints, DSLs, and desired-state configurations.

## 1. Why Review Optimizer and Executor Authority?

A short declarative statement can trigger a complex chain of actions:

- An SQL query can be rewritten, reordered, pushed down, parallelized, and materialized.
- A Java Stream can evaluate lazily, split tasks, or change how results are combined.
- A constraint solver can change variable ordering, heuristics, and search strategies.
- A DSL compiler can inline functions, fold constants, or eliminate unnecessary expressions.
- A desired-state controller can retry, create resources, update fields, or delete excess resources.

These decisions are not all of the same kind. Picking a hash join over a nested-loop join is usually a physical choice. Dropping a row-level security predicate alters access control. Splitting a pure computation into multiple tasks may be safe; running a side-effecting function multiple times may not be.

A good design review must identify which decisions:

1. Belong to the specification author or business owner.
2. May be decided autonomously by the optimizer within equivalence bounds.
3. Are decided at runtime by the executor within granted budgets.
4. Require external policy or approval.
5. Must never be altered automatically because doing so risks side effects or data loss.

## 2. Distinguishing Specification, Optimizer, and Executor

The three components carry distinct responsibilities:

| Component | Primary Responsibility | Example |
|---|---|---|
| Specification | State results, conditions, invariants, and business limits | Read only `PAID` orders for the current tenant |
| Optimizer/planner | Choose an execution strategy equivalent to the specification | Reorder joins, pick index scan |
| Executor/runtime | Execute the plan and enforce resources, errors, and permissions | Allocate memory, run tasks, cancel on timeout |

### The Specification Retains Authority Over Semantics

The specification must explicitly define:

- Which data is in processing scope.
- Filter conditions and join relationships.
- Interpretation of nulls, duplicates, ordering, and aggregates.
- Rounding, overflow, and precision rules where relevant.
- Business invariants and constraints.
- Permitted side effects.
- Success conditions and distinguishable error states.

If these are unclear, the optimizer cannot know which rewrites preserve equivalence.

### The Optimizer Has Authority Over Execution Means

The optimizer may choose:

- Equivalent logical rewrites.
- Physical operators.
- Join orders and join algorithms.
- Indexes, partitions, or data access paths.
- Vectorization, fusion, and parallelism.
- Materialization or streaming.
- Evaluation order of pure expressions when semantics allow.
- Heuristics and search strategies in a solver.

This authority is always conditional: choices must stay within permitted plans and never break the contract.

### The Executor Has Authority Over Runtime Coordination

The executor may:

- Allocate and reclaim resources.
- Schedule tasks and adjust concurrency within budgets.
- Retry operations explicitly designated as safe.
- Cancel work when deadlines or quotas are exceeded.
- Choose batch sizes or runtime parallelism levels.
- Report errors and emit telemetry.

The executor must never widen access permissions, skip validation, or turn a non-idempotent operation into an unconditional retry.

## 3. Semantic Contracts Are the Boundary of All Optimization

An optimizer can only be evaluated when the contract it must preserve is known. A contract may cover:

- Result sets and record multiplicity.
- Null and unknown rules.
- Whether ordering is guaranteed.
- Precision and rounding.
- Exception and error behavior.
- Function purity or side effects.
- Transaction/isolation boundaries.
- Security predicates and tenant scope.
- Desired-state invariants.

SQL example:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

The optimizer can reorder scans, filters, and aggregates as long as the result matches SQL semantics. It cannot silently add `DISTINCT` if duplicates represent separate transactions, nor can it drop the `status` filter under the assumption that results are roughly similar.

### Equivalence Means More Than Matching a Few Samples

Two plans must be equivalent across the entire input domain permitted by the contract. Testing on a small dataset provides evidence, not a general proof.

For systems with complex semantics, combine:

- Proven or verified rewrite rules.
- Differential testing across diverse inputs.
- Property/metamorphic tests.
- Edge-case testing.
- Contract tests against real backends.

## 4. Classifying Optimizer Authority

Optimization authority can be divided into layers:

| Layer | Examples | Risk If Wrong |
|---|---|---|
| Expression transformation | Constant folding, predicate simplification | Wrong values or exceptions |
| Logical restructuring | Predicate pushdown, join reordering | Altered null/duplicate semantics |
| Physical operator choice | Hash join, sort-merge join | Performance, memory, spill |
| Coordination | Parallelism, task placement | Races, ordering, resource contention |
| Runtime adaptation | Adaptive plans, dynamic batching | Hard to reproduce, plan instability |
| Side-effect execution | Retries, write batching, reconciliation | Duplicate writes or lost data |

Each layer needs its own contracts and guardrails. Do not use a single blanket switch to govern all of them.

## 5. Logical Transformations vs. Physical Transformations

The logical plan describes the relations and operations to perform. The physical plan describes concrete operators and data access methods.

Example logical plan:

~~~text
Scan orders
  -> Filter status = PAID
  -> Group by customer_id
  -> Sum total
~~~

One physical plan might use an index scan, hash aggregate, and parallel workers; another might use a sequential scan and sort aggregate. As long as both preserve results, the optimizer may choose between them based on its cost model.

### Logical Rewrites

Common rewrites:

- Constant folding.
- Predicate simplification.
- Projection pruning.
- Predicate pushdown.
- Join reordering.
- Subquery decorrelation.
- Common subexpression elimination.
- Aggregate pushdown.

Logical rewrites must preserve semantics, including null, duplicate, overflow, and exception behavior.

### Physical Choices

Physical choices:

- Index scan vs. table scan.
- Nested-loop, hash, or merge join.
- Sort aggregate vs. hash aggregate.
- Row execution vs. vectorized execution.
- Streaming vs. materialization.
- Single worker vs. parallel workers.

Physical choices usually do not alter the result contract, though they can change latency, memory, I/O, network, and observable order when the contract leaves order unspecified.

## 6. Authority of the SQL Query Optimizer

SQL is a classic example of declarative programming: authors state the desired result relation, and the database chooses the plan.

### Commonly Delegated Authority

- Reorder inner joins when transformations are valid.
- Push filters close to sources.
- Read only required columns.
- Pick indexes or partition pruning.
- Use hash, merge, or nested-loop joins.
- Choose parallel scans/aggregates.
- Use materialized views when equivalence is guaranteed.
- Reuse plans or adjust plans based on statistics.

### Authority Not Delegated

- Dropping business predicates.
- Dropping row-level security or tenant scope.
- Changing transaction isolation unilaterally.
- Removing duplicates when the query did not request it.
- Altering precision/rounding outside the contract.
- Writing data to unspecified sinks.
- Invoking side-effecting functions outside granted permissions.

### Join Reordering and Equivalence Conditions

For inner joins under proper conditions, reordering joins generally preserves results. Outer joins, lateral joins, volatile functions, or predicates that can throw exceptions complicate rewrites.

Example:

~~~sql
SELECT a.id, b.value
FROM a
LEFT JOIN b ON b.a_id = a.id
WHERE b.active = TRUE;
~~~

The `WHERE` condition on table `b` eliminates unmatched rows, giving the query semantics close to an inner join. Moving that predicate into `ON`, however, can yield different results. The optimizer may rewrite only when equivalence is provable under SQL semantics and dialect.

### Predicate Pushdown

Pushing filters down near sources reduces data read and shuffle. Still, verify:

- Can the predicate be pushed down accurately to the connector?
- Does the source use a different collation or timezone?
- Do casts or functions change semantics?
- Are row-level policies preserved?
- Could pushdown expose sensitive literals in remote logs?

If the connector does not support equivalent semantics, the engine must keep the filter where it can execute accurately.

## 7. Authority of Java Stream and Runtime

Java Stream describes a pipeline, while the runtime decides when and on which threads stages execute.

~~~java
long total = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .mapToLong(Order::total)
    .sum();
~~~

The runtime can apply lazy evaluation and fuse stages. Switching to a parallel stream lets the runtime split the source into chunks and combine results.

### Valid Optimization Authority

- Avoiding intermediate collections when unnecessary.
- Fusing map/filter into a pipeline.
- Splitting the source into spliterator partitions.
- Choosing how to combine results per the collector contract.
- Skipping some stages when the terminal operation does not need to evaluate them, per the Stream specification.

### Semantic Limits

- Encounter order matters for `findFirst` or ordered collectors.
- Stateful operations like `sorted` and `distinct` must uphold their contracts.
- Parallel `reduce` requires proper identity and associativity.
- Side-effecting lambdas make execution order and invocation count observable.
- Functions may throw exceptions.
- Shared mutable state can cause races.

Do not rely on lambda invocation counts or execution order to perform business side effects. When an action is needed per record, use an API with explicit side-effect semantics and controlled concurrency/retries.

### Parallelism Is Bounded Authority

A parallel stream is not automatically faster. The runtime must account for source size, cost per element, splitting quality, the common `ForkJoinPool`, and contention. Applications may need dedicated executors or a different execution model when workloads require resource isolation.

## 8. Authority of Logic Engines and Constraint Solvers

In logic programming and constraint solving, the engine decides inference and search ordering.

### What the Solver May Choose

- Variable ordering.
- Value ordering.
- Branching heuristics.
- Constraint propagation strategies.
- Restart policies.
- Search parallelism.
- Caching/memoization.
- Cutoffs and search budgets within granted bounds.

### Contracts to Preserve

- `SAT` must be accompanied by an assignment satisfying all constraints.
- `UNSAT` must indicate no solution exists in the defined model.
- `UNKNOWN`/timeout must be distinguished from `UNSAT`.
- Models and domains must not be silently altered.
- The solver must not drop constraints just to find a solution faster.

### Heuristics Are Not Semantics

Changing heuristics can make the solver find a different solution or run faster/slower. If the contract only requires any valid solution, a different one remains valid. If the application requires an optimal solution per an objective, the solver must preserve the objective and optimality status.

### Authority to Stop Searching

Timeouts, memory limits, and cancellation are executor controls. When stopping due to budget exhaustion, the result should usually be `UNKNOWN` or an equivalent status with budget-exhausted metadata. Never report `UNSAT` unless the solver actually proved unsatisfiability.

## 9. Optimization Authority in a DSL Compiler

A DSL typically includes a parser, type checker, semantic analyzer, optimizer, and runtime.

The optimizer may:

- Fold constants.
- Inline pure functions.
- Eliminate dead expressions.
- Simplify predicates.
- Fuse operators.
- Reorder independent expressions.
- Push computations down to a query engine.

### Pure vs. Impure Functions

Pure functions always return the same result for the same input and cause no side effects. Optimizers can safely inline, memoize, or eliminate redundant calls.

Impure functions may read clocks, randomness, environment, databases, or make external requests. Never assume such calls can be reordered, duplicated, or eliminated.

DSLs should classify functions by effects/capabilities rather than relying on naming or author promises.

### Static Type and Effect Checking

A type system checks data types; an effect system can express whether an expression performs reads, writes, network calls, or admin actions. Effect annotations tell both the optimizer and reviewers what permissions are needed.

Illustrative notation:

~~~text
pure normalize(value: String) -> String
read orders(scope: Tenant) -> Stream<Order>
write save(result: Report) -> Effect<Write>
admin createIndex(target: Table) -> Effect<Admin>
~~~

This is illustrative notation, not syntax from a specific DSL.

## 10. Desired-State Controllers: Reconcile Authority and Action Limits

A desired-state controller is authorized to observe current state and take actions to converge toward desired state.

The controller may:

- Retry transiently failing operations.
- Skip updates when the resource already matches.
- Choose batching and concurrency.
- Compute diffs and patch owned fields.
- Order dependencies safely.
- Back off under API throttling.

The controller must not unilaterally:

- Delete resources outside its ownership scope.
- Modify fields owned by another controller.
- Expand namespace or tenant scope.
- Bypass security policies in order to reconcile.
- Repeat non-idempotent operations without deduplication.
- Interpret an omitted desired field as an explicit delete unless specified by the contract.

### Reconciliation Is an Authorized Loop

~~~mermaid
flowchart TD
    A[Desired specification] --> B[Resolve identity and scope]
    B --> C[Read observed state]
    C --> D[Compute diff and plan]
    D --> E[Authorize each action]
    E -->|Allowed| F[Apply bounded changes]
    E -->|Denied| X[Report blocked state]
    F --> G[Observe result]
    G --> H{Converged?}
    H -->|Yes| I[Ready]
    H -->|No| J[Retry with policy and budget]
    J --> C
~~~

Every reconcile loop needs retry limits, deadlines, and explicit action permissions. Unbounded loops can trigger API storms or oscillating state.

## 11. Optimization Authority Is Not Authority to Change Meaning

A common design mistake is granting optimization authority through overly broad mechanisms—assuming that letting the engine choose how to execute means it can skip steps it deems unnecessary.

Separate:

- Optimizing execution strategy.
- Changing semantics.
- Changing data scope.
- Changing permissions.
- Changing side effects.

Only the first belongs to normal optimizer freedom. The rest require specification changes, policies, or explicit approvals.

### Examples of Boundaries

| Request | May Optimizer Decide Autonomously? | Reason |
|---|---|---|
| Choose hash join over nested-loop | Yes | Physical plan choice if equivalent |
| Drop columns unused in output | Yes | Safe projection pruning |
| Drop tenant predicate | No | Alters security scope |
| Switch `SUM` to approximate sum | No by default | Alters accuracy contract |
| Retry read-only query | Conditionally | Requires idempotency and appropriate deadline |
| Retry payment write | No by default | Risks duplicate side effects |
| Change solver heuristic | Yes | Provided model/objective and status semantics hold |
| Drop hard constraint | No | Changes the model |
| Delete extra resources outside ownership | No | Exceeds management scope |

## 12. Resource Governance Belongs to the Executor

Even a semantically equivalent plan can consume unacceptable resources.

The executor needs explicit budgets:

- Deadlines and timeouts.
- CPU quotas.
- Memory limits.
- Maximum concurrency.
- I/O and network budgets.
- Maximum rows/bytes scanned.
- Maximum output size.
- Solver search budget.
- Retry counts and backoffs.
- Reconcile rates and API request budgets.

### Budgets Must Have an Owner

Budgets can originate from:

- Platform policy.
- Tenant quotas.
- Job specifications.
- Service-level objectives.
- Approved operator overrides.

Never allow users to raise their own quotas inside the same specification they submit for execution.

### Behavior When Exceeding Budget

The executor needs clear outcomes:

- Cancel and return timeout.
- Return partial results if permitted by contract.
- Stop at a resumable checkpoint.
- Throttle concurrency.
- Enqueue or defer.

Never silently return incomplete results when the contract requires completeness.

## 13. Adaptive Optimization and Runtime Modification Authority

Some engines adapt plans using runtime execution metrics:

- Adaptive query execution.
- Dynamic partition pruning.
- Runtime filters.
- Re-optimization based on actual cardinality.
- Dynamic batch sizing.
- Worker autoscaling.

These techniques improve performance when initial estimates are wrong, while introducing runtime variability.

### Conditions for Safe Adaptive Plans

- Every candidate plan preserves semantics.
- Policies and security predicates are enforced in every branch.
- Resource budgets are not breached by adaptive expansion.
- Plan changes are recorded.
- Adaptation can be halted or bounded.
- Transaction boundaries and side-effect ordering remain within contract.

### Runtime Adaptation and Reproducibility

Two runs of the same query may use different physical plans due to changing statistics, caches, parameters, or cluster load. When reproducibility is needed, record plan fingerprints, engine versions, statistics snapshots, parameter classes, and adaptive decisions.

Plan pinning can help in stable workloads, though it reduces adaptability to changing data and infrastructure. Pin only with supporting evidence and a scheduled revisit mechanism.

## 14. Hints and Author Intervention Authority

Optimizer hints let authors suggest or enforce specific choices:

- Join order.
- Indexes.
- Parallelism.
- Materialization.
- Distribution strategies.

Hints can be:

- Advisory: the optimizer may ignore them.
- Directive: forces the engine to comply if valid.
- Guardrail: forbids certain plans from being selected.

Design reviews must clarify hint types, scopes, precedence, and behavior when a hint cannot be applied.

### Hints Should Not Replace Business Rules

Never use an optimizer hint to fix a semantically broken query. Nor use hints as a security boundary; access control must be enforced by policies and credentials.

### Tracking Stale Hints

Hints can become harmful as data distributions or engine versions evolve. Attach an owner, rationale, review date, and supporting metric. When no longer needed, remove the hint and re-benchmark.

## 15. Determinism, Ordering, and Reproducibility

Optimizer freedom can alter execution order. This is not a bug when the contract does not promise ordering and operations are appropriately associative/commutative.

Points to review:

- SQL guarantees no row order without `ORDER BY`.
- Parallel aggregates can combine in different orders.
- Floating-point addition is not strictly associative due to rounding.
- Solvers may return different solutions across runs.
- Rule engines may fire rules in different sequences if agenda strategies change.
- Reconcilers may observe resources in varying orders.

### When Deterministic Behavior Is Required

- Define a total ordering when order is part of the contract.
- Use explicit numeric types and rounding policies.
- Pin seeds and heuristics when tests require reproducibility.
- Restrict side effects inside functions.
- Record engine/configuration versions.
- Separate semantic results from execution-order traces.

Deterministic mode can carry overhead. Enable it only where contracts or debugging require it, and document its limits.

## 16. Side Effects and Retry Authority

Retries are an important executor capability, yet unsafe for many operations.

### Classifying Operations

| Type | Typically Safe to Retry? | Condition |
|---|---|---|
| Pure computation | Yes | No external state dependencies |
| Read query | Usually yes | Appropriate snapshot/consistency and deadline |
| Idempotent PUT/update | Conditionally | Same key and same intended state |
| Insert/create | No by default | Idempotency key or unique identity |
| Payment/send email | No by default | Deduplication or compensation |
| Delete | Conditionally | Stable resource identity and delete semantics |
| Desired-state reconcile | Usually yes | Idempotent reconcile actions and clear ownership |

### Retry Budgets

Bound attempts, backoff, jitter, and total deadline. Retry storms can worsen overload during ongoing incidents.

### At-Least-Once vs. Exactly-Once Claims

A runtime may deliver events at least once and require idempotent consumers. Never claim exactly-once solely because of a retry wrapper; inspect transactions, offsets, sink commits, and failure windows.

## 17. Security Boundaries During Optimization

Optimizers and executors operate on potentially sensitive data. Every rewrite must preserve security semantics:

- Row-level security.
- Column masking.
- Tenant isolation.
- Data classification.
- Function capabilities.
- Source/sink authorization.

### Security Predicates Must Survive Rewrites

If a tenant predicate is injected by a policy engine, it must remain in every logical and physical plan. Never let query rewrites, view expansion, or connector pushdown drop security predicates.

### Connector Pushdown

When pushing filters down to remote sources:

- The connector must use appropriate credentials.
- Predicates and parameters must not leak secrets.
- Source semantics must be compatible.
- Audits must record the actual resources read.

### Plan Caches

Plan caches must never reuse another principal's authorization decisions across differing security contexts. Plan structures may be cached, but each execution must be authorized or the policy context must be included in the cache key.

## 18. Explainability and Observability

If an engine is delegated optimization authority, operators must be able to see what it decided.

A useful execution record should include:

- Specification revision/hash.
- Logical plan fingerprint.
- Physical plan or plan summary.
- Engine/optimizer version.
- Connector and dependency versions.
- Key statistics or parameter classes.
- Applied optimization rules.
- Adaptive decisions.
- Resource budgets and actual usage.
- Warnings, fallbacks, and skipped optimizations.
- Enforced security scope.
- Runtime metrics and outcome.

### Explain Is Not Just for SQL

Other engines need explainability too:

- Java pipelines: stages, parallelism, thread pools, and allocation profiles.
- Solvers: heuristics, variable ordering, propagation, search nodes, timeouts.
- DSLs: compiler rewrites, inlining, and effect checks.
- Desired-state: diffs, action plans, retry reasons, field ownership, and convergence status.

### Do Not Log All Raw Data

Explainability does not mean logging raw rows, secrets, or sensitive payloads. Log sufficient metadata to understand decisions, backed by redaction and retention policies.

## 19. Testing Optimizer and Executor Authority

Tests must verify both correctness and compliance with delegated limits.

### Equivalence Tests

Run the same specification across multiple plans or engine configurations and compare results semantically:

- Bag equality if duplicates matter.
- Ordered equality if ordering is contracted.
- Numeric tolerance if allowed by contract.
- Null/error semantics.
- Constraint validity and objective status.

### Plan Tests

Do not lock down the entire physical plan if the engine is allowed to adapt. Instead, assert invariants such as:

- No scans of sources outside the allowlist.
- Security predicates are present.
- No writes to sinks outside scope.
- Estimated resources are within budget.
- No operators are used that break required semantics.

Assert specific operators only when it is a measured requirement with an owner.

### Runtime Guardrail Tests

- Memory budget exceeded.
- Deadlines and cancellation.
- Concurrency caps.
- Retry exhaustion.
- Connector timeouts.
- Partial failures.
- Adaptive plan switches.
- Permission revocation mid-execution.

### Side-Effect Tests

Verify side-effecting functions are not called excessively, retries do not create duplicates, repeated reconciliations do not spawn extra resources, and transactions roll back properly on errors.

## 20. Design Review by Technology

| Technology | Optimizer/Engine Authority | Limits to Enforce |
|---|---|---|
| SQL | Rewrites, join order, access paths, parallelism | SQL semantics, RLS, transactions, data scope |
| Java Stream | Lazy evaluation, fusion, partitioning, combining | Encounter order, collector contract, side effects |
| Logic/rules | Agenda, matching strategy, evaluation order | Rule semantics, fact scope, action authorization |
| Constraint solver | Heuristics, propagation, branching, restarts | Model, objective, `SAT`/`UNSAT`/`UNKNOWN` status |
| DSL | Folding, inlining, rewrites, pushdown | Type/effect contracts, function capabilities |
| Desired state | Diffs, batching, retries, reconciliation | Ownership, scope, idempotency, deletion policy |

### Review Questions for Any Technology

1. What does the specification guarantee?
2. What may the engine decide on its own?
3. Which rewrites/plans are forbidden?
4. Which side effects can occur?
5. Who grants permissions and budgets?
6. What happens when the engine is uncertain?
7. How can runtime decisions be observed?
8. How is semantic invariance proven?

## 21. Choosing the Right Autonomy Level

Not every workload requires the same optimizer freedom.

| Level | Description | Suitable Cases |
|---|---|---|
| Fixed | Plans or orderings are tightly pinned | Small tasks requiring strict reproducibility |
| Constrained | Optimizer chooses within allowlists and budgets | Critical production queries/workflows |
| Adaptive | Runtime changes plans on metrics within guardrails | Variable workloads with solid telemetry |
| Autonomous | Engine plans and adjusts broadly | Mature systems with policies, audits, and recovery |

Higher autonomy demands stronger observability, policy enforcement, and recovery. Do not increase autonomy merely because the engine supports the feature.

### Evaluating by Impact

- Read-only, pure computation: can delegate more optimizer authority.
- Data transformations with versioned outputs: verify correctness and lineage.
- Writes to business systems: require idempotency, authorization, and approval.
- Deletes, grants, secrets, or cluster administration: require narrow scope and strict controls.
- Irreversible actions: require pre-reviewed plans and recovery procedures.

## 22. Signs of Problematic Designs

**Using optimizer hints as security policy.** Hints can be ignored or changed. Move policies to the authorization layer.

**Ownerless plan pinning.** Stale plans degrade as data shifts. Attach rationale, metrics, and a review schedule.

**Executors scaling concurrency unboundedly.** Causes starvation and overload. Set per-workload/tenant quotas.

**Retrying every exception.** Validation or authorization errors do not self-heal; retrying side effects can duplicate them. Classify errors and retryability.

**DSL functions without declared effects.** The optimizer may reorder or eliminate side-effecting calls. Classify purity and capabilities.

**Parallel pipelines relying on lambda order.** Unstable behavior and race conditions. Use operations with matching contracts.

**Reporting solver timeouts as `UNSAT`.** Incorrect result that can reject valid plans. Preserve `UNKNOWN` status.

**Controllers deleting every resource absent from a manifest.** Risk of deleting unowned resources. Use explicit ownership and deletion policies.

**Sharing plan caches across tenants.** Risks data leaks or bypassing security scope. Re-authorize and isolate cache contexts.

**Missing execution traces.** Hard to explain why the engine picked a plan or triggered side effects. Persist plan fingerprints and decision metadata.

## 23. Design Review Process

A review session can proceed in order:

1. Read the specification and restate the semantic contract in plain language.
2. List every decision the optimizer may choose autonomously.
3. List runtime/executor decisions and side effects.
4. Classify decisions by risk and reversibility.
5. Define policies, budgets, scopes, and approvals per group.
6. Check sensitive semantics: nulls, duplicates, ordering, precision, exceptions, and transactions.
7. Verify security scope across optimizer rewrites, caches, and connectors.
8. Define behavior for timeouts, `unknown`, partial failures, and retries.
9. Select metrics, explain outputs, and audit records.
10. Write equivalence, guardrail, permission, and failure tests.
11. Select the appropriate autonomy level.
12. Document trade-offs, owners, and revisit triggers.

## 24. Review Example: Query Optimizer with Adaptive Execution

Suppose a report aggregates orders by tenant and day. The engine may pick join order, push filters, and adjust worker counts based on actual cardinality.

### Contract

- Read only the authenticated tenant.
- Include only orders within the requested time window.
- Preserve exact order multiplicity.
- Sum revenue using decimal with defined precision.
- Write no source data.
- Query must finish within the deadline.

### Delegated Authority

- Choose scan/index paths.
- Reorder valid inner joins.
- Push predicates if the connector preserves semantics.
- Use partial aggregates.
- Adjust workers within the concurrency budget.
- Re-optimize if cardinality estimates are significantly off.

### Limits

- Tenant predicates are always enforced.
- Never drop or weaken time filters.
- Never use approximate aggregates.
- Never scan tables outside the allowlist.
- Never exceed memory/worker quotas.
- Write to no sinks.
- Plan switches must emit telemetry.

### Testing

- Compare adaptive on/off results across multiple data profiles.
- Test hot tenants and data skew.
- Test tenant predicates after pushdown.
- Test query timeouts and cancellation.
- Test low/high parameter selectivity.
- Measure p95/p99 and spill.

If results remain equivalent and budgets hold, adaptive execution is a sound optimization authority. If the engine has to drop a tenant filter or swap decimal sum for approximate sum to meet the deadline, it has crossed the specification boundary.

## 25. Review Example: Executor of a Desired-State Controller

A controller is tasked with maintaining three services in namespace `team-a`. It may compute diffs, batch updates, and retry transient API errors.

### Contract

- Manage only resources carrying the controller's owner reference.
- Operate solely within namespace `team-a`.
- Read no secrets outside the allowlist.
- Never delete persistent volumes.
- Repeated reconciliations must be idempotent.

### Delegated Authority

- Read/list/watch required resources in the namespace.
- Create/update allowlisted kinds.
- Patch owned fields.
- Retry transient errors with exponential backoff.
- Reduce concurrency under API throttling.

### Limits

- Delete only when permitted by policy and owned by the controller.
- Never edit fields managed by admission/security controllers.
- Retries must never duplicate external actions.
- Enforce maximum attempts, deadlines, and API budgets.
- If ownership is ambiguous, transition to blocked/manual review.

### Testing

- Reconciling twice on a matching state must be a no-op.
- Resources outside the namespace remain untouched.
- Unowned fields remain intact.
- API timeouts do not create duplicate resources.
- Deletion policies are tested explicitly.
- Permission revocation is reflected in status.

The controller has autonomy over how it converges, but cannot expand the scope of resources it manages.

## 26. Final Reviewer Checklist

- Semantic contracts are clearly documented and tested.
- Boundaries between specification, optimizer, and executor are defined.
- Permitted rewrites preserve null, duplicate, ordering, precision, and exception semantics.
- Side-effecting functions are identified.
- The optimizer cannot alter business rules or security scope.
- Physical plans stay within resource budgets.
- Adaptive behavior has telemetry and bounding controls.
- Hints/plan pinning have rationale and owners.
- Retries apply only to safe or idempotent operations.
- Timeouts/cancellations genuinely stop work in connectors/runtimes.
- Solvers distinguish `SAT`, `UNSAT`, and `UNKNOWN`.
- Desired-state controllers preserve ownership and deletion policies.
- Caches and connectors preserve tenant/security contexts.
- Explain outputs suffice for investigation without leaking sensitive data.
- Equivalence, guardrail, permission, and failure tests are designed.
- Autonomy level matches impact and recoverability.

## 27. Check Your Understanding

1. Distinguish authority over semantics, authority to choose physical plans, and runtime coordination authority.
2. Why should the optimizer not be treated as the owner of business rules?
3. What limitations can predicate pushdown encounter at connectors?
4. Which assumptions about ordering and side effects does Java Stream parallel execution alter?
5. Why must a solver timeout differ from `UNSAT`?
6. What additional authority do pure functions grant the optimizer?
7. What conditions are required before retrying a write operation?
8. Which guardrails must adaptive execution maintain?
9. When is plan pinning useful, and when does it introduce risk?
10. Why must plan caches account for security context?
11. What ownership boundaries does a desired-state controller need before being allowed to delete?
12. By what criteria should you choose fixed, constrained, adaptive, or autonomous execution?

Evaluating optimization authority means evaluating the boundary between flexibility and accountability. The specification must retain authority over meaning, access control, and business invariants; the optimizer freely picks equivalent implementations; the executor coordinates within granted budgets, scopes, and retry policies. When these boundaries are explicitly written, measurable, and tested, the engine can optimize aggressively while the system preserves correctness, explainability, and resilience.
