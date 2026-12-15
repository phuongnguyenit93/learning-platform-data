# Report authorization: controlling access to and usage of reports

## 1. Background and learning objectives

Within the **Data access** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, *report authorization* is the process of deciding which reports a subject may **view, run, download, share, or administer**, while also deciding **which data inside the report is permitted to appear**. It is part of server-side and data-access-layer authorization, applying the concepts of subject, action, resource, and context.

Example: a multi-tenant sales SaaS system. A **Revenue by Department** report may be shared with the entire sales organization, yet a team lead may only view revenue for their own department; staff may view aggregated numbers without exporting customer records; report content admins may edit charts without necessarily holding permission to read sensitive fields.

After this lesson, learners will be able to:

1. Distinguish permissions on **report definitions**, **source datasets**, **generated results**, and **export artifacts**.
2. Build policies combining RBAC, ABAC, object-level permissions, and tenant boundaries.
3. Enforce permission checks before querying, inside queries, and at result-access endpoints.
4. Design secure flows for file exports, scheduled runs, sharing, and caching.
5. Test data exposure scenarios across report IDs, filters, drill-downs, exports, background jobs, and file download links.

## 2. A report is a collection of resources, not just a chart page

A reporting feature typically spans multiple resources with distinct lifecycles and sensitivity levels:

| Resource | Examples | Authorization question |
| --- | --- | --- |
| **Report definition** | Name, description, charts, filter config, data sources | Who may view metadata, edit definitions, delete, share? |
| **Dataset / query source** | Orders table, HR table, data warehouse | Which sources, rows, and columns may the subject query? |
| **Report run** | Execution #829 with November filters | Who may create the job, view status, or view run results? |
| **Result / snapshot** | Chart JSON, aggregated data tables | Which tenant and data scope do the results belong to? Still valid if permissions change? |
| **Export artifact** | CSV, XLSX, PDF, files stored in object storage | Who may request exports, receive links, and download files? |
| **Schedule / subscription** | Runs Mondays at 08:00, sends to recipients | Who may create schedules, under which identity do they run, and who may receive them? |

Permission to open the **Reports** page does not imply viewing every report; permission to view a definition does not automatically grant reading all source data. A report may display aggregated metrics without allowing access to the underlying list of individual customers.

### Four components of an authorization decision

Suppose Alice requests to download a report:

| Component | Illustrative value |
| --- | --- |
| **Subject** | Alice, tenant A, role Sales Manager, department D1 |
| **Action** | report:export |
| **Resource** | Report R17, tenant A, dataset sales, classification internal |
| **Context** | CSV export request, November reporting period, selected columns and filters |

The decision can be stated as:

**Permit** if and only if Alice is allowed to access R17, allowed to run the report, holds export permission, holds permissions on the sales dataset, and exported data lies within the rows/columns Alice may read. If any mandatory condition fails, the system **denies**.

In a multi-tenant system, the tenant check is an independent mandatory gate; broad permissions in tenant A never grant access to tenant B.

## 3. Designing the action set and resource scope

Never lump all operations into a single coarse permission like **report:access**. A granular action set makes checking and auditing far clearer:

| Action | Purpose | Extra checks typically required |
| --- | --- | --- |
| **report:list** | List reports the user may know exist | Filter list directly in query by tenant and object permissions |
| **report:view** | View definition, configuration, allowed metadata | Per-report permission, hide sensitive metadata |
| **report:run** | Execute query, view filtered data | Dataset read permission, row scope, column scope, filters |
| **report:drilldown** | Navigate from aggregate to detailed rows | Recheck object and row/column permissions for detail records |
| **report:export** | Generate or download results as a file | Must have both run and export permissions; format may be restricted |
| **report:create / edit / delete** | Create and manage report definitions | Functional permission, ownership/ACL; does not raise data privileges |
| **report:share** | Grant access to others | Sharer holds share permission; recipient lies within valid scope |
| **report:schedule** | Create scheduled runs or recurring deliveries | Schedule permission, recipient limits, recheck at execution |
| **report:manage-access** | Modify ACLs or policy settings | Separate authorization for sensitive administrative actions |

Action names in the table are design suggestions. Production systems may use different names, yet every action must be checked on the backend at the corresponding endpoint, job, or data access method.

### RBAC, ABAC, and object-level authorization

- **RBAC** answers who generally holds which groups of operations: Viewer views; Analyst runs; Exporter exports; Report Admin manages definitions.
- **Object-level permissions (ACL)** answer who may act on *specific report R17*: owner, directly shared users, shared groups.
- **ABAC** adds attributes of subject, report, and context: tenant, department, classification level, purpose, time, action type, assigned scope.
- **Data-level authorization** determines which records and columns the subject may view; enforced via query row filters and column/field policies.

For example, an Analyst shared on R17 is still denied if R17 touches another tenant's data or includes salary columns they are forbidden to read. Systems must never assume a Report Admin is also a Data Admin.

## 4. Secure report request processing flow

~~~mermaid
flowchart TD
    A[Receive request to view or run report] --> B[Authenticate subject]
    B --> C[Load report within tenant scope]
    C --> D{Allowed to operate on report?}
    D -- No --> X[Deny and write audit]
    D -- Yes --> E{Allowed to read dataset and columns?}
    E -- No --> X
    E -- Yes --> F[Compute row scope and validate filters]
    F --> G{Scope valid?}
    G -- No --> X
    G -- Yes --> H[Query with tenant and scope bindings]
    H --> I[Produce results bound to subject and scope]
    I --> J{View directly or export?}
    J -- View --> K[Return authorized portion of results]
    J -- Export --> L[Check export permission and issue file safely]
~~~

All steps above belong on the **server**. The UI may hide the Export button for convenience, yet hiding UI buttons never replaces API permission checks.

A common architecture separates:

1. **Policy decision**: decides Permit/Deny and returns the valid data scope.
2. **Policy enforcement**: backend, query builder, and storage layer enforce that scope.
3. **Audit**: logs decisions and significant actions for traceability.

Default to **deny** if identity is missing, policy cannot be loaded, tenant cannot be established, or data scope cannot be computed. Never assume authorization errors can be skipped to keep the system running.

## 5. Computing data scope before querying

Suppose report R17 is configured for two departments **D1, D2**, while Alice may only view **D1**. Effective scope must be the **intersection** of scopes:

~~~text
Effective data scope
  = Scope subject is permitted to read
  ∩ Scope permitted by the report
  ∩ Constraints from tenant and dataset policy
~~~

User-submitted filters (e.g., selecting department D2, changing dates, sorting) may only narrow the granted scope; they must never widen it beyond granted bounds. If the intersection is empty, return a denial or empty result per API contract, and never drop the filter condition.

Simplified application-layer TypeScript example:

~~~typescript
type Principal = {
  id: string;
  tenantId: string;
  permissions: Set<string>;
  departmentIds: string[];
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedWithUserIds: string[];
  allowedDepartmentIds: string[];
  allowedColumns: string[];
  datasetKey: "sales";
};

type AuthorizedScope = {
  tenantId: string;
  departmentIds: string[];
  columns: string[];
};

function deny(): never {
  throw new Error("FORBIDDEN");
}

function authorizeReportData(
  actor: Principal,
  report: Report,
  requestedColumns: string[],
  operation: "run" | "export"
): AuthorizedScope {
  // Check tenant and object permissions before querying data.
  if (actor.tenantId !== report.tenantId) deny();
  const isGranted =
    actor.id === report.ownerId ||
    report.sharedWithUserIds.includes(actor.id);
  if (!isGranted) deny();

  // Export permission is additive and does not replace run permission.
  if (!actor.permissions.has("report:run")) deny();
  if (
    operation === "export" &&
    !actor.permissions.has("report:export")
  ) deny();
  if (!actor.permissions.has("dataset:sales:read")) deny();

  const effectiveDepartments = actor.departmentIds.filter(
    (id) => report.allowedDepartmentIds.includes(id)
  );
  if (effectiveDepartments.length === 0) deny();

  // Allow only columns in the report's allowlist.
  const sensitiveColumns = new Set(["customer_email", "phone"]);
  if (requestedColumns.length === 0) deny();
  for (const column of requestedColumns) {
    if (!report.allowedColumns.includes(column)) deny();
    if (
      sensitiveColumns.has(column) &&
      !actor.permissions.has("dataset:sales:sensitive:read")
    ) deny();
  }

  return {
    tenantId: actor.tenantId,
    departmentIds: effectiveDepartments,
    columns: requestedColumns
  };
}
~~~

**Example limitations:** this illustrates a partial policy, not a complete authorization system. In production, data permissions may come from groups, hierarchical departments, delegated access, or a policy engine; evaluate policies from authoritative sources. Never take permission lists or tenants from client-submitted JSON. Nor should the code above build SQL by concatenating client column names: queried columns must map through safe server-defined SQL expressions.

### Applying scope in SQL

Suppose a daily revenue query runs over an orders table:

~~~sql
SELECT
    date_trunc('day', created_at) AS day,
    SUM(total_amount) AS revenue
FROM sales_orders
WHERE tenant_id = $1
  AND department_id = ANY($2::uuid[])
  AND created_at >= $3
  AND created_at < $4
GROUP BY 1
ORDER BY 1;
~~~

The backend binds **$1** from the verified tenant, **$2** from the department list computed by the policy engine, and **$3–$4** from validated time filters. Use parameter binding instead of interpolating user strings into SQL. If the department list is empty, stop before querying. Never use logic like "if list is empty, omit the department condition."

Tenant, row, and column conditions must apply **before aggregation**. Summing revenue across the whole tenant first and filtering by department afterward mixes unauthorized department figures into totals.

Where appropriate, use database **Row-Level Security (RLS)** as an extra defense layer. RLS must receive trusted tenant and scope from the backend per transaction; verify context propagation through connection pools, DB role privileges, and background jobs. RLS does not replace report, export, and sharing permission checks.

## 6. Handling metadata, filtering, grouping, and drill-down

Several leaks happen even when SQL filters rows:

| Access path | Scenario | Control |
| --- | --- | --- |
| **List/Search** | API returns names of another tenant's reports | Filter by tenant and ACL directly in list query |
| **Metadata** | Description or config exposes sensitive table/column names | Check view permission before returning metadata; restrict returned fields |
| **Filter values** | Dropdown suggests customer names outside scope | Apply the exact same row scope to suggestion and count APIs |
| **Grouping** | User groups by a forbidden field to infer attributes | Allowlist columns usable for grouping, sorting, and filtering per policy |
| **Drill-down** | Clicking aggregate metrics opens detailed order rows | Recheck detail permissions; viewing aggregates does not imply viewing individual rows |
| **Cross-report link** | Jumping from R17 to R18 via URL `reportId` | Require independent authorization for R18 and its datasets |
| **Aggregate inference** | Single-record group exposes personal info via total | Consider group-size thresholds, small-cell suppression, and dedicated sensitive-data policies |

Group-size thresholds reduce some inference risks, yet do not guarantee anonymity; users can sometimes compare overlapping filters or consecutive runs to deduce residual values. For sensitive data, evaluate multi-query inference risks, rate-limit/restrict queries, or apply suitable privacy techniques.

## 7. Exporting reports and protecting output files

Exports carry higher risk than interactive viewing because files can be saved, shared outside the system, or contain far more records than a UI page.

Recommended flow:

1. Receive export request with report ID, format, filters, and field list.
2. Authenticate subject; check **report:run**, **report:export**, report ACL, and data permissions.
3. Create job with **tenantId**, **requesterId**, reportId, resolved data scope, policy version, and expiration.
4. Background worker re-verifies permissions before reading data and generating the file; enforces exact scope in queries.
5. Store artifact in controlled private storage with owner/tenant/scope and TTL.
6. When the user requests download, API rechecks download permission and job status, then delivers via a safe mechanism (e.g., short-TTL signed link).
7. Write audit entries for creation, completion, downloads, and denials.

**Never treat a file URL as sufficient proof of download permission.** If object storage uses signed URLs, keep URLs short-lived and out of logs. Predictable paths like `/exports/829.csv` must not be publicly accessible. Files should be purged per retention policy; revoking app permissions cannot claw back copies already downloaded.

A classic bug is a download endpoint checking only whether the job exists:

~~~http
GET /api/reports/r17/exports/e829/download
~~~

The server must bind **e829** to the exact report, tenant, and authorized downloader, rather than trusting that permissions were checked at job creation. If sharing output files is supported, sharing scope must be granted explicitly and never exceed the recipient's own data scope.

## 8. Background jobs, schedules, and report recipients

When a report runs on a schedule, the original HTTP request may have ended, access tokens expired, and user permissions changed. Job workers often use service accounts with broad DB rights, creating risk of bypassing the requester's boundaries.

Clearly define the **run-as identity**: whether the job runs under the scheduler's permissions, a tightly scoped delegated service identity, or a predefined product policy. Regardless, the system must explain **who is accountable**, **which scope applies**, and **why the job is permitted to run**.

- **Schedule creation**: verify the creator holds schedule, run, and dataset permissions; validate frequency, scope, and recipients.
- **At execution time**: recheck live permissions and active policies, especially after staff transfer departments or lose access; never rely solely on a months-old decision.
- **Result delivery**: every recipient must hold appropriate authorization. One user's access to a report does not mean everyone on an email list may view the data inside the attached file.
- **Recipient list changes**: check share/subscription permissions and audit them. If the delivery channel lacks access controls, prefer sending a notification with a login-gated link rather than attaching sensitive data.
- **Retries / dead-letter queues**: retries must enforce the same safety boundaries or re-evaluate; never skip checks merely because a job is "internal."

Background jobs may use a service account to **execute** queries, yet the service account must never justify bypassing policies binding the requester and recipients.

## 9. Caches and snapshots must carry authorization context

A cache key consisting solely of **reportId + filter** can leak data. Alice (with access to D1) runs R17 first; Bob (with access to D2) runs the same report with the same date filter. If both hit the same cache entry, Bob could receive D1's data.

When caching user-scoped results, keys or partitioning must distinguish at least:

~~~text
tenantId
reportId + reportVersion
normalizedFilters + selectedColumns
effectiveDataScopeFingerprint
policyVersion / relevant authorization context
~~~

Never put raw sensitive data into keys; use a stable fingerprint derived from the effective scope. Shared caches are safe only when subjects are proven to receive **the exact same authorized result**. For sensitive outputs, partition caches per user to reduce scope-confusion risk.

When policies, share permissions, or report definitions change, invalidate caches, re-verify permissions, or use short TTLs. Old snapshots remain data-bearing resources: permission to view a snapshot must not persist indefinitely merely because the user held access when the snapshot was created.

## 10. API design and enforcement placement

Sample API for reporting:

| Endpoint | Mandatory checkpoints |
| --- | --- |
| **GET /api/reports** | report:list, tenant, object visibility |
| **GET /api/reports/:id** | report:view, tenant, ACL |
| **POST /api/reports/:id/runs** | report:run, dataset, data scope, filter and column policy |
| **GET /api/report-runs/:runId** | Tenant, run view permission, creator or ACL, result state |
| **POST /api/reports/:id/exports** | report:run + report:export, dataset, scope |
| **GET /api/exports/:exportId/download** | Tenant, report/artifact ACL, live download permission |
| **POST /api/reports/:id/shares** | report:share, tenant boundary, recipient scope |
| **POST /api/reports/:id/schedules** | report:schedule, run-as policy, recipient limits |

Recommended enforcement structure:

- **Middleware** verifies tokens, constructs a trusted principal, and resolves request tenant from authenticated sources.
- **Report service** loads reports within tenant scope, checking per-object and per-action permissions.
- **Query/data access layer** enforces row scope, column scope, and server-controlled query constraints.
- **Job/Export/Download service** re-verifies permissions on every output resource.
- **Audit service** records actor, tenant, action, resource ID, decision, coded reason, correlation ID, policy version, and timestamp; avoids storing sensitive data values or tokens.

In microservice architectures, internal callers must pass verifiable authorization context. Never let a frontend request attach role/tenant headers that downstream services blindly trust. Establish consistent enforcement points so one API does not guard while another forgets.

When denying access, **403 Forbidden** may suit cases where the user may know the resource exists; **404 Not Found** is common to avoid disclosing reports outside the tenant or ACL. Either way, the backend must deny access and audit properly; never rely on HTTP status codes for security.

## 11. Common mistakes and fixes

**Mistake 1 — Checking role only, skipping report ID.** Staff with `report:run` swap the URL ID and view another department's report. This is object-level broken authorization, often called BOLA/IDOR. Fix: check tenant and ACL on the report ID after loading the object, plus dataset permissions.

**Mistake 2 — Protecting the screen while forgetting the export API.** Users do not see the Export button yet call the API directly. Fix: every route and worker must perform its own permission check.

**Mistake 3 — Running SQL with unrestricted service account rights.** Backend verifies the user can run reports, then runs SQL without tenant/scope conditions. Fix: construct queries from the authorized scope, enforce constraints in data access, and consider RLS as an extra guard.

**Mistake 4 — Treating client-sent filters as permissions.** Client passes `departmentIds` covering the whole tenant. Fix: compute allowed `departmentIds` on the server; user filters only narrow scope.

**Mistake 5 — Safe aggregate report, unsafe drill-down.** User sees monthly totals and opens detailed sensitive orders. Fix: check drill-down permissions and column/row policies separately.

**Mistake 6 — Caches and exports reusing results across scopes.** Data run by Alice is returned to Bob. Fix: bind results to tenant, effective scope, artifact view rights, and policy version; recheck before serving.

**Mistake 7 — Schedules do not update when permissions are revoked.** Departed employees continue receiving scheduled reports. Fix: re-evaluate permissions at run time and delivery time; cancel or pause invalid schedules.

**Mistake 8 — Sharing a report interpreted as transferring all data permissions.** Recipients view data beyond their own scope. Fix: report-definition permissions and data permissions must be **intersected**, never expanded to the sharer's broader scope.

## 12. Applied exercise: governing multi-tenant revenue reports

**Prompt.** System has tenants **T-A** and **T-B**. Report **R-SALES** belongs to T-A and is configured for departments D1 and D2. Alice belongs to T-A with `report:run` and `dataset:sales:read` on D1. Bob belongs to T-A with D2 only. Carol belongs to T-B as Report Admin. Alice may view R-SALES; Bob has not been shared on the report; Carol has no access to T-A.

Implement the report-run and CSV-export endpoints enforcing:

1. When Alice runs R-SALES, she receives only D1 data, even if the request sends `departmentIds = [D1, D2]`.
2. Without `report:export`, Alice's CSV request is denied; run permission does not grant export permission.
3. Bob cannot read R-SALES without object-level permission, even though Bob has dataset permission on D2.
4. Carol cannot read T-A's R-SALES merely by holding Report Admin in T-B.
5. After Bob is shared on R-SALES, Bob sees only D2; the report never grants Bob access to D1.
6. If Alice loses D1 access after creating an export job, the worker must recheck before running, and the download endpoint must verify live permissions.

### Minimum test matrix

| Scenario | Expected |
| --- | --- |
| Report ID from another tenant | Deny; leak no content or metadata |
| User has `report:run` but is not on report ACL | Deny |
| User on report ACL but lacks dataset read permission | Deny |
| User filters an out-of-scope department | No out-of-scope query; reject or apply valid intersection |
| User requests sensitive column without permission | Deny column/request per API contract |
| User has `run` but lacks `export` | Deny export |
| User downloads using someone else's `exportId` | Deny |
| Permissions revoked between job creation and execution | Produce no new results beyond live permissions |
| Two users with identical filters yet different data scopes | Neither receives the other's cache/snapshot |
| User opens drill-down on an unauthorized row | Deny |
| Scheduled run delivers report to unauthorized recipient | Do not send data to that recipient |

When writing automated tests, test at the **API and data-access integration level** with two tenants, multiple subjects, and distinct department datasets. Checking only whether a UI button is hidden will miss direct API access paths.

## 13. Production checklist

Before taking reporting features live, verify:

- [ ] Distinct actions defined for viewing, running, drill-down, exporting, sharing, scheduling, and administration.
- [ ] Every endpoint and job checks tenant, functional permissions, ACL, and dataset permissions.
- [ ] Queries read only server-computed rows and columns; filters never widen scope.
- [ ] Exports, downloads, snapshots, schedulers, and caches use the same verifiable authorization model.
- [ ] Policies for sensitive data, small groups, and aggregate inference are reviewed.
- [ ] Revocations take effect on queued jobs, new downloads, and live caches.
- [ ] Audits suffice to trace who accessed which resource, with which action, under which policy.
- [ ] Tests cover BOLA/IDOR, broken function-level authorization, and cross-tenant access.

**Core takeaway:** report authorization is a **multi-layer check on every action and piece of data**. Permission to open a report definition is not enough; every run, export, download, share, or automated execution must uphold server-verified tenant boundaries, object permissions, data permissions, and context.
