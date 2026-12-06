# Trading Off Exact Computation Against Approximate Data Structures

A data pipeline may receive hundreds of millions of events daily. Operators want to know how many distinct customers visited, which product codes appear most often, anomaly rates, and p99 latency. Retaining every ID, every record, and every value in memory to compute **exact** answers can breach RAM limits, stretch checkpoints, or trigger backpressure. Conversely, keeping compact approximate counters saves resources at the cost of approximate results. Whether that error is acceptable depends on the computation's business purpose.

Within the **Algorithms and Resources** chapter of **DATA_PROCESSING**, this lesson focuses on deciding between **exact data structures** and **approximate/probabilistic data structures**. These decisions directly affect normalization, filtering, transformation, deduplication, grouping, joining, and aggregation pipelines built with Java Collections and the Stream API across batch, streaming, and distributed execution with state, time windows, retries, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **exact results**, **approximate estimates**, **failure probability**, and **error bounds**.
2. Identify workloads mandating exactness (money, access control, inventory, duplicate-prevention locks) vs workloads tolerating estimation (dashboards, trend detection, telemetry).
3. Compare `HashSet`, `HashMap`, and sorting/heaps against **Bloom filters**, **Count-Min Sketch**, **HyperLogLog**, **quantile sketches**, and **reservoir sampling**.
4. Explain false positives/false negatives, overestimation, relative/absolute error, and sketch mergeability.
5. Estimate RAM from distinct key counts, data volume, and error parameters before choosing an algorithm.
6. Write Java 17 code illustrating exact vs approximate frequency counting, verifying Count-Min Sketch's one-sided bound, and demonstrating Bloom filter membership checks.
7. Apply these structures in batch, streaming, and distributed systems with windows, watermarks, state TTLs, merges, and checkpoints.
8. Plan verification against exact ground truth on representative samples and alert when error exceeds budget.

## 2. Exactness and Approximation Are Different Contracts

Suppose the system receives these categories:

```text
PHONE, LAPTOP, PHONE, BOOK, PHONE, TABLET, LAPTOP, PHONE
```

**Exact** results:

| Metric | Value |
|---|---:|
| Event count | 8 |
| Distinct categories | 4 |
| `frequency(PHONE)` | 4 |
| `frequency(LAPTOP)` | 2 |
| `frequency(BOOK)` | 1 |
| `frequency(TABLET)` | 1 |

Using `Map<String, Long>`, we can count each category accurately within the processed scope. However, when the group key is `customerId` spanning tens of millions of unique values, every new key adds an entry, inflating state.

An approximate structure can use **fixed or slowly growing memory**, yet supports only specific queries with specific guarantees. For instance, Count-Min Sketch estimates `frequency(PHONE)` with risk of **overcounting**; HyperLogLog estimates **distinct key count**, yet **cannot return the list of keys**.

### 2.1. Four Questions to Answer Before Optimizing

1. **What exact question needs answering?** Distinct count, frequency of a specific key, top-k, p99 percentile, or verifying whether an ID was processed?
2. **How much error is still usable?** Zero tolerance, ±1% acceptable, or just trend direction?
3. **What happens when estimates err?** Slightly shifted charts, or wrong billing, blocked valid payments, or wrong permissions?
4. **Are recovery, merging, and retractions needed?** Parallel workers, late events, updates/deletes, replays, and data versioning can render certain sketches unsuitable.

**Rule of thumb:** pick the accuracy contract **first**, then choose an algorithm that meets it. Never downgrade accuracy solely because data is large if the business impact of error is unacceptable.

## 3. Cost of Exact Data Structures

Java Collections implement familiar exact computations:

| Problem | Structure / Approach | Result | Primary Resource |
|---|---|---|---|
| Per-key counts | `HashMap<K, Long>` | Exact frequency per key | Memory grows with distinct keys `U` |
| Seen-ID check | `HashSet<K>` | Exact membership for retained IDs | `O(U)` memory |
| Distinct count | `HashSet<K>.size()` | Exact unique count | Must hold key set or rely on external storage/index |
| Full sort | `List.sort()`, `Stream.sorted()` | Exact order per comparator | Typically `O(N log N)` time |
| Top-k | Bounded `PriorityQueue` | Exact top-k for valid input & comparator | Typically `O(k)` auxiliary memory |
| Exact quantiles | Full sort or selection algorithm | Exact quantile per definition | Often retains many values or uses external sort |

Let `N` be total records and `U` be distinct keys. A `HashMap` updates in near `O(1)` average time per record, yet **memory is not fixed**: beyond key bytes, there are objects, buckets, pointers, counters, and JVM overhead. Never estimate RAM solely by multiplying `eventId` byte length by `U`.

### Exact Does Not Require Everything on Heap

Problems can be solved exactly using **external sort**, unique-indexed tables, durable key-value stores, or disk-backed state backends. These shift load from RAM to I/O, network, or latency. Thus, the choice is not strictly "on-heap HashSet" vs "in-RAM Bloom filter"; **exact designs backed by external storage** are also an option.

In financial or reconciliation systems, the cost of storing exact IDs and unique keys is often mandatory to guarantee zero data loss.

## 4. Types of Error to Distinguish

| Error Type | Meaning | Example |
|---|---|---|
| **False positive** | Reports "present/seen" when actually absent | Bloom filter mistakes a brand-new ID for a seen ID |
| **False negative** | Reports "absent" when actually present | Standard Bloom has zero false negatives for inserted items **if** state is intact and hashing is consistent |
| **Overestimation** | Estimate exceeds true value | Count-Min Sketch accumulates collision noise |
| **Underestimation** | Estimate falls below true value | Certain sketches can undercount |
| **Absolute error** | `abs(estimate - truth)` | Count exceeds truth by 200 |
| **Relative error** | `abs(estimate - truth) / abs(truth)` for non-zero truth | Estimating 10,100 instead of 10,000: 1% |
| **Rank error** | Quantile rank position drifts | Reported p99 value sits at actual rank 98.8% |
| **Failure probability** | Chance a statistical bound does not hold | Parameter `δ` in certain sketches |

Never lump "±1%" identically across algorithms. **Bloom filters** are sized for an expected **false-positive rate** at a target load. **HyperLogLog** is typically characterized by relative standard error of cardinality. **Count-Min Sketch** gives a one-sided bound on **absolute frequency error relative to total updates** given suitable hashes. **Quantile sketches** specify rank error, not millisecond error at p99.

A requirement like "p99 latency within 1 ms" **differs** from "rank error within 1%" and must be verified against the exact structure, data distribution, and library.

## 5. Bloom Filter: Membership Pre-Check

A **Bloom filter** uses a bit array and `k` hash functions. On adding a key, set its `k` mapped bits to 1. On querying membership, check those `k` bits:

- If **at least one bit is 0**, the key was **definitely never inserted** into this filter under standard semantics and intact state.
- If **all bits are 1**, the key **might** have been inserted, or could be a false positive caused by collisions from other keys.

```text
Initial bit array:    0000000000000000
Add key "A":          set bits at h1(A), h2(A), h3(A)
Query key "B":
  Any bit still 0    -> DEFINITELY NOT PRESENT
  All bits are 1     -> POSSIBLY PRESENT
```

### 5.1. When Is It Useful?

- Pre-filtering before querying a key-value store or database: **definitely absent** skips expensive I/O; **possibly present** queries the exact store to confirm.
- Reducing disk/network lookups when many queries miss.
- Approximate membership in caches or analytics pipelines accepting false positives.

**Never use a Bloom filter as the sole authority to drop duplicate transactions** if dropping a valid transaction is unacceptable. In payment deduplication, false positives drop brand-new valid payments.

### 5.2. Sizing and False Positives

For `n` expected keys, `m` bits, and `k` hashes under ideal uniform hashing, approximate false-positive probability is:

```text
p ≈ (1 - exp(-k × n / m))^k

optimal k ≈ (m / n) × ln(2)
required m ≈ -n × ln(p) / (ln(2))²
```

For example, with `n = 1,000,000` keys and target `p ≈ 1%`:

```text
m ≈ 9.6 million bits ≈ 1.2 MB for the raw bit array
k ≈ 6.6 -> choose integer hash count (typically 7)
```

This estimates only the **raw bit array**, excluding Java objects, serialization, and metadata. If actual keys exceed `n`, ones saturate the array and false positives climb. Standard Bloom filters **do not support element deletion**, since clearing a bit affects other keys; counting Bloom filters use counters and require overflow/underflow handling.

**Time considerations:** an infinitely accumulating Bloom filter eventually saturates. For windowed deduplication, maintain separate filters per time bucket and expire old buckets, while managing cross-boundary duplicates and late arrivals.

## 6. Count-Min Sketch: Estimating Key Frequencies

**Count-Min Sketch (CMS)** stores a matrix of `d` rows by `w` counter columns. Each row hashes keys independently into a column. When an event arrives:

1. Compute the column index for the key in each row.
2. Increment those counters.
3. To estimate a key's frequency, take the **minimum** across its counters in all rows.

```text
Events: PHONE, LAPTOP, PHONE, BOOK, PHONE

Row 1: bucket(PHONE) = 3 + noise from colliding keys
Row 2: bucket(PHONE) = 3 + other noise
Row 3: bucket(PHONE) = 3 + other noise

estimate(PHONE) = min(corresponding buckets)
```

With **non-negative increments**, no overflow, and consistent updates/queries, CMS **never underestimates** a key's true frequency: collisions only add positive noise. However, it can **overestimate**.

### 6.1. Error Parameters

Under suitable hash family assumptions, setting:

```text
w = ceil(e / ε)
d = ceil(ln(1 / δ))
```

gives, for **a specific queried key**, probability at least `1 - δ` that:

```text
trueFrequency(key) <= estimate(key)
estimate(key) <= trueFrequency(key) + ε × N
```

where `N` is the sum of **non-negative** update weights. This is an **absolute error scaled to total stream weight**, not "each key is within ε% of its own frequency." When `N` is huge and a key is rare, the `εN` bound can be far too coarse for business decisions.

For instance, with `N = 1,000,000` and `ε = 0.01`, the guaranteed error bound reaches `10,000` for a single key. For a rare key occurring 100 times, an estimate off by thousands is unhelpful. Tune `ε`, validate goals, and test on real key distributions.

### 6.2. Properties and Limitations

| Aspect | Count-Min Sketch |
|---|---|
| Must retain all key strings? | No; stores counter matrix |
| Query frequency of known key | Yes; never underestimates with non-negative updates |
| Return list of all keys? | No |
| Directly return top-k? | No; pair with a candidate tracker or heavy-hitter algorithm |
| Merge across workers? | Add matrices with **identical config, hashes/seeds**, and non-overlapping inputs |
| Arbitrary deletes/retractions? | Do not treat standard non-negative CMS as general-purpose; use variants or rebuild |
| As events grow | Error bound grows with `N`; matrix memory stays fixed |

CMS excels at frequency analytics **tolerating estimation**. When billing, inventory, or quotas demand exact counts, maintain an exact data source.

## 7. HyperLogLog: Estimating Distinct Key Count

**HyperLogLog (HLL)** estimates cardinality `COUNT(DISTINCT key)` by hashing keys and tracking summary bit patterns across a set of registers, avoiding storing every `customerId`.

Consider: "In window 10:00–10:05, how many distinct customers visited the website?" With millions of customers, `HashSet<String>` stores huge key sets; HLL stores a fixed register count sized to target accuracy.

A classic reference formula for HLL relative standard error is:

```text
relativeStandardError ≈ 1.04 / sqrt(m)
```

where `m` is the number of registers. With `m = 16,384`, the reference figure is roughly **0.81%**. This is a **theoretical approximate standard error**, **not** a hard guarantee that every run falls within 0.81%; small/large cardinality behavior depends on bias corrections and the specific library.

### Where HLL Fits and Where It Does Not

- Fits: distinct customers, distinct viewed SKUs, distinct devices per window or group.
- Compatible HLLs generally **merge via register-wise max** to estimate set unions across partitions.
- Cannot return the ID list or reliably answer "is ID X in the set?".
- Never sum two HLL estimates arithmetically to get a union's cardinality when sets may overlap. Always merge **compatible HLL register states**, not estimated counts.
- Deleting a customer or processing corrections is non-trivial because multiple IDs share registers; usually requires rebuilding, auxiliary state, or another structure.
- Standardize key normalization, hash functions, precision, and library versions before merging.

If one customer visits both Hanoi and HCMC, adding `distinctCustomers(Hanoi) + distinctCustomers(HCMC)` counts that customer twice. Merging compatible HLL states estimates the cardinality of **the set union**, answering the question properly.

## 8. Approximate Quantiles and Sampling

### 8.1. Quantile Sketches

Computing exact p95/p99 latencies can require storing or sorting massive value lists. Sketches such as **KLL sketch** and **t-digest** summarize distributions in much smaller state.

| Algorithm / Group | Typical Question Solved | Characteristics to Verify |
|---|---|---|
| Exact sort / selection | Exact quantile by definition | Higher time and storage cost |
| KLL sketch | Rank-approximate quantiles | Provides formal rank-error bounds with suitable parameters |
| t-digest | Approximate quantiles, especially at tails in many workloads | Accuracy depends on data, compression, and implementation; no universal absolute value bound |
| Fixed histogram | Counts across predefined buckets | Loses resolution inside buckets |

A structure with tiny rank error can still exhibit **huge millisecond error** when distributions jump sharply around p99. Suppose 99% of requests take 10 ms while the top 1% take 10 seconds: a slight rank shift near the threshold swings the estimated latency dramatically.

### 8.2. Reservoir Sampling

**Reservoir sampling** maintains a uniform sample of size `k` over a long or unknown-length stream `N`. In the standard single-stream algorithm, each of the `N` elements has probability `k/N` of ending up in the final sample when `N >= k`.

Use case: keeping sample requests for inspection or rough distribution checks instead of storing full logs. Yet a small random sample can miss rare events; never use it to prove the **absence** of fraud, bad records, or critical outliers. In partitioned/parallel streams, use weighted sample merging rather than naively concatenating reservoirs and re-sampling uniformly.

## 9. Quick Selection Table by Business Question

| Question | Exact Option | Approximate Option | Information Loss Acceptable? |
|---|---|---|---|
| "Was this payment ID already recorded?" | Unique index / exact set / idempotency table | Bloom as **pre-filter before** exact store | **No** if false positives drop transactions |
| "How many distinct customers?" | `HashSet`, exact SQL DISTINCT | HLL | Possibly, if dashboards tolerate error |
| "How many times was SKU A viewed?" | `Map<Key, Long>` | Count-Min Sketch | Depends on monitoring purpose |
| "Top-20 queried categories?" | Exact counts + heap | CMS + candidate tracker, Space-Saving | Possibly for trend analytics |
| "What is p99 latency?" | Sort/select full data | KLL, t-digest, histogram | Depends on SLO and error budget |
| "Total USD revenue due?" | Integer minor units / `BigDecimal`, identity & reconciliation | Never use sketches to replace raw money | **No** |
| "Might this request be in cache?" | Exact lookup | Bloom filter before lookup | False positives acceptable since exact check follows |
| "Error record rate?" | Exact `errorCount/totalCount` | Sampling to estimate | Possibly for rough monitoring, never for audits |

**Analytics metrics** and **decisions directly mutating a transaction** require different standards. An error margin acceptable on an overview chart rarely fits blocking accounts or processing payments.

## 10. Java 17: Exact HashMap vs Count-Min Sketch and Bloom Filter

The complete example below:

1. Counts category frequencies **exactly** using `Collectors.groupingBy`.
2. Builds a simple CMS backed by `long[][]` to estimate frequencies and compares against exact counts.
3. Uses a Bloom filter to demonstrate "definitely absent" vs "possibly present."
4. Keeps config and hash functions consistent inside the program; never uses estimates for billing or deleting data.

```java
import java.nio.charset.StandardCharsets;
import java.util.BitSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ExactVsApproximateDemo {
    private static final long STEP = 0x9E3779B97F4A7C15L;

    // Illustrative 64-bit FNV-1a hash for reproducible behavior.
    // Not cryptographic, nor guaranteed to satisfy theoretical
    // independence assumptions for every sketch error bound.
    static long hash64(String text) {
        Objects.requireNonNull(text, "text");
        long h = 0xcbf29ce484222325L;
        for (byte b : text.getBytes(StandardCharsets.UTF_8)) {
            h ^= (b & 0xffL);
            h *= 0x100000001b3L;
        }
        return h;
    }

    // Per-row mixing hash (for demonstration only).
    static long mix64(long z) {
        z ^= (z >>> 33);
        z *= 0xff51afd7ed558ccdL;
        z ^= (z >>> 33);
        z *= 0xc4ceb9fe1a85ec53L;
        z ^= (z >>> 33);
        return z;
    }

    static int bucket(String key, int salt, int width) {
        long z = mix64(hash64(key) + STEP * (salt + 1L));
        return (int) Math.floorMod(z, (long) width);
    }

    static final class CountMinSketch {
        private final long[][] counters;
        private final int width;

        CountMinSketch(int width, int depth) {
            if (width <= 0 || depth <= 0) {
                throw new IllegalArgumentException("Invalid dimensions");
            }
            this.width = width;
            counters = new long[depth][width];
        }

        void add(String key, long weight) {
            if (weight <= 0) {
                throw new IllegalArgumentException(
                        "CMS demo accepts positive weights only");
            }
            // Throw on overflow instead of silent wrap-around.
            // Production must guard concurrent updates and atomic batches.
            for (int row = 0; row < counters.length; row++) {
                int column = bucket(key, row, width);
                counters[row][column] =
                        Math.addExact(counters[row][column], weight);
            }
        }

        long estimate(String key) {
            long min = Long.MAX_VALUE;
            for (int row = 0; row < counters.length; row++) {
                min = Math.min(min,
                        counters[row][bucket(key, row, width)]);
            }
            return min;
        }
    }

    static final class Bloom {
        private final BitSet bits;
        private final int bitCount;
        private final int hashCount;

        Bloom(int bitCount, int hashCount) {
            if (bitCount <= 0 || hashCount <= 0) {
                throw new IllegalArgumentException("Invalid configuration");
            }
            this.bitCount = bitCount;
            this.hashCount = hashCount;
            this.bits = new BitSet(bitCount);
        }

        void add(String key) {
            for (int i = 0; i < hashCount; i++) {
                bits.set(bucket(key, i, bitCount));
            }
        }

        boolean mightContain(String key) {
            for (int i = 0; i < hashCount; i++) {
                if (!bits.get(bucket(key, i, bitCount))) {
                    return false; // Definitely never added.
                }
            }
            return true; // May be a false positive.
        }
    }

    public static void main(String[] args) {
        List<String> categories = List.of(
                "PHONE", "LAPTOP", "PHONE", "BOOK",
                "PHONE", "TABLET", "LAPTOP", "PHONE"
        );

        Map<String, Long> exact = categories.stream().collect(
                Collectors.groupingBy(
                        Function.identity(),
                        TreeMap::new,
                        Collectors.counting()
                )
        );

        CountMinSketch cms = new CountMinSketch(64, 4);
        for (String category : categories) {
            cms.add(category, 1L);
        }

        for (var entry : exact.entrySet()) {
            long estimate = cms.estimate(entry.getKey());
            if (estimate < entry.getValue()) {
                throw new AssertionError(
                        "CMS underestimated true count");
            }
            System.out.println(
                    entry.getKey() + " exact=" + entry.getValue()
                    + " estimated=" + estimate);
        }

        Bloom bloom = new Bloom(128, 3);
        System.out.println(
                "alice before add: "
                + bloom.mightContain("alice")); // false
        bloom.add("alice");
        System.out.println(
                "alice after add: "
                + bloom.mightContain("alice")); // true
        // For another key, true does NOT prove it was added.
        System.out.println(
                "bob might be present: "
                + bloom.mightContain("bob"));
    }
}
```

**Guaranteed verifiable outcomes:**

- `exact` yields `PHONE=4`, `LAPTOP=2`, `BOOK=1`, `TABLET=1`.
- `cms.estimate(key) >= exact.get(key)` for every recorded key under non-negative updates without overflow.
- Empty Bloom returns `false` for `alice`; after adding `alice`, returns `true`. Querying `bob` **may** return `false` or `true` depending on bit collisions.
- CMS estimates **may equal** exact counts on tiny datasets despite being approximate. One exact match on a small test never proves exactness on larger data.

### Limitations of the Demo Code

This is an **algorithmic demo**, not production code:

1. Hand-rolled hashing is not proven independent under formal `ε/δ` theorems. When publishing error guarantees, use a battle-tested sketch library and verify hash/seed contracts.
2. Java `long[][]` uses 64-bit counters; bound elements and watch overflow. Large systems may use tighter memory layouts/serializers.
3. CMS `add()` updates rows sequentially; an exception or crash mid-update leaves partial row writes. Production needs atomic update/checkpoint mechanics.
4. `CountMinSketch` and `Bloom` are not thread-safe in this demo; never share an instance across `parallelStream()` without synchronization or partitioning.
5. Sketch snapshots/merges must persist **dimensions, hash algorithm, seeds, and version**. Two identically sized sketches with different hashes cannot be validly merged by adding or ORing arrays.
6. The demo omits deletions, corrections, event-time windows, persistence, and sink side effects.
7. Bloom must serve only as a **pre-filter**. Never drop records solely based on `mightContain()`.

## 11. Estimating Resources and Deciding with Numbers

Suppose a job tracks 1 million distinct product keys across 100 million accesses. Three approaches:

| Approach | Theoretical/Real Memory to Consider | What You Get |
|---|---|---|
| `HashMap<productId, count>` | `O(U)` entries, each carrying key, value, and overhead | Exact frequency for every key |
| Count-Min Sketch | `w × d × sizeof(counter)`; fixed by config regardless of `U` | Estimated frequency of a queried key |
| HLL for `COUNT(DISTINCT)` | Registers sized to target precision | Estimate of **U**, not per-key frequencies |

Example CMS with `ε = 0.01`, `δ = 0.01`, yielding `w = 272` and `d = 5` by the ideal formula. Using 8-byte `long` counters:

```text
272 × 5 × 8 bytes = 10,880 bytes ≈ 10.6 KiB raw counters
```

Yet with `N = 100,000,000` updates, the one-sided error bound reaches `εN = 1,000,000` per query in theory. Tiny RAM **does not mean** the answer is useful. You may need smaller `ε` or a hybrid design using the sketch to track candidates and exact structures to verify top hitters.

### Metrics to Measure

- `N` (total records), `U` (distinct keys), frequency distribution, and hot key counts.
- Key sizes, object/entry footprint, and GC pressure with exact structures.
- Actual sketch footprint, update/query latency, and serialization/checkpoint cost.
- Measured Bloom false-positive rate over **truly absent keys**.
- CMS/HLL relative and absolute error against ground truth.
- Top-k accuracy (`precision@k`, `recall@k`) when tracking heavy hitters.
- Rank error and value error at p95/p99 on representative data.
- Behavior under rising N, higher cardinality, skew, partition count, late events, and retries.

**Measure Bloom false-positive rate using absent query keys only**, never dividing `mightContain == true` by total queries, since true answers include legitimately inserted keys.

## 12. Flowchart for Choosing Structures by Accuracy Requirements

```mermaid
flowchart TD
    A["Define question and error impact"] --> B{"Is error acceptable?"}
    B -->|No| C["Exact set/map/index, sort, or state store"]
    B -->|Yes| D{"Primary query type?"}
    D -->|Membership pre-check| E["Bloom filter + exact confirmation when needed"]
    D -->|Key frequency| F["Count-Min Sketch or heavy-hitter algorithm"]
    D -->|Distinct key count| G["HyperLogLog"]
    D -->|Quantiles| H["KLL, t-digest, or histogram"]
    D -->|Observation sample| I["Reservoir sampling"]
    C --> J["Measure RAM, I/O, latency, checkpoints"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Compare against ground truth & test merge/late/retry"]
    K --> L{"Meets error and cost budget?"}
    L -->|Yes| M["Deploy with metrics and versioning"]
    L -->|No| N["Tune parameters or pick another structure"]
```

This flowchart is a guiding workflow, not a substitute for business risk analysis. Many systems combine **layers**: Bloom filters cut lookups, exact stores make authoritative decisions, HLL powers dashboards, and money is summed exactly with `BigDecimal` or integer minor units.

## 13. Batch: Comparing Against Exact Ground Truth Before Using Sketches

Bounded batches make building exact ground truth straightforward:

1. Lock input snapshot, keys, normalization version, and data scope.
2. Compute exact results in RAM (if feasible) or via external sort/DB.
3. Run the sketch on **the exact same input** with identical invalid/duplicate handling.
4. Compare errors across groups, time slices, frequencies, and edge cases.
5. Deploy sketches only for error-tolerant reports, documenting accuracy and methodology.

For example, for daily distinct customers, compare database `COUNT(DISTINCT customer_id)` against HLL during trials. Never benchmark against a biased sample and generalize error rates across skewed production traffic.

When backfilling historical metrics with new logic, hash versions, ID normalization, or sketch parameters **can shift outputs**. Version configs and backfill reproducibly—never merge incompatible sketches.

## 14. Streaming: Windows, TTL, Late Events, and Corrections

On unbounded streams, a `HashSet` holding every seen ID grows forever; a fixed-size CMS or Bloom never grows in RAM yet **accumulates stale historical weight**, eventually failing to answer "over the last 5 minutes."

### 14.1. Windowed State

Key state by `(windowStart, groupKey)` and maintain separate sketches per window or time bucket:

```text
[10:00, 10:05) / region=HCM -> HLL distinct customers
[10:05, 10:10) / region=HCM -> HLL distinct customers
```

Once a window closes per watermark and allowed lateness, publish results and expire state per policy. **Purging too early** drops contractual late events; **keeping forever** inflates state with window count.

For sliding queries, keep sketches per sub-bucket and merge buckets falling within the query span, **provided** the sketch supports merging and bucket boundaries preserve meaning. Overlapping windows also multiply update rates; measure throughput and state carefully.

### 14.2. Late Events, Updates, and Deletes

- **Late insert:** an acceptable late record updates the older window's sketch and changes previously emitted results; sinks must support upserts or revisions.
- **Update/correction:** if an old record changes category, adding the new value without retracting the old one corrupts sketches/aggregates. Standard additive Bloom/HLL/CMS cannot arbitrarily retract contributions; retain exact facts, use updatable structures, or rebuild affected windows.
- **Deletes / GDPR / source mutations:** deletion requests often cannot be satisfied by add/merge-only sketches. Review data governance policies, sources of truth, and rebuild/expiration plans.
- **Watermarks:** track event-time progress, not proof that zero older records remain.

Never elevate a sketch into an "exactly-once guarantee." If an event replays into a sketch, CMS overcounts, Bloom stays marked without controlling side effects, and HLL unions tolerate duplicate IDs under stable hashing yet still require output versioning.

### 14.3. Checkpoints and State Limits

Snapshots must save **matrices/bitsets/registers, dimensions, seeds, versions, group keys, windows, and source offsets**. Across restarts, mismatched hashes or partial state recovery silently corrupts results.

Even a byte-bounded sketch **per group** can consume massive state across millions of groups or open windows:

```text
Total state RAM ≈ (groups × activeWindows)
                  × bytes/sketch
                  + metadata/serializer/buffers
```

Therefore, bound group cardinality, state TTL, active windows, and checkpoint concurrency; watch backpressure if downstream lags.

## 15. Distributed Execution: Merging Matching Configs and Non-Overlapping Data

When multiple workers process partitions:

| Structure | How It Merges | Critical Condition |
|---|---|---|
| Exact count map | Sum counters per matching key | Zero overlapping events across workers |
| Exact distinct set | Set union | Consistent key normalization |
| Bloom filter | Bitwise OR | Identical bit count, hashes/seeds, and scope; false-positive rate may rise |
| CMS | Cell-wise matrix addition | Identical width, depth, hashes/seeds; no duplicate input updates |
| HLL | Register-wise max | Identical precision, hashes, versions, and key rules |
| Quantile sketch | Library-defined merge | Compatible format/params; verify error bounds |
| Reservoir sample | Weighted sample merge | Never concatenate samples blindly and assume uniform distribution |

**Never sum two estimated HLL counts.** Merge states first, then estimate. **Never add CMS matrices across retried copies of the same input**, as retries inflate frequencies. **Never merge** sketches built with different hashes even if dimensions match.

### Skew and Hot Keys

One popular category dominating traffic becomes a `groupBy` hot key. With exact counts, shard partial aggregation and sum at a coordinator. With CMS, updates parallelize across workers and matrices merge cleanly, yet top-k queries still need a **candidate set** and ranking verification.

If retries deliver duplicate events across workers, merged sketches reflect **update attempts**, not unique business events. Deduplicate upstream according to contract before updating sketches.

## 16. Verified Deployment Process

### 16.1. Set an Error Budget

Document:

| Item | Example Questions |
|---|---|
| Goal | Daily distinct user estimate or exact invoice count? |
| Limits | RAM/partition, update/query latency, checkpoint bytes |
| Error thresholds | FP rate, absolute/relative error, rank error, recall@k |
| Probability | Does the guarantee hold per query or across simultaneous queries? |
| Data traits | N, U, skew, time distribution, late/update/delete rates |
| Distribution | Mergeable? Matching hash seeds and versions enforced? |
| Recovery | Checkpoints, replays, idempotency, versioning, backfill |
| Acceptance criteria | How ground-truth validation runs and alerts on budget breach |

Saying "use HLL because it's usually 1% error" is insufficient. Specify how many groups/windows exist, how error is measured, and whether rare tail errors affect user decisions.

### 16.2. Layered Testing

1. **Unit tests:** deterministic hashing; CMS never underestimates under positive updates; Bloom always returns `mightContain=true` after `add`; invalid configs rejected.
2. **Reference tests:** compare exact counts/distinct/quantiles against sketches on small sets with deliberate collisions, rare keys, and hot keys.
3. **Statistical tests:** run across multiple datasets/seeds/trials to measure error distributions rather than one lucky run.
4. **Distributed tests:** split input across partitions, merge sketches, and compare against a single-worker sketch over the same dataset.
5. **State tests:** checkpoint/restore, incompatible versions, window expiration, late events, and corrections.
6. **Failure tests:** retries, task restarts, duplicate inputs, and sink idempotency verifying sketches are not re-updated outside contract.
7. **Performance tests:** measure RAM, GC, CPU, checkpoint duration, lag, and backpressure at realistic cardinality.

### 16.3. Metrics to Monitor

- Sketch/state size per group and active open window count.
- Estimated cardinality, update count, merge count, and active version/seed.
- Bloom bit saturation and measured false-positive rate via exact checks / ground-truth samples.
- CMS estimated-vs-exact error on sample cohorts, skew level, and candidate key counts.
- HLL estimated-vs-exact cardinality where exact computation is feasible.
- Tail quantile error, p95/p99 pipeline latency, checkpoint bytes, and restore duration.
- Volume of records dropped or routed due to **sketch-driven decisions**, verifying business impact.

Never use `customerId` or `eventId` as metric labels due to extreme cardinality. Trace individual records via controlled logs/audits instead of spawning millions of time series.

## 17. Common Pitfalls

1. **Using Bloom alone to block duplicate payments without an exact store.** False positives drop legitimate payments.
2. **Reading CMS "1% error" as 1% of each key's own frequency.** Typically the bound scales with `ε × N`, dwarfing rare keys.
3. **Treating HLL estimates as exact or summing two estimates for a union.** Merge compatible states; error still exists.
4. **Using add-only sketches to handle deletes/corrections as if exact subtraction worked.** Results cannot be cleanly inverted.
5. **Deleting from a standard Bloom by clearing bits to 0.** Introduces false negatives for other keys.
6. **Keeping one Bloom/CMS across an unbounded stream without windows/TTL.** Stale history pollutes counts and saturates Bloom bits.
7. **Merging sketches with mismatched hashes/seeds.** Produces meaningless outputs.
8. **Assuming fixed-byte sketches mean fixed total RAM.** Group counts and open windows can still grow without bound.
9. **Using a small random sample to prove dangerous rare events never happen.** Sampling misses rare anomalies.
10. **Skipping error tests on skewed data.** Uniform random tests hide real-world collision effects.
11. **Confusing rank error with millisecond p99 error.** Heavy-tailed distributions amplify small rank shifts.
12. **Checking only output `count` while missing join/retry duplicates.** Sketches do not repair upstream semantic bugs.
13. **Using approximate distinct for billing, inventory, or auditing.** Error violates contracts.
14. **Changing libraries or seeds while restoring old state as if compatible.** Queries/merges silently corrupt without exceptions.

## 18. Applied Exercises

**Exercise 1 — Choosing structures.** A pipeline needs (a) confirming whether a `paymentId` was already recorded to block double billing, (b) daily distinct users on a dashboard, and (c) top-20 viewed SKUs. Pick structures and state where exact checks are mandatory.

**Exercise 2 — Bloom filter.** Given 1 million keys and a ~1% false-positive target, estimate bits and hash counts. Why does the original sizing fail once keys reach 10 million?

**Exercise 3 — CMS.** Given `N=2,000,000` updates, `ε=0.005`, and `δ=0.01`, compute `w`, `d`, and the absolute error bound `εN`. Why is this estimate unhelpful for a key appearing 50 times?

**Exercise 4 — HLL.** A customer visits two regions on the same day. Why does adding the two regional distinct counts double-count? Describe how to merge HLL properly.

**Exercise 5 — Quantiles.** A service serves most requests in 10 ms while a tiny fraction take seconds. Why can a quantile sketch with tiny rank error misestimate p99 by many milliseconds?

**Exercise 6 — Streaming.** Compute distinct users over 5-minute tumbling windows with 2 minutes of allowed lateness. Design HLL state keys and lifecycle, checkpoints, updating emitted outputs, and handling arrivals past state expiration.

**Exercise 7 — Corrections.** An event counted under PHONE is corrected to LAPTOP. Propose exact and approximate recalculation options. Why is merely adding to CMS/LAPTOP insufficient?

**Exercise 8 — Distributed.** Two workers run CMS with identical width/depth yet different seeds. Can you add their matrices? Explain how to fix this and handle retries without double-counting.

**Exercise 9 — Java.** Extend the demo with a larger dataset, compare `estimate - exact` per category, test colliding keys in the same bucket, and verify post-update invariants.

**Exercise 10 — Business decision.** An ad dashboard allows 1–2% distinct-user error while a refund report requires exact monetary totals. Design two branches sharing normalized input without letting sketch errors taint refunds.

### Hint for Exercise 3

Using the illustrative CMS sizing formulas:

```text
w = ceil(e / 0.005) = 544
d = ceil(ln(1 / 0.01)) = 5
ε × N = 0.005 × 2,000,000 = 10,000
```

The 10,000 bound per key is a **probabilistic absolute error bound under hash assumptions**, making it far too wide for a key with true count 50. Adding more rows reduces the chance of exceeding the bound; shrinking the absolute bound itself requires lowering `ε`, i.e., widening columns.

## 19. Key Takeaways

**Exactness vs approximation is a data contract decision**, not merely a speed trade-off. `HashSet`, `HashMap`, and exact stores preserve per-key reconcilability at higher memory/I/O cost scaling with data. Bloom filters answer "definitely absent" or "possibly present"; Count-Min Sketch estimates frequencies with overestimation risk; HyperLogLog estimates distinct counts; KLL/t-digest summarize quantiles; and reservoir sampling retains representative samples. Each carries distinct **error profiles, merge rules, and mutation limits**.

In DATA_PROCESSING, choose structures based on error consequences, RAM/latency/checkpoint budgets, and support for windows, late events, retries, corrections, and distribution. Keep money, access control, and lossless decisions on **exact** paths; reserve sketches for error-tolerant analytics verified against representative ground truth. A reliable pipeline is not the one using the least RAM—it is the one **delivering its committed accuracy** within controlled resource costs.
