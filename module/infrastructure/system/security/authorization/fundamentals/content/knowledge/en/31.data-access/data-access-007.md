# Data export authorization

> **Chapter:** Data access  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — foundations of authorization by subject, action, resource, and context; practicing RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, auditing, and testing unauthorized access.

A user who has permission to **view** orders in the UI does not necessarily have permission to **export** all orders as a CSV. Viewing data usually occurs through a bounded query and an application-controlled interface. Once exported, a copy of the data can be saved on a device, shared, uploaded to another service, or outlive the login session. Therefore, **data export is an action requiring its own authorization decision across the entire lifecycle of the exported file**.

This lesson explains how to design secure data export authorization when an application has multiple tenants, row/column permissions, background jobs, and download paths.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish data read permission (`read`) from permissions to create, execute, download, and share an export (`export`).
2. Fully specify **subject, action, resource, and context** when evaluating export authorization.
3. Combine RBAC, ABAC, per-object permissions, and tenant, row, and field boundaries.
4. Place permission checks at the API, worker, and file download flow; handle permission revocation and asynchronous jobs.
5. Design auditing and tests to catch over-scoped exports, IDOR/BOLA, and cross-tenant leaks.

## 2. How does export permission differ from read permission?

Example: a sales representative may view orders in the Southern region, 50 rows at a time. If an export API lets them download 2 million orders across the entire company, they have exceeded their granted scope despite holding a valid login.

| Aspect | Viewing in the UI | Exporting data |
|---|---|---|
| Action | `orders:read` | `orders:export:create`, `orders:export:download` |
| Volume | Paginated and filtered on the server | Can contain thousands to millions of records |
| Returned data | Typically columns required by the screen | May include sensitive columns hidden on screen |
| Access timing | Within the current request session | Job creation, file generation, and download may occur at different times |
| Control | Server controls queries on every request | Downloaded copies can be used outside the system |
| Risk | Unauthorized access to a dataset | Bulk exfiltration, unauthorized sharing, or non-compliant retention |

Never infer `read = true` implies `export = true`. A policy may allow viewing records while denying export, or allow exporting a smaller set of columns than what can be viewed. Conversely, a user cannot use an `export` permission to bypass row or column limits that restrict them.

To avoid overly broad permissions, actions can be separated:

- `export:create`: request generation of an export.
- `export:execute`: worker allowed to run an approved job within a defined scope.
- `export:status`: view job status.
- `export:download`: retrieve the generated file.
- `export:share`: grant download permission to another subject, if supported by the product.
- `export:cancel`: stop a job or request file deletion.

Exact permission names depend on each system; the core point is that each action has server-side permission checks and clear boundaries.

## 3. Modeling the authorization decision

An export decision should answer **who** wants to **do what**, on **which resource**, in **which context**, and ultimately **what scope** may be exported.

| Component | Example in an order management system |
|---|---|
| **Subject** | `user_42`, belonging to `tenant_A`, role `sales_analyst`, active account status |
| **Action** | `orders:export:create` or `orders:export:download` |
| **Resource** | `orders` dataset, a saved report, job `export_731`, or output file |
| **Context** | Approved purpose, data classification, recent MFA, time, approval state |
| **Effective scope** | Tenant A, region `VN-SOUTH`, orders in allowed date range, columns `id/date/amount` |
| **Obligations** | Write audit log, row cap, encryption, file retention limit, watermark if required |

A safe decision is not merely `allow: true`; it must carry the scope and constraints that the query, file-generation, storage, and download layers enforce. There should be a Policy Decision Point (PDP) and Policy Enforcement Points (PEP) on the server.

### How do RBAC, ABAC, and object permissions work together?

- **RBAC:** only appropriate roles may request exports. For example, `viewer` only views, while `analyst` may export ordinary data.
- **ABAC:** evaluates user, data, and contextual attributes. For instance, `restricted` data requires fresh MFA and an approved purpose.
- **Object-level authorization:** a specific job can only be viewed/downloaded by its creator or someone granted valid sharing rights.
- **Tenant isolation:** tenant B's data cannot be exported via a tenant A account, even if the report or job ID is known.
- **Row/column-level authorization:** export scope is narrowed by region, department, record owner, classification labels, and allowed fields.

No role bypasses tenant or data classification by default. Even `tenant_admin` must respect tenant boundaries and sensitive-data policies.

### Example policy matrix

Assume an order-management application with ordinary and sensitive datasets. This is an **illustrative policy**, not a mandatory rule for all organizations.

| Role | View list | Export ordinary data | Export sensitive columns |
|---|---|---|---|
| `viewer` | Yes, within granted scope | No | No |
| `sales_analyst` | Yes, within granted regions | Yes, within granted regions | No |
| `data_steward` | Per assigned scope | Yes, with valid purpose | Only with approval and extra checks |
| `tenant_admin` | Within managed tenant | Per tenant policy | Not permitted by default |
| `security_auditor` | Only needed metadata/audits | Not permitted by default | Not permitted by default |

**Scenario:** An belongs to `tenant_A`, holds `sales_analyst`, and covers region `VN-SOUTH`. An requests exporting this quarter's orders with `order_id`, `created_at`, `amount`. The system may allow this if the date range and purpose are valid, exporting only tenant A orders in `VN-SOUTH`. If An adds column `customer_phone` or changes the region to `VN-NORTH`, the system must deny the out-of-scope portion; rejecting the whole request is easy to verify and prevents misunderstandings about file scope.

## 4. Checking permissions at every stage

An asynchronous export has at least three notable checkpoints: at request time, when the worker queries data, and when the user downloads the file.

```mermaid
flowchart TD
    U[User requests export] --> A[API authenticates subject]
    A --> B{Allowed to create export?}
    B -->|No| D[403 and audit denial]
    B -->|Yes| C[Save job, requested scope, and creator]
    C --> Q[Queue]
    Q --> W[Worker reloads subject and policy]
    W --> E{Still authorized and in scope?}
    E -->|No| X[Cancel or deny job, audit]
    E -->|Yes| F[Query per allowed tenant, rows, and columns]
    F --> G[Save file to private storage]
    G --> H[User requests download]
    H --> I{Allowed to download job and current data?}
    I -->|No| D
    I -->|Yes| J[Stream file or issue short-lived URL]
```

### 4.1. Export creation API

Example `POST /v1/exports` payload:

```json
{
  "datasetId": "orders",
  "columns": ["order_id", "created_at", "amount"],
  "filters": {
    "region": "VN-SOUTH",
    "from": "2026-07-01",
    "to": "2026-10-01"
  },
  "format": "csv",
  "purposeId": "approved_sales_report_15"
}
```

The server must:

1. Obtain `userId`, `tenantId`, roles, and trusted attributes from the authenticated session/token plus server data; never trust client-supplied `tenantId`, roles, or `isAdmin`.
2. Load the dataset/report by identifier within the **authenticated tenant scope**; reject if it does not exist or belongs to another tenant.
3. Call the authorization evaluator with action `export:create`, data classification, verified purpose, and relevant conditions.
4. Validate all requested columns, date ranges, regions, format, and quotas. The actual export scope must be the intersection of the requested scope and policy-permitted scope.
5. Persist the job with `creatorId`, `tenantId`, resource type, normalized request parameters, required policy metadata, and status `queued`; audit allow/deny.

Never accept raw SQL, arbitrary filter expressions, table names, or destination paths from clients. If flexible filters are needed, use a restricted filter language with allowlists and parameterization.

### 4.2. Worker execution

The worker is a process with technical privilege to read data, yet **must never treat that technical privilege as the user's business permission**. The worker must reload subject, tenant, policy, and object; verify the creator remains valid or that the job has a distinct, explicitly designed approval mechanism.

If permission was revoked after queueing, policy changed, the tenant was suspended, or a column was newly marked sensitive, the worker must deny/cancel the job or require re-evaluation under the new policy. A decision snapshot from job creation is for traceability only; it does not replace execution-time authorization.

The final query must enforce server-side filters **directly at the data access layer**. Never query the whole table and filter in export code, as that risks leaks in memory, logs, caches, or error paths. For large datasets, paginate via cursor/streaming under the same tenant and permission bindings, while enforcing row caps, cost limits, and timeouts.

### 4.3. Download or sharing

`GET /v1/exports/{exportId}/download` is a **new resource access**. The server must re-authenticate the downloader, check tenant, job permissions (creator or valid share), job status, file expiry, and corresponding data download permission.

Never assume someone knowing `exportId` or holding a file URL is authorized. Hard-to-guess IDs reduce brute-force scanning, but do not replace object-level authorization (IDOR/BOLA).

Files should be stored in a private bucket/container with server-generated storage keys that do not expose internal paths. Two common delivery patterns:

- **Stream via API:** The API checks permissions and streams content over an authenticated connection, supporting per-download control.
- **Temporary signed URL:** The API checks permissions and issues a short-lived URL scoped to the exact object. Signed URLs usually act like bearer tokens: anyone holding the URL can use it until expiration, and revoking app permissions may **not** immediately invalidate an already-issued URL. Use short TTLs, keep URLs out of logs/referrers, and retain the ability to revoke/delete files or keys when needed.

If sharing is supported, check `export:share` separately along with recipient, tenant, data scope, and expiration. Never grant access to sensitive data merely via an ordinary link-sharing action.

## 5. Example policy implementation and safe query

The TypeScript snippet below is **typed pseudocode** to clarify execution order. Infrastructure helpers like `loadUser`, `saveJob`, and `db.query` are illustrative interfaces that must be implemented in the real application.

```ts
type ExportRequest = {
  datasetId: string;
  columns: string[];
  regions: string[];
  from: string;
  to: string;
  purposeId: string;
};

type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  permissions: string[];
  allowedRegions: string[];
  mfaFresh: boolean;
};

type Dataset = {
  id: string;
  tenantId: string;
  classification: "internal" | "restricted";
};

const EXPORT_COLUMNS = ["order_id", "created_at", "amount"] as const;

function authorizeExportCreate(
  subject: Subject,
  dataset: Dataset,
  request: ExportRequest,
  purposeApproved: boolean
) {
  if (!subject.active || dataset.tenantId !== subject.tenantId)
    return { allow: false as const, reason: "tenant_or_account" };
  if (!subject.permissions.includes("orders:export:create"))
    return { allow: false as const, reason: "missing_permission" };
  if (!purposeApproved)
    return { allow: false as const, reason: "purpose_unapproved" };
  if (dataset.classification === "restricted" && !subject.mfaFresh)
    return { allow: false as const, reason: "additional_auth_required" };

  const columnsValid =
    request.columns.length > 0 &&
    request.columns.every(c => EXPORT_COLUMNS.includes(c as typeof EXPORT_COLUMNS[number]));
  const regionsValid =
    request.regions.length > 0 &&
    request.regions.every(r => subject.allowedRegions.includes(r));
  if (!columnsValid || !regionsValid)
    return { allow: false as const, reason: "scope_exceeded" };

  // Validate from/to, date span, job quota, and format on the server.
  return {
    allow: true as const,
    scope: {
      tenantId: subject.tenantId,
      regions: request.regions,
      columns: request.columns,
      maxRows: 100_000
    }
  };
}

async function createExport(authenticatedUserId: string, request: ExportRequest) {
  const subject = await loadUser(authenticatedUserId);
  // Look up dataset by subject's tenant, not client-supplied tenantId.
  const dataset = await loadDatasetInTenant(request.datasetId, subject.tenantId);
  if (!dataset) throw new HttpError(404, "Dataset not found");

  const purposeApproved = await verifyApprovedPurpose(subject, request.purposeId);
  const decision = authorizeExportCreate(subject, dataset, request, purposeApproved);
  if (!decision.allow) throw new HttpError(403, decision.reason);

  validateDateRangeAndQuota(request); // Server checks range and limits.
  return saveJob({
    creatorId: subject.id,
    tenantId: subject.tenantId,
    datasetId: dataset.id,
    requestedScope: decision.scope,
    requestedFilters: { from: request.from, to: request.to },
    status: "queued"
  });
}
```

To illustrate **enforcing scope at the database**, assume the worker has **re-evaluated** export permissions for the job creator's role and obtained the live scope. The PostgreSQL query below uses a fixed set of allowed columns:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE tenant_id = $1
  AND region = ANY($2::text[])
  AND created_at >= $3
  AND created_at < $4
ORDER BY created_at, order_id
LIMIT $5;
```

The parameters are respectively the server-verified `tenantId`, the region list **intersecting the request and live permissions**, start time, end time, and row limit (often querying one extra row to detect quota exceedance). If no regions remain allowed or requested columns violate policy, the worker must deny before querying.

Never concatenate column names or SQL conditions from client strings. When multiple columns may be exported, map each choice against a server-allowed column list. Validate time bounds and row caps at the source, rather than relying on `LIMIT` as the sole authorization mechanism. If data has per-object ACLs, include ACL conditions in the query or use appropriate row-level security.

Workers may use a service account to connect to the database; the service account is purely a **technical execution identity**. Business decisions and data filters must still bind to the job creator or an explicitly approved delegation.

## 6. Policy when permissions change while a job is running

Data exports introduce latency and are prone to *time of check/time of use* (TOCTOU) flaws:

1. 09:00 — An has export permission and creates a job; job is `queued`.
2. 09:01 — An administrator revokes An's export permission.
3. 09:02 — The worker starts processing; relying only on the 09:00 decision could generate the file contrary to the new policy.
4. 09:05 — An attempts to download the file. If the API only checks status `ready`, revocation has no effect.

An easily controlled default policy is to **re-evaluate permissions before querying and before downloading**. For long jobs, recheck per batch or rely on policy versions and revocation signals. If permissions narrow mid-flight, cancel the job and discard temporary files; never stitch together data slices from different permission states without explicit rules.

Some business workflows require approved exports valid independently of the requester's session. In that case, model the **approved delegation** as a separate resource with approver, scope, expiration, and revocability. Never assume every job with status `approved` is unconditionally permitted to run.

Jobs should follow a controlled state machine, such as `queued → running → ready → expired` or `queued/running → denied/cancelled/failed`. State transitions must enforce proper permissions and prevent jobs from re-running with stale authorization data.

## 7. Protecting exports after generation

Authorization is only effective while the output file remains within controlled boundaries:

| Control | Purpose |
|---|---|
| Private bucket/container, encrypted at rest and in transit | Prevent public access or content exposure over the wire |
| Server-generated object keys, never client filenames | Prevent overwrites, path guessing, or cross-access |
| Retention limits based on sensitivity and data policy | Reduce how long copies exist beyond business need |
| Quotas on rows, bytes, frequency, and concurrent jobs | Curb unintended bulk extraction and resource abuse |
| Safe filenames, download headers, `Cache-Control: private, no-store` where appropriate | Limit leaks via downloads or intermediary caches |
| Never log file contents, PII, or tokenized URLs | Avoid creating sensitive copies outside governed channels |
| Revoke/delete temporary files and purge expired jobs | Reduce access to data no longer needed |

**Note for CSV/spreadsheets:** user-entered values can begin with characters spreadsheets interpret as formulas (`=`, `+`, `-`, `@`). Apply CSV/spreadsheet formula-injection mitigations appropriate for the format, opening tool, and escaping rules. This is an additional output defense, not a substitute for authorization.

If delivering files via email, webhook, or third-party services, the destination is also part of the context requiring authorization. Never assume permission to generate a file equals permission to send it to any address.

## 8. Audit logs: proving who exported what

Record **both allow and deny decisions** at key milestones: job creation, execution start, cancellation due to revocation, download, share, expiration, and deletion. An audit event may include:

```json
{
  "event": "data_export.download",
  "actorId": "user_42",
  "tenantId": "tenant_A",
  "exportId": "export_731",
  "datasetId": "orders",
  "decision": "allow",
  "policyVersion": "orders-export-v7",
  "rowCount": 2180,
  "columns": ["order_id", "created_at", "amount"],
  "timestamp": "2026-10-15T09:05:00Z",
  "correlationId": "req_a83f"
}
```

Logs should suffice to answer: who requested, which data/tenant/scope, which policy and decision, how many rows, and whether the file was downloaded or shared. Avoid logging row data values, unnecessary PII, or tokenized signed URLs. Read permissions and retention for audit logs also need their own policies.

## 9. Common mistakes and how to test

### Design mistakes

- **Only hiding the Export button in the UI:** users can still call the API directly. Server-side checks are mandatory.
- **Reusing `read` for `export`:** users permitted to view slices of data can extract bulk copies.
- **Trusting `tenantId`/role/filter from the request:** clients can tamper with parameters to export cross-tenant or beyond their region.
- **Checking permissions at the API while skipping the worker:** jobs still run after permissions are revoked.
- **Checking job-creation permission while skipping download permission:** others can grab files by ID or link.
- **Checking role while skipping object ownership:** another user with the same role downloads someone else's job (IDOR/BOLA).
- **Filtering data in memory after fetching:** another code branch, log, or cache may hold out-of-scope data.
- **Using overly long or unscoped signed URLs:** leaked links can still download data after app permissions change.

### Minimum test matrix

| Scenario | Expected result |
|---|---|
| `viewer` calls `POST /exports` directly | `403`, no job created |
| Tenant A analyst requests tenant B report | `404` or `403` per existence-hiding policy; no data leaked |
| Analyst changes filter to ungranted region | Out-of-scope export denied |
| Analyst requests forbidden `customer_phone` column | Denied; column omitted from file |
| Permission revoked after job queued, before worker runs | Worker re-evaluates and denies/cancels |
| Permission revoked after file built, before download | API denies download; handles file per policy |
| Another user guesses/submits valid `exportId` | Cannot view metadata or download without job permission |
| File expired or job failed | No download URL issued |
| Large export exceeding quota | Denied, capped, or routed to defined approval workflow |
| Cross-tenant row enters dataset via join | Never appears in file, even with a valid report ID |
| Attempt formula injection in a CSV cell | Cell exported safely per format rules |

Beyond API tests, inspect the actual output files: extract/read CSVs or spreadsheets and compare **row counts, ID sets, columns, tenants, and regions** against the granted scope. Also test repeated downloads, concurrent downloads, job retries, and mid-export permission changes.

## 10. Applied exercise

You are designing an `orders` export service for a multi-tenant SaaS system. Permissions:

- `viewer`: may only view assigned orders.
- `analyst`: may export three columns (`order_id`, `created_at`, `amount`) for granted regions.
- `data_steward`: may propose exporting sensitive columns through an approval workflow.

Build the `POST /exports` API, worker, and `GET /exports/{id}/download` such that:

1. `tenantId` is taken from the authenticated subject and enforced on every data query.
2. The policy returns permission **and effective scope**; clients cannot widen that scope.
3. Permissions are rechecked before the worker reads data and before downloads.
4. Files are kept private, time-limited, and audited without logging sensitive contents.
5. At least all negative cases in section 9's matrix deny properly and produce no out-of-scope data.

**Self-check criterion:** if a user can change report ID, tenant, region, column, job ID, or download timing to retrieve extra data, the design does not yet fully enforce export authorization.

## 11. Principles to remember

Export authorization decisions must be made on the **server**, based on subject, action, resource, context, and concrete data scope. Read access does not automatically imply export access. For background jobs, checking permissions at creation time is not enough; workers and download endpoints must recheck when permissions or data may have changed. Finally, exports must be governed for storage, expiration, sharing, and auditing, because the data has left interactive application queries.
