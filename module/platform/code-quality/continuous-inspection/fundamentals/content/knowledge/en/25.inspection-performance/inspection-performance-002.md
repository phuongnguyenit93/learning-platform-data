# Separating Fast and Deep Steps by Feedback Purpose

## 1. Why Split Inspection into Multiple Stages?

Continuous inspection can run many kinds of checks: static analysis, testing, coverage, duplication, complexity, dependency analysis, and quality gate evaluation. If every check runs in full after every commit a developer pushes, feedback time can drag on. Developers end up waiting a long time just to learn about syntax errors, test failures, or a simple finding in the code they just edited.

Conversely, if only a very fast subset of checks runs at all times, the team risks missing issues involving the entire repository, dependencies, architecture, or cross-module interactions. A PR might pass while a release build remains insufficiently verified.

The right approach is to organize inspection by feedback purpose and decision point:

- **Fast feedback:** detect issues early that can be identified within the change scope, returning results quickly so developers can fix them immediately.
- **Deep inspection:** perform broader and deeper checks that may take longer, consume more resources, and serve main branch integration, scheduled runs, or releases.

Splitting stages does not mean lowering quality requirements. Each stage needs a clear scope, mandatory criteria, and explicit results. Checks critical to merge or release decisions must run at the appropriate point before those decisions are accepted.

## 2. Distinguishing Feedback Purpose from Inspection Depth

Do not categorize jobs solely by names like lint, test, or scan. Start from the question that the feedback recipient needs answered.

| Recipient and Timing | Question to Answer | Appropriate Checks |
|---|---|---|
| Developer on save or commit | Are there any obvious errors in what was just edited? | Formatter, fast lint, selective compile/checks |
| Reviewer when opening a PR | Does the change introduce new errors or policy violations? | Changed-scope analysis, unit tests, new-code gate |
| Maintainer when merging to main | Does integration degrade overall branch quality? | Full build/test, full analysis, main gate |
| Team on a scheduled cadence | What technical debt or risks exist across the system? | Full scan, integration tests, trends, and dependency review |
| Release owner before release | Does this artifact have sufficient evidence to ship? | Release build, required test suites, security/dependency scans, and gate |

The same check may appear in multiple stages with different configurations. For example, fast unit tests run on affected modules in a PR, then all unit tests and integration tests run on main. What matters is that recipients know what scope the result represents.

## 3. Fast Feedback: Early and Focused Checks

Fast feedback prioritizes the time from when a developer submits a change until they receive actionable results.

A fast step typically has these characteristics:

- Scope limited to new code, changed files, or affected modules.
- Uses tools with low startup and execution overhead.
- Leverages verified dependency/build caches.
- Runs independent tasks in parallel.
- Prioritizes immediately fixable issues: compilation, formatting, linting, test failures, and severe new findings.
- Returns concise results pinpointing the file, rule, test, or gate condition.
- Does not wait on reports unrelated to the current decision.

For example, when a PR only modifies the `order` module, the pipeline can compile that module along with its needed dependencies, run relevant unit tests, and analyze new source code. However, if `order` changes a public API used by the `payment` module, the pipeline must also check `payment` or its corresponding contract tests.

Fast feedback is only useful if the selected scope still covers the risks that could arise from the change. Choosing too narrow a scope creates an illusion of speed without reliability.

## 4. Deep Inspection: Broad and Thorough Checks

Deep inspection aims to catch issues that fast steps may miss due to scope or time budgets.

A deep pass may include:

- Building the entire repository or all release targets.
- Unit tests and integration/contract tests across multiple modules.
- Static analysis of all source code within project scope.
- Evaluating coverage, duplication, and complexity per module as well as project-wide.
- Dependency, license, and vulnerability analysis.
- Checking configuration, generated code, and rarely changed components.
- Evaluating trends against baselines.
- Checking product-level results and quality gates.

Deep inspection usually runs on merge to main, on a nightly/weekly schedule, before a release, or when major toolchain/profile changes occur. Tasks can run in parallel, but all results must be aggregated before publishing the final status.

Do not use an old deep scan to substitute for checks on a new release commit. Results must be tied to the exact commit, dependency resolution, and configuration of the artifact about to be released.

## 5. Comparing Fast and Deep Inspection

| Criterion | Fast Feedback | Deep Inspection |
|---|---|---|
| Goal | Fix errors early in the review loop | Comprehensively assess quality and risk |
| Scope | Changed files, affected modules, new code | Entire project or release scope |
| Depth | Fast, actionable checks | Diverse scans/tests and broad analysis |
| Time | Short budget, ideally a few minutes | Can run longer depending on the project |
| Resources | Bounded to serve many concurrent PRs | Can use larger workers or dedicated schedules |
| Timing | Local, commit, PR | Main, scheduled, release |
| Output | Early feedback and PR status | Complete evidence, trends, and release decisions |
| Primary risk | Missing impacts outside the change scope | High cost, delayed feedback |
| Risk mitigation | Affected-module mapping and mandatory policies | Exact commit binding, complete reports, and gates |

There is no universal time target for every organization. Feedback budgets must be measured against actual runtime, repository size, test types, and team needs.

## 6. Choosing Which Checks Belong in Each Stage

One design approach is to classify checks by cost and necessity.

| Check | Local/Commit | PR Fast | Main/Deep | Release |
|---|---:|---:|---:|---:|
| Fast format/lint | Yes | Yes | Optional | Optional |
| Compile/compile affected modules | Yes | Yes | Yes | Yes |
| Selective unit tests | Optional | Yes | Yes | Yes |
| Full-repository unit tests | Not necessarily | Time-permitting | Yes | Yes |
| New-code static analysis | Optional | Yes | Yes | Yes |
| Full-project static analysis | Not necessarily | Project-dependent | Yes | Yes |
| Coverage report | Optional | New code/affected | Full project | Per policy |
| Integration/contract tests | Selective | Risk-based | Yes | Yes |
| Dependency vulnerability scan | Can use cache | Policy-appropriate scan | Full scan | Fresh scan |
| License/policy review | Not necessarily | When dependencies change | Periodic | Per policy |
| Architecture/expensive checks | Not necessarily | Selective if needed | Optional | Risk-based |
| Quality gate | Local advisory | Required PR gate | Main gate | Release gate |

This table is a suggested allocation, not a rigid rule. For instance, a payment-processing project may require certain integration/security checks to run directly on PRs due to high risk. A small project might run nearly all tests in PRs while still meeting its time budget.

## 7. Defining Feedback Time Budgets

A pipeline should have time targets by feedback type rather than just a single overall timeout.

Illustrative budget example:

| Stage | Illustrative Internal Target | Meaning |
|---|---|---|
| Local lint/format | Under 30 seconds | Immediate feedback while editing |
| PR quick checks | 3–8 minutes | Developers can address issues within the review cycle |
| PR full required checks | 10–20 minutes | Sufficient evidence for merge decisions |
| Main deep suite | 20–60 minutes | Broad integration verification |
| Nightly full inspection | Within scheduled run window | Covers the entire repository |
| Release validation | Per release requirements | Verifies the specific artifact |

These numbers are examples for setting targets. Measure the median, p90, and p95 of your actual pipeline. A pipeline with a 5-minute median but a 35-minute p95 still leaves many developers waiting too long.

### 7.1. Measure the Right Time Categories

Distinguish between:

- Queue time: time spent waiting for a runner or worker.
- Checkout/setup time: time spent preparing the environment.
- Build/test time: time spent building and testing.
- Scanner time: client-side analysis time.
- Server processing time: time spent by the server processing the task.
- Gate wait time: time spent waiting for the final status.
- Publish time: time spent updating the PR/dashboard.
- End-to-end feedback time: from trigger to when the user receives the result.

If you only measure total duration, it is hard to know whether to optimize runner capacity, build, scanner, or server queue.

## 8. Designing Pipelines by Feedback Tiers

A reference flow:

~~~mermaid
flowchart TD
    A[Developer pushes commit] --> B[Fast checks]
    B --> C{Fast checks pass?}
    C -->|No| D[Immediate feedback on PR]
    C -->|Yes| E[Required PR analysis and gate]
    E --> F{PR gate pass?}
    F -->|No| D
    F -->|Yes| G[Merge to main]
    G --> H[Deep build and full tests]
    H --> I[Full static/dependency analysis]
    I --> J[Quality gate and evidence]
    J --> K[Scheduled trends / release validation]
~~~

Some pipelines may combine fast checks with required PR analysis. Others run compile, test, and scan in parallel. The diagram illustrates the logical flow; actual dependencies must be defined according to the build tool and CI provider.

Principles:

1. Run cheap, high-signal checks first.
2. Do not wait for a deep job to report syntax errors or obvious unit test failures.
3. Allow merging only when required checks for the current commit have completed.
4. After merging, run full inspection on main to catch issues outside the PR scope.
5. Before release, re-verify the exact artifact and dependency state to be shipped.
6. Store per-stage results with commit and run identifiers.

## 9. Scoping PRs Using Changed Files and the Dependency Graph

Changed-file analysis can significantly reduce runtime, but the list of modified files is not enough to identify every module that needs checking.

Examples:

- Editing implementation in the `catalog` module: run `catalog` tests and affected callers.
- Editing an API in `common`: check all dependent modules.
- Editing build conventions or plugin versions: a broader or repository-wide build/test may be needed.
- Editing a quality profile or scanner config: evaluate the scope of projects using that profile.
- Editing a shared schema or generated contract: run modules that produce and consume the schema.

A sound affected-module mechanism needs to combine:

- Git diff to identify changed files.
- Build graph to know inter-module dependencies.
- API/contract ownership to identify callers.
- Change type (source, test, build config, dependency, policy).
- Risk rules for critical modules.

Do not run tests only in directories with file diffs if a change can affect other modules.

## 10. Changed-Code Analysis vs. Full Analysis

Some platforms support new-code analysis or incremental analysis. Understand the exact semantics:

- Changed-code analysis may focus on new files/lines or PR scope.
- Incremental analysis may reuse prior data or analyze only changed parts according to the scanner's mechanism.
- Full analysis scans the entire configured source scope.
- A new-code quality gate evaluates conditions on new code relative to a defined baseline.

These modes are not equivalent. A new-code gate does not prove the entire codebase is free of legacy issues. Nor does an incremental scan necessarily serve the same purpose as a full scan.

Explicitly label the analysis type in the check name or report metadata. For example: `PR / New Code`, `Main / Full Analysis`, `Nightly / Dependency Audit`. Readers need to know the scope before interpreting results.

## 11. Keeping Quality Gates Aligned with Each Stage's Purpose

Fast and deep inspection may have different gate conditions, but the policy must be clear.

### 11.1. PR Gate

A PR gate usually focuses on the quality of new changes:

- No new blocker/critical issues introduced per policy.
- New-code coverage meets the threshold.
- No severe vulnerabilities introduced.
- No regressions exceeding duplication or maintainability thresholds.
- Required tests completed.

Actual conditions depend on the product and risk level. The gate must be bound to the exact commit SHA and exact analysis.

### 11.2. Main Gate

The main gate can check full analysis and ensure the integration branch maintains overall standards. If an issue is found outside the PR, classify whether it is a new regression, a historical issue, or a profile/baseline change.

### 11.3. Release Gate

The release gate verifies that a specific artifact has all mandatory evidence: build, tests, full analysis, dependency/security scans, and required approvals. Do not rely on an old PR result if the artifact or dependency resolution changed afterward.

### 11.4. Deep Scans Must Not Silently Replace PR Checks

If a PR gate passes yet a nightly deep scan catches a new issue, there must be a triage process to determine impact. If that issue is a mandatory condition blocking merge/release, the policy must state clearly at which stage it is evaluated.

Do not let users assume a passed check represents check types the pipeline did not actually run.

## 12. Parallelism: Controlled Concurrent Execution

Independent steps can run in parallel to shorten duration:

- Compile independent modules.
- Run unit tests per module.
- Run static analysis and dependency scans once inputs are ready.
- Generate test and coverage reports per module.

However, synchronization points must be defined:

- Aggregate coverage must wait for all required reports.
- The quality gate must wait for server analysis to finish.
- The release decision must wait for all required checks.
- Do not let multiple jobs write to the same report path.
- Each job must have its own workspace/artifacts.

Excessive parallelism can actually increase duration due to CPU, memory, disk I/O, or database contention. Measure per-job and per-runner timings before increasing concurrency.

## 13. Caching to Reduce Time Without Stale Data

Caching can reduce dependency download, compilation, and scanner startup overhead. However, cache keys must reflect inputs that affect the output.

Examples:

- Dependency cache: keyed by lockfile, repository, and platform.
- Build cache: keyed by source, compiler, plugins, toolchain, and build config.
- Test result cache: keyed by input/task semantics of the build tool.
- Scanner cache: according to scanner mechanism and version.

Do not reuse coverage reports or analysis outputs merely because the files still exist. Reports must be bound to the corresponding commit, test execution, and binaries.

### 13.1. A Cache Miss Is Not Always an Error

A cache miss slows down the pipeline, yet execution can normally proceed. A wrong cache hit can produce inaccurate results. Prioritize correctness and reproducibility; optimize caching only after inputs and outputs are clearly defined.

### 13.2. Measure Cache Hit Rate Alongside Duration

Track cache hit rate, download time, restore time, and task execution time. If restoring a cache takes longer than rebuilding, adjust cache size or scope.

## 14. Scheduling Deep Inspection

Not every deep check needs to run after every commit. Multiple cadences can be used:

| Cadence | Goal | Example |
|---|---|---|
| Every PR | Control change risk | New-code scan, affected tests |
| Every merge to main | Confirm integration state | Full unit tests, full analysis |
| Nightly | Find issues across the repository | Full scan, dependency scan, integration suite |
| Weekly | Track trends and technical debt | Duplication, complexity, stale findings |
| Before release | Verify the artifact to be shipped | Release build, full tests, fresh security scan |
| On toolchain/profile change | Assess policy impact | Re-scan representative projects or all per plan |

Schedules must reflect risk and rate of change. For dependency vulnerabilities, cadence must be frequent enough to catch new advisories; do not rely solely on weekly scans if policy requires faster response.

## 15. Prioritizing by Risk Rather Than Runtime Alone

Fast checks should prioritize high-probability, low-fix-cost issues. However, critical security or safety checks may need to run even when they take time.

One classification scheme:

- **Critical, immediate feedback:** compile failures, clear unit test failures, secret exposure, policy-threshold vulnerabilities.
- **High, usually in PR:** severe static findings on changed code, relevant contract tests, new-code coverage.
- **Medium, can be deep if non-blocking for merge:** full duplication scan, full complexity trends, long integration suites.
- **Long-running governance:** license reviews, architecture trends, full historical debt analysis.

These are only examples. Decisions on which checks go into PRs should be grounded in your threat model, domain, and release requirements.

## 16. Do Not Turn the Fast Lane into a Control Bypass

A two-tier pipeline is easily misused if the fast lane permits merging while mandatory deep checks have not yet run.

Define rules for:

- Which checks are required before merge.
- Which checks are informational only.
- Which deep checks are mandatory before release.
- Conditions allowing exceptions and who approves them.
- The handling workflow if a deep scan finds a blocker after merge.
- Whether to pause a release or open an incident.

If a deep scan is mandatory before release, the release gate must block release while the deep scan is incomplete. Never allow a pending status to be interpreted as a pass.

## 17. Avoiding Duplicate Work Between Tiers

Fast and deep tiers may share tools without needing to re-run everything identically.

Ways to optimize:

- Run fast lint on changed files, full lint on main.
- Use affected-module test selection in PRs, full suite on main.
- Run new-code analysis in PRs, full project analysis periodically.
- Reuse dependency download caches while resolving dependencies per the exact lockfile.
- Use the same rule/profile version when comparing results.
- Store fast and deep reports by analysis type so they do not overwrite each other.

However, do not skip full analysis just because individual files were analyzed in PRs. Unchanged modules can still develop issues due to new rules, new dependency advisories, or scanner configuration changes.

## 18. Example Pipeline for a Multi-Module Java Project

Suppose a repository has `common`, `catalog`, `order`, and `payment`.

A PR only modifies `order` logic:

1. Identify changed files and the `order` module.
2. Compute the dependency closure to build `common` if `order` needs it.
3. Run compile and unit tests for `order` and affected modules.
4. Generate JUnit XML and coverage reports for the executed tests.
5. Analyze new code in `order` and evaluate the PR gate.
6. Update the PR check when analysis completes.
7. After merge, run a full reactor build/test on main.
8. Run full analysis for all four modules.
9. Run the integration suite, dependency scan, and trends nightly.
10. Before release, build the release artifact and run required release validation.

If the PR modifies a public API in `common`, affected-module logic must include `catalog`, `order`, and `payment` if they depend on that API. Relying only on directories with diffs will miss callers.

## 19. Managing Asynchronous State and Timeouts

The scanner server may process analyses asynchronously. The fast lane should not keep runners waiting indefinitely.

Requirements:

- Save the task ID and commit SHA after submission.
- Use polling with backoff or webhooks depending on platform capabilities.
- Set separate timeouts for submit, server processing, and gate retrieval.
- Distinguish task pending, task failed, and gate failed.
- Do not submit a new analysis solely because polling timed out.
- When the PR budget expires, transition the check status to pending/error per policy and allow the system to keep tracking the task without reporting a false pass.

If a required PR check needs the final gate, the pipeline must wait or remain pending until a result arrives. Never use timeouts to automatically convert unknown results into passed.

## 20. Measuring the Effectiveness of a Two-Tier Model

After rollout, measure both speed and issue-detection capability.

Suggested metrics:

| Metric | Meaning |
|---|---|
| Time to first feedback | Time from trigger to first feedback |
| PR required-check duration | Time to complete mandatory checks |
| p50/p90/p95 pipeline duration | Actual execution time distribution |
| Queue wait | Time spent waiting for runner/worker |
| Fast-lane failure rate | Rate at which fast checks detect errors |
| Deep-only finding rate | Rate of issues caught only in deep scans |
| Escaped defect rate | Issues found after merge/release |
| Cache hit rate | Rate at which tasks get valid cached data |
| Flaky test rate | Rate of unstable tests |
| Analysis timeout rate | Rate of tasks failing to finish within budget |
| Resource utilization | CPU, memory, disk, and worker usage |

If the deep-only finding rate is high for errors that should have been caught before merge, revisit fast scope or rule selection. If the fast lane takes significant time while catching few valuable issues, optimize ordering and scope.

## 21. Diagnosing a Slow Pipeline

When the PR pipeline is slow, inspect each stage:

1. High queue time: lack of runners, concurrency limits, or resource usage schedules.
2. Slow checkout/setup: dependency fetch, container pulls, or workspace provisioning.
3. Slow compile: build graph, incremental compile, compiler cache.
4. Slow unit tests: test selection, flaky tests, fixtures, or parallelism.
5. Slow scanner: overly broad scope, server queue, rule profile, or upload size.
6. Slow gate wait: server processing or polling interval.
7. Slow publish: API rate limits or too many annotations.

Do not optimize by intuition. Use per-stage timing data, compare p50/p90, and target the highest-impact bottleneck.

### 21.1. When Deep Scans Overload the Server

Stagger schedules by project or module group, limit concurrency, and prioritize release/PR jobs per policy. Avoid scheduling all repositories to run full scans at the exact same time if the server queue lacks capacity.

### 21.2. When the Fast Lane Is Still Slow

Check whether the fast lane is accidentally running full tests, full dependency resolution, or full scanner scope. Verify that changed-module detection is accurate and report aggregation is not waiting on unrelated tasks.

## 22. Managing Profile, Rule, and Toolchain Changes

When upgrading scanner versions or changing quality profiles, results can change even when source code does not. Decide whether such changes roll out to the fast lane, deep lane, or both.

A safe process:

- Test the new profile/toolchain on representative projects.
- Run deep analysis to measure changes in findings and duration.
- Identify which rules impact the PR gate.
- Notify the team before the new policy takes effect.
- Record the revision in analysis metadata.
- Roll out synchronously at clear milestones.
- Retain rollback capability when needed.

Do not let the PR fast lane and main deep lane silently run two different rule sets without recording it. If a phased rollout is needed, the dashboard must show which policy version applies.

## 23. Example: Balancing Speed and Depth Over a Week

A team might organize its inspection cadence as follows:

| Timing | Checks | Purpose |
|---|---|---|
| Every local save/commit | Format, lint, very fast tests | Fix errors immediately on the workstation |
| Every PR | Affected tests, new-code scan, PR gate | Review/merge decision |
| Every merge to main | Full build, full unit tests, full analysis | Integration verification |
| Nightly | Integration tests, dependency scan, full trends | System-wide issue detection |
| Before release | Release artifact validation, fresh scan, release gate | Release decision |

If a critical vulnerability or multi-module issue is discovered, the team can trigger an out-of-band deep scan. Scheduled cadences should not block rapid response to emerging risks.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running the full suite after every tiny change | Long PR feedback, overloaded runners | Use affected scope and scheduled deep suites |
| Running only fast checks without full scans | Misses issues outside PR scope | Schedule full analysis and release validation |
| Selecting modules only by file diff | Misses dependent modules | Use dependency graph and contract impact |
| Calling an incremental scan a full scan | Readers misinterpret scope | Label analysis mode and scope explicitly |
| Allowing merges while mandatory deep checks are pending | Merge decision lacks evidence | Required checks and branch protection |
| Reusing old deep results for a new release | Results do not belong to the artifact shipping | Re-analyze the exact release commit/artifact |
| Caching reports without commit binding | Coverage/findings from wrong snapshot | Bind reports to run, SHA, and binary |
| Increasing parallelism without measuring resources | CPU/memory contention, duration increases | Measure bottlenecks and bound workers |
| Treating polling timeout as pass | Unknown gate treated as passed | Keep pending/error per policy |
| Overloading fast lane with unnecessary checks | Fails fast-feedback goal | Order by cost and value |
| Silently running different policies in two lanes | Results hard to explain | Version profiles and gates |
| Measuring only total time | Bottleneck unknown | Measure per stage and percentiles |

## 25. Fast and Deep Inspection Design Checklist

### Purpose and Scope

- [ ] Each stage has a clear recipient and feedback question.
- [ ] Fast scope relies on changed files and the affected-module graph.
- [ ] Deep scope covers the entire project or required release scope.
- [ ] New-code analysis and full analysis are clearly distinguished.
- [ ] Mandatory checks are tied to merge/release decisions.

### Pipeline and Policy

- [ ] Fast checks and deep checks follow a sensible order.
- [ ] Required PR gate is bound to the exact commit SHA.
- [ ] Main/deep gate has a clear scope.
- [ ] Release validation runs on the exact artifact.
- [ ] Pending/timeout is never treated as pass.
- [ ] Exceptions have an owner, reason, and expiration.

### Performance and Resources

- [ ] Time budgets exist per stage.
- [ ] Queue, build, test, scanner, server, and publish times are tracked.
- [ ] Parallelism does not cause report overwrites.
- [ ] Cache keys reflect necessary inputs.
- [ ] Full scans are scheduled according to capacity.
- [ ] p50/p90/p95 and flaky rates are monitored.

### Reliability and Traceability

- [ ] Every report is bound to commit, run ID, and analysis ID.
- [ ] Profile/rule/gate revisions are recorded.
- [ ] Artifacts/reports are not reused across wrong commits.
- [ ] Deep-only findings are analyzed to improve fast scope.
- [ ] A process exists for handling severe issues found after merge.

## 26. Long-Term Operating Principles

Fast feedback and deep inspection are two parts of the same quality control system. The fast lane helps developers fix issues while changes are small; the deep lane detects broader risks and provides evidence for the main branch, trends, and releases.

Periodically compare findings caught in PRs with findings that only appear in deep scans. Use this data to tune affected-module logic, test selection, and check ordering. Monitor feedback times, timeout rates, flaky tests, and resources to avoid optimizing one stage at the cost of slowing down the whole pipeline.

When adding a new module or check type, determine the appropriate stage, when it becomes mandatory, and who is responsible for acting on the results. Clearly state the analysis scope so readers do not mistake a fast check for evidence of a full inspection.

## 27. Conclusion

Separating fast and deep steps enables continuous inspection to deliver timely feedback while maintaining necessary coverage. Fast feedback focuses on changes and issues requiring immediate action; deep inspection checks more broadly on main, on schedule, or before release. Each step needs its own scope, time budget, required conditions, and metadata.

A reliable design combines affected-module analysis, new-code gates, full scans, test selection, controlled caching, appropriate parallelism, and release validation. Measure duration by stage, monitor issues caught only by deep scans, and adjust fast scope based on evidence. As a result, developers receive early feedback while the organization maintains deep, traceable quality inspection.
