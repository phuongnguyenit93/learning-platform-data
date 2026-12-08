# Bloom Filters and False-Positive Probability

## 1. Problem: "Possibly in the Set" with Tiny Memory

Suppose a system receives millions of keys over a data stream and continuously needs to answer: "Has this key been seen yet?" Storing every key in a `HashSet` can consume substantial memory. When a **guaranteed negative** answer is more useful than an exact positive answer, a **Bloom filter** can block most non-existent queries before hitting the real storage layer.

**A Bloom filter is a probabilistic data structure for testing set membership** using a bit array and several hash functions. It supports two core operations:

- `add(x)`: sets the bit positions selected by the hashes of x.
- `mightContain(x)`: returns **false** if at least one of x's bit positions is 0, and returns **true** if all of those positions are 1.

Asymmetric response semantics:

- **false / definitely not present:** guaranteed never added, provided the assumptions of the same filter, same hash functions, no cleared bits, no memory corruption, and consistent key encoding all hold.
- **true / maybe present:** **might** have been added. A key never added can still receive true because other keys turned on those exact bits. This case is a **false positive** (FP).

A standard Bloom filter **does not store raw keys**, cannot list all elements, and cannot conclude "definitely present" from `true` alone.

### 1.1. Why Does It Fit "Online and Streaming"?

Each key is processed upon arrival; updating the filter touches only a few bit positions without needing to see future data. The filter pre-allocates its memory rather than growing linearly with key count as a typical `HashSet` does. It is a **streaming summary**: trading away exact answers on every query in exchange for small memory.

Bloom filters differ from online algorithms analyzed via **competitive ratio** such as ski rental or cache replacement. Quality here is measured by **false-positive probability, memory, and update/query cost**, not by ALG/OPT by default.

## 2. Structure: m Bits and k Hash Functions

A basic Bloom filter consists of:

1. A bit array B of **m positions**, indexed 0..m−1, initially all 0.
2. k hash functions h₀, h₁, …, h_(k−1) mapping a key to indices from 0 to m−1.
3. A **consistent** hashing rule: `add` and `query` on the same key must yield the exact same k positions over the filter's lifetime.
4. A planned capacity policy: expected **distinct** key count n to add, target false-positive probability, and handling when n exceeds the plan.

Example with m=12 and k=3:

```text
Initial:    000000000000

add("lan"): h -> {1,4,9}
Bits after: 010010000100

add("dao"): h -> {2,4,10}
Bits after: 011010000110

query("lan"):  bits 1,4,9 are all 1    => MAYBE
query("mai"):  if hash hits bit 7=0    => DEFINITELY NOT
query("chua"): if hashes hit 1,4,10    => MAYBE (possible FP)
```

Positions in the illustration are **contrived** for clarity, not actual outputs of the Java hashes below. If two hash functions happen to map a key to the same index, the program stays valid though the effective number of independent bit checks drops; probability analysis must account for that.

### 2.1. Insertion Algorithm

```text
add(key):
    for i = 0 .. k-1:
        B[h_i(key)] = 1
```

No prior membership check is needed. Adding the same key again sets the exact same bits to 1: **idempotent** on bit-array state. Hence 1,000 `add` calls on the same key do not mean the filter received 1,000 distinct keys.

### 2.2. Query Algorithm

```text
mightContain(key):
    for i = 0 .. k-1:
        if B[h_i(key)] == 0:
            return false     // definitely absent
    return true              // maybe present
```

It can short-circuit on the first 0 bit, so negative queries are typically faster than k bit reads under normal load. When the filter saturates, positive queries check all k positions while filtering utility drops sharply.

## 3. Proof of No False Negatives in the Standard Model

**Proposition:** If x has been added to a Bloom filter supporting only **setting bits from 0 to 1** and no deletion, every subsequent query for x must return true.

**Proof:** Upon `add(x)`, for each i from 0 to k−1, the algorithm sets B[h_i(x)]=1. Subsequent `add` operations can only keep 1 bits at 1 or flip 0 bits to 1, never turning a 1 bit back to 0. Because the hash functions and x's encoding stay unchanged, when calling `query(x)`, every B[h_i(x)] remains 1. Hence `query(x)=true`. □

This proof does **not** depend on hash independence or low false-positive probability. Even a poorly hashed or saturated filter still has zero false negatives for keys added **under those exact assumptions**.

### 3.1. When Can False Negatives Occur?

False negatives can appear if an assumption is broken, for example:

- Clearing a bit to "delete a key" and accidentally clearing a bit shared by another key.
- Using a different seed or hash version on query than on insertion.
- Inconsistent string normalization between `add` and `query` (Unicode normalization, case folding, encoding, locale).
- Bit corruption, reading a broken snapshot, or saving/restoring wrong m, k, seed.
- Using variants that intentionally forget items like **stable Bloom filters** or aging mechanisms, which deliberately trade off possible false negatives.
- Deleting a non-member in a counting Bloom filter or letting counters overflow/underflow.

Therefore "Bloom filters have no false negatives" applies strictly to the **standard insertion-only model with consistent hashing/bitsets**; do not apply it unconditionally to all variants or buggy implementations.

## 4. Where Do False Positives Come From?

An unadded key can hash onto bits already turned on by **other keys**. The filter knows only the bits, not which key set which bit. From a bit array with many 1s, two different key sets can produce **the exact same bit state**.

For example, with m=8 and a few keys added, if all bits become 1 then **every query** returns true, even keys definitely never added. This is the **saturated** state, yielding a 100% false-positive rate on absent queries.

Important: returning `true` for an added key is a **true positive**; do not call it a "false positive." Returning `false` for an unadded key is a **true negative**; a Bloom filter needs only one 0 bit to certify this case.

| True status | Bloom returns false | Bloom returns true |
|---|---|---|
| Previously added key | **Impossible** in standard insertion-only model | True positive |
| Never added key | True negative (definitely absent) | **False positive** |

### 4.1. Application Reasoning Errors

Never rely on a Bloom filter's `true` response to grant permissions, confirm an account exists, record a transaction as succeeded, or delete a database record when exactness is required. In such workflows, **`true` must lead to an exact verification step** via a `HashSet`, database, or real index.

A safe usage pattern:

```text
if !bloom.mightContain(key):
    // definitely not in the loaded set
    return NOT_FOUND

// Maybe: could be FP, verify accurately.
return database.lookup(key)
```

This pattern saves storage lookups for definitely absent keys. When Bloom wrongly returns `true`, the system merely performs one extra lookup; it **never returns a false existence result** to the end user.

## 5. Classic False-Positive Probability Formulas

Let:

- **m**: number of bits.
- **k**: number of hashes / bit positions written per key.
- **n**: number of **distinct** keys added.
- **Ideal** model: each hash picks a uniformly random position among m bits, independent across picks in the analytical model.

After adding n keys, there are k·n bit-setting picks in total (positions may repeat).

### 5.1. Probability a Bit Remains 0

In one ideal hash pick, the probability of missing a fixed bit is 1−1/m. After kn independent picks:

**Pr[fixed bit = 0] = (1−1/m)^(k·n).**

For sufficiently large m, using (1−1/m)^m≈e^(−1):

**Pr[fixed bit = 0] ≈ e^(−kn/m).**

Thus the probability a fixed bit is set is approximately:

**q ≈ 1−e^(−kn/m).**

This is also the **expected fraction of 1 bits**, not the "probability a key is in the set."

### 5.2. False-Positive Rate Approximations

If an absent key has k independent uniform hash positions, a standard approximation treats the probed bit states as nearly independent. Then:

**p_FP ≈ (1−e^(−kn/m))^k.**

A variant keeping the single-bit probability exact while still approximating bit independence is:

**p_FP ≈ [1−(1−1/m)^(kn)]^k.**

These are two **approximations** in standard Bloom filter analysis. Do not read `≈` as exact equality for finite m, n, k, because bit states are correlated (the same total hash draws produced those 1 bits).

### 5.3. Exact Formula Under the Ideal Position Model

Let X be the **random count of 1 bits** after kn independent picks across m positions. When an absent query draws k uniform independent hashes independent of the built filter, the false-positive probability **conditioned on X** is (X/m)^k. Thus the exact probability under the **sampling-with-replacement model** is:

**Pr(FP) = E[(X/m)^k].**

Equivalently, it can be computed from the occupancy distribution of throwing kn balls into m bins. The approximation `p≈(E[X]/m)^k` is widely used for simplicity, yet in general **E[Y^k] differs from (E[Y])^k**.

This exact formula also assumes query positions are independent of filter state. An implementation using **double hashing** from two hash values generally does not produce k fully independent positions, so Section 5–6 formulas serve as **predictive models**, not absolute probability guarantees for every key set and seed.

### 5.4. Effects of the Three Parameters

- **Increasing m with fixed n, k:** each key touches a smaller fraction of bits, so p_FP generally decreases.
- **Increasing n with fixed m, k:** more bits turn to 1, so p_FP rises toward 1 as the filter saturates.
- **Increasing k with fixed m, n:** initially can lower p_FP since queries require more 1 bits; yet overly large k saturates the filter faster, causing p_FP to rise again.

**Do not conclude "more hashes is always better."** There is an optimal k for a given m/n ratio.

## 6. Choosing Bits m and Hashes k from Target Error

From `p≈(1−e^(−kn/m))^k`, holding m, n fixed, treat k as continuous and minimize (differentiating log p). The minimum occurs when roughly **half the bits are set**, i.e., `e^(−kn/m)=1/2`. Hence:

**k_opt ≈ (m/n)·ln 2.**

Substituting back:

**p_opt ≈ (1/2)^k ≈ exp[−(m/n)·(ln 2)^2].**

For a target false-positive rate p_target∈(0,1), approximate bits needed:

**m ≈ −n·ln(p_target) / (ln 2)^2**,

and **k ≈ (m/n)·ln 2**.

Because m and k must be integers, round them and **recompute estimated p using the actual m and k**. Real choices also weigh memory limits, per-hash latency, and PRNG limits.

### 6.1. Reference Numbers

| Target p | Approx bits/key m/n | Approx optimal k |
|---:|---:|---:|
| 10% = 0.1 | 4.79 | 3.32 |
| 1% = 0.01 | 9.59 | 6.64 |
| 0.1% = 0.001 | 14.38 | 9.97 |
| 0.01% = 0.0001 | 19.17 | 13.29 |

Example with **n=10,000** and **1%** target:

- `m_min_theory≈95,851` bits (about 11.7 KiB for the bit array alone, excluding object overhead).
- k near 6.64, typically rounded to 7 if keeping m near 95,851.
- If choosing m as a **power of 2** to use bitmasking for indexing, one can round up to m=131,072 bits (=16,384 bytes, exact 16 KiB bit payload).
- With m=131,072 and n=10,000, k≈9.09 ⇒ pick **9 hash probes**.
- Extra headroom from rounding m makes the estimated false-positive rate **lower than the 1% target**, trading extra bits.

The Java code below chooses m as a power of 2 and **odd** h₂ so positions `(h₁+i·h₂) mod m` for **a single key** do not repeat within k≤m probes. This is convenient in implementation, though it **differs from the k independent with-replacement hashes** assumed in the probability formulas; Section 5–6 formulas are explicitly labeled **ideal estimates**, while measured rates depend on actual hashes and query distributions.

### 6.2. Calculating Byte Memory

An m-bit array needs roughly **`ceil(m/8)` bytes** for payload, plus object, array, and metadata overhead. 131,072 bits require 16,384 payload bytes. A `HashSet` storing 10,000 strings must store the keys, bucket array, object headers, and references; a Bloom filter can be substantially cheaper yet **provides neither a key list nor exact membership**.

### 6.3. Target Rate Is Not an Absolute Guarantee

If a filter is sized for 10,000 distinct keys yet later receives 100,000 distinct keys, actual p can spike dramatically. Parameters must be sized for **expected distinct keys**, not raw stream event count if the stream contains many duplicates.

## 7. False Positives in Empirical Measurement

Given a ground-truth key set E as oracle and a set Q of queries guaranteed **not** in E, compute:

**Empirical FPR = FP / |Q|**, where FP is the count of absent queries for which Bloom returns true.

This is a **rate on one concrete query sample**, not guaranteed equal to the ideal probability. Testing only 100 queries when target p≈0.001 and observing zero false positives is completely normal.

Do not include **TP** (added keys returning true) in the absent sample; mixing TP corrupts the FPR denominator. Never treat `true` as proof of existence.

### 7.1. What Does "False-Positive Probability" Depend On?

If all absent queries are drawn randomly under a defined model, we can speak of average FP probability over those hash/query draws. A query set crafted deliberately to collide can exhibit a far higher empirical FPR.

Do not advertise "p=1%" as a **security guarantee** against an adversary able to pick keys adaptively knowing the hashes/seed. When using a filter against malicious inputs, adopt an appropriate threat model and keyed/secret hash design; a Bloom variant with `java.util.Random` or a public seed provides no cryptographic guarantee.

### 7.2. Fill Ratio

Let x be the count of 1 bits; then `fill=x/m`. Under the ideal hash model:

**E[fill]≈1−e^(−kn/m).**

Estimating distinct key count from fill (before saturation) uses:

**n_hat≈−(m/k)·ln(1−fill).**

This is an **estimate**, not an exact count. When `fill=1`, `log(0)` yields `+Infinity` (the filter is saturated and key count cannot be recovered from the bit array). Near `fill=1`, the estimate becomes highly sensitive to small fluctuations.

## 8. Randomness, Hashing, and Key Representation

### 8.1. Stable Hashing

Every `add`/`query` must use **the same key normalization and encoding**. For example, Vietnamese characters may be represented as composed or decomposed Unicode; if the application considers them the same key, normalize Unicode via one explicit rule **before** calling Bloom. If the application is case-sensitive, do not silently lowercase; if case-insensitive, apply the same locale/rule in both places.

The Java code encodes strings as UTF-8 without normalizing, so `"A"` and `"a"` are distinct keys under the API contract.

### 8.2. k Independent Hashes vs. Double Hashing

Computing k truly independent hashes can be expensive. A common technique computes two values h₁, h₂ and derives:

**h_i(x) = (h₁(x) + i·h₂(x)) mod m.**

This is **double hashing**. It performs well and tracks the ideal formula closely in many practical settings, though positions for the same key are **not independent**: they form an arithmetic progression modulo m.

For instance, when m is a power of 2, choosing odd h₂ guarantees `gcd(h₂,m)=1` so probes `h₁+i·h₂` are distinct for `0≤i<m`. If m is not a power of 2, odd h₂ alone does not guarantee `gcd(h₂,m)=1`. The Java code enforces power-of-2 m and k≤m to preserve this property.

### 8.3. Practical Guidelines for Hashing

- Prefer high-quality, stable hash functions with good dispersion on real keys; evaluate on realistic corpora/benchmarks.
- Persist hash version and seed alongside the filter during serialization/reloading.
- If using a secret seed or MAC to resist attacks, use proper cryptographic libraries and designs; **the illustrative FNV + avalanche hash in Java is not cryptographic**.
- For deterministic behavior across JVMs, avoid object identity or uncontrolled random ordering; hash UTF-8 bytes with a well-defined algorithm.
- Never equate getting bitset indexing right with proving statistical independence of all hash probes.

## 9. Key Deletion: Why Do Standard Bloom Filters Omit It?

Suppose A and B both hash to bit j. If deleting A clears B[j]=0, querying B may return false even though B was previously added. That breaks the **no false negatives** guarantee.

### 9.1. Counting Bloom Filter

Replace each bit with a counter. On insertion, increment hashed counters; on deleting a **currently present key**, decrement those counters; treat a key as maybe present only if all its counters are >0.

**Important caveats:**

- Delete only when confirming the key truly exists in the authoritative set (backed by exact storage). Deleting a key **never added** that gave a false positive `maybe` can decrement counters belonging to other keys and create false negatives.
- Prevent counter overflow/underflow, handle duplicate inserts/deletes, and ensure concurrent operations are safe.
- Counting Bloom filters use significantly more memory since each slot needs multi-bit counters.
- Operation mistakes break the "no false negatives" property.

### 9.2. Stable / Sliding Bloom and Aging

Some variants support unbounded streams by **gradually forgetting** old entries, curbing saturation or maintaining a time window. Once old elements are forgotten, querying them may return false: this is an intentional trade-off and must be described as **having false negatives** over full history, never claiming standard insertion-only Bloom guarantees for it.

### 9.3. Resetting All vs. Deleting One Key

`clear()` resets **every bit** to 0, producing a fresh empty filter. It is not single-key deletion, and keys added before reset are no longer guaranteed to return true. The Java code provides reset for testing, without providing `remove(key)`.

## 10. Merging Bloom Filters and Distributed Processing

Two Bloom filters can be merged directly via bitwise OR only if they share **the same bit size m, same hash count k, same hash functions/seed, and same key representation**. Then:

**B_union = B₁ OR B₂.**

Every key added on either side retains all its 1 bits, so **no false negatives are introduced** by OR, yet 1-bit density increases and the merged filter's FP rate can rise. Do not take `n₁+n₂` as the exact distinct key count if the two sets overlap.

With mismatched seeds or differing m, k, direct OR is meaningless because the same key maps to different bit positions. You must rebuild from raw keys to change parameters; standard Bloom filters **do not store keys** to rehash themselves.

### 10.1. Is Intersecting Two Filters via AND Valid?

If two filters share the same configuration, bitwise **AND** retains all bits of every key truly in the **intersection of the two key sets**, because such keys were inserted on both sides. However, bitwise AND does not equal a Bloom filter built solely from the intersection: bits can stay 1 due to differing keys colliding on both sides, still causing FPs. Never use bitwise AND to enumerate intersections or infer exact intersection counts.

For filters with incompatible seeds/hashes, AND can even break no-FN for shared keys. Likewise, a 0/1 bit array cannot support exact set difference.

## 11. Stream Data Exceeding Planned Capacity

Because bit count is fixed, insertion-only filters risk **saturation** if distinct keys grow indefinitely. Common approaches:

1. **Time partitioning:** maintain separate Bloom filters per day/week or data window; queries may need to check multiple filters (overall FPR can grow).
2. **Scalable Bloom filter:** when one slice nears capacity, allocate a new slice for subsequent items and query across all slices. Allocate p budgets across slices to bound total system FPR.
3. **Counting / stable Bloom:** use when deletions/forgetting are required, accepting extra memory or historical false negatives.
4. **Cuckoo filters or similar variants:** can support deletions under specific conditions; never swap all Bloom properties merely by renaming.
5. **Track fill and empirical FPR:** alert when load exceeds design limits, then rebuild or expand from authoritative source data.

A Bloom filter is not the sole durable source of truth for a set: if raw keys were discarded, changing m, k, or seed cannot accurately reconstruct the filter from the bit array alone.

## 12. Correctness, Cost, and Choosing a Bloom Filter

| Property | Insertion-only Bloom | Exact HashSet |
|---|---|---|
| Query absent key | May return true (FP) | Returns false accurately per equality |
| Query added key | Always true if assumptions hold | True |
| Enumerate keys | No | Yes |
| Safe single-key delete | Unsafe on standard bitset | Yes |
| Memory | Fixed m bits, compact by design | Scales with key count and payloads |
| Add/query time | O(|key bytes|+k), k bit probes | Average depends on hash, buckets/equality |
| Cost when overloaded | FPR climbs, can saturate | Usually resizes or rehashes |
| Placed before database | Filters definitely absent queries | Authoritative verification layer |

Optimal k and m formulas assume an **ideal hash model**, whereas real implementations must verify hash quality, memory, and empirical p on real key distributions.

**Never deploy a Bloom filter where a false positive acts as final confirmation causing direct harm.** Use it as a **pre-filter** backed by an authoritative data source making the final decision.



## 13. Complete Java 17: Bloom Filter, FPR Measurement, and Tests

The program below uses `BitSet` for m bits, sizes m from expected distinct keys and target FPP, picks k automatically, supports `add`, `mightContain`, FPP and cardinality estimation from fill, full reset, and OR union **strictly between compatible filters**.

For simplicity and testability, the code chooses m as a **power of 2** and uses **double hashing with an odd step** derived from two 32-bit hashes over UTF-8 strings. These are **non-cryptographic educational hashes**; `approximateFpp` is explicitly documented as an **ideal-model estimate**, not an exact probability theorem for this code's double-hashing scheme.

Save as `BloomFalsePositiveDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.BitSet;
import java.util.HashSet;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;
import java.util.Set;

public final class BloomFalsePositiveDemo {
    private BloomFalsePositiveDemo() {}

    static final class BloomFilter {
        static final int MAX_BITS = 1 << 24;
        static final double LN2 = Math.log(2.0);

        final int bitCount;
        final int hashCount;
        final int seed;
        final BitSet bits;

        private BloomFilter(int bitCount, int hashCount, int seed) {
            if (bitCount < 2 || bitCount > MAX_BITS
                    || Integer.bitCount(bitCount) != 1
                    || hashCount < 1 || hashCount > 64
                    || hashCount > bitCount) {
                throw new IllegalArgumentException(
                    "power-of-two bits, 1..64 hashes, hashes<=bits"
                );
            }
            this.bitCount = bitCount;
            this.hashCount = hashCount;
            this.seed = seed;
            this.bits = new BitSet(bitCount);
        }

        // Budget based on ideal independent-hash approximation.
        static BloomFilter forExpectedInsertions(
                int expectedUnique, double targetFpp, int seed) {
            if (expectedUnique < 1 || expectedUnique > 100_000
                    || !Double.isFinite(targetFpp)
                    || !(targetFpp > 0.0 && targetFpp < 1.0)) {
                throw new IllegalArgumentException(
                    "expectedUnique 1..100000, targetFpp in (0,1)"
                );
            }

            double desiredBits = -expectedUnique
                    * Math.log(targetFpp) / (LN2 * LN2);
            if (!Double.isFinite(desiredBits)
                    || desiredBits > MAX_BITS) {
                throw new IllegalArgumentException("bit budget exceeded");
            }

            int m = 2;
            while (m < desiredBits) m <<= 1;
            int k = Math.max(1,
                (int) Math.round((double) m / expectedUnique * LN2));
            if (k > 64 || k > m) {
                throw new IllegalArgumentException("hash budget exceeded");
            }
            return new BloomFilter(m, k, seed);
        }

        // Stable 32-bit non-cryptographic hash over UTF-8 bytes.
        private static int hash32(String key, int salt) {
            int h = 0x811c9dc5 ^ salt;
            byte[] bytes = key.getBytes(StandardCharsets.UTF_8);
            for (byte b : bytes) {
                h ^= (b & 0xff);
                h *= 0x01000193;
            }
            h ^= h >>> 16;
            h *= 0x7feb352d;
            h ^= h >>> 15;
            h *= 0x846ca68b;
            h ^= h >>> 16;
            return h;
        }

        // m is a power of 2. Odd step => distinct probes if k<=m.
        private int[] hashes(String key) {
            Objects.requireNonNull(key, "key");
            int first = hash32(key, seed ^ 0x9e3779b9);
            int step = hash32(key, seed ^ 0x7f4a7c15) | 1;
            int[] result = new int[hashCount];
            for (int i = 0; i < hashCount; i++) {
                result[i] = (first + i * step) & (bitCount - 1);
            }
            return result;
        }

        void add(String key) {
            for (int index : hashes(key)) bits.set(index);
        }

        boolean mightContain(String key) {
            for (int index : hashes(key)) {
                if (!bits.get(index)) return false;
            }
            return true;
        }

        int bitsSet() { return bits.cardinality(); }

        double fillRatio() {
            return (double) bitsSet() / bitCount;
        }

        // Ideal-hash EXponential approximation, not an exact FPR
        // guarantee for this deterministic double-hash scheme.
        double approximateFpp(int distinctAdded) {
            if (distinctAdded < 0) {
                throw new IllegalArgumentException("negative n");
            }
            double occupancy = -Math.expm1(
                -(double) hashCount * distinctAdded / bitCount);
            return Math.pow(occupancy, hashCount);
        }

        // Approximate unique item cardinality from occupied bits.
        // 100% full => cannot recover a finite cardinality.
        double estimateDistinct() {
            double fill = fillRatio();
            if (fill >= 1.0) return Double.POSITIVE_INFINITY;
            return -(double) bitCount / hashCount * Math.log1p(-fill);
        }

        void clearAll() { bits.clear(); }

        void mergeFrom(BloomFilter other) {
            Objects.requireNonNull(other, "other");
            if (bitCount != other.bitCount
                    || hashCount != other.hashCount
                    || seed != other.seed) {
                throw new IllegalArgumentException(
                    "incompatible Bloom filters"
                );
            }
            bits.or(other.bits);
        }
    }

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    private static void verifyExactInsertions(
            BloomFilter filter, Set<String> exact) {
        for (String key : exact) {
            check(filter.mightContain(key),
                "false negative for inserted member: " + key);
        }
    }

    public static void main(String[] args) {
        BloomFilter bloom = BloomFilter.forExpectedInsertions(
            10_000, 0.01, 492);

        // Every inserted item must remain a positive membership query.
        Set<String> exact = new HashSet<>();
        for (int i = 0; i < 10_000; i++) {
            String key = "member-" + i;
            bloom.add(key);
            exact.add(key);
        }
        verifyExactInsertions(bloom, exact);

        int beforeDuplicate = bloom.bitsSet();
        bloom.add("member-123");
        check(bloom.bitsSet() == beforeDuplicate,
            "repeated insertion changed the bitset");

        // These strings were never inserted. A positive response is FP.
        int falsePositives = 0;
        for (int i = 0; i < 20_000; i++) {
            String absent = "absent-" + i;
            check(!exact.contains(absent), "test-set overlap");
            if (bloom.mightContain(absent)) falsePositives++;
        }

        double predicted = bloom.approximateFpp(exact.size());
        double measured = falsePositives / 20_000.0;
        check(Math.abs(predicted - measured) < 0.005,
            "measured FPP very far from simple model");
        check(bloom.bitsSet() <= bloom.bitCount,
            "bit count out of bounds");

        System.out.printf(Locale.ROOT,
            "Design m=%d, k=%d%n", bloom.bitCount, bloom.hashCount);
        System.out.println("Inserted members all maybe: true");
        System.out.println("Duplicate add leaves bits unchanged: true");
        System.out.printf(Locale.ROOT,
            "Ideal FPP estimate: %.6f%n", predicted);
        System.out.printf(Locale.ROOT,
            "Observed FP: %d/20000 (%.6f)%n",
            falsePositives, measured);
        System.out.printf(Locale.ROOT,
            "Estimated distinct from fill: %.0f%n",
            bloom.estimateDistinct());

        // Deliberate saturation: every query becomes 'maybe'.
        BloomFilter tiny = new BloomFilter(8, 3, 7);
        for (int i = 0; i < 100 && tiny.bitsSet() < 8; i++) {
            tiny.add("fill-" + i);
        }
        check(tiny.bitsSet() == 8, "toy filter should saturate");
        check(tiny.mightContain("never-added"),
            "saturated Bloom must return true");
        System.out.println(
            "Saturated unseen key is false positive: true");

        // Union only if bit count, hash count and hash seed match.
        BloomFilter left = new BloomFilter(256, 4, 77);
        BloomFilter right = new BloomFilter(256, 4, 77);
        left.add("left-only");
        right.add("right-only");
        left.mergeFrom(right);
        check(left.mightContain("left-only")
                && left.mightContain("right-only"),
            "merge lost an inserted key");
        System.out.println("Compatible OR union: true");

        boolean mismatchRejected = false;
        try {
            left.mergeFrom(new BloomFilter(256, 4, 78));
        } catch (IllegalArgumentException expected) {
            mismatchRejected = true;
        }
        check(mismatchRejected, "mismatched seed accepted");
        System.out.println("Incompatible seed rejected: true");

        bloom.clearAll();
        check(bloom.bitsSet() == 0
                && !bloom.mightContain("member-123"),
            "clear should make the filter empty");
        System.out.println("Clear resets entire filter: true");

        Random random = new Random(4922026L);
        for (int trial = 0; trial < 1_000; trial++) {
            int plan = 1 + random.nextInt(70);
            double target = new double[] {0.1, 0.03, 0.01, 0.005}[
                random.nextInt(4)];
            BloomFilter test = BloomFilter.forExpectedInsertions(
                plan, target, random.nextInt());
            Set<String> inserted = new HashSet<>();

            int events = random.nextInt(101);
            for (int j = 0; j < events; j++) {
                String key = "event-" + random.nextInt(60);
                inserted.add(key);
                test.add(key);
                verifyExactInsertions(test, inserted);
            }

            double estimate = test.approximateFpp(inserted.size());
            check(estimate >= 0 && estimate <= 1,
                "invalid ideal FPP estimate");
            check(test.bitsSet() >= 0
                    && test.bitsSet() <= test.bitCount,
                "invalid bit count");
            check(test.estimateDistinct() >= 0.0,
                "invalid cardinality estimator");

            BloomFilter partner = new BloomFilter(
                test.bitCount, test.hashCount, test.seed);
            partner.add("partner-" + trial);
            test.mergeFrom(partner);
            verifyExactInsertions(test, inserted);
            check(test.mightContain("partner-" + trial),
                "union lost partner member");
        }

        System.out.println("Random insertion/union tests: 1000 PASS");
    }
}
```

### 13.1. Compiling and Running

```bash
javac -encoding UTF-8 BloomFalsePositiveDemo.java
java BloomFalsePositiveDemo
```

**Deterministic output with the program's hash algorithm and seeds:**

```text
Design m=131072, k=9
Inserted members all maybe: true
Duplicate add leaves bits unchanged: true
Ideal FPP estimate: 0.001841
Observed FP: 39/20000 (0.001950)
Estimated distinct from fill: 9997
Saturated unseen key is false positive: true
Compatible OR union: true
Incompatible seed rejected: true
Clear resets entire filter: true
Random insertion/union tests: 1000 PASS
```

### 13.2. Reading Each Output Line Correctly

- `Design m=... k=...` shows `bitCount` rounded up to a power of 2 and `k` recomputed from `m/n`. This is not necessarily the unrounded theoretical minimum bit count.
- `Inserted members all maybe: true` and the internal `HashSet` check verify **no false negatives** across the 10,000 added keys; Bloom itself does not know this list, `HashSet` is strictly for testing.
- `Duplicate add leaves bits unchanged: true` demonstrates idempotence of setting bits. **Number of `add` calls does not equal distinct keys.**
- `Ideal FPP estimate` evaluates \( (1-e^{-kn/m})^k \) for n=10,000. `Observed FP` is measured across exactly 20,000 absent `absent-i` strings. Do not equate the two lines.
- `Estimated distinct from fill` is inferred from the 1-bit ratio and is only an estimate. It does not match `HashSet.size()` exactly even when the bitset works properly.
- `Saturated unseen key is false positive: true` clearly illustrates FP: in the toy m=8 filter, every bit became 1, so even `never-added` returns maybe.
- `Compatible OR union: true` shows OR preserves maybe-membership for keys from both sides; if seed/k/m differ, direct merging must be disallowed.
- `Clear resets entire filter: true` resets every bit; there is no `remove(key)` because clearing bits can create false negatives for other keys.
- `Random insertion/union tests` verify consistency across many operation sequences, including duplicates, queries after every add, and filter unions.

### 13.3. Limitations of Empirical Testing

In the program, the measured FP rate on the absent sample may **differ** from the ideal approximation formula because double hashing is correlated and the query sample is finite. Checking `<0.005` difference in the demo is a **sanity check for that concrete setup/input**, not a promise that every Bloom filter using this code always stays near the formula in all environments.

The 1,000 random test trials use seed 4922026 to generate configurations and events; every `add` is cross-checked against `HashSet` to catch false negatives, and OR unions are checked. Yet **do not** infer a theoretical probability proof from 1,000 tests.

The program caps capacity at m=2^24 bits and k≤64 for demonstration; that is **not** a mathematical limit of Bloom filters. When n is huge and target p is tiny, plan storage, hash time, and scaling policies rather than allocating unboundedly or silently dropping elements.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning "definitely exists" when Bloom=true | False positives turn into wrong answers | Bloom=true must verify in authoritative layer |
| Thinking Bloom has no false positives | Misunderstands core semantics | Distinguish true positive from false positive |
| Clearing bits on `remove(x)` | Creates false negatives for other keys | Use counting Bloom carefully or rebuild |
| Using a different seed on query | Can create false negatives | Keep m, k, seed, and hash version identical |
| Inconsistent Unicode normalization | Logically identical keys hash differently | Normalize consistently and use UTF-8 |
| Counting every `add` call as a distinct key n | Misestimates FPR | Estimate distinct count or use exact source |
| Sizing for expected n when real n is 10x larger | Filter saturates quickly | Monitor fill and scale/rebuild |
| Treating `p≈...` as exact equality | Ignores occupancy correlation | Label as approximate model |
| Letting k grow unboundedly | Bitset saturates rapidly | Choose `k≈(m/n)ln2` |
| Indexing via signed `%` without handling negatives | Negative indices, access errors | `floorMod`/unsigned or bitmask when m is power of 2 |
| Using even `h₂` when m=2^q | Probes can cycle before m positions | Odd step ensures `gcd(h₂,m)=1` |
| Changing m while keeping old bitset | Hash positions shift | Rebuild from source keys |
| OR-ing two filters with different seed/m/k | Corrupts membership meaning | OR only compatible filters |
| Using bitwise AND to "get intersection key list" | No key list, FPs remain | Verify exactly at source layer |
| Thinking filter measures exact cardinality | Only bitsets with collisions exist | Use an estimator with error or exact source |
| Failing to handle `fill=1` in estimator | `ln(0)` causes infinity | Report saturation explicitly |
| Confusing false-positive rate with `true` rate across all queries | Mixes existing keys in denominator | Measure only on absent queries |
| Using non-cryptographic hashes against adversarial queries | Adversary can craft collisions | Threat model and keyed security hashes |
| Using counting Bloom to delete non-existent keys | Decrements wrong counters, causing false negatives | Verify true membership before delete |
| Concurrent bit updates without synchronization | Lost updates or corrupted state | Add concurrency/atomicity controls |
| Serializing only the bitset | Forgets hash/version/seed | Store complete metadata |
| Testing one case, seeing zero FPs, and concluding "FP=0" | Sample too small | Use analysis and sufficient sample size |
| Using Bloom as the sole data store | Cannot enumerate/rebuild keys | Keep authoritative data store if needed |
| Confusing m bits with m bytes | Memory miscalculated 8x | Payload is roughly `ceil(m/8)` bytes |

## 15. Exercises with Answers

**Exercise 1.** What does a Bloom filter contain? *Answer:* a bit array and rules for k hash positions per key, not the list of original keys.

**Exercise 2.** When Bloom returns false in standard insertion-only mode, what does it mean? *Answer:* the key was definitely never added to the current filter under the same hashes/seed.

**Exercise 3.** When Bloom returns true, what can be concluded? *Answer:* the key might have been added; it can still be a false positive.

**Exercise 4.** Why are there no false negatives after `add`? *Answer:* the key's k bits were set to 1 and subsequent `add`s never flip bits back to 0.

**Exercise 5.** Why do false positives occur? *Answer:* other keys may have set all hash positions of an absent key to 1.

**Exercise 6.** For a saturated bitset, what is the FPR on absent queries? *Answer:* 1 (100%).

**Exercise 7.** Compute Pr a bit remains 0 after kn independent picks. *Answer:* `(1−1/m)^(kn)`.

**Exercise 8.** What is the approximation for the probability a bit is 1? *Answer:* `1−e^(−kn/m)`.

**Exercise 9.** What is the commonly used approximate FPR formula? *Answer:* `(1−e^(−kn/m))^k`.

**Exercise 10.** Why is the FPR formula above not exact for finite m, n, k? *Answer:* bit states are correlated and practical hashes may not be independent.

**Exercise 11.** With X as the count of 1 bits, what is exact FPR in the uniform independent query model? *Answer:* `E[(X/m)^k]`.

**Exercise 12.** With fixed m, n, what is nearly optimal k? *Answer:* `(m/n)ln2`.

**Exercise 13.** At nearly optimal k, roughly what percentage of bits are 1? *Answer:* roughly 50%.

**Exercise 14.** For target p=0.01, roughly how many bits per key are needed? *Answer:* 9.59 bits/key.

**Exercise 15.** With n=10,000 and p≈1%, roughly how many theoretical bits m? *Answer:* 95,851 bits.

**Exercise 16.** Rounding m up to a power of 2 gives what m? *Answer:* 131,072 bits.

**Exercise 17.** With m=131,072, n=10,000, what is nearly optimal k? *Answer:* 9.

**Exercise 18.** How many bytes is 131,072 bits of payload? *Answer:* 16,384 bytes = 16 KiB.

**Exercise 19.** Does increasing k always lower FP? *Answer:* no, overly large k saturates the bitset.

**Exercise 20.** If actual n grows while m, k stay fixed, how does FPR change? *Answer:* climbs steadily, potentially approaching 1.

**Exercise 21.** Why does duplicate `add` not increase the 1-bit count? *Answer:* the same key hashes to the exact same positions, whose bits are already set.

**Exercise 22.** Which query set must be used to measure empirical FPR? *Answer:* keys guaranteed never added (absent queries).

**Exercise 23.** Is clearing a bit to delete a key safe? *Answer:* no, it can clear a shared bit.

**Exercise 24.** What conditions does Counting Bloom need before deleting? *Answer:* verify true membership and guard counters against overflow/underflow.

**Exercise 25.** Can two filters with different hash seeds be OR-ed? *Answer:* no, hash positions are incompatible.

**Exercise 26.** How does OR-ing two same-config filters affect FPR? *Answer:* never reduces 1 bits, so it generally increases or preserves FPR.

**Exercise 27.** Why does bitwise AND not yield exact set intersection? *Answer:* 1 bits may be caused by different keys in each filter, leaving FPs.

**Exercise 28.** What is the distinct-count estimation formula from fill x/m? *Answer:* `n_hat≈−(m/k)ln(1−x/m)` when unsaturated.

**Exercise 29.** When x=m in the estimator, what is the estimate? *Answer:* non-finite (+Infinity) because of `log(0)`.

**Exercise 30.** How do you prevent false positives from corrupting business logic? *Answer:* check Bloom `false` to reject definitely absent keys; on Bloom `true`, query the authoritative source.

**Exercise 31.** Does "using a `Random` seed" prove security against an adversary? *Answer:* no, cryptographic/keyed hash design aligned with a threat model is required.

**Exercise 32.** With Unicode keys, what must be standardized? *Answer:* string normalization and encoding prior to hashing.

**Exercise 33.** Does double hashing yield k completely independent positions? *Answer:* no, positions follow an arithmetic progression modulo m.

**Exercise 34.** With m=2^q, what does choosing odd h₂ achieve? *Answer:* `gcd(h₂,m)=1`, so probes do not repeat for k≤m.

**Exercise 35.** Can a Bloom filter list all keys ever added? *Answer:* no, original key data is not stored.

**Exercise 36.** What risk does a fixed-size streaming filter face if used forever? *Answer:* saturation and rising false positives; scaling/rebuilding/aging is needed per requirements.

## 16. Proper Implementation Checklist

1. Define Bloom as a **probabilistic filter**, not an exact membership store.
2. Document `false` as "definitely absent" and `true` as "maybe present."
3. Prove no-FN strictly under the insertion-only model with stable hashing/encoding.
4. Size expected n by **distinct keys**, not total events with duplicates.
5. Pick target p, compute `m≈−n ln p/(ln2)²` and `k≈(m/n)ln2`.
6. After rounding m/k, recompute expected p.
7. Distinguish the exact occupancy formula from the common approximation.
8. Explain that false-positive probability depends on the hash model and query distribution.
9. Convert m bits to bytes when budgeting memory; add real overhead.
10. Keep UTF-8/normalization and hash version consistent across add, query, and reload.
11. With double hashing, verify step compatibility and modulo m.
12. Do not use non-cryptographic hashes as protection against malicious inputs.
13. Never clear individual bits to delete a key.
14. If using a counting filter, verify true membership before delete and guard counters.
15. Before OR/AND of two filters, verify m, k, seed/hashes match completely.
16. Monitor fill ratio, saturation, and scaling triggers when n exceeds plan.
17. Measure FPR on absent queries; never mix true positives into the denominator.
18. Keep an exact `HashSet`/DB oracle to verify no-FN.
19. Test duplicates, empty, Unicode, reset, union, and saturation cases.
20. When placed before a DB, Bloom=`true` must verify against the authoritative source.

## Conclusion

A **Bloom filter** is an m-bit, k-hash-probe structure suited for data streams when rapidly filtering out definitely absent keys under tight memory. The standard insertion-only variant guarantees **no false negatives** because bits only transition 0→1, yet has **false positives** since multiple keys can activate the same bits.

In the ideal hash model, false-positive probability is approximately **`(1−e^(−kn/m))^k`**. Nearly optimal hash count is **`k≈(m/n)ln2`**, and bits needed for target p are roughly **`m≈−n ln p/(ln2)²`**. These are **approximate design formulas**, not absolute guarantees for every key set and seed. To use Bloom filters safely, monitor load, preserve hash/metadata, avoid deleting single bits, and always verify against the authoritative storage layer when Bloom returns "maybe."
