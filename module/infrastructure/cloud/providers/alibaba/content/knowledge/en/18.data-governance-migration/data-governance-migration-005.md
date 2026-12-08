# Reconciling Record Counts and Data Integrity on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners study how to build, secure, and operate applications on Alibaba Cloud: accounts/RAM, VPC, ECS, OSS, RDS, containers/serverless, events, monitoring, and cost. This lesson in the **Data Governance and Migration** chapter teaches how to prove that a **data migration/synchronization** moved the **exact record set, exact values, and valid business invariants** to the target system—rather than trusting a “migration succeeded” status message.

Running scenario: an online learning platform built with Spring Boot and **MySQL** stores students, courses, orders, and enrollments; it needs to migrate from self-managed MySQL on ECS to **ApsaraDB RDS for MySQL**, or to another version/Region. **Alibaba Cloud Data Transmission Service (DTS)** copies initial data and incremental mutations; engineers must verify correctness before pointing APIs at the target DB.

Suppose the source `orders` table holds **1,000,000 rows** and the destination holds **1,000,000 rows**. That **is not proof** the datasets match: there may be **10 missing orders offset by 10 extra orders**, or every key matches while **`amount`/`status` differs**. A trustworthy reconciliation must answer at least four questions: **were both sides compared across the same scope and point in time; do the key sets match; do the column values match; and do relationships and business invariants hold?**

> **Lesson scope:** MySQL commands are strictly for **authorized lab databases** or staging copies. Never run full-table `COUNT(*)`, `CHECKSUM TABLE`, `DELETE`, `UPDATE`, or schema changes casually in production. Migration verification consumes CPU/IOPS/network on **both source and destination**; 2026 DTS docs advise running off-peak with rate limits.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **row count**, **key-set equality**, **column-value equality**, **schema consistency**, and **business integrity**.
2. Explain why checking continuously mutating data creates **false discrepancies** unless source and destination align on the same **logical cut/snapshot/checkpoint**.
3. Choose among **DTS Full Data Verification, Incremental Data Verification, and Schema Verification** matching the configured migration/synchronization mode.
4. State exact DTS limits: PK/unique-less tables, sampling, destination-only writes, filtered objects, `Completed` tasks, multi-table merging, read load, and billing.
5. Use MySQL queries to compare **`COUNT(*)`**, partition/status sums, **PK sets**, and **NULL-safe column values**.
6. Design reconciliation using **primary-key chunking** and **hash canonicalization** for large tables, understanding collision/sampling trade-offs.
7. Detect missing/extra/mismatched records and **business rule violations** like orphan orders, duplicate business keys, or mismatched transaction totals.
8. Inspect **schema/charset/collation/timezone/DECIMAL/JSON/DDL** during homogeneous or heterogeneous migrations.
9. Build a **cutover gate** with evidence, tolerance thresholds, CDC latency checks, write freezes, rollback plans, and approval ownership.
10. Produce an audit report recording **source, destination, scope, checkpoint, metrics, results, and sign-off** without leaking sensitive data.
11. Complete a MySQL reconciliation lab featuring **equal row counts yet corrupted data**, repair it, and re-verify.
12. Evaluate **DataWorks Data Comparison** or **Cloud Migration Hub Data Verification** when requirements/sources fall outside DTS.

## 2. Definition: “Integrity” Requires Layered Evidence

### 2.1. Verification Tier Matrix

| Tier | Question | Tool / Evidence | What It **Does Not Prove** |
| --- | --- | --- | --- |
| **L0 — Job status** | Did the DTS task transfer data without errors? | Task status, full/incremental progress | All records and values are accurate |
| **L1 — Record count** | Do row counts match across the object set? | `COUNT(*)`; DTS row-count mode | Zero offsetting missing/extra rows; value equality |
| **L2 — Key-set** | Does every source PK exist at target with zero extra keys? | Anti-join, sort-merge compare, keyed diff | Non-key fields match |
| **L3 — Row values** | Do defined columns per PK match? | Null-safe compare, per-row hash/chunk diff, DTS field sampling | All business rules, if rules aren't explicitly checked |
| **L4 — Schema** | Are types, nullability, defaults, indexes/constraints right? | DTS Schema Verification, `SHOW CREATE TABLE`/metadata diff | Row contents or app behavior |
| **L5 — Referential/business** | Are totals, balances, FKs, uniqueness, and states valid? | Business invariants, integration tests | Correctness if business rules are misdefined |
| **L6 — Ongoing consistency** | Do post-full-load mutations stay synced? | DTS incremental checks, checkpoints, CDC lag, reconciliation | Uncoordinated edits written only on destination |

Layers **do not replace one another**. Minimum baseline for transactional migrations: **L1 + L2/L3 + L4 + L5 + L6 monitoring**. Sampling checks spot broad errors quickly, yet **never prove equality for unsampled rows**.

### 2.2. “Same Scope” Must Be Explicit

Before running any math, write a **scope contract**:

| Scope Element | Example | If Missing |
| --- | --- | --- |
| Source | `ecs-mysql-prod`/`learning.orders` | Unclear which dataset is authoritative |
| Destination | `rds-mysql-new`/`learning.orders` | Risk of reading wrong replica, DB, or Region |
| Table mapping | `orders` → `orders_new`, list of compared columns | Compare wrong objects or miss mapped fields |
| Filter | `tenant_id IN (...)`, `created_at < cutoff` | Compare unequal row subsets and misreport failures |
| Logical cut | Binlog file/position or matching GTID/checkpoint | Source and target reflect different times |
| Key | `order_id` (PK) or recognized unique business key | Cannot match records deterministically |
| Normalization | UTC, numeric scale, collation, JSON, NULL/empty | False positives or missed bugs |
| Tolerance | 0 mismatches for payments; sampling policy for telemetry | No objective acceptance criteria |
| Run ID | `mig-2026-11-29-01` | Cannot audit or re-run identically |
| Owner | DBA, app owner, security, release lead | No accountable sign-off |

**Same wall-clock minute** does not mean **same logical snapshot**: two separate DB connections face replication lag, transaction isolation, long transactions, and clock drift. Reconciliation is meaningful only when source and destination reflect **the exact same committed change set** or when **writes are frozen** and DTS catches up.

### 2.3. Three Mismatch Categories

- **Missing at destination:** PK exists in source, absent at destination; caused by missed initial load, CDC lag, mapping/filter rules, or apply failures.
- **Unexpected/extra at destination:** PK exists only at destination; caused by dual writes, switched app endpoints, manual edits, replays, or mismatched scopes.
- **Value mismatch:** PK exists on both sides yet `status`, `amount`, `updated_at`, or other fields differ; caused by transforms, charset/precision/timezone drift, or out-of-order events.

**Mathematically**, given PK sets `S` and `D`:

\[
\text{missing}=|S\setminus D|,\qquad
\text{extra}=|D\setminus S|,\qquad
\text{keyMismatch}=|S\triangle D|.
\]

`|S| = |D|` **does not imply** `S = D`; e.g., `S = {101, 102, 103}` and `D = {101, 102, 999}` both have 3 rows while differing by 1 key.

### 2.4. Why Hashes and Counts Are Only Tools?

Two tables with equal counts can hold different rows. Two tables with equal `SUM(amount)` can mask offsetting errors. A weak **aggregate hash** (XOR or sum of hashes) can collide under permutations, duplicates, or hash collisions. **Per-PK/chunk hashes** over canonical serialization detect discrepancies far more reliably, yet mismatches still require drilling down to individual PKs and fields. Accounting data requires **business invariant reconciliation**, not just digests.

## 3. Alibaba Cloud Context: DTS, DataWorks, and Cloud Migration Hub

### 3.1. What Does DTS Do During Migration?

~~~mermaid
flowchart TB
  SRC["Source MySQL: ECS / self-managed"] --> FULL["DTS full migration / snapshot"]
  SRC --> CDC["DTS incremental: binlog/CDC"]
  FULL --> DST["Target ApsaraDB RDS MySQL"]
  CDC --> DST
  SRC --> V["Data Verification"]
  DST --> V
  V --> C["Full count / row-field sampling"]
  V --> SC["Schema Verification"]
  V --> IV["Incremental DML verification"]
  C --> REPORT["Reports + alerts + manual reconciliation"]
  SC --> REPORT
  IV --> REPORT
  REPORT --> GATE{"Cutover gate passed?"}
  GATE -->|"Passed"| SW["Freeze writes, final compare, switch app"]
  GATE -->|"Failed"| REPAIR["Investigate scope/latency and repair with approval"]
  REPAIR --> V
~~~

**Data Transmission Service (DTS)** typically migrates via **schema → full → incremental** depending on task settings. Per DTS docs, running a **full migration first and creating a separate incremental migration afterward** risks missing changes occurring **between the two stages**. For minimal-downtime migration, configure schema/full/incremental together from the outset with full privileges and binlog/WAL settings.

### 3.2. Three Data Verification Modes (DTS 2026)

| DTS Mode | What It Compares | Best For | Key Limitation |
| --- | --- | --- | --- |
| **Full Data Verification** | Full dataset in scope; **row count** or **row sampling full-field** | Post-full-load checks, backfills | Row-count ignores fields; sampling skips unsampled rows |
| **Incremental Data Verification** | Rows mutated inside the incremental DML stream | Ongoing CDC checks after catch-up | **Does not** automatically detect manual destination-only edits |
| **Schema Verification** | Matching DB/table/column structures | Pre/early cutover and post-schema migration | Checks no row data; hidden columns/column order can trigger warnings |

In **Configure data verification**, DTS specifies:

- **Full field validation by row sampling:** choose **10–100%**; small datasets may be checked at **100%** regardless of setting; billed by verified data volume.
- **Verify based on the number of table rows:** compares counts only, **checking zero column values**; pricing docs mark this mode **free**.
- **Full calibration reference:** `Default` uses **source + destination union**, `Source` benchmarks against source (ignoring extra destination rows), `Destination` benchmarks against destination (ignoring source-only rows).
- **Rate limits:** caps **RPS** and **MBps** read by full verification; `0` means **unlimited**, not “read nothing.”
- **Alerts:** failure status, inconsistent record count, incremental lag; you must **subscribe** in CloudMonitor to receive notifications.
- Full/schema verification typically starts after full write completion; with incremental enabled, it starts once replication latency first reaches the trigger threshold (usually **0**).
- Incremental verification requires pairing with an eligible **DTS migration/synchronization task**; **it cannot be created standalone from the list**.

Never assume **every instance/engine/version/Region** supports every mode. Check **supported links/migration types** in DTS docs and the Console at creation time.

### 3.3. Limitations You Cannot Ignore

Per **2026-10-12** DTS guidance:

1. DTS **does not verify tables exceeding 10,000 rows that lack a PK or unique index**.
2. Incremental verification **does not run** on data lacking PK/unique constraints.
3. DTS **does not verify empty destination tables** or **materialized views** per published limits.
4. DTS does not support verification when **multi-table merging** is enabled.
5. Incremental data verification does not support DB instances on **classic networks**.
6. You cannot run verification on DTS instances in **Completed** status; schedule verification before finalizing the migration instance.
7. During full verification, if a table exceeds **100,000 inconsistent records**, DTS may **stop verifying that table**; fix the root cause and re-run.
8. Pausing and resuming full verification may restart it; restarting the migration/sync module can also **restart full verification**.
9. **Incremental verification accrues charges even while paused** per docs; remember cleanup.
10. With **ETL transformations** enabled, row sampling or schema comparison may flag expected differences unless normalized/scoped properly.

Large PK-less tables are therefore an **immediate pre-migration data quality blocker**. Add stable keys/unique constraints after uniqueness checks and DDL impact analysis, or build custom checks; never report “DTS verified entire DB PASS” when objects were **skipped**.

## 4. Point-in-Time Alignment: Snapshots, CDC, and Cutover

### 4.1. Why Two Sequential `COUNT(*)` Queries Mislead

Suppose at 10:00:00 you run:

~~~text
Source COUNT(*) = 1,000,000  (snapshot T1)
10:00:01: 200 new orders commit on source
10:00:02: run Destination COUNT(*) = 1,000,000 (snapshot T2, CDC lagging)
~~~

Equal counts can be **coincidence**, or the source grew while the target lagged. Conversely, unequal counts do not prove data loss if the source keeps accepting transactions while the target trails by seconds.

### 4.2. Consistent Snapshots and Watermarks

~~~mermaid
sequenceDiagram
  participant APP as Spring Boot
  participant S as Source MySQL
  participant DTS as DTS full + incremental
  participant D as Destination RDS
  participant V as Verification
  APP->>S: Continuous write transactions
  DTS->>S: Snapshot + binlog/GTID checkpoint
  DTS->>D: Full load
  DTS->>D: Replay incremental changes
  DTS-->>V: Latency decreases
  APP->>S: Freeze writes / read-only cutover gate
  S-->>DTS: Source stops producing new business writes
  DTS->>D: Apply all changes up to final watermark
  V->>S: Read snapshot after freeze
  V->>D: Read snapshot after catch-up
  V-->>APP: Row count + PK + field + business checks
~~~

**Point-in-time consistency** requires recording:

- **Source snapshot identity**: DTS-confirmed timestamp/GTID/binlog checkpoint, not laptop wall-clock time.
- **Target applied checkpoint**: whether the target reached that exact anchor; latency metrics indicate progress but do not replace verification.
- **Schema/table/version scope**: mid-migration DDL breaks comparisons.
- **Uncommitted transactions**: excluded by proper isolation, never counted as committed rows.

In MySQL InnoDB, `START TRANSACTION WITH CONSISTENT SNAPSHOT` captures a consistent read view **within a single instance/transaction** under suitable isolation. It **does not create a distributed snapshot** across two MySQL instances or wait for DTS catch-up. For safe final reconciliation, combine **app write freeze/pause, watermark/catch-up tracking, consistent snapshots, and a cutover gate**.

### 4.3. Freezing Writes Must Be Complete

Before cutover:

1. Switch applications and batch jobs into verified **maintenance/read-only mode**, halting **all write paths** to the source: APIs, schedulers, ETLs, queue consumers, admin scripts.
2. Drain in-flight requests/transactions; ensure side effects and event producers finish cleanly.
3. Capture the **final source checkpoint** and committed transaction counts.
4. Wait for DTS incremental to apply through the checkpoint; confirm sustained **latency** and task health rather than a fleeting zero.
5. Run **final reconciliation** across the frozen scope and feed results into the decision gate.
6. Switch backend DB endpoints/secrets/configs carefully; verify zero services write to the old source.
7. Keep the source read-only through the rollback window if feasible; never accidentally allow both sides to accept writes.

DTS’s **Workload switchover procedure** advises cutting over off-peak, **halting business writes**, and waiting for small incremental lag before switching. Pause/restart rules depend on task type/version—**never arbitrarily pause/resume DTS**, as resuming a paused migration task can be unsafe in certain workflows.

### 4.4. Expected, Transient, and Unacceptable Mismatches

| Mismatch Type | Example | Action |
| --- | --- | --- |
| **Transient due to lag** | Source order 301 just committed; target hasn't applied yet | Wait for CDC catch-up, re-verify at matching checkpoint |
| **Expected transform** | Masked `phone`, renamed column, UTC normalization | Normalize comparisons per approved mapping |
| **Out of scope** | Legacy audit table excluded from migration | Document explicit exclusion; do not mark “verified” |
| **Real loss** | Paid order on source missing at target post-freeze | **No-go**; investigate and repair |
| **Extra unauthorized writes** | Order exists only on target from rogue worker | **No-go** for transactional datasets |
| **Value drift** | `amount` 120000 → 12000 from scale/DECIMAL bug | **No-go**; fix transformation |
| **Schema drift** | Missing unique index/FK, shifted timezone/charset | No-go if correctness affected; evaluate rule |
| **Known tolerated telemetry** | 0.01% event logs dropped under retention policy | Allowed only with explicit owner sign-off |

Never accept a “99% rows match” threshold for money or orders just because a report looks good. **Acceptance thresholds depend on data classification and business invariants**, not raw percentages.

## 5. Layered Reconciliation: From Counts to Auditable Proof

### 5.1. Why Layer Verification?

The cost-effective order is usually:

1. **Inventory:** do source and target share expected tables, columns, objects, and permissions?
2. **Total row counts:** fast filter for major gaps.
3. **Scoped/chunked row counts:** isolate by tenant/time/PK range.
4. **Key-set diff:** detect missing/extra PKs.
5. **Full field compare/hash:** catch value mismatches per PK.
6. **Business checks:** total amounts, orphans, uniqueness, state machines, app smoke tests.
7. **Ongoing change validation:** incremental CDC, alerts, and reconciliation.

~~~mermaid
flowchart TD
  A["Migration task reports success"] --> B["Inventory & schema check"]
  B --> C["COUNT(*) total and by scope"]
  C --> D{"Counts match?"}
  D -->|"No"| E["Isolate tenant/time/PK range"]
  D -->|"Yes"| F["PK set compare"]
  E --> F
  F --> G{"PK sets equal?"}
  G -->|"No"| H["Missing/extra report + root cause"]
  G -->|"Yes"| I["Field values/hash canonicalization"]
  I --> J{"Mismatch?"}
  J -->|"Yes"| H
  J -->|"No"| K["Business invariants, CDC lag & cutover gate"]
  H --> L["Approved repair, rerun verification"]
  L --> C
  K --> M{"GO / NO-GO"}
~~~

**Never sign a "PASS" report from a single metric**: PASS requires knowing **exact tables checked, rules applied, sampling %, timestamp, and any excluded errors**.

### 5.2. Metadata to Record as Evidence

Each reconciliation run should log:

~~~yaml
# Verification test manifest example; contains NO secrets and is NOT a DTS API payload.
run_id: "migration-check-2026-11-29-001"
source:
  engine: "MySQL"
  logical_name: "ecs-mysql-source"
  schema: "learning"
destination:
  engine: "MySQL"
  logical_name: "rds-mysql-target"
  schema: "learning"
scope:
  tables: ["students", "courses", "orders", "enrollments"]
  key_column: "id"
  filter: "all rows; no exclusions"
consistency:
  writes_frozen: true
  source_watermark: "captured and stored outside this manifest"
  target_applied_watermark: "confirmed equivalent to source"
verification:
  row_count: "planned"
  primary_key_set: "planned"
  field_compare: "planned"
  business_rules: "planned"
policy:
  monetary_mismatch_allowed: 0
  missing_primary_keys_allowed: 0
approvals: []
~~~

**Source/destination/checkpoint values are placeholders**; substitute live records from DTS/DB admins. Never embed AccessKeys, DB passwords, raw PII, or SQL literals containing sensitive data into manifests.

## 6. Reconciling Record Counts and Scopes

### 6.1. `COUNT(*)` vs. Estimated Statistics

In MySQL InnoDB:

~~~sql
-- Two example queries; run separately on exact source and target schemas.
SELECT COUNT(*) AS exact_count FROM learning.orders;

-- InnoDB metadata can be an estimate; never use for acceptance sign-off.
SELECT table_rows AS estimated_rows
FROM information_schema.tables
WHERE table_schema = 'learning' AND table_name = 'orders';
~~~

`COUNT(*)` returns exact row count within the transaction’s snapshot. On massive tables, exact counting consumes heavy I/O and CPU. `information_schema.TABLES.TABLE_ROWS`, `SHOW TABLE STATUS`, and many UI metrics contain **estimates** and must never replace exact counts for cutover decisions.

**Note on two separate instances:** run queries on **two independent connections** and store results with matching snapshots/checkpoints. Direct cross-schema joins like `source_db.orders` and `target_db.orders` work only when both live as **two schemas on the same MySQL instance**, as in the Section 13 lab.

### 6.2. Counts by Tenant, Status, and Time Window

~~~sql
SELECT tenant_id, status,
       COUNT(*) AS row_count,
       SUM(amount_minor) AS amount_sum
FROM learning.orders
WHERE created_at >= '2026-11-01 00:00:00'
  AND created_at <  '2026-12-01 00:00:00'
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
~~~

Compare using **identical filters**, anchors, and mappings across source and target. Grouped counts localize discrepancies to a specific **tenant, status, or partition** even when table-wide counts match. **Counts and sums can still match** while keys or contents differ; grouped checks are solely a localization step.

Useful additional aggregates: `MIN/MAX(PK)`, `MIN/MAX(created_at)`, `SUM(amount_minor)`, `COUNT(DISTINCT external_ref)` (when a business key applies). Represent currency in integer `amount_minor` units to avoid floating-point errors; even matching monetary totals do not prove individual transactions are correct.

### 6.3. Key-Range Chunking

~~~sql
-- One disjoint chunk: [100000, 200000).
SELECT COUNT(*) AS cnt,
       MIN(order_id) AS first_id,
       MAX(order_id) AS last_id,
       SUM(amount_minor) AS sum_minor
FROM learning.orders
WHERE order_id >= 100000
  AND order_id < 200000;
~~~

Chunks must be **non-overlapping and gapless** across the PK domain. Sparse PKs are normal, so 100,000 ID positions do not equal 100,000 rows. For composite PKs, chunk by the leading tuple/index key; for random UUIDs, sorted keyset ranges work better than numeric intervals.

Avoid `LIMIT 100000 OFFSET 20000000` for large tables: deep offsets still scan millions of skipped rows. Leverage PK/index ranges, throttle RPS/MBps, and monitor load on **both source and destination**.

### 6.4. Does Sampling Prove Full Dataset Accuracy?

No. If errors occur at rate `p` and you draw `n` independent random rows, the probability of missing all errors is roughly:

\[
P(\text{miss})\approx(1-p)^n.
\]

This probabilistic model assumes independence; real bugs often cluster in **one table, tenant, or time window**, letting random samples miss them entirely. A 10% sample never justifies claiming “the other 90% is definitely right.” Financial transactions require **full key/field verification** or auditable full-coverage verification.

## 7. Reconciling Key Sets: Missing, Extra, and Duplicate Keys

### 7.1. Anti-Join Only Within the Same MySQL Instance

When source and destination are **two lab schemas inside one MySQL instance**:

~~~sql
-- PKs present in source but missing at destination.
SELECT s.order_id AS missing_at_destination
FROM verify_src_lab.orders s
LEFT JOIN verify_dst_lab.orders d ON d.order_id = s.order_id
WHERE d.order_id IS NULL
ORDER BY s.order_id;

-- PKs present only at destination.
SELECT d.order_id AS extra_at_destination
FROM verify_dst_lab.orders d
LEFT JOIN verify_src_lab.orders s ON s.order_id = d.order_id
WHERE s.order_id IS NULL
ORDER BY d.order_id;

-- Equivalent missing check, safer around NULLs than NOT IN.
SELECT s.order_id
FROM verify_src_lab.orders s
WHERE NOT EXISTS (
  SELECT 1 FROM verify_dst_lab.orders d
  WHERE d.order_id = s.order_id
)
ORDER BY s.order_id;
~~~

Across **two separate RDS/ECS DB instances**, use DTS verification, DataWorks comparison, or a standalone verifier reading two **sorted streams** to compare PKs. Never open remote federated table links or broad DB grants just to run cross-instance anti-joins.

### 7.2. Identity and Unique Business Keys

| Key | When Used | Risk |
| --- | --- | --- |
| Stable source PK `order_id` | MySQL → MySQL preserving IDs | Breaks if target regenerates IDs |
| `tenant_id + external_order_ref` | When PK changes yet business key stays stable | Requires clear unique semantics |
| `student_id + course_id` | Enrollment logic | Must account for re-enrollments, duplicates, soft deletes |
| Email / phone | Avoid as default primary business key | Mutable, duplicable, and contains PII |
| New target UUID | Requires source↔target PK mapping table | Cannot compare directly by ID |

Check for duplicate business keys on both sides:

~~~sql
SELECT tenant_id, external_order_ref, COUNT(*) AS n
FROM learning.orders
GROUP BY tenant_id, external_order_ref
HAVING COUNT(*) > 1;
~~~

If a business key is nullable, specify NULL handling explicitly; **PRIMARY KEY uniqueness does not enforce external payment reference uniqueness**.

### 7.3. When Filters or Transformations Exist

Compare against the **expected target representation**, not raw physical bytes:

~~~text
Source scope:
  orders where created_at >= cutover_retention_date

Source -> destination mapping:
  source.orders.order_id -> destination.orders.id
  source.name -> destination.masked_name (policy-defined)
  source.updated_at local time -> destination UTC timestamp

Acceptance:
  Every eligible source business key represented once at destination;
  no unexpected destination business key;
  status and amount match after documented transformation;
  no raw sensitive name data leaked.
~~~

Setting DTS Full calibration reference to `Source` can **ignore extra rows at the destination**, unlike `Default` (union). If your requirement forbids **unexpected extra rows at destination**, pick the reference and rules that inspect **extra rows** too.

## 8. Field-Level Value Comparison: NULLs, Data Types, and Hashing

### 8.1. NULL-Safe Comparison in MySQL

Standard `=` in MySQL yields `UNKNOWN` with `NULL`; use `<=>`:

~~~sql
-- Two schemas in the same lab MySQL instance.
SELECT s.order_id,
       s.amount_minor AS source_amount,
       d.amount_minor AS target_amount,
       s.status AS source_status,
       d.status AS target_status,
       s.note AS source_note,
       d.note AS target_note
FROM verify_src_lab.orders s
JOIN verify_dst_lab.orders d ON d.order_id = s.order_id
WHERE NOT (
    (s.tenant_id <=> d.tenant_id)
    AND (s.amount_minor <=> d.amount_minor)
    AND (s.status <=> d.status)
    AND (CAST(s.note AS BINARY) <=> CAST(d.note AS BINARY))
    AND (s.updated_at <=> d.updated_at)
)
ORDER BY s.order_id;
~~~

`CAST(... AS BINARY)` compares exact string bytes on `note` when policy demands byte-level equality. Under a case-insensitive collation, `=` treats `'Java'` and `'java'` as equal. Conversely, if business rules intentionally allow Unicode normalization or case folding, **normalize per policy beforehand** rather than forcing byte-exactness blindly.

### 8.2. Cases Causing False Mismatches or Hidden Real Drift

| Type | Example | Normalization / Explanation |
| --- | --- | --- |
| `DATETIME`/`TIMESTAMP` | `2026-11-29T02:00:00Z` vs. `09:00:00+07:00` | Same UTC instant, matching microsecond precision |
| `DECIMAL` | `120.00` vs. `120.0` | Compare numerically under agreed currency scale/policy |
| `FLOAT`/`DOUBLE` | `0.1` round-trip drift | Set approved tolerance; avoid floats for ledgers |
| Unicode | NFC vs. NFD, Vietnamese diacritics | Pick explicit canonical normalization |
| `VARCHAR` | `'Java'` vs. `'java'` | Byte-exact vs. collation-based per business rules |
| NULL/empty | `NULL` vs. `''` | Never equate automatically |
| `BINARY`/`BLOB` | Bytes differ from text encodings | Hash raw bytes and size |
| `JSON` | Key order / whitespace differs | Canonical JSON if only semantics matter |
| `ENUM` | `'PAID'` vs. `'paid'` | Status mapping and allowed transitions |
| UUID PK | PK regenerated at target | Compare via stable source↔target key mapping |

**Cross-engine note:** PostgreSQL uses `IS NOT DISTINCT FROM`; SQL Server varies NULL semantics by mode. Never copy MySQL `<=>` syntax into PostgreSQL.

### 8.3. Per-Row Fingerprinting

\[
h_i=SHA256(\operatorname{canonical}(PK_i,c_{1i},\ldots,c_{mi})).
\]

Canonical encoding needs: fixed column order, type tags, length prefixes, distinction between `NULL`/empty/`0`, UTC timestamps, normalized `DECIMAL`s, NFC Unicode if policy allows, and semantic JSON canonicalization where appropriate. **`CONCAT_WS('|', ...)` is unsafe serialization**: it skips `NULL`s and breaks if data contains the delimiter.

Transmitting digests from both DBs lets a verifier spot mismatches without shipping raw PII, though **digests still carry data-inference risks**; restrict access and retention. For any mismatched digest, fetch that PK and compare individual columns over a secure channel to confirm.

### 8.4. Sorted-Stream Comparison Across Two Connections

~~~text
Preconditions:
  Stable comparable snapshots or frozen writes + matched CDC watermark;
  Same source/destination scope and canonical mapping;
  Read-only credentials, TLS and approved resource limits.

For each disjoint PK key range [lo,hi):
  open source cursor ORDER BY PK
  open target cursor ORDER BY PK
  while either has remaining row:
    if source_key < target_key:
      report MISSING(destination, source_key)
      advance source
    else if target_key < source_key:
      report EXTRA(destination, target_key)
      advance target
    else:
      if sha256(canonical(source_row)) != sha256(canonical(target_row)):
        report FIELD_MISMATCH(source_key)
        compare individual fields with approved normalization
      advance both
  checkpoint this range only after successful comparison

After last range:
  compare aggregates, business invariants and replication checkpoint;
  sign/redact/store reconciliation evidence;
  pass cutover gate only when critical mismatches == 0.
~~~

This uses **O(1)** memory for the two cursors at any moment, and PK ranges allow partial retries. However, a verifier running for hours **does not hold a frozen cross-instance snapshot automatically**; active writes still require snapshot/CDC alignment or a write freeze.

### 8.5. Chunk Hashes Are Not a Silver Bullet

For huge tables, you can compare counts + keyed digests by **PK ranges**, then drill into mismatched ranges. **CRC32, XOR, or `SUM(hash)`** are only heuristics without collision/duplicate resistance. Critical data requires per-key/full field verification where zero error is mandatory.

Chunk sizes to **benchmark** (not universal optimal defaults):

| Chunk Rows | Benefit | Risk |
| --- | --- | --- |
| 1,000–10,000 | Easy retry, short queries | High round-trip overhead |
| 100,000 | Balanced on many DBs | Noticeable IOPS/CPU |
| 1,000,000 | Fewer requests | Long snapshots, timeouts, or lock/resource pressure |
| By tenant/time | Matches governance scope | Tenant skew, uneven chunks |
| By PK range | Index-friendly | Needs custom logic for UUIDs/composite keys |

**Engine `CHECKSUM TABLE` is not valid cross-engine logical proof**: MySQL, PostgreSQL, and different engine versions use distinct internal representations and checksum algorithms. Use canonical logical rows or verification tools supporting your exact pair.

## 9. Schema, Constraint, and Referential Integrity

### 9.1. Accurate Rows Under a Broken Schema Still Fail Migration

If all rows arrive yet the destination **lost a unique constraint**, a post-cutover retry can create a duplicate payment. If `DECIMAL(18,2)` became `FLOAT`, existing numbers look close while future transactions miscalculate. If `tenant_id` lost `NOT NULL`, the app might insert ownerless rows.

Schema checklist:

| Component | What to Compare | Risk If Mismatched |
| --- | --- | --- |
| Table/column inventory | Object names, mapped column lists and positions | Dropped columns, misread ETL projections |
| Data types | `BIGINT` vs. `INT`, `DECIMAL(p,s)`, dates/JSON/BLOB | Overflow, rounding, precision loss |
| Nullability | `NULL`/`NOT NULL` | Broken business invariants |
| Defaults | Current defaults, `CURRENT_TIMESTAMP`, generated columns | Post-cutover writes behave differently |
| Primary/unique | Keys and exact index column order | Duplicates, unstable CDC key mapping |
| Foreign keys | Constraints, cascade rules, referenced tables | Orphans or unintended cascade deletes |
| Check constraints | Engine-specific validity expressions | Out-of-range statuses accepted |
| Charset/collation | Unicode, case/accent sensitivity, sorting | Altered search/uniqueness, corrupted Vietnamese text |
| Timezone/time precision | `TIMESTAMP`/`DATETIME`, fractional seconds | Shifted events and reports |
| Indexing/performance | Index/partition strategy | Query plan regressions, timeouts |
| Triggers/procedures | Behavior, side effects, privileges | Double writes, missed derived updates |
| Account privileges | DML/DDL/grants and app auth | App errors or over-broad permissions |

### 9.2. MySQL Metadata Queries

~~~sql
-- Run in MySQL lab: two schemas on the same instance.
SELECT table_schema, table_name, ordinal_position,
       column_name, data_type, column_type,
       is_nullable, column_default,
       character_set_name, collation_name
FROM information_schema.columns
WHERE table_schema IN ('verify_src_lab','verify_dst_lab')
  AND table_name = 'orders'
ORDER BY column_name, table_schema;

-- Inspect indexes and uniqueness across both schemas.
SELECT table_schema, table_name, index_name,
       non_unique, seq_in_index, column_name
FROM information_schema.statistics
WHERE table_schema IN ('verify_src_lab','verify_dst_lab')
  AND table_name = 'orders'
ORDER BY index_name, table_schema, seq_in_index;

-- Display source and target CREATE TABLE for DBA review.
SHOW CREATE TABLE verify_src_lab.orders;
SHOW CREATE TABLE verify_dst_lab.orders;
~~~

Metadata diffs must filter out **intentional differences** such as schema names, storage engine options, generated constraint names, or approved collation upgrades. Never run byte-to-byte string diffs on `SHOW CREATE TABLE` and flag every formatting diff as an error; normalize against a **logical schema contract**.

### 9.3. DTS Schema Verification Does Not Compare Row Data

DTS **Schema Verification** catches structural differences within supported links. Per docs, hidden columns can shift **column ordinal positions** and raise warnings; renamed columns may also flag inconsistencies. Open **Check Details** and evaluate semantic gaps instead of muting all warnings.

**Never treat a Schema PASS report as proof that row values or PK sets match.** Equally, passing row counts do not guarantee constraints exist on the target.

## 10. Reconciling Business Invariants and Referential Integrity

### 10.1. Business Rules Beyond Byte-Level Equality

An education platform typically requires:

- **Zero duplicate enrollments** for the same `(student_id, course_id, enrollment_attempt)` per business rules.
- **Zero enrollments referencing nonexistent students/courses** if orphans are disallowed.
- **Every `PAID` order has a confirmed payment**, not merely a matching status string.
- Non-negative `amount_minor` on charges (refunds use dedicated rows/types).
- Ledger totals balance debits/credits rather than blindly summing raw rows.
- `tenant_id` across orders, students, and courses matches tenant scope.
- Valid state transitions (`PENDING → PAID → REFUNDED` per policy).
- Valid start/end timestamps and timezone semantics.

### 10.2. Orphan and Duplicate Checks

~~~sql
-- Example business schema with enrollments, students, courses.
SELECT e.student_id, e.course_id
FROM learning.enrollments e
LEFT JOIN learning.students s ON s.student_id = e.student_id
LEFT JOIN learning.courses c ON c.course_id = e.course_id
WHERE s.student_id IS NULL OR c.course_id IS NULL
LIMIT 100;

-- When multiple attempts are legal, business key must include attempt/version.
SELECT student_id, course_id, enrollment_attempt, COUNT(*) AS n
FROM learning.enrollments
GROUP BY student_id, course_id, enrollment_attempt
HAVING COUNT(*) > 1
LIMIT 100;

-- Illustrative invariant only; verify exact business rules first.
SELECT order_id, tenant_id, amount_minor, status
FROM learning.orders
WHERE amount_minor < 0
   OR status NOT IN ('PENDING','PAID','REFUNDED','CANCELLED')
LIMIT 100;
~~~

The `learning.enrollments/students/courses` tables are **illustrative examples**, not created by the Section 13 `verify_*` lab. Do not run these queries verbatim if real table/constraint names differ. For PII, store only **hashed IDs/mismatch counts** in reports rather than exporting full rows unnecessarily.

### 10.3. Totals by Business State and Settlement

~~~sql
-- Run on source and target with matching cutoff, scope, timezone, and currency.
SELECT tenant_id, status,
       COUNT(*) AS orders,
       SUM(amount_minor) AS total_minor
FROM learning.orders
WHERE created_at >= '2026-11-01 00:00:00'
  AND created_at <  '2026-12-01 00:00:00'
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
~~~

**Never treat sums grouped by status as “total revenue” without business definitions.** Refunds may offset via separate ledgers; currencies, VAT, exchange rates, and pending states differ. Financial reconciliation must follow **approved accounting/business rules**, verifying double-entry balance per currency/tenant/batch where applicable.

### 10.4. Referential Integrity After Heterogeneous Migration

In MySQL → PostgreSQL migrations, constraint semantics, sequence values, collations, `ON DELETE CASCADE`, and triggers can change. Verify both **existing data and new-write behavior**:

1. Pre-cutover data has zero policy-violating orphans or duplicates.
2. Target constraints are actually **ENABLED/VALIDATED**, not merely declared unvalidated.
3. Target sequence/identity generators sit strictly above migrated IDs to avoid collisions on the next insert.
4. App integration tests cover order creation, refunds, enrollments, and cancellations per policy.
5. Events/triggers do not **double-apply** under CDC or app retries.

If constraints were disabled during bulk loading for throughput, **re-enable and validate them post-load** before signing GO.

## 11. DTS Data Verification: Configuring, Reading Reports, Repairing, and Re-Running

### 11.1. Pre-Flight Before Enabling DTS Verification

- DTS migration/synchronization task properly configured for **source/target Region, databases, table mapping, and migration types**.
- Networking: DTS server CIDRs allowed in source/dest whitelists with read grants; avoid `0.0.0.0/0`.
- PK/unique keys exist and coverage checked; tables >10,000 rows without keys may **be skipped**.
- CPU/IOPS headroom available on **both source and target**; official docs advise **off-peak** runs and cite keeping CPU under 30% during verification.
- Choose **Default union benchmark** vs. Source/Destination benchmark; do not pick Source if you need to catch extra target rows.
- Pick acceptance tier: free row counts vs. billed field sampling at criticality-appropriate sampling %.
- For incremental DTS tasks, confirm incremental verification **actually appears in options**—never assume standalone availability.
- Set budget plus **rows/sec** and **MB/s** caps for full verification.

### 11.2. DTS Console Configuration Workflow

Per **Configure data verification — 2026-10-12**:

1. Open **Data Transmission Service → Data Verification** or select the instance ID inside **Data Migration/Data Synchronization** → **Task Management/Basic Information → Create Verification Task**.
2. Choose **Data Verification Mode**: Full, Incremental, or Schema matching task/migration types.
3. Under **Full**, choose **Verify based on number of table rows** or **Full field validation by row sampling (10–100%)**, and set benchmark plus RPS/MBps limits.
4. Select **Verification Objects**; check mapped table names, excluded tables, filters, and ETL transforms.
5. Configure **Full/Incremental verification alerts** for task failures, mismatch thresholds, and incremental lag per docs.
6. In **CloudMonitor**, **subscribe to the alert rule** so notifications actually deliver (enabling inside DTS alone may not send alerts).
7. Start the task and monitor **Progress/Check Details** once active.
8. Export reports and analyze mismatches by table/PK; raise repair requests only after confirming root causes.

DTS can auto-start **full/schema** after full load finishes, or once incremental latency first hits 0 when incremental is active. Never force verification mid-CDC-lag and misread transient gaps as data loss.

### 11.3. Three Result Categories and Interpretation

| DTS Result | What You Can Conclude | Next Step |
| --- | --- | --- |
| `Full row-count PASS` | Counts match within DTS-checked scope | Still need field/PK/business validation |
| `Full field sampling PASS` | Sampled rows/fields in scope match | Document sample %; account for unsampled portion |
| `Incremental PASS` | **Source-side DML** changes in window showed zero detected mismatches | Does not prove target-only writes are absent |
| `Schema PASS` | Supported schema objects in scope match | Verify constraints/behavior and field values |
| `Inconsistent Records > 0` | Real mismatch or transient lag/transform effect | Open report, check anchor, drill down |
| `Failed/Skipped` | **Cannot certify PASS** | Fix PK/network/permissions/thresholds or use alternative |
| `Completed job without verification` | Transfer status is not data QA | Run supplementary verification if supported; never claim verified |

**Crucial detail from View data verification details (2026-09-17):** `Total Number of Records` in the view can be an **estimate**, while `Number of records completed by verification` is the **actual verified count**. Never use the estimated progress denominator as an official row-count audit. Incremental verification may also **merge multiple edits to the same row** within an interval, showing fewer verified records than raw DML operations.

### 11.4. When to Inspect Check Details?

- Full/schema verification: open **Check Details once the task is Complete**.
- Incremental: open after **`Current Offset` passes the timestamp** of the mutations being audited.
- During incremental verification, DTS automatically **re-verifies mismatches roughly every 10 minutes** per docs (longer when mismatches are numerous).
- **Inconsistent data reports are retained for 30 days by default**; export audit reports to secure storage if longer retention is required.
- When mismatches = 0, no report rows may be exported—do not mistake “empty report” for a tool bug.
- When mismatches > 0, click **View Report/Download Report**; some full verification tasks allow downloading **revised SQL**.

**Critical:** DTS warns **to be cautious with `DELETE` statements in revised SQL**. **Never auto-run generated repair SQL** on production; verify source-of-truth, cutover state, constraints, backups, and approvals first. Repair on the **correct side** per the authority contract, then **re-run verification**.

### 11.5. DTS Verification Cost and Task Lifecycle

| Mode | 2026 Pricing / Notes |
| --- | --- |
| Schema verification | **Free** per DTS billing tables |
| Full row-count verification | **Free** |
| Full field validation by row sampling | **Billed**, based on verified data volume |
| Incremental verification | **Pay-as-you-go**, depends on Region/shards/runtime; **bills while paused** |
| Custom comparison | Incurs RDS/ECS/network/OSS/log costs even if a DTS mode is free |

Exact unit prices **are not hardcoded here**; check purchase/pricing pages per Region/SKU. **Free DTS service fees for row-count mode do not make RDS read load free.**

### 11.6. When DTS Verification Does Not Fit

- **DataWorks Data Comparison** (2026) supports **metric-based comparison** (`COUNT`/`MAX`/`MIN`/`SUM` and **custom SQL metrics**) and **full-text/row-by-row** PK comparisons. Per 2026 docs, **Data Comparison nodes require Serverless resource groups**, and **full-text comparison results** are stored in an associated **MaxCompute** datasource.
- **Cloud Migration Hub (CMH) Data Verification** targets DB and OSS post-migration validation; its agent runs near data (ECS recommended for security) and supports lightweight/sampling and cutover checks.
- **Custom verifiers** using JDBC/DB drivers, read-only accounts, PK chunking, canonical hashing, and DLQs fit specialized business rules.
- For **OSS object migration**, compare object keys/counts/sizes, applicable ETag/checksum metadata, content digests where policy requires, and permissions/versioning; **never equate OSS ETag with content MD5 unconditionally** (multipart/KMS encryption differ). While this lesson focuses on databases, the same **scope/key/content/metadata** rigor applies to object storage.

## 12. GO/NO-GO Cutover, Rollback, and Acceptance Record

### 12.1. Criticality-Tiered Gates

| Criterion | Example for Payment Orders Table | Status |
| --- | --- | --- |
| Source writes genuinely frozen | APIs, workers, cron, and admin jobs no longer write to source | Must PASS |
| DTS task healthy and caught up | Applied through final checkpoint, steady lag | Must PASS |
| Table scope / object inventory | All tables covered, exclusions approved | Must PASS |
| Counts per table/tenant | `abs(src - dst) = 0` at same anchor | Must PASS |
| PK missing/extra | `0 / 0` | Must PASS |
| Critical value mismatches | `0` across money/owner/status fields | Must PASS |
| Schema/constraints | PK, unique, FK, precision, collation verified | Must PASS |
| Business invariants | Ledger/enrollment/access rules pass | Must PASS |
| Application smoke test | Read/write/transaction paths pass on target staging | Must PASS |
| Backup/rollback | Restore point, owner, timeout, side-effect plan ready | Must PASS |
| Monitoring/alerts | SQL errors, CDC lag, DB saturation, billing alerts active | Must PASS |
| Low-criticality telemetry | Owner-signed tolerance, explicit scope/retention | Conditional |

**Any `Failed`/`Skipped` verification impacting a critical table is a NO-GO**, even if summary screens show 100% progress or overall counts match.

### 12.2. Reference Cutover Flow

~~~mermaid
flowchart TD
  P["Preflight: schema/PK, backup, DTS sync enabled"] --> F["Initial full migration"]
  F --> I["Incremental catch-up, preliminary verify"]
  I --> Q{"Critical mismatches?"}
  Q -->|"Yes"| FIX["Root cause + approved repair + reverify"]
  FIX --> I
  Q -->|"No"| FREEZE["Freeze all source writers"]
  FREEZE --> WAIT["Drain in-flight, capture checkpoint, wait apply"]
  WAIT --> V["Final count + PK + field + invariants"]
  V --> G{"GO/NO-GO gate"}
  G -->|"NO-GO"| STOP["Keep source authoritative, do not switch"]
  G -->|"GO"| SWITCH["Switch app DB endpoint/credentials"]
  SWITCH --> SMOKE["Smoke + metrics + business validation"]
  SMOKE --> DONE{"Stable SLO?"}
  DONE -->|"Yes"| MON["Monitor, preserve rollback window, audit"]
  DONE -->|"No"| RB["Escalate rollback decision and target writes reconciliation"]
~~~

**Rollback is not merely flipping DNS back to the source** if new writes committed at the target post-cutover. Before reverting, account for **destination-only committed transactions** and how to sync/reconcile or compensate them; otherwise confirmed user transactions vanish.

### 12.3. Migration Acceptance Evidence Record

~~~yaml
# Illustrative report manifest; contains NO sensitive data.
run_id: "mig-check-2026-11-29-001"
job_type: "DTS MySQL to RDS MySQL"
phase: "final-cutover-check"
source: "source-instance-id-redacted"
destination: "target-instance-id-redacted"
scope:
  tables_total: 4
  tables_verified: 4
  excluded_tables: []
checkpoints:
  source_log_position: "recorded-in-secure-audit"
  target_applied_position: "matched"
results:
  row_count_mismatch_tables: 0
  missing_primary_keys: 0
  extra_primary_keys: 0
  critical_field_mismatches: 0
  unresolved_schema_errors: 0
  unresolved_business_invariants: 0
  verification_failures_or_skips: 0
decision:
  recommendation: "GO"
  approval_required_from: ["db-owner", "app-owner", "release-lead"]
  approved: false
artefacts:
  data_verification_report_location: "restricted-evidence-storage"
  backup_restore_evidence: "restricted-evidence-storage"
~~~

This is strictly a **template**, not a live migration sign-off. `recommendation: GO` **does not replace approval**; `approved: false` means cutover is not authorized yet.

### 12.4. Post-Cutover Observability

Monitor at minimum:

- RDS CPU/IOPS/latency, active DB connections, and MySQL errors.
- API error rates, p95/p99 latency, failed payments/enrollments, retry duplicate rates.
- Writes/hour on the **old source**: any remaining writes trigger a critical alert.
- Destination business totals/chunk checks and row-count drift.
- DTS task state and CDC/checkpoints if kept for rollback/dual-run per runbook.
- New inconsistent records, auto-rechecks, and DLQs.
- Costs across paused DTS validation, RDS instances/proxies, backup retention, ECS verifiers, and SLS/CloudMonitor.
- PII protection and retention limits on verification reports and evidence.

**Never close migration and delete the source the instant APIs return HTTP 200.** Maintain the **observation/rollback window** aligned with RPO/RTO and post-cutover writes; close tasks and retire the source only per the approved plan.

## 13. MySQL Lab: Equal Counts Yet Wrong PKs and Values

### 13.1. Objective and Safety Rules

**Objective:** reproduce three discrepancies—**missing PK, extra PK, and value mismatch**—across **two schemas inside one lab MySQL instance**, observe why `COUNT(*)` misses them, isolate them using anti-joins + `<=>`, fix the exact lab rows, and re-verify.

**Prerequisites:**

- MySQL 8.0/8.4 on an **authorized lab** RDS/ECS instance, never production.
- Operator holds privileges to create **two lab-owned schemas** and run DML, without needing admin rights over unrelated DBs.
- Connect via DMS or VPC/ECS bastion with TLS/auth per policy; never expose the DB publicly for convenience.
- `verify_src_lab` and `verify_dst_lab` are **simulated lab schemas**, not two separate production RDS instances.
- Zero real customer data; all IDs/amounts/notes are synthetic.
- **Never re-run DDL/DML if schemas already exist** without confirming ownership; verify ownership before cleanup.

### 13.2. Step 1 — Create Two Clean Schemas

~~~sql
-- Run ONLY on the lab MySQL instance. Stop if schemas belong to someone else.
CREATE DATABASE verify_src_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE DATABASE verify_dst_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE TABLE verify_src_lab.orders (
  order_id BIGINT NOT NULL,
  tenant_id INT NOT NULL,
  amount_minor BIGINT NOT NULL,
  status VARCHAR(16) NOT NULL,
  note VARCHAR(100) NULL,
  updated_at DATETIME(6) NOT NULL,
  PRIMARY KEY (order_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

-- Identical structure/indexes, initially empty.
CREATE TABLE verify_dst_lab.orders LIKE verify_src_lab.orders;
~~~

If a schema already exists, `CREATE DATABASE` intentionally fails rather than wiping existing data; **never prepend `DROP DATABASE` just to force re-runs**. Copying structure via `LIKE` omits rows, triggers, and certain engine features; simple table parity suffices for this lab.

### 13.3. Step 2 — Seed 6 Source Rows

~~~sql
INSERT INTO verify_src_lab.orders
 (order_id, tenant_id, amount_minor, status, note, updated_at)
VALUES
 (101,42,1299000,'PAID','Java','2026-11-20 08:30:00.000000'),
 (102,42, 890000,'PAID',NULL,'2026-11-20 09:00:00.000000'),
 (103,42, 490000,'PENDING','Chờ xác nhận','2026-11-20 09:15:00.000000'),
 (104,99, 250000,'PAID','C#','2026-11-21 10:00:00.000000'),
 (105,99, 120000,'REFUNDED',NULL,'2026-11-22 11:00:00.000000'),
 (106,99, 300000,'PAID','Python','2026-11-23 12:00:00.000000');

-- Check initial dataset.
SELECT order_id, tenant_id, amount_minor, status
FROM verify_src_lab.orders ORDER BY order_id;
~~~

`amount_minor` represents **illustrative minor currency units**, avoiding floats. Two rows have `NULL` in `note` to exercise NULL-safe comparison; `updated_at` retains microsecond precision.

### 13.4. Step 3 — Simulate Migration and Inject Three Target Defects

~~~sql
-- Simulate full load (LAB ONLY):
INSERT INTO verify_dst_lab.orders
SELECT * FROM verify_src_lab.orders;

-- Defect 1: source row 104 missing from destination.
DELETE FROM verify_dst_lab.orders WHERE order_id = 104;

-- Defect 2: replaced with row 107 having identical tenant/status/amount,
-- so BOTH total count and grouped tenant/status counts STILL MATCH.
INSERT INTO verify_dst_lab.orders
  (order_id, tenant_id, amount_minor, status, note, updated_at)
VALUES
  (107,99,250000,'PAID','C#','2026-11-21 10:00:00.000000');

-- Defect 3: row 102 exists on both sides but amount drops by 10x.
UPDATE verify_dst_lab.orders
SET amount_minor = 89000
WHERE order_id = 102;
~~~

**This DML intentionally corrupts lab data.** Never execute it against a real migrated database or live transactional source. If uncertain which instance/schema your session targets, **stop and verify the Instance ID and schema first**.

### 13.5. Step 4 — Count Check: Both Sides Show 6 Rows

~~~sql
SELECT 'source' AS db_side, COUNT(*) AS n,
       SUM(amount_minor) AS sum_minor
FROM verify_src_lab.orders
UNION ALL
SELECT 'destination' AS db_side, COUNT(*) AS n,
       SUM(amount_minor) AS sum_minor
FROM verify_dst_lab.orders;
~~~

**Expected output from the sample data (illustrative, not an observed run):**

| Side | Count | `SUM(amount_minor)` |
| --- | ---: | ---: |
| Source | 6 | 3,349,000 |
| Destination | 6 | 2,548,000 |

**Key takeaway:** `COUNT(*) = 6` on both sides, yet source and destination **do not match**.

### 13.6. Step 5 — Grouped Counts Can Also Give False Confidence

~~~sql
SELECT 'source' AS db_side, tenant_id, status, COUNT(*) AS cnt
FROM verify_src_lab.orders
GROUP BY tenant_id, status
UNION ALL
SELECT 'destination' AS db_side, tenant_id, status, COUNT(*) AS cnt
FROM verify_dst_lab.orders
GROUP BY tenant_id, status
ORDER BY tenant_id, status, db_side;
~~~

**Expected output:** both sides show identical counts per `tenant_id/status` group (tenant 42: 2 PAID, 1 PENDING; tenant 99: 2 PAID, 1 REFUNDED). Why? **Orders 104 and 107** share the exact same tenant and status, hiding the **PK-set mismatch** inside grouped counts. This proves why key-set and field checks are essential.

### 13.7. Step 6 — Find Missing and Extra Keys

~~~sql
SELECT s.order_id AS missing_at_target
FROM verify_src_lab.orders s
LEFT JOIN verify_dst_lab.orders d ON d.order_id=s.order_id
WHERE d.order_id IS NULL
ORDER BY s.order_id;

SELECT d.order_id AS extra_at_target
FROM verify_dst_lab.orders d
LEFT JOIN verify_src_lab.orders s ON s.order_id=d.order_id
WHERE s.order_id IS NULL
ORDER BY d.order_id;
~~~

Expected results:

| Defect Type | Order ID |
| --- | ---: |
| Missing at destination | **104** |
| Extra at destination | **107** |

### 13.8. Step 7 — Compare Field Values Handling NULLs

~~~sql
SELECT s.order_id,
       s.amount_minor AS source_amount_minor,
       d.amount_minor AS destination_amount_minor,
       s.note AS source_note,
       d.note AS destination_note
FROM verify_src_lab.orders s
JOIN verify_dst_lab.orders d ON s.order_id=d.order_id
WHERE NOT (
  (s.tenant_id <=> d.tenant_id)
  AND (s.amount_minor <=> d.amount_minor)
  AND (s.status <=> d.status)
  AND (CAST(s.note AS BINARY) <=> CAST(d.note AS BINARY))
  AND (s.updated_at <=> d.updated_at)
)
ORDER BY s.order_id;
~~~

Expected result: **one row (`order_id=102`)** showing `source_amount_minor=890000` and `destination_amount_minor=89000`.

Using `s.note <> d.note` when both are `NULL` yields `UNKNOWN`; `<=>` treats two `NULL`s as equal under null-safe equality. `CAST(note AS BINARY)` enforces byte-level checks per policy; both lab schemas share the same charset/collation.

### 13.9. Step 8 — Repair Only the Destination Lab, Never Auto-Apply

**Pause before running to verify:** both schemas start with `verify_*_lab` on an authorized lab instance. This is an **illustrative script**; in production, fix the root cause (DTS mapping/CDC/retry), take backups, and obtain approvals rather than copy-pasting.

~~~sql
-- Repair ONLY the three lab defects, ONLY on the destination.
START TRANSACTION;

INSERT INTO verify_dst_lab.orders
SELECT * FROM verify_src_lab.orders WHERE order_id = 104;

UPDATE verify_dst_lab.orders d
JOIN verify_src_lab.orders s ON s.order_id = d.order_id
SET d.amount_minor = s.amount_minor
WHERE d.order_id = 102;

DELETE FROM verify_dst_lab.orders WHERE order_id = 107;

COMMIT;
~~~

**Why wrap in a transaction?** Statements on the same DB instance commit atomically together; this does not mean real cross-instance migrations have distributed transactions. In production, repairs must respect the **authoritative source + DDL/CDC state** without colliding with active replication.

### 13.10. Step 9 — Re-Run All Checks

~~~sql
SELECT 'source' AS db_side, COUNT(*) AS n,
       SUM(amount_minor) AS sum_minor
FROM verify_src_lab.orders
UNION ALL
SELECT 'destination' AS db_side, COUNT(*) AS n,
       SUM(amount_minor) AS sum_minor
FROM verify_dst_lab.orders;

-- Both key sets now show zero missing/extra rows:
SELECT s.order_id
FROM verify_src_lab.orders s
WHERE NOT EXISTS (
  SELECT 1 FROM verify_dst_lab.orders d WHERE d.order_id=s.order_id
);

SELECT d.order_id
FROM verify_dst_lab.orders d
WHERE NOT EXISTS (
  SELECT 1 FROM verify_src_lab.orders s WHERE s.order_id=d.order_id
);

-- Remaining value mismatches:
SELECT s.order_id
FROM verify_src_lab.orders s
JOIN verify_dst_lab.orders d ON d.order_id=s.order_id
WHERE NOT (
    (s.tenant_id <=> d.tenant_id)
    AND (s.amount_minor <=> d.amount_minor)
    AND (s.status <=> d.status)
    AND (CAST(s.note AS BINARY) <=> CAST(d.note AS BINARY))
    AND (s.updated_at <=> d.updated_at)
);
~~~

**Expected post-repair results:** source count 6, target count 6, `SUM` equals **3,349,000** on both sides, and **all three mismatch queries return 0 rows**. Log checked row counts, scope, timestamp, and operator—never write just “PASS.”

### 13.11. Step 10 — Re-Check Schema and Test a Business Invariant

~~~sql
SHOW CREATE TABLE verify_src_lab.orders;
SHOW CREATE TABLE verify_dst_lab.orders;

-- Lab rule: amount_minor >= 0 and status in allowed set.
SELECT COUNT(*) AS invalid_business_rows
FROM verify_dst_lab.orders
WHERE amount_minor < 0
   OR status NOT IN ('PENDING','PAID','REFUNDED','CANCELLED');
~~~

**Note:** returning 0 validates only that specific check, not external payment/student invariants outside the lab table. In a real MySQL → PostgreSQL migration, expand checks to cover schemas, constraints, charsets, and sequences.

### 13.12. Step 11 — Clean Up Only Owned Resources

Only after confirming ownership and zero shared usage:

~~~sql
-- DESTRUCTIVE DDL; run ONLY on authorized lab MySQL!
DROP TABLE verify_dst_lab.orders;
DROP TABLE verify_src_lab.orders;

-- DO NOT blindly DROP DATABASE as it may be shared.
-- DBA/lab owner reviews before dropping both schemas.
~~~

If using a dedicated pay-as-you-go lab RDS, release instances/snapshots/backups/DTS verification tasks **per approval and retention policies**; never delete shared VPCs/vSwitches/assets. Audit remaining charges for instances, paused DTS validation, OSS evidence, and log retention.

## 14. Alternative Tools: DataWorks, CMH, and Custom Verifiers

### 14.1. When to Choose DataWorks Data Comparison?

**DataWorks Data Comparison** supports:

- **Metric-based comparison**: counts, `MAX/MIN/AVG/SUM`, and **custom SQL metrics** with absolute/percentage thresholds.
- **Full-text comparison**: source-contained-in-destination or **row-by-row**, field mapping, and PK matching.
- Cross-datasource comparisons within supported permissions and networks.
- Per **2026-06-21** docs, nodes require **Serverless resource groups**; storing **full-text comparison** outputs requires an associated **MaxCompute** datasource.
- Configurable ignore rules such as **NULL vs. 0**, **NULL vs. empty**, numeric precision, and trailing zeros; any ignore rule must be **approved**, never flipped on just to force a PASS report.

DataWorks fits well when teams already run DataWorks schedules and need multi-table/metric checks. It does not magically solve **consistent logical snapshots**: you still need aligned checkpoints or write freezes.

### 14.2. When to Use Cloud Migration Hub Data Verification?

Per **Cloud Migration Hub — Data Verification (2026-06-02)**, CMH:

1. Installs a **verification agent** on a host reaching source/target (ECS recommended for security).
2. Configures data sources, verification plan, method, and agent.
3. Executes verification and gathers automated results.
4. Displays reports in the CMH Console.

CMH suits **database and object storage** validation in supported environments; it emphasizes lightweight/sampling and fast cutover verification. Never assume CMH proves **100% record-level equality** unless the selected plan and method genuinely support and execute it.

### 14.3. When Is a Custom Verifier Needed?

Building a custom verifier using JDBC/SQL drivers, read-only accounts, PK chunking, and canonical hashes makes sense when:

- Complex business invariants apply (multi-table ledgers, tenant isolation, composite keys).
- Complex MySQL → PostgreSQL mappings, schema transforms, or tokenization are involved.
- Strict PII rules forbid routing raw rows through third-party tools.
- Custom chunk checkpoints, idempotent repair tickets, or bespoke evidence formats are required.
- DTS verification skips objects (e.g., PK-less tables or unsupported links).

**A verifier must never trigger an outage.** Test on small datasets, cap concurrency/RPS, enforce query timeouts, use read-only TLS connections, scrub secrets from reports, and monitor load on both DBs.

## 15. Troubleshooting, Monitoring, and Cost Control

### 15.1. Common Discrepancy Remediation Table

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| Source count > target count during live migration | Incremental lag or full load still running | Inspect module state and checkpoints; do not edit data prematurely |
| Equal counts yet business reports missing orders | Missing PK offset by extra PK or value drift | Compare key sets and column values |
| Counts match by tenant yet status/amount differ | Different PKs inside same tenant or transform bug | Row-by-row compare and business invariants |
| DTS row-count PASS yet sampled fields fail | Row count skips field contents | Run full-field verification and drill down by PK |
| Full verify reports diffs during CDC lag | Both sides reflect different points in time | Wait for catch-up and re-verify on same logical cut |
| Incremental verify misses target-only edit | DTS incremental is source-driven | Audit destination writes; run full verification/reconciliation |
| DTS skips large table | >10,000 rows without PK/unique key | Design stable key or custom verifier |
| No incremental verification available | Missing PK/unique, unsupported link/mode/task | Check supported link/migration types and schema |
| Empty destination table unverified | DTS limitation | Reconcile separately post-full-load; inspect task state |
| Cannot create verification after task Completed | Product limitation | Schedule before Completed or use alternative tool |
| DTS full verification restarts | Migration/sync module restarted/paused | Check Task Management; re-run off-peak |
| Table stops after many mismatches | Exceeded 100,000 inconsistent rows | Fix migration/filter root cause, then re-verify |
| Console row count differs from SQL | Estimated `TABLE_ROWS` or differing snapshot | Run `COUNT(*)` under identical scope/snapshot |
| Duplicate business key only on target | Unique constraint/index dropped in migration | Verify schema, clean records, enforce constraint |
| Matching PKs yet differing money amounts | Precision/scale/transform bug or event ordering | Compare `DECIMAL`/minor units; review CDC |
| Timestamps shifted by 7 hours | UTC vs. local timezone/`TIMESTAMP` semantics | Compare UTC instants and fractional precision |
| Vietnamese text altered | Charset/collation/Unicode normalization drift | Compare bytes and policy-approved normalization |
| `NULL` comparisons miss diffs | Non-null-safe `=` / `<>` | Use MySQL `<=>` or target-engine equivalent |
| JSON text differs despite identical semantics | Key order / whitespace shifted | Canonicalize JSON per approved semantics |
| Schema verify flags hidden columns | Hidden columns/ordinal shifts | Compare logical schemas and inspect DTS details |
| Column rename triggers schema mismatch | DTS column mapping applied | Confirm expected mapping; avoid blind muting |
| Source receives writes post-freeze | Cron/queue/ETL/admin unstopped | NO-GO; stop all writers and capture fresh checkpoint |
| DTS lag near 0 yet PKs still missing | Lag metric isn't data equality; apply error/filter | Manual PK/field check; inspect task errors |
| Target holds unexpected extra rows | Dual writes or manual edits | Verify authority, declare NO-GO, audit target writes |
| Downloaded repair SQL includes `DELETE` | Tool proposes pruning extra target rows | **Never auto-run**; DBA review/approval + backup |
| Audit report empty when mismatches = 0 | DTS exports only inconsistent rows | Archive metadata, pass coverage, and checkpoint |
| Incremental report counts < raw events | DTS merges multiple DMLs per row | Do not compare directly with raw binlog event counts |
| Verification spikes slow SQL/CPU | Aggressive full scans/chunks, excess concurrency | Throttle RPS/MBps, run off-peak, verify indexes |
| Billed while task paused | Incremental verification bills when paused | Audit billing; terminate task per runbook |
| DataWorks compare lacks results | Missing MaxCompute result store or resource group | Configure Serverless group and storage per docs |
| Cutover done yet rollback risks losing new orders | Target already received destination-only writes | Prepare reverse reconciliation/compensation pre-switch |

### 15.2. Minimum Monitoring Dashboard

| Group | Metric / Alert | Meaning |
| --- | --- | --- |
| **DTS progress** | Full load %, incremental latency, task state | Is data movement healthy? |
| **DTS verification** | Status, full/field mismatches, incremental inconsistency | What verification proof exists? |
| **Coverage** | Tables verified/selected, failed/skipped, sampled % | Does PASS cover intended scope? |
| **Source DB** | CPU, IOPS, active connections, slow SQL, log retention | Is verification hurting live traffic? |
| **Target DB** | Apply rate, CPU/IOPS, errors, disk headroom | Can target catch up and serve traffic? |
| **Business** | Orders/tenant/day, ledger totals, orphan/duplicate count | Business-level integrity |
| **Cutover** | Source writes post-freeze, target writes post-GO | Any split-brain or rogue writers? |
| **Security** | Unauthorized logins, whitelist changes, DMS/DTS grants | Data and report protection |
| **Cost** | DTS verification, RDS CPU/storage/backup, ECS verifier, logs | Avoid forgotten resource bills |
| **Audit** | Last passing full/checkpoint compare, approvals, report expiry | Is evidence preserved and traceable? |

### 15.3. Securing the Verification Pipeline

- **Read-only DB accounts** for verifiers granting `SELECT` strictly on checked tables; DTS migration accounts hold separate task-scoped privileges.
- **Least-privilege RAM** separating report viewers from task modifiers/deleters.
- **VPC/private networking + TLS**, whitelisting only official DTS server CIDRs and authorized verifier ECS hosts; never expose DBs publicly.
- **KMS/Secrets Manager** for DB credentials, rotating post-migration per policy; keep secrets out of YAML and example snippets.
- Discrepancy reports can leak **PII, amounts, and secret fields**: prefer masked/hashed PKs, counts, and reason codes; store raw investigation rows in access-controlled storage with retention and audits.
- **DTS downloaded repair SQL** must pass code review, environment checks, and backup gates; running it on the wrong DB destroys live data.
- Enforce **data residency** by Region across migrated data, report storage, and ECS agents.
- Never route full RDS datasets over public APIs or dump canonical rows into logs.

### 15.4. Cost Estimation

Total cost extends beyond the verification service fee:

\[
C_{\text{total}} \approx
C_{\text{DTS validation}}+
C_{\text{RDS read/IO capacity}}+
C_{\text{compute verifier}}+
C_{\text{network}}+
C_{\text{reports/backup storage}}+
C_{\text{operations}}.
\]

DTS **row-count mode** and **schema check** may carry zero service fee per pricing docs, yet **extra DB reads, IOPS, and runtime** still consume paid capacity. Full-field sampling and incremental verification carry fees, and **paused** incremental tasks can still bill. For DataWorks/CMH, check account/Region pricing for Serverless resource groups, MaxCompute, ECS agents, and storage.

**Never crank verification speed to maximum during exams or peak checkout hours.** Balance **RPO/cutover deadlines** against the risk of degrading the source of truth.

## 16. Case Study and Self-Check Questions

### 16.1. Case Study: Migrating an Online Learning Platform

An enterprise migrates 200 million records from MySQL on ECS to Alibaba Cloud RDS MySQL using DTS full + incremental. Core tables are `students`, `courses`, `enrollments`, `orders`, and `payments`. Among 100 tenants, one tenant holds 60% of the data. Developers want minimal downtime; target RPO at cutover is near 0 with a rehearsed RTO. DTS reports 100% full migration and 0–2s incremental latency. Full row-count verification matches across all DTS-selected tables; however, **`audit_events` (3 million rows, no PK) was skipped**. Meanwhile, a target batch job inserted 250 rows into `orders` absent from the source.

**Analysis tasks:**

1. Why are **100% full migration + 100% row-count match** insufficient to sign GO?
2. Which tables lack verification coverage, and how should PK-less `audit_events` be handled?
3. Define the **scope contract**, checkpoints, schema mappings, and business invariants.
4. Contrast DTS **full/field sampling/incremental/schema** modes and what each fails to detect.
5. Choose **Default union** vs. **Source only** benchmark if extra target rows are forbidden; explain why.
6. Design a tenant/PK chunking strategy when a single tenant holds 60% of rows.
7. Design hash/field comparison rules for monetary values, JSON, timestamps, and `NULL`s.
8. Analyze the impact of the batch job writing 250 target-only rows; why might DTS incremental verification miss them?
9. Outline the process to freeze all writers, drain CDC to a final checkpoint, and compare both DBs at one anchor.
10. Design a report showing table counts, missing/extra PKs, field mismatches, and skipped/failed coverage.
11. Define GO criteria for `payments` (0 mismatches) vs. log retention policies where permitted.
12. Sketch rollback after the target accepts new orders: handling destination-only commits and external side effects.
13. Configure DTS/CloudMonitor alerts, reconciliation jobs, and export before the 30-day default report expiry.
14. Budget CPU/IOPS/network and paused incremental verification fees.
15. Establish sign-off workflow across DBA, app owner, and release lead.

**Expected conclusion:** **NO-GO** while **250 destination-only orders** remain unexplained and a critical/large table was skipped without alternate verification. Sign GO only after establishing authority, repairing the right side, re-verifying, and passing an audited cutover gate.

### 16.2. Lab / Assignment Grading Rubric

| Criterion | Evidence |
| --- | --- |
| Row-count pitfalls | Demonstrates equal counts with differing data |
| Scope & anchor | Explicit scope/PK mapping/snapshot/CDC watermark |
| Count checks | Exact `COUNT(*)` and tenant/chunk breakdowns |
| PK checks | Accurately identifies missing and extra keys |
| Field checks | NULL-safe and exact monetary comparisons |
| Hashing | Canonical encoding, chunking, and collision caveat |
| Schema | Types/keys/defaults/collation/constraints verified |
| Business | Orphans, duplicates, amount/ledger invariants checked |
| DTS | Full/incremental/schema modes, limits, and billing understood |
| Cutover | Writer freeze, final check, GO/NO-GO, rollback plan |
| Security | Read-only, private network, redacted reports |
| Operations | Alerts, performance, cleanup, audit report |

### 16.3. Self-Check Questions

1. Why do equal `COUNT(*)` values not guarantee two tables are identical?
2. What are the three key- and value-level mismatch categories?
3. Is InnoDB `information_schema.TABLE_ROWS` always an exact count?
4. While the source keeps accepting writes, does checking row counts in the same minute guarantee the same logical snapshot?
5. In MySQL, how do you compare two nullable values safely?
6. Why does `NOT IN` over subqueries containing `NULL` produce unexpected results?
7. Is a PK present only on the source considered missing or extra at the destination?
8. If PKs are regenerated during an engine change, what key should you join on?
9. Does 10% row sampling prove the remaining 90% has zero errors?
10. Which comparison modes does DTS Full Data Verification support?
11. Does DTS Incremental Data Verification detect rows edited directly on the destination?
12. Will DTS full verify a 20,000-row table lacking a PK or unique index?
13. Why must `tables verified` and `tables skipped` appear in the acceptance record?
14. Can DTS Incremental Verification be created standalone from the Data Verification list?
15. Why is a CloudMonitor subscription critical when enabling DTS alerts?
16. Does paused incremental verification still incur charges?
17. How does `Number of Records Completed` in Check Details differ from estimated `Total Number of Records`?
18. Why can a checksum built with `CONCAT_WS('|', ...)` produce false positives/negatives?
19. Does matching `SUM(amount)` prove no individual order was altered?
20. Can separate source and target RDS instances run a direct `JOIN source_table, target_table` query?
21. Why does snapshot isolation inside each DB not automatically produce a distributed snapshot?
22. Why does 100% DTS progress not replace business integrity checks?
23. During a post-cutover rollback after the target accepted writes, is flipping DNS back to source safe?
24. DataWorks Data Comparison compares row counts and full fields; what resources and limits apply?
25. How long are DTS inconsistency reports retained by default under 2026 docs?
26. Why does DTS-generated repair SQL require extra scrutiny on `DELETE` statements?
27. How should tolerance policies differ between payment data and telemetry logs?
28. Which signals prove the source was genuinely frozen before cutover?
29. Why is `CHECKSUM TABLE` invalid as cross-engine logical proof?
30. If DTS flags mismatches while replication lag is 2 seconds, in what order should you investigate?

**Answer key:** (1) Offsetting missing/extra rows or value diffs; (2) missing, extra, field mismatch; (3) no, often an estimate; (4) no; (5) `<=>`; (6) three-valued NULL logic; (7) missing at destination; (8) stable business/mapping key; (9) no; (10) row counts or sampled full fields; (11) no; (12) typically skipped when >10,000 rows and keyless; (13) proves coverage; (14) no; (15) DTS rules may not deliver alerts without subscribing; (16) yes; (17) actual verified vs. estimate; (18) skips NULLs / ambiguous delimiters; (19) no; (20) no, without federation/linked mechanisms; (21) each snapshot is local to one DB; (22) transfer status differs from data correctness; (23) no, due to target-only transactions; (24) Serverless resource group and MaxCompute for full compare outputs; (25) 30 days; (26) can delete valid records; (27) 0 critical mismatches for payments, approved tolerance for telemetry; (28) stopped/drained writers, audit logs, CDC checkpoint; (29) engine-dependent internals; (30) verify scope/anchor, wait for catch-up/reverify, drill down by PK/field.

## 17. Summary and Official Reference Documentation

### 17.1. Conclusion

**Data reconciliation is not asking “how many rows exist,” but proving source and destination agree at an identical anchor and satisfy business rules.** An auditable approach:

1. Establish **source of truth, scope, mappings, and logical cut**.
2. Compare counts by table/tenant/chunk as initial screening.
3. Diff missing/extra PKs and column values using NULL-safe/canonical rules.
4. Verify schemas, constraints, FKs, and ledger/business invariants.
5. Pair DTS Full/Incremental/Schema Verification or alternative tools while tracking **skipped objects** and billing.
6. Freeze source writes, drain apply checkpoints, run final reconciliation, and sign the gate.
7. During cutover, preserve audit trails/rollback plans and watch for destination-only writes.
8. Close tasks and retire the source only after **reconciliation + approval + the observation window**.

**A `PASS` report lacking snapshot/checkpoint anchors, scope, or coverage percentages is insufficient acceptance evidence.** Discrepancies can stem transiently from CDC lag or genuinely from data loss, mapping bugs, or dual writes; tell them apart by **comparing on the exact same logical cut at record granularity**.

### 17.2. Alibaba Cloud DTS Documentation

- [DTS — Configure data verification (2026-10-12)](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification)
- [DTS — View data verification details (2026-09-17)](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details)
- [DTS — What is data verification?](https://www.alibabacloud.com/help/en/dts/user-guide/what-is-data-verification)
- [DTS — Data verification billing methods](https://www.alibabacloud.com/help/en/dts/user-guide/billing-method-of-data-verification)
- [DTS — Data verification issues and common causes](https://www.alibabacloud.com/help/en/dts/support/data-validation-problem-set)
- [DTS — Data verification error codes](https://www.alibabacloud.com/help/en/dts/support/common-errors-and-troubleshooting/)
- [DTS — Data migration guide and process](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task)
- [DTS — Workload switchover procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1)
- [DTS — Switch workloads to the destination database](https://www.alibabacloud.com/help/en/dts/use-cases/switch-workloads-to-the-destination-database)
- [DTS — Incremental migration latency monitoring](https://www.alibabacloud.com/help/en/dts/user-guide/view-the-connection-status-and-performance-of-incremental-data-migration)
- [DTS — FAQ, schema/full/incremental task interplay](https://www.alibabacloud.com/help/en/dts/faq)

### 17.3. DataWorks, Cloud Migration Hub, and Database References

- [DataWorks — Data Comparison node (2026-06-21)](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-comparison)
- [DataWorks — How to configure Data Comparison node](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-comparison-new-node)
- [Cloud Migration Hub — Data Verification (2026-06-02)](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/data-verification)
- [MySQL — InnoDB consistent nonlocking reads](https://dev.mysql.com/doc/refman/8.4/en/innodb-consistent-read.html)
- [MySQL — Comparison operators and NULL-safe equality](https://dev.mysql.com/doc/refman/8.4/en/comparison-operators.html)
- [MySQL — TABLE_ROWS in Information Schema](https://dev.mysql.com/doc/refman/8.4/en/information-schema-tables-table.html)
- [PostgreSQL — IS DISTINCT FROM/NULL comparison semantics](https://www.postgresql.org/docs/current/functions-comparison.html)
