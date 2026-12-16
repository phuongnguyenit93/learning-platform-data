# Defining Desired Outcomes Before Choosing a Declarative Tool

When designing a declarative solution, the first question should not be "should we use SQL, Java Stream, a DSL, or a rule engine?". The question to answer first is "what outcome must the system produce, under what conditions, and how do we know that outcome is correct?". If a tool is chosen before clarifying the outcome, a team easily forces the problem into a familiar model: using SQL for everything because the data lives in a database, using streams because they are writing Java, or building a DSL even though only a few fixed conditions are needed.

Declarative programming lets you describe a result set, rules, relationships, or desired state; the engine chooses how to execute them. However, each model has its own semantics and limits. SQL has NULL logic, bag semantics, and transactions; Java Stream has encounter order, laziness, and terminal operations; logic/constraint programming describes relationships and solution domains; a DSL requires a grammar, type system, and evaluator; a desired-state controller operates in a reconciliation loop and may converge asynchronously. A good design must start from the outcome and contract, and only then choose an appropriate representation.

This article presents an outcome-first design review approach. We identify stakeholders, observable outcomes, invariants, data scope, workload, time, ordering, side effects, failures, and operational requirements. From there, we evaluate tools based on the nature of the problem, examine hybrid architectures, test critical hypotheses, and record verifiable design decisions.

## 1. Start with the Outcome, Not the Technology

A design proposal often opens with a technology name: "we will move to SQL", "use Java Stream", or "build a DSL". That opening does not clarify the problem that needs to be solved.

Describe the outcome in the user's language:

- Which user or system needs the outcome?
- What data, decision, or state do they need to receive?
- At what point in time must the outcome be accurate?
- What is allowed to happen when data is missing or a dependency fails?
- What is the current system failing to meet?
- What evidence shows that the new solution meets the requirements?

For example, "use streams to process orders" is an implementation choice. "In each batch, find paid, uncancelled orders with a positive total amount; sum them by customer and return the result within 2 seconds" is a reviewable outcome description.

### 1.1. Write a Short Problem Statement

A good problem statement includes:

1. Who or what system is experiencing the problem.
2. The current result and the gap compared to the desired result.
3. The impact if left unsolved.
4. The boundaries of the problem under consideration.

Example:

~~~text
Operations staff need to know the total number of paid orders per customer
each day. The current report reads multiple tables and often updates slowly.
The new design must return consistent results by business day, handle late-arriving
orders under a clear policy, and be reconcilable against the source data.
~~~

The problem statement does not need to mention SQL or any framework.

### 1.2. Distinguish Outcome from Output

Output is what the system emits, such as JSON, a list of Orders, or a count. Outcome is the result that matters to the user, such as staff being able to detect unpaid orders before closing the day.

An output that is formatted correctly but does not help the user achieve their goal can still be the wrong design.

## 2. Identify Stakeholders and Outcome Owners

A system typically has multiple stakeholders with different success criteria.

| Stakeholder | Concern |
|---|---|
| Business users | Do the results accurately reflect the rules? |
| Consumer/API client | Are schema, latency, and compatibility stable? |
| Data owner | What are the data sources, lineage, quality, and retention? |
| Developer | Are the rules easy to read, test, and change? |
| Operator/SRE | Can it be observed, recovered, and resource-bounded? |
| Security/compliance | Who is allowed to read/modify policies and view data? |
| Product owner | Is the outcome measurable and aligned with priority scope? |

### 2.1. Have an Owner for Each Decision

Technical reviewers can evaluate the implementation approach, but should not unilaterally decide unclear business semantics. For example, which day a "late-arriving order" belongs to is a business decision that needs owner confirmation.

### 2.2. Consumers Are Stakeholders Too

A query may return the right data yet break an existing consumer by changing a field name, ordering, or NULL semantics. The review must identify all consumers, including batch jobs and infrequently run integrations.

### 2.3. Record Priority Conflicts

The business may want near real-time results, while compliance requires full auditing and the data platform only updates in batches. Do not hide conflicts behind a technology choice. Surface the trade-offs so owners can decide.

## 3. Turn Outcomes into Observable Acceptance Criteria

An outcome needs criteria for verification. Avoid phrases like "fast", "stable", "correct", or "scalable" without defining how to measure them.

Example:

| Attribute | Testable Criterion |
|---|---|
| Correctness | Every qualifying order appears exactly once in the report |
| Freshness | The report reflects data ingested up to the published watermark |
| Latency | 95% of queries complete within 2 seconds under the target workload |
| Availability | The report can be generated within the committed operational window |
| Auditability | Every result traces back to a policy version and data snapshot |
| Safety | Users can only view tenants they are authorized to access |

The numbers in the example must be validated against the actual workload; they are not universal defaults.

### 3.1. Define Success Metrics and Guardrails

Success metrics measure the primary goal, such as report generation time. Guardrails protect attributes that must not be sacrificed, such as not increasing row drop rates or exceeding the memory budget.

### 3.2. Define How to Measure

Specify:

- which metric or test measures the criterion;
- where the measurement source is;
- the time range and cohort;
- the current baseline;
- the pass/fail threshold;
- who signs off on the result.

### 3.3. Do Not Use Benchmarks as a Substitute for Acceptance Tests

A faster benchmark does not prove that the business outcome is semantically correct. Both semantic testing and performance measurement are required.

## 4. Define Scope and Non-Goals

A design is hard to review without clear boundaries.

Document:

- which capabilities are in scope;
- which data sources are trusted;
- which consumers receive the output;
- which system owns state;
- which side effects are permitted;
- which cases are handled by other systems;
- which limits or assumptions are accepted.

For example, a revenue report might only read committed data and not be responsible for fixing payment statuses. If the team does not document this boundary, reviewers might expect the query to handle reconciliation as well.

### 4.1. Data Boundaries

Specify the authoritative data source, replicas, caches, or projections. If multiple sources can diverge, define precedence and freshness.

### 4.2. Responsibility Boundaries

Distinguish who validates inputs, who applies policies, who writes results, and who sends notifications. A module should not silently take on extra responsibilities simply because it already has the data on hand.

### 4.3. Exclusions Must Have Rationale

Document unhandled cases and residual risks. "Out of scope" does not mean those cases do not exist.

## 5. Model Data and Value Domains

Before choosing a tool, review the shape of the data and valid values.

### 5.1. Entity, Event, Fact, or State?

- **Entity:** an object with identity and a lifecycle, such as an Order.
- **Event:** something that happened, such as PaymentReceived.
- **Fact:** a datum used to evaluate a rule.
- **State:** currently managed state, such as desired replicas.

A problem may require multiple types. Querying event history differs from reading current state; desired state differs from events describing changes.

### 5.2. Types, Units, and Nullability

For each field, document:

- logical type;
- unit;
- value domain;
- whether it can be absent;
- whether it can be null;
- what the default means;
- precision and rounding.

`BigDecimal` alone does not tell you whether an amount is in VND or USD. `Instant` alone does not tell you whether a timestamp is event time or processing time.

### 5.3. Distinguish Absent, Null, and Default Values

In an update API, absent may mean keep unchanged, null may mean clear, and an empty string may be an actual value. Conflating these three cases can cause the engine to apply the wrong policy.

### 5.4. Cardinality and Duplicates

Identify which keys are unique, one-to-many relationships, and what duplicates mean. SQL may preserve duplicates by default; some logic operates on sets. Choose semantics before choosing a backend.

## 6. Identify Invariants and Constraints

Invariants describe conditions that must always hold. Constraints restrict valid states or results.

Examples:

- an order has only one final status;
- total allocation does not exceed the budget;
- a resource cannot be assigned to two tenants simultaneously;
- every committed event must have a unique event id;
- the end date must be greater than the start date.

### 6.1. Distinguish Rules from Invariants

A rule may decide a specific case, such as prioritizing VIP orders. An invariant is a condition that must never be violated in any state, such as never allocating beyond capacity.

### 6.2. Find Contradictory Constraints

A set of conditions may have no solution. For small domains, try enumerating; for large domains, use a solver. If there is no solution, determine whether it is a modeling bug or a genuinely unreachable state.

### 6.3. Invariants Must Be Verifiable

Each invariant should have an assertion, database constraint, property test, monitor, or boundary validation. A sentence in documentation without a verification mechanism is easily forgotten.

### 6.4. Distinguish Hard Constraints from Preferences

Hard constraints must never be violated. Preferences are things to optimize for, though they may not be met in some situations. Do not turn a preference into a hard constraint if the business allows fallback.

## 7. Define Semantics Before Choosing an Engine

Two expressions that look identical can have different semantics across environments.

The review must answer:

- Can NULL appear, and how is it interpreted?
- Is the result a set, bag, or sequence?
- Is ordering guaranteed?
- Are functions pure and deterministic?
- Is there short-circuiting?
- Are errors thrown, returned, or recorded as diagnostics?
- Does the result depend on time or context?
- Can it run in parallel?
- Is transaction or snapshot consistency required?

### 7.1. SQL Semantics

SQL uses three-valued logic with TRUE, FALSE, and UNKNOWN; query results typically retain duplicates unless DISTINCT is used; ordering is only guaranteed with ORDER BY. NULLs, collation, timezone, and transaction isolation all affect the result.

### 7.2. Java Stream Semantics

Java Stream has lazy intermediate operations and terminal operations that trigger consumption. Some sources have encounter order; parallel execution can change execution order. Lambdas with side effects can make results depend on how execution runs.

### 7.3. Logic and Constraint Semantics

A logic engine can derive facts from rules; a constraint solver finds assignments satisfying domains and conditions, sometimes optimizing an objective. You must distinguish unsatisfiable (no solution), unsolved (not yet finished), feasible (a solution found), and proven optimal.

### 7.4. DSL Semantics

A DSL must define grammar, types, operators, null behavior, function whitelist, error model, and versioning. You cannot rely on an operator's name to assume it behaves like SQL or Java.

### 7.5. Desired-State Semantics

Desired state describes the target state to achieve. A controller may reconcile multiple times, actual state has lag, and policies are needed for drift, retries, ownership, and idempotency.

## 8. Describe Workload and Scale

Tool choice depends on actual data and load.

Document:

- number of records or events;
- generation rate;
- payload size;
- key cardinality;
- duplicate and NULL ratios;
- skew distribution;
- number of concurrent consumers;
- data growth rate;
- batch size or processing window;
- peak load and bursts.

### 8.1. Batch or Stream?

Batch fits finite datasets that can be processed on a schedule. Stream fits reacting continuously to incoming data. A requirement to "update every minute" might be a micro-batch rather than necessarily needing a continuous streaming engine.

### 8.2. In-Memory or External Engine?

If data is small and already in-process, Java Stream may suffice. If you need to filter/join large data close to storage, a database query usually avoids pulling all data over the network. If you need distributed keyed state and event time, you need an engine with an appropriate streaming model.

### 8.3. Do Not Design for Unsubstantiated Peaks

Overengineering increases operational cost. At the same time, do not ignore projected growth. Document the baseline, growth assumptions, and thresholds that trigger a design revisit.

## 9. Define Time and Freshness Requirements

Time is part of semantics.

### 9.1. Request Time, Processing Time, and Event Time

- Request time: when the client requests the result.
- Processing time: when the engine processes the data.
- Event time: when the event actually occurred according to the source timestamp.

Do not mix these timestamps if the outcome depends on a business day or event window.

### 9.2. Freshness and Consistency

"Latest data" must be defined: latest committed, replicated, ingested, or past a watermark? Read replicas may lag; caches may hold stale snapshots.

### 9.3. Deadlines and Timeouts

Document the deadline for results and how to handle misses. A timeout does not mean an empty result or no solution.

### 9.4. Can Results Change After Emission?

With late-arriving events or corrected data, an aggregate may need correction. Determine whether consumers accept updates/retractions or only receive final results.

## 10. Define Ordering, Determinism, and Replayability

Some outcomes require the same input to produce the same result. Others accept results changing over time or with state.

### 10.1. Determinism

Specify sources of nondeterminism:

- clock;
- randomness;
- iteration order;
- parallel completion;
- database row order;
- external service responses;
- solver heuristics.

If reproducibility is needed, pass clock/seed/context explicitly and store the engine version.

### 10.2. Ordering

If consumers require ordering, include the sort key and tie-breaker in the contract. Do not rely on the natural order of a database or unordered collection.

### 10.3. Idempotency

If the same request can be resent, define the key and duplicate-handling semantics. Idempotency is especially important during retries, event replays, or reconciliation.

### 10.4. Replayability

If decisions must be reproducible, retain the inputs or references to the snapshot, policy version, schema version, and engine version for the required retention period.

## 11. Identify Side Effects and Transaction Boundaries

A specification may be pure, yet the execution engine often must interact with the outside world.

List all:

- database reads or API calls;
- state writes;
- event publishing;
- sending notifications;
- allocating or revoking resources;
- cache updates;
- audit logging;
- irreversible operations.

### 11.1. Separate Decisions from Actions

For example, a specification returns APPROVE or REJECT; the application service is responsible for committing state and emitting events. This boundary makes it possible to test policies without real side effects.

### 11.2. Define Transaction Scope

If multiple changes must succeed together, specify the transaction boundary. If the database and message broker do not share a transaction, consider an outbox or compensating workflow.

### 11.3. Retries Require Idempotency

Retrying a pure computation is usually safe. Retrying a payment or resource creation operation requires an idempotency key and deduplication rules.

### 11.4. Compensating Actions Are Not Perfect Rollbacks

An event already processed by a consumer cannot always be "deleted". A correction event or compensating action may be needed. The design must describe this behavior.

## 12. Choose Tools Based on Problem Shape

Only after defining outcomes, semantics, workload, and effects should you evaluate tools.

| Problem Shape | Typically Suitable Tool | When to Consider Alternatives |
|---|---|---|
| Filtering, joining, grouping, and aggregating relational data | SQL | Complex inference rules, event-time state, or logic that maps poorly to SQL |
| Transforming finite collections in Java | Java Stream | Data too large to hold in-process or distributed state needed |
| Inferring conclusions from facts and rules | Logic/rule engine | Simple, fixed rules or explicit procedural ordering control needed |
| Finding assignments satisfying multiple conditions | Constraint solver | Problem is just simple filtering or aggregation |
| Rules users configure in a restricted language | DSL | Only a few configuration parameters, no need for a custom language |
| Managing desired state over time | Desired-state controller | Only single synchronous execution needed |

### 12.1. SQL

Choose SQL when relational data lives in a database, queries can be expressed with relational operators, and the database is the right place to filter/join/aggregate. Review NULL semantics, duplicates, indexes, transactions, isolation, and portability across dialects.

### 12.2. Java Stream

Choose Java Stream when finite data is already in-process, transformations fit map/filter/reduce/grouping, and no distributed coordination is required. Review memory, encounter order, laziness, parallelism, and side effects.

### 12.3. Logic and Rule Engines

Choose a logic/rule engine when you need to infer conclusions from a set of facts, apply interrelated rules, or explain conclusions. Review rule conflicts, termination, agenda, truth maintenance, and provenance.

### 12.4. Constraint Solvers

Choose a constraint solver when you need to find one or more assignments over variable domains satisfying multiple conditions, possibly with an objective. Review domain size, feasibility, optimality, timeouts, explainability, and reproducibility.

### 12.5. DSL

Choose a DSL when users need to express many evolving rules over time and a restricted language creates real value. Review grammar, type system, versioning, validation, permissions, evaluator, diagnostics, and backward compatibility.

### 12.6. Desired State

Choose a desired-state model when the system must maintain state over time and automatically reconcile drift. Review ownership, convergence, retries, idempotency, dependencies, permissions, and actual-state observation.

## 13. Use a Decision Matrix Instead of Personal Preference

A matrix clarifies trade-offs. Scores only support discussion; they do not replace evidence and judgment.

Example criteria:

| Criterion | Question |
|---|---|
| Semantic fit | Does the tool accurately express the outcome and edge cases? |
| Data locality | Is data processed close to where it is stored? |
| Scale | Does it handle the volume, throughput, and state size? |
| Latency/freshness | Does it meet deadlines and freshness requirements? |
| Determinism | Can results be reproduced when needed? |
| Side effects | Are transactions, retries, and idempotency controlled? |
| Operability | Are explain plans, logs, metrics, tracing, and recovery available? |
| Security | Are data access and policy authoring controlled? |
| Evolvability | Are versioning and compatibility supported? |
| Total cost | What are the development, infrastructure, and operational costs? |

### 13.1. Weight Criteria by Outcome

A financial report may prioritize correctness, auditability, and snapshot consistency. A telemetry pipeline may prioritize throughput, bounded state, and freshness. There is no universal weighting for all systems.

### 13.2. Do Not Sum Scores to Mask Hard Requirements

If a tool cannot guarantee a hard requirement, high scores on other criteria do not make it a valid choice. Flag hard constraints before scoring trade-offs.

### 13.3. Document Rejection Rationale

Record why an option was unsuitable, based on semantics or operations. This helps future reviewers understand the decision when workloads or technologies change.

## 14. When Should You Combine Multiple Declarative Models?

A solution can use multiple tools across different boundaries.

Example:

~~~text
SQL
  -> read and filter relational data
  -> Java Stream
  -> transform a small result set
  -> Constraint solver
  -> choose a valid allocation
  -> Desired-state controller
  -> maintain resources according to the chosen result
~~~

### 14.1. Each Engine Needs a Clear Responsibility

Do not let SQL and Java both apply slightly different versions of the same policy, or let a controller and application both own the same resource. Specify who is the source of truth and where semantics are translated.

### 14.2. Standardize Contracts Between Engines

Define schemas, types, units, nullability, error models, ordering, and versions at boundaries. Adapters are responsible for converting between differing semantics.

### 14.3. Limit Data Transfers

A pipeline of SQL -> application -> solver -> database can incur network overhead and create consistency gaps. Materialize data only when needed, bound payload sizes, and pin snapshots.

### 14.4. Track Provenance End-to-End

The final result must be traceable to the query version, policy version, solver status, and reconcile generation that produced it.

## 15. Design Small Experiments to Test Hypotheses

When unsure which tool fits, build a small proof of concept (PoC) with a clear goal.

### 15.1. Target the Highest-Risk Hypothesis

Examples:

- Does SQL preserve the required NULL semantics?
- Does Java Stream fit within memory for large batches?
- Can the solver solve the variable domain within the deadline?
- Is the DSL expressive enough while still enforcing permissions?
- Does the controller converge stably when dependencies are slow?

### 15.2. Use Representative Data and Edge Cases

A PoC should not run only on 10 simple rows. Create fixtures with NULLs, duplicates, skew, boundaries, malformed data, and sizes close to the expected workload.

### 15.3. Compare Against a Baseline

Run the current approach and the proposed approach on the same snapshot. Compare correctness, latency, memory, resource usage, error behavior, and observability.

### 15.4. Set Stop Criteria

If a hard requirement fails, stop the PoC or change direction. Do not continue simply because substantial code has already been invested.

### 15.5. A PoC Is Not a Production Design

A PoC answers specific technical questions. Before production, you still need security, deployment, versioning, rollback, ownership, monitoring, and an operational runbook.

## 16. Review Execution Architecture

Once a model is chosen, inspect the path from specification to outcome.

~~~mermaid
flowchart TD
    A["Desired outcome and contract"] --> B["Specification / query / rules"]
    B --> C["Parse and validate"]
    C --> D["Plan / optimize"]
    D --> E["Execute in engine"]
    E --> F["Validate result"]
    F --> G["Effect boundary / consumer"]
    G --> H["Observe and audit"]
~~~

Review questions:

- Where is the specification stored and versioned?
- Who has permission to edit it?
- Does validation run before publishing or at runtime?
- What can the optimizer rewrite?
- Does the engine execute sequentially, in parallel, or distributed?
- Where is intermediate state stored, and is it bounded?
- Are results materialized or streamed to consumers?
- At which boundary do side effects begin?
- Can a historical decision be reproduced?

### 16.1. Distinguish Plan from Execution

An execution plan shows what the engine intends to do. Runtime metrics show what it actually did. Both are needed when investigating performance or the optimizer.

### 16.2. Define a Resource Budget

Set limits on memory, CPU, query timeout, state TTL, concurrency, queues/buffers, and solver budget. A declarative design does not eliminate execution cost.

### 16.3. Failure Semantics

When the parser fails, a dependency times out, the solver returns unknown, or the controller is denied permission, how is the result represented? Can consumers distinguish configuration errors, data errors, and transient errors?

## 17. Review Operations, Security, and Governance

A semantically suitable tool can still be unsuitable if it cannot be operated or secured.

### 17.1. Observability

Define logs, metrics, traces, explain output, plans, diagnostics, mismatch rates, lag, state size, and reconcile status. Metric labels must have bounded cardinality; sensitive data must be redacted.

### 17.2. Access Control

Who can read data, run queries, modify policies, deploy DSLs, or change desired state? Enforce permissions by action, scope, environment, and resource.

### 17.3. Auditability

Record the actor, version, effective time, input reference, and reason code for critical decisions. Audit logs should be tamper-resistant as required by the system.

### 17.4. Change Management

Define review, approval, staged rollout, canary, rollback, and deprecation. Production policies should not be modified silently.

### 17.5. Cost and Ownership

Document owners for the engine, connectors, schemas, policies, and on-call rotation. Evaluate licensing, compute, network, storage, training, and incident response costs.

## 18. Signs a Design Is Not Ready

- The outcome is described solely by a technology name.
- There are no expected results or acceptance criteria.
- The authoritative data source is unknown.
- Nullability, units, duplicates, or ordering are undefined.
- Hard constraints are not distinguished from preferences.
- Ownership of side effects or state is unclear.
- It is assumed the engine executes strictly in source order.
- There is no way to compare against a baseline.
- There is no way to observe plans, mismatches, or drift.
- There is no rollback or correction plan.
- Policies lack owners, versions, or effective times.
- There are no resource limits or failure semantics.

When encountering any of these signs, the review should require clarifying the contract or running a PoC before approving the tool choice.

## 19. Design Example: Assigning Resources to Jobs

Suppose a system must assign workers to jobs. Each job has a priority, duration, and skill requirement; each worker has capacity and skills. The goal is to produce a valid assignment schedule, reduce wait time, and avoid exceeding capacity.

### 19.1. Define the Outcome

- Each job is assigned to a qualified worker or explicitly marked as currently unassignable.
- Total time assigned to each worker does not exceed capacity.
- High-priority jobs are considered first under approved policy.
- Results are reproducible given the input snapshot and policy version.
- New schedules are applied without creating duplicate assignments.

### 19.2. Define Hard Constraints and Objectives

Hard constraints:

- the worker must have all required skills;
- capacity must not be exceeded;
- each job has at most one active assignment.

Objectives:

- minimize total wait time;
- balance load across workers;
- prioritize high-priority jobs.

Objectives may have weights or priority orderings; owner confirmation is needed because different choices can produce different schedules.

### 19.3. Choose the Model

SQL can read jobs, workers, and related facts. A constraint solver fits finding assignments satisfying multiple conditions. A desired-state controller or workflow can apply the schedule and reconcile actual state. A Java service maintains transaction boundaries, authorization, and side effects.

### 19.4. Contracts Between Steps

| Boundary | Input | Output/Contract |
|---|---|---|
| Data query | Jobs/workers snapshot | Facts with schema and version |
| Solver | Facts, constraints, objective | Solution or infeasible/unknown/timeout |
| Validator | Candidate solution | Accepts only assignments satisfying hard constraints |
| Apply service | Validated solution | Commit with idempotency and audit |
| Reconciler | Desired assignments | Actual assignments converging toward desired state |

### 19.5. PoC Criteria

Run on representative data and measure:

- job assignment rate;
- number of hard constraint violations (must be 0);
- objective score;
- solve time and timeout rate;
- memory;
- solution stability;
- convergence time when applying;
- rollback or compensation capability.

If the solver frequently times out under the target workload, you may need to partition the problem, adjust the objective, or revisit timing requirements. Do not mask timeouts by treating an unproven result as optimal.

## 20. Design Decision Record Template

A design decision record (DDR) should be concise enough to review yet clear enough to reproduce the rationale behind the choice.

~~~text
Title:
<Outcome or capability name>

Problem and stakeholders:
<Who needs what outcome, and what is the current problem?>

Desired outcome:
<Observable results and acceptance criteria>

Scope and boundaries:
<Inputs, outputs, owners, systems in/out of scope>

Data and semantics:
<Schema, units, nullability, duplicates, ordering, time>

Invariants and constraints:
<Hard constraints, preferences, preconditions, postconditions>

Workload:
<Volume, throughput, latency, freshness, growth>

Effects and failure behavior:
<Reads/writes/events, transactions, retries, timeouts, recovery>

Options considered:
<SQL / Java Stream / logic / constraint / DSL / desired state / hybrid>

Decision:
<Chosen approach and responsibility boundaries>

Trade-offs and rejected options:
<Benefits, costs, rejection rationale>

Validation plan:
<Fixtures, contract tests, PoC, benchmarks, operational checks>

Operations and security:
<Logs, metrics, traces, access, audit, owner, runbook>

Revisit triggers:
<What changes in workload, semantics, or constraints will require re-review?>
~~~

## 21. Design Review Checklist

### Outcomes and Stakeholders

- [ ] Outcomes are written in business language.
- [ ] Business owner and technical owner are assigned.
- [ ] Acceptance criteria are measurable.
- [ ] Success metrics and guardrails are defined.

### Data and Semantics

- [ ] Source of truth and lineage are clear.
- [ ] Schema, types, units, nullability, and defaults are defined.
- [ ] Duplicates, ordering, and consistency are clarified.
- [ ] Time semantics and determinism are specified.

### Rules and Effects

- [ ] Invariants and hard constraints are verifiable.
- [ ] Preferences/objectives are distinguished from hard constraints.
- [ ] Side effects and transaction boundaries are listed.
- [ ] Retries, idempotency, and compensation are considered.

### Tool Fit and Execution

- [ ] Tool selection derives from the outcome.
- [ ] Engine semantics match the contract.
- [ ] Workload and resource budget are evaluated.
- [ ] Plans, state, and failure behavior are observable.

### Operations and Evolution

- [ ] Security, access control, and auditing are defined.
- [ ] Contracts/specifications have owners and versions.
- [ ] Tests, PoC, and baseline comparisons exist.
- [ ] Rollout, rollback, and revisit triggers are defined.

## 22. Self-Check Exercises

### Exercise 1: Write the Outcome

A team requests "migrate the report to Java Stream". Rewrite the problem statement without mentioning technology, identify stakeholders, and define three acceptance criteria.

### Exercise 2: Classify Semantics

A report must preserve duplicates, exclude rows with NULL status, and sort by timestamp descending. What items must be in the contract before choosing SQL or Java Stream?

### Exercise 3: Hard Constraints and Preferences

In a scheduling problem, do "do not exceed capacity" and "balance load" have the same enforcement level? Define how to represent and test each type.

### Exercise 4: Tool Selection

Compare SQL, Java Stream, and a constraint solver for the worker allocation problem. Identify where the data lives, what output is needed, and why a single engine may be insufficient.

### Exercise 5: Time Semantics

An event occurred before midnight but was ingested after midnight. Identify the business questions that must be answered before choosing a batch query or stream window.

### Exercise 6: Side Effects

A specification returns APPROVE, and an application service writes to the database and publishes an event. Define the transaction boundary, retry policy, and idempotency key.

### Exercise 7: PoC

Design a PoC to test whether a DSL is expressive enough for policies while still restricting permissions. Specify fixtures, pass/fail criteria, and stop conditions.

### Exercise 8: Design Decision Record

Choose an existing workflow in your system. Write a short DDR covering outcome, constraints, options, decision, trade-offs, and revisit triggers.

## 23. Takeaways

Declarative design should start from desired outcomes, outcome owners, and verification evidence. Before choosing a tool, clarify scope, schema, value domains, invariants, NULL/ordering/time semantics, workload, side effects, failure behavior, and operational requirements.

SQL, Java Stream, logic/constraints, DSLs, and desired state solve different problem shapes. Choose based on semantic fit and hard requirements, use a matrix to discuss trade-offs, and validate risky hypotheses with a PoC on representative data. A review-ready design must include contracts, owners, acceptance criteria, observability, security, rollout/rollback plans, and triggers to revisit when assumptions change.
