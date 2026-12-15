# Resource Selection in Access Requests and IAM Identity Lifecycle Management

**Resource selection** is the step of identifying the **specific target object an access request intends to act upon**: an application, dataset, environment, project, server, secret vault, API, or business entity. It is the foundational step prior to selecting roles, action permissions, duration, and approvers.

For example, saying "I need permission to view reports" is not enough to grant access safely. The requester must clarify: **which report, in which application, belonging to which tenant/project, in which environment, and for what purpose?** Only then can IAM determine the appropriate entitlement and execute the approval workflow.

In **Identity and Access Management (IAM)** under the **Joiner–Mover–Leaver (JML)** model, selecting the right resource ensures permissions are granted with the **proper scope**, updated upon job changes, and revoked on the exact target systems. This step connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reconciliation** to reduce residual access.

## 1. What Is a Resource in an Access Request?

A **Resource** is the protected object a user or workload seeks to access. Depending on the system, resources exist at multiple levels:

| Resource Type | Example | Scope to Clarify |
| --- | --- | --- |
| **Application** | CRM, ERP, HR system | Tenant, instance, environment |
| **Data** | Revenue report dataset | Dataset, sensitivity level, project |
| **Business object** | Ticket, invoice, contract | Owner, tenant, department |
| **Infrastructure** | Server, Kubernetes cluster, database | Host, namespace, cluster, production/staging |
| **API** | Order lookup API | Resource server, audience, endpoint, scope |
| **Secret store** | Secret vault | Vault, secret path, read/rotate permission |
| **Cloud resource** | Bucket, queue, project | Account/subscription, region, resource name |
| **App group/role** | `crm-project-reader` | Target application and effective permissions granted by the role |

An application is a **sensible starting point** but is not always granular enough for control. Permission to enter CRM may only allow opening the app; viewing, editing, or exporting data must be governed separately by policy.

**Resource differs from entitlement:** the resource is what needs protection; an entitlement is the granted or requestable permission to operate on that resource. For instance, `ERP-Invoices-Region-North` is a data scope; `invoice.read` is a permission, while role `invoice-reader-north` may be the granting mechanism.

## 2. Select the Resource Before Choosing the Permission Level

A complete request typically answers questions in this order:

1. **Who requests or receives?** Subject and target account must be bound to the right identity.
2. **Which resource?** Select the object via a stable identifier in the resource catalog.
3. **Why is it needed?** Tie to a specific task, project, incident, or contract.
4. **Which actions?** Read, write, approve, export, delete, or administer.
5. **Which scope?** Tenant, dataset, environment, instance, or namespace.
6. **When?** Start date and usage duration.
7. **Who owns and approves?** Resource owner, data owner, application owner, or authorized delegate.
8. **How is it verified?** Read back state and test allowed/denied actions on the target system.

This order prevents the anti-pattern of "picking an admin role first, then figuring out the job later." If the resource is unclear or absent from the trusted catalog, the request must be clarified or routed to the owner—**never guess a similar-looking resource and grant access**.

## 3. Resource Catalog

A **resource catalog** lets requesters pick understandable objects while IAM uses machine identifiers for accurate execution. The catalog may integrate with a CMDB, data catalog, cloud inventory, or target applications.

| Data Field | Purpose | Illustrative Example |
| --- | --- | --- |
| `resourceId` | Unique, stable key | `res-crm-customer-north` |
| `displayName` | Searchable name | CRM — Northern Customers |
| `resourceType` | Object category | `application-dataset` |
| `systemId` | Target system | `crm-prod` |
| `tenantId` | Organizational/customer boundary | `tenant-a` |
| `environment` | Separates production/test | `production` |
| `ownerId` | Accountable person/group | `data-owner-31` |
| `classification` | Sensitivity level | `confidential` |
| `availableActions` | Supported action set | Read, comment, export |
| `lifecycleStatus` | Whether active or retired | `active` |
| `requestPolicyId` | Corresponding approval policy | `policy-crm-read` |

These fields are an **illustrative schema**, not a mandatory SCIM standard. The catalog needs procedures to register resources, update owners, handle renames/environment moves, and delist retired resources.

**Display names are not unique keys.** Two applications can both be named "CRM" while belonging to different tenants or environments. The system must record and transmit the **exact resource ID** to avoid provisioning the wrong target.

## 4. Resource Selection Experience in the Access Request Portal

The UI should guide users from broad scope to specific object without permitting security boundary bypasses:

```mermaid
flowchart TD
    A[User opens Access request] --> B[Search application or resource type]
    B --> C[Select specific resource ID]
    C --> D[Display owner, tenant, environment, sensitivity]
    D --> E[Select requestable action or entitlement]
    E --> F[Enter justification and duration]
    F --> G[Check eligibility, SoD, policy]
    G --> H{Request valid?}
    H -->|No| I[Explain and route for resolution]
    H -->|Yes| J[Route approval to rightful owner]
    J --> K[Provision to target system]
    K --> L[Readback, audit, notify outcome]
```

The UI can search by name, business label, tag, or owner, but **upon submission it must use server-verified resource identifiers**. Never trust client-modified `resourceId`, `tenantId`, or `approvalOwner` in HTTP requests.

### Helpful Context at Selection Time

- Business-language resource name and description.
- Production vs. non-production environment.
- Data classification and granting risk.
- Owner or approval group.
- Supported access tiers and what each allows.
- Default end date or maximum duration.
- Prerequisites: training, MFA, contract, project, or approval.
- Similar permissions the user already holds, avoiding duplicate requests.

If sensitive resources must not be visible to all employees, the catalog should filter listings by **resource discovery permissions**. However, hiding from the UI **does not replace** backend eligibility and authorization checks when a user submits an ID directly.

## 5. Example: Requesting CRM Report Read Access

Employee Lan needs to read customer reports for Project A for one month. A suitable request can be represented as:

```json
{
  "requesterIdentityId": "EMP-2084",
  "beneficiaryIdentityId": "EMP-2084",
  "resourceId": "crm-prod-project-a-reports",
  "requestedAction": "read",
  "requestedScope": {
    "tenantId": "tenant-a",
    "projectId": "project-a"
  },
  "businessJustification": "Reconcile Project A figures",
  "validFrom": "2026-11-24T00:00:00Z",
  "validUntil": "2026-12-24T00:00:00Z"
}
```

This is solely an illustrative data model. In practice, **identity ID, tenant, resource ID, timestamps, and requestable permissions must be server-validated**. IAM must locate a role or entitlement sufficient for `read` in Project A rather than granting `crm-admin` or `customer.export_all`.

If policy requires data owner approval, the workflow must fetch the **current owner** from the trusted catalog, not an arbitrary approver email entered by the requester to enable self-approval.

## 6. Choosing the Exact Tenant, Project, and Environment Boundary

One resource may exist across multiple scopes:

| Visible Name | Real Identifier | Risk If Chosen Incorrectly |
| --- | --- | --- |
| Revenue Report | Production dataset Tenant A | Exposes another tenant's data |
| Revenue Report | Staging dataset Tenant A | Uses wrong test data |
| Revenue Report | Production dataset Tenant B | Accesses wrong customer |
| Revenue Report | Production dataset Project C | Exceeds job scope |

When selecting a resource, **tenant, environment, owner, and target system** must be explicitly shown. Never assume staging access implies production eligibility; roles sharing a name across two systems may carry different permissions.

**Cross-tenant access** is a severe risk in multi-tenant SaaS apps. Even if a requester holds `report-reader`, the API must enforce `subject.tenant_id == resource.tenant_id` or a valid delegated relationship.

## 7. Resource Selection vs. Role Selection

In **RBAC**, users typically request roles, yet a role may span multiple resources. In **ABAC**, decisions also depend on resource attributes and context. In **PBAC**, policies combine those conditions.

```text
PERMIT read_report IF
    subject.lifecycle_status == "active"
    AND "report-reader" IN subject.effective_roles
    AND subject.tenant_id == resource.tenant_id
    AND resource.project_id IN subject.authorized_projects
ELSE DENY
```

This is pseudocode; the enforcement engine must evaluate all conditions against trusted data. Selecting `report-reader` **does not replace** selecting the specific report/dataset and project scope.

Some applications only support app-wide roles. If the required narrow scope cannot be expressed, the owner must determine a safe alternative—such as dedicated datasets/views, resource policies, or controlled out-of-band access. **Never default to broad roles simply because a tool lacks desired granularity.**

## 8. Resource Owners and Approval Routing

To route approvals correctly, the catalog must know **who is accountable for the resource**:

- **Application owner:** administers app configuration, roles, and lifecycle.
- **Data owner:** decides access to sensitive business data.
- **Resource owner:** accountable for a specific project, repo, namespace, or service.
- **Line manager:** confirms the requester's business need.
- **Security/IAM:** validates policies, SoD, risk tier, and process.
- **Partner sponsor:** confirms B2B contracts and access boundaries.

These roles may belong to one person in a small organization, yet **requesters must not pick a lenient approver for themselves** when policy requires an independent owner. Owners must be looked up from authoritative sources, with fallback procedures for absences.

For highly classified resources, multi-tier approvals may be needed. Still, **sufficient approvals do not replace resource validity, effective date, and SoD checks**.

## 9. Eligibility: Does the Beneficiary Qualify?

Selecting the right resource is still insufficient to grant access. IAM must confirm the **beneficiary** has a valid relationship and meets requirements.

Examples:

- A Joiner prior to their start date may not yet use production.
- A Mover from Finance to Support no longer has justification for financial ERP resources.
- A Leaver or expired partner must not be re-granted access.
- A service account must have a valid owner, technical purpose, and environment.
- Sensitive production resources may require training, MFA, or PAM/JIT.

Distinguish **requester** (who submits) from **beneficiary** (who receives access). A manager may submit on an employee's behalf, yet final permissions must bind to the beneficiary's identity, never mistakenly assigned to the sender.

## 10. Resource Selection in Joiner

During **Joiner**, the resource catalog helps IAM determine **birthright resources** the new hire needs for their job. For example, a Support employee may need the ticketing system, knowledge base, and basic support dashboards.

Process:

1. HRIS confirms identity, department, effective date, and manager.
2. IAM computes the minimal list of resources and entitlements.
3. Resource catalog identifies owners, environments, scopes, and approval needs.
4. Baseline permissions are granted per policy; sensitive ones enter approval.
5. Connectors/SCIM create accounts, groups, or entitlements on target systems.
6. IAM reads back and verifies allowed/denied permissions.
7. Audit logs record `resourceId`, entitlement, effective date, and outcome.

**Do not select every resource in the department by default** merely because the new hire holds a matching job title. Access must suffice for the job without exceeding justified scope.

## 11. Resource Selection in Mover

When an employee undergoes a **Mover** event, the resource list must be recomputed. Suppose Ha transfers from Project A to Project B:

| Status | Resource/Entitlement | Action |
| --- | --- | --- |
| Before Mover | Project A repo, Dashboard A | Assess permissions lacking basis |
| After Mover | Project B repo, Dashboard B | Grant accurate new permissions |
| Temporary handover | Approved subset of A resources | Limit scope and duration |
| After handover | Expired A resources | Revoke and verify |

**Mover is not merely requesting new resources.** IAM must address old resources via deprovisioning, removing roles/ACLs, updating ABAC attributes, and terminating expired exceptions.

A closed approval ticket does not prove Project A repo access was revoked. **Reconciliation** between desired and observed permissions at the repo/application is required.

## 12. Resource Selection in Leaver

When someone leaves or a partner contract ends, IAM must know **which resources** that person has access to so revocation is thorough.

Combining a catalog with account correlation and an entitlement inventory helps uncover:

- Active SaaS accounts.
- IdP/Active Directory groups and application roles.
- Resources with direct ACLs assigned to the subject.
- Individually granted repos, cloud projects, secrets, and databases.
- Potentially active SSO/RP sessions and access tokens.
- Time-bound project or contract permissions not yet removed.

**Disabling in the IdP does not automatically revoke all app sessions**, and SCIM `active=false` does not guarantee all API keys/ACLs stop working. Accurate resource selection and recording at grant time enables Leaver workflows to locate **the exact revocation targets** and collect verification evidence.

## 13. Resource Selection for Partners and Service Accounts

### Partner Identity

For B2B partners, resources must be bound to **partner ID, tenant, contract, and sponsor**. A user authenticating validly from a partner IdP does not automatically gain access to all resources of that type.

Suppose a contract permits Partner X to read orders for Project A. If a requester selects "All Orders" or "Tenant Y," IAM must reject or route for justified exception handling rather than treating it as a minor oversight.

### Workload/Service Account

A workload needs machine-to-machine access to queues, buckets, or APIs. Requests must specify **workload identity, environment, `resourceId`, action/scope, and owner**.

Never grant permissions across an entire cloud account for a job writing files to a single bucket. Nor should an engineer's personal login token serve as a long-lived job credential.

When an owning engineer becomes a Leaver, reassign ownership and review workload permissions and credentials rather than **blindly deleting active production resources**.

## 14. Privileged Resources and Just-Enough Access

Infrastructure and security resources often require sensitive permissions—such as production databases, secret vaults, or tenant-level IAM policies.

**Least privilege/Just-enough access** restricts specific actions and scopes. **Just-in-Time (JIT)** restricts how long access stays active. Both can be combined:

```text
PERMIT restart_service IF
    subject.lifecycle_status == "active"
    AND subject.eligible_for("service-restart")
    AND resource.service_id IN subject.approved_services
    AND resource.environment == "production"
    AND request.incident_id IN subject.valid_incidents
    AND current_time < subject.approval_expiry
ELSE DENY
```

This is a policy pseudocode example. If the need is solely restarting one service, **do not grant `production-admin` across the whole cluster**. Break-glass emergency access requires its own controlled procedure, never turning sensitive resource selection into a shortcut bypassing PAM.

## 15. Common Risks in Resource Selection

| Mistake | Consequence | Control |
| --- | --- | --- |
| Selecting by name instead of `resourceId` | Provisioning wrong environment/tenant | Stable identifiers, display metadata |
| Selecting entire app instead of needed dataset | Overly broad grant | Hierarchical catalog and scoped roles |
| Letting requester edit approval owner | Picking a lenient approver | Authoritative owners from catalog |
| Not verifying tenant | Cross-customer data access | Resource-level ABAC and tenant isolation |
| Allowing retired resources to be requested | Granting access to unmanaged assets | Catalog status and lifecycle controls |
| Not verifying beneficiary | Granting access to wrong person | Identity correlation and JML checks |
| Omitting `resourceId` in audit logs | Hard to locate targets at Leaver | Store `resourceId`/target system in entitlement |
| Enforcing permissions only in UI | APIs can be called directly | Backend authorization |
| Ignoring old permissions during Mover | Privilege accumulation | Recompute desired state and deprovision |
| Connector returns success yet entitlement missing | Operational drift | Readback and reconciliation |

In multi-tenant SaaS apps, selecting the wrong resource can cause **cross-tenant data exposure**. Checking the role alone is insufficient; verify resource owner and tenant on every request.

## 16. Verifying Actual Access at the Target

After approval and provisioning, IAM must verify not just "role assigned" but **allowed actions on the selected resource**.

```text
desired = entitlement(resource_id, action, scope, beneficiary, expiry)
actual = read_target_entitlement(target_account, resource_id)

if actual != desired:
    investigate_and_reconcile()
```

The pseudocode illustrates logic; effective permissions may include inherited roles, nested groups, direct ACLs, or runtime ABAC, so simple equality checks do not always suffice.

A test plan should include:

- **Positive test:** subject can operate on the approved resource.
- **Negative test:** blocked from operating on resources of the same type in another project/tenant.
- **Expiry test:** temporary access ceases to work after expiration.
- **Mover test:** old permissions are denied upon role transfer.
- **Leaver test:** stale sessions or tokens no longer permit unauthorized access.
- **Concurrency test:** simultaneous entitlement updates neither drop nor unintentionally escalate permissions.

For sensitive operations, perform readback at the **target API/system** whenever possible, rather than inspecting only the IAM portal request record.

## 17. Auditing and Operational Metrics

Every resource selection request should leave an audit trail covering **requester, beneficiary, `resourceId`, target system, action, scope, business justification, owner, policy version, approval, duration, and provisioning/readback outcomes**.

Avoid writing passwords, access tokens, refresh tokens, API keys, or unnecessary personal data into logs. Catalogs may contain sensitive asset info and require appropriate read access controls and protection.

Useful metrics:

- **Unmapped resource requests:** requests picking resources without valid owners/IDs.
- **Wrong-target provisioning incidents:** counts of provisioning to the wrong system, tenant, or environment.
- **Excess entitlement count:** permissions exceeding approved scope.
- **Approval routing accuracy:** share of requests routed to the rightful owner.
- **Mover residual-resource access:** old resources still accessible post-Mover.
- **Leaver time to deny:** elapsed time from Leaver until resources genuinely deny access.
- **Catalog ownership coverage:** share of resources with clear owner, classification, and lifecycle.
- **Reconciliation coverage:** share of entitlements reconciled at target systems.

A handful of misprovisioned sensitive resources can pose greater risk than many routine requests. Prioritize controls and investigations by **impact and sensitivity**.

## 18. Self-Check Questions

**Scenario A:** Lan picks "CRM" without specifying tenant or dataset, and the system grants `crm-admin`. Is this appropriate? **No.** Specific resource/scope and actions must be selected per least privilege.

**Scenario B:** Two resources share the name "Revenue Report," one in staging and one in production. Can the name serve as the request key? **No.** `resourceId`, environment, and owner are required.

**Scenario C:** A Mover employee requests the Project B repo while still holding Project A repo access. Is the transition complete? **No.** Unsupported access in A must be revoked.

**Scenario D:** A partner logs in validly yet selects a resource in another tenant. Can access be granted because SSO succeeded? **No.** Authentication does not replace resource-level authorization.

**Scenario E:** A requester modifies `approvalOwnerId` to themselves. How should this be handled? **Never trust that field from the client**; the server must resolve the trusted owner and check SoD.

**Scenario F:** After Leaver, the IdP account is disabled, yet an API key still accesses a previously granted storage bucket. Is the process complete? **No.** Every access path to the resource must be reconciled and revoked.

## Key Takeaways

**Resource selection in an access request** is the step of pinpointing the **exact target object prior to determining permissions and approvals**. Resources must have **stable identifiers, target systems, tenants/environments, owners, classifications, and lifecycle states**; requests must specify **subject, action, scope, rationale, and duration**. Within **IAM Joiner–Mover–Leaver**, accurate resource selection and recording enable **IdP/SSO, SCIM/connectors, RBAC/ABAC, service account governance, and auditing** to grant accurate access, revoke the right targets, and detect residual access.
