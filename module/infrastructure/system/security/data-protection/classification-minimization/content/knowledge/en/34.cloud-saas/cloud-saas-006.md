# SaaS Export: Safe, Minimal, and Verifiable Cloud Data Extraction

An enterprise uses a SaaS platform to manage appointments and customer support. The operations team needs to export a monthly appointment cancellation rate report, the support team occasionally needs to export a specific ticket for a contracted partner, and the integration team wants to sync data to another analytics service. The **Export** button in the UI is very convenient: a single click can produce a CSV containing hundreds of thousands of emails, phone numbers, support notes, customer IDs, classification labels, and internal metadata. The file is downloaded to a laptop, synced to a shared folder, forwarded via email, or ingested into another system. Afterward, deleting the file from the SaaS UI **cannot recall copies already downloaded**.

**SaaS export** is the **extraction of data or derived objects from a SaaS application/service beyond its routine management boundary**, via UI, API, bulk jobs, scheduled reports, integration connectors, webhooks, backups/migrations, or transfers to recipients. In data protection, the question is not just "did the export succeed?" but **who can export, what is exported, for what purpose, to where, in what form, how long it is kept, who governs copies, and how restriction/deletion is subsequently verified**.

This lesson belongs to the **Cloud and SaaS** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on inventory, classification, data minimization, purpose and sharing scope definition, masking, retention, deletion, log protection, copies, and test data across the lifecycle. Accordingly, SaaS export is treated as a **data responsibility handoff point**, not merely a file download button. No additional SPECIAL_NOTE applies to this lesson.

After this lesson, learners can:

- Distinguish **one-off/manual exports, scheduled reports, bulk APIs, incremental syncs, webhooks, data subject exports, backups, and SaaS-to-SaaS transfers**.
- Build an **export purpose and scope contract** specifying source, data classification, field allowlist, tenant/record scope, recipient, retention, and handling rules.
- Place **RBAC/ABAC, step-up authentication, service identities, OAuth scopes, approvals, dual control, and separation of duties** appropriately for the risk level.
- Apply **server-side projection, masking, controlled pseudonymization, aggregation, row filters, rate/volume limits, and data loss prevention**.
- Protect **export files, object staging, signed URLs, encryption, delivery, and client downloads** without mistaking access revocation for file deletion.
- Design **asynchronous, idempotent, consistent-snapshot exports with pagination/cursors, retries, expiration, and lifecycle states**.
- Govern **recipients/vendors, subprocessors, cloud regions, transfer registers, retention, revocation, audits, and deletion propagation**.
- Propose YAML policies, SQL allowlists, JSON manifests, Java/Spring Boot code, pseudocode, and Mermaid diagrams for export workflows.
- Address **CSV formula injection, file metadata, PDF redaction, backups/versioning, stale authorization, and multi-tenant leaks**.
- Practice threat modeling, testing, incident runbooks, KPIs, and acceptance checklists.

> **Limitations:** No single retention period or encryption/certification standard applies to all SaaS exports. Legal obligations, contracts, data subject rights, preservation holds, processing locations, and transfer safeguards must be determined in actual context. Policy examples, code, and identifiers are training models, not production configurations.

## 1. Why Is Export a High-Risk Boundary?

Data inside SaaS typically sits under centralized controls: SSO, MFA, audits, permissions, retention, backups, and network controls. When data is exported:

- A copy may reside on user devices **outside the same governance**.
- Export files may hold more fields than the UI displays.
- Download links may be shared or saved in access histories.
- Recipients may create secondary copies in email, drives, BI, ETL, AI, or partners.
- Data may leave evaluated storage regions and environments.
- Correction/deletion rules at the source do not automatically propagate to exported copies.
- Temporary files/bulk jobs may sit in storage longer than intended.
- CSV/PDF/JSON files can also carry sensitive metadata or embedded content beyond the main table.
- Export logs may inadvertently capture **raw filters, filenames, tokens, or PII**.

**An authorized Export button does not imply everything it can extract is approved.** Controls must cover user level, purpose, individual fields, individual rows, destination, and lifecycle.

### 1.1. Questions to Answer Before Building Export Features

1. **Which use case** requires data to leave SaaS? Is there an aggregate view, API lookup, or view-only alternative?
2. **Who submits the request**, and which records/fields are they authorized to access?
3. **Which data classes** does the export contain: public, internal, confidential, personal, secret?
4. Do **purpose and recipient** align with policies and contracts?
5. Are **volume and scope** bounded, or can one account dump every tenant?
6. **Where does export execute**, and what temporary copies are created?
7. **How do recipients store and use it**? Are there downstream/vendor/subprocessor parties?
8. **How is scope checked, denied, evidenced, and deleted** once the purpose ends?

### 1.2. Distinguishing Export Rights from View Rights

An employee authorized to view tickets in SaaS is not automatically authorized to download **all tickets as CSV**. Reading one record in a UI differs from bulk reading, exporting sensitive fields, sharing with external domains, or copying data for model training.

## 2. Forms of SaaS Export

| Form | Example | Distinct Risks |
|---|---|---|
| **Manual UI export** | Download CSV from dashboard | User selects overly broad scope, sends file outside system |
| **Scheduled export** | Nightly report | Long-lived credentials, job keeps running after permissions change |
| **REST/GraphQL API export** | Fetch multiple pages via token | Over-fetching, broad scopes, pagination, and rate limits |
| **Bulk asynchronous job** | Export large dataset to file | Staging, download URLs, timeouts, orphan objects |
| **Incremental sync** | Pull only records changed since cursor | Replay, deletes/tombstones, schema drift |
| **Webhook/event stream** | SaaS pushes events to consumer | Excess payload fields, retries, DLQs, and vendor copies |
| **BI/warehouse connector** | Sync tables to DWH | Warehouse staging/raw snapshots, field creep |
| **Report PDF/Spreadsheet** | File sent to leadership | Hidden sheets, formulas, metadata, and forwarding |
| **Attachment/package export** | Tickets + files + images | PII in PDF/OCR, archive paths, and file counts |
| **Data subject access/portability** | Data within valid request scope | Identity verification, recipient, scope of rights |
| **Migration/termination export** | Leaving SaaS to switch vendor | Full assets/copies, reconciliation, and decommissioning |
| **Backup-like export** | Tenant self-downloaded snapshot | Does not replace backup policy or restore testing |

### 2.1. Same Format, Different Purpose

A CSV containing monthly appointment totals and a CSV containing individual customer emails **cannot share the same policy** merely because both are `.csv`. Classification depends on content, granularity, linkability, and recipient.

### 2.2. Export Is Not Identical to Data Portability

A data subject's request for data under valid rights differs from an admin exporting data for vendor migration. Scope, verification requirements, legal basis, exceptions, formats, and deadlines can differ by law and contract. Never use a single "export all" endpoint for every workflow without dedicated policies.

### 2.3. Export Can Begin Simply by "Connecting an App"

An OAuth connector periodically reading and syncing data is a **continuous export stream**, even if no user clicks Download. You must inventory tokens, scopes, scheduled jobs, webhooks, and data sinks.

## 3. Trust Boundary Model for SaaS Export

~~~mermaid
flowchart TD
    A["Requester / SSO / service identity"] --> B["Export API / UI policy gate"]
    C["Purpose, classification, consent/authority registry"] --> B
    D["Tenant/record/field permissions"] --> B
    B --> E{"Approved scope?"}
    E -- "No / unclear" --> F["DENY / REVIEW"]
    E -- "Yes" --> G["Minimal field/row projection"]
    G --> H["Scoped export job + manifest"]
    H --> I["Encrypted temporary artifact"]
    I --> J["Authorized delivery channel"]
    J --> K["Recipient / device / SaaS integration"]
    I --> L["Artifact expiry/cleanup/verification"]
    K --> M["Recipient retention and onward sharing"]
    N["Audit metadata + DLP + monitoring"] --> B
    N --> H
    N --> J
    O["Source correction/deletion/change"] --> P["Downstream copy review"]
    P --> K
    P --> L
~~~

At least four boundaries require verification:

1. **SaaS source -> export service:** are these fields and rows truly authorized for reading?
2. **Export service -> staging artifact:** could temporary files be created outside policy?
3. **Artifact -> recipient:** right identity, transport channel, and location?
4. **Recipient -> subsequent copies:** retention, sharing, deletion, audits, and accountability?

### 3.1. An Export Request Must Never Become a New Permission

A client might send `includeAllFields=true`, `tenantId=other`, or `destinationUrl=attacker`. That is untrusted input and must never override server-side policy and verified identity.

### 3.2. Do Not Treat Export as a Routine GET Request

A bulk export can touch many records and data categories at once. Require an **export-specific permission**, volume constraints, approval, and monitoring rather than relying solely on single-resource `GET` rights.

## 4. Export Contract: Approved Purpose and Scope

A contract should include:

| Metadata | Meaning |
|---|---|
| **export_use_case_ref** | Valid purpose and action |
| **source_asset_ref/version** | Source and schema version |
| **requester/workload_ref** | Authenticated requesting principal |
| **tenant/record scope** | Permitted rows |
| **field allowlist** | Fields permitted for export |
| **classification/data categories** | Sensitivity level and protection requirements |
| **transformation/masking** | How data is reduced prior to export |
| **recipient/destination_ref** | Who/which destination receives it |
| **delivery method** | Download, API push, signed URL, encrypted transfer |
| **policy/approval version** | Decision and authorized approver |
| **retention/expiry ref** | Lifetime of temporary files and delivered copies |
| **downstream sharing rule** | Limits on re-sharing/subprocessors |
| **deletion/correction workflow** | How copies are handled when the source changes |
| **evidence/verification method** | How scope and outcomes are verified |
| **exception/escalation owner** | Who handles unmet conditions |

### 4.1. Example Contract for a Cancellation Report

**Eligible for export review:** reporting month, cancellation status, counts per facility at sufficiently large group sizes, within the requester's administrative scope.

**Excluded by default:** email, phone number, support notes, addresses, URLs containing tokens, customer IDs, or raw ticket contents.

### 4.2. Contracts Must Bind to Versions

If a **secondary_email** field is added to the source schema, export contract v2 must not automatically export it. Using `SELECT *` or serializing a full DTO allows data drift to bypass policy without anyone changing export code.

### 4.3. Recipient Is Part of Scope

The same dataset may be permitted for an internal BI system while prohibited from sharing with a marketing vendor. Never evaluate "is export allowed" apart from the **destination and recipient's purpose**.

## 5. Classifying Data Inside SaaS Export Files

| Data | Risk Level | Typical Controls |
|---|---|---|
| Non-sensitive public aggregates | Low per assessment | May not need heavy export approval |
| Internal operational metrics | Organizational | Restrict to approved teams/recipients |
| Customer contact email/phone | Personal/linkable | Field minimization, export-specific permission |
| Payment/financial records | Sensitive per content/context | Purpose, approval, encryption, retention |
| Authentication tokens/secrets | Highly sensitive | Never export into reports; rotate if exposed |
| Free-text support tickets | Hidden PII/secrets | Content review, redaction, controlled recipients |
| Attachments/PDFs/images | Potentially highly sensitive | Scan/classify, previews, metadata checks |
| Pseudonymous/stable IDs | Linkable | Do not call anonymous if re-linkable |
| Granular geo/time metadata | Quasi-identifiers | Generalization, necessity review |
| AI embeddings/derived labels | Depends on inference/linkability | Derived classification, scope, and deletion |
| Audit logs | Contains access/user/activity refs | Metadata minimization, restricted privileges |
| Backup-like full dump | Spans many data classes | Strong authorization, managed transfer and lifecycle |

### 5.1. Mixed Files Inherit the Strictest Sensitivity Tier

If a ZIP contains a public report alongside a SECRET CSV, you cannot treat the ZIP as PUBLIC. Inspect nested contents, manifests, file types, and account for parts that resist scanning.

### 5.2. Export Filenames and Metadata Can Also Leak PII

Names like `customer_email_john_....csv`, PDF properties, hidden spreadsheet tabs, CSV comments, embedded image EXIF, or ZIP entry names can expose data. Use server-generated opaque filenames, minimal metadata, and format-aware scrubbing/validation.

### 5.3. UI Masking Is Not Enough

A UI may display `a***@domain.example` while the export endpoint pulls raw database columns. Apply transformations/masking at the **data access/export projection boundary**, tested independently of the UI.

## 6. Export Permissions: RBAC, ABAC, and Separation of Duties

A sound policy separates:

- **record:view**: view a record in the UI.
- **report:export_aggregate**: export aggregate reports.
- **customer:export_contact_scoped**: export contacts for a verified purpose.
- **bulk:export_sensitive**: export high-risk datasets.
- **export:approve**: approve scoped requests.
- **export:execute**: run an approved job.
- **export:download**: read results as the authorized requester/recipient.
- **export:revoke**: disable delivery access when authorized.
- **export:audit_view**: view metadata/audits per role.
- **export:cleanup**: clean up temp artifacts per manifest.

### 6.1. RBAC Is Necessary, Not Sufficient

A "Support Admin" role might only cover tickets in organizational unit A. You must also check **tenant, region, record ownership, case assignment, data class, requested fields, recipient, purpose, policy version, and approval**. That requires ABAC/record-level scope (or equivalent).

### 6.2. Risk-Based Step-Up and Approval

A small aggregate export does not need the same ceremony as a full tenant dump. Sensitive exports may require step-up MFA, just-in-time elevation, independent approvers, business justification, expiry, watermarks, and recipient confirmation depending on risk.

**Two approvers** do not replace validating fields and destinations; approvals must bind to a concrete manifest.

### 6.3. Do Not Unconditionally Merge Approver and Executor

Someone authorized to approve scope need not have raw data read rights or unrestricted power to mint signed download URLs. Trusted executors only process approved requests; auditors verify evidence without altering job status.

### 6.4. Revocation and Job State

If a user account is disabled or permissions are revoked after enqueueing, the worker must **recheck current authorization/approval** before generating the file and before delivery. An already-downloaded export cannot be recalled solely by disabling an account; recipient-copy handling is separate.

## 7. OAuth, API Tokens, and SaaS Connectors

Integrations may use API keys, OAuth tokens, or workload identities to read SaaS data. Common risks include:

- Granting **read-all** when only aggregate reports are needed.
- Long-lived tokens or unmanaged refresh tokens.
- Multi-tenant consumers lacking tenant filtering.
- Tokens embedded in client-side URLs, logs, or export filenames.
- App revoked in UI while background jobs keep using cached credentials.
- Connectors syncing new raw fields added by the SaaS vendor.
- Reusing an approved integration for an unapproved purpose.

### 7.1. OAuth Scopes Do Not Equal Field-Level Access

A `read:customers` scope may be far too broad if an app only needs status counts. Enforce **contractual filtering, data projection, service-side policy, and no raw response storage** outside purpose. Never rely on OAuth scope names alone for minimization.

### 7.2. Token Handling

- Store secrets in a suitable secret manager/identity system.
- Keep tokens out of CSVs, webhook payloads, logs, and query parameters.
- Rotate and revoke per policy.
- Restrict network egress and recipient endpoints.
- Use workload identities where supported.
- Audit token grants and scope changes without logging plaintext secrets.
- During incidents, separate **credential misuse** from legitimate export requests.

### 7.3. Connector Change Triggers

Whenever a SaaS vendor updates schemas, permission models, API pagination, OAuth scopes, or data limits, re-review **export payloads and data-sharing impact**.

## 8. Multi-Tenancy: Exports Must Enforce Record and Tenant Scope

An export request may pass client filters, but **verified tenant scope** must come from the authenticated principal and server-side authorization. Users managing multiple tenants need an explicit approved tenant list and contractual boundaries.

### 8.1. Common Mistakes

- Controller verifies login, but SQL query omits `tenant_id`.
- Admin role for tenant A applied to tenant B.
- Download URL uses sequential export job IDs without an owner check.
- Export caches reused across tenants.
- Filters trust client-supplied `tenantId`.
- Joins between customers and tickets omit matching tenant predicates.
- Bulk pagination pulls new records outside the approved cohort into the snapshot.
- Filenames or manifests expose other tenants' IDs or metadata.

### 8.2. Preventing IDOR in Download Endpoints

Swapping a `jobId` in a URL must never let a user view or download another party's export. The endpoint must verify **job owner/approved recipient, tenant scope, expiry, status, current authorization**, and artifact reference—not merely knowledge of an opaque ID.

### 8.3. Authorize Every Row, Not Just the Initial Query

Long-running export jobs may scan millions of records. Enforce policy at the query/data-access layer with scoped snapshots/cursors and re-evaluation when permissions or approvals expire. A job authorized at enqueue time does not retain authority until delivery if policy changed.

## 9. Data Minimization: Reduce Before Creating the Export File

Goals generally follow this priority order:

1. **Do not export** if a view or aggregate API meets the purpose.
2. Export **only required fields** from the source via allowlists.
3. Export **only authorized records/tenants**.
4. Reduce granularity via bucketing, aggregation, or true redaction when suitable.
5. Create temporary files only in managed zones with retention/TTL.
6. Protect files and delivery channels according to classification.
7. Clean up temporary copies and govern recipients/outbound copies.

### 9.1. The "Export Everything, Then Drop Columns" Trap

If a system runs `SELECT *` into object storage and strips emails right before delivery, the raw file already landed in staging—potentially captured by backups, logs, or scanner copies. **Projection must occur as close to the source and as early before materialization as possible**.

### 9.2. Masking, Tokenization, and Pseudonymization

- Display masking reduces visibility in reports, **not anonymity**.
- Reversible tokenization relies on mappings and requires key/vault protection.
- Unsalted/unkeyed email hashes are vulnerable to dictionary attacks.
- Files can still identify individuals through field/time/location combinations even without names.
- Aggregates and small groups require inference/differencing assessments.

### 9.3. Data Quality and Completeness

Do not strip data to the point where reports become meaningless, compliance duties fail, or migrations lose recoverability. Minimization follows **approved purpose and downstream use**, not arbitrary column deletion.

## 10. Format and Content Safety: CSV, Excel, JSON, PDF, Archives

| Format | Common Use | Risks to Assess |
|---|---|---|
| CSV/TSV | Reports/bulk imports | Formula injection, encoding, delimiters, raw fields |
| XLSX | User reports | Hidden sheets, formulas/macros/metadata, cell types |
| JSON/NDJSON | APIs/data pipelines | Nested over-sharing, schema drift, large payloads |
| Parquet/columnar | BI/analytics | Full raw columns in staging, metadata |
| PDF | Shared reports | Text layers, annotations, embedded files, redaction |
| ZIP/TAR | Multi-file bundles | Hidden sensitive entries, path traversal, archive bombs |
| Object snapshot/dump | Backups/migrations | Entire sensitive scope, credentials, object versions |
| Images | Attachments/reports | EXIF, OCR text, thumbnails, previews |

### 10.1. CSV/Spreadsheet Formula Injection

If a user-controlled value begins with characters interpreted by spreadsheet software as a formula, opening the exported file may trigger formula evaluation. **Escape/encode according to the format and spreadsheet consumer's safe handling rules**; never filter `=` alone and assume safety. Test leading characters, representations, encodings, and import options without putting weaponized payloads into docs or test logs.

### 10.2. Nested JSON Fields

A JSON endpoint may return 8 top-level fields yet embed `customer.contactDetails` with full email and phone. Apply schema allowlists **recursively across nested paths**, not only top-level keys.

### 10.3. PDF Redaction Is Not Drawing a Black Box

Covering an email with a black rectangle leaves underlying text layers, metadata, or embedded objects intact. When redaction is required, perform **true redaction plus verification** across extracted text and embedded objects using appropriate tools.

### 10.4. Archive Safety

Never check `.zip` extensions alone. Bundles can hide sensitive files or cause path traversal and unbounded file count/size extraction on the recipient side. Enforce manifests, file allowlists, size limits, and post-packaging content inspection per policy.

## 11. SaaS Export as a Chain of Copies

Even a one-off export can spawn:

~~~mermaid
flowchart TD
    A["SaaS source records"] --> B["Export query/temp worker"]
    B --> C["File generation / multipart upload"]
    C --> D["Temporary object storage"]
    D --> E["Signed download URL"]
    E --> F["Browser / laptop download"]
    F --> G["Email / shared drive"]
    F --> H["BI / ETL / AI input"]
    D --> I["Object versions / snapshots / backups"]
    G --> J["Forwarded recipients"]
    H --> K["Derived datasets / logs / caches"]
    J --> L["Vendor / subprocessor copies"]
    M["Source correction or deletion"] --> N["Copy lineage / recipient review"]
    N --> D
    N --> F
    N --> H
    N --> L
~~~

### 11.1. Distinguishing Export Job from Artifact

- **Export job:** request, approval, data scope, query/snapshot, state.
- **Artifact:** generated file(s), format, classification, location, encryption, TTL.
- **Delivery:** who received access and who actually downloaded/received it.
- **Recipient copy:** data outside internal control, carrying independent retention/deletion obligations.

A succeeded job does not prove the file reached the intended recipient; an expired link does not mean the recipient deleted the file.

### 11.2. Do Not Create Permanent Copies as Audit Proof

Audits should store **safe job refs, policy refs, field-set versions, row-count summaries, recipient refs, outcomes, and timestamps**—never full CSVs and emails attached as "export evidence."

### 11.3. Source Deletions Require Downstream Evaluation

When a record is corrected/deleted or its purpose expires, the system must identify which exports contain those records/copy classes. Downloaded files have observability limits; rely on data-sharing contracts, recipient notification/return/deletion workflows, and authorized audits.

## 12. Async/Bulk Exports: A Controlled Lifecycle

For large datasets, synchronous requests risk timeouts, overload, or half-written files. **Asynchronous export jobs** separate intake, approval, file generation, validation, download authorization, and cleanup.

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> DENIED: Scope/purpose invalid
    VALIDATING --> APPROVAL_PENDING: Elevated risk
    VALIDATING --> APPROVED: Policy satisfied
    APPROVAL_PENDING --> APPROVED: Valid approval
    APPROVAL_PENDING --> DENIED: Rejected
    APPROVED --> QUEUED
    QUEUED --> RECHECKING
    RECHECKING --> FAILED: Authority changed
    RECHECKING --> GENERATING
    GENERATING --> VERIFYING
    GENERATING --> FAILED: Error/cancel
    VERIFYING --> READY
    VERIFYING --> FAILED: Validation failed
    READY --> DELIVERING
    DELIVERING --> DELIVERED
    DELIVERING --> EXPIRED
    DELIVERED --> CLEANUP_PENDING
    EXPIRED --> CLEANUP_PENDING
    FAILED --> CLEANUP_PENDING
    CLEANUP_PENDING --> CLEANUP_VERIFIED
    CLEANUP_PENDING --> CLEANUP_PARTIAL
    CLEANUP_VERIFIED --> [*]
    DENIED --> [*]
~~~

### 12.1. REQUESTED Does Not Mean DELIVERED

HTTP 202 or job acceptance only indicates intake under API semantics. It **does not prove the file was generated, validated, or delivered to the right recipient**. Track execution, delivery, cleanup, and downstream copies separately.

### 12.2. Recheck Authorization at Multiple Checkpoints

- On submit: identity, tenant, purpose, field/record scope.
- On approval: data class, recipient, requested volume, and policy.
- Before query: current approval, source schema, authorization.
- Before delivery: current recipient permissions, destination/region.
- On retry: never reuse an old approval if cohort, schema, or purpose changed.
- Before cleanup: active jobs/holds and ownership.

### 12.3. Job Quotas

Cap job counts, record counts, bytes, concurrent downloads, and frequency per risk/tenant. A service account must not bypass limits by splitting into 1,000 smaller jobs when cumulative volume exceeds policy. Quotas curb abuse and shrink lingering staging artifacts.

### 12.4. Failure Handling

Jobs can fail due to rate limits, permission changes, stale source versions, worker crashes, incomplete uploads, or delivery timeouts. Never mark SUCCESS from a queue ACK alone; enforce bounded retries, idempotency, and owned PARTIAL/FAILED states.

## 13. Consistent Snapshots, Pagination, and Cursors

SaaS APIs commonly paginate results. During an export, the source may mutate:

- Records inserted, deleted, or modified.
- Offset pagination shifts under inserts/deletes.
- Unstable sort ordering.
- Tenant/record permissions change mid-run.
- New schema fields appear.
- APIs serve eventually consistent views.
- Cursor tokens expire or get replayed.
- Consumer retries duplicate records.

### 13.1. Offsets Do Not Guarantee Completeness

`OFFSET 0 LIMIT 1000` followed by `OFFSET 1000 LIMIT 1000` can duplicate or skip rows when underlying data changes. Where consistency matters, use SaaS-supported snapshot/point-in-time semantics or reconciliation strategies matched to source guarantees; never assume a snapshot from plain pagination loops.

### 13.2. Keyset Pagination and Stable Ordering

Cursors over `(event_time, unique_ref)`, source watermarks, and approved cohorts help. Even keyset pagination does not eliminate every mutation race; enforce current permission checks and understand source semantics.

### 13.3. Consistency Manifest

Record source schema/version, selected cohort, snapshot watermark, cursor semantics, field allowlist, expected/verified row counts, duplicate/missing checks, per-page status, and limitations. Keep raw record IDs out of broad audits; use secure references for reconciliation.

### 13.4. Protect Cursor Tokens

Cursor tokens may encode identifiers, tenant IDs, or query state. Bind them to the authenticated actor, approved scope, expiry, and signatures where appropriate; never log full tokens or allow clients to tamper with them to paginate another tenant.

### 13.5. Reconciliation Is More Than Counting Pages

An export of 10 pages × 100 rows is not guaranteed to hold 1,000 distinct authorized records. Reconcile against source snapshot/cursor guarantees and deduplicate appropriately without dumping a full source mirror just to count rows when lighter mechanisms suffice.

## 14. Incremental Sync, Webhooks, and CDC Exports

SaaS-to-SaaS integrations can **continuously stream data** via webhooks, change feeds, or periodic API cursors.

### 14.1. What Must Be Defined

| Element | Question |
|---|---|
| High-watermark | Based on modified time, event ID, or sequence? |
| Event semantics | Ordering, duplicates, and at-least-once delivery? |
| Source availability | Are late-arriving events and backfills handled safely? |
| Deletes | Are tombstones or correction events emitted? |
| Schema | Do new fields automatically leak to recipients? |
| Permissions | Does sync stop if policy changes mid-stream? |
| DLQ/retry | Where are raw payloads held and for how long? |
| Recipient | Did SaaS B add processors or regions? |
| Replay | Could old feeds resurrect deleted data? |
| Evidence | How are record/count reconciliation and gaps tracked? |

### 14.2. Token Revocation Does Not Delete Already-Synced Data

If a user disconnects an integration, the source stops further access per policy, yet **copies already held by the recipient** persist under their purpose, contract, and deletion/return workflows. OAuth revocation differs from vendor copy deletion.

### 14.3. Keep Tombstones Minimal

Deletion notices typically only need a scoped reference and source version. Never re-transmit the entire PII-laden record inside a deletion event. Keys may still be linkable to individuals and require access controls and retention.

### 14.4. Replay and Restore Guards

Replaying old feeds or restoring snapshots must never resurrect records deleted under current policy. Enforce version guards, deletion ledgers, current purpose/authority checks, and recontamination tests.

## 15. Delivery: Links, API Push, and Managed Transfers

| Mechanism | Benefit | Control Points |
|---|---|---|
| Authenticated download | Re-verifies user permission | IDOR, expiry, content headers |
| Short-lived signed URL | Convenient object-store delivery | Link forwarding, logs, object still persists |
| API push | Automated system-to-system | Destination validation, auth, retries |
| Managed transfer | Follows enterprise workflow | Keys, recipient directory, logs |
| Encrypted archive | Protects content via key policy | Key exchange, plaintext staging |
| SaaS connector | Recurring integration | Token scopes, schema changes, vendor copies |
| Email attachment | Convenient for recipients | Forwarding, mail backups, staging |
| Browser download | User-saved locally | Local/cloud-sync copies |

### 15.1. A Signed URL Is Not a Delete Command

Expiring or revoking a signed URL only cuts off link access. **Downloaded files can remain on laptops, email servers, or cloud drives**. Never equate `ACCESS_REVOKED` with `COPY_DELETED`.

### 15.2. Keep Bearer-Like Download URLs Out of Logs

Signed URLs often carry credentials in query parameters. Never print full URLs into access logs, tickets, telemetry, or analytics events. For sensitive datasets, consider authenticated gateways, short TTLs, and `no-store` headers suited to the architecture—recognizing browser caching/downloads still have limits.

### 15.3. API Push and SSRF / Egress Risk

If requesters supply arbitrary destination URLs, workers can be abused to exfiltrate data to attackers or probe internal networks. Enforce a **destination registry/allowlist and validate hostnames/IPs/redirects/egress**, recipient identity, TLS, keys/certificates, and risk-based outbound approvals.

### 15.4. Content Headers

Serve safe server-generated filenames, accurate `Content-Type`, `X-Content-Type-Options: nosniff`, and appropriate `Cache-Control`. HTTP headers cannot recall files a user has already saved.

## 16. Encryption, Key Handling, and Integrity

### 16.1. Encryption in Transit and at Rest

Protect transport channels and temporary export artifacts according to classification, vendor agreements, and platform threat models. Even an encrypted object requires an owner, access rules, retention, and a deletion method.

### 16.2. File-Level Encryption and Key Exchange

When using envelope encryption, PGP, or equivalent evaluated mechanisms:

- Verify the exact recipient public key.
- Separate key delivery from file delivery where appropriate.
- Manage private keys, rotation, revocation, and backups.
- Never send a ZIP password and encrypted file over the same channel and treat it as strong security.
- Handle plaintext intermediates before encryption cleanly.
- Never destroy shared keys while valid retention/holds still require decryption.

### 16.3. Integrity Evidence Is Not Authorization

Checksums detect corruption; signatures verify provenance/integrity if you trust the signer. **Neither proves the recipient was authorized or the payload was minimized**.

### 16.4. Key Rotation Is Not Data Deletion

Cryptographic erasure requires evaluating key hierarchies/copies, plaintext outputs, and legal holds. Key disabling may be reversible, and key rotation normally retains old keys for decryption. Never claim all exports were deleted from a single KMS API response.

## 17. Cloud Regions, Residency, and Cross-Border Transfers

A SaaS source may sit in region X while exports pass through region Y:

- Worker staging in another region.
- CDN/object replication and backups.
- Email vendors or support centers.
- Managed BI/analytics platforms.
- Customer laptops/cloud-sync accounts.
- Third-party connectors or AI providers.
- Recipient subcontractors/subprocessors.

### 17.1. Source Residency Does Not Cover Exports

Verify **actual egress flows, artifact locations, vendor agreements, and recipient regions**. Never assume downloaded or synced files automatically share the primary SaaS store's residency.

### 17.2. Do Not Hardcode Legal Conclusions

Rules on cross-border transfers, contracts, and data protection depend on data type, party roles, jurisdictions, and timing. Engineering designs should attach **legal/contract review references** and destination-based policies rather than asserting all cross-region exports are either banned or automatically valid.

### 17.3. Region Changes Must Trigger Review

If a SaaS integration moves datacenters, adds a subprocessor, or turns on AI processing elsewhere, original approvals must be re-evaluated against scope and policy. Unknown destinations never default to SAFE.

## 18. Vendors and SaaS-to-SaaS Data Sharing

When data moves from SaaS A to SaaS B, establish **recipient/processor mappings and data-sharing agreements or equivalent governance controls**.

| Component | Questions to Clarify |
|---|---|
| Roles | Who determines purpose; who processes under agreement? |
| Purpose | What may SaaS B use the data for, and what is prohibited? |
| Data schedule | Field/record categories, volume, frequency |
| Transfer method | API, webhook, object file, managed connector |
| Identity | Token scopes, workload identity, credential owner |
| Residency | Regions, support access, subprocessors |
| Retention | Source, temporary artifacts, destination copies |
| Training/analytics | Can the recipient use data for other models/training? |
| Deletion/return | Upon contract end or source correction |
| Audit | Per-transfer manifests, outcomes, attestations |
| Incident | Contacts, escalation, containment, and coordination rights |
| Backup/restore | Subprocessor backups and recovery behavior |

### 18.1. "Installing a Connector" Does Not Approve Every Data Class

An employee with permission to install an app rarely has authority to export all customers/subjects into another vendor. Connectors often request broad OAuth scopes; governance must establish **effective scope**, strictly required fields, and destination controls.

### 18.2. Subprocessor and Purpose Changes

A recipient may change regions, onboard subprocessors, or turn on AI model-improvement reuse. None of those are covered by initial approval; evaluate them under risk-based policy/contract reviews.

### 18.3. Distinguish Acknowledgment from Verified Deletion

A recipient saying "deletion request received" represents **ACKNOWLEDGED**, not proof that all copies were handled. Record assurance level, scope, timestamps, and vendor response limitations.

## 19. Retention and Data Copies After Export

### 19.1. Three Distinct Lifecycles

1. **Source SaaS record:** source purpose and retention.
2. **Export artifact:** temporary file generated, scanned, delivered, and cleaned up.
3. **Recipient copy:** data post-transfer, governed by recipient contract, purpose, location, and policy.

An export artifact's TTL expiring does not automatically delete source data or recipient copies.

### 19.2. Temporary Copy Inventory

Exports can generate:

- Files in worker `/tmp` or container mounts.
- Multipart staging/aborted uploads.
- Object current and previous versions.
- File conversion/malware scanning caches.
- Email attachment spools.
- Queues, retries, and DLQs.
- CDN/browser caches.
- SaaS diagnostic logs.
- Snapshots/backups.
- Downstream BI, RAG, ETL, and local downloads.

### 19.3. Retention-Only and Legal Holds

If source records or export parts relate to an active preservation obligation, follow hold/retention authority. **Prevent automated cleanup jobs from deleting held data**, while also preventing holds from authorizing ongoing marketing or AI reuse. Move preserved artifacts to an owned, ACL-restricted evidence store rather than leaving them in `/tmp` indefinitely.

### 19.4. Restore Reappearance

Restoring from an older snapshot can bring back revoked or expired export files, links, and jobs. Before reopening services or delivery endpoints, reapply **current authorization, source deletions/corrections, holds, and artifact retention decisions**.

### 19.5. Downloaded Copies Cannot All Be Recalled

SaaS can delete objects, revoke URLs, and disable recipient accounts, yet **cannot remotely wipe files users already downloaded**. Combine managed endpoints, recipient agreements, return/delete requests, and honest boundary reporting.

## 20. DLP and Egress Policy Before Delivery

Coordinated control layers:

- Data classification and policy metadata.
- Field/record allowlists enforced at the source.
- Format-aware output DLP scanning.
- Recipient/domain allowlists and destination trust checks.
- Volume limits, rate limits, and anomalous export alerts.
- Risk-appropriate time/region/user/device context.
- Approvals and step-up authentication where needed.
- Quarantine/block for uninspectable files per policy.
- Audit logs free of matched raw PII.
- Scoped exceptions with owners, expiry, and reviews.

### 20.1. Post-Transfer Detection Is Not Prevention

An alert firing after a vendor already received 50,000 emails did not stop the transfer. For sensitive data, enforce **pre-delivery validation and blocking/quarantine before issuing links or pushing files** where policy requires.

### 20.2. Regex Alone Is Not Enough

OCR text inside PDFs, hidden spreadsheet fields, nested JSON, encoded strings, encrypted ZIPs, and quasi-identifiers can evade simple regex detectors. Unknown/uninspectable content must not default to SAFE; reject, restrict, or require approved manual review.

### 20.3. DLP Can Create Additional Copies

If a scanner retains samples or forwards files to a cloud inspection vendor, that constitutes **a new recipient/data transfer**. Register it in inventories/contracts and enforce retention and access controls.

### 20.4. An Approved Domain Does Not Prove Valid Purpose

A corporate email domain or approved BI bucket can still be the wrong recipient team or wrong use case. Combine DLP with **recipient + purpose + record authorization**, not domain allowlists alone.

## 21. Auditing Exports: Full Traceability Without Duplicating PII

Good audits log **who, purpose, scope, policy, file/recipient refs, outcome, and timestamp**—without storing file contents.

~~~json
{
  "eventType": "saas_export_delivery",
  "eventTime": "2026-11-30T08:10:00Z",
  "exportJobRef": "job-demo-042",
  "sourceAssetRef": "booking/appointments",
  "verifiedScopeRef": "tenant-demo-month-approved",
  "purposeRef": "BOOKING_MONTHLY_AGGREGATE",
  "policyVersion": 3,
  "fieldSetVersion": 2,
  "classificationRef": "INTERNAL_AGGREGATE",
  "recipientRef": "approved-internal-bi",
  "destinationRef": "managed-bi-tenant-demo",
  "artifactRef": "export-artifact-demo-042",
  "executionStatus": "SUCCEEDED",
  "deliveryStatus": "ACCESS_GRANTED",
  "cleanupStatus": "PENDING",
  "rowCountSummary": 24,
  "resultCode": "DELIVERY_LINK_ISSUED"
}
~~~

### 21.1. Never Log Into Common Audits

- Raw CSVs/PDFs/attachments or full response bodies.
- Personal emails, phones, IDs, or tokens.
- Signed download URLs, API keys, private keys, DEKs.
- SQL bound parameters holding personal data.
- File paths embedding customer names.
- Raw lists of record IDs or DLP-matched content snippets.
- Raw request filters containing secrets/identifiers.
- Exception stack traces echoing personal payloads.

### 21.2. Status Requires Multiple Dimensions

`EXPORT_GENERATED`, `ACCESS_GRANTED`, `DOWNLOADED`, `RECIPIENT_ACKNOWLEDGED`, and `CLEANUP_VERIFIED` mean different things. Never use a single boolean `exportDone` as evidence all copies were erased.

### 21.3. Audit Evidence Retention Needs Its Own Purpose

Audit metadata often must outlive deleted temporary artifacts, under its own approved retention schedule, viewer roles, access logs, and cleanup process. Never keep full export files as permanent audit records.

## 22. States, Assurance, and Unverified Portions

| Status | Grounded Claim |
|---|---|
| REQUESTED | Request received |
| DENIED | Invalid authority/purpose/scope |
| APPROVAL_PENDING | Awaiting approval |
| APPROVED_FOR_SCOPE | Approved strictly for the specific manifest |
| GENERATING | Generating file |
| CONTENT_VALIDATED | Schema/fields/row scope verified |
| READY_FOR_DELIVERY | File ready; delivery to recipient not yet proven |
| ACCESS_GRANTED | Download link/access issued |
| DELIVERED/RECEIVED | Evidence exists per delivery method |
| DELIVERY_FAILED | Transfer did not complete |
| EXPIRED/REVOKED | Channel access ended |
| CLEANUP_PENDING | Temporary artifacts awaiting cleanup |
| CLEANUP_VERIFIED_FOR_SCOPE | Sufficient evidence within managed zone |
| CLEANUP_PARTIAL | Versions/copies remain unhandled |
| RECIPIENT_ACKNOWLEDGED | Recipient received notice |
| RECIPIENT_ATTESTED | Recipient attested handling within scope |
| UNKNOWN | Insufficient evidence |
| RETAINED_ON_HOLD | Data preserved under valid hold obligation |

### 22.1. Never Collapse Everything into SUCCESS

An export can simultaneously be `APPROVED`, `DELIVERED`, `CLEANUP_PARTIAL`, and `RECIPIENT_UNKNOWN`. Closure reviews must reflect all dimensions and limitations; never relabel `PARTIAL` as `VERIFIED` to turn a dashboard green.

### 22.2. Integrity Does Not Prove Valid Content

Checksums/signatures protect artifacts against tampering, but do not prove the recipient was authorized, fields were minimized, or vendor copies were purged. **Tie verification strictly to its specific claim**.

## 23. YAML: Policy as Code for SaaS Export

The YAML below is an **illustrative training schema**, not a built-in config for any specific SaaS, Spring Security module, or cloud provider.

~~~yaml
policy_id: BOOKING_SAAS_EXPORT_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Cloud and SaaS
topic: SaaS export
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  accountable_data_owner_ref: team/booking-data
  lifecycle_owner_ref: team/data-governance
  security_reviewer_ref: team/security
  privacy_retention_authority_ref: team/privacy-records
  export_approver_ref: role/export-approval
  technical_executor_ref: workload/saas-export-worker
  vendor_owner_ref: team/vendor-management
  missing_owner: BLOCK_AND_ESCALATE

purpose:
  approved_use_case_ref: BOOKING_MONTHLY_AGGREGATE
  permitted_actions:
    - EXPORT_APPROVED_MONTHLY_REPORT
  prohibited_reuse:
    - UNAPPROVED_CUSTOMER_PROFILING
    - UNAPPROVED_MODEL_TRAINING
    - BULK_MARKETING_CONTACT_EXPORT
  new_purpose: REVIEW

source:
  asset_registry_ref: BOOKING_SOURCE_ASSETS_V3
  classification_registry_ref: BOOKING_LABELS_V3
  require_verified_tenant_scope: true
  require_record_level_authorization: true
  unknown_classification: RESTRICT_AND_REVIEW
  source_schema_change: REAPPROVAL_REQUIRED

projection:
  allowed_fields:
    - report_month
    - appointment_status
    - appointment_count
  denied_fields:
    - customer_email
    - phone_number
    - free_text_notes
    - access_token
    - exact_gps
    - raw_customer_id
  no_select_star_or_full_business_dto: true
  nested_paths_also_checked: true
  small_group_disclosure_review: true

request:
  actor_permission_ref: booking:report:export_aggregate
  require_current_identity_and_role: true
  require_purpose_approval: true
  elevated_risk_requires_step_up: true
  elevated_risk_requires_independent_approval: true
  requester_cannot_override_tenant_or_field_policy: true
  volume_quota_policy_ref: APPROVED_EXPORT_LIMITS_V2

recipient:
  registry_ref: APPROVED_SAAS_RECIPIENTS_V2
  require_destination_and_region_review: true
  no_arbitrary_callback_url: true
  new_subprocessor: REVIEW
  new_model_training_use: DENY_UNLESS_APPROVED

artifact:
  managed_zone_ref: APPROVED_EXPORT_STAGING_V2
  encryption_ref: EXPORT_ENCRYPTION_POLICY_V2
  filename_format: OPAQUE_REF_ONLY
  file_lifecycle_ref: EXPORT_ARTIFACT_RETENTION_V2
  object_versioning_review_required: true
  backup_and_restore_review_required: true
  no_public_access: true
  no_raw_pii_in_object_key: true

delivery:
  require_recheck_before_delivery: true
  content_schema_validation: true
  content_dlp_policy_ref: EXPORT_CONTENT_DLP_V2
  permitted_methods:
    - AUTHENTICATED_DOWNLOAD
    - APPROVED_MANAGED_TRANSFER
  signed_link_expiry_policy_ref: EXPORT_LINK_LIFECYCLE_V2
  link_expiry_is_not_deletion: true
  unapproved_destination: DENY
  destination_timeout: UNKNOWN_PENDING_RECONCILIATION

jobs:
  manifest_required: true
  source_version_required: true
  idempotent_retry_required: true
  snapshot_semantics_required: true
  orphan_reconciliation_required: true
  delete_tombstone_propagation_required_for_sync: true
  policy_or_permission_change: RECHECK

evidence:
  metadata_only: true
  keep_policy_and_scope_version: true
  do_not_store_raw_export_file_in_audit: true
  do_not_log_download_secret: true
  retention_ref: EXPORT_EVIDENCE_RETENTION_V2
  per_artifact_cleanup_result_required: true
  recipient_copy_status_must_be_explicit: true

exception:
  unknown_recipient: REJECT_OR_REVIEW
  uninspectable_encrypted_archive: RESTRICT_AND_REVIEW
  active_hold: PRESERVE_BY_AUTHORIZED_WORKFLOW
  missing_cleanup_evidence: PARTIAL_AND_ESCALATE
  do_not_claim_all_copies_deleted_without_proof: true

review_triggers:
  - new_field_or_data_class
  - new_tenant_or_recipient
  - new_vendor_or_subprocessor
  - oauth_scope_change
  - export_format_change
  - source_schema_change
  - new_cloud_region
  - bulk_volume_threshold_change
  - data_deletion_or_retention_rule_change
  - leakage_incident_or_orphan_artifact
~~~

### 23.1. Policy Does Not Enforce Itself

Writing `no_select_star_or_full_business_dto: true` in YAML does not stop a buggy SQL query at runtime. Pair it with source-side ACLs/projections, API authorization, code reviews, integration tests, and boundary DLP.

### 23.2. Never Invent TTLs from Examples

Retention references must point to authoritative rules. An incident/legal-hold export and a monthly report have different lifecycles; never assign a uniform day count without grounded justification.

### 23.3. Unknown Schemas and Recipients Must Fail Safely

When SaaS adds a field or a destination changes, a safe system does not forward unknown payloads automatically. Block, restrict, or trigger review based on risk—even if it delays a job, because leaked data is hard to recall.

## 24. JSON: Versioned Export Manifest

An export manifest might look like:

~~~json
{
  "manifestRef": "export-manifest-demo-042",
  "manifestVersion": 2,
  "sourceAssetRef": "booking/appointments",
  "sourceSchemaVersion": 5,
  "verifiedTenantScopeRef": "approved-tenant-demo",
  "approvedCohortRef": "monthly-booking-aggregate-demo",
  "purposeRef": "BOOKING_MONTHLY_AGGREGATE",
  "policyRef": "BOOKING_SAAS_EXPORT_V1",
  "policyVersion": 1,
  "fieldSetVersion": 2,
  "allowedFields": [
    "report_month",
    "appointment_status",
    "appointment_count"
  ],
  "classificationRef": "INTERNAL_AGGREGATE",
  "requesterRef": "trusted-user-demo",
  "approvalRef": "approved-export-request-demo-17",
  "recipientRef": "approved-internal-bi",
  "destinationRef": "managed-bi-tenant-demo",
  "sourceSnapshotRef": "approved-source-watermark-demo",
  "deliveryMethod": "AUTHENTICATED_DOWNLOAD",
  "artifactZoneRef": "managed-export-staging",
  "artifactExpiryPolicyRef": "EXPORT_ARTIFACT_RETENTION_V2",
  "executionStatus": "QUEUED",
  "deliveryStatus": "NOT_STARTED",
  "cleanupStatus": "NOT_STARTED",
  "recipientCopyStatus": "NOT_APPLICABLE_UNTIL_DELIVERY"
}
~~~

### 24.1. Version-Immutable Manifests

When a requester changes field lists, destinations, or approvals, create a new manifest version/review instead of mutating silently. Bind retries to `manifestRef + version + operation + destination`.

### 24.2. Manifests Do Not Replace Content Validation

A manifest specifying three allowed fields can still leak data if a serializer bug writes a fourth column into the CSV. Validate the **actual output file/schema/content** prior to delivery.

### 24.3. Keep References, Not Data Copies, Inside the Manifest

Manifests should hold safe refs and policy IDs—never full email lists, auth secrets, or signed URLs. References themselves may link back to tenants/customers and still require access controls and retention.

## 25. SQL: Minimal Report Extraction Directly at the Source

Assume two tables:

~~~text
appointments(
  appointment_id,
  tenant_id,
  customer_ref,
  appointment_start_at,
  status,
  contact_email,
  phone_number,
  free_text_notes
)

support_tickets(
  ticket_id,
  tenant_id,
  customer_ref,
  description,
  attachment_ref,
  status
)
~~~

### 25.1. Counterexample: Bulk Export Without Field or Tenant Allowlists

~~~sql
-- COUNTEREXAMPLE: do not run to export production data.
SELECT *
FROM appointments
WHERE appointment_start_at >= :start_at;
~~~

Problem: this query returns emails, phones, raw notes, all tenants, and any newly added schema fields. Even if application code drops columns afterward, raw data already hit ETL staging or file generation memory.

### 25.2. Aggregation Within a Verified Scope

~~~sql
-- Illustrative PostgreSQL, assuming :verified_tenant_id comes from
-- a trusted authorization context, never from a client query param.
SELECT
    DATE_TRUNC('month', appointment_start_at) AS report_month,
    status AS appointment_status,
    COUNT(*) AS appointment_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_start_at >= :period_start
  AND appointment_start_at < :period_end
  AND status IN ('CONFIRMED', 'COMPLETED', 'CANCELED')
GROUP BY DATE_TRUNC('month', appointment_start_at), status
ORDER BY report_month, appointment_status;
~~~

This query **omits `contact_email`, `phone_number`, and `free_text_notes`**, preventing unnecessary copies. It still requires **database permissions, user/tenant authorization, and output group-size review**, as small groups or combined filters can re-identify individuals.

### 25.3. Authorization Is More Than a WHERE Filter

If a user may only access certain facilities inside a tenant, filtering by `tenant_id` alone is **insufficient**. Enforce the verified authorized facility/record set, tenant permissions, and—where appropriate—RLS or equivalent policy controls. Never trust client-supplied IDs as proof of entitlement.

### 25.4. When a Partner Legitimately Needs Row-Level Data

If a use case requires row-level data, the query must select **explicit allowlisted columns**, the approved cohort, and recipient scope—for example, exporting a redacted ticket summary instead of full descriptions and attachments. Never force one SQL aggregate onto every purpose, and avoid regex-only redaction where content lacks structural guarantees.

### 25.5. Verify Actual Output Schema

Use contract tests to verify output headers match exact expected fields:

~~~text
report_month
appointment_status
appointment_count
~~~

If `customer_ref`, `contact_email`, `phone_number`, or nested raw fields appear, **block delivery** rather than merely logging a warning.

## 26. SQL: Export Job Registry and Evidence

The tables below store **metadata**, never raw CSVs or raw personal data.

~~~sql
CREATE TABLE governed_export_jobs (
    job_ref TEXT PRIMARY KEY,
    manifest_version INTEGER NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_schema_version INTEGER NOT NULL,
    verified_scope_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    field_set_version INTEGER NOT NULL,
    classification_ref TEXT NOT NULL,
    requester_ref TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    recipient_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    execution_status TEXT NOT NULL,
    delivery_status TEXT NOT NULL,
    cleanup_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE export_artifact_inventory (
    artifact_ref TEXT PRIMARY KEY,
    job_ref TEXT NOT NULL
        REFERENCES governed_export_jobs(job_ref),
    storage_zone_ref TEXT NOT NULL,
    format_ref TEXT NOT NULL,
    content_validation_ref TEXT,
    integrity_ref TEXT,
    lifecycle_policy_ref TEXT NOT NULL,
    cleanup_method_ref TEXT NOT NULL,
    cleanup_verification_state TEXT NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL,
    expired_at TIMESTAMPTZ
);

CREATE TABLE export_delivery_outcomes (
    delivery_ref TEXT PRIMARY KEY,
    job_ref TEXT NOT NULL
        REFERENCES governed_export_jobs(job_ref),
    recipient_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    delivery_method_ref TEXT NOT NULL,
    attempt_version INTEGER NOT NULL,
    execution_outcome TEXT NOT NULL,
    recipient_ack_state TEXT,
    evidence_ref TEXT,
    recorded_at TIMESTAMPTZ NOT NULL
);
~~~

This is an illustrative design. Production requires multi-tenant isolation, access policies, indexes, constraints, immutable/versioned event history, transaction/outbox semantics, encryption, auditable changes, and metadata retention.

### 26.1. Finding Artifacts Lacking Cleanup Verification

~~~sql
SELECT
    a.artifact_ref,
    a.job_ref,
    a.storage_zone_ref,
    a.cleanup_verification_state,
    j.classification_ref,
    j.cleanup_status
FROM export_artifact_inventory AS a
JOIN governed_export_jobs AS j
  ON j.job_ref = a.job_ref
WHERE a.cleanup_verification_state NOT IN (
    'VERIFIED_FOR_MANAGED_SCOPE',
    'LEGITIMATELY_RETAINED_UNDER_HOLD'
)
ORDER BY a.generated_at;
~~~

This yields a review queue, not an unconditional deletion target. Verify current authorization, holds, active jobs, and actual storage inventory before acting.

### 26.2. Finding Delivered Jobs with Unfinished Cleanup

~~~sql
SELECT
    job_ref,
    recipient_ref,
    destination_ref,
    execution_status,
    delivery_status,
    cleanup_status
FROM governed_export_jobs
WHERE delivery_status IN ('DELIVERED', 'ACCESS_GRANTED')
  AND cleanup_status NOT IN (
      'CLEANUP_VERIFIED_FOR_SCOPE',
      'RETAINED_ON_HOLD'
  );
~~~

`delivery_status = 'ACCESS_GRANTED'` does not prove the recipient downloaded the file. `CLEANUP_VERIFIED_FOR_SCOPE` covers managed artifacts within verified scope, not all recipient copies.

### 26.3. A Registry Alone Cannot Catch Off-Registry Copies

If an export worker writes to a secondary bucket without registering it, SQL queries may report every artifact cleaned. Reconcile **actual object listings/version inventories, host temp directories, logs, queues, and connector destinations** against the registry.

## 27. Java / Spring Boot: Separating Request, Policy, and Execution

A Spring Boot design should separate:

- **Controller:** accepts requests and returns receipts without loading bulk data.
- **Policy service:** verifies identity, tenant, purpose, fields, recipient, and approval.
- **Manifest repository:** stores auditable, versioned scope.
- **Trusted worker:** builds artifacts using source-side projections.
- **Content validator/DLP:** inspects the generated file prior to delivery.
- **Delivery gateway:** re-verifies current permissions and recipients.
- **Cleanup coordinator:** cleans managed temp artifacts and logs evidence.

Below is a **skeleton** example; interfaces are illustrative and omit full implementations.

~~~java
public record ExportRequest(
        String approvedUseCaseRef,
        String reportPeriodRef,
        String approvedRecipientRef) {
}

public record ExportReceipt(
        String jobRef,
        String status) {
}

@Service
public final class SaaSExportService {

    private final ExportPolicy policy;
    private final ExportManifestRepository manifests;
    private final ExportJobDispatcher dispatcher;

    public SaaSExportService(
            ExportPolicy policy,
            ExportManifestRepository manifests,
            ExportJobDispatcher dispatcher) {
        this.policy = policy;
        this.manifests = manifests;
        this.dispatcher = dispatcher;
    }

    @PreAuthorize("hasAuthority('report:export:request')")
    public ExportReceipt requestExport(
            Authentication principal,
            ExportRequest request) {

        // Policy must resolve trusted principal, tenant, record scope,
        // purpose, classification, and recipient registry.
        VerifiedExportScope scope =
                policy.requireApprovedExportScope(
                    principal,
                    request.approvedUseCaseRef(),
                    request.reportPeriodRef(),
                    request.approvedRecipientRef()
                );

        // Never trust client-supplied field lists, tenant IDs, or arbitrary URLs
        // as authority. Fields and destinations must come from policy.
        VersionedExportManifest manifest =
                manifests.createFromVerifiedScope(scope);

        dispatcher.enqueueTrustedJob(manifest.ref());

        // Job queued; no file, delivery, or cleanup evidence exists yet.
        return new ExportReceipt(
            manifest.ref(),
            "ACCEPTED_PENDING_EXECUTION"
        );
    }
}
~~~

### 27.1. Workers Must Recheck Before Query and Delivery

~~~java
@Service
public final class TrustedExportWorker {

    private final ExportManifestRepository manifests;
    private final ExportPolicy policy;
    private final ApprovedReportQuery query;
    private final ExportContentValidator validator;
    private final ManagedArtifactStore artifacts;
    private final ApprovedDeliveryGateway delivery;

    public TrustedExportWorker(
            ExportManifestRepository manifests,
            ExportPolicy policy,
            ApprovedReportQuery query,
            ExportContentValidator validator,
            ManagedArtifactStore artifacts,
            ApprovedDeliveryGateway delivery) {
        this.manifests = manifests;
        this.policy = policy;
        this.query = query;
        this.validator = validator;
        this.artifacts = artifacts;
        this.delivery = delivery;
    }

    public void execute(String manifestRef) {
        VersionedExportManifest manifest =
                manifests.requireApproved(manifestRef);

        policy.recheckBeforeExecution(manifest);

        // Query enforces field projection at the source.
        // Never fetch a full CustomerDTO and strip fields afterward.
        ReportRows rows = query.fetchApprovedAggregate(manifest);

        // Artifact storage must be protected with retention/cleanup.
        ManagedArtifact artifact =
                artifacts.createScopedArtifact(manifest, rows);

        validator.requireMatchingFieldContract(artifact, manifest);
        validator.requireAcceptableDlpResult(artifact, manifest);

        policy.recheckBeforeDelivery(manifest, artifact);

        // Delivery gateway binds strictly to approved destination and recipient.
        delivery.deliverToApprovedRecipient(manifest, artifact);

        // Cleanup worker manages temp artifacts even on job failure.
        artifacts.requestLifecycleCleanup(artifact.ref());
    }
}
~~~

### 27.2. What the Java Example Does Not Guarantee on Its Own

- Actual authentication/authorization and approved purpose registry.
- Field-level query policies and database tenant filtering.
- Consistent snapshots/cursors, timeouts, quotas, and streaming.
- Transactional outbox and idempotency when using queues.
- Exception handling guaranteeing cleanup when generators/validators/delivery fail.
- Race/TOCTOU checks when source data or approvals change.
- Vendor data schedules, region policies, and key encryption.
- CSV formula injection mitigation and format-safe encoding.
- Signed-link handling and download access controls.
- Audit metadata, per-copy verification, and incident/hold workflows.
- Deletion ledgers and restore replay safeguards.

Do **not** copy this skeleton into production and claim exports are secure while those layers remain unbuilt.

### 27.3. Use Strictly Minimal DTOs

A `Customer` entity may carry email, phone, and notes. Never serialize whole entities to export outputs or vendor adapters hoping the serializer strips extras. Queries and output schemas must enforce explicit allowlists.

## 28. Pseudocode: Policy-Bound Export Orchestrator

~~~text
requestSaaSExport(actor, useCase, reportScope, requestedRecipient):
    principal = authenticateTrustedIdentity(actor)
    purpose = purposeRegistry.requireApproved(useCase)
    source = dataCatalog.requireVerifiedAsset(purpose.sourceRef)
    scope = authorization.resolveServerSideScope(
        principal, source, reportScope
    )

    if scope.unknown or scope.notAuthorized:
        return DENY("UNAUTHORIZED_SCOPE")

    recipient = recipientRegistry.requireApprovedForPurpose(
        requestedRecipient, purpose, source.classification
    )
    fields = fieldPolicy.getApprovedFieldProjection(
        purpose, source.schemaVersion, recipient
    )

    if fields.unknown or recipient.unknown:
        return REVIEW("FIELD_OR_RECIPIENT_UNKNOWN")

    quota = exportQuotaPolicy.evaluate(principal, scope, fields)
    approval = approvalRegistry.requireForRisk(
        principal, scope, fields, recipient, quota
    )

    manifest = manifestRegistry.createVersioned(
        actorRef = principal.safeRef,
        sourceRef = source.ref,
        sourceVersion = source.version,
        scopeRef = scope.safeRef,
        fieldSetRef = fields.version,
        recipientRef = recipient.ref,
        approvalRef = approval.safeRef,
        purposeRef = purpose.ref,
        idempotencyRef = trustedJobRef()
    )
    enqueueTrustedWorker(manifest.ref)
    return ACCEPTED(manifest.ref)

executeSaaSExport(manifestRef):
    manifest = manifestRegistry.requireApproved(manifestRef)
    assertTrustedWorkerAndPolicyStillValid(manifest)

    snapshot = sourceAdapter.beginSupportedScopedRead(manifest)
    artifact = managedZone.allocateWithManifest(manifest)

    try:
        streamOnlyApprovedProjection(
            snapshot, artifact, manifest.fieldSet
        )
        verifySchemaAndRecordScope(artifact, manifest)
        runFormatSpecificContentChecks(artifact, manifest)
        requireAcceptableDlpResult(artifact)

        assertRecipientAndAuthorityStillValid(manifest)
        delivery = deliverWithScopedIdempotency(manifest, artifact)
        recordMetadataOnly(delivery)
        return delivery.status
    catch error:
        recordSafeErrorCodeWithoutPayload(error)
        return FAILED_OR_UNKNOWN_BY_STAGE
    finally:
        scheduleCleanupForAllRegisteredTempArtifacts(manifest)

reconcileExport(manifestRef):
    manifest = manifestRegistry.requireCurrent(manifestRef)
    verifyPerArtifactCleanup(manifest)
    verifyRecipientTransferOutcomes(manifest)
    inspectUnknownCopiesAndBackups(manifest)

    if allDeclaredScopesVerified:
        return VERIFIED_FOR_DECLARED_SCOPE
    else:
        assignOwnerAndEscalateOutstandingGaps()
        return PARTIAL_OR_UNKNOWN
~~~

### 28.1. Do Not Trust Requester-Supplied Scope During Retries

Bind idempotency to **manifest version, actor/tenant scope, purpose, field set, destination, and operation**. Retries must never widen cohorts or switch recipients after an API timeout.

### 28.2. No Cross-SaaS Global Transactions

A file may be created and received by a vendor while the caller sees a timeout. Never retry indefinitely by generating duplicate files. Use transfer IDs, reconciliation, bounded retries, and `UNKNOWN` states when providers cannot confirm.

### 28.3. Failure Cleanup Requires a Janitor

`try/finally` handles typical errors, not host crashes, `SIGKILL`, or unreachable storage. Pair it with an orphan reconciler, TTL policies, per-copy outcomes, and backup/object-version reviews.

## 29. Export Manifests and Receipts Are Not Equivalent

A user-facing receipt may look like:

~~~json
{
  "jobRef": "job-demo-042",
  "status": "ACCEPTED_PENDING_EXECUTION",
  "purposeRef": "BOOKING_MONTHLY_AGGREGATE",
  "scopeRef": "approved-report-scope",
  "requestReceivedAt": "2026-11-30T08:00:00Z"
}
~~~

Once the artifact is ready, grant download access only after both content validation and current authorization pass. **Never put signed URLs into common audit events**, and never return files while approval remains `PENDING`.

### 29.1. What Should "Export Succeeded" Describe?

- **Generated:** artifact created.
- **Validated:** schema/content matched contract.
- **Delivery attempted:** transfer initiated.
- **Recipient received:** evidence of receipt per delivery method.
- **Access revoked/expired:** link or channel closed.
- **Managed copies cleaned:** cleaned within declared scope.
- **Recipient copies handled:** confirmation/attestation obtained per contract.

### 29.2. Avoid Dumping Data on Status Pages

A "download complete" page must not echo raw email lists, output rows, or tokens. Status UIs may display **scope summary, purpose, approver, destination, expiry, and error codes** under proper permissions.

## 30. Deletion Evidence and the Limits of SaaS Export

Completed exports may require action when sources are corrected/deleted, recipient contracts end, or retention windows expire.

### 30.1. Per-Copy Evidence

| Copy | Usable Evidence | Limitations |
|---|---|---|
| Managed temp file | Delete request + scoped negative check | Does not prove physical blocks/backups erased |
| Object current version | API outcome + inventory | Previous versions/snapshots |
| Export job staging | Registry cleanup + storage scan | Unknown locations |
| Browser download | Access event | No control over local files |
| Email attachment | Delivery outcome + recipient process | Email backups/forwarding |
| BI warehouse | Scoped row/delete and reconciliation | Caches and snapshots |
| Vendor copy | Contractual attestation/verification | Subprocessors/offline files |
| Backup | Policy and restore reapplication tests | Immediate per-record deletion often unsupported |
| Audit record | Metadata lifecycle status | Must not hold raw export as proof |

### 30.2. "Not Found" Has Limits

A download request returning HTTP 404 may reflect an expired URL, failed auth, or deleted file. Only claim **object cleaned** after verifying the target storage, version, and scope using an authorized verifier and sound evidence.

### 30.3. Evidence Must State Scope and Timestamp

A useful conclusion states: "Staging artifacts cleaned in managed bucket A per manifest M, while vendor B attestation is pending and browser downloads remain outside verification scope." That is far better than claiming "all copies deleted."

## 31. Threat Model: How SaaS Exports Leak Data

| Risk | Mechanism | Control |
|---|---|---|
| Out-of-purpose bulk download | User with UI view rights holds bulk export | Export-specific permission |
| Tenant A reads tenant B | Missing record/tenant filter | Verified scope and query enforcement |
| IDOR download | Swapping job ID to download another user's file | Owner/recipient check on every download |
| Source schema drift | `SELECT *` or serializer auto-exposes new fields | Field allowlist, schema contract |
| Nested JSON over-sharing | Validating only top-level fields | Recursive field-path validation |
| Masked UI, raw API | Backend export reads source plaintext | Masking/projection at export boundary |
| Stale approval | Job queued long after permissions revoked | Recheck before query/delivery |
| Overbroad OAuth token | Connector holds read-all | Least scopes, provider/data filtering |
| Token in logs | Query/signed URL logged | Redacted audits, no bearer URLs |
| Arbitrary export destination | User supplies external URL | Destination registry and egress policy |
| SSRF in push URL | Server fetches internal hosts | Host/IP/redirect checks + network policy |
| CDN/public object | Misconfigured ACL | Private storage, secure delivery |
| Link forwarding | Signed URL shared with third parties | Auth binding, short TTL, risk controls |
| Unrevocable downloaded copy | File saved on laptop | Recipient controls, no false erase claims |
| CSV formula execution | User-controlled cell payload | Format-aware safe encoding/tests |
| Hidden spreadsheet sheets | Metadata/hidden tabs | Output format validation |
| PDF overlay redaction | Text layer still holds PII | True redaction + verification |
| ZIP nested secret files | Wildcard bundling | File allowlists/content inspection |
| Encrypted archive DLP bypass | Scanner cannot decrypt | Unknown -> restrict/review |
| Excess records via pagination | Concurrent mutation/offset drift | Snapshot semantics/reconciliation |
| Incomplete export | Expired cursor/worker crash | Partial status and retry logic |
| Replayed webhook | Duplicate/out-of-order events | Versioning/idempotency |
| Deleted source re-imported | Stale snapshot replay | Deletion ledger/restore safeguards |
| Vendor recipient shifted | Same domain, wrong team | Approved recipient identity/scope |
| Data residency shifted | New export worker/region | Destination/data-flow review |
| DLP vendor retains samples | Scanner creates external copies | Processor inventory/retention |
| Logs store raw filters/IDs | Verbose error logging | Metadata-only audits |
| Temp staging in backups | Backup agent snapshots temp dirs | Inventory/restore lifecycle |
| Old object versions remain | Delete markers only | Version-aware cleanup |
| Legal hold accidentally purged | Janitor deletes blindly | Hold-aware cleanup |
| Shared encryption key destroyed | Overbroad crypto erase | Key/hold dependency review |
| Unauthorized DSAR | Unverified requester identity | Strong identity verification |
| Cross-person DSAR data | Third-party notes inside tickets | Scope and rights/exception reviews |
| Overbroad migration export | "Copy everything" on offboarding | Migration inventory/approval |
| Restore republishes old files | Recovery resumes stale delivery jobs | Reapply current auth/policy |
| Service account export spike | Compromised token or misuse | Rate, volume, and behavioral monitoring |

### 31.1. Distinguishing Operational Failure from Attack

A timed-out worker leaving staging files behind may be an operational bug. Someone abusing export privileges to pull out-of-scope customer records may be a breach/attack. Base responses on **evidence, authority, and impact**, not assumptions about intent.

### 31.2. Classify by Impact, Not File Size Alone

A tiny CSV holding secret tokens or sensitive personal records can be far riskier than a multi-megabyte aggregate report. Weigh classification, purpose, recipient, and exposure paths alongside volume.

## 32. SaaS Export Test Suite: Policy, Data, and Lifecycle

Use **synthetic tenant/customer data, approved test recipients, and mock delivery endpoints**; never export real production data into CI. Test results apply strictly to their tested environment and scope.

| ID | Scenario | Expected Result |
|---|---|---|
| T01 | Unauthenticated requester | DENY before export |
| T02 | Role grants view only, not export | DENY |
| T03 | No approved purpose | DENY/REVIEW |
| T04 | No assigned data owner | RESTRICT/ESCALATE |
| T05 | Tenant A requests tenant B export | DENY |
| T06 | Client asserts an authorized `tenantId` | Server ignores untrusted claim |
| T07 | Record belongs to tenant, but user lacks case access | DENY |
| T08 | Download link used by another user | DENY or policy-bound validation |
| T09 | Swapping job ID to download another artifact | IDOR test fails closed |
| T10 | User with aggregate rights selects full customer rows | DENY |
| T11 | Contact email excluded from report allowlist | Absent from output |
| T12 | Phone/notes masked in UI, raw in API | Integration test fails |
| T13 | Source adds `secondaryEmail` | Does not automatically leak to output |
| T14 | Nested JSON contains phone | Recursive schema validation blocks it |
| T15 | SQL `SELECT *` populates raw staging | Code/data-flow review fails |
| T16 | Unknown classification | RESTRICT_AND_REVIEW |
| T17 | ZIP archive contains a SECRET file | Policy follows highest sensitivity label |
| T18 | Output PDF keeps raw text layer under black box | True-redaction validation fails |
| T19 | XLSX has hidden sheet with PII | Format inspection fails |
| T20 | CSV contains user-controlled formula-like cell | Safe export encoding test passes |
| T21 | Metadata/filename embeds email | Opaque naming enforced |
| T22 | Aggregate export yields single-person cell | Disclosure review/suppression triggers |
| T23 | Filter combinations isolate an individual | Query/output control intervenes |
| T24 | Email masked but keeps stable join key | Not treated as anonymous |
| T25 | Export lacks record count cap | Quota review flags it |
| T26 | Single user submits excessive bulk jobs | Throttled/capped |
| T27 | Scheduled export runs after role revocation | Rechecks and blocks |
| T28 | Approval expires prior to delivery | No download link issued |
| T29 | Recipient changes while job runs | Reapproval/version review triggers |
| T30 | Client supplies arbitrary destination URL | DENY |
| T31 | Destination redirects to internal network | Egress/SSRF guard blocks |
| T32 | Connector holds broad OAuth scope | Effective data use restricted |
| T33 | OAuth token written to log | Logging test fails |
| T34 | User disconnects OAuth connector | Sync stops; existing copies reviewed |
| T35 | SaaS vendor adds a sensitive field | Schema drift alert triggers |
| T36 | SaaS vendor changes API pagination | Regression/reconciliation catches it |
| T37 | Offset pagination over mutating dataset | Detects duplicates/gaps |
| T38 | Cursor expires mid-bulk-job | Partial state + checkpoint/retry |
| T39 | Cursor token used on different tenant | Scope binding rejects |
| T40 | Inconsistent snapshot | Clear limitations; never claim full consistency |
| T41 | Page duplicated on API retry | Deduplication/idempotency handles it |
| T42 | Worker crashes after creating temp file | Orphan cleanup reclaims it |
| T43 | Artifact upload fails mid-stream | Multipart upload aborted/cleaned up |
| T44 | Queue ACK without generator run | Job not marked file completed |
| T45 | File created, but content validation fails | Delivery blocked |
| T46 | DLP scanner cannot read encrypted archive | RESTRICT/REVIEW |
| T47 | DLP alert fires post-transfer | Treated as incident, not preventive control |
| T48 | Cloud scanner creates a retained copy | Added to vendor inventory/retention |
| T49 | Generated artifact lacks required encryption | Blocked or remediated |
| T50 | Long-lived signed URL for sensitive dataset | Policy check fails |
| T51 | Signed URL pasted into support ticket | Safe logging test fails |
| T52 | Signed URL expires while object remains | Not reported deleted |
| T53 | Link revoked after file downloaded | Recipient copy flagged as persistent |
| T54 | Unauthorized download returns HTTP 404 | Never use 404 as erasure evidence |
| T55 | Public object ACL accidentally opened | Blocked/treated as incident |
| T56 | API push targets approved domain, wrong team | Recipient identity validation rejects |
| T57 | Delivery times out after vendor receipt | `UNKNOWN`/reconcile, bounded retry |
| T58 | Delivery retry spawns duplicate file | Idempotency/manifest binding prevents |
| T59 | File checksum mismatches in transit | Integrity fails; scoped retransfer |
| T60 | Valid signature, yet raw email violates policy | Content validation still fails |
| T61 | Download response cached by shared proxy | Headers/runtime review catches |
| T62 | Browser download auto-syncs to cloud drive | Do not claim backend governs that copy |
| T63 | SaaS connector moves to new region | Cross-border/transfer review triggers |
| T64 | Vendor adds new subprocessor | Contract/risk reapproval triggers |
| T65 | Vendor trains models out of purpose | DENY/contract incident |
| T66 | Recipient ACKs without deletion attestation | Remains non-VERIFIED |
| T67 | Export file sits in email backup | Recipient lifecycle review covers |
| T68 | Object store retains prior versions | Version-aware cleanup handles |
| T69 | Cloud replication mirrors to another region | Replica inventory/verification covers |
| T70 | Temp file captured in VM snapshot | Backup/restore safeguards apply |
| T71 | Staging cleanup job fails | Marked `CLEANUP_PARTIAL` |
| T72 | Janitor attempts to delete held artifact | Blocked by active hold |
| T73 | Janitor attempts to delete active pending download | Protected by lease/status check |
| T74 | Data source mutates while job queued | Source/version rechecked |
| T75 | Source deletion event misses connector | Downstream reconciliation catches |
| T76 | Incremental sync omits tombstones | Data lifecycle test fails |
| T77 | CDC replay resurrects deleted record | Reappearance guard blocks |
| T78 | Restore re-exposes expired export link | Policy replay blocks |
| T79 | Audit stores raw CSV | Data minimization check fails |
| T80 | Audit logs bearer token/signed URL | Secret leakage test fails |
| T81 | Audit `userRef` is linkable to individual | Restricted audit access/retention applied |
| T82 | Evidence consists solely of HTTP 200 | Do not claim all copies verified |
| T83 | Signed approval has wrong field allowlist | Content test fails |
| T84 | Support export reused for marketing | DENY |
| T85 | Unverified identity DSAR request | No data exported |
| T86 | DSAR returns out-of-scope third-party text | Rights/exception review intervenes |
| T87 | Migration export drops attachments | Completeness reconciliation flags |
| T88 | Migration export captures secrets/log tokens | Output sanitization catches |
| T89 | Tenant terminates contract; connector keeps running | Revoke/cleanup workflow stops it |
| T90 | Sandbox tests pass, production copy unverified | Not globally VERIFIED |
| T91 | One-off report loaded into permanent BI table | Tracked as new data asset lifecycle |
| T92 | API export sends unapproved data class to vendor | DENY |
| T93 | Worker service token spans all tenants | Least-privilege review flags |
| T94 | KMS key rotated while artifacts remain readable | Not reported deleted |
| T95 | Shared key destroyed while data under hold | Destructive action blocked |
| T96 | Off-hours download spike | Risk alert and assessment triggered |
| T97 | CI screenshot/fixture uses real PII | Synthetic test policy fails |
| T98 | Quarantined file lacks owner/expiry | Escalated |
| T99 | Export job finishes while cleanup stays unknown | Overall status marked PARTIAL |
| T100 | Schema/recipient/policy changed; retry uses stale manifest | Stale manifest blocked |

### 32.1. Testing Layers

**Authorization tests:** SSO, RBAC/ABAC, tenant/record/field scopes, step-up, and approvals.

**Data correctness tests:** projections, output schemas, nested fields, consistency snapshots, pagination, counts, and format-specific encoding.

**Security/DLP tests:** recipients, arbitrary destinations, object ACLs, secrets, signed links, CSV/PDF/ZIP checks, and scanner capabilities.

**Lifecycle tests:** temporary artifacts, object versions, vendor copies, retention, holds, restores, and deletion propagation.

**Governance tests:** data subject requests, migrations, contract changes, audit minimization, and evidence semantics.

### 32.2. Example Bounded Test Result

~~~text
TEST_ID: T13
ENVIRONMENT: isolated-saas-export-test
SOURCE: synthetic appointments schema v6
NEW_FIELD: secondaryEmail
APPROVED_FIELD_SET: report_month, status, appointment_count
EXPECTED: no new field in output or staging artifacts
OBSERVED: export schema contains only three approved fields
RESULT: PASS_FOR_TEST_EXPORT_PROJECTION
LIMITATIONS: production, vendor copies and backups not evaluated
~~~

Never cite `PASS_FOR_TEST_EXPORT_PROJECTION` as proof that all production exports have been cleaned up.

## 33. Runbooks: SaaS Export Incidents

### 33.1. Incident A — Accidental Export of Full Customer Emails

1. **Containment:** revoke links/disable the export path and halt similar jobs under proper authority.
2. **Scope:** identify requester, policy, tenant, field set, volume, and recipient.
3. **Copies:** inventory worker temps, object versions, downloads, emails, vendors, logs, and backups.
4. **Protection:** never attach raw CSVs to incident tickets.
5. **Assessment:** security/privacy/legal evaluate impact and contextual obligations.
6. **Remediation:** fix source projections/allowlists, current auth checks, and schema tests.
7. **Recipient handling:** coordinate deletion/return of received copies per contract/policy.
8. **Evidence:** log per-copy status (`VERIFIED`/`PARTIAL`/`UNKNOWN`); never assume URL revocation deleted copies.
9. **Prevention:** add schema-change tests and review broad export permissions.
10. **Closure:** authorized owner signs off on verified scope and limitations.

### 33.2. Incident B — Exposed Public Download URL

1. Restrict access/revoke tokens where supported.
2. Inspect object ACLs and downloads using trusted logs.
3. Keep raw signed URLs out of public incident reports.
4. Determine artifact classification/recipients and exposure window.
5. Rotate/adjust signing credentials if compromise evidence warrants it.
6. Fix URL logging, referrers/caching, and overly long expiries.
7. Switch to authenticated downloads or risk-matched controls.
8. Follow up on vendor/client copies that cannot be recalled automatically.

### 33.3. Incident C — Connector Exported Wrong Tenant

1. Halt the affected connector and token scope.
2. Audit tenant mappings, joins, record lists, and output fields.
3. Determine how much the destination received, when, and what copies exist.
4. Protect audit metadata; do not duplicate raw datasets.
5. Revoke/quarantine recipient copies where feasible under proper authority.
6. Fix server-side verified tenant scope and add negative tests.
7. Evaluate impacts/notifications under policies, laws, and contracts.
8. Do not resume until re-evaluation, canary testing, and owner sign-off.

### 33.4. Incident D — Forgotten Export File in a Cloud Bucket

1. Block public/download access or isolate the bucket/prefix per policy.
2. Check owner, active jobs, legal holds, and purpose.
3. Inventory keys, versions, replication, multipart uploads, and backups.
4. Build an approved cleanup manifest; avoid wildcard bulk deletes.
5. Executor deletes only authorized objects/versions.
6. Verifier inspects actual storage and documents limitations.
7. Retain `CLEANUP_PARTIAL` if versions or backups remain unhandled.
8. Add lifecycle rules, orphan alerts, and regression tests.

### 33.5. Incident E — Restore Revives Expired Exports

1. Isolate the restored environment; keep download APIs closed.
2. Read the current export/deletion/revocation ledger.
3. Inspect files/jobs/links restored from the old snapshot.
4. Cancel/quarantine artifacts lacking active purpose/authorization.
5. Do not replay revoked/expired delivery jobs.
6. Rebuild indexes/caches from current source/policy state.
7. Run negative access and tenant-isolation tests before reopening.
8. Record restore evidence/owner sign-off and update DR runbooks.

### 33.6. Incident F — Personal Rights Export Contains Third-Party Data

1. Verify requester identity and request scope securely.
2. Identify records with mixed-party content or competing obligations.
3. Route ambiguous cases for authorized review rather than auto-exporting everything.
4. Prepare minimal output with justified redactions/withholdings where applicable.
5. Inspect attachments, PDF text layers, and metadata.
6. Deliver via an appropriately authenticated/restricted channel.
7. Log metadata about decisions and delivery without storing full raw files in logs.
8. Keep data subject export workflows separate from admin bulk exports.

### 33.7. Never Hide UNKNOWN Behind "Resolved"

Incident reports should document **which channels were blocked, which copies were verified, which areas remain unverified, accountable owners, review dates, and claim boundaries**.

## 34. Case Study: SaaS Export on an Appointment Booking Platform

**Hypothetical architecture:** An enterprise runs an appointment SaaS, a Spring Boot integration service, PostgreSQL, an API gateway, Redis, Kafka, BI/warehouse, object storage, a notification vendor, a support ticketing system, and backup/DR. Customers belong to multiple tenants. Data uses hypothetical labels such as **INTERNAL**, **CONFIDENTIAL**, **PERSONAL_CONTACT**, and **SECRET**.

### 34.1. Requirement 1 — Monthly Operations Report

**Business question:** How many appointments completed or canceled per month, per authorized facility?

**Not needed:** emails, phones, raw notes, `customerRef`, exact IPs, marketing identifiers.

**Design:**

1. Data owner approves purpose **BOOKING_MONTHLY_AGGREGATE**.
2. Verified actor holds reporting rights for the specific tenants/facilities.
3. Source projection selects only month, status, and count.
4. Small-group disclosure review matched to recipient/report usage.
5. Output schema allowlist and content validation.
6. Store artifact in managed staging with approved TTL.
7. Authenticated download or managed BI delivery.
8. Log safe manifest, job status, row count, recipient, and policy version.
9. Clean up temporary copies and verify within scope.

### 34.2. Requirement 2 — Support Partner Resolving a Specific Ticket

An authorized vendor helps resolve an issue on a specific ticket. They do not need **the tenant's entire appointment table**, though they may need error codes, service versions, and reviewed excerpts.

| Component | Minimal Design |
|---|---|
| Scope | Verified ticket/case refs; no export-all |
| Recipient | Partner listed in approved recipient registry |
| Purpose | Strictly resolving the support case |
| Fields | Error codes, reduced technical context |
| Sensitive notes | Redaction/manual review when needed |
| Attachments | Strictly required files, scanned/classified, true redaction |
| Delivery | Managed recipient channel, policy-bounded access |
| Retention | Per contract/case lifecycle |
| Audit | Safe ticket/export reference and outcome |
| Deletion | Request and attestation per contract |

**Checkpoint:** A support admin able to view all appointments in the UI still cannot bulk-send them to a vendor. Approval for a **case-specific share** never extends to bulk dataset exports.

### 34.3. Requirement 3 — Syncing to BI SaaS

An approved connector holds an API token. On day one, it reads the raw `appointments` table and lands emails in staging because the default adapter pulls full schemas.

**Fix:** export only the approved dataset projection directly from the source; bind token scope, tenant, recipient, region, and purpose. Reject/review any new fields before materializing them. For historical data already synced to BI, inventory copies and handle them under retention obligations rather than fixing only future runs.

### 34.4. Realistic Job Flow

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant A as SaaS Export API
    participant P as Policy & Approval
    participant W as Trusted Worker
    participant S as SaaS Source
    participant O as Managed Artifact
    participant D as Delivery Gateway
    participant R as Recipient

    U->>A: Request approved monthly report
    A->>P: Identity, tenant, purpose, fields, recipient
    P-->>A: Approved manifest scope/version
    A-->>U: ACCEPTED + safe jobRef
    A->>W: Enqueue versioned job
    W->>P: Recheck current authority
    W->>S: Query authorized projection/snapshot
    S-->>W: Minimal report rows
    W->>O: Generate encrypted managed artifact
    W->>P: Validate schema/content/DLP
    P-->>W: Approved for delivery
    W->>D: Bind artifact to verified recipient
    D->>R: Authorized delivery
    D-->>A: Delivery outcome metadata
    W->>O: Cleanup per artifact policy
    O-->>A: Scoped cleanup outcome
    A-->>U: Status with limitations
~~~

### 34.5. When a File Is Generated but Not Yet Received

Suppose the object file was created, passed DLP, and a download link was issued, with no download evidence yet. Status may read:

~~~json
{
  "jobRef": "booking-export-demo-77",
  "manifestVersion": 3,
  "executionStatus": "SUCCEEDED",
  "contentValidation": "PASSED_FOR_DECLARED_FIELDS",
  "deliveryStatus": "ACCESS_GRANTED",
  "recipientCopyStatus": "UNKNOWN",
  "artifactCleanupStatus": "PENDING",
  "overallStatus": "NOT_FULLY_VERIFIED",
  "nextAction": "RECONCILE_DELIVERY_AND_ARTIFACT_LIFECYCLE"
}
~~~

Never report "customer received and deleted the file" based on `ACCESS_GRANTED`.

### 34.6. Schema Drift or Sensitive Ticket Notes

The SaaS provider adds `alternateEmail`, while the contract allows only the three aggregate fields. A strict allowlist omits the new field; CI/schema drift alerts trigger, and the data owner reviews any proposed contract change. Free-text support notes are never exported automatically; apply scanning, structured projection, or proper review prior to sharing.

### 34.7. Deleting Source Data After Export

The lifecycle owner inventories managed artifacts, object versions, BI staging, email vendors, downloads, and snapshots. Copies with proof become `VERIFIED_FOR_SCOPE`; unconfirmed vendor copies stay `UNKNOWN`. Never claim "all data erased" without evidence covering downloaded files or backups.

### 34.8. Migrating Off a SaaS Platform

When a contract ends, migration exports require broader scope than monthly reports:

- Inventory business data, attachments, metadata, audit objects, and ownership.
- Approved migration purpose/recipient and tenant scope.
- Schema, format, encoding, and relationship mappings.
- Data classification and secret exclusions.
- Completeness/correctness reconciliation.
- Encrypted managed transfers and bounded credential lifetimes.
- Destination import verification, ACLs, and retention.
- Old tenant access revocation and contract exit.
- Return/deletion/backup obligations at the legacy SaaS.
- Evidence of unknown or non-exportable fields.

**Migration completeness** never excuses skipping authorization or minimization: preserve data tied to valid purposes/obligations without blindly copying secrets, stale logs, or unneeded records into the new environment.

## 35. KPIs and SLOs for a SaaS Export Program

| Metric | What Is Measured | Caveat |
|---|---|---|
| Export contract coverage | Share of jobs with scope/purpose/owner | Config presence does not prove runtime compliance |
| Source projection coverage | Fields exported strictly via allowlist | Nested fields can still slip through |
| Direct PII export count | Identifying fields inside outputs | Never judge by file size alone |
| High-risk approval coverage | Sensitive exports properly reviewed | Approval does not replace content checks |
| Unauthorized export denials | RBAC/ABAC enforcement | Not every denial indicates an attack |
| Cross-tenant leakage incidents | Isolation failures | Requires ongoing negative testing |
| DLP pre-delivery block rate | Issues caught prior to transfer | False positives/negatives need review |
| Unknown recipient/data flows | Uninventoried destinations | Zero may reflect blind spots |
| Export job completion time | End-to-end duration | Separate approval wait, generation, delivery |
| Partial/canceled jobs | Failed jobs and lingering copies | Do not hide orphan files |
| Row/field reconciliation failures | Completeness/schema errors | Matching counts do not prove matching records |
| Link lifetime violations | Signed URLs exceeding policy | URL expiry does not delete files |
| Download access anomalies | Unusual download patterns | May be valid use requiring review |
| Temp artifact cleanup coverage | Managed copies with verified cleanup | Excludes client/vendor copies |
| Previous-version residue | Unhandled prior object versions | Deleting current key alone is insufficient |
| Vendor attestation backlog | Unconfirmed recipient copies | ACK is not deletion |
| Export schema drift alerts | Reviewed new columns/APIs | Simple linters are insufficient |
| Restore reappearance | Resurrected old exports | Must be tested in DR drills |
| Credential scope/age | Valid OAuth/API grants | Token rotation does not wipe synced data |
| BI/source duplication | Unneeded raw fields materialized | Fewer report columns alone is not enough |
| Audit data minimization | Absence of raw files/tokens in logs | Event metadata still needs retention |
| Quota/egress risk alerts | Bulk exfiltration signals | Interpret with purpose and user context |
| DSAR/migration scope accuracy | Exact records/subjects exported | Follow dedicated deadlines/exceptions |

### 35.1. SLOs Need Clear Start and End Definitions

- Does the clock start at **request received** or **approved**?
- Does it finish when **generated**, **validated**, **delivered**, or **cleaned up**?
- How are approval delays, holds, or recipient outages counted?
- Do high-risk exports need distinct SLOs?
- How are out-of-band vendor or device copies reported?
- Could SLO pressure tempt teams to skip DLP or approvals?

Never use an SLO to justify bypassing policy or claiming completion while evidence is missing.

### 35.2. Never Rely on "Successful Export Count" as the Sole Positive KPI

A team generating fewer files through clean aggregate reports may be safer and more effective than one generating thousands of raw CSVs. Measure **unnecessary exports avoided, fields minimized, actual recipient scope, and verified lifecycles** alongside utility.

## 36. Common SaaS Export Mistakes

1. **Assuming anyone with view access can bulk export.**
2. **Checking only role names without tenant or record scope.**
3. **Trusting client-supplied `tenantId`.**
4. **Skipping job owner checks on download endpoints.**
5. **Using sequential job IDs as file access tokens.**
6. **Running `SELECT *` and dropping emails right before writing output.**
7. **Failing to inspect nested JSON fields.**
8. **Masking in the UI while serving raw fields in exports.**
9. **Sharing whole customer datasets when aggregates suffice.**
10. **Ignoring re-identification risks from very small groups.**
11. **Assuming PII without email is anonymous.**
12. **Skipping classification of attachments, metadata, and ZIP contents.**
13. **Drawing PDF black boxes instead of performing true redaction.**
14. **Ignoring CSV formula injection.**
15. **Leaving bulk job sizes, rates, and concurrency uncapped.**
16. **Assuming OAuth scopes automatically minimize exported fields.**
17. **Giving service accounts indefinite read-all across tenants.**
18. **Putting API tokens in URLs or logs.**
19. **Letting users supply arbitrary export destinations.**
20. **Validating only recipient domains while ignoring identity/purpose.**
21. **Issuing download links before content validation/DLP completes.**
22. **Treating HTTP 202 as file generation complete.**
23. **Treating a queue ACK as recipient delivery complete.**
24. **Skipping permission rechecks after jobs sit in queues.**
25. **Failing to define snapshot/cursor consistency semantics.**
26. **Using offset pagination over changing data without reconciliation.**
27. **Ignoring SaaS vendor schema drift.**
28. **Omitting deletions/tombstones from sync APIs.**
29. **Replaying old backups and resurrecting deleted records.**
30. **Treating expired signed URLs as deleted files.**
31. **Failing to account for files downloaded to laptops.**
32. **Neglecting staging object versions and cross-region replicas.**
33. **Backing up temporary exports beyond their purpose.**
34. **Keeping staging files with no owner or TTL.**
35. **Relying on post-transfer DLP alerts as prevention.**
36. **Letting DLP scanners hoard raw copies without retention.**
37. **Treating unscannable encrypted archives as safe by default.**
38. **Failing to evaluate SaaS B regions and subprocessors.**
39. **Equating connector installation with blanket transfer approval.**
40. **Lacking data schedules and deletion/return clauses.**
41. **Mistaking vendor deletion ACKs for actual erasure.**
42. **Conflating generated, delivered, and cleanup-verified states.**
43. **Logging full CSVs, emails, or signed URLs in audits.**
44. **Retaining audit metadata forever without policy.**
45. **Ignoring purpose expiration or user access revocation.**
46. **Reusing one export endpoint for DSARs, migrations, and reports without separation.**
47. **Exposing third-party content inside DSAR attachments.**
48. **Letting migration exports leak hidden secrets or skip completeness checks.**
49. **Mistaking a file digital signature for proof of data minimization.**
50. **Hiding `UNKNOWN`/`PARTIAL` states behind a single `SUCCESS` badge.**

## 37. Hands-On Exercise: Designing Purpose-Bound SaaS Exports

**Prompt:** A multi-tenant SaaS business manages customer data and needs monthly BI reports, support-vendor ticket exchanges, incremental data warehouse syncs, and migration readiness. The SaaS involves a UI, bulk APIs, webhooks, object storage, email, and managed cloud backups. Current exports dump full CSVs with emails/phones/notes using long-lived shared links and no recipient inventory.

### Task 1 — Classify Use Cases

Separate manual aggregate reports, case-specific vendor transfers, scheduled incremental syncs, data subject exports, and migrations. Explain why they cannot share identical field sets, permissions, or retention.

### Task 2 — Data Inventory

List source tables, fields, labels, attachments, report metadata, temp artifact zones, user download devices, vendor copies, and backups. Assign owners to each.

### Task 3 — Scope Contract

Draft a contract for the monthly report: purpose, allowed fields, verified tenant/facility scope, user roles, recipient, destination, format, policy version, retention, and verification method.

### Task 4 — Export Permissions

Design RBAC+ABAC separating view, aggregate export, sensitive bulk, approve, execute, download, and audit. Write negative tests for tenant A trying to download tenant B's file via job ID.

### Task 5 — SQL Projection

Write the monthly aggregate query without `SELECT *`, emails, phones, or notes. Explain how to handle tiny groups and row-level requester rights.

### Task 6 — CSV/XLSX/PDF Safety

Design checks for formula injection, hidden sheets, filenames/metadata, and PDF redaction using synthetic fixtures without generating live exploit payloads in production.

### Task 7 — Bulk Async State Machine

Model `RECEIVED`, `APPROVAL_PENDING`, `GENERATING`, `VALIDATING`, `READY`, `ACCESS_GRANTED`, `DELIVERED`, `CLEANUP_PENDING`, `PARTIAL`, and `EXPIRED`, highlighting every authorization recheck point.

### Task 8 — Pagination and Snapshots

Compare offset vs. keyset pagination under concurrent mutations. Propose source snapshots/watermarks, cursor binding, duplicate/missing checks, and honest limitations when SaaS lacks consistent reads.

### Task 9 — Incremental Sync

Write pseudocode handling upserts/deletes/tombstones, idempotency, out-of-order events, cursor replays, and permission changes between sync intervals.

### Task 10 — SaaS-to-SaaS Connectors

Define OAuth scopes, token handling, recipient data schedules, regions, subprocessors, training restrictions, and contract change triggers.

### Task 11 — Delivery

Compare authenticated downloads, signed URLs, and API push. Explain why link revocation does not delete downloaded files, and design a destination allowlist against SSRF.

### Task 12 — Artifact Lifecycle

Map temp files, object versions, multipart uploads, scanner samples, caches, emails, BI staging, and backups. Build a cleanup manifest with owners, TTL policy refs, and per-copy evidence.

### Task 13 — YAML Policy

Author a policy for the approved monthly report covering field allowlists, data class, recipients/regions, quotas, validation/DLP, job rechecks, delivery, audits, and retention. Explain why YAML alone does not enforce runtime controls.

### Task 14 — Java / Spring Boot

Implement the request intake API (without client-controlled fields/tenants), policy service, trusted worker, content validator, authenticated download, and cleanup coordinator, separating receipts from completed states.

### Task 15 — Data Subject Export

Design identity verification, record scoping, third-party data exceptions, output formats, delivery, and audits. Explain why unrestricted admin bulk-export endpoints cannot be used.

### Task 16 — Migration and Termination

Create a checklist covering inventory, scoped transfers, completeness reconciliation, destination ACLs, source SaaS decommissioning, contractual return/deletion, and backups.

### Task 17 — Incident Runbook

Simulate a leaked signed link containing full emails. Detail containment, access investigation, recipient copies, risk assessment, remediation, evidence, and preventive tests.

### Task 18 — Test Suite

Select at least 25 scenarios from the 100-test matrix, required to cover cross-tenant access, schema drift, DLP, pagination mutations, role revocations, signed URLs, vendor ACKs, object versions, restores, and audit secrets.

### Task 19 — KPIs and Reporting

Propose KPIs for unnecessary-export reduction, raw-field exposure, recipient coverage, cleanup backlogs, anomalous downloads, source-deletion propagation, and unknown copies. Draft an internal notice for a job marked **DELIVERED yet CLEANUP_PARTIAL**.

### Task 20 — Designing a Zero-Export Alternative

If leadership only wants to see this month's cancellation totals, compare a view-only dashboard, a parameterized aggregate API, and CSV downloads. Explain when **never generating a file** is the stronger risk-reduction choice.

### Suggested Acceptance Criteria

- Clear **purpose** and approved recipient.
- **Tenant/record/field** scopes enforced server-side without trusting clients.
- **Aggregation/projection** applied prior to materialization.
- **Format-specific safety** and pre-delivery DLP verified.
- **Async manifests** bound to source/field/policy versions and consistent read semantics.
- **Delivery != deletion**, and link expiry != recipient copy cleanup.
- **Vendors/backups/object versions** tracked with owners, policies, and evidence.
- **UNKNOWN/PARTIAL** reported candidly rather than collapsed into SUCCESS.

## 38. SaaS Export Acceptance Checklist

### 38.1. Purpose, Permissions, and Scope

- [ ] Every export use case has a documented purpose and business/data owner.
- [ ] UI, API, scheduled, connector, bulk, DSAR, and migration export paths are inventoried.
- [ ] Requesters are authenticated and hold export-specific permissions.
- [ ] Tenant and record permissions are computed server-side.
- [ ] Field allowlists align with source schemas and data classifications.
- [ ] `SELECT *` and full DTO serialization are avoided prior to filtering.
- [ ] Nested JSON fields and newly added source schema fields do not auto-export.
- [ ] Classification, PII, proxies, and secrets are reviewed prior to transfer.
- [ ] Recipient, purpose, format, and destination are bound in scope approvals.
- [ ] High-risk exports enforce step-up auth and independent approval when required by policy.
- [ ] Approvals and authorizations are rechecked before querying and before delivery.
- [ ] View-only roles do not inherit bulk export rights.
- [ ] DSAR/portability and migration exports maintain distinct workflows and permissions.

### 38.2. File Generation and Protection Mechanics

- [ ] Source-side projections and row scopes are enforced.
- [ ] Quotas govern file size, row counts, job counts, and rates.
- [ ] Bulk jobs use versioned manifests and idempotency keys.
- [ ] Pagination, snapshot, and cursor semantics are explicitly defined.
- [ ] Duplicates, missing rows, and completeness are reconciled where required.
- [ ] Output schemas and contents are validated against allowed fields.
- [ ] CSV/Excel formula injection defenses are tested.
- [ ] Hidden XLSX sheets, PDF text layers, and ZIP entries are inspected.
- [ ] Unknown or uninspectable files do not default to safe.
- [ ] Pre-delivery DLP gates run where risk warrants.
- [ ] Artifact filenames and object keys exclude raw identifiers.
- [ ] Staging storage resides in managed zones with appropriate access control and encryption.
- [ ] Tokens, signed links, and raw export contents are never logged.
- [ ] Temporary files and aborted multipart uploads undergo verified cleanup.
- [ ] Object versions, snapshots, and replication are covered by lifecycle reviews.
- [ ] Backup restores cannot republish old exports or jobs against current policy.

### 38.3. Delivery and Recipient Management

- [ ] Recipients are verified against an approved registry.
- [ ] Arbitrary unvalidated callback URLs are rejected.
- [ ] OAuth/API token scopes are minimized and lifecycle-managed.
- [ ] Signed URLs have short expiries and do not bypass recipient authorization.
- [ ] Download endpoints prevent IDOR and cross-tenant reads.
- [ ] `ACCESS_GRANTED`, `DOWNLOADED`, and `RECIPIENT_RECEIVED` are tracked separately.
- [ ] Policies address local/client downloads and downstream re-sharing.
- [ ] Vendor, subprocessor, and region changes trigger re-review.
- [ ] Copies held in SaaS B carry retention, return/deletion rules, and evidence.
- [ ] Source corrections and deletions trigger downstream copy evaluation.
- [ ] Revoked or expired links are never reported as deleted files.

### 38.4. Auditing, Testing, and Operations

- [ ] Audits log safe refs, policy/approval versions, scope, recipients, and outcomes.
- [ ] Full export files are never attached as audit evidence.
- [ ] Audit metadata enforces its own permissions and retention.
- [ ] `PARTIAL` and `UNKNOWN` states capture missing evidence explicitly.
- [ ] Cleanup failures carry owners, bounded retries, and escalation paths.
- [ ] Sensitive volume, recipient, and anomaly monitoring respects privacy rules.
- [ ] Contract tests run whenever SaaS providers add fields or alter APIs/schemas.
- [ ] Positive and negative tests cover RBAC, ABAC, and export IDOR.
- [ ] Race-condition tests verify permission revocation mid-job.
- [ ] Tests cover object versions, backup restores, and data reappearance.
- [ ] Egress payloads are verified end-to-end against approved destinations.
- [ ] Test suites use synthetic data rather than pulling production PII into CI.
- [ ] SLOs separate approval wait, file generation, delivery, and cleanup.
- [ ] Subject-matter QA, privacy/legal, and contract owners review at appropriate gates.

**Key takeaway:** *SaaS export* is the act of **moving data outside a service's routine governance boundary**. It must uphold **purpose, classification, field/record minimization, export-specific RBAC/ABAC, recipient and destination control, pre-delivery validation/DLP, safe delivery, retention, audits, and deletion evidence**. Strong designs **avoid exporting files whenever view/aggregate APIs work**, create strictly minimal copies only when needed, bind jobs to versioned manifests, and never equate **job accepted, file generated, link granted, recipient received, and cleanup verified**. For client downloads, vendors, object versions, and backups, report only what is actually verified and preserve **PARTIAL/UNKNOWN** wherever evidence is missing.
