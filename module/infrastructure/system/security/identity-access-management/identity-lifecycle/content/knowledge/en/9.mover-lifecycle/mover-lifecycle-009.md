# Recording Change History in the Mover Lifecycle

## Learning Objectives

After this lesson, learners can:

- Explain why **recording change history** is an essential control in the Identity and Access Management (IAM) **Mover lifecycle**.
- Distinguish **business events**, **authorization decisions**, **execution requests**, **actual changes at target systems**, and **reconciliation evidence**; know what to log for each layer.
- Design change records that trace **who, what changed, from which value to which value, why, who approved, when it took effect, which system applied it, and what the outcome was**.
- Handle late HRIS events, duplicate changes, out-of-order delivery, partial revocations, manually granted rights, and post-error recovery scenarios.
- Connect change history with **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.
- Choose appropriate storage patterns, integrity protection, sensitive-data minimization, retention periods, and operational metrics.

## 1. Why Does Mover Need Change History?

**Mover** is the stage where a subject holding an organizational identity **changes roles, departments, projects, managers, employment types, legal entities, locations, or scopes of responsibility**. Many changes keep employment status **ACTIVE**, yet can render old permissions invalid while requiring new ones.

If a system keeps only **current state**—e.g., the employee is currently in Finance with `FinanceReader`—operators often cannot answer:

- Which department did the person previously belong to, and when did they switch to Finance?
- Was Support access requested for revocation? Has the CRM system applied it yet?
- Who requested, who approved, and which policy authorized `FinanceReader`?
- Do temporary permissions, directly assigned permissions, or active sessions/tokens persist after the change?
- If a request failed, which step must resume without double-granting or restoring old permissions?
- During an audit, what evidence proves **actual permissions** align with the new role?

**Recording change history** is the structured capture of identity and access mutations over time along with provenance, context, decisions, execution actions, and verification results.

Within **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, change history bridges **Joiner–Mover–Leaver (JML)**: Joiner establishes initial subjects and accounts; Mover logs added, modified, or removed permissions; Leaver uses that account/permission inventory and trail to revoke thoroughly and curb **residual access**.

**Core principle:** logging "sent revoke command" does not prove "actual permission was revoked." Useful history must distinguish **what was requested**, **what was executed**, and **what was verified**.

### 1.1. Short Example

On 20/11, employee An transfers from Support to Finance. IAM receives the department change from HRIS and grants `FinanceReader`, yet the API call removing `CRM-Support` fails. By 23/11, the system shows An holds both permissions.

If only the final record **department = Finance** is stored, the missed grant/revocation is hard to reconstruct. Storing a correlated sequence of events lets owners see **old access needing removal**, **the failed operation**, **retry attempts**, **evidence CRM still retained access**, and finally **when removal succeeded**.

## 2. History Layers That Must Be Distinguished

A Mover change typically spans multiple systems. History should track **distinct data layers**, avoiding collapsing everything into one "user updated" line.

| Layer | Example Change | Source or Recording Place | Audit Meaning |
| --- | --- | --- | --- |
| **HR / contract source** | Department: Support → Finance; manager A → B | HRIS, authoritative contractor source | Why role changed and when it takes effect |
| **Digital identity / relationships** | Updating identityId–employment link, current attributes | Identity registry / IGA | Which subject was impacted, which attributes changed |
| **Policy evaluation** | Support role dropped; FinanceReader approved | RBAC/ABAC, access governance | Under what conditions desired access was computed |
| **Approvals / exceptions** | Manager B approves sensitive report access | Workflow / approvals | Who is accountable, rationale, and expiration |
| **Technical execution** | SCIM PATCH, IdP group update, cloud role edit | IdP, SCIM/API, cloud IAM, apps | Which requests were sent; failed or completed |
| **Actual state** | CRM still retains Support; FinanceReader present | Target readback / reconciliation | Does drift from desired access remain |
| **Related sessions/credentials** | Old session still holds old claims; token needs termination | IdP, apps, session platform | How far permissions on live access paths changed |
| **Monitoring/incidents** | Overdue revocation alert, exception remediation ticket | Monitoring, SIEM, ticketing | Who remediated drift and when it finished |

**HR sources** are authoritative for roles and employment links; the **IdP** for credentials/accounts it manages; **target applications** for actual permissions and sessions they enforce. A single system's log must not serve as proxy evidence for every other system.

### 2.1. Three Different Questions

**Who/what changed?** Requires business records bound to stable identities, employment links, and source attributes.

**Which permissions should change?** Requires policy calculation outputs at Mover time, approvals, and **desired entitlements** state.

**Which permissions actually changed?** Requires application outcomes at IdP/apps, **observed entitlements** state, verification time, and exceptions.

Only by reconciling all three questions can an organization assess *privilege creep*—old permissions accumulating across role transitions.

## 3. Events to Record in the Mover Lifecycle

One job change can trigger more events than a single department field edit. The catalog below is an example to tailor per policy.

| Event | Example | What to Record |
| --- | --- | --- |
| **ROLE_OR_ORG_CHANGED** | Transfer from Support to Finance | Old/new values; source; effective time; version |
| **MANAGER_CHANGED** | Manager change | Old/new manager ID; affected approval permissions |
| **PROJECT_MEMBERSHIP_CHANGED** | Leaving Project A, joining B | Project, duration, existing access, and access to remove |
| **ACCESS_DECISION_EVALUATED** | RBAC/ABAC recalculates rights | Policy/version, input attributes, desired permission set |
| **ACCESS_REQUEST_APPROVED / DENIED** | Approving invoice access | Decision maker, scope, expiration, justification |
| **ENTITLEMENT_GRANT_REQUESTED** | Request adding FinanceReader | System, role, requestId, dispatch status |
| **ENTITLEMENT_REVOKE_REQUESTED** | Request removing CRM-Support | Specific permission, reason, target SLA |
| **TARGET_CHANGE_APPLIED / FAILED** | CRM update succeeded/failed | Result code, timestamp, safe error details |
| **RECONCILIATION_COMPLETED** | Reading back app permission list | Desired vs. observed, drift, remediation plan |
| **SESSION_OR_TOKEN_ACTION** | Terminating session holding old rights | Session/token type, system, outcome |
| **EXCEPTION_CREATED / CLOSED** | Cannot remove role due to API error | Owner, SLA deadline, compensating control, and closure |
| **ACCESS_REVIEW_RESULT** | Data owner certifies/revokes rights | Reviewer, decision, date, scope |

A **history unit** can be a small change (department edit) or a **Mover workflow** grouping multiple related changes. Correlation IDs are needed to link both levels while preserving individual operation outcomes.

## 4. Record Design: Before/After, Source, Reason, and Status

A sound change record is **accurate enough to interpret**, **minimal enough to protect privacy**, and **linked enough to investigate**.

### 4.1. Field Groups

| Field Group | Example | Utility |
| --- | --- | --- |
| **Identifiers** | eventId, moverWorkflowId, correlationId | Identifies events and operation chains |
| **Subject** | identityId, employmentRelationshipId, identityType | Prevents confusing people or employment links |
| **Source** | sourceSystem, sourceRecordId, sourceVersion | Identifies originating system, blocks stale events |
| **Actors** | initiatedBy, approvedBy, executedBy | Distinguishes human requests from automation |
| **Change scope** | objectType, objectId, field/entitlement | Identifies the exact affected resource |
| **Before/after values** | oldValue, newValue, before/after snapshot reference | Reconstructs the mutation |
| **Context** | reasonCode, businessJustification, ticketId | Explains why the change occurred |
| **Policy** | policyId, policyVersion, approvalId | Shows logic and approvals applied |
| **Timestamps** | occurredAt, effectiveAt, receivedAt, appliedAt, verifiedAt | Measures latency and supports point-in-time queries |
| **Outcome** | REQUESTED, APPLIED, FAILED, VERIFIED | Separates intent from actual execution |
| **Target system** | targetSystem, targetAccountId, targetEntitlementId | Reconciles per application |
| **Evidence** | resultCode, evidenceRef, verificationMethod | Traces status without storing secrets |

Field names and values in the table are **design suggestions**, not mandatory schemas of HRIS, SCIM, OIDC, or any specific IAM platform.

### 4.2. Example HR Event Triggering Mover

~~~json
{
  "eventId": "hr-event-2208",
  "eventType": "ROLE_OR_ORG_CHANGED",
  "sourceSystem": "HRIS",
  "sourceRecordId": "worker-1042",
  "sourceVersion": 27,
  "identityId": "person-1042",
  "employmentRelationshipId": "employment-8391",
  "oldAttributes": {
    "department": "Support",
    "managerIdentityId": "person-0420"
  },
  "newAttributes": {
    "department": "Finance",
    "managerIdentityId": "person-0023"
  },
  "effectiveAt": "2026-11-20T08:00:00+07:00",
  "publishedAt": "2026-11-19T16:45:00+07:00",
  "correlationId": "mover-20261120-8391"
}
~~~

**This is hypothetical data**, not a standard format. One source may emit **new-state snapshots**, while another emits **deltas**. The orchestrator must construct accurate before/after changes; never infer `oldValue` solely from a new record if source history is incomplete.

### 4.3. Example Revocation Execution Record

~~~json
{
  "changeId": "iam-change-4451",
  "correlationId": "mover-20261120-8391",
  "identityId": "person-1042",
  "targetSystem": "CRM",
  "targetAccountId": "crm-user-722",
  "action": "REVOKE_ENTITLEMENT",
  "entitlementId": "crm-support-reader",
  "expectedBefore": "PRESENT",
  "desiredAfter": "ABSENT",
  "approvalRef": "policy-mover-basic-v4",
  "requestedAt": "2026-11-20T08:00:05+07:00",
  "requestState": "ACCEPTED",
  "targetState": "FAILED",
  "resultCode": "TARGET_RATE_LIMIT",
  "attemptNumber": 1,
  "verifiedAt": null,
  "exceptionId": "iam-exc-2231"
}
~~~

The record shows **the request was accepted yet removal failed**. Never lump status into **COMPLETED** merely because an API call returned HTTP success or a queue accepted the message.

### 4.4. Linking Multiple Records via Correlation ID

One `correlationId` runs end-to-end: HRIS change → IAM decision → approval → SCIM/API request → target response → reconciliation → exception remediation. Inside each system, maintain **per-record/per-event IDs** to avoid merging retries together and allow step-by-step tracing.

If a user has **two Mover events close together**, do not share a single `correlationId` across every change all month. Separate the **workflow ID** of each change from the shared **identityId** of the subject.

## 5. Bitemporal Time and History: Business vs. System

In IAM, asking "On what date did An have this permission?" has at least two meanings:

1. **Business-wise:** on what date **should** the permission have existed or been revoked?
2. **System reality:** on what date did the permission **actually** activate or lose effect?

The two timestamps can diverge due to slow sync, missing approvals, API failures, or lingering sessions. History should therefore manage **valid time** and **transaction/observation time** per analytical needs.

| Milestone | Question | Example |
| --- | --- | --- |
| **eventOccurredAt** | When was the source event created? | HRIS recorded change on 19/11 |
| **effectiveAt** | From when should the role/access change? | Mover effective 08:00 on 20/11 |
| **publishedAt** | When did the source send the event? | 19/11, 16:45 |
| **receivedAt** | When did IAM receive the event? | 19/11, 16:46 |
| **decisionAt** | When did policy evaluate and decide? | 20/11, 07:59 |
| **requestedAt** | When was the update command dispatched? | 20/11, 08:00 |
| **appliedAt** | When did the target system execute? | 20/11, 08:07 |
| **verifiedAt** | When did reconciliation confirm? | 20/11, 08:08 |
| **sessionEndedAt** | When did related sessions/tokens lose access capability? | Per target system mechanism |

Values in the table are illustrative. Real systems must standardize timezones, synchronize clocks, and define what counts as **executed**. For high-risk privileges, the gap from `effectiveAt` to `appliedAt`/`verifiedAt` is a crucial signal of **residual access**.

### 5.1. Retroactive Changes and Late Information

Suppose on 23/11 HRIS corrects data effective 20/11. If IAM only records "updated 23/11," history hides that access ought to have been revoked on 20/11. Conversely, never falsify execution timestamps from 23/11 to 20/11 to make revocation appear timely.

Store **both business effective milestones and when the system learned and applied them**. If a source amends an old field, append a correction record referencing the original record and reason; never silently erase what happened.

### 5.2. Example Revocation Latency Calculation

~~~text
08:00  Mover effective: department Support -> Finance
08:01  IAM sends revoke request for "crm-support-reader"
08:01  API returns RATE_LIMIT error
08:06  Retry succeeds
08:07  Application confirms role removed
08:08  IAM reads back observed role = ABSENT

Window not meeting desired state:
  effectiveAt -> verifiedAt = 8 minutes

If old session still exercises access until 08:12:
  actual accessibility must additionally be evaluated at session/token layer
~~~

Do not assume the user **definitely used the permission** during those 8 minutes; this is **the window where access could still exist**, requiring cross-checks against access logs if an alert or investigation arises.

## 6. Storing Before/After States and Effective Permission History

### 6.1. Deltas, Snapshots, and Event Logs

Three data-storage approaches complement one another:

| Storage Approach | Strengths | Limitations / Supplements Needed |
| --- | --- | --- |
| **Delta (oldValue → newValue)** | Easy to see which field/role changed; compact for small edits | Hard to reconstruct full state if events are missing or baseline snapshot lacks |
| **Snapshot at key milestones** | Easy to inspect full attributes/permissions at one point in time | Can consume storage; two snapshots do not fully explain who decided |
| **Append-only event/audit log** | Preserves ordering, source, decisions, and operation states | Requires schemas, consistency, integrity controls, and current-state reconciliation |

**Recommended combination:** store structured events/actions; save desired/actual permission snapshots at key milestones or snapshot references; provide mechanisms to reconstruct history during audits.

Do not label a system "event sourced" merely because it has an audit log. **Event sourcing** is an architectural pattern where events are the source of truth for reconstructing app state; many IAM systems simply need **change history/audit trails** plus reconciled current state.

### 6.2. Desired Access vs. Actual Access

A Mover record should facilitate comparing:

~~~text
Identity: person-1042
Before (approved):
  department = Support
  desired = {crm-support-reader, vpn-basic}

After (approved):
  department = Finance
  desired = {finance-report-reader, vpn-basic}

Observed at 08:02:
  {crm-support-reader, finance-report-reader, vpn-basic}

Drift delta:
  EXTRA   = {crm-support-reader}
  MISSING = {}

Observed at 08:08:
  {finance-report-reader, vpn-basic}
  -> Old permission removal verified
~~~

**Actual permission sets** may not match a simple group list: account for inherited roles, ACLs, direct grants, ABAC policies, sessions, tokens, and other accounts of the same subject. Logging only IdP group edits without checking in-app permissions leaves part of the risk invisible in history.

### 6.3. Assigned Entitlements vs. Effective Permissions

**Assigned entitlement** is a permission/role assigned directly or indirectly. **Effective permission** is what the system actually enforces after evaluating inheritance, conditions, deny policies, or context.

For instance, `FinanceReader` is assigned yet an ABAC policy restricts data by `organizationUnit`. Mover history should record:

- Roles granted or removed.
- Attributes used in policies (`department`, `organizationUnit`, `workerType`, ...).
- Policy version and application timestamp, especially if policies change concurrently.
- Effective access test results on relevant risky resources where feasible.

An account **holding a role** yet **denied access** by ABAC conditions differs from an account **no longer holding the role**. Never conflate those two states in reports.

## 7. Recording Approvals, Business Rationale, and Separation of Duties

Mover frequently introduces new rights, especially when moving to finance, production operations, or system administration. Change history must indicate whether **access stems from automated policy** or **an approved exception**.

Common fields:

- **requester/initiator:** who or which system requested.
- **approver:** authorized person or role who approved.
- **requestReason/businessJustification:** task requiring the permission.
- **approvalPolicyId/version:** policy applied.
- **effectiveFrom/effectiveUntil:** validity timeframe.
- **segregationOfDutiesResult:** permission conflict check result.
- **compensatingControl:** mitigating control when an exception is approved.
- **approvalRecordedAt:** decision timestamp, separate from effective date.

**SoD (Segregation of Duties)** requires checking permission combinations. For example, holding both vendor creation and payment approval is a conflict in many environments. In Mover, record evaluation results **before and after** the change; an individual role may be fine on its own yet invalid in combination.

### 7.1. Risk of Approval After Access Was Provisioned

If IAM grants a special permission at 08:00 yet receives approval only at 09:00, never rewrite history as though approval existed beforehand. Log **provisioned first, approved later**, justification, scope, accountable person, and policy remediation steps. Complete history distinguishes a **valid exception** from a bypassed control step.

## 8. Integrating IdP, SSO, SCIM, RBAC/ABAC, and Target Systems

One Mover transition can span many components, yet **each component carries distinct meaning and responsibility**.

### 8.1. HRIS → Identity Registry / IGA

HRIS or contract sources send job changes with identity IDs and effective times. Identity registry/IGA correlates the subject, stores attribute versions, recalculates valid permissions, and starts workflows.

**Record:** source, version, old/new attributes, `identityId`, `employmentRelationshipId`, before/after workflow states, and policies applied.

### 8.2. IdP and SSO

The IdP updates groups, attributes, and authentication policies; SSO via OIDC/SAML passes allowed claims to apps. In Mover:

- Claims in older tokens may continue reflecting old departments/roles until tokens expire or sessions re-evaluate.
- Locking or changing groups at the IdP **does not guarantee** every app drops live sessions.
- Federation and group claim mapping edits also require auditing because a wrong mapping can over-privilege many users.

**Record:** `accountId`, altered group/claim mappings, timestamps when tokens/sessions were evaluated/revoked per policy; avoid logging secret token values.

### 8.3. SCIM/API Provisioning

SCIM standardizes managing user/group resources for supporting systems. It helps adjust groups or account status in apps, yet does not automatically support all custom roles, ACLs, sessions, or separate credentials.

**Record:** update commands, idempotency/request IDs, target accounts, proposed additions/removals, API responses, retry counts, errors, and post-reconciliation observed state.

### 8.4. RBAC and ABAC

**RBAC** depends on assigned roles. **ABAC** also depends on live attributes of the subject, resource, action, and context. A Mover event can alter permissions even if the role stays constant when `department`, `region`, or `project` changes.

Illustrative pseudocode example:

~~~text
ALLOW report.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.approvedRole == FinanceReader
    AND subject.department == resource.department
    AND resource.sensitivity <= subject.clearance
ELSE DENY
~~~

This is **pseudocode**, not a standard policy engine. To interpret a historical decision, you need **the exact policy version and attributes used at evaluation time**, rather than applying today's policy to old data and guessing history.

### 8.5. Why Not Log Just One Line: "Moved Successfully"?

~~~mermaid
flowchart TD
  A["HRIS: department Support -> Finance"] --> B["IGA: determine desired access"]
  B --> C["Approve and check SoD"]
  C --> D["IdP: update attributes, groups"]
  C --> E["SCIM/API: revoke old access, grant new access"]
  D --> F["SSO / session: evaluate old conditions"]
  E --> G["Applications / Cloud: actual state"]
  F --> H["Reconciliation"]
  G --> H
  H --> I{"Desired == Observed?"}
  I -->|"No"| J["Exception + retry / owned remediation"]
  J --> H
  I -->|"Yes"| K["Store verifiedAt, evidence, close workflow"]
~~~

Each node requires its own state and evidence. One API returning success does not prove the remaining nodes finished.

## 9. Change History Must Be Resilient Against Errors and Duplicate Events

### 9.1. Idempotency and Event Ordering

HRIS, message brokers, and SCIM/APIs can replay events, drop connections, or reorder delivery. Orchestrators should store:

- **`eventId`/`sourceRecordVersion`:** detect stale/duplicate events.
- **`workflowId`/`correlationId`:** link all operations in a single Mover run.
- **`changeId`/`idempotencyKey`:** avoid duplicate roles or records on retry.
- **`attemptNumber`/`resultCode`:** track each attempt without overwriting earlier errors.
- **`sourceCurrentVersion`:** check latest business state before applying.
- **`desiredAccessVersion`:** prevent late tasks from restoring removed permissions.

An old Mover event arriving after Leaver can **re-create permissions for a departed employee** if the system mechanically executes "add group" commands. Version history and current-source checks act as crucial safeguards.

### 9.2. Recording Failed Attempts Too

Example:

~~~text
changeId=iam-4451, action=REVOKE, target=CRM
  attempt 1 | 08:01 | FAILED  | RATE_LIMIT
  attempt 2 | 08:05 | ACCEPTED
  verify    | 08:08 | VERIFIED | role absent

Conclusion:
  - The workflow experienced a transient execution failure.
  - Old access persisted for an interval past effectiveAt.
  - Revocation was ultimately verified at 08:08.
~~~

Storing only the final state **VERIFIED** loses latency and root-cause data. Storing only **FAILED** loses proof that remediation succeeded.

### 9.3. A Single Change Spans Multiple Systems

No single database transaction covers all SaaS apps, IdPs, VPNs, and cloud IAM. Mover typically uses **multi-step orchestration** supporting **partial success** and compensating handling.

Example:

| System | Request | Status | Next Step |
| --- | --- | --- | --- |
| IdP | Remove Support group | VERIFIED | Close step |
| ERP | Grant FinanceReader | VERIFIED | Close step |
| CRM | Remove SupportReader | FAILED | Retry / owned intervention |
| VPN | Keep BasicVPN | NO_CHANGE | Record policy requires no change |
| Session | Terminate old sessions per policy | PENDING | Execute and verify separately |

The overall workflow should become **COMPLETED** only when mandatory steps are verified, or exceptions are resolved per organizationally defined criteria. Not changing VPN is also a **decision** that may need traceability during audits.

## 10. Preventing History Tampering to Hide Errors or Mislead Investigations

### 10.1. Append-Only and Correction Records

For audit data, a helpful principle is **never silently editing or deleting recorded events**. If an error is discovered, create a **correction event** referencing the old event:

~~~json
{
  "eventId": "audit-correction-5502",
  "eventType": "CORRECTION",
  "correctsEventId": "hr-event-2208",
  "correctionReason": "Wrong effective date confirmed by HR",
  "oldEffectiveAt": "2026-11-20T08:00:00+07:00",
  "newEffectiveAt": "2026-11-21T08:00:00+07:00",
  "recordedAt": "2026-11-23T10:00:00+07:00",
  "authorizedBy": "hr-approver-18"
}
~~~

This correction record is **example data**. Organizational handling may vary, yet must preserve a trace of **what was known at what time** and **when more accurate info arrived**.

### 10.2. Integrity and Access Control

Application-level "append-only" does not make logs immutable if system administrators can edit/delete underlying storage. Practical controls include:

- Separating permissions for **writing logs**, **reading logs**, **administering storage**, and **policy-based deletion**.
- Shipping logs centrally via least-privilege, protected channels.
- Protecting integrity via digital signatures/chained hashes or storage immutability features where suitable.
- Backing up, detecting anomalous deletions/edits, and monitoring configurations.
- Synchronizing clocks and storing source states to avoid ordering confusion.
- Testing data restoration and audit queryability.

Hash chains or signatures **help detect tampering** if keys and trust anchors are protected; they do not guarantee input data is **accurate**. If a system emits the wrong department value, the log stays tamper-evident while holding incorrect business facts.

### 10.3. Privacy and Minimizing Sensitive Data

Mover history can contain HR details like org unit, manager, location, contract changes, and occasionally private reasons. Avoid logging **passwords, API tokens, private keys, MFA recovery codes, identity document scans**, or personal details unnecessary for auditing.

Store **reason codes and references** to controlled records instead of copying sensitive content into every audit event. Set retention periods per security, legal, and corporate policies; limit who may query history. Proving valid access does not require exposing full HR personnel files to everyone.

## 11. Recovery, Reversal, and Drift Handling

A Mover change can go wrong due to HRIS entering the wrong department, bad role mappings, or misapplied target updates. **Rollback** requires careful design: restoring the entire "old permission set" intact may re-open overly broad rights or violate new policies.

### 11.1. Distinguishing Three Actions

- **Correction:** fixing bad source data or policy while retaining what already occurred in history.
- **Compensating action:** executing a targeted action to mitigate effects of an already-applied step, e.g., removing a mis-granted role.
- **Rollback:** returning a system to an earlier state when safe and business-justified; must account for intervening changes.

For example, an employee moves Support → Finance, then HRIS corrects Finance to Legal. Do not "roll back Finance to Support" from an old snapshot; **new desired access** may need to be Legal. Recalculate access from the latest authoritative state and log all compensating actions.

### 11.2. An Illustrative Orchestration Rule

~~~text
onMoverEvent(event):
    verifyTrustedSourceAndIdentityLink(event)

    current = readCurrentAuthoritativeState(event.relationshipId)
    if isDuplicate(event.eventId):
        return existingWorkflowStatus
    if isStale(event.sourceVersion, current.version):
        appendAudit("IGNORED_STALE_EVENT", event.eventId)
        return NO_ACCESS_CHANGE

    desired = evaluateCurrentPolicies(current)
    observed = readActualEntitlements(event.identityId)

    appendAudit("DESIRED_ACCESS_COMPUTED", desired.policyVersion)
    plan = diff(observed, desired)

    for each change in plan:
        appendAudit("CHANGE_REQUESTED", change)
        result = applyIdempotently(change)
        appendAudit("CHANGE_RESULT", result)

    verified = reconcileTargets(event.identityId, desired)
    appendAudit("RECONCILIATION_RESULT", verified)

    if not verified.allMandatoryTargetsMatch:
        createOwnedExceptionWithDeadline(verified.gaps)
        return PARTIAL
    return COMPLETED
~~~

This snippet is **pseudocode**, not built-in functions in SCIM, HRIS, or any specific library. Real implementations must handle workflow concurrency, transaction boundaries, timeouts, retries, personal data protection, and safe fallback policies when sources are unavailable.

### 11.3. Investigating a Residual Permission

Suppose on 23/11 it is discovered an account still holds `CRM-Support` after a 20/11 Mover:

1. Use `identityId` and account links to pinpoint the exact person/account.
2. Read HRIS history: which department, when did Mover take effect?
3. Read IAM decisions: which permissions **should have been revoked**?
4. Read request history: was the command sent, did it fail or succeed?
5. Read CRM state and effective access; check direct roles or nested groups.
6. Check sessions/tokens potentially usable during the drift window per platform capabilities.
7. Revoke invalid permissions, re-verify, inspect access logs if required, and update root cause.

Complete history illuminates **where the workflow broke** and prioritizes fixing root causes rather than patching one role and ignoring sync bugs.

## 12. Service Accounts and Non-Human Identities on Ownership Change

A transitioning person may be the **owner** of a service account, workload identity, bot, or CI/CD pipeline. Non-human identities do not transfer departments like employees, yet **their ownership relationships and administrative permissions** can change.

Record history for these events:

| Change | Risk | Required Evidence |
| --- | --- | --- |
| Owner A → Owner B | Lacks accountability if handover is incomplete | Old/new owner, handover acceptance, `effectiveAt` |
| Changing workload ops team | Old admin/secret rights remain with departing staff | Removal of old rights, grant of new rights, verification |
| Credential rotation | Old tokens/keys may remain usable | Credential reference, rotation/revocation time, verification state |
| Environment/purpose change | Service account scope no longer fits | Old/new purpose/environment, before/after rights, policy |
| Retirement | Workload decommissioned yet principal remains active | Deactivation workflow, dependency handling, revocation evidence |

**Never record actual secrets in history.** Store credential identifiers or protected references alongside lifecycle status. Do not rashly delete production workloads solely because the former owner switched jobs; perform accountable handover, reduce the former owner's access, and check dependencies.

## 13. Comprehensive Example: Multi-System Mover

Suppose employee **Ha** transfers from Infrastructure Operations to Finance Analytics on **20/11/2026 at 08:00**. Prior to transferring, Ha could view production logs and administer an internal repository; the new role requires reading financial reports.

### 13.1. Event Timeline

| Milestone | Action | Record to Retain |
| --- | --- | --- |
| 19/11, 17:00 | HRIS confirms change effective 20/11 | Source event, version, before/after, `effectiveAt` |
| 19/11, 17:01 | IGA determines permissions to revoke/grant | Policy version, desired access, SoD |
| 19/11, 17:05 | Finance data owner approves new access | `approvalId`, approver, scope |
| 20/11, 08:00 | IdP updates groups | `requestId`, status, timestamp |
| 20/11, 08:01 | Cloud IAM removes production log access | Target role, API result |
| 20/11, 08:02 | Git API fails to remove maintainer role | Failure code, retry, exception owner |
| 20/11, 08:03 | Finance app grants FinanceReader | `accountId`, entitlement, result |
| 20/11, 08:10 | Retry removing Git maintainer succeeds | Attempt history, observed permission |
| 20/11, 08:11 | Reconciliation confirms no old rights remain | Desired/observed, `verifiedAt` |

**Mistake to avoid:** logging "Mover completed 08:03" while Git maintainer remained active until 08:10. Overall workflow state should stay **PARTIAL** until mandatory permissions are verified.

### 13.2. Evidence of Actual Access

IAM teams must factor in permissions granted by groups, direct roles, and policies. A reconciliation table might look like:

| Resource | Old Access | Desired Access | Access at 08:03 | Access at 08:11 |
| --- | --- | --- | --- | --- |
| Production logs | Read | None | None | None |
| Git repository | Maintainer | None | Maintainer | None |
| Finance reports | None | FinanceReader | FinanceReader | FinanceReader |
| Basic VPN | Basic | Basic | Basic | Basic |

Beyond removing Git permissions, assess whether active sessions or personal tokens still allow admin actions per platform constraints. **Removing a role does not guarantee issued tokens are invalidated instantly**, so if policy demands immediate termination, actions on sessions/tokens must carry their own history.

### 13.3. One Month Later

If audit asks "Could Ha exercise maintainer actions at 08:05 on 20/11?", the system must look up **actual state records and session/token validity limits**, rather than inspecting only roles held today. It may be necessary to state clearly that **observed telemetry cannot conclusively prove** all session/token states at that instant. Never turn a "request success" log into proof of zero access.

## 14. Storage Models and Querying History

Change data can live in an audit store or structured tables linked to current state. No single storage architecture is mandatory; what matters is **reconstructing behavior, state, and evidence**.

### 14.1. Illustrative Data Structures

~~~text
identity_change_event
  event_id
  correlation_id
  identity_id
  employment_relationship_id
  source_system, source_record_id, source_version
  event_type, old_value_ref, new_value_ref
  effective_at, received_at, recorded_at

access_change_decision
  decision_id, correlation_id, identity_id
  target_system, account_id, entitlement_id
  old_desired_state, new_desired_state
  policy_id, policy_version, approval_id

access_change_execution
  execution_id, decision_id, attempt_number
  requested_at, applied_at, result_state, result_code
  target_request_id

access_change_verification
  verification_id, decision_id
  observed_state, verified_at, evidence_ref
  exception_id
~~~

These tables are **illustrative logical schemas**, not runnable SQL DDL. High-volume data can use events and document references while preserving queryability by **`identityId` + time**, **`correlationId`**, **target system**, **entitlement**, **approver**, and **failure status**.

### 14.2. Example Query for Unverified Revocations

~~~sql
SELECT
    d.identity_id,
    d.target_system,
    d.entitlement_id,
    d.decision_id,
    d.effective_at
FROM access_change_decision AS d
LEFT JOIN access_change_verification AS v
  ON v.decision_id = d.decision_id
WHERE d.new_desired_state = 'ABSENT'
  AND d.effective_at <= CURRENT_TIMESTAMP
  AND (v.verification_id IS NULL OR v.observed_state <> 'ABSENT');
~~~

**Note:** this query uses **hypothetical tables** and simplifies selecting the latest verification record. A production system must handle **multiple verification attempts**, valid exceptions, permissions re-granted by newer events, and changing identity–account relationships. Otherwise, results can raise false positives or miss truly lingering permissions.

### 14.3. Reading History As-Of a Point in Time

When building investigation views, users need to pick both **business time** and **system knowledge time**. For example:

- "Per HR records effective at 08:00, which permissions **should** Ha have retained?"
- "Per Git readback at 08:05, which permissions **was** Ha assigned?"
- "Today we learned a change was amended retroactively; how does that change interpreting data at 08:05?"

Answering these approaches **bitemporal history**. Not every enterprise must build a full bitemporal database, yet timestamps must be stored so **effective time** is never conflated with **recorded time**.

## 15. Operational Metrics Based on Change History

| Metric | Calculation / Interpretation | Why Useful |
| --- | --- | --- |
| **Mover completion time** | From `effectiveAt` to `verifiedAt` of mandatory steps | Measures role transition completion duration |
| **Revoke latency** | From when access ceases needed until target confirms loss | Measures potential residual exposure window |
| **Residual entitlement count** | Actual permissions outside desired access post-Mover | Detects privilege creep |
| **Partial/failed Mover rate** | Workflows missing at least one required verification ÷ total workflows | Tracks integration failures |
| **Unapproved change count** | Grants/edits lacking policy basis or proper approval | Detects out-of-band provisioning |
| **Stale-event rejection rate** | Duplicate/stale source events skipped ÷ total events | Monitors event feed quality |
| **Overdue exceptions** | Revocation exceptions open past policy deadline | Identifies lingering risk debt |
| **Account-to-identity coverage** | Percentage of accounts linked to valid identities/owners | Supports offboarding and investigations |
| **Audit completeness** | Percentage of changes having source, approval, outcome, `verifiedAt` | Measures evidence quality |
| **Service owner transfer completion** | Percentage of service account owner transfers fully logged/reconciled | Reduces unowned non-human identities |

Never rely on a single "API success rate" number to evaluate Mover. APIs can succeed while app permissions stay active due to caching or bad mappings. **Denominators, system scope, and measurement points must be clearly defined** for meaningful comparisons.

## 16. Checklist for Implementing Mover Change History

| Verification Question | Expected Evidence |
| --- | --- |
| Does history link to the exact subject? | Stable `identityId`, `relationshipId`, account links |
| Are before/after attributes and HRIS source saved? | Old/new values, source version, `effectiveAt` |
| Are access decisions separated from technical commands? | `decisionId`, policy version, execution result |
| Are approvals and business rationale saved? | Approver, `approvalId`, ticket, expiry |
| Is SoD checked when new roles combine with old ones? | Permission combination check result |
| Is old-permission revocation logged, not only new grants? | Revoke request, target observed state |
| Are requested/applied/verified distinguished? | Per-system states and timestamps |
| Are sessions/tokens tracked independently from groups? | In-scope session action/verification |
| Do retries log failures and guard against duplicates? | `eventId`, idempotency key, attempt log |
| Can stale events re-open access after Leaver? | Version/current-state guard, ignored-event audit |
| Are manual grants outside the IdP governed? | Target reconciliation and exception owners |
| Are correction events stored without deleting original history? | Correction reference, actor, `recordedAt` |
| Are audit logs protected against unauthorized edits/deletions? | Access controls, protected storage, integrity monitoring |
| Is storing secrets or excessive HR data avoided? | Data minimization and retention policy |
| Are service account owner transfers recorded? | Old/new owner, credential rotation/revocation, verification |
| Can permissions at a past point in time be reconstructed? | Snapshots/deltas, events, observed evidence, timestamps |
| Can latency and residual access be measured? | `effectiveAt`, `appliedAt`, `verifiedAt`, and KPIs |

## 17. Self-Assessment Questions

1. Why is an HRIS record **department = Finance** insufficient to prove Support permissions were revoked?
2. Distinguish **business event**, **access decision**, **execution result**, and **reconciliation evidence** using a role-change example.
3. Which timestamps must be logged to detect permissions lingering past `effectiveAt`?
4. A SCIM API reports success yet the application still permits actions using an old token. What should history reflect?
5. Why does storing "which roles each person has today" differ from storing historical permissions held at a past time?
6. An old Mover event arrives late after a user has Leaver'd. How do you block re-granting access while retaining complete audit?
7. When HRIS retroactively updates a department transfer date, why should `appliedAt` not be altered to match `effectiveAt`?
8. When an employee switches departments, a service account they manage continues running. Which ownership and credential changes must be logged?
9. Why do state snapshots and change deltas typically need to complement each other?
10. When permission transitions partially fail, when can a workflow be concluded COMPLETED? What is the minimum evidence?

## 18. Key Takeaways

In the **Mover lifecycle**, recording change history maintains an **end-to-end chain of evidence** from **HR sources and role change events** to **grant/revoke decisions**, **approvals**, **execution across IdP/SSO/SCIM, apps, and infrastructure**, and **actual state reconciliation**.

Valuable history must show **before/after**, **source**, **accountable actors**, **rationale**, **effective time**, **execution time**, **verification time**, **errors, and remediation**. Combining integrity-protected logs, permission snapshots/deltas, RBAC/ABAC policies, service account governance, and auditing helps organizations spot **privilege creep**, curb **residual access**, investigate incidents, and ensure transitioning personnel retain only permissions that genuinely remain appropriate.
