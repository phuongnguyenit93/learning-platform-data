# Access Grant and Revoke Flows in IAM

> **Chapter:** IAM Lifecycle Summary  
> **Scope:** Identity lifecycle management (Identity and Access Management, IAM) under the **Joiner–Mover–Leaver** model, from verification, account creation, access granting, role changes, and reviews to revocation. This lesson focuses on coordinating IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing to reduce residual access.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe each step in the **request → verification → access decision → approval → execution → reconciliation → audit** flow.
2. Distinguish **desired access** from **actual effective access**, finding permissions coming from groups, roles, direct ACLs, tokens, or secondary accounts.
3. Design least-privilege access grants based on roles/attributes, with an owner, purpose, approval, and expiration.
4. Build access revocation for Mover, Leaver, expired grants, access reviews, and urgent security incidents.
5. Explain why locking the IdP/SSO or removing one group is insufficient to prove access in a target application is gone.
6. Handle synchronization errors and out-of-order events, and store sufficient evidence proving grant/revoke completion.

**Central question:** *Who is allowed to do what on which resource, why, authorized by whom, until when, and where is the evidence proving the access was granted or revoked properly?*

**Grant** creates the capability to perform an approved action. **Revoke** removes that capability when the justification expires. Every grant path must have a corresponding revocation mechanism and a method to verify the outcome.

## 2. Components of an Access Right

A request to "give a user access to an application" can involve multiple objects:

| Component | Meaning | Example |
| --- | --- | --- |
| **Identity** | The subject's identity within the organization | Employee ID EMP-2104 |
| **Account** | Object in the IdP or each application | CRM account, repository user |
| **Credential** | Proof used for authentication | Passkey, password, SSH key, certificate |
| **Session/token** | Issued login/authorization grant | Browser session, refresh token, PAT |
| **Role/group** | Set of permissions by job or group | Support-Agent, Finance-Viewer |
| **Entitlement** | Specific permission on a resource | tickets:update, reports:export |
| **Resource** | Object needing protection | Ticket, customer data, bucket |
| **Policy** | Rules governing access conditions | RBAC, ABAC, MFA, trusted device |
| **Grant source** | Path producing effective access | IdP group, app role, direct ACL, key |
| **Owner** | Person/group responsible for approval | Data owner, application owner, manager |

**Authentication** verifies *who the subject is*; **authorization** decides *what the subject is allowed to do*. SSO supports federated authentication, while SCIM supports user/group provisioning at target systems. Success of one flow must not be used to infer completion of the other.

### 2.1. Desired Access Differs from Actual Effective Access

Notation:

- **D (desired)**: set of permissions allowed by policy and approvals at the evaluation time.
- **A (actual/effective)**: set of permissions actually effective in the application after evaluating all grant sources and conditions.

~~~text
grantCandidates  = D - A     # Missing valid permissions
revokeCandidates = A - D     # Effective permissions no longer justified
keep             = A ∩ D     # Permissions to retain
~~~

This is the **target** calculation, not an API operation. One permission can originate from multiple sources; to truly revoke it, every path still granting that permission must be addressed. Likewise, having a role present does not necessarily mean an action is executable, because the target system may enforce **deny**, ABAC conditions, or contextual policies.

### 2.2. One Permission Can Have Multiple Grant Paths

~~~mermaid
flowchart LR
    U["Subject EMP-2104"] --> G1["IdP Group: Support"]
    U --> G2["App Group: Data-Exporters"]
    U --> D["Direct grant: reports:export"]
    G1 --> R1["tickets:read"]
    G2 --> R2["reports:export"]
    D --> R2
    R2 --> X["Data export capability"]
~~~

When removing the Data-Exporters group, the direct grant can still allow the user to export data. **Successfully removing a membership** proves an operation occurred; **successfully revoking access** requires proving the user no longer has any valid access path.

## 3. General Grant and Revoke Flow

~~~mermaid
flowchart TD
    E["Request / JML event / expiry schedule / review outcome"] --> V{"Verify source, identity, purpose, timing"}
    V -->|Invalid| REJ["Reject, enrich data, or record exception"]
    V -->|Valid| P["Compute desired permission state"]
    P --> A{"Approval / SoD check needed?"}
    A -->|Yes| REVIEW["Owner / data owner decides"]
    REVIEW -->|Deny| REJ
    REVIEW -->|Allow| PLAN["Plan changes per target system"]
    A -->|No| PLAN
    PLAN --> APPLY["Execute: IdP, SCIM/API, ACL, token, session"]
    APPLY --> VERIFY["Read back effective access at each target"]
    VERIFY --> M{"Matches target state?"}
    M -->|Yes| DONE["Store evidence and close workflow"]
    M -->|No| FIX["Bounded retry / escalation / reconciliation"]
    FIX --> VERIFY
~~~

Six stages must be kept distinct:

1. **Trigger:** clearly record who requested or which source event requires access to change.
2. **Verification:** check the subject, authoritative source, effective timestamp, account mapping, and business data.
3. **Decision:** compute valid permissions by role/attributes, approve privileges, and check Segregation of Duties.
4. **Execution:** apply changes in the IdP, applications, cloud, ACLs, credentials, and sessions within actual scope.
5. **Reconciliation:** read back effective access; distinguish command dispatch results from final state.
6. **Audit:** store decision origin, approver, action, outcome, exceptions, and timestamps.

### 3.1. Inputs of a Grant/Revoke Request

~~~yaml
requestId: ACCESS-2026-00482
subjectId: EMP-2104
resourceId: crm-production
entitlementId: tickets:update
operation: GRANT
reason: "Handle support team tickets"
requestedBy: EMP-2104
businessOwner: EMP-0088
effectiveAt: "2026-11-23T09:00:00+07:00"
expiresAt: "2026-12-23T18:00:00+07:00"
sourceEventId: HR-2026-0211
~~~

This is **illustrative sample data**, not a SCIM schema or mandatory standard. Depending on the access type, include sensitivity tier, target system, dev/test/prod environment, approver, policy version, and approval trail. For temporary grants, expiration must actually trigger **revocation**, not merely a note.

| Field | Control Purpose |
| --- | --- |
| requestId / sourceEventId | Deduplication and source traceability |
| subjectId | Bind to the exact person or workload; avoid relying on mutable email |
| resourceId / entitlementId | Know the exact permission and resource scope |
| operation | Distinguish GRANT from REVOKE |
| reason / requestedBy / businessOwner | Accountability for purpose and ownership |
| effectiveAt / expiresAt | Control start and end timestamps |
| sourceVersion / policyVersion | Prevent stale events from overwriting newer policy |

## 4. Grant Flow: Getting It Right From the Request

### 4.1. Intake and Need Verification

Before opening access:

1. Confirm the subject exists, identity is verified, and organizational relationship remains valid.
2. Specify **action**, **resource**, **environment**, **data scope**, **purpose**, **start date**, and **expiration date**.
3. Check what permissions the user already holds, which accounts exist, and whether a duplicate request exists.
4. Identify the manager, sponsor, or owner who must approve; contractors require contract end dates and an accountable person.
5. Separate pre-hire account preparation from the moment real data access is permitted.

For example, a request for "CRM admin" is vague. A clearer request is "update Support team tickets in project X from Dec 1 to Dec 31", allowing policy to assign a narrower role.

### 4.2. Computing Permissions via RBAC and ABAC

**RBAC** assigns permission sets via roles; **ABAC** evaluates subject, resource, action, and context attributes. They can be combined:

~~~text
role Support-Agent:
  allow tickets:read
  allow tickets:update

access condition:
  subject.employmentStatus == "active"
  AND subject.department == "Support"
  AND resource.environment == "production"
  AND device.trusted == true

temporary exception:
  entitlement = customers:export
  approvedBy = DataOwner
  expiresAt = request.expiresAt
~~~

The snippet above is **policy pseudocode**, not product syntax. ABAC only protects access if attributes update promptly and are evaluated by the app at the right time. Never assume that because HRIS updated a status, every resource automatically blocks access.

**Design rules** include: least privilege, need to know, default deny, Segregation of Duties (SoD) checks, independent approval for sensitive permissions, and automatic termination of temporary access.

### 4.3. Approving with the Right Person and Risk Level

| Request Type | Approver or Decision Mechanism | Controls |
| --- | --- | --- |
| Baseline role-based access | Approved role policy; verify HR attributes | Accurate position, status, and role catalog |
| Sensitive data, data export | Data owner/application owner | Purpose, scope, duration, and logging |
| Production administrative access | System owner and control party per policy | MFA, SoD, duration, session monitoring |
| Contractor/partner | Internal sponsor and resource owner | Contract, scope, expiry |
| Emergency access | Authorized break-glass procedure | Logging, alerts, post-use review |

**Approved does not mean provisioned.** Request status must distinguish approval decision, effective time, target-system action, and verification result. A requester must not by default self-approve high-risk access.

### 4.4. Execution at Each Target System

- **IdP:** create or update identity, account, groups, status, and MFA per policy.
- **SCIM/API:** provision users/groups and entitlements in supported SaaS; store linkage between `subjectId` and `appUserId`.
- **Dedicated APIs:** grant cloud roles, repository permissions, database grants, and resource shares outside SCIM scope.
- **Manual tasks:** create a task for the app owner, recording assignee, deadline, outcome, and evidence.
- **PAM/JIT:** for administrative privileges, prefer short-lived sessions or permissions over standing privileges if supported.

Do not collapse all applications into a single "enable SSO" action. SSO governs federated authentication; a SaaS app may maintain separate roles and tokens. If an app has no account yet, provisioning may be required before SSO works; if an account exists, roles must still be verified accurately.

### 4.5. Post-Grant Verification

A workflow is only considered complete when evidence shows:

- User/account at the target system matches the approved subject.
- Roles, groups, and direct grants produce the **exact effective permissions** needed.
- No unrequested privileges or unresolved SoD conflicts exist.
- MFA, ABAC conditions, and effective timing are enforced where required.
- Time-bound grants are tracked for auto-revocation or have an appropriate TTL applied.
- The app returns verification status; errors or pending syncs are tracked.

**HTTP 200** from a connector may only indicate the request was accepted, especially with asynchronous sync. Read back accounts/entitlements from the target and mark **COMPLETED** only when end criteria are truly met.

## 5. Revoke Flow: From Lost Justification to Lost Access Capability

Triggers for revocation:

| Source | Example | What Must Be Ensured |
| --- | --- | --- |
| **Mover** | Transfer from Support to Finance | Remove invalid permissions; prevent privilege accumulation |
| **Leaver** | Resignation/contract end | Disable all access paths tied to the terminated relationship |
| **Expired access** | Temporary export right past due date | System enforces expiry; verify access is gone |
| **Access review** | Owner rejects existing permission | Turn review decision into actual revocation |
| **Security incident** | Compromised credential, suspected breach | Fast block, revoke/rotate, preserve evidence |
| **Policy change** | Role narrowed; SoD conflict found | Sync new target permissions |
| **Workload retirement** | Pipeline decommissioned | Revoke roles, keys, tokens, and trust no longer needed |

### 5.1. Defining Scope Before Revoking

Revocation can target **one permission**, **one role**, **one account**, **one session**, or **all access paths** of a subject. A Mover typically removes only old permissions, whereas a Leaver requires inventorying all target systems and credentials.

| Target | Possible Actions Needed | Verification |
| --- | --- | --- |
| IdP groups/roles | Remove memberships, update attributes | Query memberships and effective access |
| Roles/ACLs in SaaS | Remove direct grants, update groups, disable account if appropriate | Account state and entitlements |
| Tokens and keys | Revoke PATs, API keys, SSH keys, certificates, or rotate exposed secrets | Tokens/keys no longer accepted |
| Open sessions | Revoke sessions/refresh tokens if app supports it; check TTL | Session state and access paths |
| Local/secondary accounts | Disable or remove permissions per scope | Account can no longer access out of policy |
| VPN/devices | Revoke remote access and device certificates per policy | Associated access channels blocked |
| Owned resources | Hand over dashboards, repos, data, and automations | New owner confirms and data retained per rules |

Especially during incident or Leaver revocation, **locking the IdP does not guarantee an app auto-revokes PATs/API keys**. Non-SSO login paths must be inventoried and target systems queried.

### 5.2. Recalculating Target Access and Execution Order

~~~text
actualBefore = {tickets:read, tickets:update, customers:export}
desiredAfterMover = {finance:reports:read}

revoke = {tickets:read, tickets:update, customers:export}
grant  = {finance:reports:read}
~~~

If two permission sets conflict under SoD, choose a risk-reducing order, potentially revoking old permissions before granting new ones. If handover requires temporarily holding both roles, an exception must have a justification, owner, scope limit, and expiration date. For urgent Leavers, priority is typically **blocking new access and high-risk credentials immediately**, then revoking remaining apps and verifying.

### 5.3. Executing Revoke and Verifying

~~~mermaid
sequenceDiagram
    participant SRC as HR / Review / Security
    participant IAM as IAM Workflow
    participant IDP as IdP
    participant APP as App / SaaS
    participant KEY as Token / Session / Key
    participant AUD as Audit / Owner
    SRC->>IAM: Verified revocation event
    IAM->>IAM: Compute target access and grant paths
    IAM->>IDP: Disable/remove groups if needed
    IAM->>APP: Revoke role/ACL or disable account
    IAM->>KEY: Revoke/rotate credentials, close sessions if supported
    IDP-->>IAM: Response
    APP-->>IAM: Response
    KEY-->>IAM: Response
    IAM->>APP: Read back account and effective access
    IAM->>KEY: Verify independent access paths
    IAM->>AUD: Evidence and open exceptions
~~~

Completion criteria for **revoke**:

1. Determine target permissions based on policy and timing.
2. Remove or disable invalid grant paths in scope, including direct app grants and independent tokens.
3. Read back actual state/entitlements; verify sessions and credentials within target system capabilities.
4. Remaining effective permissions are justified; exceptions are managed with an owner and deadline.
5. Store evidence, timestamps, and target systems. Do not mark complete while critical systems remain unknown or failed.

**Revoking access does not equal deleting data.** Inactive accounts or assets may need to be retained for retention policies, handover, and legal requirements. Permanent deletion is a separate data governance step.

## 6. Grant and Revoke Across Joiner–Mover–Leaver

| JML Branch | Trigger | Grant Flow | Revoke Flow | Required Evidence |
| --- | --- | --- | --- | --- |
| **Joiner** | HR/sponsor verifies new person and start date | Create identity, accounts, baseline access, MFA; privileges only if approved | Remove misprovisioned grants or unneeded prep access | Account matches subject, right roles, right effective milestone |
| **Mover** | Role, department, project, or manager changes | Grant valid new roles/scope | Remove groups, ACLs, roles, and credentials tied to old duties | No residual old access; no SoD violations |
| **Leaver** | Relationship end or urgent termination decision | Usually no new grants; controlled handover workflow if any | Lock IdP/apps, groups, tokens, keys, sessions, and independent paths | Actual state shows access lost, assets handed over, exceptions managed |

### 6.1. Joiner: Granting Before and After the Start Date

HR may send events prior to the start date so IT can prepare equipment and accounts. The workflow must separate **pre-creation** from **permitting access**: accounts may exist in a deactivated state, or hold only an allowed pre-hire scope. On the effective date, verify conditions and enable approved access.

If the source cancels onboarding before the start date, a **cancel provisioning** branch must remove or disable prepared accounts, revoke test credentials, and verify no early permissions remain. Do not let a cancelled Joiner account become an orphan account.

### 6.2. Mover: Revocation Is Half the Mandate

When someone moves from Support to Finance, the workflow cannot simply add the Finance role. It must:

1. Read current effective permissions across relevant systems.
2. Compute target permissions from the new role and attributes.
3. Determine old permissions to revoke and new permissions to grant; check SoD.
4. Plan the transition with an effective date; manage time-bound handover exceptions.
5. Execute and read back permissions per app, including direct grants and sessions/tokens if applicable.

If a process only updates the HRIS or IdP groups without querying direct grants inside applications, there is no basis to claim Mover cleaned up old access.

### 6.3. Leaver: Controlled Cutoff and Handover

Distinguish **planned Leaver** from **urgent revocation**. Scheduled cases must trigger at the exact effective time with clear timezone handling. Urgent cases require risk-appropriate blocking under authorized procedures and immediate reporting if targets cannot confirm yet.

After locking federated login, still inspect:

- Sessions issued by SaaS or internal apps.
- API keys, PATs, SSH keys, certificates, refresh tokens, VPN, and device credentials.
- Local accounts, secondary accounts, direct grants, cloud roles, and nested groups.
- Automations using personal tokens; dashboards, workflows, repos, and data needing ownership transfer.
- Data retention or evidence preservation obligations without keeping accounts in an accessible state.

## 7. Roles of IdP, SSO, SCIM, RBAC/ABAC, and IGA

| Component | Supports Granting | Supports Revocation | Limits to Check |
| --- | --- | --- | --- |
| **IdP** | Identity, status, groups, MFA, sign-in policies | Disable identity, remove groups, revoke IdP-managed sessions | Does not inherently manage all app credentials and accounts |
| **SSO (SAML/OIDC)** | Federated login to applications | Block new federated logins when identity is invalid | App sessions and prior tokens may remain valid |
| **SCIM** | Provision users/groups, update attributes/memberships | Disable user or remove memberships as supported by app | Does not decide who deserves access and does not inherently terminate all sessions |
| **RBAC** | Assign permissions via roles | Remove roles, recalculate entitlements | Overly broad roles and multiple grant paths can cause excess access |
| **ABAC** | Evaluate subject/resource/context attributes | Change attributes/policies to remove conditional access | Effective only if policies are enforced and attributes are accurate and fresh |
| **IGA / Access review** | Requests, approvals, role catalog, SoD | Review validity of access, spot exceptions | Does not replace connectors/APIs and readback evidence |
| **PAM / JIT** | Temporary, time-bound privileges | Terminate privileged roles/credentials/sessions | Must check actual sessions/credentials at target |

### 7.1. How to Read a SCIM Flow

Applications supporting SCIM typically expose **User** and **Group** resources. A connector can create a User, add memberships, or update User status—such as setting the **active** attribute to false on Leaver. However, the application dictates attribute semantics, group permissions, session handling, and data handling.

Therefore, a workflow must document an **integration contract per application**:

1. Which ID maps the IdP user to the app user?
2. To what extent does the app support create, update, disable, delete, and group membership?
3. What handles direct grants, API tokens, sessions, or local accounts?
4. How are actual User state, roles, and entitlements read back?
5. If sync is asynchronous, when can results be considered verified?
6. Who receives alerts and executes manual tasks if the connector fails?

**Do not default to permanent account deletion on Leaver.** Many apps require disabling to preserve audit history and data per policy. Login capability and data retention need separate controls.

### 7.2. Just-in-Time Elevated Access

A standing production admin role creates high risk. Sample JIT flow:

~~~mermaid
flowchart LR
    REQ["Privilege request + reason + duration"] --> CHECK["Verify identity, MFA, SoD"]
    CHECK --> APPROVE["Approve per policy"]
    APPROVE --> ENABLE["Activate scoped privilege"]
    ENABLE --> USE["Perform logged work"]
    USE --> EXPIRE["Expire or revoke early"]
    EXPIRE --> VERIFY["Read back permissions/sessions and audit"]
~~~

If the platform supports short-lived credentials, prefer them over static secrets. Still verify what happens to **active sessions** and issued credentials after expiration; removing a group alone may not immediately terminate those sessions.

## 8. Residual Access and Reconciliation Methods

**Residual access** is an access path that persists after the business reason has ended. It is a key indicator of revocation flow quality.

| Issue | Why Does It Appear? | Control Action |
| --- | --- | --- |
| Permission via multiple groups | One group removed, another still grants entitlement | Compute effective permissions and all grant paths |
| Direct grant inside app | Workflow only knows IdP groups | Inventory ACLs and roles inside each app |
| Active session/token | App does not re-check IdP on every request | Revoke if supported; manage TTL, test, and verify |
| Personal token in automation | Employee locked, yet pipeline still uses PAT | Migrate to workload identity, revoke PAT, verify workflow |
| Local or secondary account | Account created outside provisioning | Reconcile target systems against identity source |
| ABAC using stale attributes | Mover event did not sync to app in time | Check data freshness and policy enforcement points |
| Overdue temporary access | Missing revoke trigger or broken connector | Automatic expiry, alerts, and exception handling |
| Old grant job re-runs | Retry after a newer Leaver event | Block grants based on source version/status |
| Ownerless service account | Custodian left without ownership transfer | Define sponsor, reviews, and rotation |

### 8.1. Bidirectional Reconciliation

**Identity/access source → target systems:** does a valid subject per HRIS and policy actually have the exact approved entitlements? This flow detects missing provisioning and failed revocations.

**Target systems → identity/access source:** does every existing account, ACL, key, and role belong to a valid subject or workload with an owner and justification? The reverse flow catches orphan accounts and manual grants outside IGA.

If an app does not offer an API to query entitlements, implement a **human-confirmed manual reconciliation step with evidence**, and document the method's limitations. Having only a "command sent" log is insufficient.

### 8.2. Distinguishing Residual Access from Approved Exceptions

An exception allowing temporary retention of permissions during handover can be valid if it has an **owner, purpose, scope limit, approver, and expiration date**. Once past due while access remains, it becomes drift to remediate. Reports must distinguish active exceptions, overdue exceptions, and ownerless permissions; never lump all cases under "approved".

## 9. Service Accounts and Workload Identities

Non-human identities such as **service accounts, service principals, bots, CI/CD identities, and workload federation** also require grant/revoke lifecycles, though triggers usually stem from creating, modifying, or retiring workloads.

| Stage | What to Manage |
| --- | --- |
| **Create workload** | Service name, owner, environment, purpose, duration, least privilege |
| **Grant access** | Cloud role, repository, API scope for one workload/environment; prefer short-lived identity if feasible |
| **Change mission** | Compare old and target permissions, remove unused project grants |
| **Change owner** | Transfer responsibility, review secrets/trusts, eliminate personal tokens in automation |
| **Retire workload** | Revoke unused roles, keys, secrets, certificates, trust relationships, and accounts |

For example, project A's CI pipeline was granted deploy permission to production cluster A. When moving to project B, the workflow must remove role A, grant approved role B, and check the service principal's effective access; both permissions should not be kept indefinitely. If the pipeline creator leaves, before revoking their personal PAT, identify the migration path to an owned service identity so systems keep running per policy, while taking urgent blocking actions if the token is at risk of exposure.

For **break-glass accounts**, record the owner, usage conditions, credential protections, alerts, and post-use review activities. This is a separately governed exception, not a grant path to bypass Leaver.

## 10. Handling Distributed State and Out-of-Order Events

IAM often modifies multiple systems outside a single transaction. Outcomes can include **IdP group removed, CRM not yet updated, token still valid**. Orchestration must track per-target state.

| Illustrative Workflow State | Meaning |
| --- | --- |
| **PENDING_APPROVAL** | Waiting for valid decision |
| **APPROVED** | Approved, not yet proven provisioned |
| **IN_PROGRESS** | Executing across target systems |
| **PENDING_VERIFICATION** | Waiting to read back actual state |
| **PARTIAL** | Some targets succeeded, others incomplete |
| **FAILED** | Error needing escalation or manual handling |
| **COMPLETED** | Verification criteria met and evidence stored |
| **REJECTED** | Does not meet request/policy requirements |

State names are chosen by each organization; what matters is **not conflating "approved" or "sent" with "verified"**.

### 10.1. Mechanisms to Prevent Drift

1. **Idempotency:** reprocessing the same `requestId`/`eventId` does not create duplicate roles or duplicate accounts.
2. **Version checks:** store `sourceVersion`, `policyVersion`, and effective time; prevent stale events from overwriting newer state.
3. **Block grants when subject is invalid:** re-check source state before granting or retrying.
4. **Bounded retries:** handle timeouts and rate limits with backoff; route mapping errors, missing API permissions, or manual tasks to owners.
5. **Per-target tracking:** `CRM=VERIFIED`, `Billing=FAILED`, `IdP=VERIFIED` must aggregate to an incomplete overall status.
6. **Periodic reconciliation:** detect manual grants, lost events, and drift even when webhooks are healthy.
7. **Protect automation:** connectors have least privilege, credentials are stored securely, and logs avoid leaking secrets or unnecessary PII.

### 10.2. Dangerous Race Condition: Mover Retried After Leaver

~~~text
09:00  HR issues MOVER v17: Support -> Finance
09:01  Finance grant job times out and is queued for retry
09:02  HR issues LEAVER v18: immediate termination
09:03  LEAVER workflow disables account and removes old permissions
09:04  Finance grant job v17 retries
~~~

**If granted per the old job:** Finance access could be re-enabled for an identity that already left the organization.

**Remediation:** before granting, check the latest source version and status. When Leaver v18 is already effective, discard Mover v17 or recalculate permissions against v18 state; audit the decision and run reconciliation. Sequential per-`subjectId` orchestration reduces contention but does not replace version checks during retries.

### 10.3. When an App Does Not Respond During Revocation

If an urgent Leaver occurs while a SaaS app is offline: keep the workflow in **PARTIAL/FAILED**, notify the owner and risk response team per procedure, apply available blocking measures, and keep checking until the app returns. Only when state is read back or valid alternative evidence exists can that part be marked complete. Never guess that all credentials are invalidated merely because the IdP is locked.

## 11. End-to-End Scenario: Employee Report Export Access

An organization has an HRIS, an IdP, a CRM with OIDC login and SCIM, a reporting system with dedicated roles, and a code repository with PATs. **Mai**, ID `EMP-2104`, goes through three stages.

### 11.1. Joiner and Approved Access

HR verifies Mai starts in Support. IAM computes **tickets:read** and **tickets:update**. **reports:export** is not in the baseline role. The manager requests two-week export access for a report; the data owner grants time-bound approval.

The workflow creates a CRM account, assigns the Support role, opens the export exception, enforces MFA, and reads back actual permissions. After two weeks, the system must revoke export access even though Mai remains in Support.

### 11.2. Mover and Residual Direct Grant

Mai transfers to Finance. New access only requires **finance:reports:read**, while ticket editing and export no longer have justification. IAM removes the Support group and grants Finance-Viewer. However, on CRM readback, a direct grant **reports:export** still exists. Thus Mover remains in **PARTIAL**; the direct grant must be removed and verified.

~~~text
Before:
  CRM: tickets:read, tickets:update, reports:export
  Finance: (none)

Desired after move:
  CRM: (none)
  Finance: finance:reports:read

Actions:
  revoke CRM tickets:read
  revoke CRM tickets:update
  revoke CRM reports:export (including direct grant)
  grant Finance finance:reports:read
~~~

### 11.3. Leaver and Personal Token

Mai leaves the company. The IdP is locked at the effective milestone, CRM receives the SCIM command, Finance removes the role, and the repo removes membership. One pipeline still uses Mai's personal PAT; this is a residual access path. The system owner must migrate automation to a properly scoped workload identity, revoke the old PAT, verify the pipeline, and store evidence. If the PAT is suspected exposed, urgent blocking measures must be prioritized per risk level.

| System | Desired State After Leaver | Verification Method |
| --- | --- | --- |
| IdP | Cannot start new logins; in-scope sessions handled | Inactive status and logs |
| CRM | No valid account/access left | Readback of account and entitlements |
| Finance | Role no longer effective | Actual permission list |
| Repository | Membership and personal PAT revoked | Token status, membership, appropriate test results |
| Pipeline | New owner and properly scoped workload credential | Owner confirmation, job logs, no old PAT |

## 12. Auditing and Measuring Flow Quality

An evidence record may include:

| Field | Why Needed? |
| --- | --- |
| requestId, eventId, subjectId | Trace request, subject, and event |
| source, sourceVersion, effectiveAt | Prove origin and effective milestone |
| resourceId, entitlementId, operation | Identify changed permission |
| policyVersion, approvedBy, reason | Trace basis for decision |
| desiredBefore, desiredAfter | Know what the target access was |
| connectorResult, targetAccountId | Link command to target system |
| actualAfter, verifiedAt | Prove actual permissions and timestamp |
| expiresAt, exceptionOwner, resolutionAt | Track duration and exceptions |

Do not log passwords, private keys, access tokens, or unnecessary personal data; restrict viewer access and retention per policy.

### 12.1. Meaningful Metrics

| Metric | How to Evaluate |
| --- | --- |
| **Grant turnaround** | From valid/approved request until actual access is ready |
| **Grant correctness** | Percentage of actual entitlements matching approvals, neither missing nor excess |
| **Revoke latency** | From required revocation milestone until the last target system verifies loss of access |
| **Overdue temporary access** | Temporary access still effective past expiration date |
| **Orphan/direct grants** | Accounts/grants not linked to a valid subject or owner |
| **Review remediation** | Rejected review permissions actually revoked |
| **Partial/failed workflow** | How many workflows still have failed or unverified targets |
| **Reconciliation drift** | Count of cases where actual access diverges from target access |

SLA thresholds should depend on risk classification, system, timing, and organizational requirements. Do not report "fast revocation" solely because the IdP was disabled while apps or tokens remain unverified.

## 13. Self-Check Exercises

### 13.1. Exercise 1 — One Permission From Two Sources

An employee has **orders:export** via the Order-Analyst group and a direct grant in the app. Mover removed the group, yet export still works. **Task:** explain the root cause and how to complete the revocation.

**Hint:** the direct grant still provides access; query all grant paths, remove the excess path, check related tokens/sessions, read back effective access, and store evidence. Removing one group does not finish revocation.

### 13.2. Exercise 2 — Overdue Production Admin Access

A production admin role was approved for four hours but still appears two days later. **Task:** design prevention and remediation.

**Hint:** use enforced expiry (JIT/TTL or revoke trigger), overdue alerts, owner handling, and reconciliation. If privileged sessions remain open, check how sessions are terminated per platform capability. After remediation, store evidence and review root cause.

### 13.3. Exercise 3 — SSO Locked, App Still Accessible

IdP disables a Leaver user, yet the app still accepts a local password and an API key. **Task:** state what SSO/SCIM does not handle and the additional steps needed.

**Hint:** disable the app account, revoke the API key, handle sessions, block local login paths per policy, verify at the target system, and log results. SCIM only helps with what the app supports and does not automatically revoke all credentials.

### 13.4. Exercise 4 — Late-Arriving Grant Job

Mover v9 requests granting a new role and is retrying; Leaver v10 already completed successfully earlier. **Task:** state the condition so access is not re-granted.

**Hint:** verify `sourceVersion` and current state before granting; discard event v9 once v10 is effective, maintain idempotency, and reconcile target permissions afterwards.

### 13.5. Exercise 5 — Mapping Grant/Revoke for a SaaS App

Choose an application and complete the table:

| To Determine | Question |
| --- | --- |
| Source | Who confirms Joiner/Mover/Leaver and expiration? |
| Owner | Who approves, who maintains the role catalog, and who handles errors? |
| Grant paths | What do groups, roles, ACLs, tokens, and local accounts include? |
| Execution | How are SCIM, APIs, or manual tasks executed? |
| Revocation | How is each grant path removed and re-granting prevented? |
| Readback | Can effective access and app state be queried? |
| Exceptions | How are offline apps, missing APIs, or missing owners handled? |
| Evidence | Where are decisions, commands, and results stored? |

A complete design must answer **"where do current permissions come from?"** and **"to block access immediately, which paths must be acted on and verified by what?"**

## 14. Key Takeaways

**Proper granting** starts with a valid identity, specific need, and approved least privilege; continues with actions at the right target systems; and ends with **reading back actual permissions**. **Proper revocation** must find all grant paths, handle related roles, ACLs, accounts, sessions, and tokens, reconcile, and store evidence.

In the IAM lifecycle, **Joiner** establishes baseline access, **Mover** both revokes and grants permissions per new responsibilities, and **Leaver** eliminates invalid access paths. IdP/SSO support identification and authentication; SCIM/APIs support provisioning; RBAC/ABAC determine scope; and IGA and auditing govern and prove outcomes. The trustworthy endpoint of every workflow is **access being accurate at the enforcing systems with verifiable evidence**.
