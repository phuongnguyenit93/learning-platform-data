# Resource in Authorization: Identification, Scope, and Permissions on Resources

> **Chapter:** Authorization  
> **Lesson:** Resource  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** IAM manages identity lifecycles across **Joiner–Mover–Leaver (JML)**, from verification, account creation, and permission granting to access reviews and revocation upon role changes or departure. This lesson connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

## 1. What Is a Resource in Authorization?

Suppose employee An logs into the CRM validly and holds the `support-agent` role. When An calls `GET /api/tickets/T-103`, being logged in and holding the role is still insufficient to grant access. The API must determine which **tenant, branch, owner, and data classification** ticket `T-103` belongs to, and whether An's permissions apply to that specific ticket.

In **Authorization**, a **Resource** is the **protected object or scope** on which a subject requests to perform an action. A resource can be a customer record, document, file, queue, invoice, IAM group, cloud bucket, administrative function, or dataset.

| Subject | Action | Resource | Reasonable Decision |
|---|---|---|---|
| An, Hanoi support | `ticket.read` | Hanoi ticket | Permit if other conditions pass |
| An, Hanoi support | `ticket.read` | Da Nang ticket | Deny if lacking cross-region access |
| Binh, accountant | `invoice.approve` | Invoice created by Binh | Deny if policy prohibits self-approval |
| Reporting bot | `report.aggregate.read` | Designated aggregate dataset | Permit within exact workload scope |
| Departed employee | `document.download` | Previously shared document | Deny once permissions are revoked |

**Core point:** Having permission to perform `read` does not automatically grant permission to read **every resource** of that type.

### 1.1. Resource vs. Resource Server

In OAuth 2.0, a **Resource Server** is the server protecting resources and accepting access tokens, typically an HTTP API. A **Resource** here is the object that policies protect.

~~~text
Client calls Billing API (Resource Server)
           |
           +-- Subject: employee-120
           +-- Action: invoice.read
           +-- Resource: invoice INV-1042
           +-- Context: tenant-A, timestamp, session
           |
           v
   Authorization: PERMIT / DENY
~~~

A single Resource Server may protect millions of resource instances. A valid token for the API is only an input; the API must still evaluate policies on the **specific object**.

## 2. The Subject–Action–Resource–Environment Model

An authorization decision can be generalized as:

~~~text
Decision = Evaluate(
    Subject,
    Action,
    Resource,
    Environment,
    Policy
)
~~~

- **Subject:** authenticated user, guest, application principal, or service account.
- **Action:** read, update, create, delete, approve, export data, share, change owner, assign role.
- **Resource:** object, collection of objects, function, or scope being accessed.
- **Environment:** time, session state, MFA strength, device posture, risk level, account status.
- **Policy:** governed, versioned, and approved rules and entitlements.

Some policy engines distinguish `PERMIT`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE`. Applications must define outcome handling; for protected resources, **never infer permission when evaluation fails**.

### 2.1. Authentication Differs from Authorization

MFA and SSO prove identity. A user who passes strong MFA still cannot approve a payment without permissions on that invoice and compliance with Separation of Duties (SoD). Conversely, an access token carrying `scope=invoice.read` is not enough to read invoices across all tenants.

### 2.2. One Entity Can Be Both Subject and Resource

Account `employee-120` is a **subject** when accessing the CRM, yet is a **resource** when an administrator runs `account.disable`. An IAM role is the resource of `role.assign`. An API key is the resource of `credential.revoke`.

There is no fixed "subject-only" or "resource-only" label across all contexts.

## 3. Types of Resources Requiring Protection

| Type | Examples | Rules Typically Needed |
|---|---|---|
| Business object | Invoice, order, ticket, contract | Owner, tenant, limits, business state |
| File/document | PDF, folder, report | Classification, share link, ACL, inheritance |
| API/function | Export, approve, admin endpoints | Role, scope, action sensitivity |
| Database | Row, column, table, view | Row-level and field-level authorization |
| Cloud resource | Bucket, VM, queue, secret | Project/account, environment, cloud IAM policy |
| Identity/IAM resource | Account, group, role, authenticator | SoD, approver, auditing of admin actions |
| Collaboration resource | Repository, workspace, board | Membership, sharing relationships, per-project roles |
| Workload resource | Service principal, credential, pipeline | Owner, trust binding, scope, and lifecycle |
| Derived resource | Export file, dashboard, copy | Source data permissions, new usage/sharing policies |

**A resource does not have to be a database record.** For example, `POST /api/reports/export` may produce a derived file requiring independent protection; permission to view a dashboard does not implicitly grant downloading the full raw dataset.

### 3.1. Resource Type and Resource Instance

`invoice` is a resource type. `invoice:tenant-A:INV-1042` is a resource instance.

~~~text
invoice
  ├─ tenant-A
  │    ├─ INV-1042 (owner=An, status=DRAFT)
  │    └─ INV-1043 (owner=Binh, status=APPROVED)
  └─ tenant-B
       └─ INV-1044 (owner=Chi, status=DRAFT)
~~~

Holding an `invoice.viewer` role is usually a function-type permission; viewing `INV-1042` still requires checking tenant, owner, status, and other constraints.

### 3.2. Collection Resources

`GET /invoices` returns a collection of objects. If a user may view only Hanoi invoices, the backend must filter directly in the query or a trusted data layer. **Never return the entire dataset to the browser and merely hide unauthorized rows.**

## 4. Identifying and Describing Resources

Every resource needs sufficient metadata for authorization and auditing.

| Attribute | Meaning | Example |
|---|---|---|
| Resource type | Object category | `invoice` |
| Resource ID | Specific object | `INV-1042` |
| Tenant/namespace | Data boundary | `tenant-A` |
| Owner/custodian | Accountable person or unit | `finance-team-A` |
| Classification | Sensitivity level | `confidential` |
| Parent | Container/project holding the resource | `project-budget` |
| State | Business lifecycle state | `DRAFT`, `LOCKED`, `ARCHIVED` |
| Attributes | Data governing permission decisions | `region=HN`, `costCenter=F01` |
| Policy version | Active rule set | `invoice-policy-v7` |

An ID such as `1042` may repeat across tenants A and B. In multi-tenant authorization, use an internal key or explicit namespace:

~~~text
resourceType = invoice
tenantId     = tenant-A
resourceId   = INV-1042
~~~

No single string format is mandatory; UUIDs, database keys, or cloud ARNs all work as long as object and scope mapping is guaranteed.

### 4.1. Unpredictable IDs Do Not Replace Authorization

UUIDs reduce guessability, yet can still leak via logs, share links, or emails. If a user changes the ID in a URL, the API must recheck permissions on the referenced object. **Obscurity of an ID is not a reliable access control.**

### 4.2. Canonical Resource

A file may have multiple URLs, aliases, or paths. Policies should evaluate against the **canonical resource** after normalization rather than checking alias A and operating on object B. For paths, prevent path traversal; for cloud storage, distinguish exact bucket, account, key, and namespace.

## 5. Resource Hierarchy and Permission Inheritance

Many systems organize resources hierarchically:

~~~mermaid
flowchart TD
    ORG[Organization] --> A[Tenant A]
    ORG --> B[Tenant B]
    A --> W[Finance Workspace]
    W --> F[Reports Folder]
    F --> D1[Document D-101]
    F --> D2[Document D-102]
    B --> P[Customer Project]
    P --> D3[Document D-301]
~~~

A policy might grant `finance-readers` read access to a folder and its child files, **if the system defines such inheritance**. Never assume every application supports inheritance or shares the same policy precedence order.

Design questions:

1. Does a grant on a parent apply to children?
2. Can a child break inheritance or be marked restricted?
3. Does moving a file to another folder change permissions immediately?
4. Are there explicit denies or tenant boundaries that must always hold?
5. Who can change parent policies?
6. Do permission caches delay updates after moving a resource?

### 5.1. Boundaries That Must Not Be Crossed

Tenant isolation or mandatory data-classification constraints must never be bypassed accidentally by a parent folder grant. Moving a document from tenant A to B requires dedicated policy, authority, and data checks.

### 5.2. Policy Conflicts

Some systems apply deny-overrides, while others allow explicitly defined exceptions. Document and test **policy combining rules**. Never assume one uniform algorithm across every cloud, database, or SaaS app.

## 6. Resource and Action: Granularity Matters

| Resource | Action | Risk |
|---|---|---|
| Customer | `customer.read` | Viewing personal information |
| Customer | `customer.export` | Bulk data exfiltration |
| Invoice | `invoice.create` | Creating records |
| Invoice | `invoice.approve` | Approving transactions |
| Document | `document.share` | Granting access to others |
| Document | `document.changeOwner` | Transferring control |
| IAM account | `account.disable` | Cutting off sign-in access |
| IAM role | `role.assign` | Granting technical capabilities |
| Credential | `credential.revoke` | Blocking a workload or client |

Having `read` does not imply `export`. Having `update` does not imply `approve`. A role label like `editor` or `admin` must map to specific **action + resource scope**.

### 6.1. Authorization When the Resource Does Not Yet Exist

For `POST /invoices`, the new invoice does not yet have an ID. The system must check `invoice.create` against the **intended tenant, business unit, parent, and resource type**, then safely assign ID/owner/scope upon creation.

Never accept `ownerId`, `tenantId`, or `classification=public` blindly from client input if those attributes govern access.

### 6.2. Changing Owners and Deleting Data

`changeOwner`, `delete`, and `share` typically impact multiple parties, requiring dedicated permissions and approvals on sensitive resources. `createdBy` serves historical auditability, not proof that the creator retains permanent admin rights.

## 7. RBAC: Role Permissions Must Bind to Resource Scope

**Role-Based Access Control (RBAC)** bundles permissions into roles. Yet roles are only safe when defined alongside resource/action scope.

| Role | Actions | Resource Scope |
|---|---|---|
| `crm.viewer` | `customer.read` | Granted tenant |
| `crm.support-agent` | `ticket.read`, `ticket.update` | Tickets in assigned group |
| `billing.creator` | `invoice.create` | Employee's business unit |
| `billing.approver` | `invoice.approve` | Approval limit and assigned unit |
| `document.owner` | `document.share` | Managed documents |
| `iam.reader` | `account.read` | Assigned IAM scope |

### 7.1. Groups Are Not Roles, and Roles Are Not Unlimited Access

IdP groups can be a vehicle for assigning roles. Yet membership grants actual access only when **application mapping** is designed and enforced. Removing a group in the IdP does not guarantee removing directly assigned SaaS roles.

### 7.2. Object-Level Separation of Duties

One person might be able to both create and approve invoices under two distinct roles. If policy forbids self-approving one's own invoices, the API must verify **`invoice.createdBy`**:

~~~text
if action == "invoice.approve"
   and invoice.createdBy == principal.id:
    DENY
~~~

Transaction-level SoD cannot be fully replaced by a role list alone.

## 8. ABAC: Resource Attributes in Decisions

**Attribute-Based Access Control (ABAC)** evaluates attributes of subject, resource, action, and environment.

Example document:

~~~json
{
  "id": "doc-1042",
  "tenantId": "tenant-A",
  "ownerId": "employee-120",
  "department": "finance",
  "region": "HN",
  "classification": "confidential",
  "status": "ACTIVE"
}
~~~

Illustrative policy:

~~~text
ALLOW when:
  principal.status == ACTIVE
  AND principal.tenantId == resource.tenantId
  AND principal.department == resource.department
  AND action == "document.read"
  AND resource.classification IN principal.allowedClassifications
  AND session.authStrength satisfies policy
~~~

This is pedagogical logic, not a direct policy language. Real systems must specify missing-attribute behavior, data sources, policy conflicts, and override permissions.

### 8.1. Attributes Must Have Authoritative Sources

`department`, `region`, `tenantId`, and `role` used for access grants must originate from HRIS/IdP/IAM or governed data stores. **Never trust client headers or JSON claiming `isAdmin=true`.**

Resource attributes like owner/classification must be read from trusted databases or metadata services, never user-selectable parameters.

### 8.2. Missing Metadata Must Not Open Access

If a resource lacks `tenantId` or classification, never treat it as `ALL` or `PUBLIC`. For sensitive resources, deny or route to a policy-defined verification workflow.

### 8.3. Resource State Alters Permissions

A `DRAFT` invoice can be edited, yet once `APPROVED` it must be frozen. An `ARCHIVED` document may become read-only. Resource state therefore needs sufficient freshness for sensitive actions.

## 9. ACL and ReBAC: Relationship-Based Permissions

An **Access Control List (ACL)** attaches grants directly to a resource:

~~~text
document D-1042:
    owner: employee-120
    viewers:
      - employee-121
      - group-finance
    temporary-share:
      - partner-11 until 2026-12-01
~~~

**Relationship-Based Access Control (ReBAC)** expresses relationships among subjects, groups, workspaces, owners, and resources.

~~~mermaid
flowchart LR
    U[User An] -->|member| G[Group Finance]
    G -->|viewer| W[Workspace Budget]
    W -->|contains| D[Document D-1042]
    M[Manager Binh] -->|approver| W
    P[Partner] -->|temporary-viewer| D
~~~

### 9.1. Permissions Can Arrive Through Multiple Paths

A user can view a document via a group, direct ACL, parent folder, or share link. Revoking one group **does not guarantee** all other paths are eliminated.

### 9.2. "Owner" Can Have Multiple Meanings

- **Business owner:** responsible for content and data classification.
- **Technical owner:** responsible for operations.
- **Access owner:** permitted to share/modify ACLs.
- **Created by:** historical attribute.

Never assume all four are identical or that the creator holds admin rights forever.

## 10. Tenant Isolation Is a Critical Resource Boundary

A multi-tenant SaaS may have the same invoice ID `1001` across several companies. If the backend checks only the `billing.viewer` role without verifying tenant, a user in company A can view company B's data.

~~~text
Request:
   principal.tenantId = tenant-A
   principal.role = billing.viewer
   action = invoice.read

Target:
   invoiceId = 1001
   invoice.tenantId = tenant-B

Expected: DENY
~~~

Required controls:

1. Derive tenant from the verified principal/policy.
2. Look up resources scoped by both tenant and ID.
3. Apply tenant scoping in APIs/filters/databases.
4. Prevent tenant A's `admin` role from becoming global admin.
5. Keep B2B/federation from opening access via claims from another issuer.
6. Log principal and target tenants in audits where appropriate.

### 10.1. Namespaced IDs

`resourceId=1001` alone does not uniquely identify an object system-wide. Correlation, policy caches, and audits must consider tenant/namespace as well.

### 10.2. Enforce Across All Access Paths

Not only primary read endpoints: bulk APIs, exports, GraphQL, reporting services, webhooks, background jobs, and presigned download URLs all need tenant-boundary enforcement.

## 11. BOLA/IDOR and BFLA

**Broken Object Level Authorization (BOLA)** is the flaw of failing to verify whether a user has permission for a specific object. **IDOR** is a manifestation where an object reference is used without control.

Example:

~~~http
GET /api/customers/CUST-102 HTTP/1.1
Authorization: Bearer <access-token>
~~~

The user has scope `customer.read`, yet `CUST-102` belongs to a different tenant. If the API checks only scope, data can leak.

**Broken Function Level Authorization (BFLA)** allows invoking unauthorized functionality, such as a regular user calling `POST /admin/users/disable`.

| Check | Function | Insufficient on Its Own For |
|---|---|---|
| Token/signature | Confirms trusted credential | Object-level permissions |
| Scope/role | Which API group can be called | True tenant and owner |
| Resource lookup | Loads the right object | Whether viewing that object is allowed |
| Object-level authz | Checks permission on the instance | SoD, MFA, and extra data policies |
| Response filtering | Returns only valid fields | Other mutation/export permissions |

### 11.1. List/Search/Export Also Carry BOLA Risk

The backend must query only permitted objects, avoiding leaks via total counts, search suggestions, sorting, or exports. Never return the full dataset to the client to filter in JavaScript.

### 11.2. Share Links Are Access Paths

A link containing a capability token may keep working after its creator's IdP account is locked. Enforce owners, TTLs, revocation, and audits on links; access via links must be treated as a form of grant.

## 12. PEP, PDP, and Policy Data Sources

An authorization architecture can separate:

- **PEP (Policy Enforcement Point):** blocks or permits requests at the API/service/database.
- **PDP (Policy Decision Point):** computes PERMIT/DENY.
- **PIP (Policy Information Point):** supplies trusted attributes.
- **PAP (Policy Administration Point):** governs and versions policies.

~~~mermaid
flowchart TD
    C[Authenticated Client] --> PEP[API Service / PEP]
    PEP --> PDP[PDP: Evaluate policy]
    PAP[PAP: policy owner/version] --> PDP
    IAM[IAM: subject and lifecycle] --> PIP[PIP: trusted attributes]
    DB[Resource metadata: owner/tenant/classification] --> PIP
    PIP --> PDP
    PDP -->|PERMIT or DENY| PEP
    PEP -->|PERMIT| R[(Protected Resource)]
    PEP -->|DENY| ERR[Reject]
~~~

A small application can combine these functions in-process rather than needing multiple microservices. The rule is that **decisions must rely on trusted resource info and be enforced server-side**.

### 12.1. Gateways Do Not Replace Object Authorization

A gateway can validate access tokens and scopes, yet usually lacks knowledge of which tenant owns an invoice. Business APIs must continue enforcing object checks, or use a PDP with full resource data.

### 12.2. When the Policy Engine Fails

When a PDP/attribute source errors, never fall back to "allow all." For protected resources, enforce safe policy behavior, log errors, and alert. Public resources need pre-configured public policies rather than opening access during outages.

## 13. API Example: Backend Resource Verification

Suppose an app exposes `GET /v1/invoices/{invoiceId}`. The API must verify credentials, then verify the real object.

~~~text
function getInvoice(request):
    principal = verifyAuthenticatedPrincipal(request)
    if principal is NONE:
        return HTTP_401

    invoice = loadInvoice(request.invoiceId)
    if invoice is NONE:
        return HTTP_404

    if principal.status != ACTIVE:
        return HTTP_403

    if principal.tenantId != invoice.tenantId:
        return DENY_WITH_NON_DISCLOSING_RESPONSE

    if not principal.hasPermission("invoice.read"):
        return HTTP_403

    if not policyAllows(principal, "invoice.read", invoice, request.context):
        return HTTP_403

    return allowedInvoiceFields(invoice, principal)
~~~

This is pseudocode; real applications must handle race conditions, caching, policy consistency, and choosing 403 vs. 404 to avoid leaking object existence per policy.

### 13.1. Java/Spring Security Example with Permission Checks

~~~java
@Service
public class InvoiceQueryService {
    private final InvoiceRepository repository;

    public InvoiceQueryService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("@invoiceAuthorization.canRead(authentication, #invoiceId)")
    public InvoiceDto getInvoice(UUID invoiceId) {
        Invoice invoice = repository.findById(invoiceId)
            .orElseThrow(() -> new ResourceNotFoundException("Not found"));
        return InvoiceDto.fromAuthorizedInvoice(invoice);
    }
}
~~~

This snippet is an **explanatory skeleton**, not a complete production solution. Method security must be enabled, `canRead` must rely on trusted principal and resource state, and protections must prevent owner/tenant swaps **between check and read** (*time-of-check to time-of-use, TOCTOU*).

### 13.2. Controlling Tenant Directly in Queries

One approach fetches data through a repository with verified tenant constraints:

~~~sql
SELECT id, tenant_id, owner_id, status
FROM invoices
WHERE tenant_id = :trustedTenantId
  AND region IN (:authorizedRegions)
  AND deleted = false
ORDER BY id
LIMIT :limit OFFSET :offset;
~~~

`:trustedTenantId` and `:authorizedRegions` must come from trusted identity/policy sources. The query is only an **example of scope filtering**; it cannot replace role, classification, SoD, or other checks.

## 14. Resource in OAuth/OIDC and SSO

A Resource Server may receive an access token:

~~~json
{
  "iss": "https://login.corp.example",
  "sub": "employee-120",
  "aud": "billing-api",
  "exp": 1795400400,
  "scope": "invoice.read"
}
~~~

The API validates issuer, audience, signature/introspection, expiration, token type, and sender constraints if present. Only then does it check **scope, role, and resource instance**.

Never:

- Use an OIDC ID token instead of an API access token.
- Treat `scope=invoice.read` as permission to read all invoices.
- Trust group/tenant claims lacking a clear contract with the issuer.
- Trust `X-Role: admin` headers sent by browsers.
- Replace server-side checks with hidden UI buttons.

### 14.1. Sessions/Tokens Carrying Stale Permissions

A JWT issued before Mover/Leaver can retain old roles or regions until expiration. For sensitive resources, consider short-lived access tokens, introspection, policy freshness, revocation, or current-entitlement lookups. No single mechanism fits every IdP/API.

### 14.2. MFA and Step-Up Are Only Conditions

An API may require fresh/strong MFA when approving payments. Yet MFA does not grant `invoice.approve` on its own, nor replace transaction limits and SoD.

## 15. Resource in the Joiner Lifecycle

When a new employee joins, creating an account is not enough—**exact resource scope must also be established**.

Example: Chau joins Hanoi support:

1. HRIS verifies identity, department, branch, and start date.
2. IdP creates identity and enrolls SSO/MFA per policy.
3. IAM grants `support-agent` scoped strictly to Hanoi tickets.
4. SCIM/API provisioning creates accounts and syncs groups if supported by the app.
5. App or data owners approve sensitive permissions separately.
6. API enforces tenant/region checks on every ticket.
7. Audits record roles, scopes, effective timestamps, and readback.

**Wrong Joiner:** granting `support-agent` mapped to all customer data without tenant/region limits. That is an initial over-provisioning flaw.

### 15.1. Creating Accounts Before Start Date

Accounts may be prepared ahead of the start date, yet resource access must obey policy-defined effective times. Never assume a user existing in SaaS means they can read all resources immediately.

## 16. Resource in the Mover Lifecycle

Mover changes permission requirements while the identity may remain active.

Example: An transfers from Hanoi to Da Nang:

| Component | Before Mover | Valid After Mover |
|---|---|---|
| Identity | `employee-120` | Unchanged |
| Role | `crm.support-agent` | May remain unchanged |
| Scope | HN tickets | DN tickets |
| Attribute | `region=HN` | `region=DN` |
| Direct shares | Several HN files | Review, revoke if basis ended |
| Token/session | May contain HN claims | Invalidated per revocation strategy |

**The role did not change, yet Resource permissions did.** Comparing roles alone can leave old branch access behind.

### 16.1. Transferring Resource Ownership

A project lead moves teams while owning a workspace. IAM needs a process to:

- Identify the new business/access owner.
- Approve the ownership transfer.
- Verify data classification and tenant boundaries.
- Review existing direct grants/share links.
- Preserve `createdBy` without falsifying history.
- Audit and verify the old owner's permissions are revoked if needed.

### 16.2. Time-Limited Handover Access

Short overlapping access for handover may be permitted, yet requires **purpose, owner, scope, approval, TTL, and revocation verification**. Never keep old permissions forever "just in case."

## 17. Resource in Leaver and Deprovisioning

A departing employee may be a document owner, workspace member, direct-share recipient, or API credential caretaker. Disabling the IdP account may not clear all those access paths.

A Leaver process should:

1. Receive the termination event with authoritative identity ID and timestamp.
2. Block new logins at IdP/SSO.
3. Deactivate target accounts and revoke groups/roles via SCIM/API.
4. Revoke related direct ACLs, cloud grants, share links, and API keys.
5. Evaluate sessions, refresh tokens, access tokens, and local logins.
6. Transfer ownership of resources still serving business needs.
7. Reconcile effective permissions across target systems.
8. Record `VERIFIED`, `PARTIAL`, or `ESCALATED` based on evidence.

### 17.1. Subject Leaver Does Not Mean Deleting Resources

Invoices, tickets, and documents created by the employee may need retention for business or audit purposes. Revoking personal access and transferring ownership is usually preferable to deleting objects.

### 17.2. Failed Deprovisioning

A connector returning HTTP 200 while local roles or share links persist can leave resources accessible. **An accepted command is insufficient to conclude access is gone.** Perform readbacks and test access paths according to risk.

## 18. Service Accounts, Workload Identities, and Resources

Service principals are also subjects when accessing resources. For example, job `svc-invoice-export-prod` reads an aggregated dataset and writes reports to a bucket.

| Item | Example | Condition |
|---|---|---|
| Principal | `svc-invoice-export-prod` | Has technical/business owner |
| Action | `report.aggregate.read` | Not granted invoice approval |
| Source resource | Tenant A dataset | Not implicitly granted raw PII reads |
| Destination resource | Prefix `reports/tenant-A/` | Cannot write entire bucket |
| Credential | Workload federation or client credential | Proper trust, rotation, TTL |
| Environment | Production | Isolated from staging where boundaries require |
| Audit | Service ID, action, resource | Never log raw secrets/tokens |

### 18.1. Do Not Run Jobs with Personal Accounts

Workloads must have independent machine authentication, ownership, and permissions. When a technical owner leaves, revoke their personal rights and **transfer valid workloads** rather than auto-deleting a principal other systems depend on.

### 18.2. JML for Workload Resource Grants

- **Joiner:** create service principal, trust, audience, and minimal scope.
- **Mover:** update APIs, tenants, environments, owner; revoke old grants.
- **Leaver:** revoke credentials, roles, trust bindings, and effective access.

## 19. Residual Access on Resources and Reconciliation

Distinguish:

- **Desired access:** permissions allowed under current policy, ownership, and JML state.
- **Observed grants:** memberships, roles, and ACLs present in the target.
- **Effective access:** actions the resource actually accepts after evaluating inheritance, denies, sessions, and conditions.

~~~text
Grants to grant  = Expected permissions not yet properly granted
Grants to revoke = Access paths lacking valid basis
Complete         = Effective access matches current policy
~~~

Simple set subtraction over roles can fail when nested groups, direct grants, wildcards, and deny policies coexist.

| Source of Residual Access | Why It Does Not Disappear When One Role Is Removed |
|---|---|
| Nested group | Another group still confers the role |
| Direct ACL | Separate grant directly on the resource |
| Local SaaS role | Outside SCIM connector scope |
| Cloud policy | Inherited from project/resource policy |
| Database GRANT | Independent of the IdP |
| Session/JWT | Issued claims still accepted |
| Share link | Capability token independent of membership |
| Service account | Separate credential, unaddressed former owner |

### 19.1. Incomplete States Must Be Transparent

If revocation on a target is unverified, keep the workflow in `PENDING_VERIFICATION` or `PARTIAL` with clear ownership and SLA. Never turn 9 out of 10 systems into "Leaver complete" when the remaining system holds production access.

## 20. Auditing Resource Authorization

Audits must answer **"Who did or attempted to do what on which resource, and why was it permitted or denied?"**

Information typically needed:

- Trusted principal ID, user/workload type, JML status.
- Resource type, ID/namespace, tenant, and classification.
- Action, timestamp, access channel.
- Governing role/grant/relationship/attributes, policy version.
- Result `PERMIT`, `DENY`, `STEP_UP`, or evaluation error.
- Correlation ID linking request, IAM event, and ticket.
- Revocation results, target readbacks, and exceptions if any.

~~~json
{
  "eventId": "resource-authz-2026-005",
  "principalType": "USER",
  "principalRef": "employee-120",
  "action": "invoice.read",
  "resource": {
    "type": "invoice",
    "id": "INV-1042",
    "tenant": "tenant-B"
  },
  "policyVersion": "billing-resource-v7",
  "decision": "DENY",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "lifecycleState": "ACTIVE",
  "observedAt": "2026-11-23T09:10:00+07:00",
  "correlationId": "IAM-AUTHZ-1842"
}
~~~

This is an illustrative schema. Never store access tokens, passwords, private keys, document contents, or unnecessary PII in logs.

### 20.1. Operational Metrics

| Metric | Purpose |
|---|---|
| Cross-tenant blocked requests | Detect out-of-scope access or misconfigurations |
| Share of endpoints enforcing object-level checks | Measure authorization coverage |
| Direct grants/share links lacking owner/TTL | Find residual access |
| Time to revoke grants after Mover/Leaver | Assess open exposure window |
| Share of resources with complete owner/classification | Policy attribute quality |
| Overdue `PARTIAL` cases | Track connector/reconciliation failures |
| Share of audits with policy version | Trace decision rationale |
| Workload grants lacking owner | Manage non-human identities |

## 21. Case Study: Financial Document Ownership Transfer During User Mover

### 21.1. Before the Change

Document `DOC-778` belongs to tenant A, classified `confidential`, with access owner Hoa. Hoa transfers to another team and later leaves the company.

~~~json
{
  "id": "DOC-778",
  "tenantId": "tenant-A",
  "classification": "confidential",
  "businessOwner": "finance-team-A",
  "accessOwner": "employee-hoa",
  "readerGroup": "group-finance-A",
  "directShares": ["employee-hoang"]
}
~~~

### 21.2. Actions During Mover

1. HRIS records Hoa's team transfer and effective time.
2. IAM recomputes expected access; grants from old groups are reviewed.
3. Data owner approves transferring `accessOwner` to Minh.
4. API checks `document.changeOwner` on `DOC-778`.
5. The document stays in tenant A; `createdBy` metadata is not overwritten.
6. Direct shares/share links are reviewed, and Hoa's old permissions are revoked per policy.
7. The system reads back effective access to verify.

### 21.3. Actions During Leaver

1. IdP blocks new authentications for Hoa.
2. Provisioning removes groups/roles and disables accounts in applications.
3. Remaining ACLs, tokens/sessions, and access paths are handled.
4. Minh continues managing `DOC-778`; data and audits are retained per policy.
5. Workflow marks VERIFIED upon evidence, or PARTIAL if revocation is incomplete.

**Lesson:** **Subject** lifecycle changes may require updating **resource grants/owners**, yet do not mean deleting the resource.

## 22. Resource Authorization Test Matrix

| Test | Expected Outcome |
|---|---|
| Unauthenticated read of internal resource | Deny |
| Valid token but missing role | Deny |
| Valid role, yet object belongs to another tenant | Deny |
| User changes object ID in URL | Recheck permissions against new object |
| Has read access but attempts export | Deny if lacking export permission |
| Search/list includes unauthorized objects | No data leak, wrong count, or suggestions |
| Bulk update contains unauthorized object | Check every object and transaction policy |
| Unauthorized user changes owner | Deny |
| Parent folder permits, yet file is restricted | Honor file policy |
| Expired or revoked share link | No access |
| Group removed while direct ACL remains | Detect residual access |
| Mover transfers HN to DN | Block HN data after revocation window |
| Leaver holds old session | Block per policy and revocation capability |
| Service principal accesses wrong tenant | Deny |
| Gateway blocks, yet backend has direct path | Backend never trusts forged headers |
| Policy engine fails | Never fail-open arbitrarily |
| Resource lacks required metadata | Never auto-grant broad access |
| Correct tenant, role, and scope | Permit exact action and fields |
| Self-created and self-approved where SoD forbids | Deny |
| Export generates downloadable file | New file and link also enforce authorization |
| Resource changes owner between check and use | Prevent TOCTOU; block stale permissions |

**Testing practice:** Combine positive tests, negative tests, and boundary tests using authorized test data. Look beyond the UI to test direct APIs, exports, search, background workers, and Mover/Leaver transitions.

## 23. Common Misconceptions

**"A Resource is just a URL."** A URL is one locator; a resource is the protected object, which may have multiple aliases.

**"A viewer role means reading every instance."** No; owner/tenant/classification and other conditions still apply.

**"UUIDs cannot be guessed, so permission checks aren't needed."** False; IDs can leak and do not replace authorization.

**"Successful SSO/MFA means object authorization isn't needed."** False; authentication differs from authorization.

**"The author is always the owner."** Not by default; `createdBy` serves auditing, and ownership can legitimately transfer.

**"Removing a SCIM group revokes all file access."** Not if direct ACLs, local roles, or share links remain.

**"The gateway already checked the token, so the backend needs no authorization."** Gateways often lack resource metadata; services must enforce object-level checks.

**"Leaver means deleting every document the employee created."** No; revoke access and transfer/retain data per policy.

**"Service principals have no Mover/Leaver."** False; workloads changing APIs, environments, or owners also alter resource permissions.

## 24. Resource Authorization Design Checklist

1. **Inventory:** Are resource type, ID, tenant, owner, and classification clear?
2. **Namespace:** Is there no confusion across tenants/environments/projects?
3. **Action:** Are read, update, export, approve, share, and admin separated?
4. **Principal:** Are user, guest, or workload and trusted auth sources defined?
5. **Policy:** Are owner, version, approval, and conflict resolution defined?
6. **RBAC:** Are roles paired with resource scopes and least privilege?
7. **ABAC:** Do subject/resource attributes have valid sources and freshness?
8. **ACL/ReBAC:** Are direct grants and inherited permissions evaluated?
9. **Tenant isolation:** Do queries/APIs verify the object's true tenant?
10. **BOLA:** Is every object instance authorized?
11. **BFLA:** Do admin/export/bulk endpoints have dedicated permissions?
12. **List/search/export:** Are unauthorized resources excluded from output?
13. **Derived resources:** Are download links, reports, and export files also protected?
14. **PEP/PDP:** Are there no bypasses around server-side enforcement?
15. **OAuth/OIDC:** Are access tokens validated without replacing resource policies?
16. **Joiner:** Do new grants match scope and effective timestamps?
17. **Mover:** Are old scopes, owners, groups, and direct shares reviewed and removed?
18. **Leaver:** Are accounts, ACLs, sessions/tokens, links, and credentials handled?
19. **Workload:** Do service accounts have separate owners, scopes, trust, and lifecycles?
20. **Cache:** Do stale permissions not outlive risk thresholds?
21. **Readback:** Is effective access verified at target systems?
22. **Audit:** Are principal/action/resource/policy/decision logged without exposing secrets?
23. **Negative tests:** Are wrong tenant, wrong role, swapped ID, expired, bulk, and download blocked?
24. **Exceptions:** Do temporary grants have an approver, TTL, and verified revocation?

---

**Key Takeaways:** **A Resource is the protected object or scope in Authorization**, not the token itself or an authentication step. Secure decisions combine **Subject + Action + Resource + Environment + Policy**, checking the **actual object**, tenant, owner, classification, and state. RBAC groups permissions by role; ABAC evaluates attributes; ACL/ReBAC express relationships. Across **Joiner–Mover–Leaver**, IdP/SSO, SCIM, and target systems must coordinate updates; only **reconciling effective permissions at the resource** proves access was properly granted and **residual access** was eliminated.
