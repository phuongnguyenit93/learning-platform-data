# Incremental Compilation

In a DSL (*Domain-Specific Language*), a program can consist of multiple files, modules, schemas, rules, and resources. When a user edits a small part, recompiling the entire project can be slow even though most contents have not changed. **Incremental compilation** is the technique of recomputing only the work affected by changes while reusing valid results from the previous compilation.

For example, a DSL project deploying a system has modules `shared`, `billing`, `inventory`, and `api`. If a user only changes the text of a log message inside `api`, the compiler does not necessarily need to re-type-check and regenerate code for all of `billing` or `inventory`. If the user changes a public type `Money` in `shared`, modules depending on that type may need to be rechecked.

Incremental compilation rests on three core ideas:

1. Recording dependency relationships among program units.
2. Accurately detecting which inputs or intermediate results have changed.
3. Invalidating and recomputing potentially affected results while keeping still-valid ones.

The goal is reducing response times while producing output equivalent to a full compilation over the exact same source state and configuration.

## 1. What Is Incremental Compilation?

A traditional compiler might run the entire pipeline on every build:

```text
Source files
    |
    v
Lexing and parsing
    |
    v
Semantic analysis
    |
    v
Intermediate representation
    |
    v
Optimization
    |
    v
Code generation
    |
    v
Artifacts
```

In large projects, many pipeline steps repeat even when relevant inputs have not changed. Incremental compilation saves results from earlier runs and determines which parts must rerun.

For example, if `models.dsl` defines type `Customer` and `service.dsl` uses that type, changing an isolated statement inside `service.dsl` may invalidate only that file's results. However, if the public signature of `Customer` changes, files using that type must be re-evaluated.

### 1.1. Incremental Units

A compiler can update at different granularities:

- **File:** a single source file is the unit of analysis and caching.
- **Module:** multiple files grouped into a unit with a public interface.
- **Declaration:** only a single declaration such as a type, function, or rule is recomputed.
- **Expression or node:** a small portion of the AST or IR is updated.
- **Task:** a build step such as schema generation, module compilation, or artifact packaging.

Finer granularity offers greater savings potential, yet tracking dependencies and maintaining consistency become more complex. A moderate DSL can start at the file or module level; an IDE may need incremental analysis down to declarations or expressions.

### 1.2. Output Must Match Full Compilation

The most critical correctness requirement is that incremental results match what a full compiler run would produce on the same source, configuration, and dependencies.

If a change affects a module but the compiler misses the dependency, it might reuse a stale artifact and emit a broken program. Therefore, missing a dependency is far more dangerous than recomputing extra units.

## 2. Why Is Incremental Compilation Needed?

Incremental compilation pays off when analysis or code generation is expensive and each edit touches only part of the program.

Common benefits include:

- **Faster feedback:** users see syntax and type errors sooner in the IDE.
- **Resource savings:** avoids repeating unnecessary analysis and code generation work.
- **Faster builds:** rebuilds only affected modules or tasks.
- **Higher productivity:** shorter edit–run–test cycles.
- **Scaling to large projects:** update time scales with change scope rather than repository size.

For example, a project has 300 modules and the user modifies a leaf module. If the dependency graph shows no other module depends on the changed internals, the compiler can reprocess only that module and directly related artifacts.

However, incremental compilation is not always faster. For tiny projects, tracking dependencies, computing hashes, and managing caches can cost more than a full build. A compiler may choose a full rebuild when change scope is too wide or cache state is untrustworthy.

## 3. Foundational Concepts

### 3.1. Inputs and Intermediate Results

Each compiler stage takes a set of inputs and produces outputs. For example:

| Stage | Inputs | Outputs |
|---|---|---|
| Lexing | Source text | Token stream |
| Parsing | Token stream | AST |
| Name resolution | AST, symbol index, imports | AST with symbol references |
| Type checking | Resolved AST, type environment | Type info and diagnostics |
| Lowering | AST or typed AST | IR |
| Optimization | IR, target options | Optimized IR |
| Code generation | IR, target configuration | Object code or artifact |

An intermediate result can be reused if all inputs affecting it remain unchanged.

### 3.2. Dependency

One unit depends on another if a change in the latter can invalidate the former's result.

For example:

```text
service.dsl uses billing.charge
billing.dsl defines billing.charge
```

The analysis result of `service.dsl` depends on the interface or relevant semantics of `billing.charge`.

### 3.3. Dirty and Clean

A unit is typically called:

- **Clean:** a result already exists and remains valid for current inputs.
- **Dirty:** an input or dependency changed, requiring the result to be recomputed.

Dirty indicates needing an update, not necessarily that the unit's own source text was edited. An untouched file can become dirty because a type it consumes from another file changed.

### 3.4. Invalidation

**Invalidation** is marking a cached result or artifact as no longer usable because a relevant input changed.

For example, when the signature `charge(amount: Money)` changes to `charge(amount: Decimal)`, type-checking results at its call sites may be invalidated.

### 3.5. Cache Keys and Fingerprints

A cache key specifies conditions for reusing a result. It may include content hashes, compiler version, options, dependency fingerprints, and target platform.

A fingerprint represents the state of an input or interface. If the fingerprint changes, dependent results may need recomputation.

## 4. Dependency Graphs

Incremental compilation needs to know relationships between units. These relationships are typically stored in a **dependency graph**.

Each node represents a unit such as a file, module, symbol, or task. An edge indicates that one node's result depends on another node.

For example:

```text
             shared-types
              /       \
             v         v
          billing   inventory
              \       /
               v     v
                 api
```

In this diagram, `billing`, `inventory`, and `api` use shared definitions from `shared-types`. `api` also depends on results from `billing` and `inventory`.

### 4.1. Edge Direction Conventions

Two conventions are common:

- Edge from consumer to dependency: `api -> billing`.
- Edge from dependency to consumer: `billing -> api`.

Either works. The compiler must choose a consistent convention to traverse the graph, locate affected units, and establish build order.

### 4.2. Direct and Transitive Dependencies

If `A` depends on `B`, and `B` depends on `C`, then `A` transitively depends on `C`.

When `C` changes, the impact can propagate through `B` to `A`. The compiler must check whether that change affects the interface `A` consumes, rather than always assuming every edit in `C` forces `A` to recompile.

### 4.3. Dependencies at Different Levels

A compiler can maintain multiple graphs:

- File dependencies: which files import which files or modules.
- Symbol dependencies: which declarations reference which symbols.
- Type dependencies: which type results depend on which type definitions.
- Task dependencies: which build tasks require outputs of other tasks.
- Artifact dependencies: which artifacts were built from which inputs.

Fine-grained graphs reduce redundant work, though they require keeping metadata accurate as ASTs, symbol indexes, or configurations change.

## 5. Detecting Changed Inputs

Before deciding to recompute, the compiler must determine whether inputs have changed.

### 5.1. Timestamps

A simple approach compares modification times of source files and artifacts.

If a source file is newer than the artifact, the task can be marked to rerun.

Advantages:

- Easy to implement.
- Avoids reading and hashing full contents when timestamps are reliable.
- Suits traditional build workflows.

Limitations:

- Timestamps can be inaccurate or low-resolution.
- Copying files may preserve old timestamps.
- System clocks can skew.
- Some tools rewrite files with identical contents but newer timestamps.

Timestamps work well as a fast signal, though high-reliability caches generally pair them with content hashes or fingerprints.

### 5.2. Content Hashing

The compiler can compute a hash from raw bytes or normalized file contents. If the hash is unchanged, the source is treated as unchanged under the chosen hash model.

For example:

```text
hash(models.dsl) = H1
```

After the user edits the file:

```text
hash(models.dsl) = H2
```

If `H1 != H2`, contents changed and dependent results must be reviewed.

Content hashes are more reliable than timestamps for detecting edits, though they require reading contents. For large files, compilers can check timestamps first to skip unnecessary hashing.

### 5.3. Hashing All Task Inputs

A task does not depend on just one file. Outputs can depend on:

- All relevant source files.
- Compiler and plugin versions.
- Compilation flags.
- Grammar or schema versions.
- Target architecture and runtime.
- Environment variables declared as inputs.
- Dependency artifacts and API fingerprints.

The cache key must capture every factor that can alter output. Omitting any input risks reusing stale artifacts when the true output has changed.

### 5.4. Normalization Before Hashing

In some cases, compilers hash a normalized representation rather than raw text. For example, whitespace or comment changes may not affect the AST or semantics.

However, normalization is safe only if the compiler knows precisely what cannot affect output. In indentation-sensitive DSLs, whitespace carries meaning. With macros or source maps, source positions and comments can affect tooling even without changing runtime semantics.

## 6. Distinguishing Internal Changes from Interface Changes

One key way to cut down recompilation is distinguishing internal implementation edits from changes to interfaces consumed by other modules.

For example:

```text
module billing {
    public function total(items: List<Item>): Money
    private function applyDiscount(...)
}
```

If only the body of `applyDiscount` is edited while public signatures and contracts stay the same, consuming modules may not need re-type-checking.

If the public signature changes:

```text
total(items: List<Item>, taxRate: Decimal): Money
```

then call sites invoking `total` may be affected.

### 6.1. API Fingerprints

The compiler can compute a fingerprint from a module's public interface, including:

- Exported symbol names and kinds.
- Function and method signatures.
- Data types and generic constraints.
- Inheritance or public interface relationships.
- Visibility and metadata affecting consumers.
- Invariants or contracts baked into API semantics.

If the internal implementation changes while the API fingerprint remains unchanged, some results for dependent modules can be reused.

### 6.2. Changing a Function Body

Changing a function body may not alter type checking at call sites, yet it can still affect:

- Code generation of the module containing the function.
- Inline expansion if the compiler inlines the function.
- Constant evaluation if the function runs at compile time.
- Macros or templates depending on function internals.
- Effect or contract checks if inferred from the body.

Therefore, "unchanged API" permits reusing only results that truly depend solely on the API. The final artifact of the module whose body changed still must be regenerated.

### 6.3. Private Changes Affecting Public Behavior

A private function might compute a public default value or generate exported metadata. If editing it changes public outputs, the API fingerprint or an associated semantic fingerprint must change too.

Do not decide purely by the `private` keyword; trace actual dependency relationships.

## 7. Invalidation and Change Propagation

When an input changes, the compiler must identify potentially affected results. This process is invalidation.

Suppose a directed graph follows the convention "consumer points to dependency":

```text
api -> billing
api -> inventory
billing -> shared
inventory -> shared
```

If `shared` changes, direct and transitive consumers may need review: `billing`, `inventory`, and `api`.

### 7.1. Computing the Impacted Set

The compiler can traverse reverse dependency edges to find all consumers of a changed node. If the graph stores reverse edges, finding consumers follows outgoing edges.

Not every consumer needs to rerun every step. Only part of its results may be invalidated, depending on the change kind and dependency kind.

### 7.2. Conservative Invalidation

If the compiler is unsure whether a change impacts a unit, it can mark extra units for recomputation. This reduces the risk of stale results at the expense of slower builds.

### 7.3. Precise Invalidation

If the compiler tracks dependencies down to symbols or interface fingerprints, it can preserve more results. This is faster but requires a complete, accurately updated dependency model.

### 7.4. Cascading Propagation

A change can propagate across multiple layers:

```text
Change in shared type
        |
        v
Recheck billing and inventory
        |
        v
Update their exported fingerprints
        |
        v
Recheck api if a consumed interface changed
        |
        v
Regenerate affected artifacts
```

If a dependency's fingerprint does not change, propagation can stop there for steps depending solely on that interface.

## 8. Caching in Incremental Compilation

Caches store computed results for reuse. A compiler can cache token streams, ASTs, symbol indexes, type results, IR, object code, or final artifacts.

### 8.1. Stage-by-Stage Caching

| Cache | Reusable When |
|---|---|
| Token stream | Source content and relevant lexer settings are unchanged |
| AST | Tokens/source and grammar version are unchanged |
| Symbol index | Declarations and relevant namespace rules are unchanged |
| Typed AST | AST and referenced symbol/type dependencies are unchanged |
| IR | Typed AST and lowering configuration are unchanged |
| Optimized IR | IR and optimizer options are unchanged |
| Object code | IR, backend, target, and codegen flags are unchanged |
| Packaged artifact | Input artifacts and packaging configuration are unchanged |

### 8.2. Cache Keys

A cache key must combine all inputs determining the output. Conceptual example:

```text
cacheKey = hash(
    sourceContent,
    compilerVersion,
    grammarVersion,
    compileOptions,
    targetPlatform,
    dependencyFingerprints
)
```

If `compileOptions` changes from optimization level 1 to level 2, object code may differ even though source did not change. Hence, source file hashes alone cannot key every stage.

### 8.3. Local Cache and Remote Cache

- **Local cache:** stored on the developer or build machine, speeding up subsequent runs.
- **Remote cache:** stores artifacts keyed by cache key in a shared location, enabling other machines to reuse previously built results.

Remote caching helps in CI and teams, provided artifacts bind strictly to valid cache keys and undergo provenance verification. Never trust an artifact merely because its filename matches the expected output.

### 8.4. Cache Hits and Cache Misses

- **Cache hit:** an entry matching the current cache key is found and verified valid.
- **Cache miss:** no matching entry exists; the task must rerun.

A system can log cache miss reasons such as source changed, compiler changed, dependency fingerprint changed, or output missing. This helps developers understand why builds still ran.

### 8.5. Caches Are Not the Single Source of Truth

A cache is a copy of reproducible results. If the cache is missing, corrupted, or untrusted, the compiler must be able to recompute from scratch. Clearing the cache can slow builds down, but must never alter program semantics.

## 9. Build Graphs and Execution Order

Incremental compilation typically integrates with a build system managing a task graph.

For example:

```text
compile-shared
      |
      +-------> compile-billing -----+
      |                             |
      +-------> compile-inventory --+--> compile-api --> package
```

Each task declares inputs, outputs, and dependencies. The build system can:

1. Check each task's inputs and cache key.
2. Skip tasks with valid outputs.
3. Enqueue tasks that need execution.
4. Run a task only after its dependencies finish.
5. Run independent tasks in parallel.
6. Record artifacts and metadata for future reuse.

### 9.1. Task Graph vs. Semantic Dependency Graph

A semantic dependency graph describes relationships among symbols, types, or modules in the DSL. A build graph describes relationships among tasks producing artifacts.

The two graphs are related though not always identical. One module might involve multiple tasks such as generating schemas, compiling source, and packaging resources. A task may depend on non-DSL configuration files.

### 9.2. Topological Order

If the build graph is acyclic, the build system can compute a topological order so input tasks finish before consumer tasks.

### 9.3. Tasks Failing to Declare All Dependencies

If a task reads a file without declaring it as an input, the build system will not know when to rerun it. This is a dangerous configuration error because incremental builds can report success while shipping stale artifacts.

## 10. Incremental Compilation in Multi-File DSLs

Consider a DSL project:

```text
shop/
├── shared/types.dsl
├── billing/invoice.dsl
├── inventory/stock.dsl
└── api/checkout.dsl
```

Dependencies:

```text
# shared/types.dsl
public type Money = Decimal
public type ProductId = String
```

```text
# billing/invoice.dsl
import shared.Money

public function calculateTotal(items: List<Item>): Money
```

```text
# inventory/stock.dsl
import shared.ProductId

public function available(id: ProductId): Boolean
```

```text
# api/checkout.dsl
import billing.calculateTotal
import inventory.available
```

### 10.1. Internal Change in Checkout

If only a log message in `checkout.dsl` changes, the compiler must re-parse and recompile the affected portion of `api`. If the log does not affect exported APIs, `billing` and `inventory` stay intact.

### 10.2. Interface Change in Money

If `Money` changes from a `Decimal` alias to a nominal type with distinct rules, `billing.calculateTotal` may require re-type-checking. Call sites in `api` may also need rechecking if the function's interface fingerprint changed.

`inventory` does not use `Money`, so it can skip rerunning.

### 10.3. Changing Compiler Options

If the target switches from runtime A to runtime B, code-generation steps must rerun even if source and AST are unchanged. Some parse or semantic analysis caches may still be reused if the target does not affect them.

### 10.4. Changing Dependency Versions

If the version of `shared` changes, the analyzer must re-resolve dependencies and compare API fingerprints. If interfaces did not change, some consuming modules can keep semantic results; if APIs changed, affected consumers must be invalidated.

## 11. Incremental Compilation with Macros, Templates, and Code Generation

A DSL may support macros, templates, or code generation from schemas. These mechanisms complicate dependencies because output can depend on multiple sources.

For example:

```text
generateClient from schema "api.schema"
using template "client.template"
target "typescript"
```

The client artifact depends on:

- Contents of `api.schema`.
- Contents of the template.
- Generator version.
- TypeScript target options.
- Dependencies referenced by the schema.

If you hash only the schema while ignoring the template or generator version, the compiler can reuse stale client code after the template changed.

### 11.1. Macro Expansion

Macros can expand into ASTs or tokens. Expansion results depend on the macro definition, arguments, environment, and potentially the call site. When a macro definition changes, every macro invocation may need reanalysis.

### 11.2. Template Generation

Code-generation templates typically depend on model data and template files. The compiler must track both input kinds and retain source maps or origin metadata if errors need tracing back to the DSL.

### 11.3. Generated Source

If generated code is fed back into the compilation pipeline, mark that artifact as a derived input. Never treat it as an independent source detached from its generator, or invalidation will miss changes to original sources.

## 12. Correctness and Determinism

Incremental compilation helps only if results are correct. A core rule is that every influential input must be declared or tracked.

### 12.1. Never Miss a Dependency

If a task reads a config file, environment variable, or external resource without recording a dependency, edits there may fail to trigger rebuilds.

### 12.2. Never Reuse Caches Across Different Configurations

Caches must distinguish options affecting output, such as:

- Compiler version.
- Plugin versions.
- Target platform.
- Optimization flags.
- Feature flags.
- Schema or dependency versions.
- Encoding and parser options if they affect output.

### 12.3. Compiler Determinism

If the compiler depends on wall-clock time, unstable file traversal order, or changing network data, identical inputs can yield differing outputs. This makes caching unreliable.

Compilers should avoid implicit environmental dependencies. Necessary external inputs must be declared, pinned, or included in cache keys.

### 12.4. Comparing Incremental Builds Against Full Builds

One system-level verification approach compares artifacts or semantic outputs of an incremental build against a full build over the same snapshot. This validates build-mechanism equivalence; detailed testing belongs in the project's test suite.

## 13. Deletions, Renames, and Moves

Change tracking covers more than edited file contents. The compiler must also handle deleting, renaming, and moving sources.

### 13.1. Deleting a File

If a file is deleted, the symbols it provided no longer exist. Consumers referencing those symbols must be reanalyzed and may raise unresolved-reference errors.

### 13.2. Renaming a File

If file paths form part of module identity or source mappings, renaming a file alters source identity. If namespaces are path-independent, renaming may update only metadata and diagnostic locations.

### 13.3. Moving a File

The compiler must distinguish moving identical contents from deleting an old file and adding a new one. Caches may reuse the AST if contents and relevant conditions remain unchanged, though source spans and URIs must be updated.

### 13.4. Renaming a Symbol

Renaming a symbol affects resolved references to that symbol. If the analyzer maintains symbol identities and a reference index, it can pinpoint consumers rather than text-searching the entire project.

## 14. Incremental Analysis in IDEs

IDEs need immediate feedback as users type, so incremental analysis typically operates at finer granularity than normal builds.

A Language Server can maintain:

- Contents and versions of open documents.
- Token streams and ASTs per file.
- Symbol indexes and dependency graphs.
- Name-resolution and type-checking results.
- Diagnostics keyed by document version.
- Caches of unchanged expressions or declarations.

### 14.1. Editing an Expression

If the user edits a literal inside a function, the parser may update only the affected AST region. The semantic analyzer rechecks that node and dependent expressions.

### 14.2. Editing a Public Signature

If the user changes a parameter type on a public function, the analyzer finds call sites resolved to that function. Those call sites may need re-type-checking.

### 14.3. Unsaved Documents

IDEs analyze live in-memory buffers, not only files on disk. When multiple files are open and unsaved, the workspace snapshot must combine the current version of each document accurately.

### 14.4. Cancelling Stale Work

Users may keep typing while an analysis pass runs. The IDE can cancel or discard stale results once a document version is superseded, prioritizing the latest snapshot.

### 14.5. Approximate Analysis on Incomplete Files

While typing, source code may temporarily be syntactically invalid. Recovering parsers can build a partial AST so the IDE still provides completions and diagnostics for intelligible regions.

## 15. Incremental Compilation and Parallel Execution

Once the dependency graph is established, independent units can be processed in parallel.

For example:

```text
           shared
          /      \
         v        v
      billing  inventory
          \      /
           v    v
             api
```

After `shared` completes, `billing` and `inventory` can compile in parallel if no additional dependency connects them. `api` runs once required outputs are ready.

### 15.1. Benefits

- Utilizes multiple CPU cores.
- Reduces build time for graphs with independent branches.
- Combines naturally with remote caching and task scheduling.

### 15.2. Requirements

- The dependency graph must be complete.
- Tasks must not overwrite each other's outputs outside defined rules.
- Caches and artifacts must be concurrency-safe.
- Publishing or committing outputs must be controlled.
- Task errors must propagate to dependent tasks per policy.

### 15.3. Cache Race Conditions

Two workers may request the same missing cache key concurrently. Avoid having both write partial artifacts or one worker reading while another writes.

One pattern writes to a temporary file, verifies completion, and atomically renames into the cache location. Locks or content-addressed storage can also be used depending on architecture.

## 16. Incremental Compilation and Error States

When one unit fails to compile, the compiler must manage stale artifacts of that unit and its consumers.

### 16.1. Never Treat Stale Artifacts as Newly Built

If `billing` changes and fails compilation, an older `billing` artifact may remain on disk. The build system must never silently bundle the stale artifact as the result of new source, unless an explicit mode permits falling back to the last good build and clearly displays that status.

### 16.2. Retaining Independent Successes

An unrelated module can compile cleanly and retain its new artifact even when another module fails. However, the final project artifact should be published only once build conditions are met.

### 16.3. Stale Diagnostics

When a file is edited and reanalyzed, old diagnostics from previous versions must be replaced or cleared. Otherwise, the IDE may keep displaying already-fixed errors.

### 16.4. Dependency Failures

If a foundational module fails to compile, dependent modules may lack enough information to proceed. The compiler can halt that branch while still analyzing independent branches to give helpful feedback.

## 17. Designing Safe Caches

Caches can reside locally or on a shared server. Key principles prevent serving wrong results:

- Cache keys must include every influential input.
- Artifacts should be written atomically after task success.
- Cache metadata must store compiler and dependency versions.
- Never reuse artifacts of unknown provenance.
- Verify checksums to detect data corruption.
- Enforce expiration or cache cleanup policies to manage storage.
- Cache misses must trigger recomputation without altering semantics.

### 17.1. Content-Addressed Storage

Some systems key artifacts by content hash or cache key hash. Identical inputs map to identical artifacts, letting multiple projects share results when all matching conditions align.

### 17.2. Remote Caches and Trust

Remote caches let multiple machines share artifacts, but require read/write access controls and integrity verification. If an artifact is replaced with contents not matching its cache key, builds can produce broken or unsafe results.

### 17.3. Cache Eviction

Cache eviction deletes old or rarely used entries to reclaim space. Because caches are reproducible, eviction must never destroy the project's sole source of truth.

## 18. Levels of Incrementality

Not every compiler shares the same granularity. They can be broadly categorized:

| Level | Update Unit | Characteristics |
|---|---|---|
| File-level build | Source file | Simple, suitable for small projects or independent modules |
| Module-level build | Module | Based on module interfaces and dependencies |
| Task-level build | Task/artifact | Integrated with build systems, supports caching and parallelism |
| Semantic incremental | Symbol/declaration | Tracks references and API fingerprints |
| IDE incremental | AST node or document region | Fast feedback while editing |

These levels can coexist. An IDE can analyze incrementally at the node level while release builds package at the module level.

## 19. Comparing Full Compilation and Incremental Compilation

| Criterion | Full Compilation | Incremental Compilation |
|---|---|---|
| Scope | Recomputes the full pipeline or most of the project | Recomputes only affected parts |
| Time for small edits | Can be slow | Usually faster if dependencies are well tracked |
| Implementation complexity | Relatively simple | Higher due to dependencies, caching, and invalidation |
| Risk of stale cache | Lower when recomputing everything | Requires strict control over inputs and cache keys |
| Consistency | Easy to reason about from one source snapshot | Must manage snapshots and per-unit states |
| Resource usage | May repeat substantial work | Saves CPU and I/O |
| Best suited for | Small projects, clean builds, baseline checks | Large projects, IDEs, frequent edit loops |

Full compilation remains useful as a baseline, clean build mode, and recovery path when caches or dependency metadata become untrustworthy.

## 20. Example Incremental Compilation Workflow

Suppose a project has modules:

```text
core-types
    |
    +----> payments ----+
    |                  |
    +----> orders ------+----> storefront
```

Each module has its own API fingerprint and artifact.

### 20.1. Initial Build

On the first run, no valid cache exists. The compiler must:

1. Parse and check `core-types`.
2. Produce the API fingerprint and artifact for `core-types`.
3. Compile `payments` and `orders` against `core-types`'s interface.
4. Compile `storefront` against the interfaces of `payments` and `orders`.
5. Save cache keys, fingerprints, and artifacts for each unit.

### 20.2. Internal Edit to Orders

The user changes an internal algorithm inside a private function in `orders` without altering its public API.

The compiler can:

1. Detect that the content hash of `orders` changed.
2. Re-parse and recompile `orders`.
3. Recompute its API fingerprint.
4. Compare the new fingerprint with the old one.
5. Since the fingerprint did not change, retain semantic results of `storefront` depending on that API.
6. Emit a new artifact for `orders` and repackage affected components.

### 20.3. Changing a Public Function Signature

If `orders.createOrder` changes its parameters or return type, its API fingerprint changes. `storefront` must be rechecked because it may call that function with the old signature.

`payments` does not need to rerun if it does not depend on the modified symbol or metadata.

### 20.4. Changing the Compiler Version

If the compiler version changes, cache keys for stages depending on the compiler version become invalid. Some source or token caches may still be reused if format and semantics are compatible, though the compiler must explicitly govern that policy.

## 21. Special Factors Affecting Incremental Builds

### 21.1. Environment Variables

If the compiler reads an environment variable to choose targets or features, that value must be treated as an input. Otherwise, environment changes fail to trigger rebuilds.

### 21.2. Auto-Generated Files

Generated files must retain provenance links to their generator and its inputs. When a schema changes, generated files and their consumers may need updates.

### 21.3. Plugins and Compiler Extensions

Plugins can add grammar rules, validation rules, or code generation. Cache keys must factor in plugin versions and plugin configurations if they affect output.

### 21.4. Time and Network Data

A build step reading current wall-clock time or querying a remote API can produce non-deterministic results. Reliable caching requires pinning inputs, capturing snapshots, or marking the task uncacheable.

### 21.5. Configuration Files and Lockfiles

Edits to project configuration, dependency lockfiles, or target settings can affect many tasks even when sources are untouched. Include those files in the dependency graph.

## 22. Observing and Diagnosing Incremental Builds

When a build behaves unexpectedly, developers need to see which tasks ran, which were skipped, and why.

Useful build logs might show:

```text
[UP-TO-DATE] compile:core-types
[EXECUTED]   compile:orders (source content changed)
[UP-TO-DATE] compile:payments (inputs unchanged)
[EXECUTED]   compile:storefront (orders API fingerprint changed)
[FROM-CACHE] package:assets
```

Helpful information includes:

- Cache hit or miss.
- Which input changed.
- Which dependency fingerprint changed.
- Which tasks were invalidated.
- Reason a task had to rerun.
- Duration of each stage.
- Where artifacts were written and from which cache key.

This information distinguishes slow builds caused by overly broad dependency graphs, frequent cache misses, or tasks legitimately needing recomputation.

## 23. Common Mistakes

**Comparing timestamps alone.** Timestamps may not accurately reflect content; use fingerprints or proper verification mechanisms.

**Hashing source files alone.** Outputs also depend on compiler version, options, targets, plugins, and dependencies.

**Omitting hidden dependencies.** A task reading a file or environment variable without declaring it as an input can keep stale artifacts.

**Overly broad invalidation.** Rebuilding the whole project on every edit throws away most incremental gains.

**Overly narrow invalidation.** Missing a consumer of a modified API causes the compiler to reuse invalid results.

**Confusing internal edits with API changes.** You can keep certain semantic results of consumers if interfaces did not change, though the artifact of the module whose body changed still needs updating.

**Reusing artifacts after failed compilations.** Stale artifacts must not be presented as outputs of new source unless verified valid.

**Not versioning IDE documents.** Stale analysis results can be applied to newer text and show wrong diagnostics.

**Lacking a full rebuild for comparison.** When caching or dependency tracking misbehaves, you need a clean rebuild from scratch to recover and compare.

## 24. Key Takeaways

- Incremental compilation recomputes only affected parts and reuses still-valid results.
- Dependency graphs indicate which units can be impacted by edits to another unit.
- Dirty, clean, and invalidation describe validity states of intermediate results.
- Timestamps, content hashes, and fingerprints detect changes; cache keys must include all influential inputs.
- Distinguishing internal edits from API changes reduces consumer recompilation.
- Invalidation must be conservative enough not to miss dependencies, yet precise enough to avoid redundant recomputation.
- Caches can store ASTs, symbol indexes, typed ASTs, IR, object code, and artifacts; each needs its own reuse conditions.
- Build graphs orchestrate tasks, topological ordering, caching, and parallel execution.
- Macros, templates, plugins, generated sources, and environment variables can also be dependencies.
- IDEs need snapshots and document versions so incremental results do not go stale.
- Full builds remain valuable as clean builds, recovery paths, and comparison baselines.

## 25. Self-Check Questions

1. What is incremental compilation, and what problem does it solve in large DSL projects?
2. Distinguish between a semantic dependency graph and a build task graph.
3. Why can an unmodified file still be marked dirty?
4. What is invalidation? Give an example when a public type changes.
5. What are the advantages and limitations of timestamps vs. content hashes when detecting changes?
6. What kinds of inputs besides source file contents should a cache key include?
7. How do API fingerprints distinguish internal edits from interface changes?
8. Why might editing a private function's body still require regenerating code for the module containing it?
9. Describe how a change in a foundational module propagates through the dependency graph.
10. What do cache hit and cache miss mean? Why should caches not be the single source of truth?
11. Why must a task reading an environment variable or template declare the corresponding dependency?
12. How must incremental analysis in an IDE manage document versions and workspace snapshots?
13. When two independent tasks both need to run, under what conditions can the build system run them in parallel?
14. Why is the ability to run a full rebuild needed for recovery or verifying incremental results?
