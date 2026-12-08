# Memory Usage

## 1. Memory usage in DSL performance

A Domain-Specific Language (DSL) often has multiple components consuming memory simultaneously: source text, tokens, abstract syntax trees (ASTs), symbol tables, type information, intermediate representations (IRs), generated code, runtime objects, caches, and input data. When a DSL is used in an editor, compiler service, build pipeline, or runtime processing large volumes of data, its memory footprint can directly affect latency, throughput, scalability, and application stability.

**Memory usage** describes the amount of memory a process or component requires over a period of time to store data, state, and processing structures. For a DSL, it is necessary to observe peak memory, steady-state usage, growth rate with respect to program size, and the ability to reclaim memory after a task completes.

For example, a compiler processing a DSL file may sequentially produce:

~~~text
Source Text
    |
    v
Tokens
    |
    v
AST
    |
    v
Symbol Table + Type Information
    |
    v
Intermediate Representation
    |
    v
Generated Output
~~~

If the compiler keeps every representation alive simultaneously when unnecessary, a 5 MB input file can create tens or hundreds of MB of heap objects. This is not necessarily a bug: representations may be needed for semantic analysis, diagnostics, or code generation. However, you must understand the lifetime of each structure in order to release or reuse it at the right time.

The goal of memory management is not simply minimizing heap size. A good design balances memory, CPU, latency, debuggability, code clarity, and operational cost.

## 2. Types of memory to distinguish

When measuring memory usage, you need to know which kind of memory is being measured and what metrics the tool reports.

### 2.1. Stack memory

The stack stores function-call state such as local primitives, references, and call frames. Each thread has its own stack with a configurable limit. Deep recursion or overly long call chains can cause a `StackOverflowError`.

### 2.2. Heap memory

The heap is the region for dynamically allocated objects and arrays in the JVM. The garbage collector manages the lifetime of most objects on the heap.

### 2.3. Metaspace

Metaspace stores class metadata in the JVM. A DSL application can grow metaspace if it continuously generates or loads many classes, fails to unload classloaders, or creates dynamic classes per mapping.

### 2.4. Direct and native memory

Some libraries use off-heap memory, such as direct `ByteBuffer`s, native libraries, TLS implementations, or high-performance parsers. Heap dumps do not reflect all native memory regions.

### 2.5. Memory-mapped files

Files can be mapped into the process address space. This is useful when reading large files or indices, but requires understanding page faults, file lifetimes, and operating system limits.

### 2.6. Resident Set Size

RSS is the amount of a process's memory pages currently residing in RAM as measured by the OS. RSS is not synonymous with Java heap used; it can also include metaspace, code cache, thread stacks, and native allocations.

### 2.7. Virtual memory

Virtual memory is the address space visible to the process. Virtual memory size does not directly reflect the amount of physical RAM actually in use.

### 2.8. Container memory limits

In containers, a process may be memory-limited by cgroups or an orchestrator. The JVM needs to recognize container limits appropriately; heap configuration accounts for only part of the total memory budget.

## 3. Memory footprint of a DSL

A DSL can consume memory across many different stages.

### 3.1. Source buffers

An editor or compiler service may hold file contents in a `String`, byte array, rope, or piece table. For large files, creating many `String` copies during edits or normalization can consume significant memory.

### 3.2. Token streams

The lexer generates tokens for identifiers, keywords, literals, operators, and delimiters. Each token may hold kind, offset, length, and a reference to source. If every token allocates a separate `String`, object overhead can exceed the token content itself.

### 3.3. AST

The AST represents syntactic structure. Each node has an object header, references, fields, and possibly child collections. An AST with many small nodes can use substantially more memory than the source size.

### 3.4. Symbol tables

Symbol tables store names, scopes, declarations, types, and reference relationships. Keeping copied names, wrapper objects, and map entries for every symbol can create significant overhead.

### 3.5. Type graphs

Type inference, generic instantiation, and constraint solving can allocate many intermediate objects. Type graphs can grow rapidly when programs contain many generics or complex expressions.

### 3.6. Intermediate representations

IR may retain control flow, data flow, source locations, and metadata. If both AST and IR coexist throughout the entire compilation, peak memory can be high.

### 3.7. Generated output

Code generation may allocate `StringBuilder`s, byte buffers, or instruction lists. Repeated string concatenation creating new `String` instances can increase allocations.

### 3.8. Runtime state

The runtime may hold execution contexts, variable environments, object graphs, event queues, workflow states, and result caches. These structures have different lifetimes from compiler structures.

### 3.9. Editor services

A language server may retain multiple versions of ASTs, diagnostics, completion indices, and project graphs to respond rapidly as the user types. Stale data must be bounded after each change.

## 4. Heap usage and object overhead

Logical data size is not equal to actual heap footprint.

### 4.1. Object headers

Every JVM object has a header for class identification, locking, or garbage collection. The exact size depends on the JVM, architecture, and configuration.

### 4.2. References

Reference fields point to other objects. Compressed oops can reduce reference size in certain JVM configurations, though you should not assume a fixed size across all environments.

### 4.3. Alignment

Objects are typically aligned to specific boundaries. Padding can cause an object to occupy more bytes than the sum of its fields.

### 4.4. Collection overhead

An `ArrayList` has a list object, a backing array, and capacity that may exceed the current element count. A `HashMap` has a table, nodes, keys, values, and bucket overhead.

### 4.5. Small object overhead

One million small objects can consume more memory than a few large arrays holding the same amount of data. Therefore, object count is an important metric alongside byte count.

### 4.6. Duplicate representations

If source text, token text, AST identifiers, and symbol names all copy the same string, memory usage grows due to duplicated data. Controlled source slicing or interning can help.

## 5. Allocation rate and peak memory

It is not only live objects that affect performance.

### 5.1. Allocation rate

Allocation rate is the rate at which new memory is allocated, usually measured in bytes per second. An application with low used heap but a high allocation rate can still trigger frequent garbage collections.

### 5.2. Live set

The live set is the set of objects still referenced and not yet reclaimable at a given point in time. It approximates the data actively needed, though exact measurement depends on the tool.

### 5.3. Peak memory

Peak memory is the highest usage during a task or cycle. A compiler may use very high memory during the phase translating AST to IR and then drop afterward.

### 5.4. Retained size

Retained size estimates the amount of memory that would be freed if an object or group of objects became unreachable. It helps find objects keeping an entire large graph alive.

### 5.5. Allocation churn

Allocation churn is the volume of objects created and quickly becoming garbage. High churn forces the GC to work frequently even when the live set is small.

### 5.6. Peak vs. steady state

The first compilation may populate caches and class metadata. Subsequent compilations reuse them, resulting in different memory behavior. When benchmarking, separate cold start and steady state.

## 6. Data lifetimes in a compiler

Effective memory management starts with identifying which phases need which structures.

### 6.1. Lexing

The lexer reads source and emits tokens. Tokens usually only need token kind and source position. For large literals, parsing the value can be deferred until the semantic phase needs it.

### 6.2. Parsing

The parser builds the AST. If the AST retains source ranges instead of copying text, diagnostics can still point back to source without duplicating strings.

### 6.3. Name resolution

The resolver creates scopes and symbol references. After resolution, some temporary lookup structures can be released if they are not needed by IDEs or diagnostics.

### 6.4. Type checking

The type checker may create constraints, substitutions, and inferred types. Solved constraints do not need to be retained unless needed for debugging or incremental compilation.

### 6.5. Lowering

Lowering translates the AST into IR. If later phases do not need the AST, the compiler can drop references to the AST or keep only a minimal source map.

### 6.6. Optimization

Optimization may create multiple temporary IR versions. Depending on rollback and parallelism requirements, transformations can be applied in-place or produce new IR per pass.

### 6.7. Code generation

The code generator should stream output to a writer or bounded buffer whenever possible, avoiding holding multiple copies of the entire output.

### 6.8. Diagnostics

Diagnostics may need source text and symbol context. Keep references to a source snapshot with a clear lifetime rather than letting every diagnostic accidentally retain the entire project graph.

## 7. ASTs and data structure choices

The AST is one of the largest sources of compiler memory footprint.

### 7.1. Node class hierarchies

A node class per syntactic construct keeps code clear and type-safe. However, many small nodes can incur substantial object overhead.

### 7.2. Compact node representations

Nodes can be stored in arrays or arenas using integer indices. This reduces object count, though it makes traversal APIs more complex.

### 7.3. Source spans

Instead of storing source strings on every identifier, nodes can hold start and end offsets into a source buffer. The corresponding snapshot must remain alive as long as the nodes are used.

### 7.4. Parent pointers

Parent pointers ease navigation but create bidirectional references and can make partial graph reclamation difficult. If unnecessary, consider using a traversal context or side table.

### 7.5. Immutable ASTs

Immutable ASTs enable safe sharing across phases and threads. However, every modification may allocate new nodes; persistent structures or copy-on-write can reduce cost on partial updates.

### 7.6. Optional children

Many nullable fields on a node can make objects larger than needed. Node variants or compact flags can be used if profiling shows this is a hotspot.

### 7.7. AST pruning

After analysis, trivia or nodes unnecessary for runtime can be discarded. For IDEs, comments and source mappings must still be kept if features require them.

## 8. Arena allocation and region-based memory

An arena is a region where multiple objects sharing a lifetime are allocated and freed all at once.

### 8.1. Principle

Instead of giving every object an independent lifetime, the compiler allocates nodes into a region. When the compilation unit finishes, the region is reset or released.

~~~text
Compile Unit
   |
   v
 [Arena]
   |-- AST node
   |-- temporary type
   |-- parse metadata
   |-- IR node
   |
   v
 Release whole region
~~~

### 8.2. Advantages

- Reduces per-object management overhead.
- Fast deallocation when all data expires together.
- Improves locality in some designs.
- Limits leaks caused by lingering references among nodes inside the region.

### 8.3. Limitations

- Unsuitable when objects must outlive the region.
- Hard to share objects across compilation units.
- Must prevent references from being retained after the region is freed.
- Can hold unused memory if the arena is never shrunk.

### 8.4. Region lifetimes

Separate arenas can exist for parsing, type checking, and IR. Never reset an arena holding symbols or source metadata if later phases still reference it.

### 8.5. Java implementations

The Java heap does not provide general-purpose object arenas with native region semantics. They can be simulated using object pools or primitive arrays, weighing GC and complexity. The Foreign Memory API in newer Java versions provides an abstraction for native memory segments; use the proper version and lifecycle scope.

## 9. String interning and symbol storage

Variable names, keywords, and identifiers repeat frequently in a DSL.

### 9.1. Duplicate strings

If each occurrence of `customerId` creates a separate `String` object, the same content consumes repeated memory.

### 9.2. Interning

Interning keeps a single canonical representation for identical strings. References with the same content can point to the same object or symbol ID.

### 9.3. JVM String.intern

`String.intern` can canonicalize `String` instances, but should not be called indiscriminately on all inputs because pool lifecycle and lookup costs may be unsuitable for large or untrusted data.

### 9.4. Compiler-level symbol interning

A dedicated symbol table can map names to integer IDs. AST nodes store IDs instead of `String`s. This makes comparison and lookup fast while avoiding string duplication.

### 9.5. Hashing

Hashes can be stored to accelerate lookup, while still resolving collisions with equality checks. Never treat a hash alone as identity.

### 9.6. Source slices

Tokens can store offset/length into a source buffer. When text needs to be displayed, take a substring or slice. Pay attention to substring implementations and source buffer lifetimes in your target runtime version.

## 10. Symbol tables and scope memory

Symbol tables typically live throughout semantic analysis and are sometimes retained for language servers.

### 10.1. Scope trees

Each scope can store directly declared symbols and a reference to its parent scope. Once a scope finishes, its map can be released if unneeded for diagnostics or IDEs.

### 10.2. Flat symbol tables

A flat table with scope IDs and symbol IDs can shrink the object graph and support index-based lookup.

### 10.3. Duplicate name storage

If symbols store their own names while an interner already holds the string, memory is doubled. Store symbol IDs and retrieve names from the interner.

### 10.4. Cross-reference indices

IDEs may store lists of locations where a symbol is referenced. This index aids find-references but must be updated and pruned when files change.

### 10.5. Incremental scope updates

When one file is edited, rebuilding the entire project's symbol table is unnecessary. Replace only the scope for the modified file and update affected dependencies.

## 11. Type systems and constraint memory

Type inference and generic resolution can allocate many temporary objects.

### 11.1. Type interning

Structurally equal types can be canonicalized to avoid creating multiple copies. Distinguish nominal identity from structural equality.

### 11.2. Type variables

Each type variable has an ID, constraints, and substitutions. Once solved, the graph can be compacted or only final results kept instead of retaining full solving history.

### 11.3. Constraint queues

Type checkers can use worklists instead of deep recursion that allocates many stack frames. Remove completed entries once constraints are solved.

### 11.4. Generic instantiation

A generic type instantiated with many type arguments can produce many instances. Caching instantiations by canonical type arguments avoids recomputation, but the cache must be bounded.

### 11.5. Recursive types

Recursive types or constraint cycles must be represented by reference IDs to prevent infinite recursive expansion.

### 11.6. Error recovery

The compiler can create an `ErrorType` to continue analysis after errors. Do not allocate a new `ErrorType` at every node when a canonical error marker suffices.

## 12. DSL runtime memory

Compilers and runtimes have different memory profiles. Runtimes typically handle many data instances and have longer lifetimes.

### 12.1. Execution contexts

An execution context holds variables, scopes, function state, current node, and cancellation tokens. When execution finishes, the context must not be unintentionally retained by callbacks or caches.

### 12.2. Environment frames

Each scope can create a frame containing local variables. Frame stacks or indexed slots save memory compared to allocating a `String`-to-`Object` map for every scope.

### 12.3. Value representations

The runtime may use boxed objects for all values or tagged unions/slot arrays to cut allocations. The choice affects type safety and speed.

### 12.4. Closure capture

Closures can retain an entire environment if the implementation performs no capture analysis. Capturing only referenced variables shrinks the live object graph.

### 12.5. Event queues

Workflow or rule engines may maintain queues of events. Queues need size limits and clear backpressure or dead-letter policies.

### 12.6. Result retention

Do not keep all intermediate task results if the caller only needs a summary or final output. Persist durably, stream to consumers, or retain a bounded result window.

### 12.7. Long-lived executions

Executions lasting hours or days should persist state durably and restore contexts when needed rather than keeping the whole object graph on the heap while waiting.

## 13. Streaming and processing large data

Streaming processes data incrementally instead of loading everything into memory.

### 13.1. Eager loading

Eager loading reads the entire input into a collection. It is simple, but memory scales with data size.

### 13.2. Streaming

Streaming reads and processes one record or chunk at a time:

~~~text
Read chunk
    |
    v
Parse record
    |
    v
Transform
    |
    v
Write output
    |
    v
Release temporary state
~~~

### 13.3. Backpressure

If the producer outpaces the consumer, buffers can grow without bound. Bound queues, block producers, pause sources, or drop items according to an explicit policy.

### 13.4. Chunk size

Small chunks reduce memory but increase I/O and scheduling overhead. Larger chunks improve throughput in some cases at the cost of higher memory usage.

### 13.5. Streaming parsers

Event- or pull-based parsers can read large JSON/XML inputs without constructing a full object tree. A DSL runtime can map records directly to outputs.

### 13.6. Batch processing

Batching bounds how many records are held at once. Choose batch size based on record size, latency, and memory budget.

### 13.7. Resource cleanup

Streams, file handles, response bodies, and native buffers must be closed properly, even if parsing or transformation throws an exception.

## 14. Caches and memory retention

Caches save CPU and I/O but are a common source of memory retention.

### 14.1. Compiler caches

Compilers may cache parsed files, symbol indices, type results, and generated artifacts. Every entry needs a key, version, and invalidation policy.

### 14.2. Unbounded caches

Unbounded caches can grow forever as users open more projects or files. Set maximum size or memory-aware eviction.

### 14.3. TTL

Time-to-live bounds entry age. TTL does not guarantee timely release if the cache still holds references or external object graphs point to entries.

### 14.4. LRU and LFU

LRU favors keeping recently accessed entries; LFU favors entries accessed with high frequency. Each policy involves trade-offs and metadata overhead.

### 14.5. Cache keys

Keys must include all factors affecting results, such as DSL version, compiler version, dependency versions, and configuration. Omitting one factor can serve stale wrong results.

### 14.6. Cache value size

Limiting entry count is not enough when entry sizes vary wildly. Weight-based eviction using estimated bytes may be required.

### 14.7. Weak and soft references

Weak references suit certain canonicalization maps where the map should not keep objects alive. Soft references are not a reliable bounded caching mechanism; their behavior depends on GC and memory pressure.

### 14.8. Classloader retention

Caches holding `Class`, `Method`, or `ClassLoader` references can prevent classloaders from being collected. This is especially important with plugins, hot reloads, or generated classes.

## 15. Object pooling and reuse

Object pooling keeps pre-allocated objects for reuse instead of creating new ones.

### 15.1. When pooling is useful

Pooling can help with expensive resources such as connections, native buffers, or objects with high initialization cost.

### 15.2. Pooling small objects

For small Java objects, modern allocation and garbage collection are typically very fast. Improper pooling can increase synchronization, keep memory alive longer, and complicate lifecycles.

### 15.3. Resetting state

Reused objects must be thoroughly reset. A leftover field can leak data between requests or tenants.

### 15.4. Pool sizing

Pools need size bounds and exhaustion policies: wait, reject, or allocate within budget.

### 15.5. Thread safety

Do not share mutable pooled objects across threads without synchronization or explicit ownership.

### 15.6. Benchmark before adopting

Use pooling only when profiling proves a specific allocation is a bottleneck. Compare throughput, latency, GC, and retained heap.

## 16. Garbage collection on the JVM

The garbage collector (GC) reclaims objects no longer reachable from GC roots.

### 16.1. Reachability

Objects become eligible for collection when no reference path exists from GC roots such as thread stacks, static fields, or JNI references.

### 16.2. Generational hypothesis

Many objects have short lifetimes, while some live long. JVM GCs typically exploit this by organizing the heap into regions or generations depending on the collector.

### 16.3. Young collection

Newly allocated objects usually start in the young region. Collecting this region reclaims short-lived objects.

### 16.4. Old generation

Long-lived objects may be promoted to the old region. A large live set here can make GC cycles more expensive.

### 16.5. GC pauses

Some collectors pause application threads for work requiring synchronization. Pauses affect latency, especially in language servers or interactive runtimes.

### 16.6. Collector selection

Serial, Parallel, G1, ZGC, and Shenandoah have different goals and trade-offs depending on the JVM version. No single collector is optimal for every workload.

### 16.7. Allocation pressure

High object creation rates can cause GC to run frequently. Reducing allocation churn is sometimes more effective than growing the heap.

### 16.8. GC does not fix memory leaks

If objects remain reachable via caches, listeners, static fields, or thread locals, GC cannot reclaim them. Find and remove references retaining unnecessary objects.

## 17. Memory leaks and retention in DSL tools

Memory leaks in managed applications typically occur when objects are no longer needed yet remain referenced.

### 17.1. Static collections

Static maps caching projects or compilation results without eviction can retain data indefinitely.

### 17.2. Unregistered listeners

Editors or plugins register listeners without unregistering when a document closes. Listeners can pin documents, ASTs, and project graphs.

### 17.3. ThreadLocal

`ThreadLocal` stores per-thread context. Thread pools with long-lived worker threads can retain request data after requests finish if values are not removed.

### 17.4. Callback retention

Futures or callbacks capture lambdas holding entire execution contexts. Once an operation completes, unnecessary references must be released.

### 17.5. Cache key/value cycles

A cache value may reference a project or classloader while the project holds the cache. Define ownership and lifecycles clearly.

### 17.6. Incremental compilation leaks

Each file edit produces a new AST while an index still retains old ASTs. Invalidate by document version and release stale snapshots.

### 17.7. Diagnostic retention

Diagnostics may hold large source buffers. If only line/column and message are needed, consider storing source ID and range instead of keeping the whole document.

### 17.8. Plugin lifecycles

Plugin reloads must release classloaders, caches, executors, threads, and listeners belonging to the old plugin.

## 18. Memory-aware design for language servers

A language server handles continuous interaction and must balance memory with responsiveness.

### 18.1. Open document sets

Retain full state only for open or recently active documents according to policy. Closed documents can keep small summaries/indices instead of full ASTs.

### 18.2. Incremental parsing

When a user edits a small region, an incremental parser can reuse nodes outside the affected region. Ensure source ranges and node identities update correctly.

### 18.3. Debouncing analysis

Do not run full semantic analysis on every keystroke if the user types rapidly. Debouncing or canceling old tasks prevents many compilation snapshots from coexisting.

### 18.4. Cancellation

When a new document version arrives, cancel stale analysis if no longer needed. Cancellation must release queues and temporary state.

### 18.5. Project indices

Indices should store only what completion and navigation require. Avoid holding entire ASTs when a compact index serves most queries.

### 18.6. Memory budgets

Set budgets per workspace, project, or document. When thresholds are approached, shrink caches, evict old snapshots, or degrade to lighter analysis modes.

### 18.7. Workspace isolation

Closing a workspace must release symbol indices, file snapshots, diagnostics, and background tasks belonging to that workspace.

## 19. Memory-aware runtimes and DSL semantics

Language design directly influences object counts and data lifetimes.

### 19.1. Lazy evaluation

Lazy evaluation computes expressions only when needed, avoiding unused data creation. However, thunks or closures can capture many environment variables and increase retention.

### 19.2. Eager evaluation

Eager evaluation is simpler and can free intermediate values sooner, but may build large collections even when the consumer only needs a few items.

### 19.3. Sequences and collections

A DSL can distinguish lazy streams/sequences from eager lists so authors understand materialization costs.

### 19.4. Materialization boundaries

When a sequence is converted to a list, all elements may live in memory simultaneously. The DSL should make materialization operations explicit.

### 19.5. Copy semantics

Variable assignment may copy values, copy references, or create immutable snapshots. Clear semantics prevent unintentionally copying large object graphs.

### 19.6. Value types

Value types or compact representations can cut object allocations where the runtime and language support them. Watch for boxing when values pass through generics or interfaces.

### 19.7. Bounded collections

A DSL can allow declaring maximum sizes on user-created buffers, queues, or collections.

### 19.8. Resource scopes

Files, streams, cursors, and native buffers need explicit scopes to close automatically when a block ends or an exception occurs.

## 20. Memory budgets and admission control

A system serving multiple concurrent compilations or workflows must cap total memory.

### 20.1. Per-task budgets

Each compile job can have an estimated memory limit. Jobs exceeding their budget can be canceled with a clear diagnostic.

### 20.2. Global budgets

The compiler service must limit total concurrent jobs based on memory capacity.

### 20.3. Admission control

Before accepting a large job, the scheduler can check available budget and queue the job instead of running everything at once.

### 20.4. Backpressure

If consumers or compilers slow down, producers must throttle or queues must be bounded. Unbounded queues are a common source of memory exhaustion.

### 20.5. Graceful degradation

When nearing budget, a language server can disable certain caches or reduce analysis detail. It must never silently return wrong results.

### 20.6. Per-tenant quotas

In multi-tenant services, per-tenant memory limits prevent one large workspace from starving other tenants of resources.

## 21. Measuring memory usage

Optimization must begin with reproducible measurements.

### 21.1. Heap metrics

Track heap used, committed, max, and post-GC occupancy. Read metrics together at matching timestamps and understand each metric's semantics.

### 21.2. Allocation profiling

Allocation profilers reveal which classes or call sites allocate the most objects. This is the primary tool for locating allocation churn.

### 21.3. Heap dumps

Heap dumps capture the object graph at a point in time. They allow analyzing dominator trees, retained sizes, and reference paths.

### 21.4. GC logs

GC logs record collection timestamps, pauses, heap occupancy, and collector details. Use logs to distinguish heap pressure from allocation spikes.

### 21.5. Native memory tracking

JVM Native Memory Tracking can help inspect certain native memory regions when enabled. It incurs overhead and does not replace OS-level tools.

### 21.6. Process metrics

Observe RSS, virtual memory, thread counts, file descriptors, and container memory. A process can exceed its memory limit even while the heap is not full.

### 21.7. Object histograms

Histograms aggregate instance counts and sizes by class, revealing whether `String`, AST nodes, map entries, or byte arrays dominate.

### 21.8. Profiling in realistic environments

Profile with project sizes, file counts, concurrency, and data close to production workloads. Tiny microbenchmarks may fail to reproduce retention or peak memory.

## 22. JVM observation tools and techniques

Several common tools support memory analysis:

| Tool | Primary Purpose |
|---|---|
| Java Flight Recorder (JFR) | Record allocations, GC, threads, and runtime events |
| Java Mission Control (JMC) | Analyze JFR recordings |
| jcmd | Collect heap info, histograms, dumps, and VM diagnostics |
| jmap | Capture heap dumps and histograms on supported JVMs |
| VisualVM | Inspect heap, threads, and profiling data |
| Eclipse MAT | Analyze heap dumps, dominators, and retained sets |
| async-profiler | Profile CPU and allocations across JVM environments |

Example commands:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /tmp/dsl-heap.hprof
~~~

These commands require appropriate process permissions. Heap dumps may contain source code, secrets, or user data; protect dump files and delete them according to retention policy.

## 23. Phase-by-phase memory optimization

Do not optimize the entire compiler at once. Identify the phase causing peaks or churn and pick targeted changes.

### 23.1. Lexer

- Use token kind and source ranges instead of copying lexemes unnecessarily.
- Avoid creating substrings for every token.
- Parse large literals on demand.
- Reuse bounded buffers if benchmarks prove beneficial.

### 23.2. Parser

- Avoid unnecessary intermediate nodes.
- Use compact representations when object count is the bottleneck.
- Keep source snapshots with clear lifecycles.
- Consider incremental parsing for editors.

### 23.3. Semantic analysis

- Intern symbols and canonicalize types with bounded lifetimes.
- Discard solved constraints.
- Use appropriate indices rather than deeply nested maps.
- Free temporary scopes after the phase completes.

### 23.4. IR

- Use per-compile-unit arenas when lifetimes align.
- Avoid duplicate metadata.
- Compact source locations.
- Drop AST retention once IR suffices for subsequent phases.

### 23.5. Code generation

- Stream output whenever possible.
- Use `StringBuilder` or byte buffers appropriately.
- Avoid string concatenation creating many intermediate `String`s.
- Drop references to IR once artifacts are emitted.

### 23.6. Runtime

- Use bounded queues and collections.
- Avoid retaining execution contexts after completion.
- Stream large datasets.
- Bound caches and result retention.
- Use resource scopes to close streams and buffers.

## 24. Java examples: tracking and reducing allocations

The following examples illustrate two ways of generating text output. Concatenating strings inside a loop can create many intermediate `String` objects.

### 24.1. Creating many intermediate Strings

~~~java
String output = "";
for (Token token : tokens) {
    output = output + token.text();
}
~~~

### 24.2. Using StringBuilder

~~~java
StringBuilder output = new StringBuilder();
for (Token token : tokens) {
    output.append(token.text());
}
String result = output.toString();
~~~

`StringBuilder` reduces intermediate `String` allocations inside the loop. Still, if output is very large, bound size or write directly to a `Writer`.

### 24.3. Streaming tokens to a Writer

~~~java
try (java.io.BufferedWriter writer =
         java.nio.file.Files.newBufferedWriter(path)) {
    for (Token token : tokens) {
        writer.write(token.text());
    }
}
~~~

Streaming avoids holding the entire output in a single `String` when consumers can accept data sequentially.

### 24.4. Source spans instead of copying lexemes

~~~java
public record SourceSpan(int start, int end) {
    public String textOf(String source) {
        return source.substring(start, end);
    }
}
~~~

A span holds two integers instead of a separate `String` per node. The source buffer must stay alive when `textOf` is called. With multiple document versions in an IDE, spans must be tied to the matching snapshot.

### 24.5. Bounded collections

~~~java
public final class BoundedBuffer<T> {
    private final int capacity;
    private final java.util.ArrayDeque<T> values = new java.util.ArrayDeque<>();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void add(T value) {
        if (values.size() == capacity) {
            values.removeFirst();
        }
        values.addLast(value);
    }
}
~~~

The buffer caps the number of retained elements. Evicting oldest items suits only rolling-window use cases; business queues need backpressure or persistence rather than silently dropping data.

## 25. Memory-safe design for DSLs

A DSL can provide constructs helping authors control resources.

### 25.1. Bounded buffers

~~~text
buffer "pending-events" {
    capacity = 10000
    on_overflow = backpressure
}
~~~

### 25.2. Streaming pipelines

~~~text
source read_orders()
    |> map(normalize_order)
    |> filter(order -> order.is_valid)
    |> write_orders()
~~~

Pipelines should have well-defined lazy or streaming semantics. If each stage materializes into a list, the memory savings can vanish.

### 25.3. Resource scopes

~~~text
using file = open(path) {
    parse(file)
}
~~~

The DSL can guarantee the file closes when the block finishes, even on exceptions or cancellation.

### 25.4. Memory limits

~~~text
execution "large-import" {
    memory_budget = 256MB
    max_records_in_flight = 500
}
~~~

The runtime must define how the budget is measured and what happens when exceeded. A declared number without enforcement provides no real protection.

### 25.5. Lazy collections

~~~text
orders = query_orders().as_sequence()
first_ten = orders.take(10)
~~~

If `as_sequence` is merely a wrapper while the query has already loaded all rows, the API remains eager. Contracts must clearly state when materialization occurs.

## 26. Memory and concurrency

Running multiple compilations or workflows concurrently can scale memory roughly with active task count.

### 26.1. Per-request state

Request state should have dedicated ownership. Never store mutable request context in singletons or static fields.

### 26.2. Shared immutable data

Immutable schemas, grammars, or type metadata can be shared across threads to eliminate duplicate copies.

### 26.3. Thread-local state

`ThreadLocal` avoids passing context through many methods, but easily retains data in thread pools. Always remove entries upon completion.

### 26.4. Queue capacity

Executors with unbounded queues can accumulate jobs and retain large payloads. Set queue capacities and rejection/backpressure policies.

### 26.5. Parallel compilation

Independent files can compile in parallel, while project-wide symbol graphs or shared caches require synchronization and bounds.

### 26.6. Memory-based scheduling

Schedulers can cap concurrency based on estimated input size or job memory profile. Estimates should be calibrated against real observations.

## 27. Memory limits, containers, and JVM configuration

A JVM running in a container must be configured according to the container's total memory budget.

### 27.1. Maximum heap

The JVM `-Xmx` flag limits maximum Java heap. Setting `-Xmx` equal to the entire container limit leaves no room for metaspace, thread stacks, direct buffers, and native libraries.

### 27.2. Initial heap

The `-Xms` flag sets initial heap size. Large values avoid heap resizing but commit memory upfront.

### 27.3. Metaspace

`MaxMetaspaceSize` can cap metaspace. If the application uses plugins or generated classes, monitor classloaders and class unloading.

### 27.4. Direct memory

`MaxDirectMemorySize` can cap certain direct buffer allocations. Not all native allocations fall under this limit.

### 27.5. Thread stacks

Each thread consumes a native stack. Increasing thread counts can grow RSS even if the heap stays constant.

### 27.6. Container headroom

Leave headroom for native memory, code cache, JIT, threads, TLS, and the OS. Determine `-Xmx` via benchmarks and measure RSS inside realistic containers.

### 27.7. OOM behavior

`OutOfMemoryError` can originate from heap, metaspace, direct buffers, or native resources. Distinguish error types and collect diagnostics safely.

## 28. Measurement and optimization workflow

A workflow applicable to a DSL compiler or runtime:

1. **Define workloads.** Choose small/large projects, file counts, AST depths, symbol counts, concurrency, and runtime data sizes.
2. **Define metrics.** Track heap used, live set, peak RSS, allocation rate, GC pauses, and object counts.
3. **Establish baselines.** Record results at cold start and steady state.
4. **Isolate phases.** Measure lexing, parsing, semantic analysis, lowering, code generation, and execution separately.
5. **Find allocation hotspots.** Use JFR or allocation profilers to identify classes and call sites creating the most objects.
6. **Find retention paths.** Use heap dumps and dominator trees to find unneeded objects that remain reachable.
7. **Pick small changes.** Such as source spans, interning, streaming, bounded caches, or releasing snapshots.
8. **Re-measure the same workload.** Compare memory, latency, throughput, and CPU; avoid conclusions from a single metric.
9. **Test concurrency.** Measure with multiple compilations or workflows running simultaneously.
10. **Verify container behavior.** Measure RSS and memory limits in a production-like environment.
11. **Set budgets and alerts.** Cap queues, caches, in-flight jobs, and per-tenant memory.
12. **Monitor post-deployment.** Watch trends, peaks, and GC rather than relying on a single measurement.

## 29. Common mistakes

### 29.1. Looking only at heap used

RSS may be high due to native memory, thread stacks, or metaspace. Monitor both process and JVM metrics.

### 29.2. Assuming GC solves everything

Reachable objects will not be collected. Inspect reference paths and lifecycles of caches, listeners, thread locals, and callbacks.

### 29.3. Increasing heap immediately on OOM

Growing the heap may delay failure without fixing leaks, unbounded queues, or retention. Identify which memory region is exhausted first.

### 29.4. Using unbounded caches

Caches growing with projects or inputs can exhaust process memory. Set limits on entry count and estimated bytes.

### 29.5. Copying source text repeatedly

Tokens and ASTs may hold multiple copies of the same text. Use source spans or symbol interning where appropriate.

### 29.6. Materializing large datasets

Converting streams into lists forces all items to coexist. Use streaming or bounded batches.

### 29.7. Pooling every object

Pooling small objects can retain memory longer and increase contention. Pool only when profiling proves a benefit.

### 29.8. Ignoring native memory

Heap dumps do not capture direct buffers or native libraries completely. Use process metrics and native memory diagnostics.

### 29.9. Retaining old ASTs in IDEs

Old document versions may remain pinned by listeners or indices. Invalidate and release snapshots according to lifecycle.

### 29.10. Unbounded queues

When producers outpace consumers, queues accumulate payloads. Use bounded queues and backpressure.

### 29.11. Sharing mutable context

Shared state can cause races and inadvertently retain tenant/request data. Use clear ownership and immutable shared data.

### 29.12. Optimizing before measuring

Compact representations or arenas add complexity. Measure first to confirm changes have practical impact.

## 30. Self-check questions

1. Which structures contribute to memory usage in a DSL compiler and runtime?
2. Distinguish stack, heap, metaspace, direct memory, RSS, and virtual memory.
3. Why does source size not directly reflect AST heap footprint?
4. How do allocation rate, live set, peak memory, and retained size differ?
5. How do data lifetimes change across lexing, parsing, semantic analysis, lowering, and code generation?
6. How do source spans and symbol interning reduce memory?
7. What kinds of data suit arena allocation, and what are its limitations?
8. How can type graphs and generic instantiation create memory pressure?
9. How do runtime environments, closure capture, and event queues affect retention?
10. How do streaming and backpressure help control pipeline memory?
11. What limits and invalidation inputs do caches require?
12. Why does object pooling not always improve Java performance?
13. How does GC manage reachable objects, and why can GC not fix memory leaks?
14. Name common causes of memory leaks in language servers and plugins.
15. How must incremental parsing manage document snapshots and AST versions?
16. How do memory budgets, admission control, and per-tenant quotas support the system?
17. How do JFR, heap dumps, GC logs, and RSS metrics help diagnose different issues?
18. Why should `-Xmx` not consume the entire container memory limit?
19. Design a streaming DSL pipeline for large files using bounded buffers and resource scopes.
20. Describe a workflow for finding the root cause of steadily growing memory in a language server after repeated file edits.
