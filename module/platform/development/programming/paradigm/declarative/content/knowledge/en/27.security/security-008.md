# Expensive Queries, Large Solution Searches, and Resource-Exhausting Regular Expressions

## Objectives

After this lesson, you will be able to:

- Explain why a syntactically valid specification can still consume practically unbounded CPU, memory, I/O, or time.
- Identify SQL queries with excessive scans, joins, sorts, aggregations, or recursion.
- Design execution budgets and admission control policies for query engines.
- Distinguish client-side timeouts from actual computation cancellation in databases or workers.
- Understand why constraint solving costs can escalate rapidly as variable domains and constraint counts grow.
- Bound search space sizes, time, memory, and requested solution counts.
- Recognize catastrophic backtracking in regexes and the risk of Regular Expression Denial of Service (ReDoS).
- Select appropriate regex engines and input rules for untrusted data.
- Embed resource limits consistently across DSLs, APIs, and execution engines.
- Test, observe, and operate systems against expensive or intentionally overloading workloads.

## 1. Why Can Declarative Queries Exhaust Resources?

Declarative programming allows users to describe desired results while the engine chooses the execution strategy. That separation gives optimizers broad freedom, yet it creates an important security boundary: specification authors may not see the actual execution cost of what they submit.

A short query can scan billions of records. A small set of constraints can produce a vast search space. A regex only a few characters long can force a backtracking engine to explore huge numbers of input partitions.

These issues typically impact availability:

- CPU is monopolized by long-running computation.
- Heap or memory quotas are consumed.
- Temporary storage and disk I/O spike.
- Connection pools are held for long durations.
- Worker queues back up.
- Other legitimate requests wait or time out.
- Database, solver service, or API costs spike unexpectedly.

A secure system must treat execution cost as part of its contract, not an afterthought addressed only after production overloads.

### 1.1. Valid Specifications Do Not Guarantee Reasonable Cost

Parsers can accept queries that match the grammar. Type checkers can confirm fields and operators have compatible types. Yet those checks do not prove a query can finish within budget.

Similarly:

- A constraint model may be valid yet contain too many variables.
- A regex may be syntactically valid yet exhibit extreme complexity on certain inputs.
- A workflow may lack syntactic loops yet trigger massive fan-out.
- A recursive query may be valid yet traverse deep graphs or hit cycles.

Therefore, execution pipelines need cost checks, runtime limits, and cancellation mechanisms.

## 2. Threat Model and Trust Boundaries

Before setting limits, identify who can submit specifications and how much resource they are permitted to consume.

Input sources may include:

- End users entering filters or search expressions.
- Customers submitting SQL/DSLs via APIs.
- Tenants creating rules or workflows.
- Uploaded configuration files.
- Internal services submitting constraint models.
- External events or data translated into queries.

Do not assume internal inputs are always trustworthy. Misconfigurations, partially controlled data, or compromised credentials can also inject dangerous workloads into the engine.

### 2.1. Identify Assets to Protect

- CPU and worker counts.
- Heap, native memory, and memory quotas.
- Database connections and transactions.
- Disk, temporary tablespaces, and spill areas.
- Solver workers and queues.
- Cache capacity.
- Network and external service quotas.
- Latency of competing workloads.
- Infrastructure cost per tenant or user.

### 2.2. Define Submitter Permissions

An API might let users filter and sort data without letting them freely pick any table, function, or join. A policy DSL might permit field comparisons while forbidding network or filesystem calls.

Capability restrictions reduce both security risk and cost. If an expression cannot invoke expensive operations, it cannot abuse them to exhaust resources.

### 2.3. Distinguish User Errors from System Errors

When budgets are breached, return structured errors:

- Query rejected for exceeding estimated limits.
- Solver stopped due to timeout.
- Regex input exceeded limits.
- Worker cancelled due to request deadline.
- System rejected due to concurrency quota.

Never return an empty result as if computation succeeded. Nor should you report `UNSAT` when a solver merely ran out of time.

## 3. Expensive SQL Queries: Sources of Cost

SQL describes the data to retrieve and relational conditions. Optimizers pick scans, index lookups, joins, sorts, aggregations, or alternative plans.

Cost depends on data and plans, not merely character length of the query.

### 3.1. Full Table Scans and Low Selectivity

When predicates are unselective or lack suitable indexes, the database may scan many rows to return a tiny result.

Example:

~~~sql
SELECT id, customer_id, total
FROM orders
WHERE status = ?
  AND created_at >= ?;
~~~

This query is not automatically cheap. Check:

- Row count in `orders`.
- Fraction of rows matching `status`.
- Distribution of `created_at`.
- Existing indexes.
- Optimizer statistics.
- Number of columns read.
- Whether partition pruning takes effect.

Indexes reduce I/O, yet they are not always optimal. Poor column ordering, low selectivity, or queries returning most of the table can make sequential scans cheaper.

### 3.2. Joins Amplifying Cardinality

Joins can yield more rows than their inputs if keys are non-unique or relationships match many rows.

For instance, joining an order to many events and then to many line items can multiply intermediate row counts by the product of cardinalities on each side.

Verify:

- Are join keys indexed?
- Are keys unique?
- What is the expected match ratio?
- Are all join conditions present?
- Can filters run before joins?
- Must duplicates be preserved?

Never blindly add `DISTINCT` to mask broken join cardinality if removing duplicates alters semantics.

### 3.3. Sorts and Aggregations

`ORDER BY`, `GROUP BY`, `DISTINCT`, and window functions often require buffers, hash tables, or sort structures.

Costs rise when:

- Input row counts are large.
- Keys have high cardinality.
- Rows are wide.
- Memory grants are small and force spilling.
- Multiple blocking operators appear in the same plan.
- Sorting is requested on expressions lacking matching indexes.

A small `LIMIT` does not necessarily make sorting cheap. If the engine must inspect the entire input before finding top rows, read costs remain large; some plans optimize top-N sorts, so inspect actual plans.

### 3.4. Recursive Queries and Graph Traversal

Recursive CTEs or graph traversals can descend deeply, revisit many nodes, or encounter cycles.

Require:

- Depth limits.
- Visited-node or cycle-detection rules.
- Limits on traversed nodes/edges.
- Timeouts.
- Result size limits.
- Explicit policy when hitting limits.

If business logic expects complete traversals, hitting a limit must report an incomplete status rather than silently returning partial results as complete.

### 3.5. N+1 Queries and Fan-Out

An initial query can trigger numerous secondary queries in the application layer—for example, reading 500 customers and issuing a separate query per customer.

Total query count scales with record count. This fan-out is often invisible when inspecting single SQL statements in isolation.

Monitor queries per request, use batch fetches or appropriate joins, and bound secondary operations.

## 4. Do Not Treat LIMIT as a Complete Budget

`LIMIT` caps returned rows, yet it does not guarantee bounds on CPU, rows scanned, memory, or I/O.

A query seeking a rare predicate match may scan most of a table before finding those rows. Queries with sorts or aggregations may process huge volumes before applying the limit.

A query budget should span multiple dimensions:

| Resource | Applicable Limits |
|---|---|
| Wall-clock time | Deadline or statement timeout |
| CPU | CPU quota or execution budget |
| Rows scanned | Scan budget if supported by the engine |
| Rows returned | Result row limit |
| Result bytes | Payload limit |
| Memory | Per-query memory quota |
| Temporary I/O | Spill/temp tablespace quota |
| Joins/recursion | Join, depth, or node budgets |
| Concurrency | Concurrent queries per tenant |
| Queue | Queue length and queue wait deadline |

Not every database exposes every quota type. When an engine lacks direct scan budgets, combine cost estimates, workload groups, timeouts, and application-layer bounds.

## 5. Cost Models and Admission Control

Before execution, an engine can estimate cost from logical plans, statistics, cardinalities, and operators.

~~~text
Query / DSL
    |
    v
Parse and validate
    |
    v
Build logical plan
    |
    v
Estimate cost
    |
    +---- Within budget ----> Admit execution
    |
    +---- Over budget ------> Reject / require approval
                                  |
                                  v
                           Structured diagnostic
~~~

Cost estimates are not oracles. Statistics can be stale, data skewed, and runtime parameter values can shift true cardinalities far from estimates.

### 5.1. Static Cost Checks

Early rejection based on structure can catch:

- Join counts exceeding limits.
- Unbounded recursive depth.
- Queries missing policy-required predicates.
- DSLs calling disallowed functions.
- Regexes exceeding length bounds.
- Solver models with too many variables or overly wide domains.

Static checks are cheap, yet they cannot predict every data-dependent cost.

### 5.2. Dynamic Cost Enforcement

During execution, the engine tracks:

- Elapsed time.
- CPU or instruction budgets.
- Memory.
- Processed rows/edges/assignments.
- Intermediate state size.
- Temporary I/O.
- External function invocation counts.

When budgets are exceeded, the engine must halt and release resources cleanly.

### 5.3. Budgets by Tenant and Workload

One tenant must not exhaust shared pools simply by submitting many valid queries.

Apply:

- Per-user and per-tenant concurrency limits.
- Per-operation rate limits.
- Workload classes: interactive, batch, admin.
- Separate queues or weighted fair scheduling.
- Daily compute quotas.
- Bounded priorities.
- Load-aware admission control.

Quotas must prevent starvation of critical workloads and surface observability when requests are throttled.

## 6. Timeouts, Deadlines, and Cancellation

Timeouts help only when they actually stop computation or reclaim resources.

Distinguish:

- Client timeout: client stops waiting for a response.
- Request deadline: system determines the request is no longer useful past a cutoff.
- Engine timeout: query/solver enforces its own time limit.
- Cancellation: signal propagated to running computations.
- Cleanup: connections, transactions, buffers, and workers released.

A client closing its socket does not always guarantee the database stops the query immediately.

### 6.1. Propagating Deadlines Across the System

If an API has a 2-second deadline, the service should not issue a downstream query with a 30-second timeout and tie up workers after the client abandons the request.

Propagate deadlines or remaining budgets across layers:

~~~text
API deadline
    |
    v
Application remaining budget
    |
    +--> Database statement timeout
    |
    +--> Solver time limit
    |
    +--> External call timeout
    |
    v
Cancellation and cleanup
~~~

Every downstream timeout should be less than or equal to the remaining budget, reserving time for cleanup and returning a response.

### 6.2. Cancellation Requires Cooperative Support

Engines should poll cancellation at safe points:

- Between batches.
- After a fixed number of nodes/assignments.
- Before the next expensive operator.
- Upon receiving runtime signals.
- Before writing outputs or committing.

If computations never check cancellation, outer timeouts fire while workers remain busy burning CPU.

### 6.3. Never Swallow Timeout Errors

Timeouts must be distinguished from:

- Empty results.
- `UNSAT`.
- Queries returning 0 rows.
- Syntax errors.
- Connection failures.
- Internal failures.

APIs should return dedicated statuses and error codes, indicating which limit was hit when safe to expose.

## 7. Large Solution Searches and Constraint-Solving Complexity

Constraint solvers seek assignments satisfying sets of conditions. For many problem classes, candidate possibilities grow exponentially or combinatorially as variable counts and domain sizes increase.

For instance, each Boolean variable has two values. With $n$ variables, potential assignments total $2^n$ prior to pruning.

With integer variables of domain size $d$, $n$ independent variables yield $d^n$ combinations. Modern solvers apply propagation, branching, learning, and heuristics to avoid exhaustive search, yet there is no guarantee every model solves quickly.

### 7.1. What Makes Solvers Expensive

- Large variable counts.
- Wide or unbounded variable domains.
- Non-linear constraints.
- Tightly coupled interdependent conditions.
- Difficult optimization objectives.
- Symmetry creating many equivalent solutions.
- Weak constraints yielding little pruning.
- Large encodings generating excessive clauses.
- Model structures poorly matched to the chosen solver.

### 7.2. Model Size Is Not Only Line Count

A 20-line model can define an enormous search space. Conversely, a model with many linear constraints can solve quickly when well-structured.

Measure:

- Variable counts by type.
- Domain sizes.
- Constraint counts.
- Literal/clause counts or internal representation size.
- Dependency depth.
- Objective counts.
- Solver state and branch counts.
- Propagation/search time.

### 7.3. SAT, UNSAT, and UNKNOWN

Never interpret every failure to return a solution as `UNSAT`.

| Status | Meaning |
|---|---|
| `SAT` | Found an assignment satisfying all constraints |
| `UNSAT` | Proved no assignment exists in the model |
| `UNKNOWN` | Solver could not determine |
| `TIMEOUT` | Time budget exhausted before reaching a conclusion |
| `RESOURCE_LIMIT` | Memory/step/branch limit reached |
| `ERROR` | Model or solver execution failed |

A timeout does not prove infeasibility. APIs must preserve exact termination reasons.

## 8. Bounding Search Spaces and Solver Budgets

A solver service accepting user models needs limits both before and during execution.

### 8.1. Input Limits

Set bounds on:

- Maximum variables.
- Maximum domain sizes.
- Maximum constraints.
- Expression length.
- Function or operator counts.
- Objective size.
- Requested solution count.
- AST depth.
- Number of queued models.

Thresholds should reflect benchmarks and infrastructure capacity rather than a single arbitrary number across all solver types.

### 8.2. Runtime Limits

Enforce:

- Time limits.
- Memory limits.
- Conflict/branch/step budgets if supported by the solver.
- Maximum solutions.
- Cancellation.
- Per-tenant concurrency.
- Worker isolation.

If a solver executes native code or may not halt promptly, process isolation with OS/container resource limits may be necessary. Thread interrupts alone do not reliably halt all solver libraries.

### 8.3. Guarding Unbounded or Infinite Domains

Integer variables lacking upper/lower bounds can make search or optimization hard to control.

Where business logic permits, impose explicit bounds. If bounds cannot be set, choose solvers and semantics suited to unbounded domains alongside explicit budgets and termination statuses.

Never silently truncate domains and present results as solving the full problem. When bounded approximations are used, outputs must state bounds and completeness caveats.

## 9. Making Solver Models Easier to Solve

Optimizing models can cut cost while preserving semantics.

### 9.1. Domain Reduction

Tighten variable domains using valid business rules.

For instance, if product quantities must lie in `[0, 500]`, declaring explicit bounds keeps the solver from exploring values outside that range.

Never impose guesses as bounds if they could eliminate valid solutions.

### 9.2. Constraint Propagation

Strong, explicit constraints help solvers prune impossible values early.

For example, instead of stating only `x + y <= 100`, if business rules dictate non-negativity and equality to `100`, model every confirmed condition explicitly.

### 9.3. Symmetry Breaking

When variables are semantically interchangeable, solvers can explore many solutions that differ only by permutation. Symmetry-breaking constraints prune redundant equivalents.

Prove that symmetry-breaking constraints never discard every representative of a valid solution equivalence class.

### 9.4. Decomposition

A model can often be partitioned into independent or domain-aligned pieces:

- Solve independent subproblems.
- Use intermediate results as bounds.
- Split by graph connected components.
- Solve feasibility first, then optimization.

Decomposition is valid only when cross-part interactions are fully accounted for. Splitting models arbitrarily can drop cross-domain constraints.

### 9.5. Incremental Solving

When a new model differs only partially, incremental solvers can reuse learned state or base constraints. Manage lifecycles carefully to avoid leaking state across tenants or incompatible models.

## 10. Requesting Multiple Solutions Also Needs Limits

A request may ask for all solutions. If solutions are numerous or infinite, output size and search time become practically unbounded.

Support:

- Maximum solution caps.
- Paged/batched solutions if supported by the solver.
- First solution or best solution modes.
- Objective and time budgets.
- Cancellation.
- Serialized result size caps.

When returning the first $k$ solutions, state clearly that the output is partial rather than the complete solution set. When optimizing, distinguish an incumbent solution from an optimality proof.

## 11. Regexes and ReDoS Risks

Regular expressions are a mini-DSL for describing string patterns. Many regex engines rely on backtracking to try alternative matches.

With certain patterns containing multiple branches or overlapping repetitions, non-matching inputs can cause engines to try vast numbers of splits before failing. This is catastrophic backtracking.

If regexes run against user-controlled inputs, attackers can craft strings causing prolonged CPU consumption—known as Regular Expression Denial of Service (ReDoS).

### 11.1. Why Can Backtracking Explode?

Suppose a pattern has repeating parts able to match the same characters in multiple ways. The engine can try numerous ways to partition the string into matching segments. When a string nearly matches yet fails near the end, the engine backtracks across many branches.

Attempt counts can grow exponentially with input length. Thus, inspecting regex length alone is insufficient to judge cost.

### 11.2. Example Pattern to Avoid

A classic illustrative pattern used to demonstrate ambiguous nested repetition is:

~~~regex
^(a+)+$
~~~

Given a long sequence of `a` characters followed by a non-matching character, a backtracking engine can explore huge numbers of ways to split the `a` sequence across repetitions before failing.

This example serves to recognize risky constructs in code reviews and defensive tests. Never apply patterns like this to unbounded inputs.

### 11.3. Pattern Risk Factors

Carefully review:

- Nested quantifiers.
- Alternations with overlapping prefixes.
- Repetitions over groups with multiple match paths.
- Complex lookarounds.
- Backreferences.
- Patterns dynamically assembled from user input.
- Long inputs or near-matching suffixes.

Not every nested quantifier guarantees trouble; check the exact grammar and engine. Still, ambiguous constructs must be vetted before running on untrusted data.

## 12. Defenses for Regexes

### 12.1. Prefer Simple Patterns

If a parser, tokenizer, or step-by-step format check works, do not cram an entire grammar into one complex regex.

Reduce ambiguity by:

- Using specific character classes.
- Avoiding unnecessary nested repetition.
- Avoiding alternations with overlapping prefixes.
- Anchoring patterns when matching whole strings.
- Splitting large patterns into bounded steps.
- Bounding input length prior to matching.

### 12.2. Choose Linear-Time Regex Engines Where Appropriate

Engines like RE2 are designed to avoid catastrophic backtracking and offer stronger complexity bounds across their supported feature set.

The trade-off is that features such as backreferences or certain lookarounds may be unsupported. Verify compatibility before switching engines.

In Java, consider RE2/J for user-supplied patterns if its supported syntax meets requirements. Never assume every regex engine shares `java.util.regex` semantics and features.

### 12.3. Bound Patterns and Inputs

Cap:

- Pattern length.
- Input length.
- Match attempts per request.
- Compiled pattern counts.
- Compiled pattern cache size.
- Execution-layer CPU/time budgets.

Capping input length is a helpful layer, yet it does not replace engine selection and pattern review. Even short inputs can trigger heavy costs on pathological patterns.

### 12.4. Timeouts Are Not Always Sufficient

Java's `java.util.regex` does not natively provide per-match timeouts. Running a matcher in a `Future` and calling `cancel(true)` does not guarantee computation stops promptly, because the engine does not necessarily poll interrupts during backtracking.

When handling untrusted regexes:

- Prefer engines with strong complexity bounds.
- Cap patterns and inputs.
- Run inside CPU- and memory-bounded workers/processes when needed.
- Enforce deadlines and cancellation at boundaries.
- Never let stuck threads hold resources indefinitely.

Do not rely on client timeouts to protect server CPU.

## 13. User-Supplied Regexes vs. System-Defined Regexes

These two cases carry different threat models.

**System-defined regexes** still require review and testing because inputs can be large or adversarially shaped.

**User-supplied regexes** require tighter permission and cost controls:

- Cap pattern size.
- Restrict syntax features.
- Validate or compile inside a safe environment.
- Choose an appropriately bounded engine.
- Cap input length.
- Cap match invocations.
- Enforce per-user quotas.
- Monitor timeouts and CPU usage.

If the system constructs regexes from input, escape literals properly instead of concatenating raw input into patterns. When searching for literal substrings, prefer string search APIs over regexes where possible.

## 14. Bounding Cost in DSLs and Query Builders

A DSL makes authoring queries convenient, yet its expressive power must be controlled.

A query DSL might allow:

~~~text
from Order
where status == PAID
  and total >= 1000
select id, total
limit 100
~~~

The engine should verify:

- Are entities and fields allowlisted?
- Are mandatory filters or partition restrictions present?
- Are join counts within policy?
- Are sort/group keys permitted?
- Is `limit` within bounds?
- Do functions have cost profiles?
- Are expression depth and node counts reasonable?
- Does the query estimate fit within budget?

### 14.1. Never Execute Arbitrary Code

Never translate DSL text into Java, shell, or SQL strings and eval them carelessly.

Parse into a restricted AST, resolve symbols against a schema, type-check and authorize, then compile into parameterized queries or a controlled interpreter.

### 14.2. Function Registries with Cost Metadata

A DSL can register functions alongside metadata:

| Function | Characteristics | Policy |
|---|---|---|
| `lower(text)` | Cost scales with string length | Bound input |
| `lookupCustomer(id)` | External I/O | Timeout, quota, cache |
| `regexMatch(pattern, text)` | Potentially expensive | Safe engine, cap pattern/input |
| `graphReachable(node)` | Depends on node/edge counts | Traversal budget |
| `solve(model)` | Search cost | Variable/time/memory budgets |

If a function has side effects or calls services, distinguish it clearly from pure expressions. Optimizers must not arbitrarily reorder, cache, or drop effectful calls.

## 15. End-to-End Resource Governance Across the Pipeline

API-level limits alone fail if downstream components lack deadlines or queues grow unbounded.

A pipeline can enforce controls across layers:

~~~text
Ingress
  |
  +--> Authentication / tenant quota
  |
  +--> Input size and syntax limits
  |
  +--> Static complexity analysis
  |
  +--> Admission control
  |
  +--> Bounded queue
  |
  +--> Engine execution budget
  |
  +--> Cancellation / cleanup
  |
  +--> Result size limit
~~~

Each layer can reject early once it determines a request cannot satisfy policy.

### 15.1. Bounded Queues

Unbounded queues merely shift overload from CPU to memory. When producers outpace consumers, backlogs grow and retain payloads longer.

Use bounded queues, queue wait deadlines, and backpressure. When full, reject or throttle producers per contract instead of accepting endlessly.

### 15.2. Fairness and Isolation

One expensive request must not block every tenant. Use:

- Per-tenant concurrency limits.
- Dedicated worker pools for solvers or regexes.
- CPU/memory quotas.
- Weighted scheduling.
- Circuit breakers for dependencies.
- Bulkheads separating interactive and batch workloads.

Isolation must be tested along failure paths too. Timed-out workers must be reclaimed before taking subsequent requests.

### 15.3. Graceful Degradation

If the system may return partial results, clearly indicate incomplete status and reason.

Examples:

- Query stopped at scanned-row limit.
- Solver returned an incumbent without optimality proof.
- Graph traversal stopped at node budget.
- Search returned top results before deadline.

Never disguise partial results as complete results in APIs or reports.

## 16. Observing Costs and Detecting Abuse

Track by workload class and tenant:

- Query latency and timeout rates.
- Rows scanned/returned.
- Join cardinalities and spill bytes.
- Query queue wait times.
- Solver variables, constraints, branches, and termination reasons.
- Regex pattern length, input length, and match duration.
- CPU time and peak memory.
- Cancellations requested/completed.
- Requests rejected by quotas.
- Queue depth and worker utilization.

Avoid logging raw sensitive inputs or regexes containing private data unless necessary. Record fingerprints, lengths, error categories, and protected references.

### 16.1. Distinguishing Expensive Legitimate Workloads from Abuse

A large analytics report may be valid yet belong in a batch pool. A tenant firing thousands of repetitive queries may reflect a bug or abuse.

Correlate:

- Identity and tenant.
- Workload class.
- Request rate.
- Cost estimate.
- Actual resource consumption.
- Historical baselines.
- Error/retry patterns.

Rate limiting solely by request count is often insufficient: one very expensive request can consume more resources than thousands of small ones.

### 16.2. Resource- and Impact-Based Alerts

Alerts should reflect:

- CPU saturation.
- Memory pressure.
- Database connection exhaustion.
- Spilling above baseline.
- Spikes in solver timeouts.
- Anomalous regex match durations.
- Rising queue age.
- Incomplete cancellations.
- Latency degradation on competing workloads.

## 17. Testing Security and Resource Limits

Correctness tests do not prove resilience against resource exhaustion. Write dedicated tests for limits and failure behavior.

### 17.1. Query Tests

- Large-scan queries are rejected or stopped by budgets.
- Abnormal join cardinality cannot grow memory without bound.
- Cyclic recursive queries are bounded.
- Result byte limits take effect.
- Cancellation frees connections and transactions.
- A single tenant cannot breach its concurrency quota.
- Parameterization prevents input from altering query structure.

### 17.2. Solver Tests

- Models with overly broad domains are rejected or bounded.
- Time limits return true `TIMEOUT`/`UNKNOWN`.
- Memory limits do not crash the main process.
- Maximum solution caps stop enumeration promptly.
- Cancellation halts workers.
- `SAT`/`UNSAT` are never confused with timeouts.
- Bounded approximations are never reported as complete.

### 17.3. Regex Tests

- Pattern length limits.
- Input length limits.
- Ambiguous patterns are rejected or run on bounded engines.
- Failed matches on near-matching inputs do not burn excessive CPU.
- Compiled pattern caches enforce eviction and size bounds.
- Timeout/cancellation behavior verified on the actual engine.

Avoid running massive ReDoS tests on unisolated shared CI workers. Use bounded inputs and quota-enforced test environments.

### 17.4. Load and Stress Tests

Exercise workloads at multiple scales:

- A normal request.
- Multiple concurrent requests.
- One expensive request competing with small requests.
- Multiple tenants under simultaneous load.
- Slow dependencies.
- Cancellation mid-computation.
- Saturated queues.

The goal is verifying the system upholds limits and fairness, not merely measuring peak throughput.

## 18. Checklist for Reviewing Expensive Specifications

Before running queries, solver models, or regexes on untrusted data, ask:

- Who is authorized to submit specifications?
- Are entities, fields, operators, and functions allowlisted?
- Are source and AST sizes bounded?
- Are costs estimated before execution?
- Are deadlines, CPU, and memory budgets enforced?
- Are result sizes and intermediate states bounded?
- Are bounded queues and per-tenant quotas in place?
- Does cancellation actually reach the underlying engine?
- Are connections, transactions, and workers cleaned up?
- Are partial results, timeouts, and unknown statuses clearly reported?
- Do logs/metrics surface expensive workloads?
- Are there regression tests for resource-exhausting inputs?

## 19. Common Misconceptions

**"If a query is valid, the database should be able to run it."** False. Valid syntax guarantees neither reasonable cost nor fitting within budget.

**"LIMIT 100 always makes a query cheap."** False. The engine may scan, join, or sort huge datasets before capping output.

**"Adding an index always fixes an expensive query."** False. Indexes add write overhead, may lack selectivity, or may not match the plan.

**"A client timeout means the database stopped."** False. Propagate cancellation and verify the engine frees resources.

**"When the solver returns no solution, it means UNSAT."** False. It could be timeout, `UNKNOWN`, or a resource limit.

**"Capping constraint count is enough."** Insufficient. Domain sizes, constraint types, branching, and objectives strongly dictate difficulty.

**"All short regexes are safe."** False. Ambiguous constructs can trigger massive backtracking even in short patterns.

**"Future.cancel(true) guarantees stopping Java regexes."** False. `java.util.regex` lacks per-match timeouts, and matchers do not necessarily check interrupts during backtracking.

**"Request-count rate limiting is enough."** Insufficient. Resource cost per request can vary dramatically.

**"Timing out and returning whatever results exist is fine."** False unless the API explicitly marks them incomplete. Consumers may mistake partial data for complete results.

**"Replaying production traffic to test is safe."** Unsafe if queries, solvers, or workflows trigger side effects. Use sandboxes, dry-runs, or fake sinks.

## 20. Process for Implementing Resource Limits

1. **Define the threat model:** who submits queries, solver models, or regexes, and with what rights?
2. **Define workload classes:** interactive, batch, internal, or privileged.
3. **Set input limits:** source length, AST nodes, joins, variables, domains, pattern, and input lengths.
4. **Analyze costs:** static estimates, query plans, model metrics, or regex policies.
5. **Establish budgets:** wall time, CPU, memory, rows, branches, result bytes, and concurrency.
6. **Admission control:** reject or queue based on quotas and current load.
7. **Propagate deadlines:** from APIs down to databases, solvers, and external dependencies.
8. **Implement cancellation:** halt computations and clean up resources.
9. **Isolate workloads:** appropriate worker pools, processes, or resource groups.
10. **Define partial results:** statuses, completeness, and termination reasons.
11. **Observe operations:** costs, timeouts, queues, spilling, and resource peaks.
12. **Test abuse:** huge queries, hard models, risky regexes, and concurrency.
13. **Review periodically:** tune budgets using production telemetry and infrastructure capacity.

## Conclusion

Expensive queries, constraint models with huge search spaces, and backtracking regexes can all exhaust resources even when specifications are syntactically valid. This is an availability concern that must be designed into engines, APIs, and trust boundaries.

For queries, inspect cardinalities, joins, sorts, and recursion, and budget scans, memory, I/O, result sizes, and concurrency. For solvers, cap variables, domains, constraints, time, memory, and solution counts while separating `SAT`/`UNSAT` from `UNKNOWN` or `TIMEOUT`. For regexes, eliminate backtracking ambiguity, cap patterns/inputs, and prefer engines with safe complexity bounds for untrusted patterns.

Client timeouts or SQL `LIMIT` clauses are never enough on their own. Limits must reach the engine, cancellation must halt actual computation, queues must be bounded, and workers isolated. Measure costs, test failure paths, and explicitly signal incomplete results so a declarative specification cannot accidentally or deliberately starve competing workloads.
