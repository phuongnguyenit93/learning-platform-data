# Result Caching

During the compilation and interpretation of a Domain-Specific Language (DSL), many computations can be performed repeatedly on identical inputs. A compiler may need to re-parse an unchanged module; a type checker may re-infer the type of the same expression; an interpreter may repeatedly evaluate a pure expression; a rule engine may recompute a decision from the same data and policy. If an earlier result remains valid, the system can store and reuse it instead of repeating all the work.

**Result caching** is the technique of storing the outcome of a processing operation together with enough information to determine when that result can be reused. When a new request arrives with the same effective inputs and none of the relevant dependencies have changed, the system retrieves the result from the cache. When an input or dependency changes, the stale result must be skipped, refreshed, or recomputed.

For example, a DSL describing an order approval policy might evaluate:

~~~text
decision = evaluate OrderApproval(order, policyVersion = "v4");
~~~

If `evaluate` depends solely on the order contents, policy version `v4`, configuration, and pinned data, the system can store the decision for a specific input key. Next time the same order and identical dependencies are evaluated, the cache can return the stored decision. However, if customer status, user permissions, or risk tables have changed without being reflected in the cache key or invalidation mechanism, the cached result can become wrong.

Therefore, result caching is not simply putting a value into a map. The design must specify precisely which results are cached, which inputs determine the result, which dependencies can invalidate it, retention duration, sharing scope, and how concurrent requests are handled. A cache is safe only when the system can prove that a reused result is equivalent to a freshly computed one under DSL semantics.

## 1. What Is Result Caching?

A cache is a storage area holding precomputed results to serve future requests. Caches are typically organized as a mapping from a key (*cache key*) to a value (*cached value*):

~~~text
cache[key] = result
~~~

When a request arrives:

1. The system identifies the effective inputs of the operation.
2. Constructs a cache key from the inputs and necessary dependencies.
3. Looks up the key in the cache.
4. If a still-valid result is found, returns the stored result (*cache hit*).
5. If missing or expired/invalidated, recomputes (*cache miss*), stores the new result, and returns it.

### Cache Hit and Cache Miss

- **Cache hit:** the key is found and the result satisfies reuse conditions.
- **Cache miss:** no matching entry exists, the entry expired, or validity cannot be verified.
- **Cache invalidation:** marking or removing results that are no longer trustworthy because a dependency changed.
- **Cache eviction:** removing an entry to free capacity, usually under LRU, LFU, or memory limits.

A cache hit is merely a successful lookup event; it does not by itself prove the result is right. Correctness comes from key design, dependency tracking, and invalidation rules.

### Simple Example

Suppose a compiler builds a module's symbol table from its source content:

~~~text
symbolTable = buildSymbolTable(moduleSource);
~~~

If source content and options affecting declaration collection are unchanged, the symbol table can be reused. If the module modifies a public declaration, dependent modules may need reanalysis even if their own source text did not change.

## 2. Why Do Compilers and Interpreters Need Caching?

### Avoiding Redundant Computation

A pure expression may be evaluated multiple times with identical arguments. An unchanged module may be built across many runs. A grammar or schema may be loaded across many execution sessions. Caching avoids repeating work whose output is stable.

### Speeding Up Incremental Compilation

In multi-module DSL projects, a small edit typically affects only part of the dependency graph. If other modules remain unchanged and their dependencies remain valid, the compiler can reuse earlier artifacts or analysis results.

### Reducing Runtime Latency

An interpreter can cache results of frequently invoked expressions, queries, or rules. A workflow engine can cache compiled policy metadata. Subsequent calls can skip initialization or expensive computations.

### Reducing Load on External Resources

Some DSLs read schemas, catalogs, configuration tables, or metadata from external services. Caching reduces query counts and improves resilience when services are slow. However, caching must never mask data changes when business logic requires reading the latest value.

### Improving Reproducibility

Content- and version-based caching helps identify which artifact was built from which inputs. When builds are reproducible, teams can share artifacts across developer machines, CI, and other build environments.

## 3. Distinguishing Cache Types in a DSL Pipeline

The term "result cache" can refer to multiple distinct layers. Distinguish them because their inputs, stored values, and invalidation rules differ.

| Cache Type | Stored Result | Example |
|---|---|---|
| Source/read cache | Read or decoded source text | UTF-8 buffer decoded into `SourceText`. |
| Lexical cache | Tokens and lexical state | Token stream of an unchanged module. |
| Parse cache | CST/AST or parse fragments | Syntax tree of a file under a grammar version. |
| Semantic cache | Symbol tables, types, resolution results | Inferred type of a pure expression. |
| Compilation cache | IR or compiled artifacts | Bytecode or target code of a module. |
| Query/result cache | Query results or rule evaluation outcomes | List of objects matching a predicate. |
| Runtime memoization | Pure function call results | `calculateTax(rate, amount)`. |
| Metadata cache | Auxiliary information | Module graph, loaded schemas, or capability metadata. |

Layers can depend on one another. If the lexer emits new tokens, the matching parse cache becomes invalid; if the AST is unchanged yet a type library or semantic config changes, the semantic cache may need recomputation; if IR is unchanged yet the compiler backend version changes, the compilation cache may no longer be usable.

### Artifact Cache vs. Execution Result Cache

**Artifact caches** store compilation products such as ASTs, IR, bytecode, or target code. Results typically depend on source content, compiler, build options, and dependencies.

**Execution result caches** store values produced when running a program. Results can depend on business data, system state, users, time, and external services. Execution result caches typically enforce stricter invalidation and security requirements.

Never share the same cache key rules across both kinds. Identical source code does not imply two runs share the same data or permissions.

## 4. Cache Positions in the Compilation and Interpretation Pipeline

A typical DSL pipeline can include:

~~~mermaid
flowchart TD
    A[Source files] --> B[Source cache]
    B --> C[Lexer]
    C --> D[Token cache]
    D --> E[Parser]
    E --> F[AST / Parse cache]
    F --> G[Name and type analysis]
    G --> H[Semantic cache]
    H --> I[Lowering]
    I --> J[IR cache]
    J --> K[Code generation]
    K --> L[Artifact cache]
    L --> M[Interpreter or runtime]
    M --> N[Execution result cache]
~~~

Not every system needs caching at every layer. A small compiler may cache only final artifacts. An IDE may need token and parse caches for snappy feedback. An interpreter serving high request volumes may need compiled-expression caches and memoization for pure functions.

### Layered Caching

A layer should be cached when:

- The work is expensive enough or called frequently enough.
- Results can be identified by a stable key.
- The system knows which dependencies change the result.
- Storage and lookup overhead is smaller than recomputation cost in the target workload.

Caching does not automatically make a program faster. For cheap computations or rarely reused results, key construction, lookup, synchronization, and allocation overhead can exceed recomputation cost.

## 5. Cache Key – The Key Identifying a Result

The cache key is the most critical piece of a sound cache design. Two requests may share a cached result only when they are equivalent across all inputs that can affect the result.

### What Bugs Does an Overly Short Key Cause?

Suppose compilation output is cached solely by filename:

~~~text
key = "policies/order.dsl"
~~~

If file contents change while the name stays the same, the cache returns a stale artifact. If the same filename exists in two workspaces, one workspace's artifact may mistakenly be served to the other.

### Keys Must Include All Effective Dependencies

A compilation key may include:

- Hash of source content or input AST.
- Compiler and frontend versions.
- Grammar or language specification version.
- Compilation flags and options.
- Versions of libraries, dependent modules, and schemas.
- Target platform, ABI, or backend configuration.
- Environment variables permitted to affect output.
- Versions of plugins or extensions participating in compilation.

A runtime result key may include:

- Function, rule, or expression identifier.
- Normalized arguments.
- Snapshot or version of dependent data.
- Necessary business context.
- Tenant, principal, or security scope if output depends on permissions.
- Clock, timezone, locale, or random seed if influential.

The exact list depends on the operation's contract. Unrelated data need not go into the key, but no influential dependency may be omitted.

### Content Hashing

A common approach computes a hash from normalized components:

~~~text
cacheKey = hash(
    sourceContent,
    compilerVersion,
    grammarVersion,
    compileOptions,
    dependencyFingerprints
)
~~~

Hashing keeps keys compact and enables content-addressable storage. However, hashing does not replace identifying the right input components. If a dependency fingerprint is missing, the key still misrepresents the result. The system must also select a hash algorithm appropriate for collision resistance and trust requirements.

### Input Normalization

If two expressions have identical meaning despite minor textual differences, consider deriving keys from a normalized AST rather than raw source text. For instance, `a + b` and `a+b` can produce identical ASTs. However, if comments, source locations, or formatting are preserved in the artifact, source text itself remains a dependency that belongs in the key.

Normalization must preserve semantics. Never reorder operands or strip constructs merely because they appear equivalent if the DSL allows side effects or specifies evaluation order rules.

## 6. Fingerprints and Content-Addressable Caching

A fingerprint represents the content or dependency state. A cache can use fingerprints to test whether two inputs are equivalent.

### Module Fingerprints

A module can have a fingerprint derived from:

~~~text
moduleFingerprint = hash(
    normalizedSource,
    publicInterfaceFingerprint,
    compilerFrontendVersion,
    relevantOptions
)
~~~

If a module modifies only internal implementation while its public interface stays unchanged, certain dependent modules can skip recompilation. However, this is safe only if dependent artifacts rely solely on the public interface and do not inline or inspect that module's internal implementation.

### Merkle Trees

In multi-module projects, you can construct a Merkle tree: a parent node's fingerprint is computed from its own fingerprint and those of its dependent child nodes.

~~~mermaid
flowchart TD
    A[Project fingerprint]
    A --> B[Module A fingerprint]
    A --> C[Module B fingerprint]
    A --> D[Module C fingerprint]
    B --> E[Source A + dependencies]
    C --> F[Source B + dependencies]
    D --> G[Source C + dependencies]
~~~

When one module changes, fingerprints of dependent nodes can be recomputed while unaffected branches remain intact. This helps build caches and artifact distribution systems.

### Content-Addressable Storage

In a content-addressable cache, artifacts are stored by input hash or artifact content hash rather than arbitrary names. Multiple workspaces with identical effective inputs can share artifacts. Partition access permissions and validate metadata so artifacts are never leaked or mixed across projects or tenants.

## 7. Dependency Tracking

A cache key can be complete only if the system knows what the result depends on. **Dependency tracking** records the data, declarations, modules, configurations, or resources read during processing.

For example, when compiling module `OrderPolicy`, the compiler can record dependencies on:

- Type `Order` in `OrderModel`.
- Type `Customer` in `CustomerModel`.
- Action `ApproveOrder` in `ApprovalActions`.
- Schema of `Payment`.
- Grammar and compiler frontend versions.

If any dependency changes, `OrderPolicy`'s cache must be invalidated.

### Dependency Graph

~~~mermaid
flowchart LR
    A[OrderPolicy] --> B[OrderModel]
    A --> C[CustomerModel]
    A --> D[ApprovalActions]
    A --> E[PaymentSchema]
~~~

Arrows show that `OrderPolicy` depends on target nodes. When `CustomerModel` changes, the system traverses backward across dependent nodes to determine which results need recomputation.

### Direct and Transitive Dependencies

Module A may reference B, and B may reference C. A does not read C directly, yet A's compilation output may depend on C through B's interface or semantics. Dependency tracking must account for transitive dependencies whenever the module contract requires it.

### Recording Dependencies During Evaluation

One implementation creates a dependency collector inside the compiler or interpreter context:

~~~text
evaluate(expression, context):
    result = compute(expression)
    dependencies = context.readDependencies()
    cache.put(key(expression, dependencies), result)
    return result
~~~

Whenever a symbol, schema, or external datum is read, the corresponding component records the fingerprint or version used. On cache lookup, the system verifies those versions still match.

### Dynamic Dependencies

An expression may read only one branch depending on a condition. For example:

~~~text
if customer.isBusiness then businessRate else personalRate
~~~

If only the `businessRate` branch is read, the actual outcome might not depend on `personalRate` for that evaluation. The cache can record dynamic dependencies based on values actually read, provided the branching condition and all control dependencies are recorded too. A simpler option records all static dependencies that could affect the expression, accepting broader invalidation.

## 8. Cache Invalidation – When Must Stale Results Be Discarded?

Cache invalidation marks a result as unusable after an input or dependency changes. This is often the hardest part of cache design.

### Version-Based Invalidation

Each module, schema, or policy carries a monotonically increasing version. A cache entry records the versions used. When the current version differs from the entry's version, the result is no longer valid.

~~~text
entry.dependencies = {
    OrderModel: 12,
    CustomerModel: 7
}

current.dependencies = {
    OrderModel: 12,
    CustomerModel: 8
}
~~~

Because `CustomerModel` moved from version 7 to 8, the entry must be recomputed if the result depends on that version.

### Dependency-Graph Invalidation

When a node changes, the system marks direct and transitive dependents dirty. This fits incremental compilers where a dependency graph is constructed during analysis.

### TTL-Based Invalidation

TTL (*time to live*) defines how long a cache entry is considered fresh. After the TTL elapses, the entry expires or requires revalidation.

TTL helps when dependencies are external data lacking notifications or explicit versions. However, TTL only bounds staleness; it does not guarantee immediate correctness. If data changes right after a cache write, stale results can still be served for the remainder of the TTL.

### Proactive (Event-Driven) Invalidation

When a data update succeeds, the system can emit an invalidation event for dependent caches. For example, when a pricing table publishes a new version, caches storing related pricing calculations are invalidated.

### Namespace-Based Invalidation

Caches can be partitioned by project, tenant, environment, or compiler version. When a scope changes, the system clears or switches to a new namespace. This simplifies invalidation at the cost of evicting more entries than strictly necessary.

### Cache Busting

Cache busting mints a new key when a critical component changes, such as bumping `compilerVersion` or `schemaEpoch`. Old entries can sit until eviction rather than being deleted immediately. This lowers the risk of serving stale entries as long as new keys are constructed accurately.

## 9. Invalidation Strategies by Cache Type

Do not apply one policy across all layers.

| Cache | Changes That Invalidate | Common Mechanisms |
|---|---|---|
| Token cache | Source text, encoding, or lexer configuration | Source version/hash and edit range. |
| Parse cache | Token stream, grammar, or parser options | Token fingerprint and grammar version. |
| Semantic cache | AST, symbol interfaces, type environment, or imports | Dependency graph and semantic versions. |
| IR cache | Semantic model, lowering rules, or target configuration | Fingerprint of IR inputs and pass versions. |
| Artifact cache | IR, compiler backend, flags, dependencies | Content hashes and build keys. |
| Runtime result cache | Arguments, data snapshot, policy, permissions, clock | Complete keys, dependency versions, TTL, or explicit invalidation. |
| Metadata cache | Schemas, service registry, capability metadata | Versions, event invalidation, or TTL. |

### Under-Invalidation

If a dependency changes yet the cached entry continues to be served, the system returns wrong results. This is a correctness bug with potential business impact.

### Over-Invalidation

If every change wipes the entire cache, the system stays correct while losing performance benefits. Sound dependency tracking narrows the set requiring recomputation.

### Invalidation Must Stay Consistent with Transactions

If database state updates while an invalidation event is lost, caches retain stale values. Transactional outbox patterns, version checks on reads, or other synchronization mechanisms help keep data updates and invalidation notifications aligned.

## 10. Memoization – Caching Function Results

**Memoization** is the technique of storing a function's result keyed by its arguments so subsequent calls with identical arguments can return the stored value.

For example:

~~~java
Map<Key, Result> cache = new HashMap<>();

Result evaluate(Key key) {
    Result cached = cache.get(key);
    if (cached != null) {
        return cached;
    }

    Result result = compute(key);
    cache.put(key, result);
    return result;
}
~~~

This is a simple illustration; production implementations must handle `null` results, exceptions, concurrency, eviction, and invalidation.

### Safety Conditions

Memoization best suits **pure functions**:

- Identical arguments produce identical results.
- The function does not read hidden mutable state.
- The function produces no side effects needed on every invocation.
- Results do not depend on time or environmental inputs omitted from arguments.

For example:

~~~text
calculateTax(amount, taxRate)
~~~

If tax computation depends solely on those two arguments and fixed arithmetic rules, results can be memoized.

Conversely:

~~~text
isEligible(customerId)
~~~

If the function reads current account status from a database, the same `customerId` can yield different results over time. To cache it, include a state snapshot/version in the key or use reliable invalidation.

### Recursive Memoization

Memoization avoids recomputing overlapping subproblems in recursive functions. For instance, an evaluator handling shared subexpressions can cache results by node identity and environment fingerprint. Note that node identity alone is insufficient if the same AST node is evaluated in two different environments.

### AST-Node Memoization

An interpreter can store results for pure nodes:

~~~text
cacheKey = (nodeId, environmentVersion)
~~~

If the environment changes, the old cache entry is no longer valid. If the node references local variables, the key must reflect relevant bindings or variable values, not just the node ID.

## 11. Caching Expression Results in an Interpreter

An interpreter may evaluate the same expression multiple times within a single execution or across executions.

For example:

~~~text
let subtotal = sum(order.items.price);
let tax = subtotal * taxRate;
let total = subtotal + tax;
~~~

If `subtotal` is referenced multiple times and `order.items` does not mutate within the execution context, the interpreter can compute it once and reuse it.

### Execution-Context-Scoped Caching

An internal cache scoped to one execution can use keys combining node ID and environment frame. When the scope exits, the cache can be freed with the frame. This bounds lifetimes and avoids accidentally sharing results across independent runs.

### Pure Expression Caching

The interpreter can mark AST nodes or functions as pure. Only nodes proven side-effect-free enter automatic memoization. If users annotate purity while a function actually reads external data or mutates state, the compiler needs a mechanism to prevent or catch contract violations.

### Dependency-Tracked Expression Caching

If an expression reads variables, properties, or context data, the cache entry can record dependencies read. When a dependency mutates, the entry is invalidated. This resembles reactive computation models.

### Never Cache Side-Effecting Actions

A call such as:

~~~text
sendEmail(customer.email, message);
~~~

must not be memoized merely because arguments match. Users expect every valid invocation to send an email. Caching action outputs can cause side effects to be skipped. If the goal is preventing duplicate execution on retries, use an idempotency key and an idempotent action contract rather than implicit memoization.

## 12. Caching Rule Engine Results

A rule engine evaluates a rule set over business data. Outcomes can be cached when inputs and all influential data are accounted for.

For example:

~~~text
decision = evaluatePolicy(
    policy = OrderApproval@v4,
    order = Order#O100,
    customer = Customer#C20
);
~~~

The cache key can include the policy fingerprint, order snapshot version, customer snapshot version, and relevant context.

### Caching Decision Results

A decision result may contain:

~~~text
DecisionResult
  outcome
  matchedRules
  explanation
  dependencyVersions
  evaluatedAt
~~~

Storing `matchedRules` and `explanation` lets the system explain how a decision was reached. `evaluatedAt` helps auditing, though it is not necessarily an input to the decision itself.

### Stateful Rules

If a rule updates data, emits events, or calls services, do not cache the entire execution as if it were a pure calculation. Cache the analysis or pure decision part, then execute actions separately under an execution ID and idempotency contract.

### Conflict Resolution

If multiple rules match simultaneously, outcomes depend on priorities, tie-breaking rules, and rule-set version. Include these factors in the fingerprint. If rule ordering comes from an unstable collection, the cache may lock in an accidental outcome and mask engine non-determinism.

## 13. Caching Query Results

Query DSLs can cache results when queries repeat frequently.

~~~text
select order from Orders
where order.status == PAID
order by order.createdAt descending;
~~~

Results depend on:

- Query content and structure.
- Query parameters.
- Data snapshot or versions of referenced tables/collections.
- Access permissions and tenant.
- Sort order and collation.
- Locale or timezone if expressions use them.
- Pagination, cursor, and consistency level.

### Query-Fingerprint Caching

Queries can be normalized into an AST and fingerprinted. Parameters can sit separately in the key to reuse query plans or inside the result key depending on the cache layer.

### Query Plan Cache vs. Result Cache

A **query plan cache** stores optimized execution plans. The same query structure can reuse a plan across different parameter values when types and statistics permit.

A **query result cache** stores actual result sets. Results depend on data and permissions, making invalidation more complex.

Never confuse the two. A query plan may stay valid when data changes; a result cache must be invalidated as soon as relevant data changes.

### Pagination and Deterministic Ordering

If a query lacks deterministic ordering, a cache might return an accidental order for a while, though that order carries no semantic guarantee. When paginating, use stable sort keys and appropriate snapshots/cursors. Include page or cursor in cache keys when caching individual pages.

## 14. Caching Compilation and Build Results

Build caches store artifacts produced from sources and dependencies. This underpins incremental builds and remote build caches.

### Compilation-Unit Cache Keys

A compile key can be derived from:

~~~text
compileKey = hash(
    sourceFingerprint,
    importedInterfaceFingerprints,
    compilerVersion,
    languageVersion,
    compilerFlags,
    targetPlatform,
    pluginFingerprints
)
~~~

If all these components match and the compiler is reproducible, cached artifacts can be reused.

### Distinguishing Interface and Implementation Dependencies

If module A uses only module B's public interface, internal changes to B do not necessarily force A to recompile. If the compiler inlines functions from B into A, B's implementation becomes a dependency of A. Dependency tracking must reflect how the compiler actually consumes modules.

### Artifact Caches

Artifacts can be:

- Serialized token streams or ASTs.
- Semantic models or symbol indexes.
- Lowered IR.
- Bytecode or object files.
- Generated source code.
- Build metadata and dependency manifests.

Artifacts need schema/version tags to avoid deserializing with incompatible structures. Cache entries should be verified before use, especially when fetched from remote caches.

### Remote Caches

Remote caches allow multiple build machines to share artifacts. This yields substantial benefits in CI when building common modules or branches sharing dependencies. However, authenticate artifacts, enforce read/write access controls, partition projects, and protect key integrity.

## 15. Negative Caching

Caches do not store only successful results. Systems can also cache "not found" outcomes or repeatable errors, known as negative caching.

For example, a resolver looks up a module and finds it absent from the registry right now. If many requests repeat the same lookup, the missing result can be cached briefly.

### When Is It Useful?

- Reducing repeated lookups to registries or service discovery.
- Avoiding repeatedly resolving a misspelled name in an IDE.
- Reducing load when a dependency does not exist or is explicitly denied.
- Throttling repeated queries for invalid IDs.

### Risks

If a module is published immediately afterward while the negative cache persists, the system may keep reporting it missing. Therefore, negative entries usually require short TTLs, versioned namespaces, or invalidation on registry updates.

### Distinguishing Transient vs. Deterministic Errors

Never cache timeouts, network failures, or temporary auth errors as if the target definitely does not exist. Error outcomes need dedicated classifications and cache policies. Some errors can be cached briefly to protect systems; others should not be cached because retries may succeed moments later.

## 16. TTL, Eviction, and Memory Bounds

Caches have finite capacity. Unbounded caches can grow memory usage until causing GC pressure or out-of-memory crashes.

### TTL

TTL specifies how long an entry is kept or treated as fresh. TTL suits external data that changes over time without reliable change notifications.

Options:

- **Expire after write:** expires after a fixed duration from insertion.
- **Expire after access:** expires after a duration without reads.
- **Refresh after write:** triggers background refresh after a duration while possibly serving the stale value during refresh.
- **No time expiry:** kept until explicit invalidation or eviction; suits immutable content-hashed artifacts.

TTL cannot replace dependency versioning when immediate correctness is required.

### Eviction Policies

| Policy | How It Works | When Suitable |
|---|---|---|
| LRU | Evicts least recently accessed entries. | Workloads with temporal locality. |
| LFU | Evicts entries with lowest access frequency. | Workloads with a stable hot working set. |
| FIFO | Evicts oldest inserted entries. | Simple policy with low overhead. |
| Size-based | Prefers evicting large entries or tracks weighted capacity. | Entries vary widely in size. |
| Admission policy | Admits only entries likely to be reused. | Avoids polluting cache with one-off results. |

### Count and Capacity Limits

Caches can bound entry counts, total bytes, or individual entry sizes. For large ASTs, entry counts poorly reflect memory footprint. Estimate or measure actual byte sizes.

### Multi-Tier Caching

A system may combine an in-process L1 cache with a shared or remote L2 cache. L1 is fast but local; L2 is shared across workers at the cost of network latency and serialization. Clarify the source of truth and how invalidations propagate across tiers.

## 17. Local vs. Distributed Caching

### In-Process Caches

In-memory process caches offer low latency and simple integration. They are commonly used for tokens, ASTs, symbols, query plans, or memoization within an execution context.

Advantages:

- Fast lookup.
- No network or serialization overhead.
- Easy to tie to document or session lifecycles.

Limitations:

- Not shared across processes.
- Lost on process restart.
- Each instance can hold different cached state.
- Competes with the compiler/interpreter heap for memory.

### Shared Caches

Shared caches let multiple workers reuse results. They fit build artifacts or key-addressable shared metadata.

Issues to address:

- Network latency and connection failures.
- Serialization formats and schema versions.
- Access controls, tenant isolation, and encryption.
- Synchronizing invalidation across workers.
- Corrupted or partially written cache entries.
- Contention when multiple workers compute the same key.

### Remote Build Caches

Remote build caches typically use content-addressed keys. Workers compute the key, check the remote cache, download on hit, or build and upload on miss. Verify artifacts with checksums and compiler/toolchain metadata.

### Never Blindly Trust Remote Caches

A shared cache can be an untrusted source if multiple parties have write access. Verify checksums, signatures, or artifact provenance according to the system's security model. Never deserialize untrusted payloads using formats capable of code execution without prior verification.

## 18. Concurrency and Cache Stampedes

When many requests simultaneously request an absent key, they can all compute the same expensive result at once. This is known as a cache stampede or thundering herd.

For example, 100 requests simultaneously ask to compile a module. If a cache miss triggers all 100 workers to compile and write the output, resources are wasted.

### Single-Flight

A single-flight mechanism allows only one worker to compute a given key while other workers wait for that computation's outcome.

~~~text
getOrCompute(key):
    if cache contains key:
        return cache[key]

    if computation for key exists:
        wait for that computation
        return its result

    register computation for key
    result = compute()
    cache[key] = result
    publish result to waiters
    remove in-flight marker
    return result
~~~

Implementations must handle computation failures so waiters do not hang indefinitely and the in-flight marker is cleaned up.

### Atomic Put-if-Absent

Across multiple processes, check-then-write operations suffer race conditions. Use per-key locks, distributed locks, or atomic `put-if-absent` primitives. Locks need timeouts, dead-worker handling, and deadlock prevention.

### Allowing Duplicate Computation

For cheap computations or where locking outweighs compute cost, letting multiple workers compute concurrently and committing one result can be simpler. This requires pure computations and equivalent outcomes.

### Immutable Cache Entries

Artifacts and results should be written atomically: finish writing completely before publishing the key. Never let readers observe half-written entries. For file caches, write to a temporary file and atomically rename if supported by the filesystem.

## 19. Caching Errors and Exceptions

An important design choice is whether to cache errors. Not all errors behave the same way.

### Deterministic Errors

For instance, a compiler detects a type mismatch in an immutable source snapshot. That diagnostic can be cached alongside fingerprints of source, grammar, compiler, and dependencies. As long as inputs remain unchanged, the error remains valid.

### Transient Errors

External service timeouts or database connection failures should not be cached long-term as if they were business outcomes. Subsequent retries may succeed.

### Exceptions from Pure Functions

If a pure function with identical arguments deterministically throws the same semantic error, caching the error may fit the contract. Decide whether stack traces, runtime details, and timestamps are stored. Stack traces depend on call sites and cannot always be reused verbatim.

### Negative Results vs. Exceptions

An empty result ("no matching objects") differs from an exception ("query failed"). Represent these two states distinctly in the cache so operational failures never turn into valid business results.

### Diagnostic Caching

Compile diagnostics can be cached by source/dependency fingerprints. When returned, locations must correspond to the right snapshot or be mapped to the latest version. Never display stale diagnostics at shifted offsets after document edits.

## 20. Purity, Side Effects, and Cache Safety

A computation can be reused only if its outcome depends strictly on inputs captured in the key and skipping re-execution drops no required side effects.

### Pure Functions

Pure functions neither read nor write hidden state and always return identical outputs for identical inputs. They are ideal candidates for memoization.

~~~text
function calculateTotal(items, taxRate) pure {
    return sum(items.price) * (1 + taxRate);
}
~~~

If `items` and `taxRate` are immutable or identified by stable fingerprints, results can be cached.

### Functions Reading External State

~~~text
function currentCreditLimit(customerId) {
    return database.readCreditLimit(customerId);
}
~~~

This function depends on a database. It can be cached if the key includes the relevant version or snapshot and invalidation stays synchronized with data updates.

### Functions with Side Effects

~~~text
function chargeCard(payment) {
    paymentGateway.charge(payment);
}
~~~

Never skip this call simply because an earlier result exists for the same `payment`. Caches may store operation state keyed by an idempotency key if the API defines that behavior, but that is duplicate-execution protection, not pure memoization.

### DSL-Declared Purity

A DSL may let authors mark functions `pure`, `deterministic`, or `cacheable`. The compiler should verify statically inferable properties such as calling side-effecting functions, reading the clock, or accessing mutable globals. For dependencies that cannot be proven statically, require explicit declarations or disallow automatic caching.

Never trust a purity annotation blindly if the runtime lets functions call external services or read untracked global state.

## 21. Caches Dependent on Time, Randomness, and Locale

Several inputs are easily overlooked because they do not appear in function parameters.

### Time

~~~text
if order.createdAt < now() - 30 days then markOverdue;
~~~

If the outcome is cached solely by `order.id`, the decision becomes wrong once time crosses the 30-day boundary. Solutions include:

- Including the evaluation instant in the key.
- Caching until the next boundary timestamp and setting a matching TTL.
- Disabling caching for dynamically time-dependent outcomes.
- Using a single clock snapshot for the execution and recording that snapshot.

### Random Numbers

~~~text
assignAgent = chooseRandom(availableAgents);
~~~

Omitting the seed from the key turns random behavior into a pinned choice. Whether that is right depends on DSL goals. For reproducible simulations, fix the seed and RNG algorithm. If every assignment must be a fresh draw, do not cache results across runs.

### Locale and Timezone

A date- or number-formatting expression may depend on locale/timezone. Caching display output by value without locale causes users in different locales to receive wrong formatted strings.

### Feature Flags and Configuration

Feature flags, tenant configs, and runtime options can change execution branches. If they affect results, include configuration versions/fingerprints in the key or invalidate when flags change.

## 22. Caching and Security

Caches can leak data if results are shared across users or tenants without proper partitioning.

### Tenant Isolation

If two tenants share the same `customerId` with different underlying data, keys containing only the ID can return one tenant's data to another. Keys must include tenant identity or an equivalent namespace when outcomes depend on tenant.

### User Permissions

Query results can depend on user privileges. If user A can view data hidden from B, results cannot be keyed solely by query text. Key by security principal/permission fingerprint, or cache raw data and enforce permission filtering afterward if safe and architecturally sound.

### Secrets and Sensitive Data

Never place raw secrets in cache keys exposed to logs. Use secure fingerprints or credential version IDs. Protect cached values at the sensitivity level of the original data.

### Cache Poisoning

If untrusted users can write artifacts or results into a shared cache, they can plant malicious entries for keys consumed by others. Authenticate writers, verify hashes, partition namespaces, and accept artifacts only from trusted origins.

### Eviction and Data Deletion

When a user requests data deletion, treat caches as data copies. Retention and deletion policies must cover cache layers, backups, and remote caches per system requirements. Do not retain sensitive data longer than necessary.

## 23. Caching and Data Consistency

Caches maintain copies of computed results or read data. Those copies can lag behind the data source.

### Cache-Aside

In cache-aside, the application checks the cache first; on miss, it reads the data source, computes the result, and populates the cache. When updating the source, the application typically invalidates affected caches.

~~~text
read(key):
    value = cache.get(key)
    if value exists:
        return value

    value = source.read(key)
    cache.put(key, value)
    return value
~~~

### Write-Through

Write-through updates the data source and cache together as one logical operation. It keeps the cache current immediately, though errors must be handled when one side succeeds and the other fails.

### Write-Behind

Write-behind writes to the cache first and updates the source asynchronously. This increases throughput while introducing a window where data is not durably persisted. It requires queues, retries, and recovery mechanisms.

### Stale-While-Revalidate

The system can return stale results while refreshing in the background. This lowers latency, yet suits only business cases tolerant of slightly outdated data. Decisions involving permissions, balances, payment amounts, or approval states require stricter policies.

### Choosing a Consistency Level

The DSL or runtime should distinguish requirements:

- Results must reflect the latest data.
- Results may lag by at most a bounded interval.
- Results must be consistent with a specific snapshot.
- Results require only eventual consistency.

Never pick a TTL out of convenience; match it to business requirements.

## 24. Versioned and Immutable Caching

A robust strategy binds cache entries to immutable input versions. Rather than mutating an existing cache entry, each version mints a new key.

For example:

~~~text
OrderApproval@v4 + OrderSnapshot#O100-v17
~~~

The result for that version pair is stored separately. When the policy moves to `v5` or the order snapshot moves to `v18`, a new key is generated. Older entries remain usable for reproducing historical decisions.

### Benefits

- Easy to reproduce past decisions.
- No need to mutate immutable cache entries.
- Artifacts can be shared by content hash.
- Easy to audit provenance of results.

### Costs

- Entry counts grow with versions.
- Requires eviction and retention policies.
- Requires managing version lifecycles and associated data.
- Unsuitable for continuously mutating data if every edit creates an unbounded stream of new keys.

## 25. Caching for Incremental Compilers

Incremental compilers reprocess only affected parts of a project. Caching preserves results for unchanged parts.

### Per-Compilation-Unit Caching

Each module or compilation unit can have its own cache entry. When source and dependency fingerprints are unchanged, the compiler reuses parse, semantic, or artifact results.

### Dependency Analysis

The compiler must determine which module depends on which interfaces. When a public interface changes, dependent modules may require recompilation. When only implementation changes, invalidation scope can be narrower if the compiler does not inline or depend on implementation internals.

### Multi-Stage Caching

You can cache:

- Token streams after lexing.
- CST/AST after parsing.
- Symbol tables after name resolution.
- Type information after type checking.
- IR after lowering.
- Final artifacts after code generation.

Each layer maintains its own fingerprint and version. A change invalidates only from the first affected layer onward.

### Caches Do Not Replace Dependency Analysis

If the compiler does not know module A depends on B, it cannot tell when A's results expire. Storing artifacts by hash without including B in the hash still produces cache bugs. Dependency analysis is the correctness foundation of incremental builds.

## 26. Result Caching in IDE Environments

IDEs handle incomplete documents and rapid sequences of versions. IDE caches must bind to document versions, workspaces, compiler settings, and dependency state.

### Caching Parse and Semantic Diagnostics

When a user edits an expression, the IDE can reuse unchanged AST regions and cache analysis results for unaffected nodes. However, editing a declaration can impact many references elsewhere.

### Caching Completions

Completion suggestions can be cached by:

- Cursor position and surrounding syntax.
- Scope and symbol table version.
- Module/import graph version.
- Expression type or expected type.
- Document version or a fingerprint of the relevant region.

If scope changes, stale completions may suggest symbols that are no longer valid.

### Caching Hover and Go to Definition

Hover or definition results can be cached by symbol identity and semantic snapshot. If a symbol is renamed or a module reloads, caches must update.

### Discarding Stale Results

An analysis task for version 10 might finish after the editor has advanced to version 12. Version 10 results must not overwrite version 12 caches or diagnostics. Enforce version checks before publishing results and writing caches.

## 27. Caching and Serialization

In-memory caches can hold objects directly. On-disk or remote caches require serializing data.

### Schema Versions

If AST or IR layouts change across compiler versions, older artifacts may fail to deserialize or be misinterpreted. Every cache entry should store a schema version or compiler format version.

### Deterministic Serialization

If hashes derive from serialized bytes, the format must be deterministic: field order, encoding, numeric representations, maps, and metadata must all be specified. Non-deterministic serialization yields different keys for identical models, or colliding keys for distinct contents if fields are omitted.

### Never Cache Uncontrolled Mutable Objects

If multiple requests share a mutable AST or mutable collection from cache, one request can corrupt another's results. Use immutable objects, defensive copies, or clear ownership rules.

### Artifact Integrity

Cache entries should carry checksums or verification tags. If data is corrupted, evict the entry and recompute rather than continuing with a broken artifact.

## 28. Caching and Operational Failures

Caching is an optimization, so systems generally need fallback behavior when caches are unavailable.

### Normal Cache Misses

Misses must trigger recomputation when source data is available. A miss should never be treated as an application error.

### Unavailable Cache Service

If a remote cache fails, builds can fall back to local compilation if policy permits. For runtime result caches, read the source or recompute. However, if a cache serves as the sole data store rather than a reproducible copy, it is no longer a pure cache and needs matching durability guarantees.

### Corrupted Cache Entries

If deserialization fails or a checksum mismatches, log the issue, evict the entry, and fall back. Never loop indefinitely fetching the same corrupted entry.

### Fallbacks and Correctness

Fallbacks must compute the exact same operation over identical effective inputs. If a fallback skips a dependency or reads a different data source, outcomes may diverge.

## 29. Measuring Cache Effectiveness

Do not judge a cache solely by hit rate. A cache with a high hit rate storing tiny cheap results or incurring high lookup costs can still deliver negative net value.

Metrics to track:

- **Hit rate:** fraction of requests served from cache.
- **Miss rate:** fraction of requests requiring recomputation.
- **Latency saved:** time saved on cache hits.
- **Compute avoided:** count or volume of avoided computations.
- **Eviction rate:** rate at which entries are evicted due to capacity limits.
- **Invalidation count:** entries invalidated due to dependency changes.
- **Stale result incidents:** detected cases where stale results were served.
- **Memory footprint:** memory currently consumed by caches.
- **Remote transfer cost:** time and bytes transferred fetching remote artifacts.
- **Duplicate computation:** occurrences of the same key computed concurrently.

### Example Hit-Rate Calculation

Out of 1,000 requests, if 820 are served via cache hits:

~~~text
hitRate = 820 / 1000 = 0.82 = 82%
~~~

An 82% hit rate shows only that most lookups found entries. Compare latency, result sizes, and correctness to determine whether the cache is genuinely effective.

### Tracking by Cache Layer

Do not collapse all caches into a single aggregate number. A token cache may hit often while saving little time; an artifact cache may hit less often while saving minutes of build time. Break metrics down by cache type and workload.

## 30. Safe Cache Implementation Example in Java

Suppose a compiler caches module analysis results by fingerprint. An immutable key can be modeled as:

~~~java
record CompileKey(
    String sourceHash,
    String compilerVersion,
    String languageVersion,
    String optionsHash,
    String dependenciesHash
) {}

record CompileResult(
    byte[] artifact,
    String artifactHash
) {}
~~~

A simple cache:

~~~java
final class CompilationCache {
    private final java.util.concurrent.ConcurrentMap<CompileKey, CompileResult>
        entries = new java.util.concurrent.ConcurrentHashMap<>();

    CompileResult getOrCompile(
            CompileKey key,
            java.util.function.Supplier<CompileResult> compiler) {
        return entries.computeIfAbsent(key, ignored -> compiler.get());
    }
}
~~~

This example illustrates using an input-fingerprint key and a thread-safe map. In production systems, consider carefully whether `computeIfAbsent` is safe when compilation is long-running, potentially recursive, or cancellable; not every cache should run heavy tasks directly inside the map's mapping function. Add eviction, capacity limits, exception handling, and persistence as needed.

### Never Use Mutable Arrays for Key Identity

The record above holds `String` fields, so equality compares string contents. If a key contained a `byte[]`, default array equality is reference identity rather than content equality. Use an immutable wrapper, a hash string, or a type implementing content-based `equals`/`hashCode`.

### Caching Null Results

If compilation can return `null`, `computeIfAbsent` does not store `null` results per the `Map` contract. Use an explicit result type such as `Optional`, a sealed result, or a wrapper to distinguish success, absent output, and errors.

## 31. Example: Caching DSL Expression Results

Suppose a DSL has a pure fee-calculation function:

~~~text
function calculateShipping(weight, rate) pure {
    return weight * rate;
}
~~~

A runtime can memoize by normalized argument pair:

~~~text
key = (weight, rate)

if cache contains key:
    return cache[key]

result = weight * rate
cache[key] = result
return result
~~~

If `weight` and `rate` are decimal types with well-defined equality and rounding, the cache can key on normalized values. If they are floating-point numbers, specify how `NaN`, `-0.0`, precision, and equality are handled. Never round keys solely to boost hit rates if doing so conflates two inputs that produce distinct outputs.

### When Rate Changes

Because `rate` is part of the key, changing `rate` naturally produces a new key. Old entries need not be deleted immediately; eviction can reclaim them later. If `rate` is read implicitly from a pricing table, the table version must be added to the key or tracked as a dependency.

### When the Function Is No Longer Pure

If the function is edited to write logs, read the clock, or call a service, caching can skip required behavior. The compiler must update purity metadata and invalidate related artifacts when semantics change.

## 32. Caching Decisions and Audit Trails

In business DSLs, caching a decision can directly affect accepting, rejecting, or routing transactions. Therefore, cached outcomes should retain provenance and necessary dependency snapshots.

A decision record may contain:

~~~text
CachedDecision
  decisionId
  outcome
  policyFingerprint
  inputSnapshotId
  dependencyVersions
  matchedRuleIds
  explanation
  evaluatedAt
~~~

When explaining an old decision, the system can identify which policy version and snapshot produced it. If a cached decision serves a new request, confirm the current input snapshot and permissions match the key.

### Caches Do Not Replace Audit Logs

Caches can be evicted, cleared, or refreshed. They must never be the sole store for mandatory business evidence. If auditing is required, emit decision events or durable records under a dedicated retention policy.

### Distinguishing Replay from Cache Hits

Replaying re-executes logic on historical data to reconstruct state or verify outcomes. A cache hit merely returns a stored result. The two serve distinct goals; a cache hit does not prove current logic still yields the same outcome if re-run.

## 33. Caching and Build Reproducibility

Caching works best when identical inputs yield identical artifacts. If a compiler emits differing output for the same key due to timestamps, random IDs, map iteration order, or hidden environment state, caching can mask non-reproducibility.

For reproducible builds:

- Pin compiler and plugin versions.
- Include all compiler flags affecting output in keys.
- Sort unordered data deterministically when semantics allow.
- Do not embed arbitrary timestamps or local machine paths.
- Fix locale, timezone, encoding, and newlines where they affect output.
- Record dependency and schema versions.
- Ensure code generation uses no hidden randomness or clocks.

If the same key can produce two different artifacts, investigate compiler non-determinism before trusting a remote cache.

## 34. Caching in Multi-Tenant and Multi-Workspace Environments

A compiler or interpreter service may serve multiple projects. Shared caches save resources but require explicit sharing boundaries.

### Per-Workspace Caches

In-progress tokens, ASTs, and semantic models are usually tied to a workspace or document version. They may be unsuitable for broad sharing if they embed paths, source locations, or editor state.

### Content-Shared Caches

Immutable artifacts produced from identical source fingerprints, compilers, and dependencies can be shared if they contain no workspace-specific data. Path metadata and diagnostics may need separation from shared artifacts.

### Per-Tenant Caches

Execution results depending on tenant data must be partitioned by tenant or security context. Never share outcomes merely because two tenants use identical string business keys.

### Deletion and Isolation

When a workspace or tenant is deleted, identify which cache entries to purge, which are shared public artifacts, and which hold private data. Clear namespaces and ownership rules make enforcing this policy straightforward.

## 35. Caching vs. Other Optimization Strategies

Caching is just one optimization tool. It differs from several superficially similar techniques.

| Technique | Idea | Difference from Caching |
|---|---|---|
| Memoization | Stores function results by arguments. | A form of caching typically applied to pure functions. |
| Incremental computation | Recomputes only affected portions. | May not persist results long-term, relying instead on a dependency graph. |
| Common subexpression elimination | Evaluates a shared expression once within a program. | A compiler transformation, not necessarily a runtime cache. |
| Constant folding | Precomputes constant expressions at compile time. | Result is embedded into IR/AST rather than looked up per run. |
| Precomputation | Computes results ahead of requests. | Not necessarily indexed dynamically by key. |
| Lazy evaluation | Computes only when a value is actually needed. | Controls evaluation timing, not automatic reuse across runs. |
| Idempotency | Repeating an operation has the same effect as running it once. | A behavioral contract, not a caching mechanism. |

A compiler can combine multiple techniques. For example, constant folding eliminates constant computations, incremental compilation skips rebuilding unchanged modules, and artifact caches share outputs across builds.

## 36. Common Mistakes

**Keying solely by name or ID.** The same name can refer to different contents, tenants, or versions. Keys must reflect effective inputs.

**Omitting dependencies.** A schema or module changes yet stale cache entries are reused because fingerprints omitted that dependency.

**Caching side-effecting functions.** A cache hit can skip sending emails, writing to databases, or emitting events that every call must execute.

**Treating TTL as a correctness guarantee.** TTL only bounds staleness; it does not guarantee results reflect the latest data.

**Sharing results across tenants or users.** Cache keys missing security context can leak data or return unauthorized outcomes.

**Not versioning artifacts.** Older ASTs or IR can be deserialized by an incompatible compiler.

**Ignoring cache stampedes.** Multiple concurrent misses can overload the system by computing the same expensive result simultaneously.

**Caching transient errors too long.** Timeouts or network errors can linger as false "not found" results.

**Confusing query plans with query results.** Plans may remain valid across data changes while results go stale immediately.

**Storing mutable objects in shared caches.** One request can mutate a result currently used by another request.

**Failing to bind diagnostics to source versions.** Stale errors may render at shifted offsets after document edits.

**Measuring hit rate without measuring benefit.** High hit rates alone do not prove the cache reduces latency or cost.

**Using caches as the sole durable data store.** Caches can be evicted or lost; business data needing durability requires a dedicated source of truth.

## 37. Process for Designing Result Caching

A practical process can follow these steps:

1. **Select the operation:** identify outputs that are expensive and likely to be reused.
2. **Define the result contract:** data types, error states, side effects, and equivalence conditions.
3. **List effective inputs:** arguments, sources, compiler options, context, snapshots, permissions, and environment.
4. **Identify dependencies:** record modules, schemas, data, or services that can influence outputs.
5. **Design the cache key:** use stable fingerprints without omitting dependencies.
6. **Choose cache scope:** request, execution, document, workspace, process, tenant, or remote service.
7. **Choose invalidation:** versions, dependency graphs, events, TTL, or namespace epochs.
8. **Choose eviction and limits:** entry count, byte capacity, TTL, and suitable LRU/LFU policies.
9. **Handle concurrency:** single-flight, atomic writes, locks, or controlled duplicate computation.
10. **Handle errors and fallbacks:** separate deterministic errors, transient errors, negative results, and cache corruption.
11. **Protect data:** tenant isolation, permission scopes, integrity, and retention.
12. **Measure:** hits/misses, latency, avoided compute, invalidations, evictions, memory, and stale incidents.
13. **Test:** vary each dependency, version, context, permission, clock, and concurrency scenario.

## 38. Checklist for a New Cache Entry

Before caching a new kind of result, answer:

- Is the result deterministic given its declared inputs?
- Does the computation have side effects or read hidden state?
- Which inputs belong in the cache key?
- Are there static or dynamic dependencies to track?
- How are dependency changes detected?
- Is the entry scoped to a request, document, workspace, tenant, or global system?
- Can entries be shared across users or projects?
- Is a TTL needed? If so, what staleness bound is acceptable?
- Is eviction driven by item count or byte size?
- Is negative caching needed, and how long should errors be cached?
- Can two concurrent misses compute in parallel?
- What is the fallback if the cache errors or an entry is corrupted?
- Does the entry need a schema version or checksum?
- Are diagnostics and source spans bound to document versions?
- How is sensitive data protected and deleted under policy?
- Which metrics prove the cache provides real value?

## 39. Deliverables of a Cache Design

A complete result-caching design typically produces:

- **Cache inventory:** result types stored at each compiler/interpreter layer.
- **Computation contract:** purity, determinism, side-effect, and error conditions.
- **Cache key specification:** inputs, versions, options, and fingerprints included in keys.
- **Dependency model:** dependency graph, fingerprints, and change-tracking approach.
- **Invalidation policy:** rules by version, event, TTL, or namespace.
- **Storage policy:** in-process, local disk, shared, or remote cache; schemas and integrity.
- **Capacity policy:** capacity bounds, TTL, and eviction.
- **Concurrency policy:** handling cache stampedes, atomic publication, and computation errors.
- **Security policy:** tenant isolation, access permissions, sensitive data, and retention.
- **Observability:** hits/misses, latency, memory, invalidations, evictions, and stale incidents.
- **Test plan:** verifying correctness across changes to source, dependencies, context, versions, and environment.

Result caching helps compilers and interpreters avoid redoing work whose outcomes remain valid. A cache's value lies in accurately identifying inputs and dependencies, not merely lookup speed. When keys are complete, invalidation is accurate, error states are classified, data is isolated by permissions, and concurrency is controlled, systems accelerate incremental compilation and DSL execution while preserving semantics. Without those guarantees, caching can turn a performance optimization into a source of elusive, hard-to-explain bugs.
