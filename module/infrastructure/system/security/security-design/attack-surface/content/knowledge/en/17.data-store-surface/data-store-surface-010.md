# Data export

Applications and data platforms frequently let users export reports, transaction lists, customer records, activity histories, or dataset copies for analysis. This capability may return a few records over an API or generate large files via asynchronous workers into object storage. Regardless of mechanism, every export creates an egress path out of the data store and can cross application, tenant, organizational, or provider boundaries.

**Data export** is the process of selecting, extracting, transforming, and delivering data from a system or data store to a user, application, or external storage target. The attack surface spans export endpoints, data queries, filters and access permissions, job queues, workers, temporary files, object storage, download links, output formats, sharing channels, and downstream copies.

A minor authorization flaw can turn a reporting feature into a path for reading another tenant's data. An over-privileged export job can extract more data than the requester is authorized to view. A CSV file can execute formulas when opened in spreadsheet software; a download link can be shared or retained longer than intended. Consequently, the entire export lifecycle must be protected—from initial request through file expiration and deletion.

## 1. Why does data export create an attack surface?

Exports consolidate data from multiple tables, services, or sources into portable artifacts that are easy to download, copy, and share. This shifts risk in several ways:

- Distributed system data becomes concentrated in a single file.
- Read privileges across multiple sources may aggregate into a single worker.
- One file may span multiple tenants, data types, or sensitivity levels.
- Data leaves the application's online access controls.
- Files can persist on personal devices, email, shared drives, or external services.
- Exported copies can outlive revoked access inside the application.
- Files can be opened by external software that interprets content unexpectedly.

Even an endpoint returning a single page of records acts as an export if users can paginate to harvest an entire dataset. Do not limit export surface reviews strictly to CSV downloads or "export all" buttons; list APIs, reports, backups, replication, and data sharing can also create egress paths.

### 1.1. Security Objectives

Export designs must protect:

- **Confidentiality:** only authorized people and systems receive data.
- **Integrity:** files reflect accurate source data, remain tamper-free, and have verifiable provenance.
- **Availability:** exports cannot exhaust databases, queues, workers, CPU, memory, or storage.
- **Privacy:** export only necessary data for a valid purpose and limited lifetime.
- **Tenant isolation:** one tenant's data never appears in another tenant's export.
- **Accountability:** trace who requested, who approved, which worker processed, and who downloaded the file.

## 2. Lifecycle of an export

A typical export flow:

~~~mermaid
flowchart LR
  requester["User / API client"] --> request["Export request"]
  request --> authz["Authentication and authorization"]
  authz --> scope["Scope, filters and data minimization"]
  scope --> queue["Export job queue"]
  queue --> worker["Isolated export worker"]
  worker --> source["Approved data stores"]
  worker --> temp["Temporary artifact storage"]
  temp --> validate["Validate, classify and encrypt"]
  validate --> publish["Approved download location"]
  publish --> download["Authorized download"]
  download --> expire["Expiry and deletion"]
  authz --> deny["Reject / audit"]
  validate --> deny
~~~

Each stage requires explicit states, owners, permissions, and resource limits. Never let an authenticated request generate a file from arbitrary queries or data sources specified by the client.

### 2.1. Export Job States

A job may track states such as:

- Requested: request received.
- Authorized: actor, tenant, purpose, and scope verified.
- Queued: waiting for a worker.
- Processing: reading and transforming data.
- Validating: verifying schema, record counts, and output policy.
- Ready: file published for download.
- Failed: technical processing error.
- Rejected: request denied by policy.
- Expired: download window elapsed.
- Deleted: artifacts and scoped copies removed per policy.

State transitions must be server-managed. Clients must never force jobs to `Ready` or alter owners, tenants, object keys, and download locations.

### 2.2. Synchronous vs. Asynchronous

Small exports can return data directly in the response. Large exports should run asynchronously to avoid tying up HTTP requests, overloading web workers, or causing unpredictable timeouts.

For asynchronous exports, enforce authorization at both points:

1. Job creation: verify the requester is allowed to export the chosen dataset.
2. File download: verify the downloader remains authorized to receive the artifact, the job belongs to the right tenant, and the file has not expired.

If a user's privileges are revoked while a job is running, apply an explicit policy: cancel the job, finish yet block download, or require re-approval. Never assume permissions valid at job creation remain valid indefinitely.

## 3. Entry points and export types

| Entry Point | Examples | Risks to Evaluate |
|---|---|---|
| Web UI | CSV/XLSX download buttons | IDOR, missing filters, file sharing |
| REST/GraphQL APIs | Report or bulk export endpoints | Authorization, pagination, and query abuse |
| Admin consoles | Organization-wide data exports | Elevated privileges and approvals |
| Scheduled reports | Reports sent on a schedule | Stale recipients, changed permissions |
| Data warehouses | Extracts from tables or views | Broad privileges and multi-source data |
| Partner integrations | Exports to partner systems | Trust, contracts, and target destinations |
| Backup/restore | Database dumps or snapshots | Complete datasets and sensitive metadata |
| Support tools | Data downloads for ticket handling | Support privileges and cross-tenant access |
| CLI/automation | Scripts downloading via APIs | Credentials and local storage |

### 3.1. Record-Level Exports

An endpoint exporting a single record or page still requires object-level authorization. Never infer access rights merely because a client knows a record's ID or UUID.

### 3.2. Bulk Exports

Bulk exports can touch thousands or millions of records. Cap record counts, durations, frequencies, tenant scopes, and data types. Separate bulk export permissions when risk exceeds single-record viewing.

### 3.3. Scheduled Exports

Recurring reports can keep sending data after employees change teams, leave, or partner contracts terminate. Periodically review recipients, destinations, owners, purposes, and access rights; membership changes must update schedules.

## 4. Authentication and authorization

Exports must verify the requester, target data, and destination. A user authorized to view a report page is not automatically authorized to export the full dataset or download files created by others.

### 4.1. Verifying Actor and Tenant

For every request, confirm:

- Which user, service principal, or workload identity is the actor?
- Which tenant or organization does the actor belong to?
- Does the actor hold export permission for this data category?
- Does the actor hold rights to the specific records?
- Are MFA, approval, or ticket requirements met?
- Is exporting to the requested destination allowed?

Derive tenant context from verified identity and checked membership; never trust client-supplied tenant IDs. If a request carries a tenant ID, verify server-side that the actor is authorized inside that tenant.

### 4.2. Row-Level Authorization

Export queries must apply the same row-level conditions as online views. If a user may view only records assigned to their team or customer, exported files must enforce the exact same boundary.

Avoid:

- Querying with a cross-tenant database account and filtering partially in the frontend.
- Treating client-supplied filters as the sole authorization check.
- Dropping owner, membership, or record-status checks in export code paths.
- Letting query parameters alter tenant or scope without verification.

### 4.3. Column-Level Authorization

Users may view names and statuses while being barred from exporting national IDs, financial details, or personal data. Define exportable fields by role, purpose, and data classification.

Enforce a server-side field allowlist. Avoid querying entire objects and stripping sensitive fields in the frontend, as excluded data may still reach responses or artifacts.

### 4.4. Authorization at Download Time

Download endpoints must verify:

- Which actor or tenant owns the job ID.
- Whether the downloader is permitted to receive the file.
- Whether the file is in `Ready` state.
- Whether the file is unexpired and unrevoked.
- That the artifact key comes strictly from the server-side job record.

Never accept arbitrary storage paths or object keys from clients. Verify permissions before issuing signed URLs or streaming bytes.

### 4.5. IDOR and Enumeration

If download endpoints use sequential or predictable IDs, attackers can probe other jobs. Unguessable UUIDs reduce enumeration yet never replace authorization.

Treat unpredictable IDs as defense-in-depth. The server must still validate ownership, tenant, status, and expiration on every access.

## 5. Data minimization and data classification

Exports often grab every column "just in case." This increases the volume leaving the system and raises impact if files leak.

### 5.1. Export Only Needed Data

Before enabling an export, define:

- Specific business purpose.
- Authorized recipients or systems.
- Required data types.
- Time range and record scope.
- Mandatory fields versus removable fields.
- Required format and granularity.
- Usage duration and retention limit.

Never export password hashes, access tokens, session secrets, API keys, private keys, or unrelated internal fields. Never dump entire tables merely because the query account holds read rights.

### 5.2. Data Classification

Classify per organizational policy, such as:

- Public: approved for public release.
- Internal: internal use only.
- Confidential: restricted customer, business, or operational data.
- Restricted: highly sensitive identifiers, financial data, credentials, or strictly regulated data.

Each tier should govern who may export, who may receive, transport channels, encryption, watermarking, approvals, retention, and post-download handling.

### 5.3. Masking and Pseudonymization

If recipients only need trend analysis, export masked or pseudonymized data rather than direct identifiers.

Examples:

- Exporting birth month instead of full date of birth.
- Exporting only the last four characters of account numbers where appropriate.
- Replacing customer IDs with non-reversible analytics identifiers.
- Aggregating data by group or time bucket.
- Excluding free-text fields that could contain personal data.

Pseudonymization is not anonymization. If mapping tables or auxiliary data exist, individuals may still be re-identified. Assess re-identification risk and restrict access to mappings.

### 5.4. Aggregation and Group Thresholds

Summary reports reduce exposure yet can still leak individual facts when groups are small or overlapping filters enable differencing. Set minimum group thresholds, limit repeated queries, and check for differencing across reports.

## 6. Query design and resource controls

Exports can execute heavy or complex queries that degrade databases and competing workloads.

### 6.1. Parameterized Queries

Never concatenate client inputs directly into SQL or query expressions. Use parameterized queries or safe query builders; allowlist column names, sort orders, and filter operators.

Table names, column names, and sort directions generally cannot be parameterized like values. Use static server-side mappings instead of passing arbitrary strings into queries.

### 6.2. Scope and Filtering

Servers must inject tenant scope and authorization filters before querying data. Client-supplied filters may only narrow datasets within authorized bounds—never expand them.

Conditions to verify:

- Tenant or organization.
- Owner/team membership.
- Record visibility and status.
- Date range.
- Data classification.
- Field selection.
- Export purpose.

### 6.3. Pagination and Snapshots

Large exports should stream via batches or cursors rather than loading full datasets into memory. Cap page sizes and ensure deterministic ordering so changing data neither skips nor duplicates records.

Where consistency matters, use appropriate snapshot times or transaction isolation. For long-running exports, record the snapshot timestamp so recipients know which state the file reflects.

### 6.4. Quotas and Rate Limits

Restrict:

- Concurrent exports per user, tenant, and system.
- Maximum record count or byte size.
- Queryable time windows.
- CPU, memory, database connections, and worker execution time.
- Report generation frequency and queue wait times.
- Query cost or full-scan thresholds.

Never retry infinitely on query errors or quota breaches. Implement backoff, retry caps, and clear failure states.

## 7. Asynchronous export jobs

Asynchronous jobs decouple HTTP requests from heavy work, introducing trust boundaries across APIs, queues, workers, and storage.

### 7.1. Minimal Job Payloads

Queue messages should carry only the job ID and references to validated server-side configurations. Avoid placing arbitrary queries, raw SQL, credentials, or sensitive payloads in queues.

Workers must read job records from a trusted store and verify:

- The job is in a valid state.
- The job has not been canceled or expired.
- Tenant and owner have not been altered.
- Data scope and field allowlists are approved.
- The worker identity is authorized to read the source and write to the target destination.

### 7.2. Worker Identity

Workers should not use database admin accounts or shared storage credentials across all exports. Issue dedicated workload identities with read access only to needed data sources and write access strictly to the job's staging area.

When exports span sensitivity tiers, consider isolating workers or queues by trust level so lower-trust jobs cannot leverage privileged job credentials.

### 7.3. Idempotency and Duplicate Jobs

Clients may resend requests after timeouts or retries. Use idempotency keys or deduplication by actor, scope, and window. Prevent retries from spawning duplicate sensitive files or sending repeated download emails.

### 7.4. Canceling and Revoking Jobs

Support job cancellation when requesters withdraw requests, permissions change, or risk is detected. Workers must check cancellation status at checkpoints and clean up temporary files per procedure.

## 8. Temporary storage and object storage

Exports typically stage files prior to release. Treat staging areas like sensitive data stores because they may hold the full extracted dataset.

### 8.1. Isolated Staging Areas

- Use private buckets/containers.
- Separate prefixes or objects by job and tenant.
- Never place files in web roots or public directories.
- Use server-generated random object keys.
- Never let clients specify paths or object names.
- Grant write access solely to workers and read access solely to authorized download services.
- Enable encryption at rest per policy.
- Enforce tight lifecycles and cleanup.

### 8.2. Temporary Files on Workers

When workers write to local disk:

- Use a dedicated directory per job.
- Set minimal filesystem permissions.
- Cap file sizes and file counts.
- Never use client-controlled filenames in paths.
- Clean up files on success, failure, timeout, and worker restarts.
- Avoid shared persistent volumes unnecessarily.
- Ensure swap, snapshots, and backups do not retain out-of-policy copies.

Application-level deletion does not guarantee bytes vanish from SSDs, snapshots, or object versions. Align storage lifecycles and retention with platform semantics.

### 8.3. Encryption

Encrypt in transit and at rest. For sensitive datasets, consider envelope encryption with per-tenant or per-data-domain keys where supported.

Govern:

- Key owners and usage permissions.
- Rotation and revocation.
- Key policies and auditing.
- Key backup/restore.
- Ability to delete or disable keys when needed.

Encryption at rest does not stop authorized downloaders or readable workers from accessing data. Authorization and key governance remain essential.

## 9. Download URLs and file sharing

Many systems use signed or pre-signed URLs to serve downloads directly from object storage.

### 9.1. Signed URLs Are Bearer Credentials

Anyone holding a valid URL can use it within its expiration and scope. Treat URLs as credentials:

- Keep lifetimes short and aligned with need.
- Target a single specific object.
- Permit only required HTTP methods.
- Never grant bucket listing or access to other objects.
- Never log full URLs in logs, analytics, or tickets.
- Never send over unapproved channels.
- Maintain mechanisms to revoke access or delete objects if links leak.

Some storage providers cannot revoke individual signed URLs prior to expiry directly. In those cases, revoke by deleting/replacing the object, rotating signing keys, updating policies, or routing downloads through an authorizing proxy. Know your provider's semantics.

### 9.2. Pre-Issuance Checks

Before generating a URL, verify the job, actor, tenant, state, expiry, and download policy. Never issue URLs solely because a caller supplies a job ID.

If links are emailed, verify recipient addresses and permissions at issuance time. For sensitive data, consider requiring re-authentication or routing through a download gateway that checks current permissions.

### 9.3. Link Leakage

URLs can appear in browser history, proxy logs, referrers, chat, forwarded emails, or screenshots. Avoid embedding personal data or tenant names in URL paths/queries. Enforce HTTPS, restrict `Referrer-Policy`, and avoid logging query strings holding tokens.

### 9.4. Download Gateways

A download gateway verifies identity and permissions on every download, records audits, enforces rate limits, and streams bytes. It increases control at the cost of bandwidth and application compute. Size quotas and timeouts accordingly.

## 10. Export formats and output risks

File formats dictate how receiving software parses content. Plain text inside a database can be evaluated as formulas, HTML, or control sequences when opened in external tools.

### 10.1. CSV and Spreadsheet Formula Injection

CSV files are commonly opened in spreadsheet software. Cells starting with `=`, `+`, `-`, or `@` may be evaluated as formulas. Leading tabs, carriage returns, line feeds, or spaces can also affect formula detection in some applications.

Mitigations:

- Identify columns containing user-controlled data.
- Escape or force risky values to text per target software behavior.
- Check leading characters even after whitespace/control characters.
- Use maintained CSV libraries with compliant quoting.
- Never build CSV strings via manual concatenation.
- Test opening outputs in organization-supported spreadsheet applications.
- Document which fields are transformed to prevent formula injection.

Prepending a single quote works in some spreadsheets yet is not universal across all software or import modes. When generating XLSX, prefer explicitly writing untrusted values as text-typed cells and never build formula cells from user inputs.

### 10.2. XLSX

XLSX is an OOXML package that can contain formulas, external links, hidden sheets, metadata, and embedded objects. When generating files:

- Write untrusted data into explicit text cells.
- Never generate formulas from user input.
- Disable external links or macros unless required.
- Inspect hidden sheets, defined names, and metadata.
- Keep templates free of unintended formulas or external connections.
- Use maintained, patched libraries.

### 10.3. JSON and XML

JSON/XML require standard serializers rather than string concatenation. Define schemas, encodings, and size caps. Avoid leaking secrets or internal fields caused by serializing full domain objects.

If XML is consumed downstream, watch for external entities and parser configurations at receivers. Export services should not emit DTDs or external references unless required by business specifications.

### 10.4. HTML

HTML exports may hold user-entered content. If opened in browsers or embedded in portals, apply contextual encoding/sanitization, strict CSP, and isolated origins where needed. Never assume downloaded files will always be viewed as plain text.

### 10.5. PDF

PDF exports can hold metadata, links, forms, attachments, or hidden layers. Control author metadata, comments, masked text, and attachments. Drawing black boxes over text does not equate to true redaction; strip underlying content prior to release.

### 10.6. Parquet, Database Dumps, and Analytics Formats

Parquet and columnar formats retain schemas, metadata, partitions, and statistics. Database dumps can include schemas, views, triggers, stored procedures, users, grants, comments, or system data.

Do not treat technical dumps as routine exports. Restrict recipients, encryption, access controls, retention, and restore workflows. Strip credentials, grants, or unnecessary metadata before sharing.

## 11. Data leakage via logs, email, and side channels

Exports do not leak only through the primary artifact. Data can escape via:

- Query, exception, or worker debug logs.
- Queue messages and dead-letter queues.
- Email notifications containing attachments or links.
- Monitoring events and tracing payloads.
- Temporary files, crash dumps, and caches.
- Browser download histories.
- Support tickets and chat.
- Backups or snapshots of staging storage.
- Analytics events carrying filenames, tenants, or query parameters.

Logs should capture only audit metadata: job ID, actor, tenant, record count, digest, status, and timestamps. Never log full rows, tokens, or bearer URLs.

## 12. Auditing and accountability

Every export needs an audit trail answering who requested it, what data was exported, who received it, where the file resides, and when it was deleted.

### 12.1. Events to Record

- Export requested, approved, rejected, and canceled.
- Actor, tenant, purpose, and destination.
- Data scope, filter version, and field allowlist.
- Query/template version or report definition.
- Job ID, worker identity, and processing duration.
- Record count, output size, and artifact digest.
- Classification, masking, and encryption status.
- File ready, link issued, download attempted, and download completed.
- Expiry, revocation, and deletion.
- Approvals, exceptions, and policy version.

### 12.2. Protecting Audit Logs

Centralize audit logs with access controls, retention, and tamper/deletion protection. Never dump full sensitive payloads into logs simply for debugging convenience.

If integrity proof of exported files is needed, store artifact hashes and metadata tied to the job. A hash proves integrity only relative to the recorded digest; protect the hash store and audit records accordingly.

### 12.3. Tracking Downloads

Record download counts, timestamps, actors, tenants, and outcomes. For direct signed-URL downloads from object storage, download logs may live at the storage provider; correlate those logs with job IDs and recipients where feasible.

Never equate issuing a URL with proof the recipient downloaded the file. Distinguish `link issued`, `download started`, and `download completed` where observable.

## 13. Retention, expiration, and deletion

Exports create data copies. Copies require distinct retention windows and deletion rules rather than inheriting source database lifecycles by default.

### 13.1. Setting Expiration

- Define the allowed download window.
- Automatically expire files after an appropriate interval.
- Purge objects and temporary copies via lifecycle policies.
- Revoke jobs or links when risk is detected.
- Never let `Ready` files persist indefinitely.

### 13.2. Effective Deletion

Deleting an object may not delete versions, replicas, backups, or caches. Identify all copies and storage semantics. If versioning or immutable retention is active, understand deletion limits and retention obligations.

### 13.3. Legal Holds and Retention Mandates

Some exports serve as evidence or regulated records. Separate user-delivered files from internal evidence archives. Legal holds require an owner, justification, scope, and release workflow; never use legal holds as a default excuse to keep files forever.

### 13.4. Revocation After Download

Once users download files to devices, the system typically cannot enforce revocation on local copies. Minimize exported data upfront, verify recipients, watermark or label where helpful, establish handling/sharing rules, and record recipient accountability.

## 14. Exporting to third parties

Exports may send data to SaaS tools, partners, data warehouses, SFTP servers, or external cloud accounts. This crosses an organizational trust boundary.

Before enabling:

- Verify business purpose and basis for sharing.
- Define permitted data and fields.
- Verify endpoints, accounts, and recipients.
- Issue dedicated integration credentials.
- Encrypt transport and files where required.
- Limit permissions at the destination.
- Execute contracts, data processing terms, or appropriate agreements.
- Define retention, deletion, and subprocessors.
- Maintain integration revocation workflows.

Never let clients pick arbitrary URLs, buckets, or email addresses for export workers. When user-configured destinations are supported, enforce allowlists, ownership verification, SSRF protections, redirect controls, and sensitivity-based approvals.

### 14.1. SFTP and File Transfers

For SFTP or file transfers:

- Verify host keys or server authentication mechanisms.
- Use dedicated credentials restricted to writing into the target directory only.
- Avoid placing passwords in URLs or logs.
- Avoid sensitive info in filenames.
- Verify checksums and delivery confirmations.
- Clean up files per retention and partner agreements.

### 14.2. Email Delivery

Email is unsuitable for many data classes. If sending links, use short-lived links requiring proper authentication. Verify recipients; prevent CC/BCC mistakes; avoid sensitive info in subjects or attachment names. For restricted data, require a controlled download portal.

## 15. Data export inventory

An inventory reveals what data can leave data stores, via which features, to whom, and under which privileges.

### 15.1. Recommended Fields

| Field | Purpose |
|---|---|
| Export ID / feature | Identifier of the export feature or type |
| Entry point | UI, API, scheduled job, admin, or integration |
| Owner | Responsible team |
| Business purpose | Business justification |
| Source data stores | Databases, warehouses, object stores, or services |
| Data classification | Sensitivity tier |
| Tenant scope | Tenant/organization scope |
| Row filters | Record-level authorization conditions |
| Field allowlist | Columns permitted for export |
| Formats | CSV, XLSX, JSON, PDF, Parquet, or dump |
| Recipients | Users, roles, groups, or external parties |
| Destination | Download gateway, bucket, SFTP, email, or SaaS |
| Worker identity | Principal processing the export |
| Storage location | Staging and final object stores |
| Encryption | In transit, at rest, and key references |
| Expiry/retention | Expiration window and deletion rules |
| Approval | Approval conditions or exceptions |
| Audit | Events and storage destination |
| Limits | Record counts, sizes, rates, and concurrency |
| Last reviewed | Most recent verification date |

### 15.2. Abbreviated Inventory Example

| Export | Source | Scope | Destination | Key Controls |
|---|---|---|---|---|
| Customer profile CSV | Customer DB | Current tenant, field allowlist | Download gateway | Row/column authz, formula-safe CSV |
| Finance report XLSX | Billing DB | Finance role, selected period | Private object storage | Approval, encryption, short-lived link |
| Audit event JSON | Audit store | Security team, date range | Restricted bucket | Immutable audit, retention |
| Partner feed | Warehouse view | Contractual dataset | Partner SFTP | Destination allowlist, encryption, delivery audit |
| Full database dump | Production DB | DBA/incident response | Encrypted evidence vault | Dual approval, break-glass, strict retention |

### 15.3. Reconciling Inventory With Reality

Periodically compare the inventory against:

- API routes and GraphQL schemas.
- UI export controls and report definitions.
- Scheduled jobs and queue consumers.
- Database query logs and data warehouse jobs.
- Object storage access logs and lifecycle rules.
- Email/SFTP/integration configurations.
- IAM/RBAC and workload identities.
- Audit events and download telemetry.

Legacy export features may remain functional even after removal from the UI. Inspect APIs, automation, and service-to-service paths alike.

## 16. Secure export design workflow

### Step 1: Define Purpose and Recipients

Clarify why export is needed, who uses it, and whether summary reports or masked data can replace raw records.

### Step 2: Classify Data

Identify sources, tenants, rows, fields, and classifications. Strip unneeded fields prior to querying.

### Step 3: Design Authorization

Verify actor, tenant membership, role, row-level, and column-level permissions. Define approvals for sensitive or bulk exports.

### Step 4: Design Queries and Quotas

Use parameterized queries, allowlisted filters, pagination/snapshots, and resource budgets. Limit concurrency and retries.

### Step 5: Design Jobs and Workers

Create server-side job records, minimal queue payloads, and dedicated worker identities. Implement cancellation, idempotency, and explicit states.

### Step 6: Protect Artifacts

Write to encrypted private staging storage, validate outputs, and compute artifact digests. Never publish before validation passes.

### Step 7: Issue Downloads

Verify permissions at download time. Use gateways or tightly scoped, short-lived signed URLs with minimal methods.

### Step 8: Audit and Cleanup

Log requests, approvals, jobs, files, downloads, and deletions. Enforce expiration, retention, and copy disposal.

### Step 9: Review and Test

Test allow/deny cases, tenant isolation, formula injection, IDOR, quotas, storage access, and cleanup prior to release.

## 17. Data export security testing

Test only approved accounts, tenants, data stores, and destinations. Use synthetic or test data; avoid real personal data unless strictly needed.

### 17.1. Test Matrix

| Area | Scenario | Expected Outcome |
|---|---|---|
| Authentication | Request lacking valid identity | Denied |
| Tenant isolation | Tenant A user requests Tenant B data | No Tenant B data returned |
| Row authorization | User requests out-of-scope records | Records excluded or request denied per policy |
| Column authorization | User unauthorized for restricted fields | Fields absent from artifact |
| IDOR | User swaps job ID or file ID | Cannot access others' jobs |
| Filter tampering | Client modifies tenant, owner, or scope | Server preserves verified scope |
| Query injection | Filters/sorts contain malicious inputs | Query safe, structure unchanged |
| Bulk limits | Request exceeds record/size quota | Capped or rejected |
| Concurrency | Multiple concurrent exports triggered | Rate limits and queues protect systems |
| Async authorization | Privileges revoked mid-job | Job/download honors policy |
| Worker identity | Worker accesses out-of-scope data store | Denied |
| Storage privacy | Direct access to staging objects | Non-public; requires valid privileges |
| Signed URLs | Expired URL or different object | Download fails |
| URL leakage | Links appearing in logs/referrers | Tokens never leaked |
| CSV formulas | Cells containing formulas or control chars | Exported safely as text |
| XLSX | Input containing formula strings | No unintended formula cells created |
| HTML/PDF | Markup content or masked data | Output properly sanitized/redacted |
| Encryption | Files and transfers | Encrypted per policy |
| Auditing | Request, approval, download, delete | Fully traceable |
| Retention | Expired files | Objects and copies handled per lifecycle |
| Cancellation | Job canceled while running | Worker stops and temp files cleaned |
| External destinations | Client specifies disallowed host | Data never sent to host |

### 17.2. Testing Tenant Isolation

Create two test tenants with distinct records and markers. Have Tenant A's actor invoke every endpoint, filter, report, and download path targeting Tenant B. Inspect direct responses, async files, caches, queues, object storage, and shared links.

### 17.3. Testing Time-Based Permissions

Create a valid job, then revoke privileges or membership before completion or download. Verify behavior matches policy: cancellation, blocked download, or re-approval required. Never let stale permissions persist indefinitely just because a job was created earlier.

### 17.4. Testing File Outputs

Use fixtures with formula prefixes, HTML, Unicode, delimiters, newlines, embedded payloads, and metadata. Open in supported target software to confirm safe display and zero unintended execution.

## 18. Monitoring and export incident response

### 18.1. Anomaly Signals

- Users creating many exports or requesting full datasets above baseline.
- One account exporting multiple tenants or abnormal data scopes.
- Sudden spikes in record counts or file sizes.
- Exports requested from unusual IPs, devices, or hours.
- Job workers accessing out-of-scope data stores.
- Files downloaded repeatedly or from unexpected sources.
- Signed URLs used after actor privilege revocation.
- New destinations or email recipients outside allowlists.
- Export jobs reading restricted data lacking approval.
- Temporary files or artifacts persisting past expiry.

### 18.2. When Unauthorized Data Export Is Suspected

1. Identify export ID, actor, tenant, job, worker, and artifact digest.
2. Halt jobs or invalidate active download links per system capability.
3. Determine source data, row/field scope, and classification.
4. Identify recipients, download counts, destinations, and created copies.
5. Preserve audit logs, query metadata, storage logs, and approval records.
6. Revoke related credentials or integrations.
7. Determine whether files contained another tenant's data or out-of-policy fields.
8. Delete or quarantine artifacts and copies under control.
9. Execute data incident notification workflows per policy and obligations.
10. Fix authorization, queries, worker permissions, or destination controls.
11. Retest the export path and confirm cleanup.
12. Update the inventory, risk register, and owners.

Do not delete a bucket file and assume data is recalled. Recipients may have downloaded or forwarded files; assess real exposure and follow data incident procedures.

## 19. Common mistakes

- **Checking permissions only in the UI:** APIs or download endpoints can be called directly.
- **Trusting client-supplied tenant IDs:** opens cross-tenant data extraction.
- **Granting workers broad database privileges:** one job can read out-of-scope data.
- **Skipping permission checks at download time:** stale access persists after user revocation.
- **Issuing long-lived signed URLs:** shared links remain usable for extended periods.
- **Making export files public:** anyone knowing the URL or object key can download data.
- **Exporting all fields:** inadvertently leaks secrets, PII, or internal metadata.
- **Lacking bulk export limits:** one account can extract massive datasets.
- **Concatenating SQL from input:** enables SQL injection or unintended query scopes.
- **Building CSV manually:** inputs can break delimiters or trigger formulas.
- **Covering PDFs with overlays:** underlying text remains extractable.
- **Failing to clean temporary files:** sensitive data lingers past expiration.
- **Omitting download audits:** prevents knowing who actually retrieved files.
- **Assuming object deletion removes all copies:** versions, replicas, backups, or local downloads may persist.
- **Not reviewing scheduled exports:** outdated recipients or destinations keep receiving data.

## 20. Design and operations checklist

Before releasing an export feature, check:

- [ ] Purpose, owner, actors, and recipients defined.
- [ ] Data classification and tenant scope verified.
- [ ] Server-side row-level and column-level authorization enforced.
- [ ] Clients cannot expand scope via tenant IDs, filters, or object keys.
- [ ] Bulk exports enforce quotas, rate limits, and risk-based approvals.
- [ ] Queries use parameterized values and allowlists for identifiers/sorts.
- [ ] Large exports run as asynchronous jobs with dedicated worker identities.
- [ ] Job payloads contain no arbitrary queries or secrets.
- [ ] Permissions verified at both job creation and download time.
- [ ] Cancellation, idempotency, timeouts, and retry limits implemented.
- [ ] Temporary and object storage are private and encrypted.
- [ ] Download links use narrow scope and appropriate lifetimes.
- [ ] CSV/XLSX outputs protected against formula injection.
- [ ] HTML/PDF outputs properly encoded, sanitized, or redacted.
- [ ] Logs exclude payloads, secrets, and bearer URLs.
- [ ] Audits cover requests, approvals, jobs, downloads, and deletions.
- [ ] Files enforce expiration, retention, and cleanup policies.
- [ ] Third-party exports enforce destination allowlists and owners.
- [ ] Scheduled recipients and integrations reviewed periodically.
- [ ] Inventory covers endpoints, sources, workers, destinations, and data fields.
- [ ] Tested for IDOR, tenant isolation, quotas, file formats, and cleanup.
- [ ] Incident response procedure defined for unauthorized data exports.

## 21. Practical example: exporting customer reports as CSV

Suppose a SaaS application lets tenant administrators export a customer list for reconciliation. The file includes customer ID, display name, status, creation date, and a partial reference code.

### 21.1. Defining Scope

1. Actor must be authenticated and hold `customer.export` permission inside the tenant.
2. Tenant is derived from verified membership.
3. Only records belonging to that tenant and meeting visibility conditions are queried.
4. Field allowlist includes only reconciliation fields.
5. Full emails, national IDs, tokens, password hashes, and unnecessary free-text are excluded.
6. Date ranges and record counts are bounded.

### 21.2. Processing the Job

1. API creates a job record capturing actor, tenant, purpose, and filter version.
2. Queue carries only the job ID.
3. Worker runs under a dedicated identity reading only a restricted data view.
4. Worker writes to a private staging object with a random key.
5. CSV serializer enforces strict quoting and formula-safe text formatting.
6. Validator checks column count, record count, encoding, size, and classification.
7. Artifact is encrypted and its hash recorded against the job.

### 21.3. Download

1. User calls the download endpoint with a valid session.
2. Server confirms the job belongs to the tenant, current permissions hold, status is `Ready`, and file is unexpired.
3. Server issues a short-lived signed URL for that exact object or streams via a gateway.
4. Download event is logged without storing the bearer URL.
5. File expires automatically and object lifecycle deletes the artifact and temporary copies.

### 21.4. Testing

- Tenant A users cannot export Tenant B records.
- Swapping job IDs cannot download another user's file.
- Revoking `customer.export` before download blocks file release per policy.
- Values starting with `=` export as safe text without creating formulas.
- Expired URLs fail to download.
- Workers cannot read out-of-scope tables or buckets.
- Audits record actor, tenant, job, record count, digest, and download result.

This example shows secure export is more than generating valid file syntax. Authorization and tenant scope must hold from source query through artifact retrieval.

## 22. Self-check

1. Why does data viewing permission not imply bulk export permission?
2. Why must permissions be verified at both job creation and file download?
3. What do row-level and column-level authorization protect?
4. Why must signed URLs be treated as credentials?
5. When does CSV formula injection occur, and how is it mitigated?
6. Why should export workers avoid database admin credentials?
7. Does deleting an object guarantee all export copies vanish?
8. Which events must be logged to trace an export end to end?
9. How can cross-tenant exports be detected and prevented?

Data export is an egress path bypassing routine online data-store controls. Secure design requires verifying actor, tenant, rows, and fields; minimizing data by purpose; constraining queries and workers; protecting staging storage and download links; safely formatting outputs; and enforcing auditing, expiration, and copy deletion. When inventories connect endpoints, data sources, workers, recipients, and destinations, organizations gain full visibility over data movement and catch out-of-scope exports before they become data breaches.
