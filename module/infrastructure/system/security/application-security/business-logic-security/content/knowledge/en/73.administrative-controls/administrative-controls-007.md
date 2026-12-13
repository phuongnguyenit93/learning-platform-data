# Administrative audit export

In the **Administrative Controls** chapter, administrative audit export is the process of producing a dataset for investigating, reconciling, or reviewing administrative operations. The data may involve price changes, permission grants, approvals, refunds, limit adjustments, and exception interventions.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is protecting the business rules of the export function itself: which events the caller may export, which fields, for what purpose, at what time, and who may receive the output. Someone permitted to view an administrative screen is not necessarily permitted to download the entire system history.

After this lesson, you can:

- Define invariants for export scope, integrity, and lifecycle.
- Design permissions by tenant, object, and data field at each processing step.
- Produce exports with clearly documented time ranges, snapshots, and completeness limits.
- Combine state machines, transactions, idempotency, and workers to prevent wrong or duplicate processing.
- Protect files, verify manifests, and test logic abuse scenarios.

Role names, identifiers, limits, and durations in this lesson are design examples. Retention, classification, and data-sharing policies must be defined by the organization for the concrete system.

## 1. Why is audit export a sensitive operation?

Suppose an administrator of `TENANT-A` is allowed to view price-adjustment history within their own tenant. The UI has a tenant filter, but the export API only checks the `ADMIN` role. When that person omits the tenant parameter or swaps it to `TENANT-B`, the worker queries the entire audit store and generates a downloadable file.

The UI may still show the right data, while the export function has exposed another tenant's history. The file might also contain before/after values, personal information, handling reasons, and internal references absent from the screen.

Common abuse patterns include:

- Expanding scope through filters, pagination, legacy endpoints, or background tasks.
- Requesting an export while permitted and downloading the file after permissions are revoked.
- Guessing `jobId` or `artifactId` to download someone else's export.
- Injecting content into logs so formulas execute when investigators open CSV files.
- Making a file look complete even when failed pages were skipped or rows capped.
- Creating multiple similar jobs to harvest data or exhaust resources.
- Modifying both the file and manifest together to cover tracks.

Audit export can also distort investigations in the opposite direction: an incomplete or mis-scoped export leads viewers to conclude an action never happened. Therefore, both disclosed data and the meaning conveyed by the export must be protected.

## 2. Export workflow invariants

| Invariant | Enforcement meaning |
|---|---|
| Exact data scope | Every record lies within the event set the recipient is authorized to access |
| Exact fields | Every field and nested datum is authorized for disclosure per policy |
| Filters never expand permissions | User-supplied conditions only narrow the permitted set |
| Preserved provenance | Exported data links back to source events and recording sources |
| Accurate completeness description | Export states time window, snapshot, sources, and missing parts |
| History untouched | Exporting never updates or deletes source audit events |
| Only valid results published | Incomplete, expired, revoked, or unauthorized files cannot be downloaded |
| Safe deduplication | Retries do not produce conflicting results under the same job |
| Auditing of exporting | Creation, approval, processing, publication, and downloads emit matching events |
| Resource limits | Job count, query duration, size, and file lifecycle are controlled |

Data scope can be expressed as:

```text
eligibleEvents =
    authorizedAuditScope(principal, purpose, currentPolicy)
    INTERSECT requestedFilters
    INTERSECT frozenDatasetBoundary

exportedRecord = approvedFieldProjection(event)
```

If a caller requests an unauthorized scope, the design must clearly specify rejecting versus narrowing with notice. In this lesson's example, out-of-scope requests are rejected so users do not mistakenly believe they received all requested data.

An empty result set only proves no matching events were found within the queried scope and described snapshot. It does not prove every source across the entire system never had such an action.

## 3. Designing permissions by event, object, and data field

### 3.1. Separating capabilities

| Capability | Example | Scope to verify |
|---|---|---|
| Create export request | Create job for price-change history | Tenant, event types, time range, purpose |
| Approve sensitive export | Approve adding identifying data in an investigation | Specific proposal, recipient, sensitivity level |
| View job status | View progress of assigned request | Owner or shared group |
| Download result | Receive data for a ready artifact | Current permissions for full scope and fields in file |
| Share or transfer | Deliver export to investigation team | Recipient, storage target, and sharing policy |
| Manage lifecycle | Cancel job or clean expired files | State, retention, and operational authority |

Worker operational privileges do not turn into requester data privileges. Workers read data on behalf of an authorized job, using stored and re-verified scope.

OWASP recommends least privilege, deny by default, and checking permissions on every request. This applies equally when requests arrive via APIs or paths outside the main UI. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 3.2. Do not infer tenant from actor name

Internal staff may operate across multiple tenants. Filtering `actorId` for that staff member and exporting all events would expose other tenants. Scope must rely on resource context and event visibility rules, not just actor identity.

Events involving multiple tenants or shared resources need dedicated rules: which records are visible, which fields require masking, and who can view global context. Never copy full payloads to every tenant merely because they were jointly involved.

Audit permissions do not necessarily match current object viewing permissions either. A deleted or transitioned order still has history worth viewing. Define historical access permissions and scope metadata as of event time, rather than simply joining against current business tables and silently dropping records.

### 3.3. Before and after fields are major leak vectors

Fields like `before`, `after`, `metadata`, or `requestBody` can contain data of mixed sensitivity levels. Permitting export of the `after` field name does not authorize exporting every nested property inside it.

Use per-event-type schemas and allowlists of permitted fields. For instance, `PRICE_OVERRIDE` might export prior price, new price, currency, and structured reason code without including full customer records or payment payloads.

If identifiers must be pseudonymized, evaluate linkability across records and across exports. Pseudonyms can still be sensitive data when combined with other information. Never assume replacing email with a stable string eliminates all re-identification risk.

## 4. Locking a verifiable export plan

Do not let workers assemble scope from loose parameters in messages. When creating a job, the server should persist a normalized, authorized plan.

```json
{
  "jobId": "EXP-7307",
  "requesterId": "ADMIN-17",
  "tenantScope": ["TENANT-A"],
  "purposeCode": "INVESTIGATE_PRICE_OVERRIDE",
  "caseRef": "INV-204",
  "eventTypes": ["PRICE_OVERRIDE", "ADMIN_APPROVAL_DECIDED"],
  "timeFilter": {
    "field": "occurredAt",
    "fromInclusive": "2026-11-20T00:00:00Z",
    "toExclusive": "2026-11-21T00:00:00Z"
  },
  "projectionVersion": "audit-export-price-v2",
  "policyVersion": "admin-audit-export-v4",
  "format": "JSONL",
  "schemaVersion": "audit-event-export-v3",
  "deliveryMode": "AUTHENTICATED_DOWNLOAD",
  "planVersion": 1,
  "artifactExpiresAt": "2026-11-23T03:00:00Z"
}
```

This is illustrative data, not a request where clients may arbitrarily set every field. The server derives the requester, checks tenants, selects valid projections, and determines expirations per policy.

Filters use a half-open interval `[fromInclusive, toExclusive)` so adjacent periods stitch without duplicating boundary points. The UI must display timezones and conversions clearly; "the 20th in local time" may not match the 20th in UTC.

Fields affecting content or recipients must be part of the plan. Changing time range, tenants, event types, projection, a format with different disclosure levels, or delivery destination requires a new version and re-evaluating permissions, quotas, and approvals if any.

A plan hash aids change detection and idempotency matching. It does not prove the plan is authorized. Authorization decisions and the referenced plan must reside in protected storage.

## 5. Snapshots, event timestamps, and completeness

### 5.1. Two timestamps answering two different questions

| Field | Question | Example |
|---|---|---|
| `occurredAt` | When did the source record the event as occurring? | Admin changed price at 10:00 |
| `recordedAt` | When did the audit store receive or durably persist it? | Collector received at 10:03 |

An event occurring inside an investigation window may arrive at the store after the job has started. Furthermore, source clocks may drift. Exports must state which timestamp they filter on and up to which ingestion boundary data is covered.

For example, a job exporting by `occurredAt` for the 20th using a snapshot taken on the 22nd does not include a 20th event arriving on the 23rd. A later supplementary export can contain more records even though source data was never edited.

### 5.2. Creating stable data boundaries

Data-store snapshots, immutable segment manifests, or per-source watermarks can be used if the platform provides matching guarantees. Understand the concrete mechanism rather than storing one timestamp and calling it a snapshot.

With multiple sources, a set of per-source offsets or boundaries usually does not create an atomic global point in time. Manifests must document that limitation. Sequence numbers only make safe boundaries when the system guarantees ordering across sequence assignment, commit, and visibility; raw `MAX(id)` alone can miss late-committing rows.

When multiple pages are needed, use deterministic ordering plus a tie-breaker for equal timestamps, such as `(occurredAt, eventId)`, within the same snapshot. Offset pagination over a mutating set can drop or duplicate records.

### 5.3. Row counts do not prove historical completeness

Row counts check an artifact against the export plan. They do not prove application sources emitted every log, collectors dropped no events, or filters had no bugs.

Distinguish:

- **Completeness within snapshot:** All records matching filters and projection within the locked boundary were exported.
- **Source coverage:** Which services or partitions participated, and which sources failed or lagged.
- **Real-world activity completeness:** May require reconciliation against business transactions or independent sources.

If a mandatory source is unavailable, the example requires the job to fail or wait. If a product permits partial exports, status and manifest must explicitly state missing portions; never silently label them complete.

## 6. Export schemas must support traceability while limiting disclosure

An administrative audit record can be represented as:

```json
{
  "schemaVersion": "audit-event-export-v3",
  "eventId": "EVT-8821",
  "tenantId": "TENANT-A",
  "occurredAt": "2026-11-20T10:00:00Z",
  "recordedAt": "2026-11-20T10:00:02Z",
  "sourceService": "pricing-service",
  "actor": {
    "type": "HUMAN_ADMIN",
    "id": "ADMIN-23"
  },
  "action": "PRICE_OVERRIDE",
  "object": {
    "type": "ORDER_LINE",
    "id": "LINE-441"
  },
  "change": {
    "before": {"priceMinor": 100000},
    "after": {"priceMinor": 90000},
    "currency": "VND"
  },
  "result": "SUCCEEDED",
  "reasonCode": "APPROVED_PRICE_CORRECTION",
  "approvalRequestId": "APR-908",
  "operationId": "OP-661",
  "correlationId": "CORR-504"
}
```

In this example, the currency convention is one `Minor` unit equals one VND. Real systems must carry consistent currency-unit metadata.

Identifiers serve different relationships:

- `eventId` identifies the event, aiding deduplication or reconciliation.
- `operationId` links steps of one business effect.
- `approvalRequestId` links authorization decisions to operations.
- `correlationId` helps connect events within an interaction or workflow.

Never infer completion from a "request received" event. With asynchronous processing, distinguish `REQUESTED`, `ACCEPTED`, `SUCCEEDED`, `FAILED`, or schema-defined states. A successful approval record does not prove the final operation succeeded either.

OWASP recommends logging sufficient context on time, subject, action, and outcome, protecting access and integrity, and masking or excluding sensitive data when extracting. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Projections need versioning so recipients understand what was kept, transformed, or omitted. When masking a field, document the rule in the schema or manifest so readers do not mistake masked values for genuinely null source values.

## 7. State machine of an audit export job

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING_APPROVAL: Approval required
    REQUESTED --> QUEUED: Sufficient permission and no separate approval needed
    PENDING_APPROVAL --> QUEUED: Approved exact plan
    PENDING_APPROVAL --> REJECTED: Rejected
    PENDING_APPROVAL --> EXPIRED: Wait expired
    QUEUED --> RUNNING: Worker claims valid lease
    RUNNING --> READY: Completed and artifact published
    RUNNING --> FAILED: Failed to produce valid output
    REQUESTED --> CANCELLED: Cancelled
    PENDING_APPROVAL --> CANCELLED: Cancelled
    QUEUED --> CANCELLED: Cancelled
    RUNNING --> CANCELLED: Coordinated cancellation
    QUEUED --> REVOKED: Lost authorization eligibility
    RUNNING --> REVOKED: Lost authorization eligibility
    READY --> REVOKED: Permission or decision revoked
    READY --> EXPIRED: Result retrieval window expired
```

`READY` means the artifact is finalized, verified, and bound to the job per plan. It does not mean everyone knowing `jobId` may download it.

Downloads should be recorded as separate events or records. An artifact may be downloaded multiple times per policy, so do not default to transitioning the whole job to a terminal state on the first download. If business rules allow only one download, define whether "once" means authorizing transfer, starting transfer, or confirming receipt; each choice behaves differently on disconnect.

Retryable errors must be separated from terminal failures. When creating a new attempt, retain prior attempts and keep the exact plan and snapshot while still valid. If the snapshot expired or scope needs changing, create a new job rather than silently generating different data under the same result.

State transitions must be server-controlled. APIs must never allow clients to set `READY` or attach an arbitrary object storage key as a valid artifact.

## 8. Transactions, idempotency, and workers

### 8.1. Creating the job alongside its processing message

A local transaction can save:

- Normalized plan and referenced permission decision.
- Job with its initial state.
- Idempotency record.
- Quota reservation per policy.
- Audit event and outbox event for queue dispatch.

If the transaction rolls back, no job is considered accepted. Outboxes prevent saving a job while losing the worker dispatch message. Consumers still must handle duplicate deliveries.

Illustrative idempotency constraint:

```text
UNIQUE(tenant_scope_owner, requester_id, action, idempotency_key)

Stored value:
  canonical_request_digest
  job_id
```

`tenant_scope_owner` is the administrative scope resolved on the server, never an arbitrary tenant string declared by the client. The digest covers fields affecting content and recipients, such as filters, projection, format, and authorized destination.

Same key and same content returns the same job after verifying result-view permissions. Same key with different content must report a conflict. With a new key for the same query, the product may allow a new job while still enforcing quotas and anti-abuse policies; identical queries must not be treated as permanently pre-authorized.

### 8.2. Workers need verifiable single ownership

Workers claim jobs via leases or atomic claim mechanisms. If a lease expires, the old worker may still be running. Each ownership needs a generation ID or fencing token so publication actions from a stale worker are rejected.

Files under construction are written to private staging keyed by job and attempt, disallowed for download. After writing completes, the system checks record count, byte size, digest, and manifest. Transitioning the job to `READY` uses a conditional update matching current state and fencing token.

A simple recovery when interrupted is creating a new attempt and exporting from the start against the still-valid snapshot. For multi-chunk exports, checkpoints must link exact completed chunks, cursors, and record counts; merely appending to a file and advancing a cursor separately risks losing or duplicating data on crash.

### 8.3. Java-style pseudocode

The snippet below illustrates checkpoints, not directly runnable Java code. Object storage and databases do not share a single transaction.

```java
void runExport(JobId jobId) {
    Lease lease = jobs.claimWithFencingToken(jobId);
    ExportPlan plan = jobs.loadFrozenPlan(jobId, lease);

    authorization.requireStillAllowed(plan.requester(), plan);
    approval.requireValidWhenNeeded(plan);
    SnapshotRef snapshot = snapshots.obtainOrResumeFor(jobId, plan, lease);
    StagingArtifact staging = artifacts.createPrivateAttempt(jobId, lease);

    try {
        var cursor = snapshot.startCursor();
        while (true) {
            jobs.requireActiveLeaseAndNotCancelled(jobId, lease);
            authorization.requireStillAllowed(plan.requester(), plan);

            var page = auditStore.readAuthorizedPage(
                snapshot, plan.boundScope(), plan.filters(), cursor);
            for (var event : page.events()) {
                var record = projection.applyAllowedFields(event, plan);
                staging.writeEncodedRecord(record);
            }
            if (page.isLast()) break;
            cursor = page.nextStableCursor();
        }

        var sealed = staging.finishAndVerify();
        var manifest = manifests.createFor(plan, snapshot, sealed);
        publication.commitReadyIfLeaseAndAuthorizationStillValid(
            jobId, lease, plan, snapshot, sealed, manifest);
    } catch (Exception failure) {
        jobs.recordAttemptFailureIfStillOwner(jobId, lease, failure);
        artifacts.schedulePrivateAttemptCleanup(staging.reference());
        throw failure;
    }
}
```

The contracts behind this pseudocode must be explicitly implemented:

- `boundScope` is server-authorized and cannot be widened by user filters.
- `readAuthorizedPage` enforces row restrictions at the source; never read everything and rely only on the UI to filter.
- Projection handles nested data too, matching the locked schema and policy.
- Checking permissions per page narrows the read window after revocation; exact guarantees still depend on the permission service's consistency mechanism.
- `commitReadyIfLeaseAndAuthorizationStillValid` coordinates job state, lease generation, and authorization conditions per the defined contract. If permissions live in a remote service, use versioning or scoped time-bounded decisions; a network call before commit does not create global atomicity.
- Cancellation or revocation winning before publication must cause publication to fail.
- Stale workers may only clean artifacts belonging to their own attempts, never delete the winning attempt's file.
- Failure after upload but before commit leaves orphaned staging files; bounded cleanup tasks handle them.

The goal is that at most one artifact is published as the job's current result. During retries, multiple private staging files may exist; uniqueness of the published result does not mean only one physical file ever existed.

### 8.4. Export approvals must bind to the exact plan

If sensitive exports require an independent approver, the decision must bind to plan version, scope, projection, recipient, purpose, and expiration. An approval for one tenant does not let the worker export system-wide.

Changing these attributes requires re-evaluation and re-approval. Approvals also must not authorize datasets beyond what policy permits granting through that path.

## 9. Secure file distribution and downloading

### 9.1. Re-verifying the entire artifact before download

Download endpoints need to verify:

1. The caller is authenticated and authorized to access the job.
2. The job is `READY`, and the artifact is neither expired nor revoked.
3. The caller is currently permitted to receive all tenants, event types, and fields present in the artifact.
4. Required approvals or sharing decisions remain valid.
5. The artifact references the exact published job, manifest, and version.
6. Download quotas or single-download rules are applied atomically if present.

If a user's scope shrinks after file creation, you cannot merely hide the download button. In this example, the old file is blocked and a new export is required under current permissions. Downloading an over-privileged file and expecting the client to redact it fails to preserve data boundaries.

Unpredictable identifiers reduce guessing, but do not replace authorization. Filenames, statuses, row counts, and error messages can also leak record existence; APIs must handle them consistently per authorized scope.

### 9.2. Pre-signed URLs and revocation capability

Pre-signed URLs typically act as bearer access transferable to anyone holding the URL during its validity window, depending on storage mechanics. If used, require short lifetimes, exact destinations, and appropriate restrictions. Never log active URLs or place them in widely readable locations.

Do not assume revoking application permissions instantly invalidates all issued URLs. Understand the storage provider's revocation capabilities. For data needing download-time access control, an authenticated download gateway or distribution mechanism that re-checks permissions may be more appropriate.

Checks at download start also need a clear contract for transfers already in progress. The system may allow authorized transfers to finish or actively abort them where supported; never promise byte-level instant cutoffs if architecture lacks that capability. Once recipients download data, revoking permissions does not delete copies they already hold.

### 9.3. Protecting artifacts and notifications

Storage repositories require restricted access permissions, appropriate encryption at rest and in transit, and separation between staging-write, publication, and download permissions. Workers should hold only privileges needed for their pipeline.

Download responses should use safely system-generated filenames, proper content types, and cache policies matching sensitivity. File contents must never be rendered as trusted HTML pages by the application.

Completion notifications may contain the job ID and a link back to an authenticated page. Creating an export does not implicitly authorize sending data or downloadable links to external destinations. Transferring to third parties is an action requiring separate authorization.

## 10. Manifests, digests, and limits of integrity evidence

Manifests describe how an artifact was created and how to verify it. Useful fields include:

| Group | Illustrative fields or info |
|---|---|
| Identity | `jobId`, `artifactId`, attempt, plan version |
| Scope | Tenants, event types, normalized filters, timestamp field |
| Data boundary | `snapshotRef`, per-source boundaries, freeze timestamp |
| Representation | Format, encoding, schema, projection, masking rules |
| Output | Record count, byte size, chunk list and ordering if any |
| Integrity | Digest algorithm, digest of exact artifact bytes or each chunk |
| Coverage | Covered sources, missing sources, late events, known limits |
| Accountability | Requester, referenced approval decision, generating service |
| Lifecycle | Creation time, retrieval deadline, classification, retention policy |

Define clearly whether digests apply to the delivered compressed file or uncompressed data. If both exist, field names must clearly distinguish them. A manifest signature should cover critical attributes, including digest, scope, snapshot, and artifact ID.

Recipients can verify in sequence:

1. Match job, scope, and schema against the actual request.
2. Recompute the digest of the exact file received.
3. Verify the manifest via signature or a reference value obtained from an independent trusted channel.
4. Check record count and schema format conditions.
5. Read coverage limitations before drawing business conclusions.

A digest placed alongside a file only detects tampering relative to that reference value. If an attacker can modify both, comparison may still succeed. Signatures tie manifests to a trusted issuing key, yet do not prove the source system logged completely or error-free.

For internal evidence preservation needs, manifests, generation history, and delivery history can be stored in write-restricted stores or appropriate tamper-evident mechanisms. When viewer-friendly formats transform data, document transformations and maintain links to the approved representation; never silently alter values and call them raw originals.

## 11. Choosing formats and preventing audit data from becoming executable content

### 11.1. JSON Lines for structured data

JSON Lines, often written JSONL, represents each record as one JSON value per line. Use serializers that properly handle newlines, quotes, and control characters inside values; never concatenate strings manually.

For example, user-entered reasons containing newlines must be escaped inside JSON strings. They must not forge an extra line resembling a system-issued event. When counting records, use a schema-aware parser rather than grepping for strings resembling `eventId`.

JSONL is convenient for automated reconciliation, yet recipients must still treat it as untrusted data. When forwarding into HTML, spreadsheets, or commands, encode and validate for the new context.

### 11.2. CSV carries spreadsheet formula risks

A price-adjustment reason could be entered by a user as `=1+1`. When that value enters CSV and opens in a spreadsheet, the software may interpret it as a formula. Simply wrapping values in CSV quotes does not guarantee plain-text interpretation.

OWASP describes formula injection risks and notes there is no universal CSV sanitization suitable for all spreadsheet applications and downstream processors. See [OWASP CSV Injection](https://community.owasp.org/attacks/CSV_Injection).

Designs should clarify whether exports serve programs or spreadsheet users:

| Need | Approach |
|---|---|
| Programmatic reconciliation | Prefer strictly typed schemas, keeping data within authorized contract |
| Opening in spreadsheets | Produce representations tested against target apps, handling formula-risk text fields |
| Both needed | Provide named representations with explicit transform rules and separate digests per artifact |

If CSV is chosen, use a CSV library handling delimiters, quotes, and newlines properly. Also define a dedicated strategy for untrusted text fields, checking control characters and patterns target apps might interpret as formulas. Valid numeric values need explicit types and formatting rules, avoiding conflating every minus sign with attack data.

One option is omitting free-form text fields from default CSV exports or using spreadsheet formats supporting explicit text cell types. Any prefixing or transformation must be documented; never apply one escape rule and claim safety across all readers, re-saves, and subsequent imports.

### 11.3. Preserving semantics across transformations

Viewer formats may round numbers, convert timezones, mask identifiers, or render nulls as display strings. Distinguish source data, authorized projection, and presentation.

For instance, money must retain currency and units; timestamps must keep offsets or UTC convention; long identifiers must avoid being cast to numbers by spreadsheets and losing digits. If transformation changes bytes, the source version's digest cannot serve as the display version's digest.

Never include passwords, access tokens, or secrets in exports under the excuse of "needing raw originals." Such data must be controlled starting from logging design and remediation policies for accidental capture.

## 12. Resource limits and preventing export abuse

Audit exports usually cost far more resources than viewing a single page of data. A permission-valid request can still cause harm if queries are overly broad or run continuously in loops.

Illustrative limits may include:

- Maximum time window per role and purpose.
- Queued and running job limits per user, tenant, and system-wide.
- Per-job record count, byte size, read duration, and CPU time.
- Data scan budgets, retry counts, and download counts.
- Aggregate quotas per time window to prevent splitting requests.

Concrete numbers must derive from system capacity and business needs. Pre-checks on estimates reject early, yet runtime limits remain necessary because estimates can be wrong.

When limits are exceeded, never silently truncate the file and report completion. In this example, the job halts and publishes no complete artifact. If the product supports segmented exports, create segments with explicit boundaries and manifests, plus authorized continuation mechanics.

Reserving and releasing quotas must be atomic or follow defined consistency guarantees. Two concurrent requests must not both pass `activeJobs < limit`. Retries of the same job must not increment or release the same quota allocation multiple times.

Using different idempotency keys must not let callers bypass aggregate quotas. Additionally, caching or reusing artifacts must bind to exact data scope, projection, snapshot, and authorized recipient. Never reuse a file solely because two requests share the same time filter.

Job cancellation must set an observable state and stop workers cooperatively. Simply dropping a message or closing a browser connection does not prove workers stopped reading and uploading data.

## 13. Retention, deletion, and auditing the export activity itself

### 13.1. Distinguishing source data from exports

Source audit logs and downloadable artifacts may have different retention periods. A file for one investigation may expire for download long before source history does. Conversely, records under legal or compliance hold may require separate management mechanisms.

Define lifecycles for:

- Jobs and scope-describing metadata.
- Staging files, incomplete chunks, and orphaned artifacts.
- Published artifacts and alternate format versions.
- Manifests, approval decisions, and delivery history.
- Copies, downstream exports, and backup data per relevant policy.

Setting a job to `EXPIRED` blocks downloads at the business layer, but does not prove object storage deleted the bytes. Cleanup jobs must log outcomes and retry on failure. Retrieval expiry also does not authorize deleting data subject to organization-enforced preservation holds.

Exporting must never bundle cleanup or mutation of source logs. Source retention workflows must be separately managed pipelines independent of a user successfully downloading a file.

### 13.2. Recording lifecycle events

Event types can be defined as:

```text
AUDIT_EXPORT_REQUESTED
AUDIT_EXPORT_APPROVAL_DECIDED
AUDIT_EXPORT_STARTED
AUDIT_EXPORT_PUBLICATION_SUCCEEDED
AUDIT_EXPORT_FAILED
AUDIT_EXPORT_CANCELLED
AUDIT_EXPORT_REVOKED
AUDIT_EXPORT_DOWNLOAD_AUTHORIZED
AUDIT_EXPORT_DOWNLOAD_STARTED
AUDIT_EXPORT_DOWNLOAD_COMPLETED
AUDIT_EXPORT_ARTIFACT_DELETED
```

Each event needs job ID, actor or service, scope reference, plan version, timestamp, and appropriate outcome. Use artifact IDs or digest references rather than logging whole files, active URLs, or sensitive contents.

Event names must match observability. Server download authorization does not prove recipients received all bytes; completed transfer does not prove they read the contents. If delivery receipts are needed, define that as a separate step.

Exports do not need modifying after every download to append events about themselves. Events occurring after the snapshot belong to source history and can be queried or exported in another period. This keeps published artifact digests stable and prevents self-referential append loops.

### 13.3. Monitoring anomalous signals

Useful signals include repeated out-of-scope requests, bursts of small time windows achieving wide coverage, downloading many artifacts, jobs altering delivery targets, or repeated access attempts post-revocation.

These signals must be evaluated alongside legitimate investigation context. Exporting large volumes alone does not establish fraud. Systems should have alert routing, owners, and controlled suspension or revocation procedures.

## 14. Testing logic attack scenarios

The table below is a specification for building tests in authorized environments. Inspect artifact contents, storage states, and real effects—not merely HTTP codes.

| Scenario | How to construct test condition | Expected result |
|---|---|---|
| Tenant tampering | User A requests tenant B | Rejected, no artifact containing B generated |
| Omitting tenant filter | Send request with missing or empty tenant | Server still applies mandatory scope, never treats as system-wide |
| Expanding via OR condition | Craft filter with query-widening branch | Permission scope intersects the entire expression, never bypassed |
| Multi-tenant actor filter | Actor has events in both A and B | Only data within authorized scope appears |
| Nested field leak | Embed sensitive data in `after` or `metadata` | Projection keeps exact field list, no leaks via nested payload |
| Cross-tenant event | Record references multiple resources across tenants | Applies defined visibility and masking rules |
| Deleted object | Audit exists while business table lacks matching row | Historical permissions handled properly, neither dropped nor opened |
| Guessing job and artifact | Another person uses valid identifiers | Cannot download or view metadata out of scope |
| Permission lost while queued | Revoke permission before worker reads | Job blocked or revoked per contract |
| Permission lost while running | Narrow scope before publication | No over-privileged data published |
| Permission lost before download | Artifact `READY` then revoke permission | Download endpoint rejects per current permissions |
| Approval mismatches plan | Approve A then switch to B or widen fields | Old decision cannot be used |
| Same key, different content | Change time or projection while keeping key | Conflict reported, wrong result not reused |
| Duplicate message delivery | Two consumers receive same job | Claim and fencing prevent wrong competing publication |
| Stale worker wakes up | Old lease expired after new worker claimed | Old worker cannot publish or delete winning artifact |
| Crash before publication | Upload finishes then stops before commit | File stays private, job not `READY`, cleanup or retry path exists |
| Concurrent cancellation | Cancel immediately prior to publication step | Outcome obeys conditional update and commit ordering |
| Equal timestamps | Multiple events share `occurredAt` at page boundary | Neither dropped nor duplicated thanks to deterministic snapshot order |
| Late-arriving events | Insert old event into store post-snapshot | Artifact preserves snapshot; manifest does not claim late data included |
| Source read failure | One partition or service unavailable | No fake complete export published; missing parts stated if permitted |
| Exceeding row limit | Result larger than limit | Not silently truncated and reported complete |
| Concurrent quota exhaustion | Submit multiple jobs racing for same quota | Aggregate limit still enforced |
| CSV formula injection | Text field contains formula-like data | Representation handled per contract and tested on target apps |
| Log injection | Values contain newlines, delimiters, and quotes | Does not forge extra records or break structure |
| Tampering with artifact | Flip one byte post-publication | Digest verification catches mismatch |
| Tampering with both file and manifest | Alter content and adjacent digest | Trusted reference or signature check detects discrepancy |
| Downloading expired file | Request download after retrieval deadline | Blocked; never rely on UI hiding button |
| Old URL after revocation | Use URL issued prior to revocation | Behavior matches documented revocation capability, without promising beyond storage limits |
| File cleanup failure | Storage temporarily fails deletion | Still denies download due to expired state; cleanup retries with trace |

For concurrency testing, synchronize timing so flows genuinely contend for quotas, leases, or publication. Afterward, inspect published artifact count, job state, snapshot metadata, staging objects, and per-record content.

Include valid baseline cases: an authorized person exports exact scope, pages have no duplicates or gaps, projection is accurate, manifest verifies, retries return the same job, and downloads succeed while valid. A system that only blocks requests without completing valid flows fails operational goals.

## 15. End-to-end example and design criteria

Suppose `ADMIN-17` is authorized to investigate price changes for `TENANT-A`, using a projection masking unnecessary fields. They need audits for November 20, 2026 UTC under case `INV-204`.

| Step | Processing | Data or conditions to preserve |
|---|---|---|
| 1. Create request | Normalize filters and check permissions | Window `[2026-11-20T00:00Z, 2026-11-21T00:00Z)` |
| 2. Accept job | Persist plan, quota, idempotency, and outbox | `EXP-7307`, plan version 1 |
| 3. Freeze data | Worker captures snapshot and records source coverage | Snapshot plus known ingestion boundaries |
| 4. Build artifact | Scoped read, apply projection, encode JSONL | Private staging file per attempt |
| 5. Verify and publish | Match plan, current permissions, lease, count, and digest | One current artifact with manifest |
| 6. Download | Check current permissions over entire artifact | Never rely solely on past job-creation permissions |
| 7. Reconcile | Recipient verifies file and reads coverage limits | Conclusions strictly within described scope |
| 8. Expire | Block downloads and purge per policy | Cleanup result and export history recorded |

If `ADMIN-17`'s permissions narrow before step 6, the old export cannot be downloaded under the illustrative policy. If a Nov 20 event arrives at the store after step 3, a supplementary job with a fresh snapshot may be needed. Both cases represent changes in authorization and data coverage, never reasons to silently alter a published artifact.

When designing administrative audit export, answer:

- Who may export, receive, and share which tenants, events, and fields?
- Do filters, projections, and approvals bind to the exact same plan?
- What does the snapshot actually guarantee, which sources were uncovered, and how do recipients learn those limits?
- Can retries, cancellations, revocations, and competing workers cause wrong published files?
- Which trusted value underpins integrity checks, and is it distinguished from historical completeness?
- How are files received, stored, expired, and deleted?
- Can the export activity itself be traced without writing extra secrets into logs?

A trustworthy audit export must connect **authorized scope → immutable plan → explicit data boundary → verifiable artifact → still-authorized recipient → traceable lifecycle**. This chain enables the feature to support investigations while upholding the system's business and data boundaries.
