# Export authorization: inventorying and protecting data export permissions

**Export authorization** is the process of determining whether a principal is permitted to extract a specific dataset, in a defined format and scope, at a specific time and destination. Data exports can occur through APIs, administrative consoles, scheduled reports, bulk downloads, data warehouses, object storage, email, SFTP, or background processing jobs.

In attack surface management, the **export authorization surface** spans export-creation endpoints, data selection queries, policy engines, requester and worker identities, tenant/object/field filters, job queues, temporary files, storage buckets, signed URLs, destination connectors, webhooks, audits, and deletion mechanisms. Exports typically aggregate many records into a downloadable or shareable artifact; a single authorization flaw can expose data in bulk even when individual record-viewing screens are properly protected.

Never treat exports as routine read operations. Exports create data copies living outside the source system, bypass per-screen access controls, may execute asynchronously after the requester's permissions change, or may be downloaded by another principal. Every export must be authorized by subject, action, object, context, purpose, destination, and execution time; file generation, file storage, and file download are all policy enforcement points.

## 1. Export is a high-risk data access action

Exports pull a dataset out of normal operational flows. The dataset can contain one record, many objects, an entire tenant, a date range, an aggregated report, or data joined from multiple sources. Impact depends on both volume and sensitivity: a small file may hold identifiers, financial details, or credentials; a large file can leak millions of records.

Common scenarios:

- Users downloading CSV/XLSX/PDF files from reporting pages.
- Admins exporting member lists, audit events, or tenant configurations.
- APIs generating JSON/CSV files for integration systems.
- Background workers generating scheduled reports and sending download links.
- Data pipelines pushing selected data to warehouses or partners.
- Support operators downloading data to investigate tickets.
- Users requesting personal data or record copies via approved workflows.
- Internal services exporting snapshots for migration or reconciliation.

Exports introduce the following risks:

- **Broken Object Level Authorization (BOLA):** callers alter IDs or filters to retrieve unauthorized objects.
- **Tenant escape:** queries omit tenant predicates or workers execute under overly broad service identities.
- **Excessive data exposure:** files include fields users cannot view in normal UIs/APIs.
- **Bulk exfiltration:** endpoints permit exporting too many records or repeating jobs to bypass quotas.
- **Privilege confusion:** background jobs use service privileges instead of the requester's verified permissions.
- **Delivery leakage:** signed URLs, email attachments, or destinations are accessible to unauthorized parties.
- **Stale authorization:** permissions are revoked after job creation yet the file remains downloadable.
- **Secondary copy risk:** temporary files, caches, backups, or third-party copies persist too long.

### 1.1. Distinguishing steps in the export lifecycle

| Step | Action | Authorization question |
|---|---|---|
| Request | Create export request | Who is allowed to request this export type? |
| Selection | Select records, fields, filters, and date range | Which data may the caller select? |
| Execution | Query and build artifact | Which permissions govern reading each object/field? |
| Storage | Store file or snapshot | Who may read/write the file and which tenant owns it? |
| Delivery | Generate links, send email, or push to destination | Who is a valid recipient and which destinations are allowed? |
| Download/access | Download or access artifact | Are permissions still valid at download time? |
| Expiry/deletion | Expire, revoke, or delete file | Are copies and links invalidated? |

An "export allowed" decision at the request step does not grant perpetual permission across all remaining steps. Clearly define when permissions are checked, whether re-checks occur, and which data those permissions cover.

## 2. Authorization model: subject, action, object, and context

An export decision must evaluate at least four components:

- **Subject:** user, service principal, workload, or operator performing the action.
- **Action:** export type, such as `customer.export`, `audit.download`, `report.generate`, or `tenant.backup`.
- **Object:** records, collections, reports, tenants, datasets, fields, or artifacts accessed.
- **Context:** tenant, purpose, time, environment, device, consent state, classification, destination, approval, and business conditions.

For example, an employee with role `report_viewer` may view summary reports without necessarily being allowed to export granular data. A tenant admin may export data within their own tenant without selecting other tenants. A support engineer may view redacted ticket metadata without downloading entire customer profiles. Decisions must rest on explicit policies rather than broad role checks alone.

### 2.1. RBAC, ABAC, and relationship-based authorization

| Model | Usage in exports | Limitations to watch |
|---|---|---|
| RBAC | Roles permit actions like `report.export` | Roles are often overly broad without object/tenant/field scoping |
| ABAC | Policies evaluate attributes of user, object, purpose, classification, time, and destination | Attributes must come from trusted sources with clear semantics |
| ReBAC | Permissions depend on owner, team, project, or organization relationships | Relationships must be checked at access time |
| Policy combination | Combines role, attribute, relationship, and explicit deny | Requires precedence rules and defined behavior when the policy engine fails |

In multi-tenant systems, RBAC is typically only the first layer. Add tenant binding and object-level authorization. For sensitive data, ABAC can enforce purpose, classification, consent, geography, or retention conditions. Never use a generic `admin` role as a shortcut for all export types when that breadth is unnecessary.

### 2.2. Deny by default and explicit deny

If policy has no rule for the action, object, or destination, deny by default. Explicit denies should override allows when data is under legal hold, exports are locked during an incident, tenants carry restrictions, or destinations fall outside allowlists. Policy engine unresponsiveness, missing context, or unverifiable attributes must also have defined handling; for sensitive data, never silently default to allow.

## 3. Inventorying the export authorization surface

The inventory must link endpoints, export types, data sources, policies, workers, artifact stores, and recipients. One UI can invoke multiple backends; one worker can process exports for multiple tenants.

| Group | Fields to record | Questions to answer |
|---|---|---|
| Export operation | ID, name, API/route, format, owner | Which export operations exist? |
| Subject | User, service, admin, support, automation | Who can initiate them? |
| Action | Export type, scope, purpose | What exact action is authorized? |
| Object/data | Dataset, table, record, field, report | What data can be extracted? |
| Tenant | Tenant ID, organization, project, region | How are data boundaries defined? |
| Policy | RBAC/ABAC/ReBAC rules, deny, approval | What are the allow/deny conditions? |
| Context | Purpose, consent, classification, time | Where do attributes originate? |
| Query | Filter, sort, join, pagination, snapshot | Which inputs can broaden scope? |
| Worker | Queue, service identity, code version | Under whose privileges do jobs run? |
| Artifact | File ID, format, digest, encryption, label | How is the file protected? |
| Storage | Bucket, path, region, retention | Where does the file live and who accesses it? |
| Delivery | Signed URL, email, SFTP, webhook, connector | Who receives and downloads it? |
| Quota | Row count, size, frequency, concurrency | Are abuse limits enforced? |
| Audit | Requester, approver, dataset, outcome | Are exports traceable? |
| Lifecycle | Expiry, revocation, deletion, legal hold | When are files and links cleaned up? |

### 3.1. Discovery sources

Combine API route inventories, OpenAPI specs, frontend actions, report catalogs, data warehouse jobs, queue/worker configurations, object storage policies, signed URL services, email/SFTP connectors, IAM, policy engines, audit logs, and data catalogs. Look for manual exports, scheduled exports, admin exports, self-service data downloads, and internal endpoints.

Do not search solely for routes containing the word `export`. Endpoints named report, backup, download, bulk search, archive, or "generate document" can produce artifacts holding extensive data. Verify the actual data inside files rather than relying solely on feature names.

## 4. Tenant, organization, and object boundaries

Tenant isolation is foundational to export authorization in SaaS and multi-tenant systems. Tenant IDs must come from verified principals or server-side relationships—never trusted merely because the client sent them in query parameters, request bodies, headers, or file names.

Principles:

- Bind the principal to tenants from verified sessions/tokens and memberships.
- Check tenants on every object, collection, report, and artifact.
- Enforce tenant predicates in queries or trusted data access layers.
- Never allow client filters to override tenant boundaries.
- For multi-table joins, ensure every data source enforces the same tenant scope.
- Verify object IDs belong to the tenant before inserting into export jobs.
- Artifacts and storage paths must carry tenant metadata; never infer permission from hard-to-guess paths.
- Workers must receive signed/verified tenant context or reference protected server-side request records.

### 4.1. BOLA and IDOR in exports

If endpoints accept `record_id`, `report_id`, `job_id`, or `file_id`, the server must verify permissions on the corresponding object. Hard-to-guess UUIDs are not authorization. A caller knowing an ID or able to view object metadata does not prove they may export its contents. Check job creation, status checking, result retrieval, and file downloading.

### 4.2. Cross-tenant exports and centralized administration

Certain support, compliance, or platform administrator roles have legitimate reasons to handle multiple tenants. This is a special privilege requiring dedicated scope, purpose, approval, logging, and potentially dual control. Never grant default tenant-wide access to all support/admin users. Use time-bound access elevation and log accessed tenants/objects.

### 4.3. Tenants in background jobs

Queue messages are not trustworthy merely because they are sent internally. Workers must verify request ID, requester, tenant, policy version, and export scope from server-side records or signed contexts. Never let producers send arbitrary `tenant_id` values that workers use straight in data queries.

## 5. Authorization by record, field, and derived data

Permission to view a record does not equate to permission to export every field of that record. Someone may view an order's name and status yet be barred from downloading national IDs, payment details, or internal notes. Exports commonly bypass UI display restrictions if serializers or queries are built separately.

Layered controls:

- **Dataset-level:** is the subject permitted to export this dataset type?
- **Record-level:** which records belong to the subject's scope?
- **Field-level:** which fields are allowed into the artifact?
- **Row-level:** do queries apply proper tenant/ownership filters?
- **Derived data:** do joined, aggregated, or calculated fields leak source information?
- **Metadata:** do file names, record counts, filters, and timestamps disclose data?

### 5.1. Field allowlists

Prefer defining field allowlists per export type and role. Never serialize full entities and strip a few sensitive fields via denylists; newly added model fields can accidentally appear in files. If dynamic field selection is needed, the server must validate each field against policy and classification.

### 5.2. Masking, redaction, and pseudonymization

Masking reveals partial values; redaction removes fields; pseudonymization replaces identifiers with values linkable only via a separate table. Distinguish these methods and determine whether the resulting data remains sensitive or re-identifiable. Never label partially masked data as anonymous if identities can still be inferred.

### 5.3. Aggregate exports

Summary reports can still disclose information when cohorts are too small or multiple queries can be compared to isolate an individual. Minimum group sizes, suppression, noise, or query limits under privacy policies may be necessary. Authorization must account for creating multiple exports that could be combined to infer data.

## 6. Purpose, classification, and data conditions

Export authorization should consider usage purpose and data classification levels. Someone authorized to export operational reports is not inherently permitted to export personal data for marketing or send it to an external vendor.

Context attributes may include:

- Data classification: public, internal, confidential, restricted, or equivalent internal labels.
- Purpose: operations, support, audit, legal request, analytics, or user data portability.
- Consent/permission state when required as a processing basis.
- Region/residency and cross-border data transfer rules.
- Retention, legal hold, deletion status, and data minimization rules.
- Recipient/destination classification and vendor approval.
- Time windows, business hours, or emergency state.

Attributes must come from authoritative sources. Never accept `purpose=legal` or `classification=public` from clients as proof. Purposes should be chosen from an approved catalog, linked to tickets/approvals where appropriate, and recorded in audits.

## 7. Authorization by export type

Avoid applying one generic policy across all exports. Each type differs in data scope, recipients, purpose, and blast radius.

| Export type | Examples | Conditions typically evaluated |
|---|---|---|
| User self-service | Downloading copies of the user's own data | Identity verification, ownership, data subject scope |
| Operational report | Team/project reports | Role, project membership, record/field scope |
| Tenant-wide export | Complete tenant data | Tenant admin, purpose, approval, quota, and audit |
| Audit/compliance export | Audit trails, access history | Compliance role, immutable evidence, and restricted delivery |
| Support export | Data for ticket investigation | Ticket assignment, minimal fields, time-bound elevation |
| Scheduled export | Periodic reports sent to recipients | Service identity, owner, schedule, recipient revalidation |
| Cross-tenant export | Multi-tenant aggregation | Explicit platform policy, dual approval, and strict logging |
| Data warehouse feed | Syncing to analytics | Service identity, dataset contract, destination approval |
| Backup/archive | Recovery snapshots | Backup role, encryption, key control, and retention |

Export types require policy IDs/versions, owners, and approvers. Never allow callers to pick a broader export type merely by altering `format`, `report_type`, or `scope` parameters.

## 8. Export APIs and request validation

Export creation APIs typically accept dataset/report IDs, filters, fields, date ranges, formats, destinations, and delivery options. Every field capable of expanding data or altering recipients requires validation and authorization.

Controls:

- Authenticate callers and verify action permissions before creating jobs.
- Validate filters against schemas; reject unsupported fields, operators, or joins.
- Constrain date ranges, row limits, sorting, and pagination.
- Reject raw SQL, expressions, or paths sent by clients.
- Check object-level permissions for reports/datasets and record IDs.
- Allow only formats and destinations on an allowlist.
- Never allow `include_sensitive=true` or `all_tenants=true` to self-grant permissions.
- Use idempotency keys to avoid unintended duplicate jobs.
- Return minimal responses; avoid disclosing sensitive record counts prior to authorization.
- Rate limit by principal, tenant, export type, and resource cost.

### 8.1. Filter injection and query manipulation

Filters can be used to construct dynamic queries. Use query builders/parameter binding, field/operator allowlists, and expression depth limits. Never concatenate filters into SQL or NoSQL queries via string concatenation. Authorization predicates must be applied independently of caller-supplied filters; callers must not be able to remove or replace tenant/ownership predicates.

### 8.2. Mass assignment and field selection

Never bind request bodies directly into export policy objects. Fields such as `tenant_id`, `approved`, `classification`, `include_deleted`, `recipient_verified`, or `bypass_limit` must be determined by the server or checked by policy. Field selection must be validated against role and export type.

## 9. Authorization in asynchronous exports

Large exports typically run via queues and background workers. This is a critical risk point because requester and worker are distinct principals, and data/permissions can change while waiting.

A safe flow requires:

1. API authenticates requester and authorizes export request.
2. Server creates an immutable or versioned export request record containing requester, tenant, purpose, scope, policy version, and expiry.
3. Queue carries only request ID and minimal metadata; worker retrieves details from verified server-side sources.
4. Worker verifies the request remains valid and principal/tenant context has not changed.
5. Worker queries data through a data access layer enforcing row/field policies.
6. Artifact is built in isolated temporary space, encrypted, and tagged with owner/tenant/expiry.
7. Before publishing the file, the system verifies job state, approvals, and required revocation conditions.
8. Delivery endpoint re-checks the downloader's permissions.
9. Jobs, artifacts, and logs are purged per retention/expiry policies.

### 9.1. Never substitute service identity for requester permissions

Workers typically hold broad read permissions to perform jobs. If a worker checks only "can the service account read the database" without enforcing the requester's permissions, it becomes a confused deputy. Bind requests to the originating principal and verified policy context; workers use service identities solely for technical execution while data scope stays bounded by the requester/approval.

### 9.2. Snapshot authorization vs. re-checking

Recording the request-time authorization decision may be needed for auditing, yet not all permissions should remain frozen until download time. Clearly define:

- Which permissions are snapshotted when the request is approved.
- Which permissions must be re-checked when the worker starts.
- Which permissions must be re-checked before publishing the artifact.
- Which permissions must be checked on every download.
- Which events cancel jobs: membership revoked, account disabled, consent withdrawn, legal hold, or blocked destination.

For sensitive data, re-check critical states before generating/publishing and verify recipients at download time. If legal or business rules permit completing an export after a requester leaves the organization, enforce explicit policies and approvals instead of retaining implicit permissions.

### 9.3. Job state machine

Jobs should enforce explicit states such as `requested`, `authorized`, `queued`, `running`, `completed`, `rejected`, `cancelled`, `expired`, and `failed`. State transitions must be controlled, idempotent, and audited. Never let clients flip a job from `cancelled` or `expired` to `completed` via status-update APIs.

## 10. Artifact storage and file access permissions

An export file is a data copy needing protection equivalent to—and sometimes stricter than—source data because it concentrates many records into one object.

Storage controls:

- Use private buckets/containers; block public access by default.
- Separate prefixes/buckets or access policies by tenant and classification.
- Encrypt at rest with appropriate keys; consider keys partitioned by tenant/data domain.
- Restrict worker writer permissions and delivery service reader permissions.
- Never use hard-to-guess object paths as an authorization mechanism.
- Tag metadata with owner, tenant, export request ID, classification, expiry, and digest.
- Never store export files inside web roots or public static directories.
- Restrict backups/replication to out-of-policy regions or accounts.
- Audit create, read, copy, share, delete, and permission changes.
- Purge temporary files and incomplete multipart uploads.

### 10.1. File names and metadata

File names, object keys, report titles, and metadata can embed tenant names, emails, account IDs, or query filters. Use random identifiers free of sensitive data; avoid placing personal information in URLs or logs. Sanitize file names to prevent path manipulation and header injection during downloads.

### 10.2. File encryption and key access

Storage encryption is insufficient if any worker or operator can obtain keys. Restrict decrypt permissions by service/tenant/purpose; manage key lifecycles, rotation, and auditing. When sharing files with specific recipients, consider recipient-scoped encryption or authenticated delivery mechanisms.

## 11. Download endpoints and signed URLs

Signed URLs typically grant temporary access to an object. They act as bearer capabilities: anyone holding a valid URL can use it within its signed duration and scope. Thus, signed URLs do not verify the downloader's identity on their own.

Principles:

- Generate URLs only after authorizing the requester and identifying the specific artifact.
- URLs must target the exact object/version, method, and permitted operation.
- Short TTLs proportional to data sensitivity and volume.
- Never grant URLs permission to list buckets, write objects, or access broad prefixes.
- Keep URLs out of analytics, referrers, public logs, support tickets, or unprotected chats.
- Use proper response headers: `Content-Disposition: attachment`, `Cache-Control: no-store`, and accurate MIME types.
- Re-check permissions at the download endpoint if immediate revocation or identity binding is required.
- Maintain revocation capability via object deletion/replacement, policy changes, or identity-checking download proxies.
- Never log full signed URLs because queries may hold signatures/tokens.

If the downloader must be verified as the exact user, avoid issuing broad bearer URLs directly. Use authenticated download proxies or tokens bound to subject/session with server-side authorization checks. When using signed URLs, recognize they are transferable capabilities and control TTLs and recipient channels accordingly.

### 11.1. URL leakage and caching

URLs can leak via browser history, proxy logs, `Referer` headers, screenshots, email forwarding, or telemetry. Avoid long-lived URLs; restrict `Referer` and caching; never embed signed URLs in pages loading third-party resources. For highly sensitive data, prefer streaming through an authenticated endpoint over issuing bearer URLs.

### 11.2. Range requests and resuming

HTTP range requests enable partial downloads. Verify ranges apply only to the authorized object without exceeding size or reaching other objects. If a link expires mid-transfer, define resumption and re-authorization rules; never issue a broader-scoped URL to resume.

## 12. Recipient and destination authorization

Exports to email, SFTP, webhooks, external object storage, or data warehouses require separate recipient/destination checks. Being allowed to generate a file does not grant permission to send it anywhere.

Controls:

- Recipients are verified and listed in allowlists or trusted directories.
- Destinations are registered, have owners, and undergo security/privacy review when needed.
- Connector OAuth/client credentials hold minimal scopes.
- Domains, hostnames, buckets, paths, accounts, and regions are verified.
- Prevent clients from swapping destinations via arbitrary URLs.
- Enforce egress, DNS/redirect, and SSRF controls on connector fetch/push paths.
- Confirm recipients for high-classification or anomalous exports.
- Encrypt in transit and use appropriate authenticated channels.
- Record delivery outcomes, recipient identities, and credential references.
- Revalidate destinations when schedules run, tokens rotate, or owners change.

### 12.1. Email delivery

Emails are easily forwarded or misaddressed. For sensitive data, avoid direct attachments where possible; send links to an authenticated portal with TTLs and auditing. Verify recipients against directories or verified addresses rather than raw user-entered strings. Consider domain allowlists, DLP, encryption, and recipient confirmation workflows.

### 12.2. SFTP, webhooks, and external storage

SFTP destinations require host key verification, dedicated accounts, restricted directories, and credential rotation. Webhooks require TLS, endpoint verification, payload signing or equivalent, safe retries, and replay protection. External buckets require account/tenant binding, private ACLs, encryption, and region policy checks. Never disable host key or certificate verification to "fix" connection errors.

### 12.3. Scheduled exports

Schedules store recipients and destinations over long periods. Whenever a job runs, verify the owner remains active, destination remains approved, tokens remain valid, and policies/memberships remain effective. Never assume an initial approval authorizes indefinite delivery after personnel, tenant, or vendor changes.

## 13. Data minimization, masking, and export formats

Exports should include only data needed for the approved purpose. Reducing fields, records, time ranges, and precision limits impact if a file is exposed.

Principles:

- Select field allowlists by export type and recipient.
- Apply redaction/masking prior to serialization.
- Restrict date ranges, row counts, group sizes, and granularity.
- Exclude internal notes, secrets, tokens, or hidden fields by default.
- Use aggregation or pseudonymization when identifying data is unneeded.
- Classify and label files so recipients handle them properly.
- Separate raw data exports from summary reports.
- Inspect derived and joined data to prevent sensitive inference.

### 13.1. CSV/Excel formula injection

User-controlled values starting with characters such as `=`, `+`, `-`, or `@` can be interpreted as formulas by spreadsheets when opening CSV/XLSX files. Depending on software and serialization, this can trigger unintended data access or behavior. Encode/escape appropriately for the format and consumer rather than inserting quotes arbitrarily; test leading characters, whitespace, and control characters. Avoid corrupting business data without clearly documented rules.

### 13.2. HTML, PDF, and other formats

When exporting HTML/PDF from user-supplied content, encode content, sanitize markup, and control resource loading. Prevent renderers from fetching arbitrary URLs or reading local files; restrict fonts/images/resources and network egress. Inspect PDF metadata, embedded attachments, and hyperlinks as well.

### 13.3. Archives and file sizes

ZIP/tar exports must limit file count, uncompressed size, compression ratio, paths, and symlinks. Never allow archives to contain absolute paths or `../`; use safe entry names. Cap memory, CPU, and execution time to prevent archive bombs or resource-exhausting exports.

## 14. Volume limits, frequency limits, and anti-abuse

Proper authorization does not eliminate the need for abuse controls. A valid user can repeatedly export, select wide date ranges, or launch many concurrent jobs to overload systems or harvest datasets piece by piece.

Measures:

- Limit record counts, file sizes, date ranges, and concurrency.
- Rate limit by user, tenant, export type, and destination.
- Apply daily or monthly quotas/budgets for large exports.
- Alert on abnormal volume compared to principal/tenant baselines.
- Detect overlapping queries capable of reconstructing large datasets.
- Use queue priorities and backpressure; prevent one tenant from monopolizing workers.
- Require approval or step-up authentication for exports exceeding thresholds.
- Support cancellation and timeouts; clean up resources on aborted jobs.
- Enforce idempotency so retries do not create unintended duplicate copies.
- Monitor download counts and downloads from anomalous locations/devices per policy.

Never substitute quotas for authorization. A caller with remaining quota must still pass record, field, tenant, and destination checks for each export.

## 15. Approval, step-up, and separation of duties

Some exports require approval due to broad scope, sensitive data, special purpose, or external destinations. Approvals must bind to the specific request and cannot be reused for another export with wider scope.

Approval records should contain:

- Verified requester and principal.
- Export type, dataset, tenant, field/record scope, and date range.
- Purpose, legal/business reference, and classification.
- Destination, recipient, and region.
- Data volume/estimate and quota impact.
- Approver, timestamp, decision, and conditions.
- Policy version, request digest, and expiry.

For sensitive exports, separate requester from approver. Step-up authentication may be required before generating or downloading files. If the request, recipient, filters, or destination change after approval, re-evaluate policy and require re-approval when scope changes meaningfully.

### 15.1. Break-glass exports

During incidents or urgent situations, rapid exports may be necessary. Break-glass requires dedicated principals, mandatory reason, narrow scope, TTL, immediate alerting, independent auditing, and post-incident review. Never use break-glass privileges as routine support roles. For restricted data, consider dual control even during emergencies.

## 16. Revocation, cancellation, and permission changes

Permissions can change after an export request is created: users get locked, memberships are revoked, consent is withdrawn, tenant state changes, legal holds emerge, or destinations get blocked. Define which events cancel jobs, block publishing, revoke links, or delete artifacts.

Questions to answer:

- If the requester is disabled while a job runs, does the worker continue?
- If an approver revokes approval, is an already-generated artifact retained?
- If a user loses membership, can already-issued signed URLs still be downloaded?
- If a destination is blocked, do upcoming scheduled exports halt?
- If consent is withdrawn, how are pending exports or generated files handled?
- If an export was already sent to a third party, is there a notification/deletion/containment workflow?

Immediate revocation is difficult with already-issued bearer signed URLs. Mitigate via download proxies, updated object policies, object deletion, or very short TTLs. Once a recipient has downloaded a file, the system cannot guarantee copy revocation; govern through contracts, encryption, watermarking, auditing, and incident procedures.

## 17. Auditing, evidence, and monitoring

Exports require granular auditing because they generate data copies. Logs must answer who requested, which data was extracted, which policy permitted it, who approved, where the file was stored, who downloaded it, and when it was deleted.

Information to record:

- Export request ID, actor/principal, role, and authentication context.
- Tenant, dataset, object scope, field set, and date range.
- Export type, purpose, classification, and policy version.
- Normalized filter/query or digest; avoid storing unnecessary sensitive contents.
- Allow/deny decision, reason code, and evaluated policy attributes.
- Approver, approval reference, step-up outcome, and expiry.
- Worker identity, job ID, start/end timestamps, and execution result.
- Artifact ID, digest, size, policy-compliant record count, and encryption/key reference.
- Storage location, recipient, destination, and delivery outcome.
- Download actor, timestamp, source context, and link issuance/revocation.
- Expiry, deletion, cancellation, legal hold, and cleanup outcomes.

Never log file contents, secrets, full signed URLs, access tokens, or unnecessary personal data. Use request IDs, digests, and minimal metadata for traceability. Audit logs must be protected from requesters, workers, and admins capable of altering exports; store centrally with appropriate retention/access controls.

Helpful alerts:

- Sudden export volume spikes or baseline breaches.
- Users/tenants attempting to access out-of-scope objects or fields.
- Cross-tenant exports or restricted exports lacking approval.
- New destinations, off-allowlist domains, or altered recipients.
- Multiple similar jobs created to circumvent quotas.
- Workers processing requests missing requester/tenant/policy references.
- Unusually long signed URL TTLs or repeated link issuances.
- Files downloaded after membership/approval revocation.
- Scheduled exports continuing after owner or destination deactivation.
- Expired artifacts not yet deleted; temporary files exceeding retention.
- Audit gaps across request, worker, storage, and download events.

## 18. Scoped testing of export authorization

Testing must define in-scope application, endpoints, export types, principals, tenants, datasets, artifact stores, destinations, and environments. Use test tenants and synthetic data; never export production data or send files to real recipients without approval.

Appropriate verification steps:

1. Test unauthenticated requests and roles lacking export permissions.
2. Swap object IDs, report IDs, job IDs, and file IDs to check BOLA/IDOR within test tenants.
3. Test other tenant IDs in queries/bodies/headers and verify the server ignores or rejects forged contexts.
4. Check row-level, field-level, and object-level policies on output files.
5. Test disallowed fields, hidden fields, internal notes, and secret-like values.
6. Verify filters/operators/joins cannot strip tenant predicates or widen datasets beyond policy.
7. Test disabling the requester or revoking membership while jobs are queued/running.
8. Verify workers do not use service identities to exceed requester permissions.
9. Verify re-authorization before publishing and downloading per policy.
10. Test expired signed URLs, object version mismatches, alternate methods, and replays.
11. Test off-allowlist destinations/recipients and modifying recipients post-approval.
12. Test quotas, concurrency, row limits, file sizes, and retries/idempotency.
13. Test CSV formula injection, archive path traversal, archive sizes, and HTML/PDF resource loading.
14. Verify encryption, storage ACLs, tenant prefix isolation, and cleanup.
15. Trace audit logs from request through worker, artifact, delivery, download, and deletion.

Never attempt extracting real other-tenant data or distributing signed URLs externally. Use test objects, canary records, sandbox recipients, and test storage buckets. Any large export tests must have resource caps and confirmed cleanup.

## 19. Common attack paths

| Starting point | Weak condition | Possible impact path |
|---|---|---|
| User swaps `tenant_id` or object ID | Backend trusts client input | Exporting another tenant's/object's records |
| UI hides fields while API lacks checks | Serializer returns full entity | File contains unauthorized sensitive fields |
| Background worker uses broad service account | Drops requester context | Confused deputy exports out-of-scope data |
| Authorization checked only at request time | Permissions revoked before publish/download | File still created or downloaded post-revocation |
| Long signed URL TTL | URL is a bearer capability | Recipient forwards link and data leaks |
| Client-entered destination | No recipient allowlist/verification | File sent to attacker-controlled endpoint |
| Dynamic query filters | Lacks parameterization/allowlist | Injection or dropped tenant predicate |
| Exports lack quotas | Repeated jobs or broad scopes | Bulk exfiltration and resource exhaustion |
| Scheduled jobs fail to revalidate | Owner/destination changed | Data keeps transmitting to wrong target |
| Temporary files unpurged | Weak retention/storage ACLs | Uncontrolled data copies persist |
| Unsanitized CSV/PDF/ZIP | Unsafe contents or archives | Formula injection, SSRF, or path traversal |
| Audits omit download/delivery events | Unknown who received the file | Incomplete investigation and containment |

## 20. Prioritizing findings and remediation directions

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Checks only role, skips object/tenant | BOLA and cross-tenant export | Enforce object-level and tenant policies on backend |
| Export serializes full entity | Unauthorized field disclosure | Per-export-type/role field allowlists |
| Worker uses only service identity | Confused deputy | Preserve requester context and re-check policy in worker |
| No re-check before download | File accessible after revocation | Authenticated downloads or short-TTL/revocable links |
| Long-lived or broad-scoped signed URLs | Link forwarding | Bound object/method/TTL and avoid logging URLs |
| Arbitrary recipients | Data exfiltration via email/SFTP/webhook | Destination registry, allowlists, and approvals |
| Missing row/size/rate limits | Bulk extraction and DoS | Quotas, backpressure, alerts, and step-up |
| Scheduled exports fail to revalidate | Data sent after permission changes | Re-check owner, policy, and destination each run |
| Files stored in public buckets/web roots | Unauthenticated access | Private storage, least-privilege ACLs, and encryption |
| Missing expiry/cleanup | Long-lived data copies | Enforced TTLs, lifecycle rules, and deletion audits |
| Unvalidated filters/queries | Injection or scope bypass | Query builders, allowlists, and independent policy predicates |
| Approval not bound to request digest | Altering scope/recipient post-approval | Immutable request snapshots and re-approval |
| Missing download/delivery audits | Untraceable recipients | Correlate request, artifact, delivery, and access logs |

Assign high priority to cross-tenant access, restricted data, overprivileged workers, external destinations, long-lived signed URLs, and bulk exports. Even small exports carry high impact if they contain credentials, financial data, or sensitive identifiers.

## 21. Sample export policy

The YAML example below describes a policy permitting a project analyst to export summary reports for assigned projects. Fields illustrate structure only; production policy engines have their own schemas.

```yaml
export_policy:
  id: project-summary-export
  action: report.export.summary
  owner: analytics-platform
  classification: internal
  subjects:
    allowed_roles:
      - project-analyst
    require_active_account: true
    require_project_membership: true
  resources:
    dataset: project-summary
    scope: subject-projects-only
    tenant_binding: verified-server-side
    row_filter: project-membership-policy
  fields:
    allowlist:
      - project_id
      - reporting_period
      - aggregate_count
      - aggregate_status
    deny_sensitive_by_default: true
  context:
    purpose: approved-analytics
    destination: authenticated-download-portal
    region_policy: organization-approved
  limits:
    max_rows: 50000
    max_file_bytes: 25000000
    max_jobs_per_hour: 5
  approval:
    required_for_cross_project: true
    required_for_restricted_data: true
  artifact:
    storage: private-export-bucket
    encryption: required
    ttl_minutes: 30
    download_reauthorization: required
  audit:
    request_and_decision: required
    artifact_and_download: required
```

Metadata alone does not enforce permissions. The backend must verify project membership and apply row/field policies during querying and serialization; storage policies must be private; download endpoints must verify identity. Never let a client send `scope: subject-projects-only` and have the server trust that value without policy verification.

## 22. Example pre-export authorization check

The pseudocode below illustrates an API verifying requester, tenant, purpose, and field scope before creating a job. Exact functions depend on your framework and policy engine:

```python
def request_export(request, principal, policy_engine, export_store):
    if principal is None or not principal.is_active:
        raise PermissionError("authentication_required")

    tenant = resolve_verified_tenant(principal, request.resource_ref)
    export_type = load_export_type(request.export_type_id)
    if export_type is None:
        raise ValueError("unknown_export_type")

    fields = validate_requested_fields(
        request.fields,
        allowed_fields=export_type.field_allowlist,
    )
    filters = validate_filters(request.filters, export_type.filter_schema)
    destination = resolve_registered_destination(request.destination_id)

    decision = policy_engine.authorize(
        subject=principal,
        action="export",
        object=export_type,
        context={
            "tenant": tenant,
            "purpose": request.approved_purpose,
            "fields": fields,
            "destination": destination,
            "classification": export_type.classification,
        },
    )
    if not decision.allow:
        audit_export_denial(principal, export_type, decision.reason)
        raise PermissionError("export_not_allowed")

    snapshot = create_immutable_export_request(
        requester_id=principal.id,
        tenant_id=tenant.id,
        export_type_id=export_type.id,
        fields=fields,
        filters=filters,
        destination_id=destination.id,
        policy_version=decision.policy_version,
    )
    return export_store.enqueue(snapshot.id)
```

This is an illustrative structure. In real implementations, `approved_purpose` must come from an approved catalog and verified approval; `tenant` must resolve server-side; filters and fields must be re-verified inside the worker; snapshots require integrity/version control; and downloads require a separate authorization decision. Never treat this pseudocode as a substitute for testing policies and data access layers.

## 23. Export lifecycle and management

Export artifacts are data copies, so the lifecycle must span requests, jobs, files, recipients, and external copies.

A reference lifecycle:

1. **Register:** define export type, owner, dataset, fields, and purpose.
2. **Classify:** assess classification, tenant scope, volume, and destination.
3. **Design policy:** define subject/action/object/context, row/field filters, and deny rules.
4. **Configure delivery:** register recipients, storage, encryption, TTL, and download method.
5. **Request:** authenticate principal, validate request, and create immutable request record.
6. **Approve:** require approval/step-up based on classification, scope, and volume.
7. **Execute:** worker re-checks policy, queries with tenant/object scope, and generates artifact safely.
8. **Deliver:** verify recipient, issue time-bound download access, and record audits.
9. **Monitor:** track jobs, downloads, destinations, volume, and anomalies.
10. **Revoke/delete:** cancel jobs, revoke links, delete artifacts, and purge temp files upon expiry or request.
11. **Review:** periodically inspect export types, permissions, schedules, destinations, and retention.

Changes that must trigger reviews include adding fields, datasets, export types, recipients, destinations, regions, worker identities, policy engines, file formats, signed URL mechanisms, and scheduled jobs. If a vendor or destination changes owners, credentials, or subprocessors, re-assess before the next export.

## 24. Export authorization inventory checklist

- [ ] All export endpoints, reports, bulk downloads, scheduled jobs, and data feeds are inventoried.
- [ ] Every export type has an owner, purpose, classification, and dedicated policy.
- [ ] Decisions evaluate verified subject, action, object, and context.
- [ ] Authorization is enforced server-side; UI visibility is never treated as protection.
- [ ] Tenant context originates from server-side identity/membership, never trusting client inputs.
- [ ] Object-level/BOLA checks exist for record, report, job, and artifact IDs.
- [ ] Row-level and field-level policies apply during querying and serialization.
- [ ] Field allowlists govern exports; hidden/internal/secret fields are excluded by default.
- [ ] Purpose, classification, consent, region, and legal holds are evaluated where required.
- [ ] Filters, sorting, joins, date ranges, and formats are validated; no raw client queries.
- [ ] Background workers retain requester/tenant context and never use service identity to exceed privileges.
- [ ] Policies are re-checked at request, execution, publish, and download times per threat model.
- [ ] Approvals bind to request scope, fields, recipients, destinations, and policy version.
- [ ] Quotas limit row counts, file sizes, concurrency, frequency, and resource cost.
- [ ] Artifacts reside in private storage, encrypted and tagged with owner/tenant/expiry.
- [ ] Signed URLs carry narrow scopes, short TTLs, and avoid unintended logging/sharing.
- [ ] Download endpoints verify identity/authorization when revocation is needed.
- [ ] Recipients and destinations are registered, verified, and allowlisted.
- [ ] Scheduled exports revalidate owner, policy, tokens, and destination on every run.
- [ ] CSV/XLSX/PDF/HTML/ZIP outputs are handled safely according to format.
- [ ] Temporary files, caches, multipart uploads, and expired artifacts undergo verified deletion.
- [ ] Audits link requests, decisions, workers, artifacts, deliveries, downloads, and deletions.
- [ ] Alerts exist for abnormal volume, cross-tenant attempts, new destinations, and overdue links.
- [ ] Testing uses tenants, principals, datasets, destinations, and storage within approved scope.

## Conclusion

Export authorization governs permissions across the entire journey of data leaving a system: requesting, selecting records/fields, executing jobs, storing artifacts, delivering, and downloading files. The attack surface encompasses APIs, policy engines, tenant/object boundaries, worker identities, queries, storage, signed URLs, recipients, destinations, and post-export copies. Permissions must be checked on the backend by subject/action/object/context; row-level and field-level policies enforced; requester context preserved in background jobs; key checkpoints re-verified; volume capped; destinations verified; and files protected via private storage, encryption, expiration, and download authorization. Audits must correlate decisions with actual artifacts and downloads. When permissions, purpose, data scope, and recipients are verified throughout the lifecycle, exports can support reporting and integrations without becoming bulk exfiltration paths or tenant boundary bypasses.
