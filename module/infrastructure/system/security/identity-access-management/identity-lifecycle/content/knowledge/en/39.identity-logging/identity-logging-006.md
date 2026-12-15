# Access change log: access modification logs in IAM Identity Lifecycle

> **Chapter: Identity logging.** An **access change log** is a structured set of records answering **who or which component requested, approved, executed, detected, and verified which change to which subject's access, on which resource, at what time, under which policy and authority**. In IAM, this log is especially critical for the **Joiner–Mover–Leaver (JML)** lifecycle: creating identities/granting access at the right time, shifting permissions on role changes, revoking upon departure, and detecting residual access. This lesson connects HR/IGA, IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM/PIM, service/workload identities, auditing, and evidence integrity.

**Lesson scope:** Focuses on **access modifications and their convergence evidence**. Do not equate access change logs with access/activity logs recording every resource read, or authentication logs recording every sign-in. Those log types can be **linked** for investigation, yet answer different questions.

## Learning objectives

After this lesson, you can:

1. Explain an **access change log** and distinguish it from **authentication logs, authorization decision logs, resource activity logs, and audit events**.
2. Model access changes across **requested → approved/denied → provisioned/failed → observed → effective-verified**, never treating an approval as executed access.
3. Identify **actor, beneficiary/subject, approver, resource, entitlement, scope, before/after, reason, authority, source version, and correlation ID** to reconstruct a change.
4. Design an **event taxonomy/schema** for Joiner, Mover, Leaver, direct grants, Group/role changes, policy changes, service principals, PAM, SoD exceptions, and emergency access.
5. Apply **idempotency, ordering, correlation, durable outboxes/queues, readback, reconciliation, and tamper-evident storage** for asynchronous multi-source systems.
6. Protect privacy and log security: **never log tokens/passwords/private keys**, enforce integrity, access control, retention, and controlled evidence export.
7. Detect **stale grants, drift, unauthorized changes, privilege escalation, orphan owners, SoD violations, and residual access** from logs and actual states.
8. Build pseudocode, test matrices, investigative queries, metrics, and practical exercises for real-world systems.

## 1. Opening scenario: revocation approved yet access remains

On Dec 01, Lan transfers from Finance to Support. The IAM workflow records that the manager approved revoking **FinanceExporter**. However, the connector times out, the Finance app still holds a direct grant for `report.export`, and a previously issued token can still be accepted by the API.

If reports show only:

~~~text
2026-12-01 09:00  Manager approved revoke FinanceExporter
Status: COMPLETED
~~~

the organization **lacks sufficient evidence** to conclude Lan lost access. A trustworthy access change log must capture **the sequence of events with per-system outcomes**:

~~~text
09:00  MOVER_RECORDED             HR position Finance -> Support
09:01  ACCESS_REVOKE_REQUESTED    entitlement FinanceExporter
09:02  ACCESS_REVOKE_APPROVED     reviewer identity valid
09:03  PROVISIONING_ATTEMPTED    connector FinanceApp, operation revoke
09:04  PROVISIONING_FAILED       timeout, actual result unknown
09:05  TARGET_READBACK           direct grant report.export still present
09:06  REMEDIATION_PENDING       owner FinanceApp, deadline, incident ref
09:10  PROVISIONING_RETRIED      idempotent request
09:11  TARGET_READBACK           direct grant removed
09:12  EFFECTIVE_ACCESS_CHECK    report.export denied for tested path
09:12  ACCESS_REVOKE_VERIFIED    verified scope, token caveats recorded
~~~

**Not every product uses these exact event names.** They are an illustrative taxonomy. The core point is separating **decisions**, **dispatched operations**, **observed target state**, and **still-usable effective access**.

## 2. Distinguishing identity/security log types

| Log type | Primary question | Example | Does not by itself prove |
| --- | --- | --- | --- |
| **Access change log** | Which access was granted, modified, or revoked; who decided and what happened? | Group membership removed; admin role granted. | Which actions the user performed. |
| **Authentication log** | Who authenticated/signed in, when, and by what method? | OIDC login success, MFA challenge denied. | Which business permissions were granted or removed. |
| **Authorization decision log** | Was a request/action Permitted or Denied per policy? | API denied `report.export` after Mover. | Which workflow changed the grant configuration. |
| **Access/activity log** | What actual actions occurred on resources? | Downloaded report, changed config, called API. | Whether prior provisioning was validly approved. |
| **Provisioning/connector log** | How did account/Group/role updates to the target execute? | SCIM PATCH returned 204, followed by GET readback. | All sessions/tokens were terminated. |
| **Configuration/policy change log** | Who edited RBAC/ABAC/PBAC, trust, or role definitions? | Admin altered policy allowing export. | Every direct beneficiary was enumerated. |
| **Access review log** | What access did reviewers keep/reduce/revoke within scope? | Resource owner chose Revoke. | Target succeeded in revoking it. |

### One action may require multiple logs simultaneously

When an admin grants **PaymentReleaser** to Minh, we may need:

- **Access change event:** new grant, admin actor, Minh as beneficiary, scope tenant B.
- **Approval event:** which request and who held approval authority.
- **PAM event:** when the admin's JIT role activated, under which incident.
- **Authentication event:** which MFA/step-up the admin used to sign in.
- **Authorization event:** under which policy the role-granting API Permitted the call.
- **Target readback:** which role or Group was actually added in which app.

**Do not collapse everything into one "user accessed system" line.** Investigations need correlation IDs, clear actor/subject references, and timestamps for reconstruction.

## 3. Objects of an access change: entitlement, principal, and scope

An access change must specify the exact **entitlement**:

| Component | Example | Why it matters |
| --- | --- | --- |
| **Subject/beneficiary** | `IAM:ID-MINH-88` | Who gains or loses access; differs from actor. |
| **Principal/account** | `FinanceApp:tenant-b:user-901` | Local target ID; do not equate email with `personId`. |
| **Entitlement** | `role:ReportExporter`, `permission:report.export` | Identifies the exact access needing change. |
| **Resource** | `FinanceReports-Prod` | Requires resource ID, not just display name. |
| **Tenant/scope** | `tenant-b`, `legalEntity LE-B`, `project P-17` | Identical role names may mean different things across scopes. |
| **Access path** | Direct ACL, nested Group, inherited role, policy grant | Identifies which path is changing. |
| **Effective window** | `startAt`/`endAt`, `activationAt` | Access valid only inside approved intervals. |
| **Grant owner** | `FinanceDataOwner` | Traces accountability and change authority. |
| **Policy version** | `finance-access-v12` | Explains outcomes per rules active at that time. |
| **Environment** | `production`/`staging` | Prevents conflating environments. |

### One principal can have multiple access paths

~~~mermaid
flowchart LR
    H["IAM human identity"] --> U["Finance application User"]
    H --> G["IdP FinanceReaders Group"]
    G --> A["Inherited report.read"]
    U --> D["Direct report.export"]
    A --> R["FinanceReports-Prod"]
    D --> R
    C["Access change log"] -.-> G
    C -.-> D
    C -.-> R
~~~

When deciding to **revoke export while retaining read**, the access change log must state **the direct `report.export` path was removed**. It must not claim "all User permissions removed" while the `FinanceReaders` Group validly grants read.

### Group membership does not equal effective permission

A SCIM Group may be a mailing list or mapped to an application role. Only once **Group-to-permission mapping** is verified can Group membership permissions be concluded. Conversely, a resource may be accessible via **direct ACL, sharing links, ABAC policy, or service principals** invisible in Groups.

## 4. Who is the actor, beneficiary, and approver?

A common audit mistake is using a single "user" field for every role. Access changes must separate:

| Role | Meaning | Example |
| --- | --- | --- |
| **Actor / initiator** | Subject triggering the request or operation. | HR event producer, admin Lan. |
| **Requester** | Person requesting access for business need. | Minh requests `ReportExporter`. |
| **Beneficiary / subject** | Person/workload receiving or losing access. | `IAM:ID-MINH-88`. |
| **Approver / reviewer** | Person with authority to evaluate the request. | `FinanceDataOwner`. |
| **Executor** | Connector, service, or admin executing at target. | `provisioning-worker-3`. |
| **Delegator / on-behalf-of** | Person who delegated authority to the actor. | Security Lead grants time-bound delegation. |
| **Resource owner** | Person accountable for the resource. | `DataOwner tenant B`. |
| **System of record / source authority** | Authoritative data source for the change. | HR for Leaver; target app for observed ACL. |

### Automation example

~~~text
HR system emits MOVER for Minh.
IGA evaluates and creates revoke task.
Provisioning bot calls SCIM to remove Group.

Initiating authority: HR MOVER event
Business beneficiary: Minh
Execution actor: provisioning bot
Resource owner: Finance Platform
Approval policy: policy-based automatic offboarding
Actual target: Finance SaaS Group membership
~~~

Logging "provisioning bot revoked role" is technically accurate yet **insufficient** to explain **why and under whose authority**. Do not make the bot accountable for a business decision it merely executed.

### Self-approval and SoD

In privileged request/grant flows, actor and approver may be **two accounts belonging to the same person**. To verify Separation of Duties (SoD), logs must preserve **stable IAM identities and authority contexts**; never count two distinct emails as two independent approvers.

## 5. Lifecycle of an access change

### States to distinguish

~~~mermaid
flowchart TD
    Q["REQUESTED"] --> V["VALIDATED"]
    V --> A{"Approval / policy?"}
    A -->|Deny| D["DENIED"]
    A -->|Approve| P["APPROVED"]
    P --> X["PROVISIONING_PENDING"]
    X --> T["TARGET_UPDATE_ATTEMPTED"]
    T -->|Timeout/error| F["RETRY / INVESTIGATE"]
    F --> T
    T -->|Ack| O["TARGET_OBSERVED"]
    O --> E{"Effective access verified?"}
    E -->|Yes| C["VERIFIED"]
    E -->|No/unknown| U["PARTIAL_FAILURE / UNKNOWN"]
    U --> F
    C --> Z["AUDIT + RECONCILIATION"]
~~~

Some steps may be combined or automated. **Approval denied** does not mean the target definitely lacks the grant (it could exist out-of-band). **Target ack** does not equal verified effective access.

### Separating five data layers

1. **Requested:** a person or policy asks to add/remove access.
2. **Approved/authorized:** the request meets authority and policy at evaluation time.
3. **Desired:** IAM/IGA expects the target to hold specific permissions after the change.
4. **Observed:** connectors/APIs observed the actual state at the target.
5. **Effective:** the Resource Server/PEP actually Permits or Denies the action in relevant context.

For instance, a **Revoke** command is approved and the API returns 204, yet an app session still accepts an access token carrying old privileges. **Desired = revoked**, **observed ACL = removed**, **effective access = still active**. Logs must expose this discrepancy instead of forcing states into a single "SUCCESS" label.

### Illustrative event names

| Event | Meaning |
| --- | --- |
| `ACCESS_CHANGE_REQUESTED` | Starts an access modification request. |
| `ACCESS_CHANGE_APPROVED` / `DENIED` | Access decision per authority. |
| `ACCESS_GRANT_APPLY_REQUESTED` | Connector asked to grant. |
| `ACCESS_REVOKE_APPLY_REQUESTED` | Connector asked to remove. |
| `TARGET_CHANGE_ACKNOWLEDGED` | Target acknowledged receiving/processing per contract. |
| `TARGET_CHANGE_FAILED` | Operation failed or outcome unclear. |
| `TARGET_STATE_OBSERVED` | Actual state read back. |
| `EFFECTIVE_ACCESS_VERIFIED` | Permission check achieved expected result in tested scope. |
| `ACCESS_CHANGE_SUPERSEDED` | Old task invalidated by newer lifecycle/policy/version. |
| `ACCESS_DRIFT_DETECTED` | Desired differs from observed/effective within inspected scope. |
| `ACCESS_EXCEPTION_CREATED`/`EXPIRED` | Policy exception created/expired. |

These labels are **an illustrative event catalog for this lesson**, not mandatory event names in SCIM, OIDC, SAML, cloud IAM, or SIEMs.

## 6. Before–after: what actually changed in access?

A record like "updated User" is too vague. Investigations need **before and after values or states of permission-related attributes**.

### Scope-controlled example

~~~json
{
  "eventType": "IAM_ACCESS_CHANGE",
  "operation": "REMOVE_GRANT",
  "subjectRef": "IAM:ID-MINH-88",
  "resourceRef": "FinancePlatform:tenant-b:reports-prod",
  "accessPath": "app-direct-role",
  "entitlementRef": "ReportExporter",
  "before": {
    "grantPresent": true,
    "actions": ["report.read", "report.export"]
  },
  "after": {
    "grantPresent": false,
    "actions": []
  },
  "sourceVersion": 72
}
~~~

**Before–after must be interpreted by source and time.** The **before** value may be a snapshot observed at collection time, whereas **after** is desired state. Never present both as two verified target states if readback has not occurred.

### When indirect roles change

If Minh is removed from Group `FinanceExporters` yet retains `report.export` via a direct ACL, the Group membership log is accurate yet does not prove effective permission disappeared. Store the **changed grant/path** plus the evaluation of **all relevant access paths**, or link to an **effective access evaluation**.

### When policies change instead of grants

If an admin edits an ABAC rule so everyone in Finance can export, **no individual User/Group change** may occur. It remains an **access-impacting policy change** and must log:

- Policy ID, version, actor/approval, resource/tenant scope.
- Before and after Permit/Deny conditions (or explainable diffs/hashes).
- Estimated blast radius: set of potentially affected subjects/resources, bounded in computation.
- Activation/rollout time, and which PEPs received the policy.
- Positive/negative tests and owner verification.

### Sensitive attributes should not be logged verbatim

If access depends on classification, contract status, health/clearance, or sensitive metadata, record only **the minimal required fields** as references, masked values, or change codes per policy. Never turn access change logs into full extracts of HR profiles or customer data.

## 7. Scope, stable identifiers, and cross-system mapping

A User may appear under many IDs:

~~~text
HR employee:       HRIS:EMP-2041
IAM identity:      IAM:ID-LAN-2041
IdP account:       issuer-a/sub-88
Finance SaaS:      tenant-b/scim-user-901
Cloud admin alias: cloud-b/admin-lan
Workload bot:      workload:tenant-b:pay-runner
~~~

Logs must store **namespaced IDs, tenants, source systems, and correlation evidence**, not just email/`displayName`. Emails change or get recycled; devices are reassigned; bots have human service owners without becoming that person's **human identity**.

### Identifier rules

- **subjectRef** is the beneficiary of the change, not necessarily the signed-in User.
- **targetPrincipalRef** is the local account/service principal at the target.
- **resourceRef** must separate tenant, environment, and type to prevent colliding "prod" names.
- **entitlementRef** needs namespace/role mapping version when role names collide across apps.
- **actorRef** must preserve the executing principal and on-behalf-of/authority chain if any.
- **deviceRef/sessionRef** are added only when relevant and from trusted sources.
- If mapping is unresolved, use `IDENTITY_UNRESOLVED`, never picking a User arbitrarily via duplicate email.

### Why do logs need access-path references?

A resource may have direct grants, inherited roles, and ABAC Permits. Logging only "User X gained read access" obscures **which path** to remove on Mover. For access reviews and reconciliation, **grant ID/path** is the key to trace sources and remediate narrowly without impacting others.

## 8. Causality: linking request, approval, execution, and target evidence

Access changes traverse multiple services, queues, and humans. Reconstructing a change requires tracking **root causes and consequence chains**, not just sorting logs by timestamp.

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IGA as IAM/IGA
    participant AP as Approver/Policy
    participant W as Provisioning Worker
    participant SP as Target SaaS
    participant AU as Audit Store
    HR->>IGA: Mover event + sourceVersion
    IGA->>AU: ACCESS_CHANGE_REQUESTED
    IGA->>AP: Evaluate SoD and approval
    AP-->>IGA: Decision + authority
    IGA->>AU: ACCESS_CHANGE_APPROVED
    IGA->>W: Command + idempotencyKey
    W->>SP: SCIM PATCH / Group change
    SP-->>W: Ack or error
    W->>AU: TARGET_CHANGE_ACKNOWLEDGED
    W->>SP: Readback current state
    SP-->>W: Actual membership / role
    W->>AU: TARGET_STATE_OBSERVED
    W->>AU: EFFECTIVE_ACCESS_VERIFIED or UNKNOWN
~~~

### Minimum IDs required

| ID | Example | Role |
| --- | --- | --- |
| **correlationId** | `jml-mover-2041-v72` | Joins events of the same business flow, not necessarily one transaction. |
| **eventId** | `evt-001238` | Distinguishes each event, supports idempotent ingestion. |
| **requestId** | `req-771` | Access change request. |
| **approvalId** | `approval-501` | Justified decision. |
| **commandId / idempotencyKey** | `revoke-group-771-v2` | Identifies provisioning operations across retries. |
| **sourceEventId/sourceVersion** | `hris-event-72` | Separates current events from old retries. |
| **targetOperationId** | `scim-request-81` | Tracks target/API responses. |
| **grantRef** | `finance:direct:report-export` | Identifies the permission path to change. |
| **snapshotId** | `snap-finance-20261201` | Evidence of observed state before/after. |
| **policyVersion** | `sod-policy-v4` | Explains Permit/Deny decisions. |

**Not every system provides all IDs out of the box.** When missing, assign durable internal IDs at integration gateways and store mappings. Never fabricate "certain" correlation by merging events merely because they occurred closely in time or share an email.

### Requests and events have a one-to-many relationship

One request to "revoke all of Lan's access" can spawn **many operations** across IdP, Finance SaaS, CRM, VPN, PAM, and key vaults, each with its own status. A good access change log retains **parent–child relationships**:

~~~text
JML Leaver request req-100
  -> revoke IdP Group 1: VERIFIED
  -> disable Finance app User: VERIFIED
  -> remove direct Finance ACL: PENDING
  -> revoke CRM PAT: FAILED
  -> terminate PAM session: VERIFIED
  -> verify old access token: UNKNOWN

Overall request: PARTIAL_FAILURE
~~~

Never use **a single boolean success flag** that discards status per access path.

## 9. Joiner events: identity registration and initial provisioning

For **Joiner**, access changes may be staged before the start date. Logs must separate **account creation, entitlement assignment, activation, and effective access**.

### Typical flow

1. HR creates the employee with stable ID, `startAt`, department, manager, and trusted `sourceVersion`.
2. IAM creates the identity via verification workflows and account correlation.
3. IGA computes birthright roles/RBAC by position, or ABAC based on verified attributes.
4. Policy/SoD checks reject conflicting permission combinations.
5. Provisioning creates accounts/Groups/roles, potentially **before `startAt`**.
6. Systems enforce an **activation boundary** so business access does not open early.
7. Readback and scoped resource permission checks run.

### Illustrative access change log

~~~text
Nov 28  USER_PROVISIONED         IdP account for Lan
Nov 28  GROUP_ASSIGNMENT_STAGED  FinanceReaders, not usable until startAt
Dec 01  IDENTITY_ACTIVATED       startAt=09:00+07, sourceVersion=18
Dec 01  ACCESS_GRANT_VERIFIED    report.read tenant-b allowed
~~~

**Do not equate account existence with valid access before `startAt`.** If Joiner is canceled, logs must show policy superseded pending grants/activations and post-checked remaining rights.

### A real-world failure mode

Worker A creates a Group assignment per HR event v18. HR later cancels onboarding in v19, yet job v18 retries and still grants the role. Logs must show:

~~~text
sourceVersion v18: JOINER
sourceVersion v19: ONBOARDING_CANCELLED
command v18 retry: BLOCKED_SUPERSEDED
reason: current HR state no longer eligible
~~~

If logs record only **"SCIM POST 201"** without lifecycle checks, spotting wrongly timed grants becomes very difficult.

## 10. Mover events: shifting roles and preventing privilege accumulation

In **Mover**, track not only newly added roles, but also **old access requiring removal**, whether old approvals stay valid, and whether toxic combinations arise.

### Example: Finance → Support

| Component | Before Mover | Desired after Mover | Access change log must show |
| --- | --- | --- | --- |
| HR department | `FINANCE` | `SUPPORT` | Mover `effectiveAt`/`sourceVersion`. |
| Group | `FinanceExporters` | Removed | Membership removal requested/applied/read back. |
| App direct ACL | `report.export` | Removed | Direct grant revoke and target evidence. |
| New Group | `SupportReaders` | Added | Approval, scope, target readback. |
| App session | Token with old role | Cannot use Finance access | Logout/authz policy evidence if in scope. |
| PAM activation | Potentially active | Ended if role no longer held | Privileged session revoke/verified. |

### Why are before/after effective dates needed?

A Mover may take effect at **09:00 on Dec 01**, yet the event hits the queue at **10:00** and the connector runs at **10:05**. Separately record:

~~~text
businessEffectiveAt = 09:00
sourceEventAt        = 08:50
receivedAt           = 10:00
provisionedAt        = 10:05
targetVerifiedAt     = 10:06
~~~

This allows analyzing **how long old access lingered past the business milestone**. Never treat `receivedAt` as when HR made the decision.

### SoD and toxic combinations

When a Mover is granted `PaymentReleaser` while still holding `VendorEditor` via a direct role, logs need **SoD conflict evaluation** by capability, legal entity, tenant, and effective permissions—never just "role added." If a new grant is blocked by SoD, logs should preserve `ruleId`/version, scope, reason code, and decision while avoiding unnecessary data leakage.

## 11. Leaver events: revoking and proving access is unusable

**Leaver** demands the **most detailed evidence** for high-risk access paths. Between the effective timestamp and convergence across every target, a **residual access window** can occur.

### Events to correlate

1. Verified HR Leaver event carrying `identityId`/`effectiveAt`/`sourceVersion`.
2. IAM status/eligibility updates blocking new grants and account activation.
3. IdP disables new sign-ins or handles sessions per policy.
4. SCIM/connectors update User active flags, Groups, role memberships, and entitlements.
5. Apps remove direct ACLs, PATs/API keys, or local roles.
6. PAM/PIM revokes eligibility/activations, broker sessions, and credential checkouts.
7. Machine/workload credentials known to the departing person are evaluated for rotation/revocation or ownership transfer.
8. Target readbacks and resource authorization checks complete within scope.
9. `UNKNOWN`/`PARTIAL_FAILURE` paths receive owners, deadlines, containment, and retries.

### Timeline example

~~~text
17:00:00  HR_LEAVER_EFFECTIVE       identity=IAM:ID-MINH-88
17:00:04  SESSION_REVOCATION_REQ    IdP
17:00:06  IDP_SIGNIN_BLOCKED       new sign-ins
17:00:09  SCIM_USER_UPDATE_ACK     target app active=false
17:00:13  TARGET_GROUP_READBACK    group removed
17:00:17  APP_LOCAL_ACL_READBACK   old report.export still present
17:00:18  RESIDUAL_ACCESS_ALERT    owner assigned
17:01:25  ACL_REVOKE_VERIFIED      direct grant removed
17:01:30  API_DENY_VERIFIED        report.export denied on tested path
~~~

One cannot claim "Leaver completed at 17:00:09" merely because SCIM succeeded. Audits may report **fast IdP disablement**, while **access closure** follows the scope of evidence.

### Tokens/sessions do not always vanish immediately

- A **self-contained JWT** may still be accepted by Resource Servers until expiry if APIs check only signatures/`exp` without revocation lookups.
- Revoking a **refresh token** stops minting new tokens, yet does not automatically invalidate existing access tokens.
- **App cookies/local sessions** can persist if the RP receives no logout or does not revalidate rights.
- **SSH keys, PATs, and service secrets** can live outside the IdP.

Access change logs must record **revocation points and verification limits**, never assuming "IdP disabled ⇒ all tokens invalidated."

## 12. SCIM provisioning: logging User and Group changes with evidence

SCIM is often used to synchronize **Users and Groups** to applications. Access change logs should link **business intent** with **HTTP requests/responses** and **readback target state**.

### Example removing a Group member

~~~json
{
  "eventType": "PROVISIONING_COMMAND",
  "protocol": "SCIM_2_0",
  "operation": "PATCH_GROUP_REMOVE_MEMBER",
  "target": "FinanceSaaS:tenant-b",
  "groupRef": "scim:tenant-b:group-77",
  "memberRef": "scim:tenant-b:user-901",
  "reason": "MOVER_OLD_ROLE_REMOVAL",
  "requestId": "req-771",
  "commandId": "cmd-771-02",
  "correlationId": "jml-mover-2041-v72"
}
~~~

This is an internal event, **not a SCIM request body**. If payloads must be logged, use an **allowlist of required fields** and redact/substitute sensitive data.

### Key considerations

| Scenario | Proper interpretation |
| --- | --- |
| SCIM PATCH returns 204 | Operation responded per HTTP contract; does not prove sessions/tokens lost access. |
| SCIM PATCH timeout | Target outcome is **indeterminate**; do not blindly retry or assert definite failure. |
| Nested SCIM Groups | Not all targets share identical nested Group semantics. |
| SCIM User ID | Local target resource ID, not inherently equal to HR `personId`. |
| 404 User on revoke | Account may be deleted, wrong tenant/ID, or connector lacked rights; distinguish them. |
| 429 rate limit | Requires policy-based retry/backoff; never log an empty result as success. |
| ETag/`If-Match` if supported | Prevents overwriting newer data during concurrent updates. |
| Target edited outside IAM | Detect drift using target-native audits/reconciliation. |

### Avoiding data leaks via SCIM payloads

A SCIM User can hold email, phone number, name, department, manager, or extended attributes. An access change log need not copy the full User object on every Group change. Store **target ID, operation, entitlement diff, policy/correlation, outcome**, plus a protected source reference if needed.

## 13. IdP, SSO, OAuth/OIDC, and SAML: logging changes at the right layer

Not every identity event is an entitlement change. Classify clearly:

| Event | Access change log? | Why |
| --- | --- | --- |
| User logs in via OIDC | Usually an authentication event. | No grant/role changed merely by logging in. |
| User assigned an app assignment | Yes. | Alters accessible application scope. |
| User removed from IdP Group granting app access | Yes. | Changes entitlement; needs mapping/correlation. |
| Refresh token rotated | Usually a token/session security log. | Business permissions did not necessarily change. |
| Refresh token family revoked on Leaver | Can link as access-revocation evidence. | Affects continued access capability. |
| RP local session ended on offboarding | Can be a child event of access revoke. | Proves one access path closed. |
| OIDC client scopes/policies expanded | Yes. | Alters capabilities the client can request or use. |
| SAML app role/attribute mapping changed | Yes. | Affects authorization at the SP. |
| SSO logout failed | Not a grant change; link to prove residual session. | Concludes access revocation is incomplete. |

### One IdP Group change can impact many apps

Removing Lan from `FinanceAdmins` can strip access in Finance Portal and another SaaS app **if Group→role mappings are configured**. Access change logs can record the **logical entitlement change** at the IdP plus separate **target-specific observations**. Never assume Group removal auto-converges across every app while connectors, token caches, or app sessions remain stale.

### Stale SAML and OIDC claims

A SAML assertion or JWT issued prior to Mover may remain used by an app within a local session. **Valid signatures do not prove permission attributes remain current.** When immediate revocation is required, use runtime authorization policies, session revocation, or suitable TTLs; logs must show the **verification path**.

## 14. RBAC, ABAC, PBAC: beyond Group membership changes

### RBAC: role membership and role definitions

RBAC commonly involves **assigning Users/service principals to roles** or **changing a role's permission set**. Both must be distinguished:

~~~text
ASSIGN_ROLE:
    subject IAM:ID-LAN-2041
    role ReportReader
    scope tenant-b/reports-prod

UPDATE_ROLE_DEFINITION:
    role ReportReader
    before actions = {report.read}
    after actions  = {report.read, report.export}
    affected population potentially all current role members
~~~

Changing a role definition can **expand permissions en masse** without emitting per-User role assignment events. Logs must capture **policy blast radius**, effective time, and PEP rollout.

### ABAC: attributes can alter access without direct grants

Suppose a rule permits export if `subject.department=FINANCE`, `resource.classification=INTERNAL`, and `subject.tenantId=resource.tenantId`. When HR updates department to `SUPPORT`, export rights can change **immediately at the PDP** with zero Group removals.

Access change logging should capture:

- Which **access-affecting** attribute changed, its source/version/`effectiveAt`.
- Policy IDs/versions depending on that attribute.
- Potentially affected access scope, without claiming completeness if unsimulatable.
- PIP/PDP freshness and appropriate verification.

Never assume every HR change equals removing a physical grant; it may be an **effective permission change**.

### PBAC: policy changes and decision provenance

When a policy engine changes Permit/Deny rules, log **who published, who reviewed, which version, which source policy, rollout status, and test evidence**. Logs should link runtime decisions back to the exact policy version used, especially across caches or multi-region rollouts.

### Deny-overrides and contextual authorization

Having a Permit role does not prove a User has access if **tenant isolation, Leaver hard guards, SoD, or resource-specific Denies** exist. Access change logs should separate **grant exists** from **effective Permit**, avoiding misinterpretation when historical roles stay stored yet actions are Denied by lifecycle.

## 15. PAM/PIM, privileged access, and emergency access

For privileged access, logs must capture not just "Admin granted," but also **eligibility, activation, sessions, authority, incidents, and revocation results**.

### Key events

| Event | Example | Audit meaning |
| --- | --- | --- |
| `PRIVILEGED_ELIGIBILITY_GRANTED` | Minh eligible for `CloudAdmin` 30 days. | Ability to activate later, though not yet active. |
| `PRIVILEGED_ACTIVATION_APPROVED` | 20-minute activation approved by Finance/Security. | Authority and time limit. |
| `PRIVILEGED_SESSION_STARTED` | PAM session on production resource. | Who actively holds an open admin path. |
| `PRIVILEGED_ROLE_ACTIVATED` | Role/credential active at target. | Distinguish ack from real execution capability. |
| `PRIVILEGED_ROLE_EXPIRED` | Activation TTL ended. | Does not inherently close all SSH/cloud sessions. |
| `PRIVILEGED_SESSION_TERMINATED` | PAM closed broker session. | Must still check direct sessions outside PAM. |
| `EMERGENCY_ACCESS_USED` | Break-glass account used per incident. | Audit trigger conditions, custody, scope, post-check. |
| `ADMIN_POLICY_CHANGED` | Actor edited IAM policy/trust. | May create indirect privilege escalation paths. |

### SoD and self-approval privileges

One person may own a **normal account, admin account, and service principal**; logs must join actor, beneficiary, and authority to catch **self-approval, editing approver lists, self-granting GlobalAdmin, or disabling audits**. Approval across two accounts of one human **does not create two independent approvers**.

### Break-glass when primary logging fails

Emergency access sometimes must operate when IdP/PAM or the main log pipeline is down. Prepare **alternate logging/evidence** beforehand, such as protected local audits synchronized post-incident. This is **never an excuse to disable all logging** or let requesters self-certify indefinite access.

## 16. Machine identities and service accounts in access change logs

A workload lacks an HR employee record yet still reads/writes data or deploys to production. Access change logs must model **principal types** and **ownership**:

| Principal | Changes to log | Ownership data |
| --- | --- | --- |
| **Service account** | API keys/roles granted, rotated/revoked, scope shifts. | Service owner and app/asset record. |
| **Cloud service principal** | Trust, role assignments, permissions/conditions changed. | Tenant, workload owner, resource scope. |
| **Kubernetes service account** | Namespace/role bindings, token audiences, trust policies. | Cluster namespace and service owner. |
| **CI/CD runner** | Deploy permissions, secret checkouts, repo trusts. | Pipeline/project owner and environment. |
| **Device certificate identity** | Cert issuance/revocation, enrollment/trust changes. | `DeviceId`, CA, asset owner or site owner. |
| **Workload federation** | Issuer/subject/audience/trust conditions changed. | Workload identity, host/runtime source, owner. |

### An indirect access example

~~~text
CI deployer service principal
    -> has permission iam.role.assign in production
    -> can assign PaymentAdmin to itself
    -> can perform privileged action
~~~

Logging only the direct role `DeployRunner` misses **self-elevation capabilities**. Changes to trust and IAM policies must count as access-affecting, with matching risk tiers and reviews.

### Owner departure does not mean deleting the service

When a bot's responsible employee leaves, **transfer service ownership, revoke personal rights, rotate credentials known to the former owner, review trust, and keep valid services running**. Never `DELETE` production machine identities merely because their human owner left.

### Secret rotation must avoid logging secrets

Events can capture **secretRef, version/epoch, actor, scope, `rotatedAt`, `previousCredentialRevokedAt`, and verification**. Never log plaintext secrets, tokens, private keys, or recovery phrases. Even when investigating secret leaks, logs must never rebroadcast secrets into SIEM.

## 17. Designing an access change log event schema

Schemas need not duplicate entire account or permission objects. They must hold **enough to explain, verify, trace, and reconcile**.

### Essential field groups

| Group | Illustrative fields | Meaning |
| --- | --- | --- |
| **Envelope** | `schemaVersion`, `eventId`, `eventType` | Identifies event and structure version. |
| **Time** | `occurredAt`, `recordedAt`, `effectiveAt`, `verifiedAt` | Separates business time, logging time, and verification time. |
| **Source** | `sourceSystem`, `sourceEventId`, `sourceVersion` | Proves provenance and source-specific ordering. |
| **Causality** | `correlationId`, `causationId`, `requestId`, `commandId` | Connects request/approval/worker/target. |
| **Identity** | `actorRef`, `beneficiaryRef`, `targetPrincipalRef` | Separates decider, recipient, and target account. |
| **Authority** | `approverRef`, `authorityRef`, `approvalRef` | Proves permission basis and SoD. |
| **Resource** | `resourceRef`, `tenant`, `environment`, `entitlementRef` | Identifies which access on which object. |
| **Operation** | `operation`, `accessPath`, `before`, `after` | Interprets grant/revoke/modify. |
| **Policy** | `policyId`/version, `riskTier`, `reasonCode` | Explains why access changed. |
| **Outcome** | `stage`, `result`, `targetStatus`, `errorCode` | Prevents merging approval with execution. |
| **Evidence** | `targetSnapshotRef`, `verificationRef`, `scopeCoverage` | Can prove actual state. |
| **Log protection** | `integrityRef`, `logProducerIdentity`, `redactionPolicyVersion` | Supports assessing trustworthiness and data minimization. |

### Full illustrative JSON event

~~~json
{
  "schemaVersion": "1.0",
  "eventId": "evt-20261201-00077",
  "eventType": "IAM_ACCESS_CHANGE_VERIFICATION",
  "occurredAt": "2026-12-01T09:05:00+07:00",
  "recordedAt": "2026-12-01T09:05:03+07:00",
  "businessEffectiveAt": "2026-12-01T09:00:00+07:00",
  "sourceSystem": "IGA-ACCESS-WORKFLOW",
  "sourceEventId": "mover-event-72",
  "sourceVersion": 72,
  "correlationId": "jml-mover-2041-v72",
  "causationId": "evt-20261201-00074",
  "requestId": "req-771",
  "commandId": "cmd-revoke-export-771",
  "actorRef": "service:iga-provisioner",
  "beneficiaryRef": "IAM:ID-LAN-2041",
  "targetPrincipalRef": "FinanceSaaS:tenant-b:user-901",
  "authorityRef": "HRIS:MOVER:72",
  "resourceRef": "FinancePlatform:tenant-b:reports-prod",
  "entitlementRef": "ReportExporter",
  "accessPath": "application-direct-role",
  "operation": "REVOKE_GRANT",
  "before": {"grantPresent": true},
  "desiredAfter": {"grantPresent": false},
  "observedAfter": {"grantPresent": false},
  "policyVersion": "finance-access-v12",
  "stage": "TARGET_READBACK",
  "result": "OBSERVED_MATCH",
  "verification": {
    "scope": ["direct-role:ReportExporter"],
    "effectiveAction": "report.export",
    "effectiveAccessResult": "NOT_TESTED",
    "reason": "APPLICATION_TEST_NOT_AVAILABLE"
  },
  "targetSnapshotRef": "snapshot-finance-991",
  "redactionPolicyVersion": "audit-redact-v3"
}
~~~

**Note:** `OBSERVED_MATCH` here states only that the direct role disappeared per the target API. `effectiveAccessResult = NOT_TESTED` intentionally prevents concluding all tokens/sessions or other paths were blocked.

### Immutable events and event corrections

Recorded audit events should generally be **preserved intact, appending correction/superseding events** instead of editing past records to "look right." If a subject was mapped wrongly initially, create a `CORRECTION`/`INVALIDATION` event referencing the old event, editor, reason, and evidence without silently erasing decision history.

### Schema evolution

When adding new fields:

- Increment `schemaVersion` per policy.
- Maintain consumer compatibility or managed migrations.
- Clearly distinguish required vs. optional fields.
- Define explicit `UNKNOWN`/`NOT_APPLICABLE` values instead of ambiguous nulls.
- Preserve temporal, status, and principal-reference semantics.
- Test replaying old events; never assume missing fields imply safe values.

## 18. Architecture for collecting, processing, and storing access change logs

A small app may write audits into a transactional database; large IAM ecosystems aggregate events from **HR, IGA, IdP, PAM, SCIM connectors, cloud IAM, application logs, and policy engines**.

~~~mermaid
flowchart LR
    HR["HR / Identity source"] --> C["Validated collectors"]
    IAM["IAM / IGA / SCIM"] --> C
    IDP["IdP / SSO / PAM"] --> C
    T["Applications / Cloud IAM"] --> C
    C --> N["Normalize + verify provenance<br/>schema + redaction"]
    N --> Q["Durable audit stream / queue"]
    Q --> D["Immutable or protected audit store"]
    Q --> S["SIEM / Detection and correlation"]
    Q --> R["Reconciliation / JML verification"]
    D --> E["Evidence export with access controls"]
    S --> A["Alert / Incident workflow"]
    R --> A
~~~

### Components and responsibilities

| Component | Responsibility | Risk |
| --- | --- | --- |
| **Event producers** | Emit events with source ID/version and actor context. | Apps log inconsistently, miss critical events. |
| **Collectors** | Receive data from APIs/streams/logs, authenticate sources, retry. | Drop events on rate limits/network failures. |
| **Normalizer** | Convert schemas, field meanings, tenants, identity mappings. | Conflate actor/beneficiary or before/`desiredAfter`. |
| **Durable stream/queue** | Buffer data, handle async processing, route streams. | Duplicate/out-of-order events, bounded retention. |
| **Audit store** | Store tamper-resistant evidence, support queries/retention. | Privileged admins alter/delete logs if unprotected. |
| **SIEM/detection** | Correlate and detect anomalous access changes. | False positives, missing context, alert fatigue. |
| **Reconciliation engine** | Compare desired vs. observed/effective within scope. | Weak connector coverage creates false clean state. |
| **Reporting/export** | Deliver evidence to owners/auditors. | Leak PII, log secrets, or export out-of-scope data. |

### Beyond "logging enabled"

A system saying "audit enabled" where logs sit on the same server an admin can delete files from may **fail privileged-investigation requirements**. Inspect **transport paths, integrity, admin privileges, retention policies, and missing-event detection**.

### Target events can occur independently of IAM

An admin can grant a direct permission inside a SaaS console **bypassing IGA**. Collecting logs only from IGA misses that change. Capture **target-native audit events, connector readbacks, cloud policy histories, or reconciliation** per each system's capabilities.

## 19. Guaranteeing zero lost logs: transactions, outboxes, and durability

A hard question: after updating permissions succeeds, what if the system **crashes before sending the log**?

### Dual-write failure

~~~text
1) Database UPDATE grant -> COMMIT SUCCESS
2) Application sends audit event -> NETWORK FAILURE

Result:
    Access changed, audit event missing.
~~~

Doing the reverse can record `"GRANTED"` before the permission transaction rolls back, making the audit **assert a false actual state**.

### Transactional outbox (when sharing a transactional datastore)

A useful pattern writes **business change + outbox event** inside the same local transaction:

~~~text
BEGIN TRANSACTION
    UPDATE grants SET ... WHERE version = expectedVersion;
    INSERT INTO audit_outbox(
        eventId,
        eventType,
        subjectRef,
        entitlementRef,
        sourceVersion,
        payloadReference
    );
COMMIT

OUTBOX RELAY:
    read committed outbox entries
    publish to durable audit stream
    mark publication status
    retry with same eventId when delivery uncertain
~~~

**Outbox does not create a distributed transaction with target SaaS.** Commands sent to SCIM APIs still need command attempt logs, target responses/readbacks, and reconciliation. Nor does outbox automatically guarantee **exactly-once delivery** to every consumer; design **at-least-once + idempotent processing** where appropriate.

### When sources do not support outboxes

- Pull **native audit logs** via API/streams using verified checkpoints/sequences/cursors.
- If apps lack events, run **periodic snapshots/diffs** to detect changes; log `observedAt` explicitly without guessing actors when data is absent.
- For cloud control planes, pull change events and policy/state readbacks per available features.
- Monitor collector freshness, dead-letter queues, skipped pages, and API permissions.
- Alert if a mandatory source emits zero events over an expected window, distinguishing **no events** from **broken collection**.

### Permission changes and logging can fail independently

| Access change | Logging | Reasonable reaction |
| --- | --- | --- |
| Succeeded | Succeeded | Proceed to readback/verification. |
| Failed | Succeeded | Retain `FAILED`/`PENDING` event; do not claim grant exists. |
| Succeeded | Failed | Require durable local record/compensating reconciliation, severe alert. |
| Unknown | Attempt event exists | Read back and reconcile; do not blindly retry non-idempotent tasks. |
| Unknown | No trusted evidence | Investigate source and target state; never declare clean. |

## 20. Idempotency, out-of-order, and duplicate access events

In event-driven architectures, **duplicate messages** are normal occurrences. Logs must avoid turning one command retry into **multiple bogus permission changes**.

### Three levels to distinguish

1. **Event delivery:** same `eventId` arrives twice; consumers can deduplicate.
2. **Command execution:** same `commandId` retries; target may already have applied it; needs readback/idempotency.
3. **Business intent:** same `requestId` validly emits multiple distinct commands across targets.

Do not set `eventId` equal to `commandId` when semantics differ; one request spawning multiple events is not duplication.

### Out-of-order arrival scenario

~~~text
HR sourceVersion 101: JOINER -> grant FinanceReader
HR sourceVersion 102: MOVER  -> revoke FinanceReader
HR sourceVersion 103: LEAVER -> revoke employee access

Actual arrival:
    103, 101 retry, 102 delayed

Required:
    log all arrivals with sourceVersion and receivedAt;
    do not let v101 or v102 re-grant after v103;
    record superseded commands and actual target state.
~~~

### Handling rules

- Preserve `sourceVersion`, `effectiveAt`, and `receivedAt` per authoritative source.
- With state machines, terminal events like revoked/terminated **must not be resurrected by stale retries**.
- Use **optimistic concurrency/version guards** at targets when supported.
- Never assume all sources share one global counter: HR v103 cannot be directly compared to SCIM ETag v8 as the same type.
- Support **replaying events for reconstruction**, without unintendedly re-executing provisioning on audit-only jobs.
- Correction/retraction events must link to original events rather than deleting them.

### Event deduplication must preserve evidence

Deduplicate at consumers to **avoid double-counting the same event**; still track retries/delivery attempts in separate operational metrics. Two genuinely independent grant actions must carry **two distinct business events** despite matching beneficiary and role.

## 21. Time and latency in access change logs

In JML, **effective timestamps** are paramount. Distinguish:

| Field | Meaning | Example |
| --- | --- | --- |
| **businessEffectiveAt** | When access should legally/operationally change. | Leaver 17:00. |
| **sourceOccurredAt** | When HR/IGA/target recorded the original event. | HR submitted 16:55. |
| **producedAt** | When the producer generated the log. | IGA emitted event 16:56. |
| **ingestedAt** | When the collector received the log. | SIEM received 17:05. |
| **attemptedAt** | When the connector sent the command. | 17:01. |
| **targetAcknowledgedAt** | When the target responded. | 17:01:02. |
| **observedAt** | When target readback ran. | 17:01:10. |
| **effectiveVerifiedAt** | When actual-access testing finished. | 17:03. |

### Measuring lag requires naming denominators and time types

~~~text
Leaver required deadline = businessEffectiveAt + allowedSla

Propagation latency = targetAcknowledgedAt - attemptedAt
Observed convergence latency = observedAt - businessEffectiveAt
Verified revocation latency = effectiveVerifiedAt - businessEffectiveAt
Collector ingestion lag = ingestedAt - producedAt
~~~

These measurements hold meaning only with **reliable clock synchronization, verified sources, and consistent timezones**. Logs can carry clock skew; never treat abnormal negative deltas as "revoked before the event occurred" when hosts have skewed clocks.

### Event time vs. processing time

An HR event emitted yesterday yet received by a collector today has an **old `occurredAt` and recent `ingestedAt`**. Event-time queries need late-arrival handling; ingestion-time queries detect slow pipelines. **Both are valuable**; never collapse them into one time column.

## 22. Integrity and preventing log alteration/deletion

Audit logs lose value if someone granted admin rights can **alter or delete evidence of their own actions** undetected.

### Goals to meet

1. **Append-only or immutable retention** within system capabilities.
2. **Separation of duties** between IAM administrators and personnel allowed to edit/configure audit storage.
3. **Prevent silent deletion and alteration** via storage controls, system permissions, and integrity proofs.
4. **Control the ingest path**: producer authentication, signing/integrity, TLS, and schema validation.
5. **Verify completeness**: sequence gaps, cursors, expected heartbeats, and collector health.
6. **Retain change history of logging/retention policies** as privileged events needing review.
7. **Ensure backup/DR and recovery capability** sufficient for investigations.
8. **Govern evidence exports** with approvers, scopes, chain of custody, and dedicated access logs.

### Hash chains and signatures

A design can construct a hash chain:

~~~text
recordHash[i] = HASH(
    canonical(event[i]) || recordHash[i-1]
)

periodically:
    sign/checkpoint trusted root hash
    store checkpoint independently
~~~

**A hash chain alone does not guarantee logs cannot be deleted**: anyone holding permissions over both logs and checkpoints can rebuild the chain. Require **independent trust anchors, restricted permissions, immutable retention, external checkpoints/backups, and verification mechanisms**. Likewise, digital signatures hold value only when private keys and issuance flows are protected.

### Do not record unverified data as indisputable proof

If an attacker controls a producer, logs generated by that producer can be false despite immutable storage. For sensitive permissions, **correlate multiple independent sources**: IGA decisions, target cloud audits, session logs, network/API evidence, and readbacks.

### Never erase trails when fixing errors

If an event is wrong due to a mapping or timezone bug, emit a **correction event** detailing the method/source; never silently edit the original record and claim history never changed.

## 23. Privacy, data minimization, masking, and retention

Access change logs hold sensitive facts about staff, applications, privileged groups, resources, and administrative accounts. "Auditing" does not license unbounded collection.

### Never accidentally log

- **Passwords**, security answers, recovery codes, MFA seeds/OTPs.
- **Raw OAuth access/refresh/ID tokens** or bearer session cookies.
- **Private keys, secret API keys, SSH private keys, certificate key material**.
- **Authorization headers, full request bodies** containing credentials or PII.
- **Entire SCIM User objects** when only Group ID and member ID are needed.
- **Customer/report data contents** when the change is solely a permission.
- **Device fingerprints/personal locations** outside defined audit purposes.

### Protection techniques

| Practice | Example | Note |
| --- | --- | --- |
| **Allowlist logging** | Record only `entitlementRef`, `identityRef`, operation, and result. | Safer than collecting full payloads then attempting redaction. |
| **Pseudonymization/reference** | Use stable IDs instead of repeating names/emails in every event. | Still personal-linkable data; requires protection. |
| **Masking/redaction** | Mask sensitive portions of labels/attributes. | Must not destroy required investigative capability. |
| **Separate evidence store** | Logs reference protected snapshots stored separately. | Independent access control, retention, and integrity. |
| **Encryption at rest/in transit** | TLS and storage encryption. | Does not replace access control. |
| **RBAC/ABAC for log readers** | Auditors see summaries; incident responders see case details. | Audit log reading/exporting too. |
| **Retention policy** | Retain per risk, contract, and applicable obligations. | Never invent one universal legal duration. |
| **Legal hold** | Preserve investigation-relevant records past normal deletion when valid. | Requires owner, scope, and authorized hold release. |

### Tension between long retention and data erasure rights

Logs may require retention for audit obligations while personal data must follow applicable policies and laws. Enforce **data classification, retention schedules, minimization, legal holds, role-based access, and periodic reviews**. Never declare "audit logs can never be deleted" or "all logs must vanish immediately upon Leaver" universally.

### SIEM is also a sensitive resource

An attacker reading logs discovers **resource names, admin roles, approval workflows, and incident timing** to aid attacks. Audit systems need **least privilege, MFA, SoD, export approvals, monitoring, and secret detection** just like other critical systems.

## 24. Monitoring: detecting anomalies from access change logs

### Alert-worthy patterns

| Pattern | Risk hypothesis | What to verify |
| --- | --- | --- |
| `GlobalAdmin` granted outside approval workflow | Privilege escalation. | Break-glass, source authority, target audit, owner. |
| User self-approves own permissions | SoD/self-approval. | Linked IAM identities, delegation, policy exceptions. |
| Group admin grants access to a Leaver | Stale grant or JML bypass. | Lifecycle `sourceVersion`/`effectiveAt`, target state. |
| `FinanceExporter` reappears after Mover revoke | Re-grant/drift. | Source job/version, role mapping, direct grants. |
| Policy widens Permit overnight | Unauthorized broad access. | Change window, approval, resource scope, actor. |
| Service principal granted tenant-wide role | Workload overprivilege. | Trust, owner, environment, and necessity. |
| One person grants role then disables audit | Concealing actions. | Actor/SoD, log pipeline gap, independent audit. |
| Emergency access lacks incident binding | Break-glass misuse. | Whether valid offline/custody process existed. |
| Revoke command acked yet readback retains grant | Provisioning failure/residual access. | Target API, cache, retry, direct path. |
| SCIM Group modified outside IAM | Drift or direct admin edit. | Target-native logs and authority. |
| Target event count drops abruptly | Logging outage, disablement, or collector failure. | Health/sequences/checkpoints; do not assume zero changes. |
| Repeated short-lived grants near expiry | JIT/session abuse or workflow anomaly. | Business need, policy, actor, audit. |

**Alerts are investigative leads, not automatic verdicts of fraud.** Signals like IP, time of day, or location may have valid explanations. Combine incident context, approvals, and target evidence.

### Risk-based prioritization

Prioritize **privileged roles, financial approvals, sensitive data, production access, cross-tenant trusts, audit-editing rights, and self-grants**. Normal birthright Group updates can flow automatically, whereas unapproved `GlobalAdmin` grants warrant rapid review.

### Detection does not replace preventive controls

Raising a SIEM alert **after** someone self-approves and releases a payment does not replace **SoD enforcement at workflows/resources**. Combine **preventive, detective, and corrective controls**, logging outcomes at every layer.

## 25. Access reviews, reconciliation, and proving permission convergence

Access reviews typically yield **Retain, Revoke, Modify, Investigate, or Exception** decisions. Access change logs must ensure:

1. Reviewers hold authority for the resource/tenant without SoD violations.
2. Decisions link `reviewItemId`/`snapshotId`/`policyVersion`.
3. Remediation tasks carry explicit grant/path scope.
4. Target operations completed or logged concrete errors.
5. Target readback/verification reflects **effective access** within revocation scope.
6. If other paths remain, events are never marked "all access revoked."
7. Decisions made on stale snapshots after Mover/Leaver are **revalidated**, avoiding policy-violating re-grants.

### Reconciliation is not "comparing two role-name lists"

~~~text
Desired:
    subject Lan has report.read only

Observed:
    IdP Group FinanceReaders -> report.read
    App direct ACL -> report.export

Effective:
    API allows report.export using app-local session

Reconciliation:
    DRIFT_DETECTED: unintended direct grant + effective export path
    Remediation: remove direct ACL and handle session/token
    Verify: export denied; read still permitted if policy allows
~~~

**Logs recording only Group removals miss residual direct ACLs** if target inventories omit them. Know **coverage and source freshness**, never claiming "zero drift" when an app cannot report its grants.

### Coverage must accompany conclusions

If 80% of target apps provide connector/audit readbacks, reports can state **80% coverage**, but must never infer the remaining 20% lack unauthorized changes. Document **missing sources, permission gaps, pagination gaps, and unverifiable targets** in audit control reports.

## 26. Pseudocode: writing access change logs safely

The following are **architectural pseudocode**, not production APIs or SCIM/OIDC/SAML standards.

### 26.1. Recording an access grant decision

~~~text
requestAccessChange(actorAuthn, beneficiaryRef, grantRequest):
    actor = resolveTrustedIdentity(actorAuthn)
    beneficiary = resolveTrustedBeneficiary(beneficiaryRef)
    resource = resolveTrustedResource(grantRequest.resourceRef)

    if actor unresolved or beneficiary unresolved or resource unresolved:
        return DENY_UNVERIFIED_IDENTITY_OR_RESOURCE

    currentLifecycle = loadAuthoritativeLifecycle(beneficiary)
    policy = loadCurrentAccessAndSoDPolicy(resource)
    if not currentLifecycle.permitsRequestedChange(grantRequest):
        writeDeniedDecisionWithReason("LIFECYCLE_GUARD")
        return DENY

    decision = evaluateApprovalAndSoD(
        actor, beneficiary, resource, grantRequest, policy
    )

    begin transaction
        persistAccessRequest(
            requestId, actor, beneficiary, resource,
            grantRequest, policy.version, decision
        )
        appendAuditOutboxEvent(
            eventId = newEventId(),
            eventType = "ACCESS_CHANGE_DECIDED",
            actorRef = actor.id,
            beneficiaryRef = beneficiary.id,
            resourceRef = resource.id,
            decision = decision.safeSummary,
            correlationId = requestId,
            sourceVersion = currentLifecycle.sourceVersion
        )
    commit transaction

    if decision == APPROVED:
        enqueueProvisioningCommandWithStableIdempotencyKey(requestId)

    return decision
~~~

### Guarantees of the snippet above

- **Actor** is not conflated with **beneficiary** or approval authority.
- **JML `sourceVersion`** and policy version are persisted alongside the decision.
- **Business change + outbox** stay consistent within a local transaction.
- An approval never prematurely logs `TARGET_VERIFIED` prior to reading target state.
- No secrets/tokens or full HR records enter the audit payload.

### 26.2. Executing provisioning and recording results

~~~text
applyAccessChange(command):
    current = loadLatestLifecycleApprovalAndPolicy(command)
    if current.supersedes(command.sourceVersion, command.policyVersion):
        appendAuditEvent(
            "ACCESS_CHANGE_SUPERSEDED",
            command.commandId,
            reason = "STALE_JML_OR_APPROVAL"
        )
        return SUPERSEDED_WITHOUT_GRANT

    target = resolveAuthoritativeTarget(command.resourceRef)
    before = readTargetGrantWithVersion(target, command.grantRef)

    appendAuditEvent(
        "PROVISIONING_ATTEMPTED",
        command.commandId,
        expectedBefore = safeGrantSummary(before)
    )

    result = applyIdempotentlyWithConcurrencyGuard(
        target,
        command.operation,
        command.grantRef,
        command.idempotencyKey,
        expectedTargetVersion = before.version
    )

    appendAuditEvent(
        "TARGET_CHANGE_ACKNOWLEDGED_OR_FAILED",
        command.commandId,
        safeResponseMetadata(result)
    )

    observed = readBackAllRequiredTargetPaths(command)
    appendAuditEvent(
        "TARGET_STATE_OBSERVED",
        observed.safeSummary,
        observedAt = now,
        sourceVersion = observed.targetVersion
    )

    if not observed.matchesCurrentDesiredState:
        createRemediationCase(command, observed)
        return PARTIAL_FAILURE

    verification = verifyEffectiveAccessWithinApprovedScope(command)
    appendAuditEvent(
        "EFFECTIVE_ACCESS_CHECKED",
        verification.safeSummary,
        verifiedAt = now
    )

    return VERIFIED if verification.allRequiredChecksPass
           else PARTIAL_FAILURE_OR_UNKNOWN
~~~

**If GET readback also fails**, never return `VERIFIED`; record `UNKNOWN`/`INCOMPLETE`, distinguishing verification errors from confirmed absence of the grant.

### 26.3. Receiving duplicate or late events

~~~text
ingestAccessEvent(event):
    if not verifyProducerAndSchema(event):
        quarantineInvalidEvent(event.safeReference)
        return REJECTED

    if eventIdAlreadyCommitted(event.eventId):
        recordDuplicateDeliveryMetric(event.source)
        return IDEMPOTENT_ALREADY_INGESTED

    if event.sourceVersion olderThan currentKnownVersionForSameEntity:
        persistAsHistoricalSupersededEvent(event)
        doNotApplyAsNewDesiredState(event)
        return HISTORICAL_ONLY

    persistNormalizedEventAndCheckpointAtomically(event)
    updateDerivedViewUnderVersionGuard(event)
    return INGESTED
~~~

A **late audit event remains historical evidence**; do not discard it unrecorded. Simply prevent it from **overwriting desired/current state** or re-granting access against policy.

### 26.4. Marking scoped verification

~~~text
verifyRevocation(caseId):
    case = loadAccessChangeCase(caseId)
    expectedPaths = case.requiredAccessPaths
    observations = collectCurrentEvidence(expectedPaths)

    if observations.incomplete:
        appendAuditEvent(
            "ACCESS_CHANGE_VERIFICATION_INCOMPLETE",
            missingPaths = observations.missingSafeRefs
        )
        return UNKNOWN_WITH_OWNER_AND_DEADLINE

    if observations.anyPathStillEffective:
        appendAuditEvent(
            "RESIDUAL_ACCESS_DETECTED",
            affectedPaths = observations.affectedSafeRefs
        )
        return PARTIAL_FAILURE_WITH_CONTAINMENT

    appendAuditEvent(
        "ACCESS_CHANGE_VERIFIED",
        scope = expectedPaths,
        evidenceRefs = observations.protectedEvidenceRefs
    )
    return VERIFIED_FOR_DECLARED_SCOPE_ONLY
~~~

**Verified is always scoped.** One negative test at Finance API does not prove all other apps revoked access.

## 27. Failure modes and honest logging

| Error/scenario | Common wrong conclusion | What to log and do |
| --- | --- | --- |
| **Collector timeout** | No new events means no access changes. | `SOURCE_UNAVAILABLE` / `INGESTION_LAG`, check cursor. |
| **HTTP 204 from SCIM** | Subject lost all permissions. | `ACKNOWLEDGED`, await readback and tests. |
| **Target API returns 403** | Subject definitely lacks permission. | Separate 403 due to missing connector rights vs. 403 on action test. |
| **SCIM 404** | Account definitely deleted. | Verify tenant/ID, connector rights, target state. |
| **Response timeout after PATCH** | Command did not execute so PATCH again. | `UNKNOWN_RESULT`, GET/readback before retry. |
| **Paginated API drops last page** | No direct grants on unread pages. | `SNAPSHOT_INCOMPLETE`, do not certify. |
| **Nested Groups unexpanded** | User lacks inherited rights. | `COVERAGE_GAP`, investigate effective mapping. |
| **One email collides across two identities** | Pick either identity to join logs. | `IDENTITY_UNRESOLVED`, preserve raw namespaces safely. |
| **Clock skew** | Unexplained target change before request. | Keep `eventAt`/`observedAt`/`ingestedAt` and clock quality. |
| **Compromised producer** | Producer logs are always absolute truth. | Cross-check target state and independent evidence. |
| **Outbox relay retries** | Two event deliveries = two grants. | Deduplicate `eventId`; separate retry metrics. |
| **Approval on stale snapshot** | Retain allows re-grant after Leaver. | `SUPERSEDED_BY_LIFECYCLE`, no re-grant. |
| **Broad Group edit** | Remove one User by deleting the whole Group. | `SCOPE_VIOLATION`, assess blast radius. |
| **Narrowed Permit policy yet old tokens live** | PEP enforced immediately. | `EFFECTIVE_ACCESS_UNKNOWN`/`RESIDUAL`, test API. |
| **PAM session terminated** | All direct admin sessions ended. | Check broker and target sessions independently. |
| **Machine secret rotated** | Old secret stopped working everywhere. | Verify revocation/rollout with owner. |
| **Audit storage full** | Drop logs to keep all admin actions running. | Follow fail-safe policy, alert, and degraded controls. |
| **SIEM connection broken** | Delete local events to save disk. | Durable buffer/retention, controlled recovery ops. |
| **Overdue Access Review** | Auto-Retain rights to close campaign. | `PENDING`/`ESCALATED`, never turn silence into approval. |
| **Security policy changed while event pending** | Use old policy since approval predated it. | Revalidate version at commit when scope/risk requires. |
| **Token/secret found in audit log** | Leave as-is for investigation. | Contain disclosure, rotate if needed, audited redaction controls. |

### "Unknown" must be classified as a real outcome

When a collector lacks permission to read direct ACLs, the result can be:

~~~text
desiredAccess = REVOKED
observedGroup = REMOVED
observedDirectAcl = UNKNOWN (403 connector permission)
effectiveExport = NOT_TESTED
overall = INCOMPLETE
~~~

Never convert this into `SUCCESS` or `DENIED` to meet an SLA. Assign an owner to fix connector permissions/verification paths, or record a bounded residual risk.

## 28. Incident investigation and querying access change logs

A good log store must support **querying by principal, resource, entitlement, actor, time window, and `correlationId`**, while exposing coverage and retention per source.

### Question 1: Who granted GlobalAdmin to Minh?

Logical query:

~~~text
FILTER entitlementRef = "GlobalAdmin"
  AND beneficiaryRef = "IAM:ID-MINH-88"
  AND eventType IN {ACCESS_GRANT_APPLY_REQUESTED, TARGET_STATE_OBSERVED}
  AND time BETWEEN incidentStart AND incidentEnd

JOIN by correlationId/requestId:
    requester
    approver identity and authority
    executor account
    policy/version
    target role binding
    PAM activation
~~~

Investigations do not stop at "service provisioner was the actor," because we must identify **who or which policy authorized the command**.

### Question 2: Which rights does a Leaver retain past the effective timestamp?

~~~text
FOR each authoritative Leaver identity:
    determine businessEffectiveAt
    find all required targets and access paths
    compare desired revoke vs target observed
    join API/PAM/session verification within accepted window
    report verified, residual, partial_failure and unknown
~~~

Distinguish **assigned permissions** from **usable effective permissions**. A role in a database may be hard-denied by lifecycle policy; conversely, an app session may persist despite Group removal.

### Question 3: Was an app role granted out-of-process?

~~~text
TARGET_NATIVE_CHANGE:
    actor = local-admin-88
    operation = ASSIGN_ROLE
    role = ReportExporter

IGA_REQUEST_MATCH:
    none found in trusted time window/correlation

Assessment:
    POTENTIAL_UNAUTHORIZED_CHANGE
    request owner review and target evidence
~~~

**Not finding an IGA approval** could reflect a valid exception workflow or missing collector logs, so investigate before concluding. Still, it is a **major drift signal**.

### Question 4: When was an SoD conflict created?

Reconstruct when a User held **both conflicting capabilities in the same `legalEntity`/tenant** from role grants, group inheritance, policy definitions, and effective access evidence. Identify:

- Which actor/approval added the final capability.
- When the old right should have been revoked upon Mover.
- Whether a time-bound exception with compensating controls existed.
- Whether APIs/resources Permitted an SoD-violating transaction or only a potential conflict existed.
- Whether editing a role definition/policy opened access indirectly.

### Question 5: Why was a grant re-applied after revocation?

Join `requestId`, `sourceVersion`, `idempotencyKey`, and target change audits in causal order. If a Joiner v41 retry arrived after Leaver v43, logs must show the **stale command** and whether the target blocked or re-granted it, rather than showing two contradictory grant/revoke lines.

### Conceptual SQL query (vendor-agnostic)

~~~sql
SELECT
    beneficiary_ref,
    resource_ref,
    entitlement_ref,
    correlation_id,
    event_type,
    source_version,
    occurred_at,
    recorded_at,
    result
FROM access_change_events
WHERE beneficiary_ref = 'IAM:ID-MINH-88'
  AND occurred_at >= :start_time
  AND occurred_at < :end_time
ORDER BY occurred_at, recorded_at, event_id;
~~~

**`ORDER BY` timestamp does not prove strict causality.** Pair with versions, `causationId`, and target operation IDs; account for clock skew, out-of-order arrivals, and late events.

## 29. Metrics for evaluating access change logging quality

| Metric | Practical definition | Interpretation caveat |
| --- | --- | --- |
| **Source coverage** | % of mandatory apps/resources with access change audits. | Blindness on missing targets does not mean zero grants. |
| **Critical-event completeness** | Completeness of grant/revoke/policy-change events from identified sources. | Check cursors/sequences/expected operations, not just counts. |
| **Ingestion lag** | Latency from producer → audit pipeline. | Separate event time and processing time. |
| **Correlation completeness** | How many target changes link to trusted requests/authorities. | Never guess actors by email/time proximity. |
| **Identity resolution success** | How many principals map to stable IAM/workload IDs. | Retain unresolved entries for investigation. |
| **Approval-to-provisioning latency** | Approval to target operation. | Does not mean access is already effective. |
| **Revocation verification latency** | Mandatory revoke milestone to effective-access verification. | Segment by risk tier and scope. |
| **Desired–observed drift** | Which grants/policies differ from IAM requirements. | Includes direct grants and permission mappings. |
| **Residual access after Leaver/Mover** | Access paths still effective past policy cutoffs. | High risk even when approval logs say "complete." |
| **Out-of-band privileged changes** | Admin grants/policies lacking linked valid workflows. | Check emergency/break-glass exceptions. |
| **Stale commands blocked** | Old tasks blocked before re-granting. | High numbers are not purely good news: investigate pipeline. |
| **Retry/duplicate rate** | Rate of event and command retries. | Separate at-least-once delivery from duplicate business actions. |
| **Unverified remediation count** | Revoke decisions sent yet lacking evidence. | Never fold into verified successes. |
| **Audit integrity verification** | Chain/checkpoint/immutable retention checks. | Hashes do not prove producer trustworthiness without reconciliation. |
| **Log leakage detections** | Detections of tokens/secrets in logs. | Assess root cause and containment. |
| **Policy rollout consistency** | Have PEPs/connectors adopted the same policy version? | Version drift causes access diverging from intent. |
| **Audit access/export anomalies** | Unauthorized log reads/exports. | Audit stores must also be protected. |

### KPI analysis example

In one week there are **100 Revoke decisions**: 98 commands reached targets, 93 have full readback, and 82 have verified effective access within mandatory scope. Thus:

- Decision completion may be **100/100** within decision scope.
- Command delivery is **98/100**.
- Target readback coverage is **93/100**.
- Effective revocation verified is **82/100**.

Never quote **98%** to claim "98% of access was safely revoked" while unverified paths remain.

### Logging SLOs must not break availability/safety

For high-risk admin operations, organizations may require durable auditing before commit or an equivalent mechanism. For safety-critical systems and emergency recovery, audit-outage behavior needs a **pre-designed degraded mode**. Never universally force "stop everything on any log error" or "always allow admins unconditionally when logs fail."

## 30. Access change log test matrix

Testing covers **event completeness, semantic accuracy, identity/authority, JML, retries, audit integrity, privacy, and target evidence**. Use authorized test identities, roles, and resources; never grant real production privileges solely to test logs.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| ACL-01 | Role grant request approved and executed. | Request, approval, command, target readback, and verification correlated. |
| ACL-02 | Request DENIED for lacking authority. | Logs actor, beneficiary, reason/policy; creates no grant. |
| ACL-03 | User self-approves access via admin alias. | SoD detects shared IAM identity; actor/approver logged accurately. |
| ACL-04 | User has two differently named local accounts. | Correlates to stable identity; preserves distinct target account refs. |
| ACL-05 | Email recycled for a different employee. | Access change histories of the two people are never merged. |
| ACL-06 | Identical role name in tenants A and B. | Events preserve exact tenant/resource namespace. |
| ACL-07 | Direct `report.export` revoked, Group `report.read` remains. | Logs exact path and action; does not claim all-access revoked. |
| ACL-08 | Role definition updated adding export to many Users. | Records policy/role diff, blast radius, and rollout evidence. |
| ACL-09 | ABAC department shifts Finance → Support. | Records access-affecting attribute change, policy link, effective scope. |
| ACL-10 | Joiner pre-provisioned before `startAt`. | Distinguishes account created from business access activated. |
| ACL-11 | Joiner canceled, old provisioning task retries. | Command superseded, no grant created. |
| ACL-12 | Mover drops old Group yet direct ACL stays. | Logs drift and residual path, not verified. |
| ACL-13 | Mover adds new role forming toxic combination. | Logs SoD rule/decision and blocks or enforces authorized exception. |
| ACL-14 | Leaver disables IdP yet old JWT still Permits. | Logs residual effective access, not yet `VERIFIED`. |
| ACL-15 | Leaver revokes across targets, one app times out. | Parent case `PARTIAL_FAILURE`, child states accurate. |
| ACL-16 | HR event v103 arrives before v101 retry. | Logs historical event, no re-grant from old version. |
| ACL-17 | SCIM PATCH returns HTTP 204. | Logs ACK, awaits target readback/effective checks. |
| ACL-18 | SCIM PATCH times out after target applied. | Readback and idempotent retry; no duplicate grant. |
| ACL-19 | Target GET returns 403 due to missing connector rights. | `UNKNOWN`/`INCOMPLETE`, never claims grant absent. |
| ACL-20 | Target pagination fetches only page one. | Snapshot incomplete and coverage alert raised. |
| ACL-21 | App nested Group mapping differs. | Never infers effective permission from Group name alone. |
| ACL-22 | Target admin grants directly outside IGA. | Native audit/reconciliation flags potential unauthorized change. |
| ACL-23 | PAM JIT eligibility granted then activation expires. | Logs eligibility, activation, and session closure separately. |
| ACL-24 | PAM broker session closes yet direct SSH remains. | Never marks all privileged access revoked. |
| ACL-25 | Emergency account used during central logging outage. | Alternate protected evidence and post-incident reconciliation. |
| ACL-26 | Service principal granted tenant-wide role. | Includes `principalType`, owner, trust/policy, scope, and approval. |
| ACL-27 | Service owner leaves, production bot must continue. | Logs ownership handoff and credential review, no blind deletion. |
| ACL-28 | Private key rotated. | Event contains only `secretRef`/version/outcome, no key bytes. |
| ACL-29 | Producer sends duplicate `eventId`. | Consumer deduplicates and counts delivery retries separately. |
| ACL-30 | Two independent business changes for same beneficiary/role. | Never merged merely due to identical content. |
| ACL-31 | Target UPDATE commits yet event publish fails. | Outbox/durable recovery or alert/reconciliation; no silent log loss. |
| ACL-32 | Event saved before UPDATE rolls back. | No false `GRANTED`; attempt/failed event and accurate state exist. |
| ACL-33 | Collector down, zero events for a day. | Health/ingestion alerts, never claims zero changes. |
| ACL-34 | Old event arrives after revoke recorded. | Historical event does not flip current state. |
| ACL-35 | Target host clock skewed 5 minutes. | Preserves timestamps/source clock, no fake ordering. |
| ACL-36 | Fixing old log after wrong identity mapping found. | Appends correction event, preserves original evidence. |
| ACL-37 | GlobalAdmin attempts deleting audit history. | Access control/immutable storage/integrity alert blocks or detects. |
| ACL-38 | Audit export contains an access token. | Security test FAILS, fix redaction and contain incident. |
| ACL-39 | Auditor scoped to tenant B queries tenant A. | Access control log denies out-of-scope access. |
| ACL-40 | Resource owner picks Revoke on target lacking readback. | Result `UNVERIFIED` with owner/compensating control, not `CERTIFIED`. |
| ACL-41 | Role approval changes while command pending. | Revalidates authority and policy before commit when required. |
| ACL-42 | Stale worker issues old token after Leaver. | Logs source, version, and action; detects unauthorized re-grant. |
| ACL-43 | ABAC object changes classification. | Logs policy-impacting resource attribute update and affected scope. |
| ACL-44 | Same event traverses two collectors. | Deduplicated by event identity/provenance, no double count. |
| ACL-45 | Retention ends under valid legal hold. | Preserves relevant scope per policy, audits hold lifecycle. |
| ACL-46 | Legal hold expires. | Applies authorized retention/deletion, logs action without payload. |
| ACL-47 | API denies yet data mutated prior to authorization. | FAIL: unauthorized side effect, audit linked to incident. |
| ACL-48 | Event says grant revoked, positive API still serves docs. | Detects desired–observed–effective inconsistency. |
| ACL-49 | Source event misses required schema field. | Quarantines/validates and flags missing source, no guessed defaults. |
| ACL-50 | New schema version adds optional field. | Old consumers keep core fields and accurate semantics. |

### Given–When–Then

~~~gherkin
Feature: Access changes are traceable and verifiable across IAM lifecycle

  Scenario: A mover's obsolete grant is removed and verified
    Given a trusted HR event moves Lan from Finance to Support
    And Lan has an app-local ReportExporter grant
    When the approved revoke workflow runs
    Then access change events identify the HR source and beneficiary
    And the target operation and readback are correlated
    And the case is not marked verified before required effective checks

  Scenario: An old Joiner command cannot restore access after Leaver
    Given a Joiner role assignment was queued at source version 41
    And a newer Leaver event was committed at source version 43
    When the old provisioning command retries
    Then no new usable entitlement is granted
    And an audit event records that the command was superseded

  Scenario: A target timeout does not prove a successful revoke
    Given an access revoke command was sent to a SaaS target
    When the connector times out before seeing the result
    Then the event records an unknown outcome
    And target readback or controlled retry is required
    And no verified-revoked assertion is produced without evidence

  Scenario: A native target administrator bypasses the access workflow
    Given an application supports direct role assignment
    And a privileged role is assigned outside the IGA workflow
    When the target-native audit collector or reconciliation detects it
    Then a potential unauthorized access change finding is created
    And the actual actor and target grant are preserved for review

  Scenario: A delivery retry does not create duplicate business changes
    Given an event was committed with eventId EVT-77
    When the collector receives EVT-77 twice
    Then the business event is represented only once in derived views
    And duplicate delivery telemetry may still be counted separately

  Scenario: A certificate key rotation does not leak the key into logs
    Given a workload credential rotation is authorized
    When the new credential is issued and activated
    Then access change events record safe credential references and outcomes
    And no plaintext secret or private key is included in the audit payload

  Scenario: Missing audit sources are not interpreted as clean access
    Given a required SaaS access API fails to return all pages
    When the access change reconciler evaluates an offboarding case
    Then the case is marked incomplete or partially verified
    And missing access paths and accountable owners are recorded
~~~

### Target actions must be tested

A 200/204 response or a prematurely emitted `ACCESS_REVOKE_VERIFIED` event does not prove actual access is gone. In safe tests, verify target state and **action executability in proper context**; if an API returns Deny yet produces an unauthorized side effect, the test still **FAILS**.

## 31. Practice scenarios

### Scenario A — Who granted the admin role?

**Context:** SIEM detects the `CloudAdmin` role assigned to Minh. The only log lists actor `provisioning-worker`.

**Question:** Can you conclude the bot decided to grant access on its own?

**Hint:** No. Link **request, approval, HR/IGA source, authority, `ruleId`, executor, and target evidence**. The bot may merely be executing an approval—or running a stale/invalid command.

### Scenario B — Revoke approved yet app still exports

**Context:** Reviewer selects Revoke for Lan, IGA displays Completed, yet Finance API still permits `report.export`.

**Question:** Which log layers are missing?

**Hint:** Missing **target readback, app-local access paths, and effective authorization verification**. Decision completed is not entitlement revoked.

### Scenario C — Two accounts for one person

**Context:** A person requests access using a normal account and approves using an admin account. Logs record two different emails.

**Question:** Why is that insufficient to prove independent approval?

**Hint:** Require IAM identity correlation across accounts and SoD rules; two accounts do not automatically equal two people.

### Scenario D — ABAC policy changed with no User grant events

**Context:** Policy shifts from Finance-only export to Finance and Support export. No new Group assignments occur.

**Question:** Does the access change log need to record this?

**Hint:** Yes. This is a **policy-level access change** capable of opening access to a set of subjects; capture before/after policy, owner, approval, scope, effective time, and rollout/tests.

### Scenario E — Leaver yet PAT remains

**Context:** A departed employee's IdP shows Disabled and SCIM shows User inactive, yet a developer portal PAT still calls APIs.

**Question:** Can offboarding be reported as verified?

**Hint:** Not within scope requiring PAT revocation. The audit case must record the active PAT path, owner, remediation, and tests; never collapse "IdP disabled" into "all access gone."

### Scenario F — Outbox relay sends an event twice

**Context:** Relay publishes `EVT-77`, loses acknowledgment, and republishes. The consumer fires two malicious-grant alerts.

**Question:** Where should the fix go?

**Hint:** Generate stable `eventId`s and make consumers idempotent; separate **duplicate transport delivery** from **distinct access changes**. Do not drop legitimate second grants carrying different `eventId`s.

### Scenario G — Logs lack a real actor

**Context:** Every role change on SaaS shows actor `integration-bot`; target logs lack an IGA `requestId`.

**Question:** Is this enough for forensic attribution?

**Hint:** Not yet. Correlate bot `commandId` with initiating authority/approvers and source logs, while collecting target-native audits for direct edits.

### Scenario H — Late event arriving after Leaver

**Context:** HR v60 Leaver, then the queue redelivers v58 Joiner; the producer logs v58 with a newer `ingestedAt`.

**Question:** Should v58 be treated as the latest state?

**Hint:** No. Separate `sourceVersion`, `businessEffectiveAt`, and `receivedAt`; retain the old event as history without activating grants.

### Scenario I — Admin edits/deletes audit logs

**Context:** An admin has privileges to edit IAM policies and delete log files on the same server.

**Question:** How can evidence trustworthiness be improved?

**Hint:** Separate admin duties, use durable/immutable or tamper-evident stores with independent checkpoints, monitor logging configuration changes, and periodically verify integrity.

### Scenario J — SCIM timeout while command may have applied

**Context:** SCIM PATCH member removal times out; the bot immediately retries by overwriting the entire Group from an old snapshot.

**Question:** What are the two risks?

**Hint:** Initial result is **unknown**; blind retries can overwrite someone else's newer membership. Require readback, idempotency, narrow PATCHes/version guards where supported, and explicit retry outcome audits.

### Scenario K — SIEM misses events yet reports zero changes

**Context:** A SaaS collector gets 403 and fails to pull events for 12 hours. The dashboard reports "0 privileged changes."

**Question:** Is that conclusion trustworthy?

**Hint:** No. Report `SOURCE_UNAVAILABLE`/`INGESTION_GAP` and trigger collector health alerts; never treat missing data as proof of zero permission changes.

### Scenario L — Bot secret rotated

**Context:** A bot's production credential is rotated. A developer suggests logging both old and new tokens for easy reconciliation.

**Question:** Should raw tokens be logged?

**Hint:** No. Store `secretRef`, key version, issuer/audience if needed, rotation/revocation status, owner, and evidence reference; protect logs from leakage.

### Scenario M — Break-glass during log pipeline failure

**Context:** A SEV-1 incident knocks out IdP/SIEM; an admin must use a recovery account to repair trust.

**Question:** Must an access change log still be kept?

**Hint:** Yes, via **approved alternate protected audit/degraded-mode**, reconciled after recovery. Never promise online SIEM logged everything while down.

### Scenario N — Reviewer decides Revoke while admin session stays open

**Context:** IAM/PAM marks privileged eligibility revoked, yet an already-issued cloud admin token keeps working.

**Question:** Which event is missing?

**Hint:** Missing or incomplete **session/token revocation verification**. Record effective access boundaries, usability state, and verification timestamp.

### Scenario O — Post-audit discovers role granted to wrong tenant

**Context:** Access approval specified tenant A, yet the target command updated tenant B due to a `resourceRef` mapping bug.

**Question:** How must the audit help?

**Hint:** Retain **requested/approved `resourceRef`**, actual target ID/tenant, before/after, actor/command, error, and correction evidence. Contain the wrong grant without silently rewriting history to look right.

### Scenario P — Resource review misses local grants

**Context:** Access review pulls only IdP Groups; SaaS direct ACLs lack a connector, so reports claim everyone is certified.

**Question:** What limitation must the access change log declare?

**Hint:** Include **coverage metadata, unresolved access paths, and source completeness**. Never infer "cleanly reviewed" when target-native changes are unknown.

## 32. Common mistakes

1. **Logging access changes as a single "User updated" line.** Loses entitlement/path/resource and before/after.
2. **Confusing actor with beneficiary.** Provisioning bot gets treated as requester or recipient.
3. **Using email to link all accounts.** Easily merges people, tenants, and services.
4. **Recording "Approved" as "Granted."** Decision and execution are distinct stages.
5. **Treating SCIM 204 as "Revoked everywhere."** App-local ACLs, tokens, and sessions persist.
6. **Pulling logs only from IGA.** Misses direct changes in SaaS, cloud IAM, and database ACLs.
7. **Logging memberships without role/policy definitions.** One role edit can open access for many users.
8. **Omitting `effectiveAt`/`sourceVersion`.** Hard to catch stale grants after Mover/Leaver.
9. **Using `ingestedAt` as business time.** Collector lag distorts timelines.
10. **Missing `correlationId` or `causationId`.** Cannot trace requests to targets.
11. **Conflating duplicate transports with duplicate business actions.** Breaks KPIs and alerts.
12. **Ignoring failures between business commit and audit publish.** Permissions change without evidence.
13. **Trusting a compromised log source as sole truth.** False facts get stored immutably.
14. **Letting admins edit/delete their own audit logs.** Prevents independent investigation.
15. **Logging raw access tokens, refresh tokens, or secrets.** Turns audits into stealable secret caches.
16. **Copying entire SCIM Users into events.** Excess PII and compliance exposure.
17. **Ignoring service/workload identities.** Bots get production roles out-of-process undetected.
18. **Ignoring paginated API completeness.** Partial snapshots get misread as empty grant sets.
19. **Mislabeling before/after types.** Confuses `desiredAfter` with `observedAfter`.
20. **Omitting policy version.** Cannot reconstruct why access was allowed historically.
21. **Disabling auditing during incidents.** Destroys trails of sensitive changes.
22. **Failing to audit log reads/exports.** Unauthorized viewers inspect privilege structures.
23. **Declaring "verified" without stating scope.** One API Deny gets generalized to every system.
24. **Omitting correction events.** History gets silently edited, breaking integrity.
25. **Closing cases while `PARTIAL_FAILURE` remains.** Hides real residual access.
26. **Equating absence of events with absence of changes.** Broken collectors also produce silence.

## 33. Self-check questions

**1. What question does an access change log answer?**

It records **which access was requested, approved, executed, observed, and verified as changed**, by whom, for whom, on which resource/scope, under which policy and evidence.

**2. Is an access change log the same as an authentication log?**

No. Authentication logs record authentication/sign-in events; access change logs record modifications to permissions, roles, Groups, policies, trusts, or entitlements.

**3. Why separate actor, beneficiary, and approver?**

Because technical executors, access recipients, and authorizing approvers can differ; separation is needed for attribution, approvals, and SoD.

**4. Does an `ACCESS_CHANGE_APPROVED` event prove a role exists at the target?**

No. Provisioning outcomes, target readback, and—within risk scope—effective authorization verification are needed.

**5. Does SCIM PATCH 204 guarantee all sessions/tokens lost access?**

No. SCIM updates account/Group objects per target capability; it does not inherently revoke app cookies, PATs, JWTs, or all direct grants.

**6. What should before/after in access change logs capture?**

Entitlement/grant/path/resource and relevant states, clearly stating which values are **desired** and which are **observed**; avoid mistaking intended states for verified ones.

**7. Why are tenant and resource namespaces needed?**

Because identical role or User IDs can exist across systems/tenants. Dropping namespaces causes wrong logs and revoking the wrong subject.

**8. Is changing permissions on a role definition an access change even if nobody is newly assigned the role?**

Potentially yes. Current role holders immediately gain broader or narrower rights when the role/policy changes, without any membership events.

**9. Can ABAC change permissions when only `department` changes?**

Yes. PDPs may Permit/Deny based on department/resource attributes; log access-affecting attribute changes, policy versions, and affected scope.

**10. What does JML `sourceVersion` support?**

Helps identify stale events/jobs and prevent re-granting access after Mover/Leaver; understand which source owns the version and its `effectiveAt`.

**11. Why are `eventId` and `commandId` not the same?**

One command can generate multiple stage events, and one event can be delivered multiple times. Event ID identifies the record; command ID identifies the provisioning operation.

**12. How do you distinguish a retry delivery from a legitimate second grant?**

By `eventId`/provenance and business request/command identity; never deduplicate solely because two events share a User, role, and nearby timestamps.

**13. What does transactional outbox solve?**

Reduces the risk that **business changes commit while audit events fail to save/publish** when a local transaction stores both change and outbox together. It does not guarantee end-to-end exactly-once across target SaaS or consumers.

**14. Why store `occurredAt`, `recordedAt`, and `effectiveAt` separately?**

Because business event time, log write time, and effective access time can differ, especially under slow queues or clock skew.

**15. Does a hash chain prove logs cannot be forged?**

Not alone. Producer protection, checkpoints/trust anchors, storage permissions, retention, verification authority, and independent source reconciliation are needed.

**16. Which secrets must never appear in audit logs?**

Passwords, raw access/refresh tokens, session cookies, private keys, MFA seeds/recovery codes, API keys, and unnecessary sensitive data.

**17. If SIEM receives zero events for a day, does that prove zero permissions were granted?**

No. Collectors or sources may be down; check event completeness, health, ingestion lag, and native target audits.

**18. Why must Leavers also log token/session status?**

Because IdP disablement and Group removal may leave app sessions, PATs, JWTs, or privileged sessions active; residual access must be observed and handled.

**19. When a service owner leaves, should all their bots be deleted immediately?**

No. Revoke personal access, transfer service ownership, rotate impacted credentials, and retain valid workloads per policy.

**20. What indicates a Revoke decision has been verified?**

Within **mandatory access paths and actions**, target readback/access tests prove the grant is absent or the action is Denied per policy. Unchecked paths must carry `UNKNOWN`/`PARTIAL_FAILURE`.

**21. How do access review logs and access change logs relate?**

Access reviews record keep/reduce/revoke decisions on snapshots; access change logs connect those decisions to **remediation and target/effective verification**.

**22. How are direct grants outside IGA detected?**

Collect target-native audit events or run periodic reconciliation, compare against authorized requests/approvals, and flag potential unauthorized changes for review.

**23. Why not treat the most recently arrived event as the latest state?**

Because old retries can arrive late, and event time differs from processing time; rely on `sourceVersion`, causation, `effectiveAt`, and authority.

**24. Provisioning can succeed while logging fails; what should be done?**

Use durable audits/outboxes where possible, fallbacks and alerts, target reconciliation, and classify gaps rather than hiding them; sensitive policies may require audit persistence prior to commit.

**25. Why must access to audit logs themselves be audited?**

Because logs contain sensitive information about staff, roles, and resources; unauthorized reads or exports cause leaks and aid attacks.

## 34. Access change log design and acceptance checklist

### 34.1. Business model

| Check | Acceptance criterion |
| --- | --- |
| **Access change definition** | Covers direct grants, Groups/roles, policies, trusts, and effective access-affecting attribute changes within scope. |
| **Actor and beneficiary** | Separate identities, preventing confusion between command sender and permission recipient. |
| **Approval/SoD** | Captures authority/approver/policy/version and detects self-approvals. |
| **Resource/tenant** | Uses stable namespaced IDs, scopes, environments, and access paths. |
| **Before/after** | Distinguishes desired vs. observed without swapping states. |
| **JML** | Attaches `sourceVersion`/`effectiveAt`, blocks stale grants, and measures residual access. |
| **Machine identities** | Tracks `principalType`, workload owner/trust, without demanding HR records for bots. |

### 34.2. Engineering and operations

| Check | Acceptance criterion |
| --- | --- |
| **Schema and provenance** | Complete `eventId`, `eventType`, source, `schemaVersion`, actor, beneficiary, `sourceVersion`. |
| **Correlation** | Traces request → approval → command → target readback → verification by ID. |
| **Durability** | Outbox/durable buffers/recovery or equivalent reliability design. |
| **Idempotency** | Retries/duplicate deliveries do not skew grant counts or business events. |
| **Ordering** | Late arrivals do not reverse current lifecycle/permission state. |
| **Completeness** | Monitors collectors, pagination, permissions, checkpoints, and ingestion gaps. |
| **Integrity** | Storage/retention permissions, anti-tamper, and checkpoints/independent verification per risk. |
| **Privacy** | Allowlists/redaction, zero leaked secrets/tokens, retention, and least privilege. |
| **Access controls** | SIEM/audit store enforces read/export permissions, SoD, and separate access logging. |
| **Target evidence** | Never conflates ACKs/HTTP responses with observed/effective access. |
| **Reconciliation** | Reports desired–observed–effective with `UNKNOWN`/`PARTIAL_FAILURE`. |
| **Incident response** | Sensitive alerts and fallback logging paths when a source fails. |
| **Reporting** | KPIs declare denominators, scope coverage, and timestamps. |

### 34.3. End-to-end acceptance example

~~~text
Case: HR Mover Lan Finance -> Support

ACCEPT if:
  1. HR event carries identityId, effectiveAt, and sourceVersion.
  2. Access change log creates requestId and correlationId.
  3. Old Finance grant and new Support grant have clear paths/scopes.
  4. SoD check evaluates old rights, new rights, and policy version.
  5. Connector commands carry idempotencyKey and targetOperationId.
  6. Target ACK and readback are logged separately.
  7. Unchecked app-local ACLs or access paths are marked UNKNOWN.
  8. Effective test in scope shows Finance export Denied.
  9. Old command retries do not re-grant FinanceExporter.
  10. Audit records contain no secrets/tokens and have integrity controls.
  11. Report states verifiedAt, residual paths, owner, and SLA.
~~~

If any mandatory condition fails, the workflow may still be **partially** complete, yet audit results must not claim `ACCESS_CHANGE_VERIFIED` across the whole scope.

## 35. Summary of a sound model

A trustworthy **access change log** answers four layers of questions:

~~~text
WHY?
    HR lifecycle event, business request, policy, approval, exception

WHO/WHAT?
    actor, beneficiary, target principal, entitlement, resource,
    tenant, access path, before/desiredAfter

HOW?
    connector command, idempotency key, target operation,
    versions, timestamps, native audit events

DID IT REALLY CHANGE?
    target readback, effective access check, coverage,
    residual sessions/tokens, verification result and owner
~~~

Logging a single **"Access updated"** event cannot be turned into audit assurance merely by adding a timestamp. Conversely, when systems hold **accurate IDs for subjects and paths, traceable causality, durable records, separated execution outcomes, and scoped verification**, logs support both security investigations and IAM governance quality.

## Key Takeaways

- **Access change logs** record **access changes, reasons, actor/beneficiary/approver, resources, entitlements, policies, and outcomes**, distinct from authentication, activity, and authorization decision logs.
- Separate **requested → approved → desired → provisioned/observed → effective verified**. An approval, SCIM 204 command, or IdP disable **does not by itself prove rights and tokens/sessions are gone**.
- **Joiner** requires logging pre-provisioning and `startAt`; **Mover** requires old/new rights and SoD; **Leaver** requires each revocation path, target outcome, residual access, and blocked stale tasks. Never let old approvals re-grant against lifecycle state.
- **IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM, service accounts, machine identities, and application-native ACLs** supply different entitlement/evidence sources. Never infer rights solely from Groups or a single connector.
- Use `eventId`, `correlationId`, `causationId`, `commandId`, stable identity/resource refs, `sourceVersion`, `effectiveAt`, and `observedAt` to reconstruct causes and avoid duplicate/out-of-order pitfalls.
- Logs require **durable ingestion/outboxes or equivalent mechanisms, tamper-resistant audit storage, least-privilege access, completeness checks, redaction, and proper retention**; strictly avoid turning SIEM into a cache of raw secrets/tokens.
- **Desired–observed–effective reconciliation, target readbacks, scoped permission checks, privileged-change alerting, and transparent `UNKNOWN`/`PARTIAL_FAILURE` states** form the foundation for detecting drift, tracing accountability, and reducing residual access across the IAM identity lifecycle.
