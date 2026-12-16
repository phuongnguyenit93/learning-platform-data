# Choosing Sufficient Expressive Power for the Domain and Users

When designing a declarative system, the critical question is not which language has the most features. The question is which level of expressiveness accurately captures the problem domain, fits its users, and remains controllable as the system evolves. A data query typically fits SQL; an in-memory collection transformation may fit Java Stream; a set of deductive relationships may need logic rules; a search problem needs a constraint solver; a repetitive business domain may justify investing in a DSL; and infrastructure management often fits desired-state configuration.

Choosing too little expressive power forces authors to describe mechanical steps, manage dependencies manually, and repeat logic. Choosing too much or overly specialized expressive power can introduce grammars, compilers, tooling, runtimes, and training overhead that the domain does not need. A good abstraction makes important intent explicit, restricts unintended behavior, and lets the engine handle execution appropriately.

This review guide provides an evaluation framework covering domain fit, audience, semantics, optimization potential, testability, security, operations, and cost of change. The outcome of the review should be a reasoned decision, documented boundaries, and an exit path when initial assumptions no longer hold.

## 1. Start from the Problem, Not the Technology

Before choosing SQL, Java Stream, logic/constraints, a DSL, or desired state, restate the problem in business language:

- What data is the input and who owns it?
- Is the desired output a set of records, computed values, logical conclusions, an optimal solution, or a system state?
- Which conditions must always hold?
- Who writes or modifies the specification: developers, analysts, operators, or end users?
- Does the specification run once, per request, in batch, or continuously as data changes?
- Which side effects are permitted?
- What must be explainable when a result is wrong?

For example, "find orders eligible for express delivery" is still too vague. We need to know whether conditions reside in a database or data is already in memory; whether rules depend on multi-step relationships; whether an optimal delivery schedule must be found; and whether operators need to adjust rules without releasing code.

A technology choice only makes sense after those questions are answered.

## 2. Identify the Output Kind Required by the Domain

The shape of the output often suggests the right abstraction:

| Output Kind | Core Question | Usually Suitable Expressive Level |
|---|---|---|
| Row set or aggregation | Which rows satisfy the conditions? | SQL / relational query |
| Collection already in memory | How should elements be transformed? | Java Stream |
| Conclusions from relations and rules | What can be inferred from the facts? | Logic / rule engine |
| One or more solutions satisfying constraints | Which values satisfy all constraints? | Constraint solver |
| Rules in a recurring business language | Which concepts do users need to express? | DSL |
| Target system state to achieve | How does current state differ from desired state? | Desired-state configuration / controller |

These are guidelines, not rigid laws. An application may use SQL to fetch data, Java to orchestrate, a rule engine to infer, and a controller to converge state. What needs review are the boundaries between components and the data contracts across them.

## 3. Distinguish Specification from Execution Mechanism

A declarative expression describes meaning; the engine decides how to execute it. Evaluate separately:

1. Does the specification accurately express the intent?
2. Does the executor faithfully preserve the semantics?
3. Does the runtime meet latency, throughput, resource, and consistency requirements?
4. Can operators observe and diagnose its behavior?

SQL describes result relations, while the database may choose an index scan, hash join, or parallel plan. Java Stream describes a pipeline, while the runtime decides sequential or parallel traversal. Desired state describes a target, while the controller repeatedly reconciles until state converges.

Do not pick an abstraction solely for concise syntax. Examine the semantics and physical behavior it enables the engine to perform.

## 4. SQL: Suitable When Data Has Relational Structure

SQL is the natural choice when data resides in a relational database and requirements primarily involve:

- Filtering rows by predicates.
- Joining relations.
- Grouping and aggregating.
- Sorting, paginating, and windowing.
- Updating data within transactions.
- Leveraging database indexes, statistics, and optimizers.

Example:

~~~sql
SELECT customer_id, SUM(total) AS paid_total
FROM orders
WHERE status = 'PAID'
  AND total > 500000
GROUP BY customer_id
ORDER BY customer_id;
~~~

Its strengths are describing operations close to the data model, allowing the optimizer to push filters down to where data lives, and providing consistent semantics via transactions. SQL also has a mature ecosystem of tooling, explain plans, migrations, and monitoring.

SQL is less suitable when rules primarily involve complex logical inference, combinatorial search, or describing desired state across multiple systems. Many things can be expressed with stored procedures or recursive queries, but being possible does not make it the clearest abstraction.

## 5. Java Stream: Suitable for In-Memory Data Transformations

Java Stream is useful when:

- The data source is already loaded into the application.
- Computations are filter/map/sort/group/reduce.
- The authors are developers familiar with Java.
- Composition with Java types and APIs is needed.
- Workloads are finite or supplied via a Stream source with a clear lifecycle.

Example:

~~~java
Map<String, BigDecimal> paidTotals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.mapping(
            Order::total,
            Collectors.reducing(
                BigDecimal.ZERO,
                BigDecimal::add
            )
        )
    ));
~~~

Java Stream leverages the type system, lambdas, and standard libraries. It works well for transformation logic in the application layer, especially when data is already in memory and bounded in size.

Avoid loading millions of records from a database just to use Stream if the database can filter and aggregate more efficiently. The Stream API also does not natively provide transactions, distributed execution, or a backpressure protocol for unbounded event streams.

## 6. Logic Rules: Suitable When Relational Inference Is Needed

A logic/rule engine fits when results depend on a web of relationships and rules can derive additional facts:

~~~text
eligible_for_express(X) :-
    order(X),
    paid(X),
    in_stock(X),
    address_supported(X).
~~~

Strengths:

- Relationships and rules are expressed directly.
- Multiple conclusions can be inferred from the same facts.
- Rules can be organized into layers.
- Conclusions can be explained via supporting facts and rules.

Costs to consider:

- Semantics of negation and missing facts.
- Recursion, termination, and rule conflicts.
- Incremental updates and retractions.
- Ordering or multiplicity of conclusions.
- Debugging difficulty when many rules fire together.

If the problem is just filtering a few table fields, a rule engine may introduce unnecessary runtime and data-modeling overhead.

## 7. Constraint Solver: Suitable When Searching for Solutions

Constraint programming describes value domains and conditions that a solution must satisfy:

~~~text
shift[worker, day] in {0, 1}

Each worker:
  assigned_shifts <= availability

Each day:
  assigned_workers >= required_staff

Each worker:
  total_shifts <= max_shifts
~~~

A solver finds one or more variable assignments satisfying constraints, or optimizes an objective function. It is well-suited for scheduling, allocation, routing, and planning with interacting constraints.

A solver is not a replacement for all validation. If you only need to check whether a value falls within a range, ordinary validation is clearer and cheaper. With a solver, you must manage search time, domain sizes, SAT/UNSAT/UNKNOWN states, and solution explainability.

## 8. DSL: Suitable When the Domain Has a Repetitive Language and Users Need Self-Expression

A DSL is worth considering when:

- The same kind of specification is written frequently.
- Business concepts have a stable vocabulary.
- Target users need to read/edit rules directly.
- Validation before execution is required.
- Multiple backends must be supported or specifications stored as artifacts.
- The cost of building a parser, type checker, tooling, and versioning is justified.

Example:

~~~text
WHEN order.status IS PAID
 AND order.total EXCEEDS money(500000, "VND")
THEN mark order AS high_value
~~~

A DSL can make business intent clearer than SQL or Java when its vocabulary accurately mirrors the domain. However, a DSL also creates a new language that the team must learn, test, maintain, and secure.

Do not create a DSL just to replace a few lines of Java or hide an awkward API. If users still need developers to explain every expression, the DSL may not yet deliver enough value.

## 9. Desired State: Suitable When the Goal Is a Final State

Desired-state configuration describes the state a system must reach:

~~~yaml
service:
  replicas: 3
  image: app:v2
  resources:
    cpu: 500m
    memory: 512Mi
~~~

A controller compares desired state against observed state, computes the diff, and takes actions to converge. Users do not have to script step-by-step commands like "create pod, wait for pod, update load balancer".

This model fits infrastructure, deployment, configuration, and resource orchestration. It requires an idempotent reconciliation loop, clear ownership, drift detection, status conditions, and policies for states that fail to converge.

Do not use desired state to express an immediate data computation if there is no stateful controller or fitting lifecycle.

## 10. Decision Matrix: Comparing by Nature

| Criterion | SQL | Java Stream | Logic/rules | Constraint solver | DSL | Desired state |
|---|---|---|---|---|---|---|
| Primary output | Relation / query result | Collection / value | Facts / conclusions | Solutions | Domain-specific result / action | Target state |
| Primary data | Stored relations | In-memory objects | Facts / relations | Variables and domains | Domain-dependent | Resources / config |
| Engine | Database | Java runtime | Rule engine | Solver | Custom compiler / runtime | Controller / reconciler |
| Optimization | Query optimizer | Stream / runtime | Inference strategy | Search / propagation | Backend-dependent | Diff / reconcile |
| Input changes | Re-query or view maintenance | Re-run pipeline | Re-evaluate / incremental inference | Re-solve / incremental solver | Executor-dependent | Re-reconcile |
| Primary author | Developer / data engineer | Java developer | Rule / domain engineer | Planner / operations specialist | Domain user + developer | Operator / platform engineer |
| Strengths | Relational data & transactions | Type-safe in-app transforms | Relational inference | Solution search / constraints | Domain-aligned language | State convergence |
| Main risks | Dialects, nulls, plans, locks | Data loading, memory, side effects | Negation, recursion, conflicts | Search explosion, timeouts | Language / tooling cost | Drift, reconcile loops, partial failures |

The matrix guides the review rather than acting as a leaderboard. A backend can excel on one dimension yet be unsuitable for the overall goal.

## 11. Evaluate Domain Fit

Check whether the abstraction matches the natural structure of the domain:

- Relational data and aggregations: consider SQL first.
- Collections already in memory: consider Java Stream first.
- Conclusions depending on many relations and rules: consider a logic engine.
- Multiple variables needing values satisfying constraints: consider a solver.
- Repetitive business vocabulary needed by non-coders: consider a DSL.
- State that must be maintained over time: consider desired state.

If you have to build many adapters or shuttle data back and forth just to force an abstraction to fit, that is a signal of poor domain fit. Do not ignore conversion costs, duplicate semantics, and consistency boundaries.

## 12. Evaluate Users and Audience

An abstraction is only good if the people who need to read, write, and edit it can use it safely.

| Audience | Need | Review Question |
|---|---|---|
| End user | Simple configuration | Can a form/schema be used instead of a general language? |
| Business analyst | Read/edit rules | Does the vocabulary match the business? |
| Developer | Composition and debugging | What are the IDE, type-checking, and test supports? |
| Data engineer | Queries and plans | Are explain plans, lineage, and dialect support available? |
| Operator | Desired state and policies | Are diffs, status, rollback, and audit available? |
| Platform team | Extend backends | Are capabilities and version contracts clear? |

Do not judge a DSL solely by its compiler author's expressiveness. Give a realistic specification to target users to read and edit without the language author explaining every symbol.

## 13. Measure Cognitive Load, Not Just Lines of Code

Shorter code is not necessarily easier to understand. A 5-line DSL expression may rely on implicit defaults, custom operators, and runtime context invisible to the reader.

During review, check:

- Must readers memorize many implicit rules?
- Do field/operator names align closely with the domain?
- Can outcomes be understood simply by reading the specification?
- Do error messages point directly to the offending part?
- Can newcomers predict side effects?
- Must readers look up multiple files or registries to understand one expression?

A good abstraction reduces the number of concepts one must hold in mind, not just the character count.

## 14. Evaluate Semantic Clarity

Each choice must clearly answer:

- How do null and missing differ?
- Are duplicates preserved or removed?
- Is ordering guaranteed?
- What are numeric precision and rounding rules?
- Where do timezone and clock come from?
- Are functions pure and deterministic?
- Is an error a rejection, unknown, or partial result?
- Where are side effects executed?
- When inputs change, are results recomputed or incrementally updated?

If the same specification can be executed by multiple backends, the semantic contract must be independent of any single backend's details. Do not let each executor interpret null, ordering, or conversions according to its own defaults.

## 15. Evaluate Optimizability and Cost Control

The abstraction should give the engine enough information to optimize without altering semantics:

- SQL can push predicates down to the database and select indexes.
- Java Stream can use lazy intermediate operations, though still bounded by in-memory data.
- Logic engines can use indexing, agendas, or incremental inference.
- Constraint solvers can use propagation, branching, and heuristics.
- DSLs can compile into plans for appropriate backends.
- Desired-state controllers can apply diffs instead of recreating every resource.

Ask whether budgets can be set for CPU, memory, query count, recursion depth, solver time, and output size. An abstraction whose cost cannot be observed or bounded will be hard to operate safely.

## 16. Evaluate Testability and Explainability

A good choice should enable:

- Unit testing semantics independently of backends.
- Conformance tests per executor.
- Differential tests across backends.
- Golden tests for boundary cases.
- Property/metamorphic tests for general invariants.
- Explain plans or execution traces.
- Diagnostics with source locations.
- Replay with identical input snapshots and versions.

If it can only be verified by deploying the whole system and inspecting manually, the cost of change will be very high.

## 17. Evaluate Security and Permissions

The more expressive a language is, the more carefully its allowed permissions must be reviewed:

- Which fields are exposed?
- Which functions can be called?
- Is there dynamic class loading or arbitrary SQL?
- Can files, network, or environment be accessed?
- Can a tenant alter system-wide policies?
- What capabilities do plugins have?
- Are resource budgets enforced?
- Are specifications versioned, audited, and reviewed?

SQL parameter binding, schema allowlists, DSL capability registries, and desired-state admission policies are all part of the design. Do not grant permissions simply because an expression parses or type-checks successfully.

## 18. Evaluate Operations and Lifecycle

Production systems need:

- Versioning for specifications, schemas, and extensions.
- Migration management when semantics change.
- Rollout/canary and rollback mechanisms.
- Traces, metrics, logs, and audits.
- Timeout, cancellation, and retry policies.
- Snapshot/consistency boundaries.
- Tooling to inspect plans and diffs.
- Runbooks for when an engine fails to converge or a solver times out.

An abstraction can look clean at compile time yet be very hard to operate at runtime amid retries, partial results, or side effects. Review the post-deployment lifecycle as well.

## 19. Example: The Same Requirement Across Expressive Levels

Requirement: find paid orders with a total over 500,000 VND.

SQL:

~~~sql
SELECT id, total
FROM orders
WHERE status = 'PAID'
  AND total > 500000;
~~~

Java Stream:

~~~java
orders.stream()
    .filter(o -> o.status() == PAID)
    .filter(o -> o.total() != null
        && o.total().compareTo(threshold) > 0)
    .toList();
~~~

Logic rule:

~~~text
high_value_paid_order(O) :-
    order(O),
    status(O, PAID),
    total(O, Amount),
    Amount > 500000.
~~~

DSL:

~~~text
orders where status is PAID
  and total exceeds money(500000, "VND")
select id, total
~~~

Desired state is not a natural fit for this query. It can describe a policy or controller configuration, but does not directly replace a query fetching a set of orders.

This example shows that multiple syntaxes can express nearly identical predicates, while cost and semantics depend on data source, authors, runtime, and contracts.

## 20. Do Not Choose a DSL Just for Configurability

If tenants only need to pick from a few predefined filters, schema-driven configuration or a UI form may suffice:

~~~yaml
orderFilter:
  status: PAID
  minimumTotal: 500000
  currency: VND
~~~

A general DSL allows richer expressions, but also requires a parser, validator, error reporting, security boundaries, and versioning. If the use case only has a fixed set of options, schema-backed configuration is usually safer and easier to support.

Only upgrade to a DSL when users genuinely need composition or vocabulary that simple configuration cannot express.

## 21. Do Not Use Java Stream to Mask a Database Query

Unsuitable example:

~~~java
repository.findAll().stream()
    .filter(order -> order.status() == PAID)
    .filter(order -> order.total().compareTo(threshold) > 0)
    .toList();
~~~

If the table is large, `findAll` can load the entire dataset onto the heap. Using an SQL query or repository method to push predicates down to the database is usually better:

~~~sql
SELECT id, status, total
FROM orders
WHERE status = 'PAID'
  AND total > ?;
~~~

Java Stream can still fit after the database returns a small subset, or when processing data already cached in memory. The review must consider data locality and volume, not just syntax.

## 22. Do Not Use a Rule Engine for Every Condition

A rule engine is useful when many rules interact, inference is needed, or priorities and separate rule governance are required. If a service only has a simple condition, a clearly named predicate or query may be easier to read.

When a rule engine is chosen, review:

- Rule conflicts and salience/priority.
- Recursion and termination.
- Fact lifecycle.
- Rule activation and side effects.
- Versioning and auditing.
- Explainability of conclusions.
- Incremental updates and retractions.

Do not measure cost solely by lines of rules. Factor in runtime, operational tooling, and team skillsets.

## 23. Do Not Use a Solver If the Problem Needs No Search

Constraint solvers incur modeling and search overhead. If you only need to check "delivery date is within the allowed range", ordinary validation is sufficient.

A solver pays off when you must pick a combination satisfying many interacting constraints or optimize an objective. The review must clarify:

- Variables and value domains.
- Hard constraints and soft constraints.
- Objective function.
- Budget and timeouts.
- SAT/UNSAT/UNKNOWN semantics.
- Whether a globally optimal solution is needed or just a feasible one.
- Whether users need explanations for why no solution exists.

If only a feasible solution is required, you do not necessarily need a globally optimizing solver.

## 24. Desired State Is Not a Disguised Imperative Workflow

Desired state fits when a target state can be described and a controller can observe and converge toward it. If a process consists of business steps with irreversible order, compensation, or approvals, a workflow/state machine may be needed instead of just a desired-state object.

For instance, `replicas = 3` is a target state. However, "collect payment, issue invoice, ship goods" has sequential steps and state transition conditions; it should not be treated as a simple target configuration.

The review must ask about resource ownership, drift, idempotency, dependencies, partial failures, and how the controller reports non-convergence.

## 25. Combine Abstractions Across Clear Boundaries

A realistic architecture may combine multiple levels:

~~~text
SQL database
   |
   | load/filter relational data
   v
Java application
   |
   | transform/map application objects
   v
Rule engine
   |
   | derive eligibility/decision
   v
Constraint solver
   |
   | choose feasible schedule
   v
Desired-state controller
   |
   | reconcile resources
   v
External systems
~~~

Not every use case needs all components. Every boundary must have a clear input/output contract, error model, version, and ownership. If the same rule is duplicated across SQL, Java, and a DSL, determine the single source of truth and how equivalence is tested.

## 26. Avoid Duplicated Logic Across Multiple Executors

When predicates exist in multiple places, they can drift:

- SQL filters status and amount.
- Java re-filters with a slightly different rule.
- The API adds a separate check.
- Reports use an outdated definition.

Choose one of these approaches:

- A single specification source compiled to the target backends.
- A single service owning the business decision and exposing an API.
- Shared contract tests verifying all implementations.
- A versioned model/DSL with clear code generation.

Do not maintain multiple copies of rules via copy/paste and hope they stay identical.

## 27. Choose Expressiveness Based on Rate of Change

If rules change frequently by analysts, hard-coding them in Java can create heavy release cycles. A DSL or rule configuration may fit better if governance, review, versioning, and rollback exist.

If data structures and logic are stable, a clear SQL query may cost less than a DSL. If rules vary per tenant, check scope, cache isolation, and the per-tenant test matrix.

Rate of change is not the only criterion. A rarely changed rule that impacts payments or access control still requires strict release and audit processes.

## 28. Choose Expressiveness Based on Explainability

When users ask "why did this order not qualify?", the system must be able to answer:

- Which predicate failed?
- Which data was used?
- Which snapshot and policy version were active?
- How were null/missing values interpreted?
- Which rule produced the conclusion?
- Did the solver find a solution within budget?
- Which generation has the controller reconciled to?

SQL provides execution plans but does not inherently explain business meaning. Rule engines can record proofs/activations. Solvers may need unsat cores or explanation capabilities. DSLs can preserve source spans and diagnostics. Desired-state controllers provide status conditions and events.

Choose an abstraction that supports the level of explainability the business requires.

## 29. Evaluate Backend Portability

If you want the same specification to run on multiple executors, define:

- Portable semantic subset.
- Capability matrix.
- Null and ordering semantics.
- Numeric/time/collation behavior.
- Unsupported feature handling.
- Canonical result model.
- Conformance/differential tests.

Do not assume all backends are equivalent just because they accept the same expression. Some features are supported only on one dialect or solver. Explicit rejection is usually better than silently falling back to different semantics.

## 30. A Practical Decision Process

Use the following sequence during a design review:

1. **Describe the outcome:** dataset, conclusion, solution, or target state?
2. **Identify data locality:** does data live in a database, memory, event log, or resource API?
3. **Identify the audience:** who writes, reads, reviews, and operates the specification?
4. **Pick the smallest candidate:** use existing abstractions that fit the domain before inventing a new DSL.
5. **Write down semantics:** null, duplicates, ordering, numbers, time, errors, effects, and consistency.
6. **Build a vertical slice:** pick a realistic use case, implement it, and measure end-to-end.
7. **Evaluate operational fit:** explainability, tracing, quotas, retries, rollback, and security.
8. **Compare change cost:** how expensive is adding a rule, changing a schema, adding a backend, or migrating?
9. **Record decisions and limits:** state selection rationale, rejected options, and revisit triggers.

If data is lacking to decide, build a small prototype with a representative workload rather than debating syntax preferences.

## 31. Weighted Decision Scorecard

A scorecard clarifies trade-offs. Rate each candidate from 1 to 5 based on prototype or use-case evidence; weights should reflect real priorities.

| Criterion | Suggested Weight | Evidence to Look For |
|---|---:|---|
| Domain fit | 5 | Specification closely matches business concepts |
| Audience fit | 5 | Target users read/edit safely |
| Semantic clarity | 5 | Null, order, types, and errors are clear |
| Performance/resource | 4 | Benchmarks and budgets |
| Testability | 4 | Conformance, property, integration coverage |
| Security | 5 | Least privilege, validation, isolation |
| Operability | 4 | Traces, plans, status, rollback |
| Extensibility | 3 | Adding rules/backends without breaking contracts |
| Ecosystem/tooling | 3 | IDE, debugger, libraries, support |
| Change cost | 4 | Migration, training, release, and maintenance |

Total scores do not replace engineering judgment. A low security score can be a blocker despite a high total; an unimportant criterion can be down-weighted. Record evidence and assumptions, not just numbers.

## 32. Vertical Slice to Validate the Choice

A prototype should cover a complete flow:

- Representative inputs and boundary cases.
- Realistic specification.
- Real or production-like executor.
- Errors and unsupported features.
- Side effects if the use case mutates state.
- Metrics/traces.
- Tests and benchmarks.
- One schema/rule change to check change cost.

Do not benchmark only a micro-operation like filtering 1,000 items. Measure data loading, serialization, compilation, network, database, and operational overhead as well.

## 33. Review Example: Delivery Eligibility Rules

Suppose the business needs to determine which orders qualify for same-day delivery:

- The order is paid.
- Inventory is in stock.
- Address is in a supported zone.
- Before cutoff time.
- Carrier capacity is available.
- If multiple orders compete for slots, an allocation schedule must be chosen.

This can be split as:

1. SQL fetches relational order, inventory, and address data.
2. Java handles mapping and application context checks.
3. Logic rules derive eligibility from multiple facts.
4. A constraint solver allocates slots when competing constraints exist.
5. A desired-state controller updates operational resources or capacity targets.

If there are only a few conditions and no inference or optimization is needed, SQL or a service predicate may suffice. If rules are changed frequently by business analysts, a DSL/rule configuration may be worth considering. Only if scheduling involves multiple variables and hard constraints does a solver add value.

## 34. Boundaries and Ownership of Each Part

In the delivery example, decisions needed include:

- Which order/inventory data does the database own?
- Which eligibility definitions does the rule service own?
- Does the solver own the allocation decision or only propose it?
- Which resources does the controller own?
- Who has permission to edit thresholds/cutoffs?
- When inventory changes between solving and committing, where does revalidation occur?
- If the solver times out, does the system return UNKNOWN, fall back, or enqueue for retry?

A good design review clarifies ownership so two engines never decide the same invariant using different snapshots.

## 35. Designing Migration When the Current Expressiveness No Longer Fits

When migrating from imperative code to SQL/DSL/rule engine or vice versa:

1. Capture current behavior with characterization tests.
2. Define a semantic contract independent of implementation.
3. Build a reference evaluator or golden fixtures.
4. Run the new implementation in shadow mode where appropriate.
5. Compare results/errors/side effects on the same snapshot.
6. Canary by workload or tenant.
7. Transfer rule ownership explicitly.
8. Keep a rollback path and version compatibility.
9. Remove the old implementation after confirming no callers remain.

Do not let both implementations produce real side effects in shadow mode. The shadow version should only compute decisions or log comparison results, without sending payments, emails, or performing real mutations.

## 36. Signs of Choosing the Wrong Expressive Level

- SQL queries contain excessive procedural branching or external calls.
- Java Stream loads entire datasets just to filter in the application.
- A rule engine holds only a few simple predicates yet requires operating a dedicated server.
- A solver is invoked for linear validation.
- A DSL has a general-purpose grammar that only one developer understands.
- Desired state is used to coordinate a workflow with multiple irreversible business steps.
- The same business rule is copied across multiple executors.
- It is impossible to explain why a result was produced.
- There is no way to bound resources or observe retries.
- Adding a small feature requires modifying the parser, compiler, runtime, and tooling.

These signs do not automatically prove the choice is wrong, but they are reasons to re-examine abstraction boundaries.

## 37. Anti-Patterns in Design Review

- Choosing technology because it is trendy.
- Using lines of code as the sole metric.
- Equating declarative with side-effect-free.
- Equating SQL with every data problem.
- Equating Java Stream with distributed/reactive streams.
- Using a DSL to paper over an unclear domain model.
- Using a rule engine in place of a simple function.
- Using a solver without a resource budget.
- Using desired state for non-idempotent actions.
- Ignoring null, duplicate, ordering, and time semantics.
- Benchmarking only the happy path.
- Failing to assign ownership for versioning/migrations.

## 38. Architecture Decision Record Template

Record the decision as a concise ADR:

~~~text
Title:
  Choose expressive level for [domain/use case]

Context:
  - Desired outcome:
  - Data locality:
  - Audience:
  - Change frequency:
  - Security/consistency constraints:

Decision:
  - Choice:
  - Scope of use:
  - Portable subset/capabilities:

Alternatives:
  - Option A:
  - Option B:
  - Rejection rationale:

Consequences:
  - Performance/operations:
  - Testing/explainability:
  - Training/maintenance:
  - Migration/rollback:

Revisit when:
  - Workload changes:
  - Audience changes:
  - Backends/capabilities change:
~~~

An ADR does not need to be long. What matters is preserving context, assumptions, trade-offs, and revisit conditions.

## 39. Review Questions for the Designer

Before approving, ask yourself:

1. Is the problem outcome data, conclusions, a solution, or state?
2. Does the abstraction reflect the natural structure of the domain?
3. Who writes specifications, and who is accountable when a specification is wrong?
4. Can an existing API/schema be used instead of a new DSL?
5. Are null, type, ordering, numeric, and time semantics clear?
6. Does the engine optimize close to where data resides?
7. Where are resource budgets and cancellation enforced?
8. Are side effects isolated and controlled?
9. Can it be tested independently and cross-checked across backends?
10. Can outputs and errors be explained to users?
11. Are security capabilities minimal?
12. How are schema, rule, plugin, and backend versions managed?
13. Are rollout, rollback, and migration plans in place?
14. When should this choice be revisited?

## 40. Design Review Sign-Off Checklist

A decision on expressive power is sufficiently clear when:

- The domain problem and outcome are concretely described.
- Data locality and computation lifecycle are clear.
- The audience can read and edit specifications safely.
- Semantics are defined, including null, ordering, duplicates, types, time, and errors.
- The abstraction is no more powerful than needed without justification.
- The optimizer/runtime can meet resource and latency budgets.
- Security, authorization, and extension capabilities have clear boundaries.
- Testing includes golden/conformance/integration coverage.
- Observability and explainability are sufficient for operations.
- Versioning, migration, rollout, and rollback have owners.
- Rejected alternatives and their rationale are recorded.
- Revisit triggers are published.

Choosing sufficient expressive power for the domain and users is a decision about semantics, audience, and operational lifecycle. SQL, Java Stream, logic/constraints, DSLs, and desired state solve different problem shapes; no single choice wins in every scenario. Start from the outcome and where data lives, choose the simplest abstraction that fully expresses intent, and validate it with a vertical slice, contract tests, and operational evidence. A good decision not only makes specifications easier to write, but also helps the team understand, test, secure, and evolve them for years.
