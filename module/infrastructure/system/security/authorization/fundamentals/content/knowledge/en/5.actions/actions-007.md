# Export action: authorizing data export operations

In a document management application, an employee may be permitted to **view** individual documents while working, yet not necessarily permitted to **export all documents to CSV or ZIP**. An export operation can move thousands of records and sensitive fields out of the ordinary UI scope, creating a file that can be re-downloaded or shared further. Therefore, export must be modeled as a **separately authorized business action**, with explicit objects, data scope, and execution lifecycle.

This lesson belongs to the **Action (supplement 2)** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. We use the **subject – action – resource – context** model to design export permissions; distinguish authentication from authorization; combine RBAC, ABAC, object-level, and tenant permissions; and enforce policies, manage output files, audit, and test on the server.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why `document:export` differs from `document:read`, `document:list`, and `document:download`.
- Identify the subject, action, resource set, and context when a request asks for an export.
- Combine function-level permission with **row-level, object-level, and field-level authorization** to restrict results.
- Design synchronous or asynchronous export APIs, protecting **job creation**, **job execution**, **status viewing**, and **file download**.
- Prevent cross-tenant access, filter scope bypass, IDOR/BOLA, revoked-permission abuse, temporary file leakage, and export format vulnerabilities.
- Build tests proving that exported data stays strictly within the scope the subject is genuinely allowed to receive.

## 2. What is an export action?

**Export action** is the operation of fetching a collection of resources, selecting or transforming data, and producing output transferable outside the system: CSV, JSON, XLSX, PDF, ZIP, scheduled reports, or files sent to integration services. This action typically involves at least three capabilities: **reading source data**, **packaging data in a format**, and **releasing the result** to a specific subject or destination.

| Action | Effect | Central authorization question |
| --- | --- | --- |
| `document:read` | View one document | Is the actor allowed to view **this object**? |
| `document:list` | List objects | Which result set is allowed to be displayed? |
| `document:download` | Download content of one document | Is the actor allowed to receive the **original or rendered file** of this document? |
| `document:export` | Aggregate multiple documents or fields into an export file | Which **dataset, columns, and format** is the actor allowed to export? |
| `export:download` | Retrieve a generated export file | Is the actor permitted to receive **this exact artifact/job** at download time? |
| `export:share` | Share output with others or external destinations | Is the actor allowed to release data to that **recipient**? |

These are illustrative permission names; applications may choose different names but should stay consistent across policies and code. Never infer `document:export` merely from the HTTP method or from the UI showing an **Export** button.

### Why read permission is not automatically export permission

Export increases both data scale and portability. There are at least four differences:

1. **Volume:** a single export request can gather thousands of objects, whereas a viewing screen loads one page at a time.
2. **Granularity:** an export file may include fields hidden on the UI, sensitive data, or auxiliary analytical columns.
3. **Persistence:** the file can continue existing after the user closes their session, changes roles, or has access to the original document revoked.
4. **Transferability:** the file can be emailed, attached, imported into spreadsheets, or downloaded multiple times.

Therefore, a sound policy typically requires **both permission to perform the export action and permission to read each resource/field included in the result**. Export permission does not authorize bypassing object-level authorization boundaries.

## 3. Subject – action – resource – context of an export request

Suppose the client sends:

```http
POST /api/tenants/tenant-A/exports
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "resourceType": "document",
  "projectId": "project-7",
  "format": "csv",
  "columns": ["id", "title", "status", "ownerEmail"],
  "filters": {
    "status": ["PUBLISHED"],
    "createdAfter": "2026-01-01"
  }
}
```

Components used to decide:

| Component | Illustrative value | Trusted source |
| --- | --- | --- |
| **Subject** | `user-17`, tenant principal `tp-A-17`, role `analyst` | Authenticated session/token and server-verified membership |
| **Action** | `document:export` | Route and business operation defined by the server |
| **Resource** | Set of documents in `project-7`, tenant A | Database queries and project/document relationships |
| **Context** | Target tenant, data type, security labels, format, time, organization policy | Validated request **combined with** attributes from trusted sources |
| **Output artifact** | CSV file and export job | Created by server; also a resource needing separate authorization |

`tenant-A`, `project-7`, `columns`, and `filters` in the request are **client requests**, not proof that the subject is allowed to export all matching data. The server must treat them as conditions that **narrow** the granted scope, never as a license to expand it.

A decision model:

```text
ALLOW export(request) only when:
  actor is authenticated;
  actor has an active tenant principal in the target tenant;
  role/grant permits action document:export;
  project and related objects belong to the right tenant;
  actual data satisfies read/export policy per object;
  each data column is permitted for release by policy;
  context constraints (classification, purpose, quota...) are valid;
  mandatory pre-release obligations are completed.
If any mandatory condition fails: DENY or narrow results
according to the published export contract.
```

**Design “partial export” semantics clearly:** some products export **only records the user is allowed to view**; others deny if the requested set includes unauthorized records. Both approaches can be valid if policies and messages are consistent. Never silently leak forbidden records. If a filter points to a project whose existence the actor is not permitted to know, deny or hide its existence rather than returning project details.

## 4. Authorization control layers for export

| Layer | Illustrative condition | Bug if omitted |
| --- | --- | --- |
| **Authentication** | Token/session is valid | Unauthenticated party creates data export job |
| **Function-level RBAC** | `analyst` has `document:export`, `viewer` does not | User calls export endpoint directly despite hidden UI button |
| **Tenant boundary** | User belongs to tenant A; query fetches only A's documents | Exporting another tenant's data by changing `tenantId` |
| **Object-/row-level** | Joined project, document has allowing owner/ACL | Exporting a colleague's private documents |
| **ABAC** | `classification != RESTRICTED`, `status=PUBLISHED` if policy requires | Exporting restricted data or out-of-scope drafts |
| **Field-level** | `analyst` may export only non-sensitive columns | File includes `ownerEmail`, personal identifiers hidden in UI |
| **Export limits** | Limits on row count, size, frequency, format | Mass extraction or exhausting processing resources |
| **Artifact-level** | Only authorized users view corresponding job/file | Guessing `exportId` to download someone else's file |

**Defense in depth:** the API can verify export creation rights; the service enforces business policy; the repository/SQL filters records; the serializer picks allowed columns; object storage protects the published file. Checks at the gateway or frontend do not replace these layers.

### Combining RBAC, ABAC, and object-level permissions

Example policy:

- `analyst` in tenant A may invoke `document:export` in CSV format.
- Only documents in **projects the analyst has read access to**, with `state=PUBLISHED` and `classification=INTERNAL`, may be exported.
- `id`, `title`, `status` are exportable; `ownerEmail` and `personalPhone` require a different permission or must be stripped.
- `admin` of tenant A may have broader scope per policy, yet still cannot automatically access tenant B.

A valid export file is the **intersection** of these sets:

```text
ExportRows =
  RequestedRows
  ∩ TenantAuthorizedRows
  ∩ ObjectAuthorizedRows
  ∩ AttributeAuthorizedRows

ExportColumns =
  RequestedColumns
  ∩ FieldAuthorizedColumns
```

At the same time, the `document:export` action must be granted independently. If the caller requests a forbidden column, the API may reject the request with a standardized error or drop the column per published contract; **never export the full entity expecting the client to strip fields**.

## 5. Export lifecycle: from request to downloaded file

Small exports may return a file immediately, while large exports typically run as **asynchronous jobs**. In that case, the output is no longer confined to a single HTTP request: permissions must be protected across the entire job and artifact lifecycle.

```mermaid
flowchart TD
    A["Client requests export"] --> B["Authentication + resolve tenant principal"]
    B --> C{"Has document:export permission?"}
    C -- "No" --> X["Deny; audit appropriately"]
    C -- "Yes" --> D["Validate format, filters, columns, quota"]
    D --> E["Create QUEUED job in right tenant"]
    E --> F["Worker picks up job with service identity"]
    F --> G{"Re-verify permissions and policy?"}
    G -- "No" --> Y["Cancel/deny; do not emit data"]
    G -- "Yes" --> H["Query with tenant + object/ABAC scope"]
    H --> I["Project only permitted fields; create private file"]
    I --> J["Store artifact with expiry and audit"]
    J --> K{"User requests download and still authorized?"}
    K -- "No" --> Y
    K -- "Yes" --> L["Deliver file via protected endpoint or short-lived URL"]
```

### Step 1 — Create request

The API authenticates the actor and resolves the active tenant principal. Then it checks the export action, permissions on the selected scope, input schema, and quotas. A request may receive:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "exportId": "exp-104",
  "status": "QUEUED"
}
```

`202 Accepted` indicates the job **has been accepted**, not that the file was generated successfully or that all security obligations are complete. The endpoint should return hard-to-guess IDs, though **unpredictable IDs do not replace authorization**.

### Step 2 — Worker processing

The worker uses a **least-privilege service identity** to claim the job and build the artifact. It must remain bound to the requesting tenant and subject, read currently active policies, and enforce object/field checks. Never assume every task in the queue is safe merely because the API checked at enqueue time.

### Step 3 — Store export file

Files must be stored in **private storage** with tenant/job binding, access control, appropriate encryption, TTL, and deletion policies. Avoid writing files into public web directories or predictable paths. Filenames, metadata, and object keys must not leak sensitive content.

### Step 4 — View status and download file

`GET /api/tenants/:tenantId/exports/:exportId` and the file download endpoint are **two separate authorization surfaces**. The server must check that the user belongs to the tenant, is allowed to view this job (e.g., requester or export admin), and is still permitted to receive the artifact content. After checking, it may stream through the server or issue a short-lived signed URL. **A valid signed URL can continue to be used independently of the session**, so choose TTLs and revocation mechanisms matching sensitivity; never assume closing a session revokes all issued URLs.

### Step 5 — Expiration and cleanup

Jobs/artifacts move through statuses like `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, `EXPIRED`. State transitions must be idempotent, audited, and safe on retry. Once an artifact expires, previously holding job creation permission does not make the file persist forever.

## 6. Filtering directly inside data queries

A common bug: checking `document:export` properly and then running:

```sql
-- WRONG: fetches all tenant data, bypassing object/field permissions.
SELECT *
FROM documents
WHERE tenant_id = :tenant_id;
```

If an `analyst` may only export published documents in projects they belong to, the query must enforce those exact constraints. Example assuming a `project_memberships` table stores active project permissions and documents have `visibility=TENANT` or are owned by the principal:

```sql
SELECT
    d.id,
    d.title,
    d.status
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND d.status = 'PUBLISHED'
  AND d.classification = 'INTERNAL'
  AND (
    :requested_project_id IS NULL
    OR d.project_id = :requested_project_id
  )
  AND EXISTS (
    SELECT 1
    FROM project_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.project_id = d.project_id
      AND m.principal_id = :principal_id
      AND m.status = 'active'
      AND m.can_read = TRUE
  )
  AND (
    d.visibility = 'TENANT'
    OR d.owner_principal_id = :principal_id
  )
ORDER BY d.id;
```

This query **illustrates one specific policy**, not a complete representation of every ACL or ABAC model. Before running it, the server must verify `principal_id` belongs to the right tenant and has the `document:export` action. If the system supports groups, direct shares, data-label rules, or row-level grants, they must be incorporated into the export data scope.

Key principles:

1. **Bind tenant on every related relation** in queries; never join tenant A's project with tenant B's document merely because IDs match.
2. **Combine client filters with AND** against the granted scope; never let filters accidentally widen authorization via OR.
3. **Select only permitted columns**, avoiding `SELECT *` and serializing the full record.
4. **Stream/chunk data under permission constraints** for large datasets; never load everything into memory and filter on the frontend.
5. **Protect metadata too**, such as row counts, filenames, project names, error messages, and progress if they can reveal unauthorized resources.

For complex policies, a verified query builder, Row Level Security, or policy engine can be used. Clearly define which part produces the **decision**, which part produces the **data-filter predicate**, and how to guarantee equivalence when policies evolve. Never accept an arbitrary `WHERE` string from the client.

## 7. API design and server-side enforcement

The examples below use pseudocode TypeScript. Interfaces like `repository`, `queue`, `storage`, and `policy` represent contracts to implement, not default library APIs.

### Creating an export job

```ts
type ExportFormat = "csv" | "json";
type ExportColumn = "id" | "title" | "status" | "ownerEmail";

type ExportRequest = {
  format: ExportFormat;
  projectId?: string;
  columns: ExportColumn[];
  filters: { status?: "PUBLISHED"; createdAfter?: string };
};

async function createDocumentExport(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // 401 if needed
  const tenantId = parseTenantId(req.params.tenantId);
  const principal = await principals.findActiveInTenant({
    actorId: actor.id,
    tenantId
  });

  if (!principal ||
      !policy.can(principal, "document:export", { tenantId })) {
    throw new ForbiddenError();
  }

  // Runtime schema validation: format, columns, filters, request size.
  const input: ExportRequest = validateExportRequest(req.body);
  if (input.projectId &&
      !await policy.canReadProject(principal, tenantId, input.projectId)) {
    throw new NotFoundError(); // If hiding project existence is needed
  }

  const allowedColumns = policy.allowedExportColumns(principal, tenantId);
  if (!input.columns.every(column => allowedColumns.includes(column))) {
    throw new ForbiddenError("EXPORT_COLUMN_NOT_ALLOWED");
  }
  await quotas.assertCanStartExport(principal, tenantId, input);

  const job = await exportJobs.create({
    tenantId,
    requestedByActorId: actor.id,
    requestedByPrincipalId: principal.id,
    resourceType: "document",
    filters: input.filters,
    projectId: input.projectId,
    columns: input.columns,
    format: input.format,
    status: "QUEUED"
  });
  await queue.enqueueDurably({ exportJobId: job.id, tenantId });

  return res.status(202).json({ exportId: job.id, status: "QUEUED" });
}
```

**Note on enqueue consistency:** if creating a job in the database and then publishing a message to a separate queue, handle the case where the DB commits yet queue publishing fails. Events can be saved to a **transactional outbox** within the job-creation transaction and relayed to the queue with retries. In the example, `enqueueDurably` represents this guarantee; production code must not assume two separate systems share a transaction automatically.

### Worker generating the artifact

```ts
async function generateExport(exportJobId: string, tenantId: string) {
  const job = await exportJobs.lockForProcessing({ exportJobId, tenantId });
  if (!job || job.status !== "QUEUED") return; // Idempotent handling

  const principal = await principals.findActiveInTenant({
    actorId: job.requestedByActorId,
    tenantId: job.tenantId
  });

  if (!principal ||
      principal.id !== job.requestedByPrincipalId ||
      !policy.can(principal, "document:export", { tenantId: job.tenantId })) {
    await exportJobs.cancel(job.id, "REQUESTER_ACCESS_REVOKED");
    return;
  }

  if (job.projectId &&
      !await policy.canReadProject(principal, job.tenantId, job.projectId)) {
    await exportJobs.cancel(job.id, "PROJECT_ACCESS_REVOKED");
    return;
  }

  const allowedColumns = policy.allowedExportColumns(principal, job.tenantId);
  if (!job.columns.every(c => allowedColumns.includes(c))) {
    await exportJobs.cancel(job.id, "FIELD_ACCESS_REVOKED");
    return;
  }

  // Source query always binds tenant, principal, and server-validated filters.
  const rows = repository.streamExportableDocuments({
    tenantId: job.tenantId,
    principalId: principal.id,
    projectId: job.projectId,
    filters: job.filters
  });

  // File builder permits only confirmed columns.
  // Writer handles CSV injection/escaping, byte limits, and row limits.
  const output = await exportWriter.renderPrivate(rows, {
    columns: job.columns,
    format: job.format,
    maxRows: 50_000,
    maxBytes: 50_000_000
  });

  // If policy requires permissions to remain valid before release,
  // re-check and publish the artifact only when conditions are met.
  await releasePolicy.assertStillAuthorized(job);
  await artifactStore.putPrivate({
    tenantId: job.tenantId,
    exportJobId: job.id,
    content: output,
    expiresInSeconds: 3_600
  });
  await exportJobs.markCompleted(job.id);
}
```

This code illustrates the concept, **not a complete transaction algorithm**. You still need to handle worker crashes after `putPrivate` before `markCompleted`, permission changes between the final check and file release, duplicate messages, and resource limits while streaming. Production systems typically use a job state machine with fencing/leases, idempotency keys, private temporary objects, conditional publish operations, and cleanup jobs to prevent orphan artifacts.

Most importantly, `streamExportableDocuments` must enforce the **row-level read policy** via a trusted predicate or thoroughly tested filter. Passing `principalId` to a repository that fails to actually filter ACL/tenant/ABAC still results in unauthorized exports. The fact that a job was created by a user with export permission does not replace per-resource decisions.

### Viewing status and downloading

A download handler must protect the **job as a resource**:

```ts
async function downloadExport(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const exportId = parseExportId(req.params.exportId);

  const principal = await principals.findActiveInTenant({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  const job = await exportJobs.findOne({ id: exportId, tenantId });
  if (!job) throw new NotFoundError();

  const ownsJob = job.requestedByActorId === actor.id;
  const isExportAdmin = policy.can(principal, "export:manage", job);
  if (!ownsJob && !isExportAdmin) throw new NotFoundError();

  // Artifact receipt permission is checked at download time.
  if (!policy.can(principal, "export:download", job)) {
    throw new ForbiddenError();
  }
  if (job.status === "EXPIRED") throw new GoneError(); // 410
  if (job.status !== "COMPLETED") throw new ConflictError(); // 409

  await audit.recordExportDownload({ actorId: actor.id, tenantId, exportId });
  return artifactStore.streamAuthorizedArtifact(res, {
    tenantId,
    exportJobId: job.id
  });
}
```

`recordExportDownload` and `streamAuthorizedArtifact` must satisfy **mandatory obligations** and handle errors per policy. If durable auditing is required **before** release, never use fire-and-forget. Similarly, when using signed URLs, protect URL issuance, restrict TTL/scope, and understand that a shared URL can be used while valid.

## 8. Job created when authorized, but permissions change later

For asynchronous exports, clearly define **when policies are checked**. Three common checkpoints exist:

| Checkpoint | What to check | Risk if skipped |
| --- | --- | --- |
| **At job creation** | Authentication, tenant, action, filters, columns, quota | Unauthorized actor creates jobs |
| **When worker reads data** | Current membership/role, object/field scope, data, and policy at processing time | Role was revoked yet worker still exports |
| **At artifact release/download** | Permission on job, artifact status and expiration, download policy | Previously created file remains downloadable after revocation |

Example: a user requests an export at 09:00, has `document:export` revoked at 09:02, and the job starts at 09:05. If the security contract requires permissions to remain valid during processing, the worker must cancel the job. For an artifact already created at 09:01, the download endpoint may have to block new requests after permission revocation.

Two common policy choices exist:

- **Check current permissions at time of use:** protects better against revocation, though requires re-querying and handling cancellation/adjustment of running jobs.
- **Permission snapshot at approval time:** sometimes suits controlled reporting, yet must have explicit time bounds, scope, and business sign-off; never use implicitly to bypass revocation.

Whichever is chosen, **already-downloaded data cannot be recalled by revoking tokens or deleting server files**. Therefore limit export scope, artifact retention, download count, formats, and sharing channels prior to release.

## 9. Protecting export files and delivery channels

The output file is a **new resource** that can hold data from many source resources. In your design:

1. **Private-by-default:** object storage/containers must not be public; paths or bucket/object keys must not grant view access.
2. **Tenant-aware binding:** job metadata and object keys are bound to the tenant; verify both tenant and export ID before download.
3. **Specific recipients:** jobs have a requester/owner or ACL; never assume any member of the tenant can download every export file.
4. **Expiration and cleanup:** file TTL, retention policies, and orphan artifact cleanup after job failure/cancellation.
5. **Encryption and secure transport:** use TLS, encryption at rest, and key management appropriate to data classification.
6. **Impact limits:** rate limits, quotas, row/byte caps, timeouts, and bulk access controls.
7. **No data leakage via metadata:** responses, filenames, object keys, error details, logs, and metrics must not accidentally contain PII/secrets.

If exporting to email, webhook, SFTP, or external cloud storage, **the destination must also be authorized**. Never let users pass arbitrary URLs and let a service with broad network access push data there. The system needs an approved destination list, ownership/tenant verification, transfer controls, and defenses against risks like SSRF when network endpoints are configurable.

### CSV and spreadsheet formula injection

CSV exports often contain user-supplied data such as document names, notes, or reference codes. If a value begins with characters like `=`, `+`, `-`, or `@`, some spreadsheet software may evaluate it as a **formula** when opening the file. Proper CSV quoting only handles delimiters/quotes; **it does not automatically neutralize formulas**.

Mitigations:

- Use an exporter that handles **formula injection** for the target format and application; place untrusted strings into text data types.
- For CSV, handle leading control characters/whitespace, delimiters, and how spreadsheet applications interpret cells. A technique like prepending a single quote to suspicious strings is only suitable when tested against target applications; no single trick guarantees identical behavior across all programs.
- Properly escape double quotes, commas, newlines, and character encodings; test with Excel/LibreOffice or the applications your organization uses.
- If a ZIP export contains attachments, normalize entry names and block absolute paths, `..`, or content usable as unsafe file paths.

This is a **format-safety control** complementing authorization. A file that executes no formulas can still violate authorization if it contains another tenant's records.

## 10. Audits and obligations of the Export action

For critical data, policy may require obligations such as durable auditing, redaction, PDF watermarking, data labeling, or export purpose confirmation. The PEP must fulfill mandatory obligations prior to release per contract; `PERMIT` cannot be considered satisfied if required protective obligations remain unexecuted.

Useful audit events:

| Event | Data to log | Purpose |
| --- | --- | --- |
| `export_requested` | actor, tenant principal, tenant, action, normalized filter scope, policy version, decision | Know who requested which dataset |
| `export_denied` | actor, tenant, internal reason code, correlation ID | Investigate and detect probing behavior |
| `export_started` | job ID, worker identity, tenant, timestamp | Track worker and job |
| `export_completed` | job ID, row count, byte size, classification, expiry | Prove actual scope of released data |
| `export_downloaded` | downloading actor, job ID, tenant, timestamp, result | Trace who received the file |
| `export_cancelled_or_expired` | job ID, reason, cleanup status | Ensure file lifecycle is managed |

Never log tokens, signed URLs, full document content, private data, or raw CSV. The `filters` field can contain sensitive data; log only normalized/redacted forms per policy. A completed export must maintain an **audit chain linking request → job → artifact → download**, and logging/observability systems need corresponding read permissions.

## 11. Common vulnerabilities

| Vulnerability | Scenario | Primary mitigation |
| --- | --- | --- |
| **BFLA: missing function-level authorization** | `viewer` calls `/exports` despite no Export button | Server checks `document:export` action |
| **BOLA/IDOR on source data** | Passing another's `projectId`/`documentId` | Project/object authorization and tenant filtering in DB |
| **BOLA/IDOR on job** | Guessing `exportId` and downloading another user's file | Separate authorization on export job/artifact |
| **Tenant bypass** | Swapping tenant in URL while queue/storage blindly uses request tenant | Tenant principal, consistent binding across job/query/storage |
| **Field overexposure** | File includes disallowed email or identifiers | Field allowlist and policy-enforced serializer |
| **Unintended mass export** | Exporting millions of records unconstrained | Quotas, rate limits, row/byte/scope caps |
| **Stale privileges** | Export job runs after permissions were revoked | Re-check in worker and at release time |
| **Public artifact / overly long-lived URL** | Export file link gets shared or indexed | Private storage, short-lived URLs, release controls |
| **Insecure CSV/ZIP** | Formulas in CSV or unsafe file paths in ZIP | Safe writers, validation/escaping, format testing |
| **Confused deputy** | Broadly privileged service exports data for unauthorized user | Separate actor, service identity, and delegated scope |
| **Skipped audit** | File released even though mandatory event failed to save | Enforce obligations, transactional outbox per contract |
| **Metadata leakage** | `rowCount`, job name, errors reveal unreadable documents | Protect metadata like sensitive resources |

## 12. Testing the Export action

Data setup:

- Tenant A: Lan is an `analyst` with `document:export` and read access to `project-A1`; Minh is a `viewer` with no export permission; Hoa is an `admin`.
- Tenant B: has `project-B1` and its own documents. Lan is not a member of B.
- A1 contains `PUBLISHED/INTERNAL` exportable documents, unexportable `DRAFT`s, a `RESTRICTED` record, and a private document outside Lan's access.
- Data includes an `ownerEmail` column forbidden to Lan, plus a title starting with `=1+1` to test formula handling.

| Test case | Request / scenario | Expected |
| --- | --- | --- |
| Unauthenticated | POST export without session/token | `401`; no job created |
| Wrong role | Minh calls POST export directly | `403`; no job created |
| Proper permission | Lan exports allowed documents from A1 | Job accepted; file contains only permitted rows/fields |
| Cross-tenant | Lan requests tenant B or project B1 | Denied/existence hidden; no B data released |
| Malicious filter injection | Client passes another `projectId`, unsupported field, or schema-invalid filter | Validated and rejected; never widens data scope |
| Forbidden column | Lan requests `ownerEmail` | Rejected or column stripped per contract, value never enters file |
| Private records | Lan exports all of A1 | Excludes unauthorized private records |
| Forbidden status/label | `DRAFT` and `RESTRICTED` documents exist | Excluded if policy forbids |
| Guessing job ID | Minh GETs Lan's job/file | Cannot view sensitive status or download file |
| Job tenant mismatch | Calling `/tenants/B/exports/exp-A` | Does not return A's artifact |
| Permission revoked before worker runs | Disable Lan's membership after enqueue | Job blocked/cancelled per policy |
| Permission revoked before download | Lan loses `export:download` after file is built | No new link/file issued |
| Job failed or expired | GET download when `FAILED`/`EXPIRED` | No data returned; appropriate status after permission check |
| Duplicate queue message | Worker receives same event multiple times | No unintended extra artifacts/events |
| Worker crash mid-steps | Uploaded temp file but not yet marked completed | File stays private; safe retry/cleanup |
| Quota | Request exceeds row/byte/rate limits | Rejected or capped before heavy load |
| CSV injection | Title contains `=1+1`, tab, newline, comma | Exported safely as data, never executed as formula |
| Mandatory audit failure | Audit/outbox store fails to persist event | File not released against obligation; error recorded properly |
| Repeated download | Downloading multiple times within validity | Each attempt goes through permission/audit checks per policy |

### Testing actual records instead of only HTTP status codes

For every `ALLOW` case, open the exported file and compare the **set of row IDs and set of columns** against an oracle implementing the same policy; do not check only `202` or `COMPLETED`. For `DENY` cases, verify that no artifact, storage data, or error message contains unauthorized info. Test list, search, export, count, and download with the **same actor–tenant–resource pairs** to catch inconsistent policies.

Crucial tests include **permission changes between job creation and execution**, **permission changes between completion and download**, **multi-project queries**, and **post-crash retries**. For multi-condition policies, write both allow and deny cases for every RBAC, tenant, object, state, classification, and field condition.

## 13. Secure export implementation checklist

- Is `resource:export` defined separately from `read`, `list`, and `download` permissions?
- Is the actor authenticated, and are tenant principal, role, and grants verified from trusted sources?
- Do client-provided `tenantId`, `projectId`, and filters only **narrow** the granted data scope?
- Are permissions filtered **per object/row** and only **permitted fields** selected before serialization?
- Are policies for volume, classification, format, destination, quotas, and rate limits enforced on the server?
- Do all **create job – status – worker – download – share** endpoints have corresponding permission checks?
- When permissions change, is there an explicit policy for queued jobs, running jobs, and already-created artifacts?
- Are files stored privately with bounded TTL, cleanup capability, and no leakage via URLs/metadata?
- Has the exporter been tested against CSV formula injection, data escaping, and ZIP path traversal?
- Are obligations such as audit/redaction/watermarking executed at the right time, with error handling and completion proof?
- Do tests compare **actual file contents** against row/field policies and cover cross-tenant, IDOR, retries, and revoked permissions?

## Summary

**Export action** must be treated as a distinct business permission because it releases data in bulk, creates artifacts that outlive the request, and can take information outside the system. A valid request must pass **authentication, action permission, tenant scope, object/row-level, ABAC, and field-level authorization**; exported output must include only permitted data. When exports run asynchronously, also protect **the job, worker, artifact, and download**, handle permission revocation, limit volume, prevent format bugs, fulfill obligations, and record audits. When these controls are enforced on the server and verified against actual file contents, learners can build export features meeting **least privilege**, **deny by default**, and tenant data isolation principles.
