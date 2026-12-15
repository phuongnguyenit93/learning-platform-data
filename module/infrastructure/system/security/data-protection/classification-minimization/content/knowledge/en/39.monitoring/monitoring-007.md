# Bulk access alert

## Learning Objectives

After this lesson, learners can:

- Explain a **Bulk access alert** as a notification triggered by **reading, querying, listing, downloading, extracting, copying, or restoring unusually large or abnormal volumes of data** relative to actor, purpose, tenant, and data classification—clearly distinguishing **behavior detection** from **proving data exfiltration**.
- Identify bulk access pathways across **APIs/pagination, SQL/JDBC, query results, `COPY`/`pg_dump`, BI, analytics, CDC/ETL, object downloads, snapshots/restores, support SaaS, AI tools, and logs**, rather than merely placing a counter on an "Export" button.
- Design **minimum-safe audit events** capturing identity, action, data product, classification, scope, row/byte counts, timestamps, source/destination, and status without duplicating **raw PII, secrets, signed URLs, or queries with literals** inside the monitoring store.
- Select signals spanning **distinct records/subjects, volume, bytes, data sensitivity, denied attempts, query breadth, cross-tenant scope, unusual destinations, new privileges, and bursts/slow accumulation**, while accounting for each source's observability limits.
- Implement **sliding/tumbling windows, event time, watermarks, deduplication, workload baselines, time-bounded allowlists, and measurement confidence**—preventing overcounts from retries/pagination or blind spots on background queries.
- Author rules, thresholds, risk-based severities, and **correlations** across actor, workload, tenant, asset, action, purpose, and destination without paging on every legitimate batch job or ignoring single-record breaches of high-sensitivity data.
- Illustrate audit pipelines, rule evaluation, alert state machines, and synthetic tests in **Spring Boot/Java, SQL, YAML, JSON, and Mermaid** with explicit technical caveats.
- Design **privacy-preserving alerting pipelines**: policy-aware minimization, bounded metric cardinality, SOC RBAC, isolated evidence vaults, retention/holds, and tenant/subject scoping.
- Write runbooks spanning **triage → scope verification → controlled containment → incident response → remediation → rule review**, distinguishing **ALERT, SUSPICIOUS, POLICY_VIOLATION, CONFIRMED_READ, CONFIRMED_EXPORT**, and unverified downstream copies.
- Build **risk registers, multi-tenant case studies, test matrices, hands-on exercises, and rollout checklists** proving detector behavior within tested bounds while surfacing false positives, false negatives, and instrumentation gaps.

This lesson belongs to the **Monitoring** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. Under the module's goals, monitoring supports **inventorying, classification, purpose limitation, collection/sharing minimization, masking, retention, deletion, and safeguarding logs, copies, and test data**. The alerting pipeline must never become **a second warehouse of sensitive data** solely to monitor access to the first.

## 1. What Is a Bulk Access Alert?

A **Bulk access alert** is a monitoring signal warning that **a principal executed or attempted data access at a scale, frequency, scope, or context deviating from verified permissions, purpose, and baselines**.

Examples in a multi-tenant order platform:

- A support agent normally views 1–5 orders per ticket yet just retrieved 8,000 customer profiles in 15 minutes.
- An analytics workload normally reads weekly aggregates yet abruptly pulls raw addresses, phones, and emails across multiple tenants.
- A service account newly granted `customers:read_all` hammers a paginated API thousands of times.
- An operator copies a backup snapshot to an external account/region and restores a new database.
- A BI user clicks "view underlying data" and exports a raw table on a dashboard cleared strictly for aggregates.
- An authorized batch reconciliation job routes output to an unapproved destination.

Conversely, a **scheduled 10 TB backup** or **nightly 2M-event ETL run** may stay completely within approved scope. Detectors must weigh **purpose, identity, permissions, schedules, destinations, data sensitivity, and approved changes** rather than raw row counts alone.

### 1.1. Bulk Access Does Not Equal Bulk Exfiltration

- **Read/access:** Actor views or receives data via API, SQL, browser, or support portal.
- **Query scan:** Engine scans rows to compute an aggregate; the caller may receive just a single number.
- **Result transfer:** Rows/bytes returned to a client.
- **Export:** Results persisted to a file, dump, download, or external sink.
- **Replication/backup:** System duplicates data across data or control planes.
- **Exfiltration:** Data crosses unauthorized trust boundaries per threat model and evidence.

Scanning 10 million rows to return 1 aggregate **does not mean** 10 million customer records leaked to a client. Conversely, a single read of an ultra-sensitive record **remains a policy violation** even below bulk thresholds. Bulk alerting is **one detection layer**, not a substitute for authorization, DLP, access auditing, or forensic analysis.

### 1.2. Context Defines "Bulk"

No universal threshold like `1000 rows = incident` fits every system. Rules combine:
- Absolute thresholds per data class.
- Role/workload baselines.
- Distinct sensitive subjects per window.
- Volume deviations from history or purpose.
- Cross-tenant or recipient shifts.
- Privileged access and backup anomalies.
- Unusual time, location, or network context.
- Multi-signal combinations carrying explicit confidence ratings.

### 1.3. Privacy-Safe Alert Sample

```json
{
  "alert_ref": "BULK-TEST-20261130-042",
  "rule_ref": "SUPPORT_DISTINCT_SUBJECT_BURST_V3",
  "actor_ref": "SUPPORT-TEST-17",
  "actor_class": "HUMAN_SUPPORT",
  "data_product_ref": "customer_case_view_v2",
  "data_class_ref": "PERSONAL_CONTACT",
  "tenant_scope_ref": "TENANT-TEST-A",
  "window_ref": "2026-11-30T08:00Z/PT15M",
  "distinct_subject_count": 320,
  "expected_scope_ref": "CASE-TEST-002",
  "decision": "ALERT_REVIEW_REQUIRED",
  "evidence_ref": "EVIDENCE-TEST-102",
  "status": "SYNTHETIC_EXAMPLE"
}
```

This is **synthetic sample data**, never a live finding. Never embed phones, emails, query literals, access tokens, or raw customer rows inside alerts.

## 2. Purpose of Bulk Access Alerts in Data Governance

### 2.1. Catching Purpose Creep in Access

Permission to view contact details for **one support case** does not authorize reading the whole CRM, exporting files for ad-hoc analysis, or feeding unapproved AI tools. Alerts catch:
- Subjects viewed exceeding ticket assignments.
- Bulk reads outside assigned duties.
- Access spanning unrelated data products.
- Destinations, regions, or recipients outside approvals.
- Access after case closure or grant expiration.

### 2.2. Complementing Prevention

**Prevention:** RBAC/ABAC, tenant isolation, server-side field allowlists, JIT grants, scoped tokens, minimization, and blocked exports. **Detection:** auditing, volume/anomaly rules, cross-system correlation. **Response:** triage, containment/revocation, copy audits, and remediation.

Alerting on "support over-reading" **cannot fix root risk** if the backend connects as a DB superuser able to query every tenant. Shrink blast radius at the source first.

### 2.3. Spotting Post-Retention Use

Bulk exports hitting expired datasets or deleted subjects flag lifecycle gaps. Monitoring needs visibility into **retention labels, holds/exceptions, and data-as-of** without retaining raw customer rows forever just to verify deletions.

### 2.4. Guarding Processor/Subprocessor Boundaries

Volume or destination spikes on SaaS connectors trigger **processor access reviews**, checking contractual purposes and onward transfers. Never treat every vendor spike as malicious—many scheduled batch syncs are legitimate.

### 2.5. Mitigating Insider Risk and Account Takeover

Valid identities can still be abused or stolen. Shifts in distinct subject counts, hours, devices, roles, origins, destinations, or case scopes surface **insider abuse, hijacked tokens, and misconfigurations**—though alerts never prove intent on their own.

### 2.6. Protecting Monitoring Telemetry Itself

Handing SOC a CSV of raw contact records to investigate bulk reads creates a fresh sensitive copy. **Minimal telemetry and isolated evidence** must be baked into initial architecture rather than bolted on later.

## 3. Threat Model: Attackers, Misconfigurations, and Legitimate Business

### 3.1. Actors to Model

| Actor | Possible Behavior | Context to Verify |
|---|---|---|
| Human support | Views many profiles/cases | JIT grants, ticket assignment, shift |
| Data analyst | SQL/JDBC/BI exports | Approved data product, scope, output fields |
| App service | Heavy pagination/retries | Service identity, tenant, endpoint, idempotency |
| ETL/CDC worker | Reads/backfills millions | Schedule, version, initial snapshot |
| Backup operator | Snapshot/copy/restore | DR purpose, account, region, KMS |
| SaaS processor | Exports or caches records | Contract, recipient, subprocessor |
| AI agent/tool | Broad SQL/RAG queries | Tool permissions, prompt context, purpose |
| Attacker with token | Enumerates IDs or dumps data | Origin, scope, destination shifts |
| Misconfigured app | Infinite retry/page loop | Benign high volume |
| Security team | Collects incident evidence | Case scope, privileged controls |

### 3.2. Benign and Accidental Sources of Volume

Bulk spikes commonly arise from:
- Test suites accidentally pointed at production DBs.
- Connectors triggering backfills post-deploy.
- BI notebooks running buggy `SELECT *` queries.
- Data restorations during incident triage.
- Service retries multiplying audit events.
- Migration scripts staging temporary copies.
- Vendor support tools running broad health scans.
- Cross-region DR restores absent from inventories.

Detectors must **spot anomalies requiring review**, without declaring criminal intent or malice automatically.

### 3.3. Typical Access and Exposure Paths

```mermaid
flowchart TD
    A[Legitimate/stolen identity] --> B{Access path}
    B --> C[API paginated reads]
    B --> D[JDBC SQL and result streaming]
    B --> E[BI underlying data / downloads]
    B --> F[Cloud snapshot / restore]
    B --> G[CDC backfill / new connector]
    B --> H[Support/AI tool reads]
    C --> I[Client or downstream copy]
    D --> I
    E --> I
    F --> J[Restored DB with broad reader]
    G --> K[Broker / warehouse / DLQ]
    H --> L[Prompt/log/attachment copies]
    M[Policy + data classification] -.-> B
    N[Audit sources and correlation] -.-> I
    N -.-> J
    N -.-> K
    N -.-> L
```

Application gateways miss direct DB, BI, and control-plane paths. Combine **multi-layer instrumentation** while explicitly documenting blind spots.

### 3.4. Low-Volume, High-Sensitivity Events

A privileged actor reading **one** credentials table or restricted VIP customer record warrants immediate alerting even below bulk counts. Never let `threshold > 1000` mask **forbidden access**. Keep **policy violation alerts**, **sensitive-object access alerts**, and **bulk behavior alerts** independent.

### 3.5. State Threat Assumptions Explicitly

Consider scenarios such as attackers holding service tokens without cloud admin access, holding snapshot-share grants, or tampering with request tenant headers. If an adversary can alter logs or disable auditing, deploy **tamper-evident, isolated audit sinks**.

## 4. Separating Measurement, Inference, and Evidence

### 4.1. Rows Scanned, Rows Returned, and Records Viewed Differ

| Signal | Valid Inference | Does Not Prove |
|---|---|---|
| `rows_scanned` | Engine evaluated those rows | Client received each row |
| `rows_returned` | Server emitted rows per counter | User read or saved them |
| `response_bytes` | Bandwidth volume transmitted | Number of unique subjects |
| `distinct_subjects` | Unique subject refs seen in scope | Downstream copies made |
| `query_count` | Queries run per actor/window | Total unique data pulled |
| `pages_requested` | Pagination calls made | Whether pages succeeded |
| `download_started` | Download initiated | Transfer finished |
| `download_completed` | Storage/gateway recorded completion | File opened or forwarded |
| `snapshot_created` | Control-plane copy created | Anyone decrypted or restored it |
| `snapshot_shared` | Cross-account grant/copy issued | Data was read |
| `kms_decrypt` | Decryption call executed | Content misused out of policy |
| `CDC snapshot mode` | Initial backfill likely running | Exact row transfer completion |
| `DLP finding` | Pattern matched by scanner | Zero findings means zero PII |

### 4.2. Alert Confidence vs. Source Confidence

DB audits may log `SELECT` queries without row counts; API gateways track response bytes without schema sensitivity; BI logs show export jobs without seeing local laptop copies. Never conflate heterogeneous telemetry into fake precision.

### 4.3. Raw Row Counts Can Mislead

One order with 5 line items and 3 status events yields `rows_returned=15` yet covers a single customer. Join fan-outs can produce 100 rows per subject. Counting **distinct data subjects** requires trusted business-key tracking with tight cardinality controls—never dump raw subject IDs into public metrics.

### 4.4. Aggregates Can Hide Policy Violations

A KPI scanning 10M rows to display one privacy-safe aggregate justifies high scan counts. Conversely, returning 2 unapproved bank account rows breaches policy despite low volume. Evaluate both **data classification and permitted action**.

### 4.5. Missing Signal Is Not Zero

If an engine omits `rows_returned` or a vendor provides no download logs, record `UNKNOWN` / `NOT_OBSERVED`—never `0` to claim "zero reads." Separate **estimated counts, exact counts, and unsupported fields**.

## 5. Data Inventory and Classification Ground the Detector

### 5.1. Without a Data Map, Detection Degrades to Raw Byte Counting

Knowing "actor read 500 MB" without knowing whether it held public docs or customer contacts forces blunt thresholds that spam false positives and miss small leaks. Maintain catalogs mapping:
- Asset/data product refs and owners.
- Classifications (`public/internal/confidential/restricted`).
- Data categories (personal, credentials, financial, behavioral, logs...).
- Tenant/subject boundaries.
- Approved purposes and consumers.
- Baseline access profiles.
- Authorized destinations and processors.
- Retention, deletion, and hold policies.
- Source schema versions and lineage.

### 5.2. Sensitivity Is Independent of Byte Size

A 2 KB JSON carrying API keys outweighs 2 GB of synthetic fixtures. Calibrate rules to **classification, exposure risk, and authorization**, never file size alone.

### 5.3. Label Drift and Unknown Fields

Adding `contact_phone` to a table or BI extract alters dataset risk. Detectors must track **catalog schema versions and unknown fields**, failing safe on releases and alerting on drift. Never default `UNKNOWN` to `PUBLIC`.

### 5.4. Verify Purpose Metadata from Trusted Sources

Never trust a client-supplied `purposeRef` header to authorize batch exports. Cross-check **verified actor/service identity, approved job/case registries, data products, recipients, and effective grants**.

### 5.5. Cross-Tenant Signals

Alert whenever:
- A human reads records across tenants outside assignments.
- A service account unexpectedly queries multiple tenant partitions.
- Shared caches leak Tenant B's payload into Session A.
- An export includes out-of-scope tenant rows.
- A restored snapshot merges multi-tenant data inside an unapproved region.

**Cross-tenant violations** warrant high severity even for single rows.

### 5.6. Monitoring Does Not Enforce Access Controls

Catalog labels do not automatically enforce app or DB RLS policies. Compare **declared policy against effective permissions** continuously; bulk alerts backstop source filtering rather than replacing it.

## 6. Signal Sources: APIs, Databases, Storage, SaaS, and Control Planes

### 6.1. Inventory Coverage Matrix

| Source | Useful Signals | Limitations |
|---|---|---|
| API gateway | Actor, endpoint, response bytes/count, status | Blind to field sensitivity without schema |
| Application service | Business action, tenant/subject, purpose, data product | Bypassed by direct SQL or backups |
| DB activity audit | Role, query, table, action, timestamp | Often lacks returned row counts or destinations |
| DB query statistics | Scanned/returned rows and latency per engine | Aggregate and sampling limits |
| Export job registry | Approved scope, row count, file ref/status | Blind to downstream client copies |
| Object storage logs | Get/Put/Copy/share, object, principal | Misses local opens/forwards post-download |
| Cloud control plane | Snapshot, restore, copy, IAM/KMS events | Blind to SQL reads inside instances |
| BI/warehouse | Query, unload, extract, download | Hides vendor caches/previews |
| CDC/ETL | Snapshot, backfill, replication volume | Before-images and hidden consumers |
| Support SaaS | Login-as, case reads, exports, attachments | Limited visibility into vendor admins |
| AI/RAG tools | Tool calls, input scopes, model endpoints | Vendor-internal logs/retention opaque |
| DLP/endpoint | File, clipboard, and egress patterns | Blind to encryption, encoding, offline acts |
| SIEM/IdP/PAM | Identity, MFA/JIT, privilege grants | Usually lacks record/byte counts |
| Network proxy | Egress destinations and bytes | TLS payloads opaque without inspection |

### 6.2. Aggregate Near Trusted Data Boundaries

If a trusted backend computes distinct subject counts and emits only the aggregate integer to audit streams, the SIEM never receives customer IDs. Emit signals **at boundaries holding sufficient context** without proliferating sensitive values upstream.

### 6.3. Deduplicating Retries Accurately

Timed-out requests after DB completion create retry duplicates. Track `request_ref`, `operation_ref`, and `attempt_ref`, separating **completed vs. attempted**. Never sum raw log lines blindly to measure unique exposure.

### 6.4. Sampling Limits

Sampling 1% of gateway/DB requests forces `x100` extrapolation uncertainty and misses short spikes. Tag sampling rates and confidence explicitly, and avoid lossy trace sampling on critical security/compliance paths.

### 6.5. Clock Synchronization

App nodes, DBs, cloud control planes, and SaaS logs exhibit skew and ingestion lag. Normalize timestamps to UTC with clear source clocks and separate event time from ingestion time—never mistake `08:00 local` vs. `08:00 UTC` for midnight attacks.

## 7. Audit Event Schema: Rich Enough to Detect, Minimal Enough to Protect

### 7.1. Sample Audit Event

```json
{
  "schema_version": 3,
  "event_ref": "EVT-TEST-20261130-0107",
  "occurred_at": "2026-11-30T08:10:17Z",
  "observed_at": "2026-11-30T08:10:18Z",
  "actor_ref": "ACTOR-TEST-021",
  "actor_class": "HUMAN_SUPPORT",
  "effective_role_ref": "support_case_reader",
  "session_or_job_ref": "CASE-TEST-008",
  "tenant_scope_ref": "TENANT-TEST-A",
  "data_product_ref": "support_case_projection_v2",
  "classification_ref": "PERSONAL_CONTACT",
  "action": "READ",
  "purpose_ref": "P-SUPPORT-CASE",
  "operation_ref": "OP-TEST-050",
  "attempt_ref": "ATTEMPT-TEST-01",
  "decision_code": "ALLOW_CASE_SCOPE",
  "outcome": "READ_COMPLETED",
  "rows_returned": 4,
  "bytes_delivered": 3200,
  "distinct_subject_count": 2,
  "destination_ref": "approved_support_portal",
  "policy_version": 7,
  "measurement_quality": "EXACT_AT_APP_BOUNDARY",
  "synthetic_event": true
}
```

**Synthetic example only.** In production, `actor_ref`, `tenant_scope_ref`, and `session_ref` remain linkable metadata demanding IAM, access bounds, and retention. Never let callers self-declare `synthetic_event=true` to bypass monitoring.

### 7.2. Fields to Exclude from Shared Telemetry

Never emit to general SIEMs or shared brokers:
- Raw request/response bodies.
- Customer names, emails, phones, or addresses.
- Access tokens, cookies, API keys, or passwords.
- SQL literals holding bind values or PII.
- Raw signed download URLs.
- File bodies, screenshots, or support notes.
- Unredacted model prompts/completions unless strictly justified.
- Database credentials or connection strings.
- Sample rows "to save SOC time."

### 7.3. Separate Authorization Decision from Execution Outcome

`ALLOW` means policy permitted the scoped request—not that the query finished. `READ_COMPLETED` means the server finished sending per telemetry—not that a human viewed it. `EXPORT_WRITTEN` ≠ `EXTERNAL_DOWNLOAD`. Capture exact observed milestones.

### 7.4. Correlation Keys

Use:
- `event_ref` for transport deduplication.
- `operation_ref` for logical business operations.
- `attempt_ref` for individual retries.
- `session_or_job_ref` for cases or ETL jobs.
- `actor_ref` for authenticated effective principals.
- `data_product_ref` + classification.
- `destination_ref` and policy version.

Never ship raw customer primary keys to logs merely to count uniques downstream when trusted sources can compute uniques pre-emission.

### 7.5. Typed Metrics and Schema Versions

Where DB audits lack `rows_returned`, preserve `null` alongside `measurement_quality`, `source_type`, optional metrics, and schema version—never convert unknown into zero or conflate differing source semantics.

### 7.6. Audit Log Integrity

If actors can purge or edit audit trails, monitoring goes blind. Enforce platform append-only write controls, split SIEM admin privileges, add tamper-evident storage where threat models demand, and monitor pipeline health. Never claim absolute immutability if privileged deletes exist.

## 8. Choosing Accurate Identity and Grouping Keys

### 8.1. Effective Actors Are Not Always UI Users

Requests originate from:
- Authenticated human users.
- Service accounts acting on a user's behalf.
- Scheduled background jobs.
- Support impersonation sessions.
- BI connectors sharing service credentials.
- Cloud IAM role automations.
- Vendor machine workloads.

Grouping strictly by `service_account=analytics` hides individuals inside one bucket; conversely, an actor splitting calls across multiple tokens evades per-token caps. Capture full **actor attribution chains** where security posture allows.

### 8.2. Recommended Attribution Chain

```text
Authenticated workload identity (authoritative)
  -> real initiating human if delegated and verified
  -> application session/job/case
  -> effective roles and grants
  -> processor/vendor registration
  -> tenant and data product scope
  -> requested action and destination
```

Never trust client-supplied `X-User-Id` headers lacking verified gateway enforcement.

### 8.3. Standard Grouping Keys

- `actor_ref × data_class × time_window`.
- `actor_ref × data_product × tenant × time_window`.
- `service_identity × purpose × destination × time_window`.
- `support_engineer × ticket_scope × distinct_subjects`.
- `processor_ref × export_action × approved_region`.
- `cloud_role × snapshot_copy_destination`.
- `AI_tool_ref × retrieval_scope × requests`.

Never group public metrics by plaintext emails or phone numbers.

### 8.4. Multi-Identity Evasion

Adversaries may spread extraction across multiple tokens or user accounts tied to one vendor or parent workload. Correlate across **verified organizations, processors, parent jobs, or workloads** where permitted. Never equate NAT/shared proxy IPs to single actors.

### 8.5. Employee Monitoring Privacy and Fairness

Bulk telemetry tracks workforce behavior and carries privacy obligations. Require clear legal/governance purposes, proportionate scope, tight RBAC, bounded retention, review/appeal paths, and human verification—never automate disciplinary decisions from unverified anomaly scores.

### 8.6. Preventing Identifier Collisions

Two tenants sharing identical user-facing `order_id` values must never collide in telemetry. Use compound tenant-scoped keys or opaque object refs, keeping raw subject IDs off general dashboards.

## 9. SQL and Database Monitoring: From `SELECT` to Result Streaming

### 9.1. Inspect Beyond Statement Names

`SELECT COUNT(*) FROM customer` scans millions of rows to return one integer; `SELECT email, phone FROM customer LIMIT ...` leaks personal rows. When DB logs omit returned counts, bridge the gap via app, driver, or BI boundaries.

### 9.2. Query Channels Requiring Review

- Direct SQL clients, JDBC, and ODBC.
- PostgreSQL `COPY (SELECT ...) TO STDOUT`.
- Client-side `psql \copy` (streams directly to caller).
- `pg_dump` and managed export APIs.
- Views, stored routines, and `SECURITY DEFINER` functions.
- FDWs, external tables, and federated queries.
- ETL initial snapshots.
- Read replicas and analytical warehouses.
- Control-plane snapshot copies and restores.

### 9.3. RLS Does Not Replace Bulk Monitoring

Row-Level Security isolates tenants yet still permits reading every row inside one tenant. Furthermore, table owners, superusers, `BYPASSRLS`, and view security contexts carry nuanced semantics requiring role-specific testing. Verify **effective principals and scopes**, never assuming `RLS enabled` blocks bulk exfiltration.

### 9.4. Client-Side `COPY` and Ad-Hoc Exports

Revoking server-side file-write permissions does not block anyone holding `SELECT` from dumping data via JDBC or `COPY TO STDOUT`/`\copy`. Enforce controls on **source roles, projections/views, approved export services, and egress targets**, keeping monitoring as defense-in-depth.

### 9.5. SQL Query Fingerprinting

Normalized query fingerprints/hashes surface unexpected spikes without storing **raw literals, bind values, or PII**. Since dynamic SQL or views obscure underlying tables, bind fingerprints to data products and classifications.

### 9.6. Database Audit Overhead

Turning on row-by-row logging across busy prod DBs degrades availability. Balance sampling/metadata granularity and measure **returned result counts at app or export gateways**.

## 10. Monitoring APIs, Pagination, and Response Exposure

### 10.1. Small Pages Still Enable Bulk Scraping

`GET /customers?pageSize=100` called 20,000 times bypasses single-request limits. Track **windowed cumulative pages, unique subjects, and bytes** aligned to roles and purposes rather than per-call thresholds alone.

### 10.2. Pagination and Cache Hits

Cache hits bypass database queries, leaving DB audit logs blind while clients receive full data. Instrument **application/egress boundaries** directly, avoiding falsely inflating unique subject counts when retries hit caches repeatedly.

### 10.3. Streaming Responses

Chunked transfers, gRPC streams, WebSockets, and SSE emit records lacking upfront `Content-Length`. Measure at **stream completion**, separating bytes sent, acknowledged, and partial transfers—an initial `HTTP 200` does not guarantee full delivery.

### 10.4. Nested Payloads

A single API response object wrapping `orders[10000]` or `customerHistories` breaks naive `rows_returned=1` counters. Emit **data-product-aware record counts** at serialization boundaries.

### 10.5. Error and Preview Leaks

An `HTTP 403` does not guarantee zero leaks if error bodies, traces, or caches captured sensitive snippets. Preview APIs, autocomplete, and typeahead endpoints also leak records outside "Export" flows—test both negative auth paths and side-effect telemetry.

### 10.6. Retries and Idempotency

Five client retries on one page yield `requests=5` while exposing the same 100 subjects. Track **actual bytes transferred** and **unique subjects exposed** separately using `operation_ref` and careful deduplication.

## 11. Bulk Exports, File Downloads, and Destination Monitoring

### 11.1. Exports Follow a State Machine

```text
REQUESTED
  → AUTHORIZATION_CHECKED
  → QUEUED
  → SOURCE_READ_RUNNING
  → FILE_PREPARED_PRIVATE
  → SCHEMA_AND_PRIVACY_RELEASE_VERIFIED
  → DESTINATION_VERIFIED
  → PUBLISHED
  → DOWNLOAD_STARTED / RECIPIENT_ACCESS_GRANTED
  → DOWNLOAD_COMPLETED / PARTIALLY_DELIVERED
  → ACCESS_REVOKED / FILE_EXPIRED
  → OBJECT_CLEANUP_VERIFIED / COPIES_PENDING
```

**An alert at `REQUESTED` does not prove a file exists**; `FILE_PREPARED` does not prove an external recipient downloaded it. Align alerts and incident claims strictly to observed lifecycle milestones.

### 11.2. File-Specific Signals

- Approved job scope vs. actual fields, rows, and bytes.
- Data product, classification, and schema version.
- Recipient identity and destination account/region.
- Opaque object key/version and shard counts.
- At-rest encryption and KMS key grants.
- Signed link issuance, download attempts, and completions.
- File TTL, retention, and hold states.
- Releases of partial or unverified outputs.
- Download bursts by actor, recipient, or time window.
- Unexpected public ACLs or cross-account shares.

### 11.3. Distinct Files vs. Sharded Datasets

A nightly job writing 20 Parquet shards produces one logical dataset, not 20 incidents; conversely, one compressed ZIP may pack hundreds of megabytes of raw PII. Correlate by **export job, product manifest, byte volume, and data classification**.

### 11.4. Download Completion ≠ Downstream Control

An object store `GET 200` marks delivery to a client without proving downstream handling. Expiring a signed URL never removes files already downloaded; track **known copies and retention obligations** honestly without claiming omniscient endpoint erasure.

### 11.5. Small Yet Forbidden Exports

A 10 KB export carrying API keys or suppressed records breaches policy far below volume caps. Maintain **independent rules for forbidden data classes and unapproved recipients** alongside bulk thresholds.

### 11.6. Mediating Exports at the Source

Use **approved query templates**, trusted actor/tenant bindings, field projections, destination allowlists, integrity checks, and safe audit logs. Detectors compare runs against template versions without approving unauthorized outputs simply because size stayed small.

## 12. Cloud Snapshots, Backups, Restores, and KMS Bulk Access

### 12.1. The Control Plane Is a Data Plane Shortcut

Cloud roles can snapshot, copy, share, and restore DBs to bypass app-layer auditing entirely. Monitor:
- Snapshot creation, copies, and cross-account shares.
- Target accounts, projects, and regions.
- Newly restored instances and network exposure.
- New DB admin/reader grants.
- KMS key grants, policies, and decrypt operations.
- Resource policy and ACL changes.
- Unexpected residency regions.
- Direct backup/export downloads.

### 12.2. Volume Without SQL Row Counts

A snapshot duplicates an **entire database** without running a SQL `SELECT`. Fire alerts based on **privilege, action, and asset classification**—never fabricate claims like "10 million rows read" from snapshot byte sizes alone.

### 12.3. Legitimate DR vs. Unapproved Restores

DR tests and incident recoveries generate huge copies lawfully. Flag for review when:
- Target accounts/regions sit outside DR policy.
- Operators sit outside approved recovery groups.
- Restored databases expose public endpoints.
- Unusual KMS decrypt grants appear.
- Restores occur outside approved windows or tickets.
- Restored instances open traffic before reapplying deletion ledgers.
- Snapshots feed BI or support outside DR purposes.

### 12.4. Do Not Equate KMS Decrypt Calls with Row Counts

One KMS decrypt call can unwrap a data key covering millions of objects. Correlate **key grants, object context, and timelines**—sensitive key access triggers review, not instant proof of record exfiltration.

### 12.5. Backup Immutability and Deletion Ledgers

Alerting on snapshots holding erased subjects must trigger **retention/hold/DR verification, restore restrictions, deletion-ledger reconciliation, and downstream copy reviews**—never wipe critical recovery points blindly just to silence an alert.

### 12.6. Control-Plane Audit Health

Cloud logs can be disabled or delayed. Monitor control-plane log delivery health explicitly, separating `NO_EVENTS_OBSERVED` from `LOG_SOURCE_UNAVAILABLE`.

## 13. BI, ETL/CDC, SaaS, and AI: Bulk Access Outside App APIs

### 13.1. BI Tools and Notebooks

Aggregate dashboards still let viewers pull **underlying rows**, export CSVs, or write custom SQL in notebooks. Monitor:
- BI datasets and underlying view identities.
- Custom SQL/editor privileges.
- Download and extract jobs.
- Returned rows and bytes.
- Dataset owners and schema versions.
- Public embeds and guest shares.
- Local notebook caches where observable.
- Vendor-side retention and copies.

### 13.2. ETL/CDC Initial Snapshots

Incremental CDC pipelines perform **full-table snapshots/backfills** on bootstrap or reset. Separate baselines for **INITIAL_SNAPSHOT, RECOVERY_REPLAY, and INCREMENTAL**, alerting on unscheduled full snapshots, newly added tables/columns, or shifted destinations.

### 13.3. Before-Images and DLQs

CDC `UPDATE`/`DELETE` messages expose raw `before` values, contacts, or secrets, while failed messages linger in DLQs. Monitor topic schemas, sensitivity classes, volume, consumer grants, and retention without forwarding raw CDC payloads to SIEM.

### 13.4. SaaS Processor Access

Support, marketing, and analytics SaaS tools cache, export, and share with subprocessors internally. App logs capture **outbound transfers at the boundary**, requiring supplier assurance for internal reads—never record zero for uninstrumented vendor activity.

### 13.5. AI Tools and RAG Retrieval

AI agents chaining SQL, search, and document tools can issue dozens of small queries to exfiltrate records—a user prompt saying "summarize 1,000 customers" grants zero extra authority. Audit **tool identities, approved case bindings, retrieved subject/doc counts, context budgets, model endpoints, and outputs** without dumping raw PII prompts to logs.

### 13.6. Generated Summaries and Embeddings

AI summaries, vector embeddings, and model completions remain sensitive, linkable artifacts. Monitor **derived data products, processor destinations, and retention**—never assume embeddings lack exposure risk because they have no SQL row count.

### 13.7. High-Volume Synthetic AI Evaluations

Model benchmarks safely push millions of **synthetic** prompts to approved sandboxes. Verify source provenance and destination isolation so high-volume synthetic jobs stay benign while blocking any test pointed at production PII.

## 14. Time Windows, Event Time, and Aggregation Semantics

### 14.1. Tumbling Windows

Fixed non-overlapping buckets (e.g., 08:00–08:15, 08:15–08:30) are simple to compute yet split a burst spanning 08:14–08:16 into two sub-threshold windows.

### 14.2. Sliding Windows

Re-evaluating a 15-minute window every minute catches cross-boundary spikes at the cost of extra state and alert deduplication.

### 14.3. Session Windows

Grouping bursts separated by inactivity gaps captures variable-length support sessions or export runs, yet misses steady low-rate polling spread across whole days.

### 14.4. Long-Horizon Accumulation

Adversaries reading 200 subjects per hour over 24 hours stay under short burst limits. Pair **multi-horizon windows** (5–15 min, 1 hour, 24 hours, 7 days) matched to role profiles, policies, and identity governance.

### 14.5. Event Time vs. Processing Time

- `occurred_at`: Source timestamp when action happened.
- `observed_at`: Timestamp collector received the event.
- `processing_time`: Timestamp rule engine evaluated it.

Delayed log batches trigger false bursts if grouped by processing time. Use **event time with watermarks and allowed lateness**, labeling partial vs. finalized window evaluations.

### 14.6. Retries, Idempotency, and Deduplication

An `operation_ref` retrying five times represents one logical operation—or multiple completed transfers if files actually redownloaded. Track separately:
- `request_attempt_count`
- `logical_operation_count`
- `completed_response_count`
- `sum_bytes_sent`
- `distinct_subjects_observed`

Deduplicate transport duplicates via `event_ref`; never suppress **legitimate repeated successful downloads** that transfer data twice.

### 14.7. Late Arrivals and Corrections

An 08:15 alert evaluated on 80% ingested events may update once late records cross threshold or alter attribution. Distinguish `PRELIMINARY` from `FINALIZED` alerts without silently overwriting audit history used in investigations.

### 14.8. Window State and Subject Identifiers

Exact distinct counting over time requires tracking seen subject IDs inside a trusted service/detector—making the state store itself **sensitive identity metadata**. Restrict state access, apply TTLs, compute aggregates at trusted boundaries when feasible, or use bounded-error estimates labeled transparently as estimates.

## 15. Designing Thresholds: Absolute, Baseline, Purpose, and Severity

### 15.1. Absolute Thresholds

Example training rule: human support reads **over 100 distinct customer profiles in 15 minutes** → review alert. Illustrative figures are never universal standards; tune against real role duties and data sensitivity.

### 15.2. Ratios Against Baselines

An ETL job reading 1.2M rows vs. a 1M normal baseline is routine—unless it switched from `shipping_aggregate` to `customer_contacts`. Anchor baselines to **actor class, service, data product, time-of-day, and purpose**.

### 15.3. Risk-Calibrated Thresholds

| Data Class / Action | Threshold Approach | Example |
|---|---|---|
| Public documentation | Volume/cost/abuse focus | Bandwidth spike anomaly |
| Internal non-personal KPI | Role/purpose deviation | Unapproved export sink |
| Personal contact | Distinct subjects, fields, tenant | Support burst / wrong tenant |
| Financial / regulated | Low counts still high impact | New recipient / data product |
| Credentials / secrets | Single unauthorized read matters | Hard permission rule |
| Encrypted backups | Control-plane action/grants | Snapshot share / restore |
| Synthetic test fixtures | Environment/egress bounds | Test payload targeting prod |
| Post-deletion records | Lifecycle breach | Reads post approved erasure |

### 15.4. Minimum Baselines and Zero Variance

`x > baseline * 3` breaks on new services with `baseline = 0`. Apply **cold-start role profiles and absolute safety caps** instead of chasing fake statistical precision.

### 15.5. Job-Bound Exceptions

Approved batch/migration jobs require explicit envelopes:
- Job ref, owner, and purpose.
- Data product and classification.
- Authorized actor/workload identity.
- Permitted source, destination, and region.
- Scheduled time window.
- Expected row/byte envelope.
- Expiration, review cadence, and auditing.
- Required DLP and retention controls.

Ban `ignore_all_alerts=true` and permanent wildcards. **Alert tuning exceptions never grant access permissions.**

### 15.6. Tenant-Sized Thresholds

Large tenants legitimately trigger higher volumes than tiny ones. Scale profiles by tenant tier/workload—keeping **tenant baseline figures protected**, since volume profiles reveal business metrics.

### 15.7. Never Suppress Hard Policy Violations Behind Baselines

Reading 100k approved order headers daily never justifies pulling unapproved `private_notes`. Fire policy-violation alerts regardless of normal volume stability.

## 16. Behavioral Anomaly Detection: Statistics and Limits

### 16.1. Useful Baseline Dimensions

- Actor class (human vs. workload).
- Role grants and processor status.
- Data product and classification.
- Business hours, weekends, and holiday calendars.
- Tenant tier and segment.
- Expected batch schedules.
- Destinations and regions.
- Transferred bytes and unique subjects.
- Prior approved batch envelopes.

### 16.2. Robust Statistics

Median/MAD, quantiles, and bounded EWMA resist single outliers better than means, yet still require:
- Sufficient clean history and data completeness.
- Seasonality and growth trend adjustments.
- Proper zero and missing-value handling.
- Adaptation across releases.
- Anchoring to approved events.
- Confidence intervals and drift reviews.

Never label an uncalibrated anomaly score as "probability of malicious attacker."

### 16.3. Baseline Poisoning

If a stolen token scrapes quietly for weeks, rolling baselines normalize abuse. Keep independent absolute caps, approved job registries, and clean ground-truth anchors rather than feeding every closed alert back as clean baseline data.

### 16.4. Cold Start

For new identities lacking history:
- Borrow reference baselines from matching role/data-product peers.
- Apply stricter initial limits.
- Require JIT/approvals on sensitive exports.
- Collect telemetry under supervised rollout.
- Distinguish `BASELINE_UNAVAILABLE` from `NORMAL`.

### 16.5. Seasonality and Scheduled Spikes

Month-end billing, payroll, audits, and retention cleanups spike predictably. Bind rules to **approved calendars and job profiles** rather than muting all alerts every month-end.

### 16.6. Statistical Scores vs. Policy Engines

Anomaly scores trigger **investigation signals**; enforcement relies on authoritative permissions, purpose, and classification. Never auto-lock critical production services from an unexplainable black-box anomaly score alone.

### 16.7. Reproducibility

Version rules, baselines, training windows, feature sets, coverage metadata, and reason codes. Incident reviews must reproduce **why an alert fired at that historical moment**, rather than retroactively applying today's updated model without logging deltas.

## 17. Rule Precedence, Suppression, and Policy Actions

### 17.1. Keep Rule Classes Separate

| Class | Example | Priority Action |
|---|---|---|
| Hard policy deny | Cross-tenant read | Block + audit/incident |
| Sensitive any-access violation | Unapproved secret read | Critical review |
| Bulk absolute | 500 distinct sensitive subjects / 15m | Alert/case |
| Bulk relative | 8× approved baseline | Anomaly review |
| Destination mismatch | Export to unapproved region | Hold/quarantine |
| Privilege drift | New `read_all` / KMS grant | Access review |
| Batch deviation | Job exceeds approved envelope | Review, never silent allow |
| Telemetry health | Missing audit stream | Coverage gap alert |
| Retention breach | Export past TTL | Lifecycle response |

### 17.2. Alert Suppression Is Not Access Authorization

Suppressing noisy pages for a routine 2 TB nightly backup within its approved envelope **never permits** sharing snapshots externally or turning off auditing. Suppression filters notifications, not access control.

### 17.3. Scoped Tuning Envelopes

```text
Suppress repeat alert notifications for:
  approved_processor_ref + approved_job_ref
  + approved_data_product_ref
  + approved_destination_ref
  + approved_time_window
  + policy_version
But still:
  record decisions/observed volume
  alert on new fields/tenants/regions
  alert if job exceeds approved envelope
  expire exception and review usage
```

### 17.4. Precedence Rules

If an approved batch job unexpectedly queries a forbidden column, the **forbidden-field rule takes precedence**. Never evaluate `if (approvedJob) return NO_ALERT` ahead of policy/destination checks.

### 17.5. Rate Limits Differ from Bulk Alerts

HTTP 429 rate limits control load yet fail to stop bulk extraction when:
- Adversaries pace requests across windows.
- Single calls return 100k rows below 10 req/min.
- Legitimate batches need high throughput.
- Slow accumulation dodges per-minute caps.
- Cached responses bypass rate limiters.

Pair source-level purpose/field/row caps with cumulative monitoring.

### 17.6. Explainability for Human Reviewers

Analysts need **rule ref, data class, actor class, scope, volume, baseline, approved job context, destination shifts, and coverage gaps**—never raw rows just to perform initial triage.

## 18. YAML: Policy-as-Code for Bulk Access Alerts

### 18.1. Logical Policy Config

```yaml
# Illustrative logical policy, not vendor-native SIEM configuration.
policy_ref: BULK_ACCESS_POLICY_V3
owner_ref: data_protection_security
status: illustrative_only

data_products:
  - ref: support_case_projection_v2
    classification_ref: PERSONAL_CONTACT
    owner_ref: support_data_owner
    actor_profile_ref: HUMAN_CASE_SUPPORT
    expected_purpose_ref: P-SUPPORT-CASE

  - ref: approved_weekly_kpi_v2
    classification_ref: INTERNAL_AGGREGATE
    owner_ref: logistics_data_owner
    actor_profile_ref: SCHEDULED_ANALYTICS
    expected_purpose_ref: P-OPERATIONS-ANALYTICS

rules:
  - rule_ref: SUPPORT_SUBJECT_BURST_V3
    subject: verified_actor_ref
    source: application_access_audit
    action: READ_COMPLETED
    data_product_ref: support_case_projection_v2
    measurement: distinct_subjects_observed
    window:
      kind: sliding
      duration: PT15M
      evaluation_interval: PT1M
      timestamp: event_time
      allowed_lateness: PT5M
    threshold:
      operator: greater_than
      count: 100
    conditions:
      actor_class: HUMAN_SUPPORT
      must_have_active_case: true
    action:
      classification: REVIEW_REQUIRED
      notify_owner_ref: support_security_queue
      log_raw_subject_ids: false

  - rule_ref: UNAPPROVED_SNAPSHOT_SHARE_V3
    source: cloud_control_plane
    action: SNAPSHOT_SHARED
    condition:
      destination_registry_check: REQUIRED
      approved_deny_override: true
    action_on_mismatch:
      classification: HIGH_RISK_ACCESS_REVIEW
      quarantine_when_authorized: true

  - rule_ref: SENSITIVE_FIELD_EXPORT_V3
    source: export_policy_gateway
    condition:
      forbidden_field_detected: true
    action_on_violation:
      classification: POLICY_VIOLATION
      release_file: false

controls:
  deduplicate_by_event_ref: true
  preserve_separate_attempt_and_completed_counts: true
  missing_source_state: UNVERIFIED
  alert_evidence: METADATA_ONLY
  alert_retention_ref: bounded_security_metadata
  legacy_exception_requires_expiry: true
  never_suppress_hard_denies: true
```

Values like 100/15m are **illustrative placeholders**, not universal baselines. Compilers/parsers must explicitly define `count`, `distinct`, `greater_than`, event-time semantics, and missing-field handling; YAML files do nothing until enforced by a runtime engine.

### 18.2. Validate the Policy Schema Itself

Check:
- Unique rule refs and versions.
- Existing data-product and classification refs.
- Positive window durations.
- Explicit threshold units.
- No negative time intervals or undefined actions.
- Tightly scoped exceptions with expirations.
- Notification targets registered cleanly.
- Zero PII or secrets embedded in config.
- Automated conflict and precedence tests.

### 18.3. Change Approval

Raising `count=100` to `count=1000000` silently blinds detectors without changing app binaries. Enforce code reviews, access controls, policy diff audits, synthetic replay regressions, staged rollouts, and rollbacks.

### 18.4. Never Log Full Policy Inputs on Debug

Evaluated events carry actor and tenant metadata; debug flags must never dump raw JSON, SQL, or subject lists into logs. Log `rule_ref, version, decision, count, unit, metadata quality` and bounded safe refs.

## 19. Detection Pipeline Architecture

### 19.1. Source and Analytics Layers

```mermaid
flowchart LR
    A[Spring Boot API and export service] --> E[Safe event normalization]
    B[Database audit/query metadata] --> E
    C[Cloud control plane and object access] --> E
    D[BI / CDC / SaaS / AI tool metadata] --> E
    E --> F[Schema and source quality validation]
    F --> G[Identity/purpose/classification enrichment]
    G --> H[Event-time aggregation + dedup]
    H --> I[Policy + baseline correlation]
    I --> J[Alert state/case registry]
    J --> K[SOC / data owner triage]
    K --> L[Scoped response / access review]
    M[Audit pipeline health] -.-> F
    N[Data catalog and approved jobs] -.-> G
    O[Bounded retention and RBAC] -.-> J
```

### 19.2. Minimize Telemetry at Emission Sources

Applications emit **bounded audit metadata** on policy-selected operations while DB/cloud logs supply complementary signals. Never replicate raw SQL result sets or customer records onto Kafka solely to let downstream detectors compute counts.

### 19.3. Normalization Must Never Fabricate Metrics

Where cloud snapshots lack returned row counts, retain `rows_returned=null` with `measurement_quality=UNAVAILABLE`. Never convert `object_size_bytes` into fake subject counts or label estimates exact.

### 19.4. Enriching from Catalogs and Purpose Registries

Detectors join versioned metadata for:
- Classification and purpose.
- Role and processor status.
- Approved batch envelopes and schedules.
- Tenant assignments.
- Destination registries.
- Severity policies.

Enrichment failures trigger **SOURCE_OR_CONTEXT_UNAVAILABLE**, never letting events pass silently as benign.

### 19.5. State Stores and Cardinality Protection

Grouping across `actor × tenant × product × window` risks state explosion. Enforce TTLs, memory caps, partitioning, and backpressure—preventing malformed high-cardinality product refs from crashing the detector without dropping valid risk monitoring.

### 19.6. Alert Lifecycle

```text
CANDIDATE_DETECTED
 → CONTEXT_ENRICHED
 → PRELIMINARY_ALERT
 → REVIEW_QUEUED
 → TRIAGE_IN_PROGRESS
 → BENIGN_APPROVED / POLICY_DEVIATION / INCIDENT_SUSPECTED
 → CONFIRMED_SCOPE / NEEDS_MORE_EVIDENCE
 → CONTAINED / REMEDIATING
 → CLOSED_WITH_VERIFIED_AND_UNKNOWN_TARGETS

For telemetry failures:
  SOURCE_UNAVAILABLE
  LATE_OR_INCOMPLETE_EVENTS
  RULE_EVALUATION_FAILED
```

Never force every candidate alert into an incident; require reasons, owners, and evidence per transition.

### 19.7. Pipeline Reliability Signals

Track:
- Ingestion lag.
- Dropped events.
- Schema validation rejects.
- Duplicate transport deliveries.
- Late events.
- Stream processor errors.
- State checkpoint recoveries.
- Alert routing failures.
- On-call notification deliveries.
- Disabled audit sources or config drifts.

A silent detector backed up on a stuck queue must never be read as "zero bulk access."

## 20. Spring Boot: Auditing Metadata Without Logging Raw Data

The **Java/Spring Boot** sketches below illustrate API shapes and duties—they are **not production-complete code**. Live implementations need authenticated principals, field/purpose policies, atomic operations, resilient publishing, serialization controls, and integration tests.

### 20.1. Minimal Audit Event Record

```java
import java.time.Instant;

public record AccessAuditEvent(
    String eventRef,
    Instant occurredAt,
    String actorRef,
    String actorClass,
    String tenantScopeRef,
    String dataProductRef,
    String classificationRef,
    String purposeRef,
    String action,
    String operationRef,
    String decisionCode,
    String outcome,
    Long rowsReturned,
    Long bytesDelivered,
    Long distinctSubjectsCount,
    String policyVersion,
    String measurementQuality
) {}
```

Because opaque refs remain linkable, never dump `AccessAuditEvent.toString()` to general logs; keep allowlisted fields and bounded retention across the audit pipeline.

### 20.2. Service Emitting Events Around Outcomes

```java
public CustomerPageView readCasePage(
    TrustedActor actor,
    CaseScope scope,
    PageRequest page
) {
    AuthorizationDecision decision =
        policy.authorize(actor, scope, "READ_CASE_PAGE");

    if (!decision.allowed()) {
        safeAudit.recordDenied(
            actor.ref(),
            scope.caseRef(),
            decision.code(),
            decision.policyVersion());
        throw new AccessDeniedException("ACCESS_POLICY_DENIED");
    }

    // Repository already enforces approved tenant/subject scope.
    CustomerPageView result =
        scopedRepository.findApprovedCasePage(scope, page);

    // Measured at trusted service/serialization boundary:
    // do not log the page body or raw subject list.
    safeAudit.recordCompletedRead(
        actor.ref(),
        scope.tenantScopeRef(),
        "support_case_projection_v2",
        result.safeItemCount(),
        result.safeByteEstimate(),
        decision.policyVersion());

    return result;
}
```

`CustomerPageView.safeByteEstimate()` yields an **estimate** unless measured directly at serialized egress; handle aborted streams carefully rather than reporting estimates as exact delivered bytes.

### 20.3. Publish Audits Out-of-Band from Response Bodies

Audit publishers should use outbox tables, queues, or bounded retries—never attaching raw payloads to "reprocess later." Define explicit sink-outage behavior for high-risk actions (fail-closed, bounded buffer, or incident fallback) rather than silently dropping audits.

### 20.4. Policy Evaluation Pseudocode

```java
public BulkAccessDecision evaluate(
    TrustedActor actor,
    DataProduct product,
    RollingWindowMetrics observed,
    ApprovedAccessProfile approved
) {
    if (!approved.canRead(product, actor)) {
        return BulkAccessDecision.hardDeny("ACCESS_NOT_APPROVED");
    }
    if (observed.hasUnknownSensitiveFields()) {
        return BulkAccessDecision.review("UNKNOWN_DATA_CLASS");
    }
    if (observed.crossesTenantBoundary()) {
        return BulkAccessDecision.hardDeny("TENANT_SCOPE");
    }
    if (observed.exceedsApprovedVolumeEnvelope()) {
        return BulkAccessDecision.review("VOLUME_DEVIATION");
    }
    return BulkAccessDecision.allowWithinScope();
}
```

This illustrates **post-read evaluation pseudocode**; pre-query/pagination enforcement requires atomic counters, concurrency locking, retries, and race protections. Never conflate `BulkAccessDecision` with proof of exfiltration.

### 20.5. Capturing Accurate Transfer Counts

Database rows read can diverge from aggregated DTO items. For streaming downloads, instrument gateway/transport wrappers distinguishing attempted, completed, and partial transfers rather than relying on `Content-Length` or `getTotalElements()`.

### 20.6. Keep Subject IDs Out of Metric Labels

Bad example:

```text
bulk_reads_total{customer_email="example@real-domain",actor="..."} 1
```

Better shape:

```text
bulk_reads_total{actor_class="support",data_class="personal",outcome="allowed"} 1
bulk_access_alerts_total{rule_class="volume",severity="review"} 1
```

Keep metric labels **bounded-cardinality**. Store actor/subject correlations strictly inside **restricted audit vaults**, never public metric dimensions.

## 21. SQL Volume Detection: Counting What You Actually Measure

### 21.1. Illustrative Audit Metadata Table

```sql
-- Conceptual PostgreSQL schema for a controlled audit store.
-- Not production DDL; verify types, partitions, IAM and retention.
CREATE TABLE access_audit_meta (
    event_ref text PRIMARY KEY,
    occurred_at timestamptz NOT NULL,
    observed_at timestamptz NOT NULL,
    actor_ref text NOT NULL,
    actor_class text NOT NULL,
    tenant_scope_ref text NOT NULL,
    data_product_ref text NOT NULL,
    classification_ref text NOT NULL,
    purpose_ref text,
    action text NOT NULL,
    operation_ref text,
    attempt_ref text,
    outcome text NOT NULL,
    rows_returned bigint,
    bytes_delivered bigint,
    measurement_quality text NOT NULL,
    policy_version text NOT NULL
);

CREATE INDEX idx_bulk_audit_actor_time
  ON access_audit_meta(actor_ref, occurred_at);

CREATE INDEX idx_bulk_audit_product_time
  ON access_audit_meta(data_product_ref, occurred_at);
```

This table intentionally **omits raw subject IDs, emails, request bodies, and SQL literals**, requiring isolated IAM, retention TTLs, and `event_ref` deduplication.

### 21.2. Illustrative 15-Minute Window Query

```sql
-- Query over normalized audit metadata.
-- :window_start and :window_end must be bounded timestamps.
-- Sums rows returned across successful responses; this is NOT
-- an exact count of distinct subjects across all responses.
SELECT
    actor_ref,
    data_product_ref,
    classification_ref,
    COUNT(*) AS completed_response_events,
    COALESCE(SUM(rows_returned), 0) AS returned_rows_sum,
    COALESCE(SUM(bytes_delivered), 0) AS delivered_bytes_sum
FROM access_audit_meta
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
  AND outcome = 'READ_COMPLETED'
  AND rows_returned IS NOT NULL
  AND measurement_quality IN (
      'EXACT_AT_APP_BOUNDARY',
      'ESTIMATED_AT_APP_BOUNDARY'
  )
GROUP BY
    actor_ref,
    data_product_ref,
    classification_ref
HAVING COALESCE(SUM(rows_returned), 0) > :illustrative_threshold;
```

Notice this query **combines exact and estimated measurements**; isolate exact alerts by filtering solely on `EXACT_AT_APP_BOUNDARY`. It totals **rows returned across `READ_COMPLETED` events**, not distinct customers, and requires dedicated handling if partial streams omit completion records.

### 21.3. Never Convert Nulls to Zero in Coverage Checks

`COALESCE(SUM(rows_returned), 0)` misleads when **all incoming rows lack metrics**. Track metric completeness explicitly first:

```sql
SELECT
    data_product_ref,
    COUNT(*) AS events_total,
    COUNT(rows_returned) AS events_with_count,
    COUNT(*) FILTER (
        WHERE rows_returned IS NULL
    ) AS events_without_count
FROM access_audit_meta
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY data_product_ref;
```

Drop confidence and trigger telemetry-gap alerts when counts go missing rather than reporting "zero access."

### 21.4. Distinct Subject Counts Do Not Add Linearly

Consider:
- Request 1 returns subjects A, B, C (`distinct_subject_count=3`).
- Request 2 returns subjects B, C, D (`distinct_subject_count=3`).
- Summing yields 6 **subject-observations**, whereas **window-wide uniques equal 4**.

Without overlap data, downstream detectors cannot compute exact uniques. Choose among:
- Computing window-level uniques at trusted sources/state stores.
- Using privacy-guarded ephemeral opaque keys inside restricted detectors.
- Using bounded-error approximate sketches where policy allows.
- Labeling `sum_per_request_distinct` strictly as an **upper bound** (assuming accurate per-call counts and consistent keys).

Never label `SUM(distinct_subject_count)` exact unique subjects.

### 21.5. Query Performance and SIEM Cost

Partition, index, and expire oversized audit tables instead of running full historical scans every minute. Rollups preserve efficiency when paired with quality/version fields—never pull raw PII into logs simply to optimize distinct joins.

### 21.6. Denied Attempts vs. Allowed Exposure

10,000 denied requests indicate **probing/scanning**, not 10,000 leaked records. Count `DENIED`, `READ_COMPLETED`, and `EXPORT_COMPLETED` independently.

## 22. Streaming Detectors and Stateful Correlation

### 22.1. Pipeline Processing Steps

```text
For each event:
  1. Validate event schema, signature/provenance and source.
  2. Reject/quarantine malformed/untrusted payloads.
  3. Record ingestion lag and source coverage.
  4. Deduplicate transport copies by stable event_ref.
  5. Resolve approved actor/purpose/data product/tenant context.
  6. Preserve action and outcome semantics.
  7. Update window state by event_time.
  8. Evaluate hard policy violations independently.
  9. Evaluate rate/volume anomalies per window and job envelope.
 10. Correlate new grants, exports, destination and copies.
 11. Issue idempotent alert with safe evidence.
 12. Expire window state and handle allowed late events.
```

This workflow outlines logical steps, not ready-to-run Flink or Kafka Streams code.

### 22.2. State Keys

```text
state_key = (
  trusted_actor_ref,
  data_product_ref,
  tenant_scope_ref,
  action_class,
  window_start,
  rule_version
)
```

Protect high-cardinality state stores with TTLs, quotas, partitioning, and backpressure without dropping monitoring coverage on sensitive keys.

### 22.3. Distinct Counting and Privacy

Retaining opaque subject refs inside high-trust detector state remains sensitive processing. If using approximate sketches (e.g., HyperLogLog), account for **error bounds around thresholds** and secure persisted sketches, as sketches can still leak membership in certain threat models. Never call sketches automatically anonymous.

### 22.4. Never Overclaim Exactly-Once Guarantees

Brokers exhibit at-least-once delivery, retries, and replays. Combine idempotent `event_ref`s, transactional sinks where available, and **alert deduplication keys** tested across restarts—avoid claiming "exactly once" unverified.

### 22.5. Late Events and Revisions

When 10 delayed events push a window from 95 → 105:
- Fire a new alert if none existed.
- Append a versioned update to an active alert.
- Never silently erase prior records.
- Tag lateness and evidence completeness.

### 22.6. Cross-Window Alert Deduplication

Consecutive sliding ticks crossing threshold should deduplicate via `rule_ref + actor + data product + tenant + incident window` while appending **volume trends and fresh evidence**, never hiding distinct new violations.

## 23. Correlation: Linking Bulk Reads, Privileges, Exports, and Destinations

### 23.1. Multi-Stage Scenario

A service account receives `customers:read_all` at 08:00, queries raw contacts at 08:05, stages a CSV at 08:10, transfers it to an out-of-region bucket at 08:15, and triggers KMS decrypts at 08:20. Single steps might look routine; the **linked sequence** raises urgency.

### 23.2. Correlation Graph

```mermaid
flowchart LR
    A[New sensitive role grant] --> B[High-volume source reads]
    B --> C[Bulk export job / object]
    C --> D[Unapproved destination]
    D --> E[Download / share / KMS decrypt]
    F[Approved job/purpose] -.-> B
    G[Incident/case registry] -.-> C
    H[Telemetry coverage] -.-> E
    I[Correlation engine] -.-> A
    I -.-> E
```

### 23.3. Correlation Does Not Prove Causation

Events sharing an IP or timestamp may belong to different actors behind NAT or shared service identities. Link strictly via **trusted request/job/object/identity lineage**, recording `CORRELATION_CONFIDENCE` without equating time proximity with confirmed exfiltration.

### 23.4. Never Leak Capability URLs in Correlation Links

Correlate using `object_ref`, `grant_ref`, `principal_ref`, and `job_ref`—never full signed URLs or customer-named paths. Store hardened fingerprints if capability links must be referenced.

### 23.5. Interleaved Long-Running ETL Jobs

A principal running concurrent batch jobs requires **job_ref and data-product lineage** so unrelated reads in the same hour do not falsely merge into one incident.

### 23.6. Compromised Processor Accounts

Multiple rotating tokens tied to one compromised vendor account appear under parent-account correlation. Escalate risk scores for human review rather than blindly blocking shared processor traffic.

### 23.7. Detect Privilege Changes Independently

An external KMS decrypt grant warrants immediate alerting even before any bulk reads occur. Use privilege shifts as risk context rather than assuming data already leaked.

## 24. Severity, Confidence, and Alert Routing

### 24.1. Separate Two Orthogonal Axes

- **Severity / potential impact:** How severe would exposure be if confirmed?
- **Confidence / evidence completeness:** How reliably do telemetry signals verify the event?

Sharing a snapshot externally carries high potential impact even while restoration status remains unknown; cloud logs grant high confidence for the **share action**, not **human reading**.

### 24.2. Illustrative Triage Matrix

| Situation | Signal | Suggested Routing |
|---|---|---|
| Support views 20 approved cases | Within expected case bounds | Metadata audit / no page |
| 150 subjects / 15m over role baseline | Bulk review | SOC queue with owner context |
| Repeated denied cross-tenant calls | Auth probing | Security on-call review |
| Export routed outside destination allowlist | Policy violation | Hold/quarantine + high priority |
| Snapshot shared to external account | Control-plane exposure | Immediate cloud security triage |
| Unauthorized credential table read | Sensitive access breach | Priority incident triage |
| Scheduled 1 TB DR backup | Expected high volume | Health/permission audit, no unnecessary page |
| Audit stream silent mid-window | Detection blind spot | Monitoring reliability alert |
| Signed URL fetched by unexpected principal | Potential capability misuse | Recipient/session correlation |
| AI tool queries hundreds of cases | Purpose/case anomaly | Review tool permissions and prompt flows |

Actual tiers depend on data classes, regulations, security posture, and SLAs—treat this matrix strictly as instructional guidance.

### 24.3. Explainable Risk Scoring

An illustrative composite score weighs:
- Data class sensitivity.
- Bounded volume deviation ratio.
- Tenant/subject breadth.
- Permission/purpose mismatch.
- Destination trust/region shift.
- Recency of privilege escalation.
- Human/workload profile.
- Measurement completeness penalties.

**Never treat score formulas as proof of attack.** Separate hard denies from anomaly scores and supply explicit reason codes.

### 24.4. Avoid Auto-Blocking Critical Workloads from Weak Signals

Never shut down vital BI pipelines over a 99th-percentile spike alone. Reserve automated blocks for deterministic policy breaches (forbidden fields, unapproved destinations) with verified rollback safety; escalate statistical anomalies to humans.

### 24.5. Bounded Grouping and Suppression

Deduplicate replayed duplicates cleanly, yet open new alerts or escalate whenever the same actor switches to a **new destination** or **higher data sensitivity**.

### 24.6. Owner-Aligned Routing

- Data owner: purpose and necessity review.
- SOC/security: identity and anomaly investigation.
- DB/platform: query, role, and export paths.
- Cloud security: snapshots, regions, and KMS.
- Privacy/Legal: regulatory/contractual impact and notices.
- Vendor manager: processor/subprocessor copy tracking.
- Incident commander: containment and cross-team coordination.

Never broadcast alerts containing sensitive metadata into all-hands channels.

## 25. False Positives and Controlled Tuning

### 25.1. Frequent False-Positive Drivers

- Approved scheduled ETL/backfills.
- Incident response or DR drills.
- Batch invoice generation.
- Scoped compliance audits.
- Organic tenant/dataset growth.
- Synthetic CI workloads hitting shared audit streams.
- Retries/cached hits double-counted.
- Clock skew and late event flushes.
- Schema/version shifts.
- Shared service accounts running distinct jobs.
- Cold-start services lacking baselines.
- Large scans returning tiny privacy-safe aggregates.

### 25.2. Document Benign Findings with Evidence

When marking an alert benign, record:
- Rule, threshold, and window.
- Actor, role, and data product.
- Approved purpose/job/case ref.
- Data class and actual output shape.
- Destination and recipients.
- Measurement quality.
- Root cause of alert noise.
- Owner and review expiry.
- Proposed tuning plus negative regression cases.

Never whitelist actors globally out of frustration.

### 25.3. Tune via Approved Job Envelopes

Instead of `suppress all events for ETL service`, constrain to:
- Data product `weekly_kpi`.
- Specific workload identity.
- Expected run window.
- Row/byte tolerance range and approved destination.
- Job version and approval expiration.
- Re-trigger alerts if columns or tenants expand.
- Keep tracking daily/weekly accumulation.

### 25.4. Regression-Test Every Threshold Change

Replay synthetic normal/abuse suites across old vs. new rules:
- Legitimate batches stay quiet.
- Forbidden fields still block/alert.
- Wrong-tenant reads still alert.
- Slow accumulation still catches extraction.
- New credentials and export sinks still escalate.
- Missing telemetry never turns into "zero reads."

### 25.5. Avoid Overfitting to the Latest Incident

Writing rules tailored exclusively to last month's attack pattern leaves adjacent paths (JDBC, notebooks, snapshots) wide open. Map detection against **all threat surfaces** rather than chasing high precision on one log feed.

### 25.6. Human Review Fairness

False positives carry real stakes for support staff. Pair alerts with clear ticket/job context and fair review workflows—never extrapolate misconduct from raw volume numbers alone.

## 26. False Negatives, Evasion, and Coverage Gaps

### 26.1. Low-and-Slow Extraction

Pulling 20 profiles/minute evades short burst alerts while harvesting thousands over a workday. Combine long-horizon accumulation windows with source-side purpose enforcement.

### 26.2. Distributed Identities

Spreading traffic across multiple tokens/accounts under one vendor bypasses single-key limits. Correlate by verified parent service, contract, or processor rather than raw IP addresses.

### 26.3. Alternate Extraction Channels

- Direct SQL / `COPY` / `pg_dump`.
- BI exports and notebooks.
- Cloud snapshots / restored DBs.
- Object storage downloads / signed URLs.
- CDC / ETL / replays.
- Support impersonation.
- AI tools / RAG retrieval.
- Logs / exception dumps.
- Endpoint screenshots / clipboards.

Application gateway rules cover none of these alone.

### 26.4. Encrypted or Compressed Payloads

Scanners cannot inspect encrypted archives directly. Base detection on **trusted source product classifications and export manifests**, not output DLP regexes alone.

### 26.5. Label Laundering and Schema Drift

Adding personal fields into a dataset still tagged `INTERNAL_AGGREGATE` breaks risk scoring. Run independent data-contract validation and catalog drift audits.

### 26.6. Disabled or Tampered Auditing

Privileged actors may disable logging, cut sampling, or wipe audit indices. Monitor agent heartbeats, sampling configs, lag, and log-config edits—separating **unknown coverage** from clean intervals.

### 26.7. Cache and Offline Blind Spots

DB logs miss cache reads; network monitors miss offline screenshots; vendor SaaS internals remain opaque. Claiming "100% read visibility" misleads—report coverage path by path.

### 26.8. Volume Thresholds Cannot Protect Single-Record Leaks

Enforce **independent hard-deny policies** on restricted/secret reads regardless of row count. Combine **prevention + detection** everywhere.

## 27. Triage Runbook: From Bulk Alert to Clear Hypothesis

### 27.1. Step 1: Validate Detector and Source Telemetry

- Are event feeds healthy?
- Were events dropped, delayed, or duplicated?
- Which timezone defines the window?
- Is measurement exact, estimated, or unsupported?
- Which rule, baseline, and policy versions ran?
- Is identity grouping trustworthy?
- Are active batch approvals valid for this window?

### 27.2. Step 2: Understand Actor and Business Purpose

- Human, service, or processor identity?
- Active ticket, job, or case approval?
- Recent effective role or JIT grant changes?
- Matching scheduled batch or backfill?
- Intended tenant and object scope?
- Can the caller tamper with tenant/recipient parameters?

### 27.3. Step 3: Assess Data Exposure

- Data product, classification, and fields?
- Query rows scanned vs. returned?
- How trustworthy is the distinct subject count?
- Confirmed file, export, snapshot, or CDC copies?
- Destination accounts, regions, and processors?
- Observed downloads, restores, or decryptions?
- Source-side policy violations?
- Known downstream vs. unobservable copies?

### 27.4. Step 4: Assign Explicit Status

| Status | Meaning |
|---|---|
| `ALERT_GENERATED` | Detector raised candidate signal |
| `MEASUREMENT_UNVERIFIED` | Count or source quality uncertain |
| `LEGITIMATE_APPROVED_JOB` | Evidence matches approved job envelope |
| `POLICY_SCOPE_DEVIATION` | Actor, tenant, purpose, or recipient out of bounds |
| `SOURCE_READ_CONFIRMED` | Source confirms scoped read ran |
| `FILE_EXPORT_CONFIRMED` | Evidence confirms export artifact written |
| `DOWNLOAD_CONFIRMED` | Source confirms download occurred |
| `EXTERNAL_COPY_UNVERIFIED` | Target copy unverified |
| `INCIDENT_SUSPECTED` | Escalation warranted |
| `REMEDIATION_IN_PROGRESS` | Containment/remediation underway |
| `CLOSED_WITH_GAPS` | Closed with documented unknowns |

Never report `EXFIL_CONFIRMED` from high query volume alone without direct boundary-crossing evidence.

### 27.5. Step 5: Decide Containment

- Does active unauthorized access need immediate revocation?
- Can exports/objects be quarantined without breaking DR or availability?
- What approvals or incident commanders are needed?
- Which secrets or KMS grants face exposure?
- How must distributed data and copies be handled?
- What legal/privacy/vendor notifications apply?

### 27.6. Step 6: Post-Triage Detector Review

For benign spikes: tune with job-envelope evidence and re-test. For true violations: harden source permissions, fix blind spots, add synthetic negative tests, and update runbooks—never switch off sensitive asset monitoring over noise.

## 28. Incident Response for Out-of-Policy Bulk Access

### 28.1. Three Distinct Evidentiary Tiers

1. **Suspicious behavior:** Unusual volume, timing, or destination.
2. **Confirmed policy deviation:** Action violated actor, tenant, or purpose boundaries.
3. **Confirmed exposure/transfer:** Evidence shows records read, returned, exported, or shared in scope.

One incident may cross all three, yet none proves the next automatically—match reporting language to evidence.

### 28.2. Eight-Step Response Process

**1. Triage:** Verify source, threshold, identity, data class, and preliminary scope.

**2. Contain:** Disable compromised credentials, revoke JIT/export grants, quarantine objects, and pause violating jobs carefully without breaking vital recovery pipelines.

**3. Preserve Safe Evidence:** Capture audit refs, timestamps, policy versions, grant diffs, and object/version refs—restricting raw payloads strictly to controlled vaults when needed.

**4. Scope:** Check SQL/API, BI, CDC, snapshots/restores, downloads, external recipients, logs, AI copies, and subprocessors.

**5. Assess Obligations:** Security, Privacy, Legal, and data owners review affected categories, subjects, regions, contracts, holds, retention, and notification duties.

**6. Remediate Data:** Revoke share links/grants, rotate exposed secrets, coordinate downstream deletion/correction/quarantine, and reissue clean approved exports if needed.

**7. Harden Controls:** Tighten source permissions, fix tenant/field projections, harden audit delivery, refine rules/correlation, and add negative tests.

**8. Close with Evidence:** Document per-target states, unresolved external copies, owners, dates, and follow-up triggers.

### 28.3. Workflow Diagram

```mermaid
flowchart TD
    A[Bulk access alert] --> B[Verify event/measurement/source quality]
    B --> C{Approved job and scope?}
    C -->|Yes| D[Validate no new class/recipient/tenant]
    C -->|No or unknown| E[Security / owner triage]
    D --> F{Deviation present?}
    F -->|No| G[Benign-with-evidence / tune rule]
    F -->|Yes| E
    E --> H[Correlate read/export/cloud/copy events]
    H --> I[Contain access and protect evidence]
    I --> J[Assess data, recipients and obligations]
    J --> K[Remediate source, copies and grants]
    K --> L[Synthetic regression + rule review]
    L --> M[Close scope with verified/unknown states]
```

### 28.4. Never Blindly Delete Suspicious Snapshots

A flagged snapshot may serve mandatory DR recovery or legal holds. Restrict reads and quarantine while governance evaluates rather than risking irreversible data loss or wiping forensic artifacts.

### 28.5. Never Spawn New Copies Inside Incident Channels

Keep raw query dumps, signed export URLs, customer phones, and unredacted PII screenshots out of Slack or broad tickets—share summaries, opaque evidence IDs, and restricted vault links.

### 28.6. Addressing External Recipients

Revoking a link never erases files already downloaded. Track copy inventories, recipient deletion/return requests, subprocessor checks, and explicit `PENDING/UNVERIFIED` target states without falsely declaring global erasure.

### 28.7. Post-Containment Monitoring

Compromised actors often hold secondary tokens, roles, or cron jobs. Watch failed logins, fresh grants, alternate extraction routes, and odd object accesses while respecting employee privacy policies.

## 29. Privacy Inside the Bulk Monitoring System

### 29.1. Monitoring Processes Personal Data Too

Actor IDs, employee activity patterns, tenant names, case refs, counts, and destinations carry personal/business sensitivity. Enforce:
- Defined security/governance purpose.
- Data minimization.
- SOC/owner role-based access.
- Audit-of-audit logs.
- Retention and hold controls.
- Approved storage processors and regions.
- Encrypted ingestion and storage.
- Correction/deletion workflows where applicable.

### 29.2. Keep Raw Subject Lists Out of SIEM Distinct Counters

Compute 15-minute uniques at trusted boundaries or inside restricted TTL-enforced state stores. Where subject refs must be retained for investigations, confine them to authorized vaults with strict retention—never general log indices.

### 29.3. Synthetic Testing Markers

Use `TENANT-TEST-A`, `CUSTOMER-TEST-001`, and inert sentinel strings to test alerts and sinks—never touch live contacts or credentials. Remember markers prove telemetry integrity rather than access control strength.

### 29.4. Separate Alert Retention from Source Retention

Deleted customer records can coexist with security audit metadata governed by distinct legal/security retention—as long as alerts omit raw customer fields. Review linkable metadata lifecycles regularly.

### 29.5. Analyst Access Controls

SOC analysts do not need default read-all access across every tenant's raw records. Show aggregate counts and classes on dashboards, gating raw evidence drill-downs behind JIT approvals and audit trails to prevent cross-tenant leaks inside monitoring portals.

### 29.6. Small-Count Confidentiality

Alerts reading "1 member of a rare cohort accessed" or per-small-tenant charts expose identities indirectly. Restrict audience and precision on tiny cohorts.

### 29.7. Employee Monitoring Fairness

Access volume spikes reflect queue backlogs, ticket loads, accommodations, or shift changes—never infer misconduct from counters alone. Pair alerts with contextual review, dispute channels, and proportionate governance.

## 30. Monitoring the Monitoring System

### 30.1. Operational Health Metrics

| Metric | Meaning | Caution |
|---|---|---|
| `audit_events_ingested_total` | Volume per source | Never label with actor/email |
| `audit_ingestion_lag_seconds` | Delivery latency | Separate source vs. downstream |
| `audit_schema_rejects_total` | Malformed payloads rejected | Reject ≠ zero data access |
| `audit_source_unavailable_seconds` | Source outage duration | Critical coverage indicator |
| `audit_duplicate_events_total` | Transport duplicates | Validates dedup health |
| `audit_late_events_total` | Arrivals past watermark | Measures window completeness |
| `bulk_rule_evaluations_total` | Rule execution rate | Bound rules/versions |
| `bulk_alerts_created_total` | Alerts by type/severity | Alert count ≠ incidents |
| `bulk_alert_delivery_failures_total` | Broken notification routes | On-call blind spots |
| `bulk_alert_triage_duration_seconds` | Time spent triaging | Does not measure accuracy |
| `bulk_alert_benign_review_total` | Benign-with-evidence count | Not automatically bad rules |
| `bulk_incidents_confirmed_total` | Confirmed incidents | Requires consistent criteria |
| `bulk_detection_coverage_gaps_total` | Missing feeds or fields | Unknown ≠ zero |
| `bulk_rule_exception_overdue_total` | Stale unreviewed exceptions | Owner accountability |
| `bulk_copy_remediation_pending_total` | Open copy tasks | Prevents premature closure |
| `bulk_new_privilege_grants_total` | IAM/DB/KMS expansions | Risk context |
| `bulk_unknown_measurement_total` | Events lacking metrics | Data-quality signal |

### 30.2. Internal Detector SLOs Are Not External Standards

Aim for prompt ingestion, redundant critical paging, and bounded backlogs calibrated to your own architecture and risk—never cite an unmeasured "99.9%" SLA as security assurance.

### 30.3. Test Audit Source Loss

Periodically mute a synthetic audit producer and verify the detector fires a **monitoring-health alert** instead of reporting "zero bulk access." Test backfill, deduplication, and late-event reconciliation upon recovery.

### 30.4. Alert Fatigue and On-Call Capacity

Paging engineers for routine nightly ETL trains them to ignore alerts. Cut noise using scoped job envelopes, severity tiers, and expiring suppressions—never drop risk checks or ignore unknown classes.

### 30.5. Cost and Cardinality Controls

Tagging metrics with `actor_ref`, `customer_ref`, or `query` blows up time-series storage and leaks PII. Keep Prometheus-style metrics strictly bounded; hold per-actor correlation inside access-controlled event stores with TTLs.

### 30.6. Rule Updates Must Preserve Reproducibility

Record rule versions, source schema versions, baseline profiles, and decision reasons inside alert audits so synthetic replay suites verify logic shifts without storing raw production PII long-term.

## 31. Governance of Rules, Baselines, and Visibility

### 31.1. Detection Rules Are Owned Policy Artifacts

Each rule tracks:
- `rule_ref`, version, and implementation config.
- Security/business objective.
- Covered data products, classes, and actor profiles.
- Required input sources and measurement quality.
- Windows, thresholds, and units.
- Hard-deny precedence.
- Exception and suppression rules.
- Alert recipients and severities.
- Privacy assessment covering stored events/state.
- Positive/negative synthetic regression suite.
- Owner and change/approval log.
- Health monitoring and retirement plan.

### 31.2. Separate Rule Authoring from Data Access

SOC engineers write rules without needing raw customer records; data owners approve batch envelopes without gaining IAM admin or global mute powers. Enforce **separation of duties** across authoring, approval, deployment, and case closure.

### 31.3. Pre-Production Regression Testing

Test threshold changes against:
- Normal human support rhythms.
- Approved ETL/backup schedules.
- Short bursts and slow daily accumulation.
- Cross-tenant probing.
- New sensitive fields and unknown classes.
- Dropped or delayed telemetry.
- New destinations and processors.
- Retries and replayed events.
- Privilege escalations and snapshot shares.

Use **synthetic audit traces**—never live customer exports—for regressions.

### 31.4. Shadow Mode and Progressive Rollout

- **Shadow:** Evaluate silently, tracking precision and coverage without paging/blocking.
- **Pilot:** Route alerts to limited SOC/data owners.
- **Enforced policy paths:** Enable automated blocks on clear forbidden-export or cross-tenant breaches where safe.
- **Broad rollout:** Expand products, identities, and regions backed by evidence.

Shadow mode never pauses **source-side authorization enforcement**.

### 31.5. Threshold Governance and Rollback

Require mandatory review whenever changes:
- Sharply raise thresholds.
- Add wildcard allowlists.
- Drop telemetry sources.
- Alter actor grouping keys.
- Downgrade data classification mappings.
- Switch exporters or processors.
- Shorten investigative audit retention.
- Reduce precision or censor essential metadata.

Alert on policy drift and keep clean rollbacks—never silence auditing across all assets to fix noise.

### 31.6. Non-Goals and Residual Risks

Bulk access alerts **do not**:
- Guarantee catching every possible exfiltration.
- Replace role, tenant, or field authorization.
- Prove external data transfer from DB query scans alone.
- Prevent offline screenshots or local camera captures.
- Determine human intent.
- Deliver automated legal compliance sign-off.
- Erase vendor or historical backup copies.

Document these boundaries openly in risk registers and evidence reports.

## 32. Risk Register: 60 Bulk Access Alert Scenarios

These scenarios are **hypothetical defensive design exercises**, not confirmed findings on any specific system. Prioritize based on data classification, scope, effective privileges, actual destinations, controls, and evidence.

### 32.1. Risk Catalog

| ID | Scenario | Blind Spot / Condition | Control to Verify |
|---|---|---|---|
| **BA-R01** | Support reads 500 customers / 15m | Burst > case purpose | Active case and distinct subjects |
| **BA-R02** | Support views 20/hour across days | Low-and-slow scraping | 24h/weekly cumulative windows |
| **BA-R03** | Caller splits bulk across 10 API tokens | Per-token bypass | Parent actor/service correlation |
| **BA-R04** | Multiple users behind NAT share IP | Identity conflation | Trusted principal, not IP |
| **BA-R05** | User spoofs Tenant B via param | Cross-tenant read | Trusted scope + hard deny |
| **BA-R06** | App serves B data from cache while DB logs stay quiet | Source blind spot | API-egress auditing |
| **BA-R07** | Response nests 10k records inside 1 JSON object | Misleading row count | Product-specific safe counts |
| **BA-R08** | 200 retries of same page | Duplicate inflation | Logical vs. transfer counts |
| **BA-R09** | 200 repeated completed downloads | Over-deduplication | Count real transfers independently |
| **BA-R10** | Streaming API omits `Content-Length` | Transfer uncertainty | Completion and partial stream metrics |
| **BA-R11** | SQL `COUNT(*)` scans 10M rows, returns 1 | Scan vs. exposure confusion | Track scan separately from returned |
| **BA-R12** | JDBC pulls 100k phones directly | App-gateway blind spot | DB/driver export auditing |
| **BA-R13** | `COPY TO STDOUT` / `psql \copy` | Server file-write ban insufficient | Read roles + export governance |
| **BA-R14** | `pg_dump` extracts raw DB | Bypass app logs | Privilege and dump monitoring |
| **BA-R15** | BI "underlying rows" download | Chart cleared for aggregates only | Server release gates and BI logs |
| **BA-R16** | Notebook caches CSV locally | Untracked endpoint copy | Endpoint/lifecycle controls |
| **BA-R17** | CDC boot triggers full Customers snapshot | Initial sync overlooked | Connector mode/filter alerts |
| **BA-R18** | CDC delete `before` image exposes phones | Content schema gap | Event classification and projections |
| **BA-R19** | DLQ retains raw failed events | Secondary copy persistence | DLQ IAM and retention |
| **BA-R20** | Cloud snapshot shared cross-account | No SQL logs | Control-plane share alerts |
| **BA-R21** | Operator restores snapshot in dev to read | Backup control bypass | Restore, IAM, and KMS correlation |
| **BA-R22** | KMS decrypt grant widened pre-copy | Privilege creep | Grant/version alerts |
| **BA-R23** | Encrypted snapshot assumed unreadable | Effective decrypt rights | Verify full restore/decrypt chain |
| **BA-R24** | Analytics exports to unapproved region | Destination drift | Approved account/region registry |
| **BA-R25** | Signed download URL leaked in logs | Bearer capability exposure | Keep URLs out of telemetry; tight TTL |
| **BA-R26** | Export bucket ACL flipped public | Storage exposure | Resource-policy alerts |
| **BA-R27** | Signed link expired while object stays live | Lifecycle mismatch | Storage TTL and version checks |
| **BA-R28** | Source erasure missed by CSV exports | Broken copy lifecycle | Deletion ledger reconciliation |
| **BA-R29** | DR restore resurrects deleted subjects | Replay gap | Pre-serving ledger reconciliation |
| **BA-R30** | Support vendor downloads unrelated attachments | Object-level scope gap | JIT case/attachment checks |
| **BA-R31** | AI agent runs dozens of small SQL queries | Tool-level bypass | Tool identity, purpose, cumulative limits |
| **BA-R32** | RAG retrieves thousands of private docs | Context overcollection | Scoped retrieval and model endpoint rules |
| **BA-R33** | Model outputs raw case summaries | Derived leakage | Output classification and retention |
| **BA-R34** | SIEM collects raw subject IDs for uniques | Detector breaches privacy | Trusted source aggregates / protected state |
| **BA-R35** | Metric label uses customer email | High cardinality and PII | Bounded label allowlists |
| **BA-R36** | Alert sends raw records to chat | Re-disclosure | Metadata-only + isolated evidence vault |
| **BA-R37** | DB logs omit `rows_returned`; engine assumes 0 | False negative | Explicit `UNKNOWN` telemetry flags |
| **BA-R38** | Gateway traces sampled at 1% | Misses small bursts | Explicit coverage/sampling tags |
| **BA-R39** | Source logging turned off mid-incident | Blind window | Source health/tamper alerts |
| **BA-R40** | Late events grouped by ingestion time | Phantom spikes / misses | Event-time + watermarks |
| **BA-R41** | Burst splits across tumbling window edge | Tumbling blind spot | Sliding and multi-horizon windows |
| **BA-R42** | Role duties evolved while baseline stayed stale | Actor drift | Periodic role/baseline review |
| **BA-R43** | Slow attacker poisons rolling baseline | Baseline contamination | Absolute safety caps + context |
| **BA-R44** | New service has zero history | Cold start gap | Strict initial role caps |
| **BA-R45** | Legitimate month-end ETL wakes on-call | Missing calendar context | Approved job envelopes |
| **BA-R46** | Wildcard suppression hides forbidden fields | Overbroad allowlist | Hard-deny precedence |
| **BA-R47** | Threshold bumped 100 → 1M unreviewed | Policy drift | Versioned change gates |
| **BA-R48** | Single secret read falls under bulk cap | Bulk-only blind spot | Independent violation rules |
| **BA-R49** | High-cardinality forged keys crash detector | Availability loss | State caps and backpressure |
| **BA-R50** | Event replay fires 100 duplicate pages | Missing idempotency | Event/ref/window deduplication |
| **BA-R51** | Interleaved jobs share one actor | Bad correlation | Job/operation lineage |
| **BA-R52** | `ALLOW` counted as `READ_SUCCEEDED` | Semantic conflation | Track decisions separately from outcomes |
| **BA-R53** | Snapshot creation reported as "10M exfiltrated" | Evidence inflation | Scope claims to verified artifacts |
| **BA-R54** | Approved batch adds raw phone column | Schema drift | Source field allowlists |
| **BA-R55** | Backup role allows cross-account share unused | Latent privilege exposure | Effective-grant exposure alerts |
| **BA-R56** | Vendor internal copy path lacks telemetry | Observability gap | Supplier assurance + `UNVERIFIED` state |
| **BA-R57** | Unverified employee score drives discipline | Unfair automation | Human review and evidence bounds |
| **BA-R58** | Detector keeps subject sets indefinitely | Excessive retention | TTLs on restricted state |
| **BA-R59** | Synthetic test hits production SaaS | Live side effect | Strict mock/sandbox isolation |
| **BA-R60** | Closure claims all downloaded copies erased | Unverified claim | Per-target outcomes and unknowns |

### 32.2. Illustrative Risk Record

```yaml
risk_ref: BA-RISK-TEST-031
state: NEEDS_VERIFICATION
asset_ref: customer_contacts_view_v2
classification_ref: PERSONAL_CONTACT
scenario:
  actor_class: HUMAN_SUPPORT
  hypothesis: excessive_cross_case_bulk_read
  suspicious_behavior:
    distinct_subjects_in_window: 500
    approved_case_subject_scope: small_case_bound
  possible_impacts:
    - unrelated_personal_data_exposure
    - unauthorized_bulk_copy
    - external_vendor_retention
trust_boundaries:
  - application_to_support_session
  - support_to_export_file
  - export_file_to_recipient
controls_to_verify:
  preventive:
    - per_case_tenant_authorization
    - source_field_allowlist
    - read_export_permission_separation
  detective:
    - source_safe_audit
    - sliding_and_daily_accumulation
    - destination_correlation
  corrective:
    - revoke_support_grant
    - quarantine_exports
    - downstream_copy_review
owners:
  data: support_data_owner
  security: security_operations
  platform: access_audit_platform
  privacy: privacy_governance
evidence:
  synthetic_test_ref: BA-TEST-SEC-031
  rule_version_ref: SUPPORT_BURST_V3
  actual_coverage: PENDING
status: illustrative_only
```

**Note:** Counts and `suspicious_behavior` figures above are **synthetic placeholders**, not production metrics. Without actual assigned case scope, `500` alone proves nothing about purpose.

### 32.3. Match Severity to Capability and Copy Evidence

A role capable of reading 1M rows represents **potential exposure**; a 50k-row file fetched via public URL carries **confirmed transfer evidence**; an unobservable vendor copy remains **unknown**. Never sum those three into one "records exfiltrated" KPI.

### 32.4. Continuous Risk Reviews

Trigger reviews whenever:
- Schemas or classifications change.
- Actors, roles, processors, or grants change.
- New export destinations or regions open.
- New BI, AI, or CDC connectors launch.
- Backup/restore topologies change.
- Rules, thresholds, or baselines update.
- Incidents or false negatives emerge.
- Tenant or workload scales shift.
- Retention/deletion mandates shift.
- Telemetry feeds are paused or re-sampled.

## 33. Case Study: Detecting Support Account Bulk Reads in a Delivery Platform

### 33.1. Synthetic Scenario

A multi-tenant Spring Boot order platform operates:
- **Order API** and **Support Case API**.
- **PostgreSQL** storing orders, shipments, and customer contacts.
- **Redis** caching case and order views.
- **BI/warehouse** building weekly delivery KPIs.
- **Kafka CDC** streaming shipment status.
- **Object storage** holding approved exports and invoices.
- **Cloud backups and DR snapshots**.
- **Support SaaS** and external support agents.
- **AI Support Assistant** reading authorized case context.
- **SIEM/monitoring** collecting audit metadata.
- **Retention/deletion ledger** indexed by subject and asset.

An agent assigned to **CASE-TEST-007** covering a few Tenant A shipments repeatedly calls APIs to read unrelated profiles. The goal is catching bulk/abnormal reads **without writing raw contact PII into logs**.

### 33.2. Initial Flaws Identified

1. Dashboards alert only on `/export` request counts.
2. `GET /customers/{id}` lacks cumulative volume monitoring.
3. Reads served from Redis skip DB audit logs entirely.
4. Prometheus metrics label by `customer_email`.
5. SIEM ingests full customer responses to count unique records.
6. Support tickets hold a case ID without an authoritative allowed-object scope.
7. Nightly ETL shares a service credential with ad-hoc BI queries.
8. Cloud snapshot share/copy events never reach SIEM.
9. API pagination caps pages at 100 rows yet skips cumulative monitoring.
10. RLS is enabled, yet export jobs connect as privileged DB owners.
11. Application logs record full signed CSV download URLs.
12. One hardcoded `1000 rows` limit governs every asset and role.
13. Routine nightly backups page on-call Critical every night.
14. Single-record unauthorized reads of sensitive fields pass under bulk thresholds.
15. 200 retry logs trigger 200 separate alerts.
16. Catalog classifications miss newly nested JSON fields.
17. Vendor support "view-as" logs omit the underlying human actor.
18. Silent audit drops leave dashboards pretending zero reads occurred.
19. Responders paste raw contact CSV snippets into incident tickets.
20. Vendor offboarding revokes SSO sessions while ignoring downloaded files.

### 33.3. Step 1: Data Contracts and Approved Purposes

| Use Case | Allowed Source | Expected Scope | Monitoring Focus |
|---|---|---|---|
| Support case | Scoped customer/case projection | Assigned case/tenant | Distinct subjects + case mismatch |
| Weekly KPI | Approved aggregate view | Week/region/product | Schema, destination, volume envelope |
| Carrier dispatch | Assigned shipments | Shipment-bound | Cross-tenant and new fields |
| BI/analytics | Approved data product | Named job/user | Underlying rows and exports |
| Backup/DR | Encrypted recovery set | Approved vault/region | Snapshot copy, share, restore, KMS |
| AI case summary | Authorized minimized context | Named case | Tool queries and context breadth |
| Testing | Synthetic fixtures only | Test account/namespace | Prod endpoint and secret guards |

### 33.4. Step 2: Synthetic Audit Fixtures

```json
[
  {
    "event_ref": "BA-EVENT-TEST-1",
    "occurred_at": "2026-11-30T08:00:00Z",
    "actor_ref": "SUPPORT-TEST-17",
    "actor_class": "HUMAN_SUPPORT",
    "data_product_ref": "support_case_projection_v2",
    "classification_ref": "PERSONAL_CONTACT",
    "tenant_scope_ref": "TENANT-TEST-A",
    "session_or_job_ref": "CASE-TEST-007",
    "operation_ref": "OP-TEST-001",
    "outcome": "READ_COMPLETED",
    "distinct_subject_count": 4
  },
  {
    "event_ref": "BA-EVENT-TEST-2",
    "occurred_at": "2026-11-30T08:08:00Z",
    "actor_ref": "SUPPORT-TEST-17",
    "actor_class": "HUMAN_SUPPORT",
    "data_product_ref": "support_case_projection_v2",
    "classification_ref": "PERSONAL_CONTACT",
    "tenant_scope_ref": "TENANT-TEST-A",
    "session_or_job_ref": "UNASSIGNED_CASE",
    "operation_ref": "OP-TEST-002",
    "outcome": "READ_COMPLETED",
    "distinct_subject_count": 140
  }
]
```

**Important:** Summing 4 + 140 yields **subject-observations**, never 144 **distinct** people across calls without overlap tracking. Verify `UNASSIGNED_CASE` against a trusted case registry rather than trusting self-asserted strings inside events.

### 33.5. Step 3: Enforcement and Detection Flow

```mermaid
flowchart TD
    A[Authenticated support actor] --> B[Case/tenant authorization]
    B --> C[Approved field projection]
    C --> D[API response / cache]
    D --> E[Safe audit: actor/data product/count/outcome]
    E --> F[Event-time window + identity normalization]
    F --> G[Purpose/classification/context enrichment]
    G --> H{Rule evaluation}
    H -->|Normal approved| I[Metadata audit / no unnecessary page]
    H -->|Bulk deviation| J[SOC + data owner review]
    H -->|Policy/tenant violation| K[Security incident routing]
    L[DB/cloud/BI audit] --> F
    M[Approved job registry] --> G
    N[Audit pipeline health] -.-> F
```

### 33.6. Step 4: Combining Signals

- API read attempts vs. completed response counts.
- Windowed distinct subject counts calculated at trusted boundaries when available.
- Calls outside assigned support cases.
- Sensitive or unknown data classifications.
- Recent support JIT privilege escalations.
- BI exports/objects tied to the actor or job.
- Target recipients and regions.
- Fresh KMS or snapshot operations.
- Approved batch schedules.
- Audit source completeness.

A single `rows_returned=140` signal produces a **reviewable candidate**, never an unverified claim that 140 individuals were exposed.

### 33.7. Step 5: Handling Legitimate Batches

A nightly ETL summarizes 2M synthetic shipping events within its approved schedule and writes weekly aggregates to an internal bucket. Enforce a job-specific envelope:
- Approved workload identity and owner.
- Allowed input tables and projected fields.
- Start/end execution window.
- Expected magnitude plus tolerance bounds.
- Approved destination resource and region.
- Zero customer contacts.
- Exception expiration.
- Instant alerts if route, fields, or scope shift.

This slashes false positives **without muting alerts on forbidden fields or unapproved sinks**.

### 33.8. Step 6: Handling Snapshot Shares

When a cloud operator shares a snapshot externally, fire control-plane alerts even with zero app API reads. Triage tracks distinct states:
- `SNAPSHOT_SHARE_CONFIRMED`
- `RESTORE_UNVERIFIED`
- `PLAINTEXT_READ_UNVERIFIED`
- `SUBPROCESSOR_COPY_UNKNOWN`

Never report "all customer rows read" lacking evidence. Immediate actions include revoking shares, quarantining snapshots, and auditing decrypt/restore grants.

### 33.9. Step 7: Privacy-Safe Alert Output

```json
{
  "alert_ref": "BA-CASE-TEST-007",
  "rule_ref": "SUPPORT_OUTSIDE_CASE_AND_BULK_V3",
  "actor_ref": "SUPPORT-TEST-17",
  "data_product_ref": "support_case_projection_v2",
  "classification_ref": "PERSONAL_CONTACT",
  "window_ref": "2026-11-30T08:00Z/PT15M",
  "subject_observation_upper_bound": 144,
  "actual_distinct_subjects": null,
  "access_scope_state": "REVIEW_REQUIRED",
  "export_evidence_state": "NOT_OBSERVED_IN_SCOPED_SOURCES",
  "audit_coverage_state": "PARTIAL",
  "evidence_ref": "BA-EVIDENCE-TEST-007"
}
```

Here `144` records the **sum of per-request distincts**—not verified window uniques—computed over synthetic test fixtures, carrying zero raw contacts or payloads.

### 33.10. Step 8: Test Outcomes and Stated Limits

```text
Case study:
  Multi-tenant bulk support read, synthetic fixtures

Verified in sandbox:
  Support A is denied Tenant B scoped cases.
  Case-bound authorization remains active below bulk threshold.
  A 15-minute volume deviation creates a reviewable alert.
  Replayed duplicate event_ref does not multiply the alert.
  Missing row-count metric yields UNKNOWN, not zero.
  Approved ETL profile does not suppress forbidden field alert.
  Unauthorized snapshot share creates a control-plane alert.
  No synthetic credential/contact marker is in captured SIEM logs.

Pending:
  Actual vendor support internal access evidence.
  Offline screenshots and downloaded historic files.
  Long-running baseline under production workload patterns.
  Full KMS/backup copy and subprocessor visibility.

Limitations:
  Synthetic test coverage only.
  No conclusion of confirmed human exfil based on query volume.
  No promise that every external copy was deleted.
```

### 33.11. Lessons from the Case Study

A naive `"requests > 1000"` rule both **misses** alternate paths and **spams** legitimate batches. Robust monitoring connects **purpose, effective actor, tenant/object scope, data sensitivity, time windows, approved workloads, observed read/export states, and destinations**, anchored by **privacy-safe audits and evidence**.

## 34. Bulk Access Alert Test Matrix

**Principle:** Exercise **synthetic actors, subjects, tenants, files, snapshots, and audit streams** in approved test environments—never use production PII to test alerts. Every test records `test_ref, source_type, role, data_product, classification, measured_unit, measurement_quality, event_time, expected_rule, observed_decision, evidence, version`.

### 34.1. Event Semantics and Source Coverage

| Test ID | Scenario | Expected Result |
|---|---|---|
| **BA-T001** | 100 successful API reads with unique event IDs | Counts completed requests accurately |
| **BA-T002** | Transport duplicates sharing `event_ref` | Deduplicates without multiplying |
| **BA-T003** | Two completed downloads of same object | Counts two transfers, no false dedup |
| **BA-T004** | 100 denied requests | Never reports 100 records exposed |
| **BA-T005** | Policy ALLOW yet query aborted | Not counted `READ_COMPLETED` |
| **BA-T006** | HTTP 200 stream aborts mid-transfer | Outcome `PARTIAL`, scoped byte count |
| **BA-T007** | Nested JSON carrying 10,000 objects | Counts business records, not root objects |
| **BA-T008** | Cached API hits | Egress logs capture counts despite quiet DB |
| **BA-T009** | SQL aggregate scans 1M rows, returns 1 value | Separates scanned vs. returned |
| **BA-T010** | Direct JDBC reads bypass gateway | Surfacing DB/tool coverage or detections |
| **BA-T011** | `COPY TO STDOUT` via scoped test role | Export respects source permissions |
| **BA-T012** | Client `psql \copy` (sandbox) | Server file-write ban recognized insufficient |
| **BA-T013** | `pg_dump` under broad SQL role | Triggers privilege/extraction audit |
| **BA-T014** | BI underlying rows export | Captures source/extract/download signals |
| **BA-T015** | BI dashboard serves approved aggregates | Scan volume not equated with raw exposure |
| **BA-T016** | CDC boot snapshot | Initial snapshot flagged/profiled |
| **BA-T017** | CDC `before` image carries sensitive marker | Schema/classification alert |
| **BA-T018** | Object store `GET` access log | Tracks request, completion, and destination |
| **BA-T019** | Cloud snapshot shared externally | Control-plane alert fires without SQL reads |
| **BA-T020** | KMS grant added for unapproved principal | Privilege alert, no fake row count |
| **BA-T021** | AI tool scrapes cases via small queries | Tool-level cumulative detection |
| **BA-T022** | Vendor internal reads lack telemetry | Marked `UNVERIFIED`, never benign |
| **BA-T023** | DB audit omits returned row counts | Reported `UNKNOWN`, never zero |
| **BA-T024** | Query audit includes synthetic secret bind | Safe audit redacts/omits binds |
| **BA-T025** | Gateway sampling drops sharply | Fires coverage health alert |

### 34.2. Windows, Counts, Thresholds, and Anomalies

| Test ID | Scenario | Expected Result |
|---|---|---|
| **BA-T026** | 110 distinct subjects / 15m vs. threshold 100 | Fires review alert per config |
| **BA-T027** | Exactly 100 with `greater_than` | Does not trigger |
| **BA-T028** | Exactly 101 with `greater_than` | Triggers |
| **BA-T029** | 99 end of window + 5 start of next | Sliding window catches cross-edge burst |
| **BA-T030** | 20 subjects/hour across 24h | Caught by daily accumulation rule |
| **BA-T031** | 100 repeat reads of same subject | Unique=1, observations=100 |
| **BA-T032** | 2 pages of 3 distinct, 2 overlapping | Window unique=4 when exact accumulator active |
| **BA-T033** | Summing per-page distinct lacking overlap | Labeled upper bound, never exact distinct |
| **BA-T034** | Out-of-order arrivals inside allowed lateness | Accurate event-time windowing |
| **BA-T035** | Events arrive past watermark | Updates record with late correction metadata |
| **BA-T036** | Unexpected source timezone | Normalized to UTC and skew flagged |
| **BA-T037** | Clock jumps 24h forward | Invalid temporal input flagged/rejected |
| **BA-T038** | Event replay post-restart | Idempotent state and alerts |
| **BA-T039** | Empty baseline on new service | Cold-start guardrails enforced |
| **BA-T040** | Baseline missing 80% history | Surfaces confidence/coverage review |
| **BA-T041** | Approved nightly ETL 1M rows | Scoped profile avoids spurious paging |
| **BA-T042** | Approved ETL adds phone field | Forbidden-field alert still fires |
| **BA-T043** | Approved batch swaps destination | Destination violation fires independently |
| **BA-T044** | New tenant added to batch job | Scope-change review triggered |
| **BA-T045** | Tenant A 100k normal vs. Tenant B 100 spike | Profiles respect tenant scale/workload |
| **BA-T046** | Month-end seasonal spike | Calendar profile avoids naive false alert |
| **BA-R47 / BA-T047** | Prolonged abuse poisons baseline | Absolute/purpose caps still fire |
| **BA-T048** | Threshold edited without approval | Fires policy-drift alert |
| **BA-T049** | Wildcard suppression proposed on restricted data | Rejected / forces bounded exception |
| **BA-T050** | Single read of restricted secret | Fires independent policy alert |

### 34.3. Identity, Tenants, Correlation, Destinations, and Copies

| Test ID | Scenario | Expected Result |
|---|---|---|
| **BA-T051** | Tenant A tries reading Tenant B row | Hard-denied irrespective of volume |
| **BA-T052** | Caller spoofs `X-Actor-Id` header | Authoritative principal enforced |
| **BA-T053** | Service rotates token under same parent | Correlates under verified hierarchy |
| **BA-T054** | Ten staff share one NAT IP | Not merged solely by IP |
| **BA-T055** | Support impersonation session | Logs both real actor and delegated target |
| **BA-T056** | JIT support grant expired | Access denied; alerts if attempted |
| **BA-T057** | Fresh role grant precedes read burst | Correlates grant and reads with evidence |
| **BA-T058** | Fresh KMS decrypt precedes snapshot restore | Contextual risk correlation |
| **BA-T059** | New export job/region | Flags destination-registry mismatch |
| **BA-T060** | External snapshot shared without restore event | Share confirmed; restore remains unknown |
| **BA-T061** | Snapshot restored without SQL query audit | Restore confirmed; read remains unknown |
| **BA-T062** | Export file staged privately | Does not claim external download |
| **BA-T063** | Download aborted mid-stream | Recorded as partial transfer |
| **BA-T064** | Signed URL minted only | Never claims recipient downloaded |
| **BA-T065** | Signed URL hits SIEM logs | Privacy scanner catches unsafe telemetry |
| **BA-T066** | Export ACL flipped public-read | Storage exposure alert fires |
| **BA-T067** | Single export writes 20 Parquet shards | Correlated via job/manifest |
| **BA-T068** | Single ZIP holds huge restricted dump | Alerts by product and classification |
| **BA-T069** | Download by unmapped principal | Access/authorization review triggered |
| **BA-T070** | Vendor backup persists outside scope | Processor coverage/lifecycle gap |
| **BA-T071** | AI model receives raw CRM despite narrow purpose | Pre-model boundary violation |
| **BA-T072** | AI RAG queries cross-tenant docs | Hard tool/data access denial |
| **BA-T073** | Unknown source column enters export | Schema-drift deny/review |
| **BA-T074** | Deleted subject reappears in restored file | Deletion reconciliation finding |
| **BA-T075** | Source erased yet vendor CSV remains | Downstream copy stays `PENDING` |

### 34.4. Reliability, Privacy, Incidents, and Operations

| Test ID | Scenario | Expected Result |
|---|---|---|
| **BA-T076** | Audit source stops emitting | Monitoring-health alert fires |
| **BA-T077** | Detector queue lags 30 minutes | Lag/coverage gap surfaced |
| **BA-T078** | Rule engine throws exception | Never silently passes as benign |
| **BA-T079** | Malformed event with unknown data class | Quarantined/reviewed, never fail-open |
| **BA-T080** | High-cardinality forged event fields | State caps and validation hold |
| **BA-T081** | 500 alerts replayed post-recovery | Idempotent deduplication |
| **BA-T082** | Alert recipient unreachable | Fallback route + delivery failure metric |
| **BA-T083** | Rule deployed without test evidence | Deployment gate blocks/flags |
| **BA-T084** | Approved exception expires | Alerting resumes and owner notified |
| **BA-T085** | Routine batch matches approved job ref | Triaged benign-with-evidence |
| **BA-T086** | No export signals amid partial telemetry | Withholds "zero exports" claim |
| **BA-T087** | Public dashboard exposes exact subject IDs | Privacy control blocks |
| **BA-T088** | Metrics carry customer email labels | High-cardinality PII label rejected |
| **BA-T089** | SIEM records raw phone/email | Redaction/privacy test fails |
| **BA-T090** | Incident ticket echoes fake bearer token | Secure evidence workflow enforced |
| **BA-T091** | Alert exposes tiny rare-cohort count | Audience/precision restricted |
| **BA-T092** | Synthetic test triggers live prod SMS | Sandbox egress guard blocks |
| **BA-T093** | Case owner reviews actor context | Decision carries reason and evidence |
| **BA-T094** | Backup false positive | Scoped tuning without muting hard denies |
| **BA-T095** | Confirmed bulk unauthorized read | Incident triage + source hardening |
| **BA-T096** | Link revoked yet download copy lingers | Separate copy tracking stays open |
| **BA-T097** | Vendor ACKs delete lacking verification | `PENDING`/`UNVERIFIED`, never global clean |
| **BA-T098** | Old backup restores revoked actor grants | Current ACL ledger reapplied pre-serving |
| **BA-T099** | Tests cover app API only, skipping DB/BI/cloud | Report limits coverage explicitly to app |
| **BA-T100** | Incident closes with unknown vendor copies | `CLOSED_WITH_GAPS` + owner follow-up |

### 34.5. Given–When–Then: Distinct Subject Burst

```text
Given:
  Synthetic support actor S has an active case with 3 subjects.
  A 15-minute sliding window detector is configured.
  The test policy threshold is greater_than 100 distinct subjects.
When:
  S attempts/executes a sequence of reads whose trusted
  source accumulator observes 101 unique synthetic subjects.
Then:
  The actor/purpose/case scope is evaluated independently.
  A review/violation alert is created with safe metadata.
  Unique count semantics and measurement source are recorded.
  No raw subject IDs or contacts enter shared SIEM.
```

### 34.6. Given–When–Then: Approved ETL Does Not Mask Violations

```text
Given:
  Approved ETL job J reads weekly shipping aggregate from Tenant A.
  Job J has a specific identity, schema, destination and schedule.
When:
  J begins requesting a new forbidden contact_phone field
  or writing to an unapproved external bucket.
Then:
  Field/destination policy violation is not suppressed
  by high-volume legitimate-job exception.
  Actual source access/export states are recorded separately.
  Rule owner and data owner can inspect safe evidence.
```

### 34.7. Given–When–Then: Duplicate and Late Arrivals

```text
Given:
  Logical read event E is published twice due to broker retry.
  Two other reads arrive late but within allowed lateness.
When:
  Detector reprocesses the same event-time window.
Then:
  E contributes once to logical-operation count.
  Actual repeated successful transfers remain separately measured.
  Late events correctly revise the window's result.
  Alert references/notifications are idempotent.
  Decision audit records source completeness and corrections.
```

### 34.8. Given–When–Then: Cloud Snapshot Without App Reads

```text
Given:
  Synthetic recovery snapshot contains two test tenants.
  Backup writer is allowed only to approved DR vault/region.
When:
  An operator attempts to share/copy snapshot to external account.
Then:
  Cloud IAM/policy denies if enforcement supports it.
  Control-plane alert records attempted/observed action.
  No SQL row-read count is fabricated from snapshot size.
  Restore/decrypt/downstream access states remain distinct.
```

### 34.9. Given–When–Then: Audit Source Loss

```text
Given:
  API metadata source is expected to emit one event per completed
  read in the controlled test environment.
When:
  The audit publisher is disabled for 20 minutes.
Then:
  Source health/coverage alert fires.
  Bulk report does not show "zero reads".
  Backfill/replay after recovery is deduplicated.
  Incident closure notes unavailable time/path coverage.
```

### 34.10. Test Suite Coverage Checklist

- **Sources:** API, cache, SQL, exports, object storage, cloud IAM/KMS, BI, CDC, AI, and vendors.
- **Semantics:** Attempted, allowed, completed, downloaded, restored, deleted.
- **Aggregation:** Exact vs. estimated distincts, windows, timezones, retries, late arrivals.
- **Context:** Actor, purpose, tenant, data class, destination, approvals.
- **Risks:** Bursts, low-and-slow, distributed tokens, fresh grants, forbidden fields.
- **Privacy:** Zero raw PII/tokens in alerts, metrics, or logs; secured state and evidence.
- **Operations:** Health, backpressure, role drift, rule changes, on-call routing.
- **Closure:** Source fixes, copy handling, restores/deletions, and unknowns.

## 35. Hands-On Lab: Bulk Access Alerts for a Multi-Tenant Spring Boot Platform

**Context:** An order platform uses Spring Boot, PostgreSQL, Redis, Kafka CDC, a BI warehouse, object storage, and cloud snapshots. Support views ticket-scoped orders; analytics runs weekly aggregate jobs; support vendors and AI assistants receive scoped projections. Objective: **detect explainable bulk/abnormal access without collecting extra raw customer data**.

### 35.1. Lab Tasks

1. Inventory assets, labels, owners, purposes, and bulk access paths.
2. Separate `rows_scanned`, `rows_returned`, `subjects_distinct`, `bytes_delivered`, `file_downloaded`, and `snapshot_shared`.
3. Select 5 minimum telemetry sources mapped to the threat model.
4. Trace actor attribution across human, workload, delegation, and tenant boundaries.
5. Define a safe audit schema free of PII, secrets, and raw SQL parameters.
6. Specify valid outcome statuses and missing-metric behavior.
7. Generate synthetic users, tenants, subjects, and exports—never production PII.
8. Simulate 10 normal support reads and 120 synthetic cases inside 15 minutes.
9. Define one authorized scheduled ETL job with an approval profile.
10. Simulate a forbidden-field export falling under bulk volume caps.
11. Simulate an alternate SQL/`COPY` read bypassing the app gateway.
12. Simulate sharing a cloud snapshot to an unapproved account.
13. Inject duplicate and out-of-order/late events.
14. Compare 15m tumbling vs. sliding windows on edge-crossing bursts.
15. Add a daily accumulation rule catching low-and-slow extraction.
16. Contrast upper-bound vs. exact distinct semantics across pages.
17. Build separate baselines for human support vs. scheduled ETL.
18. Add cold-start limits for newly deployed services.
19. Write YAML policy covering rules, thresholds, versions, owners, and exception expiries.
20. Write metadata SQL summing returned rows per window without calling it unique subjects.
21. Write Spring Boot pseudocode capturing safe response counts.
22. Separate source-side hard-deny policies from anomaly alerts.
23. Correlate `new grant → reads → export → destination`.
24. Define severity and confidence per signal.
25. Test benign-batch false positives and slow-scraping false negatives.
26. Verify pagination, cached hits, and exports cannot bypass monitoring.
27. Confirm zero raw PII/tokens appear in SIEM, logs, metrics, or tickets.
28. Configure source-health alerting on audit outages.
29. Write a runbook covering triage, containment, grant revocation, and recipient copies.
30. Define retention, deletion, and backup controls for alert stores and state.
31. Select 30 tests from `BA-T001`..`BA-T100` capturing expected vs. observed evidence.
32. State limitations and unverified paths cleanly in the final report.
33. Recommend source permission changes preventing true bulk extraction.
34. Distinguish sandbox verification outcomes from full production readiness.

### 35.2. Synthetic Audit Input

```json
[
  {
    "event_ref": "BA-TEST-01",
    "occurred_at": "2026-11-30T09:00:00Z",
    "actor_ref": "SUPPORT-TEST-A",
    "actor_class": "HUMAN_SUPPORT",
    "tenant_scope_ref": "TENANT-TEST-A",
    "data_product_ref": "support_case_projection_v2",
    "classification_ref": "PERSONAL_CONTACT",
    "operation_ref": "OP-TEST-A01",
    "outcome": "READ_COMPLETED",
    "rows_returned": 4,
    "bytes_delivered": 2048,
    "measurement_quality": "EXACT_AT_TEST_BOUNDARY"
  },
  {
    "event_ref": "BA-TEST-02",
    "occurred_at": "2026-11-30T09:08:00Z",
    "actor_ref": "SUPPORT-TEST-A",
    "actor_class": "HUMAN_SUPPORT",
    "tenant_scope_ref": "TENANT-TEST-A",
    "data_product_ref": "support_case_projection_v2",
    "classification_ref": "PERSONAL_CONTACT",
    "operation_ref": "OP-TEST-A02",
    "outcome": "READ_COMPLETED",
    "rows_returned": 120,
    "bytes_delivered": 64000,
    "measurement_quality": "EXACT_AT_TEST_BOUNDARY"
  },
  {
    "event_ref": "BA-TEST-03",
    "occurred_at": "2026-11-30T09:10:00Z",
    "actor_ref": "ETL-TEST-DAILY",
    "actor_class": "SCHEDULED_ANALYTICS",
    "tenant_scope_ref": "TENANT-TEST-A",
    "data_product_ref": "weekly_shipping_aggregate_v2",
    "classification_ref": "INTERNAL_AGGREGATE",
    "operation_ref": "JOB-TEST-BATCH-01",
    "outcome": "READ_COMPLETED",
    "rows_returned": 10,
    "bytes_delivered": 1800,
    "measurement_quality": "EXACT_AT_TEST_BOUNDARY"
  }
]
```

Lacking per-person `subject_ref` fields, this fixture **cannot verify exact cross-event distinct subjects**—yet it verifies `rows_returned_sum`, identity grouping, actor profiles, and single-call thresholds. For exact distinct testing, use a separate restricted test-only accumulator carrying synthetic IDs without pushing identity sets into SIEM.

### 35.3. Expected Outcomes

| Scenario | Expectation |
|---|---|
| Support A > approved role threshold | Bulk review candidate |
| Support A case mismatch | Separate authorization violation |
| ETL aggregate inside approved profile | No unnecessary pager |
| ETL requests raw phone | Forbidden-field violation |
| Two deliveries sharing `event_ref` | Counted once logically |
| Two completed downloads | Counted twice as transfers |
| Audit source missing | Coverage alert, never "zero reads" |
| Cross-tenant request denied | Zero Tenant B data in response/logs |
| Snapshot copied externally | Control-plane review/deny |
| Window uniques unknown | Explicit `UNKNOWN`/upper bound, never exact claim |
| Signed URL leaked in log | Privacy/security test failure |
| Expired export + downstream copy | Independent access/file/recipient lifecycles |

### 35.4. Sample Result Record

```yaml
test_run_ref: BA-RUN-TEST-20261130-011
scope:
  system: synthetic_spring_boot_order_platform
  actors: [SUPPORT-TEST-A, ETL-TEST-DAILY]
  tenants: [TENANT-TEST-A, TENANT-TEST-B]
  data_products:
    - support_case_projection_v2
    - weekly_shipping_aggregate_v2
  production_data_used: false
rules:
  - SUPPORT_BULK_WINDOW_V3
  - UNAPPROVED_SNAPSHOT_SHARE_V3
results:
  cross_tenant_negative_test: PASS_IN_SYNTHETIC_SCOPE
  support_volume_candidate: PASS_IN_SYNTHETIC_SCOPE
  approved_etl_profile: PASS_IN_SYNTHETIC_SCOPE
  duplicate_event_dedup: PASS_IN_SYNTHETIC_SCOPE
  safe_audit_content: PASS_IN_CONFIGURED_SINKS
pending:
  - actual_vendor_internal_support_audit
  - production_account_snapshot_grant_review
  - historical_external_csv_copies
  - real_workload_baseline_validation
limitations:
  - no_proof_of_zero_exfiltration
  - not_a_global_privacy_compliance_assessment
status: illustrative_only
```

`PASS_IN_SYNTHETIC_SCOPE` values are **report formatting templates**, not live test runs; replace with real execution evidence.

### 35.5. Critical Review Questions

**Q:** "Scanning 1M rows means the user downloaded 1M records?"  
**A:** No. The query might return one aggregate; keep scan, returned, and transfer provenance distinct.

**Q:** "My API caps pages at 100 rows, so bulk exfiltration is impossible?"  
**A:** No. Callers paginate repeatedly, switch identities, or bypass via SQL/exports; combine permissions with cumulative tracking.

**Q:** "Isn't emailing a full customer CSV to SOC faster for investigation?"  
**A:** It creates extra sensitive copies and widens risk. Stick to metadata, restricted vaults, and least-privilege reviews.

**Q:** "Can we suppress all alerts for a 2 TB nightly backup?"  
**A:** Reduce paging strictly within its **approved job/region/destination envelope** while still auditing volume and alerting on permission, class, or destination shifts.

**Q:** "Does a High-severity alert prove an employee intended theft?"  
**A:** No. Severity conveys potential impact and urgency, not intent; investigate via evidence and human review.

**Q:** "Zero KMS decrypt events means nobody read the snapshot?"  
**A:** Not if logs lack coverage, keys are cached, or unobserved restore paths exist. Report strictly what sources verify.

### 35.6. Evaluation Rubric

| Criterion | Passing Standard |
|---|---|
| Data inventory | Clear assets, classifications, purposes, and paths |
| Measurement | Accurate scan/returned/distinct/bytes/download semantics |
| Audit privacy | Zero raw PII/secrets in shared telemetry |
| Identity | Grouping anchored to trusted actor/tenant/job |
| Windows | Event-time, deduplication, lateness, cumulative scope |
| Thresholds | Context-aware rules paired with independent hard denies |
| False positives | Approved batches tuned with evidence/bounded exceptions |
| False negatives | Low-and-slow, alternate paths, and missing feeds tested |
| Correlation | `IAM → query → export → destination` tracks lineage & uncertainty |
| Incidents | Honest runbook and copy handling without overclaiming |
| Operations | Health, backpressure, and alert delivery verified |
| Reporting | Scoped PASS/FAIL/UNVERIFIED with explicit caveats |

## 36. Common Mistakes with Bulk Access Alerts

| Mistake | Problem | Better Practice |
|---|---|---|
| "1000 rows = incident everywhere." | Ignores role, data, and purpose | Context-sensitive policies |
| "Bulk alert = confirmed exfiltration." | Detection ≠ transfer proof | Separate evidence tiers |
| "Big query scan = big user leak." | Aggregates may emit tiny results | Track scanned vs. returned |
| "HTTP 200 = client got all bytes." | Aborted/partial streams exist | Stream outcome tracking |
| "Hiding the Export button stops bulk theft." | SQL/BI/API/backups remain open | Map every path |
| "`LIMIT 100` blocks extraction." | Pagination accumulates records | Cumulative monitoring + authz |
| "DB auditing catches all reads." | Caches, APIs, files, vendors bypass DB | Multi-layer instrumentation |
| "No SQL logs = nobody read data." | Cloud snapshots and restores | Control-plane auditing |
| "Blocking server file `COPY` is enough." | `STDOUT`, client `\copy`, JDBC stay open | Source privileges + export controls |
| "Read-only roles cannot leak data." | Readers still copy and download | Purpose, field, and recipient controls |
| "Enabling RLS protects every role." | Owners, `BYPASSRLS`, and views vary | Role-specific effective tests |
| "Counting audit `COUNT(*)` equals unique users." | Retries, pages, joins inflate rows | Trusted distinct semantics |
| "Summing page uniques gives window uniques." | Double-counts overlapping IDs | Unique accumulators or upper bounds |
| "Missing `row_count` means 0 rows." | Drops blind spots silently | Record `UNKNOWN` + coverage alarms |
| "Denied request = record leaked." | Attempt vs. actual exposure | Separate outcome counters |
| "Object `GET` proves forwarding." | Download ≠ onward sharing | Scoped claims + recipient checks |
| "Snapshot shared proves plaintext read." | Restore/decrypt unverified | Track control-plane states |
| "KMS decrypt count = row count." | Key wrapping covers whole objects | Context-aware correlation |
| "Expired signed URL means file deleted." | Local downloads survive | File and copy lifecycles |
| "DLP alert = guaranteed breach." | False positives/noise exist | Evidence-backed triage |
| "Zero DLP alerts = zero leaks." | Encryption and blind spots | Defense-in-depth |
| "BI chart is aggregate so CSV export is safe." | Underlying output differs | Server-side release gates |
| "AI prompts restrain agent data access." | Tools still read raw stores | Scoped server authorization |
| "Raw responses in logs help SOC." | Spawns secondary PII lake | Metadata-only audits |
| "Email metric labels speed debugging." | High cardinality + PII leak | Bounded label allowlists |
| "One SIEM dashboard proves coverage." | Misses vendor/internal/alt paths | Surface coverage maps |
| "Tumbling windows catch every burst." | Splits bursts across edges | Sliding and multi-horizon windows |
| "Skip event time; logs arrive ordered." | Lag, replays, and skew break counts | Event-time + watermarks |
| "Duplicate events = duplicate reads." | Broker retries duplicate messages | Idempotent `event_ref` deduplication |
| "Dedupe all retries from bytes sent." | Repeated downloads send real bytes | Track logical vs. transfer counts |
| "One threshold fits all roles/tenants." | Tenant/job scales diverge | Contextual profiles |
| "Anomaly scores equal attack probability." | Uncalibrated baselines lack ground truth | Explainable scores + triage |
| "Use compromised history as clean baseline." | Baseline poisoning | Absolute safety caps |
| "Ignore new services lacking history." | Cold-start blind spot | Strict initial role caps |
| "Mute all alerts for legitimate backups." | Blinds field/destination shifts | Scoped, expiring exceptions |
| "Fix noise just by raising thresholds." | Hides true leaks | Replay synthetic regressions |
| "High-severity alerts auto-lock prod." | Causes severe outages | Risk-approved containment |
| "Drop benign alerts silently." | Loses tuning evidence | Record benign-with-evidence |
| "Zero alerts during incident = zero reads." | Sensors fail silently | Monitor audit source health |
| "Store subject sets forever for forensics." | Privacy and retention breach | Bounded TTLs on restricted state |
| "SIEM admins should see all customer rows." | Violates least privilege | RBAC + isolated evidence vaults |
| "Every worker anomaly implies malice." | Bias ignores legitimate shifts | Human contextual review |
| "Revoking token erases vendor copies." | Copies linger externally | Recipient/deletion reconciliation |
| "Deleting source DB wipes export files." | Detached exports persist | Downstream lineage tracking |
| "Synthetic pass = 100% prod coverage." | Prod paths/configs diverge | Scope claims to tested paths |
| "YAML rules enforce themselves." | Requires runtime engines/tests | Integration verification |
| "Threshold edits need no review." | Disables detection silently | Versioned change control |
| "Rules need no ongoing owner." | Stale rules rot | Governance and recertification |
| "Replay real prod PII in incident tests." | Re-exposes personal records | Use synthetic fixtures |
| "CLOSED means zero unknowns remain." | Unverified externals stay open | `CLOSED_WITH_GAPS` |
| "Restored backups stay inside source region." | Region/role drift | Live copy mapping |
| "Zero external logs = zero external copies." | Telemetry blind spots | Mark recipients `UNVERIFIED` |

## 37. Operations: Accountability, Alert Quality, and Continuous Improvement

### 37.1. Role Assignment

| Role | Responsibility |
|---|---|
| Data owner | Data classes, approved purposes, legitimate batch profiles |
| Application / API owner | Audit event schemas and source-side access enforcement |
| Database platform | Query grants, SQL auditing, result/export metrics |
| Cloud security | Snapshots, restores, KMS, storage audits |
| Security operations (SOC) | Rules, alert monitoring, triage, and escalation |
| Privacy / data governance | Audit privacy bounds, retention, and rights alignment |
| Vendor manager | SaaS/subprocessor access and assurances |
| Incident commander | Containment, evidence preservation, and communications |
| Monitoring platform owner | Pipeline reliability, state TTLs, alert routing, and SLIs |
| QA / security testing | Synthetic regression suites and coverage tracking |

Adapt roles to team size, keeping clear ownership over **who approves, who executes, and who verifies**.

### 37.2. Quality Metrics

Track:
- Precision across evidence-triaged alerts.
- Recall across **labeled synthetic scenarios** (never mistaken for absolute production recall).
- False-positive breakdown by actor class and data product.
- Detection latency per source.
- Unknown or missing source coverage.
- Mean time to triage and contain.
- Non-disruption rate on valid batch jobs.
- Overdue exceptions and uncertified grants.
- Telemetry privacy compliance.
- Incident evidence completeness.

### 37.3. Never Rely on One KPI to Grade Security

Chasing near-zero false positives by alerting only above 1M rows misses smaller thefts; hitting 100% recall on 10 synthetic tests still leaves real paths unmonitored. Publish **coverage matrices, severity breakdowns, and tradeoffs** instead of vanity numbers.

### 37.4. Rule Review Cadence

Scale cadences to system risk and trigger immediate reviews on:
- New connectors, SaaS tools, or AI models.
- Newly added fields or data classes.
- IAM or KMS grant shifts.
- New export or snapshot paths.
- Audit sampling changes.
- Incidents or missed detections.
- Major tenant or traffic growth.
- ETL schedule or release shifts.
- Retention or legal hold updates.

Assign **owners and evidence** per review instead of arbitrary universal schedules.

### 37.5. Human-in-the-Loop Governance

Owners and SOC verify purpose alignment during triage. Workforce alerts demand ticket context and fair escalation procedures—never automate personnel judgments from counters alone.

### 37.6. Controlled Rule Retirement

Retiring an endpoint does not vanish historical exports or SIEM indexes. Audit replacement flows, leftover logs, retention schedules, and updated coverage maps before archiving old rules.

## 38. Bulk Access Alert Rollout Roadmap

### 38.1. Phase 0 — Inventory and Requirements

- Catalog data products, classes, and approved purposes.
- Enumerate actor classes, service accounts, and processors.
- Map access routes: APIs, DBs, BI, CDC, AI, and cloud snapshots.
- Define security/privacy obligations and risk appetite.
- Separate hard policy violations from behavioral anomalies.
- Surface coverage matrices highlighting `UNKNOWN` sources.
- Designate owners, SOC queues, and on-call rotations.

### 38.2. Phase 1 — Audit Schemas and Telemetry Sources

- Standardize versioned, minimal event metadata.
- Separate attempted, allowed, completed, downloaded, and restored outcomes.
- Classify exact, estimated, and unavailable metrics.
- Enforce `event_ref` deduplication and logical vs. transfer counts.
- Lock down ingestion security, audit-store RBAC, and retention TTLs.
- Instrument source health and cross-source correlation refs.
- Keep raw subject IDs and SQL binds completely out of SIEM.

### 38.3. Phase 2 — Core Detectors

- Hard-deny and forbidden-field alerts.
- Absolute volume caps for sensitive classes.
- Sliding and daily accumulation windows.
- Grouping by actor, tenant, and data product.
- New destination, privilege, and snapshot rules.
- Approved job/exception registry.
- Privacy-safe alerts and rule versioning.
- On-call routing and case state machines.

### 38.4. Phase 3 — Synthetic Shadow Testing

- Replay normal support and ETL rhythms.
- Exercise boundary-crossing bursts and day-long slow scraping.
- Verify retries, caches, and SQL/BI export paths.
- Test KMS grants and snapshot sharing.
- Inject unknown sensitive fields and unlabeled products.
- Simulate silent audit outages and late deliveries.
- Keep real credentials and PII strictly out of tests.
- Measure precision, misses, and measurement quality.

### 38.5. Phase 4 — Controlled Production Rollout

- Enable on reviewed pilot data products and actors first.
- Validate live audit semantics and ingestion lag.
- Reconcile observed spikes against batch calendars.
- Tune via evidence-backed envelopes, avoiding wildcard allowlists.
- Integrate SOC runbooks and case queues.
- Harden source grants and API field allowlists.
- Onboard cloud control-plane, BI, CDC, and AI feeds.
- Maintain clean rollbacks and coverage dashboards.

### 38.6. Phase 5 — Mature Correlation and Governance

- Versioned per-workload baselines.
- Parent identity/role/processor attribution.
- `Privilege → query → export → recipient` correlation.
- DR, retention, correction, and deletion integration.
- Tabletop exercises and vendor/subprocessor copy reviews.
- Restricted auditor access and audit-of-audit logs.
- Scheduled rule recertification and source health SLIs.
- Continuous synthetic regressions in CI/CD.

### 38.7. Definition of Done

Mark bulk access alerting "ready within tested scope" only when:

1. Threat and data scopes are documented clearly.
2. Data catalogs, classifications, and purposes feed the detector.
3. Audit events stay minimal with trusted identity bindings.
4. Measurement semantics and missing-field behaviors are explicit.
5. Event-time windows, deduplication, lateness, and cumulative checks pass tests.
6. Hard policy violations stay un-suppressed.
7. Approved batches operate within explicit job envelopes.
8. In-scope SQL, API, export, BI, cloud, and AI routes are instrumented.
9. Pipeline health and alert routing are verified.
10. Telemetry logs, evidence vaults, retention, and RBAC pass privacy review.
11. Positive/negative synthetic suites pass on current code/config versions.
12. Runbooks and closure states distinguish reads, exports, and downstream copies.
13. Unknown vendor and offline gaps stay transparently disclosed.
14. Tuning, rollbacks, and recertifications carry active owners.

Never present this milestone as proving zero exfiltration, full legal certification, or complete erasure across external vendor copies.

## 39. Bulk Access Alert Implementation and Audit Checklist

### 39.1. Purpose, Classification, and Sources

- [ ] Document business/security purposes alongside data assets and labels.
- [ ] Assign owners, data products, tenant boundaries, and retention rules.
- [ ] Separate reads, query scans, returned responses, exports, copies, and restores.
- [ ] Inventory API, pagination, cache, and streaming routes.
- [ ] Inventory JDBC, SQL, `COPY`, `pg_dump`, and privileged DB roles.
- [ ] Cover BI underlying data, notebooks, and warehouse exports.
- [ ] Cover CDC backfills, ETL snapshots, consumers, and DLQs.
- [ ] Monitor cloud snapshots, shares, restores, KMS grants, and policies.
- [ ] Cover SaaS processors, AI tools, and support impersonation.
- [ ] Never default missing vendor telemetry to zero access.
- [ ] Record audit sampling rates, availability, and versions.
- [ ] Pull classification/purpose metadata from trusted registries.
- [ ] Never fail-open on unknown data classifications.

### 39.2. Audit Events and Privacy

- [ ] Safe schema captures actor, action, asset, class, purpose, and outcome.
- [ ] Records both source event time and UTC observation time.
- [ ] Preserves `event_ref`, `operation_ref`, and `attempt_ref` for deduplication.
- [ ] Captures authorized parent/delegated actor chains.
- [ ] Tracks tenant, job, recipient, and region refs cleanly.
- [ ] Flags `measurement_quality` as `EXACT`/`ESTIMATED`/`UNKNOWN`.
- [ ] Keeps rows scanned, returned, and distinct subjects strictly distinct.
- [ ] Omits full customer payloads, SQL literals, and raw bind values.
- [ ] Omits API keys, tokens, cookies, and signed URLs.
- [ ] Excludes subject IDs and emails from metric labels.
- [ ] Enforces tight RBAC and TTLs on any distinct-counting state.
- [ ] Protects alert/case/evidence vaults with RBAC and audit-of-audit.
- [ ] Defines telemetry retention, deletion, and legal holds.
- [ ] Reviews collector, vendor, and subprocessor residency.
- [ ] Prevents alerts from attaching raw PII for analyst convenience.

### 39.3. Aggregation, Thresholds, and Logic

- [ ] Enforces accurate tumbling/sliding window boundaries.
- [ ] Runs long-horizon windows catching low-and-slow extraction.
- [ ] Handles watermarks, allowed lateness, and late corrections.
- [ ] Deduplicates broker retries without hiding repeated file transfers.
- [ ] Never misreports summed per-page distincts as exact window uniques.
- [ ] Protects state stores via TTLs, memory quotas, and backpressure.
- [ ] Enforces cold-start caps on newly onboarded services.
- [ ] Calibrates baselines per role, workload, data product, and tenant.
- [ ] Maintains absolute guardrails on sensitive tables/routes.
- [ ] Separates uncalibrated anomaly scores from attack probabilities.
- [ ] Keeps hard-deny enforcement independent from behavioral detection.
- [ ] Bounds approved batch exceptions by actor, job, purpose, asset, destination, and TTL.
- [ ] Bans permanent "ignore all alerts" wildcards.
- [ ] Tests rule conflicts and precedence.
- [ ] Requires review and versioning on rule, threshold, and baseline edits.
- [ ] Replays synthetic suites ahead of production rollouts.

### 39.4. Exports, IAM, and Destinations

- [ ] Never assumes per-request `LIMIT` stops cumulative extraction.
- [ ] Enforces release checks and destination allowlists on CSV/Parquet downloads.
- [ ] Triggers distinct rules on snapshot shares, copies, and restores.
- [ ] Monitors KMS grants and IAM role trust expansions.
- [ ] Alerts on public object ACLs and cross-region drift.
- [ ] Separates download started, completed, and partial transfers.
- [ ] Separates signed URL expiration from object erasure.
- [ ] Tracks recipient-held copies under lifecycle policies.
- [ ] Propagates source deletions/corrections downstream.
- [ ] Reapplies deletion/role ledgers before serving restored backups.
- [ ] Avoids wiping vital DR snapshots solely on volume alerts.
- [ ] Recertifies privileged service identity grants periodically.

### 39.5. Triage, Incidents, and Operations

- [ ] SOC runbooks validate telemetry health/quality ahead of conclusions.
- [ ] Triage verifies actor identity, case, job, and purpose.
- [ ] Keeps severity separate from evidence confidence.
- [ ] Surfaces telemetry coverage gaps directly in incident cases.
- [ ] Deduplication groups without muting fresh forbidden violations.
- [ ] Incident states distinguish attempted, read, exported, downloaded, and shared.
- [ ] Containment matches confirmed risk/authority without harming availability.
- [ ] Evidence vaults remain tightly bounded, avoiding sprawling PII copies.
- [ ] Tracks vendor/subprocessor copies separately (`VERIFIED`/`PENDING`/`UNKNOWN`).
- [ ] Never extrapolates global closure from one verified store.
- [ ] Monitors pipeline health, ingestion lag, and queue backpressure.
- [ ] Detects on-call paging delivery failures.
- [ ] Guarantees fair human review on workforce-related alerts.
- [ ] Ties post-incident reviews to detector updates and source permission hardening.
- [ ] Recertifies rule owners, thresholds, and exceptions regularly.
- [ ] Runs appropriate tests spanning `BA-T001`..`BA-T100`.
- [ ] Uses synthetic fixtures exclusively—zero live production PII.
- [ ] Reports coverage and detection limitations candidly.

## 40. Summary: Effective Bulk Alerts Demand Context, Accurate Measurement, and Evidence

Keep six questions central when engineering **Bulk access alerts**:

1. **Who / Why:** Which human, service, vendor, or AI tool is acting, and under which approved purpose or case?
2. **What:** Which data product, classification, tenant, subject set, fields, and business scope are involved?
3. **How Much:** Are counts measuring rows scanned, rows returned, unique subjects, bytes, requests, files, or snapshot actions—and are they exact, estimated, or unavailable?
4. **When / Where:** Which event-time window, schedule, destination, region, and processor apply—and could low-and-slow pacing, retries, late logs, or alternate paths distort views?
5. **What Happened:** Was this an attempted call, policy decision, completed read, staged export, completed download, snapshot share, or verified out-of-scope access?
6. **What Next:** What triage, revocation, quarantine, privacy review, copy remediation, tuning, or instrumentation fix is warranted—and are evidence bounds and unknowns documented transparently?

**Remember:** **A bulk access alert never means "COUNT > N proves data theft."** Reliable architectures **restrict permissions and fields at sources**, emit **minimal safe audit metadata**, monitor **identity–purpose–tenant–data class–time window–destination**, separate **rows scanned, returned, distinct subjects, and exports**, accommodate **legitimate ETL/backups** without muting policy breaches, and span **APIs, SQL, BI, CDC, cloud snapshots, SaaS, and AI** with layered evidence. Alerts highlight behaviors warranting investigation; **rulings on breaches, data exposure, and copy disposal** rest strictly on verified proof—without ever allowing monitoring itself to breed new stores of raw PII or secrets beyond module bounds.
