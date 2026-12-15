# Right Resource in IAM: Controlling Access Scope Down to the Exact Object

In Identity and Access Management (**IAM**), the question **"Right resource?"** requires the system to ensure a subject accesses only **the specific data, services, systems, or objects** within their permitted scope. An employee with `invoice:read` permission can still cause a security breach by reading another customer's, another department's, or another tenant's invoice. Having the right action permission is necessary; **the target resource and its scope** must also be valid.

This goal ties directly to **Identity Lifecycle Management** under the **Joiner–Mover–Leaver (JML)** model. When a user joins, changes roles, or leaves the organization, resource scopes must be granted, adjusted, and revoked accordingly. IdP, SSO, SCIM, and RBAC/ABAC can participate in that flow, but the application must enforce checks on the actual target object at request time.

## 1. What Should You Know After This Lesson?

- Distinguish **right person**, **right access**, **right resource**, and **right time** within an access decision.
- Identify a resource by its identifier, object type, owner, tenant, classification level, and relationship to the subject.
- Understand why holding a valid role or token **does not imply** access to all objects of that type.
- Design **object-level authorization**, tenant isolation, project groups, data regions, and classification enforcement.
- Combine **RBAC**, **ABAC**, and ownership/membership relationships when writing resource policies.
- Recognize IDOR/BOLA flaws, data leaks via list APIs, caches, download URLs, or background tasks.
- Apply resource controls across JML, temporary access, service accounts, and audit workflows.

## 2. How Does "Right Resource" Differ from "Right Access"?

Suppose Lan is a customer support representative for **tenant A**. Lan has authenticated via SSO and holds the `ticket:read` permission. The system contains two tickets:

- `TICKET-A-107`: belongs to tenant A, assigned to Lan.
- `TICKET-B-402`: belongs to tenant B, assigned to another agent.

For a request to read `TICKET-A-107`, the subject, action permission, and resource scope are all valid. For `TICKET-B-402`, **the `ticket:read` permission still exists**, yet the target resource falls outside the permitted scope; the system must deny the request.

| IAM Goal | Question to Answer | Example |
| --- | --- | --- |
| **Right person** | Does the verified, active identity belong to the right subject? | Session belongs to Lan's account. |
| **Right access** | Is the subject allowed to perform this type of action? | Lan is allowed to read tickets. |
| **Right resource** | **Which** ticket, belonging to which tenant/project/owner, is permitted? | Lan sees only assigned tickets in tenant A. |
| **Right time** | Are the relationship and permission still valid when the request occurs? | Ticket assignment has not been revoked or expired. |

A complete authorization decision can be expressed as:

```text
Decision = Policy(
    Subject,   // Who is requesting?
    Action,    // What do they want to do?
    Resource,  // What is the specific object?
    Context    // Under what conditions at this time?
)
```

**Do not conflate two questions:** "Do they have `document:read` permission?" and "May they read **this document #D-300**?" The first checks only action capability; the second checks scope, owner, relationship, and actual resource state.

## 3. What Is a Resource in IAM?

A **Resource** is any object a subject can access or act upon. IAM typically governs resources at multiple levels:

| Resource Level | Examples | Boundary to Check |
| --- | --- | --- |
| **Organization / tenant** | Company A, Customer B on a SaaS platform | Does the subject's tenant match the data's tenant? |
| **Cloud account / subscription** | Production account of a business unit | Is the role scoped to that account or the whole org? |
| **Project / workspace** | Project Alpha, repository X | Is the subject a member of that specific project? |
| **Service / API** | Billing service, admin portal | Does the token match the API's audience and policy? |
| **Business record** | Invoice #42, contract #75, ticket #107 | Does the subject have access to that **specific record**? |
| **File / storage object** | Profile document, bucket, or object | Does the subject have rights to that file and sharing level? |
| **Data row, column, or field** | Employee salary, national ID field | Does policy restrict sensitive fields or rows? |
| **Secrets and compute resources** | Secret, key, database, queue, VM | Does the workload require and hold scope for it? |

A resource is not merely a URL path or an ID sent by a browser. A resource identifier must be **resolved to a trusted record**, from which attributes and relationships are retrieved for the access decision.

### 3.1. Resource Attributes That Must Be Governed

An illustrative resource model:

```yaml
resourceId: DOC-300
resourceType: CONTRACT
tenantId: TENANT-A
projectId: PROJECT-ALPHA
ownerSubjectId: P-1042
classification: CONFIDENTIAL
status: ACTIVE
sharingMode: RESTRICTED
version: 17
```

Key considerations:

- `resourceId` must uniquely identify the object within the designed namespace; some systems require `(tenantId + resourceId)` for uniqueness.
- `tenantId`, `ownerSubjectId`, and `classification` must come from a trusted resource store, not blindly from client-supplied values.
- `projectId`, `ownerSubjectId`, and classification **can change** when a resource is transferred; do not treat them as immutable.
- `status` and `version` support validity checks at operation time, especially under concurrent updates.
- When a resource is copied, moved, or merged, **permission inheritance or non-inheritance rules** must be explicitly defined.

This YAML sample is a data-model illustration, not a mandatory SCIM schema or specific IAM product format.

## 4. Modeling Resource Scope

A valid permission typically combines **action + scope**. For example:

```text
subject:       P-1042
action:        invoice:read
scope:
  tenantId:    TENANT-A
  projectIds:  [PROJECT-ALPHA, PROJECT-BETA]
  relation:    MEMBER
  maxClass:    INTERNAL
validUntil:    2026-12-31T23:59:59Z
```

This is conceptual: the `invoice:read` permission does not inherently know the project list. The decision engine must enforce the scope policy.

### 4.1. Common Scope Dimensions

1. **By tenant:** only data belonging to a specific customer or organization.
2. **By project/namespace:** only resources within a project or deployment namespace.
3. **By owner:** the creator or owner can operate within defined bounds.
4. **By relationship:** assignee, reviewer, project team member, or owner's manager.
5. **By classification:** restricting `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` resources per policy.
6. **By environment:** dev workloads use only dev/test resources; production access is granted separately.
7. **By data field:** reading basic profile data without seeing sensitive identifiers.
8. **By time window:** shared access or exception grants with an expiration boundary.

In large systems, scopes are usually **combined**. A policy may simultaneously require: same tenant, same project, assigned handler, and sufficient clearance for the classification level.

### 4.2. Resource Hierarchies and Inheritance Scope

Resources often form parent–child relationships:

```mermaid
flowchart TD
    ORG[Organization] --> T1[Tenant A]
    ORG --> T2[Tenant B]
    T1 --> P1[Project Alpha]
    T1 --> P2[Project Beta]
    T2 --> P3[Project Gamma]
    P1 --> D1[Document D-300]
    P1 --> D2[Document D-301]
    P2 --> D3[Document D-400]
    P3 --> D4[Document D-900]
```

Some platforms allow permissions to **inherit** from organization to project or from project to child resources. However, inheritance is a **specific property of a policy system**, not a universal assumption. Verify:

- At what level is the role attached?
- Do permissions automatically cascade to all child resources?
- Are there **deny** mechanisms or exceptions at child levels?
- When moving a resource to another project, do permissions from the old parent persist?
- Are group deletions, role removals, or owner changes reflected immediately on child resources?

Example: someone who is `PROJECT_VIEWER` on Project Alpha may not automatically be permitted to read every `CONFIDENTIAL` document in that project if policy also enforces classification checks. Verify both **inherited scope and object-specific constraints**.

## 5. Architecture for Checking "Right Resource"

Typically, the application knows best which resource is being requested and who owns it. An IdP can issue a valid token, yet the IdP may not know that an invoice was transferred to a different tenant one second earlier.

```mermaid
sequenceDiagram
    participant U as User / Workload
    participant I as IdP
    participant API as API / PEP
    participant DB as Resource Store
    participant P as Policy Decision
    participant L as Audit
    U->>I: Authenticate
    I-->>U: Access token
    U->>API: Action + resource ID + token
    API->>API: Validate token, issuer, audience
    API->>DB: Load real resource and attributes
    DB-->>API: Tenant, owner, project, classification
    API->>P: Subject, action, resource, context
    P-->>API: ALLOW / DENY
    API->>L: Log decision and resource ID
    alt ALLOW
        API->>DB: Execute within verified scope
        API-->>U: Authorized result
    else DENY
        API-->>U: Deny per policy
    end
```

Core components:

- **PEP – Policy Enforcement Point:** intercepts requests, typically the API/backend or a proxy with sufficient context to enforce policy.
- **PDP – Policy Decision Point:** evaluates rules to return allow/deny.
- **PIP – Policy Information Point:** supplies subject and resource attributes, such as a directory, database, or internal service.
- **Audit:** records subject, action, resource, decision reason, and outcome.

PEP and PDP can reside inside the same service. What matters is that request paths **cannot bypass authorization checks**, including internal endpoints, background jobs, mobile apps, or partner APIs.

## 6. RBAC, ABAC, and Resource Relationships

### 6.1. RBAC – Defining Action Capabilities

**Role-Based Access Control (RBAC)** groups permissions into roles and assigns roles to subjects. For example:

| Role | Permissions | Meaning |
| --- | --- | --- |
| `DOC_READER` | `document:read` | Capable of reading documents within permitted scope. |
| `DOC_EDITOR` | `document:read`, `document:write` | Capable of editing valid documents. |
| `PROJECT_ADMIN` | `project:manage` | Administers projects within corresponding scope. |

**Common mistake:** assuming `DOC_READER` means reading **every document**. The role is only one input to the check; resource ID, tenant, relationship, and classification must also be evaluated.

### 6.2. ABAC – Evaluating Resource Attributes

**Attribute-Based Access Control (ABAC)** adds specific conditions:

```text
ALLOW read document WHEN
    subject.status == ACTIVE
    AND subject.hasRole("DOC_READER")
    AND subject.tenantId == document.tenantId
    AND document.projectId IN subject.assignedProjects
    AND document.classification <= subject.clearanceLevel
    AND document.status == ACTIVE
OTHERWISE DENY
```

Evaluating `classification <= clearanceLevel` requires an explicitly defined classification hierarchy; never compare text labels alphabetically.

### 6.3. Relationships – How Is This Person Connected to the Resource?

Sometimes access depends not on department, but on an object relationship: *ticket assignee*, *project manager*, *document owner*, *file share recipient*.

Example:

```text
canReadTicket(subject, ticket) =
    subject.active
    AND subject.tenantId == ticket.tenantId
    AND subject.hasPermission("ticket:read")
    AND (
        ticket.assigneeId == subject.id
        OR subject.id IN ticket.supportTeamMembers
    )
```

This expresses a relationship-based check, commonly called **ReBAC** (*Relationship-Based Access Control*). Systems may implement it via internal rules or a dedicated policy engine.

**Sound design** often layers all three: RBAC for action types, ABAC for resource attributes, and relationships for concrete object associations.

## 7. Technical Example: Blocking Wrong-Resource Access on the Backend

Consider an API:

```http
GET /api/documents/DOC-300
Authorization: Bearer <access_token>
```

It is insecure if the controller merely checks "valid token + `DOC_READER` role → return document." A user could replace `DOC-300` with someone else's document ID.

An illustrative **Java pseudocode** handler:

```java
DocumentDto readDocument(
        AccessToken token,
        String requestedDocumentId
) {
    VerifiedPrincipal principal = tokenVerifier.verify(
        token
    ); // issuer, signature, audience, expiry, etc.

    Document doc = repository.findById(requestedDocumentId)
        .orElseThrow(NotFoundException::new);

    AuthorizationContext context =
        contextService.buildTrustedContext(principal, doc);

    authorizationService.requireAllowed(
        context.subject(),
        Action.DOCUMENT_READ,
        doc,
        context
    );

    audit.record(
        principal.subjectId(),
        "DOCUMENT_READ",
        doc.getId(),
        "ALLOWED"
    );

    return mapper.toAuthorizedView(doc, context);
}
```

This illustrates check organization, **not a complete Java class** or framework-specific API. Production code must handle errors, concurrency consistency, logging for denied requests, and policies on concealing resource existence.

Essential requirements:

1. **Resolve IDs from trusted sources:** load the real resource from the database by controlled ID; never trust `tenantId` or `ownerId` from a request body as authoritative resource truth.
2. **Verify both subject and object:** validate the token properly, then verify the subject has scope over the specific `doc`.
3. **Return data only after ALLOW:** avoid running mappers or building sensitive responses prior to authorization checks.
4. **Control alternate access paths:** file downloads, version history, ZIP exports, share URLs, previews, and search must enforce the same boundaries.
5. **Do not rely on UI controls:** hiding a download button does not stop direct HTTP calls.
6. **Protect authorization attributes:** classification, tenant, and owner must not be arbitrarily editable by clients to widen scope.

### 7.1. Scoping Queries Directly in the Database

Beyond post-load checks, applications can **constrain queries** by tenant/project to reduce out-of-scope data exposure.

Illustrative SQL:

```sql
SELECT id, title, project_id, classification
FROM documents
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'ACTIVE';
```

`trusted_tenant_id` must derive from verified authentication context and server policy, not unverified client `tenantId` parameters. A SQL tenant filter is a valuable defense layer, though **insufficient alone** if documents also carry project, owner, classification, or sharing rules.

In databases supporting **Row-Level Security (RLS)**, policies can also be enforced inside the database. Ensure security context is properly set per session/connection, especially with connection pooling; do not treat RLS as a full replacement for API business checks.

## 8. Typical Security Vulnerabilities

### 8.1. IDOR and BOLA

- **IDOR (Insecure Direct Object Reference):** referencing objects directly (e.g., an ID in the URL) without proper authorization checks.
- **BOLA (Broken Object Level Authorization):** an API permits accessing or modifying a specific object outside the caller's authorized scope.

Both commonly appear when changing:

```http
GET /api/orders/1001
```

to:

```http
GET /api/orders/1002
```

and the server returns the second order simply because the caller is authenticated.

**Random, UUID, or unguessable IDs are not an authorization mechanism.** Users can still obtain IDs via logs, links, notifications, accidental shares, or other data sources.

### 8.2. Missing Tenant Isolation

In multi-tenant architectures, tenant A requests must never read or alter tenant B data even when users hold identically named roles. Key areas to verify:

- Tenant predicates on both reads and writes.
- Cache keys incorporating tenant/scope appropriately.
- Batch APIs and search features applying tenant filters.
- Consistent validation of parent–child chains (invoice → customer → tenant).
- Never trusting a client-asserted tenant ID without verifying subject-to-tenant membership.

### 8.3. Data Leakage via List, Search, and Export Endpoints

A `GET /documents/{id}` endpoint may enforce checks, while `GET /documents` or `POST /documents/export` returns all records. Apply consistent policies across:

| Access Path | Commonly Missed Detail |
| --- | --- |
| Paginated lists | Filtering permissions after pagination causes missing items or metadata leaks. |
| Search and autocomplete | Search indexes or suggestions exposing out-of-scope resources. |
| CSV/PDF exports | Export jobs running under privileged accounts bypassing caller scope. |
| Statistics / aggregations | Counts or charts revealing existence of restricted records. |
| Download / preview | Direct file URLs skipping re-checks or staying valid too long. |
| Webhooks / notifications | Payloads delivered to recipients who no longer hold resource access. |

When using pre-signed URLs for object downloads, constrain the **specific resource, action, expiration, and conditions**. Issued URLs may continue working until expiration even if underlying permissions change; design must accept or mitigate this risk according to data sensitivity.

### 8.4. Caching and Changing Permissions

Example: a document is shared with Lan at 09:00; access is revoked at 10:00, yet the API continues serving data from an "allowed" cache until 17:00.

To prevent ineffective revocations:

- Set appropriate TTLs for authorization decisions and cached objects.
- Key caches by subject, tenant, resource, and policy/relationship version where needed.
- Invalidate caches on owner changes, unsharing, group changes, or entitlement revocations.
- For sensitive data, consider re-verifying permissions at access time instead of relying on long-lived ALLOW cache entries.

### 8.5. Concurrent Changes – TOCTOU

A process checking "can Lan approve this invoice?" and waiting several seconds before executing can fail if the invoice changes tenant, status, or approver in the meantime.

Mitigations include database transactions, appropriate locking, or **optimistic concurrency** via version numbers. Authorization decisions must rely on resource state that is **sufficiently fresh and consistent with the mutation**. Distributed systems must re-evaluate checks for asynchronous operations.

## 9. Changing Resources in Joiner–Mover–Leaver

Resource scope depends on both the subject's relationship and the **resource's own state**. Lifecycle management is needed on both sides.

### 9.1. Joiner – Scoping Initial Access to Job Need

Newcomers need access to the right environments and projects. Reference flow:

1. HRIS or authoritative source confirms worker and role.
2. Manager or resource owner identifies required projects, datasets, and resources.
3. IAM assigns roles and scopes per policy, avoiding `ALL_PROJECTS` when only one project is needed.
4. IdP and target systems sync groups/entitlements via SCIM or supported APIs.
5. Applications enforce both roles and object-specific permissions.
6. Retain approval evidence and readback of effective permissions.

For instance, a new support agent in the Southern region accesses only that team's tickets, not automatically tickets from every branch.

### 9.2. Mover – Adjusting Resource Scope on Role Change

When changing departments, projects, or tenants, updates must reflect the **permitted resource set**:

- Revoke access to old projects when no longer needed for work.
- Grant new project access with corresponding owner/approval.
- Review direct grants, nested groups, file shares, and local entitlements.
- Check **caches**, API keys, sessions, IdP groups, and target apps if changes are not instantaneous.
- Set automatic expiration on handover exceptions.

**Scenario:** Huy transfers from project A to project B. IAM removes `PROJECT_A_EDITOR`, yet a folder shared directly with Huy's account still grants read access to project A data. Reviewing roles alone is insufficient; reconcile every grant path to resources.

### 9.3. Leaver – Cutting Access Across All Resources

When an employee leaves or a contract ends, IAM must disable the identity per policy and revoke remaining access in target systems. Pay attention to:

- Direct ACLs and shares on files, buckets, repositories, and dashboards.
- Owner or approver permissions on projects/resources.
- Memberships in IdP groups and local SaaS groups.
- Service tokens or Personal Access Tokens tied to the individual.
- Active sessions, download links, export jobs, and queued background jobs.
- Resources lacking ownership transfer upon departure.

**SCIM** supports account provisioning/deactivation in compatible systems; it **does not automatically ensure** all ACLs, share links, or standalone tokens are revoked. Separate mechanisms are needed to verify post-conditions in target applications.

## 10. Resource Lifecycle Also Affects Permissions

IAM does not react only when **users** change roles. Resources also change:

| Resource Event | Risk | Control |
| --- | --- | --- |
| Document changes owner | Legacy owner-based access remains. | Recompute relationships/ACLs, record handover. |
| Project moves org unit | Old groups retain inherited access. | Review inheritance before and after migration. |
| File classification increases | Lower-clearance users still read it. | Enforce new policy, handle caches/issued links. |
| Resource is copied | Copy inadvertently inherits public sharing. | Explicitly define default permissions on copies. |
| Data store decommissioned | Service accounts and secrets persist. | Remove permissions, delete keys per policy and confirm. |
| Resource changes tenant | Data leaks across old or new tenant. | Validate business legitimacy, migrate safely, transfer ownership. |

For example, a contract is upgraded from `INTERNAL` to `CONFIDENTIAL`. The system must re-evaluate existing read permissions rather than relying on an allow-list created when the document was less sensitive.

### Governing the Resource Inventory

To enforce "right resource," an organization must know **what resources exist** and who is accountable. An inventory should track:

- Resource ID and resource type.
- Tenant, environment, owner, associated project/group.
- Sensitivity/classification and active status.
- Source of relationship/attribute data.
- Grant mechanisms: roles, ACLs, policies, share links, tokens.
- Revocation mechanisms, lifecycle events, sync latency, and evidence collection.

Not every record needs to live in a single IAM tool, but **traceability and reconciliation** across source systems, IdP, and applications must exist.

## 11. Resource Permissions for Service Accounts and Workload Identities

Non-human identities often operate on resources at high frequency. Over-scoping allows a single leaked credential to cause widespread damage.

Example: workload `billing-exporter-prod` needs only to:

- Read invoice tables for the processed tenant/customer set.
- Write results to the designated **reporting bucket**.
- Publish events to the reporting pipeline queue.

This workload **does not need** permission to read all secrets, drop databases, or administer IAM.

| Question | How to Verify |
| --- | --- |
| Which workload is calling? | Workload identity is authenticated and bound to its deployment environment. |
| Which resources are used? | Specific bucket, queue, database/schema, or object identifiers. |
| Is scope overly broad? | Compare actual permissions against APIs and data the job genuinely requires. |
| Who is accountable? | Application owner, operations team, and handover workflow. |
| How long does access last? | Prefer short-lived credentials or federation where supported. |
| When the workload is retired? | Revoke permissions, credentials, and memberships; verify no access path remains. |

Sharing one high-privilege credential across development, staging, and production is an anti-pattern. It breaks resource boundaries between environments and hinders access attribution.

## 12. End-to-End Example: Document Access in a Multi-Tenant Platform

Suppose a company provides a contract management app to multiple customers:

- **Tenant A** has Project Alpha and Project Beta.
- **Tenant B** has Project Gamma.
- Lan works in tenant A and holds `CONTRACT_READER` in Project Alpha.
- Minh also belongs to tenant A but manages Project Beta.
- Trang belongs to tenant B.

Documents:

| Document | Tenant | Project | Classification | Status |
| --- | --- | --- | --- | --- |
| `DOC-A1` | A | Alpha | INTERNAL | ACTIVE |
| `DOC-A2` | A | Beta | INTERNAL | ACTIVE |
| `DOC-B1` | B | Gamma | INTERNAL | ACTIVE |
| `DOC-A3` | A | Alpha | CONFIDENTIAL | ACTIVE |
| `DOC-A4` | A | Alpha | INTERNAL | ARCHIVED |

Assume Lan has clearance up to `INTERNAL`, and policy permits reading only `ACTIVE` documents in assigned projects.

| Lan's Request | Outcome | Reason |
| --- | --- | --- |
| Read `DOC-A1` | **ALLOW** | Matches tenant, project, classification, status, and permission. |
| Read `DOC-A2` | **DENY** | Same tenant, but different unassigned project. |
| Read `DOC-B1` | **DENY** | Different tenant. |
| Read `DOC-A3` | **DENY** | Classification exceeds granted clearance. |
| Read `DOC-A4` | **DENY** | Policy prohibits reading archived documents. |
| Edit `DOC-A1` | **DENY** | Current role grants read access only. |

Most **DENY** outcomes do not stem from login failures. Lan is a valid subject; the block comes from **the target resource, object conditions, or action type**.

### 12.1. When Lan Transfers to Project Beta

HRIS/project assignment source emits a Mover update. IAM must recompute scope:

- Remove Project Alpha membership if duties ended.
- Grant Project Beta read access upon approval.
- Verify Lan can no longer access `DOC-A1` via leftover direct-share ACLs.
- Verify `DOC-A2` is accessible if other conditions hold.

This is a change in **permitted resource set**, even though the `contract:read` permission and SSO identity did not change.

### 12.2. When Project Beta Is Handed Over

If Project Beta transfers to another unit's management, the organization must determine whether inherited permissions, direct shares, and download links remain valid. Moving a project must never silently grant read access across tenants merely because project or owner names match.

## 13. Designing Tests for "Right Resource"

Access testing requires more than "user with role succeeds." A minimal matrix should cover these axes:

| Test Variable | Valid Case | Case That Must Deny |
| --- | --- | --- |
| Subject | Person with approved relationship | User in another tenant or disabled account |
| Action | Read with `reader` | Edit/delete with `reader` |
| Resource ID | In-scope ID | Out-of-scope object ID |
| Tenant | Matching valid tenant | Different tenant |
| Project | Assigned project | Another project in the same tenant |
| Classification | Within clearance | Exceeds classification level |
| Status | ACTIVE | ARCHIVED/RESTRICTED per policy |
| Relationship | Valid assignee/owner | Unassigned / removed |
| Time | Active grant | Expired or revoked grant |

Beyond detail views, test **list, search, export, download, update, delete, bulk actions**, and webhooks/jobs. For each entry point, verify returned payloads, metadata, counts, and side effects.

### 13.1. Commonly Missed Test Scenarios

**Scenario 1 – Querying by foreign ID.** Sign in as a tenant A account and call the API with a valid tenant B resource ID. The response must deny per policy without leaking sensitive information.

**Scenario 2 – Classification change.** Users who previously read a document before its classification was raised must lose access if their clearance is insufficient; verify caches, previews, and download links.

**Scenario 3 – Revocation while a job is queued.** A large export job is queued; while waiting, the caller's permissions are revoked. Explicitly define policy at **enqueue** and **execution** times, and bound output scope and expiration.

**Scenario 4 – Copied data.** A document from a confidential project is copied to a shared folder; the system must enforce appropriate classification/sharing policies rather than silently widening access.

**Scenario 5 – Client-asserted tenant.** A client sends `tenantId=B` while presenting a tenant A token; the backend must reject it or verify an authorized cross-tenant relationship rather than trusting the parameter.

### 13.2. Periodic and Regression Testing

- Test permission boundaries using **pairs of accounts/resources with distinct scopes**.
- Maintain deterministic fixtures for owner, assignee, project, tenant, and classification relationships.
- Re-run tests whenever policies, token claim mappings, database queries, or data models change.
- Test revocation flows after Mover and Leaver, including before old tokens expire.
- Ensure logs capture enough detail to explain **why** a decision was ALLOW or DENY without recording unnecessary sensitive data.

## 14. Auditing, Reconciliation, and Metrics

"Right resource" cannot be verified from login counts alone. Systems need evidence of **subject–resource relationships** and per-action decisions.

Illustrative audit record:

```json
{
  "eventId": "authz-20392",
  "subjectId": "P-1042",
  "action": "document:read",
  "resourceType": "CONTRACT",
  "resourceId": "DOC-A2",
  "resourceTenantId": "TENANT-A",
  "resourceProjectId": "PROJECT-BETA",
  "decision": "DENY",
  "policyReason": "PROJECT_OUT_OF_SCOPE",
  "requestId": "req-8b72",
  "occurredAt": "2026-11-23T05:10:00Z"
}
```

This is an example format only. Never log full tokens, document contents, or secrets. In multi-tenant setups, access to view logs must also be policy-restricted.

### 14.1. Recommended Metrics

| Metric | Measurement and Meaning |
| --- | --- |
| **Resources with valid owner rate** | Resources with an identifiable active owner / total in-scope resources; detects orphaned resources. |
| **Explicitly scoped grant rate** | Entitlements specifying tenant/project/resource / total reviewed entitlements; detects overly broad grants. |
| **Post-Mover residual resource access** | ACLs, shares, or entitlements remaining active on old resources after role change; measures privilege creep. |
| **Share/ACL revocation latency** | Time from revocation request to target application confirmation of removal. |
| **Tenant boundary violations in testing** | Cross-tenant access paths still returning data or causing out-of-scope mutations. |
| **Sensitive resource review rate** | Sensitive resources/share groups attested by owners within period / total requiring review. |
| **Anomalous DENY rate** | Out-of-scope request patterns potentially indicating misconfigurations, scripts, or ID enumeration requiring investigation. |

Definitions of denominator, measurement point, and data source must stay consistent. A sent SCIM revocation call does not count as "resource revocation complete" if target application ACLs remain active.

### 14.2. Review Questions

1. Can each resource be traced to its **owner, tenant, classification, and policy**?
2. Can you enumerate all subjects with access to a resource, including via groups and direct shares?
3. When owner/project/classification changes, are prior permissions recomputed and revoked?
4. Is there an inventory of resources/applications that do **not** sync permissions via SCIM or the IdP?
5. Is there readback evidence from APIs or target systems after revocation?
6. Are there negative-path tests for APIs, exports, background jobs, and file downloads?

## 15. Anti-Patterns and Remediations

| Flawed Design | Consequence | Mitigation |
| --- | --- | --- |
| Checking only `isAuthenticated()` | Any signed-in account can view resources. | Evaluate policy by subject, action, and resource. |
| Checking only role `DOC_READER` | Role holders read other projects'/tenants' data. | Combine roles with scope and resource attributes. |
| Reading tenant/owner from request body | Clients can self-assign broader scopes. | Load resource attributes and relationships server-side. |
| Assuming unguessable UUIDs suffice | Data leaks whenever IDs surface elsewhere. | Always authorize against the requested object ID. |
| Filtering permissions only in UI | Direct API calls bypass restrictions. | Place the PEP on the backend or trusted enforcement layer. |
| Filtering lists properly but not exports | Export files contain unauthorized records. | Apply identical scopes to batch/export/async paths. |
| Long-lived ALLOW caches | Revoked access remains active. | Use short TTLs, invalidation, policy versioning, re-checks. |
| Not reviewing after project transfer | Old ACLs and shares create residual access. | Sync Mover events and scan every grant path. |
| Org-wide scope on service accounts | Leaked credentials yield wide impact. | Least privilege by workload, environment, and resource. |

## 16. Questions and Applied Exercises

**Exercise 1.** An holds `CUSTOMER_SUPPORT` in tenant A and `ticket:read`. The API accepts any `ticketId` and returns data if the role is valid. What is the primary flaw, and where should it be fixed?

**Hint:** Missing object-level authorization, risking BOLA/IDOR. The backend must load the real ticket and verify tenant, assignee/handling group, and status before returning data.

**Exercise 2.** Employee Ha transfers from Project Alpha to Project Beta. Document-reading role stays the same; Alpha group membership is removed, yet Ha can still read an Alpha file via a direct share link. What must be reviewed?

**Hint:** Direct ACLs/shares, active download links, caches, and permissions inside the target application. Mover workflows must reconcile permitted resources, not only IdP groups.

**Exercise 3.** Search enforces tenant isolation on the results screen, yet autocomplete displays contract names from another tenant. Does this violate "right resource"?

**Hint:** Yes. Metadata and document titles can themselves be restricted data. Scope filtering must run before or at query time for search as well as autocomplete, counts, and exports.

**Exercise 4.** A reporting job only reads production tables yet holds database-wide admin rights. Does the fact that the job has never invoked admin operations justify keeping those rights?

**Hint:** No. Reduce the workload's permissions to only the resources and actions needed; isolate credentials and environments, assign an owner, plan revocation, and verify after changing.

**Exercise 5.** A contract is transferred from tenant A to tenant B. A tenant A user still holds a cached ALLOW permission and an unexpired download link. How should controls be redesigned?

**Hint:** Treat tenant transfer as a security event requiring permission recomputation, cache invalidation, and handling of issued links per policy; verify tenant checks against trusted records right before the operation.

## 17. Conclusion

**Right resource** means every access request targets a **specific object within an authorized scope**, accounting for tenant, project, owner, relationship, classification, and status. Right identity and right action permission are insufficient unless the application verifies the exact object the user intends to view or modify.

In lifecycle-driven IAM (JML), **Joiner** establishes resource scope based on job duties; **Mover** transitions scope and removes legacy bindings; **Leaver** severs remaining access paths. IdP/SSO support authentication, SCIM supports account and group sync, and RBAC/ABAC/relationships express policy. Controls are complete only when **the backend enforces decisions on real resources**, manages permission and resource changes, and audits outcomes.

When evaluating a design, ask: **Who is accessing, what do they want to do, on which exact resource, via what relationship and scope, in what state, and what evidence proves the access decision is valid?**
