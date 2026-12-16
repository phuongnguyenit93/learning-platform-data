# Reconciling Against an Authoritative Source

## Learning Objectives

After this lesson, learners can:

1. Distinguish **accuracy** from completeness, validity, consistency, uniqueness, and timeliness; explain why a properly formatted value or one matching a copy can still be wrong in reality.
2. Identify the **authoritative reference** for each attribute and intended use; evaluate systems of record, reference data, confirming documents, and their limitations.
3. Design reconciliation by **key, grain, unit, semantics, and effective time**; avoid misclassifying records with missing or ambiguous references as bad data.
4. Produce auditable outcomes including **MATCH, MISMATCH, NO_REFERENCE, AMBIGUOUS_REFERENCE, REFERENCE_NOT_READY, INCOMPLETE_INPUT** along with required evidence.
5. Define denominators, **reference coverage**, and **match rate on the comparable subset**, preventing pretty percentages from hiding that most data remains unverified.
6. Practice reconciliation with **PostgreSQL** and **Java 17**, handling late-arriving data/retroactive updates, revised results, erroneous records, and pipeline alerts.

**Context:** This lesson belongs to the **Accuracy** chapter of the **DATA_QUALITY** module. The module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking formats alone; learners practice data profiling, rule and metric setup, anomaly detection, error-record handling, and pipeline monitoring using SQL/Java. In this lesson, the central question is: **"Does the data reflect the verifiable truth for the attribute and point in time under evaluation?"**

## 1. Valid Structure Does Not Equal Real-World Truth

Suppose an orders table contains:

```text
order_id = O-1008
currency = VND
settled_net_amount = 250000
payment_status = PAID
```

The value `250000` is a valid positive number of type `NUMERIC` and may match the BI report. However, the finally reconciled payment document records **240,000 VND** for that exact transaction, due to a partial refund of 10,000 VND. When the business question is **net collected cash after adjustments**, 250,000 VND can be **inaccurate** even though it passes every schema validation step.

Conversely, if 250,000 VND represents the **gross order value before refunds**, comparing it to net collected cash of 240,000 VND creates a **false discrepancy**: the two attributes do not share the same semantics. Before calling a record wrong, you must clarify **whether you are comparing the exact same quantity**.

| Quality Dimension | Check Question | Order Example |
| --- | --- | --- |
| **Completeness** | Is a value present when required? | Is `settled_net_amount` missing? |
| **Validity** | Does it belong to the allowed domain/format/rules? | Does the amount have the right type, unit, and sign condition? |
| **Accuracy** | Does it match real-world evidence? | Does net collected cash match payment reconciliation? |
| **Consistency** | Do representations contradict each other? | Do the order system and BI report show the same amount? |
| **Uniqueness** | Is there exactly one record for the required grain? | Was a settlement transaction duplicated? |
| **Timeliness** | Is data published when needed? | Is the reconciled result available before report cutoff? |

**Two copies having the same value does not prove the value is accurate.** If BI copies directly from the orders table and both record 250,000, a comparison only confirms **consistency between the copy and the source**, not **accuracy** against the actual cash collected.

## 2. An Authoritative Reference Is Not a Single "Master" Table

An **authoritative reference** is a source recognized as having the authority or sufficiently trustworthy evidence to confirm **a specific attribute, within a specific scope and point in time**.

Consider the same order:

| Attribute Under Evaluation | Potentially Suitable Evidence Source | Why Another Source Should Not Substitute? |
| --- | --- | --- |
| **Confirmed payment status** | Verified ledger/payment gateway with status mapping | `PAID` status sent by frontend does not prove funds were recorded |
| **Net settled amount** | Payment/accounting reconciliation ledger with clear gross/net and refund definitions | Gross amount before promotions or refunds is a different quantity |
| **Actual delivered quantity** | Confirmed delivery/tally receipt | Ordered quantity only represents ordering intent |
| **Customer-selected address for the order** | Address confirmation tied to **that exact order** and effective timestamp | The customer's default address may differ from that order's delivery address |
| **Listed price effective at order time** | Price catalog with version, channel, currency, and validity interval | Current price does not prove the price applied in the past |
| **Permitted product identifier** | Code catalog with owner and effective range | A code that merely "looks valid" is not necessarily issued |
| **Completed delivery date** | Delivery confirmation with evidence and verification process | Estimated delivery date is not actual delivery date |

**Authority depends on the attribute.** CRM can be the authoritative source for customer-confirmed contact details, yet lack authority to confirm settled cash; the ledger can confirm cash, yet cannot confirm shipping addresses.

### 2.1. Easily Confused Concepts

- **System of record:** the system responsible for recording/maintaining business data. It is a strong candidate for reconciliation, but not automatically 100% right; it can still have data-entry errors.
- **Source of truth:** an organizational term designating the preferred source for a given business question; must specify the attribute, approver, and limitations.
- **Golden record:** a merged record combining multiple sources via selection/merge rules. Good for entity lookup, but may carry merge errors; does not automatically become independent evidence for every field.
- **Ground truth:** a label/fact confirmed strongly enough for the evaluation objective. In practice, not every attribute has perfect ground truth.
- **Reference data:** authoritative catalogs, status codes, price tables, or business calendars. Checking against reference data can prove **validity**, whereas accuracy of a specific event requires real-world evidence.

**Circular validation trap:** If the "authoritative source" is generated from the very dataset under test, reconciliation can return 100% `MATCH` even when the underlying data is wrong. Always trace the lineage of the evidence source to avoid **circular validation**.

### 2.2. Criteria for Evaluating a Reference Source

| Criterion | Question to Answer |
| --- | --- |
| **Owner and accountability** | Who approved the source as authoritative for this attribute? |
| **Provenance and independence** | Which event/document confirmed the value, or was it merely copied from the tested data? |
| **Semantics and grain** | Same order, same transaction, same line item, or same customer? Gross/net, quantity, or monetary value? |
| **Key joinability** | Are there stable, unique keys permitted for joining? |
| **Effective history** | Are there versions, `valid_from`/`valid_to`, or a way to reconstruct the exact past point in time? |
| **When the source knew the value** | Did the source have evidence **before cutoff**, or is it a retroactive correction published afterward? |
| **Coverage** | How many target records can find a matching reference? Which groups lack a source? |
| **Quality of the source itself** | Are there missing values, duplicate keys, overlapping validity intervals, or conflicting statuses? |
| **Operational readiness** | Is the source finalized/accepted for use? What are its SLA, access permissions, and security? |

There is no need to invent a "trust score" and mechanically pick the highest-scoring source. For settled amounts, **ledger confirmation authority** and **correct accounting definition** matter more than which source updates fastest.

## 3. Designing Reconciliation Before Writing SQL

A *reconciliation contract* should lock down:

1. **Assertion to verify:** e.g., "`settled_net_vnd` reflects **net settled cash**, including approved refunds at cutoff time."
2. **Target population and grain:** one settled order, one payment transaction, one line item, or one accounting period; never mix levels.
3. **Join keys:** `(source_system, order_id)`, `payment_id`, `settlement_id`, or an approved composite key.
4. **Business window and snapshot cutoff:** which date events belong to, and by what time data and evidence must be ready.
5. **Authoritative source and version:** owner, approval/finalization state, historical validity, and dependency list.
6. **Comparison rule:** exact equality, with tolerance/unit, after approved normalization, or status comparison via mapping.
7. **Outcome classification:** `MATCH`, `MISMATCH`, and cases **lacking sufficient basis for comparison**.
8. **Response level:** alert, quarantine, manual reconciliation, backfill, or blocking a high-risk action.

**Example requiring caution:** Both tables having `order_id='O-88'` does not guarantee the same order if IDs are reused across sources. You may need `tenant_id`/`source_system`. Likewise, if an order has **three partial payments**, joining the order to each transaction row and comparing each amount to the order total will report errors even when both systems are accurate. You must **aggregate the payment source to the right grain and business definition** before comparing.

### 3.1. Deterministic Key Matching First, Fuzzy Matching Second

Reconciling on strong keys (shared IDs across systems or approved mappings) is appropriate for high-risk operations. **Fuzzy matching** on name, phone number, address, or time window can help find **candidates**, but it does not automatically turn a similar candidate into solid evidence.

For instance, two people with the same name and nearby birthdates can be **two different individuals**. A wrong match can attach one person's data to another. For finance, healthcare, identity, and personal data, distinguish:

- `EXACT_MATCHED_KEY`: matched using a trusted key.
- `CANDIDATE_FOR_REVIEW`: similar candidate exists, not yet approved.
- `AMBIGUOUS_KEY`: multiple candidate sources match equally well.
- `NO_KEY`: insufficient keys to identify the subject.

Include only confirmed pairs in the set eligible for computing accuracy. Similarity thresholds are investigation aids, not substitutes for confirmation procedures.

## 4. Semantics, Units, and Comparison Rules

A comparison typically requires these checks:

| Check | Example | Handling |
| --- | --- | --- |
| **Right attribute** | `gross_amount` vs. `settled_net_amount` | **Do not compare directly**; choose the same definition |
| **Right unit** | VND vs. thousand VND | Convert per unit contract and exchange rate source if needed |
| **Right currency** | VND vs. USD | Classify as `NOT_COMPARABLE` if no conversion method and rate date exist |
| **Right grain** | One order, multiple transactions | Aggregate transactions into the exact settlement period set before reconciling |
| **Right status** | Payment `AUTHORIZED` vs. `SETTLED` | Only compare when semantically equivalent; versioned mapping |
| **Right point in time** | Current list price vs. price at order time | Compare against the version effective at `order_at` |
| **Acceptable tolerance** | 0.01 difference from approved rounding rules | Use `NUMERIC/BigDecimal` and published tolerance, never arbitrary |

If the goal is **checking VND stored as integers**, you can require an **exact match**. If the goal is sensor measurements, you can use tolerance based on device accuracy. **Tolerance should never be used to mask actual transaction discrepancies.**

Two common numeric comparisons:

\[
\text{absolute difference}=\left|x_{\text{observed}}-x_{\text{reference}}\right|.
\]

\[
\text{relative difference}=
\frac{\left|x_{\text{observed}}-x_{\text{reference}}\right|}
{\left|x_{\text{reference}}\right|},
\quad x_{\text{reference}}\ne 0.
\]

When the reference source is 0, **relative difference is undefined**; a separate rule is needed (e.g., absolute tolerance). For currencies, store both the **absolute discrepancy** and the **original currency** for reconciliation; if converting, record rate type and effective date.

### 4.1. Normalize Only When Meaning Does Not Change

For status codes, `TRIM` and `UPPER` can help recognize formatting variants **if the contract allows**. For addresses, stripping accents or arbitrarily normalizing abbreviations can alter meaning; for product codes, `00123` differs from `123` if leading zeros are part of the ID. For amounts, rounding before comparing can hide significant discrepancies accumulated over many transactions.

Store the **raw value**, **canonical value**, **normalization version**, and a flag for the source generating the variant. A `MATCH` after normalization does not prove the raw data fully complied with the publishing contract.

## 5. Temporal Reconciliation: Effective Time and Recorded Time

Reconciling historical data against current reference state is a very common source of false discrepancies. Distinguish:

- **Business/event time:** when the business event happened, e.g., order finalized at 10:00 on Dec 9.
- **Valid/effective time:** the interval during which the reference source asserts the value was valid in reality.
- **Recorded time:** when the system learned, recorded, or revised the reference version.
- **Measurement as-of:** the cutoff of the measurement run; evidence learned after cutoff **must not leak backward** into historical results if reproducibility is required.

Example:

| Price Version | Business Effective Time | System Recorded Time | Meaning |
| --- | --- | --- | --- |
| Price 120,000 VND | From Dec 1 to before Dec 10 | Recorded Nov 30 | Applies to Dec 9 orders if channel/price type matches |
| Price 125,000 VND | From Dec 10 | Recorded Dec 9 | Applies from Dec 10, not applied to Dec 9 |
| Retroactive fix 118,000 VND | Effective for Dec 9 | Recorded Dec 12 | Only appears in **evaluations after the fix**; earlier snapshots must still remain reproducible |

If reference data receives retroactive updates, using only `reference.recorded_at <= as_of` **is not enough** when the table stores multiple versions with the same effective interval. A **bitemporal** model stores both:

```text
valid_from, valid_to        -- business validity interval of the value
recorded_from, recorded_to  -- interval during which the system treated this version as current
```

When evaluating an event at `event_at`, snapshot at `as_of`, select candidates using:

```sql
r.valid_from <= event_at
AND (r.valid_to IS NULL OR event_at < r.valid_to)
AND r.recorded_from <= as_of
AND (r.recorded_to IS NULL OR as_of < r.recorded_to)
```

**Half-open intervals `[start,end)`** prevent two consecutive versions from both matching at the exact boundary. Verify whether the source retains sufficient historical data; a system that overwrites in place and loses old versions **cannot reproduce** prior snapshots simply by adding a cutoff condition.

### 5.1. Unfinalized Source: Do Not Rush to Flag MISMATCH

A ledger might finalize after 12 hours, a delivery service might finalize the next day, and a code catalog has its own update schedule. If the reference table is still `OPEN`/`PROVISIONAL`, not finding a record or seeing an interim value **is not enough** to prove the target is wrong.

Have a **manifest/readiness marker** for the reference source: source, period, version, publication timestamp, `FINALIZED` status, and guaranteed completeness scope. If the source is incomplete, the rule returns `REFERENCE_NOT_READY` instead of `NO_REFERENCE` or `MISMATCH`. `NO_REFERENCE` is only clearly meaningful when **the source is confirmed complete for the population under review** yet no matching pair exists.

## 6. Outcome Classification: More Than Just MATCH and MISMATCH

A reconciliation system should support these outcomes:

| Status | Condition | Appropriate Response |
| --- | --- | --- |
| `MATCH` | Matched exactly one source, same semantics/unit/point in time, comparison passed | Record evidence and match metrics |
| `MISMATCH` | Matched exactly one finalized source, equivalent subject, comparison failed | Record discrepancy, mark for investigation/fix |
| `NO_REFERENCE` | Source is ready, no candidate matches the key/applicability criteria | Investigate source/key data; do not automatically call target wrong |
| `AMBIGUOUS_REFERENCE` | Multiple candidates satisfy conditions or references overlap | Halt conclusion, fix source quality or version selection policy |
| `REFERENCE_NOT_READY` | Authoritative source not finalized or period data not guaranteed | Wait, retry, or mark check incomplete |
| `INCOMPLETE_INPUT` | Missing key, timestamp, amount, or required precondition for comparison | Log missing-data rule and source needing repair |
| `NOT_COMPARABLE` | Different grain, unit, status, or no valid conversion exists | Review measurement contract; do not count as mismatch |
| `EVALUATION_ERROR` | Connection, query, parser, or technical check error | Alert measurement system; do not label as business error |

**Classification precedence** must be explicit: typically check execution readiness and source finalization, applicability conditions, input data completeness, number of reference matches, and only then compare values. You can log **multiple reason flags** for the same row (missing ID and unit mismatch), but you need a consistent `primary_outcome` for computing metrics.

One representation:

```mermaid
flowchart TD
    A["Target record + snapshot"] --> B{"Preconditions met / source finalized?"}
    B -->|No| C["REFERENCE_NOT_READY"]
    B -->|Yes| D{"Keys and comparison fields complete?"}
    D -->|No| E["INCOMPLETE_INPUT"]
    D -->|Yes| F["Match key, grain, effective time"]
    F --> G{"Matching authoritative sources"}
    G -->|0| H["NO_REFERENCE"]
    G -->|>1| I["AMBIGUOUS_REFERENCE"]
    G -->|1| J{"Same semantics and unit?"}
    J -->|No| K["NOT_COMPARABLE"]
    J -->|Yes| L{"Passes comparison criteria?"}
    L -->|Yes| M["MATCH"]
    L -->|No| N["MISMATCH + discrepancy evidence"]
```

Do not classify `EVALUATION_ERROR` as `FAIL` just because a query failed. Nor should you silently drop `NO_REFERENCE` records and publish `100% MATCH` without reporting coverage.

## 7. Metrics and Denominators: Accuracy Must Accompany Coverage

Suppose a run has **1,000 orders in the target population**, classified as:

| Outcome | Order Count |
| --- | ---: |
| `MATCH` | 882 |
| `MISMATCH` | 18 |
| `NO_REFERENCE` | 60 |
| `AMBIGUOUS_REFERENCE` | 20 |
| `REFERENCE_NOT_READY` or `INCOMPLETE_INPUT` | 20 |
| **Total** | **1,000** |

The **comparable** set has `882 + 18 = 900` orders:

\[
\text{Reference comparison coverage}=
\frac{900}{1000}\times 100\%=90\%.
\]

\[
\text{Match rate on comparable}=
\frac{882}{882+18}\times100\%=98\%.
\]

And `882/1000=88.2%` is merely **the proportion of target subjects verified as matching**, **not equivalent to the accuracy rate across all 1,000 orders**. For the 100 inconclusive orders, you cannot infer whether they are all right or all wrong.

A dashboard should display simultaneously:

- **Target count:** initial eligible subjects, at the proper grain.
- **Comparable/evaluated count:** subjects with one sufficiently trustworthy matching evidence record and outcome `MATCH` or `MISMATCH`.
- **Match/mismatch count & rate:** using the published comparable denominator.
- **Unverified count by reason:** `NO_REFERENCE`, `AMBIGUOUS_REFERENCE`, `NOT_COMPARABLE`, `REFERENCE_NOT_READY`, `INCOMPLETE_INPUT`, `EVALUATION_ERROR`.
- **Magnitude/severity:** absolute discrepancy, monetary amount, business priority; a large monetary error may need priority even if the error rate is tiny.
- **Cutoff/reference version:** to explain changes upon re-runs.

If `comparable_count = 0`, the match/mismatch rate must be **`NULL`/insufficient basis**, never defaulted to 0% or 100%. If the authoritative source only covers one customer segment or one channel, the match rate in that segment cannot be unconditionally extrapolated to all customers/channels.

### 7.1. Measured Accuracy Excludes Errors in the Reference Source

A high match rate still depends on evidence quality. If the authoritative source carries systematic errors, `MATCH` only proves both sides **match the chosen source**, not absolute truth. Therefore, maintain source quality controls, dispute/reconciliation workflows, and periodic audits with independent evidence whenever possible.

## 8. Storing Auditable Reconciliation Evidence

For a `MISMATCH` result, record at a minimum:

| Group | Suggested Fields | Meaning |
| --- | --- | --- |
| Identity | `result_id`, `run_id`, `rule_id`, `rule_version` | Reproduce the rule and measurement run |
| Subject | `source_system`, `order_id`, `grain`, `dataset_snapshot_id` | Know which entity is being evaluated |
| Time | `event_at`, `as_of`, `evaluated_at` | Know what data/source existed at cutoff |
| Reference | `reference_source`, `reference_id`, `reference_version` | Trace authoritative evidence |
| Semantics | `metric_name`, `unit`, `comparison_policy` | Confirm identical quantity and unit |
| Outcome | `outcome`, `reason_code`, `difference` | Pass/fail condition or undetermined status |
| Scope | `scope_type`, `scope_key`, `window` | Identify field, record, partition, or batch level |
| Action | `severity`, `owner`, `remediation_state` | Route remediation by risk |

An **illustrative** result without personal data:

```json
{
  "result_id": "run-20261210-a:O-1008:net-settlement-v2",
  "run_id": "run-20261210-a",
  "rule_id": "DQ.PAYMENT.NET_SETTLEMENT_EQUALS_LEDGER",
  "rule_version": "2.0.0",
  "dimension": "ACCURACY",
  "dataset": "order_cashflow_snapshot",
  "dataset_snapshot_id": "orders-20261210-1200",
  "scope_type": "ROW",
  "scope_key": {"source_system": "checkout", "order_id": "O-1008"},
  "event_at": "2026-12-09T03:00:00Z",
  "as_of": "2026-12-10T05:00:00Z",
  "outcome": "MISMATCH",
  "reason_code": "NET_SETTLEMENT_AMOUNT_DIFFERS",
  "metric_name": "settled_net_amount",
  "unit": "VND",
  "observed_value": "250000",
  "reference_value": "240000",
  "difference": "10000",
  "comparison_policy": "exact_vnd_integer",
  "reference_source": "approved_settlement_ledger",
  "reference_id": "settlement-ref-900",
  "reference_version": "ledger-v4"
}
```

Amounts are stored as exact decimal strings to avoid JSON-to-floating-point conversion bugs in clients. For sensitive data, prefer storing an access-controlled `evidence_ref` rather than putting verbatim personal or transaction details into broad logs/dashboards.

## 9. PostgreSQL Practice: Reconciling at Right Grain and Bitemporal Axes

Suppose there are three tables:

```text
order_cashflow_snapshot(
    snapshot_id TEXT,
    order_row_id BIGINT,
    source_system TEXT,
    order_id TEXT,
    order_status TEXT,
    event_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ,
    currency TEXT,
    settled_net_amount_vnd NUMERIC(18,0)
)

approved_settlement_ledger(
    reference_id TEXT,
    source_system TEXT,
    order_id TEXT,
    currency TEXT,
    settled_net_amount_vnd NUMERIC(18,0),
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,         -- NULL = open-ended validity
    recorded_from TIMESTAMPTZ,
    recorded_to TIMESTAMPTZ,      -- NULL = not yet superseded
    approval_status TEXT
)

settlement_period_manifest(
    source_system TEXT,
    business_date DATE,
    status TEXT,                  -- FINALIZED, OPEN, ...
    published_at TIMESTAMPTZ
)
```

**Practice assumptions:**

- Each row in `order_cashflow_snapshot` is **a single unique order within an immutable snapshot**, not individual payment events. `source_system` and `order_id` together form the business key.
- `settled_net_amount_vnd` in both tables represents **the same quantity**: net settled VND amount **per order**, after approved adjustments as of cutoff.
- The ledger source has already been **aggregated to the exact single-order grain** from recognized transactions and refunds. If the ledger still holds transaction-level rows, you must aggregate according to policy before using this query.
- The ledger has **valid time + recorded time** history; `approval_status='APPROVED'` indicates the reference record is usable under authoritative process.
- The business-date manifest must be `FINALIZED` before cutoff; if unfinalized, do not publish an accuracy result as verified.
- `event_at` in the orders table has already been validated; the window is fixed to **business date Dec 9, 2026 Vietnam time**.

### 9.1. SQL Classifying Reconciliation Without Dropping Unverified Cases

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
scoped AS (
    SELECT o.*
    FROM order_cashflow_snapshot AS o
    CROSS JOIN params AS p
    WHERE o.snapshot_id = 'orders-20261210-1200'
      AND o.event_at >= p.start_at
      AND o.event_at < p.end_at
      AND o.available_at <= p.as_of
      AND o.order_status = 'SETTLED'
),
checked AS (
    SELECT
        o.*,
        COALESCE(m.manifest_ready, false) AS reference_ready,
        r.candidate_count,
        r.reference_id,
        r.reference_currency,
        r.reference_amount_vnd
    FROM scoped AS o
    CROSS JOIN params AS p
    LEFT JOIN LATERAL (
        SELECT EXISTS (
            SELECT 1
            FROM settlement_period_manifest AS x
            WHERE x.source_system = o.source_system
              AND x.business_date = DATE '2026-12-09'
              AND x.status = 'FINALIZED'
              AND x.published_at <= p.as_of
        ) AS manifest_ready
    ) AS m ON true
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS candidate_count,
            MIN(x.reference_id) AS reference_id,
            MIN(x.currency) AS reference_currency,
            MIN(x.settled_net_amount_vnd)
                AS reference_amount_vnd
        FROM approved_settlement_ledger AS x
        WHERE x.source_system = o.source_system
          AND x.order_id = o.order_id
          AND x.approval_status = 'APPROVED'
          AND x.valid_from <= o.event_at
          AND (x.valid_to IS NULL OR o.event_at < x.valid_to)
          AND x.recorded_from <= p.as_of
          AND (x.recorded_to IS NULL OR p.as_of < x.recorded_to)
    ) AS r ON true
),
classified AS (
    SELECT
        c.*,
        CASE
            WHEN NOT reference_ready
                THEN 'REFERENCE_NOT_READY'
            WHEN order_id IS NULL OR BTRIM(order_id) = ''
              OR source_system IS NULL
              OR BTRIM(source_system) = ''
              OR currency IS NULL
              OR settled_net_amount_vnd IS NULL
                THEN 'INCOMPLETE_INPUT'
            WHEN candidate_count = 0
                THEN 'NO_REFERENCE'
            WHEN candidate_count > 1
                THEN 'AMBIGUOUS_REFERENCE'
            WHEN reference_currency IS NULL
              OR reference_amount_vnd IS NULL
              OR currency <> 'VND'
              OR reference_currency <> currency
                THEN 'NOT_COMPARABLE'
            WHEN settled_net_amount_vnd = reference_amount_vnd
                THEN 'MATCH'
            ELSE 'MISMATCH'
        END AS comparison_outcome
    FROM checked AS c
)
SELECT
    order_row_id, source_system, order_id,
    comparison_outcome,
    candidate_count,
    CASE WHEN candidate_count = 1 THEN reference_id END
        AS evidence_reference_id,
    CASE WHEN candidate_count = 1
              AND comparison_outcome IN ('MATCH', 'MISMATCH')
         THEN settled_net_amount_vnd - reference_amount_vnd
    END AS difference_vnd
FROM classified
ORDER BY source_system, order_id, order_row_id;
```

**Design explanation:**

1. `scoped` restricts the snapshot, **event-time window**, and cutoff. If the snapshot table is overwritten in place, the cutoff filter alone is insufficient to reproduce data; history must be preserved.
2. `settlement_period_manifest` serves as a **readiness precondition** to distinguish unfinalized periods from missing references. A `FINALIZED` row is only trustworthy if published for the proper scope by the owning system, not a flag generated by the tested table itself.
3. `LEFT JOIN LATERAL` returns **exactly one row counting reference candidates per order**: it does not multiply target rows when the ledger has two candidates. If `candidate_count > 1`, `MIN` is purely a technical aggregate to populate columns and **must never be treated as valid evidence**; the outcome is always `AMBIGUOUS_REFERENCE`.
4. Once an authoritative source yields exactly one candidate, the comparison checks **same currency and same quantity**. This example **allows no tolerance** because VND is normalized to integers and the contract requires an exact match.
5. `difference_vnd` is published only for `MATCH`/`MISMATCH` rows with one valid source, avoiding meaningless differences on the dashboard when no source exists or currencies mismatch.
6. `INCOMPLETE_INPUT` covers missing target fields; specific causes should be stored as `reason_flags` to distinguish missing keys, missing amounts, or missing currency.

**Stated limitations:** The query assumes `snapshot_id` contains one row per order and `event_at` is chosen as the **appropriate business effective timestamp for the settled amount**. If `event_at` is order creation time while a refund posts later, the model must shift the comparison timestamp to the effective settlement time/period, or aggregate the ledger per approved rules up to cutoff. **Do not reuse this query as a universal formula for all ledger types.**

### 9.2. Aggregating Coverage and Discrepancy Rates from Results

When the `classified` CTE above is used as the source, you can replace the final SELECT with:

```sql
SELECT
    COUNT(*) AS target_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'MATCH'
    ) AS matched_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'MISMATCH'
    ) AS mismatched_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'NO_REFERENCE'
    ) AS no_reference_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'AMBIGUOUS_REFERENCE'
    ) AS ambiguous_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'REFERENCE_NOT_READY'
    ) AS reference_not_ready_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'INCOMPLETE_INPUT'
    ) AS incomplete_input_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'NOT_COMPARABLE'
    ) AS not_comparable_count,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE comparison_outcome IN ('MATCH', 'MISMATCH')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS comparison_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE comparison_outcome = 'MATCH'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE comparison_outcome IN ('MATCH', 'MISMATCH')
            ), 0
        ), 2
    ) AS match_pct_on_comparable
FROM classified;
```

**Important:** `classified` here is the CTE defined in query 9.1, **not a pre-existing table**. If results are persisted into a table by `run_id` and `rule_version`, aggregating from that table must filter by the exact measurement run, snapshot, and grain; re-running without deduplicating results will skew rates. Coverage and match rates when the denominator is 0 should be `NULL`.

### 9.3. Detecting Overlapping Reference History

If an order has multiple reference records effective simultaneously in the same snapshot, the comparison cannot pick arbitrarily. You can check overlaps among approved records during the same recorded interval:

```sql
SELECT
    a.source_system,
    a.order_id,
    a.reference_id AS reference_a,
    b.reference_id AS reference_b
FROM approved_settlement_ledger AS a
JOIN approved_settlement_ledger AS b
  ON b.source_system = a.source_system
 AND b.order_id = a.order_id
 AND b.reference_id > a.reference_id
WHERE a.approval_status = 'APPROVED'
  AND b.approval_status = 'APPROVED'
  AND a.valid_from < COALESCE(
      b.valid_to, 'infinity'::timestamptz
  )
  AND b.valid_from < COALESCE(
      a.valid_to, 'infinity'::timestamptz
  )
  AND a.recorded_from < COALESCE(
      b.recorded_to, 'infinity'::timestamptz
  )
  AND b.recorded_from < COALESCE(
      a.recorded_to, 'infinity'::timestamptz
  );
```

This condition checks whether both valid-time intervals **and** both recorded-version intervals intersect (assuming valid endpoints and unique reference IDs comparable via `>`). If the table has `valid_to <= valid_from` or `recorded_to <= recorded_from`, check those separately; an empty interval cannot be a valid authoritative record. Real systems should enforce uniqueness/non-overlap at the source write point when the platform supports it.

## 10. Java 17 Practice: Reconciling with Exact Decimals

Java fits rule engines, consumers, and reconciliation jobs. The example below illustrates the contract: each target transaction has a key (`sourceSystem`, `orderId`), a business timestamp, integer VND amount, and a list of source records filtered by two time axes. Reference inputs in this example must be guaranteed to have `APPROVED` status from the retrieval layer.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public class AccuracyReconciliation {
    enum Outcome {
        MATCH, MISMATCH, NO_REFERENCE, AMBIGUOUS_REFERENCE,
        REFERENCE_NOT_READY, INCOMPLETE_INPUT, NOT_COMPARABLE
    }

    record OrderFact(
        String sourceSystem, String orderId,
        String currency, BigDecimal settledNetVnd,
        Instant businessAt
    ) {}

    record ReferenceFact(
        String referenceId, String sourceSystem, String orderId,
        String currency, BigDecimal settledNetVnd,
        Instant validFrom, Instant validTo,
        Instant recordedFrom, Instant recordedTo
    ) {}

    record Result(
        Outcome outcome, String referenceId, BigDecimal differenceVnd
    ) {}

    static boolean inHalfOpen(
        Instant t, Instant start, Instant endExclusive
    ) {
        return t != null && start != null && !t.isBefore(start)
            && (endExclusive == null || t.isBefore(endExclusive));
    }

    static Result compare(
        OrderFact order, List<ReferenceFact> references,
        Instant asOf, boolean referenceFinalized
    ) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(references);
        Objects.requireNonNull(asOf);

        if (!referenceFinalized) {
            return new Result(Outcome.REFERENCE_NOT_READY, null, null);
        }
        if (order.sourceSystem() == null
                || order.sourceSystem().isBlank()
                || order.orderId() == null || order.orderId().isBlank()
                || order.currency() == null
                || order.settledNetVnd() == null
                || order.businessAt() == null) {
            return new Result(Outcome.INCOMPLETE_INPUT, null, null);
        }

        List<ReferenceFact> candidates = references.stream()
            .filter(Objects::nonNull)
            .filter(r -> Objects.equals(r.sourceSystem(), order.sourceSystem())
                && Objects.equals(r.orderId(), order.orderId())
                && inHalfOpen(
                    order.businessAt(), r.validFrom(), r.validTo())
                && inHalfOpen(
                    asOf, r.recordedFrom(), r.recordedTo()))
            .toList();

        if (candidates.isEmpty()) {
            return new Result(Outcome.NO_REFERENCE, null, null);
        }
        if (candidates.size() != 1) {
            return new Result(Outcome.AMBIGUOUS_REFERENCE, null, null);
        }

        ReferenceFact ref = candidates.get(0);
        if (!"VND".equals(order.currency())
                || !Objects.equals(order.currency(), ref.currency())
                || ref.settledNetVnd() == null
                || ref.referenceId() == null) {
            return new Result(Outcome.NOT_COMPARABLE, null, null);
        }

        BigDecimal difference =
            order.settledNetVnd().subtract(ref.settledNetVnd());
        return new Result(
            difference.compareTo(BigDecimal.ZERO) == 0
                ? Outcome.MATCH : Outcome.MISMATCH,
            ref.referenceId(),
            difference
        );
    }

    public static void main(String[] args) {
        Instant eventAt = Instant.parse("2026-12-09T03:00:00Z");
        Instant asOf = Instant.parse("2026-12-10T05:00:00Z");
        OrderFact order = new OrderFact(
            "checkout", "O-1008", "VND",
            new BigDecimal("250000"), eventAt
        );
        ReferenceFact ref = new ReferenceFact(
            "settlement-ref-900", "checkout", "O-1008", "VND",
            new BigDecimal("240000"),
            Instant.parse("2026-12-09T00:00:00Z"), null,
            Instant.parse("2026-12-09T23:00:00Z"), null
        );
        Result result = compare(order, List.of(ref), asOf, true);
        System.out.println(result.outcome());      // MISMATCH
        System.out.println(result.differenceVnd()); // 10000
    }
}
```

**Why use `BigDecimal`?** Monetary decimals need to avoid binary floating-point errors of `double`. With a contract requiring integer VND, use `NUMERIC(18,0)` / `BigDecimal` and compare via `compareTo`. `BigDecimal.equals` distinguishes values with different scales (`1.0` and `1.00`), so `compareTo` is appropriate for comparing **numeric values** in the example. If you need to verify **decimal places** as a validity condition, that is a separate rule.

**Limitations of the illustrative code:** The `references` input must consist of `APPROVED` records within the same data scope; in real applications, fetch by key via an index/query to avoid scanning the entire ledger for every order. The code does not yet check self-contradictory intervals or invalid source states; those are source governance rules that should precede it. Never pass `referenceFinalized=true` merely because the table returned rows: that flag must come from a **verified manifest**.

## 11. Apparent Discrepancies Are Often Measurement Errors

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Many `NO_REFERENCE` on the same day | Authoritative source not fully loaded, wrong cutoff, missing keys | Check manifest, finalization state, expected source list |
| Mismatch only on a single channel | Different unit mapping, source code, or API version | Profile by `source_system`/`channel` and release schedule |
| One order turns into multiple rows after JOIN | Reference contains multiple versions or child transactions | Check grain, cardinality, and effective time intervals |
| Discrepancy entirely by a factor of 1,000 | Thousand-VND unit compared against VND | Verify data contract and unit metadata |
| Recurring small-unit discrepancies | Different rounding/tax/discount rules | Reconcile formulas per invoice/ledger; do not arbitrarily raise tolerance |
| Mismatches spike after backfill | Historical data/evidence was updated | Compare `snapshot_id`, `reference_version`, and before/after cutoffs |
| 100% Match but untrustworthy | Authoritative source is a copy of the dataset under test | Trace lineage and obtain independent evidence |
| Some records lack reconciliation keys | Empty keys or IDs converted causing loss of leading zeros | Check key normalization rules and provenance |
| Mismatch at financial reconciliation while transaction report looks right | Different gross/net, refund, or accounting period meaning | Lock down exact attribute, grain, and effective period before comparing |
| Reference returns two valid values at the same as-of | Authoritative source has overlapping or conflicting history | `AMBIGUOUS_REFERENCE`, escalate to reference owner to fix |

Do not jump to "fix data to match the source" as soon as you see a `MISMATCH`. The cause may lie in **wrong target**, **wrong reference source**, **wrong join key**, **wrong comparison rule**, or **missing temporal context**. Remediation must follow investigation, not merely the discrepancy value.

## 12. From Mismatch to Error-Record Handling and Pipeline Monitoring

A reconciliation result should connect to an operational workflow:

```mermaid
flowchart TD
    A["Target snapshot + authoritative manifest"] --> B["Check source and comparison preconditions"]
    B --> C["Join by key, grain, valid & recorded time"]
    C --> D["Record outcome + reference evidence"]
    D --> E["Metrics: match rate + coverage + unverified"]
    D --> F{"Outcome / risk?"}
    F -->|Severe MISMATCH| G["Quarantine high-risk action + reconcile"]
    F -->|NO_REFERENCE / AMBIGUOUS| H["Investigate source/reference and keys"]
    F -->|REFERENCE_NOT_READY| I["Wait for finalization / retry per SLA"]
    F -->|MATCH| J["Proceed with evidence"]
    G --> K["Verify truth, fix appropriate source"]
    H --> K
    I --> K
    K --> L["Backfill/re-evaluate new versioned snapshot"]
    E --> M["Dashboard / alert / quality SLO"]
```

### 12.1. Quarantine Must Be Scoped

A `MISMATCH` record on the settled amount attribute may need to be held back from **financial reporting** until verified, without necessarily deleting the entire order from the ordering system. A `NO_REFERENCE` can be queued to wait for authoritative source updates rather than automatically labeled a "bad order."

An incident record should retain: `record_key`, `rule_id/version`, `outcome`, `reason_code`, `amount_difference`, `reference_id`, `source_snapshot_id`, `as_of`, `owner`, `remediation_state`, and a secure evidence link. Once fixed and re-run, keep the **old result** as history; a new `PASS` does not erase the fact that a discrepancy existed at the earlier cutoff.

### 12.2. Alert on the Right Signals

Useful signals:

- **Mismatch amount sum:** sum of absolute discrepancies across the comparable set, using consistent units and no double-counting.
- **Mismatch rate:** `MISMATCH / (MATCH + MISMATCH)`, alongside the comparable count.
- **Reference coverage:** comparable / target, broken down by source/period and manifest flag.
- **Ambiguous reference count:** catches historical errors in the authoritative source.
- **Reference readiness lag:** authoritative source published late relative to SLA.
- **Reconciliation revision count:** number of windows/snapshots republished due to late data or rule changes.
- **Quarantine backlog & aging:** number of unresolved cases and how long they have been pending.

A threshold like `mismatch rate <= 1%` is not a universal standard. For fund transfers, a single discrepancy with a tiny rate yet large monetary value may require blocking; for non-critical descriptive data, you may proceed with flags. Business owners must define appropriate risk levels and SLOs.

## 13. Comprehensive Exercise

An e-commerce system has an `order_cashflow_snapshot` table containing **1,000 orders reported as settled**, while the end-of-period ledger is the approved authoritative source. Upon running reconciliation, there are:

- 882 `MATCH` orders.
- 18 `MISMATCH` orders.
- 60 orders with no matching ID even though the ledger is finalized.
- 20 orders with two or more simultaneously effective references.
- 20 orders unverifiable due to missing keys or input context.

**Questions:**

1. Compute **comparison coverage** and **match rate on the comparable set**. Explain why `882/1,000` must not be called the "accuracy rate of the entire dataset."
2. For an order with `gross_amount=250000` and ledger `settled_net_amount=240000` due to a 10,000 refund, can you immediately label it `MISMATCH`? Which quantity and comparison must be agreed upon?
3. An order has two ledger rows `100000` and `150000`. Should you compare each row against `250000` in the orders table? If not, how must the grain be changed?
4. The ledger was complete at end of day, but a retroactive adjustment was recorded on Dec 12 for a Dec 9 transaction. May the evaluation results as-of noon Dec 10 and noon Dec 13 differ? Which version fields must be stored?
5. Two systems both have `order_id=123`, belonging to two different tenants. How do you fix the join key? If fuzzy matching must be used, what status should the result carry before human verification?
6. Design a results table including `rule_id`, `rule_version`, `record_key`, `comparison_outcome`, `reason_code`, `reference_id`, `as_of`, `source_snapshot_id`, `difference`, and `remediation_state`.
7. Propose an alert for when `AMBIGUOUS_REFERENCE` spikes sharply for a single source after a new version release; distinguish a source data defect from a reconciliation pipeline defect.
8. Without a manifest proving the ledger is finalized, can you immediately assign `NO_REFERENCE` and compute the 900 denominator? Explain.

**Self-Check Hints:**

- `comparison coverage=900/1,000=90%`; `match rate on comparable=882/900=98%`.
- A difference between **gross** and **net** does not yet prove an accuracy error; you must define the exact same quantity or an approved transformation.
- With multiple transactions, aggregate by the proper key/period and net/refund rules before reconciling at the order level.
- Retroactive updates can cause a newer snapshot to differ from an older one; preserve **valid-time, recorded-time, reference version, and as-of**.
- Tenant/source is part of the key if `order_id` is not globally unique; an unconfirmed fuzzy match is only a **candidate**.
- If the ledger lacks finalization evidence, missing-match cases should be treated as **REFERENCE_NOT_READY** or ineligible, rather than generating 60 `NO_REFERENCE` labels as confirmed facts.

## Operational Accuracy Check Design Checklist

- [ ] Identify the attribute and real-world assertion to verify; distinguish accuracy from validity/consistency.
- [ ] Select the authoritative source **per attribute, semantics, region, and purpose**.
- [ ] Check the lineage of the authoritative source to avoid circular validation against copies.
- [ ] Lock down grain, join keys, tenant/source, unit, currency, status, and net/gross formula.
- [ ] Reconcile by **event/effective time** and **recorded/as-of time**, using `[start,end)` intervals.
- [ ] Require a manifest/readiness marker to distinguish unfinalized sources from missing references.
- [ ] Handle `NO_REFERENCE`, `AMBIGUOUS_REFERENCE`, `INCOMPLETE_INPUT`, and `NOT_COMPARABLE` separately.
- [ ] Use `NUMERIC`/`BigDecimal` and approved tolerance; never round on your own to hide mismatches.
- [ ] Verify reference uniqueness; prevent many-to-many `JOIN`s from multiplying target records.
- [ ] Publish `target_count`, `comparable_count`, coverage, and match/mismatch rates along with counts.
- [ ] Store evidence with ID, version, cutoff, comparison method, and discrepancy; protect sensitive data.
- [ ] Never overwrite target values to match the source before investigating the root cause.
- [ ] Quarantine at the proper business step, handle idempotent retries/backfills, and preserve edit history.
- [ ] Monitor the authoritative source, latency, key/unit errors, unevaluated groups, and monetary discrepancies.

## Key Takeaways

**Reconciling against an authoritative source** is not just `JOIN`ing and comparing any two columns. You must determine **which source has authority to confirm which attribute, which key and grain are truly equivalent, whether values share the same semantics/unit, and at which point in time they are valid**. A `MATCH` is meaningful only when evidence is independent and trustworthy; a `MISMATCH` requires investigation; and a `NO_REFERENCE` or `AMBIGUOUS_REFERENCE` does not automatically prove the target record is wrong. In **DATA_QUALITY**, reliable accuracy measurement must record **match rate on the comparable subset**, **reference coverage**, and **evidence provenance**, so SQL/Java support sound business decisions rather than creating a false sense of security from a pretty percentage.
