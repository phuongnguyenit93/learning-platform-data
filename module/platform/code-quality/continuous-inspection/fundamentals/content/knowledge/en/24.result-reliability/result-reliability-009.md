# Verifying Stale Caches or Artifacts Are Not Misused

In continuous inspection, build and analysis outputs are produced repeatedly on the same repository. To save time, CI may reuse downloaded dependencies, reuse build outputs from a build cache, and pass artifacts between jobs. These mechanisms speed up pipelines, yet if cache keys, inputs, or metadata are incomplete, the system can reuse outputs from a prior run as though they were results for the current commit.

A green build does not prove a commit was verified if the test report, coverage report, or static analysis report actually came from an older revision. Likewise, a cache hit is not automatically a bug: reusing outputs is valid when the system proves that task inputs did not change in ways affecting the output.

Three concepts must be distinguished:

- **Dependency cache:** stores downloaded libraries, plugins, or tools to avoid re-downloading.
- **Build cache:** stores task/build outputs reusable when corresponding inputs match.
- **Artifact:** a file produced by a build or analysis run, such as a JAR, test report, coverage report, scanner report, or package.

This lesson explains how to detect stale data, design cache keys, manage artifacts by commit and build ID, handle CI workspaces, verify reports, and investigate when a pipeline shows signs of misusing outputs from a previous run.

## 1. Caches and Artifacts Serve Different Roles

A cache is an optimization mechanism to skip redoing reusable work. An artifact is an output created and stored for downstream steps, deployment, review, or auditing.

| Type | Purpose | Examples | Reuse condition |
|---|---|---|---|
| Dependency cache | Avoid re-downloading inputs | Maven local repository, Gradle dependency cache | Dependency coordinates, repository, and artifact contents remain valid |
| Tool/distribution cache | Avoid re-downloading tools | Gradle distribution, Maven distribution, JDK | Matching version and checksum |
| Build output cache | Reuse task outputs | Compiled classes, generated outputs | Matching task inputs and implementation |
| Workspace output | Files generated in current workspace | target/, build/ | Must be created or verified in the exact run |
| Pipeline artifact | Transfer outputs between jobs | JAR, test XML, coverage XML | Must bind to run/commit and come from the right producer |
| Analysis report | Evidence from analyzers | Findings, metrics, quality gate results | Must bind to exact commit, tool, and profile |
| Deployment artifact | Releasable package | JAR, container image | Must have provenance and be immutable by version |

### 1.1. Dependency Caches Are Usually Safer Than Build Output Caches

If dependencies have immutable versions and verified checksums, reusing downloaded libraries is generally sound. However, mutable dependencies like snapshots, dynamic versions, or mutable image tags can alter outcomes even when the cache key stays constant.

Build output caches are trickier because outputs depend on:
- Source files.
- Compiler and toolchain.
- Compiler flags.
- Dependency graph.
- Generated source.
- Environment variables.
- Build scripts and plugins.
- Configuration files.
- External inputs read by tasks.

If an output-affecting input goes undeclared, the cache may serve stale outputs.

### 1.2. Artifacts Are Not Caches

A JAR saved as an artifact of build #812 can be downloaded to deploy or test in another job. That is valid if the downstream job intentionally consumes artifact #812 as required.

Using a JAR from build #811 to verify the commit of build #812 is wrong, even if the filename matches. Artifacts must be identified by build ID, commit SHA, and provenance—not merely by filename or path.

## 2. Signs That Stale Caches or Artifacts Were Misused

Common symptoms:

- Source code changed, yet the test report still carries an old timestamp or commit.
- Coverage did not change after adding or removing tests.
- Static analysis reports show no findings in newly added files.
- Pipeline reports tests passed, yet logs show the test task was skipped or never ran.
- Build outputs contain class files that no longer match current sources.
- Artifacts were downloaded from another run or another branch.
- CI shows a cache hit even though compiler, JDK, or build scripts just changed.
- Local and CI results differ despite identical commits and configurations.
- A clean run yields unusually different results from an incremental build.
- Report upload succeeded, yet metadata lists a different SHA than the PR's SHA.
- An aggregation job grabbed the wrong file from a shared workspace.
- After changing the quality profile, reports still reflect the old rule set.

Not every sign proves stale data on its own. They are signals to inspect provenance, task execution, and metadata before concluding.

## 3. Cache Keys Must Reflect Inputs Affecting Outputs

A cache key is an identifier used to look up a cache entry. If a key relies only on branch name or directory name, it can reuse unsuitable outputs.

A cache key must capture the factors that determine cache contents.

### 3.1. Dependency Cache Keys

For dependency caches, components may include:
- Operating system and architecture if cache contents are platform-dependent.
- Build tool version.
- JDK or runtime when needed.
- Dependency lockfile.
- POM or build configuration affecting resolution.
- Repository configuration.
- Checksums or dependency verification metadata.

For example, changing the Gradle version or lockfile may require a new cache namespace. Using only the branch name as a key is inadequate because multiple commits on the same branch can alter dependencies.

### 3.2. Build Output Cache Keys

Build output caches must identify:
- Source and resource contents.
- Compiler/toolchain version.
- Compiler arguments.
- Dependency classpath.
- Build script and plugin implementations.
- Generated source inputs.
- Environment/configuration inputs consumed by tasks.
- Task implementation and output format.

A task with incomplete input declarations can produce identical cache keys for two runs whose actual outputs differ. When that happens, a cache hit is incorrect.

### 3.3. Artifact Identity

Artifacts require clear identification:
- Repository/project.
- Commit SHA.
- CI run/build ID.
- Job or workflow.
- Artifact name and version.
- Build tool/JDK.
- Analysis ID if it is a report.
- Profile/rule revision if it is an analysis.
- Checksum or digest.

Avoid generic names like `latest.jar` or `coverage.xml` as sole identifiers. Such names can be overwritten by other runs.

### 3.4. Example Cache Keys

A conceptual dependency cache key:

~~~text
deps-{os}-{build-tool-version}-{jdk-version}-{lockfile-hash}
~~~

A conceptual build artifact key:

~~~text
{repository}-{commit-sha}-{run-id}-{job-name}
~~~

These are illustrative naming patterns. Real build output caching should rely on input fingerprints computed by the build tool, while artifacts must bind to specific runs and commits.

## 4. Overly Broad and Overly Narrow Cache Keys

Both designs carry risks.

### 4.1. Overly Broad Keys

For example, a key using only the branch name:

~~~text
cache-main
~~~

Many different commits on `main` share the same key. If the cache stores build outputs, test reports, or analysis reports, the pipeline can fetch data no longer matching current sources.

A broad key can work for some dependency caches if cache contents are verified and tools refresh properly, but it is unsuitable for identifying outputs of a specific commit.

### 4.2. Overly Narrow Keys

If keys include the full commit SHA for every cache type, every commit creates a brand-new cache. This reduces dependency reuse and bloats cache storage.

Not every cache needs to be keyed by commit:
- Dependency caches can usually key on lockfiles/build configuration.
- Tool distribution caches key on versions/checksums.
- Build output caches should key on task input fingerprints.
- Reports and release artifacts must bind to specific commits/builds.

Key design must match the data type and cache semantics.

### 4.3. Fallback Restore Keys

Some CI systems allow prefix-based or restore-key lookups. Fallbacks are useful for dependency caches because after restoring the closest cache, the package manager verifies and downloads missing items.

Do not use broad fallbacks to restore:
- Test reports.
- Coverage reports.
- Static analysis reports.
- Quality gate results.
- Build artifacts meant to accurately represent the current commit.

Such data must be generated or fetched from the exact run/commit instead of pulled from a near-match cache.

## 5. Distinguishing Cache Miss, Valid Cache Hit, and Invalid Cache Hit

- **Cache miss:** no matching entry found; the task or package manager must generate or download fresh data.
- **Valid cache hit:** key and input fingerprint match; outputs were produced from matching relevant inputs and can be reused.
- **Invalid cache hit:** key failed to capture all inputs or the cache entry was miswritten, causing outputs not to match current work.

Invalid cache hits are subtle because pipelines finish fast and report green. Logs should show cache keys, hits/misses, which tasks were reused, and input fingerprints if supported by the build tool.

### 5.1. How to Verify a Cache Hit

Check:
1. Full cache key.
2. Source and creation time of the cache entry.
3. Build tool and toolchain versions.
4. Inputs included in the key.
5. Which tasks were marked up-to-date or from cache.
6. Restored output paths.
7. Whether any hidden undeclared inputs exist.
8. Whether reports were freshly created in the current run.
9. Whether results bind to the exact commit SHA.

A cache hit should only be considered valid when you can explain why the prior output remains accurate for current inputs.

## 6. Managing Dependency Caches in Maven

Maven stores downloaded dependencies and plugins in a local repository, typically the user's `.m2/repository` directory. In CI, this directory can be cached across runs to speed up resolution.

The dependency cache is not where commit quality reports belong. Maven must still execute required phases/goals and generate outputs inside the current workspace's `target` directory.

### 6.1. Factors to Consider

- Maven Wrapper version.
- POM and parent POMs.
- Dependency management.
- Plugin versions.
- Repository and mirror configuration.
- Snapshots or dynamic versions.
- Checksum policy.
- Shared vs. isolated local repositories.

### 6.2. Mutable Dependencies

Immutable dependency versions make builds more reproducible. SNAPSHOT versions or version ranges can point to contents that change over time.

If using SNAPSHOTs:
- Understand repository and Maven update policies.
- Do not rely indefinitely on local caches.
- Record resolved artifact versions/checksums when needed.
- Use appropriate dependency locking/verification strategies if available.
- Avoid SNAPSHOTs for release artifacts requiring strict reproducibility.

### 6.3. Do Not Mistakenly Cache the `target` Directory

The `target` directory holds current project build outputs, including class files, generated sources, test reports, JaCoCo execution data, and packages. Sharing or restoring `target` from another run without verification can reuse stale outputs.

In CI, use a clean workspace or clear output directories before full verification when pipelines require independent evidence. Clearing the dependency cache is not necessarily required.

### 6.4. Maven CI Example

A conceptual flow:

~~~bash
./mvnw -B -U clean verify
~~~

- The wrapper selects the declared Maven version.
- Dependency caches can accelerate resolution.
- `clean` deletes stale `target` outputs.
- `verify` executes prior phases and plugins bound to `verify`.
- Test, coverage, and analysis reports must be generated in the current run.

Depending on policy, `-U` is not always necessary on every run; it forces checking snapshot/release updates per Maven rules and can increase repository load. What matters is preventing mutable dependencies from silently changing without control.

## 7. Managing Caches in Gradle

Gradle has multiple distinct caches:
- Dependency cache.
- Gradle distribution cache.
- Local/remote build cache.
- Configuration cache.
- Daemon and other metadata caches.

Do not treat all Gradle caches as the same thing.

### 7.1. Dependency Cache

The dependency cache stores metadata and resolved dependency artifacts. Gradle uses repositories, versions, and dependency resolution rules to manage contents.

Dependency locking keeps resolved versions stable. Dependency verification checks checksums/signatures as configured.

### 7.2. Build Cache

The build cache stores task outputs for reuse when Gradle determines task inputs and implementations match. Tasks must declare inputs/outputs accurately.

If a custom task reads an external file without declaring it as an input, Gradle may assume the task is unchanged and reuse old outputs.

Example task with an input file:

~~~kotlin
@CacheableTask
abstract class GenerateConfig : DefaultTask() {
    @get:InputFile
    abstract val sourceConfig: RegularFileProperty

    @get:OutputFile
    abstract val generatedFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val input = sourceConfig.get().asFile.readText()
        generatedFile.get().asFile.writeText(input.uppercase())
    }
}
~~~

This illustrates declaring inputs/outputs and marking a task cacheable. Production tasks must handle encoding, I/O errors, determinism, and all other inputs that outputs depend on. Add `@CacheableTask` only when the task deterministically recreates outputs from declared inputs without unsafe side effects on reuse.

### 7.3. Configuration Cache

The configuration cache stores Gradle configuration results to speed up subsequent configuration phases. It does not cache test reports or application artifacts.

If build logic is incompatible or configuration inputs go undeclared, inspect logs and Gradle documentation to resolve it. Do not mechanically wipe all caches whenever a build encounters an issue.

### 7.4. Task `UP-TO-DATE` Is Not the Same as Build Cache Hit

Gradle may mark a task `UP-TO-DATE` because existing local outputs match declared inputs. A task may be `FROM-CACHE` when outputs are restored from the build cache. Both states can be valid.

If input declarations are incomplete, `UP-TO-DATE` can be wrong. If cache keys omit an input, `FROM-CACHE` can be wrong. Therefore, review task inputs/outputs and execution logs.

### 7.5. Useful Verification Commands

~~~bash
./gradlew clean check --info
./gradlew check --rerun-tasks
./gradlew check --no-build-cache
~~~

- `clean` removes old build outputs in directories managed by the `clean` task.
- `--info` provides detailed task execution logs.
- `--rerun-tasks` forces re-executing tasks instead of relying on up-to-date checks.
- `--no-build-cache` disables fetching outputs from the build cache for that run.

These commands aid investigation. Do not disable caching permanently without identifying the root cause.

## 8. Test Reports and Coverage Reports Must Belong to the Exact Run

Test reports and coverage reports are quality evidence. Picking up stale reports can make pipelines report passing tests or target coverage even though the current commit was never tested.

### 8.1. Test Reports

Verify:
- Did the test task actually run?
- Discovered, executed, skipped, and failed test counts.
- Report path belongs to the current workspace.
- Report timestamp and build ID.
- Commit SHA.
- Matching test suite/module.
- No stale report was left behind when the task was skipped.

If the test task did not run, the pipeline must not read XML from a previous run and treat it as fresh results.

### 8.2. Coverage Reports

Coverage reports must bind to:
- Commit SHA.
- Analysis/build ID.
- The run's test execution data.
- Counted source files and modules.
- JaCoCo/tool version.
- Exclusion configuration.
- Executed test tasks.

Stale JaCoCo execution data can make reports reflect an earlier test run. If a pipeline merges multiple execution data files, identify exactly which files were combined and from which runs.

### 8.3. Avoiding Stale Reports in Workspaces

A common bug pattern:
1. A previous run generates `coverage.xml`.
2. The next run skips tests or coverage tasks due to a bad condition.
3. The old `coverage.xml` remains on disk.
4. The upload step sees the file exists and uploads it.
5. The dashboard displays coverage as if it belonged to the new run.

Prevention:
- Use a clean workspace for jobs requiring independent reports.
- Clear report paths before running report-generation tasks.
- Upload only when the current task confirms it generated the file.
- Attach commit SHA and run ID in accompanying metadata.
- Never use file existence checks alone as proof a report is fresh.
- When a report is missing, mark incomplete/error.

## 9. Static Analysis Reports and Quality Gate Results

Static analyzers may write report files, send results directly to a server, or both. Either way, identify which analysis corresponds to which commit.

### 9.1. Metadata to Store

- Repository/project key.
- Branch or PR ID.
- Commit SHA.
- Merge result SHA if applicable.
- Analysis ID.
- Analyzer version.
- Rule/profile revision.
- Exclusion/scope configuration.
- Start/end timestamps.
- Quality gate result.
- Report artifact ID or URL.

### 9.2. Do Not Use Analysis Results from Old Commits

When a developer pushes a new commit, the previous commit's report is no longer evidence for the new head. If the target branch advances, old merge results can also become stale.

Status checks must bind to the exact SHA analyzed. Dashboards should display stale warnings when reports mismatch the current revision.

### 9.3. Profile and Rule Changes

If the quality profile changes while code stays unchanged, analysis outcomes can differ. Record the profile revision to explain shifts in finding counts.

If a pipeline restores reports from cache unaware of profile revisions, dashboards may display outcomes evaluated under outdated rules. Analysis reports should not be reused solely because source SHAs match if policies or analyzer versions changed.

## 10. Artifacts Across CI Jobs

CI commonly separates into jobs:
- Build.
- Unit test.
- Integration test.
- Coverage.
- Static analysis.
- Package.
- Deploy.

Downstream jobs fetch artifacts from upstream jobs. Verify artifacts come from the exact producer and the same pipeline run.

### 10.1. Artifact Manifests

Generate an accompanying manifest:

~~~yaml
artifact:
  name: order-service
  build_id: ci-812
  repository: order-service
  commit_sha: 8a4f2c1
  branch: feature/order-status
  toolchain:
    java: 21
    gradle: 8.10
  outputs:
    - path: app.jar
      sha256: "<digest>"
    - path: reports/jacoco.xml
      sha256: "<digest>"
~~~

This is a conceptual example. Real digests must be computed from actual files, and manifests must be generated within the same run.

### 10.2. Avoid Using `latest`

Names like `latest`, `current`, or `release-latest` are easily overwritten or misdirected across runs. Prefer immutable artifact IDs or paths embedding run ID and commit SHA.

If a downstream job needs the latest artifact from a branch, verify metadata after download:
- Commit SHA.
- Branch.
- Run status.
- Workflow/job.
- Build toolchain.
- Digest.
- Producer identity.

### 10.3. Do Not Mix Artifacts Across PRs

Shared workspaces or artifact stores using identical filenames cause confusion when multiple PRs run concurrently. Namespace by repository, PR, run, and job. Never let a job for PR A read files generated by PR B.

## 11. Workspace Isolation and Cleanup

A workspace is where CI checks out sources and creates outputs. Reused workspaces can retain files from previous runs.

### 11.1. Areas Prone to Leftover Stale Data

- Maven `target/`.
- Gradle `build/`.
- Generated source.
- `test-results` and `test-reports`.
- JaCoCo execution data.
- Scanner working directories.
- Coverage outputs.
- Temporary configs.
- Downloaded artifacts.
- Local tool state.

### 11.2. Workspace Strategies

Options include:
- Fresh workspace per job.
- Isolated workspace keyed by build ID.
- Cleaning output directories prior to report-generation steps.
- Keeping dependency caches in separate locations.
- Not sharing build outputs across jobs lacking provenance mechanisms.
- Using ephemeral containers/runners for untrusted jobs.

You do not need to wipe every cache on every run. Separate reusable caches from outputs that must be freshly produced.

### 11.3. Concurrency and Race Conditions

When two jobs write to the same cache key or workspace:
- One job can overwrite another job's artifacts.
- Cache entries can be published incomplete.
- Reports can be uploaded before files finish writing.
- Downstream jobs can fetch from the wrong producer.

Use cache namespaces, locking/atomic publishing where appropriate, and isolated workspaces. Publish artifacts only after completion and checksum verification.

## 12. Cache Invalidation and Configuration Changes

Cache invalidation determines when a cache entry is no longer valid. This is challenging because every input affecting outputs must be identified.

### 12.1. Changes That Can Invalidate Caches

- Source files or resources change.
- Build scripts change.
- Compiler flags change.
- JDK or compiler version changes.
- Dependencies or lockfiles change.
- Plugin/analyzer versions change.
- Output-affecting environment variables change.
- Code generation schemas change.
- Quality profiles or rule revisions change.
- Exclusions or scope change.
- Test configurations or fixtures change.

### 12.2. Separating Build Inputs from Analysis Inputs

A quality profile change may not require recompiling sources, yet requires re-running the analyzer. A test source edit may require re-running tests and coverage. A compiler version change may require recompiling.

Do not use one single cache key for all steps. Each task needs an appropriate input/output contract.

### 12.3. Do Not Rely Solely on Timestamps as Cache Keys

Timestamps can change during checkout or restore and do not reliably represent content. Conversely, some systems preserve timestamps during copy operations, hiding content edits if relying solely on time metadata.

Content hashes, dependency locks, tool versions, and task input fingerprints are generally far more reliable when supported by build tools.

## 13. Verifying Freshness and Provenance

Freshness tells whether data is current relative to the revision under evaluation. Provenance tells where data originated, which tools built it, and through which steps.

### 13.1. Freshness Checks

A report or artifact is considered valid when:
- Commit SHA matches the revision under check.
- Build/run ID matches the current pipeline.
- Producer job is a trusted job.
- Analyzer/build tool versions comply with policy.
- Profile/rule revision matches.
- Report was generated after required tasks completed.
- Artifact checksum matches the manifest.
- No skipped/error/incomplete states are masked.

Do not rely on timestamps alone. Commit SHA and run identity matter more than upload time.

### 13.2. Provenance Manifests

For critical artifacts, store:
- Source repository and commit.
- Build workflow/run.
- Build toolchain.
- Dependency lock state.
- Build arguments.
- Producer job.
- Artifact digest.
- Test/analysis status.
- Policy revision.
- Creation timestamp.

Provenance answers whether an artifact was genuinely built from approved sources and processes.

### 13.3. Reproducible Analysis Results

For investigations, teams should know how to re-run the same revision with:
- Tool versions.
- Build arguments.
- Dependency state.
- Environment.
- Scope and exclusions.
- Profile/rule revision.

Not every system is bit-for-bit reproducible, yet complete metadata explains discrepancies.

## 14. Investigating Suspected Misuse of Stale Data

Do not immediately delete all caches when results look abnormal. First identify which data may be stale and which tasks consumed it.

### 14.1. Investigation Workflow

1. Record the commit SHA and CI run ID.
2. Identify the suspected artifact/report.
3. Inspect metadata and checksums.
4. Check cache hit/miss logs and task execution logs.
5. Identify cache keys and restore keys.
6. Check input fingerprints and toolchain.
7. Check whether the workspace contains files from prior runs.
8. Re-run relevant tasks with clean outputs.
9. Compare new reports against old reports.
10. Identify undeclared inputs or shared namespaces.
11. Fix cache keys, task inputs, or artifact selection.
12. Re-run the pipeline and verify statuses bind to the exact SHA.

### 14.2. Diagnosis by Symptom

| Symptom | Possible cause | Check |
|---|---|---|
| Coverage unchanged after editing tests | Stale report or skipped test task | Run ID, test execution data, report timestamp |
| Findings miss new files | Scanner used old report or narrowed scope | Analysis ID, commit SHA, scanner logs |
| Green build yet classes mismatch source | Build output cache key missed an input | Task inputs, compiler/toolchain versions |
| Artifact from another branch | Used `latest` or shared workspace | Producer run, branch, SHA, digest |
| Only clean builds work properly | Incremental outputs or undeclared task inputs | Compare clean vs. incremental runs |
| Dependencies differ between local and CI | Mutable versions or differing lock states | Resolved dependency graph/checksums |
| New report with old policy | Profile revision absent from analysis metadata | Rule/profile revision |
| Tests pass even though tests didn't run | Stale report re-uploaded | Test task status, output directory cleanup |
| Results differ across two jobs on same commit | Differing environments or caches | Toolchain, env vars, inputs, cache logs |

## 15. When Should Caches Be Disabled for Verification?

Disabling caches is a useful diagnostic measure when suspecting corrupted cached outputs, not a default fix for every failure.

Run a verification pass with:
- Clean workspace.
- Freshly generated build outputs.
- Build cache disabled or tasks forced to rerun.
- Dependency state kept fixed.
- Identical commit and toolchain.
- Clean report output paths.

The goal is isolating variables. If results differ between cached and uncached runs, look for missing inputs or wrong artifact selection.

### 15.1. Separating Dependency Cache from Build Cache During Investigations

If suspecting only the build output cache, you do not need to purge the dependency cache. Purging dependency caches slows builds and introduces another variable by re-resolving dependencies.

If suspecting changed dependencies:
- Check versions and checksums.
- Check lockfiles.
- Use a known repository state.
- Refresh dependencies only via controlled procedures.
- Record the resolved graph.

A "no caches at all" run changes too many variables at once, making root causes harder to isolate.

## 16. Example: Stale Coverage Report Keeps PR Green

A PR adds an order-status validation branch, yet coverage does not increase. The pipeline continues reporting 86% coverage, matching the prior commit.

### 16.1. Cause

- Runner workspace was reused.
- Previous run created `target/site/jacoco/jacoco.xml`.
- Current run skipped integration tests due to a workflow condition.
- Upload step checked only whether the file existed.
- Stale file was uploaded and attached to the new PR run.

### 16.2. Resolution

1. Inspect test task status and report timestamp.
2. Delete report paths before running coverage tasks.
3. Require the coverage task to depend on current test execution.
4. Upload only if the task generated the report in this run.
5. Attach commit SHA and CI run ID metadata.
6. If reports are missing, return Incomplete/Error.
7. Re-run on the same commit and confirm updated coverage.

### 16.3. Prevention

- Dedicated workspaces or controlled output cleanup.
- No fallback report caching.
- Required checks confirming test and coverage tasks executed.
- Report manifests containing SHA, run ID, and tool versions.
- Dashboard alerts for stale or missing reports.

## 17. Example: Gradle Task Incorrectly Marked `UP-TO-DATE`

A custom Gradle task generates configuration from a schema file and an environment variable. A developer changes the environment variable, yet the task did not declare that variable as an input. Gradle assumes inputs are unchanged and retains old outputs.

### 17.1. Why Did It Happen?

Task input/output declarations do not reflect all data the task actually reads. Build tools can only cache or evaluate up-to-date status based on declared inputs.

### 17.2. Fix

- Declare the schema file as an input.
- Declare environment variables or provider configurations affecting output as inputs.
- Declare output files explicitly.
- Avoid reading unmodeled external state.
- Test that tasks rerun when inputs change.
- Test that cache hits with identical inputs produce accurate outputs.

Do not solve this by forcing every task to rerun if inputs can be declared properly. Accurate declarations preserve both correctness and performance.

## 18. Example: Fetching the Wrong Artifact from Another CI Run

A workflow has a build job and a deploy job. The deploy job downloads an artifact named `app.jar` from an artifact store. Multiple concurrent runs publish `app.jar`, allowing the deploy job to fetch an artifact belonging to a different commit than the one under review.

### 18.1. Safe Design

- Use artifact IDs or paths embedding the run ID.
- Deploy job receives the exact run ID/build ID from the build job.
- Verify commit SHA in the manifest.
- Verify digests.
- Deploy artifacts only from trusted workflows and branches.
- Avoid `latest` when concurrent runs are possible.
- Record artifact digests in deployment records.

### 18.2. Pre-Deploy Conditions

Deployment proceeds only when:
- Build run succeeded.
- Artifact was produced by an authorized job.
- Commit SHA matches the reviewed revision.
- Required test and analysis statuses passed.
- Digest matches manifest.
- Artifact was not modified after publishing.

Immutable artifacts ensure downstream jobs consume exact verified outputs.

## 19. Checking Caches and Artifacts in Pull Requests

PR pipelines must account for both source head and merge results.

### 19.1. Source Head

Reports must bind to the current source head SHA. When a developer pushes a new commit:
- Old checks become stale for the new head.
- Test reports and coverage must match the new revision.
- Stale artifacts cannot serve as evidence.
- Dependency caches can continue to be reused if valid.

### 19.2. Merge Result

If a pipeline analyzes synthetic merge commits, metadata needs:
- Source head SHA.
- Target tip SHA.
- Merge base if used.
- Synthetic merge SHA.
- Analysis/build ID.

When the target branch advances, old merge results may no longer represent the current merge candidate. Do not reuse old merge-result reports solely because the source head remained unchanged.

### 19.3. Required Status Checks

Status checks must bind to the exact SHA checked. Never let statuses from prior runs or cached reports stand as statuses for new commits.

If a pipeline lacks reports or skips tasks outside policy, statuses must show incomplete/error rather than pass.

## 20. Lifecycle Governance for Caches and Artifacts

Both caches and artifacts require lifecycle policies, but with different goals.

### 20.1. Cache Lifecycle

- Design keys per cache type.
- Cap storage size and retention time.
- Verify checksums or metadata where appropriate.
- Never store secrets in caches.
- Never allow untrusted jobs to write caches consumed by trusted jobs.
- Purge corrupted or incompatible caches.
- Monitor hit rates and cache errors.

### 20.2. Artifact Lifecycle

- Bind artifacts to runs and commits.
- Publish only after outputs finish writing.
- Store manifests and digests.
- Restrict download/export permissions.
- Set retention per audit and release needs.
- Never overwrite immutable artifacts.
- Retain provenance for deployed artifacts.
- Prune per policy while keeping required evidence.

### 20.3. Cache Poisoning

Cache poisoning occurs when cached data is written by an untrusted source or tampered with to influence subsequent jobs.

Countermeasures:
- Segregate caches along trust boundaries.
- Prevent fork PRs from writing caches used by protected branches.
- Enforce cache write access controls.
- Use checksums and provenance.
- Never cache secrets or credentials.
- Use isolated runners/workspaces for untrusted code.
- Consider cache namespaces per repository and branch protection level.

## 21. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using branch name as key for all caches | Outputs mix across commits | Design keys matching each cache's semantics |
| Using broad prefix restores for reports | Stale reports are restored | Generate fresh reports in current run |
| Caching `target/` or `build/` without tracking inputs | Stale classes/reports linger | Use task input tracking and clean outputs when needed |
| Checking only file existence | Stale files get uploaded | Verify run ID, SHA, and producer task |
| Using `latest` artifacts | Grabs wrong concurrent run | Use immutable artifact IDs |
| Sharing workspaces across PRs | Outputs get overwritten | Isolated workspaces and namespaces |
| Failing to declare inputs on custom Gradle tasks | False `UP-TO-DATE` | Declare complete inputs and outputs |
| Using uncontrolled SNAPSHOT or dynamic dependencies | Dependency contents shift | Lock/verify and record resolved graphs |
| Reports omitting profile revision | Cannot explain finding changes | Attach analyzer/profile metadata |
| Watching cache hit rate alone | Invalid caches can still hit well | Verify correctness and provenance |
| Purging all caches on any error | Slows builds and hides root cause | Isolate cache types and investigate inputs |
| Pipeline green when scan is skipped | Missing quality evidence | Required checks verify tasks and reports |
| Untrusted PR writes protected cache | Risk of cache poisoning | Separate permissions and cache namespaces |
| Not binding artifacts to commits | Deploys wrong source revision | Manifests, digests, and commit SHAs |

## 22. Cache and Artifact Verification Checklist

- [ ] Dependency cache, build cache, workspace outputs, and pipeline artifacts are distinguished.
- [ ] Cache keys capture all inputs affecting cache contents.
- [ ] Dependency versions and lock states are controlled.
- [ ] Toolchain/build tool/plugin versions are recorded.
- [ ] Custom build tasks declare complete inputs and outputs.
- [ ] Broad restore keys are not used for test, coverage, or analysis reports.
- [ ] Stale workspace outputs are cleaned or verified before use.
- [ ] Test tasks genuinely ran in the current run.
- [ ] Test reports carry matching run ID and commit SHA.
- [ ] Coverage reports are generated from the current run's execution data.
- [ ] Static analysis reports bind to exact commit, analyzer, and profile revisions.
- [ ] Missing or stale reports are marked incomplete/error.
- [ ] Artifacts include manifests, producer run IDs, and digests.
- [ ] Downstream jobs fetch exact artifact IDs from upstream runs.
- [ ] `latest` names are not used as sole identifiers.
- [ ] Workspaces are isolated across PRs and untrusted jobs.
- [ ] Cache write permissions are segregated along trust boundaries.
- [ ] Cache hits/misses and task executions are logged.
- [ ] Clean/uncached run procedures exist for investigations.
- [ ] Final results bind to the verified source SHA or merge SHA.

Caches accelerate continuous inspection when data is reused under sound conditions. Artifacts transfer and preserve evidence across build, test, analysis, and deployment stages. Both are trustworthy only with input tracking, proper cache keys, managed workspaces, commit/run-bound metadata, and artifact provenance. By separating dependency caches from build outputs, regenerating mandatory reports in current runs, verifying SHAs/digests, and never treating missing or stale evidence as Passed, teams maintain CI speed while ensuring inspection results reflect the exact code under review.
