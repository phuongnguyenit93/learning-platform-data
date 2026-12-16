# Distinguishing Missing Values, Missing Records, and Missing Data Scope

## Learning Objectives

In the **Completeness** chapter of the **DATA_QUALITY** module, data can be missing in three different ways: an existing record is missing an important field; an expected business entity does not have a record; or an entire slice of the scope that must be observed (sales channel, region, time range, data source) has not been collected or processed. These three phenomena have different root causes, measurement methods, and consequences.

For example, a report stating "98% of orders have a customer ID" only speaks about orders **already in the report**. The report may still omit hundreds of orders from a branch, or even miss an entire sales channel. Therefore, evaluating completeness does not stop at checking `NULL` or column formatting.

After this lesson, learners can:

1. Distinguish **value/attribute completeness**, **record completeness/record coverage**, and **scope/coverage completeness**.
2. Identify expected entities, business keys, counting units, data cutoff times, and independent reconciliation sources.
3. Build measurements with **numerator, denominator, applicability condition, exceptions, and unverifiable cases**.
4. Practice profiling and reconciliation with **PostgreSQL**, while illustrating checks with **Java 17**.
5. Isolate errors caused by data entry, parsing, filtering, JOINs, lost events, source changes, latency, or missing scope configuration.
6. Feed results into pipeline monitoring rules, failed-record classification, and appropriate business decisions.

> **Principle:** A single "non-NULL" rate is not enough to prove data is complete. Ask: **have we received all expected entities, have we covered the entire scope to be evaluated, and do the received records have all required fields?**

## 1. Three Types of Missing Data

| Missingness Type | What Is Missing | Example | Required Evidence |
|---|---|---|---|
| **Missing value** | One or more attributes on an **already existing record** | Order O102 has status PAID but is missing the transaction ID | Received record and business-required field rules |
| **Missing record** | An **expected entity or event** does not appear in the target dataset | Order A02 exists in the source but not in the reporting table | Source key list/manifest to anti-join against the target |
| **Missing scope** | A **partition of the expected data space** is skipped | The STORE channel was not loaded in the reporting period even though it is in scope | Catalog of channels, regions, sources, dates, or partitions that must be loaded |

In practice, all three types can occur simultaneously. Measurements should be placed side by side, because each rate answers a different question.

### 1.1. Missing Value: Record Is Present, Required Field Is Absent

Suppose an order row exists:

| order_id | payment_state | payment_reference |
|---|---|---|
| O101 | PAID | TX101 |
| O102 | PAID | NULL |
| O103 | PENDING | NULL |

With the rule **"PAID orders must have `payment_reference`"**, only O102 violates it. O103 is **not applicable** (`NOT_APPLICABLE`), because it has not been paid yet; it must not be treated as an error simply because the reference code is empty.

Manifestations to recognize:

- **True NULL:** the column has no value.
- **Empty string:** the value is a string of length 0.
- **Whitespace or blank characters:** for example, a single space; trimming rules must align with the contract.
- **Source-defined sentinels:** `"N/A"`, `"UNKNOWN"`, `"-"`, `"0000"`. Do not automatically treat every token as missing if the business has not confirmed it.
- **Default values masking missingness:** date `1970-01-01`, number `0`, or `false` could be a valid value or an erroneous substitute; verify against how the data is generated.

A **non-empty** value can still be **invalid** (transaction ID fails a pattern) or **inaccurate** (ID does not exist at the payment gateway). Completeness only answers "is the required information present?", and does not prove that the information is true.

### 1.2. Missing Record: Expected Entity Disappears

The source system may have recorded seven orders, while the data warehouse only has four. If all four rows in the warehouse have all required fields, **field completeness in the warehouse can still be 100%**, yet **record coverage is only 4/7**.

Common causes: lost events, failing connectors, jobs processing only a subset, mistaken filters, JOINs dropping rows, unrecorded parse failures, deduplication on the wrong key, or records arriving late after the cutoff time.

To measure missing records, a **reliable expected entity set** is required. With only the target table, there is no way to know which entities are completely absent. Yesterday's row count can suggest an anomaly, but it does not prove a specific order was lost.

### 1.3. Missing Scope: Entire Groups Outside Observation

"Scope" is the slice of data that a business decision must cover. Examples:

- A revenue report needs **WEB, APP, and STORE**, but the pipeline only reads WEB/APP.
- A data warehouse needs every day in an accounting period, but loses **the entire end-of-month date partition**.
- A market report needs **North, Central, and South regions**, but one branch system has not been integrated yet.
- A dashboard operates for all partners, but only contains data for partners with registered connectors.

Missing scope differs from missing records in the **unit of tracking**: beyond reconciling row-level keys, you need a catalog of **required sources, channels, regions, periods, or groups**. If a channel sends zero records, do not immediately conclude no orders occurred: either the channel genuinely had no transactions, or the connection broke. You must check **manifests, batch status, heartbeats, or expected counts from the source**.

### 1.4. How Do the Three Types Relate?

~~~mermaid
flowchart TD
    A["Expected business scope<br/>Channel, region, period, source"] --> B["Sources expected to have data<br/>Registry/manifest/counts"]
    B --> C["Expected entities/records<br/>Business keys"]
    C --> D["Actually received records<br/>Raw, staging, target"]
    D --> E["Conditionally required fields<br/>NULL/blank/sentinel"]
    A -. "Missing scope" .-> F["Channel/partition not covered"]
    C -. "Missing records" .-> G["Key in source, missing in target"]
    E -. "Missing values" .-> H["Record present, attribute missing"]
~~~

A good completeness measurement should have at least **three slices** whenever they affect how data is used: field completeness on the existing set, expected entity coverage, and required group/partition coverage.

## 2. Lock Evaluation Conditions Before Computing Rates

Before writing SQL, define:

| Item | Question | Example |
|---|---|---|
| **Consumer and decision** | Who uses the data and for what? | Accounting closing daily revenue across all sales channels |
| **Expected source** | Where is the authoritative count of expected entities? | Operational order ledger; data load manifest |
| **Target data product** | Which table/API is being checked? | Snapshot table `order_snapshot` |
| **Grain** | What is one counting unit? | 1 row per `order_id` per day |
| **Reconciliation key** | Which key matches source and target? | Globally unique `order_id`; otherwise, a composite key |
| **Scope** | Which channels, regions, statuses, and versions are required? | WEB, APP, STORE for the business date |
| **Cutoff time** | Have the window and late-arrival grace period closed? | Cutoff after approved watermark/grace period |
| **Field eligibility** | Which records must carry this value? | Only PAID orders must have a transaction ID |
| **Missing evidence** | What to do when source/manifest is unavailable? | `UNKNOWN`; suspend coverage conclusions |
| **Owner and remediation** | Who verifies and who fixes? | Ingestion team, source owner, and report owner |

**Do not use target data as the sole evidence for the total expected entities.** If data is lost before reaching the target, a query on the target cannot find keys that vanished. You need independent evidence: a source key list, reliable event log, count manifest, expected registry, partition schedule, or reconciliation system.

A **JOIN** can also hide errors: a one-to-many JOIN inflates row counts; an INNER JOIN drops records missing a relation. Standardize the counting unit and run key checks before summing counts.

## 3. Formulas and Denominators of the Three Metrics

### 3.1. Field Completeness — Conditional Value Presence Rate

For the rule **PAID orders must have `payment_reference`**, let:

- **S:** set of in-scope orders received in the target table.
- **E:** orders in S with `payment_state = PAID`.
- **D_value = |E|:** number of orders required to have a reference.
- **P_value:** number of orders in E whose reference satisfies the **value-present** rule.

~~~text
Field completeness (%) = 100 × P_value / D_value
~~~

PENDING/FAILED orders are **NOT_APPLICABLE**. Orders with `payment_state` NULL or an unconfirmed token belong to **UNKNOWN_ELIGIBILITY** and must be counted separately, not automatically treated as PENDING.

If a PAID record lacks a reference, that is a **FAIL** for field completeness. If an accuracy reconciliation lacks reference documents, that may be **UNKNOWN** for accuracy; statuses must be defined per metric.

### 3.2. Record Coverage — Arrival Rate of Expected Entities

Given source key set **K_expected** and target key set **K_received** for the same time window/scope:

~~~text
D_record = |K_expected|

P_record = |K_expected ∩ K_received|

Record coverage (%) = 100 × P_record / D_record

Missing records = |K_expected \ K_received|
Unexpected records = |K_received \ K_expected|
~~~

When the source has accurate and complete keys, **P_record + missing_records = D_record**. If the goal is to measure *events*, the key can be **event_id**; for a snapshot, **order_id**; do not count the same order across an event history table as multiple business orders.

**Do not compare only `COUNT(*)`.** If the source has seven keys and the target also has seven rows, yet one key is missing and an out-of-list key appears: the total row counts match while coverage is still below 100%. Key-based anti-joins pinpoint the exact missing entities.

### 3.3. Scope Coverage — Served Rate of Expected Groups/Partitions

Given an independently declared set of required groups **G_expected** and the set of groups confirmed to have data/completed loading **G_ready**:

~~~text
D_scope = |G_expected|

P_scope = |G_expected ∩ G_ready|

Scope coverage (%) = 100 × P_scope / D_scope
~~~

Define **ready** according to business semantics:

- If each group *is expected to have records* in the period, ready can be defined as **having at least one received record**, alongside checking that group's record coverage.
- If a group can **validly have zero transactions**, ready should rely on the **source manifest or completion confirmation**, rather than requiring at least one row.
- If coverage is required by **date × channel × region**, the denominator is the set of required combinations, not just the number of channels or regions alone.

**Empty `G_expected`** must be handled explicitly: it may mean "no groups were configured" rather than 100% coverage. When the denominator is 0, return **N/A/UNKNOWN** per policy, never default to 100%.

### 3.4. Do Not Mix the Denominators of the Three Metrics

| Metric | Correct Denominator | What Cannot Be Concluded From This Metric |
|---|---|---|
| Field completeness | Received records **obligated** to contain the field | Whether vanished records have complete fields |
| Record coverage | Expected key/record set from a **reliable source** | Whether expected groups never supplied by the source are covered |
| Scope coverage | Required group/partition set from **registry/contract** | Whether each group received every record and every field |

Do not sum or average the three rates and call it "90% overall completeness" without an aggregation model, weights, and interpretation approved by the decision owner.

## 4. Practical Scenario: Three-Channel Sales Data

Assume on 2026-11-05, the operational source has **7 orders** across three channels: WEB, APP, and STORE. The analytics warehouse has received only **4 orders**:

| Order | Channel | State | Reference at Source | Arrived at Target? | Notes |
|---|---|---|---|---|---|
| W01 | WEB | PAID | TX-W01 | Yes | Complete fields |
| W02 | WEB | PAID | NULL | Yes | **Missing value** |
| W03 | WEB | PENDING | NULL | Yes | Reference not applicable |
| A01 | APP | PAID | TX-A01 | Yes | Complete fields |
| A02 | APP | PAID | Spaces-only string | **No** | **Missing record** in an active channel |
| S01 | STORE | PAID | TX-S01 | **No** | No STORE records at all |
| S02 | STORE | PENDING | NULL | **No** | No STORE records at all |

**Manual calculation:**

1. **Field completeness at target** for `payment_reference` of PAID orders: W01 and A01 pass, W02 fails. Numerator **2**, denominator **3**, rate **66.67%**.
2. **Record coverage from source to target**: 4/7 orders, rate **57.14%**. Missing keys: **A02, S01, S02**.
3. **Scope coverage by channel** (assuming all three channels must have orders in the period): WEB and APP have data, STORE is completely absent ⇒ **2/3 = 66.67%**.
4. If computing field completeness on **all 7 source orders** under the PAID condition, there are 5 PAID orders and 3 orders with a valid reference ⇒ **3/5 = 60%**.

The **66.67% result at target** cannot be used to claim overall source quality is 66.67%: it only describes the **3 PAID orders that arrived**. Missing records and a missing channel can introduce **selection bias**, making field rates look better or worse than reality.

### 4.1. Role of the Expected Source

In this example, the source dataset includes STORE, so a key-based anti-join can detect that STORE is missing at the target. However, if the STORE connector stopped **before even writing data into the source table used for reconciliation**, source-to-target comparison would yield a false perfection. To know a channel must be collected, you need a **required channel catalog**, delivery schedule/manifest, and source status.

In other words:

- **Missing records** answers "which keys exist at source but have not arrived at target?"
- **Missing scope** answers "which required sources/partitions have not been collected, completed, or evidenced as ready?"
- If both source and target miss a partition, the **expected registry** can still detect that absence.

## 5. SQL Practice: Distinguishing the Three Types of Missingness

Examples use **PostgreSQL**, temporary tables, and synthetic data. No production tables need to be created. The queries below primarily measure **2026-11-05** and assume **order_id** is globally unique. When a key is only unique within a channel, use the composite key **(channel, order_id)** in both source and target.

### 5.1. Initialize Data and Channel Catalog

~~~sql
CREATE TEMP TABLE required_channels (
    channel text PRIMARY KEY
);

INSERT INTO required_channels (channel)
VALUES ('WEB'), ('APP'), ('STORE');

CREATE TEMP TABLE source_orders (
    order_id          text PRIMARY KEY,
    business_date     date NOT NULL,
    channel           text NOT NULL,
    payment_state     text,
    payment_reference text
);

CREATE TEMP TABLE target_orders (
    order_id          text PRIMARY KEY,
    business_date     date NOT NULL,
    channel           text NOT NULL,
    payment_state     text,
    payment_reference text
);

INSERT INTO source_orders VALUES
('W01', DATE '2026-11-05', 'WEB',   'PAID',    'TX-W01'),
('W02', DATE '2026-11-05', 'WEB',   'PAID',    NULL),
('W03', DATE '2026-11-05', 'WEB',   'PENDING', NULL),
('A01', DATE '2026-11-05', 'APP',   'PAID',    'TX-A01'),
('A02', DATE '2026-11-05', 'APP',   'PAID',    ' '),
('S01', DATE '2026-11-05', 'STORE', 'PAID',    'TX-S01'),
('S02', DATE '2026-11-05', 'STORE', 'PENDING', NULL);

INSERT INTO target_orders VALUES
('W01', DATE '2026-11-05', 'WEB', 'PAID',    'TX-W01'),
('W02', DATE '2026-11-05', 'WEB', 'PAID',    NULL),
('W03', DATE '2026-11-05', 'WEB', 'PENDING', NULL),
('A01', DATE '2026-11-05', 'APP', 'PAID',    'TX-A01');
~~~

Production tables should store **`batch_id`, ingestion timestamp, schema version, source, and audit reference**. Data in this example already shares the same date, same grain, and no duplicate keys so we can focus on the three missingness types.

### 5.2. Check Missing Values on Arrived Records

~~~sql
WITH scoped AS (
    SELECT *
    FROM target_orders
    WHERE business_date = DATE '2026-11-05'
),
measured AS (
    SELECT
        count(*) FILTER (
            WHERE payment_state = 'PAID'
        ) AS eligible_paid,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS with_reference,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND (payment_reference IS NULL
                   OR btrim(payment_reference) = '')
        ) AS missing_reference,
        count(*) FILTER (
            WHERE payment_state IS NULL
               OR payment_state NOT IN ('PAID', 'PENDING', 'FAILED')
        ) AS unknown_eligibility
    FROM scoped
)
SELECT *,
       round(
           100.0 * with_reference / nullif(eligible_paid, 0), 2
       ) AS reference_completeness_pct
FROM measured;
~~~

Result: **eligible_paid = 3**, **with_reference = 2**, **missing_reference = 1**, **unknown_eligibility = 0**, **reference_completeness_pct = 66.67%**.

This rate **excludes PAID orders that have not reached target**. You must state the measurement scope as *PAID orders currently present in target*, not label it "all PAID orders". If `payment_state` is NULL, the count of records with undetermined eligibility must be published separately, not silently excluded from alerts.

To find failing rows:

~~~sql
SELECT order_id, channel, payment_state, payment_reference
FROM target_orders
WHERE business_date = DATE '2026-11-05'
  AND payment_state = 'PAID'
  AND (
      payment_reference IS NULL
      OR btrim(payment_reference) = ''
  )
ORDER BY channel, order_id;
~~~

The query returns **W02**. Default **`btrim`** strips ASCII spaces at both ends; if the contract requires handling tabs, Unicode whitespace, or sentinels, add explicit detection. Do not automatically treat `"0"` or `false` as missing.

### 5.3. Check Missing Records Using Anti-Join

~~~sql
SELECT
    s.order_id,
    s.channel,
    s.business_date
FROM source_orders AS s
LEFT JOIN target_orders AS t
       ON t.order_id = s.order_id
      AND t.business_date = s.business_date
WHERE s.business_date = DATE '2026-11-05'
  AND t.order_id IS NULL
ORDER BY s.channel, s.order_id;
~~~

Result: **A02**, **S01**, and **S02**. Including the date condition in **`ON`** avoids matching snapshots from different dates.

Compute record coverage by **source key**:

~~~sql
WITH expected AS (
    SELECT order_id, business_date
    FROM source_orders
    WHERE business_date = DATE '2026-11-05'
),
counts AS (
    SELECT
        count(*) AS expected_count,
        count(t.order_id) AS matched_count
    FROM expected AS e
    LEFT JOIN target_orders AS t
           ON t.order_id = e.order_id
          AND t.business_date = e.business_date
)
SELECT
    expected_count,
    matched_count,
    expected_count - matched_count AS missing_count,
    round(
        100.0 * matched_count / nullif(expected_count, 0), 2
    ) AS record_coverage_pct
FROM counts;
~~~

Result: **7 expected, 4 arrived, 3 missing, record_coverage_pct = 57.14%**.

The query assumes **non-repeating keys** in each table; if unique constraints are absent, check for duplicates and choose the right grain before concluding. Beyond source → target, also inspect **target-only records** to catch unexpected keys:

~~~sql
SELECT t.order_id, t.channel
FROM target_orders AS t
LEFT JOIN source_orders AS s
       ON s.order_id = t.order_id
      AND s.business_date = t.business_date
WHERE t.business_date = DATE '2026-11-05'
  AND s.order_id IS NULL;
~~~

For this sample, there are no out-of-source records.

### 5.4. Check Missing Scope Against Channel Catalog

Start from **`required_channels`**, not merely a `GROUP BY` over channels appearing in target. If you only `GROUP BY` target, the missing STORE channel will not appear in the output.

~~~sql
WITH source_counts AS (
    SELECT channel, count(*) AS source_rows
    FROM source_orders
    WHERE business_date = DATE '2026-11-05'
    GROUP BY channel
),
target_counts AS (
    SELECT channel, count(*) AS target_rows
    FROM target_orders
    WHERE business_date = DATE '2026-11-05'
    GROUP BY channel
)
SELECT
    c.channel,
    coalesce(s.source_rows, 0) AS source_rows,
    coalesce(t.target_rows, 0) AS target_rows,
    CASE
        WHEN coalesce(s.source_rows, 0) = 0
            THEN 'NO_SOURCE_ROWS_CHECK_MANIFEST'
        WHEN coalesce(t.target_rows, 0) = 0
            THEN 'MISSING_CHANNEL_AT_TARGET'
        WHEN t.target_rows < s.source_rows
            THEN 'PARTIAL_RECORD_COVERAGE'
        ELSE 'ROWS_PRESENT_RECONCILE_KEYS'
    END AS finding
FROM required_channels AS c
LEFT JOIN source_counts AS s USING (channel)
LEFT JOIN target_counts AS t USING (channel)
ORDER BY c.channel;
~~~

Result:

| Channel | Source rows | Target rows | Finding |
|---|---:|---:|---|
| APP | 2 | 1 | PARTIAL_RECORD_COVERAGE |
| STORE | 2 | 0 | MISSING_CHANNEL_AT_TARGET |
| WEB | 3 | 3 | ROWS_PRESENT_RECONCILE_KEYS |

**Note:** Equal row counts between source and target **do not prove** key equality; you must anti-join. Status **`NO_SOURCE_ROWS_CHECK_MANIFEST`** indicates insufficient evidence, not an automatic conclusion that the source failed or had zero orders.

Channel coverage rate under the **illustrative definition** "expected channel has source transactions and received at least one row at target":

~~~sql
WITH target_channels AS (
    SELECT DISTINCT channel
    FROM target_orders
    WHERE business_date = DATE '2026-11-05'
),
counts AS (
    SELECT
        count(*) AS expected_channels,
        count(t.channel) AS channels_present_in_target
    FROM required_channels AS e
    LEFT JOIN target_channels AS t USING (channel)
)
SELECT
    expected_channels,
    channels_present_in_target,
    round(
        100.0 * channels_present_in_target
        / nullif(expected_channels, 0), 2
    ) AS observed_channel_coverage_pct
FROM counts;
~~~

Result: **3 required channels, 2 channels with data, 66.67%**.

If a channel is allowed to have zero transactions, **"at least one row" is not an appropriate coverage condition**. Instead, maintain a manifest table with **`(business_date, channel, expected_partition, delivery_status, expected_count, watermark)`**; a channel/partition is ready when **the manifest confirms completion**, even when order count is 0. Missing manifest/heartbeat is an **unverifiable** case requiring appropriate alerting.

### 5.5. Check the Source Layer as Well to Avoid Denominator Bias

If source data is sufficiently trustworthy, you can measure the same rule across the **entire source set**:

~~~sql
WITH metric AS (
    SELECT
        count(*) FILTER (
            WHERE payment_state = 'PAID'
        ) AS eligible_paid,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS pass_rows
    FROM source_orders
    WHERE business_date = DATE '2026-11-05'
)
SELECT eligible_paid, pass_rows,
       round(
           100.0 * pass_rows / nullif(eligible_paid, 0), 2
       ) AS source_field_completeness_pct
FROM metric;
~~~

Result: **3/5 = 60%** compared to **2/3 = 66.67%** at target. The difference reflects different observed sets; from this metric alone **you cannot conclude** whether the pipeline fixed or broke references without reconciling per-key values and transformation logic.

### 5.6. Considerations for Large-Scale Data

For millions of records, key-based anti-joins can be resource-intensive. You can partition by date, channel, hash/bucket, incremental snapshots, or normalized reconciliation tables. However:

- **Total counts** and overall checksums are only a screening step; they do not replace key checks when you need to identify missing records.
- **Bloom filters** or probabilistic reconciliation can reduce cost, but their error margins must be understood, especially for high-risk decisions.
- When the source changes continuously, take a **consistent snapshot** before comparing; if source and target are captured at different timestamps, results may falsely report missing records.
- When events arrive late, enforce a **watermark/grace period**, record which periods are still provisional, and track when backfill finishes.

## 6. Practice: Checking Completeness in Java 17

Java is useful when a pipeline needs to detect missing fields at ingestion time and reconcile key sets per batch. The following example runs all three measurements on decoded data, assuming **source** and **target** are selected for the same date/scope and grain. It throws an error on **duplicate `order_id` within the same set** to avoid records silently vanishing via Map overwrites.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

public final class CompletenessProfiler {
    public record Order(
            String orderId,
            String channel,
            String paymentState,
            String paymentReference) {}

    public record Results(
            long expectedRecords,
            long receivedExpectedRecords,
            long eligiblePaidInTarget,
            long withReference,
            long missingPaidReference,
            long unknownEligibility,
            long expectedChannels,
            long observedChannels) {

        public long missingRecords() {
            return expectedRecords - receivedExpectedRecords;
        }

        public Optional<BigDecimal> recordCoveragePercent() {
            return percent(receivedExpectedRecords, expectedRecords);
        }

        public Optional<BigDecimal> fieldCompletenessPercent() {
            return percent(withReference, eligiblePaidInTarget);
        }

        public Optional<BigDecimal> channelCoveragePercent() {
            return percent(observedChannels, expectedChannels);
        }

        private static Optional<BigDecimal> percent(
                long numerator, long denominator) {
            if (denominator == 0) {
                return Optional.empty();
            }
            return Optional.of(
                BigDecimal.valueOf(numerator)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(denominator),
                            2, RoundingMode.HALF_UP)
            );
        }
    }

    private static Map<String, Order> byId(
            Collection<Order> orders) {
        Map<String, Order> result = new HashMap<>();
        for (Order row : orders) {
            if (row.orderId() == null) {
                throw new IllegalArgumentException("Missing order ID");
            }
            if (result.putIfAbsent(row.orderId(), row) != null) {
                throw new IllegalArgumentException(
                    "Duplicate order ID: " + row.orderId());
            }
        }
        return result;
    }

    public static Results profile(
            Collection<Order> source,
            Collection<Order> target,
            Set<String> requiredChannels) {

        Map<String, Order> sourceById = byId(source);
        Map<String, Order> targetById = byId(target);
        long matched = sourceById.keySet().stream()
                .filter(targetById::containsKey)
                .count();

        long eligiblePaid = 0;
        long withReference = 0;
        long unknownEligibility = 0;
        Set<String> observedChannels = new HashSet<>();

        for (Order row : targetById.values()) {
            if (requiredChannels.contains(row.channel())) {
                observedChannels.add(row.channel());
            }
            if ("PAID".equals(row.paymentState())) {
                eligiblePaid++;
                // Equivalent to default btrim() here: trim ASCII spaces.
                String ref = row.paymentReference();
                if (ref != null
                        && !ref.replaceAll("^ +| +$", "").isEmpty()) {
                    withReference++;
                }
            } else if (!"PENDING".equals(row.paymentState())
                    && !"FAILED".equals(row.paymentState())) {
                unknownEligibility++;
            }
        }

        return new Results(
            sourceById.size(),
            matched,
            eligiblePaid,
            withReference,
            eligiblePaid - withReference,
            unknownEligibility,
            requiredChannels.size(),
            observedChannels.size()
        );
    }
}
~~~

With Java lists matching the SQL tables and **`requiredChannels = {WEB, APP, STORE}`**, expected output:

~~~text
expectedRecords           = 7
receivedExpectedRecords   = 4
missingRecords            = 3
eligiblePaidInTarget      = 3
withReference             = 2
missingPaidReference      = 1
unknownEligibility        = 0
expectedChannels          = 3
observedChannels          = 2

recordCoveragePercent     = 57.14%
fieldCompletenessPercent  = 66.67%
channelCoveragePercent    = 66.67%
~~~

**Limitations of this snippet:** It measures channel presence based on target records and **does not** verify manifests for zero-transaction channels. It also assumes source/target have no duplicate keys, share the same scope, same date, and same recording semantics. Before production use, control for **out-of-scope orders**, **target-only keys**, **rows dropped by parsers**, **snapshot source**, **timestamps**, **manifests**, and `UNKNOWN` cases. For very large datasets, use partitioned/distributed reconciliation instead of loading all records into Java memory.

## 7. Root Causes and Control Layers

| Pipeline Layer | Missing Value May Originate From | Missing Record/Scope May Originate From |
|---|---|---|
| **Data entry system** | User omits required field, system lacks validation | Branch created no transactions, event not emitted |
| **Connector/file/API** | Wrong column mapping, API returns partial fields | Pagination page skipped, file not arrived, partner connector disabled |
| **Parse/staging** | Parser turns token into NULL, truncates string | Failed parse rows dropped, incompatible schema, partition unprocessed |
| **Transform/SQL** | LEFT JOIN produces NULL columns, COALESCE masks missingness | INNER JOIN drops records, wrong filter, deduplication on wrong key |
| **Orchestration** | Enrichment table updates late | Job skipped, DAG branch failed, watermark stalled |
| **Reporting** | Dashboard renders blank instead of NULL | Filter hides channel/region, missing date range, partial aggregation |

Track **input-to-output counts** across every stage:

~~~text
Source expected
    |
    |-- Source emitted
          |-- Connector received
                 |-- Parsed valid
                 |-- Parse rejected / quarantine
                       |-- Transformed
                       |-- Filtered by approved rule
                       |-- Unexpectedly dropped
                             |-- Loaded at destination
~~~

The diagram shows meaningful classification steps; counts can intentionally change during **filtering, joining, splitting, exploding, or deduplication**. Do not apply a blanket "count before = count after" invariant to every transformation. Instead, define the **appropriate grain and reconciliation check for each edge** of the pipeline.

### 7.1. Responses by Missingness Type

| Finding | Appropriate Action |
|---|---|
| PAID order missing `payment_reference` | Isolate the order for verification; query source; do not fabricate an ID |
| Order A02 did not reach target | Trace key across landing → staging → transform → target; backfill idempotently |
| STORE missing entire channel | Check connector, schedule, registry, manifest, watermark; alert operations owner |
| A channel validly had no orders | Require a `"delivered complete, count=0"` manifest before confirming scope coverage |
| No independent reconciliation source | Record **`UNKNOWN` / unable to measure record coverage**, do not claim 100% |
| A partition arrived after cutoff | Mark **PROVISIONAL**, recompute after grace period, retain revision |

**Do not delete failing records to boost field completeness.** Quarantine may be necessary to prevent bad decisions, but quarantined counts must appear in **coverage and reconciliation reports** so records do not silently vanish from denominators.

## 8. Multi-Layer Completeness Monitoring

A DQ dashboard should show at least:

| Metric | Unit / Denominator | Question Answered |
|---|---|---|
| **Required-field completeness** | PASS / records eligible for the field | Do received records contain the required information? |
| **Record coverage** | Source keys found in target / all expected keys | Are records being lost in transit or transformation? |
| **Scope coverage** | Completed groups / required groups | Is an entire channel, date, region, or source missing? |
| **Unknown eligibility** | Undetermined rule applicability / in-scope records | How many cases cannot be assigned semantics? |
| **Rejected/quarantined** | Rejected/held records by batch and error code | Are records hidden from output tables? |
| **Freshness / last successful batch** | Lag from cutoff to data arrival | Is the missingness due to late arrival or a stopped source? |
| **Source–target key mismatch** | Missing and unexpected keys by group | Which segment is experiencing the incident? |

Track these metrics by **date, source, channel, region, schema version, and operational period**. Aggregate rates can hide STORE completely disappearing while WEB remains healthy. For timeliness, store **event time, ingestion time, watermark, and publication status** to avoid false alerts while data is still within its allowed late-arrival window.

Do not set the same threshold for every decision. For example, a single order missing payment confirmation may require blocking even at 1 in 10,000 orders; in exploratory reporting, some secondary fields may be allowed to be absent if annotated. **Thresholds and actions** must be approved by the business decision owner.

### 8.1. Illustrative Metric Contract

~~~yaml
data_product: daily_order_snapshot
business_date: "2026-11-05"
grain: "one row per order_id per business_date"
required_scope:
  channels: [WEB, APP, STORE]
field_metric:
  id: PAID_REFERENCE_COMPLETENESS
  eligibility: "payment_state = PAID"
  pass: "payment_reference non-null and non-blank"
  numerator: 2
  denominator: 3
  pass_pct: 66.67
record_metric:
  id: SOURCE_TO_TARGET_ORDER_COVERAGE
  source_of_expected_keys: "source_orders"
  numerator_matched_keys: 4
  denominator_expected_keys: 7
  pass_pct: 57.14
scope_metric:
  id: REQUIRED_CHANNEL_PRESENCE
  assumption: "each required channel has source orders this day"
  numerator_channels_present: 2
  denominator_required_channels: 3
  pass_pct: 66.67
status: PROVISIONAL
~~~

This YAML snippet is an **illustrative metric documentation example**, not an automatic module configuration. Production artifacts must add **metric version**, effective period, timestamps, reconciliation source, owner, `UNKNOWN` count, quarantine count, completion status, and remediation workflow.

## 9. Scenario Exercises

### Exercise 1 — Classify Missingness

The November report reveals: (a) a recorded order has `NULL` customer ID; (b) 15 events appear in the source log but not in the warehouse; (c) the last two days of the month have no partition despite the schedule requiring them; (d) a branch had no transactions, and its manifest confirms a successful run with `count = 0`.

Classify each case and list the evidence needed to conclude.

### Exercise 2 — Compute Three Metrics

Use the seven-order dataset in Section 4. Compute:

1. Field completeness of the reference code among **PAID orders that reached target**.
2. Record coverage between source and target.
3. Scope coverage by channel when all three channels are required and have source transactions.
4. Explain why the three percentages cannot be summed or averaged into a single "overall completeness".

### Exercise 3 — Row-Count Trap

Source has keys **A, B, C, D**. Target has keys **A, B, C, X**. `COUNT(*)` is 4 in both. How many keys are missing and why does `COUNT(*)` miss it?

### Exercise 4 — Missing Expected Evidence

A target table has 100% non-NULL records. There is no source manifest, expected group catalog, or source count. The project team wants to publish "100% completeness". Identify what is known, what is unknown, and three evidence sources to add.

### Exercise 5 — Impact of Late Arrivals

A report at 08:00 shows 80% coverage for yesterday's events, while the source confirms it is still within a grace period until 10:00. By 10:30, coverage reaches 99.9%. How should you record these results so users do not misinterpret them?

### Suggested Answers

1. (a) **Missing value**, verify whether the field is required for that row; (b) **missing records**, reconcile keys and batches; (c) **missing scope**, check partition schedule; (d) **not necessarily missing**, manifest confirms source completed cleanly with 0 valid records.
2. Field = **2/3 = 66.67%**; record = **4/7 = 57.14%**; scope = **2/3 = 66.67%**. The three metrics have **different units, denominators, and meanings**, and must not be combined unconditionally.
3. Missing **D**, extra **X**. Total row counts match even though key sets differ; two-way anti-join is needed.
4. Only known that **arrived** records carry rule-compliant values. Unknown whether expected keys and expected groups are complete. Need source logs/manifests, scope registry, and independent event ledger/key counts.
5. Mark the 08:00 run **PROVISIONAL**, recording watermark and unarrived counts; record the 10:30 run as a new result (**FINAL** if complete per policy), preserving history and explaining the change due to late-arriving data.

## 10. Checklist Before Declaring Data "Complete"

- [ ] Identified **consumers, decisions, and required business scope**.
- [ ] Defined accurate, consistent **grain and business keys** across source and target.
- [ ] Obtained an **independent reconciliation source** for expected record counts; understood its limits.
- [ ] Established a **registry/manifest** for required channels, regions, dates, partitions, or sources.
- [ ] Measured **missing values** by business condition, distinguishing NULL/blank/sentinel.
- [ ] Measured **missing records** via expected key sets, not just row-count comparisons.
- [ ] Measured **missing scope**, including groups absent from target data.
- [ ] Published **numerator, denominator, N/A, UNKNOWN, NOT_APPLICABLE**, window, and cutoff time.
- [ ] Controlled for **late arrivals, watermarks, source snapshots, replay, and deduplication**.
- [ ] Tracked **parser-rejected/quarantined records and row counts across pipeline stages**.
- [ ] Assigned **owners, thresholds, alerts, lineage tracing, and remediation actions**.
- [ ] Confirmed **field completeness does not substitute for record/scope coverage**, and completeness does not substitute for validity/accuracy.

**Conclusion:** Data completeness must be viewed at three levels: **required values inside records**, **expected entities**, and **full observable scope**. Combining expected sources, scope registries, SQL/Java profiling, and pipeline monitoring enables a DATA_QUALITY team to uncover hidden gaps and make evidence-based decisions. Present data still requires further evaluation for **validity, accuracy, consistency, uniqueness, and timeliness**.
