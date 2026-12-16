# Keeping Feedback Stable When Re-Running the Same Code and Configuration

## 1. Why Must Feedback Be Stable?

Continuous inspection delivers analysis results to developers through commits, pull requests (PRs), CI, and dashboards. Results can include findings, code locations, coverage, duplication, complexity, and quality gate status. Developers use this information to decide whether to fix code, add tests, or request review.

If re-running the same commit produces constantly changing results, the team struggles to tell whether changes came from source code or the analysis environment. A PR might pass one moment and fail the next; findings might appear and disappear; comments might be posted repeatedly; coverage might fluctuate even though tests and code did not change. This erodes trust in the scanner and prompts teams to bypass feedback.

A reliable workflow must uphold three properties:

- **Repeatability:** when re-running the same code and inputs, results can be reproduced under equivalent conditions.
- **Reproducibility:** another person or another runner can recreate the results using the same recorded tool versions, configurations, data, and procedures.
- **Integration idempotency:** re-sending or re-processing the same result causes no duplicate side effects, such as multiple identical comments or unnecessary repeated status updates.

These three properties are related yet distinct. A scanner might produce the exact same report on every run while the publish step still posts duplicate comments. Conversely, the publish API might be idempotent while scanner results fluctuate because a rule database or dependency advisory changed.

The goal is for feedback to change only for explainable reasons: source changes, test changes, policy changes, or external data updates. When inputs are unchanged, results should remain stable within the bounds committed by the tool.

## 2. Distinguishing Analysis Results from Feedback Actions

A feedback pipeline typically has two parts:

1. **Generating results:** building, testing, scanning, computing measures, and evaluating the gate.
2. **Publishing results:** updating PR checks, inline annotations, comments, artifacts, or dashboards.

These two parts must be managed separately.

| Part | Primary Inputs | Results That Must Be Stable |
|---|---|---|
| Build and test | Source, dependencies, toolchain, configuration | Artifacts and test results |
| Coverage | Execution data, classes/binaries, source mapping | Coverage report |
| Static analysis | Source, scanner, profile, rule set | Findings and measures |
| Quality gate | Analysis result, baseline, conditions | Passed/failed or unevaluated state |
| PR feedback | Analysis ID, commit, finding identity | Check/annotation updated properly, not duplicated |
| Dashboard | Published analyses | Consistent history and trends |

If the report is identical yet the PR has two identical comments, the problem lies in the publish step. If comments update properly yet the gate changes, investigate analysis data or gate conditions.

Do not use a blanket label like "unstable pipeline" for every case. Identify the exact stage producing the discrepancy.

## 3. Defining What "Same Code and Configuration" Means

Sharing the same branch or PR name is not enough to conclude two runs have identical inputs. A branch can receive new commits; dependencies can update; quality profiles or baselines can change without source changes.

For a fair comparison, define an **analysis input set**, containing at minimum:

- Commit SHA and working tree status.
- Branch, PR number, and target commit used for comparison.
- Scanner version and scanner runtime.
- Quality profile, rule set, and rule parameters.
- Quality gate and thresholds.
- Baseline/new-code definition.
- Build tool, JDK, and plugin versions.
- Dependency lockfile or resolved dependency graph.
- Test suite, test configuration, and input reports.
- Source/test/generated-code scope and exclusions.
- External data affecting results, such as a vulnerability database.
- Environment variables affecting build or analysis.

If any of these inputs differ, two runs are not fully equivalent. That does not mean the new result is wrong; record the cause to explain the discrepancy.

## 4. Locking the Source Snapshot and Commit Identity

### 4.1. Analyze Exactly One Snapshot

Scanners and tests must run on the exact same source snapshot. CI should check out a specific commit and pass the commit SHA into analysis metadata.

Never allow a job to:

- Build from commit A.
- Take a coverage report generated from commit B.
- Run the scanner on a working tree updated to commit C.
- Read the gate of a task belonging to another pipeline run.

When inputs do not share the same snapshot, measures and findings may fail to map properly to source code.

### 4.2. Distinguishing Branch Tip from Analyzed Commit

A PR may receive additional commits while an earlier pipeline is still running. Results from an older commit may finish after results from a newer commit.

Every analysis must bind to a specific commit SHA and pipeline run. When publishing PR feedback, verify whether the result still belongs to the current commit. Never use an old commit's gate to approve a new commit.

### 4.3. Recording Working Tree State

If CI allows modifying source before scanning, record the exact snapshot being analyzed. In typical pipelines, a clean checkout and building from the commit is easiest to control. If there is a code-generation or source-patching step, treat that artifact as part of the inputs and record the version/configuration that generated it.

## 5. Locking Toolchain and Dependency Versions

Tool versions can affect compilation, testing, and issue detection.

Pin or record:

- JDK/runtime version.
- Maven/Gradle wrapper and version.
- Compiler and build plugins.
- Scanner CLI/plugin and server analyzer versions if applicable.
- Coverage tool and test framework.
- Formatter, linter, and rule packages.
- Dependency versions via lockfiles or reproducible dependency constraints.
- Container images by version or digest if the pipeline uses containers.

Avoid floating configurations such as `latest`, uncontrolled version ranges, or mutable image tags that can change silently. When an organization intentionally updates a toolchain, treat it as a change capable of altering results and record the effective milestone.

### 5.1. Build Tool Wrappers Reduce Environment Drift

For Maven or Gradle, wrappers let the repository specify the exact build tool version to use. CI should run the wrapper checked into the repository rather than relying on pre-installed runner versions of unknown origin.

Wrappers do not lock the entire toolchain on their own. JDKs, plugins, dependencies, and containers still require separate management.

## 6. Keeping Quality Profiles and Rule Sets Stable

Static analysis depends on enabled rules and rule parameters. The same source with a different profile can yield a different set of findings.

To keep results comparable:

- Record profile name and version if supported by the platform.
- Manage changes to active rules and parameters with reviews.
- Do not edit rules while two jobs for the same commit are running.
- Record when profile changes take effect.
- Check deprecated rules, new rules, and severity changes after upgrading the scanner.
- Use a consistent configuration across branches being compared.

If profiles are managed centrally on a server and can change independently of the repository, store metadata or configuration snapshots as supported by the platform. If pinning profiles is not possible, at least record the version/timestamp and notify when profiles change.

Enabling a new rule can increase finding counts even when source code did not change. That is a change in detection scope, not necessarily a regression introduced by a developer.

## 7. Keeping Quality Gates and Baselines Consistent

A gate can flip between pass and fail without source code changing. For example, coverage stays at 78%, while the threshold is raised from 75% to 80%; the gate flips from passed to failed.

For proper comparison:

- Record the gate's measures, comparators, and thresholds.
- Clearly state whether the gate applies to new code or all code.
- Keep new-code definitions and reference branches stable during comparisons.
- Record baseline changes by date, version, or reference branch.
- Do not use findings from a different commit as the baseline for the current PR.
- Verify the gate is read from the exact analysis ID.

Baselines are not values to adjust arbitrarily just to make a PR pass. Changing a baseline can reclassify old/new findings and skew new-code measures.

If shifting a baseline is necessary, document the rationale, effective time, and expected impact. Before/after comparisons must clearly mark that the measurement scope changed.

## 8. Ensuring Tests and Coverage Do Not Fluctuate

Unstable tests are a source of changing feedback even when source code is unchanged.

Common causes:

- Tests depending on current wall-clock time or timezone.
- Tests using random values without a fixed seed.
- Tests depending on execution order.
- Tests using shared resources across parallel jobs.
- Tests calling unstable external APIs, databases, or services.
- Tests containing race conditions or unsuitable timeouts.
- Tests using fixture data mutated across runs.
- Test tasks skipped or test discovery differing across environments.

To improve:

1. Use controllable clocks in time-dependent tests.
2. Fix random seeds when reproducing failures.
3. Create isolated test data per run.
4. Isolate resources and namespaces between parallel jobs.
5. Mock or control external services when targeting unit tests.
6. Use bounded retries to diagnose flaky tests, not to mask flakiness rates.
7. Record test reports and test selection to know which tests actually ran.

Coverage can also fluctuate if test suites differ, execution data is overwritten, or old reports are reused. Generate execution data and reports from the exact commit/build, use separate paths per job, and verify metrics were properly imported.

## 9. Controlling External Data That Changes Over Time

Not every data source can or should be frozen indefinitely.

For example, SCA tools may use a vulnerability database updated regularly. A dependency without an advisory yesterday may have one published today. The new result differing from the old result is a valid change in risk information.

Distinguish between:

- **Results based on fixed source and configuration:** should repeat stably.
- **Results depending on dynamic external data:** may change over time even if source is unchanged.
- **Results from updated policies:** change because thresholds or acceptance rules changed.

For dynamic data, record the version, snapshot timestamp, or data source if provided by the tool. If the database cannot be pinned, store the scan timestamp and explain that SCA reflects advisory data at that point in time.

Do not delay updating vulnerability data just to keep the gate green. Instead, separate variation caused by new data from source regressions while handling new advisories per security policy.

## 10. Managing Caches to Avoid Reusing Stale Results

Caching speeds up CI, but can produce inaccurate results if cache keys omit critical inputs.

### 10.1. Cache Keys Must Reflect Inputs

A sensible cache key may include:

- Commit or hash of source inputs.
- Lockfile/dependency resolution.
- Build tool and plugin versions.
- JDK/toolchain.
- Build configuration.
- Test configuration.
- Scanner version or rule configuration if the cache stores analysis data.

Not every cache needs a commit SHA. Dependency download caches can key on dependency lockfiles and platform; build output caches need appropriate source and build configurations. What matters is that keys reflect every input affecting the cached artifact.

### 10.2. Distinguishing Dependency Caches from Report Caches

- Dependency caches avoid re-downloading packages but must verify artifacts via checksum/version.
- Build caches store task outputs when all inputs/outputs are fully declared.
- Test result caches may skip running tests when the build tool determines task inputs are unchanged.
- Coverage report caches carry high risk if reports are not tied to exact execution data and class files.
- Scanner caches may store intermediate data; follow the product's invalidation mechanism.

Never reuse an old report solely because the file exists. Check timestamps, commit metadata, task inputs, and the status of the job that produced the report.

### 10.3. Cleaning Outputs Selectively

If cleaning old outputs before a run, clean only directories belonging to the current job/workspace. Avoid deleting shared output directories while another job is writing data. Using isolated workspaces or artifact directories tied to run IDs is preferable.

## 11. Avoiding Race Conditions in Parallel Pipelines

Multiple jobs may run concurrently for one PR or project. If they share report paths, state files, or PR comments, results can overwrite one another.

Example:

- Job A generates coverage XML.
- Job B writes coverage XML to the same path.
- Scanner A reads the file after job B replaced it.
- PR feedback from an old commit arrives later and overwrites checks for the new commit.

Ways to reduce risk:

- Each pipeline run uses its own workspace and report directory.
- Artifact names include run ID or commit SHA.
- Task IDs are stored per run.
- Publish results only for commits that are still current.
- Use conditional updates or compare-and-set mechanisms if supported.
- Do not let multiple jobs modify the same PR comment without locking or upsert logic.
- Wait for required reports to finish before the aggregation step.

Parallelization reduces runtime but requires ensuring each task has isolated inputs/outputs and a clear dependency graph.

## 12. Keeping Finding Identities Stable

Findings can shift line numbers when code is inserted or deleted. If a system uses only file and line number as an identifier, the same finding may be treated as a new finding after every shift.

Platforms may use rule ID, file, location, fingerprint, or internal data to recognize findings. CI integrations should leverage platform-provided finding identities rather than inventing identifiers from line numbers alone.

When comparing two runs:

- Use stable finding keys/fingerprints if provided by the API.
- Distinguish new findings, persisting old findings, and closed findings.
- Do not treat mere line-number shifts as new bugs if fingerprints confirm the same finding.
- Record when rule/profile changes cause findings to be newly generated.
- Check file paths after renames/moves.
- Avoid overly broad deduplication that merges two distinct issues.

Stable identity lets PR annotations update at new positions and reduces duplicate comments.

## 13. Publishing PR Feedback Idempotently

Re-running the same analysis can be triggered by runner failures, manual reruns, or redelivered webhooks. The publish step should handle retries safely.

### 13.1. Upsert Instead of Always Creating New Records

If the PR platform supports updating checks or comments, use stable identifiers to update existing results:

- One check/run per pipeline run or commit per convention.
- One annotation per finding identity and commit.
- One summary comment updated in place rather than posting identical comments each time.
- Store external IDs of comments/checks so subsequent runs can find and update them.

Exact mechanisms depend on the Git hosting provider and plugins. Not every API supports direct upsert; you may need to look up existing items before creating or store IDs in an appropriate store.

### 13.2. Handling Duplicate Events

Webhooks or callbacks can be redelivered. Receivers need to:

- Check event ID or task ID.
- Confirm the event belongs to the exact project, commit, and run.
- Skip actions already completed for the same event if already processed.
- Read the latest state if events arrive late.
- Never trigger duplicate deploy or merge actions unintentionally.

### 13.3. Do Not Publish Incomplete Results

If server analysis is still pending, do not post a passed status. If the task completed yet the gate has not been evaluated, keep the check pending or handle per policy. Only publish final status after retrieving the exact gate result for the analysis.

## 14. Distinguishing Real Changes from Noise in Results

When re-running the same commit yields different results, compare metadata before modifying code.

| Observed Difference | Causes to Check |
|---|---|
| Findings increase/decrease | Scanner version, profile, rules, source scope, baseline |
| Same finding content at different line | Source diff, rename, fingerprint/issue identity |
| Coverage fluctuates | Test selection, flaky tests, execution data, source mapping |
| Duplication changes | File scope, exclusions, scanner version, generated code |
| Gate flips pass/fail | Thresholds, baseline, measures, analysis result |
| SCA findings change | Vulnerability database, dependency resolution, artifacts |
| PR comments multiply | Non-idempotent publishing, event replay, unstable identity |
| Results belong to another commit | Incorrect task ID or commit correlation |
| One job passes, another fails | Toolchain, env vars, cache, test order, workspace |
| Report missing a module | Build graph, task selection, aggregation inputs |

Store an analysis manifest to compare two runs. If manifests differ, first determine whether the change was intentional. If manifests match yet results differ, investigate unrecorded factors or tool/test non-determinism.

## 15. Analysis Manifest: Recording Inputs and Outputs

A manifest lets teams know the exact conditions of every analysis run. Example:

~~~yaml
analysis:
  project: payment-service
  commit: 8f2c123...
  branch: feature/checkout
  pull_request: 482
  pipeline_run: 19027

toolchain:
  jdk: "21.0.x"
  build_tool: "Gradle 8.x"
  scanner: "scanner-version-pinned"
  coverage_tool: "coverage-version-pinned"

policy:
  quality_profile: "java-profile-revision"
  quality_gate: "pr-gate-revision"
  baseline: "main-merge-base"

inputs:
  dependency_lock_hash: "..."
  test_suite_revision: "..."
  source_scope_revision: "..."
  vulnerability_data_snapshot: "2026-12-13T10:00:00Z"

outputs:
  analysis_task_id: "task-abc123"
  analysis_id: "analysis-def456"
  gate_status: "PASSED"
~~~

This is an illustrative structure, not a mandatory schema. Never write tokens, passwords, secrets, or sensitive data into manifests. Hashes and reference IDs usually suffice for comparison without copying raw input contents.

Manifests should be saved alongside pipeline artifacts or metadata so reviewers can trace back. If a field cannot be retrieved from the platform, record it as unavailable instead of guessing.

## 16. Investigation Process When Re-Runs Produce Different Results

When two runs on the same commit yield different feedback, proceed in order:

1. **Confirm commit:** do both runs share the exact SHA and PR target?
2. **Compare manifests:** are scanner, profile, gate, baseline, toolchain, and dependencies identical?
3. **Check source scope:** are exclusions, generated sources, and module selections identical?
4. **Check tests:** which test suite ran, and were there flaky/skipped/failed tests?
5. **Check reports:** do coverage/test XMLs belong to the exact run without being overwritten?
6. **Check external data:** did the vulnerability DB or server metadata change?
7. **Check task correlation:** did CI read the exact task ID and analysis ID?
8. **Check publishing:** were annotations/checks/comments updated or newly created?
9. **Conclude root cause:** source regression, policy update, environment drift, test flakiness, or integration bug.
10. **Fix and re-run:** fix the exact root cause, save a new manifest, and confirm results.

Do not rerun indefinitely hoping for a pass. If results change across runs with identical inputs, locate the source of non-determinism and record evidence.

## 17. Example: PR Rerun Creates Duplicate Comments

Suppose a PR has three findings. The first run creates a summary comment and three annotations. The runner gets interrupted after publishing two annotations. On rerun, the script creates another summary comment and three new annotations.

The result is duplicate content on the PR even though the analysis did not change.

Better design:

1. Build a correlation key from project, commit SHA, analysis ID, and feedback type.
2. Look up existing checks/comments by external ID or stable marker.
3. Update the existing summary.
4. For each finding, use finding identity to update the annotation.
5. Create new items only when no matching object exists.
6. Persist publish state so retries know which steps already completed.

If the provider API does not support searching comments by marker, store comment IDs in pipeline metadata or a suitable store. Handle races if two jobs publish concurrently for the same commit.

## 18. Example: Same Commit Yet Coverage Changes

Suppose the commit SHA is unchanged and coverage was 82% on the first run, then 76% on the next.

Do not immediately conclude source code degraded. Check:

- Did both runs execute the same test task?
- Were any tests skipped or flaky?
- Do tests use random data or system time?
- Was execution data overwritten between modules?
- Were reports generated from the exact same classes/binaries?
- Did exclusions or source mappings change?
- Was an old report retrieved from cache?

If test selection and reports differ, the two coverage results do not share the same measurement conditions. If all inputs are confirmed identical yet coverage still differs, investigate test/runtime non-determinism or tool bugs. Do not lower thresholds to hide fluctuations.

## 19. Common Mistakes

| Mistake | Consequence | Proper Practice |
|---|---|---|
| Comparing using branch names alone | May be analyzing two different commits | Bind results to commit SHA |
| Using `latest` for scanners or images | Toolchain changes go unrecorded | Pin versions or record digests/versions |
| Changing profiles without marking revisions | Finding changes are mistaken for source regressions | Version and log policy changes |
| Arbitrarily using the latest baseline | New-code findings get reclassified | Manage baselines with approval |
| Reusing old reports | Coverage does not belong to current commit | Bind reports to run ID and verify inputs |
| Blindly retrying submission after timeouts | Creates duplicate analysis tasks | Look up existing tasks or use idempotency |
| Publishing comments by always creating new ones | PR is spammed with comments | Upsert by finding/check identity |
| Assuming SCA data is immutable | Misses new advisories | Record snapshot and scan timestamp |
| Simply rerunning until pass | Hides flaky tests or race conditions | Investigate sources of instability |
| Using one gate result for another commit | May merge unanalyzed code | Correlate task, analysis, and SHA |

## 20. Checklist for Keeping Feedback Stable

### Analysis Inputs

- [ ] Every analysis is bound clearly to commit SHA and PR target.
- [ ] Working tree and generated sources are controlled.
- [ ] JDK, build tool, plugins, and scanner are pinned or recorded.
- [ ] Dependencies are locked or have resolution metadata.
- [ ] Quality profile, rule set, and gate have clear revisions.
- [ ] Baseline/new-code definition is kept consistent.
- [ ] Source scope and exclusions have change history.

### Tests and Reports

- [ ] Test suites and test selections are recorded.
- [ ] Time/random-dependent tests are controlled.
- [ ] Flaky tests are tracked rather than retried to hide failures.
- [ ] Execution data belongs to the exact build and class files.
- [ ] Report paths are isolated per run/module.
- [ ] Old artifacts are never used without verifying metadata.
- [ ] Cache keys reflect inputs affecting outputs.

### Tasks and Results

- [ ] Task ID and analysis ID bind to the exact pipeline run.
- [ ] Gates are read only after server analysis completes.
- [ ] Old commit results are never used for new commits.
- [ ] Dynamic external data includes timestamp/version when possible.
- [ ] A manifest exists to compare two runs.

### Publishing Feedback

- [ ] Checks/comments/annotations have stable identifiers.
- [ ] Reruns update existing results instead of creating duplicates.
- [ ] Webhooks/events are handled idempotently.
- [ ] Late-arriving events do not overwrite newer results.
- [ ] Final status is published only when reliable gate results exist.
- [ ] Logs exist to trace root causes when results differ.

## 21. Long-Term Operational Principles

Stability does not mean results must be immutable. New source code, new rules, new policies, or new advisories can legitimately change results. What must be ensured is that every change traces back to a specific input or decision.

Manage toolchains, profiles, gates, baselines, and pipelines as versioned components. Maintain manifests for every analysis, track flaky tests, control caches, and isolate workspaces across parallel jobs. For dynamic data, record timestamps or snapshots to distinguish threat-intelligence updates from source changes.

At the publish step, use finding identities and upsert mechanisms so reruns neither create duplicate comments nor overwrite statuses from other commits. When two runs with identical inputs produce different results, compare manifests and investigate stage by stage before altering code or gate thresholds.

## 22. Conclusion

Keeping feedback stable when re-running the same code and configuration requires controlling both analysis inputs and result publishing. Commits, toolchains, dependencies, profiles, gates, baselines, tests, reports, and external data can all affect outcomes. Task IDs, analysis IDs, and finding identities must be accurately correlated to avoid misusing or duplicating feedback.

When results are reproducible, changes are recorded, and publishing is idempotent, developers can trust that feedback reflects the exact change under review. This makes continuous inspection a stable part of commit, pull request, and CI workflows rather than a daily source of noise.
