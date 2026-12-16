# Data Sampling and the Limits of Sample-Based Conclusions

## Learning Objectives

After this lesson, you will be able to:

1. Define the **target population, sampling frame, sampling unit, unit of analysis, and time window** before profiling data.
2. Distinguish **simple random, stratified, systematic, cluster, time-window, and purposive sampling**, along with their bias risks.
3. Calculate observed error rates, roughly estimate sampling error, and understand confidence intervals.
4. Explain why samples alone cannot prove source completeness, global uniqueness, factual accuracy, or end-to-end timeliness.
5. Design a two-tier control: **profiling on samples** for exploration, **measuring/reconciling full critical scopes** for operations.
6. Practice sampling and metric calculation in **PostgreSQL**, plus stream event sampling in **Java**.

## 1. Role of Sampling in Data Quality Assessment

In the **DATA_QUALITY** module, quality assessment covers **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Sampling selects a subset of data to quickly explore characteristics, uncover defect patterns, test new rules, or estimate error rates. It is especially valuable when populations are huge, full scans are costly, or verification requires manual review.

**Sampling answers questions about what the sample shows, with quantifiable uncertainty.** A sample does not automatically prove every record is valid, nor does it prove that records that never entered the system were checked.

For example, a data warehouse receives 1 million payments per day. You inspect 400 payments to see how often `customer_id` is missing. If 24 rows are missing it:

- The **sample missing rate** is 24/400 = **6%**.
- If the sample is **truly simple random**, the sampling frame matches the target population, and statistical assumptions hold, you can estimate the population missing rate with uncertainty bounds.
- If you picked only the 400 newest payments, 6% reflects the **newest group**; there is no basis to claim the entire day is 6%.
- If the source emitted 1,010,000 payments while the target holds 1,000,000, sampling the target cannot detect the **10,000 missing payments** without reconciling against the source.

Distinguish three uses:

| Purpose | Example | Permitted conclusion |
|---|---|---|
| **Exploration** | Inspect 200 records to find strange formats or new status codes | Identify **observed defects**, propose rules to measure further |
| **Estimation** | Randomly select 1,000 records from a complete frame | Estimate defect rate in the **defined population**, with uncertainty |
| **Operational control** | Block any duplicate `payment_id` before settlement | Requires **full relevant scope** checks or exhaustive controls, not samples alone |

## 2. Defining Exactly What You Are Sampling

Before running `ORDER BY random()`, define five elements.

### 2.1. Target Population

The target population is **the entire set of objects about which you want to make a statement**. For example:

> All payment transactions occurring on business day 2026-12-09 in Asia/Ho_Chi_Minh time, including successful, failed, and late-arriving transactions.

If you only intend to check settled successful transactions, the population is **different**. Specify statuses, whether dates use **event time** or **ingest time**, source systems, and excluded event types.

### 2.2. Sampling Frame

The sampling frame is the **actual list of units eligible to be selected**. It may be a SQL table, event manifest, `payment_id` set, partition snapshot, or customer list.

Target population and sampling frame can diverge:

- Target population: all payments emitted by the source.
- Sampling frame: payments that reached `payments_current`.
- **Coverage gap (coverage error):** lost payments absent from the target table **can never be selected**, even under perfectly random SQL sampling.

To measure source-to-target completeness, obtain the **expected list from the source** or a trusted manifest and reconcile—do not just sample the target table.

### 2.3. Sampling Unit and Unit of Analysis

These two units need not be identical:

- **Row sampling:** each row has equal selection probability. Suits row-level format checks.
- **Transaction-key sampling:** each `payment_id` has an equal chance; then pull **all rows** for selected keys to detect duplicates.
- **Customer sampling:** select `customer_id`s and inspect all related transactions; suits customer-level quality questions.
- **Day/batch sampling:** select days or batches and inspect all rows inside. Rows within a cluster correlate and cannot be treated as independent random rows.

**Grain** must be defined upfront. One order may have multiple valid payments, so `order_id` is not a unique key in every payment table. In a status-update event table, one `payment_id` can legitimately appear multiple times.

### 2.4. Time Range and Data Version

An incomplete batch, late arrivals, or updates after sampling can yield different outputs from the same SQL. Record:

- Time window by **event time**, time zone, and open/closed boundaries.
- Snapshot or table version at sampling time.
- Source/target watermarks; late-arrival acceptance window.
- Sampling timestamp and evaluation timestamp.
- Policy for deleted, canceled, amended, or resent transactions.

Never compare two sample reports taken from different snapshots without noting data churn.

### 2.5. Target of Inference

A sound question is: **"Among received transactions with `amount_vnd` on day D, what share are negative?"** A question hard to verify from target samples alone is: **"Did the system receive all transactions from day D?"** The second requires an expected list from the source.

## 3. Common Sampling Methods

| Method | Selection mechanism | When appropriate | Limitations to control |
|---|---|---|---|
| **Simple Random (SRS)** | Equal probability without replacement across frame | Estimating overall error rate of a defined population | May miss small subgroups or rare defects; scan cost on large tables |
| **Stratified** | Partition into mutually exclusive strata, then sample randomly within each | Need visibility into channels, regions, statuses, currencies, customer tiers | Must apply **weights** when sampling fractions differ across strata |
| **Systematic** | Random start, then every k-th unit | Stable ordered frame needing simple implementation | Severe bias if ordering is periodic (e.g., error batch repeats every k rows) |
| **Cluster** | Randomly pick days, shards, or batches, then measure inside | Low I/O cost by partition/cluster | Intra-cluster correlation; variance usually exceeds SRS of same row count |
| **Time-window** | Select specific hours, days, or peak periods | Finding time-, load-, or schedule-dependent bugs | Does not represent full period if only convenient hours are checked |
| **Purposive / risk-based** | Pick high-value transactions, flagged rows, late records | Investigating rare/severe errors, testing rules | Sample error rate cannot estimate overall population error rate |
| **Convenience** | Take first/last 100 or 1,000 rows or whatever is handy | Quick debugging, inspecting structure | High selection bias; no representativeness guarantee |

Good designs often combine a **representative probability sample** for overall rates with a **purposive sample** to hunt severe defects. **Report the two separately**: never pool them into one error rate without valid selection probabilities/weights.

### 3.1. Why `LIMIT 1000` Is Not Random

~~~sql
SELECT *
FROM payments_current
LIMIT 1000;
~~~

Without `ORDER BY`, PostgreSQL makes no row-order guarantee. Where data is stored chronologically, by partition, or by key, the first 1,000 rows may come from a single channel or batch. Even `ORDER BY ingested_at DESC LIMIT 1000` yields only a **sample of newest records**, not a representative sample of the full day.

### 3.2. Simple SRS in PostgreSQL

~~~sql
SELECT payment_id, channel, customer_id, amount_vnd,
       event_at, ingested_at
FROM payments_current
WHERE business_date = DATE '2026-12-09'
ORDER BY random()
LIMIT 400;
~~~

On a fixed snapshot where each row appears once in the frame, sorting by random values produces a **simple random sample without replacement** of up to 400 rows. However, generating random keys and sorting large tables is resource-heavy. Furthermore:

- If the table has duplicate rows, you are sampling **rows**, not **distinct transactions**.
- If the frame is missing upstream events, the sample represents only **arrived data**.
- Rerunning `random()` yields a different set. For reproducibility, persist **selected IDs**, snapshot, parameters, and rule version; storing only a seed cannot reconstruct mutated data.

### 3.3. Stratified Sampling

Suppose there are two payment channels:

| Channel | Total transactions | Randomly sampled | Missing `customer_id` in sample | Stratum missing rate |
|---|---:|---:|---:|---:|
| A | 9,000 | 200 | 10 | **5%** |
| B | 1,000 | 200 | 30 | **15%** |
| **Total** | **10,000** | **400** | **40** | — |

Summing sample errors and dividing by 400 gives **10%**. Yet that comes from a sample that intentionally gave channel B **50% weight**, whereas B is only **10% of the population**.

The **estimated population missing rate** must be weighted by stratum size:

\[
\hat p = \sum_{h=1}^{H} \frac{N_h}{N}\hat p_h
\]

With \(N_A/N=0.9\) and \(N_B/N=0.1\):

\[
\hat p = 0.9 \times 5\% + 0.1 \times 15\% = \mathbf{6\%}.
\]

**10% and 6% answer different questions.** To estimate the population rate under disproportionate stratification, use weighted **6%**, assuming random selection within strata and accurate stratum population counts. Do not apply the 400-row SRS standard error formula to a weighted stratified sample without design-appropriate adjustment.

Stratified sampling prevents small channels from vanishing under SRS; however, if B is absent from the frame due to an integration failure, you cannot "stratify" data that does not exist.

## 4. Understanding Uncertainty in Sample Error Rates

Suppose **400 simple random rows** from a large frame yield **24 rows missing** a required field. Estimated missing rate:

\[
\hat p = \frac{x}{n} = \frac{24}{400} = 0.06 = 6\%.
\]

Under standard SRS conditions with independent observations, approximate standard error of the proportion:

\[
SE(\hat p) \approx \sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

With \(\hat p=0.06\) and \(n=400\), \(SE \approx 1.19\) **percentage points**. An approximate 95% normal-type interval:

\[
\hat p \pm 1.96 \times SE
\approx 6\% \pm 2.3\%
\approx [3.7\%;\,8.3\%].
\]

This is an **illustrative approximation** to understand uncertainty, not a guarantee that the true rate definitely lies inside. The frequentist meaning of a *95% confidence interval* is: if the sampling and interval procedure is repeated many times, roughly 95% of constructed intervals contain the true population rate when statistical assumptions hold.

### 4.1. Conditions for Meaningful Confidence Intervals

- Population and frame are **accurately defined** without missing major segments.
- Sample uses a **known probability mechanism**, not filtered for convenience.
- Units are counted at the right **grain**, not treating multiple events of one transaction as independent transactions.
- Errors are labeled using **consistent, sufficiently accurate rules**.
- Variance formulas match the design: SRS, stratified, cluster, finite without-replacement, etc.
- Findings from **one day** are not extrapolated to **all future days** under seasonality or drift.

When sampling **without replacement** from a finite population where \(n\) is a substantial fraction of \(N\), multiply approximate standard error by the finite population correction:

\[
FPC = \sqrt{\frac{N-n}{N-1}}.
\]

When \(n \ll N\), FPC is near 1 and negligible. Under cluster sampling, compute variance at the **cluster** level because rows in the same batch often share defects.

### 4.2. Seeing Zero Errors Does Not Mean Zero Errors Exist

Suppose you randomly inspect 1,000 transactions and **find zero errors**. Observed rate is **0/1,000 = 0%**, yet you cannot conclude the source error rate is 0%.

Under near-independent probability trials and relatively rare defects, the **rule of three (3/n)** gives an approximate one-sided 95% upper bound when zero defects are observed:

\[
p_{\text{upper}} \approx \frac{3}{n}.
\]

At \(n=1,000\), the upper bound is roughly **0.3%**. This means the data remains compatible with small non-zero defect rates; it **does not prove** "zero defects," confirm source completeness, or hold as-is when samples are stratified, correlated, or biased.

### 4.3. Why Small Samples Easily Miss Rare Defects

If a defect occurs at **0.1%** under near-independent selection, the probability of **observing zero defects** in a sample of size \(n\) is approximately:

\[
P(\text{no defect seen}) \approx (1-0.001)^n.
\]

| Sample size n | Probability of catching at least one 0.1% defect (approx.) |
|---:|---:|
| 100 | 9.5% |
| 400 | 33.0% |
| 1,000 | 63.2% |
| 3,000 | 95.0% |

These figures illustrate a near-independent fixed-rate model with representative sampling. In finite populations, exact calculations account for sampling without replacement; when errors cluster in specific batches, **cluster** models apply.

Thus, a 400-row sample showing every common status **does not eliminate** risks of rare events like misrouted payouts, duplicate event IDs in one partition, or late events near cutoff.

### 4.4. Choosing Sample Size for Your Goal

For planning large-scale SRS proportion estimates:

\[
n_0 \approx \frac{z^2 p(1-p)}{e^2}
\]

Here \(z\) is the confidence multiplier (~1.96 for 95%), \(p\) is expected error rate, and \(e\) is **absolute margin of error** (e.g., 0.05 for 5 percentage points).

If \(p\) is unknown, use \(p=0.5\) for a conservative estimate. At 95% confidence and \(e=0.05\):

\[
n_0 \approx \frac{1.96^2 \times 0.5 \times 0.5}{0.05^2}
= 384.16,
\]

so sample at least **385 units** under this approximation. That targets estimating **one overall rate**—it does not guarantee finding every defect type or validating all quality dimensions. If per-channel precision is needed, **each stratum** needs an adequate sample size.

Increase sample size or adjust methods for cluster sampling, correlated rows, unverifiable records, multiple reported subgroups, or very low defect rates. For ultra-rare defects, **exhaustively checking all high-risk transactions** is often better than enlarging a simple random sample.

## 5. Sampling Biases That Skew Conclusions

### 5.1. Coverage Bias

Target tables contain only data **that made it through the pipeline**. If network errors drop 20% of source A's events before landing, a 1,000-row random target sample might show **zero schema errors** while end-to-end completeness is severely broken.

**Fix:** reconcile counts and event keys against **source manifests** by day, source, partition, event type, and watermark.

### 5.2. Selection Bias

Inspecting only records that:

- Have `SUCCESS` status because they are easy to reconcile.
- Have `customer_id` because you joined to the customer table.
- Already passed input schema validation.
- Arrived during business hours.

These filters strip out the very cases most likely to fail. Whenever selection depends on the outcome being measured, observed rates distort systematically. Keep all relevant groups in the frame and categorize unverifiable cases separately.

### 5.3. Time-Window Bias and Clustered Failures

A pipeline might fail only between 02:00 and 02:10 due to a scheduled batch job. A flat-across-hours sample at day-end may miss it; sampling a single peak hour may exaggerate it. Picking 5,000 rows from **one batch** does not give 5,000 independent observations if the defect is batch-wide.

**Fix:** stratify or monitor by time window, batch, source code, region, and transaction type; retain cluster labels when estimating uncertainty.

### 5.4. Survivorship Bias

If only active customers remain visible, defects in deleted, expired, archived, or unjoinable records disappear. Defect rates on "surviving" records cannot be generalized to full history.

### 5.5. Mislabeled Data and Untrusted Truth Sources

A format-valid address is not necessarily **factually true**. If reviewers check only within the same system, they may confirm errors shared by the reference table. Measuring **accuracy** requires an authoritative source, independent verification, or manual review with clear guidelines and inter-rater agreement.

Unreconcilable records must be reported as **unverifiable**, never counted as accurate.

### 5.6. Outcome-Selected Sampling Treated as Population Estimate

Pulling records flagged with `amount_vnd < 0` finds many bugs to investigate, yet its defect rate is not the defect rate of **all transactions**. Risk-based samples aid root-cause discovery, but must remain separate from probability samples used for estimation.

## 6. Inference Limits Across the Six Quality Dimensions

| Dimension | What a sample can do | What a sample **cannot prove alone** | Appropriate complementary check |
|---|---|---|---|
| **Completeness** | Estimate missing/blank rates of required fields in **arrived** rows | Source delivered all events to target | Manifest/source-ID anti-joins, per-partition counts, watermarks |
| **Validity** | Estimate domain, type, and conditional violation rates | Every record in the pipeline is valid | Automated full-batch validation, especially on CDEs |
| **Accuracy** | Verify a sample against an authoritative source | Remaining values are accurate; reference source is infallible | Full reconciliation of critical transactions, independent audits |
| **Consistency** | Check intra-row relationships and partial joins on sample | All cross-table/cross-system invariants hold | Full join, aggregate, and business-invariant checks |
| **Uniqueness** | Count duplicates within a **key sample** when pulling all rows per key | Zero duplicates outside sample; no cross-partition duplicates | Unique constraints, full key grouping, idempotency |
| **Timeliness** | Estimate lag of arrived rows carrying timestamps | Missing/stuck records are on time; pipeline always meets SLA | Source heartbeats, event-time watermarks, end-to-end latency, p95/p99 |

### Critical Case: Duplicate Detection via Row Sampling

Suppose transaction `P-007` appears twice among **1 million rows**. You randomly draw **400 rows**. The chance both copies land in the sample is tiny. If only one copy is drawn, `GROUP BY payment_id HAVING COUNT(*) > 1` on the **400-row sample** misses the duplicate completely.

Two valid approaches depending on purpose:

1. **Full measurement:** group/constrain keys across the **entire current table** to catch every duplicate `payment_id`.
2. **Key-based sampling:** randomly sample **distinct IDs**, then fetch **all rows in the base table** for each sampled ID; measure the share of keys having >1 row. This yields **duplicated-key rate**, not directly excess-row share over total rows.

Similarly, if 100 customers have 10,000 events each, row sampling favors high-activity customers. To infer "share of affected customers," sample **customers** or apply appropriate probability weights.

## 7. Sampling and Estimation Workflow in PostgreSQL

Assume `payments_current` has columns:

~~~text
payment_id, channel, customer_id, amount_vnd, status,
business_date, event_at, ingested_at
~~~

`business_date` is the standardized business date; `event_at` and `ingested_at` are `timestamptz`. For illustration, the table may hold multiple rows per `payment_id` due to defects; do not assume deduplication has already happened.

### 7.1. Sample Up to 200 Rows Randomly per Channel

~~~sql
WITH population AS (
    SELECT payment_id, channel, customer_id, amount_vnd,
           status, business_date, event_at, ingested_at
    FROM payments_current
    WHERE business_date = DATE '2026-12-09'
),
ranked AS (
    SELECT p.*,
           COUNT(*) OVER (PARTITION BY channel) AS population_n,
           ROW_NUMBER() OVER (
               PARTITION BY channel
               ORDER BY random()
           ) AS sample_rank
    FROM population AS p
),
sampled AS (
    SELECT *
    FROM ranked
    WHERE sample_rank <= 200
),
strata AS (
    SELECT
        channel,
        MAX(population_n) AS population_n,
        COUNT(*) AS sample_n,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL
               OR BTRIM(customer_id) = ''
        ) AS missing_customer_n,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NOT NULL
              AND amount_vnd < 0
        ) AS negative_amount_n
    FROM sampled
    GROUP BY channel
)
SELECT
    channel,
    population_n,
    sample_n,
    missing_customer_n,
    negative_amount_n,
    ROUND(100.0 * missing_customer_n
          / NULLIF(sample_n, 0), 2) AS missing_customer_sample_pct,
    ROUND(
        100.0 * SUM(
            population_n::numeric
            * missing_customer_n / NULLIF(sample_n, 0)
        ) OVER ()
        / NULLIF(SUM(population_n) OVER (), 0), 2
    ) AS estimated_global_missing_pct
FROM strata
ORDER BY channel;
~~~

**Query mechanics:**

- `ranked` draws randomly **within each channel**, giving every row in a channel equal selection probability.
- Strata with ≤200 rows are taken in full; larger strata take 200. Differently sized strata are **weighted by `population_n`** in the global estimate.
- NULL channels form their own stratum under `PARTITION BY channel` / `GROUP BY channel`; check whether that is itself a `channel` quality defect.
- The query measures **`customer_id` completeness** and **non-negative amount validity** on arrived target data. Each metric has its own denominator, business meaning, and rule.
- This is a sample estimate; it cannot prove 100% of data or all source transactions for the day arrived.

In production, persist selected row IDs, population snapshot, and stratum sizes so **auditors can reproduce the evaluation**. If business rules allow negative amounts for refunds, stratify or scope rules by transaction type rather than flagging all negatives as errors.

### 7.2. Sample Keys, Then Pull All Matching Copies

~~~sql
WITH distinct_keys AS (
    SELECT DISTINCT payment_id
    FROM payments_current
    WHERE business_date = DATE '2026-12-09'
      AND payment_id IS NOT NULL
      AND BTRIM(payment_id) <> ''
),
sampled_keys AS (
    SELECT payment_id
    FROM distinct_keys
    ORDER BY random()
    LIMIT 400
),
all_rows_for_sampled_keys AS (
    SELECT p.payment_id, COUNT(*) AS copies
    FROM payments_current AS p
    JOIN sampled_keys AS s USING (payment_id)
    WHERE p.business_date = DATE '2026-12-09'
    GROUP BY p.payment_id
)
SELECT
    COUNT(*) AS sampled_distinct_keys,
    COUNT(*) FILTER (WHERE copies > 1) AS duplicated_key_count,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE copies > 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS duplicated_keys_sample_pct
FROM all_rows_for_sampled_keys;
~~~

This check applies **when the business model mandates one record per `payment_id` in `payments_current` for that day**. If the table stores history versions, `copies > 1` may be completely valid. The query also **ignores NULL/blank keys** because they were excluded from the frame; count those in a separate completeness/validity check.

The output reports the **share of sampled IDs having more than one row that day**, pulling all matching rows from base data. It does not directly give **total excess rows** or list every duplicate ID in the full set.

### 7.3. Source-to-Target Completeness Must Be Checked from the Source

Suppose the source provides an authoritative `source_manifest(event_id, business_date)` and the target has `payment_events(event_id, business_date)`. The query below checks **all** expected IDs for a day:

~~~sql
WITH expected AS (
    SELECT DISTINCT event_id
    FROM source_manifest
    WHERE business_date = DATE '2026-12-09'
      AND event_id IS NOT NULL
),
coverage AS (
    SELECT
        e.event_id,
        EXISTS (
            SELECT 1
            FROM payment_events AS t
            WHERE t.event_id = e.event_id
              AND t.business_date = DATE '2026-12-09'
        ) AS arrived
    FROM expected AS e
)
SELECT
    COUNT(*) AS expected_event_ids,
    COUNT(*) FILTER (WHERE arrived) AS arrived_event_ids,
    COUNT(*) FILTER (WHERE NOT arrived) AS missing_event_ids,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE arrived)
        / NULLIF(COUNT(*), 0), 2
    ) AS source_to_target_coverage_pct
FROM coverage;
~~~

This is a **coverage check**, not a sample estimate. It is accurate only when the manifest captures all expected events, `event_id` is the proper key, date matching aligns, and late-arrival windows have closed. Before sync completes, report **incomplete under current watermark** rather than assuming unarrived events are lost.

### 7.4. Log Results Alongside Sampling Design

At minimum, persist metadata for each measurement run:

~~~text
profile_run_id, dataset, snapshot_id, business_date,
population_definition, frame_definition, grain, sample_unit,
sampling_method, sampling_seed_or_id_list,
stratum, population_n, sample_n, measured_rule,
error_count, estimate, uncertainty_method,
source_watermark, measured_at, reviewer
~~~

Without `frame_definition`, `grain`, or `sampling_method`, a claim like "99.8% validity" cannot be audited. For manual accuracy checks, also log verification protocol, unverifiable rate, and authoritative reference source.

## 8. Stream Sampling in Java: Reservoir Sampling

In streaming pipelines, total event count is not always known upfront. **Reservoir sampling** maintains a fixed-size sample while scanning events sequentially. With a sound algorithm and PRNG, every event **seen by the algorithm** has an equal probability of remaining in the reservoir once the stream finishes.

Java 17 example using Algorithm R:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;
import java.util.random.RandomGenerator;

public final class ReservoirSampler<T> {
    private final int capacity;
    private final RandomGenerator random;
    private final List<T> reservoir = new ArrayList<>();
    private long seen = 0;

    public ReservoirSampler(int capacity, RandomGenerator random) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        if (random == null) {
            throw new IllegalArgumentException("random generator required");
        }
        this.capacity = capacity;
        this.random = random;
    }

    public void accept(T item) {
        if (seen == Long.MAX_VALUE) {
            throw new IllegalStateException("event counter overflow");
        }
        seen++;
        if (reservoir.size() < capacity) {
            reservoir.add(item);
            return;
        }

        long selected = random.nextLong(seen); // 0..seen-1
        if (selected < capacity) {
            reservoir.set((int) selected, item);
        }
    }

    public List<T> snapshot() {
        return List.copyOf(reservoir);
    }

    public long seenCount() {
        return seen;
    }

    public static void main(String[] args) {
        var sampler = new ReservoirSampler<String>(
                3, new SplittableRandom(2026L));

        List.of("P-01", "P-02", "P-03", "P-04", "P-05", "P-06")
            .forEach(sampler::accept);

        System.out.println("Seen: " + sampler.seenCount());
        System.out.println("Sample: " + sampler.snapshot());
    }
}
~~~

**Limitations of reservoir sampling:**

- It samples only **events actually passed to `accept`**, not unarrived events, dropped queue items, or pre-filtered records.
- If a transaction is sent multiple times, each **delivery** gets a selection chance; it is not equivalent to sampling distinct `payment_id`s.
- Windows, restarts, and checkpoints define the sample's population; if a worker restarts mid-window without restoring state, the new sample no longer represents the entire window.
- Multi-shard streams require proper probability-preserving merging or stratified designs; you cannot naively concatenate reservoirs from differently sized shards and treat them as SRS.
- When defects arrive in bursts, confidence intervals assuming independent events are overly optimistic.

For production monitoring, persist checkpoints, seen counts, window definitions, timestamps, source/shard, and sampled IDs. Never rely on reservoir sampling alone for rules requiring **exhaustive control**, such as payment uniqueness before disbursement.

## 9. Combining Sampling, Full Checks, and Anomaly Monitoring

A data profiling program can follow this workflow:

1. **Clarify consumer needs:** financial reports need accuracy and reconciliation; near-real-time dashboards need timeliness.
2. **Inventory CDEs and lineage:** identify source/target tables, grain, joins, and dependent decisions.
3. **Define population/frame:** timestamps and data states; check arrived, unarrived, and late events.
4. **Explore with samples:** use simple random or stratified sampling; add purposive samples for rare failure modes.
5. **Define rules:** convert discovered defects into SQL/Java conditions per quality dimension.
6. **Measure exhaustively on critical scopes:** verify keys, source coverage, CDE constraints, reconciliations, and SLAs per batch.
7. **Monitor trends:** samples can flag distribution shifts; track error rates alongside `sample_n`, channel, hour, owner, and uncertainty.
8. **Remediate defects:** quarantine or flag; investigate root cause, perform idempotent backfill, re-verify the full affected scope.
9. **Re-evaluate:** revisit sampling design and thresholds whenever schemas, distributions, traffic, ingestion schedules, or sources change.

### 9.1. Samples Raise Alarms, But Full Scope Needs Investigation

Suppose today's sample shows missing `customer_id` jumping from ~1% to 8%. That is an **investigation signal**, not yet a root cause. Ask:

- Which channel or batch contributed to the jump?
- Did stratum sizes shift, altering the overall rate even if per-stratum rates held steady?
- Did join logic, processing timing, or schemas change?
- Do samples across days share the same design and snapshot/watermark?
- Did the missing-value definition (`NULL`, empty string, `UNKNOWN`) change?

Once an issue is spotted, run queries measuring the **full impacted scope** before remediating or reporting losses.

### 9.2. Never Turn "100% Pass in Sample" into "100% SLA Compliance"

If all 400 sampled rows arrived within 15 minutes, you know the **observed in-sample** on-time rate is 100%. Unarrived rows could not be sampled, and their delays could be far worse. To measure end-to-end SLA, combine **source manifests, watermarks, heartbeats, event-time lag, and data publish timestamps**.

Sampling also never replaces hard controls like unique constraints, idempotent upserts, foreign keys where appropriate, expected counts, and full reconciliation of critical transactions.

## 10. Case Study with Worked Answers

**Context:** A data team receives payments from channels A and B. On a given day, the target table has 9,000 rows from channel A and 1,000 rows from channel B. The profiling team randomly samples **200 rows per channel**, finding 10 rows in A and 30 rows in B missing `customer_id`. A separate query shows the source expected 10,200 transactions while the target holds only 10,000 distinct transactions, assuming exact ID reconciliation and a closed late-arrival window.

**Questions:**

1. Compute the missing `customer_id` rate in each stratum and in the pooled 400-row sample.
2. Estimate the missing `customer_id` rate across the 10,000 target rows using stratum weights. Why does this differ from the pooled sample rate?
3. Can you use the estimate from Question 2 to claim all 10,200 source transactions have complete `customer_id`?
4. What is the source-to-target coverage rate? Is this the **`customer_id` completeness rate**?
5. If zero duplicate `payment_id`s appear in the 400-row sample, can you declare "zero duplicates in all 10,000 rows"?
6. Propose one control that should **run exhaustively** and one analysis suited for **stratified sampling**.

### Suggested Answers

1. Channel A: **10/200 = 5%**. Channel B: **30/200 = 15%**. Pooled sample: **40/400 = 10%**.
2. Population shares: A = 9,000/10,000 = 90%, B = 10%. Weighted estimate = **0.9 × 5% + 0.1 × 15% = 6%**. The pooled sample gave B a 50% weight, misrepresenting B's actual share in the frame.
3. **No.** The estimate covers only target data. The 200 missing transactions were never sampled, so their field quality is unknown.
4. Coverage = **10,000/10,200 ≈ 98.04%**, assuming an accurate manifest and distinct keys. This is **event-level completeness**, not `customer_id` completeness.
5. **No.** Row sampling can miss both copies or catch only one copy of a duplicated key. Run full-table checks or sample **keys** and pull all rows per key; even key sampling carries sampling uncertainty.
6. **Exhaustive:** source-to-target ID reconciliation or `payment_id` uniqueness checks before financial settlement. **Stratified sampling:** estimating `customer_id` missing rates per channel and overall on arrived data, with weights, sample sizes, and uncertainty bounds.

## 11. Checklist Before Publishing Sample-Based Results

- [ ] Documented **question, target population, sampling frame, and grain**.
- [ ] Defined snapshot, event time, ingest time, watermark, and late-arrival window.
- [ ] Sampling unit matches unit of inference, or proper weights are applied.
- [ ] Probability selection mechanism used when goal is **population rate estimation**.
- [ ] Verified coverage of small subgroups, error states, seasonality, and high-risk sources.
- [ ] Recorded population size \(N\), sample size \(n\), error count \(x\), denominator, and defect rules.
- [ ] Computed/interpreted uncertainty appropriately for stratified/cluster designs.
- [ ] When sample shows zero defects, did not report 0% as proof of a completely clean population.
- [ ] Did not confuse **validity** with **accuracy**, or **field completeness** with **event completeness**.
- [ ] Full-scope controls established separately for critical rules (uniqueness, reconciliation, SLA).
- [ ] Risk-based or convenience samples reported **separately** from probability samples.
- [ ] Conclusions state limitations, reference sources, owners, and next action steps.

## Key Takeaways

- **Samples are tools for exploration and estimation**, whereas pipeline-wide quality requires defining the full population, expected sources, and operational rules.
- **Population, frame, grain, time window, and selection method** bound your conclusions; random SQL cannot fix a sampling frame missing upstream data.
- **Sample defect rates** carry uncertainty. Observing zero defects in a sample does not prove the true defect rate is zero.
- **Stratified sampling** reveals small subgroups; when stratum sampling fractions differ from population shares, **apply weights**.
- Measuring **source-to-target completeness, global uniqueness, and end-to-end SLA** generally requires full reconciliation or exhaustive controls; SQL and Java serve both **sample-based exploration** and **full-scope monitoring on critical data**.
