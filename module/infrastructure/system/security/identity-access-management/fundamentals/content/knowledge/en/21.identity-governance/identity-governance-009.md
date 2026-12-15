# Inactive Access Review

## 1. Inactive access is a signal to evaluate

**Inactive access review** is the activity of reviewing access permissions that lack evidence of relevant usage within a defined time period, in order to decide whether to retain, narrow, suspend, or revoke them. It is part of identity governance, helping reduce accumulated permissions and maintain the principle of least privilege.

A user may log in to an application daily while no longer using sensitive data export permissions. A workload may still run without needing write access to a legacy data store. Conversely, an emergency recovery account may not be used often yet still serve a clear purpose.

Therefore, "no observed usage" is an input to evaluation, not automatic proof of "no longer needed" or "safe to delete immediately." Reviewers must examine observation quality, business need, permission scope, and impact of change.

The goal is also not merely reducing account counts. A good outcome may be retaining the account, removing an unnecessary entitlement, converting standing privileges to time-bound grants, or uncovering a monitoring gap.

## 2. Distinguishing types of inactivity

In IAM, inactivity can apply to different objects:

| Object | Illustrative signal | What cannot yet be concluded |
|---|---|---|
| Human identity | No activity recorded across several systems | The person left the organization or has no remaining duties |
| Application account | No successful logins observed | All access paths via the account are unused |
| Entitlement | No corresponding action seen within monitored scope | The entitlement is definitely no longer needed |
| Privileged role | No privilege activation or usage recorded | It can be removed without affecting incident response capability |
| Credential | No usage events for a specific key or token | The entire identity owning the credential is inactive |
| Workload | No API calls at a target service | The workload stopped or does not access other resources |

An **entitlement** is a managed unit of access capability, such as permission to read a group of reports. A role can contain multiple entitlements. Reviews must state clearly whether they evaluate a role, a permission inside a role, or an assignment on a specific resource.

Also distinguish:

- **Dormant account:** an account that exists without relevant activity within the observation window.
- **Inactive access:** a permission or access scope lacking usage evidence, even though the account may remain active.
- **Orphan account:** an account that cannot be linked to an accountable identity or owner.
- **Disabled account:** an account disabled by administrative status.

These categories can overlap but are not synonymous. An unowned account may still be actively used. A disabled account may still hold permissions, credentials, or sessions on other systems requiring remediation.

## 3. Choosing evidence suited to the permission type

### Login is not proof of using every permission

IdP logs typically reflect authentication or session establishment events. They do not necessarily show what data a user read, which entitlement they used, or whether they accessed via a local account.

Conversely, having no new interactive logins does not prove an application is unused. Long-lived sessions, refresh tokens, API keys, certificates, and machine-to-machine flows can generate activity without a fresh interactive login.

| Evidence source | What it helps observe | Limitations to clarify |
|---|---|---|
| IdP or directory | Successful authentications, account status | Does not cover all actions inside applications |
| Application audit log | Actions on data or functions | May miss read actions or lack resource identifiers |
| Infrastructure audit log | API calls, principals, and related resources | Not every service or event type is collected |
| PAM | Activation or use of managed privileged sessions | Access paths bypassing PAM may not be reflected |
| API gateway | Calls through the gateway and identified credentials | Does not cover direct calls bypassing the gateway |
| Scheduler and workload data | Run schedules, job status, and dependencies | A running job does not prove it needs every granted permission |

Authentication failures do not prove a valid subject successfully used a permission. Heartbeats or background syncs also do not by themselves prove need for sensitive business functions. However, do not arbitrarily ignore background activity if that is the legitimate work of the workload under review.

### Actual events and grant sources are two data layers

An application may log that a user exported a report without specifying which role granted them the ability to do so. If multiple roles allow the action, do not arbitrarily attribute the event to one role and conclude the remaining roles are unused.

Compare actions against resources, scopes, and grant paths. When a grant path cannot be determined, state the limits of the inference. A usage event in project A does not prove a similar permission in project B is still needed.

Do not aggregate all activity of an identity to refresh the last-used timestamp of every entitlement. Doing so keeps excess permissions alive simply because the user still uses an unrelated feature.

## 4. Data quality determines confidence

A last-used date is meaningful only when you know what the data source could observe. Before placing a permission on a suspected-inactive list, determine:

1. Do logs cover the relevant actions and access paths?
2. Is mapping events to identities, accounts, credentials, and resources reliable?
3. Is data retained long enough for the evaluation window?
4. Were there collection outages, configuration changes, or ingestion lags?
5. Are timestamps normalized, distinguishing event occurrence time from event ingestion time?
6. Has the permission existed long enough for the observation rule to apply?

For example, an illustrative policy requires reviewing permissions unused for 60 days. If logs retain only 30 days, you cannot rely on them to assert the permission went unused for 60 days. The proper conclusion is insufficient evidence for the required window.

A value of `lastUsedAt: null` can also carry several meanings: no usage recorded in a fully observed window, telemetry unsupported, data not yet ingested, or events unlinked. Do not use a single null value for every case without an explanatory status.

An illustrative classification model:

| Classification | Meaning | Handling direction |
|---|---|---|
| Observed relevant activity | Evidence of usage matching target object and window | Continue evaluating need and risk if needed |
| Suspected inactive | No relevant usage observed and defined data criteria met | Route to review; do not treat as a revocation decision |
| Insufficient observation time | Permission newly granted or measurement newly started | Monitor and re-evaluate; do not bypass other risk controls |
| Insufficient data | Missing coverage, logs, or identity linkage | Remediate data quality; route for accountable evaluation |
| Monitored exception | Valid reason exists for low usage | Manage owner, duration, and related controls |

"Insufficient data" must not automatically convert to "retain indefinitely." It creates a duty to verify, supplement observation, or decide under risk policy. Neither should it be quietly flipped to "confirmed unused."

## 5. Observation windows and detection rules

Time thresholds must fit permission type, business cycles, and risk levels. A permission for daily tasks differs from one for year-end closing. No single day count fits all organizations and entitlements.

A detection rule must define at least:

- Target object and evaluated scope.
- Which events qualify as relevant usage.
- Observation window and coverage requirements.
- How new permissions, leaves of absence, seasonal work, and workloads are handled.
- Authoritative sources for verifying owners and needs.
- Review routing, deadlines, and conditions for automated action if any.

The following conceptual rule only produces candidates for review:

```text
function classifyForReview(assignment, observation, policy):
    if not observation.coversRelevantAccessPaths:
        return INSUFFICIENT_DATA

    if not observation.identityMappingReliable:
        return INSUFFICIENT_DATA

    if assignment.age < policy.requiredObservationWindow:
        return OBSERVATION_NOT_MATURE

    if not observation.coversRequiredWindowWithoutKnownGaps:
        return INSUFFICIENT_DATA

    if observation.hasRelevantSuccessfulUseInWindow:
        return OBSERVED_IN_USE

    return CANDIDATE_INACTIVE
```

This pseudocode is not a full implementation and does not execute revocations. Coverage conditions must reflect actual capabilities of each source. Actions needed early due to termination, incidents, or policy violations must not wait for this window to mature.

If a latest relevant use timestamp exists, compute the gap to evaluation time. If no usage was ever observed, use assignment age or observation window as basis only when data conditions allow; never turn account creation date into last-used date.

When rotating credentials, migrating accounts, or changing log collectors, examine data continuity. Do not assume an unused new credential means an old workload is inactive, nor attach an old credential's history to an unrelated new subject.

## 6. From candidates to governance decisions

Detection lists must be enriched with context: subject, owner, permission, resource, grant source, existing expiration, current tasks, review history, and revocation impact.

An appropriate workflow:

```mermaid
flowchart TD
    A[Detect candidate with little or no usage] --> B[Verify coverage and evidence quality]
    B --> C{Sufficient data per rules?}
    C -->|Not yet| D[Assign data-gap remediation]
    C -->|Yes| E[Evaluate need, owner, and impact]
    E --> F{Decision}
    F -->|Justified retain| G[Record reason and re-evaluation point]
    F -->|Adjust or revoke| H[Create explicitly scoped action]
    F -->|Needs more verification| I[Supplement or escalate]
    H --> J[Check current state before execution]
    J --> K[Apply change]
    K --> L[Reconcile outcome and effective access]
```

Direct managers can confirm an employee's job duties, whereas application or data owners usually need to explain entitlements. For workloads, an owner accountable for the service and understanding its dependencies is needed.

Reviewers should have options such as revoke, narrow, retain with justification, time-bound exception, or need more info. A reason like "might need later" is insufficiently clear without purpose, scope, and a re-evaluation mechanism.

If no one responds, workflows remind and escalate per rules. Never log silence as confirmed need. If the organization has a policy of auto-expiration when unconfirmed, record it as a policy-driven action and ensure it applies to the intended targets.

For privileged access, consider removing standing privileges and shifting to on-demand, time-bound grants with strengthened authentication and appropriate approvals. This is an access-model change requiring design, not merely relabeling an old permission.

## 7. Selecting properly scoped actions and handling exceptions

### Revoking a permission differs from deleting an account

If only one entitlement is no longer needed, do not default to disabling the entire account. If the account itself has no remaining purpose, disabling or deprovisioning per policy may be needed; deleting accounts and data is a separate decision from blocking access.

Inherited permissions must be handled at the right source. Removing a direct assignment may not eliminate access if another role or group remains. Editing a shared role to fix one individual case can impact many people outside the decision scope.

For permissions derived from attributes or dynamic policies, deleting only at the target may cause provisioning workflows to recreate them. Address the authoritative data source or provisioning rule under proper authority, and reconcile after subsequent sync cycles.

### Cases with low usage that still serve a purpose

| Case | What to verify | Possible management approach |
|---|---|---|
| Employee on leave or sabbatical | Status from authoritative source, expected return date, and permission types | Handle per policy; separately evaluate sensitive permissions |
| Quarterly or annual tasks | Business calendar, owner, and scope needed per cycle | Time-bound grants or cycle-aligned reviews |
| Emergency recovery | Accountability, activation conditions, and safe usability | Break-glass workflow, controlled testing, and monitoring |
| Standby workload | Failover architecture, dependencies, and operational requirements | Least privilege, clear owner, and periodic verification |
| Credential with no observed use | Observation scope, credential ID, and possible remaining dependencies | Verify, narrow, or revoke each credential with verification |

Exceptions need an owner, justification, scope, duration, and appropriate approver. Never create a permanent exclusion list for every account named "service," "backup," or "emergency."

Suspending before deleting can ease recovery in some situations, but is not guaranteed disruption-free. Disabling a workload with undocumented dependencies can still break processing chains.

If a workflow exists to restore access after mistaken revocation, re-verify need and authority. Do not reopen permissions for anyone simply because they report inability to log in; nor automatically restore permissions for identities revoked due to incidents or termination.

## 8. Execution must consider concurrent changes and remaining access paths

Review decisions often rely on snapshots while systems keep changing. A suspected-unused assignment may have been deleted, re-granted for a different purpose, or started seeing usage while pending remediation.

Each action must bind to object IDs, resources, grant sources, and appropriate versions or state evidence. Before execution, re-check current state and decision conditions.

New activity may alter the "unused" classification, yet does not automatically prove the permission is valid: it could be a new need, a test task, or suspicious activity. If relevant changes occurred, route for re-evaluation per policy instead of silently canceling or blindly continuing the old command.

When invoking connectors:

1. Use a stable operation ID for the same remediation intent.
2. Check current state on timeouts since the target may have applied the change.
3. Track failures and partial outcomes if affecting multiple systems.
4. Reconcile grant sources and effective access against the intended goal.
5. Confirm sync cycles do not unexpectedly recreate the permission.

A "command received" response does not equal "revoked." Group membership changes also may not immediately invalidate sessions, tokens, or credentials across every application. For high-risk permissions, handle those access paths according to target-system capabilities and document limits.

Separate decision states like `REVOKE` from execution states like `QUEUED`, `FAILED`, or `VERIFIED`. Items that have not reached target outcomes must not be reported complete solely because a reviewer chose revoke.

## 9. Example: report export permission with no observed usage

An organization has an illustrative rule placing report export permissions under review when no relevant usage appears in 60 days and data meets observation requirements. This is a learning example, not a universal threshold across organizations.

Hanh's account still reads reports daily. Hanh previously received detailed data export access for project B, but left the project. Login logs show recent activity; export logs within project B scope show zero usage events in the defined window.

A detection record could be represented as follows:

```yaml
reviewItemId: inactive-item-019
subjectId: employee-319
accountId: reporting-u319
assignmentId: assignment-610
entitlementId: export-detailed-report
resourceScope: project-b
observation:
  windowStart: "2026-09-27T00:00:00Z"
  windowEnd: "2026-11-26T00:00:00Z"
  coverageStatus: SUFFICIENT_FOR_DEFINED_RULE
  relevantSuccessfulUseObserved: false
  lastRelevantUseAt: null
classification: CANDIDATE_INACTIVE
decision:
  state: PENDING
remediation:
  state: NOT_STARTED
```

The data above is only an illustrative schema. `coverageStatus` is a system assessment based on observation sources, not a flag for requesters to set arbitrarily. `lastRelevantUseAt: null` is interpreted within the described scope and data condition, not meaning "never used in all history."

Remediation workflow:

1. Verify logs covered the full rule window, accounting for ingestion latency and monitored export paths.
2. Check account linkage to Hanh and entitlement grant source.
3. Manager and data owner confirm Hanh no longer has tasks on project B.
4. Reviewer decides to revoke the project B entitlement while retaining still-needed report reading rights.
5. Connector re-checks the assignment before removal, then reconciles effective access and other grant paths.
6. If an inherited path retains export capability, continue remediation; do not mark the revocation goal complete.

If logs covered only 20 days, the first step must record insufficient data. The owner can still confirm Hanh no longer has a need and decide to revoke on that business basis. The record must reflect that actual basis rather than claiming 60 days of non-use was proven.

If the target is a year-end report-export workload, the same inactivity signal may lead to a different decision: verify run schedule, retain required scope until a defined deadline, or shift to period-scoped provisioning.

## 10. Evidence, metrics, and common pitfalls

Review records must preserve the chain from detection to outcome: subject, entitlement, resource, grant source, observation window, data limitations, detection rule, reviewer, justification, exceptions, and execution actions.

Logs must be protected from unauthorized edits and restricted in access. Do not place tokens, API keys, or passwords into records. Activity data and HR details must be used for intended purposes under appropriate organizational retention periods.

Metrics should be separated:

| Metric group | Example | What must not be inferred |
|---|---|---|
| Observation quality | Proportion of systems and permissions with sufficient window data | Zero candidates does not mean zero excess permissions |
| Review processing | Candidates with valid decisions; items missing owners | Having a decision does not mean permissions changed |
| Execution outcome | Verified revocations; failed or overdue actions | Command sent successfully does not prove access lost validity |
| Exceptions | Active, expired, and unreviewed exceptions | An exception with a note does not mean risk is resolved |
| Operational impact | Mistaken revocations, restore requests, and root causes | High removal rates do not automatically prove good quality |

For example, out of 100 candidates, 30 lack sufficient data. Among 70 with sufficient data, reviewers decide to revoke 50 and retain 20 with justification. If only 45 revocations are verified complete, the verified revocation completion rate is 45/50 = 90%; 5 actions remain unfinished and 30 cases still lack data. One cannot report all 100 candidates as processed.

Mistakes to recognize:

- Using last login to confirm every entitlement on an account is still needed.
- Treating empty data or connector failures as proof of inactivity.
- Applying one threshold across employees, scheduled workloads, and emergency accounts.
- Revoking an entire account when only one unneeded permission should be removed.
- Creating permanent exceptions without owners or expiration dates.
- Closing items before verifying target outcomes or checking for re-provisioning.
- Optimizing count of removed permissions while ignoring data quality and business disruption.

## 11. Self-check

1. How can a user who logs in every day still hold inactive permissions?
2. Why does having no events in 30 days of logs fail to prove non-use over 60 days?
3. What else must be known before interpreting `lastUsedAt: null`?
4. When does a low-activity workload still have reason to keep permissions, and how must exceptions be governed?
5. Why might deleting one assignment fail to remove effective access?
6. What evidence is needed to prove a revocation decision was executed within the right scope?

Inactive access reviews deliver value when turning low-usage signals into justified decisions and verified changes. Process quality depends simultaneously on observability, understanding business need, and tracking outcomes across the full permission lifecycle.
