# Large Models

In projects using a Domain-Specific Language (DSL), the model is the structured representation of the system, process, data, or rules that the DSL describes. A small model may consist of just a few entities and relationships; a large model can contain hundreds of thousands of elements, many modules, multiple relationship types, shared libraries, and cross-project dependencies. As scale increases, operations that were once instantaneous—such as parsing, name resolution, type checking, finding references, diagram rendering, or code generation—can become bottlenecks in CPU, memory, I/O, and response time.

**Large models** in DSL performance concern designing how large-scale models are represented, loaded, analyzed, queried, updated, and emitted. The goal is not merely making a single build run faster. A good DSL tool must preserve interactive responsiveness, accurate results, scalability, and predictable resource consumption as a project grows.

Solutions typically combine several techniques: compact data representations, indexing, lazy loading, incremental computation, partitioning, dependency graphs, versioned caches, parallel processing, bounded queries, and on-demand storage. These techniques must align with DSL semantics. If an optimization alters analysis results or misses dependencies, the system may be fast yet wrong.

## 1. What constitutes a large model?

There is no fixed threshold for calling a model large. Scale depends on element count, relationship complexity, metadata volume, module count, source file count, and the types of operations performed.

A DSL model can be large along multiple dimensions:

- **Element count:** entities, classes, rules, nodes, fields, operations, or events.
- **Depth:** nested objects, expression trees, or deep inheritance hierarchies.
- **Relationship density:** references, dependencies, associations, or edges between elements.
- **Source size:** number of files, total line count, and text volume.
- **Module count:** independent packages, projects, or namespaces.
- **Metadata volume:** source spans, documentation, annotations, diagnostics, and traces.
- **Churn:** how frequently users edit the model and the impact scope of each change.

For example, a DSL describing a commerce system might contain:

| Component | Illustrative Scale |
|---|---:|
| Modules | 240 |
| Entities and value objects | 18,000 |
| Fields | 210,000 |
| Operations | 42,000 |
| References | 380,000 |
| Rules and constraints | 65,000 |
| Source files | 9,000 |

These numbers are illustrative. A model with fewer nodes but dense edges can consume more resources than a model with many independent nodes. Thus, scale should not be measured merely by DSL line count.

## 2. Common performance issues

As a model grows, symptoms can surface across multiple stages:

| Stage | Symptoms |
|---|---|
| Workspace loading | Slow project open, high memory usage |
| Parsing | High CPU, repeated parsing across many files |
| Name resolution | Slow lookups, full symbol scans |
| Type checking | Re-checking unchanged regions |
| Validation | Delayed diagnostics or frozen UI |
| Navigation | Slow go-to-definition and find-references |
| Visualization | Rendering large diagrams takes too long |
| Generation | Regenerating all output after a small change |
| Build | Large task graph, cache misses, or heavy I/O |
| Persistence | Saving and loading models is slow |

Identify which operation is the bottleneck before optimizing. Optimizing the parser will not fix rendering an oversized graph; raising the heap limit may mask memory symptoms without fixing the retention of duplicate copies of the same model.

## 3. Architecture for large-scale model processing

A typical pipeline:

~~~mermaid
flowchart TD
    A[DSL source files] --> B[Source index]
    B --> C[Parser]
    C --> D[Compact syntax representation]
    D --> E[Symbol index]
    E --> F[Semantic model]
    F --> G[Dependency graph]
    G --> H[Incremental analysis]
    H --> I[Query and visualization]
    H --> J[Code generation]
    H --> K[Diagnostics and navigation]
~~~

Layers should have clear responsibilities:

- The source index manages files and revisions.
- The parser builds the syntactic representation.
- The symbol index supports identifier lookup.
- The semantic model stores resolved symbols and types.
- The dependency graph captures impact relationships.
- Incremental analysis recomputes only affected parts.
- Consumers such as editors, validators, and generators read the model via query APIs.

Not every layer must be fully materialized in memory. Portions can be computed on demand, persisted on disk, or loaded per module.

## 4. Choosing the right representation

How the model is stored directly affects memory and access speed.

An object-oriented object tree is easy to build and traverse, but creates many small objects, pointers, and runtime overhead. For very large models, object overhead can exceed the actual data.

Representation options include:

- **Object graph:** each node is an object referencing other nodes.
- **Compact node table:** nodes stored in contiguous arrays or tables, with integer IDs for references.
- **Columnar storage:** properties of the same kind stored in separate arrays.
- **Persistent data structures:** updates produce new versions sharing unchanged structure.
- **External index/store:** infrequently accessed data resides on disk or in a database.
- **Hybrid model:** active working set in memory, remaining parts loaded on demand.

Example node table:

~~~text
NodeTable:
  nodeId[]       -> integer
  kind[]         -> enum
  nameId[]       -> string-table index
  parentId[]     -> integer
  sourceFileId[] -> integer
  startOffset[]  -> integer
  endOffset[]    -> integer
~~~

References can be stored as pairs of source node ID and target node ID. Using small IDs reduces pointer overhead and aids serialization/indexing.

No single representation fits every operation. Object graphs are convenient for deep traversals; columnar layouts excel at bulk scanning a single attribute. Choose based on real workloads.

## 5. Separating syntax models from semantic models

The syntax model represents the structure written in DSL files. The semantic model represents meaning after resolving symbols, types, and constraints.

Source example:

~~~text
entity Order {
    customer: Customer
    total: Money
}
~~~

The syntax model stores tokens, declaration nodes, and source spans. The semantic model records that `Customer` points to a specific entity ID, `Money` is a resolved type, and field `total` has its full type.

Separating the two models offers benefits:

- The syntax tree can preserve original source structure and comments.
- The semantic model avoids storing trivia unneeded for type checking.
- A syntax node can be re-analyzed without rebuilding the entire semantic graph.
- Diagnostics can map back to source spans.
- Generators can consume the semantic model without re-parsing text.

Avoid keeping redundant full copies. Semantic nodes can reference syntax nodes by stable ID or source location.

## 6. Compact syntax trees and overhead reduction

Parsers typically allocate many nodes. For large models, inspect:
- How many objects each node allocates.
- Whether duplicate token text is stored.
- Whether a separate list is allocated per node.
- Whether unnecessary bidirectional parent/child references are kept.
- Whether source substrings are stored per node.
- Whether debug metadata is retained in production models.

A compact syntax node can store kind, offset, length, and child indices. Text is fetched from the source buffer instead of duplicating strings repeatedly.

Conceptual example:

~~~java
record SyntaxNode(
    NodeKind kind,
    int startOffset,
    int endOffset,
    int firstChild,
    int nextSibling
) {}
~~~

This representation links nodes by indices, reducing object allocations. However, it makes traversal APIs more complex; a facade can hide storage details from consumers.

## 7. String interning and symbol identity

Module names, types, fields, and functions repeat many times. Allocating a new `String` on every occurrence increases memory usage.

String interning or a string table stores one copy of each unique string:

~~~text
StringTable:
  0 -> "Order"
  1 -> "Customer"
  2 -> "Money"
  3 -> "total"

Node:
  nameId = 0
~~~

Distinguish string values from symbol identity. Two modules may both declare a `Customer` yet represent two distinct symbols. Symbol IDs must include or link to namespace/module identity.

Avoid an unbounded global interning table when inputs can contain arbitrary strings, as it can retain data in memory forever. Scope lifetimes to workspace/model snapshots or use suitable weak/evictable structures.

## 8. Symbol tables and indexing

Name resolution is a frequent operation. If each reference scans the entire model to find a name, lookup cost approaches O(N) per resolution.

A symbol table builds indices:

~~~text
SymbolIndex:
  qualifiedName -> SymbolId
  simpleName    -> [SymbolId]
  moduleId      -> [SymbolId]
  kind          -> [SymbolId]
~~~

With hash maps, average lookup can approach O(1); with tree indices, lookup is O(log N) and supports prefix/range queries.

Define scoping rules clearly:
- Local scope.
- Module scope.
- Imported namespaces.
- Parent/inheritance scopes.
- Global built-in scope.
- Aliases and re-exports.

The index must faithfully reflect the DSL's precedence and ambiguity rules. If two symbols share a name, the resolver must report ambiguity or apply defined import precedence rather than arbitrarily picking the first match.

## 9. Qualified names and namespaces

In large models, short names collide easily. Qualified names disambiguate them:

~~~text
sales.order.Order
billing.invoice.Invoice
identity.customer.Customer
~~~

A symbol can be identified by a tuple:

~~~text
SymbolId = (workspaceId, moduleId, localSymbolId)
~~~

Concatenating qualified name strings on every lookup is unnecessary. Hierarchical indices or ID tuples avoid continuous temporary string allocation.

Renaming a symbol requires updating indices and dependent references. Stable symbol IDs prevent renames from losing element identity where semantics permit.

## 10. Lazy loading

Not every part of a model is needed for every operation. Lazy loading loads data only when requested by a consumer.

Examples:
- Opening one module loads only that module's syntax and symbol index.
- Hovering a type loads only the documentation or hierarchy needed.
- Opening a diagram loads only nodes within the viewport.
- Generating for a Java target loads only metadata required for the Java backend.
- Find-references queries indices without building the full object graph.

A lazy model:

~~~mermaid
flowchart TD
    A[Workspace metadata] --> B[Module index]
    B --> C{Module requested?}
    C -->|No| D[Keep unloaded]
    C -->|Yes| E[Load syntax]
    E --> F[Resolve symbols]
    F --> G[Load dependent modules on demand]
~~~

Lazy loading reduces memory and startup time, but requires managing unloaded/loading/loaded/failed states. Multiple consumers requesting the same module concurrently should share one load operation instead of loading redundantly.

## 11. Eager vs. lazy loading

| Criterion | Eager Loading | Lazy Loading |
|---|---|---|
| Startup | Can be slow | Usually faster |
| Initial memory | High | Lower |
| First access | Usually fast | May incur latency |
| Dependency handling | Simpler when everything is loaded | Must manage load chains |
| Best suited for | Small models or batch analysis | Large workspaces, localized interaction |
| Failures | Detected early at load time | May surface on access |

A system can use a hybrid approach: eagerly load lightweight symbol indices and metadata, while lazily loading full ASTs or documentation.

Lazy loading must never make analysis results depend on access order. The same query must return identical results regardless of whether modules loaded earlier or later.

## 12. Partitioning by module or region

Partitioning divides the model into parts that can be processed independently. Boundaries typically follow:
- Modules/packages.
- Bounded contexts.
- Services or subsystems.
- Namespaces.
- File groups.
- Graph communities.
- Deployment targets.

Example:

~~~text
Workspace
  identity/
  catalog/
  ordering/
  billing/
  fulfillment/
  analytics/
~~~

Each partition can maintain:
- Source files.
- Symbol index.
- Semantic model.
- Dependency summary.
- Revision/fingerprint.
- Diagnostics.
- Cache entries.

When billing changes, the system first processes the billing partition and partitions that depend on it directly or transitively.

Partitioning requires clean boundaries. If every module depends on every other module, partitioning saves little work. Defining stable interfaces/schemas and minimizing cyclic dependencies may be needed.

## 13. Model dependency graphs

Changing one element can affect others. A dependency graph captures these relationships.

Example:

~~~mermaid
flowchart TD
    A[Customer entity] --> B[Order.customer field]
    A --> C[Customer API schema]
    B --> D[Order validator]
    B --> E[Order Java generator]
    C --> F[Client SDK generator]
~~~

If `Customer` changes a field, the system can identify which consumers need re-analysis or regeneration.

The graph should distinguish edge types:
- Reference/name resolution.
- Type dependency.
- Inheritance.
- Import/module dependency.
- Validation dependency.
- Generator dependency.
- Documentation dependency.

Not all edges share the same invalidation rules. Changing a comment may affect only documentation; changing a type can affect validators, compilers, and client generators.

## 14. Avoiding overly dense dependency graphs

An overly dense graph causes small edits to invalidate most of the model. Ways to reduce coupling include:

- Depend on interfaces or contracts rather than implementation details.
- Split modules by domain responsibility.
- Avoid wildcard whole-module imports when only one symbol is needed.
- Use stable schema boundaries.
- Avoid cyclic dependencies.
- Maintain dependency summaries instead of linking every node to every other node.
- Distinguish compile-time from runtime dependencies.

If one module imports an entire other module, changing an unrelated symbol can trigger wide invalidation. Symbol-level dependencies give finer precision at the expense of index and bookkeeping cost.

## 15. Incremental parsing

When a user edits one file, re-parsing the whole workspace is usually unnecessary. Incremental parsing updates affected regions of the syntax tree.

A typical flow:

1. Receive a text edit with range and document version.
2. Identify the affected syntactic region.
3. Reuse nodes outside the modified region.
4. Reparse the small region or affected file.
5. Update source spans and syntax indices.
6. Emit deltas to semantic analysis.

An incremental parser must handle edits that alter large structural boundaries, such as adding or removing braces spanning many lines. When safe reuse is impossible, fall back to parsing the whole file.

Reusing nodes requires updating source offsets accurately and avoiding dangling references to released old buffers.

## 16. Incremental semantic analysis

After parsing, semantic analysis covers name resolution, type checking, constraint validation, and rule analysis.

Instead of running everything, the engine uses the dependency graph to find affected parts:

- Adding or removing a symbol updates scope indices.
- Changing a type signature invalidates consumers.
- Changing an expression body may affect only local type results.
- Changing documentation may affect only hover/docs.
- Changing imports may affect module resolution.

A pipeline:

~~~mermaid
flowchart TD
    A[Text change] --> B[Incremental parse]
    B --> C[Changed syntax nodes]
    C --> D[Update symbol index]
    D --> E[Find affected dependencies]
    E --> F[Recompute semantic facts]
    F --> G[Update diagnostics and consumers]
~~~

Incremental analysis needs sufficiently accurate dependency tracking. When uncertain whether a part is affected, invalidate more broadly to preserve correctness.

## 17. Stable IDs and structural sharing

When producing a new model snapshot, copying every node is unnecessary. Persistent data structures or structural sharing let the new snapshot reuse unchanged subtrees.

Example:

~~~text
Snapshot A:
  Module 1 -> Node set X
  Module 2 -> Node set Y
  Module 3 -> Node set Z

Snapshot B after editing Module 2:
  Module 1 -> reuse X
  Module 2 -> new Y'
  Module 3 -> reuse Z
~~~

Stable IDs preserve links across old and new revisions. However, IDs need rules for node splits, merges, or identity changes. Do not derive identity solely from line numbers, because inserting a line at the top of a file shifts every subsequent line.

Structural sharing lowers copy cost at the expense of lifetime and memory retention complexity. Old snapshots must be freed once no editor, task, or query holds references to them.

## 18. Multi-layered caching

Results can be cached at multiple layers:

- Source content hashes.
- Parsed syntax trees.
- Symbol indices.
- Resolved references.
- Type inference results.
- Validation results.
- Query results.
- Generated artifacts.
- Visualization layouts.

Each cache requires appropriate keys and invalidation policies. For example, type inference caches depend on syntax nodes, symbol environments, and type system version. Generated outputs also depend on generator version, target options, and dependency artifacts.

Do not use a global cache key based only on file path. File content changes while paths stay the same.

## 19. Fingerprints and cache invalidation

A fingerprint is a digest computed from all factors influencing a result:

~~~text
fingerprint = hash(
    sourceContent
    + importedSymbolVersions
    + languageVersion
    + analyzerVersion
    + configuration
)
~~~

If the fingerprint matches, cached results can be reused. When a dependency changes, consumer fingerprints must update based on dependency summaries.

Principles:
- Include every input affecting the output.
- Exclude unstable environment specifics like absolute workspace paths unless required.
- Version hashing or serialization schemes for migrations.
- Verify checksums of cache entries.
- Reject cache entries from incompatible schema/engine versions.
- Enforce size limits and eviction policies.

Incorrect cache invalidation is a correctness risk. A cache miss only costs time; a false cache hit can cause compilers or validators to use stale models.

## 20. Distributed caches and build caches

For teams or CI, caches can be shared across machines. Cache keys must be independent of local machine environments if outputs are reusable.

Consider:
- Toolchain and OS/architecture.
- Locale, timezone, and encoding.
- Path sensitivity.
- Compiler flags.
- Plugin/generator versions.
- Dependency checksums.
- Access control and tenant isolation.
- Cache poisoning.
- Artifact integrity.
- Eviction and retention.

Never share cached outputs containing secrets or tenant-private data with other users. Distributed caches require source authentication and integrity checks.

## 21. Parallel analysis

Independent modules can be parsed, resolved, or validated in parallel.

Example:

~~~mermaid
flowchart TD
    A[Workspace index] --> B[Module identity]
    A --> C[Module catalog]
    A --> D[Module billing]
    B --> E[Merge diagnostics]
    C --> E
    D --> E
    E --> F[Workspace result]
~~~

Parallelism lowers wall-clock time while raising peak concurrent memory. If all modules simultaneously load large dependencies, peak memory can exceed limits.

Requirements:
- Bound worker count.
- Partition tasks by estimated size.
- Avoid lock contention on global symbol tables.
- Use immutable snapshots for read-heavy analysis.
- Collect results in deterministic order.
- Cancel unneeded work after new user edits.
- Ensure plugin extensions are thread-safe when invoked concurrently.

Do not parallelize operations with unresolved data dependencies. Build or analysis graphs must express dependencies prior to scheduling.

## 22. Scheduling and backpressure

Editors generate many requests as users type continuously. If every keystroke enqueues an analysis job and all run sequentially, the system processes obsolete revisions.

Backpressure and cancellation help:
- Coalesce rapid edits.
- Cancel analysis of stale document versions.
- Prioritize interactive requests like completion or hover.
- Deprioritize full validation.
- Bound queue size.
- Run full workspace analysis only when idle or on demand.

A scheduler might prioritize:
1. Parsing the currently open file.
2. Completion/hover/navigation.
3. Local diagnostics.
4. Cross-module analysis.
5. Full workspace validation.
6. Background indexing or documentation.

Prioritization must avoid starvation: important background tasks still need opportunities to complete.

## 23. Querying the model instead of traversing the entire graph

Consumers typically need only a slice of the model. Rather than returning the full object graph, provide a query API:

~~~text
findSymbol(qualifiedName)
findReferences(symbolId, scope)
getChildren(nodeId, page, pageSize)
getDependencies(moduleId)
queryElements(kind, predicate, limit)
getSourceLocation(symbolId)
~~~

Query APIs can use indices to avoid full-graph traversal. For large lists, support pagination, cursors, or streaming.

A query should support:
- Explicit filters.
- Limits or pagination.
- Cancellation.
- Snapshot/revision pinning.
- Deterministic ordering semantics.
- Projections returning only needed fields.

Never return hundreds of thousands of nodes to a UI just to display a list. The UI should request pages or viewport subsets.

## 24. Visualization for large graphs

Diagrams of large models can contain thousands of nodes and edges. Rendering everything at once is rarely helpful to users and can slow down browsers/IDEs.

Techniques:
- Overview and drill-down.
- Collapsing modules/packages.
- Clustering by domain or dependency.
- Search and filtering.
- Virtualized rendering.
- Level of detail.
- Lazy expansion.
- Edge aggregation.
- Viewport culling.
- Capping displayed nodes/edges.
- Offloading layout computation from the UI thread.

For example, an overview shows only modules and inter-module dependencies. When the user opens a module, internal entities and relations load.

Visualizations should distinguish:
- Total elements in the model.
- Elements currently displayed.
- Elements currently loaded.
- Active filter scope.

Do not mislead users into assuming a filtered diagram represents the entire model.

## 25. Persistence and workspace databases

Large models may need disk persistence for indices or semantic facts to cut startup cost. A workspace store may hold:
- File inventory.
- Content hashes.
- Symbol indices.
- Dependency summaries.
- Semantic metadata.
- Cache entries.
- Schema/version metadata.

Persistence allows reopening projects without recomputing everything. However, the store must invalidate when source, analyzer, or DSL versions change.

Embedded databases, key-value stores, serialized indices, or partitioned files can be used depending on workload and transaction/concurrency requirements.

Never treat persistent caches as the source of truth. DSL source and configuration remain authoritative; indices can be deleted and rebuilt.

## 26. Memory management

Memory pressure commonly stems from:
- Excessive AST nodes.
- Duplicated `String`s.
- Reference object and collection overhead.
- Long-lived source buffers.
- Duplicate semantic models.
- Accumulated diagnostics and traces.
- Old snapshots still referenced.
- Unbounded caches.
- Parallel tasks driving high peak memory.

Mitigations:
- Use compact representations and IDs.
- Reduce duplicate text/metadata.
- Load lazily.
- Release unneeded source buffers.
- Bound caches and diagnostic retention.
- Use weak/soft references only when semantics allow.
- Measure retained heap and allocation rates.
- Bound concurrency according to memory budgets.
- Prune old snapshots when no consumers remain.

Avoid relying on weak references for everything. A semantic fact reclaimed mid-operation can cause repeated reloads or inconsistent results. Lifetimes should be managed explicitly by workspace/session/snapshot.

## 27. Garbage collection and allocation pressure

In garbage-collected runtimes, heavy object allocation causes GC pauses and throughput loss. Even short-lived allocations numbering in the millions exert substantial pressure.

Measure:
- Allocation rate.
- Young/old generation behavior.
- Pause times.
- Retained heap.
- Object counts by type.
- Full GC frequency.
- Peak memory during full analysis.

Object pooling sometimes helps but complicates code and prolongs memory retention. Use it only after profiling proves specific allocations are a bottleneck and pooling avoids contention.

## 28. I/O and source access

Large models often span thousands of files. I/O becomes a bottleneck if tools read files sequentially or re-read contents repeatedly.

Techniques:
- File inventories and metadata caches.
- Incremental content hashing.
- Batched reads.
- Memory-mapped files where suitable.
- Asynchronous I/O.
- File system watch services/events.
- Ignoring generated/build/vendor directories by policy.
- File size limits.
- Avoiding full filesystem scans on every operation.

File watchers can drop or coalesce events. Systems should reconcile via periodic scans/hashes or upon detecting event gaps rather than treating watchers as infallible.

## 29. Reference indices and find references

Find-references on large models should not scan every file on demand. As semantic analysis resolves references, build a reverse index:

~~~text
ReferenceIndex:
  targetSymbolId -> [
    sourceFileId,
    sourceNodeId,
    sourceSpan
  ]
~~~

When a user triggers find-references, the system consults the index and reads only relevant source spans.

The index must update when:
- References are added/removed.
- Symbols are renamed.
- Scope/imports change resolution targets.
- Modules are deleted.
- Files are moved or change namespaces.

Reference indices must be tied to snapshots/versions to avoid returning positions from stale revisions.

## 30. Incremental diagnostics

Large models can yield tens of thousands of diagnostics. Manage them per file or partition instead of regenerating one giant global list.

Each diagnostic should carry:
- Stable code.
- Source URI and span.
- Severity.
- Message.
- Owner/analyzer.
- Document version or model snapshot.
- Optional related locations.

When a file changes, clear and recompute diagnostics belonging to that file or affected dependency region. Cross-file diagnostics require dependency tracking to avoid becoming stale.

The UI should cap displayed diagnostics or group by module, severity, and code, maintaining total counts separately from paged lists.

## 31. Code generation on large models

Generators consume semantic models and produce thousands of artifacts. Strategies include:

- Generate per module or target.
- Generate only affected portions.
- Stream output instead of holding all generated text in memory.
- Use precompiled templates.
- Reuse outputs when fingerprints match.
- Separate generation planning from file writing.
- Write to staging and publish atomically in batches.
- Record manifests and checksums.
- Cap parallel workers based on I/O and memory.

If a generator produces a single large aggregated file, incremental generation is harder. Output can be split by symbol/module or written as intermediate artifacts merged by a separate task.

Never write directly to final outputs mid-generation if consumers might observe a mix of old and new files.

## 32. Parallel generation and deterministic output

Independent modules can generate in parallel, but file write order, map iteration, or diagnostic merging can become non-deterministic.

To ensure deterministic output:
- Sort modules/symbols by stable keys.
- Never depend on hash map iteration order.
- Fix encodings and newline conventions.
- Omit varying timestamps unless needed.
- Normalize path separators.
- Define collision policies.
- Merge partial outputs in a deterministic order.
- Ensure generator plugins are thread-safe.

Results should match between single-worker and multi-worker runs, except for metadata intentionally allowed to vary.

## 33. Large models and distributed processing

When a workspace exceeds single-process limits or requires multi-machine execution, analysis or generation can be distributed.

An architecture may include:
- A coordinator building an execution plan.
- Workers receiving partitions and input fingerprints.
- Workers fetching required dependency artifacts.
- Workers returning semantic summaries or generated artifacts.
- The coordinator merging results and diagnostics.

Distribution suits batch analysis or CI. For low-latency editor operations, network round-trips often outweigh gains; local incremental analysis is typically better.

Concerns to address:
- Partition ownership.
- Serialization/versioning.
- Retries and idempotency.
- Worker failures.
- Cache locality.
- Data transfer sizes.
- Snapshot consistency.
- Security and tenant isolation.

Avoid arbitrary partitioning when cross-partition symbol resolution or dependencies cause excessive round-trips. Shared interface summaries or symbol indices reduce transfer costs.

## 34. Measuring performance: latency, throughput, and memory

Optimization requires numbers. Useful metrics include:

| Metric | Meaning |
|---|---|
| Cold startup | Time to open workspace without caches |
| Warm startup | Reopen time with indices/caches |
| Parse time | Time spent parsing source |
| Resolution time | Time resolving symbols/references |
| Analysis time | Type checking and validation time |
| Incremental latency | Response time after an edit |
| Navigation latency | Go-to-definition/find-references latency |
| Generation time | Artifact emission time |
| Peak heap | Maximum heap memory used |
| Retained heap | Memory retained after operation |
| Allocation rate | Rate of object creation |
| Cache hit rate | Ratio of reused results |
| CPU utilization | CPU usage level |
| I/O throughput | Read/write rate |

Measure p50, p95, and p99 for interactive operations. An operation averaging 50 ms yet occasionally taking 5 seconds still yields a poor user experience.

## 35. Benchmarks and realistic workloads

Benchmarks must reflect real models:
- File counts and size distributions.
- Symbol/reference counts.
- Dependency depth and graph density.
- Rate of changed files.
- Editor edit frequency.
- Concurrent consumer queries.
- Cold/warm cache states.
- Largest module.
- Generator targets and output sizes.

Cover diverse workloads:
1. Cold full workspace load.
2. Warm workspace reopen.
3. Editing a local field.
4. Changing a public type referenced by many modules.
5. Renaming a symbol.
6. Find-references on a widely used symbol.
7. Full validation.
8. Generating one module.
9. Full generation.
10. Visualization overview and drill-down.

A single run on a synthetic model may miss real bottlenecks. Persist datasets, tool versions, and configurations to compare across releases.

## 36. Profiling and locating bottlenecks

A profiling workflow:

1. Identify the specific slow operation.
2. Build a reproducible workload.
3. Measure a baseline and break down timing by phase.
4. Capture CPU profiles, allocation profiles, and memory snapshots.
5. Locate hot paths or retained objects.
6. Formulate an optimization hypothesis.
7. Change one factor.
8. Re-run the workload and compare.
9. Verify correctness and cache invalidation.
10. Record results.

CPU profiles show which functions spend CPU. Allocation profiles reveal frequently allocated objects. Heap dumps find retained graphs. I/O traces measure disk or network waits.

Never optimize on gut feeling or look only at total build time. A slow build might spend most of its time downloading dependencies rather than processing the model.

## 37. Algorithmic complexity

Operations on large models must consider complexity:

- Full scan of N nodes: O(N).
- Hash index lookup: O(1) average.
- Balanced tree lookup: O(log N).
- Sorting N elements: O(N log N).
- All-pairs comparison: O(N²).
- Graph traversal: O(V + E).
- Full workspace recomputation per edit: O(N) each time.
- Incremental update: near O(K) for affected region K when dependency indices are accurate.

Nested loops over all nodes can easily become O(N²). For example, finding a parent by scanning all nodes for each child is very costly; a parent-ID map reduces it to near linear.

However, theoretical complexity does not replace profiling. Constant factors, allocations, cache locality, and I/O often dominate in practice.

## 38. Query limits and workload control

Model query APIs should enforce limits:
- Maximum page size.
- Result count limits.
- Timeouts.
- Cancellation.
- Traversal depth.
- Maximum graph expansion.
- Mandatory filters for broad queries.
- Per-consumer rate limits.
- Projections to shrink payloads.

Example:

~~~text
query references(symbolId)
    pageSize 100
    timeout 2s
    includeLocations true
~~~

If clients need all results, provide cursors or streaming APIs. Avoid returning huge collections in one response and holding all objects in memory.

Particularly heavy queries such as "find all cross-workspace dependencies" can run in the background returning a job ID instead of blocking editor threads.

## 39. Concurrency and snapshot consistency

While users edit a DSL, background analyzers may be reading the model. If an analyzer observes half old state and half new state, results become inconsistent.

One solution is immutable snapshots:
- Every edit produces a new model revision.
- Readers pin a specific snapshot.
- Writers construct the next snapshot.
- Upon completion, consumers switch to the new revision.
- Old snapshots are freed when no readers remain.

Tie diagnostics, indices, and generated artifacts to their corresponding revisions. If results from an older snapshot finish after a newer snapshot, the scheduler should discard them or mark them stale.

Do not lock the entire workspace during long analyses if the editor must stay responsive. Snapshot reads plus delta publication typically reduce lock contention.

## 40. Managing erroneous or incomplete models

While typing, DSL input is often temporarily invalid. A large model must not lose all tooling support just because one file has a syntax error.

Strategies:
- Keep the most recent valid syntax tree for unchanged parts.
- Emit error nodes for regions failing to parse.
- Mark unresolved semantic facts as unknown.
- Continue analyzing independent modules.
- Block production code generation from invalid models.
- Report diagnostics per file.
- Distinguish stale results from current results.

Partial models are valuable for editors, completion, and navigation. Generators and deployments, however, must require appropriately validated models.

## 41. Precise incremental invalidation

An incremental system must know which parts are affected. Over-invalidation hurts performance; under-invalidation produces wrong results.

Example—renaming a field:
- The declaring module's symbol index changes.
- References to the symbol may require re-resolution.
- Validators depending on the field name must re-run.
- Generators emitting classes/schemas may be affected.
- Unrelated documentation can remain cached.

Dependencies can be classified by change type:
- Syntax-only.
- Public signature.
- Type.
- Value/constant.
- Documentation.
- Annotation/metadata.
- Import/namespace.
- Generator configuration.

A dependency summary can record which kind of fact a consumer depends on, enabling sharper invalidation.

## 42. Limits and graceful degradation

Models can grow beyond what current hardware handles smoothly. Rather than hanging or exhausting memory, tools should degrade gracefully:

- Index only open modules.
- Defer full validation.
- Cap graph visualization.
- Disable expensive analyses via configuration.
- Run background tasks with progress reporting.
- Let users choose scope.
- Report clearly which parts remain unanalyzed.
- Keep basic operations like local parsing and navigation responsive.

Never display a "valid" status when validators were actually skipped due to resource limits. Partial/deferred status must be visible.

## 43. Testing performance and correctness

Optimizing large models requires testing both results and resources.

### 43.1. Correctness tests

- Name resolution matches between full and incremental analysis.
- Diagnostics do not go stale.
- Reference indices return complete locations.
- Cache hits match fresh computations.
- Lazy and eager loading yield identical semantics.
- Parallel and sequential analyses yield identical results.
- Old snapshots never mix with new snapshots.
- Partition merges never drop symbols or edges.

### 43.2. Performance tests

- Cold/warm startup.
- Full and incremental parsing.
- Full/incremental type checking.
- Find-references.
- Graph queries and visualization.
- Per-module and full-workspace generation.
- Peak/retained heap.
- Allocation rate.
- Cache hit/miss ratios.
- Concurrent editor requests.

### 43.3. Stress tests

- Models several times larger than normal.
- Dense graphs with many dependency cycles.
- Very large single files.
- Deeply nested structures.
- Rapid edits.
- Simultaneous edits across many modules.
- Cache corruption.
- Worker cancellation/failures.
- Near-full disk.
- Memory pressure.

Performance tests should track thresholds or trends, run in relatively stable environments to minimize noise.

## 44. Workflow for optimizing large models

Apply in sequence:

1. **Define the workload:** clarify whether scale comes from nodes, edges, files, or update rates.
2. **Measure baselines:** latency, throughput, memory, and I/O.
3. **Profile bottlenecks:** parsing, indexing, resolution, validation, queries, or generation.
4. **Choose representations:** compact nodes, IDs, string tables, or hybrid storage.
5. **Build indices:** symbol, reference, and dependency indices.
6. **Partition:** modules or bounded contexts with clean boundaries.
7. **Load on demand:** eager metadata, lazy AST/semantic details.
8. **Compute incrementally:** parse, resolve, validate, and generate only changed regions.
9. **Cache by fingerprint:** version all dependencies and configurations.
10. **Schedule in parallel:** bound workers and apply backpressure.
11. **Bound queries/visualizations:** pagination, cancellation, and level of detail.
12. **Manage snapshots and memory:** release stale data and cap caches.
13. **Verify correctness:** compare full vs. incremental, cached vs. uncached, and parallel vs. sequential.
14. **Re-measure:** compare on the same workload and document trade-offs.

## 45. Design principles

- **Measure before optimizing:** identify bottlenecks with reproducible workloads.
- **Choose representations for the workload:** object graphs, node tables, and columnar layouts each have trade-offs.
- **Separate syntax from semantic facts:** avoid duplicating metadata.
- **Use stable IDs:** do not rely on line numbers or parse order.
- **Index frequent operations:** symbol, reference, and dependency lookups must not scan the whole model.
- **Control lazy loading:** identical queries must return identical semantics regardless of load order.
- **Partition along meaningful boundaries:** modules need clear, sufficiently independent dependencies.
- **Incrementally follow dependencies:** recompute only affected parts, defaulting to correctness when uncertain.
- **Key caches with fingerprints:** cache hits must match fresh computation.
- **Bound concurrency by memory:** excessive parallelism spikes peak heap.
- **Cancel stale work:** editors should not drain queues of outdated revisions.
- **Paginate and cancel queries:** never materialize huge results for UIs.
- **Visualize with levels of detail:** overviews, clusters, and drill-downs help users navigate scale.
- **Manage snapshots consistently:** diagnostics and artifacts must align with exact model revisions.
- **Degrade transparently:** partial analysis must be clearly marked, never reporting false validity.
- **Test correctness alongside performance:** optimizations must not lose references or diagnostics.
- **Keep source as the source of truth:** persistent indices and caches are rebuildable, never replacing original DSL source.

Large models require DSL tooling to be engineered like a data system equipped with indices, dependencies, snapshots, and incremental computation strategies. With compact representations, indexed lookups, on-demand loading and analysis, fingerprint-based caching, bounded queries, and resource-aware task scheduling, tooling can scale to large workspaces while maintaining interactivity and correctness.
