# Build Caching for DSL Projects

A DSL (*Domain-Specific Language*) project often has many steps producing artifacts from source: reading grammars, generating lexers/parsers, compiling the compiler, analyzing schemas, generating target code, packaging the runtime, and creating deployable artifacts. Many steps are time-consuming, yet their inputs do not change between builds.

A **build cache** stores the results of a completed build step so they can be reused next time when relevant inputs remain identical. Rather than re-running a parser generator or compiler, the build system checks the cache and retrieves previously created outputs.

For example, if the DSL grammar and parser generator version have not changed, the generated parser can be reused. If only user documentation was edited, the pipeline does not need to regenerate the parser or recompile the runtime.

Caching shortens feedback loops, lowers CPU and network load, cuts CI costs, and helps development teams iterate faster. However, caching is useful only when the system accurately identifies inputs and knows when stale results are no longer valid.

## 1. Why Do DSL Projects Need a Build Cache?

A DSL toolchain can encompass many tasks:

- Generating lexers and parsers from grammars.
- Compiling the AST, semantic analyzer, and compiler.
- Generating schema metadata or symbol indexes.
- Compiling runtime libraries.
- Generating code from DSL programs.
- Running packaging, documentation generation, and artifact distribution steps.

Some tasks depend only on a few files. For example, parser generation depends on the grammar and parser generator. Other tasks depend on multiple modules, schemas, and configurations.

When a minor edit causes the build system to rerun the whole pipeline, wait times climb. Caching reuses outputs of tasks whose inputs have not changed.

Key benefits:

1. **Faster builds:** skip work already performed with identical inputs.
2. **Resource-efficient CI:** reduce CPU, memory, disk I/O, and runner time.
3. **Earlier feedback:** developers get verification results faster.
4. **Cross-machine reuse:** remote caches let developers and CI workers share results.
5. **Process stability:** build systems reuse artifacts generated under a defined configuration.
6. **Scalability:** multi-module projects avoid recomputing every output on every commit.

Caching does not make a wrong task right. If outputs from a broken build are cached or a cache key omits an important input, reusing them can spread errors widely.

## 2. Build Cache vs. Dependency Cache vs. Incremental Build

These concepts are often used together yet solve different problems.

| Mechanism | What is stored or skipped | Example |
|---|---|---|
| Dependency cache | Downloaded packages or libraries | JAR, npm package |
| Task/build cache | Outputs of a build task | Generated parser source |
| Compiler cache | Compilation outputs by inputs | Object files or class outputs |
| Incremental build | Re-running only affected parts | Compiling changed modules |
| Workspace cache | Intermediate project data | Symbol index, analysis state |
| Artifact repository | Released or shared artifacts | Runtime package, compiler binary |

A dependency cache avoids re-downloading packages from registries. A build cache avoids re-executing a task. Incremental builds analyze dependency relationships to determine which tasks or data subsets must rerun.

A project can use all three. For example, CI restores dependencies from a dependency cache, runs only affected tasks via incremental builds, and pulls unchanged task outputs from a build cache.

### Caches Do Not Replace Dependency Management

A dependency cache is merely a local or remote copy of declared packages. Lockfiles, version constraints, and checksums still govern which dependencies are used.

Never treat a package's presence in a cache as proof that it belongs in the valid dependency graph of the current build.

## 3. How Does Caching Work?

A build task typically has:

- Inputs: source files, grammars, schemas, dependencies, compiler options.
- Environment: toolchain, permitted environment variables, OS, or architecture.
- Outputs: generated files, binaries, metadata, or reports.
- Behavior: operations applied to inputs.

The build system constructs a cache key from factors affecting the result. When the task needs to run, it computes the key and looks up matching outputs.

General flow:

```mermaid
flowchart TD
    A["Build requests task execution"] --> B["Collect task inputs"]
    B --> C["Compute cache key"]
    C --> D{"Matching entry exists?"}
    D -->|Yes| E["Verify and download outputs"]
    E --> F["Restore outputs"]
    D -->|No| G["Execute task"]
    G --> H["Collect outputs"]
    H --> I["Store cache entry"]
    F --> J["Task complete"]
    I --> J
```

On a cache hit, the build system reuses the results. On a cache miss, the task executes normally and can store results for future runs.

A cache entry typically associates a key with metadata and output files. The cache system may store contents directly or reference content-addressable storage.

## 4. Cache Keys and Correctness

The cache key determines whether an old output can be reused for the current build.

A good key must change whenever any input capable of changing the output changes. Omitting an input lets the system report a cache hit yet return incorrect results.

For DSL parser generation, the key may depend on:

- Grammar contents.
- Parser generator version.
- Parser generation options.
- Template or plugin versions.
- Output encoding and configuration.
- Imported or included grammar files.

For instance, if the grammar stays the same while the parser generator version changes, outputs may differ. Toolchain versions must therefore participate in cache keys.

### Content-Based Keys

A reliable approach hashes input contents rather than relying solely on filenames or timestamps.

Conceptual example:

```text
cacheKey = hash(
    taskImplementationVersion,
    grammarContent,
    parserGeneratorVersion,
    generationOptions
)
```

If file contents do not change, the key stays identical even if files are checked out at different times. If contents change, the key changes.

### Hidden Inputs

A task may read data undeclared in the build graph:

- Environment variables.
- Config files outside the project.
- System properties.
- Current time.
- Network responses.
- Untracked directory contents.
- Tools found on `PATH`.
- Machine locale or timezone.

These are hidden inputs. If they affect outputs without participating in the key, caches can serve wrong results.

The solution is declaring them as task inputs, pinning them, or removing the dependency by making the task deterministic.

## 5. Identifying Task Inputs and Outputs

Build systems can only cache accurately when they know what a task reads and produces.

For a parser generation task:

| Type | Example |
|---|---|
| Input files | Grammar, imported grammars |
| Scalar inputs | Generator version, package name |
| Configuration | Target language, visitor/listener options |
| Toolchain | JDK or runtime version |
| Output files | Lexer, parser, visitor sources |
| Metadata | Generation manifest |

For a DSL compilation task:

| Type | Example |
|---|---|
| Input files | DSL sources, imported modules |
| Schema inputs | Domain schemas and versions |
| Compiler inputs | Compiler binary/version |
| Options | Target, optimization level |
| Environment | Explicitly declared variables |
| Output files | Generated source, source maps, diagnostics report |

Outputs must also be completely declared. If a task writes extra files unknown to the build system, those files may be missed during caching or restoration.

### Outputs Must Be Written in Controlled Areas

A task should write outputs into a dedicated build directory. Avoid writing into source directories or arbitrary paths outside the workspace, because cache restoration needs to know which files belong to the task.

Never let a task's output depend on leftover state in the build directory without clearing or declaring that state. If outputs are produced by appending, clean builds and workspace-reusing builds can yield different results.

## 6. Layer-by-Layer Caching in a DSL Toolchain

Caching can apply across multiple stages.

### Grammar and Parser Generation

Cache generated parsers by grammar, generator version, and generation options. When grammars are unchanged, this task can be skipped.

### Semantic Metadata

Cache symbol indexes, schema metadata, or type information when produced from deterministic inputs. Cache keys must change when imported modules or related schemas change.

### Compilation

Cache compiled outputs by source, dependencies, compiler options, and toolchain. For DSL compilers, generated source and source maps must be treated as linked outputs.

### Runtime Packaging

Cache packages by binaries, resources, dependency locks, and packaging configs. Build timestamps or local machine paths should not cause unnecessary output variance.

### Documentation Generation

Documentation generated from schemas or grammars can also be cached, provided templates, versions, and metadata are included in the key.

## 7. Dependency Graphs and Cache Invalidation

A build graph represents dependencies across tasks. When a task's inputs change, directly or indirectly dependent tasks may need to re-run.

Example:

```mermaid
flowchart TD
    A["DSL grammar"] --> B["Generate parser"]
    B --> C["Compile compiler"]
    D["Semantic source"] --> C
    E["Runtime source"] --> F["Build runtime"]
    C --> G["Compile DSL examples"]
    F --> G
    G --> H["Package application"]
```

If the grammar changes, parser generation must rerun, potentially affecting the compiler and DSL examples. If only runtime source changes, parser generation need not rerun, while the runtime and dependent steps may need updating.

**Cache invalidation** is deciding when a cache entry is no longer valid. Build systems usually achieve this by changing keys when inputs change, or evicting entries by policy.

### Dependency-Based Invalidation

Do not wipe the entire cache whenever one file changes. The build graph lets the system invalidate only affected tasks.

### Toolchain-Based Invalidation

Upgrading a compiler, parser generator, JDK, or plugin can change outputs even if source stays unchanged. Toolchain versions must belong in the key or cache namespace.

### Schema-Based Invalidation

DSLs often depend on external schemas. When schema revisions change, tasks using those schemas must rerun. If schemas are loaded dynamically without recording revisions, cache keys cannot reflect those changes.

## 8. Local Cache vs. Remote Cache

A **local cache** stores results on the current machine. It has low latency and helps when developers repeatedly build the same workspace.

A **remote cache** stores results in a shared service or storage. Multiple machines and CI workers can fetch identical outputs when task inputs yield the same key.

| Criterion | Local cache | Remote cache |
|---|---|---|
| Scope | Single machine or workspace | Multiple machines/CI workers |
| Speed | Typically fast | Depends on network and storage |
| Sharing | Limited | Reusable across teams |
| Governance | Per machine | Requires permissions, retention, monitoring |
| Risks | Corrupted or stale local cache | Cache poisoning, write permissions, artifact leaks |
| Usage | Developer workflows | CI and multi-person teams |

A workflow can check the local cache first, then the remote cache. When no entry matches, the task runs and writes outputs to writable caches.

### Read-Only vs. Read/Write Caches

CI for untrusted pull requests may only read from trusted remote caches or write to isolated namespaces. Only protected pipelines should have write permission to shared release caches.

## 9. Content-Addressable Storage

Some caches use **content-addressable storage (CAS)**: content is identified by a hash of the content itself.

Rather than storing the same file multiple times under different names, the system stores blobs by content hash and lets cache entries reference blobs.

Benefits:

- Deduplication of identical contents.
- Content verification upon download.
- Output sharing across tasks or builds.
- Chunked support for large artifacts.

For example, a manifest might map:

```text
task-key: 8ab...
outputs:
  parser/GeneratedParser.java: sha256: 19f...
  parser/GeneratedLexer.java: sha256: a72...
```

When downloading outputs, clients verify hashes to confirm received bytes match referenced contents.

CAS verifies content integrity, yet by itself does not prove the creator is trustworthy. Publisher identities and write permissions still require control.

## 10. Cache Hit, Cache Miss, and Cache Bypass

Common states:

- **Hit:** a matching entry is found and outputs are restored.
- **Miss:** no entry exists for the current key; the task must run.
- **Invalid entry:** metadata or outputs are invalid; the task must rerun.
- **Bypass:** explicitly skipping the cache per configuration or request.
- **Uncacheable:** the task does not meet conditions for caching.

A cache miss is not an error. It occurs when source, configuration, or toolchain changes, or when an entry was evicted.

A cache hit also does not guarantee build correctness if a task omitted inputs or the cache was written by an untrusted source. Monitor both correctness and efficiency.

### When to Bypass?

You may bypass the cache to:

- Investigate suspected cache-related bugs.
- Verify a clean build.
- Produce artifacts needing independent verification.
- Run tasks depending on un-snapshottable external state.
- Compare outputs between cached and uncached builds.

Bypassing should be a controlled operation, not a permanent workaround for broken cache keys.

## 11. Deterministic Tasks and Reproducible Builds

A deterministic task produces identical outputs when declared inputs match.

For example, generating a parser from identical grammar, generator version, and options should produce identical output. If a task embeds wall-clock timestamps or machine absolute paths, outputs differ despite identical sources.

Common sources of non-determinism:

- Build timestamps.
- Unseeded random numbers.
- Unspecified collection iteration order.
- Locales and timezones.
- Runner absolute paths.
- Undeclared environment variables.
- Changing network responses.
- Files read outside the dependency graph.
- Parallel tasks writing a shared output.

### Making Tasks More Deterministic

- Sort inputs deterministically.
- Fix toolchain and dependency versions.
- Use explicit seeds if randomness is needed.
- Remove unnecessary timestamps or normalize them.
- Avoid reading arbitrary host state.
- Declare every input affecting outputs.
- Write outputs to isolated task directories.
- Never let tasks depend on outputs of undeclared tasks.

Reproducible builds verify that identical sources and toolchains yield equivalent or identical artifacts. Build caches rely on this determinism to reuse outputs safely.

## 12. Tasks That Should Not Be Cached Directly

Not every task suits build caching.

Examples:

- Tasks reading live APIs.
- Tasks sending emails or creating tickets.
- Tasks deploying to environments.
- Tasks generating unfixed random IDs.
- Tasks depending on user state or runtime credentials.
- Tasks reading continuously changing production data.

These tasks have side effects or volatile inputs. Caching them can cause later builds to skip required actions or return stale results.

Split tasks into pure parts and side-effecting parts. For instance, compiling deployment manifests can be cached if inputs are complete; deploying manifests to a cluster is a separate action and should not be treated as an ordinary cacheable output.

## 13. Caching in CI Environments

CI typically runs on fresh or ephemeral runners. A runner's local cache may not persist across jobs, making remote caching especially valuable.

A pipeline might:

1. Check out a commit.
2. Restore the dependency cache.
3. Connect to the remote build cache with appropriate read permissions.
4. Run builds and tests.
5. Download outputs from cache on key hits.
6. Run cache-miss tasks.
7. Save outputs to cache per policy.
8. Upload build or release artifacts.

### Branch-Scoped Caches

Some teams namespace caches by branch or pipeline type. The main branch can serve as a trusted cache source. Pull requests can read from the main branch cache while writing to isolated namespaces.

Define fallback rules between namespaces and prevent untrusted branch caches from overwriting entries used by releases.

### CI Caching Does Not Replace Clean Builds

Periodically run pipelines with empty caches to verify builds recreate everything from declared sources and dependencies. Clean builds also catch stale outputs lingering in workspaces.

## 14. Remote Cache Security and Cache Poisoning

Remote caches are part of the build supply chain. If untrusted actors can write outputs to keys used by trusted builds, they can substitute reused artifacts.

This is the **cache poisoning** risk.

Key mitigations:

- Authenticate clients and enforce read/write permissions.
- Isolate namespaces by branch, project, and trust level.
- Allow only protected pipelines to write release caches.
- Verify blob hashes upon download.
- Sign or verify provenance if required by workflow.
- Keep secrets out of cached outputs.
- Do not cache files containing credentials or sensitive data.
- Restrict access by tenant/project.
- Audit cache writes and deletions.

A properly hashed cache entry can still hold malicious output if the writer was authorized to create that entry. Integrity and authenticity are distinct concerns.

### Pull Requests from Forks

Code from forks can modify build scripts or task implementations. Never grant such pipelines write access to caches shared with release branches. They may read trusted caches, while new outputs should be isolated or unstored.

## 15. Caches and Secrets

Build tasks sometimes need tokens to download private dependencies or access registries. Secrets must never become part of cached outputs or cache metadata.

Principles:

- Pass secrets via CI secure secret mechanisms.
- Do not write secrets into generated files unnecessarily.
- Do not log commands or environments containing secrets.
- Do not cache home directories containing credentials.
- Do not embed tokens in compiler outputs or debug artifacts.
- Restrict permissions of tasks requiring secrets.
- Separate authentication steps from generating cacheable outputs where possible.

If a secret influences outputs, evaluate whether those outputs should ever be shared across a cache. An artifact built with tenant-specific credentials may contain tenant data and should not be shared across tenants.

## 16. Concurrency and Safe Cache Writes

Multiple CI workers may compute the same cache key simultaneously. Systems must handle concurrent writers cleanly.

Approaches:

- Write to temporary objects, then atomically publish manifests.
- Use immutable keys and never overwrite published contents.
- Use compare-and-swap or conditional writes if supported by storage.
- Verify blob completeness before marking an entry ready.
- Permit duplicate computation while ensuring only one valid entry is published.

If a worker crashes mid-upload, the cache must never treat a partial manifest as a valid hit.

### Cache Stampedes

A cache stampede occurs when many workers hit a miss on the same key and simultaneously execute an expensive task. Use locks, leases, or request coalescing to reduce redundant work.

Locks need timeouts and recovery mechanisms if the lock-holding worker crashes. Never let an orphaned lock stall builds indefinitely.

## 17. Eviction, Retention, and Cache Size

Caches grow over time. Without cleanup policies, storage and transfer costs grow uncontrollably.

Common strategies:

- **LRU:** evict least recently used entries.
- **TTL:** expire after a duration.
- **Size quota:** cap storage per project or namespace.
- **Branch retention:** retain main-branch caches longer than temporary branches.
- **Version retention:** retain caches needed for actively supported versions.

Eviction removes only regenerable outputs. It must not delete long-term release artifacts; artifact repositories and build caches have distinct retention policies.

A smaller cache with a high hit rate can outperform a massive cache filled with rarely used entries.

## 18. Monitoring Cache Effectiveness

Measure caching to verify it actually speeds up builds.

Useful metrics:

- Cache hit count and hit rate.
- Cache miss count.
- Number of cached tasks.
- Estimated time saved.
- Output download and extraction time.
- Upload/download payload sizes.
- Invalid cache entries or checksum failures.
- Storage consumption.
- Eviction count.
- Lock wait times.
- Percentage of bypassed or uncacheable tasks.

A high hit rate does not always mean a faster pipeline. If outputs are huge and remote downloads are slow, fetching from cache can take longer than rerunning a small task.

Inspect per-task actual durations and compare total build time against uncached builds.

## 19. Troubleshooting Incorrect Cache Results

Common symptoms:

- Grammar edits still yield an old parser.
- Compiler output does not reflect new source.
- Local builds succeed while CI fails.
- Cache hits on one machine yet misses on another.
- Generated files linger after a task is removed.
- Outputs differ between clean builds and cached builds.
- A pull request branch receives artifacts from the wrong trust boundary.

Investigation workflow:

1. Determine whether the task had a cache hit.
2. Inspect the cache key and all inputs fed into the key.
3. Compare toolchain, configuration, and dependency versions.
4. Check for hidden inputs such as environment variables, schema revisions, or out-of-project files.
5. Run the task with cache bypass to compare outputs.
6. Verify output manifests and checksums.
7. Inspect writer history, namespaces, and remote cache permissions.
8. Fix input/output declarations or task implementations.
9. Mint a new key or invalidate affected entries per policy.
10. Verify the build runs cleanly from a fresh workspace.

Clearing the entire cache reveals whether caching is involved, yet will not fix root causes if keys still omit inputs.

## 20. Caching Example for Parser Generation

Suppose a project has grammars and a parser generation task:

```text
inputs:
  - grammar/Workflow.g4
  - grammar/Expressions.g4
  - parser-generator.version
  - generation-options.yml

outputs:
  - build/generated/parser/
```

Conceptual cache key:

```text
key = hash(
    contents(grammar/Workflow.g4),
    contents(grammar/Expressions.g4),
    parserGeneratorVersion,
    generationOptions
)
```

If only documentation changes, the key stays unchanged and parser generation can be skipped.

If a grammar or generator version changes, the key changes and the parser is regenerated.

If the generator actually reads a template file that was omitted from declarations, the key will not change when the template is edited. That is an omitted input and can lead to stale outputs. Therefore, identify every file a task genuinely reads.

## 21. Caching Example for a DSL Compiler

A task compiling DSL programs may depend on:

```text
inputs:
  - src/**/*.dsl
  - modules/**/*.dsl
  - schemas/**/*.schema
  - compiler-version.txt
  - target-options.yml
  - dependency-lock.yml

outputs:
  - build/generated/
  - build/source-maps/
  - build/diagnostics/
```

The cache key must capture:

- DSL source contents.
- Imported modules.
- Schema versions.
- Compiler version.
- Target backend.
- Optimization options.
- Dependency versions.
- Flags affecting code generation.

If the compiler emits source maps, cache them alongside linked outputs. If diagnostics embed machine absolute paths, normalize paths or include path mappings in keys to prevent non-reproducible outputs.

## 22. Caching and DSL Versioning

When a DSL changes grammar or semantics, cache entries from older compiler versions may no longer be compatible.

Compiler versions, language versions, or cache schema versions can be folded into keys.

Example:

```text
cacheNamespace = "dsl-compiler-v5"
key = hash(cacheNamespace, taskInputs)
```

Namespaces invalidate groups of cache entries on major output format or semantic changes.

However, do not bump cache versions arbitrarily on every commit. If task inputs already reflect changes, keys update automatically. Namespaces are for changes not fully captured by ordinary inputs, such as cache entry serialization formats or task implementation logic.

## 23. Caching in Common Build Systems and Tools

Many build systems support caching at varying levels:

- Gradle supports task output caching and local/remote build caches when tasks are properly declared.
- Bazel uses action caches and content-addressable storage in an action-based build model.
- Maven commonly uses local repositories for dependencies; plugins or external systems can add output caching.
- Compilers like `ccache` or `sccache` reuse native compilation results.
- CI providers typically support caching dependencies or tool directories across jobs.

Terminology and semantics vary across tools. Read your build system's documentation to see which tasks are cacheable, which inputs are fingerprinted, how remote caches authenticate, and how outputs are handled.

### Tasks Must Declare Accurate Contracts

A task should only be cached when outputs are fully determined by inputs the build system can fingerprint. Tasks with side effects or external state dependencies must never be marked cacheable merely to shorten build times.

## 24. Testing Cache Correctness

Cache correctness must be verified by comparing cached and uncached build results across representative scenarios.

Checks to run:

- Identical inputs yield identical outputs.
- Changing each significant input changes the key.
- Changing toolchain versions changes the key.
- Changing schema revisions triggers affected tasks to rerun.
- Unchanged inputs reuse cache hits.
- Clearing the cache does not break builds.
- Cache entries with corrupted checksums are rejected.
- Outputs restore to the exact expected paths and contents.
- Two workers writing the same key do not create partial entries.
- Caches from untrusted namespaces are never used for releases.
- Secrets never appear in cache metadata or shared outputs.

A practical test runs the same build in clean and cached modes and diffs key outputs. This tests cache correctness, not merely speed.

## 25. Common Design Mistakes

**Basing cache keys only on filenames or timestamps.** Contents can change without timestamps reflecting it. Use content fingerprints and all output-affecting inputs.

**Omitting toolchain versions.** Generators or compilers change while caches still hit. Include versions and options in keys.

**Tasks reading undeclared environment variables.** Two machines produce different outputs under the same key. Pin or declare relevant environment variables.

**Tasks writing outputs outside managed directories.** Cache restoration fails to restore completely or leaves stale files. Declare outputs and use isolated workspaces.

**Caching tasks with side effects.** Build hits skip necessary actions. Separate pure artifact generation from deployment or notifications.

**Sharing remote caches without authorization boundaries.** Untrusted pull requests can write outputs consumed by releases. Separate namespaces and writer permissions.

**Treating cache hits as proof of correctness.** Keys missing inputs still hit. Test cache correctness and reproducibility.

**Wiping caches to fix every bug.** Bugs return once builds regenerate old keys. Find missing inputs or non-deterministic tasks.

**No size limits.** Caches grow unboundedly. Enforce quotas, TTLs, and eviction.

**Ignoring hit rates and transfer times.** Caching can slow pipelines if downloading huge outputs exceeds task runtime. Measure cache fetch time versus task execution time.

**Storing secrets or private data.** Remote caches can leak credentials or tenant-specific artifacts. Control contents and access rights.

## 26. Workflow for Implementing Build Caching in a DSL Project

When adding caching to a DSL toolchain, follow this sequence:

1. List build tasks and identify which are pure, deterministic, and cacheable.
2. Map the dependency graph across grammar, parser, compiler, schemas, runtime, and packaging.
3. Declare complete file inputs, scalar inputs, toolchains, and outputs for every task.
4. Eliminate or explicitly declare environment variables, network data, and host state affecting outputs.
5. Design cache keys from input fingerprints and tool versions.
6. Enable local caching to verify behavior on a single workspace.
7. Compare clean builds against cached builds for output equivalence and speed.
8. Add a remote cache if multiple developers or CI workers need sharing.
9. Configure read/write permissions and separate namespaces by project, branch, or trust level.
10. Protect caches with checksums, provenance, and secret policies.
11. Set up quotas, TTLs, eviction, and monitoring.
12. Test concurrency, interrupted uploads, and cache stampedes.
13. Integrate caching into CI with graceful fallback when remote caches are unavailable.
14. Maintain periodic clean-build jobs to catch hidden dependencies.
15. Track hit rates, time saved, and cache errors to tune further.

## 27. Self-Assessment Questions

1. What is a build cache and why can DSL projects benefit from it?
2. Distinguish dependency caches, task caches, and incremental builds.
3. Which types of inputs must a cache key reflect?
4. Why are content-based keys usually more reliable than timestamps?
5. How can hidden inputs cause caches to return wrong results?
6. Why must tasks declare both inputs and outputs?
7. How can grammars, parser generation, semantic metadata, and compilers be cached?
8. How do dependency graphs support cache invalidation?
9. How do local caches and remote caches differ in scope, performance, and risk?
10. How does content-addressable storage use hashes to identify content?
11. Distinguish cache hit, miss, invalid entry, and bypass.
12. Why are deterministic tasks the foundation of cache correctness?
13. Which tasks have side effects and generally should not be cached directly?
14. When can remote cache poisoning occur?
15. Why do pull requests from forks need restricted cache write permissions?
16. How can cache stampedes and concurrency be handled?
17. How do TTL, LRU, and quotas help manage caches?
18. Which metrics should be tracked to evaluate cache effectiveness?
19. When an old parser is still used after modifying a grammar, what should be investigated?
20. Design a cache key for a DSL compile task, covering source, imported modules, schemas, compiler, and target options.

Build caching reuses results of build steps with deterministic inputs, from parser generation to compilation and packaging. When tasks declare accurate inputs/outputs, cache keys capture the full toolchain, tasks are deterministic, and remote caches are secured, DSL projects build faster without sacrificing correctness or reproducibility.
