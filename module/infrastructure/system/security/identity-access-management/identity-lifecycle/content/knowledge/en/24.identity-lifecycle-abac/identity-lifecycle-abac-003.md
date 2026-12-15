# Resource Attributes in ABAC: Resource-Based Authorization and Identity Lifecycle

A Finance employee successfully signs in via SSO and holds the `report.read` permission. However, the reporting system contains Finance data, HR data, and reports from different tenants. Checking only the `report-reader` role will not suffice: the application must know **which unit the specifically requested report belongs to, how sensitive it is, who owns it, what state it is in, and what restrictions apply**.

Those facts describing the resource are called **resource attributes**. Within **Attribute-Based Access Control (ABAC)**, resource attributes form one input group for authorization decisions alongside subject, action, and environment context attributes. They turn the question “Does the user have permission to read reports?” into a more precise question: **“Is this subject allowed to read this specific report, of this tenant, at this classification level, under current conditions?”**

This lesson belongs to the **ABAC** chapter of the **Identity Lifecycle** module. It focuses on defining, retrieving, verifying, updating, and using **resource attributes** for access control, connecting with **Joiner–Mover–Leaver (JML)**, **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of reducing **residual access**.

> **Key Principle:** Resource attributes used to allow or block access must come from an **authoritative source for the resource**, have appropriate freshness, and must never be trusted solely because the client placed them in the request.

## 1. What Is a Resource Attribute?

A **resource** is an object a subject wants to access or modify, for example:

- A document, invoice, report, or customer record.
- A repository, project, dashboard, or data table.
- An API endpoint, business record, or storage object.
- A secret, cloud bucket, virtual machine, or workload.
- An account, permission group, or policy that an administrator intends to modify.
- Data governed within a specific tenant or legal jurisdiction.

A **resource attribute** is a property describing a resource that can affect **allowing, denying, or requiring additional conditions** when performing an action on that resource.

Example of a report:

```json
{
  "resourceId": "report-2107",
  "resourceType": "REPORT",
  "tenantId": "tenant-a",
  "ownerDepartment": "FINANCE",
  "ownerId": "person-1045",
  "classification": "CONFIDENTIAL",
  "region": "VN",
  "state": "PUBLISHED",
  "projectId": "project-fp-42"
}
```

This is an **illustrative schema**. There is no mandatory set of field names applicable to every enterprise; systems must clearly define the meaning, valid values, storage source, and lifecycle of each field.

A policy might state:

```text
ALLOW report.read if:
  subject.lifecycleState == ACTIVE
  AND subject.tenantId == resource.tenantId
  AND subject.department == resource.ownerDepartment
  AND subject.roles contains report-reader
  AND subject.clearance suffices for resource.classification
```

This is **pseudocode** to explain the concept, not the formal syntax of a policy engine. The decision relies on **both subject and resource**, rather than checking a role alone.

### 1.1. Distinguishing the Four Attribute Groups in ABAC

| Group | Description | Examples |
|---|---|---|
| **Subject attributes** | Properties of the user, service principal, or workload. | `department`, `lifecycleState`, `clearance`, `tenantId`. |
| **Resource attributes** | Properties of the target object being accessed. | `ownerDepartment`, `classification`, `tenantId`, `state`. |
| **Action attributes** | Type of operation or nature of the request. | `read`, `export`, `approve`, `delete`. |
| **Environment attributes** | Conditions related to the request or session. | Timestamp, device posture, session assurance level, production environment. |

A piece of data may appear in multiple places, so distinguish **which entity it describes**. For instance, `department=FINANCE` of an employee is a **subject attribute**; `ownerDepartment=FINANCE` of a report is a **resource attribute**. Policies compare the two values, but their sources must not be swapped.

### 1.2. Resource Attributes vs. Resource ID and Permission

- **Resource ID:** resource identifier, such as `invoice-811`; a lookup key, not proof of permission on its own.
- **Resource attribute:** facts about the resource, such as `tenantId=tenant-a`, `state=PENDING`.
- **Permission:** abstract permission, such as `invoice.approve`; a role may contain this permission.
- **Policy decision:** result of evaluating permission **on a specific resource**, with current attributes and conditions.

The fact that a request includes a valid `invoiceId` does not mean the caller is allowed to read or approve that invoice. This is crucial for preventing **Broken Object Level Authorization (BOLA)/IDOR**.

## 2. Common Resource Attributes

### 2.1. Identification and Partitioning Group

| Attribute | Example | Role |
|---|---|---|
| `resourceId` | `doc-1001` | Identifies the exact target object. |
| `resourceType` | `DOCUMENT`, `INVOICE` | Selects the appropriate policy group. |
| `tenantId` | `tenant-a` | Isolates data between customers/units. |
| `organizationId` | `org-27` | Constrains organizational domain. |
| `projectId` | `project-42` | Restricts permissions by project. |
| `parentResourceId` | `folder-08` | Supports controlled inheritance of relationships/attributes. |

**Tenant isolation** is often among the most sensitive conditions. An `admin` role in tenant A must not automatically grant access to tenant B resources.

### 2.2. Ownership and Accountability Group

| Attribute | Example | What Must Be Clarified |
|---|---|---|
| `ownerId` | `person-1045` | Is owner the creator, business owner, or administrator? |
| `ownerTeam` | `finance-platform` | Which source manages the team and current members? |
| `ownerDepartment` | `FINANCE` | Does it change on Mover or ownership transfer? |
| `createdBy` | `person-0123` | Is it used for SoD checks? |
| `custodianId` | `person-0999` | How does technical custodian differ from business owner? |
| `dataSteward` | `data-office` | Who approves changes to classification and retention? |

**The creator is not necessarily the current owner.** Using `createdBy` in place of `ownerId` when the creator has left can inadvertently block valid work or retain permissions for someone no longer in that role.

### 2.3. Sensitivity and Data Classification Group

| Attribute | Example | Impact on Policy |
|---|---|---|
| `classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` | Limits who may view and act. |
| `containsPersonalData` | `true` | Can trigger personal-data protection rules. |
| `dataCategory` | `FINANCIAL_RECORD` | Applies corresponding business or legal controls. |
| `residencyRegion` | `VN` | Enforces processing/storage locality constraints where policy requires. |
| `retentionClass` | `BUSINESS_RECORD` | Governs deletion/archival operations per regulation. |
| `legalHold` | `true` | Can block deletion or modification of preserved data. |

The labels in the table **are not a universal classification standard**. The organization must publish the value set, sensitivity ordering (if hierarchical comparison is used), governance rights, and behavior when labels are missing.

### 2.4. Resource State and Lifecycle Group

Resources have their own lifecycle, distinct from a user's lifecycle:

```text
DRAFT -> IN_REVIEW -> APPROVED -> PUBLISHED -> ARCHIVED
```

Some conditions:

- `invoice.approve` is valid only when `state=PENDING_APPROVAL`.
- `document.update` is denied when `state=LOCKED`.
- `report.export` may be restricted when `classification=RESTRICTED`.
- `resource.delete` is denied when `legalHold=true`.
- `secret.read` is permitted only within valid workload and environment scope.

Avoid writing a policy that “allows by default if state is absent” when a resource is newly created and unclassified.

## 3. What Do Resource Attributes Mean in RBAC and ABAC?

### 3.1. Role-Only RBAC

An application might use:

```text
role = report-reader
permission = report.read
```

This states the kind of action the role supports, yet does not define **which objects fall within the role's scope**.

### 3.2. Resource-Scoped RBAC

A role granted with a scope:

```yaml
subjectId: person-1045
role: report-reader
scope:
  tenantId: tenant-a
  projectId: project-42
approvedAt: "2026-11-23T09:00:00+07:00"
```

A PEP can verify the role, tenant, and project of the resource. This approach still has RBAC elements yet already demands explicit **resource context**.

### 3.3. ABAC Comparing Attributes Across Sides

Example:

```text
PERMIT report.read when:
  subject.lifecycleState == ACTIVE
  AND subject.roles contains report-reader
  AND subject.tenantId == resource.tenantId
  AND subject.department == resource.ownerDepartment
  AND subject.clearance >= resource.classification
  AND resource.state == PUBLISHED
```

The `>=` operator only makes sense when clearance/classification are defined by a **policy-managed ordering relation**; arbitrary string lexicographical comparison must not be used.

### 3.4. Permissions Must Not Be Mixed with Attributes

| Item | Example | Question |
|---|---|---|
| Role/entitlement | `finance-reader` | What type of action is the subject allowed to perform? |
| Resource attribute | `ownerDepartment=FINANCE` | Which scope does the resource belong to? |
| Context | `sessionAssurance=MFA` | Which conditions does the current request satisfy? |
| Policy | `role=finance-reader AND department match` | When is an action allowed? |

If a broad role has been granted yet the resource lacks trusted tenant/classification data, the policy must not infer that all resources are accessible.

## 4. Authoritative Sources for Resource Attributes

A central question in ABAC is **where attributes come from and who is permitted to change them**.

### 4.1. Resource Attributes Should Come from Resource-Managing Systems

Examples:

| Attribute | Typically Suitable Source | Who May Modify? |
|---|---|---|
| `invoice.tenantId` | Business database / tenant registry. | Controlled resource creation/transfer flows. |
| `invoice.amount` | Accounting system. | Approved document amendment workflow. |
| `invoice.createdBy` | Audit recorded at creation. | Usually disallowed from direct client edits. |
| `document.classification` | Data catalog/DLP or steward-managed metadata. | Data owner/steward per policy. |
| `document.ownerTeam` | Resource catalog or repository. | Authorized ownership transfer workflow. |
| `resource.state` | Business state machine. | Permitted state-transition actions. |
| `bucket.environment` | Cloud inventory/IaC registry. | Authoritative pipeline/governance. |
| `secret.ownerWorkload` | Secrets manager and service catalog. | Workload owner per workflow. |

Not every product has all equivalent sources. What matters is having an **authoritative source per attribute** rather than treating all metadata as equally trustworthy.

### 4.2. Client-Supplied Attributes Are Not Trusted by Default

Suppose an API receives:

```http
PATCH /api/reports/report-2107 HTTP/1.1
Content-Type: application/json

{
  "title": "Quarterly report",
  "tenantId": "tenant-b",
  "classification": "PUBLIC",
  "ownerId": "person-other"
}
```

If the client only has permission to edit `title`, the server **must not** copy `tenantId`, `classification`, and `ownerId` into the database. This is a **mass assignment/property-level authorization** risk: a user alters metadata used by policy to expand permissions.

Countermeasures:

1. Use per-action DTOs/schemas containing only fields the user is permitted to edit.
2. Fetch the current resource from a server-side source.
3. Check authorization for **the action of modifying each sensitive attribute**.
4. Apply validation and state-transition rules.
5. Audit before/after values as needed.
6. Re-evaluate permissions when new metadata affects access boundaries.

**Someone allowed to edit document content is not automatically allowed to lower classification or transfer owner.**

### 4.3. Distinguishing Verified Attributes from Self-Asserted Attributes

Not all attributes are used to decide permissions:

- `displayTitle`: may be user-entered, mainly for display.
- `tags`: may assist search, yet not necessarily trustworthy enough for ABAC.
- `classification`: if affecting permissions, requires labeling policy and source governance.
- `tenantId`: critical boundary, should be established and protected server-side.
- `businessOwner`: requires source/approval upon transfer.

If an organization wants to use user-created tags in security policies, it must first design **tag-modification permissions** and a trusted classification mechanism.

## 5. Resource Attribute Evaluation Architecture

In a policy-based access control model, responsibilities can be separated into:

- **Policy Enforcement Point (PEP):** enforces decisions at API/gateway/service.
- **Policy Decision Point (PDP):** evaluates policies and returns decisions.
- **Policy Information Point (PIP):** supplies subject/resource/environment attributes.
- **Policy Administration Point (PAP):** manages policies, versions, and approvals.

These terms represent **logical roles**; a monolithic application can implement multiple roles within the same codebase.

### 5.1. Request Evaluation Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant API as PEP / Backend API
    participant RES as Resource DB / Catalog
    participant IAM as IAM / IdP / PIP
    participant PDP as Policy Decision Point
    participant AU as Audit

    C->>API: GET /reports/report-2107
    API->>API: Verify token/session and principal
    API->>RES: Read report by ID and tenant boundary
    RES-->>API: Resource attributes + version
    API->>IAM: Read subject status / entitlements
    IAM-->>API: Context with source and freshness
    API->>PDP: subject, action, resource, environment
    PDP-->>API: PERMIT / DENY / INDETERMINATE
    alt PERMIT
        API->>API: Execute with exact resource/scope
        API-->>C: Permitted data
    else Not PERMIT
        API-->>C: Deny per policy
    end
    API->>AU: Decision ID, policy version, evidence refs
```

**Reading resource attributes after permitting without re-checking** can lead the PDP to decide based on a different object than the one executed upon. The checked resource must be bound to the accessed resource.

### 5.2. Do Not Check Only in UI and Skip Backend

A UI may hide the `Delete` button for `classification=RESTRICTED` resources, yet a user can still call the API directly.

- UI improves UX but **is not a sufficiently trusted protection point**.
- Backend must fetch resource attributes and check actions at the PEP.
- For APIs accessing multiple records, apply policy per object or filter safely.
- Internal services also require appropriate enforcement, not only external gateways.

### 5.3. Evaluation Outcomes

| Outcome | Meaning | What Should PEP Do? |
|---|---|---|
| **PERMIT/ALLOW** | Policy allows within the evaluated context. | Execute exact resource/action/scope and obligations. |
| **DENY** | Blocking condition holds or insufficient permissions. | Deny, record minimal audit. |
| **NOT_APPLICABLE** | Specific rule does not apply. | Combine policies per configured strategy. |
| **INDETERMINATE** | Missing facts or evaluation error. | Do not grant sensitive access automatically; alert/remediate. |

Result labels depend on the engine. What matters is **never turning a failure to read classification/owner/tenant into a value that enables ALLOW**.

## 6. Designing Schemas for Resource Attributes

Resource attributes need **stable semantics**, not just a freeform key–value table.

### 6.1. Minimum Data Specifications

Each permission-affecting attribute should specify:

1. **Canonical name:** e.g., `resource.tenantId`.
2. **Data type:** ID string, enum, number, timestamp, Boolean, set.
3. **Scope:** organization, tenant, project, resource, or sub-resource.
4. **Authoritative source:** database, data catalog, cloud API, resource owner registry.
5. **Who/which workflow may modify:** permission to change the attribute.
6. **Valid values:** enum, validation, and unknown state.
7. **Default value:** whether a default is permitted, especially for sensitive attributes.
8. **Inheritance:** whether inherited from folder/project/tenant.
9. **Expiration and versioning:** when changes occur, whether history must be retained.
10. **Policy impact:** which actions are affected when the attribute changes.

### 6.2. Metadata Model Example

```json
{
  "resource": {
    "id": "document-501",
    "type": "DOCUMENT",
    "tenantId": "tenant-a",
    "projectId": "project-42",
    "ownerTeam": "finance-ops",
    "classification": "CONFIDENTIAL",
    "state": "PUBLISHED"
  },
  "metadata": {
    "version": 12,
    "observedAt": "2026-12-01T10:05:00+07:00",
    "sourceSystem": "document-catalog",
    "classificationAuthority": "data-governance",
    "ownerAuthority": "project-registry"
  }
}
```

This is a reference structure to explain **provenance**, **version**, and **freshness**; it is not the schema of a specific product. A system can manage attributes from different sources rather than in a single record.

### 6.3. Immutable, Mutable, and Derived Attributes

| Group | Example | Risks to Control |
|---|---|---|
| **Immutable or near-immutable** | `resourceId`, historical `createdBy`. | Clearly define migration or delete/recreate behavior. |
| **Mutable** | `ownerTeam`, `state`, `classification`. | Who may edit, and when does invalidation occur? |
| **Derived** | `effectiveClassification` computed from parent folder or data type. | Are inheritance rules complete, is the cache fresh? |
| **External** | `residencyRegion` from resource inventory/cloud provider. | Trustworthiness and changes outside the application. |
| **Computed per request** | `isOwnedByRequester` from principal–resource relationship. | Computed from trusted data and the right account? |

Do not store an indefinite `isAccessible=true` flag as a resource attribute when it is actually a **policy result depending on subject, action, and time**.

## 7. Resource Classification and Clearance

Data classification is a common use case for resource attributes.

### 7.1. Establishing a Classification Hierarchy

Hypothetical internal example:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

When an organization has an approved hierarchy, policies can require **subject clearance to meet resource classification**. Yet this is not an automatic rule for all data: **need-to-know, tenant, purpose, and business conditions** may still apply.

Example:

```text
PERMIT document.read if:
  subject.tenantId == resource.tenantId
  AND subject.clearance dominates resource.classification
  AND subject is within the valid need-to-know set
  AND account meets lifecycle requirements
```

The term `dominates` represents a policy-defined relation, not ordinary string comparison.

### 7.2. When Classification Changes, Permissions Must Change

A document is reclassified from `INTERNAL` to `RESTRICTED`. If the application still caches the old ALLOW in a session, users can keep reading data that is no longer appropriate.

Required actions:

- Record the version and time of the classification change.
- Emit invalidation events to evaluators/caches.
- Re-check permissions for sensitive requests.
- Apply handling rules when classification is unknown.
- Check sharing links, exported copies, or related application permissions as feasible.
- Audit who performed the reclassification and approval if required by policy.

### 7.3. Default Classification on Resource Creation

If a new document has not yet been assigned a classification:

- Do not default to `PUBLIC` merely for convenience.
- Set a **UNCLASSIFIED/REVIEW_REQUIRED** state and restrict operations per policy.
- Provide a mechanism to determine classification from data type, storage location, or data steward.
- Once classification completes, update policy context and related caches.

**Missing attribute** differs from `PUBLIC`. This distinction easily causes fail-open vulnerabilities.

## 8. Resource Tenant, Owner, and Scope

### 8.1. Tenant ID as an Access Boundary

For multi-tenant SaaS, policies often require:

```text
subject.tenantId == resource.tenantId
```

The resource tenant ID must be fetched from the database/resource registry, not from an unverified client-supplied URL.

Example request:

```http
GET /tenants/tenant-a/reports/report-2107 HTTP/1.1
Authorization: Bearer <test-token>
```

If `report-2107` actually belongs to `tenant-b`, the server must not grant access just because the path says `tenant-a`. Check **resource ID → actual tenant** and principal scope.

### 8.2. Owner Differs from Creator

A record was created by employee An, and ownership was later transferred to the Finance team. When An leaves:

- `createdBy=person-an` may be kept for auditing.
- `ownerTeam=finance-ops` represents current responsibility.
- Permissions based on `creator` should not continue for An if valid conditions no longer hold.
- Permissions based on `ownerTeam` must evaluate group members and effective roles.

Never use “`createdBy == subjectId` → always ALLOW” while skipping Leaver, tenant, classification, and resource state.

### 8.3. Changing Owner Is a Sensitive Action

Changing `ownerId` or `ownerTeam` can:

- Grant access to a new group.
- Revoke access from the old owner.
- Change who may approve/delete the resource.
- Affect retention, workflows, and audit accountability.

Therefore `resource.transferOwnership` needs a dedicated policy, approval, and readback; users should not be able to set `ownerId` arbitrarily inside normal update payloads.

## 9. Resource Attributes Inherited from Hierarchies

Many systems have hierarchical structures:

```text
Tenant A
  └── Project Finance
        └── Folder Payroll (RESTRICTED)
              ├── Document D1
              └── Document D2
```

If D1 has no separate `classification`, policy can specify **inheriting classification from the folder**.

### 9.1. Questions to Define Clearly

1. Which attributes are inherited? `tenantId`, `classification`, `ownerTeam`?
2. May a child resource override a parent attribute?
3. When parent and child differ in classification, which rule wins?
4. How does moving a document to another folder alter permissions?
5. When a parent is deleted or moved, do child resources retain valid mappings?
6. How are caches of effective attributes invalidated?
7. Is **broadening** inheritance allowed, or only inheriting restrictions?

For example, policy may choose **effective classification as the most restrictive level** of the resource and its ancestors unless an approved change workflow says otherwise. This is **a design choice**, not a mandatory ABAC rule.

### 9.2. Do Not Mix Metadata Inheritance with Membership

A `RESTRICTED` folder and a `finance-readers` group are two different types of data:

- Folder classification determines protection requirements.
- Group/role defines a form of subject permission.
- Subject–project relationship defines need-to-know scope.
- Policy combines them to reach a decision.

Someone in a group allowed to read Finance content must still be denied if the document belongs to another tenant or its classification exceeds policy conditions.

## 10. Resource State and State-Transition Conditions

Resource attributes can be business states, not just static metadata.

### 10.1. Invoice Approval Example

```text
Invoice:
  state = PENDING_APPROVAL
  amount = 72000000
  createdBy = person-1045
  ownerDepartment = FINANCE

PERMIT invoice.approve if:
  subject.active
  AND subject has approve permission matching amount limit
  AND invoice.state == PENDING_APPROVAL
  AND subject.id != invoice.createdBy
  AND subject.tenantId == invoice.tenantId
```

The condition `subject.id != invoice.createdBy` is an example of **Separation of Duties (SoD)**. The system must not check only the role while ignoring who created the invoice.

### 10.2. Decision Attributes Can Change After Checking

Example of two requests approving the same invoice concurrently:

1. Request A reads `state=PENDING_APPROVAL`.
2. Request B also reads `state=PENDING_APPROVAL`.
3. B approves and transitions `state=APPROVED`.
4. A still executes using the stale authorization result.

This is a form of **Time-of-Check to Time-of-Use (TOCTOU)**. If resource state is a security condition, the PEP must bind execution to the evaluated version/state.

### 10.3. Illustrative Conditional Update

```sql
UPDATE invoices
SET state = 'APPROVED',
    version = version + 1
WHERE id = :invoiceId
  AND tenant_id = :trustedTenantId
  AND state = 'PENDING_APPROVAL'
  AND version = :expectedVersion;
```

This illustrates **concurrency control**; it does not replace the full authorization policy. The application must verify subject, permission, SoD, amount limit, and updated row count within an appropriate transaction boundary.

If resource owner/classification changes between PDP PERMIT and write time, **revalidate security conditions or synchronize transactions** so policy-violating actions are not committed.

## 11. Resource Attributes in the Joiner–Mover–Leaver Lifecycle

**Identity lifecycle** and **resource lifecycle** are related, yet distinct.

### 11.1. Joiner — Grant Access to the Right Resource Group

When a new employee joins:

1. HRIS/authoritative source verifies identity, unit, and effective date.
2. IAM/IGA creates the account and computes baseline roles/entitlements.
3. IdP/SSO supports sign-in per permitted conditions.
4. ABAC policy compares **new subject attributes** with **existing resource attributes**.
5. The employee may access only resources matching tenant, department, project, and classification.
6. Unclassified or ownerless resources must be handled per policy, not automatically opened.
7. Audits record decisions and outcomes.

For example, a new hire in Support must not view Finance payroll solely because they have a broad `document-reader` role.

### 11.2. Mover — Subject Changes While Resource May Stay Unchanged

Someone moves Support → Finance:

- `subject.department` changes from `SUPPORT` to `FINANCE`.
- Support documents still have `resource.ownerDepartment=SUPPORT`.
- Finance documents still have `resource.ownerDepartment=FINANCE`.
- After Mover, the department match condition must **deny** Support documents unless a valid exception applies.
- Old direct roles/grants and session claims must be handled separately.

**There is no need to modify all resource attributes when a person changes departments.** Typically, update subject context and entitlements, then re-evaluate permissions against unchanged resources. However, if that person was a **resource owner**, ownership or management roles may need transfer.

### 11.3. Leaver — Preserve Resources While Revoking the Departed Person's Access

A Leaver employee may be the creator or owner of many documents:

- **Documents must be retained** per retention/business operations.
- **Personal accounts must be blocked** at the effective time.
- **Ownership may need handover** to an authorized manager/team.
- `createdBy` may be kept for auditing, not as permanent permission.
- Sharing links, direct roles, tokens, and old sessions must be reviewed.
- Resource policies should not rely on the Leaver account still appearing as owner to keep granting them access.

Leaver **does not mean deleting every resource created by the departing employee**. Preserving business assets and blocking personal access are two goals that must work together.

### 11.4. JML Impact Table for Resource ABAC

| Event | Subject/Entitlement Changes | Related Resource Attributes | What to Verify |
|---|---|---|---|
| Joiner | ACTIVE and minimal roles. | Tenant, department, classification. | No out-of-scope access. |
| Mover | Department, role, project membership. | Owner team, project ID unchanged or updated per business. | Old permissions DENIED, new ones right. |
| Leaver | Account ineligible for access. | Owner/creator, resources needing handover. | No personal access paths left; valid data retained. |
| Contractor expiration | Sponsor/contract grant expires. | Sponsored resource/project. | No access past contract cutoff. |
| Rehire | Identity and permissions re-evaluated. | Historical ownership may exist. | Do not auto-restore all old permissions. |
| Workload retirement | Service principal deprovisioned. | Secrets/buckets/jobs tied to workload. | Revoke credentials/permissions, transfer owner if needed. |

## 12. Resource Ownership in Mover and Leaver

### 12.1. Resource Handover Is a Dedicated Workflow

Suppose an engineer administering repositories and deployment pipelines leaves. The system must:

1. Identify repositories, projects, jobs, and secrets they own or manage.
2. Distinguish **creator**, **current owner**, **administrator**, and **custodian**.
3. Hand over owner to an authorized team/identity.
4. Check whether direct permissions of the departing person remain on the resources.
5. Revoke personal accounts, credentials, sessions, and JIT privileges per policy.
6. Read back owner/permissions state at repo/cloud/CI-CD.
7. Retain audit records of creator and ownership changes.

A workflow that updates only `ownerTeam` in a catalog without updating actual resource policies can give a **false success**; reconcile at enforcement systems.

### 12.2. Resources Owned by a Service Account

If a resource is owned by a service principal:

- Administrative owner should normally be an **accountable team**, not only a machine account.
- A machine identity may be the acting principal creating the resource, yet does not itself reflect human accountability.
- When the engineer who created the service account Leavers, transfer custodian/ownership if needed.
- Do not delete a service principal still serving a valid workload.
- If the workload is decommissioned, handle remaining resources, secrets, and permissions on target systems.

## 13. ABAC, IdP/SSO, and SCIM: Who Supplies Which Attributes?

### 13.1. IdP/SSO Primarily Helps Authenticate the Subject

An IdP can issue SAML assertions or OIDC ID Tokens carrying permitted subject claims. Yet **resource attributes usually live in the target application**, not in the ID Token.

Example:

```text
OIDC ID Token (verified):
  subject.id = person-1045
  tenant = tenant-a
  department = FINANCE

Document Application:
  resource.id = doc-501
  resource.tenantId = tenant-a
  resource.classification = RESTRICTED
  resource.ownerDepartment = HR

PDP:
  Checks subject + action + resource + environment
  -> DENY per policy
```

**Valid OIDC/SAML authentication** does not allow the client to assign classification or owner to a resource. If the frontend sends `classification=PUBLIC` in the request, the backend must still use trusted resource data.

### 13.2. SCIM Manages Users/Groups, Not a Store of All Resource Attributes

**SCIM** is commonly used to provision and synchronize Users/Groups where products support it. It **does not automatically update per-document classification, owner, or state**.

Examples:

- SCIM removes the Support Group after a Mover.
- Application ABAC still needs to read `resource.ownerDepartment` and evaluate conditions against the current subject.
- A direct role inside the application can persist outside SCIM's scope.
- A session or API token can continue carrying old claims.

Therefore **SCIM User/Group synchronization** and **resource attribute governance** are two cooperating yet distinct lines of control.

### 13.3. Directories and Source-of-Authority

A directory can hold `department`, groups, and subject account state. However, resource owner/classification usually live in the **resource management system**. If the company syncs resource labels into a directory, clarify:

- Is the directory the **system of record** or just a copy?
- How are resource metadata updates pushed?
- Which copy do policy consumers read?
- What are the version and propagation latency?
- Who is allowed to change labels?

Do not assume an LDAP group or SCIM attribute is the authoritative source for all document classification decisions.

## 14. Freshness, Caching, and Residual Access

### 14.1. Resource Attributes Can Change While a Session Is Alive

A document is relabeled from `INTERNAL` to `RESTRICTED` at 10:00. A user with a session from 09:00 had been allowed to view the document under the old classification.

If the PDP/PEP caches the ALLOW decision without invalidation, that user may continue viewing after the label changed.

Sources of stale context can include:

- Metadata caching in the API.
- PDP decision caches.
- CDNs or proxy layers holding data.
- Claims inside sessions/tokens.
- Out-of-sync resource catalog replicas.
- Client-side caches or pre-signed URLs valid under separate mechanisms.

Changing classification in the database **does not automatically delete already-exported copies**; examine all access paths and revocation capabilities.

### 14.2. Cache Keys Must Reflect the Resource

Dangerous example:

```text
cacheKey = subjectId + action
```

An ALLOW result for document A can be reused when accessing document B.

Conceptual approach:

```text
cacheKey = hash(
  subjectId,
  tenantId,
  action,
  resourceId,
  resourceAttributeVersion,
  entitlementVersion,
  policyVersion,
  relevantSessionContext
)
```

Not every system needs this exact key; it can be replaced with **reliable invalidation** or no caching of high-risk decisions. What cannot be skipped is that **an ALLOW result must never be reused outside the checked context**.

### 14.3. Sensitivity-Based TTL Rules

| Attribute | Risk If Stale | Handling Direction |
|---|---|---|
| `displayName` | Usually low. | Longer TTL if display-only. |
| `classification` | Can be high. | Invalidation on relabeling, appropriate TTL. |
| `tenantId` | Very high when moving resources/tenants. | Check server-side source and bind tightly. |
| `ownerTeam` | High during ownership transfer. | Attach version/update events. |
| `legalHold` | High for delete actions. | Read/recheck when executing sensitive actions. |
| `state` | High if deciding state transitions. | Conditional updates/transactions. |
| `residencyRegion` | Depends on compliance requirements. | Distinguish declared value from actual location. |

There is no **fixed numeric TTL** fitting every resource; base it on policy, action type, system mechanics, and risk.

### 14.4. Do Not Check Account State Alone

After a Leaver, a directory or IdP may mark the account disabled, yet:

- Direct SaaS roles still remain.
- SP sessions remain valid.
- Self-contained API tokens are not yet rejected by the resource server.
- Application-specific sharing links or credentials still work.
- Per-resource ALLOW caches persist.

Resource ABAC should coordinate with **current lifecycle state** and target revocation mechanisms; never declare “all permissions are gone” from a single directory record.

## 15. Evaluating Resource Lists: Filter First or Check Per Object?

Authorizing a single document differs from querying a list of 100,000 documents.

### 15.1. Mistake of Filtering in UI After Returning Data

An API does:

```text
1. SELECT * FROM documents
2. Return everything to browser
3. Browser hides unauthorized documents
```

This **is not secure access control**; the data already left the server before being hidden.

### 15.2. Filtering in Backend with Trusted Context

Conceptual SQL example:

```sql
SELECT id, title, classification
FROM documents
WHERE tenant_id = :trustedTenantId
  AND owner_department = :verifiedDepartment
  AND state = 'PUBLISHED';
```

This query only illustrates **filtering by resource attributes**. Real policies may also check clearance, project membership, legal hold, roles, and more. Never substitute a simple SQL query for the full policy when it omits those conditions.

### 15.3. Two Common Strategies

| Strategy | Suitable When | What to Watch |
|---|---|---|
| **Filter-before-fetch** | Large lists where predicates can be pushed to database/search engine. | Policy must translate accurately; recheck permissions for sensitive actions. |
| **Fetch-then-check on server** | Small counts, conditions hard to express in queries. | Avoid reading/scanning huge volumes; never send unfiltered data to client. |
| **Hybrid** | Common in real systems. | Use safe coarse filtering, then PDP checks each resource. |

Distinguish **protecting returned data** from **protecting write operations**. Even when a list API filters well, `PATCH /documents/{id}` must still enforce its own authorization.

### 15.4. Total Counts and Pagination Can Leak Information

If a response returns `totalCount=120000` even though the user can view only 20 records, that count can disclose resource scale outside their permissions. Depending on security requirements, compute count/filter/pagination over the **set of resources the caller is allowed to see**, preventing search endpoints from becoming inference channels.

## 16. When Resource Attributes Are Missing or Wrong

### 16.1. Distinguishing Three States

| State | Meaning | How to Handle |
|---|---|---|
| **KNOWN_VALID** | Verified value exists from an appropriate source. | Evaluate policy normally. |
| **UNKNOWN/MISSING** | No value or unreadable. | Per policy, usually disallow sensitive actions needing that attribute. |
| **INVALID/CONFLICTING** | Invalid value or two sources disagree. | Open verification and remediation workflow; do not pick an ALLOW-enabling value. |

For example, missing `classification` differs from `classification=PUBLIC`; nonexistent `ownerId` differs from `ownerId=NONE` under a defined schema.

### 16.2. Missing-Data Rules Should Be Explicit

```text
if resource.classification is UNKNOWN:
    DENY document.export
    record "CLASSIFICATION_UNVERIFIED"
```

This is an example of **fail closed** for a sensitive operation. For low-risk actions such as viewing identified public info, the organization can set a different policy; never accidentally fall back to default ALLOW simply because code failed to read an attribute.

### 16.3. Conflicts Between Sources

Example:

- Document catalog reports `classification=CONFIDENTIAL`.
- Search index holds label `INTERNAL`.
- API reads the search index and allows export.

Clearly define classification authority and conflict resolution. Until convergence, a sensitive action should not be decided solely from a **stale copy or less trusted source**.

## 17. Protecting Resource Attributes from Tampering

Common failure modes and attacks:

| Risk | Example | Control |
|---|---|---|
| **Mass assignment** | User changes `classification` to PUBLIC in title-update payload. | DTO allowlists and property-level authorization. |
| **IDOR/BOLA** | User swaps `documentId` to view another tenant's document. | PEP checks actual resource and principal scope. |
| **Tenant spoofing** | Client sends fake `tenantId`. | Tenant from verified token/session and database. |
| **Metadata tampering** | User changes `ownerId` to become owner. | Authorize ownership transfers and audit. |
| **Stale classification** | Cache retains label from before sensitivity upgrade. | Version/TTL/invalidation. |
| **Confused deputy** | Over-privileged service used on behalf of an unauthorized user. | Distinguish acting principal from delegated subject/scope. |
| **TOCTOU** | Resource changes state after PDP PERMIT. | Transaction/version/conditional write. |
| **Cross-tenant mapping** | Colliding IDs across tenants. | Namespacing, tenant-aware lookups, and authorization. |
| **Unsafe inheritance** | RESTRICTED document overwritten by less restrictive folder label. | Clear inheritance and precedence policies. |
| **Missing attribute fail-open** | Unreadable classification treated as PUBLIC. | UNKNOWN and safe default handling. |
| **Out-of-order events** | Old ownership event overwrites newer decision. | Versioning/event ordering and authoritative revalidation. |
| **Overbroad admin role** | Single-project admin edits metadata across all tenants. | Role scope/resource boundaries and SoD. |

### 17.1. Separate Usage Permissions from Attribute-Modification Permissions

A good policy distinguishes:

- `document.read`: read content within scope.
- `document.update-content`: edit content.
- `document.change-classification`: change security label.
- `document.transfer-ownership`: change owner.
- `document.change-retention`: change retention/deletion rules.
- `document.delete`: delete document if eligible.

Lumping all of these into `document.edit` lets a content editor **lower security requirements** to open access against policy.

## 18. Resource Attributes for Service Accounts and Workloads

Not every resource is a user-owned document. In cloud and service-to-service authorization, a resource can be:

- Cloud bucket, database, secret, queue, topic.
- API service and endpoint.
- Project/namespace/cluster.
- Artifact, repository, or pipeline.
- Key and certificate.
- Managed IAM role or policy.

### 18.1. Resource Labels in Cloud Environments

A bucket may have:

```json
{
  "resourceId": "bucket-invoice-prod",
  "resourceType": "OBJECT_STORAGE",
  "tenantId": "tenant-a",
  "environment": "production",
  "ownerTeam": "finance-platform",
  "dataCategory": "FINANCIAL",
  "classification": "CONFIDENTIAL"
}
```

A sample policy might allow a workload to read the bucket when:

```text
subject.type == WORKLOAD
AND subject.workload == invoice-sync
AND subject.environment == production
AND subject.tenantId == resource.tenantId
AND resource.dataCategory == FINANCIAL
AND action == object.read
AND credential.audience == approved-storage-service
```

This example is illustrative only. On real cloud platforms, verify **which tags/attributes the policy engine actually supports**, where they apply, how tag modification is prevented, and missing-tag behavior.

### 18.2. Do Not Trust Workload-Supplied Labels

If a workload can tag a production resource with `environment=development` to pass a less restrictive policy, resource labels are no longer trustworthy security evidence.

Govern permissions for:

- Who may create resources?
- Who may set/edit security-sensitive tags?
- Can tags be changed after access is granted?
- Does changing tags require approval or go through an IaC pipeline?
- Is policy checked against the real resource or only request metadata?
- Is there readback after relabeling?

### 18.3. When a Workload Owner Leaves

An engineer created a service principal and multiple resources before leaving. Upon their departure:

1. Revoke **personal** permissions across cloud, vault, CI/CD, and resources.
2. Check which valid workloads the resources still serve.
3. Hand over owner/team for active resources.
4. Assess secrets/tokens the engineer could previously access.
5. Do not auto-delete production resources or service principals if the workload still needs them.
6. Remove grants no longer valid, audit, and reconcile results.

Service identities have their own lifecycle; the creator's `employeeStatus` must not be treated as the sole state of the resource or workload.

## 19. Practicing Resource Attribute Policies in Java

A Java service can separate:

1. Authentication to obtain the verified principal.
2. Resource repository to read current attributes.
3. Context builder normalizing facts.
4. Policy engine to make decisions.
5. Business enforcement and transactions.
6. Audit logging to store evidence.

### 19.1. Illustrative Data Types

```java
record ResourceAttributes(
    String resourceId,
    String tenantId,
    String ownerDepartment,
    String classification,
    String state,
    long version
) {}

record SubjectContext(
    String subjectId,
    String tenantId,
    String department,
    String lifecycleState,
    Set<String> roles
) {}

record AuthorizationInput(
    SubjectContext subject,
    String action,
    ResourceAttributes resource
) {}
```

These `record` definitions are Java examples without validation, enums, null handling, provenance, or complete authorization logic. Production should use types ensuring consistency and avoid raw string comparisons for sensitive labels.

### 19.2. Backend Authorization Check Pseudocode

```text
readReport(httpRequest, reportId):
    principal = authenticateAndVerify(httpRequest)

    subject = loadCurrentSubjectContext(principal)
    resource = reportRepository.getById(reportId)

    if resource is missing:
        return safeNotFound()

    if resource.tenantId != subject.tenantId:
        return denyWithoutResourceDisclosure()

    context = buildAuthorizationInput(
        subject = subject,
        action = "report.read",
        resource = resource,
        session = verifiedSessionContext(principal),
        policyVersion = currentApprovedVersion()
    )

    decision = policyEngine.evaluate(context)

    if decision != PERMIT:
        auditDeniedDecisionWithoutSensitiveValues(context, decision)
        return deny()

    return reportRepository.readAuthorizedReport(
        reportId, subject.tenantId, resource.version
    )
```

This is **conceptual pseudocode**, not a complete system. Error semantics, resource data scope, concurrency changes, tenant enforcement in queries, masking, and policy obligations must be defined.

### 19.3. Anti-Pattern: Trusting Client-Sent Resource Labels

```java
// Unsafe: classification and tenant are self-asserted by the request.
boolean canRead(
    String tokenRole,
    String requestedTenant,
    String suppliedClassification
) {
    return "reader".equals(tokenRole)
        && "PUBLIC".equals(suppliedClassification);
}
```

This snippet does not know which tenant or classification the **actual resource** has, whether the subject has proper scope, or whether `tokenRole` was verified.

The right design-level approach fetches the **authenticated principal** and **server-side resource attributes**, then evaluates policies and protects at the point of execution.

### 19.4. Binding Authorization to Transactions

For important modify/delete actions:

- Read current attributes and version.
- Evaluate authorization within the transaction or bind the outcome to the version.
- Verify conditions on commit.
- If owner/classification/state changed during processing, retry/re-evaluate appropriately.
- Log decision + write outcome, never confusing PERMIT with a successful write.

## 20. Testing Resource Attributes in ABAC

### 20.1. Core Test Matrix

| Test ID | Resource/Subject Condition | Expected |
|---|---|---|
| `RES-01` | ACTIVE subject, right role, same tenant, suitable classification. | PERMIT within valid scope. |
| `RES-02` | Same role, resource in different tenant. | DENY. |
| `RES-03` | Resource has higher classification than clearance. | DENY. |
| `RES-04` | Classification missing or unverified. | Do not auto-PERMIT sensitive resource. |
| `RES-05` | Client attempts to modify classification via title-only API. | Reject/ignore forbidden field. |
| `RES-06` | Client changes ownerId to make self owner. | DENY without transfer-ownership permission. |
| `RES-07` | Resource moves from INTERNAL to RESTRICTED during live session. | Permissions re-evaluated, no stale ALLOW used. |
| `RES-08` | Mover subject no longer matches resource's old department. | DENY old action per policy. |
| `RES-09` | Leaver subject holds unexpired old SSO token. | DENY per revocation policy. |
| `RES-10` | Owner team transferred when manager Leavers. | New owner valid; old owner has no out-of-policy access. |
| `RES-11` | Resource in LOCKED state. | Modify action DENIED. |
| `RES-12` | Invoice created by approver themselves. | DENY per SoD. |
| `RES-13` | Legal hold in effect. | Delete DENIED per policy. |
| `RES-14` | Classification inherited from RESTRICTED folder. | Not downgraded because document lacks its own label. |
| `RES-15` | Search/list spans resources across multiple tenants. | Return only permitted objects, including accurate count/pagination. |
| `RES-16` | PIP attribute unavailable. | INDETERMINATE or deny per policy, never fail-open. |
| `RES-17` | Resource state/tenant changes after PDP PERMIT. | Transaction/version check blocks incorrect execution. |
| `RES-18` | Service principal has right workload, out-of-scope resource. | DENY. |
| `RES-19` | Cached PERMIT for resource A tried against B. | Result not reused out of scope. |
| `RES-20` | Cloud tag modified by principal lacking metadata admin rights. | Rejected and audited. |

**Negative tests PASS when unauthorized access is denied.** A test checking only UI metadata fields without invoking the API/resource does not prove effective authorization.

### 20.2. Time-Boundary Testing

Where owner/classification/tenant can change, test:

- Before and after the attribute change timestamp.
- Requests in flight during attribute transition.
- Sessions/tokens issued prior to the update.
- Multi-instance caches not yet on the same version.
- Out-of-order or duplicated events.
- Resources moved between projects/folders/tenants.
- List queries while data is being reclassified.

For sensitive data, define the **maximum allowable duration for stale attributes** and test that threshold.

## 21. Reconciliation, Auditing, and Resource Attribute Drift Governance

### 21.1. Reconciliation Is More Than Comparing Roles

IAM typically compares **desired entitlements** and **actual entitlements**. With ABAC, include resource data:

- Do resources have accurate tenant, owner, classification, and state?
- Does resource metadata diverge from the data catalog/source-of-truth?
- Do users have valid roles/departments per JML?
- Is the effective access decision actually PERMIT or DENY?
- Do stale caches/claims create out-of-policy access?
- Are resources owned by Leavers or decommissioned workloads?

**A wrong resource classification** can create overly broad access even when all IdP roles are accurate.

### 21.2. Sample Finding Types

| Finding | Signal | Suggested Remediation |
|---|---|---|
| `RESOURCE_CLASSIFICATION_MISSING` | Sensitive resource lacks label. | Restrict needed permissions, add authoritative classification. |
| `RESOURCE_OWNER_STALE` | Owner is a Leaver or dissolved team. | Hand over ownership; do not re-grant personal rights. |
| `CROSS_TENANT_METADATA_MISMATCH` | Resource belongs to tenant B, index reports tenant A. | Block wrong access, fix source/index and read back. |
| `UNEXPECTED_RESOURCE_ACCESS` | Resource server allows beyond policy. | Prioritize by risk, inspect PEP/cache. |
| `RESOURCE_ATTRIBUTE_DRIFT` | Target metadata differs from authoritative source. | Controlled sync and verification. |
| `LEGAL_HOLD_NOT_ENFORCED` | Delete still permitted while hold is active. | Block action, investigate workflow. |
| `METADATA_WRITE_OVERPRIVILEGED` | Regular users can change classification/owner. | Reduce attribute-edit rights, check audits. |
| `RESOURCE_ATTRIBUTE_UNKNOWN` | Query error or missing read rights. | Record coverage gap and fix source. |
| `POST_MOVER_STALE_ACCESS` | Subject moved roles yet old resource still PERMITS. | Revoke grant, invalidate, read back. |

Finding names are **operational model suggestions**, not a universal standard code set.

### 21.3. Auditing a Resource-Attribute Decision

```json
{
  "eventId": "authz-res-00931",
  "subjectId": "person-1045",
  "action": "report.export",
  "resourceRef": "report-2107",
  "tenantId": "tenant-a",
  "resourceAttributeVersion": 12,
  "classification": "CONFIDENTIAL",
  "policyId": "report-export-policy",
  "policyVersion": "v5",
  "decision": "DENY",
  "reasonCode": "CLEARANCE_INSUFFICIENT",
  "evaluatedAt": "2026-12-01T10:05:00+07:00",
  "evidenceRef": "audit/decision-00931"
}
```

Example contains no secrets. Real audits should minimize sensitive data: do not log full resource contents, access tokens, session cookies, private keys, or unnecessary HR metadata.

### 21.4. Resource-Related KPIs

| Metric | Question |
|---|---|
| **Classification coverage** | How many sensitive resources have verified labels? |
| **Owner coverage** | How many resources have valid, active owners/teams? |
| **Cross-tenant access violations** | Were requests allowed across wrong tenants? |
| **Attribute freshness violations** | How many decisions used overly stale metadata? |
| **Policy-denied changes to sensitive tags** | Were unauthorized label/owner edits attempted? |
| **Post-Mover effective access drift** | How long does access to old resources persist? |
| **Post-Leaver access-block latency** | How soon after Leaver do resources actually deny? |
| **Resource orphan backlog** | How many resources lack valid owners? |
| **Metadata update verification rate** | How many attribute updates were read back? |
| **Unknown resource attribute checks** | Which areas lack evidence to conclude? |

A high rate of labeled resources does not prove labels are **accurate**. Measure source quality, label-editing permissions, and policy enforcement as well.

## 22. End-to-End Scenario: Finance Reports After a Mover

### 22.1. Context

Employee Linh is in Support with the `support-reader` role. On 01/12/2026, Linh transfers to Finance and receives `finance-report-reader`. The reporting app has two resources:

```yaml
resources:
  - id: report-support-01
    tenantId: tenant-a
    ownerDepartment: SUPPORT
    classification: INTERNAL
    state: PUBLISHED
  - id: report-finance-01
    tenantId: tenant-a
    ownerDepartment: FINANCE
    classification: CONFIDENTIAL
    state: PUBLISHED
```

The data is illustrative. Resource attributes did not change because no report ownership transfer occurred.

### 22.2. Before Mover

- Linh has department Support and matching Support role.
- Policy permits Support reports within scope.
- Policy denies Finance reports due to mismatched department and/or role.

### 22.3. After Mover

IAM receives the authoritative event and recalculates permissions:

```json
{
  "eventId": "mover-2026-033",
  "subjectId": "person-linh",
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "newDepartment": "FINANCE",
  "rolesAdded": ["finance-report-reader"],
  "rolesRemoved": ["support-reader"]
}
```

After the effective time:

| Request | Current Subject Context | Resource Attribute | Expected |
|---|---|---|---|
| Read Support report | Finance Department. | OwnerDepartment Support. | DENY, barring valid exception. |
| Read Finance report | Finance Department, right role. | OwnerDepartment Finance, CONFIDENTIAL. | PERMIT **only if** clearance/scope suffice. |
| Export Finance report | Finance Department. | Classification CONFIDENTIAL. | Per separate export policy; may DENY or step-up. |
| Read tenant B report | Tenant A. | Resource tenant B. | DENY. |

### 22.4. Potential Failure Modes

- IdP updated department, yet old session still holds Support.
- SCIM has not removed Support role at target.
- Resource catalog contains wrong ownerDepartment.
- Report API checks only role while omitting department and tenant.
- Classification was lowered to PUBLIC by an unauthorized person.
- Cached ALLOW decision from pre-Mover remains active.

The solution is **reading resource attributes from authoritative sources, checking current subject, handling invalidation, and testing effective access**. Granting new Finance access does not prove old Support access was revoked.

## 23. Scenario Exercises

### Scenario A — Downgrading a Label to Read a Document

A user has permission to edit titles, yet lacks permission to read RESTRICTED documents. The API accepts a payload containing both `title` and `classification=PUBLIC`; the application updates both fields and then allows reading.

**Question:** What is the main flaw?

**Hint:** Mass assignment and lack of property-level authorization. Editing content/titles differs from changing security labels; classification must be governed via a dedicated action.

### Scenario B — Same Role, Different Tenant

Two users both hold `project-admin`. A user in tenant A calls the API with a `resourceId` of a tenant B project and the API permits it.

**Question:** Which resource attributes were ignored?

**Hint:** Resource tenant and role scope. The backend must read the resource's real tenant and compare it with the principal, never trusting client-supplied paths.

### Scenario C — Departed Owner

A production repository has `ownerId` set to a Leaver employee. The ops team wants to delete the repository to “clean up HR data.”

**Question:** Is that safe?

**Hint:** Do not automatically delete business resources because the owner is a Leaver. Transfer owner/custodian, revoke personal permissions, check secrets, and retain audits per policy.

### Scenario D — Stale Label Cache

A document changes from INTERNAL to RESTRICTED. An app reading via API still shows the document to everyone in the tenant using an earlier cache.

**Question:** What needs fixing?

**Hint:** Manage resource attribute versions, invalidation/TTL, authorize at the API, and check cache/export path validity.

### Scenario E — Group Removed Yet Access Persists

A Mover employee had their Support group removed in the IdP. Support documents retain ownerDepartment Support, yet the API still permits access because the user holds a direct grant.

**Question:** What limitation of SCIM and ABAC does this show?

**Hint:** Removing a group does not mean all entitlements are gone. Target effective-access policy and reconciliation are needed; ABAC must evaluate both current subject and resource.

### Scenario F — Service Principal Lacks HRIS Identity

A workload needs to read a production bucket. Policy requires the subject to have `employeeStatus=ACTIVE`, so the job fails despite having a valid owner.

**Question:** Should a fake employee record be created for the service account?

**Hint:** No. Use subject type WORKLOAD, owner team, workload state, issuer/audience, and resource attributes under a service identity model.

### Scenario G — Legal Hold Appears Mid-Deletion

An API evaluates `legalHold=false` and permits deletion. Moments later the data governance system turns on legal hold, yet the API still deletes the resource.

**Question:** What is the bug and where must protection sit?

**Hint:** TOCTOU. Check hold conditions near commit time and use transactions/versions/conditional updates where feasible, coordinated with legal hold workflows.

## 24. Checklist for Designing Resource Attributes in ABAC

1. Have **subject attributes, resource attributes, action, and environment** been distinguished?
2. Does every resource have a clearly defined **ID and tenant/scope** from a trusted source?
3. Do permission-affecting attributes have **schemas, data types, and valid values**?
4. Has **source-of-truth per attribute** been established rather than trusting all metadata by default?
5. Who may change `classification`, `ownerTeam`, `tenantId`, `retentionClass`?
6. Does the API block **mass assignment** and property-level privilege escalation?
7. Are tenant/owner/resource states read from **server-side sources**, never trusting client-asserted bodies/headers?
8. Are roles and permissions constrained by **tenant/project/resource scope**?
9. Do classification ordering and clearance policies have clear definitions without arbitrary string comparisons?
10. When labels are missing, is there an **UNKNOWN** state instead of defaulting to PUBLIC?
11. Are there approval, audit, and invalidation mechanisms upon resource reclassification?
12. Do attributes inherited from folders/projects have clear precedence rules?
13. When a resource moves, are impacts on owner, tenant, classification, and access evaluated?
14. Are **state machines** checked so actions incompatible with state are blocked?
15. Is **TOCTOU** prevented via transactions/versions/conditional writes for important operations?
16. Does the PEP execute at the **API/resource**, not only in the UI?
17. Can PDP/PIP trace the source and timestamp of used resource attributes?
18. When the PIP fails or metadata is insufficient, does policy avoid failing open on sensitive actions?
19. Are ALLOW caches bound to resource, tenant, attribute/policy version, or equivalent invalidation?
20. Does search/list filter before returning data and avoid leaking out-of-scope counts?
21. Can **Joiner** access only resources matching role, tenant, classification, and effective date?
22. Does **Mover** remove access to old-department resources, including via sessions/direct grants?
23. Is **Leaver** blocked from access while resources are handed over/retained per retention?
24. Are departed owners transferred via an authoritative ownership-transfer workflow?
25. Does **IdP/SSO** supply only verified subject claims without being mistaken for resource authority?
26. Is it understood that **SCIM Users/Groups** do not automatically govern all resource attributes and tokens/sessions?
27. Do service accounts have separate owners/workloads rather than being deleted just because the creator left?
28. Are IDOR/BOLA, cross-tenant, metadata tampering, stale classification, and TOCTOU tested?
29. Do audits record decision ID, resource version, policy version, and reason **without leaking secrets**?
30. Does reconciliation compare resource metadata, actual permissions, and lifecycle state and log **coverage gaps**?
31. Do resources lacking labels/owners have remediation owners, deadlines, and readback?
32. Do success criteria include **unauthorized access being DENIED**, not only valid rights being ALLOWED?

## Conclusion

**Resource attributes** are facts describing resources used in **ABAC** to decide who may perform which action on a specific object. Attributes such as **tenant, owner, classification, project, state, data region, and retention** constrain permissions more accurately than a generic role. Yet resource attributes deliver security value only when governed with **right source, right edit permissions, right scope, right timing**, and enforced at true execution points.

In **Identity Lifecycle**, ABAC must combine **post-Joiner–Mover–Leaver subject state and entitlements** with **valid resource context**. **IdP/SSO** authenticates and conveys subject claims; **SCIM/connectors** synchronize Users/Groups; **RBAC/ABAC** express role- and attribute-based policies; and **audit/reconciliation** verify target outcomes. When applications block label spoofing, verify tenant/owner in the backend, handle caching and TOCTOU, and hand over resources properly during Leaver, organizations reduce **residual access** without losing valid business data and assets.
