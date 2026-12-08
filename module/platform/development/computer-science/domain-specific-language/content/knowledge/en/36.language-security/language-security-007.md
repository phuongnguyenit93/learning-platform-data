# Resource Limits

A DSL (Domain-Specific Language) is often designed to describe configurations, queries, workflows, policies, or software build pipelines. DSL input may be written by developers, auto-generated, fetched from external repositories, or submitted by users via an API. Even when syntactically valid, a DSL program can still demand excessive CPU, memory, time, I/O, or external resources. Without usage limits, a single file can hang the parser, exhaust compiler memory, run an evaluator indefinitely, let a plugin saturate CPU, or cause a query to exhaust database connections.

In **DSL Security**, **resource limits** are constraints enforced to cap the resources a single DSL parse, compile, evaluation, or execution may consume. The goal is to keep the system stable, prevent denial of service, protect tenants sharing the platform, and ensure no single task can monopolize process or server capacity.

For example, an expression-processing DSL might apply these limits:

~~~text
resourcePolicy "untrusted-input" {
    maxSourceBytes = 1Mi
    maxTokens = 100000
    maxAstNodes = 80000
    maxNestingDepth = 128
    maxEvaluationSteps = 500000
    maxWallTime = 3s
    maxMemory = 128Mi
}
~~~

This syntax is illustrative. Real values must be chosen based on workload, runtime, concurrent users, and input trust level. No single set of limits fits every DSL.

Resource limits must be enforced across multiple layers: before parsing, inside the parser, during AST construction, in semantic analysis, when evaluating expressions, when running plugins, when generating output, and when calling backends. A limit documented only in specs or checked only after task completion will not protect the system.

## 1. What Are Resources?

Resources are the capacity a task consumes during processing. For a DSL, key resource types include:

| Resource | Examples | Risk without limits |
|---|---|---|
| CPU time | Parsing, type-checking, evaluating | One task saturates CPU for extended periods |
| Wall-clock time | Total processing duration | Requests hold workers and connections too long |
| Memory | Tokens, AST, symbol table, caches | Process runs out of memory |
| Input size | Source files, request payloads | Huge inputs inflate processing cost |
| Structural complexity | Depth, node count, reference count | Stack overflow or sharp processing spikes |
| Concurrency | Concurrent tasks | Thread pools or worker queues exhausted |
| I/O | Files, network, databases | Indefinite waits or heavy load on dependencies |
| Output size | Generated code, diagnostics, results | Disk, memory, or responses consumed |
| External quotas | API calls, cloud resources | Quota exhaustion or unexpected costs |
| Persistent storage | Caches, artifacts, logs | Disk full and service degradation |

Never measure just one resource type. A task may use little CPU while holding thousands of connections waiting on network I/O; a tiny source file can expand into a huge AST; a short query can trigger a database scan over billions of records.

### 1.1. CPU Time vs. Wall-Clock Time

CPU time measures actual CPU execution spent on the task. Wall-clock time measures elapsed time from start to finish, including waiting on I/O, locks, or the scheduler.

These two limits complement each other:

- CPU budgets prevent overly expensive computation.
- Wall-clock deadlines prevent requests from holding resources too long.

A compiler can burn CPU continuously solving complex expressions. A plugin can use almost no CPU while hanging indefinitely on a network wait. A CPU limit alone will not catch the second case.

### 1.2. Memory

Memory is used for source text, tokens, ASTs, symbol tables, type information, caches, intermediate representations, and outputs. A structure can allocate many small objects, creating garbage collector pressure or fragmentation even when source size is modest.

### 1.3. External Resources

A DSL may issue database queries, HTTP calls, package downloads, file accesses, or cloud resource creations. These operations consume quotas and capacity on other systems. Resource policies must cover external dependencies, not just local processes.

## 2. Why Do Resource Limits Belong in DSL Security?

A system can suffer denial of service without exploiting memory corruption or arbitrary code execution. Simply supplying input that forces excessive time or memory consumption is enough to deny service to other users.

Key security objectives:

- **Availability:** keep the service responsive under bad inputs or abnormal workloads.
- **Isolation:** prevent one tenant from impacting another tenant's resources.
- **Predictability:** ensure tasks have bounded cost and duration.
- **Cost control:** prevent unexpected API calls, compute usage, or cloud spending.
- **Containment:** when a task exceeds limits, terminate it without crashing the host process.
- **Fairness:** allocate workers, CPU, and quotas according to policy.

### 2.1. Denial of Service via DSL Input

An attacker can submit:

- Extremely large files.
- Very deeply nested structures.
- Expressions causing backtracking or combinatorial blowup.
- Numerous imports/includes creating huge dependency graphs.
- Repeatedly expanding macros.
- Queries returning massive datasets.
- Workflows spawning too many tasks or loops.

Each input may be valid per the grammar yet unreasonable in cost. Parsers and evaluators need limits independent of syntax checking.

### 2.2. Resource Exhaustion Is Not Only Malicious

Generator bugs, recursive macros, dependency cycles, cache misses, or misconfigurations can also exhaust resources. Resource limits protect against both bugs and unexpected workloads.

### 2.3. Shared Services and Multi-Tenancy

In a multi-tenant DSL service, one tenant must not be able to consume all CPU or memory in the worker pool. Enforce limits per request, per user, per tenant, and system-wide.

## 3. Threat Model and Trust Boundaries

Before choosing limits, determine who can submit DSLs and where tasks run.

Input sources can include:

- Source code in internal repositories.
- User-uploaded configuration files.
- Requests sent to public APIs.
- Third-party plugins or extensions.
- Modules fetched from registries.
- DSLs generated from forms or AI tools.
- Automatically processed events or messages.

Trust levels vary. Reviewed repository source can still contain bugs; user-submitted files must be treated as untrusted; third-party plugins require dedicated sandboxes.

### 3.1. Identifying Assets to Protect

Assets may include:

- CPU and memory of compiler services.
- Shared workers and queues.
- Database connection pools.
- Package registries and artifact stores.
- Cloud account quotas.
- Filesystems and disk.
- Network bandwidth.
- Secrets and other tenants' data.

### 3.2. Identifying Attacker Capabilities

An attacker can:

- Choose arbitrary DSL content.
- Send many parallel requests.
- Craft structurally pathological files.
- Reference any allowed symbols or functions in the DSL.
- Fetch external modules or plugins if policy allows.
- Replay requests to exploit retries or caches.

Never assume an attacker will send only one small file and run it once.

### 3.3. Enforcement Boundaries

Resource limits must be enforced at key boundaries:

1. API gateway receiving requests.
2. Queues accepting jobs.
3. Parser and compiler processes.
4. Evaluators or runtimes.
5. Plugin processes.
6. Backend query or build tools.
7. External services and cloud providers.

If the parser is bounded yet plugins run in-process with unbounded privileges, the whole system remains exposed.

## 4. Resource Budgets and Quotas

A **resource budget** is the resource allowance allocated to a single task or scope. A **quota** is the cap on aggregate usage over a time window or administrative scope.

Example:

~~~text
resourcePolicy "api-request" {
    cpuBudget = 2s
    wallClockDeadline = 5s
    memoryBudget = 128Mi
    maxSourceBytes = 512Ki
    maxOutputBytes = 2Mi
}

quota "tenant-standard" {
    concurrentJobs = 4
    jobsPerMinute = 30
    artifactStorage = 2Gi
    externalCallsPerJob = 50
}
~~~

### 4.1. Per-Operation Budgets

A parse, compile, or evaluate request receives its own budget. The budget should be created at request entry and passed through every stage so total cost never exceeds the limit.

### 4.2. Per-Tenant Quotas

Tenant quotas cap total consumption by a customer over a period. They prevent one tenant from starving shared resources.

### 4.3. Global Quotas

Global quotas protect the entire service—such as total running jobs or database connections. Even when every tenant stays within its own quota, aggregate load can exceed system capacity.

### 4.4. Burst and Sustained Rates

Rate limits can allow short bursts while capping long-term average throughput. Token bucket or leaky bucket models are common mechanisms for throttling requests.

### 4.5. Budgets Must Deduct Consistently

If the parser and evaluator each create separate budgets, total cost can exceed policy. One execution context should carry the shared deadline and budget; each stage consumes from the remaining allowance.

## 5. Input Size Limits

The first line of defense must trigger before the parser reads the entire source. Large inputs inflate memory, CPU, token counts, and outputs.

Size dimensions to consider:

- Request body bytes.
- Individual file bytes.
- Total bytes across all files in a project.
- Number of imported files.
- Uncompressed archive size.
- Length of a single token or literal.
- Runtime string and collection sizes.

### 5.1. Measure Bytes, Not Only Characters

UTF-8 can use multiple bytes per character. When capping network payloads or files, byte count is the more appropriate metric.

### 5.2. Cap Total Project Size

A project can contain many small files. Per-file caps alone will not prevent an enormous total project. Enforce both per-file limits and total workspace limits.

### 5.3. Archive Expansion

Small compressed files can decompress into huge payloads. When accepting ZIP or archive uploads, cap:

- Compressed archive size.
- Total uncompressed size.
- Entry count.
- Directory depth.
- Abnormal compression ratios.
- Invalid symlinks or path entries.

### 5.4. Cap Token and Literal Lengths

An extremely long identifier, string literal, numeric literal, or regex pattern can bog down the lexer or parser. Set dedicated limits suited to the grammar.

### 5.5. Reject Early

If a request exceeds `maxSourceBytes`, the API should reject it before reading or parsing the entire payload. Error responses must use stable codes and avoid echoing large contents.

## 6. Limits in the Lexer and Parser

The parser is typically the first stage converting source text into internal structures. Limits to enforce:

- Total token count.
- Maximum token length.
- Nested block depth.
- Unclosed delimiter count.
- Comment count.
- Error recovery count.
- Parse tree node count.
- Diagnostic count.

### 6.1. Nesting Depth Limits

Deeply nested source can overflow a recursive descent parser's call stack:

~~~text
(((((((((((( expression ))))))))))))
~~~

The parser should count nesting depth and reject when exceeded. If the parser uses recursion, the depth limit must stay safely below what triggers runtime stack overflow.

### 6.2. Iterative Parsing

For grammars permitting deep nesting, parsers can use explicit stacks instead of recursive calls. However, iterative parsing does not eliminate the need for depth limits; it simply manages stack memory better.

### 6.3. Token Counts

A file can contain millions of tiny tokens. Source byte limits alone do not predict token object counts, especially when token objects carry significant overhead.

### 6.4. Error Recovery

A parser may continue after errors to report multiple diagnostics. Yet malformed inputs en masse can cause parsers to emit hundreds of thousands of errors. Cap diagnostic counts and recovery attempts.

### 6.5. Parse Timeouts

Parsers should accept deadlines or cancellation tokens. If a parser library lacks direct cancellation support, run it inside a worker process that can be terminated when the deadline expires.

## 7. AST Size and Complexity Limits

An AST can be many times larger than source text because each node stores object headers, references, type metadata, and source locations.

Limits:

- Total AST node count.
- Children per node.
- AST depth.
- Declaration count.
- Attribute or block count.
- Reference count.
- Symbols per scope.
- Metadata and annotation sizes.

### 7.1. Fan-Out

A single node with hundreds of thousands of children can spike memory or slow down visitors. Cap element counts in lists, blocks, and argument lists.

### 7.2. AST Expansion

Macros, templates, or desugaring can drastically expand the AST after parsing. Enforce a separate budget for post-expansion ASTs rather than counting only initial source nodes.

### 7.3. Source Mapping

Source spans and origin metadata help diagnostics but consume memory if every node holds duplicated copies. Use shared source tables or compact representations.

### 7.4. Streaming and Lazy Representations

For large formats, streaming parsers or lazy nodes can reduce peak memory. Still, if semantic analysis needs the full symbol graph, total data and reference counts must remain bounded.

## 8. Limits in Semantic Analysis and Name Resolution

After parsing, compilers typically build symbol tables, resolve references, type-check, and analyze dependencies. These phases can be costly.

### 8.1. Declaration and Symbol Counts

Cap modules, declarations, functions, types, variables, and symbols per scope. A file can declare thousands of short names and bloat the symbol table.

### 8.2. Lookup Complexity

If name resolution performs linear scans over large lists, many references can yield near-$O(n^2)$ cost. Use appropriate maps or indexes and cap references.

### 8.3. Dependency Graphs

Graphs with many nodes and edges consume memory. Limit node counts, edge counts, components, and traversal depth.

### 8.4. Cycle Detection

Cycle detection typically runs in $O(V + E)$, yet huge graphs still consume resources. Use algorithms with predictable complexity and traversal budgets.

### 8.5. Type Inference

Some type systems can build large constraint graphs. Type inference must limit constraint count, rewrite steps, and solving time. If it does not converge within budget, emit a diagnostic rather than running endlessly.

### 8.6. Overload Resolution

If a function has thousands of overloads or an expression has many candidates, testing combinations can be very expensive. Cap candidate counts and define clear disambiguation rules.

## 9. Limits on Recursion, Macros, and Template Expansion

A DSL may support macros, templates, includes, module composition, or recursive functions. These features shorten source text yet can expand into enormous structures.

Example self-calling macro:

~~~text
macro repeatBlock() {
    repeatBlock()
}
~~~

If the compiler expands macros unboundedly, it can run forever or exhaust memory.

### 9.1. Expansion Depth

Set a limit on nested macro or template expansions.

### 9.2. Expansion Count

Cap total macro invocations or generated nodes. Shallow depth can still cause massive fan-out if each macro invokes multiple child macros.

### 9.3. Include/Import Counts

Limit how many files and modules are loaded in one compilation unit. Check for duplicate imports and cycles to avoid reloading the same resources unnecessarily.

### 9.4. Recursive Functions

If the DSL permits recursion, define whether the runtime supports it and whether call depth, step count, or gas limits apply. If recursion is unnecessary for the domain, omit it from the language.

### 9.5. Template Amplification

A small template can be instantiated across thousands of items. Account for cost by instantiation count and output size.

### 9.6. Expansion Provenance

When a limit is exceeded, diagnostics should identify which macro or template triggered the massive expansion, along with original source locations and call chain. This helps fix the cause without dumping the entire AST.

## 10. Limits in the Evaluator and Runtime

If the DSL allows evaluating expressions or workflows, execution cost must be bounded.

Common budgets:

- Maximum evaluation steps.
- Maximum call depth.
- Maximum loop iterations.
- Maximum collection size.
- Maximum string size.
- Maximum recursion depth.
- CPU budget.
- Wall-clock deadline.
- Memory budget.
- External call count.

### 10.1. Step Counters

The evaluator can deduct one budget unit per operation or group of operations:

~~~text
evaluate(node, context):
    context.budget.consume(1)
    if context.budget.exhausted:
        raise ResourceLimitExceeded

    return evaluateNode(node, context)
~~~

Step counters control pure computation. Operation costs vary, so some runtimes use weighted costs instead of charging one step per node.

### 10.2. Gas Models

Gas is a weighted cost model for computation. Simple operations cost little gas; operations like regexes, sorting, or external calls cost more.

~~~text
resourcePolicy "workflow" {
    maxGas = 100000
    cost {
        arithmetic = 1
        collectionIteration = 2
        regexMatch = 50
        externalCall = 500
    }
}
~~~

Gas is useful for bounding logical cost independently of machine CPU speed. It must be designed consistently and should not be mistaken for an exact time measurement.

### 10.3. Loop Iterations

Loops must cap iteration counts or input sizes:

~~~text
for item in input.items limit 1000 {
    process(item)
}
~~~

If item count exceeds the limit, the runtime must reject or apply clearly defined semantics. Never silently drop items if doing so corrupts business results.

### 10.4. Call Depth

Call depth bounds function call chains and recursion. The runtime should catch breaches before stack overflow occurs.

### 10.5. Collection Growth

An expression can construct huge lists or maps. Cap element count, total bytes, and copy counts.

### 10.6. String Concatenation

Repeated concatenation can allocate many intermediate copies. Runtimes can use builders or ropes, yet still need to cap total output length.

## 11. Limits on Expensive Expressions

Not all expressions carry the same cost.

Operations needing attention:

- Regexes with complex patterns.
- Sorting large collections.
- Joins or cross products.
- Recursive traversals.
- JSONPath or XPath.
- Full-text search.
- Compression/decompression.
- Repeated cryptographic operations.
- Plugin-supplied functions.

### 11.1. Regular Expressions and ReDoS

A regex can cause catastrophic backtracking on carefully chosen input strings. This is Regular Expression Denial of Service (ReDoS).

Mitigations:

- Cap pattern length and input length.
- Use regex engines with guaranteed complexity bounds when appropriate.
- Enforce timeouts or cancellation if supported by the engine.
- Avoid patterns with dangerous backtracking constructs.
- Do not let untrusted users supply arbitrary regexes if the domain does not require it.

### 11.2. Sorting

Sorting typically costs $O(n \log n)$, yet can consume memory for collections and comparators. Cap element counts and avoid comparators with side effects or arbitrary code execution.

### 11.3. Nested Loops and Cross Products

Two collections of sizes $n$ and $m$ in a cross product can yield $n \times m$ items. Estimate output cardinality before materializing.

### 11.4. Query Expressions

A query DSL may allow filters, joins, aggregations, and sorts. Cap AST depth, join count, page size, scan budget, and query timeout; also consult the database query planner to evaluate execution plans when needed.

## 12. Limits on I/O and External Calls

A DSL may access filesystems, HTTP endpoints, databases, package registries, or cloud APIs. These operations require dedicated budgets.

### 12.1. Timeouts

Every external call needs a finite timeout. Never let requests wait indefinitely when a dependency fails to respond.

### 12.2. Total I/O Duration

Many individual calls with short timeouts can still stretch total request time. Maintain a shared deadline and pass remaining time down to each dependency.

### 12.3. Call Counts

Cap HTTP requests, database queries, file opens, or registry lookups per execution.

### 12.4. Response Sizes

Cap received bytes. External services can return huge responses or misreport content length.

### 12.5. Retry Budgets

Retries can multiply request counts. Cap retry attempts, backoff, and total time. Never retry validation errors or non-recoverable failures.

### 12.6. Connection Pools

Cap concurrent connections and connection acquisition wait times. When pools are full, requests must fail or wait in bounded queues instead of spawning unlimited connections.

### 12.7. SSRF and Network Scope

If the DSL allows URLs or HTTP calls, resource policies must pair with network policies: host allowlists, blocking sensitive internal addresses when unneeded, redirect limits, and DNS checks per the threat model. Limiting call count alone will not prevent requests to dangerous endpoints.

## 13. Limits on Filesystem and Module Loading

A DSL compiler may read imported files, templates, schemas, or packages. File access must be restricted to the workspace and policy.

### 13.1. Workspace Boundaries

Permit reading only paths inside the workspace or granted area. Resolve paths after canonicalization to prevent path traversal and symlink escapes.

### 13.2. File Count and Total Bytes

Cap the number of opened files and total bytes read during a compilation.

### 13.3. Include Depth and Cycles

Enforce include depth limits and cycle detection. Importing the same file multiple times should use caching or deduplication per language semantics.

### 13.4. Symlinks

Symlinks can point outside the workspace. Policy must define whether symlinks are allowed and, if so, verify targets after resolution.

### 13.5. File Descriptors

Close file handles after reading and cap simultaneously open files. File descriptor leaks can prevent the process from opening new files.

### 13.6. Package Downloads

Package loaders must cap download size, dependency count, dependency depth, archive expansion, and download duration. Pin versions and checksums to prevent unexpected content changes.

## 14. Limits on Plugins and Extensions

Plugins can extend a DSL with functions, rules, backends, or generators. Because plugins can run custom code, they must be treated as a trust boundary.

### 14.1. Which Resources Can a Plugin Consume?

- CPU and memory.
- Threads and processes.
- Filesystem.
- Network.
- Database connections.
- Logs and outputs.
- Compiler contexts or shared caches.

### 14.2. In-Process Plugins

Plugins running in the same process share memory and threads with the host. A timeout on a callback does not guarantee stopping executing code. If a plugin hangs or allocates excessive memory, the host process can be impacted.

In-process plugins suit only high-trust scenarios with controlled APIs. For untrusted plugins, use process isolation or appropriate sandboxes.

### 14.3. Out-of-Process Plugins

Running plugins in separate processes allows the host to:

- Limit memory and CPU.
- Enforce timeouts.
- Terminate processes.
- Restrict file/network access.
- Monitor output and exit codes.

IPC and serialization overhead increase, but failure and resource boundaries are much clearer.

### 14.4. Capability-Based Access

Grant plugins only required capabilities, such as reading an AST or writing one output directory. Never pass the entire host context if the plugin does not need it.

### 14.5. Plugin Budgets

Each plugin can receive its own budget alongside the overall compilation budget. One plugin must not consume the entire budget and starve other plugins.

### 14.6. Plugin Outputs

Cap diagnostic counts, generated files, file sizes, log lines, and metadata a plugin can emit.

## 15. Limits on Concurrency and Scheduling

A single task may fit its budget yet many concurrent tasks can still overload the system.

Required limits:

- Maximum concurrent requests.
- Maximum active compiler jobs.
- Queue length.
- Worker count.
- Per-tenant concurrency.
- Per-plugin concurrency.
- Database connection pool size.
- CPU shares or container quotas.

### 15.1. Bounded Queues

Unbounded queues can accumulate millions of jobs when arrival rates exceed processing rates. Bounded queues must specify behavior when full: reject, apply backpressure, or return a retryable status.

### 15.2. Backpressure

Backpressure slows producers when consumers fall behind. APIs can return `429` or `503` with `Retry-After` when capacity is temporarily exhausted.

### 15.3. Fair Scheduling

Schedulers can allocate workers by tenant or priority. Prevent a tenant submitting many small jobs from monopolizing all slots.

### 15.4. Priority Abuse

If callers set their own priority, they may always choose the highest tier. Priority must come from trusted policies or roles.

### 15.5. Head-of-Line Blocking

A large job running on a shared worker can stall small jobs. Separate queues by workload class or use schedulers supporting fair sharing.

## 16. Output and Diagnostic Limits

Output is also a resource. Compilers can emit code, manifests, artifacts, reports, or diagnostics. Invalid input can produce massive error counts; a generator can emit huge files.

Limits:

- Maximum output bytes.
- Maximum generated files.
- Maximum diagnostic count.
- Maximum diagnostic message length.
- Maximum log bytes.
- Maximum response rows.
- Maximum serialization depth.

### 16.1. Diagnostic Caps

When exceeded, the compiler can stop adding diagnostics and emit a summary diagnostic:

~~~text
error DSL000: Too many diagnostics; further messages were suppressed.
~~~

Never retain unbounded diagnostics in memory just to report every error.

### 16.2. Output Caps

If a generator exceeds its output budget, do not write half an artifact and let consumers mistake it for complete. Write into a temporary location, verify size, and atomically publish on success.

### 16.3. Streaming Output

Streaming reduces peak memory for large outputs. However, still limit total bytes, write rate, and duration; streaming does not make unbounded output safe.

### 16.4. Log Volume

Plugins or parsers can log continuously. Cap byte or line counts and rate-limit logs per component.

## 17. Limits for Query DSLs and Databases

A query DSL can produce valid yet extremely expensive statements. Resource controls must apply at both the DSL runtime and the database.

### 17.1. Result Limits

Cap returned rows and response size. Pagination must have a maximum page size.

### 17.2. Query Timeouts

Enforce statement timeouts or driver timeouts. Application timeouts should propagate so the database cancels the query when supported by the driver.

### 17.3. Query Complexity

Limit:

- Join count.
- Subquery depth.
- Predicate count.
- Aggregation stages.
- Sort expressions.
- Recursive query depth.
- Collection parameter size.

### 17.4. Scan and Index Policies

Some systems inspect execution plans or require indexes for critical queries. However, execution plans depend on statistics and database state, so a simple heuristic should not be treated as complete proof.

### 17.5. Connection Budgets

Limit query concurrency and connection pools. A single request should not open unnecessary parallel connections.

### 17.6. Read/Write Budgets

Separate read and write permissions and quotas. A search API must never accidentally let a query DSL trigger updates or deletes.

## 18. Limits for Build DSLs and Code Generation

A build DSL can define tasks, dependencies, source sets, compiler options, and generators. One build file can create thousands of tasks or trigger downloads and process executions.

### 18.1. Task Counts

Limit created tasks and dependency edges.

### 18.2. Dependency Graphs

Detect cycles, limit graph size, and avoid redundant dependency recomputation.

### 18.3. External Processes

Limit concurrent processes, execution time, memory, and output. Never let child processes inherit unnecessary credentials or privileges.

### 18.4. Caches

Caches speed up builds yet need storage limits and protection against cache key collisions. Cache entries must be keyed by appropriate inputs, toolchain, and dependency versions.

### 18.5. Artifact Sizes

Cap package size, file count, and total artifact storage. Handle quota-exceeded build failures cleanly.

### 18.6. Reproducibility

Resource limits do not replace reproducible builds. Pinning toolchains, dependencies, and environments makes workload costs more predictable.

## 19. Limits for Deployment DSLs and Cloud Resources

Deployment DSLs can create services, databases, queues, storage, network rules, and cloud resources. One misconfigured file can spawn mass resources and generate huge costs.

### 19.1. Resource Counts

Cap resources per deployment, per project, and per tenant.

### 19.2. Cost Budgets

Estimated cost budgets can be set, while documenting pricing data and assumptions clearly. Cost estimates are not guaranteed actual charges.

### 19.3. Quota Preflight

Before applying, check provider quotas such as CPU, IPs, volumes, or service counts. State can change between preflight and apply, so quota failures during deployment must still be handled.

### 19.4. Destructive Operations

Limit or require approvals for deletions, replacements, or blast-radius expansions. A small resource count can still cause major damage if deleting a production database.

### 19.5. Rollbacks and Partial Applies

A deployment can partially succeed. Tools must record created/updated resources, support controlled resume or cleanup, and avoid blindly retrying non-idempotent actions.

## 20. Cancellation and Deadline Propagation

When a task exceeds its budget or a user cancels a request, the system must stop running work and release resources.

### 20.1. Cancellation Tokens

An execution context can hold a cancellation token passed through parser, compiler, evaluator, and backends.

~~~text
compile(source, context):
    checkCancellation(context)
    tokens = lexer.scan(source, context)
    checkCancellation(context)
    ast = parser.parse(tokens, context)
    checkCancellation(context)
    model = analyzer.analyze(ast, context)
    return generator.emit(model, context)
~~~

Every stage and long-running loop must check cancellation at safe points.

### 20.2. Deadline Propagation

If a request has a 5-second deadline, each external call must use the remaining time rather than setting a fresh 5-second timeout per call. Otherwise, a chain of 10 dependencies can drag on far too long.

### 20.3. Cleanup

On cancellation:

- Close file handles.
- Cancel database statements where possible.
- Terminate child processes.
- Release locks.
- Delete temporary files.
- Cancel timers and subscriptions.
- Mark job state appropriately.

### 20.4. Cancellation Is Not Always Instantaneous

A native library or plugin lacking interruption support may keep running. For untrusted code, process isolation lets the host terminate the entire worker when the deadline expires.

## 21. Process Isolation, Sandboxing, and Operating System Controls

Application-level resource limits can be bypassed if plugins or native code allocate memory or spawn threads directly. Operating system or runtime isolation provides stronger enforcement.

Mechanisms depend on the platform:

- Container CPU and memory limits.
- cgroups or job objects.
- Process memory limits.
- CPU time limits.
- File descriptor limits.
- Process/thread count limits.
- Filesystem namespaces or read-only mounts.
- Network namespaces and egress policies.
- Syscall filters.
- User namespaces and non-root execution.
- WebAssembly runtime fuel and memory limits.

### 21.1. Containers Are Not Automatically Complete Sandboxes

Containers share the host kernel. Configure privileges, capabilities, mounts, networking, and runtime security properly. Never run untrusted plugins as root or with broad host filesystem access.

### 21.2. WebAssembly

Wasm runtimes can provide memory limits, fuel metering, and import capabilities. However, exposed host functions can still cause external side effects and must be bounded separately.

### 21.3. Worker Processes

A worker process can run an isolated compilation or plugin job. A supervisor monitors CPU, memory, and deadlines, terminating the worker if budgets are exceeded.

### 21.4. Isolation Boundaries

Do not share secrets, file descriptors, or network credentials with a worker if unneeded. Sandboxes should grant only exact inputs, output directories, and minimal capabilities.

## 22. Fairness and Multi-Tenant Isolation

A shared DSL service must ensure tenants do not monopolize each other's resources.

### 22.1. Per-Tenant Accounting

Track CPU, peak memory, job duration, queue time, external calls, and storage per tenant.

### 22.2. Concurrency Quotas

Limit concurrent jobs per tenant. Tenants may have differing quotas by plan or role, yet higher tiers must still fit within global capacity.

### 22.3. Fair Queues

Schedulers can pull jobs round-robin across tenants or use weighted fair queues. Avoid letting one tenant flooding small requests fill the entire queue.

### 22.4. Noisy Neighbors

A noisy neighbor is a tenant whose abnormal workload degrades other tenants. Per-tenant metrics, quotas, and isolation help detect and contain impact.

### 22.5. Cache Isolation

Shared caches need tenant-namespaced keys or strict isolation guarantees. Cache hits must never expose another tenant's artifacts or metadata.

## 23. Resource Limits Must Be Trusted Policy

Never allow DSL submitters to raise limits for their own tasks.

Dangerous example:

~~~text
resourcePolicy {
    maxMemory = 100Gi
    maxExecutionTime = 24h
}
~~~

If this policy is accepted directly from untrusted input, limits become ineffective.

### 23.1. Trusted Policy Sources

Resource policies must originate from:

- Server configuration.
- Authenticated tenant plans.
- Administrator policies.
- Platform quotas.
- Allowlisted execution profiles.

DSL source may request a profile, yet the server must verify the caller is permitted to use that profile.

### 23.2. Hard Limits vs. Soft Limits

- Hard limit: exceeding the threshold rejects or terminates the task.
- Soft limit: triggers alerts, lowers priority, or requires approval.

Soft limits help observability and capacity planning, yet do not replace hard limits for resources that can crash the system.

### 23.3. Default Deny for Expensive Capabilities

If the DSL supports networking, arbitrary code, recursive evaluation, or large exports, require explicit capabilities rather than enabling them for all inputs.

### 23.4. Policy Versioning

Attach policy versions to execution records to explain why the same source might be rejected in different environments or at different times.

## 24. Choosing Appropriate Limits

Do not pick arbitrary numbers without measuring workloads. Design process:

1. Collect representative valid workloads.
2. Measure CPU, memory, source size, AST nodes, and wall-clock time.
3. Determine the actual business maximum required.
4. Add controlled headroom.
5. Run stress tests and adversarial inputs.
6. Set hard limits and soft thresholds.
7. Monitor false rejections and resource exhaustion.
8. Tune policies with versioning.

### 24.1. Limits by Workload Class

Interactive parsers, batch compilers, plugin builds, and public APIs have different profiles. Define dedicated profiles:

| Profile | Goal | Typical policy |
|---|---|---|
| Interactive | Fast editor feedback | Short deadline, small inputs |
| CI build | Compile large projects | Higher CPU/memory, explicit timeout |
| Untrusted API | Process external inputs | Tight limits, sandboxed |
| Batch analysis | Process many files | Queues and total budgets |
| Plugin execution | Run extensions | Process isolation and capabilities |

### 24.2. Relative vs. Absolute Limits

Absolute limits are fixed numbers like `128 MiB`. Relative limits can be a percentage of container CPU or memory allocated to a worker. Combine both so limits stay sensible when container sizes change.

### 24.3. Headroom

Setting limits right at normal consumption can cause random failures from garbage collection, caches, or runtime variance. Headroom must be data-driven, not guessed.

### 24.4. Limit Composition

A single request may be subject to multiple simultaneous limits: per-operation, per-tenant, per-worker, and global. When any hard limit is breached, system behavior must be explicit.

## 25. Handling Limit Breaches

When a task exceeds its resource budget, the system must terminate it in a controlled manner.

Possible outcomes:

- Reject before starting.
- Stop processing and return a resource-limit diagnostic.
- Cancel external operations.
- Terminate the worker process.
- Transition the job to `failed` or `cancelled`.
- Prompt the user to reduce input or select another permitted profile.

### 25.1. Error Classification

Distinguish:

- `InputTooLarge`.
- `NestingLimitExceeded`.
- `AstNodeLimitExceeded`.
- `EvaluationBudgetExceeded`.
- `CpuLimitExceeded`.
- `WallClockTimeout`.
- `MemoryLimitExceeded`.
- `ExternalCallQuotaExceeded`.
- `OutputLimitExceeded`.
- `TenantQuotaExceeded`.

Stable error codes tell clients whether to shrink input, retry later, or contact an administrator.

### 25.2. Do Not Automatically Retry Every Error

Inputs exceeding hard limits will not succeed on retry. Rate limits can retry after `Retry-After`; temporary dependency timeouts can retry within bounds. Clients must distinguish retryable from non-retryable errors.

### 25.3. Never Return Stack Traces

Resource exhaustion can raise runtime exceptions. Public APIs must return normalized diagnostics without stack traces or internal details.

### 25.4. Partial Output

If a task stops midway, partial output must not be mistaken for a complete artifact. Use temporary directories and publish atomically once the job succeeds.

## 26. Observability and Resource Accounting

You cannot manage limits effectively without knowing what tasks consume.

Useful metrics:

- Source bytes.
- Token count.
- AST node count and depth.
- Symbol/reference count.
- Macro expansion count.
- Evaluation steps or gas.
- CPU time.
- Wall-clock duration.
- Peak memory.
- External call count and latency.
- Query duration and rows returned.
- Generated output bytes.
- Queue wait time.
- Cancellation and limit-exceeded counts.

### 26.1. Per-Stage Metrics

Track time and resource consumption across stages:

~~~mermaid
flowchart LR
    A[Input] --> B[Lex]
    B --> C[Parse]
    C --> D[Analyze]
    D --> E[Evaluate]
    E --> F[Generate]
    F --> G[Output]
~~~

If parsing uses 80% of CPU, inspect the lexer/parser; if evaluation dominates time, inspect expressions or external calls. Total duration alone cannot pinpoint bottlenecks.

### 26.2. Cardinality and Privacy

Never attach raw source, secrets, or personal data to metric labels. High-cardinality labels like request IDs can overload metrics backends.

### 26.3. Auditing

For quota breaches or terminated plugins, audit records can store tenant, policy version, resource category, timestamp, and job ID. Avoid storing full sensitive inputs.

### 26.4. Alerts

Alerts can trigger on:

- Spikes in resource-limit-exceeded rates.
- Worker memory nearing thresholds.
- Growing queue backlogs.
- Sustained CPU saturation.
- External dependency timeouts.
- Anomalous tenant quota consumption.

### 26.5. Capacity Planning

Historical metrics help forecast needed workers, memory, CPU, and storage. Capacity planning must consider peak concurrency and workload distributions, not just averages.

## 27. Testing Resource Limits

Resource policies must be tested intentionally. The goal is confirming limits are enforced without crashing the host process and producing predictable results.

### 27.1. Boundary Tests

For a limit $N$:

- Inputs of size $N$ succeed per contract.
- Inputs of size $N+1$ are rejected or stopped per policy.
- Empty and near-boundary values are handled properly.
- Multi-byte Unicode is measured in the proper units.

### 27.2. Depth Tests

Generate progressively deeper nested expressions to confirm the parser halts at the depth limit without stack overflow.

### 27.3. Expansion Tests

Create macros or templates with large fan-out. Confirm expansion counts are checked before memory grows uncontrollably.

### 27.4. Timeout Tests

Use controllable slow operations to confirm deadlines propagate through parser/evaluator/external calls and workers are released after timeout.

### 27.5. Memory Tests

Run workers under dedicated memory limits and confirm the host process survives when a worker is terminated. Verify temporary files and child processes are cleaned up after termination.

### 27.6. Concurrency Tests

Send many concurrent requests from single and multiple tenants. Confirm per-tenant fairness, queue caps, and global capacity.

### 27.7. Fuzzing

Fuzz parsers, deserializers, macro expansion, and expression evaluators to uncover crash-inducing or resource-spiking inputs. Fuzz tests should run inside tightly bounded sandboxes.

## 28. Example: Designing a Resource Policy for a DSL Service

Suppose an API accepts customer-submitted DSLs to validate and generate manifests. The service can define a server-side policy:

~~~yaml
profile: untrusted-dsl
input:
  maxRequestBytes: 1048576
  maxFiles: 100
  maxFileBytes: 262144
parser:
  maxTokens: 100000
  maxNestingDepth: 128
  maxAstNodes: 80000
  maxDiagnostics: 200
analysis:
  maxSymbols: 30000
  maxReferences: 50000
  maxDependencyEdges: 60000
evaluation:
  maxSteps: 500000
  maxCallDepth: 64
  maxLoopIterations: 10000
execution:
  cpuSeconds: 2
  wallClockSeconds: 5
  memoryBytes: 134217728
  maxExternalCalls: 20
output:
  maxGeneratedFiles: 200
  maxOutputBytes: 2097152
~~~

Numbers are illustrative. Real deployments must measure workloads and choose suitable values.

### 28.1. Request Admission

The API gateway verifies request body size, authentication, tenant quotas, and rate limits before enqueuing the job.

### 28.2. Worker Isolation

Jobs run in worker processes/containers with bounded CPU, memory, filesystem, and network policies. Workers receive an authenticated execution budget.

### 28.3. Compiler Enforcement

Lexer, parser, analyzer, and evaluator share a single budget. Each stage checks deadlines and cancellation.

### 28.4. External Access

If the DSL resolves modules, workers may access only allowlisted registries under download byte caps, dependency caps, and timeouts.

### 28.5. Output Publication

Generated files are written to a temporary directory. Only when compilation completes within output limits does the service publish the artifact.

### 28.6. Accounting

The service records duration, CPU, peak memory, token count, AST nodes, and limit status per job/tenant. Raw DSL and secrets are excluded from metric labels.

## 29. Example: Bounding an Expression DSL Evaluator

Suppose a DSL supports arithmetic, lists, function calls, and loops. The runtime can apply a budget:

~~~text
executionPolicy {
    maxSteps = 200000
    maxCallDepth = 48
    maxCollectionItems = 5000
    maxStringBytes = 65536
    maxLoopIterations = 10000
    deadline = 2s
}
~~~

Illustrative evaluator:

~~~java
Value evaluate(Node node, Context context) {
    context.checkCancelled();
    context.budget().consume(costOf(node));

    if (context.budget().isExceeded()) {
        throw new ResourceLimitExceededException(
            "Evaluation step budget exceeded"
        );
    }

    return switch (node.kind()) {
        case LITERAL -> evaluateLiteral(node);
        case ADD -> evaluateAdd(node, context);
        case CALL -> evaluateCall(node, context);
        case LIST -> evaluateList(node, context);
    };
}
~~~

This is pseudocode. Real runtimes must ensure every execution path—including built-in functions and plugin callbacks—consumes budget appropriately.

### 29.1. Built-in Functions

A built-in sort can charge cost proportional to element count. Regex functions may require higher cost and dedicated timeouts. If a function cannot be metered or interrupted, do not expose it to untrusted input.

### 29.2. Function Calls and Recursion

Increment call depth before calling a function; decrement depth in a `finally` block or equivalent so exceptions never corrupt state.

### 29.3. Collection Allocations

Check expected size before allocating collections when possible. For lazy generators, still bound consumed elements so a consumer cannot loop infinitely.

## 30. Example: Resource Limits for a Query DSL

A query DSL accepting dynamic filters can enforce:

~~~text
queryPolicy "interactive-search" {
    maxAstDepth = 32
    maxPredicates = 100
    maxJoins = 8
    maxInValues = 1000
    maxPageSize = 100
    maxRows = 10000
    statementTimeout = 2s
    maxConcurrentQueries = 5
}
~~~

When building queries, the compiler checks AST structure. At execution, the runtime enforces parameter limits, statement timeouts, result caps, and connection quotas.

### 30.1. Pre-Execution Limits

An AST with too many joins can be rejected before hitting the database. This preserves connections and yields clear error messages.

### 30.2. Database-Side Limits

Application timeouts do not always halt database-side query execution. Use driver statement timeouts or cancellation APIs where supported.

### 30.3. Result Limits

Never load all rows into memory and slice afterward. Use `LIMIT`, cursors, or bounded streaming so neither database nor application constructs huge results.

### 30.4. Query Plans

For critical queries, inspect execution plans or cost estimates in suitable environments. Never run arbitrary user queries with unbounded permissions or cost simply because the AST is valid.

## 31. Example: Resource Limits for a Build DSL

A build DSL can define a task graph:

~~~text
buildPolicy "ci" {
    maxTasks = 2000
    maxDependencyEdges = 10000
    maxParallelTasks = 8
    maxChildProcesses = 16
    maxTaskDuration = 10m
    maxArtifactBytes = 1Gi
    maxCacheBytes = 5Gi
}
~~~

### 31.1. Task Graphs

Cap nodes and edges before the scheduler starts. Detect cycles and reject invalid graphs.

### 31.2. Parallel Execution

Max parallel tasks protects CPU and memory. Schedulers can tune concurrency by task type rather than raw count alone.

### 31.3. Child Processes

Each process requires a timeout, output cap, and resource limits. When a task is canceled, child processes must also be terminated.

### 31.4. Caches and Artifacts

Bound cache eviction, artifact retention, and total disk usage. Never let builds fail from full disks without clear diagnostics.

## 32. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Limiting file size only | ASTs or expansions can still blow up | Cap tokens, nodes, depth, and expansions |
| Using timeouts only | Memory can spike before the deadline | Combine time and memory limits |
| Measuring CPU only | I/O can hang indefinitely | Enforce wall-clock deadlines and I/O timeouts |
| Unbounded recursive parsers | Stack overflow | Depth limits and controlled parser stacks |
| Macros without expansion caps | AST amplification | Cap depth, invocations, and generated nodes |
| Infinite retries | Amplified load on dependencies | Retry budgets and backoff |
| Unbounded queues | Backlogs exhaust memory and raise latency | Bounded queues and backpressure |
| Uncontrolled in-process plugins | Plugins can crash the host | Process isolation and capabilities |
| Letting callers raise their own quotas | Resource policies become ineffective | Derive policies from trusted sources |
| Per-tenant quotas only | Aggregate load exceeds global capacity | Enforce both per-tenant and global limits |
| Capping output only after creation | Memory/disk already consumed | Bounded streaming or temporary outputs |
| Not propagating cancellation | Workers keep running after request ends | Propagate deadlines and cancellation |
| Testing timeouts with mocks only | Fails to reflect real drivers or OS | Integration tests in sandboxes |
| Not measuring resource usage | Unknown whether limits fit | Per-stage and per-workload metrics |
| Logging entire inputs on error | Wastes storage and can leak secrets | Diagnostic caps and redaction |
| Treating containers as absolute protection | Host privileges or networks may remain broad | Sandbox hardening and least privilege |

## 33. Process for Designing DSL Resource Limits

A practical process may include:

1. **Identify input sources:** repositories, APIs, plugins, registries, or generated source.
2. **Identify resources to protect:** CPU, memory, I/O, workers, databases, networks, and storage.
3. **Build a threat model:** which inputs, concurrency, and external dependencies can an attacker control?
4. **Measure valid workloads:** source sizes, token counts, AST sizes, compile times, and peak memory.
5. **Set admission limits:** request sizes, file counts, rates, and queue capacities.
6. **Set parser limits:** tokens, depth, nodes, and diagnostics.
7. **Set semantic limits:** symbols, references, graph sizes, and inference steps.
8. **Set runtime budgets:** gas, loops, recursion, memory, and deadlines.
9. **Set external limits:** timeouts, response caps, call counts, and retry budgets.
10. **Isolate plugins:** processes, containers, or Wasm sandboxes with capabilities.
11. **Set output limits:** file counts, bytes, logs, and diagnostics.
12. **Design fairness:** per-tenant quotas, global quotas, and schedulers.
13. **Define breach behavior:** reject, cancel, terminate, retry, or require approval.
14. **Instrument:** metrics per stage, tenant, and policy version.
15. **Test boundaries and adversarial inputs:** stress, fuzzing, timeouts, and concurrency.
16. **Tune under control:** version policies and review false rejections.

Limits should be documented in API contracts or DSL documentation. Clients should know maximum sizes, durations, and quotas so they can split tasks appropriately.

## 34. Criteria for a Good Resource Policy

A good resource policy protects the system while still letting valid workloads finish. It has clear scope, comes from trusted sources, is observable, and behaves deterministically on breach.

Key questions:

- Who supplies the input and at what trust level?
- Are byte, file count, token count, and archive expansion limits enforced?
- Does the parser cap nesting, tokens, AST nodes, and error recovery?
- Do macros, imports, and templates have expansion caps?
- Does semantic analysis cap symbols, references, graphs, and inference?
- Does the evaluator enforce step/gas budgets, call depth, and loop limits?
- Are regexes, sorting, joins, and collection growth controlled?
- Do external calls have timeouts, response caps, and retry budgets?
- Do plugins run with process isolation and minimal capabilities?
- Are queues, workers, connections, and concurrency bounded?
- Do outputs and diagnostics enforce byte/count caps?
- Are per-tenant quotas combined with global capacity limits?
- Is cancellation propagated end-to-end with complete cleanup?
- Do resource policies come from trusted servers or administrators?
- Are limit-breach errors clearly classified with explicit retry semantics?
- Do metrics reveal which stages consume resources and which tenants hit quotas?

Resource limits are an integral part of DSL security design because a secure language must govern both what can be expressed and the cost to process and execute it. When inputs, parsers, ASTs, semantic analysis, evaluators, plugins, I/O, outputs, and concurrency all carry appropriate budgets, the system can reject abnormal workloads early, isolate faults, and preserve capacity for other tasks. Resource policies must be measured, enforced at proper boundaries, and tuned against real workloads to sustain both availability and usability.
