# Approximate Order Statistics and Accuracy–Memory Trade-offs

**Order statistics** answer questions about the k-th smallest element, median, p90, p95, p99, and other quantiles. In the offline model, we retain the entire dataset and sort or run a selection algorithm. Yet on a long, continuous, non-replayable **data stream**, we often lack sufficient RAM to store all n observations.

The lesson **"Approximate Order Statistics and Accuracy–Memory Trade-offs"** belongs to the **Online and Streaming** group of Computer Science Algorithms. It teaches how to solve **approximate quantiles**: measuring error by rank rather than value, managing the two parameters ε (accuracy) and δ (failure probability), applying **Greenwald–Khanna (GK)** and **reservoir sampling**, proving invariants, analyzing memory and CPU, comparing with KLL/t-digest, handling duplicates, rare tail data, and situations outside the insert-only model.

The standalone Java 17+ code at the end implements an **adjacent-compression GK-style summary** and a **reservoir sample**, alongside an independent exact oracle verifying rank error. It has passed **9,841 exhaustive streams**, **1,000 seeded streams**, and two **n=10,000** stress cases.

## 1. Formulating Order Statistics and Quantiles

Order n observations in non-decreasing sequence:

~~~text
x_(1) <= x_(2) <= ... <= x_(n).
~~~

The r-th order statistic is x_(r), for r from 1 to n. Multiple median/quantile definitions exist in statistics; this lesson uses **nearest-rank**:

~~~text
r(q) = max(1, ceil(q*n)), 0<=q<=1.
Q(q) = x_(r(q)) when n>=1.
~~~

For sorted `[0,1,2,3,4,5,6,7,8,9]`, n=10, p50 corresponds to rank 5, returning **4**. Do not confuse this with an averaged two-middle-points median of 4.5. When n=0, quantiles are undefined; the lesson's API throws an error when querying an empty sequence.

p99 is a value such that at least 99% of observations are no larger than it under the chosen convention. A quantile is fundamentally a **value by position in sorted order**, not a mean or sum.

## 2. Why Approximate in Streaming?

If n values sit in RAM, sorting takes O(n log n), after which many quantiles answer fast. Quickselect can find one order statistic in O(n) average time yet also requires random access to the data.

In the streaming model, data passes by once:

~~~text
add(x1)
add(x2)
...
add(xn)
query(0.50)
query(0.95)
query(0.99)
~~~

We want **memory with little dependence on n**, fast updates, and support for multiple queries. Over arbitrary value domains and arrival orders, exact single-pass streaming median generally forces retaining large information scaling with n in the worst case. A summarizing **sketch** trades memory cost for a **controlled error**.

This is an algorithmic trade-off, distinct from lowering floating-point data type precision; values kept inside a sketch can still be exact `long` integers.

## 3. Rank Error Is Not Value Error

With target rank `r=ceil(qn)` and `ε>0`, a rank error of `εn` allows returning an element whose position lies in:

~~~text
[r-ceil(epsilon*n), r+ceil(epsilon*n)]
after clamping to [1,n].
~~~

For example, n=1000 and ε=0.01 gives a rank budget of roughly ±10 **positions**, not 1% value error. An element differing by just 1 rank from the target can still differ hugely in value if data contains outliers or gaps in the distribution.

For instance, a sequence of nearly 100 tiny values and one final value **10^12**: ranks n−1 and n are adjacent yet differ astronomically in value. Never claim ε=0.01 implies relative or absolute value error under 1%.

## 4. Duplicate Values Correspond to Rank Intervals

When multiple observations are equal, a **single value v can span multiple positions**. Define:

~~~text
L(v)=1+count(x_i<v).
U(v)=count(x_i<=v).
Valid rank interval of v: [L(v),U(v)].
~~~

For example, `[1,2,2,2,2,8,10]` has value 2 spanning ranks 2 through 5. At target r=4, v=2 is an exact quantile even though `count(x≤2)=5`.

Therefore an approximate-rank test suite must check whether `[L(v),U(v)]` **intersects** the allowed window around r. Using only `U(v)` as a single rank could falsely FAIL a completely valid answer.

## 5. CDF and Two Query Types

Empirical CDF:

~~~text
F_n(v)=count(x_i<=v)/n.
~~~

**Rank/CDF query** takes v and asks for the fraction or count of observations ≤v. **Quantile query** takes q and asks for a value at the position corresponding to q. These two directions are related yet distinct; not every sketch supports both APIs with identical guarantees.

If an application computes p50, p90, and p99 together, an all-quantile sketch can serve all three queries without storing three separate datasets.

## 6. Two Types of Guarantees: ε and δ

A **deterministic** summary can guarantee on every valid stream that returned rank lies within ±εn. A **randomized** summary additionally has a failure probability δ:

~~~text
Deterministic: rank_error <= epsilon*n
               on all valid inputs.

Randomized: P(rank_error > epsilon*n)
            <= delta.
~~~

When using a randomized method, state whether the guarantee is for one fixed q or simultaneously across many q, the sampling assumptions, and that probability is over internal randomness. Actual deviation may be smaller than the bound, yet never take a single error-free random test run to claim failure probability 0.

## 7. Reservoir Sampling Retains k Samples

Algorithm R reservoir sampling maintains a sample of at most k observations from a stream **without knowing n upfront**. After seeing n≥k positions, every observation has equal probability k/n of being in the sample.

~~~text
seen=0
sample=[]
for each arriving value x:
    seen++
    if sample.size < k:
        sample.add(x)
    else:
        j = random integer uniform in [0,seen-1]
        if j<k:
            sample[j]=x
~~~

When n≤k, the sample holds all n observations and sample quantiles are exact. When n>k, memory is **O(k)**. To query, sort a **copy** of the k-value sample and pick nearest-rank. The answer carries random sampling error, not a deterministic per-run guarantee.

## 8. Proof That Reservoir Picks Each Observation Uniformly

For n>k, the new observation at position n is kept if j falls in `[0,k−1]`, probability k/n. An old observation had probability k/(n−1) of being kept at step n−1; if kept, it is replaced only if j lands on its exact slot, probability 1/n.

~~~text
P(old point remains kept)
 = (k/(n-1)) * (1-1/n)
 = k/n.
~~~

Hence every **occurrence position** is sampled uniformly, even when multiple positions hold identical values. This is a proof, not an unverifiable random trick.

Java 17 supports `Random.nextLong(bound)` to draw j for `long seen`. Cast j to `int` only after `j<k`, since Java lists are `int`-indexed. Never cast n to `int` before sampling if the stream may exceed 2^31 observations.

## 9. Relationship Between k and Confidence

Let `F_sample(v)` be the fraction of sampled items ≤v. For a fixed threshold on a finite population, uniform sampling **without replacement** obeys a Hoeffding-type concentration bound:

~~~text
P(|F_sample(v)-F_n(v)|>eta)
    <= 2*exp(-2*k*eta^2).
~~~

There are at most n distinct thresholds at observed values; applying the union bound gives:

~~~text
P(sup_v |F_sample(v)-F_n(v)|>eta)
    <= 2*n*exp(-2*k*eta^2).
~~~

A conservative sufficient condition to keep that probability at most δ is:

~~~text
k >= ln(2*n/delta)/(2*eta^2).
~~~

Stronger theorems can yield tighter bounds with less dependence on n, yet this derivation shows the essence: halving error η demands roughly **four times as many samples** for the same guarantee.

Quantiles from a sample CDF also suffer discretization steps of 1/k. Thus interpret rank error near **(eta+1/k)n** on the good CDF event, never equating a CDF deviation with quantile value difference.

## 10. p99 and Rare Tail Data

If only 1% of n=10,000 observations lie in the highest tail, drawing a reservoir of size k=4 misses the entire tail with probability:

~~~text
C(9900,4)/C(10000,4)
    ≈ (0.99)^4
    ≈ 0.9606.
~~~

Nearly 96% of 4-element samples miss the top 1% tail completely. Hence a tiny reservoir is unreliable for p99 even when its median looks good. For p99.9, rank precision demands are even stricter.

A sketch with ±1% n rank error can also swing anywhere from p98 to p100 when querying p99; p100's value can tower over p99. Choose ε based on **tolerable deviation**, not merely because "1%" sounds nice.

## 11. Greenwald–Khanna and (v,g,delta) Entries

**Greenwald–Khanna (GK)**-style summaries maintain entries in non-decreasing value order:

~~~text
(v_i, g_i, delta_i)
~~~

where v_i is an observed value; g_i is the minimum lower-rank increment from the preceding entry; delta_i is additional uncertainty in upper-rank.

From the entries:

~~~text
r_min(v_i)=sum_(j<=i) g_j.
r_max(v_i)=r_min(v_i)+delta_i.
~~~

By tracking **rank intervals** instead of every observation, the sketch can delete intermediate checkpoints without losing all ordering information.

The code includes a `GK` class using `(v,g,delta)` entries, ordered insertion, adjacent compression, and rank queries. This is a **GK-style demo**, not a full production GK implementing band-based compression policies.

## 12. Inserting and Compressing Entries

When x arrives, increment n, find `upper_bound` position in the entry list, and insert `(x,1,delta)`. If the new x lands at the start or end, `delta=0`. If in the middle, the code uses:

~~~text
delta=max(0,floor(2*epsilon*n)-1).
~~~

To compress two adjacent entries `A=(v_i,g_i,delta_i)` and `B=(v_next,g_next,delta_next)`, the Java code drops A only if:

~~~text
g_i+g_next+delta_next
    <= floor(2*epsilon*n).
~~~

Then it merges `g_i` into `g_next` while keeping `delta_next`; **`sum(g_i)` still equals n**. To preserve exact minimum and maximum, the code never deletes the first or last entry.

This mechanism shows how memory drops by accepting **rank uncertainty**. Never drop an arbitrary entry or alter delta without preserving invariants; bad compression yields wrong answers even when all stored values came from the original data.

## 13. Querying GK with Rank Bounds

For q∈[0,1], target rank is `max(1,ceil(qn))`, and `tolerance=εn`. While scanning entries, sum g to compute `r_min`, and `r_max=r_min+delta`.

The code tracks the previous entry. When the current entry satisfies:

~~~text
r_max(current) > target+epsilon*n
~~~

return `previous.value`. If no entry exceeds the threshold, return the last entry. For q=0 or q=1, return minimum/maximum directly.

Intuition: the previous entry's upper-rank did not exceed the upper bound, and the gap between the current entry's upper-rank and previous entry's lower-rank is controlled by the ~2εn budget, keeping the previous entry near target. For tiny n, no compression occurs yet and the summary remains exact.

The oracle checks ranks within **±ceil(εn)** and accounts for intervals when values duplicate. Do not force GK to return a single exact value when another value satisfies the rank contract.

## 14. Standard GK Memory Bound and Code Limits

With a full band-compression policy, standard GK theory can achieve an entry count of:

~~~text
O((1/epsilon)*log(epsilon*n+1)).
~~~

This bound holds **for GK with a proved compression policy**, not automatically for any `ArrayList`-based compression variant.

The demo uses an `ArrayList`, inserting in the middle and compressing on every `add`; it prioritizes **readability and testability**. In a Java run with n=10,000, ε=0.01, the results were:

~~~text
Ascending sequence 0..9999: 69 entries.
Constant sequence 7 repeated 10000 times: 69 entries.
~~~

The number 69 is **empirical** on those two specific streams; never treat it as a general memory bound for all n=10,000 streams. If hard heap bounds are required, use a vetted GK/KLL library and measure on real workloads.

## 15. Update and Query Costs

With s retained entries:

| Operation | Time in demo | Memory |
| --- | --- | --- |
| GK find insertion spot | O(log s) comparisons | O(1) |
| GK `ArrayList` insert | O(s) worst case | O(s) storing entries |
| GK `compress` | Up to O(s²) due to repeated `ArrayList.remove` | O(s) |
| GK `quantile` | O(s) entry scan | O(1) auxiliary |
| Reservoir `add` | O(1) expected | O(k) |
| Reservoir `sampleQuantile` | O(k log k) to copy/sort | O(k) auxiliary |
| Exact sort | O(n log n) | O(n) |

Do not claim `GK.add` in **this code** is O(log s) merely because it uses binary search. `ArrayList.add/remove` shifts elements. Optimized implementations use different structures/compression schedules to raise throughput.

Reservoir holds fixed k values, whereas GK's s entries vary with n, ε, and stream distribution. Actual memory usage must be measured in **heap bytes**, not just tuple counts: `Entry` objects, `ArrayList` references, and boxed `Long`s carry overhead.

## 16. Other Sketches: KLL and t-digest

KLL is a family of quantile sketches using randomized compactors with sound statistical guarantees when implemented properly; widely used for multi-quantile queries and some mergeable designs.

t-digest clusters centroids representing groups of values, often delivering strong empirical accuracy at the tails, yet its quality and worst-case guarantees depend on implementation and input assumptions. Never attach a GK-style deterministic bound to t-digest.

When choosing a structure, evaluate all requirements: rank-error vs. value-error, deterministic vs. probabilistic, query count, ingest throughput, memory, multi-shard merging, timestamps, and deletions. **Algorithm names** never substitute for error specifications and proofs.

## 17. Java Run Example with 10 Observations

Input stream:

~~~text
7,1,9,3,5,2,8,4,6,0.
~~~

Sorted for oracle:

~~~text
0,1,2,3,4,5,6,7,8,9.
~~~

Choose ε=0.10, reservoir capacity=4, seed=494. The program records GK holding 6 entries and reservoir holding 4 samples.

| q | Target rank | Exact | GK-style | Reservoir |
| ---: | ---: | ---: | ---: | ---: |
| 0.25 | 3 | 2 | 3 | 5 |
| 0.50 | 5 | 4 | 5 | 6 |
| 0.75 | 8 | 7 | 7 | 7 |

Because εn=1, GK returning 3 at q25 (rank 4 vs. target 3) and 5 at q50 (rank 6 vs. target 5) both **pass the rank-error contract**. Never flag them as errors merely for differing from exact values.

Reservoir q25 returns 5 (rank 6), three positions off; k=4 carries no deterministic ±1 rank guarantee. This nicely contrasts the two contracts.

## 18. Building an Oracle That Handles Duplicates Properly

The lesson's test suite keeps a full `List<Long>` **for testing only**, never in the main sketch. Given returned `answer`, the oracle computes:

~~~text
less=count(x<answer).
leq=count(x<=answer).
actual rank interval=[less+1,leq].

target=max(1,ceil(q*n)).
budget=ceil(epsilon*n).

PASS if the two intervals:
[less+1,leq] and
[target-budget,target+budget]
intersect.
~~~

It also verifies `answer` actually appeared in the input and GK entries satisfy `g>0`, `delta>=0`, non-decreasing v order, and `sum(g)=n`.

A test checking only `answer==exactQuantile` accidentally turns an approximate problem into an exact one. Checking only `count(x≤answer)` breaks when duplicates exist.

## 19. Exhaustive Testing of 9,841 Streams

The program generates every sequence over `{-1,0,1}` of lengths L from 0 to 8. Total:

~~~text
sum_(L=0)^8 3^L
    = (3^9-1)/2
    = 9841.
~~~

Each stream is tested at **four ε levels**: 0.05, 0.10, 0.20, 0.35. For non-empty streams, tests query every rank in 1..n plus q=0, 0.01, 0.25, 0.5, 0.75, 0.99, 1. Entry invariants are verified on every `add`.

Data covers duplicates, ascending/descending, reversed orders, all-equal, near min/max, and empty streams. Observed Java result: **9,841 streams PASS** across all tested ε levels.

## 20. Random Tests and 10,000-Observation Stress Cases

A second suite uses `Random(4942026L)` to generate **1,000 streams** of length 0..160, cycling across patterns:

- Ascending.
- Descending.
- Heavy duplicates in a tiny domain.
- Random `long` integers.
- Moderate-range integers.

Every stream is verified against the rank-window oracle. Result: **1,000 PASS**.

Two 10,000-observation streams test ascending 0..9999 and constant 7 repeated 10,000 times. With ε=0.01, each summary retains **69 entries** in the run. On the ascending stream, 101 quantiles q=0, 0.01, ..., 1 are queried and verified within the rank window; on the constant stream, q50 must return 7.

These `PASS` results are **observed empirical runs**, not a substitute for proofs of worst-case memory or mergeability.

## 21. Error, Bytes, and Picking Practical Epsilon

With 5,000,000 observations and max tolerable rank error 5,000, choose ε≤0.001. With max 500, choose ε≤0.0001.

~~~text
epsilon = rank_budget / expected_N.
5000 / 5000000 = 0.001.
500 / 5000000 = 0.0001.
~~~

Also choose δ when using randomized methods. Then measure memory in **actual bytes**, per-add CPU, and query latency. A summary holding 100 Java entries uses more than 100×8 bytes due to metadata and allocation overhead.

When using p99 for SLAs, inspect the **value spread** across a 500- or 5,000-rank shift in the tail region, not just the raw ε number.

## 22. Sliding Windows, Weighted Data, and Merging Sketches

The demo classes are **insert-only**. They have no `delete`, `update`, timestamps, sliding-window queries, or `merge`.

For p99 over the last 10 minutes, a full-history reservoir is the wrong model because it does not prioritize recent data. For GK, you cannot concatenate and sort two compressed entry lists and assume invariants survive; a proved merge algorithm is required.

For weighted quantiles where each observation carries weight w, ranks must be defined by **cumulative weight** instead of element count. The code accepts `long value` with unit weight 1 per observation and does not solve weighted quantiles.

Choose technology matching the real stream: append-only, sliding window, deletions/updates, or distributed multi-machine streams.

## 23. Edge Cases and Arithmetic

GK and Reservoir validate epsilon/capacity. GK rejects `epsilon≤0`, `epsilon≥0.5`, and `NaN`/`Infinity`; reservoir rejects `k≤0`. Query q must be finite in `[0,1]`. Empty input cannot answer quantiles.

Positive/negative `long`s and 64-bit extremes are compared directly, avoiding `a-b` subtraction which can overflow. Counter n is `long`; the code refuses incrementing past `Long.MAX_VALUE`.

When n exceeds 2^53, computing `q*n` in `double` can lose low-order unit ranks; production code for colossal streams must guard rank arithmetic accurately rather than assuming the Java demo handles arbitrary `long` n safely. For `double` data with `NaN`, explicit ordering conventions are also needed; the demo uses `long` to avoid this.

## 24. Complete Java 17+

Save as **StreamingOrderStatistics.java**. `GK.add` inserts and compresses entries; `GK.quantile` returns approximate quantiles; `Reservoir.add` samples in one pass; `Reservoir.sampleQuantile` copy-sorts the sample. `exactQuantile` and `assertRankWindow` form the independent test oracle, **never part of sketch execution**.

~~~java
import java.util.*;

public final class StreamingOrderStatistics {
    private StreamingOrderStatistics() {}

    public static final class GK {
        private static final class Entry {
            final long value;
            long g;
            final long delta;
            Entry(long value, long g, long delta) {
                this.value = value; this.g = g; this.delta = delta;
            }
        }

        private final double epsilon;
        private final ArrayList<Entry> entries = new ArrayList<>();
        private long count;

        public GK(double epsilon) {
            if (!(epsilon > 0 && epsilon < 0.5)
                    || !Double.isFinite(epsilon)) {
                throw new IllegalArgumentException("epsilon must be in (0,0.5)");
            }
            this.epsilon = epsilon;
        }

        private long threshold() {
            return (long) Math.floor(2.0 * epsilon * count);
        }

        public void add(long value) {
            if (count == Long.MAX_VALUE) {
                throw new IllegalStateException("count overflow");
            }
            count++;
            int left = 0, right = entries.size();
            while (left < right) {
                int middle = (left + right) >>> 1;
                if (entries.get(middle).value <= value) {
                    left = middle + 1;
                } else {
                    right = middle;
                }
            }
            int index = left;
            long delta = (index == 0 || index == entries.size())
                    ? 0 : Math.max(0, threshold() - 1);
            entries.add(index, new Entry(value, 1, delta));
            compress();
        }

        private void compress() {
            long limit = threshold();
            for (int i = entries.size() - 2; i >= 1; i--) {
                Entry a = entries.get(i);
                Entry b = entries.get(i + 1);
                if (a.g + b.g + b.delta <= limit) {
                    b.g += a.g;
                    entries.remove(i);
                }
            }
        }

        public long count() { return count; }
        public int retainedTuples() { return entries.size(); }

        public long quantile(double phi) {
            if (!Double.isFinite(phi) || phi < 0 || phi > 1) {
                throw new IllegalArgumentException("phi must be in [0,1]");
            }
            if (count == 0) throw new IllegalStateException("empty summary");
            if (phi == 0) return entries.get(0).value;
            if (phi == 1) return entries.get(entries.size()-1).value;
            long target = Math.max(1, Math.min(count,
                    (long)Math.ceil(phi*count)));
            double tolerance = epsilon * count;
            long rankMin = 0;
            Entry previous = entries.get(0);
            for (Entry entry : entries) {
                rankMin += entry.g;
                long rankMax = rankMin + entry.delta;
                if (rankMax > target + tolerance) return previous.value;
                previous = entry;
            }
            return entries.get(entries.size()-1).value;
        }

        public void assertInvariants() {
            long total = 0, last = Long.MIN_VALUE;
            for (int i = 0; i < entries.size(); i++) {
                Entry e = entries.get(i);
                if (e.value < last || e.g <= 0 || e.delta < 0) {
                    throw new AssertionError("entry order/count invalid");
                }
                last = e.value;
                total += e.g;
            }
            if (total != count ||
                ((count == 0) != entries.isEmpty())) {
                throw new AssertionError("missing samples");
            }
        }
    }

    public static final class Reservoir {
        private final int capacity;
        private final Random random;
        private final ArrayList<Long> samples = new ArrayList<>();
        private long count;

        public Reservoir(int capacity, long seed) {
            if (capacity <= 0) {
                throw new IllegalArgumentException("capacity must be positive");
            }
            this.capacity = capacity;
            this.random = new Random(seed);
        }

        public void add(long value) {
            if (count == Long.MAX_VALUE) {
                throw new IllegalStateException("count overflow");
            }
            count++;
            if (samples.size() < capacity) {
                samples.add(value);
            } else {
                long j = random.nextLong(count);
                if (j < capacity) samples.set((int)j, value);
            }
        }

        public long count() { return count; }
        public int retainedSamples() { return samples.size(); }
        public List<Long> snapshot() { return List.copyOf(samples); }

        public long sampleQuantile(double phi) {
            if (!Double.isFinite(phi) || phi < 0 || phi > 1) {
                throw new IllegalArgumentException("phi must be in [0,1]");
            }
            if (samples.isEmpty()) {
                throw new IllegalStateException("no samples");
            }
            ArrayList<Long> sorted = new ArrayList<>(samples);
            sorted.sort(Comparator.naturalOrder());
            int rank = Math.max(1,
                    (int)Math.ceil(phi*sorted.size()));
            return sorted.get(rank-1);
        }
    }

    public static long exactQuantile(List<Long> input, double phi) {
        if (input == null || input.isEmpty()
                || !Double.isFinite(phi) || phi < 0 || phi > 1) {
            throw new IllegalArgumentException("invalid query");
        }
        ArrayList<Long> sorted = new ArrayList<>(input);
        sorted.sort(Comparator.naturalOrder());
        int rank = Math.max(1, (int)Math.ceil(phi*sorted.size()));
        return sorted.get(rank-1);
    }

    private static void assertRankWindow(List<Long> input, double phi,
                                         double epsilon, long answer) {
        if (input.isEmpty()) throw new AssertionError("empty input in oracle");
        int n = input.size();
        int target = Math.max(1, (int)Math.ceil(phi*n));
        int less = 0, lessOrEqual = 0;
        for (long x : input) {
            if (x < answer) less++;
            if (x <= answer) lessOrEqual++;
        }
        if (lessOrEqual == 0 || less == n) {
            throw new AssertionError("answer not in data");
        }
        double budget = Math.ceil(epsilon*n);
        if (less + 1 > target+budget || lessOrEqual < target-budget) {
            throw new AssertionError("rank window violation"
                    + " n="+n+" phi="+phi+" target="+target
                    + " answer="+answer+" interval=["
                    + (less+1)+","+lessOrEqual+"] epsilon="+epsilon);
        }
    }

    private static void checkStream(List<Long> input, double eps) {
        GK gk = new GK(eps);
        Reservoir reservoir = new Reservoir(7, 42L);
        for (long x : input) {
            gk.add(x);
            reservoir.add(x);
            gk.assertInvariants();
        }
        if (gk.count() != input.size()
                || reservoir.count() != input.size()
                || reservoir.retainedSamples() != Math.min(7,input.size())) {
            throw new AssertionError("counts disagree");
        }
        if (input.isEmpty()) return;
        for (int rank=1; rank<=input.size(); rank++) {
            double q = rank/(double)input.size();
            assertRankWindow(input, q, eps, gk.quantile(q));
        }
        for (double q : new double[]{0, 0.01, 0.25, 0.5, 0.75, 0.99, 1}) {
            assertRankWindow(input, q, eps, gk.quantile(q));
            long sampled = reservoir.sampleQuantile(q);
            if (!input.contains(sampled)) {
                throw new AssertionError("reservoir returned unseen value");
            }
        }
    }

    private static void expectInvalid(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    public static void verify() {
        int exhaustive = 0;
        double[] epsilons = {0.05, 0.10, 0.20, 0.35};
        for (int length=0; length<=8; length++) {
            int cases=1;
            for (int k=0;k<length;k++)cases*=3;
            for (int mask=0;mask<cases;mask++) {
                int x=mask;
                List<Long> data=new ArrayList<>();
                for (int i=0;i<length;i++) {
                    data.add((long)(x%3-1));
                    x/=3;
                }
                for (double eps:epsilons) checkStream(data,eps);
                exhaustive++;
            }
        }

        Random rng = new Random(4942026L);
        int seeded = 0;
        for (int trial=0;trial<1000;trial++) {
            int len=rng.nextInt(161);
            ArrayList<Long> input=new ArrayList<>();
            for(int i=0;i<len;i++) {
                long value;
                switch(trial%5){
                    case 0 -> value=(long)i*1000-trial;
                    case 1 -> value=(long)(len-i)*1000+trial;
                    case 2 -> value=(long)rng.nextInt(9)-4;
                    case 3 -> value=rng.nextLong();
                    default -> value=(long)rng.nextInt(100000)-50000;
                }
                input.add(value);
            }
            checkStream(input,epsilons[trial%epsilons.length]);
            seeded++;
        }

        GK asc = new GK(0.01);
        GK repeated = new GK(0.01);
        for(int i=0;i<10000;i++) {
            asc.add(i);
            repeated.add(7);
        }
        if(asc.count()!=10000 || repeated.count()!=10000
                || asc.retainedTuples()>=10000
                || repeated.retainedTuples()>=10000
                || asc.quantile(0)!=0 || asc.quantile(1)!=9999
                || repeated.quantile(0.5)!=7) {
            throw new AssertionError("summary size or endpoints wrong");
        }
        ArrayList<Long> exactAsc = new ArrayList<>();
        for(int i=0;i<10000;i++) exactAsc.add((long)i);
        for(int i=0;i<=100;i++) {
            double q=i/100.0;
            assertRankWindow(exactAsc,q,0.01,asc.quantile(q));
        }

        Reservoir res = new Reservoir(3,11);
        for (int i=0;i<10;i++)res.add(i);
        if (res.count()!=10 || res.retainedSamples()!=3 ||
                new HashSet<>(res.snapshot()).size()!=3) {
            throw new AssertionError("reservoir uniqueness/size invalid");
        }

        expectInvalid(() -> new GK(0));
        expectInvalid(() -> new GK(0.5));
        expectInvalid(() -> new GK(Double.NaN));
        expectInvalid(() -> new Reservoir(0, 10));
        expectInvalid(() -> new GK(0.1).quantile(-0.1));
        expectInvalid(() -> new Reservoir(3,5).sampleQuantile(1.5));
        expectInvalid(() -> exactQuantile(List.of(),0.5));
        expectInvalid(() -> exactQuantile(List.of(1L),Double.NaN));

        System.out.println("Exhaustive streams (alphabet -1,0,1): "
                + exhaustive + " PASS");
        System.out.println("Seeded varied streams: " + seeded + " PASS");
        System.out.println("Ascending n=10000 GK tuples: "
                + asc.retainedTuples());
        System.out.println("Constant n=10000 GK tuples: "
                + repeated.retainedTuples());
        System.out.println("Rank windows, reservoir and bad inputs: PASS");
    }

    public static void main(String[] args) {
        long[] values={7,1,9,3,5,2,8,4,6,0};
        GK gk=new GK(0.10);
        Reservoir reservoir=new Reservoir(4,494L);
        ArrayList<Long> full=new ArrayList<>();
        for(long v:values){
            gk.add(v);
            reservoir.add(v);
            full.add(v);
        }
        System.out.println("n="+gk.count()+", GK tuples="+gk.retainedTuples()
                + ", reservoir samples="+reservoir.retainedSamples());
        for(double q:new double[]{0.25,0.5,0.75}){
            System.out.println("q="+q
                    +" exact="+exactQuantile(full,q)
                    +" GK="+gk.quantile(q)
                    +" reservoir="+reservoir.sampleQuantile(q));
        }
        verify();
    }
}
~~~

Compile and run:

~~~bash
javac StreamingOrderStatistics.java
java StreamingOrderStatistics
~~~

**Observed stdout from an actual run:**

~~~text
n=10, GK tuples=6, reservoir samples=4
q=0.25 exact=2 GK=3 reservoir=5
q=0.5 exact=4 GK=5 reservoir=6
q=0.75 exact=7 GK=7 reservoir=7
Exhaustive streams (alphabet -1,0,1): 9841 PASS
Seeded varied streams: 1000 PASS
Ascending n=10000 GK tuples: 69
Constant n=10000 GK tuples: 69
Rank windows, reservoir and bad inputs: PASS
~~~

The `PASS` lines print once the respective checks succeed. `Random` with a fixed seed makes test data and reservoir samples reproducible; changing the seed changes reservoir output without altering sampling theory.

## 25. Common Mistakes

1. Equating rank error with value error.
2. Failing to state nearest-rank vs. interpolated median conventions.
3. Using exact equality to test an approximate algorithm.
4. Ignoring rank intervals `[L,U]` when data has duplicates.
5. Claiming a reservoir has a **deterministic** rank error.
6. Omitting δ when stating probabilistic guarantees.
7. Thinking a fixed seed proves correctness of a randomized sketch.
8. Using tiny k to estimate p99 without checking tail-miss probability.
9. Sorting the sample on every update instead of on query.
10. Calling `nextInt((int)n)` on large-n streams.
11. Using a full-history reservoir instead of a sliding-window sketch.
12. Attributing the standard GK memory bound to demo code lacking the full compression policy.
13. Dropping a GK entry without adding g to the next entry.
14. Forgetting to pin first/last entries while still claiming exact min/max.
15. Confusing O(log s) binary search with O(log s) total insert.
16. Ignoring object overhead when reporting memory bytes.
17. Skipping q=0 / q=1 and empty-data checks.
18. Testing only distinct random data, skipping all-equal and sorted/reversed orders.
19. Merging two GK summaries by concatenating entries without proof.
20. Applying an insert-only sketch to streams with deletes/updates.
21. Omitting `Long.MIN_VALUE`/`Long.MAX_VALUE` extremes in tests.
22. Using `a-b` subtraction to compare `long`s, risking overflow.
23. Not stating target rank and `epsilon*n` budget when reporting error.
24. Forgetting to choose `epsilon` based on application-tolerable deviation.
25. Equating tuple count with actual RAM bytes.
26. Claiming tail-value guarantees for a rank-only sketch.
27. Feeding weighted data into a unit-weight API.
28. Assuming t-digest always carries GK-style deterministic guarantees.
29. Mixing an all-retaining exact test harness with low-memory production sketches.
30. Failing to measure ingest throughput and query latency as entry count grows.

## 26. Practice Exercises

**Exercise 1:** On `0..9`, compute exact p25/p50/p75 using nearest-rank, and compare with GK and reservoir in stdout.

**Exercise 2:** Given `[1,2,2,2,2,8,10]`, compute L(2), U(2), and explain why 2 is exact at target rank 4.

**Exercise 3:** Construct a sequence with an outlier `10^12` and show a single-rank shift can cause huge value error.

**Exercise 4:** Prove reservoir retains each position with probability k/n by induction.

**Exercise 5:** With n=10,000, δ=0.01, η=0.1, use the union bound in Section 9 to find a sufficient k and comment on its conservatism.

**Exercise 6:** With n=5 million and max tolerable rank error 500, choose `epsilon`.

**Exercise 7:** Trace GK's `(v,g,delta)` while adding 10 values, merging only when `g_i+g_next+delta_next≤floor(2εn)`.

**Exercise 8:** Explain why GK queries return the previous entry when `r_max(current)>r+εn`.

**Exercise 9:** Compare `ArrayList`-based GK vs. reservoir as ingest throughput and quantile query frequency grow.

**Exercise 10:** Build a duplicate-aware rank-window oracle and test all streams up to length 8 over `{-1,0,1}`.

**Exercise 11:** Run ε=0.10, 0.05, 0.01 on ascending, descending, and duplicate streams; measure tuple counts, CPU, and rank error.

**Exercise 12:** Compare p99 on reservoir k=10, 100, 1000 across different seeds to observe tail sensitivity.

**Exercise 13:** Outline a plan for p95 over a 1-hour sliding window without running a full-history sketch.

**Exercise 14:** Distinguish when to pick GK, KLL, t-digest, or retaining the full dataset.

## 27. Conclusion and Checklist

Before picking a streaming quantile summary, specify: **quantile convention**, **rank vs. value error**, **ε/δ confidence**, memory in **real bytes**, update/query speed, **sliding-window** or distributed merge needs, and testing on duplicates/outliers.

GK-style uses `(v,g,delta)` entries and compression to shrink retained data, while reservoir keeps k uniform position samples with probabilistic guarantees; both can return values **differing from exact** while satisfying the approximation contract. Before shipping to production, pick a sketch with the exact required proofs/properties and benchmark memory–accuracy–CPU on real workloads rather than judging solely by a demo's tuple count.
