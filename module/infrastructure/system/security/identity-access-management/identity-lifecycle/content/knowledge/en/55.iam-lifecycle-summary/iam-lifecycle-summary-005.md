# Authorization Checklist in the IAM Lifecycle

> **Chapter:** IAM Lifecycle Summary  
> **Topic:** Checklist for designing, implementing, and verifying **authorization** in Identity and Access Management (IAM) systems. This lesson connects **Joiner–Mover–Leaver (JML)**, IdP, SSO, SCIM, RBAC/ABAC, service accounts, access reviews, auditing, and preventing residual access.

## 1. What Is the Authorization Checklist For?

**Authentication** answers "who is the accessing user or workload and how were they authenticated?". **Authorization** answers "which action is that subject allowed to perform on which resource, under what context?". After login, the application must still check permissions for every protected action.

For example, an employee can log into CRM via SSO yet only **view tickets belonging to their own team**. Being logged in does not permit editing another team's tickets, exporting all customers, or modifying admin roles.

### Learning Objectives

After this lesson, learners can:

1. Build an authorization checklist based on **subject – action – resource – context**.
2. Distinguish approved permissions (**desired entitlement**), assigned permissions, and **actual effective access** at target systems.
3. Control granting and revoking permissions across Joiner, Mover, Leaver, contractor, service, and workload events.
4. Coordinate IdP/SSO/SCIM with RBAC, ABAC, ACLs, token scopes, and access decision points.
5. Verify **least privilege, default deny, Segregation of Duties (SoD), temporary access, privileged access**, and prevent privilege accumulation.
6. Design negative tests for horizontal privilege escalation, vertical privilege escalation, cross-tenant access, and APIs.
7. Verify that revocation is effective and backed by audit evidence rather than trusting that a command succeeded.

### How to Use Checkboxes

- **PASS:** control is implemented with appropriate evidence.
- **FAIL:** condition not met; must have an assignee and priority.
- **PENDING/UNKNOWN:** sufficient evidence not yet collected; do not assume passed.
- **N/A:** not applicable; record clear justification and confirmer.

Each checkbox should link to an **owner, system, environment scope, risk level, evidence, check date, and remediation deadline**. Never mark PASS simply because a product has a feature that is not enabled, properly implemented, or tested.

## 2. Components Forming an Authorization Decision

| Component | Question | Example |
| --- | --- | --- |
| **Subject** | Who is requesting the action? | Employee EMP-0842; service principal deploy-api |
| **Action** | What does the subject want to do? | ticket:read, ticket:update, payment:approve |
| **Resource** | Which specific object is acted upon? | Ticket T-1742, transaction P-901, production bucket |
| **Context** | Accompanying conditions? | Tenant, timestamp, HR status, device, sensitivity level |
| **Policy** | Which rule permits or denies? | Role Support-Agent; department=Support; owner=subject |
| **Entitlement** | Which permissions are assigned or effective? | Role CRM-Viewer, ACL on document |
| **Decision** | Is the action allowed? | PERMIT or DENY, with policy ID |
| **Enforcement** | Which component blocks denied requests? | API gateway, backend service, database policy |
| **Evidence** | Evidence and accountable party? | Decision log, policy version, approver, readback |

Authorization must bind to **specific objects**. Asking "does the user have role Support-Agent?" is usually not enough. You must also answer: which tenant and team does this ticket belong to, is it closed, and is editing allowed in that state?

### 2.1. RBAC, ABAC, ACL, and Effective Access

| Mechanism | How It Works | Strengths | Risks to Check |
| --- | --- | --- | --- |
| **RBAC** | Roles map to sets of actions | Manage permissions by job role | Overly broad roles, unrevoked old roles |
| **ABAC** | Decisions based on subject/resource/context attributes | Finer-grained control by data and conditions | Wrong/stale attributes, complex policies |
| **ACL** | Resources store lists of permitted subjects/groups | Suits specific shared documents or objects | Direct grants hard to find and easy to miss |
| **Relationship-based control** | Decisions based on subject–resource relationships | Suits owners, project members, assignees | Unremoved old relationships, unintended graph paths |
| **Scopes/claims** | Permission scopes or claims inside tokens | Useful for APIs and federation | Live tokens, stale claims, broad scopes, or wrong audience |

**Desired access (D)** is access valid under policy and approvals. **Actual effective access (A)** is what the system truly allows after evaluating roles, groups, ACLs, policies, and tokens/sessions. When designing grant/revoke flows, compare both sets to detect missing or excess access:

~~~text
grantCandidates  = desired - actualEffective
revokeCandidates = actualEffective - desired
unchanged        = actualEffective ∩ desired
~~~

This is a logical model. One permission can come from multiple paths (two groups, one ACL, and one key); **removing one grant path does not guarantee effective access disappears**. With deny policies or ABAC conditions, having a role present does not prove an action is allowed either. Policy combination rules such as allow/deny precedence must be explicitly specified per product rather than guessed.

## 3. Control Diagram for an Access Request

In policy-based access control, we typically distinguish **PAP** (policy administration point), **PIP** (attribute source), **PDP** (policy decision point), and **PEP** (policy enforcement point). These roles may reside within one application rather than necessarily being four separate services.

~~~mermaid
flowchart TD
    U["User / Service / Workload"] --> AUTHN["Authentication: IdP / SSO / Credential"]
    AUTHN --> REQ["Request: subject, action, resource, context"]
    REQ --> PEP["PEP: API / Backend / Resource boundary"]
    PEP --> PDP["PDP: Evaluate policy"]
    PAP["PAP: Approved policy"] --> PDP
    PIP["PIP: HR / IdP / DB / resource ownership"] --> PDP
    PDP -->|PERMIT| PEP
    PDP -->|DENY or UNKNOWN| PEP
    PEP -->|Allow after check| RESOURCE["Protected resource"]
    PEP -->|Reject| REJECT["Do not perform action"]
    PEP --> AUDIT["Audit / Metrics / Reconciliation"]
    PDP --> AUDIT
~~~

**Important:** requests evaluated as DENY or lacking sufficient data to prove valid access **must not pass** the enforcement point. A system cannot merely hide buttons in the UI; the backend must re-evaluate permissions upon receiving requests.

### 3.1. Policy Architecture Checklist

- [ ] Inventory exists of protected resources and actions; every sensitive API/business flow has an enforcement check.
- [ ] **Default deny** applies when no valid permission exists or required data is untrustworthy.
- [ ] Authoritative sources exist for attributes like HR status, tenant, team, resource owner, and environment.
- [ ] Policies are versioned, with owners, approval workflows, testing, and rollback capability.
- [ ] Decisions are enforced **on the trusted server side** (server/API/data boundary), not only in the UI.
- [ ] Even if a gateway checks scopes, downstream services verify resource-level permissions when scopes are insufficient for object-level decisions.
- [ ] Policies clearly specify role inheritance, nested groups, deny/allow precedence, and direct grants.
- [ ] Systems handle policy/attribute lookup failures safely: never silently permit access because an authorization backend temporarily errored.
- [ ] Token-derived permissions are verified for validity, issuer, audience, and appropriate scopes; never trust client-asserted roles/tenants.
- [ ] Critical decisions are logged and effective permissions reconciled against approved sources.

### 3.2. Pseudocode for Per-Object Permission Checks

~~~text
function canUpdateTicket(principal, ticket, context):
    if principal.authenticated != true:
        return DENY
    if principal.status != ACTIVE:
        return DENY
    if principal.tenantId != ticket.tenantId:
        return DENY
    if "ticket:update" not in effectivePermissions(principal, context):
        return DENY
    if principal.teamId != ticket.assignedTeamId:
        return DENY
    if ticket.state == ARCHIVED:
        return DENY
    return PERMIT

function updateTicket(request):
    principal = verifyAuthentication(request)
    ticket = loadTicketFromTrustedStore(request.ticketId)
    if ticket == null:
        rejectRequest()
    if canUpdateTicket(principal, ticket, trustedContext(request)) != PERMIT:
        rejectRequest()
    performUpdate(ticket, validatedInput(request))
~~~

This is **pseudocode to illustrate principles**, not a complete implementation. Depending on the system, ensure checks and updates are free of race conditions (e.g., permissions or resource state changing between check and write), keeping them transactionally consistent or applying appropriate verification controls. Clients must never self-assert tenant or role to bypass server checks.

## 4. Role, Policy, and Least-Privilege Design Checklist

### 4.1. Entitlement Catalog

- [ ] Every entitlement has a **stable name**, action description, resource scope, sensitivity level, and owner.
- [ ] Reviewed role → entitlement mapping exists; avoid vague labels like "standard access" when verification is needed.
- [ ] Separate view, create, edit, delete, approve, data export, and configuration admin permissions.
- [ ] Roles are scoped by application, environment, business unit/tenant, or dataset where needed.
- [ ] Never grant system-wide admin roles merely because a task requires editing one object.
- [ ] Sensitive permissions and data exports are governed differently from baseline read access when risk demands.
- [ ] Explicitly define behavior when a person holds multiple roles/groups or hits a deny policy.
- [ ] An owner governs the role catalog, updates policies, and assesses impact before expanding access.
- [ ] Remove roles that no longer have an owner, active application use, or business basis.

### 4.2. RBAC Must Pair with Business Context

Example of three roles in a payment management application:

| Role | Permissions | Constraints |
| --- | --- | --- |
| **Payment-Viewer** | View permitted information | Scoped by tenant and data boundary |
| **Payment-Creator** | Create payment requests | Cannot self-approve the same transaction |
| **Payment-Approver** | Approve requests | Only transactions within delegated authority |

An application may allow a user to hold multiple roles, yet Segregation of Duties must prevent **creating and self-approving** a payment if policy requires independent actors. Checking whether two roles coexist is sometimes insufficient: policies may allow holding both roles while enforcing **creator != approver** per transaction. Define both static SoD (within role sets) and dynamic SoD (at transaction execution).

### 4.3. ABAC Must Control Attribute Sources

~~~text
Rule: canReadCustomer
  subject.employmentStatus == "active"
  AND subject.department == "Support"
  AND subject.tenantId == resource.tenantId
  AND resource.classification != "restricted"
  AND context.deviceTrusted == true
~~~

This is a policy example, not a product-specific syntax. If HR processes a Mover yet the app caches the old department, policy can make wrong decisions. Define attribute **freshness**, authoritative source, sync mechanism, missing-data behavior, and enforcement point. For sensitive data, failing open when an attribute source is missing is a critical flaw.

### 4.4. Segregation of Duties and Exception Checklist

- [ ] List of conflicting SoD permission/action pairs exists, approved by business owners.
- [ ] Check SoD before granting, on Mover, and when the role catalog changes.
- [ ] Check SoD on **effective permissions**, including multiple accounts, nested groups, and direct grants in scope.
- [ ] Dynamic SoD controls exist for workflows requiring distinct creators and approvers.
- [ ] Exceptions have a reason, appropriate independent approver, scope, owner, and expiration date.
- [ ] Temporary access expiration triggers actual revocation and verification, not just reminder emails.
- [ ] Procedures exist for using and post-auditing emergency privileges (break-glass) where applicable.
- [ ] Standing admin rights are reviewed and reduced to JIT/PAM access where feasible.

## 5. Grant Checklist: From Request to Actual Access

**Grant** begins when access is justified; it ends when the app allows the exact actions in the exact scope without generating out-of-policy privileges.

### 5.1. Request and Approver Verification

- [ ] Request specifies `subjectId`, `resourceId`, action/entitlement, environment, reason, and effective time.
- [ ] Subject holds a valid relationship status from an authoritative source (HRIS/sponsor/workload registry).
- [ ] Target app account maps to the exact subject; do not rely solely on mutable emails/names.
- [ ] Existing permissions are checked to avoid duplicate grants or unmanaged grant paths.
- [ ] Authorized parties review requests as manager/data owner/app owner.
- [ ] Sensitive or out-of-standard-role access receives independent approval and SoD checks.
- [ ] Time-bound access specifies `expiresAt`, owner, and expiration handling mechanism.
- [ ] Every decision records policy version, approver, scope, and justification.

### 5.2. Execution and Verification

- [ ] IAM/IGA determines the **desired entitlement set**, rather than merely sending "add user".
- [ ] Channel defined for each grant: IdP group, SCIM Group, app API, cloud IAM, ACL, or manual task.
- [ ] App account is provisioned with the right user ID; no duplicate accounts outside source systems.
- [ ] SCIM/API requests carry correlation IDs, results are stored, and errors are handled.
- [ ] If manual app work is needed, assign an owner, deadline, and post-grant evidence.
- [ ] Actual groups, roles, direct grants, and ABAC conditions are **read back**.
- [ ] Negative tests verify the user did not automatically gain unapproved privileges.
- [ ] Close workflow only once state is verified; if sync is asynchronous, keep pending verification.

### 5.3. Joiner Example

A new employee named Huong is verified by HR, ID `EMP-0842`, joining Support on December 1. IAM maps the subject to a CRM account and role **Support-Agent**. The role allows reading/updating tickets **belonging to Huong's team**, not exporting all customers. A separate request for export requires data owner approval and a time limit.

**PASS criteria:** identity matches the person, account activates from the permitted date, effective permissions work on valid tickets, other teams' tickets are denied, export is denied without approval, and outcomes are stored as evidence.

Testing only "CRM login succeeded" is insufficient: that is an authentication test; it does not prove authorization.

## 6. Mover Checklist: Revoke Old Access, Grant Right New Access

**Mover** is a change in role, department, project, level, data scope, or engagement. If systems only assign new roles without reviewing old ones, users accumulate privileges over time (*privilege accumulation*).

### 6.1. Checklist for Identifying Permissions to Change

- [ ] Mover event confirmed from an authoritative source with `subjectId`, `sourceVersion`, and effective time.
- [ ] Identity ID remains stable across email, title, display name, or manager changes; avoid creating a second account.
- [ ] Recalculate **all target permissions** from post-transfer roles, attributes, projects, and resources.
- [ ] Inventory **pre-transfer** effective permissions in each app, including direct grants, ACLs, and non-IdP roles.
- [ ] Compare target permissions against actual permissions; identify additions and revocations.
- [ ] Check SoD between old and new permissions; identify risks of holding both roles simultaneously.
- [ ] Temporary handover permissions have a reason, owner, approver, scope, and `expiresAt`.
- [ ] Determine revoke/grant execution order based on risk and business continuity.
- [ ] Inspect open tokens/sessions carrying old claims, scopes, or cached permissions; apply refresh or blocking where needed.
- [ ] Re-query actual entitlements and resolve discrepancies until complete.

### 6.2. Mover Example

Huong transfers from Support to Finance. Old permissions include **tickets:read**, **tickets:update**, and a separate ACL allowing **customers:export**. Valid new permission is **finance:reports:read**; **payments:approve** requires separate approval.

~~~text
Actual before:
  CRM: tickets:read, tickets:update, customers:export
  Finance: (none)

Desired after move:
  CRM: (none)
  Finance: finance:reports:read

Plan:
  REVOKE CRM group Support-Agent
  REVOKE CRM direct ACL customers:export
  GRANT Finance role Finance-Viewer
  VERIFY effective access in both applications
~~~

**Conclusion:** Mover is incomplete if the export ACL remains, even after the Support-Agent group is removed. If Finance-Viewer accidentally grants payment approval, fix the role catalog/policy and remediate actual permissions before marking complete.

### 6.3. Access Transition Timing Checklist

| Scenario | Required Check |
| --- | --- |
| Scheduled department transfer | Old access expires on schedule; new access starts on schedule |
| Move to privileged role | SoD, MFA/step-up, JIT access, approver, and privileged sessions |
| Cross-tenant/legal-entity transfer | Do not retain read access to old tenant data without separate justification |
| Holding old and new roles for handover | Time-bound exception, restricted scope, and auto-revocation |
| Returning to prior role | Permissions recalculated under current policy, not blindly restoring historical grants |
| Direct grants in applications | Reconcile app entitlements, not just IdP groups |

## 7. Leaver Checklist: Revoking Effective Access and Preventing Residual Access

**Leaver** is the termination of a relationship or assigned access. For employees/contractors, the source is typically HR or a sponsor. For service accounts, the source is workload lifecycle or owner decision.

### 7.1. Before Revocation Time

- [ ] Leaver event comes from an authoritative source with clear effective timestamp and timezone.
- [ ] Distinguish planned Leaver from urgent termination; priorities and authorities are defined.
- [ ] Map covers IdP, SaaS, repositories, cloud, databases, VPN, and local accounts.
- [ ] Permission inventory includes groups, roles, ACLs, direct grants, API scopes, PATs/API keys, and admin rights.
- [ ] Identify Leaver-owned resources needing handover so accounts are not kept active merely to retrieve data.
- [ ] Owners and handling paths exist for apps lacking SCIM/API.
- [ ] Record source state version so stale Joiner/Mover jobs cannot re-grant access after Leaver.

### 7.2. When Leaver Takes Effect

- [ ] Disable identity/SSO and block new logins within IdP capabilities.
- [ ] Revoke roles/groups/ACLs at **each app**, including permissions independent of IdP groups.
- [ ] Disable or deprovision app accounts via SCIM/API or verified manual steps.
- [ ] Check and revoke related API tokens, PATs, SSH keys, certificates, refresh tokens, and sessions per each system's capabilities.
- [ ] Block local access, VPN, remote access, and secondary accounts if they still yield invalid access.
- [ ] Transfer ownership of workflows, dashboards, repos, data, and automations.
- [ ] Handle record/data retention policies separately from access blocking decisions.
- [ ] For offline targets, apply available risk mitigations and keep exceptions open until evidenced.

### 7.3. After Revocation Time

- [ ] Read back IdP and each application's state; note which systems verified successfully.
- [ ] Reverse-reconcile app accounts, ACLs, and tokens against valid identities to catch orphan accounts.
- [ ] Verify app sessions and standalone tokens no longer allow invalid access per defined mechanisms.
- [ ] Confirm no new grants came from stale job retries; remediate and investigate if any occurred.
- [ ] Evidence includes `eventId`, `effectiveAt`, action, target, outcome, `verifiedAt`, and owner.
- [ ] Unverified items stay `PARTIAL`/`UNKNOWN` with deadlines and assignees.

**Why is disabling the IdP not enough?** SSO handles federated authentication, yet SaaS apps may retain standalone sessions, API keys, or local accounts. SCIM may update a user's `active` attribute without necessarily invalidating all target tokens/sessions. An entitlement may also be granted directly outside the IdP. Therefore, Leaver finishes only when **in-scope access paths are verified blocked**, or exceptions are accurately tracked and managed.

### 7.4. Distinguishing Access Revocation from Data Deletion

An application may need to keep inactive records for transaction history, handover, or retention compliance. **Disable account/revoke access** blocks invalid actions. **Delete/purge data** is a separate decision with its own basis, retention period, and procedure. Never delete data arbitrarily just upon receiving a Leaver event.

## 8. Authorization Enforcement Checklist for Apps, APIs, and Data

IAM flows decide who should have permissions, yet **applications enforce authorization on every request**. If enforcement checks are flawed, an accurate role catalog and provisioning still fail to protect data.

### 8.1. Server-Side Authorization Checklist

- [ ] Every endpoint/action enforces appropriate permission checks, not merely login authentication.
- [ ] Users cannot tamper with `userId`, `objectId`, or `tenantId` parameters to access others' resources (*BOLA/IDOR*).
- [ ] APIs verify **object-level authorization** after loading resources from a trusted store.
- [ ] APIs verify **function-level authorization**: admin, approve, export, delete, and batch routes cannot be invoked by lower roles.
- [ ] Sensitive body fields (`ownerId`, `role`, `price`, `tenantId`, `approvedBy`) cannot be updated merely because the client sent values.
- [ ] Lists and searches return only data within permitted scope; never filter solely in the UI.
- [ ] For downloads/exports, permissions and data scopes are checked both when creating jobs and when downloading results.
- [ ] WebSockets, GraphQL, background jobs, webhooks, and legacy endpoints apply controls equivalent to REST.
- [ ] File permissions, signed URLs, and storage resources have appropriate scopes/lifetimes; no policy-bypass download paths.
- [ ] Tenant isolation policies are evaluated at server/data layers; client-sent `tenantId` is not proof of tenant membership.
- [ ] When policies/attributes are missing or the authorization service fails, apps **fail closed** for protected actions.
- [ ] Negative tests cover unauthorized users, non-existent objects, and object state changes.

### 8.2. Do Not Confuse URL Checks with Object Checks

**Flawed control example:**

~~~text
GET /api/tickets/T-1742
  requireLogin()
  return findTicket("T-1742")
~~~

If changing the ID in the URL lets a user read another tenant's ticket, the system suffers from **Broken Object Level Authorization (BOLA)**. A sounder check:

~~~text
GET /api/tickets/T-1742
  principal = verifiedPrincipal()
  ticket = findTicket("T-1742")
  require ticket is visible to principal
  require principal can "ticket:read" on ticket
  return projectionOfAllowedFields(ticket, principal)
~~~

**Note:** returning different details for "resource not found" versus "access denied" may not be desirable, as messages and timing can leak data existence. API behavior should be unified per security model and product requirements.

### 8.3. API Token and Service-to-Service Checklist

- [ ] Resource servers verify issuer/audience/signature/expiration or use appropriate token introspection.
- [ ] APIs check required scopes/permissions **per action** rather than treating any valid token as full access.
- [ ] A service token is accepted only for its intended audience, tenant, and environment.
- [ ] For delegated (*on-behalf-of*) tokens, systems distinguish client permissions from user permissions without self-elevating scopes.
- [ ] Machine-to-machine tokens have dedicated workload identities and owners; never borrow employee tokens.
- [ ] Mechanisms exist to revoke, rotate, end TTLs, and detect ownerless credentials.
- [ ] Do not trust headers like `X-User-Role` or `X-Tenant` from clients unless set, protected, and verified by a trusted component.
- [ ] Non-browser/non-SSO API paths are included in Leaver and incident response inventories.

### 8.4. Multi-Tenant and Ownership Checklist

| Action | Suggested Permission Condition | Negative Test |
| --- | --- | --- |
| View ticket | Same tenant and assigned team | Tenant A user cannot read Tenant B ticket |
| Edit ticket | Has `ticket:update` and ticket in scope | Read-only user still cannot edit |
| Approve payment | Has `approve` in assigned unit, SoD check | Creator cannot approve own transaction if prohibited by policy |
| View HR record | Has permission for right data group | Manager cannot read records outside management scope |
| Export report | Has export permission and data scope | Viewer role cannot call export endpoint |
| Share document | Has share permission and recipient controls | Cannot grant access to out-of-policy tenants or emails |

These are design templates to adapt per product; exact permissions and conditions must derive from real business logic. Policy decisions should be **centralized** where feasible while still enforced at points able to block actions and understand resources.

## 9. Service Accounts, Contractors, and External Identities Checklist

Authorization policies must cover both **humans** and **workloads**. Employees have JML events from HRIS; contractors have end dates and sponsors; service accounts derive lifecycles from projects, pipelines, services, or operational platforms.

### 9.1. Service Accounts, Service Principals, and Workload Identities

- [ ] Every workload has an explicit ID, owner, usage purpose, environment, resources, and review date.
- [ ] Prefer managed identities, federation, or short-lived credentials where infrastructure supports them; limit non-expiring static secrets.
- [ ] Service principals receive only the scopes and roles needed for one workload; dev and production are separated per policy.
- [ ] Never assign system-wide Owner/Admin roles just to deploy one application.
- [ ] If a pipeline must read secrets, grant read access only to approved secrets or secret groups.
- [ ] Authorized parties approve changes to roles, audiences, trust relationships, and scopes.
- [ ] Never use an engineer's personal PAT as a long-term grant path for CI/CD.
- [ ] Processes exist to review unused permissions, keys, idle workloads, and accumulated roles.
- [ ] When a workload changes purpose or transfers teams, execute **Mover**: remove old permissions, grant new scopes, verify.
- [ ] When retiring a workload, execute **Leaver**: revoke unused roles, trusts, keys, and credentials; read back on cloud/services.
- [ ] When an owner leaves, transfer ownership and review secrets, tokens, and trusts; never leave orphan service accounts.

Example: a CI pipeline only needs to release service A. Deploy permission for the entire cluster or read access to service B's secrets is excessive. When the pipeline switches to service C, revoke A's permissions and grant C's per process, even if the pipeline still runs successfully using the old role.

### 9.2. Contractors, Partners, and Enterprise Customers

- [ ] External identities have an internal sponsor/owner and an accepted verification source.
- [ ] Contractual data scope, tenant, project, and duration are clearly documented.
- [ ] Permissions are tightly job-scoped and do not automatically inherit internal employee privileges.
- [ ] Expiration dates and revocation triggers exist when contracts/sponsors end or project scopes change.
- [ ] Cross-organization/cross-tenant sharing requires dedicated policies and accountable approvers.
- [ ] Mechanisms exist to review guests, collaborator accounts, and external sharing links.
- [ ] When sponsors change, transfer ownership or revoke access if no one reconfirms business need.
- [ ] Reconcile target app users against partner registries to spot forgotten external accounts.

### 9.3. Break-Glass and Special Administrative Privileges

- [ ] Emergency accounts have an inventory, owner, justification, and minimal scope needed for recovery.
- [ ] Only designated personnel may use credentials per runbook; activity is monitored and logged.
- [ ] Usage time limits and post-use credential rotation/session revocation mechanisms exist per policy.
- [ ] Post-use audits confirm actions taken and remaining permissions.
- [ ] Emergency access never becomes a shortcut to bypass routine authorization or skip Leaver.

## 10. Access Review and Reconciliation Checklist

**Access review** is when accountable parties confirm whether existing permissions remain appropriate. A review is operationally complete only when **revocation** decisions are applied and verified.

### 10.1. Preparing Review Data

- [ ] Inventory actual accounts/entitlements in target systems, not only IdP group lists.
- [ ] Each grant maps to a valid `subjectId`/`workloadId`, resource, permission, owner, and grant source if possible.
- [ ] Direct grants, nested groups, local accounts, API keys, service principals, and shared access are included.
- [ ] Legitimate usage data supports review decisions, without automatically equating "used" with "needed".
- [ ] Classify high-risk, privileged, export, cross-tenant, and non-expiring permissions.
- [ ] Reviewers have sufficient business context, with processes handling reviewer conflicts of interest.
- [ ] Systems allow reviewers to keep, revoke, reduce scope, or request additional justification.

### 10.2. Closing an Access Review

- [ ] "Revoke" decisions generate actionable tasks per target system.
- [ ] Actual outcomes are read back; confirm roles/ACLs/tokens are gone or exceptions handled.
- [ ] Temporary grants are checked against `expiresAt` and auto-revoked upon expiration.
- [ ] Users absent from HRIS yet active in apps are detected and assigned to owners.
- [ ] Permissions not linked to a valid subject or owner are flagged **orphan/unknown** for remediation.
- [ ] "Keep" permissions have approvals, justifications, and next review cycles.
- [ ] Reviews log reviewer, review date, policy, decision, remediation action, and `verifiedAt`.

### 10.3. Bidirectional Reconciliation

~~~mermaid
flowchart LR
    SRC["Identity source + Access policy"] -->|Compare desired access| TARGET["IdP / SaaS / Cloud / Database"]
    TARGET -->|Read back users, roles, ACLs, tokens| RECON["Reconciliation"]
    SRC --> RECON
    RECON --> GAP["Discrepancies: missing / excess / orphan / expired"]
    GAP --> REMEDY["Owner handles, updates, or revokes"]
    REMEDY --> TARGET
    TARGET --> VERIFY["Re-verify and store evidence"]
~~~

**Source → target** catches valid accounts/permissions not yet provisioned or old permissions not yet revoked. **Target → source** catches local accounts, direct grants, and ownerless service identities. For apps lacking read APIs, human-confirmed manual checks may be needed with documented limitations.

## 11. Orchestration Failure, Consistency, and Retry Safety Checklist

Systems in IAM do not share a single transaction. The IdP may update a group while CRM fails; a webhook may arrive twice; a Mover job may retry after Leaver.

### 11.1. Workflow State Model

| Sample State | Meaning |
| --- | --- |
| **PENDING_APPROVAL** | Needs valid decision before granting |
| **APPROVED** | Access approved but not yet proven provisioned |
| **IN_PROGRESS** | Applying changes across target systems |
| **PENDING_VERIFICATION** | Target responded, awaiting actual state readback |
| **PARTIAL** | Some systems reached target state, others have not |
| **FAILED** | Action failed, needs owner/escalation |
| **COMPLETED** | Actual access matches target and evidence stored |
| **REJECTED** | Request denied per policy |

State names may vary across products. Crucially, **approved**, **request sent**, **ACK received**, and **actual permissions verified** must never be treated as the same state.

### 11.2. Technical Checkboxes

- [ ] Every event/request has an ID for **idempotency**: retries never create duplicate accounts/roles or out-of-target grants.
- [ ] Bind `sourceVersion`, `policyVersion`, and `effectiveAt` to access decisions.
- [ ] Before granting or retrying, verify identity remains valid per latest state; Leaver cannot be re-granted by an old Mover.
- [ ] Connectors handle timeouts, 429/rate limits, and 5xx with bounded retries and backoff.
- [ ] Account mapping errors, missing execution permissions, policy errors, or bad source data route to human owners.
- [ ] Never treat an API success response as readback; perform actual entitlement queries.
- [ ] Track status per target and store correlation IDs for requests.
- [ ] Risk-classified SLA deadlines exist, especially for revoking sensitive access or urgent Leavers.
- [ ] When verification is impossible, keep status `PARTIAL`/`UNKNOWN` and notify the proper owner.
- [ ] Periodic reconciliation detects drift even when event pipelines operate normally.
- [ ] Connectors/automations run with least privilege; credentials and logs never expose secrets.

### 11.3. Post-Leaver Race Condition Example

~~~text
09:00  HR issues MOVER v17: Support -> Finance
09:01  Finance grant job v17 times out, queued for retry
09:02  HR issues LEAVER v18, effective immediately
09:03  Leaver disables account and revokes permissions
09:04  Finance grant job v17 retries
~~~

If job v17 applies blindly, it can re-grant Finance to someone who already left. A proper workflow must check **source version and latest state**, discard v17 or recompute target from v18, block grants once the identity is terminated, and reconcile after concurrent tasks.

### 11.4. When a Target System Cannot Revoke Immediately

For an urgent Leaver while a SaaS app is offline:

1. Record the exact unconfirmed system and risk level of remaining permissions.
2. Block all controllable access paths (IdP, VPN, gateway, tokens/keys if controllable).
3. Alert the owner, escalate per runbook, and keep the case open.
4. Once the app recovers, complete revocation and **read back effective permissions**.
5. Record the timestamp when loss of access was actually confirmed; do not substitute request dispatch time.

## 12. Authorization Testing Checklist

Tests must use **authorized test accounts and test data**. Always verify one permitted case and corresponding denied cases; UI-only testing is insufficient.

### 12.1. Core Testing Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| AZ-01 | User in right tenant, right team, role has `ticket:read` | Reads only tickets within scope |
| AZ-02 | User with Viewer role tries calling update API | Backend denies, data unchanged |
| AZ-03 | User swaps `ticketId` to another person's ticket | Cannot read/edit out-of-scope object |
| AZ-04 | Tenant A user sends Tenant B `tenantId` in request | No Tenant B data or permissions |
| AZ-05 | User without admin role calls admin endpoint | Server rejects, even on direct API call |
| AZ-06 | User with create right tries to self-approve created transaction | Denied if prohibited by SoD policy |
| AZ-07 | Unapproved export permission calls export API | Denied; export file not created or downloaded |
| AZ-08 | Group removed yet direct grant remains | Reconciliation detects active access, revoke not PASS |
| AZ-09 | Mover changes role; token holds old claims | Old access blocked per designed refresh/revocation mechanism |
| AZ-10 | Leaver disabled in IdP; app has local account | Local account no longer grants access |
| AZ-11 | Leaver holds standalone PAT/API key | Credential revoked/blocked and verified |
| AZ-12 | App/PDP lacks critical ABAC attribute | Denied safely per policy |
| AZ-13 | API returns multi-page lists | Every page filters strictly within data scope |
| AZ-14 | Export job runs asynchronously | Scopes checked at request, execution, and download per design |
| AZ-15 | Temporary access passes `expiresAt` | Action no longer permitted after expiry; revoke logged |
| AZ-16 | Old Mover job retries after Leaver | Role/account not re-granted |
| AZ-17 | Project A service account calls Project B API | Denied by scope/audience/resource |
| AZ-18 | Object owner/tenant changes concurrently with request | Does not bypass check due to race or stale cache |

### 12.2. Positive and Negative Test Pairs

Suppose **transaction approval** policy states: approver must be in valid tenant, hold `approve` permission, be within delegated limit, and not be the transaction creator.

| Test | Condition | Result |
| --- | --- | --- |
| Positive | Approver in right tenant, within limit, different from creator | PERMIT |
| Negative 1 | Viewer in right tenant, lacks `approve` | DENY |
| Negative 2 | Approver has right role but wrong tenant | DENY |
| Negative 3 | Approver is also the creator | DENY |
| Negative 4 | Approver exceeds limit | DENY |
| Negative 5 | Moved roles; `approve` permission should be revoked | DENY |
| Negative 6 | Authorization backend lacks trustworthy tenant data | DENY or safe blocking handling |

The goal is testing **decision conditions** rather than merely checking whether an endpoint returns success or failure codes. Also verify data remains unmodified in DENY cases.

### 12.3. Frequently Missed Pitfalls

- **UI hides button, API does not block:** user calls API directly and still performs the action.
- **BOLA/IDOR:** swapping an ID in the URL reads someone else's data.
- **BFLA:** low-privilege user invokes admin functions.
- **Mass assignment:** write request body contains `role` or `ownerId` and the app updates per client input.
- **Leaks via search/list:** detail endpoints check permissions, yet search, export, or counts disclose out-of-scope data.
- **Stale cache:** roles or attributes changed, yet sessions, tokens, or decision caches still use old permissions.
- **Background jobs:** scope valid when creating export, yet missing scope and recipient checks at execution or download.
- **Group nesting:** permission continues through another group after removing the first group.

## 13. Auditing, Monitoring, and Metrics Checklist

Authorization needs an evidence chain connecting **decision origin** to **actual state**. Do not merely count executed requests, because unauthorized permissions can sit unused for long periods without new login events.

### 13.1. Minimum Evidence Data

| Field | Purpose |
| --- | --- |
| requestId / eventId / subjectId | Link request, identity, and JML event |
| source / sourceVersion / effectiveAt | Authoritative source, version, effective milestone |
| resourceId / action / scope | Identify exact permission on exact resource |
| policyId / policyVersion | Explain evaluated rules and outcome |
| requestedBy / approvedBy / businessOwner | Accountability and approvals |
| desiredBefore / desiredAfter | Target for grant, update, or revocation |
| targetAccountId / connectorRequestId | Link decision to target system action |
| actualAfter / verifiedAt | Post-change actual access and verification time |
| exceptionOwner / expiresAt / resolvedAt | Track exceptions, temporary access, and remediation |

Example verification record after Mover:

~~~yaml
reviewId: IAM-MOVER-2026-0183
subjectId: EMP-0842
sourceEventId: HR-2026-0279
sourceVersion: 18
effectiveAt: "2026-11-23T09:00:00+07:00"
targetSystem: crm-production
action: REVOKE
entitlement: customers:export
grantSourcesBefore:
  - group: Data-Exporters
  - directAcl: customer-export
desiredAfter: DENY
operationResult: SUCCESS
actualAfter: DENY
verifiedAt: "2026-11-23T09:03:10+07:00"
verifiedBy: iam-reconciler
exception: null
~~~

This is an **illustrative business record**, not a standard schema of SCIM, RBAC, or a specific IGA product. The value *actualAfter: DENY* requires proper verification—such as reading back entitlements and testing allowed API behavior in a suitable environment; recording DENY solely from an update outcome is insufficient.

### 13.2. Questions for Operators and Auditors

- [ ] Does every grant/revoke have a subject, requester or JML source, owner, and policy version?
- [ ] Can you trace why a user currently holds access and **which path produced it**?
- [ ] Does every sensitive permission have an active approval and an expiration or review cycle?
- [ ] Do access reviews prove that revoke actions actually executed?
- [ ] Are permissions from manual grants, ACLs, and tokens included in the inventory?
- [ ] Do systems log significant denials or anomalous access with just enough detail to investigate?
- [ ] Are logs protected, with retention periods and authorized accessors per policy?
- [ ] Are passwords, private keys, raw access tokens, and unnecessary personal data excluded from logs?
- [ ] Do discrepancies have an owner, priority, deadline, remediation timestamp, and readback?
- [ ] Do Leaver reports distinguish *IdP disabled* from *all apps and tokens verified revoked*?

### 13.3. Metrics to Track

| Metric | Interpretation |
| --- | --- |
| **Grant correctness** | Percentage of actual entitlements matching approved permissions |
| **Mover stale-entitlement rate** | Percentage of Movers keeping old permissions past processing window |
| **Revoke latency** | From required revocation milestone until the last target confirms loss of access |
| **Orphan account/grant count** | Accounts/permissions not mapped to a valid identity/workload or owner |
| **Temporary access overdue** | Temporary access remaining effective past `expiresAt` |
| **SoD violation count** | Conflicting permissions or transactions not yet resolved per policy |
| **Direct grant coverage** | Percentage of systems able to inventory and reconcile ACLs/out-of-role grants |
| **Review remediation completion** | Percentage of rejected review permissions actually revoked |
| **Authorization test coverage** | Share of sensitive resources/actions with appropriate negative tests |
| **Partial/failed workflow rate** | Percentage of changes not yet verified across all required target systems |
| **Policy drift** | Divergence between desired policies and actively enforced policies/permissions |

Every metric must specify **denominator, scope, timing, and measurement source**. Set SLAs by resource sensitivity, target system capabilities, and risk level; avoid one rigid threshold for all systems. Never use IdP processing speed as total access revocation time if other applications remain unverified.

## 14. Capstone Exercise: Financial Permissions Through JML

Suppose a system includes an HRIS, an IdP using OIDC SSO, a CRM with SCIM, a Finance app with a dedicated role API, and a CI pipeline using a service principal.

**Employee:** Huong, `subjectId` EMP-0842. **Initial role:** Support-Agent; permitted to view and edit Support team tickets. **New role:** Finance-Analyst; read-only financial reports within scoped tenant. **Sensitive permission:** `payments:approve` requires an independent approver and business limits.

### 14.1. Scenario A — Joiner

HR verifies the start date; IAM creates the IdP account and provisions CRM. Policy grants Support-Agent; Huong can read only her own team's tickets. When Huong calls the API to edit another tenant's ticket, PEP/PDP denies and the backend makes no changes. A request to export all customer data must be approved separately by the data owner.

**Checklist to prove:** accurate identity, accurate account mapping, actual access matches approved role, object-level and tenant-level authorization work, out-of-scope requests are DENIED.

### 14.2. Scenario B — Mover

Huong moves to Finance. IAM recalculates `D` from the new role, removes Support-Agent and any related direct grants, and grants Finance-Analyst. If Huong previously held a direct ACL allowing `customers:export`, removing the Support group **does not resolve the ACL**; the direct grant must be queried and revoked.

In the Finance app, Huong can view her tenant's reports yet cannot approve payments. If approval is needed, the owner must approve, check SoD, and define scope and duration. Negative testing must verify Huong cannot call the approve API simply by changing `role` in the request body or hitting the endpoint directly.

**Checklist to prove:** old permissions expired, new permissions right-sized, SoD complies with policy, no sessions/tokens retaining old access outside design.

### 14.3. Scenario C — Leaver

HR records the termination date. At the effective time, IAM disables IdP, deprovisions CRM via SCIM, revokes Finance roles via API, and inspects related direct ACLs, PATs, and sessions. Dashboards owned by Huong transfer to a new owner. If CRM is offline, the workflow stays in `PARTIAL` and alerts the owner; do not record `COMPLETED` merely because the IdP is locked.

**Checklist to prove:** no valid access left in in-scope systems; independent tokens/credentials handled; data/owners handed over per policy; sufficient readback and logs for traceability.

### 14.4. Applied Exercises

Answer these four questions yourself before checking the hints:

1. Huong had the Support group removed yet still has the `customers:export` ACL. Is Mover complete?
2. Huong holds Finance-Analyst and tries editing someone else's bank account number by changing `objectId` in the API. Where must checks occur?
3. IdP is disabled yet an old PAT can still call the API. Is Leaver complete?
4. A Finance grant job from Mover version 7 runs after Leaver version 8 already locked Huong. How should it be handled?

**Reference hints:**

1. **No.** The ACL must be removed and effective permissions verified, not just the group removed.
2. Check **per-object**, tenant, and action permissions at the backend/API/PEP; never trust client-supplied `objectId` or `role`.
3. **No.** Block/revoke the PAT via app mechanisms, verify all independent paths, and store evidence.
4. Reject or skip the stale job based on `sourceVersion`/latest state, prevent re-granting, and reconcile all targets.

## 15. Handover Checklist and Takeaways

### 15.1. Final Checklist for an Application

| Category | Required PASS Condition | Typical Owner |
| --- | --- | --- |
| **Identity source** | Stable `subjectId`, trustworthy JML state | HR/sponsor, IAM |
| **Resources & actions** | Full inventory and sensitivity classification | Product/app owner |
| **Policy** | Clear RBAC/ABAC/ACL, default deny, versioned | IAM governance, data owner |
| **SoD & approvals** | Privileges approved without conflicts | Business owner, controls |
| **Enforcement** | Backend checks object, function, tenant, context | App/API owner |
| **Provisioning** | IdP/SCIM/API/manual grants synced with readback | IAM/platform, app owner |
| **Mover** | Old access revoked, new access matches target | IAM + new manager |
| **Leaver** | Independent accounts/roles/ACLs/tokens handled and verified | IAM + app owner |
| **Service identity** | Owner, scope, lifecycle, and revocation path exist | Platform/workload owner |
| **Reviews** | Expired, orphan, and direct grants detected | Data owner, IGA |
| **Testing** | Positive/negative tests for unauthorized access | Engineering, QA, Security |
| **Evidence** | Decisions, execution, readback, and exceptions logged | Audit, Security, IAM |

### 15.2. Closing Rules

**Trustworthy authorization** must simultaneously satisfy:

1. Identity is verified and in the right lifecycle state.
2. Access policies fit the job, resource, timing, and context.
3. Access is granted only through channels with required approvals and controls.
4. All significant actions enforce permission checks on trusted systems.
5. When grant justification changes or ends, all invalid grant paths are revoked.
6. Actual state is read back with audit evidence; discrepancies have owners handling them.

Within **Joiner–Mover–Leaver**, Joiner grants **to the right person, with the right access, at the right time**; Mover **recalculates, revokes old access, and grants justified new access**; Leaver **blocks invalid access paths**. IdP/SSO handle authentication, SCIM/APIs handle account provisioning/deprovisioning, while RBAC/ABAC/ACLs and PEP/PDP govern per-resource permissions. Reconciliation and auditing uncover **residual access** and prove changes took effect.

Maintain the control chain: **Authoritative source → Desired access → Approval → Execution on target systems → Runtime action checks → Revocation when justification ends → Readback and evidence storage**. A checklist is only truly meaningful when PASS conclusions rest on **verified effective access**, not merely dispatching commands or toggling a feature.
