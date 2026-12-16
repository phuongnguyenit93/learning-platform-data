# Status Check Missing or Attached to the Wrong Commit

In a continuous inspection workflow, status checks indicate whether a commit or pull request (PR) has completed build, tests, static analysis, and the quality gate. When a check does not appear, stays pending indefinitely, or shows up on a different commit, teams may be unable to merge a PR even though CI ran—or worse, merge a change that was never fully inspected.

To diagnose accurately, distinguish three scenarios: the workflow was not triggered; the workflow ran without creating the check the repository expects; or the check was created yet attached to a different SHA, branch, PR, or context name. These scenarios have different causes and fixes. Adding another workflow or immediately editing required checks can mask symptoms without fixing the root cause.

This lesson falls under **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, chapter **Incident Diagnosis**. It covers inspecting status check lifecycles, verifying commit SHAs and event contexts, analyzing workflow triggers, API permissions, check identity, and branch protection, and establishing an evidence-based investigation workflow.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish workflow runs, jobs, check runs, and commit statuses.
- Identify the exact repository, commit SHA, branch, PR, and event producing a check.
- Diagnose workflows that do not run, missing checks, or checks attached to the wrong commit.
- Distinguish PR head SHA from synthetic merge SHA and merge-group SHA.
- Inspect triggers, branch/path filters, job conditions, concurrency, and cancellation.
- Inspect CI token or integration app permissions when creating checks/statuses.
- Cross-check check names/contexts and issuing sources against required checks.
- Handle duplicate check names, stale checks, reruns, and multiple workflows updating statuses concurrently.
- Design an aggregate check that does not bypass required jobs or produce false green results.
- Collect evidence and retest after configuration fixes.

## 2. Distinguishing Workflow, Job, Check Run, and Commit Status

These concepts are related but not synonymous.

| Concept | Meaning | Diagnostic question |
|---|---|---|
| **Workflow run** | One execution of a workflow triggered by an event or schedule. | Was the workflow triggered? |
| **Job** | A group of steps inside a workflow with its own dependencies and conditions. | Was the job scheduled, skipped, or failed? |
| **Step** | A single action or command inside a job. | Did the step creating/publishing the check run and complete? |
| **Check run** | Inspection outcome attached to a commit SHA, usually with a name, source app, and conclusion. | Does the check exist on the right SHA with the right name? |
| **Commit status** | A status with a context attached to a commit. | Which context was updated and what state was written? |
| **Required check** | A repository condition required prior to merging. | Do required name/source match the actual check? |

A successful workflow run does not guarantee all expected checks were created. A skipped job may not produce the check the team expects. A check run existing on the PR head SHA does not automatically satisfy a required check waiting on a merge candidate SHA, depending on platform and event type.

### Lifecycle Model

~~~mermaid
flowchart TD
    A[Push / PR / merge queue event] --> B[Workflow trigger evaluation]
    B -->|Trigger mismatch| X[No workflow run]
    B -->|Matched| C[Workflow run created]
    C --> D[Jobs scheduled]
    D -->|Skipped / cancelled| Y[No expected result]
    D -->|Executed| E[Build / tests / analysis]
    E --> F[Check run or commit status published]
    F --> G[Attached to repository + commit SHA + context]
    G --> H[Required-check evaluation]
    H --> I[PR merge eligibility]
~~~

When a check is missing, pinpoint where in the chain it dropped. If there is no workflow run, investigate triggers. If a run exists but the job did not run, investigate job conditions. If the job ran yet the check is missing, investigate the publisher and permissions. If the check exists yet the PR stays pending, inspect SHA, name, source app, and required-check configuration.

## 3. Identifying the Exact Expected Check

Before reading logs, record the check identity that the repository or PR is waiting for.

A check should be identified by the tuple:

- Repository and project.
- Full commit SHA.
- Check name or status context.
- Issuing source: CI provider, GitHub App, integration, or bot.
- Workflow/job producing the check.
- Event and branch/PR context.
- Run ID and attempt.
- Status: queued, in progress, success, failure, error, neutral, or skipped per platform.

Matching display names alone do not prove two checks are identical. Two different apps can emit checks with the same name on the same SHA; one workflow can also emit identically named checks on different SHAs.

### Recording PR Data

Collect:

1. Full repository and PR number.
2. Source branch and target/base branch.
3. Current PR head SHA.
4. Merge candidate or synthetic merge SHA if generated by the platform.
5. Required checks currently pending or missing.
6. Existing check runs/statuses on each relevant SHA.
7. Required app or integration name if policy binds the source.

Do not rely solely on branch names. A branch can receive updates while an older workflow still runs on a prior commit.

## 4. Checking Commit SHAs: Head, Merge, and Merge-Group

Attaching to the wrong SHA is a common reason checks run yet PRs still report missing checks.

### SHA Types to Distinguish

| SHA | Meaning |
|---|---|
| **Push SHA** | Commit pushed to a branch in a push event. |
| **PR head SHA** | Latest commit on the contributor's source/PR branch. |
| **PR merge SHA** | Synthetic commit created by the platform simulating merging PR with base branch; usage depends on event/provider. |
| **Merge-group SHA** | Commit representing a batch of changes tested in a merge queue. |
| **Base SHA** | Commit on the target branch when the event or workflow was processed. |

Some CI platforms expose multiple distinct SHA variables. In GitHub Actions, during a pull_request event, GITHUB_SHA typically represents the PR's merge commit on the synthetic ref; PR head SHA can be read from pull request metadata. On push, GITHUB_SHA is the pushed commit. On merge_group, workflows must inspect the merge group's SHA. Verify semantics per event and platform docs rather than applying one variable to all trigger types.

### Why Do Checks Attach to the Wrong Commit?

- Publisher reads head SHA while the required check waits on the merge candidate SHA.
- Workflow uses base SHA or default branch SHA instead of the event's SHA.
- A script reads HEAD from the workspace after checking out a ref different from the initial one.
- Job runs on an older commit yet publishes status onto a newer SHA.
- Workflow triggers on both push and PR, creating two checks on two different SHAs.
- Merge queue requires checks on merge-group SHA while workflow only listens to pull_request.
- Integration receives PR metadata yet uses the wrong repository or fork SHA.

### Handling Principles

1. Identify which SHA required-check evaluation inspects.
2. Identify which SHA of sources was actually checked out and tested.
3. Identify which SHA the publisher uses when creating checks/statuses.
4. Compare all three values and explain any divergence.
5. Standardize on a consistent convention per event and repository policy.
6. Ensure results publish strictly to the exact commit that was tested.

Do not fix this by publishing the same green status onto multiple SHAs just to clear PR pending states. That fabricates evidence: the merged commit may not be the commit that was checked.

## 5. Verifying Checkout Used the Right Revision

A workflow may trigger properly yet check out a different ref.

In logs, record:

- Event name and ref.
- Commit SHA from event payload.
- Actual commit SHA after checkout.
- Repository origin and sanitized remote URL.
- Base/head SHAs if it is a PR.
- Merge-group SHA if using a merge queue.

Shell example:

~~~bash
echo "event_ref=$CI_EVENT_REF"
echo "event_sha=$CI_EVENT_SHA"
echo "checkout_sha=$(git rev-parse HEAD)"
echo "branch=$(git branch --show-current)"
git show -s --format='%H %P %s' HEAD
~~~

CI_EVENT_REF and CI_EVENT_SHA are placeholders; map them to real provider variables. Never print the full environment, which can leak tokens or secrets.

If checkout SHA mismatches the expected revision, check:

- Does the checkout action/task use default ref or an explicit ref?
- Did the workflow check out base branch instead of PR head/merge ref?
- Did a later step move HEAD or check out a sub-repository?
- Did a shallow clone omit commits needed for merge-base or diff?
- Are submodules and generated sources at the right revision?

## 6. Diagnosing Workflows Not Triggered

Without a workflow run, checks cannot be created. Check triggers before investigating publishers.

### Event Triggers

Verify the workflow listens to the right events:

- Push to branch.
- Pull request opened, synchronized, or reopened.
- Merge queue/merge group.
- Release or tag.
- Scheduled run.
- Workflow dispatch or integration event.

A workflow listening only to push will not run automatically for all PR events. A workflow listening only to pull_request may not run for merge queues unless the matching event is declared.

### Branch Filters

Check whether branch patterns match source branch or target branch per provider semantics. Watch for:

- Wildcard patterns and include/exclude ordering.
- Branch names with slashes, prefixes, or special characters.
- Filters applying to head branch vs. base branch.
- Whether the workflow file exists on the branch/ref the provider evaluates for the event.

### Path Filters

Path filters skip workflows when diffs touch no files inside the pattern. This saves cost, yet can leave required checks missing for PRs modifying only files outside the pattern.

Verify:

- Which changed files the path filter inspects.
- Whether workflow files, build configs, or shared scripts fall inside the pattern.
- Whether shared library changes should trigger consumer modules.
- How the provider represents required checks when the entire workflow is skipped.

Never assume a skipped workflow is always treated as pass or always treated as fail. Required-check behavior depends on platform and check creation mechanics. Test with a PR touching only files outside the path filter to confirm.

### Workflow Files and Execution Permissions

Check that the workflow file is valid and recognized by the provider; the repository allows Actions/CI execution; the workflow is not disabled or blocked by org policy; and fork events are not restricted under security policies.

## 7. Diagnosing Skipped Jobs or Steps

When a workflow run exists yet expected checks are missing, job conditions or dependencies may be responsible.

Causes:

- Job has an incorrect branch/PR label condition.
- Job depends on a prior job that failed or skipped.
- Condition runs only on the default branch.
- Matrix job generates a name differing from the configured required check.
- Check-publishing step skipped due to a wrong condition.
- Workflow exits early after failure and skips the aggregation step.
- Concurrency groups cancel older runs when new commits arrive.

### Checking Job Dependencies

Redraw the dependency graph and find which job emits the required check. If an aggregate job depends on multiple jobs, determine how it handles:

- A failed job.
- A legitimately skipped job.
- A cancelled job.
- A job producing no report.
- An unfinished job.

The aggregate job should run with appropriate semantics to gather upstream job states. However, it must never convert a failed or missing required job into a pass.

### Skipped Does Not Mean Passed

Distinguish:

- **Skipped by design:** step does not apply per defined policy.
- **Skipped unexpectedly:** misconfigured condition or bypassed dependency.
- **Not run:** no execution evidence.
- **Pass:** step ran and satisfied conditions.

If a check is required, clarify whether skipping is acceptable or must yield a neutral/intermediate status. Never use skipped to mask an unexecuted step.

## 8. Checking Check Names and Status Contexts

Branch protection or rulesets typically reference check names/status contexts. If names change after editing workflows, jobs, or matrices, the repository keeps waiting for the old name.

### Common Causes

- Workflow or job renamed.
- Matrix jobs append OS/JDK/module suffixes.
- One old check split into multiple new checks.
- Check name differs in spaces, punctuation, or capitalization.
- Two workflows emit the same check name.
- Check run name differs from commit status context.
- Required check binds to a specific source app.

### Reconciliation Process

1. Open the checks/statuses list on the exact commit SHA.
2. Record exact name, status, and source app.
3. Open branch protection/ruleset and note required check name/source.
4. Compare character by character, including spaces and matrix suffixes.
5. Check whether the check originates from the required app.
6. Update configuration to match actual names or stabilize check naming in the workflow.

Never switch a required check to a similar-looking name just to pass a PR. Confirm the new check performs all policy-required quality checks first.

### Using a Stable Aggregate Check

For pipelines with matrices or multiple jobs, create a single aggregate check with a stable name, e.g., "Continuous Inspection". This check passes only when all required jobs complete per policy. Matrix jobs can then adjust internal names without forcing branch protection updates for each combination.

An aggregate check must:

- Wait for all required jobs.
- Distinguish fail, error, skipped, and not applicable.
- Verify reports belong to the right commit.
- Never pass if a mandatory result is missing.
- Link to detailed jobs/reports.

## 9. Checking Permissions to Create Checks or Commit Statuses

Workflows may succeed while the publisher lacks permissions to write checks/statuses.

### Check Sources

Checks can be emitted by:

- CI provider natively from workflow jobs.
- GitHub App or integration app.
- A bot using a token/API.
- A script calling the Checks API or Commit Status API.
- An external analysis service posting results back to the repository.

Identify the exact component responsible for publishing. Never assume all checks share the same token or app.

### Permissions to Inspect

For publishers using the GitHub API, permissions such as checks: write may be needed for check runs or statuses: write for commit statuses, depending on the API used. Integration apps must also be installed on the right organization/repository with appropriate permissions. Native Actions job checks are managed natively by the platform; do not grant extra API permissions to workflows unless custom publishing steps exist.

Check:

- Is the token expired or revoked?
- Does the token belong to the right repository/organization?
- Does the app installation cover this repository?
- Are permission scopes sufficient for the endpoint called?
- Does organization policy restrict apps or workflow tokens?
- Are fork PRs restricted from secrets/tokens by security policy?
- Did the API return 401, 403, 404, 422, or rate limit responses?

### Do Not Over-Privilege

Grant least-privilege permissions to publishers. A bot that only creates checks should not hold repository admin or source write rights unnecessarily. Never log tokens; log only HTTP status, request ID, and sanitized error categories.

## 10. Fork PRs and Privileged Workflows

PRs from forks usually have lower trust levels than workflows on protected branches. Platforms may withhold secrets or write tokens so untrusted code cannot exfiltrate credentials.

This can cause:

- Scanner failing to upload reports.
- Bot failing to post commit statuses.
- Checks from external apps failing to appear.
- Workflows executing only read-only steps.
- Privileged workflows not triggering as expected.

Inspect event types and actual token permissions. Never fix this by handing high-privilege write secrets to jobs running fork code. When a separate integration status is needed, use an isolated architecture: untrusted jobs generate safe input data only; privileged publishers verify source and metadata before posting checks without running untrusted artifacts/scripts inside the same trust boundary.

## 11. Merge Queues and Merge-Group Checks

Repositories using merge queues may require checks on a merge-group commit rather than only the PR head SHA.

If a workflow listens solely to pull_request, checks may appear on the PR yet the merge queue reports missing checks. Do the following:

- Verify whether the repository uses a merge queue.
- Check for merge_group or the provider's equivalent event.
- Verify the workflow runs on the merge-group SHA.
- Ensure required checks are created on the exact merge-group commit.
- Confirm concurrency does not cancel merge-group runs before completion.
- Do not reuse PR head reports if the merge-group commit includes queued changes from other PRs.

Merge-group validation must inspect the intended combined contents. An individual PR passing does not prove the queued batch still passes.

## 12. Concurrency, Cancellation, and Reruns

Multiple pushes to a PR spawn multiple workflow runs. If concurrency policies cancel older runs, checks on old SHAs can stay pending/cancelled while checks on the new SHA have not finished.

### Scenarios

- New commit pushed while old run is active.
- Two workflows running concurrently for push and pull_request.
- Retry/rerun creates a new attempt while UI displays older attempts.
- Publisher job cancelled before emitting check.
- Check published, yet run later superseded or staled.

### How to Investigate

- Compare run IDs and attempts against commit SHAs.
- Identify the latest run for PR head and merge candidate.
- Inspect whether concurrency group keys use suitable repository/PR/ref identifiers.
- Determine whether the old run was cancelled or merely slow.
- Confirm whether the publisher executed in the current attempt.
- Never use a green check from an older commit as evidence for a newer commit.

### Design Principles

Concurrency may cancel older runs to save compute, yet pipelines must guarantee the new commit gets its corresponding required checks. For publish/finalize jobs, consider cancellation rules carefully and prevent older runs from overwriting newer runs' statuses.

## 13. Two Workflows Creating the Same Check

A repository may run workflows on both push and pull_request. If both emit identically named checks, PRs show confusing states or required checks bind to an unintended source.

Signs:

- Two checks share a name yet differ in app/source.
- One check passes while the other stays pending.
- One workflow runs on head SHA while the other runs on merge SHA.
- Check status flips after another workflow finishes.
- Branch protection reports missing required check despite a similarly named check existing.

How to handle:

- Designate one authoritative source per required check.
- Use stable, workflow/job-namespaced check names where needed.
- Remove redundant triggers if unneeded.
- If both events are required, distinguish checks clearly by purpose and SHA.
- Never let a bot and native CI write to the same context without coordination.

## 14. Using API/CLI to Inspect Checks on the Exact SHA

When the UI omits details, query check runs and commit statuses for the specific commit. Use appropriate read permissions and never print tokens.

Example with GitHub CLI after identifying owner, repository, and SHA:

~~~bash
gh api repos/OWNER/REPO/commits/SHA/check-runs
gh api repos/OWNER/REPO/commits/SHA/status
~~~

These commands illustrate querying the Check Runs API and Commit Status API. Replace OWNER, REPO, and SHA with real values; avoid branch names when inspecting an exact revision.

When reading output, record:

- Check run name/context.
- App/integration ID or source.
- Returned head SHA.
- Status and conclusion.
- Started/completed timestamps.
- External ID or details URL if present.
- Count of checks/statuses on the SHA.

If the API returns empty results, confirm the SHA belongs to that repository and the token has read access. Empty does not automatically mean CI never ran; you may be querying the wrong repository or SHA.

## 15. Symptom and Root Cause Matrix

| Symptom | Possible cause | Evidence to inspect |
|---|---|---|
| No workflow run | Event/branch/path filter mismatch, workflow disabled, or policy blocked. | Event payload, trigger config, repository Actions settings. |
| Workflow run exists yet job missing | Job condition false, dependency skipped, or matrix produced no combinations. | Job graph, evaluated conditions, and workflow logs. |
| Job passes yet required check pending | Check name/source mismatch or check attached to another SHA. | Checks API on exact SHA and branch protection rules. |
| Check appears on PR head yet not merge candidate | Publisher used head SHA while policy awaits merge SHA. | Head/base/merge SHAs and publisher target SHA. |
| Check appears on older commit | Older run finished after new push or publisher used stale SHA. | Run ID, attempt, timestamps, and SHA. |
| Check publisher returns 403 | Token/app lacks permission or installation scope. | API response, token identity, and app permissions. |
| Check name changed after workflow refactor | Job/workflow/matrix name changed. | Actual check name and required check config. |
| Merge queue reports missing check | Missing merge_group trigger or check on wrong SHA. | Merge-group event, SHA, and workflow run. |
| Fork PR missing scanner status | Secrets/tokens restricted or integration lacks permissions. | Event type, permissions, and app installation. |
| Two same-named checks show different states | Multiple workflows/apps publishing same context. | Source app, run ID, SHA, and workflow identity. |
| Check pending after cancellation | Publisher/finalizer cancelled or new run has not created check yet. | Concurrency config, cancellation reason, and run attempts. |

## 16. Ordered Investigation Process

To avoid changing multiple settings at once, follow this chain:

1. **Capture state:** PR, repository, required check name/source, and awaited SHA.
2. **Find workflow run:** is there a run for that event? If not, inspect triggers.
3. **Check job graph:** was the check-producing job scheduled, skipped, failed, or cancelled?
4. **Verify revisions:** do event SHA, checkout SHA, and publish SHA align with policy?
5. **Inspect publisher:** which step/API/app emits the check, and what are its responses and permissions?
6. **Reconcile check identity:** do name/context, app source, and SHA match the required check?
7. **Inspect concurrency/reruns:** did an older run or another publisher overwrite state?
8. **Check branch protection/ruleset:** does the required check still specify the exact name and source?
9. **Fix one cause:** adjust trigger, SHA mapping, permissions, or name per evidence.
10. **Rerun and verify:** push a commit/run, query checks on the exact SHA, and verify merge policy.

Record hypothesis, pre-fix evidence, changes applied, and post-fix outcomes. Changing multiple variables simultaneously obscures the true root cause.

## 17. Designing a Reliable Aggregate Check

For pipelines with multiple jobs such as compile, tests, coverage, and static analysis, an aggregate check provides a single conclusion point for the PR.

An aggregate check must:

- Have a stable name declared in branch protection/rulesets.
- Run on the exact event revision and SHA the repository expects.
- Wait for all required jobs to complete or explicitly determine non-applicable status.
- Read results from the exact workflow run and commit.
- Never pass if a mandatory job fails, errors, or lacks reports.
- Reject artifacts from other commits.
- Record failure reasons and links to individual jobs/reports.
- Have only one authoritative publisher for that check.

### Status Aggregation Table

| Job | Status | Required? | Aggregate check outcome |
|---|---|---|---|
| Compile | PASS | Yes | Continue evaluation. |
| Unit tests | FAIL | Yes | FAIL. |
| Coverage | PARTIAL | Yes | Incomplete; do not pass. |
| Static analysis | PASS | Yes | Continue evaluation. |
| Docs lint | SKIPPED | Not applicable per policy | Non-blocking if skip condition verified. |

In this example, unit tests failed, so the aggregate check must fail even though other steps passed. Partial coverage must also be surfaced rather than treated as zero coverage or pass.

## 18. Checking Required Checks Configuration

When the check actually exists on the exact SHA yet the PR still blocks merging, inspect branch protection or repository ruleset settings.

Verify:

- Does the required check name match identically?
- Is the check required from a specific app/integration?
- Are both legacy branch rules and newer rulesets applying simultaneously?
- Was the required check renamed after a workflow refactor?
- Was a required workflow skipped due to path filters?
- Does merge queue require a distinct check on the merge-group SHA?
- Does the branch rule target the right repository and target branch?

Update required-check policies only after verifying the replacement check carries equal assurance. When replacing granular checks with an aggregate check, prove the aggregate waits on and enforces every mandatory condition.

## 19. Post-Fix Testing

Do not test only the single failing PR. Verify relevant events and paths:

| Scenario | What to confirm |
|---|---|
| Push to branch | Check attaches to exact push SHA. |
| Open PR | Workflow runs on right event and check attaches to policy-defined revision. |
| Push new commit to PR | Old check does not satisfy new commit's check. |
| PR changes only files outside path filter | Skip and required-check behavior clearly defined. |
| Fork PR | Safe permissions preserved and status behavior understood. |
| Rerun workflow | New attempt does not corrupt states of other SHAs or runs. |
| Both push/PR triggers active | No duplicate checks or source conflicts created. |
| Merge queue | Check created on merge-group SHA. |
| Publisher loses permissions | Pipeline reports publish error clearly rather than false pass. |
| Job cancelled | Check reflects appropriate state and new run gets its check. |

After fixing, archive evidence including commit SHA, run ID, job logs, check identity, and required-check evaluation status. One passing PR is insufficient if other events still attach checks incorrectly.

## 20. End-to-End Example: PR CI Runs Yet Branch Protection Stays Pending

A PR updates source code. CI shows workflow "Java Quality" succeeded, yet branch protection still says required check "Continuous Inspection" is waiting.

### Investigation

1. Open the PR and note current head SHA.
2. Identify the event as pull_request; note the merge candidate SHA used by the platform.
3. Inspect workflow run: compile, tests, and analyzer jobs all passed.
4. Inspect checks on the exact SHA awaited by required-check evaluation.
5. Discover check "Java Quality" was posted on head SHA, while required check "Continuous Inspection" is missing from merge SHA.
6. Inspect configuration: workflow publisher read head SHA metadata and an outdated check name.

### Remediation

- Designate one authoritative aggregate check named "Continuous Inspection".
- Have the publisher resolve SHA according to event semantics and the revision actually tested.
- Ensure the workflow listens to necessary events, including merge queue if enabled on the repository.
- Update required-check configuration after verifying the new check covers all required jobs.
- Rerun the PR and query checks on the exact SHA.

### Verification

The PR is eligible only when the aggregate check appears on the right revision, comes from the expected publisher source, and bases its conclusion on all required jobs. Never copy passing status from head SHA to merge SHA if the two revisions differ in content.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Looking only at workflow run status. | Misses whether checks were created on the right SHA. | Inspect check runs/statuses separately. |
| Using one SHA variable for all events. | Checks attach to wrong head, merge, or merge-group commit. | Map SHA per event and policy. |
| Changing required checks immediately on pending. | May bypass real mandatory checks. | Verify check identity and assurance level before changing. |
| Adding duplicate workflows to "test." | Multiple checks share name and source, obscuring authority. | Inspect existing runs and keep one publisher. |
| Granting broad write tokens to fork PRs. | Untrusted code could access secrets/write scopes. | Separate trust boundaries and enforce least privilege. |
| Ignoring path-filter behavior. | PR lacks required checks and stays pending. | Design neutral/placeholder checks or triggers; test skip semantics. |
| Neglecting merge queues. | PR passes yet merge group lacks checks. | Listen to merge-group events and post to right SHA. |
| Reusing green checks from older commits. | Unchecked new commits might merge. | Tie runs/checks to exact revisions and reject stale evidence. |
| Letting multiple workflows write one context. | Status gets overwritten or displays conflicts. | Assign an authoritative source and clear check names. |
| Ignoring API responses. | Publisher hits permission errors while pipeline reports green. | Check response, log request ID, and fail per policy. |

## 22. Status Check Diagnostic Checklist

### Identity and SHA

- [ ] Recorded repository, PR, branch, and required check name/source.
- [ ] Identified head SHA, merge SHA, base SHA, or merge-group SHA as appropriate.
- [ ] Checkout SHA and publish SHA reconciled against tested revision.
- [ ] Old commit checks not used as proof for new commits.

### Workflow and Jobs

- [ ] Event triggers and branch/path filters match.
- [ ] Workflow file enabled and accepted by provider.
- [ ] Check-producing jobs not unexpectedly skipped/cancelled.
- [ ] Dependency graph and matrix job names inspected.
- [ ] Merge queue events supported if repository uses merge queues.
- [ ] Concurrency/reruns cannot let older publishers overwrite newer status.

### Publisher and Required Checks

- [ ] Exact publisher identified: native CI, app, bot, or API script.
- [ ] Token/app holds least-privilege required permissions and right repo scope.
- [ ] Check name/context matches required-check configuration identically.
- [ ] Check source app complies with policy if constrained.
- [ ] Only one authoritative source exists for the required check.
- [ ] Aggregate check never passes when required reports are missing or jobs fail.

### Evidence and Verification

- [ ] Inspected workflow runs, job logs, API responses, and checks on exact SHA.
- [ ] Captured run ID, attempt, timestamp, and analysis/build identity.
- [ ] Tested push, PR, fork, path-filter, rerun, and merge queue as applicable.
- [ ] Confirmed PR passes only when the exact commit is tested.
- [ ] Configuration changes and post-fix outcomes documented.

Missing status checks or checks attached to the wrong commit usually stem from event, revision, publisher, or check identity issues. By tracing the lifecycle from trigger to workflow, job, publisher, SHA, and required-check evaluation, teams can pinpoint the exact break. Only when checks come from one authoritative source, bind to the exact tested commit, and aggregate every mandatory condition does continuous inspection deliver trustworthy evidence for merge decisions.