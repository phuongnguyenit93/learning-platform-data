# Designing Reconciliation Rules and Storing Discrepancy Evidence

## Learning Objectives

After this lesson, learners will be able to:

1. Design **reconciliation rules** checking consistency across sources, replicas, data layers, versions, and business periods; never confuse agreement between two tables with **absolute accuracy**.
2. Define **grain, join keys, expected entity set, units, statuses, time windows, and cutoffs** before comparing.
3. Distinguish **count**, **balance/sum**, **key-set**, and **record-level value** reconciliation; understand why matching totals do not prove every row matches.
4. Define outcomes **MATCH, VALUE_MISMATCH, MISSING_AT_TARGET, UNEXPECTED_AT_TARGET, AMBIGUOUS_KEY, NOT_COMPARABLE, NOT_READY, and ERROR** with appropriate evidence.
5. Persist **structured discrepancy evidence** containing rule ID/version, keys and scope, observed/reference values, discrepancy, data versions, timestamps, and reference sources; protect sensitive data.
6. Use **SQL/PostgreSQL** and **Java 17** to execute reconciliations, measure coverage, detect duplicate keys, prevent retry-induced result duplication, and support pipeline monitoring.

**Context:** This lesson belongs to the **Consistency** chapter of the **DATA_QUALITY** module. The module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than merely checking formats; learners practice data profiling, rules/metrics, anomaly detection, defective record handling, and pipeline monitoring with SQL/Java. Reconciliation is a way to verify **whether two or more representations of the same event/entity are compatible under a contract**.

## 1. Reconciliation Differs from Comparing Two Tables and Counting Row Differences

A system ingests payment events from a business service into an analytics warehouse:

```text
Payment Service (source)
    -> CDC / message broker
    -> staging
    -> warehouse (target)
    -> dashboard
```

Suppose in a locked window, the source emits **1,000 transactions**. The target warehouse stores **996 rows**. The row-count metric shows a gap of **4 rows**, yet fails to answer:

- **Which transactions** are missing at the target?
- Did transactions not belonging to the source appear at the target?
- Are there rows at the target with **matching keys yet wrong amounts or statuses**?
- Are source and target at **two different update milestones**?
- Are there **duplicate keys**, causing physical row counts to mask logical entity counts?
- Can discrepancies be extracted and re-verified three months later?

A more concrete scenario: source has 1,000 unique transactions; target contains 990 keys matching source and 6 keys outside source. Thus **10 source transactions are missing at target** and **6 unexpected transactions appeared at target**. The net row difference is only **4**, while imperfectly reconciled keys total **16**. Within the 990 shared keys, amount discrepancies may still exist.

**Full reconciliation must state clearly: what is compared, at what level, as of what time, which conclusions have sufficient evidence, and which discrepancies require handling.** Running separate `COUNT(*)` queries on two tables is only a preliminary check, not a substitute for detailed reconciliation.

### 1.1. Related Quality Dimensions

| Dimension | Specific Question |
| --- | --- |
| **Consistency** | Does the same transaction in source and target share the same status/amount per contract? |
| **Completeness** | Have all expected source transactions arrived at target? |
| **Validity** | Do keys, currencies, statuses, and dates belong to permitted domains? |
| **Uniqueness** | Is there exactly one row at the defined grain for each key? |
| **Timeliness** | Did data arrive before cutoff/SLA, or is it still within valid lag? |
| **Accuracy** | Are values proven true to reality via authoritative sources or independent documents? |

Two systems both recording **250,000 VND** do not by themselves prove the amount is accurate: both may have copied the same defect. In this lesson, reconciling two data layers primarily verifies **consistency**. When the reference source is an authoritative ledger or document, the rule can support **accuracy** assessment within a defined scope, yet you must not relabel it without reviewing source independence and authority.

## 2. Choosing the Right Reconciliation Level for the Goal

| Level | Compared Subject | Example | What It Detects | What It Cannot Prove |
| --- | --- | --- | --- | --- |
| **Count** | Physical rows or logical keys | Source 1,000, target 996 | Volume gap | Which rows are missing/wrong; losing 10 and gaining 10 yields equal counts |
| **Aggregate** | Total money, balances, min/max, status buckets | Daily/channel VND total | Aggregate metric drift | Two transactions off by +100 and -100 cancel out |
| **Key-set** | Business key sets | `tenant_id + transaction_id` | Missing/extra keys | Whether each key's field values match |
| **Row/field** | Fields of the same key/grain | Amount, status, currency | Specific field mismatches | Whether values match external real-world truth |
| **Sequence/event** | Event sets by sequence/offset | CDC LSN, event ID, manifest | Skips, replays, watermark drift | Business values are right without checking payloads |
| **Relationship** | Source–target linkages | Payment→order, line→order | Orphans, bad mappings, cardinality | Does not prove every relationship is business-valid |

An effective strategy typically runs **multiple layers**:

1. Confirm both sides are ready for the exact scope.
2. Measure `COUNT`/`SUM` to quickly detect widespread anomalies.
3. Compare key sets to locate missing/extra items.
4. Compare fields on **uniquely** matched keys.
5. Persist evidence and aggregate metrics sufficient for action; never infer row-level defects from a single aggregate FAIL.

### Why Checksums/Hashes Are Insufficient on Their Own?

Partition-level checksums efficiently spot differences yet require published **canonicalization**: row order, field order, numeric formatting, nulls, Unicode, encoding, delimiters, timestamps, timezones, and rounding rules. With collision-prone aggregate hashes, **matching hashes are not absolute mathematical proof**; even with strong hashes, results are only meaningful after normalizing to the same representation and scope.

For instance, never concatenate two values with an unescaped delimiter: `("ab","c")` and `("a","bc")` can yield identical strings when concatenated without escaping. Use type/length-prefixed encoding, stable field names, and schema versions. For sensitive data, hashes of IDs/addresses can still be brute-forced; consult security policies before logging them.

## 3. Reconciliation Contract

An implementable rule must answer the following questions:

| Component | Question | Illustrative Example |
| --- | --- | --- |
| `rule_id`, `rule_version` | Which logic and version are used? | `DQ.PAYMENT.SRC_DWH_RECON` / `2.1.0` |
| `source_dataset` / `target_dataset` | Which two representations are compared? | `source_payments` / `warehouse_payments` |
| **Grain** | What entity does one result correspond to? | One current payment transaction |
| **Business key** | Which join key guarantees uniqueness? | `(tenant_id, transaction_id)` |
| **Applicability** | Which records enter the expected set? | `SETTLED` transactions within period date |
| **Window** | By event time, ingestion time, or accounting date? | `business_date=2026-12-09` in specified zone |
| **Cutoff / snapshot** | As of what time are both sides evaluated? | `as_of=2026-12-10T05:00:00Z` |
| **Readiness** | Is all period data finalized? | Both manifests are `FINALIZED` |
| **Field mapping** | Which attributes are compared; status mapping? | `amount_vnd` and `payment_state` under shared definition |
| **Normalization** | How are currency, types, nulls, rounding handled? | Integer VND, no arbitrary tolerance relaxation |
| **Outcome policy** | What if keys/sources are missing or overlap? | `MISSING_AT_TARGET`, `AMBIGUOUS_KEY`, `NOT_READY` |
| **Action** | Which outcomes must block/quarantine or retry? | Block settlement report on material mismatch |
| **Owner / SLA** | Who is accountable and by when must it resolve? | Payments team, ingestion team, DWH steward |

### 3.1. Keys, Grain, and Cardinality Determine Correctness

A `transaction_id` may be unique only within a tenant or source; in that case join on `(tenant_id, transaction_id)`. If source rows are **payment events** while target rows are **current transaction balances**, you cannot join one-to-one directly: multiple events such as `AUTHORIZED`, `CAPTURED`, and `REFUNDED` can belong to one transaction.

Before reconciling, perform a justified grain transformation:

```text
Source: multiple events / transaction
  -> apply ordering, event type, version, and net-calculation policy
  -> 1 current-state record / transaction
  -> compare with target also at 1 record / transaction
```

If **multiple settlements occur for the same transaction**, include `settlement_id` or `settlement_cycle` in the key or aggregate to the right period. Never use `DISTINCT` arbitrarily to "deduplicate" because it can drop valid events that must be kept.

### 3.2. Statuses Must Be Compared by Semantics

Source has `CAPTURED`, target has `PAID`; they are equivalent **only if** an approved business mapping says so. If one side says `SETTLED` while the other says `AUTHORIZED`, that may be **transient update-version drift** or a real defect, depending on cutoff.

Persist `status_mapping_version`, event type, column semantics, and effective period. Never assume `UPPER(TRIM(status))` suffices when comparing systems with different vocabularies.

## 4. Time-Scoped Reconciliation: Windows, Watermarks, and Snapshots

Misaligned timing often manufactures **thousands of false discrepancies**. Distinguish:

- **Event time:** when the transaction/event actually occurred.
- **Business date:** business-attached date/period, usually depending on timezone and close rules.
- **Ingest/available time:** when source or target received, processed, and exposed data to consumers.
- **Valid time:** when a value version takes effect in business terms.
- **Recorded time:** when a version was persisted in the system.
- **Measurement as-of:** cutoff at which reconciliation reads data and references.

For instance, a transaction occurs at **23:58 on 09/12 Vietnam time** yet writes to the warehouse at 00:05 on 10/12. If source filters by `event_at` and target filters by `ingested_at`, the two sides are measuring **two different sets**.

### 4.1. Half-Open Windows

Express each period as `[start, end)`:

```text
2026-12-09 in Asia/Ho_Chi_Minh:
[2026-12-09T00:00:00+07:00, 2026-12-10T00:00:00+07:00)
```

In SQL, use `event_at >= start_at AND event_at < end_at`. Avoid `BETWEEN` for contiguous windows because it is inclusive on both ends and can double-count boundary events.

### 4.2. Watermarks Do Not by Themselves Prove Source Completeness

A watermark indicates the system **estimates/asserts it has processed events up to some point** per policy. It does not by itself prove every expected event ID arrived at target. Combine with:

- **Source manifest**: partition/ID sets, counts or end-of-period sequences, finalization status.
- **Target manifest**: processed partitions, commit IDs, ingested row counts, readiness state.
- **Snapshot version / CDC offset**: which progress level both datasets represent.
- **Grace period**: valid wait window for late-arriving events.
- **Reconciliation run ID**: an independent evaluation pass supporting retries and auditing.

Never emit `MISSING_AT_TARGET` immediately when source emits first while the target pipeline is still within SLA. While target is unfinalized, emit **`NOT_READY`/`WAITING_FOR_TARGET`** for that scope. Only after the approved cutoff and manifest completion confirmation can you conclude a key is missing at target.

### 4.3. Historical Snapshots and Reruns

If source/target tables are **updated in place**, recording `as_of` alone cannot reconstruct past data. You need immutable snapshots, version history, replayable CDC logs, or appropriate bitemporal tables.

When records are retroactively corrected:

- Preserve `run_id`, `rule_version`, `source_snapshot_id`, `target_snapshot_id`, and `as_of` of the old result.
- Persist **new run results** under the new version/cutoff, never deleting prior `MISMATCH` evidence.
- If a finalized report changes, publish `REVISED`/new version and downstream impact.

A discrepancy flagged in run 1 may turn into `MATCH` in run 2 after backfill, yet that **does not render run 1's verdict wrong**: run 1 described the state prior to remediation.

## 5. Classifying Outcomes to Avoid Confusing Defects with Missing Evidence

Rules should use a semantically clear set of outcomes:

| `outcome` | Condition | Conclusion / Investigation |
| --- | --- | --- |
| `MATCH` | Exactly one matched pair, same semantics, all compared fields match | No discrepancy detected under rule |
| `VALUE_MISMATCH` | Exactly one matched pair, sufficient inputs, at least one field differs | Record field-level diff and discrepancy magnitude |
| `MISSING_AT_TARGET` | Both scopes finalized, source key absent at target | Investigate ingest/filter/lost event |
| `UNEXPECTED_AT_TARGET` | Both scopes finalized, target key absent at source | Investigate stale/duplicate outside source, wrong partition/filter |
| `AMBIGUOUS_SOURCE` | Source has multiple rows for a key expected to be unique | Investigate source grain/uniqueness; do not compare values yet |
| `AMBIGUOUS_TARGET` | Target has multiple rows for a key expected to be unique | Investigate target replay/uniqueness |
| `AMBIGUOUS_BOTH` | Both sides have multiple candidates for one key | Resolve cardinality before comparing |
| `INCOMPLETE_KEY` | Missing key component, cannot join reliably | Route to completeness/ID rules |
| `NOT_COMPARABLE` | Missing comparable attribute, differing units, unmapped, or insufficient semantics | Never auto-label mismatch |
| `NOT_READY` | Snapshot/manifest on either side not yet finalized | Wait or retry per SLA |
| `ERROR` | Evaluation failed to execute due to technical error | Alert checking system |

**Some outcomes are data defects (`VALUE_MISMATCH`, duplicate keys), while others represent missing evidence (`NOT_READY`, `NOT_COMPARABLE`).** Never fold them into `PASS` to inflate rates, nor lump them into `FAIL` and blame source/target indiscriminately.

A rule can use a two-layer structure:

```text
evaluation_status: PASS | FAIL | SKIPPED | INDETERMINATE | ERROR
reconciliation_outcome: MATCH | VALUE_MISMATCH | MISSING_AT_TARGET | ...
```

For example, `VALUE_MISMATCH` typically maps to `FAIL`; `NOT_READY` maps to `INDETERMINATE`. Whether `MISSING_AT_TARGET` is a quality failure or within grace depends on **source/target finalization status**. If a partition-level evaluation returns `FAIL` due to count mismatch, never assume **every record in the partition** is wrong.

### 5.1. Decision Flow Order

```mermaid
flowchart TD
    A["Receive source snapshot, target snapshot, rule version"] --> B{"Both sides FINALIZED?"}
    B -->|No| C["NOT_READY: wait, monitor SLA"]
    B -->|Yes| D["Determine target set, grain, key"]
    D --> E{"Keys complete?"}
    E -->|No| F["INCOMPLETE_KEY"]
    E -->|Yes| G{"Row count per side for key"}
    G -->|"Source >1 / Target >1"| H["AMBIGUOUS_SOURCE / TARGET / BOTH"]
    G -->|"Source=1, Target=0"| I["MISSING_AT_TARGET"]
    G -->|"Source=0, Target=1"| J["UNEXPECTED_AT_TARGET"]
    G -->|"Source=1, Target=1"| K{"Same semantics/unit, sufficient inputs?"}
    K -->|No| L["NOT_COMPARABLE"]
    K -->|Yes| M{"Fields match?"}
    M -->|Yes| N["MATCH"]
    M -->|No| O["VALUE_MISMATCH + field evidence"]
```

## 6. Discrepancy Evidence: Sufficient to Reproduce and Remediate

**Evidence** explains *which data/rules produced the outcome*, not a vague `"different data"` string. A result contract should store:

| Category | Suggested Fields | Rationale |
| --- | --- | --- |
| **Identity** | `result_id`, `run_id`, `rule_id`, `rule_version` | Identifies the check and logic version |
| **Context** | `source_dataset`, `target_dataset`, `grain` | Clarifies what is being compared |
| **Reconciliation key** | `scope_type`, `scope_key` including `tenant_id`, `transaction_id` | Pinpoints the exact pair/event |
| **Snapshot** | `source_snapshot_id`, `target_snapshot_id`, `source_commit_id`, `target_commit_id` | Traces data on both sides |
| **Timing** | `window_start`, `window_end`, `as_of`, `evaluated_at` | Reproduces cutoff and period |
| **Outcome** | `outcome`, `reason_code`, `severity` | Explains and routes handling |
| **Field diff** | `field_path`, `source_value`, `target_value`, `difference` | Shows exact discrepancy |
| **Comparison rules** | `unit`, `normalizer_version`, `tolerance`, `status_mapping_version` | Documents which definitions applied |
| **Raw evidence** | `source_evidence_ref`, `target_evidence_ref`, `checksum_algorithm` | Traces documents/IDs/manifests when needed |
| **Impact** | `source_count`, `target_count`, `affected_keys_ref` | Distinguishes group-level vs row-level errors |
| **Remediation** | `owner`, `remediation_state`, `incident_id` | Tracks resolution work |

Fields depend on **scope**: a `PARTITION` result may record counts and sums, whereas a `ROW` result records field diffs. Never fabricate `source_value=0` when the source **lacks a record**; 0 can be a valid monetary amount. Use `null`, presence flags, and explicit `reason_code`s.

### 6.1. Example of a VALUE_MISMATCH Result

Example of a transaction present in both finalized sides yet differing in VND amount:

```json
{
  "result_id": "rec-20261210-a|payment-recon-v2|tenant-A|TX-18",
  "run_id": "rec-20261210-a",
  "rule_id": "DQ.PAYMENT.SRC_DWH_RECON",
  "rule_version": "2.1.0",
  "dimension": "CONSISTENCY",
  "source_dataset": "source_payments",
  "target_dataset": "warehouse_payments",
  "source_snapshot_id": "src-20261209-final-v1",
  "target_snapshot_id": "dwh-20261209-final-v1",
  "scope_type": "ROW",
  "scope_key": {
    "tenant_id": "tenant-A",
    "transaction_id": "TX-18"
  },
  "window_start": "2026-12-08T17:00:00Z",
  "window_end": "2026-12-09T17:00:00Z",
  "as_of": "2026-12-10T05:00:00Z",
  "outcome": "VALUE_MISMATCH",
  "reason_code": "AMOUNT_DIFFERENCE",
  "field_differences": [
    {
      "field": "amount_vnd",
      "source_value": "250000",
      "target_value": "240000",
      "unit": "VND",
      "difference_target_minus_source": "-10000",
      "tolerance": "0"
    }
  ],
  "source_evidence_ref": "src-event-TX-18-final",
  "target_evidence_ref": "dwh-row-TX-18-v1",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "severity": "HIGH"
}
```

In this example, `difference_target_minus_source = 240000 - 250000 = -10000` VND; the **difference sign convention** must remain consistent across the entire system. You cannot assert which side is wrong solely because two values differ. If source is a verified/approved operational record, you may prioritize investigating target; yet evidence is still needed before fixing.

### 6.2. Evidence for MISSING and UNEXPECTED

When a key is missing at target, persist:

- Source key, source snapshot, and **evidence that the source record exists**.
- Target snapshot, finalized manifest, cutoff, and target filter criteria.
- `source_row_ref` and a **query or `evidence_ref`** reproducing the key's absence in the target snapshot.
- Never invent `target_value=0` or mock a target record.

For `UNEXPECTED_AT_TARGET`, confirm **the expected source set is complete**, rather than calling rows "extra at target" when source is missing a partition.

### 6.3. Storing Evidence Safely and Efficiently

Never embed full payloads containing PII/sensitive data in dashboards or logs:

- Store **technical keys**, field paths, diff flags, summary figures, and minimal attributes.
- For addresses, phone numbers, customer IDs, or documents, store an `evidence_ref` to an access-controlled, encrypted store with retention policies.
- If using hashes/HMACs, document generation logic, key version, and guessing risks on small domains; **hashing does not automatically anonymize**.
- For millions of discrepancies, store **totals, scope, and references to full key sets**, placing samples in reports only with explicit sampling methods.
- Consider checksums of **immutable artifacts** or version IDs to detect tampered evidence; retain provenance and retention lifecycles.

## 7. Reconciliation Metrics: Defining Exact Numerators and Denominators

Let:

- `S`: set of unique logical keys in finalized source.
- `T`: set of unique logical keys in finalized target.
- `M = S ∩ T`: set of keys present on both sides.
- `C ⊆ M`: set of keys matched **uniquely on both sides**, having complete attributes/units and comparable.
- `E ⊆ C`: set of comparable keys where all fields match.
- `D = C \ E`: set of comparable keys with mismatches.

Metrics to publish clearly:

\[
\text{Key presence coverage}=\frac{|S\cap T|}{|S|},
\quad |S|>0.
\]

\[
\text{Comparison coverage}=\frac{|C|}{|S|},
\quad |S|>0.
\]

\[
\text{Match rate on comparable}=\frac{|E|}{|C|},
\quad |C|>0.
\]

\[
\text{Mismatch rate on comparable}=\frac{|D|}{|C|},
\quad |C|>0.
\]

Also report `missing_at_target_count=|S\setminus T|` and `unexpected_at_target_count=|T\setminus S|`, along with duplicate key counts and unevaluable sets. When `|S|=0` or `|C|=0`, the corresponding rate is **undefined**, never arbitrarily set to 100% perfect.

### 7.1. Metric Example Avoiding Denominator Traps

Source has **1,000 unique transaction keys**. Target has **996 unique keys**:

- **990** keys appear on both sides.
- **10** source keys are missing at target.
- **6** keys exist only at target.
- Among the 990 shared keys, **965** match on all fields, **15** have value mismatches, and **10** cannot be compared due to missing info or mismatched units.

Then:

| Metric | Calculation | Result |
| --- | --- | ---: |
| Key presence coverage | `990 / 1000` | 99% |
| Comparison coverage | `(965+15)/1000` | 98% |
| Match rate on comparable set | `965 / 980` | ~98.47% |
| Mismatch rate on comparable set | `15 / 980` | ~1.53% |
| Missing at target | `1000 - 990` | 10 keys |
| Unexpected at target | `996 - 990` | 6 keys |

**Do not** call `965 / 1000 = 96.5%` the "accuracy rate of all transactions" when 20 keys lacked full comparison and source/target are merely two copies. **Do not** say target missed only 4 transactions from count gap `1000 - 996`, because the 6 extra target keys mask truly dropped source keys.

### 7.2. Matching Aggregates Do Not Guarantee Row-Level Match

Example:

```text
            TX-A     TX-B     Total
Source:     100       200      300
Target:     120       180      300
```

`SUM`s match yet **both rows** diverge from source. Similarly, `COUNT(*)` matches if one key is dropped and a different key is added. Therefore, `COUNT/SUM` serves primarily as a fast signal or dedicated aggregate rule; record-level guarantees require comparing key sets and field values.

## 8. PostgreSQL: Table Model and Prerequisites

Assume each side stores **current-state snapshots per transaction**, not event logs:

```text
source_payments(
    source_row_id       BIGINT,
    snapshot_id         TEXT,
    business_date       DATE,
    tenant_id           TEXT,
    transaction_id      TEXT,
    amount_vnd          NUMERIC(18,0),
    currency            TEXT,
    payment_state       TEXT,
    available_at        TIMESTAMPTZ
)

warehouse_payments(
    target_row_id       BIGINT,
    snapshot_id         TEXT,
    business_date       DATE,
    tenant_id           TEXT,
    transaction_id      TEXT,
    amount_vnd          NUMERIC(18,0),
    currency            TEXT,
    payment_state       TEXT,
    available_at        TIMESTAMPTZ
)

reconciliation_manifest(
    side                TEXT,   -- SOURCE or TARGET
    snapshot_id         TEXT,
    business_date       DATE,
    status              TEXT,   -- FINALIZED, OPEN ...
    published_at        TIMESTAMPTZ,
    expected_key_count  BIGINT
)
```

Lab assumptions:

1. `business_date` has been consistently derived from the business calendar and timezone.
2. Both tables use **integer VND**, and `payment_state` is normalized under the same `status_mapping_version`.
3. `snapshot_id` is immutable and readable later; `available_at` indicates row readiness prior to cutoff.
4. `reconciliation_manifest` is published by a period-governance component; `FINALIZED` **does not merely mean the table has a few rows**.
5. To evaluate **the expected set**, the manifest must guarantee source emitted all objects for the period; if source is incomplete, missing/extra outcomes cannot be treated as final.

### 8.1. Checking Readiness Before Reconciling

```sql
WITH params AS (
    SELECT DATE '2026-12-09' AS business_date,
           TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
)
SELECT
    p.business_date,
    EXISTS (
        SELECT 1
        FROM reconciliation_manifest AS m
        WHERE m.side = 'SOURCE'
          AND m.snapshot_id = 'src-20261209-final-v1'
          AND m.business_date = p.business_date
          AND m.status = 'FINALIZED'
          AND m.published_at <= p.as_of
    ) AS source_ready,
    EXISTS (
        SELECT 1
        FROM reconciliation_manifest AS m
        WHERE m.side = 'TARGET'
          AND m.snapshot_id = 'dwh-20261209-final-v1'
          AND m.business_date = p.business_date
          AND m.status = 'FINALIZED'
          AND m.published_at <= p.as_of
    ) AS target_ready
FROM params AS p;
```

If either flag is `false`, mark the run **`NOT_READY`**, log reason and deadline/retry, and **never** report 0 `MISMATCH` rows as "everything passes." If manifests have multiple overlapping `FINALIZED` entries or retroactive edits, add manifest ID/version and as-of selection rules; `EXISTS` merely illustrates minimal readiness.

## 9. PostgreSQL: FULL OUTER JOIN Reconciliation Without Multiplying Duplicate Keys

**Critical trap:** Joining two tables directly on keys when source has 2 duplicates and target has 3 duplicates produces **6 pairs**. Counting those as six discrepancies measures a Cartesian product from wrong cardinality, not six real transactions.

**Group by key and count candidates first**, comparing values only when each side has exactly one row.

```sql
-- Run only when both source/target manifests are FINALIZED and share scope.
WITH source_scoped AS (
    SELECT *
    FROM source_payments
    WHERE snapshot_id = 'src-20261209-final-v1'
      AND business_date = DATE '2026-12-09'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
),
target_scoped AS (
    SELECT *
    FROM warehouse_payments
    WHERE snapshot_id = 'dwh-20261209-final-v1'
      AND business_date = DATE '2026-12-09'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
),
source_grouped AS (
    SELECT
        tenant_id, transaction_id,
        COUNT(*) AS source_row_count,
        MIN(source_row_id) AS source_row_id,
        MIN(amount_vnd) AS source_amount_vnd,
        MIN(currency) AS source_currency,
        MIN(payment_state) AS source_state
    FROM source_scoped
    GROUP BY tenant_id, transaction_id
),
target_grouped AS (
    SELECT
        tenant_id, transaction_id,
        COUNT(*) AS target_row_count,
        MIN(target_row_id) AS target_row_id,
        MIN(amount_vnd) AS target_amount_vnd,
        MIN(currency) AS target_currency,
        MIN(payment_state) AS target_state
    FROM target_scoped
    GROUP BY tenant_id, transaction_id
),
reconciled AS (
    SELECT
        COALESCE(s.tenant_id, t.tenant_id) AS tenant_id,
        COALESCE(s.transaction_id, t.transaction_id)
            AS transaction_id,
        s.source_row_count,
        t.target_row_count,
        s.source_row_id,
        t.target_row_id,
        s.source_amount_vnd,
        t.target_amount_vnd,
        s.source_currency,
        t.target_currency,
        s.source_state,
        t.target_state,
        CASE
            WHEN COALESCE(s.tenant_id, t.tenant_id) IS NULL
              OR BTRIM(COALESCE(s.tenant_id, t.tenant_id)) = ''
              OR COALESCE(s.transaction_id, t.transaction_id) IS NULL
              OR BTRIM(
                    COALESCE(s.transaction_id, t.transaction_id)
                 ) = ''
                THEN 'INCOMPLETE_KEY'
            WHEN s.source_row_count > 1
             AND t.target_row_count > 1
                THEN 'AMBIGUOUS_BOTH'
            WHEN s.source_row_count > 1
                THEN 'AMBIGUOUS_SOURCE'
            WHEN t.target_row_count > 1
                THEN 'AMBIGUOUS_TARGET'
            WHEN s.source_row_count IS NULL
                THEN 'UNEXPECTED_AT_TARGET'
            WHEN t.target_row_count IS NULL
                THEN 'MISSING_AT_TARGET'
            WHEN s.source_amount_vnd IS NULL
              OR t.target_amount_vnd IS NULL
              OR s.source_currency IS NULL
              OR t.target_currency IS NULL
              OR s.source_state IS NULL
              OR t.target_state IS NULL
                THEN 'NOT_COMPARABLE'
            WHEN s.source_currency <> t.target_currency
                THEN 'VALUE_MISMATCH'
            WHEN s.source_currency <> 'VND'
                THEN 'NOT_COMPARABLE'
            WHEN s.source_amount_vnd <> t.target_amount_vnd
              OR s.source_state <> t.target_state
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS outcome
    FROM source_grouped AS s
    FULL OUTER JOIN target_grouped AS t
      ON s.tenant_id = t.tenant_id
     AND s.transaction_id = t.transaction_id
)
SELECT
    tenant_id,
    transaction_id,
    source_row_count,
    target_row_count,
    source_row_id,
    target_row_id,
    source_amount_vnd,
    target_amount_vnd,
    source_currency,
    target_currency,
    source_state,
    target_state,
    outcome,
    CASE
        WHEN outcome = 'VALUE_MISMATCH'
         AND source_currency = 'VND'
         AND target_currency = 'VND'
         AND source_amount_vnd IS NOT NULL
         AND target_amount_vnd IS NOT NULL
        THEN target_amount_vnd - source_amount_vnd
    END AS delta_target_minus_source_vnd
FROM reconciled
ORDER BY tenant_id NULLS FIRST, transaction_id NULLS FIRST;
```

**Explanation:**

1. `source_grouped` and `target_grouped` guarantee **one row per key group**. `MIN` of business fields is only compared when `COUNT(*)=1`; for groups with multiple rows, outcome is `AMBIGUOUS` and `MIN` is never treated as truth.
2. `FULL OUTER JOIN` exposes both source-only and target-only keys. Using `INNER JOIN` would hide missing/unexpected errors.
3. `INCOMPLETE_KEY` is handled separately. When a key component is missing, SQL does not join `NULL = NULL`; never group two ID-less rows as the same transaction. Additional row-level source results may be needed to pinpoint individual key-less records.
4. For differing currencies, flag currency mismatch or `NOT_COMPARABLE` per business policy. In this example, differing currencies yield `VALUE_MISMATCH`; if both share a non-VND currency, the VND rule yields `NOT_COMPARABLE`. Never convert VND/USD using today's rate.
5. Compute `delta_target_minus_source_vnd` only when both are VND and have amounts; never assign 0 to a missing row.
6. If both sides share null in `payment_state`, that is **not MATCH evidence**: outcome `NOT_COMPARABLE` lets separate completeness rules identify the cause.

**Important limitation:** `source_row_id`/`target_row_id` are stored for evidence lookup, not necessarily as business keys. The query assumes `tenant_id` and `transaction_id` are strings free of unapproved normalization differences. If one side has `' TX-1 '` and the other `'TX-1'`, an explicit versioned key-normalization policy is needed; never arbitrarily trim or cast to integer losing leading zeros.

### 9.1. Storing Field-Level Differences in the Result Layer

For each `VALUE_MISMATCH` row, instead of logging `"row differs"`, build a JSONB object of differing fields:

```sql
-- Assumes CTE reconciled from the query above exists.
SELECT
    tenant_id, transaction_id, outcome,
    (
        CASE WHEN source_amount_vnd IS DISTINCT FROM target_amount_vnd
             THEN jsonb_build_object(
                 'amount_vnd', jsonb_build_object(
                     'source', source_amount_vnd,
                     'target', target_amount_vnd,
                     'delta_target_minus_source',
                       CASE WHEN source_amount_vnd IS NOT NULL
                              AND target_amount_vnd IS NOT NULL
                         THEN target_amount_vnd - source_amount_vnd
                       END
                 )
             )
             ELSE '{}'::jsonb END
    ) ||
    (
        CASE WHEN source_currency IS DISTINCT FROM target_currency
             THEN jsonb_build_object(
                 'currency', jsonb_build_object(
                     'source', source_currency, 'target', target_currency
                 )
             )
             ELSE '{}'::jsonb END
    ) ||
    (
        CASE WHEN source_state IS DISTINCT FROM target_state
             THEN jsonb_build_object(
                 'payment_state', jsonb_build_object(
                     'source', source_state, 'target', target_state
                 )
             )
             ELSE '{}'::jsonb END
    ) AS field_differences
FROM reconciled
WHERE outcome = 'VALUE_MISMATCH';
```

`IS DISTINCT FROM` in PostgreSQL treats `NULL` as a distinct comparable value (`NULL` vs non-null returns `true`), useful for displaying **representation differences**. Yet **outcome classification** must still respect completeness and comparability: **never use null differences alone to conclude a transaction is factually wrong**, if source is unfinalized or fields are optional.

In operations, store `field_differences` in a results table exposing only publishable attributes. For sensitive data, replace raw values with `source_evidence_ref`, `target_evidence_ref`, and a `values_differ=true` flag.

### 9.2. SQL Checking Counts and Monetary Sums per Partition

```sql
WITH source_totals AS (
    SELECT
        business_date,
        COUNT(*) AS source_rows,
        COUNT(DISTINCT (tenant_id, transaction_id))
            AS source_distinct_keys,
        SUM(amount_vnd) AS source_sum_vnd
    FROM source_payments
    WHERE snapshot_id = 'src-20261209-final-v1'
      AND business_date = DATE '2026-12-09'
      AND currency = 'VND'
    GROUP BY business_date
),
target_totals AS (
    SELECT
        business_date,
        COUNT(*) AS target_rows,
        COUNT(DISTINCT (tenant_id, transaction_id))
            AS target_distinct_keys,
        SUM(amount_vnd) AS target_sum_vnd
    FROM warehouse_payments
    WHERE snapshot_id = 'dwh-20261209-final-v1'
      AND business_date = DATE '2026-12-09'
      AND currency = 'VND'
    GROUP BY business_date
)
SELECT
    COALESCE(s.business_date, t.business_date) AS business_date,
    s.source_rows, t.target_rows,
    s.source_distinct_keys, t.target_distinct_keys,
    s.source_sum_vnd, t.target_sum_vnd,
    t.target_sum_vnd - s.source_sum_vnd AS delta_sum_vnd
FROM source_totals AS s
FULL OUTER JOIN target_totals AS t
  USING (business_date);
```

This is a **separate aggregate rule** for `currency='VND'` data. Rows with `currency=NULL` or non-VND need separate rules/reports; `SUM` skips `NULL` amounts, so **equal sums do not prove both sides have all amounts**. `COUNT(DISTINCT (tenant_id,transaction_id))` counts distinct keys in query scope, while records with missing keys must be counted by a separate completeness rule. Never conclude an entire partition passes solely from matching counts/sums.

When source or target has **zero rows** for a period, that side's aggregate CTE produces no row, yielding `NULL` rather than zero; consult the **expected manifest** to distinguish valid empty partitions from unarrived partitions.

## 10. Java 17: Reconciling Key Sets and Typed Fields

The Java snippet below receives **two record sets from finalized snapshots**, groups by `(tenantId,transactionId)`, identifies missing/unexpected, duplicate keys, and mismatches. Values from duplicate records are never used as comparison evidence.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class PaymentReconciliation {
    enum Outcome {
        MATCH, VALUE_MISMATCH, MISSING_AT_TARGET,
        UNEXPECTED_AT_TARGET, AMBIGUOUS_SOURCE,
        AMBIGUOUS_TARGET, AMBIGUOUS_BOTH,
        INCOMPLETE_KEY, NOT_COMPARABLE, NOT_READY
    }

    record Key(String tenantId, String transactionId) {}

    record Payment(
        String rowRef,
        String tenantId,
        String transactionId,
        String currency,
        BigDecimal amountVnd,
        String state
    ) {
        Key key() { return new Key(tenantId, transactionId); }
    }

    record Result(
        Key key, Outcome outcome, int sourceRows, int targetRows,
        BigDecimal differenceTargetMinusSource,
        List<String> differingFields
    ) {}

    static Map<Key, List<Payment>> group(List<Payment> rows) {
        Map<Key, List<Payment>> groups = new HashMap<>();
        for (Payment row : rows) {
            groups.computeIfAbsent(
                row.key(), unused -> new ArrayList<>()
            ).add(row);
        }
        return groups;
    }

    static boolean missing(String text) {
        return text == null || text.isBlank();
    }

    static List<Result> compare(
        List<Payment> source, List<Payment> target,
        boolean sourceFinalized, boolean targetFinalized
    ) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(target);

        // In applications, record NOT_READY at run/partition scope.
        if (!sourceFinalized || !targetFinalized) {
            return List.of(new Result(
                null, Outcome.NOT_READY, 0, 0, null, List.of()
            ));
        }

        Map<Key, List<Payment>> src = group(source);
        Map<Key, List<Payment>> dst = group(target);
        Set<Key> keys = new HashSet<>(src.keySet());
        keys.addAll(dst.keySet());

        List<Result> results = new ArrayList<>();
        for (Key key : keys) {
            List<Payment> sRows = src.getOrDefault(key, List.of());
            List<Payment> tRows = dst.getOrDefault(key, List.of());
            int sc = sRows.size(), tc = tRows.size();
            Outcome outcome;
            BigDecimal difference = null;
            List<String> differing = new ArrayList<>();

            if (missing(key.tenantId())
                    || missing(key.transactionId())) {
                outcome = Outcome.INCOMPLETE_KEY;
            } else if (sc > 1 && tc > 1) {
                outcome = Outcome.AMBIGUOUS_BOTH;
            } else if (sc > 1) {
                outcome = Outcome.AMBIGUOUS_SOURCE;
            } else if (tc > 1) {
                outcome = Outcome.AMBIGUOUS_TARGET;
            } else if (sc == 0) {
                outcome = Outcome.UNEXPECTED_AT_TARGET;
            } else if (tc == 0) {
                outcome = Outcome.MISSING_AT_TARGET;
            } else {
                Payment a = sRows.get(0);
                Payment b = tRows.get(0);
                if (missing(a.currency()) || missing(b.currency())
                        || missing(a.state()) || missing(b.state())
                        || a.amountVnd() == null
                        || b.amountVnd() == null) {
                    outcome = Outcome.NOT_COMPARABLE;
                } else {
                    if (!a.currency().equals(b.currency())) {
                        differing.add("currency");
                    }
                    if (!a.state().equals(b.state())) {
                        differing.add("payment_state");
                    }
                    if ("VND".equals(a.currency())
                            && "VND".equals(b.currency())) {
                        difference =
                            b.amountVnd().subtract(a.amountVnd());
                        if (difference.compareTo(BigDecimal.ZERO) != 0) {
                            differing.add("amount_vnd");
                        }
                    } else if (a.currency().equals(b.currency())) {
                        // Example supports only VND contract.
                        outcome = Outcome.NOT_COMPARABLE;
                        results.add(new Result(
                            key, outcome, sc, tc, null, List.of()
                        ));
                        continue;
                    }
                    outcome = differing.isEmpty()
                        ? Outcome.MATCH : Outcome.VALUE_MISMATCH;
                }
            }
            results.add(new Result(
                key, outcome, sc, tc, difference,
                List.copyOf(differing)
            ));
        }
        return results;
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            new Payment("src-1", "tenant-A", "TX-1",
                "VND", new BigDecimal("250000"), "SETTLED"),
            new Payment("src-2", "tenant-A", "TX-2",
                "VND", new BigDecimal("100000"), "SETTLED")
        );
        List<Payment> target = List.of(
            new Payment("dwh-1", "tenant-A", "TX-1",
                "VND", new BigDecimal("240000"), "SETTLED"),
            new Payment("dwh-3", "tenant-A", "TX-3",
                "VND", new BigDecimal("50000"), "SETTLED")
        );
        for (Result result : compare(source, target, true, true)) {
            System.out.println(
                result.key() + " -> " + result.outcome()
                    + " fields=" + result.differingFields()
            );
        }
        // TX-1: VALUE_MISMATCH amount_vnd
        // TX-2: MISSING_AT_TARGET
        // TX-3: UNEXPECTED_AT_TARGET
    }
}
```

**Implementation notes:**

- `BigDecimal` and `compareTo` compare exact decimal values per measurement rules; using `double` for transactions introduces unwanted precision drift.
- `HashMap`/`HashSet` do not guarantee iteration order; example results do not depend on order. When deterministic ordering is needed, sort by normalized key before persisting evidence or computing hashes.
- `NOT_READY` is returned at **run/partition scope**, rather than generating an error record for every source row.
- The illustrative code stores `differingFields` rather than logging sensitive transaction payloads. In operations, add `rule_version`, snapshots, cutoffs, evidence references, and `result_id` in the persistence layer.
- Do not load huge datasets into one process's memory like this example; at scale use partitioned SQL/Spark, sort-merge joins, spill controls, and checkpoints. For streaming, define watermark policies and finalization states.

### 10.1. SQL–Java Equivalence Must Be Tested

Discrepancies between engines can stem from:

1. `SQL BTRIM` and `Java String.isBlank()` do not cover the exact same set of Unicode whitespace characters.
2. Java `BigDecimal.equals` differs from `compareTo` on scale, whereas PostgreSQL `NUMERIC` compares numeric value.
3. SQL collation/case sensitivity and Java `String.equals` follow different rules.
4. Timestamps representing the same instant serialized with different offsets/formats.
5. Status mapping rules and reference versions out of sync.

Boundary tests should cover `NULL`, blank keys, keys with leading zeros, 2×3 duplicates, differing currencies, zero amounts, negative amounts valid for certain transaction types, out-of-order events, and late snapshots. Never treat both engines returning `MATCH` as proof of accuracy if both read the same flawed inputs.

## 11. Persisting Reconciliation Results in a Controlled Evidence Store

A design separating **run summary**, **rule results**, and **evidence details**:

```text
dq_reconciliation_runs(
    run_id,
    rule_id,
    rule_version,
    source_snapshot_id,
    target_snapshot_id,
    window_start,
    window_end,
    as_of,
    source_manifest_id,
    target_manifest_id,
    run_status,
    started_at,
    finished_at
)

dq_reconciliation_results(
    result_id,
    run_id,
    scope_type,
    scope_key,
    outcome,
    reason_code,
    severity,
    source_row_count,
    target_row_count,
    evidence_ref,
    evaluated_at
)

dq_reconciliation_evidence(
    evidence_ref,
    field_differences,
    source_row_refs,
    target_row_refs,
    normalization_version,
    comparison_policy,
    storage_version
)
```

**Uniqueness constraint:** One active outcome per `(run_id, rule_id, scope_type, canonical_scope_key)`, or `result_id` deterministically built from those components using stable encoding. If the same key is persisted multiple times due to job retries, dashboards inflate failure counts. Use idempotent keys with `UPSERT/MERGE` or immutable logs with active-revision selection.

**Do not overwrite old evidence when data is fixed.** After backfill, record a new `run_id` or revision, linking old and new incident records. If the same run must be retried due to execution failure, version attempts and designate one completed attempt as active; never sum all attempts into metrics.

**Immutability controls:** `FINALIZED` runs should point to snapshots/manifests/evidence that cannot be silently edited. If the evidence store has retention limits, keep sufficient metadata to explain results when detailed evidence expires; balance audit requirements against data-deletion policies.

## 12. Handling Discrepancies and Pipeline Monitoring

```mermaid
flowchart TD
    A["Source / target + period manifests"] --> B["Readiness + cutoff + rule version"]
    B -->|Not finalized| C["NOT_READY: wait, retry, and monitor SLA"]
    B -->|Finalized| D["Profile grain, keys, COUNT/SUM"]
    D --> E["Key-set reconciliation"]
    E --> F["Field comparison on unique keys"]
    F --> G["Persist evidence, outcomes, metrics"]
    G --> H{"Risk level and outcome"}
    H -->|Critical MISMATCH| I["Quarantine dependent jobs / investigate"]
    H -->|MISSING / UNEXPECTED| J["Check ingest, mapping, source readiness"]
    H -->|AMBIGUOUS| K["Fix uniqueness / grain / version"]
    H -->|MATCH| L["Allow downstream per policy"]
    I --> M["Verify, fix at right source, backfill"]
    J --> M
    K --> M
    M --> N["Re-evaluate new snapshot/run"]
    G --> O["Monitoring + SLO + audit report"]
```

### 12.1. Do Not Arbitrarily Pick Which Side Is "Right"

A mismatch can arise because:

- Source updated while CDC stalled, so target lacks the latest version.
- ETL transformation multiplied or dropped records.
- Source and target models define gross/net or statuses differently.
- Join keys lacked tenant/partition, pairing wrong transactions.
- Source values were wrong while target holds accurate older evidence.
- One side finalized the period while the other still holds provisional data.

Hence **never blindly run `UPDATE target SET amount = source.amount`** just to clear alerts. Identify the authoritative side for **the attribute and point in time**, investigate root cause, approve fixes, and save correction evidence.

### 12.2. Choosing the Appropriate Quarantine Scope

A transaction with `VALUE_MISMATCH` on settlement amount may need isolation from **financial reports**, yet remain in the transaction table for investigation. A `MISSING_AT_TARGET` row can trigger controlled replay/backfill. For `AMBIGUOUS_TARGET`, fix idempotency or target keys before reloading; blind replays worsen duplication.

Never drop defective records from measurement sets to prettify rates. After quarantine, dashboards should still show **reconciliation across the entire expected source set** and separately report **the subset eligible for downstream consumption**.

### 12.3. Signals and Alerts

| Metric | Question | Notes |
| --- | --- | --- |
| `source_expected_keys` | How many keys were expected from source this period? | Requires trustworthy manifest |
| `target_observed_keys` | How many logical keys exist at target? | Do not confuse with physical row count |
| `missing_at_target_count` | How many source keys have not reached target past cutoff? | Conclude only once both sides finalized |
| `unexpected_at_target_count` | How many target keys fall outside finalized source? | Investigate whether source was complete |
| `ambiguous_key_groups` | How many keys have duplicates or ambiguous references? | Separate group count from excess row count |
| `comparison_coverage` | Proportion of source keys whose values could be compared? | Publish alongside denominator |
| `mismatch_rate` | Proportion mismatched within comparable set? | Exclude `NOT_READY` |
| `sum_abs_amount_difference` | Sum of absolute transaction-level amount gaps? | Prevents positive/negative cancellation; sum only on comparable |
| `ready_lag` | How late did source/target declare finalized status? | Pipeline timeliness signal |
| `quarantine_backlog` | How many unresolved cases remain, and how old? | Do not double-count the same incident across runs |
| `reconciliation_revision_count` | How many periods required re-evaluation? | Tracks late data, rule changes, and restatements |

A useful alert carries `rule_id`, version, source/target, period, cutoff, counts, denominators, discrepancy magnitude, manifests, owner, and permissioned evidence links. Illustrative thresholds like `0.1%` or `1%` **are not universal defaults**; monetary transactions may require blocking on a single material discrepancy. For lossy telemetry logs, thresholds and responses differ.

### 12.4. Preventing False Alerts When Sources Are Unfinalized

Distinguish `NO_DATA`, `NOT_READY`, and `MATCH`:

- `NO_DATA`: finalized manifest confirms 0 expected objects for the period, not a query returning empty due to connection error.
- `NOT_READY`: at least one side lacks proof the period completed.
- `MATCH`: both sides have eligible comparable objects passing the rule; or some aggregate rules may emit **EMPTY_BOTH_EXPECTED** if empty periods are valid.

Never treat **zero error rows** as **reconciliation succeeded** when the run timed out, failed to write results, or had 0 comparable items. Monitor both `run_status` and `comparison_coverage`.

## 13. Common Design Traps

| Trap | Consequence | How to Avoid |
| --- | --- | --- |
| Comparing only `COUNT(*)` | Equal missing and extra counts mask each other | Compare both key-set and fields |
| Comparing total sums and declaring all rows match | +100 and -100 gaps cancel out | Measure field-level diffs and sum of absolute differences |
| `INNER JOIN` then computing mismatches only | Drops all missing/extra keys | `FULL OUTER JOIN` or bidirectional anti-joins |
| Joining duplicate keys directly | 2×3 creates 6 pairs and miscounts | Group/count candidates before joining |
| Keys omitting tenant/source | Pairs unrelated entities | Lock grain and composite business keys |
| Turning every `NULL` into `0` | Creates false MATCH for missing data | Use `NOT_COMPARABLE`/completeness outcomes |
| Reporting missing while target is unfinalized | False alerts during valid ingest lag | Manifest/watermark/cutoff and grace |
| Reporting extra at target while source is unfinalized | Mistakes valid rows for extras | Verify expected source completeness |
| Filtering one side by ingest time, other by event time | Compares mismatched periods | Align business windows and as-of |
| `SUM` silently skipping NULL amounts | Totals can look right despite missing money | Track `null_amount_count` separately |
| Equating statuses with different definitions | Creates meaningless mismatches | Versioned mappings with owners and effective times |
| Comparing different currencies/units | Order-of-magnitude errors, false gaps | Align units, currencies, conversion policies |
| Non-canonical hashing | Semantically equal payloads with differing order → differing hashes | Canonical encoding + schema versioning |
| Treating hashes as anonymized data | Leakage on predictable domains | Security policy, HMAC, and access control |
| Retries writing duplicate results | Dashboards inflate failure counts | Idempotent result keys / active revisions |
| Overwriting target from source without investigation | Can overwrite good data with bad | Authoritative owner approval and audit |
| Deleting old results when fixed | Loses historical and SLA evidence | Immutable runs/revisions |
| Dropping quarantined rows from denominators | Artificial quality inflation | Report full input population and backlog |

## 14. Comprehensive Case Study Exercise

You are tasked with reconciling payment transactions between **Payment Service** and the data warehouse. Assumed policy:

- Grain is **one finalized transaction** keyed by `(tenant_id, transaction_id)`.
- Both sides have `FINALIZED` manifests for `business_date=2026-12-09`, shared cutoff, and approved status mapping.
- Amounts are integer VND `NUMERIC` requiring exact match, zero tolerance.
- Results table stores by `run_id`, `rule_id`, `scope_key` without overwriting history.

Source has **1,000 unique keys**, target has **996 unique keys**. There are **990 shared keys**, of which 965 `MATCH`, 15 `VALUE_MISMATCH`, and 10 `NOT_COMPARABLE` due to missing amounts on source or target. There are 10 `MISSING_AT_TARGET` keys and 6 `UNEXPECTED_AT_TARGET` keys.

**Questions:**

1. Why is the `COUNT` difference 4 while `MISSING_AT_TARGET + UNEXPECTED_AT_TARGET` equals 16? Draw a set diagram.
2. Compute `key presence coverage`, `comparison coverage`, `match rate`, and `mismatch rate`. Explicitly state each metric's denominator.
3. If both partitions' total amounts are equal, can you conclude the 15 monetary mismatches were fixed? Construct an example of two opposing discrepancies canceling out.
4. Key `TX-20` appears twice in source and three times in target. How many rows does a direct `INNER JOIN` produce? What should the outcome be, and what evidence metrics must be stored?
5. `TX-21` exists only at source; target manifest is still `OPEN`, not yet past SLA. Can you emit `MISSING_AT_TARGET`? When do grounds exist?
6. A source record has `amount_vnd=NULL`, target equals 0. Can you immediately declare difference 0 or `VALUE_MISMATCH`? How should applicability and completeness classify it?
7. Design a JSON evidence object for `TX-18`: source 250,000 VND, target 240,000 VND, both snapshots finalized. Explicitly show `difference_target_minus_source`, rule, version, scope, as-of, owner, and evidence refs.
8. If a transaction is backfilled after the 10/12 report, should you delete `MISSING_AT_TARGET` from the old run? Propose a re-evaluate and revision-reporting mechanism.
9. Suppose records contain card numbers/customer addresses; which fields can be persisted directly in results and which must sit behind a permissioned `evidence_ref`?
10. Write an additional **status mapping** reconciliation rule where source uses `CAPTURED`, target uses `PAID`, and they are treated as equivalent only under an approved mapping version.

### Self-Check Answers

- `|S∩T|=990`; `|S\setminus T|=10`; `|T\setminus S|=6`. Net gap is `1000-996=4` because missing and extra counts partially offset.
- `key presence coverage=990/1000=99%`.
- `comparison coverage=(965+15)/1000=980/1000=98%`.
- `match rate=965/980≈98.47%` and `mismatch rate=15/980≈1.53%`.
- Duplicate keys 2×3 produce **6 JOIN pairs**, not six transactions. Group outcome should be `AMBIGUOUS_BOTH`; log `source_row_count=2`, `target_row_count=3`, and restricted-access row IDs/evidence refs.
- While target is unfinalized, emit `NOT_READY`; valid manifests/cutoffs are required to conclude truly missing. `NULL` differs from 0 yet may lack prerequisites to compute monetary gaps; classify `NOT_COMPARABLE` and run separate completeness checks.
- After backfill, create **a new run** with new snapshot/version, preserving the old result and linking the two evaluations.

## 15. Pre-Production Checklist for Reconciliation Rules

- [ ] Identified source–target, attributes, authority levels, and external-truth assumptions.
- [ ] Locked grain, composite keys, cardinality, and business applicability conditions.
- [ ] Set appropriate business/event time window `[start,end)`, cutoff, timezone, and snapshots.
- [ ] Verified manifests/readiness and grace periods; never treat unfinalized periods as final.
- [ ] Versioned field/unit/state mapping normalizations without forcing values to match.
- [ ] Measured count, aggregate, key-set, and field-level checks as needed; never rely solely on matching counts/sums.
- [ ] Checked for duplicate keys before JOINing and recorded group/excess row counts.
- [ ] Distinguished `MATCH`, `VALUE_MISMATCH`, `MISSING_AT_TARGET`, `UNEXPECTED_AT_TARGET`, `AMBIGUOUS`, `NOT_COMPARABLE`, `NOT_READY`, and `ERROR`.
- [ ] Persisted rule ID/version, scope key, snapshots/manifests, as-of, outcome, reason, and diff evidence.
- [ ] Never turned a missing record on one side into 0, nor guessed which side is right from a mismatch alone.
- [ ] Published target/source counts, comparison coverage, match/mismatch rates, and unverified counts with denominators.
- [ ] Guarded against retry double-counting; separated rule results, failed keys, and distinct incidents.
- [ ] Controlled sensitive data, access permissions, retention, and evidence lifecycles.
- [ ] Defined owners, severities, SLAs, quarantine/backfill, and history-preserving re-evaluation.
- [ ] Tested SQL/Java on nulls, duplicate keys, wrong units, boundary windows, late data, and version changes.

## Key Takeaways

**A sound reconciliation rule** goes beyond showing two tables have equal row counts or total amounts. It must define **the expected entity population, keys and grain, lock timestamp, reference sources, comparison rules, and insufficient-evidence states**, then distinguish **missing/extra keys, ambiguous keys, and differing values**. **Discrepancy evidence** requires rule/version, keys, snapshots, manifests, timing, field diffs, and lineage references while protecting sensitive data. In **DATA_QUALITY**, SQL and Java automate reconciliation; publishing **coverage, denominators, and remediation history** is what makes consistency results actionable for operations, audits, and business decisions.
