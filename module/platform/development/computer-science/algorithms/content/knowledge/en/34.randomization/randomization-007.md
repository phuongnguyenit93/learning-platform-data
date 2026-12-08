# Randomizing Pivot Selection and Key Distribution

## 1. What problem does randomization solve?

In algorithms heavily dependent on data ordering, a fixed choice can accidentally turn an ordinary input into the worst case. For instance, QuickSort always picking the first element as pivot tends to partition poorly when the input is already ascending or descending. In hash tables, h(k)=k mod m can pile all keys that are multiples of m into the exact same bucket.

**Randomization** introduces random choices into the algorithm so behavior depends less on input arrangement and provides a foundation for **expected** time analysis. Two central examples:

- **Random pivot selection:** pick an index in the active QuickSort or Quickselect segment, then partition by the value at that index.
- **Random key distribution:** pick a hash function with random parameters from an analyzed family; the same set of keys can scatter into different buckets depending on the seed.

Thing to remember: randomization **does not make the worst case impossible**. QuickSort can still take O(n²), hash buckets can still collide, and an exposed seed is no shield against an adversary actively crafting keys.

### 1.1. Where does probability live?

For **Las Vegas algorithms**, the output must be right for every valid sequence of random choices; randomness only affects running time/execution path. Randomized QuickSort and Quickselect in this lesson are Las Vegas: sorting or rank-selection results are always right, only comparison counts vary.

For **Monte Carlo algorithms**, a small error probability can be traded for desired speed. For example, an equality check based on a random fingerprint has a collision probability, so it must not be presented as absolute verification.

Setting a fixed seed in tests is for **reproducing** bugs; to defend against inputs crafted around a seed, a fresh unpredictable seed or an appropriate anti-adversary mechanism is needed.

## 2. Pivot: partitioning and the difference between index and value

In QuickSort, pick a pivot p, then split the range into three groups:

**less than p | equal to p | greater than p**.

We recursively sort only the less-than and greater-than groups; the equal-to-p group is already in its right value-order region. In Quickselect finding the element of rank k (0-based), we continue only in the group containing k, or return p immediately if k falls in the equal region.

**The pivot is chosen uniformly over remaining positions**, not necessarily uniformly over *distinct values*. For instance, [5,5,5,5,8] picks value 5 with probability 4/5 when sampling positions uniformly, and value 8 with probability 1/5. This is intended by the algorithm; confusing position selection with value selection leads to wrong probability analysis.

### 2.1. Choosing the pivot properly in Java

For a half-open range [lo,hi) with hi>lo, call rng.nextInt(hi-lo) to get an integer in [0,hi-lo). Thus the pivot index is lo + rng.nextInt(hi-lo).

```java
int index = lo + rng.nextInt(hi - lo);
int pivot = a[index];
```

Do not use rng.nextInt() % (hi-lo) because modulo on negative integers can be negative and direct remainder can introduce bias. Do not use Math.abs(rng.nextInt()) because Math.abs(Integer.MIN_VALUE) stays negative. The nextInt(bound) API handles bounded range sampling more safely.

Do not recreate new Random(sameSeed) **at every partition**: doing so can repeat a systematic selection pattern. Pass a consistent RNG down through calls, or use a randomness source suited to the runtime environment.

## 3. Three-way partitioning (Dutch National Flag)

Let p be the pivot, with four regions in [lo,hi):

```text
[lo,lt)    : elements < p
[lt,i)     : elements = p
[i,gt)     : unclassified
[gt,hi)    : elements > p
```

Initialize lt=i=lo and gt=hi. While i<gt:

- If a[i]<p, swap a[i] with a[lt], increment both lt and i.
- If a[i]>p, decrement gt and swap a[i] with a[gt]; **do not increment i** because the element just swapped into position i has not been examined yet.
- If a[i]==p, increment only i.

When the loop ends, i=gt and every element is classified. The two returned boundaries are lt,gt: the equal-to-pivot region is [lt,gt), smaller elements lie before lt, and larger elements from gt onward.

### 3.1. Example with many duplicate keys

```text
Data         : [7,2,7,-3,0,8,2,2]
Pivot 2      : [-3,0] | [2,2,2] | [7,7,8]
Before lt    : <2
Range [lt,gt): =2
From gt on   : >2
```

Order **within** the smaller/larger groups need not be sorted yet; the example merely illustrates the three value sets after partitioning. QuickSort continues on the two outer groups. If the entire array is equal, a single O(n) partition suffices with no large recursive branches.

With a 2-way partition lacking equal-key grouping, n duplicate keys can keep creating skewed partitions and degrade to O(n²), even when pivots are picked randomly. **3-way partition** is an essential fix for duplicate-heavy data.

### 3.2. Correctness proof of the partition step

In every iteration, the four regions maintain the invariant: elements before lt are <p, from lt to i-1 are =p, from i to gt-1 are unexamined, and from gt to hi-1 are >p. Each case shifts boundaries accurately according to the examined element. The unexamined region length (gt-i) shrinks by 1 each iteration, so the algorithm terminates after O(hi-lo) classifications.

Upon exit when i=gt, the unexamined region is empty; the array is a permutation of the input because only swaps are used. No keys can be lost or fabricated. Partitioning can reorder equal elements, so **this QuickSort is unstable**.

## 4. Randomized QuickSort

Pick a pivot uniformly over indices in the active range, 3-way partition, and sort the <p and >p groups separately:

```text
sort(a, lo, hi):
    if hi-lo <= 1: return
    p = a[lo + randomInt(hi-lo)]
    (lt,gt) = partition3(a,lo,hi,p)
    sort(a,lo,lt)
    sort(a,gt,hi)
```

**Correctness:** the left group holds all values <p, the middle group all values =p, and the right group all values >p. By induction, after both outer groups are sorted, concatenating the three groups yields a sorted segment.

### 4.1. Expected O(n log n) and worst-case O(n²)

For n distinct keys with pivot rank chosen uniformly at each partition, QuickSort’s expected time is O(n log n). If pivots are repeatedly maximally skewed (smallest or largest), the recurrence can become T(n)=T(n-1)+O(n), i.e., O(n²). Randomization makes bad sequences unlikely under independent choices, yet **does not erase the worst case**.

One way to analyze comparison counts: order distinct keys as z1<z2<...<zn. Two keys zi and zj (i<j) are compared directly in standard pivot partitioning if one of them is chosen as pivot before any key strictly between them. The probability is 2/(j-i+1). By linearity of expectation:

**E[comparisons] = sum over i<j of 2/(j-i+1) = O(n log n).**

For 3-way partitioning with duplicate keys, pair counting by distinct rank needs adjustment; the expected O(n log n) claim holds under the standard model of uniform pivot choices and key-distribution-balanced partitioning. When all keys are equal, 3-way achieves O(n), better than n log n.

### 4.2. Bounding call-stack memory

Recursing on both sides naively can reach O(n) depth on skewed partitions. You can **recurse on the smaller side and handle the larger side via a while loop**. Since every recursive call processes a segment at most half the current size, call-stack depth is O(log(n+1)) even on bad pivot sequences; time worst-case can still be O(n²). The Java code uses this technique.

To guarantee O(n log n) worst-case sorting, an industrial solution is introsort: if partition depth exceeds a threshold, switch to heapsort. Pure randomized QuickSort lacks this worst-case bound by itself.

## 5. Randomized Quickselect

Quickselect returns the element of rank k in the ascending-sorted array (**k is a 0-based index**). It likewise picks a random pivot and runs 3-way partition, but after partitioning:

- If k<lt, continue only on [lo,lt).
- If lt<=k<gt, return pivot immediately since k falls among elements equal to pivot.
- If k>=gt, continue only on [gt,hi).

For example, with [7,2,7,-3,0,8,2,2], the sorted sequence is [-3,0,2,2,2,7,7,8]. So k=3 returns 2; k=6 returns 7. Quickselect **mutates the order of the input array**, without needing to sort the whole array.

### 5.1. Expected O(n) and worst-case

Each partition takes linear time in the current segment length. A pivot whose rank lands in the middle band occurs with constant probability, shrinking the remaining segment substantially often enough; total expected cost is O(n) under uniform independent draws. Repeatedly hitting extreme pivots trims only one element per pass, causing O(n²).

**Do not claim Quickselect guarantees O(n) for every input/every random choice**. If linear worst-case is mandatory, median-of-medians (BFPRT) can be used with proper implementation; if both speed and time guarantees are needed, hybrid/introselect with a safe fallback threshold can be used.

### 5.2. Pivots with many duplicates

3-way partitioning discards the entire equal-to-pivot region. If the rank-k element lands in this region, execution finishes immediately even if the equal region holds thousands of elements. This is a major difference from a naive 2-way Quickselect.

## 6. Fisher–Yates: randomizing order before processing

Instead of picking a random pivot at every step, another common approach is **shuffling the entire sequence** with Fisher–Yates and then using an appropriate fixed pivot strategy. Proper shuffling is written:

```text
for i = n-1 down to 1:
    j = randomInt(i+1)   // j uniform on [0,i]
    swap(a[i],a[j])
```

Assuming each draw of j is uniform and independent, every permutation has probability 1/n!: step i has i+1 choices, giving product n*(n-1)*...*2=n!. Every step only swaps elements, preserving the value multiset.

**Caution:** Fisher–Yates randomizes order, not key *values*, and does not eliminate duplicate keys. Never sort using a random comparator: the comparator can lose transitivity and violate the sorting contract.

You do not need to both shuffle and pick random pivots; those are two separate randomness sources and may be redundant work if the sole goal is randomized QuickSort.

## 7. Key distribution and hash buckets

A hash table with m buckets maps key k to index h(k) in [0,m). With uniformly distributed keys and n elements, average load is **alpha=n/m**. Under an independent near-uniform hashing model, average chain length relates to alpha; collision likelihood grows as n approaches m.

Simple h(k)=k%m can perform terribly if k has structure. For example, m=5 and keys [0,5,10,15]: every key lands in bucket 0. That does not mean every input is bad, but shows **key distribution** is part of the problem rather than looking solely at element count.

### 7.1. Randomized hashing: picking a function instead of fixing one

Pick a function family h_{a,b} using two random parameters, then reuse that same function for the table’s lifetime (or until rehash). Fixed keys can scatter differently when changing a,b. Expectation is taken over the **random hash function**, rather than assuming users supply random keys.

An easily analyzed family over prime field P:

**H_{a,b}(k) = (a*k+b) mod P**, with k in {0,...,P-1}, and a,b drawn independently and uniformly in {0,...,P-1}.

To map to m buckets, compute **h(k)=H_{a,b}(k) mod m**.

At the finite-field level F_P, for any two **distinct** keys k1!=k2, the pair (H(k1),H(k2)) is independent and uniform on F_P^2. Reason: the two-equation system u=a*k1+b, v=a*k2+b has a unique solution (a,b) for every (u,v) because k1-k2 is nonzero modulo P.

Subtle point: after taking mod m, because P usually does not divide evenly by m, bucket probabilities are **not strictly 1/m**. If P=q*m+r with 0<=r<m, r buckets receive q+1 field residues and m-r buckets receive q residues. For two distinct keys, the probability of landing in the same bucket is:

**Pr[h(k1)=h(k2)] = 1/m + r*(m-r)/(m*P*P).**

Since P is huge relative to m, the discrepancy is typically tiny. **Do not** claim mod m preserves exact uniformity when P is not divisible by m.

### 7.2. Example with a specific seed

Pick toy modulus P=17, a=3, b=2, m=5. With keys [0,5,10,15]:

| k | (3k+2) mod 17 | Bucket mod 5 |
|---:|---:|---:|
| 0 | 2 | 2 |
| 5 | 0 | 0 |
| 10 | 15 | 0 |
| 15 | 13 | 3 |

Unlike h(k)=k mod 5 putting all four keys in bucket 0, this affine draw spreads them across buckets 0,2,3. **This is just one example**, with no guarantee every seed spreads evenly. Choosing a=0 in the family produces a constant function; that happens with probability 1/P under the ideal model, very small yet not impossible. Keeping a=0 in the family makes field-level pairwise independence exact.

### 7.3. Equal keys always match and distinct keys can still collide

For duplicate keys, e.g., k=10 appearing twice, hashing twice always yields the **same bucket**; randomization cannot change key equality semantics. For distinct keys, random dispersion keeps collision probability low under assumptions yet **does not** eliminate collisions.

Suppose there are n distinct keys and pairwise collision probability is p_coll; expected colliding pairs is C(n,2)*p_coll by linearity of expectation; **no assumption** of independence across pairs is needed. With duplicate keys, forced equal-key pairs add to collision counts.

### 7.4. Probability model vs. practical PRNGs

The pairwise independence proof above assumes a,b are **ideally independent and uniform** on F_P. The Java code uses java.util.Random for reproducibility and study; it is a finite-state PRNG, **not a cryptographic entropy source**, so it cannot serve directly as a security certification against an attacker capable of observing/guessing the seed.

For adversarially chosen keys, a secret-keyed hash function or algorithmic-complexity-attack defense may be needed; merely swapping java.util.Random for SecureRandom while leaving a weak model or exposed parameters does not ensure complete defense.

## 8. Key domain, numeric types, and overflow

For exact illustration, the Java code accepts only **nonnegative int keys in [0,P)** with P=1_000_000_007. This is an **input contract**, not a universal hash function for arbitrary ints or Strings. Negative or >=P keys are rejected rather than silently folded onto the same residues and breaking distinctness in F_P.

Because a,k,b are all smaller than P, the long expression a*k+b stays below roughly 10^18+10^9, still under Long.MAX_VALUE≈9.22e18, so modulo-P multiplication in the code never overflows `long`. If raising P near 2^32 or supporting unsigned 32/64-bit keys, products can overflow; safe modular multiplication, BigInteger, or a dedicated proved 64-bit hash family would then be needed.

Demo bucket count is capped at m<=100000 so histogram allocation never consumes huge memory. Real hash tables must also account for collision resolution, rehashing, resizing, and key characteristics.

## 9. Seeds, fairness, independence, and reproducibility

### 9.1. What is a seed for?

A fixed seed re-runs the exact same data, code, and pseudorandom choice sequence, useful for regression tests. Changing seeds across runs changes execution paths and hash functions, yet cannot fix logic bugs like faulty partitioning or non-transitive comparators.

### 9.2. Unbiased sampling mechanism

java.util.Random.nextInt(bound) returns a value in [0,bound) avoiding modulo bias; bound>0 must hold. Fisher–Yates uses bound=i+1. Pivot in [lo,hi) uses bound=hi-lo. Never force randomness into a range via `%` on signed integers and treat it as uniform.

### 9.3. Independent randomness in analysis

QuickSort analysis assumes pivot choices follow an appropriate uniform distribution for each segment conditioned on prior choices; hash analysis assumes a,b are independent and uniform over the field. A finite-seed PRNG **simulates** the model, yet cannot turn ideal probability assumptions into unconditional cryptographic guarantees.

### 9.4. Correlation between keys and seed

If the key set is fixed **before** picking a secret random function, expected-collision analysis over the function makes sense. If an adversary learns a,b and chooses keys **afterward**, they can find keys landing in the same bucket given a large enough domain; expectation formulas for non-adaptive keys must not be claimed as a security guarantee.

## 10. Monitoring key distribution in real systems

Do not look solely at average load alpha=n/m. For chained hashing, inspect **counts per bucket**, maximum bucket size, chain-length histograms, total colliding pairs, and query latency. For open addressing, track load factor, probe length, clustering, and collision strategy (linear/quadratic probing, double hashing), as these metrics carry distinct operational meaning.

The **number of colliding pairs** in bucket counts c[0..m-1] is:

**Collisions = sum_j c[j]*(c[j]-1)/2.**

This counts pairs of key positions sharing a bucket, **not** probe count or actual `equals` calls. With m=7, n=12, by the pigeonhole principle, even the most balanced distribution has at least 5 colliding pairs (five buckets of 2, two buckets of 1).

When overloaded, growing table capacity, picking a fresh suitable seed/function, and rehashing beats merely retrying keys. A good seed cannot substitute for proper capacity planning and collision resolution.

## 11. Comparing pivot randomization vs. hash distribution

| Aspect | Random pivot | Random hash function |
|---|---|---|
| Random variable | Pivot position at each split | Function parameters chosen for the table |
| Output | Identical sorted order / kth value | Buckets can differ across seeds |
| Correctness | Independent of pivot if partition is right | Lookup must still check equality on collisions |
| Analysis | Expected comparisons / time | Expected occupancy / collisions |
| Worst case | O(n²) QuickSort/Quickselect | Many keys in one bucket |
| Risk mitigation | 3-way; depth cap; introsort/BFPRT | Capacity, rehash, bucket balancing, keyed security |
| Duplicate inputs | 3-way collapses whole equal region | Identical keys always share a bucket |
| Fixed seed | Easy debugging yet predictable paths | Fixed distribution, exploitable if known |

**Do not confuse randomization with fixing a buggy algorithm:** even with uniform pivots, wrong partition signs or i/gt bugs yield wrong results. Even with a seeded hash, failing to resolve collisions via key equality breaks lookups. Randomization primarily affects expected cost, never waiving correctness proofs.


## 12. Standalone Java 17+ program

The Java file below implements **3-way randomized QuickSort**, **3-way randomized Quickselect**, Fisher–Yates, affine randomized hashing over a bounded key domain, bucket histograms, colliding pair counts, and an oracle suite comparing against Java’s library/BigInteger arithmetic. Save the file as `RandomPivotAndKeysDemo.java`.

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class RandomPivotAndKeysDemo {
    private RandomPivotAndKeysDemo() {}

    private static final int PRIME = 1_000_000_007;

    private static void swap(int[] a, int i, int j) {
        int tmp = a[i];
        a[i] = a[j];
        a[j] = tmp;
    }

    // Fisher-Yates: each nextInt bound is positive.
    public static void shuffle(int[] a, Random rng) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(rng, "rng");
        for (int i = a.length - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            swap(a, i, j);
        }
    }

    // Invariant:
    // [lo,lt) < p; [lt,i) == p; [i,gt) unknown; [gt,hi) > p.
    private static int[] partition3(
            int[] a, int lo, int hi, int pivot) {
        int lt = lo, i = lo, gt = hi;

        while (i < gt) {
            if (a[i] < pivot) {
                swap(a, lt++, i++);
            } else if (a[i] > pivot) {
                swap(a, i, --gt);
            } else {
                i++;
            }
        }
        return new int[] {lt, gt};
    }

    // Recurse on smaller side; loop over larger side.
    // O(log n) call-stack depth even with very unbalanced pivots.
    private static void sortSegment(
            int[] a, int lo, int hi, Random rng) {
        while (hi - lo > 1) {
            int pivot = a[lo + rng.nextInt(hi - lo)];
            int[] mid = partition3(a, lo, hi, pivot);

            int left = mid[0] - lo;
            int right = hi - mid[1];
            if (left < right) {
                sortSegment(a, lo, mid[0], rng);
                lo = mid[1];
            } else {
                sortSegment(a, mid[1], hi, rng);
                hi = mid[0];
            }
        }
    }

    public static void quickSort3(int[] a, Random rng) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(rng, "rng");
        sortSegment(a, 0, a.length, rng);
    }

    // k is 0-based order statistic; modifies the input array.
    public static int quickSelect3(int[] a, int k, Random rng) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(rng, "rng");
        if (k < 0 || k >= a.length) {
            throw new IllegalArgumentException(
                "k must satisfy 0 <= k < a.length"
            );
        }

        int lo = 0, hi = a.length;
        while (true) {
            int pivot = a[lo + rng.nextInt(hi - lo)];
            int[] mid = partition3(a, lo, hi, pivot);

            if (k < mid[0]) {
                hi = mid[0];
            } else if (k >= mid[1]) {
                lo = mid[1];
            } else {
                return pivot;
            }
        }
    }

    // Domain: integer keys k in [0, PRIME).
    // Ideal a,b uniform in F_p -> pairwise independent field outputs.
    // Random is a reproducible educational PRNG, NOT crypto.
    static final class AffineHash {
        final long a, b;
        final int bucketCount;

        AffineHash(int bucketCount, Random rng) {
            Objects.requireNonNull(rng, "rng");
            if (bucketCount < 1 || bucketCount > 100_000) {
                throw new IllegalArgumentException(
                    "bucketCount must be 1..100000"
                );
            }

            this.bucketCount = bucketCount;
            this.a = rng.nextInt(PRIME);
            this.b = rng.nextInt(PRIME);
        }

        int bucket(int key) {
            if (key < 0 || key >= PRIME) {
                throw new IllegalArgumentException(
                    "key outside [0, PRIME)"
                );
            }
            // a*key + b < about 10^18, within signed long.
            long field = (a * key + b) % PRIME;
            return (int) (field % bucketCount);
        }
    }

    static int[] bucketCounts(int[] keys, AffineHash h) {
        Objects.requireNonNull(keys, "keys");
        Objects.requireNonNull(h, "h");
        int[] count = new int[h.bucketCount];
        for (int key : keys) count[h.bucket(key)]++;
        return count;
    }

    static long collisionPairs(int[] count) {
        long pairs = 0;
        for (int c : count) {
            pairs += (long) c * (c - 1) / 2;
        }
        return pairs;
    }

    // Independent arithmetic oracle: BigInteger, not long product.
    private static int hashOracle(int key, AffineHash h) {
        BigInteger p = BigInteger.valueOf(PRIME);
        BigInteger v = BigInteger.valueOf(h.a)
            .multiply(BigInteger.valueOf(key))
            .add(BigInteger.valueOf(h.b))
            .mod(p);
        return v.mod(BigInteger.valueOf(h.bucketCount))
            .intValueExact();
    }

    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }

    public static void main(String[] args) {
        int[] sample = {7, 2, 7, -3, 0, 8, 2, 2};
        int[] sorted = sample.clone();
        quickSort3(sorted, new Random(452L));

        System.out.println(
            "Sorted sample: " + Arrays.toString(sorted)
        );
        System.out.println(
            "k=3 (0-based): " +
            quickSelect3(sample.clone(), 3, new Random(452L))
        );
        System.out.println(
            "k=6 (0-based): " +
            quickSelect3(sample.clone(), 6, new Random(453L))
        );

        int[] equal = {5, 5, 5, 5};
        quickSort3(equal, new Random(452L));
        System.out.println(
            "All equal: " + Arrays.toString(equal)
        );

        int[] shuffledA = sample.clone();
        int[] shuffledB = sample.clone();
        shuffle(shuffledA, new Random(452L));
        shuffle(shuffledB, new Random(452L));

        int[] sortedShuffle = shuffledA.clone();
        Arrays.sort(sortedShuffle);
        check(Arrays.equals(sortedShuffle, sorted),
            "shuffle must preserve the multiset");
        System.out.println(
            "Shuffle preserves multiset: true"
        );
        System.out.println(
            "Shuffle same seed: " +
            Arrays.equals(shuffledA, shuffledB)
        );

        int[] keys = {0, 1, 2, 3, 4, 5,
                      6, 7, 8, 9, 10, 10};
        AffineHash h1 = new AffineHash(
            7, new Random(452L)
        );
        AffineHash h2 = new AffineHash(
            7, new Random(452L)
        );

        int[] counts1 = bucketCounts(keys, h1);
        int[] counts2 = bucketCounts(keys, h2);
        System.out.println(
            "Hash same seed: " +
            Arrays.equals(counts1, counts2)
        );
        System.out.println(
            "Hash total keys: " + Arrays.stream(counts1).sum()
        );
        System.out.println(
            "Hash collision pairs >= 5: " +
            (collisionPairs(counts1) >= 5)
        );

        boolean rejected = false;
        try {
            h1.bucket(-1);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println(
            "Hash rejects negative key: " + rejected
        );

        Random random = new Random(2026452L);
        for (int trial = 0; trial < 2_500; trial++) {
            int n = 1 + random.nextInt(70);
            int[] values = new int[n];

            for (int i = 0; i < n; i++) {
                int special = random.nextInt(17);
                if (special == 0) {
                    values[i] = Integer.MIN_VALUE;
                } else if (special == 1) {
                    values[i] = Integer.MAX_VALUE;
                } else {
                    values[i] = random.nextInt(61) - 30;
                }
            }

            int[] expected = values.clone();
            Arrays.sort(expected);

            int[] actual = values.clone();
            quickSort3(actual, new Random(random.nextLong()));
            check(Arrays.equals(expected, actual),
                "QuickSort trial=" + trial);

            int k = random.nextInt(n);
            int selected = quickSelect3(
                values.clone(), k, new Random(random.nextLong())
            );
            check(selected == expected[k],
                "Quickselect trial=" + trial);
        }

        for (int trial = 0; trial < 1_500; trial++) {
            int buckets = 1 + random.nextInt(101);
            AffineHash h = new AffineHash(buckets, random);

            for (int j = 0; j < 20; j++) {
                int key = random.nextInt(PRIME);
                check(h.bucket(key) == hashOracle(key, h),
                    "hash arithmetic trial=" + trial);
            }

            int[] testKeys = new int[20];
            for (int j = 0; j < testKeys.length; j++) {
                testKeys[j] = random.nextInt(PRIME);
            }
            int[] frequencies = bucketCounts(testKeys, h);
            check(Arrays.stream(frequencies).sum() == 20,
                "bucket-count total trial=" + trial);
        }

        System.out.println("Sort oracle: 2500 PASS");
        System.out.println("Select oracle: 2500 PASS");
        System.out.println("Hash BigInteger oracle: 1500 PASS");
    }
}
```

### 12.1. Compile and run

```bash
javac -encoding UTF-8 RandomPivotAndKeysDemo.java
java RandomPivotAndKeysDemo
```

**Deterministic output:**

```text
Sorted sample: [-3, 0, 2, 2, 2, 7, 7, 8]
k=3 (0-based): 2
k=6 (0-based): 7
All equal: [5, 5, 5, 5]
Shuffle preserves multiset: true
Shuffle same seed: true
Hash same seed: true
Hash total keys: 12
Hash collision pairs >= 5: true
Hash rejects negative key: true
Sort oracle: 2500 PASS
Select oracle: 2500 PASS
Hash BigInteger oracle: 1500 PASS
```

### 12.2. Invariants and contracts to understand

- `partition3` does not pick a pivot itself; it takes a *pivot value* and classifies every position in the range. Guarantees [lo,lt)<p, [lt,gt)=p, [gt,hi)>p without dropping elements.
- `quickSort3` picks a random pivot on the active range and recurses on the smaller side; worst-case time remains O(n²), call-stack depth O(log n).
- `quickSelect3` takes k from 0 to n-1 and mutates the array. When k falls in the equal-to-pivot range, returns pivot immediately. On an empty array, every k is invalid and throws.
- `shuffle` preserves the key multiset without changing element values; same seed and same input give the same permutation.
- `AffineHash` takes integer keys in [0,P) and m from 1 to 100000; does not directly accept negative keys, Strings, or the full 32-bit range. A fixed seed makes h repeatable for debugging.
- `bucketCounts` counts elements mapped to each bucket; sum of all counts equals input element count, including duplicates.
- `collisionPairs` sums c*(c-1)/2 across buckets, not directly counting probes in an open-addressing table.
- `hashOracle` uses BigInteger for multiplication and modulo independently of `long` arithmetic in `bucket`, verifying boundary values.

### 12.3. Meaning of the test suite

The program creates **2,500** arrays of lengths 1..70, including many duplicate keys and occasional Integer.MIN_VALUE/Integer.MAX_VALUE. QuickSort outputs are compared against Arrays.sort on a clone; Quickselect is compared against index k in the sorted reference array.

For affine hashing, the program creates **1,500** parameter/bucket-size configurations, testing 20 keys each against the BigInteger oracle and checking histogram sum equals 20. This tests **arithmetic correctness** rather than proving statistical uniformity or adversarial security.

No check relies on a specific pivot order to determine sort/select outputs. That is a hallmark of Las Vegas algorithms: correctness is seed-independent.

## 13. Deeper analysis of complexity and safety

| Operation | Average / expected time | Worst case | Auxiliary memory |
|---|---|---|---|
| Fisher–Yates n elements | O(n) | O(n) | O(1) |
| Randomized 3-way QuickSort | O(n log n) expected | O(n²) | O(log n) stack for smaller-side recursion |
| Randomized 3-way Quickselect | O(n) expected | O(n²) | O(1) beyond array and small locals |
| Partition3 on a t-element segment | O(t) | O(t) | O(1) (two boundaries) |
| Hashing one key | O(1) on fixed long | O(1) | O(1) |
| Counting n keys into m buckets | O(n+m) | O(n+m) | O(m) |
| Counting collision pairs from m counts | O(m) | O(m) | O(1) |

Expected figures for QuickSort/Quickselect assume random choices are sufficiently fair per the analysis. They are not a hard real-time promise. When worst-case guarantees are mandatory, use an algorithm with matching guarantees or a fallback threshold.

### 13.1. Catching partition bugs with an oracle

If partition3 increments i after swapping with the element at gt, a newly swapped unexamined element can be skipped. Sorting can sometimes pass small examples yet fail randomized tests. Thus verify both the **element multiset**, sorted order, and Quickselect ranks with many duplicates.

### 13.2. Catching hash bugs with an oracle

Even if total bucket counts equal n, the hash function can still map keys to the wrong buckets. Checking individual keys with BigInteger catches modulo/overflow bugs in a*k+b. If keys exceed F_P and the function silently wraps mod P, two distinct integer keys can map to the same field element, breaking independence assumptions for those integer keys.

### 13.3. Resilience against adverse inputs

With random pivots, worst-case risk shrinks when inputs are chosen beforehand and seeds are hard to predict, yet 3-way partitioning and stack limits remain necessary. With random hashing, you still need capacity planning, collision resolution, and a seed policy matching the threat model; java.util.Random is not a cryptographic PRNG.

**Never promise random hashing is always fast**, nor interpret expected bounds under fixed-key assumptions as guarantees against an adversary who observes the seed and chooses keys adaptively.


## 14. Common mistakes

| Mistake | Consequence | Right practice |
|---|---|---|
| Always fixing pivot at start of segment | Skews on already-sorted data | Random pivot or shuffle, check worst-case |
| Picking rng.nextInt() % n | Can be negative/biased | rng.nextInt(n) with n>0 |
| Using Math.abs on arbitrary random ints | Integer.MIN_VALUE stays negative | Use bounded API |
| Creating new Random(same seed) every step | Structured repeating choices | Pass one RNG down calls |
| Confusing uniform over positions with uniform over values | Wrong analysis with many duplicates | Pivot rank counts multiplicities |
| 2-way partition ignoring equal keys | Slow on many equal keys | 3-way partition |
| Incrementing i when swapping with gt | Skips unclassified element | Keep i to inspect swapped value |
| Assuming randomized QuickSort has O(n log n) worst case | Can hit O(n²) | Introsort/guard |
| Assuming randomized Quickselect is always O(n) | Can hit O(n²) | State expected, use BFPRT if bound needed |
| Recursing on larger side in all cases | Stack can reach O(n) | Recurse on smaller, loop on larger |
| Shuffling with random comparator | Comparator loses transitivity | Fisher–Yates |
| Using key % m for keys all multiples of m | Everything lands in one bucket | Suitable randomized hash and collision handling |
| Not distinguishing hash residue from bucket | Falsely claiming uniform buckets | Point out bias from mod m |
| Requiring a!=0 while citing pairwise independence of uniform a,b | Proof assumptions mismatch family | Match family and assumptions |
| Using a fixed seed as a security tool | Adversary can guess it | Define threat model and keyed hashing when needed |
| Confusing duplicate keys with collisions across distinct keys | Miscounts avoidable collisions | Identical keys always share a bucket |
| Applying F_P family to arbitrary ints via silent k mod P | Loses distinct-key assumption | Validate domain or use dedicated 32-bit hash |
| Multiplying a*k in int | Overflows before modulo | Use long and prove bounds |
| Measuring only average load while ignoring max bucket | Hides overloaded buckets | Inspect histograms and collision pairs |
| Treating fixed-seed Random tests as probability proofs | Does not prove expected distribution | Separate proof; tests check implementation |

## 15. Exercises with answers

**Exercise 1.** Is randomized QuickSort Las Vegas or Monte Carlo in the standard model? *Answer:* Las Vegas; sorting result is right if partition is right, randomness affects cost.

**Exercise 2.** When picking a pivot on [lo,hi), what Java expression do you write? *Answer:* lo + rng.nextInt(hi-lo), with hi>lo.

**Exercise 3.** In [5,5,5,5,8], what is the probability the pivot has value 5? *Answer:* 4/5 when sampling positions uniformly.

**Exercise 4.** Why do many duplicates require 3-way partitioning? *Answer:* Eliminates the entire equal-to-pivot region from further processing.

**Exercise 5.** What is the invariant of region [lt,i)? *Answer:* Every value equals pivot.

**Exercise 6.** When a[i]>p, after swapping with --gt do you increment i? *Answer:* No, because the new a[i] has not been inspected yet.

**Exercise 7.** Expected complexity of randomized QuickSort on distinct keys? *Answer:* O(n log n).

**Exercise 8.** Does randomized QuickSort still have O(n²) worst case? *Answer:* Yes, if pivots are repeatedly maximally skewed.

**Exercise 9.** Why is the comparison probability of two keys at ranks i<j equal to 2/(j-i+1)? *Answer:* The first pivot chosen within the rank interval [i,j] must be one of the two endpoints.

**Exercise 10.** How do you limit call-stack depth for QuickSort? *Answer:* Recurse on the smaller side, handle the larger side via a loop.

**Exercise 11.** What value does Quickselect return for k=3 in [-3,0,2,2,2,7,7,8]? *Answer:* 2.

**Exercise 12.** Expected complexity of randomized Quickselect? *Answer:* O(n), worst case O(n²).

**Exercise 13.** If O(n) worst-case selection is mandatory, what can you choose? *Answer:* Median-of-medians/BFPRT.

**Exercise 14.** In Fisher–Yates, what range is j drawn from at step i? *Answer:* [0,i] inclusive of i.

**Exercise 15.** Number of permutations of n distinct elements and probability of each after uniform shuffle? *Answer:* n! and 1/n!.

**Exercise 16.** Hash k mod 5 on keys [0,5,10,15] maps to which bucket? *Answer:* All go to bucket 0.

**Exercise 17.** With P=17,a=3,b=2,m=5, which bucket does key 15 belong to? *Answer:* (45+2) mod17=13, 13 mod5=3.

**Exercise 18.** Why should we not claim buckets modulo m are strictly uniform? *Answer:* P usually does not divide evenly by m, so buckets receive differing residue counts.

**Exercise 19.** Family a*k+b mod P with a,b chosen independently and uniformly is pairwise independent for which keys? *Answer:* Any two distinct keys in the field F_P.

**Exercise 20.** Can two copies of the same key land in two different buckets under one hash function? *Answer:* No, consistent hashing must yield the same bucket.

**Exercise 21.** How many same-bucket pairs exist in bucket count array c[j]? *Answer:* Sum of c[j]*(c[j]-1)/2.

**Exercise 22.** With 12 keys and 7 buckets, what is the minimum number of same-bucket pairs? *Answer:* 5, achieved by the optimal distribution 2,2,2,2,2,1,1.

**Exercise 23.** Why validate [0,P) for keys in the Java example? *Answer:* Maintains an injective domain in the field, avoiding folding distinct int keys onto one residue.

**Exercise 24.** Why use BigInteger as the hash oracle? *Answer:* Independently checks multiplication and modulo, avoiding shared long-overflow bugs.

**Exercise 25.** Does new Random(seed) guarantee resistance against an adversary who observes the seed? *Answer:* No, it is a PRNG for testing and non-security applications.

**Exercise 26.** Does randomization automatically make an algorithm correct if partition/hash lookup is buggy? *Answer:* No; correctness proofs and collision checks remain mandatory.

## 16. Pre-application checklist

1. Is the pivot drawn uniformly over indices of the **active segment**, without repeatedly resetting the RNG?
2. Does partition have clear invariants for less/equal/greater regions, with i never skipping unexamined items?
3. Does duplicate-heavy data use 3-way partitioning?
4. Have you distinguished correctness from expected time, clearly noting the worst case?
5. Are stack bounds, time budgets, or worst-case fallbacks present when required?
6. Does Quickselect use 0-based k and reject invalid k?
7. Does shuffling use proper Fisher–Yates rather than a random comparator?
8. If hashing, have you chosen the hash family, key domain, m buckets, and collision handling?
9. Have numeric type bounds been proved to prevent pre-modulo overflow?
10. Have you distinguished field elements, buckets, uniform probabilities, and modulo bias?
11. Have duplicate keys, structured keys, and load factor been considered?
12. Are max bucket size and collision pairs monitored, not just averages?
13. Is the seed for reproducibility or security? Does the threat model permit an adversary to know the seed?
14. Are sort/select verified against an oracle and hash arithmetic against BigInteger on boundary cases?
15. Has the probabilistic model been verified, rather than treating a few tests as a statistical proof?

## Conclusion

**Randomizing pivots** gives QuickSort expected O(n log n) time and Quickselect expected O(n) time in the standard model, though O(n²) worst cases still exist. **Three-way partitioning** is essential when duplicate keys exist, since a single partition collapses the entire equal-to-pivot region.

**Randomizing key distribution** with an analyzed hash family reduces dependence on key structure, yet does not guarantee every seed is good, eliminate collisions, or automatically protect against an active adversary. Check key domains, integer bounds, capacity, collision resolution, and seed sources.

General rule: **randomness changes cost distributions, never replacing correctness proofs**; use fixed seeds for reproducible testing, and state probabilistic assumptions clearly when making expected-case claims.
