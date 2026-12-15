# Dormant privileged account

## 1. What is a dormant privileged account?

A **dormant privileged account** is an account that still holds privileges or the ability to receive privileges yet has no verified appropriate activity within an organization-defined period. It may be called an inactive privileged account or an abandoned privileged account, depending on verification outcomes.

Two ideas must be separated:

- **No activity observed:** currently available data sources have not recorded usage.
- **Confirmed no longer needed:** accountable owners alongside appropriate evidence show the account or permissions no longer serve a valid task.

The first idea is a signal to inspect. By itself, it is insufficient to conclude the second.

In PAM, an unused account that still retains administrative permissions is a privilege path requiring management. Passwords, keys, or delegation relationships may remain valid while rare usage makes abnormal changes harder to notice.

The goal of handling dormant accounts is reducing unneeded permissions and credentials while protecting operations and recovery capabilities. The same decision cannot be applied blindly to personal admin accounts, quarterly service accounts, and emergency accounts.

## 2. Distinguishing dormant from similar states

| State | Meaning | Relationship to dormant |
|---|---|---|
| Dormant by observation criteria | No appropriate activity seen within an evaluation-eligible window | Basis for verifying need and risk |
| Insufficient data | Missing logs, observation duration, or source coverage | Cannot reliably conclude dormant yet |
| Orphaned — lacking appropriate owner | No accountable person or team, or related subject left the organization | May be active or inactive |
| Disabled | A platform mechanism blocked or restricted the account | Does not itself prove all sessions, tokens, or credentials expired |
| Expired | An account, permission, or credential passed its limit under a specific mechanism | Must identify the exact expired object |
| Unused permissions | Account is active yet does not exercise a specific strong permission | Permissions can be narrowed while keeping the account |
| Intentionally rarely used account | Retained for long-cycle periodic tasks or recovery | Requires controlled exception and review, not assumed abandoned |
| Newly provisioned awaiting use | Recently created or granted permissions | Not enough time elapsed to judge by ordinary thresholds |

For example, an engineer's account may log into the internal portal every day yet never use database administrative permissions for six months. The account is not dormant by general login criteria, yet the administrative permissions may no longer be needed.

Conversely, a backup account running only at quarter-end may show no activity for 60 days while still serving a legitimate task. Check job schedules, execution evidence, and owners before deciding.

## 3. Why do dormant accounts create risk?

### 3.1. Permissions remain even though need may have ended

Someone transferring departments while keeping old administrative roles creates inappropriate standing privileges. A decommissioned application can leave behind service accounts, keys, and trust relationships across multiple systems.

Lack of use does not cause those permissions to disappear. If credentials are obtained or a delegation path is abused, the account can still become a starting point for privileged activity.

### 3.2. Easily lacks active oversight

Infrequently used accounts may no longer have anyone checking alerts, confirming purpose, or noticing abnormal changes. The owner listed in inventory may have transferred teams while contact details grew stale.

An account combining strong permissions, long-lived credentials, and missing accountability deserves priority verification. This is a multi-factor assessment, not solely days since last login.

### 3.3. Credentials and access paths may be overlooked

An account may use passwords, SSH keys, certificates, tokens, or identity federation relationships. Changing one password does not automatically handle all remaining methods.

Unrotated credentials, unmanaged copies, or permissions on a dependent system may persist after an account is considered unused. Handling dormant accounts must therefore examine the account, permissions, credentials, and related sessions.

### 3.4. Inactivity does not mean already compromised

Dormancy is a risk-governance signal, not proof an account was compromised. If unusual logins or actions appear from a long-unused account, cross-check context and investigate.

Reuse may be legitimate, such as a scheduled recovery test. Or it may be abuse. Conclusions must rest on evidence rather than solely on a dormant label.

## 4. Choosing activity criteria suited to each account type

### 4.1. Timestamps carry different meanings

| Data point | What does it show? | What does it not prove by itself? |
|---|---|---|
| Last successful authentication | One authentication recorded by the source | Administrative permissions were used or remain needed |
| Last administrative session opened | A session established via observed path | Which specific actions occurred inside the session |
| Last role activation | Permissions activated per corresponding mechanism | Task completed |
| Last privileged action executed | Activity occurred on an observed resource | All other usage paths are covered |
| Last secret retrieval | A subject retrieved the credential from managed vault | Credential was used at target or only by that person |
| Last owner confirmation | Person or team confirmed accountability | Account generated technical activity |
| Last inventory collection | Source still sees account or configuration | Account was used |

Do not merge all these timestamps into a single "last active" field without disclosing calculation rules. A management tool reading account metadata should not automatically count as business activity of that account.

Failed authentications may be security signals yet do not prove a subject successfully used the account. They should not automatically clear a dormant flag under valid-activity criteria.

### 4.2. Personal accounts

For human administrators, examine logins via authorized paths, permission activations, sessions, and actions at target systems. Also cross-check employment status, current role, and assigned tasks.

Distinguish a personal account remaining active in daily apps from special privileges still being used. If admin permissions are no longer needed, the solution may be removing the role or moving to eligible-for-activation permissions rather than locking the entire working identity.

### 4.3. Service and workload accounts

Service accounts may operate via APIs, database connections, agents, or background jobs without interactive logins. A long-lived connection can also continue being used without generating a new authentication per operation.

Evaluation sources should include application logs, job runs, target activity, and credential or role issuance events, depending on architecture. Check run schedules, dependent services, and workload owners.

A health-check task can generate periodic activity even after primary business functions ceased. Mechanical activity does not itself prove all current permissions remain necessary.

### 4.4. Emergency accounts and rarely used tasks

Break-glass or recovery accounts may go unused for long periods by design. Manage them with clear purpose, owners, credential protection, usage alerts, and scheduled testing.

Do not generate fake activity just so an account passes dormant reports. Legitimate tests should be recorded separately so readers know it is recovery-capability verification rather than daily administrative need.

## 5. Setting thresholds without turning thresholds into conclusions

### 5.1. No single day count fits every account

Thresholds must depend on subject type, task frequency, privilege level, system criticality, and data coverage. If policy uses milestones like 30, 60, or 90 days, state the applicability scope clearly; these numbers are not universal rules for every environment.

Illustrative examples:

| Object type | How to build criteria | How to use results |
|---|---|---|
| Frequently used personal admin permissions | Threshold per work frequency and review policy | Verify need, consider removing standing permissions |
| Nightly service account | Detect missed runs or unexpected absence of activity | Check service and dependencies; may indicate operational failure |
| Account for quarterly tasks | Window wide enough to cover expected cycle plus buffer | Cross-check execution period rather than applying daily-task thresholds |
| Emergency account | Verify need, protection, and tests instead of frequent-use requirement | Maintain accountable exception and track every usage |
| Newly granted permissions | Consider time since grant and purpose | Do not evaluate like long-standing permissions |

Alert sensitivity differs from revocation decisions. One threshold can place items onto an early-review list, while disabling actions require verification and additional conditions.

### 5.2. Observation window must be long enough with sufficient sources

Suppose the criterion is 90 days of inactivity while the system retains logs for only 30 days. Seeing no events means the accurate conclusion is insufficient data to confirm the full 90-day window.

Beyond length, know which access paths were recorded. Having PAM gateway logs without direct API or console logs cannot confirm zero activity across all paths.

A conclusion should state clearly:

> No appropriate privileged activity was observed within the defined window, with listed sources and limitations; verify need before acting.

### 5.3. Separate missing data from "never used"

An empty value could mean never used within recorded scope, failed to collect, unsupported source, or newly discovered account. These cases differ.

Do not replace every empty value with a very old date and automatically classify it as dormant. Data-quality statuses and explicit reasons are required. Even with reliable data showing an account was created and never used, still check time since creation and intended purpose.

## 6. An explainable evaluation model

### 6.1. Conditions to generate a dormant candidate

An evaluation workflow can check in order:

1. Identify which account or permission is under review and the resource scope.
2. Confirm the subject still holds privileges or ability to receive special permissions.
3. Determine subject type, task cycle, and applicable policy.
4. Check observation duration, data sources, and gaps.
5. Search for matching activity in the window, separating business activity from testing or monitoring.
6. If no activity is seen and data meets criteria, generate a dormant candidate.
7. If data is insufficient, create a verification task instead of concluding inactivity.
8. Cross-check owner, need, dependencies, and exceptions before choosing action.

A dormant candidate is a detection result, not an order to disable the account.

### 6.2. Example assessment record

The following data is an illustrative example, not a product configuration or default policy:

```json
{
  "assessment_id": "DORM-028",
  "principal_reference": "account-0091",
  "scope": "orders-production",
  "identity_type": "human-admin",
  "policy_reference": "POL-ADMIN-REVIEW-03",
  "inactivity_threshold_days": 90,
  "evaluated_at": "2026-11-26T04:00:00Z",
  "observation": {
    "from": "2026-07-01T00:00:00Z",
    "through": "2026-11-26T03:00:00Z",
    "coverage": "verified-for-declared-access-paths",
    "last_successful_authentication_at": "2026-08-01T02:00:00Z",
    "last_privileged_action_at": "2026-08-01T02:10:00Z",
    "evidence_references": ["AUTH-310", "TARGET-480"]
  },
  "finding": "candidate-dormant",
  "owner_team": "platform-operations",
  "required_next_step": "validate-business-need-and-dependencies"
}
```

In the example, the 90-day threshold is illustrative only. Coverage is limited to declared access paths; if out-of-scope paths are discovered, update the assessment.

The record retains evidence sources and next steps to explain the conclusion. It contains no passwords, keys, or tokens, and does not itself execute revocation.

## 7. Workflow for handling a dormant candidate

### Step 1: Re-verify the finding

Confirm identifier, account source, permissions, and evaluated timeframe. Check which sources succeeded, which failed, and whether events may arrive late.

Cross-check creation time, grant time, and rename or recreation timestamps. A reused name does not mean old activity belongs to the current account.

If anomalies appear such as usage from an unfamiliar source or unjustified permission changes, escalation to incident response may be needed. Do not continue handling as routine cleanup if signs of abuse already exist.

### Step 2: Confirm accountable person and purpose

Contact the right system owner or service owner per organizational process. For personal accounts, cross-check current job roles; for service accounts, identify the application and operations team.

Concrete answers are needed: which task still needs it, which permissions, which resources, and expected frequency. A vague confirmation like "just in case" is insufficient to keep full standing permissions without clear purpose and controls.

An unresponsive owner is an issue requiring escalation per policy, not proof the account is definitely unused.

### Step 3: Check dependencies and access methods

Locate potentially related jobs, applications, agents, connection configs, credential stores, and delegation relationships. Check long-interval scheduled tasks, recovery, and long-lived connections too.

No secret values need retrieval to list dependencies. Use metadata, management references, and execution evidence when possible.

For accounts using static credentials, determine whether the credential is used by multiple parties or has out-of-process copies. Certainty here affects subsequent revocation and verification.

### Step 4: Choose handling based on need and risk

| Verification outcome | Handling to consider |
|---|---|
| Account no longer needed and no valid dependencies remain | Disable or terminate per process, handle permissions and credentials |
| Account still used yet special permissions no longer needed | Revoke or narrow permissions, preserve valid access |
| Privileges needed only per task | Move from standing permissions to JIT or suitable activation mechanism |
| Task needs only a narrow set of operations | Apply least privilege and JEA per platform capabilities |
| Infrequent task remains valid | Retain conditionally, record cycle and review deadline |
| Emergency account needed | Exception with owner, credential protection, and testing |
| Insufficient data or unclear dependencies | Gather evidence, manage temporary risk, schedule verification |
| Signs of compromise | Execute response procedures, preserve evidence, and contain appropriately |

JIT addresses when and how long permissions are used. JEA aims to restrict administrative capability to necessary tasks. These two mechanisms do not make the account vanish, nor do they automatically handle all remaining credentials.

### Step 5: Execute changes in a controlled manner

For changes that could affect services, define scope, timing, executor, testing method, and appropriate rollback plans. Testing on a subset of scope first may be viable if architecture allows.

Disabling before deleting can be an intermediate step in some workflows. However, not every platform behaves identically or needs the same waiting period; do not treat this as a mandatory formula for every system.

If restoration is needed after a change, execute via need-verification and re-granting workflows. When credentials are suspected exposed, do not restore by continuing to trust the old credential.

### Step 6: Confirm actual outcomes

Check status on target platforms, impact on legitimate tasks, and related permission layers. Record success, failure, or undetermined status per component.

A "lock command sent" notice from an orchestrator does not prove the account is locked at the target. If tasks fail or gaps remain, keep remediation items open with an accountable assignee.

### Step 7: Update inventory and monitor post-change

Update need, owner, permission state, credentials, and handling evidence. Retain necessary history for investigation instead of erasing all traces when an account is terminated.

Watch for attempts to use handled accounts or credentials. A failed authentication may stem from unupdated legacy configs or anomalous behavior; cross-check source and context.

## 8. Revocation must check multiple layers, not just a "disable" button

### 8.1. Account and permissions at the target system

An account may receive permissions from roles, groups, local configurations, or trust relationships. Locking an identity at the source does not always mean all related target accounts are locked.

If only one permission is unneeded, remove that permission without terminating the whole account. Check whether indirect permissions or other roles recreate equivalent capability.

### 8.2. Sessions and tokens

Opened sessions or issued tokens may have validity mechanisms distinct from the source account. Determine whether the platform supports termination, revocation, or only waiting for expiration, along with practical limits.

Do not report "fully revoked" simply from removing a role without checking active sessions. Where immediate termination is impossible, state remaining validity scope and risk-management measures.

### 8.3. Static and short-lived credentials

Passwords, SSH keys, and long-lived secrets must be disabled, replaced, or removed from trusted stores via corresponding mechanisms. Deleting a vault record does not invalidate a credential on target systems.

For short-lived credentials, check revocability, expiration time, and effect on created sessions. Do not assume all tokens can be "rotated" in the same way passwords are changed.

### 8.4. Automation and delegation relationships

Pipelines, agents, or other applications may keep using a principal or requesting new credentials. Stopping an access path may require updating issuance permissions, trust relationships, or consumer configurations.

Conversely, changing a secret without updating valid dependents can cause disruption. Distinguish stopping usage from transitioning to a new authentication mechanism while maintaining service continuity.

## 9. End-to-end example: three accounts all lacking recent logins

### 9.1. Initial detection results

The PAM team examines three accounts lacking new login events in a 90-day tracking source. This timeframe illustrates the evaluation run, not a standard threshold for every account.

| Account | Current permissions | Initial observation |
|---|---|---|
| `minh.db-admin` | Database admin role | No logins or privileged operations seen in verified sources |
| `svc-quarterly-export` | Data export permissions for quarter-end reports | No interactive logins; actual activity insufficiently cross-checked |
| `emergency-platform` | Platform recovery permissions | Not used for daily work; has emergency purpose |

A rule based solely on logins might place all three in the same bucket. Appropriate decisions require supplementary data.

### 9.2. Personal admin account with no remaining duty

Cross-checking shows Minh moved to application development and no longer performs database administration. The system owner confirms the old role is unneeded.

A reasonable action is revoking administrative permissions and unneeded dedicated admin accounts while keeping Minh's daily working identity. Check related sessions, tokens, and credentials per architecture, then verify results at the database.

There is no need to lock all of Minh's access merely to handle an old administrative permission.

### 9.3. Service account with a long cycle

Job logs show `svc-quarterly-export` was used via non-interactive connections during reporting periods. The initial "user login" source did not reflect this usage path.

Operations confirms schedule, owner, data scope, and dependencies. The account is not considered abandoned merely due to missing interactive logins, yet whether its export permissions exceed task scope still requires review.

If the function runs only during a short window, evaluate time-bound permissions and credentials instead of continuous broad permissions. Check platform capabilities and provisioning reliability before altering.

### 9.4. Emergency account retained under controls

`emergency-platform` serves recovery when primary identity paths fail. The account is retained under an exception with an owner, credential protection, usage monitoring, and test schedule.

The right status is not "normal activity", because the account is genuinely rarely used. Record explicitly: no operational activity in the window; emergency need confirmed; exception valid until next review.

Every unplanned usage must be verified, even if the account subsequently no longer meets dormant criteria.

## 10. Decision flow

```mermaid
flowchart TD
    A[Privileged account or permission] --> B{Sufficient data to evaluate?}
    B -- No --> C[Add sources and record gap]
    B -- Yes --> D{Matching activity in window?}
    D -- Yes --> E[Evaluate need and permission scope periodically]
    D -- No --> F[Create dormant candidate]
    F --> G[Verify owner, purpose, and dependencies]
    G --> H{Need confirmed?}
    H -- No longer --> I[Revoke or terminate per workflow]
    H -- Yes --> J[Retain conditionally or narrow permissions]
    H -- Unclear --> K[Manage temporary risk and continue verifying]
    I --> L[Verify account, permissions, sessions, and credentials at target]
    J --> L
    L --> M[Update inventory and save evidence]
```

This flow does not replace incident response when signs of compromise appear. In that case, prioritize containment and evidence preservation per risk level while recording known decisions and limits.

## 11. Evidence and handling accountability

### 11.1. Minimum record of a handling outcome

| Evidence group | Content to keep |
|---|---|
| Detection | Account or permission identifier, threshold, window, sources, and data limits |
| Verification | Owner, purpose, dependencies, cross-check results, and confirmation date |
| Decision | Keep, narrow, move to temporary permissions, or terminate; decision basis |
| Execution | Executing person or workload, change ID, timestamp, scope |
| Outcome | Target status, related sessions and credentials, service checks |
| Remaining items | Exceptions, unfinished work, assignee, and remediation deadline |

Logs or reports need not contain secret values. Credential references, observation sources, and event IDs are usually better suited for connecting evidence.

### 11.2. Division of responsibilities

IAM/PAM teams can detect and coordinate. System owners confirm impact and needed permissions. Service owners confirm dependent applications. Operations teams execute changes and verify services; security teams engage when abuse signals appear.

Approvers do not replace checking outcomes at targets. Similarly, inventory owners do not inherently hold enough context to decide deleting a service account.

For exceptions, require an accountable owner, rationale, compensating controls, and review deadline. Exceptions should not become permanent labels letting accounts escape all future reviews.

## 12. Automating detection and handling

### 12.1. What parts can be automated?

Steps often automatable include data collection, freshness checks, calculating per-account-type criteria, generating candidates, dispatching verification tasks, and reconciling change outcomes.

Automation should preserve decision provenance: policy version, data window, observation sources, and why the account was flagged. When source data is missing, the system must represent an undetermined state rather than silently treating it as unused.

Sources with different latencies must be accounted for per policy. An evaluation job running at 10:00 with complete data only up to 08:00 must disclose the actual observation cutoff.

### 12.2. When to limit automated actions?

Automated disabling can fit groups with well-defined workflows and conditions. It requires small scope, sufficiently reliable data, exception handling, dependency checks, and outcome verification.

Critical service accounts, emergency paths, and unowned objects require separate evaluation. Do not apply a blanket "past threshold equals delete" rule across the entire system.

Even when decisions are automated, handle per-target errors and ensure someone owns unresolved changes. A job completing does not mean every account in the list succeeded.

### 12.3. Avoid creating incentives for false reporting

Do not instruct users to log in periodically merely to clear alerts when no real task exists. That keeps unneeded permissions alive and empties metrics of meaning.

Also do not drop hard-to-verify accounts from the denominator. Keep them grouped as data gaps or open items so the true situation remains visible.

## 13. Metrics to track effectiveness

Do not measure only locked account counts. Know whether handling reduces excess privilege paths and whether it causes operational failures.

| Metric | Meaning | What to disclose |
|---|---|---|
| Evaluation coverage | Percentage of accounts or permissions evaluated with eligible data | Inventory scope, sources, and gaps |
| Dormant candidates by type | Verification workload per group | Thresholds, cycles, and evaluation timestamp |
| Owner confirmation time | Ability to turn detections into decisions | Unresponsive teams and exceptions |
| Standing permissions narrowed | Unneeded permissions removed or transitioned in model | Enforcement results and remaining needs |
| Verified revocation outcomes | Completion level at relevant enforcement points | Unhandled sessions or credentials |
| Post-change impact | Job failures, disruptions, or re-grant requests | Root causes and workflow improvements |
| Active and overdue exceptions | Governance of rarely used cases | Owners, review deadlines, and compensating controls |

For example, "80% of candidates handled" must define which outcomes count as handled: revoked, retained with justification, or merely closed. Do not lump them together to give the impression 80% of accounts were removed.

If dormant rates drop after logging stopped or after altering the denominator, that is not evidence of reduced risk. Metrics must accompany data quality and calculation-change history.

## 14. Misconceptions to avoid

| Misconception | Correct understanding |
|---|---|
| No logs means no activity | May lack sources, window, or collection permissions |
| Recent login means admin permissions are still needed | Account activity and need for specific permissions are two different questions |
| Every account over 90 days must be deleted | Thresholds depend on policy and account type; verification required |
| Service accounts without interactive logins are dormant | Must check APIs, jobs, connections, and workload activity |
| Rarely used emergency accounts are invalid | May be intentional design, yet require controls and reviews |
| Owner not replying means no dependencies remain | That is missing confirmation, not a technical conclusion |
| Locking the account ends all permissions | Must check target permissions, sessions, tokens, credentials, and delegations |
| Deleting the secret from the vault revokes it at targets | Target system must lose authentication validity via proper mechanism |
| Generating periodic logins solves dormancy | Only alters metrics if no genuine need exists |
| Dormant means the account was compromised | It is a risk-governance signal; separate evidence needed to conclude compromise |

## 15. Core takeaways

Dormant privileged accounts must be evaluated from **usage need, remaining permissions, activity data, and observation coverage**. Absence of observed activity is only the starting point; deciding to retain or revoke requires an owner, dependency checks, and sound justification.

PAM helps convert findings into reduced standing privileges, JIT/JEA provisioning, credential management, monitoring, and verified revocation. A solid workflow both closes unneeded privilege paths and preserves operational and recovery capability with clear evidence.
