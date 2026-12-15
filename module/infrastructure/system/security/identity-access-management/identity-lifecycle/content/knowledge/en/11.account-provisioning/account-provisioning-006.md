# Multi-System Provisioning in the IAM Identity Lifecycle

## Learning Objectives

After this lesson, learners can:

- Explain what **multi-system provisioning** is and why provisioning an account at the **Identity Provider (IdP)** is insufficient for a user to have the right permissions across every application.
- Distinguish **identity**, **account**, **group/role**, **entitlement**, **authentication credentials**, **sessions**, and **actual access state** at each target system.
- Design a provisioning flow from authoritative sources through IAM/IGA orchestration to **directories, IdP, SaaS applications, cloud IAM, VPNs, and internal systems**.
- Select integration mechanisms such as **SCIM, custom APIs, directory/group synchronization, Just-in-Time provisioning, and controlled manual processes**, understanding each mechanism's limits.
- Handle **Joiner–Mover–Leaver (JML)** when some systems succeed and others fail; control late/duplicate events, mis-granted access, privilege accumulation, and residual sessions.
- Design **desired state, observed state, reconciliation, audit trails, monitoring, and metrics** to prove permissions were enforced accurately.

## 1. What Is Multi-System Provisioning?

**Account provisioning** is the process of creating, activating, configuring, updating, or disabling accounts across one or more systems to serve valid access needs. **Multi-system provisioning** extends this process to an ecosystem comprising multiple applications, platforms, and permission models, often with **different protocols, APIs, account catalogs, processing latencies, and technical limits**.

For example, a new employee starting in the finance department may need:

1. A verified enterprise identity and an account at the IdP.
2. Email, calendar, and collaboration tools.
3. An ERP account and permission to view invoices for the assigned unit.
4. VPN access matching device and security conditions.
5. Permission to view reports on the analytics platform.
6. Certain project-specific permissions with approvals and expiration dates.

Creating the account at the IdP completes only **one part**. If the ERP never receives the user creation event, the employee still cannot use the ERP. If the ERP creates the account yet assigns the wrong administrative role, successful sign-in leads to **excessive access**.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, multi-system provisioning must connect **HR data sources, identity verification, access rules, IdP/SSO/SCIM synchronization, RBAC/ABAC, service accounts, and auditing**. Crucially, it governs the same identity through **Joiner, Mover, and Leaver** transitions and curbs **residual access**.

### 1.1. Objects That Must Be Distinguished

| Object | Question | Example |
| --- | --- | --- |
| **Identity** | Who is the subject within the organization? | Internal identity ID of the employee |
| **Account** | Which systems hold an account record for the subject? | IdP user, ERP user, VPN principal |
| **Authenticator/credential** | How does the subject prove login authority? | Passkey, MFA, certificate, workload secret |
| **Group/role** | Which groups or roles is the subject assigned to? | FinanceReader, ProjectContributor |
| **Entitlement** | What specific executable permissions exist? | Read invoices, access repository, generate reports |
| **Session/token** | Which sessions and access tokens are currently active? | SaaS session, OAuth access token |
| **Policy** | Why is access granted/retained/denied? | RBAC, ABAC, SoD, approval |
| **Provisioning task** | What action must execute where? | Create, update, assign, revoke, disable |
| **Observed state** | What does the target system actually have? | User still active, old role not yet removed |

One **identity** can link to multiple accounts; each account holds multiple entitlements. A valid account can also hold wrong permissions. Hence, an "account created" status is insufficient to conclude provisioning is complete.

### 1.2. Why Can We Not Assume All Systems Are Alike?

One application may use groups from the IdP to decide permissions. Another has independent users and roles. One system supports **SCIM** to create users yet requires a custom API to assign licenses or roles. Some applications create accounts on first SSO login; some platforms require pre-provisioning accounts beforehand. Some legacy systems support only manual operations.

Provisioning orchestration must know the **specific capabilities and limits of each target system** rather than applying one uniform operation to all.

## 2. Overall Architecture

~~~mermaid
flowchart TD
    A["HRIS / contractor source / service registry"] -->|"JML events and attributes"| B["Identity registry / IGA"]
    B --> C["Verify identity, policy, approval"]
    C --> D["Compute desired access and plan"]
    D --> E["Provisioning orchestrator"]
    E --> F["IdP / directory / groups"]
    E --> G["SaaS via SCIM"]
    E --> H["Apps via custom API"]
    E --> I["Cloud / VPN / infrastructure"]
    E --> J["Legacy: controlled tasks"]
    F --> K["Read observed state"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L{"Desired = Observed?"}
    L -->|"No"| M["Retry, exception, remediation"]
    M --> E
    L -->|"Yes"| N["Verify, audit, close workflow"]
    C --> O["Audit / SIEM"]
    E --> O
    K --> O
~~~

Components carry distinct responsibilities:

- **Authoritative source:** HRIS or contract management source provides status, employment relationship, department, title, manager, and effective time; a service registry can be the workload lifecycle source.
- **Identity registry / Identity Governance and Administration (IGA):** links subjects to accounts, tracks JML changes, handles approvals, computes, and certifies permissions.
- **IdP / directory:** manages identities/accounts within its scope and performs authentication; can act as a group/claim source for some applications.
- **Provisioning orchestrator:** decomposes goals into per-system operations, tracking state, retries, dependencies, and exceptions.
- **Connector/adapter:** translates intent into SCIM, application APIs, cloud/directory admin commands, or manual tasks.
- **Target system:** stores its own accounts, roles, ACLs, sessions, and effective permissions.
- **Reconciliation:** reads back target state and compares it to the goal; does not rely merely on a "request received" response.

**SSO does not equal provisioning.** SSO (e.g., via OIDC/SAML) allows an application to rely on authentication results from the IdP. Ensuring the user has an appropriate account and roles in the application must be solved by provisioning mechanisms or application policies.

## 3. Data Sources, Identifiers, and Account Linking

### 3.1. Minimum Input Data

Before provisioning accounts across multiple systems, we must know **which subject**, **relationship to the organization**, **current role**, **effective duration**, and **which permissions are approved**.

| Field | Purpose | Risk When Missing |
| --- | --- | --- |
| identityId | Durable subject identifier in IAM | Person mismatch, orphaned accounts |
| sourceSystem, sourceRecordId | Links to the authoritative source | Unclear who is accountable |
| employmentRelationshipId | Distinguishes employment/legal entity relationships | Wrongly removing or retaining permissions |
| workerType | Distinguishes employee, contractor, guest | Over-broad template permissions |
| lifecycleStatus | Indicates Joiner, Mover, Leaver, or restricted states | Activating access when no longer valid |
| effectiveAt | Timestamp when state/access must take effect | Granting too early or revoking late |
| department, jobFunction, project | Inputs for RBAC/ABAC | Assigning wrong roles or data rights |
| managerId / sponsorId | Person accountable for confirming need | Access without owner/approval |
| sourceVersion / eventId | Protects against stale, duplicate events | Re-granting revoked access |

**Do not use email or display name as the sole linking key**: they can change or be recycled. Each target system usually has its own accountId; IAM needs a linkage table `identityId → targetSystem + targetAccountId`, with state and evidence source.

### 3.2. Account Map

Example of a resolved identity:

~~~yaml
identityId: "person-2048"
identityType: "HUMAN"
source:
  system: "HRIS"
  recordId: "employee-5310"
  version: 14
lifecycle:
  status: "ACTIVE"
  effectiveAt: "2026-11-23T08:00:00+07:00"
accountLinks:
  - targetSystem: "Enterprise-IdP"
    targetAccountId: "idp-user-981"
  - targetSystem: "ERP"
    targetAccountId: "erp-user-114"
  - targetSystem: "Analytics"
    targetAccountId: "analytics-user-772"
~~~

This is an **illustrative schema**. If no `targetAccountId` exists yet on new creation, the system must create the account under control, capture the actual ID, and persist the link. Upon encountering an existing account, do not auto-link merely on matching email: evidence and subject verification rules are required to prevent **account takeover**.

## 4. Separating Account Provisioning and Permission Granting

A provisioning task should clearly describe **target object and action type**, for example:

| Task | Effect | Prerequisites |
| --- | --- | --- |
| CREATE_ACCOUNT | Create user at target system | Valid identity, no accurately linked account yet |
| ACTIVATE_ACCOUNT | Enable account when permitted | Reached effectiveAt, sufficient proofing/approval |
| UPDATE_PROFILE | Sync attributes, manager, department | Latest source data, valid mapping |
| ADD_GROUP | Assign group | Group approved and in right tenant |
| GRANT_ENTITLEMENT | Grant specific role/permission | Policy, SoD, owner, expiration |
| REVOKE_ENTITLEMENT | Remove no-longer-valid access | Basis from latest desired state |
| SUSPEND_ACCOUNT | Block/restrict account per policy | Authorized business/security event |
| DEACTIVATE_ACCOUNT | Disable account on Leaver | System scope, timing, sessions/tokens |
| DELETE_ACCOUNT | Delete account if policy allows | Data retention, dependencies, evidence |
| REVOKE_SESSION_TOKEN | Invalidate active access factors | Mechanism supported by target system |

**Provisioning an account ≠ granting entitlements; disabling an account ≠ automatically deleting all tokens/sessions.** This must be reflected in tasks and verified separately where supported.

### 4.1. Desired Access

A **desired state** model can be calculated from roles and attributes:

~~~text
identity: person-2048
relationship: EMPLOYEE at Finance
lifecycleStatus: ACTIVE
approvedDesiredAccess:
  Enterprise-IdP:
    account: ENABLED
    groups: [Workforce, Finance]
  ERP:
    account: ENABLED
    entitlements: [InvoiceRead]
  Analytics:
    account: ENABLED
    entitlements: [FinanceDashboardRead]
  Cloud-Production:
    entitlements: []
~~~

The example above does not grant production cloud access simply because the person belongs to Finance. The permission set is the product of **least privilege, RBAC/ABAC, approvals, and environmental conditions**.

### 4.2. Observed Access

**Observed state** is the data read from each target. If ERP still holds the `InvoiceAdmin` role even though desired is `InvoiceRead`, IAM must detect **EXTRA_ACCESS** and remediate per workflow. If the Analytics account has not been created yet, that is **MISSING_ACCESS**. The two discrepancy types carry different risk levels and require different priorities.

## 5. Provisioning Integration Mechanisms

### 5.1. SCIM

**SCIM (System for Cross-domain Identity Management)** is a standard suite supporting management of resources like **Users** and **Groups** through a predefined interface. In compliant implementations, clients can create users, read state, update attributes, manage groups, or disable accounts via appropriate operations.

Simplified **illustrative** User resource example:

~~~json
{
  "userName": "employee-5310@enterprise.example",
  "externalId": "person-2048",
  "name": {
    "givenName": "An",
    "familyName": "Nguyen"
  },
  "active": true
}
~~~

Do not assume every application supports the full schema, Groups, PATCH, or deletion; verify the **actual capabilities of the SCIM provider**. The **active** field in a SCIM resource reflects user/account state in the SCIM system, not automatically every HRIS status. Updating `active` or Groups **does not guarantee** revoking non-SCIM roles, sessions, or previously issued OAuth tokens.

### 5.2. Application-Specific APIs

Some SaaS platforms provide REST/GraphQL/admin APIs or specialized endpoints to assign licenses, roles, or project memberships. Connectors must:

- Map accurately between IAM objects and actual accounts/permissions.
- Authenticate APIs using protected, least-privilege service identities.
- Handle pagination, business errors, rate limits, and timeouts.
- Verify write results, avoiding assuming HTTP 200/202 means access is granted or revoked.
- Log request IDs, operation status, and safe error codes.

If an asynchronous operation returns a task ID, the orchestrator must track the task until completion or clear failure, then reconcile.

### 5.3. Directory, Group, or Role Synchronization

Some applications pull groups from a directory/IdP and map groups to application roles. **Group mappings**, nested groups, tenants, sync latency, and the distinction between group changes and final permission changes must be governed.

For example, group **FinanceReportsReaders** in the IdP might map to role `ReportReader` in app A yet map to broader rights if app B is misconfigured. Reconciliation must inspect **effective permissions** per application.

### 5.4. Just-In-Time (JIT) Provisioning via Sign-In

Some applications create accounts on the first SSO login using received claims. JIT can reduce premature account creation, yet requires controls:

- Only accounts meeting valid business and policy conditions may be created.
- Subject linking should rely on a trusted identifier within the issuer scope, avoiding relying solely on email.
- Default permissions must be minimal; JIT is not privileged approval.
- JIT accounts must still be inventoried and enrolled into **Mover/Leaver**.
- If a user has never signed in, the account might not exist yet; this can be a valid state depending on the model.

**JIT and SCIM are different ways to organize provisioning**; they can coexist with clear scopes. Prevent two concurrent flows from creating two accounts for one person.

### 5.5. Legacy Systems and Manual Operations

If no API exists, the system can use tickets/manual tasks with authorized operators. The process must still enforce **SLAs, owners, approvals, completion evidence, and reconciliation**.

A ticket marked "done" is insufficient without verifying the actual account/roles. For sensitive permissions, independent checks or compensating controls should be applied when operating manually.

## 6. Multi-System Orchestration: From Event to Outcome

~~~mermaid
flowchart TD
    A["Receive JML event"] --> B{"Source and identity valid?"}
    B -->|"No"| X["Exception: verify source / subject"]
    B -->|"Yes"| C["Read current authoritative state"]
    C --> D["Compute desired access per policy"]
    D --> E["Compare with observed access"]
    E --> F["Plan tasks and dependencies"]
    F --> G["Execute per-system connectors"]
    G --> H["Record each task request/result"]
    H --> I["Read back observed state"]
    I --> J{"Matches desired state?"}
    J -->|"Not yet"| K["Retry, remediation, exception owner"]
    K --> I
    J -->|"Matches"| L["Audit verifiedAt and close workflow"]
~~~

### 6.1. Step 1 – Determine Current State and Eligibility

Intake events from HRIS, contract source, or service registry. Verify source, version, effective time, and subject mapping. If the same person holds multiple employment relationships, know which permissions belong to which relationship.

When an event lacks data or shows signs of identity confusion, do not auto-grant sensitive access. Route to the data owner or accountable person to decide.

### 6.2. Step 2 – Compute Desired Access

Access policies should evaluate:

- Employment status and effective date.
- Role, department, unit, project, manager, worker type.
- Identity proofing results, MFA, and login conditions where relevant.
- Validated approvals for special rights.
- **Segregation of Duties (SoD)** rules to avoid conflicting permission combinations.
- Time-bound permissions and **Just-in-Time (JIT)** access if applicable.
- Active security blocks; an HRIS `ACTIVE` status must not automatically clear an independent security block.

The output is the **desired state at each target**, which may include permissions requiring revocation.

### 6.3. Step 3 – Plan According to Dependencies

For example, an account must be created before adding groups; however, an IdP account and mailbox may be prepared in parallel if supported. For revocation, ordering may prioritize fast access blocking before cleaning up secondary settings.

**Do not force every system into a single sequence.** Represent dependencies and completion criteria via per-target data or configuration.

### 6.4. Step 4 – Execute and Track Each Task

Each task has an ID, system, target account/role, status, attempt count, timestamps, and errors. A workflow can contain dozens of tasks. If 9/10 tasks succeed while a sensitive app fails, the entire workflow **cannot be marked VERIFIED merely because a majority completed**.

### 6.5. Step 5 – Reconcile Final State

After writing data, read back from the application or an accepted observation source. Compare against desired state. Discrepancies enter an **owned queue**, prioritized by missing vs. excess access, with a retry/manual remediation workflow.

### 6.6. Step 6 – Persist Audit and Conclude

Close the workflow when mandatory targets are verified or exceptions are resolved per organizational criteria. Record justification, policies, approvals, per-target results, and verification time. While operations remain pending, the workflow must reflect **PARTIAL/BLOCKED**, rather than recording false success.

## 7. State Models for Workflows and Tasks

Using a single `success` boolean is rarely sufficient. Illustrative model:

~~~mermaid
stateDiagram-v2
    [*] --> VALIDATING
    VALIDATING --> PLANNED: Source and identity valid
    VALIDATING --> BLOCKED: Missing data / approval
    PLANNED --> EXECUTING: Effective time reached
    EXECUTING --> VERIFYING: Tasks dispatched or running
    VERIFYING --> COMPLETED: Mandatory targets match
    VERIFYING --> PARTIAL: One or more targets mismatch
    PARTIAL --> EXECUTING: Retry / exception handling
    BLOCKED --> VALIDATING: Prerequisites supplied
    COMPLETED --> [*]
~~~

A **task** can use finer-grained states: `PENDING`, `RUNNING`, `ACCEPTED`, `APPLIED`, `VERIFIED`, `RETRYABLE_ERROR`, `PERMANENT_ERROR`, `CANCELLED`. **ACCEPTED** means the target received the request; it does not equate to `VERIFIED`.

Persisting state **per target system** is a critical requirement, especially when one application processes asynchronously or experiences temporary downtime.

## 8. Joiner: Creating and Granting Access Across Multiple Systems

A typical Joiner begins when HRIS or the contract source confirms a start date and valid employment relationship.

1. **Verify identity:** resolve identity, check for duplicates/mismatches, perform required proofing, determine `identityId`.
2. **Determine timing:** which accounts are pre-prepared, which permissions open only at `effectiveAt`.
3. **Create IdP account:** configure authentication conditions, MFA/passkey, never share credentials over insecure channels.
4. **Create or sync users in applications:** use SCIM/API/JIT per each system's capabilities.
5. **Grant permissions:** roles/groups/entitlements from approved access sets, scoped via RBAC/ABAC.
6. **Verify target systems:** account exists for right person, no excess privileges, access policies active.
7. **Persist outcomes:** complete or open exceptions with owners and SLAs.

**Example:** a new employee needs email, ERP, and Analytics. Email may provision successfully; ERP awaits sensitive data approval; Analytics receives SCIM user creation yet lacks a license. The system must not mark Joiner fully complete, nor temporarily grant ERP Admin just to bypass a role-mapping error.

### 8.1. Preboarding and Rescinded Hires

Restricted accounts may be created before the start date per policy. When the start date slips or the Joiner is cancelled, update activation schedules, revoke early-created accounts/rights, and verify target systems.

Cancelling the workflow only in IGA without revoking pre-created preboarding accounts leaves behind **orphaned accounts** before the person ever officially started work.

## 9. Mover: Recalculating Permissions and Revoking Old Access Across Targets

Mover is a change in role, department, location, project group, legal entity, or access conditions. Employment status may remain `ACTIVE` while permissions must change.

Example of a user transferring from Support to Finance:

| System | Prior Access | Desired Post-Mover | Operation |
| --- | --- | --- | --- |
| IdP | Support group | Finance group | Remove Support, add Finance |
| CRM | SupportCustomerRead | None | Revoke access and inspect sessions |
| ERP | None | InvoiceRead | Grant per approval |
| VPN | BasicVPN | BasicVPN | Unchanged, still reconciled |
| Analytics | SupportDashboard | FinanceDashboard | Remove old dashboard, grant new dashboard |

**"Only adding new permissions" easily causes privilege creep.** The orchestrator must take the **current desired permission set**, compare against existing permissions, and **remove parts no longer justified**.

### 9.1. Ordering of Revocation and New Grants

For sensitive rights, policy may prioritize revoking old permissions before granting new ones to avoid dangerous SoD combinations. For business-continuity workflows, an approved transition window may be needed. Decisions must be risk-based, never allowing all old and new roles to coexist by default.

### 9.2. Tokens/Sessions Upon Role Changes

Changing groups in the IdP affects future logins. Applications may still hold sessions or tokens carrying old claims, or cache permissions longer. If role changes require immediate access removal, the workflow must include **dedicated session/token tasks** and verify using target-supported capabilities.

## 10. Leaver: Disabling and Revoking Across Multiple Layers

Leaver begins when an employment relationship ends or a contract expires, per applicable timing and policy. The goal is **no unauthorized access paths remaining** for the departed subject.

Layers to inspect:

| Layer | Work Required | Commonly Missed Items |
| --- | --- | --- |
| IdP | Block new sign-ins, adjust groups/credentials per policy | Independent application sessions |
| SaaS SCIM | Deactivate or equivalent operation | App does not revoke tokens or local roles |
| Custom-API apps | Disable user, revoke entitlements, transfer ownership per process | Manually created accounts |
| Cloud/VPN | Remove roles, access policies, relevant keys/certs | Long-lived directly granted access |
| Sessions/tokens | Revoke/terminate per platform capabilities | Active refresh tokens |
| Shared/delegated access | Revoke delegations, groups, and ACLs | Project rights absent from IdP |
| Service ownership | Hand over management of departed person's workloads | Service principals still owned by former staff |

**Locking the IdP account does not automatically guarantee offboarding across all systems.** SCIM deactivation does not implicitly handle all sessions, API keys, SSH keys, or internal roles. Reconcile each target and keep the workflow incomplete while residual access remains to be handled.

For data needing handover, distinguish **retaining business data** from **maintaining login access of the departed user**.

## 11. Orchestrating Without a Shared Distributed Transaction

Multiple SaaS apps and infrastructure platforms **do not share an atomic transaction**. We cannot assume "all commit or all roll back together" as in a single database.

Some tasks may succeed before another task fails. Thus the orchestrator needs:

- **Per-target state persistence**, with request IDs and outcomes.
- **Safe retries** on transient failures.
- **Intentional compensating actions** when prior steps leave an invalid state.
- **Reconciliation** to know whether further work is needed.
- **Escalation** when a target cannot be handled automatically.
- **No auto-restoration of old permissions** if latest HR state/policy no longer allows them.

For example, when Mover grants ERP `InvoiceRead` successfully yet fails to remove CRM `SupportRead`, orchestration must prioritize resolving **EXTRA_ACCESS**. Rolling back by removing `InvoiceRead` neither resolves the residual CRM access nor lets the employee do their job.

### 11.1. Error-Handling Strategies by Category

| Error | Example | Typical Response |
| --- | --- | --- |
| Transient error | Timeout, 429 rate limit, 5xx | Backoff, bounded retry, re-observe |
| Data error | Missing manager, wrong department mapping | Halt affected task, route to data owner |
| Approval error | Sensitive role lacks approval | Do not grant role, keep pending state |
| Connector permission error | Service principal lacks API scope | Alert admin team, fix scope under control |
| Account conflict | Username exists with unclear subject | Do not auto-link account, verify identity |
| Unsupported system capability | Cannot revoke sessions via API | Compensating controls / owned manual action |
| Out-of-band permission change | App admin assigned role directly | Detect drift and resolve per policy |

Do not infinitely retry a business 4xx error like "permission denied" or "invalid mapping". Classify errors to avoid load spikes, masking real bugs, or creating duplicate data.

## 12. Idempotency, Late Events, and Consistency

### 12.1. Idempotency

**Idempotency** is the property where executing the same intent repeatedly does not corrupt final state. When the same Joiner event arrives three times due to network errors, three accounts or triple permissions must not be created.

A task should carry a **stable business key**, such as `identityId + targetSystem + operation + entitlement + desiredVersion`. Depending on the API, use target-supported idempotency keys or perform **pre-read/post-read and controlled upserts**.

### 12.2. Event Ordering

Suppose the stream receives sequentially:

~~~text
Event 21: Joiner -> ACTIVE
Event 22: Mover  -> Finance
Event 23: Leaver -> TERMINATED

Actual delivery order:
  22, 23, 21 (Event 21 arrives late)

Requirements:
  - Event 21 must not re-create the account after Leaver.
  - Provisioning decisions must rely on current source state.
  - Retain old event for traceability, marked IGNORED_STALE.
~~~

Persist `eventId`, `sourceVersion`, `effectiveAt`, and desired state version. **Never treat a later-arriving event as the latest business state**.

### 12.3. Eventual Consistency

Some targets take time between accepting an API command and reflecting the actual permission change. Immediate reconciliation may observe stale state without it necessarily being a permanent error.

Design for **reasonable wait windows, bounded re-checks, risk-based deadlines**, and exceptions if overdue. For revoking privileged access, wait windows and supplemental blocking measures must be stricter than normal access.

### 12.4. Orchestration Pseudocode

~~~text
onLifecycleEvent(event):
    verifySource(event)
    identity = resolveIdentity(event.subjectReference)
    current = readAuthoritativeState(identity)

    if isDuplicate(event.id):
        return loadExistingWorkflow(event.id)
    if isOlderThanCurrent(event, current):
        audit("IGNORED_STALE_EVENT", event.id)
        return NO_CHANGE

    desired = evaluatePolicy(current)
    observed = readTargetStates(identity)
    plan = calculateDiff(observed, desired)

    for each targetTask in topologicallyOrdered(plan):
        if missingApproval(targetTask):
            recordPendingApproval(targetTask)
            continue
        result = executeIdempotently(targetTask)
        recordExecutionResult(targetTask, result)

    verified = reconcileRequiredTargets(identity, desired)

    if verified.hasGaps:
        createExceptionsWithOwner(verified.gaps)
        return PARTIAL
    return COMPLETED
~~~

This is **conceptual pseudocode**, not a standard SCIM API or production-ready code. Real systems must handle concurrent workflows, data changing mid-run, connector credential management, and plan cancellation/updates.

## 13. Task Design, Data Models, and Auditing

A task must let operations teams know **which target, what action, why, what status, and who is accountable**.

Illustrative JSON example:

~~~json
{
  "workflowId": "jml-20261123-0091",
  "taskId": "jml-task-erp-004",
  "identityId": "person-2048",
  "targetSystem": "ERP",
  "targetAccountId": "erp-user-114",
  "operation": "GRANT_ENTITLEMENT",
  "entitlementId": "InvoiceRead",
  "desiredState": "PRESENT",
  "policyId": "finance-access-v4",
  "approvalRef": "approval-8721",
  "sourceVersion": 14,
  "effectiveAt": "2026-11-23T08:00:00+07:00",
  "status": "VERIFYING",
  "attempts": 2,
  "requestedAt": "2026-11-23T08:00:04+07:00",
  "appliedAt": "2026-11-23T08:00:09+07:00",
  "verifiedAt": null,
  "correlationId": "iam-event-5ac2"
}
~~~

**Note:** this is an example data model, not a standardized schema. A task may lack `targetAccountId` until the account is created. The `status` value at observation time must accurately represent what is known.

### 13.1. Distinguishing Timestamps

| Milestone | Meaning |
| --- | --- |
| eventOccurredAt / publishedAt | Origin event created or emitted |
| effectiveAt | Business state required to take effect |
| receivedAt | Orchestrator received data |
| requestedAt | Command dispatched to target |
| acceptedAt | Target acknowledged request, if available |
| appliedAt | Target confirmed application, if available |
| verifiedAt | Readback showed permissions/account match goal |

Do not set `appliedAt = requestedAt` solely because the API returned `202 Accepted`. If the system lacks exact execution timestamps, explicitly record it as **observation/verification time** to avoid over-interpretation.

### 13.2. Audit Trail

A multi-system flow should link:

- HR/contract source, event ID, version, and effective date.
- Identity resolution/proofing results and linked accounts.
- Policy, attributes used in RBAC/ABAC decisions, approvals, and SoD.
- Grant/revoke plan, task ordering, and dependency conditions.
- Each connector invocation, error code, retry, and executor/remediator.
- Target observed state, exceptions, final outcome, and completion time.

Protect logs from tampering and apply appropriate access controls and retention. **Do not log access tokens, passwords, private keys, recovery codes, or unnecessary HR data in audit logs.**

## 14. Reconciliation: Detecting and Fixing Drift Across All Systems

**Reconciliation** is the process of comparing IAM-approved **desired state** against **observed state** at target systems to detect missing access, excess access, or wrong account links.

### 14.1. Two Basic Discrepancy Types

- **MISSING_ACCESS:** valid access not yet granted. Impacts productivity and business workflows.
- **EXTRA_ACCESS:** no-longer-valid access still exists. This is usually a priority security risk, especially after Mover/Leaver.

Additionally, there may be **UNLINKED_ACCOUNT** (account unmapped to an owner), **ATTRIBUTE_DRIFT** (attributes differing from HRIS), **STALE_SESSION** (session carrying old rights), and **UNKNOWN_ENTITLEMENT** (app rights outside the governance model).

### 14.2. Reconciliation Cadences

- **Immediately post-task:** verify results to close the workflow.
- **Event-driven:** when HRIS changes, a target reports an incident, or a role changes manually.
- **Periodic:** detect accumulated drift in systems with frequent out-of-band actions.
- **Upon audit or incident:** inspect all permissions of relevant subjects/resources.

Point-in-time offboarding cannot be replaced by quarterly reviews. Periodic reviews supplement controls but **fail to handle Leaver access promptly if left until the review cycle**.

### 14.3. Illustrative Query to Find Excess Permissions

~~~sql
SELECT
    o.identity_id,
    o.target_system,
    o.entitlement_id
FROM observed_entitlements AS o
LEFT JOIN desired_entitlements AS d
  ON d.identity_id = o.identity_id
 AND d.target_system = o.target_system
 AND d.entitlement_id = o.entitlement_id
WHERE o.active = TRUE
  AND d.entitlement_id IS NULL;
~~~

This SQL runs on a **hypothetical table structure**, purely illustrating the principle of finding permissions in `observed` absent from `desired`. Real systems must account for **tenant context, relationships, inherited rights, time-bound roles, effective timestamps, stale data, approved exceptions, and non-entitlement-table rights** to avoid false positives.

## 15. Connector Security and Non-Human Identities

Provisioning connectors typically require user/group admin privileges at targets and can become attack targets.

Necessary controls:

1. **Dedicated service identity** for the connector/workload, with clear owner and purpose.
2. **Least privilege** on API scopes; avoid wildcard/tenant-wide rights unless necessary.
3. **Secret management** via secure mechanisms, preferring short-lived credentials or workload federation where feasible.
4. **Rotation and revocation** on key compromise, system changes, or owner departure.
5. **Egress/caller restrictions**, configuration control, and monitoring of sensitive admin actions where appropriate.
6. **Per-connector and per-workflow auditing**, distinguishing policy-compliant automation from anomalous behavior.
7. **Authorized break-glass process**, credential protection, recorded justification, and post-incident review.

**Service accounts lack human employment status.** When a connector owner transfers or leaves, transfer ownership and review permissions and secrets, rather than arbitrarily deleting a workload still needed for production.

### 15.1. Preventing Out-of-Band Changes

A SaaS admin might assign roles directly without IAM knowing. Systems should detect changes via target logs, readbacks, and reconciliation; determine when manual action is legitimate versus when to auto-revoke or require supplemental approval.

## 16. Real-World Case: Partially Successful Joiner, Mover, and Leaver

Suppose employee **Lan** joins Finance starting **23/11/2026 at 08:00**, needing IdP, email, ERP, and reporting. Target role: **FinanceReader**, with no administrative rights.

### 16.1. Joiner

| Time | System | Action | Result |
| --- | --- | --- | --- |
| 08:00 | IAM | Verify HRIS ACTIVE, identity, approval | PASS |
| 08:01 | IdP | Activate account and MFA policy | VERIFIED |
| 08:02 | Email | Create mailbox | VERIFIED |
| 08:03 | ERP | Create user and grant InvoiceRead | VERIFIED |
| 08:03 | Analytics | Create user via SCIM | ACCEPTED, user not yet visible |
| 08:05 | Analytics | Read back user/roles | MISSING_ACCESS |
| 08:09 | Analytics | Retry and verify | VERIFIED |

At 08:05, the workflow is **PARTIAL**. Only at 08:09 can it complete if all other scoped conditions are met. Audits must retain the error history and actual timestamps.

### 16.2. Mover

Three months later, Lan transfers to Operations. HRIS updates department while keeping `ACTIVE`. IAM computes new desired state:

~~~text
Before:
  ERP: InvoiceRead
  Analytics: FinanceDashboardRead

After:
  ERP: no access
  Analytics: OperationsDashboardRead

Required actions:
  revoke ERP.InvoiceRead
  revoke Analytics.FinanceDashboardRead
  grant Analytics.OperationsDashboardRead
  verify active sessions / tokens as required
~~~

If Analytics grants the new permission yet ERP fails to remove the old one, the system must record **EXTRA_ACCESS** and continue remediation, not conclude Mover is complete.

### 16.3. Leaver

When Lan leaves, the IdP is disabled on time. However, Analytics still holds a signed-in session. The Leaver process must inspect Analytics' session/token revocation capabilities, local accounts/roles, and VPN/cloud rights if any. If unverified, keep an open exception.

**Lesson:** one identity can traverse many states and systems across its lifecycle. Orchestrating by **desired/observed state** and verifying each target reveals whether permissions are truly accurate after each change.

## 17. Operational Metrics

| Metric | Interpretation | Purpose |
| --- | --- | --- |
| **Provisioning completion rate** | Workflows with all mandatory targets verified / total in-scope workflows | Measures completion capability |
| **Time to access** | From eligibility milestone to `verifiedAt` of required permissions | Evaluates Joiner experience |
| **Deprovision latency** | From Mover/Leaver `effectiveAt` to `verifiedAt` of revoked access | Measures residual access risk |
| **Partial workflow rate** | Share of workflows with failed/unverified tasks | Surfaces integration issues |
| **Extra access count** | Target permissions outside valid desired access | Measures privilege creep and drift |
| **Unlinked/orphan account count** | Accounts unmapped to a valid identity/owner | Detects unmanaged accounts |
| **Connector error and retry rate** | Errors by target, error type, attempt count | Improves connector reliability |
| **Unknown permission count** | Actual rights lacking governed mappings | Expands governance coverage |
| **Stale event rejection rate** | Stale/duplicate events detected and prevented from acting | Verifies event ordering |
| **Service identity ownership coverage** | Share of connectors/workloads with valid owners | Reduces non-human identity risk |

When reporting, clearly define **scope of target systems**, risk levels, subject types, and timestamp calculations. Do not equate dispatched requests with enforced access.

## 18. Multi-System Provisioning Deployment Checklist

| Verification Question | Expected Evidence |
| --- | --- |
| Is there a valid HR/contract source per subject? | Source ID, status, `effectiveAt`, and owner |
| Are accounts at each system linked to the right identity? | Account linking table, anti-duplication rules |
| Are accounts separated from entitlements? | Separate tasks for creating users vs. assigning/removing roles |
| Is there a per-target desired-access model? | RBAC/ABAC policies, approvals, SoD |
| Are SSO and provisioning distinguished? | Architecture docs and per-connector responsibilities |
| Does each system document true capabilities? | SCIM/API/JIT/manual support, session revocation, limitations |
| Do tasks have idempotency and version guards? | Event IDs, desired versions, retry logic |
| Are effective dates and Joiner cancellations handled? | Activation schedules, current-source checks, cleanup |
| Does Mover remove old rights at all relevant targets? | Revoke tasks, observed state, and SoD |
| Does Leaver revoke sessions/tokens when needed? | Independent tasks and system evidence |
| Do workflows have partial/failed states? | Per-task outcomes, owners, and deadlines |
| Are manually granted permissions reconciled? | Drift detection, exception handling |
| Are connector credentials protected? | Least privilege, secret manager, rotation |
| Are revocation timing and quality measurable? | `effectiveAt`, `verifiedAt`, and KPI reports |
| Are logs sufficient for audit without leaking secrets? | Correlation IDs, policies, approvals, execution, verification |
| Is there a plan when SaaS lacks revocation APIs? | Manual tasks, compensating controls, SLAs |

## 19. Common Misconceptions

1. **"Creating a user in the IdP creates the user in every application."** Many apps have separate accounts, roles, and conditions.
2. **"If SSO sign-in works, permissions are right."** SSO authenticates; authorization and entitlements still require target-side verification.
3. **"SCIM success means all sessions/tokens are revoked."** SCIM scope varies by app; sessions/credentials often require separate mechanisms.
4. **"Only new permissions need to be granted when transferring departments."** Mover must remove old permissions that are no longer appropriate.
5. **"One `success` status for the whole workflow is enough."** Multiple systems can partially succeed; persist per-target results.
6. **"Retrying as many times as needed is harmless."** Without idempotency, retries can create duplicate accounts or permissions.
7. **"The event received last represents the latest state."** Events can arrive late; check source version and authoritative state.
8. **"Periodic access reviews alone handle Leavers."** Timely event-driven revocation remains essential.
9. **"Changing roles in the IdP always updates app roles instantaneously."** Mappings, caching, tokens, and sync introduce delays.
10. **"Service accounts can be governed completely via HRIS."** Workloads require dedicated owners and technical lifecycles.

## 20. Self-Assessment Questions

1. An employee has an IdP account and signs in via SSO successfully yet has no ERP account. Which layer has the issue?
2. Why is a table linking `identityId` to each application's own `accountId` needed?
3. An application supports SCIM Users yet does not support role provisioning. How should orchestration handle it?
4. A workflow spans five apps: four succeed while one retains old rights. Can it be marked complete?
5. What is the difference between desired entitlements and observed entitlements? Which discrepancy is riskier after Leaver?
6. Why can a Joiner event arriving late after a Leaver create a vulnerability? Which mechanisms prevent it?
7. When `HTTP 202 Accepted` is returned, what steps are needed before concluding provisioning is complete?
8. If granting a cloud role succeeds yet removing an old CRM role fails during Mover, why does rolling back the cloud role fail to solve the root problem?
9. Does SCIM `active = false` suffice to prove SaaS sessions have expired?
10. A service account calling provisioning APIs loses its owner due to departure. Which components must be handled without disrupting service?
11. When should pre-start-date provisioning be used, and how do you prevent early access activation?
12. List the minimum fields and evidence enabling auditors to conclude Leaver revoked access at each target.

## 21. Key Takeaways

**Multi-system provisioning** is the problem of orchestrating one identity across diverse accounts, roles, and integration mechanisms. A reliable process establishes **authoritative sources, stable identifiers, policy-driven desired access, per-system grant/revoke operations, actual state, and completion evidence**.

In the **Joiner–Mover–Leaver** lifecycle, IdP and SSO handle authentication, SCIM/APIs and connectors handle provisioning, while RBAC/ABAC and approvals decide valid permissions. **Idempotency, version guards, reconciliation, owned exceptions, auditing, and service identity governance** handle partial system failures. Only once access is verified for the right person, right role, and right time across required targets can IAM conclude provisioning is complete and reduce **residual access**.
