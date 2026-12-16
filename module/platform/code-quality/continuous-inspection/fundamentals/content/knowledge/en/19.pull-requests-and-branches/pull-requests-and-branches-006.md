# Configuring Required Checks by Repository Policy

A pull request (PR) is the control checkpoint before changes are merged into a shared branch. For code quality analysis results to genuinely protect a repository, the team must clearly specify which checks must complete, which states count as passing, who has approval authority, and when policy exemptions are permitted.

A pipeline can run successfully yet leave the PR unprotected if status checks are not marked as required. Conversely, if policy requires a check whose name changes frequently or whose workflow does not run on certain PR types, changes can be blocked indefinitely. Repository policy must combine automated checks, human review, merge permissions, and an auditable exception process.

## What does repository policy control?

A repository policy is a set of rules defining the conditions for changes to enter critical branches such as `main`, `develop`, or release branches. Depending on the source hosting platform, policy may be configured via branch protection, repository rulesets, merge checks, or an equivalent mechanism.

A PR policy typically includes:

- **Required checks:** build, tests, static analysis, coverage, Quality Gate, and security checks that must complete.
- **Required reviews:** minimum approval count, domain-expert reviewers, or code owners.
- **Branch freshness rules:** requiring the PR to be up to date with the target branch before merging or using a merge queue.
- **Conversation requirements:** review comments requiring resolution, or re-approval after significant edits.
- **Commit/merge rules:** restricting merge types, requiring signed commits, or other organizational rules if enforced.
- **Bypass permissions:** who is allowed to override a condition in special situations and how an audit trail is preserved.

Platforms differ in terminology and capabilities. Consult your platform's documentation to see which rules apply to PRs, direct pushes, tags, or merge queues. Never assume one branch protection setting behaves identically across services.

## Distinguishing pipeline, status check, and Quality Gate

These three components are related but play distinct roles:

| Component | Role | Example |
|---|---|---|
| **Pipeline/job** | Executes build, tests, scanner, and verification steps. | Job `java-tests` runs unit tests and produces a coverage report. |
| **Status check** | Reports the status of a commit or PR to the repository platform. | `quality/required` returns success, failure, pending, or an equivalent state. |
| **Quality Gate** | Evaluates quality conditions based on findings and metrics. | No new critical vulnerabilities; new code coverage meets threshold. |

A completed pipeline does not automatically mean the PR is protected. Results must be published as a status check recognized and enforced by repository policy. Similarly, a status check named `quality/required` is merely a signal; it must accurately reflect the Quality Gate outcome and must never report success when the scanner errors or mandatory data is missing.

You can structure multiple technical jobs and aggregate their results into one stable check. This keeps repository policy from breaking whenever the team adds a secondary job or reorganizes pipeline stages. However, the aggregate check may report success only when all mandatory conditions pass.

## Choosing which checks to require

Not every warning should become a blocking condition. Required checks should focus on risks the team refuses to allow into the target branch, along with the evidence necessary to make merge decisions.

A standard check suite often includes:

| Check | Goal | Suggested pass condition |
|---|---|---|
| Build/compile | Confirm code compiles in the standard environment. | Build succeeds on the specified toolchain. |
| Mandatory unit tests | Verify component-level behavior. | Tests are discovered, executed, and pass per policy. |
| Integration/contract tests | Verify interactions between critical components. | Required test suites complete and pass. |
| Static analysis | Detect bugs, vulnerabilities, and code smells. | Analysis completes; no new findings exceed blocking level. |
| Coverage | Confirm changes have adequate test evidence. | Valid coverage report and new-code metrics meet threshold. |
| Duplication/complexity | Prevent new technical debt from exceeding policy. | New-code conditions pass or findings needing review are addressed. |
| Dependency/security scan | Detect risks in libraries and configuration. | No new issues at policy-blocking levels. |
| Policy/config validation | Check changes to build, CI, and repository configuration. | Configuration is valid and does not accidentally disable protections. |

The team should define the scope of each check clearly. For example, `unit-tests` may run on a single module, while `integration-tests` run system-wide. If a check applies only to certain changes, the workflow must still report a meaningful status for non-applicable cases rather than leaving a required status check stuck in pending.

### Choosing enforcement levels based on risk

Conditions tied to correctness and security typically demand stricter blocking than maintainability metrics. A new critical vulnerability can be a hard requirement; a minor code smell might only warrant a warning or review discussion. Coverage, duplication, and complexity thresholds should fit the language, module, baseline, and risk level.

For authentication, authorization, payment, or sensitive-data modules, require specialized tests and domain-expert reviewers. For lower-risk modules, a lighter check suite may suffice while preserving builds, tests, and repository-wide baseline rules.

Do not rely on high coverage percentages as the sole proof that code is safe. Tests must assert behavior and edge cases; scanners must cover the right scope; reviewers must assess key design decisions.

## Setting up required status checks

For a check to protect a PR, the repository platform must receive its status and branch policy must require that status. General steps:

1. Run the workflow on every PR event within policy scope.
2. Publish the status check after the relevant job completes.
3. Identify the stable name/context displayed by the platform.
4. Configure protected branches to require that check before merging.
5. Test with a PR that intentionally fails the check to confirm merging is blocked.
6. Test with a PR meeting all conditions to confirm the passing status is recognized.
7. Test behavior when jobs are skipped, time out, are canceled, or lack data.

### Use stable check names

If policy requires `quality-gate`, but the pipeline renames it to `quality-gate-v2`, the old check may never update. PRs can stay blocked even though the new pipeline succeeded. Conversely, if multiple jobs share the same check name, the platform may display ambiguous results or pick up status from an unintended job.

Name checks intentionally, avoiding dynamic values tied to versions or branch names. For matrix builds, create a single aggregate check with a stable name once all mandatory matrix legs finish. Bind check names to a trusted app or status source if the platform supports source validation.

### Ensure checks cannot report green when data is missing

A common bug is a workflow that emits a check only when a report exists. If the test step is skipped or the scanner never runs, the status check might never appear. Depending on the platform, an absent required check may hang the PR in waiting, or workflow misconfiguration might fail to enforce the gate.

Include an aggregate step that always runs after required jobs. This step inspects each job's outcome and classifies clearly:

- `success`: all mandatory conditions completed and passed.
- `failure`: a test, build, analysis, or Quality Gate failed.
- `pending`: a mandatory job is still running.
- `cancelled` or `superseded`: the run is no longer the latest result for the current commit.
- `not applicable`: the condition does not apply per defined rules and has a platform-supported status.

Never automatically convert `skipped`, `missing report`, or `analysis error` into success. If a condition genuinely does not apply, document why in the logs and ensure the aggregate check bypasses that condition only under reviewed policy rules.

## Requiring branches to stay up to date with the target branch

A PR may pass every check on the source branch while the target branch receives new commits that alter the merge outcome. Policy can require PRs to be up to date before merging or use a merge queue to test the combined state.

### Requiring updates before merging

When requiring the source branch to be up to date with the target branch, the PR may need to merge or rebase the target branch and re-run checks. This ensures results reflect interactions with the latest target branch version.

Its advantage is simplicity and suitability for repositories with moderate traffic. Its drawback is that concurrent PRs targeting main may repeatedly rebase and re-run CI, increasing wait times.

### Merge queues or queued integration mechanisms

For repositories with many concurrent PRs, a merge queue can create a trial state combining queued changes with the target branch and run checks before finalizing the merge. This reduces cases where individual PRs pass separately yet break when combined.

When using a merge queue, the workflow must support the platform-generated queue event or trial ref. Required status checks must be published for that exact ref. If the workflow listens only to regular `pull_request` events and ignores merge queue events, the queue can hang indefinitely.

Choose between requiring up-to-date branches or a merge queue based on PR volume, CI duration, conflict frequency, and platform capabilities. Either way, ensure changes are verified against the actual state being merged.

## Combining human review with automated checks

Automated checks do not replace review. Repository policy can require:

- One or more approvals scaled to risk.
- Review from Code Owners for critical paths or modules.
- Fresh approvals after significant code commits.
- Resolution of conversation/review threads before merging.
- Specialist reviewers for security, schema, migration, or architectural changes.

### CODEOWNERS and code ownership

A CODEOWNERS file or mechanism maps paths to responsible reviewers/teams. Illustrative example:

```text
# Pseudocode following common CODEOWNERS format.
/src/security/       @security-team
/payments/           @payments-team
/.github/workflows/  @platform-team
```

Actual team names and syntax depend on the platform. After configuring it, verify owners are resolved properly, have review permissions, and are not invalidated by repository settings. If a path has no owner, designate a default group or triage owner.

### Stale approvals after PR edits

If a PR was approved and the author subsequently pushes logic-changing commits, prior approvals may no longer hold. Policy can dismiss stale approvals or require re-review after new commits. This is vital when edits affect security, migrations, APIs, or business behavior.

Re-review need not be forced for trivial edits if the platform supports distinguishing them; however, ensure approvers have reviewed the final code version being merged.

## Applying policy per branch type

Not every branch needs identical rules. A common model:

| Branch type | Checks and merge rules |
|---|---|
| `main`/default branch | PR-only, mandatory build/test/Quality Gate, minimum reviews, and direct pushes restricted. |
| `develop`/integration | Build and integration tests, team-policy review, and new-code quality checks. |
| `release/*` | Regression tests, security scans, version/artifact verification, and changes scoped to release. |
| `hotfix/*` | Fast-response workflow while preserving minimum build/test, authorized review, and post-incident follow-up. |
| Feature branches | Team pushes permitted; fast checks run and PR required before entering protected branches. |

Branch patterns must match the repository's actual naming convention. Avoid defining rules for `release/*` while the team uses `releases/*`, leaving release branches unprotected. If multiple rulesets apply simultaneously, understand how the platform combines them and verify on a representative branch.

## Protecting pipeline and policy configuration changes

A PR could alter the very workflow checking it, switch the Quality Profile, loosen the Quality Gate, or delete a scan step. Therefore, quality configuration files must be treated as high-impact assets.

Teams should consider:

- Requiring Code Owner or platform reviewer approval for CI workflows, scanner configs, and branch policies.
- Linting/syntax-checking pipeline files and rule configurations.
- Using centrally managed reusable workflows or policy templates where appropriate.
- Preventing PRs from turning off required checks or editing aggregate statuses to always return success.
- Reviewing changes to path filters, branch filters, and `if` conditions because they can prevent jobs from running.
- Logging who has permissions to alter rulesets or branch protections.
- Periodically auditing that required checks still exist and are emitted by the intended workflows.

If a pipeline skips tests on docs-only edits, ensure a PR cannot modify both docs and workflows or build scripts while still being treated as docs-only. Path filters must account for config files, dependencies, and scripts with repository-wide effects.

## PRs from forks and untrusted sources

PRs from forks may execute code contributed by external parties. These workflows must not receive secrets or write-scoped tokens solely to publish statuses. Use least-privilege tokens, isolated runners, and separate privileged jobs from jobs running untrusted code.

If a platform prevents fork workflows from updating checks or accessing secrets normally, choose a platform-supported safe pattern. Do not solve it by granting admin tokens to all PRs. Test internal PRs, fork PRs, bot-created PRs, and PRs updated by users without write access separately.

Required status checks must have a way to complete for every in-scope PR type. If security policy blocks a workflow from running, establish a trusted alternative workflow or review process to verify the necessary conditions. Never allow any PR category to merge without equivalent verification.

## Managing bypasses and exceptions

Occasionally a bypass is required due to a production incident, vendor pipeline outage, or an approved exception. Bypasses must be narrow, accountable, and auditable.

A bypass decision should record:

- Repository, branch, PR, and commit affected.
- Which check or condition failed.
- Why waiting for the normal process is not viable.
- Approver and person executing the bypass.
- Residual risks and mitigations.
- Compensating checks to execute post-merge.
- Owner and deadline for completing post-merge follow-up.

Do not grant broad bypass rights to all developers if only specific roles need emergency access. Require multiple approvers, restrict by branch, or log via an incident process depending on platform capabilities.

A bypass does not turn a failed check into a pass. Reports must preserve the actual state and record that the PR merged under an exception. Afterward, re-run appropriate checks on the target branch, remediate findings, and close the exception record.

## Phased policy rollout

Do not turn on strict rules simultaneously across every repository before verifying that checks operate reliably. Roll out in phases:

1. **Audit:** inventory critical branches, existing pipelines, owners, CI durations, and published statuses.
2. **Select checks:** define which builds/tests/analyses are mandatory based on risk and operational readiness.
3. **Stabilize names and outputs:** create aggregate status checks, handle skipped jobs/missing data, and enforce exact SHA binding.
4. **Observation mode:** enable workflows and monitor results without blocking merges to catch misconfigurations and false positives.
5. **Pilot on representative repositories:** test standard PRs, fork PRs, docs-only PRs, workflow-editing PRs, and PRs receiving new commits.
6. **Enable required checks:** enforce on one pilot branch or repository group.
7. **Expand:** roll out to more repositories and branches once owners, response times, and support paths are ready.
8. **Periodic review:** audit missing checks, renamed contexts, disabled rules, over-privileged tokens, and unclosed bypasses.

When enabling enforcement, inform developers which checks are required, how to read logs, and whom to contact when pipelines fail. A policy without troubleshooting guidance creates a queue of blocked PRs without improving quality.

## Example repository policy configuration

The snippet below illustrates the concept in a platform-neutral structure rather than directly executable syntax:

```yaml
repository_policy:
  protected_branches:
    - pattern: main
      require_pull_request: true
      required_approvals: 2
      require_code_owner_review: true
      dismiss_stale_approvals: true
      require_conversation_resolution: true
      require_up_to_date_or_merge_queue: true
      required_status_checks:
        - build-and-tests
        - quality-gate
        - security-policy
      restrict_direct_push: true
      bypass:
        allowed_roles:
          - release-manager
        require_audit_record: true
```

Values such as two approvals or check names are illustrative only. Teams should choose parameters based on risk, team size, and review capacity. Some platforms do not support every attribute or represent them differently. Configure in a test environment and verify with actual PRs before wide adoption.

## Testing policy before enforcement

A branch policy is proven operational only when the team verifies key scenarios:

| Test case | Expected result |
|---|---|
| PR with required approvals and all checks passing | Merge allowed if no other conditions remain. |
| Build/test failure | Merge blocked with reason clearly shown. |
| Quality Gate fails due to new critical finding | Merge blocked per policy. |
| Missing coverage report | Check reports missing data/failure, does not auto-pass. |
| PR receives new commit after green checks | Checks for the new SHA must run; old status does not suffice. |
| Target branch advances | PR must update or be tested via merge queue per policy. |
| Missing Code Owner approval | Merge blocked if modified paths require it. |
| Required conversation unresolved | Merge blocked. |
| PR from fork | Checks run safely without exposing secrets. |
| Docs-only PR | Exempted checks follow controlled rules; aggregate check still returns a clear status. |
| PR editing workflow or branch policy | Specialist review triggered and protective checks still run. |
| Emergency bypass | Audit record, approver, and post-merge follow-up created. |

Test both passing and failing states. Seeing one green PR does not prove policy blocks properly when conditions fail.

## Monitoring policy health

After rollout, track these indicators:

- Percentage of PRs with all required checks and valid reports.
- Wait time from PR creation until all checks complete.
- Failure rates caused by code defects, tests, scanners, missing data, or infrastructure.
- Count of PRs blocked because a check stopped emitting or changed name/context.
- Count of bypasses, reasons, and time to complete post-merge verification.
- Rate of new findings caught before merging.
- Incidents of stale approvals or missing Code Owner reviews.
- Percentage of target branches/repositories properly enforcing policy.

Do not optimize solely by reducing blocked PR counts. Removing checks from policy or loosening thresholds without justification increases green PRs while increasing risk. Evaluate alongside test outcomes, findings, incidents, and configuration audit logs.

## Checklist for setting up required checks

- [ ] Protected branches are identified and patterns match actual branch names.
- [ ] Required checks cover essential builds, tests, analyses, and Quality Gates.
- [ ] Check names are stable, unambiguous, and emitted by intended workflows.
- [ ] Aggregate checks do not pass when mandatory jobs fail, are wrongly skipped, or lack data.
- [ ] Results are bound to the exact latest commit and PR.
- [ ] Policies handling branch updates or merge queues have been verified.
- [ ] Approval counts, Code Owner reviews, and stale approval handling match risk.
- [ ] Changes to workflows, scanners, and branch policies require specialist review.
- [ ] PRs from forks are handled safely with least privilege and no secret exposure.
- [ ] Bypasses are restricted, approved, and logged in an audit trail.
- [ ] Pass, fail, skip, canceled, and missing-report cases have been tested.
- [ ] An owner is available to support check failures or unexpected policy blocks.
- [ ] Policy is reviewed periodically with a clear update process.

Configuring required checks via repository policy turns CI results and Quality Gates into enforceable merge conditions. Choose checks by risk, publish stable statuses bound to exact commits, pair Code Owner reviews with branch freshness rules, and govern fork PRs and bypass rights carefully. When policy is tested across both passing and failing paths and actively maintained by owners, repositories can prevent substandard changes while keeping the review workflow clear and operable.
