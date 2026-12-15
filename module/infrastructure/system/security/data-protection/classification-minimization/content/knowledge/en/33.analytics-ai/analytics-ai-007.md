# Aggregation

## Learning Objectives

After this lesson, learners can:

- Explain what **Aggregation** is, why it is used in analytics and AI, and distinguish aggregated data from row-level data, anonymized data, pseudonymization, masking, sampling, feature engineering, and statistics with formal privacy guarantees.
- Design **purpose-driven aggregates**: include only the data and grouping dimensions genuinely required for KPIs, operational monitoring, product analytics, or model features; avoid building raw data warehouses just because "we might need it later."
- Choose the right **grain**, dimensions, measures, time windows, timezones, exclusion rules, source quality checks, and calculations; understand **additive, semi-additive, and non-additive** properties to avoid miscalculating KPIs.
- Apply **SQL `GROUP BY`, `COUNT DISTINCT`, `FILTER`, `GROUPING SETS`**, batch/stream/window aggregation, materialized views, and incremental updates without accidentally duplicating PII.
- Recognize risks from **small cells, singling out, linkability, differencing, repeated queries, overlapping groups, outliers, high-cardinality dimensions, and auxiliary data**; understand that "publishing only aggregates" **does not automatically mean anonymous**.
- Propose **dimension allowlists, group thresholds, suppression, coarsening, query restrictions, rate limits, privacy budgets**, and supporting controls while clearly stating each control's limits.
- Understand the intuition behind **differential privacy (DP)**, sensitivity, clipping, contribution bounds, `ε`/`δ` budgets, and cumulative privacy loss composition; distinguish DP from simple thresholding or arbitrary noise injection.
- Restrict permissions **by tenant, purpose, subject, and data classification** prior to aggregation; never use aggregates to bypass row-level authorization or expose query APIs capable of inverting individuals.
- Design **aggregate stores, BI dashboards, APIs, ML feature pipelines, and AI outputs** with provenance, versioning, ownership, retention, correction/deletion propagation, access control, auditing, and testing.
- Analyze case studies, complete hands-on exercises, and apply test matrices and checklists to evaluate both **business correctness and privacy risk**.

## 1. What Is Aggregation?

**Aggregation** is the process of taking multiple records, events, or observations and combining them into one or more **representative summary metrics** according to predefined rules. Common operations include `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `COUNT DISTINCT`, rates, histograms, percentiles, and metrics grouped by attributes or time windows.

For example, a delivery platform receives 10,000 `ShipmentDelivered` events and wants to know the **weekly on-time delivery rate by region**. To compute the KPI, viewers may not need individual names, phone numbers, street addresses, or shipment IDs. A well-designed aggregate retains only **the week, a sufficiently broad region, total eligible orders, and on-time orders**, along with the definition version.

Aggregation provides two major benefits:

1. **Data minimization for consumers:** KPI viewers do not need access to all underlying raw records.
2. **Computational efficiency:** Reduces the volume of data transferred, computed, and rendered in dashboards or feature services.

However, aggregates **can still disclose information about individuals**, especially with small groups, auxiliary data, or overlapping queries. One must never assume that running `GROUP BY` automatically anonymizes data.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, Aggregation is a decision inside the **data lifecycle**: defining purpose, reducing collected fields, classifying inputs/outputs, restricting access and sharing, governing copies, retention, and deletion/corrections appropriately. This topic sits in the **Analytics and AI** chapter, where statistical pipelines, BI, feature stores, and AI can derive new data products from protected sources.

> **Principle:** Aggregate only data authorized for an explicit purpose, emit results at the **coarsest granularity still useful**, and evaluate re-identification risk **before opening query or sharing access**.

### 1.1. Comparing Raw vs. Aggregated Data

**Simulated raw records:**

| shipment_ref | recipient_phone | district | delivered_at | on_time |
|---|---|---|---|---|
| SHIP-TEST-001 | 0000000000 | Area A | 2026-11-24T10:00Z | true |
| SHIP-TEST-002 | 0000000001 | Area A | 2026-11-24T11:00Z | false |
| SHIP-TEST-003 | 0000000002 | Area B | 2026-11-25T13:00Z | true |

**Aggregated counts by area and week:**

| week_start | area_group | delivered_count | on_time_count |
|---|---|---:|---:|
| 2026-11-23 | Area A | 2 | 1 |
| 2026-11-23 | Area B | 1 | 1 |

The second table has no phone numbers or shipment IDs. Yet **Area B has only one shipment**. If a viewer knows who received a delivery in Area B that week, the aggregate reveals details about their order. Therefore, **stripping direct identifiers is not enough**.

### 1.2. Creating Aggregates Does Not Delete the Source

Running `SELECT area, COUNT(*) ... GROUP BY area` does not erase, anonymize, or shorten the retention of the source table. Raw data persists in databases, replicas, logs, warehouses, and backups unless handled by dedicated workflows. An aggregate output is a **new data asset** requiring its own owner, classification, and lifecycle.

### 1.3. The Same Calculation Carries Different Risks

- National quarterly delivery total: typically far less identifying than one row per house number.
- Hourly order counts for one customer: can constitute a **behavioral profile**, even though it is a count.
- Average salary across a 2-person group: knowing one person reveals the other's salary.
- Device failure rate per small clinic: can disclose health conditions if the group is rare.
- KPI displayed after applying an individual-level filter: turns an aggregate table into an individual query.

Privacy assessments must therefore inspect **dimensions, rarity, query interfaces, recipients, and external auxiliary data**, not merely the statistical function used.

## 2. Terminology and Conceptual Boundaries

| Term | Meaning | Do not confuse with |
| --- | --- | --- |
| **Raw record** | A single source data unit/event | Does not always contain direct PII |
| **Aggregation** | Summarizing multiple units via a computation | Anonymization |
| **Aggregate record** | One result row per group/window | Not guaranteed non-identifying |
| **Grain** | What unit one row represents | Physical file size |
| **Dimension** | Attribute used for grouping/filtering | Assuming any field is safe to group by |
| **Measure** | Count, sum, rate, etc. | Direct identifiers that ought to be dropped |
| **Materialized aggregate** | Precomputed/stored summary result | Transient query output lacking a lifecycle |
| **Pseudonymization** | Replacing identifiers with tokens while remaining linkable | Aggregation or anonymization |
| **Masking** | Hiding values on display/retrieval | Removing source data |
| **Anonymization** | Rendering data non-identifiable per contextual evaluation | Arbitrary `GROUP BY` results |
| **Suppression** | Withholding a group/cell value | Proof it cannot be inferred from totals/other cells |
| **Coarsening/generalization** | Broadening buckets: day -> week, district -> region | Guarantee of non-identification in all combinations |
| **Differential privacy** | Quantitative framework bounding one unit's influence via noise/clipping | Adding random numbers without analysis |
| **Secure aggregation** | Cryptographic/protocol setup hiding individual inputs from aggregator | Automatically protecting output against inference |
| **KPI/data product** | Decision metric/asset with owner and semantic contract | Ownerless output shareable without limits |
| **Feature aggregation** | Computing ML/AI features from multiple events | Assuming features are always non-sensitive |

### 2.1. Aggregation Differs From Sampling

Sampling selects a subset of data; aggregation combines multiple observations. You can **sample then aggregate**, yet sampling alone still preserves raw records for selected units. Selecting 1% of customers cannot be considered anonymization.

### 2.2. Aggregation Differs From Encryption

Encryption protects data in ciphertext under specific keys/conditions; aggregation creates **new derived information**. An encrypted aggregate can still disclose facts once decrypted and shared out of scope; conversely, a less sensitive aggregate still requires review before public release.

### 2.3. "Derived" Does Not Mean "Non-Personal Data"

A risk score, per-person transaction count, app open frequency, or average spend per device can still link back to individuals. Evaluate data categories **of the output**, rather than inheriting a "low" label merely because outputs are numeric.

## 3. Start With Purpose, Necessity, and Recipients

Before writing SQL, answer:

1. **Decision:** What decision does the metric consumer need to make?
2. **Purpose:** Is this processing approved in the data inventory/purpose register?
3. **Minimum data:** Which events, fields, and time periods are genuinely needed?
4. **Grain/dimensions:** What is the coarsest granularity still useful for the decision?
5. **Recipients:** Internal dashboard, vendor, public, ML feature service, or single tenant?
6. **Sensitivity:** Could outputs identify individuals or infer source data?
7. **Lifecycle:** How long is the aggregate kept, and how are source corrections/deletions handled?
8. **Evidence:** How are both KPI accuracy and privacy leakage tested and proven?

### 3.1. Example Necessity Matrix

Goal: weekly on-time delivery rate at a broad regional level.

| Source field | Needed for metric? | Decision |
| --- | --- | --- |
| `shipment_ref` | May be needed for **dedup at processing layer** | Exclude from aggregate output |
| `delivered_at` | Yes | Used to assign week; can keep only week bucket |
| `promised_at` | Yes if on-time is defined against promise time | Used in computation only; restrict raw output |
| `delivery_status` | Yes | Filter completed/valid events |
| `region_code` | Yes | Coarsen to approved level |
| `district/street/house_no` | No for this KPI | Exclude from pipeline/output |
| `recipient_phone` | No | Never copy to analytics |
| `customer_email` | No | Never copy |
| `driver_note` | No | Never copy free text |
| `payment_card_data` | No | Segregate from operational purpose |
| `event_id/source_version` | May be needed for dedup/quality | Keep in lineage with separate IAM and retention |
| `tenant_ref` | Needed for isolation | Enforce prior to aggregation; prevent cross-tenant exposure |

**Subtlety:** Omitting shipment IDs from aggregate outputs does not mean IDs are absent at every step. Pipelines may need opaque event/entity references for deduplication. Keep them strictly in **scoped staging/state** with tight lifecycles, never exposing them to dashboards.

### 3.2. Different Recipients Require Different Granularity

- Operations owners view metrics by region/day.
- Executive dashboards view monthly/macro-region numbers.
- External partners view only assigned orders or purpose-validated aggregates.
- Public reports require stronger coarsening/suppression/DP and review.
- AI feature services may consume high-risk per-subject features; never use the word "aggregate" to bypass user-level access controls.

### 3.3. "Legitimately Collected" Is Not Blanket Permission to Share

Data collected for shipping is not automatically cleared for feeding full raw contacts into marketing warehouses or AI training. A new aggregation is itself a processing activity creating an asset; check **purpose compatibility, recipients, and source authorizations**.

### 3.4. Avoid Building a Raw Data Lake Just for Small KPIs

If the objective is weekly order counts, examine computing aggregates **near the source** with minimal field emission instead of mirroring entire Customer/Order tables into the warehouse. Quality reconciliation should not be sacrificed, yet data minimization should be the default architectural choice.

## 4. Grain, Dimensions, and Measures

### 4.1. Grain Defines What One Row Represents

Examples:

- `one row per order`: each row represents one order.
- `one row per shipment`: one order may have multiple shipments.
- `one row per delivery attempt`: each shipment may undergo multiple attempts.
- `one row per customer per week`: one row per customer-week.
- `one row per region per week`: one row per region-week.

To count **orders**, running naive `COUNT(*)` over a delivery-attempt table inflates counts. Establish the **business key and dedup semantics** before aggregating.

### 4.2. Dimensions

Dimensions may be time buckets, region codes, platforms, channels, shipping tiers, or merchant categories. Each added dimension splits data into smaller groups.

Example:

```text
region = 5 choices
week = 52 choices
channel = 4 choices
service_tier = 3 choices

Potential groups = 5 x 52 x 4 x 3 = 3,120
```

Actual populated groups may be fewer since not every combination occurs. Yet adding `exact_time`, `postal_code`, `device_id`, or `customer_ref` drives cardinality toward raw record counts, erasing minimization benefits.

### 4.3. Measures

| Measure | Formula/meaning | Caution |
| --- | --- | --- |
| `COUNT(*)` | Eligible row count | Wrong if one entity emits multiple events |
| `COUNT(DISTINCT x)` | Unique entities by key | Differs from row count; key/state carries privacy risk |
| `SUM(amount)` | Total amount | Outliers can reveal individuals |
| `AVG(latency)` | Mean value | Cannot average averages across unequal group sizes |
| `MIN/MAX` | Extremes | Can expose a unique individual's value |
| `P50/P95` | Percentiles | Needs exact semantics; small groups risky |
| `rate` | Numerator/denominator | Zero denominator, mismatched filters, confidence |
| `histogram` | Distribution across bins | Narrow bins create small cells |
| `approx_distinct` | Estimated cardinality | Error bounds/mergeability/implementation specifics |
| `median` | Median | Cannot sum or average partition medians |

### 4.4. Additive, Semi-Additive, and Non-Additive

- **Additive:** `delivered_count` across **disjoint** groups can be summed for totals (barring duplicates).
- **Semi-additive:** end-of-day balances sum across accounts but **not** across time periods.
- **Non-additive:** averages, distinct counts, ratios, and percentiles cannot simply be added across groups.

Two-region example:

| Region | Orders | On time | Rate |
| --- | ---: | ---: | ---: |
| A | 10 | 9 | 90% |
| B | 100 | 50 | 50% |

The combined rate is not `(90% + 50%) / 2 = 70%`, but `(9 + 50) / (10 + 100) ≈ 53.64%`. Store **numerator and denominator** or mergeable state.

### 4.5. Defining Denominators and Exclusion Criteria

Does on-time delivery rate cover all shipments, delivered shipments only, or cancelled ones too? There is no universal denominator. Business owners must sign off on a semantic contract covering delayed, returned, cancelled, duplicated, and missing `promised_at` cases.

### 4.6. Data Classification at the Dimension Level

`region_code` may be fairly coarse, whereas `house_no` or `recipient_phone` acts nearly as a direct identifier. Even an ordinary-looking dimension like `merchant_category` can turn sensitive when combined with a small area and a single-transaction week.

**Output classification depends on the combined set of dimensions**, not merely individual field labels.

## 5. Aggregation Data Flow Architecture

```mermaid
flowchart TD
    A[Operational source / classified records] --> B[Purpose and field allowlist]
    B --> C[Tenant/row/field authorization]
    C --> D[Quality, event-time and dedup processing]
    D --> E[Aggregation engine / bounded state]
    E --> F[Privacy release policy]
    F --> G[(Aggregate store)]
    G --> H[BI Dashboard/API]
    G --> I[Approved ML/AI features]
    D --> J[Lineage and correction map]
    J --> K[Recompute / deletion workflow]
    G --> K
    L[Schema, labels, retention, ACL] -.-> G
    M[Metadata-only audit] -.-> H
    M -.-> I
```

### 5.1. Trust Boundaries

- **Source DB -> analytics pipeline:** never grant downstream services blanket raw DB reads.
- **Data processing -> aggregate store:** persist only approved output schemas; purge transient raw values promptly.
- **Aggregate store -> API/dashboard:** enforce recipient/tenant/purpose/dimension release policies.
- **Pipeline -> AI/ML:** feature aggregation carries different purposes and classifications from BI reports.
- **Aggregate -> public/partner:** evaluate small cells, differencing, and auxiliary sources.
- **Telemetry -> observability:** never log full events, customer IDs, or sensitive raw grouping keys.

### 5.2. Separating Three Data Assets

1. **Raw operational data:** collected under the original business purpose.
2. **Intermediate aggregation state:** may hold event IDs, subject keys, and temporary buckets; normally **unsafe for public release**.
3. **Released aggregate:** projection passing release controls, carrying output classification and viewer permissions.

**Never downgrade pipeline state to PUBLIC** just because the final report is approved.

### 5.3. Default-Deny Fields in Output

An output table should include only explicitly needed columns:

```yaml
data_product_ref: weekly_shipping_kpi_v2
source_assets:
  - shipping.delivered_events
purpose_ref: P-DELIVERY-OPERATIONS
grain: region_group_by_business_week
allowed_dimensions:
  - week_start
  - region_group
allowed_measures:
  - delivered_count
  - on_time_count
  - eligible_denominator
excluded_fields:
  - recipient_phone
  - full_address
  - customer_email
  - raw_payload
  - shipment_ref
  - driver_note
classification_ref: INTERNAL_REVIEWED
owner_ref: logistics_analytics
retention_policy_ref: approved_weekly_kpi_schedule
release_policy_ref: shipping-kpi-release-v2
schema_version: 2
```

This is **simulated metadata**, not a ready-made policy engine. `INTERNAL_REVIEWED` is an illustrative label, not blanket clearance for public disclosure.

## 6. Business-Accurate, Minimized SQL `GROUP BY`

### 6.1. Simulated Model

Suppose PostgreSQL has:

```sql
-- Example lesson schema: contains no real personal data.
CREATE TABLE shipment_events (
    tenant_ref       text NOT NULL,
    shipment_ref     text NOT NULL,
    event_ref        text NOT NULL,
    event_type       text NOT NULL,
    event_time       timestamptz NOT NULL,
    promised_at      timestamptz,
    region_group     text,
    ingestion_time   timestamptz NOT NULL,
    event_version    bigint NOT NULL
);
```

Each shipment can emit multiple events, including delivery attempts. This table omits phones/addresses because the KPI needs neither. Production systems add partitions/indexes, auth, dedup constraints, and retention; the schema above is purely illustrative.

### 6.2. Filter by Tenant Before Aggregating

A tenant-scoped report must enforce **verified tenant scoping at the source**, never trusting client-supplied `tenant_ref` or filtering after mixing tenants.

```sql
-- :trusted_tenant_ref must come from verified authorization context.
SELECT
    date_trunc('week', event_time AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS business_week_local,
    region_group,
    COUNT(*) AS delivered_event_rows
FROM shipment_events
WHERE tenant_ref = :trusted_tenant_ref
  AND event_type = 'DELIVERED'
GROUP BY 1, 2;
```

**Limitation:** This query counts `DELIVERED` rows, **not distinct shipments**. Duplicate delivery events skew the result. Deduplication using business semantics is mandatory before publishing.

### 6.3. Deduplicate Before Computing KPIs

Example picking the latest delivered event per `shipment_ref` within a tenant (one illustrative business rule; not universal across all event models):

```sql
WITH ranked AS (
    SELECT
        tenant_ref,
        shipment_ref,
        event_type,
        event_time,
        promised_at,
        region_group,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_ref, shipment_ref
            ORDER BY event_version DESC, ingestion_time DESC, event_ref DESC
        ) AS rn
    FROM shipment_events
    WHERE tenant_ref = :trusted_tenant_ref
      AND event_type = 'DELIVERED'
),
eligible AS (
    SELECT
        date_trunc('week', event_time AT TIME ZONE 'Asia/Ho_Chi_Minh')
            AS business_week_local,
        region_group,
        (event_time <= promised_at) AS on_time
    FROM ranked
    WHERE rn = 1
      AND promised_at IS NOT NULL
      AND region_group IS NOT NULL
)
SELECT
    business_week_local,
    region_group,
    COUNT(*) AS eligible_shipments,
    COUNT(*) FILTER (WHERE on_time) AS on_time_shipments
FROM eligible
GROUP BY business_week_local, region_group
ORDER BY business_week_local, region_group;
```

Decisions needing review: is `event_version` truly monotonic per shipment, how are event corrections handled, do cancellations/returns enter the denominator, which attempt governs multiple deliveries, and what is the business timezone? Never assume an illustrative query is universally valid.

### 6.4. Computing Rates and Avoiding Division by Zero

```sql
SELECT
    week_start,
    region_group,
    on_time_count,
    delivered_count,
    on_time_count::numeric / NULLIF(delivered_count, 0)
        AS on_time_rate
FROM weekly_shipping_aggregate
WHERE tenant_ref = :trusted_tenant_ref;
```

`NULLIF` avoids division by zero; a `null` output indicates **insufficient denominator data**, not a `0%` rate. Avoid emitting unlabeled `NaN`/`Infinity`.

### 6.5. `COUNT DISTINCT` Cannot Always Be Summed

Summing daily `COUNT(DISTINCT customer_ref)` values does not give weekly unique users because one user appears on multiple days. Weekly uniqueness requires **deduping over the target window and scope** or using reviewed estimation structures while guarding state holding identifiers.

### 6.6. Never `SELECT *` Into Analytics Warehouses

`SELECT *` from production to staging copies contacts, addresses, free text, credential refs, and any future fields added to source schemas. Enforce a **field allowlist at ingestion** and guard against schema drift so new fields do not quietly flow into BI.

## 7. Time, Windows, and Timezones

### 7.1. Event Time, Processing Time, and Ingestion Time

- **Event time:** when the business event actually occurred.
- **Ingestion time:** when the pipeline received the event.
- **Processing time:** when the aggregation executed.

A delivery at 23:59 ingested after 00:05 belongs to the **prior business day**. Using ingestion time as event time misaligns KPIs whenever definitions rely on delivery timestamps.

### 7.2. Tumbling, Sliding, and Session Windows

| Window type | Meaning | Risk |
| --- | --- | --- |
| **Tumbling** | Disjoint intervals: week/day/5 min | Late events need corrections |
| **Sliding/hopping** | Overlapping intervals emitted every step | Double counting across windows; differencing risk |
| **Session** | Grouped by subject/device inactivity gaps | Requires identity keys; can profile individuals |
| **Calendar/fiscal period** | Month/quarter/accounting cycle | DST/timezone/cutoff rules |
| **Lifetime aggregate** | Cumulative total | Retention and inference via per-update deltas |

### 7.3. Timezone Is Not Decorative

For instance, `2026-11-30 00:10 Asia/Ho_Chi_Minh` falls on a different date than UTC. When bucketing by week, document timezone/cutoff rules, retain offsets or normalized UTC timestamps, and convert to business time **at grouping time**.

Note that PostgreSQL `date_trunc('week', ts AT TIME ZONE zone)` returns a **local `timestamp` without timezone** representing the bucket. For API serving, document types/zones explicitly rather than presenting it as a UTC instant.

### 7.4. Watermarks and Late Events

In streaming aggregation, watermarks bound expected lateness. When an event arrives past the watermark, pipelines may:

- Accept it and emit a **correction/retraction**.
- Route it to batch reconciliation.
- Place it in dead-letter/review storage with proper retention.
- Reject it per an approved policy.

Do not simply "drop late events" to save compute if doing so significantly skews metrics; equally, do not retain raw events indefinitely.

### 7.5. Update Cadence Can Reveal New Records

A public dashboard displaying minute-by-minute totals rising from 0 to 1 reveals an individual event just happened. Evaluate **release cadence, minimum group sizes, publication delays, aggregation granularity, and differencing inference**.

## 8. Batch Aggregation and Materialization

### 8.1. Batch Flow

```mermaid
flowchart LR
    A[(Operational source)] --> B[Approved field projection]
    B --> C[Scoped staging + dedup]
    C --> D[Batch GROUP BY]
    D --> E[Output privacy checks]
    E --> F[(Materialized aggregate)]
    F --> G[Authorized dashboards]
    H[Lineage + schedule] -.-> D
    I[Cleanup / retention] -.-> C
    J[Review + monitoring] -.-> F
```

Batch fits use cases without near-real-time needs. It allows coarser output time granularity (weekly vs. minute-level) and avoids streaming raw payloads to many consumers.

### 8.2. Materialized Views Are Not Automatically Data Minimization

Materialized views can retain raw counts/sums or keep direct identifiers in grouping keys. A view with `GROUP BY user_id` remains a **per-user profile**, not a broadly shareable aggregate.

### 8.3. Refresh and Consistency

A batch job may fully refresh, incrementally overwrite partitions, or recompute adjusted windows. Ensure:

- Atomic publishing of output versions.
- Idempotent job/window keys.
- Source watermarks and completeness metadata.
- Late/corrected event strategies.
- Output validation prior to replacing production dashboards.
- Cleanup of temporary tables.
- Never log raw failed rows.

### 8.4. Staging Has Its Own Lifecycle

Even if outputs have three columns, batch staging may hold raw event IDs and timestamps/details. Staging requires an owner, access control, encryption, TTL, and failure cleanup—never retained indefinitely "for debugging."

### 8.5. Incomplete Data vs. True Zero

When source data is missing due to an outage, never publish `count=0` as if zero deliveries occurred. Emit safe `data_freshness`, `coverage_status`, and `as_of` metadata distinguishing **true zero, missing, suppressed, and partial**.

## 9. Stream Aggregation and Stateful Processing

### 9.1. Stream Processors Retain State

Kafka/Flink/Streams or similar engines can store:

- Dedup keys/event IDs.
- Window accumulators.
- Counts/sums/histograms.
- Timers/watermarks.
- Changelogs, state store snapshots, and checkpoint backups.
- Retry/DLQ payloads.

Even when a Kafka output topic carries only counts, **state stores and changelogs may contain identifiers**, needing matching classification and retention.

### 9.2. Incremental Aggregation

For disjoint updatable windows:

```text
aggregate_key = (tenant, business_week, region_group)
state = {delivered_count, on_time_count, source_watermark}
on accepted event:
  if event is newly eligible:
    delivered_count += 1
    if on_time: on_time_count += 1
on corrected/retracted event:
  subtract or recompute prior contribution
```

This is **pseudocode**. Real pipelines need dedup, engine-level exactly-once/at-least-once semantics, event versioning, and out-of-order handling—never assuming "consumer runs once" over retrying brokers.

### 9.3. Retractions and Corrections

If a shipment initially counted as on-time is later corrected to late, adjust numerator/denominator accordingly rather than adding blindly. Restricted, time-bounded source contribution ledgers **sized to correction windows** may be kept without retaining superfluous raw contacts.

### 9.4. Overlapping Event-Time Windows

One shipment can fall into multiple sliding windows; summing window outputs double-counts. Beyond correctness bugs, overlapping windows raise **differencing risk** when users query multiple overlapping frames.

### 9.5. Stream State Checkpoints and Backups

State store backups, changelogs, and DLQs are copies too. If state stores hold `customer_ref` for deduplication, you cannot inherit the final output's low classification. Enforce IAM, TTL, and deletion/restore reconciliation.

### 9.6. Refresh Speed vs. Privacy

Not every KPI needs event-by-event updates. When only weekly reporting is needed, real-time updates raise individual inference risk across consecutive snapshots. Publication delay can act as a **risk-reduction measure**, though never proof of anonymity on its own.

## 10. Data Quality: Get the Math Right Before Release

### 10.1. Common Errors

- Duplicate ingestion.
- Missing or delayed events.
- Wrong timezones.
- Null `promised_at`/region.
- Region reclassification.
- Refunds/cancellations/returns.
- Business status updates post-reporting.
- Join fan-out multiplying records.
- Distinct counts at the wrong grain.
- Mismatched currency units/tax rules.
- Outliers/negative amounts.
- Overlapping filter scopes.
- Schema drift and new fields.

A miscalculated KPI drives bad business decisions; yet "fixing" it by **retaining full raw PII indefinitely** creates another privacy liability. Balance accuracy and minimization deliberately.

### 10.2. Join Fan-Out

Joining an `Order` with 3 order items and 2 delivery attempts yields 6 rows. Summing order amount after joining **multiplies revenue sixfold**. Normalize grain or pre-aggregate each table to the shared business key prior to joining.

### 10.3. Null Semantics

`COUNT(*)` counts all rows while `COUNT(column)` skips nulls; `AVG` ignores nulls in most SQL engines. When null means "unknown" rather than "0," do not coerce via `COALESCE(..., 0)` merely for tidier charts.

### 10.4. Data Freshness and Backfills

Dashboards may reflect incomplete data when batches lag; include `data_as_of`, `completeness`, and semantic versions. Backfills recompute history and alter past numbers—audit versions and avoid keeping stale outputs forever.

### 10.5. Accurate Numbers Are Not Automatically Releasable

A mathematically accurate `COUNT=1` can still leak when published. Maintain **two independent gates**: data-quality validation and privacy/security release validation.

## 11. Additivity and Safe Combination

### 11.1. When Are Sums and Counts Additive?

If each record maps to **strictly one** disjoint subgroup, `count_total = Σ count_group`. When grouping by tags or multi-valued categories, one record enters multiple groups so group sums exceed the unique total.

### 11.2. Ratio-of-Sums vs. Average-of-Ratios

Platform-wide on-time rates must be computed from combined numerators and denominators, never unweighted averages of regional rates.

```text
Region A: 9/10  = 90%
Region B: 50/100 = 50%

True combined: 59/110 ≈ 53.64%
Unweighted avg: (90% + 50%)/2 = 70%  <- wrong for overall rate
```

### 11.3. Distinct Counts Are Not Simply Additive

If one user buys in both week A and week B (or across two channels), adding per-group `COUNT(DISTINCT user_ref)` double-counts that user. Use set operations or mergeable sketches with clear memory, accuracy, and privacy trade-offs.

### 11.4. Do Not Merge Percentiles by Averaging Percentiles

Combining region A's P95 and region B's P95 by averaging them does not yield the global P95. Compute over underlying distributions or use vetted mergeable sketches with documented error bounds.

### 11.5. Do Not Retain All Raw Values Just for Percentiles

If dashboards only need approximate latency distributions, consider **mergeable histograms/sketches** with documented error instead of archiving every request-level latency + PII. Sketch states can still face inference risks in certain contexts, needing classification and access control.

### 11.6. Extreme Values Can Disclose

`MIN`, `MAX`, top-1, or `SUM` over small groups can expose one individual's value. A privacy release policy may restrict functions or groups even when business accuracy is sound.

## 12. From Aggregation to Analytics Data Products

### 12.1. Every Aggregate Needs a Contract

A data product should define:

- Name, owner, approved purpose, and recipients.
- Source assets and data categories.
- Source query/filter/tenant boundaries.
- Grain and keys.
- Dimension allowlists.
- Measures, formulas, numerators/denominators.
- Timezone/window and late-event semantics.
- Exclusion, deduplication, and null rules.
- Output classification and release policy.
- Access grants and API/query restrictions.
- Retention, refresh/backfill, and correction/deletion rules.
- Lineage, quality checks, and version.
- Evidence and residual privacy risks.

### 12.2. Example Contract

```yaml
product_ref: logistics_weekly_on_time_v2
owner_ref: logistics_data_owner
purpose_ref: P-DELIVERY-PERFORMANCE
source_asset_refs:
  - shipment_events_minimized
grain: tenant_region_week
trusted_scope:
  tenant_ref_source: authenticated_context
dimensions:
  - region_group
  - week_start_local
measures:
  - eligible_shipments
  - on_time_shipments
  - on_time_rate
formula:
  rate: on_time_shipments / eligible_shipments
  zero_denominator: null
event_time:
  timezone: Asia/Ho_Chi_Minh
  week_start: monday
dedup:
  source_key: shipment_ref
  version_rule: approved_delivery_finalization_version
missing_data:
  unknown_region: exclude_with_quality_counter
output_classification: REQUIRES_PRIVACY_REVIEW
release_policy_ref: logistics-aggregate-release-v2
retention_policy_ref: approved-weekly-metrics-retention
source_correction:
  strategy: recompute_affected_window
tests:
  - business_kpi_accuracy
  - tenant_isolation
  - small_cell_release
  - overlapping_query_difference
  - source_deletion_reconciliation
status: illustrative_only
```

This is an **educational contract** with simulated fields. `REQUIRES_PRIVACY_REVIEW` signifies **not yet cleared for public release**, rather than a standardized global taxonomy label.

### 12.3. KPI Owner vs. Data Product Owner

Business stakeholders own **definitions and purpose**; data engineering owns implementation; security/privacy reviews **scope, release, and retention**; SRE/analytics platform owns operations. Modelers or dashboard authors cannot unilaterally repurpose sources.

### 12.4. Maintain Lineage Without Storing Raw Identity

Lineage can record `source_asset_ref`, schema versions, ranges/watermarks, and job IDs. Never embed lists of customer emails inside materialized tables to "explain" aggregates. If record-level reconciliation is necessary, keep mappings in **restricted operational state** with separate retention and auditing.

## 13. Why Can Aggregated Data Still Leak Information?

Aggregate outputs reduce direct identifiers yet do not eliminate identifiability or attribute inference. Risk reviews must inspect **context, observability, external data, group uniqueness, and query sequences over time**.

### 13.1. Singling Out From Small Groups

Suppose a dashboard publishes:

| Week | Area | Customers buying sensitive service |
| --- | --- | ---: |
| 2026-W48 | Small Area A | 1 |

If residents know only one person in the area used the service recently, `count=1` discloses facts about them. Even without names or emails in outputs, **attributes leak**.

### 13.2. Linkability Across Multiple Dimensions

A group might seem sizable along each axis individually, yet `age_band + region + rare_product + week + device_type` narrows down to nearly one person.

Risk rises when recipients hold auxiliary datasets: public registries, delivery schedules, social media posts, event calendars, partner records, or earlier reports.

### 13.3. Membership Inference

If an aggregate visibly shifts after person X joins the system, an observer can deduce whether X appears in the dataset. For sensitive services, confirming **membership** alone leaks private facts even without transaction amounts.

### 13.4. Attribute Inference

An observer knows everyone in the group except X, plus the group total. Subtracting known values yields X's value. This is **differencing via auxiliary knowledge**, which omitting email alone cannot stop.

### 13.5. Group Privacy

Even without isolating one individual, aggregates can profile small cohorts or sensitive communities, impacting decisions affecting them. Impact assessments must weigh **participants, groups, and usage purpose**.

### 13.6. Re-Identification Is a Conditional Risk

There is no simplistic rule like "count >= 10 is always anonymous" for every dataset and release. Thresholds depend on domain, cardinality, value skew, cadence, recipients, auxiliary data, and controls. Apply an "anonymized" label only after competent review, never simply from a `GROUP BY` clause.

## 14. Small Cells, Suppression, and Complementary Suppression

### 14.1. Primary Suppression

A policy may withhold cells below a reviewed threshold, e.g., `eligible_shipments < k`. However:

- `k` is an **illustrative policy parameter**, not a universal legal threshold.
- Define the **unit** counted: rows, shipments, or distinct subjects.
- High counts can still leak attributes if all members share a rare value.
- A suppressed cell can still be solved from totals and remaining cells.

### 14.2. Complementary Suppression

Consider:

| Area | Orders |
| --- | ---: |
| A | 60 |
| B | 39 |
| C | *suppressed* |
| **Total** | **100** |

Even with C hidden, viewers compute `100 - 60 - 39 = 1`. **Hiding C while leaving totals and other cells exposed is insufficient.**

Complementary suppression withholds additional cells or totals to prevent solving for suppressed values—yet choosing safe cells requires examining the **entire set of published tables and queries**, not single tables in isolation.

### 14.3. Filters Can Defeat Suppression

If dashboards allow filtering `all regions` and `all regions except A`, subtracting the two reveals A even when A is hidden on another view. Control the **query space** and relationships across views/reports.

### 14.4. Coarsening and Generalization

Techniques include:

- Granular postal codes -> broader regions.
- Hours/minutes -> weeks/months.
- Exact ages -> wide age bands.
- Rare product codes -> parent categories.
- Per-device counts -> channel counts.
- Rare top-N categories -> `OTHER` bucket upon review.

Coarsening lowers precision, yet outputs still need **small-cell checks across every filter** and reviews against other releases.

### 14.5. Never Replace Suppressed Cells With Zero

Showing `0` for suppressed cells misleads analysts into thinking zero transactions occurred and enables inference. Use explicit statuses like `SUPPRESSED` or `NOT_RELEASED`, keeping true values out of tooltips and CSV exports.

### 14.6. Keep Secret Counts Out of Metadata

Even when a cell is hidden, API payloads may expose `rowCount=1`, tooltips, sort order, pagination totals, query stats, or error strings revealing group sizes. Review the **full response contract**, not just rendered display values.

### 14.7. Naive Noise Injection and Rounding

Rounding counts to multiples or adding simple random noise lowers accuracy without **automatically providing formal privacy guarantees**: repeated observations, subgroup differences, or side information can undo naive noise. Document protection goals, threat models, and verification.

## 15. Differencing Attacks and Query Composition

### 15.1. Single-Member Difference

Suppose a dashboard returns:

```text
Total revenue of region X: 8,000 units
Total revenue of region X excluding customer C: 7,500 units
Difference: 500 units contributed by C
```

If observers manipulate filters down to "add/exclude one person," they infer C's contribution. Each query alone looks like a valid aggregate; **composition** creates the leak.

### 15.2. Differencing Across Publication Periods

A total published every minute after one new transaction discloses that transaction's amount. Confidentiality depends not just on static group size, but on **period-over-period deltas**.

### 15.3. Differencing Through Overlapping Filters

```text
Query 1: count(region in {A, B})
Query 2: count(region = A)
Difference gives count(region = B)
```

If B is suppressed yet Queries 1 and 2 succeed, suppression fails. Query engines must reason about **query universes and release policies**, not merely single-response cell sizes.

### 15.4. Tracker and Auxiliary Queries

An attacker can use "most of the population minus a few known individuals" to isolate targets. Where dashboards allow arbitrary SQL, free-text filters, or user-defined segments, subset combinations grow too vast for manual review. Prefer **fixed approved reports**, restricted filter sets, output reviews, or statistical mechanisms with privacy accounting.

### 15.5. Rate Limiting Is Not a Privacy Guarantee

Rate limits slow one actor down yet fail against multiple accounts, shared screenshots, or cross-checking published reports. Treat rate limiting as **defense in depth** alongside query restrictions, coarsening, and privacy reviews.

### 15.6. Cached Results Can Leak Too

Caching by overly granular keys such as `customer_email=...` leaves identifiers in cache keys/logs. Scope caches by **recipient, scope, and policy version**, preventing cross-tenant leakage.

### 15.7. Blocking Single-Record Groups Does Not Fix All Leaks

A group of size 20 can leak if one individual holds an extreme outlier or all others have known values. Evaluate **measure sensitivity beyond counts**, including `SUM`, `AVG`, `MAX`, and distributions.

## 16. k-Anonymity and Key Limitations

### 16.1. Concept of k-Anonymity

A microdata release is `k`-anonymous for a set of quasi-identifiers if each combination of quasi-identifier values appears at least `k` times. It models one linkage protection property, without securing all attribute inferences.

For **aggregate tables**, merely requiring `COUNT >= k` in each cell **does not prove k-anonymity** in the microdata sense. The two concepts relate practically yet apply differently.

### 16.2. Homogeneity Attack

If all 10 people in a group share the same sensitive attribute, an observer knowing someone belongs to that group immediately learns their attribute. Group thresholds alone do not prevent **attribute homogeneity**.

### 16.3. Background Knowledge Attack

If an attacker knows person X is in the group and knows values for most other members, they can deduce X. Protections must consider **auxiliary information**, not counts alone.

### 16.4. l-Diversity, t-Closeness, and Scope of Application

Models like l-diversity and t-closeness address k-anonymity gaps for microdata disclosure, yet carry assumptions and limits of their own. Never stamp their names onto a dashboard as a "safety badge" without checking datasets, threat models, and release modes.

### 16.5. When Are Thresholds and Coarsening Reasonable?

Thresholds and coarsening are **practical controls** for fixed-group reports with limited audiences and non-arbitrary queries. For ad-hoc queries, repeated releases, and adversarial inference, evaluate **privacy accounting, query restrictions, or stronger mechanisms**.

## 17. Differential Privacy: Intuition and Foundations

### 17.1. The Problem It Addresses

Published statistics shift if one person's data enters or leaves. **Differential privacy (DP)** provides a quantitative guarantee that randomized outputs do not shift excessively due to one unit's presence or contribution under a defined **neighboring datasets** rule and mechanism assumptions.

A mechanism `M` satisfies \((\varepsilon,\delta)\)-DP if for all neighboring datasets `D`, `D'` and all measurable output sets `S`:

\[
\Pr[M(D)\in S] \le e^\varepsilon \Pr[M(D')\in S] + \delta.
\]

This is a **general mathematical definition**. Proper implementation requires specifying the privacy unit (user, household, shipment...), adjacency, clipping bounds, and noise mechanism—not merely putting two numbers in YAML.

### 17.2. ε (Epsilon) and δ (Delta)

- `ε` bounds how much output distributions can differ across neighboring datasets; smaller values give tighter privacy bounds within the same setup.
- `δ` permits a tiny additive failure/exception slack in approximate DP, chosen and justified per policy.
- There is no single "universally safe" `ε` across all organizations, domains, and releases.
- DP guarantees do not replace **authorization, purpose limitation, raw data security, governance, or retention**.

### 17.3. Privacy Unit Is Central

If one customer generates 200 shipments, **event-level** protection (adding/removing one event) is far weaker than **user-level** protection (adding/removing all contributions from one customer). Where individuals require protection, evaluate **user-level adjacency and contribution bounds**.

A pipeline computing event `COUNT(*)` with noise calibrated to sensitivity=1 will **not** achieve user-level DP when one user contributes many events.

### 17.4. Sensitivity and Contribution Clipping

For a count where each user contributes at most one unit per bucket, user-level sensitivity may be 1. If a user can contribute up to `c` events without clipping, sensitivity increases accordingly.

To enforce user-level bounds, pipelines can:

1. Group events by user inside **restricted state**.
2. Bound per-user contributions across time/buckets.
3. Clip numerical values to an approved range.
4. Apply the DP mechanism calibrated to that sensitivity.
5. Never export identity mappings to released outputs.

Retaining user-level mapping state for clipping creates a **sensitive data asset** requiring IAM, retention, deletion, and strict non-disclosure.

### 17.5. Laplace Mechanism: Conceptual Illustration

For a `COUNT` query with sensitivity \(\Delta f = 1\) and parameter `ε`, the Laplace mechanism can output:

\[
\tilde{f}(D) = f(D) + \operatorname{Laplace}(0, \Delta f / \varepsilon).
\]

This is a **mathematical formula**, not something guaranteed by invoking standard `Random`. It requires vetted CSPRNG/DP libraries, exact adjacency, bounded sensitivity, concurrency safety, repeated-release accounting, and implementation review.

### 17.6. Clipping and Bias

Clipping per-user amounts to a cap bounds sensitivity yet **alters the target statistic** when outliers exist. Document post-clipping KPI semantics, utility impacts, and potential bias/disparate impacts rather than presenting clipped figures as exact unclipped revenue.

### 17.7. Noisy Outputs Can Be Negative

Noisy counts can turn negative or fractional. Post-processing such as clamping at 0, rounding, or combining with other outputs does **not weaken DP** when applied strictly to DP outputs, yet can introduce bias or inconsistency. Document semantics clearly and avoid feeding noisy figures into decisions demanding exact ground truth.

## 18. Differential Privacy: Composition, Budgets, and Limits

### 18.1. Multiple Queries Consume Privacy Budget

Running multiple DP mechanisms over the same population and publishing all outputs causes privacy loss to **accumulate**. Under basic composition, `k` mechanisms each satisfying \((\varepsilon_i,\delta_i)\)-DP under the same adjacency satisfy \((\sum \varepsilon_i,\sum \delta_i)\)-DP; advanced privacy accountants yield tighter bounds under specific conditions.

Never reset budgets arbitrarily by switching endpoints, dashboards, or services while querying the same underlying subjects.

### 18.2. Repeated Noisy Queries Are Not Harmless

If identical queries inject fresh independent noise each call, averaging repeated calls cancels noise and exposes true values. Maintain **privacy accounting, caching, and release controls** for repeated statistics. Deterministically caching noisy responses has distinct semantics and does not stop users from varying dimensions or windows to probe nearby sets.

### 18.3. Illustrative DP Budget Registry

```yaml
release_policy_ref: reviewed-private-weekly-stats-v1
status: illustrative_only
protected_unit: verified_subject_ref
adjacency: add_or_remove_one_subject
approved_population_ref: eligible_shipping_subjects
contribution_bound_per_period: 3
bounded_measure:
  type: count
  lower: 0
  upper: 3
mechanism_ref: vetted_dp_aggregate_library
privacy_budget:
  epsilon_total: requires_contextual_approval
  delta_total: requires_contextual_approval
  accountant_ref: protected_release_ledger
repeat_release:
  cache_semantics: reviewed
  ad_hoc_queries: restricted
recipient:
  role_ref: approved_analytics_consumer
output_classification: REVIEW_BEFORE_PUBLIC_RELEASE
audit:
  log_query_template_and_budget_usage: true
  log_raw_subject_ids: false
```

Never pick arbitrary `ε`/`δ` numbers and call them production-ready. Fields marked `requires_contextual_approval` indicate **not yet approved for deployment/publication**.

### 18.4. Cross-Product Privacy Loss Accounting

If a subject appears in Shipping KPIs, Marketing KPIs, and AI feature summaries—each using DP separately—privacy loss accumulates across overlapping populations and adjacencies. Governance needs **cross-product composition accounting**, not just per-endpoint tracking.

### 18.5. DP Does Not Handle Unmodeled Correlated/Temporal Inference

A DP mechanism holds mathematical guarantees strictly for its modeled adjacency and scope. Real-world protection across multiple releases, auxiliary data, and longitudinal periods still relies on **accounting, privacy units, contribution bounds, and threat models**. Never advertise "DP = impossible to re-identify" or "DP output is always safe for public release."

### 18.6. When Is DP Unnecessary?

Internal dashboards with strict permissions, large fixed groups, restricted dimensions, and low risk may rely on reviewed suppression, coarsening, and access controls. DP introduces utility and engineering costs unnecessary for every use case. Base choices on risk, recipients, query flexibility, and evidence—not trends.

### 18.7. Secure Aggregation vs. Differential Privacy

In federated analytics, **secure aggregation** enables a server to obtain sums without seeing individual client inputs under its protocol and threat model. Yet sums can still leak if cohorts are tiny or queries repeat. DP protects statistical outputs against inference, while secure aggregation protects **input confidentiality during computation**; they complement rather than replace each other.

## 19. Output Risk-Mitigation Selection Table

| Control | Primary effect | Limitations |
| --- | --- | --- |
| **Purpose/field minimization** | Less raw data enters pipeline | Does not stop output inversion |
| **Tenant/row-level authorization** | Prevents cross-scope mixing | Authorized viewers still pose inference risks |
| **Coarsen dimensions** | Reduces granularity | Rare cohorts may persist |
| **Suppress small cells** | Hides tiny cohorts | Vulnerable to total/filter differencing |
| **Complementary suppression** | Blocks simple subtraction | Hard to maintain across multiple/ad-hoc releases |
| **Fixed query templates** | Bounds query space | May limit exploratory needs |
| **Query/result rate limits** | Curbs abuse and volume | Not an inference guarantee |
| **Output delay/batching** | Reduces real-time timing inference | Auxiliary data and overlaps remain |
| **Rounding/coarse bins** | Reduces precision | Reversible across repeated observations |
| **DP with proper accounting** | Quantitative bounds under adjacency | Noise, utility loss, implementation complexity |
| **Secure aggregation protocol** | Protects inputs during computation | Does not automatically stop output inference |
| **Per-recipient access review** | Restricts audience | Does not sanitize outputs if forwarded |
| **Provenance/quality validation** | Accurate, explainable KPIs | Does not replace privacy release controls |
| **Retention/deletion propagation** | Limits copy exposure | Cannot force recall of downloaded exports without cooperation |

### 19.1. Defense in Depth Over a Single Switch

A release may combine **fixed dimensions, merged regions, small-cell suppression, total/overlap reviews, and audience scoping**. Test the **combined system**, not each control separately.

### 19.2. Layer Controls Across Data Stages

- Raw source: IAM/tenant/field enforcement and minimization.
- Intermediate state: IAM/encryption/TTL and controlled subject mappings.
- Aggregation engine: data contracts and contribution validation.
- Release gateway: group sizes, query composition, and vetted DP if chosen.
- API/dashboard: recipient-specific views, pagination/export guards.
- Archives/backups: retention and restore reconciliation.

### 19.3. Never Equate "Risk Reduced" With "Risk Eliminated"

Controls lower probability and impact rather than proving universal anonymization. Reports must explicitly state **assumptions, limitations, recipient scopes, and residual risks**.

## 20. Data Isolation: Multi-Tenant Aggregation

### 20.1. One Tenant Must Never Benefit From Out-of-Scope Data

For Tenant A's KPI, filter Tenant A data **before aggregating**. Running `GROUP BY tenant_ref` and selecting only row A afterward can still leak Tenant B existence or volume via execution diagnostics, intermediate stores, query cost timings, or cache bugs; enforce scope at the source.

### 20.2. Row-Level Security and Service Identities

PostgreSQL RLS or data-layer ABAC supports tenant isolation, provided you check:

- Whether the runtime database role bypasses RLS.
- `SECURITY DEFINER` functions/views and privilege escalation.
- Whether connection pooling retains stale tenant session variables.
- Whether multi-tenant batch jobs enforce strict purpose and output separation.
- Whether native SQL or external warehouse tables bypass app filters.
- Whether export jobs use broader service accounts than dashboards.

Never trust a client-supplied `tenant=A` parameter on its own.

### 20.3. Guarded PostgreSQL Aggregate

```sql
-- :trusted_tenant_ref comes from verified principal/session context,
-- never from unauthenticated body/query parameters.
SELECT
    week_start,
    region_group,
    SUM(eligible_shipments) AS eligible,
    SUM(on_time_shipments) AS on_time
FROM weekly_shipping_aggregate
WHERE tenant_ref = :trusted_tenant_ref
GROUP BY week_start, region_group;
```

A cross-tenant public benchmark requires its **own purpose and release policy**—never reuse company-wide totals through a developer role scoped only to Tenant A.

### 20.4. Cross-Tenant Benchmarks

A benchmark showing median performance across tenants can disclose another tenant's numbers when few tenants exist or peers are known. Review **whether the protected unit is tenant or user**, cohort sizes, release conditions, and consent/contract/cross-purpose terms. Never assume "it's just a median" makes sharing safe.

### 20.5. Properly Scope Caches and Materialized Views

Cache keys should include `product/version/tenant/recipient/release_policy` or equivalent isolation so tenants never read another's results. Shared `region_group` labels across tenants do not allow sharing aggregates.

### 20.6. Error Responses and Metadata Can Leak Too

A denied query returning `group size 1 is below threshold` inadvertently leaks the count. Return **safe policy error codes** hiding raw counts whenever recipients lack clearance. Never transmit hidden cell values to clients just to conceal them with CSS.

## 21. Analytics APIs: Filter Allowlists and Query Budgets

### 21.1. Never Accept Arbitrary SQL From Dashboard Clients

An endpoint like `POST /analytics/query` taking free-form SQL lets users stack filters until cohorts shrink to one person or dump source tables. For general consumers, enforce **approved query templates** and dimension filter allowlists.

### 21.2. Sample Request/Response

```json
{
  "metric_ref": "delivery_on_time_rate_v2",
  "period": "WEEK",
  "region_group": "ALL_APPROVED",
  "date_from": "2026-11-02",
  "date_to": "2026-11-30"
}
```

Response:

```json
{
  "metric_ref": "delivery_on_time_rate_v2",
  "data_version": 2,
  "timezone": "Asia/Ho_Chi_Minh",
  "data_as_of": "2026-11-30T08:00:00Z",
  "status": "AVAILABLE",
  "rows": [
    {
      "week_start": "2026-11-23",
      "region_group": "REGION_LARGE_A",
      "eligible_shipments": 110,
      "on_time_shipments": 59,
      "on_time_rate": 0.53636
    }
  ]
}
```

Numbers are **simulated**. Production responses must enforce release policies; never assume `110` clears publication for all purposes without reviewing units, overlaps, and context.

### 21.3. Query Decision Pipeline

```mermaid
flowchart TD
    A[Authenticated analytics request] --> B[Resolve actor/tenant/purpose]
    B --> C[Metric + filter allowlist]
    C --> D[Query budget/abuse checks]
    D --> E[Authorized aggregate computation/cache]
    E --> F[Small-cell + overlap/DP release policy]
    F --> G{May disclose?}
    G -->|No| H[Suppressed/denied safe response]
    G -->|Yes| I[Authorized projection + metadata]
    H --> J[Metadata-only audit]
    I --> J
```

### 21.4. Dynamic Filters Require Authorization-Level Review

Exposing `street`, `exact_age`, `device_id`, or `customer_ref` in API filters changes **granularity and inference risk**, not merely frontend UI options. Require business/security/privacy review, tests, and versioned contracts before rollout.

### 21.5. Pagination, Sorting, and Total Counts

An API might mask row counts while returning `totalRows=1`, sorting by hidden metrics, or allowing unfiltered CSV exports. Enforce consistent release policies across **metadata, sort options, facets, drilldowns, tooltips, downloads, and thumbnails**.

### 21.6. Appropriate Quotas and Rate Limits

Bound query counts and window sizes by actor/tenant/product, while recognizing privacy accounting needs **global cross-query awareness**. Rate limits support defense in depth without replacing overlap evaluations or formal DP accounting.

## 22. BI Dashboards, Exports, and Visualization Pitfalls

### 22.1. Visualizations Still Transmit Data Values

Line/bar charts, heatmaps, hover tooltips, and CSV downloads simply render the same underlying aggregates. "Showing only a chart" does not bypass release policies when numbers appear in tooltips, browser network payloads, or exports.

### 22.2. Drill-Downs Can Destroy Coarseness

A province-level dashboard may look safe, yet drilling province -> district -> street -> hour creates groups of one. Enforce **minimum drill-down floors and per-view policies**, not only on the initial landing chart.

### 22.3. Small-Cell Suppression and Cross-Filters

If a cell is suppressed yet users combine cross-filters to solve for it, the policy fails. Test **all, exclude-one, adjacent periods, overlapping categories, and total vs. subgroup** views.

### 22.4. Dashboard Sharing and Snapshots

Exporting PDFs, screenshots, or spreadsheets carries data outside BI portal permissions. Apply recipient classification, watermarks/metadata where suitable, retention, and explicit revocation limits—revoking portal access does not delete downloaded files.

### 22.5. Synthetic Demonstrations

Use synthetic aggregated datasets for internal training or slides; never paste real customer datasets into presentation screenshots. Clearly mark synthetic groups to avoid confusion with real metrics.

### 22.6. KPI Status, Freshness, and Suppression Semantics

Cells can be `AVAILABLE`, `SUPPRESSED`, `NOT_READY`, `NOT_APPLICABLE`, or `ERROR`. Never flatten them to `0`, which breaks analysis and leaks via missing-pattern signals.

## 23. Aggregation for AI and ML Feature Engineering

### 23.1. Feature Aggregates Can Be Highly Personal

Examples:

- `orders_last_7_days_per_customer`
- `average_spend_by_device_last_30_days`
- `late_deliveries_per_driver`
- `support_tickets_last_90_days`
- `embedding_cluster_frequency`

Despite using `COUNT`/`AVG`, these act as **per-subject behavioral profiles**, never public aggregates. They require dedicated purpose, user-level protection, permissions, feature retention, and impact assessments.

### 23.2. Population Aggregates vs. Subject Aggregates

| Category | Grain | Risk |
| --- | --- | --- |
| Weekly regional KPI | Region/week | Small-cell/linkability |
| Customer rolling 30-day count | Customer/window | Profiling, subject access rights |
| Device anomaly rate | Device/window | Linkability, sensitive telemetry |
| Merchant benchmark | Merchant/population | Cross-tenant competitor disclosure |
| Training dataset histograms | Grouped feature bins | Membership/attribute inference |
| Model monitoring distributions | Cohort/time | Small groups, drift explanations |
| Team LLM usage volume | Team/time | Can infer individual activity |
| Embedding aggregates/centroids | Semantic cohort | Membership/inversion/association risks depending on model |

### 23.3. Feature Stores Are New Data Assets

Online and offline feature stores retain:

- Subject/entity keys.
- Rolling window state.
- Historical feature values.
- Backfill tables.
- Labels and training features.
- Dataset versions and lineage.
- Caches, replicas, and exports.

Classify features **by subject linkability**, enforce per-feature-group/entity IAM, TTLs, correction/deletion propagation, and cross-purpose reuse guards.

### 23.4. Training AI on Aggregates Does Not Authorize Indefinite Raw Retention

Models needing averages/counts can sometimes train on precomputed aggregates, shrinking raw exposure. When event-level features are needed, review purpose, minimization, retention, and model artifact risks. **Aggregation does not legitimize every AI training task.**

### 23.5. Model Memorization and Privacy

Even with aggregated inputs, tiny cohorts or rare feature patterns carry identifying signal. Model outputs can disclose membership or attributes depending on training and design. Never claim "trained on aggregates" equals zero leakage; evaluate model privacy separately.

### 23.6. Aggregation and LLM Prompts

When an LLM generates executive KPI summaries, send **approved aggregate projections** rather than raw transaction logs or contacts. Classify outputs and restrict interactive drill-down queries. Never feed small-cell tables to an LLM with instructions to "hide names"—the model is not a reliable privacy release gate once out-of-scope data enters its prompt.

### 23.7. Differential Privacy in ML

DP-SGD and DP aggregates are distinct methods capable of formal guarantees under validated assumptions, yet **budgets, units, implementations, and utility trade-offs** require engineering and verification. Never label a model DP solely because it uses noise or dropout.

## 24. Data Lineage, Correction, Deletion, and Retention

### 24.1. Aggregates Are Derived Data Assets

Typical lifecycle:

```text
raw source created
 -> permitted processing
 -> restricted intermediate state
 -> aggregate produced
 -> output privacy review
 -> recipients/readers
 -> source correction or deletion
 -> aggregate recompute/release update
 -> retention expiry/copy cleanup
```

Each stage has its own asset, owner, and permissions. Never use "we produced an aggregate" to justify storing intermediate raw data forever.

### 24.2. Source Corrections Affect Aggregates

If a shipment initially flagged late has its `promised_at` corrected to on-time, update KPIs for the affected semantic version and window. Streams emit retractions while batches recompute partitions; both demand idempotency and verification.

### 24.3. Deletion Requests Affect Different Aggregates Differently

- Raw per-user features may require scoped deletion or correction.
- Aggregates still linkable to subjects or rare groups may require recomputation or withdrawal.
- Aggregates legitimately retained for separate purposes post-assessment follow distinct lifecycles.
- Trained models require separate assessment; deleting a source row does not make weights "forget."
- Issued backups and exports need separate governance.

You cannot simply execute `DELETE FROM weekly_stats WHERE customer_id=...` when outputs contain no `customer_id`; rely on **lineage, contribution state, or recomputation strategies**.

### 24.4. Risks of Deletion Ledgers and Contribution Maps

To recompute aggregates after subject deletion, pipelines may track `subject -> contributed partitions` mappings. These mappings are **identifying assets** requiring IAM, purpose limits, retention, and pseudonymization—never include them in released KPI datasets.

### 24.5. Retention Triggers

Raw shipment records may finish their operational purpose post-delivery while KPIs persist longer under approved analytics purposes. That **does not permit** retaining raw contacts or full records indefinitely for perpetual recomputation. Design minimal sufficient statistics, bounded backfill windows, and finite histories.

### 24.6. Backups, Restores, and Deleted Data

Restoring an aggregate store or stream state snapshot can resurrect deleted outputs or per-subject features. DR restores must **reconcile corrections, deletions, and release policy versions** prior to reopening dashboards or feature services. Backups downstream matter just as much as source DB backups.

### 24.7. Deprecating Data Products

When a dashboard or KPI retires, decommission schedules, access grants, materialized tables, caches, exports, backup holds, and vendor copies. Never leave aggregate stores running forever just because "they have no names."

## 25. Layered Security and Privacy Controls

### 25.1. Four Questions for Release Policies

Systems should separate:

1. **May we compute it?** Do the actor and pipeline hold purpose and permission over the source?
2. **May we retain intermediate state?** Which subject refs, bucket states, and logs are needed, and for how long?
3. **May we release this output?** Are dimensions, sizes, overlaps, classification, and recipients appropriate?
4. **May users export or repeatedly query?** What about API filters, BI downloads, vendors, and composition risk?

Having `SELECT` on a DB never implies clearance to publish aggregates publicly.

### 25.2. Least Privilege Across Sources and Sinks

- Ingestion services read only **approved fields, rows, and assets**.
- Batch workers write strictly to approved staging and aggregate stores.
- Release services read **approved aggregates** without direct raw PII `SELECT`.
- BI viewers read authorized products and dimensions only.
- AI feature services run under scoped purposes rather than broad BI permissions to profile users.
- Data owners and privacy reviewers approve releases; technical operators cannot unilaterally bypass gates.
- Exports, backups, and DR obey data classifications and recipient scopes.

### 25.3. Frontend `WHERE` Cannot Replace Security Boundaries

`WHERE tenant_ref = :trustedTenant` must bind from an authenticated backend context and be enforced at data access. Trusting client-supplied `tenant_ref` fails against direct API tampering. Warehouse service accounts with global roles require **policies and approved views/templates**.

### 25.4. Forbid Dynamic SQL From User Input

Never concatenate raw user input into table/column names, `GROUP BY`, or `ORDER BY`. Parameterized queries guard **values**, whereas column names and expressions require **allowlist mappings**:

```text
allowedDimensions = {
    "week"       -> vetted SQL expression for business week,
    "region"     -> safe region_group column,
    "channel"    -> approved channel_group column
}
requestedDimensions = ["week", "region"]

if any requested dimension is unknown:
    reject with safe error code
if requested granularity violates release policy:
    reject/suppress before execute/export
```

This is pseudocode. Real code uses constrained query builders, SQL identifier allowlists, and DB permissions—never raw string assembly.

### 25.5. Dashboard Viewers Must Not Read Raw Sources Indirectly

BI APIs running under service accounts must not pass through arbitrary user queries. Scope service roles tightly to approved materialized views, data products, or policy gates, linking end-user and service identities in audit trails.

### 25.6. Aggregation State Containing Keys Needs TTLs

Stream state storing `customer_ref` for bounding contributions or `COUNT DISTINCT` needs dedicated classification and retention. An ID-free dashboard output does not make its state store harmless.

### 25.7. Schema Changes Alter Data Flows

Adding `exact_age`, `postal_code`, `device_id`, or `medical_category` at the source must not trigger `SELECT *` copying into warehouses or auto-exposure in generic query UIs. Require change reviews, policy updates, and regression tests.

## 26. Spring Boot: Role-Authorized Aggregate API

This example is **illustrative pseudocode close to Java/Spring Boot 3** demonstrating boundaries; classes like `TenantResolver`, `MetricRegistry`, `ReleasePolicy`, and `SafeAggregateRepository` are **abstractions requiring real implementation and testing**, not copy-paste production code.

### 26.1. Request Contract Excluding Arbitrary SQL

```java
public enum AggregationPeriod {
    WEEK, MONTH
}

public record ShippingKpiQuery(
        AggregationPeriod period,
        LocalDate from,
        LocalDate to,
        String regionGroup) {
    // regionGroup must be from a vetted dimension registry.
}
```

Omit client-chosen `sqlQuery`, `groupByExpression`, `tenantRef`, or `includeRawRows`. When clients select regions, the server verifies approved groups and valid window bounds.

### 26.2. Controller Resolving Actor From Spring Security

```java
@RestController
@RequestMapping("/api/analytics")
final class ShippingKpiController {
    private final ShippingKpiService service;

    ShippingKpiController(ShippingKpiService service) {
        this.service = service;
    }

    @PostMapping("/shipping/on-time")
    ResponseEntity<KpiReleaseView> report(
            @Valid @RequestBody ShippingKpiQuery query,
            Authentication authentication) {

        // TrustedPrincipalResolver must use authenticated context.
        VerifiedAnalyticsActor actor =
            trustedPrincipalResolver.resolve(authentication);

        KpiReleaseView view = service.getOnTimeKpi(actor, query);
        return ResponseEntity.ok(view);
    }
}
```

`KpiReleaseView` projects status, approved metric rows, schema/policy versions, and freshness—never raw source rows or hidden suppressed counts.

### 26.3. Service Enforcing Every Gate

```java
public KpiReleaseView getOnTimeKpi(
        VerifiedAnalyticsActor actor,
        ShippingKpiQuery query) {

    VerifiedAggregateScope scope = authorization.requireAccess(
        actor,
        "logistics_weekly_on_time_v2",
        "P-DELIVERY-PERFORMANCE"
    );

    ApprovedMetricRequest approved =
        metricRegistry.validateDimensionsPeriodAndScope(query, scope);

    // Repository queries only approved aggregate/source projections,
    // enforcing tenant/purpose restrictions.
    AggregateComputation candidate =
        aggregateRepository.computeOrLoad(approved, scope);

    // Release gate assesses small cells, overlaps, query budget,
    // and output classifications; never rely on count >= k alone.
    ReleaseDecision decision =
        releasePolicy.evaluate(candidate, approved, scope);

    safeAudit.recordReleaseAttempt(
        actor.actorRef(),
        approved.metricRef(),
        approved.queryTemplateRef(),
        decision.code(),
        decision.policyVersion()
    );

    return releasePresenter.toSafeView(candidate, decision);
}
```

Ensure **candidates holding suppressed numbers never serialize into responses** when disallowed. Audit records store references and status codes without raw cohort keys or subject IDs.

### 26.4. Output DTO With Explicit Status

```java
public enum ReleaseStatus {
    AVAILABLE,
    SUPPRESSED,
    NOT_READY,
    DENIED
}

public record KpiCellView(
    String periodRef,
    String approvedRegionGroup,
    ReleaseStatus status,
    Long eligibleCount,
    Long onTimeCount,
    BigDecimal onTimeRate
) {}
```

Under `SUPPRESSED`, numeric fields must hold clear `null` semantics, never `0` or suppressed numbers. Where counts are allowed yet rates must be withheld, apply policy **per measure**, not only per entire cell.

### 26.5. Repository and Row-Level Isolation

```sql
SELECT
    week_start,
    region_group,
    SUM(eligible_shipments) AS eligible_count,
    SUM(on_time_shipments) AS on_time_count
FROM weekly_shipping_aggregate
WHERE tenant_ref = :trusted_tenant_ref
  AND week_start >= :trusted_from
  AND week_start < :trusted_to_exclusive
  AND region_group = ANY(:approved_region_groups)
GROUP BY week_start, region_group
ORDER BY week_start, region_group;
```

Bind types properly for the target DB. Authorization and registries supply `trusted_tenant_ref` and `approved_region_groups`. Never expand `region_group=ANY("*")` across regions an actor cannot read.

### 26.6. When APIs Return Noisy/DP Results

DP releases need a privacy accountant, vetted mechanism, and explicit semantics. Never invoke `ThreadLocalRandom.current().nextGaussian()` and mark outputs `DP_PROTECTED`. Integrate **vetted DP libraries/services** and log budget usage metadata without logging privacy unit IDs.

### 26.7. Error Handling

On invalid dimensions or suppressed groups, return **bounded errors/statuses** rather than raw row counts or SQL exceptions. Never log full SQL queries containing subject filters or leak query plans/schema secrets.

### 26.8. Authorization Testing Goes Beyond SQL Units

Test end-to-end from HTTP actor -> scope resolver -> repository -> release gate -> response/CSV export. A repository unit test containing `WHERE tenant_ref` does not prove dashboards are safe from cache leaks or metadata exposure.

## 27. Auditing, Monitoring, and Cost/Quality Observability

### 27.1. Minimum Audit Event

```json
{
  "event_type": "aggregate_release_attempt",
  "actor_ref": "ACTOR-TEST-001",
  "tenant_scope_ref": "TENANT-TEST-A",
  "metric_ref": "delivery_on_time_rate_v2",
  "query_template_ref": "weekly_region_v2",
  "purpose_ref": "P-DELIVERY-PERFORMANCE",
  "policy_version": 3,
  "output_status": "SUPPRESSED",
  "decision_code": "PRIVACY_RELEASE_RESTRICTED",
  "data_version": 2,
  "request_ref": "REQ-TEST-804"
}
```

Values are simulated. Never write customer lists, phone numbers, hidden cell counts, or full queries with identifiers into audit events. `actor_ref` and `tenant_scope_ref` themselves can link individuals/organizations and need classification, retention, and IAM.

### 27.2. Metrics Worth Tracking

| Metric | Meaning | Caution |
| --- | --- | --- |
| `aggregation_jobs_total` | Job successes/failures | Never use record IDs as labels |
| `aggregation_input_rows_processed` | Processed volume | More rows does not mean better KPI |
| `source_freshness_lag` | Ingest/correction delay | Do not show zero when missing |
| `duplicate_event_rejections` | Dedup coverage | Needs business key semantics |
| `dimension_cardinality_drift` | Grouping keys expanding | Can introduce new small cells |
| `small_cell_suppressions` | Cells withheld by policy | Never expose hidden counts |
| `release_denials_by_reason` | Denied queries | Do not assume all denials are malicious |
| `privacy_budget_usage` | Accounting per DP policy | Keep subject IDs out of labels |
| `output_recomputations` | Correction/backfill runs | Overly granular counts can leak changes |
| `tenant_scope_violations` | Unauthorized attempts | Provide context and anti-enumeration |
| `aggregate_retention_gaps` | Outputs/staging missing policy | Never retain indefinitely |
| `stale_data_products` | KPIs long overdue for refresh | Separate missing/zero/suppressed |
| `unclassified_derived_assets` | New summaries/features unreviewed | Never default to PUBLIC |
| `export_activity` | Downloads/sends by class | Audit recipients and purposes |
| `replay_resurrection_findings` | Deleted data reappearing | Trigger restore reconciliation |

### 27.3. Metric Labels Must Not Contain Identifiers

Avoid:

```text
kpi_query_total{customer_email="synthetic@example.test",phone="0000000000"} 1
```

Use bounded dimensions:

```text
kpi_query_total{metric="delivery_on_time",result="suppressed"} 1
aggregation_job_total{pipeline="shipping_weekly",result="success"} 1
```

Never log raw SQL, client filter strings, or suppressed hidden counts for "debugging" outside telemetry scope.

### 27.4. Separate Data Quality From Privacy Reports

Report dimensions independently:

```text
Business correctness: PASS/FAIL/UNVERIFIED
Freshness and completeness: PASS/FAIL/UNVERIFIED
Authorization: PASS/FAIL/UNVERIFIED
Privacy release: PASS/FAIL/UNVERIFIED
Retention/copies: PASS/FAIL/UNVERIFIED
Version/owner/review: documented
```

Never roll everything into `quality=PASS` simply because totals sum accurately.

### 27.5. Monitoring Can Also Cause Timing Leakage

A minute-by-minute telemetry counter `small_cell_suppressions_total{region=rare_area}` can reveal new transactions even when KPI cells are suppressed. Telemetry **must not break down by granular groups withheld by release policies**.

### 27.6. Cost Optimization Does Not Justify Overcollection

Keeping full raw tables "for easy backfills" may lower compute costs while raising exposure. Weigh storage savings alongside **data exposure, blast radius, and deletion complexity**, not query spend alone.

## 28. Threat Modeling and Risk Register for Aggregation

### 28.1. Scenarios by Trust Boundary

| ID | Risk scenario | Weakness | Control to verify |
| --- | --- | --- | --- |
| **AG-01** | Aggregate table carries `customer_id` | Near-raw grain | Purpose/grain review |
| **AG-02** | Client supplies `groupBy=phone` | Dynamic dimension | Dimension allowlist |
| **AG-03** | Query returns size-1 cohort | Missing privacy release gate | Small-cell/coarsening/review |
| **AG-04** | Suppressed cell solved from total | Complementary inference | Multi-table suppression policy |
| **AG-05** | "All except X" exposes X's contribution | Arbitrary filter space | Query restrictions/composition review |
| **AG-06** | Deltas between updates leak transactions | High-frequency refresh | Cadence/delay/DP assessment |
| **AG-07** | Grouping leaks person-level counts | Tenant/subject isolation bypass | Authorize prior to aggregation |
| **AG-08** | Service role selects global raw DB | Overprivileged job | Approved projection/IAM |
| **AG-09** | Cross-tenant cache collision | Unscoped cache key | Scope-aware caching + tests |
| **AG-10** | Hidden counts remain in API JSON | UI-only suppression | Server-side output filtering |
| **AG-11** | Tooltips/exports bypass suppression | Fragmented release gates | Uniform release gate |
| **AG-12** | Daily distinct counts summed to weekly | Non-additive KPI | Semantic/correctness tests |
| **AG-13** | Join fan-out inflates revenue | Wrong grain | Pre-aggregation/unique keys |
| **AG-14** | Duplicate events inflate counts | At-least-once delivery | Versioned deduplication |
| **AG-15** | Late event lands in wrong week | Processing time instead of event time | Event-time windows/watermarks |
| **AG-16** | Source corrections fail to update output | Stale materialized views | Recomputation/retractions |
| **AG-17** | Suppressed shown as zero | Semantic leak/bad KPI | Distinct status enum |
| **AG-18** | Single outlier dominates MAX | Measure sensitivity | Output restriction/clipping |
| **AG-19** | Cohort meets k yet holds homogeneous sensitive values | Homogeneity risk | Attribute disclosure review |
| **AG-20** | Viewer holds auxiliary dataset | Cross-data linkage | Recipient-aware assessment |
| **AG-21** | `COUNT DISTINCT` state keeps raw emails | Intermediate overcollection | Opaque keys/TTL/IAM |
| **AG-22** | Warehouse `SELECT *` absorbs new field | Schema drift | Field allowlist/change review |
| **AG-23** | Stream changelog keeps subject IDs | Copy inventory gap | State/changelog lifecycle |
| **AG-24** | One user contributes many rows to DP | Wrong sensitivity | User-level bounding |
| **AG-25** | Repeated DP calls draw fresh noise | Budget/composition gap | Privacy accountant/release cache |
| **AG-26** | Arbitrary DP epsilon chosen | Unassessed trade-offs | Contextual privacy review |
| **AG-27** | Secure aggregation treated as anonymous | Output inference | Output privacy analysis |
| **AG-28** | Synthetic tests mix with production | Weak test governance | Environment/source isolation |
| **AG-29** | Per-customer AI feature marked public | Misclassified profile | Feature-level IAM/purpose |
| **AG-30** | LLM summary echoes hidden cells | Gate placed after LLM | Check input/output before model |
| **AG-31** | Restored warehouse resurrects deleted stats | Missing deletion ledger | Restore reconciliation |
| **AG-32** | Downloaded BI CSV forwarded externally | Missing recipient lifecycle | Export governance |
| **AG-33** | Error message prints raw cohort count | Metadata leakage | Safe rejection semantics |
| **AG-34** | Metric labels include granular groups | Telemetry inference | Low-cardinality aggregate metrics |
| **AG-35** | Aggregate KPI lacks owner/retention | Zombie data products | Registry/cleanup |
| **AG-36** | Thresholds checked per report, not globally | Cross-release differencing | Global release inventory |
| **AG-37** | Tenant viewer queries peer benchmarks | Cross-tenant disclosure | Benchmark release policy |
| **AG-38** | Vendor events reused out of purpose | Unauthorized reuse | Purpose/recipient review |
| **AG-39** | Access revoked yet downloaded CSV remains | Persistent copy | Recipient inventory/deletion |
| **AG-40** | Query optimizer/explain logs store PII filters | Secondary log copy | Safe diagnostics/audit |

This table lists **illustrative risk scenarios** for design and testing, not assertions of flaws in a specific live system. Real findings require verified evidence, likelihood/impact ratings, owners, and remediation status.

### 28.2. Sample Risk Register Entry

```yaml
risk_ref: AGG-TEST-RISK-005
status: NEEDS_VERIFICATION
product_ref: logistics_weekly_on_time_v2
purpose_ref: P-DELIVERY-PERFORMANCE
output_classification: INTERNAL_REVIEWED
threat_boundary: aggregate_api_to_external_partner
scenario:
  input: approved_region_week_count
  attacker_action: compare_all_and_except_one_region_queries
  weakness: overlapping_query_release
  potential_harm: infer_small_region_activity
assumptions:
  - queries_can_share_a_common_population
  - hidden_cells_can_be_derived_from_other_totals
  - recipient_may_have_external_context
controls_to_verify:
  preventive:
    - fixed_query_templates
    - dimension_coarsening
    - complementary_suppression_review
  detective:
    - privacy_release_test_matrix
    - query_pattern_audit
  corrective:
    - suspend_unsafe_release_template
    - reclassify_or_remove_export
evidence:
  synthetic_test_ref: AGG-TEST-DIFFERENCING-01
  current_state: PENDING
owners:
  business: logistics_data_owner
  platform: analytics_platform_owner
  security: data_protection_security
review_triggers:
  - add_new_dimension
  - external_partner_onboarding
  - new_dashboard_filter
  - release_cadence_change
  - data_source_schema_change
```

Logging a risk does not mean it is tested; move to `VERIFIED` only with scoped test or release evidence.

### 28.3. Grouping Risks for Prioritization

- **Direct disclosure:** outputs contain direct IDs, tokens, or raw values.
- **Statistical inference:** small cells, group leakage, differencing.
- **Authorization:** cross-tenant/actor/purpose violations.
- **Accuracy:** wrong grain, duplication, late corrections.
- **Lifecycle:** retention, backups, exports, deletion, and replays.
- **AI usage:** feature reuse, profiling, training data exposure.
- **Operations:** error paths, telemetry, access drift.

Each category needs its own owner. Never rely on a blanket fix like "set k=10" to cover everything.

## 29. Case Study: Weekly On-Time Delivery Rate With Inversion Risk

### 29.1. Hypothetical System

A multi-tenant commerce and delivery platform comprises:

- **Checkout/Orders Service:** captures buyer details and orders.
- **Shipping Service:** manages shipments, timestamps, and delivery statuses.
- **Event Broker:** emits `ShipmentDelivered`, `ShipmentCorrected`, `ShipmentCancelled`.
- **Data Ingest Worker:** cleans, filters, and deduplicates.
- **Batch/Streaming Aggregator:** computes KPIs.
- **Aggregate Store:** stores weekly/regional counts.
- **BI Dashboard:** internal analysis plus selected partner reports.
- **ML Feature Store:** retains rolling-window features.
- **Log/APM/Archive/Backup:** technical copies.
- **Deletion/Retention Registry:** governs corrections, deletions, and restores.

Business goal: track **weekly on-time delivery rate** to improve operations. All names, metrics, and codes are **simulated**, representing no real company or customer.

### 29.2. Flawed Initial Design

1. The BI team runs `SELECT * FROM orders JOIN customers JOIN shipments` into the warehouse.
2. Customers have multiple shipments and shipments have multiple attempts, causing double counting.
3. Delivery days use ingestion time instead of event time.
4. Cancellations and missing `promised_at` lack definitions.
5. Dashboards expose filters for `street_name`, `exact_hour`, and `customer_ref`.
6. Small groups are hidden via CSS while JSON responses still carry raw counts.
7. Dashboards publish totals and subgroups enabling subtraction to reveal hidden cells.
8. APIs allow querying "all except selected user/region."
9. Analysts can export all underlying rows.
10. Daily distinct counts are summed carelessly into weekly totals.
11. `AVG(on_time_percentage)` averages unequally sized regional percentages.
12. Raw staging keeps `recipient_phone` and `full_address` indefinitely.
13. Feature stores store per-customer counts and get treated as public aggregates.
14. Logs print raw filter expressions containing identifiers.
15. Deleting a source contact skips reviewing warehouse backups and feature stores.

### 29.3. Step 1: Define the KPI Properly

KPI = `on_time_deliveries / eligible_deliveries` per approved business rules. Clarify:

- Is the unit shipment or order?
- When is a shipment considered delivered?
- Final delivery or first successful attempt?
- Which `promised_at` timestamp governs?
- Are cancellations/returns inside the denominator?
- How are duplicate events deduplicated?
- Do post-delivery promise edits adjust historical KPIs?
- What are week-start day and timezone?
- Do tenant and geographic regions originate from trusted sources?

These are **business definitions** that `GROUP BY` alone cannot solve.

### 29.4. Step 2: Minimize Input Fields

Ingestion pulls strictly:

- Verified tenant scope.
- Opaque shipment key for deduplication inside restricted state.
- Event type/version/timestamp and `promised_at`.
- Approved regional grouping.
- Source correction markers.

Do not copy phones, emails, full addresses, driver notes, or payment fields into the KPI pipeline. Guard intermediate dedup keys under tight retention bounded to correction windows.

### 29.5. Step 3: Design Output With a Privacy Release Gate

```mermaid
flowchart TD
    A[Shipping source events] --> B[Allowlist + tenant authorization]
    B --> C[Event-time dedup and correction state]
    C --> D[Weekly regional counts]
    D --> E[Data quality checks]
    E --> F[Small-group/overlap release review]
    F --> G[(Approved KPI data product)]
    G --> H[Internal BI by role]
    G --> I[Partner projection by approved purpose]
    J[Lineage, policy and retention] -.-> C
    J -.-> G
    K[Correction/deletion events] --> C
    K --> G
```

### 29.6. Step 4: Test Small Tables

Suppose:

| Region group | Eligible | On time | Rate |
| --- | ---: | ---: | ---: |
| A | 10 | 9 | 90% |
| B | 100 | 50 | 50% |
| C | 1 | 1 | 100% |
| Total | 111 | 60 | 54.05% |

With C holding one shipment, policy suppresses C. Yet publishing A, B, and Total lets anyone solve `C=1` and `on_time=1`. Apply **complementary suppression, re-bucket regions, or limit total/subgroup combinations**. These figures are illustrative; no universal `k` exists.

### 29.7. Step 5: Control Released Versions Over Time

If last week's published Total=110 rises this week to 111 due to one late shipment, an observer may learn about that single person in a rare group. Inspect **publish cadence, historical snapshots, public exposure, and batch corrections** together rather than treating each snapshot in isolation.

### 29.8. Step 6: Block Cross-Tenant Access

Source and aggregate queries scope to the authenticated tenant. Partners access only contract- and purpose-approved projections. Any multi-tenant benchmark requires separate review of **tenant-level disclosure** rather than reusing per-tenant reports.

### 29.9. Step 7: Govern AI Features

If ML needs `customer_shipping_frequency_30d`, it is a per-customer feature far more sensitive than weekly regional KPIs. Isolate its data product, policy, retention, IAM, and deletion workflow rather than granting blanket warehouse access for AI experiments.

### 29.10. Step 8: Post-Checks and Evidence

```text
Scope:
  Weekly on-time delivery KPI by approved region group

Business semantics:
  One verified shipment, one final delivery contribution
  Event-time business week, defined cancellations and corrections
  Rate = sum(on_time) / sum(eligible)

Verified in synthetic testing:
  Tenant A cannot access tenant B aggregates
  Duplicate delivery event does not double-count
  Weighted total rate is correct
  Small-cell output is blocked server-side
  Total-minus-subgroups differencing test is handled
  Dashboard API/export respects same policy
  No direct contact in aggregate and telemetry

Pending:
  Legacy warehouse raw copies inventory
  Historical PDF/CSV exports and partner retention
  Long-horizon replay/backfill after deletions
  Feature store per-subject lifecycle

Owners:
  Logistics Business, Analytics Engineering,
  App Security/Data Protection, Platform and Vendor Owner

Limitations:
  No claim that group threshold alone anonymizes data
  No claim of formal differential privacy without vetted mechanism
  Testing scope/versions and unsupported targets are disclosed
```

### 29.11. Expected Outcomes

A sound pipeline does more than "run fast and render pretty charts"—it **measures KPIs accurately, keeps raw contacts out, stays within tenant/purpose boundaries, and prevents small-group leaks across combined queries**. Aggregate utility and privacy protection must be evaluated together.

## 30. Aggregation Test Matrix

Tests must evaluate **at least two dimensions**: business accuracy and data protection. Record **synthetic inputs, source/target scope, schema/policy version, actor, expected outcome, and evidence**. Use synthetic fixtures exclusively, never real customer records.

### 30.1. Correctness of SQL, Grain, Dimensions, and Measures

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **AGT-01** | 3 shipments, 1 duplicate delivered event | Count per shipment, skipping duplicate |
| **AGT-02** | One order with 2 shipments | Order/shipment KPI matches defined grain |
| **AGT-03** | One shipment with multiple attempts | Counted once under final-delivery definition |
| **AGT-04** | `COUNT(*)` and `COUNT(column)` with nulls | Proper semantics; never silently force null=0 |
| **AGT-05** | Daily `COUNT(DISTINCT user)` summed across a week | Test catches double-counted users |
| **AGT-06** | Regions sized 10 and 100 at 90% and 50% | Combined rate equals ratio of sums |
| **AGT-07** | Zero denominator | Rate returns meaningful null/status, never Infinity |
| **AGT-08** | Missing `promised_at` | Excluded/flagged per quality contract |
| **AGT-09** | Shipment cancelled post-delivery | Recomputed per business rule |
| **AGT-10** | Corrected event version | Old KPI not retained indefinitely |
| **AGT-11** | Out-of-order events | Handled by versioning/watermarks |
| **AGT-12** | Late event past window close | Recomputed/retracted or handled per policy |
| **AGT-13** | Cross-midnight across two timezones | Business week aligns to configured timezone |
| **AGT-14** | Daylight saving shift in DST region | Event-time bucketing obeys region policy |
| **AGT-15** | NULL region or unknown category | No leaky grouping; quality flag raised |
| **AGT-16** | Order/items/attempts JOIN fan-out | SUM/counts not inflated |
| **AGT-17** | Mixed currency units | Never sum semantically different currencies |
| **AGT-18** | Negative amount/refund/outlier | Measure rules behave accurately and undergo review |
| **AGT-19** | Merging Median/P95 across groups | Never averages percentiles |
| **AGT-20** | Approx distinct sketch | Verified accuracy/error bounds |

### 30.2. Tenant, Authorization, Purpose, and API Controls

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **AGT-21** | Tenant A passes Tenant B in request param | Denied; tenant bound from authenticated context |
| **AGT-22** | Service account holds global warehouse `SELECT` | Product query still enforces purpose/tenant |
| **AGT-23** | Actor lacks KPI read permission | Neither computed nor released |
| **AGT-24** | Cross-tenant cache key collision | Tenant B result never served to A |
| **AGT-25** | Client sends `groupBy=customer_email` | Rejected outside allowlist |
| **AGT-26** | Client sends raw SQL fragment | Rejected without dynamic parsing |
| **AGT-27** | Filtering by street or exact minute | Blocked beyond approved granularity |
| **AGT-28** | Filtering by another subject | Blocks unauthorized per-subject drilldown |
| **AGT-29** | BI developer lacks raw DB rights | Cannot export underlying rows |
| **AGT-30** | Public report reuses internal analyst query | Enforces stricter recipient release policy |
| **AGT-31** | API returns suppressed count in JSON | Suppressed values stripped server-side |
| **AGT-32** | Tooltip/CSV export bypasses suppression | Enforces identical API policy |
| **AGT-33** | Pagination metadata leaks cohort size | Hidden totals stripped |
| **AGT-34** | Error message exposes raw cohort count | Returns safe decision code |
| **AGT-35** | Partner queries cross-tenant benchmarks | Tenant-level disclosure reviewed |
| **AGT-36** | Client alters `purpose_ref` in body | Server validates purpose independently |
| **AGT-37** | View/SQL function bypasses RLS | Caught by effective authorization tests |
| **AGT-38** | Connection pool keeps stale tenant context | Zero leakage across pooled requests |
| **AGT-39** | Source schema adds sensitive column | Auto-ingest/output blocked |
| **AGT-40** | Old client calls revoked metric version | Enforces version/authorization policy |

### 30.3. Small Cells, Differencing, Composition, and DP

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **AGT-41** | Cohort contains exactly 1 subject | Suppressed/coarsened per policy |
| **AGT-42** | Large group dominated by 1 big outlier | Measure sensitivity reviewed beyond count |
| **AGT-43** | Cell C suppressed yet A+B+Total solves C | Caught by complementary suppression/review |
| **AGT-44** | `ALL` and `ALL EXCEPT X` queries | Differencing path assessed/blocked |
| **AGT-45** | Overlapping adjacent time windows | One person's event unrecoverable via subtraction |
| **AGT-46** | Recipient holds group auxiliary data | Assessed by recipient/context |
| **AGT-47** | Cohort holds homogeneous sensitive values | `k` threshold deemed insufficient |
| **AGT-48** | Reordering query dimensions | Does not bypass cell-size policy |
| **AGT-49** | Suppressed cell rendered as `0` | Test fails; explicit status required |
| **AGT-50** | Suppressed values present in exported PDF | Zero export leakage |
| **AGT-51** | Repeated queries inject fresh independent noise | Enforces privacy accounting/release cache |
| **AGT-52** | One user contributes 100 events | Proper user-level contribution bounding if DP used |
| **AGT-53** | DP clips out-of-range numeric values | Documented clipping and sensitivity |
| **AGT-54** | DP epsilon/delta lack approval | Public release withheld |
| **AGT-55** | DP accountant hits zero budget | Queries denied/deferred per policy |
| **AGT-56** | Multiple products share protected subjects | Cross-product composition reviewed |
| **AGT-57** | Negative noisy count | Post-processing/semantics defined |
| **AGT-58** | Simple rounding/noise labeled formal DP | Rejected by governance tests |
| **AGT-59** | Secure aggregation yields `count=1` | Output disclosure still reviewed |
| **AGT-60** | Attacker creates new account to reset budget | Threat model/governance flags gap |

### 30.4. Pipeline, AI, Lifecycle, and Operations

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **AGT-61** | Unused source field `recipient_phone` | Excluded by ingest field allowlist |
| **AGT-62** | Stream state retains `customer_ref` | Restricted/TTL/classified properly |
| **AGT-63** | CDC before-image carries raw PII | Does not leak into aggregate consumers |
| **AGT-64** | DLQ retains raw events | Lifecycle/IAM/minimization reviewed |
| **AGT-65** | Materialized KPI refresh fails | Emits freshness status rather than fake `0` |
| **AGT-66** | Late/corrected source events | Recomputes affected windows accurately |
| **AGT-67** | Source deletion request | Feature/raw maps processed per scope |
| **AGT-68** | Restoring old aggregate backup | Corrections/deletions/policies reconciled |
| **AGT-69** | Feature store keeps per-customer counts | Not misclassified as public population stats |
| **AGT-70** | AI prompt receives suppressed cohort table | Blocked before model invocation |
| **AGT-71** | LLM summary reveals rare cohort in prose | Output reviewed; model not relied upon as gate |
| **AGT-72** | Aggregation logs store email SQL filters | Enforces metadata-only logs |
| **AGT-73** | Metric labels contain subject IDs | Enforces low-cardinality allowlists |
| **AGT-74** | Failed staging job leaves raw temp table | Cleanup/retention and owner enforced |
| **AGT-75** | Export share access revoked | Previously downloaded copies remain tracked |
| **AGT-76** | Partner offboarding | Halts new releases, reconciles historical copies |
| **AGT-77** | Data product lacks owner/retention | Governance finding raised; blocked from auto-sharing |
| **AGT-78** | New dimension multiplies small cells | Change review and regression triggered |
| **AGT-79** | Synthetic test inserts rare-group markers | End-to-end zero leak via JSON/tooltip/CSV/logs |
| **AGT-80** | Uninspectable target/sink | Reported `UNVERIFIED`, never system-wide `PASS` |

### 30.5. Five Testing Pillars

- **Correctness:** Grain, dedup, nulls, weighted rates, late corrections.
- **Security:** Object/tenant/purpose permissions, SQL input, caches, exports.
- **Privacy:** Small groups, overlaps, auxiliary data, suppression/DP.
- **Lifecycle:** Retention, deletion, raw staging, backups, vendor copies.
- **Observability/operations:** Freshness, data quality, telemetry minimization, recovery.

Tests checking only `SUM`/`COUNT` totals fail to validate aggregation under data protection.

### 30.6. Given/When/Then for Leakage

```text
Given:
  Synthetic population contains regions A, B, C.
  Region C has one shipment and is configured for suppression.
  Two otherwise legitimate aggregate queries overlap.
  Authenticated actor belongs only to Tenant A.
When:
  The actor requests region breakdown, total, excluded-region
  query, chart tooltip and CSV export.
Then:
  No response reveals C directly or by allowed combinations.
  Source records of Tenant B are excluded before aggregation.
  API/CSV/tooltip enforce the same release policy.
  Safe aggregate metadata remains observable.
  Unsupported combinations are denied with a bounded error.
  Tests record policy version and approved recipient scope.
```

### 30.7. Given/When/Then for Correctness

```text
Given:
  Region A has 10 eligible shipments with 9 on time.
  Region B has 100 eligible shipments with 50 on time.
  One delivery event for Region B is duplicated.
When:
  The pipeline deduplicates by the verified shipment key
  and computes a combined weekly on-time rate.
Then:
  eligible_shipments = 110
  on_time_shipments = 59
  overall_rate = 59 / 110
  an unweighted average of region percentages is rejected
  the duplicate event contributes zero additional count
```

### 30.8. Testing Limits

On privacy, verifying "zero `count=1` rows" does not rule out inference. Beyond automated queries, evaluate **historical reports, snapshots, external auxiliary datasets, and varied recipients**. Whenever vendor sinks or full query combinations go uninspected, record `UNVERIFIED` and residual risk.

## 31. Hands-On Exercise: Building a Data-Minimized KPI Aggregate

**Scenario:** A Spring Boot, PostgreSQL, Kafka, batch/stream processing, and BI dashboard system needs weekly on-time delivery rates by region and delivery channel. Source tables hold `shipment_ref`, `customer_ref`, phone, street, `promised_at`, `delivered_at`, status, `event_version`; the stream emits duplicates/retries; the warehouse mirrors raw rows; and a partner wants a cross-merchant benchmark dashboard.

### 31.1. Exercise Tasks

1. Write **purpose statements** for the internal KPI and partner benchmark; explain why they require separate release policies.
2. Identify actor/recipient/tenant scopes and authorized source assets.
3. Build a **necessity matrix** across all fields, noting which drop at ingestion.
4. Choose `shipment` vs. `order` grain; define eligibility and on-time criteria.
5. Design deduplication via business keys/`event_version` without leaking PII to outputs.
6. Write a tenant-scoped SQL query grouping by week/region with clear timezone semantics.
7. Compute rates via numerator/denominator rather than average-of-averages.
8. Handle duplicates, null `promised_at`, cancellations, late deliveries, and corrections.
9. Contrast batch vs. streaming designs; describe watermarks and retractions.
10. Define restricted intermediate state and TTLs.
11. Diagram source -> aggregation -> privacy gate -> API/dashboard -> partner/AI.
12. Write an output **data contract** covering dimensions/measures/quality/version/owner/retention.
13. Pick the **coarsest sufficient granularity** for decisions (week/region vs. day/street).
14. Explain small-cell risks if one merchant has a single delivery in an area.
15. Propose suppression/coarsening and test complementary suppression against totals.
16. Design an API filter allowlist and server-side authorization.
17. Explain why dashboard tooltips/CSVs/exports must obey the exact same release policy.
18. State when DP review, privacy units, and `ε`/`δ` budgets apply—without inventing numbers arbitrarily.
19. Classify outputs for internal KPI, partner benchmark, and per-customer AI features.
20. Outline lineage/recomputation when source events change or deletion requests arrive.
21. Design backup/restore reconciliation for aggregate stores and stream state.
22. Design logs, audits, and metrics excluding customer IDs, suppressed cells, and raw SQL filters.
23. Author at least **20 synthetic tests** drawn from AGT-01..80.
24. List owners, approved scopes, gaps, and unverified controls.
25. Specify changes to **stop raw ingestion at the source**, rather than merely masking at publication time.

### 31.2. Suggested Database Schema

```sql
-- Illustrative: retains only fields needed for KPI computation.
CREATE TABLE minimized_delivery_event (
    tenant_ref       text NOT NULL,
    shipment_ref     text NOT NULL,
    event_ref        text NOT NULL,
    event_version    bigint NOT NULL,
    event_time       timestamptz NOT NULL,
    promised_at      timestamptz,
    region_group     text NOT NULL,
    delivery_status  text NOT NULL
);

-- Materialized aggregate at tenant-region-week grain.
CREATE TABLE weekly_delivery_kpi (
    tenant_ref             text NOT NULL,
    region_group           text NOT NULL,
    week_start             date NOT NULL,
    eligible_shipments     bigint NOT NULL,
    on_time_shipments      bigint NOT NULL,
    data_version           integer NOT NULL,
    source_watermark       timestamptz,
    PRIMARY KEY (tenant_ref, region_group, week_start, data_version)
);
```

`shipment_ref` inside `minimized_delivery_event` remains an **identifier** for deduplication requiring protection and finite retention. KPI outputs contain zero shipment/customer/phone refs. Real tables add constraints, auth, correction rules, and indexes. Merely naming a table `minimized` does not prove minimization occurred.

### 31.3. Suggested Query and Release Flow

```text
1. Verify actor, tenant, metric purpose and allowed dimensions.
2. Read approved source projection or materialized dataset.
3. Deduplicate per verified shipment and policy version.
4. Compute numerator/denominator by approved time bucket.
5. Validate completeness, correction status and freshness.
6. Apply per-recipient privacy policy:
     - prevent raw IDs and arbitrary filters
     - assess small cells/overlapping releases
     - use approved suppression/coarsening or vetted DP if selected
7. Return a structured response with release status.
8. Log metadata-only event; no suppressed value in API/log.
9. Track lineage, data version, retention and source correction.
```

### 31.4. Analytical Questions

**Question A:** A report has a cohort `eligible=1`; you suppress that cell while letting users download the total across all regions and counts for every remaining region. Is it safe?

**Guided Answer:** Not necessarily. If remaining cohorts and the total allow solving for the suppressed cell by subtraction, apply complementary suppression or adjust aggregation levels/release sets.

**Question B:** Is a feature named `count_orders_last_30_days` anonymous simply because it is a number?

**Guided Answer:** No, if linked to a `customer_ref` or device and used in decisions affecting that person. It acts as behavioral/profiling data requiring purpose, IAM, retention, and subject-level lifecycle controls.

**Question C:** If one user contributes 50 orders, does adding Laplace noise calibrated to sensitivity 1 achieve user-level DP?

**Guided Answer:** No. You need user-level adjacency and per-person contribution bounds/sensitivity alongside vetted DP mechanisms and accounting.

**Question D:** Can we compute KPIs and immediately delete raw events?

**Guided Answer:** Sometimes in specific cases lacking other obligations once dedup, quality, and correction plans exist. Account for late events, disputes/retention, ledgers, and backups; no universal immediate-delete rule fits every source.

### 31.5. Sample Review Output

```text
Product:
  weekly_delivery_on_time_v2

Purpose:
  Approved logistics performance monitoring

Grain:
  Tenant + region group + business week

Input minimization:
  Only shipment/event version/time/status/region fields
  No customer contact, free text, payment data or raw bodies

Correctness verification:
  Final delivery dedup
  Weighted numerator/denominator
  Late events and corrections
  Timezone and missing data semantics

Security verification:
  Trusted tenant scope before aggregation
  Dimension allowlist
  Safe export and cache isolation

Privacy verification:
  Small-cell tests
  Complementary suppression and overlapping query review
  Recipient-specific release policy
  DP only if a vetted mechanism/accountant is adopted

Lifecycle:
  Source, intermediate state, aggregate, exports and backups
  have separate owners/retention

Pending:
  Historical raw warehouse copies and vendor exports
  Extended query composition review
  Restore reconciliation under old policy versions

Conclusion:
  Scope-limited test evidence; no universal anonymization claim
```

## 32. Operational Practice: Change Review Checklist

### 32.1. Adding a New Dimension

A product manager requests adding `street_name` to a dashboard. Before building:

- Verify whether business decisions genuinely require street-level precision.
- Evaluate classification and linkability.
- Estimate group counts, particularly 1-to-few-person groups.
- Assess interactions with week, channel, product, and other filters.
- Check whether actors/tenants are cleared to view such detail.
- Check complementary inference against totals and legacy views.
- Evaluate query quotas or DP budget consumption if applicable.
- Prefer coarser areas over streets whenever sufficient.
- Update contracts, versions, tests, and retention.
- Never toggle it straight in production via feature flags without review.

### 32.2. Switching Cadence From Weekly to Real-Time

A dashboard requests minute-by-minute updates:

- Confirm whether decisions truly require real-time updates.
- Test differencing across consecutive refresh ticks.
- Check releases when only a single new event arrives.
- Verify out-of-order/late events and corrections.
- Review public/partner exposure and snapshots.
- Restrict exports and ad-hoc query patterns.
- Update release policies and evidence rather than reusing weekly safety conclusions.

### 32.3. Exposing Aggregates to an AI Assistant

An AI assistant receives a `get_kpi` tool:

- Enforce the real caller's permissions inside the tool API, never elevating via backend service accounts.
- Return approved aggregates only, never raw rows.
- Prevent prompt injections from controlling `GROUP BY` or raw SQL.
- Omit suppressed values **from tool results completely**.
- Keep summaries from hallucinating or overclaiming unverified facts.
- Audit tool invocations using safe metadata with clear purpose and retention.
- Never feed hidden counts into LLM prompts expecting the model to keep them secret.

### 32.4. Sending Reports to Vendors

- Verify recipient identity and purpose.
- Apply field and row projections.
- Check small groups, rare categories, and cross-tenant risks.
- Inspect formats, file downloads, share links, and onward sharing terms.
- Assign retention, deletion, and offboarding duties.
- Record status/evidence and practical limits on recalling downloaded files.
- Never treat the label "aggregate" as automatic clearance to transmit externally.

### 32.5. Restoring an Older Version

When restoring an aggregate store or feature store from backup:

- Identify snapshot version and data classification at creation time.
- Reconcile source correction and deletion ledgers.
- Reapply current tenant, access, and release policies.
- Inspect old raw staging/state and credentials.
- Rebuild caches and BI views under active policies.
- Keep dashboards offline until privacy gates pass verification.
- Clean up temporary restore artifacts and audit findings/gaps.

## 33. Common Mistakes With Aggregation

| Mistake | Problem | Better practice |
| --- | --- | --- |
| "`GROUP BY` means anonymized." | Small cells/linkability remain | Privacy release review |
| "Counts contain no PII." | Per-subject/rare-group counts are sensitive | Grain/recipient assessment |
| "Dropping names/emails suffices." | Dimensions can re-identify | Data minimization and coarsening |
| "Group size 10 is always safe." | No universal `k`; homogeneity/outliers | Contextual risk assessment |
| "Small cell hidden via CSS." | JSON/exports still hold values | Server-side suppression |
| "Just hide small cell C." | Total minus others reveals C | Complementary suppression |
| "Rate limits block all inference." | Multiple reports/accounts/copies | Query composition review |
| "Each report meets thresholds, so together they're safe." | Overlapping releases | Cross-report review |
| "Random noise equals DP." | Missing adjacency/sensitivity/accountant | Vetted DP mechanisms |
| "DP has one default safe epsilon." | Trade-offs depend on context | Privacy-budget review |
| "One user has 50 events, sensitivity=1." | Breaks user-level DP | Contribution bounding |
| "Secure aggregation stops output inference." | Only hides computation inputs | Output privacy controls |
| "A 1% sample is anonymous." | Individual raw records persist | Purpose/identity assessment |
| "Encrypted aggregates can go public." | Decrypted outputs still carry risk | Access/release policies |
| "Dropping raw columns post-ingest suffices." | Raw copies already landed | Minimize at source |
| "`SELECT *` is safe since columns get dropped later." | Schema drift pulls extra fields | Projection allowlists |
| "`COUNT(rows) = COUNT(shipments)`." | Multiple attempts/duplicates | Define grain/dedup |
| "`SUM` after JOIN is always valid." | Join fan-out inflates values | Pre-aggregate at right grain |
| "Averaging regional percentages." | Differing denominators | Ratio of sums |
| "Summing daily distinct into weekly distinct." | One user spans multiple days | Window-correct unique logic |
| "Averaging P95s yields overall P95." | Percentiles are non-additive | Underlying distribution/sketches |
| "Null means zero." | Semantic error | Separate missing vs. zero |
| "Timestamping deliveries by ingestion time." | Late events land in wrong periods | Event-time windows |
| "Streaming counts are auto exactly-once." | Retries/out-of-order events | Dedup/idempotency/retractions |
| "Published KPIs need no versioning." | Corrections and policy drift | Data/schema/release versioning |
| "Count AI features are public." | Per-customer profiling | Feature classification/IAM |
| "Use an LLM to mask PII in raw tables." | Out-of-purpose raw exposure to model | Privacy gate prior to model |
| "Models trained on aggregates never memorize." | Rare features/membership risks | Model privacy evaluation |
| "Deleting source updates aggregates automatically." | Derived outputs/copies remain | Lineage/recomputation |
| "Aggregate backups cannot hold PII." | State/feature refs can | Asset-specific classification |
| "Check charts only, ignore CSVs." | Exports/tooltips/APIs bypass | Uniform release controls |
| "Partners only see benchmarks, hiding peers." | Small tenant counts | Tenant-level risk review |
| "Accept arbitrary SQL for flexibility." | Exfiltration/inference risk | Approved query templates |
| "Show suppressed cells as 0 for neatness." | Misleading and leaks metadata | Explicit status enum |
| "Show stale missing sources as 0." | Confuses outages with zero demand | Freshness/completeness metadata |
| "Raw DB owner alone suffices." | Aggregates are separate assets | Assign data product owner/retention |
| "Tests showed no size-1 groups so zero risk." | Auxiliary data/composition untested | Record coverage/evidence gaps |
| "Aggregates can be kept forever." | Purpose/retention still govern | Aggregate lifecycle |
| "No direct IDs means non-personal data." | Quasi-IDs/behavioral patterns | Context-aware classification |

## 34. Aggregation Implementation Checklist

- [ ] Clear purpose, recipients, and supported decision documented.
- [ ] Source assets, data categories, and input classifications identified.
- [ ] Contacts, addresses, free text, credentials, and payment fields excluded unless strictly necessary.
- [ ] Ingestion uses field allowlists; schema drift and out-of-scope `SELECT *` blocked.
- [ ] Grain, business keys, and dedup/version semantics defined.
- [ ] Grouping dimensions approved; arbitrary grouping on direct identifiers blocked.
- [ ] Measures, numerators/denominators, null semantics, and exclusions defined.
- [ ] Zero accidental `SUM` over JOIN fan-outs.
- [ ] No semantically invalid averaging of rates or percentiles.
- [ ] `DISTINCT` computed at the exact grain and time window.
- [ ] Event time, processing time, timezone, and late-event policies explicit.
- [ ] Streaming enforces idempotency, retractions, and state/checkpoint lifecycles.
- [ ] Batch staging enforces IAM, encryption/TTL, cleanup, and failure handling.
- [ ] Output materializations enforce atomic publishing, versioning, and quality checks.
- [ ] Data completeness/freshness distinguished from zero/suppressed/not applicable.
- [ ] Tenant/object/purpose authorization applied **before aggregation**, not solely in UI.
- [ ] API query dimensions/filter values allowlisted; arbitrary SQL forbidden.
- [ ] Cache keys, result scopes, exports, and dashboards segmented by tenant/recipient/policy version.
- [ ] Output classification reviewed; never defaulted to PUBLIC merely for containing counts.
- [ ] Small cells, singling out, linkability, and auxiliary datasets assessed.
- [ ] Differencing across totals/subgroups, filters, and consecutive releases assessed.
- [ ] Suppression includes complementary review; suppressed cells never rendered as zero.
- [ ] Naive rounding/noise never labeled formal differential privacy.
- [ ] If using DP: privacy unit, adjacency, contribution bounds, clipping, ε/δ, accountant, release policy, and utility checks complete.
- [ ] If using secure aggregation: both input confidentiality and output inference reviewed.
- [ ] Dashboard tooltips, drilldowns, CSV/PDF/APIs, and exports pass the same release gate.
- [ ] Hidden cell counts omitted completely from client payloads rather than hidden with CSS.
- [ ] Metrics and logs exclude raw subject filters, customer refs, and sensitive group keys.
- [ ] Release audits log actor, purpose, query template, status, policy version, and minimal metadata only.
- [ ] BI/ML feature stores separate population aggregates from per-subject behavioral features.
- [ ] AI tools/LLMs receive strictly authorized projections; prompts never bypass release gates.
- [ ] Retention, corrections, deletions, and source lineage established upfront.
- [ ] Contribution maps/subject keys in restricted state carry dedicated retention and IAM.
- [ ] Aggregate backups/restores reconcile deletions and access policies before serving.
- [ ] Vendor/partner reports govern recipient, purpose, and export copy lifecycles.
- [ ] Tests cover duplicates, wrong grain, nulls, rates, late data, and backfills.
- [ ] Tests cover cross-tenant leaks, dynamic SQL, cache collisions, and export bypasses.
- [ ] Tests cover small cohorts, overlapping reports, complementary suppression, and time differences.
- [ ] Tests cover DP contribution bounds and budgets where applicable.
- [ ] Tests verify AI features/LLM outputs never reveal suppressed values.
- [ ] Owners, schema/data/policy versions, approved sources/sinks, and residual risks documented.
- [ ] New dimensions, recipients, cadences, or purposes trigger change review.
- [ ] Never declare aggregation anonymous or universally compliant without evidence.

## 35. Summary: Purposeful Summarization, Controlled Release

Apply six design questions to **Aggregation**:

1. **Why:** Which decision does this metric serve, and is source processing authorized for that purpose?
2. **What:** What are the **minimal** grain, dimensions, measures, timeframe, and source records?
3. **Correctness:** Have deduplication, nulls, joins, weighted rates, distinct counts, late events, and corrections been verified?
4. **Who and where:** Which tenants, roles, recipients, BI/AI services, and copies may access it?
5. **Privacy:** Can individuals be inferred via small cells, totals, repeated updates, filters, auxiliary data, or per-subject features?
6. **Lifecycle and proof:** Are release policies, owners, audits, retention, deletion/recomputation, tests, and scoped evidence documented with clear limitations?

**Key takeaway:** **Aggregation is a practical way to shrink data needed and shared in analytics/AI, yet does not automatically render data anonymous.** Trustworthy designs begin with **purpose, field minimization, right grain, and accurate semantics**, handle **SQL/batch/stream/feature state** under separate permissions and lifecycles, and **govern publication** via recipient-scoped access, dimension allowlists, coarsening, suppression/differencing reviews, and—where appropriate—verified differential privacy with accounting. Look past the final aggregate table: evaluate **raw sources, intermediate states, query APIs, AI features, exports, logs, and backups**. Claim completion solely within **tested, evidenced boundaries**, never treating `GROUP BY` or a single group threshold as proof all inference risks are gone.
