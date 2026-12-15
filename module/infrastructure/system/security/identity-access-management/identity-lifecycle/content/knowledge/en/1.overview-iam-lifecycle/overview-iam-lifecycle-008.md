# Access Lifecycle

## 1. Why Does Access Also Have a Lifecycle?

An employee is granted permission to view financial reports while working on a project. Three months later, the employee transfers to customer support. If their account remains active and report-viewing access is not revoked, the enterprise has created **residual access**.

Other cases occur as well:

- An administrator receives production access for two hours to resolve an incident, yet retains it after the shift ends.
- A contractor's agreement ends; the IdP account is locked, yet a SaaS application still holds a locally managed role.
- A pipeline's service account has data-write permissions even though the pipeline was retired long ago.
- A manager rejected a permission during an access review, yet nobody verified whether the application actually revoked it.

These scenarios prove: **access should not be treated as a “grant once, keep forever” value.** It originates from a valid need, may only be used within an authorized scope, and must change or terminate when conditions are no longer met.

The **access lifecycle** is the process of managing an entitlement from initial need and access request—through approval, provisioning, usage, monitoring, review, adjustment, and expiration—until revocation and verified revocation completion.

In the **IAM Lifecycle Overview** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, this topic connects directly to identity lifecycle management under **Joiner–Mover–Leaver (JML)**: verifying, creating accounts, and granting access on onboarding; recomputing access on role changes; and reviewing and revoking on termination. IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing support different steps of the same lifecycle.

## 2. What Is Access and How Does It Differ from Identity and Account?

Before designing an access lifecycle, distinguish the entities:

| Concept | Question | Example |
| --- | --- | --- |
| **Identity** | Who or which workload is being governed? | Employee `person-204` or service `billing-worker` |
| **Account** | Which record does the identity have in a target system? | `crm-user-77` or a cloud service principal |
| **Entitlement / access right** | What capability is granted to the subject? | `invoice.read`, `ticket.update`, `FinanceViewer` role |
| **Role / group** | How are multiple permissions bundled and assigned? | `SupportAgent`, `prod-log-readers` group |
| **Policy** | What conditions allow a request? | Read invoices only within the same tenant while employee is active |
| **Credential / session** | How does the subject authenticate or continue accessing? | Passkey, API key, access token, SSO session |
| **Resource** | Which object is protected? | API, invoice, repository, bucket, or cloud environment |

One **identity** can have multiple **accounts**. Each account can have multiple **entitlements**: some assigned directly, some inherited via group/role membership, and some taking effect only after ABAC policies are evaluated.

Therefore, the access lifecycle is part of the identity lifecycle, yet **does not completely coincide with the account lifecycle**:

- An active account does not necessarily have permission to access sensitive data.
- An entitlement can be revoked while the account remains active.
- A role may exist in the directory yet have no effect in an app if sync failed.
- An already-issued session or token may preserve access for a period even after the underlying entitlement changed.

**Example:** Transferring from customer support to finance usually does not require deleting the IdP account, yet it requires revoking ticket-editing permissions and granting only appropriate finance permissions.

## 3. Stages in the Access Lifecycle

An entitlement can be viewed as moving through these steps:

1. **Need and request:** includes business purpose, requester, resource, action, and duration.
2. **Evaluation/approval:** confirms business need, policy, resource owner, risk level, and permission conflicts.
3. **Provisioning/grant:** assigns the role, group, entitlement, or policy in the target system.
4. **Activation and usage:** access is effective only within the allowed window and context; the app/API checks every protected operation.
5. **Monitoring and review:** detects unused permissions, excess permissions, special grants, and changing job conditions.
6. **Modification/renewal:** increases, reduces, or changes scope based on fresh justification; out-of-role grants require re-approval.
7. **Expiration/revocation:** ends access when purpose, duration, role, or valid relationship ends.
8. **Reconciliation and evidence retention (verify/audit):** confirms the target app actually applied the change and records the outcome.

Governance states can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> Requested: Business need arises
    Requested --> Rejected: Invalid / not approved
    Requested --> Approved: Valid basis and approved
    Approved --> Provisioning: Dispatch change
    Provisioning --> Active: Target confirms permission exists
    Provisioning --> Exception: Error / unverified
    Exception --> Provisioning: Retry or manual handling
    Active --> Review: Periodic cadence or JML event
    Review --> Active: Confirmed continue, still valid
    Review --> Modification: Needs reduction/change
    Modification --> Active: Target confirms new state
    Active --> Revoking: Expired / Mover / Leaver / approval cancelled
    Review --> Revoking: Revoke decision
    Revoking --> Revoked: Target confirms revocation
    Revoking --> Exception: Revoke failed / unverified
    Rejected --> [*]
    Revoked --> [*]
```

This is an **illustrative model**, not a universal state specification for every IAM product. Some organizations auto-grant **birthright access** by policy without per-person manual approvals. An entitlement may also be modified directly or expire on schedule instead of passing through the exact same workflow.

### Governance System State Differs from Actual State

A permission marked `approved` only has a basis for provisioning; that does not mean the target system has granted it. Likewise, a permission in `revocation_requested` status cannot be considered `revoked` until verified in reality.

Distinguish between:

- **Desired state:** permissions that **should exist** per identity sources, policies, and valid approvals.
- **Actual state:** permissions **actually existing** in the IdP, applications, cloud, and related access mechanisms.
- **Verified state:** outcomes verified by the target source / enforcement point with reliable evidence.

## 4. Modeling an Entitlement with Enough Information to Govern

An entitlement record or access request should capture more than a role name:

| Attribute | Purpose |
| --- | --- |
| `subjectId` | Identity or workload granted access, using a stable ID |
| `targetSystem` / `targetTenant` | Applicable system, tenant, and environment |
| `resource` / `action` | Permitted resource and operation |
| `entitlementId` / `role` | Target-side permission/role identifier if any |
| `accessOrigin` | Whether access came from baseline, role, group, direct request, or exception |
| `businessJustification` | Re-evaluatable business need |
| `owner` / `approver` | Resource owner and authorized decision-maker |
| `effectiveFrom` / `expiresAt` | When validity begins and ends |
| `policyVersion` | Policy used to compute the permission |
| `approvalId` / `sourceEventId` | Traceability link to request or JML event |
| `desiredState` / `actualState` | Desired state and state observed from target system |
| `lastVerifiedAt` | Timestamp of most recent state confirmation |

Example request for short-lived log-read access:

```json
{
  "requestId": "access-req-4802",
  "subjectId": "person-204",
  "targetSystem": "cloud",
  "targetTenant": "production",
  "resource": "service/orders/logs",
  "actions": ["logs.read"],
  "accessOrigin": "temporary-request",
  "businessJustification": "Investigate order processing incident",
  "requestedBy": "person-204",
  "resourceOwner": "person-18",
  "approvedBy": "person-18",
  "effectiveFrom": "2026-11-23T08:00:00Z",
  "expiresAt": "2026-11-23T10:00:00Z",
  "desiredState": "active",
  "provisioningState": "verified",
  "lastVerifiedAt": "2026-11-23T08:00:18Z"
}
```

This is **illustrative data**, not a mandatory standard schema. A policy store may record ABAC conditions instead of materializing an entitlement record for every subject–resource pair.

### Entitlement Origin Enables Accurate Revocation

A user might belong to two groups that both grant `document.read`. If one group is removed while the other still grants the equivalent permission, the user **still has access**. Therefore, knowing whether access was truly revoked requires inspecting **direct and indirect grant paths**, not merely confirming that one role removal succeeded.

## 5. Access Request Stage: Right Need, Right Scope

Not every access request is valid merely because a user needs to finish a task. The first step is describing the **specific business task**.

A good request should answer:

- Who or which workload needs access? Is it linked to a valid identity and owner?
- Which system and resource must be accessed, in which tenant/environment?
- Is **read**, **write**, **export**, **approve**, or **administer** needed? Do not bundle actions with different risk levels.
- Why is it needed, and who is accountable for the data/resource?
- From when until when is access needed? Can short-lived access be used?
- Is the permission already in **baseline/standard roles**, or is it an exception?
- Are there risk factors, separation of duties concerns, or sensitive data objects involved?

**Example of an under-specified request:** “Grant admin access to handle tickets.” This request omits resource, minimal action, and duration.

**Example of a clear request:** “Grant read access to Orders service logs in production for on-call staff from 15:00 to 17:00 to investigate 5xx errors; approved by service owner.” This grant can be scoped much more narrowly than an environment-wide admin role.

### Birthright Access vs. Request-Based Access

- **Birthright access:** auto-granted based on verified identity status and job role, such as email or internal docs.
- **Role-based access:** permissions tied to a specific job group, e.g., `SupportAgent` handling scoped tickets.
- **Request-based access:** permissions requiring an explicit request and approval before provisioning.
- **Exceptional/privileged access:** access outside standard models, high-risk, or urgent; requires additional controls.

Avoid requiring manual approvals for every birthright permission if doing so adds delay without reducing risk. Conversely, never put production admin rights into birthright access just to cut ticket volume.

## 6. Access Evaluation and Approval

Approval workflows connect **request details** with **organizational decision authority**:

1. **Identity check:** is the user/workload still valid per authoritative source?
2. **Policy check:** is the permission allowed for the role, group, personnel type, and data classification?
3. **Approver check:** can the manager confirm business need; can the resource owner decide data scope?
4. **Risk assessment:** production, sensitive data, export rights, admin rights, machine accounts, and shared accounts may require extra steps.
5. **SoD conflict check:** does the permission combination create potential process abuse?
6. **Finalize scope and duration:** consider JIT, read-only rights, tenant or resource limits before granting broad roles.
7. **Record decision:** requester, approver, timestamp, policy version, denial reason, or additional conditions.

**Separation of Duties (SoD)** is especially critical in financial workflows. For example, the same person should not have permission to create a payee **and** self-approve a payout under enterprise control policies.

### Approval Is Not Provisioning

If a request transitions to `APPROVED` yet the cloud connector fails, the user does not actually have access. Conversely, if an admin manually grants a permission without approval, actual access exists even though the IGA system has no grant record.

Hence **approval state**, **provisioning state**, and **actual entitlement state** must be tracked separately.

## 7. Provisioning and Activating Access in Target Systems

Permissions can be provisioned through:

| Mechanism | How It Operates | What to Verify |
| --- | --- | --- |
| **Group/role assignment in IdP** | Add subject to a group consumed by the app | Does the app actually receive and enforce that group? |
| **SCIM 2.0** | Sync accounts, status, and groups/attributes to SaaS when supported | Target group/role, account status, and error handling |
| **App admin API** | Assign roles or entitlements directly via API | Correct account ID, tenant, resource, and readback result |
| **Cloud IAM policy** | Bind role/policy to principal on resource | Effective scope of role, inherited rights, and trust |
| **PAM/JIT access** | Grant or activate time-bound privileged access | Start time, expiration, and revocation mechanism |
| **Controlled manual workflow** | App owner acts when no suitable API exists | Executor, ticket, target permission confirmation, and audit |

**IdP/SSO and SCIM solve different jobs.** SSO via SAML or OIDC typically handles centralized authentication; SCIM assists with account/attribute/group management. Neither automatically guarantees that business APIs check permissions properly for each resource.

For example, SCIM can help create SaaS accounts and sync group memberships. Yet what permissions a group maps to depends on the application's implementation; results must be verified post-provisioning.

### Direct Permissions and Inherited Permissions

Suppose an account has `invoice.read` through:

- directly assigned role `FinanceViewer`;
- group `Finance-Team` synced from the IdP;
- permission inherited from a parent resource;
- an active project exception.

When one source is revoked, **effective access** may still remain via the other three paths. Therefore, understand each platform's policy aggregation rules. Some systems prioritize explicit deny rules while others combine multiple allow sources; never assume all products use identical permission math.

## 8. Access Effective at Time of Use: Authorization

Provisioning in a governance system is only part of the job. When an API receives a request, the application must evaluate:

> **Is Subject S permitted to perform Action A on Resource R in Context C right now?**

Illustrative policy example:

```text
PERMIT invoice.read WHEN
    subject.lifecycleStatus == "active"
    AND subject.hasEntitlement("invoice.read")
    AND subject.tenantId == resource.tenantId
    AND subject.region == resource.region
    AND currentTime IN access.validityWindow
ELSE DENY
```

This is **policy pseudocode**, not standard syntax for a specific IAM product.

### RBAC and ABAC in the Access Lifecycle

- **RBAC (Role-Based Access Control):** bundles permissions into meaningful business roles. When an employee changes roles, IAM swaps the necessary roles.
- **ABAC (Attribute-Based Access Control):** uses subject, resource, action, and context attributes to decide. When an attribute like `department` or `employmentStatus` changes, effective access can change without assigning new roles.
- **Combined:** RBAC grants baseline permissions, while ABAC restricts API usage by tenant, region, authentication assurance, or data sensitivity.

### Authentication Is Not Authorization

**Authentication (AuthN)** verifies the subject; **Authorization (AuthZ)** checks permission for the specific action. A user with a valid SSO session must still be denied reading cross-tenant resources or when access has expired.

**Do not merely hide buttons on the frontend.** The backend or API must enforce object-level authorization to prevent changing IDs in URLs to access others' data (IDOR/BOLA).

### Validity in Caches and Tokens

Some systems embed roles/attributes in sessions or access tokens. When an entitlement is revoked in IGA while an old token remains valid, the target system may continue allowing access without status checks or proper revocation.

Measures to narrow the drift window include appropriate token lifetimes, policy checks at resource servers, revoking refresh tokens/sessions where supported, and cache expiry/invalidation mechanisms for sensitive actions.

## 9. Validity Duration, Temporary Access, and Just-in-Time

An entitlement should have a **time-bounded justification**. Standing access may fit necessary baselines, whereas out-of-role or privileged access should typically expire.

| Permission Type | Example | Appropriate Controls |
| --- | --- | --- |
| **Role-based baseline** | Email, basic work tools | Tied to active status and JML policies |
| **Project-based** | Read project docs for three months | Project duration, owner, review on team transfer |
| **Exception access** | One-time report export | Reason, approver, short deadline, completion evidence |
| **JIT privileged access** | Administer a system for 90 minutes | Valid request, strong auth if needed, auto-revocation |
| **Break-glass** | Emergency access when login fails | Restricted access, alerts, logging, post-use audit |
| **Workload access** | API queue read while service runs | Owner, least privilege, short-lived credentials / decommission |

### JIT Privilege Is Not JIT Account Provisioning

**JIT privileged access** activates a high-risk entitlement only when genuinely needed and auto-expires it. **JIT account provisioning** creates an application account on a user's first federated login. Both mechanisms can coexist, yet they solve completely different problems.

### Avoid Unchecked Default Renewals

When an entitlement expires, the question to ask is **“is this need still valid and approved?”**, not “did the subject previously have this permission?”. Renewal may require re-evaluating role, project, resource owner, SoD, and usage history.

## 10. Usage Monitoring and Periodic Access Reviews

Granted permissions can become inappropriate without an obvious department transfer event. Enterprises need **access review / recertification**.

Typical workflow:

1. **Pull actual entitlement lists** from target systems, including direct grants, groups/roles, and enumerable special permissions.
2. **Map to identities and owners** via stable IDs; classify accounts lacking valid subjects.
3. **Identify decision-makers:** managers, resource owners, app owners, or external sponsors per policy.
4. **Provide context:** job role, resource, sensitivity, last used time if reliable, grant date, expiration, and approval.
5. **Record decisions:** keep, revoke, reduce scope, or renew with justification.
6. **Execute changes** in target applications and verify results.
7. **Track exceptions** until revocation completes, never ending just because a reviewer clicked a button.

### Does “Not Recently Used” Always Mean Revoke?

Not necessarily. Some permissions are needed for rare but critical scenarios, such as incident recovery. “Last used” data helps flag items for review, yet may be incomplete or fail to capture how a permission is used. Decisions must weigh purpose, risk, accountability, and policy.

### Orphan Entitlements

An entitlement on an account with no remaining managing person/team, or an entitlement untraceable to a valid grant source, is a signal requiring review. For machine accounts, identify the **workload owner** rather than assuming the last person to log in owns the service.

## 11. Mover: Adjusting Access When Responsibilities Change

A **Mover** event can change department, role, group, project, tenant, manager, or assigned scope. This change must affect **existing permissions**, not just add new ones.

Example **An** moving from Support to Finance:

```text
Actual permissions:
  {ticket.read, ticket.update, docs.read, finance.report.read}

Target permissions for new role:
  {docs.read, finance.report.read}

Out-of-target permissions:
  {ticket.read, ticket.update}

Permissions to keep:
  {docs.read, finance.report.read}
```

The **target entitlement set** must be computed from multiple sources:

- baseline permissions per employment status;
- RBAC role permissions and ABAC conditions for the new position;
- project permissions or approved exceptions **that have not expired**;
- SoD restrictions;
- direct or inherited permissions currently existing in target systems.

### Mover Sequence

1. Receive trustworthy change event from HRIS/authoritative source and effective date.
2. Compute target permissions under current policy.
3. Read actual entitlements and grant sources across relevant systems.
4. Evaluate which old permissions to revoke, new ones to grant, and exceptions to renew/re-approve.
5. Execute in an order controlling risk and business dependencies; check SoD during transition.
6. Read back effective access and log remaining drifted permissions.
7. Track temporary handover permissions until expiration and revocation.

Support permissions retained for two weeks for handover need an **approver, reason, narrow scope, and deadline**. Without automatic expiry, a scheduled revocation task and alert must exist.

### Checking Multiple Grant Paths

Removing the `SupportAgent` group from the IdP may not remove `ticket.update` if the CRM account still holds a directly assigned local role. Mover succeeds only when post-change effective access matches the desired state.

## 12. Leaver: Revoking Access When Relationships End

**Leaver** is the event ending an employment/contract relationship or workload. This is usually a high-priority revocation stage because the entire basis for access may become invalid.

Multiple access paths must be handled:

| Layer | Commonly Needed Action | Verification |
| --- | --- | --- |
| **Identity source / identity registry** | Mark relationship ended at effective time | Authoritative event and valid version |
| **IdP/directory** | Disable account, block new logins | Read status and auth policy |
| **SaaS/internal apps** | Revoke roles, groups, disable account as appropriate | Read back entitlements/accounts at each target |
| **Cloud/VPN/PAM** | Revoke privileged access, temporary grants, and admin connections | Reconcile policies and active members |
| **Sessions/refresh tokens** | Revoke within platform capability | Check session status or blocking controls |
| **Access tokens/API keys/PATs/SSH keys** | Revoke, expire, or rotate per credential type and risk | Check inventory / active access paths |
| **Resource ownership** | Transfer management of documents, repos, pipelines, or running workloads | Valid owner assigned and continuity plan |
| **Audit** | Retain basis, timestamps, and per-step confirmation | Traceable evidence chain |

### Locking the IdP May Not Revoke All Access

Some apps maintain independent sessions or accept issued access tokens for their lifetime. If a resource server does not check revocation status, locking the IdP may not immediately invalidate self-contained tokens.

Measures depend on architecture: reduce TTL, revoke refresh tokens, terminate sessions, use introspection or status checks, disable target accounts, and limit long-lived credentials.

### Deleting Data Differs from Revoking Access

Disabling an account to block access does not mean immediately deleting all records and logs. An organization may need to retain data under retention policies, transfer ownership, and destroy data only upon retention expiry; retained records **must never remain an active access path**.

## 13. Joiner: Initializing Entitlement Sets from Authoritative Sources

In the Joiner stage, sources like HRIS confirm ID, employment relationship, start date, department, and manager. IAM uses these attributes to compute **baseline access**, then provisions corresponding accounts and entitlements.

Example new employee joining Engineering:

| Permission | Basis | Timing |
| --- | --- | --- |
| Email, intranet | Birthright for active employees | Start date |
| Read technical docs | Engineer group and project scope | When assigned to valid group |
| Write project repository | Team assignment and repo owner policy | After appropriate checks/approvals |
| Read production logs | On-demand or on-call duty | Within justified time-limited session |
| Org-wide cloud admin | Not in baseline | Only via special approved workflow |

**Never treat account creation as sufficient proof to grant permissions.** Joiner must verify effective dates and prevent excess grants. If a candidate declines or no-shows, pre-provisioned accounts must be cleaned up so they do not linger as orphan access.

## 14. Access Rights of Service Accounts and Workloads

The access lifecycle is not only for employees. **Non-human identities** like service accounts, container workloads, automated jobs, and CI/CD pipelines also hold resource permissions.

Example `billing-worker` granted:

- `queue:consume` on the invoice events queue;
- `storage:write` on a specific output bucket;
- no `billing.admin` rights or HR database access.

### Workload Lifecycle

| Stage | Event | Access Changes |
| --- | --- | --- |
| **Joiner** | Service deployed and owner registered | Grant principal and minimal environment-scoped access |
| **Mover** | Service changes function, region, team, or project | Recompute permissions; remove unneeded policies |
| **Review/rotation** | Review due | Evaluate owner, scope, secrets, tokens, and usage |
| **Leaver** | Service or pipeline retired | Revoke principal, roles, trust relationships, keys/certs, and related secrets |

Distinguish **service identity** (which workload), **service account/principal** (representation in a system), and **credential** (authentication proof). Rotating a key does not automatically reduce a principal's permissions; deleting a container does not automatically revoke cloud policies either.

**Design recommendation:** prefer workload federation and short-lived credentials where supported, separate permissions by environment, tie every service account to an owner and purpose, and avoid arbitrary credential sharing.

If the employee who created a secret resigns while the service keeps running, plan ownership transfer and credential rotation/revocation safely, avoiding reckless deletion of workloads still serving customers.

## 15. State Drift, Retries, and Reconciliation

An IAM system must treat **“request sent”** and **“completed at target”** as two distinct states.

Example Leaver event:

| System | Desired State | Actual State | Action |
| --- | --- | --- | --- |
| IdP | Disabled | Disabled | Compliant |
| CRM | No `SupportAgent` | Role remains | Revoke, re-verify |
| Git | PAT revoked | PAT still valid | Revoke credential, verify |
| Cloud | No admin policy | Policy removed | Compliant |
| Services owned by person | Owner transferred | Not transferred | Hand over and verify |

### Common Causes of Drift

- Connector failure, expired API credentials, or rate limits.
- Late or out-of-order JML events.
- Application admins assigning roles directly outside IAM.
- Nested groups or inherited permissions producing unexpected effective access.
- Unexpired token/cache lifetimes.
- Mismatched accounts due to email or tenant changes.
- Permissions rejected in review without generating a revoke task.

### Reliable Processing Design

1. **Idempotency:** reprocessing a request does not double-grant permissions or cause destructive errors.
2. **Versioning/ordering:** older Mover events must not re-grant permissions after a newer Leaver.
3. **Readback:** confirm permissions in target systems instead of relying solely on API responses.
4. **Controlled retries:** retry transient errors with limits and backoff; never loop infinitely.
5. **Escalation:** clear owner, priority, and deadline for unverified cases.
6. **Periodic reconciliation:** detect drift even without new events.
7. **Compensating controls:** when a system cannot revoke on time, consider blocking at another access point per risk.
8. **Auditing:** record per-target results; do not mark an entire workflow complete while significant drift remains.

### Desired-State-Oriented Pseudocode

```text
reconcileAccess(identity, event):
    require trustedSource(event)
    ensure eventIsCurrent(event, identity)

    desired = computeAccessFrom(
        identity.lifecycleStatus,
        authoritativeAttributes(identity),
        approvedRolesAndExceptions(identity),
        policyVersion
    )

    for system in mappedTargetSystems(identity):
        actual = readEffectiveAccess(system, identity)
        delta = compare(actual, desired.for(system))

        for change in prioritizeRevocationsAndRisk(delta):
            outcome = applyIdempotently(system, change)
            audit(event, identity, system, change, outcome)

            if outcome.failedOrUnverified:
                queueRetryWithOwner(system, change)

        verifyTargetState(system, identity, desired.for(system))
```

This is **illustrative pseudocode**, not a production implementation. A real system needs concurrent update control, event security, policies for when not all effective permissions can be read, and emergency revocation conditions.

## 16. Audit: Evidence of Why Access Was Granted or Revoked

An access lifecycle event needs enough detail to trace **source, approver, action, resource, and outcome**.

Example revocation log:

```json
{
  "eventType": "access.entitlement.revoked",
  "eventId": "iam-change-901",
  "sourceEventId": "hr-mover-830",
  "subjectId": "person-204",
  "targetSystem": "crm",
  "targetTenant": "company-prod",
  "targetAccountId": "crm-user-77",
  "entitlement": "support.ticket.update",
  "reason": "department-transfer",
  "actor": "iam-automation",
  "policyVersion": "2026-11",
  "approvalId": "review-decision-220",
  "result": "verified",
  "enforcedAt": "2026-11-23T08:11:00Z",
  "verifiedAt": "2026-11-23T08:11:14Z",
  "correlationId": "iam-workflow-418"
}
```

The log is illustrative data; actual schemas depend on the product. Protect log integrity and control read access. **Never log passwords, API keys, access tokens, or secrets in plaintext**.

### Audit Questions That Must Be Answerable

- Was the permission granted via Joiner, standard role, project, or exception request?
- Which person or policy decided to grant access?
- What was the expiration time, and was it ever renewed?
- Did the most recent review decide to keep or revoke?
- On Mover or Leaver, did target systems actually revoke the permission?
- Are there indirect grant paths or still-valid sessions/credentials?
- Who handles drift, and where is completion evidence?

## 17. Measuring Access Lifecycle Quality

Metrics should measure **business effectiveness and actual permission outcomes**, not just closed tickets.

| Metric | Interpretation |
| --- | --- |
| **Access request fulfillment time** | From valid request until target system confirms access is ready |
| **Approval turnaround time** | Time waiting for authorized person/mechanism to decide |
| **Overprovisioned entitlements** | Permissions exceeding desired state or lacking valid basis |
| **Mover residual access** | Permissions from old roles still active after transfer time |
| **Leaver revocation latency** | Time from valid termination milestone until target access is blocked |
| **Expired access still active** | Expired permissions remaining active |
| **Access review remediation completion** | Percentage of permissions marked for revocation verified as revoked |
| **Orphan entitlement/account count** | Permissions or accounts not mappable to a valid subject/owner |
| **Provisioning/deprovisioning verification rate** | Percentage of operations with successful readback/reconciliation |
| **Privileged exception age** | Lifetime of exception privileges and count of overdue exceptions |
| **Workload entitlement ownership coverage** | Percentage of machine permissions with clear owner, purpose, and scope |

No single SLA fits every system. Production admin access, financial data, or expiring contractor access may require tighter thresholds than routine document reading.

### Watch Out for Vanity Metrics Targeting the Wrong Goal

`100% access reviews completed` does not show rejected permissions were revoked. `100% deprovision API calls succeeded` also does not confirm indirect roles or tokens stopped working. Metrics must tie to **readback or evidence from enforcement points**.

## 18. End-to-End Example: One Permission from Origin to Revocation

Suppose **Mai** is an application support engineer who needs production log read access during an incident investigation.

| Milestone | Stage | Action and Evidence |
| --- | --- | --- |
| 09:00 | Request | Mai requests `logs.read` on Orders service, reason incident investigation, 2-hour duration |
| 09:05 | Approve | Service owner confirms purpose and scope; IAM checks role/SoD |
| 09:07 | Provision | PAM/cloud IAM grants read-only role on the exact resource |
| 09:08 | Verify activation | IAM reads back policy/role and logs granted status |
| 09:20 | Use | Mai logs in via IdP/SSO; API/log service evaluates permissions on the right resource |
| 10:00 | Monitor | Access events logged; permission remains within validity window |
| 11:00 | Expire | Workflow revokes role on expiry; related sessions/credentials handled per platform mechanism |
| 11:01 | Verify revocation | IAM reads back state, confirming effective access is gone |
| After | Audit | Retain link request → approval → grant → revoke → verification |

If Mai transfers to another department at 10:00, the **Mover** process can trigger early revocation if the justification no longer holds; the system should not default to keeping access until 11:00 simply because it had been approved.

### Suppose the Revocation Command Fails

If the cloud API returns an error at 11:00, the entitlement is in **unverified revocation** status:

1. Record failure details with resource, identity, and request ID.
2. Dispatch retries and alerts based on risk level.
3. Apply additional controls if needed, such as restricting related sessions/access paths.
4. After cloud recovers, check effective roles and inherited permissions.
5. Mark `REVOKED_VERIFIED` only upon confirming the compliant state.

This is how the access lifecycle stops a **temporary exception** from becoming a **permanent privilege**.

## 19. Typical Mistakes and Remediation

| Mistake | Consequence | Proper Approach |
| --- | --- | --- |
| Treating granted permissions as permanent | Residual access after projects or role changes | Attach justification, owner, expiration, and revocation events |
| Inferring all permissions from account status | Active accounts can hold special roles; disabled accounts can have old tokens | Check entitlements, sessions, credentials per system |
| Only adding new permissions on Mover | Old permissions accumulate | Compare current permissions to desired state, revoke, and read back |
| Only locking IdP on Leaver | Local apps, roles, PATs/tokens may still work | Deprovision apps and handle independent access paths |
| Using SSO instead of provisioning | Users can log in while target accounts/roles drift | Manage accounts/groups separately via SCIM/API/connectors |
| Skipping object-level checks at APIs | Logged-in users can read other tenants' data | Object-level authorization, RBAC/ABAC in backend |
| Reviews only record decisions | Rejected permissions stay active | Generate revocation tasks and verify targets |
| Ignoring permissions via multiple groups | One role removed yet effective access remains | Analyze all direct and inherited grant paths |
| Exception access lacking expiry | Temporary admins become long-term admins | JIT, time limits, and overdue tracking |
| Ownerless workloads | Service accounts/keys linger after service stops | Service catalog, ownership, credential lifecycle |
| Not checking late/duplicate events | Can re-grant permissions after Leaver | Idempotency, versioning, latest authoritative state |
| Treating API response as completion proof | Drift in target systems goes unnoticed | Readback, reconciliation, and partial failure handling |

## 20. Access Lifecycle Design Checklist

Use these questions to evaluate an access provisioning flow:

1. Are **identity/workload**, authoritative source, and target account identified?
2. Does the entitlement fully describe **resource, action, tenant, and environment**?
3. Does the request include **business justification**, expiration, and an accountable owner?
4. Is the permission part of a **valid baseline/role** or does it require exception approval?
5. Are **least privilege, SoD, JIT, and time-limit** policies applied to sensitive access?
6. Are grant/revoke operations safely repeatable and able to handle late events?
7. What exact scope of IdP/SSO and SCIM/API does the app support?
8. Are **RBAC/ABAC** enforced at the API with resource and tenant scoping?
9. On Mover, are **old permissions** and indirect permissions evaluated and **revoked**?
10. On Leaver, have IdP, SaaS, cloud, sessions, tokens, keys, and related service accounts been checked?
11. When access expires, how do automatic revocation and error handling work?
12. Do access reviews convert decisions into **actual revocations**?
13. How are desired state and actual state **reconciled**, alerted, and assigned to owners?
14. Can audits prove **who requested, who approved, which permission was granted, and when it was revoked**?

### Key Takeaways

**The access lifecycle begins with a valid need and ends with evidence that the permission was revoked or adjusted per policy.** Joiner grants appropriate access, Mover recomputes and removes old access, and Leaver terminates access paths lacking justification. RBAC/ABAC determine access capability, IdP/SSO support authentication, SCIM/connectors execute account/group changes, and IGA/PAM govern approvals and privileges. Reconciling actual state, managing workload credentials, and auditing are essential steps to **prevent residual access**.
