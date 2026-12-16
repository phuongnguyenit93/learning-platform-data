# Distinguishing Passed, Skipped, Not Run, and No Result Checks

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate continuous code quality inspection into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. On a PR, each check's status tells reviewers which checks ran, which passed, and which conditions remain unverified. However, the states **Passed**, **Skipped**, **Not run**, and **No result** carry distinct meanings.

A PR might display green even though a job never triggered due to a condition; a job might be intentionally skipped because the change type did not require it; a job might have run yet failed to report its status back to the platform; or a Passed check might belong to an older commit before the latest push. If a team lumps all these scenarios together as "no errors," merge policy may let changes through without adequate evidence.

This lesson helps you interpret check statuses accurately on PRs and branches, separate execution state from quality outcome, understand how required checks affect merging, handle skipped or missing-result checks, and design traceable notifications and investigation procedures.

## 1. Why must check statuses be understood accurately?

A check on a PR can represent many kinds of work:

- Build and compilation.
- Unit tests or integration tests.
- Linting and static analysis.
- Coverage reports.
- Security and dependency scans.
- Continuous inspection and Quality Gates.
- Migration, API compatibility, or policy checks.
- Manual verification steps or approvals.

Each check has its own lifecycle. A job queued has not run yet; an in-progress job has no conclusion yet; a finished job may have been skipped by a condition; a finished job may fail to publish its status; or a check may hold results from a different revision.

Check status is a process signal. To conclude code meets quality standards, you must know which checks actually executed, what evidence was produced, and whether the outcome applies to the commit under review.

### 1.1. Four questions to keep separate

When looking at a PR, answer each separately:

1. **Was it scheduled?** Did the workflow or job trigger for this event and branch?
2. **Did it actually run?** Did the job execute, or was it skipped, canceled, or never picked up by a runner?
3. **Is there a result?** Did the platform receive a final conclusion/status?
4. **Did the result pass?** Does valid evidence satisfy policy and the quality gate?

A "green" answer is only meaningful when you know it reflects the right check, revision, and mandatory conditions. Never infer "verified" solely from the absence of red errors.

### 1.2. Execution status differs from quality result

Many CI systems separate execution state from final verdict. Field names vary, but typically two concepts exist:

- **Status:** whether the check is queued, in progress, or completed.
- **Conclusion/result:** upon completion, whether it is success, failure, skipped, cancelled, neutral, or equivalent.

For instance, a job may have status completed with conclusion skipped. That means the system finished handling the job without executing its inspection commands. It is not synonymous with a successful verification run.

## 2. Common statuses

Display names and merge handling can vary between Git hosting and CI providers. The table below describes general operational meanings; cross-check with your actual platform.

| Status | Meaning | Does it provide completed check evidence? |
|---|---|---|
| **Passed / Success** | Check ran or was validly confirmed and met conditions | Yes, if report and revision are valid |
| **Failed / Failure** | Check finished, but verification failed or job errored | Has a failure result |
| **Skipped** | Job/check was recognized but did not execute due to a condition or skip policy | No evidence from the skipped check portion |
| **Not run** | No execution was scheduled or no matching job existed for that event | No |
| **Pending / Queued** | Check is waiting for a runner or waiting to start | Not yet |
| **In progress** | Job is currently executing | No final result yet |
| **No result / Missing status** | Expected final conclusion/status never arrived at the PR | Cannot conclude |
| **Cancelled** | Run was canceled before finishing | Incomplete result |
| **Timed out** | Job or wait step exceeded time limit | Incomplete result |
| **Neutral / Neutralized** | Platform recorded a non-pass/fail outcome per its conventions | Must inspect policy and reason |
| **Not applicable** | Check does not apply to the verified scope | Valid only with explicit rationale and policy |

Do not map colors or status names from one platform onto another without checking semantics. One provider may treat neutral as a non-blocking conclusion; another may handle skipped checks under specific required-check settings.

## 3. Passed: check completed and met conditions

Passed or Success generally means a check completed and detected no failing condition under its logic. However, this state is trustworthy only if the check actually performed the intended work on the right revision.

### 3.1. What must a Passed check have?

Depending on the check type, evidence may include:

- Build output generated from the current commit.
- Test reports containing mandatory test suites and valid outcomes.
- Coverage reports produced from tests of the same revision.
- Scanner analysis of the right project, branch, and commit.
- Analysis server completion and published metrics.
- Quality Gate result belonging to the current analysis.
- Policy checks using the right configuration and data.

A job that merely runs echo success and exits 0 does not prove builds, tests, or inspections ran. CI may mark the job Passed, yet the job's content fails to meet control objectives.

### 3.2. Build Passed is not Quality Gate Passed

For example:

- **Gradle check Passed:** tasks wired into check passed per build configuration.
- **Maven verify Passed:** plugin goals bound to lifecycle phases succeeded without failing the build.
- **Scanner upload Passed:** data was transmitted successfully.
- **Server Quality Gate Passed:** server analysis finished and quality gate conditions were met.

These are distinct outcomes. A PR can have a green build while the Quality Gate has not run; or the build succeeds while the Quality Gate fails due to low New Code coverage.

### 3.3. Check Passed despite missing report

A job may be configured not to fail when a report is absent, or the report-generating command may be bypassed. In that case the job still returns success if the script does not check for the file.

For mandatory reports, add a verification step checking:
- The file exists.
- The file is non-empty.
- The format is readable.
- Minimum expected data is present.
- The report belongs to the current commit and pipeline run.

Without verification, Passed reflects only that the script exited cleanly, not that inspection data is ready.

## 4. Skipped: job bypassed by a condition

Skipped usually means a job or step was recognized in the workflow but did not execute because a condition evaluated false, an upstream dependency was skipped, or flow-control policy bypassed it.

For example:

- Job runs only when backend/ changes, while the PR edits only documentation.
- Integration tests run only on the main branch or on a schedule.
- Deploy job runs only after merging into a release branch.
- A step did not run because a prerequisite job was skipped.
- A conditional workflow branch was not selected.

Skipped can be completely valid when skip conditions align with policy. However, it is not evidence that the verification ran and passed.

### 4.1. When can Skipped be valid?

A job may legitimately be skipped if:

- The PR changes only documentation and policy explicitly exempts application builds.
- A module is unaffected and reliable dependency analysis proves it.
- The job applies only to a specific branch or release type.
- The check was superseded by another check with equivalent scope and clear linkage.
- An optional step is unrelated to the current change type.

Skip conditions require verifiable justification. Relying solely on filenames or overly narrow path filters risks missing changes that affect code indirectly.

### 4.2. Skipped is dangerous when the check is mandatory

Suppose a PR edits a shared library under shared/, while a path filter triggers backend tests only when backend/ changes. Backend services depending on that library could break even though the backend directory was untouched.

If the test job is skipped and merge policy treats skipped as non-blocking, the PR can merge without running essential regression tests.

Before using path filters, map out:
- Inter-module dependency graphs.
- Configuration files affecting builds.
- Shared libraries and generated sources.
- Shared build logic or plugins.
- Schema/API files consumed by multiple modules.

### 4.3. Skipped differs from Not applicable

Skipped describes an execution run omitting a job due to workflow conditions. Not applicable is a policy determination that a check has no meaning for the target scope.

For example:
- Coverage job skipped because the workflow was not triggered: Skipped.
- Repository contains only documentation and policy states coverage does not apply: Not applicable.

To record N/A, the system needs factual basis about project type or scope. Never reclassify a job skipped due to misconfiguration as N/A.

### 4.4. Skipped differs from Passed

A Skipped check does not prove assertions or rules were evaluated. If the check is required, confirm how the provider treats skipped statuses and whether a fallback step exists.

If policy demands verification on every PR, safely design workflows so required checks always emit a terminal state. When genuinely inapplicable, the job can conclude with a policy-approved status accompanied by a clear N/A rationale.

## 5. Not run: no execution occurred

Not run typically describes a check that was never scheduled or instantiated for the current event. Unlike Skipped, there may be no job instance to show a conclusion.

Common causes:

- Workflow trigger omits the current PR event type.
- Branch filter does not match.
- Path filter excludes the event.
- Workflow file does not exist or is invalid at the revision used by the platform to resolve workflows.
- The job lives in another untriggered workflow.
- CI integration or webhook failed to deliver the event.
- Repository permissions or settings block workflow execution.
- Branch protection expects a check whose emitter is unconfigured.

### 5.1. Example of an untriggered workflow

Suppose a workflow listens only to pushes on the main branch:

~~~yaml
on:
  push:
    branches:
      - main
~~~

When a developer opens a PR from feature/refund, this workflow may not run because there is no pull_request trigger. Thus, the check never appears or stays expected/waiting depending on platform and branch protection settings.

This is a trigger issue, not a Passed or Skipped test outcome.

### 5.2. Not run can stall required checks

If branch protection requires a check name but the workflow never runs or fails to publish it, the PR may stay waiting or remain ineligible to merge. This commonly appears as an expected check or missing status, depending on the provider.

Do not fix this by immediately removing the required check. First verify:
- Is the check name exact?
- Does the workflow trigger on PR events?
- Do branch filters match?
- Did the check run on the exact commit SHA?
- Is a job configured to publish that status?

### 5.3. Not run differs from Skipped

- Not run: no execution instance was created or triggered.
- Skipped: workflow/job was evaluated, and a condition bypassed execution.
- Missing result: job may have run, yet final status was not recorded or transmitted back to the PR.

Inspect events, workflow runs, job histories, and check records to tell them apart. Looking only at the PR summary page may not suffice.

## 6. No result or Missing status: awaited outcome without conclusion

No result describes a situation where the PR or CI platform lacks a final outcome for an expected check. This category warrants close investigation because causes can lie in runners, integrations, scanners, servers, or status publishing logic.

Possible causes:

- Job started, then runner lost connectivity.
- Process was killed before publishing status.
- Workflow finished, yet the status-update step failed to run.
- Scanner uploaded data but did not return or persist a task ID.
- Server analysis remains Pending.
- Webhook from analysis system never reached the PR.
- Token lacks permission to update checks.
- Job timed out or was canceled.
- Wrong check name or commit SHA was submitted.
- Missing artifacts prevented the aggregation step from deciding.

### 6.1. Distinguishing Missing status from Missing artifact

These two situations are related but distinct:

- **Missing artifact:** job requires a report, yet the file was not generated, published, or downloaded.
- **Missing status:** PR platform never received the check's conclusion.

A job may produce artifacts yet fail to publish status due to integration errors. Conversely, a job may publish Failed status because reports are missing. Inspect both job logs and artifact stores.

### 6.2. Do not substitute old statuses

If a new analysis produces no result, the PR must not inherit a Quality Gate Passed from a prior commit. Old statuses may belong to a different revision or policy configuration.

Link together:
- Check run ID.
- Commit SHA.
- Pipeline run ID.
- Analysis task ID.
- Project and branch.
- Start/completion timestamps.

If matching identifiers cannot be confirmed, do not use that outcome as evidence for the current PR.

### 6.3. Handling Missing status

An investigation sequence:

1. Confirm current PR head SHA.
2. Locate the workflow run triggered by that event.
3. Check whether the job was created, ran, was skipped, or was canceled.
4. Inspect logs and exit codes.
5. Verify required artifacts exist.
6. Check the status or check-result publishing step.
7. Cross-check check name, repository, branch, and commit SHA.
8. Verify token permissions, webhooks, or server connectivity.
9. Retry or re-run per procedure while keeping the new run ID.
10. Confirm the PR receives the new run's conclusion.

## 7. Pending, In progress, Cancelled, and Timed out

These statuses must also be distinguished to avoid premature conclusions.

### 7.1. Pending or Queued

The check was created and is waiting for a runner, concurrency slot, or dependency. There is no final result yet. The PR must not treat this check as Passed.

### 7.2. In progress

The job is executing. Some steps may have completed, yet no final conclusion exists. An executing test suite or processing analysis server has not yet yielded a final outcome.

### 7.3. Cancelled

The run was aborted by a user, the system, or a newer run superseding it. Cancelled does not prove the check passed. If required, another run must complete or policy must explicitly define handling.

### 7.4. Timed out

The job or wait step exceeded its time budget. This is an incomplete result. Distinguish timeouts caused by hung tests, under-resourced runners, network issues, scanner server load, or overly short polling windows.

### 7.5. Retries and reruns

When re-running, confirm the new check applies to the current commit. A rerun may generate a new run ID or check run ID. Do not mix artifacts from prior and subsequent attempts without verifying identical revision and configuration.

## 8. Required checks and merge rules

Branch protection or merge policy can require a set of checks to pass before merging. The goal is to ensure mandatory controls finished on the commit being merged.

Commonly required checks:
- Build.
- Unit/integration tests.
- Lint/static analysis.
- Security scan.
- Quality Gate.
- Policy checks or review approvals.

### 8.1. Required checks must have stable identifiers

Check names link policy to CI outcomes. Renaming a job or workflow without updating required checks can leave PRs waiting for a retired check that will never arrive.

Manage:
- Check name/context.
- Status publisher source.
- Repository and branch.
- Event type.
- Commit SHA.
- Required check configuration.

Duplicate check names across workflows or jobs cause confusion. Use clear, unique, and stable names.

### 8.2. Required does not mean every status is handled identically

Depending on the platform, skipped or neutral may behave differently when a check is marked required. Some providers treat certain non-failure conclusions as complete; others hold a check as expected if it never appears. Verify actual semantics.

Internal policy should explicitly define:
- Which checks must execute.
- When N/A is permitted.
- Who may approve exceptions.
- Whether Skipped is acceptable and under what conditions.
- How Missing or Pending is handled.
- Whether re-runs are required after new pushes.

### 8.3. Do not use continue-on-error to fake green required checks

Some pipelines allow a failing job or step while letting the workflow continue. This suits advisory checks or gathering extra diagnostics. However, for mandatory checks, continue-on-error can turn overall status into success despite a failed control.

If you need to continue to collect extra evidence, record the failure state and let a final aggregation step decide. Never turn a required failure into Passed just because the pipeline needed later jobs to run.

### 8.4. One aggregate check can be more stable than many conditional checks

If a workflow has multiple path-filtered jobs, create an always-running aggregate check. This check reads sub-job states and applies policy:

- Mandatory job ran and Passed.
- Skipped job has valid N/A rationale.
- Mandatory job Missing or Failed causes overall failure.
- Pending job holds overall state in waiting.
- Missing data is never interpreted as success.

This lets branch protection reference one stable name while specialized jobs run selectively per changed paths. However, aggregation logic must thoroughly inspect dependencies and never ignore mandatory sub-jobs.

## 9. PRs and branches: which commit should results attach to?

A PR may contain multiple commits and undergo multiple updates. A passing check on an older commit does not automatically prove a newer commit was verified.

### 9.1. Head SHA and target branch

When a developer pushes a new commit, the PR head SHA changes. Old checks remain in history but do not serve as evidence for the current head.

Verify:
- Current head SHA.
- Base/target branch.
- Merge base.
- Check run SHA.
- Analysis task revision.
- Check completion timestamp.

### 9.2. New pushes can make old results stale

For instance, a PR has commit A and all checks pass. The developer pushes commit B modifying logic. Checks for A stay green in history, while B must be verified anew.

PR status must reflect the state of the commit proposed for merging. If the system uses merge commits or synthetic merge revisions, know whether the provider binds checks to the head commit or merge commit to locate valid evidence.

### 9.3. Base branch changes

The target branch may receive new commits while a PR is open. Some policies or platforms require updating the branch or re-running checks on the new merge result.

When the base branch changes, check:
- Are there merge conflicts?
- Did the diff and New Code scope change?
- Must checks re-run on the merge commit?
- Which baseline does the Quality Gate use?
- Must the PR update its branch before merging?

### 9.4. Merge queues or merge trains

Some platforms generate a dedicated verification revision to simulate or validate queued merge order. Checks on the head branch alone may not suffice if the merge queue requires checks on the merge group or candidate commit.

Configure workflows to listen for the right events and publish statuses for the revision inspected by the merge queue. Never assume PR head outcomes automatically carry over to every merge candidate.

## 10. Example workflow with skipped jobs

Suppose a pipeline has backend unit tests and a documentation lint job running only when a PR changes docs/.

~~~yaml
jobs:
  backend-tests:
    if: contains(github.event.pull_request.changed_files, 'backend/')
    runs-on: ubuntu-latest
    steps:
      - run: ./gradlew check

  docs-lint:
    if: contains(github.event.pull_request.changed_files, 'docs/')
    runs-on: ubuntu-latest
    steps:
      - run: markdownlint docs/
~~~

This example illustrates conditional logic; exact changed-file lookups and expression syntax depend on your CI provider. Do not copy this snippet verbatim without verifying supported APIs and contexts.

If a PR edits only docs/, backend-tests may be skipped. If a PR edits only backend, docs-lint may be skipped. This makes sense when path filters accurately mirror dependencies and policy.

However, if a schema file under contracts/ affects both backend and docs, those two conditions could miss necessary verification. Expand dependency maps or use an aggregate job to identify impacted groups.

### 10.1. Required-check aggregation job

You can design a job that always runs after sub-jobs to aggregate:

~~~yaml
jobs:
  quality-summary:
    if: always()
    needs:
      - backend-tests
      - docs-lint
    runs-on: ubuntu-latest
    steps:
      - name: Evaluate required checks
        run: ./ci/evaluate-checks
~~~

This is a conceptual sketch, not a complete merge policy configuration. The evaluate-checks script must inspect each job's actual conclusion, recognize valid skips vs. failures, and return the proper verdict. Using if always() alone does not guarantee safe aggregation logic.

### 10.2. Do not turn every skipped check into Passed

A summary job must never do:

~~~text
if job_status != failure:
    overall = success
~~~

Because that condition could treat skipped, cancelled, missing, or pending as success.

Instead, enforce an explicit policy:

~~~text
for each required_check:
    if state == passed:
        accept
    else if state == skipped and policy_allows_skip_with_evidence:
        accept_as_not_applicable
    else:
        do_not_pass
~~~

If a check has no result yet or is waiting, the summary must remain pending or report missing evidence per CI provider semantics.

## 11. Example statuses in an actual PR

A PR modifying a refund flow shows these checks:

| Check | Status | Interpretation | Action |
|---|---|---|---|
| Compile | Passed | Source compiled cleanly | No action needed |
| Unit tests | Passed | Valid test report and passing | No action needed |
| Integration tests | Skipped | Path filter condition did not match | Verify whether PR impacts integrations |
| Coverage | No result | Test job failed to publish report | Investigate artifacts and publish step |
| Static analysis | Pending | Server is processing analysis | Wait for final result |
| Security scan | Failed | Policy violation detected | Investigate finding and remediate |
| Quality Gate | Not evaluated | Insufficient evidence or analysis unfinished | Do not conclude Passed |

This PR is not eligible to merge if integration tests are required without an N/A basis, coverage is required yet lacks a report, or the security scan failed. Passing compilation and unit tests cannot compensate for missing mandatory controls.

### 11.1. When is merging allowed?

Only when all required checks for the revision being merged hold policy-accepted outcomes. An optional check may be skipped without blocking merges if policy explicitly permits it. Required checks that are Pending, Missing, or No result must be resolved via procedure; they must never be treated as Passed.

## 12. How to investigate each scenario

### 12.1. PR shows Skipped

Check:
1. Which scope was skipped: entire workflow, job, or step?
2. Which if condition, path filter, or branch filter decided it?
3. Did an upstream dependency get skipped or fail?
4. Do the current changes affect the job indirectly?
5. Does policy permit skipping in this case?
6. Is there a fallback check or summary check?

If the condition is wrong, fix the workflow and re-run on the current commit. If the skip is valid, record N/A per policy.

### 12.2. PR shows Not run

Check:
1. Did push or pull_request events reach CI?
2. Does workflow trigger include that event?
3. Do branch filters match?
4. Did path filters exclude the event?
5. Is the workflow file valid and present on the revision used by the provider?
6. Does the check name match the required check?
7. Does the token or integration have permission to create checks?

If the workflow never triggered, clicking rerun on a nonexistent job may not fix the cause. Fix triggers or check-emitter configuration.

### 12.3. PR shows No result

Check:
1. Does a workflow run or check run exist?
2. Did the job start and finish?
3. Did it time out or get canceled?
4. Did the status-publish step run?
5. Does the check run carry the exact SHA and check name?
6. Are artifacts and the analysis task available?
7. Did webhooks, API tokens, or integrations error?

If the job succeeded yet failed to publish status, fix the integration step or check-update permissions and re-run. Never manually mark Passed without equivalent evidence.

### 12.4. PR shows Passed yet appears not to have run

Check:
- Do logs confirm verification commands were actually invoked?
- Does the test report contain test cases?
- Does the coverage report contain metrics?
- Does the scanner show a task ID and completed analysis?
- Does the check belong to the current head SHA?
- Did the job use continue-on-error or a script always returning exit code 0?
- Did an aggregate check treat Skipped/Missing as success?

If a false Passed is discovered, fix the workflow and review merge policy. Ensure open PRs are re-evaluated when required checks change.

## 13. Check statuses and the Quality Gate

A Quality Gate is a quality verdict derived from metrics and configured conditions. CI check status is merely the vehicle publishing that verdict to the PR.

Possible scenarios:

| Scanner / analysis | Quality Gate | PR check |
|---|---|---|
| Scanner did not run | None yet | Not run or Missing |
| Scanner submitted data, server processing | No final result yet | Pending |
| Analysis completed, gate Passed | Passed | Passed |
| Analysis completed, gate Failed | Failed | Failed |
| Scanner errored or report invalid | Cannot evaluate | Error or Failed per policy |
| Scanner job skipped | Not evaluated | Skipped |

Never emit a Passed PR check simply because the scanner command exited 0 if server-side analysis has not completed. Fetch the Quality Gate verdict from the exact analysis task and commit.

### 13.1. Quality Gate has no result

If the gate lacks a result, distinguish:
- Scanner was never triggered.
- Scanner failed to submit data.
- Server analysis is Pending.
- Analysis errored.
- Mandatory report is missing.
- Project/branch/PR metadata is wrong.
- Integration failed to publish results.

No result equates to neither Passed nor Failed. It is an absence of decision, requiring fail-closed handling for mandatory checks.

### 13.2. Metric N/A and Skipped checks

Metric N/A can be valid when the scope contains no eligible code or the metric does not apply. Check Skipped states only that the job did not run. If a coverage job is skipped on a docs-only PR, policy may deem coverage N/A; however, there must be logic verifying change scope rather than inferring solely from skipped.

## 14. Designing stable and traceable status checks

A useful check should have:
- A stable, non-colliding name.
- One clear verification goal.
- The evaluated revision.
- Final status.
- Links to logs or reports.
- Skip or N/A rationale if applicable.
- Retry and timeout rules.
- An owner or team responsible when it fails.

### 14.1. Check names

Names like quality or test are too generic if a repository has multiple workflows. Use scoped names such as backend / unit-tests, security / dependency-scan, quality / new-code-gate. Actual names must stay stable so branch protection references them reliably.

### 14.2. Status publisher

If an external tool updates checks, define:
- Which tool is the authoritative source.
- Check name and context.
- Target commit SHA receiving status.
- Required API permissions.
- Retry handling when publishing fails.
- Safeguards preventing old runs from overwriting new results.

### 14.3. Reruns and stale results

When rerunning the same commit, status may update under a new check run or record. When the commit changes, old statuses must be viewed as history for the prior revision. Aggregators should prioritize results matching the exact head SHA or merge candidate demanded by policy.

## 15. Anti-patterns to avoid

1. **Treating Skipped as Passed:** a job that did not run produces no verification evidence.
2. **Treating Not run as N/A:** an untriggered workflow does not prove a check is inapplicable.
3. **Treating No result as error-free:** no conclusion is not a clean bill of health.
4. **Using checks from old commits:** does not prove the current head revision was tested.
5. **Allowing required jobs to skip unchecked:** creates an unverified merge bypass.
6. **Using path filters without dependency awareness:** shared-code edits can bypass affected tests.
7. **Using continue-on-error on mandatory checks:** hides failures.
8. **Summary jobs checking only for failure:** inadvertently accept skipped, missing, or pending.
9. **Unstable check names:** branch protection waits forever for retired statuses.
10. **Disabling required checks to bypass integration bugs:** weakens controls instead of fixing status emission.
11. **Using an old Quality Gate while new analysis is Pending:** attributes verdicts to the wrong revision.
12. **Omitting N/A justification:** reviewers cannot verify why verification was bypassed.

## 16. Checklist for reading statuses and making merge decisions

Before approving a PR, check:

- [ ] Current head SHA and target branch are identified.
- [ ] Every required check has a clear name and emitting source.
- [ ] Passed belongs to the exact current commit and run.
- [ ] Mandatory tests and reports were actually generated.
- [ ] Skipped checks have valid reasons and proper skip conditions.
- [ ] Skipped jobs do not miss impacted dependencies or modules.
- [ ] Not run has been investigated across triggers, branch filters, and path filters.
- [ ] No result has been investigated across status publishers, artifacts, and integrations.
- [ ] Pending/In progress is not treated as Passed.
- [ ] Cancelled/Timed out is re-run or handled per policy.
- [ ] N/A has evidence proving out-of-scope applicability.
- [ ] Quality Gate belongs to the current analysis ID and revision.
- [ ] No continue-on-error fakes a green required check.
- [ ] Summary checks distinguish Passed, Failed, Skipped, Missing, and Pending.
- [ ] Branch protection requires the exact check names.
- [ ] Old results are separated from results for new commits.
- [ ] PR displays reasons and next actions when checks are unmet.

## Conclusion

Passed indicates a check succeeded according to its logic, yet it is trustworthy only when backed by valid evidence from the exact revision. Skipped indicates work was bypassed conditionally; Not run indicates no execution was scheduled; No result indicates the PR received no final verdict. Pending, Cancelled, and Timed out also cannot be counted as success. Teams need clear required checks, controlled path and branch filters, separation between execution status and Quality Gate, results bound to head SHAs or merge candidates, and strict refusal to turn missing data into Passed. When every status carries a reason, owner, and next step, reviewers can make merge decisions grounded in evidence rather than status colors on the PR.
