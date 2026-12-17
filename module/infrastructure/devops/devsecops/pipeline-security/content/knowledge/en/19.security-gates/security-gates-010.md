# Preventing Change Authors from Bypassing Critical Controls

A security gate has value only when the person proposing a change cannot make the gate disappear, self-approve an exception, or replace it with a check that always reports success. If a pull request author can edit a workflow to drop a scan step, delete a required check, lower severity thresholds, grant themselves publish permissions, or self-approve a privileged change, a "green" status ceases to be independent evidence. Boundaries must be designed separating change authors, reviewers, policy maintainers, and release approvers.

In the **Security Gates** section of module `DEVSECOPS_PIPELINE_SECURITY`, this lesson focuses on **preventing change authors from bypassing critical controls**. The objective is ensuring critical gates are defined and executed from trusted sources, approval decisions come from independent authorized parties, bypass privileges are strictly bounded, and all exceptions carry justification, expiration, and an audit trail. Pipelines must fail closed when mandatory gates are missing, skipped, or unverifiable.

## 1. Risks When Change Authors Control Gates

Change authors normally hold permission to edit source code and propose build-configuration changes. While necessary for software development, those permissions must not simultaneously let them alter the acceptance criteria applied to their own change.

Common bypass paths:

- Editing a workflow to drop SAST, SCA, secret scan, or policy evaluation steps.
- Adding `continue-on-error`, `if` conditions, or `|| true` to turn failures into successes.
- Renaming or deleting a required job so the mandatory check no longer executes.
- Swapping a scan action for a mock-pass action or a script supplied by the PR itself.
- Editing policy files, thresholds, or exception lists in the same PR being evaluated.
- Modifying `CODEOWNERS`, branch protection, or reviewer lists to drop oversight.
- Self-approving PRs, triggering bots to self-approve, or using shared accounts to approve.
- Editing publish workflows to grant registry write permissions, secrets, or OIDC to unauthorized jobs.
- Routing fork code into privileged workflows via unsafe triggers or artifact transfers.
- Using admin/bypass privileges to merge despite failing gates or missing required reviews.

Some behaviors stem from misconfiguration or developer convenience rather than malicious intent. Nevertheless, policies must block both accidental mistakes and deliberate control evasion. Never rely on assuming authors "won't do that."

## 2. Separation of Duties and Identities

No single individual or workload should be able to author a change, define acceptance criteria, and approve high-impact changes.

| Role | Responsibility | Required constraint |
|---|---|---|
| Change author | Propose source, workflow, or config changes | Cannot self-approve own PRs or self-grant exceptions |
| Code owner | Review code within owned scope | Cannot replace mandatory independent review for high-privilege edits |
| Security/platform reviewer | Evaluate workflows, runners, identity, policies, and trust boundaries | Cannot alter policy and self-approve that policy edit |
| Policy administrator | Manage rules, thresholds, required checks, and trust config | Admin rights separated from build and publish rights |
| Release approver | Approve promotion/deployment for specific artifacts | Approvals bind to digest, environment, and timestamp |
| Auditor | Inspect logs, approvals, and bypasses | Read-only access to evidence; cannot alter recorded decisions |

Separation of duties can apply across people, teams, workload identities, or systems. For minor changes, one independent reviewer may suffice. For changes touching signing rights, production access, runner administration, or registry administration, require two independent individuals or roles (dual control).

Never share one account across authors, approvers, and automation. When bots open PRs, define who owns the bot, which credentials authorize it, and who may approve its output. A bot approval does not prove human review occurred.

## 3. Protecting Branches, Rulesets, and Merge Conditions

Branch protection or repository rulesets enforce policy at the source-management layer. Configurations should require:

- Pull requests instead of direct pushes to protected branches.
- Minimum approval counts from reviewers other than the author.
- Required code owner reviews for sensitive paths.
- Stale approval dismissal when new commits alter reviewed content.
- Approval of the most recent reviewable push when supported by the platform.
- Required status checks from trusted workflows/apps.
- No force pushes or deletions on protected branches.
- Restricted bypasses for repository administrators and high-privilege roles.
- Protected release tags and tag creation/deletion rules.
- Up-to-date branch or merge queue checks against the current base revision.

Old approvals should no longer remain valid after an author pushes a commit changing reviewed sections. If a reviewer approved and the author then edits workflows, policies, or source, require re-review. In GitHub, settings like dismissing stale approvals and requiring approval of the most recent reviewable push enforce this principle.

Required checks must bind to their exact execution source. When platforms support binding checks to a specific GitHub App or provider, use it to prevent another workflow from emitting a status with the same name. Never rely on check names alone, since predictable names can be spoofed.

## 4. Using CODEOWNERS for High-Privilege Areas

Files determining how pipelines operate require dedicated reviewers. Examples:

- `.github/workflows/**` and reusable workflows.
- `.github/actions/**` and internal actions.
- `CODEOWNERS`, branch/ruleset configs, and policy-as-code.
- `infra/iam/**`, OIDC trust, cloud roles, and secret mappings.
- `security/signing/**`, KMS/HSM policies, and trust bundles.
- Dockerfiles, build scripts, runner images, and runner provisioning.
- Registry ACLs, publish workflows, release automation, and deployment manifests.

Illustrative CODEOWNERS example:

```text
# CI/CD execution and release controls
/.github/workflows/          @org/platform-security
/.github/actions/             @org/platform-security
/CODEOWNERS                   @org/repository-governance

# Identity, signing and privileged infrastructure
/infra/iam/                   @org/cloud-security
/security/oidc/                @org/cloud-security
/security/signing/             @org/release-security
/runner/                       @org/platform-security
/release/                      @org/release-security
```

Team names are placeholders. Organizations must substitute real teams and verify they contain authorized members. CODEOWNERS merely designates reviewers; branch protection/rulesets must enforce required code owner reviews. The CODEOWNERS file itself must be protected by independent owners and reviewed against the trusted base version. Never let a PR alter the owner list and immediately use that new list to approve itself.

## 5. Protecting Policy Definitions and Required Check Sources

If a policy engine reads rules from the PR branch, authors can weaken policy alongside source edits to lower gate criteria. Therefore:

- Load policies from protected revisions, central governance repositories, or policy services with separate write permissions.
- Pin policy versions by commit/digest; log policy revisions in evaluation outputs.
- Never run PR-supplied check scripts inside jobs holding high privileges or secrets.
- Use reviewed actions/reusable workflows pinned by commit SHA.
- Separate the policy evaluator from evaluated source; prevent PRs from altering evaluator logic.
- Block merges if policy files change without security/platform owner approval.
- Mandate negative tests for policies: confirm violating changes get rejected.
- Retain threshold, exception, and approval history to explain merge-time decisions.

A policy check should output structured evidence: evaluated commit, policy revision, rule IDs, individual gate outcomes, required reviewers/approvals, and pass/fail rationale. Never accept a generic "all checks passed" log line untraceable to the exact commit and policy.

## 6. Preventing Authors from Skipping or Spoofing Required Checks

A required check needs a trusted origin, deterministic state, and immunity to PR-controlled skips.

Principles:

1. **Never use optional checks for mandatory gates.** If a gate fails to run, skips, or yields an indeterminate state, it must fail.
2. **Never swallow errors.** Avoid `continue-on-error`, `|| true`, or always-zero wrappers around scanners/evaluators.
3. **Never allow self-selected thresholds.** Thresholds come from protected policies, not arbitrary PR inputs.
4. **Never trust report artifacts from untrusted jobs.** Verify digests and origin before consuming results.
5. **Bind checks to commits.** Results for an older SHA must not apply to a newer SHA.
6. **Use a mandatory aggregator.** An aggregator job must confirm all required gates ran and succeeded; `skipped`, `cancelled`, `timed_out`, or `missing` states must be handled per policy.
7. **Protect check names and sources.** Bind required checks to approved apps/workflows where supported.
8. **Never let PR authors alter workflows emitting checks.** Decision-making gate workflows must come from trusted revisions.

If a check runs conditionally based on change type, the classifier must be trusted and log why a gate was exempted. For example, unbuilt documentation might not need application SAST, yet workflow or policy edits must never skip workflow security reviews merely because a glob failed to match. Uncertain classification must escalate review level.

## 7. Isolating Untrusted Code Checks from Privileged Jobs

Fork pull requests and contributor-controlled code must be treated as untrusted. Jobs running such code should:

- Hold only minimal read permissions.
- Receive no production secrets, registry write tokens, or cloud credentials.
- Receive no `id-token: write` unless explicitly approved.
- Run on ephemeral or isolated runners lacking access to management networks.
- Share no caches/workspaces with signing, publishing, or deployment jobs.
- Never upload artifacts consumed by privileged jobs without verifying source, run ID, repository, and digest.
- Never run under high-privilege triggers in a manner checking out and executing PR code.

Exercise special care with `pull_request_target` and `workflow_run`. These triggers can execute in the target repository's privileged context or consume artifacts from other workflows. Never check out and run untrusted head code inside jobs holding secrets/high privileges. When pulling outputs from PR workflows, verify repository, workflow ID, event, head SHA, run ID, and digest; treat artifacts strictly as data post-verification.

## 8. Independent Approval for Privileged and Release Changes

The following edits require independent review from appropriate owners:

- Adding or expanding `contents: write`, `packages: write`, `id-token: write`, or deploy permissions.
- Modifying runner groups, self-hosted runners, network egress, or host privileges.
- Modifying secret mappings, OIDC subjects/audiences, cloud roles, or service accounts.
- Modifying KMS/HSM key policies, signer identities, trust roots, or verifier policies.
- Modifying required checks, branch protections, CODEOWNERS, or policy thresholds.
- Modifying registry ACLs, immutable tags, retention, or artifact deletion permissions.
- Modifying production environments, approval rules, or deployment targets.

Approvals must bind to the exact reviewed content. If commits change post-approval, mandate re-review. When publishing or deploying artifacts, bind approvals to package version and digest rather than workflow or branch names alone.

For production environments, enable required reviewers, deployment branch/tag rules, and prevent deployment initiators from self-approving where platforms support it. Reviewers must hold rejection rights and must not be the change author or self-issuer of credentials.

## 9. Controlled Exceptions and Break-Glass

Exceptions are occasionally needed to resolve incidents or emergency releases. However, change authors must never create and self-approve exceptions.

An exception request must record:

- Gate/rule requested for exemption and concrete rationale.
- Relevant commit, artifact digest, repository, and environment.
- Residual risk and impact if accepted.
- Compensating controls, scope, and effective timeframe.
- Accountable remediation owner.
- Independent approver per risk tier.
- Expiration timestamp and automatic revocation triggers.
- Related ticket, incident, or change record.

Break-glass should be restricted to designated roles, protected by strong authentication, and require quorum/dual control for high-impact actions. Never use break-glass credentials for routine work. Post-use, emit alerts, retain immutable audits, review actions, revoke temporary rights, and re-evaluate skipped gates.

Never arbitrarily waive conditions such as exposed active secrets, artifact digest mismatches, untrusted signers, or missing mandatory provenance. If an emergency procedure applies to special cases, decisions must require senior authorized approval with short expirations.

## 10. Controlling Administrator and Automation Bypasses

Administrators may hold rights to bypass branch protections or edit rulesets. Treat this operational privilege like break-glass:

- Disable bypasses for standard roles and minimize the bypass roster.
- Use dedicated admin accounts, MFA, and just-in-time elevation where supported.
- Mandate ticket/incident IDs and rationales for every bypass.
- Alert immediately whenever rulesets, required checks, CODEOWNERS, or environment protections change.
- Write audit logs to an independent system; prevent repository admins from deleting evidence.
- Audit bypass usage periodically and revoke unneeded privileges.
- After a bypass, re-run skipped gates and verify artifact/deployment state.

Automation can also become a bypass vector. Bots should not hold admin rights or broad tokens merely to self-merge. When using auto-merge, permit it only after all required checks and independent reviews finish; bots must verify the latest commit and never self-approve changes made by the bot owner. For dependency bots, enforce CODEOWNERS reviews and package risk policies.

## 11. GitHub Actions Example: Trusted Policy Check and Unprivileged Tests

The example below separates policy evaluation via a trusted action from jobs running pull request code. Actions use reviewed full-SHA placeholders. This workflow illustrates pull request gates only; publish/deploy requires separate workflows and approvals.

```yaml
name: protected-change-controls

on:
  pull_request:

permissions:
  contents: read
  pull-requests: read

jobs:
  policy-gate:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      pull-requests: read
    steps:
      - name: Evaluate PR with protected policy
        uses: ORG/trusted-change-policy@<40_HEX_COMMIT_SHA>
        with:
          repository: ${{ github.repository }}
          pull-request-number: ${{ github.event.pull_request.number }}
          base-sha: ${{ github.event.pull_request.base.sha }}
          head-sha: ${{ github.event.pull_request.head.sha }}
          policy-revision: protected-policy-commit

  untrusted-tests:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout proposed source
        uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          persist-credentials: false

      - name: Run tests without release credentials
        run: ./ci/test.sh

  required-gate-summary:
    if: ${{ always() }}
    needs:
      - policy-gate
      - untrusted-tests
    runs-on: ubuntu-24.04
    permissions: {}
    steps:
      - name: Require every gate to succeed
        env:
          POLICY_RESULT: ${{ needs.policy-gate.result }}
          TEST_RESULT: ${{ needs.untrusted-tests.result }}
        run: |
          test "$POLICY_RESULT" = "success"
          test "$TEST_RESULT" = "success"
```

Items to complete before adoption:

1. Replace placeholder actions with verified commit SHAs. `ORG/trusted-change-policy` must fetch policy from a protected revision or central service, never running evaluators from the PR.
2. Policy actions must verify reviewer identities and approval states via trusted APIs/metadata; branch protection must still enforce required reviews and code owner reviews.
3. Configure `required-gate-summary` as a required status check in rulesets/branch protection and bind the check to the approved source where supported.
4. Aggregators must fail when gates are skipped, cancelled, timed out, or missing results. Never set `continue-on-error` on mandatory gates.
5. `untrusted-tests` runs PR source and therefore receives no secrets, package write rights, deploy rights, or OIDC tokens. Use clean runners without reusing privileged job workspaces/caches.
6. `permissions: {}` restricts the aggregator token; if metadata reads are needed to aggregate, grant minimal scopes and let the policy evaluator process review data.
7. `always()` enables the aggregator to inspect dependency job outcomes after failures; test cancellation behavior and ensure branch protection rejects missing checks.
8. This workflow does not publish. Separate release workflows must verify source, provenance, digest, and digest-bound approvals before granting registry write or deploy permissions.

This example does not replace organization-level branch protection, CODEOWNERS, environment protection, or auditing. Those controls must be managed outside PR authors' self-modification reach.

## 12. Testing Bypass Resistance

Do not test only happy paths. Create negative scenarios in test repositories or policy test suites:

- PR author attempts to approve their own PR.
- Author pushes a new commit after receiving approval.
- PR deletes or renames a gate workflow.
- PR adds `continue-on-error` or skip conditions around a scanner.
- PR modifies policy thresholds or exception lists.
- PR swaps an action SHA for a mutable tag or unallowlisted action.
- PR adds registry write/OIDC permissions to a test job.
- Fork PR attempts to access secrets or internal runners.
- A required check is skipped, cancelled, timed out, or fails to emit status.
- An admin exercises bypass without an incident/ticket.
- A bot auto-merges with missing gates or self-approves its own edits.

Every scenario must yield the expected outcome: merge blocked, independent reviewer demanded, or bypass logged and alerted per policy. Test both failure and recovery paths to confirm retries never turn gate failures into passes.

## 13. Auditing and Review Checklist

Audit records for critical changes should link:

- Repository, PR, author, commit SHA, and last pusher.
- Reviewers, code owner approvals, and approval timestamps.
- Policy revision, change type, risk tier, and classification rationale.
- Required check name/source, run ID, commit SHA, and individual gate outcomes.
- Exception ID, owner, approver, scope, expiration, and compensating controls.
- Bypass actor, utilized privilege, ticket/incident, and timestamp.
- Artifact digest, provenance, registry version, and deployment ID if released.
- Edits to rulesets, CODEOWNERS, secrets, runners, and environment protections.

Checklist:

- **Separation:** Are author, reviewer, policy admin, and release approver roles separated?
- **Review:** Are authors blocked from self-approving and stale approvals dismissed on new commits?
- **Branch:** Do branches/rulesets mandate PRs, owner reviews, and required checks?
- **CODEOWNERS:** Do workflows, policies, identities, signing, runners, and release paths have independent owners?
- **Trusted policy:** Do evaluators and policy revisions come from protected sources?
- **Required checks:** Are gates immune to skipping, spoofing, renaming, or swallowed errors?
- **Untrusted code:** Are PRs/forks denied secrets, OIDC, publish permissions, and privileged runners?
- **Environment:** Do publish/deploy approvals bind to artifact digests without self-approval?
- **Exceptions:** Do exceptions have owners, independent approvers, expirations, scopes, and audits?
- **Admin/bot:** Are bypasses and auto-merges restricted, logged, and alerted?
- **Evidence:** Can you prove gates inspected the exact commit and artifact?
- **Negative tests:** Have common bypass vectors been tested and confirmed blocked?

Security gates should reject merges or promotions if authors self-approve, required checks lack trusted origins, gates are skipped, policy revisions are unprotected, required reviewers are missing, or exceptions expired. Emergency bypasses require authorized individuals, justification, and audit trails prior to action.

## Conclusion

Never let change authors simultaneously control the criteria accepting their changes. Separate authors, reviewers, policy administrators, and release approvers; protect branches/rulesets, CODEOWNERS, and policy revisions; bind required checks to trusted sources; isolate PR code from secrets and release permissions; and constrain bypasses, exceptions, and admin rights. When gates fail closed, approvals are independent, and audits link directly to commits and artifact digests, passing status becomes trustworthy evidence for merging, publishing, or deploying.
