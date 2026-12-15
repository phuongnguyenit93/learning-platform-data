# Verifying Joiner Completion in IAM Identity Lifecycle Management

## 1. What Does "Joiner Completion" Mean?

In **Identity and Access Management (IAM)**, **Joiner** is the phase that brings a new subject into the organization's identity management scope: ingesting info from an authoritative source, verifying identity, creating or linking accounts, establishing login capability, and granting job-appropriate permissions. **Verifying Joiner completion** is the step of checking with evidence that mandatory requirements of this process have been executed accurately, on the right systems, and at the right time.

For example, HR confirms An starts work on 01/12. IAM created an account on the Identity Provider (**IdP**) and sent account creation requests to three applications. **Simply having IAM send all three requests does not mean Joiner is complete**: the third app might reject account creation; another account might receive the wrong admin group; or An may not have enrolled a required authentication method yet.

To confirm completion, the system must distinguish at least three milestones:

| Milestone | Meaning | Example Evidence |
|---|---|---|
| **Technical readiness** | Identity and mandatory accounts/permissions have been provisioned, accurately verified, and ready per policy | Account exists on right identity, effective entitlements and MFA/login conditions handled |
| **User activation** | User completed required self-service steps, if any | Completed MFA enrollment, account activation, or valid first login |
| **Business closure** | Acceptance criteria of manager, app owners, and operations are satisfied | Responsible owners confirm needed access; exceptions have explicit decisions |

Milestone names and sequences may vary across organizations. **Do not force waiting for first login if "technical readiness" only requires the environment to be ready**; instead track "not yet activated" separately. Conversely, if policy mandates MFA registration before work is permitted, never mark full completion while MFA remains unset.

The verification goal is ensuring **right person, right time, right accounts, right resources, right permissions, right auth conditions, and traceability**. This opens the **Joiner–Mover–Leaver (JML)** lifecycle; Joiner evidence later becomes the baseline for reviewing and revoking access when employees change roles or leave.

## 2. Conditions Required in Acceptance Criteria

A Joiner completion workflow must not rely on a single `success = true` flag. Criteria are defined by **identity type, role, sensitivity level, and mandatory systems**.

| Condition Group | Verification Question | Passing Indicator |
|---|---|---|
| **HR source** | Has HRIS/sponsor confirmed the employment relationship? | Approved record, stable ID, effective date, valid worker type |
| **Identity verification** | Is the identity bound to the right human or workload? | Verification flow meets required assurance, no duplicates or mislinks |
| **Lifecycle state** | Has the person reached their activation date? | Status, activation schedule, and duration align with policy |
| **IdP account** | Is the account created/linked accurately? | Accurate account ID, appropriate login state, no duplicate records |
| **Auth and recovery** | Are MFA policies, recovery, and security requirements ready? | Meets mandatory requirements for the acceptance stage |
| **App accounts** | Have mandatory applications provisioned successfully? | Accounts actually exist on targets and link to right identity |
| **Access permissions** | Do groups, roles, entitlements match job and approvals? | No missing mandatory permissions and no out-of-scope access |
| **Policy enforcement** | Can the user use the exact resources policy permits? | Effective permissions at app/API match, no leakage outside scope |
| **Auditing** | Can we explain who requested, approved, what was granted, and outcomes? | Logs link HR source, IAM decisions, and target confirmations |
| **Exceptions** | Are there delayed, rejected, or user-pending items? | Flagged, assigned for resolution, and closed only once criteria met |

**Mandatory** and **optional** items must be classified upfront. An app unrelated to An's role should not block Joiner completion. An app mandatory for An's job or a critical security control must never be skipped just to hit completion-rate targets.

## 3. Precisely Defining the Scope of a Joiner Case

A Joiner case should have a **unique case ID**, verified subject, relationship type, source version, effective time, policy, and list of items to complete.

| Attribute | Example | Meaning |
|---|---|---|
| `joinerCaseId` | `joiner-2026-1842` | Tracks all steps and retries within the same case |
| `personId` / `workerId` | `person-482` / `worker-915` | Links to trusted HR source |
| `employmentId` | `employment-2026-38` | Identifies current employment relationship |
| `identityId` | `iam-id-482` | Links to central digital identity |
| `workerType` | `employee` or `contractor` | Selects appropriate policy set |
| `startAt` / `endAt` | Normalized effective milestones | Drives activation, expiry, and scheduled jobs |
| `organizationId`, `jobCode`, `assignmentId` | Org, job title, project IDs | Computes granted permission set |
| `policyVersion` | `joiner-policy-v12` | Knows acceptance criteria in effect at processing time |
| `requiredTargets` | List of mandatory apps/controls | Distinguishes full success from partial success |

If a former employee is rehired (*rehire*), having an old `personId` is insufficient to carry over permissions from the prior stint. Verify the new relationship, inspect existing old accounts, and recompute permissions for the new role. When someone holds multiple concurrent active contracts, the Joiner case must bind to the exact **employment relationship**; never auto-spill permissions from Contract A into B.

Contractors or partners may come from a partner management system instead of HRIS. In that case, the Joiner case needs a **sponsor**, accountable organization, and corresponding expiration date. Machine identities follow a dedicated registration workflow rather than defaulting to an employee's record as a workload record.

## 4. Verifying Authoritative Sources and Verified Identities

### 4.1. Validating Events from HRIS or Sponsor Sources

Before concluding a Joiner is valid, check:

1. The event or record comes from an **authoritative source** for that identity type.
2. Hiring or sponsorship status is confirmed, not merely a tentative offer.
3. `workerId`, `employmentId`, and organization map cleanly; records are neither duplicated nor missing subject identification.
4. **Effective start date** is interpreted accurately per policy and timezone. Accounts staged before the start date may need to stay barred from login.
5. Version ID or effective time matches the current record; never let a superseded stale event activate a cancelled Joiner case.

A withdrawn hiring record or postponed start date must update the Joiner schedule and status. Never let pre-staged accounts auto-activate on an old schedule without checking the latest source state.

### 4.2. Verifying Subject and Preventing Wrong Merges

**Identity proofing** collects and verifies evidence about a subject at a policy-appropriate level. Verification methods depend on whether the worker is on-site, remote, a partner, or a workload. IAM must retain **verification outcomes and trails** at needed granularity, avoiding copying personal ID documents excessively into logs or tokens.

**Identity correlation** links the central identity to accounts on target systems. Never treat matching email or full name as sufficient proof to merge two people: emails can change, recycle, or forward. Any local account with unclear ownership must be verified before linking.

Successful identity verification is only the opening condition. It does not automatically prove applications granted the right groups, permissions, or login capability.

## 5. Verifying Account Creation and Safe Login Capability

### 5.1. IdP Account

When Joiner uses an **Identity Provider (IdP)**, verify:

- The account is created or linked to the right `identityId` and HR/authoritative ID.
- Username, internal identifiers, status, organization, and mandatory attributes are created accurately.
- The account is not activated prematurely; auth policies fit the role and risk tier.
- No duplicate accounts were created on event retries, nor was an account belonging to someone else reused.
- Admin permissions, account recovery permissions, and security-info modification permissions are separated per policy.

**Provisioning success** is the state where the account is created/updated; **authentication readiness** is the ability to satisfy login prerequisites. These two states can differ.

### 5.2. SSO and MFA

**Single Sign-On (SSO)** uses the IdP identity to authenticate into applications. Verification should cover expected **OpenID Connect (OIDC)** or **SAML** setup depending on platform, accurate account linking, required claim scopes, and appropriate login policies. Never emit live tokens into logs or treat account creation alone as proof the SSO protocol works cleanly.

For **Multi-Factor Authentication (MFA)** and recovery methods, distinguish:

1. **MFA policy assigned:** Does the IdP require the right protection level?
2. **User enrolled valid methods:** may be a user-driven item after receiving devices or accounts.
3. **MFA enforced on access:** actual login paths carry no exceptions bypassing security requirements.

If the workflow requires users to self-enroll MFA on first login, statuses should clearly show **ready for activation** versus **awaiting user completion**. A newcomer not logging in on day one is not automatically a provisioning error; business closure criteria must be set by the organization.

Never send temporary passwords or recovery codes into audit logs, improper notifications, or Joiner status records. Activation credential delivery must use organization-approved channels.

## 6. Verifying Provisioning via SCIM and Target Applications

**System for Cross-domain Identity Management (SCIM)** can sync users and groups from the IdP to supporting applications. A Joiner case often spans SCIM apps, custom-API apps, and systems provisioned via approved manual workflows.

Distinguish the steps:

| Step | Information Confirmed | Not Yet Proven |
|---|---|---|
| IAM generates provisioning command | Request targeting right objective exists | App received or processed it |
| Connector returns `accepted` | Request was accepted | Account created with permissions |
| App returns account ID | Account exists on target system | Roles, groups, ACLs, and login are right |
| Group sync completes | Group memberships updated | All local entitlements and effective permissions |
| Target account and permission reconciliation | Actual state matches goal at check time | Subsequent user-required actions, if incomplete |

Not all applications use the IdP's permission structure. SCIM typically supports user/group lifecycles, yet **does not automatically manage all local entitlements, app roles, shared folders, API keys, or tokens**. For every mandatory system, define state readback mechanisms and verification owners.

### Mandatory Application Matrix

Example for an analyst position:

| Target | Mandatory for Technical Readiness? | Verification Criteria |
|---|---|---|
| Enterprise IdP | Yes | Right identity, state, and auth policy |
| Analytics application | Yes | Account exists, read access to approved dashboards |
| Team document repository | Yes | Access to team workspace, no sensitive folders outside team |
| Specialized design tool | No, if outside role | No provisioning needed; does not block Joiner |
| Cloud admin access | Not by default | Granted only with business need, approval, and privilege controls |

The list above is illustrative; there is no identical mandatory app set for every employee or organization.

## 7. Checking Permissions: Neither Missing Nor Excessive

A Joiner can be misconfigured in two directions: **missing mandatory access** blocking work, or **excess access** risking data exposure and privilege abuse. Verification must check both.

**RBAC (Role-Based Access Control)** typically maps job titles/functions to roles, while **ABAC (Attribute-Based Access Control)** inspects attributes like employment status, org, project, region, resource sensitivity, or context. Never assign roles solely from self-declared user values; attributes driving authorization must come from trusted sources.

Suppose An belongs to Project Atlas and holds role `Analyst`. Illustrative policy:

~~~text
ALLOW An to view report IF:
    identity.status = ACTIVE
    AND employment.status = ACTIVE
    AND assignedProject(identity) = report.projectId
    AND hasApprovedRole(identity, "Analyst", report.projectId)
    AND action = READ
    AND all additional security conditions are met
    AND no higher-priority deny rule applies
ELSE: DENY
~~~

Acceptance testing should check both:

- **Positive check:** managed test accounts or effective-permission evidence shows An has `READ` on approved Atlas reports.
- **Negative check:** An lacks `DELETE` on reports, HR data visibility, or read access to other project reports without grounds.
- **API/backend access:** policies are enforced at trusted control points; hiding UI buttons alone never protects resources.
- **Alternative grant paths:** permissions via nested groups, inherited roles, or direct ACLs do not add out-of-scope access.
- **Time-bound conditions:** project or temporary support access carries expiry and an accountable resource owner.

Verification steps must never turn into unauthorized viewing of live sensitive data. Use test environments, test resources, policy simulation, or properly authorized permission-reading APIs. **Lacking evidence of effective permissions** differs from confirming permissions are accurate.

## 8. Process Model for Verifying Joiner Completion

The workflow can split into sequential or asynchronous acceptance gates:

~~~mermaid
flowchart TD
    A["HRIS / sponsor source confirms Joiner"] --> B["Verify identity, source, effective date"]
    B --> C["Determine policy and mandatory target list"]
    C --> D["Create/link IdP and app accounts"]
    D --> E["Set MFA/SSO and grant groups, roles, entitlements"]
    E --> F["Read back accounts and effective permissions at targets"]
    F --> G{"All mandatory conditions met?"}
    G -->|"No"| H["PARTIAL / BLOCKED, record errors and owner"]
    H --> I["Retry or fix data per approvals"]
    I --> F
    G -->|"Yes"| J["Record evidence, mark technical readiness"]
    J --> K{"User activation / business sign-off required?"}
    K -->|"Yes"| L["Track user activation / business sign-off"]
    K -->|"No"| M["Close Joiner per defined criteria"]
    L --> M
~~~

Some checks like MFA activation on first login may happen **after** technical readiness. In that case, states must clearly represent **milestones achieved** and **milestones pending**, never writing a misleading single `completed` flag.

### Recommended State Model

The names below are illustrative design examples to map onto existing workflows:

| State | Meaning | May Joiner Be Closed? |
|---|---|---|
| `PENDING_SOURCE` | Awaiting HR/sponsor confirmation or effective date | No |
| `IDENTITY_VERIFIED` | Verified, linked to right identity | No |
| `PROVISIONING` | Creating accounts, groups, and permissions | No |
| `PARTIAL` | Some targets succeeded, mandatory targets still unmet | No |
| `BLOCKED` | Verification, approval, or security control error | No |
| `TECHNICALLY_READY` | All mandatory technical conditions evidenced | Depends on business closure rules |
| `AWAITING_ACTIVATION` | User must finish required self-service steps | Those required steps are unmet |
| `COMPLETED` | All acceptance gates of the Joiner case confirmed | Yes |
| `CANCELLED` | Joiner no longer valid, e.g., hire cancelled | No; must clean up pre-staged accounts |

Systems may store states across **multiple dimensions** instead of forcing everything into one string—for instance `technicalReady = true`, `userActivated = false`, `businessAccepted = false`. What matters is defining **state transition conditions** and **evidence** for every milestone.

## 9. Technical Evidence and Audit Data to Retain

A single log line `Joiner completed` cannot trace how excess access appeared or an account went missing. Acceptance records should link **the Joiner case, data sources, policy decisions, every target system, and verification timestamps**.

Illustrative JSON structure (not a standard schema):

~~~json
{
  "joinerCaseId": "joiner-2026-1842",
  "identityId": "iam-id-482",
  "sourceReference": "employment-2026-38",
  "sourceVersion": 12,
  "policyVersion": "joiner-policy-v12",
  "technicalReadiness": "verified",
  "activation": "pending_user_action",
  "businessClosure": "pending",
  "targetChecks": [
    {
      "system": "enterprise-idp",
      "accountRef": "user-482",
      "required": true,
      "accountState": "ready",
      "authenticationPolicy": "assigned",
      "checkStatus": "passed"
    },
    {
      "system": "analytics-app",
      "accountRef": "analytics-482",
      "required": true,
      "expectedEntitlement": "atlas-report-reader",
      "effectiveEntitlement": "atlas-report-reader",
      "checkStatus": "passed"
    }
  ],
  "checkedAt": "2026-11-30T08:00:00+07:00",
  "result": "TECHNICALLY_READY"
}
~~~

This record **only proves technical readiness at the time of inspection**; the user still must activate and the business team must sign off if required by workflow. In real products, evidence may consist of event IDs, snapshot versions, permission query outputs, approval IDs, or separately stored audit records.

Data groups to include:

1. **Identifiers and source:** case ID, identity, worker/employment, sponsor, authoritative source, and version.
2. **Applied criteria:** policy and mandatory target list locked at processing time.
3. **Approvals and access:** groups, roles, entitlements, resource owners, scopes, and expirations.
4. **Per-target outcomes:** target account ID, operation status, readback state, and timestamps.
5. **Authentication security:** status of SSO/MFA policy enforcement—never log passwords, recovery codes, or tokens.
6. **Exceptions and handling:** errors, owners, retries, remediation deadlines, review outcomes.
7. **Closure trail:** who or what process confirmed completion, under which criteria, and when.

Access to these audit records must also be restricted; HR data and provisioning details can reveal org structures or sensitive resources.

## 10. Completion Check Pseudocode and Idempotency Principles

A verifier can run after every provisioning event and periodically on open cases. The pseudocode below emphasizes that **only verified mandatory conditions may close a case**:

~~~text
verifyJoiner(caseId):
    case = loadJoinerCase(caseId)
    source = loadCurrentAuthoritativeRecord(case.sourceReference)

    if source.isCancelled or source.isNoLongerEligible:
        markCancelled(caseId)
        reconcilePreparedAccountsForCancellation(caseId)
        return CANCELLED

    if not source.isApproved or not identityLinkIsVerified(case.identityId):
        return BLOCKED

    policy = loadPinnedPolicy(case.policyVersion)
    required = requiredChecksFor(case, policy)
    results = []

    for check in required:
        actual = readActualStateFromTarget(check.target, case.identityId)
        results.add(evaluate(check.expectedState, actual, source.effectiveTime))

    recordEvidence(caseId, source.version, policy.version, results)

    if any(result.hasSecurityViolation for result in results):
        alertOwnerAndRemediate(caseId, results)
        return BLOCKED

    if any(not result.passed for result in results):
        assignOutstandingItems(caseId, results)
        return PARTIAL

    markTechnicalReadinessVerified(caseId)

    if not requiredUserActionsComplete(caseId, policy):
        return AWAITING_ACTIVATION
    if not requiredBusinessAcceptanceComplete(caseId, policy):
        return TECHNICALLY_READY

    markCompletedWithAuditEvidence(caseId)
    return COMPLETED
~~~

This is **educational pseudocode**: production systems require access controls, timeouts, operation authorization, async handling, source versioning, concurrency locks, and readback validation.

Important properties:

- **Idempotency:** rerunning the case does not duplicate users, accounts, memberships, or permissions.
- **Event versioning:** late-arriving HR events never overwrite newer employment states.
- **Reconciliation:** target states must be read to catch submitted operations that failed to apply or drifted in scope.
- **Conditional monotonicity of evidence:** evidence passing earlier may become invalid after roles, assignments, or start dates change; affected conditions must be re-verified.
- **Owned error handling:** never turn a `failed` item into `skipped` if it remains mandatory.

## 11. Common Errors Preventing Joiner Completion

| Symptom | Possible Cause | Handling Approach |
|---|---|---|
| IdP account created yet user cannot enter app | Wrong SSO mapping, missing app account, MFA unenrolled | Check each auth and provisioning layer; verify at target |
| SCIM returns success yet account lacks right role | Broken group/role mapping or app keeps separate ACLs | Read effective permissions, fix mapping, handle local permissions |
| Two accounts for one person | Non-idempotent retry or wrong identity correlation | Halt new grants, verify subject, and merge per procedure |
| Newcomer holds overly broad admin rights | Assigned role via default group or wrong policy | Isolate/revoke excess access, review approval source |
| Account active before start date | Timezone or HR timestamp misinterpretation | Fix activation schedule, status, and control evidence |
| New employee lacks mandatory reporting access | Slow app sync or missing approval | Track `PARTIAL`, fix via owner, and re-verify |
| Contractor holds non-expiring account | Missing expiration date or sponsor | Define expiry, sponsor, and review mechanism |
| User logged in yet Joiner still marked failed | Inconsistent technical vs activation states | Separate acceptance gates; check exact milestone criteria |
| HR withdraws hire yet account persists | Scheduled job uncancelled; new event unprocessed | Cancel case, disable/revoke prepared accounts and permissions |

### Transient Technical Errors and Policy Errors Require Different Handling

A connector timeout can be safely retried if the operation is idempotent and still valid. Conversely, an unverified user, missing valid contract, unapproved sensitive permission, or detected identity mismatch is a **security condition failure**: it must wait for proper verification and decisions. Never bypass policy gates by repeating access-creation calls.

If a mandatory system experiences a prolonged outage, assign remediation and update onboarding contacts. An approved workaround process may be used, yet **never drop security requirements just to achieve a completion flag**.

## 12. Asynchronous Checks, Deadlines, and Changing Cases

Provisioning spans multiple systems with varying processing speeds. A Joiner case may receive results out of order and multiple times:

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM / Joiner workflow
    participant IdP as Identity Provider
    participant App as Target Application
    participant Owner as Manager / Resource Owner
    HR->>IAM: Confirm worker and start date
    IAM->>IAM: Verify identity and compute target access
    IAM->>Owner: Request approval if needed
    Owner-->>IAM: Approve permission scope
    IAM->>IdP: Create/link account, groups, policy
    IdP->>App: SCIM / API provisioning
    App-->>IAM: Operation outcome / account ID
    IAM->>App: Read back account and effective permissions
    App-->>IAM: Actual target state
    IAM->>IAM: Evaluate acceptance gates and store evidence
    IAM-->>Owner: Report readiness or open items
~~~

Cases to anticipate:

- **Start date postponed:** activation schedule, temporary access, and re-verification must use the latest authoritative HR record.
- **Hire cancelled:** pre-staged accounts, invitations, credentials, and entitlements must be revoked or disabled per policy.
- **Role change mid-onboarding:** recompute mandatory target list instead of using policies for the old role.
- **Slow app responses:** mark `PARTIAL` or `PENDING` with retries, deadlines, and owners—never pass simply because time elapsed.
- **Multiple employment relationships:** a new Joiner run must not break valid permissions of another relationship or improperly reuse accounts.
- **Pre-start login:** policy must decide whether entering an onboarding prep portal is permitted; if allowed, bound resources and duration.

Technical SLAs per system should reflect app criticality, business need, and risk. No single threshold fits every organization.

## 13. Special Privileges, Service Accounts, and Accountable Owners

**A new employee does not implicitly need an admin account or service account.** If the job requires special privileges, Joiner should spawn a separate approval and acceptance branch:

| Case | Additional Checks |
|---|---|
| Privileged account | Right subject, separate account when policy requires, strong auth, narrow scope, access logs |
| Sensitive data access | Resource owner approval, project/tenant scope, duration, and out-of-scope check |
| Service account overseen by newcomer | Verify workload **ownership**, never bind machine credentials into personal accounts |
| New workload identity | Accountable app/environment, least-privilege entitlements, key/credential lifecycle, and approver |
| Temporary support access | Requires duration, rationale, approval, and automatic revocation per policy |

If a newcomer is assigned to administer a running deployment bot, update the **accountable owner** relationship and needed personal permissions. Never clone service accounts just because a new employee started, or pass raw secrets over unapproved onboarding channels.

Later, when that person becomes a **Mover** or **Leaver**, ownership ties and personal permissions originating from Joiner must be reviewed, handed over, or revoked. Joiner case evidence must suffice to trace back which permissions came from default policies, approvals, or temporary work scopes.

## 14. Practical Scenario: Partially Completed Joiner

**Context:** Linh is a data analyst starting 01/12. HRIS confirmed info and IAM verified Linh's exact identity. Joiner policy requires IdP, MFA, reporting tool, and team document repo; cloud administrator rights are outside job need.

Reconciliation status on the morning of day one:

| Item | Status | Assessment |
|---|---|---|
| HR source and effective date | Verified pass | Valid basis for Joiner |
| Identity and IdP account | Created, accurately linked | Meets central account condition |
| MFA policy | Applied, awaiting Linh enrolling method | Activation step incomplete if required by policy |
| Reporting tool account | Account present, `data-analysts` group | Must read back specific dashboard permissions |
| Project Atlas Dashboard | Missing read permission | Mandatory permission unmet |
| Team document repo | Right view permission | Pass |
| `cloud-admin` role | Misassigned | Violates least privilege; must fix immediately |

**Assessment:** Cannot conclude Joiner is complete. Must revoke the misassigned `cloud-admin` role, grant the right Atlas dashboard permissions per policy/approval, re-check effective permissions, and address MFA state. Linh logging into another app successfully **does not legitimize** the misassigned admin privilege.

Remediation workflow:

1. Log the **permission discrepancy** at appropriate priority, revoke `cloud-admin`, and verify no other admin path remains.
2. Inspect the role or group mapping that caused the error to prevent recurrence on the next Joiner.
3. Verify approval for Atlas dashboard access, grant the missing permission, and read back actual state.
4. Track Linh completing the MFA step via an approved channel; never capture OTPs or tokens as evidence in the case file.
5. Update per-item status, storing handler, decision source, and verification timestamp.
6. Once mandatory gates pass, record `TECHNICALLY_READY` or `COMPLETED` per defined workflow criteria.

Fixing a mistake **does not erase discrepancy history**. Audit records must keep a full trail explaining when the admin right was misgranted, when it was revoked, and how it was verified.

## 15. Joiner Acceptance Checklist

Before closing a Joiner case, operators can use the checklist below. For inapplicable items, state the policy rationale clearly:

| Verification Condition | Target State |
|---|---|
| Authoritative HR/sponsor source, status, and effective date valid | **PASS** |
| Identity verified and linked to right human/workload, no wrong merges | **PASS** |
| Organization, job/assignment, manager/sponsor accurately identified | **PASS** |
| IdP account created/linked, active state matches right timing | **PASS** |
| Login policy, MFA, recovery configured; user-driven steps tracked | **PASS or PENDING per acceptance gate** |
| Mandatory app list locked from policy and role | **PASS** |
| Every mandatory app has an actual account linked to right identity | **PASS** |
| Mandatory entitlements have basis, scope, approvals, and suitable expiry | **PASS** |
| No overly broad roles/groups/permissions or out-of-scope access | **PASS** |
| Effective permissions read back and reconciled at target systems | **PASS** |
| Sensitive access, privileged/workload accounts (if applicable) have owners and controls | **PASS or NOT_APPLICABLE with rationale** |
| No remaining mandatory provisioning errors or unhandled security exceptions | **PASS** |
| Per-item audit trail and accountable owner present | **PASS** |
| User activation and business sign-off (if required) completed | **PASS to close business case** |

A `SKIPPED` value is valid only if **the item does not apply** per defined policy—never as a way to hide failures. If evidence is missing or a mandatory target is failing, keep the case incomplete and surface the owner alongside next steps.

## 16. Quality Metrics and Process Improvement

Verifying Joiner also supplies operational improvement metrics, not just single-case tracking:

- **On-time technical readiness rate:** Joiners meeting mandatory targets by the specified hour.
- **Time from HR confirmation to effective access:** measured at target systems, not merely when connectors accepted commands.
- **Joiners with excess access:** detects misassigned roles/groups or ACLs.
- **Rate of accounts unlinked to identities:** detects orphan, duplicate, or broken mappings.
- **Provisioning-success-but-reconciliation-failed rate:** pinpoints systems returning success yet enforcing inaccurately.
- **Cases awaiting activation/MFA:** separates technical errors from pending user steps.
- **Joiner change rate from HR date/role updates:** assesses input data quality and new-event rules.
- **Overdue mandatory items rate:** aids work assignment and pinpoints operational bottlenecks.

Metrics should be segmented by identity type and system criticality so overall "completion" rates do not hide incidents on sensitive apps. When measuring latency, keep separate **business effective milestone**, **IAM receipt time**, **technical action time**, and **target confirmation time**.

### Link to Mover and Leaver

The list of accounts and entitlements accepted at Joiner is the **access control baseline** across the lifecycle. When someone changes roles, IAM compares existing access against new access, revoking parts lacking grounds. When that person leaves, the system must locate all accounts, groups, ACLs, sessions, tokens, and access permissions granted during Joiner or added later.

Never assume a completed Joiner guarantees permissions remain accurate forever. Changes in HR, groups, apps, or direct grants need continuous review to curb **residual access**.

## 17. Self-Check Questions

**Question 1:** One system reports "SCIM user created: success," yet the newcomer still cannot view a required dashboard. Is Joiner complete?

**Answer:** No, if the dashboard is mandatory access. Verify the account, group/role mapping, effective permissions at the dashboard, and enforcement inside the app.

**Question 2:** A newcomer has not logged in for the first time because they have not received their device yet. Can "technical readiness = verified" be recorded?

**Answer:** Possibly, if all mandatory technical gates are evidenced and first login is tracked under a separate activation gate. If MFA or actual activation is mandatory for the gate being evaluated, reflect it as pending.

**Question 3:** An employee only needs project read access yet got added to an admin group. If all other apps work fine, can Joiner be closed?

**Answer:** No. That is out-of-scope privilege, requiring revocation, root-cause assessment, and re-verification.

**Question 4:** HRIS pushes back the start date after accounts were created. What must the Joiner state do?

**Answer:** Apply the latest authoritative source version, recalculate activation schedules and related access, block premature account usage, log the adjustment, and read back target states.

**Question 5:** Why retain Joiner verification outcomes when the IdP already lists groups?

**Answer:** Because IdP groups can differ from effective in-app permissions, and HR basis, approvals, durations, sync outcomes, and grant evidence are needed for Mover/Leaver governance and audits.

## 18. Summary

**Verifying Joiner completion** is the step proving a new identity entered IAM for the **right subject, right time, right accounts, right permission scope, and right security requirements**. A Joiner case reaches a completion milestone only when **all mandatory conditions for that milestone** are evidenced with a traceable trail; sending provisioning commands or creating an IdP account proves only part of the flow.

In the **Joiner–Mover–Leaver** model, HRIS or sponsor sources supply the basis, IAM governs the lifecycle and policy decisions, IdP/SSO handles authentication, SCIM/APIs assist account provisioning, and RBAC/ABAC plus target systems determine actual access. Separating **technical readiness**, **user activation**, and **business closure**, while reconciling both missing and excess access, enables organizations to onboard effectively and establish a foundation to reduce residual access in later phases.
