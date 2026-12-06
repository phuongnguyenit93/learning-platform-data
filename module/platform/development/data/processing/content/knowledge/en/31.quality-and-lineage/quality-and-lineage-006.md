# Detecting Anomalies from Data Distributions and Aggregated Values

## 1. Why Can Record-by-Record Valid Data Still Produce Wrong Results?

In the **DATA_PROCESSING** module, we build **normalize → filter → transform → join → group → aggregate** pipelines combining Java Collections and the Stream API. Every record can pass all data-type and format checks, yet the **processed dataset** may still contain anomalies: order counts spike abruptly, an entire region disappears, revenue deviates wildly from normal levels, or error-status shares surge.

For example, one day has exactly 12 orders, matching the baseline day. However, total revenue jumped more than sixfold, group `HCM` disappeared, and group `OTHER` appeared. Checking only `amount >= 0` and verifying every row has all columns will miss the problem completely.

**Detecting anomalies from data distributions and aggregated values** means checking at the dataset, group, and time-window levels. These measurements answer:

- **Counts and completeness:** did total record count shift unexpectedly? Did a source or group stop emitting data?
- **Aggregated values:** did `sum`, `count`, `average`, `min/max`, or distinct key counts drift away from expected bounds?
- **Distribution shape:** did most values shift, or only a few outliers? Did group proportions change?
- **Quality and lineage:** at which stage did `null` values, duplicate IDs, out-of-catalog keys, invalid records, and drop rates increase?

**Goal:** recognize anomalous signals, measure their magnitude, pinpoint the groups or records driving the deviation, retain lineage evidence, and choose an appropriate response. A statistical alert **does not prove data is wrong**: promotions, holidays, customer behavior shifts, or product launches can legitimately cause swings.

## 2. Distinguishing Record Anomalies, Aggregate Anomalies, and Distribution Shifts

| Check Level | Example | Common Measurements |
| --- | --- | --- |
| **Record-level** | Negative revenue in a sales-only feed; invalid timestamp | Type, range, format, and unique-key constraints |
| **Group-level** | Zero orders left in `HCM`; `UNKNOWN` group surges | Per-key counts, per-key sums, group shares |
| **Dataset-level** | Total amount jumps 500% while row count stays flat | `count`, `sum`, `mean`, `median` |
| **Numeric distribution** | A few unusually large amounts; 95th percentile jumps | Histograms, quantiles, IQR, MAD, business thresholds |
| **Categorical distribution** | `FAILED` status share rises; new region code appears | Frequencies, shares, distinct key count, drift scores |
| **Time-based** | Volume at 10:00 drops compared to comparable days | Time windows, seasonal baselines, data latency |
| **Cross-stage** | 30% of orders disappear after a join | Reconciling row counts, sums, and unmatched records before/after join |

Three key anomaly patterns:

1. **Outlier:** one or a few values far from the rest, e.g., an order of `10_000` when typical orders are `100–200`.
2. **Shift/drift:** the entire distribution moves, e.g., median processing latency rises from 100 ms to 500 ms or `HN` share rises from 33% to 50%.
3. **Missing segment:** a segment, partition, transaction type, or time range stops arriving even if total row counts look normal.

A single metric is rarely enough: **the mean** is highly sensitive to outliers whereas **the median** is more robust; **total amount** can rise either because order volume grew or because per-order value grew. Combine multiple measures to separate causes.

## 3. Reference Dataset: Total Rises While Median Drops

Suppose each row is a valid order with `id`, `region`, and `amountVnd`. Currency in this example is whole VND to avoid floating-point errors.

**Baseline day:**

| Region | Orders | Order Values (VND) | Total (VND) |
| --- | ---: | --- | ---: |
| HN | 4 | 90, 100, 110, 120 | 420 |
| HCM | 4 | 190, 200, 210, 220 | 820 |
| DN | 4 | 130, 140, 150, 160 | 580 |
| **Overall** | **12** | | **1,820** |

**Monitored day:**

| Region | Orders | Order Values (VND) | Total (VND) |
| --- | ---: | --- | ---: |
| HN | 6 | 100, 110, 120, 90, 115, 105 | 640 |
| HCM | 0 | None | 0 |
| DN | 4 | 140, 145, 155, 150 | 590 |
| OTHER | 2 | 130, 10,000 | 10,130 |
| **Overall** | **12** | | **11,360** |

Signals visible immediately:

- Row count stayed **12 → 12**, so a plain total-row-count check would miss the issue.
- Total amount jumped **1,820 → 11,360**, up roughly **524.2%**.
- Median order amount dropped **145 → 125**: most orders remain around normal sizes while a single `10,000` order pulled total and mean sharply upward.
- `HCM` dropped from **4/12 = 33.3%** to **0%**; `OTHER` jumped from **0%** to **2/12 = 16.7%**.

With real data, concluding requires checking whether `10,000` is a valid large purchase or a unit bug, and whether `OTHER` came from business expansion or a normalization/lookup bug. Small tables only illustrate the calculations; production baselines need sufficient history and proper stratification.

## 4. Statistical Metrics to Compute Correctly

### 4.1. Row Count, Sum, and Mean

Given `n` elements with values `x_i`:

\[
\mathrm{count}=n,\qquad
\mathrm{sum}=\sum_{i=1}^{n}x_i,\qquad
\mathrm{mean}=\frac{\mathrm{sum}}{n}\quad(n>0)
\]

Percentage change when baseline is non-zero:

\[
\mathrm{change\%}
=100\times\left(\frac{\mathrm{current}}{\mathrm{baseline}}-1\right)
\]

If baseline is 0, this rate is **undefined**. Do not arbitrarily substitute 100%: use a dedicated flag like `NEW_NONZERO_VALUE` or an absolute threshold. When volume swings sharply, compare **mean value per record** alongside **per-group sums** to distinguish volume changes from value changes.

### 4.2. Median, Quantiles, and IQR

**Median** is the middle value of sorted data, far less distorted by a single outlier than the mean. **Quantiles** such as p50, p90, p95, and p99 track distribution tails, especially for latencies and monetary amounts.

A simple outlier detection method relies on the **interquartile range (IQR)**:

\[
\mathrm{IQR}=Q_3-Q_1
\]
\[
\mathrm{lowerFence}=Q_1-1.5\,\mathrm{IQR},\qquad
\mathrm{upperFence}=Q_3+1.5\,\mathrm{IQR}
\]

On the Section 3 baseline, splitting 12 sorted values into two equal halves and taking each half's median (this Tukey's hinges convention):

- Lower half: `90,100,110,120,130,140` → `Q1 = 115`.
- Upper half: `150,160,190,200,210,220` → `Q3 = 195`.
- `IQR = 80`, so `upperFence = 315`.
- Order `10,000` sits far past the 315 threshold.

**Different quantile conventions** (linear interpolation, nearest rank, Tukey hinges...) can produce different Q1/Q3 figures. When building dashboards or comparing numbers across Java, SQL, and Spark, align on one quantile definition and precision.

IQR is only a **screening rule**, not proof of fraud or corrupt data. Naturally heavy-tailed distributions may suit log transforms or segment-specific thresholds better. With small samples or datasets where nearly all values tie, IQR can equal 0 and trigger noisy false alarms.

### 4.3. Group Shares and Percentage-Point Shifts

With `count_k` as the record count of group `k`:

\[
\mathrm{share}(k)=\frac{\mathrm{count}_k}{\mathrm{count}_{all}}\quad
(\mathrm{count}_{all}>0)
\]

When comparing shares, distinguish **percentage points (pp)** from **relative percentage change**. For instance, `HN` moving from 33.3% to 50.0% is **+16.7 pp**—a roughly 50% relative increase over its previous share. Never call 16.7 pp a 16.7% relative increase.

Always iterate over the **union of keys** across both periods; iterating only over keys present in the current period misses **completely vanished** groups like `HCM`.

### 4.4. Anomalies from Missing Data, Duplicates, and Unknown Groups

Beyond business aggregates, also track:

- `nullRate(field) = missingCount / totalCount` for every required field.
- `invalidRate = rejectedCount / inputCount`, clearly defining which cases count as invalid.
- `duplicateRate` under the **business-appropriate** key; one `orderId` with multiple valid status updates is not necessarily duplicate.
- `distinctKeyCount`, count of new groups, vanished groups, `UNKNOWN` groups, and share shifts.
- `sum` changes **before and after** filtering, joins, deduplication, and aggregation.

Avoid replacing `null` with `0` or `UNKNOWN` and monitoring only the cleaned output: **count missing raw values before substitution** so quality signals are not lost.

## 5. Complete Java 11 Example: Group Distributions, Sums, and Outliers

This **Java 11+** example runs on the standard JDK. It builds two order sets, normalizes region keys, computes `count` and `sum` using the Stream API, uses the baseline to compute IQR, and alerts when any group share shifts by at least **15 percentage points** or an amount exceeds the fence.

Save it as `DistributionAnomalyDemo.java` to run standalone. Thresholds here are illustrative; real applications must calibrate them against history and business impact.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class DistributionAnomalyDemo {
    static final class Order {
        final String id;
        final String region;
        final long amountVnd;

        Order(String id, String region, long amountVnd) {
            this.id = id;
            this.region = region;
            this.amountVnd = amountVnd;
        }
    }

    private static Order parse(String csv) {
        String[] fields = csv.split(",", -1);
        if (fields.length != 3
                || fields[0].trim().isEmpty()
                || fields[1].trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid row: " + csv);
        }
        long amount = Long.parseLong(fields[2].trim());
        if (amount < 0) {
            throw new IllegalArgumentException(
                    "Negative amounts are not allowed in this example: " + csv);
        }
        return new Order(
                fields[0].trim(),
                fields[1].trim().toUpperCase(Locale.ROOT),
                amount);
    }

    private static List<Order> load(String... lines) {
        return Arrays.stream(lines)
                .map(DistributionAnomalyDemo::parse)
                .collect(Collectors.toList());
    }

    private static Map<String, Long> counts(List<Order> orders) {
        return orders.stream().collect(Collectors.groupingBy(
                o -> o.region,
                TreeMap::new,
                Collectors.counting()));
    }

    private static Map<String, Long> sums(List<Order> orders) {
        return orders.stream().collect(Collectors.groupingBy(
                o -> o.region,
                TreeMap::new,
                Collectors.reducing(
                        0L, o -> o.amountVnd, Math::addExact)));
    }

    private static long total(List<Order> orders) {
        return orders.stream()
                .map(o -> o.amountVnd)
                .reduce(0L, Math::addExact);
    }

    // Median of slice [from, to) on a sorted list.
    private static double medianOfSorted(
            List<Long> sorted, int from, int to) {
        int size = to - from;
        if (size <= 0) {
            throw new IllegalArgumentException("Empty slice");
        }
        int mid = from + size / 2;
        if (size % 2 == 1) {
            return sorted.get(mid);
        }
        // Divide before adding to avoid long overflow.
        return sorted.get(mid - 1) / 2.0 + sorted.get(mid) / 2.0;
    }

    private static List<Long> sortedAmounts(List<Order> orders) {
        return orders.stream()
                .map(o -> o.amountVnd)
                .sorted()
                .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<Order> baseline = load(
                "B01,HN,90", "B02,HN,100", "B03,HN,110", "B04,HN,120",
                "B05,HCM,190", "B06,HCM,200", "B07,HCM,210", "B08,HCM,220",
                "B09,DN,130", "B10,DN,140", "B11,DN,150", "B12,DN,160");

        List<Order> current = load(
                "C01,HN,100", "C02,HN,110", "C03,HN,120",
                "C04,HN,90", "C05,HN,115", "C06,HN,105",
                "C07,DN,140", "C08,DN,145", "C09,DN,155", "C10,DN,150",
                "C11,OTHER,130", "C12,OTHER,10000");

        Map<String, Long> oldCounts = counts(baseline);
        Map<String, Long> newCounts = counts(current);
        Map<String, Long> newSums = sums(current);

        long oldTotal = total(baseline);
        long newTotal = total(current);
        System.out.println("Baseline count = " + baseline.size());
        System.out.println("Current  count = " + current.size());
        System.out.println("Baseline total = " + oldTotal); // 1820
        System.out.println("Current  total = " + newTotal); // 11360
        System.out.println("Current sum by region = " + newSums);

        if (oldTotal != 0) {
            double changePercent =
                    100.0 * ((double) newTotal / oldTotal - 1.0);
            System.out.printf(Locale.ROOT,
                    "Total change = %+.1f%%%n", changePercent);
        } else {
            System.out.println("Total change = undefined (baseline 0)");
        }

        // Inspect keys from BOTH periods to spot missing groups.
        Set<String> keys = new TreeSet<>(oldCounts.keySet());
        keys.addAll(newCounts.keySet());
        for (String region : keys) {
            double oldShare = 100.0
                    * oldCounts.getOrDefault(region, 0L) / baseline.size();
            double newShare = 100.0
                    * newCounts.getOrDefault(region, 0L) / current.size();
            double changePp = newShare - oldShare;

            if (Math.abs(changePp) >= 15.0) {
                System.out.printf(Locale.ROOT,
                        "SHARE_ALERT region=%s old=%.1f%% new=%.1f%% delta=%+.1f pp%n",
                        region, oldShare, newShare, changePp);
            }
        }

        List<Long> oldAmounts = sortedAmounts(baseline);
        List<Long> newAmounts = sortedAmounts(current);
        int n = oldAmounts.size();

        double q1 = medianOfSorted(oldAmounts, 0, n / 2);
        double q3 = medianOfSorted(oldAmounts, (n + 1) / 2, n);
        double upperFence = q3 + 1.5 * (q3 - q1);

        System.out.println("Baseline median = "
                + medianOfSorted(oldAmounts, 0, n));          // 145.0
        System.out.println("Current median = "
                + medianOfSorted(newAmounts, 0, newAmounts.size())); // 125.0
        System.out.println("Baseline IQR upper fence = " + upperFence); // 315

        List<String> flaggedIds = current.stream()
                .filter(o -> o.amountVnd > upperFence)
                .map(o -> o.id)
                .collect(Collectors.toList());
        System.out.println("High-value outlier IDs = " + flaggedIds); // [C12]
    }
}
```

### Core Output to Verify

```text
Baseline count = 12
Current  count = 12
Baseline total = 1820
Current  total = 11360
Current sum by region = {DN=590, HN=640, OTHER=10130}
Total change = +524.2%
SHARE_ALERT region=HCM old=33.3% new=0.0% delta=-33.3 pp
SHARE_ALERT region=HN old=33.3% new=50.0% delta=+16.7 pp
SHARE_ALERT region=OTHER old=0.0% new=16.7% delta=+16.7 pp
Baseline median = 145.0
Current median = 125.0
Baseline IQR upper fence = 315.0
High-value outlier IDs = [C12]
```

**Reading the output:** overall total surged, `HCM` disappeared, `OTHER` emerged, and record `C12` is an extreme value. These signals corroborate one another and point directly to where source inspection is needed, rather than merely reporting "high revenue".

### Limitations of the Example

- Sample datasets have only 12 rows per period. In operations, that is too small to assess random noise, seasonality, or statistical tests.
- `parse` illustrates simple CSV parsing and does not handle quoted fields containing commas; production needs a proper parser and schema.
- The program **throws an exception** on invalid rows; real pipelines may need to count, quarantine, and trace bad records instead of halting everything.
- Thresholds `15 pp` and `1.5 × IQR` are illustrative and must not be copied verbatim as universal SLAs.
- Quantiles are computed by **sorting the entire dataset**, taking `O(n log n)` time and in-memory storage; at scale, use distributed aggregations or approximate quantile algorithms.

## 6. Comparing Numeric Distributions: Histograms, Quantiles, and Drift Indexes

### 6.1. Histograms and Bin Proportions

Partition monetary values into business-meaningful buckets, for instance:

| Value Bucket | Baseline (12 orders) | Current (12 orders) |
| --- | ---: | ---: |
| Under 100 | 1 | 1 |
| 100 to under 200 | 8 | 10 |
| 200 to under 500 | 3 | 0 |
| 500 and above | 0 | 1 |

From the histogram, part of the distribution shifted lower while one extreme point appeared. Comparing totals alone hides this two-way distribution shift.

**Key rule:** histogram buckets must use **identical boundaries** across baseline and current. Letting each period auto-pick min/max buckets renders column-to-column percentage comparisons meaningless. Design buckets around units and business rules.

### 6.2. PSI and Other Drift Metrics

**Population Stability Index (PSI)** commonly monitors share shifts across binned distributions. With reference proportion `p_i` and current proportion `q_i` in bin `i`:

\[
\mathrm{PSI}=\sum_i (q_i-p_i)\ln\left(\frac{q_i}{p_i}\right)
\]

PSI is **undefined** if any bin share equals 0 without handling. Use documented smoothing, merge overly sparse bins, and calibrate thresholds from historical data. No single PSI threshold fits all datasets. With only 12 observations as in the example, zero-count bins occur frequently, making PSI unreliable.

Complementary measures:

- **Quantile deltas** (`p50/p90/p95/p99`), especially for latencies, record sizes, and monetary values.
- **Jensen–Shannon divergence** on normalized proportions when a bounded divergence with proper bin handling is needed.
- **Kolmogorov–Smirnov (KS) statistic** for two numeric samples; account for sample size, ties, and testing semantics.
- **Median Absolute Deviation (MAD):** measures dispersion around the median, typically less distorted by outliers than standard deviation.
- **Z-score** using mean/standard deviation when statistical assumptions hold; on skewed distributions with outliers, z-scores trigger false alarms.

Do not pick a tool solely because a formula yields a neat number. Tie every drift metric to a business question: *Which group changed? Does the shift affect outputs? Can it be traced back to source records?*

## 7. Detecting Anomalies by Time Window and Historical Baseline

Comparing today with **an arbitrary single day** generates false alarms: Sundays differ from Mondays, peak hours differ from midnight, and promo days differ from normal days.

A practical baseline design can:

1. Measure counts, totals, medians, and distributions over **5-minute, 1-hour, or 1-day windows**, depending on SLAs.
2. Compare against **multiple prior windows from the same hour and weekday**, or matching campaign types.
3. Store the `median`, quantile bands, or thresholds of the *window-level metric* (e.g., hourly total revenue), rather than applying a **per-order** IQR to an **hourly sum**.
4. Enforce minimum sample counts; groups with 1–2 events exhibit huge percentage swings.
5. Separate alert severities: `INFO` for minor shifts, `WARNING` for sustained drift, `CRITICAL` for business-control violations.

Example 28-day baseline for the 10:00–11:00 hour:

| Hourly Metric | Illustrative Historical Expectation | Observed Today | Initial Interpretation |
| --- | ---: | ---: | --- |
| Valid orders | Roughly 900–1,100 | 250 | Suspected missing data or real traffic drop |
| `UNKNOWN` rate | Typically under 2% | 17% | Suspected mapping/schema error |
| Total amount | Roughly 120–160 million | 180 million | Separate order-volume rise, value rise, and outliers |
| Late-record rate | Typically under 1% | 12% | Inspect network lag, queues, consumer lag |

This table is **hypothetical to illustrate reading metrics**, not real data or ready-made thresholds. Holidays, peak hours, or recent deployments require segmentation and root-cause verification before concluding.

### Event Time, Processing Time, and Late Data

In streaming, late-arriving data may belong to an earlier **event-time** window. Alerting while a window has only partial data falsely signals "missing orders". Clarify:

- Which timestamp governs business semantics: `eventTime` or system ingestion time?
- How late may events arrive; is there a **watermark/grace** period?
- When is a window considered complete enough for comparison?
- If subsequent updates/corrections arrive, how are alerts and results revised?

The Java Stream API can aggregate a finite in-memory list, yet **does not natively provide** checkpoints, watermarks, restart state recovery, or backpressure. With Kafka Streams, Flink, or Spark Structured Streaming, configure and verify those properties explicitly; merely adopting a streaming engine does not automatically enforce business policies.

## 8. Checking Results at Every Pipeline Stage

Anomalies often arise **after transformations or joins**, not necessarily at the source. Measure **both before and after** steps that can alter record counts or values:

```mermaid
flowchart LR
    A["Source: count, sum, nulls, distinct IDs"] --> B["Normalize / Parse"]
    B --> C["Post-filter: kept, rejected, error rate"]
    C --> D["Post-join: matched, unmatched, duplication"]
    D --> E["Post-group: share, sum, median"]
    E --> F["Compare baseline and thresholds"]
    F --> G["Alert + lineage + sample records"]
```

For example, when joining `orders` with `customers`:

- An **inner join** can drop orders lacking a customer match, shrinking `count` and `sum`.
- If the customer table holds **multiple rows for one key**, a single order duplicates across the join, doubling totals without any new orders.
- A **left join** retains orders while introducing `null` on the right side; track `UNMATCHED` separately or count missing references.
- CDC feeds carry `INSERT`, `UPDATE`, and `DELETE`: summing every event as a "new order" inflates totals. Model current state or business deltas accurately.

Define **invariants** or reconciliation equations. For a filter partitioning inputs into two disjoint sets:

\[
\mathrm{inputCount}=\mathrm{keptCount}+\mathrm{rejectedCount}
\]

For summing amounts across groups when every valid record maps to exactly one group:

\[
\mathrm{sum(validInput)}=\sum_{k}\mathrm{sumByGroup}(k)
\]

Equations hold only under their **stated assumptions**. If the pipeline deduplicates, generates derived rows, converts currencies, or posts offsetting corrections, invariants must reflect those transformations.

## 9. Not Every Anomaly Is a Bug: Reducing False Alarms

Monitoring must not treat every shift as corrupt data. Legitimate causes include:

- A region's sales surge due to a promotional campaign.
- A new product category launches and introduces new keys.
- Hourly traffic shifts due to holidays, weekends, campaigns, or user migration.
- A system switches from emitting one event per order to multiple events per status transition.
- Intentional changes to metric definitions or schemas.

Ways to reduce false alarms:

1. **Segment metrics:** break down by region, source type, device, or business state so global baselines do not mask local shifts.
2. **Use deeper history:** adjust for seasonality; record deployments, campaigns, and schema changes.
3. **Require corroboration:** one mildly off window may stay `WARNING`, while multiple consecutive anomalous windows escalate severity.
4. **Separate deterministic quality errors from statistical alerts:** broken schemas or missing required keys are deterministic errors; a high PSI is not necessarily wrong.
5. **Track false-positive and missed-anomaly rates:** feed investigation outcomes back into threshold tuning.
6. **Set thresholds by business cost:** a suspected 30% revenue drop warrants faster action than minor jitter in a tiny group.

**Beware multiple-testing noise:** running thousands of checks across many groups and quantiles guarantees random fluctuations in some slices. Prioritize high-impact segments, scale thresholds to sample size, and check persistence over time.

## 10. Lineage: Tracing from an Alert Back to Root Cause

A useful alert specifies **which data**, **through which steps**, and **against which baseline**. Here, lineage means source and transformation provenance, not merely "which file was read".

Example alert event record:

```json
{
  "checkId": "revenue-distribution-v2",
  "runId": "daily-2026-11-29",
  "windowStart": "2026-11-29T00:00:00Z",
  "windowEnd": "2026-11-30T00:00:00Z",
  "source": "orders/day=2026-11-29/",
  "transformVersion": "normalize-region-v3",
  "baselineVersion": "same-weekday-8-weeks-v1",
  "metric": "region-share",
  "groupKey": "HCM",
  "expectedShare": 0.3333,
  "observedShare": 0.0,
  "deltaPercentagePoints": -33.33,
  "severity": "WARNING",
  "sampleRecordIds": []
}
```

This JSON is a **structural example**, using shares from Section 3's illustrative data; paths, versions, and timestamps are examples. In production storage, include:

- **Source:** path, file version/snapshot, batch ID, topic–partition–offset, or engine watermark.
- **Transformations:** code version, normalization config, filter rules, joins, deduplication, and error rules.
- **Inputs/outputs:** row counts, valid/rejected counts, record checksums/hashes where appropriate, pre/post-stage totals.
- **Baseline:** comparison dates/windows, segmentation scope, quantile algorithm, thresholds, config version.
- **Evidence:** affected group, suspect record IDs, top contributors, missing or unmatched counts.
- **Action:** alert owner, whether a business shift was confirmed or a pipeline rerun is required.

For example, when `HCM` vanishes: first check source row counts; if source rows exist, check `normalizeRegion` and the region-catalog join; if data drops only after the join, inspect unmatched IDs. This narrows down the fault rather than blindly re-running the whole system.

Lineage also supports controlled **replay**. After fixing a buggy rule, recomputing requires knowing the exact original dataset, logic version, and duplicate-write prevention. If retention already purged sources or snapshots were never saved, replayability may be limited.

## 11. Monitoring Design for Batch, Streaming, and Distributed Pipelines

### Batch

Finite batches can compute input metrics, validate each step, and decide **pass / quarantine / fail batch** before publishing results. Compare against the previous batch and historical baselines. If files exceed memory, compute chunked aggregates or use a distributed engine; avoid forcing `collect()` on every record into heap solely for summary stats.

### Streaming

Specify metric windows, how alerts update on late events, state bounds, emission timing, and checkpoint recovery. A distribution shift may reflect **consumer lag**, source throttling, backpressure, or genuine event changes; measure business metrics alongside operational metrics to tell them apart.

### Distributed Processing

Workers/partitions can emit partial metrics. **Counts** and **sums** merge cleanly across partials when addition is exact and free of duplicates; min/max also merge cleanly. **Exact medians and quantiles** generally require redistributing or sorting more data; use sketch structures like t-digest/KLL or engine approximate quantiles while documenting error bounds.

An approximate statistic **must never be reported as exact**. When using approximate distinct counts or approximate quantiles, record the algorithm, parameters, and business-accepted error tolerance.

In distributed setups with retries, avoid double-counting metrics when a partition/task re-runs. Bind metrics to run IDs, partition IDs, attempts, or engine-confirmed commits. End-to-end exactly-once guarantees for outputs or external alerts must be designed specifically for the source and sink.

## 12. Alert Criteria and Operational Actions

Alerting systems should separate **detection**, **severity assessment**, and **remediation**:

| Detection | What Else to Inspect | Possible Actions |
| --- | --- | --- |
| `HCM` group abruptly hits 0 | Raw sources, region mapping, join errors, latency | Inspect source or halt report publication if incomplete |
| Single `10,000` transaction breaches IQR | Transaction ID, product type, currency unit | Verify with business; quarantine if confirmed erroneous |
| Total jumps 524% while count stays flat | Mean/median, outliers, group breakdown | Decompose total by group and top contributors |
| Rejected record rate rises | Schema/version, missing fields, parse rules | Log structured errors; inspect producer or rules |
| Metrics dip in the latest window | Event time, lag, watermark, source health | Wait for completeness or alert on source SLA lag |
| Post-join total differs from pre-join total | Unmatched rate, duplicate keys, cardinality | Audit join rules and reference data structure |

**Never automatically delete all outliers** or silently round/truncate just to clear alerts. Doing so alters financial figures or business KPIs without traceability. Data-correction rules must be verified against source truth and data contracts.

## 13. Verifying Detectors and Hands-On Exercises

On a repeatable test suite, verify at least:

1. **No anomaly:** two identical periods → no shift alerts; aggregate invariants hold.
2. **One large outlier:** one sharp value spike → `sum/mean` jump, `median` barely moves, IQR-breaching ID is flagged.
3. **Completely missing group:** `HCM` disappears → caught even though loops over current keys alone would miss it; use the union of keys across periods.
4. **Group-share shift with constant total count:** share-shift alert is not masked by total row-count checks.
5. **Empty or zero baseline:** never divide by zero; emit `INSUFFICIENT_BASELINE` or `NEW_NONZERO_VALUE`.
6. **Malformed and missing data:** corrupted records, `null`s, duplicate IDs, or unmatched joins; counted as rejected/unmatched rather than silently dropped.
7. **Late-arriving data:** verify the same event-time window before/after watermark or grace period.
8. **Reruns and retries:** final results are not double-counted across task retries or duplicate writes.
9. **Baseline configuration changes:** store `baselineVersion` and verify alerts match the rule version.

**Extension exercise:** add a `paymentStatus` field to the Java example, compute `FAILED` shares by region, and alert when any region jumps by more than 10 pp. Next, add a duplicate `id` record and compare two contracts: **append-only events** (each event adds an amount) versus **upsert orders** (each order counts only its current value). Choosing different contracts changes deduplication, total revenue, and anomaly criteria alike.

**Key takeaway:** data quality does not stop at checking whether individual records match a schema. Monitor **distributions, aggregates, group shares, and window-over-window shifts**, while keeping enough **lineage** to trace every alert back to sources and transformations. A strong detector pinpoints *which data looks unusual, by how much, compared to what, and where to inspect next*.
