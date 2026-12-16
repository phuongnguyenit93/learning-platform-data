# Running by Pull Request, Main Branch, Schedule, or Manual Request

A CI/CD pipeline can be triggered by multiple events across the software development lifecycle. Pull requests (PRs) require fast feedback before merging; the main branch needs verification after every update; recurring schedules help uncover issues that do not surface in daily changes; and manual requests support investigation, re-runs, or targeted operational tasks. Each trigger type has a different timing, scope, and trust level.

In test organization and execution operations, trigger configuration must align with verification goals, data, environments, evidence, and result handling. A well-structured pipeline makes clear why it ran, which commit it is testing, which configuration it uses, and who can rely on its results for merge or release decisions.

## 1. Four Common Trigger Mechanisms

| Trigger | When It Runs | Primary Purpose | Appropriate Check Scope |
|---|---|---|---|
| Pull request | When a PR is opened, updated, or reopened | Feedback before merging changes | Lint, build, unit tests, critical integration tests, fast security and quality checks |
| Main branch | On commit or merge into the main branch | Confirm the integrated state of the product | All required tests, regression testing, artifact build, and release preparation steps |
| Scheduled | According to a cron or platform-managed schedule | Find issues related to time, data, environment, or long-running interactions | Extended regression suite, compatibility testing, dependency checks, and maintenance tasks |
| Manual | When an authorized user requests a run | Investigation, targeted verification, or controlled operations | Selected test suite, environment, version, or task via validated inputs |

Different triggers can run the same workflow without necessarily running the exact same set of tests. Scope should be chosen based on feedback time, resource cost, and change risk.

## 2. Running Tests on Pull Requests

A PR is the control checkpoint before a change is merged into the target branch. The pipeline typically starts when a PR is opened, receives new commits, or is reopened. Some platforms also support running when a PR transitions to ready-for-review or when labels, status, or discussions change.

A typical PR flow includes:

1. Checking out the exact PR commit and target branch information.
2. Installing dependencies from the lockfile and setting up a consistent environment.
3. Running static checks, build, and fast-feedback test groups.
4. Running necessary integration tests to verify contracts between components.
5. Collecting logs, reports, coverage, and relevant artifacts.
6. Reporting success or failure status back to the PR for reviewers and branch protection rules.

PRs should provide feedback fast enough for the author to address failures within the same review cycle. If a large regression suite takes too long, run a smoke set or impact-based subset on the PR, then run the broader suite on merge to the main branch or on schedule. Selection must be sound: critical tests must never be skipped due to misconfigured path filters or labels.

**Key considerations for PR runs:**

- Clarify whether the pipeline checks the source branch commit, a temporary merge commit, or a simulated merge state. Results from different checkout modes carry different meanings.
- When a PR is updated, previous results must remain tied to the old commit; never let an earlier passing status stand in for a new commit.
- PRs from forks generally have restricted access to secrets and tokens. Do not grant write permissions or sensitive credentials to untrusted code.
- Avoid running two equivalent workflows for the same PR without good reason. For example, a setup that runs both `pull_request` and `push` on the source branch can spawn two pipelines and waste resources.
- Required checks must have stable status names. If a workflow is skipped due to branch or path filtering, the required status might never be reported, leaving the PR blocked even though no test failed.

Do not use high-trust events like `pull_request_target` to check out and execute untrusted PR code with repository write permissions or secrets. If privileged operations are required, separate safe metadata handling from executing PR code in a restricted environment.

## 3. Running When the Main Branch Changes

The main branch is where changes that passed PR checks are integrated. A `push` trigger on the main branch verifies the actual post-merge state, because individual PR results do not always reflect interactions across multiple changes.

Post-merge pipelines typically produce releasable builds, run appropriate regression suites, generate reports, and store commit-linked artifacts. If the workflow includes continuous delivery, test results for that exact artifact must be linked to subsequent deployment steps. Avoid rebuilding a different artifact after testing and assuming the earlier test results still apply.

Protect the main branch with clear rules, such as:

- PRs must be reviewed according to team policy.
- Mandatory status checks must pass on the latest commit.
- Merging is disallowed when critical tests or quality checks are failing.
- Only authorized accounts or processes may modify branch protection rules.

For repositories with multiple stable branches, explicitly declare which branches count as main or release branches. Never assume every project uses `main`; some projects use different names or maintain multiple branches in parallel.

## 4. Running on a Schedule

Scheduled runs help catch issues that commit-based triggers miss: upstream dependency changes, expiring certificates, accumulated test data, resource leaks, flaky tests, or time-dependent discrepancies. A useful schedule should state clearly what question that run is meant to answer.

Examples of appropriate schedules:

| Frequency | Example Goal | Operational Notes |
|---|---|---|
| Nightly | Run broad regression suite in a test environment | Monitor duration, system load, and data requiring reset |
| Weekly | Verify compatibility with new dependencies or runtimes | Record tested versions and upstream changes |
| Pre-release | Run long test suites, upgrade tests, and recovery tests | Ensure the environment closely matches release configuration |
| Hourly or multiple times daily | Smoke test a running service | Limit frequency to avoid excessive load or false alerts |

Cron schedules on CI platforms typically use UTC. Confirm the actual timezone, especially when the team operates in local time or when daylight saving time shifts in certain regions. For example, `17 2 * * 1-5` represents 02:17 UTC Monday through Friday if the platform interprets cron in UTC.

Some platforms may delay scheduled runs under heavy load; schedules do not guarantee exact minute-level start times. On GitHub Actions, `schedule` workflows run against the workflow version on the default branch. Therefore, commit schedule configurations to the default branch and verify permissions, runners, and dependencies for scheduled jobs.

Scheduled runs need an owner and a failure-handling procedure. If a test environment is shared, avoid letting two long schedules modify the same dataset simultaneously. Use locks or concurrency limits when a resource can only be tested by one run at a time.

## 5. Running on Manual Request

Manual triggers fit scenarios where you need to rerun a suite, inspect a specific version, verify after an environment fix, or execute a controlled operational task. Depending on the platform, the requester can choose the branch, suite, environment, or test scope.

Manual inputs should be designed like an operational interface:

- Provide only valid choices, such as `smoke`, `regression`, or `security`, rather than accepting arbitrary command strings.
- Define safe defaults and clearly describe the impact of each option.
- Validate inputs before passing them to shells, queries, or file paths.
- Record who requested the run, when it ran, and which branch, commit, suite, and environment were selected.
- Restrict execution permissions on sensitive environments; require approvals when a task can modify data or deploy.
- Ensure jobs are idempotent so reruns do not duplicate data or cause unintended side effects.

Manual execution does not automatically make an action safe. A "Run" button is only a trigger mechanism; access controls, environment approvals, input validation, and audit trails must still be configured separately. For tasks that deploy or alter data, separate run-request permissions from approval and execution permissions.

## 6. Example Configuration Combining All Four Triggers

The following GitHub Actions example illustrates how a single workflow can respond to PRs, commits to `main`, scheduled runs, and manual requests. This is an illustrative configuration; command names, runtime versions, dependencies, and suites must be adapted to the actual repository.

```yaml
name: CI

on:
  pull_request:
    branches: [main]
    types: [opened, synchronize, reopened, ready_for_review]
  push:
    branches: [main]
  schedule:
    - cron: '17 2 * * 1-5'
  workflow_dispatch:
    inputs:
      suite:
        description: Test suite to run
        required: true
        type: choice
        options:
          - smoke
          - regression
        default: smoke

permissions:
  contents: read

concurrency:
  group: ci-${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: Run selected suite
        env:
          TEST_SUITE: ${{ github.event_name == 'workflow_dispatch' && inputs.suite || 'regression' }}
        run: |
          if [ "$TEST_SUITE" = "smoke" ]; then
            pytest -m smoke
          else
            pytest
          fi

      - name: Upload test report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-report-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/
          if-no-files-found: ignore
```

In this example:

- `pull_request.branches` filters by the PR's target branch, which is `main` here.
- `push.branches` runs only when commits are pushed to `main`.
- `schedule` runs according to the declared cron; on GitHub Actions, schedules are evaluated in UTC.
- `workflow_dispatch` provides a suite selector for manual runs.
- Newer PR runs in the same group can cancel older in-progress PR runs via `concurrency`. This setting does not automatically cancel main-branch or scheduled runs.
- The upload step runs with `if: always()` to attempt saving reports even if the test step fails. The artifact exists only if the report path is generated and the runner can upload it.

The example defaults to `regression` for PRs, pushes, and schedules; manual runs use the suite selected by the requester. Ensure the `smoke` marker exists and is meaningful in the project's pytest configuration. If the repository does not have that marker, substitute the corresponding suite command.

## 7. Selecting Test Scope and Environment by Trigger

Not every trigger needs the same test matrix. You can design a reference matrix like the following:

| Trigger | Verification Level | Environment | Required Outputs |
|---|---|---|---|
| PR | Lint, build, unit, and critical integration tests | Isolated runner, run-specific data | Status check, failure logs, fast report |
| Main branch | Regression suite and artifact build | Stable integration environment | Commit status, artifact, reports, and build link |
| Scheduled | Extended regression, compatibility, endurance checks | Managed test environment | Trends, failure history, duration, and alerts with owners |
| Manual | Selected suite or checks | Permitted environment based on runner permissions | Requester info, inputs, commit, and results |

When splitting suites, identify which test groups are mandatory to protect merges or releases. Tests excluded from PRs must have an alternative execution path, such as running on the main branch or on a schedule with clear remediation SLAs. A critical security or regression defect should not wait for a nightly schedule if the change could already impact users.

For test data, create a separate namespace or dataset per run whenever possible. If multiple workflows share an integration environment, control resets, migrations, and data cleanup. Note that cancelling a workflow does not guarantee that all child processes or external resources outside the runner are automatically cleaned up; use bounded teardowns and orphan-resource reclamation mechanisms.

## 8. Managing Concurrency, Retries, and Re-Runs

Multiple triggers can occur close together. For instance, a merged PR triggers a push to the main branch just as a scheduled regression run starts. If both run against the same environment, they can contend for data or render results uninterpretable.

Explicitly document concurrency decisions:

- **Allow concurrent runs:** Suitable when each run has independent runners, data, and resources.
- **Cancel older runs:** Suitable for continuously updated PRs when only the latest commit's result matters. Do not apply indiscriminately to deployment jobs or jobs with side effects.
- **Queue or lock:** Suitable when an environment supports only one run at a time. Locks must have an expiration and a release mechanism when a run fails.
- **Retry:** Only retry classified transient failures, with a bounded retry count and per-attempt results stored. Retries must never mask flaky tests or turn one pass after multiple failures into evidence of stability.
- **Re-run:** On re-run, record the run attempt and keep a link to the original run so logs, artifacts, and execution conditions can be compared.

For flaky tests, record failure rates, seeds, workers, timestamps, and configurations. If a test is temporarily quarantined to avoid blocking workflow progress, it must have a defect ticket, an owner, and a deadline to restore the test. Pipeline results must distinguish passed tests, failed tests, skipped tests, and tests not executed due to infrastructure issues.

## 9. Security and Execution Permissions

Pipelines triggered from PRs, schedules, or manual actions can execute code and access resources. Permission scopes should follow least privilege:

- Grant only read repository permissions to standard test jobs unless higher permissions are required.
- Do not expose release-environment secrets to jobs running untrusted PR code.
- Use the platform's secret store or short-lived identity mechanisms; avoid writing tokens to logs or artifacts.
- Validate manual inputs before passing them into shells, SQL, URLs, or paths.
- Use environment protections or equivalent approval mechanisms for deployments and sensitive operations.
- Record who requested, who approved, which commit ran, and which job applied changes.

If a job needs cloud access, prefer short-lived identities and permissions scoped by repository, branch, or environment. Do not reuse the same administrative credential across all trigger types.

## 10. Tracking Results and Handling Failures

An operationally valuable pipeline can answer: which trigger started it, which commit was tested, which suite ran, which environment was used, which tests failed, and where the artifact lives.

At a minimum, retain:

- Workflow/run ID, attempt, event/trigger, requester if applicable, and start time.
- Commit SHA, source/target branches, and workflow version.
- Runner, OS, runtime, dependency lockfile, and required environment details.
- List of selected tests, pass/fail/skip counts, duration, and retries.
- Logs, stack traces, reports, coverage, and artifacts with appropriate retention periods.
- Linked defects or incidents, owner, and resolution status.

When a pipeline fails, classify the root cause before deciding on action:

| Cause Category | Examples | Remediation Approach |
|---|---|---|
| Product or test defect | Wrong assertion, build failure, regression | Block merge/release per policy; open a defect and link the relevant commit |
| Pipeline configuration error | Wrong variable, missing dependency, misconfigured trigger filter | Fix workflow and re-verify across each affected trigger type |
| Infrastructure failure | Runner resource exhaustion, unavailable test service | Collect infrastructure logs, restore environment, and rerun in a controlled manner |
| Data or external dependency error | Dirty data, external API outage, rate limiting | Record dependency status, refresh data, or use appropriate test doubles |
| Flaky test | Fails only depending on order, timing, or worker | Preserve seed/logs, reproduce, and handle as a flaky-test defect |

Do not mark a pipeline as successful simply because a job finished without actually running any tests. Clearly distinguish `success`, `failure`, `cancelled`, `skipped`, and `neutral` according to platform capabilities. A scheduled workflow skipped due to branch conditions cannot count as having verified regression.

## 11. CI/CD Trigger Design Checklist

- [ ] Each trigger has a clear purpose, test scope, and owner.
- [ ] PRs test the exact commit and update status checks for the latest commit.
- [ ] The main branch runs post-merge integration checks and stores commit-linked artifacts.
- [ ] Scheduled runs define timezone, cadence, concurrency limits, and failure-handling policies.
- [ ] Manual triggers have validated inputs, safe defaults, and requester logging.
- [ ] Access permissions and secrets are scoped by trigger type and environment.
- [ ] Branch/path filters do not omit required status checks.
- [ ] Data and resources are isolated or locked when multiple workflows run concurrently.
- [ ] Retries, cancellations, and re-runs are bounded, justified, and preserve evidence.
- [ ] Logs, reports, and artifacts include run IDs, commits, and appropriate retention periods.
- [ ] Failures, skips, and infrastructure errors are distinguished in reporting.

## Conclusion

Pull requests, main branch updates, recurring schedules, and manual requests serve distinct checkpoints in the software lifecycle. PRs provide pre-merge feedback; the main branch confirms post-integration state; schedules catch time- and environment-dependent issues; and manual runs support targeted verification. When designing triggers, simultaneously define test scope, data, permissions, concurrency, evidence, and failure handling. This ensures every CI/CD run is explainable, reproducible, and traceable to the exact change or request that initiated it.
