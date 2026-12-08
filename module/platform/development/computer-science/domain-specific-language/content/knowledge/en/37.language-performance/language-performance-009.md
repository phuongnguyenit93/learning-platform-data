# Scale Limits

## 1. What are scale limits in a DSL?

A DSL (*Domain-Specific Language*) may express configurations, expressions, rules, workflows, queries, or programs executed inside an application. As users, programs, data volumes, and executions scale up, the system must control how many resources each activity can consume.

**Scale limits** are the set of thresholds and policies bounding size, complexity, rate, concurrency, and resource consumption across the DSL toolchain and runtime. The goal is to keep the system predictable, fair, safe, and able to sustain service quality as load rises or when a program behaves abnormally.

A DSL can enforce limits across multiple stages:

~~~text
Source input
    |
    v
Parsing and AST construction
    |
    v
Compilation / validation
    |
    v
Runtime evaluation
    |
    v
Data access and external calls
    |
    v
Result serialization
~~~

Each stage incurs distinct costs and requires specific limits. For example:
- Oversized source can drive high parser memory consumption.
- Deeply nested expressions can exhaust stack depth.
- Unbounded loops can consume CPU indefinitely.
- A rule can trigger millions of activations.
- A workflow can fork too many parallel branches.
- A DSL program can hammer external services continuously.
- Oversized outputs can exhaust memory or network bandwidth.

Scale limits go beyond configuring a single maximum number. A solid design defines where limits apply, how usage is measured, quota scope, breach behavior, resource cleanup, and usage observability.

## 2. Scale dimensions to control

Scale limits span several categories:

| Dimension | Example Limits | Risk if Uncontrolled |
|---|---|---|
| Source size | Bytes, characters, files, lines | Parser and editor overload |
| Syntax/model complexity | Tokens, AST nodes, nesting depth | Slow compiles, stack overflows |
| Compilation | Duration, memory, module count | Build queue stalls |
| Evaluation | Instruction count, CPU time, deadlines | Runaway program monopolizes CPU |
| Memory | Heap, stack, object counts | Out-of-memory errors |
| Iteration | Loop counts, recursion depth | Infinite loops |
| Data size | Collection size, payloads, results | Sudden memory and serialization spikes |
| Concurrency | Running executions, threads, tasks | Saturation and starvation |
| External resources | HTTP, database, filesystem, plugin calls | Exhausted connections or downstream quotas |
| Throughput | Requests per second, operation rates | System overload |
| Queueing | Queue depth, wait time | Rising latency and unbounded backlogs |
| Tenant usage | Per-tenant/project quotas | Noisy neighbors impacting other tenants |

Not every DSL needs every limit. A configuration-validation DSL requires a different limit profile from a DSL running workflows, calling APIs, or querying large datasets.

### 2.1. Layered limits

Separate limits by layer:
- **Editor limits:** keep UIs responsive while users type.
- **Parser/compiler limits:** prevent huge sources or models from exhausting build capacity.
- **Runtime limits:** bound individual executions.
- **Service limits:** bound aggregate load per process or cluster.
- **Tenant limits:** prevent any tenant from exhausting shared capacity.
- **Platform limits:** protect infrastructure and shared services.

A runtime limit cannot protect the parser if huge source exhausts memory before execution starts. Every stage needs appropriate bounds.

## 3. Hard limits, soft limits, quotas, and budgets

Limit types serve distinct purposes and behaviors.

### 3.1. Hard limits

A hard limit is an uncrossable ceiling. Upon breach, the system rejects the operation, halts execution, or requires splitting the work.

Examples:
- Max source file size: 2 MB.
- Max recursion depth: 100.
- Max CPU per execution: 10 seconds.
- Max concurrent executions per tenant: 50.

Hard limits protect resources, though overly tight thresholds can interrupt legitimate work.

### 3.2. Soft limits and warning thresholds

A soft limit triggers warnings or load-shedding signals ahead of the hard limit.

Examples:
- Warn when execution reaches 80% of its memory budget.
- Display a warning when a process graph exceeds 500 nodes.
- Suggest pagination when a query returns over 1,000 records.
- Alert tenants at 80% of daily quota.

Soft limits do not necessarily abort operations; they give users and operators room to adjust.

### 3.3. Quotas

Quotas cap cumulative resource consumption over a scope or time window:
- 10,000 executions per day.
- 100,000 external API calls per month.
- 5 GB of artifact storage per project.
- 500,000 rule evaluations per hour.

Quotas accumulate over time and follow reset or refill cycles.

### 3.4. Budgets

A budget allocates a resource allowance to one execution or unit of work across multiple cost types:

~~~text
Execution budget
  wall-clock time: 30 seconds
  CPU time:        5 seconds
  memory:          128 MB
  instructions:    2,000,000
  external calls:  20
  result size:     5 MB
~~~

Exhausting any single budget dimension halts execution even if other allowances remain.

### 3.5. Rate limits

Rate limits cap request or operation frequency within a short time window. Unlike aggregate quotas, a client with remaining monthly quota can still hit per-second burst limits.

### 3.6. Concurrency limits

Concurrency limits cap simultaneous active operations—controlling instantaneous capacity rather than cumulative daily totals.

### 3.7. Distinguishing limit mechanisms

| Mechanism | What It Measures | Typical Scope |
|---|---|---|
| Hard limit | Maximum ceiling | Single file, execution, or request |
| Soft limit | Warning threshold | Single execution or tenant |
| Quota | Cumulative usage | Tenant/project per period |
| Budget | Cost of one unit of work | Single execution/job |
| Rate limit | Operation frequency | Principal, tenant, or endpoint |
| Concurrency limit | Simultaneous active work | Worker, tenant, or cluster |

Systems typically combine them—for example, giving a tenant a 100,000/day quota, a 20 req/sec rate limit, and a 10-execution concurrency cap.

## 4. Source and input limits

Input limits form the first line of defense because parsers and compilers process raw data before knowing full semantics.

### 4.1. Source size

Bound:
- Byte size per file.
- Total project byte size.
- Imported file count.
- Line or character counts.
- Single literal size.
- Comment or metadata size.
- Total resolved size across includes.

Distinguish byte size from character count: UTF-8 encodes Unicode characters in varying byte widths, so a 1 MB file does not guarantee one million characters.

### 4.2. File counts and include depth

DSLs supporting includes/imports should bound:
- Direct import count.
- Total files in the dependency graph.
- Include nesting depth.
- Total expanded source size.
- Reference fan-in per module.
- Dependency cycle count.

Without limits, a project can construct huge include graphs or deep import chains that stall compilation.

### 4.3. Token and AST size

Parsers can cap:
- Total tokens.
- AST node count.
- Children per node.
- Tree depth.
- Declaration count.
- Expression count.
- Annotations or metadata entries.

AST node count often predicts memory and semantic analysis cost better than raw source length, though not all nodes carry equal cost.

### 4.4. Nesting depth

Expressions can nest deeply:

~~~text
((((((((value))))))))
~~~

Or object literals can stack many levels. Deep nesting risks stack overflows in recursive parsers, visitors, or serializers.

Enforce separate nesting limits for:
- Parentheses.
- Object/array literals.
- Blocks.
- Function calls.
- Type declarations.
- Import/include graphs.
- Nested workflows/subprocesses.

### 4.5. Literal size

Giant string or binary literals consume memory immediately during tokenization and AST construction. Cap:
- String length.
- Numeric literal digit counts.
- Binary/encoded literal size.
- Regex pattern length.
- Inline document size.

For large payloads, use external references or streaming uploads instead of embedding data directly in DSL source.

### 4.6. Pre-parse input validation

Check byte limits, encodings, and file counts before initializing the parser. Never buffer the entire untrusted input into memory before checking size.

## 5. Compilation and semantic analysis limits

Compilation consumes CPU and memory for parsing, symbol resolution, type inference, dependency graphing, and artifact generation.

### 5.1. Compilation time

Set deadlines per phase:
- Parsing.
- Name resolution.
- Type checking.
- Dependency analysis.
- Optimization.
- Code generation.

Time phases individually to locate bottlenecks; a single overall timeout aborts builds without showing which stage dragged.

### 5.2. Module graph size

Multi-module DSL projects need limits on:
- Module count.
- Dependency edge count.
- Dependency depth.
- Symbol count.
- Reference count.
- Generated artifact count.
- Generic/type instantiations where supported.

### 5.3. Cycles and recursive definitions

Some cycles are valid while others are illegal—function recursion may be allowed, whereas import cycles may be forbidden.

Classify cycles by semantics:
- Import cycles.
- Type reference cycles.
- Function call cycles.
- Data dependency cycles.
- Workflow cycles.

Do not apply one blanket cycle rule across all graphs.

### 5.4. Complexity budgets

Compilers can cap comparisons, type-inference steps, overload resolution candidates, or optimizer nodes. Dense overload candidates can blow up compile time even on short source.

### 5.5. Incremental compilation

When one file changes, recompile only affected modules. Incremental compilation lowers latency while demanding accurate dependency tracking and invalidation.

Compile cache entries must key on:
- Source content hash.
- Compiler version.
- DSL language version.
- Dependency versions.
- Compilation options.
- Relevant environment settings.

### 5.6. Compile cache limits

Caches consume memory and disk. Cap:
- Total cache size.
- Entry count.
- TTL or eviction policy.
- Max single entry size.
- Concurrent compilations.

Caches must never return stale artifacts or mix outputs across tenants with differing policies.

## 6. Expression complexity limits

Expressions vary widely in cost: simple arithmetic runs fast, whereas transforms, regexes, or nested queries consume substantial resources.

### 6.1. Expression node counts

Bound nodes per expression or total expression nodes per program.

### 6.2. Call depth

Function or operation calls can nest deeply. Cap call depth and detect recursion cycles when safe recursion is unsupported.

### 6.3. Recursion depth

When recursion is permitted, cap recursion depth or enforce execution budgets to avoid unbounded host stack growth.

Iterative evaluation or explicit stacks decouple DSL recursion from host runtime call stacks.

### 6.4. Regex complexity

Regexes can suffer exponential worst-case runtime on certain patterns and inputs:
- Cap pattern length.
- Cap input length.
- Use regex engines with timeouts or linear-time guarantees.
- Disable hazardous regex features unless needed.
- Never run unbounded user regexes on critical request threads.

### 6.5. Sorting and aggregation

Sorting scales superlinearly; aggregations allocate large intermediate collections. Cap input cardinality, group counts, and intermediate result sizes.

### 6.6. Query complexity

For query DSLs, bound:
- Join counts.
- Join fan-out.
- Scan sizes.
- Subquery nesting depth.
- Sort and group-by operations.
- Result row counts.
- Query execution time.
- Query plan cost where databases expose it.

A tiny query can still scan billions of rows—source length alone never bounds runtime cost.

## 7. Runtime evaluation limits

The runtime must cap how much work a program may perform.

### 7.1. Wall-clock timeouts

Wall-clock timeouts cap total elapsed time from start to finish, including I/O waits and scheduling delays.

For instance, when a 30-second execution deadline expires, the runtime cancels running tasks and reports timeout.

### 7.2. CPU time

CPU time measures actual processor execution time, distinct from wall-clock time: a program waiting 20 seconds on the network may burn only milliseconds of CPU.

CPU budgets catch compute-heavy loops without misattributing I/O waits.

### 7.3. Instruction/fuel budgets

Interpreters can meter instructions or evaluation steps:

~~~text
remainingFuel = initialFuel

before each instruction:
    remainingFuel -= instructionCost

    if remainingFuel < 0:
        stop with RESOURCE_LIMIT_EXCEEDED
~~~

Fuel models bound computation independently of host hardware speed. Keep in mind that operations vary in cost—native host calls burn far more CPU than simple arithmetic instructions.

### 7.4. Per-operation costs

Operations can carry explicit costs or budgets:
- String transformations.
- Regex matches.
- Database queries.
- Network calls.
- Image/document processing.
- Graph traversals.

External calls must account for latency, retries, and response processing.

### 7.5. Cooperative cancellation

Runtimes must poll cancellation/deadlines at safe checkpoints. Long-running native calls ignoring interruption prevent external timeouts from reclaiming resources promptly.

### 7.6. Cancellation propagation

When an execution cancels, propagate cancellation to:
- Child tasks.
- Async operations.
- Database queries.
- HTTP requests.
- Workflow timers where cancelable.
- Temporary resources.

Never simply return a timeout error to the client while leaving background work running indefinitely.

## 8. Loop and execution-count limits

Loops are a primary driver of CPU and memory exhaustion.

### 8.1. Maximum iterations

Bound iterations per loop:

~~~text
for each item in items
    limit 10000
{
    process(item)
}
~~~

This syntax is illustrative. On breach, emit a diagnostic or runtime error pointing to the offending source location.

### 8.2. Nested loops

Two nested loops of 10,000 iterations each execute 100 million iterations. Enforce aggregate work budgets alongside per-loop bounds.

### 8.3. Unbounded while loops

Data-driven `while` loops may never terminate. Combine:
- Loop iteration caps.
- Execution deadlines.
- Fuel budgets.
- Cancellation checks.
- Static warnings when conditions show no progress where analyzable.

### 8.4. Retry loops

Retries differ from business loops. Bound:
- Maximum attempts.
- Total retry duration.
- Backoff intervals.
- Jitter.
- Retryable error classes.
- Idempotency guarantees.
- Per-request or per-tenant retry budgets.

Multi-layer retries multiply downstream calls; enforce a global retry budget.

### 8.5. Rule firings and workflow transitions

Rule engines can refire endlessly; workflows can loop across transitions. Cap:
- Maximum rule firings.
- Maximum transitions per instance.
- Maximum event reprocessing counts.
- Maximum retries per task.
- Maximum loop iterations per workflow run.

### 8.6. Infinite-loop detection

Engines can detect trivial non-progressing loops (such as identical state across iterations), yet static analysis cannot prove termination in general. Runtime budgets remain essential.

## 9. Memory and object-allocation limits

Memory limits stop single executions or tenants from exhausting heap.

### 9.1. Per-execution memory budgets

Cap:
- Total allocated bytes.
- Object counts.
- Collection sizes.
- Buffer sizes.
- AST or runtime object retention.
- Maximum stack depth.

When executions share one process heap, accounting or isolation is challenging: DSL-level counters cannot accurately track allocations made inside arbitrary host code.

### 9.2. Collection limits

Collections grow rapidly:
- Array/list lengths.
- Map entries.
- Set elements.
- Group-by buckets.
- Result rows.
- Queue messages.
- Child workflow instances.

Bound collection cardinalities and provide pagination/streaming APIs for large datasets.

### 9.3. String and buffer limits

Repeated string concatenation creates intermediate allocations; binary buffers pin off-heap memory. Cap both logical lengths and byte allocations.

### 9.4. Stack depth

Deep recursion or nested evaluation causes stack overflows. Enforce call-depth and nesting-depth checks before hitting host runtime stack errors.

### 9.5. Memory reservation and accounting

Where supported, reserve budget ahead of large operations. For unmeasured native calls, combine estimates with hard process/container memory caps.

### 9.6. Memory release

Upon execution completion or cancellation:
- Release context references.
- Cancel child tasks.
- Close streams.
- Return pooled buffers.
- Release semaphores and connections.
- Clean up temporary artifacts per lifecycle.

Never retain whole execution contexts longer than necessary just for traces or caches.

## 10. Data and payload limits

Data payloads can dwarf source code size by orders of magnitude.

### 10.1. Input payloads

API or workflow inputs should cap:
- Max body size.
- Max field length.
- Max array length.
- Max nesting depth.
- Max file count.
- Max upload size.

### 10.2. Result size

Queries or expressions can produce huge collections. Cap:
- Total response bytes.
- Result item counts.
- Max bytes per item.
- Nesting depth.
- Serialization duration.

When results exceed limits, require pagination, streaming, or writing an artifact and returning a reference.

### 10.3. Intermediate data

Pipelines can create intermediate sets far larger than inputs or final outputs. Budget:
- Intermediate collections.
- Join outputs.
- Sort buffers.
- Temporary files.
- Materialized views.
- Aggregation state.

### 10.4. Streaming

Streaming processes chunks incrementally instead of buffering everything in memory. Define:
- Chunk size.
- Max stream duration.
- Backpressure rules.
- Cancellation behavior.
- Max total bytes.
- Idle timeouts.
- Error handling after partial output has already been sent.

### 10.5. Compression

Small compressed payloads can inflate enormously. Cap both compressed and decompressed sizes to defeat compression bombs.

## 11. Concurrency and parallelism limits

Concurrency bounds simultaneous in-flight operations; parallelism bounds simultaneous hardware execution.

### 11.1. Per-execution parallelism

A DSL workflow can fork parallel branches. Cap concurrent child tasks per instance so one workflow cannot spawn thousands of workers.

### 11.2. Global concurrency

Runtimes cap total concurrent executions. Beyond threshold, queue, reject, or shed new requests per policy.

### 11.3. Per-tenant concurrency

Per-tenant concurrency caps stop one customer from exhausting shared worker pools.

Example:
- Global: 500 concurrent executions.
- Tenant A: max 20.
- Tenant B: max 50.
- Background jobs: max 100 in a separate pool.

Numbers are illustrative; choose limits from real capacity and service objectives.

### 11.4. Thread and task creation

Never let DSL programs spawn OS threads directly. Route tasks through bounded executors or schedulers with bounded queues.

### 11.5. Fan-out

Operations spawning child operations amplify load. Multiplying fan-out across layers explodes downstream traffic exponentially.

Cap:
- Fan-out per node.
- Total child tasks.
- Maximum workflow depth.
- Total downstream calls.
- Maximum parallel branches.

### 11.6. Deadlocks and resource contention

High concurrency invites lock contention and deadlocks. Use timeouts, strict lock ordering, and proper concurrency control—adding threads alone never solves contention.

## 12. Limits on external calls and shared resources

DSLs interact with databases, HTTP services, filesystems, message brokers, and plugins—each carrying independent capacity limits.

### 12.1. Network calls

Cap:
- Outbound calls per execution.
- Concurrent calls.
- Request/response bytes.
- Connect timeouts.
- Read timeouts.
- Total deadlines.
- Retry counts.
- Allowed destination allowlists.

### 12.2. Database operations

Cap:
- Query counts.
- Query durations.
- Rows scanned/returned where measurable.
- Connection pool usage.
- Transaction durations.
- Lock wait times.
- Batch sizes.
- Write volumes.

Never let DSLs open arbitrary new database connections or run unbounded queries.

### 12.3. Filesystem

Cap:
- Permitted root directories.
- Simultaneously open files.
- Total bytes read/written.
- Single file sizes.
- Temporary storage usage.
- Directory traversal depth.
- Operation counts.

### 12.4. Plugins and host operations

Each plugin operation needs:
- Timeout.
- Concurrency cap.
- Input/output size limits.
- Resource cost accounting.
- Permission checks.
- Retry policy.
- Cancellation support.

One slow or failing plugin must never block runtime worker threads indefinitely.

### 12.5. Circuit breakers

Circuit breakers halt calls to failing dependencies once error rates cross thresholds, protecting degraded downstreams.

Circuit breakers complement—but do not replace—timeouts, retry budgets, and rate limits. Define closed/open/half-open states and recovery rules clearly.

## 13. Rate limiting and quota management

Rate limiting shields services from bursts and preserves fairness across clients.

### 13.1. Token bucket

Token buckets allow bursts up to bucket capacity while refilling at a steady rate:

~~~text
bucket capacity = 100 tokens
refill rate     = 10 tokens/second

each request:
    if enough tokens:
        consume token
        allow
    else:
        reject or queue
~~~

### 13.2. Leaky bucket

Leaky buckets smooth traffic into a steady outflow rate, suited for downstreams needing uniform throughput.

### 13.3. Fixed window

Fixed windows count requests per time bucket—simple, though susceptible to double-rate bursts across window boundaries.

### 13.4. Sliding window

Sliding windows measure requests over a rolling interval—smoother than fixed windows at higher state or compute cost.

### 13.5. Rate limit dimensions

Apply rate limits by:
- Principal.
- API key.
- Tenant.
- Project.
- DSL operation.
- Endpoint.
- Resource.
- IP/network zone.
- Global service.

Avoid relying solely on raw IP addresses behind proxies or NAT.

### 13.6. Quota accounting

Define quota rules explicitly:
- Measurement units.
- Reset intervals.
- Time of deduction.
- Whether failed requests count.
- Whether canceled work refunds quota.
- Race handling under concurrent consumption.
- Rollover or mid-cycle quota updates.

### 13.7. Atomic quota consumption

If two concurrent requests read one remaining token and both proceed, quotas leak. Make consumption atomic or use explicit reservations/leases.

## 14. Per-tenant limits and fairness

Multi-tenancy makes scale limits an issue of isolation and fairness.

### 14.1. Tenant budgets

Per-tenant limits cover:
- Execution counts.
- CPU budgets.
- Memory budgets.
- Concurrent jobs.
- API call quotas.
- Storage quotas.
- Workflow instance quotas.
- External integration quotas.

### 14.2. Fair scheduling

Schedulers can allocate workers per tenant or use weighted fair queueing so one tenant's backlog cannot starve others.

### 14.3. Noisy neighbors

Noisy neighbors arise when one tenant or program overconsumes shared resources, degrading latency for other tenants.

Defenses:
- Per-tenant concurrency caps.
- Separate queues or worker pools.
- Resource accounting.
- Fair scheduling.
- Per-tenant rate limits.
- Workload isolation.
- Usage alerts.

### 14.4. Tiered limits

Service tiers may define different quotas, burst capacities, concurrency caps, and over-limit behaviors. Publish tier rules explicitly.

### 14.5. Quotas are not the sole security boundary

Quotas manage capacity, never replacing authorization and data isolation. A tenant with remaining quota must still be blocked from accessing another tenant's data.

## 15. Backpressure, queue limits, and overload control

When arrivals outpace processing capacity, queues grow. Unbounded queues exhaust memory and drive latency toward infinity.

### 15.1. Bounded queues

Bound queues by:
- Item count.
- Total bytes.
- Max wait time.
- Items per tenant.
- Priority class.

When full, reject new work, shed load, or spill to durable storage if appropriate.

### 15.2. Backpressure

Backpressure signals producers to slow down when consumers saturate—throttling, pausing, or switching to demand-driven pulls.

In streaming DSLs, propagate backpressure end-to-end across every stage to prevent unbounded intermediate buffers.

### 15.3. Load shedding

Load shedding drops deferrable or low-priority work during overload. Define explicitly:
- Protected workloads.
- Sheddable workloads.
- Retryability.
- Client error signaling.
- Whether in-flight jobs take priority over queued arrivals.

### 15.4. Admission control

Admission control decides whether to accept a new execution based on current capacity, tenant quota, and estimated cost—checking before allocating workers or heavy state.

### 15.5. Queue age and deadlines

Low queue depth can still hide starved items waiting too long. Monitor queue age and deadline misses alongside queue length.

## 16. Hierarchical budgets and budget propagation

An execution may spawn child tasks, invoke plugins, or call services. Granting every child a fresh unbounded budget exceeds the parent's initial allowance.

### 16.1. Budget inheritance

Children must inherit slices of the parent's remaining budget and share its deadline—if the parent has 10 seconds left, a child cannot claim a 60-second timeout.

### 16.2. Budget partitioning

Example split:
- Parent orchestration: 20%.
- Child tasks: 60%.
- Serialization/finalization: 10%.
- Safety reserve: 10%.

Percentages are illustrative; tune based on workload predictability.

### 16.3. Aggregate budgets

If an execution spawns 10 children and each may make 10 API calls, total calls reach 100 without an aggregate cap. Enforce both per-child and per-execution caps.

### 16.4. Deadline propagation

Propagate deadlines via HTTP headers, RPC metadata, or task contexts so downstreams stop work once the caller's deadline expires.

### 16.5. Budget reservations

For expensive operations, reserve quota before execution and settle against actual usage afterward—with expiry and cleanup on cancellation.

## 17. Handling limit breaches

Systems need consistent, predictable behavior when limits are exceeded.

### 17.1. Pre-execution rejection

When costs can be verified upfront (oversized source, exhausted tenant quota), reject admission before allocating runtime resources.

### 17.2. Mid-execution termination

When limits trip during execution, clean up safely:
- Cancel child tasks.
- Close streams and connections.
- Roll back open transactions within boundaries.
- Record execution status.
- Emit diagnostics.
- Release budgets and semaphores.

### 17.3. Partial results

Some operations can return partial results if semantics allow—always marking outputs clearly as incomplete rather than mimicking full success.

### 17.4. Retry semantics

Distinguish limit error types:
- Permanent: oversized source, hard recursion depth breach.
- Temporary: transient rate limit or concurrency cap.
- Tenant quota: wait for reset or quota increase.
- Dependency overload: retry with backoff if idempotent.

Clear error classification stops clients from retrying permanent failures endlessly.

### 17.5. Error model

Example structured limit error:

~~~json
{
  "code": "RESOURCE_LIMIT_EXCEEDED",
  "limit": "execution.cpuTime",
  "configured": 5000,
  "observed": 5001,
  "unit": "milliseconds",
  "scope": "execution",
  "retryable": false,
  "requestId": "exec-42"
}
~~~

Never leak internal host memory layouts or usage data belonging to other tenants.

### 17.6. Source locations

When a limit trips in a specific loop, expression, or operation, attach source spans to diagnostics so authors locate the costly construct.

## 18. Declaring limits in DSL and runtime configs

Limits can be organized into reusable profiles:

~~~text
executionProfile "standard" {
    sourceBytes: 2MB
    astNodes: 100000
    nestingDepth: 100
    wallClock: 30s
    cpuTime: 5s
    memory: 128MB
    loopIterations: 100000
    externalCalls: 20
    parallelTasks: 10
    resultBytes: 5MB
}
~~~

This syntax illustrates profile structure. Enforce limits in platform/runtime configuration rather than letting user programs raise their own limits.

### 18.1. Platform maximums

Platform-wide absolute ceilings cannot be exceeded by any tenant or project, protecting underlying infrastructure.

### 18.2. Tenant profiles

Tenant profiles set caps at or below platform maximums per plan, workload, or contract.

### 18.3. Program-level budgets

Programs may request tighter budgets or declare expected costs, never raising limits above host policy.

### 18.4. Precedence

Clarify which limit wins across layers. A safe rule:

~~~text
effective limit = minimum(
    platform maximum,
    tenant quota,
    workload profile,
    operation-specific cap
)
~~~

If specific dimensions combine differently, document those rules explicitly.

### 18.5. Versioning

Version limit profiles and record the active version on execution logs so historical behavior remains auditable after limits change.

## 19. Static analysis and cost estimation

Many scale hazards can be caught before runtime.

### 19.1. Static checks

Detect upfront:
- Oversized literals.
- Excessive nesting.
- Oversized import graphs.
- Static loop bounds exceeding limits.
- Disallowed recursive calls.
- Unbounded queries missing limits.
- Excessive declared fan-out.
- Prohibited regex patterns.
- Operations missing timeouts.

### 19.2. Cost estimation

Compilers can estimate:
- AST size.
- Max loop iterations when statically bounded.
- Max child tasks.
- External call counts.
- Query cost estimates.
- Expected output sizes.

Static estimates complement—never replace—runtime metering because runtime data and branches vary.

### 19.3. Complexity classes

Constructs can be classified as O(n), O(n log n), or O(n²), though host operations and external services prevent deducing full runtime cost solely from syntax.

### 19.4. Static warnings and runtime guards

Static checks warn early; runtime guards enforce hard bounds when estimates fail or inputs exceed expectations. Use both.

## 20. Isolation and sandboxing

Scale limits work hand-in-hand with isolation.

### 20.1. Process isolation

Running untrusted DSL programs in separate processes enforces OS/container memory and CPU caps via cgroups, job objects, or container limits.

### 20.2. Runtime isolation

Interpreters provide:
- Instruction metering.
- Memory quotas.
- Deadlines.
- Capability restrictions.
- Bounded executors.
- Cancellation tokens.

### 20.3. Tenant isolation

Queues, worker pools, or runtime pools can be isolated by tenant tier—trading higher operational cost against noisy-neighbor exposure.

### 20.4. Defense in depth

Combine:
- Input limits.
- Static analysis.
- Runtime budgets.
- OS/container limits.
- Network and filesystem restrictions.
- Monitoring and alerts.

An internal DSL counter cannot protect the host process from buggy native code or uncounted allocations.

## 21. Observability for scale limits

You cannot tune limits properly without observing real resource usage.

### 21.1. Usage metrics

Track:
- Source bytes.
- Token/AST node counts.
- Compile durations.
- CPU time.
- Wall-clock durations.
- Peak memory.
- Loop iterations.
- External call counts.
- Result bytes.
- Concurrent executions.
- Queue depth and age.
- Quota consumption.
- Limit-exceeded counts.

### 21.2. Utilization ratios

Monitor actual usage relative to configured limits:

~~~text
utilization = observed_usage / configured_limit
~~~

Frequent 95% utilization warns of tight limits or approaching saturation; uniform 1% utilization suggests generous headroom—check worst-case tails before lowering caps.

### 21.3. Histograms and percentiles

Track p50, p95, and p99 so averages never hide extreme outliers.

### 21.4. Limit events

Emit structured events on hard-limit hits containing:
- Execution ID.
- Tenant/project.
- Limit name.
- Configured limit.
- Observed value.
- Source location if available.
- Workload profile version.
- Cancellation outcome.

Never log raw payloads or secrets in metrics or logs.

### 21.5. Cardinality

Keep high-cardinality execution IDs, user IDs, and resource IDs out of metric labels; record them in traces/logs and keep metric dimensions bounded.

### 21.6. Alerts

Alert on:
- Tenants hitting quotas repeatedly.
- Rising queue age.
- Worker pool saturation.
- Rising timeout rates.
- Memory approaching platform maximums.
- Downstream calls exceeding budgets.
- Sudden spikes in limit rejections.

## 22. Capacity planning and load testing

Base limits on measured capacity and service-level objectives.

### 22.1. Workload profiles

Distinguish profiles:
- Interactive editor evaluation.
- Short synchronous requests.
- Background compilation.
- Long-running workflows.
- Batch processing.
- Streaming pipelines.
- Untrusted user programs.

Each profile demands tailored latency targets and resource budgets.

### 22.2. Load testing

Simulate:
- Typical load.
- Peak load.
- Bursts.
- Tenant skew.
- Large inputs.
- Worst-case graphs.
- Slow dependencies.
- Retry storms.
- Cancellation.
- Post-overload recovery.

### 22.3. Stress testing

Push load past capacity to verify:
- Degradation onset.
- Admission control behavior.
- Queue saturation.
- Load shedding.
- Recovery time.
- Cross-tenant impact.

### 22.4. Soak testing

Run steady load for extended periods to uncover:
- Memory leaks.
- Unbounded queue growth.
- Cache bloat.
- Handle leaks.
- Quota accounting drift.
- Hung background tasks.

### 22.5. Headroom

Never set hard limits flush against infrastructure ceilings. Reserve headroom for bursts, garbage collection, deployments, failovers, and workload variance.

## 23. Testing limits and boundary behavior

### 23.1. Boundary tests

For every limit, test:
- Just below threshold.
- Exact threshold.
- One unit above threshold.
- Empty inputs.
- Tiny inputs.
- Malformed inputs.
- Unicode/multibyte inputs.
- Concurrent quota consumption.

### 23.2. Budget exhaustion tests

Verify on exhaustion:
- Execution stops promptly.
- Child tasks cancel.
- Resources release.
- Diagnostics name the exact limit.
- Partial results never claim full success.
- Audit and usage accounting stay consistent.

### 23.3. Quota race tests

Concurrent requests consuming quota must never overshoot limits via race conditions. Test against real storage or faithful concurrency models.

### 23.4. Tenant fairness tests

Pair a heavy-load tenant with a quiet tenant and verify the quiet tenant meets SLOs under fairness policies.

### 23.5. Dependency failure tests

Simulate slow downstreams, timeouts, retries, open circuit breakers, and cancellations, confirming aggregate external calls stay within budget.

### 23.6. Regression tests

Re-run workload corpora whenever compiler/runtime versions or limit profiles change to catch unexpected usage shifts.

## 24. Common mistakes

1. **Capping only source bytes:** tiny source can trigger massive computation.
2. **Relying solely on timeouts:** executions can exhaust memory before timing out.
3. **Omitting nesting limits:** parsers and visitors hit stack overflows.
4. **Capping only individual loops:** nested loops still multiply total work.
5. **Retrying without an aggregate budget:** multi-layer retries amplify load.
6. **Unbounded queues:** backlogs grow memory indefinitely.
7. **Uncapped fan-out:** one workflow spawns massive child task trees.
8. **Using one global quota:** noisy tenants starve smaller tenants.
9. **Uncapped caches without eviction:** caches turn into memory leaks.
10. **Not propagating deadlines:** downstreams keep burning resources after caller timeouts.
11. **Measuring only averages:** tail latency and worst cases stay hidden.
12. **Ignoring decompressed sizes:** small compressed inputs unpack into memory bombs.
13. **Letting programs raise their own budgets:** DSL authors bypass host policy.
14. **Blurring permanent and temporary limit errors:** clients retry hopelessly or quit prematurely.
15. **Failing to release resources on cancellation:** timeouts leave workers and connections pinned.
16. **Trusting only DSL-level counters:** native and plugin allocations escape accounting.
17. **Skipping concurrent quota tests:** race conditions let clients exceed caps.
18. **Omitting profile versions:** behavior changes become impossible to audit.

## 25. Workflow for designing scale limits

A systematic rollout:

1. **Classify workloads:** editor, compilation, interactive runtime, batch, workflow, and untrusted execution.
2. **Build a resource model:** source bytes, AST nodes, CPU, memory, time, I/O, concurrency, and storage.
3. **Define scopes:** per file, program, execution, principal, tenant, worker, and cluster.
4. **Select mechanisms:** hard limits, warnings, quotas, budgets, rate limits, and concurrency caps.
5. **Establish platform maximums:** protect capacity and security boundaries.
6. **Design tenant/workload profiles:** allocate fairly across tiers.
7. **Limit parser/compiler:** source size, tokens, nesting, dependency graphs, and compile time.
8. **Limit runtime:** fuel, CPU, wall-clock, memory, loops, recursion, and result sizes.
9. **Limit I/O:** network, database, filesystem, plugins, retries, and fan-out.
10. **Design queues/backpressure:** bounded queues, admission control, cancellation, and load shedding.
11. **Propagate budgets:** share deadlines and aggregate caps across child tasks.
12. **Define limit errors:** reason codes, retryability, source spans, and cleanup guarantees.
13. **Instrument observability:** usage metrics, percentiles, limit events, and alerts.
14. **Plan capacity:** benchmarks, stress tests, soak tests, and headroom.
15. **Test boundaries:** thresholds, races, fairness, cancellation, and dependency failures.
16. **Version profiles:** bind profile versions to compile/execution records.
17. **Tune from data:** adjust thresholds carefully and monitor impact.

Start with conservative safe profiles, measure real representative workloads, and tune limits against actual capacity and SLOs. Never blindly raise every cap merely to silence quota errors—investigate why usage grew and verify capacity first.

## 26. Conclusion

Scale limits in a DSL govern input sizes, program complexity, compile/evaluation costs, memory, loops, payloads, concurrency, and external resources. Resilient architectures layer hard limits, warning thresholds, quotas, per-execution budgets, rate limits, and concurrency caps at the appropriate boundaries.

Every limit requires clear scope, units, precedence, versioning, and breach behavior. Runtimes must propagate deadlines and budgets into child tasks, cancel work cleanly, release resources, and emit actionable diagnostics. Per-tenant fairness, bounded queues, backpressure, observability, and load testing sustain service quality under heavy load—letting DSLs support demanding workloads safely and equitably.
