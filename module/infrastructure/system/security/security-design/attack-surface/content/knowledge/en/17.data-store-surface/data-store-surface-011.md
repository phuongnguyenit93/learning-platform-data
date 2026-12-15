# Data import: inventorying and securing the data ingestion surface

**Data import** is the process of bringing data from an external source or another system into a data store, data platform, or application. Data may enter via file uploads, APIs, webhooks, queues, event streams, database connectors, SFTP, object storage, ETL/ELT pipelines, or administrative tools. After ingestion, systems typically parse formats, validate schemas, normalize, map fields, verify permissions, deduplicate, and write data into staging areas or target stores.

In attack surface management, the **data import surface** encompasses the senders, endpoints, credentials, parsers, pipelines, temporary storage, transformation rules, and write targets capable of altering a data store. This surface covers both interactive import paths and automated batch/stream jobs. Even an import job lacking a public endpoint can be affected if untrusted users can write to a bucket, publish messages, swap SFTP files, or alter source configurations.

Incoming data must be treated as untrusted until source, integrity, structure, and usage rights are verified. A validly signed file can still contain invalid business data; schema-valid JSON can still request access to another tenant's objects; a syntactically valid record can skew reports or poison training data. Therefore, protect the entire path from source to destination, binding import decisions to verified identity, tenant, schema version, and validation evidence.

## 1. Data import in the data-store attack surface

Data import creates a write path into systems. This path often holds broader rights than ordinary read features because pipelines can create records, update many rows, write objects, fire triggers, or alter business states. Without strong controls, malicious or malformed data can enter primary stores and propagate to downstream systems.

An import workflow may:

- Create or update customers, users, orders, and profiles.
- Load financial figures, price lists, catalogs, or reconciliation records.
- Ingest documents, images, logs, backups, or analytics datasets.
- Synchronize data across tenants, internal systems, and partners.
- Update permissions, configurations, mappings, or account states.
- Trigger downstream events, reports, notifications, or workflows.
- Write data into data lakes, warehouses, search indexes, or feature stores.

An import flaw can affect confidentiality, integrity, and availability. Data may be read from the wrong source, written to the wrong tenant, overwrite valid records, create duplicates, exhaust parser resources, or trigger unintended business logic. Clearly distinguish imports that only append data, imports that update existing records, and imports permitted to delete or replace data.

### 1.1. Distinguishing Sources, Importers, and Data Stores

| Component | Role | Security Questions |
|---|---|---|
| Source | File, API, database, partner, event, or sender | Who controls the source and content? |
| Ingress endpoint | API, bucket, SFTP, queue, or connector | Who can submit data? |
| Importer/parser | Reads, decodes, and parses formats | How does the parser handle untrusted input? |
| Validation/mapping | Checks schemas, types, and relationships | Which data is accepted and where does it map? |
| Staging/quarantine | Holds data prior to release | Who can read, modify, or approve? |
| Commit/load service | Writes data to target store | How are write privileges and atomicity protected? |
| Data store | Database, object store, warehouse, index | How are tenant scope, ACLs, and backups enforced? |
| Downstream consumers | Reports, APIs, ML, workflows, other systems | How far can bad data propagate? |

An importer processes data—it is not an independent authentication authority. Never trust `created_by`, `tenant_id`, `role`, `owner`, or `approved` fields merely because they appear inside an uploaded file. Verify these attributes using server-side identity and policies.

## 2. Source types and ingestion paths

Inventories must cover every actual source, including those operated by internal systems or partners. A file delivered via a private bucket remains untrusted input if the sender controls its content.

| Source Type | Examples | Risks to Inventory |
|---|---|---|
| Web/mobile uploads | CSV, Excel, PDF, JSON, or images | Spoofed formats, oversized payloads, upload rights, tenant mapping |
| REST/GraphQL APIs | JSON/XML or bulk requests | Authentication, schemas, mass assignment, quotas, object authz |
| Webhooks | Events from SaaS/partners | Signatures, replay, sender identity, duplicates, schema drift |
| SFTP/FTPS | Scheduled batch files | SSH keys, directories, file replacement, naming, partner rights |
| Object storage | Bucket notifications or file drops | Bucket policies, object versions, event spoofing, public access |
| Queues/message brokers | Messages, topics, streams | Producer identities, poison messages, ordering, retry loops |
| Database connectors | CDC, bulk loads, replication | Read credentials, schema/table rights, snapshots, consistency |
| ETL/ELT pipelines | Schedulers, workflows, data integration | Service identities, transform code, dependencies, secrets |
| Admin/import consoles | Internal operational tools | Privileged access, approvals, auditing, separation of duties |
| Third-party connectors | CRM, ERP, payment, document SaaS | OAuth scopes, tenant binding, webhook authenticity, vendor changes |

### 2.1. File Imports

File imports typically span multiple stages: receiving, temporary staging, format detection, decompression, parsing, validation, transformation, and loading. Each step may use distinct libraries with separate resource limits. Files can embed nested archives, macros, formulas, XML entities, binary payloads, or sensitive metadata.

### 2.2. APIs and Bulk Imports

APIs may accept single records or large batches. Enforce caps on record counts, body sizes, JSON nesting depth, field counts, processing duration, and pagination. Bulk endpoints impose far greater load than standard CRUD APIs and require dedicated quotas.

### 2.3. Stream, Queue, and Event Imports

Events can arrive multiple times, out of order, or replayed after timeouts. Record producer, event ID, partition/offset, schema version, and emission time. Never assume a message is processed exactly once unless the platform and design guarantee it; most systems need business-layer idempotency.

### 2.4. Database-to-Database Imports

Connectors or bulk loaders may access tables, views, or replication streams directly. Separate source-read credentials from target-write credentials; restrict schemas/tables; define snapshot consistency, transaction boundaries, and DDL permissions. Never share a single database admin account for both extract and load when scoped rights suffice.

## 3. Data flow mapping and trust boundaries

A typical pipeline places incoming data in quarantine/staging, verifies source and format, validates schemas/policies, transforms, and commits to the target store. Map every step holding read/write rights, storage locations, and services capable of triggering the pipeline.

```mermaid
flowchart LR
    A[User / partner / source system] --> B[Ingress: API, SFTP, bucket, queue]
    B --> C[Source authentication and authorization]
    C --> D[Quarantine / immutable staging]
    D --> E[Type, size, checksum and malware checks]
    E --> F[Parser and schema validation]
    F --> G[Business validation / tenant mapping]
    G --> H[Transform and deduplication]
    H --> I[Approval / policy decision]
    I --> J[Transactional load / data store]
    J --> K[Downstream consumers]
    D --> L[Audit, lineage and quarantine review]
    E --> L
    F --> L
    J --> L
```

Critical trust boundaries:

- From sender or source system to ingress endpoint.
- From ingress to staging/quarantine storage.
- From raw data to parsers and transform workers.
- From validated data to approved data.
- From importer to databases/object stores/warehouses.
- From primary store to downstream consumers and data sharing.
- From pipeline control plane to runtime identities/secrets.

A pipeline may use several service accounts. Grant each identity least privilege for one step; never grant one credential rights to read every source, write every destination, and approve every batch. Separating upload, parse, approve, commit, and rollback limits blast radius if one component is compromised.

## 4. Inventorying the data import surface

Each source and pipeline warrants its own record, especially when policies or principals differ. Link source, endpoint, parser, staging, destination, and downstream consumers for each import job.

| Category | Fields to Record | Questions to Answer |
|---|---|---|
| Identification | Import ID, pipeline, environment, region | Which process ingests data? |
| Source | Organization, system, bucket, database, topic, file path | Where does data originate? |
| Principal | User, service account, partner identity, producer | Who can submit and trigger imports? |
| Ingress | URL, bucket, SFTP endpoint, queue, connector | Which exact entry point is used? |
| Format | CSV, XLSX, JSON, XML, Parquet, Avro, binary | Which parser processes the data? |
| Schema | Schema ID/version, mapping, compatibility | Which structure is accepted? |
| Data class | PII, financial, confidential, public | How sensitive is the data? |
| Tenant | Tenant mapping, owner, source namespace | Which organization owns the data? |
| Staging | Bucket/table, encryption, retention, ACLs | Where does unapproved data sit? |
| Transform | Code/version, dependencies, lookup/reference data | Which rules transform the data? |
| Destination | Database/schema/table, bucket, index, warehouse | Where is data written? |
| Privilege | Read/write/DDL/delete/approval scope | What can the importer modify? |
| Integrity | Checksums, signatures, row counts, sequences | How are tampering or gaps detected? |
| Abuse control | Size, rate, batch, concurrency, timeouts | Can it be abused for resource exhaustion? |
| Recovery | Transactions, checkpoints, rollback, replay | Can it recover from failed imports? |
| Observability | Audits, lineage, metrics, alerts | Can batches and records be traced? |
| Ownership | Owner, approver, vendor, review date | Who is accountable? |

If owner, tenant mapping, source authenticity, or destination remain unverified, mark `unknown`/`pending-validation` and assign an owner to verify. Never infer trust solely from filenames, hostnames, bucket names, or IP addresses.

### 4.1. Inventory Discovery Sources

Combine asset registries, API catalogs, data catalogs, ETL orchestrators, cloud storage policies, queue/topic configs, database grants, SFTP accounts, CI/CD pipelines, secret managers, and audit logs. Reconcile declarative configs against runtime jobs and live schedules.

Do not inspect only pipelines running at audit time. Scheduled jobs may run monthly/quarterly; manual imports may run only for support tickets; queue triggers may fire on rare events. Locate schedulers, dormant integrations, and residual permissions left behind after retired connectors.

## 5. Source authentication and submission authorization

Import sources must authenticate appropriately for the connection type. IP addresses or filenames do not prove sender identity. Internal accounts can also be compromised; valid partners can submit bad data or become compromised.

Mechanisms to review:

- APIs: OAuth/OIDC, mTLS, or workload identity; verify issuer, audience, expiry, and scope.
- Webhooks: HMAC/asymmetric signatures, timestamps, event IDs, and replay protection.
- SFTP: per-partner SSH keys, directory chroots, and file permissions; manage rotation/revocation.
- Object storage: bucket policies, principals, object versions, event sources, and encryption.
- Queues/event buses: producer identities, topic policies, schema registries, and publish rights.
- Database connectors: dedicated credentials, TLS, read-only source grants, and separate target write rights.
- Admin consoles: SSO, MFA, RBAC, approvals, and auditing.

### 5.1. Do Not Trust Self-Declared Source Metadata

Fields like `tenant_id`, `source_system`, `uploaded_by`, `approved_by`, `is_trusted`, or `data_classification` can appear inside payloads. Never rely on them as sole proof. Servers must derive tenant and principal from verified credentials, then cross-check metadata against source contracts and policies.

If a partner submits data for multiple tenants, manage partner-to-tenant mappings in a server-side registry. Never let callers switch tenants arbitrarily by editing a column in CSV/JSON.

### 5.2. Source Integrity and Provenance

When guaranteeing files are unaltered in transit, use TLS and checksums/hashes verified over a trusted channel. For sources needing strong authenticity, use digital signatures or signed manifests containing file hash, batch ID, schema version, timestamp, and sender identity.

A hash proves content matches a known digest; if both hash and file arrive over the same unauthenticated channel, a sender can alter both. Verify signatures against trusted public keys with rotation/revocation procedures and validated key usage.

## 6. File type validation and parser boundaries

Never choose parsers solely by filename or extension. Clients or partners can spoof extensions/MIME types; files can hold contents differing from declared types. Enforce format allowlists aligned to business need and combine multiple identification signals.

Checks:

- Functional extension allowlists.
- MIME types as one signal, never sole proof.
- Magic bytes/file signatures for formats possessing reliable headers; for text formats like CSV, combine encoding, structure, and schema because CSV lacks a reliable magic signature.
- Structural parsing via maintained, patched libraries.
- Checks on size, page counts, sheet counts, row/column counts, and nesting depth.
- Policy checks on archives, embedded objects, external links, macros, or active content.
- Rejecting ambiguous formats, parser errors, or unsupported types.

### 6.1. Parsers Process Untrusted Data

CSV, Excel, XML, JSON, YAML, PDF, Parquet, Avro, and archives each use parsers of varying complexity. Parser bugs can cause crashes, resource exhaustion, out-of-bounds memory issues, deserialization flaws, or unintended execution depending on library and integration.

Run parsers inside isolated workers with least privilege, dedicated temporary filesystems, restricted egress, and capped CPU/RAM/timeouts. Never run parsers under accounts holding database or cloud admin rights. Keep libraries updated and track CVEs across parsers, decompressors, converters, and native dependencies.

### 6.2. CSV and Spreadsheets

CSV appears simple yet introduces risks around encoding, delimiters, quoting, newlines, type inference, and formulas. Because CSV is plain text without fixed magic bytes, validate using source contracts, encoding, row/column structure, and schemas. Values like `00123` can turn into numbers and strip leading zeros; dates can parse differently by locale; long strings can truncate; delimiters inside quoted fields can shift columns.

When importing CSV:

- Specify encoding, delimiter, quote, escape, and newline rules.
- Define explicit column schemas, data types, and null rules.
- Avoid inferring types from the first few rows if later rows may diverge.
- Cap column counts, row counts, field lengths, and total file size.
- Handle duplicate headers, extra columns, and missing required columns.
- Preserve raw values when needed for auditing; store normalized values separately.
- Inspect identifier fields, postal codes, account numbers, and codes with leading zeros.

**CSV formula injection** primarily occurs when data is exported or opened in spreadsheets that evaluate values beginning with `=`, `+`, `-`, or `@` as formulas. During import, avoid silently stripping characters in ways that corrupt original business data; store raw values and apply proper encoding/escaping when exporting back to CSV/XLSX or displaying in spreadsheets. If an import pipeline feeds content straight into a workbook or calculation engine, treat that point as formula execution and enforce dedicated policies.

### 6.3. Excel and Office Formats

XLSX files can hold multiple sheets, formulas, external links, embedded objects, hidden rows/columns, defined names, and metadata. Macros typically reside in XLSM or macro-enabled formats. When only tabular data is needed, extract values strictly from permitted sheets/columns; never execute macros, external connections, or source-supplied formulas.

Define permitted sheets, header rows, data ranges, whether formulas are accepted, and how hidden content is treated. Bound sheet counts, cell sizes, merged cells, and external references to prevent parser abuse or missed data.

### 6.4. XML and XXE

Configure XML parsers to disable external entities and DTDs unless required by business specifications. With external entities enabled, documents can cause parsers to read local resources or make internal HTTP calls depending on library/configuration, creating XXE and SSRF risks. Never enable external resolution by default; validate against managed schemas and never fetch schemas from sender-supplied URLs.

### 6.5. JSON, YAML, and Deserialization

Bound JSON size, nesting depth, element counts, and string lengths. Avoid automatically binding full payloads onto sensitive domain objects/entities; use schemas and DTO allowlists.

YAML parsers may support tags or complex object construction. Use safe loading modes, reject unnecessary tags, and never deserialize arbitrary objects from untrusted sources. For binary or schema-based formats like Avro/Protobuf, validate schema ID/version and payload limits before decoding.

### 6.6. Archives and Decompression Bombs

ZIP/TAR and compressed formats can contain many entries, nested archives, or extreme compression ratios. Enforce limits on:

- Input file size and total decompressed size.
- Entry counts, archive nesting depth, and individual entry size.
- Compression ratios, CPU time, memory, and timeouts.
- Filenames, path traversal, symlinks, and hardlinks.
- File types of each extracted entry.

Never extract to paths controlled by archive headers. Normalize paths and confirm every entry stays inside a dedicated staging directory. Never follow symlinks outside allowed boundaries. Treat each extracted file as a new untrusted input and scan per policy.

## 7. Schema validation and data contracts

Schemas define accepted data structures. Data contracts extend schemas with semantics, owners, quality rules, privacy, compatibility, and SLAs. Validating a schema does not prove business correctness, yet catches unknown fields, missing fields, wrong types, or incompatible versions before writing to storage.

Checks to include:

- Required/optional fields and nullability.
- Data types, lengths, precision/scale, and enums.
- Formats for IDs, timestamps, currencies, locales, and timezones.
- Uniqueness, foreign keys, or reference existence constraints.
- Ranges, thresholds, and business invariants.
- Record counts, null rates, duplicates, and outliers.
- Schema ID/version, compatibility rules, and effective dates.
- Handling for unknown fields: reject, quarantine, or controlled ignore.

### 7.1. Schema Evolution

Sources may add, rename, or drop fields. Pipelines must define backward/forward compatibility and legacy version handling. Never auto-accept arbitrary new fields that could map onto sensitive attributes or alter downstream logic.

With schema registries, ensure producers publish only approved schemas and consumers use intended versions. Record schema versions in batch metadata for reproducibility and investigation when transforms change.

### 7.2. Type Coercion and Data Distortion

Casting strings to numbers/timestamps can lose precision or misinterpret formats. Define locale, timezone, decimal separators, rounding, and overflow rules. For financial data, avoid floating-point types where exact decimals are required. Reject or quarantine out-of-range values rather than silently truncating or substituting defaults.

### 7.3. Data Quality Does Not Replace Security Validation

A record can satisfy completeness, uniqueness, and formatting yet still carry attacker-controlled payloads. Data quality measures adherence to data rules; security validation verifies source, permissions, tenant boundaries, impact potential, and safe input handling. Both disciplines must work together.

## 8. Tenant isolation and data authorization

In multi-tenant systems, imports create a write path risking cross-tenant writes or allowing one tenant to affect another tenant's data. Tenant mapping must derive from verified principals or server-managed source contracts.

Principles:

- Never trust self-declared `tenant_id` values in files/APIs without cross-checking source identity.
- Resolve tenant at ingress and propagate verified context throughout the pipeline.
- Check write rights per target destination/table/bucket/index.
- Enforce row-level security or tenant partitioning where appropriate.
- Segregate staging prefixes/tables by tenant and job; avoid un-ACL'd shared staging zones.
- Reject multi-tenant batches unless explicitly designed and authorized for cross-tenant operation.
- Validate foreign keys/references so records cannot link to another tenant's objects.
- Log verified tenant identifiers without logging unnecessary PII.

### 8.1. Object-Level Authorization on Upserts

Imports may update records by external ID or natural key. Never let sources pick internal primary keys or overwrite `owner`/`tenant` from file columns. Map external IDs to internal IDs via controlled mapping tables while checking update permissions.

For bulk updates, precompute affected record sets, insert/update/delete counts, and tenant scope. If counts exceed expected thresholds or invalid tenants appear, halt the batch for review.

## 9. Transformations, mapping, and injection risks

Import pipelines transform data before writing. Transform code introduces vulnerabilities if inputs are concatenated into queries, commands, paths, or expressions.

Common risks:

- SQL/NoSQL injection from interpolating values or column names into dynamic queries.
- Command injection in scripts invoking CLIs or conversion tools.
- Path traversal from using filenames/object keys as filesystem paths.
- Template/expression injection when inputs are evaluated as expressions.
- Mass assignment when binding all fields onto models/database entities.
- SSRF when importing from URLs or fetching external resources referenced in payloads.
- Unsafe deserialization when reconstructing objects from untrusted inputs.
- Data poisoning when inputs skew reports, scoring, recommendations, or ML features.

Mitigations:

- Parameterize query values; take table/column/sort identifiers from static allowlists.
- Never interpolate inputs into shell commands; use structured APIs/libraries and argument lists.
- Canonicalize paths, use server-generated object IDs, and verify containment within staging directories.
- Map only allowlisted fields; keep system fields (`owner`, `tenant`, `status`, `approval`) separate from payloads.
- For URL imports, allowlist schemes/hosts, block unneeded loopback/link-local/private ranges, validate DNS and redirects to mitigate SSRF.
- Disable external entities and unsafe object deserialization.
- Enforce provenance, quality thresholds, and reviews on data driving automated decisions.

### 9.1. URL-Based Imports and SSRF

Some products let users supply URLs for the system to fetch files or datasets. This creates SSRF risks if importers can reach metadata services, admin consoles, database proxies, or private APIs. Parse URLs cleanly, allow only required schemes/hosts, resolve DNS and verify IPs prior to connecting, re-verify after redirects, and restrict outbound networking. Avoid arbitrary user-supplied URLs when direct uploads or pre-registered connectors work.

### 9.2. Data Poisoning

Syntactically valid inputs can still be crafted to distort reports, classifications, rule engines, or ML models. Monitor provenance, value distributions, outliers, change rates, and quality by source/tenant. For data driving financial, fraud, or access decisions, require approvals, reconciliation, or independent validation before activation.

## 10. Staging, quarantine, and pre-commit approval

Never write unverified data straight into tables or objects served to production applications. Staging/quarantine zones enable inspection, reconciliation, and approval before data becomes authoritative.

Common states:

- **Received:** data received and assigned a batch ID.
- **Quarantined:** isolated, inaccessible to parsers/production consumers.
- **Validated:** passed technical/schema checks.
- **Reviewed:** passed business checks or required approvals.
- **Committed:** written to target via transaction or commit protocol.
- **Rejected:** denied due to source, schema, permissions, or policy.
- **Failed/partial:** incomplete; requires rollback or reconciliation.
- **Revoked:** imported data later invalidated/retracted due to subsequent findings.

### 10.1. Separating Raw, Staging, and Curated Data

Retain immutable raw data when audit/replay is required, staging data for validation/transformation, and curated/production data for consumers. Separate read/write permissions per zone. Bar end users from raw zones unnecessarily; prevent importers from altering batch audit metadata.

Raw data may contain sensitive data or malware, requiring encryption, retention, access controls, and parser isolation. "Raw" never implies indefinite retention.

### 10.2. Approval and Separation of Duties

For high-impact imports, separate submitters from approvers, or separate load service identities from business-verification identities. Previews should show source, schema version, record counts, inserts/updates/deletes, errors, tenant, and projected impact. Approvers should not need to download raw files for manual inspection when safe summary reports suffice.

## 11. Transactions, idempotency, and data integrity

Imports may rerun due to timeouts, retries, job restarts, or operator re-triggers. Without idempotency, one batch can create duplicate records, emit repeat notifications, or double-post transactions.

Controls to consider:

- Stable batch IDs and source event/file IDs.
- Business-level idempotency keys per request/batch or record.
- Unique constraints and conditional upsert logic.
- Transactions or commit protocols suited to batch sizes.
- Stream checkpoints/offsets and resume handling.
- Row counts, checksums, aggregate totals, and reconciliation.
- Status tracking per record or partition.
- Rollback, compensating actions, or snapshot restores when needed.

### 11.1. Atomicity and Partial Imports

If a 100,000-record batch has 20 bad records, explicitly specify whether the entire batch fails or partial commits are allowed. Never let arbitrary partial commits occur from mid-run failures. Record counts received, valid, rejected, inserted, updated, and committed; support targeted retries strictly for uncommitted items.

Across distributed stores, ACID transactions may be infeasible. Use staging, manifests, commit markers, outbox/inbox patterns, or sagas; ensure consumers read only committed batches per rules.

### 11.2. Duplicates, Ordering, and Replay

Event streams can redeliver or reorder messages. Use event IDs, sequences/versions, and idempotency to spot duplicates. For time-ordered updates, apply last-write-wins only when business rules permit and clocks are trusted. Never rely solely on client-supplied timestamps for ordering.

### 11.3. Checksums and Reconciliation

Hashes detect file/batch tampering across steps; row counts and aggregate totals catch missing or duplicated records. For financial data, reconcile monetary totals and transaction counts against sources prior to release. Link evidence to batch ID, schema version, transform version, and destination commit.

## 12. Resource limits and preventing import abuse

Import endpoints process large datasets and complex parsers. Lack of limits can exhaust CPU, RAM, disk, database connections, queues, or cloud budgets.

Set explicit bounds for:

- Request/file size and total decompressed size.
- File, row, column, field, sheet, page, and archive entry counts.
- JSON/XML/YAML nesting depth and string lengths.
- Batch size, message size, partition counts, and concurrent jobs.
- Timeouts, retry counts, backoff, and dead-letter thresholds.
- Rates per user, tenant, partner, and source system.
- Database connections, write throughput, transaction size, and lock duration.
- Staging quotas, temporary storage, and retention.
- Compute, storage, egress, and downstream processing costs.

Rate limits at an API gateway alone fall short when queues or buckets accept multiple producers. Enforce quotas across ingress, brokers, importers, tenants, and destinations. Reject or hold excess work in bounded pending states rather than consuming unbounded resources.

## 13. Data privacy, encryption, and retention

Imports often move personal, financial, or confidential business data through multiple temporary zones. Classify data prior to ingestion and enforce matching protections on all copies.

Principles:

- Use TLS in transit and encryption at rest for staging, raw, backups, and destinations.
- Manage keys/KMS by data class, tenant, and environment as needed.
- Never log full payloads, tokens, passwords, or PII.
- Redact or tokenize sensitive fields in error reports and previews.
- Restrict and audit raw/staging access.
- Define retention for original files, temporary copies, failed batches, and quarantine.
- Purge temporary data and copies once purpose ends; manage legal holds under separate workflows.
- Assess data residency, cross-border transfers, and vendor processors for partner imports.

If original files must be kept for provenance, protect integrity and access; never store originals in public buckets or shared temp directories.

## 14. Error handling, quarantine, and safe operations

Error messages to senders should aid data correction without exposing SQL, stack traces, internal paths, secret schemas, or other tenants' data. Restrict access to detailed error reports.

Error categories:

| Error Type | Recommended Action |
|---|---|
| Authentication/authorization failure | Reject; log normalized principal and policy outcome |
| Unsupported file type/format | Quarantine or reject; never guess alternate parsers |
| Schema validation failure | Report errors by redacted row/field; withhold batch commit if atomic policy requires |
| Business rule violation | Route to review or reject by impact |
| Suspected malware/parser abuse | Isolate, restrict access, and escalate to incident response |
| Resource limit exceeded | Abort safely, free resources, and log breached threshold |
| Destination unavailable | Hold in staging, bounded retries, prevent duplicates |
| Partial commit/unknown state | Reconcile state before retrying or rolling back |

Never blindly replay every failed batch. Before replaying, determine what already committed, whether idempotency holds, and what downstream side effects occurred.

## 15. Logging, auditing, lineage, and monitoring

Audits must establish who sent data, from which source, which batch, which schema/transform version ran, which stages data traversed, and which records committed. Traceability does not require logging raw payloads.

Details to log:

- Import ID, batch ID, source identity, and verified tenant.
- File/object ID, hash, size, format, and source version.
- Schema ID/version, parser/transform version, and code artifact.
- Received, start, end, retry timestamps, and approving actor.
- Counts of received/validated/rejected/inserted/updated/deleted records.
- Validation error categories, quarantine reasons, and policy decisions.
- Destination ID/table/partition/object version and commit markers.
- Checksums, aggregate reconciliations, and rollback/replay statuses.
- Downstream consumers or events emitted post-commit.

Never log passwords, private keys, access tokens, raw PII, or full file contents. Use structured logs, correlation IDs, redaction, access controls, retention, and synchronized clocks. Protect audits from modification/deletion by importers or data-writing accounts.

Useful metrics/alerts:

- Batch reject/quarantine rates by source and tenant.
- Counts of schema drift, unknown fields, and validation failures.
- Sizes, row counts, and runtimes exceeding baseline.
- Import jobs running off-schedule or under new principals.
- Duplicate rates, partial commits, replays, and retry loops.
- Queue backlogs, staging usage, parser CPU/RAM, and database write latency.
- Changes to destinations, mappings, execution roles, or secret references.
- Data entering tenants/destinations outside contractual scope.
- Overdue import exceptions and unreviewed quarantined batches.

## 16. Scoped data import testing

Testing must define sources, tenants, pipelines, environments, formats, destinations, and permitted operations. Use synthetic data or approved fixtures; avoid importing real personal data or batches triggering live production workflows.

Appropriate verification steps:

1. Reconcile inventory with live APIs, buckets, SFTP, queues, schedulers, and connectors.
2. Test authentication/authorization with authorized and unauthorized principals.
3. Confirm tenant mappings cannot be altered via self-declared payload fields.
4. Test extension/MIME/signature checks and parser selection with valid and ambiguous fixtures.
5. Test schemas, type coercion, nulls, duplicate headers, unknown fields, and schema versions.
6. Use harmless fixtures to verify XML external entities are disabled and YAML uses safe loading.
7. Verify archive, nesting, row/column, payload, timeout, and concurrency limits in test environments.
8. Confirm SQL/command/path mappings use allowlists or parameterization.
9. Verify URL imports cannot reach disallowed destinations or metadata/private endpoints.
10. Test duplicate events, replay, out-of-order delivery, and retries using event fixtures.
11. Simulate destination failures to verify partial commits, rollbacks, and reconciliation.
12. Confirm staging/quarantine data cannot be read by production consumers pre-approval.
13. Verify auditing, lineage, log redaction, and alerting.
14. Verify retention/cleanup and batch revocation/rollback capabilities.

Never send exploit payloads, archive bombs, or live malware into production. Use safe test suites, low resource caps, and isolated environments to test parser/resource controls. Never test imports against out-of-scope databases, buckets, or tenants.

## 17. Prioritizing findings and remediation

| Finding | Potential Impact | Initial Remediation |
|---|---|---|
| Unauthenticated import endpoint | External actors can inject data into stores | Add identity verification, source policies, and authorization |
| Trusting `tenant_id` in payload | Cross-tenant writes or wrong-data access | Bind tenant from principal/source registry and check server-side |
| Direct production writes before validation | Malicious/corrupted data reaches consumers | Stage, quarantine, and commit only after policy decision |
| Parser selected by client extension/MIME | Wrong parser or parsing mismatch | Allowlists, magic bytes, and structural parsing |
| XML external entities or unsafe deserialization | Internal resource reads or unintended execution | Disable external entities, use safe parsers and schema allowlists |
| Unbounded archives | Resource exhaustion or path traversal | Cap entries, depth, expanded size, and enforce path containment |
| SQL/command/path concatenated from input | Injection or arbitrary file writes | Parameterization, allowlists, and server-generated object IDs |
| URL import permits arbitrary destinations | SSRF to metadata/admin/private APIs | Host allowlists, DNS/redirect checks, and egress policies |
| Non-idempotent batches | Duplicate records or repeated side effects | Batch IDs, idempotency keys, unique constraints, and reconciliation |
| Unmanaged partial commits | Inconsistent data; retries duplicate records | Transactions/commit markers and per-partition/record tracking |
| Importer holds database admin rights | One pipeline flaw impacts entire data store | Separate read/write identities and enforce least privilege |
| Broadly accessible raw/staging buckets | Sensitive or unverified files exposed | Dedicated ACLs, encryption, retention, and auditing |
| Missing lineage/auditing | Cannot trace sources or roll back | Batch metadata, hashes, schema/transform versions, and target traces |
| Unbounded quotas/concurrency | Resource exhaustion or cost spikes | Rate limits, quotas, timeouts, and backpressure |

Prioritize imports with update/delete permissions, sensitive data, external sources, complex parsers, cross-tenant mappings, or downstream side effects. Even read-only imports into sandboxes require controls if parsers run on untrusted data or can reach internal networks.

## 18. Sample inventory for an import pipeline

The example below describes a partner delivering CSV files to object storage, with a pipeline validating and loading into a staging table before approval. Values illustrate record structure only.

```yaml
data_import:
  id: IMPORT-PARTNER-CSV-001
  service: partner-data-ingestion
  source:
    type: partner-sftp-to-object-storage
    partner_id: partner-042
    identity: dedicated-sftp-key
    tenant_binding: server-side-partner-registry
  ingress:
    bucket: partner-drop-zone
    prefix: partner-042/incoming/
    public_access: disabled
    object_versioning: enabled
  file_policy:
    allowed_formats:
      - csv
    max_size: policy-defined
    encoding: UTF-8
    schema_id: partner-record-v3
    archive_files: rejected
  staging:
    location: isolated-staging-zone
    encryption: enabled
    consumer_access: importer-and-reviewer-only
    retention: policy-defined
  validation:
    signature_or_manifest: required
    checksum: server-verified
    schema: strict
    tenant_mapping: enforced
    duplicate_detection: enabled
    business_rules: required
  transform:
    artifact_version: approved-importer-release
    parameterized_database_writes: required
    external_network_access: disabled
  destination:
    type: relational-database
    schema: partner_staging
    write_identity: import-writer-limited
    production_commit: approval-required
  integrity:
    batch_id: required
    idempotency: required
    row_count_reconciliation: required
    rollback_or_compensation: documented
  abuse_controls:
    rate_limit: per-partner
    max_rows: policy-defined
    concurrency: bounded
    timeout: bounded
  observability:
    audit: enabled
    lineage: enabled
    raw_payload_logging: prohibited
  ownership:
    owner_team: data-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
```

When verifying, confirm SFTP keys write strictly to the partner's directory, the bucket is private, events trigger the importer only for permitted prefixes, object versions/hashes bind to batches, production consumers cannot read staging, and writers hold rights solely on the staging schema. Production commits must pass through separate policies/approvals.

## 19. Step-by-step safe batch processing example

The pseudocode below illustrates boundaries across ingestion, validation, and commit. Authentication, parsing, transactions, and policy functions must be implemented using organization-approved libraries and services.

```python
def import_batch(source_context, object_ref):
    principal = verify_source_identity(source_context)
    if principal is None:
        raise ImportRejected("source_not_authenticated")

    tenant = resolve_tenant_from_trusted_registry(principal)
    if tenant is None:
        raise ImportRejected("source_not_mapped")

    raw_object = read_immutable_object_version(object_ref)
    batch_id = create_batch_id(principal, raw_object.version)
    digest = calculate_server_side_digest(raw_object.bytes)

    enforce_file_size_limit(raw_object.size)
    file_type = identify_file_type(raw_object.bytes)
    require_allowed_type(file_type, allowed_types={"text/csv"})

    staged = store_in_quarantine(
        batch_id=batch_id,
        tenant=tenant,
        digest=digest,
        object_version=raw_object.version,
    )

    rows = parse_csv_with_strict_limits(staged)
    validated = validate_schema_and_business_rules(rows)
    enforce_tenant_scope(validated, tenant)
    deduplicated = apply_idempotency_and_deduplication(validated, batch_id)

    decision = evaluate_import_policy(
        principal=principal,
        tenant=tenant,
        batch_id=batch_id,
        row_count=len(deduplicated),
    )
    if not decision.allowed:
        quarantine_batch(batch_id, decision.reason)
        raise ImportRejected("policy_denied")

    with destination_transaction() as tx:
        write_to_limited_staging_table(tx, tenant, batch_id, deduplicated)
        record_batch_commit(tx, batch_id, digest, len(deduplicated))

    emit_audit_event(batch_id, principal.id, tenant, digest)
    return batch_id
```

This example illustrates structure, not production-ready code. Real implementations must handle transaction timeouts, partial commits, cleanup, replay, schema versions, privacy, and downstream errors. Never place raw files or secrets into exceptions/logs; bind batch IDs and digests to immutable object versions.

## 20. Lifecycle and change management

Import pipelines change when adding sources, altering schemas, upgrading parsers, changing mappings, migrating buckets/databases, or onboarding partners. A minor field-mapping error can corrupt data at scale; a new bucket permission can open another import path.

Reference lifecycle:

1. **Source registration:** record owner, principal, purpose, tenant, and data class.
2. **Ingress design:** select API/SFTP/bucket/queue and configure source authentication.
3. **Contract definition:** file types, schemas, versions, validation, and compatibility.
4. **Pipeline design:** staging, parser isolation, transforms, IAM, and destinations.
5. **Assessment:** privacy, threat model, tenant boundaries, resource limits, and downstream effects.
6. **Approval:** confirm write, delete/upsert, approval, and rollback controls.
7. **Deployment:** version code, schemas, mappings, policies, and artifacts.
8. **Operations:** monitor batches, lineage, quality, anomalies, errors, and costs.
9. **Review:** inspect source principals, secrets, schemas, destination grants, and exceptions.
10. **Decommissioning:** revoke credentials, remove triggers/routes, and handle staging/retention per policy.

Changes triggering re-review include adding partners/tenants, new endpoints, sensitive schema fields, database/bucket permission changes, new parsers/dependencies, transform code edits, URL destinations, retention changes, data residency changes, and new downstream consumers. Exceptions require an owner, justification, scope, expiration, compensating controls, and auditing.

## 21. Data import inventory checklist

- [ ] Listed all import sources: files, APIs, webhooks, SFTP, buckets, queues, databases, ETL, and admin tools.
- [ ] Every pipeline has an owner, source identity, endpoint, tenant, destination, and consumers.
- [ ] Senders are authenticated; IPs, filenames, and payload metadata never serve as sole proof.
- [ ] Files/objects track IDs/versions/hashes and appropriate provenance.
- [ ] File types checked via allowlists, signatures, and structural parsers.
- [ ] Parsers run with least privilege, isolation, and resource limits.
- [ ] CSV/XLSX, XML, JSON/YAML, binary, and archives enforce format-specific policies.
- [ ] XML external entities and unsafe deserialization disabled unless required.
- [ ] Archives enforce entry, depth, expanded size, timeout, and path-traversal limits.
- [ ] Schemas/versions, type coercion, nulls, unknown fields, and business rules defined.
- [ ] Tenant binding verified server-side; client payload tenant IDs never trusted blindly.
- [ ] Mappings and transforms use parameterized queries, allowlists, and server-generated object IDs.
- [ ] URL imports enforce SSRF protections and egress allowlists.
- [ ] Raw/staging/curated zones enforce segregated permissions and encryption.
- [ ] Unvalidated data cannot be read by production consumers.
- [ ] Importers hold least privilege; read, write, delete, DDL, and approve separated where appropriate.
- [ ] Batch IDs, idempotency, transaction/commit markers, and reconciliation implemented.
- [ ] Retry, replay, duplicate, and partial-commit behaviors explicitly defined.
- [ ] Size, row, batch, concurrency, rate, timeout, and cost quotas enforced.
- [ ] Logs/audits/lineage avoid exposing secrets or unnecessary PII.
- [ ] Retention, cleanup, rollback, and incident/quarantine workflows have owners.
- [ ] Testing uses approved sources, tenants, destinations, and test data.
- [ ] Changes to schemas, sources, parsers, roles, and destinations versioned and reviewed.

## Conclusion

Data import is a critical write path into data stores and data platforms. Its attack surface spans senders, endpoints, triggers, parsers, schemas, transforms, staging, write privileges, and downstream consumers. Source authentication, server-side tenant binding, file/schema validation, parser isolation, resource limits, parameterized transforms, and least privilege keep untrusted inputs from breaching trust boundaries. Batch IDs, idempotency, transaction/commit markers, checksums, reconciliation, and lineage safeguard integrity and investigability. When raw, staging, and production zones are isolated, data commits only after policy approval, and pipeline changes carry owners and evidence, organizations prevent imports from becoming unauthorized write paths, data poisoning vectors, or causes of widespread data corruption.
