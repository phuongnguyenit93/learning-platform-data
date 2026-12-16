# Reusing Caches While Preserving Result Correctness

Caching helps CI pipelines reduce dependency download, compilation, and code analysis times by reusing data generated in previous runs. When designed properly, a cache ensures a new commit only processes inputs that actually changed. However, caching can also produce wrong results if the system reuses outputs built from different source code, dependencies, toolchains, or configurations. A fast pipeline using a stale coverage report, mismatched class files, or findings from another analysis will produce an untrustworthy Quality Gate decision.

The core principle is that **caching is strictly a speedup mechanism; correctness must be guaranteed by fully specifying inputs, verifying integrity, and confirming results belong to the right snapshot**. A cache miss must cause the pipeline to follow the normal execution path. A cache hit should only be accepted when the cache key represents every factor capable of affecting the output and the tool supports safe reuse.

## What Is Caching Used For in a Quality Inspection Pipeline?

Caches store data reusable across runs. Depending on the tool, that data may be downloaded files, build outputs, task results, or intermediate analyzer data.

| Cache Type | Data Commonly Stored | Benefits | Risks of Incorrect Reuse |
|---|---|---|---|
| **Dependency/download cache** | Downloaded packages, Maven artifacts, Gradle modules, npm/pnpm stores. | Reduces dependency download time. | Wrong package version used, altered artifacts, or cache poisoning. |
| **Build/task cache** | Class files, generated outputs, bundles, or task outputs. | Avoids re-running tasks with identical inputs. | Stale output if inputs are missing from the cache key or task has undeclared side effects. |
| **Compiler cache** | Compilation results or intermediate artifacts. | Speeds up compilation when source and toolchain are unchanged. | Output incompatible with compiler, flags, or platform used. |
| **Test result cache** | Test task results and outputs. | Avoids re-running tests with deterministic inputs. | Skips tests that needed to rerun due to external dependencies, time, state, or shared data. |
| **Scanner/analyzer cache** | Plugins, rule packages, incremental analysis data, or intermediate files. | Reduces tool overhead and analysis duration. | Findings or metrics fail to reflect current source, rules/profile, or baseline. |
| **Container layer cache** | Layers built from image build instructions. | Avoids reinstalling packages and rebuilding unchanged layers. | Stale layers reused when build commands depend on undeclared inputs or moving image tags. |

Not every cache type has the same requirements. Package caches can often be reused across many commits because package managers still verify the dependency graph and download missing items. Build or test output caches require stricter keys because they can replace work that must reflect the current source.

## Distinguishing Cache from Artifact

Caches and artifacts can both hold files, yet their purposes differ:

- **Cache** is temporary data to reduce repetitive work. It can be deleted, expire, or be regenerated at any time. The pipeline must still run properly when no cache exists.
- **Artifact** is the output of a specific run that needs traceability by commit, run ID, and configuration. Artifacts can be passed to tests, scans, publishing, or deployment.

For example, downloaded libraries in `~/.m2/repository` are a dependency cache. A JAR built from commit `abc123` and used for testing is an artifact of that run. Do not treat an `app.jar` in a shared cache as a release artifact without verifying its provenance, digest, and corresponding commit.

Caches must not be the source of truth for coverage, final test results, Quality Gate status, or release artifacts. Those outputs need their own identifiers and evidence. If a tool supports caching task results, still record whether the task executed or restored output from cache and why that output is valid.

## Cache Keys Determine Correctness

A cache key is the identifier used to decide whether data can be reused. If two runs share the same key yet have different actual inputs, the system may return wrong outputs. This is a cache correctness bug.

A good cache key must include every factor that can alter the stored data. Components commonly worth considering:

- Operating system and CPU architecture if outputs are platform-dependent.
- JDK/compiler/runtime version and vendor when relevant.
- Maven/Gradle, plugin, package manager, or scanner versions.
- Dependency manifests and lockfiles.
- Compiler flags, build arguments, and task configurations.
- Source files, generated sources, schemas, and relevant templates.
- Environment variables, locales, or parameters affecting output.
- Rule version, Quality Profile, analyzer, and include/exclude configuration.
- Test type, shard ID, or test inputs if caching test results.

Not every cache needs all of these fields. Downloaded package caches may only need OS/package manager/lockfile. Compiled output caches also need source, compiler, flags, dependency classpath, and generated inputs. Design keys per data type rather than using one generic key for all caches.

### Cache Keys Should Reflect Input Content

A common pattern is hashing manifests or lockfiles instead of relying solely on branch names. A branch name can stay constant while dependencies change; conversely, multiple branches may share the exact same dependency graph and reuse the package cache.

For instance, a Maven dependency cache can use OS, JDK, and the hash of POM files as its key. A build output cache requires additional inputs such as source, compiler options, and plugins. Overly broad keys can raise hit rates at the cost of reliability; overly narrow keys reduce reuse yet are generally safer for correctness.

Do not use commit SHA as the sole component for every cache. While safe, doing so fragments dependency caches because every commit generates a new key. Conversely, branch name alone is usually too broad for build/test outputs. Choose keys reflecting the exact content to be reused.

## Building Cache Keys by Data Type

### Dependency Cache

For dependency caches, keys generally need to reflect:

- OS/architecture if packages contain native binaries.
- Package manager or build tool version.
- Manifest/lockfile and repository configuration.
- Runtime/toolchain if the resolver picks artifacts by runtime.
- Cache policy schema version.

GitHub Actions example for Maven:

```yaml
steps:
  - name: Cache Maven dependencies
    uses: actions/cache@v4
    with:
      path: ~/.m2/repository
      key: ${{ runner.os }}-jdk17-maven-v1-${{ hashFiles('**/pom.xml') }}
      restore-keys: |
        ${{ runner.os }}-jdk17-maven-v1-
```

This is an illustrative example. In strictly controlled environments, pin actions to verified full commit SHAs rather than just version tags. If a project has parent POMs, Maven settings, profiles, or version-management files outside `pom.xml`, include them in the hash or use appropriate locking/verification.

`restore-keys` can restore the closest dependency cache when the primary key changes. The package manager must still resolve dependencies against the current manifest, fetch missing pieces, and verify artifacts through its normal mechanism. Never use such broad fallback keys to restore class files, test reports, or Quality Gate results.

### Build Cache

A build cache stores task outputs when inputs are fully declared and unchanged. For a compile task, inputs may include sources, compiler, compiler options, classpath, annotation processors, generated sources, and build config.

Gradle supports build caching for tasks marked cacheable with proper input/output modeling. Build caching can be enabled in `gradle.properties`:

```properties
org.gradle.caching=true
```

This setting merely enables the build cache mechanism. It does not automatically make every task safe to cache. Custom tasks must accurately declare inputs/outputs, avoid depending on unmodeled external state, and avoid side effects that must execute on every run.

With Maven, the local repository mainly caches downloaded dependencies. Do not cache the entire `target` directory as a substitute for a clean build unless a mechanism verifies complete inputs/outputs. Maven outputs can depend on plugins, profiles, generated sources, environment, and previous task state.

### Test Result Cache

Caching test results is only safe when test outcomes depend strictly on declared inputs and tests have no side effects that must recur. Tests using shared databases, wall-clock time, unseeded randomness, networks, external services, or ambient state are usually unsuitable for naive result reuse.

Before enabling test caching, answer:

- Are the tests deterministic given the same inputs?
- Do they depend on environment variables, timezone, locale, clock, or randomness?
- Do they call external services, databases, or queues?
- Do they write data or mutate state required in every run?
- Are all fixtures, test resources, dependencies, and configs included in the input key?
- Does policy require tests to execute on every PR or release?

If reproducibility cannot be proven, re-run the tests. You can still cache test dependencies and build outputs while executing the tests. For integration tests or critical security tests, actual execution is usually worth far more than the saved runtime.

### Scanner/Analyzer Cache

Scanners may cache plugins, analyzer packages, intermediate data, or incremental analysis state. Distinguish tool download caches from analysis result caches.

- Plugin download caches can be reused if scanner/plugin versions are pinned and integrity is verified.
- Intermediate data caches should only be used via mechanisms supported by the scanner.
- Findings/metrics must be bound to the exact project, branch, commit, rules/profile, and new-code reference.
- Never use a previous commit's report in place of analyzing the current commit solely because the branch name matches.
- When the scanner or rules/profile change, refresh related caches or follow the tool's invalidation procedure.

If a tool offers incremental analysis, follow official documentation on cache scope and fallback behavior. Never copy internal scanner data directories across versions or projects without understanding their layout and compatibility.

## Fully Specifying Task Inputs and Outputs

Cache correctness depends on accurately declaring inputs and outputs. If an input can influence the result yet is omitted from the key or task metadata, the system can return a false cache hit.

For example, a compile task can depend on:

- Java sources and generated sources.
- JDK/compiler version and `--release`.
- Compiler arguments, annotation processors, and plugins.
- Classpath and dependency graph.
- Resources filtered or copied into outputs.
- Build profiles, feature flags, and environment variables.

If a key hashes only `.java` files while omitting the annotation processor version, a processor change can cause stale generated code outputs to be reused. Omitting resource filtering config can leave resource files unregenerated even when placeholders or encodings changed.

Analysis tasks can depend on source, bytecode, classpath, rule profile, scanner version, and exclusion configuration. Coverage tasks depend on test execution data and class files from the matching build. Identify these relationships before enabling caching.

## Cache Invalidation and Cache Versioning

Caches need expiration and invalidation rules. An old cache is not necessarily wrong, yet you must know when it is no longer compatible.

Common invalidation triggers:

- Dependency manifest or lockfile changes.
- JDK, compiler, build tool, or plugin upgrades.
- Build flags, profiles, or generated-code configuration changes.
- OS/architecture or container image changes.
- Scanner, analyzer, Quality Profile, or rule set changes.
- Output layout or cache format changes.
- Detection of cache corruption or cache poisoning.

### Using Namespace/Version Prefixes

Adding a version prefix to cache keys lets you proactively invalidate caches when schemas or policies change:

```text
linux-jdk17-maven-v1-<dependency-hash>
linux-jdk17-maven-v2-<dependency-hash>
```

When changing how caches are built or validated, bump `v1` to `v2` so stale data is not reused. You do not need to wipe the entire cache if only one group of keys needs replacing; a new namespace lets old entries expire via retention policy.

### Do Not Invalidate by Guesswork

Wiping all caches whenever a pipeline fails wastes time and hides the true root cause. Identify which cache is affected, inspect keys, metadata, and restore/save logs. If a cache miss lets the pipeline run cleanly, that is normal behavior. If a cache hit produces wrong output, fix the key or task inputs instead of clearing the cache once and continuing with missing inputs.

## Fallback Keys: Using Them in the Right Places

Some systems allow restoring a near-matching cache when the exact primary key does not exist. This helps for downloaded files yet is dangerous for outputs treated as verification results.

| Data | Is Broad Fallback Key Appropriate? | Reason |
|---|---|---|
| Package download cache | Potentially, if package manager resolves and re-verifies against current dependencies. | Cache only speeds up downloads; dependency graph is still checked. |
| Compiler/build output | Usually no, unless build system independently verifies complete task inputs. | Outputs may belong to different sources or toolchains. |
| Test result/report | Should not use arbitrary fallbacks. | Risks skipping tests or using results from different data. |
| Coverage report | No. | Coverage must come from tests and class files of the exact snapshot evaluated. |
| Quality Gate/findings | No. | Decisions must be based on current analysis, exact commit, and rules/profile. |
| Scanner plugin download cache | Potentially, if version and integrity are verified. | Immutable tool files can be reused by version/digest. |

If using fallbacks for a package cache, the pipeline must still resolve dependencies normally and fail if packages fail checksum/lockfile verification. Never equate "cache restored" with "dependencies verified."

## Protecting Caches Against Poisoning and Data Leaks

Caches can be written by one workflow and read by another. Without trust-level separation, unreviewed PR code could inject data into a cache consumed later by a privileged job.

Risks to consider:

- **Cache poisoning:** data is altered so a later job uses unintended outputs or executables.
- **Cross-branch contamination:** one branch's cache is reused on another despite differing inputs or trust levels.
- **Cross-repository access:** caches holding internal packages, sources, or metadata are read out of scope.
- **Secret leakage:** caches accidentally retain credentials, config files with tokens, or sensitive outputs.
- **Cache overwrite/race:** concurrent runs write the same key with non-equivalent outputs.
- **Untrusted cache restore:** release/deploy jobs restore caches created by a PR/fork.

### Separate Caches by Trust Level

Never share writable caches between fork PRs and privileged release workflows. Partition by repository, trust level, branch class, or namespace. Understand your CI provider's cache access rules: some platforms enforce branch/PR cache scoping rules that cannot be inferred from key names alone.

Safety rules:

- Untrusted PRs must not write to caches that privileged jobs execute or trust.
- Publish/deploy jobs should not restore caches from unauthorized sources.
- Never store secrets, signing keys, or credentials in caches.
- Restrict cache write permissions and use isolated runners for PR code.
- Check digests or metadata of critical cached data before use.
- Treat cached data as potentially poisoned if the writer is untrusted.

Key prefixes help categorize entries, yet they do not enforce access boundaries by themselves. Combine cache permissions, runner scoping, and platform policies.

### Never Cache Sensitive Data

Avoid caching `.env` files, credentials, tokens, private keys, password-bearing configs, customer data, or database dumps. If a cache holds proprietary packages or protected sources, restrict read access and retention periods. Purge caches immediately if a secret is mistakenly written, and treat the credential as potentially compromised.

## Ensuring Cached Results Belong to the Right Commit

Every verification result affecting a PR must be tied to the exact source SHA and base SHA. Branch names are insufficient because branches can be force-pushed or updated while CI is running.

A run should record:

- Repository/project and PR ID.
- Source/head SHA and target/base SHA.
- Run ID/job ID and trigger.
- Cache key, cache hit/miss, and cache source if provided by the platform.
- Toolchain, scanner, rule/profile, and config.
- Artifact/report name and digest.
- Task status: executed, restored-from-cache, skipped, failed, or cancelled.

Before aggregating the Quality Gate, verify that results come from the same snapshot. If the head SHA changed, mark the old run stale/superseded and do not use it as current status.

### Coverage and Test Reports Must Come from the Current Snapshot

Never restore `coverage.xml`, JaCoCo execution data, or test reports from a broad key and attach them to a new commit. If test result caching is enabled, the build system must prove all test inputs are unchanged and policy permits reuse. Otherwise, run the tests and generate fresh reports.

Coverage must use class files and source mappings from the matching build. If class files come from cache, verify the cache key includes full sources, compiler, flags, and dependencies. If unverifiable, recompile and regenerate reports.

### Findings and Quality Gate Are Not Shared Caches

You can cache scanner downloads or incremental state through official mechanisms. However, findings and gates must be computed or confirmed for the current commit using the active rules/profile and new-code reference. Never reuse a `quality-gate.json` file from an old run to mark a new PR as passing.

If a scanner server tracks snapshots by project/branch, use the scanner's API and integration mechanism to fetch results for the exact task/analysis ID. Do not rely on a dashboard showing the latest status unless it is confirmed to match the PR's commit.

## Controlling Caches Across Ecosystems

### Maven

The Maven local repository typically holds downloaded dependencies. You can cache the repository directory across runs to reduce network load, while controlling:

- POMs, parent POMs, BOMs, settings, and profiles affecting dependency resolution.
- Snapshots and dependencies that can change over time.
- Repository mirrors and package sources.
- Checksum/verification and immutable artifact policies.
- Never treating `target` as a generic output cache without full input/output tracking.

For snapshot dependencies or mutable packages, establish clear update policies. Caching does not replace resolving and verifying dependencies against current configuration.

### Gradle

Gradle provides both a dependency cache and a build cache. The dependency cache reuses downloaded modules; the build cache reuses outputs of cacheable tasks based on declared inputs/outputs.

To keep build caching reliable:

- Declare inputs/outputs accurately on custom tasks.
- Do not mark tasks cacheable if they have unmodeled side effects.
- Verify toolchain, compiler flags, classpath, and generated inputs.
- Use a remote cache with read/write permissions separated by trust level.
- Allow only trusted workflows to populate shared caches if untrusted PRs could influence cached contents.

If a task reads environment variables or external files, declare them as inputs or do not cache that task. Tasks depending on wall-clock time, non-deterministic network responses, or external service state generally cannot be safely cached without modeling those factors.

### Node and Package Managers

With npm, pnpm, or Yarn, prefer caching the package store/cache managed by the package manager rather than blindly caching all of `node_modules`. Lockfiles and package manager versions must be part of the cache key. Native modules can depend on OS, architecture, and Node ABI, so partition caches accordingly.

Do not bypass package lifecycle scripts or package manager integrity checks. A package cache does not make dependencies trustworthy if download sources or lockfiles are uncontrolled.

### Container Builds

Docker/BuildKit can reuse layers when instructions and related inputs remain unchanged. To avoid stale layers:

- Place less frequently changing steps such as dependency installation before source copy steps where appropriate.
- Specify exact input files for `COPY` and build arguments.
- Pin base images by version/digest in reproducible flows.
- Avoid scripts that fetch mutable content without invalidating the layer.
- Separate writable caches between untrusted PRs and release workflows.
- Use proper secret mounts and avoid baking secrets into layers.

Layer caching does not replace verifying the final image. Published images need their own digests, provenance, and promotion process.

## Caching for Scanners and Incremental Analysis

Incremental analysis can cut runtime by processing only changed portions or reusing intermediate data. Yet the scanner must know the exact baseline and prior state matching the project/branch.

When using incremental analysis:

1. Record source SHA, base SHA, and branch.
2. Verify the scanner has the required baseline data and no missing snapshots.
3. Keep Quality Profile/rule versions consistent or record changes.
4. When rules, analyzers, or source scope change, run full analysis if tool guidance requires it.
5. Do not compare incremental and full results without explaining scope differences.
6. When caches are corrupted or incompatible, fall back to full analysis.

A cache miss may lengthen analysis, yet it must not degrade result quality. If a scanner cannot produce reliable results because cache/state failed, the pipeline must report an analysis error instead of using stale results.

## Handling Cache Misses, Cache Errors, and Cache Corruption

Cache misses are normal: data was never saved, expired, or the key changed. The pipeline should proceed by downloading/building/analyzing from authoritative sources.

Cache corruption differs from a cache miss. If a downloaded file fails checksum verification, an archive fails to extract, or outputs are incompatible, discard that cache and regenerate. Never try to continue with corrupted files.

A handling strategy:

1. Identify the cache key and data type.
2. Check restore, save, cache source, and metadata logs.
3. On miss, run the task normally and save a new cache if appropriate.
4. On integrity check failure, evict the entry and re-download/rebuild.
5. On a cache hit producing wrong output, find the missing input in the key or task metadata.
6. Bump the cache schema version when structure or policy changes.
7. Re-run checks on the same commit and compare against cache-disabled results.

Never let a cache failure cause a pipeline to pass if the cache holds required outputs with no fallback path. Conversely, a cache failure that does not affect correctness can be logged as a warning while the task runs cleanly from scratch.

## Measuring Cache Effectiveness

A good cache reduces duration without hurting reliability. Track:

- Cache hit rate by cache type.
- Time saved relative to cache misses.
- Restore/save duration and payload size.
- Rate of cache entries invalidated or expired.
- Count of checksum/integrity validation failures.
- Count of builds/tests re-run due to invalid caches.
- Flaky test and regression rates after enabling caching.
- Overall pipeline duration and critical path.
- Rate of coverage/reports/scanner results bound to the exact SHA.

A high hit rate does not automatically mean a good cache. If keys are too broad, hit rates can be high while outputs are wrong. If keys are too narrow, hit rates are low yet correctness holds. Evaluate hit rate alongside time savings, stability, and result accuracy.

### Comparing Cache Enabled vs. Disabled

When rolling out a new cache, run multiple trials on the same commit and environment:

- First run without cache to measure a cold run.
- Subsequent run with cache to measure a warm run.
- One run after modifying dependencies/toolchain to verify invalidation.
- One run without cache read access or after cache deletion to verify fallback.
- Compare test results, coverage, findings, and Quality Gate across runs.

If outputs differ when inputs are unchanged, investigate non-determinism or cache correctness before scaling out. If outputs match yet duration barely improves, restore/save overhead may outweigh the benefits.

## Safe Cache Rollout Process

1. **Inventory caches:** record data type, producer, consumer, trust level, and retention.
2. **Identify inputs/outputs:** list all files, tools, versions, environment variables, and services that can affect results.
3. **Design keys:** include all influencing inputs; add OS/toolchain/lockfile and schema prefix per cache type.
4. **Choose sharing scope:** decide which caches are shared across branches, repositories, or trust levels; restrict read/write permissions.
5. **Configure fallbacks:** use broad fallbacks only for data that can be re-resolved/re-verified; never blindly fall back for build/test/coverage/gate.
6. **Define invalidation:** specify key-change conditions, namespace bumps, and corruption handling.
7. **Attach metadata:** log run ID, commit SHA, tool versions, cache key, and hit/miss status.
8. **Test correctness:** compare cache-on/off results on the same snapshot and after input changes.
9. **Measure performance:** compare cold/warm runs, restore/save overhead, and critical path.
10. **Expand with control:** roll out per repository or job type, watch for drift, and keep a fast cache kill-switch.

## End-to-End Example: Caching in a Java Pipeline

A Java repository uses Maven, JaCoCo, and a scanner in CI. The pipeline needs to reduce dependency download times while keeping coverage/analysis accurate for PR commits.

The team implements:

1. Cache `~/.m2/repository` keyed by OS, JDK, cache schema version, and hash of relevant POM/lock metadata.
2. Do not use fallback caching for `target/classes`, test reports, or `jacoco.exec`.
3. Run Maven build and tests on the current source SHA; generate fresh class files and coverage execution data.
4. Run the bytecode-dependent analyzer after compilation, with versioned scanner/rule profiles.
5. Bind test reports, coverage reports, and analysis tasks to the same source SHA, base SHA, and run ID.
6. If a new commit arrives on the PR while the pipeline is running, mark the old run stale; never use old reports for the new head.
7. If the dependency cache misses or fails integrity checks, Maven resolves cleanly from configured repositories and continues.
8. If build output caching is enabled via task caching, allow only tasks with complete inputs/outputs and verify output equivalence with cache on vs. off.

If lockfiles/POMs or JDK change, the dependency cache key updates or the resolver re-verifies dependencies. When the scanner or Quality Profile changes, the team invalidates analysis caches per tool guidance and re-runs analysis. Coverage continues to come from tests executed on the current snapshot.

Thus, the pipeline leverages caching where reuse is safe while generating fresh evidence for conditions governing PR quality.

## Checklist for Reusing Caches Without Compromising Results

- [ ] Dependency cache, build cache, test cache, scanner cache, and artifacts are clearly distinguished.
- [ ] Every cache has a clear owner, producer, consumer, and purpose.
- [ ] Cache keys reflect all inputs capable of affecting outputs.
- [ ] Keys include OS/architecture/toolchain when outputs depend on environment.
- [ ] Manifests/lockfiles, plugins, and relevant configs are factored into keys.
- [ ] Schema/version prefixes exist for invalidation when cache layout changes.
- [ ] Broad fallback keys are used only for data that can be re-resolved/re-verified.
- [ ] Coverage reports, test results, or Quality Gates are never restored from non-equivalent keys.
- [ ] Test caching is enabled only for deterministic tasks with complete inputs/outputs and policy approval.
- [ ] Caches contain no secrets, credentials, private keys, or sensitive data.
- [ ] Untrusted PR caches are never used as inputs for privileged publish/deploy jobs.
- [ ] Cache integrity is checked, and cache corruption triggers rebuild/re-download.
- [ ] Artifacts and reports are bound to the exact commit SHA, base SHA, and run ID.
- [ ] Scanner/rule/profile versions are recorded when using incremental analysis.
- [ ] Cache misses always have a clean fallback path; caches are never the source of truth.
- [ ] Cache-on vs. cache-off results have been compared on the same snapshot.
- [ ] Hit rate is monitored alongside time savings, errors, and accuracy.

Effective cache reuse requires balancing speed against correctness. Choose caching by data type, build keys from all influencing inputs, segregate caches by trust level, and establish explicit invalidation rules. Dependency caches can use fallbacks if the package manager re-resolves and verifies them; builds, tests, coverage, and findings must be bound to the exact snapshot and never pulled from an unsubstantiated broad cache. When cache misses execute normally, corrupted caches are discarded, and every Quality Gate result traces back to its commit and configuration, pipelines become faster while staying trustworthy.
