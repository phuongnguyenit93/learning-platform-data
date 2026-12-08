# AST Caching

## What is AST caching in DSL performance?

A domain-specific language (DSL) typically has to parse source text into a syntactic structure before performing type checking, name resolution, plan construction, or execution. That structure is commonly represented as an Abstract Syntax Tree (AST).

Parsing can be CPU-intensive and allocate many objects, especially when DSL source is large, split across many modules, or evaluated repeatedly. Within a host application, the same rule, query, workflow, or template file may be evaluated many times under different contexts. Reading and re-parsing unchanged source every time wastes substantial work.

**AST caching** stores ASTs previously built from source so subsequent uses can reuse them rather than re-parsing. The cache must accurately identify the source and parsing options that produced the AST, manage entry lifecycles, invalidate entries when dependencies change, and cap memory usage.

For example, a host application loads a rule:

~~~text
RULE discount {
  WHEN customer.segment == "VIP"
   AND order.total >= 1000000
  THEN order.total * 0.10
}
~~~

On the first run, the parser reads the source and builds the AST. Subsequent executions can retrieve the AST from the cache as long as the source, grammar version, and parser configuration remain compatible. The runtime still creates a fresh execution context, supplying different customer and order data, and evaluates the same AST.

AST caching is especially valuable when:

- A DSL module is loaded and executed repeatedly.
- Multiple requests share common rule or query definitions.
- A host application runs many sessions against the same source set.
- A language server continuously handles document edits and analysis requests.
- A workflow engine spawns many process instances from the same definition.
- A compiler or interpreter needs shorter startup and parse times.
- Multiple modules import the same dependency.
- Source changes infrequently while invocation volume is high.

AST caching does not eliminate all processing steps. After fetching an AST, the system may still need semantic analysis, type checking, symbol resolution, optimization, or compilation. Those outputs have distinct dependencies and typically require separate caches.

## What is an AST and why can it be reused?

An AST is a structural representation of source after the parser identifies tokens and syntactic relationships. It strips away purely textual details while preserving structure needed for downstream phases.

For example, the expression:

~~~text
price * quantity + tax
~~~

Can be represented as:

~~~text
        Add
       /   \
    Multiply  Name(tax)
     /    \
 Name(price) Name(quantity)
~~~

The AST reflects that multiplication executes before addition according to expression structure.

### What does an AST typically contain?

An AST node may contain:

- Node kind, such as `BinaryExpression`, `CallExpression`, or `IfStatement`.
- Child nodes.
- Identifiers or literal values.
- Operators.
- Source spans (start and end positions in source).
- Parser-generated annotations.
- Metadata for diagnostics or tooling.

Some systems retain trivia such as comments or whitespace in a concrete syntax tree (CST), whereas an AST focuses on syntactically meaningful structure. The cache must track exactly which tree form it stores and which metadata consumers expect.

### Why can an AST be reused?

If source text has not changed and parser configuration is equivalent, the resulting syntactic structure is typically identical. An AST must not embed per-run state such as:

- Current user.
- Tenant context.
- Database connections.
- Request IDs.
- Current transactions.
- Runtime variable values.
- Results from host service calls.
- Point-in-time authorization decisions.

Such data belongs in execution contexts or semantic/runtime layers. Embedding it in a shared AST risks leaking one request's state into another or makes safe reuse impossible.

### Immutable ASTs

A common design makes the AST immutable after parsing. Consumers read nodes without mutating the shared tree.

If semantic analysis must attach extra information, build a separate semantic model or store annotations in a version-tagged side table. This prevents one request from mutating symbol bindings on an AST while another reads the same tree.

## Where AST caching sits in a DSL processing pipeline

AST caching sits after parsing and before downstream processing stages:

~~~text
DSL source
    |
    v
Source identity and version
    |
    v
AST cache lookup
    |
    +---- cache hit ----> Reuse AST
    |
    +---- cache miss ---> Lexer and parser
                              |
                              v
                         Build AST
                              |
                              v
                         Store AST
    |
    v
Name resolution / semantic analysis
    |
    v
Type checking
    |
    v
Logical plan / compilation
    |
    v
Execution
~~~

One implementation may combine lexing and parsing behind the same cache boundary, while another caches token streams separately. Clearly defined cache boundaries are essential.

### Parse cache vs. AST cache

These terms are often used interchangeably, though distinctions can be drawn:

- Parse cache stores parser output, typically an AST or syntax tree.
- Token cache stores the lexer-produced token stream.
- AST cache stores parsed syntax trees, potentially with source metadata.
- Semantic cache stores symbol resolution, type checking, or module dependency results.
- Compiled artifact cache stores bytecode, execution plans, or compiled code.

A cache infrastructure may hold multiple artifact layers, each requiring appropriate keys and invalidation.

### Never cache the whole pipeline under one naive key

An AST may stay unchanged while schemas or host function registries change, requiring semantic models to recompute. Physical plans may change when indices or backend capabilities change. Storing all layers under one entry keyed solely on source text risks serving outdated downstream artifacts.

Separate caches per artifact and its dependencies, or build dependency fingerprints covering every influencing input.

## Performance benefits and costs of AST caching

AST caching reduces lexer and parser invocations. Net gains depend on cache hit ratios, parse costs, and cache management overhead.

### Reduced CPU

Parsing large source creates many nodes and runs extensive grammar checks. When source is reused, reusing the AST avoids repeating that work.

### Reduced allocations and garbage collection

Parsers allocate tokens, nodes, lists, and helper objects. Caching cuts repeated allocations, though retaining ASTs longer increases live heap occupancy. Balance allocation savings against keeping stale trees around.

### Lower latency

When requests repeatedly parse the same module, cache hits shorten pre-execution setup. However, AST caching does not eliminate context construction, semantic analysis, or host API calls.

### Faster startup

Hosts can preload critical modules into the cache prior to serving traffic, shifting parse work to startup or warmup. Avoid preloading huge libraries if most modules go unused.

### Cache management costs

Caching incurs overhead:
- Key computation and dependency checks.
- Synchronization when concurrent requests miss simultaneously.
- Retaining ASTs and source metadata.
- Eviction and cleanup.
- Serialization for persistent caches.
- Invalidation when sources or grammars change.
- Metrics and diagnostics.

For tiny DSLs where each source runs once, caching may add net overhead. Measure realistic workloads before deciding.

## Cache key design

Cache keys determine which ASTs can be safely reused. Weak keys risk returning wrong ASTs; overly narrow keys hurt hit ratios by missing equivalent sources.

A conceptual key:

~~~text
AstCacheKey
  sourceIdentity
  contentDigest
  languageVersion
  grammarVersion
  parserOptions
  featureSet
  encoding
~~~

Not every system needs every field. Keys must capture all inputs capable of altering AST structure.

### Source identity

Source identity may be:
- Module ID.
- Workspace file ID.
- Normalized URI.
- Repository resource ID.
- Logical name in a module registry.

Identity supports per-resource entry management and invalidation on file changes. Path alone is insufficient, however: file contents can change while paths stay constant.

### Content hashes

A content digest or hash precisely identifies source text. When contents match, systems may consider sharing ASTs across resources.

Hashes must cover bytes or text under a documented normalization rule. If the parser distinguishes encodings, newlines, or Unicode normalization, improper normalization causes key collisions across semantically distinct inputs.

A safe approach hashes the exact input presented to the parser along with encoding and relevant parser options.

### Language and grammar versions

Identical source can parse differently when:
- The DSL upgrades versions.
- The grammar adds keywords.
- Operator precedence changes.
- Syntax features are toggled.
- Extension grammars are registered.
- Parser bugs affecting tree structure are fixed.

Include grammar and feature-set versions or fingerprints in cache keys.

### Parser options

Options influencing AST structure include:
- Strict vs. permissive mode.
- Macro expansion.
- Feature flags.
- Dialects.
- Case sensitivity.
- Extension registries.
- Error recovery modes.
- Preprocessor definitions.

Two parses using different options must not share an AST unless those options are proven not to alter tree structure.

### Imports and includes

A file's AST usually reflects only that file's syntax. If the parser expands macros or includes during parsing, dependency content can alter the AST. In that case, include dependency fingerprints in the key, or keep unresolved include nodes in the AST and resolve dependencies at the semantic layer.

Clarify whether includes occur at parse time or semantic time. Never ignore dependencies just because the root file is unchanged.

### Avoid keys based purely on modification timestamps

File modification timestamps have coarse granularity, can be copied on checkout, or may update unreliably. Distinct contents can share identical timestamps. Content hashes are more reliable; timestamps work best as an optimization heuristic backed by verification.

## Cache entries and metadata

An entry can store:

~~~text
AstCacheEntry
  key
  ast
  sourceLength
  sourceDigest
  sourceVersion
  parserVersion
  createdAt
  lastAccessedAt
  estimatedSizeBytes
  dependencyFingerprint
  diagnostics
~~~

### AST and source ownership

AST nodes often reference source buffers for source spans or lazy text slicing. If the cache retains the AST without the buffer, diagnostics may fail to extract text. If every AST pins a huge buffer, cache memory grows substantially.

Choose a clean strategy:
- AST retains an immutable source snapshot.
- AST stores source ID and spans, while a source store manages buffers.
- Cache stores source and AST together in one size-accounted entry.
- AST keeps essential metadata while source text is retrieved from a version store.

### Source versions

In editors or reloadable hosts, distinguish document versions. An AST from version 12 must never satisfy a request for version 13 if source changed.

Versions can be monotonically increasing document versions, content digests, or repository revisions. Do not trust client-supplied version numbers without binding them to actual content.

### Diagnostics

Parsers may emit recovery ASTs alongside diagnostics for invalid source. Decide whether errors are cached.

Options include:
- Cache only error-free parses.
- Cache both recovery ASTs and diagnostics.
- Negatively cache parse errors briefly.
- Avoid caching errors caused by missing context or unready dependencies.

When caching diagnostics, source versions must match. Stale diagnostics must never appear against newer source versions.

### Size accounting

Node count alone misrepresents memory footprint because nodes retain strings, lists, source buffers, and metadata. Estimate entry size from:
- Node count.
- Token count.
- Total string sizes.
- Source byte length.
- Collection entry counts.
- Empirically measured runtime overhead.

Size accounting need not be byte-exact, just consistent enough to enforce cache bounds.

## Cache lookup and miss handling

When an AST is needed, the loader constructs a key and checks the cache.

~~~text
getAst(source, parserConfig):
    key = createKey(source, parserConfig)

    entry = cache.get(key)
    if entry exists:
        return entry.ast

    ast = parser.parse(source, parserConfig)
    cache.put(key, ast)
    return ast
~~~

This model is simplified. Real implementations must handle concurrency, parse errors, cancellation, and invalidation.

### Cache hits

On a hit, verify the entry remains valid by version and dependencies. If keys already incorporate all immutable dependencies, lookups simplify.

### Cache misses

On a miss, the parser builds a new AST. Afterward, verify the requested source version is still current. If source changed mid-parse, do not publish stale trees under keys belonging to newer versions.

### Cache bypasses

Situations warranting cache bypass:
- Debug modes forcing fresh parses for investigation.
- Uncacheable parser options.
- Sources exceeding max cacheable size limits.
- Non-deterministic syntax constructs per parser contract.
- Tests asserting parser invocation.
- Active migrations or global invalidation windows.

Bypassing should be explicit and tracked via metrics.

### Parse failures

On parse failure, caches can omit entries to avoid persisting errors long-term. Yet editors repeatedly query identical invalid source; re-parsing constantly wastes CPU. Negative caching helps when keyed by content digest and invalidated properly.

## Cache invalidation

Invalidation prevents stale entries from being served after an influencing input changes. This is critical to avoiding wrong results.

### Invalidation on source changes

When a file or document changes:
- Increment source version.
- Compute new digest.
- Mark old entries non-current.
- Build a new AST when needed.
- Prevent new requests from receiving old ASTs.

Old entries may remain temporarily for in-flight requests if ASTs are immutable, then get evicted once no consumers remain.

### Invalidation on grammar changes

When DSL versions or grammars change, entries built by older parsers become invalid. Namespacing caches by grammar fingerprint prevents accidental reuse.

### Invalidation on parser options

Changing strict mode, macro settings, or extension registries can alter ASTs. Include options in keys or trigger invalidation.

### Dependency invalidation

If ASTs expand includes or macros, dependency edits invalidate parent trees. A dependency graph identifies entries requiring invalidation.

### Explicit invalidation

APIs can support invalidating:
- A single source ID.
- A module.
- A namespace by language version.
- A tenant or workspace cache.
- All entries depending on a grammar/plugin version.

Avoid defaulting to clear-all on minor changes, which destroys locality and triggers parse spikes.

### Invalidation and in-flight requests

If a request is actively using an old AST when new source publishes, allow the old request to finish on its snapshot while routing new requests to the new version. Version pinning or reference counting prevents premature release while consumers remain active.

## Dependency tracking and module graphs

DSLs commonly support module imports, includes, macros, schema references, or extensions. An AST can depend on other files if preprocessing or parsing expands them.

Example:

~~~text
MODULE checkout {
  IMPORT "common/types.dsl"
  IMPORT "common/expressions.dsl"

  RULE validateOrder {
    ...
  }
}
~~~

If the parser inlines imports into `checkout`'s AST, changing `common/types.dsl` must invalidate `checkout`'s AST. If imports produce only reference nodes, `checkout`'s AST can remain cached while semantic dependencies or compiled artifacts invalidate separately.

### Dependency fingerprints

Fingerprints can combine:
- Root module source digest.
- List of dependency IDs.
- Digest/version of each dependency.
- Grammar and extension versions.
- Preprocessor configuration.

Compute fingerprints in canonical order so identical graphs yield identical keys.

### Dependency graphs

The cache manager can store a reverse dependency graph:

~~~text
common/types.dsl
       |
       +----> checkout.dsl
       |
       +----> billing.dsl

common/expressions.dsl
       |
       +----> checkout.dsl
~~~

When `common/types.dsl` changes, the manager locates dependent artifacts needing invalidation. Distinguish dependencies affecting ASTs from dependencies affecting only semantic models or compiled plans to avoid over-invalidation.

### Cycles

Import cycles may be forbidden or allowed depending on DSL semantics. The cache manager must avoid infinite recursion when traversing dependencies by marking visited nodes and detecting cycles.

## AST caching and incremental parsing

In editors or language servers, source changes character by character. Re-parsing entire files on every keystroke is costly.

Incremental parsing updates the syntax tree from edit ranges or small deltas. AST caches can store recent versions or reusable structures across versions.

### Document versions

Clients emit `didChange` notifications with incrementing versions. Servers apply edits sequentially to construct source snapshots. Cache entries must bind to versions or content digests.

### Reusing subtrees

Incremental parsers can reuse subtrees unaffected by edits. Requirements include:
- Accurate source range updates.
- Immutable or copy-on-write nodes.
- Identifying grammar regions impacted by edits.
- Safe updates of parent/child links.
- Recomputing old diagnostics inside changed regions.

### Edit locality

Edits inside comments may leave semantic ASTs unchanged if the DSL ignores comments. Edits to delimiters or keywords can affect wider regions. Incremental parsers must understand grammar context to bound invalidation.

### Version history

Retaining several recent AST versions supports:
- Late completion requests targeting older document versions.
- Ongoing background diagnostics.
- Cancellation and retries.
- Tree comparisons across versions.
- Incremental re-parsing from the nearest prior version.

Do not retain unbounded document histories; cap version count or total bytes.

### Full parse fallbacks

When edits cannot be applied safely, fall back to a full parse rather than corrupting trees. Common triggers include:
- Invalid edit ranges.
- Missing versions.
- Desynchronized grammar state.
- Encoding changes.
- Violated reuse invariants.

Track fallback counts so teams can assess whether incremental parsing is effective.

## Concurrency, single-flight, and cache stampedes

Multiple requests may concurrently ask for an uncached module. If every request parses independently, CPU is wasted on redundant work.

### Single-flight

Single-flight guarantees only one computation runs per key while other callers await the shared result:

~~~text
Request A ----\
Request B -----+----> Parse key K once ----> Shared AST
Request C ----/
~~~

Upon completion, the result publishes and all callers receive the same entry. On parse failure, define whether all waiters observe the error or another caller retries.

### Per-key locks

Per-key locking prevents duplicate parsing without blocking unrelated modules behind a coarse global cache lock.

### Promise/future caches

Alternatively, store the in-flight future in the cache. Subsequent requests join the existing future rather than starting another parse.

Handle edge cases carefully:
- Future failures.
- Caller cancellation.
- Computation timeouts.
- Invalidation arriving mid-parse.
- Source versions changing before publication.
- Ensuring one canceled waiter does not abort computation still needed by other callers.

### Cache stampedes after eviction

When a hot entry is evicted or cleared, many concurrent misses can hit at once. Single-flight, controlled warmups, and well-tuned eviction mitigate spikes.

### Reentrancy and dependency loading

Parsers or loaders may request dependency ASTs while parsing a parent module. Cache managers must support graph loading and cycle detection without deadlocking per-key locks.

## Thread safety and AST ownership

AST caches are shared mutable infrastructure serving immutable ASTs across threads. Ownership and thread-safety rules must be explicit.

### Immutable trees

Once published, ASTs must never be mutated. Consumers needing annotations should use:
- Separate semantic side tables.
- Copy-on-write nodes.
- Immutable wrappers.
- Analysis results keyed to source versions.

### No request state inside nodes

Never attach current user, execution results, or mutable variable bindings to shared AST nodes. Every execution gets its own environment or frame.

### Safe publication

Publish ASTs to the cache only after parsing completes and all nodes are fully initialized. Never expose partially constructed trees.

### Eviction while in use

Eviction from the cache does not immediately free objects still referenced by active requests. Managed runtimes keep referenced objects alive automatically; native memory or explicit resources require reference counting or leases.

### Memory visibility

In multi-threaded runtimes, cache maps and entry metadata require proper synchronization or concurrent structures. Synchronize not only the map, but also entry states, futures, and dependency graphs.

## Eviction strategies and memory limits

ASTs can be large and long-lived. Caches must enforce limits to avoid unbounded memory growth.

### LRU

Least Recently Used evicts entries not accessed recently. LRU works well when recency predicts reuse.

A drawback is that one-off scans over many modules can flush hot entries out of the cache.

### LFU

Least Frequently Used keeps frequently accessed entries. LFU fits workloads with steady hot sets, though frequency aging is needed so stale once-hot entries do not linger forever.

### TTL

Time-to-Live expires entries after an interval. TTL helps enforce freshness requirements, though ASTs of immutable source need not expire as long as digests and versions match.

TTL is no substitute for source-change invalidation.

### Size-based eviction

Weight- or byte-based limits outperform entry-count limits because tiny and massive ASTs differ vastly in cost.

Configurable limits include:
- Total cache budget.
- Maximum single entry size.
- Maximum entries per workspace.
- Maximum source size.
- Maximum retained document versions.
- Separate budgets for parsed ASTs and semantic metadata.

### Admission policies

Not every AST warrants caching. Consider skipping:
- Tiny one-off sources.
- Sources exceeding max entry size.
- Unstable erroneous parse outputs.
- Low-hit-probability entries.
- Ephemeral or untrusted sources prohibited from retention.

Base admission policies on measurements; overly complex rules can cost more than they save.

### Cache partitioning

Caches can partition by:
- Tenant.
- Workspace.
- Language version.
- Module namespace.
- Trust boundary.
- Runtime instance.

Partitioning stops one tenant or project from monopolizing cache space and prevents cross-boundary entry sharing.

## Cache memory and garbage collection

ASTs consist of many small objects, creating notable overhead relative to raw source size.

### Estimating footprint

Account for:
- Object headers.
- Pointers/references.
- Child lists.
- String storage.
- Source buffers.
- Symbol text.
- Span metadata.
- Auxiliary indices.
- Shared subtrees.

A 1 MB source file can produce an AST occupying many megabytes of heap depending on runtime and representation.

### Retaining source buffers

Allocating per-node substrings inflates memory via string duplication. Letting every node reference a large source buffer lets a tiny subtree pin the entire file buffer. Pick representations carefully.

### Weak references

Weak references let GC collect ASTs once no strong consumer references remain, despite weak cache entries. This reduces retention pressure at the cost of unpredictable hit ratios and repeated reparsing.

Weak caches do not replace size budgets or observability.

### Segmented caches

Separating hot and cold caches, or partitioning per workspace, prevents bursts in one workload from evicting essential entries in another.

### GC pressure

Monitor heap used, allocation rates, pause times, and retained cache size. Caching lowers short-term allocations while increasing live sets and GC work—measure both sides.

## Negative caching and parse-error caching

In editors, source is often incomplete while typing. Parsers emit diagnostics alongside recovery trees, which subsequent requests can reuse until source changes.

### Negative caching

Negative caches record that a key failed to parse or resolve, avoiding repeated failures while dependencies remain unavailable.

### Conditions for caching errors

Distinguish failure classes:
- Content-dependent syntax errors: cacheable by content digest.
- Module not found: depends on search paths and registry versions.
- Permission denied: depends on principal and policy version.
- External service unavailable: avoid long caching like syntax errors.
- Cancellation: not a parse failure; generally do not cache as an error.

### Recovery ASTs

Parsers can build partial ASTs so editor completion and diagnostics keep working. Entries must record partial/recovered status and diagnostics. Execution consumers typically demand error-free ASTs, whereas language servers accept recovery trees.

### TTLs and invalidation

Negative entries require TTLs or invalidation on dependency/policy updates. Caching module-not-found indefinitely would hide newly installed plugins or added modules.

## Persisted AST caches and cross-process sharing

AST caches usually live in single-process memory. Some systems persist caches to disk or share them across processes to cut startup times.

### Disk caches

Disk caches store serialized ASTs alongside:
- Cache key.
- Parser/grammar version.
- Serialized format schema version.
- Source digest.
- Dependency fingerprint.
- Checksum.
- Creation metadata.

Verify metadata and checksums before loading persisted entries.

### Serialization compatibility

Internal AST classes evolve across runtime versions. Serialized caches need explicit format versions with migration or invalidation on incompatibility.

Never deserialize untrusted objects from user-writable cache locations; unsafe deserialization creates a security attack surface.

### Shared caches

Workers can share an object store or distributed cache. Evaluate:
- Network latency vs. parse cost.
- Serialization/deserialization overhead.
- Cache stampedes.
- Tenant isolation.
- Access control.
- Version namespaces.
- Eviction and consistency.
- Fallback behavior if the cache service fails.

Distributed AST caches pay off only when parsing is expensive and reuse is high. For small ASTs, local memory caches are faster and simpler.

### Cache fallbacks

If disk or distributed caches fail or miss, fall back to parsing source. Caching is an optimization, never the sole durable source of DSL definitions.

### Content-addressed caches

Content-addressed caches keyed by content digest allow sharing artifacts across workers when parser versions and options align. This suits build systems, provided keys include complete dependency and toolchain fingerprints.

## Security and trust boundaries

ASTs contain source text, identifiers, literals, and sensitive metadata. Caches must enforce the same security policies as source.

### Prevent unintended cross-tenant sharing

Immutable artifacts depending solely on public source and parser config may be shared according to policy. If an AST includes resolved paths, source locations, macro expansions, or internal metadata, partition along security boundaries.

### Cache poisoning

Cache poisoning occurs when an attacker plants forged entries or tricks systems into accepting entries from different source. Mitigate via:
- Content digests.
- Authenticated cache namespaces.
- Checksums or signatures on persisted artifacts.
- Parser/grammar version verification.
- Never trusting client-supplied keys.
- Verifying source identity and digest together.

### Path traversal and source identity

When storing cache files by module path, canonicalize paths and avoid constructing file paths directly from raw input. Resolve module IDs strictly within allowed workspaces or namespaces.

### Sensitive source

ASTs may contain literals like tokens, connection strings, or sensitive queries. Never dump full ASTs into logs or telemetry. Persisted caches need access control, encryption at rest where appropriate, and retention policies.

### Plugins and grammar extensions

Extensions may introduce node types or parser hooks. Entries built under old extension versions must not load under incompatible registries. Authenticate plugin code and metadata under trust policies.

## AST caching in host applications

Host applications call DSLs from many places: request handlers, schedulers, background workers, APIs, plugins, and admin tools.

### Cache ownership

Decide whether the cache belongs to:
- A DSL runtime instance.
- An application process.
- A workspace.
- A tenant.
- A module registry.
- A shared service.

Overly local caches duplicate memory; overly global caches complicate security and invalidation.

### Dependency injection

Hosts can expose AST caches behind an abstraction:

~~~text
AstCache
  get(key)
  put(key, ast, metadata)
  invalidate(sourceId)
  invalidateNamespace(namespace)
  stats()
~~~

Parsers and loaders program against the interface rather than coupling directly to LRU or distributed implementations. Tests can inject simple in-memory fakes.

### Lifecycle

Initialize caches before accepting traffic and shut them down cleanly on host exit. Flush metadata or close file handles for disk caches; clear static registry references on in-memory caches when host contexts close.

### Multiple runtime versions

One host may run multiple DSL versions or plugin sets concurrently. Cache namespaces must isolate runtime configurations so grammars never mix.

### Warmup

Hosts can preload common modules at startup. Bound warmup concurrency and timeouts to keep startup predictable; preload critical modules and load the remainder lazily.

## AST caching in IDEs and language servers

Language servers receive frequent document edits and requests like completion, hover, diagnostics, definition, and references. Good AST caching eliminates redundant re-parsing across requests.

### Sharing ASTs across LSP requests

One document snapshot can serve:
- Diagnostics.
- Completion.
- Hover.
- Go-to-definition.
- Document symbols.
- Formatting or code actions.

Requests must observe consistent document versions. When older requests arrive after edits, determine whether serving the older version or canceling is appropriate.

### Document lifecycle

- `didOpen`: create snapshot and optionally parse immediately.
- `didChange`: apply edits, bump version, invalidate stale entries.
- `didSave`: optionally sync with disk source.
- `didClose`: release document-specific cache entries if no consumers remain.
- Workspace changes: invalidate module dependencies or indices.

### Cancellation

A completion request may be canceled as the user keeps typing. If a shared parse serves multiple waiters under one key, canceling one waiter must not abort the shared parse for others. Use reference counting or per-waiter cancellation scopes.

### Versioned diagnostics

Diagnostics must align with document versions. Caches must never return stale diagnostics after source edits. Recovery ASTs can be shared across editor features provided they are marked partial.

### Incremental parse metrics

Track:
- Incremental parse hits.
- Full parse fallbacks.
- Reused subtree counts.
- Parse duration by document size.
- AST cache hit ratio.
- Version mismatches.
- Stale request cancellations.
- Per-workspace memory.

Never include raw source text or private paths in metric labels.

## Cache invalidation across processes and nodes

When multiple host instances load a module, source updates must propagate consistently.

### Versioned source registries

A source registry can publish versions or content digests. Each process compares its local cache against the current version. Invalidation events cut latency but should not be the sole mechanism if messages can drop.

### Pub/sub invalidation

A process updating a module publishes an invalidation event. Other processes drop or mark entries stale. Events must carry module ID, new digest, and namespace.

### Pull-based validation

Before using an entry, processes verify source versions against a registry or manifest. This is more reliable at the cost of lookup overhead, which can be mitigated with short-TTL version metadata caches.

### Races between updates and invalidations

A process might receive a delayed invalidation event after already loading a newer version. Carry version or digest in invalidation messages so newer entries are not accidentally evicted.

### Eventual invalidation

In distributed systems, process A may use a new AST version while process B has not yet received invalidation. Where strict consistency is required, pin versions in execution requests or verify versions before critical actions.

### Cache namespaces and rollouts

During new parser rollouts, avoid mixing serialized ASTs between old and new runtimes. Namespace caches by parser build ID or grammar fingerprint and clean old namespaces post-rollout.

## Measurement and observability for AST caches

Rising entry counts do not prove cache value. Measure hits, misses, latency, size, and invalidations.

Core metrics:

~~~text
dsl_ast_cache_requests_total
dsl_ast_cache_hits_total
dsl_ast_cache_misses_total
dsl_ast_cache_evictions_total
dsl_ast_cache_invalidations_total
dsl_ast_cache_entries
dsl_ast_cache_memory_bytes
dsl_ast_parse_duration_seconds
dsl_ast_cache_lookup_duration_seconds
dsl_ast_cache_load_errors_total
~~~

### Hit ratio

Hit ratio formula:

~~~text
hit ratio = cache hits / (cache hits + cache misses)
~~~

Define clearly which requests count as lookups and how bypasses are accounted. A high hit ratio does not guarantee good performance if lookups are slow or cache memory is excessive.

### Parse latency

Measure parse durations bucketed by source size and grammar version. Compare hit paths against parse paths to measure real speedup.

### Eviction and churn

High eviction rates indicate an undersized cache, broad workloads, or poor admission policies. If entries are evicted before being reused, caching brings little value.

### Invalidation metrics

Track invalidations by cause:
- Source changed.
- Grammar version changed.
- Dependency changed.
- Plugin registry changed.
- Manual clear.
- TTL expired.

Overly broad invalidations trigger parse storms; distinguish targeted invalidations from namespace clears.

### Memory and GC

Track retained bytes, heap pressure, allocation rate, and GC pauses. Set dashboards and alerts when cache memory breaches budgets or evictions spike continuously.

### Tracing

A trace for module loading can capture:
- Abbreviated cache key fingerprint.
- Hit/miss status.
- Parse duration.
- Dependency resolution.
- AST node count.
- Cache admission decision.

Never record raw source or secret literals in span attributes.

## Testing AST caches

Test AST caches for correctness, invalidation, concurrency, memory behavior, and compatibility.

### Cache hits

Invoke the loader twice with identical source and parser config. Confirm the second call reuses the cached entry without invoking the parser again when contract requires.

### Cache misses

Modify content digest or parser options. Confirm keys differ and the parser produces a fresh AST.

### Source invalidation

Load version 1, update source to version 2, and request the AST. Confirm new requests never receive version 1 trees.

### Grammar versions

Parse identical source under two grammar versions. Confirm entries are not shared when AST semantics may differ.

### Dependency invalidation

Load a module with include or macro dependencies, modify a dependency, and confirm the expected artifacts invalidate. If only the semantic model depends on it, the root AST may stay cached; verify the intended layer invalidates.

### Parse failures and negative caching

Submit invalid source, then fix it. Confirm stale diagnostics no longer apply and error entries invalidate under the new digest.

### Concurrent misses

Send concurrent requests for the same key. With single-flight, verify only one parse executes and all callers receive valid results.

### Cancellation

Cancel one waiter while another caller still awaits the shared parse. Confirm cancellation does not break the shared computation or cache entry.

### Eviction

Insert ASTs exceeding budget. Confirm eviction caps memory without corrupting active callers holding references to evicted entries.

### Thread safety

Run lookups, invalidations, and parses concurrently. Verify no partially initialized entries, stale publishes, or races returning wrong AST versions occur.

### Persistence compatibility

For disk caches, test:
- Invalid checksums.
- Old format versions.
- Incompatible parser versions.
- Truncated cache files.
- Permission denied.
- Invalid cache paths.

In each case, discard invalid entries and re-parse from source where possible.

### Security tests

Verify cache namespaces block cross-tenant reads of sensitive entries, secrets never appear in logs, and persisted caches cannot load from untrusted paths.

### Performance tests

Measure:
- Cold parses.
- Warm cache hits.
- Cache lookup overhead.
- Memory footprint.
- Hit ratio on representative workloads.
- Concurrent misses.
- Invalidation bursts.
- Incremental vs. full parses.

Use diverse source sizes and structures rather than a single tiny file.

## Common design mistakes

### Keying only by file path

File contents can change while paths stay constant. Require content digests or trustworthy source versions.

### Omitting grammar and parser options

Identical source parses differently across language versions or feature flags. Include full parse configuration in keys.

### Embedding runtime state in ASTs

Shared ASTs leak user, tenant, or request results across executions. Keep runtime state in dedicated execution contexts.

### Mutating ASTs after caching

Mutable trees introduce races and order-dependent bugs. Use immutable ASTs or copy-on-write.

### Failing to invalidate dependencies

Parent modules may keep using ASTs with stale expanded includes. Track dependency fingerprints and invalidate affected artifacts.

### Clearing the entire cache on every edit

Clear-all causes parse spikes and ruins hit ratios. Invalidate specifically by source, dependency, or namespace.

### Caching errors indefinitely

Negative caches can retain module-not-found or permission-denied errors after dependencies or policies update. Attach versions and sensible TTLs to error entries.

### Leaving memory unbounded

Retaining ASTs for all files bloats heap and GC pauses. Enforce size budgets, eviction, and partitioning.

### Broken single-flight cancellation

One canceled caller must not abort parses serving other callers. Decouple waiter cancellation from shared computation lifetime.

### Reusing incompatible serialized ASTs

AST formats evolve across runtimes. Tag serialized caches with format versions, parser fingerprints, and checksums.

### Focusing solely on hit ratios

High hit ratios can hide excessive memory usage or lookup overhead when parsing is only a small fraction of latency. Monitor parse time, lookup cost, memory, and end-to-end latency.

### Treating caches as primary data sources

Caches can be lost or corrupted. Authoritative DSL source and module registries remain the source of truth; caches must be rebuildable.

## Workflow for implementing AST caching

A practical rollout follows these steps:

1. **Measure baselines:** establish parse frequency, duration, source sizes, and parsing share of latency.
2. **Define cache boundaries:** decide whether to cache token streams, ASTs, recovery ASTs, or multiple separate layers.
3. **Establish AST ownership:** adopt immutable trees, source snapshots, and metadata retention rules.
4. **Design cache keys:** include source identity/content digest, grammar version, parser options, and required dependency fingerprints.
5. **Define cache entries:** store AST, version, diagnostics, dependencies, and size metadata.
6. **Implement lookup/miss paths:** parse on misses and publish only after parsing finishes.
7. **Implement invalidation:** cover source edits, dependencies, grammars, plugins, and manual clears.
8. **Handle concurrency:** single-flight, safe publication, cancellation, and thread-safe eviction.
9. **Set memory budgets:** size-based eviction, admission policies, partitioning, and version history caps.
10. **Support incremental parsing:** subtree reuse, version history, and full-parse fallbacks where editors/DSLs require it.
11. **Evaluate persistence:** add disk or shared caches only when benchmarks demonstrate net gains.
12. **Enforce security:** tenant namespaces, cache poisoning defenses, path validation, and sensitive data protection.
13. **Add observability:** hits/misses, parse latency, invalidations, evictions, memory, and GC metrics.
14. **Test thoroughly:** correctness, versioning, dependencies, concurrency, cancellation, eviction, compatibility, and security.
15. **Validate with real workloads:** compare cold/warm performance, memory, and tail latency before full rollout.

Every cache layer needs an explicit contract: stored artifacts, key inputs, invalidation conditions, lifetimes, memory limits, ownership, and fallback behavior when unavailable. This contract aligns host applications, compilers, language servers, and runtimes consistently.

## Conclusion

AST caching allows DSLs to reuse parsed syntactic structures rather than repeating lexing and parsing for unchanged source. It reduces CPU usage, allocations, startup cost, and latency when modules are evaluated frequently, with effectiveness depending on workload, hit ratio, and cache overhead.

A reliable implementation requires cache keys covering source content, grammar versions, and parser options; separating ASTs from semantic and runtime state; immutable trees; dependency tracking; accurate invalidation on source or grammar updates; and single-flight handling for concurrent misses. Memory budgets, eviction, incremental parsing, persistence, and tenant isolation should match deployment requirements.

AST caches must remain rebuildable optimizations backed by authoritative source. When entries corrupt, expire, or become incompatible, the system safely discards them and re-parses. Metrics, tracing, and comprehensive tests across invalidation, concurrency, memory, cancellation, and security confirm that caching speeds up execution without sacrificing correctness or leaking data.
