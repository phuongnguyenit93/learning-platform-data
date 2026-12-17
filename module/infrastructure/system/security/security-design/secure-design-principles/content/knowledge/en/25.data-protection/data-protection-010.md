# Controlling Data Exports

**Data export** is the operation of extracting data from managed storage to produce a downloadable copy, send it to a recipient, transfer it to a partner, or ingest it into another system. An **"Export CSV"** button, a data-warehouse extraction command, a scheduled partner batch job, or a bulk-download API all establish new trust boundaries. Exported copies can survive beyond the original system's control, be forwarded onward, or remain downloadable for extended periods.

Consequently, **controlling data exports** must answer thoroughly: *who may export, which data may be exported, for what purpose, via which method, to which destination, for how long, and who may download or receive the copy?* Being allowed to **view** a few records never implies permission to **bulk-export** them.

Within the **Data protection** chapter of **Secure Design Principles**, this topic directly applies **least privilege, secure defaults, defense in depth, trust boundary identification, attack surface reduction, and fail-secure error handling**. Export controls must be designed into the architecture from the start—merely adding authentication to a file-download endpoint is insufficient.

## Learning Objectives

After this lesson, you will be able to:

1. Identify data export flows and distinguish permissions for **reading**, **exporting**, **sharing**, **re-downloading**, **restoring**, and **external delivery**.
2. Design authorization checks covering subject, tenant, data classification, purpose, field/record scope, target destination, and approval status.
3. Secure every stage: **export request → job creation → data processing → file storage → download/handoff → expiry/deletion**.
4. Prevent leakage through download links, object storage, logs, queues, temporary files, caches, notifications, and formats like CSV.
5. Implement bulk-extraction defenses, anomaly monitoring, cross-tenant testing, and fail-secure error handling.

## 1. Why Does Export Carry Different Risks from Viewing Data?

Suppose a customer support agent is authorized to view individual tickets in their tenant. If an endpoint `GET /tickets/export?tenant=*&limit=1000000` exists, that same read permission could extract the entire customer database. Downloaded CSVs are also easily emailed, copied to personal laptops, or uploaded into unmanaged analytics tools.

| Action | Risk Scope | Example Controls |
|---|---|---|
| View one record | In-session visibility, typically one object at a time | Record-, tenant-, and field-level read permissions |
| View paginated list | Gradual harvesting of many records | Per-record/set AuthZ, query limits, scraping detection |
| Export dataset | Creates a concentrated copy spanning many fields or rows | Dedicated `export` permission, row/column limits, purpose, approval, audit |
| Download exported file | Grants access to the copy at download time | Re-authenticate downloader, verify owner/tenant/job state, TTL |
| Share / send to partner | Data leaves internal system and policies | Approved destinations only, purpose contracts, encryption, tracking |
| Restore backup / read snapshot | Bulk extraction via operational paths | Separate restore privileges, operator limits, operation audits |

**Key takeaway:** Placing a label like `CONFIDENTIAL` on a table does not automatically govern exports. Systems must translate labels into **permitted actions, permitted paths, and concrete execution limits**.

## 2. Identifying Assets, Egress Paths, and Trust Boundaries

An export design must map all **egress paths**, not just one screen with a "Download" button.

Common paths:

- **User interfaces:** CSV, XLSX, JSON, PDF, direct report downloads.
- **APIs:** Export endpoints, unbounded list endpoints, GraphQL queries capable of dumping datasets, admin APIs, bulk endpoints.
- **Background jobs:** Schedulers, queue consumers, scheduled file deliveries, outbound webhooks, partner SFTP transfers.
- **Analytics:** BI tools, notebooks, data warehouses, ETL pipelines, search indexes, AI training/evaluation systems.
- **Operations:** Database dumps, backups/restores, debug bundles, diagnostic snapshots, customer support tools.
- **Secondary paths:** Request/response logs, crash dumps, temp files, caches, data-bearing URLs, notifications, email attachments.

For each path, document **source, data types, owning unit, requester, actual recipient, destination, controls, retention period, and deletion/revocation rights**.

### 2.1. Architectural Example: Customer Report Export

A user in tenant `alpha` requests an order-list export. The file must be generated asynchronously, written to a private bucket, and downloaded through an authorization-checked API.

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant API as Export API / PEP
    participant PDP as Authorization / Policy
    participant Queue as Job queue
    participant Worker as Export worker
    participant DB as Source database
    participant Store as Private object storage
    User->>API: POST /exports (filters, columns, format)
    API->>API: Authenticate user, normalize request
    API->>PDP: Authorized to export this dataset?
    PDP-->>API: Permit + bounds / Deny
    alt Invalid or Deny
        API-->>User: Fail-secure rejection
    else Permit
        API->>Queue: Job ID + approved scope (no user tokens)
        API-->>User: 202 Accepted + job ID
        Queue->>Worker: Assigned job
        Worker->>PDP: Verify execution rights / delegation
        Worker->>DB: Read permitted tenant, columns, and rows only
        DB-->>Worker: Bounded data
        Worker->>Store: Write private object, encrypted, TTL
        Worker-->>API: Job READY + object metadata
        User->>API: GET /exports/{id}/download
        API->>API: Authenticate; check owner, tenant, state, TTL
        API-->>User: File over protected channel
    end
```

This flow has **at least three security decision points**: job submission, worker data retrieval, and file download. Permitting job creation never makes the resulting artifact public. If direct object-storage links are used for download, re-verify permissions before minting the link while bounding link exposure and reuse.

## 3. Designing Export Authorization Policies

Export permissions should be modeled as explicit actions, such as:

- `customer.read`: View customer records inside the application.
- `customer.export`: Extract a bounded dataset of customer records.
- `customer.export_sensitive`: Export high-sensitivity fields via strengthened controls.
- `export.download`: Download a generated file while valid and for the right recipient.
- `export.share_external`: Transfer files to third parties outside the organization.

Permission names are illustrative; align with your organization's RBAC/ABAC/ReBAC model. **Holding `customer.read` never automatically grants `customer.export`.**

### 3.1. Decision Inputs

Effective authorization checks evaluate four attribute groups:

| Group | Example Attributes | Authoritative Source |
|---|---|---|
| Subject – requester | User/workload ID, tenant, roles, account status, auth level | Verified access token/session and approved identity store |
| Action – operation | `export.create`, `export.download`, `export.share` | Server-mapped endpoint/use case; never trust client-supplied action strings |
| Resource – data | Dataset ID, columns, sensitivity label, tenant, owner, estimated row count | Data catalog and data-owning service metadata; controlled schemas |
| Context – conditions | Purpose, recipient, environment, time, auth strength, approval | Verified business workflow and server configuration |

Example internal evaluation request:

```json
{
  "subject": {
    "id": "user:analyst-42",
    "tenantId": "alpha",
    "roles": ["billing-analyst"],
    "authenticationLevel": "mfa"
  },
  "action": "orders.export",
  "resource": {
    "dataset": "orders",
    "classification": "CONFIDENTIAL",
    "tenantId": "alpha",
    "requestedColumns": ["order_id", "amount", "created_at"],
    "estimatedRows": 5000
  },
  "context": {
    "purpose": "monthly-reconciliation",
    "destination": "private-download",
    "approvalId": null
  }
}
```

This illustrates PDP inputs, not a mandatory wire protocol. Fields like `roles`, `classification`, and `tenantId` must be populated or verified from **trusted server sources**. If clients can pass `classification=PUBLIC` or `estimatedRows=1` to skip checks, even well-written policies are bypassed.

### 3.2. Decisions Must Carry Enforceable Obligations

A PDP can return not just `Permit`/`Deny`, but binding *obligations*:

```json
{
  "effect": "Permit",
  "decisionId": "dec-9072",
  "policyVersion": "export-policy-v8",
  "obligations": {
    "tenantId": "alpha",
    "allowedColumns": ["order_id", "amount", "created_at"],
    "maxRows": 10000,
    "allowExternalShare": false,
    "fileTtlSeconds": 3600,
    "auditRequired": true
  }
}
```

**The PEP must enforce every mandatory obligation.** If the worker cannot cap rows, the service cannot verify tenant, or storage lacks required protections, abort/fail the operation. Never skip obligations just to let a job complete.

Illustrative rule:

```text
PERMIT orders.export IF
    subject.active
    AND subject.tenantId == dataset.tenantId
    AND subject.hasPermission("orders.export")
    AND requestedColumns SUBSET_OF approvedColumns(subject, dataset)
    AND requestedDestination IN allowedDestinations(subject, dataset)
    AND requestedPurpose IN approvedPurposes(subject)
    AND estimateWithinQuota(subject, dataset)
    AND (NOT dataset.isSensitive OR subject.hasRecentMFA)

DEFAULT DENY
```

This is **policy pseudocode**, not a specific engine's syntax. Policies may also require manager, data-owner, or privacy approvals for sensitive data, large volumes, or external recipients. Bind approvals to **specific subject, dataset, scope, purpose, destination, and timeframe**—never use a blanket `approved=true` flag for all future exports.

## 4. Data Minimization: Restrict Data *Before* Exporting

Trimming data at the source is the strongest safeguard. When a report needs only revenue totals, never read and serialize emails, street addresses, IDs, or payment tokens into files.

Enforce limits together across:

1. **Tenant and owner:** Fetch strictly records belonging to authorized tenants/subjects. Never trust `tenant` from query strings or forms.
2. **Rows:** Time bounds, status filters, business predicates, row caps; forbid "all tenants" absent dedicated authority.
3. **Columns:** Positive field allowlists instead of `SELECT *`; exclude secrets, password hashes, recovery codes, and tokens by default.
4. **Granularity:** Prefer aggregates, pseudonyms, or risk-reviewed datasets when sufficient.
5. **Volume / rate:** Cap concurrent jobs, rows/files, file sizes, cumulative exports over time, and system load—strictly enforced server-side.
6. **Destination:** Default to private downloads; email, SFTP, webhooks, partners, or external buckets require explicit policies.

**File-size caps do not replace data caps.** Tightly compressed files can hold millions of identifiers. Likewise, exporting a thousand rows of high-sensitivity fields may pose greater risk than a large aggregated summary.

### 4.1. Query-Level Enforcement

Illustrative SQL for exporting orders within a verified tenant:

```sql
SELECT order_id, amount, created_at
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND created_at >= :approved_from
  AND created_at < :approved_to
ORDER BY order_id
LIMIT :maximum_authorized_rows;
```

`verified_tenant_id` and column lists must come from verified principals/policies; `approved_from`, `approved_to`, and row caps must validate before querying. Never let clients interpolate table names, column names, or arbitrary SQL conditions without allowlisting. Use parameterized queries and least-privilege DB roles; add row-level security as a second defense layer where appropriate.

For paginated or streaming exports, enforce authorization constraints on **every batch**. Never check tenant on batch one and run unconstrained queries afterward.

### 4.2. Derived Data and Format Safeguards

An export joining public data with personal data produces a higher-sensitivity artifact. Converting to CSV, PDF, ZIP, XLSX, or compressing/encrypting never lowers data sensitivity. Protect exported files, caches, content-bearing notifications, and backups according to actual content sensitivity.

For CSVs opened in spreadsheets, mitigate **CSV/formula injection**. User-controlled values starting with `=`, `+`, `-`, `@`, or leading whitespace/control chars before those symbols can be interpreted as formulas by spreadsheets, endangering recipients. Mitigations depend on format and target readers: use export libraries that safely neutralize formula triggers in text cells, test against target spreadsheet apps, and prevent treating raw data as formulas. **CSV quoting alone does not block formula execution in all readers**, and naive prefixing/escaping can alter data meaning and must be tested.

## 5. Asynchronous Export Job Lifecycle

For large datasets, avoid holding HTTP requests open for hours without limits. Use **stateful asynchronous jobs**, enforcing authorization at multiple checkpoints.

| Stage | Requirements to Meet | Failure Action |
|---|---|---|
| **1. Submit** | Caller authenticated, holds export permission, valid scope, within quota/approvals | Reject job creation |
| **2. Queue** | Minimal job metadata, frozen/versioned scope, zero secrets/tokens | Never enqueue sensitive payloads |
| **3. Execute** | Worker has workload identity; data policy and scope remain valid per execution rules | Mark `FAILED`/`REVOKED`; emit no file |
| **4. Write** | Private storage, accurate label, encrypted, unpredictable path, TTL | Never publish object |
| **5. Ready** | Expose job status metadata only; keep file private | Never leak raw storage keys/arbitrary URLs |
| **6. Download / share** | Re-authenticate/authorize caller and recipient at access time; unexpired | Deny |
| **7. Expire / delete** | File, temp copies, keys, and metadata disposed per retention | Revoke links, clean up, emit audit |

### 5.1. Never Put User Tokens Inside Queues

Queues can retain messages, retry, or appear in operational consoles. Never pass user access tokens, refresh tokens, session cookies, or credentials inside job payloads for workers to replay. Store **job ID, subject ID, tenant ID, scope, policy/approval references, and minimal parameters**.

Workers use **their own workload identity** to query authorized APIs/DBs. When *on-behalf-of-user* actions are required, use properly scoped, time-bounded, audience-bound delegation with revocation checks—never mint fake user tokens by reading `userId` from queue messages.

### 5.2. Permissions Changing While a Job Waits

Suppose an employee requests an export at 09:00, loses privileges at 09:05, and the worker starts at 09:10. Define explicit semantics:

- **Creation-time authority:** Fits select pre-approved workflows confirmed safe by data owners; requires verifiable job grants, expiry, and tight scope.
- **Execution-time authority:** Often mandatory for sensitive data or long-running jobs; re-verifies account, tenant, scope, labels, and approval status.
- **Download-time authority:** Always verified independently, as downloaders may lose rights or files may expire/revoke.

No single default fits all businesses, yet the choice must be **deliberate**, tested, and stricter as sensitivity grows. For bulk Confidential/Restricted exports, re-verification and revocation support are vital upfront design requirements.

### 5.3. Job States and Error Transitions

Illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING: request approved
    PENDING --> RUNNING: worker claims job
    PENDING --> CANCELLED: cancelled / revoked
    RUNNING --> READY: file protected, checks PASS
    RUNNING --> FAILED: processing / authz / storage error
    RUNNING --> CANCELLED: effective cancellation / revocation
    READY --> EXPIRED: expired / revoked
    READY --> DELETED: deleted on request
    FAILED --> [*]
    CANCELLED --> [*]
    EXPIRED --> DELETED: clean up copies
    DELETED --> [*]
```

Jobs require explicit ownership; users must never inspect status, row counts, filenames, or download another tenant's job by guessing IDs. Retries need idempotency so workers never duplicate files or export beyond approved scope.

## 6. Protecting Exported Files in Storage and During Download

A frequent flaw is verifying permissions when requesting a report, then writing the file to a public bucket or issuing forever-valid links. Once a standalone file exists, its access path must be governed as a **protected resource**.

### 6.1. Storage Permissions and Lifecycle

Appropriate controls include:

- Buckets/containers **private by default**; block public access and scope list/read/write/delete by workload.
- Use unpredictable/random object keys/IDs, while **never treating unguessable keys as authorization**.
- Encrypt at rest and in transit; manage keys, decryption rights, and rotation per sensitivity.
- Bind file metadata to owner/tenant, classification, dataset, policy/approval ref, row/column counts, creation time, expiry, and revocation status.
- Never place sensitive files inside web roots, static folders, indexed directories, or public CDN caches.
- Define retention and cleanup for temp files, incomplete multipart uploads, previews, failed exports, caches, and related copies.
- Restrict operator reads and backup restores; audit non-UI accesses to exported data.

Prefer granting storage access solely to the owning service and enforcing download checks in application code before streaming. Never grant users read access to an entire bucket because they need one file.

### 6.2. App Streaming vs. Signed URLs

Two common download patterns:

| Pattern | Advantages | Risks to Mitigate |
|---|---|---|
| **App proxy / stream file** | Enforces live AuthZ per download, audits every fetch, instant revocation | Consumes app bandwidth/workers; needs timeouts, load caps, safe streaming |
| **Short-lived signed / presigned URL** | Offloads bandwidth to object storage | URL acts as a bearer capability: anyone holding it downloads until expiry; hard to revoke instantly if unsupported |

If choosing signed URLs: issue only after verifying principal, job, owner/tenant, state, classification, approval, and TTL; restrict to **one object, one method, short duration**, and prevent leaks via logs, referrers, analytics, chats, or history. Where instant revocation is needed, signed URLs alone fail unless storage/proxies block access or delete/rotate objects. Short TTLs **shrink** exposure windows—they do not equate to per-download re-authentication.

To curb browser/proxy caching and MIME confusion, sensitive download responses typically set `Cache-Control: no-store`, `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, and accurate content types. Headers reinforce—never replace—authorization and file governance.

### 6.3. Metadata Can Also Be Sensitive

Even `GET /exports/{jobId}` returning only dataset names, row counts, filenames, or recipients can reveal customers or business activity. Enforce authorization on job metadata reads; never list other tenants' jobs or leak file existence via unneeded status/timing differences.

## 7. Pseudocode: Enforcing Controls Before Creation and Before Download

The TypeScript pseudocode below illustrates **verification flow**; security helpers and storage adapters represent custom implementations rather than copy-paste production libraries.

```typescript
async function requestExport(request) {
  const principal = await requireVerifiedPrincipal(request);

  // Accept only pre-defined dataset/field/filter names.
  const input = validateExportRequest(request.body);
  const dataset = await catalog.getTrustedMetadata(input.datasetId);
  if (!dataset) return http404();

  const decision = await policy.evaluate({
    subject: principal,
    action: "orders.export",
    resource: {
      datasetId: dataset.id,
      tenantId: dataset.tenantId,
      classification: dataset.classification,
      requestedColumns: input.columns
    },
    context: {
      purpose: input.purpose,
      destination: "private-download"
    }
  });

  if (decision.effect !== "Permit") return http403();
  const scope = enforceExportObligations(decision.obligations, input, dataset);
  if (!scope.valid) return http403();

  // Random ID bound to verified owner/tenant and policy.
  const job = await jobs.create({
    id: secureRandomJobId(),
    ownerId: principal.id,
    tenantId: principal.tenantId,
    datasetId: dataset.id,
    allowedColumns: scope.columns,
    approvedFilters: scope.filters,
    maxRows: scope.maxRows,
    classification: dataset.classification,
    approvalReference: scope.approvalReference,
    policyVersion: decision.policyVersion,
    expiresAt: scope.expiresAt,
    status: "PENDING"
  });

  await queue.publish({ jobId: job.id }); // no user tokens/credentials
  return http202({ jobId: job.id });
}

async function downloadExport(request) {
  const principal = await requireVerifiedPrincipal(request);
  const job = await jobs.findById(request.params.jobId);

  if (!job || job.tenantId !== principal.tenantId) return http404();
  if (job.status !== "READY" || trustedClock.now() >= job.expiresAt) {
    return http404();
  }

  const decision = await policy.evaluate({
    subject: principal,
    action: "export.download",
    resource: {
      jobId: job.id,
      ownerId: job.ownerId,
      tenantId: job.tenantId,
      classification: job.classification,
      approvalReference: job.approvalReference
    },
    context: { destination: "private-download" }
  });

  if (decision.effect !== "Permit") return http403();
  if (!enforceDownloadObligations(decision, job)) return http403();

  audit("export.download.allowed", principal, job.id, decision.decisionId);
  return streamPrivateObject(job.objectKey, {
    cacheControl: "no-store",
    downloadOnly: true
  });
}
```

Beyond pseudocode, production systems need **transactional outboxes or reliable dispatch** so DB jobs never strand without queue messages (or vice versa), race handling if jobs revoke mid-flight, timeouts, quota guards, and cancellation flows. `streamPrivateObject` must accept only trusted keys recorded by the job/storage service—**never arbitrary paths from queries**.

### 7.1. Workers Must Enforce Approved Scope

Workers must never build queries from client-supplied raw SQL. When loading job metadata, workers must:

1. Authenticate workload identity and accept job IDs only from trusted queues.
2. Verify the job is unrevoked, unexpired, and in a processable state; reload metadata from authoritative stores.
3. Re-evaluate required runtime policy checks—especially tenant, classification, approvals, and resources.
4. Query using field allowlists, parameterized filters, and tenant predicates at the DB layer, capping rows, time, and size.
5. Write output to private storage, confirm success, and attach metadata/TTL before transitioning the job to `READY`.
6. If any step fails, **never publish the file**; clean up partial artifacts, emit sanitized error codes, and audit.

If underlying data mutates during export, define **snapshot consistency** rules. Accounting reports may use a cutoff snapshot, whereas sensitive exports must decide how mid-job permission or record revocations halt or filter output—using rechecks, transactions/snapshots, or job cancellation.

## 8. Preventing Bulk Extraction Abuse and Data Leakage

Even authorized export accounts can be compromised or abused. Mitigations must address **volume and behavioral anomalies**:

| Risk | Detection / Mitigation |
|---|---|
| Spawning hundreds of tiny exports to dodge per-file limits | Cumulative quotas per user/tenant/window; track total rows and bytes exported |
| Scraping paginated list APIs to assemble datasets | Query/pagination limits, bulk-read controls, scraping alerts |
| Legitimate role account compromised | MFA/step-up auth for sensitive exports, session/device checks, anomaly alerts |
| Bypassing via admin/BI/backup consoles | Govern non-API egress paths, tighten operator privileges, log and audit |
| Staff shipping data to personal domains/buckets | Purpose-based destination allowlists, external share approvals, DLP/egress controls |
| Leaks via logs, traces, notebooks, or chats | Zero payload logging, redaction, URL limits, secondary-copy governance |
| Export files lingering too long | Strict TTLs, pre-download checks, deletion and revocation workflows |

**DLP (Data Loss Prevention)** helps flag sensitive payloads traversing email, endpoints, cloud storage, or sharing channels. Yet DLP suffers false positives/negatives, struggles with encodings/compression, and never replaces source-level authorization and data minimization.

Alerting rules should weigh data classification, row counts, byte totals, timing, download frequency, tenant, destinations, and user baselines. Never rely on one flat row threshold: exporting 50 records holding secrets can be far graver than 50,000 aggregated metrics.

## 9. Auditing and Investigation Readiness

Because exports carry high impact, distinguish **authorization decisions** from **actual execution outcomes**:

| Event | Metadata to Record | Avoid Logging |
|---|---|---|
| Request created | Subject/workload ID, tenant, dataset, intended scope, purpose, destination, request/job ID | Raw tokens, passwords, full PII-bearing filters |
| PDP decision | Effect, policy version, decision ID, approval ref, safe reason code | Full data payloads or secret details |
| Worker start / finish | Job ID, worker identity, row/byte totals, status, duration | Raw data rows, file contents |
| File downloaded | Who downloaded, timestamp, job ID, channel, outcome, download count | Verbatim presigned URLs, credentials, file contents |
| Shared / revoked / deleted | Recipient, approval, expiry, revocation status, cleanup outcome | File payloads and secret paths |

Protect audit logs against tampering, restrict read access, and enforce aligned retention. Since export metadata itself can reveal sensitive operations, audit UIs should display only details necessary for oversight.

If files download directly from object storage via signed URLs, **app logs emitting the URL do not prove downloads occurred**. Collect storage/CDN access logs where supported and correlate them via job ID without logging secret query signatures.

## 10. System Failures and Fail-Secure Handling

For exports, *fail closed* means **never emitting or serving data unless permissions and mandatory constraints verify cleanly**. This does not mean every error returns `403`:

| Scenario | Designed Behavior |
|---|---|
| Missing / invalid token | Reject, typically `401 Unauthorized` |
| Subject lacks export permission | Reject, typically `403 Forbidden` |
| Resource/tenant metadata unverified | Do not start export; fail safely without defaulting label to Public |
| PDP / approval service timeout | Grant no new permits; return appropriate infrastructure error and log event |
| Worker cannot enforce column/tenant/maxRows | Halt job; publish no file |
| Object upload partial or failed | Never mark `READY`; clean up partial artifacts |
| URL expired or revoked | Deny download; require fresh authorization if policy allows |
| File ready yet requester lost privileges | Issue no new download access; revoke/delete per policy |
| Quota exceeded | Refuse creating job; return safe error without leaking data |

Watch out for **TOCTOU**: between PDP permit and execution/download, permissions, data, or job state can shift. Re-verify at effective boundaries, guard state updates with versions/transactions, and support job invalidation.

## 11. Design Exercise: Exporting Customer Lists to a Partner

**Context:** Tenant `alpha` wants to export a customer list to a reconciliation partner. Dataset columns:

| Field | Illustrative Sensitivity | Needed for Reconciliation? |
|---|---|---|
| Internal `customer_id` | Internal/Confidential depending on linkability | Dedicated reconciliation ID may suffice |
| `order_id` | Internal/Confidential by context | Yes |
| `order_total` | Confidential | Yes |
| `customer_email` | Confidential | No, if reconciling by code |
| `shipping_address` | Confidential | No |
| `payment_provider_secret` | Restricted | Absolutely not |

An employee holding `customer.read` tries downloading everything to email from a personal account. Sound design requires:

1. Requiring `customer.export` (or equivalent); for external transfer, also enforcing `export.share_external` plus approved purpose/partner checks.
2. Selecting strictly `order_id`, reconciliation code, and `order_total` when sufficient; binding tenant and time bounds in the source query.
3. Enforcing row caps, cumulative quotas, and approvals for sensitive or large transfers where policy mandates.
4. Writing files to private storage and delivering strictly over approved, time-bounded channels to verified recipients—never arbitrary personal emails.
5. Auditing request, decision, recipient, row count, download/transfer, and deletion; verifying revocation, copies, and retention.

### 11.1. Required Test Cases

| Test Case | Input | Expected Result |
|---|---|---|
| Read-only lacks export right | Holds `customer.read`, lacks `customer.export` | Denied |
| Cross-tenant | Principal `alpha` requests `beta` records | Zero `beta` data in output |
| Prohibited field | Request includes `payment_provider_secret` | Stripped per policy or request rejected |
| Spoofed metadata | Client sends `classification=PUBLIC` or `tenant=beta` | Server ignores self-asserted attributes |
| Over row limit | Requests 50,000 rows against 10,000 cap | Never created or completed beyond scope |
| Many small jobs | Fires 100 jobs under per-file cap | Blocked by cumulative quota and flagged |
| Viewing another's job | User A guesses User B's job ID | Cannot view metadata or download |
| Download after privilege loss | Account revoked or file expired | Denied new download access |
| Leaked signed URL | Unauthorized party obtains issued link | Exposure bounded by narrow scope/TTL; model evaluates link-sharing risks |
| Over-scoped worker query | Worker runs query missing tenant predicate | Query/secondary defense blocks; test catches flaw |
| Temporary files | Job crashes at 70% upload | No public/downloadable file; temp artifacts purged |
| CSV formula injection | Customer name starts with `=` or similar prefix | Exported safely as literal text for target reader |
| PDP unavailable | Timeout during submit or download | Never bypasses authorization |
| DLP misses payload | Compressed or transformed sensitive dataset | Source permissions and controls still prevent violations |

### 11.2. Architectural Challenge Questions

Reviewers should ask:

- Why does this user **need an export** instead of viewing aggregated results in-app?
- How are read permissions separated from copy-creation permissions?
- **Where** are tenant/row/column limits enforced, and can any path bypass them?
- Where do files live on completion, failure, and expiry? Who can list/download/restore?
- If jobs queue for hours and user privileges drop mid-flight, what happens at each stage?
- When sharing download links, who can actually use them and does revocation match sensitivity?
- Can BI tools, logs, backups, query consoles, list APIs, or admin panels export data via side doors?
- Do audits prove **who actually downloaded or transmitted data** without storing secrets in logs?

## 12. Implementation Checklist

- [ ] Inventoried all export, egress, log, backup, bulk-API, ETL, and operational endpoints.
- [ ] Classified data and documented owners, purposes, recipients, and retention.
- [ ] Defined dedicated `export`/`share` actions checking subject, tenant, object, purpose, and approvals.
- [ ] Default deny whenever metadata, policies, or approvals are missing or dependencies fail.
- [ ] Server enforces column allowlists, row caps, time windows, tenant isolation, file sizes, cumulative quotas, and concurrency.
- [ ] Workers hold workload identities, never receive user tokens in queues, enforce scope, and recheck per policy.
- [ ] Files reside in private encrypted storage with key governance, owner/tenant metadata, TTLs, and temp-file cleanup.
- [ ] Downloads and metadata reads verify permissions independently; signed URLs (if used) enforce short TTLs, tight scopes, and leak controls.
- [ ] Payloads, tokens, and secret URLs are omitted from logs; decisions, creations, downloads, shares, and revocations are audited.
- [ ] Mitigated CSV/formula injection and user-controlled content in exported formats.
- [ ] Tested cross-tenant isolation, job ID guessing, mid-flight revocation, queue/storage/PDP failures, and cumulative quotas.
- [ ] Implemented anomaly detection, incident playbooks, and copy-cleanup verification across lifecycles.

## Key Takeaways

**Data export is a distinct security action** because it turns controlled records into portable copies capable of leaving system boundaries. Controls must span the entire lifecycle—from request submission, data querying, file generation, storage, and download/sharing through revocation and deletion. Secure systems **narrow scope by default**, re-verify authorization across trust boundaries, block exports whenever mandatory conditions fail, and preserve clean auditability—turning secure design principles into verifiable architectural requirements prior to deployment.
