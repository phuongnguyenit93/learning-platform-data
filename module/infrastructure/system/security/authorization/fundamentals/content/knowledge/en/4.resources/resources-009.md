# Virtual resources in the authorization model

## Learning objectives

In an authorization model, a **resource** is the object on which a subject wants to perform an action. Many familiar examples correspond to concrete records: document `doc-42`, course `course-7`, invoice `invoice-9`. However, not everything needing protection already has a database row or a fixed ID. Systems also have **logical resources (virtual resources)** such as a search result set, data for a report about to be generated, a namespace containing an object not yet created, or an aggregated view computed on the fly.

This lesson uses **virtual resource** to refer to *an object meaningful to an authorization policy, described by type, scope, and attributes rather than requiring an existing physical entity or database record*. This is an application-design modeling approach; exact terminology and boundaries may vary across frameworks and policy engines. “Virtual resource” here does **not** mean virtual machines, virtual disks, or infrastructure virtualization resources by default.

After this lesson, you can:

1. Explain why a resource may require an authorization check even when no record or ID exists yet.
2. Represent a virtual resource using **subject–action–resource–context** without conflating it with an action or permission.
3. Distinguish physical resources, logical resources, resource collections, derived resources, and creation scopes.
4. Design RBAC/ABAC, object-level, and tenant checks for create, search, aggregation, and report-export operations.
5. Place server-side enforcement points, control background jobs, audit, and test to prevent data leaks caused by incomplete authorization checks.

## 1. A resource does not have to be a database record

Consider a multi-organization training management application. A user sends:

```http
POST /api/reports/enrollment-summary/exports
Content-Type: application/json

{
  "from": "2026-01-01",
  "to": "2026-06-30",
  "format": "csv"
}
```

At the time the request arrives, **no report file exists yet**. Nonetheless, the system must decide whether the user is allowed to create and export the enrollment summary report in the active tenant. Protecting only existing file records would skip the most critical authorization question.

We can describe the requested object as follows:

```json
{
  "kind": "report_dataset",
  "name": "enrollment_summary",
  "tenantId": "tenant-A",
  "scope": "tenant",
  "classification": "internal"
}
```

This is a **logical resource**: a dataset requiring protection that does not yet have a `reportId` or `fileId`, yet has a kind, name, tenant scope, and sensitivity level. The authorization decision still contains all four components:

```text
subject  = analyst belonging to tenant A
action   = report:export
resource = report_dataset(enrollment_summary, tenant A, internal)
context  = requested date range, session state, export constraints

authorize(subject, action, resource, context) -> Permit | Deny
```

Even when `Permit` is returned, generating the report must still filter strictly for tenant A data and include only fields the user is allowed to export. **Being permitted to act on a logical resource does not imply permission to read every underlying record that comprises it.**

## 2. Classifying common scenarios

| Scenario | Resource used for authorization decision | Why it may be a virtual resource | Common pitfall |
| --- | --- | --- | --- |
| Creating a new course | Course space belonging to tenant A | Course is not yet created, has no ID | Checking only `course:update` on existing records, forgetting `course:create` |
| Listing documents | Set of `documents` in a tenant with valid filters | Resource is a collection/query result | Allowing `list` and returning all rows, including private rows |
| Viewing a dashboard | Revenue metrics set of tenant A | Values are computed by queries, not stored as individual objects | Aggregation leaks out-of-scope or sensitive data |
| Exporting CSV report | Report dataset scoped by tenant and period | Target file may not exist yet | Checking permission to create a job without checking data-read permission |
| Viewing feature configuration | Configuration space `tenant-settings` | Configuration may be derived from multiple sources | Confusing read configuration permission with edit permission |
| Invoking privileged feature | Logical resource such as `billing-settings` in tenant | Policy object may be a logical space/capability | Checking only that the endpoint is logged in without checking tenant |

Not every collection or dashboard *must* be called a virtual resource. If the system already has a concrete dashboard entity with an ID and owner, it can be a regular resource. The core point is that **resource authorization must accurately represent the object being protected**, regardless of storage representation.

### Three pragmatic interpretations of “virtual”

1. **Not yet existing:** an object to be created after authorization checks, such as a new course in tenant A.
2. **No dedicated record:** the object is a logical collection/space, such as `tenant-A:course-catalog`.
3. **Derived at request time:** search results, dashboards, or aggregated reports drawn from multiple tables.

A system can use all three approaches within a single policy model. Avoid collapsing everything into an anonymous `*` resource, as that loses tenant information, data types, and access conditions.

## 3. Distinguishing resource, action, and permission

A common design mistake is treating `export` as a resource, or treating `report` as a permission. Distinguish them by the questions they answer:

| Component | Question | Data export example |
| --- | --- | --- |
| **Subject** | Who is requesting? | `user-17`, member of tenant A, role `analyst` |
| **Action** | What do they want to do? | `report:export` |
| **Resource** | On which object? | Dataset `enrollment_summary` belonging to tenant A |
| **Context** | Under what conditions? | Reporting period, MFA, rate-limit conditions |
| **Permission/policy** | When is the subject authorized? | Tenant A analyst may export that exact dataset in tenant A |

**The resource is the object; the action is the operation.** They are not a pair inferred solely from HTTP methods: `POST /exports` may be action `report:export` on a logical dataset; `GET /exports/{id}/download` is action `report:download` on a generated physical file.

In this model, a file produced after the job runs is a **different resource** from the logical dataset used to approve the start. That file requires its own policies for storage, download, retention lifetime, and permission revocation.

## 4. Identifying virtual resources

A logical resource still needs **structured, semantically stable identification**, for example:

```text
kind           = report_dataset
name           = enrollment_summary
tenant_id      = tenant-A
scope          = tenant
classification = internal
```

Or for a creation scope:

```text
kind      = course_collection
tenant_id = tenant-A
parent_id = department-3
```

It is unnecessary to create a `virtual_resources` table in the database. The resource object can be constructed from server-trusted data and passed to the policy engine. However, clearly define:

- **Resource kind (`kind`):** `report_dataset`, `course_collection`, `analytics_dashboard`, ...; avoid generic names like `object`.
- **Scope (`tenantId`, `parentId`):** which organization or space the resource belongs to; never let clients self-assert membership.
- **Protected object or dataset (`name`/`dataset`):** prevents using export permission for one report to export a different kind of data.
- **Policy attributes:** sensitivity, state, owning group, time range if authorization-relevant.
- **ID conventions:** if using URIs/strings like `tenant-A:report:enrollment_summary`, parse/canonicalize consistently and prevent callers from crafting privileged namespaces.

Two resources with the same `kind` but different `tenantId` are **not equivalent**. Likewise, `enrollment_summary` and `salary_detail` must not share a policy merely because both have kind `report_dataset`.

### Which attributes can be trusted?

| Value | Source to use | What not to do |
| --- | --- | --- |
| Subject ID, role, membership | Verified session/token and backend membership data | Trust `userId`/`role` in request body |
| Active tenant | Verified routing/tenant context plus membership rights | Trust `X-Tenant-Id` as proof of tenant membership |
| Dataset name and sensitivity | Server-managed data catalog | Let clients change `classification` to `public` |
| Resource parent/owner | Server-controlled repository/data | Use client-passed `ownerId` as basis for authorization |
| From/to date filters | Normalized and range-validated input | Concatenate into SQL or allow arbitrary filtering across all tenants |

For an anonymous subject, there is no authenticated role or membership from which to derive rights. A logical resource allowing public access still requires explicit policies by action and scope, such as a filtered public catalog; internal datasets should typically deny by default.

## 5. Parent resources, creation scope, and object-level permissions

For an existing resource, we usually check directly:

```text
authorize(An, course:update, course-42, context)
```

But when a user wants to **create** a course, `course-43` does not exist yet to look up an owner or ID. Check `course:create` on the **collection or parent resource**:

```text
authorize(
  subject = An,
  action = course:create,
  resource = course_collection(tenant-A, department-3),
  context = { requestedVisibility: "private" }
)
```

The server must verify that `department-3` actually belongs to tenant A and that An is allowed to create courses there. When persisting, the system assigns `tenantId` and `ownerId` from verified data rather than using those fields unconditionally from the payload.

**Permission to create an object does not automatically entail permission to edit, publish, share, or delete the newly created object.** Subsequent actions require policies appropriate to the concrete existing resource. If creation allows setting `visibility=public` or specifying a different `ownerId`, that may require an additional action or authorization condition.

### Should operations be authorized on a collection rather than per item?

Being permitted `document:list` on a collection only means querying **a policy-compliant subset**. You cannot infer `document:read` across all elements, especially when a tenant contains documents from multiple owners.

Example:

```text
collection resource = documents(tenant-A)
list action         = document:list

actual result = documents in tenant-A
              AND (public OR owner == subject.id OR shared_with_subject)
```

Separate **permission to invoke the listing feature** from **permission to include each object in results**. With thousands of objects, translate this policy into a consistent, tested query filter instead of loading everything and filtering in client code.

## 6. Virtual resources in RBAC, ABAC, and multi-tenancy

Suppose the system has three roles per tenant:

| Role | Actions that may be granted | Mandatory constraints |
| --- | --- | --- |
| `viewer` | `dashboard:view` | Only dashboards/metrics published for tenant members |
| `analyst` | `report:preview`, `report:export` | Permitted datasets belonging to their tenant, valid fields/data groups |
| `tenant_admin` | `report:manage` | Only datasets and jobs of the administered tenant; permissions never cross tenants |

RBAC answers which role may request an action. **ABAC** evaluates additional attributes: dataset name, classification level, date range, requested action, MFA requirement, or approval status. For resources that already have IDs, **object-level permissions** and owner/sharing relationships can also apply.

A conceptual policy expression:

```text
Permit subject report:export dataset when:
  subject.kind == "authenticated"
  AND subject belongs to dataset.tenantId
  AND subject has role "analyst" in that tenant
  AND dataset.name == "enrollment_summary"
  AND dataset.classification == "internal"
  AND request.dateRange is within allowed bounds

Otherwise: Deny
```

This is an **illustrative rule**, not a default for all products. More sensitive reports may require approvals, MFA, field-level rights, or permissions on specific object sets.

### Tenant boundaries must exist in both decision and data query

Suppose an analyst in tenant A receives `Permit` to export the enrollment report. If the job's SQL lacks `WHERE tenant_id = 'tenant-A'`, the report can still include tenant B data. In that case:

- The PDP correctly evaluated permissions on the **tenant A virtual resource**.
- The PEP allowed the **export action** per the decision.
- The **underlying data access path had the wrong scope**, so results still leaked.

Therefore, for data-derived virtual resources, policies must be translated into query predicates, field selections, and record scopes. Database row-level security can be added for defense in depth, but never rely on a UI filter or client-declared tenant parameter.

## 7. Access control workflow for logical resources

```mermaid
flowchart TD
    A[Client requests creating or reading logical data] --> B[Server authenticates subject and tenant context]
    B --> C[Normalize action and construct virtual resource]
    C --> D[PDP: evaluate RBAC and ABAC policies]
    D -->|Deny, unknown, or error| E[PEP denies and writes audit]
    D -->|Permit| F[PEP applies scope constraints to query/job]
    F --> G[Read exact permitted records and fields]
    G --> H[Generate result or file with separate download permissions]
    H --> I[Record outcome and audit]
```

In this architecture:

- **PDP (Policy Decision Point):** determines whether the subject may perform the action on that logical resource.
- **PEP (Policy Enforcement Point):** blocks unauthorized requests and ensures data operations obey granted constraints.
- **PIP (Policy Information Point):** supplies memberships, dataset catalogs, sensitivity levels, owners, states, and actual attributes from trusted sources.
- **PAP (Policy Administration Point):** manages policies, versions, approval workflows, scope limits, and revocation rules.

Four separate physical services are unnecessary. In a small application, these can be functions, tables, and middleware inside a single backend. What matters is that **authorization decisions cannot be bypassed** via other endpoints, GraphQL resolvers, background jobs, or file download paths.

## 8. TypeScript example: authorizing export of a non-existent report

This example assumes an API exporting the active tenant's enrollment summary report. Clients may only choose the date range and format; **dataset kind and classification are determined by the server**.

```ts
type Subject =
  | { kind: "anonymous" }
  | {
      kind: "authenticated";
      userId: string;
      tenantId: string; // Tenant context with verified membership.
      roles: ReadonlySet<"viewer" | "analyst" | "tenant_admin">;
    };

type VirtualReportResource = {
  kind: "report_dataset";
  name: "enrollment_summary";
  tenantId: string;
  scope: "tenant";
  classification: "internal";
};

type ExportContext = {
  dateRangeDays: number;
  mfaVerified: boolean;
};

type Decision = "Permit" | "Deny";

// PDP: decide permissions for the logical dataset.
function canExport(
  subject: Subject,
  resource: VirtualReportResource,
  context: ExportContext,
): Decision {
  if (subject.kind !== "authenticated") return "Deny";
  if (subject.tenantId !== resource.tenantId) return "Deny";
  if (resource.name !== "enrollment_summary") return "Deny";
  if (resource.classification !== "internal") return "Deny";
  if (context.dateRangeDays <= 0 || context.dateRangeDays > 366) {
    return "Deny";
  }

  const hasRole =
    subject.roles.has("analyst") ||
    subject.roles.has("tenant_admin");
  if (!hasRole) return "Deny";

  // Assume this is a security requirement of the system.
  if (!context.mfaVerified) return "Deny";
  return "Permit";
}

// PEP: handler receives authentication and tenant from trusted middleware.
async function requestEnrollmentExport(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedSubject;
  const tenantId = req.trustedTenantContext.tenantId;
  const range = parseAndValidateDateRange(req.body.from, req.body.to);

  if (!range || !["csv", "xlsx"].includes(req.body.format)) {
    return res.sendStatus(400);
  }

  const resource: VirtualReportResource = {
    kind: "report_dataset",
    name: "enrollment_summary",
    tenantId,
    scope: "tenant",
    classification: "internal",
  };
  const context: ExportContext = {
    dateRangeDays: range.days,
    mfaVerified: req.securityContext.mfaVerified,
  };

  if (canExport(subject, resource, context) !== "Permit") {
    await auditExportDecision(req, resource, "Deny");
    return res.sendStatus(403);
  }

  // Job receives verified scope, not tenantId from body.
  const job = await exportQueue.enqueue({
    dataset: resource.name,
    tenantId: resource.tenantId,
    requestedBy: subject.kind === "authenticated"
      ? subject.userId : null,
    from: range.from,
    to: range.to,
    format: req.body.format,
    allowedColumns: ["course_id", "enrolled_count"],
  });

  await auditExportDecision(req, resource, "Permit");
  return res.status(202).json({ jobId: job.id });
}
```

`RequestContext`, `ResponseContext`, `parseAndValidateDateRange`, `auditExportDecision`, and `exportQueue.enqueue` are illustrative interfaces to be implemented appropriately for your system. The snippet focuses on separating **authorization decisions on a logical resource** from **enforcement when creating a job**.

### Work is not finished at the enqueue step

A job may run minutes later, by which time the requester's permissions may have been revoked or tenant scope changed. Depending on business requirements, the worker must:

1. Re-verify authorization validity or use a time-limited, scope-controlled decision/delegation instead of treating every queued job as unconditionally trusted.
2. Query only permitted tables, filtering by **verified tenant**, valid date range, and granted columns; use parameterization instead of SQL string concatenation.
3. Prevent a service account with cross-tenant read access from becoming a “bypass” for under-privileged users (*confused deputy*).
4. Bind the output file to the tenant, requester/sharing scope, and retention lifetime; separately check the `report:download` action on every download.
5. Handle data or policy changes occurring mid-execution (such as permission revocation) according to defined consistency rules.

A scope-constrained query illustrating the data layer:

```sql
SELECT course_id, COUNT(*) AS enrolled_count
FROM enrollments
WHERE tenant_id = :authorized_tenant_id
  AND enrolled_at >= :from_time
  AND enrolled_at < :to_exclusive_time
GROUP BY course_id;
```

Placeholders must be passed as parameters via the driver/query builder. `:authorized_tenant_id` must not come directly from the client body. SQL must also respect row/column permissions if the dataset contains restricted data where tenant-scoping alone is insufficient.

## 9. Boundary between virtual resources and generated files/objects

Trace a complete operation sequence:

| Stage | Protected resource | Action | Checkpoint |
| --- | --- | --- | --- |
| User requests export | Logical dataset `enrollment_summary@tenant-A` | `report:export` | Export initiation API |
| Job queries data | Tenant A enrollment rows/columns | `enrollment:read_for_report` or equivalent scope check | Worker and query layer |
| Job creates CSV file | New file/job result with owner, tenant, and TTL | `report:store_result` per service rights | Storage/job worker |
| User downloads file | Existing file `export-123` | `report:download` | Download API/storage gateway |
| User shares file | File `export-123` | `report:share` | Share API; not automatically inherited |

Action names in the table are design examples. It is not necessary to invoke a policy engine on every row, but **each step needs reliable permission constraints**.

Note especially: output files may retain sensitive contents longer than expected. Tokenized download links, object storage URLs, CDN caches, or shared buckets must enforce scope, expiration, and revocation by design. You cannot infer from “the job was validly initiated” that “anyone who knows the URL may download the file”.

## 10. Common security mistakes

### 10.1. One shared virtual resource for all tenants

Policy checks only `report:export` on resource `report` without `tenantId`. A tenant A analyst swaps a parameter to tenant B and exports data. Attach tenant to the logical resource, verify membership, and constrain queries on the server.

### 10.2. Allowing list while returning all data

`document:list` receives `Permit`, and the handler runs `SELECT * FROM documents`. Results include private documents and documents from other tenants. Filter the result set by per-object authorization conditions or equivalent data-layer logic.

### 10.3. Creating without checking parent resource

The server lets any logged-in user call `POST /departments/{id}/courses`. A user guesses a `departmentId` from another tenant and creates records there. Check `course:create` against the specific collection/parent and assign a trusted `tenantId` when saving.

### 10.4. Trusting client-asserted attributes

The request sends `{"dataset":"salary_detail","classification":"public","tenantId":"B"}`. If the server uses these values directly for decisions, callers can spoof a lower-sensitivity resource. Dataset catalogs, classifications, and tenants must be verified or reconstructed by the server.

### 10.5. Checking permissions only when starting a job

A worker has cross-tenant read privileges, takes arbitrary queries from the job payload, or exposes download URLs without checking ownership. Job queues and storage become privilege escalation paths. Pass verified scopes, constrain worker privileges, design revocation handling, and protect output files.

### 10.6. Conflating dashboard view permission with raw data permission

A user is allowed to see only total student counts, yet a drill-down API returns student names, emails, and grades. `dashboard:view` does not automatically grant `student:read`. Separate actions, data fields, and drill-down paths; enforce permissions matching the sensitivity of returned data.

### 10.7. Checking on the frontend instead of the backend

The UI hides the CSV export button, yet the API still accepts `POST /exports` when called directly. UIs can use authorization to render features, but **the PEP must reside on the server execution path**.

### 10.8. Ignoring policy errors or caching decisions too long

A logical resource failing to match a policy or missing required attributes must follow a fail-safe deny rule. Caching decisions solely by `dataset` while omitting `subject` or `tenant` in the cache key can reuse `Permit` out of scope. Design cache keys and permission revocation validity explicitly.

## 11. Policy governance and auditing

Because virtual resources often do not appear directly in primary data tables, **the catalog of logical resources and actions** requires explicit documentation, versioning, and owner review:

| Information to govern | Example |
| --- | --- |
| Resource kind | `report_dataset` |
| Resource name | `enrollment_summary` |
| Scope | Tenant, department, or designated object set |
| Supported actions | `report:preview`, `report:export`, `report:download` |
| Policy | Same-tenant analyst, matching dataset, MFA condition |
| Attribute sources | Membership, data catalog, classification |
| Enforcement points | Export API, worker, query builder, download API |
| Auditable outcomes | Decision, job status, exported row count, created/downloaded files |

A decision log may look like:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "report:export",
  "resourceKind": "report_dataset",
  "resourceName": "enrollment_summary",
  "decision": "permit",
  "policyVersion": "v5",
  "traceId": "req-123",
  "jobId": "export-123"
}
```

This is illustrative data. **A `permit` decision does not equate to job completion**: log execution events separately (success, error, revocation, download), linked by trace ID. Limit sensitive data in audit logs; avoid logging download tokens, passwords, personal lists, or full report contents.

When policies change, review where virtual resources are constructed, data-filtering rules, queued jobs, result caches, and retention lifetimes of older files. A new policy helps little if old data-download paths remain open.

## 12. Testing decisions and enforcement

For the tenant A `enrollment_summary` export policy in section 6:

| Subject | Action | Virtual resource/context | Expected |
| --- | --- | --- | --- |
| Tenant A analyst, valid MFA | `report:export` | Tenant A `enrollment_summary` dataset, 30-day range | `Permit` |
| Tenant A viewer | `report:export` | Tenant A dataset, 30-day range | `Deny` |
| Tenant A analyst | `report:export` | Tenant B dataset, 30-day range | `Deny` |
| Tenant A analyst, no MFA | `report:export` | Tenant A dataset, 30-day range | `Deny` under example policy |
| Tenant A analyst | `report:export` | Tenant A `salary_detail` dataset | `Deny` |
| Anonymous | `report:export` | Tenant A dataset | `Deny` |
| Tenant A analyst | `report:export` | Date range exceeding allowed limit | `Deny` |
| Tenant A analyst | `report:download` | File owned by another user or tenant B | `Deny` unless proper share permission exists |

### Testing the decision layer (PDP)

Call `canExport` across varying subjects, actions/resources, and contexts. Test deny-by-default when attributes are missing, tenant mismatches, roles do not qualify, datasets fall outside the catalog, or the policy engine errors. Add cases where permissions change, especially membership revocation.

### Integration testing on the server (PEP)

Send real HTTP requests with sessions of different roles, try swapping `tenantId` in body/headers, change `dataset` to a confidential source, exceed date range limits, and call the API as an anonymous subject. Confirm **no unauthorized jobs are created** and no data is returned.

For valid jobs, additionally verify:

1. Queries contain only tenant A rows and allowed columns; zero tenant B rows.
2. Permission to create an export does not automatically allow downloading others' files.
3. Jobs with tampered payloads or run via broad service accounts still preserve tenant and dataset constraints.
4. Permissions revoked before job execution or before download are handled according to policy.
5. Temp files, caches, and download URLs do not leak reports after expiration.

A test specification can be written as:

```text
Given: analyst u-17 in tenant A, MFA verified; tenant A dataset has 8 records
       and tenant B has 5 records
When:  u-17 requests report:export(enrollment_summary@tenant-A)
Then:  only a job for tenant A is created
And:   output contains only permitted records and columns of tenant A

Given: analyst u-17 in tenant A
When:  u-17 sends tenantId=B in request body
Then:  API does not use B as the granted scope
And:   does not read or generate a report for tenant B

Given: viewer belonging to tenant A
When:  viewer calls the export creation API directly
Then:  denied
And:   no new job or report file exists

Given: an export file belonging to tenant B
When:  u-17 in tenant A guesses exportId and attempts download
Then:  denied or resource hidden
And:   zero bytes of that file are returned
```

Do not test only `403` or `404` status codes; verify **job state, data queries, output files, and side effects**. For collections and dashboards, add tests ensuring totals/counters do not inadvertently disclose out-of-scope data.

## 13. Hands-on exercise

A multi-tenant training platform needs to add features:

- Instructors create a new course under a department.
- Academic staff view a dashboard of progress statistics by course.
- Analysts export enrollment lists as CSV.
- Managers re-download previously generated report files.

Perform four steps:

1. For each feature, state **subject, action, resource, context**. Specify which cases require a virtual resource (e.g., department collection, dashboard dataset) and which use an existing resource (an export file with an ID).
2. Build a tenant-scoped RBAC/ABAC policy table for `course:create`, `dashboard:view`, `report:export`, and `report:download`. Do not collapse all four actions into one generic `manage` permission.
3. Map server-side enforcement points and how scope propagates down to queries/background jobs; define who may download generated files.
4. Write adversarial test cases: swap `departmentId`, change tenant in body, swap dataset, guess file ID, attempt download after permissions are revoked. For each case, verify actual data and side effects.

**Self-assessment question:** A `tenant_admin` of A is authorized to create a report, yet the job accidentally queries tenant B as well. Where is the bug? Permitting report creation on tenant A's virtual resource may be correct; **the query execution path failed to apply the tenant constraint**, leaving the system's access control insecure.

## Key takeaways

**A virtual resource is a logical object used in authorization decisions even when no physical record or ID exists beforehand.** It helps model permissions for creation, listing, aggregation, and data export. Explicitly define **resource kind, tenant scope, dataset/parent, trusted attributes, action, and context**; then enforce the decision on the server alongside row/column filters, background job permissions, and access controls for generated resources. RBAC, ABAC, object-level permissions, policy governance, auditing, and testing must protect both the **logical object** and the **actual underlying data**.
