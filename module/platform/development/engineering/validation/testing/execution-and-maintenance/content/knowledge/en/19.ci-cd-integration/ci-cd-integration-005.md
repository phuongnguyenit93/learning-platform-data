# Distinguishing Dependency Caches from Test Data and Test Results

In CI/CD, the word "cache" is often used for many kinds of data retained across pipeline runs. However, dependency caches, test data caches, and test result caches serve different purposes and carry different lifecycles and risks. Lumping them into one concept or sharing key/invalidation rules can cause a pipeline to load the wrong library, reuse stale data, or skip a test that needed to rerun.

A dependency cache avoids re-downloading versioned packages. A test data cache stores or reuses data to speed up test preparation, yet that data can change by schema, tenant, time, and Run ID. A test result cache reuses outputs from an earlier execution; it is safe only when the system identifies every input affecting the outcome and the tests are suitably deterministic.

This lesson distinguishes cache types in a pipeline, explains how to build cache keys, covers restore/save/invalidation rules, details test data isolation and conditions for reusing test results, and shows how to verify cache hits/misses and catch false greens in CI/CD.

## 1. Why Distinguish Cache Types?

Each cache type stores something different:

| Type | Contents Stored | Objective | Risk if Misused |
|---|---|---|---|
| Dependency cache | Downloaded packages/libraries | Reduce dependency download time | Using wrong-version or untrusted artifacts |
| Build cache | Task-level build outputs by input | Avoid recompiling/repackaging | Stale output if cache key omits an input |
| Test data cache | Fixtures, snapshots, or prepared data | Reduce dataset creation time | Stale data, shared state, or cross-run data leaks |
| Test result cache | Previously executed test/task results | Avoid re-running valid tests | Skipping tests that must run, causing false greens |
| Test report/artifact | Logs, reports, screenshots, traces | Investigation and evidence retention | Confusing archival artifacts with reusable execution results |

Not everything kept between jobs is a cache. Test reports are typically archival artifacts for traceability; they do not prove a test can be skipped on the next run. A database snapshot may serve as an input fixture, but once it holds mutable state from a previous run, it must be treated as lifecycle-managed data rather than an immutable package.

## 2. What Is a Dependency Cache?

A dependency cache stores packages downloaded from a repository or package registry so subsequent runs do not have to re-fetch the same artifacts.

Java project dependencies may include:

- Maven artifacts in the local repository.
- Gradle dependency artifacts and metadata.
- Downloaded plugins.
- Wrapper distributions or toolchain archives if cached by the pipeline.
- Packages from npm, pnpm, Yarn, pip, NuGet, or other ecosystems.

Dependency caches typically hold package files identified by group/artifact/version, checksums, lockfiles, or repository metadata. The pipeline still needs to perform dependency resolution to determine what the project requires. The cache only supplies matching artifacts; it does not replace dependency declarations or lockfiles.

For example, with Maven, the local repository cache holds downloaded libraries. When `pom.xml` and versions remain unchanged, Maven can reuse artifacts from the local repository instead of fetching them again from a remote repository.

With Gradle, the dependency cache stores artifacts and metadata for dependency resolution. The Gradle build cache is a separate mechanism that stores task outputs based on declared inputs. Do not confuse the Gradle dependency cache with the Gradle build cache.

## 3. A Dependency Cache Is Not a Build Output Cache

A dependency cache answers the question: "Are the packages matching the current dependency graph available in the cache?"

A build cache answers the question: "For this task's inputs, has the output already been built and is it still valid?"

For example:

~~~text
Source code + compiler options + dependency classpath
                    |
                    v
                Compile task
                    |
                    v
               Class files
~~~

If the dependency cache hits but the source code changed, the compile task must still run or fetch matching output from the build cache. If the build cache hits, compiled output can be reused when every task input matches.

Do not cache the entire build output directory arbitrarily as a dependency cache. Build outputs typically depend on source, compiler, flags, generated sources, environment, and dependency classpath. The cache key or build tool must track all of those inputs.

## 4. What Is a Test Data Cache?

A test data cache retains pre-built data or structures so tests can start faster. Examples:

- Versioned immutable sample datasets packaged as artifacts.
- Pre-extracted large fixture files.
- Standard database snapshots cloned into isolated per-run databases.
- Pre-populated search index or object storage fixtures.
- Shared synthetic datasets used to initialize a test environment.

Test data can carry business state and evolve over time. A snapshot may hold users, orders, timestamps, sequences, or IDs generated in an earlier run. If multiple tests mutate the same dataset directly, one test can interfere with another.

Distinguish among:

- **Immutable fixture:** versioned source data never modified directly by tests.
- **Per-run working data:** an isolated copy that tests can mutate.
- **Shared reference data:** baseline data read by multiple tests under explicit protection rules.
- **Generated test data:** data created per Run ID or seed.
- **Test result data:** outputs produced by tests, not input fixtures.

A safe approach is to cache an immutable fixture and clone or seed it into a separate namespace for each test run.

## 5. What Is a Test Result Cache?

A test result cache preserves outcomes of a prior execution and allows a build tool or pipeline to skip re-running a test or task if it determines inputs have not changed.

A cached result may include:

- PASS/FAIL status.
- Output files of the test task.
- Test reports.
- Input and tool-version metadata.
- A hash or fingerprint used to verify validity.

This mechanism can save significant time for pure, deterministic tests with fully declared inputs. However, if a test depends on wall-clock time, a shared database, external services, queues, networking, or undeclared external state, a cached result may be reused even when actual conditions changed.

For example, an authorization test may depend on a role policy served by an external service. If the cache key includes only source code, the pipeline could reuse a PASS result from before the policy changed. The test never actually verified the new policy.

## 6. Distinguishing Test Result Caches from Test Report Artifacts

Test report artifacts are stored to inspect what happened. Test result caches are used to decide whether re-execution is required.

| Characteristic | Test Report/Artifact | Test Result Cache |
|---|---|---|
| Purpose | Preserve evidence and aid investigation | Reuse execution results |
| Retained after pipeline finishes | Yes | Possibly |
| Causes tests to be skipped on next run | Not automatically | Potentially |
| Requires input-based key | Needs metadata for traceability | Needs a complete key/fingerprint to ensure validity |
| Used for debugging | Yes | Only if evidence is stored alongside |
| Primary risk | Incomplete capture or exposing sensitive data | Reusing results that are no longer valid |

Never use "an old report exists" as a reason to skip tests. A report describes only one specific run—with a specific commit, environment, data, and timestamp.

## 7. Cache Keys Decide Which Data Gets Reused

A cache key is the identifier used to look up cached contents. If the key omits an input that affects the contents, the cache risks returning stale or wrong data.

A dependency cache key may be based on:

- Lockfile or dependency manifest.
- Build tool and plugin versions.
- JDK/runtime or package manager version when it affects resolution.
- Operating system/architecture if artifacts are platform-dependent.
- Repository configuration or profiles if they alter artifact resolution.
- Hashes of dependency configuration files.

A build cache key typically needs to reflect:

- Source inputs.
- Compiler/build tool version.
- Compile options.
- Dependency classpath.
- Generated source inputs.
- Environment inputs declared by the task.
- Task implementation/version.

A test data cache key may require:

- Dataset version.
- Schema/migration version.
- Generator version.
- Seed.
- Locale/timezone if they affect data.
- Tenant or namespace policy.
- Data format and compression version.

A test result cache key requires every input affecting the outcome, including test code, application code, fixtures, config, runtime, test framework, relevant dependencies, environment fingerprint, and any resource capable of altering assertions. If external inputs cannot be described or controlled, do not cache that test's results.

## 8. Dependency Cache Key Examples

Conceptual example for a Java Maven pipeline:

~~~text
dependency-cache-key =
  OS
  + JDK major version
  + hash(pom.xml)
  + hash(maven-wrapper.properties)
~~~

Conceptual example for Gradle:

~~~text
dependency-cache-key =
  OS
  + JDK version
  + hash(gradle-wrapper.properties)
  + hash(settings.gradle / settings.gradle.kts)
  + hash(build.gradle files)
  + hash(gradle/libs.versions.toml)
~~~

These illustrate key components rather than mandatory configuration expressions. Real projects may need to include lockfiles, init scripts, or repository configuration files.

When using restore-key prefixes, use fallback only to restore dependency artifacts that the package manager can verify and re-resolve. Never use loose fallbacks to reuse test results or mutable data. When an exact key misses, the package manager can resolve the updated dependency graph and download missing artifacts.

## 9. Hashing Lockfiles and Dependency Manifests

A lockfile records resolved dependency versions, typically with integrity/checksum metadata. Keying caches on lockfiles ensures invalidation whenever the dependency graph changes.

Examples of commonly tracked files:

| Ecosystem | Typical Files |
|---|---|
| Maven | `pom.xml` and related dependency management files |
| Gradle | `build.gradle(.kts)`, `settings.gradle(.kts)`, `gradle.lockfile`, version catalogs |
| npm | `package-lock.json` |
| pnpm | `pnpm-lock.yaml` |
| Yarn | `yarn.lock` |
| Python | requirements lock/`poetry.lock`/`uv.lock` depending on tool |
| .NET | `packages.lock.json` or relevant project files |

Do not hash only root files if a monorepo contains multiple projects with separate lockfiles. Determine the dependency scope for each job. If a lockfile changes without updating the cache key, the pipeline can restore mismatched caches and behave unpredictably.

## 10. Restore Keys and Cache Fallback

Some CI systems look up caches in order:

1. Exact key.
2. Closest prefix/restore key.
3. Cache miss and create a new cache.

Fallback can be helpful for dependency caches because package managers can validate and fetch missing artifacts. However, fallback must not be used for every cache type.

For example:

- Dependency cache: fallback is acceptable if the package manager verifies versions/checksums and re-resolves.
- Build cache: use only according to build tool semantics, input fingerprints, and cache trust.
- Immutable fixture cache: use only when dataset version and content hash are verified.
- Mutable test data: never use fallback to pull state from an older run.
- Test result cache: never use prefix fallback; require an exact fingerprint or let the build tool verify every input.

A cache miss is normal when inputs change or caches expire. Do not force stale caches to restore at all costs.

## 11. Dependency Caching in Maven and Gradle

With Maven, the local repository typically resides in `.m2/repository`. Pipelines can persist this directory across runs. However, Maven still resolves dependencies and may need to check snapshots or metadata according to policy.

In particular, `SNAPSHOT` dependencies, version ranges, or dynamic versions can point to changing artifacts/metadata even when `pom.xml` stays unchanged. For these dependencies, a cache key based solely on manifests does not guarantee identical contents across runs. Prefer immutable versions and dependency locking where supported; if dynamic versions are unavoidable, define update/check intervals, repository metadata policies, and checksum verification. Never rely on an old dependency cache to claim you fetched the latest version.

With Gradle, the dependency cache resides in the Gradle user home; the build cache is a separate mechanism enabled locally or remotely. Avoid indiscriminately caching the entire Gradle user home if it contains locks, daemon state, logs, or unshareable data.

Principles:

- Use wrappers and pin build tool versions.
- Commit lockfiles/version catalogs where applicable.
- Cache appropriate artifact/metadata directories.
- Never include repository credentials in cache keys or payloads.
- Do not share writable caches across different trust boundaries.
- Allow the package manager to verify checksums/integrity.
- When suspecting cache corruption, re-resolve from a clean cache to compare.

Dependency caching speeds up downloads; builds must still verify the dependency graph and execute required tasks.

## 12. Caching npm and Other Package Managers

With npm, the cache typically holds package tarballs and metadata; `npm ci` relies on `package-lock.json` to install exact locked dependencies. Package caching does not replace `node_modules` by default. Use the caching mechanism recommended by your CI provider or package manager.

With pnpm, the store uses content-addressable packages; identical package contents are shared efficiently. With Yarn, package caching depends on Yarn version and configuration.

With Python, caching wheels/downloads speeds up installation, though native extensions can depend on Python version, ABI, platform, and compiler. Cache keys must capture these dimensions if cached artifacts include built binaries.

Never share caches across incompatible runtime versions or architectures just because package names/versions match.

## 13. Test Data Must Be Versioned and Isolated

Test data evolves with schemas and business rules. A cached dataset needs explicit metadata:

~~~yaml
test_dataset:
  dataset_id: orders-regression
  dataset_version: v7
  schema_version: migration-2026-12
  generator_version: 3.4.1
  seed: 4815162342
  content_hash: sha256:example
  created_at: "2026-12-11T04:00:00Z"
~~~

This is an illustrative manifest. Real datasets require verified content hashes and versions. Never store personal data, tokens, or secrets inside fixtures or caches.

If tests modify a dataset, clone the dataset into a dedicated database/schema/tenant. Never write directly to the source cache. Afterward, clean up namespaces by Run ID or destroy ephemeral databases.

Dataset caches must invalidate when schema migrations, generators, seeds, data contracts, or business rules change. An outdated dataset may still load cleanly yet no longer represent valid data for the current version.

## 14. Database Snapshots and Mutable Data Caches

Database snapshots speed up test initialization, but examine:

- Which schema version created the snapshot?
- Have migrations been added since the snapshot was created?
- Does the snapshot have valid sequence/identity states?
- Does it contain tenant data or secrets?
- Does it hold leftover job, queue, or lock states?
- Can multiple tests modify the snapshot concurrently?
- Is it cloned separately before writing?
- How are cleanup and retention managed?

The safe pattern is to keep snapshots immutable, clone them into a dedicated database/schema per run, and apply appropriate migrations/seeds. Never let tests write directly to a shared snapshot cache.

With ephemeral databases, spin up a fresh instance/container from an image and a versioned seed artifact. If caching volumes, ensure state is reset so transactions, sequences, or records never leak from one run to the next.

## 15. Test Result Caches Are Safe Only When Tests Are Suitably Deterministic

To reuse test results, the system must know that the exact same input set yields the exact same result per contract.

Better-suited tests:

- Pure unit tests independent of real wall-clock time.
- Logic tests using immutable fixtures.
- Tests with seeded randomness that log the seed.
- Tests making no network or external service calls.
- Tests without shared database state.
- Tests whose outputs are normalized and fully declared.

Tests typically unsuitable for result caching:

- Integration tests depending on shared databases.
- E2E tests depending on live running environments.
- Tests checking service availability or health.
- Tests depending on real clocks, schedulers, or timeouts.
- Tests depending on queues, webhooks, or external APIs.
- Concurrency/load/performance tests.
- Tests verifying a newly deployed build.
- Tests checking permissions or policies changeable outside source code.

If the objective is to verify that the system works right now, execute the tests for real. Reusing old results does not prove current state.

## 16. Why Result Caching Can Produce False Greens

Suppose a test verifies migrations and queries:

1. Commit A runs the test and passes.
2. The test result is cached under a key based only on the task name.
3. Commit B modifies a migration, but the cache key does not change.
4. The pipeline restores Commit A's PASS and skips running the test.
5. The pipeline reports green even though the new migration was never tested.

Other sources of false greens:

- Test code changes, but the key omits test sources.
- Fixtures change, but the key omits fixtures.
- Environment variables or feature flags change without being fingerprinted.
- Database schemas change outside the repository.
- Dependencies or runtimes change.
- External service state changes.
- Tests depend on wall-clock time or unseeded randomness.
- Tests are skipped, yet reports fail to distinguish cached results from executed results.

A valid cached result must prove every input fingerprint matches. If you cannot prove it, rerun the tests.

## 17. Build Tool Caching and Test Tasks

Some build tools support caching test task outputs. When enabling it, understand task input/output annotations and build cache semantics.

For example, Gradle can cache task outputs when a task is marked cacheable and inputs/outputs are accurately declared. Yet a test task might interact with an external service or shared state not represented in task inputs. In that case, a cache hit can skip tests even though the environment changed.

Principles:

- Enable test task caching only when inputs are complete and outputs are safe to reuse.
- Never cache integration/E2E tasks with un-fingerprinted external state.
- Declare test sources, runtime, fixtures, and configuration as inputs.
- Consider disabling caching for tasks verifying live environment state.
- Inspect build scans/logs to distinguish `executed`, `up-to-date`, and `FROM-CACHE`.
- Never treat a task skipped via cache as a fresh test execution.

Illustrative Gradle configuration example:

~~~kotlin
tasks.test {
    // Cache only if the task is truly hermetic
    // and all inputs affecting outcomes are declared.
    outputs.cacheIf { providers.gradleProperty("cacheUnitTestResults").isPresent }
}
~~~

This merely illustrates an opt-in mechanism; inspect your actual Gradle version APIs and task inputs/outputs before adopting. Never enable test result caching globally just to cut CI time.

## 18. Cache Keys and Invalidation for Test Results

Test result caches require stricter keys than dependency caches. A conceptual key may include:

~~~text
test-result-key =
  commit/source fingerprint
  + test source fingerprint
  + dependency lock fingerprint
  + runtime/toolchain version
  + test config and flags
  + immutable fixture version/hash
  + relevant environment fingerprint
~~~

If tests involve database schemas or migrations, include the schema fingerprint. If tests depend on locale/timezone, include those values. If tests use a seed, include the seed and generator version.

However, even a complete key cannot solve an external dependency that changes continuously without a reliable fingerprint. For those tests, re-execute or use an explicitly versioned environment snapshot.

Invalidation must occur whenever any relevant input changes. Never use a short TTL as a substitute for an accurate key; a TTL limits cache age, not result validity.

## 19. Cache Trust Boundaries and Cache Poisoning Risks

Caches shared across branches, pull requests, or contributors introduce security risks.

An untrusted job could write contents into a cache restored by a trusted release job. If the pipeline caches executable artifacts, scripts, compiler outputs, or unverified packages, cache poisoning can compromise builds.

Principles:

- Partition caches by trust level, repository, and branch policy.
- Never allow untrusted pull requests to write into caches consumed by releases.
- Never store credentials or secrets inside caches.
- Verify checksums/signatures where supported by the ecosystem.
- Use clearly scoped cache keys.
- Never restore executable build outputs from untrusted sources.
- Audit remote cache read/write permissions.
- Maintain a purge mechanism when corruption or poisoning is suspected.

Dependency caches can also hold executable packages. Cache packages only from trusted registries and control sources/verification.

## 20. Cached Artifacts Can Be Platform-Dependent

Some caches are shareable across runners; others must be separated by OS, architecture, or runtime.

For example:

- Java bytecode is generally more portable than native binaries, though build outputs can still depend on toolchain.
- Python wheels can depend on ABI, Python version, OS, and architecture.
- Node native addons depend on platform and ABI.
- Browser binaries/drivers depend on OS and version.
- JSON/CSV test data may be portable, whereas database snapshots typically depend on engine/version.
- File paths and line endings can differ between Windows and Linux.

Do not share one key across all runners if the cached artifact is non-portable. Cache keys must include OS/architecture/runtime whenever those are inputs to the artifact.

## 21. Distinguishing Cache Hits, Restores, and Task Skips

A pipeline can record distinct states:

- Cache hit: content found by key and restored.
- Cache miss: no matching cache found.
- Cache restore fallback: restored from a close prefix key.
- Task up-to-date: build tool determined existing output already matches current inputs.
- Task FROM-CACHE: output restored from build cache.
- Test executed: test actually ran.
- Test skipped: test did not run due to conditions or configuration.
- Test result reused: prior result reused via result cache.

Report these states separately. A dependency "cache hit" does not mean tests were skipped. "Task FROM-CACHE" also does not mean tests just ran. A dashboard showing only PASS counts without distinguishing executed vs. reused tests can mislead the team about pipeline coverage.

## 22. Observing Cache Effectiveness and Reliability

Useful metrics:

- Dependency cache hit rate.
- Bytes downloaded from remote registries.
- Dependency resolution duration.
- Build cache hit rate and `FROM-CACHE` task counts.
- Test data preparation duration.
- Dataset clone/seed duration.
- Executed, skipped, and reused test counts.
- Test result cache hit rate.
- Cache restore/save failure counts.
- Cache corruption or checksum mismatch counts.
- Invalidation rate after dependency/schema changes.
- Number of false greens detected.

Do not optimize solely for hit rate. A high hit rate from an unsafe test result cache cuts runtime at the cost of reliability. The goal is to save time while preserving all required verification.

## 23. Investigating When a Cache Causes Failures

When suspecting a cache caused incorrect test results:

1. Record the pipeline run ID, commit, branch, and runner.
2. Identify the exact cache type restored.
3. Record the cache key, restore key, and cache scope.
4. Check lockfiles, dataset/schema versions, and test source fingerprints.
5. Rerun with a clean cache or caching disabled.
6. Compare dependency resolution and test outputs.
7. Check whether any tests were marked skipped or `FROM-CACHE`.
8. Check write permissions on the cache from other branches/jobs.
9. Perform a controlled cache purge if contents are corrupted or untrusted.
10. Fix the key/invalidation logic and add a regression check.

Merely clearing the cache can make the symptom vanish temporarily. Determine why the stale cache was considered valid and add missing inputs to the key or change what is cached.

## 24. Example Cache Classification in a Pipeline

A pipeline can be organized as follows:

~~~text
Checkout source
      |
      v
Restore dependency cache
      |
      v
Resolve/install dependencies
      |
      v
Compile and package
      |
      v
Restore immutable test fixture
      |
      v
Create isolated test dataset for Run ID
      |
      v
Execute unit tests
      |
      v
Execute integration / E2E tests
      |
      v
Publish reports and evidence
      |
      v
Cleanup per-run data
~~~

Rules:

- Dependency cache uses lockfile/toolchain keys.
- Build cache uses task input/output fingerprints.
- Fixture cache uses dataset versions and content hashes.
- Working test data is provisioned separately per Run ID.
- Test result caching applies only to verified deterministic, hermetic tasks.
- Integration/E2E tests verifying the live environment must execute.
- Reports are published as artifacts for traceability, not as substitutes for test execution.
- Cleanup deletes Run ID data, never the shared source fixture.

## 25. Example Cache Manifest in CI

A manifest can explicitly record which caches were used:

~~~yaml
ci_run:
  run_id: RUN-2026-042
  commit: 4a81d9c
  runner: linux-x64
  runtime: JDK-21

caches:
  dependencies:
    key: linux-jdk21-pom-7a91
    result: HIT
    source: trusted-main-cache

  build:
    key: compile-input-9b20
    result: MISS
    action: EXECUTED

  test_data:
    dataset: orders-regression-v7
    content_hash: sha256:example
    action: CLONED_PER_RUN

  test_results:
    unit:
      result: EXECUTED
      cacheable: false
    integration:
      result: EXECUTED
      cacheable: false

evidence:
  report: junit-report-reference
  logs: pipeline-log-reference
~~~

This is an illustrative example. Do not record secrets, tokens, or personal data. Manifests should distinguish cache hits, misses, fallback restores, task executions, and result reuse.

## 26. Decision Process for Whether to Cache

Use these questions:

1. Is the content immutable by version/hash?
2. Are all inputs affecting the content uniquely identified?
3. Does the content contain mutable or sensitive data?
4. Across which branches/jobs/tenants is the cache shared?
5. If the cache is wrong, is the consequence merely slower runs or invalid test outcomes?
6. Can checksums or schemas be verified?
7. When must invalidation happen?
8. Can you rerun with caching disabled for comparison?

Decision guidance:

| Content | Recommendation |
|---|---|
| Pinned package dependencies | Cache and verify integrity |
| Compiler/build outputs | Use build cache keyed on input fingerprints |
| Versioned immutable fixtures | Can cache and verify content hash |
| Test working database | Clone separately per run; never share mutable state |
| Hermetic unit test results | Cache only when the build tool tracks all inputs |
| Environment-dependent integration/E2E results | Re-execute |
| Test reports, traces, screenshots | Store as run artifacts per retention policy |
| Credentials/secrets | Never cache |

## 27. Cache Separation and Management Checklist

~~~markdown
# CI cache and test integrity checklist

## Dependency and build cache
- [ ] Dependency keys are based on lockfile/manifest and relevant toolchain
- [ ] Package manager still resolves and verifies dependencies
- [ ] Build cache tracks source, compiler options, and task inputs
- [ ] Caches are separated by OS/runtime when artifacts are platform-dependent
- [ ] Cache write/restore respects trust boundaries

## Test data cache
- [ ] Source fixtures have versions and content hashes
- [ ] Schema/migration and generator versions are recorded
- [ ] Tests mutate data in isolated clones/namespaces
- [ ] Working databases from previous runs are never reused directly
- [ ] Cleanup is scoped by Run ID and ownership

## Test result cache
- [ ] Only verified deterministic/hermetic tests are cached
- [ ] Keys include test sources, app code, fixtures, config, and toolchain
- [ ] If external state is un-fingerprinted, tests re-execute
- [ ] Integration/E2E tests checking current environment state are not skipped via stale cache
- [ ] Executed, skipped, and reused counts are reported separately

## Security and observability
- [ ] No secrets or sensitive data are stored in caches
- [ ] Cache trust boundaries per branch/job are defined
- [ ] Appropriate checksum/integrity verification is in place
- [ ] Cache hit/miss, key, and restore source are logged
- [ ] Purge and corruption investigation procedures exist
- [ ] Test reports/artifacts are stored separately from caches
~~~

Adjust this checklist for your CI provider, build tool, package manager, branch trust levels, and test suite types.

## 28. Integrating Cache Policy into CI/CD

A cache policy should be managed as part of the pipeline contract:

- Each cache type has its own namespace, key, retention, and owner.
- Dependency caches invalidate on lockfile/toolchain changes.
- Build caches invalidate on task input changes.
- Test data caches invalidate on dataset/schema/generator version changes.
- Test result caches are enabled only for tests proven deterministic and hermetic.
- Integration/E2E suites re-execute whenever current environment state must be verified.
- Cache restore/save operations are logged and surfaced in reports.
- Caches from untrusted branches must never write to trusted release caches.
- Purge operations exist when caches become corrupted or expose data.
- Pipelines retain test reports and evidence by run ID.

Periodically audit cache keys when adding dependencies, migrations, feature flags, or environment variables. Pipeline changes can leave old keys missing critical inputs. Require review for any change that allows skipping tests or widening cache scope.

## 29. Concluding Principles

Dependency caches, build caches, test data caches, and test result caches are not interchangeable. Dependency caches reuse downloaded packages; build caches reuse task outputs; test data caches reuse versioned fixtures or snapshots; test result caches reuse execution outcomes only when inputs are fully accounted for. Test reports are evidence artifacts and never autonomously justify skipping tests.

Cache keys must capture every factor affecting contents. Dependency caches can often use fallbacks if the package manager verifies and re-resolves. Mutable test data must be cloned/isolated per Run ID. Test result caches carry strict conditions; if a test depends on un-fingerprinted external state, re-execute it to verify the current environment.

Maintain the control chain from **cache type → content ownership → key/input fingerprint → restore policy → validation → execution/reuse decision → evidence → invalidation/retention**. When cache layers are cleanly separated, the pipeline saves time while preserving accuracy, coverage, and traceability of test results.
