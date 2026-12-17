# Resource-Scoped Least Privilege

## 1. Least Privilege Must Be Bound to Specific Resources

**Least privilege** requires each subject to perform only the actions necessary on **the necessary resources**, within **appropriate time windows and conditions**. Simply naming roles `viewer`, `editor`, or `admin` is not enough: you must define **which objects** that role may view, modify, or manage.

For example, in a multi-tenant invoice management system, user Alice may view invoices for company A. Alice is validly logged in and holds the `invoice_viewer` role, yet that **does not allow** Alice to view invoices for company B. When an API checks the role without checking whether the requested invoice belongs to the caller's scope, the system risks **Broken Object Level Authorization (BOLA)**, often also referred to as **IDOR** in scenarios accessing objects by identifier.

Resource-level scoping is a key part of the **Secure Design Principles** module: defining trust boundaries, minimizing attack surface, configuring permissions toward default deny, adding defense in depth, and reviewing architectural decisions before deployment. This lesson focuses on **how to define, enforce, and prove permission scope for each resource**.

**Objectives after this lesson:**

- Distinguish role-based permissions from permissions scoped by **resource, action, and context**.
- Design object-level access checks across trust boundaries, including APIs, databases, and background services.
- Identify vulnerabilities caused by overly broad permissions, spoofed tenant data, faulty inheritance, and missed access paths.
- Write verifiable requirements, select controls, and build tests for privilege-exceeding scenarios.

## 2. Authorization Decision Model: Who, Does What, With Which Resource?

An authorization decision must consider at least four elements:

| Element | Question | Example |
|---|---|---|
| **Subject / principal** | Who performs the action? How was the identity verified? | Alice, an export job, service account `report-worker` |
| **Action** | What does the subject want to do? | `invoice:read`, `invoice:update`, `invoice:export`, `user:grant-role` |
| **Resource** | What is the specific object and ownership scope? | Invoice `inv-381` in tenant A, project P, report folder F |
| **Context / conditions** | Are there any conditions on the permission? | Active tenant membership, access window, invoice status, permitted purpose |

An evaluation request can be expressed as:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY

Example:
authorize(Alice, invoice:read, invoice_A_381, membership_A) -> ALLOW
authorize(Alice, invoice:read, invoice_B_729, membership_A) -> DENY
authorize(report_worker, invoice:delete, invoice_A_381, job_A) -> DENY
```

The **default deny** model requires allowing only when a valid grant rule exists. If the object is missing, ownership cannot be determined, or policy evaluation fails due to a system error, `ALLOW` must not be inferred.

### 2.1. Distinguishing authentication from object authorization

**Authentication** answers "who is this?". **Authorization** answers "is that person allowed to perform this action on this resource?". A valid token proves a set of identity claims under the verification mechanism; it does not prove the user has access to every `invoiceId` they submit.

For instance, `GET /invoices/{invoiceId}` may authenticate successfully yet must still determine permission on the **corresponding invoice**. An ID locates an object, not proof of ownership; hard-to-guess UUIDs do not replace authorization checks either.

### 2.2. "Scope" is part of the permission, not merely a UI filter

Permissions can be scoped to:

- **A single object:** allowed to read invoice `inv-381`, not automatically `inv-382`.
- **A set of objects:** allowed to read all invoices in project P, but not project Q.
- **An organization/tenant:** allowed to access permitted objects in tenant A; no automatic access in tenant B.
- **A relationship:** allowed to view a file shared with the user, but not modify or reshare it.
- **A set of actions:** allowed to read and export reports, not delete or grant permissions.
- **A time window/state:** temporary access expires after the deadline; locked invoices are view-only.

Putting permission conditions only into UI rendering is insufficient. Users can call APIs directly or tamper with requests; **hiding the "Delete" button does not enforce delete permissions**.

## 3. Mapping Resource Structure and Ownership Relationships

Before writing policies, draw a resource hierarchy: organization → project → folder → document, or tenant → invoice → attachment. Each resource type must have a way to determine **ownership source and authorized principals**.

```mermaid
flowchart TD
    T["Tenant A"] --> P["Project P"]
    P --> I1["Invoice inv-381"]
    P --> I2["Invoice inv-382"]
    I1 --> F["Attachment F"]
    U["Alice: Tenant A member"] -. "Permissions by role and conditions" .-> P
    V["Bob: Tenant B member"] -. "No default access" .-> I1
```

The diagram surfaces questions to settle before implementation: do project permissions automatically inherit to invoices? Do attachments have separate permissions? When an invoice moves to another project, which permissions remain valid? When a user leaves a tenant, how are old share links handled?

### 3.1. Inherited permissions need explicit rules

One viable rule: members with `project:read` may read unrestricted reports in project P; sensitive documents carry separate policies and require additional permissions. However, if the design implicitly assumes **all parent permissions automatically apply to every child**, sensitive resources can accidentally gain broader exposure.

In design documentation, state clearly:

| Question | Decision Needed |
|---|---|
| Do permissions inherit from parent resources? | Specify which resource types and actions inherit |
| Do deny rules override allow rules? | Define policy evaluation order and conflict handling |
| Does the owner hold all permissions? | Define owner permissions and actions still requiring separate grants |
| Resource changes tenant/project? | Update permissions and re-evaluate access after transfer |
| Share link expires or is revoked? | How current status is determined and when access terminates |

There is no single inheritance model right for every system. What matters is a **consistent, explainable, and verifiable model**.

## 4. Choosing Authorization Mechanisms Aligned with Resource Scope

### 4.1. RBAC: roles are a starting point, insufficient for object-level rights

**Role-Based Access Control (RBAC)** binds permissions to roles—for instance, `invoice_viewer` can read invoices. Yet saying "has `invoice:read`" lacks scope: read which invoices? The solution is binding roles to a **scope** such as tenant, project, or object and checking both.

Example: Alice is `invoice_viewer` **in tenant A**; Bob is `invoice_editor` **in tenant B**. Alice must not read B's data, even though B has the same resource type name.

### 4.2. ABAC: combining verified attributes

**Attribute-Based Access Control (ABAC)** uses attributes of the caller, resource, and context, such as `principal.tenant_memberships`, `invoice.tenant_id`, `invoice.classification`, and grant expiration.

For instance:

```text
ALLOW invoice:read if simultaneously:
  - principal is authenticated;
  - principal holds an active membership in invoice.tenant_id;
  - role/membership permits invoice:read;
  - invoice is not in a group requiring extra permissions that principal lacks.
All other cases: DENY.
```

Note: `tenant_id` or roles sent in a client request are **untrusted data for authorization decisions**. Attributes used in policies must come from verified identity and trusted resource/policy sources; membership validity must also be handled upon revocation or permission change.

### 4.3. ReBAC: permissions derived from object relationships

**Relationship-Based Access Control (ReBAC)** fits collaboration and document-sharing systems with relationships like `owner`, `editor`, `viewer`, `member_of_project`, or `shared_with`. A user may view a document via direct sharing even without an org-wide role.

With ReBAC, you must also control operations to **create, modify, and revoke relationships**. If anyone can grant themselves an `owner` relationship, an accurate read-permission checker still cannot prevent privilege escalation.

| Model | Suitable When | Risk if Over-Simplified |
|---|---|---|
| **Scoped RBAC** | System has stable role groups within an org/project | Global roles accidentally grant access across all tenants |
| **ABAC** | Permissions depend on resource attributes and state | Trusting client-supplied attributes or using stale attributes |
| **ReBAC** | Sharing permissions based on user-resource relationships | Self-created relationships, unintended inheritance, or out-of-sync revocation |

Models can be combined—e.g., RBAC determines supported actions, ABAC restricts by tenant and sensitivity level, and ReBAC adds exception sharing. The combination must have clear semantics: **which conditions are mandatory together, which act as exceptions, and who may grant exceptions**.

## 5. Trust Boundaries and Policy Enforcement Points

In a multi-tier architecture, authorization decisions must not live only in the UI. Identify where data, identity, or commands cross trust boundaries:

```mermaid
flowchart LR
    C["Client: invoiceId, token, arbitrary data"] --> A["API: authenticate and authorize on object"]
    A --> S["Service: process request within scope"]
    S --> D["Database: scoped data and service permissions"]
    S --> Q["Queue: job with verified context"]
    Q --> W["Worker: task permission checks and minimal IAM"]
    W --> O["Object storage: restricted download path"]
```

| Boundary | What Can Be Spoofed or Misused? | Appropriate Control |
|---|---|---|
| Client → API | Object ID, tenant ID, role, filter params, headers | Identity verification, resource-level permission checks, ignore self-asserted claims |
| API → service/DB | Scope forgotten in a function or query | Pass trusted context, scoped queries, data-layer policies where appropriate |
| Service → queue/worker | Tampered payload, job running after permission revoked | Validate job origin, verify content, rules to re-check permissions at execution |
| Worker → object storage | Overly broad read/write rights, key outside tenant | Dedicated workload identity, proper bucket/prefix policies, separate read and write |
| Admin → IAM/policies | Over-provisioning, unapproved policy edits | Admin authorization, change approval, auditing, and drift detection |

**Defense in depth** adds an independent control layer where possible. However, two layers that both trust a client-supplied `tenantId` can fail from the exact same spoofed input. You must check the **trustworthiness of the scope source**, not merely count controls.

## 6. End-to-End Example: Multi-Tenant Invoice API

Suppose there is an endpoint `GET /invoices/{invoiceId}`. Alice is an active member of tenant A with invoice-viewing permission; Bob is a member of tenant B. The invoice resource stores `invoice_id`, `tenant_id`, status, and detailed data. The system must ensure users only view invoices they are authorized for, even when they know another user's valid ID.

### 6.1. Setting testable requirements

| ID | Requirement | Required Evidence |
|---|---|---|
| LP-01 | Every invoice read must have a valid identity and permission on the target invoice | Anonymous, wrong-role, and cross-tenant tests |
| LP-02 | Search results, lists, counts, reports, and data exports contain only objects within authorized scope | Tests for single endpoints as well as collection/query/export |
| LP-03 | When permission decision is missing/uncomputable, return no sensitive data | Policy or membership service failure/timeout tests |
| LP-04 | App/worker identities hold only required permissions at DB and storage | Effective policy review and privilege-exceeding tests |
| LP-05 | Revoking membership or share permissions takes effect within published SLA | Access tests before/after revocation, including caches and queued jobs |
| LP-06 | Permission grant/transfer actions and key denied accesses leave proper trails | Audit verification exposing no tokens or invoice contents |

### 6.2. Illustrative pseudocode for reading a single invoice

The following code shows binding **verified scope** to both the query and resource authorization check. This is pseudocode; repository interfaces, policies, and error types must be implemented for the real system.

```python
def get_invoice(request, invoice_id):
    principal = authenticate(request)  # Verify session/token.
    if principal is None:
        return response(401)

    try:
        # Active memberships are fetched from a trusted source.
        allowed_tenants = policy.allowed_tenants(principal, "invoice:read")
        if not allowed_tenants:
            return response(404)

        # Query must constrain both object ID and allowed tenant set.
        invoice = repository.find_invoice(
            invoice_id=invoice_id,
            tenant_ids=allowed_tenants,
        )
        if invoice is None:
            return response(404)

        # Check additional object-level conditions: sharing, status,
        # sensitivity classification, or special business requirements.
        if not policy.can(principal, "invoice:read", invoice):
            audit.denied(principal.id, "invoice:read", invoice_id)
            return response(404)

    except PolicyUnavailable:
        # Without a valid decision, return no data.
        audit.policy_error(principal.id, "invoice:read")
        return response(503)

    return response(200, serialize_allowed_fields(invoice))
```

**Explaining the decisions:**

1. `authenticate` does not accept role or `tenantId` from the request as proof of permission; it verifies identity claims via a trusted mechanism.
2. `allowed_tenants` is computed from active memberships, without assuming a user belongs to only one tenant.
3. The query binds `invoice_id` and tenant scope before returning data. The `policy.can` check handles finer-grained conditions that tenant filtering alone cannot express.
4. When the authorization service fails, the API fails securely; the `503` response in the example signals a temporary outage yet **grants no data**.
5. `404` can be used to avoid disclosing the existence of unauthorized invoices; choose `403` or `404` per information-disclosure policy, without treating HTTP status codes as an authorization mechanism.

Do not treat pseudocode as a complete solution. In a real system, you must handle database exceptions, early-denial logging/auditing, membership freshness, concurrent permission changes, and all read paths beyond this endpoint. Do not craft distinct responses that let callers infer an object's existence when security requirements forbid it.

### 6.3. Scoping directly in data queries

For list APIs, checking each invoice **only after querying the entire dataset** can waste resources and risk leaking counts, pagination totals, search matches, or aggregates. Typically, scope conditions must be applied **before computing returned results**.

```sql
-- Query pattern: :authorized_tenant_ids must come from a trusted policy.
SELECT invoice_id, tenant_id, amount, created_at
FROM invoices
WHERE tenant_id IN (:authorized_tenant_ids)
  AND status = 'ACTIVE'
ORDER BY created_at DESC
LIMIT :page_size OFFSET :offset;
```

This is illustrative SQL; binding a list of tenants depends on the DB driver and requires proper parameterization, temp tables, or equivalent conditions. Never concatenate a client-supplied ID list directly into SQL. If permissions also depend on sensitivity level or object sharing, **filtering by tenant alone is insufficient**; incorporate those rules into the query, data layer, or a verified equivalent approach.

**Check commonly overlooked flows:**

- `GET /invoices/{id}`: fetching a single object by ID.
- `GET /invoices`: listing, searching, pagination, record counts, and total amount statistics.
- `POST /invoices/export`: generating files outside the HTTP stream and uploading to storage.
- Attachments and direct file download routes.
- GraphQL APIs, batch endpoints, webhooks, operations support tools, and background jobs.
- Modify/delete/transfer-tenant/share actions, even when the UI hides the buttons.

A BOLA flaw can hide in **a secondary endpoint** even when the primary endpoint is well protected.

## 7. Resource-Level Scoping in Infrastructure and Background Services

### 7.1. Workload permissions on specific resources

Service accounts should not be granted `read:*` or `write:*` merely for deployment convenience. For instance, a worker only needs to read reports for a set of tenants and write files to a defined storage area; permissions to delete backups or modify IAM are unrelated to that task.

| Subject | Job | Needed Permissions | Permissions to Avoid |
|---|---|---|---|
| Invoice Read API | Fetch invoices per policy | Read invoice data within allowed scope | Alter schemas, drop tables, manage DB users |
| Report Export Worker | Read export data and create files | Read restricted dataset; write objects to allocated prefix/bucket | Read all tenants, delete any bucket, administer IAM |
| Notification Service | Send order/invoice status | Read minimal job metadata | Read full invoice contents and payment secrets |
| Support Staff | View status per support ticket | Metadata or time-limited approved access | Unrestricted global access without audit |

Do not just check the word `ReadOnly` in a role name. Policies must be examined by **actual actions**, bound resources, conditions, and effects of other active policies. A broad policy can override the narrow intent of a smaller policy depending on the platform's authorization model.

### 7.2. Example of object storage permissions by prefix

Suppose there is a bucket `company-reports` and a worker dedicated to tenant A may only read authorized reports at `tenant-a/reports/`. An illustrative resource-permission policy might look like:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::company-reports/tenant-a/reports/*"]
    }
  ]
}
```

This example uses **Amazon S3 IAM syntax**; real policies also depend on other permissions, bucket configurations, encryption keys, and access models. Attaching the policy above **does not guarantee** the worker is restricted if the identity inherits broad rights from other policies or can spoof/assume higher-privilege identities. Inspect **effective permissions** and test access outside the prefix. If a single worker serves multiple tenants under one identity, analyze how to limit damage if that identity is compromised; consider per-task/per-tenant identities or an appropriate isolation mechanism.

### 7.3. Database as an additional defense layer

SQL grants, separate schemas, row-level security (RLS), or dedicated accounts can restrict the data a service accesses. RLS helps enforce policies at the data layer, with caveats:

- Policies bind to the **right identity and context**; tenant values passed into a DB session must not come blindly from the client.
- RLS bypass privileges, table owners, admin accounts, and background connections must be designed carefully.
- Connection pools must avoid leaking tenant context between requests; clarify transaction boundaries and reset context.
- Read, write, update, delete, and auxiliary queries must all be checked properly.
- If both the API and RLS trust the same spoofed tenant parameter, this can remain **a single point of failure**, not two truly independent layers.

RLS and API checks complement each other, yet must be verified against real requirements. DB authorization mechanisms do not replace business permission checks for complex conditions not modeled in the database.

## 8. Asynchronous Jobs, Download URLs, and Revoked Permissions

### 8.1. Queues and workers: authorization must be scoped

A common mistake is the API authenticating a user and placing `tenantId` and `resourceId` on a queue, while the worker blindly trusts the payload and holds global permissions. When a user can tamper with the payload or a job enters via another path, the worker becomes a **confused deputy**: a privileged service performing actions for an unauthorized actor.

A sound design clearly decides:

1. Who may create a job, for which resource and action? Check permissions **before accepting work**.
2. How is the job payload validated for origin/format, and what trusted context does it carry?
3. Where does the worker obtain permissions, and which conditions does it re-verify before reading data?
4. If membership is revoked after queueing, should the job continue, and at which milestones must it re-check?
5. Which resources is the worker's workload identity limited to, and can storage paths escape scope?

**Permission at job submission time is not automatically permanent permission.** Consistency, time bounds, how running jobs are stopped, and consequences of revocation must be specified.

### 8.2. Pre-signed URLs do not automatically solve resource authorization

A signed download URL typically acts as a **bearer capability**: anyone holding a valid URL can use it within its granted duration and scope. Generating URLs after checking permissions reduces risk, yet if a URL is shared or the user later loses access, the URL may remain valid depending on platform and revocation mechanisms.

To reduce risk, constrain the object and action, use appropriate lifetimes, avoid logging or exposing sensitive URLs publicly, and require re-checking permissions at a download endpoint if business rules demand immediate revocation. Do not confuse "unguessable object key" or "signed URL" with real-time authorization enforcement.

### 8.3. Time-of-check to time-of-use (TOCTOU)

In modify/delete operations, resources or memberships can change state between **checking permission** and **applying the change**. This is *time-of-check to time-of-use* (TOCTOU) risk.

For sensitive operations, transactions, conditional constraints directly in the update statement, resource version checks, or equivalent mechanisms may be required to guarantee the operation remains valid at execution time. For instance, transferring invoice ownership requires verifying permissions on **both source and target** when business rules require, while preventing updates to a resource transferred to another tenant mid-flight.

## 9. Testing Resource-Scoped Permissions: Don't Only Test Roles

A good test suite must create **multiple users, multiple roles, multiple tenants, and multiple resources** to test permission combinations. Beyond valid grant tests, test cases where users have a genuine identity yet lack permission on the target object.

| Test ID | Subject / Action | Object | Expectation | Requirement |
|---|---|---|---|---|
| T01 | Alice (viewer A) reads authorized invoice A | Invoice A1 | Succeeds, returns only allowed fields | LP-01 |
| T02 | Alice (viewer A) reads tenant B's invoice | Invoice B1 | Denied, leaks no tenant B data | LP-01 |
| T03 | Read-only Alice tries updating invoice A | Invoice A1 | Denied, writes no changes | LP-01 |
| T04 | Unauthenticated user reads invoice | Invoice A1 | Denied, leaks no content | LP-01 |
| T05 | Alice modifies `tenantId` in query/body/header | Invoice B1 | Cannot expand scope | LP-01 |
| T06 | Alice searches, paginates, or counts invoices | Collection A+B | Reflects only authorized objects | LP-02 |
| T07 | Alice exports file containing tenant B's invoices | Export B | Creates no unauthorized file/job | LP-02 |
| T08 | Policy service decision unavailable | Invoice A1 | Fail securely; returns no data | LP-03 |
| T09 | Worker A tries reading object in tenant B prefix | Object B | Denied by storage/IAM policy | LP-04 |
| T10 | Alice's membership is revoked, then tries reading again | Invoice A1 | Denied within defined revocation SLA | LP-05 |
| T11 | Job queued before permission was revoked | Export A | Obeys re-check and stop/deny rules | LP-05 |
| T12 | Attempts to share document without share-grant permission | Resource A1 | Creates no relationship or share link | LP-01, LP-06 |
| T13 | Permission is denied or changed | Appropriate resource | Audit meets requirements, contains no secrets | LP-06 |

### 9.1. Reading the response is not enough to confirm denial

For `DELETE`, `UPDATE`, `EXPORT`, `SHARE`, or `GRANT_ROLE`, an API might return `403` while actually creating a job, modifying the database, or issuing a URL before returning the error. Testing must verify **post-operation state** across DB, queues, storage, and permission relationships. If unauthorized changes are detected, the test case fails even if the HTTP status indicates denial.

### 9.2. Matrix testing and metamorphic comparisons

A practical method is building a table `(principal, action, resource, context, expected)` and running the same suite across every API/execution path for that action. You can add **metamorphic testing**: changing an attribute that should not grant access (e.g., ID from resource A to B, or role from viewer to a role without read permission) must never flip the result from DENY to ALLOW.

A `PASS` status applies only to the **tested version, environment, and execution path**. Checking one route does not prove all remaining routes are protected.

## 10. Pre-Deployment Design Decision Matrix

Before choosing an RBAC library, policy engine, RLS, or sharing mechanism, build a traceability matrix by risk and resource:

| Threat | Design Decision | Layer Controls | Acceptance Evidence |
|---|---|---|---|
| Cross-tenant invoice read | Permissions must bind to actual tenant and invoice | API object authorization, scoped queries, RLS if appropriate | Tests T02, T05, T06 and trusted-tenant-source review |
| Out-of-scope permission granting | Only authorized managers may grant roles/relationships | `grant/share` authorization, bounded grantable roles, audit | Test T12 and grant-policy review |
| Worker accesses overly broad data | Separate duties and service identities | Resource-specific IAM, DB/storage controls, job validation | Test T09 and effective IAM evaluation |
| Permission changes yet caches/jobs stay valid | Define validity duration and re-checks | Version/revocation, cache bounds, worker revalidation | Tests T10–T11, measure revocation lag |
| Policy engine unavailable | Sensitive actions must deny without valid decision | Default deny, timeout handling, audit/error monitoring | Test T08 and verify zero side effects |

When evaluating, record the rationale: how many tenants, whether cross-tenant sharing is needed, how sensitive resources are, whether multiple read paths exist, whether revocation must be immediate, and how policy-engine load affects latency. Decisions should have an owner and conditions requiring re-evaluation when architecture changes.

## 11. Common Mistakes

### Checking only `isAuthenticated` or global roles

That lets any user with the same role access others' objects. **Fix:** bind roles to resources or scopes; verify action and permission on each individual object.

### Trusting `tenantId`, `ownerId`, or `role` from the client

Users can tamper with URLs, bodies, and headers. **Fix:** derive identity from authentication, check memberships from trusted sources, pull ownership from object data, and evaluate in policy.

### Using hard-to-guess IDs instead of authorization

UUIDs hinder ID guessing in some cases, yet fail when objects are mis-shared, URLs leak, logs are read, or users hold valid IDs. **Fix:** enforce object-level authorization on every access path.

### Filtering only in UI or checking after exporting data

Hiding a search result or action button does not protect the API. If export runs via an overly broad worker, data may already be written to a file before UI filtering applies. **Fix:** enforce scope checks at real execution points and in data queries; test side effects.

### Granting `*` in IAM to fix permission errors

Wildcard permissions expand damage when a workload is compromised. **Fix:** identify the exact missing action/resource, grant the right scope, use dedicated identities, and verify effective permissions. Do not assume a role name or one small policy dictates total permissions.

### Ignoring revocation and caches

A user who left the organization may still retain access via background jobs, tokens, download URLs, or permission caches. **Fix:** define revocation policy, re-check points, validity bounds, and test against committed SLAs.

### Not checking permission-granting permissions

Someone allowed to edit a document is not necessarily allowed to invite others or transfer ownership. **Fix:** govern `share`, `grant`, `transfer`, `delete` as distinct actions with separate requirements and tests.

## 12. Exercise: Designing Permissions for a Project Document Store

An organization has two projects, P and Q. Mai is a member of project P with read and update access to standard documents in P. Dung is a member of project Q. A sensitive document S resides in P and may only be viewed with an additional `sensitive:read` permission. An API `GET /documents/{id}` currently checks only whether the caller has the global `project_member` role. A worker generates PDFs from documents using a job containing client-sent `documentId` and `projectId`. Users can download files via links valid for one day.

**Requirements:**

1. Identify possible privilege-escalation paths and the trust boundaries involved.
2. Define policies for `document:read`, `document:update`, and `document:export` on resources in projects P, Q, and document S.
3. Propose controls across API, worker, data, and storage to enforce resource-scoped permissions.
4. Write at least four test cases, including one revocation case and one policy-service failure case.

### Suggested Solution

The API could let Dung read P's documents because it only checks a global role; Mai could view S despite lacking `sensitive:read`; the worker could export Q if trusting client-sent `projectId`; shared URLs could continue working within their lifetime right after a user's permissions are revoked.

Sample policy:

```text
ALLOW document:read if:
  principal holds active membership in document.project_id
  AND holds document:read permission in that project
  AND (document is non-sensitive OR also holds sensitive:read)

ALLOW document:update if:
  principal holds active membership in document.project_id
  AND holds document:update permission
  AND satisfies update policy for the current document

ALLOW document:export if:
  principal holds document:read and document:export
  AND job uses document/project verified from trusted data

All other cases: DENY.
```

**Controls:** API verifies the real object before returning or creating a job; queries are project-scoped; worker processes only source-authenticated jobs and re-checks conditions per business policy; worker identity only reads the proper document repository and writes to the authorized storage area; file downloads enforce authorization policies or scoped URLs with a chosen revocation model.

**Tests:** Dung reading document P must be denied; Mai cannot read S without extra permission; Mai submitting an export job for Q must be denied without creating a file; Mai granted and then revoked from P's membership must lose access within the committed timeframe; policy service timeout must neither generate a PDF nor return data; others using out-of-scope IDs or download links must fail within defined policy bounds.

## 13. Resource-Scoped Permission Review Checklist

- [ ] Resource catalog, actions, and tenant/project/object hierarchy are clear.
- [ ] Sources of identity, membership, ownership, and attributes used in policy are trustworthy.
- [ ] Roles are scoped by tenant, project, object, or explicit conditions; no unnecessary global permissions.
- [ ] APIs verify permissions per resource; valid IDs or UUIDs are not treated as proof of permission.
- [ ] Lists, searches, counts, statistics, exports, and background jobs follow the same data scope.
- [ ] DB, service account, and object storage policies restrict the actual resources accessible.
- [ ] Every sensitive action—sharing, ownership transfer, granting permissions, modifying, and deleting—has its own policy.
- [ ] Default state and policy/membership service error behavior is fail securely (deny).
- [ ] Revocation mechanisms and deadlines exist for tokens, caches, jobs, files, and download URLs.
- [ ] Trust boundaries, common failure points, tenant-transfer conditions, and async states have been assessed.
- [ ] Negative cross-tenant/cross-object tests, side-effect checks, and version/environment-tied evidence exist.

**Core takeaway:** Resource-scoped least privilege requires controlling **subject – action – object – context** simultaneously across all relevant processing paths. Permission scope must be computed from trusted data, enforced at APIs and appropriate data/service layers, denied whenever no valid decision exists, and verified with privilege-exceeding test cases. This is how you contain blast radius when a component fails and turn secure design principles into architectural requirements evaluable **before deployment**.
