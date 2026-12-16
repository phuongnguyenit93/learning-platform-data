# Resource Limits and Error Handling at Every Stage

A DSL can describe a query, rule, workflow, or desired state. Yet a syntactically valid and well-typed expression can still consume excessive CPU, memory, database connections, or time. A query might scan millions of rows; a deeply nested expression can overflow the stack; a regex can run extraordinarily slowly; a function extension can call external services repeatedly; or many valid concurrent requests can exhaust system-wide resources.

Therefore, resource limits and error handling must be designed across the entire DSL pipeline. Each stage must know which limits apply, which errors are recoverable, which require halting immediately, and what information to return to users. Putting a timeout only on execution is insufficient: lexers, parsers, type checkers, and optimizers can also be abused by intentionally or accidentally oversized inputs.

A safe implementation treats each compile/execute cycle as a unit of work with an explicit budget, deadline, cancellation signal, and error model. Stages consume budget in a controlled manner; when limits are exceeded, the engine stops work cleanly, releases resources, and returns actionable diagnostics. Conditions dependent on runtime data must still be validated at the backend or inside appropriate transactions.

## 1. Threat Model: Where Can a DSL Consume Resources?

DSL inputs can arrive from developers, configuration files, tenants, end users, or other services. Even when the grammar forbids arbitrary code execution, an expression can still be costly:

- Very long sources or millions of tokens.
- Unusually large string literals, numeric literals, or identifiers.
- Deeply nested parentheses forcing excessive parser recursion.
- ASTs with massive node counts or wide fan-out.
- Name resolution scanning thousands of symbols or imports.
- Type inference generating too many constraints or overload candidates.
- Regexes exhibiting exponential backtracking.
- Optimizers exploring too many join orders.
- Queries lacking selective predicates scanning too many rows.
- Function extensions invoking network or filesystem I/O.
- Concurrent requests exhausting connection pools or worker threads.
- Huge results forcing the application to buffer everything on the heap.

Limits must operate both per expression and system-wide. A single request may fit within individual bounds while thousands of concurrent requests still overwhelm capacity.

## 2. Resource Budgets Are the Contract of a Processing Run

A budget defines the maximum resources a unit of work may consume. Depending on the DSL and environment, budgets can cover:

| Resource group | Example limits |
|---|---|
| Source | Byte count, character count, encoding |
| Lexer | Token count, token length, comment/string depth |
| Parser | Nesting depth, production count, parse duration |
| AST | Node count, depth, children per node |
| Resolution | Symbol lookups, import count, scope depth |
| Type checking | Constraint count, overload candidates, inference rounds |
| Planning | Rewrite count, plan node count, join candidates |
| Execution | CPU time, wall-clock deadline, step count |
| Memory | Heap estimate, buffers, working set |
| Database | Statement timeout, row limit, fetch size |
| Network | Call count, bytes, timeouts, rate |
| Output | Row count, byte count, per-record size |
| Concurrency | Concurrent jobs per tenant and globally |

Not every DSL needs every limit. However, every chosen limit must have a clear unit, scope of enforcement, measurement mechanism, and overflow behavior.

## 3. Distinguishing Per-Expression, Per-Request, Per-Tenant, and Global Budgets

A system should enforce quotas at multiple tiers:

- **Per-expression:** caps a single expression, such as AST node count or nesting depth.
- **Per-request:** total time and resources for a single compile/execute call.
- **Per-tenant:** total jobs, queries, or output volume a tenant may consume within a window.
- **Global:** system-wide caps on connections, workers, memory pools, and throughput.

For example, one request may use at most 2 seconds of CPU and 5 seconds wall-clock time. One tenant may run at most 10 concurrent queries. The entire system has 100 execution slots and a finite connection pool.

With only per-request limits, one tenant can flood valid requests and monopolize all workers. With only global limits, one noisy tenant can starve others. Multi-tier quotas, admission control, and scheduling are required.

## 4. Propagating Budgets Across Stages

Do not let each component invent its own timeout unaware of the overall deadline. A `CompileContext` or `ExecutionContext` can carry:

- Absolute deadline on a monotonic clock.
- Cancellation token.
- Counters for tokens, AST nodes, rewrites, or function calls.
- Memory/output caps.
- Tenant identity and quota policy.
- Trace/correlation ID.
- Permitted capabilities.

Illustrative pseudocode:

~~~java
record WorkBudget(
    long deadlineNanos,
    long maxAstNodes,
    long maxFunctionCalls,
    long maxResultRows,
    long maxResultBytes
) {}

record WorkContext(
    WorkBudget budget,
    CancellationToken cancellation,
    TenantId tenantId,
    TraceId traceId
) {}
~~~

This is an illustrative model. `deadlineNanos` is an absolute monotonic-clock instant, such as `System.nanoTime()` plus the allowed duration—never a wall-clock calendar timestamp. This prevents system clock adjustments from shifting remaining time unpredictably. Counters must check for overflow and update safely across concurrent workers.

## 5. Deadlines Differ from Per-Step Timeouts

If every stage has a 5-second timeout, an 8-stage pipeline could run for nearly 40 seconds. An overall deadline caps the entire piece of work:

~~~text
Request accepted at T0
Deadline = T0 + 5 seconds

Lexer       uses remaining budget
Parser      uses remaining budget
Type check  uses remaining budget
Planner     uses remaining budget
Executor    uses remaining budget

Any stage after deadline -> stop
~~~

Each stage computes remaining time before starting or continuing. Individual database or HTTP client timeouts must never exceed the request's remaining deadline.

A timeout limits how long a step may wait or run; a deadline is the absolute cutoff by which all work must stop. Propagate deadlines end-to-end so downstream services do not start fresh timeout windows.

## 6. Cancellation Must Be Propagated and Checked Cooperatively

An HTTP-layer timeout does not automatically halt an active parser, query, or function. Cancellation must propagate down to components:

- Lexer/parser check cancellation every batch of tokens or nodes.
- Type checker and optimizer check between loop iterations.
- Executor halts processing loops when the token is cancelled.
- Database statements are cancelled or timed out at the driver/server.
- HTTP clients abort in-flight requests when supported.
- Stream publishers/subscribers propagate cancellation per framework semantics.
- Resources like cursors, files, locks, and buffers close in `finally` or resource scopes.

Pseudocode:

~~~java
for (AstNode node : nodes) {
    context.cancellation().throwIfCancelled();
    budget.consumeAstNode();
    analyze(node);
}
~~~

Cooperative cancellation works only when code polls the signal or downstream APIs support cancellation. A function extension stuck in an infinite loop without polling cancellation can continue burning CPU. Extensions must therefore obey contracts and have appropriate execution safeguards.

## 7. Limits at Source Ingestion

Before parsing, check:

- Source size in bytes and characters.
- Accepted character encoding.
- Line count or max line length if tooling requires it.
- Control characters and Unicode normalization policy.
- Comment, string literal, and numeric literal sizes.
- Number of expressions in a single request.

Do not decode a massive payload into a `String` before checking size. At the HTTP boundary, enforce body-size caps before materializing payloads. For configuration files, limit file size and total imported file count.

If source exceeds thresholds, return `SourceTooLarge` or `RequestBodyTooLarge`. Never truncate source and continue parsing, as the remaining fragment can alter expression meaning.

## 8. The Lexer Needs Token and Scanning Cost Limits

Lexers typically scan linearly with input length, yet can still encounter pathological tokens:

- Megabyte-long identifiers.
- Unterminated string literals.
- Numeric literals with excessive digits.
- Deeply nested comments if the grammar allows nested comments.
- Invalid escape sequences.
- Malformed or unsupported Unicode sequences.

Enforce `maxTokenLength`, `maxTokenCount`, and comment/string depth limits. The lexer must guarantee progress: every loop iteration consumes at least one character or returns an error; never let the lexer/parser spin at the same offset.

Diagnostics should include source spans and error codes like `LEX-STRING-UNTERMINATED` or `LEX-TOKEN-TOO-LONG`. Return a concise input-limit error without dumping massive payloads into logs.

## 9. Avoiding Unbounded Regex Complexity

If the DSL permits regex literals or a `matches` function, watch for catastrophic backtracking. Specially crafted patterns and inputs can cause matching time to explode exponentially.

Options:

- Use a regex engine with time bounds or linear-time matching guarantees.
- Limit pattern length and input length.
- Restrict dangerous constructs if unneeded.
- Use globs or simpler pattern languages when business needs allow.
- Execute regexes in workers with timeouts/cancellation.

Never assume all regexes run in linear time. A well-typed `String × Regex -> Boolean` expression can still be an expensive request.

## 10. The Parser Needs Depth and Node Limits

Recursive grammars can create deep call stacks on inputs like:

~~~text
((((((((((((total > 100))))))))))))
~~~

With extreme depth, a recursive descent parser can throw `StackOverflowError`. Enforce `maxNestingDepth` and `maxProductionCount`. Where possible, use iterative parsing or an explicit stack for easily nested constructs.

Beyond depth, bound total node counts and list widths:

- Operands in `AND`/`OR` chains.
- Function arguments.
- Collection literal elements.
- `match`/`case` branches.
- Imports or declarations.

When a limit is exceeded, halt parsing cleanly and return `ParseLimitExceeded`. Do not forward a partial AST to the executor.

## 11. Error Recovery Must Never Turn Broken ASTs Executable

IDEs or editors may need the parser to recover from errors to report multiple diagnostics. For instance, the parser might skip tokens up to the next semicolon or keyword and resume parsing.

However, a recovered AST must be flagged `incomplete`/`containsErrors`. It can power autocomplete or syntax highlighting, yet must never be executed.

Separate:

- **Editor parse mode:** prioritizes recovery and diagnostics, allowing partial ASTs.
- **Execution compile mode:** requires a complete AST free of syntax errors.

Do not share an ambiguous `success` flag across both modes. The execution gate must explicitly verify completeness.

## 12. Limits on AST and Macro Expansion

An AST can grow dramatically larger than source text when macros, desugaring, or expansions apply. A short macro can expand into thousands of nodes; nested macros can cause explosive growth.

Limit:

- Total nodes after expansion.
- Macro expansion depth.
- Invocation count per macro.
- Total size of generated source/AST.
- Expansion duration.
- Rewrites creating new nodes.

If macros can invoke themselves recursively, detect cycles or bound expansion depth. Source maps must preserve generated node provenance so diagnostics point back to macro call sites or definitions.

## 13. Name Resolution and Type Checking Also Consume Budget

Large symbol tables or cyclic import graphs can make resolution expensive. Type inference can generate huge constraint sets; overload resolution can evaluate too many candidates.

Appropriate limits:

- Symbols and imports traversed.
- Scope chain depth.
- Overload candidate counts.
- Type constraints and solver iterations.
- Conversion attempt counts.
- Maximum duration per expression or compilation unit.

If type inference fails to converge within budget, return `TypeInferenceBudgetExceeded` or `AmbiguousType` instead of letting compilation hang. Never pick the first overload merely to beat a timeout; outcomes must remain semantically deterministic.

Caching name-resolution or type results speeds things up, provided cache keys include schema versions, registry versions, and relevant contexts. Never share caches across tenants if symbol visibility or policies differ.

## 14. Semantic Validation Needs Limits on Both Data and Checks

Semantic validation may check:

- Range, cardinality, and cross-field constraints.
- Field/function permissions.
- Backend capabilities.
- Schema references and imports.
- Query clause placement.
- Resource budgets and policies.

A validator can become slow if it queries external metadata, reads huge schemas, or performs network lookups. Separate pure local validation from I/O-bound validation. I/O validation needs deadlines, controlled caches, and dedicated dependency errors.

Do not query the database for every field reference just to check names. Use preloaded, versioned schemas/metamodels whenever possible.

## 15. The Optimizer Needs Rewrite and Search-Space Limits

The optimizer can apply predicate pushdown, constant folding, join reordering, or rule normalization. Some plan-search algorithms scale super-linearly with table or node count.

Limits should cover:

- Max optimizer passes.
- Max rewrite count.
- Max plan nodes.
- Max join-order candidates.
- Max planning time.
- Max memo groups or alternative plans in memo-based optimizers.
- Max expression depth.

If the optimizer does not reach a fixed point within budget, the engine can stop at the latest valid plan if the contract permits. If no safe plan exists yet, return `PlanningBudgetExceeded`. Never execute an incomplete plan simply because time ran out.

## 16. Join Enumeration Costs Can Escalate Rapidly

With many tables, the number of join orderings grows combinatorially. A cost-based optimizer may evaluate many candidates against statistics.

Safeguards:

- Cap the number of relations joined in a query.
- Use heuristics or bounded dynamic programming.
- Halt search when planning budget runs out.
- Retain an already-known valid fallback plan.
- Use versioned statistics with freshness tracking.
- Warn when statistics are missing or stale.

Planner caps do not replace database query timeouts. A plan may compile quickly yet run slowly; conversely, a simple query can stall the planner if input expressions are complex.

## 17. Execution Budgets Must Govern Multiple Resource Types

When running queries or evaluators, track:

- CPU time and wall-clock time.
- Heap, direct memory, and buffers.
- Rows read, processed, and returned.
- Input/output byte counts.
- Database round trips.
- Remote function calls.
- Tasks/threads or parallel workers.
- Retry attempts.

Do not limit only returned row counts. A query might scan millions of rows only to return 10 rows after sorting; an output row cap alone does not curb scan/sort cost. Combine query timeouts, execution-plan policies, database resource governance, and row/output limits.

## 18. Databases Need Server-Side Limits

Client-side timeouts stop only the application from waiting; database statements may continue executing if the driver sends no cancellation or the server lacks support.

Combine:

- Statement/query timeouts at the driver or ORM.
- Server-side timeouts/resource groups where available.
- Fetch sizes and streaming cursors.
- Max rows/bytes returned.
- Connection pool caps and acquisition timeouts.
- Transaction timeouts and lock timeouts.
- Cancellation propagation when requests abort.

On query timeout, close `ResultSet`, `Statement`, and `Connection` cleanly per lifecycle rules. If a transaction is active, roll back or clean up via the transaction manager. Avoid holding open database connections while serializing massive results if streaming in batches is feasible.

## 19. Output Limits and Backpressure

A DSL can yield results larger than consumers can absorb. Strategies:

- Row and byte limits.
- Pagination or cursor pagination.
- Batched streaming.
- Backpressure in reactive pipelines.
- Per-record size limits.
- Caps on how long consumers can keep streams open.

If output is truncated due to a limit, responses must explicitly flag `truncated`/`partial`. Never return a clipped list as if it were the complete result.

In streaming, slow consumers cause buffers to swell. Propagate backpressure upstream or use bounded buffers with clear overflow policies. Unbounded queues invite memory exhaustion.

## 20. Concurrency and Admission Control

A system can enforce sound per-request budgets yet still collapse under high concurrency.

Admission control decides whether to accept new work based on capacity:

- Available execution slots.
- Tenant quotas.
- Connection pool headroom.
- Queue depth.
- CPU/memory pressure.
- Backend health.

Under overload, reject with `TooManyRequests`/`ServiceBusy` and appropriate retry hints, or place work into bounded queues. Unbounded queues merely shift saturation from workers to memory.

Fair scheduling prevents a single tenant running heavy queries from starving workers. Enforce both per-tenant and global concurrency caps alongside maximum queue wait times.

## 21. Per-Stage Error Taxonomy

Errors should carry clear stages and categories:

| Stage | Error group | Examples |
|---|---|---|
| Input | Input invalid/too large | Invalid encoding, source exceeds byte limit |
| Lexer | Lexical | Unexpected token, unterminated string |
| Parser | Syntax | Missing operand, unbalanced parentheses |
| Resolution | Name/scope | Non-existent field, out-of-scope variable |
| Type checker | Type/overload | `Money` plus `Date`, ambiguous overload |
| Semantic | Constraint/policy | Inverted range, forbidden field |
| Planner | Capability/planning | Backend lacks operator, rewrite budget exhausted |
| Executor | Runtime/budget | Timeout, row limit, cancellation |
| Backend | Dependency | Database unavailable, network reset |
| Output | Serialization/size | Oversized record, output byte limit |

Every error should distinguish user input mistakes, policy denials, budget limits, internal faults, and external dependency failures. This classification drives HTTP status codes, retry policies, log levels, and user presentation.

## 22. Error Objects Should Have a Stable Structure

A diagnostic may include:

- Stable code, such as `DSL-PARSE-004` or `DSL-EXEC-TIMEOUT`.
- Stage where the error occurred.
- Severity.
- Source span if tied to an expression.
- Resource limit and consumption metrics if relevant.
- Retryable vs. permanent flag.
- Correlation/trace ID.
- User-safe message.

JSON example:

~~~json
{
  "code": "DSL-PLAN-BUDGET",
  "stage": "planning",
  "message": "Expression exceeded planning budget",
  "retryable": false,
  "traceId": "trc-7f21",
  "details": {
    "limit": "maxJoinCandidates",
    "maximum": 5000
  }
}
~~~

Never return stack traces, internal SQL, sensitive table names, connection strings, or raw secrets. User-facing messages can stay concise, while internal logs retain redacted details.

## 23. Fail-Fast, Error Accumulation, and Diagnostic Limits

Fail-fast fits when:

- Source is oversized or encoding is invalid.
- The lexer cannot make safe progress.
- Parser structure breaks severely.
- Compile budget is exhausted.
- One error renders subsequent stages untrustworthy.

Error accumulation fits when multiple independent errors can be detected together, such as several mismatched field types in a configuration expression.

However, diagnostic counts also need caps. Pathological inputs can trigger thousands of identical errors. Set `maxDiagnostics` and append a summary like `"120 additional errors omitted"`. Never let error reporting become a memory-exhaustion vector.

When a node gets typed as `Error`, parent nodes should suppress cascading noise. Continue checking only independent branches that can be analyzed safely.

## 24. Retry Only Recoverable Errors

Not every failure should be retried:

| Error kind | Retry? | Reason |
|---|---|---|
| Syntax/type/semantic error | No | Same source remains invalid |
| Permission denied | No | Permissions or inputs must change |
| Resource budget exceeded | Usually no | Immediate retries worsen overload |
| User cancellation | No | Caller requested termination |
| Database/network transient | Maybe | Failure may be temporary |
| Rate limit | Per retry hint | Must honor backoff interval |
| Conflict/serialization failure | Conditionally | Entire transaction must retry per policy |
| Unknown backend outcome | Needs idempotency | Side effect may have occurred |

Retries require exponential backoff, jitter, max attempts, and an overall deadline. Never retry infinitely or reset the deadline on each attempt.

## 25. Idempotency and Side Effects During Retries

If the DSL permits function extensions with side effects, retries can execute the same action multiple times. For instance, a `reserveInventory` function calls an external service; the first request succeeds, yet the response times out. Retrying without an idempotency key creates two reservations.

Guidelines:

- Predicates and expressions used in planning should be pure.
- Side effects belong in execution actions with explicit lifecycles.
- Attach stable idempotency keys to logical operations.
- Persist state to deduplicate.
- Use outboxes when coupling database commits with event publishing.
- Never auto-retry operations with indeterminate outcomes without idempotency or reconciliation mechanisms.

A timeout does not prove an operation failed. The caller knows only that no response arrived before the deadline.

## 26. Partial Results Require Explicit Semantics

A query may emit partial rows and then time out or get cancelled. The system must pick a contract:

- **All-or-nothing:** return nothing unless completed.
- **Partial allowed:** return completed items alongside a `partial` flag, cursor, or continuation token.
- **Streaming:** consumers receive chunks followed by a terminal `complete`/`error`/`cancel` signal.

Never pass off partial results as complete without flagging them. If consumers make business decisions from partial results, corrupt behavior can follow.

For data-mutating transactions, partial commits are typically avoided via transactions or explicit state machines. For read-only queries, partial streaming can be acceptable when clients know results are incomplete.

## 27. Distinguishing Compile-Time Errors from Execution-Time Errors

Compile-time errors:

- Invalid syntax.
- Unknown field/function.
- Type mismatch.
- Invalid literal constraint.
- Missing backend capability.

Execution-time errors:

- Runtime parameter out of range.
- Database timeout or unavailability.
- Resource-level permission denied.
- Data conflict or serialization failure.
- Result/output limit hit.
- Cancellation.

Successful compilation does not guarantee successful execution. Data and environment state can change afterward. Conversely, execution failures should not erase prior compile diagnostics.

When compiled plans are cached, verify schema, extension registry, backend capability, and policy versions before reuse.

## 28. Error Boundaries Between Layers

Each layer should translate internal errors into an error model suited to its caller:

~~~text
HTTP / API boundary
       |
       v
DSL service
       |
       v
Compiler / Planner
       |
       v
Execution engine
       |
       v
Database / connector / extension
~~~

- Parser returns source diagnostics.
- Type checker returns type/name/constraint diagnostics.
- Planner returns unsupported-feature or planning-budget errors.
- Executor returns timeouts, cancellations, and execution errors.
- Connectors classify backend faults, retryability, and unknown outcomes.
- API boundaries map error codes to response statuses and public messages.

Never leak raw JDBC, HTTP client, or plugin exceptions straight out to the API. Yet avoid catching every exception and collapsing it into one opaque generic error that hides operational details.

## 29. Cleanup and Rollback on Failure

When a stage fails or is cancelled, identify every opened resource:

- Parser buffers or temporary files.
- Database connections, statements, and cursors.
- File handles or sockets.
- Executor tasks and worker leases.
- Memory buffers and stream subscriptions.
- Locks, transactions, or temporary tables.

Use `try-with-resources`, `finally`, structured concurrency, or appropriate lifecycle hooks. Write transactions must roll back per policy. External side effects outside the database do not roll back automatically; apply compensation, idempotency, or outboxes as the use case requires.

Cleanup must be idempotent/safe when invoked multiple times. A resource may remain uninitialized or already closed when cleanup runs.

## 30. Observability: Knowing Where Failures Occur and How Much Was Consumed

A trace for a DSL request should include spans or events for every stage:

~~~text
dsl.receive
  dsl.lex
  dsl.parse
  dsl.resolve
  dsl.typecheck
  dsl.validate
  dsl.plan
  dsl.execute
    database.query
  dsl.serialize
~~~

Useful metrics:

- Compile/execute counts by outcome and stage.
- Per-stage durations.
- Budget consumed and budget remaining.
- AST node counts, rewrites, and query row counts.
- Timeouts/cancellations.
- Queue depth and concurrency.
- Backend latency and connection wait times.
- Output sizes and partial-result counts.

Never put raw DSL, customer IDs, tenant IDs, or sensitive literals into high-cardinality metric labels. Use trace IDs and redacted logs to investigate individual requests.

## 31. Never Let Diagnostics Become an Information-Leak Channel

Returning different messages for "field does not exist" vs. "field exists but is forbidden" can leak internal schemas to unauthorized callers. Public policies may collapse both into "field unavailable in this context," while internal audit logs preserve the exact cause.

Similarly:

- Never return SQL queries containing sensitive data.
- Never return stack traces or classpaths.
- Never record access tokens, passwords, or secrets in diagnostics.
- Redact parameter values.
- Cap logged source character length.
- Expose only source spans and field names the caller is authorized to see.

The error model must support both internal debugging and external information protection.

## 32. Combined Example: Processing a Budgeted Query

Pseudocode:

~~~java
CompileResult compiled = compiler.compile(
    request.source(),
    schemaSnapshot,
    compileBudget
);

if (compiled.hasErrors()) {
    return apiErrors.from(compiled.diagnostics());
}

ExecutionPlan plan = planner.plan(
    compiled.typedAst(),
    backendCapabilities,
    planningBudget
);

ExecutionResult result = executor.execute(
    plan,
    request.parameters(),
    executionContext.withDeadline(requestDeadline)
);

return responseWriter.write(result, outputBudget);
~~~

This pseudocode illustrates stage boundaries. Each stage must return structured errors; the executor accepts only valid plans; the output writer distinguishes complete and partial results. The overall deadline flows down to the database and connectors instead of resetting at each layer.

## 33. Testing Resource Limits and Error Handling

A test suite should include:

| Group | Test cases |
|---|---|
| Source | Oversized payloads, invalid encodings, oversized literals |
| Lexer | Token count, token length, unterminated strings/comments |
| Parser | Deep nesting, AST node caps, syntax recovery |
| AST/macro | Expansion depth, generated node explosion |
| Resolution | Symbol counts, import cycles, scope depth |
| Type checker | Overload explosion, constraint budgets, inference timeouts |
| Semantic | Forbidden fields, invalid ranges, unsupported capabilities |
| Optimizer | Rewrite loops, join enumeration limits, plan node caps |
| Execution | Query timeouts, cancellation, row/byte limits |
| Concurrency | Tenant quotas, queue full, global saturation |
| Retry | Transient failures, deadlines, idempotency, unknown outcomes |
| Output | Partial results, serialization errors, oversized records |
| Cleanup | Connections/cursors/transactions released on failure |
| Security | Diagnostic redaction, zero raw SQL/secret leakage |

Fuzz testing is valuable for lexers/parsers and DSL grammars. Load tests verify quotas when multiple tenants submit concurrent requests. Chaos tests simulate database timeouts, network resets, and process restarts mid-side-effect.

## 34. Common Design Mistakes

- Putting timeouts only on the executor while neglecting the parser and optimizer.
- Setting per-stage timeouts without an overall deadline.
- Checking body size only after materializing a massive payload.
- Leaving token counts, nesting depth, or AST node counts unbounded.
- Allowing unbounded regexes and extensions.
- Using unbounded queues to absorb overload.
- Capping only returned row counts while leaving scans/planning unbounded.
- Failing to propagate cancellation to databases or remote clients.
- Retrying validation, permission, or budget-exceeded errors.
- Retrying side effects without idempotency.
- Returning partial results as if complete.
- Catching all exceptions and collapsing them into one generic error.
- Logging raw DSL, parameters, or secrets.
- Failing to clean up connections, cursors, and transactions on timeout.
- Caching plans without schema/policy/backend versions.

## 35. Production Checklist for a Bounded DSL

Before deploying a DSL to production, verify:

1. Are source size and encoding bounded prior to parsing?
2. Do the lexer/parser enforce token, nesting, node, and recovery limits?
3. Do macros, resolution, inference, and overloads have budgets?
4. Does the optimizer cap rewrites, join search, and planning time?
5. Does execution enforce an overall deadline, CPU, memory, query, and output budgets?
6. Do databases/servers enforce statement timeouts, row limits, and cancellation?
7. Do network/function extensions enforce timeouts, capabilities, and rate limits?
8. Does concurrency enforce admission control, tenant quotas, and fair scheduling?
9. Do error codes distinguish syntax, type, policy, budget, cancellation, and backend faults?
10. Do retry policies apply only to appropriate transient errors?
11. Do side effects use idempotency/deduplication or outboxes where required?
12. Are partial results flagged explicitly?
13. Are resource cleanup and transaction rollbacks verified?
14. Are diagnostics/logs redacted and size-limited?
15. Do metrics/traces track stage latencies, budgets, and failures?
16. Have fuzz, load, concurrency, and chaos tests covered edge cases?

Resource limits and error handling are part of a DSL's operational semantics. Every stage—from source ingestion, lexing, parsing, resolution, type checking, and planning through execution—requires appropriate budgets, cancellation, and error contracts. When limits are breached, the engine must halt cleanly, avoid fake results or unintended side effects, release resources, and return safe diagnostics. Combining request/tenant/global quotas, end-to-end deadlines, conditional retries, and per-stage observability keeps a DSL reliable even under huge expressions, failing backends, or heavy load.
