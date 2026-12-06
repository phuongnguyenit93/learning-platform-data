# Computing Quantiles or Approximate Statistics with Disclosed Error

> **Chapter:** Grouping and Aggregation  
> **Module:** DATA_PROCESSING  
> **Focus:** Computing quantiles by group/window, choosing between exact and approximate results, clearly specifying the type of error guaranteed, and the conditions under which that guarantee holds.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **mean, median (p50), p90, p95, and p99**, and explain why quantiles are suited for observing the tail of a distribution.
2. State the **exact quantile definition** in use, especially the difference between **nearest-rank** and **linear interpolation**.
3. Compare **exact sorting**, **fixed-bucket histograms**, **quantile sketches**, and **sampling** in terms of accuracy, memory, mergeability, and usage limits.
4. Distinguish **value error**, **rank error**, **relative error**, and **probabilistic confidence**; never conflate these guarantees.
5. Write **Java 17 programs with Collections and the Stream API** computing exact p50/p95/p99 alongside histogram approximations and verifying the disclosed error bound.
6. Design approaches for **batch, streaming, and distributed processing** with rules for late data, windows, state, backpressure, recovery, and reconciliation.

## 1. When Are Quantiles Needed Instead of Only Averages?

Suppose an order-processing service handles 20 calls. Most requests complete quickly, while a few suffer high wait times. Reporting only the **average** obscures the experience of the slowest requests.

Common metrics:

| Metric | Meaning | When useful |
| --- | --- | --- |
| `count` | Number of valid observations | Gauging dataset size and completeness |
| `sum` | Sum of values | Summing revenue, traffic, cumulative processing time |
| `mean` | Arithmetic average | Tracking overall level; sensitive to outliers |
| `min`/`max` | Minimum/maximum value | Detecting extreme boundaries and data bugs |
| `p50` | Midpoint of the distribution per chosen quantile rule | Typical latency |
| `p90`/`p95` | Threshold not exceeded by roughly 90%/95% of observations | Evaluating the tail |
| `p99` | Threshold not exceeded by roughly 99% of observations | Monitoring very slow requests |
| `distinct count` | Number of unique keys | Knowing unique users, devices, or orders |

**p95 does not mean every request is faster than p95.** Under the nearest-rank definition, at least 95% of observations in the **measured dataset** do not exceed the chosen threshold. On small sets or sets with many ties, the actual fraction can exceed 95%. Nor does p95 guarantee the probability that a future request completes below that mark.

In **DATA_PROCESSING**, quantile computation is a **grouping and aggregation** step following reading, normalization, contract validation, business filtering, and deduplication. If upstream steps fail, the most accurate quantile algorithm cannot rescue the meaning of the result.

## 2. Even “Exact” Quantiles Require an Explicit Definition

Multiple valid quantile conventions exist. Two systems fed identical data can return different numbers if one uses **nearest-rank** while the other uses **linear interpolation**.

### 2.1. Nearest-Rank on a Finite Set

Given \(n>0\) observations sorted in non-decreasing order:

\[
x_{(1)} \le x_{(2)} \le \cdots \le x_{(n)}
\]

For \(0<p\le 1\), the **nearest-rank** quantile is:

\[
Q_{\mathrm{NR}}(p)=x_{(\lceil pn\rceil)}
\]

If \(p=0\) is allowed, we define \(Q_{\mathrm{NR}}(0)=x_{(1)}\). When \(p=1\), the result is the maximum element.

Example with 20 request completion times in **milliseconds (ms)**:

~~~text
45, 60, 70, 85, 95,
100, 110, 125, 140, 160,
175, 190, 210, 230, 260,
300, 350, 420, 650, 900
~~~

| Quantile | Rank \(\lceil pn\rceil\) | Observation at that rank |
| --- | ---: | ---: |
| p50 | \(\lceil 0.5 \times 20\rceil=10\) | **160 ms** |
| p90 | \(\lceil 0.9 \times 20\rceil=18\) | **420 ms** |
| p95 | \(\lceil 0.95 \times 20\rceil=19\) | **650 ms** |
| p99 | \(\lceil 0.99 \times 20\rceil=20\) | **900 ms** |

With 20 observations, nearest-rank p99 equals the **maximum** value, making it very volatile when one ultra-slow request arrives. Never infer from p99 on 20 events that you have accurately measured the top 1% tail of a large population.

### 2.2. Linear Interpolation

Another common convention (often called **linear interpolation**, matching one standard sample-quantile definition) uses a **zero-based** position:

\[
h=p(n-1),\qquad j=\lfloor h\rfloor,\qquad f=h-j
\]

\[
Q_{\mathrm{linear}}(p)=(1-f)x_{(j+1)}+
f x_{(\min(j+2,n))}
\]

On the same 20 numbers:

- **Interpolated p50:** position 9.5 between the 10th element 160 and 11th element 175, giving **167.5 ms**.
- **Interpolated p90:** position 17.1 between 420 and 650, giving **443 ms**.
- **Interpolated p95:** position 18.05 between 650 and 900, giving **662.5 ms**.

These results are **not wrong** relative to nearest-rank; they answer the question under a **different convention**. Before publishing a p95/p99 SLO or comparing Java, SQL, and dashboards, document the **algorithm, tie handling, boundary values, and empty-data behavior**.

### 2.3. No Quantile Exists for an Empty Group

When `count = 0`, there are no elements to return. Contracts should pick:

- Omit quantile records for empty groups.
- Return `null`/`Optional`/status `NO_DATA`.
- Include `count=0` and never display 0 as a real latency.

**Never treat p95 of an empty group as 0 ms.** Doing so turns missing observations into seemingly great performance.

## 3. From Individual Records to Grouped Quantiles

Operational reports typically want quantiles by `service`, `region`, `endpoint`, `status`, or `time window`.

~~~mermaid
flowchart LR
    A["Event source"] --> B["Decode / normalize"]
    B --> C{"Valid and in scope?"}
    C -->|No| X["Quarantine / out-of-scope"]
    C -->|Yes| D["Dedup by requestId"]
    D --> E["Group by service + window"]
    E --> F["Exact sort or sketch / histogram"]
    F --> G["p50/p95/p99 + count + error metadata"]
    G --> H["Sink / dashboard"]
~~~

Example latency event:

~~~text
requestId=R-118
service=CHECKOUT
latencyMs=650
eventTime=2026-11-01T10:04:35Z
receivedAt=2026-11-01T10:04:37Z
~~~

### 3.1. Data Contract Points to Specify

| Concern | Design question |
| --- | --- |
| **Measurement unit** | Milliseconds, microseconds, or nanoseconds? Where does unit conversion occur? |
| **Observation set** | Include all requests, only successful ones, or errors/timeouts too? |
| **Deduplication key** | Does replaying the same `requestId` add another observation? |
| **Time** | Group by event time or processing time? Which period? |
| **Grouping** | Group by endpoint, service, channel, or status? |
| **Minimum sample count** | Should a group with 1–5 observations publish p99? |
| **Anomalous values** | How are `latencyMs < 0`, non-finite, huge values, or missing fields handled? |
| **Quantile formula** | Nearest-rank, interpolation, or another rule? |
| **Accuracy** | Rank error, value error, or what confidence level? |

In production, always publish **`count` alongside every quantile**. Comparing p99 from a 20-observation group against p99 from a 2,000,000-observation group without checking sample size invites wrong conclusions.

### 3.2. Do Not Average p95 Values

Suppose branch A has p95 = 100 ms and branch B has p95 = 900 ms. You cannot compute system-wide p95 as `(100+900)/2`, because:

- The two branches may have **different observation counts**.
- Quantiles are not linearly additive like `sum` and `count`.
- Distribution shape (especially the tail) cannot be reconstructed from a single p95 number.

To compute an overall quantile, **merge raw observations or properly mergeable summary state**, such as histograms with matching bucket boundaries or library-supported mergeable sketches. For averages, merge `(sum,count)` then divide; for quantiles, averaging `p95_A` and `p95_B` is **wrong**.

## 4. Options for Computing Quantiles

| Method | State / memory | Accuracy | Mergeability | Best suited when |
| --- | --- | --- | --- | --- |
| **Full sort** | \(O(n)\) to store values; sort usually \(O(n\log n)\) | Exact per chosen definition | Combine raw data or external merge | Small/medium batches needing exact values |
| **Single-rank selection** | Works on bounded sets; complexity varies by algorithm | Exact per rank definition | No compact summary for direct merging | Only a few quantiles needed in batch |
| **Fixed-bucket histogram** | \(O(B)\) counters for \(B\) buckets | Can bound **value interval** by bucket width | Add matching bucket counters under same config | Data has known domain/units |
| **GK summary** | Compact relative to raw set, depends on \(\varepsilon\) and \(n\) | Bounded **rank** error per algorithm | Merging requires careful design/implementation | Streaming needing principled rank bounds |
| **KLL sketch** | Compact state, tunable by config | **Probabilistic rank** error | Many libraries support merging when compatible | Large-scale streaming and distributed systems |
| **t-digest** | Centroid state, config-dependent | Often strong tail accuracy; guarantees depend on library/algorithm | Merging supported across implementations | p95/p99 with practical performance needs |
| **DDSketch / log histogram** | Depends on range and relative accuracy | Designed for **relative value** error within supported range | Merges when mapping/config match | Positive metrics spanning orders of magnitude |
| **Sampling** | \(O(k)\) for sample size \(k\) | Carries **statistical error** depending on sampling method | Must merge samples methodically | Exploration/estimation without keeping all data |

This is a **directional guide**. Exact error bounds, memory footprint, merge behavior, and formal guarantees of any sketch must be checked against the **specific library version**. Algorithm names alone do not guarantee identical bounds across every implementation.

### 4.1. Why No Single Algorithm Fits Everything?

- When records are few and exactness is required, sorting is simplest, clearest, and easiest to audit.
- When values fall within a **reliably bounded domain** and absolute error is acceptable, fixed-boundary histograms let you publish an **explicit error interval**.
- When the domain is very wide, unknown upfront, or many groups/windows exist, linear-width histograms do not scale; use logarithmic buckets or quantile sketches.
- When users care about p99, a sketch with tight rank error may still suffer **large value error** if the tail jumps steeply between adjacent ranks.
- When needing unique entity counts, that is a **distinct count** problem—use HyperLogLog or similar structures, not quantile algorithms.

## 5. Error Must Be Disclosed on the **Right Quantity**

Saying “p95 is accurate within 1%” **is ambiguous**. One percent of what?

### 5.1. Rank Error

For p95, the ideal rank is around \(0.95n\). A sketch may guarantee (per its definition and preconditions) that:

\[
\left|\operatorname{rank}(\widehat{Q}_{0.95})
       - \lceil 0.95n\rceil\right|
\le \varepsilon n
\]

For example, \(n=100000\), \(\varepsilon=0.01\): rank tolerance is roughly **1,000 positions**. The returned value may correspond to a rank between 94% and 96%, depending on rank definitions and ties.

**Key insight:** a 1% rank error **does not mean** a 200 ms p95 is guaranteed within 2 ms. If adjacent ranks in the tail jump from 200 to 2,000 ms, a tiny rank error can still yield a **huge value error**.

### 5.2. Absolute Value Error

Given true target \(Q\) and estimate \(\widehat{Q}\):

\[
E_{\mathrm{abs}}=|\widehat{Q}-Q|
\]

For instance, exact nearest-rank quantile 650 ms vs. estimate 649.5 ms gives an absolute error of **0.5 ms**.

When business says “p95 must be accurate within ±50 ms”, that is a **value error constraint**, not a rank error constraint.

### 5.3. Relative Value Error

For \(Q\ne0\):

\[
E_{\mathrm{rel}}=\frac{|\widehat{Q}-Q|}{|Q|}
\]

Relative error makes sense only once **value domain and zero/negative handling** are defined. For positive latencies spanning microseconds to minutes, logarithmic buckets or DDSketch can outperform linear buckets, provided you verify the **implementation's exact configuration and guarantees**.

### 5.4. Deterministic vs. Probabilistic Guarantees

| Disclosure form | Example phrasing | Must also state |
| --- | --- | --- |
| **Deterministic bucket** | “True nearest-rank value of the dataset lies inside the published bucket” | Data domain, bucket bounds, estimate convention |
| **Deterministic rank** | “Rank error does not exceed \(\varepsilon n\)” | Algorithm, assumptions, rank & tie rules |
| **Probabilistic rank** | “Rank error ≤ \(\varepsilon n\) with probability at least \(1-\delta\)” | Confidence level and sketch configuration |
| **Relative value** | “Max value error \(\alpha\) over supported domain” | Positive domain, mapping, overflow/zero handling |
| **Sampling error** | “Confidence interval per specific sampling design” | Sampling mechanism, independence assumptions, sample size |

Never translate “**±1% rank error**” into “**±1% latency error**” in user-facing documentation.

## 6. Fixed Histograms Can Publish a True Value Interval

Suppose all valid latencies are **integer ms from 0 to 999**. Divide into **10 buckets**, each 100 ms wide:

~~~text
[0,99], [100,199], [200,299], ... , [900,999]
~~~

On each valid measurement, simply increment the matching bucket's counter. To query a nearest-rank quantile, locate the first bucket whose **cumulative count** reaches rank \(\lceil pn\rceil\).

~~~mermaid
flowchart TD
    A["Integer latency in [0,1000)"] --> B["Bucket = latency / 100"]
    B --> C["Increment bucket count"]
    C --> D["Accumulate counts in ascending bucket order"]
    D --> E["Find bucket containing rank ceil(p*n)"]
    E --> F["Return interval + midpoint + count"]
~~~

### 6.1. Bucket Counts on the 20 Observations

Using the CHECKOUT set from Section 2:

| Bucket (ms) | Observations | Cumulative |
| --- | ---: | ---: |
| 0–99 | 5 | 5 |
| 100–199 | 7 | 12 |
| 200–299 | 3 | 15 |
| 300–399 | 2 | 17 |
| 400–499 | 1 | 18 |
| 500–599 | 0 | 18 |
| 600–699 | 1 | 19 |
| 700–799 | 0 | 19 |
| 800–899 | 0 | 19 |
| 900–999 | 1 | 20 |
| **Total** | **20** | **20** |

Results:

| Quantile | Rank | Bucket containing result | Exact nearest-rank | Bucket midpoint |
| --- | ---: | --- | ---: | ---: |
| p50 | 10 | [100,199] | 160 ms | 149.5 ms |
| p90 | 18 | [400,499] | 420 ms | 449.5 ms |
| p95 | 19 | [600,699] | 650 ms | 649.5 ms |
| p99 | 20 | [900,999] | 900 ms | 949.5 ms |

### 6.2. Proving the Histogram Guarantee

Because buckets have ascending boundaries and every observation is counted once, the element at the nearest-rank position **must lie inside the located bucket**.

For **integer** observations, a bucket from \(a\) to \(a+99\) (inclusive) using the midpoint estimate:

\[
\widehat{Q}=\frac{a+(a+99)}{2}=a+49.5
\]

Since \(Q \in [a,a+99]\), we have:

\[
|\widehat{Q}-Q| \le 49.5\text{ ms}
\]

This is a **deterministic value guarantee** for the **nearest-rank quantile of the counted dataset itself**, requiring no distributional assumptions or minimum sample size. It **does not guarantee** the true quantile of an unobserved population, does not guarantee linearly interpolated quantiles fall in the same bucket, and cannot fix missing, duplicate, or wrong-unit inputs.

**Critical boundary:** if negative observations or values \(\ge1000\) ms are silently clamped into edge buckets, this guarantee breaks for the original data. You must **reject/quarantine**, widen the domain with a version bump, or define an explicit overflow bucket (in which case absolute error is unbounded unless an upper bound is known).

### 6.3. State Cost and Mergeability

A 10-bucket histogram holds **10 counters** rather than 20 or 20 million measurements:

- Update cost per observation: \(O(1)\) after computing bucket index.
- Counter memory: \(O(B)\) for \(B\) buckets, excluding metadata, keys, windows, and backend overhead.
- Querying one quantile via cumulative scan: \(O(B)\).
- Merging two histograms with **identical bucket boundaries and contracts**: sum matching counters, \(O(B)\).

**Never merge two histograms with different bucket boundaries by blindly adding bucket 0 of one to bucket 0 of the other.** Changing bucket widths or origins requires controlled remapping, recomputing from raw data, or treating them as distinct metric versions.

## 7. Java 17: Exact Quantiles and Histogram with Disclosed Error

Example using two service groups:

- `CHECKOUT`: the 20 observations from Section 2.
- `SEARCH`: 5 observations: `20, 35, 40, 75, 100` ms.

The code uses **Collections** for sorting, **Stream API** for grouping, and two histograms representing two partitions to demonstrate **proper merging**. Final checks verify that exact nearest-rank quantiles fall within the approximate intervals.

### 7.1. Complete Program

Save as **QuantileErrorDemo.java** and run on **Java 17 or newer**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class QuantileErrorDemo {
    record Measurement(String service, long latencyMs) {}

    record BucketEstimate(
        long lowerInclusive,
        long upperInclusive,
        double midpointMs
    ) {}

    // p in [0,1]; p=0 returns the smallest element by convention.
    // BigDecimal avoids rounding errors in p*n when n is very large.
    static long targetRank(long n, double p) {
        if (n <= 0) {
            throw new IllegalArgumentException("NO_DATA");
        }
        if (!Double.isFinite(p) || p < 0.0 || p > 1.0) {
            throw new IllegalArgumentException("INVALID_QUANTILE");
        }
        if (p == 0.0) return 1L;
        return BigDecimal.valueOf(p)
            .multiply(BigDecimal.valueOf(n))
            .setScale(0, RoundingMode.CEILING)
            .longValueExact();
    }

    // Exact nearest-rank quantile over the same value set.
    static long exactNearestRank(List<Long> values, double p) {
        List<Long> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int index = Math.toIntExact(targetRank(sorted.size(), p) - 1);
        return sorted.get(index);
    }

    // Supported domain: integer ms from 0 to 999.
    static final class Histogram {
        static final long MIN = 0;
        static final long MAX_EXCLUSIVE = 1_000;
        static final long WIDTH = 100;
        private final long[] counts = new long[10];
        private long total;

        void add(long latencyMs) {
            if (latencyMs < MIN || latencyMs >= MAX_EXCLUSIVE) {
                throw new IllegalArgumentException(
                    "LATENCY_OUT_OF_SUPPORTED_RANGE");
            }
            int bucket = (int) ((latencyMs - MIN) / WIDTH);
            counts[bucket] = Math.addExact(counts[bucket], 1L);
            total = Math.addExact(total, 1L);
        }

        // Merge with a histogram sharing the same version and bucket bounds.
        void mergeFrom(Histogram other) {
            Objects.requireNonNull(other);
            if (other == this) {
                throw new IllegalArgumentException("SELF_MERGE");
            }
            for (int i = 0; i < counts.length; i++) {
                counts[i] = Math.addExact(counts[i], other.counts[i]);
            }
            total = Math.addExact(total, other.total);
        }

        long count() { return total; }

        BucketEstimate quantile(double p) {
            long rank = targetRank(total, p);
            long cumulative = 0L;
            for (int i = 0; i < counts.length; i++) {
                cumulative = Math.addExact(cumulative, counts[i]);
                if (cumulative >= rank) {
                    long low = MIN + i * WIDTH;
                    long high = low + WIDTH - 1L;
                    return new BucketEstimate(
                        low, high, (low + high) / 2.0
                    );
                }
            }
            throw new IllegalStateException("HISTOGRAM_INCONSISTENT");
        }
    }

    public static void main(String[] args) {
        List<Long> checkout = List.of(
            45L, 60L, 70L, 85L, 95L,
            100L, 110L, 125L, 140L, 160L,
            175L, 190L, 210L, 230L, 260L,
            300L, 350L, 420L, 650L, 900L
        );
        List<Long> search = List.of(
            20L, 35L, 40L, 75L, 100L
        );

        // Group by service; source validation and dedup assumed complete.
        List<Measurement> input = Stream.concat(
            checkout.stream().map(v ->
                new Measurement("CHECKOUT", v)),
            search.stream().map(v ->
                new Measurement("SEARCH", v))
        ).toList();

        Map<String, List<Long>> byService = input.stream()
            .collect(Collectors.groupingBy(
                Measurement::service,
                TreeMap::new,
                Collectors.mapping(
                    Measurement::latencyMs,
                    Collectors.toList()
                )
            ));

        double[] quantiles = {0.50, 0.95, 0.99};

        for (var entry : byService.entrySet()) {
            String service = entry.getKey();
            List<Long> values = entry.getValue();

            // Simulate 2 partitions sharing schema and bucket config.
            Histogram partitionA = new Histogram();
            Histogram partitionB = new Histogram();
            for (int i = 0; i < values.size(); i++) {
                if (i % 2 == 0) partitionA.add(values.get(i));
                else partitionB.add(values.get(i));
            }
            partitionA.mergeFrom(partitionB);

            if (partitionA.count() != values.size()) {
                throw new IllegalStateException("COUNT_MISMATCH");
            }
            System.out.printf(
                Locale.ROOT, "%s count=%d%n",
                service, partitionA.count());

            for (double p : quantiles) {
                long exact = exactNearestRank(values, p);
                BucketEstimate estimate = partitionA.quantile(p);
                if (exact < estimate.lowerInclusive()
                    || exact > estimate.upperInclusive()
                    || Math.abs(estimate.midpointMs() - exact) > 49.5) {
                    throw new IllegalStateException("ERROR_BOUND_FAILED");
                }
                System.out.printf(Locale.ROOT,
                    "p%.0f exact=%dms bucket=[%d,%d]ms"
                    + " midpoint=%.1fms maxError=49.5ms%n",
                    p * 100.0,
                    exact,
                    estimate.lowerInclusive(),
                    estimate.upperInclusive(),
                    estimate.midpointMs());
            }
        }
    }
}
~~~

Run:

~~~bash
javac QuantileErrorDemo.java
java QuantileErrorDemo
~~~

Expected output (under nearest-rank definition, groups sorted by name):

~~~text
CHECKOUT count=20
p50 exact=160ms bucket=[100,199]ms midpoint=149.5ms maxError=49.5ms
p95 exact=650ms bucket=[600,699]ms midpoint=649.5ms maxError=49.5ms
p99 exact=900ms bucket=[900,999]ms midpoint=949.5ms maxError=49.5ms
SEARCH count=5
p50 exact=40ms bucket=[0,99]ms midpoint=49.5ms maxError=49.5ms
p95 exact=100ms bucket=[100,199]ms midpoint=149.5ms maxError=49.5ms
p99 exact=100ms bucket=[100,199]ms midpoint=149.5ms maxError=49.5ms
~~~

### 7.2. Understanding Each Stage

| Component | Role | Guarantee / scope |
| --- | --- | --- |
| `targetRank` | Converts \(p\) to nearest-rank position | Rejects empty groups and invalid \(p\) |
| `exactNearestRank` | Sorts to retrieve exact quantile | Follows nearest-rank over received dataset |
| `Histogram.add` | Checks domain and increments bucket | Never silently clamps values outside `[0,1000)` |
| `Histogram.quantile` | Locates bucket holding target rank | Returns interval and bucket midpoint |
| `mergeFrom` | Sums matching bucket counters | Valid when schema/buckets match and parts are disjoint |
| `groupingBy` | Splits observations by service | Separate histogram and count per service |
| `ERROR_BOUND_FAILED` check | Compares exact value with interval/bound | Demonstrates verifying the ±49.5 ms guarantee |

**Note:** `Math.addExact` detects counter overflow; the sample code refuses to continue with a corrupted count. In production, enforce error handling and publish failure statuses rather than emitting charts with incomplete data.

### 7.3. What Does the Example **Not** Guarantee?

- It does not measure p95 accuracy for **all future live requests**: it compares within the received set only.
- It does not guarantee **linearly interpolated** p95 lies in the same bucket; the bucket proof applies to **nearest-rank**.
- You cannot claim “within ±49.5 ms” if sources supply negative latencies, ≥ 1,000 ms, or wrong units.
- It does not resolve duplicates, late events, or missing records: the example assumes dedicated contracts and stages handle those.
- You cannot merge two histograms if one uses 100 ms buckets and the other uses 50 ms buckets without controlled remapping and re-evaluating error bounds.
- It does not replace real load testing across millions of groups, multiple windows, or large checkpoints.

## 8. Sampling to Estimate Quantiles: Disclose Added Uncertainty

Another option keeps a **random sample** of size \(k\) from a large dataset and computes quantiles on the sample. Errors then stem not only from the quantile calculation, but also from **whether the sample is representative and drawn properly**.

### 8.1. Example Rank-Error Confidence Interval

With \(n\) **independent, identically distributed (i.i.d.)** observations from a stable distribution, the **Dvoretzky–Kiefer–Wolfowitz (DKW)** inequality relates true CDF \(F\) and empirical CDF \(F_n\):

\[
P\left(\sup_x |F_n(x)-F(x)| > \varepsilon\right)
\le 2e^{-2n\varepsilon^2}
\]

At confidence level at least \(1-\alpha\), choose:

\[
\varepsilon=\sqrt{\frac{\ln(2/\alpha)}{2n}}
\]

Suppose \(n=1000\), \(\alpha=0.05\):

\[
\varepsilon\approx
\sqrt{\frac{\ln 40}{2000}}\approx 0.043
\]

That yields a **CDF / cumulative probability** error bound around **4.3 percentage points** at 95% confidence under the stated assumptions. It can construct intervals for population quantiles in **rank/probability space**, yet **does not yield ±x milliseconds** without knowing distribution shape.

**Do not apply this formula mechanically** to systematically ordered logs, strongly correlated data, slow-request-biased samples, or without-replacement reservoir samples from finite populations without accounting for the sampling design. Those cases require bounds tailored to the sampling mechanism and data structure.

### 8.2. Systematic Bias Does Not Vanish with Larger Samples

Suppose you log latency only for **successful** requests, omitting timeouts. Then “success” p99 looks very low while users actually face frequent failures. Raising sample size from 1,000 to 1,000,000 will never cure **observation-frame bias**.

Always distinguish:

1. **Algorithmic approximation error** relative to the received dataset's true quantile.
2. **Sampling error** from observing only a subset of the target population.
3. **Source data bias** from dropped records, excluded timeouts, clock skew, or duplicates.
4. **Distribution drift over time** rendering historical samples unrepresentative.

An honest report distinguishes what is mathematically bounded, what is empirically measured, and what remains a risk.

## 9. Batch, Streaming, and Distributed Architectures

### 9.1. Batch: Exact When Resources Permit

For bounded batches:

1. Lock down the data snapshot, schema, time window, and observation set.
2. Normalize units, validate values, and deduplicate by key.
3. Group by service/endpoint or business key.
4. Use sorting/selection if exact quantiles are needed and resources allow.
5. When RAM is tight, consider **external sort**, histograms, or sketches with suitable error contracts.
6. Publish count, method, and version alongside reasons for dropped records.

For instance, with 10 million observations per group, storing raw `long`s needs tens of MB per group **before** counting `List<Long>`, sort buffers, metadata, group keys, and JVM overhead. Across thousands of groups, state can exceed memory budgets. A 10-bucket fixed histogram needs only 10 counters per group, at the cost of bounded range and resolution.

### 9.2. Streaming: Windows, Watermarks, and State

In streaming, data arrives continuously, so you cannot wait for “the entire stream to end” before computing quantiles. A typical design uses:

~~~mermaid
flowchart LR
    A["Latency events"] --> B["Validate + dedup"]
    B --> C["Assign event-time window"]
    C --> D["Group by service + window"]
    D --> E["Update histogram / sketch state"]
    E --> F["Emit provisional / final by watermark"]
    F --> G["Sink with windowId + version"]
    B -->|Contract violation| Q["Quarantine + count"]
~~~

Questions to answer:

| Concern | Contract item to document |
| --- | --- |
| **Event time** | Which trusted timestamp is used? Timezone and clock skew? |
| **Window** | 5-minute tumbling, 1-minute sliding, or session? Bounds `[start,end)`? |
| **Watermark** | Rule estimating event-time completeness; handling idle partitions? |
| **Allowed lateness** | How long after watermark are late events accepted? |
| **Revision** | Update/upsert past quantiles or emit only final values? |
| **Dedup** | If the same request replays, is it excluded from double-counting in the histogram? |
| **State retention** | How long are sketches/histograms retained before eviction? |
| **Backpressure** | When sink or checkpointing lags, how are sources/queues throttled? |
| **Recovery** | How do state, offsets, windows, and sinks recover consistently? |

**Watermarks do not strictly guarantee all old events have arrived.** A request from window 10:00–10:05 arriving at 10:08 still belongs to that window if the contract uses event time; define policies for already-published results and closed state.

### 9.3. Distributed Processing: Merge State, Never Merge p95

Suppose two workers process **non-overlapping** request sets for the same service/window:

~~~text
Worker A: histogram [count bucket0, bucket1, ..., bucket9]
Worker B: histogram [count bucket0, bucket1, ..., bucket9]
Fan-in:   merged histogram = A.counts + B.counts
          p95 = query merged histogram
~~~

Never do:

~~~text
p95_total = (p95_workerA + p95_workerB) / 2    // WRONG
~~~

Safe merging requires:

- Identical **units, bucket boundaries, schemas, rule versions, and window definitions**.
- Per-partition states representing **non-overlapping** observations without duplicates.
- Overflow-free counter addition and no duplicate merges on retry.
- For mergeable sketches, use the **library-defined merge operator**; never assume compatibility solely from algorithm names.
- When a worker lags, decide whether to emit `INCOMPLETE/PROVISIONAL` or wait for completion.

### 9.4. Trade-Offs Among Latency, Throughput, and Resources

| Option | Benefit | Cost / risk |
| --- | --- | --- |
| Exact sort | Directly verifiable result | RAM, I/O, sort time, and shuffle cost |
| Histogram | O(1) updates, trivial merge | Bounded range; coarse buckets increase value error |
| Rank sketch | Compact memory, handles huge sets | Error tuning, merge testing, recovery setup |
| Sampling | Reduces stored observations | Statistical error, sampling bias |
| Narrower buckets | Tighter value error bound | More buckets and larger state across groups/windows |
| More partitions | Higher throughput when keys distribute evenly | Shuffle, checkpoints, state migration, fan-in overhead |

For systems needing both **early p95** and **more accurate final p95**, you can emit provisional results from histograms/sketches and recompute exactly from raw data on batch completion. Attach distinct **version and accuracy metadata** so dashboards never silently shift statistical definitions.

## 10. Disclosure Contract Template for Approximate Quantiles

When operational decisions rely on approximate quantiles, provide a verifiable contract:

| Field | Illustrative value | Meaning |
| --- | --- | --- |
| `metricName` | `checkout_latency_ms` | Measured quantity |
| `groupKey` | `service=CHECKOUT` | Group scope |
| `window` | `[10:00,10:05) UTC` | Event time interval |
| `aggregationVersion` | `nearest-rank-hist-v1` | Quantile rule and algorithm |
| `inputCount` | `20` | Contributing observations |
| `dedupKey` | `requestId` | Prevents counting a request twice |
| `acceptedDomain` | Integer `[0,1000)` ms | Domain covered by guarantee |
| `bucketWidth` | `100 ms` | Resolution |
| `quantile` | `0.95` | Target quantile |
| `approximation` | `649.5 ms` | Bucket midpoint |
| `guaranteedInterval` | `[600,699] ms` | Interval containing true nearest-rank of counted data |
| `valueErrorBound` | `<= 49.5 ms` | Guaranteed absolute error bound |
| `confidence` | `deterministic-for-observed-data` | Not a sampling confidence interval |
| `status` | `PROVISIONAL` or `FINAL` | Window status |
| `invalidCount` | Tracked separately | Contract-rejected records |
| `watermark` | When streaming | Event-time progress marker |

Example payload passed downstream:

~~~json
{
  "metric": "checkout_latency_ms",
  "service": "CHECKOUT",
  "windowStart": "2026-11-01T10:00:00Z",
  "windowEndExclusive": "2026-11-01T10:05:00Z",
  "method": "nearest-rank-fixed-histogram-v1",
  "count": 20,
  "quantile": 0.95,
  "estimateMs": 649.5,
  "intervalMsInclusive": [600, 699],
  "absoluteErrorBoundMs": 49.5,
  "errorScope": "observed-valid-deduplicated-events",
  "windowStatus": "PROVISIONAL"
}
~~~

This is an **illustrative format**, not a mandatory framework schema. Whenever late events change `count` or a partition remains incomplete, update status/version and emit revisions intentionally.

### 10.1. Approximation Error vs. SLO Thresholds

Suppose a service SLO requires **p95 ≤ 700 ms**. If the histogram returns interval **[600,699]** for nearest-rank p95 on the **received dataset**, then within the committed data scope, sample p95 is **below 700 ms**.

If the histogram returns **[650,749]**, **you cannot determine conclusively** whether sample p95 meets or breaches 700 ms from that interval alone. You need narrower buckets, an exact query, or an **UNCERTAIN** status. Never rely solely on the midpoint to judge an auditable threshold when the error interval straddles it.

Moreover, meeting an SLO on the **received dataset** does not prove all requests passed if logging dropped records or timeouts were excluded.

## 11. Testing and Measurement

### 11.1. Scenarios to Test

| Scenario | Required outcome |
| --- | --- |
| Empty group | `NO_DATA`, never default p95 = 0 |
| Single-element group | Every nearest-rank p in [0,1] equals that value |
| All identical numbers | Nearest-rank equals that number; bucket contains it |
| Boundary values 99 and 100 ms | Land in two adjacent buckets per rule |
| Value 0 ms | Lands in `[0,99]` bucket |
| Value 999 ms | Lands in `[900,999]` bucket |
| Value -1 or 1000 ms | Reports `LATENCY_OUT_OF_SUPPORTED_RANGE` |
| p=0 or p=1 | Min/max per convention |
| Negative p, p>1, or NaN | Reports `INVALID_QUANTILE` |
| Histogram split into 2 partitions and merged | Identical to histogram built from full set |
| Partitions with duplicate data | Deduplicate before merging; never double-count |
| Two histograms with differing configs | Refuse direct merge |
| Replayed request | `count` unchanged after deduplication |
| Late event in same window | Updates count/version per lateness contract |
| Sink timeout after write | Idempotent retry, never double-counts |
| Count exceeds integer limit | Reports overflow instead of corrupting quantiles |
| Bucket width changed | Results carry new `aggregationVersion` |

### 11.2. Validating Error Bounds Against Ground Truth

On small datasets, compute exact sorted results as an **oracle**:

1. Compute nearest-rank from the sorted array.
2. Compute the histogram interval on the **exact same set**.
3. Assert `lower <= exact <= upper`.
4. Assert `|midpoint - exact| <= 49.5 ms`.
5. Test diverse distributions: uniform, right-skewed, bimodal, heavy ties, and single outliers.

**Testing several datasets does not replace the mathematical proof** of a histogram, yet it catches boundary bugs, bucket indexing errors, merge bugs, and nearest-rank mismatches.

### 11.3. Production Observability Metrics

| Metric | Why it matters |
| --- | --- |
| `metric_input_count`, `valid_count`, `invalid_count` | Reconcile observed data volume |
| `duplicate_count` | Prevent request replays from skewing quantiles |
| `per_group_sample_count` | Know whether a group has enough samples to interpret p99 |
| `quantile_algorithm_version`, `bucket_width` | Prevent comparing outputs across differing methods |
| `histogram_out_of_range_count` | Detect domain violations |
| `sketch_size_bytes`, `state_size_bytes` | Track memory budgets |
| `window_pending`, `watermark_lag` | Spot incomplete windows |
| `merge_conflict_count`, `reconciliation_mismatch_count` | Catch missing/duplicate partitions |
| `p95_processing_latency`, `backpressure_events` | Assess algorithmic overhead on the pipeline |
| `late_event_count`, `revision_count` | Explain why published quantiles changed |

## 12. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “p95 has one universal definition.” | Nearest-rank and linear interpolation can yield different values. |
| “p99 on 20 requests is a solid tail estimate.” | Under nearest-rank, it is simply the max; statistical stability is low. |
| “1% rank error means 1% latency error.” | Rank and value are different quantities. |
| “A 100 ms bucket histogram has an error of 100 ms.” | Using midpoint on integers, the bound here is **49.5 ms** for nearest-rank on the same dataset. |
| “Values over 999 can be clamped to 999 with the same bound.” | Clipping alters original data and breaks the guarantee preconditions. |
| “Average two nodes' p95s to get global p95.” | You must merge raw data or compatible statistical state. |
| “Sketches with the same name share identical error guarantees.” | Depends on library version, configuration, algorithm, and documentation. |
| “Sample p95 is in the bucket, so all-request true p95 is too.” | Histogram bounds cover only counted data; sampling/dropped events are separate. |
| “No data means latency equals 0.” | Empty groups must carry `NO_DATA` status. |
| “Watermarks guarantee no more late events.” | Watermarks track time progress, not absolute completeness. |
| “Java Stream API provides streaming state and checkpoints.” | Stream API processes Java collections/streams; unbounded streams need dedicated architecture. |
| “Shrinking state always improves both latency and accuracy.” | There are typically trade-offs among memory, merge cost, accuracy, and resources. |

## 13. Self-Check

### Questions

1. For the 20 observations in Section 2, what is p95 by nearest-rank? What is p95 by linear interpolation?
2. For 5 sorted observations `[20,35,40,75,100]`, what are nearest-rank p50 and p95?
3. A histogram has integer bucket `[200,299]` and returns its midpoint. What is the maximum absolute value error for nearest-rank within this bucket?
4. A sketch guarantees ±1% rank error across 100,000 observations. Does that guarantee ±1% time error?
5. Two workers report p95 values of 100 ms and 900 ms; can you average them to 500 ms for the global p95?
6. If data contains a 1,200 ms latency yet the histogram supports only 0–999, what should you do? Why shouldn't you clamp 1,200 to 999?
7. A 10:00–10:05 histogram is published, and later an event with event time 10:04 arrives at 10:08. Which contract items govern updating it?
8. Why can you guarantee a histogram's deterministic absolute error without assuming a normal distribution?
9. Sampling 1,000 i.i.d. requests from a stable source, roughly what CDF error does DKW give at 95% confidence? Can it translate directly to ±ms?
10. Reported p95 of successful requests looks great while timeouts are spiking. Is the issue quantile algorithm error, sampling error, or observation scope?
11. Why cannot two histograms with 100 ms and 50 ms buckets have their counters summed directly by index?
12. A system stores only each partition's local p95. What information is missing to compute the exact global p95?

### Answer Hints

1. **650 ms** by nearest-rank (rank 19), **662.5 ms** by linear interpolation.
2. **p50 = 40 ms**, **p95 = 100 ms** by nearest-rank.
3. **49.5 ms** for integers, since midpoint is 249.5 ms and the true value lies in `[200,299]`.
4. **No.** 1% rank error is ~1,000 rank positions, not 1% of millisecond values.
5. **No.** Merge raw observations or compatible histograms/sketches, then query p95 on the merged state.
6. **Reject/quarantine or widen the domain and version the config.** Clamping corrupts real boundaries and invalidates error guarantees.
7. **Event time, watermark, allowed lateness, window status, and upsert/revision/final policy.**
8. Because the bucket is selected via **exact rank counting** on the same dataset; that rank must lie inside the bucket bounds without any distributional probability model.
9. Around **0.043 (4.3 percentage points)** in CDF value under the stated assumptions; **cannot** translate directly into ±ms.
10. Primarily **observation bias/scope**, which no quantile algorithm can fix automatically.
11. Because same-indexed buckets cover different value intervals. You need matching configs or controlled remapping/recomputation.
12. You need **distributions/observations or mergeable state** (matching definition and config) plus counts, window scope, dedup, and complete data per contract.

## Remember

- **Quantiles are order statistics** requiring explicit nearest-rank or interpolation definitions, counts, and scopes.
- **Approximations have distinct error types:** rank, absolute value, relative value, or probabilistic confidence. Never rename one type as another.
- **Fixed-bucket histograms** provide an **interval containing the true nearest-rank quantile of the counted dataset**, with maximum value error bounded by bucket width when assumptions hold.
- **Sketches and sampling** scale to massive datasets yet require explicit error contracts, configs, and verification; mergeability is not automatic across implementations.
- **Never compute global quantiles by averaging per-worker quantiles.** Merge raw data or compatible statistical state instead.
- Across **batch, streaming, and distributed processing**, state, windows, watermarks, backpressure, retries, checkpoints, dedup, and reconciliation determine whether approximate results stay trustworthy.

In **DATA_PROCESSING**, choosing how to compute quantiles is not merely CPU or RAM optimization for **grouping/aggregation**. Any metric used to evaluate processing quality must answer clearly: **“Which data is being measured?”, “Under which quantile definition?”, “Which quantity carries the error guarantee?”, and “Which conditions could invalidate that guarantee?”**
