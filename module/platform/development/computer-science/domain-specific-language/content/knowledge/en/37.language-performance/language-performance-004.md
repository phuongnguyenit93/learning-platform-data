# Incremental Analysis

In Domain-Specific Language (DSL) performance, **incremental analysis** is the technique of re-analyzing only the data affected after a change while reusing prior analysis results for unchanged parts. Rather than reading, parsing, resolving names, type-checking, and rebuilding the entire model from scratch every time a user edits a line of DSL, the toolchain pinpoints exactly what changed, what depends on it, and recomputes only the required results.

For example, suppose a DSL project has 300 modules. A user edits only a single expression inside the `billing` module. If that change does not affect the `catalog` or `reporting` modules, the IDE and compiler can preserve the analysis results of independent modules. Only `billing` and the parts actually depending on its interface or results need updating. This delivers faster feedback, lowers CPU and memory consumption, and improves the experience when working on large projects.

Incremental analysis is not simply saving old results and skipping subsequent steps. The system must track dependencies, determine which inputs affect which outputs, detect changes accurately, invalidate caches when necessary, and guarantee that the final result matches a full analysis over the same input snapshot. Missing a dependency causes the toolchain to display stale results despite changed source. Overly broad invalidation remains correct, yet forfeits performance gains.

## 1. What is incremental analysis?

Incremental analysis maintains analysis results across multiple versions of input. Each change creates a new version; the engine determines the affected region and updates the relevant results.

### 1.1. Full analysis

Full analysis processes the entire input as a single unit. For a DSL compiler, the pipeline may include reading source, lexing, parsing, building the AST, resolving symbols, type checking, validation, and generating intermediate representation. This approach is straightforward and typically serves as the baseline for verifying correctness.

### 1.2. Incremental analysis

Incremental analysis recognizes what changed and partially updates results. Unaffected nodes can continue using previous results as long as their fingerprints and dependencies remain valid.

### 1.3. Versioned analysis

Each edit produces a snapshot or revision. Analysis results must be tagged with their corresponding revision to avoid mixing ASTs, symbol tables, and diagnostics from different source states.

### 1.4. Correctness

A proper incremental implementation must yield results equivalent to full analysis for the same input snapshot, configuration, and toolchain semantics. Differences should lie only in execution time or metadata that does not affect semantics.

### 1.5. Incremental does not mean skipping checks

If a change can affect a result, the related part must be recomputed. Optimization is valid only when the engine has sufficient proof that the old result remains correct.

## 2. Why DSLs need incremental analysis

DSLs are widely used in IDEs, build systems, configuration editors, rule engines, and modeling tools. Users modify source continuously, so analyzing the entire project after every operation can cause severe latency.

### 2.1. Fast feedback in editors

As the user types a character, the IDE can update syntax highlighting, completion, and diagnostics for the relevant region without waiting for the entire project to be re-analyzed.

### 2.2. Shorter build times

If only one module or file changes, the build tool can avoid compiling or validating unaffected parts.

### 2.3. Resource savings

Large projects can contain many modules, schemas, rules, and dependencies. Reusing valid results saves CPU, memory, I/O, and network bandwidth.

### 2.4. Continuous interactivity

DSL tools may need to re-analyze after every edit, or when users switch profiles, select targets, or change a parameter. Incremental analysis keeps interactive responsiveness steady.

### 2.5. Multi-module project analysis

A change in an independent module should not force re-analyzing the whole workspace. A dependency graph constrains the scope of recomputation.

### 2.6. Better scalability

As a project grows from a few files to thousands, full analysis becomes prohibitively slow. An incremental architecture keeps per-change cost proportional to the affected region rather than the entire project.

## 3. Distinguishing incremental analysis from related techniques

These concepts often work together but address different problems.

| Technique | Goal |
|---|---|
| Incremental parsing | Update syntactic structure after source changes |
| Incremental semantic analysis | Update affected symbols, types, and semantic results |
| Incremental compilation | Recompile only necessary parts |
| Incremental build | Re-run only tasks whose inputs or prerequisites changed |
| Caching | Reuse previously computed results |
| Memoization | Remember function results by input key |
| Live analysis | Update results while the user is editing |
| Change detection | Identify which inputs have changed |

### 3.1. Incremental parsing

Incremental parsing focuses on updating the parse tree or AST when a source segment is edited. It does not by itself handle cross-module dependencies or type checking.

### 3.2. Incremental semantic analysis

Semantic analysis determines the meaning of the AST, such as name resolution, type checking, and domain constraints. Incremental semantic analysis recomputes results that depend on the modified AST subtrees or symbols.

### 3.3. Incremental compilation

Incremental compilation decides which source parts require recompilation. It can build on incremental parsing and semantic analysis, while also considering compiler options, dependency ABIs, and generated outputs.

### 3.4. Incremental build

Incremental builds operate at the task-graph level. They determine which tasks need to re-run based on inputs, outputs, dependencies, and cache state. A task may invoke either an incremental or a full compiler.

### 3.5. Caching

Caching stores results for reuse. If a cache key omits an important input or dependency, the cache can serve invalid stale results. Incremental analysis requires a precise invalidation strategy.

### 3.6. Live analysis

Live analysis provides the near-real-time update experience. It typically uses incremental analysis while also managing debouncing, cancellation, stale results, and interactive task prioritization.

## 4. Data model for incremental analysis

To know what needs recomputation, the engine must represent inputs, results, and dependency relationships.

### 4.1. Input nodes

An input node may be a DSL file, schema, configuration, dependency descriptor, plugin metadata, or an environment value captured into the snapshot.

### 4.2. Analysis nodes

An analysis node represents a computation such as parsing a file, building a symbol table, resolving imports, inferring types, or validating a rule set.

### 4.3. Output nodes

An output node may be an AST, symbol index, type result, diagnostic, intermediate representation, or generated artifact.

### 4.4. Dependency edges

Edges describe that one node's output depends on another node's input or output. When a node changes, the engine traverses the dependency graph to locate potentially affected results.

### 4.5. Revisions

A revision identifies a source or workspace snapshot. It can be an editor document version, commit ID, build invocation ID, or an internal monotonic revision.

### 4.6. Fingerprints

A fingerprint is an identifier computed from relevant inputs. It can be a content hash, normalized syntax, configuration hash, or a combination of components.

### 4.7. Analysis records

An analysis record may store node ID, input fingerprint, dependency fingerprints, tool version, output reference, diagnostics, and completion status.

## 5. Incremental analysis pipeline

A typical pipeline detects changes, determines the affected scope, recomputes, and updates the snapshot.

~~~mermaid
flowchart TD
    A[New source or configuration snapshot] --> B[Detect changes]
    B --> C[Find affected dependency nodes]
    C --> D[Invalidate stale results]
    D --> E[Recompute affected analysis]
    E --> F[Update semantic and diagnostic state]
    F --> G[Publish consistent snapshot]
    G --> H[Reuse valid results next time]
~~~

### 5.1. Receiving a new snapshot

The engine acquires new source and configuration. Files must be read at a consistent revision to avoid analyzing file A before an edit and file B after the edit within the same result.

### 5.2. Change detection

Compare revisions, timestamps, file metadata, or content hashes to determine changed inputs. In editors, change events can specify the exact edited ranges.

### 5.3. Finding the affected region

Using the dependency graph, the engine identifies which analysis nodes depend directly or transitively on the changed inputs.

### 5.4. Invalidating stale results

Results no longer valid are marked stale. Do not evict caches immediately if old snapshots must be kept for in-flight requests or rollbacks.

### 5.5. Recomputation

The scheduler recomputes affected nodes in dependency order. Independent nodes can run in parallel if there are no resource or state conflicts.

### 5.6. Merging results

New results are merged with still-valid old results. Merging must produce a consistent snapshot so consumers never observe half-old, half-new state.

### 5.7. Publishing the snapshot

Once analysis finishes according to policy, the engine publishes the new revision to the IDE, build tool, or caller. Results should carry the revision so consumers recognize freshness.

## 6. Input change detection

Change detection is the first step. If detection fails, every downstream incremental step can become wrong.

### 6.1. Timestamps

File timestamps are cheap to check but unreliable as sole proof. Some tools preserve timestamps, filesystems have varying timestamp granularity, and content can change without timestamps reflecting expectations.

### 6.2. File sizes

Size catches some changes, yet two different contents can have identical byte lengths. Never rely on size as the sole fingerprint.

### 6.3. Content hashes

Content hashing indicates whether a file changed with very low collision probability depending on the algorithm. Hashes must be computed over bytes or a well-defined normalized representation.

### 6.4. Version counters

Editors or document stores can supply a monotonically increasing version per edit. Versions help detect stale results, provided they are bound to document identity.

### 6.5. Version control revisions

CI builds can use commit IDs or diffs between two revisions. Account for generated files, submodules, and uncommitted changes when building from a working tree.

### 6.6. File watchers

File watchers detect changes quickly, yet can coalesce events, drop events when buffers overflow, or emit multiple events for a single operation. Provide periodic rescans or fingerprint checks for reconciliation.

### 6.7. Renames and deletes

A rename may be equivalent to deleting an old file and adding a new one, though IDEs may preserve document identity. Deletes must invalidate all dependencies on the file, its symbols, and resources it provided.

### 6.8. Configuration changes

Changing compiler options, DSL version, target platform, profiles, or plugins can render many results stale even when source files are untouched. These factors must be fingerprint inputs.

## 7. Dependency tracking

Dependency tracking records relationships between inputs and analysis results. It is the foundation for knowing what needs recomputation on change.

### 7.1. Explicit dependencies

Explicitly declared dependencies, such as module A importing module B or a compile task depending on generated source.

### 7.2. Implicit dependencies

A computation may read data not directly visible in source, such as a macro reading a schema file, a compiler plugin reading configuration, or a generator inspecting environment variables. These inputs must also be recorded.

### 7.3. Fine-grained dependencies

Tracking at file, declaration, symbol, or expression level narrows invalidation scope. However, finer granularity increases metadata volume and dependency management complexity.

### 7.4. Coarse-grained dependencies

Tracking at module or project level is simpler but may recompute unaffected parts. It is a sensible choice early on or when fine-grained graph maintenance costs too much.

### 7.5. Symbol-level dependencies

A file may declare many symbols. If a consumer uses only one symbol, changes to unrelated declarations need not force re-analyzing the consumer, provided the interface the consumer uses stays unchanged.

### 7.6. Negative dependencies

A result may depend on the non-existence of a symbol or file. If a newly added file causes a previously unresolved name to resolve, results that relied on its absence must be updated.

### 7.7. Dynamic dependencies

Plugins or macros may determine dependencies at runtime. The engine must record actual inputs read or require plugins to declare dependencies completely.

### 7.8. Dependency invalidation

When an input changes, the engine traverses the reverse dependency graph to locate consumers needing recomputation. Avoid both missing edges and unnecessary invalidations.

## 8. Dependency graphs and impact scope

An analysis graph models the chain of relationships from source to results.

~~~mermaid
flowchart TD
    A[common.dsl] --> C[Symbol table]
    B[orders.dsl] --> D[Orders AST]
    C --> D
    D --> E[Orders type analysis]
    E --> F[API validation]
    G[api.dsl] --> F
    H[logging.dsl] --> I[Logging analysis]
~~~

If `common.dsl` changes, the `Orders` AST or semantic results may need updating depending on imports. `logging.dsl` sits on an independent branch and can retain its cached results.

### 8.1. Forward dependencies

Forward dependencies describe which nodes a given node requires. They determine prerequisites and analysis order.

### 8.2. Reverse dependencies

Reverse dependencies reveal which nodes consume the current node's output. They drive impact analysis and invalidation.

### 8.3. Transitive impact

A change in node A can affect B, which in turn affects C. The engine must traverse the entire relevant dependency path, not only direct consumers.

### 8.4. Impact boundaries

A change may alter the AST while leaving the public interface unchanged. If consumers depend only on the public interface, the engine can stop invalidation at that boundary.

### 8.5. Dependency summaries

Storing dependency summaries such as public symbol sets or ABI fingerprints lets the engine verify whether consumers actually need re-analysis.

### 8.6. Graph snapshots

The graph must be tied to a revision and configuration snapshot. Never mix edges created across two different revisions if doing so compromises consistency.

## 9. Incremental lexing and parsing

A parser can update part of the syntax tree when a user edits a source region.

### 9.1. Lexical state

A lexer can record states at synchronization points such as line or block boundaries. When a region changes, the lexer resumes from the nearest checkpoint before the edit and continues until token states stabilize.

### 9.2. Token ranges

Editors typically supply an edited range. The lexer can re-tokenize just that region plus a small surrounding window needed to handle merged or split tokens.

### 9.3. Parser checkpoints

The parser can save state at safe boundaries like declarations or statements. After an edit, the parser restores from the checkpoint preceding the change.

### 9.4. Reparse regions

Only potentially affected subtrees are re-parsed. If an edit removes an enclosing brace or delimiter, the reparse region may expand to the parent block or the whole file.

### 9.5. Stable node identities

Stable node identities preserve diagnostics, symbol references, and editor selections across parses. Never use a bare source offset as an ID, since inserting text earlier shifts every offset.

### 9.6. Error recovery

While users type, source may be temporarily invalid. An IDE parser can emit error nodes and preserve readable parts of the tree, whereas compiler release or execution paths must demand valid parses.

### 9.7. Parser complexity

An incremental parser should avoid frequently re-parsing nearly the entire file on tiny edits. Nonetheless, when outer structure changes, a broad reparse may be necessary to preserve correctness.

### 9.8. Grammar changes

If the DSL grammar or parser version changes, cached checkpoints and ASTs become invalid. The grammar version must be part of the cache key.

## 10. AST diffs and node identity

AST diffing compares syntax trees before and after a change to identify added, deleted, or modified nodes.

### 10.1. Structural comparison

Compare node kinds, names, child structures, and normalized content. Structural comparison avoids treating every offset shift as a semantic change.

### 10.2. Source positions

Source spans link nodes to text editors and diagnostics. Positions can shift while node semantics remain unchanged.

### 10.3. Stable identity strategies

Strategies include combining declaration name with parent scope, persistent node IDs, or matching heuristics. No single strategy fits all grammars.

### 10.4. Inserts and deletes

When a declaration is added or removed, symbol tables and references can be affected. The engine must invalidate lookups depending on that scope.

### 10.5. Renames

Renaming a symbol typically updates the declaration, references, imports, and diagnostics. Rename refactoring can rely on symbol identity rather than matching raw name strings.

### 10.6. Semantic equivalence

Two source snippets may differ in text yet remain semantically equivalent, such as whitespace or comment edits. Normalized ASTs or semantic fingerprints prevent unnecessary invalidations.

### 10.7. Matching ambiguity

When multiple nodes look similar, matching heuristics can misassign identities. When uncertain, the engine should allocate new node identities or broaden analysis scope instead of reusing wrong results.

## 11. Incremental symbol resolution

Symbol resolution locates the declaration matching an identifier in the current scope. Results can be reused if the relevant scopes and declarations have not changed.

### 11.1. Symbol tables

Symbol tables store names, kinds, scopes, declaration locations, visibility, and metadata. They can be organized by module or namespace.

### 11.2. Import dependencies

If file A imports module B, changes to B's exports can affect A. If only B's internal implementation changes, A may not need re-resolution.

### 11.3. Scope invalidation

Adding a declaration to a scope can alter prior lookup results, including previously unresolved lookups. Dependency tracking must record queried scopes, not only resolved symbols.

### 11.4. Public interface fingerprints

Compute fingerprints from public declarations, exported types, and signatures. Consumers only need re-analysis when the fingerprint of an interface they use changes.

### 11.5. Namespace changes

Changing a namespace or package path can affect many imports and generated references. The engine must track namespace-to-module mappings as well.

### 11.6. Ambiguous references

If adding a declaration makes a previously unique reference ambiguous, consumers depending on that scope must be re-analyzed.

### 11.7. Unresolved references

When a new module appears or an import path changes, unresolved references can become resolved. Negative dependencies detect this transition.

## 12. Incremental type checking

Type checking ensures expressions and declarations have compatible types. Type results can depend on declarations and type environments across many modules.

### 12.1. Type environments

A type environment maps symbols to types, constraints, and generic parameters. It serves as an input to expression checking.

### 12.2. Local type results

An expression can be type-checked independently if its operands' types remain unchanged. The engine can retain the result while AST node and type environment fingerprints stay valid.

### 12.3. Type dependencies

If a function signature changes, callers may require re-type-checking. If only the function body changes while the signature stays identical, callers may keep their type results.

### 12.4. Generic inference

Generic inference can span multiple call sites or constraints. When one constraint changes, invalidation scope can extend beyond the edited expression.

### 12.5. Overload resolution

Adding a new overload can cause an existing call expression to pick a different function or become ambiguous. The lookup set of the overload group must be tracked.

### 12.6. Type alias and schema changes

Changing a type alias or schema field type can affect all referencing consumers. Public type fingerprints identify this scope.

### 12.7. Constraint propagation

A change can propagate constraints across multiple expressions. Engines can use a worklist to iterate until results stabilize.

### 12.8. Error recovery

In editors, an unknown type can be represented by an error/unknown type to continue checking other parts. Never treat an unknown type as proof that the program is valid.

## 13. Incremental semantic analysis for domain-model DSLs

Many DSLs enforce not only type checking but also domain rules such as workflows, policies, schema mappings, or deployment models.

### 13.1. Domain model nodes

A declaration may create model nodes such as services, endpoints, rules, resources, or events. The semantic analyzer builds relationships among nodes.

### 13.2. Rule dependencies

A rule can reference fields, constants, or other rules. When a dependency changes, only affected rules and consumers need re-evaluation.

### 13.3. Cross-references

References across files or modules need indices for fast consumer lookup. When a declaration changes, the engine queries the reverse index to compute the affected set.

### 13.4. Constraint validation

Constraints like unique names, allowed transitions, or resource compatibility may depend on the entire set of declarations within a scope. Changing one element can alter the validity of others.

### 13.5. Global invariants

Some invariants only apply across the whole model, such as ensuring no two resources share an external identifier. Engines can use indices and summaries to re-check relevant invariants instead of scanning everything when scope can be proven.

### 13.6. Dependency summaries

Each module can publish summaries such as exported services, event types, endpoints, or resources. Consumers rely on summaries instead of re-parsing the producer's entire source.

### 13.7. Dynamic models

If plugins or macros generate declarations dynamically, record the origin and dependencies of generated declarations. Changes to the plugin or generator inputs can invalidate the entire generated model subset.

## 14. Invalidation and recomputation

Invalidation identifies which results are no longer trustworthy. Recomputation recalculates those results.

### 14.1. Direct invalidation

When an input node changes, analysis nodes directly reading that input are invalidated.

### 14.2. Transitive invalidation

If the output of analysis node A changes, consumers depending on that output may require invalidation in turn, continuing until unaffected boundaries are reached.

### 14.3. Change propagation

Not every downstream node must invalidate when upstream source changes. If a public summary remains identical, consumers depending only on that summary can continue reusing old results.

### 14.4. Worklist algorithm

The engine can maintain a queue of nodes to process. When a node's output changes, enqueue its consumers into the worklist. Terminate when the worklist empties and state stabilizes.

### 14.5. Equality of results

Define equality for outputs: structural fingerprints for ASTs, type identity and constraints for type results, and content hashes for generated artifacts.

### 14.6. Avoiding unnecessary propagation

If a new output equals the previous output, stop propagating invalidation downstream to consumers that depend solely on that value. This is a critical optimization.

### 14.7. Conservative invalidation

When inability to prove an output unchanged exists, broader invalidation is the safe choice. The system may run slower, but it will never serve stale results.

### 14.8. Recomputation ordering

Recompute in dependency order so consumers always observe updated outputs. Independent nodes can run in parallel.

## 15. Fixed-point analysis and dataflow

Some analyses cannot be updated in a single topological pass because values flow across multiple nodes or involve cyclic dependencies.

### 15.1. Dataflow analysis

Dataflow analysis propagates information across a graph—such as variable liveness, reachability, permission propagation, or abstract state. Each node reads inputs from predecessors and computes outputs for successors.

### 15.2. Fixed point

A fixed point is a state where further applications of transfer functions produce no changes. The engine iterates until all nodes stabilize or a bound is reached.

### 15.3. Monotonicity

Certain algorithms converge predictably when transfer functions are monotonic over a suitable lattice. Analysis semantics must guarantee convergence.

### 15.4. Worklist updates

When a node's input changes, enqueue it into the worklist. If its new output differs from its old output, enqueue successors for recomputation.

### 15.5. Strongly connected regions

Cycles in a dataflow graph can be solved via fixed-point iteration if the algorithm supports it. This differs from build task prerequisites, where cycles are typically errors.

### 15.6. Widening and convergence limits

For infinite domains or unboundedly growing chains, widening or iteration caps may be needed. If convergence fails within budget, report analysis incomplete rather than publishing an assumed final result.

## 16. Fingerprints, cache keys, and cache validity

Caching enables result reuse, but is safe only when keys capture every influencing input.

### 16.1. Content fingerprints

Hash source bytes or normalized content. Using timestamps alone can miss content changes in several situations.

### 16.2. Dependency fingerprints

A result may depend on outputs or public interfaces of dependencies. Include dependency fingerprints in the cache key.

### 16.3. Toolchain fingerprints

Parser version, compiler version, plugin versions, and rule engine version can change semantics. Include them in cache keys.

### 16.4. Configuration fingerprints

Profiles, target platforms, feature flags, compiler options, and schema versions also influence results. Never omit them just because source did not change.

### 16.5. Environment inputs

If analysis reads environment variables or external files, declare or snapshot those inputs. Avoid implicit dependence on the host machine's environment.

### 16.6. Cache namespaces

Cache keys must distinguish projects, tenants, toolchains, and trust domains. Never reuse another workspace's cache without verifying permissions and input identity.

### 16.7. Cache corruption

Verify checksums or content digests on cached artifacts. If corrupt, discard and recompute from trusted inputs.

### 16.8. Cache eviction

Caches can be bounded by size, age, or access frequency. Eviction affects performance but must never compromise correctness.

### 16.9. Cache hits and misses

Metrics should separate cache hits, misses, invalidations, and recomputations. A high hit rate means nothing if results are wrong; include suitable correctness checks.

## 17. Incremental builds and task execution

A build engine uses a dependency graph to decide which tasks must re-run.

### 17.1. Task inputs/outputs

Tasks declare inputs and outputs so the engine knows what determines results. Inputs include files, configuration, tool versions, and required dependencies.

### 17.2. Task fingerprints

A task fingerprint combines input hashes, dependency output hashes, and task implementation version.

### 17.3. Up-to-date checks

If the fingerprint is unchanged and outputs exist, the task can be marked up-to-date. This check is valid only when input/output declarations are complete.

### 17.4. Generated source

If a DSL compiler generates source, editing one module may require regenerating only related files. Downstream compile tasks re-run only when generated outputs change.

### 17.5. ABI-based invalidation

Implementation edits that leave the public ABI intact need not recompile consumers. This requires the compiler to produce accurate ABI fingerprints covering all attributes affecting binary compatibility.

### 17.6. Test selection

Some build systems select tests based on modified sources or dependencies. Ensure source-to-test mappings are trustworthy; otherwise, running the full test suite remains the safe default.

### 17.7. Remote caches

CI runners can pull outputs from a remote cache when task fingerprints match. Caches must verify artifact integrity and isolate across trust domains.

### 17.8. Non-hermetic tasks

Tasks reading arbitrary files, clocks, or the network without declaring inputs undermine incremental builds. Make tasks hermetic or disable caching/incrementality for them.

## 18. Incremental analysis in IDEs and language servers

IDEs demand faster turnaround than release compilers because users continuously edit source.

### 18.1. Document versions

Each document carries an increasing version. Analysis requests and results must tag versions so clients discard late responses from old versions.

### 18.2. Debouncing

While the user types continuously, wait a short interval before running expensive analysis. Debouncing balances latency against CPU utilization.

### 18.3. Cancellation

If a document changes mid-analysis, cancel stale requests where possible. Cancellation does not guarantee immediate termination, so check revisions before publishing results.

### 18.4. Priority

Syntax diagnostics and completions need fast responses; whole-workspace validation can run in the background. Schedulers should prioritize interactive tasks.

### 18.5. Partial results

IDEs may show partial syntax trees or diagnostics while semantic analysis runs. UIs should indicate incomplete status when results are partial.

### 18.6. Workspace indices

Shared symbol indices speed up completion and go-to-definition. Indices must update incrementally when files, modules, or imports change.

### 18.7. Open documents vs. disk state

Editor buffer contents can differ from files on disk. The engine must prioritize the latest in-editor snapshot for interactive analysis and avoid overwriting unsaved changes.

### 18.8. Workspace reloads

Switching branches, changing project configuration, or adding/removing modules can stale large index portions. Language servers must detect this and rebuild affected parts.

## 19. Incremental diagnostics

Diagnostics include errors, warnings, and info messages emitted from source or models.

### 19.1. Tagging diagnostics with revisions

Every diagnostic must carry its document/workspace revision. IDEs must not display errors from stale revisions as if they belong to current source.

### 19.2. Per-document replacement

When re-analyzing a file, replace all diagnostics for that file with the new set. For cross-file diagnostics, track ownership and update rules when dependencies change.

### 19.3. Diagnostic identities

Stable IDs help UIs preserve state and avoid flicker. Identity should rely on rule ID, source span, and relevant semantic context rather than message text alone.

### 19.4. Stale diagnostics

If a file has not been re-analyzed yet while a dependency changed, related diagnostics may be stale. The dependency graph identifies which files need refreshing.

### 19.5. Diagnostic suppression

Suppressions or baselines may depend on source location and rule ID. When nodes move or rule versions change, suppressions must be re-verified.

### 19.6. Partial diagnostics

If the engine cancels analysis midway, never wipe all previous diagnostics and publish only a partial new set without marking incomplete status.

## 20. Concurrency and snapshot consistency

Incremental analysis often serves multiple concurrent requests. Manage revisions and caches to prevent mixed results.

### 20.1. Immutable snapshots

Analyzing immutable snapshots ensures every task sees a consistent version of source and configuration.

### 20.2. Versioned cache entries

Cache entries must store fingerprints or revisions. Never overwrite a newer entry with results from an older, slower request.

### 20.3. Stale result rejection

Before publishing a result, compare its revision to the current revision. If stale, discard it or restrict it to callers explicitly requesting that snapshot.

### 20.4. Cancellation tokens

Propagate cancellation tokens through the parser, semantic analyzer, and task graph. Expensive steps should check the token at safe checkpoints.

### 20.5. Atomic publishing

Publish an analysis snapshot only once all required components finish. Consumers must not read a new symbol table paired with an old type result.

### 20.6. Locking

Locks can protect shared indices or cache mutations, though coarse locks hurt concurrency. Prefer immutable data, versioning, and atomic swaps where practical.

### 20.7. Parallel recomputation

Independent nodes can compute in parallel. The scheduler must respect dependencies and prevent two tasks from mutating the same structure simultaneously.

### 20.8. Memory lifecycle

Retaining many revisions consumes memory. Reference-count snapshots, cap retained revisions, and release results with no remaining consumers.

## 21. Correctness and limits of incremental analysis

Incremental optimizations must prioritize correctness. Fast yet stale results cause build failures, misleading diagnostics, or broken deployments.

### 21.1. Sound invalidation

Whenever a change can alter an output, the engine must invalidate that node. Missing dependencies produce false cache hits.

### 21.2. Precision

Precision measures how well recomputing unaffected parts is avoided. Overly broad invalidation stays correct at the expense of performance.

### 21.3. Full analysis as oracle

Use full analysis as an oracle in tests to compare against incremental results. This uncovers dependency tracking and cache invalidation bugs.

### 21.4. Conservative fallback

If the engine cannot determine dynamic dependencies or metadata is incomplete, fall back to re-analyzing the enclosing module or project. Never guess that a region is unaffected.

### 21.5. Unknown dependencies

Plugins can access inputs outside the graph. When untrackable, mark the task non-incremental or require plugins to declare inputs/outputs.

### 21.6. Nondeterministic analysis

Analyses relying on time, randomness, or external services must snapshot those values or skip caching. Otherwise, identical fingerprints can yield different outputs.

### 21.7. Analyzer semantic versioning

When analysis algorithms change, old cached results may become incompatible. Include the analyzer version in cache keys and snapshot metadata.

### 21.8. Fail-safe behavior

If caches corrupt, graph edges are missing, or snapshots become inconsistent, discard caches and fall back to safe re-analysis.

## 22. Fallback strategies and full rebuilds

Incremental analysis is not always faster. Sometimes full analysis is simpler and quicker.

### 22.1. Global changes

Changing the DSL language version, compiler semantics, global configuration, or plugins can stale nearly every node.

### 22.2. Incomplete dependency graphs

If a plugin omits input or dependency declarations, the engine cannot prove what stays valid. Full analysis or invalidating modules using that plugin is the safe choice.

### 22.3. Massive edits

When affected nodes approach the entire graph, computing the affected set and merging caches can cost more than full analysis.

### 22.4. Cache schema changes

When cache formats or analyzer versions become incompatible, purge related caches and rebuild.

### 22.5. Recovery after failures

After a crash or process interruption, snapshots may be incomplete. The engine must inspect commit markers or transaction state before reusing caches.

### 22.6. User-requested clean builds

Users may request a clean build to verify results without cache reliance. Clean mode should bypass or clear caches within the selected scope.

### 22.7. Threshold policies

The engine can apply a threshold: if the affected set exceeds a percentage or estimated cost, switch to full analysis. Thresholds should rely on real metrics and preserve identical outcomes.

## 23. Performance and measurement

Measure both recomputation time and graph/cache maintenance overhead.

### 23.1. Analysis latency

Measure time from receiving a change until results are usable. For IDEs, p50/p95 latencies are more informative than a simple mean.

### 23.2. Recomputed node count

Count recomputed nodes relative to total nodes. A low ratio indicates high invalidation precision, provided correctness is verified.

### 23.3. Cache hit rate

Track cache hits, misses, stale rejections, and evictions. High hit rates still require confirming fingerprint completeness.

### 23.4. Dependency graph cost

Measure graph construction time, reverse index updates, and affected-set traversal. On large graphs, metadata management can become a bottleneck.

### 23.5. Memory usage

Track ASTs, symbol indices, semantic results, and retained revisions. Keeping too many snapshots can significantly inflate memory.

### 23.6. Cancellation waste

Measure wasted work canceled because the user typed again before analysis finished. Debouncing and prioritization cut wasted compute.

### 23.7. Critical path

In build graphs, measure tasks on the critical path and dependency wait times. Optimizing an off-critical-path task may not reduce total build time.

### 23.8. Benchmark workloads

Test small projects, large projects, single-line edits, interface edits, file additions, global config changes, and dependency updates. Benchmarks must reflect real user editing patterns.

## 24. Testing incremental analysis

Tests must prove both correctness of incremental results and reasonable recomputation scope.

### 24.1. Compare with full analysis

For every fixture, run full analysis on the new revision and compare ASTs, semantic results, and diagnostics against incremental analysis.

### 24.2. Single-file edits

Edit a local expression and verify only related nodes recompute where dependencies permit.

### 24.3. Public interface edits

Modify a public signature and verify dependent consumers are invalidated.

### 24.4. Implementation-only edits

Change an implementation while keeping its interface identical; verify consumers are not re-analyzed if semantics permit.

### 24.5. Add/remove/rename files

Verify symbol indices, imports, unresolved references, and negative dependencies update properly.

### 24.6. Configuration changes

Change compiler flags, DSL versions, profiles, or plugins and verify the expected cache scope is invalidated.

### 24.7. Dynamic dependencies

Use test plugin fixtures reading dynamic files or resources and check whether the engine tracks dependencies or triggers a safe fallback.

### 24.8. Concurrent edits

Produce two consecutive revisions, let the older revision's analysis finish after the newer one, and confirm stale results never overwrite the newer snapshot.

### 24.9. Cancellation

Cancel a task mid-parse or mid-semantic-analysis and verify partial results are never published as complete.

### 24.10. Cache corruption

Corrupt a cache entry and verify the engine discards the entry and recomputes instead of using invalid data.

### 24.11. Property-based tests

Generate randomized bounded source edits and compare incremental results against full analysis to uncover missing invalidations.

### 24.12. Performance regression tests

Track execution time and recomputed node counts on stable fixtures. Do not optimize solely for unrepresentative microbenchmarks.

## 25. API design for an incremental analyzer

The API must clarify revisions, change sets, snapshots, and cancellation.

### 25.1. Analysis requests

Requests can carry workspace ID, document versions, source snapshot, configuration fingerprint, and cancellation token.

### 25.2. Change sets

Change sets describe added, modified, deleted, or renamed files and configuration changes, plus text ranges for editors.

### 25.3. Result metadata

Results should include revision, analyzer version, diagnostics, output references, affected node count, and complete/incomplete status.

### 25.4. Snapshot API

Consumers can request a specific snapshot or the latest snapshot. Never return a partial mix spanning multiple revisions.

### 25.5. Cancellation API

Callers can cancel old requests when new revisions arrive. The engine must honor cancellation and suppress stale publishes.

### 25.6. Full analysis mode

The API can expose a full-analysis mode for clean builds, debugging, or correctness verification.

### 25.7. Observability hooks

Emit events for cache hits, invalidations, recomputations, and analysis completion so IDEs or telemetry can display status.

## 26. Example DSL declaring incremental analysis

A build DSL can declare tasks with inputs, outputs, and dependencies so the engine knows what to recompute.

~~~text
module common {
    source = "modules/common"
    analysis {
        granularity = declaration
        cache = enabled
    }
}

module billing {
    source = "modules/billing"
    depends-on common
    analysis {
        granularity = symbol
        invalidate-on = public-api-change
    }
}

task analyzeBilling {
    input = files("modules/billing/**/*.dsl")
    depends-on analyzeCommon
    output = file("build/analysis/billing.bin")
    incremental = true
}

task analyzeCommon {
    input = files("modules/common/**/*.dsl")
    output = file("build/analysis/common.bin")
    incremental = true
}
~~~

This syntax is purely illustrative. A real DSL must define exact granularity, public API fingerprints, and task relationships to prevent incomplete declarations.

### 26.1. Source revision

When a file in `common` changes, the engine creates a new revision and computes a fingerprint for that file.

### 26.2. Common analysis

The engine parses and analyzes affected declarations in `common`. If the public interface fingerprint stays unchanged, `billing` can continue reusing its previous semantic results.

### 26.3. Public API change

If a public signature changes, consumers depending on that signature enter the affected set. `billing` is re-analyzed via the dependency graph.

### 26.4. Implementation-only change

If only an internal body changes while the public interface holds steady, consumer modules skip re-type-checking, though `common`'s own artifacts may still rebuild.

### 26.5. Full fallback

If the compiler version changes or a plugin provides no dependency metadata, the engine invalidates a wider scope or runs full analysis.

## 27. Example: editing a declaration in a multi-module project

Suppose a project has three modules:

~~~text
module common {
    export type CustomerId = UUID
    export function normalizeId(value: String): CustomerId
}

module orders {
    depends-on common
    export function createOrder(id: CustomerId)
}

module reports {
    depends-on common
    export function customerSummary(id: CustomerId)
}
~~~

### 27.1. Implementation change

The user edits the body of `normalizeId` while keeping its signature identical. Analysis of `common` updates the implementation; `orders` and `reports` can keep their type results if they depend only on the public signature.

### 27.2. Signature change

If `normalizeId` changes its input from `String` to another type, consumers calling the function need re-type-checking. Modules referencing only `CustomerId` may remain unaffected if the alias and contract stay unchanged.

### 27.3. Type alias change

If `CustomerId` changes from `UUID` to `String`, both `orders` and `reports` may be impacted because the type appears in their public APIs.

### 27.4. Adding a declaration

If an overload of `normalizeId` is added, call expressions may change overload resolution or become ambiguous. Call sites within the dependency scope must be re-checked.

### 27.5. Deleting a module

If `common` is deleted or its module path changes, imports in `orders` and `reports` become unresolved. Negative dependencies and module indices must update.

### 27.6. Recomputation scope

The engine uses dependency summaries to distinguish consumers depending on implementation, signatures, or types. This reduces recomputation while preserving alignment with the new source.

## 28. Common mistakes

### 28.1. Comparing timestamps only

Timestamps do not prove unchanged content. Use content fingerprints or reliable revisions.

### 28.2. Ignoring implicit dependencies

Plugins, macros, or generators may read undeclared files. Failing to record inputs causes caches to serve stale results.

### 28.3. Under-invalidation

Omitting consumers of a symbol or scope produces stale results. When uncertain, widen the recomputation scope.

### 28.4. Over-invalidation

Rebuilding the whole project on every edit negates the value of incremental analysis. Use dependency summaries and appropriate granularity.

### 28.5. Using source offsets as node IDs

Inserting a line at the top of a file shifts offsets of all following nodes. Use stable identities or structural matching.

### 28.6. Ignoring negative dependencies

Unresolved references can become valid when new files or symbols appear. Track failed lookup outcomes too.

### 28.7. Mixing revisions

Combining an AST from a new revision with a symbol table from an old revision causes inconsistent results. Use immutable snapshots and revision tagging.

### 28.8. Publishing stale results

Older analyses can complete after newer ones. Check revisions before publishing and drop outdated results.

### 28.9. Caching without compiler options

Identical source with different targets, flags, or plugins can have different semantics. Include all relevant configuration in cache keys.

### 28.10. Skipping comparison against full analysis

An incremental engine can be fast yet wrong in rare dependency cases. Use full analysis as a test oracle.

### 28.11. Caching tasks with side effects

Publishing, deploying, or API calls cannot be cached like pure computations without explicit idempotency semantics.

### 28.12. Keeping too many revisions

Retaining ASTs, indices, and outputs for every revision can exhaust memory. Enforce lifecycle and eviction policies.

### 28.13. Lacking a fallback

When graphs or metadata are untrustworthy, the engine needs a full-analysis or broad-invalidation path. Continuing with uncertain caches is risky.

## 29. Design principles for DSL incremental analysis

A well-designed incremental analyzer balances correctness, dependency granularity, and state maintenance cost.

### 29.1. Define the unit of analysis

Choose suitable granularity such as file, module, declaration, symbol, or expression. Avoid ultra-fine granularity when its overhead outweighs benefits.

### 29.2. Track every influencing input

Sources, imports, configurations, plugins, compiler options, dependency versions, and environment snapshots must enter the dependency model whenever they affect outputs.

### 29.3. Use complete fingerprints

Cache keys must reflect content, dependency results, and toolchain semantics. Missing inputs cause stale results.

### 29.4. Build reverse dependency indices

Locate consumers of changed nodes without scanning the whole graph on every edit.

### 29.5. Enforce public interface boundaries

Separate implementations from public contracts so consumers avoid re-analysis when interfaces stay intact.

### 29.6. Consistent snapshots

Each analysis runs against an explicit revision. Never combine results from multiple revisions into one snapshot.

### 29.7. Cancel and prioritize tasks

In IDEs, cancel outdated requests and prioritize syntax/completion ahead of workspace-wide tasks. Verify revisions before publishing.

### 29.8. Safe fallbacks

On dynamic dependencies, corrupt caches, or incomplete graphs, invalidate broadly or run full analysis.

### 29.9. Measure real performance

Track latency, affected node counts, cache hits, memory, cancellation waste, and critical paths. Optimize using representative workloads.

### 29.10. Validate against full analysis

Use full analysis as a benchmark oracle in tests to guarantee equivalence of incremental results.

### 29.11. Manage cache lifecycles

Include analyzer versions, schema versions, and configurations in cache identities. Release unused revisions and cache entries.

### 29.12. Revision-tagged diagnostics

Every diagnostic and semantic result must carry a revision so IDEs never display stale results as current state.

## 30. Key terminology

| Term | Meaning |
|---|---|
| Incremental Analysis | Re-analyzing only parts affected by changes |
| Full Analysis | Re-analyzing the entire input |
| Incremental Parsing | Updating parse trees/ASTs for changed source regions |
| Incremental Semantic Analysis | Updating affected symbols, types, and semantic results |
| Incremental Compilation | Recompiling only required parts |
| Incremental Build | Re-running only tasks with changed inputs or dependencies |
| Change Detection | Detecting modified files, configurations, or revisions |
| Dependency Tracking | Recording relationships between inputs and analysis results |
| Reverse Dependency Graph | Graph showing which nodes consume another node's output |
| Invalidation | Marking cached results no longer valid |
| Recomputation | Re-evaluating invalidated results |
| AST Diff | Comparing AST structure across revisions |
| Stable Node Identity | Node identity independent of raw source offsets |
| Symbol Table | Table mapping names to declarations and metadata |
| Public Interface Fingerprint | Identifier capturing the contract portion used by consumers |
| Negative Dependency | Dependency on the non-existence of a symbol or resource |
| Fingerprint | Identifier derived from input/output content and metadata |
| Cache Key | Key determining whether cached results may be reused |
| Cache Invalidation | Removing or marking cache entries invalid |
| Worklist | Queue of nodes awaiting processing or recomputation |
| Fixed Point | State unchanged under further applications of analysis |
| Dataflow Analysis | Analysis propagating facts across a graph |
| Snapshot | Consistent data view tied to a revision |
| Stale Result | Result belonging to an older revision or outdated inputs |
| Debounce | Briefly delaying a task to coalesce consecutive edits |
| Cancellation | Aborting work that is no longer needed |
| Critical Path | Task chain determining total build duration |
| Hermetic Task | Task depending solely on declared, controlled inputs |
| Full Analysis Oracle | Complete analysis result used as correctness reference |
| Incremental Analyzer | Component managing dependencies, invalidation, and recomputation |

Incremental analysis keeps DSL toolchains responsive by reusing valid results and recomputing only affected regions. Achieving this requires reliable change detection, thorough dependency tracking, comprehensive fingerprints, accurate invalidation, and consistent snapshots. Combining incremental parsing, symbol resolution, type checking, build scheduling, cache management, and differential testing against full analysis allows DSLs to scale to large projects while preserving correctness and responsive interactivity.
