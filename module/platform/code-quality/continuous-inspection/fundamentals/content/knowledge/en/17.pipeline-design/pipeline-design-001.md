# Choosing Trigger Events: Commit, Pull Request, Main Branch, or Scheduled Inspection

A continuous inspection pipeline needs to run at the right time to detect issues early, provide feedback to the author, and protect the main branch. If it runs only at release time, bugs or vulnerabilities can persist across multiple PRs before being detected. If the entire heavy inspection suite runs for every event, CI duration and runner costs can grow to the point where the team starts ignoring results.

Good design typically combines multiple events: commits on a working branch for fast feedback, pull requests (PRs) to evaluate changes before merging, pushes to the main branch to verify post-merge state, and scheduled runs to thoroughly scan infrequently changed areas. Each event has a different goal, scope, and inspection depth. Results must be tied to the exact commit, use the right baseline, and ensure the Quality Gate is evaluated on complete data.

## Four Main Event Types

| Event | Trigger Timing | Primary Goal | Typical Checks Run |
|---|---|---|---|
| **Commit/push on a working branch** | Developer pushes a new commit to a feature branch. | Fast feedback so the author can fix issues early. | Build, relevant unit tests, lint, fast analysis, and checks on affected files. |
| **Pull request** | PR is opened, updated with commits, reopened, or marked ready for review. | Evaluate the entire change before merging and provide required status checks for the PR. | Tests scoped to the change, coverage, code analysis, new findings, and Quality Gate. |
| **Push to the main branch** | Commit is merged or pushed directly into main/develop per policy. | Verify the integrated snapshot and test interactions with the rest of the system. | Full build, integration/regression tests, main branch analysis, and branch-wide quality updates. |
| **Scheduled run** | Configured hourly/daily/weekly schedule. | Detect issues in infrequently changed code, run full checks, and track trends. | Full-repository scan, long-running tests, configuration/dependency checks, and backlog finding review. |

No single event replaces all the others. Commits provide early feedback; PRs establish a control point before merging; the main branch confirms the integrated state; and scheduled runs find issues that daily change flows may not touch.

## Choosing Events by Goal and Inspection Depth

Before configuring triggers, define the questions each run needs to answer:

- Does the developer receive build or test errors immediately after pushing?
- Does the PR introduce new critical bugs, vulnerabilities, or code smells?
- Do the test and coverage reports belong to the exact commit under review?
- Does the post-merge commit work properly alongside other changes on the main branch?
- Do modules untouched for weeks still pass full analysis?
- Have rules, dependencies, or scanner configurations changed such that results need re-evaluation?

Then select the appropriate level of inspection. A pipeline may use multiple stages or separate workflows, but naming, artifact storage, and status reporting must remain consistent so users understand the results.

## Triggering on Working Branch Commits

Push events on feature branches are usually suited for fast checks. The goal is to catch errors close to the time of change, while the developer still remembers the commit content and can fix them immediately.

Typically suitable steps:

- Check out the exact commit that was just pushed.
- Install dependencies and build the required parts.
- Run lint, format checks, or fast static checks.
- Run relevant unit tests or short-running test groups.
- Collect coverage if this pipeline is the report source used by a later step.
- Run fast code analysis or checks for critical rules.
- Return results to the commit so the developer can open logs and fix issues.

Not every push needs to run the entire integration test suite or multi-hour deep scans. Caching, test selection, and incremental builds can reduce runtime, provided test selection remains reliable. If changes affect shared libraries, build scripts, security configurations, or API contracts, the check scope must expand to dependent components.

### Edge Cases to Watch

- **Rapid consecutive commits:** older runs can be cancelled when a newer commit arrives, if old results are no longer useful. However, keep logs and statuses clear so results from an old SHA are not confused with the new SHA.
- **Multi-branch pushes:** trigger only branches covered by policy, such as feature branches and release branches; avoid accidentally running on archive or experimental branches.
- **Documentation-only commits:** expensive tests may be skipped if changes are purely documentation and do not affect configuration, scripts, or code generation. Path filters must still include shared files that can affect the build.
- **Commits modifying the pipeline or Quality Profile:** relevant configuration checks must run even when there are no ordinary source code changes.

A commit-only pipeline can miss errors that arise when multiple commits are combined. Therefore, branch push results do not replace PR results.

## Triggering When Creating or Updating a Pull Request

The PR is a critical control point because it aggregates the proposed changes and provides source/target branch context. The pipeline should run when:

- A PR is opened for the first time.
- A new commit is pushed to the source branch (synchronize/update).
- A PR is reopened after being closed.
- A PR transitions from draft to ready for review if full checks have not yet run.
- The target branch changes and the platform requires updating check results or mergeability.

For PRs, inspect the diff against the target branch, run appropriate tests, generate coverage reports, analyze new code, and evaluate the Quality Gate. Results should appear in the PR as status checks or easily accessible links, including pass/fail conditions and findings that need attention.

### Analyzing the Right Source and Target

A PR has at least two versions to distinguish: the latest commit on the source branch (head/source SHA) and the state of the target branch (target/base SHA). Some platforms also create a merge commit or synthetic merge ref to test merging. The scanner may require the source SHA, target branch, and merge base depending on its integration mechanism.

The pipeline should record:

- Repository and PR ID.
- Source branch and source/head SHA.
- Target branch and base SHA.
- Merge base or merge ref if used.
- Actual snapshot built/tested/analyzed.

Do not attach the results of a temporary merge commit to the source SHA without explanation. If the PR receives a new commit while the pipeline is running, the status of the old SHA is not sufficient to prove the new SHA passes the gate. The PR platform should mark old results as stale or require a rerun.

### Quality Gate on PRs

PR conditions typically focus on new code and mandatory pre-merge requirements:

| Condition | Example Evaluation |
|---|---|
| Required build and tests | Build succeeds; specified test groups ran and passed. |
| New bugs/vulnerabilities | No new findings at critical severity per policy. |
| New code coverage | Coverage meets calibrated threshold and report matches the commit. |
| Duplication | New code does not introduce duplication exceeding allowed limits. |
| Complexity | New functions exceeding thresholds must be reviewed or refactored per policy. |
| Analysis data | Scanner reads the correct source, SCM metadata, and required reports. |

Passing the gate does not replace code review. Reviewers still need to evaluate business logic, architecture, maintainability, and findings requiring manual verification. A failed gate must also clearly state which condition failed; it should not display only a generic message.

### PRs from Forks or Untrusted Sources

PRs may come from forks or contributors without trusted permissions in the repository. When running externally supplied code, the pipeline must treat it as executing untrusted content. Do not expose write-scoped secrets, deployment tokens, or sensitive credentials to jobs accessible by PR code. Use least-privilege tokens, isolated runners, and separate high-privilege steps into controlled trusted workflows.

If the scanner needs a token to submit results, use an integration mechanism designed for untrusted PRs or restrict credential permissions and scope. Do not rely on a privileged deploy or publish step simply because it comes after the test step in the same job. Access permissions must be determined by the trigger source and the trust level of the code being executed.

## Triggering on Changes to the Main Branch

After a PR is merged, the main branch holds a new integrated snapshot. A main branch pipeline confirms the final merge result and detects errors that appear only when changes combine with other code.

Typical steps include:

- Building the full project or relevant components.
- Running unit, integration, and regression tests per main branch policy.
- Verifying artifacts and coverage reports are tied to the merged commit.
- Running main branch analysis with full SCM history.
- Updating findings, metrics, and the Quality Gate of the main branch.
- Producing release artifacts or proceeding to deployment steps if allowed by the workflow.

This pipeline must use the exact post-merge commit on the main branch. Even if the PR had a green gate, if the merge produces a different outcome due to conflict resolution, merge strategy, or interactions with other commits, post-merge checks catch the issue before release.

### Avoiding Confusion Between PR Pipelines and Main Pipelines

The PR pipeline answers: "Is this change eligible to merge into the target branch?" The main pipeline answers: "Does the current post-integration snapshot build, test, and analyze successfully?"

Both runs can share caches or artifacts if the platform supports it and integrity is guaranteed, but each result must retain its exact SHA and purpose. Do not reuse a coverage report from an old source SHA for a new merge commit if the code content or scope differs.

Even if policy requires a PR to pass the gate before merging, the main branch still needs post-merge integration checks. If the main pipeline fails, notify the branch owner and follow a fast remediation process, especially when main is the deployment source.

## Scheduled Triggers

Scheduled scans complement change-based triggers. They can uncover issues in infrequently modified code, re-check the entire repository after rule/profile updates, or detect drift in dependencies and configurations.

Inspection schedules can be nightly, weekly, or at a cadence suited to risk and runtime. An illustrative schedule:

```yaml
# Platform-neutral pseudocode.
schedule:
  - cron: 0 2 * * 1-5
    timezone: UTC
    branch: main
    checks:
      - full-build
      - full-test-suite
      - full-code-analysis
      - dependency-and-configuration-review
```

This example only illustrates the idea of running during a weekday time window; actual cron syntax, timezone, and branch selection depend on the CI platform. Verify the timezone used by the scheduling service, as many systems default to UTC.

Scheduled tasks are typically suited for:

- Scanning the entire codebase and historical findings.
- Running longer integration or regression tests than the PR test suite.
- Analyzing dependencies, licenses, or security configurations per policy.
- Checking whether generated source stays synchronized with schemas/templates.
- Evaluating trends in coverage, duplication, complexity, and issue backlog.
- Testing new rules/profiles across the entire repository.

### Scheduled Runs Do Not Replace PR Checks

If scanning runs only nightly, a change could be merged and deployed before an issue is discovered. Scheduled runs should be a complementary detection layer, not the sole control point. Conversely, running only on PRs can miss older unmodified code or issues caused by external configuration/dependency changes.

When a scheduled run is missed, there should be a mechanism to detect that the last run is stale and trigger a catch-up run per policy. For long-running jobs, avoid launching overlapping scans on the same branch and same snapshot. Record the actual commit SHA so it is clear which version each scan evaluated.

## Combining Triggers into a Strategy

A typical design divides work by timing:

```text
Push commit to feature branch
  -> Fast build + lint + relevant unit tests
  -> Feedback to developer

Open/update pull request
  -> Inspect diff + tests + coverage + scanner
  -> Quality Gate for new code
  -> Required status check before merge

Push/merge to main
  -> Integration build + regression tests
  -> Main branch snapshot analysis
  -> Update quality state and artifacts

Scheduled run
  -> Full repository scan + long tests + drift checks
  -> Review legacy findings and trends
```

| Trigger | Typical Depth | Scope | Results to Store |
|---|---|---|---|
| Branch commit | Fast | Changes and related dependencies | Build/test logs, commit-level status. |
| PR | Thorough for the change | PR diff, new code, required tests | Coverage report, findings, Quality Gate, and PR/SHA status. |
| Main push | Integration/branch-wide | Merged snapshot | Integration tests, branch analysis, metrics, and artifacts. |
| Scheduled | Comprehensive | Entire repository or selected scope | Scheduled snapshot, legacy findings, trends, and drift reports. |

Steps can be shared via reusable workflows or pipeline templates to prevent configuration drift. However, trigger parameters, baselines, access permissions, and test levels must be passed explicitly for each event type.

## Combined Trigger Configuration Example

The snippet below is YAML pseudocode illustrating relationships between events. Actual field names and syntax vary across GitHub Actions, GitLab CI, Azure Pipelines, Jenkins, and other platforms.

```yaml
triggers:
  push:
    branches:
      - feature/*
      - main

  pull_request:
    actions:
      - opened
      - synchronize
      - reopened
      - ready_for_review

  schedule:
    - cron: 0 2 * * 1-5
      branch: main

workflows:
  feature_push:
    when: push_on_feature_branch
    steps:
      - checkout_exact_commit
      - build_changed_components
      - run_fast_tests
      - publish_commit_status

  pull_request_quality:
    when: pull_request_event
    steps:
      - checkout_source_and_target_history
      - build_and_run_required_tests
      - export_coverage_report
      - run_code_analysis_for_pull_request
      - evaluate_quality_gate
      - publish_required_pr_status

  main_validation:
    when: push_on_main
    steps:
      - checkout_merged_commit
      - run_integration_and_regression_tests
      - run_main_branch_analysis
      - publish_main_branch_quality

  scheduled_audit:
    when: scheduled_event
    steps:
      - checkout_latest_main
      - run_full_test_suite
      - run_full_repository_analysis
      - publish_legacy_and_trend_report
```

In an actual configuration, explicitly declare how feature branches and main are distinguished, which event payload provides PR source/target, how Git history is fetched, token permissions, and where artifacts are stored. Do not copy pseudocode directly into a pipeline without checking the target platform's documentation.

## Safe Branch Selection and Path Filtering

Branch filters prevent pipelines from running on unrelated branches, but must ensure every branch that can contribute code to main is checked according to policy. Determine:

- Which feature branches need fast checks.
- Whether release/hotfix branches need PR-equivalent gates.
- Which main branch is the official source for analysis and release.
- Which check types experimental or archive branches may skip.
- Whether release tags need a pipeline to validate artifacts and run a final scan.

Path filters can reduce runs when a PR modifies only documentation or an unrelated area. However, do not skip quality checks when wide-impact files change, such as:

- Build scripts, package manifests, and lockfiles.
- CI workflows, reusable pipelines, and scanner configurations.
- Quality Profiles, rule sets, exclusion patterns, and Quality Gate policies.
- Shared libraries, API schemas, generated-code templates, and code generators.
- Deployment scripts, security configurations, and dependency management files.

If a path filter skips an entire required workflow, the PR might lack a required status check or be merged without passing the gate. Provide a clear status for non-applicable cases, and ensure branch protection does not mistakenly treat a missing status as acceptable.

## Avoiding Duplicate Runs and Managing Concurrent Executions

A single commit can generate both a push event and a PR update event, causing two pipelines to run simultaneously. Optimize by:

- Running fast checks on branch pushes and full checks on PRs.
- Using dependency/build caches keyed by lockfiles and environment.
- Cancelling older runs on the same PR when a new commit arrives, if old results are no longer needed.
- Limiting concurrency on scheduled scans to avoid overlapping runs on the same branch.
- Splitting independent jobs such as unit tests and static analysis to run in parallel.
- Storing artifacts by run ID and commit SHA so runs do not overwrite each other's reports.

Do not use cancellation mechanisms in a way that drops required status checks for the latest commit. If a run is cancelled, its status should show cancelled/superseded; old results must never be displayed as current results.

## Ensuring Analysis Data Matches the Event

A pipeline can be green while its quality results are untrustworthy if the scanner analyzes the wrong commit or lacks required data. For every trigger, verify:

- The source SHA matches the commit specified by the event.
- The PR has the right target branch and base SHA.
- Git history is sufficient to determine the merge base and blame if required by the scanner.
- Build/test/coverage reports are produced from the same snapshot or have a verified artifact relationship.
- The scanner reads the right project key, branch, files, and Quality Profile.
- Gate results are reported back to the right commit/PR.
- Stale reports are not reused for a new commit.

For scheduled scans, record the exact branch SHA at the time the job actually checks out code. If the branch advances while the job is queued, the report must indicate the exact snapshot scanned rather than only the branch name.

## Distinguishing Pipeline Errors from Code Quality Failures

The pipeline must report status details clearly enough for recipients to know what action to take:

| Status | Meaning | Next Action |
|---|---|---|
| Build/test failed | Code or environment failed to complete build/test. | Inspect logs to determine whether it is a product, test, or infrastructure issue. |
| Analysis failed | Scanner did not complete or did not analyze the proper scope. | Check tokens, configuration, SCM data, files, and scanner logs. |
| Report missing/invalid | Required test/coverage report is absent or unreadable. | Fix report generation, transfer, or ingestion; do not interpret it as metric 0. |
| Quality Gate failed | Data is valid, but one or more quality conditions were not met. | Open specific findings and metrics, fix them, or request an exception per policy. |
| Cancelled/superseded | Run was cancelled or replaced by a newer commit. | Use the result from the latest run on the current SHA. |
| Passed | Required workflow conditions and gate passed. | Proceed with review or the next workflow step. |

Do not turn a scanner error or missing coverage report into a Quality Gate pass. Missing data must be surfaced separately or fail the pipeline per policy. This prevents a green pipeline from creating a false sense of security.

## Monitoring Trigger Strategy Effectiveness

After rollout, the team should evaluate whether triggers provide timely and appropriately scoped feedback. Useful metrics include:

- Time from push to first feedback.
- Wait time for the Quality Gate on PRs.
- Percentage of PRs with complete status checks and valid reports.
- Pipeline failure rates broken down by code, tests, scanner, data, or infrastructure.
- Number of duplicate runs, runner duration, and CI cost.
- Number of new findings caught pre-merge versus post-merge.
- Number of legacy issues discovered only during scheduled scans.
- Age of the most recent full-repository scan.
- Percentage of scheduled runs missed or incomplete.

Do not optimize pipeline duration by removing critical safeguards. Identify time-consuming steps with low value, improve caching, or distribute tests; then monitor whether escaped defects increase. If scheduled scans repeatedly uncover severe long-standing issues, consider adding corresponding rules to the PR pipeline or improving test data.

## Trigger Design Checklist

- [ ] Commit pushes run necessary fast checks and report results against the exact SHA.
- [ ] PRs trigger on open, update, reopen, and ready-for-review per policy.
- [ ] PR analysis has the appropriate source SHA, target branch, and base SHA/merge base.
- [ ] Quality Gate is reported as a required status check before merge.
- [ ] The main branch runs post-merge integration checks on the exact merged commit.
- [ ] Scheduled scans have a clear schedule, timezone, branch, and scope.
- [ ] Scheduled runs complement PR checks rather than replacing pre-merge checks.
- [ ] Branch/path filters do not skip pipeline, dependency, or quality configuration changes.
- [ ] PRs from forks run in an environment that does not expose secrets or write permissions.
- [ ] Test/coverage artifacts are transferred and tied to the exact run/commit.
- [ ] Cancelled or superseded runs are not treated as current results.
- [ ] Test failures, scanner errors, missing reports, and Quality Gate failures are clearly distinguished.
- [ ] Ownership is assigned for failed or overdue scheduled scans.
- [ ] Trigger effectiveness is tracked via feedback latency, completeness, and escaped defects.

Choosing trigger events is a decision about the timing and purpose of each inspection layer. Commits enable fast feedback, PRs protect changes before merging, the main branch validates integrated snapshots, and scheduled runs perform comprehensive audits. When each trigger uses the right scope, exact commit, complete data, and clear statuses, the pipeline can deliver fast feedback while maintaining deep, trustworthy checks across the entire repository.
