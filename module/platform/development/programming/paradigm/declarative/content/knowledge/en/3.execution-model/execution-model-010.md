# Boundaries Between Validation, Planning, and Execution

## 1. Three Stages Answering Three Different Questions

A declarative specification describes results, rules, or a desired state. To turn that description into outcomes, an engine typically passes through three groups of work: **validating the specification**, **planning execution**, and **running the plan on real data and resources**.

These three stages answer three questions:

- **Parsing and validation:** Is the specification syntactically valid, well-typed, and meaningful in the current context?
- **Planning:** Which operations and strategies can carry out the specification?
- **Execution:** When running against actual data, state, and resources, what results does the system actually produce?

The overall flow can be pictured as:

```text
Specification + schema + configuration
          |
          v
Parsing and validation
          |
          v
Logical representation / internal model
          |
          v
Planning and optimization
          |
          v
Execution plan
          |
          v
Runtime: read data, compute, call services, write results
          |
          v
Results / errors / incomplete state
```

This is a conceptual division. Real engines may merge or iterate over some steps. For example, a query can be replanned mid-execution; a controller may plan new actions after every state observation. What matters is distinguishing what is verified before execution from what can only be known during actual execution.

## 2. Parsing and Validation: Is the Specification Valid?

The analysis stage determines whether the specification can be interpreted under the semantics of the language and environment. Its output is usually a checked structured representation, such as an AST, typed expression, constraint model, or normalized configuration.

### Syntax Checking

The parser checks whether the input conforms to the grammar. For example, an SQL statement missing `FROM`, missing parentheses, or misplacing keywords is rejected before the engine touches data.

```sql
SELECT customer_id
FROM orders
WHERE payment_status = 'PAID';
```

The parser can build an AST from a valid statement. At this step, the engine understands statement structure, yet has not necessarily confirmed that the table exists, the caller has read permission, or any matching rows exist.

### Name Resolution and Type Checking

The engine resolves table names, columns, functions, variables, and parameters in the current scope. It then checks data types, conversions, and function signatures. For example, referencing `orders.unknown_column` fails even if SQL syntax is valid.

In a DSL, similar checks verify whether configuration fields exist in the schema, values match expected types, and attributes are permitted in their positions.

### Semantic and Contract Checking

A syntactically valid and well-typed specification can still violate business rules. For example:

- Start time must be earlier than end time.
- Allocated quantity must not be negative.
- An identifier must be unique within a tenant scope.
- A constrained variable must have a non-empty domain.
- A configuration may only request an API version supported by the controller.

These conditions can be checked during analysis if the engine has enough information. Some conditions can be checked only against live data or actual state, and thus must wait until runtime.

### Permission and Reference Checking

Some systems validate permissions during analysis or planning. For instance, a database may check table read privileges before executing a query. Another engine may verify data-source access when opening connections. Regardless of when checks occur, permissions can change before or during execution; early checks never replace enforcing valid permissions at runtime.

### Outcome of Validation

The best outcome of this stage is that the specification can be interpreted under known semantics and handed off to planning. It **does not prove** that data exists, a solution exists, resources suffice, or external services will be available.

For example, a query may be valid yet return 0 rows. A constraint model may be valid yet infeasible. A desired-state configuration may pass schema checks yet fail because needed resources do not exist or quotas are exhausted.

## 3. Planning: How Can It Be Executed?

After understanding the specification, the engine determines how to carry it out. A plan describes the operations, algorithms, ordering, partitioning, data flows, or search strategies to use.

### Logical Plan and Physical Plan

A logical plan states **which operations must be performed**. A physical plan states **which algorithms and resources will be used to perform them**.

Example with an SQL query filtering orders:

```text
Logical plan:
  Project(customer_id)
    Filter(payment_status = 'PAID')
      Scan(orders)

Possible physical plan:
  Index Scan(orders_payment_status_idx)
    -> Filter / Project
```

Without a suitable index, the physical plan may use a table scan. Two physical plans can produce the same result at different costs.

### Cost Estimation and Selection

The optimizer may rely on row-count statistics, data distributions, indexes, memory, CPU, I/O, and network costs to compare candidate plans. The selected plan is the one predicted to fit best under the cost model, not a guarantee that it will be fastest on every run.

Estimates can be wrong due to stale statistics, data skew, correlated columns, or cache states differing from assumptions. A plan that performs well on small data may become inefficient when data grows sharply.

### Plans Can Be Built Upfront or at Runtime

Some engines generate the entire plan before execution. Others plan incrementally, defer decisions until more data is known, or adapt plans when runtime observes row counts far from estimates.

For instance, adaptive query execution may switch join strategies after one stage completes and actual row counts are known. A solver may run presolve and then choose branching heuristics based on problem structure. A controller may compute its next action after each resource state observation.

Thus "having a plan" does not always mean all execution decisions were fixed upfront.

### A Plan Does Not Guarantee Success

A plan only shows how the engine intends to perform the work. At runtime, an index may no longer be favorable, connections can drop, memory can exhaust, a solver can time out, or target resources may remain unready. A plan can also be canceled before finishing.

## 4. Execution: What Happens on Real Data and Resources?

The runtime executes chosen operators, interacts with data sources, and manages resources. Depending on the engine, work may include reading records, applying functions, traversing rules, searching for solutions, calling APIs, writing state, or awaiting events.

Factors revealed only during execution include:

- Actual row counts and real data distributions.
- Network latency, connection state, and responses from external services.
- Memory, CPU, I/O, quotas, and concurrency limits.
- Transaction conflicts, locks, concurrent data mutations, and consistency levels.
- Side effects such as writing to databases, sending notifications, or mutating resources.
- Completion time, cancellation behavior, and failure recovery.

Runtime outcomes may be success, partial success, empty result, infeasibility, unknown status, timeout, or infrastructure failure. Systems must represent these statuses clearly enough so callers do not misinterpret them.

## 5. What Cannot Be Concluded from Analysis and Planning Alone

Several common misconceptions arise from collapsing these three stages into one:

| Pre-Execution Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Statement parses successfully | Syntax conforms to grammar | Table contains data or query will succeed |
| Types and names are valid | Expressions match schema and types | Actual values satisfy business conditions |
| Execution plan exists | Engine found an execution strategy | Plan will complete within time limits |
| Optimizer estimates low cost | Plan looks good given statistics | Actual execution time is guaranteed to be low |
| Constraint model is valid | Model can be processed by the solver | Problem has a solution or optimality is proven |
| Desired state matches schema | Configuration can be accepted | Actual state has converged |

This distinction is especially important in API design. An API may return `accepted` after validating configuration while convergence happens asynchronously. Returning `success` immediately upon ingestion can mislead callers into believing the target state is already achieved.

## 6. SQL: Valid Parse and Plan Can Still Fail at Runtime

Consider the query:

```sql
SELECT customer_id, SUM(total_amount) AS spent
FROM orders
WHERE payment_status = 'PAID'
GROUP BY customer_id;
```

A DBMS may perform these steps:

1. Parse the statement and build an AST.
2. Resolve `orders`, `customer_id`, `total_amount`, and `payment_status` against the schema.
3. Check types, permissions, and relevant SQL rules.
4. Build a logical plan comprising Scan, Filter, Aggregate, and Project.
5. Select a physical plan, e.g., Seq Scan with Hash Aggregate or another strategy.
6. Open the required snapshot/transaction, read data, and execute operators.
7. Return results or runtime errors.

A query can pass parsing and planning yet still fail when opening connections, reading disk, executing functions, allocating memory, or being canceled. It can also succeed and return an empty set. An empty set is a valid result, not a runtime error.

`EXPLAIN` usually displays the estimated plan without running the entire query. `EXPLAIN ANALYZE` in many DBMSs actually executes the query to gather live metrics; therefore watch for side effects if the query or invoked functions mutate data. Exact command names and behavior depend on the DBMS.

## 7. Java Stream: Building a Pipeline vs. Running It

Java Stream clearly illustrates the gap between building a transformation description and executing it:

```java
Stream<String> pipeline = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName);

List<String> names = pipeline.toList();
```

Intermediate operations such as `filter` and `map` are typically lazy. Creating the pipeline does not traverse the entire source or call functions on every element. The terminal operation `toList()` triggers traversal and executes the stages.

Key differences to remember:

- Java compilation errors and lambda type checks happen prior to runtime.
- Exceptions thrown inside `isPaid` or `customerName` occur only when the corresponding element is processed.
- The data source may change or throw errors during traversal.
- Pipelines may stop early with short-circuiting operations such as `findFirst` or `anyMatch`.
- Parallel execution can alter work partitioning and completion order; side effects on shared state can cause bugs.

Therefore, successfully constructing a Stream pipeline does not prove every element can be processed without errors.

## 8. Logic and Rule Systems: Valid Rules Do Not Guarantee Query Termination

In logic programming, parsers and compilers can validate rule syntax, relations, and variables. The engine may build inference structures such as relation indexes, dependency graphs, or pattern-matching networks.

However, a specific query may:

- Have no proof and return logical failure.
- Have one or multiple proofs.
- Search for a very long time due to a huge inference space.
- Fail to terminate with recursive programs or unsuitable search strategies.
- Hit runtime errors when calling external functions or accessing data.

For example, a recursive rule can be syntactically valid yet create an infinite search space without an appropriate stopping condition. Loading or compiling a rule set successfully only confirms the load/compile stage; it does not guarantee every query will terminate in finite time.

## 9. Constraint Solvers: Valid, Feasible, and Optimal Are Different Statuses

A constraint model may pass structural checks, variable types, and domain checks, then get converted to an internal form and presolved. During search, a solver can return several distinct statuses:

| Status | Meaning |
| --- | --- |
| Feasible / SAT | Found at least one solution satisfying all constraints |
| Optimal | Found a solution and proved optimality under the objective function |
| Infeasible / UNSAT | Proved no solution exists within the model |
| Unknown | Neither feasibility nor infeasibility determined within run limits |
| Feasible, non-optimal | Found a feasible solution, though optimality is not yet proven |

If a solver times out after finding a good solution, that solution may still be useful yet must not be called optimal without a proof. If it times out before finding any solution, you cannot conclude the model is infeasible. Preserve exact statuses and execution bounds in API outputs.

## 10. Desired State: Accepting Configuration vs. State Convergence

In desired-state systems, workflows usually have two rhythms:

1. **Ingestion and validation:** check schema, permissions, policies, and ability to interpret the configuration.
2. **Reconciliation:** controllers observe actual state, compare with desired state, act, and observe again.

Example configuration:

```yaml
service:
  name: checkout
  replicas: 3
```

API acceptance of the configuration means only that the request was recorded. Controllers still must create or adjust resources. Progress can stall due to quota exhaustion, insufficient node capacity, image pull failures, or unready dependencies.

An operational status model should distinguish at least `Accepted`, `Reconciling`, `Ready`, and `Failed` (exact names vary by platform). Expose readiness conditions, error details, and update timestamps so users know which stage the system is in.

Because reconciliation runs repeatedly, actions must be safe to retry. Controllers must handle drifted state, partial failures, and mid-execution restarts.

## 11. Which Stage Does an Error Belong To?

Categorizing errors by stage pinpoints where to fix them and how to report back to callers.

| Stage | Error Examples | Common Remediation |
| --- | --- | --- |
| Parse | Syntax error, missing parenthesis, malformed YAML | Fix source specification and report error location |
| Semantic validation | Nonexistent column, incompatible types, missing required field | Fix schema, types, or input contract |
| Authorization | Lacks table read or resource creation privilege | Verify identity and access policies |
| Planning | No supported operator, missing stats, unable to generate plan | Check features, connectors, statistics, and engine config |
| Runtime | Connection drop, OOM, timeout, function error, deadlock | Fix resources, data, dependencies, or execution strategy |
| Result validation | Output violates postconditions or target state unreached | Inspect model, data, rules, and control actions |

Boundaries vary across engines. For instance, some permission errors surface only when accessing resources; some engines prepare data sources during planning. When investigating, use logs and actual state to pinpoint the stage where the failure occurred rather than relying solely on error category names.

## 12. Observing and Reporting Status Across Stages

An operable system reports which stage work is in, what has completed, and what blocks progress.

Useful telemetry typically includes:

- **Validation:** error codes, location in specification, invalid fields, schema/version used.
- **Planning:** selected plan, estimated rows/cost, planning timestamp, and reasons for plan changes if any.
- **Execution:** duration, actual row counts, CPU, memory, I/O, retry counts, completed stages, and raised errors.
- **Desired state:** observed state, desired state, pending actions, readiness conditions, and latest reconciliation time.
- **Correlation:** request ID or job ID linking logs, metrics, and traces across services.

Not every system needs to expose full internals. Yet APIs and operational dashboards should distinguish "accepted," "planned," "running," "completed," "empty result," and "failed." This prevents callers from retrying partially succeeded operations or mistaking a pending status for completion.

## 13. Side Effects, Transactions, and Retryability

In pure computations, evaluation simply yields new values. Yet a declarative engine may also invoke user-defined functions, write data, emit notifications, or alter resources. Such side effects make the boundary between planning and execution especially critical.

Design principles:

1. Keep expressions eligible for optimization as pure and deterministic as possible.
2. Isolate write or service-calling operations into steps with explicit contracts.
3. Define transaction boundaries and mid-failure behavior.
4. Use idempotency keys or equivalents whenever an operation may be retried.
5. Never assume planning an action means its side effect has occurred.
6. Persist per-step outcomes to enable resuming or compensating after failure.

For example, a workflow might compute a recipient list via pure transformations and then send notifications in a separate step. If sending fails mid-way, the system must know which recipients already received notifications to prevent duplicates on retry. A database transaction protects data changes within its scope, yet does not automatically roll back emails or external API calls.

## 14. Designing API Contracts for the Three Stages

An API executing specifications should clearly distinguish synchronous steps, asynchronous steps, and verified statuses. An illustrative response shape:

```json
{
  "requestId": "job-123",
  "validation": {
    "status": "PASSED"
  },
  "planning": {
    "status": "CREATED",
    "planVersion": "v4"
  },
  "execution": {
    "status": "RUNNING"
  },
  "result": null
}
```

This is only an example structure. Production systems need defined schemas, status enums, error formats, and state transition rules. If an API returns immediately after validation, it should state clearly that work was accepted and provide a tracking ID. Once runtime completes, a status poll or callback event delivers the final result.

A solid contract also specifies:

- When a request is considered accepted.
- Whether cancellation is permitted after planning or once running.
- Whether retries create a new job or resume the existing job.
- Whether timeouts govern API waiting time or engine execution duration.
- How partial results are persisted, rolled back, or returned.
- Whether final state can be updated again, especially in continuous desired-state systems.

## 15. Diagnostic Workflow When Results Disappoint

When a specification fails to produce expected outcomes, inspect in order:

1. **Validate the specification:** are syntax, schema, types, names, permissions, and preconditions valid?
2. **Inspect the plan:** which operators or strategies did the engine pick? Were any steps skipped or unsupported?
3. **Check estimates:** do projected row counts and costs make sense for the data?
4. **Observe runtime:** which operator/stage failed? Were there timeouts, resource shortages, conflicts, or external dependency errors?
5. **Verify results:** is an empty result valid, or is input data unexpected? Are postconditions met?
6. **Audit side effects:** which actions actually executed, which did not, and can retries run safely?

This sequence narrows down root causes. For example, if a query returns empty, check filters and data before blaming the optimizer. If a solver returns `unknown`, check timeouts and search limits before rewriting the model. If a controller reports `Accepted` yet not `Ready`, check reconciliation events and dependent resources.

## Conclusion

Parsing and validation confirm that a specification can be understood; planning selects how to carry it out; runtime alone reveals what happens on real data and resources. The three stages are tightly linked yet never interchangeable: valid does not mean solvable, planned does not mean guaranteed to succeed, and accepted does not mean desired state is achieved.

Separating these stages clearly allows systems to report errors accurately, track progress cleanly, and handle retries and side effects safely. Developers also gain a sound basis for deciding whether to fix the specification, adjust the plan, or resolve runtime conditions.
