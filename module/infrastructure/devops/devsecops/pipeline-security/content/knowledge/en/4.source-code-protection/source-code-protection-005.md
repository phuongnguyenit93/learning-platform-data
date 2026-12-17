# Required Checks and Verifying the Exact Status Sender

## Why check status is a security boundary

Before a source code change is merged, development teams typically require pipelines to run tests, code analysis, dependency scans, configuration checks, and security policy evaluations. Results are displayed as statuses or checks on a commit or pull request. A green status is commonly interpreted as meaning the change meets the criteria to merge.

That status is actually an assertion submitted by an account or integration system to the source code management platform. If the platform only checks the check name and a `success` state without verifying the exact sender, an actor with status-write permission can spoof the result. A check sharing the same name as a security check could be created by another app, an untrusted workflow, or a run tied to a different commit. Branch protection rules may then show green even though the real check never ran.

Within **DEVSECOPS_PIPELINE_SECURITY**, required checks serve as a security gate between source code changes and merge authority. The gate must bind results to the exact commit, exact repository, exact trusted CI workflow or application, exact check type, and exact policy. Verifying the status sender is also part of least privilege: only the designated CI identity should have permission to report results that the merge process relies upon.

After completing this lesson, readers will be able to:

- Explain the role of required status checks and check runs in branch protection.
- Distinguish between commit statuses, check runs, check suites, and workflow results.
- Identify status issuers and bind checks to the exact app, commit SHA, and repository.
- Recognize check spoofing, check name collisions, stale statuses, and results attached to the wrong commit.
- Design fail-closed gates, control status-write permissions, and protect the workflows generating results.
- Audit the configuration, execution, skipping, and exception approvals for required checks.

## 1. What does a status check confirm?

A status check is a signal indicating that a verification process ran and reported a result for a specific commit. Common examples include:

- Unit tests and integration tests.
- Linting, formatting, and type checking.
- Static Application Security Testing (SAST).
- Software Composition Analysis (SCA) and license checks.
- Secret scanning, IaC configuration checks, and container image scanning.
- Policy checks for workflows, manifests, branches, and releases.
- Build provenance, signature, and approval checks.

A `success` status is only meaningful when you know **who sent it, which commit it is for, which check ran, what configuration was used, and whether the result was generated from trusted inputs**. A green status does not by itself prove the code is safe, does not prove the artifact was signed, and does not replace build provenance verification. It is simply one piece of evidence in the merge decision.

Distinguish between three objects:

| Object | Meaning | Questions to verify |
|---|---|---|
| Commit status | A status bound to a commit SHA and context, e.g., `ci/unit-tests` | Which context was updated, which app/identity sent it, and which SHA received the status? |
| Check run | A check execution created by an integration app with a name, status, and conclusion | Which app created the check, which repository and SHA does it belong to, and what is the conclusion? |
| Check suite/workflow run | A group of checks or a workflow run comprising multiple jobs | Which workflow executed, which config version ran, and did all mandatory jobs finish? |

On GitHub, commit statuses and the Checks API are two related but distinct mechanisms. Commit statuses are typically identified by context; check runs have a name, status, conclusion, and link to the GitHub App that created them. GitHub Actions also exposes jobs as check runs. Other platforms may use different terminology and API models, so when integrating, pinpoint the exact object branch protection evaluates.

Statuses/checks are bound to a **specific commit SHA**, not an abstract branch. A successful run on commit A does not automatically remain valid for commit B, even if both commits belong to the same pull request or branch name. Whenever a pull request receives new commits, mandatory conditions must be re-evaluated per platform policy and branch protection settings.

## 2. Required status checks and merge conditions

Required status checks are the list of results the platform must receive before allowing a merge into a protected branch. A policy may require tests, security scans, and an aggregated gate check. These checks need stable names, clear owners, and predefined success criteria.

Example set of required checks:

| Required check | Verification scope | Passing criteria |
|---|---|---|
| `source-policy / workflow-review` | Changes to workflows, build scripts, and policies | Sensitive changes have the right owner reviews |
| `quality / unit-tests` | Unit tests on candidate commit | All mandatory tests complete successfully |
| `security / sast` | Source code analysis | No findings exceeding blocking policy thresholds |
| `security / dependency-review` | Direct and transitive dependencies | Dependency sources and changes are approved |
| `pipeline / required-gate` | Aggregation of mandatory conditions | All required results are valid on the same commit |

Avoid requiring excessive duplicate checks or checks without accountable owners. The required checks list should reflect conditions that genuinely prevent dangerous changes from merging. Informational checks should be separated from merge-blocking checks.

### Strict and loose policies

Some platforms, including GitHub branch protection, offer options to require the pull request branch to be up to date with the target branch before merging (strict) or to allow merging once the current commit's checks pass even if the branch lags behind the target branch (loose).

- **Strict:** requires updating with the base branch and re-running checks on the latest commit. This reduces the risk of merging tested changes into a diverged code state, though it can trigger re-runs when the base branch changes frequently.
- **Loose:** allows merging once pull request branch checks pass without requiring an update against the base branch. This reduces re-runs, but can merge changes into an untested integrated state.
- **Merge queue:** when supported by the platform, validates the commit or merge group the queue intends to integrate. Workflows must listen to the right merge queue event, such as `merge_group` in GitHub Actions, so required checks execute on that integration candidate.

Policies must match the repository's rate of change and risk profile. Regardless of the mode chosen, checks must validate the exact commit being merged or the exact merge group evaluated by the platform.

## 3. Verifying the exact status sender

This is the core control point. A check name is not a check's identity. A string like `security/sast` can be submitted by multiple different workflows or applications. If branch protection merely trusts that name having a `success` status, an unauthorized source can post a result under the same name.

### Binding the check issuer

On GitHub, when configuring a required status check, you can select the expected GitHub App as the source creating that check. When an expected source is set, the platform can require the check to originate from the selected App. If no specific source is selected, users or integrations with appropriate write access to the repository may be able to update statuses for the corresponding context.

Configuration should follow these principles:

1. Identify the exact CI app generating the required check: GitHub Actions, a CI provider's GitHub App, or an internal integration.
2. Select the corresponding expected source when supported by the platform.
3. Grant only the permissions needed for that app to create checks or commit statuses.
4. Do not grant status-write permissions to workflows, bots, or users not responsible for reporting results.
5. Record the App ID/installation or equivalent identity in configuration and audit records.
6. Attempt to send a check with the same name from another source in a test environment to confirm it cannot satisfy the required check.

If using an external GitHub App to create check runs, the app typically requires appropriate Checks permissions, such as `checks: write`. If an integration updates commit statuses, it requires corresponding Statuses permissions, such as `statuses: write`. Grant permissions scoped to needed repositories, review installations, and revoke permissions when integrations are retired. Never grant these permissions to all CI jobs just because one job in the system needs to report status.

### Distinguishing App identity from user identity

A check created by a GitHub App typically carries the App's identity; a commit status may reflect the actor or integration posting the status. Never rely solely on the username running the pipeline or a bot's display name as evidence. Display names can change or collide; rely on application identifiers, installation IDs, repositories, and SHAs verified by the platform's authentication mechanisms.

For self-built CI systems, maintain a dedicated workload identity to report results. Tokens or credentials used to post statuses must be issued to that service account/App, scoped by repository and lifetime. Regular users and jobs executing untrusted code must not share the same credentials.

## 4. Spoofing patterns and status discrepancies

### Check spoofing: faking a check with the same name

An untrusted integration with commit-status update permissions can submit a context matching a required check name and report `success`. If policy does not bind the source, the platform may consider the condition met even though the real security CI never ran.

Example: branch protection requires `security / sast`. Another script or App creates a commit status with that same context and a `success` state. Reviewers see a green check and assume SAST completed.

Controls: select the expected source App, restrict `statuses: write`/`checks: write` permissions, use clear check names, and verify the App ID or sender in events. A check name is merely a business identifier key, not an authentication mechanism.

### Check name collision: duplicate check names

Two workflows may define jobs with the same name. Branch protection or reviewers then struggle to tell which check is authoritative. A simple test workflow could accidentally produce a check matching the name of a security workflow.

Controls:

- Use unique names, namespaced by team and function, such as `security / sast` or `pipeline / required-gate`.
- Avoid reusing identical job names across multiple workflows if the platform aggregates checks by name.
- Maintain an inventory of required checks detailing owners, source workflows, and expected Apps.
- When renaming a check, update branch protection concurrently and verify on a test pull request before broad rollout.

### Replay or stale statuses

A `success` result from a previous run can be misapplied to a new commit if an integration does not bind statuses to a SHA, or if an internal system caches results by branch instead of commit. A green check on `main` does not prove the current pull request passed checks.

Controls:

- Bind every check to a specific repository ID and commit SHA.
- Never look up the "latest run on the branch" to conclude status for the commit under review.
- When commits change, re-evaluate required checks against the new SHA.
- For webhooks that may be redelivered, check delivery/event IDs and process idempotently; do not treat an old webhook as a new run.
- If a check has a validity period, define TTLs and re-run conditions for time-dependent data such as advisories or policies.

### Reporting status for the wrong commit

A CI system may build a merge ref, head SHA, or merge group SHA depending on the event. If the integration posts results to a different SHA than the one branch protection evaluates, the check may have no effect or create a false impression that the commit was tested.

Controls:

- Determine the exact SHA field for each trigger; do not infer SHAs from branch names.
- Log the head SHA, base SHA, and merge SHA in pipeline logs.
- For pull requests, distinguish between the contributor's head commit and the temporary merge commit the platform uses to test integration.
- For merge queues, accurately identify the merge group SHA and run checks on that object.
- Before reporting `success`, verify the SHA of the artifact/test result matches the SHA reported in the status/check.

### Skipped or incomplete checks

A workflow may be skipped due to path filters, branch filters, or job conditions. If a required check is never created, the platform may leave it `pending` and block merging. In some cases, a skipped job is treated as successful by platform rules; this can be dangerous if skip conditions inadvertently bypass a mandatory security step.

Controls:

- Ensure a mandatory workflow or aggregator job is always created for pull requests.
- If a job may be skipped conditionally, clearly specify whether skipping is permitted by policy and log the reason.
- Never let a security check vanish simply because changed files or branches failed to match a filter without evaluating the impact.
- Distinguish policy-approved "not applicable" from "failed to run", "no result received", or "errored".
- When a mandatory check does not run, the gate must report `pending`/`fail` or require explicit handling—never infer `pass`.

## 5. Protecting workflows that generate statuses

Binding the expected source only proves the check came from the designated App. It does not prove the workflow or configuration that the App executed is trustworthy. If a contributor can modify the workflow, check script, or policy used to produce the check, they can make the trusted App report a false result.

Therefore, protecting check senders must go hand in hand with protecting configuration sources:

- Manage CI workflows, build scripts, scan scripts, policies, and runner configs as sensitive code.
- Use `CODEOWNERS` or equivalent mechanisms to require owner reviews for changes in workflow directories, security scripts, and policies.
- Protect main branches with required reviews, status checks, and merge rules; restrict bypass rights.
- Use workflows or CI Apps that execute check logic from trusted configurations. When checking pull request code, cleanly separate trusted check configurations from the candidate code being executed.
- Do not grant secrets or status-write tokens to jobs executing untrusted pull request code.
- Never use `pull_request_target` to check out and run pull request code in a context holding target repository secrets or write permissions.
- Pin external actions, reusable workflows, and tools to immutable revisions where possible; review pipeline dependency updates.

A common pattern is letting a check-creating CI App read commits and run tests inside an isolated runner. The job executing pull request code gets minimal permissions and holds no privileged status-reporting tokens. A trusted orchestrator receives verified results and updates the required check. Prevent candidate code from directly calling the API with the orchestrator App's credentials.

## 6. Designing least-privilege permissions for status reporters

Permission to create checks affects merge decisions. Treat it as a security privilege requiring dedicated governance.

| Component | Typical required permissions | Permissions to avoid |
|---|---|---|
| PR lint/test job | Read code and write job outputs within CI scope | Arbitrary commit status writes, release package writes, production deploys |
| Security scanner | Read code and dependencies, write reports to allowed locations | Modifying branch protections, self-approving exceptions, accessing signing keys |
| CI App/check orchestrator | Create check runs or commit statuses for installed repositories | Repository admin rights or unnecessary code write access |
| Release workflow | Artifact publish permissions after passing policies | Sharing a single token with deploy rights across all environments |
| Deployment identity | Deploy rights scoped to assigned app/environment | Writing statuses arbitrarily across repositories or editing source workflows |

With GitHub Actions, declaring minimal default permissions for workflows helps prevent over-privileged tokens:

```yaml
name: pull-request-quality

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  unit-tests:
    name: quality / unit-tests
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<PINNED_COMMIT_SHA>
      - name: Run unit tests
        run: ./scripts/test.sh
```

This example only illustrates a test job reading code and creating a check run managed by GitHub Actions. There is no need to grant `checks: write` or `statuses: write` to a job that merely runs tests if it does not directly call the API to post statuses. In real deployments, replace placeholders with verified commit SHAs for actions and verify whether invoked scripts are safe against pull request code.

If using an external App to report statuses, separate the App's credentials from code-executing jobs. Install the App only on required repositories and grant only needed Checks or Statuses permissions. Secrets used to verify webhooks must be stored in a secret manager, rotated, and kept out of logs.

## 7. Creating a reliable aggregated required gate

A repository with multiple workflows may encounter situations where certain checks only run when specific conditions hold. To give branch protection one clear condition, create an aggregator job that always runs and evaluates the outcomes of required jobs.

The GitHub Actions example below illustrates the concept. `pipeline / required-gate` is the sole check required in branch protection; child jobs supply results to the gate:

```yaml
name: pull-request-gates

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  unit-tests:
    name: quality / unit-tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<PINNED_COMMIT_SHA>
      - run: ./scripts/test.sh

  security-scan:
    name: security / sast
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<PINNED_COMMIT_SHA>
      - run: ./scripts/sast.sh

  required-gate:
    name: pipeline / required-gate
    if: always()
    needs: [unit-tests, security-scan]
    runs-on: ubuntu-latest
    steps:
      - name: Enforce required results
        shell: bash
        env:
          UNIT_TESTS_RESULT: ${{ needs.unit-tests.result }}
          SECURITY_SCAN_RESULT: ${{ needs.security-scan.result }}
        run: |
          test "$UNIT_TESTS_RESULT" = "success"
          test "$SECURITY_SCAN_RESULT" = "success"
```

In real configurations, GitHub Actions expressions must follow `${{ ... }}` syntax. The two `env` lines pass job results into environment variables. Because the gate uses `if: always()`, it runs even after dependent jobs fail or get skipped, and fails the gate if any result is not `success`.

If a job is allowed to be skipped by policy, encode that condition explicitly in the gate and log the reason. Never turn `skipped` into `pass` by default. An aggregated gate must also be protected like a sensitive workflow and maintain a stable, unique name.

For workflows with path filters, instead of letting the entire workflow disappear, run a lightweight workflow that always creates the aggregated check and then determines which jobs actually apply. If no checks apply, the gate must record a "not applicable" decision per approved policy. This prevents confusion between a valid non-applicable check and a missing check result.

## 8. Verifying webhooks and results from CI Apps

If an organization operates a CI App or internal service receiving webhooks from the SCM platform, sender verification cannot rely solely on the JSON payload. Payloads can be replayed, sent for the wrong repository, or spoofed if the webhook endpoint does not validate signatures.

A webhook verifier should check:

1. **Webhook signature:** verify HMAC/signatures per provider specification, e.g., GitHub's `X-Hub-Signature-256` header using a protected webhook secret.
2. **Repository identity:** check repository ID and `owner/repository` against permitted installations; do not rely solely on repository name.
3. **App/installation identity:** verify App ID and installation ID match the registered integration.
4. **Commit identity:** verify the SHA in the event matches the SHA the pipeline executed and the SHA branch protection evaluates.
5. **Check identity:** verify name/context, check run ID, workflow or check type, and creating App.
6. **Result:** accept only valid conclusions per policy; `pending`, `cancelled`, `timed out`, or missing data must not be interpreted as `success`.
7. **Freshness and idempotency:** store delivery ID or event ID, prevent unintended duplicate processing, and control replayed old webhooks.
8. **Audit:** record who sent it, which App, repository/SHA, result, timestamp, and evaluated policy version.

Never log webhook secrets, access tokens, or sensitive data. If verification fails, reject the required status update and raise an investigable alert. When receiving multiple events for the same check, process according to the latest valid state and prevent stale events from overwriting newer results.

## 9. Handling fail, pending, skipped, and neutral outcomes

A safe gate must predefine how every possible status is handled. Do not focus solely on `success`.

| Outcome | Operational meaning | Recommended decision |
|---|---|---|
| `Success` | Check completed and passed policy | Allow past gate if sender, SHA, and check identity are valid |
| `Failure/error` | Check completed but failed or encountered an error | Block merge, surface reason, and require remediation |
| `Pending/in progress` | Check has no final conclusion yet | Wait; block merge |
| `Skipped` | Job did not run due to condition or skipped dependency | Accept only if explicitly allowed by policy and confirmed by aggregated gate |
| `Neutral` | Non-pass/fail outcome per platform mechanics | Accept only if explicitly defined by check type and policy |
| `Cancelled/timed out` | Check was cancelled or failed to finish within timeout | Do not treat as `success`; re-run or require intervention |
| `Missing/unknown` | Check not received or sender/outcome indeterminate | Fail closed: block merge until verified |

On GitHub, required checks have rules governing accepted conclusions where `success`, `skipped`, or `neutral` may be considered passing depending on check type and settings. Thus, if a security job can be skipped, ensure conditional logic does not allow accidentally bypassing a mandatory check. An aggregated gate should translate team policy into a single, easily auditable result.

Fail-closed does not mean every infrastructure outage must block development indefinitely. A break-glass process may exist, but must record approver, reason, scope, expiration, accepted risk, and compensating post-checks. Never emit a fake `success` status to get around a scanner or CI outage.

## 10. Protecting required checks in branch protection and rulesets

Branch protection/ruleset configuration is part of security policy because it determines which checks actually block merges. Only accountable parties should modify these settings.

Items to configure and review:

- Enable required status checks for release or main branches.
- Select exact check names/contexts and expected source Apps where supported.
- Require appropriate reviews, protect branches, and limit bypass privileges.
- Protect workflows and policies producing checks via `CODEOWNERS` and mandatory reviews.
- Consider strict status checks or merge queues to bind checks to the expected integration state.
- Prevent pull request authors from altering merge rules or disabling required checks.
- Log who modified rulesets, before/after values, reasons, and timestamps.
- Check settings on new repositories, forks, and transferred repositories; prevent policy drift across projects.

When renaming checks or changing CI providers, update branch protections/rulesets in a controlled manner. During migration, temporarily require both old and new checks if planned, but set a clear date to retire the old check. Never leave a no-longer-generated check in the required list, as it will remain `pending` and block merges.

## 11. Real-world scenario: green check sent from the wrong source

Suppose a repository requires `security / dependency-review` before merging. The official CI is a dedicated GitHub App scanning dependencies. Another experimental bot holds commit-status update permissions on the repository. That bot sends a `success` status with a context matching the required check name even though no dependency review occurred.

**Assets at risk:** integrity of merge decisions, dependency manifests/lockfiles, and software release authority from the main branch.

**Attack path:** bot with status-write rights → submits matching context name → branch protection lacks source binding → check displays `success` → pull request becomes eligible to merge even though official CI never ran.

**Indicators to look for:** App/actor creating the check differs from the expected integration; check run lacks a link to a CI run; mismatched timestamps; differing SHA or repository ID; official CI logs show no corresponding run.

**Preventive controls:** configure expected source to the official App; revoke status-write permissions from the experimental bot; use unique check names; enforce valid App ID/installation and SHA; protect rulesets and source workflows; test fake check submission in a test repository.

**Response if it occurred:** pause merges; identify pull requests/commits merged on fake statuses; inspect dependencies and artifacts produced from those commits; revoke bot credentials or permissions; re-run required checks from trusted sources; evaluate merged commits and released artifacts; document the incident and update audit trails.

Do not merely rename the check and move on. Determine why an untrusted source had permission to post statuses and whether earlier commits were merged based on falsified results.

## 12. Auditing and monitoring the required check lifecycle

A check may be configured properly at deployment yet become untrusted after workflows, Apps, or policies change. Monitor its entire lifecycle.

Audit records should link:

`repository ID → pull request → head/base/merge SHA → check name/context → source App ID → workflow/run ID → conclusion → policy version → merge actor`

Events to monitor:

- Required checks added, removed, renamed, or changed in expected source.
- Apps installed/uninstalled, permissions changed, or installation scopes modified.
- Tokens with `checks: write`/`statuses: write` issued, rotated, or revoked.
- Changes to sensitive workflows, `CODEOWNERS`, branch protections, or rulesets.
- Checks skipped, stuck pending, timed out, or succeeding without a matching CI run.
- Statuses posted by new Apps/actors or for SHAs not matching the pull request.
- Users bypassing rules or merging under exceptions.

Configure alerts for changes to required checks and status senders, as these alter merge controls. Store logs where status-reporting integrations and ruleset editors cannot unilaterally erase trails. Across multiple repositories, use baseline policies to detect projects missing required checks or accepting unapproved check sources.

## 13. Implementation roadmap

Controls can be rolled out in sequence:

1. **Inventory existing checks:** collect names/contexts, creating Apps, repositories, workflows, owners, and target branches.
2. **Select merge-blocking checks:** remove duplicate, obsolete, or purely informational checks from required lists.
3. **Bind sources:** select expected source Apps; revoke unnecessary status-write permissions; verify App IDs and installations.
4. **Protect configurations:** require reviews for workflows, scripts, `CODEOWNERS`, and rulesets; limit bypasses.
5. **Bind commits:** ensure checks run on exact SHAs, merge groups, and repositories; do not reuse results from other branches.
6. **Standardize outcomes:** handle `pending`, `skipped`, `neutral`, `timeout`, and `missing`; create an aggregated required gate when multiple jobs exist.
7. **Test spoofing:** test same-name checks from unauthorized Apps, wrong-SHA events, replayed webhooks, and skipped jobs.
8. **Periodic audits:** review permissions, App installations, required check lists, bypass logs, and policy changes.

Measure effectiveness with verifiable questions: can an unlisted source make a check pass; can a new commit inherit an old result; can a skipped security workflow still allow a merge; and who can edit required checks? If any cannot be answered, blind spots remain in the control boundary.

## 14. Review checklist

- [ ] Required checks are selected based on risk and have clear owners.
- [ ] Every required check has a unique, stable name/context.
- [ ] Expected source Apps are selected where supported by the platform.
- [ ] Only accountable integrations have permission to create checks/statuses.
- [ ] App IDs, installation/repository scopes, and commit SHAs are verified.
- [ ] Checks bind to the exact SHA evaluated by branch protection or merge queues.
- [ ] Old branch-level results are never substituted for current commit results.
- [ ] Workflows, check scripts, and policies have `CODEOWNERS`/appropriate reviews.
- [ ] Jobs running untrusted code do not hold privileged status-reporting credentials.
- [ ] `pull_request_target` does not run untrusted PR code in a context with secrets/write rights.
- [ ] Aggregated jobs always run and explicitly handle `fail`, `pending`, `skipped`, `neutral`, `timeout`, and `missing`.
- [ ] Workflows using path/branch filters do not unexpectedly drop required checks.
- [ ] Merge queues are supported with events and checks on the exact merge group when used.
- [ ] Webhooks verify signatures, repository, App, SHA, and delivery IDs.
- [ ] Branch protections/rulesets have audit logs and restricted bypass rights.
- [ ] Alerts trigger when check senders, permissions, workflows, or required check lists change.
- [ ] Procedures exist to handle detected fake statuses and identify commits that relied on them.

## Conclusion

Required status checks only protect a branch when results bind to the exact commit and originate from a trusted CI source. Check names are merely identifying labels; the App or integration identity, repository ID, commit SHA, workflow/run, and policy together form verifiable evidence. Protecting the sender must accompany protecting workflows, limiting status-write permissions, properly handling incomplete statuses, and auditing changes to branch protections/rulesets.

A `success` check is not a blanket safety certificate for the entire software. It is a conditional decision: right check, right source, right commit, right process, and right policy. Only when those conditions are independently verified do required checks become a reliable security gate before source code is merged.
