# Object Access via Export: Authorizing Every Record and Every Field

In many systems, list views display only the objects a user is allowed to see. However, an **Export CSV/Excel/PDF** button may invoke a different endpoint, execute a broader query, or spawn a background job under a highly privileged service account. When that happens, another user's or another tenant's data can be written into the exported file even though the UI filtered the list correctly.

**Object-level authorization during export** means export permissions must be verified **on every individual object included in the actual result set**, alongside permission to invoke the export feature, tenant limits, allowed fields, and execution context. An exported file is a **copy of the data** that can be downloaded, shared, or survive role changes; therefore, protection is required when **requesting the export, generating the file, and downloading the file**.

This lesson belongs to the **Object-level** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It integrates authorization across **subject – action – resource – context**, RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access-flaw testing — especially **BOLA/IDOR via export endpoints**.

## 1. Learning Objectives

Upon completing this lesson, you can:

1. Distinguish **permission to use the export function** from **permission to read each object** and **permission to export each field**.
2. Identify the real objects involved in an export: records, linked records, aggregated data, and resulting files/jobs.
3. Design queries that export only data within the granted tenant, ownership, ACL, role, and classification scope.
4. Handle exports by ID list, filter criteria, "all results," multi-table joins, and asynchronous exports.
5. Maintain authorization safety when roles/ACLs/tenants change between job creation, job execution, and file download.
6. Test for BOLA/IDOR, pagination bugs, misfiltered data, file-link enumeration, CSV injection, and PIP/PDP failure paths.

## 2. Why Export Is a Special Object-Level Attack Surface

Suppose an app manages reports for tenants `north` and `south`:

- Alice is a `viewer` in `north` and can view only reports shared with her team.
- Report `N-101` belongs to `north` and is shared with Alice.
- Report `N-102` also belongs to `north` yet is readable only by its owner.
- Report `S-201` belongs to `south`.

The UI `GET /reports` properly returns only `N-101`. Yet the API:

```http
POST /api/reports/export
Authorization: Bearer <verified-token>
Content-Type: application/json

{"reportIds":["N-101","N-102","S-201"],"format":"csv"}
```

if it only checks "Alice has role `viewer`" and queries `WHERE id IN (...)`, can produce a file containing all three reports. This is a **Broken Object Level Authorization (BOLA)** flaw: function-level permission was checked superficially while **per-object permissions** were skipped.

Characteristics making exports high-risk:

| Characteristic | Risk |
|---|---|
| Large result sets, many IDs | A single predicate bug leaks thousands of records instead of one |
| Separate query from list view | Owner/tenant/visibility filters omitted in the export path |
| Data joined across multiple tables | Joins pull in unauthorized columns or related objects |
| Files outlive the request | Users who later lose access can still download previously created files |
| Broadly privileged workers/service accounts | Jobs run under system identity and ignore requester permissions |
| CSV/Excel formats | Cells can carry sensitive data or formula-triggering strings |
| Download links / object storage | Leaked URLs or guessable job IDs open file access |

**Hiding the Export button in the UI never replaces server-side checks.** Users can call the endpoint directly, alter filters, edit ID lists, or access download URLs directly.

## 3. Authorization Model: Three Layers Must All Be Right

An export design must make decisions across **at least three layers**:

1. **Function-level:** Does the subject hold business permission `report:export` to request file generation?
2. **Object-level:** Does every report in the file belong to the set of objects the subject may read/export?
3. **Field-level:** Are the included columns permitted for export (e.g., `title` allowed while `customerEmail` or `internalNote` is restricted)?

A request can be described as:

```text
Subject: alice (server-verified identity, active tenant = north)
Action: report:export
Requested resource: reports collection, validated report IDs or filters
Effective resources: actual set of reports the query writes into the file
Context: session, assurance/MFA, policy version, purpose, and export limits

Permit only when:
  Authorized to invoke report:export in the exact tenant
  AND context conditions (if any) hold
  AND every record written to the file has corresponding read/export permission
  AND every exported field is permitted by field policy
  AND no overriding Deny, missing required data, or tenant mismatch exists
```

**Permission does not replace resource policy.** Someone holding `report:export` may still be denied `N-102` because they are neither owner nor ACL grantee. Conversely, holding `report:read` on `N-101` does not automatically grant bulk download rights if `report:export` is a separate permission.

### Illustrative Decision Table

| Scenario | `report:export` | Object permission | Result |
|---|---|---|---|
| Auditor granted export, views `N-101` | Yes | Yes | May export permitted fields |
| Auditor granted export, requests another's private `N-102` | Yes | No | Must not include `N-102` in file |
| Viewer can view `N-101` yet lacks export | No | Yes | Reject export creation |
| `north` tenant admin selects `south`'s `S-201` | Yes in `north` | Wrong tenant | Never export `south` data |
| Authorized, yet `customerEmail` requires PII permission | Yes | Yes on report | Omit `customerEmail` if field policy lacks permission |
| PIP fails to return required membership or classification | Unverified safely | Indeterminate | **Fail closed**; generate no file with unverified data |

## 4. Defining the "Object" in an Export

The resource is not just the IDs appearing in the request. Identify **all objects and relationships exposed by the output**.

| Export type | Objects to evaluate |
|---|---|
| Single report export | Report record, report fields, included child data |
| User-selected ID export | Each ID, including cross-tenant IDs or IDs lacking ACLs |
| Filtered export (e.g., "November reports") | Every report matching filters **after applying permission limits** |
| "All results" export | Authorized subset, never the whole database |
| Report + comments export | Report and each comment/attachment if separate policies apply |
| Statistical export | Source records or datasets producing aggregates, preventing group/count leaks |
| Background export | Source dataset, export job, and output file — each with its own permissions/lifecycle |

Permission to view a report does not automatically authorize downloading every private comment, attachment, or linked subject record. When exports use joins, each relationship needs an explicit policy: which data inherits permissions from the parent report, and which requires independent checks.

**Canonical identifiers** must include resource type, ID, and tenant/namespace when IDs are not globally unique. If multiple tenants have `reportId=42`, never cache decisions solely by `42`.

## 5. Choosing Semantics When Requests Include Unauthorized Objects

For a user-selected ID list, there are two main options:

| Policy | Behavior | When appropriate |
|---|---|---|
| **All-or-nothing** | One unauthorized ID → reject entire export, generate no file | Sensitive transactional exports where user-specified ID sets must be complete |
| **Authorized subset** | Export only permitted objects; leak no unauthorized IDs | Search/list result exports where user expects "all data I am allowed to view" |

Define this upfront so users understand outcomes. Some systems use partial success reporting counts of permitted records, yet **error statistics can leak existence of out-of-scope IDs**. Keep responses consistent between nonexistent and unauthorized IDs whenever distinguishing them leaks information.

Example:

```json
{
  "reportIds": ["N-101", "N-102", "S-201"],
  "columns": ["title", "status"],
  "mode": "selected_ids"
}
```

In all-or-nothing mode, the server verifies every object before creating the file. In authorized-subset mode, the server **filters from the permitted set at the data source** rather than loading the entire tenant and sending a full dump. Either way, the export must never leak unauthorized data.

## 6. Export Queries Must Maintain the Same Boundaries as Read APIs

A very common flaw:

```sql
-- WRONG: ID list is client-chosen; export role is not enough.
SELECT id, title, status, customer_email
FROM reports
WHERE id IN (:requestedIds);
```

This query lacks `tenant_id`, skips owner/visibility checks, and even extracts `customer_email`. Even if `GET /reports` already uses a safe filter, a separate export query can still omit those constraints.

### Illustrative SQL with Object-Level Boundaries

Suppose rules allow owners or tenant members reading tenant-visible reports. Beyond PEP/PDP verification of `report:export`, file contents come strictly from scoped queries:

```sql
SELECT r.id, r.title, r.status
FROM reports AS r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR r.visibility = 'tenant'
  )
  AND r.id IN (:validatedRequestedIds)
ORDER BY r.id;
```

Here `:verifiedTenantId` and `:verifiedSubjectId` **must come from authenticated identity/session**. The ID list is validated, length-bounded, and passed as bound query parameters (or a bound temp table); never concatenate `IN` clauses from request inputs. This query illustrates owner/tenant-share rules only; if group roles, clearance, status, or classification also apply, add matching predicates/checks.

**SQL operator precedence note:** always parenthesize `owner OR visibility` expressions to avoid bugs like:

```sql
-- WRONG: OR can match an owner row outside the tenant.
WHERE tenant_id = :tenantId AND visibility = 'tenant'
   OR owner_id = :subjectId;
```

To check group/ACL visibility, join/query tenant-bound relationship tables:

```sql
SELECT r.id, r.title, r.status
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR (
      r.visibility = 'tenant'
      AND EXISTS (
        SELECT 1 FROM tenant_memberships m
        WHERE m.tenant_id = r.tenant_id
          AND m.subject_id = :verifiedSubjectId
          AND m.active = TRUE
      )
    )
    OR EXISTS (
      SELECT 1 FROM report_acl a
      WHERE a.report_id = r.id
        AND a.tenant_id = r.tenant_id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_read = TRUE
    )
  )
  AND r.id IN (:validatedRequestedIds)
ORDER BY r.id;
```

This query models an illustrative policy; in real systems, ACL predicates must align with PDP decisions, and role/group membership stores must satisfy committed consistency. Database **row-level security** can act as an additional layer, yet never replaces proper identity/tenant mapping and `report:export` verification.

### Count Matching in All-or-Nothing Mode

When a user selects a set of IDs, the server can compare **the count of distinct canonicalized IDs** with the count of authorized records found. On mismatch, return a generic error and **generate no file**. Never compare `rows.length` against raw input length when duplicate IDs are possible; never reveal which IDs exist yet were denied.

If the query spans multiple pages or the DB changes concurrently, use appropriate snapshots/transactions/consistency checks so counts and exported data never diverge. Never check counts on page 1 and stream unboundedly on later pages.

## 7. Field-Level Permissions: Reading a Report Does Not Grant Exporting All Columns

Exports may contain fields absent from the UI:

| Field | Viewer | Auditor with export permission | Additional conditions |
|---|---|---|---|
| `id`, `title`, `status` | Yes if object readable | Yes if object readable | Tenant/ACL boundaries |
| `createdAt` | Per policy | Per policy | Suitable for reporting |
| `customerEmail` | No in example | Conditional | PII permission, purpose of use, object scope |
| `internalNote` | No | Not by default | Dedicated classification permission |
| `tenantId`, `ownerId` | Internal metadata | Usable in internal processing | Not exported to files by default |
| `accessToken`, keys, secrets | No | No | Never part of exportable data |

Use a **server-side column allowlist**, never `SELECT *` and stripping a few fields in the frontend. If the caller submits `{"columns":["title","customerEmail","internalNote"]}`, the server must authorize each column against policy and never build SQL dynamically from client-supplied column names.

For PII, partial masking, splitting a `report:export-sensitive` permission, purpose checks, and organizational auditing may be required. **Redacting unauthorized columns** must happen **before the file is generated**, not merely post-download or in the UI.

## 8. Enforcement Flow Across PEP, PDP, and PIP

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant D as PDP
    participant I as PIP / Trusted data
    participant W as Export worker
    participant F as File storage

    C->>E: POST /reports/export
    E->>E: Authenticate user, tenant, session; fix action report:export
    E->>D: Authorize function-level with context
    D->>I: Role, membership, assurance, policy
    I-->>D: Verified attributes
    D-->>E: Permit / Deny / Indeterminate
    alt No Permit
        E-->>C: Reject; create no job/file
    else Permit
        E->>E: Validate IDs, filters, columns, policy mode
        E->>W: Job with scope + subject/tenant, no arbitrary grants
        W->>D: Recheck permissions per policy at runtime
        W->>I: Resolve objects and current attributes
        I-->>W: Authorized data/scope
        W->>F: Store private file with controlled expiry
        E-->>C: Opaque Job ID
        C->>E: GET /exports/:jobId/download
        E->>D: Authorize specific job/file and download permission
        D-->>E: Permit or reject
        alt Permit
            E->>F: Provide content / short-lived link
            E-->>C: Authorized file
        else Deny
            E-->>C: Reveal no file
        end
    end
```

The **PEP** blocks all entry points; the **PDP** decides by subject/action/resource/context; the **PIP** supplies subject, tenant, resource, ACL, and classification from authoritative sources; the **PAP** manages permission catalogs and policies. In architectures where the PDP queries the PIP directly, data flow differs slightly while trust boundaries stay unchanged.

The three checks serve distinct purposes:

- **Job creation:** may the user invoke export in the current tenant and context?
- **Worker file creation:** are the actual dataset and exported fields within active permissions under the approved consistency model?
- **File download:** is the downloader authorized for that **export job/file** and still allowed to receive the output?

Not every system must evaluate all three identically; however, you must **clearly define authorization timing, revocation policy, and file lifecycle**, particularly for background exports or sensitive data.

## 9. TypeScript Example: Per-ID Export with Object-Level Authorization

The snippet below enforces **all-or-nothing** semantics: only when the subject holds export permission and every selected ID passes object-level checks does data move to file creation. This small-scale example highlights **mandatory checkpoints**; for large datasets, push predicates into the database under appropriate snapshots/transactions as discussed next.

```ts
type Role = "viewer" | "editor" | "auditor";
type Classification = "internal" | "restricted";

type Subject = {
  id: string;
  active: boolean;
  sessionValid: boolean;
  activeTenantId: string; // from verified session
  memberTenants: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: Classification;
  mfaVerifiedAtMs?: number; // from IdP/session authority
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: Classification;
  title: string;
  status: "draft" | "approved" | "locked";
  createdAt: string;
};

type ExportRequest = {
  ids: string[];     // candidate IDs from client, not permissions
  columns: string[]; // client request; must match allowlist
};

type ExportResult =
  | { kind: "created"; jobId: string }
  | { kind: "rejected"; reason: string };

interface ExportRepository {
  // Server query must bind parameters, scope tenant, and return real metadata.
  findReportsInTenant(tenantId: string, ids: string[]): Promise<Report[]>;
  // File must start private; writer receives only verified rows.
  createPrivateExport(
    tenantId: string,
    requesterId: string,
    rows: Array<Record<string, string>>,
  ): Promise<string>;
}

const EXPORT_COLUMNS = ["id", "title", "status", "createdAt"] as const;
type ExportColumn = typeof EXPORT_COLUMNS[number];

function canUseExportFunction(subject: Subject, nowMs: number): boolean {
  const tenant = subject.activeTenantId;
  const roles = subject.rolesByTenant[tenant];
  return subject.active &&
    subject.sessionValid &&
    subject.memberTenants.includes(tenant) &&
    Array.isArray(roles) &&
    roles.includes("auditor") &&
    typeof subject.mfaVerifiedAtMs === "number" &&
    Number.isFinite(subject.mfaVerifiedAtMs) &&
    subject.mfaVerifiedAtMs <= nowMs &&
    nowMs - subject.mfaVerifiedAtMs <= 5 * 60_000;
}

function canExportReport(subject: Subject, report: Report): boolean {
  if (report.tenantId !== subject.activeTenantId) return false;
  const visible =
    report.ownerId === subject.id || report.visibility === "tenant";
  const clearanceOk =
    report.classification === "internal" ||
    subject.clearance === "restricted";
  return visible && clearanceOk;
}

function selectColumns(
  report: Report,
  columns: readonly ExportColumn[],
): Record<string, string> {
  // Never take keys straight from object or SQL SELECT *.
  const allowed: Record<ExportColumn, string> = {
    id: report.id,
    title: report.title,
    status: report.status,
    createdAt: report.createdAt,
  };
  return Object.fromEntries(columns.map(col => [col, allowed[col]]));
}

async function requestSelectedExport(
  subject: Subject,
  request: ExportRequest,
  repo: ExportRepository,
  nowMs: number,
): Promise<ExportResult> {
  const reject = (reason: string): ExportResult => ({
    kind: "rejected", reason,
  });

  if (!canUseExportFunction(subject, nowMs))
    return reject("export_permission_or_assurance_missing");

  // Permit only app-supported ID formats; cap batch size.
  if (!Array.isArray(request.ids) ||
      request.ids.length < 1 || request.ids.length > 500 ||
      !request.ids.every(id =>
        typeof id === "string" && /^[A-Z]-[0-9]{1,12}$/.test(id)))
    return reject("invalid_selection");

  // Never build SQL from client-sent column names.
  if (!Array.isArray(request.columns) ||
      request.columns.length < 1 ||
      !request.columns.every(c =>
        typeof c === "string" &&
        EXPORT_COLUMNS.some(allowed => allowed === c)))
    return reject("invalid_columns");

  const ids = [...new Set(request.ids)];
  const columns = [...new Set(request.columns)] as ExportColumn[];

  let reports: Report[];
  try {
    reports = await repo.findReportsInTenant(subject.activeTenantId, ids);
  } catch {
    // PIP/DB error: create no file; assume no default access.
    return reject("source_unavailable");
  }

  // Block missing, duplicate, or out-of-tenant/unauthorized IDs.
  const returnedIds = new Set(reports.map(report => report.id));
  if (reports.length !== ids.length ||
      returnedIds.size !== ids.length ||
      ids.some(id => !returnedIds.has(id)) ||
      reports.some(report =>
        report.tenantId !== subject.activeTenantId ||
        !canExportReport(subject, report))) {
    return reject("selection_not_authorized"); // Do not name blocked IDs
  }

  // In real systems: runtime-validate all required attributes beforehand,
  // and keep a consistent snapshot/transaction between check and export read.
  const rows = reports.map(report => selectColumns(report, columns));
  try {
    const jobId = await repo.createPrivateExport(
      subject.activeTenantId, subject.id, rows,
    );
    return { kind: "created", jobId };
  } catch {
    return reject("export_creation_failed");
  }
}
```

### Reviewing the Example

- `request.ids` and `request.columns` are **untrusted inputs**, validated and bounded. Identity, roles, tenant, MFA, and report records come from verified server sources.
- `canUseExportFunction` checks `auditor` in the **active tenant** plus an **illustrative** MFA constraint; real apps must check permission catalogs, token scopes, MFA methods, and assurance policies.
- `canExportReport` enforces **per-report** scope. Even an auditor cannot include someone else's private report or a restricted report exceeding their clearance.
- `selectColumns` exports only the four allowed fields. Roles can be granted additional columns via dedicated policy rather than calling `Object.keys(report)` or passing body keys straight into SQL.
- Set comparison ensures **all-or-nothing** produces no file if any ID is missing or unauthorized. Generic errors hinder object existence probing.
- `createPrivateExport` must accept verified rows and write a private file; it must never re-run an unconstrained `SELECT * FROM reports`.

**Example limitations:** Well-typed TypeScript objects are only an assumption; database/PIP data must be runtime-validated. If a DB response has missing fields, invalid `null`s, or unverified attributes, the system must never treat that as authorization. The example buffers rows in memory for illustration; real exports need safe streaming/batching, snapshots/transactions or version checks, and per-part policy checks. A bare `catch` does not replace network deadlines or job cancellation.

## 10. Asynchronous Exports: Permissions Must Follow the Job Lifecycle

Exports can take minutes and run in a worker. Scenario:

```text
T1  Alice holds report:export and read access to N-101, creates export job.
T2  Administrator revokes Alice's auditor role or N-101's ACL.
T3  Worker starts querying the database and generating CSV.
T4  Alice receives the file download link.
```

If the worker trusts only an `authorized=true` flag saved at T1, the revocation at T2 has no effect. The design must **define when permissions must hold**:

| Model | Meaning | Implementation requirements |
|---|---|---|
| **Recheck at execution time** | Worker re-verifies subject, tenant, export permission, and objects before fetching data | Appropriate when permissions must remain valid at file generation |
| **Authorized snapshot** | Dataset captured at T1 after a valid decision | Use only if policy permits storing copies; protect snapshot, TTL, cancellation, and download rights |
| **Recheck at download time** | File may exist, yet downloader must hold permission on job/file and satisfy download policy | Cannot retro-edit an already built file; clarify revocation policy for in-file data |

For sensitive data, a strong choice is **checking at T1, rechecking when the worker starts/runs, and checking download permission at T4**. However, you cannot recall a file a user has **already downloaded and copied**. Therefore, minimize exported data, secure stored files, set expiration times, and monitor file retrievals.

### Export Job Structure

```json
{
  "jobId": "exp_opaque_random_id",
  "requestedBy": "alice",
  "tenantId": "north",
  "action": "report:export",
  "resourceType": "report",
  "selectionMode": "selected_ids",
  "selectionRef": "server-validated-selection-reference",
  "allowedColumns": ["id", "title", "status"],
  "status": "queued",
  "requestedAt": "2026-11-28T09:30:00Z",
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

`selectionRef` must point to server-validated/stored criteria — **never** a raw SQL clause sent by the client. Never store bearer tokens, passwords, or full sensitive data in job payloads. Workers should use a service identity authorized to read within assigned bounds, yet **must re-evaluate the requester's permissions** (or an explicit time/scope-bounded delegation grant); never elevate Alice to the service identity's high privileges.

### Multi-Page Queries and Mutating Data

For hundreds of thousands of rows, workers may use cursor/keyset pagination. Every page must preserve identical tenant/ACL/classification and selection boundaries; never check page 1 and drop filters on later pages. If ACLs or classifications mutate mid-stream, pick a consistent model:

1. **Snapshot transaction** over data and permission attributes in a store supporting consistent snapshots.
2. **Policy and attribute versions** attached to pages/chunks, reconciled and aborting/canceling the file if SLAs are breached.
3. **Per-chunk re-evaluation**, writing only records currently permitted under the active permission model.

Never mix pages checked under different tenants/subjects. If a failure occurs midway, **partial files must be undownloadable** and deleted or quarantined privately on schedule. Publish the job as `ready` only once the entire file passes checks and completes.

### Large Datasets Must Never Bypass Policy for Performance

If per-record checks are too slow, optimize by **compiling object policies into verified query predicates**, batching PIP lookups, or adding database row-level security. After optimizing, integration tests must prove the predicate matches PDP semantics — never replace it with "user is auditor so export the entire tenant."

## 11. Securing Export Jobs and Download URLs

An exported file is itself a **new resource** needing dedicated permissions. Even when data is filtered properly, a weak download endpoint exposes the entire file.

### Tenant- and Owner-Scoped Job Lookup

```sql
SELECT id, requested_by, tenant_id, object_key, expires_at, status
FROM export_jobs
WHERE id = :jobId
  AND tenant_id = :verifiedActiveTenantId
  AND requested_by = :verifiedSubjectId
  AND status = 'ready'
  AND expires_at > CURRENT_TIMESTAMP;
```

This query illustrates an **only-job-creator-may-download** policy. If business rules allow sharing results, build a dedicated `export:share`/`export:download` policy and ACL. **Hard-to-guess Job IDs are not an authorization control**; both `GET /exports/:jobId` (status check) and `GET /exports/:jobId/download` require fitting authorization checks.

### Signed Links and Object Storage

- Store files in **private** buckets/containers; never publish predictable filenames like `report-export-tenant.csv` or rely on hard-to-guess paths.
- Issue **short-lived signed URLs** only after the API verifies download permission, or stream through an API proxy with a PEP.
- Guard `object_key`: reject arbitrary client-chosen paths/keys, and never allow downloading another job's file.
- Avoid leaking signed URLs into logs, analytics, `Referer` headers, or unnecessary shares; treat them as temporary bearer capabilities.
- Consider encryption at rest, file deletion TTLs, download count caps, preventing unintended caching, auditing, and job/file cancellation flows.

A signed URL typically remains usable until expiry **even if roles are revoked after issuance**. When immediate revocation is mandatory, enforce download-time checks or invalidate objects/keys by design; never promise instant revocation from role changes alone.

### Filenames and Response Headers

User-supplied filenames or report titles must be safely sanitized before placement in `Content-Disposition`. Never use client control characters or path segments to construct storage keys or headers; name stored files with random identifiers and use sanitized display names only. Never treat report values as templates or executable code during file generation.

## 12. Specific Risks of Export File Contents

### 12.1. CSV/Spreadsheet Formula Injection

Suppose a user-entered `report.title` starts with `=`, `+`, `-`, or `@`. Some spreadsheet programs interpret these values as formulas when the recipient opens the CSV. Strings beginning with whitespace or control characters can also be dangerous depending on the application.

**Standard CSV escaping (wrapping strings in double quotes)** mainly protects column delimiters and structure; it **is insufficient to stop formula execution** in spreadsheet tools. When exporting untrusted data, pick format- and viewer-appropriate protections:

- For CSVs destined for spreadsheets, neutralize formula-like values using rules tested against the target software (e.g., turning them into literal text via an appropriate prefix, while noting display impacts).
- When generating XLSX, write untrusted columns explicitly with **string cell types**, never creating formula cells from client content.
- Escape delimiters, quotes, and newlines per CSV standards; cap field sizes and reject invalid data.
- Never rely on naive "strip leading character" checks when leading tabs, spaces, control characters, or encoded variants may appear.

This is an **output-format safety** layer distinct from authorization. A properly neutralized CSV containing unauthorized objects **is still a data leak**.

### 12.2. Sensitive Data, Metadata, and Aggregates

Avoid exporting fields like tokens, API keys, sensitive identifiers, permission change histories, or internal-only data simply because a query ran `SELECT *`. Even without direct record contents, record counts, tiny subgroupings, or owner names in filenames can leak information. When reports summarize small cohorts, assess inference risks and apply appropriate aggregation disclosure policies.

### 12.3. Attachments, Comments, and Joined Data

If report `R42` has comment `C9` or attachment `A3`, reading the report does not automatically authorize exporting all child objects. Define relationship policy: do comments inherit report permissions; do attachments carry separate classifications; does audit data require special permissions?

Joins must also preserve tenant boundaries:

```sql
SELECT r.id, r.title, c.id AS comment_id, c.body
FROM reports r
JOIN comments c
  ON c.report_id = r.id
 AND c.tenant_id = r.tenant_id
WHERE r.tenant_id = :verifiedTenantId
  AND r.id = :authorizedReportId
  -- Add comment-specific permission predicates if policy does not inherit.
  AND c.visibility = 'tenant';
```

This is **not a complete query to authorize exporting comments**. `:authorizedReportId` confirms only that the parent report was checked; comments may still require separate owner/ACL, classification, role, and tenant checks. Without proving child-object policy compliance, exclude child objects from the export.

## 13. Failure Paths, Timeouts, and Auditing

Authorization decisions must stay **deny by default** and **fail closed** during file generation too:

| Failure | Safe behavior |
|---|---|
| Role/entitlement service timeout | Never default subject to auditor; block or abort job |
| Unable to verify `tenantId` of a record | Exclude record from file; abort entire job under all-or-nothing |
| Missing or malformed classification | Never default to `public`; block per policy |
| Export query returns more rows than permitted scope | Halt, never publish file; investigate predicate/ACL |
| File writer fails midway | Never mark `ready`; keep partial file private and clean up |
| Download service cannot verify job permissions | Provide no file/link |
| Policy version changes across chunks | Follow defined consistency strategy; never widen permissions silently |
| Worker retries after timeout | Never duplicate jobs/files or drop checks "just to finish" |
| Mandatory audit for sensitive export fails to record | Enforce approved fail-closed policy to avoid untracked exports |

A useful audit event captures `requestId`, verified subject, tenant, action `report:export`, selection mode, permitted record count, column/sensitivity classes (without logging contents), policy version, job state, creation and download timestamps, decision `Permit/Deny/Indeterminate`, reason codes, and assurance level where relevant.

Audits must clearly distinguish **request authorized**, **file created successfully**, **link issued**, and **file downloaded**. Never treat a `Permit` event as proof the file completed. Use correlation IDs across API–PDP–worker–storage, avoiding logging tokens, signed URLs, or full exported payloads.

## 14. Object Access via Export Test Matrix

Set up a test environment with tenants `north` and `south`. Alice holds `report:export` and `report:read` in `north`, may read `N-101`, and may not read Bob's private `N-102`. `S-201` belongs to `south`. In the test policy, export requires recent MFA and `customerEmail` requires a separate PII role.

| ID | Scenario | Expected outcome |
|---|---|---|
| X01 | Alice exports only `N-101`, allowed columns, valid MFA | Creates file containing only `N-101` and approved columns |
| X02 | User lacks `report:export` yet has read permission | Rejects export creation |
| X03 | Alice requests Bob's private `N-102` | Does not export object; all-or-nothing rejects |
| X04 | Alice selects `N-101` and cross-tenant `S-201` | Zero `south` records; all-or-nothing rejects |
| X05 | Alice selects nonexistent or bogus IDs | Leaks not which IDs exist; creates no unauthorized file |
| X06 | Alice edits `tenantId=south` filter in request | Server uses verified tenant, never trusts filter for access |
| X07 | Alice requests `customerEmail`, `internalNote` columns | Rejects unpermitted columns; leaks nothing in file |
| X08 | Client adds `role=admin` or `canExport=true` | No effect on authorization decision |
| X09 | "All results" export with private and cross-tenant reports | Includes authorized subset only; never dumps whole DB |
| X10 | Joined export includes restricted comments/attachments | Excludes unauthorized child objects |
| X11 | Batch contains duplicate IDs | Deduplicates ID set; never miscounts or skips checks |
| X12 | Multi-page export while ACL changes before next page | Follows chosen snapshot/version/recheck model |
| X13 | Auditor role revoked while job is `queued` | Worker refuses to proceed on expired permissions per policy |
| X14 | File ready, another account/tenant attempts download | Denies job/file access even when knowing job ID |
| X15 | Random job ID yet download URL lacks PEP | Integration test detects missing authorization |
| X16 | Signed URL used after permission revocation | Behaves per published expiry/revocation model; no false instant-revoke claims |
| X17 | PIP timeout or missing required classification | Fails closed; publishes no file |
| X18 | CSV contains formula-prefixed string | Neutralized safely per target format |
| X19 | Export fails mid-execution | Partial file undownloadable; proper cleanup |
| X20 | Worker retries job after timeout | Never bypasses policy or creates uncontrolled duplicate files |
| X21 | Count/pagination reveals unauthorized record count | Leaks no out-of-scope counts/metadata |
| X22 | System checks role only in UI, skipping endpoint | Direct HTTP call blocked by server |

**Evidence to verify** goes beyond HTTP status codes:

- **Database:** inspect selected record counts and matching tenant/owner/ACL/classification.
- **File:** open output file and verify exact permitted rows and columns; zero unauthorized records or fields.
- **Job/storage:** `queued/running/ready/failed` states, partial files, TTLs, access controls, and cleanup.
- **Download:** test different user, different tenant, expired link, revoked permission, guessed job ID, leaked link.
- **Audit:** decisions, exported record counts, policy versions, and actual download outcomes match without secrets.

### Illustrative Unit Tests for Per-Object Permissions and All-or-Nothing

```ts
// Types and functions from the Section 9 TypeScript example.
const NOW = 1_800_000_000_000;
const alice: Subject = {
  id: "alice", active: true, sessionValid: true,
  activeTenantId: "north", memberTenants: ["north"],
  rolesByTenant: { north: ["auditor"] }, clearance: "internal",
  mfaVerifiedAtMs: NOW - 60_000,
};
const n101: Report = {
  id: "N-101", tenantId: "north", ownerId: "alice",
  visibility: "private", classification: "internal",
  title: "Q4", status: "approved", createdAt: "2026-11-01",
};
const n102: Report = { ...n101, id: "N-102", ownerId: "bob" };
const s201: Report = { ...n101, id: "S-201", tenantId: "south" };

expect(canUseExportFunction(alice, NOW)).toBe(true);
expect(canExportReport(alice, n101)).toBe(true);
expect(canExportReport(alice, n102)).toBe(false);
expect(canExportReport(alice, s201)).toBe(false);
expect(canUseExportFunction({
  ...alice, rolesByTenant: { north: ["viewer"] },
}, NOW)).toBe(false);
expect(canUseExportFunction({
  ...alice, mfaVerifiedAtMs: NOW - 10 * 60_000,
}, NOW)).toBe(false);

let filesCreated = 0;
const repo: ExportRepository = {
  // Fixture intentionally returns a private same-tenant record to test PDP.
  findReportsInTenant: async (_tenant, ids) =>
    [n101, n102].filter(r => ids.includes(r.id)),
  createPrivateExport: async () => {
    filesCreated++;
    return "exp_opaque_id";
  },
};

const rejected = await requestSelectedExport(alice, {
  ids: ["N-101", "N-102"], columns: ["title"],
}, repo, NOW);
expect(rejected.kind).toBe("rejected");
expect(filesCreated).toBe(0);

const success = await requestSelectedExport(alice, {
  ids: ["N-101"], columns: ["id", "title"],
}, repo, NOW);
expect(success.kind).toBe("created");
expect(filesCreated).toBe(1);
```

These `expect` calls assume Jest/Vitest. Unit tests validate logic against fixtures without proving the real repository filters tenants properly or the file writer omits extra queries. **Integration tests** must call the real route, use two tenants with similar data, verify queries/batches, inspect generated files, test downloads, and mutate roles mid-job. Include positive control tests so a suite cannot "pass" merely because all exports fail.

## 15. Case Study: Exporting Customers Across Multiple Tenants

A SaaS app has tenants `alpha` and `beta`. User Linh holds the `analyst` role in `alpha`, permission `customer:export`, and may read customers managed by her team. Linh holds no role in `beta`. In `alpha`, Linh may view customer `C10`, while `C11` is private to another team; `C99` belongs to `beta`.

A new API was written:

```http
POST /api/customers/export
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "customerIds": ["C10", "C11", "C99"],
  "columns": ["name", "email", "internalRiskNote"]
}
```

The developer checked the `analyst` role yet wrote `WHERE id IN (...)` in SQL. The worker exports files using a service account permitted to read all tenants. Files sit in storage and downloaders only need `jobId`.

**Questions:**

1. Which authorization boundaries were bypassed in the API, worker, and download endpoint?
2. Is `customer:export` sufficient to export both `C11` and `C99`? Why or why not?
3. When Linh selects IDs across scopes, would you pick all-or-nothing or authorized subset? How should responses avoid probing out-of-scope objects?
4. How should `internalRiskNote` be checked? What happens if the writer uses `SELECT *`?
5. If Linh's analyst permission is revoked mid-job, at which points would you recheck? What are the limits of a signed URL issued before revocation?
6. Propose at least six tests covering file contents, cross-tenant access, column permissions, job lifecycle, direct download, and PIP/PDP failures.

**Hint:** You must verify both export permission and **per-customer** access within the exact tenant, exporting only allowed fields. A service account is infrastructure identity and never lets the worker bypass Linh's permissions. Jobs/files need their own ACLs, TTLs, and download checks. Upon revocation, follow defined freshness/revocation policies; you cannot recall a file already downloaded outside system control.

## 16. Pre-Deployment Checklist and Conclusion

Before shipping an export endpoint to production, confirm:

1. An explicit export business permission exists, never inherited automatically from read/update or from a role named "admin."
2. PEP guards job creation, worker execution, status endpoints, and downloads.
3. Every object has canonical ID/type/tenant and trusted attribute sources; object permissions are never inferred from client-sent ID lists.
4. Queries/row filters accurately enforce owner, ACL, group, classification, tenant, and applicable Deny rules.
5. Columns use allowlists and field-level authorization; no secrets or unauthorized metadata exported.
6. All-or-nothing/authorized-subset semantics, snapshot/recheck rules, and revocation behavior are clearly defined.
7. Workers operate under controlled delegated scope and never use service accounts to bypass requester policies.
8. Files are private, jobs/downloads require authorization, signed URLs have proper TTLs, and partial files are undownloadable.
9. File generation neutralizes CSV formula injection and escapes untrusted data for target viewers.
10. Negative tests cover objects, tenants, columns, batches, joins, jobs, downloads, network errors, caches, and audits.

**Key takeaway:** Object-level access via export must be protected **from the initial request to the final file**. Holding `report:export` only authorizes the **function**; the record set, fields, and output file still require separate authorization decisions for the exact subject, action, resource, tenant, and context. Enforcing policies server-side, filtering data at the source, failing closed on missing attributes, rechecking during background execution, guarding download links, and inspecting actual file contents in tests are essential to prevent BOLA/IDOR when data leaves the application.
