# Data copy growth

## 1. Opening Scenario: One Record Appearing Everywhere

An educational platform runs on Spring Boot, PostgreSQL, Kafka, Redis, object storage, and an analytics stack. While releasing a progress-reporting feature, the backend team copies the `learner_profile` table into a data warehouse for aggregation. Another team enables HTTP request logging to debug errors; CI archives database snapshots for integration tests; search maintains its own index; backups retain multiple generations; an AI tool generates vector embeddings from support notes.

Three months later, the primary database grew by just 8%, yet total storage across secondary systems ballooned. Nobody registered the new copies in the data inventory. When a learner requests deletion of unneeded data, operations deletes only the PostgreSQL row—leaving copies lingering in the warehouse, caches, logs, backups, vector indexes, and test suites.

Observable symptoms include:

- Object storage accumulating old `learners-*.csv` exports and stale snapshots.
- A Kafka topic and DLQ retaining older event versions carrying emails and scores beyond expectation.
- Redis caches holding duplicate entries after key-scheme changes.
- Data warehouse creating new materialized views for every new report.
- Application logs spiking with raw request/response payloads left in DEBUG mode.
- CI uploading failed-test artifacts containing SQL dumps built from synthetic or production-derived data.
- AI indexing storing chunks, embeddings, metadata, and batch artifacts outside source documents.

**Data copy growth** is the expansion of the **count, byte volume, scope, lifespan, or dispersion of data copies** over time. In data protection, the issue extends far beyond storage bills: every additional copy introduces distinct **usage purposes, access privileges, retention rules, regions, re-identification risks, deletion mechanics, and restore dependencies**.

This lesson sits in the **Monitoring** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module guides learners from policy design, inventorying, sensitivity labeling, purpose definition, and sharing boundaries through masking, collection limits, retention, deletion, and safeguarding logs, copies, and test data across the lifecycle. Monitoring therefore focuses on detecting **ungoverned data copies** and collecting evidence for remediation—without spawning a giant monitoring PII store of its own.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **logical**, **physical**, **derived**, **temporary**, **replicated**, and **historical** copies.
2. Design measurements for `copy count`, `logical bytes`, `physical bytes`, `copy surface`, `sensitive-data footprint`, and copy age/retention without miscounting.
3. Map lineage from sources across DB replicas, materialized views, Kafka, caches, backups, logs, exports, CI/tests, and AI/vector stores.
4. Emit safe metrics, counters, and labels using Prometheus/OpenTelemetry, SQL inventories, and catalogs.
5. Detect baseline drift, growth spikes, orphan copies, missing TTLs, unapproved recipients, and overdue retention.
6. Compute growth rates, duplication/amplification ratios, and uncertainty bounds where telemetry coverage is incomplete.
7. Design risk-aligned alerts calibrated to classification, purpose, and expected growth without causing alert fatigue.
8. Lead root-cause triage, containment, retention/disposition, deletion reconciliation, and postcondition verification.
9. Apply SQL, Java/Spring Boot, YAML, PromQL, Mermaid, and synthetic test suites to a learning platform.

## 2. Copy Concepts: Know Exactly What You Are Counting

### 2.1. Physical Copy

A physical copy is data persisted on a separate storage artifact: backup objects, disk replicas, blob versions, local exports, filesystem snapshots, or vendor storage. Storage layers often manage replication invisibly beneath the surface; not every disk-block replica registers as a file in a data catalog.

### 2.2. Logical Copy

A logical copy is a distinct dataset or representation tailored for access or processing: reporting tables, read models, search indexes, transformed CSVs, or analytical streams. It may share underlying physical storage or span multiple physical replicas.

### 2.3. Derived Copy

A derived representation computed from source records: aggregate reports, materialized views, feature vectors, embeddings, risk scores, or redacted excerpts. **Derived does not mean anonymous**: stable identifiers, tiny cohorts, and semantic vectors frequently permit linkage or personal attribute inference.

### 2.4. Temporary Copy

Files under `/tmp`, intermediate warehouse tables, Kafka retry queues, CI artifacts, staging exports, and browser caches. "Temporary" describes workflow intent—never a guarantee that TTLs or cleanup jobs actually ran.

### 2.5. Replicated Copy

DB read replicas, Redis replicas, Kafka partition replicas, cross-region cloud object mirrors, or replicated search shards. Replication supports availability yet creates real copies requiring retention, access, and restore/deletion alignment.

### 2.6. Historical Copy

Snapshots, object versions, transaction WAL/logs, audit histories, PITR backups, archived partitions, and older prompt/training snapshots. All can outlive changes or erasures at live primary stores.

### 2.7. A Copy Has Multiple Measurement Dimensions

| Attribute | Example | Risk When Missing |
| --- | --- | --- |
| `assetRef` | `REPORT-STORE-017` | Cannot identify copy cleanly |
| `sourceRef` | `learner_profile` | Breaks source traceability |
| `copyType` | `WAREHOUSE_MATERIALIZED` | Mixes views with backups |
| `purposeRef` | `COURSE_REPORTING` | Cannot evaluate necessity |
| `classification` | `CONFIDENTIAL` | Cannot prioritize risk |
| `tenantScope` | `TENANT-A` | Cross-tenant exposure |
| `ownerRef` | `data-reporting-team` | Lacks accountable owner |
| `createdAt` | UTC timestamp | Cannot measure age |
| `expiresAt` | UTC timestamp | Unknown retention deadline |
| `bytesEstimate` | 400 MiB | Blind to footprint |
| `recipientRef` | `analytics-vendor` | Blind to sharing scope |
| `lineageVersion` | `dataflow-v4` | Misses schema shifts |
| `verificationState` | `PARTIAL` | Encourages false-pass closure |

### 2.8. Precision When Saying "One Copy"

A single materialized view counts as **one logical dataset** yet may span 3 physical replicas and 5 snapshots. Summing them blindly into `copies=9` prevents meaningful comparisons. Establish clear taxonomy and track logical copies, physical instances, versions, and recipients independently.

## 3. Distinguishing Data Growth, Copy Growth, and Duplication

### 3.1. Normal Data Growth

New cohorts, submissions, and certificates grow source records naturally. Source business growth is not duplication—separate organic volume from extra replication, retention, and proliferating data products.

### 3.2. Copy Growth

A dataset spawns a search index, read replica, report export, CDN cache, and vendor sync. Individual copies may hold fewer fields yet multiply the **surfaces demanding protection**.

### 3.3. Byte Growth

Extended backup retention, altered compression ratios, growing WAL logs, or lingering object versions inflate physical bytes while logical dataset counts stay flat.

### 3.4. Sensitive Footprint Growth

A record holding email and grade in the primary DB spreads to request logs, analytics, and support tickets once verbose tracing flips on. Storage rises modestly in GB while recipient counts and access exposure surge—posing far higher risk than 100 GiB of new PUBLIC course videos.

### 3.5. Duplication and Amplification

For a clearly scoped source and its corresponding copies, measure:

\[
\text{amplification ratio} =
\frac{\text{total in-scope logical stored bytes including copies}}
{\text{corresponding source logical bytes}}
\]

Treat this as an operational metric, **not a universal law**. Never mix logical dataset bytes with provider-billed compressed or physical replica bytes in one sum, and never divide vector index bytes by raw text bytes expecting a record-count ratio.

### 3.6. Illustrative Calculation

Suppose a source holds 100 GiB logically, alongside a 60 GiB analytics export, 25 GiB search index, 80 GiB CDC-derived store, and 15 GiB temporary reports across identical scope without overlap:

```text
Source logical bytes              100 GiB
Analytics                         60 GiB
Search index                      25 GiB
CDC-derived                       80 GiB
Temporary reports                 15 GiB
Total modeled logical bytes      280 GiB
Amplification ratio               2.8x
```

These synthetic figures show a 2.8x footprint ratio—not 2.8 identical copies, since formats and schemas vary, and physical backups/replicas remain excluded unless tracked in matching units.

### 3.7. Handling Zero or Unknown Denominators

Refuse ratios when source sizes are missing, units clash, or mappings stay ambiguous. Report `NOT_COMPUTABLE` / `UNKNOWN_COVERAGE` rather than dividing by zero, guessing copy counts from bytes, or reporting 0%.

### 3.8. Risk Outweighs Raw Gigabytes

Prioritize across `classification × reachability × purpose mismatch × retention overdue × recipient count × deletion difficulty` per organizational risk models rather than arbitrary arithmetic formulas. One 10 KiB PII export sitting in a public bucket demands far faster response than a protected 10 TiB DR backup inside policy.

## 4. Sources That Spawn Copies in Modern Systems

### 4.1. Illustrative Dataflow

```mermaid
flowchart TD
    APP["Learning service"]
    DB[("Primary PostgreSQL")]
    REPL[("Read replicas / PITR backups")]
    KAFKA[("Kafka topics, mirrors, DLQ")]
    CACHE[("Redis / CDN caches")]
    LOGS[("Logs / APM / traces")]
    WH[("Analytics warehouse")]
    EXP[("CSV/PDF exports")]
    CI[("CI/test artifacts")]
    AI[("AI prompts / embeddings / feature stores")]
    VENDOR["Third-party recipients"]
    APP --> DB
    APP --> KAFKA
    APP --> CACHE
    APP --> LOGS
    DB --> REPL
    DB --> WH
    WH --> EXP
    DB -. "Only by approved path" .-> CI
    APP --> AI
    KAFKA --> WH
    EXP --> VENDOR
    AI --> VENDOR
```

This diagram illustrates an educational topology, not a mandatory baseline on every system. In practice, logs, SDKs, and sidecars often generate extra copies without explicit app code changes.

### 4.2. Data Warehouses

Ingestion tables, staging areas, materialized views, semantic layers, temp query caches, report exports, and old partitions all multiply copies. Because logical views need not always store full physical duplicates, track actual engine semantics and storage usage.

### 4.3. Message Brokers

Topic retention, mirrored clusters, replication factors, changelog topics, DLQs, retry topics, and consumer state stores persist streams. Message keys or headers carrying emails remain sensitive outside JSON payloads. Remember **replication factor** drives durability—never multiply raw topic bytes mechanically by factor across compressed or tiered cloud storage.

### 4.4. Logs and Telemetry

Request/response bodies, exception stack traces, SQL bind logs, APM attributes, browser session replays, crash dumps, and SIEM indexes multiply rapidly. Switching one log level from `INFO` to `DEBUG` explodes telemetry footprint without extra business transactions.

### 4.5. Database Backups

Full/incremental snapshots, WAL archives, replicas, PITR logs, object versions, and restored dev DBs serve recovery lawfully. Monitoring verifies valid generation counts, TTLs, and access limits rather than wiping recovery chains blindly.

### 4.6. Caches and Search

Per-user/tenant Redis keys, legacy key prefixes, CDN edges, search indexes, near-caches, and browser caches accumulate stale data whenever key formats shift or invalidation misfires. Measure keyspace TTLs and provenance safely.

### 4.7. AI and Testing

Prompt logs, retrieved chunks, embeddings, vector indexes, training/eval snapshots, feature stores, notebooks, and CI test dumps create linkable copies growing with every pipeline or model retrain.

### 4.8. Third Parties and Offline Exports

Webhooks, vendor SaaS platforms, consultants, support portals, downloaded CSVs, email attachments, and shared drives hide vendor-side physical bytes—requiring contract tracking, supplier assurance, and explicit `UNKNOWN` visibility states rather than pretending zero copies exist.

## 5. Designing Data Copy Inventories and Lineage

### 5.1. Track Every Managed Copy

Minimum catalog fields: `copyRef`, `sourceRef`, `transformationRef`, data class, purpose, owner, storage location, tenant/subject scope, recipient, `firstSeen`/`lastSeen`, expected retention/expiry, size/counts, access controls, and observation method.

### 5.2. Illustrative Inventory Metadata

```yaml
data_copy_inventory_item:
  copy_ref: COPY-SYNTH-ANALYTICS-017
  source_ref: learning.learner_profile
  source_version_ref: schema-v4
  copy_type: ANALYTICS_MATERIALIZATION
  copy_scope_ref: COURSE_COMPLETION_COHORT
  purpose_ref: APPROVED_COURSE_REPORTING
  owner_ref: analytics-data-steward
  classification: CONFIDENTIAL
  tenant_scope_ref: SYNTH-TENANT-A
  storage_location_ref: APPROVED-WAREHOUSE-REGION
  recipient_ref: INTERNAL-REPORTING
  created_at: "2026-11-30T03:00:00Z"
  retention_policy_ref: REPORTING-DERIVED-v2
  observed_logical_bytes: 104857600
  observed_at: "2026-11-30T03:05:00Z"
  observation_status: PARTIAL
```

All refs/values above are synthetic. Exclude raw emails, phones, identifying filenames, or tokens—and protect the catalog itself since even `tenant_scope_ref` remains linkable.

### 5.3. Inventory Sources of Truth

Correlate data catalogs, cloud storage inventories, schema registries, deploy manifests, vendor registers, DB system views, broker metadata, CI artifact catalogs, and controlled scans—never rely solely on manual spreadsheets or a single scanner.

### 5.4. Field-Level Lineage

`learner_profile.email` may map into `notification.recipient`, `gateway.requestLog`, and `analytics.userKey`. Renaming or hashing does not erase sensitivity; semantic field lineage traces sensitivity across transforms, pseudonyms, and embeddings.

### 5.5. Point-in-Time Snapshots

Log `first_seen_at`, `last_seen_at`, `expected_expiry_at`, `last_verified_at`, and policy version. If a copy disappears during a scanner outage, check scanner/lag health before assuming deletion.

### 5.6. Orphan Copies

Copies missing declared sources, purposes, owners, or retention need governance triage. "Orphan" is a **governance state**, not a blanket license to run `rm`—it might hold legally preserved evidence or vital DR chains.

### 5.7. Historical Lineage

Old records retain legacy schemas inside historical backups, topics, and exports. Catalogs must store versioned historical dataflow graphs alongside current architecture.

### 5.8. Coverage Statuses

Separate `OBSERVED`, `INFERRED`, `ATTESTED`, `UNOBSERVED`, and `STALE`. A month-old vendor PDF confirming backup policy never equals observing live bytes today—report scanned vs. unresolved gaps cleanly.

## 6. Measurement Model: Counters, Gauges, and Inventory Snapshots

### 6.1. Gauges for Point-in-Time State

Metrics like `data_copy_active_objects`, `data_copy_observed_bytes`, `data_copy_overdue_objects`, and `data_copy_unowned_objects` rise and fall across creations, deletions, and compaction. Never treat a falling gauge as verified deletion when a scanner lost read permissions.

### 6.2. Counters for Cumulative Events

`data_copy_created_total`, `data_copy_disposition_requested_total`, `data_copy_disposition_verified_total`, `data_copy_scan_errors_total`, and `data_copy_unapproved_transfer_findings_total` track cumulative events across restarts—never read creation counters as active copy totals.

### 6.3. Histograms for Age and Size

`data_copy_age_seconds`, `data_copy_cleanup_duration_seconds`, and `copy_object_size_bytes` reveal tail behavior hidden by averages, provided labels stay bucketed and free of PII/paths.

### 6.4. Separate Three Core Quantities

| Dimension | Metric | Misinterpretation to Prevent |
| --- | --- | --- |
| Logical asset count | Managed datasets / representations | Not equal to physical replica count |
| Physical storage footprint | Provider-reported bytes in exact scope | Compression, tiering, and replication skew logical bytes |
| Sensitive exposure footprint | Places, roles, and recipients holding sensitive copies | Rarely scales linearly with GB |

Measure all three cleanly instead of chasing GB cuts that accidentally purge valid DR backups.

### 6.5. Business-Volume Normalization

A 10x wave of new learners naturally grows events 10x. Track `copies per 1,000 source events` or `secondary bytes per eligible source byte` across consistent scopes while guarding against tiny denominators.

### 6.6. Growth Rates

\[
\text{absolute growth} = B_{t_2}-B_{t_1},\qquad
\text{relative growth} = \frac{B_{t_2}-B_{t_1}}{B_{t_1}}
\]

Where `B_{t_1}=0`, report newly appeared copies separately rather than dividing by zero. Missing intermediate scans invalidate naive differences—mark coverage gaps openly.

### 6.7. Unique Keys vs. Object Versions

An object key retaining 10 versions yields `currentKeys=1` and `objectVersions=10`. Track both separately to expose versioning bloat, and keep Kafka's 3 partition replicas distinct from 3 independent external recipients.

### 6.8. Measurement Error and Accounting Discrepancies

Cloud sizes lag, compress, or include metadata; PostgreSQL sizes fold in indexes and TOAST; Kafka sizes shift across tiered segments. Document `sourceOfMetric`, unit/aggregation scope, timestamp, and coverage alongside every figure.

## 7. Risk- and Lifecycle-Aligned Dashboards

### 7.1. Core Questions Dashboards Answer

1. Which sensitive data copies are expanding?
2. Is growth driven by learners or unapproved exports/logs/replication?
3. Do new copies carry verified owners, purposes, classifications, and retention?
4. Are copies overdue or unverified for deletion?
5. Which copies expose external recipients or public reachability?
6. Are replays or restores resurrecting deleted subjects?
7. How much of the real copy surface do sensors actually see?

### 7.2. Core Panels

| Panel | Contents |
| --- | --- |
| **Footprint trend** | Logical/physical bytes by source and classification |
| **Copy creation rate** | New copies by type and pipeline |
| **Sensitive copies by sink** | Vendors, DBs, logs, backups, CI, caches, AI |
| **Owner / purpose gaps** | Orphan and unclassified copy counts |
| **Retention posture** | Due, overdue, held, delete requested, verified |
| **Recipient expansion** | New external processors, regions, and grants |
| **Restore / replay alerts** | Resurrected subject counts (metadata-only) |
| **Coverage / quality** | Scan health, stale inventories, unknown sinks |

### 7.3. Access-Controlled Dashboards

Even asset names and tenant refs expose architecture or PII. Serve aggregated counts by role, keeping raw learner IDs, emails, paths, and signed URLs out of labels and tooltips, gating protected catalog drill-downs behind audits.

### 7.4. Slice by Data Classification

Segment across `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, and `UNKNOWN`. Unlabeled new copies default away from `PUBLIC`; unreadable binaries stay `UNKNOWN` prioritized for review.

### 7.5. Retention Posture States

Track `ACTIVE_REQUIRED`, `ACTIVE_UNUSED`, `EXPIRY_DUE`, `OVERDUE`, `HOLD_RETAINED`, `DISPOSITION_REQUESTED`, `VERIFIED_IN_SCOPE`, and `UNKNOWN_BACKUP` distinctly—never count `DISPOSITION_REQUESTED` inside "already erased."

### 7.6. Honest Coverage Denominators

Synthetic coverage view:

```text
Known data-copy surfaces: 22
Instrumented with validated inventory: 17
Documented through vendor attestation only: 3
Unobserved/legacy surfaces: 2
Scope coverage: PARTIAL
```

Zero anomalies across 17 scanned surfaces never clears the remaining 5; display denominators, scan timestamps, and freshness targets prominently.

### 7.7. Purpose-Driven Baselines

Daily snapshots, semester-start caches, and exam-window events fluctuate predictably. Pair seasonal envelopes with retention caps rather than hardcoding universal "+10% alerts."

### 7.8. Role-Tailored Views

Executives see risk totals, overdue backlogs, unknowns, and trends; operators drill into `assetRef`, `jobRef`, bytes, lineage, and protected evidence; privacy DSAR responses scope strictly to verified subject records without leaking internals.

## 8. Instrumenting Growth Safely Without Creating Extra Sensitive Data

### 8.1. Observability Must Minimize Itself

DLP catching leaked emails in warehouse exports must never copy the **raw email** into Prometheus labels or Slack alerts; duplicate scanners must not store full file clones to hash duplicates. Favor metadata-only inventories, safe refs, controlled scans, and isolated evidence vaults.

### 8.2. Illustrative Metric Names

```text
data_copy_managed_assets{copy_type,classification,environment}
data_copy_observed_bytes{copy_type,classification,environment}
data_copy_created_total{pipeline,copy_type}
data_copy_retention_overdue{copy_type,classification}
data_copy_inventory_scan_failures_total{surface,error_class}
data_copy_policy_drift_findings_total{risk_tier,rule_code}
data_copy_deletion_verified_total{copy_type,verification_method}
data_copy_restored_deleted_records_total{copy_type}
```

Keep `email`, `phone`, `learner_ref`, `artifact_path`, and raw query strings out of metric tags; evaluate `tenant_id` or `request_id` cardinality and linkage risks carefully.

### 8.3. Low-Cardinality Labels

Enums like `copy_type=BACKUP|CACHE|EXPORT|EVENT|LOG|AI_DERIVED` and `classification=CONFIDENTIAL` bound time series cleanly. Millions of `copyRef` values belong in an access-controlled inventory DB, not Prometheus TSDB labels.

### 8.4. Sampling Limits

Sampling lowers compute yet risks missing rare sensitive copies. Drive governance inventories via deterministic metadata scans and lifecycle events; wherever sampling runs, surface bounds explicitly instead of reporting clean audits.

### 8.5. Payload-Safe Audit Events

```json
{
  "eventType": "DATA_COPY_CREATED",
  "copyRef": "COPY-SYNTH-017",
  "sourceRef": "LEARNING-EVENT-STORE",
  "copyType": "ANALYTICS_EXPORT",
  "classification": "CONFIDENTIAL",
  "ownerRef": "REPORTING-TEAM",
  "purposeRef": "COURSE_REPORTING",
  "retentionPolicyRef": "REPORTING-v2",
  "observationStatus": "PROVISIONAL",
  "rawDataLogged": false
}
```

Creating this record does not confirm proper ACLs or TTLs; log subsequent verification checks separately and audit actual log sinks rather than trusting `rawDataLogged=false` blindly.

### 8.6. Guarding Error Paths

Scanner failures must emit safe `copyRef`, `providerRef`, and `errorClass` rather than dumping full file paths holding emails or raw byte excerpts into stack traces.

### 8.7. Propagating Reclassifications

When a source field escalates to `RESTRICTED`, downstream analytics views, search indexes, and caches must re-evaluate classification, recipients, and retention along lineage rather than assuming prior masking eliminates linkage.

### 8.8. Pairing Real-Time Events with Periodic Scans

Lifecycle events catch newly spawned copies rapidly; periodic storage, DB, and CI reconciliations catch missed events, manual dumps, and legacy drift. Track `lastSeen`, version, and coverage across both.

## 9. Prometheus / PromQL: Spotting Growth Without Leaking Data

### 9.1. Custom Metric Disclaimer

The expressions below demonstrate PromQL logic over **hypothetical custom metrics**—`data_copy_*` are not built-in Prometheus or Spring Boot Actuator metrics and require explicit instrumentation.

### 9.2. Total Observed Logical Bytes

```promql
sum(data_copy_observed_bytes{measurement_kind="logical"})
```

Valid only if collectors prevent duplicate series across overlapping scanners; deduplicate or resolve per `copyRef` in the backend rather than blindly summing across multiple tools.

### 9.3. Daily Byte Growth

```promql
sum(
  delta(data_copy_observed_bytes{
    measurement_kind="logical",
    classification="CONFIDENTIAL"
  }[1d])
)
```

`delta()` tracks gauge change over sampled points—missing scrapes, churned series, or relabels skew totals. Never interpret negative `delta()` as confirmed data deletion.

### 9.4. Copy Creation Rate

```promql
sum by (copy_type) (
  rate(data_copy_created_total[15m])
)
```

`rate()` computes events/sec on counters—not live copy counts. Protect against retry inflation using idempotent event recording.

### 9.5. Overdue Copy Count

```promql
sum by (classification,copy_type) (
  data_copy_retention_overdue
)
```

Assumes collectors already reconciled `dueAt` and active holds—never treat lawfully held copies as overdue purge targets.

### 9.6. Inventory Scan Failures

```promql
sum by (surface) (
  increase(data_copy_inventory_scan_failures_total[1h])
)
```

Alerting on **visibility loss** protects integrity as much as copy spikes; never reset failing counts to zero.

### 9.7. Ratio Denominator Guards

```promql
sum(data_copy_observed_bytes{measurement_kind="logical",layer="all"})
/
clamp_min(
  sum(data_copy_observed_bytes{
    measurement_kind="logical",
    layer="source"
  }),
  1
)
```

`clamp_min` prevents divide-by-zero syntax errors yet yields meaningless ratios when `source` metrics go missing—dashboards must mask `NOT_COMPUTABLE` and avoid counting `source` twice.

### 9.8. Illustrative Alert Rule

```yaml
groups:
  - name: data-copy-monitoring
    rules:
      - alert: SensitiveCopyInventoryVisibilityLost
        expr: sum(increase(data_copy_inventory_scan_failures_total{risk_tier="HIGH"}[30m])) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High-risk data-copy inventory scan has errors"
          description: "Review scanner coverage and source status; do not assume zero copies."
```

Treat syntax/thresholds strictly as illustrative; validate scrape availability, resets, missing series, ownership, and alert routing before production use.

## 10. Baselines, Anomaly Detection, and Alert Budgets

### 10.1. Expected Growth Models

Distinguish abnormal proliferation from **scheduled routines**: daily snapshots, weekly full backups, 30-minute cache expiries, hourly warehouse refreshes, and approved seasonal audits (still bound by TTLs).

### 10.2. Baseline Dimensions

| Dimension | Grouping | Caution |
| --- | --- | --- |
| Data class | Public / Internal / Confidential / Restricted | Unknown never collapses into Public |
| Source / pipeline | Service or data product | Exclude person IDs from labels |
| Environment | prod / staging / test | Prod-derived nonprod remains sensitive |
| Time | hour / day / week | Account for academic/exam seasonality |
| Destination | DB / log / backup / vendor / cache | Track hidden copies as unknown |
| Copy stage | active / temporary / archive / expired / hold | Keep state definitions consistent |
| Access exposure | restricted / shared / public | Weight heavily by reachability |

### 10.3. Static Quotas vs. Dynamic Baselines

Cap predictable pipelines with static quotas (`<= N` exports/day); track variable traffic with percentage/quantile envelopes backed by context (unexpected growth + sensitive class + missing job ref). Govern ML anomaly models carefully across false positives/negatives and retraining.

### 10.4. Purpose-Driven Alerting

Legitimate exam surges justify higher event volumes within retention bounds; a single unapproved support-note export to an unknown vendor demands immediate escalation. Byte-only thresholds (`> 1 GiB`) miss tiny catastrophic leaks.

### 10.5. Risk Budgets

Set internal **policy thresholds**—not universal legal mandates—capping temp-export ages, unowned confidential copies, unapproved recipients, retention grace lags, and storage footprints per product.

### 10.6. Guarded Alert Suppression

Never blanket-mute alerts during migrations—an exposed public bucket still demands immediate paging. Enforce scoped, expiring, owner-approved suppressions keeping critical exposures active.

### 10.7. Correlating with Releases

Overlay deploys, log-level shifts, cache key changes, migrations, batch schedules, CI configs, and retention worker health to prioritize triage without treating correlation as proof of cause.

### 10.8. Handling Missing Baselines

While onboarding new assets lacking multi-cycle history, enforce deterministic policy guardrails (ban unapproved external shares, missing TTLs, public restricted assets) and tag `BASELINE_INSUFFICIENT` honestly.

## 11. PostgreSQL: Inventorying and Measuring Database Copies

### 11.1. Understanding PostgreSQL Footprints

Primary tables, indexes, TOAST, materialized views, partitions, read replicas, WAL archives, and restored clones cover distinct scopes—metadata queries on primary nodes never see off-host backups, snapshots, CI dumps, or vendor copies.

### 11.2. Listing Relation Sizes

```sql
-- Metadata-only example for an authorized PostgreSQL role.
-- Reads zero row-level PII and does not inspect off-host replicas/backups.
SELECT
    n.nspname AS schema_name,
    c.relname AS relation_name,
    c.relkind AS relation_kind,
    pg_total_relation_size(c.oid) AS total_bytes
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND n.nspname NOT LIKE 'pg_toast%'
  AND c.relkind IN ('r', 'm', 'p')
ORDER BY pg_total_relation_size(c.oid) DESC;
```

`pg_total_relation_size` covers indexes/TOAST per relation yet requires careful aggregation across partitioned parents vs. leaf partitions—and reveals zero about external replicas, WAL archives, cloud snapshots, or CSV exports.

### 11.3. Table vs. Index Footprint

```sql
SELECT
    schemaname,
    relname,
    pg_size_pretty(pg_relation_size(relid)) AS main_relation_size,
    pg_size_pretty(pg_indexes_size(relid))  AS index_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC;
```

Adding indexes inflates byte usage without spawning new logical datasets, yet still duplicates indexed PII columns requiring retention/ACL alignment.

### 11.4. Materialized Views

```sql
SELECT
    schemaname,
    matviewname,
    ispopulated
FROM pg_matviews
ORDER BY schemaname, matviewname;
```

Pair with `pg_total_relation_size` to track bytes. Because materialized views freeze stale records even after source erasure until refreshed, verify deletion propagation across refresh workflows.

### 11.5. Replication Slots and WAL Retention

Stalled logical replication slots or lagging CDC consumers retain WAL segments indefinitely, growing disk usage and risking availability outages. Inspect version-appropriate slot lag views/metrics—never drop production slots blindly to free space without evaluating CDC and recovery consequences.

### 11.6. DB Size Does Not Equal Privacy Inventory

A 300 GiB synthetic or PUBLIC log table holds lower sensitivity than a 50 KiB table storing tokens or identity refs. Pair relation metrics with catalog classification, purpose, access, and retention.

### 11.7. Fluctuations Between Scans

`VACUUM`, autovacuum, partition rotation, index rebuilds, and compression alter reported relation bytes without deleting logical records—never interpret smaller disk sizes as verified data subject erasure.

### 11.8. Never Dump All PII Just to "Count Copies"

Avoid shipping `SELECT * FROM learner_profile` into monitoring tools; rely on metadata, catalogs, aggregates, and controlled DLP checks inside restricted trust boundaries.

## 12. SQL Schema for Data-Copy Inventory and Observations

### 12.1. Separating Assets from Point-in-Time Observations

`copy_asset` models governance attributes (owner, purpose, source), while `copy_observation` logs time-stamped scans cleanly without overwriting discovery or outage history.

### 12.2. Illustrative SQL DDL

```sql
CREATE TABLE data_copy_asset (
    copy_ref             VARCHAR(160) PRIMARY KEY,
    source_ref           VARCHAR(160) NOT NULL,
    copy_type            VARCHAR(80) NOT NULL,
    classification      VARCHAR(40) NOT NULL,
    purpose_ref          VARCHAR(160),
    owner_ref            VARCHAR(160),
    destination_ref      VARCHAR(160) NOT NULL,
    retention_policy_ref VARCHAR(160),
    copy_state           VARCHAR(60) NOT NULL,
    first_seen_at        TIMESTAMPTZ NOT NULL,
    expected_expiry_at   TIMESTAMPTZ,
    record_version       BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE data_copy_observation (
    observation_ref        VARCHAR(160) PRIMARY KEY,
    copy_ref               VARCHAR(160) NOT NULL
                           REFERENCES data_copy_asset(copy_ref),
    observed_at            TIMESTAMPTZ NOT NULL,
    logical_bytes          BIGINT,
    physical_bytes         BIGINT,
    logical_object_count   BIGINT,
    physical_instance_count BIGINT,
    measurement_scope_ref  VARCHAR(160) NOT NULL,
    observation_method     VARCHAR(60) NOT NULL,
    observation_status     VARCHAR(60) NOT NULL,
    scan_run_ref           VARCHAR(160) NOT NULL
);

CREATE INDEX idx_copy_observed_at
    ON data_copy_observation(copy_ref, observed_at DESC);
```

This illustrative sketch omits production constraints for idempotent scan keys, enums, tenant isolation, versioned policies, and catalog RBAC/retention.

### 12.3. Keep Logical and Physical Measures Separate

Where only logical bytes are observed, keep `physical_bytes = NULL` rather than forging 0 or duplicating logical size. Tag `measurement_scope_ref` ("primary relation + indexes" vs. "compressed billed object") so sums never mix apples and oranges.

### 12.4. Finding Copies Lacking Owners or Retention

```sql
SELECT copy_ref, source_ref, copy_type,
       classification, destination_ref, first_seen_at
FROM data_copy_asset
WHERE owner_ref IS NULL
   OR purpose_ref IS NULL
   OR retention_policy_ref IS NULL
ORDER BY first_seen_at;
```

Treat results strictly as a **review queue**—never auto-delete unowned artifacts before checking legal holds and DR purposes.

### 12.5. Finding Due Copies

```sql
SELECT copy_ref, source_ref, destination_ref,
       copy_state, expected_expiry_at
FROM data_copy_asset
WHERE expected_expiry_at < NOW()
  AND copy_state IN ('ACTIVE', 'TEMPORARY', 'EXPIRE_REVIEW_DUE');
```

Route candidates through live hold, preservation, and policy-version checks before disposition.

### 12.6. Comparing Growth Within Matching Scope

Compare scans sharing `measurement_scope_ref`, excluding failed scans, and pair inner joins with full outer reconciliation to capture newly spawned and deleted copies:

```sql
-- Illustrative comparison between two verified scan IDs.
SELECT
    b.copy_ref,
    a.logical_bytes AS before_bytes,
    b.logical_bytes AS after_bytes,
    b.logical_bytes - a.logical_bytes AS delta_bytes
FROM data_copy_observation a
JOIN data_copy_observation b
  ON a.copy_ref = b.copy_ref
 AND a.measurement_scope_ref = b.measurement_scope_ref
WHERE a.scan_run_ref = :verified_scan_before
  AND b.scan_run_ref = :verified_scan_after
  AND a.observation_status = 'OBSERVED'
  AND b.observation_status = 'OBSERVED'
  AND a.logical_bytes IS NOT NULL
  AND b.logical_bytes IS NOT NULL;
```

### 12.7. Access Control and Integrity

Opaque refs still reveal topology or tenants; lock down edits with RBAC and auditing, never letting a single missed scan flip an asset to `verified_deleted`.

### 12.8. Inventory Lifecycle

Keep minimal audit metadata for deletion/retention proofs while expiring stale observation details rather than letting inventory tables swell indefinitely.

## 13. Java / Spring Boot: Emitting Safe Metrics

### 13.1. From Audit Events to Counters

Emit immutable lifecycle events and increment counters strictly *after* operations succeed—never count failed attempts as created copies.

### 13.2. Illustrative Event Record

```java
package com.example.learning.monitoring;

import java.time.Instant;

public record CopyLifecycleEvent(
        String eventRef,
        String copyRef,
        String copyType,
        String sourceRef,
        String classification,
        String purposeRef,
        String outcomeCode,
        Instant occurredAt
) {}
```

Bind classifications and fields from trusted server catalogs—never client inputs—protecting `copyRef` in restricted backends.

### 13.3. Micrometer Counter with Bounded Allowlists

```java
package com.example.learning.monitoring;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class CopyCreationMetrics {
    private final MeterRegistry registry;

    public CopyCreationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordApprovedCreation(
            String copyType,
            String classification) {
        Counter.builder("data.copy.created")
                .tag("copy_type", allowlistedCopyType(copyType))
                .tag("classification",
                        allowlistedClass(classification))
                .register(registry)
                .increment();
    }

    private static String allowlistedCopyType(String input) {
        return switch (input) {
            case "EXPORT", "BACKUP", "CACHE", "EVENT", "AI_DERIVED" -> input;
            default -> "OTHER";
        };
    }

    private static String allowlistedClass(String input) {
        return switch (input) {
            case "PUBLIC", "INTERNAL", "CONFIDENTIAL",
                    "RESTRICTED", "UNKNOWN" -> input;
            default -> "UNKNOWN";
        };
    }
}
```

Check actual exported Prometheus names (e.g., dot-to-underscore plus `_total`), wire idempotent emission/retries, and update asset inventories independently.

### 13.4. Avoid Per-User and Per-Copy Labels

Anti-pattern:

```java
Counter.builder("data.copy.created")
    .tag("learner_email", learnerEmail)
    .tag("copy_ref", copyRef)
    .register(registry)
    .increment();
```

High-cardinality tags leak PII and overload TSDBs. Keep `copyRef` inside protected inventories and aggregate strictly across low-cardinality labels.

### 13.5. Inventory Count Gauge

```java
package com.example.learning.monitoring;

import java.util.concurrent.atomic.AtomicLong;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class CopyInventoryGauge {
    private final AtomicLong observedCopies = new AtomicLong(0);

    public CopyInventoryGauge(MeterRegistry registry) {
        Gauge.builder("data.copy.observed", observedCopies,
                        AtomicLong::get)
                .description("Observed managed data copies in current scope")
                .register(registry);
    }

    public void setFromVerifiedInventory(long copies) {
        if (copies < 0) {
            throw new IllegalArgumentException("negative count");
        }
        observedCopies.set(copies);
    }
}
```

On failed scans, **never zero out** the gauge—preserve last observation paired with explicit `stale` / scan-failure health flags.

### 13.6. Track Exact Lifecycle Stages

Keep `COPY_REQUESTED`, `COPY_CREATED`, `COPY_UPLOADED`, `COPY_VERIFIED_IN_VAULT`, and `COPY_DELETED_VERIFIED` distinct rather than counting scheduled jobs as bytes created or `DELETE` ACKs as purged.

### 13.7. Guard Error Logs

Emit safe reason codes (`SCANNER_TIMEOUT`, `INVENTORY_SCOPE_DENIED`) and protected `jobRef`s rather than logging raw exception messages carrying file paths, emails, or signed URLs.

### 13.8. Separate Metrics from Catalog Ledgers

Use Micrometer/Prometheus for aggregate trends and relational inventories for exact `copyRef`, versions, holds, and evidence.

## 14. Collectors and Reconciliation Workflows

### 14.1. Dual Discovery Paths

Combine **event-driven** copy declarations (rapid detection) with **periodic metadata scans** (catching missed events, manual dumps, and legacy drift).

### 14.2. Pipeline Diagram

```mermaid
flowchart LR
    EV["Copy lifecycle events"]
    SC["Metadata-only controlled scans"]
    CAT[("Protected copy catalog")]
    EVAL["Policy/lineage/retention evaluator"]
    MET["Safe aggregated metrics"]
    CASE["Review/remediation cases"]
    AUD[("Evidence ledger")]
    EV --> CAT
    SC --> CAT
    CAT --> EVAL
    EVAL --> MET
    EVAL --> CASE --> AUD
```

Avoid shipping raw objects centrally just to read sizes; run any required content classification inside controlled boundaries emitting safe refs only.

### 14.3. Reconciling Discovered vs. Declared Artifacts

An unmanifested `export-2026-11-30.csv` becomes an `ORPHAN_CANDIDATE` routed for owner/purpose/retention lookup—not blind deletion—while any confirmed public PII exposure gets contained immediately.

### 14.4. Scan Consistency and Outages

If `listObjects` returns zero from expired credentials, record a scan failure rather than claiming "zero copies." Persist run statuses, coverage, pagination cursors, and retry metadata.

### 14.5. Idempotent Ingestion

Deduplicate scanner reruns and redelivered events using stable `copyRef`, storage versions, `scanRunRef`, and tenant/region compound keys.

### 14.6. Ledger Source-of-Truth Separation

Separate `DELETION_REQUESTED`, scanner-observed absence, hold checks, and `VERIFIED` outcomes—never grant scanners direct source-delete authority.

### 14.7. Graceful Degradation on Partial Outages

One failing vendor API marks only that vendor `UNKNOWN` / `STALE`, alerting owners while letting remaining pipelines report cleanly and keeping critical exposure alerts active.

### 14.8. Least-Privilege Collector Scopes

Read metadata without bulk-downloading PII; keep deletion permissions strictly inside dedicated remediation actors.

## 15. Object Storage, Snapshots, and File Exports

### 15.1. Versioning Multiplies Physical Artifacts per Key

Separate `current objects`, `noncurrent versions`, `delete markers`, incomplete multipart uploads, lifecycle tiers, cross-region replicas, and vendor copies rather than counting active keys alone.

### 15.2. Folder Prefixes Never Define Classification or TTL

`tmp/` or `reports/` can hold sensitive gradebooks; verify actual bucket policies, IAM, encryption, and lifecycle rules instead of trusting prefixes.

### 15.3. Upload Retries and Orphan Parts

Failed uploads create stray object versions or dangling multipart parts; tie jobs to `objectVersion`, clean up aborted uploads safely, and verify holds before cleanup.

### 15.4. Cold Storage Remains a Data Copy

Archiving 100 GiB to Glacier cuts billing yet leaves sensitivity, copies, and over-retention intact.

### 15.5. Pre-Signed URLs

Never log raw signed links into metrics or alerts; expiration halts new fetches via that link without clearing the bucket or local downloads.

### 15.6. Export Ownership

Require `exportRef`, requester, purpose, classification, allowed fields, recipient, creation/expiry timestamps, exact version, and cleanup workflow—avoiding PII or raw filters in filenames.

### 15.7. Backup Retention and Dependency Chains

Separate invalid snapshot sprawl from valid DR generations; verify incremental/PITR chains, restore tests, and legal holds before expiring snapshots.

### 15.8. Physical vs. Logical Byte Accounting

Keep compressed billed bytes, replica totals, metadata overhead, and logical payload sizes explicitly segmented.

## 16. Kafka / CDC: Message Amplification, Retention, and DLQs

### 16.1. CDC Captures More Than Business Events

CDC emits full before/after row images, exposing emails or notes even when consumers want status changes. Enforce producer-side projections and isolate raw CDC topics.

### 16.2. Where Messaging Stores Persist Copies

- Primary topics and partitions.
- Replicated log segments.
- Mirrored or cross-region clusters.
- Retry topics and DLQs.
- Connect sink/export targets.
- Consumer state stores, changelogs, and checkpoints.
- Local replay snapshots/files.
- Schema registry sample payloads if real examples leaked.

Account for keys, headers, and payloads uniformly without equating `replication_factor=3` to 3 external recipients.

### 16.3. Lag vs. Retention

Consumer lag forces longer segment retention and heavy replays; pinpoint whether topic growth stems from traffic, misconfigured TTLs, stalled compaction, or DLQ retries before tuning.

### 16.4. Retry Amplification

Track `retryEventCopies`, `DLQ age`, `rawPayloadLoggingFindings`, and idempotency explicitly instead of assuming every retry duplicates whole storage blocks.

### 16.5. Keys and Headers

Kafka keys (hashed emails, `learnerRef`) and headers (trace IDs, tokens) remain sensitive; emit safe category/topic metrics only and vault raw samples during investigations.

### 16.6. Additive Schema Evolution

Adding optional `guardianPhone` passes backward compatibility yet expands PII across replicas, mirrors, and DLQs. Gate schema diffs with privacy reviews prior to deploy.

### 16.7. Tombstones and Deletion Replays

Compaction lags across segments, mirrors, and backups; rebuilding read models from historical logs must enforce deletion epochs/ledgers so deleted subjects never resurrect.

### 16.8. Release-Induced Amplification

Replacing minimal `LearnerStatusChanged` events with full entities balloons payload size and PII footprint; triage schemas, byte distributions, log paths, and downstream consumers immediately.

## 17. Logging and Telemetry: Silent Copy Bloat

### 17.1. Volume vs. Necessity

Separate traffic growth from error loops, leftover `DEBUG`/`TRACE`, raw body filters, and duplicate sinks by tracking counts, average event sizes, field sets, retention, and destinations.

### 17.2. Reference Metrics

| Metric | Detection Value | Limitation |
| --- | --- | --- |
| `log_ingested_bytes` | Pipeline log growth | Does not confirm PII |
| `log_events_total` | Event rate spikes | Blind to payload size |
| `mean_log_event_bytes` | Raw body capture signal | Large safe stack traces also grow average |
| `sensitive_log_field_findings` | PII/secrets in logs | Scanner false negatives |
| `debug_logger_levels_active` | Production `TRACE`/`DEBUG` flags | Some flags may have temporary approvals |
| `log_retention_overdue` | Expired sinks lingering | Must exclude valid legal holds |
| `apm_span_payload_findings` | Unsafe trace attributes | Bound to collector coverage |
| `ci_log_export_bytes` | Logs exported to CI/vendors | Unobserved manual exports remain |

### 17.3. HTTP Request / Response Bodies

Never enable raw HTTP capture merely to measure growth; log route templates, codes, latencies, reason codes, and safe `requestRef`s, vaulting any authorized diagnostic dumps separately.

### 17.4. SQL Bind Logging

Hibernate/driver `TRACE` settings log bind parameters quietly. Inspect effective runtime logger states rather than trusting source configs, keeping raw emails and grades out of shared logs.

### 17.5. Stack Traces and Exception Loops

`exception.getMessage()` frequently echoes raw URLs, SQL literals, or inputs—multiplying PII across error loops into SIEMs and error trackers. Emit sanitized error codes and safe refs.

### 17.6. Tracing Baggage and Metric Labels

Putting `learnerEmail` into trace baggage fans it out to every downstream service and APM. Stick strictly to opaque correlation refs with short TTLs.

### 17.7. Log Archives and Replicas

Track node buffers, shippers, SIEM indices, cold buckets, vendor APMs, and tickets—applying retention independently per sink.

### 17.8. Alert on Expired Verbose Logging

Require owners, reasons, approvals, expiries, and auto-rollbacks on debug toggles, banning client HTTP headers that enable global debug logging.

## 18. Caches, Search Indexes, and CDNs: Silent Stale Copies

### 18.1. Cache Key Explosion

Adding dimensions (`locale`, `course`, `view`) or accidental timestamps to cache keys prevents evictions and multiplies PII copies if TTLs stay loose.

### 18.2. Monitoring Cache TTLs

Track key counts, estimated memory, eviction ratios, TTL distributions, namespace owners, and un-expiring keys rather than trusting a generic config setting.

### 18.3. Redis Snapshots

Live key eviction does not instantly scrub RDB/AOF files or replicas; verify snapshot lifecycles and restore hygiene.

### 18.4. Search Read-Model Duplication

Search documents often store full source records (hidden fields, analyzer tokens, replicas) even when UIs render only `displayName`.

### 18.5. Stale Search Hits Post-Deletion

Missing deletion events leave deleted learners searchable; monitor propagation lag and verify with synthetic negative queries rather than scraping live IDs.

### 18.6. CDN and Browser Caches

Shorten TTLs, apply strict `Cache-Control` and auth checks on signed links, and remember source revocation leaves browser/offline copies untouched.

### 18.7. Cache Amplification Ratio

Pair `cacheBytes / sourceEligibleBytes` with TTLs, hit rates, uniqueness, and classification before flagging bloat.

### 18.8. Safe Cache Remediation

Never wipe entire shared Redis namespaces over one buggy key prefix if session/lock state shares the cluster—isolate keys, owners, dependencies, and verify post-cleanup responses.

## 19. CI / CD, Staging / Test Copies, and Developer Artifacts

### 19.1. "Test" Never Implies Synthetic

Prod clones restored into staging/CI proliferate sensitive data across weaker permissions; enforce synthetic fixtures or vetted transforms with short TTLs.

### 19.2. Test Artifact Proliferation

Reports, screenshots, videos, heap dumps, SQL snapshots, coverage files, and build caches multiply fast across retry loops.

### 19.3. Snapshot Testing Risks

Snapshots generated from live API payloads commit real PII into Git history and CI artifacts permanently; sanitize before commit.

### 19.4. Orphan Local Developer Copies

Local `dump.sql`, `users.csv`, and notebook caches evade cloud scans—requiring endpoint governance, DLP, education, and safe sandboxes.

### 19.5. CI Artifact Retention

Inspect exact platform defaults across GitHub/GitLab/Jenkins (TTLs, public repo forks, permissions), keeping protected artifacts tightly scoped and short-lived.

### 19.6. Secrets and Debug Output in CI Logs

`set -x` and env dumps leak active tokens inside tiny `< 10 KiB` build logs; scan logs and redact alerts automatically.

### 19.7. Typical CI Growth Drivers

- Unbounded build caches without eviction.
- Every PR uploading screenshots/videos even on passes.
- Retries stamping unique artifact filenames.
- Test DB Docker volumes surviving failed runs.
- Timestamped backup jobs lacking cleanup rules.
- Orphaned branch pipelines keeping legacy dumps.

### 19.8. CI Copy Inventories

Register repo, pipeline, `jobRef`, environment, artifact type, classification, owner, purpose, TTL, and `lastSeen` without leaking author emails into metric tags, including dedicated checks on self-hosted runner disks.

## 20. Analytics / AI: Proliferating Derived Copies and Deletion Complexity

### 20.1. Multi-Layer AI / RAG Stores

Pipelines span source docs, OCR extracts, chunks, embeddings, vector index replicas, retrieval caches, prompt transcripts, model outputs, eval sets, and training artifacts—multiplying copies unpredictably.

### 20.2. Chunk Amplification

Splitting one PDF into 300 chunks produces 300 vectors plus replicas; count logical chunks accurately while tracing `source → chunk` lineage so subject deletion purges every chunk.

### 20.3. Model and Embedding Versioning

Keeping old indexes alongside new embeddings for rollback doubles footprints temporarily; govern active/inactive versions with owner, mapping, size, and scheduled retirement.

### 20.4. Prompt and Log Histories

Verify exact vendor settings, enterprise contracts, training opt-outs, and retention across prompts/tool outputs rather than assuming uniform provider guarantees.

### 20.5. Training Artifacts and Weights

Model weights do not operate like relational rows; track dataset snapshots, eval logs, and unlearning/retraining bounds honestly without claiming erasing vector tables wiped trained weights.

### 20.6. Feature Stores

Online/offline stores housing derived scores, probabilities, and stable IDs stay linkable and require source-aligned retention.

### 20.7. Reindex Dual-Runs

Blue-green index rebuilds require time-bounded dual-runs with explicit owners, TTLs, and cleanup verification post-cutover.

### 20.8. Verifying Deletion Propagation

Trace learner deletion across chunks, vectors, caches, summaries, and vendor stores using synthetic canaries and supplier assurances—documenting remaining unverified vendor logs/backups cleanly.

## 21. Third-Party Copy Growth and Observability Limits

### 21.1. Authorized Recipients Still Multiply Copies

Contracted SaaS vendors create logs, support archives, backups, exports, and subprocessor chains hidden from internal byte counters; catalog contractual terms, locations, retention, and assurance status explicitly.

### 21.2. External Amplification Surfaces

| Recipient | Potential Copies | Governance Check |
| --- | --- | --- |
| Email delivery provider | Recipient lists, delivery logs, retries, suppression lists | Purpose-aligned retention and list hygiene |
| Assessment vendor | Exam scripts, score exports, archives | Academic obligations and appeal windows |
| Analytics SaaS | Raw events, views, dashboards, exports | Separate raw vs. aggregate retention |
| AI service | Prompts, outputs, traces, vector/index stores | Training terms, secondary use, erasure limits |
| Object storage vendor | Versions, replicas, cloud backups | Lifecycle, versioning, regions, restores |
| Support contractor | Ticket attachments, local downloads | Access bounds, TTLs, offboarding |
| Subprocessor | Logs, backups, monitoring, hosted DBs | Downstream flow-down terms and assurance |

Verify exact features and contracts per vendor rather than guessing defaults.

### 21.3. Outbound Transfer Ledger

Log safe egress records (`transferRef`, `recipientRef`, `fieldContractRef`, `purposeRef`, `classification`, `bytesEstimate`, timestamp, `policyVersionRef`) omitting raw bodies—remembering boundary bytes do not measure vendor-retained storage.

### 21.4. Growth by Recipient Count

Sending 2 KiB to 12 vendors creates 12 distinct retention and security domains despite small bandwidth; track recipient fan-out alongside bytes.

### 21.5. Attestations vs. Observations

Record annual vendor retention reviews as `ASSURED_BY_VENDOR_DOCUMENTATION` with dates—never `OBSERVED_BYTES=0`—and match erasure claims strictly to verified proof.

### 21.6. Contract and SDK Drift

Vendor retention edits, new subprocessors, or SDK autocapture defaults grow external copies without internal deploys; bind reviews to release and contract change feeds.

### 21.7. Vendor Offboarding

Revoking API keys never deletes historical vendor logs, exports, or backups; track pending dispositions until verified or explicitly bounded as unknown.

### 21.8. Shadow Sharing

Combine DLP, procurement gates, training, and incident triage to catch ad-hoc CSV emails or personal AI uploads missing from API ledgers.

## 22. Retention Monitoring and Managing Copy Age

### 22.1. Separate Policy Milestones from Verified Erasure

Track `expected_expiry_at`, `disposition_requested_at`, `source_deleted_at`, and `target_verified_at` separately instead of collapsing them into a misleading boolean `deleted`.

### 22.2. Retention Policy Model

```yaml
data_copy_retention_rule:
  rule_ref: COURSE-REPORT-COPY-v3
  source_ref: learning.course_completion
  copy_type: TEMPORARY_REPORT_EXPORT
  purpose_ref: APPROVED_ACADEMIC_REPORTING
  trigger: REPORT_DELIVERY_CONFIRMED
  duration_ref: OWNER_APPROVED_EXPIRY_RULE
  allowed_recipients_ref: REPORTING_AUDIENCE-v2
  exception_policy_ref: SCOPED_HOLD_RULE-v2
  disposition_ref: RESTRICTED_EXPORT_PURGE
  verification_ref: OBJECT_VERSION_AND_CACHE_CHECK
  policy_owner_ref: reporting-data-steward
```

`OWNER_APPROVED_EXPIRY_RULE` illustrates policy-linked schedules; never infer expiries from `updated_at` before qualifying trigger events occur.

### 22.3. Age vs. Overdue

Separate `age = observationTime - createdAt` from `overdue = observationTime > dueAt` (accounting for holds and obligations). Keep held copies restricted from ordinary secondary reuse under periodic review.

### 22.4. Age Distributions

A low median age hides 5-year-old restricted exports; watch oldest artifacts by safe ref, P95/P99 tails, overdue counts/bytes, and exception ages.

### 22.5. Retention Rule Revisions

Version policy shifts with explicit effective dates and historical migration logic—never overwrite `createdAt` or reset TTLs on metadata migrations.

### 22.6. Operational Grace Windows

Owner/contract-approved grace lags handle eventual consistency; never pad thresholds silently by 30 days just to clear dashboards.

### 22.7. Balancing Retention and Recovery

Align snapshot cleanups with incremental/PITR chains and restore drills so privacy purges never destroy disaster recovery capability.

### 22.8. Class-Specific SLOs

Define risk-tailored goals (e.g., all restricted temporary exports tagged with owner, purpose, and TTL at creation; zero unapproved recipients) while reporting unobserved denominators openly.

## 23. Deletion and Restore Reconciliation: Preventing Data Resurrection

### 23.1. Erasure Governance Continues Past Delete Requests

Maintain an authoritative disposition ledger tracking subject/source/copy scopes, policy/hold versions, expected states, and verification proof against replay and restore regressions.

### 23.2. Multi-Target Lifecycle

```mermaid
flowchart TD
    CASE["Approved retention/deletion case"]
    POLICY["Authority + purpose + hold evaluation"]
    PLAN["Build per-copy target plan"]
    DIS["Issue scoped disposition"]
    ACK["Target acknowledged"]
    VERIFY["Check target postconditions"]
    RECON["Reconcile historical/restore copies"]
    EVI["Record evidence & unknowns"]
    CASE --> POLICY --> PLAN --> DIS --> ACK --> VERIFY --> RECON --> EVI
```

Keep API ACKs distinct from verified readbacks, and record honest evidence tiers wherever targets forbid byte-level proof.

### 23.3. Status Taxonomy

Track `NOT_DUE`, `DUE`, `HOLD_ACTIVE`, `DISPOSITION_PENDING`, `TARGET_ACKNOWLEDGED`, `VERIFIED_NON_RETRIEVABLE_IN_SCOPE`, `BACKUP_EXPIRY_ASSURED`, `PARTIAL`, `UNKNOWN`, and `FAILED` without wiping history prematurely.

### 23.4. Restore Anti-Resurrection

Quarantine restored backups and replay deletion/tombstone epochs plus current ACLs and retention policies before re-enabling traffic or analytics.

### 23.5. Kafka Replays

Consumer rebuilds from historical logs must filter against authoritative deletion ledgers rather than blindly re-materializing expired records.

### 23.6. Immutable Backups

Track schedule-based expiry, restore filters, access limits, vendor assurances, and exceptions instead of pretending logical unlinks erase immutable snapshots.

### 23.7. Offline Recipient Copies

Flag unrecoverable downloaded CSVs and emails honestly as `UNKNOWN_OUTSIDE_COPY` with owners and follow-up actions rather than zeroing them out.

### 23.8. Deletion Verification Metrics

Separate `requests_total`, `target_ack_total`, `verified_in_scope_total`, `unknown_copy_count`, `overdue_target_count`, and `restore_resurrection_findings_total` so HTTP 202s never inflate verified counts.

## 24. Incident Triage for Abnormal Copy Growth

### 24.1. Response Workflow

```mermaid
flowchart TD
    ALERT["Growth or unapproved copy alert"]
    VALID["Validate telemetry, scope, coverage and units"]
    RISK{"Sensitive exposure or active leak?"}
    CONTAIN["Contain access, new copies and transfers"]
    ATTR["Attribute source pipeline and change"]
    INVENT["Inventory versions, recipients, retention/holds"]
    FIX["Apply approved mitigation/cleanup"]
    CHECK["Verify postconditions and business continuity"]
    REPORT["Record evidence, limitations and prevention"]
    ALERT --> VALID --> RISK
    RISK -->|"Yes"| CONTAIN --> ATTR
    RISK -->|"No/unknown"| ATTR
    ATTR --> INVENT --> FIX --> CHECK --> REPORT
```

Run containment immediately alongside validation when live public leaks or token exposures appear clear.

### 24.2. Validate the Telemetry Signal

Rule out missing scans, label resets, unit shifts, new regions, duplicate collectors, or expected DR rotations before jumping to conclusions.

### 24.3. Attribute to Configuration or Code Changes

Correlate against deployments, log flags, topic configs, batch jobs, materialized views, cache keys, AI reindexes, and vendor updates—validating via artifacts rather than timing guesses.

### 24.4. Scope Sensitive Fields

Inspect categories and field lists safely using protected `assetRef`s and `evidenceRef`s without copying raw dumps into tickets.

### 24.5. Containment Actions

- Halt unapproved exports and transfers.
- Roll back verbose body/bind logging.
- Lock public buckets and revoke exposed signed URLs.
- Quarantine unowned copies.
- Pause leaking CDC connectors safely.
- Audit vendor subscriptions and access.

Never drop production replication slots, delete DR backups, or truncate Kafka topics blindly without clearing recovery impact.

### 24.6. Ordered Remediation Sequence

Check holds/policies → stop new copies → isolate/assign owners → execute idempotent scoped disposition → verify versions, caches, and consumer stores → document unknown vendor backups.

### 24.7. Incident Evidence

Record onset, versions, data classes, `assetRef`s, growth units, observed vs. inferred copies, containment steps, disposition progress, residual risks, scan coverage, and next owners without raw PII or secrets.

### 24.8. Postmortem Safeguards

Add CI schema/manifest gates, TTL guardrails, lifecycle tests, capture budgets, classification-aware alerts, cleanup ownership, and restore checks to eliminate repeat regressions.

## 25. Guardrails Preventing Ungoverned Copy Growth Ahead of Time

### 25.1. Pre-Creation Copy Authorization

Require purpose, fields, classification, owner, retention, recipients, and permissions before spinning up exports, materializations, vendor syncs, or AI indexes—enforced via controls, not catalog labels alone.

### 25.2. Illustrative Policy-as-Code

```yaml
data_copy_creation_policy:
  policy_ref: copy-creation-guardrails-v2
  unknown_classification: DENY_OR_REVIEW
  required_metadata:
    - sourceRef
    - purposeRef
    - ownerRef
    - classification
    - retentionPolicyRef
    - destinationRef
  copy_types:
    TEMPORARY_EXPORT:
      require_expiry: true
      external_transfer_default: DENY
    BACKUP:
      require_recovery_policy: true
      require_restore_test: true
    AI_DERIVED:
      require_source_lineage: true
      require_secondary_use_review: true
    LOG_TRACE:
      raw_payload_default: DENY
  drift_action: ALERT_AND_QUARANTINE_WHEN_RISKY
```

This educational policy spec requires runtime enforcement bindings to trusted classification sources, precedence, fail-safe defaults, authz, and tests.

### 25.3. Automatic TTLs

Attach expiry tags at creation while keeping retries bound to original triggers instead of adding +30 days per upload; govern backups separately by recovery chains and holds.

### 25.4. Source Field Projection

Use explicit DTOs, narrow `SELECT` projections, and synthetic forbidden-field tests instead of dumping JPA entities directly into Kafka, CSVs, or logs.

### 25.5. Object Storage Guardrails

Isolate sensitive buckets, enforce public-access blocks, encryption, retention tags, versioning monitoring, and least-privileged job roles without granting broad wildcard deletes.

### 25.6. CI / CD Release Gates

Require privacy and lifecycle reviews on new tables, indexes, materialized views, CDC topics, exporters, and vector stores, plus dual-run cleanup plans.

### 25.7. Kill Switches and Quotas

Apply rate, byte, and age caps with safe pipeline kill switches alongside independent purpose checks for small sensitive leaks.

### 25.8. Compensating Controls for Vendors

Where vendors cannot perform per-subject erasure, narrow shared fields, apply evaluated pseudonymization/aggregation, switch providers, or block unapproved exports rather than relying on passive monitoring.

## 26. Case Study A: `DEBUG` Logging Causes Sudden PII Footprint Surge

### 26.1. Background

While diagnosing HTTP 500s in a Spring Boot assessment service, engineers enabled `DEBUG` HTTP logging, `TRACE` ORM logging, and a body-capture filter. Within 48 hours, daily log volume jumped from 2 GiB to 90 GiB (illustrative) despite flat traffic.

### 26.2. What Actually Got Copied

- `learner_ref`, emails, and grades inside request/response bodies.
- JWTs, `Authorization` headers, or signed URLs depending on logger filters.
- SQL bind identifiers/notes depending on ORM logger configs.
- Exception spans shipped to third-party APMs.
- Duplicated copies across node shippers, SIEM indices, cold archives, and vendor telemetry.

*(Illustrative findings only; always check emitted runtime logs directly.)*

### 26.3. Signals

| Metric | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| Source business requests/day | 100,000 | 106,000 | +6% |
| Logs ingested/day | 2 GiB | 90 GiB | 45x jump |
| Average bytes/log event | 450 B | 15 KiB | Likely raw body capture |
| Confidential-field findings | 0 observed | 120 synthetic canaries | Policy regression |
| `TRACE` logger enabled | No | Yes | Correlated config shift |

Validate units, scan coverage, config diffs, and safe samples before concluding.

### 26.4. Root Cause

A forgotten `logging.level` override paired with full-DTO serialization persisted post-incident—and a "7-day log retention" policy failed to contain copies shipped to external APMs and archives.

### 26.5. Containment

1. Disable body/bind/header capture and revert verbosity safely.
2. Keep raw tokens/emails out of incident tickets.
3. Map affected log sinks, replicas, and vendor APM destinations.
4. Restrict log access and inventory captured fields/credentials.
5. Rotate/revoke potentially exposed tokens per incident process.
6. Enforce sink-specific retention/holds without wiping needed forensic logs blindly.
7. Verify fixes via synthetic canaries and runtime inspections.

### 26.6. Telemetry Improvements

Baseline log bytes/request, active verbose loggers, PII finding counts, and copy ages, alerting whenever log volume diverges sharply from traffic or temporary debug flags outlive approvals.

### 26.7. Verification

```text
New requests: no raw bodies/SQL bind values in shared logs
Old log indexes: restricted, disposition plan active
Cold archive: retention/hold state documented
APM vendor: copy scope and capability reviewed
Credential status: risk-based decision recorded
Coverage: PARTIAL if any sink/backup unobserved
```

### 26.8. Lesson

**Log byte spikes often expand sensitive exposure faster than database growth.** Tying volume to classification, schema/config drift, and sink lineage prevents old raw logs from lingering unseen.

## 27. Case Study B: Backups and Exports Multiply Without Clear Ownership

### 27.1. Background

Data engineering ran nightly backups, PITR archives, course-completion CSV exports, and added hourly snapshots for a migration. Storage surged over two months, with exports carrying `learner_ref` and grades.

### 27.2. Initial Inventory

```text
daily backup generations          30
PITR archive windows              14
hourly migration snapshots       240
report exports                    90
unknown old temp exports          17
backup schedule owner              1
migration snapshot owner           ?
object version historical copies  UNKNOWN
```

Never sum incompatible artifacts (`30 + 14 + 240 + 90 + 17`) into one misleading copy total.

### 27.3. Signals and Causes

Routine DR backups operated within policy, while hourly migration snapshots stayed active post-cutover and temp report exports lacked TTLs—requiring separate treatment by purpose and retention.

### 27.4. Policy Analysis

| Copy Class | Purpose | Decision |
| --- | --- | --- |
| Approved daily backups | Disaster recovery | Keep within DR policy |
| PITR archive | Recovery continuity | Preserve incremental chain dependencies |
| Migration snapshots | Time-bound migration | Halt post-cutover; review expiry |
| Report CSV exports | Approved reporting | Enforce short scoped lifecycle |
| Orphan temp files | Unknown | Quarantine/review—no blind purge |
| Old object versions | Historical copies | Inventory, retention, and holds |

### 27.5. Remediation

1. Freeze stale migration snapshots.
2. Map owners, purposes, policies, and versions across artifacts.
3. Confirm DR integrity and legal holds.
4. Apply temp-export lifecycles without breaking DR dependency chains.
5. Quarantine orphan files pending review.
6. Report physical storage separately from logical datasets.
7. Verify version/replica cleanup and run DR restore drills.

### 27.6. Safe Metadata Checks

Use PostgreSQL relation metrics and object storage metadata—never run `SELECT *` on learner tables—keeping missing scanner outputs flagged unknown.

### 27.7. Positive / Negative Tests

Verify DR restores succeed cleanly post-cleanup, expired temp exports disappear within scope, halted migration jobs stay idle, retries remain idempotent, old signed URLs fail, and holds block premature deletion.

### 27.8. Lesson

**Large valid backups are not the problem; unowned copies lacking purpose and expiry are.** Cleanup must respect DR, audit, and preservation duties.

## 28. Case Study C: AI Reindexing and Kafka Replays Resurrect Learner Records

### 28.1. Background

A RAG support search tool reindexed tickets weekly into chunks/embeddings, retaining old vector indexes across model upgrades. Simultaneously, a Kafka consumer replayed historical events after a buggy deploy—causing expired tickets to reappear in internal search results.

### 28.2. Replication Flow

```mermaid
flowchart TD
    SRC[("Support tickets")]
    CH["Chunking / embeddings"]
    I1[("Vector index v1")]
    I2[("Vector index v2")]
    CACHE[("Retrieval cache")]
    KAFKA[("Historical event topic")]
    CONS["Search rebuild consumer"]
    SEARCH[("Search read model")]
    DEL["Authoritative deletion ledger"]
    SRC --> CH --> I1
    CH --> I2
    I1 --> CACHE
    I2 --> CACHE
    KAFKA --> CONS --> SEARCH
    DEL -. "Must reconcile" .-> CH
    DEL -. "Must reconcile" .-> CONS
```

### 28.3. Signals

- Vector entries doubled post-v2 rollout because v1 stayed active.
- Dual-run index age exceeded cutover window.
- Chunks climbed even while source ticket counts fell.
- Search returned hits for synthetic erased `sourceRef`s.
- Consumer replays ignored authoritative deletion epochs.
- AI prompt logs captured raw free-text excerpts.

### 28.4. Sensitivity Analysis

Support notes contain linkable personal and academic data; embeddings and chunk metadata carry `learner_ref`, tenant, and raw snippets. Surface versions, counts, and canary flags only—never raw notes on dashboards.

### 28.5. Remediation

1. Pause unguarded reindex/replay loops.
2. Map `source docs → chunks → vector versions → caches`.
3. Reconcile against deletion/hold ledgers to block stale re-insertion.
4. Retire old v1 indexes cleanly post-approval window.
5. Purge expired chunks, index records, and caches scoped per policy.
6. Audit AI provider prompt/log/training/backup lifecycles.
7. Rebuild and run synthetic canary probes proving erased sources stay non-retrievable.

### 28.6. Inherent Limits

Deleting entries from a vector DB neither scrubs AI provider logs automatically nor erases trained model weights—report unlearning limits and supplier assurance scopes candidly.

### 28.7. Acceptance Criteria

```text
When:
  index v2 deployed and v1 scheduled for expiry
Then:
  expected temporary amplification is visible and time-bound
  old index eventually retired after approved window
  no deleted synthetic ticket is returned by search
  replay from Kafka does not resurrect source deletion
  raw support notes do not enter metrics labels or monitoring logs
  provider-backup/model limitations are documented
```

### 28.8. Lesson

**Derived copy growth combines storage sprawl with data resurrection risk.** Monitor source lineage, index epochs, retention, and post-deletion retrievability rather than vector GB alone.

## 29. Acceptance Test Matrix for Data Copy Growth Monitoring

### 29.1. Inventory, Lineage, and Classification

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Known source | Approved copy generated | Source, purpose, and owner recorded |
| Unknown source | Unlinked object discovered | `ORPHAN_CANDIDATE`, never silently permitted |
| Unknown classification | New unlabeled artifact | `UNKNOWN` / `REVIEW_REQUIRED` |
| Escalated PII | Source label upgraded | Downstream copies triggered for review |
| Missing owner | Export lacks owner | Owner-gap alert fires |
| Missing retention | Temp artifact lacks TTL | Policy finding created |
| Unapproved recipient | New vendor sink appears | Egress review / containment |
| Multi-tenant index | Shared storage | Tenant boundary and access tested |
| Legacy schema | Historical events persist | Historical lineage preserved |
| Renamed field | `email` → `contactKey` | Semantic sensitivity preserved |
| Hashed ID | Stable learner hash | Linkability evaluated |
| Free text | Support note inside JSON | Restricted risk assessed |

### 29.2. Measurement Accuracy

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Logical vs. physical | Source with replicas | Dimensions kept strictly separate |
| Compressed bytes | Stored bytes < source bytes | No false erasure claim |
| Missing scan | Collector receives 403 | `UNKNOWN`, never zero |
| Counter reset | Collector restarts | `rate()` handles resets cleanly |
| Duplicate scan events | Object scanned twice | Idempotent deduplication; no double asset |
| Object versioning | One key with 5 versions | Distinct key vs. version counts |
| Kafka replication | RF 3 | Never reports 3 distinct recipients |
| Materialized view | Metadata queried | Distinguishes view from independent copies |
| Zero denominator | Zero source bytes | `NOT_COMPUTABLE` |
| New asset | Appeared mid-interval | Full outer comparison captures addition |
| Deleted asset | Disappears between scans | Verifies erasure vs. outage |
| Unit mismatch | MiB vs. MB or logical vs. billed | Rejects or flags invalid math |
| Sampling | Subset inspected | Coverage clearly `PARTIAL` |
| Scan staleness | Exceeds freshness SLA | Fires stale coverage alert |
| Provider inventory lag | Delayed storage report | Prevents false deletion states |

### 29.3. PostgreSQL and Object Storage

| Test | Scenario | Expected Result |
| --- | --- | --- |
| PostgreSQL relation size | Index expands | Separates table vs. index growth |
| Partitioned parent | Multiple child partitions | Prevents misleading size double-counts |
| WAL lag spike | CDC consumer stalls | Investigates slot safely; no blind drop |
| Materialized view | Retains stale grades | Flags deletion propagation lag |
| PITR / backups | New generation written | Separates valid schedule from overdue bloat |
| Immutable snapshot | Expired rows linger | Enforces restricted lifecycle/restore guard |
| Object versions | Current key removed | Tracks noncurrent versions |
| Cross-region mirror | Replication enabled | Triggers residency/recipient review |
| Abandoned multipart | Failed upload parts linger | Detects and purges orphans |
| Signed URL | Active bearer link | Tracks TTL and access bounds |
| Public bucket | Restricted learner export | High-severity immediate containment |
| Active hold | Backup due under legal hold | Blocks unauthorized purge |

### 29.4. Kafka, Logs, Caches, CI, and AI

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Topic growth | Business traffic spikes | Normalized cleanly against traffic |
| DLQ retries | Repeated failed message | Tracks duplicate/size attribution |
| Message header | Raw email in header | Sensitive telemetry alert |
| Schema evolution | Optional PII field added | Mandates privacy review |
| Kafka mirror | Cross-region mirror launched | Copy inventory updated |
| Deletion replay | Consumer rebuilds state | Tombstones/deletion epoch block resurrection |
| `TRACE` active | HTTP body enters logs | Alerts and triggers safe rollback |
| APM baggage | Email added to span tags | Negative test fails build |
| Redis missing TTL | Contact key lacks expiry | TTL finding fired |
| Redis key explosion | Timestamp in cache key | Cardinality/copy bloat alert |
| Search index | Stale deleted document | Propagation consistency alert |
| CI snapshot | Production-derived JSON committed | Blocked / quarantined |
| CI failures | Retries stockpile artifacts | Enforces retention and volume caps |
| AI reindex | v1 + v2 vectors coexist | Time-bounded dual-run tracked |
| AI embeddings | Derived from support notes | Classifies and links lineage |
| AI provider logs | Unknown prompt retention | Marked `UNKNOWN` assurance |

### 29.5. Retention and Disposition

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Expiry due | Valid owner/no hold | Enters scheduled disposition |
| Active hold | Legal preservation | Preserved restricted; ordinary reuse blocked |
| Hold released | No remaining mandate | Policy re-evaluated cleanly |
| Delete requested | Target stays silent | Stays `PENDING`, never `VERIFIED` |
| Vendor HTTP 202 | Async request accepted | Tracked for follow-up |
| Wrong-scope 404 | Verifier lacked access | Marked `UNKNOWN`, never `PASS` |
| Backup restore | Erased subject returns | Anti-resurrection gate triggers |
| Offline CSV | Partner downloaded copy | Copy limits documented |
| Source erased only | Kafka/index copies persist | Case remains `PARTIAL` |
| Retention worker down | Overdue backlog climbs | Escalates without timeout success |
| Temp export expired | Object and versions cleared | Verified per scope |
| Audit retention | Safe metadata retained | Zero raw business content kept |

### 29.6. Monitoring Security and Positive Cases

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Metric labels | Synthetic email injected | Rejected cleanly; zero PII |
| Alerts | PII matched | Emits safe refs only |
| Inventory API | Ordinary user queries restricted asset | Access denied |
| Scanner creds | Metadata-only scope | Blocked from bulk downloads |
| Purge executor | Dedicated role | Separated from collector identity |
| PromQL growth | Gauge `delta()` evaluated | Interpreted within sampling bounds |
| Counter restarts | Process restarts mid-window | `rate()` stays accurate |
| Valid daily backup | Authorized DR snapshot | Zero destructive false alarms |
| Legitimate growth | Rising learner count | Normalized cleanly as expected |
| Incident evidence | Minimal metadata stored | No secondary PII growth |
| Vendor assurance | Contract doc only | Tagged attested, not observed bytes |

### 29.7. Synthetic Test Dataset

```yaml
copy_growth_acceptance_fixture:
  environment: synthetic-integration
  tenant_refs: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  subjects: [SYNTH-LEARNER-A1, SYNTH-LEARNER-B1]
  data_categories: [PUBLIC_COURSE, PII_CONTACT, ACADEMIC_RECORD]
  seeded_copies:
    - source-table
    - analytics-materialization
    - kafka-topic
    - dlq-retry
    - redis-cache
    - object-versioned-export
    - ci-artifact
    - ai-vector-index
  injected_faults:
    - missing-ttl
    - duplicate-event
    - collector-permission-denied
    - debug-logger-enabled
    - unexpected-third-party-recipient
    - deleted-subject-replayed
  expected_unknowns:
    - unobservable-vendor-backup
```

Never place real PII in test fixtures; verify raw synthetic canaries stay out of telemetry logs.

### 29.8. Evidence-Driven Verdicts

```text
PASS             Observed expected postcondition in tested scope
FAIL             Violating growth/retention/access behavior confirmed
UNKNOWN          Scan/coverage/vendor semantics cannot be established
REVIEW_REQUIRED  Owner/purpose/hold/policy decision pending
NOT_APPLICABLE   Excluded with justified scope
```

Never rewrite `UNKNOWN` to `PASS` for clean dashboards, nor declare breaches from unverified spikes.

## 30. Operational Runbook: From Alert to Verifiable Decisions

### 30.1. Alert Intake

Alerts pass safe `alertRef`, `detectorRef`, `copyType`, `dataClass`, `timeWindow`, `sourceRef`, `observedDelta`, `unit`, and `scanCoverage`—zero raw PII or credentials—routed by risk to on-call and data owners.

### 30.2. Verify Telemetry Quality

Check scan health, counter resets, sampling, missing feeds, object versions, unit shifts, and labels; triage visibility failures alongside high-risk blind spots.

### 30.3. Verify Policy Scope

Cross-check `assetRef`s against declared purposes, retention schedules, approved migrations/backups, recipients, and classifications; surface missing owners/TTLs cleanly and contain any public restricted exposure immediately regardless of bytes.

### 30.4. Investigate Root Causes

Inspect deploy diffs, logger configs, broker settings, batch schedulers, materialized views, cache keys, AI reindexes, and vendor syncs—never dump raw datasets onto analyst laptops to count rows.

### 30.5. Build Scoped Change Plans

Document target scopes, authority, holds/retention, DR dependencies, rollbacks, expected postconditions, verification methods, and copy-halting controls ahead of execution.

### 30.6. Controlled Execution

Replace any global "delete all duplicates" script with orchestrated, idempotent, version-fenced scoped deletions honoring rate limits and recovery chains (`REVIEW_REQUIRED` whenever chains look uncertain).

### 30.7. Verify Postconditions

Confirm new bloat stopped, inspect object versions/caches/search indexes, preserve exceptions, and verify restore/replay hygiene—distinguishing logical absence from physical backup erasure.

### 30.8. Honest Case Closure

```yaml
data_copy_growth_case:
  case_ref: GROWTH-SYNTH-017
  source_ref: ASSESSMENT-SERVICE
  data_classification: CONFIDENTIAL
  finding_type: UNAPPROVED_LOG_BODY_COPY
  observed_window_ref: SYNTH-INCIDENT-WINDOW
  telemetry_coverage: PARTIAL
  contain_action: DISABLE_RAW_BODY_CAPTURE
  primary_log_state: RETENTION_REVIEWED
  external_apm_copy_state: ASSURANCE_PENDING
  overall_state: OPEN_WITH_RESIDUAL_COPY_UNCERTAINTY
```

Reflect bounded evidence transparently instead of claiming zero external reads under sampled or partial telemetry.

## 31. Incident Response When Copy Growth Equals Exposure

### 31.1. Escalating to Security Incidents

Public academic dumps, credentials in logs, unapproved vendor transfers, prod DBs in shared test envs, cross-tenant cache leaks, unintended session replays, and broad access to expired archives trigger full security triage beyond capacity alerting.

### 31.2. Contain Active Leaks First

Block transfers, revoke public buckets/links, kill debug body capture, quarantine objects, scope keys, and alert vendors—coordinating preservation with cleanup so holds remain intact.

### 31.3. Map Lineage Blast Radius

Trace replication across indexes, mirrors, backups, caches, CI, APMs, and tickets rather than stopping at the source bucket.

### 31.4. Evidence Boundaries

| Evidence | Valid Conclusion | Invalid Conclusion |
| --- | --- | --- |
| Public bucket policy | Reachable route exposed | Confirmed external downloads |
| Storage access logs | Reads within log coverage | Zero logs = zero access |
| Scanner spots email | Value exists in scanned artifact | Exact PII total across whole store |
| `DELETE` API accepted | Request received | Physical purge completed |
| Vendor attestation | Vendor attested within scope | Direct visibility of vendor disks |
| Restore drill | Deletes replayed in test path | Every backup/vendor copy safe |

### 31.5. Secret and Capability Exposures

Evaluate revoking/rotating exposed tokens and signed URLs per policy without pasting secrets into tickets.

### 31.6. Legal and Contractual Obligations

Security, Privacy, and Legal determine notices, preservation, residency, and deadlines per jurisdiction and contract—never invent arbitrary universal timelines.

### 31.7. Document Residual Uncertainty

Keep unobservable backups, offline copies, vendor logs, and model artifacts visible via `UNKNOWN_OUTSIDE_COPY` or `ASSURANCE_ONLY` with owners and deadlines rather than reporting zero.

### 31.8. Prevent Recurrence

Feed findings into policy-as-code, classification registries, CI gates, ingestion filters, TTL automation, restore tests, and vendor contracts.

## 32. Common Anti-Patterns and Flawed Inferences

| Misconception | Why It Fails | Proper Control |
| --- | --- | --- |
| "Higher bytes = more copies." | Source traffic/row sizes also grow | Track logical assets vs. physical bytes |
| "More copies is always bad." | DR, replication, and migrations are valid | Check purpose, TTL, and access |
| "Lower GB = PII deleted." | Compression/compaction/tiering shrink bytes | Run target-specific readbacks |
| "Logical bytes = cloud billing bytes." | Replicas, indexes, and compression differ | Document exact scopes and units |
| "One Kafka replica = one recipient." | Durability replicas share audience | Separate instances from recipients |
| "One object key = one physical copy." | Versioning/mirrors/backups multiply objects | Track versions cleanly |
| "`COUNT(*)` rows = copy count." | Inconsistent units | Enforce strict taxonomy |
| "Derived vectors aren't sensitive." | Embeddings remain linkable/inferable | Classify all derived outputs |
| "Hashed IDs are anonymous." | Vulnerable to dictionary/linkage attacks | Purpose-scoped pseudonym controls |
| "Metrics cannot leak PII." | Labels, baggage, and alerts leak freely | Enforce tight label allowlists |
| "Tag Prometheus with every `copyRef`." | Cardinality explosion + topology exposure | Keep IDs inside protected inventories |
| "Empty scanner output = data gone." | Cred/permission/pagination failures | Monitor scan health + verify |
| "0 findings = whole system clean." | Unscanned sinks and blind spots | Track coverage denominators |
| "Missing access logs = zero downloads." | Sampling/retention/log gaps | Surface uncertainty honestly |
| "Missing gauge = zero copies." | Series dropped or offline | Mark `UNKNOWN`/`STALE` |
| "Creation counter = active copies." | Counters grow cumulatively with resets | Maintain inventories/gauges separately |
| "Negative `delta()` = deletion verified." | Relabels/compaction/gaps skew deltas | Consult deletion ledgers |
| "Run `rate()` on gauges." | `rate()` belongs strictly to counters | Match PromQL functions to metric types |
| ">10% growth is always abnormal." | Seasonality and tiny denominators | Use purpose-aware baselines |
| "Small byte counts aren't urgent." | 1 KB of secrets/PII can be critical | Risk-weight classification + exposure |
| "Wipe all old backups." | Breaks DR and legal holds | Review recovery chains and retention |
| "Cold storage isn't a copy." | Only changed storage class | Track full lifecycle |
| "`/tmp` auto-cleans itself." | Orphans, volumes, and backups linger | Enforce explicit TTLs and cleanups |
| "All CI data is synthetic." | Prod clones leak into tests | Verify data provenance |
| "Snapshot tests are harmless." | Often commit real API payloads | Enforce synthetic fixtures |
| "JPA `@JsonIgnore` stops raw logs." | Alternate serializers and exceptions leak | Narrow DTOs + safe logging |
| "UI hides email so warehouse is clean." | Backends still ingest raw fields | Inspect full dataflows |
| "Kafka consumer drops field so broker is clean." | Producer serialized full message already | Project fields at producers |
| "DLQs keep reason codes only." | Usually hold raw payloads, keys, headers | Restrict, classify, and expire DLQs |
| "Redis TTL config means every key expires." | Per-command TTL bugs happen | Audit keyspace TTL distributions |
| "Search auto-deletes when DB deletes." | Async syncs lag or miss tombstones | Verify deletion propagation |
| "AI reindex auto-deletes old indexes." | Dual-runs leave old indexes behind | Time-bound owner/expiry gates |
| "Deleting vectors erases model weights." | Weights differ from DB rows | Review vendor unlearning limits |
| "Vendor SLA means observed bytes=0." | Attestation ≠ byte visibility | Distinguish evidence types |
| "DPA prevents shadow copies." | Staff export ad-hoc outside apps | Enforce DLP + procurement governance |
| "HTTP 202 from delete API = done." | Async request accepted only | Verify post-execution state |
| "HTTP 404 proves physical wipe." | Wrong scope/role/tenant queries return 404 | Scoped readback checks |
| "Backup restores don't affect deletions." | Restores resurrect erased records | Reconcile ledgers pre-serving |
| "Deleting primary source clears lineage." | Derived and legacy copies linger | Track per-target inventory |
| "RLS masks fields in exports." | Row authz differs from field projection | Enforce explicit field allowlists |
| "Archive logs contain zero personal data." | Exceptions/bodies/IDs accumulate | Inspect log fields |
| "Enabling `TRACE` once needs no review." | Spawns continuous raw capture | Time-bound debug approvals |
| "Include matched emails in alerts to speed debug." | Turns alerts into new copy sinks | Use safe refs and evidence vaults |
| "Inventories need raw dumps to be sure." | Creates massive new PII clones | Metadata-first controlled inspection |
| "Low source growth means no leakage." | Logs/exports multiply independently | Watch all secondary stores |
| "Unowned copy means instant delete." | Risk wiping holds or DR backups | Review before destructive runs |
| "Current architecture maps every copy." | Historical vendors/schemas persist | Maintain versioned lineage |
| "Zero observed backup anomalies = safe restore." | Unchecked restore scopes fail silently | Drill restores regularly |
| "Copy growth = confirmed breach." | Needs exposure/use verification | Run structured incident triage |
| "Monitored = governed." | Telemetry does not enforce TTLs or ACLs | Pair policy, execution, and readback |

## 33. Frequently Asked Questions

**Q1. What is data copy growth?** Expansion in the count, representations, byte size, recipients, lifespan, or scope of duplicated/derived data—far broader than disk billing alone.

**Q2. Is source data growth duplication?** Not necessarily. Organic new learners add valid primary records; separate business volume growth from unapproved replication.

**Q3. Logical copy vs. physical copy?** Logical denotes a dataset/representation; physical denotes underlying storage instances, replicas, or versions.

**Q4. Can derived copies still be sensitive?** Yes—embeddings, risk scores, hashes, and small cohorts frequently remain linkable or inferable.

**Q5. Are all backups wasteful copies?** No; DR recovery backups stay valid when governed by schedules, generation caps, ACLs, retention, and restore drills.

**Q6. Which metrics should come first?** Managed copy counts, logical/physical footprints, sensitive copy counts, missing owners/TTLs, overdue/holds, new recipients, and scan coverage.

**Q7. Do PostgreSQL size queries capture cloud snapshots?** No—relation sizes miss external replicas, WAL archives, cloud snapshots, and exports.

**Q8. Does Kafka `replication_factor=3` mean 3 logical data products?** No; durability replicas do not multiply independent external recipients, though physical risk grows.

**Q9. How does object versioning affect counts?** One logical key holds many versions; track current keys, noncurrent versions, and cold copies separately.

**Q10. Does cache TTL guarantee backups hold zero cached data?** No; live Redis evictions leave RDB/AOF snapshots and replicas untouched.

**Q11. Why aren't GB thresholds enough?** A 10 KiB public PII/token leak carries vastly higher urgency than a lawful 10 TiB encrypted DR snapshot.

**Q12. How is amplification calculated?** Divide total in-scope logical bytes by corresponding source logical bytes strictly across consistent scopes without double counting.

**Q13. Does 3x amplification mean 3 full clones?** No—derived stores hold different schemas/indexes and formats.

**Q14. Counter vs. gauge?** Counters track cumulative events (resetting on restart); gauges track point-in-time totals—never mistake creation counters for active copy counts.

**Q15. When to use PromQL `rate()` vs. `delta()`?** `rate()` suits counters (event velocity); `delta()` tracks gauge differences cautiously against missing scrapes and coverage gaps.

**Q16. If metrics go silent, is count zero?** Never—surface `UNKNOWN`/`STALE` or scan errors instead of implying erasure.

**Q17. Can Prometheus labels carry `learnerRef`?** Avoid by default due to cardinality and linkage; hold exact refs inside protected catalogs.

**Q18. Must we scan entire DB contents to inventory copies?** No; start with metadata, catalogs, and aggregates, scoping content inspection to high-risk controlled checks.

**Q19. Should unowned copies be deleted immediately?** Hold off until checking purpose, legal holds, DR chains, and permissions.

**Q20. Should unknown classification default to `PUBLIC`?** Never—mark `UNKNOWN`/`REVIEW_REQUIRED` under conservative controls.

**Q21. Does renaming a source field clear sensitivity?** No; track semantic field lineage across transforms.

**Q22. Can we always measure third-party physical storage?** Depends on the vendor—record documented assurances and `UNKNOWN` cleanly rather than inventing bytes.

**Q23. Does a DPA prove per-record vendor deletion?** No; DPAs anchor governance while verification demands target-specific proof within scope.

**Q24. Does deletion API `HTTP 202` suffice?** No—usually async acceptance requiring job follow-up and post-action verification.

**Q25. Does `HTTP 404` prove physical erasure everywhere?** It verifies non-retrievability strictly for that identity/scope/path, not underlying backups.

**Q26. Can held data still feed marketing?** Never; legal holds enforce restricted preservation, barring unauthorized secondary processing.

**Q27. Does retention always start at `updated_at`?** Only if explicitly defined—most schedules anchor to specific lifecycle events, contracts, or closures.

**Q28. Do DLQs expand sensitive footprints?** Yes when retaining raw payloads, keys, and headers—requiring classification, TTLs, and tight ACLs.

**Q29. Do SQL bind logs always expose PII?** Depends on driver/logger configs—always verify effective runtime output under `TRACE` toggles.

**Q30. Why do logs bloat while business traffic stays steady?** Body capture, exception loops, verbose flags, and multi-sink duplication inflate bytes/event.

**Q31. Can CI artifacts hold live PII?** Yes via prod clones or real payload assertions—mandate synthetic fixtures, short TTLs, and tight RBAC.

**Q32. Should teams restore prod DB clones locally to reproduce bugs?** Not by default—use synthetic sets first or tightly authorized isolated minimal transforms.

**Q33. Do search indexes need independent deletion handling?** Yes—verify async propagation and tombstones instead of assuming source `DELETE` cleans search instantly.

**Q34. Is a vector index a data copy?** Yes when holding source chunks, embeddings, and metadata, carrying its own risk and retention rules.

**Q35. Does erasing embeddings scrub prompts or model weights?** Not automatically—provider logs and model training weights behave independently.

**Q36. Is a 2x index rebuild always an incident?** Valid blue-green dual-runs require time bounds, owners, and cleanup post-cutover.

**Q37. Can sampling uncover every data copy?** No—pair deterministic metadata discovery with explicitly disclosed sampling bounds.

**Q38. Should DLP alerts print the raw PII matched?** Never—log field paths, categories, `assetRef`s, and protected evidence refs only.

**Q39. Does shrinking storage prove records were deleted?** No—compression, compaction, reindexing, and tiering shift bytes silently.

**Q40. Does an accepted deletion request equal verified erasure?** Never—verify target postconditions per evidence tier.

**Q41. What if restored backups revive erased subjects?** Quarantine restores and reconcile authoritative deletion ledgers before opening traffic.

**Q42. Should all orphan copies be wiped automatically?** No—assess holds, DR dependencies, and legal mandates before destructive action.

**Q43. Do universal alert thresholds work?** No—risk tiers, seasonality, classifications, and pipeline behaviors diverge.

**Q44. Should tiny public leaks alert below storage quotas?** Yes—exposure and sensitivity drive priority, not GB alone.

**Q45. Should silent scanner failures trigger alerts?** Yes—blind collectors invalidate zero-finding dashboards.

**Q46. Monitor copy age or overdue status?** Both: age tracks lifespan while overdue reflects triggers, rules, and active holds.

**Q47. Does vendor offboarding clear copies automatically?** Revoking keys stops new syncs without touching existing logs, backups, or subprocessors.

**Q48. Can monitoring itself spawn excess copies?** Yes when pulling full files, putting PII in labels, or pasting matches into tickets.

**Q49. How should `UNKNOWN` paths be reported?** State source/scope, visibility blocker, risk tier, owner, and follow-up plan—never fold into verified counts.

**Q50. What is step one?** Inventory known sources and copies, map classifications/purposes/owners/TTLs, emit safe metrics, and verify scanner coverage before tuning alerts.

## 34. Hands-On Exercises

Assume an educational platform spanning PostgreSQL, Spring Boot, Kafka, Redis, cloud object storage, CI/CD, an analytics warehouse, an AI vector index, and external vendors. Use **synthetic fixtures exclusively** in authorized sandboxes—never dump live prod data or alter live records.

### 34.1. Concepts and Data Modeling

1. Contrast logical dataset copies, physical replicas, derived copies, and historical versions.
2. Inventory assets across `learner_profile`, `assessment_result`, `support_ticket`, and `course_completion`.
3. Diagram dataflows from Spring Boot into Kafka, warehouse, cache, indexes, and backups.
4. Classify raw emails, grades, support notes, learner hashes, and embeddings.
5. Explain why a 1 GiB public search index can outrank a 100 GiB DR backup in urgency.
6. Draft an inventory item for a report export carrying purpose, owner, and expiry.
7. Design separate physical vs. logical counters avoiding double counts.
8. Identify scenarios where `total logical / source logical` ratios mislead.
9. Define `OBSERVED`, `STALE`, `INFERRED`, `ATTESTED`, and `UNKNOWN`.
10. Trace field lineage as `email` transforms into `contactRef` and `hashedKey`.
11. Map copy pathways inside HTTP body loggers, APMs, DLQs, and support tickets.
12. Separate legitimate learner growth from unauthorized replication.
13. Normalize copy growth against exam-season traffic.
14. Assess re-identification risk on a derived 1-learner cohort summary.
15. Specify a retention rule governing temporary grade exports.

### 34.2. SQL, PromQL, and Micrometer

16. Write a PostgreSQL metadata query listing relation and index sizes.
17. Explain why `pg_total_relation_size` omits replicas and cloud backups.
18. Design SQL inventory tables tracking assets, observations, and `scan_run`s.
19. Query copies lacking owner, purpose, or TTL.
20. Query overdue candidates requiring hold re-evaluation.
21. Compare two scan runs strictly within matching `measurement_scope`.
22. Extend reconciliation to catch newly created and vanished assets between scans.
23. Enforce uniqueness/idempotency across scanned object versions.
24. Implement `data.copy.created` counters with low-cardinality tags.
25. Implement inventory gauges paired with explicit stale-scan health telemetry.
26. Write PromQL `rate()` tracking creation velocity per `copy_type`.
27. Write PromQL `delta()` tracking logical bytes while noting series-gap caveats.
28. Write a PromQL alert firing on high-risk scanner errors.
29. Write a negative test rejecting synthetic learner emails from metric tags.
30. Sketch dashboards separating logical, physical, and sensitive exposure dimensions.

### 34.3. Storage, Brokers, Caches, Logs, and CI/Test

31. Inventory object versions, noncurrent objects, and cross-region replicas.
32. Design temporary export lifecycles cleaning failed uploads safely.
33. Explain why counting current object keys hides version sprawl.
34. Design backup schedule monitoring preserving DR recoverability.
35. Explain why dropping PostgreSQL replication slots blindly risks CDC/DR breakage.
36. Test Kafka retry/DLQs avoiding duplicating raw contacts on failure.
37. Build CI schema-diff checks catching accidental `guardianPhone` additions.
38. Model a Kafka topic/mirror copy inventory and retention policy.
39. Measure Redis key counts and TTL distributions across key-format shifts.
40. Design synthetic deletion-propagation tests targeting search indexes.
41. Toggle SQL `TRACE` in a sandbox verifying zero canary leakage into shared logs.
42. Draft a runbook reverting verbose body logging during footprint spikes.
43. Build a CI artifact manifest tracking owner, purpose, TTL, and classification.
44. Add cleanup checks covering failed CI runs and Testcontainers volumes.
45. Distinguish benign coverage reports from UI screenshots holding learner PII.

### 34.4. AI, Vendors, and Incidents

46. Map `source → chunk → vector` lineage for synthetic support tickets.
47. Simulate a dual-run v1/v2 vector index rollout with clear v1 retirement triggers.
48. Verify Kafka replays cannot resurrect synthetic erased tickets.
49. Enumerate prompt, completion, feature, and eval copies across an AI pipeline.
50. Explain why deleting embeddings fails to guarantee unlearning model weights.
51. Record a vendor copy entry holding `ATTESTED` backup status cleanly.
52. Contrast outbound vendor transfer bytes with vendor-retained bytes.
53. Flag a 10 KiB unapproved recipient transfer as high priority.
54. Draft containment steps for an exposed public gradebook CSV.
55. Author case evidence separating `OBSERVED`, `INFERRED`, and `UNKNOWN` claims.
56. Plan safe cleanup pauses when a fresh legal hold arrives.
57. Design pre-serving anti-resurrection gates after DR backup restores.
58. Define SLOs covering overdue restricted temp copies and scanner coverage.
59. Calibrate distinct alerts separating public PII leaks from lawful DR growth.
60. Report honestly when live objects are purged yet backup/vendor copies stay unknown.

### 34.5. Critical-Thinking Scenarios

**Scenario A:** Warehouse bytes drop 25% post-compression while hidden materialized views retain learner rows. Identify misleading metrics, required verification evidence, and why erasure remains unverified.

**Scenario B:** A Kafka topic holds `RF=3`, 10 retained schema versions, and 2 cross-region mirrors. Define three distinct copy metrics, count true recipient access boundaries, and avoid double-counting.

**Scenario C:** An object storage scanner hits `HTTP 403` post-key rotation and dashboards show zero sensitive copies. Design safe gauge staleness, error alerting, and uncertainty reporting.

**Scenario D:** A 200 KiB single-learner grade export sits behind a public link—well under storage quotas. Classify the incident and outline containment.

**Scenario E:** A CI snapshot swaps fake emails onto rare production-derived grade distributions. Assess linkability risk, choose safer synthetic fixtures, and define retention/access bounds.

### 34.6. Grading Criteria

Solutions succeed when they:

- Separate measurement units and explicitly bound measurement scopes.
- Maintain copy lineage, owners, purposes, classifications, retention, and evidence.
- Keep raw PII out of metrics, labels, scanners, and alerts.
- Report `UNKNOWN` honestly rather than fabricating zeros.
- Distinguish lawful growth (DR/migrations) from leakage and over-retention.
- Calibrate alerts by risk and verify deletion/restore postconditions.
- Reproduce safely using synthetic fixtures rather than live customer data.
- Report per-target/coverage facts accurately without conflating HTTP ACKs with physical erasure.

## 35. Mini-Lab: Detecting Out-of-Purpose Copy Sprawl

### 35.1. Objective

Simulate 1,000 synthetic learning events flowing through a primary DB, Kafka, Redis, report exporter, versioned object store, mock AI index, and monitoring catalog—completely offline from prod or live vendors. Measure **logical copies, physical/versioned objects, sensitive sinks, and retention**, then inject realistic regressions.

### 35.2. Synthetic Input Fixture

```json
{
  "tenantRef": "SYNTH-TENANT-A",
  "learnerRef": "SYNTH-LEARNER-017",
  "email": "learner17@example.test",
  "courseRef": "SYNTH-COURSE-BACKEND",
  "score": 87,
  "completionState": "FINAL",
  "supportNote": "Synthetic test note"
}
```

Exclude prod-like real IDs; inject `SYNTH-PII-CANARY-017` when testing redaction and assert absence from telemetry/alerts.

### 35.3. Seed Catalog Inventory

```yaml
mini_lab_assets:
  - copy_ref: SYNTH-PRIMARY
    type: SOURCE_DATABASE
    classification: CONFIDENTIAL
    purpose: LEARNING_RECORD
    owner: learning-domain
  - copy_ref: SYNTH-EVENT
    type: KAFKA_EVENT
    classification: CONFIDENTIAL
    purpose: STATUS_NOTIFICATION
    owner: integrations
  - copy_ref: SYNTH-REPORT
    type: TEMPORARY_EXPORT
    classification: CONFIDENTIAL
    purpose: COURSE_REPORTING
    owner: reporting
  - copy_ref: SYNTH-VECTOR
    type: AI_DERIVED
    classification: CONFIDENTIAL
    purpose: SUPPORT_RETRIEVAL
    owner: support-ai
```

### 35.4. Expected Baseline Behavior

```text
Kafka: approved minimal event, no raw email/grade in status message
Redis: scoped cache keys and TTL
Reports: only approved aggregate fields and expiry
Object storage: distinguish current and noncurrent versions
AI index: sourceRef/chunk/version linkage and retirement plan
Monitoring: safe metrics + protected copy inventory
```

### 35.5. Execution Steps

1. Seed synthetic learners/events into the test DB.
2. Run approved `event → cache → report/vector` flows.
3. Capture first-seen inventory records and baseline scan snapshots.
4. Emit counters/gauges omitting per-learner tags.
5. Run scheduled report exports and log bytes/copies.
6. Generate an expected DR backup within policy.
7. Toggle test-only raw body logging and measure the log spike.
8. Inject timestamped Redis cache keys inflating keyspace counts.
9. Generate 3 failed CI artifacts, dropping TTL on one file.
10. Upload new object versions while keeping old versions intact.
11. Stand up AI index v2 while leaving v1 unretired.
12. Replay duplicate DLQ retry events.
13. Inspect dashboards for copy counts, bytes, risk tiers, and owner/TTL gaps.
14. Simulate scanner `403`; verify no false zeros appear.
15. Replay ingestion events proving inventory deduplication holds.
16. Register a synthetic erasure epoch and replay historical Kafka logs.
17. Confirm erased records stay absent from caches, search, and vectors.
18. Apply owner-approved remediation honoring DR/holds/purposes.
19. Verify target versions, TTLs, and zero new copy sprawl.
20. Publish an honest final status disclosing `UNKNOWN` vendor/backup bounds.

### 35.6. Expected Outcome Output

```yaml
mini_lab_result:
  case_ref: GROWTH-LAB-SYNTH-017
  first_scan_status: OBSERVED
  broken_scan_status: STALE_WITH_ERROR
  findings:
    - RAW_HTTP_BODY_LOGGING
    - CACHE_KEY_CARDINALITY_DRIFT
    - TEMP_EXPORT_MISSING_TTL
    - STALE_AI_INDEX_VERSION
    - OBJECT_NONCURRENT_VERSION_GROWTH
  verified_mitigations:
    - SAFE_LOGGING_RESTORED
    - CACHE_KEY_TTL_FIXED
    - COPY_MANIFEST_ENFORCED
  remaining_uncertainty:
    - MOCK_VENDOR_BACKUP_SCOPE_UNKNOWN
  overall_state: PARTIAL_VERIFICATION
```

Synthetic labs build investigative fluency in handling missing proof and validating postconditions rather than certifying production systems.

### 35.7. Map Results Back to the Acceptance Matrix

Score `PASS`/`FAIL`/`UNKNOWN` per row (coverage, label hygiene, retention, object versions, cache TTLs, replays, AI indexes, unapproved recipients) using opaque refs rather than dumping raw fixtures into reports.

### 35.8. Lab Takeaway

**Monitoring earns value only when tied to owners, actions, and postcondition proof**—turning off noisy alerts leaves copy leaks wide open, while reckless wiping breaks DR and holds.

## 36. Data Copy Growth Monitoring Implementation Checklist

### A. Scope and Classification

- [ ] Catalog primary DBs, replicas, backups, topics, caches, logs, exports, CI/tests, AI/vectors, and vendors.
- [ ] Separate logical assets, physical instances, object versions, and external recipients.
- [ ] Classify sources across direct/quasi PII, academic records, secrets, derived outputs, and `UNKNOWN`.
- [ ] Bind purpose, owner, and allowed audience to every managed copy.
- [ ] Trace full lineage across transforms, copies, and historical versions.
- [ ] Store tenant/resource scopes as opaque refs—zero raw emails/phones in catalogs.
- [ ] Inventory offboarded vendors and lingering dev/legacy artifacts.
- [ ] Surface unobserved/missing feeds instead of assuming zero.
- [ ] Attach retention policies and expected expiries to scoped copies.
- [ ] Prevent hashes, masks, aggregates, or embeddings from defaulting to `PUBLIC`.

### B. Measurement Model

- [ ] Standardize consistent copy-count and observation units.
- [ ] Keep logical bytes separate from physical, billed, and compressed bytes.
- [ ] Prevent double-counting replicas alongside logical datasets.
- [ ] Track current keys separately from noncurrent object versions.
- [ ] Normalize growth against business volume where aligned.
- [ ] Distinguish organic source growth from extra copy duplication.
- [ ] Return `NOT_COMPUTABLE` on zero or unknown denominators.
- [ ] Segment metrics by classification, `copyType`, destination, purpose, and stage.
- [ ] Ban per-person IDs, sensitive paths, and raw values from metric tags.
- [ ] Match counters, gauges, and histograms to exact event/state semantics.
- [ ] Pair every metric with freshness timestamps, run statuses, and coverage.

### C. Collectors, Catalogs, and Telemetry Security

- [ ] Run collectors under metadata-only least privilege.
- [ ] Isolate any content scanning inside protected trust boundaries.
- [ ] Emit safe metadata only (`assetRef`, category, reason code, `evidenceRef`) in alerts/audits.
- [ ] Keep matched PII and secrets strictly out of logs, tickets, and Prometheus.
- [ ] Deduplicate scan reruns and retries using stable IDs, versions, and scopes.
- [ ] Pair event-driven hooks with periodic storage reconciliation.
- [ ] Map `403`/timeouts to `UNKNOWN`/`STALE`, never zero copies.
- [ ] Support `OBSERVED`/`STALE`/`INFERRED`/`ATTESTED`/`UNKNOWN` cleanly.
- [ ] Strip prod-delete rights from size-reading collector accounts.
- [ ] Protect and audit catalog and inventory access.
- [ ] Enforce TTLs and purposes on inventory histories themselves.

### D. PostgreSQL and Object Storage

- [ ] Interpret DB relation, index, partition, and materialized view metrics accurately.
- [ ] Triage stalled WAL/replication slots safely rather than dropping slots blindly.
- [ ] Track owners, policies, and restore drills on backups/PITR/snapshots.
- [ ] Account for current/noncurrent versions, multipart parts, and replicas.
- [ ] Enforce cleanup on temporary report exports, aborted uploads, and orphans.
- [ ] Never trust `tmp/` or `debug/` prefixes as proof of TTL or classification.
- [ ] Block public access on restricted buckets; audit cross-region mirrors.
- [ ] Keep signed URLs out of logs and never equate URL expiry with deletion.
- [ ] Never report compression, tiering, or compaction as user erasure.
- [ ] Clear legal holds, DR chains, and availability impacts ahead of cleanups.

### E. Kafka, Logs, Caches, CI, and AI

- [ ] Cover topics, keys, headers, replicas, mirrors, retries/DLQs, and state stores.
- [ ] Gate event schema changes with privacy reviews; ban default entity serialization.
- [ ] Align DLQs, topic histories, and replays with deletion epochs.
- [ ] Block raw HTTP bodies, ORM binds, exception bodies, and PII spans from shared logs.
- [ ] Bind `DEBUG`/`TRACE` toggles to approvals, expiries, auto-rollbacks, and alerts.
- [ ] Audit cache namespaces, TTL distributions, and key-format cardinality.
- [ ] Verify deletion propagation across search indexes and caches.
- [ ] Mandate synthetic data, tight ACLs, and short TTLs on CI artifacts.
- [ ] Govern local developer dumps and prod-derived test clones.
- [ ] Map AI chunks, embeddings, model versions, and feature stores to sources.
- [ ] Enforce time-bounded retirement on legacy AI indexes and review vendor log terms.

### F. Retention, Deletion, and Third Parties

- [ ] Specify anchors, clock semantics, versions, and exceptions in retention rules.
- [ ] Separate due, overdue, held, requested, acknowledged, verified, and unknown states.
- [ ] Refuse to mark `DELETE_REQUESTED` or `HTTP 202` as verified erasure.
- [ ] Verify target postconditions per target, tenant, recipient, and version.
- [ ] Verify restores and replays cannot resurrect erased records in tested scopes.
- [ ] Document evidence limits for offline exports and vendor subprocessors.
- [ ] Separate vendor attestations from observed physical bytes.
- [ ] Keep offboarded vendor copy items open until verified or explicitly bounded.
- [ ] Re-check policies and holds right before destructive purges execute.
- [ ] Keep evidence ledgers free of unnecessary raw sensitive payloads.

### G. Alerts, Testing, and Incidents

- [ ] Anchor thresholds to risk, classification, and expected growth rather than single byte caps.
- [ ] Fire immediate high alerts on public restricted leaks or unapproved recipients regardless of size.
- [ ] Monitor scanner health to catch telemetry blindness immediately.
- [ ] Constrain suppressions/exceptions by owner, scope, and expiration.
- [ ] Correlate triage against source diffs, units, deployments, and real dataflows.
- [ ] Test positive cases covering valid backups, organic growth, and dual-run migrations.
- [ ] Test negative cases covering orphans, missing TTLs, DLP hits, stale caches, and scanner 403s.
- [ ] Confirm synthetic canaries stay completely absent from metrics, alerts, and logs.
- [ ] Test restore/replay anti-resurrection and per-target erasure evidence.
- [ ] Maintain clear incident runbooks spanning containment, holds, legal, and vendor comms.
- [ ] Disclose **scope, methods, timestamps, known/unknown copies, owners, and next actions** in every report.

## 37. Key Takeaways

**Data copy growth is not merely rising disk consumption; it signals the expanding surface storing and accessing sensitive data across its lifecycle.** A system with a modest primary DB routinely spreads copies across logs, Kafka, materialized views, object versions, backups, Redis, CI artifacts, AI indexes, and external vendors. Unowned copies lacking purpose, expiry, tight access, or verified erasure accumulate hidden risk.

Under **`SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`**, operational practice flows from **inventorying sources and classifications → tracing logical, physical, derived, and historical lineage → assigning purposes, owners, recipients, and retention → collecting safe metadata and unit-clear metrics → separating valid business growth from unauthorized replication → spotting drift, overdue artifacts, and public leaks → triaging, containing, halting sprawl → executing hold- and DR-aware disposition → verifying postconditions across sources, mirrors, caches, backups, and vendors → updating catalogs, evidence, and alert rules**.

Three core rules tie everything together:

1. **Never conflate bytes, copy counts, and exposure.** Measure logical vs. physical stores cleanly, model replication/versions accurately, and prioritize sensitive reachability.
2. **Never turn monitoring into a fresh sensitive copy store.** Keep metric tags, scanner logs, incident tickets, and evidence vaults minimal—raw PII in telemetry breaks data protection.
3. **A missing measurement never proves deletion.** Outages, compression, compaction, TTLs, restores, and vendor blind spots mislead dashboards. Claim only what verified postconditions support, leaving unverified paths transparently marked `UNKNOWN` / `STALE`.

**Reference Guidance:** PostgreSQL system catalogs/statistics and backup/replication docs; Spring Boot, Micrometer, Prometheus, and OpenTelemetry docs; Kafka, CDC, Redis, and cloud object lifecycle guides; OWASP Logging, Authorization, and Data Protection Cheat Sheets; NIST Privacy Framework; data minimization, retention, and incident response standards; vendor-specific export, retention, and AI data-use policies. All SQL, PromQL, Java, YAML, JSON, Mermaid diagrams, thresholds, metrics, IDs, and scenarios herein are **instructional illustrations**—`data_copy_*` metrics are custom concepts requiring dedicated implementation, validation against live schemas/runtimes, trusted sources of truth, contracts, and applicable laws ahead of production rollout.
