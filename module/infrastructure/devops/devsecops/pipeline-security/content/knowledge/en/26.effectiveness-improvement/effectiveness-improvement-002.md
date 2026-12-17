# Tracking Finding Remediation Time and Excess Privilege Revocation

A pipeline security program is only effective when the organization knows how quickly findings are resolved and how quickly no-longer-needed privileges are revoked. A dashboard may display thousands of findings or hundreds of service accounts, but without recording timestamps for detection, confirmation, assignment, remediation, and verification, teams cannot tell whether risk is decreasing or merely changing status. Similarly, registry write permissions, secret access, or production deployment rights can continue to exist after workflows, runners, or owners have changed.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, two related but distinct lifecycles must be measured: **security finding remediation time** and **excess privilege revocation time**. The first tracks from when a scanner or monitoring system detects an issue until remediation is verified. The second tracks from when a privilege is no longer needed or identified as overly broad until the privilege is actually revoked and re-checked. Both must be linked to assets, owners, risk levels, evidence, and auditable timestamps.

## 1. Why Measure Both Finding Remediation Time and Privilege Revocation?

Unresolved findings can create prolonged exposure windows. Excess privileges also create abuse windows: if a token or role is compromised, an attacker can use every remaining permission even if the pipeline no longer needs it.

The two durations reflect different questions:

- **Finding:** How long does it take the organization to detect, evaluate, assign responsibility, remediate, and verify a risk?
- **Permission:** How long does it take the organization to detect an inappropriate privilege, decide to narrow/revoke it, and confirm the privilege is no longer usable?

For example, a scanner may detect a registry write token declared in a workflow. Deleting the secret variable from YAML does not prove the token was revoked at the registry. Measurement must span from detection until the old token is revoked, old runners/sessions are invalidated, and an access check confirms failure. Measuring only until pull request merge underestimates how long the risk actually persists.

## 2. Define Timestamps in the Finding Lifecycle

To compare across repositories, scanners, and remediation teams, milestones must be consistently defined. Each milestone may come from a different system, so source timestamps and correlation IDs must be preserved.

| Milestone | Meaning | Example data source |
|---|---|---|
| `detected_at` | Scanner/system first records the finding | SAST/SCA/secret scanner, cloud audit |
| `ingested_at` | Finding is brought into the central system | SARIF importer, webhook, issue integration |
| `triaged_at` | Finding is initially evaluated and classified | AppSec triage, ticket workflow |
| `assigned_at` | Responsible owner is identified | Repository/service catalog, issue tracker |
| `acknowledged_at` | Owner confirms receipt | Ticket/incident system |
| `remediation_started_at` | Remediation action begins | Pull request, change request |
| `fixed_at` | Remediation change is integrated | Commit/merge event, package update |
| `verified_at` | Scan/test confirms the issue is resolved | Rescan, regression test, deployment evidence |
| `closed_at` | Record is closed per process | Finding management system |

Do not substitute `fixed_at` for `verified_at`. A merged pull request might not yet be deployed, or the scanner may still detect the issue in the actual artifact. For runtime-related findings, verify the artifact digest or deployment environment before considering the finding fixed.

## 3. Define Remediation Time Metrics

Metrics should clearly define start point, end point, and calculation rules. They can be calculated in hours or days, but must use consistent timezones and exclusion rules.

| Metric | Formula | Question answered |
|---|---|---|
| Time to detect (TTD) | `detected_at - first_exposure_at` if exposure time is known | How long did the risk exist before detection? |
| Time to triage (TTT) | `triaged_at - detected_at` | How long to evaluate and classify? |
| Time to assign | `assigned_at - triaged_at` | How long to identify the owner? |
| Time to acknowledge | `acknowledged_at - assigned_at` | How long for the owner to accept? |
| Time to remediate (TTR) | `verified_at - detected_at` | How long until remediation is verified? |
| Fix implementation time | `fixed_at - remediation_started_at` | Time spent implementing the fix? |
| Verification lag | `verified_at - fixed_at` | How long to verify after the change is integrated? |
| SLA age | `now - detected_at` or snapshot time - `detected_at` | How long has an open finding existed? |

TTR should be measured through `verified_at` because the goal is addressing actual risk. Time to merge can be reported additionally to identify development bottlenecks, but should not replace verified remediation time.

## 4. Define Timestamps in the Access Lifecycle

Excess privileges can belong to users, service accounts, workload identities, CI tokens, deploy keys, cloud roles, registry credentials, or workflow permissions. Before-and-after change states must be recorded.

| Milestone | Meaning | Example data source |
|---|---|---|
| `grant_created_at` | Privilege/credential is granted | IAM, secret manager, registry audit |
| `last_used_at` | Last time the privilege was used successfully | Cloud audit, token audit, API logs |
| `review_due_at` | Review due date | Access review system |
| `excess_detected_at` | Privilege is flagged as unnecessary/overly broad | IAM analysis, policy scan, owner review |
| `revocation_requested_at` | Revocation request is created | Ticket/automation event |
| `revoked_at` | Target system confirms revocation | IAM/secret manager/registry response |
| `validated_at` | Re-check proves old privilege no longer works | Negative access test, audit log |
| `exception_expires_at` | Temporary exception expires | Risk register/access exception |

Do not use the time of deleting configuration in a repository as `revoked_at`. Credentials can remain valid in secret managers, token caches, runner sessions, or target services. Record revocation only after the granting system confirms it and an independent verification step passes.

## 5. Measure Excess Privilege Revocation Time

Core metrics for the permission lifecycle:

| Metric | Formula | Meaning |
|---|---|---|
| Time to identify excess access | `excess_detected_at - first_excess_evidence_at` | How long to recognize the privilege is no longer appropriate? |
| Time to approve revocation | `revocation_approved_at - excess_detected_at` | How long to decide to revoke/narrow? |
| Time to revoke (TTRv) | `revoked_at - excess_detected_at` | How long until the privilege is actually revoked? |
| Validation lag | `validated_at - revoked_at` | How long to confirm the old privilege is no longer usable? |
| Excess privilege exposure window | `validated_at - excess_detected_at` | How long could the excess privilege still be used? |
| Stale credential age | `now - last_used_at` | How long has an unused credential existed? |
| Review overdue age | `now - review_due_at` when review is overdue | How long has a privilege persisted past its review due date? |

For dangerous privileges, the exposure window should end at `validated_at`, not when the revoke API call is sent. Both `revoked_at` and `validated_at` can be reported to separate system execution time from safety confirmation time.

## 6. Classify Findings by Risk Level and SLA

An actively exploited Critical finding cannot share the same remediation deadline as a low-exposure configuration warning. SLAs must be based on risk level, exploitability, assets, and privileges involved.

Triage factors:

- Technical severity and evidence confidence.
- Practical exploitability, public exploits, or signs of exploitation.
- Exposure: internet-facing, public repository, privileged runner, or production.
- Privileges of the affected component and accessible assets.
- Artifacts/environments currently running the vulnerable version.
- Existing mitigations and ability to remediate quickly.

Example internal SLA framework (adjust per organizational policy):

| Level | Initial triage | Remediation/containment plan | Verification complete |
|---|---:|---:|---:|
| Critical | Within 4 hours | Immediate containment; target remediation within 24 hours | Before reopening affected releases |
| High | Within 1 business day | Within 3 business days | Within 5 business days |
| Medium | Within 3 business days | Within 10 business days | Within 15 business days |
| Low | Within 5 business days | Per approved sprint/plan | Per agreed release schedule |

This is a reference example, not a mandatory standard. If remediation cannot meet the SLA, record mitigations, owner, approver, and exception expiry date. Do not pause the clock merely because a ticket is transferred between teams or changed to “in progress”.

## 7. Dedicated SLAs for Privilege Revocation

Permissions can be abused directly, so separate SLAs are needed by privilege class and impact level. Do not use a generic finding SLA to govern all access privileges.

| Privilege class | Examples | Recommended response when identified as excess |
|---|---|---|
| Critical privilege | Owner/admin, signing key, production deploy, organization token | Revoke/contain immediately or within a defined emergency window; verify immediately after |
| High privilege | Registry write/delete, cloud write, broad secret read | Narrow or revoke with high priority; check issued sessions/tokens |
| Moderate privilege | Repository write, environment-specific read/write | Remove privilege once owner confirms not needed; check dependent automation |
| Low privilege | Specific resource read-only | Include in time-bound access review; remove if no longer needed |

If a privilege is actively used by a production workflow, do not delete blindly and cause outages. Before planned revocation, identify owner, usage evidence, and replacement options. For exposed or abused credentials, prioritize containment and incident handling per playbook; do not delay merely to wait for maintenance windows.

## 8. Build a Privilege Inventory Linked to Workflows

Excess privileges cannot be measured without knowing what privileges exist, who owns them, and which workflows use them. The inventory should cover both privileges declared in code and privileges actually granted at target systems.

Recommended fields:

- Principal ID, identity type, and responsible owner.
- Repository/project, workflow/job/step, and environment of use.
- Resource/target, action, scope, and permission level.
- Credential reference, issuer/audience/subject, or role ARN/ID (do not store secret values).
- Grant source: IaC, manual grant, secret manager, CI platform, or federation.
- Grant timestamp, expiry, last used timestamp, and source audit system.
- Risk level, review status, exception, and expiry.
- Revocation procedure and post-revocation verification evidence.

Linking privileges to exact workflow revisions and runs/jobs helps detect credentials that remain granted even after a workflow has been deleted or switched to another identity.

## 9. Detect Excess Privileges Using Usage Evidence

Excess privileges commonly appear in these forms:

- Unused over a long period.
- Used by workflows/jobs that no longer exist or changed owners.
- Scope broader than actual actions, e.g., an admin token used only to read packages.
- Write privileges granted to a job that only needs read or scan access.
- A token shared across multiple repositories when only one repository needs it.
- Production secrets/roles granted to pull requests or staging environments.
- Credentials lacking an owner, expiry, or review schedule.
- Privileges persisting after runners, integrations, or vendors are decommissioned.

Do not automatically revoke based solely on a stale `last_used_at`. A break-glass credential or signing key may be rarely used yet still necessary. Combine usage logs with declared intent, owner review, dependency mapping, and criticality. When data is insufficient, mark `needs_review` instead of assuming the privilege is unnecessary.

## 10. Measure Privilege Level Against Actual Need

A baseline of required privileges can be defined for each job type. Then compare granted privileges against actual actions and policy.

Example:

| Job | Common need | Privileges to review for removal |
|---|---|---|
| Lint/test pull request | Read source, run tests | Repository write, production secrets, deploy roles |
| SAST | Read source, download rule packs | Source write tokens, signing keys, cloud admin |
| SCA | Read dependencies/registries | Registry push/delete, deploy tokens |
| Upload scan report | Write findings to specific project | Tenant admin, repository write, production deploy |
| Build image | Read source/base image, write artifact to build namespace | Registry admin, release artifact delete privileges |
| Sign artifact | Sign verified digest | Source modification, read all secrets, cluster deploy |
| Deploy staging | Deploy to specific staging service | Production admin, organization-wide cloud write |
| Deploy production | Deploy approved production target | Unrelated admin privileges or out-of-scope targets |

An unnecessary permission should be evaluated even when there are no signs of abuse. Least privilege is a preventive control, not just a post-incident reaction.

## 11. Create a Finding-to-Owner-to-Verification Workflow

Every finding needs a flow with accountability and milestones. A typical process:

1. Scanner detects and creates a stable finding ID.
2. System normalizes asset, commit/digest, rule, and detection source.
3. AppSec or policy engine triages severity, exploitability, and exposure.
4. Service/repository owner is identified and receives the SLA.
5. Owner acknowledges, creates a remediation plan, or requests an exception.
6. Change is implemented via PR/change review.
7. New build/scan checks the exact commit/artifact.
8. If the finding is gone, record evidence and `verified_at`; if still present, reopen/escalate.
9. Dashboard updates TTR, SLA compliance, and backlog by risk.

Do not close a finding simply because a scanner stops seeing it in a run with reduced scope. Confirm the scanner scanned the right source/artifact, rule pack, and mandatory scope.

## 12. Create an Excess-Access-to-Revocation-to-Validation Workflow

The permission lifecycle needs an owner and a post-revocation verification step:

1. Inventory or analytics flags privileges showing signs of being excess/overly broad.
2. Attach principal, workflow, resource, scope, and usage evidence.
3. Owner confirms need and dependencies; Security/Platform assesses risk level.
4. Decide to revoke, narrow, rotate, or grant a time-bound exception.
5. Create change/ticket and execute via IAM/secret manager/registry/cloud API.
6. Revoke session/token caches or issued credentials if needed.
7. Attempt access using the old credential or inspect audit logs to confirm denial.
8. Verify valid workflows still operate with the replacement identity if needed.
9. Record `revoked_at`, `validated_at`, executor, and evidence.
10. Monitor for re-granting or policy drift after the change.

If a credential cannot be revoked immediately due to production dependencies, create a replacement plan, temporary restrictions, and a deadline. Exceptions must not exist indefinitely.

## 13. Controlled Automation for Detection and Revocation

Automation can shorten handling time, but must distinguish detection, recommendation, and impactful actions. Do not automatically revoke every unused privilege over a period without understanding dependencies.

Automation tiers:

- **Observe:** collect usage, detect drift, and report unused privileges.
- **Recommend:** propose narrower scopes, owner reviews, and deadlines.
- **Approve:** require owner/security confirmation of the change.
- **Execute:** call revoke/narrow/rotate APIs per policy and approval.
- **Verify:** check that the old credential no longer works and the service operates properly.
- **Rollback/Recover:** restore minimal privileges or replacement credentials if the change breaks valid operations.

For Critical or production privileges, approval/dual control is typically required unless an incident playbook authorizes automated containment. Automation must have idempotency, auditing, dry-run, and scope limits.

## 14. Measure Real Time, Not Just Ticket Time

Ticket timestamps do not necessarily reflect when the system is actually safe. Delays may exist between scanner, importer, issue tracker, IAM API, and verification logs.

Measurement principles:

- Store source system timestamps and ingestion timestamps separately.
- Use UTC and synchronize clocks.
- Preserve status history; do not overwrite timestamps when tickets reopen.
- Separate waiting-on-owner time, implementation time, and verification wait time.
- Report both elapsed time and business-hours time if SLAs use working calendars.
- Do not pause the clock when transferring tickets between teams.
- If a finding reopens, store a new episode and the total original finding age.
- If a permission revoke API returns success but sessions remain valid, end exposure only when validation passes.
- Record reasons for pausing the clock if policy permits; do not exclude unexplained time.

For privileges, `revocation API latency` and `effective access removal latency` should be reported separately. The two metrics can differ due to token caches, sessions, or replication delay.

## 15. Dashboards and Percentile Analysis

Averages can hide a few findings that persist for a very long time. Report median, P75, P90, or P95 alongside sample counts and distribution by risk level.

Finding dashboards can display:

- Median/P90 time to triage and time to verified remediation.
- Percentage of findings completed within SLA by severity.
- Backlog by age: 0–7 days, 8–30 days, 31–90 days, over 90 days.
- Overdue Critical/High findings and findings unacknowledged by owners.
- Verification lag and finding reopen rate.
- False positive/suppression rate and soon-to-expire exceptions.

Permission dashboards can display:

- Number of principals/credentials without owners or expiry.
- Count of broad admin/write/read privileges by workflow type.
- Median/P90 time to revoke and effective access removal latency.
- Privileges unused past review thresholds and overdue reviews.
- On-time access review completion rate.
- Exception counts, remaining duration, and unverified revocations.
- Privileges re-granted after revocation and root causes.

Every dashboard must define its denominator. For example, SLA compliance must be calculated over findings due in the period, not just closed findings. For permissions, on-time revocation rate must include pending items and active exceptions according to published rules.

## 16. Example Formulas and Data Queries

Conceptual SQL examples for calculating finding TTR and privilege revocation time:

```sql
SELECT
  severity,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (verified_at - detected_at)) / 3600
  ) AS median_hours_to_verified_fix,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (verified_at - detected_at)) / 3600
  ) AS p90_hours_to_verified_fix
FROM security_findings
WHERE detected_at >= :period_start
  AND detected_at < :period_end
  AND verified_at IS NOT NULL
GROUP BY severity;
```

```sql
SELECT
  privilege_class,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (validated_at - excess_detected_at)) / 3600
  ) AS median_hours_to_remove_effective_access,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (validated_at - excess_detected_at)) / 3600
  ) AS p90_hours_to_remove_effective_access
FROM access_revocations
WHERE excess_detected_at >= :period_start
  AND excess_detected_at < :period_end
  AND validated_at IS NOT NULL
GROUP BY privilege_class;
```

This is illustrative SQL and must be adapted to your database engine. Report the count of records missing `verified_at`/`validated_at` separately; computing percentiles only on completed cases can look artificially good while backlog grows.

## 17. Track SLAs, Backlog, and Exceptions

SLAs must be managed proactively, not just summarized at month-end.

- Alert before findings or privileges reach due dates.
- Escalate when owners have not accepted work or triage time exceeds SLA.
- Separate findings under active remediation from those awaiting risk decisions.
- Surface Critical/High scope privileges missing owners or overdue for review.
- Alert on tokens/roles with expiry that are still referenced by workflows.
- Track exception expiry and require re-evaluation before expiration.
- Automatically reopen findings if a new scan confirms the issue persists.
- Create a new ticket or new episode when a privilege is re-granted after revocation.

Exceptions need rationale, approver, owner, scope, mitigations, expiry date, and revocation conditions. Do not count exception duration as if risk were resolved; clearly report `accepted risk` and `verified remediation` as two distinct statuses.

## 18. Avoid Gaming Metrics

When tied to performance targets, behaviors can emerge that polish numbers without reducing risk.

Anti-patterns:

- Closing findings as false positive or suppressed to stop TTR without evidence.
- Measuring only until PR merge without verifying artifact/runtime.
- Transferring tickets to another team to reset the clock.
- Removing tokens from workflows without revoking credentials at target systems.
- Marking privileges “unused” without checking break-glass credentials or periodic jobs.
- Splitting one finding into multiple small tickets to boost completion rates.
- Excluding overdue findings from dashboard denominators.
- Counting API revoke success even though old tokens/sessions still work.
- Automatically revoking production privileges causing outages and then re-granting broader admin access.

To mitigate this, define metrics at source data level, retain history, audit status changes, separate risk acceptance from remediation, and review exceptions. Combine speed with verification quality and recurring incident counts.

## 19. Example Measurement and Improvement Flow

```mermaid
flowchart TD
    A[Scanner and IAM telemetry] --> B[Normalize asset, identity and timestamps]
    B --> C[Create finding/access review record]
    C --> D[Risk triage and owner assignment]
    D --> E{Issue type}
    E -->|Security finding| F[Remediate code/config/artifact]
    E -->|Excess permission| G[Approve narrow or revoke]
    F --> H[Rescan and verify artifact/runtime]
    G --> I[Revoke at identity provider/target]
    I --> J[Validate old access is denied]
    H --> K[Record verified_at and close]
    J --> L[Record validated_at and close]
    K --> M[Calculate SLA, median and P90]
    L --> M
    M --> N[Review bottlenecks and improve controls]
```

Example: SCA detects a High dependency in a production image. The finding is bound to the service owner and image digest. The team fixes the dependency, rebuilds, and scans to confirm the new digest before closing the finding. At the same time, an access review discovers a scan job holds a registry write token when it only needs pull access. The platform owner creates a read-only token, switches the workflow to the new token, revokes the old token, and tests pushing with the old token to confirm denial. Both flows have separate owners, SLAs, and evidence even though they originated from the same pipeline review.

## 20. Checklist for Tracking Remediation and Privilege Revocation

- [ ] Standard timestamps defined for detection, triage, assign, acknowledge, fix, verify, and close.
- [ ] Timestamps defined for excess detection, revoke request, revoked, and validated.
- [ ] Finding TTR ends at verification; not merely at merge or ticket closure.
- [ ] Privilege exposure window ends when old credentials/sessions are no longer usable.
- [ ] Severity/privilege classes have dedicated SLAs and escalation rules.
- [ ] Finding and permission records include asset, owner, source, scope, and evidence.
- [ ] Inventory links principals/credentials to repositories, workflows, jobs, runners, and targets.
- [ ] Usage evidence is reconciled against declared needs and criticality.
- [ ] Unused privileges, broad scopes, ownerless items, and overdue reviews enter the backlog.
- [ ] Revocation workflows cover tokens, sessions, caches, and target-system privileges.
- [ ] Negative access tests or audit evidence exist post-revocation.
- [ ] Median/P90 percentiles, backlog age, SLA compliance, and reopen rates are tracked.
- [ ] Dashboards include incomplete backlog, not just closed cases.
- [ ] Exceptions have owner, approver, mitigation, expiry, and review.
- [ ] Automation includes dry-run, idempotency, approval, audit, and rollback/recovery.
- [ ] Periodic analysis covers bottlenecks, re-granted privileges, and recurring findings.

## 21. Records to Retain for Auditing

For each finding and each privilege revocation, retain:

1. **Identifiers:** finding/access review ID, asset, repository/service, principal, and credential reference.
2. **Source:** scanner/IAM/secret manager/registry/cloud audit, rule/policy version, and event ID.
3. **Risk:** severity, exploitability, privilege class, exposure, target, and classification rationale.
4. **Accountability:** owner, team, triager, approver, ticket/change/incident ID, and SLA.
5. **Finding timestamps:** detected, ingested, triaged, assigned, acknowledged, remediation started, fixed, verified, and closed.
6. **Permission timestamps:** grant, last used, excess detected, revoke requested, revoked, validated, and exception expiry.
7. **Actions:** commit/PR, artifact digest, scan result, permission diff, replacement token/role, and revoke API result.
8. **Verification:** rescan/test, negative access result, target-system audit log, and runtime state.
9. **Exceptions:** rationale, risk acceptance, mitigation, owner, approver, expiry, and last review.
10. **Effectiveness:** median/P90 TTR/TTRv, SLA compliance, backlog age, exposure window, reopen/regrant rate, and related incidents.

Re-examine when changing scanners, IAM providers, secret managers, runner architectures, or deployment processes. Time tracking is only meaningful when the end milestone reflects actual risk resolution: findings verified on the exact source/artifact, and excess privileges revoked at the target system along with associated tokens/sessions. Combining lifecycle data, SLAs, and percentile analysis helps teams identify whether bottlenecks lie in detection, assignment, fixing, approval, or verification, thereby improving the right part of the pipeline.
