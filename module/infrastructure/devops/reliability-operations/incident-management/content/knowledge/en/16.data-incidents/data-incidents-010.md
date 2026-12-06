# Data Reconciliation and Post-Recovery Integrity Verification

A database can boot cleanly after a restore and still be unready to serve: acknowledged transactions may be absent from the recovery point, tables may no longer align, object storage may lack files, events may replay twice, sequences may regress, or caches may retain stale state. Technical checks like checksums, row counts, and replication status are essential, yet each proves only a slice. Before declaring data recovered, the team must establish the **system of record**, **consistency point**, **reconciliation scope**, **business invariants**, and **evidence coverage**.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides post-recovery coordination: classifying good/corrupted/missing/unknown data, cross-checking sources, catching losses/duplicates/version skew, verifying relationships and side effects, designing controlled repairs/replays, organizing Incident Command, communicating, confirming recovery gates, writing blameless postmortems, and improving drills.

> **Principle:** "Restore succeeded" is an infrastructure milestone; **"data is accurate, complete, and trustworthy" is a conclusion that must be proven**. Matching `COUNT`s do not prove two record sets match. Matching checksums do not prove business accuracy if the source was already wrong. Zero lag does not prove no events were skipped. Reconcile across layers and explicitly state what is verified versus still uncertain.

Data, counts, timestamps, SQL, and states here are training examples. No repair, restore, or replay command is pre-authorized. Every data edit, compensating entry, branch merge, transaction replay, or system-of-record change requires data-owner and policy approvals, dry-runs, audits, preconditions, and post-action verification.

## 1. What Questions Does Post-Recovery Reconciliation Answer?

### 1.1. Six Dimensions to Prove

| Dimension | Question | Example Evidence |
|---|---|---|
| **Completeness** | Are all in-scope entities, transactions, events, and files present? | Key-set comparisons, transaction IDs, manifests, event sequences |
| **Accuracy** | Do values match authoritative sources and business rules? | Ledgers, approved sources, business invariants, versions |
| **Consistency** | Do tables, services, and copies satisfy relationships and align in state? | FKs, aggregate checks, cross-system reconciliation |
| **Durability** | Do confirmed writes survive recovery? | Commit evidence, WAL/backup lineage, audits, transaction journals |
| **Uniqueness** | Was a single business intent recorded or executed multiple times? | Idempotency keys, event IDs, unique business references |
| **Freshness** | Did data reach consumers on time per contract? | Source versions, checkpoints, replay watermarks, freshness SLOs |

No single query proves all six dimensions. Define mandatory dimensions per journey—for example, payments require uniqueness, accuracy, and durability; reporting requires completeness, freshness, and cutoff alignment.

### 1.2. Restore and Reconciliation Are Two Stages

```mermaid
flowchart TD
    A["Restore backup / PITR / rebuild"] --> B["Technical validation"]
    B --> C["Lock system of record and consistency point"]
    C --> D["Reconcile key sets, versions, and digests"]
    D --> E["Reconcile business invariants and side effects"]
    E --> F["Classify mismatch, missing, duplicate, unknown"]
    F --> G["Approved repair / replay"]
    G --> H["Re-run validation and verify unaffected scope"]
    H --> I{"Recovery gates passed?"}
    I -->|"No"| F
    I -->|"Yes"| J["Cutover / monitoring / handoff"]
```

Technical validation answers whether the DB is structurally operational. Reconciliation answers whether data matches system and business expectations. Both may overlap partially, yet **never skip data verification gates before opening sensitive traffic**.

## 2. Identifying the System of Record Before Comparing

### 2.1. Not Every Copy Is Authoritative

The system of record may be the verified post-restore transactional DB; an append-only or independent ledger; a completeness-verified event log/outbox; a partner system holding transaction references; a known-good snapshot at a consistency point; or a business workflow approved by data/business owners.

Replicas, caches, search indexes, warehouses, and reports are typically **consumers/projections**; they lag, transform, filter, or aggregate data. Never treat them as the system of record unless explicitly defined by the data contract.

### 2.2. System-of-Record Matrix by Domain

| Data Domain | Candidate Authoritative Source | Secondary Sources to Cross-Check |
|---|---|---|
| **Payments / balances** | Approved ledger or payment transaction record | PSP/acquirer, bank statements, order DB, outboxes |
| **Orders** | Order aggregate/transaction store per lifecycle | Inventory, shipments, payments, customer notifications |
| **Inventory** | Inventory ledger / reservation events | Warehouses, shipments, orders, physical counts |
| **Documents / files** | Object ID/version/hash in storage contract | Metadata DB, upload audits, CDN/indexes |
| **Identity / permissions** | Designated identity/authorization store | Caches, tokens, audits, downstream policy engines |
| **Analytics / reports** | Source transactions + cutoffs/data contracts | Warehouses, ETL, dashboards, materialized views |

One source may be authoritative for one field yet not the entire entity. For instance, a payment provider confirms capture while the internal ledger remains authoritative for accounting postings. **System of record must be defined per field and business event**, not just system name.

### 2.3. When No Independent Source Exists

If only one restored copy remains without external ledgers, events, or backups, you can still check internal consistency, schemas, constraints, and known invariants. However, explicitly state **completeness against pre-incident state cannot be fully proven** without independent evidence. Never inflate confidence simply because zero internal mismatches appeared.

## 3. Picking a Fair Consistency Point for Comparison

### 3.1. Time-Skewed Snapshots Produce False Mismatches

Suppose primary snapshots at 10:05 and replica snapshots at 10:00. An order committed at 10:03 appears only on the primary. `ONLY_ON_PRIMARY` does not necessarily mean lost replica data; the two sets were not taken at the same consistency point.

Before comparing, record recovery point/time and transaction boundaries; WAL/LSN/timeline or log sequences; snapshot IDs and consistency modes; event checkpoints/partition offsets; tenant/shard/partition scope; schema/data contract versions; cutoffs and timezones; and whether writers were frozen/quiesced/fenced or still writing.

### 3.2. Types of Consistency Points

| Type | Use When | Limitations |
|---|---|---|
| **Transaction snapshot** | Comparing tables in one DB under shared snapshot semantics | Snapshots across two independent DBs are not automatically simultaneous |
| **LSN / WAL position** | Physical replication/PITR with compatible lineage | Timeline forks make lone LSNs insufficient |
| **Transaction ID / commit marker** | Verifying a committed transaction set | Requires log/audit mapping and retention |
| **Event offset / watermark** | Streams/CDC per partition | Offsets differ by partition; events may be skipped/transformed |
| **Business cutoff** | End-of-day/hour ledgers and reports | Requires defining timezones, late arrivals, and corrections |
| **Snapshot set / version** | Object stores, search indexes, or multi-volume sets | Must prove atomic/consistent snapshots across components |

### 3.3. When Writes Are Still Active

If writes cannot halt completely, use watermarks, version fences, or tool-supported consistent snapshots to partition data into: predating recovery point; committed post-point yet captured elsewhere; in-flight or uncertain; and generated after the recovery target began serving.

Never compare two freely mutating tables and call every delta corruption. Use a **freeze window or verified snapshotting method**.

## 4. Classifying Reconciliation Outcomes

### 4.1. Seven Outcome Categories

| Category | Definition | Example |
|---|---|---|
| **MATCH** | Matching keys, versions, normalized values, and semantics | Order 101 matches on version and amount |
| **MISSING** | Expected entity absent on one side at the same consistency point | Payment ledger entry exists at source, missing in restored DB |
| **EXTRA** | Entity present on one side yet outside expected set | Projection holds an event canceled per policy |
| **DUPLICATE** | One business identity/event recorded or executed multiple times beyond contract | Double payment capture for one idempotency intent |
| **VALUE MISMATCH** | Same entity with differing values | Amounts, owners, or states disagree |
| **VERSION / ORDER MISMATCH** | Differing versions or event application order | Consumer applied older event after newer one |
| **UNKNOWN / NOT COMPARABLE** | Insufficient evidence or mismatched contracts/points | Skewed snapshots, mismatched hash schemas |

Never merge UNKNOWN into MATCH. Never treat EXTRA as safe to delete immediately: records may be valid post-recovery-point creations needing replay/merge.

### 4.2. Initial Decision Matrix

| Result | Follow-Up Question | Safe Initial Action |
|---|---|---|
| MATCH | Are coverage and invariants sufficient? | Record verified scope |
| MISSING | Was it ACKed? Do independent events/ledgers exist? | Preserve evidence; locate reconstruction source |
| EXTRA | Valid post-cutoff? Any side effects? | Never auto-delete; classify transaction |
| DUPLICATE | Duplicated in DB, events, or external side effects? | Stop further creation; identify canonical identity |
| VALUE MISMATCH | Which conversion/rounding/version rules apply? | Compare field-by-field; never overwrite whole row |
| VERSION MISMATCH | Out-of-order replay or stale writer? | Check sequences, timelines, idempotency |
| UNKNOWN | Which source, snapshot, or telemetry is missing? | Hold unknown state and assign collection owner |

### 4.3. Confidence Levels and Coverage

Every conclusion should state compared scope (tenants, tables, partitions, windows, entity counts); data sources and consistency points; comparison methods (keys, versions, digests, aggregates, business invariants); mismatch counts, unknown counts, and coverage ratios; whether logs were sampled or gapped; verifier and timestamp; and conditions that could invalidate the conclusion.

"100% reconciled" is valid only when denominator, scope, and coverage are defined. Never turn 100% of rows scanned in one table into 100% of the entire system.

## 5. Multi-Layer Reconciliation: From Keys to Business Invariants

### 5.1. Layer 1 — Schema and Data Contracts

Confirm both sides agree on table/column definitions, types and precision; null/default/enum semantics; timezones, currency units, encodings; soft/hard deletes and retention; tenant scope and partitions/shards; key and version mappings; CDC filters/transforms; and fields designed to differ legitimately.

If one store saves cents and another saves decimal units, raw byte hashes will diverge despite equivalent values—use approved canonicalization.

### 5.2. Layer 2 — Key-Set Completeness

Compare primary/business key sets to spot records in source missing at target; records at target missing in source; duplicate keys; null/invalid keys; wrong tenant/key mappings; and orphaned children lacking parents.

Total `COUNT` is insufficient. Two sets can both hold 1,000,000 rows while one misses 500 IDs and carries 500 extras.

### 5.3. Layer 3 — Versions and Transaction Ordering

Compare entity versions or optimistic-lock versions; transaction/commit IDs; event sequences and partition offsets; update timestamps only when semantics and clocks are trustworthy; branch timelines/epochs; and idempotency keys / deduplication records.

Never rely on timestamps as absolute ordering under clock skew or coarse precision. Monotonic versions apply only within the key/aggregate scope they protect.

### 5.4. Layer 4 — Values and Digests

Compare field-level values or digests over normalized data. Canonicalization rules must specify included columns; field order; UTF-8 encoding/normalization; NULL markers; decimal scaling/rounding; timezone/precision; JSON key sorting; soft-delete/version metadata; and hash algorithm and rule version.

Hashes detect differences; they neither guarantee collision immunity nor prove the source itself is right.

### 5.5. Layer 5 — Business Invariants

Examples: ledger debits/credits balance per accounting rules; total payment captures minus refunds align with payment status; shipped orders have valid shipment references; reservations do not exceed available stock per policy; one idempotency key never yields multiple payment captures; tenant A holds no records pointing to tenant B owners; file metadata points to existing objects/versions; and event sequences obey causal order.

Invariants must be defined by **data/business owners**, never guessed from technical queries.

## 6. Reconciling Relationships Between Databases and Dependent Systems

### 6.1. Cross-System Consistency Map

```mermaid
flowchart LR
    O["Order DB"] --> P["Payment ledger/provider"]
    O --> I["Inventory / reservation"]
    O --> S["Shipment / fulfillment"]
    O --> E["Outbox / event stream"]
    E --> C["CDC / consumer"]
    C --> X["Search / analytics"]
    F["Object storage"] <--> M["File metadata DB"]
    ID["Identity / authorization"] --> O
```

A DB restore can look internally consistent yet conflict with external systems. For instance, a payment provider captured funds while the DB reverted before capture; or metadata rows exist after objects were deleted.

### 6.2. Critical Reconciliation Pairs

| System Pair | Reconciliation Keys | Invariant |
|---|---|---|
| Order ↔ Payment | order ID, payment intent, provider reference | No duplicate captures/refunds; matching states |
| Order ↔ Inventory | order line, SKU, reservation ID | Reservations/shipments align with order lifecycle |
| DB metadata ↔ Object store | object ID, version, hash, size | Every active metadata row points to the right object |
| DB ↔ Outbox / CDC | transaction ID, event ID, sequence | Every publish-required change has its contract event |
| Queue ↔ Consumer sink | partition/offset, event ID, entity version | No skipped, duplicated, or out-of-order applies |
| Identity ↔ Cache / tokens | subject, policy version, revocation ID | Revoked permissions stay unusable |
| Ledger ↔ Bank / provider | transaction reference, settlement batch | Amounts and settlement statuses align |

### 6.3. Eventual Consistency Needs Cutoffs and Watermarks

A consumer lagging by 2 minutes is not automatically corrupted. Check freshness objectives; processed watermarks; lagging partitions; failed/DLQ events and retry behavior; consumer filters/transforms; and whether the sink snapshot matches the source cutoff.

Do not declare mismatch while consumers sit inside valid eventual-consistency windows. If events were skipped or breached freshness SLOs, record the violation explicitly.

## 7. PostgreSQL: Read-Only Queries to Detect Mismatches

Examples use read-only SQL in authorized reconciliation environments with assumed table/column names. Queries can strain large tables—scope by tenant/partition, use indexes/limits, and run against approved snapshots/replicas. Never run heavy scans on overloaded production primaries.

### 7.1. Finding Keys Present in Source Yet Missing at Target

Assuming two snapshots loaded into an isolated reconciliation environment at the same consistency point:

```sql
SELECT s.entity_id
FROM source_snapshot AS s
LEFT JOIN restored_snapshot AS r
  ON r.entity_id = s.entity_id
WHERE r.entity_id IS NULL
ORDER BY s.entity_id
LIMIT 100;
```

This returns a sample list only. Verify key uniqueness/non-nullability, tenant scope, filters, snapshot times, and total mismatch count. If the target holds valid post-snapshot records, this check alone cannot prove loss.

### 7.2. Finding Keys Present at Target Yet Absent in Source

```sql
SELECT r.entity_id
FROM restored_snapshot AS r
LEFT JOIN source_snapshot AS s
  ON s.entity_id = r.entity_id
WHERE s.entity_id IS NULL
ORDER BY r.entity_id
LIMIT 100;
```

`EXTRA` records may be valid post-recovery-point events, writes on a newer branch, or duplicates. Never auto-delete.

### 7.3. Comparing Versions and Digests

```sql
SELECT
    s.entity_id,
    s.entity_version AS source_version,
    r.entity_version AS restored_version,
    s.value_digest AS source_digest,
    r.value_digest AS restored_digest
FROM source_snapshot AS s
JOIN restored_snapshot AS r
  ON r.entity_id = s.entity_id
WHERE s.entity_version IS DISTINCT FROM r.entity_version
   OR s.value_digest IS DISTINCT FROM r.value_digest
ORDER BY s.entity_id
LIMIT 100;
```

Digests must share identical algorithms, canonicalization versions, and field scopes. Differing schemas or contracts create false positives under raw digest comparison.

### 7.4. Checking Duplicates by Business Key

```sql
SELECT
    tenant_id,
    idempotency_key,
    COUNT(*) AS record_count
FROM payment_intents_snapshot
GROUP BY tenant_id, idempotency_key
HAVING COUNT(*) > 1
ORDER BY record_count DESC
LIMIT 100;
```

Duplicate keys may be bugs, yet check semantics: systems can store multiple attempts per intent while allowing only one successful capture. Cross-check ledgers, providers, and business contracts.

### 7.5. Checking Orphaned Relationships

```sql
SELECT
    child.order_id,
    COUNT(*) AS orphan_rows
FROM order_lines_snapshot AS child
LEFT JOIN orders_snapshot AS parent
  ON parent.order_id = child.order_id
WHERE parent.order_id IS NULL
GROUP BY child.order_id
ORDER BY orphan_rows DESC
LIMIT 100;
```

Valid only within matching tenant/scope and consistency points where the relationship strictly mandates a parent. Soft-deletes, archival, or partitioning can alter interpretation.

### 7.6. Summarizing Counts and Aggregates as Screening Signals

```sql
SELECT
    tenant_id,
    COUNT(*) AS row_count,
    SUM(amount_minor_units) AS total_minor_units,
    MIN(created_at) AS earliest_created_at,
    MAX(created_at) AS latest_created_at
FROM orders_snapshot
GROUP BY tenant_id
ORDER BY tenant_id;
```

Aggregates surface anomalies fast, yet matching totals never prove individual entities match. `SUM` skips NULLs; money needs explicit units, currencies, statuses, and cutoffs. Use partitions/buckets and approved query plans on large tables.

## 8. Designing Bucketed Digest Checks

### 8.1. Why Bucket?

Across billions of entities, row-by-row comparisons or exporting every key is costly and exposes data. Splitting by tenant, partition, key range, or hash bucket pinpoints mismatched regions for deep dives.

Workflow: select a stable partitioning key using identical rules on both sides; lock consistency points and schema/data contracts; compute row counts, key bounds, version watermarks, and bucket digests; compare bucket summaries; expand key-level checks inside small scopes; compare fields and business invariants for mismatches; and log algorithms, versions, timestamps, and coverage.

### 8.2. Digests Require Canonicalization

For example, an order digest includes `tenant_id`, `order_id`, `entity_version`, `currency`, `amount_minor_units`, `order_status`, and `deleted_at`. Before hashing, normalize field order, UTF-8 encoding, NULL markers, decimal formatting, timezones, and JSON serialization. Exclude volatile fields like `last_seen_at` if contracts permit divergence.

### 8.3. Collisions and False Positives

Short hashes, unstable serialization, or wrong field scopes can mask discrepancies or create false mismatches. Pick sound algorithms, version canonicalization rules, and treat digests as **screening evidence**. For critical records, verify fields, ledgers, and invariants directly.

## 9. Reconciling ACKed Transactions and Uncertain States

### 9.1. Four Transaction Groups

| Group | Description | Handling |
|---|---|---|
| **Confirmed committed** | Evidence from commits/ledgers/providers | Must exist or follow approved recovery plan |
| **Confirmed failed before commit** | Evidence request rejected/rolled back | Do not replay as successful |
| **Uncertain** | Client timeout/reset, missing response, or incomplete audit | Reconcile transaction/idempotency/provider before retrying |
| **Reconstructed** | Rebuilt from events/ledgers/partners | Check ordering, idempotency, and side effects |

Client timeouts do not prove failure. Server 500s post-commit do not prove rollback. Always check **transaction references and source evidence**.

### 9.2. Idempotency and Deduplication

Idempotency keys must bind to stable business intents; scope by tenant/client/operation per contract; retain states and outcomes past retry windows; handle duplicate events properly in consumers; never reuse keys across distinct intents; and inspect external provider side effects before replaying.

Bad deduplication can also drop valid transactions if distinct requests share a key. Merge by key only when business identity rules are clear.

### 9.3. Reconciling External Side Effects

Databases cannot roll back payment captures, emails, shipments, file uploads, webhooks, or granted entitlements. For each type, locate external transaction IDs; compare current and historical states; identify which actions occurred vs. remain pending; choose replay, reversal, compensation, or no-op; secure business owner approval; and audit plus re-reconcile afterward.

Never build one "replay everything" script for all side effects.

## 10. Post-Restore Reconciliation with CDC, Queues, and Replicas

### 10.1. Consumer Checkpoints Do Not Prove Completeness

A drained queue may still contain skipped or dead-lettered events. An advancing checkpoint does not guarantee sink application succeeded. Inspect event IDs/sequences and source transactions; partition offsets and consumer checkpoints; DLQs/retry logs and schema errors; sink apply results and entity versions; ordering and duplicates; initial load snapshots and watermarks; and freshness SLOs plus user read paths.

### 10.2. Comparing Source, Outbox, and Sink

When using DB outboxes and event brokers, verify which DB transactions required events; whether outbox rows exist and their publish state; whether event IDs sit in brokers/archives; whether consumers applied them cleanly; whether sinks hold the right entity versions; and whether retries caused duplicate side effects.

Events published before the DB restored to an earlier point create sinks holding events absent from the source DB. Designate the system of record and replay/compensate per contract.

### 10.3. Replicas and Read Models

For physical replicas, verify timelines/LSNs and replay points before snapshot checks. For logical replication, check publications, filters, and schema mappings. For search/caches/warehouses, rebuild projections from the system of record with clear watermarks if needed. **Zero lag never replaces key-set and invariant reconciliation.**

## 11. Selecting Repair Strategies: Fixing Right Without Harming Clean Data

### 11.1. Four Approaches

| Approach | Fits When | Safety Gates |
|---|---|---|
| **No-op / monitor** | Differences explained by eventual consistency / data contracts | Clear consistency point and owner confirmation |
| **Replay / rebuild** | Complete source events, ordering, and idempotency exist | Dry-runs, checkpoints, batch limits, duplicate guards |
| **Selective repair** | Exact bad keys/fields and authoritative source known | Allowlists, version preconditions, audits, dry-run diffs |
| **Re-restore** | Current source/target untrustworthy or pervasive corruption | New recovery point, backup chain, RPO approval, isolation |

Never choose repair methods purely by mismatched row counts. One mismatch in a ledger outweighs millions of rebuildable cache rows.

### 11.2. Selective Repair Workflow

1. Define affected IDs, tenants, fields, and versions.
2. Identify authoritative values and evidence sources.
3. Freeze an immutable owner-approved allowlist.
4. Check preconditions: current rows still match classified versions without newer updates.
5. Generate dry-run diffs: before/after, row counts, side effects.
6. Test on a recovery clone/staging copy with matching data.
7. Approve execution and cap concurrency/batches.
8. Log audits, actors, timestamps, and request/transaction IDs.
9. Re-run key/version/invariant checks.
10. Verify records outside the allowlist stayed untouched.

If preconditions fail, **halt and reclassify**—never force updates.

### 11.3. Why Avoid Broad `UPDATE` Predicates?

Predicates like `status = 'PENDING'` can catch valid transactions created post-recovery. Live tables mutate between scans and updates. Enforce version guards, transaction boundaries, tenant scopes, and data-owner-approved concurrency controls.

### 11.4. When Is Rebuilding Projections Safer Than Row Fixes?

When source transactions/ledgers are accurate, search indexes or materialized views can rebuild cleanly with clear watermarks. Weigh source load, event ordering, duplicates, side effects, and staleness windows. Rebuilding projections **must never resend payments or emails** if consumers trigger external side effects.

## 12. PostgreSQL: Read-Only Integrity and Constraint Checks

Sample queries read catalogs or authorized snapshots only. Versions, roles, and schemas vary. Scope queries on large tables with indexes and resource caps—never scan overloaded production primaries.

### 12.1. Checking Constraint Validation State

```sql
SELECT
    conname AS constraint_name,
    contype AS constraint_type,
    convalidated AS is_validated
FROM pg_constraint
WHERE conrelid = to_regclass(:qualified_table)
ORDER BY conname;
```

DBAs must interpret `convalidated=false` by constraint type and creation method; never assume new writes go unchecked or that the constraint is inactive.

### 12.2. Checking Index Validity

```sql
SELECT
    indexrelid::regclass AS index_name,
    indisvalid AS is_valid,
    indisready AS is_ready
FROM pg_index
WHERE indrelid = to_regclass(:qualified_table)
ORDER BY index_name;
```

Invalid indexes affect query plans and uniqueness depending on state. Never drop/rebuild without checking dependencies and write impact.

### 12.3. Checking Key Duplicates

```sql
SELECT
    tenant_id,
    business_key,
    COUNT(*) AS duplicate_count
FROM recovery_snapshot
GROUP BY tenant_id, business_key
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC
LIMIT 100;
```

Assumes business keys must be unique per data contract. If tables store version histories or multi-attempts, duplicate column values may be expected.

### 12.4. Checking Relational Orphans

```sql
SELECT
    c.parent_id,
    COUNT(*) AS orphan_count
FROM child_snapshot AS c
LEFT JOIN parent_snapshot AS p
  ON p.parent_id = c.parent_id
WHERE p.parent_id IS NULL
GROUP BY c.parent_id
ORDER BY orphan_count DESC
LIMIT 100;
```

Account for soft-deletes, archival, partition scope, and tenant keys. Proper joins often require `tenant_id`, not IDs alone.

### 12.5. Scoped Bucket Counts

```sql
SELECT
    tenant_id,
    date_trunc('day', created_at) AS day_bucket,
    COUNT(*) AS rows_in_bucket,
    SUM(amount_minor_units) AS amount_total
FROM recovery_snapshot
WHERE created_at >= :window_start
  AND created_at < :window_end
GROUP BY tenant_id, date_trunc('day', created_at)
ORDER BY tenant_id, day_bucket;
```

This is a screening signal; incorporate currencies, statuses, timezones, and cutoffs per contract. Never sum across differing currencies or ignore refunds/cancellations.

## 13. Defining Scope and Confidence Post-Reconciliation

### 13.1. Coverage Map

Document by tenant/customer segment; database/schema/table/partition; time window and recovery point; transaction/event type; replica/region/consumer; object/file/version; business invariant; and evidence source plus telemetry freshness.

Reporting "scanned 98%" must state 98% of what denominator and where the unchecked 2% lies.

### 13.2. Confidence Levels

| Level | Illustrative Criteria |
|---|---|
| **High** | Clear system of record, matching consistency point, full key/version coverage, independent invariants pass |
| **Medium** | Core scope checked, yet secondary consumers or datasets lack full evidence |
| **Low** | Unclear system of record, skewed snapshots, missing audits, or stale telemetry |
| **Unknown** | No reliable basis to conclude |

Confidence applies **per scope**, not necessarily one rating for the whole incident. You can have high confidence for the order DB alongside low confidence for external payment settlements.

### 13.3. Never Mask Unknowns with Averages

If 99.9% of records match while the remaining 0.1% are high-value payments, overall conclusions cannot simply say "99.9% OK." Stratify reports by **materiality and consequence**, alongside counts.

## 14. Incident Command During Reconciliation

### 14.1. Roles

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Severity, scope, priorities, cadence, recovery gate transitions |
| **Recovery / DBA Lead** | Recovery points, backup lineage, DB states, snapshots, technical validation |
| **Data Reconciliation Lead** | System of record, keys/versions/digests, mismatch classification, coverage |
| **Business / Data Owner** | Invariants, business sources, conflict rules, repair approvals |
| **Application / Integration Owner** | Idempotency, outboxes/CDC, queues, caches, downstream side effects |
| **Security / Privacy Owner** | Tenant isolation, access, sensitive data, audits, disclosures |
| **Impact / Observability Lead** | SLIs, sample coverage, telemetry freshness, user journeys |
| **Communications / Scribe** | Decision log, knowns/unknowns, stakeholder updates, handoffs |

Small teams combine roles, yet proposers, approvers, and verifiers for repairs on critical data should remain traceably distinct.

### 14.2. Bridge Decisions

The IC needs visibility into verified vs. unverified scope; whether mismatches reflect expected lag or correctness defects; whether ACKed transactions, payments, or side effects are involved; whether repairs/replays alter sources or risk duplicates; who approves and who holds execution access; stop/rollback/post-check criteria; and current comms plus next review time.

Never let teams run parallel repair scripts on the same dataset without a single reconciliation owner.

## 15. Communicating When Data Accuracy Is Not Yet Confirmed

### 15.1. Evidence-Based Phrasing

| Avoid Saying | Say Instead |
|---|---|
| "Restore done so data is safe" | "Database restored; key/version and ACKed-transaction reconciliation continues" |
| "Two tables have matching COUNTs so we're good" | "Counts match; checking key sets, values, and business invariants" |
| "Zero lag so CDC is accurate" | "Checkpoints hit watermark; inspecting skipped events, duplicates, and sink state" |
| "Saw no mismatches so zero errors" | "No mismatches in checked scope; uncovered portions listed separately" |
| "100% repaired" | "Approved ID set repaired and verified; remaining scope under monitoring" |
| "Payment provider matches so ledger is right" | "Provider status reconciled; internal ledger and business records confirming per contract" |

### 15.2. Internal Update Template

> **15:10 ICT — INC-DATA-RECON-EXAMPLE — Post-Restore Validation in Progress**
>
> **Confirmed:** Recovery target passed technical validation. Source and target snapshots locked at matching consistency point up to 14:50 ICT. Priority-tenant order key-set comparison complete.
>
> **Findings:** 12 missing orders on target, 3 entity version mismatches, and 2 payment intents needing provider reconciliation. No conclusion yet on data outside this scope.
>
> **Actions:** Data owner verifying authoritative values and repair allowlist; app owner checking retries/idempotency; integration owner reconciling outbox/consumers; IC holding traffic expansion gate.
>
> **Confidence:** Medium for checked order set; Low for settlements and object storage awaiting evidence.
>
> **Next update:** Post selective-repair dry-run, business invariant checks, and out-of-allowlist audit.

Customer notices must clarify which features/data remain under verification, business-approved user guidance, and next update time. Never post PII, raw transaction IDs, or sensitive mismatch details in broad channels.

## 16. Reconciliation Records and Runbooks

### 16.1. Illustrative Incident Record YAML

Learning template—not a production schema:

```yaml
incident_id: INC-DATA-RECON-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: validating

recovery:
  source_of_truth: "Order transaction store"
  recovery_point: "14:50 ICT"
  consistency_point_verified: true
  backup_chain_verified: true
  restore_technical_validation: pass

scope:
  tenants_in_scope: "Priority tenant group"
  tables_and_partitions: "Orders, order_lines, payments"
  time_window: "14:00-15:00 ICT"
  total_expected_entities: "Defined per snapshot manifest"
  compared_entities: "Measuring"
  coverage: "System-wide scope not yet concluded"

reconciliation:
  method: key_set_version_digest_invariants
  canonicalization_version: "v2"
  missing_count: 12
  extra_count: unknown
  duplicate_count: unknown
  value_mismatch_count: 3
  unknown_count: "Classifying"
  external_side_effects: under_review
  confidence_by_domain:
    orders: medium
    payments: low
    object_storage: unknown

repair:
  approved_allowlist_reference: pending
  dry_run_reference: pending
  version_precondition: required
  idempotency_verified: pending
  repair_authorized: false
  post_repair_validation: pending

response:
  incident_commander: ic-oncall
  recovery_lead: dba-oncall
  reconciliation_lead: data-oncall
  business_owner: orders-owner
  communications_owner: comms-oncall

recovery_gates:
  key_set_complete: pending
  business_invariants_pass: pending
  acknowledged_transactions_reconciled: pending
  cdc_and_downstream_pass: pending
  unaffected_scope_unchanged: pending
  user_journeys_pass: pending
```

Use `unknown`/`pending` whenever evidence is absent rather than `0` or `false`. Real records need timezone-aware timestamps, evidence IDs, access controls, approvers, and exact scope.

### 16.2. Reconciliation and Repair-Gate Pseudocode

```text
scope = define_tenants_tables_partitions_and_time_window()
source = identify_authoritative_business_source()
point = establish_comparable_consistency_point(source, restored_target)

if not point.is_comparable:
    classify_results_as_not_comparable()
    collect_missing_snapshot_or_watermark_evidence()
else:
    compare_schema_contract_and_key_sets()
    compare_entity_versions_and_canonical_digests()
    validate_business_invariants_and_external_effects()
    classify_match_missing_extra_duplicate_mismatch_unknown()

if repair_is_needed:
    build_approved_allowlist()
    verify_version_preconditions_and_idempotency()
    run_dry_run_on_isolated_target()
    obtain_data_owner_and_required_approvals()
    execute_scoped_repair_with_audit()
    rerun_all_relevant_reconciliation_checks()

verify_unaffected_scope_and_downstream_consumers()
record_coverage_confidence_unknowns_and_residual_owners()
open_traffic_only_after_required_recovery_gates_pass()
```

This pseudocode runs no SQL/DML, grants no approvals, and never replaces data-repair runbooks.

## 17. Post-Recovery Integrity Verification Gates

### 17.1. Recovery Gates

| Gate | Minimum Evidence | Insufficient |
|---|---|---|
| **G1 — Source / point** | Clear system of record, recovery point, snapshot consistency, and scope | Only a backup ID |
| **G2 — Completeness** | Key-set/transaction/event coverage and missing/extra classified | Matching `COUNT`s |
| **G3 — Accuracy** | Versions, fields/digests, and canonicalization checked | Hashes with mismatched rules |
| **G4 — Business invariants** | Ledgers, balances, orders, inventory, tenants, and relationships pass | Healthy DB process |
| **G5 — Uniqueness / ordering** | Duplicates, idempotency, sequences, and event ordering verified | Queue backlog at 0 |
| **G6 — Cross-system** | Payments, objects, outboxes/CDC, search/caches/partners reconciled per contract | Single DB matching |
| **G7 — Repair safety** | Allowlists, version guards, approvals, audits, dry-runs, post-checks | Script exited with code 0 |
| **G8 — User outcomes** | Read/write journeys accurate, fresh, and properly authorized | API returns 200 |
| **G9 — Coverage / handoff** | Unknowns/residuals have owners, deadlines, confidence levels, and triggers | Unchecked areas ignored |

### 17.2. Downgrading and Closing Incidents

- Keep investigating/mitigating while material mismatches, uncertain commits, or unclear systems of record remain.
- Transition to monitoring once priority journeys are right and residuals have owners, re-escalation triggers, and policy sign-off.
- Mark resolved only when mandatory recovery gates pass or residual risks are formally accepted.
- Retain peak severity and impact history per policy.
- State coverage and confidence per domain rather than one blanket global claim.

### 17.3. Re-Escalation Triggers

New mismatches surface as consumers catch up; duplicate payments/orders or side effects; post-repair invariant failures; CDC/DLQ reveals skipped events; object metadata/hash mismatches; old writers or alternate branches keep updating; version preconditions fail during repair; telemetry or snapshots lose comparability; or data issues surface outside initial scope.

## 18. Drills and Blameless Postmortems

### 18.1. Six Tabletop Drills

**Exercise A — Matching COUNTs Yet Differing Key Sets.** Two snapshots both show 1 million rows; one lacks 100 IDs and carries 100 extras. Detect via key-set checks and report coverage.

**Exercise B — Time-Skewed Snapshots.** Primary snapshots 5 minutes newer than replica while writes continue. Establish consistency points and classify `not comparable` rather than corruption.

**Exercise C — DB Restored Yet Payment Provider Captured.** Reconcile intents/references/ledgers, resolve uncertain commits, and prevent double captures.

**Exercise D — CDC Checkpoint Advances While Sink Misses Events.** Inspect DLQs, skip policies, event IDs, and entity versions; design idempotent replays.

**Exercise E — Selective Repair Meets Newer Update.** Allowlist approved, yet a row version changed post-dry-run. Halt, avoid overwriting, and reclassify.

**Exercise F — Digest Mismatch from Canonicalization.** Two systems differ on JSON key order, decimal scale, or timezones. Prove false positive, align contracts, and retain evidence.

### 18.2. Postmortem Questions

- Was the recovery point picked prior to corruption with a clear system of record?
- Were equivalent consistency points defined per system and partition?
- Why were `COUNT`s or raw hashes used instead of keys, versions, and invariants?
- Did business invariants have owners and versioned contracts?
- Was coverage tracked across ACKed transactions, events/DLQs, payments/objects, and tenant isolation?
- Were digests/canonicalization rules versioned and tested?
- Did repairs enforce allowlists, dry-runs, version preconditions, idempotency, and audits?
- Were duplicate external side effects detectable?
- Were users told "recovered" before validation finished?
- Did unknown/residual items receive owners, deadlines, and re-escalation triggers?
- Could runbooks run in isolation on representative data?
- Did reconciliation tools protect PII and cap production load?

Action items need **owners, deadlines, and acceptance criteria**: data contract registries, invariant catalogs, reconciliation automation, event audit coverage, idempotency tests, backup/PITR drills, cross-system snapshots, dry-run/version-guarded repair tooling, coverage/confidence dashboards, and periodic tabletops. Focus on fixing systems and processes, never blaming individuals.

## 19. Reconciliation and Integrity Verification Checklist

- [ ] Identified **system of record** per domain/field/event—never defaulted to replicas or newest backups.
- [ ] Locked **recovery point, consistency point, snapshots, timelines/watermarks, and timezones**.
- [ ] Defined scope across **tenants, tables, partitions, windows, events, and objects**.
- [ ] Verified data contracts: schemas, units, NULL/defaults, timezones, deletes, and transforms.
- [ ] Compared **key sets** for missing/extra/duplicates rather than `COUNT` alone.
- [ ] Compared **entity versions, transaction IDs, event sequences, and idempotency keys**.
- [ ] Used digests with matching **canonicalization, versions, and field scopes**.
- [ ] Checked business invariants, foreign relationships, ledgers/balances, and tenant isolation.
- [ ] Reconciled cross-system: payments, inventory, object stores, outboxes/CDC, queues, caches, search, and partners.
- [ ] Distinguished **MATCH, MISSING, EXTRA, DUPLICATE, VALUE MISMATCH, VERSION MISMATCH, UNKNOWN**.
- [ ] Recorded **coverage, confidence, and telemetry freshness** per domain.
- [ ] Never labeled unknown as match or unchecked records as verified good.
- [ ] Reconciled ACKed/uncertain transactions before retrying or replaying.
- [ ] Repairs use good sources, allowlists, version preconditions, dry-runs, idempotency, approvals, and audits.
- [ ] Re-ran validation post-repair and confirmed out-of-allowlist data stayed untouched.
- [ ] Checked CDC/replicas for DLQs, skipped events, ordering, sink applies, and freshness SLOs.
- [ ] Assigned owners for external side-effect reversals, compensations, or replays.
- [ ] Recovery gates verified by owners; user journeys and correctness tested end-to-end.
- [ ] Communications state verified scope and unknowns without overclaiming beyond evidence.
- [ ] Residual work has owners/deadlines/triggers; postmortems and tabletops yield owned improvements.

**Remember:** Post-recovery reconciliation is never one count or one checksum. Lock the **system of record and consistency point**, compare keys/versions/digests, check business invariants and dependent systems, classify every mismatch with confidence levels, and perform bounded repairs followed by re-verification. Only when **data is accurate, complete, free of out-of-contract duplicates, and user journeys pass** can the team declare integrity restored.
