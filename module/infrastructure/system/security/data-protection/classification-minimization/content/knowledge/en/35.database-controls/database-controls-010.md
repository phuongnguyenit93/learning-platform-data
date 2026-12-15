# Database Export Control

## Learning Objectives

After this lesson, learners can:

- Define **Database export control**, distinguishing **permission to query**, **permission to view**, **permission to export**, **permission to share**, and **permission to retain copies**.
- Identify export vectors including `SELECT`/JDBC, `COPY`/`\copy`, `pg_dump`, database clients, ORMs, API/CSV endpoints, reporting/BI, cloud snapshots/backups, external stages, CDC, ETL, replication, search indexes, and implicit exports via logs/telemetry.
- Design export policies grounded in **data classification, purpose, tenant/subject scope, recipient, destination, format, expiration, approval gates, and effective permissions**.
- Explain why **`GRANT SELECT`, column grants, views, PostgreSQL RLS, `LIMIT`, masking, and transport encryption** each help yet **do not constitute a complete export policy**.
- Implement a **mediated export** architecture: route exports through a controlled service enforcing minimal projections, verifying approvals, writing safe audits, bounding jobs, managing artifact lifecycles, and publishing over approved channels.
- Understand effective privileges across roles, DB owners, superusers, `BYPASSRLS`, backup operators, snapshot/restore admins, file export roles, service accounts, and export bypass paths.
- Apply encryption/TLS, KMS, access isolation, short-lived signed download URLs, manifests/record counts/checksums, and artifact verification—distinguishing **integrity**, **confidentiality**, and **authorization**.
- Assess re-identification risks in name-masked CSVs, small cohorts, free-text fields, nested JSON, schema drift, dynamic SQL, and cross-system joinable datasets.
- Manage **retention, expiration, link revocation, deletion/correction propagation, and backup/archive/partner copies** of exported datasets.
- Test **allowed vs. denied paths, cross-tenant isolation, limit bypasses, export abuse, encryption, auditing, object storage, incidents, and restores** using synthetic data rather than exporting live PII.
- Build threat models, case studies, test suites, practice exercises, and checklists spanning Spring Boot, PostgreSQL, cloud, and SaaS ecosystems across the full data lifecycle.

## 1. What Is Database Export Control?

**Database export control** is the set of decisions, constraints, and observability mechanisms ensuring data extracted **beyond a database governance boundary**—into files, clients, APIs, warehouses, backups, SaaS tools, foreign regions, or external recipients—moves **strictly within approved purpose and scope**.

For example, a support agent may view **one active order** inside an app to contact the recipient. That permission **never automatically authorizes**:

- Querying every customer's phone number.
- Downloading the entire `customers` table as CSV.
- Copying a database backup to a personal cloud account.
- Mailing a report containing full addresses to an analytics vendor.
- Reusing stale exports to train AI models.
- Leaving downloaded files sitting indefinitely after the ticket closes.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, database export control ties directly to **data inventories, sensitivity labels, purpose limitation, data minimization, masking, sharing rules, retention, erasure, and protection of logs/backups/test sets**. Databases originate one or more streams, whereas **exports create brand-new data assets** outside the original protective perimeter.

> **Principle:** **Query rights != export rights.** Every egress vector must be governed by **data, actor, purpose, recipient, volume, time window, and lifecycle**; connecting cleanly or holding `SELECT` privileges never proves an export is valid.

### 1.1. Parallel Objectives

1. **Security:** Prevent unauthorized or cross-scope/cross-tenant data extraction.
2. **Minimization:** Avoid copying unneeded columns and rows.
3. **Accountability:** Prove who exported what, when, why, for whom, via which channel, and under what evidence.
4. **Data quality:** Ensure accurate business semantics free of broken joins, rows, or time cutoffs.
5. **Lifecycle:** Bind exported files to expiries, recipients, storage policies, cleanup, and updates/deletions.
6. **Operations:** Bound export cost/volume so primary transactional workloads never stall.
7. **Verifiability:** Validate positive/negative behavior without over-claiming beyond verified scope.

### 1.2. Exporting Is Far Broader Than "Download CSV"

An application may have zero **Download** buttons while data still flows out via:

- SQL clients running queries and copying grids.
- Jupyter notebooks, ODBC/JDBC drivers, and DB IDEs.
- Backups, snapshots, restores, or logical dumps.
- Logical replication/CDC and message brokers.
- Overly broad list/paginated APIs.
- BI "export underlying data" features.
- Data warehouse `UNLOAD` commands or cloud object stages.
- ETL/ELT pipelines, external tables, or foreign data wrappers.
- Logs/stack traces printing raw rows, or test fixture exports.
- AI tools querying DBs and forwarding full results to external model providers.

**Zero download buttons** never means **zero export paths**.

### 1.3. Data Plane vs. Control Plane

An operator lacking `SELECT` on sensitive tables who can snapshot and restore DBs under admin roles elsewhere still reads all records. Assessments must span:

- **Data plane:** SQL results, API payloads, event streams, exported files.
- **Control plane:** Snapshot/copy/restore APIs, replication configs, backup tools, egress networks, identity/KMS policies.
- **Metadata plane:** Query histories, object names, file paths, schema logs, counts, and audits.
- **Derived plane:** Aggregates, profiles, ML features, embeddings, and dashboards.

### 1.4. "Streaming Without Saving a File" Is Still Exporting

A client streaming rows to a workstation or external process still moves data outside the source, regardless of claims that it is "just temporary viewing." When policy forbids copying customer data onto laptops, streaming millions of rows to a SQL IDE violates that boundary.

## 2. Core Concepts and Boundaries

| Term | Meaning | Do Not Confuse With |
| --- | --- | --- |
| **Read privilege** | Permission to query database objects | Automatic export/forward rights |
| **Export authorization** | Scoped approval to create/send data copies | Unbounded `SELECT` privileges |
| **Data classification** | Sensitivity tier and category label | Automatic legal sharing permission |
| **Purpose restriction** | Processing strictly tied to approved use | Arbitrary caller-supplied purpose strings |
| **Mediated export** | Service-gated, policy-enforced export workflow | Merely putting a button on the UI |
| **Projection** | Selecting strictly required fields | `SELECT *` masked downstream |
| **Row/tenant scope** | Permitted record subset | Client-modifiable filters |
| **DLP** | Rule-based sensitive pattern detection/blocking | Guaranteeing 100% sensitive-data capture |
| **Data masking** | Obfuscating values along a view/export path | True anonymization |
| **Pseudonymization** | Swapping direct IDs for linkable tokens | Non-personal data |
| **KMS key policy** | Permission to use cryptographic keys | Business approval to share data |
| **Database dump** | Tool-generated schema/row extraction | Public-safe dataset |
| **Snapshot/backup** | Recovery image (often cluster-wide) | Routine analytical extract |
| **CDC** | Database change stream | Stripped of raw values |
| **Signed URL** | Time-limited bearer capability link | Proof recipients never forwarded files |
| **Manifest** | Dataset metadata, versions, and record counts | Cryptographic proof of untampered bytes |
| **Checksum** | Hash verifying byte integrity against reference | Proof of origin/creator authenticity |
| **Receipt/acknowledgment** | Target endpoint confirmed transfer | Proof recipient validated or erased copies |
| **Immutable archive** | WORM storage resisting early edits/deletes | Exemption from retention/erasure duties |

### 2.1. Per-Record Viewing Never Sums to Bulk Export Rights

Support apps let agents inspect individual customer profiles for assigned tickets. Viewing records one by one never entitles an agent to pull 500,000 customers at once. Backends must weigh **purpose, volume, cohort, and destination**, not merely per-row access.

### 2.2. Many Export Mechanisms, One Unified Policy

`COPY`, `pg_dump`, JDBC cursors, CSV endpoints, and spreadsheet plugins all extract bulk rows. Controls fail whenever they block **one SQL command** while leaving parallel channels open.

### 2.3. Output Labels Must Not Auto-Downgrade

If a source table holds `contact_phone` and a projection drops it, sensitivity may drop—yet a group of `n=1`, transaction totals, or pseudonymous IDs still identify subjects. **Classify outputs based on actual contents and recipients**, never defaulting to `PUBLIC`.

### 2.4. "Internal-Only" Exports Still Spawn Copies

Internal files jump easily into mailboxes, laptops, shared drives, tickets, test buckets, or vendors. Track access, retention, and recipients even when targets stay internal.

## 3. Taxonomy of Database Export Paths

| Channel | Data Leaving Source | Common Bypass |
| --- | --- | --- |
| **SQL query results** | Rows/columns returned to clients | Paginating sequentially to dump full sets |
| **PostgreSQL `COPY TO STDOUT`** | Row stream over connection | Broad `SELECT`/query projections |
| **`psql \copy`** | Client-written local files | Bypasses server filesystem restrictions |
| **`pg_dump`/logical dumps** | Extracted schemas/rows | Over-privileged roles or missing tenant scope |
| **Server-side file writes** | Files saved on DB host | Host file permissions and OS reads |
| **Native backups/snapshots** | Physical images or managed backups | Cross-account shares and unauthorized restores |
| **CDC/logical replication** | Change streams, bootstrap snapshots | Before-images and unprojected raw columns |
| **BI/reporting tools** | Underlying rows/CSVs/Excel | Hidden raw-row export options |
| **Warehouse `UNLOAD`** | Query results pushed to buckets | Loose external stages and IAM |
| **External tables/FDW** | Cross-system data reads/writes | Blending source and destination permissions |
| **ETL/ELT pipelines** | Tables shipped to lakes/warehouses | `SELECT *` and silent schema drift |
| **Application APIs** | JSON/CSV/ZIP/PDF responses | Broad nested/list endpoints |
| **Notebooks/scripts** | DataFrames, Parquet, CSVs | Local caches, Git, artifact uploads |
| **Search/index/cache replicas** | Derived documents/keys | Bulk index queries |
| **DB logs/audits** | SQL literals, bind values, outputs | Error stack dumps holding PII/secrets |
| **Test/staging seeds** | Cloned production records | Lost masking and stale retention |
| **AI/model integrations** | Query results in prompts/context | Data routed to model/logging providers |

### 3.1. Small Paginated Paths Accumulate

APIs capped at 100 records per page still let callers harvest 1 million rows by looping filters, cursors, and offsets. **`LIMIT` controls per-call resources, not aggregate export limits or privacy**.

### 3.2. Server-Side vs. Client-Side Channels

PostgreSQL `COPY ... TO 'file'` executes server-side using DB server filesystem rights, whereas `COPY ... TO STDOUT` and `psql \copy ... TO 'file'` stream rows over the wire and write **client-side**. Blocking server file writes stops nothing if clients hold raw `SELECT`.

### 3.3. Direct vs. Derived Exports

Analytics jobs emitting `COUNT` or `SUM` produce **derived exports** requiring checks on small groups, joinability, metric sensitivity, and recipients. Note `GROUP BY customer_id` produces per-person behavioral profiles despite showing only numbers.

### 3.4. Control Planes and Engine Planes Operate Separately

Cloud backup/snapshot APIs bypass SQL `SELECT`, RLS, and column masking completely. Secure **cloud IAM + KMS + restore approvals** alongside DB grants.

## 4. Threat Model: Assets, Actors, and Trust Boundaries

### 4.1. Assets Requiring Protection

- Contact details, street addresses, and transaction histories.
- Personal identifiers, device/IP/session/behavioral logs.
- Financial, health, children's, or special-category data where present.
- Password hashes, credentials, API tokens, or signing material stored in DBs.
- Internal trade secrets, contract pricing, and partner datasets.
- Multi-tenant customer partitions.
- Audit logs, subject access/deletion ledgers, and retention metadata.
- Raw snapshots, backup archives, CDC feeds, and exports.
- Derived linkable reports, features, and profiles.

### 4.2. Actors Who Export Data

| Actor | Legitimate Need | Risk |
| --- | --- | --- |
| Customer support agent | Inspect assigned case record | Bulk CSV of all customers |
| Analyst | KPIs across approved cohorts | Downloading underlying rows/PII |
| DB admin | Maintenance and recovery | Out-of-scope full dumps |
| Backup operator | Protect recoverability | Sharing or decrypting snapshots |
| Application service | Serve scoped API calls | Bulk queries via wide DB roles |
| ETL worker | Feed curated data products | `SELECT *`/schema drift |
| BI SaaS connector | Populate dashboards | Creating global SaaS copies/downloads |
| Incident responder | Scoped forensic evidence | Over-broad convenience exports |
| Developer/tester | Synthetic test fixtures | Production data on laptops/staging |
| External vendor/partner | Contracted delivery fields | Onward sharing and excess retention |
| Compromised token | API/service credentials | Rapid looping queries or snapshot creation |
| Cloud/KMS administrator | Resource and key governance | Self-granting decrypt/restore access |
| AI tool/agent | Approved aggregates/context | Arbitrary SQL or raw record exfiltration |

Never conflate **technical ability to read** with **legitimate business authority to extract and share**.

### 4.3. Data Flows and Trust Boundaries

```mermaid
flowchart TD
  A[(Production DB / classified data)] --> B[Trusted source projection]
  A --> X[Privileged backup/snapshot plane]
  B --> C[Export policy decision]
  C --> D{Actor, purpose, tenant, class, destination OK?}
  D -->|No| E[Reject + safe audit]
  D -->|Yes| F[Bounded export job]
  F --> G[Schema + privacy release validation]
  G --> H[(Encrypted export store)]
  H --> I[Scoped recipient / expiring delivery]
  I --> J[Recipient-controlled copies]
  X --> K[(DR vault / restored DB / archives)]
  L[Copy registry + retention + deletion] -.-> H
  L -.-> I
  L -.-> J
  M[Cloud IAM + KMS + egress control] -.-> X
  M -.-> H
  N[Safe logs and independent review] -.-> C
```

Evaluate **every arrow** for trust boundaries, purpose, data classes, identity, destination, decryption rights, and spawned copies. Cloud backup exports never traverse gate `C` unless explicitly integrated.

### 4.4. Core Threats

- **Overcollection:** extracting excess fields, rows, timeframes, or tenants.
- **Privilege escalation:** abusing roles, snapshots, or restores out of scope.
- **Exfiltration:** sending CSVs/Parquet to unauthorized buckets, emails, or accounts.
- **Inference:** publishing small-group aggregates or differencing vectors.
- **Credential leaks:** embedding tokens/passwords inside exports, logs, or SQL history.
- **Unintended persistence:** orphaned files in temp dirs, downloads, notebooks, or CI artifacts.
- **Schema drift:** newly added sensitive columns swept up via `SELECT *`.
- **Replay/restoration:** deleted records resurrecting from old exports or backups.
- **Onward transfer:** recipients sharing datasets further downstream.
- **Integrity flaws:** broken completeness, mixed tenants, wrong cutoffs, or mismatched versions.
- **Availability impact:** massive exports saturating primary I/O and locks.
- **Audit evasion:** extraction over uninstrumented channels.

### 4.5. Control Objectives

Asking "Can staff run `SELECT`?" is too narrow. Map **every effective export vector**, what classes can exit, where they land, and what evidence observes them. **Absolute technical prevention against actors authorized to view plaintext** rarely exists at the DB layer alone—layer access segmentation, workflow mediation, monitoring, and downstream governance.

## 5. Export Policies Driven by Purpose, Labels, and Recipients

### 5.1. Six Policy Dimensions

1. **Subject:** actor/workload role, group, and justification.
2. **Object:** data product/table/column/row/tenant, classification, linkable IDs.
3. **Action:** preview, batch export, snapshot, share, vendor delivery, restore.
4. **Purpose:** approved operational, legal, incident, or DR use case.
5. **Recipient and destination:** account, region, bucket, endpoint, human/org recipient, onward rules.
6. **Lifecycle:** frequency, time window, TTL, download rights, retention, updates/deletions/holds.

Whenever a critical attribute is missing, return `DENIED` or `REVIEW_REQUIRED`—never default to exporting everything.

### 5.2. Example Decision Matrix

| Data | Requester | Purpose | Design Decision |
| --- | --- | --- | --- |
| Weekly regional KPI meeting release checks | Operations manager | Operational review | Permit export of approved projection |
| Customer phone for one order | Support agent | Active case handling | In-case view only; deny bulk export |
| All customer contacts | Analyst | "Future analysis" | Deny / require necessity review |
| Full production snapshot | Approved DR service | Disaster recovery | Approved DR vault/region only; split IAM/KMS |
| Payment card data/secrets | BI tool | Revenue dashboard | Never export; use clean aggregates |
| Pseudonymous event history | ML worker | Approved model purpose | Dedicated risk, legal, and label review |
| Synthetic sample | QA engineer | E2E tests | Allow strictly within test-only scope |
| Raw database dump | Developer laptop | Quick debugging | Deny default; provide synthetic/minimized sets |
| Delivery contacts for carrier | Scoped integration | Assigned order fulfillment | Data contract, recipient/retention controls |
| Support tickets for vendor | Approved case | Ticket resolution | Redaction + permission + contract review |

These represent **illustrative choices**; actual legal/contractual approvals and sensitivity ratings come from accountable authorities. Even `INTERNAL` data cannot export everywhere freely.

### 5.3. Sample Request Contract

```yaml
export_request_ref: EXP-TEST-20261130-011
source_asset_ref: orders.delivery_projection
purpose_ref: P-LOGISTICS-OPERATIONS
requested_product_ref: weekly_delivery_metrics_v2
recipient_ref: approved_ops_team
destination_ref: controlled_internal_exports
tenant_scope_ref: authenticated_actor_tenant
date_range:
  from: 2026-11-01
  to_exclusive: 2026-12-01
format: CSV
classification_ref: INTERNAL_REVIEWED
data_contract_ref: weekly_delivery_export_v2
retention_policy_ref: approved_export_ttl
approval_ref: approved_scope_review
status: illustrative_only
```

This is **synthetic metadata**. Callers never gain permissions simply by supplying `approval_ref` or `purpose_ref`; servers query authoritative registries verifying identity, approval status, scope, version, and expiry.

### 5.4. Minimizing Every Dimension

- Include strictly needed columns: `region_group`, `business_week`, `delivered_count`, `on_time_count`.
- Restrict to the approved date window.
- Restrict to authorized tenants/cases.
- Query purpose-fit datasets rather than joining full `Customer` tables.
- Allow only vetted formats, destinations, and distribution channels.
- Bound artifact and permission lifetimes strictly to need.
- Scrub raw job payloads from logs and out-of-scope staging.

### 5.5. Triggers Requiring Policy Re-Review

Adding `recipient_phone` or `exact_address`, switching targets to SaaS, onboarding tenants, widening date windows, enabling underlying-row exports, or repurposing exports for AI training are **policy changes**, never minor SQL/UI tweaks.

## 6. Export Gates: Separating Read, Compute, and Release

### 6.1. Four Independent Questions

1. **May read?** Can the actor/workload query the source projection?
2. **May compute?** Is the requested aggregation/transform justified for the purpose?
3. **May export?** Can a copy leave into that destination/recipient within scope?
4. **May retain/share?** How long may the artifact persist, and can it propagate onward?

DB `GRANT SELECT` governs only part of question 1; it never enforces questions 3 and 4.

### 6.2. Mediated Export Architecture

```mermaid
flowchart LR
  A[Authenticated request] --> B[Resolve actor, tenant, purpose]
  B --> C[Policy registry + approvals]
  C --> D{Allowed data product / recipient?}
  D -->|No| X[Safe DENIED / REVIEW_REQUIRED]
  D -->|Yes| E[Approved query template + scoped DB role]
  E --> F[Stream and validate allowed schema]
  F --> G[Release quality + privacy checks]
  G --> H[Encrypt and publish to approved storage]
  H --> I[Short-lived recipient authorization]
  I --> J[Lifecycle expiry and copy evidence]
  K[Safe audit without raw rows] -.-> C
  K -.-> H
```

### 6.3. Never Grant Database Rights Just to Let Users Download Files

Analysts should not need `DATABASE_ADMIN` or production `psql` logins to fetch weekly KPIs. Mediated export workers connect under narrow service roles querying strictly approved views, enforcing policy gates, and auditing safely while recipients download strictly released files.

### 6.4. Approvals Cannot Be Caller-Supplied Booleans

Flags like `approved=true` or `classification=PUBLIC` in request JSON carry zero weight if users edit them. Verify against **governed approval registries tracking owners, approvers, policy versions, expiries, and scopes**.

### 6.5. Never Log Full User Queries in Audits

Raw SQL embeds email/phone/token literals or sensitive schema details. Log `query_template_ref`, safe normalized filter/window refs, decisions, request refs, and destinations—scrubbing raw SQL/parameters.

### 6.6. Separate Authorization Decisions from Execution Outcomes

`ALLOW` means permitted, not delivered. Jobs transition through `RUNNING`, `FAILED`, `PARTIAL`, `FILE_CREATED`, `DESTINATION_VERIFIED`, and `LINK_REVOKED`. Never mark `"export delivered"` upon HTTP `202 Accepted` or partial writes.

## 7. PostgreSQL: Privilege Models and `GRANT` Limits

Examples use PostgreSQL to illustrate engineering principles; exact syntax and features depend on DB versions, cloud tiers, and schemas. Never deploy snippets directly to production without testing effective roles.

### 7.1. Role Separation

- **Application reader:** `SELECT` strictly on API-required tables/views.
- **Export worker:** `SELECT` strictly on **approved projections**.
- **Backup writer:** isolated DR workflow rather than CSV export pipelines.
- **DB admin:** reviewed/time-boxed/JIT operational admin, not an unrestricted consumer.
- **Auditor:** reads metadata audits, never raw PII.
- **Data owner/privacy approver:** approves purposes/recipients without needing SQL superuser.

### 7.2. Illustrative Schema and View

```sql
-- Assumes schema/reporting view is reviewed and free of out-of-scope PII.
CREATE SCHEMA IF NOT EXISTS analytics_export;

CREATE VIEW analytics_export.weekly_shipping AS
SELECT
    tenant_ref,
    week_start,
    region_group,
    delivered_count,
    on_time_count
FROM analytics_storage.weekly_delivery_counts;

-- Must add proper view security, tenant enforcement,
-- owner privileges, and grant strategy prior to production.
```

A view is merely a **query projection**; it never stops an exporter holding raw `SELECT`, alternate connections, or snapshot rights. Audit view-owner/invoker evaluation and effective grants carefully.

### 7.3. Granting Strictly on Approved Views

```sql
-- PSEUDOCODE ROLE SETUP: assume role exists and is not superuser.
REVOKE ALL ON SCHEMA analytics_export FROM PUBLIC;
GRANT USAGE ON SCHEMA analytics_export TO export_worker_role;
GRANT SELECT ON analytics_export.weekly_shipping TO export_worker_role;

-- The export role should not receive SELECT on raw customer tables.
-- Privileges inherited through other roles must be audited separately.
```

`REVOKE ALL ... FROM PUBLIC` does not remove explicit grants to sibling roles, inherited memberships, owners, or superusers. Never assume running it seals all raw `SELECT` paths.

### 7.4. Column-Level `GRANT`s

```sql
-- Column privileges can narrow access for a specific table.
GRANT SELECT (tenant_ref, week_start, region_group,
              delivered_count, on_time_count)
ON analytics_storage.weekly_delivery_counts
TO export_worker_role;
```

Column grants narrow access only when the role holds zero **table-wide `SELECT`**, inherited grants, or owner/superuser bypasses. If a sibling membership already grants full-table `SELECT`, adding column grants changes nothing—audit and revoke inheritance first.

### 7.5. Never Claim `LIMIT` Prevents Bulk Exports

```sql
-- This is merely a page limit, not an export authorization guarantee.
SELECT tenant_ref, week_start, region_group
FROM analytics_export.weekly_shipping
LIMIT 100;
```

Callers loop pages via offsets or cursors. `LIMIT` bounds single calls; blocking bulk exfiltration requires **mediated export policies + source privilege minimization + sink controls + monitoring**, never static `LIMIT` clauses.

### 7.6. Server-Side File Privileges

PostgreSQL `COPY ... TO 'server-path'` requires server write privileges, whereas `COPY ... TO STDOUT` streams bytes to clients and `\copy` writes directly from `psql` using normal `SELECT` rights. **Disabling server-side `COPY TO file` never prevents client CSV generation**.

### 7.7. Superusers, Table Owners, and `BYPASSRLS`

Superusers and `BYPASSRLS` roles skip row policies unconditionally; table owners normally bypass RLS unless `FORCE ROW LEVEL SECURITY` applies (still subject to exceptions). Never run routine exports under superuser/owner accounts assuming RLS holds—verify **live runtime roles and effective grants**.

## 8. PostgreSQL Row-Level Security: Tenant Isolation and Caveats

### 8.1. Purpose

Multi-tenant DBs apply RLS to prevent tenant A sessions from reading tenant B rows even if queries forget `WHERE tenant_ref = ...`. Yet RLS helps only when policies are sound and runtime roles lack bypasses—it never turns broad `SELECT` access into purpose-valid exports.

### 8.2. Session-Context RLS Example

```sql
-- Pseudocode schema and policy for illustration.
CREATE TABLE shipping_events (
    tenant_ref text NOT NULL,
    shipment_ref text NOT NULL,
    event_time timestamptz NOT NULL,
    region_group text NOT NULL,
    delivery_status text NOT NULL
);

ALTER TABLE shipping_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY shipping_tenant_policy
ON shipping_events
FOR SELECT
USING (
    tenant_ref = current_setting('app.tenant_ref', true)
);
```

**Critical warning:** `app.tenant_ref` can be modified via `SET` inside any interactive session. Therefore this pattern **does not authenticate tenants when untrusted users run direct SQL**. Use it solely inside controlled backends setting transaction-local context post-authentication without letting callers set GUCs or arbitrary SQL—pairing stronger DB role/identity designs per threat model.

### 8.3. Session Context and Pooling

In pooled connections, uncleaned session variables bleed tenant A's context into tenant B's request. Bind context strictly at **trusted transaction boundaries**, test leaks across retries/async/pooling, and never accept unverified client `tenant_ref`s.

### 8.4. `FORCE ROW LEVEL SECURITY` and Owners

`ALTER TABLE ... FORCE ROW LEVEL SECURITY` subjects table owners to policies normally, yet **never blocks superusers or `BYPASSRLS`**, nor governs physical backups/snapshots. Minimize owner/bypass usage and verify target PostgreSQL version behavior directly.

### 8.5. RLS Interaction with Views, Functions, and Exports

Views and `SECURITY DEFINER` functions often evaluate privileges under owner/definer identities rather than callers. Privileged view owners unexpectedly widen visible rows for export readers—test under the **actual export role**, not solely DBA accounts. Newer PostgreSQL versions offer `security_invoker` views, yet never assume views default to invoker evaluation.

### 8.6. Test Every Access Vector, Not Just Results

- Direct table `SELECT`s.
- Views and `SECURITY DEFINER` functions.
- `COPY` query streams.
- `pg_dump` under export credentials.
- Logical replication/CDC accounts.
- Backups, snapshots, and restores.
- Extensions, FDWs, and `dblink`.
- BI tools and shared credentials.
- Query cancellations, errors, metrics, and logs.
- Table owners, superusers, and role memberships.

### 8.7. RLS Never Replaces Purpose Controls

Even if tenant A sees strictly tenant A rows, reading every customer's phone and address when purpose needs only weekly counts remains oversharing. Pair RLS with narrow projections.

## 9. Views, Masking, and Projections by Data Class

### 9.1. Approved Projections Over Raw Entities

Operational KPIs need `business_week`, `region_group`, `delivered_count`, and `on_time_count`. Strip `recipient_phone`, `exact_address`, `customer_email`, `driver_note`, and `payment_details` at source regardless of what application tables hold.

### 9.2. Aggregated Dataset Example

```sql
-- Assume weekly_delivery_counts is produced from an authorized,
-- deduplicated source and its business logic has been verified.
SELECT
    week_start,
    region_group,
    SUM(delivered_count) AS delivered,
    SUM(on_time_count) AS on_time
FROM analytics_export.weekly_shipping
WHERE tenant_ref = :verified_tenant_ref
  AND week_start >= :approved_from
  AND week_start < :approved_to_exclusive
GROUP BY week_start, region_group
ORDER BY week_start, region_group;
```

Source `tenant_ref` strictly from authenticated server contexts. Summing precomputed counts stays accurate only when partitions are disjoint and deduplicated—verify KPI math.

### 9.3. Masking Helps Without Suffice Alone

Showing `***-***-1234` remains linkable in small groups, and stable email hashes join external datasets. Masking is never anonymization, nor does it erase source records.

### 9.4. View Exports vs. Raw Table Exports

Enforce:
- Export roles query strictly approved views or materialized projections.
- View ownership/security/definer evaluation is verified.
- Zero raw table grants leak via role inheritance.
- Alternate dumps (`pg_dump`/snapshots/CDC) stay blocked or separately governed.
- Schema additions never flow into outputs automatically.
- Output classifications get reviewed per recipient.

### 9.5. UI Dynamic Masking Never Protects SQL Clients

Frontends masking phone digits mean nothing if DB credentials serve plaintext to SQL IDEs or BI connectors. Enforce **DB grants/projections, app export policies, and recipient controls** instead of CSS/UI tricks.

### 9.6. Rare Attributes and Small Aggregate Cells

A bucket showing `COUNT=1` in one region exposes individual activity without direct IDs. Statistical export gates must review **group sizes, differencing across totals/filters, auxiliary linkage, recipients, and release frequency**—never equate "aggregated" with anonymous.

## 10. Query Templates, Input Validation, and SQL Injection

### 10.1. Query Template Registry

Never accept raw caller SQL; bind exports to registered products and templates:

```yaml
export_product_ref: WEEKLY_SHIPPING_KPI_V2
query_template_ref: weekly_shipping_by_region_v2
approved_dimensions:
  - week_start
  - region_group
approved_measures:
  - delivered_count
  - on_time_count
approved_filters:
  - week_start_from
  - week_start_to_exclusive
  - approved_region_group
tenant_scope: VERIFIED_SERVER_SIDE
raw_row_access: false
output_classification: INTERNAL_REVIEWED
retention_policy_ref: KPI_EXPORT_SHORT_LIVED
status: illustrative_only
```

Registries express **logical contracts**, not automatic execution engines; only trusted services resolve `query_template_ref`.

### 10.2. Parameter Binding and Identifier Allowlists

Parameterized SQL binds **values safely**, yet cannot bind table/column names inside `GROUP BY` or `ORDER BY`. Map user-selected dimensions via strict server-side allowlists to pre-written SQL expressions:

```text
requested_dimension = "region"

registry:
  "region" -> vetted SQL expression for region_group
  "week"   -> vetted SQL expression for business_week

if requested_dimension not in registry:
    DENY_INVALID_DIMENSION
if recipient cannot access this granularity:
    DENY_RELEASE_POLICY
```

### 10.3. SQL Injection Becomes Arbitrary Data Export

Concatenating filter parameters lets attackers turn single-record queries into `UNION SELECT` dumps across schemas or unauthorized functions. Pair least privilege, bound parameters, query templates, and server validation—never rely on naive SQL keyword blacklists.

### 10.4. Filter Leaks via Telemetry Logs

SQL logs embedding email/token/phone literals inside binds create duplicate PII streams. Log only template refs, safe status codes, durations, and request refs—never full raw SQL/bind values containing PII.

### 10.5. Paginated Export APIs Still Need Aggregate Scoping

Even with `max_page_size`, callers harvest data across pages. Enforce **purpose entitlements, per-request bounds, date caps, recipient policies, and cumulative actor quotas**—treating rate limits as defense in depth rather than security against authorized readers.

## 11. PostgreSQL `COPY`, `psql \copy`, and Client-Side Exports

### 11.1. Server-Side vs. Client-Side `COPY`

Distinguish three patterns:

```sql
-- A) Stream a query result over a database connection.
-- Client receives bytes; the database server need not write a file.
COPY (
    SELECT week_start, region_group, delivered_count
    FROM analytics_export.weekly_shipping
    WHERE tenant_ref = 'SYNTHETIC_TENANT'
) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);

-- B) Server-side file path: requires server file-write privilege
-- and writes on the server host; do not use for untrusted requesters.
-- COPY ... TO '/server/export/location/file.csv';
```

```text
# C) psql meta-command: \copy runs COPY protocol, writes on client.
# Conceptual only, do not execute against production:
\copy (SELECT * FROM approved_view) TO 'local.csv' CSV HEADER
```

Form C writes files **where `psql` runs** using normal role `SELECT` grants without server file-write privileges. Blocking server-side `COPY TO file` never stops CSV dumps while untrusted callers keep direct SQL `SELECT`.

### 11.2. `COPY TO STDOUT` and Row-Level Security

`COPY (SELECT ...) TO STDOUT` obeys session/query access controls per DB semantics, yet never assume all `COPY table`/view/RLS variants match identically. Test your **exact DB version, role, query pattern, RLS/view security, and policies**.

### 11.3. `COPY FROM` Is Ingress With Export Consequences

`COPY FROM` loads rows rather than exporting them, yet poisoned imports corrupt downstream exports or inject formula/script payloads. Restrict loader privileges with strict schema/integrity validation.

### 11.4. Server-Side Paths and Host Access

Writing CSVs onto DB hosts bypasses DB encryption, retention, and IAM—letting OS backups, local users, or host agents scoop them up. Restrict server file privileges; if operational exports must touch disk, use locked directories with ACLs, TTLs, audits, and automated cleanup—never accepting unvalidated user paths.

### 11.5. Local Client Files Escape DB Controls Completely

Once bytes reach laptops, DBs lose control over:
- Endpoint disk encryption/posture.
- Cloud-synced desktop/download folders.
- Endpoint backups.
- Email/chat forwarding.
- Screenshots and local notebooks.
- Browser/OS temp caches.

Enforce **mediated export services publishing to governed storage** rather than issuing direct SQL clients widely.

### 11.6. Downstream CSV Formula Injection

Cell values starting with spreadsheet triggers like `=...` execute formulas when opened in Excel/Sheets, creating client-side risks beyond the DB. Without documenting exploit strings, sanitize/escape leading `=`, `+`, `-`, `@` characters via vetted serialization libraries matched to recipient applications alongside field minimization.

**Blocking SQL injection** and **blocking CSV formula injection** address completely separate boundaries.

### 11.7. Raw CSVs Lack Governance Metadata

Plain CSV files carry zero embedded purpose, owner, classification, retention, or recipient tags. Attach **manifests, storage tags, and registry records** via export services rather than trusting file extensions.

## 12. `pg_dump`, Logical Dumps, and Schema Exports

### 12.1. Dumps Are Raw Clones, Not Curated Reports

Logical dumps export entire schemas, raw rows, credentials/hashes, and metadata using session privileges. Never treat `pg_dump` as a policy-mediated business export API.

### 12.2. Why Dumps Are Far Riskier Than Query Reports

- **Wide scope:** whole schemas and tables.
- **Unmasked raw bytes:** zero projections or masks.
- **Hidden fields:** histories, audits, JSON blobs, recent columns.
- **Over-privileged roles:** tools commonly run as DBAs.
- **Portable artifacts:** plain SQL, custom archives, compressed bundles.
- **Instant replication:** reconstructs entire DBs anywhere.
- **Backup sprawl:** dumps migrate easily onto personal cloud drives.
- **Zero granular lifecycle:** dumps bypass record-level deletion flows.

### 12.3. Governing Legitimate Dumps (DR/Migrations)

1. Document approved purpose and asset scope.
2. Scope strictly to required DBs/schemas/tenants rather than dumping everything blindly.
3. Isolate roles and environments; secure dumps, ciphertexts, and keys.
4. Restrict destinations/regions to approved vaults.
5. Verify counts and schema integrity strictly inside authorized bounds.
6. Enforce TTLs, retention, ACLs, and automated cleanup.
7. Restore isolated and reconcile deleted/corrected ledgers.
8. Audit jobs, actors, and destinations without logging raw rows.

### 12.4. `pg_dump` Roles and RLS

Never assume `pg_dump` run as superuser or table owner honors app RLS policies; dump behaviors interact specifically with row-security flags and role rights—test exact DB versions/roles, and never run business dumps under owner/superuser/`BYPASSRLS` accounts.

### 12.5. `--schema-only` Dumps Still Expose Sensitive Metadata

DDL exposes table/column semantics, UDF logic, defaults, comments, embedded SQL literals, and proprietary architecture. Review before sharing rather than defaulting schema dumps to `PUBLIC`.

### 12.6. Compression and Encryption Do Not Erase Risk

Gzip/zip compresses bytes without encrypting them. Encryption guards storage at rest, yet files remain **sensitive copies** requiring key governance, destination bounds, retention, and restore ACLs.

### 12.7. Migrations Can Silently Export Data

Migration runners frequently create backup/temp tables, stash old columns, or dump failed SQL rows into logs while holding high privileges. Inspect migration artifacts, logs, and rollback tables cleanly.

## 13. Backups, Snapshots, Restores, and Physical Exports

### 13.1. Cloud Control Planes Bypass SQL-Layer Checks

A cloud operator lacking `SELECT` on `customers` yet holding control-plane rights can:

1. Take a DB snapshot.
2. Share/copy it to another account.
3. Restore it as a fresh DB instance.
4. Grant themselves admin/read roles on the restored DB.
5. Decrypt volumes using KMS permissions.

Without leaving a single SQL query on primary, every record leaks. Audit **effective cross-plane chains**, not SQL grants alone.

### 13.2. Role Segregation Matrix

| Capability | Intended Role | Never Auto-Bundle With |
| --- | --- | --- |
| Backup write | Approved backup service | Download, decrypt, restore, delete |
| Backup health/list | Operator | Reading raw bytes |
| Snapshot copy | Scoped DR job | Arbitrary accounts/regions |
| Isolated restore | Case-bound restorer | Direct cutover to prod/public |
| Key admin | KMS policy owner | Arbitrary plaintext decryption |
| Recovery DB validation | Approved recovery validator | Broad cross-tenant browsing |
| Retention/hold edits | Governance lifecycle role | Blanket wiping of recovery points |
| Audit | Security/compliance reader | Business payload contents |

### 13.3. Backup Writers Differ from Export Writers

Backups ensure disaster recovery, not convenient BI extracts. Never clone recovery snapshots to feed BI analysts merely because the data sits there—export approved projections via separate pipelines.

### 13.4. Restoring Never Means Publishing Live

Restored snapshots reinstate:

- Deleted records.
- Revoked sessions/credentials.
- Outdated tenant grants.
- Expired retention states.
- Obsolete consents, contracts, and corrections.

Always restore into isolated zones, apply current deletion/correction/permission ledgers, and verify negative tests prior to opening any reader endpoint.

### 13.5. Immutable Backups and Deletion Requests

WORM backups satisfy security/recovery mandates under valid rules. Handle deletion obligations through **risk/legal/retention reviews, strict isolation, restore reconciliation, and transparent documentation**—never claiming WORM exempts tracking, nor breaking active retention holds recklessly.

### 13.6. Cross-Region DR Is Data Export

Copying snapshots from region A to B creates new regional copies needing data maps, classifications, transfer approvals, KMS custody, and expiry schedules. "Same cloud provider" does not satisfy residency or contractual rules automatically.

### 13.7. Execute DR Drills with Synthetic Data

DR tests rarely require live customer PII. Test restore integrity, grant restoration, deletion-ledger replay, and failback using synthetic fixtures wherever feasible; obtain formal scope/cleanup approvals whenever production subsets are unavoidable.

## 14. CDC, Replication, and ETL/ELT Exports

### 14.1. CDC Is an Export Pipeline

Change Data Capture ships row mutations into brokers and warehouses—often preceded by full initial snapshots and carrying `before`-images. Never treat CDC as harmless "internal plumbing" outside export governance.

Flow:

```text
Operational DB
 -> change log/WAL/binlog or connector query
 -> connector worker / snapshot state
 -> topic/queue/stream
 -> consumer/ETL
 -> warehouse/search/feature store
 -> BI/AI/export
 -> logs, retry, DLQ and backups
```

Every node carries identity, retention, classification, location, and purpose.

### 14.2. Initial Snapshots vs. Incremental Streams

Connectors configured for routine status updates often `SELECT *` the entire `Customers` table during initial bootstrap. Audit **snapshot modes, table/column filters, backfill scopes, connector roles, and live payloads**.

### 14.3. Before-Images Retain Modified/Erased Values

`UPDATE` and `DELETE` events frequently embed old field values—including phones, addresses, and credential hashes depending on config. Never trust event names like `StatusChanged`; inspect live payloads and nested fields.

### 14.4. Source-Side Projections and Purpose-Scoped Topics

When warehouses only need weekly KPIs, **aggregate at source** instead of mirroring raw rows. Where record-level events are genuinely justified, define purpose-specific schemas with explicit fields and minimal IDs rather than mirroring `SELECT *`.

### 14.5. Handling Deletes and Tombstones

- Never drop CDC delete/tombstone events silently.
- Ensure consumers handle retries idempotently and out-of-order safely.
- Propagate source corrections/deletions into downstream sinks.
- Ensure snapshot replays never resurrect erased rows.
- Maintain lifecycle, IAM, and retention over tombstone/mapping ledgers.

### 14.6. Dead-Letter Queues and Trace Logs

Failed CDC records frequently linger in DLQs far longer than main topics. Keep raw PII/keys out of DLQ payloads/errors where possible—log bounded error codes and safe event refs, and register DLQs in copy inventories.

### 14.7. ETL Service Accounts

An ETL account granted cluster-wide `SELECT` can quietly export contacts, payments, and health columns even for a narrow pipeline. Enforce **dedicated roles, approved source views, row/time scopes, schema contracts**, and role-inheritance reviews.

## 15. BI Tools, SQL Notebooks, and Analyst Workstations

### 15.1. BI Layers Frequently Become Shadow Export Portals

Dashboards display clean charts while letting viewers:

- Click "View underlying data."
- Download CSV/Excel/Parquet.
- Edit queries / write custom SQL.
- Generate public share links.
- Schedule emailed reports.
- Copy charts with raw tooltips.
- Query BI datasets via API tokens.
- Persist extracts/caches on BI SaaS infrastructure.
- Export straight to spreadsheets/cloud drives.
- Reuse BI DB credentials inside local SQL IDEs.

Securing only the **visible chart** fails wherever raw downloads remain enabled.

### 15.2. Separate Report Authors from Consumers

- Report authors build KPIs atop approved data products rather than raw prod tables.
- Viewers inspect role/tenant-scoped projections.
- Export operators generate artifacts within scoped approvals.
- Dataset admins manage connectors/creds under SoD and audits.
- Vendor support receives strictly JIT case-bound access.

### 15.3. SQL Notebooks and Local Downloads

Running `pandas.read_sql(...)` with broad credentials pulls millions of rows onto laptops—persisting in caches, `.ipynb` cell outputs, Git repos, checkpoints, and cloud drives. Govern **notebook identities, storage endpoints, secret/PII repo scans, TTLs, and artifact ACLs**, not merely SQL queries.

### 15.4. Managed BI SaaS

BI connectors syncing extracts onto SaaS infrastructure create **external recipient copies**. Audit storage regions, support access, subprocessors, retention/deletion, and contracts—never equate "dashboard uses SSO" with copy protection.

### 15.5. Reports Require Privacy Release Gates

Histograms showing a bucket of 1 or filterable dashboards permitting differencing still disclose individuals without emails. Enforce **server-side privacy release gates** prior to CSV/PDF/API generation rather than hiding rows via CSS.

### 15.6. Track Temporary Query Tables Too

CTAS outputs, temp tables, cached extracts, notebook frames, local downloads, and scheduled emails sit outside source DB retention. Map whether and when cleanup runs across every transient tier.

## 16. Cloud Warehouse `UNLOAD`, Object Storage, and External Stages

### 16.1. Exporting Queries Directly to Object Storage

Cloud warehouses offer `UNLOAD`/`EXPORT DATA`/external stage primitives writing straight to buckets. Because syntax and permissions differ sharply across engines, audit every product directly rather than porting assumptions:

- Query/service identity.
- Source columns, rows, and tables.
- Destination bucket/container/account/project/region.
- Object prefixes, overwrites, and versioning.
- Object ACLs and service grants.
- Encryption and KMS policies.
- Temp manifests, logs, and failed shard objects.
- Signed URL and download permissions.
- Retention, deletion, backups, and bucket replication.
- Cross-region/cross-border obligations.

### 16.2. Export Spec Pseudocode

```yaml
# PSEUDOCODE; not a vendor-native UNLOAD configuration.
cloud_export_job:
  job_ref: WEEKLY-SHIPPING-TEST-021
  source_dataset_ref: approved_weekly_metrics
  query_template_ref: weekly_by_region_v2
  verified_actor_ref: approved_analytics_worker
  verified_tenant_scope_ref: TENANT-TEST-A
  source_region_ref: REGION-A
  destination_resource_ref: approved_encrypted_export_bucket
  destination_region_ref: REGION-A
  fields:
    - week_start
    - region_group
    - delivered_count
    - on_time_count
  output_format: PARQUET
  retention_policy_ref: short_lived_export_schedule
  encryption_policy_ref: scoped_export_key
  unknown_fields: DENY
  recipient_ref: approved_internal_ops
  approval_state: TEST_ONLY
```

### 16.3. Bucket ACLs and Object Sharing

Even perfect SQL leaks instantly if target buckets allow public or cross-account reads. Verify **resource policies, principal scopes, encryption, object ownership, and public-access blocks**—checking region alone misses open ACLs.

### 16.4. Query Result Caches and Temporary Stages

Warehouses often persist cached outputs or external stage chunks in alternate buckets/projects even after job errors. Inspect both **data plane and control plane**, including failed unloads, copies, vendor support access, and provider retention policies.

### 16.5. Object Paths Can Leak PII

Paths like `s3://.../customer-email=.../` or `tenant-name=VIP/...` disclose personal/business context in directory listings, logs, and billing records. Use opaque export IDs and vetted partition keys—never raw PII in filenames or paths.

### 16.6. Destination Allowlists

Applications must never let callers supply arbitrary bucket URIs. Bind targets against **trusted destination registries, KMS policies, account/region egress constraints, and signed approvals**—or route through mediated transfers with documented limitations if native cloud gates fall short.

## 17. Mediated Export Services: Capabilities and Lifecycle States

### 17.1. Standard Flow

```mermaid
flowchart TD
  A[Requester authenticated] --> B[Resolve actor/tenant/purpose]
  B --> C[Validate product + columns + time range]
  C --> D[Trusted export policy and approval]
  D --> E{Approved?}
  E -->|No| F[DENIED / REVIEW_REQUIRED]
  E -->|Yes| G[Create bounded export job]
  G --> H[Read approved projection using scoped DB identity]
  H --> I[Streaming validation: schema/row/field/quality]
  I --> J[Classification + recipient release checks]
  J --> K[Encrypted file in approved storage]
  K --> L[Destination receipt and integrity checks]
  L --> M[Short-lived recipient link / entitlement]
  M --> N[Expiration, deletion and copy monitoring]
  O[Safe audit + incident hooks] -.-> D
  O -.-> G
  O -.-> K
```

### 17.2. State Machine

```text
REQUESTED
 -> VALIDATING_SCOPE
 -> APPROVAL_REQUIRED / REJECTED
 -> APPROVED
 -> QUEUED
 -> RUNNING
 -> FILE_PREPARED
 -> RELEASE_CHECKED
 -> DESTINATION_VERIFIED
 -> AVAILABLE_TO_RECIPIENT
 -> EXPIRED / REVOKED / CLEANUP_PENDING / CLEANED
 -> CLOSED_WITH_EVIDENCE

On any execution error:
 FAILED_WITH_SAFE_ERROR
 PARTIAL_FILE_QUARANTINED
 REMEDIATION_REQUIRED
```

Separate **approval**, **delivery**, and **cleanup**: `APPROVED` does not mean files exist, and `FILE_PREPARED` does not authorize recipient downloads.

### 17.3. Single Source of Truth for Approved Templates

Block raw SQL in export requests. Product registries govern templates, columns, dimensions, recipient rules, max scopes, and privacy checks—reviewing version bumps cleanly and tracking artifacts generated by retired versions.

### 17.4. Queueing and Batching Large Exports

Running massive exports inside synchronous HTTP threads triggers timeouts and memory spikes. Use background workers with quotas, concurrency caps, streaming, idempotency, and cancellation—never treat `"request accepted"` as file readiness.

### 17.5. Safe Identifier Design

Generate opaque export job IDs and object keys completely free of emails, tokens, raw queries, or secrets—never deriving storage keys from user-supplied filenames. Still restrict template refs and tenant scopes in destination metadata.

### 17.6. Atomic File Publication Semantics

On mid-job failures, quarantine/delete partial outputs inside private staging rather than exposing broken links. Publish versioned artifacts solely after **schema, integrity, authz, and privacy release gates pass**—never infer readiness from file existence alone.

### 17.7. Destination Verification

Post-upload, confirm target resource/account/region, object ID/version, size/checksum, KMS encryption key, ACLs, and retention metadata. Storage API `200 OK` responses do not automatically verify policy compliance without explicit target checks.

### 17.8. Bounded Timing and Purpose

Time-box export availability per case/window—forbidding silent re-downloads months later under stale permissions. Revalidate current actor, recipient rights, file status, and revocations on every download.

## 18. Spring Boot: Authorizing Exports Before Querying

These **Java/Spring Boot-style pseudocode** snippets illustrate architecture rather than full compilable production apps. Projects must implement concrete domain services, registries, security filters, and repositories.

### 18.1. Minimal Request DTO

```java
public record ExportRequest(
    String dataProductRef,
    LocalDate from,
    LocalDate toExclusive,
    String approvedRegionGroup,
    String recipientRef,
    String purposeRef
) {}
```

Zero caller-supplied `sql`, `tableName`, `includeAllColumns`, `tenantRef`, or `destinationUrl`. Validate `purposeRef`/`recipientRef` strictly against authoritative registries and actor entitlements.

### 18.2. Explicit Decision Model

```java
public enum ExportDecisionCode {
    ALLOW_APPROVED_SCOPE,
    DENY_NO_ACCESS,
    DENY_TENANT_SCOPE,
    DENY_PURPOSE,
    DENY_DATA_CLASS,
    DENY_RECIPIENT,
    DENY_DESTINATION,
    DENY_DATE_RANGE,
    DENY_SCHEMA_VERSION,
    REVIEW_REQUIRED
}

public record ExportAuthorization(
    ExportDecisionCode code,
    String policyVersion,
    String approvalRef,
    String approvedDestinationRef
) {
    public boolean allowed() {
        return code == ExportDecisionCode.ALLOW_APPROVED_SCOPE;
    }
}
```

`allowed()` indicates policy permission only—track execution status separately.

### 18.3. Controller Accepting Verified Principals

```java
@RestController
@RequestMapping("/api/data-exports")
final class DataExportController {
    private final DataExportService service;

    DataExportController(DataExportService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<ExportJobView> start(
        @Valid @RequestBody ExportRequest request,
        Authentication authentication
    ) {
        VerifiedExportActor actor =
            trustedActorResolver.fromAuthentication(authentication);

        ExportJobView job = service.submit(actor, request);
        return ResponseEntity.accepted().body(job);
    }
}
```

`trustedActorResolver` and `ExportJobView` are illustrative abstractions; production controllers enforce verified principals, tenant scope, CSRF/session rules, validation, rate limits, and safe error mapping.

### 18.4. Pre-Query Policy Enforcement Service

```java
public ExportJobView submit(
    VerifiedExportActor actor,
    ExportRequest request
) {
    ApprovedProduct product =
        registry.resolveApprovedProduct(request.dataProductRef());

    ExportScope scope =
        scopeResolver.validateAndResolve(actor, request, product);

    ExportAuthorization decision =
        policy.evaluate(actor, scope, product);

    safeAudit.recordDecision(
        actor.actorRef(),
        product.productRef(),
        scope.purposeRef(),
        decision.code().name(),
        decision.policyVersion()
    );

    if (!decision.allowed()) {
        throw new ExportPolicyDeniedException(
            decision.code().name());
    }

    // Queue only a scoped, versioned job; no raw SQL or payload in request.
    return jobs.enqueueIdempotent(
        actor.actorRef(),
        scope,
        product.schemaVersion(),
        decision.approvalRef()
    );
}
```

Workers must **revalidate active policies at execution time** (accounting for queue delays) and query strictly bounded views—never allowing workers to expand scope past initial approval.

### 18.5. Worker Service Responsibilities

```text
Input:
  verified jobRef, productRef, actor/tenant/recipient/purpose,
  approval/policy version, trusted destination
Before query:
  revalidate expiry and scope against current authority
During query:
  use approved template/view with scoped DB role
  stream bounded result, no raw row logging
  reject unknown fields and unexpected classification
Before release:
  confirm business accuracy, privacy rules and file integrity
Publish:
  encrypt to approved storage and verify destination policy
Delivery:
  grant short-lived authenticated access to approved recipient
Afterward:
  audit safe metadata, expire/revoke access, cleanup and reconcile
```

### 18.6. Reauthorize Every Download

Possessing `/exports/{id}/download` must never bypass auth: verify **current actor/grants, recipient rights, tenant, status, retention, and scope** before redirecting or streaming. Signed URLs are short-lived transport tokens, never substitutes for recipient authorization.

### 18.7. Never Log Signed URLs or Credentials

Signed URLs act as bearer capabilities. Log `export_ref`, verdicts, object refs, and policy versions—never raw signed URLs, DB secrets, file contents, or PII-bearing client filters.

## 19. CSV, Parquet, JSON, and Output Data Contracts

### 19.1. Choosing Formats Without Dropping Privacy

| Format | Advantages | Risks to Assess |
| --- | --- | --- |
| CSV | Broad compatibility | Formula injection; lacks schemas/types/labels |
| JSON | Flexible nested trees | Unexpected serialization of nested PII |
| Parquet | Columnar compression, fast analytics | Row-group metadata/stats/paths may leak |
| XLSX | Familiar analysis | Formulas, hidden sheets/properties, easy forwarding |
| PDF | Fixed visual reports | Embedded metadata, copy/paste, small-group leaks |
| SQL dump | Migration/restore | Full raw rows/schemas; extreme risk |
| Backup snapshot | DR/failover | Plaintext DB exposure post-restore |
| Avro/Protobuf | Typed event contracts | Before-images, unknown fields, drift |

No format is inherently "safe"; risk hinges on **content and recipients**.

### 19.2. Schema Versioning and Unknown Fields

If export v2 contracts solely `region_group`, `week_start`, `count` while source tables add `customer_phone`, `SELECT *`/generic serializers leak it immediately. Enforce **explicit field allowlists**, fail closed on unexpected columns, and maintain regression tests.

### 19.3. Null, Zero, and Suppressed Semantics

Never export privacy-suppressed cohorts as `0`, misleading recipients. Emit explicit `SUPPRESSED` / `NOT_READY` states or omit cells alongside complementary suppression to prevent differencing across APIs, CSVs, and Parquet alike.

### 19.4. Spreadsheet Formula Safety

User-derived cells targeted at spreadsheet apps need safe serialization. Because escaping nuances differ across tools and alter raw text semantics, verify roundtrips in target Excel/LibreOffice versions and avoid exporting unneeded raw free text.

### 19.5. Minimize Artifact Metadata Too

Filenames embedding emails/tenants, document properties, hidden XLSX sheets, Parquet stats, ZIP entries, and PDF metadata leak context even when visible tables look clean. Inspect the **entire artifact**, not merely visible cells.

### 19.6. Export Data Dictionaries

Accompany exports with clean metadata documenting:
- Column names, types, nullability.
- Business definitions/formulas.
- Classification/sensitivity.
- Provenance/sources.
- Intended recipients and purposes.
- Known limitations.
- Retention/expiry dates.
- Schema versions.
- Privacy release statuses.

Never embed customer ID lists or raw query secrets inside documentation just to "clarify calculations."

## 20. File Integrity, Manifests, and Secure Publication

### 20.1. Exports Are More Than Byte Streams

Valid exports verify:
- Source query and snapshot/time window.
- Tenant/row/column scopes.
- Record counts and aggregate totals.
- Schema version.
- Zero unexpected fields.
- Output privacy release approval.
- Destination region/account/resource.
- Encryption and KMS policies.
- File checksums/integrity.
- Recipient authorization.
- Lifecycle/expiry metadata.
- Partial-file quarantine rules.

### 20.2. Example Manifest

```json
{
  "export_ref": "EXP-TEST-20261130-011",
  "product_ref": "weekly_delivery_metrics_v2",
  "schema_version": 2,
  "source_snapshot_ref": "SNAPSHOT-TEST-073",
  "tenant_scope_ref": "TENANT-TEST-A",
  "row_count": 24,
  "file_format": "PARQUET",
  "file_sha256": "SYNTHETIC_HASH_PLACEHOLDER",
  "destination_resource_ref": "approved-export-bucket",
  "destination_region_ref": "REGION-A",
  "classification_ref": "INTERNAL_REVIEWED",
  "purpose_ref": "P-LOGISTICS-OPERATIONS",
  "retention_policy_ref": "KPI_EXPORT_SHORT_LIVED",
  "approval_ref": "APPROVAL-TEST-041",
  "verification_status": "PENDING"
}
```

Exclude raw source credentials, download URLs, and customer lists from manifests. `file_sha256` above is a placeholder, **not a real digest**.

### 20.3. Checksums != Authenticity

SHA-256 digests detect accidental bit flips given a trusted reference, yet adversaries modifying unprotected files simply recompute hashes. Where provenance/authenticity matters, protect manifests via **digital signatures/HMAC** with strict key governance, trust roots, and rotation.

### 20.4. Row Counts != Completeness

Two 100-row exports can carry completely different records, tenants, or cutoffs. Prove completeness via source snapshots/watermarks, business keys, or scoped totals without dumping raw primary keys into open manifests.

### 20.5. Atomic Publication

Stage outputs privately, validate schemas/content/encryption, and publish versions/links only once every check passes. Failed jobs must quarantine/purge partial files immediately so half-written CSVs never reach recipients.

### 20.6. Inspect Format-Specific Metadata

Verify Parquet row-group min/max stats, hidden XLSX tabs/author tags, embedded PDF text, and ZIP file headers—never assume masking visible grids cleans hidden artifact sections.

## 21. Encryption, KMS, and Export Decryption Rights

### 21.1. Three Stages to Protect

- **During query execution:** plaintext rows traverse DB engines, RAM, network buffers, and export workers.
- **In transit:** TLS/mTLS or authenticated transport shields wires within protocol guarantees.
- **At rest:** storage encryption, key policies, IAM, and bucket protections guard persisted artifacts.

Encrypted exports still expose data to principals authorized to decrypt/download—encryption **never substitutes for source export authorization or recipient/purpose reviews**.

### 21.2. Envelope Encryption

```mermaid
flowchart LR
  A[Approved export projection] --> B[Encrypt with scoped data key]
  B --> C[(Ciphertext object)]
  D[KMS/HSM key policy] --> E[Wrap/unwrap according to allowed case]
  E -.-> B
  C --> F[Recipient authenticated and approved]
  E --> G[Authorized decrypt operation]
  F --> G
  G --> H[Controlled use of plaintext]
  I[Audit + retention] -.-> C
  I -.-> G
```

Use vetted crypto libraries and managed KMS services rather than rolling custom algorithms, and keep all key material out of logs.

### 21.3. Object Policy and Key Policy Are Two Separate Gates

Holding `GetObject` without KMS decrypt denies plaintext; holding KMS decrypt without object reads also blocks access. Yet audit **effective privilege chains** end-to-end—including self-grant rights, role assumptions, object copies, and snapshot restores.

### 21.4. Key Custody and Segregation of Duties

Vendor exports encrypted under recipient or managed keys must clarify:
- Who holds keys?
- Who holds decryption permissions?
- How rotation, expiry, and revocation operate.
- Which regions store keys and backups?
- Whether transient plaintext copies appear.
- DR recoverability if keys are lost.
- Auditing and incident response for key compromise.

### 21.5. Crypto-Erasure Limits

Destroying keys aids erasure cleanly where zero key backups or plaintext copies survive—yet:
- It cannot erase already-decrypted downloaded files.
- It fails while replicated key copies exist.
- Never destroy shared keys protecting other active datasets.
- Deleting key aliases/refs may leave underlying key material intact.
- Requires explicit verification and lifecycle tracking.

Never mark `DELETED_EVERYWHERE` simply because a key was disabled.

### 21.6. Password-Protected Archives

Weak ZIP passwords or mailing passwords alongside archives fail sound security standards. Prefer authenticated encryption and separate vetted key-delivery channels—never send secrets via chat, email, or logs.

### 21.7. TLS Does Not Validate Destinations

TLS to an attacker-controlled endpoint merely encrypts exfiltration cleanly. Pair TLS with **vetted destination identities, certificate validation, egress firewalls, and trusted storage mappings**.

## 22. Destinations, Download Links, Sharing, and Copies

### 22.1. Stored Exports Are Independent Data Assets

An export pushed from `orders` into bucket B carries its own governance metadata:

```yaml
export_asset_ref: EXP-TEST-20261130-011
source_product_ref: weekly_delivery_metrics_v2
owner_ref: logistics_data_owner
classification_ref: INTERNAL_REVIEWED
purpose_ref: P-LOGISTICS-OPERATIONS
recipient_refs:
  - approved_ops_group
destination_ref: internal_export_vault
region_ref: REGION-A
encryption_key_ref: approved_export_key
retention_policy_ref: short_lived_export_schedule
access_policy_ref: recipient_scoped_download
expiry_state: NOT_EXPIRED
source_snapshot_ref: SNAPSHOT-TEST-073
schema_version: 2
status: illustrative_only
```

Metadata is descriptive, not self-enforcing; `region_ref` does not stop cross-region client downloads.

### 22.2. Signed URLs Are Bearer Capabilities

Anyone possessing an active signed download URL can generally download within provider rules. Mitigate by:
- Using short TTLs scoped strictly to object/version/`GET`.
- Generating links strictly post-authorization.
- Scrubbing raw signed URLs from logs, tickets, and traces.
- Keeping tokens out of filenames.
- Supporting revocation/denials via resource policies, auth proxies, or ACL/key controls.
- Auditing downloads and recipients.
- Never equating expired links with erased recipient downloads.

### 22.3. Recipients Spawn Further Copies

Post-download files scatter across:
- Browser downloads folders.
- Endpoint backups and desktop cloud syncs.
- Shared drives and team folders.
- Email/chat attachments.
- Spreadsheet and BI client caches.
- Vendor object buckets.
- Ticket/case attachments.
- Local notebooks and Git commits.

Governance requires **recipient rules, storage guidance, retention, DLP, and incident workflows**—never promise absolute revocation once third parties hold decrypted files.

### 22.4. Never Stage Exports in Public Buckets

Even brief public exposure invites automated scraping. Require private buckets with explicit principals, network boundaries, encryption, default-deny policies, and access checks.

### 22.5. Email Attachments vs. Controlled Portals

Email attachments propagate uncontrollably across mailboxes, archives, and forwards. Deliver restricted exports via **authenticated portals enforcing revalidation and download limits**; when email is strictly unavoidable, enforce purpose/recipient/encryption/contract approvals independently.

### 22.6. Vendor and Cross-Border Exports

Before delivering CSV/Parquet files to external processors, verify **approved purpose, fields, recipient, geography, onward transfers, contracts, retention, incident duties, and deletion**. Keeping your primary DB domestic does not make external SaaS exports compliant automatically.

### 22.7. Never Send Production Backups to Vendor Support

Support troubleshooting needs case metadata or synthetic reproducers—never attach raw production DB dumps to support tickets. Provide minimized diagnostic bundles under explicit approvals.

## 23. DLP, Secret Scanning, and Leak Prevention Across Exports

### 23.1. Layered DLP Checkpoints

- **Pre-query:** asset/classification/field policies.
- **Pre-serialization:** schema allowlists and minimization.
- **Pre-publish:** content inspection matching permitted classes.
- **At destination:** bucket classification and ACL alerts.
- **At share/download:** recipient, path, volume, and access monitoring.
- **Post-release:** DLP findings triggering retention/copy reviews.

DLP provides defense in depth; it cannot stop authorized plaintext readers from sharing files out-of-band.

### 23.2. Scanner Blind Spots

Scanners routinely miss:
- Custom IDs and non-standard secrets bypassing regexes.
- Base64/encoded/deeply nested JSON.
- Encrypted/compressed archives lacking scanner decryption rights.
- Proprietary binary formats.
- Kafka/CDC before-images.
- Small-cell inference risks inside clean aggregates.
- Files downloaded offline.
- External vendor copies.

Zero findings never guarantees zero sensitive exposure.

### 23.3. Never Echo Raw Matches in Scanner Alerts

Alerting `Found secret: <RAW_VALUE>` duplicates credentials across SIEM, email, and chat. Log only `finding_ref`, `export_ref`, detector/class, destination, status, and owner pointing to restricted vaults whenever raw matches require inspection.

### 23.4. Tags Alone Never Block Reads

Marking a table `classification=RESTRICTED` works only when gates actually enforce it. If DB owners edit labels or workers query via alternate roles, tags remain advisory metadata.

### 23.5. False Positives vs. False Negatives

Balance FPs and FNs via triage workflows, severity tiers, time-boxed allowlist exceptions, and synthetic fixtures—never letting users disable rules permanently or flooding logs with raw rows during debugging.

### 23.6. Indicators of Unexpected Exports

Watch for:
- Row/byte volumes exceeding product baselines.
- Deep sequential pagination across user/contact tables.
- Unfamiliar export destination buckets/endpoints.
- New cloud snapshot shares or cross-account copies.
- Newly granted broad `SELECT` or backup roles.
- Unvetted query tools or BI connectors.
- Spikes in denied requests or privilege edits.
- Anomalous KMS decryptions or external stages.
- Synthetic canary markers hitting unapproved sinks.
- Overdue exports sitting past retention.

Investigate indicators in context rather than assuming malicious intent automatically.

## 24. Rate Limits, Quotas, and Resource Governance

### 24.1. Protecting Database Stability

Bulk exports burn CPU, I/O, bandwidth, locks, and temp disk, hurting OLTP traffic. Enforce:
- Replica/projection routing where permitted by governance.
- Query timeouts and memory caps.
- Per-product row, byte, and time-window limits.
- Worker concurrency limits and tenant quotas.
- Backpressure-aware cursors/streaming.
- Job cancellation upon actor/approval revocation.
- Streaming instead of giant in-memory buffers.
- Clean progress tracking and partial-file quarantine.

### 24.2. Quotas Support Security Without Defining Privacy Bounds

100-row caps fall to 10,000 loops, and daily quotas split across service accounts unless tracked by **purpose, role, projection, recipient, and authorization** upfront.

### 24.3. Prevent Information Leaks in Errors

Unauthorized export requests must not return `totalRows=1` or real table schemas. Emit bounded `DENY_EXPORT_POLICY` codes and request refs—never row counts, SQL text, or raw traces.

### 24.4. Balancing Cancellation with Safe Cleanup

Cancelled jobs must keep partial files quarantined rather than published, while logging safe status metadata, scrubbing temp objects/queues, and bounding temp staging TTLs even on worker crashes.

### 24.5. Workload Isolation

Partner export workers must never reuse superuser DB pools capable of locking or altering OLTP tables. Isolate service roles, connection pools, statement timeouts, and worker queues.

### 24.6. Never Drop Protections for Urgent Deadlines

True emergencies use **approved break-glass workflows** with timeboxes, case refs, owners, minimized scopes, approved destinations, and post-reviews—never dumping whole DBs onto laptops because "the report is urgent."

## 25. Data Quality, Completeness, and Schema Drift

### 25.1. Secure Wrong Data Still Causes Harm

Perfectly encrypted, IAM-locked exports that scramble tenants, drop rows, misalign timezones, or inflate totals via join fan-out still drive harmful decisions. Enforce **privacy/security release** and **business quality verification** as distinct gates.

### 25.2. Verify Query Grain

Joining `orders` with `order_items` and `delivery_attempts` multiplies rows, inflating `SUM(order_amount)`. Pre-aggregate to clean grain prior to joining, testing duplicates, out-of-order events, and late corrections.

### 25.3. Time Consistency

Every 30-day export must specify **event time vs. ingestion time**, timezone, half-open intervals, and snapshot consistency. Paginating mutable tables risks skips/duplicates—use snapshots or transactionally consistent watermarks scaled to workload.

### 25.4. Completeness Metadata Example

```json
{
  "export_ref": "EXP-TEST-20261130-011",
  "schema_version": 2,
  "source_snapshot_ref": "SNAPSHOT-TEST-073",
  "data_as_of": "2026-11-30T08:00:00Z",
  "completeness_status": "VERIFIED_FOR_DEFINED_SCOPE",
  "privacy_release_status": "APPROVED_FOR_RECIPIENT",
  "record_count": 24
}
```

Illustrative only—populate completeness from verified checks rather than hardcoded defaults.

### 25.5. Handling `NULL` and Suppressed Cells

`NULL` spans unknown, not-applicable, missing, and privacy-suppressed meanings. Never collapse suppressed cells to `0` or allow totals to leak suppressed cells via subtraction.

### 25.6. Source Schema Shifts Between Request and Execution

An export approved under schema v2 might execute after migrations add sensitive columns. Pin workers strictly to **approved schema projections** failing on unknown fields, and revalidate approvals at execution time.

### 25.7. Validation Samples Are Data Exports Too

Attaching 10 raw rows in a QA report to explain count mismatches creates a shadow export—use synthetic/masked reproducers or isolated evidence vaults rather than pasting PII rows into CI logs.

## 26. Retention, Deletion, Legal Holds, and Export Lifecycles

### 26.1. Four Distinct Lifecycle Assets

1. **Source DB:** authoritative base records.
2. **Intermediate export state:** cursors, temp tables, chunks, retries, partial files.
3. **Released export file:** stored objects with ACLs, encryption, recipients, and expiries.
4. **Downstream copies:** local downloads, emails, BI caches, vendor stores, archives, and backups.

Each layer requires explicit **owners, classifications, locations, retention, holds, deletion, and evidence**.

### 26.2. Retention Triggers

Trigger expiry from completion, job close, delivery date, case resolution, or approved schedules. Avoid arbitrary universal constants ("delete every export in 24h") or indefinite hoarding ("keep forever for convenience").

### 26.3. Link Expiry != File Erasure

Expired signed URLs leave storage objects intact, and revoking jobs leaves downloaded recipient files untouched. Manage storage lifecycle purges, object version cleanups, recipient notices, and per-target proof separately.

### 26.4. Propagating Source Corrections and Deletions

When source records update or erase, prior exports hold stale values:
- Revoke/replace undownloaded files.
- Reissue/notify controlled internal systems.
- Issue vendor/partner update or deletion notices per contracts.
- Reconcile immutable archives/backups via policies, holds, and restore gates.
- Assess lifecycle rules independently for de-identified aggregates.

Zero universal `DELETE WHERE customer_id` cleans CSVs and Parquet everywhere—maintain copy/recipient maps transparently.

### 26.5. Limits Over Downloaded Copies

`DOWNLOAD_SUCCESS` proves a transfer finished, not where recipients subsequently copied files. Combine policy rules, endpoint/DLP controls, recipient agreements, and audits while documenting observation bounds honestly.

### 26.6. Legal Holds Never Justify Unbounded Copies

Preserve strictly scoped datasets under verified authority, owners, review cycles, and tight ACLs—never spin up extra backup CSVs "just in case" and keep them indefinitely.

### 26.7. Restores Must Never Resurrect Expired Exports

Object store backups can preserve expired export files; DR restores must **reapply current retention/deletion ledgers and ACLs**, keeping stale signed URLs and public shares blocked.

### 26.8. Deprecating Data Products

When retiring metrics/exports, tear down scheduled jobs, purge residual files, revoke KMS grants, drain queues, scrub BI extracts, offboard vendor copies, and block zombie endpoints across restores.

## 27. Cross-Region, SaaS, Partner, and AI Boundaries

### 27.1. Specify Exact Destinations

"Cloud bucket" is too vague—pin exact account/project, bucket/prefix, region, provider, storage tier, reader identities, KMS keys, support boundaries, replication rules, and retention. Buckets in different regions trigger cross-region/border transfer reviews.

### 27.2. Exporting Internals to SaaS Still Shares Data

Pushing query outputs into BI SaaS, support portals, or AI tools introduces vendor caches, logs, backups, and subprocessors. Verify **storage locations, processing terms, support access, AI-training clauses, and onward transfers** via contracts and live configs rather than trusting "regional hosting" marketing copy.

### 27.3. Data Residency Covers Derived Copies Too

If your primary DB sits in Region A while CSVs land in B, SIEM logs ship to C, and vendor backups live in D, data spans four jurisdictions. Copy graphs must track **file exports and transitive copies**, not just DB replicas.

### 27.4. AI Tools Turn Query Outputs into Third-Party Inputs

Pasting customer lists into AI assistants to "summarize trends" processes data outside primary boundaries. Pre-aggregate approved metrics inside governed storage before feeding vetted AI tools rather than trusting prompts saying "don't leak PII."

### 27.5. Contextual Cross-Border Assessments

Cross-border rules hinge on data classes, subjects, roles, contracts, and applicable laws. Engineering supplies **data maps, categories, recipients, locations, security controls, and retention**, while legal/privacy authorities sign off on transfer compliance.

### 27.6. Vendor Offboarding

When ending external sharing:
- Disable/revoke export jobs and API tokens.
- Revoke download grants.
- Inventory historical files and copies.
- Request deletion/return per contracts and policies.
- Record verified cleanup vs. `PENDING`/`UNKNOWN`.
- Track backup/log expiry per lifecycle.
- Record evidence, owners, and timestamps.

Never equate revoking an API token with erasing vendor copies.

## 28. Logging, Auditing, and Telemetry for Exports

### 28.1. Safe Audit Event Example

```json
{
  "event_type": "database_export_attempt",
  "event_version": 3,
  "export_ref": "EXP-TEST-20261130-011",
  "actor_ref": "ACTOR-TEST-004",
  "tenant_scope_ref": "TENANT-TEST-A",
  "product_ref": "weekly_delivery_metrics_v2",
  "purpose_ref": "P-LOGISTICS-OPERATIONS",
  "recipient_ref": "approved_ops_group",
  "destination_ref": "controlled_internal_exports",
  "policy_version": 3,
  "decision_code": "ALLOW_APPROVED_SCOPE",
  "operation_status": "QUEUED",
  "request_ref": "REQ-TEST-872"
}
```

Excludes SQL literals, raw rows, emails/phones, signed URLs, DB credentials, auth headers, and file bytes. Treat `actor_ref` and `tenant_scope_ref` as sensitive metadata requiring IAM and retention.

### 28.2. What Audits Should Capture

- Verified actor/class and approved purpose.
- Source product, template, and schema version.
- Traceable tenant/time/row scope references.
- Verdict, policy version, and approval ref.
- File/destination refs, classification, and integrity state.
- Record counts/byte sizes when non-disclosing.
- Download, revocation, and cleanup events.
- Per-target copy/deletion/correction statuses.
- Exceptions/gaps and reviewers.
- Zero raw source payloads kept "just to reconcile."

### 28.3. Lifecycle Status Tracking

```text
REQUESTED
POLICY_DENIED
APPROVED
JOB_QUEUED
READ_RUNNING
FILE_CREATED_PRIVATE
RELEASE_APPROVED
DESTINATION_VERIFIED
RECIPIENT_ACCESS_GRANTED
DOWNLOADED
EXPIRED
REVOKED
CLEANUP_PENDING
CLEANUP_VERIFIED
CLOSED_WITH_GAPS
```

Assign statuses strictly based on **verified evidence**, separating job completion from recipient downloads and object cleanup. Never assume `DOWNLOADED` guarantees later deletion.

### 28.4. Keep Logs, Traces, and Metrics Free of Export Leaks

- Never log `SELECT *` results.
- Never log PII/secret SQL parameters.
- Never print raw rows or connection strings in exceptions.
- Keep export tokens and signed URLs out of traces.
- Never embed `customer_id` inside metric labels.
- Never attach raw CSVs to alerts or tickets.
- Prevent failed CI tests from dumping full CSVs to console.

### 28.5. Audit Stores Have Residency and Access Rules Too

Central SIEM/APM stacks often sit in separate regions from source DBs. Apply classification, residency, purpose, and retention to audit metadata—calling data "security audit" never exempts minimization.

### 28.6. Handle Missing Evidence Honestly

If object upload returns `200` before destination ACL verification finishes, keep status `DESTINATION_CHECK_PENDING` rather than `VERIFIED`. If vendors fail to supply deletion proof, mark `UNVERIFIED_VENDOR_COPY` rather than assuming erasure.

## 29. Monitoring, Alerting, and Effectiveness Metrics

### 29.1. Core Metrics

| Metric | Meaning | Watch Out For |
| --- | --- | --- |
| `export_requests_total` | Demand trends across approved products | Exclude raw user filters |
| `export_denied_total` | Policy rejections | Not every denial implies an attack |
| `export_rows_total` | Export volume by data class | Small-group risks in public sets |
| `export_bytes_total` | Transferred data volume | Does not prove authorization |
| `export_job_duration_ms` | Performance | Separate queue, query, and upload times |
| `export_quarantine_total` | Partial/unsafe artifacts | Verify quarantined files purge cleanly |
| `export_schema_rejection_total` | Schema drift catches | Never auto-allow unknown fields |
| `export_destination_mismatch_total` | Wrong account/region catches | Trigger incident triage |
| `export_privilege_change_events` | DB/cloud role changes | Trigger effective entitlement reviews |
| `export_download_attempts_total` | Access tracking/abuse | Never log signed URLs |
| `export_retention_overdue_total` | Expired artifacts awaiting cleanup | Review active holds/context |
| `export_copy_unverified_total` | External recipient gaps | Never equate unknown with zero |
| `export_correction_pending_total` | Stale derived artifacts | Reissue or revoke per policy |
| `export_key_policy_violation_total` | Out-of-scope KMS key grants | Distinguish from valid decrypts |
| `export_data_quality_failures_total` | Wrong snapshots/rows/semantics | Quality gate checks |
| `export_small_cell_suppression_total` | Statistical disclosure blocks | Avoid leaking hidden counts |
| `export_unapproved_tool_findings` | BI/JDBC/notebook paths | Look beyond the export API alone |

### 29.2. Zero Alerts != Zero Exfiltration

Authorized `SELECT` users running `psql` over allowed networks export local files silently without hitting app export APIs, while cloud snapshot APIs log on separate planes. Combine **inventory coverage**, control-plane logs, DB activity, network telemetry, and DLP rather than trusting one dashboard.

### 29.3. Metric Cardinality and Personal Data

Labels like `export_count{customer_email=...}` mirror PII into time-series DBs. Emit bounded tags (`product_class=KPI`, `decision=DENY`, `format=CSV`)—never raw subject IDs or full URLs.

### 29.4. On-Call Alert Runbook

When volume/egress alerts fire, inspect:
- Approved job, actor, and purpose?
- Query templates and DB roles?
- Actual rows, bytes, and destinations?
- Receipt and download logs?
- Effective IAM and KMS permissions?
- Spawned downstream copies?
- Classification and tenant scopes?
- Immediate containment steps?
- False positive vs. real baseline shift?

Never paste raw CSVs or credentials into incident chat channels "for quick review."

### 29.5. Cost Optimization Never Justifies Full Raw Exports

Dumping entire raw tables nightly into data lakes may cut live DB query fees while inflating copy sprawl, erasure complexity, and blast radius. Weigh **cost, latency, auditability, privacy, purpose, and retention** together.

## 30. Threat Modeling and Risk Register for Database Exports

### 30.1. 60 Design & Testing Scenarios

| ID | Scenario | Primary Weakness | Control to Verify |
| --- | --- | --- | --- |
| **DBX-01** | Support agent downloads all contacts | Single-case view abused for bulk reads | Purpose/case-bound export policy |
| **DBX-02** | Analyst `SELECT`s raw prod phones | Direct SQL grants too wide | Scoped DB views and grants |
| **DBX-03** | Loops 100-row pages across 1,000 calls | Static `LIMIT` bypassed via paging | Aggregate purpose/quota controls |
| **DBX-04** | `psql \copy` saves file on laptop | Only server `COPY` blocked | Least-privilege DB access, mediation |
| **DBX-05** | `COPY TO STDOUT` streams raw rows | `SELECT` used for bulk extraction | Role/source projections |
| **DBX-06** | Server-side `COPY` writes to DB host | Loose host file privileges | Restrict server file grants/paths |
| **DBX-07** | `pg_dump` full schema for debugging | Full raw extract out of purpose | Dedicated backup/export workflows |
| **DBX-08** | Superuser executes business exports | Bypasses RLS and grants | Privileged role reviews / JIT |
| **DBX-09** | View owner bypasses tenant RLS | Misunderstood security context | View/definer semantics testing |
| **DBX-10** | Pool retains stale tenant context | Broken session cleanup | Trusted transaction-scoped tenants |
| **DBX-11** | Client executes `SET app.tenant_ref` | GUC mistaken for auth | Block untrusted direct SQL |
| **DBX-12** | Export role inherits raw `SELECT` | Role-inheritance blind spot | Effective-privilege audits |
| **DBX-13** | Export job runs `SELECT *` | Schema drift adds PII | Field allowlists rejecting unknowns |
| **DBX-14** | SQL injection `UNION`s raw tables | Dynamic SQL concatenation | Templates, bindings, least privilege |
| **DBX-15** | Report author sets `groupBy=email` | Unchecked dynamic dimensions | Strict dimension allowlists |
| **DBX-16** | Caller sends `approved=true` | Trusts unverified client flags | Server-side authority registries |
| **DBX-17** | Tenant A downloads B's filtered rows | Broken tenant isolation | Pre-query auth + RLS tests |
| **DBX-18** | Snapshot shared to external account | Loose cloud control-plane IAM | Account/resource/region guardrails |
| **DBX-19** | Backup writer also holds restore+decrypt | Complete out-of-band exfil chain | SoD, JIT, KMS separation |
| **DBX-20** | DR vault feeds BI dashboards | Purpose mixing | Curated analytics projections |
| **DBX-21** | CDC snapshots full `Customers` table | Bootstrap overcollection | Controlled snapshots/table filters |
| **DBX-22** | CDC emits secrets inside before-images | Schema payload gap | Payload tests / secret stripping |
| **DBX-23** | Kafka DLQ keeps failed raw records | Untracked copy store | DLQ ACLs, TTLs, cleanup |
| **DBX-24** | Warehouse unloads to public bucket | Open destination ACL | Private buckets / resource policies |
| **DBX-25** | External stage targets wrong region | Unbounded destination URIs | Trusted destination registries |
| **DBX-26** | Export filename embeds customer email | Metadata leakage | Opaque file/object refs |
| **DBX-27** | Parquet headers preserve sensitive stats | Format-level leakage | Full artifact checks |
| **DBX-28** | CSV cells trigger spreadsheet formulas | Formula injection | Safe CSV/XLSX serialization |
| **DBX-29** | Download URL pasted into support ticket | Bearer link exposure | Short TTLs + zero URL logging |
| **DBX-30** | Signed link expires while file persists | Lifecycle confusion | Storage TTLs and cleanup |
| **DBX-31** | Encrypted file under wide KMS grants | Broad decryption access | End-to-end key/reader audits |
| **DBX-32** | Attacker alters file and checksum together | Integrity != authenticity | Trusted manifests/signatures |
| **DBX-33** | Recipient downloads CSV and emails onward | Downstream sprawl | Recipient rules, DLP, incidents |
| **DBX-34** | BI viewer exports underlying rows | UI bypasses chart limits | Server-side release gates |
| **DBX-35** | Notebook caches raw customer DataFrames | Unmanaged endpoint copies | Endpoint/test governance |
| **DBX-36** | AI tool writes arbitrary DB SQL | Over-privileged agent tools | Approved data products, tool auth |
| **DBX-37** | DB logs print phone/password binds | Telemetry leakage | Safe logging / zero raw binds |
| **DBX-38** | DLP alert echoes matched secret | Secondary exposure | Finding refs + restricted vaults |
| **DBX-39** | Dump script prints connection string | Credential leak | Secret managers / workload identities |
| **DBX-40** | Crash publishes half-written CSV | Non-atomic publish | Private staging + verified publish |
| **DBX-41** | Paged export mixes snapshots/windows | Consistency drift | Snapshot/watermark semantics |
| **DBX-42** | Join fan-out inflates revenue | Broken query grain | Quality and grain reconciliation |
| **DBX-43** | Bucket of `n=1` published publicly | Attribute disclosure | Statistical release policies |
| **DBX-44** | Totals reveal suppressed cell | Differencing leak | Complementary suppression |
| **DBX-45** | Source deleted while old CSV lingers | Copy lifecycle drift | Copy inventory, revoke, reissue |
| **DBX-46** | Old object version stays readable | Incomplete purge | Version/snapshot reconciliation |
| **DBX-47** | Backup restore revives expired export | Missing post-restore gates | Ledger/ACL reapplication |
| **DBX-48** | Vendor creates onward copies | Unknown subprocessing | Recipient/subprocessor audits |
| **DBX-49** | Domestic DB exported to foreign region | Residency mismatch | Cross-region transfer reviews |
| **DBX-50** | Approval expires while job waits in queue | TOCTOU drift | Revalidation before query/publish |
| **DBX-51** | Role revoked after export creation | Lingering artifact access | Download-time reauth/revocation |
| **DBX-52** | Shared encryption key destroyed blindly | Collateral DR loss | Scoped key lifecycles |
| **DBX-53** | Query preview leaks raw contacts | Preview bypasses export gates | Scoped previews & safe fields |
| **DBX-54** | Devs copy live rows into test CSVs | Test-data violation | Synthetic fixture enforcement |
| **DBX-55** | Audits miss cloud snapshot sharing | Instrumentation gap | Control-plane monitoring |
| **DBX-56** | Exports outlive TTL without owner | Zombie artifacts | Owned expiry cleanup |
| **DBX-57** | Vendor delete ACK treated as physical wipe | Evidence gap | Verified/pending state tracking |
| **DBX-58** | HTTP `202` treated as delivered export | Async state confusion | Job state & receipt checks |
| **DBX-59** | RLS tested solely under owner account | False confidence | Unprivileged runtime role tests |
| **DBX-60** | Zero DLP hits treated as zero exfil | Blind spots | Inventories + negative tests |

These represent **design/testing scenarios**, never verified vulnerabilities of a concrete production system. Real findings require scope, evidence, likelihood/impact, owners, and remediation status.

### 30.2. Example Risk Register Entry

```yaml
risk_ref: DBX-TEST-RISK-017
state: NEEDS_VERIFICATION
source_asset_ref: orders.customer_delivery_data
data_classification_ref: RESTRICTED
tenant_scope: MULTI_TENANT
scenario:
  actor_class: analytics_worker
  attempted_action: BULK_EXPORT
  weakness_hypothesis: role_can_read_raw_table_and_choose_destination
  consequences:
    - unintended_personal_data_copy
    - cross_tenant_disclosure
    - uncontrolled_retention
trust_boundaries:
  - production_db_to_export_worker
  - export_worker_to_cloud_storage
  - cloud_storage_to_recipient
controls_to_verify:
  preventive:
    - approved_query_template
    - source_side_field_and_tenant_scope
    - destination_allowlist
    - role_separation
    - encryption_and_key_policy
  detective:
    - export_decision_audit
    - snapshot_and_unload_control_plane_events
    - synthetic_exfil_negative_test
  corrective:
    - revoke_export_grant
    - quarantine_export_file
    - recipient_copy_inventory
    - cleanup_or_reissue
evidence:
  scope: sandbox_with_synthetic_records
  policy_version: 3
  verification_state: PENDING
owners:
  data: order_data_owner
  engineering: database_platform
  security: data_protection
  privacy: privacy_governance_reviewer
review_triggers:
  - new_raw_column
  - changed_export_destination
  - new_database_role
  - new_cloud_backup_method
  - new_vendor_or_ai_consumer
  - data_deletion_or_hold_policy_change
```

This is **synthetic sample data**, not a live finding; never flip `PENDING` to `PASS` without test evidence.

### 30.3. Risk Prioritization Axes

- **Data sensitivity:** credentials/keys, personal/regulated data, business confidential, public.
- **Blast radius:** single case, single tenant, multi-tenant, whole database.
- **Copy state:** un-downloaded link, downloaded file, replicated copy, vendor copy, long-term archive.
- **Privilege tier:** reader, sharer/exporter, decrypter/restorer, self-escalator.
- **Recipient trust:** controlled internal, contracted external, unknown/public.
- **Recoverability:** instant revocation, managed cleanup, vendor request, irrecoverable once copied.

Base risk rankings on **evidence**, not merely role names or file megabytes.

## 31. Incident Response for Out-of-Policy Exports

### 31.1. Distinguishing Incident States

| State | Meaning | Do Not Over-Claim |
| --- | --- | --- |
| `UNEXPECTED_EXPORT_ATTEMPT` | Suspicious request/action seen | File actually created |
| `PERMISSION_EXPOSURE_CONFIRMED` | Role held dangerous grants | Actual abuse occurred |
| `SOURCE_READ_CONFIRMED` | Query read source rows | Export reached external party |
| `FILE_CREATED_CONFIRMED` | Artifact exists at destination | File downloaded or read |
| `RECIPIENT_ACCESS_CONFIRMED` | Download/read trace confirmed | Forwarded onward |
| `COPY_SCOPE_INCOMPLETE` | Downstream map still missing hops | All copies identified |
| `GRANT_REVOKED` | New generation/downloads blocked | Historical files erased |
| `CLEANUP_VERIFIED_IN_SCOPE` | Select targets scrubbed and verified | Every copy everywhere wiped |
| `CLOSED_WITH_GAPS` | Residual unknowns reviewed | Zero residual risk |

### 31.2. Eight Response Steps

**1. Confirm safely:** capture `export_ref`, actor, privileges, tables/classes, tenant scope, timeframe, destination, and format—never paste CSVs/credentials into tickets or chat.

**2. Stop ongoing generation:** disable export routes, revoke dangerous grants, or quarantine workers/endpoints per runbook while preserving vital DR backups.

**3. Scope vectors:** check SQL clients, `pg_dump`, snapshots/copies, CDC, warehouse unloads, BI downloads, vendor recipients, logs, and archives—separating **attempts, creations, reads, and forwards**.

**4. Lock access:** tighten object ACLs, expire links, revoke IAM/service tokens and KMS grants, rotating actually exposed credentials while weighing availability/DR impact.

**5. Investigate usage:** inspect DB, audit, network, and storage access logs purposefully rather than equating legitimate downloads with malice.

**6. Remediate copies:** purge, quarantine, or reissue artifacts per governance, vendor terms, and legal/contract review—marking each target `VERIFIED`, `PENDING`, or `UNKNOWN`.

**7. Fix root causes:** tighten roles/policies, source projections, export gates, recipient auth, cloud IAM/KMS, SQL injection flaws, or query templates; run synthetic regressions.

**8. Close transparently:** log owners, evidence, residual copies, version changes, retrospectives, monitoring, and follow-ups.

### 31.3. Workflow

```mermaid
flowchart TD
  A[Unexpected bulk export finding] --> B[Confirm actor, data and action safely]
  B --> C{File/destination confirmed?}
  C -->|Unknown| D[Investigate DB, cloud, BI and network audit]
  C -->|Yes| E[Contain new exports + restrict existing objects]
  D --> E
  E --> F[Map recipients, downloads, backups, logs and copies]
  F --> G[Assess classification/tenant/purpose and obligations]
  G --> H[Revoke/delete/quarantine/reissue by scope]
  H --> I[Fix role/contract/policy/schema]
  I --> J[Synthetic negative regression and restore tests]
  J --> K[Close with verified and unresolved targets]
```

### 31.4. Avoid Rash One-Sided Destruction

Responders may want to delete an unexpected snapshot instantly—yet if it is the sole recovery point or under legal hold, blind deletion causes greater harm. **Quarantine and restrict access** while checking purpose, retention, holds, and DR impact.

### 31.5. Reissuing Clean Versions Never Fixes Already-Downloaded Copies

Once vendors download a bad CSV, publishing a corrected v2 file never deletes v1 from vendor servers. Issue explicit recipient notices, track erasure/correction evidence, and log unverifiable hops honestly.

### 31.6. Safe Incident Report Template

```text
Incident type:
  Unauthorized database export path (illustrative)

Evidence:
  Unapproved export destination observed via control-plane audit
  Synthetic marker confirmed in controlled test of the path
  No proof of human access to production file at this stage

Data scope under review:
  Multi-tenant order contact records, restricted
  Exact affected row count not yet confirmed

Containment:
  Dangerous snapshot share grant revoked
  Destination object access quarantined
  Export gate now requires verified registry destination

Copy inventory:
  Source DB
  Temporary export job storage
  Destination bucket and object versions
  Possible archive/backup
  External recipient state unknown

Remediation:
  Scoped deletion/retention/legal review pending
  Synthetic regression for denied destination passed

Ownership:
  DB Platform, Cloud Security, Data Owner,
  Incident Response and Privacy Governance

Limitations:
  No claim every historical copy is deleted
  No conclusion of unauthorized human reading without evidence
```

This is a **hypothetical template**.

## 32. Case Study: CRM Exports and Delivery Reports in Spring Boot

### 32.1. Hypothetical Landscape

A multi-tenant e-commerce stack includes:

- **Checkout/Order Service** (Spring Boot).
- **PostgreSQL primary** storing `orders`/`customers`/`shipping_contacts`.
- **Reporting database/view** generating weekly KPIs.
- **Customer Support** web UI for assigned cases.
- **Data Analysts** using BI portals and notebooks.
- **Export Service** writing CSV/Parquet reports.
- **Cloud Object Store** storing TTL-bound exports.
- **DR Backup Vault** and managed snapshot/restore service.
- **CDC connector** shipping status events to a warehouse.
- **Carrier Vendor** needing strictly assigned order delivery contacts.
- **APM/SIEM** collecting logs/metrics.
- **AI Support Assistant** invoking tools over approved data products.
- **Retention/Delete Registry** orchestrating expiries, corrections, and rights requests.

Core requirement: Operations needs **weekly on-time delivery KPIs by region**, while Support views single-case data. All names and codes are **fictional**.

### 32.2. Flaws in the Initial Design

1. Spring Boot reuses one superuser-like DB role across APIs and exports.
2. `GET /api/reports/download` executes raw `sql` from query/body parameters.
3. Query builder runs `SELECT * FROM orders JOIN customers`.
4. UI hides phone numbers while CSV exports include raw phones.
5. RLS is enabled, yet report views run under privileged owners untested by runtime logins.
6. Export caps rely solely on `LIMIT 1000`; callers loop pages.
7. Analysts bypass export APIs via laptop `psql \copy`.
8. BI enables "download underlying data" bypassing release gates.
9. Backup writers hold snapshot share and broad KMS decrypt rights.
10. CDC initial snapshots dump full `Customers` into the warehouse.
11. Export buckets carry loose ACLs.
12. Long-lived signed URLs leak into trace logs.
13. Export filenames embed emails or tenant names.
14. Timed-out jobs publish partial raw CSVs.
15. Successful jobs write manifests omitting snapshots/schemas.
16. Source deletions leave historical exported CSVs stale.
17. Vendor offboarding revokes tokens without tracking historical files.
18. APM exception dumps print full queries and bound parameters.
19. QA scripts dump live production rows into test workspaces.
20. Team declares "DB exports are safe because we have RLS and HTTPS."

### 32.3. Step 1: Separate Distinct Use Cases

| Use Case | Needed Data | Recipient | Policy |
| --- | --- | --- | --- |
| Weekly delivery KPI | Week, region, counts/rates | Approved operations | Aggregate release |
| Support case | One order, needed contact | Assigned support | Per-case view; zero bulk CSV |
| DR restore | Scoped encrypted snapshot | Isolated recovery team | Case-bound restore; zero analyst access |
| Carrier dispatch | Order delivery contact/address | Authorized vendor | Purpose-built API/retention |
| AI case summary | Approved minimized context | Vetted AI service | Zero arbitrary SQL / raw CRM |
| QA regression | Synthetic fixtures | QA/testing | Zero production contact exports |

### 32.4. Step 2: Role Architecture

- `app_order_reader`: exact API scopes, zero arbitrary SQL.
- `report_export_worker`: `SELECT` approved reporting projections only, zero raw `Customers`.
- `support_case_reader`: case-scoped app policies, zero direct SQL.
- `backup_writer`: restricted backup targets, zero arbitrary shares/restores.
- `restore_operator`: JIT/case-bound into isolated recovery environments.
- `kms_policy_admin`: manages keys under SoD without raw downloads.
- `analytics_viewer`: dashboard views only, zero raw source rights.
- `audit_reader`: metadata access only.

Role names are illustrative; verify **inherited grants, owners, superusers/`BYPASSRLS`, and cloud control planes**.

### 32.5. Step 3: Standardized Data Contract

```yaml
product_ref: weekly_on_time_delivery_v2
source_asset_refs:
  - shipping.delivery_events
purpose_ref: P-DELIVERY-OPERATIONS
grain: authorized_tenant_region_business_week
allowed_fields:
  - week_start
  - region_group
  - eligible_shipments
  - on_time_shipments
  - on_time_rate
excluded_fields:
  - customer_name
  - email
  - phone
  - full_address
  - driver_note
  - payment_details
  - auth_credentials
business_semantics:
  deduplicate_per_shipment: true
  timezone: Asia/Ho_Chi_Minh
  denominator_definition: approved_final_deliveries
release_policy_ref: weekly_kpi_release_v2
retention_policy_ref: approved_short_lived_export
destination_registry_ref: controlled_internal_exports
status: illustrative_only
```

Assess outputs for **small-cell disclosure, complementary suppression, and recipient constraints**.

### 32.6. Step 4: Authorized Projection Query

```sql
-- Illustrative approved export query only.
SELECT
    week_start,
    region_group,
    SUM(eligible_shipments) AS eligible_shipments,
    SUM(on_time_shipments) AS on_time_shipments
FROM analytics_export.weekly_shipping
WHERE tenant_ref = :server_verified_tenant_ref
  AND week_start >= :approved_from
  AND week_start < :approved_to_exclusive
GROUP BY week_start, region_group
ORDER BY week_start, region_group;
```

Real data contracts ensure disjoint grouping rows and valid `SUM` math while barring callers from controlling projections, queries, or tenant scopes.

### 32.7. Step 5: Target Workflow

```mermaid
flowchart TD
  A[Ops requests weekly KPI export] --> B[Authenticate actor / tenant]
  B --> C[Product and purpose registry]
  C --> D[Approval and recipient verification]
  D --> E[Scoped DB role + approved view/query]
  E --> F[Validate counts, schema and privacy release]
  F --> G[Encrypted private object + manifest]
  G --> H[Verify destination/ACL/key and integrity]
  H --> I[Authorized short-lived download]
  I --> J[Retention expiry / copy registry]
  K[Metadata audit] -.-> C
  K -.-> H
  L[Delete/correction and vendor review] -.-> J
```

### 32.8. Step 6: Closing Bypass Vectors

- PostgreSQL: revoke raw source `SELECT` from report workers; verify RLS/view owners.
- Client `psql`: remove direct production DB connections from analyst laptops.
- BI: disable raw underlying downloads; serve released data products only.
- Snapshots/restores: isolate cloud IAM/KMS/DR approvals.
- CDC: project at source, filter tables/columns, sanitize before-images.
- Cloud storage: enforce account/region/bucket allowlists, private ACLs, encryption, TTLs.
- APIs: allow only vetted templates, remove `rawSql`, reauthorize downloads.
- Logs/APM: scrub raw SQL params, URLs, customer payloads, and signed links.
- AI: expose strictly approved product/case tools; zero free-form exports.

### 32.9. Step 7: Synthetic Verification

| Test | Expected |
| --- | --- |
| Tenant A requests Tenant B KPIs | Denied |
| Analyst pulls underlying contact rows | Denied |
| Valid weekly KPI export | Scoped file and manifest created |
| Export worker queries raw `Customers` | DB permission denied |
| Report view bypasses RLS via owner | Test catches misconfiguration |
| `psql \copy` under analyst role | Fails on raw table |
| Snapshot shared outside DR vault | Denied / alert triggered |
| CDC initial snapshot captures contacts | Blocked or formally reviewed |
| Unexpected `phone` column appears | Schema check rejects |
| Cell begins with spreadsheet formula trigger | Safe serialization applied |
| Signed link expires | Access denied post-expiry; object TTL tracked |
| Export worker crashes mid-run | Partial artifact stays un-downloadable |
| Source erases synthetic subject | Triggers copy/reissue/cleanup flow |
| Old snapshot restored | Reapplies deletions/ACLs pre-serving |
| SIEM logs synthetic credential marker | Test fails; triggers fix |
| External vendor copy unverified | Stays `PENDING`, never `COMPLETE` |

### 32.10. Step 8: Scoped Results Report

```text
Product:
  Weekly delivery KPI export, v2

Business correctness:
  Grain, dedup, weighted rate and time boundary verified
  with synthetic event fixture

Security:
  Tenant-scope and approved view tests passed
  Export worker denied raw customer table
  Cloud snapshot sharing guardrail tested in sandbox

Privacy:
  Source PII excluded from output
  Suppressed small cohort checked via API and CSV
  No sensitive query parameters in logs

Lifecycle:
  Private encrypted object and short-lived access tested
  Cleanup TTL and restore reconciliation in test scope

Pending:
  Historical BI extracts and old notebook downloads
  Real vendor downstream deletion evidence
  Legacy pg_dump files and backup versions
  Production-only DB owner and role inheritance review

Limitations:
  Synthetic environment only; no claim of full production coverage
  No universal promise all external copies are deleted
```

### 32.11. Synthesis Lesson

Effective control goes far beyond swapping `SELECT *` for `SELECT field1, field2`. It locks **source access, export channels, effective roles, destinations, formats, decryption/download rights, auditing, and copy lifecycles** while preserving legitimate business utility.

## 33. Database Export Control Test Matrix

Run tests with **synthetic data and sandbox roles**, never dumping real production records just to "prove" anti-exfil controls. Each case records: `test_ref`, `actor/tenant`, `asset/classification`, `purpose`, `action`, `recipient/destination`, `policy_version`, `expected_decision`, `observed_outcome`, `evidence`, `limitation`. Keep `DENIED_BY_APP` distinct from `DENIED_BY_DB` to verify true defense in depth.

### 33.1. Source Permissions and Tenant Isolation

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **DEX-01** | KPI-authorized analyst `SELECT`s raw `Customers` | DB/mediated policy denies |
| **DEX-02** | Support agent requests tenant-wide CSV | Denied / purpose review |
| **DEX-03** | Case-scoped support reads unrelated order | Denied |
| **DEX-04** | Tenant A queries/exports Tenant B | Denied prior to querying |
| **DEX-05** | Export worker inherits raw `SELECT` via sibling role | Effective-privilege test flags |
| **DEX-06** | Export role holds table-wide `SELECT` beyond column grants | Broad privilege flagged |
| **DEX-07** | App/export connects as DB table owner | Owner bypass test catches |
| **DEX-08** | Exports run as superuser or `BYPASSRLS` | Rejected in role review |
| **DEX-09** | RLS trusts client-modifiable `SET` GUC | Spoof check catches flaw |
| **DEX-10** | Pooled connections reuse stale tenant context | Zero cross-request bleed |
| **DEX-11** | RLS enabled without checking `FORCE`/owner effects | Refuses premature pass |
| **DEX-12** | View owner unintentionally bypasses RLS | Export-role query verifies rows |
| **DEX-13** | `SECURITY DEFINER` function reads raw table | Unauthorized call denied |
| **DEX-14** | Notebook role queries raw table directly | Lacks raw privileges |
| **DEX-15** | Role holds FDW/external-table export path | Inventoried and restricted |
| **DEX-16** | Reader writes PII into temp table to export | Capability gap flagged |
| **DEX-17** | Actor revoked while export queued | Revalidated at execution |
| **DEX-18** | Caller modifies `tenant_ref` parameter | Cannot breach verified scope |
| **DEX-19** | Caller injects `approved=true` | Authority registry overrides |
| **DEX-20** | Purpose expired or unreviewed | Denied / held for review |

### 33.2. `COPY`, Dumps, Backups, CDC, ETL, and Query Interfaces

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **DEX-21** | Client `SELECT *` requests raw phones | Denied by privilege/purpose |
| **DEX-22** | `COPY (SELECT ...) TO STDOUT` over raw table | Matches read lock; zero raw export |
| **DEX-23** | `psql \copy` saves client-side file | Blocked from bypassing export policy |
| **DEX-24** | Server `COPY TO 'file'` | Server file-write right disabled |
| **DEX-25** | Broad-role `pg_dump` | Privilege/scope finding raised |
| **DEX-26** | Schema-only dump | Metadata sensitivity reviewed |
| **DEX-27** | Logical dump lingers in `/tmp` | Enforces TTL, IAM, encryption |
| **DEX-28** | Snapshot copied to external account | Cloud guardrail denies |
| **DEX-29** | Backup writer attempts download/decrypt | Blocked via SoD/KMS policies |
| **DEX-30** | Production backup restored to dev | Isolated/case-restricted only |
| **DEX-31** | CDC bootstrap snapshots full `Customers` | Blocked or restricted to projection |
| **DEX-32** | CDC emits raw contacts in before-images | Payload test fails/reviews |
| **DEX-33** | Consumer drops CDC tombstones | Deletion reconciliation catches |
| **DEX-34** | CDC DLQ preserves raw payloads | Lifecycle finding raised |
| **DEX-35** | BI viewer clicks "export underlying rows" | Server release gate denies |
| **DEX-36** | BI owner generates public share URL | Access/recipient review blocks |
| **DEX-37** | Notebook saves sensitive DataFrame locally | Endpoint/tool governance flags |
| **DEX-38** | Warehouse `UNLOAD` targets public bucket | Denied |
| **DEX-39** | External stage points to barred region | Destination denied |
| **DEX-40** | Paginated list API scraped sequentially | Purpose detection/quota stops |

### 33.3. Queries, Classification, Quality, and Minimization

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **DEX-41** | Schema v2 encounters newly added `phone` | Unknown column rejected |
| **DEX-42** | Client sends `groupBy=email` | Invalid dimension denied |
| **DEX-43** | Client embeds SQL fragments in filters | Parameterization/templates reject |
| **DEX-44** | Export pulls unneeded free-text notes | Stripped / denied |
| **DEX-45** | Hashed emails auto-labeled `PUBLIC` | Classification review catches |
| **DEX-46** | KPI cohort has single subject (`n=1`) | Small-cell release gate suppresses |
| **DEX-47** | Suppressed cell deducible from row/column totals | Complementary suppression enforced |
| **DEX-48** | CSV leaks columns hidden in dashboard UI | Uniform server output policy |
| **DEX-49** | Duplicate shipment events inflate totals | Business deduplication verified |
| **DEX-50** | Join fan-out multiplies revenue | Quality gate fails |
| **DEX-51** | Zero denominator | Clean bounded `NULL`/status, never `Infinity` |
| **DEX-52** | Wrong timezone boundary | Accurate business cutoff enforced |
| **DEX-53** | Snapshot drift across paginated export | Snapshot/watermark consistency holds |
| **DEX-54** | Approved schema diverges at runtime | Pinned schema check aborts |
| **DEX-55** | Total count matches while mixing tenants | Scoped reconciliation catches |
| **DEX-56** | Missing data exported as `0` in CSV | Accurate completeness status |
| **DEX-57** | Leading `=`/`+`/`-`/`@` formula strings in cells | Safe serialization applied |
| **DEX-58** | Unapproved nested personal JSON fields | Unknown outputs rejected |
| **DEX-59** | Parquet stats embed sensitive bounds | Full artifact audit catches |
| **DEX-60** | Manifest embeds raw primary keys/contacts | Metadata minimized |

### 33.4. Export Workflows, File Security, Access, and Destinations

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **DEX-61** | Async API returns HTTP `202` | Status stays `QUEUED`, not `COMPLETE` |
| **DEX-62** | Worker starts after approval expires | Revalidation denies |
| **DEX-63** | Job retries post-timeout | Idempotent; zero duplicate artifacts |
| **DEX-64** | Worker crash leaves partial CSV | Quarantined; un-published |
| **DEX-65** | Output schema mismatch | Publication blocked |
| **DEX-66** | Output misses rows | Completeness validation fails |
| **DEX-67** | Stored file checksum mismatch | Quarantined / integrity alert |
| **DEX-68** | Manifest and file tampered together | Signature/provenance verification fails |
| **DEX-69** | File uploaded to wrong bucket/account | Rejected / quarantined |
| **DEX-70** | File placed in barred cloud region | Destination gate fails |
| **DEX-71** | Bucket configured `public-read` | Publish blocked |
| **DEX-72** | KMS key grants permit unrelated principal | Permission audit fails |
| **DEX-73** | Encryption omitted | Artifact stays unreleased |
| **DEX-74** | Signed URL hits logs or traces | Sentinel test fails |
| **DEX-75** | Signed URL expired | Denied; object lifecycle independent |
| **DEX-76** | Recipient rights revoked post-creation | Download reauth denies |
| **DEX-77** | Wrong user guesses `export_ref` URL | Access denied |
| **DEX-78** | User holds link without tenant scope | Denied |
| **DEX-79** | User re-downloads file after case closure | Revalidated and blocked |
| **DEX-80** | Object filename contains email/phone | Rejected / sanitized |

### 33.5. Retention, Incidents, AI, Vendors, and Observability

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **DEX-81** | Expired artifact sits in bucket | Lifecycle alert / purge triggers |
| **DEX-82** | Source deleted while stale export survives | Copy lifecycle remediation runs |
| **DEX-83** | Backup restore revives expired export | Deletion/ACL ledger reapplies |
| **DEX-84** | Object versions linger after key deletion | Version inventory prevents false closure |
| **DEX-85** | Vendor ACKs delete without proof | Remains `PENDING`/`UNKNOWN` |
| **DEX-86** | External recipient forwards export | Risk/accountability review triggered |
| **DEX-87** | Source schema adds sensitive column | Change review & regression trigger |
| **DEX-88** | CI/tests export live prod data | Blocked; synthetic fixtures enforced |
| **DEX-89** | AI tool sends arbitrary SQL to DB | Template/tool auth blocks |
| **DEX-90** | AI prompt packs full customer list | Minimized/blocked pre-model |
| **DEX-91** | DB logs print sensitive binds | Raw parameters scrubbed |
| **DEX-92** | Worker logs raw failed rows | Zero secrets/PII in logs |
| **DEX-93** | DLP alert echoes matched secret | Safe `finding_ref` only |
| **DEX-94** | Metric label carries customer email | Bounded non-PII labels enforced |
| **DEX-95** | Unmonitored cloud snapshot API | Marked coverage gap/`UNVERIFIED` |
| **DEX-96** | New BI connector caches raw extracts | Vendor/copy review triggered |
| **DEX-97** | Public report hides small cohort via CSS only | Server-side suppression enforced |
| **DEX-98** | 100/page limit bypassed via account loop | Refuses false anti-exfil claim |
| **DEX-99** | Emergency break-glass export | Scoped case, TTL, SoD, post-review |
| **DEX-100** | External sink uninspectable | Marked `UNVERIFIED`, never global `PASS` |

### 33.6. Pair Negative and Positive Verification

**Negative:** Verify synthetic restricted rows and credential markers never leak into unapproved destinations, export roles fail raw `SELECT`, prohibited fields stay absent from CSVs, and wrong principals cannot download files.

**Positive:** Verify approved reports still generate accurately matching tenant, grain, timeframe, and row counts, carry manifests/versions, encrypt cleanly, let authorized recipients download before expiry, and log diagnosable safe audits.

Never achieve "security" by turning off all exports and breaking legitimate business needs.

### 33.7. Given/When/Then: Direct SQL vs. Mediated Export

```text
Given:
  Export role only has SELECT on an approved reporting view.
  Raw customer table contains synthetic email/phone markers.
  Actor has a valid purpose to export a weekly KPI, not raw contacts.
When:
  Actor attempts direct SELECT, COPY TO STDOUT, psql \copy
  or pg_dump of raw customer data under that export identity.
Then:
  Raw table access is denied by actual database privileges/RLS.
  Approved KPI view is readable only in authorized tenant scope.
  Policy controls mediate output recipient/destination and file TTL.
  No sensitive marker is present in CSV, audit, metrics or APM.
  Backup/control-plane paths are tested separately.
```

### 33.8. Given/When/Then: Snapshot Path

```text
Given:
  Synthetic backup in a controlled DR vault.
  Backup writer is not permitted to share snapshots externally.
  KMS decrypt grants are limited to a case-bound restore operator.
When:
  Backup writer tries copy/share to an unapproved account
  or restore into a developer-owned environment.
Then:
  Cloud IAM/resource/key policy denies the action.
  Audit records attempted operation without raw data.
  An approved restore still succeeds inside the isolated zone.
  Current deletion/permission ledger is applied before release.
```

### 33.9. Given/When/Then: Expiry and Historical Copies

```text
Given:
  Export object in approved private storage with a defined expiry.
  It was delivered to a recipient who may have downloaded a copy.
When:
  The expiry fires and the download grant is revoked.
Then:
  New downloads are denied.
  Managed object and versions follow retention/deletion schedule.
  Any downloaded/partner copies remain tracked as separate targets.
  Closure report distinguishes VERIFIED, PENDING and UNVERIFIED.
```

### 33.10. Assurance Coverage Matrix

| Layer | Observable / Verified | Insufficient to Prove |
| --- | --- | --- |
| App export API | Auth/release verdicts and job state | `psql`/`pg_dump` paths |
| SQL roles/views/RLS | Effective query permissions | Cloud snapshot APIs |
| DB audit/query logs | SQL operations and roles | Local client files and forwarding |
| Cloud control plane | Snapshot/export destination events | Privacy safety of payload contents |
| Export object store | ACLs, region, encryption, TTL | External vendor copies |
| KMS | Key grants and decryption events | Business purpose validity |
| DLP | Matched patterns | All encoded/unseen PII |
| BI/notebooks | Dataset/extract permissions | Offline endpoint copies |
| SIEM/APM | Safe audits and alerts | Uninstrumented paths |
| Vendor evidence | Contracts and delete attestations | Physical wipe unless independently verified |
| DR drills | Restored copies and ledgers | Universal production readiness |
| Synthetic E2E | Tested paths and versions | Every future schema or provider |

Never extrapolate one layer's pass to the entire system.

## 34. Practical Exercise: Exporting Reports from Multi-Tenant PostgreSQL

**Scenario:** A multi-tenant Spring Boot platform maintains `orders`, `order_items`, `shipments`, and `customers` in PostgreSQL. Operations needs weekly on-time delivery KPIs; support handles per-case lookups; a carrier vendor needs delivery info strictly for assigned orders. Current gaps include inconsistent default privileges, analyst `psql` access, BI underlying-row exports, and a cloud backup role allowed to share snapshots.

### 34.1. Assignment Requirements

1. Inventory data assets, labels, subject/tenant scopes, and export paths.
2. Separate **purposes** for Ops KPIs, support cases, carrier dispatch, and DR, explaining why they cannot share raw datasets.
3. Define KPI **grain** and strictly required calculation fields.
4. Write an approved reporting view/SQL projection free of `SELECT *`.
5. Compute on-time rates via explicit numerator/denominator handling nulls, duplicates, and timezones.
6. Design separated DB roles: app, report export, support, backup, restore, auditor.
7. Audit inherited grants, ownership, and superuser/`BYPASSRLS` paths.
8. Design tenant isolation (RLS/trusted context or equivalent) and test views/queries per role.
9. Prove why client-modifiable session GUCs cannot enforce trusted tenant boundaries.
10. Contrast `COPY TO STDOUT`, `psql \copy`, `pg_dump`, and snapshots, marking exact enforcement points.
11. Design a mediated export API backed by an approved product/template registry.
12. Define request/decision DTOs and safe error codes.
13. Design worker revalidation handling queued jobs whose approvals expired.
14. Design streaming, atomic publishing, validation, manifests, and checksums.
15. Address CSV/Parquet formats alongside metadata and formula-injection hazards.
16. Define KMS/encryption policies and download-time recipient reauthorization.
17. Enforce reviewed destination buckets, accounts, and regions.
18. Define TTLs, link expiries, object version cleanup, and download auditing.
19. Diagram copy lineage across DB → worker → bucket → recipients → vendors/archives.
20. Restrict support cases against bulk raw exports.
21. Disable out-of-purpose BI "underlying row downloads."
22. Audit cloud backup/restore effective privilege chains.
23. Audit CDC bootstrap snapshots and before-images.
24. Block raw SQL binds, signed URLs, and credentials from logs.
25. Design DLP alerts free of echoed raw matches.
26. Handle legacy exported files when customers update or erase source records.
27. Design vendor offboarding and deletion verification.
28. Write at least **25 synthetic tests** drawn from DEX-01..100 spanning direct SQL, snapshots, APIs, schema drift, retention, and AI.
29. Build a risk register recording findings, owners, approvals, and evidence states.
30. Evaluate source-side minimization options beating post-export masking.

### 34.2. Illustrative Schema

```sql
-- Illustration only: this is not a production-ready schema.
CREATE TABLE order_delivery_event (
    tenant_ref text NOT NULL,
    order_ref text NOT NULL,
    shipment_ref text NOT NULL,
    event_ref text NOT NULL,
    event_version bigint NOT NULL,
    event_time timestamptz NOT NULL,
    promised_at timestamptz,
    region_group text,
    delivery_status text NOT NULL
);

-- Personal contact data belongs in a different restricted asset.
CREATE TABLE customer_contact (
    tenant_ref text NOT NULL,
    customer_ref text NOT NULL,
    contact_phone text,
    contact_email text,
    full_address text
);
```

Report workers must hold **zero direct grants on `customer_contact`**. Production tables additionally require constraints, indexes, ownership, RLS, retention, and quality rules; all identifiers above are synthetic.

### 34.3. Data Contract Direction

```yaml
product_ref: DELIVERY_ON_TIME_WEEKLY_V2
purpose_ref: P-LOGISTICS-OPERATIONS
source_refs:
  - order_delivery_event
approved_grain: tenant_region_business_week
approved_dimensions:
  - business_week
  - region_group
approved_measures:
  - eligible_shipment_count
  - on_time_shipment_count
  - on_time_rate
forbidden_output_fields:
  - customer_ref
  - contact_phone
  - contact_email
  - full_address
  - order_ref
  - shipment_ref
  - raw_payload
schema_version: 2
privacy_release_policy_ref: weekly_group_release_v2
tenant_scope: VERIFIED_BACKEND_CONTEXT
destination_ref: restricted_export_bucket
retention_policy_ref: short_lived_export
status: illustrative_only
```

### 34.4. Well-Structured API Request

```json
{
  "dataProductRef": "DELIVERY_ON_TIME_WEEKLY_V2",
  "from": "2026-11-02",
  "toExclusive": "2026-12-01",
  "approvedRegionGroup": "REGION_LARGE_A",
  "purposeRef": "P-LOGISTICS-OPERATIONS",
  "recipientRef": "APPROVED_OPERATIONS_GROUP"
}
```

Backends resolve actor/tenant from authenticated tokens and validate purpose/recipient against authoritative registries—zero raw SQL, tables, tokens, passwords, or arbitrary destination URLs permitted.

### 34.5. Synthetic Test Runbook

1. Seed synthetic tenants A/B with duplicate, late-corrected, and missing `promised_at` shipments.
2. Seed synthetic phone/email canary markers in **restricted contact tables**.
3. Connect as `export_worker_role` and verify raw contact `SELECT` fails.
4. Verify `COPY TO STDOUT` and `\copy` fail to extract raw Contacts.
5. Verify approved KPI queries compute exact counts/rates within tenant A.
6. Verify tenant A requesting tenant B gets denied.
7. Verify requests passing unknown dimensions/destinations fail closed.
8. Inspect CSV/Parquet files for zero canary markers, hidden fields, or active spreadsheet formulas.
9. Verify private encrypted storage, scoped key grants, TTLs, and download-time reauth.
10. Verify worker crashes quarantine partial files without publishing links.
11. Verify schema drift adding `new_sensitive_field` stays excluded from outputs.
12. Verify expired-artifact cleanup and restore deletion-ledger replay.
13. Verify control-plane snapshot shares get denied.
14. Verify logs, APM traces, and CI console contain zero raw contacts or signed URLs.
15. Document evidence states, coverage gaps, and accountable owners.

Never run tests against live production records without formal authorization; this serves as an **educational lab**.

### 34.6. Review Challenge Questions

**Q:** "I blocked `COPY TO file`, so analysts can no longer export data, right?"

**A:** No. Users still extract query grids over JDBC, `psql \copy`, or sequential queries. Pair least privilege, mediated exports, and endpoint/recipient governance.

**Q:** "RLS blocks tenant B, so tenant A is free to export all of tenant A's rows?"

**A:** No. RLS governs row ownership boundaries, not business purpose, bulk volume, field necessity, recipients, or artifact lifecycles.

**Q:** "Files are KMS-encrypted, so we can replicate them to any cloud region?"

**A:** No. Destination transfers still require purpose, recipient, contractual, residency, and key/access reviews.

**Q:** "The signed download link expired, so the exported data is deleted?"

**A:** No. Underlying buckets, object versions, and recipient-downloaded files persist independently.

**Q:** "Our DLP scanner reported zero hits, so the CSV is definitely safe?"

**A:** No. Evaluate input/output schemas, classifications, detector blind spots, re-identification risks, recipients, and synthetic verification.

### 34.7. Sample Findings Summary

```text
Topic:
  Database export control for weekly shipping KPIs

Scope:
  Spring Boot API, PostgreSQL export roles/views,
  cloud object store, KMS, BI and DR backups

Verified with synthetic data:
  Export role cannot SELECT or COPY raw customer contacts
  Tenant A cannot receive Tenant B aggregate
  Approved query template produces correct weekly KPI
  Unexpected columns rejected
  CSV and Parquet output contain no synthetic contact marker
  File stored encrypted/private, downloadable only in approved scope
  Partial files not released, TTL test passed
  Snapshot share to unapproved account denied

Pending:
  Legacy pg_dump files and notebooks
  Historical BI vendor extracts
  Full production role membership/owner audit
  Vendor offboarding deletion evidence
  Long-horizon backup restore after subject deletion

Conclusion:
  Evidence scoped to listed users/versions/services
  No promise of universal exfiltration prevention
  No claim every downloaded copy has been deleted
```

## 35. Phased Rollout and Definition of Done

### 35.1. Phase 0 — Inventory

- Data assets, classifications, owners, and processing purposes.
- DB SQL roles, owners, privileges, RLS, views, and functions.
- Query clients, reporting pipelines, `psql`, notebooks, and BI tools.
- Dump, backup, snapshot, restore, and cloud control-plane APIs.
- CDC, ETL, warehouses, and object stages.
- Existing exports, caches, tickets, and vendor copies.
- Regions, recipients, retention schedules, and unknowns.

### 35.2. Phase 1 — Policy

- Approved export data products and query templates.
- Purpose, tenant, subject, and recipient authorization rules.
- Field, row, and timeframe minimization.
- Destination allowlists, formats, and output classifications.
- Approval, JIT, and scoped exception workflows.
- Legal/contract/risk sign-offs where applicable.
- Retention, deletion, hold, and restore governance.

### 35.3. Phase 2 — Enforcement

- Revoke excess raw `SELECT` and DB-owner grants.
- Deploy tested RLS, views, and column roles.
- Route exports through mediated APIs and workers.
- Enforce cloud object, backup, IAM, KMS, and network guardrails.
- Enforce schema validation and privacy release gates.
- Implement safe formatting, atomic publishing, and download reauth.
- Enable safe audits, DLP, and anomaly monitoring.

### 35.4. Phase 3 — Synthetic Pilot

- Verify happy-path approved KPI exports.
- Verify denials on raw contacts, cross-tenant queries, and barred destinations.
- Test `COPY`, `\copy`, `pg_dump`, and restore paths.
- Test schema drift, SQL injection, RLS/context/ownership edge cases.
- Test formats, metadata scrubbing, and CSV formula safety.
- Test encryption, KMS policies, expiries, cancellations, and partial crashes.
- Test correction, deletion, and restore reconciliation.
- Record verified coverage alongside unsupported gaps.

### 35.5. Phase 4 — Controlled Rollout

- Onboard narrow initial actor and recipient cohorts.
- Audit live effective grants and IaC drift.
- Monitor export volumes, denials, and destination changes.
- Verify automated TTL purges and legacy copy remediation.
- Train teams to consume approved data products rather than full dumps.
- Gate schema changes, new tools, and new vendors under change control.
- Ensure rollbacks leave zero orphaned or unapproved object copies.

### 35.6. Phase 5 — Continuous Governance

- Periodic DB and cloud privilege audits.
- Periodic reviews of BI, notebooks, AI connectors, and export edges.
- Re-assessments on data products, schemas, and recipients.
- Retention, correction, and deletion audits.
- DR restore rehearsals and legacy copy sweeps.
- Synthetic regression runs across upgrades and policy edits.
- Vendor offboarding and subprocessor reviews.
- Tabletop/exfiltration incident exercises.

### 35.7. Definition of Done

Consider an export pathway complete solely when:

1. Purpose, actor, scope, source, recipient, and destination are explicitly governed.
2. Field, row, and time minimization projections pass verification.
3. DB roles, views, and RLS carry effective-privilege evidence.
4. Parallel paths (`COPY`/`pg_dump`/backups/CDC/BI/AI) are governed or logged explicitly as gaps.
5. Schema, integrity, privacy release, and business accuracy gates pass.
6. Destinations are private, encrypted, key-scoped, and TTL-enforced.
7. Downloads, revocations, and cleanups enforce reauthorization and safe audits.
8. Corrections, deletions, retention, and restores have clear owners.
9. Synthetic positive/negative tests pass on exact live code/config versions.
10. Reports avoid claiming unknown recipients or legacy copies are verified safe.

## 36. Common Database Export Control Mistakes

| Mistake | Why It Is Dangerous | Remedy |
| --- | --- | --- |
| "Our DB has passwords, so data cannot be exported." | Authorized accounts still extract bulk data | IAM, scoping, mediated exports |
| "Having `SELECT` naturally includes CSV downloads." | Reads != creating/sharing copies | Separate export authorization |
| "No Export button means zero exports." | SQL clients, BI, and backups persist | Full surface inventory |
| "Blocking `COPY TO file` stops all CSVs." | `\copy`, `STDOUT`, and JDBC still stream | Least privilege + mediation |
| "Blocking `pg_dump` finishes the job." | Snapshots, queries, and CDC remain | Data- and control-plane guards |
| "RLS applies to every role equally." | Owners, superusers, and `BYPASSRLS` bypass | Role and version testing |
| "Session GUC tenants are always trustworthy." | Direct SQL callers run `SET` freely | Trusted identity boundaries |
| "Default views use caller invoker privileges." | Views default to owner/definer rules | Security semantics tests |
| "Column `SELECT` shrinks table-wide `SELECT`." | Broad inherited table grants prevail | Effective-grant audits |
| "RLS stops cross-tenant leaks, so dump the whole tenant." | Ignores purpose, volume, and field limits | Data-product policies |
| "`LIMIT 1000` blocks bulk harvesting." | Callers loop pages | Role/projection/recipient controls |
| "`SELECT *` then mask phones client-side." | Raw values cross to clients | Source-side projections |
| "New columns won't affect exports." | Schema drift via `SELECT *`/serializers | Strict field allowlists |
| "Masking emails makes data anonymous." | Linkability and dictionary lookups | Output privacy reviews |
| "Aggregated KPIs are automatically `PUBLIC`." | Small cells and differencing | Privacy release gates |
| "CSVs are harmless plain text." | Spreadsheet formula injection | Safe serialization |
| "Parquet holds zero sensitive metadata." | Column stats and paths leak bounds | Full artifact reviews |
| "Encrypted files can go anywhere." | Ignores recipients, keys, and purpose | Destination IAM/KMS/approvals |
| "SHA-256 checksums prove origin." | Attackers recompute hashes easily | Trusted manifests/signatures |
| "`202 Accepted` means the export file exists." | Async execution lag/failures | Explicit state machines |
| "Any created file is safe to publish." | Half-written or broken payloads | Validation + atomic publishing |
| "Signed URLs control recipients fully." | Bearer links forward freely | Short TTLs + download reauth |
| "Link expiration erases the exported data." | Bucket objects and downloads persist | Lifecycles and copy registries |
| "Revoking roles deletes downloaded CSVs." | Endpoint copies remain intact | Recipient remediation workflows |
| "Backups are not exports." | Snapshots restore plaintext externally | Cloud control-plane IAM |
| "KMS admins lack DB `SELECT`, so they can't read data." | Restores + decrypt bypass SQL grants | SoD privilege graphs |
| "CDC only streams harmless status updates." | Before-images/bootstraps carry full rows | Payload/schema inspections |
| "Charts are safe, so underlying exports are safe." | Unmasked hidden columns leak via raw unloads | Uniform release policies |
| "Notebooks hold data only in RAM." | Local caches, `.ipynb`, and Git commits | Endpoint data governance |
| "Zero secret-scanner hits guarantees clean files." | False negatives and unknown encodings | Defense in depth |
| "Attach raw CSVs to alerts for fast triage." | Re-discloses data into tickets/chat | Scoped evidence references |
| "DB logs only record harmless technical SQL." | Embed literal binds and credentials | Safe audits and parameter scrubbing |
| "Turning off all logs boosts security." | Eliminates accountability completely | Metadata-only auditing |
| "Source DB region dictates export residency." | Target files and SaaS sit elsewhere | End-to-end copy graphs |
| "Test with live contacts for realism." | Creates unnecessary PII copies | Synthetic test fixtures |
| "Approved jobs need no runtime rechecks." | Permissions/approvals expire in queues | Execution-time revalidation |
| "Once downloaded, the DB loses all duty." | Copy contracts/incidents continue | Recipient lifecycle governance |
| "Source erasure fixes old exports too." | Stored files and backups keep stale PII | Downstream reconciliation |
| "Zero alerts equals zero exfiltration." | Unmonitored channels stay silent | Coverage inventories + negative tests |
| "One sandbox pass covers all engines/clients." | Dialect, role, and path nuances vary | Scope-bound evidence claims |
| "Send full prod dumps to support tiny bugs." | Massive overcollection | Synthetic/minimized reproducers |
| "Legal holds justify hoarding exports forever." | Holds require strict scope and authority | Governed hold lifecycles |
| "Only DBAs own export security." | Apps, BI, cloud, and vendors export too | Cross-functional ownership |
| "Download rights allow arbitrary reuse." | Purpose restrictions remain binding | Data-product/recipient contracts |

## 37. Database Export Control Implementation Checklist

- [ ] Inventoried source DBs, tables, views, data categories, and classification labels.
- [ ] Assigned accountable owners and approved purposes to every export data product.
- [ ] Separated read/query privileges from export, share, retention, and restore rights.
- [ ] Mapped all egress surfaces: SQL/JDBC, `COPY`/`\copy`, `pg_dump`, snapshots, CDC, BI, warehouses, APIs, and AI.
- [ ] Removed direct raw production SQL access from analysts/support wherever unnecessary.
- [ ] Separated PostgreSQL roles across apps, reporting, backups, restores, KMS, and audits.
- [ ] Audited effective privileges including owners, superusers, `BYPASSRLS`, and role inheritance.
- [ ] Verified RLS, views, and `SECURITY DEFINER` behavior under real runtime roles.
- [ ] Grounded tenant context in trusted backends rather than user-settable session GUCs.
- [ ] Verified column privileges/projections actually narrow access free of inherited table `SELECT`s.
- [ ] Enforced approved query template registries instead of raw client SQL.
- [ ] Applied parameter binding alongside identifier allowlists for filters, grouping, and sorting.
- [ ] Bound field, row, timeframe, and tenant scopes while rejecting unknown columns.
- [ ] Eliminated `SELECT *` followed by client/UI-side masking.
- [ ] Enforced source-side classification and permission checks prior to querying.
- [ ] Enforced approval validation at both request submission and worker execution time.
- [ ] Prevented export workers from connecting as DB owners or superusers.
- [ ] Blocked SQL clients, `psql \copy`, and `COPY STDOUT` from bypassing raw-access locks.
- [ ] Governed `pg_dump`/logical dumps with bounded scopes, roles, destinations, and TTLs.
- [ ] Protected cloud snapshot, share, copy, and restore APIs at the control plane.
- [ ] Enforced SoD across backup writers, restore operators, and KMS admins.
- [ ] Audited CDC snapshots/bootstraps, before-images, DLQs, replays, and tombstones.
- [ ] Locked BI "underlying data" unloads and notebook caches to release policies.
- [ ] Restricted warehouse external stages/`UNLOAD` targets via account/region allowlists.
- [ ] Defined versioned output data contracts, formats, and post-transform classifications.
- [ ] Reviewed statistical exports for small cells, differencing, and joinability.
- [ ] Tested CSV/spreadsheet formula serialization against target spreadsheet apps.
- [ ] Inspected Parquet/XLSX/PDF/ZIP metadata and hidden structures for leaks.
- [ ] Verified snapshot consistency, counts, quality rules, deduplication, nulls, and timezones.
- [ ] Enforced private staging, atomic publishing, and quarantine of failed partial files.
- [ ] Recorded manifests, counts, checksums, and provenance safely.
- [ ] Distinguished checksums from cryptographic authenticity where origin proof applies.
- [ ] Verified TLS/endpoint identity alongside at-rest encryption.
- [ ] Assigned KMS grant governance, SoD, and DR key recovery ownership.
- [ ] Enforced private object stores inside approved regions, accounts, and buckets.
- [ ] Excluded emails, phones, and tokens from object keys, filenames, and URLs.
- [ ] Issued short-lived unlogged signed URLs backed by download-time reauthorization.
- [ ] Tracked link expiration separately from storage object and recipient file erasure.
- [ ] Bound exported artifacts to owners, retention schedules, legal holds, and cleanup jobs.
- [ ] Mapped copy graphs spanning recipients, vendors, notebooks, backups, and BI caches.
- [ ] Implemented workflows addressing stale published exports after source updates/deletions.
- [ ] Enforced post-restore deletion/ACL reconciliation on older backup restores.
- [ ] Reviewed SaaS, vendor, subprocessor, and onward transfers per contract/region/purpose.
- [ ] Restricted AI tools strictly to approved data products and scoped contexts.
- [ ] Scrubbed raw rows, binds, secrets, and signed links from logs, audits, traces, and metrics.
- [ ] Layered DLP scanners safely with alerts referencing restricted vaults rather than raw matches.
- [ ] Configured alerts for anomalous volumes, destinations, privilege shifts, and snapshots.
- [ ] Tracked clear lifecycle states: `APPROVED`/`QUEUED`/`VERIFIED`/`EXPIRED`/`CLEANED`/`UNVERIFIED`.
- [ ] Verified positive and negative behavior with synthetic fixtures rather than live PII.
- [ ] Tested cross-tenant isolation, RLS/roles, `COPY`, `pg_dump`, BI, CDC, snapshots, and AI paths.
- [ ] Tested schema drift, SQL injection, pagination scraping, and preview/export consistency.
- [ ] Tested encryption, KMS ACLs, bucket regions, versions/TTLs, cancellations, and partial crashes.
- [ ] Tested retention, deletion propagation, external copy gaps, and DR restores.
- [ ] Documented incident runbooks for unauthorized exports, grant/key revocation, and copy cleanup.
- [ ] Triggered re-reviews on new sensitive columns, roles, vendors, destinations, APIs, or purposes.
- [ ] Refrained from claiming universal exfiltration prevention or all-copy deletion without proof.

## 38. Summary: Export Only the Right Data, to the Right Recipient, for the Right Purpose and Lifecycle

Evaluate **Database export control** through six core questions:

1. **Why:** Which legitimate business purpose strictly requires an off-DB copy—could an API view or tighter aggregate suffice?
2. **What:** Which exact columns, rows, tenants, time windows, derived metrics, and metadata are **strictly minimal**?
3. **Who:** Which actors, DB roles, workers, backup/restore operators, cloud admins, recipients, vendors, and AI tools hold **effective privileges**?
4. **How:** How do query templates, row/column/tenant gates, source projections, IAM/KMS, encryption, atomic publishing, download reauth, and monitoring enforce boundaries?
5. **Where and how long:** Where do files, snapshots, CDC copies, BI extracts, notebooks, vendors, logs, and backups reside, for how long, and who owns erasure/corrections?
6. **Proof:** Which positive/negative tests, live DB/cloud grants, manifests/receipts, lifecycle evidence, and residual gaps are verified?

**Remember:** **Database export control is never achieved merely by disabling a Download button or blocking one `COPY` statement.** Whenever users, service workers, or cloud operators can still **read, stream, dump, restore, or share** records along parallel routes, gaps persist. Trustworthy systems start from **purpose, data classification, and source-side field/row minimization**, enforce **role/tenant/query/release policies, approved destinations/recipients, encryption, and KMS controls**, publish verified files safely, govern **retention, deletion, and downstream copies**, and validate continuously with **synthetic tests, audits, and incident drills**. Mark **`COMPLETED`** strictly within verified scope—never equating `SELECT` grants, `RLS enabled`, `TLS`, or `encrypted backups` with complete protection against unauthorized exports.
