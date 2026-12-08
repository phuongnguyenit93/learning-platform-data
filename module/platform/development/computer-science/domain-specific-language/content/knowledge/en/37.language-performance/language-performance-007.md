# Runtime Performance

**Runtime performance** describes the speed and resource consumption of a program while executing. For a DSL, runtime performance does not depend solely on syntax or source size. It also depends on how the DSL is parsed, compiled, or interpreted, how the runtime represents the program, how host functions are invoked, memory management, work scheduling, and interactions with external systems.

A DSL can be effortless to write yet yield slow programs if every expression is re-interpreted repeatedly, every property access triggers a dynamic lookup, or the runtime allocates excessive temporary objects. Conversely, a DSL can offer high-level abstractions while executing fast when the compiler optimizes expressions, the runtime uses suitable data structures, and integration boundaries are cleanly designed.

For example, a query DSL might express:

~~~text
query ActiveCustomers {
    from customers
    where status == "ACTIVE"
    and lastOrderDate >= date("2026-01-01")
    select id, name, totalSpent
}
~~~

Performance depends on how the query engine filters data, uses indices, evaluates predicates, builds results, and streams data across runtime layers. The same logical program can exhibit vastly different runtimes between a naive interpreter and an optimized execution plan.

## 1. Understanding runtime performance

Runtime performance encompasses multiple attributes. You cannot judge a system as fast or slow from a single execution-time number.

Commonly tracked metrics:

| Metric | Meaning |
|---|---|
| Latency | Time to complete a single operation |
| Throughput | Number of operations completed per unit of time |
| CPU utilization | Level of CPU usage |
| Memory footprint | Amount of memory actively used |
| Allocation rate | Rate at which new objects or memory regions are created |
| GC pause | Time program execution pauses for garbage collection |
| I/O wait | Time spent waiting on disk, network, or devices |
| Contention | Time spent waiting on locks or shared resources |
| Startup time | Time from launch until ready to serve |
| Tail latency | Latency at upper percentiles such as p95 or p99 |

### 1.1. Latency and throughput

Latency measures the duration of one request. Throughput measures how many requests the system processes over a given interval.

A runtime may achieve low latency for a single request yet suffer severe throughput collapse under concurrency due to lock contention or connection-pool limits.

### 1.2. Average vs. percentiles

Average latency hides extreme slow requests. For example, most requests may take 10 ms while a few take several seconds. For interactive systems, p95 and p99 better reflect experience at the distribution tail.

### 1.3. Startup vs. steady state

A runtime may require startup time to load modules, parse DSLs, compile expressions, build connection pools, or warm caches. Startup performance and steady-state performance must be measured separately.

### 1.4. DSL performance vs. host performance

A DSL embedded in a host application spends time in its parser, evaluator, or runtime bridge. Yet total latency may be dominated by databases, networks, filesystems, or external services.

When measuring, separate DSL engine time from host application and dependency time.

## 2. DSL execution stages

A DSL typically passes through several stages before and during runtime:

~~~text
DSL source
    |
    v
Lexing and parsing
    |
    v
AST / Intermediate representation
    |
    v
Semantic analysis
    |
    v
Compile or prepare
    |
    v
Runtime execution
    |
    v
Host APIs / External systems
~~~

Each stage carries its own cost.

### 2.1. Parse time

The parser turns source into syntactic structure. If an application re-parses the same DSL file on every request, parse time becomes substantial overhead.

### 2.2. Semantic analysis

The compiler may resolve names, check types, resolve overloads, check permissions, or build symbol tables. Most of this work should happen before runtime whenever information is statically available.

### 2.3. Preparation and compilation

The runtime can lower ASTs into bytecode, instruction sequences, or execution plans. Preparation costs amortize across many runs when programs are reused.

### 2.4. Runtime execution

The execution engine decodes instructions, evaluates expressions, invokes functions, manipulates data, and emits outputs. This is the primary optimization target when a program runs repeatedly.

### 2.5. Host integration

DSLs frequently call host application APIs. Type conversion, reflection, serialization, context switching, and network calls can outweigh DSL evaluation itself.

## 3. Interpreters, bytecode, and native compilation

Execution strategies directly dictate runtime performance and complexity.

### 3.1. Tree-walking interpreters

A tree-walking interpreter traverses the AST and executes node by node:

~~~text
BinaryExpression
├── Identifier("price")
├── Operator("+")
└── Literal(10)
~~~

During execution, the evaluator evaluates both operands and applies addition.

Advantages:

- Easy to build and debug.
- AST stays close to source structure.
- Well-suited for small or infrequently executed DSLs.

Limitations:

- Every node can trigger an evaluator call.
- Repeated dispatch branching and runtime type checks.
- Pointer-heavy AST layouts cause pointer chasing.
- Harder to apply instruction-level optimizations.

### 3.2. Bytecode interpreters

The compiler translates the AST into a linear instruction sequence:

~~~text
LOAD_LOCAL 0
LOAD_CONST 10
ADD
RETURN
~~~

Bytecode is more compact than ASTs, cuts dispatch overhead, and caches cleanly. The interpreter still executes instructions, yet linear layouts are more friendly to instruction caches.

### 3.3. Register-based vs. stack-based VMs

Stack VMs operate on an operand stack:

~~~text
PUSH 5
PUSH 7
ADD
~~~

Register VMs use slots or virtual registers:

~~~text
LOAD r0, 5
LOAD r1, 7
ADD r2, r0, r1
~~~

Stack VMs simplify compilers. Register VMs can reduce instruction counts at the cost of more complex instruction encoding and register allocation. Actual performance depends on workload and implementation.

### 3.4. Native compilation

The compiler emits machine code or host-language source compiled via an existing toolchain. This yields fast code at the cost of longer compilation, toolchain dependencies, and harder debugging.

### 3.5. JIT compilation

A just-in-time compiler compiles portions of a program at runtime. Runtimes can start interpreting and compile frequently executed hot paths.

JIT accelerates steady-state execution but introduces warm-up latency, profiling cost, and code-cache management. For single-shot programs, JIT overhead can exceed its benefit.

### 3.6. Choosing an execution strategy

| Workload | Suitable Strategy |
|---|---|
| Small DSL, rarely executed | Simple interpreter |
| Rules evaluated repeatedly | Bytecode or compiled expressions |
| Heavy query workloads | Execution plans and operator specialization |
| Long-lived scripts, clear hot paths | JIT or native compilation |
| Declarative configuration | Parse once into an immutable model |

No strategy fits every DSL. Measure startup, warm-up, throughput, memory, and engineering cost.

## 4. Dispatch overhead and instruction representation

Interpreters select behavior for every node or instruction. Expensive dispatch slows programs performing many tiny operations.

### 4.1. Virtual dispatch

If each AST node is an object with its own `evaluate` method, the runtime executes many virtual calls. On simple expressions, dispatch overhead can rival the computation itself.

### 4.2. Opcode dispatch

A bytecode interpreter may loop over opcodes with a `switch`:

~~~text
while (running) {
    instruction = code[programCounter]
    switch instruction.opcode:
        case LOAD_CONST:
            ...
        case ADD:
            ...
        case CALL:
            ...
}
~~~

This is conceptual; real implementations may use computed dispatch, threaded code, or related techniques depending on the host language.

### 4.3. Instruction fusion

Common instruction sequences can merge into a single composite instruction—for instance, loading a local and comparing in one specialized operation. Fusion cuts dispatch steps and intermediate values.

### 4.4. Superinstructions

A superinstruction represents a frequent pattern of multiple primitive instructions. Pre-defining common patterns reduces interpreter loop overhead.

### 4.5. Trade-offs

Too many specialized opcodes bloat the interpreter and strain the instruction cache. Introduce specializations only when backed by meaningful profiles and benchmarks.

## 5. Expression optimization

DSL expressions often execute repeatedly. Compilers can optimize them prior to runtime execution.

### 5.1. Constant folding

Pure constant expressions evaluate at compile time:

~~~text
timeout = 2 * 30 seconds
~~~

The compiler replaces the expression with `60 seconds`.

### 5.2. Constant propagation

When the compiler proves a variable holds a constant over a region, reads can be replaced by the known value.

### 5.3. Dead code elimination

Unreachable branches can be dropped:

~~~text
if false {
    performExpensiveOperation()
}
~~~

Removal is valid only when the compiler proves no required side effects are lost.

### 5.4. Common subexpression elimination

When a pure expression evaluates repeatedly over identical inputs, compute it once and reuse the result:

~~~text
tax = price * taxRate
total = price + price * taxRate
~~~

`price * taxRate` can be reused whenever semantics and mutability allow.

### 5.5. Short-circuit evaluation

For `AND` and `OR`, the runtime stops as soon as the outcome is determined:

~~~text
isAuthorized && hasRequiredRole
~~~

If `isAuthorized` is false, the right-hand side is skipped. DSLs must specify short-circuit and side-effect rules clearly so authors do not rely on unguaranteed evaluation order.

### 5.6. Expression specialization

When an expression is type-checked and operand types stay fixed, the runtime can use type-specific operations instead of dynamic type checks every evaluation.

### 5.7. Purity and optimization

Compilers may remove, merge, or hoist expressions only when semantics permit. Functions reading clocks, calling the network, or mutating state are not pure.

## 6. Type systems and performance

Type information helps compilers emit faster code.

### 6.1. Static typing

With static typing, the compiler knows expression types ahead of execution, enabling specific operators, compact data layouts, and direct call bindings.

### 6.2. Dynamic typing

Dynamic typing lets variables hold diverse value types, forcing runtime type checks and dynamic dispatch. This adds flexibility at a performance cost.

### 6.3. Type inference

Type inference deduces types from usage and values, preserving concise syntax while still providing static type facts for optimization.

### 6.4. Boxing and unboxing

Primitives like integers may be boxed into objects to pass through generic APIs. Boxing creates allocations and GC pressure; unboxing adds checks and conversions.

### 6.5. Specialized collections

Collections specialized for integers or floating-point values store elements contiguously, avoiding per-element object allocations compared to generic collections.

### 6.6. Type stability

Expressions with stable output types optimize far better than expressions returning shifting unrelated types. DSLs can support type annotations or inference to encourage type stability.

## 7. Function calls and host interop

Calling functions costs substantially more than primitive operations, especially across reflection or runtime boundaries.

### 7.1. Function calls in a DSL

A function call may involve:

1. Resolving the function name.
2. Selecting the matching overload.
3. Evaluating arguments.
4. Converting types.
5. Creating a call frame or context.
6. Executing the function.
7. Converting the return value back into a DSL value.

If resolution and signature checks repeat per call, cache resolved call targets during program preparation.

### 7.2. Reflection

Reflection lets DSLs invoke host application methods dynamically, yet method lookup, access checks, and argument marshaling are expensive.

Resolve methods once during compilation or binding initialization, then invoke via prepared call handles or adapters.

### 7.3. Generated adapters

A generated adapter is a pre-generated bridge converting DSL values to host types and back. It outperforms generic reflection and surfaces signature errors earlier.

### 7.4. Boundary crossing

Each crossing between DSL runtime and host runtime can incur:

- Boxing/unboxing.
- Object allocation.
- Thread context switches.
- Exception translation.
- Serialization.
- Security checks.

Reducing boundary crossings frequently yields greater speedups than micro-optimizing expressions inside the DSL.

### 7.5. Batch APIs

Rather than calling a host API per item, batch multiple items together:

~~~text
for item in items {
    host.save(item)
}
~~~

When the host offers bulk APIs, a single batched call slashes call overhead, locks, and network round trips.

### 7.6. Async interop

When host APIs return futures or promises, the DSL runtime must define awaiting, cancellation propagation, and exception handling. Never block threads merely waiting on asynchronous I/O.

## 8. Memory allocation and object lifetimes

High allocation rates raise CPU consumption and garbage collection frequency.

### 8.1. Temporary objects

An expression evaluator may allocate intermediate objects at each operation:

~~~text
value = add(
    multiply(a, b),
    multiply(c, d)
)
~~~

If every intermediate value is heap-allocated, allocations explode inside large loops.

### 8.2. Object reuse

Objects like parser contexts, execution frames, or buffers can be reused when ownership and concurrency are strictly controlled.

### 8.3. Escape analysis

Compilers can determine whether an object stays local to a method or expression. When safe, the runtime avoids heap allocation or applies scalar replacement.

### 8.4. Arena and region allocation

For data sharing a clear lifetime, arena allocators allocate objects in one region and reclaim the whole region together, cutting per-object overhead provided references never escape region lifetime.

### 8.5. Buffer pooling

Buffer pooling helps repeated serialization or I/O. Cap pool sizes and guard against retaining oversized buffers from outlier requests.

### 8.6. Object retention

Caches or closures can accidentally keep large objects alive longer than needed. Memory leaks in managed runtimes stem from reachable references rather than forgotten `free` calls.

## 9. Garbage collection

Garbage collectors automatically reclaim unreachable objects, reducing manual memory bugs while incurring CPU cost and potential pauses.

### 9.1. Allocation pressure

High volumes of short-lived objects increase GC work. DSL runtimes allocate AST nodes, value wrappers, argument arrays, maps, strings, and execution contexts.

### 9.2. Generational collection

Generational GCs leverage the observation that most objects die young. Young objects are collected frequently; long-lived objects promote to older regions.

### 9.3. Pause times

Stop-the-world pauses spike tail latency. Concurrent collectors reduce pauses by shifting work onto concurrent threads, often using extra CPU or memory.

### 9.4. Heap sizing

Too small a heap triggers constant GC; too large a heap raises footprint and certain collection phase durations. Size heaps using representative workloads.

### 9.5. GC metrics

Monitor allocation rate, collection count, pause durations, heap occupancy, and promotion rate. No single metric explains GC behavior alone.

### 9.6. Target the biggest allocations

Use an allocation profiler to spot dominant object types first. Optimize high-impact allocations rather than rewriting the runtime on speculation.

## 10. Data structures and memory layout

Data structure selection governs memory accesses, allocations, and operation complexity.

### 10.1. Arrays vs. linked structures

Arrays store elements contiguously, enabling fast indexed access and cache locality. Linked lists require traversing nodes, causing pointer chasing.

For instruction streams or constant pools, arrays typically outperform linked nodes when traversal is sequential.

### 10.2. Hash maps and symbol tables

Symbol tables map variable or function names to slots, IDs, or metadata. Hash maps give fast average lookup, yet string-keyed lookups on every execution step add overhead.

Resolve identifiers to slot indices during compilation for direct runtime indexing.

### 10.3. Dense identifiers

Instead of keeping string names in every instruction, assign integer IDs:

~~~text
symbol "customerId" -> slot 4
symbol "total"      -> slot 5
~~~

Runtime reads slots directly and needs symbol names only for diagnostics.

### 10.4. Cache locality

CPU caches perform best when accessed data sits close together in space and time. Linear, compact representations reduce cache misses compared to scattered heap objects.

### 10.5. Data-oriented design

Data-oriented design starts from how workloads access data and picks matching layouts. For example, reading one field across thousands of records favors columnar layouts over separate per-record objects.

### 10.6. Immutable data

Immutable ASTs, compiled plans, and metadata can be shared across concurrent executions without read locks, cutting contention and simplifying concurrency.

## 11. Caching in the DSL runtime

Caching avoids repeating expensive work, provided keys, lifetimes, invalidation, and memory bounds are clear.

### 11.1. Parse caches

When multiple requests share DSL source, cache parsed representations by source identity and content hash.

### 11.2. Compiled program caches

Compiled programs can be reused repeatedly. Keys must capture source revision, compiler version, options, imported module versions, and code-generation configuration.

### 11.3. Function binding caches

Cache resolved host methods at call sites to eliminate reflection lookups on subsequent calls.

### 11.4. Constant and metadata caches

Static metadata such as schemas, field mappings, and enum tables can be cached in appropriate scopes.

### 11.5. Result caches

Caching function or query results is safe only when inputs and dependencies are explicit, no hidden state affects outputs, and invalidation semantics are well defined.

### 11.6. Cache invalidation

Caches go stale when source, policies, schemas, or external data change. Strategies include:

- Versioned keys: new versions map to new keys.
- Time-to-live: entries expire after a fixed duration.
- Explicit invalidation: change events evict affected entries.
- Bounded caches: cap entries with eviction policies.

### 11.7. Cache stampedes

When a popular entry expires, concurrent requests may recompute it simultaneously. Single-flight or request coalescing computes once while waiters share the result.

### 11.8. Cache memory budgets

Bound caches by entry count or byte weight. Unbounded caches grow heap indefinitely and aggravate GC.

## 12. Concurrency and parallel execution

Concurrency overlaps progress across tasks; parallelism executes multiple tasks simultaneously across cores.

### 12.1. Thread per request

One thread per request is simple to reason about, but consumes significant stack memory and context switches at high concurrency.

### 12.2. Thread pools

Thread pools reuse worker threads and bound concurrency. Pools that are too small build long queues; pools that are too large cause CPU oversubscription and contention.

### 12.3. Work stealing

Idle workers pull tasks from busy workers' queues. Work stealing fits fine-grained tasks and branching graphs when task granularity and scheduling overhead are balanced.

### 12.4. Parallel map

A DSL may provide parallel collection transforms:

~~~text
results = parallelMap(records) {
    calculateScore(record)
}
~~~

`parallelMap` helps only when per-element work exceeds scheduling overhead and elements process independently.

### 12.5. Race conditions

When workers mutate shared state, results depend on execution order. DSLs must define shared-state semantics, synchronization, and side-effect rules.

### 12.6. Lock contention

A global lock on symbol tables, caches, or registries becomes a bottleneck. Use immutable snapshots, partitioned locks, concurrent collections, or minimal critical sections.

### 12.7. False sharing

Threads updating distinct variables residing on the same CPU cache line trigger cache-coherence traffic. This low-level layout issue usually requires specialized profiling to diagnose.

### 12.8. Determinism

Parallel execution alters completion order. Where deterministic output is required, gather results in input order or apply deterministic reductions.

### 12.9. Backpressure

Producers must not enqueue tasks infinitely faster than consumers process them. Cap queues and define wait, reject, or throttle policies.

## 13. Asynchronous execution and I/O

Many DSL programs spend most of their time waiting on networks, databases, or files. Asynchronous I/O avoids tying up threads while waiting.

### 13.1. Blocking I/O

In blocking I/O, a thread invokes an API and blocks until completion or timeout. Simple, yet thread counts scale directly with concurrent waiting requests.

### 13.2. Non-blocking I/O

Non-blocking I/O registers callbacks or continuations when data arrives. One thread manages many connections at the cost of more complex control flow and error propagation.

### 13.3. Futures and promises

Futures represent eventual results. DSLs can await futures or compose independent async calls concurrently.

### 13.4. Structured concurrency

Structured concurrency scopes child tasks to a parent lifetime. When the scope completes or cancels, remaining child tasks are canceled and awaited per policy.

### 13.5. Cancellation

Propagate cancellation through the DSL runtime down to host APIs. Leaving downstream network requests running after caller cancellation wastes capacity and causes unwanted side effects.

### 13.6. I/O batching

Grouping small I/O calls into batches cuts round trips, though overly large batches raise memory, latency, and retry scope.

### 13.7. Connection reuse

Reusing connections or sessions eliminates repeated handshakes and setup overhead. Bound pools and evict stale connections.

## 14. Query execution and data processing

Query and transformation DSLs compile to execution plans composed of operators.

### 14.1. Operator pipelines

~~~text
Source
  |
  v
Filter
  |
  v
Map
  |
  v
Aggregate
  |
  v
Sink
~~~

Operator ordering determines how many records flow through intermediate stages.

### 14.2. Filter pushdown

When data sources support filtering, push predicates close to storage to minimize data transferred.

### 14.3. Projection pushdown

Reading only required fields cuts I/O and memory. If a DSL uses only `id` and `status`, avoid loading wide records with unused blobs.

### 14.4. Join strategies

Nested-loop joins suit small sets. Hash joins or sort-merge joins typically scale better on large datasets under appropriate conditions.

### 14.5. Indices

Indices locate records by key or predicate far faster than full scans. Choose indices for real workloads while weighing update and storage costs.

### 14.6. Streaming vs. materialization

Streaming processes records incrementally or in small batches; materialization holds whole intermediate sets in memory. Streaming cuts footprint while requiring backpressure and lifetime care.

### 14.7. Cardinality estimation

Optimizers estimate row counts per operator to pick plans. Poor estimates yield suboptimal join strategies or memory sizing.

### 14.8. Lazy evaluation

Lazy evaluation defers computation until demanded, skipping unused branches while potentially shifting latency to access time and holding resources longer.

## 15. Startup performance and warm-up

Startup time matters for CLI DSLs, serverless functions, plugin hosts, and short-lived processes.

### 15.1. Startup costs

Startup typically involves:

- Loading runtime and dependencies.
- Scanning modules or plugins.
- Parsing DSLs.
- Resolving symbols and schemas.
- Compiling expressions.
- Initializing caches.
- Building connection pools.
- Loading certificates or secrets.

### 15.2. Eager vs. lazy initialization

Eager initialization prepares resources upfront—making the first request fast at the expense of longer startup and potentially unused resources.

Lazy initialization defers creation until first use, speeding startup while adding latency to the first request.

### 15.3. Warm-up

JIT runtimes require warm-up runs to compile hot paths. Benchmarks must isolate warm-up from steady-state measurements and match deployment behavior.

### 15.4. Precompilation

Parsing and compiling DSLs ahead of deployment lets runtimes load precompiled artifacts quickly, provided compiler/runtime versions match.

### 15.5. Lazy module loading

Loading modules only when referenced cuts startup and memory. Synchronize concurrent loads so multiple requests do not load the same module redundantly.

## 16. Profiling and finding bottlenecks

Profiling reveals where the runtime spends time and resources.

### 16.1. CPU profiling

CPU profilers pinpoint hot methods, functions, or instructions. Sampling profilers keep measurement overhead low.

### 16.2. Allocation profiling

Allocation profilers reveal where objects are created and which types dominate memory—essential when GC pressure spikes.

### 16.3. Heap profiling

Heap snapshots identify retained objects, reference chains, and memory-heavy graphs.

### 16.4. Lock profiling

Lock profilers identify threads waiting on locks and contended monitors, guiding partitioning or ownership fixes.

### 16.5. I/O profiling

Measure DNS, connect, TLS handshake, database queries, file I/O, and remote APIs.

### 16.6. Flame graphs

Flame graphs aggregate stack samples by proportion. Wide frames indicate high sample share; they do not show chronological request timelines.

### 16.7. Distributed tracing

Tracing stitches spans across services, clarifying whether slowness sits inside the DSL engine or external dependencies.

### 16.8. Instrumentation overhead

Profilers, tracing, and logging alter runtime behavior. Measure overhead and tune sampling or detail levels appropriately.

## 17. Runtime benchmarking

Benchmarks compare implementations and validate performance changes.

### 17.1. Microbenchmarks

Microbenchmarks isolate tiny operations like expression evaluation or symbol lookup. They expose per-operation overhead yet are sensitive to JIT, dead-code elimination, and CPU caches.

### 17.2. Macrobenchmarks

Macrobenchmarks execute realistic flows: parsing, compiling, executing, calling host APIs, and processing data.

### 17.3. Representative workloads

Benchmarks must mirror reality across:

- DSL program sizes.
- Execution counts.
- Variable and function-call counts.
- Dataset sizes.
- Cache hit/miss ratios.
- Concurrency levels.
- CPU vs. I/O balance.

### 17.4. Warm-up and iterations

Warm up sufficiently before measuring multiple iterations. Report medians and percentiles rather than single runs.

### 17.5. Dead-code elimination

Compilers eliminate computations whose outputs go unused. Consume results or use harness blackholes so benchmarks measure real work.

### 17.6. Environment control

Record CPU model, memory, OS, runtime version, power profile, background load, and configuration. Uncontrolled environments invalidate comparisons.

### 17.7. Benchmark correctness

A faster implementation yielding different results is not a valid optimization. Verify semantic equivalence before comparing timings.

## 18. Understanding and optimizing tail latency

Tail latency reflects the slowest requests across large request volumes.

### 18.1. Sources of tail latency

Tail latency spikes from GC pauses, queueing, lock contention, cache misses, DNS lookups, connection establishment, slow queries, or retries.

### 18.2. Queueing

When arrival rates outpace processing capacity, requests wait in queues. Even with constant service time, total latency climbs.

### 18.3. Bounded queues

Unbounded queues accumulate excessive requests, bloat memory, and prolong recovery after overload. Bounded queues enforce backpressure or early rejection.

### 18.4. Deadlines

Requests need end-to-end deadlines. Continuing downstream work past a deadline wastes resources.

### 18.5. Hedged requests

For safely retryable read operations, sending a duplicate request to another replica after a threshold delay can curb tail latency—provided redundant requests are canceled once one succeeds and extra load is accounted for.

## 19. Performance contracts for DSLs

A DSL can express performance expectations enforced by the runtime or compiler.

Example:

~~~text
execution "pricing-rule" {
    maxDuration = 50ms
    maxMemory = 16MB
    maxCallDepth = 64
    maxIterations = 10000
}
~~~

Limits can be enforced at compile time, runtime, or both.

### 19.1. Execution budgets

Execution budgets cap CPU steps, instructions, memory, recursion depth, or time, protecting host applications from runaway scripts.

### 19.2. Cancellation and timeouts

Timeouts must trigger real cancellation when supported. Merely abandoning waiters while background computation continues fails to reclaim resources.

### 19.3. Per-tenant quotas

Multi-tenant runtimes cap concurrency, CPU budgets, or request rates per tenant so one tenant cannot monopolize shared capacity.

### 19.4. Fair scheduling

Schedulers distribute CPU time across tenants or task classes. Fairness prevents starvation, sometimes trading away peak single-workload throughput.

### 19.5. Resource accounting

Define clear units: wall-clock time, CPU time, instruction counts, allocated bytes, or host-call counts—each capturing distinct costs.

## 20. Safe runtime optimization

Performance must never compromise semantics, security, or observability.

### 20.1. Preserve semantics

Constant folding, expression reordering, and parallelization are valid only when preserving promised DSL results and side effects.

### 20.2. Bound caches

Unbounded caches exhaust memory. Every cache needs an owner, capacity limit, invalidation rule, and metrics.

### 20.3. Avoid arbitrary mutable object sharing

Shared objects across threads must be immutable or properly synchronized. Reusing mutable objects without clear ownership creates data races.

### 20.4. Preserve security checks

Never bypass authorization, tenant isolation, or input validation for speed. Cache security decisions only with accurate keys, scopes, and invalidation.

### 20.5. Never optimize from a single benchmark

A change accelerating one microbenchmark can inflate memory, startup, or tail latency elsewhere. Test multiple representative scenarios.

## 21. Runtime performance across DSL types

Different DSL categories have distinct hot paths and bottlenecks.

### 21.1. Rule DSLs

Rule engines evaluate many conditions across many records. Performance depends on:

- Rule and condition counts.
- Data indexing and rule matching algorithms.
- Ordering and priorities.
- Short-circuiting.
- State and activation management.
- Host function call counts.

Normalizing or indexing fields shared across rules avoids repeated lookups.

### 21.2. Query DSLs

Query DSLs hinge on execution plans, indices, joins, filter pushdowns, projections, cardinality, and network round trips. Optimize via query plans and row counts rather than merely counting DSL expressions.

### 21.3. Workflow DSLs

Workflows spend most time awaiting I/O, messages, or timers. Focus on scheduling, persistence, queues, retries, state serialization, and crash recovery.

### 21.4. Template DSLs

Template engines render large text volumes. Hot paths involve variable lookup, escaping, helper calls, partial inclusion, and string allocation. Compile templates once and reuse them.

### 21.5. Build DSLs

Build DSLs manage task graphs, incremental execution, dependency resolution, caching, and parallel scheduling. Runtime performance shows in total build time, task durations, and cache reuse.

### 21.6. Configuration DSLs

Configuration DSLs parse and validate at startup. Parsing once into immutable models with lazy resource creation cuts startup time and memory.

## 22. Incremental execution

Incremental execution recomputes only parts affected by changed inputs.

### 22.1. Dependency graphs

Compilers or build engines build graphs linking inputs, expressions, tasks, and outputs. When a node changes, downstream affected nodes re-run.

### 22.2. Change detection

Change detection uses timestamps, content hashes, versions, or explicit events. Timestamps are fast yet unreliable; hashes are accurate at higher CPU read cost.

### 22.3. Fine-grained invalidation

Editing one module should avoid recompiling the entire program, provided dependency tracking prevents stale results.

### 22.4. Incremental state

Runtimes can persist intermediate state across runs, versioned and invalidated whenever schemas or semantics change.

### 22.5. Trade-offs

Incremental execution reduces computation at the cost of dependency tracking, cache, and invalidation complexity. For tiny programs, full re-execution is simpler and fast enough.

## 23. Compilation caches and code caches

Runtimes can cache compiled representations for reuse.

### 23.1. Complete cache keys

Keys must reflect every factor altering compiled output:

- DSL source content or revision.
- Language/compiler version.
- Compiler options.
- Imported module versions.
- Host API signatures.
- Type schemas.
- Target runtime or architecture if relevant.

Omitting any factor risks loading incompatible compiled programs.

### 23.2. Cache persistence

In-memory caches vanish on restart. Disk or remote caches preserve warmup across restarts, requiring versioning, integrity checks, and access control.

### 23.3. Cache warm-up

Precompile critical programs during deployment or startup, balancing startup time against readiness timing.

### 23.4. Code cache eviction

JIT code and compiled programs consume memory. Cap caches, monitor hit rates, and evict cold or invalid entries.

## 24. Runtime isolation and multi-tenancy

A runtime often executes programs from multiple tenants or teams, pairing performance with isolation.

### 24.1. Shared runtimes

Shared runtimes save memory and startup by running programs in one engine, though tenants compete for CPU, memory, thread pools, and caches.

### 24.2. Isolated runtimes

Isolated runtimes dedicate processes or workers per tenant—stronger isolation at higher memory, startup, and operational cost.

### 24.3. Per-tenant quotas

Cap CPU time, memory, concurrent executions, host calls, and queue depths per tenant.

### 24.4. Noisy neighbors

One tenant running heavy loops or traffic bursts can degrade latency for others. Fair schedulers, bounded queues, and quotas contain blast radius.

### 24.5. Cache isolation

Partition tenant-specific cached data by explicit tenant keys. Never share unpartitioned keys when outcomes depend on tenant context.

### 24.6. Resource leaks

Ensure cancellation and cleanup close execution contexts, streams, transactions, connections, and temporary files after completion or errors.

## 25. Controlling loops and recursion

DSLs allowing loops or recursion need bounds to prevent infinite execution.

### 25.1. Loop bounds

Cap iteration counts or instruction budgets:

~~~text
execution {
    maxIterations = 10000
    maxInstructions = 500000
}
~~~

### 25.2. Recursion depth

Deep recursion triggers stack overflows. Cap call depth or convert tail recursion into loops where supported.

### 25.3. Infinite loop detection

Instruction budgets or deadlines stop non-terminating loops reliably. Exact state-cycle detection is complex and cannot be relied upon universally.

### 25.4. Cooperative cancellation

Long-running loops must check cancellation at safe points. External timeouts alone do not stop computation if threads never observe cancellation.

### 25.5. Error semantics

When exceeding budgets, emit specific errors like instruction-limit exceeded or deadline exceeded. Never return partial outputs disguised as complete success.

## 26. String processing and serialization

DSLs manipulate names, paths, JSON, XML, and text templates. String work drives heavy allocation and copying.

### 26.1. Repeated concatenation

Concatenating strings in loops creates many intermediate objects. Use builders or buffers to cut allocations and copies.

### 26.2. Encodings

Converting between UTF-8, UTF-16, and other encodings costs CPU. Avoid redundant encode/decode cycles across internal layers.

### 26.3. JSON and XML

Streaming parsers read huge documents without materializing full trees. DOM trees ease manipulation at the cost of much higher memory footprints.

### 26.4. Schema-aware serialization

With static schemas, serializers use compiled field indices and types rather than dynamic name lookups.

### 26.5. Buffer sizing

Undersized buffers trigger frequent resizing and copying; oversized buffers waste memory. Size buffers according to realistic payload distributions.

## 27. Performance testing and regression tracking

Monitor performance continuously across runtime releases, not only during initial development.

### 27.1. Baselines

Maintain baselines for startup, parsing, compiling, execution, memory, and throughput on standard workloads.

### 27.2. Regression thresholds

Alert when latencies or allocations cross thresholds calibrated for benchmark noise and environment variance.

### 27.3. Separate test suites

Keep microbenchmarks, integration benchmarks, and end-to-end benchmarks separate; each answers different questions.

### 27.4. Compare distributions

Compare medians, p95, p99, and throughput rather than single runs or bare averages.

### 27.5. Track memory

Monitor peak heap, allocation rate, retained heap, and GC pauses. A faster release that doubles memory usage may break constrained deployments.

### 27.6. Performance budgets

Enforce explicit budgets on key operations—such as startup caps, p95 evaluation limits, or per-evaluation allocation ceilings.

## 28. Systematic runtime optimization workflow

A disciplined optimization workflow starts with clear goals and measurements:

1. Identify the user-visible symptom or resource constraint.
2. Select representative workloads and relevant metrics.
3. Capture a baseline in a stable environment.
4. Profile to locate the actual bottleneck.
5. Formulate root cause and optimization hypothesis.
6. Apply a single scoped change.
7. Verify semantics and correctness.
8. Re-benchmark on identical workloads.
9. Compare latency, throughput, memory, and startup.
10. Monitor regressions post-release.

### 28.1. Amdahl's law

Amdahl's law bounds overall speedup when optimizing only part of a program. If the optimized portion represents a small fraction of total time, even dramatic local speedups barely move overall latency.

~~~text
Speedup = 1 / ((1 - P) + P / S)
~~~

Where `P` is the fraction of execution time improved and `S` is the speedup factor of that portion.

### 28.2. Example

If parsing accounts for 5% of request time, making the parser 10x faster trims total latency slightly. If 70% of time waits on databases, optimizing the expression evaluator yields minimal end-to-end impact.

### 28.3. Avoid premature optimization

Early optimization complicates code and raises maintenance costs. Prioritize clear semantics, simple representations, and solid instrumentation before profiling identifies real hotspots.

## 29. Example: optimizing a rule evaluator

Consider a DSL rule:

~~~text
rule EligibleCustomer {
    when customer.active
     and customer.balance >= 100
     and customer.region in allowedRegions
    then approve()
}
~~~

A naive evaluator performs:

1. Look up `customer` by name.
2. Look up field `active`.
3. Convert value to boolean.
4. Look up `balance`.
5. Convert balance to numeric.
6. Compare against `100`.
7. Look up `allowedRegions`.
8. Perform membership test.
9. Resolve function `approve`.
10. Invoke host function.

Across millions of runs, repeated lookups and conversions create substantial overhead.

### 29.1. Compile identifiers to slots

Resolve `customer.active` into a known field accessor or slot index during compilation instead of string lookups at runtime.

### 29.2. Specialize comparisons

If `balance` is typed as `Decimal`, emit specialized `Decimal` comparison avoiding dynamic type dispatch.

### 29.3. Short-circuit

When `customer.active` is false, skip reading `balance` and `allowedRegions`.

### 29.4. Precompute membership structures

If `allowedRegions` stays constant across evaluations, build a hash set once instead of scanning a list per evaluation.

### 29.5. Resolve call targets

When `approve` always targets the same host function, bind the call handle at prepare time instead of resolving names per call.

### 29.6. Measure results

Measure rule evaluations per second, latency percentiles, per-evaluation allocations, and compiled program memory. Retain specializations only when representative workloads confirm improvements.

## 30. Example: optimizing a query pipeline

DSL:

~~~text
query LargeOrders {
    from orders
    map enrichWithCustomer
    where total >= 10000
    select id, total, customerName
}
~~~

If `enrichWithCustomer` queries the database for every order, the query triggers N+1 queries.

An improved execution plan:

1. Push `total >= 10000` down to the orders source.
2. Project only needed `id`, `total`, and customer key fields.
3. Batch-load customer records.
4. Join in memory or at the database.
5. Materialize only selected fields.

~~~text
Orders source
    |
    v
Filter total >= 10000
    |
    v
Project required fields
    |
    v
Batch customer lookup
    |
    v
Join and select
    |
    v
Result stream
~~~

Speedup comes from eliminating round trips and shrinking processed data, not necessarily accelerating single expression evaluations.

## 31. Common mistakes

**Measuring only average latency.** Averages hide high p95/p99 spikes and request timeouts.

**Optimizing the parser when runtime is I/O-bound.** Profile the full flow to locate real bottlenecks.

**Re-parsing or recompiling on every request.** Prepare once and reuse representations whenever source is unchanged.

**Dynamic name resolution on hot paths.** Compile identifiers and function bindings into resolved references when semantics allow.

**Creating excessive temporary objects.** High allocation rates drive GC pressure; use allocation profilers to locate sources.

**Uncapped caches without invalidation.** Stale caches return wrong results and unbounded caches exhaust memory.

**Growing thread pools to cure everything.** Oversized pools raise context switches, contention, and downstream overload.

**Parallelizing tiny tasks.** Scheduling overhead exceeds per-task work.

**Unbounded retries.** Retries amplify failures and duplicate side effects.

**Using blocking I/O in small worker pools.** Threads stall on network waits and queues back up.

**Ignoring cancellation.** Tasks past deadlines still consume CPU, memory, and connections.

**Benchmarking without warm-up.** JIT, class loading, and cold caches skew results.

**Benchmarks ignoring return values.** Compilers optimize away unused computations.

**Trading correctness for speed.** Optimizations must preserve semantics, security, and side-effect guarantees.

## 32. Key takeaways

- Runtime performance encompasses latency, throughput, CPU, memory, allocations, GC, I/O, and tail latency.
- Separate parsing, semantic analysis, preparation, execution, and host integration when analyzing costs.
- Interpreters, bytecode VMs, native compilation, and JIT each trade startup, throughput, and complexity differently.
- Dispatch, function lookups, and boundary crossings often dominate hot-path overhead.
- Constant folding, propagation, dead-code elimination, and CSE cut runtime work when semantics allow.
- Static type info and specialized representations curb dynamic dispatch, boxing, and allocations.
- Object lifetimes, memory layout, and GC strongly affect latency and footprint.
- Caches require complete keys, invalidation, capacity caps, and metrics.
- Concurrency needs bounded queues, backpressure, cancellation, and clear shared-state semantics.
- Async I/O frees waiting threads while requiring future, cancellation, and resource-lifetime management.
- Query optimizers leverage filter/projection pushdown, indices, join strategies, and streaming.
- Measure startup, warm-up, and steady-state separately.
- Profiling exposes CPU, allocation, lock, I/O, and memory bottlenecks.
- Benchmarks demand representative workloads, warm-up, multiple iterations, and correctness validation.
- Performance budgets and resource quotas protect host applications and multi-tenant runtimes.
- Optimize from profiles, re-measure, and track regressions over time.

## 33. Self-check questions

1. Which metrics characterize runtime performance? Distinguish latency from throughput.
2. Why are p95 and p99 often more informative than average latency?
3. Distinguish parse time, compile time, startup time, and steady-state execution.
4. Compare tree-walking interpreters, bytecode VMs, and JIT compilation.
5. What trade-offs exist between stack VMs and register VMs?
6. What is dispatch overhead, and how does instruction fusion reduce it?
7. How do constant folding, dead-code elimination, and short-circuit evaluation improve performance?
8. How do type stability and specialized collections affect performance?
9. Why can reflection and host interop slow down runtime execution?
10. How do high allocation rates impact garbage collection?
11. How should cache keys and invalidation be designed?
12. Distinguish concurrency and parallelism. Why can an oversized thread pool hurt performance?
13. How do backpressure and bounded queues protect a runtime?
14. How does blocking I/O differ from non-blocking I/O?
15. How do filter pushdown and projection pushdown cut query costs?
16. What insights do CPU profilers, allocation profilers, and lock profilers provide?
17. How do microbenchmarks differ from macrobenchmarks?
18. What causes tail latency spikes?
19. How do performance budgets protect host applications and multi-tenant runtimes?
20. Propose a step-by-step plan to measure and optimize a slow rule evaluator.
