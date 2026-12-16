# Bounding Depth, Size, Time, and Memory of Specifications

Declarative specifications are often treated as input data: users submit SQL, DSLs, expressions, rules, constraints, or desired-state configurations; the engine parses them and decides how to execute. Yet a syntactically valid specification can still demand huge amounts of work. A deeply nested expression can overflow the parser stack; a join or constraint search can generate an enormous search space; a macro/include can expand into millions of nodes; a pipeline can retain state exceeding memory; a query can run indefinitely or tie up workers for too long.

Therefore, resource limits are part of the language's security and operational contract. The engine must bound **depth**, **size**, **time**, and **memory** at every stage; combine static checks with runtime budgets; isolate users/tenants; and terminate work safely when thresholds are exceeded. The goal is protecting service availability while providing clear errors so specification authors know what needs adjustment.

## 1. Why Can a Declarative Specification Exhaust Resources?

A declarative program does not necessarily contain explicit loops. Nevertheless, the engine may have to perform substantial work to interpret and execute it:

- Parsing syntax trees with many levels of nesting.
- Expanding macros, templates, includes, or module dependencies.
- Resolving names and type-checking over a large AST.
- Building logical plans and exploring multiple optimization candidates.
- Searching for solutions in a large constraint space.
- Performing joins, sorts, aggregations, or recursion over large datasets.
- Holding state, caches, buffers, and intermediate results in memory.
- Calling external connectors or services that may be slow or unresponsive.

Risks can arise from intentionally malicious inputs or legitimate specifications that exceed expected scale. Any service accepting specifications from untrusted users must assume clients can send oversized, deeply nested, heavily branching, or computationally expensive inputs.

### 1.1. Resource Exhaustion Is a Security Issue

When one request consumes all CPU, memory, threads, connections, or temporary disk, other requests can slow down or fail. This is a form of *denial of service* (DoS).

Examples:

- An expression nested tens of thousands of levels deep overflows the parser stack.
- A small DSL file expands through repeated includes into a massive configuration tree.
- A query produces a Cartesian product between two high-cardinality tables.
- A constraint solver explores too many branches before finding a solution.
- A regex or UDF consumes CPU for an abnormally long time.
- A pipeline holds state for millions of keys without TTL/cleanup.

You cannot merely cap input file size and consider the system safe. A tiny specification can generate massive work after expansion or when run against real data.

### 1.2. Protecting Both the System and Legitimate Users

Limits set too low reject valid workloads; limits set too high allow one request to degrade the entire service. Design limits based on workload class, trust level, service tier, and available resources.

Limits should include:

- Safe defaults.
- System-administered maximums.
- Configurability within authorized bounds.
- Per-request/tenant budgets alongside total worker budgets.
- Diagnostics indicating which limit was exceeded.
- Metrics for tuning based on observed load.

## 2. Classifying Resource Budgets

An engine should distinguish limits by stage and resource type.

| Stage | Limits to Consider | Example Risk |
| --- | --- | --- |
| Ingress | Bytes, line count, token count, upload duration | Specification file too large. |
| Parse | Nesting depth, token count, AST node count, stack/depth budget | Deeply nested syntax tree. |
| Expand/resolve | Include count, macro expansions, dependency count, total nodes post-expansion | Include loops or expansion explosions. |
| Analysis | Symbol count, type depth, constraint count, compile duration | CPU-heavy resolution and type checking. |
| Planning | Operator count, plan candidates, optimizer duration, planner memory | Overly large search space. |
| Solve | Search nodes, iterations, timeout, memory | Constraint solver searches too long. |
| Execution | Deadline, CPU, memory, rows/bytes, concurrency | Query or pipeline monopolizes resources. |
| Output | Row count, bytes, record size, write rate | Result payload too large. |
| Long-lived state | Key count, state bytes, TTL, checkpoint size | Unbounded state growth. |

Do not collapse all limits into a single `max_size` or `timeout` parameter. A small file can yield a huge AST; a fast-planning query can run slowly at runtime; a low-memory task can still peg CPU.

## 3. Input Size Limits

Input limits form the earliest and usually cheapest line of defense.

Common limits:

- Total bytes of the request or file.
- Line count or document count in a bundle.
- Character length of a literal or identifier.
- Token count after lexical analysis.
- Number of referenced files/modules.
- Total bytes after decompression.

### 3.1. Bytes Differ from Characters

UTF-8 uses varying byte counts for different characters. When bounding network bandwidth or buffer memory, bytes are usually the right unit. When bounding identifier length per language semantics, counting Unicode code points or defined rules may be required.

Documentation must state the unit explicitly. `maxLength = 256` could mean 256 bytes, 256 Unicode code points, or 256 code units; those options are not equivalent.

### 3.2. Post-Decompression Limits

Do not inspect only compressed file size. A tiny payload can decompress into massive data. Limit all of:

- Incoming compressed bytes.
- Post-decompression bytes.
- Maximum compression ratio where appropriate.
- Decompression duration.
- Number of entries in an archive.

Checking must be streaming and abort as soon as thresholds are exceeded, avoiding decompressing the entire payload into memory before checking.

### 3.3. Document Count and Dependency Limits

A bundle can contain many small files whose total file count, total bytes, or dependency count is enormous. Cap both count and total size, and check for dependency cycles.

## 4. Bounding Parse Depth and AST Structure

Parsers often use recursion to handle nested expressions. Input like:

```text
((((((((((((amount + tax))))))))))))
```

can grow the call stack linearly with depth. Under poorly controlled input, huge nesting depths can cause stack overflows or excessive parser CPU consumption.

### 4.1. Max Nesting Depth

Define maximum depth for constructs such as:

- Parenthesized expressions.
- Blocks or nested statements.
- Object/list literals.
- Nested function calls.
- Nested generic types or schemas.
- Subqueries and nested queries.
- Recursive rules or expression trees.

Diagnostics should identify which construct exceeded the limit and where the deep nesting began.

### 4.2. AST Node Count

Shallow depth does not mean a small AST. An expression with hundreds of thousands of nodes at the same level still consumes substantial memory and analysis time.

Bound:

- Total AST nodes.
- Children per node.
- Literal and identifier counts.
- Function call counts.
- Statement/declaration counts.
- Total size of string literals.

### 4.3. Recursive Parsers and Iterative Parsers

A recursive parser needs depth guards before descending deeper. An iterative parser with an explicit stack makes memory control and depth-limit detection cleaner, though node and token limits are still required.

Do not rely on the runtime's default stack size as a security policy. Stack overflows happen too late and can crash workers.

### 4.4. Dedicated Limits for Type and Schema Nesting

Recursive schemas or nested types can send type checkers, serializers, and renderers into infinite descent without explicit rules. Specify whether recursive types are supported; if so, require cycle detection and depth budgets.

## 5. Bounding Macros, Templates, Includes, and Expansion

A short specification can expand into a huge structure.

Macro example:

```text
macro pair(x) = [x, x]
macro quadruple(x) = pair(pair(x))
```

If macros nest or expand repeatedly, node counts can grow far faster than source size.

Limit:

- Number of macro expansions.
- Expansion depth.
- Total generated nodes.
- Total bytes after expansion.
- Include/import count and total included content size.
- Dependency graph depth.
- Import/include cycles.

### 5.1. Cycle Detection

For dependency graphs, use visitation states such as `unvisited`, `visiting`, `visited` or an equivalent cycle-detection algorithm. Depth checks alone are insufficient because cycles can occur at shallow depths.

### 5.2. Limit Total Expansion, Not Only Per-Macro Expansion

If each macro may expand up to 1,000 nodes, a specification invoking 10,000 macros can still generate 10 million nodes. Enforce a request-wide total budget in addition to local per-macro limits.

### 5.3. Source Mapping

When expansion exceeds limits, diagnostics should report both the macro/include call site and the relevant definition site. Reporting locations only in the expanded AST makes it hard for authors to know what to fix.

## 6. Bounding Analysis and Planning Complexity

After parsing, the engine resolves symbols, checks types, builds logical plans, and optimizes. These steps also need budgets.

### 6.1. Symbol and Constraint Limits

Set bounds on:

- Tables, columns, aliases, and variables.
- Functions/operators per expression.
- Constraints and dependency edges.
- Scope depth or type-inference depth.
- Candidates in overload resolution.

### 6.2. Optimizer Search Space

Join reordering or rule-based rewrites can generate numerous plan candidates. With many joined relations, combinations grow rapidly. Optimizers must:

- Limit candidate count or optimization time.
- Use dynamic programming or controlled heuristics.
- Stop early once a good-enough plan is found.
- Retain a valid fallback plan.
- Report optimizer budget exhaustion separately from invalid queries.

If the optimizer runs out of time while holding a safe plan, the engine may select it per contract. If no viable plan exists, report a clear planning error.

### 6.3. Constraint Solvers

Constraint solvers can explore vast search spaces. Limits may cover:

- Search nodes or branches.
- Iterations.
- Solver time limit.
- Memory limit.
- Variable counts, domain sizes, and constraint counts.

`UNSAT` differs from `UNKNOWN` or `TIMEOUT`. Exhausting a budget does not prove a problem has no solution. APIs and diagnostics must distinguish these outcomes.

### 6.4. Complexity Guards Do Not Replace Runtime Budgets

Static estimates identify some risky queries, yet actual data, skew, and connector latency can still diverge from predictions. Combine planner estimates with runtime execution limits.

## 7. Per-Stage Time Limits

A single global timeout makes it hard to identify where work stalled. Maintain dedicated deadlines or budgets for major stages:

- Receiving and parsing requests.
- Analysis/type checking.
- Planning/optimization.
- Solver search.
- Waiting for resources or connections.
- Operator execution.
- Connector reads/writes.
- Output commit.

### 7.1. Overall Deadlines and Per-Step Timeouts

The overall deadline bounds how long the request may live. Per-step timeouts bound specific operations, such as opening a database connection or making an HTTP call.

Propagate the overall deadline down through stages so child stages do not keep working after the request has expired. Never sum per-stage timeouts in a way that accidentally exceeds the overall deadline.

### 7.2. Use a Monotonic Clock to Measure Duration

Elapsed-time measurement should use a monotonic clock. Wall clocks can jump due to time synchronization or system configuration changes. Calendar timestamps remain useful for logs, but avoid using them to compute timeouts when clocks can shift.

### 7.3. Timeouts Need Clear Semantics

When time expires, the engine must clarify:

- Is the entire request aborted or only the current stage?
- Was partial output already written?
- Is retrying safe?
- Have child tasks received cancellation?
- Is state/checkpoint retained or discarded?
- Is the result status failed, cancelled, partial, or unknown?

A client-side timeout does not prove the server stopped. Cancellation protocols or query/job status checks are needed to know the true state.

## 8. Cancellation Must Propagate to Child Work

When a user cancels a query or a deadline expires, the engine should propagate cancellation across operators, workers, connectors, and child tasks.

Key points:

- Poll cancellation at batch/record boundaries or safe points.
- Cancel child futures/tasks and close resources.
- Send cancel requests to databases or remote services when supported.
- Prevent new tasks from being scheduled once cancellation starts.
- Release buffers, temporary files, and connections.
- Record cancellation status and reason.

### 8.1. Cooperative Cancellation

Some tasks stop only when code polls a cancellation flag. If a UDF or plugin runs a loop without checking, it can continue consuming CPU after query cancellation.

For untrusted code, do not rely solely on cooperative cancellation. Use sandboxes or process/container isolation to terminate execution at a stronger boundary.

### 8.2. Do Not Treat Thread Interrupts as Guaranteed Stops

Java thread interruption is a cooperative signal. Code may ignore or swallow interrupts; native calls or external libraries may not stop promptly. Systems need timeouts on dependencies and mechanisms to terminate workers when required.

### 8.3. Cleanup After Cancellation

Cleanup also needs time bounds. If closing a resource hangs, workers remain occupied. Enforce cleanup timeouts and metrics to detect resource leaks.

## 9. Memory Budgets

Memory is easily consumed in large amounts by ASTs, plans, caches, state, joins, sorts, and intermediate results.

### 9.1. Distinguishing Heap, Off-Heap, and Total Memory

In the JVM, the heap does not encompass all memory used by the process. Direct buffers, native libraries, thread stacks, memory-mapped files, and other structures use off-heap or native memory.

Capping only heap size can still let a process breach its container memory limit. Monitor RSS/container memory and relevant pools.

### 9.2. Per-Request and Per-Worker Budgets

Each request can receive its own memory budget, while concurrent requests combined must fit within the worker budget.

Illustrative example:

```text
Worker memory budget:       8 GiB
Reserved for runtime:       2 GiB
Available for query work:   6 GiB
Concurrent query slots:     3
Per-query soft budget:      1.5 GiB
Shared safety reserve:      1.5 GiB
```

Numbers must be tuned for the runtime and workload. Avoid rigidly dividing memory equally if queries have diverse profiles; schedulers can allocate quotas dynamically while maintaining hard limits.

### 9.3. Memory Accounting

Engines should track memory per operator or task:

- ASTs and logical/physical plans.
- Join/aggregate hash tables.
- Sort buffers and shuffle buffers.
- Caches and state.
- Serialization/deserialization buffers.
- UDF/plugin allocations where measurable.

If an operator exceeds its budget, the engine can spill to disk where semantics and configuration permit, throttle concurrency, or fail gracefully.

### 9.4. Spilling Is Not Free

Spilling eases memory pressure at the expense of higher I/O, latency, and disk usage. Bound temporary storage space, verify directory permissions, enforce quotas, and clean up after failures.

### 9.5. State Requires TTLs and Cleanup

In stream processing or rule engines, state can grow with key count and time. Define TTLs, watermark cleanup, maximum keys, or maximum state bytes where appropriate. TTLs can drop older state; expiration semantics must be documented.

## 10. CPU Budgets and Work Limits

CPU budgets may be expressed as CPU time, instruction counts, operation counts, or container quotas. Not every runtime offers accurate per-request CPU accounting.

Measures:

- Bound concurrency and worker pools.
- Limit how many operators/tasks can be created.
- Restrict UDFs or arbitrary code.
- Enforce deadlines and cancellation.
- Use cost estimates/admission control.
- Use cgroups/container quotas or equivalent isolation.

Container CPU quotas protect the node, yet they do not guarantee fairness among tenants sharing a container. Tenant/request-level scheduling or quotas are needed.

## 11. Bounding Intermediate Data and Outputs

A query can take small inputs yet generate massive outputs or intermediate results.

Cartesian product example:

```sql
SELECT *
FROM customers c
CROSS JOIN products p;
```

With 100,000 customers and 50,000 products, the theoretical result has 5 billion row pairs. The syntax is valid yet can exhaust memory, network, disk, or time.

Consider bounding:

- Max intermediate rows/bytes.
- Max output rows/bytes.
- Max group cardinality or distinct keys.
- Max join expansion factor where estimable.
- Max array/map/list elements.
- Max record size.
- Max shuffle/spill bytes.

### 11.1. Do Not Rely on LIMIT as the Sole Defense

`LIMIT 100` bounds final output, yet the engine may still scan, join, or sort vast datasets before returning 100 rows. Only certain plans can safely push limits down to sources.

Enforce limits at operators and intermediate data stages, not just on final output.

### 11.2. Partial Results Must Be Labeled

If the engine stops due to budget and returns partial results, the caller must know the result is incomplete. Never return a truncated set of rows marked as successful as though it were complete.

Contracts should distinguish `SUCCESS`, `PARTIAL`, `CANCELLED`, `TIMED_OUT`, and `FAILED`.

## 12. Admission Control and Cost-Based Guards

Admission control decides whether to accept new work into the system based on resources and policies.

A simple decision flow:

```mermaid
flowchart TD
    A[Receive specification] --> B[Static validation]
    B --> C[Estimate cost]
    C --> D{Within policy and capacity?}
    D -->|No| E[Reject or queue with reason]
    D -->|Yes| F[Reserve budget]
    F --> G[Execute under runtime limits]
    G --> H[Release budget and report usage]
```

Cost estimates can use:

- AST node count and depth.
- Relations, joins, and plan candidates.
- Row/byte statistics.
- Expected state size.
- Historical CPU/memory profiles of similar workloads.
- Connector capabilities and limits.

Estimates are never exact. Combine admission control with hard runtime quotas and adjust concurrency based on observed usage.

### 12.1. Reject or Queue?

If resources are temporarily busy, the system may queue work with bounded queue depth and wait deadlines. If a specification breaches hard limits or policies, reject early rather than queueing it.

Queues also consume memory and can add tail latency. Bound request counts, total queued bytes, and wait times.

### 12.2. Inter-Tenant Fairness

One tenant must not monopolize workers with a burst of expensive queries. Use:

- Concurrent job quotas.
- Per-tenant CPU/memory budgets.
- Weighted fair scheduling.
- Dedicated queues or priority classes.
- Time-window rate limits.
- Per-tenant state/output quotas.

Limits must be enforced server-side; never trust client-submitted quota values.

## 13. Limits for UDFs, Plugins, and Extensions

UDFs or plugins expand DSL capabilities, but they also expand the risk surface.

When arbitrary code is allowed:

- Run inside an appropriate process/container sandbox.
- Bound CPU, memory, and file/network access.
- Bound per-call duration and call counts.
- Define required capabilities.
- Control plugin versions and origins.
- Restrict unnecessary native libraries or reflection.
- Terminate hung plugins via isolation mechanisms.

### 13.1. Pure Functions Are Not Automatically Cheap

A pure UDF can still run high-complexity algorithms. Purity informs optimizer semantics, not resource bounds. Enforce separate time, memory, and input-size budgets.

### 13.2. Regexes and High-Complexity Expressions

Some regex engines suffer catastrophic backtracking on certain patterns and inputs. If a DSL permits user-supplied regexes:

- Choose engines with safe bounds or linear-time characteristics.
- Cap pattern length and input length.
- Enforce timeouts or operation budgets if supported by the library.
- Avoid running untrusted regexes on shared uninterruptible threads.
- Consider safe regex subsets or RE2-style engines when appropriate.

Never assume a short pattern length guarantees linear execution time.

## 14. Defining Semantics When Limits Are Exceeded

Limits help only if breach behavior is explicit and consistent.

Diagnostics should include:

- Stable error code.
- Resource and breached limit.
- Observed value if safe to disclose.
- Relevant phase/operator.
- Request/job/tenant reference.
- Action taken: reject, cancel, spill, queue, or truncate if permitted.
- Remediation guidance or ways to reduce workload.

Example:

```text
error[RESOURCE-DEPTH-001]: Specification exceeds nesting limit.
  resource: parser nesting depth
  configured limit: 256
  observed depth: 257
  location: rules.dsl:84:19
  action: request rejected before planning
  help: reduce nesting depth or extract sub-expressions into named declarations.
```

### 14.1. Never Silently Truncate Specifications

If an AST is truncated at node 10,000 and the engine still executes the remainder, results can diverge from user intent. Unless the language explicitly defines truncation semantics, breaching hard limits must raise an explicit error.

### 14.2. Never Turn Timeouts into Valid Outcomes

If a solver stops before proving optimality or feasibility, return `UNKNOWN`, `FEASIBLE_NOT_PROVEN_OPTIMAL`, or the solver's equivalent status. Never present unproven solutions as globally optimal.

### 14.3. Distinguishing Hard Limits and Soft Budgets

- **Hard limit:** breaching requires rejection or termination to protect the system.
- **Soft budget:** warning or target threshold; the engine may continue if policy and capacity allow.
- **Admission estimate:** pre-run estimate; does not replace hard runtime limits.

## 15. Configuring Safe Limits

An illustrative configuration:

```yaml
specification_limits:
  max_input_bytes: 1048576
  max_tokens: 200000
  max_ast_nodes: 100000
  max_nesting_depth: 256
  max_expansion_nodes: 150000

planning_limits:
  timeout_ms: 5000
  max_plan_candidates: 10000

execution_limits:
  timeout_ms: 60000
  max_memory_bytes: 2147483648
  max_output_rows: 1000000
  max_intermediate_bytes: 4294967296
```

These are illustrative values. Real thresholds must come from benchmarks, available hardware, and workload types. Never copy these numbers into production without evaluation.

### 15.1. Defaults, Maximums, and Tenant Overrides

A sound design separates:

- System defaults.
- Administrator-imposed maximums.
- Tenant-granted quotas.
- Request-level options within permitted bounds.

Clients must never raise hard limits themselves. Allowing requests to pick a lower timeout can be safe; allowing higher timeouts requires policy control.

### 15.2. Versioning Limit Policies

Changing limits can cause previously accepted specifications to be rejected. Version policies, record effective configurations in job metadata, and communicate compatibility-impacting changes.

### 15.3. Avoid Inconsistent Limit Configurations

If `max_expansion_nodes` vastly exceeds `max_ast_nodes` without a post-expansion total cap, the engine can still build massive structures. Verify relationships among thresholds and overall budgets.

## 16. Observability for Resource Usage

You cannot tune limits well without seeing what workloads actually consume.

Useful metrics:

| Category | Metrics |
| --- | --- |
| Input | Request bytes, token count, parse duration, AST node count/depth |
| Expansion | Include count, expansion nodes, expanded bytes, cycle count |
| Analysis | Analysis duration, symbol count, type-check nodes |
| Planning | Planning duration, candidate count, plan nodes, optimizer timeouts |
| Solver | Search nodes, iterations, solve duration, result status |
| Execution | CPU time, wall time, rows/bytes scanned, output bytes |
| Memory | Peak heap/RSS, operator memory, state bytes, spill bytes |
| Scheduling | Queue depth, queue wait, concurrency, rejected admissions |
| Tenant | Usage/quota, throttled jobs, budget exhaustion |

### 16.1. Monitor Near the Threshold

Do not count only hard-limit breaches. Inspect usage distributions against limits—such as p50/p95/p99 of AST depth, planning time, and peak memory. When most workloads sit near a threshold, tune or optimize before users hit failures.

### 16.2. Contextual Logs Without Data Exposure

Log request ID, appropriate tenant ID, phase, resource type, configured limit, and measured usage. Avoid logging full source or payloads if they may contain secrets or sensitive data.

### 16.3. Trend-Based Alerts

Alerts should track rates of budget exhaustion, queue growth, memory pressure, spill rates, or throttled tenant counts. Alerting on a single request hitting a limit creates noise when limits are working as intended.

## 17. Testing Limits and DoS Resilience

Limits must be tested at their boundaries, not only on happy paths.

### 17.1. Boundary Tests

For each limit `L`, verify:

- `L - 1` is accepted when other conditions are valid.
- `L` obeys documented inclusive/exclusive semantics.
- `L + 1` is rejected or handled per policy.
- Diagnostics identify the exact resource and location.
- Resources are freed after rejection.

### 17.2. Depth and Size Tests

- Nesting deeper than the parser limit.
- Flat ASTs with many nodes at shallow depth.
- Very long identifiers/string literals.
- Numerous includes and macro expansions.
- Cyclic dependency graphs.
- Compressed archives with huge expanded sizes.

### 17.3. Time-Budget Tests

- Parsers/optimizers/solvers exceeding deadlines.
- Unresponsive connectors.
- Long-running UDFs.
- Cancellation while operators are active.
- Client disconnect requiring the server to halt jobs.
- Cleanup after timeout itself being time-bounded.

### 17.4. Memory Tests

- Large ASTs/plans.
- High-cardinality joins or aggregations.
- State with large key counts.
- Spilling exceeding disk quotas.
- Concurrent queries competing for memory.
- Terminated workers releasing resources cleanly.

### 17.5. Fuzzing and Adversarial Inputs

Fuzz parsers, type checkers, and serializers with random or targeted inputs. Check for crashes, stack overflows, hangs, unbounded memory growth, and uncontrolled diagnostics.

Run fuzzing inside isolated environments with timeouts and memory limits so tests themselves do not disrupt shared systems.

### 17.6. Multi-Tenant Isolation Tests

Generate heavy resource-consuming workloads from one tenant and verify other tenants still complete work within defined SLOs/quotas. Test fairness, cancellation, queue isolation, and quota accounting.

## 18. Common Mistakes

| Mistake | Risk | Improvement |
| --- | --- | --- |
| Capping only input file size | Expansion or runtime can still explode | Bound each phase and total budgets. |
| Capping only depth | Wide ASTs still grow huge | Cap node count, tokens, and bytes too. |
| Single global timeout only | Hard to tell which phase stalled or cancel cleanly | Per-stage budgets and deadline propagation. |
| Capping only JVM heap | Native/off-heap/container memory still exhausts | Monitor RSS and bound processes/containers. |
| Relying on thread interrupts | UDFs or native calls may not stop | Sandboxes and dependency timeouts. |
| Relying solely on `LIMIT` | Intermediate joins/sorts still grow massive | Cap operators, intermediate bytes, and scan budgets. |
| Retrying on quota exhaustion | Amplifies load and causes retry storms | Distinguish capacity, transient, and hard policy errors. |
| Returning partial results as success | Callers act on incomplete data | Tag `PARTIAL`/`TIMED_OUT` status explicitly. |
| Trusting client-supplied quotas | Users raise their own limits | Enforce policies server-side. |
| Testing limits only in unit tests | Misses multi-tenant contention | Run load and isolation tests. |

## 19. Process for Designing Resource Limits

When deploying a DSL or engine receiving untrusted specifications, follow these steps:

1. **Build a threat model:** identify who submits specifications, with what permissions, and which shared resources could be impacted.
2. **Enumerate stages:** ingress, parse, expand, analysis, planning, solve, execute, output, and state.
3. **Select units:** bytes, tokens, nodes, depth, CPU time, wall time, memory, rows, or concurrency.
4. **Set hard limits:** protect stacks, heap/RSS, workers, disk, and dependencies.
5. **Set soft budgets:** warnings and admission thresholds prior to hitting hard limits.
6. **Propagate deadlines:** ensure child stages and connectors receive remaining budgets.
7. **Implement cancellation:** halt tasks, close resources, and clarify partial side effects.
8. **Isolate tenants/plugins:** quotas, schedulers, sandboxes, and capability permissions.
9. **Define failure semantics:** reject, queue, cancel, spill, or labeled partial results.
10. **Instrument usage:** record measured usage, limits, phases, and correlation IDs.
11. **Test boundaries/adversarial inputs:** depth, size, timeouts, memory, expansion, and multi-tenancy.
12. **Tune with data:** inspect usage distributions and update versioned policies.

## 20. Connection to Declarative Programming

Declarative programming lets authors describe desired outcomes, rules, or states while the engine takes responsibility for finding how to execute them. This separation means specifications can be terse even when execution costs are high.

A secure engine must guard the entire lifecycle:

- Specifications cannot overflow parser stacks or build infinite ASTs.
- Expansions and dependency graphs must have total caps.
- Analysis, optimizers, and solvers must have time/work budgets.
- Runtime must enforce deadlines, CPU/memory budgets, and cancellation.
- Intermediate data, outputs, and state must have quotas.
- Tenants and plugins cannot claim shared resources beyond policy.
- When limits are breached, the system must report clear statuses and never pretend incomplete results succeeded.

Resource limits do not strip away declarativeness. They define the domain the engine commits to handling and keep the system available under large specifications, skewed data, or deliberate overload inputs.

## Conclusion

Bound depth and size across both source and post-expansion structures; set distinct deadlines for parsing, planning, solving, and execution; manage memory/CPU per request, worker, and tenant; cap intermediate results, outputs, and state; and implement genuine cancellation and cleanup.

Static validation and cost estimates reject blatantly out-of-policy work early, but they do not replace runtime enforcement. Diagnostics must identify resources, limits, phases, and actions; timeout, partial, unknown, and unsatisfiable statuses must stay distinct. When limits are instrumented, boundary-tested, and fairly applied across tenants, an engine can accept untrusted specifications while safeguarding availability and correctness.
