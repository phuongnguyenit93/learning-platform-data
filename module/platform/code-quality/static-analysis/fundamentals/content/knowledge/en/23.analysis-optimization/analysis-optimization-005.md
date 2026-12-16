# Caching and Invalidation Conditions When Sources, Dependencies, or Configurations Change

> **Context:** This lesson belongs to the **Analysis Optimization** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. The module covers static analysis of Java source code and bytecode, from CFG, data flow, and abstract interpretation to detecting bugs and security risks; while building skills in reading warnings, spotting false positives, and integrating analyzers into IDE, build, and CI. This lesson explains how to use **caching and incremental analysis** to reduce scan time while ensuring old results are reused only when all inputs capable of affecting the outcome remain equivalent.

**Core Principle:** Caching is a way to reuse computed results, not a mechanism that automatically guarantees correctness. A cache key omitting dependencies, rules, compiler semantics, or configuration can cause an analyzer to apply **evidence from an old version to a new program**, producing false positives, false negatives, or conclusions no longer applicable to current artifacts.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **build cache**, **analysis cache**, **intermediate cache**, **finding/report cache**, and **server-side issue database**.
2. Model analysis results as a function of sources, dependencies, tools, rules, configuration, models, Java target, and environment.
3. Construct cache keys accounting for the **content** and **semantics** of influential inputs.
4. Identify when changes in sources, dependencies, classpath, JDK, rule packs, custom models, generated code, or build config require invalidation.
5. Explain differences among **file-level invalidation**, **method-summary invalidation**, **module-level invalidation**, and **whole-program invalidation**.
6. Understand why edits in a callee or library can invalidate a caller's results.
7. Distinguish a safe cache miss (reanalyze) from an unsafe cache hit (reuse stale results).
8. Design tests to detect stale caches, race conditions, cache poisoning, and local/CI discrepancies.
9. Integrate caching with Maven, Gradle, IDE, and CI while preserving provenance and full scan status.
10. Evaluate when incremental scans suffice versus when full scans or deep scans are needed.

## 2. Why Cache Static Analysis?

A Java project may contain thousands of classes and dependencies. Interprocedural analysis, call-graph construction, points-to analysis, taint propagation, or symbolic execution can consume substantial time and memory.

If a commit modifies only one small file, reanalyzing the entire program can be wasteful. Caching allows reusing intermediate or final results for unaffected parts.

```text
Commit A:
  UserController.java
  UserService.java
  UserRepository.java
  PaymentService.java
  ReportService.java

Analysis A:
  summaries for 5 modules
  findings for 5 modules

Commit B:
  only ReportService.java changed

Potential reuse:
  UserController/UserService/UserRepository/PaymentService
  only if analysis dependencies and global assumptions remain valid

Recompute:
  ReportService and affected callers/dependents
```

The word “potential” is crucial: knowing a file did not change is insufficient to claim its summary remains valid. It may depend on another method, type hierarchy, annotation, dependency, or rule/config that changed.

### 2.1. What Benefits Does Caching Bring?

- Reduces repeated analysis time;
- Lowers CPU, memory, and CI infrastructure costs;
- Speeds up feedback in the IDE and pull requests;
- Allows preserving interprocedural summaries across runs;
- Avoids recomputing unchanged results in large build graphs;
- Supports incremental analysis on small project edits.

### 2.2. What New Risks Does Caching Introduce?

- Reusing stale findings;
- Missing new findings because cache keys fail to reflect changed dependencies/config;
- Reporting old findings after a bug was fixed;
- Divergent local and CI results due to differing cache namespaces/keys;
- Using cache artifacts from untrusted branches or workspaces;
- Not knowing whether a scan used fresh data or stale cache;
- Difficulty reproducing failures if cache entries are overwritten or expire.

**Proper optimization** must measure both speed and result correctness.

## 3. Analysis Result Model and Cache-Hit Conditions

We can model:

\[
R = F(S, D, T, J, C, M, E)
\]

where:

- `R`: analysis results (summaries, findings, status);
- `S`: sources and generated sources;
- `D`: dependencies, classpath/module path, and build graph;
- `T`: analyzer engine, plugins, and rule packs;
- `J`: Java compiler/toolchain, source level, and target bytecode;
- `C`: build and analyzer configuration;
- `M`: models, annotation contracts, source/sink/sanitizer summaries;
- `E`: environment factors capable of affecting semantics or inputs.

This is a conceptual model. A given analyzer may not depend on every component in every rule; effective cache keys should reflect **precisely the factors on which the cached result actually depends**, neither adding junk indiscriminately nor omitting critical inputs.

A cache hit is safe only when:

> For the reused result unit, all inputs influencing the semantics of that result remain equivalent to the prior computation, per the engine's dependency/invalidation model.

Not every byte of the repository must match. If a documentation file plays no part in building or analyzing, editing it need not invalidate Java bytecode summaries. Yet if an annotation processor reads a config file to generate Java sources, that config file **can be a semantic input**.

### 3.1. Content Hashing Beats Plain Timestamps

A weak caching approach:

```text
cache key = file path + last modified time
```

Risks:

- Content changes while timestamps are preserved or restored;
- Clock skew across machines;
- Copy/checkout modifies metadata;
- Low-resolution timestamps;
- File modified while cache entry is being written.

A stronger approach uses **content hashes**:

```text
fileDigest = SHA-256(file bytes)
```

Yet a single file's content hash is still insufficient for interprocedural method summaries. Dependent summaries, classpath, rules/models, and relevant compile conditions are also needed.

## 4. Types of Caches to Distinguish

| Cache type | Typically stores | What to verify |
| --- | --- | --- |
| **Build cache** | Task compile/package outputs | Are task inputs/outputs complete and deterministic? |
| **Compiler/incremental cache** | Symbols, dependency graph, compile state | Are annotation processors, compiler flags, and classpath tracked? |
| **Analysis intermediate cache** | CFGs, call graphs, points-to, method summaries | Which dependencies invalidate summaries? |
| **Finding cache** | Findings per file/method/rule | Were findings computed from matching source/summary/rule versions? |
| **Report/issue database** | Fingerprints, baselines, triage state | How are old issues matched to new findings? |
| **IDE workspace cache** | Indices, type resolution, incremental diagnostics | Does it use the same project model as build/CI? |
| **Remote/distributed cache** | Outputs shared across runners/workspaces | Cache keys, write permissions, integrity, and trust boundaries? |

Do not conflate these caches. A **build cache hit** does not automatically prove an **analysis cache hit** is valid; a report server holding old issues does not mean the scanner reused old summaries.

### 4.1. Build Cache and Analysis Cache Are Related Yet Have Distinct Responsibilities

If an analyzer runs as a build task and declares complete inputs/outputs, the build system can cache task outputs. Yet an analyzer server may have its own internal cache, or an IDE plugin its own index, so build caches do not control everything.

Determine:

- Is caching managed by Gradle/Maven/plugin/IDE or a server?
- Who computes the cache key?
- Does the cache hold binaries, summaries, findings, or reports?
- Which inputs invalidate the cache?
- Can it be disabled independently for comparison?
- Does it log hit/miss reasons?

## 5. Building Cache Keys: Include Inputs That Can Alter Results

An illustrative key at the analysis-task level:

```text
analysisKey = hash(
  sourceDigests,
  generatedSourceDigests,
  dependencyArtifactDigests,
  classpathAndModulePathOrder,
  javaCompilerAndTarget,
  analyzerEngineVersion,
  rulePackVersion,
  enabledRulesAndParameters,
  customModelsAndAnnotations,
  buildAndAnalyzerConfiguration,
  relevantEnvironmentInputs
)
```

Not every analyzer needs this exact string of fields. It is a dependency checklist, not a mandatory key recipe.

### 5.1. Sources and Generated Sources

Account for:

- Source file bytes;
- Source roots and module mappings;
- Generated Java files;
- Annotation processor versions/options;
- Files/schemas/configs read by generators;
- Compiler-generated classes if the scanner analyzes bytecode.

If a generator changes output even when handwritten sources are unchanged, cached summaries of generated classes may be stale.

### 5.2. Dependencies and Classpath

Consider:

- Artifact content/version;
- Classpath order when class resolution depends on ordering;
- Module path and module descriptors;
- Transitive dependencies;
- Dependency substitutions/constraints;
- Library source/sink/sanitizer models;
- Framework versions and annotation definitions.

An identical name `helper-1.0.jar` does not prove identical bytes. Bind by artifact digest or a sufficiently strong resolved identity.

### 5.3. Tools, Rules, and Configuration

Results can change when:

- Engine version changes;
- Rule packs or query packs are upgraded;
- A rule is enabled/disabled or its parameters change;
- Severities/profiles change (if finding caches embed severity/gate state);
- Custom models are added/edited;
- Suppressions, baselines, or path exclusions change;
- Parser/compiler integration changes.

Some edits require only **regenerating reports/gates**, without rebuilding CFGs. For instance, changing a severity mapping may leave method summaries unchanged while requiring policy results to be recomputed. Layering caches prevents needlessly broad invalidation.

### 5.4. Java Compiler and Target

Factors that can affect results:

- Compiler/JDK vendor and version;
- `--release`, source/target flags;
- Preview features;
- Annotation processing;
- Compiler plugins;
- Debug metadata if finding locations depend on it;
- Post-compile bytecode transformations.

A bytecode scanner may need invalidation whenever classfiles change even if sources did not. A source checker may need invalidation when compiler symbol/type resolution changes.

### 5.5. Environment

Not every environment variable belongs in a cache key. Include only factors capable of changing results:

- OS/architecture if parsers/native components exhibit platform-dependent behavior;
- Locale/timezone if rules process literals/config by environment;
- Feature flags or build profiles;
- Environment variables read by generators/builds/analyzers;
- Plugin repository/model snapshots if they affect inputs;
- External service data when the analyzer actually relies on it.

If an environmental input is uncontrolled, **disable caching for that task**, normalize the environment, or record it in provenance.

## 6. Multi-Level Caching: File, Method, Module, and Whole-Program

### 6.1. File-Level Cache

Parsing/ASTs for an unchanged file can be reused when:

- Content hash is unchanged;
- Parser/Java language level is unchanged;
- Type/symbol environment matches;
- Configuration affecting file rules is unchanged.

Yet a file-level AST hit does not mean final findings are reusable. Findings may depend on call sites or other method implementations.

### 6.2. Method-Summary Cache

A method summary may represent:

- Whether return is nullable or non-null;
- Which parameters affect the return;
- Which fields are read/written;
- Which exceptions may escape;
- Taint propagation/sanitization;
- Side effects on heap/resources;
- Conditions/path constraints.

Summary of method `A` may require invalidation when:

- `A`'s body changes;
- A method called inside `A` changes summary;
- New interface/override targets appear;
- Parameter/return annotation contracts change;
- Relevant library models or rule semantics change.

### 6.3. Module-Level Cache

A module can be cached as a unit if build graphs and analysis boundaries are clear. Yet a service module may depend on API contracts of a repository or generated classes from another module.

If a dependency's public API/summary changes, consumer modules may need reanalysis even if their own sources stayed unchanged.

### 6.4. Whole-Program Cache

Call graphs, points-to sets, global taint paths, and certain invariants can depend on the entire program. A new class implementing an interface can alter dispatch target sets; adding an entry point can make a method newly reachable.

Thus, a small edit in one module can invalidate part or all of global analysis. Exact granularity depends on algorithms and assumptions.

## 7. Dependency Graphs and Invalidation Propagation

A helpful mental model is building a dependency graph:

```mermaid
flowchart TD
    SRC["Source: UserController"] --> SUM1["Summary: UserController"]
    SRC2["Source: UserService"] --> SUM2["Summary: UserService"]
    DEP["Dependency: UserRepository API"] --> SUM2
    SUM2 --> SUM1
    RULE["Rule pack / models"] --> FIND["Findings"]
    SUM1 --> FIND
    CFG["Analysis configuration"] --> FIND
```

If `UserService` changes summary, `UserController` may need reanalysis because it depends on the service's summary. If only report severity changes, summaries can stay while findings/policy are recomputed at the report layer.

### 7.1. Reverse-Dependency Invalidation

If A depends on B, when B changes consider invalidating A:

```text
B changes
  -> invalidate summary(B)
  -> find direct dependents of B
  -> invalidate/recompute summaries that depend on B
  -> propagate until stable or affected boundary reached
```

This is **dependency-aware invalidation**. Not every module needs invalidation if dependency boundaries and summaries are sufficiently accurate.

### 7.2. Public Behavior Changes Can Affect Unchanged Callers

Initial version:

```java
final class NameProvider {
    static String read() {
        return "ready";
    }
}

final class NameConsumer {
    static int length() {
        return NameProvider.read().length();
    }
}
```

Next version edits the implementation:

```java
final class NameProvider {
    static String read() {
        return null;
    }
}
```

`NameConsumer` did not change, yet `NameProvider.read`'s summary changed from “normal return non-null” to “normal return may be null.” If `NameConsumer`'s findings were cached without depending on this summary, a cache hit could miss an NPE.

**This is a classic example of why “caller file unchanged” is insufficient to retain a finding cache.**

### 7.3. Unchanged API Signature with Changed Semantics

Even when the signature stays `String read()`, implementation, annotations, contracts, or underlying libraries can change. Cache keys relying solely on API signatures can be insufficient.

Conversely, if an analyzer uses a verified stable contract without inspecting implementations, caches may depend on the verified contract digest. Follow the engine's actual dependency model; do not drop implementations from keys arbitrarily.

## 8. Which Changes Require Invalidation?

The table below is a general checklist; **exact invalidation scope depends on cache type and analyzer**.

| Change | Caches potentially affected | Scope to evaluate |
| --- | --- | --- |
| Edit method body | AST/CFG/summary/finding | Method and dependent callers |
| Edit caller | Caller's CFG/call graph/findings | Caller, module, and global entry paths |
| Add/remove interface implementation | Call graph/points-to/dispatch | Callers capable of dispatching to interface |
| Change nullness annotation | Type/contract/summary/finding | Method and callers |
| Upgrade dependency JAR | Type resolution, summaries, call graph | Consumers/transitive dependents |
| Change classpath order | Class resolution | Differently resolved classes/methods |
| Change Java target/JDK | Parser/compiler/bytecode | Compiled or analyzed code |
| Upgrade analyzer engine | Parser/CFG/rule semantics/cache schema | Compatibility-dependent; often needs new namespace |
| Change rule pack/queries | Findings and some intermediates | Modified rules; no recompile needed |
| Change source/sink model | Taint summaries/findings | Paths relying on model |
| Change exclusions/scope | Coverage, graphs, findings | Rebuild graphs or recompute scope |
| Change severity/gate threshold | Report/policy | Can keep analysis facts, recompute gate |
| Change suppressions/baseline | Report/triage/gate | Recompute issue visibility/matching |
| Change annotation processor | Generated sources/classes | Re-run generation and dependent analysis |
| Change build profile/env input | Generated outputs/classpath/config | Tasks/modules depending on changed inputs |
| Edit unused README only | Typically no effect on Java analysis | Retain cache if dependency graph proves independence |

### 8.1. Changes Affecting Only the Gate Should Not Force Recomputing Everything

For example, changing the severity threshold from High to Medium. If raw findings and rule evaluations are unchanged, only the policy decision needs recomputing. If the tool embeds severity in finding artifacts, it must regenerate the report portion, without necessarily reanalyzing CFGs/taint.

Layered caching enables optimization:

1. Parse/type facts;
2. CFG/summaries;
3. Rule findings;
4. Fingerprints/baselines;
5. Gate/report.

Each layer has distinct dependencies and invalidation triggers.

## 9. Java Example: Stale Summary Cache Misses a Null Dereference

Suppose an analyzer stores `NameProvider.read`'s summary:

```text
Old summary:
  normalReturn: NonNull

New implementation:
  return null

Correct new summary:
  normalReturn: MaybeNull
```

Caller:

```java
static int displayLength() {
    return NameProvider.read().length();
}
```

If the caller's cache key hashes only the caller file, the analyzer can reuse the stale “safe” result even though the callee changed.

### 9.1. Fixing Cache Dependencies

A better key for the caller's summary/findings incorporates the callee's summary/version:

```text
callerAnalysisKey = hash(
  callerSourceDigest,
  calleeSummaryDigest,
  relevantTypeHierarchyDigest,
  ruleAndModelDigest
)
```

When the callee's summary changes, the caller's key changes, forcing recomputation.

### 9.2. Hashing the Full Implementation Is Not Always Required

If a contract is verified and the analyzer consumes only that contract, caches can depend on the contract digest. Yet if contracts are unverified or implementations are opened during analysis, implementation digests/summaries must participate.

**Optimize strictly according to dependency semantics the analyzer actually enforces.**

## 10. Java Example: Cross-Module Source-to-Sink Change

Before:

```java
final class QueryBuilder {
    static String build(String name) {
        return "SELECT id FROM users WHERE name = ?";
    }
}
```

After:

```java
final class QueryBuilder {
    static String build(String name) {
        return "SELECT id FROM users WHERE name = '" + name + "'";
    }
}
```

Unchanged caller:

```java
static void search(Connection connection, String nameFromRequest)
        throws SQLException {
    String sql = QueryBuilder.build(nameFromRequest);
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

If the old analysis summary stated `QueryBuilder.build`'s return does not depend on `name`, the caller cache can miss the newly introduced taint.

When the builder changes:
- `QueryBuilder.build`'s summary must invalidate;
- Taint findings in dependent callers must recompute;
- The call graph can be kept if signatures/dispatch did not change;
- Reports/gates must recompute if new findings appear.

This shows why **precise invalidation** beats both “always full scan” and “scan only edited files.”

## 11. Caching Call Graphs, Class Hierarchies, and Points-To Analysis

Some results cannot be tied to a single file:

- **Class hierarchy analysis:** subtypes/implementations of an interface;
- **Call graph:** which methods can be invoked from a call site;
- **Points-to:** which objects a reference can point to at a site;
- **Alias relations:** whether two variables can point to the same object;
- **Global data flow:** data traversing multiple methods/modules.

### 11.1. Adding a New Implementation Can Alter the Call Graph

```java
interface DiscountPolicy {
    int discount(int price);
}

final class StandardPolicy implements DiscountPolicy {
    public int discount(int price) {
        return 0;
    }
}

static int apply(DiscountPolicy policy, int price) {
    return policy.discount(price);
}
```

Later a `RemotePolicy` is added via a dependency/plugin:

```java
final class RemotePolicy implements DiscountPolicy {
    public int discount(int price) {
        return price;
    }
}
```

If the runtime classpath/plugin set changes, the implementation set changes. A call-graph cache built on the old hierarchy no longer represents the whole program.

### 11.2. Changing Classpath Order

If two JARs contain the same fully qualified class, resolution order can affect which class is chosen depending on class loader/build context. Cache keys failing to reflect classpath identity/order may reuse type facts from the wrong implementation.

### 11.3. External Calls and Dependency Identity

Consumer modules can rely on external dependency summaries. When a dependency changes yet keys use only an ambiguous version string (e.g., replaced artifacts breaking semantic versioning), caches risk staleness.

Use resolved artifact identities/digests where appropriate and preserve dependency graph provenance.

## 12. Invalidation When Models, Rules, or Suppressions Change

### 12.1. Source/Sink Model Changes

If a new model adds `HttpRequest.getHeader` as a taint source, source code did not change yet the tracked data set changed. Summaries and findings relying on this model must recompute.

### 12.2. Sanitizer Model Changes

If a helper was previously treated as a sanitizer and a new model clarifies it only trims strings, SQL/XSS findings may reappear. Old summary/finding caches must not be reused under the new model.

### 12.3. Rule Semantics Changes

A rule-pack update may fix false positives, add sinks/sources, adjust severities, alter matching conditions, or retire deprecated rules. Depending on the engine, CFGs/summaries may stay reusable, yet **finding caches must bind to rule version/semantics**.

### 12.4. Suppression and Baseline Changes

When a suppression is added, a finding may remain in raw analysis yet be hidden from reports/gates. When removed or expired, reports must recompute so the finding surfaces.

Recomputing all data flow just because a suppression changed is unnecessary—another illustration of **layered caching**.

## 13. Generated Sources, Annotation Processors, and Build Configuration

An annotation processor can generate code from annotations and config files. If generator version/options change:

- Generated source can change;
- Bytecode changes;
- Call graphs or taint propagation can change;
- Line mappings and findings change.

```text
source annotations
  + processor version
  + processor options
  + schema/config files
  -> generated Java
  -> classfiles
  -> static analysis
```

Caches keyed solely on handwritten source hashes can miss changes in generated code.

### 13.1. Build Profiles and Environment Variables

If Maven/Gradle profiles select different implementations or source sets, analysis inputs change as well. The same source revision under two profiles can produce different JARs.

If an analyzer task reads environment variables (e.g., enabling features or selecting configs), include relevant **non-sensitive** values in task inputs/keys. Never put raw secrets in cache keys or logs; replace with safe identifiers/versions or disable caching for sensitive tasks.

### 13.2. Do Not Cache by Skipping Generated Outputs

Some build caches cache source-generation tasks. On a cache hit, verify the generator's declared inputs are complete. A generator reading a schema file without declaring it as an input can return stale outputs after schema edits—a bug originating in the build cache that propagates into analysis caches.

## 14. Maven and Gradle: Build Caches Do Not Guarantee Sound Analysis Caches

### 14.1. Maven

Maven can reuse dependency/plugin artifacts in the local repository; analyzer plugins may also maintain private caches. There is no single universal mechanism ensuring all static analysis plugins behave incrementally in the same way.

Verify:
- Does the plugin have its own analysis cache?
- Do cache keys include sources, classpath, rule configs, and models?
- Does the multi-module reactor invalidate consumers when a dependency module changes?
- Do build profiles alter analysis inputs?
- Does the plugin scan outputs of the right phase or the final JAR?
- Can snapshot dependencies change bytes under the same coordinate?

Reference commands (not executed in this lesson):

```text
mvn -version
mvn clean verify
mvn -pl user-service -am verify
```

These commands support hands-on practice. `-pl` and `-am` select modules and dependencies in Maven, yet do not prove the analyzer scanned all callers or the whole program.

### 14.2. Gradle

Gradle supports incremental task execution and build caching when tasks declare proper inputs/outputs. Distinguish:

- `UP-TO-DATE`: task considered unnecessary to re-execute per input snapshots;
- `FROM-CACHE`: outputs restored from the build cache;
- `SKIPPED`: task skipped by condition;
- Scan task actually executed and generated a fresh report.

If an analyzer task declares only source folders while omitting classpath, tool version, rule config, or generated sources, Gradle can restore outputs that are no longer valid.

Reference commands:

```text
./gradlew check --info
./gradlew clean check
./gradlew build --build-cache
```

Not every task supports build caching; check plugin/task documentation. `clean` typically deletes project outputs, not necessarily remote caches, analyzer server caches, or IDE indices.

### 14.3. Why `clean` Does Not Invalidate Every Cache

Multiple caches may coexist simultaneously:

- Local build outputs;
- Gradle user-home cache;
- Maven local repository;
- Analyzer user cache;
- IDE workspace index;
- Remote build cache;
- Server-side analysis database;
- CI caches restored by key.

When investigating stale results, identify the **specific cache layer**. Deleting one folder blindly does not prove all caches were bypassed; deleting everything can destroy evidence and increase cost.

## 15. Incremental Analysis and Full Analysis

| Mode | Goal | Limitations to disclose |
| --- | --- | --- |
| **Incremental** | Recompute changed parts and dependents | Relies on accurate dependency graphs/invalidation |
| **Full** | Reanalyze entire configured scope | Can still miss modules/models or use wrong artifacts |
| **Deep** | Increase call depth, path budget, context sensitivity, or costly rules | Time-consuming; not necessarily a full scan |

Incremental suits IDE/PRs when dependency graphs are trustworthy. Full scans serve main branches, releases, and control benchmarks. Deep scans can target high-risk paths before release.

| When | Typically suitable mode | Condition |
| --- | --- | --- |
| Typing in IDE | Incremental/local | Explicitly note it is not a full scan |
| Commit/PR | Incremental/affected modules | Preserve cross-module context |
| Periodic main branch | Full project | Complete scope/dependencies |
| Pre-release | Full/deep on final artifacts | Critical modules must complete |
| After JDK/engine/rule/model upgrade | Full or broad invalidation | Cache namespace/version updated |
| After a cache incident | Bypass/clean control run | Identical inputs, record evidence |

## 16. Stale Caches Can Cause Both False Negatives and False Positives

### 16.1. Stale Cache Causing False Negatives

A callee changes from non-null to may-null, yet caller summaries are not invalidated. The new caller can throw an NPE while the stale finding cache still reports safe.

### 16.2. Stale Cache Causing False Positives

A guard was added to the code, yet the old finding still appears because the finding cache did not refresh or the issue database retains historical findings without reconfirming current status.

Distinguish:
- **Stale finding cache:** scanner serves old analysis outputs;
- **Stale issue database:** server retains historical issues even though a fresh scan no longer emits them;
- **Baseline matching:** issues retained as existing per policy.

### 16.3. Overly Broad Cache Keys

If keys hash READMEs, docs, or unrelated files, editing documentation triggers cache misses. This is mainly a performance drag; prolonged misses may tempt teams to disable caching altogether.

### 16.4. Overly Narrow Cache Keys

If keys hash only sources while omitting dependencies, JDK, rules, configs, models, or generated outputs, old results get applied to a new program. This is a far more severe correctness risk than extra cache misses.

## 17. Remote Caches: Speed Comes with Trust Boundaries

CI can restore build/analysis outputs from a remote cache. Examine:

- Who has write access to the cache?
- Can untrusted branches write entries consumed by protected branches?
- Do cache keys include tool/config/dependency identities?
- Is content integrity verified?
- Do cached outputs contain sensitive source snippets, paths, or traces?
- Are retention and read permissions governed?

### 17.1. Cache Poisoning

If an actor can write an entry under a key trusted by a pipeline, the pipeline may accept binaries or summaries that do not match inputs. In an analysis cache, wrong summaries can yield bogus or missed findings.

Mitigations:
- Namespace by trust boundary/branch;
- Separate read/write permissions;
- Verify input/output digests;
- Share caches only among pipelines of equal trust;
- Never consume caches from untrusted forks for releases;
- Support cache bypass and full-scan controls.

### 17.2. Cache Entries Must Be Published Atomically

If two runners write the same key, another runner must never read a half-written entry. Cache implementations should use temporary locations, atomic publish/rename, or completion markers; only complete entries passing integrity checks count as hits.

Useful metadata:

```text
cache key
schema/version
input digests
producer tool version
completion marker
content digest
creation time
```

If validation fails, treat as a cache miss or explicit cache error and recompute; never interpret missing data as “no findings.”

## 18. Determinism and Environment

Identical source can produce different outputs if:
- Toolchain or dependencies differ;
- Classpath/module-path order changes;
- Build profiles/feature flags differ;
- Generated code differs;
- External models/data change;
- Engine nondeterminism or traversal order affects budgets;
- OS/architecture/native parsers differ;
- Timestamps or random IDs leak into artifacts.

Not every environment variable belongs in cache keys. Include only values capable of altering inputs/results; never log or store raw secrets. If a sensitive input cannot be controlled, consider disabling caching for that task.

## 19. Investigation Procedure When Suspecting a Stale Cache

1. Record scan run ID, commit, artifact digests, scanner/rule/model versions, and cache namespace.
2. Identify the cache layer: build, compiler, analyzer, finding, IDE, or server issue database.
3. Capture cache keys or hit/miss reason logs.
4. Compare sources, dependencies, classpath, JDK, configs, models, and generated outputs.
5. Run a cache-bypass control on **identical inputs**.
6. Compare findings and intermediate summaries, not just totals.
7. If incremental and full differ, save evidence and reproduce minimally.
8. Check report import/baseline logic to distinguish stale analysis from an old issue database.
9. Fix cache keys/invalidation or task inputs.
10. Add a regression test forcing invalidation when the relevant dependency changes.

Before wiping caches, preserve metadata, logs, artifact digests, and finding fingerprints. Immediate deletion can destroy root-cause evidence.

## 20. Intentional Invalidation Testing

| Test | Change | Expectation |
| --- | --- | --- |
| Unchanged inputs | Sources/dependencies/tool/rules/config identical | Cache hit, equivalent results |
| Edit method body | Method source changed | Invalidate related AST/CFG/summaries/findings |
| Edit callee summary | Return non-null → maybe-null | Invalidate dependent callers |
| Upgrade dependency JAR | Artifact digest changed | Invalidate dependent types/calls/dataflow |
| Add implementation | Class hierarchy changed | Invalidate relevant dispatch/call graph |
| Change source model | Add HTTP source | Recompute taint facts/findings |
| Change sanitizer model | Helper no longer a sanitizer | Recompute propagation/findings |
| Change severity | Gate threshold changed | Recompute policy/report; CFG may stay |
| Change suppression | Finding visibility changed | Recompute report/gate |
| Change Java target | Classfile/semantics changed | Invalidate dependent compile/analysis |
| Change generator options | Generated code changed | Regenerate and invalidate class summaries |
| Corrupted cache entry | Integrity/schema check fails | Explicit cache miss/failure, no partial output |

### 20.1. Multi-Run Test Suite

```text
Run 1: build A, analyze A, save cache
Run 2: edit only unrelated documentation
       expect reusable cache
Run 3: change callee non-null -> nullable
       expect caller invalidation and new finding
Run 4: change SQL source/sink model
       expect relevant taint findings recomputed
Run 5: corrupt/remove cache entry
       expect safe cache miss/recompute, not clean result
```

This is a test scenario, not output from a specific product.

## 21. IDE Caches and Discrepancies with CI

An IDE may maintain its own AST/index/symbols. Results differ from CI when:
- Branch or working tree differs;
- Dependency sync is incomplete;
- Generated sources have not refreshed;
- Project JDK changed;
- Plugin/rule versions differ from CI;
- Project model import failed;
- Cache invalidation is out of sync.

IDE feedback suits fast code-editing loops. Release gates should rely on CI scans over exact sources/artifacts, tool/rule/config versions, and verified completeness.

When IDE and CI disagree, compare commit, toolchain, classpath, engine/rules, profiles, generated sources, cache state, exclusions, source/bytecode inputs, and full/incremental mode.

## 22. Cache Keys, Security, and Sensitive Data

Never embed raw credentials, tokens, cookies, or secrets in cache keys or logs. Even hashing secrets can create side channels or tie cache artifacts to sensitive data.

If an analyzer genuinely depends on runtime secrets/config:
- Use safe identifiers/versions if sufficient;
- Disable remote caching for sensitive tasks;
- Restrict cache permissions;
- Avoid logging environment values;
- Isolate namespaces by trust boundary;
- Enforce retention limits and redact outputs.

Cached outputs may also contain source snippets or security traces, so read permissions must be governed.

## 23. Maven/Gradle: Distinguishing Task States

In Gradle:

- `UP-TO-DATE`: task considered unnecessary to re-execute per input snapshots;
- `FROM-CACHE`: outputs restored from the build cache;
- `SKIPPED`: task skipped by condition.

`FROM-CACHE` does not prove the scanner executed in the current job. Restored outputs remain valid only if the task declares complete inputs/outputs, keys are accurate, entries are trusted, and integrity/schema checks pass.

In Maven, not every plugin provides incremental analysis. `mvn clean verify` may delete project outputs without clearing local repositories, analyzer caches, server caches, remote caches, or CI restore caches.

When inspecting task caching:
- Is the plugin/task applied and present in the task graph?
- Does the scan task depend on the proper compile/generation tasks?
- Are source sets, dependencies, tool versions, rule configs, and models declared as inputs?
- Does the report output belong to the current run?
- Does the cache key change when dependencies/configs/rules change?

Do not add dummy inputs to force tasks to run without understanding task semantics; fix input declarations on the actual plugin/task.

## 24. Rollout Process for Cache Optimization

### Phase 1 — Measure Baseline

Record full/incremental times, CPU/memory, hits/misses, findings, completeness, skipped modules, and versions.

### Phase 2 — Model Dependencies

Map relationships: source→class, method→callee summary, module→dependency, rule→model, and finding→gate policy.

### Phase 3 — Enable Narrow-Scope Caching

Start with easily verifiable caches like parsing/indexing or task outputs with complete inputs. Compare against cache-bypass runs on identical inputs.

### Phase 4 — Test Invalidation

Vary sources, callees, dependencies, hierarchies, JDK, rules, models, generators, and exclusions; verify invalidation is wide enough without over-invalidating.

### Phase 5 — Trial Remote Caching

Isolate trusted/untrusted namespaces; verify ACLs, integrity, and cache schemas.

### Phase 6 — Monitor CI

Track stale-result incidents, full/incremental deltas, timeouts, unknowns, hit rates, time saved, and FPs/FNs on benchmarks.

### Phase 7 — Define Fallbacks

When cache validation fails, analyzer versions change, or the dependency graph is undetermined, fall back to broad recomputation/invalidation or mark unknown. Never turn a cache error into a clean report.

## 25. Two Concrete Invalidation Decisions

### 25.1. Does a Rule-Pack Change Require Recompiling?

Suppose a new rule pack adds a sink:

```text
Old sinks:
  Statement.executeQuery

New sinks:
  Statement.executeQuery
  CustomSqlExecutor.run
```

If source/bytecode are unchanged:
- AST/CFG/call graph can be kept if engine semantics are compatible;
- Taint facts/findings relying on the sink model must invalidate;
- Reports/gates must regenerate.

If the engine bakes rules/models into summaries, affected intermediate caches also need invalidation. There is no single answer across all analyzers.

### 25.2. Changing Classpath Order

Two JARs contain a class with the same fully qualified name. Changing classpath order can make the resolver pick a different implementation depending on build/runtime models.

If a cache key hashes only a sorted set of dependency coordinates, it may miss resolution order. Track the ordered resolved classpath/module path and the identity of the selected class.

## 26. Suppressions and Baselines Also Have Separate Caches

A finding is suppressed as a proven false positive. After an engine upgrade, the rule improves yet the old suppression remains. If the report cache does not refresh, a new finding might remain hidden.

Required controls:
- Bind suppressions to appropriate rules/locations/fingerprints;
- Require owners, reasons, and review triggers;
- Audit when engine/rule versions change;
- Recompute reports/gates whenever suppressions/baselines change.

Suppressions do not necessarily force rebuilding CFGs/taint graphs—another reason to separate analysis caches from report/policy caches.

## 27. Interpreting Cache Metrics Properly

| Metric | What does it show? | What does it NOT show? |
| --- | --- | --- |
| Cache hit rate | Fraction of entries reused | Whether hit results are correct |
| Cache miss rate | Frequency of recomputation | Whether the analyzer missed bugs |
| Invalidation count | Entries evicted due to changes | Whether the dependency graph is complete |
| Recompute duration | Cost of recalculating | Finding quality |
| Stale entry rejections | Invalid entries rejected | Whether all stale entries were caught |
| Full vs. incremental delta | Difference between two modes | Which side is right without ground truth |
| Remote cache hits | Shared outputs used | Whether the producer is trustworthy without provenance |
| Cache storage size | Storage footprint | Whether cache keys are accurate |

Full/incremental comparisons should keep identical sources, dependencies, engines/rules/models/configs, and artifacts. Compare findings, traces, completeness, skipped/unknown counts, and runtime—not merely total issue counts.

## 28. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Key by path only | Content changes yet still hits | Content digests |
| Key by source only | Dependency/rule/model changes ignored | Hash all semantic inputs |
| Summary by method signature | Body/contract changes reuse old entry | Body + dependency summary digests |
| Untracked generated sources | Stale generated outputs reused | Track generator version/options/schemas |
| Cache from untrusted branch | Cache poisoning | Separate namespaces/ACLs |
| Assuming `clean` clears all caches | Remote/server/IDE caches remain | Identify every cache layer |
| Treating `UP-TO-DATE` as no report needed | Misunderstanding task semantics | Verify output/input snapshots |
| Caching partial reports as complete | Masks timeouts/skipped modules | Cache completeness/status separately |
| Unversioned rules/models | New rules emit no findings | Rule/model-aware keys |
| Not invalidating callers on callee edits | Stale false negatives | Dependency-aware propagation |
| Not refreshing suppressions/baselines | Findings hidden indefinitely | Separate report/policy caches |
| Measuring only hit rate | Fast yet wrong results | Test invalidation and full deltas |

## 29. Practice Exercises

### Exercise 1 — Key Missing Dependencies

An analyzer caches summaries by SHA-256 of `UserController.java`. `UserService.java` changes its return from non-null to maybe-null; the controller is unchanged. Why is the current key insufficient? Which dependency must be added?

### Exercise 2 — Edit Not Affecting Analysis

`README` changes but is not read by build, generator, or analyzer. Must Java method summaries be invalidated? What dependency evidence is required?

### Exercise 3 — Rule-Pack Update

Sources and bytecode are unchanged; a rule pack adds an SQL sink. Which cache layers need invalidation? Must Java be recompiled?

### Exercise 4 — Severity Threshold Change

Rule semantics and findings are unchanged, yet CI shifts the gate from High-only to High+Medium. Must CFGs/taint graphs be rebuilt? What needs recomputation?

### Exercise 5 — Same Dependency Version, Different Binary

An internal repository replaces artifact bytes while keeping coordinates/version. Cache keys use only `group:artifact:version`. What is the risk? What identifier is stronger?

### Exercise 6 — Adding a New Implementation

A new class implements an interface and is loaded by a runtime plugin. Why might the call-graph cache require invalidation even though callers did not change?

### Exercise 7 — Annotation Processor Change

The processor version changes and generates extra validation methods; handwritten source is unchanged. Which caches need review? Why is hashing the source root insufficient?

### Exercise 8 — Stale Finding

A null bug was fixed yet the dashboard still shows the finding. Name three distinct causes involving the finding cache, issue database, and baseline.

### Exercise 9 — Stale Safe Summary

A callee previously always returned non-null and can now return null. The caller's summary cache still reads `NonNull`. What can happen? Describe the required invalidation.

### Exercise 10 — Full and Incremental Differ

With identical artifacts/config, incremental reports 0 findings while full scan reports 1 SQL injection. List at least five investigation steps.

### Exercise 11 — Gradle `FROM-CACHE`

An analysis task displays `FROM-CACHE`. Does that prove the scanner ran in the current job? When is restoring that output still valid?

### Exercise 12 — Clean Yet Old Findings Persist

After `mvn clean verify`, the dashboard still displays a fixed finding. Why does `clean` not prove every cache was cleared? Distinguish finding cache, issue database, and baseline.

### Exercise 13 — Remote Cache Trust

A pull request from an untrusted fork writes a cache entry; a protected branch restores it under a shared key. What risk arises? Propose namespaces/ACLs.

### Exercise 14 — Half-Written Cache Entry

Two runners write the same key concurrently. Runner B reads the entry before Runner A finishes. What safe publishing mechanism should exist?

### Exercise 15 — Classpath Order

Two JARs contain a class with the same name; classpath order changes. Cache keys hash only sorted dependency coordinates. Why can this fail? What resolver information must be recorded?

### Exercise 16 — Environment Variables

An annotation processor reads `FEATURE_MODE` to generate code, yet the task cache does not declare this variable. How can changing it cause stale outputs to be reused? How do you fix tracking without logging secrets?

### Exercise 17 — Sanitizer Model

A helper was previously declared a sanitizer; a new model determines it only calls `trim()`. Why can old taint findings not be reused verbatim?

### Exercise 18 — Incomplete Result

A prior scan timed out after covering 70% of modules; the cache saved the partial report. Next run, the pipeline reuses that report marked complete. What error is this? What metadata must be cached alongside findings?

### Exercise 19 — High Cache Hit Rate

Hit rate reaches 95% and runtime drops by half. Is this enough to prove optimization succeeded? List required correctness checks.

### Exercise 20 — Designing a Caching Strategy

Propose a strategy for a 20-module Java monorepo with shared libraries, annotation processors, cross-module taint, a 5-minute PR budget, and deep release scans. Cover cache layers, invalidation, CI modes, full-scan comparisons, and unknown fallbacks.

## 30. Suggested Answers and Reasoning

- **Exercise 1:** The controller's summary depends on the service's summary/contract. Keys need callee summary digests, API/annotation facts, and classpath; otherwise the caller keeps the stale `NonNull` assumption and misses an NPE.
- **Exercise 2:** Not needed if the dependency graph proves `README` does not participate in build, generation, config, or analysis. If tools read docs for suppressions/specs, include it.
- **Exercise 3:** Invalidate taint facts/findings relying on the sink model and reports/gates. CFGs can stay if engine semantics did not change. Recompiling Java is unnecessary.
- **Exercise 4:** Raw findings can stay; recompute severity mappings, policy decisions, and reports.
- **Exercise 5:** Coordinates fail to distinguish replaced bytes. Use artifact digests/resolved identities and provenance; invalidate consumers depending on the new binary.
- **Exercise 6:** Class hierarchy/dispatch targets changed, so the call graph/points-to sets and affected caller summaries may change.
- **Exercise 7:** Generated sources/classes may change; rerun the generator and invalidate compile outputs, class summaries, call graphs, and findings. Source hashes omit processor versions/options/schemas.
- **Exercise 8:** Unrefreshed finding cache; server issue database keeping historical issues; baseline/fingerprint keeping existing issues. Cross-check fresh raw reports and policy matching.
- **Exercise 9:** Invalidate callee summary, find reverse dependents, invalidate caller summaries/findings to the affected boundary, then recompute reports/gates.
- **Exercise 10:** Check cache keys/entries, dependency graph, tool/rule/model/config, skipped/unknown/timeouts, artifact identities, baselines/fingerprints, scope/exclusions, and logs. Run cache-bypass on identical inputs.
- **Exercise 11:** No. `FROM-CACHE` means outputs were restored. Valid if the task declared complete inputs/outputs, keys are accurate, entries are trusted, and integrity/schemas pass.
- **Exercise 12:** `clean` may delete only project outputs. Analyzer/server/IDE/remote caches, Maven local repo, and CI restore caches persist; issue databases/baselines may retain historical issues. Verify fresh raw scan reports.
- **Exercise 13:** Cache poisoning/cross-trust reuse. Namespace by trust boundary, let protected branches restore only from trusted producers, enforce separate ACLs, and verify integrity.
- **Exercise 14:** Use temp locations, atomic publish/rename, completion markers, and content digests; read only completed entries.
- **Exercise 15:** Sorting coordinates loses actual classpath order. Record ordered resolved classpath/module path and selected class identities.
- **Exercise 16:** The task can reuse generated outputs from the old mode. Declare the variable or a safe digest as a task input without logging secrets.
- **Exercise 17:** Taint semantics changed; the helper is no longer a sanitizer. Invalidate model-dependent summaries, findings, and gates; AST/CFGs can remain if appropriate.
- **Exercise 18:** An incomplete report mislabeled as complete. Cache run status, completeness, module/file counts, skip reasons, timeouts, unknown calls, producer/tool versions, and artifact identities.
- **Exercise 19:** Insufficient. Compare incremental/full on identical inputs, test invalidation, check stale-cache incidents, finding deltas, completeness, and skipped modules. Hit rate is solely a performance metric.
- **Exercise 20:** Use parse/type/build caches and method summaries keyed by dependency digests; run PRs incrementally on affected modules while keeping cross-module summaries and unknowns; run full/deep on final release artifacts and compare against incremental; invalidate on source/dependency/hierarchy/tool/rule/model/JDK/generator/config changes; isolate remote cache trust; recompute/mark unknown when dependencies are unclear.

## 31. Cache Implementation Checklist for Java Static Analysis

### A. Identify Caches and Inputs

- [ ] Know whether the cache belongs to build system, compiler, analyzer, IDE, server, or report store?
- [ ] Know whether it stores AST, CFG, summaries, findings, or gate results?
- [ ] Do sources and generated sources have content digests?
- [ ] Are dependency artifacts, classpath order, and module path identified?
- [ ] Are JDK/compiler/source/target flags declared as proper inputs?
- [ ] Are engine, plugins, rule packs, custom models, and configs versioned?
- [ ] Are environment/build profiles capable of affecting results controlled?
- [ ] Are secrets excluded from keys/logs/cache outputs?

### B. Dependencies and Invalidation

- [ ] Do method summaries depend on callee summaries/contracts?
- [ ] Do API/annotation changes invalidate callers?
- [ ] Do added implementations/subtypes update the call graph?
- [ ] Do dependency JAR and generated-code changes invalidate accurately?
- [ ] Do source/sink/sanitizer model changes invalidate affected findings?
- [ ] Do severity, baseline, or suppression edits recompute reports/gates?
- [ ] Is there a conservative fallback when dependencies are undetermined?
- [ ] Is cross-module invalidation propagation tested?

### C. Cache Correctness and Trust

- [ ] Do cache keys reflect semantic inputs rather than paths/timestamps alone?
- [ ] Do entries carry schema/tool versions and integrity checks?
- [ ] Are only completed entries published/read?
- [ ] Does the remote cache enforce trust boundaries and ACLs?
- [ ] Are untrusted branches prevented from writing entries trusted by protected branches?
- [ ] Do cache misses/corruption lead to recomputation/unknown rather than 0 findings?
- [ ] Is cache provenance saved with scan reports?

### D. CI and Measurement

- [ ] Do incremental/full comparisons use identical artifacts and configurations?
- [ ] Are there tests for source, callee, dependency, rule, model, and JDK changes?
- [ ] Are periodic or pre-release full scans scheduled per risk policy?
- [ ] Are unknowns, skips, timeouts, and cache validation failures tracked?
- [ ] Is cache hit rate measured alongside correctness metrics?
- [ ] Is there a runbook for IDE/local/CI cache discrepancies?
- [ ] Can caching be bypassed for investigation?
- [ ] Is there rollback/namespace migration when changing engine/cache schemas?

## 32. Summary

- **Caching speeds up analysis by reusing results**, yet stays correct only when every input influencing outcomes is modeled and checked.
- **An unchanged file does not guarantee unchanged results**: callers can depend on callees, dependencies, type hierarchies, annotations, models, and configurations.
- **Cache keys must reflect semantics**, not just paths/timestamps or dependency coordinates. Content digests, resolved classpaths, and versioned rules/models typically matter.
- **Invalidation must propagate along the dependency graph**: changing callee summaries, class hierarchies, or source/sink models can invalidate caller and global findings.
- **Layering caches** (AST, type facts, CFG/summaries, findings, report/gate) avoids overly broad invalidation and improper reuse.
- **Build caches, analysis caches, and issue databases differ.** `clean`, `UP-TO-DATE`, or `FROM-CACHE` alone do not explain full scanner status.
- **Stale caches can cause both FPs and FNs**; partial caches must never be labeled complete, and misses/corruption must trigger recomputation or unknown.
- **Remote caches are trust boundaries**: enforce namespaces, permissions, integrity, atomic publishing, and provenance.
- **Incremental scans suit fast feedback when invalidation is trustworthy**; full/deep scans serve main branches, releases, and control checks.
- **Measure success by both performance and correctness**: hit rates, durations, completeness, skips/unknowns, finding deltas, and invalidation tests.

**Key Terms:** build cache, analysis cache, intermediate facts, method summary, content digest, cache key, dependency graph, invalidation, incremental analysis, full scan, deep scan, stale cache, cache poisoning, remote cache, classpath identity, call graph, points-to, taint model, generated source, cache provenance, atomic publish, cache miss, cache hit.

**Further Reading:** Official build-system documentation on task inputs/outputs, incremental compilation, and remote build caches; analyzer documentation on incremental analysis, cache invalidation, model/rule versioning, and incomplete states; Java documentation on compilers, classpath/module path, and class loading. All key schemas, statuses, and pipelines in this lesson are **pedagogical models**, not internal specifications or guarantees of any specific product.
