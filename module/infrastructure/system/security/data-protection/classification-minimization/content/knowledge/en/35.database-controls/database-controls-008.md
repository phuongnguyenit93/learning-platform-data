# Database Audit: Designing Controlled Access and Data-Change Audit Trails

## 1. What Is Database Auditing and What Problems Does It Solve?

**Database auditing** is the capability to **capture, protect, query, and reconcile evidence about database-related actions**: which principal or workload performed what operation, against which data object, under which permissions and purpose, at what timestamp, from where, with what outcome, and what impact it had on data or security configuration. Auditing is far more than adding `created_at` and `updated_at` columns to a table; it is an **evidence system with explicit scope, integrity protection, access controls, and its own lifecycle**.

Within the **Database** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, database auditing supports **data classification and minimization** policies spanning inventories, sensitivity labels, processing purposes, shared fields, masking, retention, deletion, copies, logs, and test data. For instance, when a new role receives `SELECT` on a `Confidential` table, auditing must answer **who approved and who executed that grant**; when a record is deleted, auditing must supply **proof of action** without preserving the erased personal content itself.

Example: A multi-tenant scheduling service stores phone numbers, appointment times, and support notes. An anomalous query reads 100,000 records outside scheduling workflows. Auditing must identify the **database principal, trusted service/actor/tenant context, target object, operation, outcome, reasonable count/limit band, and request/job correlation** for investigation—it **must not copy all phone numbers and notes** into a broadly readable log store.

> **Principle:** Capture **sufficient evidence to verify controls and investigate incidents**, while **avoiding capturing excessive sensitive business data**. Distinguish **logged actions**, **actually succeeded actions**, **potential access privileges**, and **unobserved gaps**; never declare "every access is audited" while out-of-scope access paths remain.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **database audits, application/business audits, change data capture (CDC), transaction logs/WALs, access logs, and observability logs**.
2. Build a **threat model and audit policy** driven by **data classification, purpose, tenant, operation, object, and risk tier**.
3. Identify **critical event classes**: `SELECT`/reads, `INSERT`/`UPDATE`/`DELETE`, DDL, `GRANT`/`REVOKE`, logins/auth failures, bulk exports, privileged operations, backups/restores, and policy changes.
4. Select appropriate **evidence sources**: native DB audits, triggers, gateways, application services, cloud control planes, CDC, and related log collectors.
5. Design a **minimal audit event schema** carrying actor/workload attribution, tenant/object refs, timestamps, transaction/correlation IDs, outcomes, and evidence sources.
6. Understand technical limits of **in-transaction triggers**, **RLS**, **connection pooling**, **shared accounts**, and `SELECT` auditing.
7. Write **PostgreSQL SQL, Java/Spring Boot, JSON/YAML, and Mermaid** examples with strict secret/PII controls.
8. Manage **tamper resistance, encryption, least privilege, SoD, retention, legal holds, deletion, and backup/restores** of audit trails.
9. Design **audit testing, alerting, dashboards, incident investigations, and coverage checks**.
10. Separate **sufficient evidence, `PARTIAL`, and `UNKNOWN`**; never equate an HTTP 200 or one log line with proving an entire lifecycle.

## 2. Auditing vs. Logging, CDC, and History Tables

| Mechanism | Goal | What It Proves | Limitations |
| --- | --- | --- | --- |
| **Database audit** | Records DB operations and permission events for investigation/accountability. | Principal/role/action/object/outcome within configured audit scope. | Often lacks business purpose; may miss end actors behind shared service accounts. |
| **Application audit** | Records business actions and authorization decisions. | End user, purpose, case/ref, policy decision, rationale. | Blind to out-of-app DB queries or direct DBA sessions. |
| **Database query log** | Diagnoses statements, errors, and performance. | SQL text/plans/durations per settings. | May expose literals/parameters/PII; noisy; weak integrity guarantees. |
| **CDC** | Streams committed changes from WAL/binlog. | Committed data mutations within configured tables. | Misses `SELECT`s, rolled-back attempts, and often actor/business intent. |
| **History/temporal table** | Tracks pre/post-change row versions. | Prior/current values while retained. | History tables often hoard raw PII and never prove who read rows. |
| **WAL/transaction log** | Ensures recovery, replication, and atomicity. | Write stream for recovery and certain CDC pipelines. | Not a user/purpose audit API; distinct retention rules. |
| **Network/access log** | Logs connections, gateways, and middleware traffic. | Client/endpoint/timing per coverage. | Cannot see specific SQL statements or fields/rows read. |
| **Security events/SIEM** | Correlates events and triggers alerts. | Ingested/correlated evidence and anomaly detection. | Collectors can drop events, mis-parse fields, or over-retain raw payloads. |

**Well-designed systems combine multiple sources and reconcile them.** Triggers capture row mutations, native DB audits capture `SELECT`/DDL/`GRANT`, application audits record **purpose and authorization decisions**, and cloud control-plane logs track **config/backup/key changes**. No single layer observes every action across every plane.

### Intent vs. Execution vs. Delivery

- **Application:** "User requested report export for purpose X," policy `ALLOW`.
- **Database:** Service principal executed `SELECT` on view Y (native audit event).
- **Export worker:** Created object Z containing ~5,000 rows (safe metadata log).
- **Recipient:** Partner downloaded object Z or confirmed receipt (transfer evidence).

An app log reading `"export requested"` never proves data reached recipients; a SQL `SELECT` alone never proves sharing contracts authorized the transfer.

## 3. Purpose of Database Auditing in Data Protection

| Goal | Question Answered | Example |
| --- | --- | --- |
| **Accountability** | Which principal acted under what authority? | DBA grants `SELECT` to a new role. |
| **Confidentiality** | Did reads/exports cross purpose or tenant lines? | Marketing job reads contact addresses outside allowlist. |
| **Integrity** | Who modified/deleted data, schemas, or security rules? | Admin alters retention flags. |
| **Availability/recovery** | Are backups, restores, and destructive actions tracked? | Snapshot restore resurrects expired records. |
| **Data minimization** | Did queries fetch more fields/rows than needed? | `SELECT *` on a `Confidential` table instead of a minimal view. |
| **Purpose limitation** | Did access match a valid active case/purpose? | Support views customer outside assigned tickets. |
| **Retention/deletion** | Is there per-target request, attempt, and completion proof? | Purge job finishes while one shard fails (`PENDING`). |
| **Incident response** | Which records, tenants, or fields were potentially exposed? | Scoping records queried by a leaked credential. |
| **Control validation** | Do enforcement and logging both work? | RLS excludes tenant B and audit records the test. |

### What Auditing Does Not Solve Alone

Auditing **never replaces** authorization, RLS, masking, encryption, retention, or egress controls. Logging that a user downloaded an entire table without blocking unauthorized downloads **still leaks data**. Conversely, logging full bodies of legitimate authorized reads creates a **brand-new sensitive copy** inside the audit pipeline.

### Auditing Is Itself a Processing Purpose

Recording evidence for security, investigations, or compliance constitutes an **independent processing purpose**, requiring defined **scope, owners, access limits, retention, and safeguards**. Never assume calling something "auditing" authorizes hoarding all personal values indefinitely.

## 4. Threat Model and Risk Sources

| Threat Actor / Scenario | Risk | Desired Evidence |
| --- | --- | --- |
| **Broken app authorization** | Cross-tenant reads, IDOR. | Verified principal, object, allow/deny decision, DB access. |
| **Shared backend service account** | All requests share one DB user, hiding end users. | Trusted app correlation + DB session/transaction link. |
| **Malicious insider** | Bulk raw contact export. | `SELECT`/export/volume/network and role evidence. |
| **Compromised DBA credential** | Reads sensitive tables, alters roles, disables audits. | Native/control-plane logs routed to isolated remote sink. |
| **Compromised app role** | Out-of-purpose DML, mass row deletion. | DML/volume metrics, current tenant/policy scope, alerts. |
| **SQL injection** | Out-of-endpoint reads bypassing app audits. | DB query/denial events correlated with network/app edges. |
| **Backup/snapshot admin** | Copies snapshots to external account. | Copy/restore/KMS/control-plane audits, recipient tracking. |
| **Ransomware** | Wipes audit tables or alters schemas/retention. | Tamper-evident off-host records, privilege change logs. |
| **Misconfigured collector** | Silent drops on queue full or collector crash. | Collector heartbeats, gap checks, lag, reconciliation. |
| **Malicious auditor** | Mines/exports audit PII or deletes findings. | Audit-of-audit, SoD, restricted sensitive-query logs. |
| **Old backup restore** | Rolls back audit/deletion states and grants. | Independent immutable ledger and restore gates. |

**Adversaries holding DBA/superuser or control-plane rights** can bypass numerous in-DB controls (including triggers, RLS, and settings) depending on engine architecture. Pair in-DB controls with **isolated independent logging planes, privileged action monitoring, key separation, and change gates**—never claim triggers stop superusers.

## 5. Classifying Data Before Designing Audit Coverage

Audit depth depends on **asset impact**, not merely table names. The taxonomy below is illustrative; apply your organization's official labels.

| Data Class | Examples | Audit Guidance |
| --- | --- | --- |
| **Public** | Content approved for public release. | DDL/admin changes, integrity, and operational faults. |
| **Internal** | Configurations, team metadata without sensitive PII. | Risk-proportionate DML/DDL with actor/correlation. |
| **Confidential** | Contacts, appointments, addresses, support tickets. | Key `SELECT`/exports and DML with purpose/tenant/field scope and alerts. |
| **Restricted** | Secrets, auth credentials, payment/security records. | High-risk reads/writes/privileged access; maximize controls, minimize logged values. |
| **Unknown/unlabeled** | New tables or JSON blobs with unclassified fields. | Never default to `Public`; hold/review, audit conservatively, watch schema drift. |

### One Question Must Have a Clear Answer

**Do audit events need to embed raw emails, phones, medical notes, or tokens?** Usually **no**. Record **opaque `object_ref`, `changed_field_names`, classification labels, action, outcome, actor, timestamp, policy version, and case/correlation IDs**. Whenever investigations legitimately require raw contents, retrieve them via **authorized source-access workflows** or isolated forensic vaults rather than dumping raw rows into SIEM.

### Composite Impact

An audit store recording **every access across all tenants, IPs, actors, objects, and edit histories** reveals human behavior and relationships at scale. Audit datasets themselves are frequently **`Confidential`** even without full business payloads.

## 6. Operation Scope to Cover

| Event Group | Actions | Why Needed |
| --- | --- | --- |
| **READ** | `SELECT`, view/materialized view reads, cursors, `COPY TO`, read-only APIs. | Detects out-of-scope sensitive data reads/exfiltration. |
| **WRITE** | `INSERT`/`UPDATE`/`DELETE`, `MERGE`/`UPSERT`, bulk imports. | Proves business mutations and spots mass overwrites/deletes. |
| **DDL** | `CREATE`/`ALTER`/`DROP` on tables, views, functions, policies, triggers. | Tracks schema shifts and control tampering. |
| **DCL/privileges** | `GRANT`/`REVOKE`, role memberships, RLS policies, permissions. | Shows who broadened or narrowed privileges. |
| **Authentication** | Login success/failure, credential usage, role escalations. | Investigates compromised credentials and brute force. |
| **Administration** | Audit config changes, extensions, DB parameters, replication slots. | Stops/detects disabled logging or infra-layer leaks. |
| **Bulk movement** | `COPY`, dumps, restores, logical replication, exports. | Monitors data exiting DBs to storage/recipients. |
| **Backups/DR** | Snapshot/backup create/delete/restore, KMS key grants. | Verifies recovery paths and blocks stale data resurrection. |
| **Security policies** | Masking/RLS/retention/deletion policy updates. | Guards against bypasses or purpose creep. |
| **Service/jobs** | Scheduled ETL, materialized view refreshes, migrations. | Automated identities can touch millions of rows. |

### DML Triggers Never Audit `SELECT`s

**Row triggers** fire on `INSERT`/`UPDATE`/`DELETE` as configured; they are **completely blind to `SELECT`s**, failed queries, DDL, and logins. Use native DB audits, gateways, DB proxies, or application evidence to observe reads.

### Not Every Event Needs Identical Granularity

For `SELECT`s over public statistics views, **aggregated counters** may suffice instead of per-row logs. For bulk queries over `Confidential` tables, log **access decisions, query fingerprints, object classes, row-count bands, and alerts**. Avoid blanket **per-row `SELECT` auditing** everywhere—it adds heavy load, creates redundant PII trails, and obscures investigations.

## 7. Policy Matrix: Choosing Events by Risk

| Condition | What to Capture | Detail Level in Event |
| --- | --- | --- |
| **`Restricted` table READ** | Audit read attempts, successes, and failures within supported scope. | Actor, role, object/table, operation, query fingerprint, outcome; zero raw bind values. |
| **`Confidential` DML** | Audit row/category mutations and transaction commits. | Opaque record ref, changed field names, count, class, correlation. |
| **Sensitive bulk export** | Audit request, authorization, DB read, artifact creation, destination. | Approved recipient, `export_ref`, count/size bands, zero raw payloads. |
| **`GRANT` on sensitive tables** | Audit DCL/admin actions alongside ticket/approval. | Grantor/grantee/privilege/object, time, outcome. |
| **DDL changing security rules** | Audit schema/trigger/policy lifecycle changes. | Object/version, migration/change ref, peer approval. |
| **Failed authz/access** | Audit denials without leaking sensitive target payloads. | Actor/workload, policy code, resource class/opaque ref. |
| **Retention/deletion** | Audit intent, per-target progress, and verified disposition. | `manifest_ref`, per-target status, hold/purge reason codes. |
| **Backup restore** | Audit copy source, key access, target, and ledger reapply. | `recovery_ref`, actor, site, current deletion watermark. |

**Every policy requires an explicit coverage declaration:** which source captures each event type, who reviews gaps, how evidence proves delivery, which fields are scrubbed, and what happens if collectors fail. Never write "audit all" when deployments only run update triggers.

## 8. Lifecycle of a Database Audit Event

~~~mermaid
flowchart LR
    B["Business request / trusted workload"] --> AUTH["Authentication, purpose and authorization"]
    AUTH --> DB[("Database operations")]
    DB --> NA["Native DB audit / server logs"]
    DB --> CH["DML changes / trigger or CDC"]
    AUTH --> AA["Application business audit"]
    NA --> COL["Protected audit collector"]
    CH --> COL
    AA --> COL
    COL --> SAN["Schema allowlist, redaction and provenance"]
    SAN --> STORE[("Restricted append-oriented audit store")]
    STORE --> DET["Detection, investigation, compliance review"]
    STORE --> LIFE["Retention, hold, expiry and deletion"]
    DET --> FIND["Scoped findings / evidence refs"]
~~~

Channels differ in **trustworthiness and timing**. For instance, an app audit `ALLOW` occurs prior to DB commit; native DB logs prove SQL executed even if downstream workflows aborted; in-transaction triggers roll back if transactions fail. Clearly distinguish **requested/attempted, accepted, committed, verified, and externally delivered**.

### Never Trust Single Timestamps

Clocks drift across distributed services. Include **`source_event_time`, `collector_received_at`, transaction/sequence/LSN where applicable, and `correlation_ref`**. Enforce time sync, yet never reconstruct cross-system causality solely from raw wall clocks.

## 9. Essential Audit Event Attributes

Effective audit events show **where actions were observed**, confidence levels, and necessary identifiers without turning audits into customer profile mirrors.

| Field | Meaning | Illustrative Value |
| --- | --- | --- |
| `event_ref` / `schema_version` | Event ID and format for deduplication/parsing. | `audit-demo-00042`, `db-audit:v3`. |
| `event_type` / `action` | `READ_ATTEMPT`, `UPDATE`, `DELETE`, `GRANT`, `RESTORE`... | `DB_ROW_UPDATE_COMMITTED`. |
| `source_system`/`instance` | DB cluster, proxy, app, or cloud control-plane source. | `booking-db-cluster-demo`. |
| `source_event_time` | Timestamp emitted by source. | ISO-8601 with offset/timezone. |
| `collector_received_at` | Collector ingestion timestamp. | Collector clock. |
| `trusted_actor_ref` | Verified human actor context when applicable. | `agent-demo-07`. |
| `database_principal` | Active DB login/execution role. | `booking_app_role`. |
| `workload`/`connection_ref` | Service account, client workload/session. | `booking-api-demo`. |
| `tenant_scope_ref` | Verified tenant or boundary scope. | `tenant-demo-A`. |
| `purpose`/`authorization_ref` | Approved business case/purpose/policy decision. | `appointment-followup:v2`. |
| `object_ref`/`object_class` | Table/view/category/opaque record ID. | `appointments` / `Confidential`. |
| `field_set_changed`/`ref` | Column/feature names modified or read when known. | `appointment_status`. |
| `operation`/`outcome` | `ATTEMPTED`, `DENIED`, `COMMITTED`, `FAILED`, `UNKNOWN`. | `COMMITTED`. |
| `transaction`/`correlation_ref` | Ties DB event to request/job/migration. | `req-demo-026`, `tx-demo-212`. |
| `query_fingerprint` | Normalized query shape instead of raw SQL. | `fingerprint-demo-29`. |
| `affected_count`/`size_band` | Operation scale or bulk-read indicator. | `count=1`, `count_band=large`. |
| `policy`/`version` | Rule/label version evaluated at decision time. | `database-access-policy:v4`. |
| `evidence_source`/`confidence` | Native, trigger, app; `OBSERVED`/`DECLARED`. | `NATIVE_DB` / `OBSERVED`. |
| `result`/`error_code` | Safe reason/retry code, zero raw statements. | `ACCESS_DENIED`, `RETRY_PENDING`. |
| `retention_class` | Audit trail's own retention schedule. | `restricted-audit-schedule`. |

### `object_ref` vs. Personal Identifiers

Opaque `record_ref` UUIDs remain linkable back to individuals via sources or cross-system joins. Never default UUIDs to `Public`. Use **IAM-scoped lookup mappings** for authorized subject investigations rather than embedding searchable `user_email` fields into every audit event.

### Query Fingerprints vs. Raw SQL Statements

Fingerprints group structurally identical queries (e.g., `SELECT` from a view with bound predicates) to spot anomalies without logging raw literals. Still, fingerprints exposing **sensitive table/column names, roles, or rare clauses** reveal topology and sensitivity—protect them per classification.

## 10. Provenance and Actor Attribution

Database logs frequently capture only a **connection pool role** such as `booking_service` instead of employee A or customer B. Appending `application_actor_ref` helps, yet **is worthless if callers can spoof it**.

| Level | Source | Reliability and Limits |
| --- | --- | --- |
| **Database principal** | DB auth and server session. | Identifies connecting role; shared pools hide end users. |
| **Workload identity** | mTLS/IAM workload, service account binding. | Proves calling service process; does not identify human callers. |
| **Application actor** | Verified IdP/session/JWT + request authz. | Ties business action; must prevent spoofing and context leaks. |
| **Business purpose/case** | Workflow/approval/case registry. | Trustworthy evidence only when enforced and currently valid. |
| **Delegated admin** | JIT/break-glass approval. | Requires incident ref, scope, expiry, and independent approval per policy. |
| **External integration** | Partner credentials and contracts. | Machine-to-machine; data exits DB audit perimeter. |

### Connection Pooling and Session Context

Requests share pooled connections. Setting a session `actor_id` and failing to reset it on pool return misattributes the next user's actions. PostgreSQL supports **transaction-local context** with cleanup guarantees; still, **any role able to execute `SET` can forge custom GUCs**, so never rely on them as anti-tamper identity proof against malicious DB clients.

~~~text
trusted authentication and authorization
    -> application-signed/verified request and job context
    -> bounded transaction, scoped DB role
    -> database audit event with session/transaction correlation
    -> protected collector verifies source identity
    -> join with application audit via correlation_ref
~~~

### Direct Human DB Access

A DBA running `psql` has no `application purpose_ref`. **Never fabricate dummy purposes** in that case; record **database principal, privileged session, approved break-glass/change ticket if present, connection metadata, and `UNKNOWN` where absent**. Administrators require individual logins—**shared admin accounts** destroy accountability.

### An Audit Event Alone Never Proves Valid Approval

Seeing `purpose_ref` in a log string does not prove the purpose was authorized when executed. Retain **policy decision evidence** (ID/version, verdict, validity window, scope) alongside current identity verification—essential for DSARs, bulk exports, and cross-tenant ops.

## 11. Tenant Isolation, RLS, and Auditing

**Row-Level Security (RLS)** is an enforcement engine where supported, not an audit system. PostgreSQL RLS filters rows per role/policy, while native or application audits still capture **access attempts, outcomes, and bypasses**.

| Concern | Enforcement | Audit Evidence |
| --- | --- | --- |
| **Tenant A blocked from B** | Server predicates, RLS/views, scoped DB roles. | Request, role, target object, denial/outcome, cross-tenant tests. |
| **Field-level privacy** | Projections, column grants, views/masking. | Accessed view/product, field contract version. |
| **Purpose checks** | App/PDP/PIP or context-rich DB policies. | Trusted purpose/authz verdict + correlation. |
| **Bulk exports** | Row/byte caps, rate controls, egress approvals. | Count/size bands, destination, `copy_ref`, export outcome. |

### PostgreSQL RLS Does Not Stop Superusers

Table owners bypass RLS by default unless `FORCE ROW LEVEL SECURITY` is set; superusers and **`BYPASSRLS`** roles always skip RLS policies by design. Segregate **privileges, audit effective roles, and monitor bypasses** rather than claiming RLS locks out DBA superusers.

### Never Confuse Query `tenant_id` Values with Tenant Rights

A request sending `tenant_id=A` never proves the caller belongs to A; clients tamper with parameters. Audits must log **`verified_tenant_scope_ref`** from IAM/policy authority, treating client-supplied values strictly as untrusted inputs.

### Multi-Tenant Audit Stores

Tenants A and B often share audit tables. Tenant A reviewers must not freely query tenant B audit logs; enforce **audit access policies**, field masking, and query-filter restrictions, plus tenant-isolated partitioning/encryption keys when impact warrants.

## 12. Minimizing Fields Inside Audit Events

Define an explicit **event template allowlist** per event type. Never **serialize entire `OLD`/`NEW` rows** for `Confidential` tables—that silently builds an unmanaged **shadow customer database**.

| Action | Improper Logging | Minimized Audit Design |
| --- | --- | --- |
| **Update contact phone** | Verbatim `old_phone`/`new_phone`. | Opaque `record_ref` + field `phone` + `UPDATE` + outcome; record hash only if justified. |
| **Delete support note** | Full note text inside `OLD` snapshot. | `note_ref`, `deleted_version`, approval/retention ref, target state. |
| **Read sensitive record** | Full SQL with literal email/name, row payloads. | Actor/principal, table/view class, query fingerprint, access decision. |
| **Export customers** | Entire exported JSON pushed to SIEM. | `export_ref`, data category, recipient, count band, checksum/provenance ref. |
| **Failed login** | Submitted password/token. | Principal/account ref, failure category, bounded source metadata. |
| **New role `GRANT`** | Raw auth secrets or admin tokens. | Grantor/grantee/privilege/object + change/approval refs. |
| **Masking rule changed** | Live PII sample used as evidence. | Policy ID/version/diff category, synthetic regression ref. |

### Which Fields Count as Personal Data?

Beyond **payload bodies**: IPs, account IDs, session IDs, correlation graphs, user agents, device IDs, query texts, and timestamps can link to individuals. Even "metadata-only" events require **contextual classification and retention**.

### Redact Before Crossing Trust Boundaries

If collectors ingest raw SQL and SIEM tries scrubbing phone numbers with regex afterward, raw PII already crossed networks, queues, and staging. Configure **source-level native DB logging/auditing** with fingerprints and disabled bind capture, sanitizing prior to external sinks—and where technically impossible, isolate pipelines with strict access, short retention, and risk sign-off.

## 13. Native Database Audits and Managed-Cloud Audits

Engines and cloud platforms vary sharply. Verify **version, edition, deployment mode, privileges, extension availability, audit categories, destinations, and overhead** before adopting any pattern. Never assume one SQL script fits PostgreSQL, MySQL, SQL Server, Oracle, and managed services alike.

| Source | Observable Scope | Things to Verify |
| --- | --- | --- |
| **PostgreSQL server logs** | Connections, errors, configured statements. | `log_statement`/`log_min_duration_statement` risk leaking literals/PII and heavy I/O. |
| **PostgreSQL `pgAudit`** | Session/object SQL auditing where extension supported. | Version, loaded extension, audit classes/roles, log volume, literal capture. |
| **MySQL Enterprise Audit / plugins** | Access and activity events per edition/plugin. | Licensing/capabilities, filtering, destinations, secret capture. |
| **SQL Server Audit** | Server/database audit specs per edition/tier. | Actions/groups, targets, roles, retention, performance. |
| **Oracle Unified Auditing** | Configured unified audit policies/trails. | Active policies, privileges, lifecycle, forensic access. |
| **Cloud DB control-plane logs** | Instance, config, backup, key, and IAM API actions. | Control plane != SQL data plane; varies by service tier. |
| **Database proxy/gateway** | Ingress SQL/sessions traversing the proxy. | Direct bypass connections, TLS inspection rules, actor attribution. |

**This is an architectural overview, not a feature guarantee for any specific product/version.** Verify live vendor docs and managed-service limits carefully. Many native audit tools log raw **statement text** containing sensitive literals—turning broad auditing on does not equal safe, minimal logging.

### Commonly Missed Surfaces

- **Read replicas** running on separate hosts/credentials with different audit settings than primary.
- **Logical replication/CDC connectors** reading WAL without generating source `SELECT` events.
- **Materialized views/caches** serving data without hitting base tables.
- **ETL/bulk `COPY` and snapshot exports** executed via cloud control planes.
- **Direct DBA/admin/superuser sessions** bypassing triggers, proxies, and app authorization.
- **Read-only transactions** and denied queries emitting zero DML change records.

Your **coverage matrix** must map every **primary/replica/admin/backup/query** entry point to its corresponding evidence source.

## 14. PostgreSQL: Audit Options and Technical Limits

PostgreSQL provides server logs, grants, RLS, triggers, and extensions. Always separate **built-in PostgreSQL behavior** from **pgAudit/managed vendor features** and **custom app instrumentation**.

| Mechanism | Useful For | Do Not Expect It To |
| --- | --- | --- |
| **`AFTER INSERT/UPDATE/DELETE` trigger** | Row mutation metadata when committed. | Capture `SELECT`, DDL, denied attempts, rollbacks, or resist superuser tampering. |
| **Server/connection logs** | Connections, errors, configured SQL events. | Reveal business actors/purposes when apps use shared DB roles. |
| **`pgAudit` (where available)** | Policy-driven SQL audit classes. | Be installable on every cloud tier or strip literals from statement logs automatically. |
| **RLS** | Scoped session/role row boundaries. | Stop superusers/`BYPASSRLS` or emit audit records automatically. |
| **Role/column grants** | Restricting table/column access. | Stop superuser accounts or post-read exports. |
| **Views/projections** | Exposing minimal column sets to apps. | Protect data if readers keep direct base-table `SELECT`. |
| **Logical decoding CDC** | Committed mutation streams. | Log `SELECT`s, user intent, or failed queries. |
| **Dedicated external collector** | Centralizing and preserving integrity across DB compromise. | Infer app business purpose without trusted correlation. |

### Statement-Logging Warning

Enabling **full SQL logging** records literals including passwords, phones, emails, tokens, and `WHERE`/`INSERT` values. Use **parameterized queries** to stop injection and normalize query shapes—while verifying **drivers, debug loggers, and cloud audits** do not print bind parameters or raw error texts using **synthetic secret-marker regression tests**.

### Audit-of-Audit

Record **changes to audit settings, `GRANT`/`REVOKE` on audit stores, collector destination edits, trigger/extension disables, log deletions, and retention edits** through an **independent evidence channel** for high-risk assets. If attackers can disable triggers and wipe logs inside the same DB undetected, the audit trail is not tamper-resistant.

## 15. `SELECT` Evidence: What Can You Actually Know?

Auditing `SELECT` is difficult because zero rows mutate. Read-capable sources capture **SQL statements or object touches**, yet rarely record **every exact returned row, full bytes delivered, and end human user**.

### Three Levels of Evidence

1. **Statement attempted:** query/operation appears in DB logs or gateway (may fail).
2. **Statement succeeded:** DB instrumentation reports completion (does not confirm clients received every byte).
3. **Data delivered/exported:** application/export layer logs verified artifact creation or bytes/rows transferred to recipients.

### Identical Query Patterns Carry Different Blast Radii

A single-row `SELECT` filtered by `order_ref` and an unfiltered `SELECT` scanning the whole customer table may use the same principal while carrying vastly different impact. Risk-aware auditing logs **query fingerprints, object classes, scopes/limits, trustworthy observed row counts, volume anomalies, and business purposes** instead of full results.

### What Native SQL Audits Cannot See

SQL logs cannot see **screenshots, printed sheets, or downstream CSV redistribution**, particularly by privileged DBAs. Database auditing is a **detection/evidence layer** paired with **access minimization, export DLP, gateways, egress controls, and incident workflows**.

## 16. Policies for DDL, `GRANT`, and Privileged Operations

DDL and role modifications can disable classification/minimization protections without touching a single business row:

- `ALTER TABLE` adding raw PII columns picked up by `SELECT *`.
- `GRANT SELECT` on base tables to reporting roles instead of masked views.
- `DROP`/`ALTER` RLS policies, granting `BYPASSRLS`, or reassigning owners.
- Creating poorly validated `SECURITY DEFINER` functions.
- Disabling triggers, audit extensions, or log shippers.
- Creating logical replication slots/publications exporting tables externally.
- Copying snapshots/backups, granting KMS decrypt keys, or changing destinations.

### Record Both Approval and Actual Execution

DDL audit events must link **change ticket/ref, human DBA actor, DB principal, migration version, object, operation, environment, timestamp, outcome, audit source, and peer approval**. Never treat an approved change ticket as proof of what SQL actually executed.

### Segregation of Duties (SoD) for Privileged Actions

Principals authorized to **modify audit configs** must not be able to **silently wipe audit copies or truncate retention evidence** undetected. Apply **isolated logging accounts, JIT elevation, dual approval for destructive audit actions, key separation, and independent alerts** scaled to risk—recognizing SoD fails if one shared root/control-plane identity controls both planes.

## 17. SQL: Minimal Metadata Audit Schema

This PostgreSQL-like schema assumes app-side actor/workload and purpose mapping. It illustrates **row mutation metadata**, not a complete `SELECT`/DDL/privileged audit system. Isolate audit schemas from business tables with dedicated roles, backups, and retention.

~~~sql
CREATE SCHEMA IF NOT EXISTS audit_secure;

CREATE TABLE audit_secure.db_change_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_database_ref VARCHAR(120) NOT NULL,
    source_table_ref VARCHAR(160) NOT NULL,
    record_ref VARCHAR(120) NOT NULL,
    tenant_ref VARCHAR(120) NOT NULL,
    operation VARCHAR(16) NOT NULL,
    changed_field_names TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    database_login_role TEXT NOT NULL,
    trusted_request_ref VARCHAR(120),
    policy_ref VARCHAR(120),
    transaction_id BIGINT,
    event_time TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    evidence_source VARCHAR(40) NOT NULL DEFAULT 'ROW_TRIGGER',
    retention_ref VARCHAR(120) NOT NULL,
    CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    CHECK (evidence_source IN ('ROW_TRIGGER', 'CDC', 'APP_CORRELATED'))
);

-- Audit events are sensitive metadata; application readers
-- should not have arbitrary SELECT or DELETE on this table.
REVOKE ALL ON SCHEMA audit_secure FROM PUBLIC;
REVOKE ALL ON audit_secure.db_change_events FROM PUBLIC;

-- Dedicated roles, GRANTs and protected export are provisioned
-- by a separate approved security/IaC workflow, not by an app user.
~~~

**`record_ref` and `tenant_ref` remain linkable to individuals.** Never store raw `customer_name`, phone, address, ticket body, or full `OLD`/`NEW` JSONB here. `changed_field_names` identifies modified attributes without recording pre/post values.

### Durable, Append-Oriented Architecture

`REVOKE ... FROM PUBLIC` does not block table owners, superusers, `BYPASSRLS`, or cloud control-plane admins. Production deployments require **external off-host collectors, role separation, immutable/append-oriented storage, tamper alerts, and independently authorized retention jobs** per threat model.

### Partitioning and Retention

Audit trails grow fast. Use **time/retention-class partitions**, investigation indexes, tiered storage, and lifecycle purges. Partition drops must check **legal holds, active incident evidence, source refs, and cloud copies**—never drop entire date partitions while holds apply.

## 18. SQL Trigger: Recording Changes Without Raw `OLD`/`NEW` Payloads

Assuming business table `booking_appointments` (`booking_ref`, `tenant_ref`, `appointment_status`, `contact_phone`), this trigger illustrates **metadata-only mutation tracking**, not a universal multi-table solution.

~~~sql
CREATE OR REPLACE FUNCTION audit_secure.capture_booking_change()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, audit_secure
AS $$
DECLARE
    source_row RECORD;
    fields TEXT[] := ARRAY[]::TEXT[];
BEGIN
    IF TG_OP = 'DELETE' THEN
        source_row := OLD;
    ELSE
        source_row := NEW;
    END IF;

    IF TG_OP = 'UPDATE' THEN
        -- Only column names, never column values.
        SELECT COALESCE(array_agg(k.key ORDER BY k.key), ARRAY[]::TEXT[])
        INTO fields
        FROM jsonb_object_keys(to_jsonb(NEW)) AS k(key)
        WHERE (to_jsonb(OLD) -> k.key)
              IS DISTINCT FROM (to_jsonb(NEW) -> k.key);
    ELSIF TG_OP = 'INSERT' THEN
        fields := ARRAY['<inserted-row>'];
    ELSIF TG_OP = 'DELETE' THEN
        fields := ARRAY['<deleted-row>'];
    END IF;

    INSERT INTO audit_secure.db_change_events (
        source_database_ref, source_table_ref, record_ref,
        tenant_ref, operation, changed_field_names,
        database_login_role, trusted_request_ref,
        policy_ref, transaction_id, retention_ref
    ) VALUES (
        'booking-db-demo',
        TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
        source_row.booking_ref,
        source_row.tenant_ref,
        TG_OP,
        fields,
        session_user,
        NULLIF(current_setting('app.request_ref', true), ''),
        NULLIF(current_setting('app.policy_ref', true), ''),
        txid_current(),
        'classified-db-audit-schedule'
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

REVOKE ALL ON FUNCTION audit_secure.capture_booking_change()
    FROM PUBLIC;

CREATE TRIGGER booking_row_change_audit
AFTER INSERT OR UPDATE OR DELETE ON booking_appointments
FOR EACH ROW
EXECUTE FUNCTION audit_secure.capture_booking_change();
~~~

### Accurate Reading of Code Limitations

1. **In-transaction execution:** if the transaction rolls back, the audit `INSERT` rolls back too. It captures **committed mutations persisting in the DB**, **not rolled-back `UPDATE`/`DELETE` attempts**.
2. **Blind to `SELECT`, denied authorization, DDL, and audit-config edits.** Capture those via independent sources.
3. **`SECURITY DEFINER`** executes under owner rights; strictly govern function ownership, `search_path`, `EXECUTE`/DDL grants, identifiers, and privilege boundaries. Never grant app roles rights to alter triggers/functions.
4. **`session_user`** records the initial login role, not necessarily the end user or effective role after `SET ROLE`. Inside `SECURITY DEFINER`, `current_user` equals the definer—never misread it as caller attribution.
5. **`app.request_ref` and `app.policy_ref`** are session-mutable GUCs, **not identity certificates**. Use solely to correlate with verified app audits rather than granting permissions.
6. **`changed_field_names`** converts rows to JSONB in DB memory during `UPDATE`s; while zero values persist, serialization cost can spike on wide rows or large JSON/blobs. Benchmark **column-specific metadata checks** on high-throughput tables.
7. **Bulk `UPDATE`s fire one row trigger per affected row.** Plan size budgets or statement/CDC strategies for heavy batch tables.
8. **Schema evolution** removing `booking_ref`/`tenant_ref` breaks triggers. Enforce migration/contract tests, change control, and per-table audit updates.
9. **High-privilege roles can disable triggers.** Monitor via native/control-plane audits and ship evidence outside the source failure domain.
10. **`INSERT`/`UPDATE` literals may still hit other DB logs**; minimal triggers do not sanitize the rest of the logging stack.

### Transaction-Local Context (For Correlation Only, Never Authorization)

~~~sql
BEGIN;

-- Values below must come from verified application context.
-- Using true applies only to the current transaction.
SELECT set_config('app.request_ref', :verified_request_ref, true);
SELECT set_config('app.policy_ref', :verified_policy_ref, true);

UPDATE booking_appointments
SET appointment_status = 'CONFIRMED'
WHERE booking_ref = :authorized_booking_ref
  AND tenant_ref = :verified_tenant_ref;

COMMIT;
~~~

In pooled applications, enforce **transaction boundaries, prepared statements, caller authorization, rollback cleanup, and state resets**, never treating session/transaction GUCs as trustworthy security principals. Any compromised DB credential can forge GUCs—maintain independent actor logs and narrow DB grants.

### `INSERT` Events Need Not List Every Field Name

Here, `INSERT`/`DELETE` log concise action markers rather than dumping all field names/values. When column tracking is warranted, reference a **field category allowlist** or data contract version rather than copying raw column maps per row.

## 19. PostgreSQL RLS and Field-Level Access: Enforcement, Not Auditing

Illustrating a **tenant-specific DB role** clarifies the boundary between RLS/column grants and auditing (not a pattern for scaling millions of SaaS tenants).

~~~sql
-- Role and grants normally provisioned by privileged IaC.
CREATE ROLE tenant_a_reader NOLOGIN;

ALTER TABLE booking_appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE booking_appointments FORCE ROW LEVEL SECURITY;

CREATE POLICY booking_tenant_a_select
ON booking_appointments
FOR SELECT
TO tenant_a_reader
USING (tenant_ref = 'tenant-demo-A');

-- Grant only non-sensitive columns required by this read use case.
GRANT SELECT (
    booking_ref,
    tenant_ref,
    appointment_status
) ON booking_appointments TO tenant_a_reader;

-- Do not grant unneeded contact_phone or support_note.
~~~

### Three Essential Caveats

- RLS and column `GRANT`s **enforce access**; they never record *who read what*. Pair with **scoped native `SELECT` audits or app query audits**.
- `NOLOGIN` roles require authenticated switching/binding; review any role holding `SET ROLE`. Never trust client-supplied `tenant_ref`.
- Audit **table owners, superusers, `BYPASSRLS`**, and `SECURITY DEFINER` paths—`FORCE ROW LEVEL SECURITY` **never blocks superusers/`BYPASSRLS`**.

### Views Narrow Read Surfaces

Views projecting solely `booking_ref`, `status`, and time buckets reinforce **data minimization**. Still verify **view ownership/security semantics, underlying grants, and RLS behavior on your PostgreSQL version**, rather than assuming views always apply invoker RLS. On versions supporting `security_invoker`, test real privileges and policy interactions carefully.

### RLS Denials and Audit Logs

A `SELECT` filtered empty by RLS **normally returns 0 rows without throwing a `DENIED` error**—SQL logs still show success. Never infer from SQL success logs that tenant policies allowed reading an object or returned actual rows. Combine **RLS negative tests, app authorization outcomes, and query telemetry**.

## 20. `SELECT` Auditing: Evidence Sources and Access Decisions

APIs often serve customer profiles from primary DBs, caches, search indexes, or read replicas. Auditing `SELECT` solely on primary leaves huge blind spots.

~~~mermaid
flowchart TD
    REQ["Authenticated read request"] --> PDP["Purpose + tenant + field authorization"]
    PDP --> ROUTE{"Serving source?"}
    ROUTE --> MAIN["Primary DB query"]
    ROUTE --> REPL["Read replica query"]
    ROUTE --> CACHE["Cache / search / materialized view"]
    MAIN --> DBLOG["Native DB read audit"]
    REPL --> RLOG["Replica read audit"]
    CACHE --> ALOG["Application/cache read evidence"]
    PDP --> DEC["Authenticated access decision"]
    DBLOG --> JOIN[("Protected audit correlation")]
    RLOG --> JOIN
    ALOG --> JOIN
    DEC --> JOIN
    JOIN --> EX["Response/export outcome and alerts"]
~~~

### Distinguish View Reads Properly

Depending on engine/config, audit records may log either the **queried view** or underlying base objects. When policies require proving which `Confidential` columns left the DB, map via **versioned view definitions/data contracts**, not view names alone.

### Restrict Verbatim SQL Statement Logging

SQL queries frequently embed **emails, tokens, names, and notes** inside `WHERE` or `INSERT`. Rather than turning on broad statement logs searchable by all engineers, prefer **query fingerprints, relation categories, outcomes, safe correlation, and restricted native logs**. When active incidents genuinely demand raw SQL capture, enforce **formal approvals, short TTLs, strict access, and cleanup**.

### `SELECT` Row Counts Do Not Equal Delivered Rows

Cursors, multi-page streams, mid-flight timeouts, and driver prefetches blur row counts. Native logs rarely confirm exact bytes received by external callers. For **bulk exports**, pair SQL audits with **export worker receipts, output `artifact_ref`s, and recipient delivery confirmations** rather than treating estimates as exact delivery proofs.

## 21. Java/Spring Boot: Business-Level Audits Free of PII Leaks

Backends know **who issued requests, use cases, purposes, policy verdicts, and resource ownership** far better than databases. Emit **typed metadata events** at authenticated boundaries rather than serializing full HTTP bodies.

### Safe Event DTO

~~~java
package com.example.audit;

import java.time.Instant;

public record SafeDatabaseAccessEvent(
    String eventRef,
    String operationRef,
    String actorRef,
    String trustedTenantRef,
    String workloadRef,
    String purposeRef,
    String databaseObjectRef,
    String recordRef,
    String action,
    String decision,
    String policyVersionRef,
    Instant occurredAt
) {}
~~~

Zero **phones, emails, passwords, note texts, raw `OLD`/`NEW` JSON, raw SQL, bearer tokens, or full request bodies**. Because object/actor/record refs remain linkable metadata, apply strict access controls.

### Service Validating Authorization Before Querying

~~~java
package com.example.audit;

import org.springframework.stereotype.Service;

@Service
public class ScopedBookingAccessService {

    private final BookingAccessPolicy policy;
    private final MinimalBookingProjectionRepository repository;
    private final ProtectedBusinessAuditWriter auditWriter;

    public ScopedBookingAccessService(
        BookingAccessPolicy policy,
        MinimalBookingProjectionRepository repository,
        ProtectedBusinessAuditWriter auditWriter
    ) {
        this.policy = policy;
        this.repository = repository;
        this.auditWriter = auditWriter;
    }

    public MinimalBookingProjection readBooking(
        TrustedActor actor,
        String bookingRef,
        String purposeRef
    ) {
        // Reject or log a safe denial before any unauthorized DB read.
        VerifiedBookingScope scope = policy.requireReadPermission(
            actor, bookingRef, purposeRef
        );

        MinimalBookingProjection result =
            repository.requireAuthorizedProjection(scope);

        auditWriter.recordSafeReadOutcome(
            scope, "BOOKING_READ", "DATA_RETURNED"
        );
        return result;
    }
}
~~~

**Not standalone compilable code:** `BookingAccessPolicy`, `MinimalBookingProjectionRepository`, `ProtectedBusinessAuditWriter`, `TrustedActor`, `VerifiedBookingScope`, and `MinimalBookingProjection` are conceptual abstractions. Real implementations require **authentication, current tenant/object permissions, denial auditing, transaction bounds, async backpressure, DB log correlation, and fail-closed defaults**.

### Audit Denials Without Leaking Sensitive Details

Denied access probes must never log raw booking addresses or raw SQL errors. Log **opaque attempted resource refs, actors/workloads, non-enumerating reason codes, and correlation IDs**, never recording client-spoofed actors/tenants as verified truth.

### Did Clients Actually Receive the Response?

Returning from a service method does not prove HTTP callers downloaded all bytes. Distinguish **service retrieval completed** from **HTTP response completed / export delivered** at gateway/transfer layers.

## 22. Transactional Outbox, CDC, and Audit Delivery Reliability

Consider a crash hazard: business writes commit just before sending an audit event over HTTP, or HTTP fires before a transaction rolls back, leaving phantom `UPDATE` events. Designs must balance **atomicity, evidence guarantees, throughput, and blast radius**.

### Outbox Pattern for Committed Business Changes

~~~mermaid
sequenceDiagram
    participant APP as Authorized application
    participant DB as Business DB
    participant OUT as Protected outbox
    participant REL as Relay/CDC
    participant AUD as Independent audit store
    APP->>DB: Begin transaction, verify current scope
    APP->>DB: Update authorized business state
    APP->>OUT: Insert safe event metadata in same transaction
    APP->>DB: Commit transaction
    DB-->>REL: Committed outbox becomes visible
    REL->>AUD: Idempotent event transfer
    AUD-->>REL: Ack with stored event_ref
    REL->>OUT: Mark delivered after evidence
~~~

**Strengths:** business mutations and audit intents **commit or roll back atomically**, and relays safely retry after crashes. **Limitations:** out-of-band DB scripts or direct DBA queries bypass app outboxes, and outboxes miss rolled-back/attempted actions. Supplement with native DB and control-plane audits.

### Minimal Outbox Payload

~~~json
{
  "schema": "SafeDbAuditOutbox:v2",
  "event_ref": "db-outbox-demo-041",
  "operation_ref": "booking-update-demo-041",
  "event_type": "BOOKING_STATUS_CHANGED",
  "record_ref": "booking-demo-041",
  "tenant_ref": "tenant-demo-A",
  "changed_field_names": ["appointment_status"],
  "actor_ref": "agent-demo-07",
  "purpose_ref": "appointment-followup",
  "policy_ref": "booking-data-policy:v4",
  "correlation_ref": "request-demo-041",
  "payload_classification": "Confidential",
  "retention_ref": "classified-db-audit-schedule"
}
~~~

### Retries, Deduplication, and Event Status

**At-least-once** relays redeliver events after network timeouts. Collectors must **deduplicate by `event_ref` + authenticated source** or scoped idempotency keys rather than double-counting mutations. Never claim end-to-end exactly-once semantics across **DBs, brokers, SIEMs, and WORM vaults** lacking true distributed protocol guarantees.

### Auditing Rolled-Back Attempts

Capturing **unauthorized attempts, deadlocks, failed queries, and aborted transactions** cannot rely solely on in-transaction outboxes or triggers. Route those through **independent native logs or decision streams**—recognizing certain sources emit only `ATTEMPTED`/`FAILED` certainty.

### Handling Audit Pipeline Outages

Policies may enforce **fail-closed** gating on high-risk actions (like `Restricted` bulk exports) when protected audit writers go down, while routine ops use **durable local buffers/outboxes with alerts** per risk appetite. Avoid blanket fail-open defaults or unbounded global outages without BIA-backed capacity plans.

## 23. Integrity, Tamper Evidence, and Chain of Custody

Audit logs must resist **silent tampering or deletion**—remembering an "append-only table" managed by a privileged DBA provides zero protection against that DBA.

### Defense Layers

| Mechanism | Role | Limitations |
| --- | --- | --- |
| **Restricted `INSERT`-only service role** | Prevents app accounts overwriting logs. | Owners/superusers override table grants. |
| **Independent collector/account** | Isolates data plane from logging plane. | Shared root/cloud admins still threaten both unless separated. |
| **Immutable/WORM storage** | Blocks edits/deletes during approved retention windows. | Audit lock modes, key lifecycles, admin escapes, and expiry. |
| **Hash chaining** | Detects tampering when chain anchors stay protected. | Attackers rewriting both chain and anchor evade detection. |
| **Digital signatures/MACs** | Verifies event/batch provenance with protected keys. | Key compromise and trust bootstrapping risks remain. |
| **External timestamps/anchors** | Resists backdating prior to anchor points. | Bounded by external service assumptions/availability. |
| **Audit-of-audit** | Tracks audit reads, exports, purges, and config edits. | Needs independent sinks immune to same-actor shutdown. |
| **Periodically verified backups** | Recovers evidence after corruption/loss. | Older backups miss latest events or fail if keys are lost. |

### Conceptual Hash Chaining

~~~text
event_hash[n] =
  H(canonical_event[n] || event_hash[n-1] || batch_context)

protected_checkpoint[n] =
  Sign_or_MAC_by_independent_key(event_hash[n], trusted_metadata)
~~~

Never hash un-canonicalized ad-hoc strings, never embed raw customer values just to compute hashes, and never mistake bare SHA-256 chains for cryptographic signatures. Specify **canonical schemas, ordering, key custody, rotation, batch boundaries, verification/recovery**, and missing-event gap checks. A **signed log** proves integrity *within* captured batches—never proving uncaptured external operations were logged.

### Incident Chain of Custody

Investigations require **`evidence_ref`, source, timestamp, collector ID, integrity verification, operator/reviewer, export events, and storage location**. Chat screenshots or pasted snippets lack the provenance and chain of custody of protected source artifacts.

## 24. Encryption, Storage Isolation, and Audit Access Control

| Component | Controls to Assess |
| --- | --- |
| **Source DB audit logs** | File/log ACLs, serialization configs, TLS transport, rotation. |
| **Collector** | Workload identity, source allowlists, schema validation, bounded retries. |
| **Broker/queue** | Encryption in transit/at rest, retention, DLQs, replay/dedup, safe payloads. |
| **Audit storage** | At-rest encryption, scoped KMS keys, separated append/write/read roles. |
| **Search/index** | Field masking, query auditing, tenant/risk isolation, query caps. |
| **Investigator role** | JIT approval, case scope, export limits, audit-of-audit. |
| **Backups/DR** | Protected copies, key recovery, immutable windows, anti-resurrection gates. |
| **Alerts** | Zero raw PII in alert payloads; authorized recipients only. |
| **Evidence exports** | Narrow queries, watermarked manifests/receipts, short TTLs, cleanup. |

### Never Turn SIEM into a Personal Data Lake

Log pipelines readily index **usernames, IPs, record IDs, SQL literals, and exception stacks** across services—retaining them far longer than source DBs. Enforce **purpose-bound retention, masking, tiered storage, export controls, access reviews, and result minimization**.

### Auditing the Auditors

Who **queried audit logs about employees/customers**, exported results, created share links, or edited retention? Log **audit-of-audit metadata** in an isolated protected store or tightly safeguarded loop—preventing **infinite recursion** when reading audit records logs more reads.

### KMS and Keys

Never log **DEKs, KEKs, raw key bytes, or API secrets** inside audits. Track **key grant/rotate/revoke/decrypt metadata** at infrastructure logs and audit access. Never destroy shared keys to "erase one person's audit logs" without reviewing **key scope, valid holds, and collateral evidence loss**.

## 25. Evidence Levels: What Can Auditing Actually Prove?

Not all evidence carries equal weight. Relying solely on app logs misses DBA `SELECT`s; relying solely on native DB logs misses business intent and export recipients.

| Evidence State | Definition | Example |
| --- | --- | --- |
| **`OBSERVED_NATIVE`** | Captured directly by configured DB/server/cloud audit source. | Role ran a statement on table X. |
| **`OBSERVED_APPLICATION`** | App recorded decision/outcome with verified correlation. | Agent authorized to view booking under `ticket_ref`. |
| **`RECONCILED`** | Two+ sources match across IDs and transactions. | App export X matches DB query, object creation, and recipient receipt. |
| **`DECLARED`** | Owner/vendor assertion regarding audit/retention behavior. | Vendor states plan audits all queries. |
| **`INFERRED`** | Deduced from privileges/coverage without a direct event. | Role holding `SELECT` could read table. |
| **`PARTIAL`** | Only subset of steps or targets observed. | Backup created; recipient location unverified. |
| **`UNKNOWN`** | Lacks sufficient valid evidence. | DB proxy bypassed or logs purged early. |
| **`NOT_APPLICABLE`** | Clearly out of scope with documented rationale. | Public reference table without PII under policy. |

### Four Verification Questions

1. **Which source captures this event class?** Triggers, native logs, apps, DDL/control-plane, or export services?
2. **Is the collector actually ingesting reliably?** Are heartbeats, gaps, lag, and drop metrics healthy?
3. **Are events bound to trusted principal/tenant/purpose?** Which authorities supply them?
4. **What exact step does the event prove?** Attempt, query completion, transaction commit, bytes delivered, confirmed deletion, or admin approval?

### Avoid False Certainty

`outcome=SUCCESS` means nothing without specifying **which milestone succeeded**. Use explicit states: `AUTHORIZED`, `SQL_ATTEMPTED`, `QUERY_SUCCEEDED`, `ROW_CHANGE_COMMITTED`, `EXPORT_CREATED`, `EXPORT_DELIVERED`, `DELETE_ACCEPTED`, `DELETE_VERIFIED`, `FAILED`, `UNKNOWN`. Define the state machine before building dashboards.

## 26. Retention for Database Audit Trails

Audits need enough history for **security investigations, abuse detection, disputes, and evidence obligations**, without slipping into **unbounded ownerless hoarding**. Retention schedules depend on data classes, risk, contracts, and legal context—no single day count applies universally.

| Audit Category | Retention Objective | Constraints to Balance |
| --- | --- | --- |
| **Access decision metadata** | Investigate reads and policy denials. | IP/actor/object refs stay linkable to individuals. |
| **DML change metadata** | Trace integrity, deletions, and corrections. | Record refs may point to already-erased business records. |
| **Privilege/DDL/control-plane** | Prove who altered roles/configs. | Critical evidence; tamper alerts and risk-matched retention. |
| **Bulk export events** | Investigate exfiltration or disclosures. | Retain counts/destinations, never raw exported payloads. |
| **Auth failures** | Detect credential attacks. | High volume, IP/device metadata, alert noise. |
| **Temporary raw query capture** | Approved forensic deep dives. | Short TTL, isolated zone, formal approval, cleanup. |
| **Immutable audit backups** | DR and evidence integrity. | Lock windows, holds, key lifecycles; forbids general reuse. |
| **Incident evidence cases** | Preserve case records. | Scoped holds, custody tracking, expiry reviews. |

### Event-Level TTL vs. Storage-Level Retention

Partitioned/WORM storage prevents early single-event deletion. Design **retention schedules, immutable lock windows, hold overrides, view controls, and key scoping** upfront—never pick arbitrary multi-year WORM locks and later claim data minimization is impossible.

### How Long Is "Long Enough"?

Weigh **detection lookback, legal/compliance expectations, recovery horizons, incident dwell time, dispute windows, storage cost, and data-subject impact** with documented owners. For high-volume logs losing investigative value over time, **tier, archive, or aggregate** per policy—ensuring aggregation preserves needed proof and never drops held events.

### Avoid Ad-Hoc "Just in Case" Copies

Thirty days of audit logs often scatter across **source hosts, shipper buffers, queues, SIEM hot indexes, cold archives, and backups**. Register **owners, encryption, ACLs, and expiry** at every hop instead of merely adding a SQL `TTL`.

## 27. Audit Logs and Personal Data Erasure Requests

When business records undergo valid deletion, audits may still need to retain **minimal metadata events** confirming actions and protecting integrity. However, audit retention requires an **independent purpose, schedule, and authorization**—never preserving raw pre/post business rows merely inside audit tables.

### Deletion Lifecycle Example

~~~text
T0  Appointment record R is active, generating minimal access events.
T1  Retention expiry or valid request triggers deletion of R from business data.
T2  Service checks target/purpose/holds and writes deletion intent metadata.
T3  Source rows, search indexes, caches, and copies process per manifest.
T4  Audit records per-target outcomes without copying OLD.contact_phone.
T5  Audit metadata expires under its own retention schedule,
    and is purged per policy once no valid holds remain.
T6  On backup restore, current deletion ledger prevents resurrecting R.
~~~

### Distinguishing Three Types of Deletion

| Type | Meaning | Evidence |
| --- | --- | --- |
| **Business record deletion** | Erases/restricts records in DB and downstream sinks. | Scoped target receipts, readbacks, retention states. |
| **Audit retention expiry** | Expires/purges audit events past justified schedule. | Storage/object lifecycle outcomes, hold checks. |
| **Audit correction/annotation** | Appends context for erroneous/incomplete logs. | Append superseding annotation; never silently alter originals. |

### Never Use Audits as Shadow CRM Backups

If downstream apps lose deleted fields, never mine audit warehouses as **"customer profile backups"** to restore contacts. Keeping audits strictly to opaque metadata sharply curbs misuse.

### DSAR/Access Requests Never Equal `SELECT *` on Audit Logs

Audit trails interleave **multiple data subjects, security investigations, privileged operators, IPs, and third parties**. Fulfilling privacy requests requires **strict scoping, human review/redaction, valid legal basis, and evidence**—never running unrestricted tenant-wide audit dumps for arbitrary callers.

## 28. Legal Holds and Investigative Evidence

**Legal/incident holds** require preserving defined evidence for scoped durations; they **never authorize analysts to mine raw events freely or train AI models**. Holds require:

1. Validated **`hold_ref` and issuing authority**.
2. **Target scope:** specific event IDs, classes, subjects/cases, or bounded partitions.
3. **Reason and effective timestamps** without leaking sensitive case narratives into general fields.
4. **Approvers, owners, and strict access controls**.
5. **Review/expiry/release conditions** preventing forgotten perpetual holds.
6. **Storage targets:** hot indexes, cold archives, WORM vaults, copies, and e-discovery exports.
7. **Protection:** tamper evidence, encryption, chain of custody, export receipts.
8. **Release workflow:** recompute retention eligibility and execute cleanup post-release.

### Account for Coarse Storage Granularity

When holds lock immutable partitions holding unrelated rows, manage **granularity trade-offs, access isolation, and expiry** cleanly—neither corrupting WORM storage to purge one record nor retaining all partitions forever blindly.

### Keep Incident Tickets Free of Raw Data Leaks

Incident tickets should reference **`evidence_ref`s, outcomes, time windows, and case scopes**, rather than pasting literal SQL or customer phone lists into public channels. Isolate raw forensic captures inside **restricted vaults** with dedicated custody and retention.

## 29. Audit Backups/Restores and Preventing Trail Loss

Audits may require backups for recovery, yet **naive restores can rewind audit state** alongside source DB snapshots. Attackers or broken DR runs could restore older snapshots to erase recent activity or reinstate weak policies.

### Failure-Domain Design

~~~mermaid
flowchart TD
    DB[("Source DB and transactional changes")] --> NAT["Native DB/control-plane audit"]
    DB --> OUT["Application/outbox audit"]
    NAT --> REMOTE[("Independent protected audit store")]
    OUT --> REMOTE
    REMOTE --> BACK[("Protected immutable/backup copies")]
    DEL[("Current deletion/retention decisions")] --> REST["Isolated restore and reconciliation"]
    BACK --> REST
    REST --> VERIFY{"Evidence coverage and integrity valid?"}
    VERIFY -- "No" --> HOLD["Hold, investigate gaps, mark PARTIAL/UNKNOWN"]
    VERIFY -- "Yes" --> LIVE["Approved restricted audit service"]
~~~

### Restore Guard

1. Verify **copy provenance, manifest, integrity, key availability, and retention eligibility**.
2. Restore into an **isolated environment** before opening search or bulk exports.
3. Load **current deletion/hold decisions, access policies, reviewer grants, and key rules** from authoritative independent stores.
4. Verify **event sequences, watermarks, and anchors** for gaps, truncation, or duplicates.
5. Reapply **revocations and field restrictions**, ensuring expired raw logs never reopen.
6. Verify **audit-of-audit, search ACLs, ingestion continuity, alerts, and downstream copies**.
7. Cut over solely after checks pass; document unresolved gaps as `PARTIAL`/`UNKNOWN`.

### Never Rely on Read Replicas as Audit Archives

Replicas execute identical `DELETE`s and role changes, often share retention lifecycles, and fall alongside compromised primary credentials. Ship critical evidence to a **separate protected audit sink** to survive privileged tampering or ransomware.

### Legacy Audit Backups May Retain Raw Logs

When tightening SQL statement logging, older snapshots still hold literal PII. Manage older generations with **classification, restricted restores, expiry schedules, crypto-key lifecycles, and cleanup**—never claim "audits are scrubbed" just because live collectors stopped logging raw SQL.

## 30. Controlling Audit Changes and Schema Drift

Well-audited systems routinely lose coverage post-migration:

- Adding `customer_private_notes` without enabling read auditing.
- Renaming/moving tables across schemas, breaking object match rules.
- Creating materialized views or read replicas omitted from audit coverage.
- Enabling query caches so reads bypass primary DB logs.
- Switching pools to shared service roles, breaking actor correlation.
- Upgrading DB versions and breaking audit extensions/parsers.
- Adding `Restricted` fields that triggers/loggers dump into error logs.
- Running bulk imports/migrations outside app audit paths.

### Change Gate

1. **Schema diff & classification review:** which fields are new or upgraded in sensitivity?
2. **Policy updates:** how do object/operation/role/tenant/purpose scopes shift?
3. **Native/trigger/app config diffs:** do collectors, extensions, destinations, tables, and roles stay intact?
4. **Synthetic tests:** verify `SELECT`/`UPDATE`/`DELETE`/DDL/`GRANT` in authorized sandboxes.
5. **No-secret logging checks:** verify synthetic markers never leak outside restricted vaults.
6. **Performance/reliability checks:** measure audit latency, drop rates, and collector lag.
7. **Versioned evidence:** record `change_ref`, reviewer, effective timestamp, and coverage status.

### Never Fix Failing Audits by Broadening Logging Blindly

When a new table lacks coverage, never flip on **log all statements with full bind values** just to pass a check quickly. Choose **risk-matched event types, redaction rules, and collectors**, benchmark overhead, and test FPs/FNs.

## 31. Anomaly Detection and Database Audit Alerting

Audits detect anomalies via **rules, baselines, and cross-source correlation**—remembering anomalies signal triage needs, not automatic guilt. Keep alerts data-minimal with accountable owners.

| Pattern | Signal | Notes |
| --- | --- | --- |
| **Bulk `SELECT`** | Principal queries rows/objects well above baseline. | Legitimate reporting jobs exist; bind to purpose/owner. |
| **Cross-tenant access attempts** | Denials or query shapes crossing tenant lines. | Empty RLS returns rarely emit explicit denial errors. |
| **Sudden privilege `GRANT`** | Sensitive table `SELECT` granted to new role. | Check change tickets, approvals, and effective scope. |
| **Audit disabled / collector gap** | Missing heartbeats, logging edits, queue lag spikes. | Signals outages or tampering; triage promptly. |
| **Unusual DBA activity** | Reads/exports outside JIT maintenance windows. | Separate valid maintenance from insider abuse. |
| **High-volume `DELETE`/`TRUNCATE`** | Sudden spike in destructive DML/DDL. | Scheduled purges must carry expected window/job refs. |
| **New copy destination** | Backups/exports sent to unfamiliar accounts/regions. | Correlate cloud control-plane and KMS logs. |
| **Off-hours sensitive queries** | Unusual timestamps from unknown origins. | Time alone never proves malicious intent. |
| **Multiple auth failures** | Spikes in failed logins or policy denials. | Enforce rate controls and alert deduplication. |
| **Bulk audit-store reads** | Mass search/exports spanning users/tenants. | Enforce audit-of-audit and tight access. |
| **Resurrected deleted records** | ETL/restores re-emit erased rows past watermark. | Cross-check deletion ledger and version guards. |

### Minimal Alert Schema

~~~json
{
  "alert_ref": "db-audit-alert-demo-028",
  "rule_ref": "unexpected-confidential-read-volume:v3",
  "source_ref": "db-audit-collector-demo",
  "principal_ref": "reporting-workload-demo",
  "object_class": "Confidential",
  "scope_ref": "tenant-demo-A",
  "observed_window_ref": "window-demo-028",
  "safe_count_band": "UNUSUALLY_HIGH",
  "correlation_ref": "investigation-demo-028",
  "confidence": "REQUIRES_TRIAGE",
  "owner_ref": "security-on-call",
  "evidence_ref": "protected-query-events-demo-028",
  "payload_included": false
}
~~~

Alerts never need **raw SQL containing emails, row samples, or keys/tokens**. Authorized investigators pivot to restricted evidence stores using case scope and custody tracking.

### Alert Fatigue

Alerting on every routine `SELECT` causes operators to mute rules and spikes costs. Build **context-aware thresholds per job/case/tenant/volume**, tune with synthetic fixtures and incident reviews, and measure **missed detections**, not merely alert volume reduction.

## 32. Performance, Availability, and Event Budgets

Auditing adds **I/O, CPU, log bytes, network traffic, storage, and search indexing load**; per-row triggers on high-churn tables can sharply raise transaction latency.

| Factor | Risk | Mitigation |
| --- | --- | --- |
| **Per-row triggers** | Expensive locks and latency on bulk `UPDATE`/`DELETE`. | Benchmark; prefer concise metadata, statement triggers, or CDC where apt. |
| **Full SQL logging** | Heavy I/O and literal/PII leakage. | Scoped native audits, fingerprints, safe sinks. |
| **Collector outages** | Queue backlogs, event drops, or blocked services. | Durable buffers, retention-bound DLQs, alerts, explicit failure policy. |
| **Peak exports** | Millions of events flooding pipelines. | Safe aggregate counts + targeted high-risk events when approved. |
| **High-cardinality IDs** | Bloated indexes and user linkability. | Partitioning, narrow access-controlled indexes, retention. |
| **Audit table locking** | Contention slowing business writes. | Capacity sizing; protected async collectors where valid. |
| **Large queries** | Massive SQL text capture bloating storage. | Query classes, normalized fingerprints, purposeful truncation. |
| **Cloud ingestion cost** | Unbounded over-collection and weak retention. | Risk-based event tiers, cold tiering, budget alerts. |
| **Cross-region log shipping** | Latency, egress fees, and residency rules. | Approved regions/recipients, TLS, tested recovery. |

### Never Silently Sample Critical Security Events Under Load

When shedding load, separate **uncut critical audit classes** from **aggregatable performance telemetry**. Never randomly drop `GRANT` events on sensitive roles. Coverage specs must define **event priorities, overload rules, and explicit dropped-event counters**.

### Where to Fail Closed?

Policies may mandate **failing closed** on high-risk ops (e.g., `Restricted` bulk exports) when protected audit writers go down—while halting every app transaction due to sink lag could cause catastrophic outages. Base decisions on **BIA/threat models**, durable outboxes, and clear emergency procedures; never silently degrade to fail-open without review.

### Load Testing Without Real Data

Benchmark with **synthetic datasets matching production cardinality, churn, and key skew**, tracking **p50/p95/p99 latency, I/O, event throughput, collector lag, drop rates, and recovery time**. Never copy live PII into performance labs just to stress-test triggers.

## 33. Coverage Matrix: Primary, Replicas, ETL, and Cloud Control Planes

Map **all live access entry points** before claiming monitoring coverage, anchored to your data inventory, copy registry, and impact classification.

| Entry Point | Example | Needed Evidence Layers | Common Coverage Gap |
| --- | --- | --- | --- |
| **App → primary DB** | Booking REST API. | Business audit + DB read/write + correlation. | Shared pool roles hide human actors. |
| **App → read replica** | Dashboard / `GET` API. | Replica native audit + app access logs. | Auditing enabled solely on primary. |
| **Scheduled ETL** | Nightly warehouse sync. | Workload identity, SQL/object logs, output receipts. | Direct read-only queries skip app logs. |
| **Data science notebook** | Analyst querying customers. | DB role/session logs + workspace/export controls. | Local notebook CSVs, shared logins. |
| **DBA console/maintenance** | Direct `SELECT`/`ALTER`/`GRANT`. | Native audit, control-plane logs, JIT approvals. | Bypasses app triggers and correlation. |
| **CDC/logical replication** | WAL reader connector. | Slot/publication/control logs, consumer registry. | Zero `SELECT` emitted while data exits DB. |
| **Backups/snapshots** | Cloud snapshot/export. | Backup API, IAM/KMS/control-plane, destination. | DB SQL logs miss storage-layer copies. |
| **Object exports** | `COPY`/unload to bucket. | DB read + storage object creation + recipient. | SQL completion != delivered file. |
| **BI/warehouse** | Querying derived tables. | Warehouse query logs + dataset lineage. | Source DB stays blind to downstream reads. |
| **Search/caches** | Reading indexed PII. | App/cache/search logs + ACL checks. | Primary DB receives zero queries. |
| **Migrations/deployments** | `ALTER TABLE`, backfills. | Change ID, DDL/native logs, deploy records. | Privileged migration roles disable triggers. |
| **DR restores** | Restoring old snapshots. | Backup logs, current deletion ledger, cutover gates. | Stale roles, logs, or records resurrect. |
| **Vendor support/managed DB** | Provider operations. | Vendor attestations, support access logs/contracts. | Limited per-action visibility for customers. |
| **External SaaS connectors** | CRM sync. | Source query + connector + SaaS receipts/copies. | Blind to onward exports/vendor backups. |

### Per-Source/Event Coverage Tracking

Track **`source_ref`, `operation_class`, `audit_mechanism`, `enabled_state`, `last_tested_at`, `evidence_ref`, `owner`, `expected_volume`, `actual_observation`, `limitations`, and `review_due`**. Never use a single global `auditing_enabled=true` flag to assume every `SELECT`, grant, and restore is covered.

### Managed Databases Are Not Automatically Complete Audits

Cloud platforms often supply control-plane API logs while **omitting per-`SELECT` data-plane logs** unless enabled or supported on that tier; conversely, SQL logs miss **snapshot copies, security group edits, and KMS policy shifts**. Verify exact tier capabilities and log **documented gaps** rather than assuming providers monitor everything.

### Third-Party Verifiability Limits

When cloud providers or vendors run backup/admin actions whose raw logs stay private, mark evidence **`DECLARED` (contract/vendor attestation)** and apply compensating controls per risk—never mislabel it `OBSERVED`, and never ship production PII to vendors just to "test auditing."

## 34. SQL: Metadata-Only Investigations Without Touching Raw PII

Queries below use the earlier `audit_secure.db_change_events` schema. They do not track `SELECT`/`GRANT` without additional native/security ingestion sources.

### 34.1. Anomalous DML Spikes by Tenant, Object, and Window

~~~sql
SELECT
    tenant_ref,
    source_table_ref,
    operation,
    database_login_role,
    COUNT(*) AS event_count,
    MIN(event_time) AS first_seen,
    MAX(event_time) AS last_seen
FROM audit_secure.db_change_events
WHERE event_time >= :approved_window_start
  AND event_time < :approved_window_end
  AND source_table_ref = :reviewed_table_ref
GROUP BY
    tenant_ref, source_table_ref,
    operation, database_login_role
HAVING COUNT(*) >= :reviewed_event_threshold;
~~~

`COUNT(*)` counts **trigger-captured row events**, not necessarily affected humans or unique SQL statements. Multi-row DML emits multiple row events, while disabled triggers/collectors leave silent gaps.

### 34.2. Detecting Uncorrelated Metadata Events

~~~sql
SELECT
    source_table_ref,
    database_login_role,
    COUNT(*) AS uncorrelated_events
FROM audit_secure.db_change_events
WHERE event_time >= :window_start
  AND event_time < :window_end
  AND trusted_request_ref IS NULL
GROUP BY source_table_ref, database_login_role
ORDER BY uncorrelated_events DESC;
~~~

Missing `request_ref` may reflect **DBA maintenance, migrations, batch jobs, or broken context propagation** rather than malice. Classify **human/admin/service/maintenance paths** before mandating request correlation across every role.

### 34.3. Tracing Changes on an Authorized Object

~~~sql
SELECT
    event_id,
    event_time,
    source_table_ref,
    operation,
    changed_field_names,
    database_login_role,
    trusted_request_ref,
    policy_ref
FROM audit_secure.db_change_events
WHERE tenant_ref = :authorized_tenant_ref
  AND record_ref = :verified_scoped_record_ref
  AND event_time >= :approved_start
  AND event_time < :approved_end
ORDER BY event_time, event_id;
~~~

**Investigative queries require active cases, verified tenant/object scopes, and reviewer privileges**—never let callers swap parameters to browse arbitrary records, and audit every audit query per policy.

### 34.4. Never Run Direct SQL `DELETE` on Expired Audits

~~~sql
-- Generates CANDIDATES solely for lifecycle-controller review.
SELECT
    retention_ref,
    source_table_ref,
    MIN(event_time) AS oldest_event,
    MAX(event_time) AS newest_event,
    COUNT(*) AS candidate_count
FROM audit_secure.db_change_events
WHERE event_time < :reviewed_retention_cutoff
GROUP BY retention_ref, source_table_ref;
~~~

**Never execute direct `DELETE` solely from this output.** Lifecycle controllers must verify **active retention schedules, legal holds, incident freezes, copy locations, WORM locks, and deletion authority**—never drop date partitions holding active cases under legal hold.

### 34.5. Reconciling Native `SELECT` Logs vs. Application Audits

Assuming hypothetical normalized audit tables:

~~~sql
-- Hypothetical normalized audit sources, not tables created above.
SELECT a.correlation_ref, a.actor_ref, a.purpose_ref, n.db_role
FROM app_read_audit AS a
LEFT JOIN native_db_access_audit AS n
  ON n.correlation_ref = a.correlation_ref
 AND n.source_object_ref = a.expected_object_ref
WHERE a.event_time >= :window_start
  AND a.event_time < :window_end
  AND n.event_ref IS NULL;
~~~

Mismatches represent **investigation candidates**, not automatic proof that "the app read without DB auditing": cache hits, missing correlation IDs, alternate replicas, ingestion lag, or intentional native audit filters all cause mismatches. Verify **sources and timing** before declaring failure.

## 35. Policy YAML: Purpose, Coverage, and Lifecycle

This YAML is **illustrative policy-as-data**, not direct PostgreSQL/`pgAudit`/cloud config. Translate and verify it across **DB logging, grants, app audits, collector rules, and lifecycles**.

~~~yaml
policy_id: classified_database_audit
policy_version: 4
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Database
topic: Database audit
default_audit_decision: require_scoped_evidence
owners:
  data: database_data_owner
  platform: database_platform_owner
  security: security_operations_owner
  privacy: data_protection_governance
  evidence: independent_audit_custodian
scope:
  instances:
    - approved_primary_db
    - approved_read_replicas
    - approved_analytics_copy
  include_admin_and_control_plane: true
  include_application_and_direct_db_paths: true
  unknown_data_classification: review_as_high_risk
event_requirements:
  - operation: SENSITIVE_READ
    sources:
      - native_db_or_equivalent_access_audit
      - verified_application_decision
    fields:
      - actor_or_workload_ref
      - database_principal
      - object_class
      - query_fingerprint_if_safe
      - purpose_and_policy_ref_if_verified
      - event_time_and_correlation
      - scoped_outcome
  - operation: SENSITIVE_DML
    sources:
      - committed_row_change_or_cdc
      - verified_application_audit
    fields:
      - opaque_record_ref
      - tenant_scope_ref
      - changed_field_names
      - transaction_ref
      - safe_event_outcome
  - operation: PRIVILEGE_AND_DDL
    sources:
      - native_database_security_audit
      - change_control_approval
    fields:
      - grantor_and_grantee_refs
      - object_and_privilege_class
      - action_and_outcome
      - approved_change_ref
  - operation: BACKUP_AND_RESTORE
    sources:
      - verified_control_plane_audit
      - protected_recovery_manifest
    fields:
      - copy_ref
      - destination_ref
      - key_access_ref
      - independent_deletion_ledger_watermark
      - restore_validation_ref
prohibited_data_in_general_audit:
  - raw_password_and_api_token
  - private_key_or_dek_material
  - full_customer_record_or_support_note
  - raw_query_literals_and_binds
  - full_export_body_and_document
  - arbitrary_exception_payload
attribution:
  require_verified_workload_identity: true
  correlate_app_actor_from_trusted_source: true
  never_trust_client_declared_role_or_tenant: true
  database_session_context_is_not_authorization: true
protection:
  encrypt_in_transit_and_at_rest: true
  separate_write_read_retention_and_key_roles: true
  restrict_audit_search_and_exports: true
  monitor_audit_configuration_changes: true
  independent_failure_domain_for_critical_evidence: true
  tamper_evidence_design_ref: approved_audit_integrity_plan
retention:
  schedule_ref: classified_database_audit_schedule
  event_class_specific_retention: true
  hold_review_required: true
  raw_forensic_capture_requires_exception: true
  raw_capture_expiry_required: true
  inventory_hot_cold_queue_and_backup_copies: true
restore:
  require_source_integrity_verification: true
  require_current_grants_and_deletion_reconciliation: true
  prevent_unapproved_raw_log_resurrection: true
  require_audit_sequence_gap_checks: true
assurance:
  declare_coverage_by_entrypoint_and_event: true
  synthetic_sensitive_marker_tests: true
  periodic_privilege_change_and_select_tests: true
  monitor_collector_lag_and_drop_count: true
  status_values:
    - OBSERVED
    - RECONCILED
    - DECLARED
    - PARTIAL
    - UNKNOWN
review_triggers:
  - sensitive_schema_or_classification_change
  - new_replica_read_endpoint_or_export_job
  - database_upgrade_or_audit_extension_change
  - new_admin_or_bypass_role
  - change_to_audit_collector_or_retention
  - security_incident_or_bulk_export_anomaly
  - backup_restore_or_service_migration
~~~

### Policy Files Are Not Enforcement

Writing `prohibited_data_in_general_audit` in YAML will never stop Postgres statement logs from writing literals or block DBAs reading replicas. Enforce **source settings tests, collector schema validation, role controls, and incident evidence**. Whenever engines cannot emit an event type, mark `UNSUPPORTED`/`UNKNOWN` and add compensating controls instead of fabricating synthetic native events.

### Separate Audit Policies from Data Access Policies

**Audit policies** define *what evidence to record*; **access policies/RLS/projections** define *which actions are permitted*. They complement each other—never cite `audit_enabled` to justify granting `SELECT` on `Restricted` records.

## 36. KPIs and Database Audit Monitoring

| KPI | What It Measures | Limitations |
| --- | --- | --- |
| **Critical object coverage** | `Confidential`/`Restricted` assets wired to required audit sources. | Incomplete inventories skew denominators. |
| **Entry-point coverage** | Evidence coverage across primary, replicas, ETL, DBA, backups, exports. | Having a path does not prove events arrive reliably. |
| **Sensitive operation coverage** | Tested `SELECT`/DML/DDL/`GRANT`/delete/restore classes. | Triggers alone exclude `SELECT`. |
| **Trusted attribution rate** | Events linking DB principal, workload, and business actor where applicable. | Client-supplied actor IDs never count as verified. |
| **Purpose correlation coverage** | Sensitive ops tied to policy/case evidence. | Presence of `purpose_ref` does not prove live approval. |
| **Collector integrity/lag** | Ingestion delay, sequence gaps, drop counts. | Blind to sources that never emitted events. |
| **Tamper-evidence validation** | Valid audit batch hashes/signatures/anchors. | Does not confirm 100% action capture. |
| **Secret/PII leak test coverage** | Synthetic markers absent from general audits. | Scanners/tests carry false negatives. |
| **Audit search compliance** | Investigators scoped/JIT-approved and audited. | Does not exclude offline leaked copies. |
| **Retention coverage** | Owners and expiries across hot/cold/queues/backups. | Config TTLs do not verify execution. |
| **Deletion/hold reconciliation** | Copies processed per schedule and valid holds. | Holds may lack review dates. |
| **Incident evidence completeness** | Critical timelines combining multiple sources and clear gaps. | 100% tracked cases != every fact known. |

### Example Formulas

~~~text
critical_object_audit_coverage =
  discovered_sensitive_db_objects_with_tested_required_event_paths
  / discovered_sensitive_db_objects_in_scope

verified_actor_correlation_rate =
  scoped_events_with_authenticated_business_or_workload_attribution
  / scoped_events_that_require_actor_correlation

audited_entrypoint_coverage =
  discovered_db_data_paths_with_tested_evidence_sources
  / discovered_db_data_paths_in_scope

audit_copy_lifecycle_coverage =
  discovered_audit_copies_with_owner_and_verified_retention_plan
  / discovered_audit_copies_in_scope

critical_event_ingest_rate =
  critical_test_events_verified_in_protected_store
  / critical_test_events_emitted_under_controlled_test
~~~

### Never Turn `0/0` into `100%`

When denominators have zero observations, report **`NO_DATA`/`NOT_APPLICABLE`** alongside cohort, window, and discovery sources. Always separate **configured, tested, and live observed coverage**. Missing native `SELECT` logs on a read replica stays a **gap** rather than passing because primary is audited.

### Minimal Dashboard

Display **event rates by class/tenant tier/entry point, ingestion lag, missed heartbeats, privileged actions, overdue copy counts, unknown coverage gaps, integrity verification failures, and triage owners**. Keep raw SQL literals, personal IDs, and sensitive values off general dashboards.

## 37. Database Audit Test Matrix

Tests must prove **accurate event types, proper scope, zero raw data leaks, trusted attribution, and honest coverage claims**. Use **synthetic fixtures**, fake tokens, and test tenants—never log real customer records just to test detectors.

| Category | Scenario | Expected Result |
| --- | --- | --- |
| **Asset scope** | New `Confidential` table added. | Inventory updated; read/DML paths reviewed and tested. |
| **Unlabeled column** | New JSONB field potentially storing PII. | Classification reviewed; full JSON never auto-logged. |
| **Sensitive `SELECT`** | App role queries view containing customer fields. | Native/app read evidence recorded without raw values. |
| **`SELECT` via replica** | Reporting queries read-only replica. | Replica coverage verified or explicit gap documented. |
| **`SELECT` via cache** | Profile served from cache skipping DB. | App/cache read audited appropriately; zero fake DB `SELECT`s. |
| **Single-row DML** | Authorized `appointment_status` update. | Committed mutation logs `record_ref`, field name, correlation. |
| **Bulk DML** | Multi-row `UPDATE` statement. | Accurate volume/count evidence matching mechanism; no inflated claims. |
| **Insert and delete** | Booking created, later validly erased. | Metadata logged without raw `OLD`/`NEW` payloads. |
| **Rollback** | `UPDATE` followed by `ROLLBACK`. | In-transaction trigger rolls back; failed attempts captured externally if required. |
| **Deadlock/retry** | First attempt fails, retry commits. | Separates attempts/retries/commits without double-counting changes. |
| **Idempotent outbox** | Relay crashes post-send before ack. | Collector deduplicates via `event_ref` + trusted source. |
| **Failed authorization** | User A queries tenant B's booking. | Denied pre-DB; safe refusal logged without existence leak. |
| **RLS empty result** | RLS filters every row from `SELECT`. | SQL success never misreported as delivered authorized data. |
| **RLS superuser bypass** | Privileged admin queries table. | Threat model/coverage flags bypass; native privileged logs run. |
| **Wrong DB role** | App connects under elevated role. | Privilege/role drift alert fires for review. |
| **Shared connection** | Users A and B reuse pooled connection. | Correlation never bleeds A to B; transaction state resets. |
| **Spoofed GUC** | Client sets fake `app.actor_ref`. | Ignored as authenticated identity/authorization. |
| **Direct DBA `SELECT`** | DBA queries table bypassing apps. | Native/privileged audit captures or explicit gap recorded. |
| **DDL** | `ALTER TABLE` adds free-text column. | Native DDL event + approval logged; schema drift checked. |
| **DCL** | `GRANT SELECT` on `Restricted` table. | Grantor/grantee/object/approval/ref logged + alerted. |
| **Audit disabled** | Privileged user disables triggers/extensions/shippers. | Independent change event + missed heartbeat alert fire. |
| **Unconfigured replica** | Primary audited; replica silent. | Coverage dashboard refuses 100%. |
| **Logical replication** | CDC pulls rows from WAL. | Slot/publication/config/consumer evidence tracked rather than fake `SELECT`s. |
| **Bulk export** | Worker generates CSV from query. | Correlates DB read + artifact creation + recipient receipts. |
| **Canceled export** | API starts job that aborts mid-way. | Never marks delivered; status stays `FAILED`/`PARTIAL`. |
| **Unauthorized recipient** | Export targets user-supplied URL. | Denied pre-query/egress; zero materialized copies. |
| **Statement literals** | Query passes fake email/token in `WHERE`. | Excluded from general logs/SIEM; isolated capture only if approved. |
| **Driver exceptions** | DB error embeds query payload text. | Safe error category emitted without raw SQL/credentials. |
| **Changed-field audit** | Contact phone updated. | Logs column name only, never `old_phone`/`new_phone`. |
| **JSONB mutation** | Large nested document modified. | Never serializes full nested payload to audits. |
| **Credential leak** | Synthetic DB password passed during call. | Native/collector rules strip passwords/tokens. |
| **Principal identity** | Pool connects via service role. | Links human actor from trusted app audit without guessing. |
| **Privilege escalation** | `SET ROLE` or group membership shifts effective rights. | Role/control event triggers reviewer triage. |
| **Control-plane backup** | Cloud API snapshots DB outside region. | Snapshot/IAM/KMS/control-plane audit alerts. |
| **KMS failure** | Audit store encryption key unreachable. | Follows fail/queue policy; never falls back to plaintext. |
| **Collector delay** | Queue backlog grows. | Lag/heartbeat alerts fire; no silent green health. |
| **Collector drops** | Full queue drops critical events. | Detected/flagged gap; critical events protected from arbitrary sampling. |
| **Audit tampering** | Attempted edit on source DB audit table. | Restricted grants + independent integrity anchors detect/block. |
| **Hash-chain validation** | Event tampered while anchor intact. | Integrity verification fails; triggers key/anchor review. |
| **Audit-of-audit** | Investigator downloads multi-tenant report. | Reviewer reads/exports audited and permission-checked. |
| **Audit tenant isolation** | Tenant A reviewer queries B's logs. | Denied or safely aggregated without leaks. |
| **Retention expiry** | Audit partition reaches TTL. | Hold/recovery checks pass prior to lifecycle receipt. |
| **Legal hold** | Investigation locks select audit events. | Only scoped target held; never opens general reads. |
| **Hold release** | Legal hold lifted. | Recomputes expiry, purges per policy, logs evidence. |
| **DSAR request** | Subject requests data action. | Scoped/reviewed safely; never dumps raw multi-user audit logs. |
| **Backup restore** | Restores audit snapshot carrying old verbose logs. | Isolated restore applies current ACLs/retention before serving. |
| **Deleted record resurrection** | Business DB snapshot pre-deletion restored. | Deletion ledger blocks serving erased rows. |
| **Clock skew** | App and DB clocks drift. | Relies on correlation + source/collector timestamps + causality. |
| **Post-failover dedup** | Collector receives duplicate events from primary/replica. | Preserves source identity/event IDs for accurate dedup. |
| **Managed cloud limits** | Tier lacks native `SELECT` SQL auditing. | Marked `DECLARED`/`UNKNOWN` with compensating app/proxy logs. |
| **Performance pressure** | Bulk `UPDATE` spikes trigger p99 latency. | Benchmarked/sized with explicit policy before tuning. |
| **Collector outage handling** | Audit sink down during high-risk export. | Follows approved fail-closed or buffered policy with alerts. |
| **AI training logs** | Devs attempt fine-tuning on audit corpus. | Separate purpose/recipient gate denies unauthorized reuse. |
| **Test data leakage** | CI logs capture production snapshot. | Blocked; synthetic fixtures and cleanup enforced. |

### Three Milestones on One Action

On a successful `UPDATE`, distinguish **app `ALLOW` → DB row commit → collector ingestion**. On failures, expect **authorization attempted/denied** or **DB statement failed**, with zero **committed row changes**. Negative tests must assert **zero unauthorized reads/mutations/egress**, not merely HTTP 403.

### Testing Audit Status Accuracy

A DML event persisted in a committed outbox awaiting relay holds **`COMMITTED_PENDING_DELIVERY`** status until the protected store confirms **`INGESTED`**. When SIEM rules evaluate incomplete data, output findings with **coverage gaps, lag, and confidence**, never faking a seamless timeline.

## 38. Gherkin: Acceptance Criteria for Accountable Database Auditing

~~~gherkin
Feature: Minimal, attributable and protected database audit

  Scenario: A sensitive read has trustworthy correlation
    Given an authenticated support agent requests an authorized booking
    And the booking contains confidential contact information
    When the application reads a minimal projection
    Then an application access decision is recorded
    And the configured database read audit is correlated where supported
    And raw contact values are not copied into general audit events

  Scenario: A row update records changed field names only
    Given an authorized agent updates a booking status
    When the database transaction commits successfully
    Then the committed change evidence identifies the booking reference
    And it includes the changed field name
    And it does not contain the old or new customer contact values

  Scenario: A rolled back update is not reported committed
    Given an update trigger records changes inside a transaction
    When the transaction is rolled back
    Then its in-transaction audit rows are not persisted as committed changes
    And required failed-attempt evidence comes from an independent path

  Scenario: A SELECT cannot be audited only with DML triggers
    Given a confidential table has INSERT UPDATE DELETE row triggers
    When a reader issues SELECT against that table
    Then the trigger is not treated as a SELECT audit source
    And required read evidence is tested through an appropriate mechanism

  Scenario: Connection pooling does not misattribute the next actor
    Given actor A and actor B use the same connection pool
    When their requests execute in separate transactions
    Then correlation is scoped and reset for each transaction
    And database session metadata alone is not trusted as end-user identity

  Scenario: Client-supplied tenant and actor values cannot grant access
    Given a caller submits a forged tenant and actor reference
    When the policy enforcement point evaluates a read request
    Then verified authentication and authorization determine the scope
    And the forged values cannot authorize another tenant's data

  Scenario: RLS does not claim an access denial from an empty result
    Given PostgreSQL RLS filters rows outside the reader's tenant
    When the reader executes a syntactically valid SELECT
    Then the test verifies that unauthorized rows are not returned
    And a successful empty SELECT is not mislabeled an explicit DB denial

  Scenario: A DBA bypass of application code remains observable
    Given a privileged DBA can query a sensitive table directly
    When the DBA accesses the database outside application endpoints
    Then native or independent privileged access auditing is checked
    And any unobservable activity is recorded as a coverage gap

  Scenario: A GRANT on a restricted table is recorded
    Given a privileged operator changes SELECT permissions
    When the database applies the GRANT
    Then the object, role, action, approval and outcome have evidence
    And the role change is subject to independent review

  Scenario: Sensitive SQL literals are excluded from general logs
    Given a synthetic query contains a distinctive fake token marker
    When a database statement and error logging path are exercised
    Then general log sinks contain safe metadata only
    And the marker is not copied into unauthorized audit destinations

  Scenario: A collector outage is not silent
    Given a required database audit source is producing critical events
    When the external collector becomes unavailable
    Then delivery backlog or loss is explicitly detected
    And critical operations follow the documented fail or buffer policy

  Scenario: An event is deduplicated after relay retry
    Given a committed safe audit outbox event has a stable event reference
    When its relay retries delivery after a network timeout
    Then the protected audit store accepts an idempotent result
    And the same event is not counted twice as distinct business changes

  Scenario: Audit retention cannot silently erase held evidence
    Given a scoped set of audit events is under an authorized hold
    When the scheduled retention worker evaluates expiry
    Then affected evidence is retained under restricted access
    And other eligible copies follow their approved lifecycle

  Scenario: Restoring an old audit backup does not restore stale permissions
    Given an audit backup contains old viewer grants and raw log versions
    When the backup is restored into an isolated environment
    Then current access and retention decisions are reconciled
    And old raw logs are not automatically republished to general search

  Scenario: Native SQL evidence is not confused with export delivery
    Given a database SELECT completes for a report worker
    But the report export fails before reaching its recipient
    When the audit timeline is reconciled
    Then SQL completion and export failure are recorded separately
    And the system does not claim successful data delivery

  Scenario: A read replica is included in coverage assessment
    Given reporting queries use a read-only replica
    And only the primary database has native auditing enabled
    When the audit coverage report is prepared
    Then the replica is listed as an unverified read entry point
    And read coverage is not reported as complete

  Scenario: Audit access itself is restricted and observed
    Given an investigator requests sensitive audit records
    When the investigator queries the audit store
    Then current incident scope and reviewer permissions are enforced
    And the audit search or export has its own safe evidence

  Scenario: Redaction does not create a new shadow customer database
    Given an audit trigger can inspect OLD and NEW rows in memory
    When a confidential field is updated
    Then the persisted event contains an allowed field-name summary
    And complete OLD and NEW JSON payloads are not retained
~~~

**These scenarios are sample acceptance criteria, not executed test runs.** Map every scenario to its **native/app/collector source, test fixture, expected evidence, negative side effects, policy version, and limitations**. Never fake events to pass checks for capabilities an engine/vendor lacks.

## 39. End-to-End Walkthrough: Auditing Multi-Tenant Booking Data Access

### 39.1. Context and Data Sources

A multi-tenant booking platform comprises:

- **Booking API:** reads, creates, updates, and cancels bookings.
- **Customer Data Service:** contacts, masked views, retention.
- **Support Console:** case-assigned agents viewing purpose-scoped fields.
- **Reporting Worker:** aggregates bookings and cancellations by tenant/location.
- **PostgreSQL Primary:** `booking_appointments`, `customer_contacts`, `support_notes`, `deletion_decisions`.
- **Read Replica:** serves lagging dashboards/BI.
- **Redis/Search:** appointment caches and support indexes.
- **ETL/CDC:** populates warehouse aggregates and syncs data products.
- **KMS/Backups:** encryption, snapshots/PITR, restores.
- **Audit Pipeline:** native DB audits, app outbox, cloud IAM/KMS logs, protected collector.

Data fields:

~~~text
tenant_ref, booking_ref, customer_ref,
customer_email, customer_phone, address,
appointment_status, appointment_time,
location_code, support_note,
assigned_agent_ref, retention_ref,
deletion_version, updated_at
~~~

**Goal:** safeguard `Confidential` customer records, track **who holds read/write access, bulk queries, privileged changes, retention/deletions, and backups**, without turning audit logs into copies of all emails/phones/notes.

### 39.2. Flawed Initial Audit Design

Proposed setup:

~~~text
1. Attach an UPDATE trigger to appointments logging full OLD/NEW JSON.
2. Skip SELECT auditing because SELECT modifies zero rows.
3. Have every API connect as database_admin for simplicity.
4. Store actor_id in a pooled session variable.
5. Never reset actor_id between requests.
6. Enable full statement logging on primary with bind parameters.
7. Skip audit coverage on read replica, Redis, and warehouse since primary is audited.
8. Keep audit tables in the same DB where DBAs can DELETE rows.
9. Allow all engineers to search the audit dashboard for debugging.
10. Retain audits forever "for security."
11. On user deletion, log the full OLD row to prove erasure.
12. Silently drop triggers whenever latency rises without telling reviewers.
13. Treat SQL SELECT completion as proving reports reached partners.
14. During DR restores, reinstate old audit grants and stale logs too.
15. Accept a ticket screenshot as complete audit proof.
~~~

### 39.3. Risk Analysis and Fixes

| Mistake | Consequence | Sound Design |
| --- | --- | --- |
| **Trigger logs full `OLD`/`NEW`** | Sensitive shadow DB, hard to purge, easy leaks. | `record_ref`/changed fields/policy/outcome; isolate rare forensics separately. |
| **Zero `SELECT` auditing** | Blind to bulk reads and exfiltration. | Native read logs + app read decisions + export evidence. |
| **Apps run as DB admin** | Over-privileged, skips RLS, can wipe audits. | Scoped roles, column/view grants, privilege drift alerts. |
| **Trust session `actor_id`** | Spoofing and cross-request pool bleed. | Verified app actors + tx correlation + independent source identity. |
| **Full SQL/bind logs** | PII/tokens flooded into SIEM. | Fingerprints, scoped native audits, synthetic marker tests. |
| **Primary-only audits** | Replicas, ETL, caches, and backups invisible. | Full per-entry-point coverage matrix. |
| **Audits live inside source DB** | Compromised DBAs wipe or disable logs. | Independent protected collectors and tamper evidence. |
| **Open SIEM searches** | Employees mine customer data via logs. | JIT, case scopes, audit-of-audit. |
| **Indefinite retention** | Over-retention and proliferating copies. | Schedules, holds, storage lifecycles. |
| **Logging full rows on delete** | Erased data survives inside audits. | Deletion manifests and per-target receipts without raw bodies. |
| **Silent trigger disable** | Blind evidence gaps. | Change audits, reviews, benchmarks, alerts. |
| **SQL success = delivered** | False delivery claims. | Correlate export artifacts + destination receipts. |
| **Restoring stale grants/logs** | Exposes logs and resurrects erased records. | Reconcile current policies/ledgers prior to serving. |
| **Screenshot-only proof** | Weak provenance and integrity. | Protected source artifacts, custody chains, refs. |

### 39.4. Optimized Per-Path Design

| Use Case | Enforcement | Audit Source | Event Metadata |
| --- | --- | --- | --- |
| **Support reading booking** | Current case assignment, verified tenant/field projection. | App access event + native `SELECT` on primary/replica. | Actor/case, tenant, object/view, policy version, access outcome. |
| **Customer updating booking** | Object/tenant authz, optimistic locking. | App outbox + DB trigger/CDC. | `booking_ref`, changed fields, request, committed/retry states. |
| **Reporting aggregates** | Approved reporting view, row/date windows. | Native queries + ETL/export outcomes. | Principal, purpose, data product, count band, destination. |
| **Admin `GRANT`/DDL** | Change control, least privilege, JIT/SoD. | Native DDL/DCL + cloud logs + approvals. | Grantor/grantee/object, `migration_ref`, outcome. |
| **Retention purges** | Current expiry/hold/deletion manifests. | App intent/outcomes + DML/backup lifecycles. | `manifest_ref`, per-target status, record class, reason. |
| **DR restores** | Isolated restore, current deletion policy, IAM recheck. | Cloud/key/restore logs + independent ledger. | `copy_ref`, incident, key grants, watermarks, test outcomes. |

### 39.5. Correlation and Independent Evidence Flow

~~~mermaid
sequenceDiagram
    actor U as Verified support actor
    participant API as Booking API / PDP
    participant DB as Primary or replica DB
    participant N as Native audit source
    participant A as Safe app audit/outbox
    participant C as Independent audit collector
    participant SIEM as Protected investigation
    U->>API: Read authorized booking by case
    API->>API: Verify tenant, assigned case, purpose
    API->>A: Safe read decision and correlation ref
    API->>DB: Query minimal authorized projection
    DB->>N: Native read activity if configured
    DB-->>API: Scoped record result
    API->>A: Safe service completion outcome
    A->>C: Idempotent metadata delivery
    N->>C: Protected DB audit transport
    C->>C: Validate source and schema, deduplicate
    C->>SIEM: Query fingerprint + actor/purpose correlation
    SIEM-->>U: No privileged audit details sent to end user
~~~

Whenever an engine or managed tier cannot record native `SELECT`s, collectors **must never fabricate fake native `SELECT` evidence**. Record **read source `UNSUPPORTED`/`UNKNOWN`** and deploy **app/proxy compensating controls** with transparent limitations.

### 39.6. Illustrative Incident Timeline

1. **09:00:** Normal reporting job queries 20,000 aggregate rows from an approved view.
2. **09:05:** A new role receives `GRANT SELECT` directly on raw `customer_contacts` lacking a valid `change_ref`.
3. **09:07:** From a read replica, the same workload identity issues rapid `SELECT`s against raw tables.
4. **09:08:** App dashboards show only `reporting_service`, missing human attribution.
5. **09:09:** Native auditing is disabled on the replica; query logs/gateways show only fragments.
6. **09:11:** An external export object appears in an out-of-region bucket.
7. **09:13:** Security reviews `GRANT`/control-plane logs and revokes the credential/role per incident playbook.
8. **09:20:** Teams reconcile exports, recipients, copy inventories, and observed vs. potential exposure.

### Honest Investigation Findings

**Provable:** an unauthorized `GRANT` bypassed change control; the role held broadened read rights; an export object was created targeting a specific destination; replica audit coverage was missing. **Unprovable without missing logs:** exact rows read from the replica or whether recipients downloaded every byte. Report **observed transfers, maximum potential exposure, confidence, missing logs, accountable owners, and next steps**.

### 39.7. Remediation Steps

1. Contain **grants, credentials, and egress**, preserving independent evidence.
2. Audit **DB role privileges and table/column grants**, shrinking access back to minimal reporting views.
3. Configure and test **native read-replica audits** per engine capability—or deploy compensating paths and log gaps explicitly.
4. Adopt **verified request/job identities** instead of shared admin roles.
5. Verify **log redaction**, scrubbing raw SQL literals/PII from general sinks.
6. Harden **outbox/collector acks, integrity verification, and audit-of-audit**.
7. Track **downloaded copies, object versions, external recipients, and incident obligations**.
8. Enforce **schema/`GRANT`/role/config drift** inside change gates and alerts.

### 39.8. Acceptance Measurements

Post-remediation, verify **`SELECT`/`GRANT`/DDL/`UPDATE`/`DELETE` across both primary and replicas**, checking correlation sources, denied queries, secret-free logs, collector lag, backup restores, and deduplication. Saying "DB audit is on" means nothing without showing **operation × entry-point coverage** and open gaps.

## 40. Practice Exercise: Auditing a Multi-Recipient Transactional Database

### 40.1. Prompt

You oversee a multi-tenant ordering platform running **Spring Boot, PostgreSQL primary/read replica, Redis cache, event broker, warehouse ETL, cloud backups/KMS, and a CRM SaaS connector**. Table columns include:

~~~text
tenant_ref, order_ref, customer_ref,
customer_email, customer_phone, shipping_address,
order_status, payment_reference,
support_note, created_at, updated_at,
assigned_agent_ref, retention_ref, deletion_version
~~~

Roles include:

~~~text
app_api_role, reporting_role, crm_sync_role,
db_migration_role, dba_break_glass_role,
audit_collector_role, audit_reviewer_role
~~~

Current state:

~~~text
- app_api_role holds full SELECT/UPDATE on orders.
- Reporting reads the replica, yet auditing runs solely on primary.
- Triggers log entire OLD/NEW rows as JSON.
- Admins use a shared DBA login during emergencies.
- SQL logs capture bind values and exception messages.
- Audit tables live inside the source DB where app owners can DELETE.
- Nightly warehouse exports copy full customer PII.
- ETL and CRM jobs lack purpose_ref/tenant verification.
- Audits stay retained forever; all engineers can search SIEM.
- Backup restores can resurface legitimately deleted records.
~~~

### 40.2. Learner Tasks

1. Build a **data inventory and classification** covering orders, contacts, support notes, payments, retention ledgers, and audit events.
2. Define a **purpose-to-field matrix** for order fulfillment, support, reporting, CRM sync, and investigations.
3. Draft a **threat model** spanning compromised app roles, direct DBA reads, exports, log PII, tampering, and backup restores.
4. Build an **operation × entry-point coverage matrix** across primary, replicas, apps, caches, ETL, CDC, cloud snapshots, and DBA sessions.
5. Distinguish **`READ_ATTEMPT`, `QUERY_SUCCEEDED`, `DML_COMMITTED`, `EXPORT_DELIVERED`, `DELETE_VERIFIED`** and their evidence sources.
6. Design a **safe JSON event schema** with actor/workload/tenant/object/purpose/policy/correlation fields and zero raw PII.
7. Write a **PostgreSQL audit table schema** storing metadata, retention, and object scope.
8. Write an **`UPDATE`/`DELETE` trigger** omitting `OLD`/`NEW` payloads; explain rollback and privilege caveats.
9. Design **`SELECT` auditing** across primary/replicas via native/alternate sources—never calling triggers read audits.
10. Outline an **RLS + column-grant/view strategy** reducing cross-tenant and sensitive field access with bypass caveats.
11. Design a **Spring Boot business audit** verifying actors/purposes via typed DTOs free of raw payloads.
12. Add a **transactional outbox/idempotent relay** with `event_ref` and per-target outcomes; explain handling failed attempts.
13. Specify **SoD, JIT, and privilege-change auditing** across migrations, DBAs, and audit custodians.
14. Architect an **independent collector/tamper-evident pipeline** with hashes/signatures/anchors, noting threats and limits.
15. Define **encryption/KMS roles, retention schedules, hold workflows, and audit-of-audit**.
16. Design **safe error/logging** keeping synthetic tokens/emails out of general logs.
17. Trace a **bulk export evidence chain** from app verdict to DB query, artifact creation, and recipient receipt.
18. Design a **backup/DR restore guard** enforcing current deletion ledgers, role revocations, and audit sequences.
19. Write **SQL queries** spotting bulk mutations, uncorrelated records, and overdue retention candidates.
20. Author **at least 20 test cases** covering cross-tenant negatives, replica `SELECT`s, superuser/bypasses, rollbacks, `GRANT`s, SQL literals, collector outages, KMS failures, and restores.
21. Design **KPI dashboards** tracking audited entry points, critical objects, actor correlation, collector drops, secret scans, and retention coverage.
22. Write an **incident runbook** for an alert showing `reporting_role` reading raw PII from the replica.
23. Draft a **phased migration plan** to target controls without unplanned outages.
24. Distinguish **having access rights, executing a statement, returning rows, exporting an artifact, and recipient download**.

### 40.3. Layer-by-Layer Reference Guidance

| Layer | Sound Design | Avoid |
| --- | --- | --- |
| **Source DB** | Least-privilege roles, RLS/column projections, native read audits. | Shared DB admin + `SELECT *`. |
| **Application** | Verified actor/purpose/tenant, safe event DTOs, pre-read authz. | Trusting client-supplied `actor_id`. |
| **DML evidence** | Changed field names + `record_ref` + transaction outcomes. | Full `OLD`/`NEW` JSON PII. |
| **Read evidence** | Native/gateway/app logs with clear coverage. | Treating DML triggers as `SELECT` audits. |
| **Exports** | Destination registry, `artifact_ref`, count bands, receipts. | Equating SQL `SELECT` success with delivery. |
| **Audit store** | Isolated protected sink, SoD, encryption, retention. | Letting DBAs freely edit/wipe logs. |
| **Retention** | Event-class schedules, scoped holds, copies/backups. | Retaining forever "for security." |
| **Delete/restore** | Per-target deletion proof, current ledgers, IAM rechecks. | Restoring raw rows/stale grants unreviewed. |
| **Alerts** | Risk-driven anomalies and independent config alerts. | Alerting on every `SELECT` until ignored. |
| **Testing** | Synthetic markers, positive/negative checks, measured load. | Copying live customer DBs into CI. |

### 40.4. Evaluation Criteria

Strong solutions include **architecture diagrams, policy YAML, safe JSON events, SQL/Java samples, source-to-event coverage matrices, test suites, and retention/deletion runbooks**. Above all, they prove **what gets logged, what stays excluded, what observes `SELECT`, how rollbacks record, who can modify audits, and which gaps lack evidence**.

### 40.5. Extension Scenario

Suppose the primary DB fails while the read replica lags 15 minutes; the audit collector stays up, yet source outbox rows remain partially unflushed. During DR restore, reconcile **committed business watermarks, outbox replay/dedup, audit sequence gaps, active deletion decisions, role revocations, and KMS key access**. Report **`UNKNOWN`/`PARTIAL`** wherever events lack proof instead of fabricating a tidy timeline.

## 41. Common Database Audit Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| **"We have an `updated_at` column, so we have auditing."** | Misses actors, purposes, reads, grants, and history. | Proper event schemas, source coverage, provenance. |
| **"App logs cover all DB audits."** | DBAs, direct ETL, and replicas bypass apps. | Add native and control-plane audits. |
| **"DML triggers audit `SELECT`s too."** | Blind to reads, denials, and DDL. | Match audit mechanisms to operation classes. |
| **"`log_statement=all` everywhere."** | Floods logs with literals/PII/tokens and slows DBs. | Risk-based auditing, fingerprints, safe config tests. |
| **"Log full `OLD`/`NEW` row JSON."** | Builds a shadow PII store, breaking minimization. | Changed field names, opaque refs, metadata allowlists. |
| **"Log raw bind params and DB exceptions."** | Leaks credentials and PII into SIEM. | Driver/logger controls and synthetic marker checks. |
| **"Audits need no classification."** | Everyone queries linkable metadata freely. | Treat audit data as sensitive; enforce ACLs/retention. |
| **"Shared admin service account for logs."** | Weak attribution, over-privileged, skips RLS. | Workload identities, verified correlation, SoD. |
| **"Trust client-sent `app.actor_ref`."** | Callers frame other users in logs. | Server-verified identity correlated with auth verdicts. |
| **"`SET` session `actor_id` without pool reset."** | Cross-request actor bleed. | Transaction-local context + reset; never treat GUC as identity. |
| **"`current_user` inside `SECURITY DEFINER` equals caller."** | Actually resolves to definer inside function scope. | Understand `session_user`/`current_user` + trusted app audits. |
| **"RLS policies audit reads automatically."** | Zero history of reads or attempts. | Separate enforcement from evidence collection. |
| **"RLS blocks every superuser."** | `BYPASSRLS` and control planes bypass RLS. | Model privileged threats; enforce independent audits. |
| **"Empty RLS result = explicit denial."** | Misinterprets query outcomes. | Test actual visibility and authz decision logs. |
| **"Enable audits solely on primary."** | Replicas, warehouses, and caches go dark. | Per-entry-point coverage matrices. |
| **"CDC captures all access."** | Misses `SELECT`s and failed attempts. | Pair native, app, and cloud audits. |
| **"`SELECT` success = partner received data."** | Lacks export/delivery evidence. | Correlate app/export/outbound receipts. |
| **"Role with `SELECT` definitely read every row."** | Conflates potential access with observed reads. | Separate effective privileges from observed actions. |
| **"Deduplicate events solely by timestamp."** | Duplicates/drops under retries and clock skew. | Stable event IDs, source scopes, idempotent collectors. |
| **"Ignore rollbacks."** | Trigger rows vanish on rollback while claimed committed. | Outbox/CDC for commits; native streams for attempts. |
| **"Send HTTP audit before DB commits."** | Claims mutations on rolled-back transactions. | Transactional outbox or explicit intent/commit states. |
| **"Drop events silently on sink outage."** | Incomplete timelines and fake green KPIs. | Durable buffers, lag/drop alerts, explicit outage rules. |
| **"Push full request/response bodies to queues."** | Creates redundant sensitive copies. | Strict schema allowlists and opaque refs. |
| **"Broad app role owns audit triggers."** | Compromised role disables audits or tampers. | Separate ownership, tight DDL, off-host sinks. |
| **"`REVOKE FROM PUBLIC` makes tables tamper-proof."** | Owners and superusers keep full rights. | Isolated sinks, SoD, integrity anchors. |
| **"Hash chains prove zero missed events."** | Blind to unemitted events or rewritten anchors. | Protected anchors, sequence/gap checks, source coverage. |
| **"SHA-256 raw phones anonymize logs."** | Dictionary attacks and cross-log linkage. | Opaque scoped refs; avoid low-entropy raw hashes. |
| **"Let every engineer search SIEM freely."** | Insider exposure and broad tracking. | Case-scoped JIT, field masking, audit-of-audit. |
| **"Paste raw SQL and PII into incident tickets."** | Turns tickets/chat into shadow PII stores. | Safe `evidence_ref`s and isolated forensic vaults. |
| **"Keep audit logs forever."** | Bloats privacy risk, copies, and cost. | Schedules, holds, expiries, reviews. |
| **"Store full query text just to debug easily."** | Collects excess personal data outside purpose. | Scoped short-TTL captures only under case approval. |
| **"Put perpetual legal holds on entire DBs."** | Over-retention and wide access creep. | Scoped targets, owners, review/release cycles, archive ACLs. |
| **"Delete customer yet save raw `OLD` row in audit."** | Erased data persists inside logs. | Per-target deletion metadata and safe refs. |
| **"Audit existence means business record stays active."** | Mixes evidence records with operational data. | Separate read paths/purposes; block raw restoration. |
| **"Wipe audits to fulfill every privacy request."** | Can destroy legally required integrity proof. | Case-specific review, lawful scope/retention, minimization. |
| **"Cloud control-plane logs audit all SQL `SELECT`s."** | Confuses infra API logs with data-plane SQL. | Verify engine/tier capabilities and explicit gaps. |
| **"Managed vendors handle auditing completely."** | Sheds accountability over account configs. | Contracts + runtime proof + customer controls. |
| **"Enabling log redaction scrubs old audit backups."** | Legacy snapshots keep raw literals. | Copy inventories, restricted restores, expiries. |
| **"No key-recovery plan for encrypted audits."** | Locks evidence permanently during DR. | Tested key recovery and control-plane audits. |
| **"Never audit who searches audit logs."** | Investigators extract data untracked. | Audit-of-audit with recursion guards. |
| **"Sample all events under traffic spikes."** | Drops critical `GRANT`/`DELETE` evidence. | Priority tiers, headroom sizing, governed sampling. |
| **"Drop triggers to fix p99 without change control."** | Blind evidence blackout windows. | Benchmarks, rollback plans, independent change alerts. |
| **"Dashboard shows 100% because configs turned on."** | Unverified ingestion, replicas, and bypasses. | Separate configured, tested, and observed coverage. |
| **"Treat `UNKNOWN` as `PASS`."** | Masks blind spots and corrupts investigations. | Assign gap owners, evidence states, and due dates. |
| **"SQL login equals human identity."** | Pooled logins hide actual users. | Correlate authenticated apps/workloads; note limits. |
| **"Assume synchronized clocks everywhere."** | Scrambles event ordering/timelines. | Source time, receive time, tx/LSNs, causal refs. |
| **"Test only happy paths."** | Misses bypasses, rollbacks, denials, and outages. | Negative/security/resilience tests without side effects. |
| **"Use production PII to test log masking."** | Tests themselves create leaks. | Synthetic secret/PII marker fixtures. |

## 42. Database Audit Implementation and Operations Checklist

### A. Goals, Scope, and Classification

1. **Are specific audit goals defined?** Incidents, integrity, security controls, retention, change trails?
2. **Are owners assigned** across data, DB platform, security, privacy, and audit custody?
3. **Are tables, views, schemas, read replicas, warehouses, and caches inventoried?**
4. **Does classification cover fields, JSON/free text, and unknown assets?**
5. **Are operational business records separated cleanly from audit metadata assets?**
6. **Does the threat model address DBAs/superusers, compromised apps, ransomware, and insiders?**
7. **Are scopes clear across `READ`/DML/DDL/`GRANT`/auth/backup/export/restore?**
8. **Are critical tables and high-impact aggregate risks evaluated?**

### B. Evidence and Attribution

9. **Does every operation × entry point map to a real audit source?**
10. **Do reports distinguish `configured`, `tested`, `observed`, `declared`, `partial`, and `unknown`?**
11. **Does `SELECT` auditing use dedicated read mechanisms rather than DML triggers?**
12. **Are CDC/WAL clearly scoped to committed mutations rather than all reads/attempts?**
13. **Are DB principals and workload identities logged rather than guessing users behind pools?**
14. **Do actor, tenant, and purpose derive from trusted contexts rather than client inputs?**
15. **Do connection pools enforce transaction context resets and negative isolation tests?**
16. **Are custom GUCs/session metadata prevented from acting as authorization principals?**
17. **Do events include `correlation_ref`, `operation_ref`, source/collector timestamps, and tx IDs?**
18. **Do states separate attempted, denied, succeeded, committed, delivered, and verified?**
19. **Do bulk exports log artifact/recipient outcomes separately from SQL `SELECT`s?**
20. **Do role `GRANT`/`REVOKE`, audit edits, and RLS/trigger disables emit independent evidence?**

### C. Data Minimization Within Audits

21. **Do event schemas enforce field allowlists instead of dumping full `OLD`/`NEW` rows?**
22. **Are raw passwords/tokens/private keys, query bind literals, and full payloads prohibited?**
23. **Are exceptions, ORMs, SQL drivers, and error texts tested with fake markers?**
24. **Are `record_ref`, `actor_ref`, and `tenant_ref` treated as sensitive linkable metadata?**
25. **Do field-change logs capture column names/categories rather than raw values where enough?**
26. **Do general audits prefer query fingerprints over raw SQL statements?**
27. **Do rare forensic raw captures enforce formal approval, narrow scope, TTLs, and vaults?**
28. **Do alerts, tickets, and dashboards display safe refs instead of PII?**
29. **Are audit warehouses blocked from acting as customer profile backups or default AI corpora?**

### D. Security, Integrity, and Access

30. **Is SoD enforced across audit writers, readers, retention admins, key custodians, and DBAs?**
31. **Are control planes and privileged admin sessions audited independently?**
32. **Are in-transit/at-rest encryption and scoped KMS recovery plans verified?**
33. **Do independent protected sinks isolate failure and credential domains per threat model?**
34. **Do append-only/WORM stores specify lock windows, expiries, and destructive-op reviews?**
35. **Are hashes/signatures/anchors tested with protected keys and canonical serialization?**
36. **Do monitors catch gaps, drops/lag, collector heartbeats, and config drift?**
37. **Do audit viewers enforce JIT/case scopes, row/field controls, and audit-of-audit?**
38. **Is RLS verified against owners, superusers, `BYPASSRLS`, and `SECURITY DEFINER` paths?**
39. **Are uncontrolled shared admin logins and global root wildcards eliminated?**

### E. Lifecycle and Resilience

40. **Do audit classes define retention schedules, owners, and rationales instead of "forever"?**
41. **Do hot indexes, queues, staging, DLQs, cold archives, and backups carry copy registries?**
42. **Do legal/incident holds define narrow scopes, authority, and review/release cycles?**
43. **Do retention workers check holds and copy lifecycles prior to destructive purges?**
44. **Do business record deletions avoid leaving raw PII behind in audits?**
45. **Do DSAR/privacy requests evaluate audit scopes carefully instead of bulk-dumping logs?**
46. **Do DR restores reconcile current policies, roles, deletion ledgers, and sequence gaps?**
47. **Do legacy backup generations carrying raw logs follow restricted restore and expiry plans?**
48. **Have collector/KMS/storage outages been tested against high-risk failure policies?**
49. **Have p50/p95/p99 latency, throughput, I/O, and drop rates been benchmarked on synthetic loads?**
50. **Is critical `GRANT`/`DELETE`/`RESTORE` evidence protected from load-shedding sampling?**

### F. Verification and Governance

51. **Are primary/replica `SELECT`, DML commit/rollback, DDL, `GRANT`, and direct DBA sessions tested?**
52. **Are cross-tenant blocks, zero unauthorized reads, and RLS empty-result semantics verified?**
53. **Are native/app/outbox correlation, retries, and source-scoped dedup tested?**
54. **Are query and exception logs verified free of synthetic phones/tokens?**
55. **Are export artifact/recipient receipts reconciled with SQL rather than faking delivery claims?**
56. **Are trigger/extension disables and audit-of-audit tamper alerts tested?**
57. **Do reviews trigger on schema, classification, replica, role, vendor, or backup changes?**
58. **Do dashboards clearly separate `configured`, `tested`, and `observed` coverage?**
59. **Do `UNKNOWN`/`PARTIAL` items carry owners, due dates, gaps, and mitigations?**
60. **Do audit reports state engine, cloud-tier, and observation limits transparently?**

## 43. Summary

**Database auditing** supplies the evidence layer tracking **permissions and actions across databases**—spanning **reads, record/table writes, privileges, configuration edits, exports, and backups/restores**. Supporting **data classification and minimization** requires audits detailed enough for accountability and incident response without turning into **duplicate copies of personal data**.

Effective audit architectures combine **native DB audits, triggers/CDC, application business audits, cloud control-plane logs, and independent protected collectors** matched to each event class. **DML triggers cannot see `SELECT`s**, **RLS is not auditing**, **DB principals rarely identify human users**, **outboxes/CDC miss failed attempts**, and **SQL success never proves partner delivery**. State every limitation cleanly in policies and coverage matrices.

Events need **trusted actor/workload/tenant correlation, verified purpose/policy refs, opaque object refs, actions, outcomes, transactions, timestamps, and evidence sources**. Minimize **`OLD`/`NEW` payloads, SQL literals, bind values, secrets, and raw forensics**, tightly govern audit access, safeguard events with **storage/key/SoD/tamper controls**, and manage **retention, legal holds, copy lifecycles, deletions, and DR restore gates** for the audit trail itself.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, success is not **"turning on maximum logging"**, but being able to **prove accurately who touched which data class, within what scope, using which evidence, while keeping the audit store itself minimal, secure, and bounded**. Whenever read replicas, DBA sessions, vendor backups, or pipeline segments lack proof, record **`PARTIAL`/`UNKNOWN` with an owner and remediation plan** rather than claiming unverified 100% visibility.
