# What Is a Resource in Authorization?

## 1. Which Object Is the Resource Being Protected?

In **authorization**, a **resource** is the object or scope that a system must protect when a **subject** requests to perform an **action** in a given **context**.

For example, when user An sends the request `GET /reports/R42`, the system needs to answer: **Is An allowed to read report `R42` at this moment?** Here, An is the subject; `report:read` is the action; report `R42` is the resource; and the active tenant, role, report status, and session assurance level can be facts in the context or attributes used to make the decision.

Basic model:

```text
Authorization request = (subject, action, resource, context)

ALLOW / DENY = evaluate(policy, subject, action, resource, context)
```

A resource **is not necessarily a file or a database record**. It can be an order, project, folder, report, system configuration, workspace, administrative feature, or data scope. The core requirement is identifying **which object needs protection and which permission applies to that object**.

In the **Resource (supplement 2)** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, understanding resources helps learners design authorization around subject–action–resource–context; combine RBAC, ABAC, object-level permissions, and tenants; enforce checks on the server; manage policies; audit decisions; and test for access control vulnerabilities.

### Learning Objectives

After this lesson, learners can:

1. Identify the **actual resource** in an API request, distinguishing the resource from the API path, action, and subject.
2. Distinguish **resource types**, **specific instances**, **resource collections**, and **data fields inside a resource**.
3. Explain how resource attributes and relationships such as `tenantId`, `ownerId`, status, and sensitivity level affect authorization decisions.
4. Design server-side per-object permission checks and prevent **BOLA/IDOR** or cross-tenant access.
5. Propose test cases to verify that resources are protected consistently across APIs, list queries, file downloads, and bulk operations.

## 2. Distinguishing a Resource from Related Concepts

Consider the request: `PATCH /api/tenants/T1/projects/P9/tasks/K5` by user `u17`.

| Concept | Meaning in the request | Example |
| --- | --- | --- |
| **Subject** | Who wants to perform the operation? | `user:u17`, member of tenant `T1` |
| **Action** | What is the specific operation? | `task:update` |
| **Resource type** | Type of object to protect | `task` |
| **Resource instance** | Specific target object | `task:K5` belonging to `project:P9` |
| **Resource scope** | Scope in which the object exists and permissions apply | Tenant `T1`, project `P9` |
| **Resource attributes** | Data describing the object for permission evaluation | `status=open`, `assigneeId=u17`, `classification=internal` |
| **Context** | Conditions of the access attempt | Valid login session, current tenant, MFA, timestamp |
| **Policy** | Decision rule | Only the assignee may update an open task in the correct tenant |

**An endpoint is not synonymous with a resource.** The path `/tasks/K5` is how the client locates the object in the API; the system must look up the real task and determine its tenant, project, owner, and status from a trusted source. The same task may be accessed through multiple endpoints (`GET`, `PATCH`, export, download), yet permission requirements must stay consistent. Conversely, an endpoint like `/tasks/search` may return **multiple resources** and must filter each object according to policy.

**A resource is not an action:** `report` is a resource type; `report:read` and `report:export` are two actions. Being allowed to read a report does not automatically allow exporting it. Similarly, `ownerId` is an attribute/relationship that can be used in a policy, **not proof that the owner is automatically permitted to perform every operation**.

**A resource is not an entitlement:** assigning the `editor` role, the `document:write` permission, or a collaborator relationship to a user is a granted-entitlement fact. Authorization must still check whether that entitlement applies to the **specific resource** and current context.

## 3. Granularity Levels and Forms of Resources

Determining the right resource *granularity* determines whether policies can be designed safely.

| Level | Illustrative resource | Question to resolve |
| --- | --- | --- |
| **Resource type** | `invoice`, `project`, `document` | Which actions are defined for this type? |
| **Instance** | Invoice `INV-481`, document `DOC-22` | Does the subject have permission on **this exact ID**? |
| **Collection** | Invoice list of tenant `T1` | **Which objects** is the user allowed to list? |
| **Parent/child resources** | Workspace → project → task | Are parent permissions inherited down to children, and under what rules? |
| **Field/attribute** | `employee.salary`, `customer.taxId` | Does a specific sensitive field need to be hidden or restricted for editing? |
| **File or data export** | Invoice PDF, CSV report export | Is download permission checked when issuing the link? |
| **Virtual/logical resource** | Tenant SSO configuration, project budget | Business object protected even when it does not map to a single DB row |

For example, a `document:read` policy at the **type** level only serves as a general condition. To return document `DOC-22`, the server may also need **instance**-level checks: which tenant the document belongs to, whether the user has a relationship to this document, and whether special conditions apply.

Similarly, returning a **collection** does not mean every record inside it is readable. When querying a list, the system must enforce access boundaries directly in the query or in a trusted filtering layer to avoid returning objects the user is not allowed to see.

### Parent/Child Resources and Inheritance Rules

```mermaid
flowchart TD
    T["Tenant T1"] --> W["Workspace W3"]
    W --> P["Project P9"]
    P --> K["Task K5"]
    P --> D["Document D8"]
    D --> F["Attachment F2"]
```

A common model is `tenant → workspace → project → document → attachment`. However, **a parent/child relationship does not automatically create inherited permissions**. The system must specify rules explicitly, for example:

- Workspace members may **view** projects in the workspace, but are not automatically allowed to **delete** projects.
- A project owner may manage tasks belonging to the project, but is not necessarily allowed to read documents classified as `restricted`.
- Attachments may inherit read permission from their parent document; if this rule is used, the server must verify the real file–document link from the database.
- Moving a document to another project may change permissions; permissions must be recomputed from the new parent without mistakenly keeping stale cache entries or download links from the old scope.

If an endpoint receives `projectId` and `taskId`, do not merely compare `projectId` in the URL against the user's role; verify that **the task actually belongs to that project** and that the entire parent chain used in the policy is real.

## 4. Modeling Resource Identity, Scope, and Attributes

A resource needs enough information for policies to evaluate. Depending on the business domain, the model typically includes:

| Attribute/relationship | Example | Role in authorization |
| --- | --- | --- |
| `id` | `R42` | Identifies a specific object; not inherently a secret or an access grant |
| `type` | `report` | Selects the applicable set of actions and policies |
| `tenantId` / `organizationId` | `T1` | Protects organizational boundaries and prevents cross-tenant access |
| `parentId` / `projectId` | `P9` | Verifies parent/child relationships and inheritance rules when defined |
| `ownerId` / `assigneeId` | `u17` | Supports policies based on owner, assignee, or relationship |
| `status` | `draft`, `locked`, `deleted` | Allows/blocks operations based on object lifecycle |
| `classification` | `public`, `internal`, `restricted` | Determines access conditions for sensitive data |
| `createdBy`, `createdAt` | `u17`, creation timestamp | Supports business rules, auditing, or time constraints if needed by policy |
| `sharing` / ACL | List of subjects with `read`, `write` | Object-level permission grant data |

These are only **candidate** attributes. Not every resource has `ownerId` or `tenantId`; for system-wide shared resources, the scope may be `global`, while still requiring a clear policy on who can access them. If multiple groups co-own a resource, a relationship model or ACL may fit better than a single `ownerId` column.

### Resource Identifiers Must Be Unambiguous

An identifier may be globally unique (such as a UUID) or unique only within a tenant (`invoiceNo=2026-001` in `T1`). The design must establish whether the key identifying the object is `id` or the tuple `(tenantId, id)` and use it consistently across queries, updates, caching, logging, and policy evaluation.

A `UUID`, hard-to-guess ID, or URL containing a random code **does not replace authorization checks**. Users can learn IDs through shared URLs, notifications, browser history, or data leaks. The system must deny unauthorized access even when the ID is completely valid.

Attributes used for decisions must come from a **trusted server-side source**. For example, when the client sends `tenantId=T1`, `ownerId=u17`, `status=draft`, that is only input to validate and must not be used directly as verified resource attributes. For write operations, the server must also check **permission to modify attribute fields**; do not let the client alter `tenantId`, `ownerId`, or `classification` unless policy allows it.

## 5. Example: Same Subject, Different Resources Produce Different Decisions

Suppose a SaaS report management system has two tenants: `T1` and `T2`. An is an active `analyst` in `T1`, and Bình is a `lead` in `T1`. Illustrative report-reading policy:

1. The resource must belong to the verified active tenant, the subject must have an active membership in that tenant, and the resource must not be deleted.
2. A subject may read normal reports (`normal`) if they are the `owner` or have the `lead` role.
3. `restricted` reports may only be read by a `lead` when the session satisfies MFA.
4. Without a matching `ALLOW` condition, default to `DENY`.

| Request | Target resource | Decision | Reason |
| --- | --- | --- | --- |
| An reads `R1` | `T1`, `owner=An`, `normal`, not deleted | `ALLOW` | Same tenant and is owner |
| An reads `R2` | `T1`, `owner=Bình`, `normal`, not deleted | `DENY` | Same tenant, but neither owner nor `lead` |
| An reads `R3` | `T2`, `owner=An`, `normal`, not deleted | `DENY` | Different tenant, even though `ownerId` matches |
| Bình reads `R2` | `T1`, `normal`, not deleted | `ALLOW` | Valid `lead` role in tenant |
| Bình reads `R4` | `T1`, `restricted`, not deleted, no MFA | `DENY` | Missing context condition |
| Bình reads `R4` | `T1`, `restricted`, not deleted, valid MFA | `ALLOW` | Satisfies sensitivity condition |
| Bình reads `R5` | `T1`, `deleted` | `DENY` | Blocked by resource status |

Looking only at the `analyst` or `lead` role is not enough to decide. You must know **which report**, which tenant it belongs to, what relationship it has to the subject, and what state it is in. This distinguishes **object-level authorization** from merely checking a permission on a resource type.

## 6. Server-Side Resource Resolution and Permission Evaluation Flow

The flow should clearly separate **resolving the trusted object** from **evaluating permissions on that object**:

```mermaid
flowchart TD
    A["Client calls API with resourceId"] --> B["Authenticate session, identify subject"]
    B --> C["Verify current tenant and membership"]
    C --> D["Query resource within tenant scope"]
    D --> E{"Valid resource found?"}
    E -->|No| F["Return no data; 404 or defined response"]
    E -->|Yes| G["Load required attributes and relationships"]
    G --> H["Evaluate policy: subject + action + resource + context"]
    H --> I{"Final decision = ALLOW?"}
    I -->|No| J["Deny with 403 or 404 per API contract"]
    I -->|Yes| K["Execute operation within valid scope"]
    F --> L["Record appropriate audit event"]
    J --> L
    K --> L
```

Here, the **Policy Decision Point (PDP)** computes the decision, while the **Policy Enforcement Point (PEP)** in the API/service is responsible for not executing the operation without `ALLOW`. Both roles can be implemented within the same service. If the query finds no resource because it does not exist **or** lies outside the allowed tenant, the API may return `404` to avoid leaking existence; when denying access to a discoverable object, the API may use `403`. Choose status codes consistently and avoid leaking information through error messages, response timing, or related auxiliary APIs.

### TypeScript Pattern for Object-Level Permission Checks

The following snippet implements the report-reading policy from Section 5. Data-access and session helper functions are **illustrative contracts** implemented by the application:

```ts
type Role = "analyst" | "lead";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "published" | "deleted";
};

type ReadReportInput = {
  userId: string;
  activeTenantId: string;
  membership: Membership | null;
  report: Report | null;
  mfaVerified: boolean;
};

// Pure policy function: missing data, tenant mismatch, or unmatched rules all DENY.
function canReadReport(input: ReadReportInput): boolean {
  const { userId, activeTenantId, membership, report, mfaVerified } = input;

  if (!membership?.active || !report) return false;
  if (membership.tenantId !== activeTenantId) return false;
  if (report.tenantId !== activeTenantId) return false;
  if (report.status === "deleted") return false;

  if (report.classification === "restricted") {
    return membership.role === "lead" && mfaVerified;
  }
  return report.ownerId === userId || membership.role === "lead";
}

async function readReport(request: Request, reportId: string) {
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedActiveTenant(session);
  const membership = await getCurrentMembership(session.userId, tenantId);

  // Enforce the tenant boundary in the query. Client-supplied IDs grant no rights.
  const report = await findReportByIdAndTenant(reportId, tenantId);
  const allowed = canReadReport({
    userId: session.userId,
    activeTenantId: tenantId,
    membership,
    report,
    mfaVerified: session.mfaVerified,
  });

  await auditAuthorization({
    subjectId: session.userId,
    action: "report:read",
    resourceId: reportId,
    tenantId,
    decision: allowed ? "ALLOW" : "DENY",
  });

  // Same response for non-existent resources and unauthorized resources.
  if (!allowed || !report) throw new NotFoundError();

  return toAuthorizedReportView(report);
}
```

`toAuthorizedReportView` must return only the fields authorized for exposure to the subject. If the report contains fields requiring separate permissions, add field-level checks or policy-driven data *projection*. In the example, `resolveVerifiedActiveTenant` must verify the tenant the user is allowed to use, rather than blindly accepting a client-supplied value.

A successful read check only proves permission **at the time of evaluation**. For edits, deletions, ownership transfers, or downloads of sensitive content, you must consider changes to resource state or permissions between check and execution (*time-of-check to time-of-use*). Depending on system characteristics, use conditional updates on tenant/status/record version, transactions, or re-checks immediately before the operation.

## 7. Resources in List, Search, and Bulk Operations APIs

Authorization bugs frequently appear when an API returns **multiple resources**. For example, `GET /reports` accepts `tenantId`, `ownerId`, and `status` filters from the client; if the server applies these values directly without permission constraints, users can search or count documents belonging to other tenants.

For the example policy (only owners or leads may read normal reports; restricted reports require lead + MFA), the query condition can be expressed as:

```sql
-- Illustrative SQL: parameters must be server-verified and safely bound.
SELECT id, tenant_id, owner_id, classification, status
FROM reports
WHERE tenant_id = :verified_tenant_id
  AND status <> 'deleted'
  AND (
    (classification = 'normal'
      AND (owner_id = :authenticated_user_id OR :is_tenant_lead = TRUE))
    OR
    (classification = 'restricted'
      AND :is_tenant_lead = TRUE AND :mfa_verified = TRUE)
  )
ORDER BY id
LIMIT :page_size;
```

`is_tenant_lead` is derived from the active current membership in the right tenant; it is never taken from the request. Before executing the query, the server must authenticate the session and membership and cap `page_size` to prevent resource abuse. This SQL illustrates only **the resource filtering portion** and does not replace endpoint-wide checks (such as feature access permissions or other policies).

For list endpoints, authorization filters should be applied **before pagination and total-count calculation**. If pagination runs first and forbidden items are stripped afterward, page sizes can come up short or leak information; `totalCount`, statistics, search suggestions, and filenames can also leak metadata. When a policy depends on complex relationships, implement a filter provably equivalent to the object-level decision and test that equivalence.

Bulk operations such as `POST /reports/bulk-export` must evaluate **each resource** in the requested set. Business policy must decide how to handle partial authorization: reject the entire batch or process only the permitted subset and respond clearly; never treat permission on the first resource as permission for the entire list.

## 8. Resources and Tenant Boundaries

In multi-tenant SaaS, the same resource type (`report`, `document`, `invoice`) is used by different organizations. Therefore, a resource typically has an explicit **ownership and management scope**:

```text
Tenant T1                    Tenant T2
  Project P1                   Project P2
    Report R1                    Report R2

Membership(user, T1) does not imply Membership(user, T2).
```

A user can hold multiple memberships, such as `admin` of `T1` and `viewer` of `T2`. Decisions must rely on the **membership at the verified tenant for the request**, not the user's highest role across all tenants.

Three invariants are generally useful:

1. Every tenant-scoped resource must belong to the verified access scope's tenant (barring an explicit exception with dedicated policy and controls).
2. A resource having `ownerId` equal to the current user must never bypass the tenant condition.
3. Parent/child relationships must not span two tenants unless the data model allows it; if cross-tenant sharing exists, it must have dedicated granting and auditing mechanisms rather than skipping checks.

An additional defense layer is **row-level security (RLS)** or tenant-scoped queries at the database level. However, RLS does not automatically replace all business rules such as `owner`, status, classification, and action-level permissions. Pay special attention to background workers, service accounts, data migration tasks, and database access paths that run with higher privileges than end users.

## 9. Common Vulnerabilities When Resources Are Identified Incorrectly

| Mistake | Attack example | Mitigation |
| --- | --- | --- |
| **BOLA/IDOR** (missing object-level authorization) | Change `GET /reports/R1` to `/reports/R2` to read another user's report | Check permissions on the actual resource after lookup, not just a general role |
| **Cross-tenant access** | User in `T1` submits a report ID belonging to `T2` | Enforce verified tenant constraints in both queries and policies |
| **Trusting URL relationships** | URL says `projects/P1/tasks/K5`, but `K5` actually belongs to `P2` | Verify parent/child relationships on the server |
| **Checking only the parent resource** | Allowed to view a project, so allowed to download a confidential file of a child document | Define inheritance rules and exceptions at each level |
| **Bypassed field-level authorization** | Permitted to view a profile, so API also returns national ID or salary | Project/return fields based on field-level permissions and sensitivity |
| **Mass assignment** | Send `PATCH` to modify `tenantId`, `ownerId`, or `classification` | Allowlist editable fields, validate input, and check the corresponding action |
| **File downloads bypassing policy** | Direct object storage URL still works after document access was revoked | Issue download links only after permission checks; limit expiry/scope and plan revocation |
| **List/statistics data leakage** | `search`, `count`, or `export` returns info about forbidden resources | Constrain the authorized dataset before business filters, pagination, and aggregation |
| **Stale cached permissions** | Document moved to another tenant/owner while stale cached permissions still apply | Tenant-scoped, versioned caches with invalidation on state changes |
| **Inconsistent check-to-execution** | Task locked after policy allowed editing but before the write executes | Enforce conditional updates or appropriate transactions |

### Resources in Shared URLs and File Downloads

A sharing link containing a capability token (*capability URL*) is sometimes **the intended authorization mechanism by design**. If the system uses this approach, treat the token as a secret capable of granting a specific access scope, and design expiration, resource scope, allowed actions, revocation, and anti-leakage controls. That differs from using a hard-to-guess ID and skipping authorization.

With object storage, a file path or signed URL cannot by itself prove the current user's permission. Policy may permit downloading when checking permissions at URL issuance time, but you must account for the impact of the URL remaining valid after underlying permissions are revoked. Sensitive documents may require short-lived URLs, service-proxied downloads, or stricter revocation mechanisms.

## 10. Resources in Policy Management and Auditing

To keep policies maintainable, build a **resource taxonomy table** for the system:

| Resource type | ID/scope | Core actions | Data needed for decisions |
| --- | --- | --- | --- |
| `project` | `(tenantId, projectId)` | `read`, `create`, `update`, `delete` | Membership, owner, status |
| `task` | `(tenantId, taskId)` + `projectId` | `read`, `assign`, `update` | Parent project, assignee, status |
| `report` | `(tenantId, reportId)` | `read`, `export`, `publish` | Owner, classification, status, MFA |
| `attachment` | `(tenantId, fileId)` + `documentId` | `read`, `download`, `delete` | Parent document permissions, classification, sharing |
| `tenant-settings` | `tenantId` | `read`, `manage` | Admin role and strong authentication requirements |

Each resource type should have an **authoritative data source**, ID structure, relationships, lifecycle, policy owner, and enforcement points. Action names must be consistent across APIs, backend jobs, policy engines, logs, and test suites.

Authorization logs must capture enough detail to explain **which resource the request acted on**, for example:

```json
{
  "subjectId": "u17",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R42",
  "tenantId": "T1",
  "decision": "DENY",
  "reasonCode": "resource-not-visible",
  "policyVersion": "report-read-v3"
}
```

This is an example audit event, not a public error message returned to the client: detailed reason codes such as `tenant-mismatch` should likely appear only in internal logs to avoid disclosing resource existence. Do not log tokens, file contents, sensitive personal data, or excessive metadata. For granting/revoking sharing permissions on a resource, audit both **entitlement/ACL changes** and **runtime decisions**.

## 11. Resource-Based Permission Test Matrix

To catch defects, test cases that vary by **a single resource attribute or relationship**:

| Test case | Resource / context variant | Expected outcome under example policy |
| --- | --- | --- |
| Owner reads own report | `normal`, same tenant, `ownerId=userId`, active membership | `ALLOW` |
| Reading someone else's report | `normal`, same tenant, not owner, `analyst` role | `DENY` |
| Lead reads same-tenant report | `normal`, `lead`, active membership | `ALLOW` |
| Other tenant's report ID | `resource.tenantId=T2`, active tenant `T1` | `DENY` |
| Wrong tenant membership | Membership `T2`, active tenant `T1` | `DENY` |
| Revoked membership | `membership.active=false` | `DENY` |
| Deleted resource | `status=deleted` | `DENY` |
| Confidential report without MFA | `restricted`, `lead`, `mfaVerified=false` | `DENY` |
| Confidential report with MFA | `restricted`, `lead`, `mfaVerified=true` | `ALLOW` |
| Resource not found | `report=null` | `DENY`, non-leaking response |
| Spoofed owner/tenant | Client sends `ownerId`, `tenantId` differing from server data | Decision uses only trusted server data |
| Mixed bulk operation | Some IDs authorized, some unauthorized | Forbidden IDs are not processed; adheres to defined atomic/partial rules |

In addition to unit tests for policy functions, include integration tests for **real execution paths**: call APIs with real tokens and verify data filtering, caching, parent/child resource rules, list queries, and download URL issuance. An important invariant is:

```text
For every resource of tenant T2,
no subject with membership only in T1 is ever ALLOWED,
unless a valid, explicit cross-tenant sharing rule exists.
```

Testing this invariant across many IDs, actions, and roles catches bugs that a single happy-path test misses.

## 12. Practice Exercise

A customer support system stores `ticket` records with the fields: `id`, `tenantId`, `projectId`, `assigneeId`, `status`, `containsPersonalData`. There are three roles: `agent`, `lead`, and `auditor`.

Business requirements:

- `agent` may **view and update** `open` tickets assigned to them within the same tenant.
- `lead` may **view and reassign** tickets within their own tenant, but must not access other tenants.
- `auditor` may **read** tickets in their tenant; if `containsPersonalData=true`, the session must satisfy MFA.
- `deleted` tickets must not be read or edited through normal APIs; inactive memberships have no permissions.

Complete the following steps in order:

1. Identify the **resource type**, resource instance, identifying key, parent resource (if any), and attributes needed for decisions.
2. Propose separate actions: `ticket:read`, `ticket:update`, `ticket:assign`.
3. Write `ALLOW` conditions and `DENY` guardrails for each action across subject, resource, and context.
4. Identify where the trusted `ticket` is loaded, where tenant/project relationships are verified, and where the server enforces the decision.
5. Design at least eight test cases, covering: swapping ticket ID to read someone else's ticket, cross-tenant access, spoofing `assigneeId`, missing MFA, deleted ticket, revoked membership, list queries, and bulk export.

**Self-check hint:** For `ticket:update`, having the `agent` role is not enough; `ticket.tenantId` must match the verified tenant, `ticket.assigneeId` must match the subject, `ticket.status=open`, and membership must be active. For `ticket:assign`, only the `lead` role may perform it on same-tenant tickets; **changing `assigneeId`** must also check that the new assignee belongs to a valid scope if required by business rules. For `auditor`, the MFA condition may apply only to sensitive tickets. Never use client-asserted attributes as a decision source.

## 13. Key Takeaways

**A resource is the specific target of an action requiring authorization**, carrying an identity, scope, attributes, and sometimes parent/child relationships or per-object ACLs. A broad permission or role is not enough to allow access to every instance. Secure design must resolve the **real resource on the server**, apply policy across **subject – action – resource – context**, protect tenant boundaries, check permissions consistently on each object and collection, and test direct access paths that bypass the UI.
